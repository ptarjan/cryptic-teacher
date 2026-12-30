#!/usr/bin/env python3
"""Link a pure "See N" light to the clue that leads its answer, when the data proves it.

    python3 tools/link_see_pointers.py ID...            # list what would link, and the evidence
    python3 tools/link_see_pointers.py --write ID...    # link them, drop the withheld records, queue the hints
    python3 tools/link_see_pointers.py --labels [--write] [ID...]    # only the "label" links below; no ID: every puzzle

A light whose clue is only "See 13" continues 13's answer (tools/groups.py). Some filings
lose the link: the print's "13,16down ... (9,7)" head was not read as a linked clue, so 13-across
filed with no `group` and a count of its own light or none, and 16-down filed as a bare pointer.
Linking is a claim about the answer, so it needs proof, and only these kinds count:

  count     the leader's enumeration counts exactly the leader's cells plus its pointers' and cuts
            into them at word breaks (group_repair._cuts_into), as reconstruct_groups reads a
            Guardian count. One arrangement of the pointers cuts, or none is proposed.
  solution  every light's solution is known and the leader's, then the pointers', joined are
            a phrase answer_breaks.json holds (its enumeration is then the leader's), or one
            lexicon word when at least one of the pieces is no word itself (SHOPLIF + TING). Two
            whole words that happen to join (CAMP + BELL) are not proof, but an attested phrase is.
  head      the leader's clue opens with the print's linked head naming exactly its pointers, in the answer's order
            ("With 66 across in the pantomime", groups.head_label), and its count, if it prints one, is its own
            light's or the whole answer's. A head of bare numbers ("11, 9 points altogether") counts too and is cut
            from the words, unless the clue counts its own light: then the head is what tells group_repair the group
            is one answer. No answer is needed, and a count is written only where each light prints its own. puzzle_write links these
            on every write (link_heads).
  label     the leader's words open on its printed label in whatever state the copying left it ("10, 19 down", "25d",
            ".26", ", 24 Across", "across and 15 down"), a clue's opening after it, and it names exactly the lights that
            say "See" this one (groups.linked_label). The end of the clue before may have run in ahead of it
            ("viewers (8) and 24 A lass is ...", indysunday-399 2-down): it is dropped where that clue holds it and
            given back where that clue lacks it. The label leaves the words, with the quotation marks bad copying added
            (groups._strays), and the counts are joined (_joined). The leader must have lost its count, or its count must join:
            "25 across Egyptian god (5)" is HORUS, whose clue refers to 25-across ANCIENT. Each change of
            words is a source_clue_wrong row. puzzle_write and annotate_check make these links too.

Not proposed, and left for their own reading:
  * a leader whose clue names the pointer's number ("Not a 27, 13 almanack" over 27-across "See 1"):
    a thematic cross-reference (`allow` names the few that are one answer);
  * a pointer naming several lights, a pointer already in a group, a leader already in a group;
  * a number two lights carry, unless exactly ONE of them is proved by the evidence above.

Writing a link: the leader gets `group` and the whole answer's enumeration (the continuations
none, tools/groups.py); an `annotationWithheld` on a linked light goes (its clue is waiting for a hint
again); a leader that already has a hint, written for its own light, is queued for a redo
(shape_queue.LINK_JOINED).
"""
import argparse
import bisect
import itertools
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import enumeration
import groups
from groups import entry_id

MAX_POINTERS = 4


def _letters(text):
    return re.sub(r"[^A-Z]", "", (text or "").upper())


def _named_way(text):
    m = re.match(r"(?is)^\s*see\s+\d+\s*(across|ac|a|down|dn|d)\b", text or "")
    return m and ("across" if m.group(1).lower().startswith("a") else "down")


def _mentions(text, number):
    """Whether a clue's words (not its count) name light `number`."""
    words = re.sub(r"\(\s*[\d,\-– ;'.]+\)\s*$", "", text or "")
    return bool(re.search(rf"(?<![\d,]){number}(?!\d)", words))


#: A count the scan left in the clue's words with a stray stop or space in it: "(2, 3, 7, 2, 3, 3.)".
_TEXT_COUNT = re.compile(r"\s*\(\s*(\d+(?:\s*[,\-–]\s*\d+)*)\s*[.,;]?\s*\)\s*$")


def _text_count(text):
    """(the clue's words, its trailing count as "2,3,7") or (text, None)."""
    m = _TEXT_COUNT.search(text or "")
    if not m:
        return text, None
    return text[:m.start()].rstrip(), re.sub(r"\s+", "", m.group(1))


def _own_count(entry):
    """The count the print gives `entry`'s clue. One the filer took off the grid (countFrom "grid": no reader's count
    fitted the light, as a count over two lights never does) is no count of the print's, and says nothing here."""
    clue = entry["clue"]
    return (clue.get("enumeration") if clue.get("countFrom") != "grid" else None) or enumeration.split(clue.get("text") or "")[1] \
        or _text_count(clue.get("text"))[1]


