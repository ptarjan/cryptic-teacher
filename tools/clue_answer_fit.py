#!/usr/bin/env python3
"""Whether a puzzle's clues can belong to its answers, asked before a session.

    python3 tools/clue_answer_fit.py check ID [ID ...]   # exit 1, saying why, for the first misfiled one

A fetch can pair one puzzle's clue text with another puzzle's grid (the Gale
Sunday Times pages print an earlier week's solution grid beside this week's
clues, and a solution heading read for the wrong week pairs the wrong two; see
tools/file_archive_org_puzzles.py SUNDAY_WEEKLY). The lengths fit, since the
grids are alike, so nothing structural gives it away. The annotate burn found out the expensive way: 11-16, eleven Sunday Times
puzzles (3612, 3865, 3911, 3960, 3964, 3968 ...) each paid a session before it
withdrew with "every clue is from a different puzzle".

The test: in a cryptic clue the answer's letters often show in the clue's
wordplay: a hidden word (the answer, or its reverse, inside the clue's letters),
an anagram (a run of up to six consecutive words with exactly the answer's
letters), an acrostic, or four letters in a row the clue and the answer share.
That alone cannot tell a misfile from an old puzzle. It was measured on Sunday
Times files (about 14% of clues show one, a puzzle's 5th percentile 4%), and
12-03 it had parked 1,267 annotate puzzles (Times 774, Independent 215, Telegraph
134, FT 112 ...) because they showed 0 or 1 of 28: read by hand, their clues fit
their answers (times-10000 TENTHOUSAND "One needs two pairs of spectacles ...",
telegraph-16550 TERRIERS, independent-3094 PAPYRUS ...). Pre-1990 Times and
Telegraph clues are mostly definitions and puns, so a good puzzle shows 0 or 1,
and at 28 clues even a 14% puzzle shows at most 1 about 7% of the time.

So low own hits is only the first filter. The refusal needs positive evidence:
the clues show a neighbouring puzzle's answers (same series, up to NEIGHBOUR_SPAN
numbers either side) at least MIN_MATCH times and MIN_MARGIN more than their own.
A puzzle with at least MIN_CLUES answered clues and none annotated (an annotated
puzzle was read by a session that found the clues fit) that passes both is
misfiled; the neighbour is named so the refetch knows where to look. Deliberately
narrow: a puzzle whose real clues are not in the corpus is let through and costs
the session that withdraws it; it errs to spending, never to deleting. The caller
records the puzzle in the failed inputs ledger under a reason that names this
module (clue_answer_fit.py), so a change to this file releases the record, and
the ledger releases it too when the puzzle's file changes.
"""
import json
import re
import sys
from pathlib import Path

MIN_CLUES = 24
MAX_HITS = 1
# Evidence the clues are a neighbour's: they show its answers at least MIN_MATCH
# times and MIN_MARGIN more than their own. Over the 1,267 parked puzzles the
# best of the six neighbours never showed more than 3; a real match shows about 1 in 7.
NEIGHBOUR_SPAN = 3   # the Sunday Times winners-box slip is two back
MIN_MATCH = 4
MIN_MARGIN = 3


OK_FILE = Path(__file__).parent / "data" / "clue_answer_fit_ok.txt"


def reviewed_ok(path=None):
    """Ids checked by hand whose clues fit (old-style definitions show few
    letters): one per line, `id  # reason`. `check` passes them."""
    path = Path(path or OK_FILE)
    if not path.exists():
        return set()
    ids = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            ids.add(line)
    return ids


def letters(text):
    return re.sub(r"[^a-z]", "", text.lower())


def shows_answer(text, answer):
    """True when the clue's letters show the answer's (hidden, anagram,
    acrostic or a shared run of four), False when not, None for a clue too
    short to say anything."""
    a = letters(answer)
    if len(a) < 4:
        return None
    text = re.sub(r"\(.*?\)\s*$", "", text)
    words = [letters(w) for w in re.findall(r"[A-Za-z']+", text)]
    flat = "".join(words)
    if a in flat or a[::-1] in flat:
        return True
    if a in "".join(w[0] for w in words if w):
        return True
    ordered = sorted(a)
    for i in range(len(words)):
        run = ""
        for word in words[i:i + 6]:
            run += word
            if len(run) == len(a) and sorted(run) == ordered:
                return True
            if len(run) > len(a):
                break
    return any(a[k:k + 4] in flat for k in range(len(a) - 3))


#: A phrase's answers a grid of another puzzle fills with whole words: a puzzle whose answers,
#: cut at their clues' word counts, are a lexicon word run together (DOVETAIL under "3,5",
#: INVALIDATE under "4,6") at PHRASE_SUSPECTS or more lights, or at PHRASE_FEW lights that are
#: two thirds of the three or more it can test, is not the grid of those clues. The lengths fit, as
#: the grids are alike, so only the breaks give it away. 12-03 census of the 83,886 filed puzzles:
#: of the 25,916 annotated (read by a session, so fitting) 1 showed 3 and 7 showed 2 such lights
#: (names the lexicon lacks, a misread count); unannotated, 12 showed 3 or more and 12 more 2
#: (ftcryptic-3585: 9 of its 10 phrases). times-20109 (2 of 4, read right) and independent-3016
#: (2 of 2, a count misread) stand outside the two-light rule.
PHRASE_SUSPECTS = 3
PHRASE_FEW = 2


