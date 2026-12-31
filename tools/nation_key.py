#!/usr/bin/env python3
"""The Nation's answers, from the setters' own solution printed a week later.

    python3 tools/nation_key.py report [N...]  # what each key gives, nothing written
    python3 tools/nation_key.py file [N...]    # file the puzzles the keys place
    python3 tools/nation_key.py braze          # fetch Braze's solution posts
    python3 tools/nation_key.py grade [--apply] [N...]  # grade the filed 1946-69 puzzles against the printed key

From about No 3243 every page of The Nation's cryptic (tools/fetch_nation.py)
prints "SOLUTION TO PUZZLE NO. <n>", Kosman and Picciotto's wordplay for the
week before: "1 ABSO(LUTE)LY (LA boys anag.) 6 hidden 10 DOG + MA". Most
entries spell the answer in capitals; "anag.", "hidden", "2 defs." and the
like give no letters. The capitals are read as the answer (key_letters), the
rest stay unanswered with the setter's note.

A key is checked against the puzzle before anything is written: an answer
must be its light's length, and the grid is rebuilt from the clue numbers
with the answers written in (reconstruct_grid with `words`), so an answer that
crosses wrongly finds no grid. One that does is dropped, and the rest tried
again (place). A light whose every cell the key's crossing answers fill is
answered from them, and a "hidden" one from the one run of its clue's letters
that fits its crossings (derive).

Braze's blog, the Nation Cryptic Crossword Forum (thenationcryptic.blogspot.com),
posted a full solution for most puzzles of 2012-07..2015-08, every answer
spelt out under its number ("1a / BOUND ARIES / BOUND ("certain") + ARIES"),
its notation marking the pieces ("PU}L{SE", "_UTTER", "M(<NEM ON<)ICS"). It
fills the lights the setters' key gives no letters for; where both spell one,
the setters' stands (the paper before a blog), and the grid judges both.

The puzzle is filed in puzzles/ with the key's answers as a partial key, the
shape a scan that kept part of its answer grid gets: tools/solve_packet.py
prints them as the paper's own and the backfill solves the rest around them.
"""
import difflib
import itertools
import re
from pathlib import Path
import sys
import time

import fetch_nation as fn
import groups
import nation_images as ni
import reconstruct_grid as rg

# "SOLUTION TO PUZZLE NO. 3272", and the pages that link the number.
SOLUTION = re.compile(r"SOLUTION TO\D{0,80}?(\d{3,4})")
# A line that carries on the solution: its headings and its numbered entries.
CARRIES_ON = re.compile(r"^>?\s*(?:ACROSS\b|DOWN\b|\d)")
MAX_LINES = 40
# What a key entry may print besides the answer's capitals: its pieces' joins.
ANSWER_ONLY = re.compile(r"^[A-Z\s+()\-.'’,&]+$")
# "S + ODA (rev.)" spells SODA but "[pl]ATTE (rev.)" means ETTA: a reversal's
# capitals may be either way round.
REVERSED = re.compile(r"\brev\b")
# How long the search for the one wrong answer may take, per puzzle.
LEAVE_ONE_OUT_SECONDS = 45
# The search with the key's answers written in, run once per puzzle, may go
# further than the filer's clue-list search (fetch_nation.MAX_NODES): 3499's
# list, every length known, ran out at 400,000 nodes and places at 3,000,000.
KEYED_MAX_NODES = 3_000_000


def solution_text(lines):
    """(number, text) of the solution a page's lines print, or None."""
    for i, line in enumerate(lines):
        m = SOLUTION.search(line)
        if not m:
            continue
        rest = [line[m.end():]]
        for more in lines[i + 1:i + 1 + MAX_LINES]:
            if not CARRIES_ON.match(more):
                break
            rest.append(more)
        return int(m.group(1)), " ".join(rest)
    return None


def solutions():
    """({puzzle number: (key text, page number)}, {number: page path}) over
    every held page. A key printed twice is the one on the page after the
    puzzle's; a puzzle printed twice is its plain page ("puzzle-no-1588",
    not "-0")."""
    out, pages = {}, {}
    for path in sorted(fn.PAGES.glob("*.html")):
        page = path.read_text()
        own = fn.meta(page)["number"]
        if own and (own not in pages or not re.search(r"-\d+-\d\.html$", path.name)):
            pages[own] = path
        found = solution_text(fn.lines_of(page))
        if not found:
            continue
        number, text = found
        if number not in out or own == number + 1:
            out[number] = (text, own)
    return out, pages


BRAZE = fn.downloads.NATION / "braze"
BRAZE_FEED = "https://thenationcryptic.blogspot.com/feeds/posts/default?alt=json&max-results=150&start-index={}"
BRAZE_TITLE = re.compile(r"solution\s*no[.,]?\s*(\d),?(\d{3})\b", re.IGNORECASE)


def braze_download():
    """Braze's post list (the blog's JSON feed, which carries summaries only)
    and every Nation solution post it names, into BRAZE."""
    (BRAZE / "posts").mkdir(parents=True, exist_ok=True)
    start, entries = 1, []
    while True:
        data = fn.get(BRAZE_FEED.format(start))
        (BRAZE / f"feed-{start}.json").write_text(data)
        got = fn.json.loads(data)["feed"].get("entry", [])
        entries += got
        if len(got) < 150:
            break
        start += 150
    for e in entries:
        m = BRAZE_TITLE.search(e["title"]["$t"])
        if not m:
            continue
        out = BRAZE / "posts" / f"{m.group(1)}{m.group(2)}.html"
        if out.exists():
            continue
        url = next(link["href"] for link in e["link"] if link["rel"] == "alternate")
        out.write_text(fn.get(url))


def braze_answers(post):
    """{(direction, number): letters} of one Braze solution post: each "1a"
    or "14d" line and the answer line under it, its capitals the answer (the
    lowercase and "_" are letters taken away, the rest notation)."""
    start = post.find("post-body entry-content")
    body = post[start:post.find("post-footer", start)]
    body = re.sub(r"(?i)<br\s*/?>|</(?:p|div|td|tr|li)>", "\n", body)
    lines = [ln.strip() for ln in fn.html.unescape(re.sub(r"<[^>]+>", "", body)).split("\n")]
    lines = [ln for ln in lines if ln]
    out = {}
    for ln, nxt in itertools.pairwise(lines):
        m = re.fullmatch(r"(\d{1,2})\s*([ad])", ln)
        if not m:
            continue
        letters = re.sub(r"[^A-Z]", "", nxt)
        if letters and not re.search(r"[a-z]{3}", nxt.replace("_", " ")):
            out[("across" if m.group(2) == "a" else "down", int(m.group(1)))] = letters
    return out


