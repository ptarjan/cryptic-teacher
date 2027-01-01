"""The pages whose clues are the steps of one numbered list (`steps`; Listener 188, "Gradatim II"): a reference table sends each
light to a step, "9. Step 25", and the steps, printed below it, name the lights they hold among words that lead from one to the next.

The puzzle keeps each clue as "Step 25" and the list once: {"list": the steps in order, from 1, "marks": {"*": what the footnote
says of a step it stands before}, "notes": [{"steps": [9], "text": the note}], "ditto": the lights whose row of the table has a
ditto mark for the word "Step"}. `faults` holds the two to each other: the step a light is sent to names that light.

A page may print the steps and no table (`"table": false`; Listeners 338 and 403, "Gradatim" IV and V: "Competitors will find it an
advantage to make a cross-reference table"). The clue of a light is then ours, the steps that name it (`sent`): "Step 9", "Steps 3 and 4".
`numbers` is the number the page prints at a step where that is not its place in the list: the first step printed again at the end
under its 1, or a misprint."""
import re

import groups

CLUE = re.compile(r"Step (\d+)")
#: The lights a step names, "9-11 Across" or "40 Back-39 Across": one read "Back" is an across light, and "Up" a down one.
NAMED = re.compile(r"(\d+(?:-\d+)*) (Across|Back|Down|Up)\b")
WAY = {"Across": "across", "Back": "across", "Down": "down", "Up": "down"}
#: The same where the page prints no table: "9-11A", "32U-27A", "38 U-s", "35-D-er", B for Back.
LETTERED = re.compile(r"(\d+(?:-\d+)*)(?:-| )?([ABDU])\b")
MARKED = re.compile(r"[*†‡§¶]+")


def named(step, table=True):
    """The ids of the lights the text `step` names, by a letter where the page has no `table`."""
    ways = WAY if table else {way[0]: d for way, d in WAY.items()}
    return [f"{n}-{ways[way]}" for numbers, way in (NAMED if table else LETTERED).findall(step) for n in numbers.split("-")]


def sent(steps):
    """{light: its clue} of a page that prints no table: the steps that name it, by the numbers the page prints them under, but a
    misprinted one by its place."""
    numbers, at = steps.get("numbers", {}), {}
    for n, step in enumerate(steps["list"], 1):
        n = numbers[str(n)] if numbers.get(str(n), n) < n else n    # a step printed again keeps its first number
        for light in named(step, False):
            if n not in at.setdefault(light, []):
                at[light].append(n)
    return {light: f"Step {ns[0]}" if len(ns) == 1 else f"Steps {', '.join(map(str, ns[:-1]))} and {ns[-1]}" for light, ns in at.items()}


def untabled_faults(steps, entries):
    """What is wrong with `steps` the page prints no table for: each clued light's clue is the steps that name it, a light no step
    names has none, no step names a light the grid has not; and a number that is not a step's place is its first printing's, whose
    words it repeats, or a misprint later than any step."""
    ours, out = sent(steps), []
    texts = {groups.entry_id(e): (e.get("clue") or {}).get("text") or "" for e in entries}
    out += [f"steps: the clue of {light} is {text!r}, and the steps that name it make it {ours.get(light, '')!r}"
            for light, text in texts.items() if text != ours.get(light, "")]
    out += [f"steps: a step names {light}, no light of the grid" for light in ours if light not in texts]
    listed = steps["list"]
    for at, n in steps.get("numbers", {}).items():
        if not at.isdecimal() or not 0 < int(at) <= len(listed) or n == int(at) or n < int(at) and listed[n - 1] != listed[int(at) - 1] or int(at) < n <= len(listed):
            out.append(f"steps: number {n} at step {at} is neither an earlier step's, printed again, nor a misprint past the last")
    if odd := sorted({"ditto", "marks"} & set(steps)):
        out.append(f"steps: {odd[0]} with no table")
    return out


def faults(puzzle):
    """What is wrong with the `steps` of a puzzle: every clue is one of the steps, which names its light; no step names a light the
    grid has not; each mark before a step is one the footnote explains, and each it explains is used; a note is of steps in the
    list; and a ditto mark is under another row of its list."""
    if "steps" not in puzzle:
        return []
    steps, entries = puzzle["steps"], puzzle.get("entries") or []
    if steps.get("table") is False:
        return untabled_faults(steps, entries)
    if "numbers" in steps:
        return ["steps: `numbers` is of a page with no table"]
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
    numbers = steps.get("numbers", {})
    return [*(f"{numbers.get(str(n), n)}. {step}" for n, step in enumerate(steps["list"], 1)), *(f"{mark} {said}" for mark, said in steps.get("marks", {}).items()),
            *(f"Note on {', '.join(map(str, note['steps']))}: {note['text']}" for note in steps.get("notes", ()))]
