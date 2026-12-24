import httpx
import pytest
from fastapi.testclient import TestClient

from kvstore.api import create_app
from kvstore.node import create_node


@pytest.fixture
def client(tmp_path):
    nodes = [httpx.ASGITransport(app=create_node(tmp_path/f"{i}.db")) for i in range(4)]

    async def dispatch(request):
        return await nodes[request.url.port-8301].handle_async_request(request)

    with TestClient(create_app(tmp_path/"meta.db", httpx.MockTransport(dispatch))) as c:
        yield c


def test_null_and_delete(client):
    assert client.put("/api/keys/test", json={"value":None}).status_code == 200
    assert client.get("/api/keys/test").json()["record"]["value"] is None
    client.delete("/api/keys/test")
    assert client.get("/api/keys/test").status_code == 404


def test_repair(client):
    client.put("/api/keys/k", json={"value":1})
    client.put("/api/nodes/Atlas?paused=true")
    client.put("/api/keys/k", json={"value":2})
    assert client.get("/api/keys/k?r=3").status_code == 503
    client.put("/api/nodes/Atlas?paused=false")
    assert client.get("/api/placement/k").json()["replicas"]["Atlas"]["value"] == 1
    assert client.get("/api/keys/k").json()["repaired"] == ["Atlas"]
    assert client.get("/api/placement/k").json()["replicas"]["Atlas"]["value"] == 2


def test_partial_write(client):
    client.put("/api/nodes/Birch?paused=true")
    assert client.put("/api/keys/k?w=3", json={"value":"v"}).status_code == 503
    assert client.get("/api/keys/k").json()["record"]["value"] == "v"


def test_expand(client):
    for i in range(10):
        client.put(f"/api/keys/{i}", json={"value":i})
    client.put("/api/nodes/Delta?paused=true")
    assert client.post("/api/expand").status_code == 503
    client.put("/api/nodes/Delta?paused=false")
    assert client.post("/api/expand").json()["keys"] == 10
    assert client.post("/api/expand").status_code == 409
    assert sum(n["records"] for n in client.get("/api/cluster").json()["nodes"]) == 30
    for i in range(10):
        assert client.get(f"/api/keys/{i}?r=3").json()["record"]["value"] == i


def test_validation(client):
    assert client.put("/api/keys/bad%20key", json={"value":1}).status_code == 422
    assert client.get("/api/keys/key?r=4").status_code == 422
    assert client.put("/api/keys/key", json={"value":"a"*65537}).status_code == 422
