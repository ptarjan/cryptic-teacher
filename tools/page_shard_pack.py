#!/usr/bin/env python3
"""Pack the pages one render shard wrote, to hand to the shards that read them.

    python3 tools/page_shard_pack.py I N OUT.tar.zst

The page builder's `--shard I/N` leaves its pages under puzzles/<id>/ and what
the assemble step needs in .page-shards/I-of-N.pickle. This tars exactly
those files (the pickle names every page the shard owns), zstd-compressed.
A reader unpacks every shard's tar over its restored page store and runs the
builder's `--assemble N`.
"""
import os
import pickle
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main(argv):
    i, n, out = int(argv[0]), int(argv[1]), argv[2]
    shard = ROOT / ".page-shards" / f"{i}-of-{n}.pickle"
    with open(shard, "rb") as f:
        part = pickle.load(f)
    names = [os.path.relpath(r[0], ROOT) for r in part.values()] + [os.path.relpath(shard, ROOT)]
    tar = subprocess.Popen(["tar", "-C", str(ROOT), "-cf", "-", "--null", "-T", "-"],
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    zstd = subprocess.Popen(["zstd", "-q", "-T0", "-f", "-o", out], stdin=tar.stdout)
    tar.stdout.close()
    tar.stdin.write("\0".join(names).encode() + b"\0")
    tar.stdin.close()
    if zstd.wait() or tar.wait():
        raise SystemExit("page_shard_pack: tar or zstd failed")
    print(f"page_shard_pack: shard {i}/{n}: {len(names) - 1} page(s), {os.path.getsize(out) // 1000000}MB")


if __name__ == "__main__":
    main(sys.argv[1:])
