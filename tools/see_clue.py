#!/usr/bin/env python3
"""A light whose whole clue is "See 10", named by the clue at 10.

The paper prints nothing for the light but a pointer; the clue at 10 is an
ordinary clue that names it by number ("He practises multiple 15"), and its
words are the only clue the light has. The annotation is one key,
`{"seeClue": "10-across"}`, the id of that source entry, stamped by this module
and never by the annotator. The validator re-derives the source here and
refuses a stamp that no longer holds (problems()).

A light that is part of a split answer ("See 21" continuing a phrase) is not
this: groups.py owns those, and every rule here skips a light or a source that
is in a group, leads one, or is named in a `selfClued`.

source() is the one place the rules live; the validator, the page's view
(annotation.view), the apply hook and the sweep all call it.

    python3 tools/see_clue.py --check <puzzle files>    # lists, writes nothing
    python3 tools/see_clue.py --write <puzzle files>    # stamps (explicit files only)
"""

import json
import re
import sys
from pathlib import Path

import enumeration
import groups
import lettered

KEY = "seeClue"

# "See 6 across", "See 12a", "See 5 down": the one number and its direction word, if any.
_DIRECTED = re.compile(r"(?i)^see\s*(\d+½?)\s*(across|ac|a|down|dn|d)?\b")
_DIRECTION = {"a": "across", "ac": "across", "across": "across", "d": "down", "dn": "down", "down": "down"}

# A number as a token: not inside a larger numeral ("1914", "10,000", "1.5", "3-15", "£15", "15%",
# "1/2") and not the tail of a name ("M15"). A direction word may follow it ("15 across", "15a").
_BEFORE = r"(?<![\w£$.\-/])(?<!\d,)"
_AFTER = r"(?![\d%/½])(?!,\d)(?!\.\d)(?!-\d)"
_WORD = re.compile(r"(?i)(?:\s*(across|down|ac|dn)\b|([ad])\b)?")


def _count_stripped(text):
    """The clue's words with a trailing printed count off ("See 2 (6)" -> "See 2")."""
    return enumeration.split(text or "")[0] or ""


def pointer(entry):
    """(number, direction or None) when the light's whole clue is a bare pointer at one
    number, else None. "See 3½" gives 3.5, as lettered.place has the light so named."""
    text = _count_stripped((entry.get("clue") or {}).get("text")).strip(" .…\t\n")
    if not groups.is_pointer(text, counted=True):
        return None
    stripped = text.strip("() .…\t\n")      # "(See 16 Across)": the paper's brackets
    if len(re.findall(r"\d+", stripped)) != 1:
        return None
    m = _DIRECTED.match(stripped)
    if not m:
        return None
    return lettered.value(m.group(1)), _DIRECTION.get((m.group(2) or "").lower())


def hits(text, number):
    """[(start, end, direction or None)] for each place `text` (enumeration off) writes `number`
    as a token. Offsets are code points; `end` takes in a following direction word."""
    text = _count_stripped(text)
    out = []
    for m in re.finditer(_BEFORE + lettered.written(number) + _AFTER, text):
        w = _WORD.match(text, m.end())
        word = (w.group(1) or w.group(2) or "").lower()
        out.append((m.start(), w.end() if word else m.end(), _DIRECTION.get(word)))
    return out


def spans(text, number, direction=None):
    """[(start, end)] where `text` names light `number` of `direction`: each bare number, and each
    number whose direction word matches. A number followed by the other direction's word names the
    other light and is left out."""
    return [(s, e) for s, e, d in hits(text, number) if d in (None, direction)]


def _letters(text):
    return re.sub(r"[^a-z]", "", str(text or "").lower())


def _split_ids(entries):
    """Ids of every light that is part of a split answer: in a group, leading one with its own clue,
    a continuation, or a selfClued light of one. A light whose own clue is plain is none, whatever
    linked answers it starts beside it."""
    out = set(groups.group_of(entries)) | set(groups.holder_of(entries)) | set(groups.leader_of(entries))
    for e in entries:
        for h in groups.clues_of(e):
            out |= groups.self_clued(h)
    return out


def _is_blank_or_pointer(e):
    text = ((e.get("clue") or {}).get("text") or "").strip()
    return not text or groups.is_pointer(_count_stripped(text), counted=True)


def _enumeration_fits(e):
    enum = (e.get("clue") or {}).get("enumeration") or enumeration.split((e.get("clue") or {}).get("text") or "")[1]
    total = sum(enumeration.counts(enum))
    return not enum or not total or not e.get("length") or total == e["length"]