def braze_keys():
    """{puzzle number: braze_answers} over every held post."""
    return {int(p.stem): braze_answers(p.read_text())
            for p in sorted((BRAZE / "posts").glob("*.html"))}


def sections(text):
    """{"across": text, "down": text} of a key, either missing when absent."""
    m = re.search(r"\bACROSS\b(.*?)(?:\bDOWN\b(.*))?$", text, re.DOTALL)
    if not m:
        return {}
    out = {"across": m.group(1)}
    if m.group(2) is not None:
        out["down"] = m.group(2)
    return out


def items(section, numbers):
    """{number: entry text} of one direction's key, read in the order of
    `numbers`, the puzzle's own clue numbers for it. Each must start past the
    one before it, so "14 2 defs." is 14's "2 defs.", and a number the key
    skips (a linked light's continuation) is passed over."""
    out, pos, found = {}, 0, []
    for n in numbers:
        m = re.compile(rf"(?<![\w(+/\[]){n}(?!\d)(?:\s*&\s*\d+\s*[AD]?)?\s").search(section, pos)
        if not m:
            continue
        found.append((n, m.start(), m.end()))
        pos = m.end() + 1
    for k, (n, _, end) in enumerate(found):
        stop = found[k + 1][1] if k + 1 < len(found) else len(section)
        out[n] = section[end:stop].strip()
    return out


def key_letters(entry):
    """The answer a key entry spells, or None where it gives no letters.
    Bracketed lowercase notes go ("(LA boys anag.)"), a deletion goes
    ("[s]TIFFIN[g]"), a substitution keeps its new letters ("[s/N]-EEDLESS");
    what is left must be capitals and joins alone."""
    text = re.sub(r"\[[^\]/]*/([^\]]*)\]", r"\1", entry)
    text = re.sub(r"\[[^\]]*\]", "", text)
    while True:
        cut = re.sub(r"\([^()]*[a-z][^()]*\)", "", text)
        if cut == text:
            break
        text = cut
    text = text.strip()
    if not text or not ANSWER_ONLY.match(text):
        return None
    letters = re.sub(r"[^A-Z]", "", text)
    return letters or None


def key_for(read, text, braze=None):
    """{(direction, light index): (letters or None, entry text)} of a key
    against the puzzle's lights (fetch_nation.read_page's across, down).
    `braze` (braze_answers) fills what the setters' key spells no letters
    for, its text then ""."""
    _, _, across, down, _ = read
    parts = sections(text or "")
    braze = braze or {}
    out = {}
    for direction, lights in (("across", across), ("down", down)):
        got = items(parts.get(direction, ""), [lg[0] for lg in lights])
        for i, lg in enumerate(lights):
            letters, note = None, got.get(lg[0])
            if note is not None:
                letters = key_letters(note)
                if letters and REVERSED.search(note) and braze.get((direction, lg[0])) in (
                        letters, letters[::-1]):
                    letters, note = braze[(direction, lg[0])], ""
            if not letters and (direction, lg[0]) in braze:
                letters, note = braze[(direction, lg[0])], note or ""
            if note is not None:
                out[(direction, i)] = (letters, note)
    return out


def spec_of(across, down):
    return [(lg[0], d, lg[1]) for d, lights in (("across", across), ("down", down))
            for lg in lights]


def search(spec, words, groups, max_nodes=None):
    """(grid, why) for these lights with these answers written in: the
    filer's own search (fetch_nation.search_grid), so a 15x15 search that ran
    out of budget is the reason given, not the 13x13 one that then found
    nothing (3325, 3499, 3505 and 3507 were refused as "no grid" so)."""
    across = [[n, length] for n, d, length in spec if d == "across"]
    down = [[n, length] for n, d, length in spec if d == "down"]
    return fn.search_grid(across, down, groups, words=words, max_nodes=max_nodes)


def clashes(grid, spec, words):
    """Indices of `words` to drop so that the rest agree wherever two cross
    in `grid`: the word clashing with most others first, until none clash."""
    cells = rg.light_cells(grid)
    runs = [cells.get((n, d)) for n, d, _ in spec]
    words = list(words)
    dropped = []
    while True:
        at, count = {}, [0] * len(words)
        for k, (w, run) in enumerate(zip(words, runs)):
            if w and run:
                for c, ch in zip(run, w):
                    at.setdefault(c, []).append((k, ch))
        for hits in at.values():
            for k, ch in hits:
                count[k] += sum(1 for _, other in hits if other != ch)
        if not any(count):
            return dropped
        worst = max(range(len(words)), key=lambda k: count[k])
        dropped.append(worst)
        words[worst] = None


def place(read, key, printed=None):
    """(grid, words, dropped, why): the one grid the clue list and the key's
    answers make, the answers kept (one per light, None where unknown), and
    the indices of answers dropped for not fitting. An answer not its light's
    length is dropped first; then, with no grid, each answer in turn, keeping
    the one drop that leaves a grid. With `printed` (the page's own grid,
    tools/nation_images.py) there is no search: an answer is dropped for not
    being its light's length there or for clashing with its crossers."""
    _, _, across, down, groups = read
    spec = spec_of(across, down)
    if printed is not None:
        cells = rg.light_cells(printed)
        spec = [(n, d, len(cells.get((n, d)) or ())) for n, d, _ in spec]
    index = [(d, i) for d, lights in (("across", across), ("down", down))
             for i in range(len(lights))]
    words, dropped = [], []
    for k, (d, i) in enumerate(index):
        letters = (key.get((d, i)) or (None, ""))[0]
        if letters and spec[k][2] is not None and len(letters) != spec[k][2]:
            dropped.append(k)
            letters = None
        if letters and spec[k][2] is None:
            letters = None   # a linked light's share of its answer is not printed
        note = (key.get((d, i)) or (None, ""))[1]
        if letters and REVERSED.search(note) and key_letters(note) == letters:
            letters = None   # which way round the capitals are, place_reversed says
        words.append(letters)
    if not any(words):
        return None, words, dropped, "the key gives no answers"
    if printed is not None:
        out = clashes(printed, spec, words)
        return printed, [None if k in out else w for k, w in enumerate(words)], dropped + out, None
    grid, why = search(spec, words, groups, max_nodes=KEYED_MAX_NODES)
    if grid is not None:
        return grid, words, dropped, None
    if "grids fit" not in (search(spec, [None] * len(spec), groups)[1] or ""):
        return None, words, dropped, f"{why}, and the clue list alone gives no grid"
    deadline = time.monotonic() + LEAVE_ONE_OUT_SECONDS
    for k in [k for k, w in enumerate(words) if w]:
        if time.monotonic() > deadline:
            break
        trial = words[:k] + [None] + words[k + 1:]
        g, _ = search(spec, trial, groups)
        if g is not None:
            return g, trial, dropped + [k], None
    return None, words, dropped, why


