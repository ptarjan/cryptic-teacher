#!/usr/bin/env python3
"""A field backfill the model answered "nothing to change", remembered so it is not asked again.

    python3 tools/asked_nothing.py record <field> <id> [<id> ...]   # the run changed nothing on these
    python3 tools/asked_nothing.py filter <field> <id> [<id> ...]   # the ids not held, one per line
    python3 tools/asked_nothing.py held <field> <id>                # exit 0 when held
    python3 tools/asked_nothing.py clear <field> [<id> ...]         # ask again (all of the field's when no id)

Owner 12-10: "Make sure the burn is not wasteful at all ... it should only spend when it provides value."
A field backfill (explanation.definitionFit, indicators.note, features, ...) lists a puzzle while a clue lacks
the field. A clue that has nothing to hold the field (independent-12429's one clue for `features`) is answered
"nothing to change" every time, the list still names it, and the burn asked again at every start: five paid runs
that day for one clue, the same answer each. Now the answer is recorded against what the model was asked:
the puzzle's file as it stands (its clues, answers and our hints) and the rules the run was held to (the
annotate prompts and the checker's code). The id is left out of the field's list while both still match; a
changed puzzle or a changed rule makes it due again by itself, with no clear and no timer, as a failed_inputs
record is. A failed or cut-off run is never recorded (it says nothing about the puzzle).

The ledger is untracked, in the main checkout beside .failed_inputs.json, because the burn's tree is reset
to origin/master at every start (tools/nightly_worktree.sh).
"""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
LEDGER = Path(os.environ.get("ASKED_NOTHING_FILE")
              or Path(os.environ.get("CT_MAIN_CHECKOUT") or ROOT) / ".asked_nothing.json")
# The text a backfill run is held to, besides the checker's code (failed_inputs._module_version).
RULE_FILES = ("annotate_prompt.md", "annotate_bag_prompt.md")
RULE_MODULES = ("validate_annotations", "annotate_check", "apply_annotations")


def rules_version():
    """A hash of what a run is held to: the prompts and the checker's code with every module it imports."""
    import failed_inputs
    h = hashlib.sha256()
    for name in RULE_FILES:
        try:
            h.update(name.encode() + b"\0" + (TOOLS / name).read_bytes())
        except OSError:
            h.update(name.encode() + b"\0-")
    for mod in RULE_MODULES:
        h.update(f"{mod}:{failed_inputs._module_version(mod)}\n".encode())
    return h.hexdigest()[:16]


def puzzle_hash(pid):
    """A hash of the puzzle's file as it stands, or None when this tree has none."""
    import puzzle_paths
    path = puzzle_paths.find(pid)
    if path is None:
        return None
    try:
        return hashlib.sha256(Path(path).read_bytes()).hexdigest()[:16]
    except OSError:
        return None


def load():
    try:
        data = json.loads(LEDGER.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def save(data):
    LEDGER.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=LEDGER.parent, prefix=LEDGER.name + ".")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, sort_keys=True)
    os.replace(tmp, LEDGER)


def key(field, pid):
    return f"{field}/{pid}"


def is_held(data, field, pid, rules=None, phash=None):
    """Whether <pid> was asked <field> and answered "nothing to change", its puzzle and the rules unchanged since."""
    rec = data.get(key(field, pid))
    if not rec:
        return False
    return rec.get("puzzle") == (phash or puzzle_hash(pid)) and rec.get("rules") == (rules or rules_version())


def record(field, ids):
    data = load()
    rules = rules_version()
    now = datetime.now(UTC).isoformat(timespec="seconds")
    n = 0
    for pid in ids:
        ph = puzzle_hash(pid)
        if ph is None:
            continue
        data[key(field, pid)] = {"puzzle": ph, "rules": rules, "at": now}
        n += 1
    if n:
        save(data)
    return n


def unheld(field, ids):
    """The ids to ask: every one with no record, or whose puzzle or rules have changed since."""
    data = load()
    if not any(key(field, pid) in data for pid in ids):
        return list(ids)       # nothing recorded for any of them: no hashing at all
    rules = rules_version()
    return [pid for pid in ids if not is_held(data, field, pid, rules)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("op", choices=("record", "filter", "held", "clear"))
    ap.add_argument("field")
    ap.add_argument("ids", nargs="*")
    args = ap.parse_args(argv)
    if args.op == "record":
        print(record(args.field, args.ids))
    elif args.op == "filter":
        for pid in unheld(args.field, args.ids):
            print(pid)
    elif args.op == "held":
        return 0 if args.ids and is_held(load(), args.field, args.ids[0]) else 1
    else:
        data = load()
        for k in [k for k in data if k.startswith(args.field + "/") and (not args.ids or k.split("/", 1)[1] in args.ids)]:
            del data[k]
        save(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
