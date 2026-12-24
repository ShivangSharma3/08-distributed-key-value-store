import os
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from .cluster import Cluster
from .models import Key, Write
from .ring import NAMES


def create_app(path=None, transport=None):
    @asynccontextmanager
    async def lifespan(app):
        async with httpx.AsyncClient(timeout=2, trust_env=False, transport=transport) as client:
            app.state.cluster = Cluster(client, path or os.getenv("META_DB", "data/gateway.db"))
            yield

    app = FastAPI(title="Orbit · Distributed Key-Value Store", lifespan=lifespan)
    app.mount("/ui", StaticFiles(directory=Path(__file__).resolve().parents[1]/"frontend",
                                html=True), name="ui")

    @app.get("/", include_in_schema=False)
    def home():
        return RedirectResponse("/ui/")

    @app.get("/api/cluster")
    async def status():
        cluster = app.state.cluster
        async with cluster.lock:
            return await cluster.status()

    @app.put("/api/nodes/{node}")
    async def toggle(node: str, paused: bool):
        if node not in NAMES:
            raise HTTPException(404, "Unknown node")
        cluster = app.state.cluster
        async with cluster.lock:
            if paused:
                cluster.paused.add(node)
            else:
                cluster.paused.discard(node)
            return {"paused": paused}

    @app.post("/api/expand")
    async def expand():
        cluster = app.state.cluster
        async with cluster.lock:
            return await cluster.expand()

    @app.put("/api/keys/{key}")
    async def write(key: Key, payload: Write, w: int = Query(2, ge=1, le=3)):
        cluster = app.state.cluster
        async with cluster.lock:
            return await cluster.write(key, payload.value, False, w)

    @app.delete("/api/keys/{key}")
    async def delete(key: Key, w: int = Query(2, ge=1, le=3)):
        cluster = app.state.cluster
        async with cluster.lock:
            return await cluster.write(key, None, True, w)

    @app.get("/api/keys/{key}")
    async def read(key: Key, r: int = Query(2, ge=1, le=3)):
        cluster = app.state.cluster
        async with cluster.lock:
            data = await cluster.read(key, r, True)
            if not data["record"] or data["record"]["deleted"]:
                raise HTTPException(404, "Key missing or deleted")
            return data

    @app.get("/api/placement/{key}")
    async def inspect(key: Key):
        cluster = app.state.cluster
        async with cluster.lock:
            return await cluster.read(key, 0, False)

    return app
