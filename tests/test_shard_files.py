#!/usr/bin/env python3
"""Does each shard of the annotation check get every file its puzzles need, and does every puzzle go to one shard?

    python3 tests/test_shard_files.py"""
import _path  # puts tools/ on sys.path
import shard_files
from validate_annotations import shard_of

N = 7
names = [f"puzzles/times/2020/times-{i}.{ext}" for i in range(200) for ext in ("json", "blog")]
shares = [shard_files.needed(names, i, N) for i in range(N)]
authored = shard_of("authored-1", N)
assert shares[authored] == names, "the authored puzzle's shard compares it with every puzzle"
rest = [s for i, s in enumerate(shares) if i != authored]
assert all(shard_of(x.rsplit("/", 1)[1].rsplit(".", 1)[0], N) == i for i, s in enumerate(shares) if i != authored for x in s)
own = {x for x in names if shard_of(x.rsplit("/", 1)[1].rsplit(".", 1)[0], N) == authored}
assert sorted([x for s in rest for x in s] + sorted(own)) == sorted(names), "every file is in its puzzle's shard, and in no other"
assert all(x.replace(".json", ".blog") in s for s in rest for x in s), "a puzzle's sidecar comes with it"
print("test_shard_files: all passed")
