#!/usr/bin/env python3
# ocr_clues.align, rejoin, unglued, near_words and reconcile's whole-stream clean were made faster for the vote (a Sunday Times page read against whole-column readings:
# 1,800-2,300 s reads, the optional windows' reconcile spending its time there): the same cells in a plainer loop, the cheap tests
# of rejoin asked first, a memo per pair of word lists and per word. The answers must not move: each is compared here with the
# function as it stood before (copied below), on clues and readings made of the lexicon's words with splits, glues, misreads,
# marks and breaks, readings of 1 to 700 words.
#
#     python3 tests/test_vote_speed_same.py
import random
import re
import sys

import _path  # puts tools/ on sys.path
import ocr_clues as oc


def ref_align(mine, theirs):
    n, m = len(mine), len(theirs)
    gap = 1.0
    inf = float("inf")
    cost = [[inf] * (m + 1) for _ in range(n + 1)]
    back = [[None] * (m + 1) for _ in range(n + 1)]
    run = [[inf] * (m + 1) for _ in range(n + 1)]
    went_on = [[False] * (m + 1) for _ in range(n + 1)]
    for j in range(m + 1):
        cost[0][j] = 0.0
    for i in range(1, n + 1):
        cost[i][0] = cost[i - 1][0] + gap
        back[i][0] = "up"
        for j in range(1, m + 1):
            glued = mine[i - 1].isdigit()
            pair = cost[i - 1][j - 1] + (0.0 if mine[i - 1] == theirs[j - 1] or (
                                             glued and theirs[j - 1] == oc.BREAK) else
                                         oc.WORD_FIGURE if theirs[j - 1] == oc.BREAK and mine[i - 1].isalpha() else inf
                                         if theirs[j - 1] == oc.BREAK
                                         else oc.DIGIT_MARK if glued and theirs[j - 1] in oc.MARKS
                                         else 1.2 * (1 - oc.similar(mine[i - 1], theirs[j - 1])))
            up = cost[i - 1][j] + (oc.MARK_GAP if mine[i - 1] in oc.MARKS else gap)
            mark = theirs[j - 1] in oc.MARKS
            opened = cost[i][j - 1] + (oc.MARK_GAP if mark else gap)
            longer = run[i][j - 1] + (oc.MARK_GAP if mark else oc.LOST_RUN)
            run[i][j], went_on[i][j] = (longer, True) if longer < opened else (opened, False)
            cost[i][j], back[i][j] = min((pair, "pair"), (up, "up"), (run[i][j], "left"))
    j = min(range(m + 1), key=lambda k: cost[n][k])
    out, i = [], n
    in_run = False
    while i > 0:
        step = "left" if in_run else back[i][j]
        if step == "pair":
            out.append((i - 1, j - 1))
            i, j = i - 1, j - 1
        elif step == "up":
            out.append((i - 1, None))
            i -= 1
        else:
            out.append((None, j - 1))
            in_run = went_on[i][j]
            j -= 1
    return out[::-1]


def ref_rejoin(theirs, low):
    out, k = [], 0
    while k < len(theirs):
        for parts in ([1, 2, 3], [1, 2], [1], [2]):
            if k + parts[-1] >= len(theirs) or (parts == [2] and theirs[k + 1] not in oc.MARKS):
                continue
            pieces = [theirs[k]] + [theirs[k + p] for p in parts]
            joined = "".join(pieces).lower()
            apart = parts == [2] or not all(oc.is_word(t.lower()) for t in pieces)
            here = joined in low or (len(joined) > 4 and any(oc.within_one(joined, w) for w in low))
            if all(t.isalpha() for t in pieces) and apart and here and (
                    oc.is_word(joined) or joined in low and oc.known(joined)):
                out.append("".join(pieces))
                k += parts[-1] + 1
                break
        else:
            out.append(theirs[k])
            k += 1
    return out


def ref_unglued(theirs, low):
    runs = {"".join(low[i:i + n]): low[i:i + n] for n in (2, 3, 4) for i in range(len(low) - n + 1)
            if all(w.isalpha() for w in low[i:i + n])}
    out = []
    for t in theirs:
        if (m := re.fullmatch(r"([A-Za-z]+)['‘’]([A-Za-z]+)", t)) and m[0].lower() not in low \
                and not oc.CONTRACTED.fullmatch(m[2]) and runs.get((m[1] + m[2]).lower()) == [m[1].lower(), m[2].lower()]:
            out += [m[1], m[2]]
            continue
        run = runs.get(t.lower())
        if run is None and t.isalpha():
            near = [r for j, r in runs.items() if (len(r) > 2 or len(r[0]) <= 3 and len(r[1]) >= 5 and not oc.known(t.lower()))
                    and len(j) == len(t) and sum(a != b for a, b in zip(j, t.lower())) == 1]
            run = near[0] if len(near) == 1 else None
        k = 0
        for w in run or [t]:
            out.append(t[k:k + len(w)])
            k += len(w)
    return out


def ref_near_words(word):
    w = word.lower()
    out = set()
    for v in {w} | oc.confused(w):
        out |= {c for c in {v} | oc.confused(v) | oc.edits(v) if len(c) > 1 and oc.known(c)}
    return out


rnd = random.Random(1956)
oc.rank("the")  # loads the lexicon
vocab = [w for w in oc._LEXICON if w.isalpha() and 2 <= len(w) <= 12][:6000]
noise = ["1", "2", "7", oc.BREAK, ",", ".", ";", "?", "!", "-"]


