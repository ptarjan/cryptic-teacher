"""Lights for the FT clue lists printed without numbers (ft_pdf_puzzles.assemble).

Three forms, told apart by what the page prints:
- a jigsaw ("Solve the clues and fit the answers into the grid"), Gozo's Christmas double alphabetical
  among them: one flat list, each clue closed by its count;
- a part jigsaw (No 15,513): numbered lists beside a flat list of the rest;
- a carte blanche (No 14,195): ACROSS and DOWN in grid order, with no numbers and no counts.

The write-up prints each clue beside its answer, so it says where a clue starts and what fills it;
the clue's words are the PDF's. A flat list's clue goes on the light its answer fills: the printed
solution's letters say which, else the one way the answers fill the printed grid
(jigsaw_fit.fit_grid). A list that does not fill every light, each once, is refused."""

import difflib
import re

import clue_text
import jigsaw_fit
import parse_timesforthetimes as tftt
import reconstruct_grid as rg

#: The write-ups whose title names no number ("Financial Times Christmas Crossword Set by Gozo"),
#: by post id. A wrong one could not file: its clues would not be the PDF's.
UNNUMBERED_POSTS = {14194: 52985, 14502: 68812, 15118: 94153}
#: The write-up's own slips in an answer: {number: {as printed there: the answer}}.
POST_SLIPS = {
    14194: {"AOTEROA": "AOTEAROA"},      # printed (8), and "A anagram of AREA TOO" is eight letters
    15523: {"UNITISE": "UNITIZE"},       # the printed solution
    15118: {"ZEMLINKSY": "ZEMLINSKY"},   # the composer; "About nothing to me unknown. Heavens!" is Z(EMLIN)SKY
}
#: The numbered lights an unnumbered clue answers too: {number: {light: the clue left out}}. No 15,513
#: clues METEOR twice, at 22 down and in its flat list, and one light holds one clue.
CLUED_TWICE = {15513: {(22, "down"): "Space traveller encountered Roe climbing (6)"}}
#: How alike the PDF's clue and the write-up's must be: they differ in dashes, quotes and typos.
ALIKE = 0.9
SKIPPED = re.compile(r"(?i)jotter\s*pad$|crossword$")
FOOTER = re.compile(r"(?i)name\W*\.{3}|solution \d")
#: The mark a page ends a counted clue with ("(4)."), and a count short of its bracket ("(5").
STRAY_END, OPEN_COUNT = re.compile(r"(\))[.\s]+$"), re.compile(r"\(\d{1,2}$")


def bare(text):
    """The letters of a clue, its count left out, in words too ("[four words]")."""
    return re.sub(r"[^a-z]", "", re.sub(r"(?:\([^()]*\)?|\[[^\]]*\])\W*$", "", text.lower()))


