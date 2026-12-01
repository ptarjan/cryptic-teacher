#!/usr/bin/env python3
# fa.respace_flagged: a token ocr_clues.suspect() flags (words run together over a mark) put as another reader prints it.
# Plain script, no pytest:
#     python3 tests/test_respace_flagged.py
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa  # noqa: E402

bad = 0


def check(name, want, got):
    global bad
    if want != got:
        bad += 1
        print(f"FAIL {name}: want {want!r} got {got!r}")


ch = "27 Last (but not least),oneof the human virtues (9)\n5 The promised land:a door led into it (2,6)"
en = "27 Last (but not least), one of the human virtues (9)\n5 The promised land: a door led into it (2, 6)"
out, n = fa.respace_flagged({"ch": ch, "en5": en})
check("glued over a mark parted", "27 Last (but not least), one of the human virtues (9)\n5 The promised land: a door led into it (2,6)", out["ch"])
check("count", 2, n)
check("donor untouched", en, out["en5"])
# No other reader prints it apart: left as read.
out, n = fa.respace_flagged({"ch": ch, "en5": "27 Last (but not least),oneof the human virtues (9)"})
check("no donor", ch, out["ch"])
# A donor that is itself flagged does not mend it.
out, n = fa.respace_flagged({"ch": "so mostof the day", "en5": "so mostof the day"})
check("same glued", "so mostof the day", out["ch"])
# Neighbours differ: not the same place in the clue.
out, n = fa.respace_flagged({"ch": "so mostof the day", "en5": "x most of y"})
check("no neighbour", "so mostof the day", out["ch"])
out, n = fa.respace_flagged({"ch": "so mostof the day", "en5": "so most of the day"})
check("plain glued", "so most of the day", out["ch"])
print("ok" if not bad else f"{bad} failed")
sys.exit(1 if bad else 0)
