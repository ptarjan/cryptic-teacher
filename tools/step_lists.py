"""The pages whose clues are the steps of one numbered list (`steps`; Listener 188, "Gradatim II"): a reference table sends each
light to a step, "9. Step 25", and the steps, printed below it, name the lights they hold among words that lead from one to the next.

The puzzle keeps each clue as "Step 25" and the list once: {"list": the steps in order, from 1, "marks": {"*": what the footnote
says of a step it stands before}, "notes": [{"steps": [9], "text": the note}], "ditto": the lights whose row of the table has a
ditto mark for the word "Step"}. `faults` holds the two to each other: the step a light is sent to names that light."""
import re

import groups

CLUE = re.compile(r"Step (\d+)")
#: The lights a step names, "9-11 Across" or "40 Back-39 Across": one read "Back" is an across light, and "Up" a down one.
NAMED = re.compile(r"(\d+(?:-\d+)*) (Across|Back|Down|Up)\b")
WAY = {"Across": "across", "Back": "across", "Down": "down", "Up": "down"}
MARKED = re.compile(r"[*†‡§¶]+")


def named(step):
    """The ids of the lights the text `step` names."""
    return [f"{n}-{WAY[way]}" for numbers, way in NAMED.findall(step) for n in numbers.split("-")]


def faults(puzzle):
    """What is wrong with the `steps` of a puzzle: every clue is one of the steps, which names its light; no step names a light the
    grid has not; each mark before a step is one the footnote explains, and each it explains is used; a note is of steps in the
    list; and a ditto mark is under another row of its list."""
    if "steps" not in puzzle:
        return []
    steps, entries = puzzle["steps"], puzzle.get("entries") or []
    listed, ids, out, rows = steps["list"], {groups.entry_id(e) for e in entries}, [], []
    for e in entries:
        light, text = groups.entry_id(e), (e.get("clue") or {}).get("text") or ""
        if groups.is_pointer(text):
            continue
        rows.append(light)    # a row of the table, whether or not its clue reads
        if not (m := CLUE.fullmatch(text)) or not 1 <= int(m[1]) <= len(listed):
            out.append(f"steps: the clue of {light} is no step of the list: {text!r}")
            continue
        if missing := sorted({light, *(e.get("group") or ())} - {*named(listed[int(m[1]) - 1])}):
            out.append(f"steps: step {m[1]}, the clue of {light}, does not name {', '.join(missing)}")
    out += [f"steps: step {n} names {light}, no light of the grid"
            for n, step in enumerate(listed, 1) for light in named(step) if light not in ids]
    used = {m[0] for step in listed if (m := MARKED.match(step))}
    if used != {*steps.get("marks", {})}:
        out.append(f"steps: marks before steps {sorted(used)}, and the footnote's {sorted(steps.get('marks', {}))}")
    out += [f"steps: a note on step {n}, which is not in the list"
            for note in steps.get("notes", ()) for n in note["steps"] if not 1 <= n <= len(listed)]
    first = {light.split("-")[1]: light for light in reversed(rows)}
    return out + [f"steps: a ditto mark at {light}, which has no row of the table above it" for light in steps.get("ditto", ())
                  if light not in rows or light in first.values()]


def lines(steps):
    """The list as plain lines, as the page prints it: the steps by number, the footnote, the notes."""
    return [*(f"{n}. {step}" for n, step in enumerate(steps["list"], 1)), *(f"{mark} {said}" for mark, said in steps.get("marks", {}).items()),
            *(f"Note on {', '.join(map(str, note['steps']))}: {note['text']}" for note in steps.get("notes", ()))]