def _pointers(entries):
    """The pure pointers that sit in no group: {id: (entry, target number, named direction)}."""
    held = groups.holder_of(entries)
    out = {}
    for e in entries:
        text = e["clue"].get("text") or ""
        n = groups.pointer_target(text)
        if n is None or e.get("group") or entry_id(e) in held or e.get("selfClued"):
            continue
        if len(re.findall(r"\d+", text)) != 1:
            continue
        out[entry_id(e)] = (e, n, _named_way(text))
    return out


def loose_pointers(puzzle):
    """[(pointer, [targets])] for every bare "See N" light in no group: the lights numbered N (of the named
    direction, if it names one) that print a clue of their own, grouped already or not. The class a lost link
    is drawn from, which withheld_scan_list.py measures."""
    entries = puzzle.get("entries") or []
    return [(p, [c for c in entries if c["number"] == n and c is not p and (not way or c["direction"] == way)
                 and (c["clue"].get("text") or "").strip() and not groups.is_pointer(c["clue"].get("text"), counted=True)])
            for p, n, way in _pointers(entries).values()]


#: The share of a puzzle's own clues that must print a count before one clue's missing count says anything.
COUNTED_SHARE = 0.8


def prints_counts(entries):
    """Does this puzzle print a count on (nearly) every clue of its own? Then a clue with none has lost it:
    the print's count over two lights ("(5,10)") fits neither, and the filing dropped it."""
    own = [e for e in entries if not groups.is_pointer((e["clue"].get("text") or "").strip())
           and (e["clue"].get("text") or "").strip() and not e.get("group")]
    return bool(own) and sum(1 for e in own if _own_count(e)) >= COUNTED_SHARE * len(own)


def unlinked(puzzle):
    """[pointer id] of the pure "See N" lights in no group whose number leads a clue with no count of the print's own:
    the shape a lost link has. Those `proposals` proves are among them; the rest wait on the printed page."""
    entries = puzzle.get("entries") or []
    pointers = _pointers(entries)
    if not pointers or not prints_counts(entries):
        return []
    return [i for i, (p, n, way) in pointers.items()
            if any(c["number"] == n and c is not p and (not way or c["direction"] == way) and not c.get("group")
                   and not groups.is_pointer(c["clue"].get("text")) and not _own_count(c)
                   and not _mentions(c["clue"].get("text"), p["number"]) for c in entries)]


def _solved_pair(lead, ptr, breaks):
    """May the one pointer at a clue that lost its count be linked? Only when both lights' answers are known
    (an unsolved pair has nothing to tell a continuation from a thematic answer of its own) and they are not
    two whole phrases the corpus holds: times-5210's SILVERWEDDING and GOLDENWEDDING are two answers to one clue."""
    sols = [lead.get("solution"), ptr.get("solution")]
    if not all(sols) or any(_letters(s) != s for s in sols):
        return False
    return not all(s in breaks for s in sols)


def _proof(lead, order, breaks, mixed, lexicon):
    """(kind, enumeration) when the lights `order` (leader first) are proved one answer, else None."""
    lengths = [e["length"] for e in order]
    total = sum(lengths)
    counts = enumeration.counts(_own_count(lead))
    if sum(counts) == total:
        import group_repair
        if group_repair._cuts_into(counts, lengths):
            return "count", _own_count(lead)
        return None
    if counts and sum(counts) != lead["length"]:
        return None     # the leader counts something else: that is a disagreement, not a gap
    sols = [e.get("solution") for e in order]
    if not all(sols) or any(_letters(s) != s or len(s) != e["length"] for s, e in zip(sols, order)):
        return None
    joined = "".join(sols)
    if joined in breaks and joined not in mixed:
        enum = breaks[joined]
        if sum(enumeration.counts(enum)) == total and (not counts or len(enumeration.counts(enum)) >= len(counts)):
            return "phrase", enum
    if joined in lexicon and not all(s in lexicon for s in sols):
        return "word", str(total)
    return None


def _seven(count, lengths):
    """`count` with one 1 read back as the 7 the print has, when it then cuts the lights `lengths` and no other 1 does
    ("(7,8,6)" read "(1,8,6)" fills the first light, 15, of a 15 + 6 answer), else None."""
    import group_repair
    fits = [new for m in re.finditer(r"(?<!\d)1(?!\d)", count) for new in [count[:m.start()] + "7" + count[m.end():]]
            if group_repair._cuts_into(enumeration.counts(new), lengths)]
    return fits[0] if len(fits) == 1 else None


def _each_count(order):
    """The counts the print gives each light of `order` for itself, in a row ("(3,4,3)" and "(5)"), or None where one has none."""
    each = [_own_count(e) for e in order]
    whole = all(each) and [sum(enumeration.counts(c)) for c in each] == [e["length"] for e in order]
    return ",".join(each) if whole else None


