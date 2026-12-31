#!/usr/bin/env python3
"""Fill the social card with a real clue and its real hint ladder.

The card used to be a crossword grid beside the tagline. A grid says "crossword"
and stops there — it shows the thing people already know they find impenetrable.
What this site actually does is take one clue apart, and that is a picture: the
clue, the definition marked, the indicator marked, the letters found where they
were hiding, and the answer still covered up. Someone who has never solved a
cryptic can read the whole card in four seconds and know both what the site is
and that the trick is learnable.

Everything on it comes out of a published puzzle. Nothing here is retyped — the
wording of the rungs is the app's own, the family labels and blurbs are read
from tools/clue_types.py, the list app.js reads too, and the clue, definition,
indicator and hidden span are read from the annotation. A card that disagrees
with the app is a build error rather than a thing nobody noticed. The highlight
in particular is computed, not marked up: it finds where the answer's letters
actually sit inside the clue and fails if they don't.

Every puzzle page gets its own card, showing the best clue in that puzzle
(2026-08-08). One shared card meant a hundred pages unfurling as the same
picture of somebody else's crossword; the clue on the card is now from the
puzzle you are actually sharing. "Best" is decided by score(), and it is a
question about the PICTURE rather than about the clue's merit as a clue — these
are published setters, so soundness is a given and what varies is whether the
mechanism survives being looked at for four seconds in a thumbnail. A clue
qualifies only if its mechanism is visible in a still image: the answer's
letters underlined where they hide, or the anagram fodder shown unscrambled, or
failing those an indicator to point at. An unqualified puzzle keeps the site
card rather than shipping a weak one.

The answer is the one thing every card withholds, so no card may contain it —
check_no_answer() enforces that on the rendered HTML, because the rungs are
assembled from annotation prose that frequently does give it away.

Usage:
  python3 tools/make_og_card.py                    # site card, in tools/og_card.html
  python3 tools/make_og_card.py 30066              # best clue in one puzzle
  python3 tools/make_og_card.py 30066 4-down       # a clue you picked yourself
  python3 tools/make_og_card.py --out /tmp/c.html 30066
  python3 tools/make_og_card.py --stale            # puzzles whose card needs drawing
  python3 tools/make_og_card.py --out-dir /tmp/o 30066 30067   # many, one process
  python3 tools/make_og_card.py --record 30066 /tmp/o/30066.html  # note it as drawn
  python3 tools/make_og_card.py --prune            # delete cards no puzzle gets any more
"""
import hashlib
import html
import json
import re
import sys
from pathlib import Path
import site_words
from annotation import whole_anagram  # tools/annotation.py
import clue_types
import quotes  # curl(): clue text is stored straight, shown curled
from fetch_puzzle import puzzle_files  # one glob, one reader, one puzzles/ for every tool
from puzzle_io import blog_facts_for, read_puzzle_view  # one glob, one reader, one puzzles/ for every tool
from shims import blog_annotation, with_blog_facts  # one glob, one reader, one puzzles/ for every tool
import puzzle_paths
import az_letters
from az_letters import letters  # an answer's A-Z, accents folded
from groups import entry_id

REPO = Path(__file__).resolve().parent.parent
CARD = REPO / "tools" / "og_card.html"
# Quiptic 1,393 3D: "Woman found in Oregon or Maine (5)" — five short words, a
# definition anyone can check, and NORMA sitting across the state line. This is
# the card for the homepage and for any puzzle that has no card of its own.
DEFAULT_PUZZLE = "quiptic-1393"
DEFAULT_ENTRY = "3-down"

def first_sentence(text):
    """The head of a blurb: enough for a thumbnail, still the app's own words."""
    head = re.split(r"\s+—\s+|(?<=[.!?])\s+", text.strip())[0].rstrip(".") + "."
    # The clue beside it is set from a newspaper's own copy, curly quotes and
    # all; a straight apostrophe in our prose two lines below it looks like a
    # rendering fault rather than a choice.
    return head.replace("'", "’")


# Every "number" below is really a puzzle ID ("cryptic-30089") — the key a file
# is named by. The number is what the CARD prints; this is what finds it.
def puzzle_file(pid):
    """The puzzle a card is drawn from, named by its id.

    The id spells the file rather than being resolved from a bare number: a
    card is filed under og/<pid>.png and remembered under the same key, so a
    number that matched two series would put one paper's grid on the other
    paper's card.
    """
    path = puzzle_paths.find(pid)
    if path is None:
        raise SystemExit(f"no puzzle {pid} in {puzzle_paths.PUZZLE_DIR}")
    return path


def with_blog_standins(puz):
    """A COPY of an already viewed puzzle (with_blog_facts applied) in which a
    blog's marked-up facts stand in for any clue we have not annotated, so a
    puzzle the blogs explain gets a card of its own.

    A copy, not the puzzle itself: the static page tells our hints from a
    blog's by whether `annotation` is set, so the caller's puzzle must keep
    it unset."""
    entries = [{**e, "annotation": blog_annotation(e, puz)} if not e.get("annotation") and e.get("blog") else e
               for e in puz["entries"]]
    return {**puz, "entries": entries}


