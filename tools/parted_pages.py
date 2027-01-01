"""File a typed page whose grid is several diagrams (`numberedParts`, tools/grid_parts.py): what tools/file_typed_pages.py
does with a page whose readers typed an <id>.parts.

Every reader types the page's files alike:
    <id>.grid     all the diagrams in one rectangle, as the page sets them, "#" for each square outside them (a black column
                  between two halves, the white paper between two diagrams, a row of paper for the headings over them). Two
                  diagrams that touch have the bar between them typed, but where a light runs through both
    <id>.numbers  "7 2 0": what is printed in row 2, column 0 (from 0). A letter as printed; a square that prints two has two
                  lines, "A 0 0" and "a 0 0". So does what stands on the white paper beside a diagram: "Fore 0 1", "G 3 7"
    <id>.parts    "part 0 1 9 9 Fore": the column and row (from 0) of a diagram's top left square, its columns and rows, and its
                  name, a line each in the page's order. After the name, "| names" where it prints letters, or numbers that do
                  not run 1, 2, 3 ... in reading order; "| nothing" where it prints none; "| nothing | open bars" where the
                  bars are the solver's to find.
                  "paper white": the squares in no diagram are paper, not black squares.
                  "clues shared": a clue line clues every light of its name, one answer each ("answers").
                  "spans 1 across", beside it: that line alone is one answer that runs through its like-named lights, the
                  parts in the page's order, its count theirs together (ftcryptic 9566, whose 1 across "spans both grids").
                  "clues halved": a clue line is for the two lights of its name, and half its one answer goes in each,
                  either half in either ("halved"). A name with one light has an ordinary clue.
                  "clues dealt": a clue line is for the like-named light of every diagram, its one answer's letters dealt
                  among them by a rule the solver finds, equal numbers to each, each light keeping the answer's order
                  ("dealt").
                  "clues split": it is a clue for each of them in turn, "a : b : c", one more for each diagram of open bars.
                  "clues each": the page prints a line for each of them.
                  "clues listed": the page prints a list for each diagram, whose heading names it, so each clue is its own
                  light's. All of them are typed in the .loose, each list under one heading that has the diagram's name
                  ("# GRID A: ACROSS", "# CLUES-LEFT"), a number as printed: "[3]"; "[12A]" where the list says the way;
                  "[3R]", "[12AR]" where the page's key says R is reversed. A list whose heading names no diagram comes after
                  them, its answers in no light ("# WORDS", "- [A] the clue"). One whose heading names a diagram of printed
                  numbers and a way, and whose lines have letters alone ("# ACROSS (A)", "- [B] is the birthplace (9)"), is
                  for all its lights that way, and the solver finds which (lay_unplaced).
                  "clues lettered": it prints one list for all its diagrams, all typed in the .loose, and a clue says its
                  diagram: "- [10(A)] the clue (5)", "- [11(A), 17(A), 24(B)] the clue (5,3,4)" for a linked one, "- [17(A)]
                  See 11(A)"; "- [9] the clue (9; 9)", a number alone, is a clue for each of them run together (lay_lettered).
                  "- [9(A)] (5)", a count and no words, as printed, is a light with no clue, which keeps the count.
                  "clues in turn": one list with no diagram named in it, all typed in the .loose, and the preamble says the order
                  ("clues to the left diagram precede those to the right diagram"): a number with a line for each diagram has
                  them in the order of the "part" lines, and one with a single line has them run together (in_turn).
                  "clues in order": it prints a list for each diagram and way, "# I: ACROSS", and no number: a clue for some of its
                  rows (columns), "- the clue", in the order they stand in, and it does not say which have none.
                  "clues loose": the lines are named by no light. "clues not entered": they name rows, columns and diagonals
                  whose squares take something else than their answers.
                  No "clues" line where the .loose heads a list for each diagram ("# CLUES I", "# Across", ... "# CLUES II") and a diagram
                  of "names" prints them in squares where no light starts: its "- [b] the clue (3)" is three squares from b
                  (squares_named), and the lines of a diagram that prints nothing are named by no light.
                  "unclued 18A left, F 2": lights the page prints no clue for, by their labels; "unclued 2": that many of
                  those that share a name have none, and the page does not say which (no line then has "answers").
                  "unclued unnumbered": the lights whose first square prints no number have no clue (with "clues listed").
                  "solid net": the diagrams are the six faces of a cube laid out flat, and "edges match": the preamble has the
                  squares either side of each edge of the folded cube hold the same ("edges and bars match": of each bar in a face too).
                  A net whose preamble has its words go "clockwise round the shaded squares" has a light round each such square
                  (ringed_page): the shaded square is open in the .grid, and "clues loose". "| some" after a name: a part that prints
                  a number in a few squares. "| letters": a part where the page has entered letters of the answers in some squares (<id>.numbers has them).
                  "solid layers": the diagrams are the layers of a cube in order, and lights run through them too
                  (layered_page). No "clues" line then; "shut 2 0" is a thick side between the square in row 2, column 0 of the
                  .grid (from 0) and the like square of the next layer, a line each; "unclued 9 Down, 2 Through" lights whose
                  number is printed and has no clue; "idle 14" how many runs of three squares or more the page gives neither a
                  number nor a clue. A square shut in on every side, thick sides too, is a row of listener_boxed_eye.tsv.
    <id>.txt      the clues at printed numbers, "A 7 the clue (5)", or none
                  Of a cube's layers, "A 7", "D 7" and, under "# THROUGH", "T 7 the clue (5)", each list in the page's order
    <id>.loose    the others, "- [A] the clue", "- [7] the clue (5)", under "# Across", "# Down", "# GROUP A: Down"
The layers of a solid (`openGrid` of way "block", a row of listener_open_eye.tsv, filed by --lists) are typed as parts too, as
listener-<n>.<reader>.parts beside that route's files, with no "clues" line.
So are the faces of a net whose clues list their squares by name (a row of listener_names_eye.tsv): "paper white", "solid net".
A clue whose name one light alone has is that light's own. Any other is a line of `offGrid`: which light it is for, or which
answer is whose, is the solver's to find."""
import re
from collections import Counter, defaultdict
from pathlib import Path

import cube
import enumeration
import grid_parts
import groups
import line_squares
import ring_lights
from barred_lights import length_of
from grid_lights import read_grid

