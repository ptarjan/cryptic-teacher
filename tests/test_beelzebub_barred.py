#!/usr/bin/env python3
# Is a Beelzebub with no bars (the Prize Crossword of its issue, taken by its number) refused?
#
#     python3 tests/test_beelzebub_barred.py
import _path  # puts tools/ on sys.path
import puzzle_integrity as pi


def refused(pid, **extra):
    flags = []
    pi.check_grid({"id": pid, "dimensions": {"cols": 3, "rows": 3}, "entries": [], **extra}, flags)
    return any("no bars" in why for _, _, why in flags)


assert refused("beelzebub-1310")
assert not refused("beelzebub-1310", bars=["r..", "...", "..."])
assert not refused("indysunday-1310")
print("ok")