def clue_letters(entry):
    return re.sub(r"[^A-Z]", "", (entry["clue"].get("text") or "").upper())


def derive(entries, notes):
    """Answer the unanswered entries the grid fixes, in place: every cell
    filled by a crossing answer, or a "hidden" one (by the setter's `notes`,
    entry id -> key text) the one run of its clue's letters, forwards or for
    "rev." backwards, that agrees with every filled cell. Repeats until
    nothing changes; returns the ids answered."""
    from groups import entry_id
    done = []
    while True:
        known = {}
        for e in entries:
            if e.get("solution"):
                for c, ch in zip(groups.cells(e), e["solution"]):
                    known[c] = ch
        changed = False
        for e in entries:
            if e.get("solution"):
                continue
            cells = groups.cells(e)
            word = None
            if all(c in known for c in cells):
                word = "".join(known[c] for c in cells)
            note = notes.get(entry_id(e)) or ""
            if word is None and re.fullmatch(r"(?:rev\.\s*)?hidden\.?(?:\s*rev\.)?", note.strip()):
                text = clue_letters(e)
                if "rev" in note:
                    text = text[::-1]
                n = len(cells)
                fits = {text[i:i + n] for i in range(len(text) - n + 1)
                        if all(known.get(c, ch) == ch for c, ch in zip(cells, text[i:i + n]))}
                if len(fits) == 1:
                    word = fits.pop()
            if word is None and note and REVERSED.search(note):
                spelt = key_letters(note)
                if spelt and len(spelt) == len(cells):
                    fits = {w for w in (spelt, spelt[::-1])
                            if all(known.get(c, ch) == ch for c, ch in zip(cells, w))}
                    crossed = sum(c in known for c in cells)
                    if len(fits) == 1 and crossed:
                        word = fits.pop()
            if word:
                e["solution"] = word
                done.append(entry_id(e))
                changed = True
        if not changed:
            return done


def merge_filed(held, keyed):
    """`held`, a filed puzzle, with the answers of `keyed` (the same puzzle
    rebuilt on the key's grid) where it has none; None when the two grids
    differ, light for light."""
    from groups import entry_id
    shape = lambda p: sorted((entry_id(e), e["position"]["x"], e["position"]["y"], e["length"])
                             for e in p["entries"])
    if shape(held) != shape(keyed):
        return None
    got = {entry_id(e): e.get("solution") for e in keyed["entries"]}
    for e in held["entries"]:
        if not e.get("solution") and got.get(entry_id(e)):
            e["solution"] = got[entry_id(e)]
    return held


def settle_spellings(entries):
    """An annotation written before the key spells its answer. Once the
    answer is filed that spelling is derived (annotation.view) and goes; an
    answer other than the one spelt is a reading the key contradicts, so the
    light is left open for a look. Returns the ids left open."""
    from groups import entry_id
    contradicted = []
    for e in entries:
        spelt = (e.get("annotation") or {}).get("spelling")
        if not spelt or not e.get("solution"):
            continue
        if re.sub(r"[^A-Z]", "", spelt.upper()) == e["solution"]:
            del e["annotation"]["spelling"]
        else:
            e["solution"] = None
            contradicted.append(entry_id(e))
    return contradicted


def by_order(number, read, key):
    """(puzzle, report) for a held clues-only record whose clue numbers place
    no grid but whose key spells every light: its answers in printed order,
    the grid they cross in (clues_only.promote, the backfill's own route), or
    None."""
    from groups import entry_id

    import clues_only
    record = clues_only.read(fn.puzzle_id(fn.SERIES, number))
    _, _, across, down, _ = read
    if record is None:
        return None
    answers = {}
    for direction, lights in (("across", across), ("down", down)):
        got = [(key.get((direction, i)) or (None,))[0] for i in range(len(lights))]
        if not all(got) or len(got) != len(record["clues"][direction]):
            return None
        answers[direction] = got
    puzzle, _ = clues_only.promote(record, answers)
    if puzzle is None:
        return None
    for direction in ("across", "down"):
        entries = sorted((e for e in puzzle["entries"] if e["direction"] == direction),
                         key=lambda e: e["number"])
        if [e["length"] for e in entries] != [len(w) for w in answers[direction]]:
            return None
        for e, w in zip(entries, answers[direction]):
            e["solution"] = w
    return puzzle, {"keyed": sum(map(len, answers.values())), "dropped": [], "derived": [],
                    "open": [entry_id(e) for e in puzzle["entries"] if not e.get("solution")],
                    "filed": False, "gained": len(puzzle["entries"]), "notes": {}}


