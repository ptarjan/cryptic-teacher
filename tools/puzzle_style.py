"""Whether a puzzle is a cryptic at all: style() is "straight" for a puzzle
whose clues are definitions with no wordplay, else None.

Early Listeners and Times puzzles (1930) and a run of 1970 Guardian puzzles
are general-knowledge or definition crosswords: "Quickly" = PRESTO, "Fat" =
LARD, or a punning definition with nothing to take apart. fetch_puzzle's
index row carries `style`; the app notes it above the clues and drops the
indicator, clue-type and blocks rungs; difficulty.py leaves the puzzle
unrated, clue_types' family counts skip it, and the hinting queues
(prereset_plan.py) take it last.

Two tests, the annotation's first:
  - annotated (ANNOTATED_SHARE of its clues): at least PLAIN_SHARE of them are
    a cryptic or double definition with no indicator, and at least
    SHORT_SHARE are SHORT_WORDS words or fewer. The short floor keeps out
    the Azed specials, whose clues carry their wordplay in the special rule
    and so are typed cryptic_definition, at three to nine words each.
  - otherwise, dated before TEXT_BEFORE: at least TEXT_SHORT_SHARE of its
    clues SHORT_WORDS words or fewer. Modern cryptics can be that terse
    (cryptic-28519, 2021: "Guy put off" = STAY), so the clue text alone
    decides only for the early puzzles.
Measured over the corpus on 2026-10-12: no annotated puzzle the first test
passes is a cryptic by eye, and the second agrees with the first on every
annotated puzzle before TEXT_BEFORE.

A clue printed with no light named (`offGrid`: a jigsaw's list, a paper of couplets) counts as any other.

unrated() is the reason a hinted puzzle has no difficulty band, for the list and the puzzle's page to say in its
place. Definition puzzles are left without one on purpose. Their clues have no wordplay, so a cost for a plain
definition would have to be invented, and nothing outside (no solve times, no paper's grading) could check it: moved
between two costs that are both arguable, it carries such a puzzle across two bands. What is left without it, the
grid and how rare the answers are, is what difficulty.rate() refuses to call a rating on its own.
"""
import re

import groups
import series

STRAIGHT = "straight"
PLAIN_TYPES = {"cryptic_definition", "double_definition"}
MIN_CLUES = 8
ANNOTATED_SHARE = 0.8
PLAIN_SHARE = 0.85
SHORT_WORDS = 3
SHORT_SHARE = 0.15
# A line that clues this many answers is verse with its definitions strung through it (Listener 2622: six to a
# couplet), each a word or a few: the words it is padded with to scan do not make it long.
VERSE_ANSWERS = 3
TEXT_BEFORE = "1960"
TEXT_SHORT_SHARE = 0.4

WORD = re.compile(r"[A-Za-z']+")
# "See 9", "See 3 across": a pointer to another clue, short by nature.
SEE = re.compile(r"\s*see\b[^A-Za-z]*\d+\s*(?:across|down|ac|dn)?\.?\s*", re.IGNORECASE)


def clue_texts(puzzle):
    """The clues that say something, the lines printed with no light named (`offGrid`) among them: no blanks, no
    "See 9" pointers."""
    return [text for text, _ in clues_said(puzzle)]


def clues_said(puzzle):
    """[(text, how many answers it clues)] of clue_texts."""
    said = [((e.get("clue") or {}).get("text") or "", e.get("answers") or 1)
            for e in [*(puzzle.get("entries") or ()), *(item for _, item in groups.off_grid(puzzle))]]
    return [(text, many) for text, many in said if text.strip() and not SEE.fullmatch(text)]


def is_plain(ann):
    """A clue annotated as a definition with nothing to take apart."""
    types = ann.get("type")
    return isinstance(types, list) and bool(types) and set(types) <= PLAIN_TYPES and not ann.get("indicators")


def style(puzzle):
    # A numerical puzzle (Listener No 111: every answer a number, every clue
    # arithmetic) has no wordplay at all: the hint ladder is the definition, and
    # no hint queue takes it (prereset_plan.backlog, clue_bag.pickable_ids).
    if puzzle.get("numeric") is True:
        return STRAIGHT
    # A series that is not cryptic by its kind (series.is_cryptic) is straight
    # whatever its clues look like.
    if not series.is_cryptic(puzzle.get("series")):
        return STRAIGHT
    texts = clues_said(puzzle)
    if len(texts) < MIN_CLUES:
        return None
    short = sum(many >= VERSE_ANSWERS or len(WORD.findall(t)) <= SHORT_WORDS for t, many in texts) / len(texts)
    # type and indicators are derived: the file's come from view()
    # (an already viewed puzzle comes back as it is).
    import annotation
    puzzle = annotation.view_puzzle(puzzle)
    anns = [e["annotation"] for e in [*puzzle["entries"], *(item for _, item in groups.line_clues(puzzle))]
            if isinstance(e.get("annotation"), dict) and isinstance(e["annotation"].get("type"), list)]
    if len(anns) >= ANNOTATED_SHARE * len(texts):
        plain = sum(map(is_plain, anns)) / len(anns)
        return STRAIGHT if plain >= PLAIN_SHARE and short >= SHORT_SHARE else None
    date = puzzle.get("date") or ""
    if date and date < TEXT_BEFORE and short >= TEXT_SHORT_SHARE:
        return STRAIGHT
    return None


# Why a hinted puzzle has no difficulty band: {reason: (the pill's words after "not rated: ", the sentence)}. The index
# carries it whole (`unrated`) for the app's picker, so the words are written here alone.
UNRATED = {
    "plain": ("plain definitions", "This puzzle's clues are plain definitions. Our rating measures how hard the "
                                   "wordplay is, so it has nothing to measure here."),
    "elsewhere": ("wordplay in other clues", "Each clue's wordplay in this puzzle belongs to a different answer, and "
                                             "our hints give only the definitions. Our rating measures the wordplay "
                                             "that leads to each answer, so it cannot rate this puzzle yet."),
    "numbers": ("number puzzle", "This puzzle's answers are numbers. Our rating measures wordplay and how rare the "
                                 "answer words are, so it has nothing to measure here."),
    "running": ("one running text", "This puzzle's clues are printed as one running text. Our rating compares "
                                    "puzzles clue by clue, and here no clue stands apart."),
}


def unrated(puzzle):
    """The UNRATED reason of a hinted puzzle difficulty.py gives no band, else None. "running" is a puzzle none of
    whose clues holds a hint of its own, so that nothing is left to explain in it and yet no clue is explained."""
    if puzzle.get("numeric") is True:
        return "numbers"
    if puzzle.get("wordplayElsewhere") is True:   # ahead of "plain": style() sees only definitions in its hints
        return "elsewhere"
    if is_straight(puzzle):
        return "plain"
    if not any(isinstance(item.get("annotation"), dict) for _, item in groups.clue_holders(puzzle)):
        return "running"
    return None


def is_straight(puzzle):
    return style(puzzle) == STRAIGHT


if __name__ == "__main__":
    import sys
    from collections import Counter

    import parallel
    from puzzle_io import read_puzzle_view
    from puzzle_paths import puzzle_files

    def row(path):
        p = read_puzzle_view(path)
        return p["id"], p.get("series"), p.get("date") or "", style(p)

    hits = [r for r in parallel.pmap(row, puzzle_files()) if r[3]]
    for (name, decade), n in sorted(Counter((s, (d[:3] + "0s") if d else "undated")
                                             for _, s, d, _ in hits).items()):
        print(f"{name:12} {decade:8} {n}")
    if "-v" in sys.argv:
        print(" ".join(sorted(i for i, *_ in hits)))
