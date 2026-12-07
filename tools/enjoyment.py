#!/usr/bin/env python3
"""How much solvers enjoyed a puzzle, in their own words. Measured, never predicted.

A puzzle is rated loved, liked, average or mixed only where solvers said something
about it, in tools/data/enjoyment.json (tools/enjoyment_gather.py writes it):

  stars     {series: {number: [[reviewer, stars], ...]}}   bigdave44.com's
            reviewers give a Telegraph Toughie one to five stars for
            enjoyment. A rating is the stars above or below that reviewer's
            own average, since one reviewer's three is another's four.
  comments  {series: {number: [comments, praising]}}   the readers of Times
            for the Times, and how many of them praised the puzzle. A rating
            is the share who did, above or below the BLOCK puzzles printed
            around it, since the habit of saying so drifts.
  fifteensquared   the same table for the Guardian daily's commenters on
            fifteensquared, one say a person (their thread is a conversation:
            half of it replies). Measured 2026-12-07 on 2024-26: halves of a
            puzzle's commenters agree at r 0.41, the Times' at 0.28. The
            Independent, FT, Everyman and Quiptic threads are too small.

A puzzle that nobody rated has no rating. Predicting one from its clues was
tried on both sources and missed the mark set beforehand: no better than the
setter's average on the Telegraph, and a score fitted on one paper barely beat
a coin on the other. Don't fill the gaps with a model.

WHAT IS LEFT OUT AS NOISE. Half the comments on a puzzle say how far to trust
the other half: icc() is the share of one comment's variation that belongs to
the puzzle, and trust() what that makes of n comments. A puzzle whose comments
are mostly noise (trust under MIN_TRUST) is not rated, which takes in all of
the Jumbo and the Mephisto, whose posts draw about five comments each. What is
rated is shrunk by its trust, so a few comments cannot make a puzzle loved.

Of bigdave44's stars only the Toughie's count (STAR_SERIES). Where two reviewers
rated one puzzle (56 of them, nearly all 2009) their stars differ by chance with
a variance of about 0.31. The Toughie's ratings vary twice that (0.64), and how
other reviewers rate its setter says a good deal about this one's stars (r 0.46,
3,429 puzzles). The daily's (0.35) and the Sunday's (0.33) hardly vary more than
chance: on the Sunday two reviewers do not agree at all (r 0.13), and one daily
reviewer gave three stars 447 times in 457. Measured 2026-12-07.

    python3 tools/enjoyment.py            # counts and repeatability per source
"""
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tools" / "data" / "enjoyment.json"

#: The series whose stars are more than noise (above).
STAR_SERIES = ("toughie",)
#: The words on the badge, most enjoyed first.
BANDS = ("loved", "liked", "average", "mixed")
#: How far from usual is loved or mixed. Stars: above or below the reviewer's
#: average. Comments: in standard deviations of how puzzles really differ,
#: after shrinking.
STARS_CUT = 0.75
COMMENTS_CUT = 0.75
#: Liked and mixed start at a third of a cut either side of usual: a puzzle
#: that far above or below is better or worse than average, not just noise.
LIKED_CUT = 1 / 3
#: Stars given by somebody with few reviews lean on everyone's average, as if
#: they had given this many average ones.
REVIEWER_PRIOR = 5
#: Puzzles in a row whose comments are compared with each other.
BLOCK = 150
#: A puzzle is rated only when at least half of what its comments say is about it.
MIN_TRUST = 0.5
#: Puzzles with comments a series needs before its noise can be measured.
SERIES_MIN = 100


def load(path=DATA):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


# ---------------------------------------------------------------- stars

def reviewer_means(stars):
    """{reviewer: the average of their stars}, leaning on everyone's."""
    given = defaultdict(list)
    for puzzles in stars.values():
        for ratings in puzzles.values():
            for who, n in ratings:
                given[who].append(n)
    every = [n for v in given.values() for n in v]
    if not every:
        return {}
    grand = sum(every) / len(every)
    return {who: (sum(v) + REVIEWER_PRIOR * grand) / (len(v) + REVIEWER_PRIOR) for who, v in given.items()}


def star_scores(stars):
    """{puzzle id: stars above or below what its reviewers usually give}."""
    mean = reviewer_means(stars)
    return {f"{series}-{number}": sum(n - mean[who] for who, n in ratings) / len(ratings)
            for series, puzzles in stars.items() for number, ratings in puzzles.items()}