def keyed_puzzle(number, keys=None, known=None, braze=None):
    """(puzzle, report) for Nation `number` answered from its key, or (None,
    why not). report: {"keyed", "dropped", "derived", "open", "notes"}."""
    import puzzle_paths
    from groups import entry_id
    keys, pages = keys if keys is not None else solutions()
    braze = braze_keys().get(number) if braze is None else braze.get(number)
    path = pages.get(number) or fn.PAGES / f"puzzle-no-{number}.html"
    if not path.is_file():
        return None, "its own page is not held"
    page = path.read_text()
    known = known if known is not None else fn.original_dates()
    read, why = fn.read_page(page, known)
    if read is None:
        return None, why
    key = key_for(read, (keys.get(number) or ("",))[0], braze) if (number in keys or braze) else {}
    printed, _ = ni.printed_grid(page, read[2], read[3], read[4])
    key, pic_why = picture_key(number, read, key, printed)
    if not key:
        if number not in keys and not braze and not pic_why:
            return None, "no held page prints its solution, and Braze posted none"
        return None, pic_why or "the key's entries did not read"
    import clues_only
    held = clues_only.read(fn.puzzle_id(fn.SERIES, number))
    broken = held and clues_only.implausible(held)
    if printed is not None:
        grid, words, dropped, why = place(read, key, printed)
    elif broken:
        # No grid holds the clue list as numbered: only every answer, in
        # order, can place it.
        grid, words, dropped, why = None, [], [], broken
    else:
        grid, words, dropped, why = place(read, key)
    if grid is None:
        whole = by_order(number, read, key)
        if whole is not None:
            return whole
        return None, f"no single grid holds the key's answers: {why}"
    url = next((u for u in fn.json.loads(fn.URLS.read_text())
                if fn.page_path(u).name == path.name), f"{fn.SITE}/article/archive/{path.stem}/")
    filed = puzzle_paths.find(fn.puzzle_id(fn.SERIES, number))
    puzzle, why = fn.build(page, url, known, grid=grid,
                           origin="published" if printed is not None else "reconstructed")
    if puzzle is None:
        return None, why
    _, _, across, down, _ = read
    lights = [(d, lg[0]) for d, ls in (("across", across), ("down", down)) for lg in ls]
    answers, notes = {}, {}
    for (d, n), w, k in zip(lights, words, [(d, i) for d, ls in (("across", across), ("down", down))
                                             for i in range(len(ls))]):
        eid = f"{n}-{d}"
        if w:
            answers[eid] = w
        if k in key:
            notes[eid] = key[k][1]
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    for eid, w in answers.items():
        if eid in by_id and len(w) == by_id[eid]["length"]:
            by_id[eid]["solution"] = w
    if filed:
        from puzzle_io import read_puzzle_file
        before = sum(bool(e.get('solution')) for e in read_puzzle_file(filed)['entries'])
        puzzle = merge_filed(read_puzzle_file(filed), puzzle)
        if puzzle is None:
            return None, "the filed grid is not the one the key places"
    derived = derive(puzzle["entries"], notes)
    contradicted = settle_spellings(puzzle["entries"])
    derived = [eid for eid in derived if eid not in contradicted]
    open_ = [entry_id(e) for e in puzzle["entries"] if not e.get("solution")]
    gained = len(puzzle["entries"]) - len(open_) - (before if filed else 0)
    return puzzle, {"keyed": len(answers), "dropped": [lights[k] for k in dropped],
                    "derived": derived, "open": open_, "filed": bool(filed), "gained": gained,
                    "notes": {eid: notes[eid] for eid in open_ if eid in notes}}


def picture_key(number, read, key, printed):
    """(key, why): `key` with the solution picture's letters (the next page's
    s<N>.jpg, tools/nation_images.py) for every light, when the text key is
    missing or leaves a light open. The picture is the grid as printed, so a
    themed entry (3505's lisp: SUNDER is THUNDER) reads as entered. It is
    refused if it disagrees with any text answer of its light's length (either
    way round, for a reversal). VLM down: an empty key stays empty (the
    puzzle stays due); a text key is used alone."""
    _, _, across, down, _ = read
    if printed is None or not ni.image_url(
            (fn.PAGES / f"puzzle-no-{number + 1}.html").read_text()
            if (fn.PAGES / f"puzzle-no-{number + 1}.html").is_file() else "", "solution"):
        return key, None
    lights = [(d, i) for d, ls in (("across", across), ("down", down)) for i in range(len(ls))]
    if key and all((key.get(k) or (None,))[0] for k in lights):
        return key, None
    try:
        letters, why = ni.solution_letters(number, printed)
    except ni.VlmDown as e:
        return key, None if key else f"the solution is a picture and the VLM is down ({e}); left due"
    if letters is None:
        return key, None if key else f"the solution picture did not read: {why}"
    seen = ni.key_from_letters(letters, printed, across, down)
    for k, (w, _) in key.items():
        got = (seen.get(k) or ("",))[0]
        if w and len(w) == len(got) and w not in (got, got[::-1]):
            return key, None if key else f"the solution picture reads {got} where the key has {w}"
    return {k: (w, (key.get(k) or (None, ""))[1]) for k, (w, _) in seen.items()}, None


def notes_for(puzzle):
    """{entry id: the setters' note} for a filed Nation puzzle's unanswered
    lights, off the page printing its solution (the next number's, held as
    "puzzle-no-<n+1>.html"); {} when none is held. tools/solve_packet.py
    shows each beside its clue: "anag.", "hidden", "2 defs." say what kind
    of clue it is."""
    from groups import entry_id
    if puzzle.get("series") != fn.SERIES or not isinstance(puzzle.get("number"), int):
        return {}
    path = fn.PAGES / f"puzzle-no-{puzzle['number'] + 1}.html"
    found = solution_text(fn.lines_of(path.read_text())) if path.is_file() else None
    if not found or found[0] != puzzle["number"]:
        return {}
    parts, out = sections(found[1]), {}
    for direction in ("across", "down"):
        entries = sorted((e for e in puzzle["entries"] if e["direction"] == direction),
                         key=lambda e: e["number"])
        got = items(parts.get(direction, ""), [e["number"] for e in entries])
        for e in entries:
            if not e.get("solution") and got.get(e["number"]):
                out[entry_id(e)] = got[e["number"]]
    return out


