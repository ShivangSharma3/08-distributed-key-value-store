"""Stable placement across processes with virtual nodes."""
from bisect import bisect_left
from hashlib import sha256

NAMES = ("Atlas", "Birch", "Cedar", "Delta")


def position(label: str) -> int:
    return int.from_bytes(sha256(label.encode()).digest()[:8], "big")


class Ring:
    def __init__(self, count: int, virtual_nodes=64):
        self.count = count
        self.points = sorted((position(f"{name}:{i}"), name)
                             for name in NAMES[:count] for i in range(virtual_nodes))

    def owners(self, key: str) -> list[str]:
        start = bisect_left(self.points, (position(key), ""))
        owners = []
        for step in range(len(self.points)):
            node = self.points[(start + step) % len(self.points)][1]
            if node not in owners:
                owners.append(node)
                if len(owners) == 3:
                    break
        return owners