# ------------------------------------------------------------- comments

def blocks(puzzles):
    """The series' puzzles with comments as [[(number, comments, praising)]],
    in runs of BLOCK by number; a short last run joins the one before it."""
    rows = sorted((int(n), c, k) for n, (c, k) in puzzles.items() if c)
    runs = [rows[i:i + BLOCK] for i in range(0, len(rows), BLOCK)]
    if len(runs) > 1 and len(runs[-1]) < BLOCK / 2:
        runs[-2:] = [runs[-2] + runs[-1]]
    return runs


def spread(puzzles):
    """(how much puzzles really differ, how much one comment varies), as
    variances of "praised it", by an analysis of variance inside blocks()."""
    between = within = scale = 0.0
    df_between = df_within = 0
    for run in blocks(puzzles):
        n = sum(c for _, c, _ in run)
        usual = sum(k for _, _, k in run) / n
        between += sum(c * (k / c - usual) ** 2 for _, c, k in run)
        within += sum(k * (1 - k / c) for _, c, k in run)
        df_between += len(run) - 1
        df_within += n - len(run)
        scale += n - sum(c * c for _, c, _ in run) / n
    if not df_between or not df_within or not scale:
        return 0.0, 0.0
    noise = within / df_within
    return max(0.0, (between / df_between - noise) * df_between / scale), noise


def icc(puzzles):
    """The share of one comment's variation that belongs to the puzzle."""
    real, noise = spread(puzzles)
    return real / (real + noise) if real else 0.0


def trust(n, share):
    """How much of the average of n comments is the puzzle and not chance."""
    return n * share / (1 + (n - 1) * share) if share else 0.0


def comment_scores(comments):
    """{puzzle id: how far above or below usual the share who praised it is,
    shrunk by its trust, in standard deviations of how puzzles really differ}
    for every puzzle whose comments are worth trusting."""
    out = {}
    for series, puzzles in comments.items():
        if len(puzzles) < SERIES_MIN:
            continue
        real, _ = spread(puzzles)
        share = icc(puzzles)
        for run in blocks(puzzles):
            usual = sum(k for _, _, k in run) / sum(c for _, c, _ in run)
            for number, c, k in run:
                t = trust(c, share)
                if t >= MIN_TRUST:
                    out[f"{series}-{number}"] = t * (k / c - usual) / math.sqrt(real)
    return out


# --------------------------------------------------------------- ratings

def scores(data=None):
    """{puzzle id: its score in cuts} for every puzzle solvers rated: 0 is
    usual, 1 and up loved, LIKED_CUT and up liked (above average), -LIKED_CUT and
    down mixed (below average), the rest average, whichever source it is from."""
    data = load() if data is None else data
    return {pid: score / cut
            for table, cut in ((star_scores(data.get("stars") or {}), STARS_CUT),
                               (comment_scores(data.get("comments") or {}), COMMENTS_CUT),
                               (comment_scores(data.get("fifteensquared") or {}), COMMENTS_CUT))
            for pid, score in table.items()}


def band(score):
    loved, liked, average, mixed = BANDS
    return loved if score >= 1 else liked if score >= LIKED_CUT else mixed if score <= -LIKED_CUT else average


def ratings(data=None):
    """{puzzle id: "loved", "liked", "average" or "mixed"} for every puzzle solvers rated."""
    return {pid: band(score) for pid, score in scores(data).items()}


def main():
    data = load()
    rated = Counter()
    for pid, b in ratings(data).items():
        rated[pid.rpartition("-")[0], b] += 1
    for series in sorted({s for s, _ in rated}):
        n = [rated[series, b] for b in BANDS]
        print(f"{series:12s} {sum(n):6,} rated: " + ", ".join(f"{b} {k:,}" for b, k in zip(BANDS, n)))
    for series, puzzles in sorted([*(data.get("comments") or {}).items(), *(data.get("fifteensquared") or {}).items()]):
        share = icc(puzzles)
        need = f"{math.ceil((1 - share) / share)} comments" if share else "never"
        print(f"{series:12s} {len(puzzles):6,} with comments: {share:.1%} of a comment is the puzzle; trusted from {need}")


if __name__ == "__main__":
    main()