# --- 1946-69: the key printed in the paper itself, read off archive.org's text ---
#
# archive.org holds the bound half-years as nation<vol><jan|jul>newy (vol 164 =
# 1947 Jan; two a year to 1969) and, for 1948-49, one item per issue
# (sim_nation_<date>_<vol>_<no>). Their djvu text prints "SOLUTION TO PUZZLE NO.
# N" with "ACROSS: 1 Gamecocks; 6 Scalp; ... DOWN: 1 and 13 Goings on; ..." a
# week or two after the puzzle. Linked entries ("1 and 13") run the answer over
# the lights in turn, split by their lengths. The text is OCR: a word of the
# wrong length is dropped, and one that breaks a crossing is the noise, not our
# answer (prune).
CACHE = None
#: Keys read off the page image by eye where the djvu text is too garbled to parse:
#: {puzzle number: (ACROSS text, DOWN text, item id and leaf)}, as the paper prints them.
MANUAL_KEYS = {
    899: ("1 Gobbled; 5 Prepaid; 9 Imposts; 10 Earshot; 11 and 13 Loan sharks; 12 and 17 Rescue; "
          "14 Dietary; 16 Dockers; 18 Suspend; 21, 24 and 6 The salt of the earth; 26 Sir; 27 Arena; "
          "29 Uranium; 30 Dudgeon; 31 Humoral",
          "1 Grilled; 2 Biplane; 3 Lasts; 4 Destroy; 5 and 28 Pressed for time; 7 Ash tree; 8 Detests; "
          "15 Aye; 18 Scoffed; 19 Sutured; 20 Discern; 21 Through; 22 Atelier; 23 Trammel; 25 Exile; "
          "27 Alarm", "nation192jannewy leaf n124"),
}
KEY_HEAD = re.compile(r"SOLUTION\s+TO\s+PUZZLE\s+N[O0]\.?\s*(\d{2,4})", re.I)
KEY_ITEM = re.compile(r"^(\d{1,2})(?:\s+and\s+(\d{1,2})(?:\s+(across|down)\b)?)?\s+(.+)$", re.I | re.S)
WINDOW_DAYS = 35


def fetch_text(ident):
    """The djvu text of archive.org item `ident`, cached on disk, '' when absent."""
    import urllib.error

    import downloads
    import http_fetch
    global CACHE
    CACHE = CACHE or downloads.NATION_SCANS / "key-text"
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{ident}.txt"
    if not path.exists():
        url = f"https://archive.org/download/{ident}/{ident}_djvu.txt"
        try:
            path.write_bytes(http_fetch.polite_bytes(url, timeout=600))
        except urllib.error.HTTPError as err:
            if err.code in http_fetch.RETRY_STATUSES:
                raise  # busy, not absent: an empty file would stand for good
            path.write_bytes(b"")
    return path.read_text(errors="replace")


def issue_ids(fetch=True):
    """{date: item id} of archive.org's per-issue sim_nation items of 1948-49 ({} when the list is not cached and `fetch` is off)."""
    import json

    import downloads
    import http_fetch
    cache = downloads.NATION_SCANS / "key-text"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / "issues.json"
    if not path.exists():
        if not fetch:
            return {}
        url = ("https://archive.org/advancedsearch.php?q=identifier%3Asim_nation_194*"
               "&fl%5B%5D=identifier&rows=1000&output=json")
        path.write_bytes(http_fetch.polite_bytes(url))
    docs = json.loads(path.read_text())["response"]["docs"]
    out = {}
    for d in docs:
        m = re.match(r"sim_nation_(\d{4}-\d\d-\d\d)_", d["identifier"])
        if m:
            out.setdefault(m[1], []).append(d["identifier"])
    return out


def item_ids(date, fetch=True):
    """The archive.org items that may print the key of a puzzle dated `date`
    (YYYY-MM-DD): the bound half-years around it, or the per-issue items of 1948-49."""
    import datetime
    d0 = datetime.date.fromisoformat(date)
    out = []
    if "1948" <= date[:4] <= "1949":
        for day, ids in sorted(issue_ids(fetch).items()):
            if 0 <= (datetime.date.fromisoformat(day) - d0).days <= WINDOW_DAYS:
                out += ids
    for off in (0, WINDOW_DAYS):
        d = d0 + datetime.timedelta(days=off)
        vol = 164 + 2 * (d.year - 1947) + (d.month >= 7)
        ident = f"nation{vol}{'jul' if d.month >= 7 else 'jan'}newy"
        if ident not in out:
            out.append(ident)
    return out


def printed_keys(date, loose=False):
    """[(printed number, (ACROSS text, DOWN text), item id)] of every key the items
    around `date` print (OCR'd numbers may be wrong: the caller matches by answers).
    `loose` finds them by their "DOWN:" alone, the heading lost to the OCR (number 0):
    the half before it is the 1500 characters back to the last "ACROSS:"."""
    out = []
    for ident in item_ids(date):
        text = fetch_text(ident)
        if loose:
            for d in re.finditer(r"DOWN\s*[:;.,—-]", text):
                before = text[max(0, d.start() - 1500):d.start()]
                a = list(re.finditer(r"ACROSS\s*[:;.,—-]", before))
                tail = text[d.end():d.end() + 1500]
                end = tail.find(".")
                out.append((0, (before[a[-1].end():] if a else before, tail[:end] if end > 0 else tail), ident))
            continue
        for m in KEY_HEAD.finditer(text):
            body = text[m.end():m.end() + 2200]
            a = re.search(r"ACROSS\s*[:;.,—-]", body)
            d = re.search(r"DOWN\s*[:;.,—-]", body)
            if not d or (a and a.end() > d.start()):
                continue  # the OCR may have lost "ACROSS:"; "DOWN:" it needs
            tail = body[d.end():]
            end = tail.find(".")
            out.append((int(m[1]), (body[a.end() if a else 0:d.start()], tail[:end] if end > 0 else tail), ident))
    return out


# --- the clue lists in the same text: a second reading of a filed clue (cut and spliced clues) ---
# The djvu text of a bound volume prints the clue lists too, as archive.org's own OCR reads them: noisy (columns run
# into each other, page headers and stray letters land in a clue) but a reading independent of ours. A clue of ours
# that is the archive's clue with words missing, or ends in another printed clue's words, is cut or spliced. Only
# structure decides, no similarity score: the archive clue is the text from our clue's own number to its count (or
# the next clue's number); OCR noise (a stray token, a digit, another of our clues' words) is never evidence.
CLUE_START = re.compile(r"^[\W_]{0,3}(\d{1,2})(?![\d,.;:])\s+(?=[A-Za-z\"“‘'(])")
ACROSS_HEAD = re.compile(r"\bACROSS\b\s*[:;.,—-]?")
DOWN_HEAD = re.compile(r"^\W*DOWN\b\s*[:;.,—-]?\W*$", re.M)
CLUE_LEAD = re.compile(r"^(?:and\s+\d{1,2}(?:\s+(?:across|down|dn|ac))?[\s.,:;]*|,\s*\d{1,2}(?:\s+(?:across|down))?[\s.,:;]*)", re.I)
CLUE_COUNT = re.compile(r"\(\s*\d[\d\s,;.'’\-–]*\)")


