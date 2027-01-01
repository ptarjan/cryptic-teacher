#!/usr/bin/env python3
# A rewrite that lays a light from its other end, every square keeping its letter, keeps that answer: check_rewrite
# counts it, and nothing else that merely reverses or reshuffles answers.
#
#     python3 tests/test_turned_rewrite.py
import os
os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import _path  # puts tools/ on sys.path
import puzzle_integrity as pi
from _check import indented as check, fails

WORDS = ["UMOS", "LAWU", "WUTN", "IDHS", "TIEE", "HSKT"]


def radial(number, x, word, path=None):
    """A radial of four rings: a plain run from the rim, or laid along `path` (its rings, in reading order)."""
    e = {"number": number, "direction": "down", "position": {"x": x, "y": path[0] if path else 0}, "length": len(word),
         "clue": {"text": f"clue {number}", "enumeration": "6"}, "solution": word}
    if path:
        e["cells"] = [{"x": x, "y": y} for y in path]
    return e


def refused(new, old=WORDS):
    flags = []
    held = {"id": "listener-1", "entries": [radial(i + 1, i, w) for i, w in enumerate(old)]}
    pi.check_rewrite(held, {"id": "listener-1", "entries": new}, flags)
    return [why for kind, _, why in flags if kind == "FILED"]


IN = [3, 2, 1, 0]
turned = [radial(i + 1, i, w[::-1], IN) for i, w in enumerate(WORDS)]
check("every light turned, no square changed", not refused(turned))
check("most turned, the rest as held (an R light)",
      not refused(turned[:4] + [radial(i + 1, i, w) for i, w in enumerate(WORDS) if i >= 4]))
# The three real shapes: 27 of 40 turned, 19 of 37 with a ring kept, 23 of 36.
for turns, count in ((27, 40), (19, 37), (23, 36)):
    words = [f"A{chr(65 + i // 26)}{chr(65 + i % 26)}Z" for i in range(count)]
    new = [radial(i + 1, i, w[::-1], IN) if i < turns else radial(i + 1, i, w) for i, w in enumerate(words)]
    check(f"{turns} of {count} turned", not refused(new, words))

one_off = turned[:2] + [radial(i + 1, i, "Q" + w[::-1][1:], IN) for i, w in enumerate(WORDS) if i >= 2]
check("one letter changed in over half the turned lights", refused(one_off))
other = [radial(i + 1, i, w, IN) for i, w in enumerate(["ABCD", "EFGH", "IJKL", "MNOP", "QRST", "VXYZ"])]
check("another puzzle on the same squares", refused(other))
check("reversed strings, cells unmoved", refused([radial(i + 1, i, w[::-1]) for i, w in enumerate(WORDS)]))
check("reversed strings on other squares",
      refused([radial(i + 1, i + 10, w[::-1], IN) for i, w in enumerate(WORDS)]))
check("a light whose squares changed", refused([radial(i + 1, i, w[::-1], [4, 3, 2, 1]) for i, w in enumerate(WORDS)]))

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
