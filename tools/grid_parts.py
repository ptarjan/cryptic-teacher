"""The parts of a grid that is several diagrams (`numberedParts`, docs/PUZZLE_FORMAT.md): what each light is called, which
lights a clue line may be for, and what is wrong with a file that has the key.

A part is a rectangle with a name. Its page prints clue numbers 1, 2, 3 ... in it; or (`prints: "names"`) names in an order
of their own, letters (a capital an across light's, a small one a down light's) or a number for each row and each column;
or (`prints: "nothing"`) none, and its lights are called by their row or column, or by the names printed beside those; or
(`prints: "some"`) a number in a few squares, and its lights are called as if it printed none; or (`prints: "squares"`) a letter in
some squares, wherever they stand, that its clue lines go by (tools/line_squares.py), and its lights are called so too; or
(`prints: "letters"`) letters of the answers, which the page has entered in some squares and no clue speaks of, and its
lights are called so too. The parts of a `solid` are the
layers or the faces of a cube (tools/cube.py). A
part with `openBars` leaves its bars to the solver, so its entries are its whole rows and columns, which hold the letters,
and a line may be answered along one of them. Squares in no part are black, or white paper (`blank`), where `squareLabels`
has what the page prints beside its diagrams.

Each function takes the grid's `lights`, {(number, direction): [(y, x), ...]} (reconstruct_grid.light_cells), as the caller
has them."""
import re
from collections import Counter, defaultdict

import cube
import enumeration
import football
import ring_lights


#: What a part prints that names none of its lights.
NAMELESS = ("nothing", "some", "squares", "letters")


def holds(part, y, x):
    return part["x"] <= x < part["x"] + part["cols"] and part["y"] <= y < part["y"] + part["rows"]


def over(puzzle, cells):
    """The parts, in the page's order, that the squares `cells` lie in."""
    return [p for p in puzzle["numberedParts"] if any(holds(p, y, x) for y, x in cells)]


def open_parts(puzzle):
    return [p for p in puzzle.get("numberedParts") or () if p.get("openBars")]


def own_name(printed, way):
    """The name of the light that runs `way` from a square with `printed` in it, "" for none: the number, or of letters the
    capital for an across light and the small one for a down light ("A a" is both)."""
    words = printed.split()
    if any(w.isalpha() for w in words):
        return next((w for w in words if w.isalpha() and (w.isupper() if way == "across" else w.islower())), "")
    return words[0] if words else ""


def beside(puzzle, part, way):
    """The names the page prints beside each row (`way` "across") or above each column of `part`, on the paper next to it, or
    None where some line of it has none there: a heading over the part names no column."""
    names = puzzle["squareLabels"]
    if way == "across":
        found = [names[y][part["x"] - 1] if part["x"] else "" for y in range(part["y"], part["y"] + part["rows"])]
    else:
        found = [names[part["y"] - 1][x] if part["y"] else "" for x in range(part["x"], part["x"] + part["cols"])]
    return found if all(found) else None


def labels(puzzle, lights):
    """{(direction, first (y, x)): label} of the lights: "7A left", the number printed in its first square, A or D, and the
    name of its part; "1A" where it runs from one part into another; "G 2" where the page prints a letter; in a part that
    prints nothing "C: row 3", "C: row 3 no 2" for the second light of a row, or the name beside the row ("E"). So is a light
    of a part with numbers whose first square has none ("left: row 3")."""
    out, nth, called = {}, Counter(), {}
    for (_, way), cells in sorted(lights.items(), key=lambda kv: kv[1][0]):
        (y, x), within = cells[0], over(puzzle, cells)
        part = within[0] if len(within) == 1 else None
        if part and part.get("prints") in NAMELESS:
            line = y - part["y"] if way == "across" else x - part["x"]
            nth[key := (part["name"], way, line)] += 1
            if (names := beside(puzzle, part, way)) and nth[key] == 1:
                called[way, cells[0]] = names[line], part["name"]
            else:
                later = f" no {nth[key]}" if nth[key] > 1 else ""
                out[way, cells[0]] = f"{part['name']}: {'row' if way == 'across' else 'column'} {line + 1}{later}"
            continue
        name = own_name(puzzle["squareLabels"][y][x], way)
        if part and "prints" not in part:
            nth[key := (part["name"], way, y if way == "across" else x)] += 1
            if not name:
                line = y - part["y"] if way == "across" else x - part["x"]
                later = f" no {nth[key]}" if nth[key] > 1 else ""
                out[way, cells[0]] = f"{part['name']}: {'row' if way == 'across' else 'column'} {line + 1}{later}"
                continue
        out[way, cells[0]] = (name if name.isalpha() else f"{name}{way[0].upper()}") + (f" {part['name']}" if part else "")
    used = Counter(name for name, _ in called.values())
    out.update({at: name if used[name] == 1 else f"{name} {part}" for at, (name, part) in called.items()})
    return out