def _joined(order, breaks, mixed):
    """The whole answer's enumeration over the lights `order` (leader first, known to be one answer), or None where
    nothing proves it: the leader's count when it cuts them (_seven too), the held phrase the answers make, each light's
    own printed count in a row, or the one enumeration held phrases give that open on the leader's answer."""
    import group_repair
    lead, lengths = order[0], [e["length"] for e in order]
    own = _own_count(lead)
    counts, total = enumeration.counts(own), sum(lengths)
    if own and group_repair._cuts_into(counts, lengths):
        return own
    if counts and sum(counts) != lengths[0]:
        return None
    if own and sum(counts) + 6 == total and (new := _seven(own, lengths)):
        return new
    opens = lead.get("solution") or ""
    if len(opens) == lengths[0]:
        shape = re.compile("".join(e.get("solution") or "." * e["length"] for e in order))
        held = {enum for answer, enum in breaks.items() if answer.startswith(opens) and answer not in mixed
                and shape.fullmatch(answer) and enumeration.counts(enum)[:len(counts)] == counts}
        if len(held) == 1 and sum(enumeration.counts(*held)) == total:
            return held.pop()
    return _each_count(order)


def _words(text):
    return re.findall(r"\w+", (text or "").lower())


def _tail_home(entries, lead, tail, count):
    """(the entry whose clue the run-in `tail` ends, whether that clue lacks it), or None when that is not certain: the
    one clue of that count that ends in those words, else the clue printed just before when it has the count, no
    hint, and stops without them."""
    want, total = _words(tail), sum(enumeration.counts(count))
    holds = [e for e in entries if e is not lead and _words(e["clue"].get("text"))[-len(want):] == want
             and e["length"] == total]
    if holds:
        return (holds[0], False) if len(holds) == 1 else None
    before = [e for e in entries if e["direction"] == lead["direction"] and e["number"] < lead["number"]]
    prev = max(before, key=lambda e: e["number"], default=None)
    words = prev and (prev["clue"].get("text") or "").rstrip()
    if (not words or prev.get("annotation") or prev.get("group") or groups.is_pointer(words) or prev["length"] != total
            or words[-1] in ".?!)" or (_own_count(prev) and enumeration.counts(_own_count(prev)) != enumeration.counts(count))):
        return None
    return prev, True


def _label_proof(entries, lead, perm, counted, breaks, mixed):
    """("label", enumeration or None) when `lead`'s words open on the label naming the lights `perm`, else None."""
    got = groups.linked_label(lead["clue"].get("text"), lead["number"], perm)
    if not got or (got[0] and not _tail_home(entries, lead, *got[:2])):
        return None
    if not breaks:
        import source_rows
        breaks, mixed = source_rows.answer_breaks()
    enum = _joined([lead, *perm], breaks, mixed)
    marked, printed = got[3], _own_count(lead)
    if printed:
        # a bare number over a count of its own light is the clue's own reference, unless that count is the whole's
        return ("label", enum) if enum and (marked or enumeration.counts(enum)[:len(enumeration.counts(printed))]
                                            != enumeration.counts(printed)) else None
    return ("label", enum) if marked or counted else None


def _cut_label(entries, lead, others):
    """Take the label naming `others` out of `lead`'s words, with what ran in ahead of it. Returns {light: (was, now)}."""
    was = lead["clue"].get("text") or ""
    got = groups.linked_label(was, lead["number"], others)
    home = got and got[0] and _tail_home(entries, lead, *got[:2])
    if not got or (got[0] and not home):
        return {}
    changed = {}
    if home and home[1]:
        prev, had = home[0], home[0]["clue"]["text"]
        prev["clue"]["text"] = f"{had.rstrip()} {got[0]}"
        prev.pop("annotationWithheld", None)
        changed[entry_id(prev)] = (had, prev["clue"]["text"])
    apply_strip({"entries": entries}, [{"leader": entry_id(lead), "cut": got[2], "keep": groups.label_offsets(was, got[2])}])
    changed[entry_id(lead)] = (was, lead["clue"]["text"])
    return changed