def _words(text):
    return [w for w in re.findall(r"[^\W\d_]+", text or "")
            if w.lower() not in ("across", "down", "ac", "dn", "a", "d")]


def source(entries, entry):
    """(source entry or None, reason). The reason is the refusal in words when None."""
    ptr = pointer(entry)
    if ptr is None:
        return None, "the light's clue is not a bare \"See N\" at one number"
    number, said = ptr
    me = groups.entry_id(entry)
    split = _split_ids(entries)
    if me in split:
        return None, f"{me} is part of a split answer (a group): its link is the group's"
    here = lettered.place(entry)
    mine = [e for e in entries if e is not entry and lettered.place(e) == number
            and (said is None or e["direction"] == said) and not _is_blank_or_pointer(e)]
    if not mine:
        return None, f"no clued light numbered {lettered.written(number)}{' ' + said if said else ''} for \"See {lettered.written(number)}\" to point at"
    named = [e for e in mine if spans((e.get("clue") or {}).get("text"), here, entry["direction"])]
    if len(mine) > 1 and len(named) == 1:
        mine = named        # undirected pointer, two lights at that number, exactly one names this light
    if len(mine) > 1:
        return None, (f"\"See {lettered.written(number)}\" has {len(mine)} candidate lights "
                      f"({', '.join(groups.entry_id(e) for e in mine)}) and "
                      f"{'both name' if len(named) > 1 else 'neither names'} this light")
    src = mine[0]
    sid = groups.entry_id(src)
    text = (src.get("clue") or {}).get("text") or ""
    if sid in split:
        return None, f"the clue at {sid} is part of a split answer"
    if not _enumeration_fits(src):
        return None, f"the clue at {sid} prints an enumeration that does not total its length (a split answer)"
    if not spans(text, here, entry["direction"]):
        if any(d for _, _, d in hits(text, here)):
            return None, f"the clue at {sid} names {lettered.written(here)} only in the other direction"
        return None, f"the clue at {sid} does not name {lettered.written(here)}"
    if not _words(_count_stripped(text)):
        return None, f"the clue at {sid} is only a number: it says nothing about this light"
    mine_letters = _letters(entry.get("solution"))
    if mine_letters and mine_letters in {w.lower() for w in _words(_count_stripped(text))}:
        return None, f"the clue at {sid} contains this light's answer"
    return src, ""


def _total(clue):
    """The letters a clue's printed count adds up to, or 0 when it prints none."""
    clue = clue or {}
    return sum(enumeration.counts(clue.get("enumeration") or enumeration.split(clue.get("text") or "")[1]))


def unheld_pointers(entries):
    """[(pointer entry, the clue it points at, how)] for each bare "See N" that nothing holds.

    A pointer light is held when some linked answer's group lists it (groups.leader_of) and
    explained when the clue at N names it (source(), the seeClue class). One neither held nor
    explained, at a light N that heads an answer whose count is already filled, is a second clue
    the filing lost: the cryptic-21222 misfiling (4A "See 19" where 19-down's group was full) and
    a shared head's second clue the filer dropped (the FT's "28 and 7", "28 and 11": 11A is left
    "See 28" with no group). `how` is "full" when N leads a group whose cells fill the answer's count (the pointer
    belongs to no answer at all: POINTER_UNHELD) or starts linked answers beside a plain clue of its own, "lone" when N has no group and its count is its
    own light's (link_see_pointers' class, never a refusal). A pointer at a light whose count the
    cells do not fill is not listed: link_see_pointers' proofs link it. A head whose clue names the pointer's light is no
    lost second clue (times-4297's 7 "See 15" under "15, 22 The one book that was written by 7"): the print holds one clue
    serving both, so such a pointer is not listed."""
    if not any(pointer(e) for e in entries):
        return []
    by_id = {groups.entry_id(e): e for e in entries}
    held = groups.leader_of(entries)
    out = []
    for e in entries:
        ptr = pointer(e)
        if ptr is None or groups.entry_id(e) in held or e.get("group") or e.get("alsoLeads"):
            continue
        if groups.entry_id(e) in groups.group_of(entries) or source(entries, e)[0] is not None:
            continue
        number, said = ptr
        for t in entries:
            if t is e or lettered.place(t) != number or (said and t["direction"] != said):
                continue
            if _is_blank_or_pointer(t):
                continue
            for h in groups.holders(t) or [t]:
                if spans((h.get("clue") or {}).get("text"), lettered.place(e), e["direction"]):
                    continue  # the head's own clue names this light ("written by 7" over a "See 15" at 7): one clue serves both, none is lost
                if not t.get("group") and h is not t:
                    out.append((e, t, "full"))  # t's own clue is t's alone, and none of its linked ones lists the pointer
                    break
                total = _total(h.get("clue"))
                cells = sum((by_id.get(g) or {}).get("length") or 0 for g in h.get("group") or [groups.entry_id(t)])
                if total and total == cells:
                    out.append((e, t, "full" if groups.holders(t) else "lone"))
                    break
    return out


