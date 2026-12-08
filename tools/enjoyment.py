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
  ctc       {series: {number: [verdict, clues praised]}}   what Cracking the
            Cryptic said on film: 2 raved about the whole puzzle, 1 praised
            it, 0 said nothing of it, -1 complained (tools/ctc_verdict_prompt.md),
            and how many of its clues they praised. Being filmed is not praise.

ONE SCALE. Every source is put in the same unit, how much puzzles really differ,
and the four words go by where a puzzle stands among all the rated puzzles of
every paper together: the top tenth is loved, the rest of the top third liked,
the middle third average, the bottom third mixed. Rated on a random half of its
comments, a puzzle's other half came out above the middle for 84% of the loved,
66% of the liked, 49% of the average and 30% of the mixed (2026-12-08). Before
that the words were distances from usual, which made mixed the biggest group
(43%) and left the Toughie, with its whole stars, almost no average.

PAPERS. Some papers are better than others, but a paper's usual puzzle may start
above or below another's here (LEVEL) only on evidence from the same people
reading both, with a 95% interval under 0.35 either way, holding in both halves
of those people. One pair has met it: the same people commenting on the Times and
the Quick on Times for the Times (every other month, 2023-11 to 2026-11, 165 of
them often on both) praise the Quick 0.29 less (-0.62 to 0.00; -0.37 and -0.18 in
the halves; -0.17 with comment length held), so the Quick starts that much lower.
Their Sunday Times was too thin (0.82 more, give or take 0.6). The rest start
level. Tried: setters
who set for two papers under two names (the Toughie against the Guardian, -0.36
give or take 0.75: too wide), Big Dave's reviewers (they star the daily too, but
it has no hearts), and people commenting on two papers on fifteensquared
(SAME_PEOPLE, /enjoyment/ quotes it: clear on the Quiptic and the Everyman, which
have no hearts). Each blog's manners differ, so its raw share of praise says
nothing between blogs.

DIFFICULTY is not adjusted for. Inside a paper harder puzzles please more on the
Times (r 0.18) and the Toughie (0.12) and less on the Quick (-0.14): too little,
and not one direction. /enjoyment/ charts it.

CRACKING THE CRYPTIC counts as much as the fewest readers a puzzle is rated on
(MIN_TRUST), about twenty commenters for two people; it only ever moves a puzzle
the way they spoke, and less the more readers there are. Adding it to half a
puzzle's readers predicts the other half better: r 0.404 to 0.426 on 243 puzzles
the weight was chosen on, 0.370 to 0.388 on the 84 newest, kept aside. Where
too few readers wrote, it rates the puzzle alone.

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
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tools" / "data" / "enjoyment.json"

#: The series whose stars are more than noise (above).
STAR_SERIES = ("toughie",)
#: The words on the badge, most enjoyed first.
BANDS = ("loved", "liked", "average", "mixed")
#: The share of rated puzzles a puzzle must stand above to be loved, liked and average; the rest are mixed.
CUTS = (0.9, 2 / 3, 1 / 3)
#: How much Toughies really differ, and how much one reviewer's stars vary by chance, as variances (above).
STARS_REAL, STARS_NOISE = 0.33, 0.31
#: {series: how far its usual puzzle is above or below the usual of all}, in the one unit (PAPERS, above).
LEVEL = {"timesquick": -0.29}
#: How much more or less the same people praise another paper than the Guardian daily, commenting on
#: both on fifteensquared, with its 95% interval, in the one unit. Measured 2026-12-08, 2024-26.
SAME_PEOPLE = {"independent": (0.52, -0.04, 1.08), "quiptic": (-0.76, -1.21, -0.36), "everyman": (-1.19, -1.73, -0.68)}
#: Clues Cracking the Cryptic must praise to count as much as praising the puzzle.
CTC_CLUES = 4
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
    """{puzzle id: (score, trust)}: the stars above or below what its reviewers
    usually give, shrunk by their trust, in standard deviations of how puzzles
    really differ."""
    mean = reviewer_means(stars)
    out = {}
    for series, puzzles in stars.items():
        for number, ratings in puzzles.items():
            t = STARS_REAL / (STARS_REAL + STARS_NOISE / len(ratings))
            above = sum(n - mean[who] for who, n in ratings) / len(ratings)
            out[f"{series}-{number}"] = t * above / math.sqrt(STARS_REAL), t
    return out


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
    """{puzzle id: (score, trust)}: how far above or below usual the share who
    praised it is, shrunk by its trust, for every puzzle whose comments are
    worth trusting. The unit is one blog's: the standard deviation of how the
    puzzles of its most commented series really differ."""
    big = [p for p in comments.values() if len(p) >= SERIES_MIN]
    unit = math.sqrt(spread(max(big, key=len))[0]) if big else 0
    out = {}
    for series, puzzles in comments.items():
        if len(puzzles) < SERIES_MIN or not unit:
            continue
        share = icc(puzzles)
        for run in blocks(puzzles):
            usual = sum(k for _, _, k in run) / sum(c for _, c, _ in run)
            for number, c, k in run:
                t = trust(c, share)
                if t >= MIN_TRUST:
                    out[f"{series}-{number}"] = t * (k / c - usual) / unit, t
    return out


# ------------------------------------------------- Cracking the Cryptic

def ctc_liking(verdict, praised):
    """How much they liked it, -1 to 3: their verdict on the whole, and up to one more for clues they praised."""
    return verdict + min(1, praised / CTC_CLUES)


# --------------------------------------------------------------- ratings

def enjoyed(data):
    """{puzzle id: how much solvers enjoyed it} for every puzzle they rated, on
    the one scale: 0 is usual, 1 a standard deviation of how puzzles really differ."""
    read = {}
    for table in (star_scores(data.get("stars") or {}), comment_scores(data.get("comments") or {}),
                  comment_scores(data.get("fifteensquared") or {})):
        read.update(table)
    out = {pid: score for pid, (score, _) in read.items()}
    for series, puzzles in (data.get("ctc") or {}).items():
        for number, said in puzzles.items():
            pid = f"{series}-{number}"
            liking = ctc_liking(*said)
            if liking and (pid in read or said[0]):     # a clue or two they liked is no rating by itself
                # As one more measurement as good as MIN_TRUST's, whose share of the whole this is.
                t = read[pid][1] if pid in read else 0
                out[pid] = out.get(pid, 0) + liking * (1 - t) / (1 - t + MIN_TRUST / (1 - MIN_TRUST))
    return {pid: score + LEVEL.get(pid.rpartition("-")[0], 0) for pid, score in out.items()}


def scores(data=None):
    """{puzzle id: the share of rated puzzles, of every paper together, that solvers enjoyed less}."""
    got = enjoyed(load() if data is None else data)
    ranked = sorted(got.values())
    return {pid: (bisect_left(ranked, v) + bisect_right(ranked, v)) / 2 / len(ranked) for pid, v in got.items()}


def band(score):
    return next((word for word, cut in zip(BANDS, CUTS) if score >= cut), BANDS[-1])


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