def load(pid, path=None):
    """The puzzle as a card is drawn from it: viewed, with blog facts and their
    stand-in annotations (with_blog_standins). `path` is its file where the
    caller has it, else found from the id."""
    return with_blog_standins(with_blog_facts(read_puzzle_view(path or puzzle_file(pid))))


#: How many of the newest blog-only puzzles get a card of their own. The cards
#: ship inside the Pages artifact, which GitHub caps at 1 GB; it is ~385 MB
#: without them and a card is ~70 KB, so all ~30,000 would not fit. The rest
#: unfurl as the site card.
BLOG_CARDS = 2500

#: How many days back from today a puzzle's date may be for it to get a card of its own; an
#: older one, or one with no date, unfurls as the site card. None (now) gives every puzzle one.
#: It was 365 on 2026-12-10, to shrink a 7.1 GB site (~96,000 cards, 2.2 GB) in the hope of
#: ending Pages deploy stalls; the deploys stalled anyway and the cards were put back.
CARD_DAYS = None


def recent(ids):
    """The ids, in order, of the puzzles recent enough for a card (CARD_DAYS)."""
    import datetime

    import series
    if CARD_DAYS is None or not ids:
        return ids
    oldest = datetime.date.today() - datetime.timedelta(days=CARD_DAYS)
    rows = json.loads((puzzle_paths.PUZZLE_DIR / "index.json").read_text(encoding="utf-8"))["puzzles"]
    new = {p["id"] for p in rows if (series.puzzle_day(p) or datetime.date.min) >= oldest}
    return [pid for pid in ids if pid in new]


def blog_card_ids():
    """The newest BLOG_CARDS puzzles that only a blog explains, newest first."""
    import datetime

    import series
    rows = [p for p in json.loads((puzzle_paths.PUZZLE_DIR / "index.json").read_text(encoding="utf-8"))["puzzles"]
            if not p.get("annotated") and blog_facts_for(p)]
    rows.sort(key=lambda p: series.puzzle_day(p) or datetime.date.min, reverse=True)
    return [p["id"] for p in rows[:BLOG_CARDS]]


def norm(s):
    return (s.replace("’", "'").replace("‘", "'")
             .replace("–", "-").replace("—", "-").lower())


def span_of(clue, phrase, start=0):
    """Where `phrase` sits in `clue`, tolerant of the typographic apostrophes and
    dashes the papers use and the annotations sometimes don't."""
    i = norm(clue).find(norm(phrase), start)
    if i < 0:
        raise SystemExit(f"og card: {phrase!r} is not in the clue {clue!r}")
    return i, i + len(phrase)


def hidden_span(clue, fragment, answer):
    """Where the answer's letters lie inside the fragment, spaces and all.

    Computed rather than declared: this is the one part of the card that makes a
    factual claim about the clue's letters, so it is checked against them. A
    hidden word runs contiguously once you ignore everything that isn't a letter,
    which is exactly what makes it findable in the first place.
    """
    fs, fe = span_of(clue, fragment)
    letters = [i for i in range(fs, fe) if clue[i].isalpha()]
    want = az_letters.letters(answer)
    if not want:                # an answer of digits hides no letters
        raise SystemExit(f"og card: {answer!r} has no letters to find in {fragment!r}")
    for k in range(len(letters) - len(want) + 1):
        run = letters[k:k + len(want)]
        if "".join(clue[i] for i in run).upper() == want:
            return run[0], run[-1] + 1
    raise SystemExit(f"og card: {answer!r} is not hidden in {fragment!r} — the "
                     "card's whole point is that it is, so this is a real error")


def marked_clue(clue, marks):
    """The clue with non-overlapping spans wrapped. Overlap is a design error, so
    it raises rather than nesting tags and rendering something misleading."""
    clue = quotes.curl(clue)        # one for one, so the marks' offsets hold
    marks = sorted(marks)
    for (_, prev_end, _), (start, _, _) in zip(marks, marks[1:]):
        if start < prev_end:
            raise SystemExit("og card: two marks overlap in the clue")
    out, at = [], 0
    for start, end, cls in marks:
        out.append(html.escape(clue[at:start]))
        out.append(f'<mark class="{cls}">{html.escape(clue[start:end])}</mark>')
        at = end
    out.append(html.escape(clue[at:]))
    return "".join(out)


def bare_clue(entry):
    """The clue's words, and its enumeration as printed: "(5,4)", or ""."""
    clue = entry["clue"]
    return clue.get("text", ""), (f"({clue['enumeration']})" if clue.get("enumeration") else "")