def phrase_misfit(pairs, words):
    """(testable, suspects) over `pairs` of (enumeration, answer): the lights whose enumeration
    has two or more words and fits the answer's length, and those among them whose answer, cut
    at the counts, is not words of `words` yet is one word of it."""
    testable = suspects = 0
    for enumeration, answer in pairs:
        counts = [int(n) for n in re.findall(r"\d+", enumeration or "")]
        a = letters(answer or "").upper()
        if len(counts) < 2 or sum(counts) != len(a):
            continue
        testable += 1
        at, cut = 0, []
        for n in counts:
            cut.append(a[at:at + n])
            at += n
        if not all(p in words for p in cut) and a in words:
            suspects += 1
    return testable, suspects


def answers_misfit(pairs, words=None):
    """Why these (enumeration, answer) pairs are not one puzzle's, or None: PHRASE_SUSPECTS
    (phrase_misfit)."""
    if words is None:
        import group_repair
        words = group_repair.lexicon_words()
    testable, suspects = phrase_misfit(pairs, words)
    if suspects >= PHRASE_SUSPECTS or (suspects >= PHRASE_FEW and testable >= PHRASE_FEW + 1
                                       and suspects * 3 >= testable * 2):
        return (f"{suspects} of its {testable} phrase answers are single words under their clues' "
                f"word counts (DOVETAIL for 3,5): the grid is another puzzle's")
    return None


def puzzle_misfit(puzzle, words=None):
    """answers_misfit of a puzzle file's answered lights, None when one of them is annotated
    (a session read its clues against its answers). Each count is the one its answer reads by
    (source_rows.meant_count: a count the paper printed wrong has its evidence row)."""
    from source_rows import meant_count
    entries = puzzle.get("entries") or []
    if any(e.get("annotation") for e in entries):
        return None
    pairs = []
    for e in entries:
        if not e.get("solution") or e.get("group"):
            continue
        printed = (e.get("clue") or {}).get("enumeration") if isinstance(e.get("clue"), dict) else None
        meant = printed and meant_count(puzzle, f"{e.get('number')}-{e.get('direction')}", printed)
        pairs.append((meant or printed, e["solution"]))
    return answers_misfit(pairs, words)


#: Wrong grids pinned by hand: {id: {"reason": why, "answers": {"1-across": ANSWER}}}. A puzzle whose
#: answers repeat PIN_ALIKE of a pinned grid's is refused, whoever reads it, so a blanked puzzle is not
#: refiled with the same wrong answers (the other half of a clue/answer misfit: the clues stand, the
#: answers were another puzzle's). The right grid, whenever one is read, has other answers and passes.
PINS_FILE = Path(__file__).parent / "data" / "wrong_grids.json"
PIN_ALIKE = 3


def pins(path=None):
    path = Path(path or PINS_FILE)
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def pinned_misfit(puzzle, held=None):
    """Why `puzzle`'s answers are a pinned wrong grid's (PINS_FILE), or None."""
    pin = (held if held is not None else pins()).get(puzzle.get("id"))
    if not pin:
        return None
    alike = sum(1 for e in puzzle.get("entries") or []
                if e.get("solution") and pin["answers"].get(f"{e.get('number')}-{e.get('direction')}") == e["solution"])
    return pin["reason"] if alike >= PIN_ALIKE else None


def pair_misfit(puzzle, words=None):
    """The one guard every route that files answers beside clues asks (importers' decide(), the write
    gate, the burn's misfiled()): why the answers cannot be this puzzle's clues' answers, or None. A
    pinned wrong grid, or words that cannot bear the clues' counts (puzzle_misfit)."""
    return pinned_misfit(puzzle) or puzzle_misfit(puzzle, words)


BORROW_MIN = 10   # lights answered alike at the same place for a grid to be another puzzle's


def alike_text(a, b):
    """Whether two clue texts are one clue read twice (an OCR variant): at least half their words shared."""
    x, y = set(re.findall(r"[a-z]+", a.lower())), set(re.findall(r"[a-z]+", b.lower()))
    return bool(x and y) and len(x & y) * 2 >= min(len(x), len(y))


