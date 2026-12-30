#!/usr/bin/env python3
"""Spot a puzzle whose held clue text is cut short or garbled, before a model is bought on it.

An annotate session reads every clue, finds one that ends mid-sentence
(times-25739's 24-down "So (5)", toughie-571's 15-down "Stood before (9)",
OCR'd "demar", "Ea", "trans-") and withdraws: the whole session is lost,
and the puzzle comes back next night unless failed_inputs holds it. This is
the same finding made in code, for nothing, from the puzzle file alone.

    suspects(puzzle) -> {entry id: why}      the lights whose clue looks cut short
    gate(puzzles)    -> ({id: {entry: why}})  of those that are, for the burn's queue
    python3 tools/clue_cutoff.py ID...        say what each puzzle's file shows

Positive evidence only. A clue that is short, empty, a "See 9" pointer or a
cross-reference is legitimate (a linked entry's blank half, a one-word cryptic
definition, genius-108 published with no clue text), so shortness alone never
counts. The signals:
  mid-word     the text ends on a hyphen after letters ("depriving trans-")
  garble       (OCR channels only) two or more words not in the lexicon, or
               scraps like "tr", "ta", "mai"
  repeated     two lights hold the same clue words (source_rows.duplicated_clues):
               the source served one light's clue on another (sundaytel-2540's
               25-across); "See N" pointers never count, nor does a puzzle
               from the publisher's own feed, an answer held by every light
               of the repeat, "Unclued" or "Themeword", or a short category clue
               printed once across and once down (repeated_lights)
  concise      (scanned Times Jumbos) CONCISE_RUN clues in a row of one direction
               average under CONCISE_WORDS words: the concise crossword printed
               beside the Jumbo on the same grid (timesjumbo-798's 30 downs), or a
               direction with CONCISE_SHORT_CLUES plain clues of 3 words or fewer
               among cryptic ones (timesjumbo-1068's downs)
  digits       the text holds no letter and DIGIT_RUN or more numbers: a sudoku grid printed on the page ran into the
               clue (ftcryptic-13031's 23-down). The model's safety filter stops a hint session on it. A clue with words
               among its numbers (cryptic-22147's "...first picked from 10 11 5 6 7 14 12 15 4") is a real clue.
  digits-blank a light in HELD_BLANK whose text is blank or digits: the reader now leaves such a clue blank, and a blank
               is otherwise legitimate. Real words in the text lift the hold by themselves.
  blog         the puzzle's .blog file quotes a clue fragment ("clueFragment")
               with a word the held clue does not contain: the blog saw words
               the file lost (toughie-144's "cad")

A puzzle with a row in tools/data/reread_unfixable.json (a reread left its clue text
unmended: unfixable from the scan until the OCR reader changes) is held out of the burn
whatever its file shows, and no reread is asked for it (scan_queue.request_reread
refuses it too). Deleting the row lifts both.

A light with a row in SOURCE_CLUE_WRONG or SETTER_ERROR is exempt: its text was
already read against a source. The gate acts on the file as it is, so a repair
that changes the clue text lifts the hold by itself, and nothing is stored.
"""
import functools
import re
import sys
from pathlib import Path

import damaged_print
import lean_tables

HERE = Path(__file__).resolve().parent

#: Words a clue cannot stop on: it was cut before their object.
DANGLING = frozenset(["a", "an", "the", "of", "to", "for", "in", "with", "from", "by", "and", "or", "on", "at", "as", "into", "onto", "about", "after", "before", "around", "over", "under", "that", "which", "when", "if", "but", "not", "is", "are", "be", "being", "has", "have", "had", "was", "were", "this", "these", "those", "its", "his", "her", "their", "my", "our", "your", "some", "any", "each", "every", "than", "then", "so", "while", "where", "whose", "who", "whom"])
#: ...except a handful that do end clues: "...so", "...for", a one-word reply.
ENDS_OK = frozenset(["so"])
#: Two-letter and one-letter words a clue can hold whole.
SHORT_OK = frozenset(["a", "i", "o", "am", "an", "as", "at", "be", "by", "do", "go", "ha", "he", "hi", "if", "in", "is", "it", "me", "my", "no", "of", "oh", "ok", "on", "or", "ox", "so", "to", "up", "us", "we", "ye", "yo", "ah", "ay", "eh", "er", "em", "en", "ex", "id", "la", "lo", "ma", "pa", "pi", "re", "ta", "uh", "um"])


