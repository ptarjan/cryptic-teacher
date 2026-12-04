"""What a puzzle's preamble lets its clues leave out, read once and kept on the puzzle.

A themed puzzle's preamble may say that some clues have no definition, that it signs an anagram
no clue word does, that the wordplay drops a letter, or that it builds the altered form entered.
Each such statement is one item of the puzzle's `preambleGrants`:

    {"grants": ["noDefinition"], "clues": ["across"], "count": 7, "words": "Seven across ..."}

`words` is the preamble's own phrase, verbatim (problems() refuses any other). `clues` names the
clues it covers (an entry id, "across" or "down"; absent: any clue) and `count` the most of them
it can cover, for a preamble that counts its clues and does not say which. Every other clue keeps
the strict rules. `[]` is a preamble that was read and grants nothing; no key is one not read yet,
which grants nothing either.

The readings are made apart from the hints: tools/read_preamble.py asks a run of its own before
the first hint is written, apply_annotations refuses the key in a run's answers, and
validate_committed.check_hand_filed_unchanged refuses a run that edits it. They stay on the puzzle,
not in a table of their own, so one new reading remakes that puzzle's cached rows and no other's.
"""

#: What can be granted besides a wordplay op (tools/wordplay.py), whose name means "this op needs
#: no indicator of its own".
NO_DEFINITION, LETTER_STEP, BUILDS_ENTRY = "noDefinition", "letterStep", "buildsEntry"

GROUPS = ("across", "down")


def _eid(entry):
    return f"{entry.get('number')}-{entry.get('direction')}"


def unread(puzzle):
    """Whether the puzzle prints a preamble nobody has read for grants."""
    return bool(puzzle.get("preamble")) and "preambleGrants" not in puzzle


def covers(grant, eid):
    clues = grant.get("clues")
    return clues is None or eid in clues or eid.rpartition("-")[2] in clues


def of_entry(puzzle, eid):
    """The grants that reach the clue `eid` ("7-down")."""
    return [g for g in (puzzle or {}).get("preambleGrants") or [] if covers(g, eid)]


def allows(puzzle, kind, eid):
    return any(kind in g["grants"] for g in of_entry(puzzle, eid))


def _device_kinds(node, granted_ops):
    """The grants a wordplay tree's preamble-signed ops draw on."""
    if not isinstance(node, dict):
        return
    if node.get("op") and node.get("device"):
        yield node["op"] if node["op"] in granted_ops else LETTER_STEP
    for part in node.get("parts") or []:
        yield from _device_kinds(part, granted_ops)


def used(puzzle, entry):
    """The grants `entry`'s stored hint and alteration draw on."""
    ann = entry.get("annotation") or {}
    ops = {k for g in of_entry(puzzle, _eid(entry)) for k in g["grants"]}
    out = set(_device_kinds(ann.get("wordplay"), ops))
    if ann.get("definedByPreamble") is True:
        out.add(NO_DEFINITION)
    if (entry.get("alteration") or {}).get("builds") == "entered":
        out.add(BUILDS_ENTRY)
    return out


def _uncovered(ids, grants):
    """How many of `ids` are left when each grant takes at most its `count`: a matching, since two
    grants can reach one clue."""
    slots = [g.get("count", len(ids)) for g in grants]
    held = [[] for _ in grants]

    def place(eid, seen):
        for i, g in enumerate(grants):
            if i in seen or not covers(g, eid):
                continue
            seen.add(i)
            if len(held[i]) < slots[i]:
                held[i].append(eid)
                return True
            for other in list(held[i]):
                if place(other, seen):
                    held[i].remove(other)
                    held[i].append(eid)
                    return True
        return False

    return sum(not place(eid, set()) for eid in ids)


def over_count(puzzle):
    """over() for the stored hints of `puzzle`. A clue no grant reaches is its own check's business."""
    by_kind = {}
    if any("count" in g for g in puzzle.get("preambleGrants") or []):
        for e in puzzle.get("entries") or []:
            for kind in used(puzzle, e):
                if allows(puzzle, kind, _eid(e)):
                    by_kind.setdefault(kind, []).append(_eid(e))
    return over(puzzle, by_kind)


def over(puzzle, by_kind):
    """Problems: more clues ({grant: [entry id]}) draw on a grant than the preamble counts."""
    out = []
    for kind, ids in sorted(by_kind.items()):
        mine = [g for g in puzzle.get("preambleGrants") or [] if kind in g["grants"]]
        extra = _uncovered(ids, mine)
        if extra:
            out.append(f"{len(ids)} clues use the preamble's {kind} ({', '.join(ids)}), {extra} more than it "
                       f"allows: {' / '.join(repr(g['words']) for g in mine)}")
    return out


def problems(puzzle):
    """What is wrong with the reading itself: words the preamble does not print, a clue the puzzle
    does not have, grants with no preamble."""
    grants = puzzle.get("preambleGrants")
    if grants is None:
        return []
    preamble = " ".join(str(puzzle.get("preamble") or "").split())
    if not preamble:
        return ["preambleGrants, but the puzzle has no preamble"]
    ids = {_eid(e) for e in puzzle.get("entries") or []}
    out = []
    for g in grants:
        words = " ".join(str(g.get("words") or "").split())
        if len(words) < 8 or words not in preamble:
            out.append(f"preambleGrants: {g.get('words')!r} is not words of the preamble; quote it verbatim")
        out += [f"preambleGrants: {c} is no clue of this puzzle"
                for c in g.get("clues") or [] if c not in ids and c not in GROUPS]
        if "letters" in g and LETTER_STEP not in g["grants"]:
            out.append("preambleGrants: `letters` says which letters a letterStep moves, and this grants none")
    return out