def borrowed_grid(puzzle, neighbours, span=12):
    """The id of a held puzzle (`neighbours(offset)`, span places either side) whose answers this puzzle's
    repeat at BORROW_MIN lights or more and more than half, while the clues differ: telegraph-21751 held
    telegraph-21761's whole grid (32 of 32) over its own clues. Annotated puzzles are let through."""
    if any(e.get("annotation") for e in puzzle.get("entries") or []):
        return None
    mine = clue_texts(puzzle)
    if len(mine) < BORROW_MIN:
        return None
    for off in range(-span, span + 1):
        other = neighbours(off) if off else None
        if not other:
            continue
        theirs = clue_texts(other)
        same = sum(1 for k, (t, a) in mine.items() if k in theirs and theirs[k][1] == a and not alike_text(theirs[k][0], t))
        if same >= BORROW_MIN and same * 2 > len(mine):
            return other.get("id") or f"{off:+d}"
    return None


def clue_texts(puzzle):
    """{(number, direction): (clue text, answer)} for every answered clue."""
    out = {}
    for e in puzzle.get("entries") or []:
        answer = e.get("solution")
        clue = e.get("clue")
        text = clue.get("text") if isinstance(clue, dict) else clue
        if answer and isinstance(text, str):
            out[(e.get("number"), e.get("direction"))] = (text, answer)
    return out


def hit_count(clues, answers):
    """(clues showing their answer's letters, clues compared), pairing each
    clue of `clues` with the answer `answers` holds at the same entry."""
    shown = counted = 0
    for key, (text, _) in clues.items():
        if key not in answers:
            continue
        fit = shows_answer(text, answers[key][1])
        if fit is None:
            continue
        counted += 1
        shown += bool(fit)
    return shown, counted


def home_of(puzzle, neighbours):
    """(neighbour id, shown, counted) for the neighbouring puzzle whose answers these
    clues show best, when that is clear evidence they are its clues, else None.
    `neighbours(offset)` is the puzzle NEIGHBOUR_SPAN places either side of this
    one in its series, or None."""
    clues = clue_texts(puzzle)
    own = hit_count(clues, clues)[0]
    best = None
    for off in range(-NEIGHBOUR_SPAN, NEIGHBOUR_SPAN + 1):
        other = neighbours(off) if off else None
        # An annotated neighbour was read against its own clues, so these are not its clues: its
        # hits are chance (12-20: independent-3850, a good puzzle, showed 4 of annotated 3852's).
        if not other or any(e.get("annotation") for e in other.get("entries") or []):
            continue
        shown, counted = hit_count(clues, clue_texts(other))
        if shown >= MIN_MATCH and shown >= own + MIN_MARGIN and (best is None or shown > best[1]):
            best = (other.get("id") or f"{off:+d}", shown, counted)
    return best


def misfiled(puzzle, neighbours):
    """Why this puzzle's clues cannot be its answers', or None.

    Showing next to nothing of its own answers is not enough: an old-style
    puzzle (a 1960s Times, a Telegraph of the 1970s) is mostly definitions and
    puns, and shows 0 or 1 of 28 whatever its clues are (12-03 audit: of 1,267
    puzzles parked on that alone, about 20 read by hand all fit their answers, none showed
    more than 3 hits on any neighbour's). So a puzzle is refused only when its
    clues show a neighbouring puzzle's answers clearly better than its own."""
    entries = puzzle.get("entries") or []
    if any(e.get("annotation") for e in entries):
        return None
    broken = pair_misfit(puzzle)
    if broken:
        return broken
    lent = borrowed_grid(puzzle, neighbours)
    if lent:
        return f"its answers are {lent}'s (the same grid under other clues): refetch it"
    clues = clue_texts(puzzle)
    shown, counted = hit_count(clues, clues)
    if counted < MIN_CLUES or shown > MAX_HITS:
        return None
    home = home_of(puzzle, neighbours)
    if home is None:
        return None
    other, theirs, of = home
    return (f"its clues belong to {other}'s answers, not its own: {theirs} of {of} clues show {other}'s "
            f"answers' letters, {shown} of {counted} show its own; refetch it")


def neighbour_loader(puzzle_id, held=None):
    """`neighbours(offset)` for the series `puzzle_id` belongs to: the puzzle
    numbered that many places away, or None (not held, or unreadable). `held(id)`
    gives it where the caller has a store (peer_puzzles.peers), else its file is read."""
    import puzzle_paths
    m = re.match(r"^(.*?)(\d+)$", puzzle_id or "")

    def load(off):
        if not m:
            return None
        n = int(m.group(2)) + off
        if held:
            return held(f"{m.group(1)}{n}") if n > 0 else None
        path = n > 0 and puzzle_paths.find_listed(f"{m.group(1)}{n}")
        try:
            return json.loads(Path(path).read_text(encoding="utf-8")) if path else None
        except (OSError, ValueError):
            return None
    return load


def main(argv):
    if argv[:1] != ["check"] or len(argv) < 2:
        print(__doc__, file=sys.stderr)
        return 2
    import puzzle_paths
    ok = reviewed_ok()
    for pid in argv[1:]:
        if pid in ok:
            continue
        path = puzzle_paths.find(pid)
        if not path:
            continue
        puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
        why = misfiled(puzzle, neighbour_loader(puzzle.get("id") or pid))
        if why:
            print(f"clue_answer_fit.py: {pid}: {why}")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
