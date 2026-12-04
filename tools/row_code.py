#!/usr/bin/env python3
"""The code the row cache's keys are made of, as one short hash, kept beside the saved row store.

    python3 tools/row_code.py --write FILE   # write this checkout's row code to FILE
    python3 tools/row_code.py --is FILE      # "warm" when FILE holds it, else "cold <why>"

tools/row_cache.py keys a row on the code that makes it (row_cache.code_for) and
the file's blob, so a row store holds this checkout's rows only if it was filled
by code with the same answer. The build saves the hash with the store (pages.yml,
Save the row cache's code); an annotate shard restores it and asks `--is`, to
learn whether the build will find this code's rows or have to make them, and so
whether the shard should make its sixteenth of them (tools/row_share.py).
It reads no puzzle file and opens no store: three code keys, a few seconds. A
missing, unreadable or different file is "cold", which only costs rows made that
the build had: never a wrong row.
"""
import hashlib
import sys

import cache_warmth
import row_cache


def row_code():
    """One hash of the code part of every row key the warm-up slices make: the
    same row_maps() cache_warmth counts rows for."""
    h = hashlib.sha1()
    for name, fn, roots, salt in cache_warmth.row_maps():
        h.update(row_cache.code_for(name, fn, roots, salt).encode() + b"\0")
    return h.hexdigest()[:24]


def code_is(path, now=None):
    """"warm" when the file at `path` is this checkout's row code, else "cold <why>"."""
    try:
        saved = open(path, encoding="utf-8").read().strip()
    except OSError:
        return "cold no row code was saved by an earlier build"
    now = row_code() if now is None else now
    return "warm" if saved == now else f"cold the saved row code {saved[:12]} is not this code's {now[:12]}"


def main(argv):
    if len(argv) == 2 and argv[0] == "--write":
        with open(argv[1], "w", encoding="utf-8") as f:
            f.write(row_code() + "\n")
        return 0
    if len(argv) == 2 and argv[0] == "--is":
        try:
            print(code_is(argv[1]))
        except (OSError, ValueError, KeyError, ImportError, SyntaxError) as err:
            print(f"cold {type(err).__name__}: {err}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