@functools.lru_cache(maxsize=1)
def lexicon():
    path = HERE / "data" / "lexicon.tsv"

    def build():
        with open(path, encoding="utf-8", errors="replace") as f:
            return lean_tables.WordBuckets(line.split("\t", 1)[0].lower() for line in f if not line.startswith("#"))
    # Asked `in` only: the words as text per first letters, built once and kept (tools/lean_tables.py), not a ~20 MB set.
    return lean_tables.cached("lexicon_lower", [path, Path(__file__)], build)


@functools.lru_cache(maxsize=1)
def unfixable():
    """{puzzle id: why} of the puzzles a reread could not mend (tools/data/reread_unfixable.json)."""
    import json
    with open(HERE / "data" / "reread_unfixable.json", encoding="utf-8") as f:
        return {k: v[0] for k, v in json.load(f).items()}


@functools.lru_cache(maxsize=1)
def exempt():
    import source_rows
    import validate_annotations
    return set(source_rows.SOURCE_CLUE_WRONG) | set(validate_annotations.SETTER_ERROR)


#: A clue of no letters with this many numbers is a block of sudoku digits, not a clue (measured over origin/master
#: puzzles: 13031, 13084, 12890, 13386 hold 20 to 30; cryptic-27220's "9 6 16", everyman-3846's cubes hold 3 to 6).
DIGIT_RUN = 8
#: {puzzle id: {light}} whose printed clue was digits and is (or is about to be) blank until the real text is filed.
HELD_BLANK = {}


def digits_why(text):
    """Why `text` is a block of digits (no letter, DIGIT_RUN or more numbers), or None. The one rule: validate_annotations
    and the filing path call this too."""
    text = text or ""
    if not re.search(r"[^\W\d_]", text) and len(re.findall(r"\d+", text)) >= DIGIT_RUN:
        return f"its text is a block of digits ({text.strip()[:30]!r}...), a sudoku grid printed in place of the clue"
    return None


def _letters(enum):
    return sum(int(n) for n in re.findall(r"\d+", enum or ""))


#: A word wholly in Greek letters, accented ones included; one Greek letter among Latin ones is a misreading.
GREEK = re.compile(r"[\u0370-\u03ff\u1f00-\u1fff]+")


#: Short forms the paper prints that are no scraps of a word: "24/25th", "22 ac.", "e.g." (telegraph-8787, telegraph-8260).
_ABBREVIATED = re.compile(r"(?i)\b\d+(?:st|nd|rd|th)\b|\b\d+\s*(?:ac|dn)\b|\be\.\s?g\b|\bi\.\s?e\b")