PART = re.compile(r"part (\d+) (\d+) (\d+) (\d+) ([^|]*[^|\s])((?:\s*\|\s*(?:names|nothing|some|letters|open bars))*)")
CLUES = ("shared", "halved", "dealt", "split", "each", "listed", "lettered", "in turn", "in order", "loose", "not entered")
#: A light's name in the list of its own diagram: its number, "A" or "D" where the list says the way, "R" for reversed.
LISTED = re.compile(r"(\d+)([AD]?)(R?)")
#: Between two clues of a "clues split" line.
BETWEEN = re.compile(r"\s+:\s+")
#: The further lights of a linked clue, set between its number and its words and closed by a stop: "2 and 3. See heading.",
#: "9 & 15 down. Liner ...".
LINKED = re.compile(r"(?:(?:&|and\b|,)\s*\d+(?:\s+(?:across|down)\b)?\s*)+\.(?=\s|$)\s*")
LINK = re.compile(r"(\d+)(?:\s+(across|down))?")
#: A light's name on a page of one list whose clues say their diagram: "24(A)".
LETTERED = re.compile(r"(\d+)\s*\(([^()]+)\)")
#: A preamble's word that the clues of one number stand in the diagrams' order.
PRECEDE = re.compile(r"\bclues? (?:to|for) the (\S+) (?:diagram|grid) (?:always )?precedes? (?:that|those) (?:to|for) the (\S+?)(?: (?:diagram|grid))?(?![\w-])", re.I)
#: The two sides such a preamble may name, first and second of a pair, and the corner that tells them apart.
SIDES = {"left": ("right", "x"), "left-hand": ("right-hand", "x"), "upper": ("lower", "y"), "top": ("bottom", "y")}
#: a clue that is its count and nothing else: "(5)", "(4,2)"
COUNT_ALONE = re.compile(r"\((\d{1,2}(?:\s*[,-]\s*\d{1,2})*)\)")


def read_parts(path):
    """What a reader's <id>.parts says: ({"parts", "white", "clues", "unclued" (a count, or labels), "unnumbered", "spans"}, None), or (None, why)."""
    out = {"parts": [], "white": False, "clues": None, "unclued": [], "unnumbered": False, "keys": {}, "shut": set(), "idle": 0, "spans": []}
    for line in filter(None, map(str.strip, path.read_text(encoding="utf-8").splitlines())):
        if m := PART.fullmatch(line):
            x, y, cols, rows = map(int, m.groups()[:4])
            marks = {w.strip() for w in m[6].split("|")} - {""}
            out["parts"].append({"name": m[5], "x": x, "y": y, "cols": cols, "rows": rows,
                                 **next(({"prints": what} for what in ("names", "nothing", "some", "letters") if what in marks), {}),
                                 **({"openBars": True} if "open bars" in marks else {})})
        elif line == "paper white":
            out["white"] = True
        elif line.startswith("clues ") and line[6:] in CLUES and not out["clues"]:
            out["clues"] = line[6:]
        elif line == "unclued unnumbered":
            out["unnumbered"] = True
        elif line in ("solid layers", "solid net") and "solid" not in out["keys"]:
            out["keys"]["solid"] = line[6:]
        elif line in ("edges match", "edges and bars match"):
            out["keys"]["edgesMatch"] = True if line == "edges match" else "bars"
        elif m := re.fullmatch(r"shut (\d+) (\d+)", line):
            out["shut"].add((int(m[1]), int(m[2])))
        elif (m := re.fullmatch(r"idle (\d+)", line)) and not out["idle"]:
            out["idle"] = int(m[1])
        elif m := re.fullmatch(r"spans (\S+) (across|down)", line):
            out["spans"].append((m[1], m[2]))
        elif line.startswith("unclued ") and not out["unclued"]:
            said = line[8:].strip()
            out["unclued"] = int(said) if said.isdigit() else [name.strip() for name in said.split(",")]
        else:
            return None, f"no line of a .parts file: {line[:60]!r}"
    if (out["shut"] or out["idle"]) and out["keys"].get("solid") != "layers":
        return None, "a thick side (\"shut\") or idle runs, and no \"solid layers\""
    if out["spans"] and out["clues"] != "shared":
        return None, "a clue that \"spans\" its lights, and no \"clues shared\""
    return (out, None) if out["parts"] else (None, "a .parts file with no part")


def read_names(path):
    """{(row, column): what is printed there}, "A a" for two letters, of a typed .numbers; None where a line is no such."""
    out = defaultdict(list)
    for line in filter(str.strip, path.read_text(encoding="utf-8").splitlines()) if path.exists() else ():
        words = line.split()
        if len(words) != 3 or not all(w.isdigit() for w in words[1:]) or words[0] in out[int(words[1]), int(words[2])]:
            return None
        out[int(words[1]), int(words[2])].append(words[0])
    return {at: " ".join(sorted(words, key=str.swapcase, reverse=True)) for at, words in out.items()}


def layout(stems):
    """((the .parts, the grid's rows, {square: printed}), None) as every reader has them, two or more; (None, why) where they
    differ; (None, None) where nobody typed an <id>.parts. `stems`: each reader's files' path, less the ending."""
    files = [{kind: Path(f"{stem}.{kind}") for kind in ("parts", "grid", "numbers")} for stem in stems]
    if not any(f["parts"].exists() for f in files):
        return None, None
    said = []
    for f in files:
        if not f["parts"].exists():
            return None, "held: a grid in parts wants an <id>.parts of every reader"
        parts, why = read_parts(f["parts"])
        rows, names = read_grid(f["grid"]), read_names(f["numbers"])
        if why or not rows or names is None:
            return None, f"held: a grid in parts: {why or 'no whole .grid or .numbers'}"
        said.append((parts, rows, names))
    if len(said) < 2 or any(s != said[0] for s in said):
        return None, "held: a grid in parts wants two readers who type the .grid, the .numbers and the .parts alike"
    return said[0], None


def frame(rows, names, told):
    """The keys of a puzzle its layout gives: `numberedParts`, `squareLabels` and `blank`; or (None, why)."""
    high, wide = len(rows), len(rows[0])
    if off := [name for (y, x), name in names.items() if y >= high or x >= wide]:
        return None, f"printed off the grid: {off[:3]}"
    held = {(y, x) for p in told["parts"] for y in range(p["y"], p["y"] + p["rows"]) for x in range(p["x"], p["x"] + p["cols"])}
    if lit := [(y, x) for y in range(high) for x in range(wide) if rows[y][x] != "#" and (y, x) not in held]:
        return None, f"the square {lit[0]} is in no part"
    paper = ["".join("o" if told["white"] and (y, x) not in held else "." for x in range(wide)) for y in range(high)]
    if off := sorted(at for at in told["shut"] if at not in held):
        return None, f"a thick side at {off[0]}, which is in no layer"
    return {"numberedParts": told["parts"], **told["keys"],
            **({cube.SHUT: ["".join("t" if (y, x) in told["shut"] else "." for x in range(wide)) for y in range(high)]} if told["shut"] else {}),
            "squareLabels": [[names.get((y, x), "") for x in range(wide)] for y in range(high)],
            **({"blank": paper} if any("o" in row for row in paper) else {})}, None