def clue_windows(text, number):
    """The stretches of volume `text` that may hold puzzle `number`'s clue lists: the characters before the key of the
    puzzle before it, printed under them, else before the page's own "Puzzle No. N" line."""
    out = [text[max(0, m.start() - 6500):m.start()] for m in KEY_HEAD.finditer(text) if int(m[1]) == number - 1]
    if not out:
        for m in re.finditer(r"Puzzle\s+N[o0]\.?\s*%d\b" % number, text):
            nxt = KEY_HEAD.search(text, m.end())
            end = nxt.start() if nxt and nxt.start() - m.end() < 4500 else m.end() + 2500
            out.append(text[max(0, m.start() - 6500):end])
    return out


def archive_clues(window, numbers):
    """{(number, direction): the clue's words as the archive prints them} for the lights `numbers`
    ({"across": [n, ...], "down": [...]}) whose number starts a line of `window` in the list's order; a light whose
    number the OCR lost is absent (no verdict, never a guess)."""
    last = None
    for last in ACROSS_HEAD.finditer(window):
        pass
    body = window[last.end():] if last else window
    down = DOWN_HEAD.search(body)
    parts = [("across", body[:down.start()] if down else body)] + ([("down", body[down.end():])] if down else [])
    out = {}
    for direction, part in parts:
        order, at, chunks, cur = sorted(numbers[direction]), 0, [], None
        for line in part.split("\n"):
            m = CLUE_START.match(line)
            hit = [k for k in range(at, len(order)) if m and order[k] == int(m[1])]
            if hit:
                at, cur = hit[0] + 1, [int(m[1]), line[m.end():]]
                chunks.append(cur)
            elif cur is not None:
                cur[1] += "\n" + line
        for n, t in chunks:
            t = CLUE_LEAD.sub("", t.lstrip())
            count = CLUE_COUNT.search(t)
            out[(n, direction)] = clue_words(t[:count.start()] if count else t)
    return out


def clue_words(text):
    """The lower-cased words of a clue, a line-end hyphen joined."""
    text = re.sub(r"-\s*\n\s*", "", text or "").replace("’", "'").replace("‘", "'")
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text.lower())


def _common(a, b):
    k = 0
    while k < min(len(a), len(b)) and a[k] == b[k]:
        k += 1
    return k


def _run_in(small, big):
    return bool(small) and any(big[i:i + len(small)] == small for i in range(len(big) - len(small) + 1))


def added(ours, theirs):
    """The runs of two words or more our clue holds beyond the archive's, where ours is all of the archive's words, in order,
    with those runs set in; [] otherwise. A run holding a digit is a count or its label."""
    ops = difflib.SequenceMatcher(None, theirs, ours, autojunk=False).get_opcodes()
    if not theirs or any(tag not in ("equal", "insert") for tag, *_ in ops):
        return []
    return [ours[j1:j2] for tag, _, _, j1, j2 in ops
            if tag == "insert" and j2 - j1 > 1 and not any(t.isdigit() for t in ours[j1:j2])]


def beside_print(tails, text):
    """Whether the print beside the clue column was read into the clues: what one light's clue runs on with past the archive's
    words and what another's does stand one after the other in the volume `text`, as two lines of the next column (nation-131,
    1945-10-20: a letter's lines, one to each down clue). `tails` is {light: those words}. One light's extra words prove
    nothing: the archive loses words of a clue too ("When it sounds, comes back in" for "the Caledonian comes back")."""
    if len(tails) < 2:
        return False
    volume = f" {' '.join(clue_words(text))} "
    return any(one != two and f" {' '.join(a + b)} " in volume for one, a in tails.items() for two, b in tails.items())


def compare_clue(ours, theirs, others_ours, others_theirs):
    """How our clue words `ours` stand to the archive's `theirs` (None when it has none): "same", "cut" (ours is the
    archive's with a run of words missing at its end), "dropped" (missing inside), "spliced" (ours swaps a run for the
    end of another printed clue), else None: no verdict. A missing run counts only with two or more words, no digit or
    stray letter in it, and not being words of another of our clues (the archive's columns run on into each other)."""
    if not ours or not theirs or ours == theirs:
        return "same" if ours and ours == theirs else None
    p = _common(ours, theirs)
    s = _common(ours[p:][::-1], theirs[p:][::-1])
    mine, printed = ours[p:len(ours) - s], theirs[p:len(theirs) - s]
    if not mine and len(printed) > 1 and not any(t.isdigit() or (len(t) == 1 and t not in "ai") for t in printed) \
            and not any(_run_in(printed, o) for o in others_ours):
        return "cut" if p == len(ours) else "dropped"
    if mine and printed and len(mine) > 1 and any(o[-len(mine):] == mine for o in others_theirs):
        return "spliced"
    return None


#: CHECK_NATION: how long the filer waits for an item's page text (seconds, one try, no retries), and how long a failed
#: fetch is not tried again (seconds): a slow or absent archive.org costs a read one bounded wait an hour, never a stall.
FETCH_WAIT = 30
FAIL_WAIT = 3600


