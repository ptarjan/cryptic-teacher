"""Files a typed page whose lights are named by letters printed in their first squares (tools/lettered.py has the rule), for
tools/file_typed_pages.py; and reads the label files whose labels name a light by its letter, or no light. tools/typed_forms.py says how
a reader types such a page; two readers must type its grid, its letters and its clues alike."""
import re

import enumeration
import file_held_copies as held_copies
import groups
import lettered
import magic_square
import puzzle_integrity
import quoted_lights
import source_rows
import typed_forms
from grid_lights import alone, light_cells

#: A label file's clue under the letter printed in its light's first square: "a-across", or "A" on a page whose capitals are
#: across lights and small letters down ones (tools/lettered.py), or "3½-across".
LETTER_LABELLED = re.compile(r"^(([A-Za-z])\2?|\d{1,2}½(?=-))(?:-(across|down))?\t[ \t]*(.*\S)\s*$")


#: Its clue under a number.
LABELLED = re.compile(r"^(\d{1,2})-(across|down)\t[ \t]*(.*\S)\s*$")


def letter_lines(text):
    """The "A [a] clue" lines of a label file whose every label is a letter, a number of its light or both by turns, or None for
    any other file. A letter with no way needs capitals and small letters to tell it."""
    lines = [line for line in text.splitlines() if line.strip()]
    found = [LETTER_LABELLED.match(line) or LABELLED.match(line) for line in lines]
    lone = [m[1] for m in found if m and m.re is LETTER_LABELLED and not m[3]]
    if not lines or not all(found) or all(m.re is LABELLED for m in found) \
            or lone and not (any(map(str.isupper, lone)) and any(map(str.islower, lone))):
        return None
    said = [f"{m[2][0].upper()} {m[1]}" if m.re is LABELLED
            else f"{(m[3] or ('across' if m[1].isupper() else 'down'))[0].upper()} [{m[1]}]" for m in found]
    return None if len(set(said)) < len(said) else "\n".join(f"{a} {m[m.lastindex]}" for a, m in zip(said, found)) + "\n"


#: A label file's clue whose label names no light: "A", "a-across" (a letter under an Across title), "jq", "7" or, for a
#: clue the page prints no label by, "unnumbered-7".
NO_LIGHT = re.compile(r"^(?:unnumbered-(?P<nth>\d{1,2})|(?P<label>[A-Za-z]{1,2}|\d{1,2}(?::\d{2})?)(?:-(?P<way>across|down))?)"
                      r"\t[ \t]*(?P<clue>.*\S)\s*$")


def heads_of(path):
    """({"grid", "labels"}, {n: the title printed over the n-th clue}) of a reader's <id>.heads, or (None, why): what the page
    prints round clues whose labels name no light."""
    said, titles = {}, {}
    for line in filter(str.strip, path.read_text(encoding="utf-8").splitlines()):
        if m := re.fullmatch(r"(grid|labels): (\w+)\s*", line):
            if m[1] in said:
                return None, f"two lines say {m[1]}"
            said[m[1]] = m[2]
        elif (m := re.fullmatch(r"(\d{1,2})\t(\S.*?)\s*", line)) and int(m[1]) > max(titles, default=0):
            titles[int(m[1])] = m[2]
        else:
            return None, f"no title line: {line[:60]!r}"
    if said.get("grid") != "unnumbered":
        return None, "its grid is not said to print no numbers, so its labels may name lights"
    if said.get("labels") not in ("printed", "none", "some"):
        return None, "it does not say whether the clues' labels are printed"
    return (said, titles), None


