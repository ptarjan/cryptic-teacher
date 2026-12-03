#!/usr/bin/env python3
"""Cut another light's whole clue out of a clue that an OCR read ran it onto, only where that is unambiguous.

    python3 tools/mend_run_on_clues.py [--write] [--report FILE] PATH [PATH ...]

An OCR'd page can paste the next clue onto the end of the previous one (or the previous one onto the start):
"It's no rumour he's in charge Five Irish poems" for 6-down, whose neighbour 7-down is "Five Irish poems".
puzzle_integrity's run-on gate (check_new_interleaved, ocr_clues.bled) turns away a new write that holds one;
this mends the files already filed.

`plan(entries)` reads each clue against every other light's clue (clue text; an entry with an annotation is left
alone, since its quotes point into the text). A clue holds another light's clue when that clue's words (at least
MIN_WORDS words and MIN_LETTERS letters) run through it in a row, once. It is mended only where

  * the copy is a TRAILING run (nothing but the copy's clue number before it, its count after it) or a LEADING
    run (nothing before it, its count after it), or one of each: the SHAPES below;
  * what remains still reads as a whole clue: at least MIN_REMAIN_WORDS words and MIN_REMAIN_LETTERS letters,
    its brackets paired, no bare number left at the join, and its own count (a bracket closing it, which is
    dropped as split() would) agreeing with the light's stored `enumeration`, or no count in the text and an
    `enumeration` stored.

Anything else is a REFUSAL with a reason (the copy sits twice or in the middle, two copies overlap, nothing or
too little is left, the count disagrees ...), listed, never guessed. The text is rewritten through
enumeration.rewrite_entry, so italics and asPrinted move with it.

SHAPES: trailing, trailing-numbered (the copy's clue number before it is cut too), leading, both (a copy at each
end).
"""
import argparse
import json
import re
import sys
from pathlib import Path

import enumeration

#: The fewest words, and letters, another light's clue needs before it counts as embedded: a shorter one
#: ("Sailor.") sits in other clues by chance.
MIN_WORDS = 3
MIN_LETTERS = 10
#: What must remain of the clue.
MIN_REMAIN_WORDS = 2
MIN_REMAIN_LETTERS = 6

#: Words no clue closes on: a line that ends on one was cut off.
DANGLING = {"a", "an", "the", "of", "in", "on", "at", "to", "for", "with", "by", "from", "and", "or", "but", "as",
            "is", "are", "was", "were", "be", "has", "have", "had", "that", "which", "who", "his", "her", "its",
            "my", "your", "our", "their", "this", "these", "those", "some", "any", "if", "than",
            "when", "while", "into", "about", "after", "before", "under"}
TOKEN = re.compile(r"\w+")
#: After a trailing copy: its own count and marks, nothing else.
AFTER_COPY = re.compile(r"^[\s.,;:!?'\"’”)\]\-–—]*(?:\(\s*[\d\s,;.'\-–—/]*(?:and\s*\d+)?\s*\))?[\s.,;:!?'\"’”)\]\-–—]*$")
#: Before a leading copy: nothing but marks.
BEFORE_COPY = re.compile(r"^[\s.,;:!?'\"‘“(\[\-–—]*$")
#: The copy's count, right after it, in a leading copy.
COUNT_AFTER = re.compile(r"^\s*\(\s*[\d\s,;.'\-–—/]*(?:and\s*\d+)?\s*\)")
NUMBER_BEFORE = re.compile(r"(?<![\w])(\d{1,2})\s*([AaDd]|ac|dn|across|down)?\.?\s*$")
STRAY_NUMBER_END = re.compile(r"(?<![\w(,\-.'])\d{1,3}\.?\s*$")
#: A number glued to a letter ("3a", "2It"): the reader's mark of a clue number, bar the ordinals.
GLUED_NUMBER = re.compile(r"\b\d{1,2}(?!st\b|nd\b|rd\b|th\b)[A-Za-z]{1,2}\b")
STRAY_NUMBER_START = re.compile(r"^\s*(?:\d{1,2}[.):]\s*|\d{1,2}\s|\d{3,})")


def tokens(text):
    return [(m.group().lower(), m.start(), m.end()) for m in TOKEN.finditer(text or "")]


def _at(toks, want):
    """Starts of the places `want` (a list of words) runs through `toks` in a row; the first word may carry a
    clue number the reader glued on ("2a" for the other clue's "a")."""
    words = [t[0] for t in toks]
    out = []
    for i in range(len(words) - len(want) + 1):
        if words[i + 1:i + len(want)] != want[1:]:
            continue
        w = words[i]
        if w == want[0] or (w.endswith(want[0]) and re.fullmatch(r"\d{1,2}", w[:len(w) - len(want[0])] or "x")):
            out.append(i)
    return out