def clue_why(text, enum, ocr=False):
    """Why this clue looks cut short or garbled, or None. Never for an empty,
    short or "See N" clue: those are legitimate."""
    text = (text or "").strip()
    if digits_why(text):
        return digits_why(text)
    if not text or re.match(r"see\b", text, re.IGNORECASE) or re.search(r"\bsee\s+\d", text, re.IGNORECASE):
        return None
    tokens = re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*", text)
    if len(tokens) < 2:
        return None
    if re.search(r"[^\W\d_]-\s*$", text):
        return f"ends mid-word ({text[-12:]!r})"
    if ocr:
        lex = lexicon()
        # A word printed in Greek (listener-10's Homer) is in no English lexicon and is no misreading.
        # ... nor is a word the print itself damaged, which is marked (damaged_print).
        tokens = re.findall(r"[^\W\d_]+(?:['’-][^\W\d_]+)*",
                            _ABBREVIATED.sub(" ", damaged_print.WORD.sub(lambda m: " " if damaged_print.MARK in m[0] else m[0], text)))
        tokens = [t for t in tokens if "'" not in t and "’" not in t and not GREEK.fullmatch(t)]
        scraps = [t for t in tokens if len(t) <= 2 and t.lower() not in SHORT_OK and not t.isupper()]
        unknown = [t for t in tokens if len(t) >= 3 and t.islower()
                   and t.lower() not in lex and t.lower().rstrip("s") not in lex and "-" not in t]
        if len(scraps) + len(unknown) >= 2:
            return f"garbled words {(scraps + unknown)[:3]}"
    return None


def blog_missing(text, fragments):
    """The words of a blog-quoted clue fragment the held clue lacks, or []."""
    have = {w.lower() for w in re.findall(r"[^\W\d_]+", text or "")}
    miss = []
    for frag in fragments:
        if "[" in frag or "…" in frag:
            continue
        words = [w.lower() for w in re.findall(r"[^\W\d_]+", frag)]
        miss += [w for w in words if w not in have]
    return miss


def blog_fragments(puzzle):
    """{entry id: [clueFragment]} from the .blog file beside the puzzle, if any."""
    import json

    import puzzle_paths
    try:
        path = puzzle_paths.find_listed(puzzle["id"])
        blog = json.loads(Path(path).with_suffix(".blog").read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError, KeyError):
        return {}
    out = {}
    for eid, v in (blog.get("entries") or {}).items():
        out[eid] = [b["clueFragment"] for b in v.get("blocks") or ()
                    if isinstance(b, dict) and isinstance(b.get("clueFragment"), str)]
    return out


#: A word a light's clue is when the puzzle prints none ("Unclued", genius's; "Themeword", beelzebub-48's).
UNCLUED_TEXT = re.compile(r"[\W_]*(?:unclued|theme ?words?)[\W_]*", re.IGNORECASE)

#: A category a print gives two lights ("Tree", "Feminine name", "One of the U.S.A.") has no more words than this.
PRINTED_STUB_WORDS = 4
#: Puzzles whose short pair is not excused: the page has not been checked at both lights.
PAGE_UNCHECKED = frozenset({"listener-1387"})


def printed_stubs(by_id, ids):
    """Is the repeat `ids` one short clue at an across and a down of different numbers, as a print gives a category?"""
    if len(ids) != 2:
        return False
    a, b = (by_id[i] for i in ids)
    return ({a.get("direction"), b.get("direction")} == {"across", "down"} and a.get("number") != b.get("number")
            and len(((a.get("clue") or {}).get("text") or "").split()) <= PRINTED_STUB_WORDS)


def repeated_lights(puzzle):
    """[[entry id, ...]] of lights that hold the same clue words where that
    means a source lost one light's clue. Not: a puzzle the publisher's own feed
    serves as text (provenance: each light's clue is the setter's, as
    puzzle_integrity.check_duplicated_clues says: genius-151's paired
    clues, "Trim dealer?" twice in cryptic-29142), lights that all
    hold one answer (toughie-233's two parts of DEJAVU read under one clue),
    "Unclued" / "Themeword" / "[See instructions]" stubs, and a short category
    clue printed once across and once down (printed_stubs; not PAGE_UNCHECKED)."""
    import source_rows
    from groups import entry_id
    if (puzzle.get("source") or {}).get("retrievedFrom") == "publisher":
        return []
    entries = [e for e in puzzle.get("entries", ())
               if not UNCLUED_TEXT.fullmatch(((e.get("clue") or {}).get("text") or "").strip())]
    by_id = {entry_id(e): e for e in entries}
    out = []
    for ids in source_rows.duplicated_clues(entries):
        sols = {(by_id[i].get("solution") or "") for i in ids}
        if len(sols) == 1 and "" not in sols:
            continue
        if puzzle.get("id") not in PAGE_UNCHECKED and printed_stubs(by_id, ids):
            continue
        out.append(ids)
    return out