def bounded_text(ident):
    """The page text of item `ident` when the cache holds it or one bounded try gets it, else None (the check is then not
    done). A failed try leaves `ident`.failed, which stops a retry for FAIL_WAIT; an item archive.org has none of is cached
    as an empty text, as fetch_text does."""
    import urllib.error

    import downloads
    import http_fetch
    global CACHE
    CACHE = CACHE or downloads.NATION_SCANS / "key-text"
    path, failed = CACHE / f"{ident}.txt", CACHE / f"{ident}.failed"
    # A text already held is read before the cache directory is made: a mkdir refused there ended the check as "check failed:
    # PermissionError" on Nation first reads whose volume text was on the disk.
    if path.exists():
        return path.read_text(errors="replace")
    CACHE.mkdir(parents=True, exist_ok=True)
    if failed.exists() and time.time() - failed.stat().st_mtime < FAIL_WAIT:
        return None
    url = f"https://archive.org/download/{ident}/{ident}_djvu.txt"
    try:
        body = http_fetch.polite_bytes(url, timeout=FETCH_WAIT, backoff=())
    except urllib.error.HTTPError as err:
        if err.code in http_fetch.RETRY_STATUSES:
            failed.touch()
            return None
        body = b""
    except Exception:  # a timeout, a reset, a bad host: the check is not done, the read goes on
        failed.touch()
        return None
    tmp = path.with_suffix(".part")
    tmp.write_bytes(body)
    tmp.replace(path)
    return body.decode(errors="replace")


def page_check(puzzle, texts=None):
    """(flags, note) of Nation `puzzle` against archive.org's page text: flags as check_puzzle's, from the first item whose text holds
    the puzzle's clue lists; note says why nothing was checked ("" when it was). `texts` ({item id: text}) stands in for the cache."""
    try:
        if texts is None:
            texts = {}
            for ident in item_ids(puzzle["date"], fetch=False):
                got = bounded_text(ident)
                if got:
                    texts[ident] = got
        for ident, text in texts.items():
            if clue_windows(text, puzzle["number"]):
                return check_puzzle(puzzle, text), ""
        return {}, "no page text with the clue lists" if texts else "page text not available"
    except Exception as err:  # evidence only: a puzzle the check cannot read files as before
        return {}, f"check failed: {type(err).__name__}"


def check_puzzle(puzzle, text):
    """{"number-direction": (kind, archive words)} of the clues of filed `puzzle` that volume `text` shows cut or
    spliced (compare_clue), or holding the lines of other print beside them ("added": beside_print). Pointers are compared by their number alone."""
    numbers = {d: [e["number"] for e in puzzle["entries"] if e["direction"] == d] for d in ("across", "down")}
    theirs = {}
    for window in clue_windows(text, puzzle["number"]):
        got = archive_clues(window, numbers)
        if len(got) > len(theirs):
            theirs = got
    ours = {(e["number"], e["direction"]): clue_words(e["clue"].get("text")) for e in puzzle["entries"]}
    out, extra, tails = {}, {}, {}
    for e in puzzle["entries"]:
        key = (e["number"], e["direction"])
        if key not in theirs or groups.is_pointer(e["clue"].get("text"), counted=True):
            continue
        if runs := added(ours[key], theirs[key]):
            extra[key] = runs
            if ours[key][:len(theirs[key])] == theirs[key]:
                tails[key] = ours[key][len(theirs[key]):]
        kind = compare_clue(ours[key], theirs[key], [v for k, v in ours.items() if k != key],
                            [v for k, v in theirs.items() if k != key])
        if kind in ("cut", "dropped", "spliced"):
            out[groups.entry_id(e)] = (kind, " ".join(theirs[key]))
    if beside_print(tails, text):
        for e in puzzle["entries"]:
            if (e["number"], e["direction"]) in extra:
                out[groups.entry_id(e)] = ("added", " ".join(theirs[(e["number"], e["direction"])]))
    return out


_LEXICON = set()


def known(word):
    """Whether `word` is in the Lufz lexicon (tools/data/lexicon.tsv)."""
    if not _LEXICON:
        for line in (Path(__file__).resolve().parent / "data" / "lexicon.tsv").read_text(encoding="utf-8").splitlines()[1:]:
            _LEXICON.add(line.split("\t", 1)[0].upper())
    return word in _LEXICON


def key_items(section, direction):
    """[(first number, second number or None, its direction, letters)] of one half of a key."""
    out = []
    text = re.sub(r"-\s*\n\s*", "", section)
    text = re.sub(r"(?<=[a-z])-\s+(?=[a-z])", "", text)
    # An item starts at a number followed by a word, but not at the "16" of "1 and 16 down".
    for raw in re.split(r"(?<!\band)\s+(?=\d{1,2}\s+(?:and\s+\d{1,2}\s+)?[A-Za-z])", text):
        raw = " ".join(raw.split()).strip(" .;:,—-")
        m = KEY_ITEM.match(raw)
        if not m:
            continue
        other = None
        if m[2]:
            other = m[3].lower() if m[3] else None  # else key_answers tries both
        letters = re.sub(r"[^A-Z]", "", m[4].upper())
        out.append((int(m[1]), int(m[2]) if m[2] else None, other, letters))
    return out


def key_answers(puzzle, sections):
    """{light id: letters} of the key's words that are their light's length."""
    lights = {(e["number"], e["direction"]): e for e in puzzle["entries"]}
    got = {}
    for direction, section in zip(("across", "down"), sections):
        for n1, n2, d2, letters in key_items(section, direction):
            first = lights.get((n1, direction))
            if n2 is None:
                if first and first["length"] == len(letters):
                    got[f"{n1}-{direction}"] = letters
                continue
            second = None
            for d in ([d2] if d2 else ["down" if direction == "across" else "across", direction]):
                cand = lights.get((n2, d))
                if cand and first and first["length"] + cand["length"] == len(letters):
                    second = cand
                    break
            if first and second:
                got[f"{n1}-{direction}"] = letters[:first["length"]]
                got[groups.entry_id(second)] = letters[first["length"]:]
    return got


