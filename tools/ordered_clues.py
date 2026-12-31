"""A page whose diagram has no numbers and whose clues have none: its preamble says that they stand in the conventional order and that no numbers
need be shown (Listener 3280, "Symphony in C"). A typist types those clues as <id>.loose, under "# ACROSS" and "# DOWN", with no <id>.txt.
A clue's place in its list is its light, once the bars are known, which such a page leaves to the solver: so the grid is one settled by its
evidence, most often the solution printed three weeks later (a --grids line, tools/settled_grid.py)."""
import os
import re

import settled_grid

IN_ORDER = re.compile(r"\bin the (?:conventional|normal|usual) order\b", re.IGNORECASE)
NO_NUMBERS = re.compile(r"\bno numbers need be shown\b", re.IGNORECASE)


def lists(text):
    """{"A": the clues under ACROSS, "D": those under DOWN} of a .loose text that is just those two lists, else None."""
    out, way = {}, None
    for line in filter(None, map(str.strip, text.splitlines())):
        if line[0] == "#":
            way = line.lstrip("# ").upper()[:1] if line.lstrip("# ").upper() in ("ACROSS", "DOWN") else None
            if way is None or way in out:
                return None
            out[way] = []
        elif way is None or not (m := re.match(r"- (?!<|\[)(.*\S)", line)):
            return None
        else:
            out[way].append(m[1])
    return out if out.keys() == {"A", "D"} and all(out.values()) else None


def numbered(text, preamble, rows):
    """(the "A 1 clue" lines of the .loose `text`, None) on the settled grid `rows`, (None, why), or (None, None) where the page says no such thing."""
    typed = lists(text)
    if not (typed and IN_ORDER.search(preamble) and NO_NUMBERS.search(preamble)):
        return None, None
    if not rows:
        return None, "held: clues with no number, in order, on a page with no bars: they want a settled grid (--grids)"
    lights = settled_grid.lights_named(rows, {}) if settled_grid.sound(rows) else None
    if not lights:
        return None, "held: the settled grid is not the rows of a .grid file"
    out = []
    for way, name in (("A", "across"), ("D", "down")):
        at = sorted(int(k.split("-")[0]) for k in lights if k.endswith(f"-{name}"))
        if len(at) != len(typed[way]):
            return None, f"gate: {len(typed[way])} {name} clues in order, and the settled grid has {len(at)} {name} lights"
        out += [f"{way} {n} {clue}" for n, clue in zip(at, typed[way], strict=True)]
    return "\n".join(out) + "\n", None


def readings(folder, settled, note_of, into):
    """(the --readings `folder`, or `into` where any page of it is such a one: the same files, and that page's clues numbered; {id: why} of the
    pages refused). `settled`: {id: its --grids line}; `note_of`: what reads a .note.txt."""
    made, refused = {}, {}
    readers = [d for d in sorted(folder.iterdir()) if d.is_dir()]
    for path in (p for d in readers for p in sorted(d.glob("*.loose")) if not p.with_suffix(".txt").exists()):
        preamble = note_of(path.with_name(f"{path.stem}.note.txt")).get("preamble") or ""
        text, why = numbered(path.read_text(encoding="utf-8"), preamble, (settled.get(path.stem) or {}).get("rows"))
        if why:
            refused[path.stem] = f"{why} ({path.parent.name})"
        elif text:
            made[path] = text
    made = {path: text for path, text in made.items() if path.stem not in refused}
    if not made:
        return folder, refused
    for d in readers:
        (into / d.name).mkdir(parents=True, exist_ok=True)
        for path in d.iterdir():
            if path not in made:
                os.symlink(path.resolve(), into / d.name / path.name)
            else:
                (into / d.name / f"{path.stem}.txt").write_text(made[path], encoding="utf-8")
    return into, refused