#: The series concise_lights was measured on, and its run: over the 231 Jumbos tools/gale_jumbo_read.py
#: filed and 150 hinted ones, the 29 holding the concise's clues have a run of ten averaging 2.0 to 3.6
#: words, every other 4.5 or more.
CONCISE_SERIES = "timesjumbo"
CONCISE_RUN, CONCISE_WORDS = 10, 4.0


#: A direction of a scanned Jumbo holding this many plain clues of CONCISE_SHORT words or fewer (no "?" or "!" ending) holds
#: the concise's, whether or not they stand in a run (timesjumbo-1068's down list has them among cryptic ones). Measured in CI
#: (tools/jumbo_concise_measure.py, 12-05) over every direction of 8+ clues: the 246 Gale Jumbos have 0-4 of them in 462
#: directions, 6 to 32 in 34; the 537 born-digital Jumbos 0-4 and the Sunday Times 0-5. The daily Times (scanned 1930s-40s
#: clues are brief) runs to 20, so it is no control. Nothing falls between 4 and 6 in the Jumbos.
CONCISE_SHORT_WORDS, CONCISE_SHORT_CLUES = 3, 6


def short_plain_lights(entries):
    """[(number, direction)] of the plain short clues (CONCISE_SHORT_WORDS words or fewer, not ending in "?" or "!", no
    "See N" pointer) of each direction of `entries` that holds CONCISE_SHORT_CLUES or more of them, else []."""
    out = []
    for way in ("across", "down"):
        short = []
        for e in sorted((e for e in entries if e.get("direction") == way), key=lambda e: e["number"]):
            text = ((e.get("clue") or {}).get("text") or "").strip()
            if (text and len(text.split()) <= CONCISE_SHORT_WORDS and not text.endswith(("?", "!"))
                    and not re.search(r"\bsee\s+\d", text, re.IGNORECASE)):
                short.append((e["number"], way))
        if len(short) >= CONCISE_SHORT_CLUES:
            out.extend(short)
    return out


def concise_lights(puzzle):
    """[entry id] of the lights of a scanned Times Jumbo that hold the clues of the concise crossword on its
    page: the reader laid a column of one list on the other's lights. A pointer ("See 4") and a blank are no
    evidence, and a short cryptic clue among long ones ("Union paper") is no run."""
    import provenance
    import series
    from groups import entry_id
    if series.of(puzzle) != CONCISE_SERIES or (puzzle.get("source") or {}).get("retrievedFrom") not in provenance.OCR_CHANNELS:
        return []
    out = set()
    for way in ("across", "down"):
        sized = []
        for e in sorted((e for e in puzzle.get("entries", ()) if e["direction"] == way), key=lambda e: e["number"]):
            text = ((e.get("clue") or {}).get("text") or "").strip()
            if text and not re.search(r"\bsee\s+\d", text, re.IGNORECASE):
                sized.append((entry_id(e), len(text.split())))
        for i in range(len(sized) - CONCISE_RUN + 1):
            run = sized[i:i + CONCISE_RUN]
            if sum(n for _, n in run) < CONCISE_WORDS * CONCISE_RUN:
                out.update(eid for eid, _ in run)
    out.update(f"{n}-{way}" for n, way in short_plain_lights(puzzle.get("entries", ())))
    return sorted(out)


def read_from_page(puzzle):
    """The lights whose withheld note carries `recheck` (tools/recheck_withheld.py): the run is handed the page and
    reads the clue off it, so a garble in the held text is why the puzzle runs, not a reason to hold it."""
    noted = [e for e in puzzle.get("entries", ()) if e.get("annotationWithheld")]
    if not noted:
        return set()
    import puzzle_io
    return {f"{e.get('number')}-{e.get('direction')}" for e in noted
            if puzzle_io.withheld_recorded(e) and e["annotationWithheld"].get(puzzle_io.RECHECK)}