def printed_lines(clues, loose):
    """The page's clue lines as `offGrid` items: `clues` ({"7-across": clue}), Across and then Down, and the .loose ones."""
    out, under = [], None
    for key in sorted(clues, key=lambda k: (k.endswith("down"), int(k.split("-")[0]))):
        number, way = key.split("-")
        out.append({**({"heading": way.title()} if way != under else {}), "label": number,
                    "clue": {k: v for k, v in clues[key].items() if v}})
        under = way
    return [*out, *loose]


def lay(lines, may, told, size):
    """({light's start: its own clue}, the `offGrid` items, None) of the page's clue `lines`, or (None, None, why). `may`:
    {(name, direction): [(direction, first square)]} the lights of each name, less those told unclued; `size`: {light: length}."""
    how, spare = told["clues"], sum(bool(p.get("openBars")) for p in told["parts"])
    own, items, heading, total = {}, [], None, Counter()

    def add(item):
        nonlocal heading
        items.append({**({"heading": heading} if heading else {}), **item})
        heading = None
    for line, key in zip(lines, grid_parts.line_keys(lines), strict=True):
        heading = line.get("heading") or heading
        rest = {k: v for k, v in line.items() if k != "heading"}
        if how in ("loose", "not entered") or line.get("noAnswer"):
            add({**rest, **({"notEntered": True} if how == "not entered" else {})})
            continue
        lights, name = may.get(key) or [], f"[{line.get('label')}]" + (f" {key[1]}" if key else "")
        if not lights:
            return None, None, f"the clue {name} names no light with a clue"
        lengths, count = [size[at] for at in lights], length_of(line["clue"])
        if len(lights) == 1 and not spare:
            if total[key]:
                return None, None, f"two clues {name} for one light"
            if count and count != lengths[0]:
                return None, None, f"the clue {name} counts {count} letters, its light has {lengths[0]}"
            total[key], own[lights[0]] = 1, line["clue"]
            continue
        if key in told["spans"]:
            if len(lights) < 2 or spare or total[key] or count != sum(lengths):
                return None, None, f"the clue {name} is not one answer that runs through its lights: counts {count}, lights {lengths}"
            own[lights[0]], total[key] = {**line["clue"], "group": lights}, len(lights)
            continue
        if how in ("halved", "dealt"):
            among = 2 if how == "halved" else len(told["parts"])
            if len(lights) != among or spare or total[key] or len(set(lengths)) > 1 or count and count != sum(lengths):
                return None, None, (f"the clue {name} is not one answer {how} {'between' if among == 2 else 'among'} "
                                    f"{among} lights: counts {count}, lights {lengths}")
            add({**rest, how: True})
            total[key] = among
            continue
        if count and any(n != count for n in lengths) and not (how == "shared" and count == sum(lengths)):
            return None, None, f"the clue {name} counts {count} letters, its lights have {lengths}"
        if how == "split":
            parts = BETWEEN.split(line["clue"]["text"].strip())
            if len(parts) != len(lights) + spare or not all(parts):
                return None, None, f"the clue {name} is not {len(lights) + spare} clues"
            for text in parts:
                add({**rest, "clue": {**line["clue"], "text": text}})
            total[key] += len(parts)
        elif how == "shared":
            add({**rest, **({} if isinstance(told["unclued"], int) else {"answers": len(lights) + spare})})
            total[key] += len(lights) + spare
        else:
            add(rest)
            total[key] += 1
    if lost := [" ".join(key) for key in told["spans"] if key not in total]:
        return None, None, f"no clue {lost[0]}, which is told to span its lights"
    if heading:
        return None, None, f"the title {heading!r} stands over no line that is left"
    if how in ("loose", "not entered"):
        return own, items, None
    # which of a name's lights go without is not said, so only their number is
    bare = sum(len(lights) + spare - total[key] for key, lights in may.items())
    if over := [key for key, lights in may.items() if total[key] > len(lights) + spare]:
        return None, None, f"more clues than lights: {' '.join(over[0])}"
    want = told["unclued"] if isinstance(told["unclued"], int) and how != "shared" else 0
    if bare != want:
        lost = [" ".join(key) for key, lights in may.items() if total[key] < len(lights)]
        return None, None, f"{bare} lights have no clue, where {want} are told unclued: {', '.join(lost[:5])}"
    return own, items, None


def listed_keys(lines, parts):
    """[(part, its light's name, "across", "down" or None, whether it goes in backwards)] of the clue `lines` of a page with a list
    for each part; part None for a line of a list whose heading names none, name None where it is no light's."""
    out, part, way = [], None, None
    for line in lines:
        if "heading" in line:
            part, way = grid_parts.heading_part(line["heading"], parts), grid_parts.heading_way(line["heading"])
        said = line.get("label") or ""
        if part and (m := LISTED.fullmatch(said)):
            out.append((part, m[1], {"A": "across", "D": "down"}.get(m[2], way), bool(m[3])))
        elif part and said.isalpha() and (said.isupper() or said.islower()):
            out.append((part, said, "across" if said.isupper() else "down", False))
        else:
            out.append((part, None, None, False))
    return out


def lay_unplaced(lines, puzzle, may, size):
    """({k of a list's first line, from 1: ([k of its lines], [light's start])} of the lists of `lines` that grid_parts.unplaced_lists finds, None), or (None, why): such a list
    has one line for each light its diagram has that way, and the counts it prints are those lights' lengths."""
    out = {}
    for part, way, under in grid_parts.unplaced_lists(puzzle, lines):
        heading, lines_ = lines[under[0] - 1]["heading"], [lines[k - 1] for k in under]
        lit = sorted({at for (_, to), starts in may.items() if to == way for at in starts if grid_parts.holds(part, *at[1])}, key=lambda at: at[1])
        if sorted(length_of(line["clue"]) for line in lines_) != sorted(size[at] for at in lit):
            return None, f"the counts of the {len(lines_)} lettered clues of {heading!r} are not the lengths of its {len(lit)} lights"
        if len({line["label"] for line in lines_}) < len(lines_) or any(set(lit) & set(had) for _, had in out.values()):
            return None, f"a letter of {heading!r} is printed twice, or its lights have two lists"
        out[under[0]] = under, lit
    return out, None