def alike(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if a and b else 0.0


def flat_clues(text, fpp, stop=None):
    """[[line, ...]] of each counted clue of the flat list, in print order: from the page's heading to its
    entry form, or to the numbered lists (`stop`). What stands above the first clue is on it still."""
    lines = [" ".join(ln.split()) for ln in text.splitlines()]
    lines = [ln for ln in lines if ln]
    if stop:
        # The part jigsaw's text layer holds the list just above ACROSS, under the entry form.
        end = next((i for i, ln in enumerate(lines) if clue_text.exact_heading(ln) == "ACROSS"), None)
        if end is None:
            return []
        start = max((i + 1 for i in range(end) if re.search(r"\.{8}", lines[i])), default=0)
        lines = lines[start:end]
    else:
        start = next((i + 1 for i, ln in enumerate(lines) if fpp.HEADER.search(ln) or fpp.UNNUMBERED.match(ln)), None)
        if start is None:
            return []
        lines = lines[start:]
    out, cur = [], []
    for i, ln in enumerate(lines):
        if FOOTER.match(ln):
            break
        if SKIPPED.search(ln):
            cur = []
            continue
        if out and not cur and not re.search(r"[a-z]", ln):
            break       # the solution printed under the list: its letters are read elsewhere
        cur.append(ln)
        wraps = i + 1 < len(lines) and re.match(r"[\d,\-–)]", lines[i + 1])
        if fpp.ENUM.search(joined(cur, fpp)) and not (wraps and OPEN_COUNT.search(ln)):
            out.append(cur)
            cur = []
    return out


def joined(lines, fpp):
    text = lines[0]
    for ln in lines[1:]:
        text = fpp.join_lines(text, ln)
    text = STRAY_END.sub(r"\1", text)
    return f"{text})" if OPEN_COUNT.search(text) else text


def best_line(text, post, taken):
    """(index, likeness) of the write-up line that prints the clue `text`."""
    b = bare(text)
    near = [(alike(b, p), -i) for i, p in enumerate(post) if i not in taken and abs(len(p) - len(b)) <= 8 + len(b) // 5]
    ratio, i = max(near, default=(0.0, 0))
    return -i, ratio


def answered(clue, i, post, slips, fpp):
    """The answer the write-up gives under its line i, by the clue's own count, or None."""
    count = fpp.ENUM.search(clue).group(1)
    for ln in post[i + 1:i + 3]:
        for slip, right in slips.items():
            ln = re.sub(rf"^{slip}\b", right, ln)
        if a := tftt.answer_by_enum(ln, count):
            return re.sub(r"[^A-Z]", "", a.upper())
    return None


def lettered(clues):
    """`clues` with a double alphabetical's letters as labels, "(A) A Golden Gun": the k-th pair is headed
    by the k-th letter, printed on both its clues or on the first alone. The grid places the two apart,
    so both carry it."""
    if len(clues) != 52 or not all(re.match(rf"{chr(65 + i // 2)}\s", c) for i, c in enumerate(clues) if i % 2 == 0):
        return clues
    both = sum(bool(re.match(rf"{chr(65 + i // 2)}\s", c)) for i, c in enumerate(clues) if i % 2) > 20
    bare_ = [re.sub(rf"^{chr(65 + i // 2)}\s+", "", c) if both or i % 2 == 0 else c for i, c in enumerate(clues)]
    return [f"({chr(65 + i // 2)}) {c}" for i, c in enumerate(bare_)]


def flat_answers(number, pdf, post, fpp, stop=None):
    """([(clue text, answer)], the printed lines of those clues, None) of the flat list, or
    (None, None, why)."""
    lines = [ln for ln in (tftt.lines(post) if post else []) if ln.strip()]
    bares, taken, out, printed = [bare(ln) for ln in lines], set(), [], []
    chunks = flat_clues(pdf["text"], fpp, stop)
    for k, chunk in enumerate(chunks):
        # Above the first clue stand the page's own words: it starts at the line that makes it the write-up's.
        starts = range(len(chunk)) if k == 0 else (0,)
        clue, i, ratio, at = max(((c := joined(chunk[s:], fpp), *best_line(c, bares, taken), s) for s in starts),
                                 key=lambda t: t[2])
        if ratio < ALIKE:
            return None, None, f"no write-up line prints the clue {clue[:60]!r}"
        taken.add(i)
        printed += chunk[at:]
        answer = answered(clue, i, lines, POST_SLIPS.get(number, {}), fpp)
        if not answer:
            return None, None, f"the write-up gives no answer of its count to {clue[:60]!r}"
        out.append((clue, answer))
    return list(zip(lettered([c for c, _ in out]), [a for _, a in out])), printed, None


def in_order(pdf, post, grid, fpp):
    """(clues, None) of a carte blanche: each section's clues, cut where the write-up's clue lines end, on
    the grid's lights of that direction in number order; or (None, why)."""
    bares = [b for ln in tftt.lines(post) if len(b := bare(ln)) > 5] if post else []
    sections, way = {"across": [], "down": []}, None
    for ln in (" ".join(ln.split()) for ln in pdf["text"].splitlines()):
        if heading := clue_text.exact_heading(ln):
            way = heading.lower()
        elif FOOTER.match(ln):
            way = None
        elif way and ln:
            sections[way].append(ln)
    out = []
    for direction, lines in sections.items():
        lights = sorted(l for l in rg.light_cells(grid) if l[1] == direction)
        got = []
        while lines:
            ratio, n = max((max((alike(bare(joined(lines[:n], fpp)), b) for b in bares), default=0.0), n)
                           for n in range(1, min(5, len(lines)) + 1))
            if ratio < ALIKE:
                return None, f"no write-up line prints the clue {lines[0][:60]!r}"
            got.append(joined(lines[:n], fpp))
            lines = lines[n:]
        if len(got) != len(lights):
            return None, f"{len(got)} {direction} clues for {len(lights)} lights"
        out += [{"lights": [l], "clue": c, "enumeration": None, "missing_enum": True} for l, c in zip(lights, got)]
    return out, None


def on_lights(answers, open_, grid, letters):
    """({index: light}, None) of `answers` on the lights `open_`: by the printed solution's `letters`,
    else the one way they fill the whole grid; or (None, why)."""
    cells = rg.light_cells(grid)
    if letters:
        at = {}
        for light in open_:
            at.setdefault("".join(letters[y][x] for y, x in cells[light]), []).append(light)
        lights = {i: at[a][0] for i, a in enumerate(answers) if len(at.get(a, ())) == 1}
        if len(set(lights.values())) == len(answers) == len(open_):
            return lights, None
        return None, "the answers are not the printed solution's lights"
    if set(open_) != set(cells):
        return None, "no printed solution says which lights the unnumbered clues take"
    placed, why = jigsaw_fit.fit_grid(answers, grid)
    if why:
        return None, why
    number_of = {(cs[0][1], cs[0][0], d): (n, d) for (n, d), cs in cells.items()}
    lights = {i: number_of[(x, y, d)] for i, part, _, x, y, d in placed if part == 0}
    if len(lights) != len(answers) or len(placed) != len(answers):
        return None, "an answer takes no light of its own"
    return lights, None


def numbered(number, pdf, post, letters, fpp):
    """(`pdf` with every clue on its light, None) or (None, why). `post` is the write-up's html, `letters`
    the printed solution's rows with "#" for a block (either may be None). A jigsaw's answers go in
    "answers" ({light: letters}) and mark it "jigsaw"."""
    # A grid the page leaves out or reads another way is the printed solution's.
    grid = pdf["grid"] if pdf["grid"] or not letters else ["".join("#" if c == "#" else "." for c in r) for r in letters]
    if not grid:
        return None, "the clues have no numbers and no grid is printed, here or with the solution"
    if letters and pdf["grid"] and any((c == "#") != (g == "#") for r, h in zip(letters, grid) for c, g in zip(r, h)):
        letters = None      # a print whose letters are not all read (No 15,739's) says nothing here
    headed = any(clue_text.exact_heading(ln.strip()) == "ACROSS" for ln in pdf["text"].splitlines())
    if headed and not pdf["clues"]:
        clues, why = in_order(pdf, post, grid, fpp)
        return (dict(pdf, clues=clues, grid=grid), None) if clues else (None, why)
    flat, printed, why = flat_answers(number, pdf, post, fpp, stop=headed)
    if not flat:
        return None, why or "no flat list of clues was read"
    cells = rg.light_cells(grid)
    # A clue the page prints in both lists (No 15,513's 14 down) is one clue, on its number.
    said = {bare(c["clue"]) for c in pdf["clues"]} | {bare(c) for c in CLUED_TWICE.get(number, {}).values()}
    flat = [(c, a) for c, a in flat if bare(c) not in said]
    listed = {l for c in pdf["clues"] for l in c["lights"]}
    if listed - set(cells) or (listed and not letters):
        return None, "the numbered clues are not the grid's lights, or no printed solution fills them"
    lights, why = on_lights([a for _, a in flat], sorted(set(cells) - listed), grid, letters)
    if why:
        return None, why
    # A clue's count is what parse_clues makes of it under any number.
    clues = pdf["clues"] + [{"lights": [lights[i]], "clue": c, "enumeration":
                             fpp.parse_clues(f"ACROSS\n1 {c}")["clues"][0]["enumeration"]} for i, (c, _) in enumerate(flat)]
    clues.sort(key=lambda c: (c["lights"][0][1] != "across", c["lights"][0][0]))
    answers = {lights[i]: a for i, (_, a) in enumerate(flat)}
    for c in pdf["clues"]:
        if c["enumeration"]:
            answers[c["lights"][0]] = "".join(letters[y][x] for l in c["lights"] for y, x in cells[l])
    # The note is what is left of the page once these lines are known to be clues.
    note = fpp.page_note(pdf.get("frags") or [], [*pdf["clue_lines"], *printed])
    return dict(pdf, clues=clues, grid=grid, answers=answers, preamble=note, jigsaw=True), None