def raw_suspects(puzzle):
    """{entry id: why} for the lights of `puzzle` whose clue looks cut short,
    exempt lights included: suspects() drops those after, so a change to the
    exempt rules needs no new reading of the file (the row cache holds this)."""
    import provenance
    from groups import entry_id
    ocr = (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS
    frags = blog_fragments(puzzle)
    out = {}
    for e in puzzle.get("entries", ()):
        clue = e.get("clue") if isinstance(e.get("clue"), dict) else {}
        eid = entry_id(e)
        why = clue_why(clue.get("text"), clue.get("enumeration"), ocr)
        if not why and eid in HELD_BLANK.get(puzzle.get("id"), ()) and not re.search(r"[^\W\d_]", clue.get("text") or ""):
            why = "its clue was a block of sudoku digits and is blank: held until the real clue text is filed"
        if not why and eid in frags and (clue.get("text") or "").strip():
            miss = blog_missing(clue["text"], frags[eid])
            if miss:
                why = f"the blog quotes {miss[:3]} which the held clue lacks"
        if why:
            out[eid] = why
    for ids in repeated_lights(puzzle):
        for eid in ids:
            out.setdefault(eid, f"its clue repeats {', '.join(i for i in ids if i != eid)}'s")
    for eid in concise_lights(puzzle):
        out.setdefault(eid, "it stands in a run of the concise crossword's clues")
    paged = read_from_page(puzzle) if out else ()
    return {eid: why for eid, why in out.items() if eid not in paged}


def suspects(puzzle):
    """{entry id: why} for the lights of `puzzle` whose clue looks cut short."""
    skip = exempt()
    return {eid: why for eid, why in raw_suspects(puzzle).items() if (puzzle["id"], eid) not in skip}


#: A reason that blames the text of the clue: cut short, garbled, mixed in, missing words, misread.
#: "No scan": the run was told no page image existed, which scan_crop's Gale page cut (2026-12-20 22:03) may have made untrue since
#: (timesjumbo-1011 28d "a word is missing after 'A' ... no scan exists", 991 34d "is not a clue to", 964 28d "belongs to another
#: puzzle" were left out of the 12-21 recheck by the narrower wording). Asked through blames_text, which leaves out
#: what the reason quotes.
FAULT = re.compile(
    r"cut[- ]?short|(?<!\b(?-i:[A-Z]) that is )cut[- ]?off|\b(?:is|was|are) cut\b(?! off)|truncat|garbl|corrupt|mangled|scrambl|(?<!wordplay is )incomplete|unfinished|fragment|"
    r"mixed|merged|run (?:in)?to|ran into|bled|stray|neighbour|adjacent|other clue|another clue|column|"
    r"missing (?:word|text|part|letter)|words? (?:missing|lost|dropped)|lost (?:word|text)|"
    r"mis-?read|mis-?OCR|OCR|not the (?:whole|full) clue|clue text is|clue is (?:cut|garbled|incomplete|wrong)|"
    r"(?:words?|letters?|text) (?:(?:may|must|might|seems?|appears?|to|have|has|been|be|being|is|are|was|were) )+(?:missing|lost|dropped)|"
    r"out of order|on two lights|page image|was printed|too many letters|\brestor(?:e|ing)\b|"
    r"no scan|misprint|wrong clue|is not a clue|belongs? to another|\b(?:is|are|been|was) (?:missing|lost)\b",
    re.IGNORECASE)
_QUOTED = re.compile(r"""(?<!\w)['"‘“].{1,300}?['"’”](?!\w)""")


def blames_text(why, clue=""):
    """Whether the withheld reason `why` blames the held text of the clue, so that a look at its page may settle it. A
    clue that is what was printed ("no word defines the answer") is not changed by one. The clue's own words
    say nothing of it: 'Mixed tail of 18 down', "This hall has upset fragments in it". Nor does its page mend a clue whose
    letters the print itself lost (damaged_print)."""
    if damaged_print.MARK in clue:
        return False
    if clue.strip():
        why = why.replace(clue.strip(), " ")
    return bool(FAULT.search(_QUOTED.sub(" ", why)))


def asks_for_page(item):
    """Whether `item`, an entry or a clue printed on one, is withheld for its text or until its page is read."""
    import puzzle_io
    held = item.get(puzzle_io.WITHHELD)
    return bool(held) and (not isinstance(held, dict) or held.get(puzzle_io.RECHECK) == puzzle_io.RECHECK_SCAN or blames_text(
        str(held.get("why") or ""), (item.get("clue") or {}).get("text") or ""))


_SPELT_OPEN = re.compile(r"\(\s*(?:two|three|four|five|six|seven|eight)\b", re.I)


#: How gate's "*" of a splice opens; its other "*" is unfixable()'s.
SPLICE = "a neighbouring clue's words are spliced into "


def is_splice(why):
    """Whether gate's reason `why` for a whole puzzle is of a splice, which a mended text lifts."""
    return why.startswith(SPLICE)


def spliced_lights(puzzle):
    """{entry id: why} of the clues whose text closes on a spelled word count with a neighbour's words inside it
    (file_archive_org_puzzles.count_spliced): OCR spliced pieces of the clues beside it. Nothing is stored: the
    finding goes when the text is mended. The (large) module is imported only for a text that could match."""
    out = {}
    for e in puzzle.get("entries", ()):
        clue = e.get("clue") if isinstance(e.get("clue"), dict) else {}
        text = clue.get("text") or ""
        if _SPELT_OPEN.search(text):
            import file_archive_org_puzzles as fa
            why = fa.count_spliced(text, clue.get("enumeration"))
            if why:
                out[f"{e.get('number')}-{e.get('direction')}"] = why
    paged = read_from_page(puzzle) if out else ()
    return {eid: why for eid, why in out.items() if eid not in paged}


def puzzle_row(path):
    """What gate keeps per puzzle file: its id, the raw suspects, whether its
    source is OCR'd, and the held text of each suspect light."""
    import json

    import provenance
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    found = raw_suspects(puzzle)
    spliced = spliced_lights(puzzle)
    texts = {f"{e['number']}-{e['direction']}": e["clue"].get("text") for e in puzzle.get("entries", ())
             if isinstance(e.get("clue"), dict) and f"{e.get('number')}-{e.get('direction')}" in {**found, **spliced}}
    return {"id": puzzle["id"], "found": found, "spliced": spliced, "texts": texts,
            "ocr": (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS}


def _blog_stamp(path, row):
    """The .blog beside a puzzle is read by raw_suspects but is not the file
    the row is keyed on: its size and mtime stand in for it."""
    try:
        st = path.with_suffix(".blog").stat()
    except OSError:
        return None
    return (st.st_size, st.st_mtime_ns)


def held_only(pids):
    """{puzzle id: {"*": why}} of the `pids` a reread could not mend: gate()'s
    answer without a look at any file."""
    unfix = unfixable()
    return {pid: {"*": unfix[pid]} for pid in pids if pid in unfix}


def judged_row(puzzle):
    """puzzle_row() of `puzzle` for a gate elsewhere (burn_facts), the exempt lights dropped and the channel its page came
    by beside it; None when no clue is in doubt."""
    import provenance
    from groups import entry_id
    found, spliced = suspects(puzzle), spliced_lights(puzzle)
    if not found and not spliced:
        return None
    channel = (puzzle.get("source") or {}).get("retrievedFrom")
    return {"found": found, "spliced": spliced, "channel": channel, "ocr": channel in provenance.OCR_CHANNELS,
            "texts": {entry_id(e): e["clue"].get("text") for e in puzzle.get("entries", ())
                      if isinstance(e.get("clue"), dict) and entry_id(e) in {**found, **spliced}}}


def gate(pids, read=None, log=None, judged=None):
    """{puzzle id: {entry id: why}} for the ids in `pids` whose file shows a cut-short clue. With `judged` ({id:
    judged_row()}) no file is opened: an id it does not have has no clue in doubt.

    `read(pid)` returns the puzzle dict (default: its file in the checkout, with
    the raw suspects of each file held in the row cache). An OCR'd
    puzzle's source is asked for a re-read (scan_queue.request_reread, the desktop's
    lane), once per reading; any other is appended to `log` (a path) as a row for
    the source-fix path. Neither is annotated until its clue text changes.

    One listed_once() scope covers the loop: a find per id was a stat of every
    year folder of its series, twice (the puzzle and its .blog), and 11-05
    that was two thirds of a 31k-id --backlog."""
    import json

    import provenance
    import puzzle_paths
    import scan_queue
    pids = list(pids)
    flagged = {}
    held = unfixable()
    skip = exempt() if judged is None else ()   # judged_row dropped them
    with puzzle_paths.listed_once():
        if read is None and judged is None:
            import row_cache
            paths = {pid: puzzle_paths.find_listed(pid) for pid in pids if pid not in held}
            have = sorted({p for p in paths.values() if p is not None})
            rows = {}
            # Chunked: bounds cached_map's memory. A re-plan's couple of thousand go by parts so small that each asks for
            # its own rows, not for all its map has stored and every name in git's index (300 MB, 12-27).
            size = row_cache.FEW if len(have) <= 2000 else 2000
            for i in range(0, len(have), size):
                part = have[i:i + size]
                rows.update(zip(part, row_cache.cached_map("clue_cutoff", puzzle_row, part, deps=_blog_stamp)))
        for pid in pids:
            if pid in held:
                flagged[pid] = {"*": held[pid]}
                continue
            if read is None:
                row = rows.get(paths[pid]) if judged is None else judged.get(pid)
                if row is None:  # queued, then renamed or removed: skip it
                    continue
                found = {k: v for k, v in row["found"].items() if (pid, k) not in skip}
                spliced = row.get("spliced", {})
                ocr, shown = row["ocr"], [(eid, row["texts"].get(eid, "")) for eid in {**found, **spliced}]
                puzzle = {"id": pid, "entries": ()}
            else:
                try:
                    puzzle = read(pid)
                except (OSError, ValueError, KeyError):
                    continue
                found = suspects(puzzle)
                spliced = spliced_lights(puzzle)
                ocr = (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS
                shown = [(eid, next((e["clue"].get("text") for e in puzzle["entries"]
                                     if f"{e['number']}-{e['direction']}" == eid), "")) for eid in {**found, **spliced}]
            if not found and not spliced:
                continue
            flagged[pid] = found
            if spliced:  # the whole puzzle waits (prereset_plan.cut_holds); the reread is asked, a mended text lifts it
                flagged[pid] = {**found, "*": SPLICE + ", ".join(spliced)}
            if ocr:
                scan_queue.request_reread(puzzle if read else _reload(paths[pid]) if judged is None
                                          else {"id": pid, "source": {"retrievedFrom": row["channel"]}}, shown, ["clueCutShort"])
            elif log:
                with open(log, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"id": pid, "lights": found}) + "\n")
    return flagged


def _reload(path):
    """The puzzle dict at `path`, for the few flagged OCR'd ones that need a re-read asked."""
    import json
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv):
    import json

    import puzzle_paths
    for pid in argv[1:]:
        puzzle = json.loads(puzzle_paths.find(pid).read_text(encoding="utf-8"))
        print(pid, suspects(puzzle) or "clean")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