def plan(entry):
    """What this clue's card would show, or None if it can't carry one.

    Three things can make a mechanism visible in a still picture, and a clue
    needs at least one of them: the answer's own letters underlined where they
    hide, the anagram fodder laid out unscrambled, or an indicator word to point
    at. Everything else — a charade with no indicator, say — is a card that just
    reprints a clue and marks the definition, which teaches nobody anything they
    couldn't have guessed.
    """
    ann = entry.get("annotation") or {}
    if not ann.get("definitions") or not ann.get("answer") or not entry["clue"].get("text"):
        return None
    clue, enum = bare_clue(entry)
    if len(clue) > 78:
        return None                                 # no type size makes this fit
    t = ann.get("type") or []
    p = {"clue": clue, "ann": ann, "hidden": None, "fodder": None, "partial": False,
         "indicator": None, "indicators": [], "family": clue_types.family_of(t),
         "enumeration": enum}
    try:
        d = ann["definitions"][0]
        if clue[d["at"]:d["at"] + len(d["text"])] != d["text"]:
            raise SystemExit(f"og card: definition {d['text']!r} is not at {d['at']} "
                             f"in the clue {clue!r}")
        p["definition"] = (d["at"], d["at"] + len(d["text"]))
        for ind in ann.get("indicators") or []:
            p["indicator"] = p["indicator"] or ind["text"]
            span_of(clue, ind["text"])              # must be quotable from the clue
            p["indicators"].append(ind["text"])
        if "hidden_word" in t and "reversal" not in t:
            block = next((b for b in ann.get("blocks") or []
                          if b.get("clueFragment")), None)
            if block:
                p["hidden"] = hidden_span(clue, block["clueFragment"], ann["answer"])
        fodder = (whole_anagram(ann) or "").strip()
        # A fodder line is only worth showing when it is the whole story. With a
        # second mechanism stacked on top, the letters on the card are not the
        # letters that get shuffled, and a card that shows the wrong ones is
        # worse than a card that shows none.
        # And only when the reader can find every one of those letters on the
        # card. Plenty of "anagram" annotations quietly substitute first: 30,079's
        # fodder is CRUELLY AT MAN, but the clue says "crew", and a rung reading
        # "Rearrange CRUELLY AT MAN" over a clue with no MAN in it asks the reader to
        # take a step the picture never shows. Such a clue keeps its indicator rung.
        if fodder and t == ["anagram"] and all(
                re.search(rf"(?<![A-Za-z]){w}(?![A-Za-z])", clue, re.I)
                for w in re.findall(r"[A-Za-z]+", fodder)):
            p["fodder"] = fodder
        elif "anagram" in t:
            p["fodder"], p["partial"] = clue_fodder(clue, ann, fodder, t == ["anagram"])
        if p["fodder"] and not re.search(r"[A-Za-z]", p["fodder"]):
            # Greek letters or figures: no words of the clue for a rung to point at.
            p["fodder"], p["partial"] = None, False
        if p["fodder"] and p["indicators"]:
            # The indicator that shuffles is the one marked for the anagram,
            # else the one touching its letters; the others do the rest of a
            # compound clue's work. Located by its first and last words, since
            # a comma in the clue can sit between words the fodder writes side
            # by side.
            shufflers = [i["text"] for i in ann["indicators"] if i.get("for") == "anagram"]
            words = re.findall(r"[A-Za-z]+", p["fodder"])
            fs = (span_of(clue, words[0])[0], span_of(clue, words[-1])[1])
            p["indicator"] = min(shufflers or p["indicators"], key=lambda i: min(
                abs(span_of(clue, i)[0] - fs[1]), abs(fs[0] - span_of(clue, i)[1])))
    except SystemExit:
        return None                                 # annotation and clue disagree
    if not (p["hidden"] or p["fodder"] or p["indicator"]):
        return None
    return p


def clue_fodder(clue, ann, fodder, whole):
    """The anagram's letters as the clue's own words, or (None, False).

    An annotation often stores the fodder as one run ("LAKELAVA") or not at
    all, and the card must quote words the reader can see. So the blocks are
    read instead: in a pure anagram, blocks whose clue words spell the fodder
    exactly; in a compound one, the single block whose clue words rearrange to
    its letters. The second returns partial=True, because those letters are
    only part of the answer.
    """
    blocks = [b for b in ann.get("blocks") or [] if b.get("clueFragment")]
    if whole:
        if fodder and blocks \
                and "".join(letters(b["clueFragment"]) for b in blocks) == letters(fodder) \
                and all(letters(b["clueFragment"]) == letters(b.get("gives")) for b in blocks):
            # Each piece must be in the clue, in order; they need not touch.
            at = 0
            for b in blocks:
                at = norm(clue).find(norm(b["clueFragment"]), at)
                if at < 0:
                    return None, False
            return " ".join(b["clueFragment"] for b in blocks), False
        return None, False
    for b in blocks:
        f, g = letters(b["clueFragment"]), letters(b.get("gives"))
        if len(f) > 3 and f != g and sorted(f) == sorted(g) \
                and norm(b["clueFragment"]) in norm(clue):
            return b["clueFragment"], True
    return None, False