def unnumbered(puzzle):
    """The squares (y, x) where only lights start that the page prints no number for (`unnumbered`)."""
    at = {True: set(), False: set()}
    for e in puzzle["entries"]:
        at["unnumbered" in e].add((e["position"]["y"], e["position"]["x"]))
    return at[True] - at[False]


def boxed(puzzle):
    """The squares (y, x) with a bar on all four sides, so in no light. On a page of nests the ring round the centre square
    marks the letters that spell a bird (Listener 1717, 1967, 2061, 2359, 2622): the third words of a nest go through it."""
    bars = puzzle.get("bars") or []
    shut = lambda y, x, how: y < 0 or x < 0 or bars[y][x] in how
    return [(y, x) for y in range(len(bars) - 1) for x in range(len(bars[0]) - 1)
            if bars[y][x] == "+" and shut(y - 1, x, "b+") and shut(y, x - 1, "r+")]


def part_faults(puzzle, part, lights):
    """What is wrong with what one part prints in its squares."""
    names, starts = puzzle["squareLabels"], {cells[0] for cells in lights.values()}
    cells = [(y, x) for y in range(part["y"], part["y"] + part["rows"]) for x in range(part["x"], part["x"] + part["cols"])]
    out, name, prints = [], part["name"], part.get("prints")
    if part.get("openBars"):
        if prints != "nothing":
            out.append(f"the part {name!r} leaves its bars to the solver, so no light of it has a number")
        if any(len(run) != part["cols" if way == "across" else "rows"] for (_, way), run in lights.items() if holds(part, *run[0])):
            out.append(f"the part {name!r} leaves its bars to the solver, and prints some")
    if prints == "nothing":
        if any(names[y][x] for y, x in cells):
            out.append(f"the part {name!r} prints nothing in its squares, and some have a name")
    elif prints == "some":
        if not any(names[y][x] for y, x in cells) or any(names[y][x] and not names[y][x].isdigit() for y, x in cells):
            out.append(f"the part {name!r} prints a number in some of its squares, and no other name")
    elif prints == "squares":
        seen = [names[y][x] for y, x in cells if names[y][x]]
        if not seen or not all(len(name) == 1 and name.isalpha() for name in seen) or len(set(seen)) < len(seen):
            out.append(f"the part {name!r} prints a letter in some of its squares, each once, and no other name")
    elif prints == "letters":
        seen = [names[y][x] for y, x in cells if names[y][x]]
        if not seen or not all(len(name) == 1 and name.isalpha() and name.isupper() for name in seen):
            out.append(f"the part {name!r} prints letters of the answers, one capital to a square, and nothing else")
        for e in puzzle["entries"]:
            run = lights.get((e["number"], e["direction"])) or ()
            for (y, x), letter in zip(run, e.get("solution") or ""):
                if (y, x) in cells and names[y][x] not in ("", letter):
                    out.append(f"the part {name!r} prints {names[y][x]} in a square where {e['number']}-{e['direction']} has {letter}")
    elif prints == "names":
        own = Counter((own_name(names[y][x], way), way) for (_, way), run in lights.items() for y, x in run[:1] if holds(part, y, x))
        if odd := sorted(f"{n or 'no name'} {way}" for (n, way), k in own.items() if not n or k > 1):
            out.append(f"the part {name!r} does not name each of its lights once: {odd[:3]}")
        if any(names[y][x] for y, x in cells if (y, x) not in starts):
            out.append(f"the part {name!r} has a name in a square where no light starts")
        if ring := [at for at in boxed(puzzle) if at in cells]:
            out.append(f"the part {name!r} has bars round the one square {ring[0]}: a ring that marks a square ends no light")
    elif (seen := [names[y][x] for y, x in cells if (y, x) in starts and ((y, x) not in unnumbered(puzzle) or names[y][x])]) != [
            str(n) for n in range(1, len(seen) + 1)] or any(names[y][x] for y, x in cells if (y, x) not in starts):
        out.append(f"the numbers of the part {name!r} do not run 1, 2, 3 ... on the squares where its lights start")
    return out