def proposals(puzzle, breaks=None, mixed=None, lexicon=None, allow=()):
    """[{leader, group, enumeration, kind, queue}] for each linked answer the data proves.

    `allow` lists pointer ids ("times-5061/26-across") whose leader's clue names them yet which
    are one answer: they are proposed on the same evidence."""
    import source_rows
    entries = puzzle.get("entries") or []
    pointers = _pointers(entries)
    counted = prints_counts(entries)
    pid = puzzle.get("id")
    # every (leader candidate -> its pointers) the numbers allow
    cands, named = {}, set()
    for pid_, (p, n, way) in pointers.items():
        for c in entries:
            if c["number"] != n or c is p or (way and c["direction"] != way):
                continue
            if groups.is_pointer(c["clue"].get("text")) or c.get("group") or c.get("alsoLeads"):
                continue
            if _mentions(c["clue"].get("text"), p["number"]) and f"{pid}/{pid_}" not in allow:
                named.add(entry_id(c))  # NAMED_PARTNER: the leader's own words name the pointer's light ("and 1 across"): only a count proves it
            cands.setdefault(entry_id(c), (c, []))[1].append(p)
    if not cands:
        # Most puzzles point at no light: the data below (the lexicon's ~20 MB set) is read only for one that does.
        return []
    if breaks is None:
        breaks, mixed = source_rows.answer_breaks()
    if lexicon is None:
        import wordplay
        lexicon = wordplay._lexicon_words()
    mixed = mixed or frozenset()
    chosen = {}
    for lid, (lead, ptrs) in cands.items():
        if len(ptrs) > MAX_POINTERS:
            continue
        found = {}
        for perm in itertools.permutations(ptrs):
            got = _proof(lead, [lead, *perm], breaks, mixed, lexicon)
            if not got or got[0] != "count":
                got = _label_proof(entries, lead, perm, counted, breaks, mixed) or got
            if not got and groups.head_names(lead, perm) and sum(enumeration.counts(_own_count(lead))) in (
                    0, lead["length"], lead["length"] + sum(p["length"] for p in perm)):
                got = "head", _each_count([lead, *perm])
            if not got and len(ptrs) == 1 and counted and not _own_count(lead) \
                    and (lead["clue"].get("text") or "").strip() and _solved_pair(lead, ptrs[0], breaks):
                got = "uncounted", None     # the one pointer at a clue that lost its count, in a puzzle that prints them
            if got:
                found[tuple(entry_id(p) for p in perm)] = got
        if len(found) == 1:
            (perm, (kind, enum)), = found.items()
            if lid in named and kind not in ("count", "head", "label"):
                order = [q for i in perm for q in ptrs if entry_id(q) == i]
                if not groups.head_names(lead, order):
                    continue
                kind, enum = "head", _each_count([lead, *order])    # the head names them; the answers' phrase is not what proved it
            chosen[lid] = (lead, perm, kind, enum)
    # a pointer both of two same-numbered lights could take is theirs only if one leader is proved
    claims = {}
    for lid, (lead, perm, _k, _e) in chosen.items():
        for q in perm:
            claims.setdefault(q, []).append(lid)
    out = []
    for lid, (lead, perm, kind, enum) in sorted(chosen.items()):
        if any(len(claims[q]) > 1 for q in perm):
            continue
        out.append({"leader": lid, "group": [lid, *perm], "enumeration": enum, "kind": kind,
                    "queue": bool(lead.get("annotation"))})
    return out


#: A direction word the print sets after a linked clue's second number ("19, 21 Across After a negative plea") and a
#: reader left at the head of the clue's words: it names the direction of the group's second light.
STRAY_WAY = re.compile(r"^(Across|Down)\s+(?=[A-Z][a-z]|[A-Z]\s|[\"'(])")


def stray_way(text):
    """"across" or "down" when a clue's words open with the print's direction label, else None.
    "Down in the mouth" opens on a lower-case word and is the clue's own."""
    m = STRAY_WAY.match(text or "")
    return m and m.group(1).lower()


#: The print's direction words at the head of a linked clue's words: "Down", or "Across down" for a label naming two
#: later lights ("1, 18 across, 1 down"), followed by a capitalised word. Small letters too ("12, 16 across It's started").
LABEL_WORDS = re.compile(r"^((?:[Aa]cross|[Dd]own)(?:\s+(?:across|down))*)\s+(?=[A-Z][a-z]|[A-Z]\s|[\"'(])")


def label_of(text):
    """([directions], the length the label and its space take) for a clue whose words open on the print's label, else ([], 0)."""
    m = LABEL_WORDS.match(text or "")
    return ([w.lower() for w in m.group(1).split()], m.end()) if m else ([], 0)


def strip_plans(puzzle):
    """[{leader, cut, label}] for each leader whose group is right and whose words still open with the print's label.

    The label is the directions of the group's lights after the leader, in order ("Down" over a group whose second
    light is a down light): then it is the print's, not the clue's. A label naming other directions is left."""
    by_id = {entry_id(e): e for e in puzzle.get("entries") or []}
    out = []
    for e in puzzle.get("entries") or []:
        group = e.get("group")
        words, cut = label_of(e["clue"].get("text"))
        if not group or len(group) < 2 or group[0] != entry_id(e) or not words:
            continue
        way = [by_id[g]["direction"] for g in group[1:1 + len(words)] if g in by_id]
        if way == words:
            out.append({"leader": entry_id(e), "cut": cut, "label": e["clue"]["text"][:cut].strip()})
    return out