def score(entry, p):
    """How good a PICTURE this clue makes. Higher is better; ties break on id.

    Not a judgement of the clue — these are published setters and the clue is
    theirs. What varies from clue to clue is whether a stranger scrolling past
    can take the mechanism in at a glance, and that is mostly about length and
    about whether the trick can be pointed at rather than described.
    """
    ann, clue = p["ann"], p["clue"]
    s = 0.0
    # Visible mechanism, in the order of how much of itself a still image shows.
    if p["hidden"]:
        s += 6                  # the answer is right there, underlined
    elif p["fodder"]:
        s += 3                  # the letters are there, just not in order
    elif p["indicator"]:
        s += 1
    # Length. The clue is the biggest thing on the card and it is read in a
    # thumbnail; past about sixty characters it wraps to a third line and the
    # rungs get squeezed. Very short clues are legible but say too little.
    n = len(clue)
    s -= max(0, n - 58) * 0.10
    s -= max(0, 24 - n) * 0.15
    # A definition at one end is the rule the card's second rung teaches; a clue
    # that demonstrates it is worth more than one that quietly doesn't.
    ds, de = p["definition"]
    if ds == 0 or de == len(clue):
        s += 1
    # Answers spelled out as blanks along the footer: past about fifteen letters
    # the row of boxes runs out of card to sit on.
    letters = len(re.sub(r"[^A-Za-z]", "", ann["answer"]))
    s -= max(0, letters - 15) * 0.5
    # Surface reading. Punctuation that splits the clue into fragments (colons,
    # semicolons, ellipses) reads as machinery rather than as a sentence, and a
    # sentence is what makes someone stop scrolling.
    if re.search(r"[:;]|\.\.\.|…", clue):
        s -= 1
    if len(clue.split()) < 4:
        s -= 1
    return s


def pick(number, puz=None):
    """The best clue in one puzzle, as (entry id, plan), or (None, None).

    Candidates are tried in score order and the first one that actually draws
    wins. Scoring can't see everything that makes a card impossible — a rung
    that turns out to name the answer, two marks that overlap — and a puzzle
    with twenty-nine other clues in it should quietly show one of those rather
    than fail the nightly build over its best one.
    """
    ranked = []
    for entry in (puz or load(number))["entries"]:
        p = plan(entry)
        if p:
            ranked.append(((score(entry, p), entry_id(entry)), entry, p))
    for _, entry, p in sorted(ranked, key=lambda r: r[0], reverse=True):
        try:
            compose(entry, p)
        except SystemExit:
            continue
        return entry_id(entry), p
    return None, None


IND_QUOTES = "\"'‘’“”"


def indicator_gloss(ann, ind, family):
    """The annotation's own words for why this indicator means what it means.

    Written wordplay explanations almost always open by glossing the indicator —
    "'Some' tells you to take only part of what follows", "'Put in' flags a
    hidden word" — and that sentence is better than anything the card can say
    generically, because it is about THIS word rather than about the family. The
    card was writing its own line and ignoring one already sitting in the file.

    Only the opening clause is taken. The rest of a walkthrough is about the
    clue, not the indicator ("...and the answer straddles the comma"), and the
    rung is one line read in a thumbnail. Anything that won't fit, doesn't lead
    with the indicator, or gives the answer away returns None and the caller
    keeps its generic wording — a card should never be blocked by prose.

    Borrowed prose that names the wrong mechanism is dropped rather than fatal:
    check_prose_stays_in_family guards words the CARD chose, and these are the
    annotator's. annotate_prompt.md carries the same rule for the source.
    """
    walk = ((ann.get("explanation") or {}).get("walkthrough") or "").strip()
    if not walk:
        return None
    first = re.split(r"(?<=[.!?])\s+", walk)[0]
    m = re.match(rf"[{IND_QUOTES}]?{re.escape(ind)}[{IND_QUOTES}]?\s+(.+)",
                 first, re.I)
    if not m:
        return None
    tail = re.split(r"\s*[;:]\s*|,\s+(?:and|so|but|which|then)\s+|\s+—\s+",
                    m.group(1))[0].rstrip(" .,;:—")
    if not tail or len(ind) + 1 + len(tail) > 64:
        return None
    answer = re.sub(r"[^A-Za-z]+", r"[^A-Za-z]*", ann["answer"].strip())
    if re.search(rf"(?<![A-Za-z]){answer}(?![A-Za-z])", tail, re.I):
        return None
    head = f'<mark class="ind">{html.escape(quotes.curl(ind))}</mark> {html.escape(quotes.curl(tail))}'
    try:
        check_prose_stays_in_family(head, family, ann.get("type"))
    except RuntimeError:
        return None
    return head


# The order the app numbers its rungs (tools/data/site_words.json). The card sorts
# its rungs by this, so a reordered ladder reorders every card with no edit here.
LADDER = [key for key, _ in site_words.ladder()]