def lettered_lines(text, heads):
    """(the .loose lines of a label file whose labels name no light, None), or (None, why), with `heads` its reader's
    heads_of: the clues in the page's order under its own titles and labels, each held by no light. The labels are only copied:
    one that names a light, is typed twice, is not the kind the page is said to print or stands under no title of its own
    direction refuses the file."""
    said, titles = heads
    out, seen, title = [], set(), ""
    lines = [line for line in text.splitlines() if line.strip()]
    for n, line in enumerate(lines, 1):
        m = NO_LIGHT.match(line)
        if not m or m["way"] and m["label"].isdigit():
            return None, f"a label that is neither a letter nor a bare number on a page with no numbers: {line[:60]!r}"
        if said["labels"] != "some" and (m["nth"] is None) != (said["labels"] == "printed"):
            return None, f"labels are said to be {said['labels']}: {line[:60]!r}"
        if m["nth"] and int(m["nth"]) != n:
            return None, f"clue {n} is typed as unnumbered-{m['nth']}"
        if (typed := line.split("\t")[0]) in seen:
            return None, f"two clues under {typed}"
        seen.add(typed)
        if n in titles:
            title = titles[n]
            out.append(f"# {title}")
        if m["way"] and set(re.findall(r"across|down", title.lower())) != {m["way"]}:
            return None, f"{typed} stands under no {m['way']} title"
        if m["clue"][0] in "[<":
            return None, f"a clue that opens with a bracket: {line[:60]!r}"
        out.append(f"- [{m['label']}] {m['clue']}" if m["label"] else f"- {m['clue']}")
    if said["labels"] == "some" and len({one.startswith("unnumbered-") for one in seen}) < 2:
        return None, "labels are said to be some, and every clue has one or none has"
    if not lines or max(titles, default=0) > len(lines):
        return None, "a title over no clue" if lines else "no clue line"
    return "\n".join(out) + "\n", None


def is_lettered(folders, stem, forms, settled=None):
    """Whether the readers' `folders` name the lights of page `stem` by the letters printed in its squares: by the `forms` typed of
    its clues (typed_forms), or on a page of loose lines alone, or of no clue at all, by the letters of each .numbers, or of the
    `settled` line ({square: number or letters}), which stands in place of them all: a slip in one reader's does not count against
    it (Listener 928). A grid in parts is not one."""
    def letters(folder):
        numbers = settled or typed_forms.numbers_of(folder / f"{stem}.numbers") or {}
        return not (folder / f"{stem}.txt").read_text(encoding="utf-8").strip() \
            and any(isinstance(n, str) for n in numbers.values())
    folders = list(folders)
    return not any((folder / f"{stem}.parts").exists() for folder in folders) \
        and ("lettered" in (forms or {}) or bool(folders) and all(map(letters, folders)))