def faults(puzzle, lights, rows=()):
    """What is wrong with `numberedParts`: two or more named rectangles of the grid, no square in two, every light in them;
    each prints what it says it does (part_faults); a name in a square of no part is on white paper; and each entry's `label`
    is the one all that gives it (labels). `number` stays the whole grid's sequence (puzzle_integrity.check_numbering). On an
    `openGrid` of way `block` they are the layers of a solid, all of one size; so they are where `solid` says it, and a net's lights may list their own squares (cube.path_faults); layers have a numbering
    that runs on (cube.layer_faults, of the grid's `rows`), or clues that list squares of one layer each (cube.list_faults)."""
    if "numberedParts" not in puzzle:
        if isinstance(puzzle.get("edgesMatch"), list):
            return football.faults(puzzle) if "words" in ring_lights.rule_of(puzzle) else cube.board_faults(puzzle)
        if "words" in ring_lights.rule_of(puzzle):
            return ["startHidden `words` is for the faces of a football, whose meeting cells `edgesMatch` lists"]
        return [f"{key} without numberedParts" for key in ("solid", cube.SHUT, "edgesMatch") if key in puzzle]
    if isinstance(puzzle.get("edgesMatch"), list):
        return ["edgesMatch lists pairs of cells on a board, and a net of parts says none"]
    out = [f"{key} is for a grid whose `solid` is {kind}" for key, kind in ((cube.SHUT, "layers"), ("edgesMatch", "net"))
           if key in puzzle and puzzle.get("solid") != kind]
    if "solid" in puzzle and "openGrid" in puzzle:
        out.append("solid is not for an openGrid, whose way says it")
    if out:
        return out
    if puzzle.get("solid") == "net" and puzzle.get("lightPaths"):
        return cube.path_faults(puzzle)   # its lights say their own squares, and their names are check_paths'
    parts, names, size = puzzle["numberedParts"], puzzle.get("squareLabels"), puzzle["dimensions"]
    way = puzzle.get("openGrid")
    block = isinstance(way, dict) and way.get("way") == "block"
    if not names or puzzle.get("numbersInside") or puzzle.get("lightPaths") and not (block or cube.layered(puzzle)):
        return ["numberedParts is for squareLabels without lightPaths or numbersInside"]
    if len(names) != size["rows"] or any(len(row) != size["cols"] for row in names):
        return []   # puzzle_integrity.page_numbers_fault says so
    if len({p["name"] for p in parts}) != len(parts) or len(parts) < 2:
        return ["numberedParts are not two or more parts, each with a name of its own"]
    held = Counter((y, x) for p in parts for y in range(p["y"], p["y"] + p["rows"]) for x in range(p["x"], p["x"] + p["cols"]))
    if max(held.values()) > 1 or any(y >= size["rows"] or x >= size["cols"] for y, x in held) \
            or any(c not in held for cells in lights.values() for c in cells):
        return ["numberedParts do not hold each square of a light once"]
    paper = puzzle.get("blank") or []
    if stray := [names[y][x] for y in range(size["rows"]) for x in range(size["cols"])
                 if names[y][x] and (y, x) not in held and not (paper and paper[y][x] == "o")]:
        return [f"printed in no part, nor on white paper: {stray[:3]}"]
    if block:
        return [] if len({(p["cols"], p["rows"]) for p in parts}) == 1 else ["the layers of a solid are not all of one size"]
    if cube.layered(puzzle):
        return cube.list_faults(puzzle) if puzzle.get("lightPaths") == "listed" else cube.layer_faults(puzzle, rows)
    out = cube.net_faults(puzzle) if puzzle.get("solid") == "net" else []
    out += [why for part in parts for why in part_faults(puzzle, part, lights)]
    want = labels(puzzle, lights)
    if twice := [name for name, k in Counter(want.values()).items() if k > 1]:
        out.append(f"two lights are called {twice[0]!r}")
    for e in puzzle["entries"]:
        y, x = e["position"]["y"], e["position"]["x"]
        name = want.get((e["direction"], (y, x)))
        if "unnumbered" in e and (names[y][x] or "prints" in (over(puzzle, [(y, x)]) or [{}])[0]):
            out.append(f"{e['number']}-{e['direction']}: `unnumbered`, and its part prints {names[y][x] or 'no numbers'}")
        if BACKWARDS.sub(r"\1", e.get("label") or "") != name:
            out.append(f"{e['number']}-{e['direction']}: label {e.get('label')!r}, where its part and printed number give {name!r}")
    return out