def view_fields(entries, entry):
    """What the page reads of a seeClue light, from the source's printed words alone (never its
    solution or its hint): {seeClue, seeClueText, seeAt}."""
    src, why = source(entries, entry)
    if src is None:
        raise ValueError(why)
    text = (src.get("clue") or {}).get("text") or ""
    return {KEY: groups.entry_id(src), "seeClueText": text,
            "seeAt": [list(s) for s in spans(text, lettered.place(entry), entry["direction"])]}


def problems(puzzle, entry, ann):
    """[str] the validator reports for a stored `seeClue` annotation: the source no longer
    qualifies, or the stored id is not the derived one."""
    entries = puzzle["entries"]
    src, why = source(entries, entry)
    path = puzzle.get("id") or "<file>"
    if src is None:
        return [f"seeClue: {why}; re-run tools/see_clue.py --write {path}, which clears the stamp"]
    if ann.get(KEY) != groups.entry_id(src):
        return [f"seeClue {ann.get(KEY)!r} is not the clue that names this light ({groups.entry_id(src)!r})"]
    return []


def _pointer_only(ann, text):
    """Is `ann` a hint whose only definition is the light's own "See N" (and says nothing the
    stamp does not: no note on the definition)?"""
    defs = (ann or {}).get("definitions") or []
    return bool(defs) and all(_letters(d.get("text")) == _letters(text) and not d.get("note") for d in defs)


def drop_stale(puzzle):
    """Delete each stored stamp the rules no longer accept, and correct one naming another source
    (mutates). Adds none to a light without one. Returns the ids changed."""
    entries = puzzle["entries"]
    done = []
    for e in entries:
        ann = e.get("annotation")
        if not (isinstance(ann, dict) and KEY in ann):
            continue
        src, _ = source(entries, e)
        if src is not None and ann == {KEY: groups.entry_id(src)}:
            continue
        del e["annotation"]
        if src is not None:
            e["annotation"] = {KEY: groups.entry_id(src)}
        done.append(groups.entry_id(e))
    return done


def stamp(puzzle, replace_pointer_defs=True):
    """Stamp `seeClue` on every light of `puzzle` the rules accept (mutates). A light with no hint,
    or a withheld one, or (replace_pointer_defs) one whose only definition is its own pointer, gets
    {"seeClue": id}; its withheld record goes. A hint with any real definition stays. A stamp that
    no longer qualifies is deleted (drop_stale). Returns the ids stamped or cleared."""
    entries = puzzle["entries"]
    done = drop_stale(puzzle)
    for e in entries:
        ann = e.get("annotation")
        src, _ = source(entries, e)
        if src is None or (isinstance(ann, dict) and KEY in ann):
            continue
        text = (e.get("clue") or {}).get("text")
        if ann and not (replace_pointer_defs and _pointer_only(ann, text)):
            continue
        e["annotation"] = {KEY: groups.entry_id(src)}
        e.pop("annotationWithheld", None)
        done.append(groups.entry_id(e))
    return done


def main(argv):
    write = "--write" in argv
    files = [a for a in argv if not a.startswith("--")]
    if not files or not ({"--write", "--check"} & set(argv)):
        print(__doc__.strip())
        return 2
    import puzzle_write
    import puzzle_paths
    import puzzle_io
    total = 0
    for f in files:
        path = Path(f) if Path(f).exists() else puzzle_paths.resolve_puzzle(f)
        puzzle = puzzle_io.read_puzzle_file(path)
        before = {groups.entry_id(e): e.get("annotation") for e in puzzle["entries"]}
        ids = stamp(puzzle)
        for i in ids:
            e = next(x for x in puzzle["entries"] if groups.entry_id(x) == i)
            was = "none" if before[i] is None else ("pointer hint" if "definitions" in before[i] else "stamp")
            print(f"{path.stem} {i} {(e['clue'] or {}).get('text')!r} <- {(e.get('annotation') or {}).get(KEY)} (was {was})")
        total += len(ids)
        if write and ids:
            puzzle_write.write_puzzle_file(path, puzzle)
    print(json.dumps({"lights": total}))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
