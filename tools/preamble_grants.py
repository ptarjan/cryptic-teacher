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
import re

#: What can be granted besides a wordplay op (tools/wordplay.py), whose name means "this op needs
#: no indicator of its own".
NO_DEFINITION, LETTER_STEP, BUILDS_ENTRY = "noDefinition", "letterStep", "buildsEntry"
#: "Clues to the pairs of across answers have been run together": one entry's printed text holds its partner's clue too.
PARTNER_CLUE = "partnerClue"

GROUPS = ("across", "down")

#: Preambles that say clues were run together (cryptic-21783: "clues to the pairs of across answers have been run together"):
#: read again for `partnerClue` by tools/read_preamble.py --again, though an earlier reading granted nothing.
RUN_TOGETHER = re.compile(r"\brun[- ]together\b|\bruns? together\b", re.I)


def wants_partner(puzzle):
    """Whether the puzzle's preamble says clues are run together and its reading does not yet grant partnerClue."""
    return bool(RUN_TOGETHER.search(str(puzzle.get("preamble") or ""))) and "preambleGrants" in puzzle \
        and not any(PARTNER_CLUE in g["grants"] for g in puzzle["preambleGrants"])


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


def partner_spans(puzzle, eid):
    """[(at, text)] in clue `eid`'s printed text that a run-together partner files: when the puzzle grants `partnerClue`
    for `eid`, the definitions, indicators and leaves of every entry whose `wordplaySource` is `eid`, each kept only
    where the clue prints those very letters there. These words are the partner's, so they are no link words of
    this clue; any other stray word of it stays a link word."""
    if not allows(puzzle, PARTNER_CLUE, eid):
        return []
    clue = next(((e.get("clue") or {}).get("text") or "" for e in puzzle.get("entries") or [] if _eid(e) == eid), "")
    flat = "".join(ch for ch in clue.lower() if ch.isalnum())

    def key(s):
        return "".join(ch for ch in str(s).lower() if ch.isalnum())
    out = []
    for e in puzzle.get("entries") or []:
        ann = e.get("annotation") or {}
        if e.get("wordplaySource") != eid or _eid(e) == eid:
            continue
        found = [(d.get("at"), d.get("text")) for d in ann.get("definitions") or [] if isinstance(d, dict)]
        stack = [ann.get("wordplay")]
        while stack:
            n = stack.pop()
            if not isinstance(n, dict):
                continue
            found += [(i.get("at"), i.get("text")) for i in n.get("indicators") or [] if isinstance(i, dict)]
            if "words" in n:
                found.append((n.get("at"), n["words"]))
            stack += list(n.get("parts") or [])
        for at, text in found:
            if isinstance(at, int) and text and key(clue[at:at + len(str(text))]) == key(text):
                out.append((at, text))
    return out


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
    if not preamble and puzzle.get("themeClue"):
        # No preamble: the clue its `themeClue` names states the theme (cyclops-216's 16-across), and
        # the grants quote that clue.
        preamble = " ".join(str(next(((e.get("clue") or {}).get("text") for e in puzzle.get("entries") or []
                                       if _eid(e) == puzzle["themeClue"]), "") or "").split())
    if not preamble:
        return ["preambleGrants, but the puzzle has no preamble (or a themeClue to quote)"]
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
