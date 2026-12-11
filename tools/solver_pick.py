"""The "Solvers' pick" mark: a clue that two or more commenters, or Cracking the Cryptic, singled out.

Readers of Times for the Times and fifteensquared name the clues they liked best
("COD: PLOUGHSHARE", "my favourites were 9d, 24a", "particularly liked 14ac").
A clue named by MIN_NAMES different commenters of its own puzzle's thread is a
pick. So is one Cracking the Cryptic praised as they solved it on film (the CTC
table, from tools/data/ctc_reasons.json): two expert solvers speaking for
themselves, so theirs needs nobody else's. It is measured, never predicted: a puzzle's file says nothing of it.
tools/enjoyment_gather.py reads the cached blog comments with find_cod and
find_listed below and writes tools/data/solver_picks.json,

    {blog or CTC: {series: {number: ["12-across", "3-down", ...]}}}

clue ids only. Commenters' names are read to count a person once, and are never
written. fetch_puzzle.browser_annotation adds `pick: true` to a picked clue's
annotation at build, and the page draws it with the Nice clue mark, at the
walkthrough step that already gives the answer, so it cannot tip off a solver.

Measured on Times for the Times (MEASURED below; /enjoyment/ quotes it): namings
checked by eye, and a clue named in one random half of a puzzle's comments named
in the other half, against chance. Not a craft score: solvers also favour long
answers.

    python3 tools/solver_pick.py          # counts per source
"""
import json
import re
from collections import defaultdict
from pathlib import Path
import validate_base

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "tools" / "data" / "solver_picks.json"

#: Commenters who must name a clue for it to be a pick.
MIN_NAMES = 2

#: The blogs whose comments are read, by the key of the file above.
BLOGS = {"timesforthetimes": "Times for the Times", "fifteensquared": "fifteensquared"}

#: Cracking the Cryptic's key in the file above, whose praise is a pick by itself.
CTC = "crackingthecryptic"

#: What was measured on Times for the Times, and when: of `checked` namings read
#: by eye, `right` were right; a clue named in one random half of a puzzle's
#: comments was named in the other half `same_half` percent of the time against
#: `chance` percent by chance.
MEASURED = {"date": "2026-12-07", "checked": 70, "right": 66, "same_half": 38, "chance": 12}

# ------------------------------------------------------------------ cues

CUE_STRICT = re.compile(r"\bC[oO]Ds?\b|\bcod\b(?= (?:to|goes|was|is|for me|\d))|\b[Cc]lues? of the (?:day|week|puzzle)\b|\bCOTD\b|\bCo[Tt]D\b")
CUE_FAV = re.compile(r"\b(?:favou?rites?|favs?|faves?|best clues?|top clues?|pick of the (?:bunch|clues|day|crop)|standouts?|stand-outs?|star clue|podium)\b", re.I)
#: fifteensquared's commenters also tick or "particularly like" a clue.
CUE_LISTED = re.compile(r"\b(?:favou?rites?|fav|favs|faves?|COD|CoD|COTD|CotD|[Cc]lues? of the day|best clues?|top clues?|star clue|podium|stand-?outs?|[Tt]op picks?|[Tt]icks?|[Ll]iked|[Ll]oved)\b")
STRONG = re.compile(r"favou?rite|\bfavs?\b|fave|cod\b|cotd|clues? of the day|best clue|top clue|star clue|stand-?out|podium|top pick", re.I)
#: Other things said in the same sentence that are not a clue's answer.
TAG = re.compile(r"\b(?:LOI|FOI|POI|WOD|WOTD|SOI|NHO|DNF|MER|LTI|COD|last (?:one )?in|first (?:one )?in|word of the day|time)\b")
BOUND = re.compile(r"(?<=[.!?;])\s+(?=[A-Z0-9“\"‘(])|\n+")
SENTENCE = re.compile(r"(?<=[.!?;])\s+|\n+")
NEG = re.compile(r"\b(?:least|no|not|isn.t|wasn.t|without a|can.t|hard to|difficult to|second|runner)\s*(?:a |my |an |pick a |choose a |runner.up )?$", re.I)
NEG_LISTED = re.compile(r"(?:n[’']t|\bnot|\bnever|\bleast|\bno|\bless|\bun|\bnor)\W+(?:\w+\W+){0,2}$", re.I)
JOIN = re.compile(r"^(?:\s|,|&|/|\+|;|and|or|with|plus|followed by|closely|also|then|the|for|to|maybe|joint|possibly|\(|\)|[‘’'\"“”])*$", re.I)
BAD = re.compile(r"\b(?:but|although|though|not|except|failed|couldn.t|didn.t|LOI|FOI|NHO|parse|parsing|struggled|unknown|new|last|wasn.t|isn.t|thanks?|because|whereas|until|after|while|despite)\b|@", re.I)
OTHER_FAV = re.compile(r"favou?rite\s+(?:\w+\s+)?(?:setters?|word|words|song|songs|film|films|book|books|band|poem|poet|author|actor|place|food|type|types|composer|opera|musical|programme|show|novel|bird|beer|wine|pub|city|game|tipple|drink|character|days?|bloggers?|kind|sort|form|instrument|holiday|pace|one of|things?|piece|artist|painting|team|player|singer|album|track|meal|dish|series|version|line|quote|joke|device|crossword|crosswords|puzzles?|TV|recipe|restaurant|subject|aunt|uncle)", re.I)
AFTER_CUE = re.compile(r"\b(?:until|before|after|but|though|not|also|unless|because|as it|had|when|LOI|liked?|enjoyed|struggled|last|thought)\b")


