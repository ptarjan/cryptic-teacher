"""A workflow's text with its local composite actions opened up: after each step that says
`uses: ./.github/actions/<name>` come the action's own steps, the step's inputs filled in,
so a test of what a workflow does looks inside the actions it calls. An action's step whose
`if` asks for another value of an input (`inputs.x == 'v'`) is left out."""
import re
from pathlib import Path

import yaml

REPO = Path(__file__).resolve().parent.parent
USES = re.compile(r"(?m)^( *)(- )?uses: \./\.github/actions/([\w-]+)[ \t]*(?:#.*)?$")


def _word(value):
    return {True: "true", False: "false"}.get(value, str(value)) if isinstance(value, bool) else str(value)


def action_steps(name, given):
    """The text of composite action `name`'s steps as a call with the inputs `given` runs them."""
    text = (REPO / ".github" / "actions" / name / "action.yml").read_text(encoding="utf-8")
    spec = yaml.safe_load(text)
    if spec["runs"]["using"] != "composite":
        return ""
    known = spec.get("inputs", {})
    unknown = sorted(set(given) - set(known))
    missing = sorted(k for k, v in known.items() if v.get("required") and "default" not in v and k not in given)
    if unknown or missing:
        raise ValueError(f"{name}: unknown inputs {unknown}, missing inputs {missing}")
    values = {k: _word(v.get("default", "")) for k, v in known.items()}
    values.update({k: _word(v) for k, v in given.items()})
    kept = []
    for step in re.split(r"(?m)^(?=    - )", text.split("\n  steps:\n", 1)[1]):
        asks = re.findall(r"(?m)^ +(?:- )?if:.*", step)
        if any(values[k] != v for line in asks for k, v in re.findall(r"inputs\.([\w-]+) == '([^']*)'", line)):
            continue
        kept.append(re.sub(r"\$\{\{ inputs\.([\w-]+) \}\}", lambda m: values[m[1]].rstrip("\n"), step))
    return "".join(kept)


def _call(text, at):
    """(start, end) of the step of `text` whose `uses` line starts at `at.start()`."""
    dash = len(at[1]) if at[2] else len(at[1]) - 2
    opener = re.compile(rf"(?m)^ {{{dash}}}- ")
    start = at.start() if at[2] else [m.start() for m in opener.finditer(text, 0, at.start())][-1]
    after = re.compile(rf"(?m)^ {{0,{dash}}}\S").search(text, at.end())
    return start, after.start() if after else len(text)


def expanded(name):
    """.github/workflows/<name> with every local action's steps written out after its call."""
    text = (REPO / ".github" / "workflows" / name).read_text(encoding="utf-8")
    inserts = []
    for at in USES.finditer(text):
        start, end = _call(text, at)
        # The step's block alone: its anchors are dropped and an alias of another step's value reads as empty.
        block = re.sub(r"(?<=[-:] )&[\w-]+", "", text[start:end])
        step = yaml.safe_load(re.sub(r"(?<=: )\*[\w-]+", "''", block))[0]
        inserts.append((end, action_steps(at[3], step.get("with", {}))))
    for end, steps in reversed(inserts):
        text = text[:end] + steps + text[end:]
    return text