def lay_listed(lines, puzzle, may, size):
    """({light's start: its clue}, the `offGrid` items, the lists as [(heading, [light's start])], {the lights entered
    backwards}, None) of a page with a list for each part, or (None, None, None, None, why). `may`: {(name, direction):
    [(direction, first square)]}, the lights of each name; `size`: {light: length}.

    A clue that names further lights of its part (LINKED) has them as its "group", after its own light, and they are
    cut from its words; its count is the group's. Such a light has no line of its own, or only a pointer ("See ...")."""
    own, items, lists, back, heading, links = {}, [], [], set(), None, []

    def held(why):
        return None, None, None, None, why
    unplaced, why = lay_unplaced(lines, puzzle, may, size)
    if why:
        return held(why)
    lettered = {k for under, _ in unplaced.values() for k in under}
    for k, (line, (part, name, way, backwards)) in enumerate(zip(lines, listed_keys(lines, puzzle["numberedParts"]), strict=True), 1):
        heading = line.get("heading") or heading
        if not heading:
            return held("a clue under no heading, where each list names its diagram")
        if not part:
            if re.search(r"\d", line.get("label") or ""):
                return held(f"the heading {heading!r} names no one diagram, and its lines have numbers")
            items.append({**line, "notEntered": True})
            continue
        if k in lettered:
            if k in unplaced:
                lists.append((heading, list(unplaced[k][1])))
            items.append(line)
            continue
        if any(item.get("notEntered") for item in items):
            return held(f"the list {heading!r} of a diagram is typed after one that names none")
        said = f"[{line.get('label')}] of {heading!r}"
        found = [at for to in ("across", "down") if way in (None, to) for at in may.get((name, to), ()) if grid_parts.holds(part, *at[1])]
        clue, count, tails = line["clue"], length_of(line["clue"]), []
        if linked := LINKED.match(clue.get("text") or ""):
            tails = LINK.findall(linked[0])
            clue = {**clue, "text": clue["text"][linked.end():]}
        if len(found) > 1 and not tails:      # the page's count tells which way, where the lights differ
            found = [at for at in found if size[at] == count] or found
        if len(found) != 1 or line.get("noAnswer"):
            return held(f"the clue {said} is of {'no light with a clue' if not found else 'a number that starts a light each way'}")
        at = found[0]
        if at in own:
            return held(f"two clues {said} for one light")
        if tails:
            links.append((said, at, count, part, tails))
        elif count and count != size[at]:
            return held(f"the clue {said} counts {count} letters, its light has {size[at]}")
        own[at] = clue
        if backwards:
            back.add(at)
        if "heading" in line:
            lists.append((heading, []))
        lists[-1][1].append(at)
    silent, taken = set(), set()
    for said, head, count, part, tails in links:
        group = [head]
        for name, way in tails:
            way = way or head[0]
            lights = [at for at in may.get((name, way), ()) if grid_parts.holds(part, *at[1])]
            if len(lights) != 1 or lights[0] in taken or lights[0] in group:
                return held(f"the clue {said} links {name} {way}, which is no one light of its own")
            tail = lights[0]
            if tail not in own:
                silent.add(tail)
            elif "group" in own[tail] or not (own[tail].get("text") or "").startswith("See "):
                return held(f"the clue {said} links {name} {way}, which has a clue of its own")
            group.append(tail)
        taken.update(group)
        if count and count != (held_by := sum(size[at] for at in group)):
            return held(f"the clue {said} counts {count} letters, its lights have {held_by}")
        own[head] = {**own[head], "group": group}
    free = {at for _, lit in unplaced.values() for at in lit}
    if twice := sorted(free & (set(own) | silent)):
        return held(f"a light of a lettered list has a clue of its own: {twice[0]}")
    if lost := [" ".join(key) for key, lights in may.items() if set(lights) - set(own) - silent - free]:
        return held(f"lights with no clue that are not told unclued: {', '.join(lost[:5])}")
    if lost := [p["name"] for p in puzzle["numberedParts"] if not any(grid_parts.holds(p, *at) for _, at in {*own, *free})]:
        return held(f"no list names the diagram {lost[0]!r}")
    return own, items, lists, back, None


def first_side(said, parts):
    """Why the order a preamble gives (`said`, a PRECEDE match) is not the order of the two `parts`, or None: its sides are a known
    pair, and the part typed first is the one it puts first."""
    one, two = (word.lower() for word in said.groups())
    pair, corner = SIDES.get(one, (None, None))
    turned = pair is None
    if turned:
        pair, corner = SIDES.get(two, (None, None))
    if len(parts) != 2 or pair != (one if turned else two):
        return f'"clues in turn", and the preamble\'s "{one}" before "{two}" is not two sides of two diagrams'
    a, b = (part[corner] for part in parts)
    if a == b or (a > b) != turned:
        return f'"clues in turn", and the "part" lines are not in the preamble\'s order, "{one}" before "{two}"'
    return None


def in_turn(lines, parts, may, size, preamble):
    """(the clue `lines` of a "clues in turn" page as lay_lettered has them, None), or (None, why). Under a number and way with a
    line for each of the `parts`, the first is the first part's and so on: each gets its part's name, "10" -> "10(left)". A number
    with one line is clues run together, which count every answer: one answer's count there is a line lost."""
    said = PRECEDE.search(" ".join((preamble or "").split()))
    if not said:
        return None, '"clues in turn", and no preamble that says whose clue precedes whose'
    if why := first_side(said, parts):
        return None, why
    keys, out, met = grid_parts.line_keys(lines), [], Counter()
    many = Counter(keys)
    for line, key in zip(lines, keys, strict=True):
        label = (line.get("label") or "").strip()
        if not key or not label.isdigit() or many[key] not in (1, len(parts)):
            return None, f"the clue [{label}] has {many[key]} lines, neither one nor one for each diagram"
        if many[key] > 1:
            line = {**line, "label": f"{label}({parts[met[key]]['name']})"}
            met[key] += 1
        elif length_of(line["clue"]) != sum(size[at] for at in may.get(key, ())):
            return None, f"the one clue [{label}] {key[1]} does not count the answers of every diagram"
        out.append(line)
    return out, None


