from kvstore.disk import Disk
from kvstore.models import Record
from kvstore.ring import Ring


def test_ring():
    before, after = Ring(3), Ring(4)
    moved = 0
    for i in range(1000):
        key = str(i)
        a, b = before.owners(key), after.owners(key)
        assert len(set(b)) == 3
        if a[0] != b[0]:
            moved += 1
            assert b[0] == "Delta"
    assert 0 < moved < 1000


def test_versions_and_restart(tmp_path):
    path = tmp_path/"node.db"
    db = Disk(path)
    new = Record(version=2, value=None, deleted=True)
    assert db.put("a", new)
    assert db.put("a", new)
    assert not db.put("a", Record(version=1, value=1))
    assert not db.put("a", Record(version=2, value=2))
    assert Disk(path).get("a") == new