# ------------------------------------------------------------ a list for each part

#: The "R" a page prints after the number of a light that is entered backwards, which its label keeps: "7AR left".
BACKWARDS = re.compile(r"(?<=\d)([AD])R(?= )")


def heading_part(heading, parts):
    """The one of `parts` whose name stands as a word of its own in the `heading` of a list of clues, or None."""
    found = [p for p in parts if re.search(rf"(?<!\w){re.escape(p['name'])}(?!\w)", heading or "", re.IGNORECASE)]
    return found[0] if len(found) == 1 else None


def list_faults(puzzle):
    """What is wrong with the page's lists of clues (`clueGroups`) of a grid in parts: one whose heading names a part holds
    lights that start in it alone."""
    lit = {f"{e['number']}-{e['direction']}": (e["position"]["y"], e["position"]["x"]) for e in puzzle["entries"]}
    return [f"the list {group['heading']!r} has {lid}, which starts in another part" for group in puzzle.get("clueGroups") or ()
            if (part := heading_part(group.get("heading"), puzzle["numberedParts"]))
            for lid in group.get("lights") or () if lid in lit and not holds(part, *lit[lid])]


def outside(puzzle):
    """Whether the page itself shows that its `notEntered` lines are answers no light holds: each of its parts has lists of
    its own (`clueGroups`), and each such line stands in a list whose heading names no part, under a letter that no square
    prints (Listener 1872's words A to Z)."""
    parts = puzzle.get("numberedParts") or ()
    told = {p["name"] for g in puzzle.get("clueGroups") or () if (p := heading_part(g.get("heading"), parts))}
    if not parts or told != {p["name"] for p in parts}:
        return False
    printed, heading, seen = {w for row in puzzle["squareLabels"] for name in row for w in name.split()}, None, []
    for item in puzzle.get("offGrid") or ():
        heading = item.get("heading") or heading
        if item.get("notEntered"):
            name = item.get("label") or ""
            seen.append(bool(heading) and not heading_part(heading, parts) and name.isalpha() and name not in printed)
    return bool(seen) and all(seen)


# ------------------------------------------------------------ the clue lines

def heading_way(heading):
    """"across" or "down" where a list's heading says just one of them, else None."""
    said = {way.lower() for way in re.findall(r"\b(?:across|down)\b", heading or "", re.IGNORECASE)}
    return said.pop() if len(said) == 1 else None


def line_keys(items):
    """[(a line's name, its direction)], None for a line whose name and heading are those of no light: a letter says its own
    direction, and a number takes that of the heading it stands under."""
    out, way = [], None
    for item in items:
        if "heading" in item:
            way = heading_way(item["heading"])
        name = item.get("label") or ""
        if name.isalpha() and (name.isupper() or name.islower()):
            out.append((name, "across" if name.isupper() else "down"))
        else:
            out.append((name, way) if name.isdigit() and way else None)
    return out


def named_lights(puzzle, lights):
    """{(name, direction): [first (y, x)]} of the lights the page prints a name for, in the parts' order. A light through two
    parts is the one of its name."""
    out = defaultdict(list)
    order = {p["name"]: k for k, p in enumerate(puzzle["numberedParts"])}
    for (_, way), cells in sorted(lights.items(), key=lambda kv: (order[(over(puzzle, kv[1]) or puzzle["numberedParts"])[0]["name"]], kv[1][0])):
        part = over(puzzle, cells)
        if part and part[0].get("prints") not in NAMELESS and (name := own_name(puzzle["squareLabels"][cells[0][0]][cells[0][1]], way)):
            out[name, way].append(cells[0])
    return dict(out)