def prune(puzzle, key):
    """(taken, noise): the key's words that may be filed, and those a crossing
    refuses. A word that agrees with the held answer is taken; one that differs
    is taken only when it crosses cleanly the held answers and the other new
    words, the one with most clashes dropped until none clash."""
    import hand_answers as ha
    lights = {groups.entry_id(e): e for e in puzzle["entries"]}
    held = {k: (lights[k].get("solution") or "").upper() for k in lights}
    same = {k: v for k, v in key.items() if v == held.get(k)}
    new = {k: v for k, v in key.items() if k in lights and v != held.get(k)}
    noise = []
    # OCR garbles a letter and a word one letter out is no correction: a single word
    # that is in the lexicon only on one side takes that side; with neither or both known
    # the crossings must hold every differing cell (below), else the word is left.
    while new:
        cells = {}
        for k, e in lights.items():
            word = new.get(k) or (held[k] if len(held[k]) == e["length"] else "")
            for rc, ch in zip(ha.cells(e), word):
                cells.setdefault(rc, []).append((k, ch))
        bad = {}
        for who in cells.values():
            if len({ch for _, ch in who}) > 1:
                for k, _ in who:
                    if k in new:
                        bad[k] = bad.get(k, 0) + 1
        if not bad:
            break
        worst = max(bad, key=bad.get)
        noise.append(worst)
        del new[worst]
    # A differing word the lexicon does not vouch for is taken only where each cell that
    # differs is crossed by another light (which then agrees with it).
    crossed = {}
    for e in lights.values():
        for rc in ha.cells(e):
            crossed[rc] = crossed.get(rc, 0) + 1
    unsure = []
    for k in list(new):
        e = lights[k]
        diff = [rc for rc, a, b in zip(ha.cells(e), new[k], held[k]) if a != b]
        if all(crossed[rc] > 1 for rc in diff) or (known(new[k]) and not known(held[k])):
            continue
        (noise if known(held[k]) and not known(new[k]) else unsure).append(k)
        del new[k]
    return {**same, **new}, noise, set(new), unsure


def grade(numbers, apply=False):
    """Print, and with `apply` file through hand_answers, every filed pre-1970
    puzzle's key: agreeing answers confirmed as printed, wrong ones corrected."""
    import copy
    import glob
    from carry_reprint_answers import write_carried
    from puzzle_io import read_puzzle_file
    from file_archive_org_puzzles import sync_printed
    totals = {"puzzles": 0, "confirmed": 0, "corrected": 0, "noise": 0, "nokey": []}
    root = Path(__file__).resolve().parent.parent / "puzzles" / "nation"
    for path in sorted(glob.glob(str(root / "*" / "nation-*.json"))):
        puzzle = read_puzzle_file(Path(path))
        if puzzle["date"] >= "1970" or (numbers and puzzle["number"] not in numbers):
            continue
        if "model" not in (puzzle.get("solutions") or {}) :
            continue
        held = {groups.entry_id(e): (e.get("solution") or "").upper() for e in puzzle["entries"]}
        # The OCR misreads a heading's number (415 for 475): the key is the one whose words
        # agree most with the held answers (a wrong key agrees with none), a printed number
        # that is the puzzle's breaking a tie.
        best = None
        if len((puzzle["solutions"].get("printed") or {})) * 2 >= len(puzzle["entries"]) and not numbers:
            continue  # graded already
        for loose in (False, True):
            for number, sections, ident in printed_keys(puzzle["date"], loose):
                key = key_answers(puzzle, sections)
                agree = sum(held.get(k) == v for k, v in key.items())
                score = (agree, number == puzzle["number"])
                if best is None or score > best[0]:
                    best = (score, key, ident)
        if puzzle["number"] in MANUAL_KEYS:
            across, down, where = MANUAL_KEYS[puzzle["number"]]
            key = key_answers(puzzle, (across, down))
            agree = sum(held.get(k) == v for k, v in key.items())
            if best is None or agree >= best[0][0]:
                best = ((agree, True), key, where)
        if best is None or best[0][0] * 4 < len(puzzle["entries"]):
            totals["nokey"].append(puzzle["number"])
            print(f"nation-{puzzle['number']}: no key found"
                  + (f" (best agrees on {best[0][0]} of {len(puzzle['entries'])} in {best[2]})" if best else ""), flush=True)
            continue
        key, ident = best[1], best[2]
        taken, noise, changed, unsure = prune(puzzle, key)
        new = copy.deepcopy(puzzle)
        for e in new["entries"]:
            lid = groups.entry_id(e)
            if lid in taken:
                e["solution"] = taken[lid]
        for field in ("looked", "reopened", "partial"):
            held = new["solutions"].get(field)
            if isinstance(held, dict):
                for lid in taken:
                    held.pop(lid, None)
                if not held:
                    del new["solutions"][field]
            elif isinstance(held, list):
                new["solutions"][field] = [i for i in held if i not in taken] or None
                if new["solutions"][field] is None:
                    del new["solutions"][field]
        sync_printed(new, taken)
        if not write_carried(puzzle["id"], f"the printed key in {ident}", new, Path(path), dry_run=not apply):
            print(f"nation-{puzzle['number']}: write left (see above)", flush=True)
            continue
        totals["puzzles"] += 1
        totals["confirmed"] += len(taken) - len(changed)
        totals["corrected"] += len(changed)
        totals["noise"] += len(noise)
        print(f"nation-{puzzle['number']}: {ident}: {len(taken) - len(changed)} confirmed, "
              f"corrected {sorted(changed)}, noise {noise}, unsure {unsure}, key reads {len(key)}/{len(puzzle['entries'])}", flush=True)
    print(totals)


def main(argv):
    if not argv or argv[0] not in ("report", "file", "braze", "grade"):
        raise SystemExit(__doc__)
    if argv[0] == "braze":
        return braze_download()
    if argv[0] == "grade":
        rest = [a for a in argv[1:] if a != "--apply"]
        return grade({int(a) for a in rest}, apply="--apply" in argv)
    keys, known, braze = solutions(), fn.original_dates(), braze_keys()
    numbers = [int(a) for a in argv[1:]] or sorted(set(keys[0]) | set(braze))
    for n in numbers:
        try:
            puzzle, report = keyed_puzzle(n, keys, known, braze)
        except (Exception, SystemExit) as e:  # one bad page never stops the rest
            puzzle, report = None, f"{type(e).__name__}: {e}"
        if puzzle is None:
            print(f"nation-{n}: {report}", flush=True)
            continue
        if argv[0] == "file" and report["gained"]:
            try:
                fn.write_puzzle_file(fn.puzzle_path(fn.SERIES, n), puzzle, generator=fn.TOOL)
            except Exception as e:  # one refused write never stops the rest
                print(f"nation-{n}: write refused: {type(e).__name__}: {str(e)[:300]}", flush=True)
                continue
        print(f"nation-{n}: {report['keyed']} keyed, {len(report['derived'])} derived, "
              f"{len(report['open'])} open, dropped {report['dropped']}"
              + (" (already filed)" if report["filed"] else ""), flush=True)


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    main(sys.argv[1:])