def rungs_for(p):
    """Three rungs, close to the app's words and in the app's order.

    Trimmed, because a card is read in a thumbnail — but never rephrased into a
    claim the app doesn't make, and never carrying the answer. Each rung is
    tagged with the app rung it stands for and the list is sorted by LADDER, so
    the card climbs the same ladder the app does.
    """
    ann = p["ann"]
    label, blurb = p["family"]["label"], p["family"]["blurb"]
    def mark(i):
        return f'<mark class="ind">{html.escape(quotes.curl(i))}</mark>'
    others = [i for i in p["indicators"] if i != p["indicator"]]
    out = [("type", html.escape(label), html.escape(first_sentence(blurb)))]
    out.append(("definition",
                f'The definition is <mark class="def">'
                f'{html.escape(quotes.curl(ann["definitions"][0]["text"]))}</mark>',
                "It means the same as the answer. The rest of the clue is wordplay."))
    # The annotation's gloss is one clause of a sentence written for the page,
    # so it is borrowed only where one word is being explained and the card has
    # no plainer line of its own. A hidden word always has one.
    gloss = (indicator_gloss(ann, p["indicator"], p["family"])
             if p["indicator"] and not others and not p["hidden"] else None)
    if p["hidden"] and p["indicator"]:
        out.append(("indicators",
                    f'{and_list(map(mark, p["indicators"]))} '
                    f'{"say" if others else "says"} the answer is hidden in the clue',
                    "The underlined letters spell the answer, running across the words."))
    elif p["fodder"]:
        # Name the indicator, don't just paint it. The card marks it pink in the
        # clue either way, and a pink word the rungs never mention reads as an
        # unexplained claim.
        n = len(re.sub(r"[^A-Za-z]", "", p["fodder"]))
        key = "blocks"
        fod = f'<span class="fodder">{html.escape(quotes.curl(p["fodder"]))}</span>'
        head = f"Rearrange {fod}"
        # In a pure anagram every indicator says the same thing; in a compound
        # one the rest do other work, and the sub-line names them, so no pink
        # word on the card goes unexplained.
        shufflers = [p["indicator"]] + ([] if p["partial"] else others)
        if p["indicator"]:
            key = "indicators"
            head = (f'{and_list(map(mark, shufflers))} '
                    f'{"says" if len(shufflers) == 1 else "both say"} to rearrange {fod}')
        tail = (partial_tail(p, others, mark) if p["partial"] else
                f"All {n} letters, in a new order, spell the answer{lengths(p)}.")
        out.append((key, head, tail))
    elif p["indicator"]:
        out.append(("indicators", gloss or
                    (f'{and_list(map(mark, p["indicators"]))} '
                     f'{"are the instructions" if others else "is the instruction"}'),
                    "They tell you what to do with the words around them." if others else
                    "It tells you what to do with the words around it."))
    else:
        out.append(("blocks", "The answer is hidden in the clue itself",
                    "The underlined letters spell it, in order."))
    out.sort(key=lambda r: LADDER.index(r[0]))
    return [(head, tail) for _, head, tail in out]


def partial_tail(p, others, mark):
    """What a compound anagram's card says about the letters that are NOT shuffled.

    "The rest: “one” gives I, and <over> says what to do with it." The pieces come from
    the annotation's other blocks, and the answer can't leak through them:
    check_no_answer reads this line with the rest. A card that said only "over
    does the rest" left a newcomer one letter short with no way to find it.
    """
    rest = [b for b in p["ann"].get("blocks") or []
            if b.get("clueFragment") and letters(b.get("gives"))
            and norm(b["clueFragment"]) != norm(p["fodder"])]
    # Two pieces fit on the line; a list that stopped short would leave the
    # reader letters short, which is the failure this exists to fix.
    pieces = and_list([f"“{html.escape(quotes.curl(b['clueFragment']))}” gives "
                       f"{html.escape(letters(b['gives']))}" for b in rest]) \
        if 0 < len(rest) <= 2 else ""
    how = (f'{and_list(map(mark, others))} {"says" if len(others) == 1 else "say"} '
           f'what to do with {"it" if len(rest) == 1 else "them"}') if others else ""
    if not pieces:
        return ("These letters make part of the answer." if not others else
                f'{and_list(map(mark, others))} then '
                f'{"says" if len(others) == 1 else "say"} what to do with the rest.')
    return f"The rest: {pieces}" + (f", and {how}." if how else ".")