def lay_lettered(lines, parts, may, size):
    """({light's start: its clue}, the `offGrid` items, None) of a page with one list for all its diagrams, or (None, None, why). A
    line whose label says its diagram ("10(A)") is that light's own clue, and one that names further lights ("11(A), 17(A), 24(B)")
    has them, of any diagram, as its "group"; such a light has no line of its own or only a pointer ("See 11(A)"), and may be in
    the group of more than one. A line with a number alone is a clue for each light of that number and way, run together; a
    light of it may be a further light of a group too. A line that is a count alone ("9A (5)", the FT's Christmas 1986) is a
    light the page prints no clue for: it keeps the count, which must fill it as a clue's does.
    `may`, `size`: as lay_listed has them."""
    own, items, heading, under, way, tails, silent, run = {}, [], None, None, None, [], set(), set()   # `under`: the heading last written to `items`
    named = {p["name"]: p for p in parts}

    def light(number, name, first):
        """The light of that number in the part `name`: the one of the list's way, which a further light need not be (not `first`)."""
        found = [at for to in ("across", "down") for at in may.get((number, to), ()) if grid_parts.holds(named[name], *at[1])]
        found = [at for at in found if at[0] == way] or ([] if first else found)
        return found[0] if len(found) == 1 else None

    def cited(clue):
        """`clue` with each word that names a light the page has ("17(B),", "21(A)s") in its `asPrinted`: no misread word."""
        words = [w for w in (clue.get("text") or "").split() if (m := re.fullmatch(r"(\d+)\(([^()]+)\)(?:['’]?s)?\W*", w)) and m[2] in named
                 and any(grid_parts.holds(named[m[2]], *at[1]) for to in ("across", "down") for at in may.get((m[1], to), ()))]
        return {**clue, "asPrinted": list(dict.fromkeys([*clue.get("asPrinted", ()), *words]))} if words else clue
    for line in lines:
        if "heading" in line:
            heading, way = line["heading"], grid_parts.heading_way(line["heading"])
        label, clue = line.get("label") or "", cited(line["clue"])
        if not clue.get("enumeration") and (only := COUNT_ALONE.fullmatch((clue.get("text") or "").strip())):
            clue = {**clue, "text": "", "enumeration": re.sub(r"\s", "", only[1])}   # a typed line has its count on its words
        line = {**line, "clue": clue}
        said, count = f"[{label}] of {heading!r}", length_of(clue)
        if not way or line.get("noAnswer"):
            return None, None, f"the clue {said} is under no heading that says its way, or has no answer"
        wordless = not (clue.get("text") or "").strip()
        if wordless and not (count and LETTERED.fullmatch(label.strip())):
            return None, None, f"the clue {said} has no words, and is not a count alone at one light"
        if label.isdigit():
            lights = may.get((label, way)) or []
            # two answers' counts add up; or the page prints one count once, the length of every diagram's light alike
            if len(lights) != len(parts) or count != sum(size[at] for at in lights) and {size[at] for at in lights} != {count}:
                return None, None, f"the clue {said} counts {count} letters, its lights have {[size[at] for at in lights]}"
            if run & set(lights):
                return None, None, f"two clues {said}"
            run |= set(lights)
            items.append({**{k: v for k, v in line.items() if k != "heading"}, **({} if items and under == heading else {"heading": heading}),
                          "answers": len(lights)})
            under = heading
            continue
        names = [LETTERED.fullmatch(name.strip()) for name in label.split(",")]
        if not all(m and m[2] in named for m in names):
            return None, None, f"the clue {said} names no light of a diagram"
        group = [light(m[1], m[2], k == 0) for k, m in enumerate(names)]
        if None in group or len(set(group)) < len(group):
            return None, None, f"the clue {said} names a light that is none of its diagram, or one twice"
        if group[0] in own:
            return None, None, f"two clues {said} for one light"
        if count and count != (held := sum(size[at] for at in group)):
            return None, None, f"the clue {said} counts {count} letters, its lights have {held}"
        own[group[0]] = {**clue, **({"group": group} if len(group) > 1 else {}), **({"noCluePrinted": True} if wordless else {})}
        tails += [(said, at) for at in group[1:]]
    for said, at in tails:
        if at in own and ("group" in own[at] or not re.match(r"see \d", own[at].get("text") or "", re.I)):
            return None, None, f"the clue {said} links {at[0]} at {at[1]}, which has a clue of its own"
        silent.add(at)
    if twice := run & set(own):
        return None, None, f"{len(twice)} lights have a clue run together and one of their own"
    every = {at for lights in may.values() for at in lights}
    if lost := sorted(every - run - silent - set(own)):
        return None, None, f"lights with no clue: {[(at[0], at[1]) for at in lost[:5]]}"
    if lone := sorted(at for at in set(own) - silent if re.match(r"see \d", own[at].get("text") or "", re.I) and not length_of(own[at])):
        return None, None, f"the clue at {lone[0][1]} points at one that does not link it"
    return own, items, None


def lay_ordered(lines, told, called, size, preamble=None):
    """(the `offGrid` items, None) of a page whose lists each clue some lights of one part and way, in the diagram's order
    (grid_parts.ordered_lists), its parts marked so; or (None, why). `called`: {(way, first square): label}. The clues to the parts'
    keywords (grid_parts.keyword_lines), which no light holds, are `notEntered`."""
    many, now, apart = Counter(), None, grid_parts.keyword_lines(lines, told["parts"], preamble)
    for line in lines[apart:]:
        if "heading" in line:
            part, way = grid_parts.heading_part(line["heading"], told["parts"]), grid_parts.heading_way(line["heading"])
            if not part or not way or (part["name"], way) in many:
                return None, f"the heading {line['heading']!r} names no diagram and one way, or those of another list"
            now = part, way
        if not now or "label" in line or line.get("noAnswer"):
            return None, "a clue under no heading, or with a number or no answer, where each list is of rows or columns in order"
        part, way = now
        lit = [at for at in called if at[0] == way and grid_parts.holds(part, *at[1])]
        many[part["name"], way] += 1
        if many[part["name"], way] > len(lit):
            return None, f"more clues than the {len(lit)} lights of {part['name']} {way}"
        if (count := length_of(line["clue"])) and count not in {size[at] for at in lit}:
            return None, f"a clue of {part['name']} {way} counts {count} letters, and no light of it has as many"
    if lost := [p["name"] for p in told["parts"] if not any(name == p["name"] for name, _ in many)]:
        return None, f"no list names the diagram {lost[0]!r}"
    return [{**line, **({"notEntered": True} if k < apart else {})} for k, line in enumerate(lines)], None