def cued(text, blog):
    """Whether a comment could name a clue at all: the cheap test before Names is built."""
    if blog == "fifteensquared":
        return bool(CUE_LISTED.search(text))
    return bool(CUE_STRICT.search(text) or CUE_FAV.search(text))


# ----------------------------------------------------------------- names

class Names:
    """The answers and grid references of one puzzle's clues, as a commenter writes them."""

    REF = re.compile(r"(?<![\w:.])(\d{1,2})\s?-?(across|down|ac\b|dn\b|a\b|d\b)", re.I)
    BARE = re.compile(r"(?:^|\s|\()(\d{1,2})(?=[\s,.;)]|$)(?!\s*(?:min|sec|hour|:|year|%|/|\.\d))")

    def __init__(self, answers):
        """`answers`: [(clue id "12-across", its answer)]."""
        self.n = []
        self.refs = {}
        self.lone = {}
        for eid, answer in answers:
            letters = validate_base.letters(answer)
            num, direction = eid.split("-")[:2]
            self.refs[(int(num), direction[0])] = eid
            self.lone.setdefault(int(num), []).append(eid)
            if len(letters) >= 3:
                pat = r"(?<![A-Za-z])" + r"[\s\-'’]{0,2}".join(letters) + r"(?![A-Za-z])"
                self.n.append((eid, re.compile(pat), re.compile(pat, re.I) if len(letters) >= 5 else None))

    def spans(self, s, loose=True):
        """[(start, end, clue id)] of every clue named in s, longest first at a spot."""
        out = []
        for eid, caps, anyc in self.n:
            for m in (anyc if (loose and anyc) else caps).finditer(s):
                out.append((m.start(), m.end(), eid))
        for m in self.REF.finditer(s):
            k = (int(m.group(1)), m.group(2)[0].lower())
            if k in self.refs:
                out.append((m.start(), m.end(), self.refs[k]))
        out.sort(key=lambda x: (x[0], -x[1]))
        keep, last = [], -1
        for x in out:
            if x[0] >= last:
                keep.append(x)
                last = x[1]
        return keep

    def bare(self, s):
        """A lone clue number ("COD 14") that only one clue answers to."""
        for m in self.BARE.finditer(s):
            k = self.lone.get(int(m.group(1)), [])
            if len(k) == 1:
                return m.start(1), m.end(1), k[0]
        return None


def find_cod(text, names, cue, reach=40, back=30):
    """The clue ids a comment names next to `cue` (CUE_STRICT or CUE_FAV): the
    answer or grid reference that follows the cue closely, or failing that the
    one just before it, in the same sentence with no other tag (LOI, WOD ...)
    between."""
    got = []
    for s in BOUND.split(text):
        for m in cue.finditer(s):
            if cue is CUE_FAV and OTHER_FAV.match(s, m.start()):
                continue
            if NEG.search(s[max(0, m.start() - 22):m.start()]):
                continue
            sp = names.spans(s)
            fwd = [x for x in sp if x[0] >= m.end()]
            hit = []
            if fwd and fwd[0][0] - m.end() <= reach:
                gap = s[m.end():fwd[0][0]]
                g2 = re.sub(r"^\s*(?:&|and|/|,)\s*(?:WOD|LOI|FOI|POI|WOTD)\b", "", gap)
                if not TAG.search(g2) and not AFTER_CUE.search(g2):
                    hit = [fwd[0]]
                    for x in fwd[1:4]:
                        if JOIN.match(s[hit[-1][1]:x[0]]):
                            hit.append(x)
                        else:
                            break
            if not hit:
                b = names.bare(s[m.end():m.end() + 22])
                if b and not TAG.search(s[m.end():m.end() + b[0]]) and re.fullmatch(
                        r"[\s:,\-–—]*(?:(?:was|is|to|goes|for me|has to be|must be|:|-)\s*)*", s[m.end():m.end() + b[0]]):
                    hit = [(0, 0, b[2])]
            if not hit:
                bk = [x for x in sp if x[1] <= m.start()]
                if bk and m.start() - bk[-1][1] <= back:
                    gap = s[bk[-1][1]:m.start()]
                    if not TAG.search(gap) and not re.search(r"\b(?:but|not|until|although|though|then)\b|[:(]", gap):
                        hit = [bk[-1]]
                        for x in reversed(bk[:-1][-3:]):
                            j = s[x[1]:hit[0][0]]
                            if re.fullmatch(r"\s*(?:,|&|/|and|, and)\s*", j) and re.search(
                                    r"\b(?:CODs|joint|both|favou?rites|were|are)\b", s[bk[-1][1]:m.end()]):
                                hit.insert(0, x)
                            else:
                                break
            if hit:
                got.extend(x[2] for x in hit)
                break  # one cue a sentence
    return got