def misread(w):
    kind = rnd.random()
    if kind < 0.3 and len(w) > 3:
        k = rnd.randrange(1, len(w) - 1)
        return w[:k] + rnd.choice("abcdefghijklmnopqrstuvwxyz") + w[k + 1:]
    if kind < 0.45:
        return w[:-1] if len(w) > 3 else w
    return w


def reading(clue, size):
    """A reading: the clue's words (some misread, split, glued, marks dropped in) among `size` words of other print."""
    before = [rnd.choice(vocab) if rnd.random() < 0.9 else rnd.choice(noise) for _ in range(rnd.randrange(0, size + 1))]
    body = []
    i = 0
    while i < len(clue):
        w = clue[i]
        r = rnd.random()
        if r < 0.1 and len(w) > 4 and w.isalpha():
            k = rnd.randrange(2, len(w) - 1)
            body += [w[:k], w[k:]]  # a word split
        elif r < 0.15 and i + 1 < len(clue) and clue[i + 1].isalpha() and w.isalpha():
            body.append(w + clue[i + 1])  # two words run together
            i += 1
        elif r < 0.2:
            body += [oc.BREAK if rnd.random() < 0.5 else ",", w]
        elif r < 0.25 and len(w) > 3 and w.isalpha():
            body += [w[0], " ".join(w[1:]).split(" ")[0], w[2:]] if len(w) > 4 else [w]
        else:
            body.append(misread(w))
        i += 1
    after = [rnd.choice(vocab) if rnd.random() < 0.9 else rnd.choice(noise) for _ in range(rnd.randrange(0, size + 1))]
    return before + body + after


worst = 0
for trial in range(240):
    clue = [rnd.choice(vocab[:3000]) if rnd.random() < 0.88 else rnd.choice(["1", "7", ",", "."]) for _ in range(rnd.randrange(1, 15))]
    theirs = reading(clue, rnd.choice((0, 3, 20, 120, 350)))
    low = [w.lower() for w in clue]
    got, want = oc.align(low, [w.lower() for w in theirs]), ref_align(low, [w.lower() for w in theirs])
    if got != want:
        print(f"FAIL align {low} {theirs[:20]}")
        sys.exit(1)
    # the memo hands out a list of its own each time: an edit by the caller must not reach the next ask
    got.append("x")
    if oc.align(low, [w.lower() for w in theirs]) != want:
        print("FAIL align memo shares its answer")
        sys.exit(1)
    if oc.unglued(theirs, low) != ref_unglued(theirs, low):
        print(f"FAIL unglued {low} {theirs[:20]}")
        sys.exit(1)
    got, want = oc.rejoin(theirs, low), ref_rejoin(theirs, low)
    if got != want:
        print(f"FAIL rejoin {low} {theirs[:20]}")
        sys.exit(1)
    worst = max(worst, len(theirs))

# words run together (two to four of the clue's, one letter misread, or an apostrophe between two) among other print
glued = 0
for trial in range(200):
    clue = [rnd.choice(vocab[:3000]) for _ in range(rnd.randrange(4, 12))]
    low = [w.lower() for w in clue]
    theirs = [rnd.choice(vocab) for _ in range(rnd.randrange(0, 60))]
    for _ in range(3):
        i, n = rnd.randrange(len(clue) - 3), rnd.choice((2, 3, 4))
        piece = "".join(clue[i:i + n])
        kind = rnd.random()
        if kind < 0.4 and len(piece) > 3:
            k = rnd.randrange(len(piece))
            piece = piece[:k] + rnd.choice("abcdefghijklmnopqrstuvwxyz") + piece[k + 1:]
        elif kind < 0.6:
            piece = clue[i] + "'" + clue[i + 1]
        theirs.insert(rnd.randrange(len(theirs) + 1), piece)
    got, want = oc.unglued(theirs, low), ref_unglued(theirs, low)
    glued += got != theirs
    if got != want or oc.rejoin(got, low) != ref_rejoin(got, low):
        print(f"FAIL unglued runs {low} {theirs[:20]}")
        sys.exit(1)
if glued < 20:
    print(f"FAIL the generator parted only {glued} readings")
    sys.exit(1)

# a word list with nothing in common and an empty clue or reading
for mine, theirs in (([], []), (["a"], []), ([], ["a"]), (["x", ",", "y"], [oc.BREAK, ",", "x"]), (["7"], [oc.BREAK]),
                     (["ab"], [oc.BREAK]), (["ab", "7"], [".", oc.BREAK, "ab", "7"])):
    if oc.align(mine, theirs) != ref_align(mine, theirs) or oc.rejoin(theirs, mine) != ref_rejoin(theirs, mine):
        print(f"FAIL edge {mine} {theirs}")
        sys.exit(1)

for w in rnd.sample(vocab, 25) + ["Ciry", "swcrl", "titar", "camivore", "that's"]:
    got = oc.near_words(w)
    if got != ref_near_words(w):
        print(f"FAIL near_words {w}")
        sys.exit(1)
    got.add("zzz")  # a caller's edit must not reach the next ask
    if "zzz" in oc.near_words(w):
        print("FAIL near_words memo shares its answer")
        sys.exit(1)
text = " ".join(theirs) + " {x} | * 9. 1ittle"
if oc._whole_cleaned(text) != oc.clean(oc.HEADING.sub("0", text)):
    print("FAIL whole stream cleaned")
    sys.exit(1)
print(f"PASS (readings to {worst} words)")