def layered_page(fgl, laid, loose, told, rows, names, preamble, called, boxed=frozenset()):
    """(the unsolved puzzle, {the lights told unclued}, None) of a page that is the layers of a cube, or (None, (), why). Its clues
    name lights by number and list, and each is on the whole run from that number. `called`: {"46-down": "2 Through"}, the through
    clues as typed_forms.read_clues has them, under numbers of ours after the last printed one. A run of two squares that no
    clue names is no light, and as many longer ones as "idle" says. A square shut in on every side, through the layers too, is
    in no light: an `unclued` one of one square, and one of those `boxed` (fgl.boxed_seen). The `loose` lines are the clues printed
    with no number (Listeners 1012 and 1081), one for each light that no other clue names, which of them being the solver's to find."""
    keys, why = frame(rows, names, told)
    if why:
        return None, (), why
    parts = told["parts"]
    if len({(p["cols"], p["rows"]) for p in parts}) != 1:
        return None, (), "the layers are not all of one size"
    lights, numbers = cube.layer_lights(rows, parts, told["shut"]), numbers_in(told, names)
    lone = {(y, x) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch != "#"} - {c for run in lights.values() for c in run}
    if lone != set(boxed):
        return None, (), f"the squares shut in on every side, {sorted(lone)}, are not those seen boxed in, {sorted(boxed)}"
    said = cube.sequence(parts, numbers)
    if said != list(range(1, len(said) + 1)):
        return None, (), "the numbers do not run 1, 2, 3 ... on over the layers"
    if stray := sorted(numbers[at] for at in set(numbers) - {at for _, at in lights}):
        return None, (), f"{stray[0]} is printed where no light starts"
    at = {(numbers[start], way): start for way, start in lights if start in numbers}
    through = {key: int(m[1]) for key, name in called.items() if (m := cube.THROUGH.fullmatch(name))}
    clued = {(through[key], "through") if key in through else (int(key.split("-")[0]), key.split("-")[1]): clue
             for key, clue in laid["clues"].items()}
    if clue := next((c for c in clued.values() if c.get("group")), None):
        return None, (), f"linked clues {clue['group']}"
    bare = set()
    for name in told["unclued"] if isinstance(told["unclued"], list) else [f"{told['unclued']} lights"]:
        m = re.fullmatch(r"(\d+) (Across|Down|Through)", name)
        if not m or (key := (int(m[1]), m[2].lower())) not in at or key in clued:
            return None, (), f"told unclued, and no light without a clue: {name}"
        bare.add(key)
    if any("label" in line or line.get("noAnswer") for line in loose):
        return None, (), "a loose line of the layers of a cube has a name or no answer, and each is the clue of a light it does not name"
    spare = sorted(set(at) - set(clued) - bare) if loose else []
    if loose and len(loose) != len(spare):
        return None, (), f"{len(loose)} clues have no number, and {len(spare)} lights have no clue of their own"
    if odd := sorted(set(clued) - set(at)):
        return None, (), f"no light {odd[0][1]} starts at {odd[0][0]}"
    size = {(n, way): len(lights[way, start]) for (n, way), start in at.items()}
    if wrong := [f"{n} {way} counts {k}, its light has {size[n, way]}" for (n, way), clue in clued.items()
                 if (k := length_of(clue)) and k != size[n, way]]:
        return None, (), "; ".join(wrong[:3])
    named = {(way, at[n, way]) for n, way in (*clued, *bare, *spare)}
    idle = [f"{way} from row {start[0]}, column {start[1]}" for (way, start), run in lights.items() if len(run) > 2 and (way, start) not in named]
    if len(idle) != told["idle"]:
        return None, (), f"{len(idle)} runs of three squares or more have no clue, and {told['idle']} are told idle: {'; '.join(idle[:3])}"
    ours = {n: int(key.split("-")[0]) for key, n in through.items()}
    for n in sorted(n for n, way in (*bare, *spare) if way == "through"):
        ours[n] = max([len(said), *ours.values()]) + 1
    entries = []
    for n, way in (*clued, *bare, *spare):
        run, deep, clue = lights[way, at[n, way]], way == "through", clued.get((n, way))
        squares = [{"x": x, "y": y} for y, x in run]
        entries.append({"number": ours[n] if deep else n, "direction": "down" if deep else way,
                        **({"label": f"{n} Through"} if deep else {}), "position": dict(squares[0]), "length": len(run),
                        **({"cells": squares} if deep else {}),
                        "clue": {k: v for k, v in clue.items() if k in ("text", "enumeration", "asPrinted") and v} if clue
                        else {"missing": True} if (n, way) in bare else {"lines": []},
                        "solution": None})
    entries.sort(key=lambda e: (e["direction"], e["number"]))
    built = fgl.build({**laid, "clues": {}}, rows)
    puzzle = {**{k: v for k, v in built.items() if k not in ("unnumberedRuns", "unclued")}, **keys, "lightPaths": "line", "entries": entries,
              **({"unclued": [{"cells": [{"x": x, "y": y}]} for y, x in sorted(lone)]} if lone else {}),
              **({"looseClues": True, "offGrid": [dict(line) for line in loose]} if loose else {})}
    if preamble:
        puzzle["preamble"] = preamble
    return puzzle, {groups.entry_id(e) for e in entries if "missing" in e["clue"]}, None


