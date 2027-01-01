"""File a typed page whose every numbered clue is two, side by side, for two lights a half-turn apart, in either order
(Listener 3197): "1 (1, 42) <both clues> (4;4)". Which clue is whose is the solver's to find, so each line has `answers: 2` and the
two lights as its `among`, and the lights name no line.

Its lettered clues, typed in the .loose, are for no light: the page prints their letters along one row, which is a light with no clue
and no number, and each answer goes in jumbled, down the squares centred on its letter (tools/line_squares.py).

And a page in three groups, two of them for lights that mirror each other left and right, whose sides are the solver's to find
(Listener 3577, sides_puzzle)."""
import re

import enumeration
import groups
import line_squares
import unclued_counts
from grid_lights import light_cells

SAYS = re.compile(r"\bclue\s+is\s+really\s+two\s+clues\s+side\s+by\s+side\b[^.]*\bsymmetrically\s+opposite\b", re.IGNORECASE)
EITHER = re.compile(r"\beither\s+answer\s+may\s+be\s+clued\s+first\b", re.IGNORECASE)
#: "all of seven letters", the size of a lettered clue's answer, and where it goes.
SIZE = re.compile(r"\blettered\s+clues\s+are\s+all\s+of\s+(\w+)\s+letters\b", re.IGNORECASE)
CENTRED = re.compile(r"\bjumbled\s+form\s+vertically\s+in\s+the\s+(\w+)\s+consecutive\s+squares\s+of\s+which\s+the\s+appropriate\s+"
                     r"lettered\s+square\s+is\s+the\s+central\s+one\b", re.IGNORECASE)
LABEL = re.compile(r"\((\d+),\s*(\d+)\)\s*(\S.*)")


#: Every clue two, the number it has being the light of one answer, and the other's left to the solver to find (Listener 3746).
ONE_ACROSS_ONE_DOWN = re.compile(r"\beach\s+clue\s+is\s+(?:actually\s+|really\s+)?two\s+clues\b.*\bone\s+answer\s+is\s+to\s+be\s+entered\s+at\s+"
                                 r"the\s+across\s+number\s+given\s+and\s+the\s+other\s+as\s+an\s+intersecting\s+down\b", re.IGNORECASE)


def crossing_said(preamble):
    """Whether the preamble says each clue is two, one for the across light of its number and one for a down that crosses it."""
    return bool(ONE_ACROSS_ONE_DOWN.search(" ".join(str(preamble or "").split())))


def crossed(puzzle):
    """`puzzle`, its clues all at the across lights and its down lights with none, as such a page's `looseClues`: a line for each across
    light, which names it, with `answers: 2`, and each down naming no line until it is solved. Any other puzzle is given back as it is."""
    entries = puzzle.get("entries") or []
    across, down = ([e for e in entries if e["direction"] == way] for way in ("across", "down"))
    if puzzle.get("looseClues") or puzzle.get("offGrid") or not across or len(across) != len(down) or not crossing_said(puzzle.get("preamble")) \
            or not all((e.get("clue") or {}).get("text") for e in across) or any(e.get("clue") != {"missing": True} for e in down):
        return puzzle
    at = {id(e): k for k, e in enumerate(across, 1)}
    return {**puzzle, "looseClues": True,
            "offGrid": [{"label": str(e["number"]), "answers": 2, "clue": e["clue"]} for e in across],
            "entries": [{**e, "clue": {"lines": [at[id(e)]] if id(e) in at else []}} for e in entries]}


def crossing_faults(puzzle):
    """What is wrong with the lines of a `looseClues` puzzle whose preamble says that (crossing_said): each has `answers: 2` and is named by
    the across light it is labelled with, and by no other light but one down that crosses it, the one its second answer is found to fill."""
    if not puzzle.get("looseClues") or not crossing_said(puzzle.get("preamble")):
        return []
    out, named = [], groups.line_lights(puzzle)
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        lights = named.get(k, [])
        across, down = ([e for e in lights if e["direction"] == way] for way in ("across", "down"))
        if item.get("answers") != 2:
            out.append(f"clue line {k}: the preamble says each clue is two, so it has answers: 2")
        if [str(e["number"]) for e in across] != [item.get("label")]:
            out.append(f"clue line {k}: labelled {item.get('label')!r}, but not named by the across light of that number alone")
        elif len(down) > 1 or any(not set(groups.cells(e)) & set(groups.cells(across[0])) for e in down):
            out.append(f"clue line {k}: its second answer is one down light that crosses {item['label']} across")
    return out