def and_list(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def lengths(p):
    """": a 4-letter word then a 6-letter word" for a (4,6); "" for one word."""
    nums = re.findall(r"\d+", p.get("enumeration") or "")
    if len(nums) < 2:
        return ""
    return ": " + " then ".join(f"a {n}-letter word" for n in nums)


def check_no_answer(clue_html, prose_html, answer):
    """No card may print the answer.

    The rungs are built out of annotation prose written for a reader who has
    already given up — `gives` fields and block notes say the answer outright —
    so this is a live hazard rather than a theoretical one. It is only ever a
    whole-word match: a hidden-word card deliberately shows the answer's LETTERS
    inside other words, and that is the card working, not the card leaking.

    The two halves are read differently, and the difference is the whole trick.
    Tags are stripped from the clue with nothing in their place, because the
    marks sit mid-word and MERE hiding in "shimmered" must not be pulled apart
    into a word by removing the underline around it. In the rungs they are
    stripped to a space instead, so that an answer wrapped in its own tag can't
    hide inside a join.
    """
    word = re.sub(r"[^A-Za-z]+", r"[^A-Za-z]*", answer.strip())
    pattern = rf"(?<![A-Za-z]){word}(?![A-Za-z])"
    for part, joiner in ((clue_html, ""), (prose_html, " ")):
        if re.search(pattern, html.unescape(re.sub(r"<[^>]+>", joiner, part)), re.I):
            raise SystemExit(f"og card: the card prints the answer {answer!r}, "
                             "which is the one thing it exists not to do")


# Phrases that name a device rather than describe one. Each belongs on its own
# family's cards and is a wrong signpost anywhere else. Deliberately short: only
# wording that in a cryptic can mean nothing but this one mechanism. "Says",
# "said" and "inside" are ordinary English in an instruction — listing them would
# flag "says to shuffle" and teach nobody anything.
FAMILY_SIGNALS = {
    "homophone": ("aloud", "out loud", "sounds like", "we hear", "reportedly",
              "spoken", "pronounced", "homophone"),
    "anagram": ("anagram", "shuffle", "scrambled", "jumbled", "rearranged"),
    "selection": ("hidden", "hiding", "buried", "concealed"),
    "change": ("reversed", "backwards", "turned around", "inserted"),
}


def check_prose_stays_in_family(prose_html, family, types):
    """The card's own words may not borrow another family's signal.

    Rung 3 on a hidden-word card read "<ind> says so out loud" from the day the
    cards shipped. "Out loud" was meant as "announces itself", but in a cryptic
    it means one thing only — the answer is a soundalike. So the same card said
    Hidden on the type rung and pointed at Homophone later, about the same clue, to
    a reader who is there precisely because they don't yet know the difference.

    Only the card's OWN prose is scanned. The marks hold the setter's words and
    the annotator's, and a Hidden clue is perfectly entitled to an indicator
    that reads like a homophone; that is the clue, not the card mis-teaching it.

    Not a SystemExit, unlike every other check here, because pick() treats that
    as "this clue can't draw" and quietly tries the next one. A borrowed signal
    is a defect in the template, not in the clue, so falling back would hide it
    behind a different card and ship it on all the rest. It should stop a build.

    CALIBRATION (2026-08-08, every card the 23 eligible puzzles can draw): 0
    flagged once the hidden rung was reworded — this is the fix held in place,
    not a backlog.
    """
    # Every family this clue actually is, so a hybrid type is judged against all
    # of them and not only against the one that won the headline: "&lit + hidden
    # word" IS an extraction, and saying so lower down is the clue being taught.
    mine_families = {f["name"] for f in clue_types.families_of(types)} | {family["name"]}
    own = {sig for name in mine_families for sig in FAMILY_SIGNALS.get(name, ())}
    # The marks and the fodder are quoted from the clue and the annotation. Only
    # the words the card puts around them are ours to be judged on.
    mine = re.sub(r'<mark\b[^>]*>.*?</mark>|<span class="fodder">.*?</span>',
                  " ", prose_html, flags=re.S)
    # Curly-quoted words are clue words too ("“hidden” gives SECRET" in a
    # compound anagram's tail, azed-2475): quoted, not the card's own wording.
    mine = re.sub(r"“[^”]*”", " ", mine)
    mine = html.unescape(re.sub(r"<[^>]+>", " ", mine)).lower()
    for name, signals in FAMILY_SIGNALS.items():
        if name in mine_families:
            continue
        for sig in signals:
            if sig in mine and sig not in own:
                raise RuntimeError(
                    f"og card: this {family['label']} card's own prose says {sig!r}, which "
                    f"names the {name} mechanism. The card would teach one device "
                    f"in rung 1 and point at another lower down — reword it.")


def compose(entry, p, number=0):
    """The card's inner HTML for one clue, or SystemExit if it can't be drawn."""
    ann, clue = p["ann"], p["clue"]
    _, enum = bare_clue(entry)

    marks = [(*p["definition"], "def")]
    if p["hidden"]:
        marks.append((*p["hidden"], "hit"))
    for ind in ann.get("indicators") or []:
        marks.append((*span_of(clue, ind["text"]), "ind"))
    try:
        clue_html = marked_clue(clue, marks)
    except SystemExit:
        # Overlapping marks are a real defect in the annotation, but not one
        # worth failing a nightly image build over: the definition alone still
        # makes an honest card.
        clue_html = marked_clue(clue, [(*p["definition"], "def")])

    steps = "".join(
        f'<li><span class="n">{i + 1}</span><span class="t"><b>{head}</b>'
        f'<span class="sub">{tail}</span></span></li>'
        for i, (head, tail) in enumerate(rungs_for(p)))

    # The answer is the one thing the card withholds. A reader who has followed
    # the three rungs can now work it out — which is the whole sales pitch, and
    # it only works if we don't say it for them.
    dots = "".join('<span class="dot"></span>' if c.isalnum() else
                   '<span class="gap"></span>' for c in ann["answer"])

    # Type size by clue length, because the clue is the only element on the card
    # whose height nobody controls. At 52px a clue wraps at about forty
    # characters, and a two-line clue at that size pushes the answer row off the
    # bottom of the 630px card — which is how the first cut of this shipped a
    # 30,066 card with its bottom row sliced in half. The thresholds are set so
    # that nothing ever takes three lines; plan() refuses anything longer still.
    size = " small" if len(clue) > 64 else " long" if len(clue) > 36 else ""
    check_no_answer(clue_html, steps, ann["answer"])
    check_prose_stays_in_family(steps, p["family"], ann.get("type"))
    return f"""<!--CARD-START {number} {entry_id(entry)}-->
  <div class="clue{size}">{clue_html} <span class="enum">{html.escape(enum)}</span></div>
  <ol class="rungs">{steps}</ol>
  <div class="held"><span class="lbl">Answer</span><span class="dots">{dots}</span></div>
  <!--CARD-END-->"""


def build(number, wanted=None, puz=None):
    """One puzzle's card: the clue you named, or the best clue it has. `puz`
    is load(number) where the caller has read it already: reading is the
    annotation view of every clue, most of a card's cost."""
    entries = (puz or load(number))["entries"]
    if wanted is None:
        wanted, p = pick(number, puz)
        if not wanted:
            raise SystemExit(f"og card: no clue in puzzle {number} can carry a card")
    else:
        entry = next((e for e in entries if entry_id(e) == wanted), None)
        if not entry:
            raise SystemExit(f"og card: puzzle {number} has no entry {wanted}")
        p = plan(entry)
        if not p:
            raise SystemExit(f"og card: {number} {wanted} has no annotation the "
                             "card can draw — see plan()")
    return compose(next(e for e in entries if entry_id(e) == wanted), p, number)


def alt_text(number, wanted=None, puz=None):
    """What a screen reader gets. Describes the card, so it is generated beside
    it — an alt text that has drifted from the picture is worse than none.

    `puz` is the puzzle as the page has it (viewed, with_blog_facts applied):
    reading it again was most of a page's cost once its card was on disk. It is
    copied, never changed."""
    puz = load(number) if puz is None else with_blog_standins(puz)
    if wanted is None:
        wanted, p = pick(number, puz)
    else:
        p = plan(next(e for e in puz["entries"] if entry_id(e) == wanted))
    if not p:
        return None
    shown = ("the answer's letters underlined where they hide in the clue" if p["hidden"] else
             "the letters to rearrange spelled out" if p["fodder"] else
             "the instruction words highlighted" if len(p["indicators"]) > 1 else
             "the instruction word highlighted")
    entry = next(e for e in puz["entries"] if entry_id(e) == wanted)
    return (f'The cryptic clue "{quotes.curl(entry["clue"].get("text", ""))}" explained in three steps: the definition '
            f'highlighted, {shown}, and the answer left as empty boxes.')


MANIFEST = REPO / "og" / ".manifest.json"
CARD_REGION = re.compile(r"<!--CARD-START.*?<!--CARD-END-->", re.S)
#: What a manifest key in the current scheme starts with. An entry without it
#: was written by the old scheme (see adopt_legacy()).
KEY_PREFIX = "html:"


def _salt():
    """A hash of what a puzzle's cached card row depends on beyond its file and
    the code it runs (row_cache's code reach already covers this script and
    clue_types' code): the clue families and the step order it renders from, and
    og_card.html with the card region cut out. That region is whatever card
    was drawn last, so hashing it whole would call every row stale every time
    the site card moved. Only og_list.py's row cache reads this; it decides
    nothing about which cards get drawn — card_key() does.
    """
    h = hashlib.sha256()
    words = [(f["name"], f["label"], f["blurb"]) for f in clue_types.FAMILIES]
    h.update(repr((words, clue_types.FALLBACK_FAMILY, LADDER)).encode("utf-8"))
    h.update(CARD_REGION.sub("", CARD.read_text(encoding="utf-8")).encode("utf-8"))
    return h


def card_html(number, wanted=None, puz=None):
    """The whole page Chrome screenshots for one card: og_card.html with its
    card region filled. Self-contained (no stylesheet, font or image is
    fetched), so it is everything the picture is drawn from."""
    text = CARD.read_text(encoding="utf-8")
    new, n = CARD_REGION.subn(lambda _: build(number, wanted, puz), text)
    if n != 1:
        raise SystemExit("og_card.html is missing its <!--CARD-START--> markers")
    return new


def html_key(html_text):
    return KEY_PREFIX + hashlib.sha256(html_text.encode("utf-8")).hexdigest()


def card_key(pid, wanted=None, puz=None):
    """What a card was drawn from, hashed: the exact HTML Chrome is handed.

    It used to be a salt of this script's own bytes plus the puzzle's entries,
    so any edit here, a comment or an import, called all ~17k cards stale and
    the deploy spent the next ~30 runs redrawing identical pictures, 600 at a
    time at about a second each (2026-10-13, a read-path refactor). Hashing
    the rendered page instead means a card is redrawn exactly when what it
    shows could change: a puzzle's clue or annotation, the drawing code's
    output, or the template.
    """
    return html_key(card_html(pid, wanted, puz))


def _manifest():
    try:
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _write_manifest(have):
    MANIFEST.parent.mkdir(exist_ok=True)
    MANIFEST.write_text(json.dumps(have, indent=1, sort_keys=True), encoding="utf-8")


def adopt_legacy():
    """Take a card the old scheme drew (manifest entry without KEY_PREFIX, png
    on disk) as current, recording its key in this scheme without redrawing.

    The switch would otherwise call every one of the ~17k cards stale at once.
    The old keys changed on every byte of this script, and the last such edit
    was a read-path refactor that moved no picture, so the cards on disk are
    what they would be drawn as now; a card whose puzzle changes later is
    redrawn by the normal rule. Returns how many were adopted.
    """
    have = _manifest()
    old = [pid for pid, k in have.items()
           if not str(k).startswith(KEY_PREFIX) and (REPO / f"og/{pid}.png").exists()]
    keep = set(eligible())
    n = 0
    for pid in old:
        if pid in keep:
            have[pid] = card_key(pid)
            n += 1
    if n:
        _write_manifest(have)
    return n


def stale():
    """Puzzles whose card is missing or drawn from something that has changed.

    Content, not timestamps: a fresh git checkout stamps every file with the
    same mtime, so the `-nt` test this replaced saw nothing stale and CI would
    have published whatever cards its cache happened to hold, forever.

    Those with no picture come first: a run draws a limited number, and an
    older picture is served meanwhile.
    """
    have = _manifest()
    drawn = []
    for pid in eligible():
        if (REPO / f"og/{pid}.png").exists():
            drawn.append(pid)
        else:
            yield pid
    for pid in drawn:
        if have.get(pid) != card_key(pid):
            yield pid


def eligible():
    """Every puzzle that should have a card, in the order to draw them: ours
    with a drawable clue, then the newest blog-only ones with one."""
    blog = blog_card_ids()
    ours = [f.stem for f in puzzle_files()
            if any(e.get("annotation") for e in read_puzzle_view(f)["entries"])]
    return [pid for pid in recent(sorted(ours) + [b for b in blog if b not in set(ours)])
            if pick(pid)[0]]


def prune():
    """Delete the cards of puzzles that no longer get one, so a blog-only puzzle
    that has aged out of BLOG_CARDS (or, when CARD_DAYS is set, out of it),
    stops taking up artifact space."""
    keep = set(eligible())
    have = _manifest()
    gone = 0
    for png in (REPO / "og").glob("*.png"):
        if png.stem not in keep:
            png.unlink()
            have.pop(png.stem, None)
            gone += 1
    print(f"removed {gone} card(s) no puzzle gets")
    if MANIFEST.exists():
        _write_manifest(have)


def record(pairs):
    """Note that each (pid, html file) card is drawn from that HTML, by hashing
    the very file Chrome was handed — the same bytes card_key() hashes, so
    nothing is rendered twice. One manifest write for the batch."""
    have = _manifest()
    for pid, html_path in pairs:
        have[pid] = html_key(Path(html_path).read_text(encoding="utf-8"))
    _write_manifest(have)


def render(number, wanted, out_path):
    Path(out_path).write_text(card_html(number, wanted), encoding="utf-8")


def main():
    args = sys.argv[1:]
    if "--stale" in args:
        # Which puzzles need a card drawn, for make_og.sh to loop over. Printed
        # rather than worked out by the shell so that "has a usable annotation"
        # and "is out of date" are each decided in exactly one place.
        # --limit bounds one run's drawing: the Pages job has 90 minutes, and a
        # salt change marks every card stale at once. The rest are drawn by the
        # runs after it.
        limit = int(args[args.index("--limit") + 1]) if "--limit" in args else None
        for i, pid in enumerate(stale()):
            if limit is not None and i >= limit:
                break
            print(pid)
        return 0
    if "--prune" in args:
        prune()
        return 0
    if "--record" in args:
        # --record PID HTML [PID HTML ...]: the cards make_og.sh drew this run,
        # each with the page it screenshot.
        rest = args[args.index("--record") + 1:]
        record(zip(rest[0::2], rest[1::2]))
        return 0
    if "--out-dir" in args:
        # --out-dir DIR PID...: each puzzle's card page as DIR/<pid>.html, one
        # process for the whole batch rather than an interpreter per card.
        i = args.index("--out-dir")
        out_dir = Path(args[i + 1])
        for pid in args[i + 2:]:
            render(pid, None, out_dir / f"{pid}.html")
        return 0
    out = CARD
    if "--out" in args:
        i = args.index("--out")
        out = Path(args[i + 1])
        del args[i:i + 2]
    number = args[0] if args else DEFAULT_PUZZLE
    wanted = args[1] if len(args) > 1 else (DEFAULT_ENTRY if not args else None)
    render(number, wanted, out)
    chosen = wanted or pick(number)[0]
    print(f"og card: puzzle {number} {chosen} -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