def plain_looks(looks, readers, stem, into):
    """({name: folder} of a lettered page's closer `looks`, None), each clue "A [a] ..." under our number for its light by the grid and
    letters of the first of the `readers`; such a look is a copy under `into`. Or (looks, why)."""
    folder = readers[min(readers)]
    grid = folder / f"{stem}.grid"
    lit = typed_forms.lettered_lights(grid.exists() and grid.read_text(encoding="utf-8").split(), typed_forms.numbers_of(folder / f"{stem}.numbers"), lone=True)
    out = dict(looks)
    for name, look in looks.items():
        if not (look / f"{stem}.txt").exists():
            continue
        lines, _, why = typed_forms.read_clues((look / f"{stem}.txt").read_text(encoding="utf-8"), lit=lit)
        if lines is None:
            return looks, f"held: look {name}: {why}"
        out[name] = into / str(name)
        out[name].mkdir(parents=True, exist_ok=True)
        for path in look.glob(f"{stem}.*"):
            (out[name] / path.name).write_bytes(path.read_bytes())
        (out[name] / f"{stem}.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out, None


def lengths(rows, numbers):
    """{light id by our number: its length} of a typed grid and the .numbers file beside it."""
    return {f"{n}-{way}": size for (_, way), (n, size) in typed_forms.lettered_lights(rows, typed_forms.numbers_of(numbers)).items()}


#: A clue that is one bracketed number.
ONE_FIGURE = re.compile(r"^([AD]) (\d{1,2}) (\((\d{1,3})\))$")


def bare_figures(path):
    """{light: ("(13)", None)} of a reader's clue file (its letters taken off: typed_forms.taken) whose every clue is one bracketed
    number, where those are not the lights' lengths: the clues, and no counts (Listener 1916). {} for any other file."""
    lines = [line.strip() for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    found = [ONE_FIGURE.match(line) for line in lines]
    grid = path.with_suffix(".grid")
    if not lines or not all(found) or not grid.exists():
        return {}
    size = lengths(grid.read_text(encoding="utf-8").split(), path.with_suffix(".numbers"))
    said = {f"{int(m[2])}-{typed_forms.WAYS[m[1]]}": m for m in found}
    return {k: (m[3], None) for k, m in said.items()} if size and any(size.get(k) != int(m[4]) for k, m in said.items()) else {}


def keep_letters(clues, alike):
    """Mark as the print's own the letters that stand alone in the `clues` ({light: clue}) two readers typed `alike`: each names a
    light or a number."""
    import ocr_clues
    for light in clues.keys() & set(alike):
        if odd := dict.fromkeys(raw for raw, _ in ocr_clues.suspect(clues[light]["text"])):
            clues[light]["asPrinted"] = list(dict.fromkeys([*clues[light].get("asPrinted", ()), *odd]))


def form(fgl, laid, loose, grids, numbers, preamble, bare=(), seen=None, boxed=frozenset(), repeated=()):
    """file_typed_pages.printed_form's answer for such a page: `grids` and `numbers` are each reader's, `bare`, `seen` and
    `repeated` lettered_puzzle's."""
    if len(numbers) < 2 or len(grids) < 2 or any(v != numbers[0] for v in numbers) or any(g != grids[0] for g in grids):
        return None, {}, "held: lights named by letters want two readers who type the grid and the numbers alike"
    if not lettered.by_letter(lettered.print_labels(grids[0], numbers[0])):    # its numbers, some with a half, link clues as any do
        import file_typed_pages as typed
        clues = laid["clues"]
        size = {f"{n}-{way}": k for (_, way), (n, k) in typed_forms.lettered_lights(grids[0], numbers[0]).items()} | {
            f"{numbers[0][cells[0]]}-{way}": len(cells) for (_, way), cells in light_cells(grids[0]).items()
            if isinstance(numbers[0].get(cells[0]), int)}
        tails = typed.pointed_tails(clues, {k: (c.get("text"), c.get("enumeration")) for k, c in clues.items()}, size, {})
        laid = {**laid, "clues": {k: {**c, "group": [k, tails[k]]} if k in tails else c for k, c in clues.items()}}
    if loose and not laid["clues"] and lettered.SAYS_LENGTH.search(preamble or ""):
        puzzle, why = measured_puzzle(fgl, laid, grids[0], numbers[0], loose, preamble)
        return puzzle, {}, f"held: letters in squares: {why}" if why else None
    if loose and not laid["clues"] and quoted_lights.SAYS.search(preamble or ""):
        labels = [[" ".join(reversed(text.split(" "))) for text in row] for row in lettered.print_labels(grids[0], numbers[0])]    # typed "1 A"
        puzzle, why = quoted_lights.puzzle_of(fgl.build(laid, grids[0]), light_cells(grids[0]), labels, lettered.numbers(labels), loose, preamble)
        return puzzle, {}, f"held: {why}" if why else None
    puzzle, why = lettered_puzzle(fgl, laid, grids[0], numbers[0], loose, preamble, bare, seen, boxed, repeated)
    return puzzle, {k: k for k in laid["clues"]}, f"held: letters in squares: {why}" if why else None


def measured_puzzle(fgl, laid, rows, numbers, loose, preamble):
    """(the unsolved puzzle, None) of a page that names each light by the letter in its first square and its length (Listener
    4114, lettered.measured), its clues sums of those names; or (None, why). A light is filed for each name the clue lines use.
    Every letter names one, each fits the grid, and the squares in none are the shaded ones its solver fills by the preamble."""
    at, labels = {}, lettered.print_labels(rows, numbers)
    if any(ch not in ".#" for row in rows for ch in row):
        return None, "bars, on a page whose clues say where its lights end"
    for (y, x) in numbers:
        for name in lettered.names(labels[y][x]):
            if name in at:
                return None, f"{name!r} is printed in two squares"
            at[name] = (x, y)
    used = sorted({m for line in loose for m in re.findall(r"(?<![A-Za-z0-9])[A-Za-z]\d{1,2}(?!\d)", line["clue"]["text"])})
    if stray := [name for name in used if name[0] not in at]:
        return None, f"a clue uses {stray[0]}, and no square prints {stray[0][0]!r}"
    if idle := sorted(set(at) - {name[0] for name in used}):
        return None, f"no clue uses the letter {idle[0]!r}"
    entries, covered = [], set()
    for k, name in enumerate(sorted(used, key=lambda n: (at[n[0]][::-1], n)), 1):
        (x, y), long, across = at[name[0]], int(name[1:]), name[0].isupper()
        cells = [(x + i, y) if across else (x, y + i) for i in range(long)]
        if any(not (0 <= v < len(rows) and 0 <= u < len(rows[0])) or rows[v][u] == "#" for u, v in cells):
            return None, f"{name} runs off the grid"
        covered.update(cells)
        entries.append({"number": k, "direction": "across" if across else "down", "position": {"x": x, "y": y}, "length": long,
                        "label": name, "clue": {"missing": True}, "solution": None})
    left = [(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch != "#" and (x, y) not in covered]
    if left and not re.search(r"\bshaded\s+(?:cells|squares)\b", preamble):
        return None, f"no clue's light holds the square at row {left[0][1] + 1}, column {left[0][0] + 1}"
    return {**fgl.build(laid, rows), "lightPaths": "line", "squareLabels": labels, "looseClues": True, "entries": entries,
            "offGrid": [dict(line) for line in loose], "preamble": preamble,
            **({"unclued": [{"cells": [{"x": x, "y": y} for x, y in part]} for part in touching(left)]} if left else {})}, None


def touching(cells):
    """`cells` in groups of squares that share a side, each group and the groups in reading order."""
    left, out = set(cells), []
    while left:
        part, edge = set(), [min(left, key=lambda c: c[::-1])]
        while edge:
            x, y = edge.pop()
            if (x, y) in left:
                left.remove((x, y))
                part.add((x, y))
                edge += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        out.append(sorted(part, key=lambda c: c[::-1]))
    return out


def cited_names(texts, preamble):
    """The letters `texts`, sums, name lights by ("K\u00b2 + (2n)\u00b2", "BS - G"), those that stand alone in the `preamble`, and any
    number with a half, or letter with a figure or a line under it ("g\u2081"), in either."""
    halves = set(lettered.HALF.findall(" ".join([*texts, preamble or ""])))
    marked = set(re.findall(r"[A-Za-z][\u2080-\u2089\u0332]", " ".join([*texts, preamble or ""])))
    said = {ch for text in texts for run in re.findall(r"[A-Za-z]+", text) if len(run) < 4 for ch in (*run, run)}
    return halves | marked | said | set(re.findall(r"(?<![\w'])([A-Za-z]{1,2})(?![\w'])", preamble or ""))


def between(clued, way, start):
    """(the name before, the name after) the light that runs `way` from the square `start`, in the printed list of its way. `clued`:
    {(name, way): first square} of the lights with a clue, a printed number an int."""
    listed = sorted((at, name) for (name, its), at in clued.items() if its == way)
    return next((name for at, name in reversed(listed) if at < start), None), next((name for at, name in listed if at > start), None)


def joined_letters(preamble, printed):
    """The letters of `printed` that a preamble writes joined, a pair naming two lights ("FE", "BD"): both must be letters
    in squares, and the pair itself the name of none."""
    pairs = re.findall(r"(?<![\w'])[A-Z]{2}(?![\w'])", preamble or "")
    return {ch for pair in pairs if pair not in printed and set(pair) <= printed for ch in pair}


def lettered_puzzle(fgl, laid, rows, numbers, loose, preamble, bare=(), seen=None, boxed=frozenset(), repeated=()):
    """(the unsolved puzzle, None) of a page that prints letters in squares in place of numbers, or of some of them
    (tools/lettered.py), each clue of `laid` under our number for its light; or (None, why). A run of two squares with no
    letter is no light, but where the preamble counts such lights (lettered.told_pairs) and there are that many, and a longer one is a light only where the settled line names it, `bare` ((row, col, way)): it is `unnumbered`.
    A light with a letter and no clue is one the page prints none for only where a clue or the preamble uses its letter, or a row
    of what was `seen` on the whole page ({light: (the name before it in its list, the one after)}, seen_rows) says so. A square its bars shut on
    both sides is a light of one square where a clue is under its letter, or its letter is used and names no other; any other open square in no
    light must be one of the `boxed`, seen shut in on the page (file_gale_listener.boxed_seen).
    With no clue and no line the page prints none at all. Clue lines (`loose`) with no light: sums of the letters, which leave every light with no clue
    of its own; or clues under letters no square prints, which the preamble keeps out of the diagram (Listener 1825).
    `repeated`: the letters seen printed in two squares (lettered.repeat_faults)."""
    import file_typed_pages as typed
    import reconstruct_grid as rg
    names, clues, runs, unnamed = lettered.print_labels(rows, numbers), laid["clues"], [], {}
    at = lettered.numbers(names)
    nameless = [(way, cells) for (_, way), cells in rg.light_cells(rows).items() if not (
        cells[0] in numbers and (names[cells[0][0]][cells[0][1]].isdigit() or lettered.name_of(names, *cells[0], way)))]
    told = lettered.told_pairs(preamble)
    if told and told != (found := sum(len(cells) == 2 for _, cells in nameless)):
        return None, f"the preamble counts {told} unclued lights of two squares, and the typed grid has {found} with no letter"
    for way, cells in nameless:
        if (told and len(cells) == 2) or ((*cells[0], way) in bare and len(cells) > 2):
            unnamed[cells[0], way] = None
            continue
        if len(cells) > 2:
            return None, f"the {way} light at row {cells[0][0] + 1}, column {cells[0][1] + 1} has neither a number nor a letter"
        runs.append((way, cells))
    shut, given, label = rg.shut(rows, runs), {}, {}
    last = max(at.values(), default=0)
    unnamed = {start: n for n, start in enumerate(sorted(unnamed, key=lambda k: (k[1], k[0])), last + 1)}
    lights = {f"{n}-{way}": (f"{unnamed.get((cells[0], way)) or at[cells[0]]}-{way}", cells) for (n, way), cells in rg.light_cells(shut).items()}
    cited = cited_names([c.get("text") or "" for c in clues.values()] + [line["clue"]["text"] for line in loose or ()], preamble)
    cited |= joined_letters(preamble, {name for row in names for text in row for name in lettered.names(text)})
    called = {lettered.name_of(names, *cells[0], usual.split("-")[1]) for usual, (_, cells) in lights.items()}
    lone = {}
    for cell, way in ((cell, way) for cell in sorted(at) for way in ("across", "down") if alone(rows, *cell, way)):
        name = lettered.name_of(names, *cell, way)
        if f"{at[cell]}-{way}" in clues or name in cited - called:
            lone[f"{at[cell]}-{way}"] = [cell]
            called.add(name)
    if odd := [k for k in lone if k in clues and sum(enumeration.counts(clues[k].get("enumeration") or "")) not in (0, 1)]:
        return None, f"a count at a light of one square: {odd}"
    clues = {k: c for k, c in clues.items() if k not in lone}
    if odd := sorted(set(clues) - {ours for ours, _ in lights.values()}):
        return None, f"clues without a light: {odd}"
    if why := typed.numbered_fit(fgl, shut, {k: (c.get("text"), c.get("enumeration")) for k, c in clues.items()},
                           {ours: usual for usual, (ours, _) in lights.items()}, preamble,
                           {k: c["group"] for k, c in clues.items() if c.get("group")},
                           boxed=frozenset(boxed) | frozenset(map(tuple, fgl.unlit(shut))) & {cell for cells in lone.values() for cell in cells}):
        def printed(m):
            ours, cells = lights.get(m[0], (m[0], None))
            return f"{cells and lettered.name_of(names, *cells[0], m[1]) or ours.split('-')[0]}-{m[1]}"
        return None, "the typed grid does not fit its clues: " + re.sub(r"\b\d+-(across|down)\b", printed, why)
    if loose:
        every = {name for row in names for text in row for name in lettered.names(text)}
        out = puzzle_integrity.NOT_ENTERED.search(preamble or "")
        loose = [{**line, "notEntered": True} if out and not line.get("noAnswer") and line.get("label")
                 and line["label"] not in every else line for line in loose]
        numbered = lettered.counted(loose)
        if named := next((line["label"] for line in loose if line.get("label") in every and line["label"] not in numbered), None):
            return None, f"a clue line under the letter {named}, which a square prints: its clue is typed \"A [{named}] ...\" or \"D [{named}] ...\""
        if clues and not all(line.get("notEntered") for line in loose):
            return None, "clue lines with no light, and the preamble does not say their letters are not in the diagram"
    clued = {(lettered.name_of(names, *cells[0], way := usual.split("-")[1]) or int(ours.split("-")[0]), way): cells[0]
             for usual, (ours, cells) in lights.items() if ours in clues}
    if spare := sorted(set(seen or ()) & {f"{name}-{way}" for name, way in clued}):
        return None, f"a row of listener_unclued_eye.tsv says the page prints no clue for {spare}, and one is typed"
    for usual, (ours, cells) in lights.items():
        label[ours] = lettered.name_of(names, *cells[0], usual.split("-")[1])
        if ours in clues:
            given[usual] = clues[ours]
        elif clues and label[ours] and label[ours] not in cited and between(clued, usual.split("-")[1], cells[0]) != (
                seen or {}).get(f"{label[ours]}-{usual.split('-')[1]}"):
            return None, f"no clue is typed for the light {label[ours] or ours}, and nothing on the page uses its letter"
        else:
            given[usual] = {"text": "", "noCluePrinted": True}
    puzzle = fgl.build({**laid, "clues": given}, shut, rows, runs)
    for e in puzzle["entries"]:
        ours = lights[held_copies.light_of(e)][0]
        e["number"] = int(ours.split("-")[0])
        if label[ours]:
            e["label"] = label[ours]
        if ours in clues and (text := clues[ours].get("text")) and not clues[ours].get("enumeration") and not e["clue"].get("text"):
            e["clue"] = {"text": text}      # a clue that is one bracketed number, which build() takes for a count where it fills its light
        if ours not in clues and (loose or not clues and not lone):
            e["clue"] = {"lines": []}
        if label[ours] is None and not names[e["position"]["y"]][e["position"]["x"]].isdigit():
            e["unnumbered"] = True
    for ours, (cell,) in lone.items():
        n, way = ours.split("-")
        clue = laid["clues"].get(ours) or ({"lines": []} if loose else {"missing": True})
        puzzle["entries"].append({"number": int(n), "direction": way, "position": {"x": cell[1], "y": cell[0]}, "length": 1, "label": lettered.name_of(names, *cell, way),
                                  "clue": {k: v for k, v in clue.items() if k == "lines" or k in ("text", "enumeration", "asPrinted", "missing") and v}, "solution": None})
    puzzle["entries"].sort(key=lambda e: (e["direction"], lettered.place(e)))
    puzzle.update({**({"preamble": preamble} if preamble else {}), "squareLabels": names,
                   **({"looseClues": True, "offGrid": loose} if loose else {} if clues or lone else {"noClueList": True}),
                   **({"oneSquareLights": True} if lone else {}), **({"repeatedLetters": list(repeated)} if repeated else {})})
    if named := magic_square.told(preamble):
        puzzle[magic_square.KEY] = {"named": named}
    if why := next(iter(lettered.faults(puzzle, [*((k.split("-")[1], cells) for k, (_, cells) in lights.items()),
                                                 *((k.split("-")[1], cells) for k, cells in lone.items())])), None):
        return None, why
    walled = groups.crossing_nothing(puzzle, puzzle["entries"]) if unnamed or loose else ()
    for e in puzzle["entries"]:     # the filer marks one with a clue (wall_off); no loose line is a light's own
        if ("unnumbered" in e or loose and e.get("label") in cited) and held_copies.light_of(e) in walled:
            e["uncrossed"] = True
    return puzzle, None


def signs(text):
    """What two typings of a sum are compared by: its characters, spaces and the length of a dash apart."""
    return re.sub(r"\s", "", re.sub("[\u2212\u2010-\u2015]", "-", text or ""))


def signs_apart(typings, lights):
    """The clues, of `lights`, whose signs two readers do not type alike ({reader: {light: (text, count)}}): settled() compares words, and
    "a + b" has those of "a - b"."""
    return sorted(k for k in lights if len({signs(t[k][0]) for t in typings.values() if k in t}) > 1)


def signs_held(puzzle, typings, lights):
    """Why a page of sums is held for its signs (signs_apart), or None."""
    apart = source_rows.number_clues(puzzle) and signs_apart(typings, lights)
    return f"held: the readers do not type the signs of these sums alike: {apart}" if apart else None