def find_listed(text, names):
    """The clue ids a fifteensquared comment lists as liked: whatever follows a
    cue ("my favourites were 9d, 24a", "I liked GENTILITY and 4d"), each
    answer or reference within a few words of the last, with nothing that takes
    the praise back in between; and for a strong cue ("favourite") the answer
    just before it."""
    got = []
    for s in SENTENCE.split(text):
        ms = [m for m in CUE_LISTED.finditer(s)
              if not NEG_LISTED.search(s[max(0, m.start() - 24):m.start()]) and not OTHER_FAV.match(s, m.start())]
        if not ms:
            continue
        sp = names.spans(s)
        for m in ms:
            hit, at = [], m.end()
            for x in sp:
                if x[0] < m.end():
                    continue
                gap = s[at:x[0]]
                if len(gap) > (30 if not hit else 45) or BAD.search(gap):
                    break
                hit.append(x[2])
                at = x[1]
            if not hit and STRONG.match(m.group()):
                bk = [x for x in sp if x[1] <= m.start()]
                if bk and m.start() - bk[-1][1] <= 35 and not BAD.search(s[bk[-1][1]:m.start()]):
                    hit = [bk[-1][2]]
                    j = bk[-1][0]
                    for x in reversed(bk[:-1]):
                        if re.fullmatch(r"\s*(?:,|&|/|and|, and|\+)\s*", s[x[1]:j]):
                            hit.append(x[2])
                            j = x[0]
                        else:
                            break
            got.extend(hit)
    return got


def find(text, names, blog):
    """The set of clue ids one comment names."""
    if blog == "fifteensquared":
        return set(find_listed(text, names))
    return {e for cue in (CUE_STRICT, CUE_FAV) if cue.search(text) for e in find_cod(text, names, cue)}


# ----------------------------------------------------------------- tally

class Tally:
    """Which commenters named which clue, puzzle by puzzle, for one blog. Comments are kept
    only if they carry a cue; the puzzles' answers are read in table(), one puzzle at a time."""

    def __init__(self, blog):
        self.blog = blog
        self.cued = defaultdict(list)   # puzzle id -> [(commenter, text)]

    def add(self, pid, who, text):
        """One comment on puzzle `pid` by `who` (a name, or a unique stand-in for an anonymous one)."""
        if cued(text, self.blog):
            self.cued[pid].append((who, text))

    def table(self, answers_of):
        """{series: {number: [clue ids named by MIN_NAMES or more commenters]}}: no names.
        answers_of(puzzle id) is the puzzle's [(clue id, answer)]."""
        out = {}
        for pid, comments in self.cued.items():
            names = Names(answers_of(pid))
            voters = defaultdict(set)
            for who, text in comments:
                for eid in find(text, names, self.blog):
                    voters[eid].add(who)
            picked = sorted((e for e, who in voters.items() if len(who) >= MIN_NAMES),
                            key=lambda e: (int(e.split("-")[0]), e))
            if picked:
                series, _, number = pid.rpartition("-")
                out.setdefault(series, {})[number] = picked
        return out


# ------------------------------------------------------------------ file

def load(path=DATA):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def flatten(data):
    """{puzzle id: {clue ids}} of every source in the file."""
    out = defaultdict(set)
    for table in data.values():
        for series, puzzles in table.items():
            for number, clues in puzzles.items():
                out[f"{series}-{number}"].update(clues)
    return dict(out)


_FLAT = {}


def picks(pid, data=None):
    """The clue ids ("12-across") of puzzle `pid` that solvers picked. The file
    is read once; pass `data` to ask of another table."""
    if data is not None:
        return flatten(data).get(pid, set())
    if "flat" not in _FLAT:
        _FLAT["flat"] = flatten(load())
    return _FLAT["flat"].get(pid, set())


def main():
    data = load()
    for blog, table in sorted(data.items()):
        for series, puzzles in sorted(table.items()):
            print(f"{blog:16s} {series:12s} {len(puzzles):6,} puzzles, {sum(map(len, puzzles.values())):6,} clues")


if __name__ == "__main__":
    main()