def _balanced(text):
    depth = 0
    for ch in text:
        depth += (ch in "([") - (ch in ")]")
        if depth < 0:
            return False
    return depth == 0


def _letters(text):
    return sum(c.isalpha() for c in text)


def _capital(text):
    """Whether a clue opens like one (not on a lower-case word: a wrapped line's tail)."""
    t = (text or "").lstrip("\"'‘“(*[ ")
    return bool(t) and not t[0].islower()


def _is_word(w):
    import ocr_clues
    return ocr_clues.is_word(w)


class Refused(Exception):
    pass


def hits(text, others):
    """[(first token, one past last token, other light)] of the other lights' clues run through `text`."""
    toks = tokens(text)
    mine = [t[0] for t in toks]
    found = []
    for lid, (otext, onum) in others.items():
        want = [t[0] for t in tokens(otext)]
        if len(want) < MIN_WORDS or _letters("".join(want)) < MIN_LETTERS or want == mine:
            continue
        spots = _at(toks, want)
        if len(spots) > 1:
            raise Refused(f"{lid}'s clue sits in it twice")
        if spots:
            found.append((spots[0], spots[0] + len(want), lid))
    # A copy inside a longer copy (the other clue itself ran on a third) is the longer one's.
    found = [h for h in found if not any(o is not h and o[0] <= h[0] and h[1] <= o[1] and (o[0], o[1]) != (h[0], h[1])
                                         for o in found)]
    found.sort()
    for a, b in zip(found, found[1:]):
        if b[0] < a[1] or (a[0], a[1]) == (b[0], b[1]):
            raise Refused(f"the copies of {a[2]}'s and {b[2]}'s clues overlap")
    return toks, found


def mend_range(text, enum, others, number=None, rel=None):
    """((keep start, keep end), shape) of the text to keep, or None when `text` holds no other light's clue.
    Raises Refused (with the reason) where the cut is not unambiguous."""
    toks, found = hits(text, others)
    if not found:
        return None
    start, end = 0, len(text)
    sides = []
    numbered = False
    joined = {}
    adjacent = {}
    for first, last, lid in found:
        s, e = toks[first][1], toks[last - 1][2]
        num = others[lid][1]
        if first == 0 and BEFORE_COPY.match(text[:s]):
            # leading copy: its count follows, then the clue's own words
            m = COUNT_AFTER.match(text[e:])
            start = max(start, e + (m.end() if m else 0))
            sides.append("leading")
            joined["leading"] = bool(m)
            adjacent["leading"] = (rel or {}).get(lid) == -1 and _capital(others[lid][0])
        elif AFTER_COPY.match(text[e:]):
            head = text[:s]
            m = NUMBER_BEFORE.search(head)
            if m and str(num) == m.group(1):
                head = head[:m.start()]
                numbered = True
                joined["trailing"] = True
            end = min(end, len(head))
            sides.append("trailing")
            adjacent["trailing"] = (rel or {}).get(lid) == 1 and _capital(others[lid][0])
        else:
            raise Refused(f"{lid}'s clue sits in the middle of it")
    if len(sides) == 2 and sides[0] == sides[1]:
        raise Refused("two copies at the same end")
    if "leading" in sides and number is not None:
        # the light's own number the reader left on its first word ("12It's not usually ...")
        m = re.match(rf"\s*{number}(?=[A-Za-z])", text[start:])
        if m:
            start += m.end()
    kept = text[start:end]
    lead = len(kept) - len(kept.lstrip(" \t"))
    kept = kept.strip()
    start += lead
    end = start + len(kept)
    # the remainder reads as a whole clue
    if len(tokens(kept)) < MIN_REMAIN_WORDS or _letters(kept) < MIN_REMAIN_LETTERS:
        raise Refused("nothing, or too little, is left of it" if len(tokens(kept)) < 1 else "too little is left of it")
    if not _balanced(kept):
        raise Refused("a bracket is left unpaired")
    tail = enumeration._tail(kept)
    counted = bool(tail is not None and tail.group(1))
    if "trailing" in sides and tail is not None:
        joined["trailing"] = True
    if counted and enum is not None and sum(enumeration.counts(tail.group(1))) != sum(enumeration.counts(enum)):
        raise Refused(f"its own count ({tail.group(1)}) is not the light's ({enum})")
    if tail is not None and (enum is not None or not counted):
        # its own count (the light's `enumeration` holds it) or a lost "()", as split() drops them
        end = start + len(kept[:tail.start()].rstrip())
        kept = text[start:end]
    elif tail is None and enum is None:
        raise Refused("no count is left, and none is stored")
    bare = [side for side in sides if not joined.get(side) and adjacent.get(side)]
    for side in sides:
        if not joined.get(side) and not adjacent.get(side):
            raise Refused(f"no count or clue number marks where the {side} copy joins, and it is not the light's next or "
                          f"previous in the list or opens on a lower-case word (it may be a wrapped line)")
    if STRAY_NUMBER_END.search(kept) or STRAY_NUMBER_START.match(kept):
        raise Refused("a bare number is left at the join")
    if len(tokens(kept)) < MIN_REMAIN_WORDS or _letters(kept) < MIN_REMAIN_LETTERS:
        raise Refused("too little is left of it")
    if kept.count('"') % 2 or kept.endswith(("…", "...")) or GLUED_NUMBER.search(kept) or kept[-1] in "*&" or (kept[-1].isalpha() and len(tokens(kept)[-1][0]) == 1
                                                   and tokens(kept)[-1][0] not in ("a", "i")):
        raise Refused("a mark or a letter is left stray at the join")
    if not counted:
        # no count closes it, so it must close like a clue, not stop mid-sentence (a wrapped line)
        if kept[-1] in ",-–—:;(&" or (kept[-1].isalnum() and tokens(kept)[-1][0] in DANGLING):
            raise Refused("what is left stops mid-sentence")
        last = tokens(kept)[-1][0]
        if kept[-1].isalpha() and kept.split()[-1].islower() and last.isalpha() and not _is_word(last):
            raise Refused(f"what is left ends on {last!r}, which is no word (cut off)")
    if "leading" in sides and len(tokens(kept)[0][0]) == 1 and tokens(kept)[0][0] not in ("a", "i") and not kept[0].isdigit():
        raise Refused("what is left starts on a stray letter")
    if "leading" in sides and (not (kept[0].isupper() or kept[0].isdigit() or kept[0] in "'\"‘“(")
                               or kept[0] in ").,;:!?"):
        raise Refused("what is left starts mid-sentence")
    shape = "both" if len(sides) == 2 else (sides[0] + ("-numbered" if numbered else ""))
    shape += "+count" if counted else ""
    shape += "-adjacent" if bare else ""
    return (start, end), shape