def apply_strip(puzzle, plans):
    """Cut each plan's label from the words, moving the hint's offsets with them (enumeration.rewrite_entry).
    A hint that marks a span over the label has nothing sound to move to: it is cleared, so the clue is hinted
    again. Returns (shifted leaders, cleared leaders)."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    shifted, cleared = [], []
    for plan in plans:
        e = by_id[plan["leader"]]
        cut = plan["cut"]
        was = e["clue"]["text"]
        covered = False
        if e.get("annotation"):
            for holder, key in enumeration._quoted_strings(e):
                start = holder.get("at") if isinstance(holder, dict) and isinstance(holder.get("at"), int) else None
                if start is None or was[start:start + len(holder[key])] != holder[key]:
                    start = enumeration.find_words(was, holder[key])
                covered |= 0 <= start < cut
            hidden = e["annotation"].get("hiddenLetter")
            covered |= isinstance(hidden, dict) and isinstance(hidden.get("at"), int) and hidden["at"] < cut
        if covered:
            e.pop("annotation")
            cleared.append(plan["leader"])
        keep = plan.get("keep") or range(cut, len(was))
        def mapper(text, was=was, keep=keep):
            if text != was:     # a phrase the hint or asPrinted quotes: the label is no part of it
                return text, list(range(len(text) + 1))
            return "".join(text[i] for i in keep), [bisect.bisect_left(keep, i) for i in range(len(text) + 1)]
        had = bool(e.get("annotation"))
        enumeration.rewrite_entry(e, mapper)
        if had:
            shifted.append(plan["leader"])
        held = e.get("annotationWithheld")
        if isinstance(held, dict) and held.get("clue") == was:
            held["clue"] = e["clue"]["text"]
    return shifted, cleared


def regroup_plans(puzzle, breaks=None, mixed=None):
    """[{leader, group, was, strip, queue}] for each leader whose group names the wrong light and the data proves which.

    A leader that holds a group and a count, and "See N" lights that name it. The group is right when it
    cuts the count (the cells of its lights add up, at word breaks). Where it does not, or where the leader's
    words open with a direction label naming another light than the group's second, the corrected group is the
    leader and the pointers whose cells cut the count and whose first is the labelled direction. One
    arrangement fits, or the leader is left (two lights that fit equally are told apart only by the label, or by
    the answers joining into a phrase the corpus holds). Nothing is proposed for a leader whose label names no
    pointer's direction: that clue may really open on the word."""
    import group_repair
    import source_rows
    if breaks is None:
        breaks, mixed = source_rows.answer_breaks()
    mixed = mixed or frozenset()
    entries = puzzle.get("entries") or []
    by_id = {entry_id(e): e for e in entries}
    out = []
    for lead in entries:
        group = lead.get("group")
        text = lead["clue"].get("text") or ""
        if not group or len(group) < 2 or group[0] != entry_id(lead) or groups.is_pointer(text) or lead.get("alsoLeads"):
            continue
        counts = enumeration.counts(_own_count(lead))
        if not counts:
            continue
        way = stray_way(text)
        lengths = [by_id[g]["length"] for g in group if g in by_id]
        # a group is sound when its cells add up to the count and every light but the leader is a bare pointer
        # back at it (a light with a clue of its own is an answer, and has been grouped by mistake)
        own_clues = [g for g in group[1:] if g in by_id and not groups.is_pointer(by_id[g]["clue"].get("text"))]
        sound = len(lengths) == len(group) and sum(counts) == sum(lengths) and not own_clues
        if sound and not way:
            continue
        pool = []
        for e in entries:
            t = e["clue"].get("text") or ""
            if e is lead or groups.pointer_target(t) != lead["number"] or len(re.findall(r"\d+", t)) != 1:
                continue
            if e.get("group") and entry_id(e) not in group:
                continue
            pool.append(e)
        if not pool or len(pool) > MAX_POINTERS + 2:
            continue
        found, adds = {}, {}
        for size in range(1, MAX_POINTERS + 1):
            for subset in itertools.combinations(pool, size):
                for perm in itertools.permutations(subset):
                    order = [lead, *perm]
                    lens = [e["length"] for e in order]
                    if sum(lens) != sum(counts):
                        continue
                    if way and perm[0]["direction"] != way:
                        continue
                    # a count with a word across two lights (one word, "13" over 6 + 7) adds up and cuts nowhere:
                    # it settles the lights only when no arrangement cuts (group_repair.reconstruct_groups)
                    (found if group_repair._cuts_into(counts, lens) else adds)[tuple(entry_id(e) for e in perm)] = order
        found = found or adds
        if len(found) > 1:
            held = {k: v for k, v in found.items()
                    if _proof(lead, v, breaks, mixed, frozenset()) and _proof(lead, v, breaks, mixed, frozenset())[0] == "phrase"}
            found = held or found
        if len(found) != 1:
            continue
        (perm, order), = found.items()
        new = [entry_id(e) for e in order]
        if new == group:
            continue        # the group is right: a label left in the words is a text defect, not a wrong light
        out.append({"leader": entry_id(lead), "group": new, "was": list(group),
                    "strip": way if way and by_id[perm[0]]["direction"] == way else None,
                    "queue": bool(lead.get("annotation"))})
    return out


