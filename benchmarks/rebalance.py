"""Compare primary placement before and after adding a node, without mutating the lab."""
from collections import Counter

from kvstore.ring import NAMES, Ring, position


def main():
    before, after = Ring(3), Ring(4)
    distribution = Counter()
    moved = modulo = changed = 0
    for index in range(10000):
        key = f"item:{index}"
        old, new = before.owners(key), after.owners(key)
        distribution[new[0]] += 1
        moved += old[0] != new[0]
        changed += set(old) != set(new)
        modulo += NAMES[position(key) % 3] != NAMES[position(key) % 4]
    print("Primary distribution after expansion:", dict(distribution))
    print(f"Primary changes per 10,000 keys: ring {moved}, modulo {modulo}")
    print(f"Replica sets changed: {changed}")


if __name__ == "__main__":
    main()