def squares_named(told, rows, names, lines, typed):
    """(`told` with each part whose letters mark squares and not lights as `prints: "squares"`, [the clue `lines`, those of such
    a part with their own `cells`], None) of a page whose .parts leaves out how its clues are shared out, or (None, None, why).
    The page says it: each diagram has a list, and a part of "names" has one in a square where no light starts (Listener 3179)."""
    import reconstruct_grid as rg
    starts = {cells[0] for cells in rg.light_cells(rows).values()}
    parts = [{**p, "prints": "squares"} if p.get("prints") == "names" and any(grid_parts.holds(p, *at) and at not in starts for at in names) else p
             for p in told["parts"]]
    theirs, part, way = [], None, None
    for line in lines:
        if "heading" in line:
            part, way = grid_parts.heading_part(line["heading"], parts) or part, grid_parts.heading_way(line["heading"])
        theirs.append((part, way))
    if typed or told["unclued"] or {p["name"] for p, _ in theirs if p} != {p["name"] for p in parts} or not theirs[0][0] \
            or not any(p["prints"] == "squares" for p in parts if "prints" in p) or any(p.get("prints") not in ("squares", "nothing") for p in parts):
        return None, None, "the .parts does not say how the clues are shared out (\"clues ...\")"
    items = []
    for line, (part, way) in zip(lines, theirs, strict=True):
        if part["prints"] == "squares":
            at = [square for square, name in names.items() if name == line.get("label") and grid_parts.holds(part, *square)]
            size = length_of(line["clue"])
            if len(at) != 1 or not way or not size:
                return None, None, f"the clue {line.get('label')!r} of {part['name']} names no one square, way and count"
            run = line_squares.along(at[0], way, size)
            if any(not grid_parts.holds(part, *square) or rows[square[0]][square[1]] == "#" for square in run):
                return None, None, f"the clue {line['label']!r} of {part['name']} runs out of its diagram"
            line = {**line, "cells": line_squares.points(run)}
        items.append(line)
    return {**told, "parts": parts, "clues": "squares"}, items, None


#: The numbers a preamble spells out, in order.
WORDS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine")


def ringed_middles(rows, parts):
    """[(x, y)] of the squares with an open square on each of their four sides, all in the one part, and a bar on none."""
    def side(x, y, sign):
        return rows[y][x] in (sign, "+")
    out = []
    for p in parts:
        for y in range(p["y"] + 1, p["y"] + p["rows"] - 1):
            for x in range(p["x"] + 1, p["x"] + p["cols"] - 1):
                if all(rows[v][u] != "#" for u, v in ((x, y), *ring_lights.ring(x, y, {"squares": "compass"}))) and not (
                        side(x, y, "r") or side(x, y, "b") or side(x - 1, y, "r") or side(x, y - 1, "b")):
                    out.append((x, y))
    return sorted(out, key=lambda at: at[::-1])


def ringed_page(fgl, laid, loose, told, rows, keys, preamble, shut):
    """(the unsolved puzzle, {}, None) of a net whose words go clockwise round its shaded squares (ring_lights.ROUND_SHADED), or (None, (), why).
    Its clues are named by no light, one for each; a square in no light is a shaded one or one of `shut`, {(y, x)}:
    those seen boxed in, and those the page's agreed `blank` says hold no letter."""
    many, long = (WORDS.index(n) + 1 if (n := said.lower()) in WORDS else 0 for said in ring_lights.ROUND_SHADED.search(preamble).groups())
    if told["keys"].get("solid") != "net" or told["clues"] != "loose" or laid["clues"] or told["unclued"]:
        return None, (), "words round the shaded squares want \"solid net\", \"clues loose\" and no clue at a light"
    if long != 4:
        return None, (), f"words of {long or 'no'} letters, and a shaded square has four squares beside it"
    middles = ringed_middles(rows, told["parts"])
    for p in told["parts"]:
        if (n := sum(grid_parts.holds(p, y, x) for x, y in middles)) != many:
            return None, (), f"{n} squares of {p['name']} have a ring of open ones, and the preamble gives it {many} words"
    rings = [ring_lights.ring(x, y, {"squares": "compass"}) for x, y in middles]
    lit = [at for ring in rings for at in ring]
    if len(set(lit)) != len(lit) or set(lit) & set(middles):
        return None, (), "two rings share a square, or one goes through a shaded square"
    open_ = {(x, y) for y, row in enumerate(rows) for x, ch in enumerate(row) if ch != "#"}
    if stray := sorted(open_ - set(lit) - set(middles) - {(x, y) for y, x in shut}):
        return None, (), f"no light goes through the open squares {stray[:4]}"
    if both := sorted(set(lit) & {(x, y) for y, x in shut}):
        return None, (), f"seen to hold no letter, and in a light: {both[:3]}"
    if sum(line.get("answers", 1) for line in loose if not line.get("noAnswer")) != len(rings):
        return None, (), f"the clue lines are not one for each of the {len(rings)} rings"
    bars = [row.replace("#", ".") for row in rows]
    entries = [{"number": n, "direction": "across", "position": {"x": ring[0][0], "y": ring[0][1]}, "length": long, "unnumbered": True,
                "cells": [{"x": x, "y": y} for x, y in ring], "clue": {"lines": []}, "solution": None} for n, ring in enumerate(rings, 1)]
    return {**fgl.build(laid, ["." * len(rows[0])] * len(rows)), **keys, "lightPaths": "line", "startHidden": {"squares": "light", "way": "clockwise"},
            **({"bars": bars} if any(set(row) - {"."} for row in bars) else {}), "entries": entries, "preamble": preamble,
            "looseClues": True, "offGrid": loose}, {}, None