def cutter(keep):
    start, end = keep

    def mapper(text):
        new = text[start:end]
        return new, [max(0, min(i - start, len(new))) for i in range(len(text) + 1)]
    return mapper


def plan(puzzle):
    """({light: (keep range, shape)}, {light: reason}) for a puzzle's clues. A puzzle with an annotated entry is
    not touched (its quotes point into the text)."""
    entries = puzzle.get("entries") or []
    if puzzle.get("annotatedBy") or any(isinstance(e.get("annotation"), dict) for e in entries):
        return {}, {}
    ids = {}
    texts = {}
    for e in entries:
        c = e.get("clue")
        if isinstance(c, dict) and c.get("text"):
            lid = f"{e.get('number')}{str(e.get('direction') or '?')[0]}"
            ids[id(e)] = lid
            texts[lid] = (c["text"], e.get("number"))
    mends, refused = {}, {}
    order = [ids[id(e)] for d in ("across", "down") for e in sorted(
        (e for e in entries if id(e) in ids and e.get("direction") == d), key=lambda e: e.get("number") or 0)]
    for e in entries:
        lid = ids.get(id(e))
        if lid is None:
            continue
        others = {k: v for k, v in texts.items() if k != lid}
        try:
            got = mend_range(texts[lid][0], e["clue"].get("enumeration"), others, e.get("number"),
                             {k: order.index(k) - order.index(lid) for k in others})
        except Refused as why:
            refused[lid] = str(why)
            continue
        if got:
            mends[lid] = got
    return mends, refused


def mend_puzzle(puzzle):
    """Mend `puzzle` in place: ({light: shape}, {light: reason}). Rounds repeat while a mend frees another (a
    clue that held a clue that held a third)."""
    done, refused = {}, {}
    for _ in range(3):
        mends, refused = plan(puzzle)
        if not mends:
            break
        for e in puzzle["entries"]:
            lid = f"{e.get('number')}{str(e.get('direction') or '?')[0]}"
            if lid in mends:
                enumeration.rewrite_entry(e, cutter(mends[lid][0]))
                done[lid] = mends[lid][1]
    return done, refused


def mend_file(path, write=False):
    """(done, refused) for the puzzle file at `path`, rewritten when `write` and anything was mended."""
    import fetch_puzzle
    path = Path(path)
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    done, refused = mend_puzzle(puzzle)
    if done and write:
        path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        fetch_puzzle.write_shim(path, puzzle)
    return done, refused


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", help="write {path: {done, refused}} here")
    args = ap.parse_args(argv)
    report = {}
    for p in args.paths:
        done, refused = mend_file(p, args.write)
        if done or refused:
            report[p] = {"done": done, "refused": refused}
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    fixed = sum(1 for r in report.values() if r["done"])
    print(f"{fixed} puzzles {'mended' if args.write else 'mendable'}, "
          f"{sum(1 for r in report.values() if r['refused'])} with a refusal")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
