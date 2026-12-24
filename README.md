# Orbit · Distributed key-value store

Experiment with consistent hashing, replication and quorum thresholds in a local cluster. A FastAPI gateway coordinates independent HTTP nodes. Each node stores versioned JSON records in its own SQLite database with write-ahead logging.

## Run

Use Python 3.11+ from the project root.

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python run.py
```

Open [Orbit](http://127.0.0.1:8007/ui/) or [Swagger UI](http://127.0.0.1:8007/docs). Allow a few seconds for node startup. The gateway uses port 8007 and the nodes use 8301–8304. Ctrl+C stops the lab. The data directory persists. Alternatively run `docker compose up --build` for separate containers and named volumes.

## Watch read repair

1. Write the sample value for user:101 with W=2.
2. Pause an owner and change the JSON value. Write again. Two acknowledgements suffice.
3. Resume the old owner. Inspect shows its older version without modifying it.
4. Select Read & repair. Check the repaired list and compare all three versions.

Add several keys before activating Delta. Expansion permanently switches the current lab from three to four active nodes. It keeps three copies per key. The dashboard reports primary moves separately from changes to replica membership.

## Interface

```bash
curl -i -X PUT 'http://127.0.0.1:8007/api/keys/user:101?w=2' \
  -H 'Content-Type: application/json' -d '{"value":{"name":"Shivang"}}'
curl -i 'http://127.0.0.1:8007/api/keys/user:101?r=2'
```

| Method and path | Behavior |
| --- | --- |
| PUT /api/keys/{key} | Assign a version and replicate the supplied JSON value. |
| GET /api/keys/{key} | Read the highest responding version and repair reachable stale owners. |
| DELETE /api/keys/{key} | Write a versioned deletion marker. |
| GET /api/placement/{key} | Inspect owner records without repair. |
| GET /api/cluster | List node state, physical record counts and known keys including deletion markers. |
| PUT /api/nodes/{name}?paused=true | Skip a node in gateway traffic. |
| POST /api/expand | Copy current records, activate Delta and remove obsolete copies. |

R and W default to two and accept 1–3. The gateway contacts all three owners and waits for all responses or timeouts. The threshold controls whether the operation succeeds. A 503 on a write can leave partial updates. Deleted or unknown keys return 404 when the read threshold is met. Keys accept up to 96 ASCII characters and values up to 64 KiB of serialized JSON.

## Architecture

```mermaid
flowchart LR
    UI[Dashboard] --> G[Single gateway]
    G --> M[(Version and topology metadata)]
    G --> A[Atlas]
    G --> B[Birch]
    G --> C[Cedar]
    G --> D[Delta standby]
```

| Path | Responsibility |
| --- | --- |
| core/main.py and run.py | ASGI app and local process launcher |
| kvstore/ring.py | Virtual nodes and preference lists |
| kvstore/cluster.py | Version allocation, fan-out, repair and expansion |
| kvstore/node.py and disk.py | Replica HTTP endpoints and persistent state |
| kvstore/api.py and models.py | Gateway endpoints and input validation |
| frontend/ | Dashboard HTML, CSS and JavaScript |
| tests/ | Unit and HTTP integration tests |
| benchmarks/rebalance.py | Deterministic offline placement comparison |

## Verification

Run `python -m pytest -q` and `python -m benchmarks.rebalance`. On item:0 through item:9999 with 64 virtual points per node, the three-to-four-node expansion changed 2,616 primary assignments using the ring and 7,449 using modulo placement. Replica membership changed for 8,066 keys. This measures assignments, independent of network speed.

Use sample data on localhost. The administration endpoints are unauthenticated. A single coordinator serializes operations and owns a persistent version counter. Run one gateway process. Keep its metadata and node databases together. The cluster has no consensus protocol, automated leader election, background repair or protection against failure of the entire host.