def parted_page(fgl, laid, loose, told, rows, names, preamble, called=None, boxed=frozenset(), blank=()):
    """(the unsolved puzzle, {the lights told unclued}, None) of a page of several diagrams, or (None, (), why). `laid`: the
    reading, its "clues" the typed ones by printed light; `called` the names typed of lights (typed_forms.names_typed); `loose` its .loose lines; `told`, `rows`, `names`: layout()'s;
    `boxed` the squares seen framed on the page and in no light (fgl.boxed_seen), filed as unclued ones; `blank` the
    rows of the page's agreed `blank`, whose "s" squares hold no letter (ringed_page)."""
    import reconstruct_grid as rg
    if told["keys"].get("solid") == "layers":
        return layered_page(fgl, laid, loose, told, rows, names, preamble, called or {}, boxed)
    if not told["clues"]:
        told, loose, why = squares_named(told, rows, names, loose, laid["clues"])
        if why:
            return None, (), why
    if grouped := sorted(k for k, c in laid["clues"].items() if c.get("group")):
        return None, (), f"linked clues {grouped}"
    keys, why = frame(rows, names, told)
    if why:
        return None, (), why
    if ring_lights.ROUND_SHADED.search(preamble or ""):
        no_letter = {(y, x) for y, row in enumerate(blank or ()) for x, ch in enumerate(row) if ch == "s"}
        return ringed_page(fgl, laid, loose, told, rows, keys, preamble, {*boxed, *no_letter})
    size = {"cols": len(rows[0]), "rows": len(rows)}
    shape = {**keys, "dimensions": size, "entries": []}
    lines = printed_lines(laid["clues"], loose)
    clued, listed = {key for key in grid_parts.line_keys(lines) if key}, told["clues"] == "listed"
    if (listed or told["clues"] in ("in order", "in turn", "lettered")) and laid["clues"]:
        return None, (), "a page with a list for each diagram, or whose clues say theirs, has all its clues in the .loose"
    if told["clues"] == "in order" and told["unclued"]:
        return None, (), "\"clues in order\" leaves the lights with no clue to the solver, and some are told unclued"
    if told["clues"] in ("lettered", "in turn") and told["unclued"]:
        return None, (), f"\"clues {told['clues']}\" has a clue for every light, and some are told unclued"
    if told["unnumbered"] and not listed:
        return None, (), "\"unclued unnumbered\" goes with \"clues listed\""
    shorts = {(part["name"], name, way) for line, (part, name, way, _) in zip(lines, listed_keys(lines, told["parts"]), strict=True)
              if name and (way or length_of(line["clue"]) == 2)} if listed else set()
    # a run of two squares that no clue names is no light (reconstruct_grid.grid_of)
    runs, every = [], rg.light_cells(rows)
    for (_, way), cells in every.items():
        part = (grid_parts.over(shape, cells) or [{}])[0]
        name = grid_parts.own_name(names.get(cells[0], ""), way)
        if len(cells) == 2 and part.get("prints") not in grid_parts.NAMELESS and not (
                {(part.get("name"), name, way), (part.get("name"), name, None)} & shorts if listed else (name, way) in clued):
            runs.append((way, cells))
    # a run that lies wholly in squares seen boxed in, as across a frame two squares wide, is no light
    framed = [(way, cells) for (_, way), cells in every.items() if set(cells) <= set(boxed)]
    runs = [run for run in runs if run not in framed]
    lights = rg.light_cells(rg.shut(rows, runs + framed))
    if lit := sorted(set(boxed) & {at for cells in lights.values() for at in cells}):
        return None, (), f"seen boxed in, and in a light: {lit[:3]}"
    called = grid_parts.labels(shape, lights)
    ids = {(way, cells[0]): f"{n}-{way}" for (n, way), cells in lights.items()}
    unclued = set(told["unclued"]) if isinstance(told["unclued"], list) else set()
    if stray := sorted(unclued - set(called.values())):
        return None, (), f"told unclued, and no light: {stray}"
    bare = {ids[at] for at, label in called.items() if label in unclued}
    # the lights of a numbered part whose first square has no number
    plain = {ids[way, cells[0]] for (_, way), cells in lights.items() if len(part := grid_parts.over(shape, cells)) == 1
             and "prints" not in part[0] and not grid_parts.own_name(names.get(cells[0], ""), way)}
    if plain and not told["unnumbered"]:
        return None, (), f"no number is printed where {sorted(called[at] for at in called if ids[at] in plain)[:3]} start"
    bare |= plain
    may = {key: left for key, starts in grid_parts.named_lights(shape, lights).items()
           if (left := [(key[1], at) for at in starts if ids[key[1], at] not in bare])}
    size, lists, back = {(way, cells[0]): len(cells) for (_, way), cells in lights.items()}, [], set()
    if listed:
        own, items, lists, back, why = lay_listed(lines, shape, may, size)
    elif told["clues"] == "lettered":
        own, items, why = lay_lettered(lines, told["parts"], may, size)
    elif told["clues"] == "in turn":
        lines, why = in_turn(lines, told["parts"], may, size, preamble)
        own, items, why = (None, None, why) if why else lay_lettered(lines, told["parts"], may, size)
    elif told["clues"] == "squares":    # no light names a line: each has squares of its own, or is the solver's to place
        own, items = {}, loose
    elif told["clues"] == "in order":
        own = {}
        items, why = lay_ordered(lines, told, called, size, preamble)
        keys = {**keys, "numberedParts": [{**p, "clued": "in order"} for p in told["parts"]]}
    else:
        own, items, why = lay(lines, may, told, size)
    if why:
        return None, (), why
    # a linked clue's further light with no line of its own is printed with no clue (lay_listed), if none is run together for it
    together = {at for key in grid_parts.line_keys(items) if told["clues"] in ("lettered", "in turn") for at in may.get(key, ())}
    bare |= {ids[at] for clue in own.values() for at in clue.get("group", ()) if at not in own and at not in together}
    given = {ids[at]: {**clue, "group": [ids[a] for a in clue["group"]]} if "group" in clue else clue
             for at, clue in own.items()} | {lid: {"text": "", "noCluePrinted": True} for lid in bare}
    bare |= {ids[at] for at, clue in own.items() if clue.get("noCluePrinted")}  # printed as a count alone (lay_lettered)
    puzzle = fgl.build({**laid, "clues": given}, rg.shut(rows, runs + framed), rows, runs)
    if boxed:
        puzzle["unclued"] = [{"cells": [{"x": x, "y": y} for y, x in cells]} for cells in fgl.boxed_lights(rows, boxed)]
    for e in puzzle["entries"]:
        at, lid = (e["direction"], (e["position"]["y"], e["position"]["x"])), f"{e['number']}-{e['direction']}"
        e["label"] = re.sub(r"(?<=\d)([AD])(?= )", r"\1R", called[at], count=1) if at in back else called[at]
        if lid in plain:
            e["unnumbered"] = True
        if lid not in given or lid in plain and items:
            e["clue"] = {"lines": []}
    if lists:   # a light with no clue stands last in a list of its part, of its own way where one is
        for way, square in sorted(set(ids) - set(own) - {at for _, under in lists for at in under}):
            theirs = [(grid_parts.heading_way(heading) == way, k) for k, (heading, _) in enumerate(lists)
                      if grid_parts.holds(grid_parts.heading_part(heading, told["parts"]), *square)]
            lists[max(theirs)[1]][1].append((way, square))
        puzzle["clueGroups"] = [{"heading": heading, "lights": [ids[at] for at in under]} for heading, under in lists]
    if not items and (lost := [e["label"] for e in puzzle["entries"] if "lines" in e["clue"]]):
        return None, (), f"lights with no clue that are not told so: {lost[:5]}"
    if preamble:
        puzzle["preamble"] = preamble
    return {**puzzle, **keys, **({"looseClues": True, "offGrid": items} if items else {})}, bare, None


def numbers_in(told, names):
    """The numbers of `names` printed in a part, {square: number}: what stands on the paper beside them is none."""
    return {(y, x): int(name) for (y, x), name in names.items() if name.isdigit() and any(grid_parts.holds(p, y, x) for p in told["parts"])}