def apply_regroup(puzzle, plans):
    """Write `plans` (regroup_plans) into `puzzle`; return the leaders whose hint is to be redone."""
    import puzzle_io
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    redo = []
    for plan in plans:
        ids = plan["group"]
        lead = by_id[ids[0]]
        if plan["strip"]:
            lead["clue"]["text"] = STRAY_WAY.sub("", lead["clue"]["text"], count=1)
        lead["group"] = list(ids)
        # `selfClued` excuses a light of the old group from pointing back (indysunday-6): no light outside the group needs it
        if own := [i for i in lead.pop("selfClued", []) if i in ids]:
            lead["selfClued"] = own
        seps = puzzle_io.separators(lead["clue"]["enumeration"], [by_id[i]["length"] for i in ids]) \
            if lead["clue"].get("enumeration") else []
        for i, s in zip(ids, seps):
            if s:
                by_id[i]["clue"]["separators"] = s
        for i in ids:
            by_id[i].pop("annotationWithheld", None)
        for i in ids[1:]:
            by_id[i].pop("annotation", None)
        for i in plan["was"]:
            if i not in ids:
                by_id[i]["clue"].pop("separators", None)
        if plan["queue"]:
            redo.append(ids[0])
    return redo


def counted_groups(laid, lengths):
    """{leader id: its group} for the answers a filer's clues prove by count alone (no solutions yet).

    `laid` is {light id: (text, enumeration, group)} as a reader laid the print, `lengths` {light id:
    cells}. A leader laid with no group whose count is longer than its light and exactly the cells of
    itself and the "See N" lights that cut it (the print's "13,16down" head not read as a linked clue):
    the group it is. Only the count proves it here, since a filer holds no answers."""
    entries = []
    for lid, (text, enum, group) in laid.items():
        number, direction = lid.split("-")
        entries.append({"number": int(number), "direction": direction, "length": lengths[lid],
                        "clue": {"text": text or "", "enumeration": str(enum) if enum else None},
                        **({"group": list(group)} if group else {})})
    plans = proposals({"entries": entries}, breaks={}, mixed=frozenset(), lexicon=frozenset())
    return {p["leader"]: p["group"] for p in plans if p["kind"] == "count"}


def link_heads(puzzle):
    """Apply, in place, the links the leaders' own heads and labels state (groups.head_names, linked_label): the shared
    write step's part, on the clues alone. A leader that already has a hint is left to the command line, which queues its
    redo. Returns {light: (was, now)} of the clues whose words changed."""
    entries = puzzle.get("entries") or []
    by_id, changed = {entry_id(e): e for e in entries}, {}
    for e in entries:       # linked already, by the whole count the filer read (counted_groups): what ran in still goes
        ids = e.get("group") or []
        if ids[:1] == [entry_id(e)] and not e.get("annotation") and set(ids) <= set(by_id) \
                and (got := groups.linked_label(e["clue"].get("text"), e["number"], [by_id[i] for i in ids[1:]])) and got[0]:
            changed.update(_cut_label(entries, e, [by_id[i] for i in ids[1:]]))
    bare = [e for e in entries if not e.get("annotation") and (e.get("clue") or {}).get("text")]
    headed = {entry_id(e) for e in bare if groups.head_label(e["clue"]["text"]) or groups.may_label(e["clue"]["text"])}
    if headed:
        apply(puzzle, [p for p in proposals(puzzle, breaks={}, mixed=frozenset(), lexicon=frozenset())
                       if p["leader"] in headed and p["kind"] in ("head", "count", "label")], changed)
    return changed


def label_rows(pid, changed):
    """File each clue of `changed` ({light: (was, now)}) as a source_clue_wrong row, the text first served kept."""
    import sharded_table
    import source_rows
    held = sharded_table.of_puzzle("source_clue_wrong", pid)
    rows = {f"{pid}/{i}": [held.get(f"{pid}/{i}", [was])[0], now, LABEL_WHY] for i, (was, now) in changed.items()}
    if rows:
        sharded_table.update("source_clue_wrong", rows)
        source_rows.SOURCE_CLUE_WRONG.update({(pid, key.partition("/")[2]): tuple(row) for key, row in rows.items()})


#: The evidence of a row that took a label out of a linked clue's words, or gave a clue its run-in end back.
LABEL_WHY = ("OCR misread: the printed label of a linked clue, whose other lights say only \"See\" its number, was copied into "
             "the clue's words, with any end of the clue printed before it (tools/link_see_pointers.py)")


