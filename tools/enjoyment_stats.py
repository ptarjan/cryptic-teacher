"""The counts behind the charts on /enjoyment/, and the one sentence under each.

Pure functions of the site index (idx["puzzles"]) and of the per-puzzle facts
the build already gathers (tools/showcase.py file_facts()["marks"]), so the page
is computed on the build and never typed in. Every takeaway is built from the
numbers it sits under; a chart too thin to say anything gets none.

The floors below decide which rows are drawn at all: a paper, setter or band
with fewer rated puzzles than its floor says too little to rank.
"""
from collections import Counter

#: Rated puzzles a paper needs before it is ranked against the others.
MIN_PAPER = 30
#: Rated puzzles in a difficulty band before it is compared.
MIN_BAND = 30
#: Rated puzzles a setter needs to be listed, and how many are listed.
MIN_SETTER = 20
TOP_SETTERS = 8
#: Explained clues a paper needs before its share of nice clues is drawn.
MIN_NICE_CLUES = 1000
#: Named clues needed before they are compared with the rest.
MIN_NAMED = 100
#: Shares closer than this (a fraction of the whole) are called about the same.
TIE = 0.03

#: What the app's popups say (app-teach.js NICE_CLUE and PICK_CLUE); the page
#: shows the marks as they look there, and tests/test_enjoyment.py holds the
#: two to one wording.
#: What each enjoyment word says, as the picker's tooltip and the label pages put it.
JOY_MEANING = {"loved": "much more than most", "liked": "more than most",
               "average": "about as much as most", "mixed": "less than most"}
NICE_SENTENCE = "A joke or pun, a witty definition and no wasted words"
PICK_SENTENCE = "Singled out by two or more solvers commenting on the puzzle"


def praise(counts):
    """The share of a paper's (or band's) rated puzzles that are loved or liked."""
    total = sum(counts.values())
    return (counts["loved"] + counts["liked"]) / total if total else 0.0


def tally(puzzles, key):
    """{key(p): Counter of joy words} over the rated puzzles; a key of None is skipped."""
    out = {}
    for p in puzzles:
        k = key(p)
        if p.get("joy") and k is not None:
            out.setdefault(k, Counter())[p["joy"]] += 1
    return out


def by_paper(puzzles):
    """{series: Counter(joy)}, every series with a rated puzzle."""
    return tally(puzzles, lambda p: p.get("series"))


def by_band(puzzles):
    """{band: Counter(joy)} over rated puzzles that also have a difficulty badge."""
    return tally(puzzles, lambda p: (p.get("difficulty") or {}).get("band"))


def by_setter(puzzles):
    """The TOP_SETTERS setters with at least MIN_SETTER rated puzzles, the most
    often loved or liked first: [(setter, Counter(joy))]."""
    rows = [(s, c) for s, c in tally(puzzles, lambda p: (p.get("setter") or "").strip() or None).items()
            if sum(c.values()) >= MIN_SETTER]
    rows.sort(key=lambda r: (-praise(r[1]), -sum(r[1].values()), r[0]))
    return rows[:TOP_SETTERS]


def named_split(facts):
    """(named clues, named that are nice, other clues, other that are nice),
    over the puzzles where solvers named at least one clue."""
    out = Counter()
    for f in facts:
        m = f.get("marks")
        if m:
            for k in ("named_clues", "named_nice", "other_clues", "other_nice"):
                out[k] += m[k]
    return out["named_clues"], out["named_nice"], out["other_clues"], out["other_nice"]


def nice_by_paper(facts):
    """{series: (explained clues, nice ones)}, for papers with MIN_NICE_CLUES clues."""
    out = {}
    for f in facts:
        m = f.get("marks")
        if m:
            c, n = out.get(f["series"], (0, 0))
            out[f["series"]] = (c + m["clues"], n + m["nice"])
    return {s: v for s, v in out.items() if v[0] >= MIN_NICE_CLUES}


def pct(x):
    """A share as a percentage: whole numbers, one decimal under 10%."""
    return f"{100 * x:.1f}%" if 0 < x < 0.095 else f"{100 * x:.0f}%"


# ---------------------------------------------------------------- takeaways

def paper_takeaway(papers, name):
    """Which paper's puzzles solvers praise most and least, among those with MIN_PAPER rated."""
    ranked = sorted(((praise(c), s) for s, c in papers.items() if sum(c.values()) >= MIN_PAPER), reverse=True)
    if len(ranked) < 2:
        return ""
    (hi, a), (lo, b) = ranked[0], ranked[-1]
    return (f"Among papers with at least {MIN_PAPER} rated puzzles, {pct(hi)} of the {name(a)}'s are loved or "
            f"liked, the most, and {pct(lo)} of the {name(b)}'s, the fewest.")


def band_takeaway(bands, order):
    """Whether harder puzzles are praised more, comparing the easiest and hardest
    band with at least MIN_BAND rated puzzles. `order` is the bands, easiest first."""
    have = [b for b in order if sum(bands.get(b, {}).values()) >= MIN_BAND]
    if len(have) < 2:
        return ""
    easy, hard = have[0], have[-1]
    e, h = praise(bands[easy]), praise(bands[hard])
    both = f"{pct(h)} of {hard.lower()} puzzles are loved or liked, against {pct(e)} of {easy.lower()} ones"
    if h - e > TIE:
        return f"Harder puzzles are praised more often: {both}."
    if e - h > TIE:
        return f"Harder puzzles are praised less often: {both}."
    return f"Not much difference: {both}."


def setter_takeaway(rows):
    if not rows:
        return ""
    s, c = rows[0]
    return (f"Among setters with at least {MIN_SETTER} rated puzzles, {s} is loved or liked most often: "
            f"{pct(praise(c))} of {sum(c.values())} puzzles.")


def named_takeaway(split):
    nc, nn, oc, on = split
    if nc < MIN_NAMED or not oc or not nn:
        return ""
    named, other = nn / nc, on / oc
    both = f"{pct(named)} of the clues solvers named carry the mark, against {pct(other)} of the other clues"
    if other and named / other >= 1.2:
        return f"Clues solvers named carry the mark {named / other:.1f} times as often: {both}."
    return f"The mark is no more common on clues solvers named: {both}."


def nice_paper_takeaway(papers, name):
    ranked = sorted(((n / c, s) for s, (c, n) in papers.items()), reverse=True)
    if len(ranked) < 2:
        return ""
    (hi, a), (lo, b) = ranked[0], ranked[-1]
    return (f"Among papers with at least {MIN_NICE_CLUES:,} explained clues, the {name(a)} has the highest share "
            f"of nice clues, {pct(hi)}, and the {name(b)} the lowest, {pct(lo)}.")
