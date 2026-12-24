import os

from fastapi import FastAPI, HTTPException
from .disk import Disk
from .models import Key, Record


def create_node(path):
    disk = Disk(path)
    app = FastAPI(title="Replica")

    @app.get("/keys")
    def keys():
        return disk.keys()

    @app.get("/records/{key}")
    def read(key: Key):
        return disk.get(key)

    @app.put("/records/{key}")
    def store(key: Key, record: Record):
        if not disk.put(key, record):
            raise HTTPException(409, "Version conflict")
        return {"stored": True}

    @app.delete("/records/{key}")
    def discard(key: Key):
        disk.discard(key)
        return {"removed": True}

    return app


def from_env():
    return create_node(os.environ["NODE_DB"])