def mend_file(path):
    """link_heads on the puzzle file at `path`, for the hint check: the file and its rows are written when a clue's
    words changed. Returns the lights reworded."""
    import puzzle_io
    puzzle = puzzle_io.read_puzzle_file(path)
    changed = link_heads(puzzle)
    if changed:
        write_linked(path, puzzle)
        label_rows(puzzle["id"], changed)
    return list(changed)


def ordered(puzzle, ids):
    """The plan that links `ids` (leader first) in the order a reader of the answers gave: BOVINE + SPONGIFORM +
    ENCEPHALOPATHY over two "See 9" lights, whose order nothing in the file tells. SystemExit unless the leader has lost
    its count, each other light is an unlinked pointer to it, and every answer is known."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    lost, pointers = set(unlinked(puzzle)), _pointers(puzzle["entries"])
    lead = by_id[ids[0]]
    for i in ids[1:]:
        if i not in lost or pointers[i][1] != lead["number"] or (pointers[i][2] or lead["direction"]) != lead["direction"]:
            raise SystemExit(f"{puzzle.get('id')} {i} is no unlinked pointer to {ids[0]}")
    if len(set(ids)) != len(ids) or len(ids) < 2 or _own_count(lead) or lead.get("group") \
            or not all(by_id[i].get("solution") for i in ids):
        raise SystemExit(f"{puzzle.get('id')} {ids[0]}: it has a count or a group, or an answer is not known")
    return {"leader": ids[0], "group": list(ids), "enumeration": None, "kind": "ordered", "queue": bool(lead.get("annotation"))}


def _half_parsed(lead, answer):
    """Whether the leader's wordplay spells its own light and not the whole `answer`."""
    import copy
    import wordplay
    tree = (lead.get("annotation") or {}).get("wordplay")

    def gives(word):
        try:
            wordplay.evaluate(copy.deepcopy(tree), word)
            return True
        except wordplay.WordplayError:
            return False
    return bool(tree and lead.get("solution")) and gives(lead["solution"]) and not gives(answer)


def apply(puzzle, plans, changed=None):
    """Write `plans` (proposals) into `puzzle`; return the leaders whose existing hint is to be redone. `changed`, a dict,
    is given {light: (was, now)} of the clues that lost a label (_cut_label)."""
    import puzzle_io
    from source_rows import held_letters
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    redo = []
    for plan in plans:
        ids = plan["group"]
        lead = by_id[ids[0]]
        enum = plan["enumeration"]
        if lead["clue"].pop("countFrom", None):
            for key in ("enumeration", "separators"):   # the grid's count of the one light, not the answer's
                lead["clue"].pop(key, None)
        if enum:        # an "uncounted" link has no count to write: the answer's words are not known
            words, counted = _text_count(lead["clue"].get("text"))
            if counted and sum(enumeration.counts(counted)) == sum(enumeration.counts(enum)):
                lead["clue"]["text"] = words        # the count the scan left in the words is the enumeration's
            if lead["clue"].get("enumeration") != enum:
                lead["clue"]["enumeration"] = enum
                lead["clue"].pop("separators", None)
            seps = puzzle_io.separators(enum, [by_id[i]["length"] for i in ids])
            for i, s in zip(ids, seps):
                if s:
                    by_id[i]["clue"]["separators"] = s
            if plan["kind"] in ("label", "head"):
                for i in ids[1:]:       # a leg's own count is part of the leader's now
                    by_id[i]["clue"].pop("enumeration", None)
        labelled = _cut_label(puzzle["entries"], lead, [by_id[i] for i in ids[1:]]) if plan["kind"] in ("label", "count") else {}
        if changed is not None:
            changed.update(labelled)
        cut = groups.bare_head(lead["clue"].get("text"))
        if cut and groups.head_names(lead, [by_id[i] for i in ids[1:]]) \
                and sum(enumeration.counts(_own_count(lead))) != lead["length"]:
            apply_strip(puzzle, [{"leader": ids[0], "cut": cut}])
        lead["group"] = list(ids)
        for i in ids:
            by_id[i].pop("annotationWithheld", None)
        for i in ids[1:]:
            by_id[i].pop("annotation", None)    # a continuation carries none: its "See N" was read as a clue
        said = (lead.get("annotation") or {}).get("answer") or (lead.get("annotation") or {}).get("spelling")
        if said and held_letters(puzzle, said, _letters) != "".join(by_id[i].get("solution") or "" for i in ids):
            lead.pop("annotation")              # parsed for half the answer and says so: it cannot stand on the group
        elif _half_parsed(lead, "".join(by_id[i].get("solution") or "" for i in ids)):
            lead.pop("annotation")              # its wordplay spells the first light alone (indysunday-59 2-down)
        if plan["queue"]:
            redo.append(ids[0])
    return redo


