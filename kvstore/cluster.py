import asyncio
import os
from pathlib import Path

import httpx
from fastapi import HTTPException

from .disk import connection
from .ring import NAMES, Ring


class Cluster:
    """The gateway serializes operations, including topology changes."""

    def __init__(self, client, path):
        self.client = client
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.urls = {name: os.getenv(f"NODE_{i}", f"http://127.0.0.1:{8301+i}")
                     for i, name in enumerate(NAMES)}
        self.paused = set()
        self.lock = asyncio.Lock()
        with connection(self.path) as db:
            db.execute("CREATE TABLE IF NOT EXISTS config (id INTEGER PRIMARY KEY, version INTEGER, nodes INTEGER)")
            db.execute("INSERT OR IGNORE INTO config VALUES(1,0,3)")
            self.ring = Ring(db.execute("SELECT nodes FROM config").fetchone()[0])

    async def rpc(self, node, method, path, record=None):
        if node in self.paused:
            return False, None
        try:
            result = await self.client.request(method, self.urls[node]+path, json=record)
            result.raise_for_status()
            return True, result.json()
        except (httpx.HTTPError, ValueError):
            return False, None

    async def batch(self, nodes, method, path, record=None):
        results = await asyncio.gather(*(self.rpc(n, method, path, record) for n in nodes))
        return {node: value for node, (ok, value) in zip(nodes, results) if ok}

    async def status(self):
        responses = await self.batch(NAMES, "GET", "/keys")
        keys = sorted({k for node in NAMES[:self.ring.count] for k in responses.get(node, [])
                       if node in self.ring.owners(k)})
        return {"nodes": [dict(name=n, online=n in responses, paused=n in self.paused,
                               active=i < self.ring.count, records=len(responses.get(n, [])))
                          for i, n in enumerate(NAMES)], "keys": keys}

    async def write(self, key, value, deleted, required):
        owners = self.ring.owners(key)
        with connection(self.path) as db:
            db.execute("UPDATE config SET version=version+1")
            version = db.execute("SELECT version FROM config").fetchone()[0]
        record = {"version": version, "deleted": deleted, "value": value}
        replies = await self.batch(owners, "PUT", "/records/"+key, record)
        if len(replies) < required:
            raise HTTPException(503, f"Write received {len(replies)}/{required} acknowledgements. "
                                     "Partial writes may be visible.")
        return {**record, "acks": list(replies), "owners": owners, "key": key}

    async def read(self, key, required, repair):
        owners = self.ring.owners(key)
        replies = await self.batch(owners, "GET", "/records/"+key)
        if len(replies) < required:
            raise HTTPException(503, f"Read received {len(replies)}/{required} responses.")
        latest = max((r for r in replies.values() if r), key=lambda r:r["version"], default=None)
        stale = [n for n,r in replies.items() if r != latest]
        repaired = []
        if repair and stale:
            repaired = list(await self.batch(stale, "PUT", "/records/"+key, latest))
        return {"key":key, "owners":owners, "record":latest, "replicas":replies, "repaired":repaired}

    async def expand(self):
        if self.ring.count == 4:
            raise HTTPException(409, "Delta is already active")
        inventory = await self.batch(NAMES, "GET", "/keys")
        if len(inventory) != 4:
            raise HTTPException(503, "All four nodes must be reachable")
        keys = sorted(set().union(*(inventory[n] for n in NAMES[:3])))
        target = Ring(4)
        moved = changed = 0
        # Copy before cutover. Interrupted copies are safe to replay.
        for key in keys:
            old, new = self.ring.owners(key), target.owners(key)
            latest = (await self.read(key, 3, False))["record"]
            if not latest or len(await self.batch(new, "PUT", "/records/"+key, latest)) != 3:
                raise HTTPException(503, "Copy interrupted. Restore nodes and retry.")
            moved += old[0] != new[0]
            changed += set(old) != set(new)
        with connection(self.path) as db:
            db.execute("UPDATE config SET nodes=4")
        previous, self.ring = self.ring, target
        leftovers = 0
        for key in keys:
            for node in set(previous.owners(key)) - set(target.owners(key)):
                ok, _ = await self.rpc(node, "DELETE", "/records/"+key)
                leftovers += int(not ok)
        return {"keys":len(keys), "primaries_moved":moved, "replica_sets_changed":changed,
                "obsolete_copies_remaining":leftovers}