def unfolded(clues, lights):
    """`clues` ({light: (text, count)}, a reader's list) with each clue of two as one for each of its two `lights` ({light: its
    squares}), where its counts are their lengths in one order or the other: which clue is whose is not told."""
    out = {}
    for key, (text, count) in clues.items():
        m, way = LABEL.fullmatch(text or ""), key.split("-")[1]
        pair = [f"{m[1]}-{way}", f"{m[2]}-{way}"] if m else []
        sizes = sorted(sum(enumeration.counts(part)) for part in (count or "").split(";"))
        if pair and pair[0] == key and all(lid in lights and lid not in out for lid in pair) and sizes == sorted(len(lights[lid]) for lid in pair):
            out.update({lid: (m[3], str(len(lights[lid]))) for lid in pair})
        else:
            out[key] = (text, count)
    return out


def lettered(lines, letters, preamble, rows):
    """(the `offGrid` items of the page's lettered clue `lines`, None), or (None, why): each letter of `letters` ({(y, x): letter})
    has one line, whose answer fills the squares the preamble says."""
    if sorted(line.get("label") or "" for line in lines) != sorted(letters.values()):
        return None, f"lettered clues {''.join(line.get('label') or '?' for line in lines)}, and {''.join(sorted(letters.values())) or 'no letters'} seen in the grid"
    if not lines:
        return [], None
    size, centred = SIZE.search(preamble), CENTRED.search(preamble)
    if not size or not centred or size[1].lower() != centred[1].lower() or not (n := unclued_counts.number(size[1])) or not n % 2:
        return None, "the preamble does not say in which squares the lettered answers go"
    at, out = {letter: cell for cell, letter in letters.items()}, []
    for line in lines:
        run = line_squares.along(at[line["label"]], "down", n, n // 2)
        if any(not (0 <= y < len(rows)) or rows[y][x] == "#" for y, x in run) or line.get("noAnswer"):
            return None, f"the clue {line['label']} has no {n} squares round its letter"
        out.append({**line, "cells": line_squares.points(run), "jumbled": True})
    return out, None


def puzzle_of(built, clues, rows, loose, numbers, preamble, marked):
    """(the unsolved puzzle, None) of such a page, or (None, why). `built`: the puzzle of its grid under the grid's own numbers;
    `clues`: {"1-across": clue} as typed; `loose`: its lettered lines; `numbers`: {(y, x): number} as printed; `marked`: the marks two
    readers saw."""
    said = " ".join((preamble or "").split())
    if not SAYS.search(said) or not EITHER.search(said):
        return None, "the preamble does not say each clue is two, in either order"
    letters = {(m["y"], m["x"]): m["text"] for m in marked if m.get("text")}
    at, bare = {}, []
    for (_, way), cells in light_cells(rows).items():
        if cells[0] in numbers:
            at[f"{numbers[cells[0]]}-{way}"] = cells
        else:
            bare.append(cells)
    if stray := set(numbers.values()) - {int(k.split("-")[0]) for k in at}:
        return None, f"printed numbers with no light: {sorted(stray)}"
    if [sorted(cells) for cells in bare] != ([sorted(letters)] if letters else []):
        return None, f"lights with no printed number that are not the lettered squares: {[cells[0] for cells in bare]}"
    high, wide, lines, named = len(rows), len(rows[0]), [], set()
    for key in sorted(clues, key=lambda k: (k.endswith("down"), int(k.split("-")[0]))):
        number, way = key.split("-")
        text, count, pair = clues[key].get("text") or "", clues[key].get("enumeration") or "", clues[key].get("group") or []
        if not pair and (m := LABEL.fullmatch(text)):   # the filer has read the label off as the clue's `group`, or it stands in its words
            text, pair = m[3], [f"{m[1]}-{way}", f"{m[2]}-{way}"]
        if len(pair) != 2 or pair[0] != key or pair[1].split("-")[1] != way:
            return None, f"{key} does not open on its two numbers"
        sizes = [sum(enumeration.counts(part)) for part in count.split(";")]
        if pair[0] == pair[1] or any(lid not in at or lid in named for lid in pair):
            return None, f"{key} names no two free lights: {pair}"
        if {(high - 1 - y, wide - 1 - x) for y, x in at[pair[0]]} != set(at[pair[1]]):
            return None, f"{key} names lights that are not opposite: {pair}"
        if sorted(sizes) != sorted(len(at[lid]) for lid in pair):
            return None, f"{key} counts {sizes} letters for lights of {[len(at[lid]) for lid in pair]}"
        named.update(pair)
        head = {} if any(line["among"][0].endswith(way) for line in lines) else {"heading": way.title()}
        clue = {k: v for k, v in clues[key].items() if k != "group"}
        lines.append({**head, "label": f"{number}, {pair[1].split('-')[0]}", "clue": {**clue, "text": text}, "answers": 2, "among": pair})
    if lost := sorted(set(at) - named):
        return None, f"lights no clue names: {lost}"
    items, why = lettered(loose, letters, said, rows)
    if why:
        return None, why
    kept = []
    for e in built["entries"]:
        if (number := numbers.get((e["position"]["y"], e["position"]["x"]))) is not None:
            kept.append({**e, "number": number, "clue": {"lines": []}})
    kept.sort(key=lambda e: (e["direction"], e["number"]))
    return {**built, "preamble": preamble, "entries": kept, "looseClues": True, "offGrid": [*lines, *items],
            "squareLabels": [[str(numbers.get((y, x), "")) for x in range(wide)] for y in range(high)],
            **({"unclued": [{"cells": line_squares.points(cells)} for cells in bare]} if bare else {})}, None


#: A page whose clues are in three groups, all but the first for two lights that mirror each other, left and right (Listener 3577).
TWO_ANSWERS = re.compile(r"\bgroup\s+(\w)\s+clues\s+lead\s+to\s+two\s+answers\b", re.IGNORECASE)
DOUBLE = re.compile(r"\bgroup\s+(\w)\s+are\s+double\s+clues\b", re.IGNORECASE)
IN_PAIRS = re.compile(r"\bgroup\s+(\w)\s+clues\s+are\s+in\s+pairs\b", re.IGNORECASE)
SIDE = re.compile(r"\bdiscover\s+to\s+which\s+side\s+of\s+the\s+grid\s+each\s+group\s+(\w)\s+and\s+(\w)\s+solution\s+belongs\b", re.IGNORECASE)
GROUP_HEAD = re.compile(r"(across|down)\b.*\bgroup\s+(\w)", re.IGNORECASE)
WORDS_COUNT = re.compile(r"\((\d{1,2}),\s*(?:two|three|four|five|[2-5])\s+words\)\s*\.?$", re.IGNORECASE)   # stays in the clue's words
TITLE_LIGHT = re.compile(r"(\d+)\s*([ad])(?:cross|own)?", re.IGNORECASE)


def sides_said(preamble):
    """{group letter: "two answers", "double" or "pairs"} where the preamble says what each group's clues are and that the side of the
    grid each answer of the last two goes on is the solver's to find; else None."""
    said = " ".join(str(preamble or "").split())
    found = [rule.search(said) for rule in (TWO_ANSWERS, DOUBLE, IN_PAIRS, SIDE)]
    if not all(found):
        return None
    lead, double, pairs, side = found
    kinds = {lead[1].upper(): "two answers", double[1].upper(): "double", pairs[1].upper(): "pairs"}
    return kinds if len(kinds) == 3 and {side[1].upper(), side[2].upper()} == {double[1].upper(), pairs[1].upper()} else None


def sides_puzzle(built, rows, loose, numbers, preamble):
    """(the unsolved puzzle, None) of a page sides_said() knows, or (None, why). `loose`: its clue lines under their printed headings
    ("ACROSS \u2014 GROUP A"). A double clue is a line with `answers: 2` and its label's two lights as its `among`; of a pair, whose label
    the page prints once over both, each is a line with those two as its `among`. A clue that leads to two answers is the line of the
    one light it is labelled with, `answers: 2`: its count is theirs, and the page does not say how they fill the light. A light no
    label names is unclued, and only where the page's title is its name ("5d")."""
    kinds = sides_said(preamble)
    if not kinds:
        return None, "the preamble does not say what each group of clues is and that the sides are the solver's to find"
    at = {f"{numbers[cells[0]]}-{way}": cells for (_, way), cells in light_cells(rows).items() if cells[0] in numbers}
    if len(at) != len(light_cells(rows)) or set(numbers.values()) != {int(k.split("-")[0]) for k in at}:
        return None, "its printed numbers and its lights do not go together"
    wide, lines, own, pairs, way, kind, met = len(rows[0]), [], {}, {}, None, None, []
    last = None
    for line in loose:
        if line.get("heading"):
            m = GROUP_HEAD.match(line["heading"])
            if not m or m[2].upper() not in kinds or m[2].upper() in met:
                return None, f"the heading {line['heading']!r} names no group of its own"
            way, kind, last = m[1].lower(), kinds[m[2].upper()], None
            met.append(m[2].upper())
        label = line.get("label")
        if not kind or label is None and (kind != "pairs" or last is None or len(pairs[last]) != 1):
            return None, f"a clue with no number of its own: {line['clue']['text'][:40]!r}"
        lights = last if label is None else tuple(f"{n.strip()}-{way}" for n in label.split(","))
        name, sizes = label or f"the second at {lights[0]}", enumeration.counts(line["clue"].get("enumeration"))
        if not sizes and (said := WORDS_COUNT.search(line["clue"].get("text") or "")):
            sizes = [int(said[1])]
        if any(lid not in at for lid in lights):
            return None, f"{name} names no light {way}"
        if kind == "two answers":
            if len(lights) != 1 or lights[0] in own or len(sizes) != 2:
                return None, f"{name} is not one light's clue with two answers counted"
            own[lights[0]] = len(lines) + 1
            lines.append({**line, "answers": 2})
            continue
        if len(lights) != 2 or {(y, wide - 1 - x) for y, x in at[lights[0]]} != set(at[lights[1]]) or lights[0] == lights[1]:
            return None, f"{name} names no two lights that mirror each other"
        size = len(at[lights[0]])
        if sizes != [size] * (2 if kind == "double" else 1):
            return None, f"{name} counts {sizes} for lights of {size}"
        if label is not None and lights in pairs:
            return None, f"{name} is printed twice"
        pairs.setdefault(lights, []).append(line)
        last = lights
        lines.append({**line, **({"answers": 2} if kind == "double" else {}), "among": list(lights)})
        if kind == "double":
            pairs[lights].append(line)
    if sorted(met) != sorted(kinds) or any(len(of) != 2 for of in pairs.values()):
        return None, "a group is missing, or a pair has one clue"
    paired = [lid for lights in pairs for lid in lights]
    if twice := {lid for lid in paired if paired.count(lid) > 1 or lid in own}:
        return None, f"lights two labels name: {sorted(twice)}"
    title = TITLE_LIGHT.fullmatch((built.get("name") or "").rsplit(": ", 1)[-1].strip())
    bare = set(at) - set(own) - set(paired)
    if bare - ({f"{title[1]}-{'across' if title[2].lower() == 'a' else 'down'}"} if title else set()):
        return None, f"lights no clue names: {sorted(bare)}"
    kept = []
    for e in built["entries"]:
        number = numbers[e["position"]["y"], e["position"]["x"]]
        lid = f"{number}-{e['direction']}"
        kept.append({**e, "number": number, "clue": {"missing": True} if lid in bare else {"lines": [own[lid]] if lid in own else []}})
    return {**built, "preamble": preamble, "entries": kept, "looseClues": True, "offGrid": lines}, None