def ordered_lists(puzzle):
    """[(part, way, [k of its clue lines, from 1], [its lights that way, in the diagram's order])] of the parts that say
    `clued: "in order"`: a list's heading names the part and the way, and its lines are of some of those lights, in their order."""
    parts, out, now = [p for p in puzzle.get("numberedParts") or () if "clued" in p], [], None
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        if "heading" in item:
            part, way = heading_part(item["heading"], puzzle["numberedParts"]), heading_way(item["heading"])
            now = None
            if part in parts and way:
                lit = sorted((e for e in puzzle["entries"] if e["direction"] == way and holds(part, e["position"]["y"], e["position"]["x"])),
                             key=lambda e: (e["position"]["y"], e["position"]["x"]))
                now = (part, way, [], lit)
                out.append(now)
        if now and not item.get("noAnswer") and not item.get("notEntered"):
            now[2].append(k)
    return out


#: A preamble whose parts each have a keyword that no light holds, with a clue to it apart from the lists (Listener 2949).
KEYWORDS = re.compile(r"\bby\s.adding.\sthe\sappropriate\skeyword\b[^.]*\..*\bThe\skeywords\sare\sclued\sseparately\b", re.DOTALL)


def keyword_lines(items, parts, preamble):
    """How many of the clue lines `items`, the first ones, clue the parts' keywords: one for each part, under its name and under a heading that
    names no part, where the preamble says so (KEYWORDS). Else 0."""
    first = items[:len(parts)]
    return len(parts) if KEYWORDS.search(preamble or "") and [item.get("label") for item in first] == [p["name"] for p in parts] \
        and "heading" in first[0] and not heading_part(first[0]["heading"], parts) and not any("heading" in item for item in first[1:]) else 0


def keywords_apart(puzzle):
    """Whether the puzzle's `notEntered` lines are its parts' keywords (keyword_lines), and no others."""
    items = puzzle.get("offGrid") or []
    n = keyword_lines(items, puzzle.get("numberedParts") or [], puzzle.get("preamble"))
    return n > 0 and [k for k, item in enumerate(items) if item.get("notEntered")] == list(range(n))


def order_faults(puzzle, named):
    """What is wrong with the lists of the parts that are `clued` in order (ordered_lists): a list with more lines than lights, or
    two for one way of a part; a part with none; and a line answered at two lights, or lines answered (`named`, groups.line_lights) out of order."""
    lists, out = ordered_lists(puzzle), []
    many = Counter((part["name"], way) for part, way, *_ in lists)
    out += [f"two lists of {name} {way}" for (name, way), n in many.items() if n > 1]
    out += [f"the part {p['name']!r} is clued in order, and no list names it and its way" for p in puzzle.get("numberedParts") or ()
            if "clued" in p and not any(name == p["name"] for name, _ in many)]
    for part, way, lines, lit in lists:
        if len(lines) > len(lit):
            out.append(f"{len(lines)} clues for the {len(lit)} lights of {part['name']} {way}")
            continue
        out += [f"clue line {k} is answered at {' and '.join(e['label'] for e in named[k])}, and is for one light"
                for k in lines if len(named.get(k, ())) > 1]
        place = {(e["number"], e["direction"]): n for n, e in enumerate(lit)}
        at = [place[key] for k in lines for e in named.get(k, ())[:1] if (key := (e["number"], e["direction"])) in place]
        if at != sorted(set(at)):
            out.append(f"the clues of {part['name']} {way} are not in the order of the lights they are answered at")
    return out


def unplaced_lists(puzzle, items):
    """[(part, way, [k of its lines, from 1])] of the lists of clue lines `items` whose heading names a part that prints
    numbers, and a way, and whose lines have a capital each and no number: each is for a light of that part and way. A letter
    that a square of the part prints is that light's name, and a list with one is none of these."""
    parts, lists = puzzle["numberedParts"], []

    def lettered(part, item):
        name = item.get("label") or ""
        return (re.fullmatch("[A-Z]", name) and not item.get("noAnswer") and not item.get("notEntered")
                and not any(name in (said or "").split() for y, row in enumerate(puzzle["squareLabels"])
                            for x, said in enumerate(row) if holds(part, y, x)))
    for k, item in enumerate(items, 1):
        if "heading" in item:
            lists.append((heading_part(item["heading"], parts), heading_way(item["heading"]), []))
        if lists:
            lists[-1][2].append(k)
    return [(part, way, ks) for part, way, ks in lists if part and way and not {"prints", "clued"} & set(part)
            and all(lettered(part, items[k - 1]) for k in ks)]


