"""The counts behind the charts on /enjoyment/, and the one sentence under each.

Pure functions of the site index (idx["puzzles"]) and of the per-puzzle facts
the build already gathers (tools/showcase.py file_facts()["marks"]), so the page
is computed on the build and never typed in. Every takeaway is built from the
numbers it sits under; a chart too thin to say anything gets none.

The floors below decide which rows are drawn at all: a paper, setter or band
with fewer rated puzzles than its floor says too little to rank.
"""
from collections import Counter

#: The thirds of a paper's rated puzzles, easiest first, and how many each needs to be compared.
THIRDS = ("easiest", "middle", "hardest")
MIN_THIRD = 60
#: Rated puzzles a setter needs to be listed, and how many are listed.
MIN_SETTER = 20
TOP_SETTERS = 8
#: Named clues needed before they are compared with the rest.
MIN_NAMED = 100
#: Shares closer than this (a fraction of the whole) are called about the same.
TIE = 0.06

#: What each enjoyment word says, as the picker's tooltip and the label pages put it.
JOY_MEANING = {"loved": "much more than most", "liked": "more than most",
               "average": "about as much as most", "mixed": "less than most"}
#: What the app's popups say (app-teach.js NICE_CLUE and PICK_CLUE); the page
#: shows the marks as they look there, and tests/test_enjoyment_page.py holds the
#: two to one wording.
NICE_SENTENCE = "A witty clue with no wasted words, or one where every word is both definition and wordplay"
PICK_SENTENCE = "Singled out by two or more solvers commenting on the puzzle, or by Cracking the Cryptic"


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


def by_difficulty(puzzles):
    """[(series, [Counter(joy) of its easiest, middle and hardest third])], for papers with
    MIN_THIRD rated puzzles in each, most rated first. A paper's own thirds, since papers
    differ in difficulty and in who rates them."""
    of = {}
    for p in puzzles:
        index = (p.get("difficulty") or {}).get("index")
        if p.get("joy") and index is not None:
            of.setdefault(p["series"], []).append((index, p["joy"]))
    out = []
    for series, rows in sorted(of.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        n = len(rows)
        if n >= MIN_THIRD * len(THIRDS):
            rows.sort()
            out.append((series, [Counter(joy for _, joy in rows[n * i // 3:n * (i + 1) // 3]) for i in range(3)]))
    return out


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


def nice_counts(facts):
    """(explained clues, those that carry the Nice clue mark)."""
    marks = [f["marks"] for f in facts if f.get("marks")]
    return sum(m["clues"] for m in marks), sum(m["nice"] for m in marks)


def pct(x):
    """A share as a percentage: whole numbers, one decimal under 10%."""
    return f"{100 * x:.1f}%" if 0 < x < 0.095 else f"{100 * x:.0f}%"


# ---------------------------------------------------------------- takeaways

def listed(names):
    """Names as prose: "a", "a and b", "a, b and c"."""
    return ", ".join(names[:-1]) + " and " + names[-1] if len(names) > 1 else "".join(names)


def difficulty_takeaway(papers, name):
    """On which papers the hardest third is enjoyed more than the easiest, less, or as much."""
    more, less, same = [], [], []
    for series, (easy, _, hard) in papers:
        e, h = praise(easy), praise(hard)
        said = f"the {name(series)} (loved or liked: {pct(h)} of the hardest third, {pct(e)} of the easiest)"
        (more if h - e > TIE else less if e - h > TIE else same).append(said)
    out = [f"{what} on {listed(where)}." for what, where in (
        ("Harder puzzles are enjoyed more", more), ("Easier puzzles are enjoyed more", less),
        ("It makes little difference", same)) if where]
    return " ".join(out)


def same_people_takeaway(table, base, name):
    """What the same people say of two papers: `table` is enjoyment.SAME_PEOPLE, against `base`."""
    less = [f"the {name(s)}" for s, (_, _, hi) in table.items() if hi < 0]
    more = [f"the {name(s)}" for s, (_, lo, _) in table.items() if lo > 0]
    same = [f"the {name(s)}" for s, (_, lo, hi) in table.items() if lo <= 0 <= hi]
    out = []
    if less:
        out.append(f"praise {listed(less)} less often than the {name(base)}")
    if more:
        out.append(f"praise {listed(more)} more often than the {name(base)}")
    if same:
        out.append(f"show no clear preference between {listed(same)} and the {name(base)}")
    return f"People who comment on both {listed(out)}." if out else ""


def nice_takeaway(counts):
    clues, nice = counts
    return f"{pct(nice / clues)} of the {clues:,} clues we have explained carry the mark." if clues else ""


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