def write_linked(path, puzzle):
    """Write the puzzle and its shim as it stands, keys in the schema's order: the link touches
    nothing the fetcher's corroboration reads, so the file is rewritten as the menders do
    (tools/mend_run_on_clues.py) rather than filed again."""
    import shims
    import json_merge
    import puzzle_schema
    puzzle = puzzle_schema.order(puzzle_schema.prune(puzzle))
    path = Path(path)
    json_merge.save_puzzle(path, puzzle)
    shims.write_shim(path, puzzle)


def queue_redo(rows):
    """Add {puzzle id: [leader id]} to the re-annotation list, once each, for hints written before the link."""
    import shape_queue
    with shape_queue.locked():
        have = shape_queue.load_all()
        known = {r["id"] for r in have}
        for pid, lids in sorted(rows.items()):
            for lid in lids:
                key = f"{pid}#{lid.split('-')[0]}{lid.split('-')[1][0]}"
                if key not in known:
                    have.append({"id": key, "reason": shape_queue.LINK_JOINED})
        shape_queue.save_all(have)


def labelled_ids():
    """The puzzles with a "See N" light and a clue that may open on a label: one pass over the clue texts."""
    import json
    import puzzle_paths
    out = []
    for path in puzzle_paths.puzzle_files():
        raw = Path(path).read_text(encoding="utf-8")
        if not re.search(r'"text": "[\s(]*see\b', raw, re.IGNORECASE):
            continue
        texts = [(e.get("clue") or {}).get("text") for e in json.loads(raw).get("entries") or []]
        if any(groups.is_pointer(t) for t in texts) and any(groups.may_label(t) for t in texts):
            out.append(Path(path).stem)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("ids", nargs="*")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--strip", action="store_true", help="cut the print's direction label left at the head of a linked clue's words")
    ap.add_argument("--regroup", action="store_true", help="correct a group naming the wrong light instead of linking")
    ap.add_argument("--labels", action="store_true", help="only the links a label in the leader's words proves, or a head whose lights each print a count; every puzzle when no ID is given")
    ap.add_argument("--allow", action="append", default=[], help="puzzle-id/pointer-id whose leader's clue names it")
    ap.add_argument("--order", action="store_true", help="each ID is <puzzle>:<leader>,<light>,...: link those lights in that order")
    args = ap.parse_args(argv)
    import puzzle_io
    import puzzle_paths
    if not args.ids and not args.labels:
        ap.error("name the puzzles")
    queued = {}
    for pid in args.ids or labelled_ids():
        pid, _, order = pid.partition(":")
        path = puzzle_paths.find(pid)
        puzzle = puzzle_io.read_puzzle_file(path)
        by_id = {entry_id(e): e for e in puzzle["entries"]}
        if args.strip:
            fixes = strip_plans(puzzle)
            for p in fixes:
                print(f"{pid} {p['leader']} label {p['label']!r} {'HINT' if by_id[p['leader']].get('annotation') else ''}")
            if fixes and args.write:
                shifted, cleared = apply_strip(puzzle, fixes)
                print(f"{pid}: {len(shifted)} hints shifted, {len(cleared)} cleared")
                write_linked(path, puzzle)
            continue
        if args.regroup:
            fixes = regroup_plans(puzzle)
            for p in fixes:
                lead = by_id[p["leader"]]
                print(f"{pid} {' + '.join(p['was'])} -> {' + '.join(p['group'])} strip={p['strip']} "
                      f"{''.join(by_id[i].get('solution') or '?' for i in p['group'])} "
                      f"{lead['clue'].get('text')!r}{' HINT' if p['queue'] else ''}")
            if fixes and args.write:
                redo = apply_regroup(puzzle, fixes)
                write_linked(path, puzzle)
                if redo:
                    queued[pid] = redo
            continue
        plans = [ordered(puzzle, order.split(","))] if args.order else proposals(puzzle, allow=set(args.allow))
        if args.labels:
            plans = [p for p in plans if p["kind"] == "label" or (p["kind"] == "head" and p["enumeration"])
                     or (p["kind"] == "count" and groups.may_label(by_id[p["leader"]]["clue"]["text"]))]
        for p in plans:
            lead = by_id[p["leader"]]
            print(f"{pid} {' + '.join(p['group'])} ({p['enumeration']}) [{p['kind']}] "
                  f"{''.join(by_id[i].get('solution') or '?' for i in p['group'])} "
                  f"{lead['clue'].get('text')!r}{' HINT' if p['queue'] else ''}")
        if plans and args.write:
            changed = {}
            redo = apply(puzzle, plans, changed)
            write_linked(path, puzzle)
            label_rows(pid, changed)
            if redo:
                queued[pid] = redo
    if queued:
        queue_redo(queued)


if __name__ == "__main__":
    main()