def choices(puzzle, lights):
    """{k: [entry]} of each clue line k (`offGrid`, from 1) named as some light is: the lights it may be for, one in each part
    that has the name. Which, or which of its answers is whose, is the solver's to find. The nth line of an ordered list
    (ordered_lists) may be for any light that leaves enough before it and after it for the rest, and a lettered line of a part
    that prints numbers (unplaced_lists) for any of its length that way."""
    at = {(e["direction"], (e["position"]["y"], e["position"]["x"])): e for e in puzzle.get("entries") or []}
    named = named_lights(puzzle, lights)
    out = {}
    for k, key in enumerate(line_keys(puzzle.get("offGrid") or []), 1):
        if key and (found := [e for start in named.get(key, ()) if (e := at.get((key[1], start)))]):
            out[k] = found
    for _, _, lines, lit in ordered_lists(puzzle):
        out.update({k: lit[n:n + len(lit) - len(lines) + 1] for n, k in enumerate(lines)})
    items = puzzle.get("offGrid") or []
    for part, way, lines in unplaced_lists(puzzle, items):
        lit = [e for (to, start), e in sorted(at.items()) if to == way and holds(part, *start) and "lines" in (e.get("clue") or {})]
        out.update({k: [e for e in lit if e["length"] == sum(enumeration.counts(items[k - 1]["clue"].get("enumeration") or ""))] for k in lines})
    return out


def along_open(puzzle, answer, way=None):
    """Whether `answer` reads along a row or a column (`way` "across" or "down", None either) of a part whose bars are the
    solver's to find. Such a part's entries are its rows and columns, whole."""
    return bool(answer) and any(
        answer in (e.get("solution") or "") for e in puzzle["entries"] if way in (None, e["direction"])
        and any(holds(p, e["position"]["y"], e["position"]["x"]) for p in open_parts(puzzle)))


def line_faults(puzzle, lights, named):
    """What is wrong with the clue lines of a grid in parts: a line is answered at lights that have its name (`named`, {line:
    [entry]}, groups.line_lights), and the lines of one name give no more answers than there are lights of it, with one more
    for each part whose bars are left out. A line of a lettered list (unplaced_lists) is for one light, and no other is for it."""
    may, items, out = choices(puzzle, lights), puzzle.get("offGrid") or [], []
    keys, spare, total, listed = line_keys(items), len(open_parts(puzzle)), Counter(), {k for *_, ks, _ in ordered_lists(puzzle) for k in ks}
    unplaced = [k for *_, ks in unplaced_lists(puzzle, items) for k in ks]
    listed.update(unplaced)
    out += [f"clue line {k} is answered at {' and '.join(e['label'] for e in named[k])}, and is for one light"
            for k in unplaced if len(named.get(k, ())) > 1]
    at = Counter(e["label"] for k in unplaced for e in named.get(k, ()))
    out += [f"{n} lettered clue lines are answered at {label}" for label, n in at.items() if n > 1]
    for k, item in enumerate(items, 1):
        if k not in may or item.get("noAnswer") or item.get("notEntered"):
            continue
        if k not in listed:
            total[keys[k - 1]] += item.get("answers", 1)
        off = [e["label"] for e in named.get(k, ()) if e not in may[k]]
        if off:
            out.append(f"clue line {k} [{item.get('label', '')}] is answered at {', '.join(off)}, which it does not name")
    room = {keys[k - 1]: len(found) + spare for k, found in may.items() if k not in listed}
    return out + order_faults(puzzle, named) + [f"the lines [{name}] {way} give {n} answers for {room[name, way]} lights"
                  for (name, way), n in total.items() if n > room[name, way]]


# ------------------------------------------------------------ the layers of a solid

def solid(puzzle):
    """(columns, rows, layers, {square (x, y) of the grid: its (column, row, layer)}) of parts that are a solid's layers."""
    parts = puzzle["numberedParts"]
    cols, rows = parts[0]["cols"], parts[0]["rows"]
    return cols, rows, len(parts), {(p["x"] + x, p["y"] + y): (x, y, z) for z, p in enumerate(parts)
                                    for y in range(rows) for x in range(cols)}
