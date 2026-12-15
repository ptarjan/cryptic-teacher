#!/usr/bin/env python3
# _read_best_windows doubled a ("grow", step) window's step for as long as the grown read still ran to an edge with page beyond it, and
# stopped only when the unit's optional share of time ran out (1956-04-15 Sunday Times: 687 grown windows, 5 different reads, 684 of them
# reading the very boxes the step before had: ~1,800 s). A step that crops what half its step cropped has every touching edge at the
# image's edge, so every later step crops the same again: no more steps are made (grow_saturated). Checked here: the rule itself, that
# window_grown's boxes do stay put once two steps in a row are equal, and that _read_window hands a grown read's boxes on.
#
#     python3 tests/test_grow_saturated.py
import contextlib
import random
import sys

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

# the rule
assert not fa.grow_saturated({}, 1)
assert not fa.grow_saturated({1: "a"}, 1)            # the first step has no step before it
assert not fa.grow_saturated({1: "a", 2: "b"}, 2)    # still moving
assert fa.grow_saturated({1: "a", 2: "a"}, 2)        # step 2 cropped what step 1 did
assert not fa.grow_saturated({1: "a", 2: "a", 4: None}, 4)  # no record of the last read: not decided on it
assert not fa.grow_saturated({2: "a"}, 2)            # the half step was never read
assert fa.grow_saturated({1: "a", 2: "b", 4: "c", 8: "c"}, 8)

# the boxes: once a step's grown box equals the half step's, every later step's does (random windows, words, image sizes)
rnd = random.Random(1956)
settled = 0
for trial in range(4000):
    size = (rnd.randrange(800, 5000), rnd.randrange(800, 7000))
    x0, y0 = rnd.randrange(0, size[0] - 300), rnd.randrange(0, size[1] - 300)
    box = (x0, y0, rnd.randrange(x0 + 200, size[0] + 1), rnd.randrange(y0 + 200, size[1] + 1))
    words = []
    for _ in range(rnd.randrange(2, 40)):
        wx0 = rnd.choice((box[0], box[0] + rnd.randrange(0, 20), rnd.randrange(box[0], box[2] - 30)))
        wy0 = rnd.choice((box[1], box[1] + rnd.randrange(0, 10), rnd.randrange(box[1], box[3] - 20)))
        wx1 = min(box[2], wx0 + rnd.randrange(20, 160))
        wy1 = min(box[3], wy0 + rnd.randrange(12, 40))
        if rnd.random() < 0.2:
            wx1, wy1 = box[2], box[3]
        words.append((wx0, wy0, wx1, wy1, "word%d" % _))
    boxes = {}
    step = 1
    while step <= 1 << 12:
        boxes[step] = fa.window_grown(box, words, size, step)[0]
        step *= 2
    steps = sorted(boxes)
    for a, b in zip(steps, steps[1:]):
        if boxes[b] == boxes[a]:
            settled += 1
            assert all(boxes[s] == boxes[a] for s in steps if s >= a), (box, size, a, [boxes[s] for s in steps])
            break
assert settled > 1000, settled  # the generator does reach the clamp

# _read_window hands a grown read's boxes on, and only a grown read's
seen = []


def routed(d, found, hit, solutions, vlm_for, alt, alts, lent=None, defer=False):
    log = fa.GROWN_LOG.get()
    if log is not None:
        log.append(("cache.json", (1, 2, 3, 4), (0, 0, 9, 9)))
    seen.append(log)
    return "read", None


fa._read_window_routed = routed
fa.prize_route = lambda d, hit: contextlib.nullcontext()
fa.GROWN_LAST.set(None)
assert fa._read_window(None, None, None, None, False, None, None) == ("read", None)
assert seen[-1] is None and fa.GROWN_LAST.get() is None  # a plain window logs nothing
assert fa._read_window(None, None, None, None, False, ("grow", 4), None) == ("read", None)
assert fa.GROWN_LAST.get() == (("cache.json", (1, 2, 3, 4), (0, 0, 9, 9)),), fa.GROWN_LAST.get()
assert fa.GROWN_LOG.get() is None and fa.GROW_STEP.get() == 0  # reset behind the read
print("PASS")
