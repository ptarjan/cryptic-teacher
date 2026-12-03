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
end), each with "+count" (the clue's own count closes what is left) or "-adjacent" (the copy is the next or
previous light, nothing else marks the join). What marks a join: a count (also one the reader garbled, "(S)",
"(44)" for 4-4, or whose brackets were lost, "7" for "(7)"), the other light's clue number (also glued to its
first word, "28A scheme"), a garbled clue number ("181", "1$", a lone capital "S"), copies run together
(two lights' clues one after the other). A bare run of at least MIN_UNCOUNTED_WORDS words must be left when no
count closes it.

COINCIDENTAL matches (Coincidental, not reported): a copy of three words or fewer, or a fragment that opens
on a lower-case word, or one that leaves what remains stopping mid-sentence, with nothing marking the join, is
a phrase two clues share. `--annotated` mends an annotated puzzle too (rewrite_entry moves what the annotation
quotes) and queues the clue in tools/data/shape_reannotate.json ("clue had next clue run on"); a clue whose
annotation quotes the text that would be cut is refused. `--unmended FILE` writes the refusals as a tsv.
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
#: The fewest words left when no count closes them.
MIN_UNCOUNTED_WORDS = 5

#: Words no clue closes on: a line that ends on one was cut off.
DANGLING = {"a", "an", "the", "of", "in", "on", "at", "to", "for", "with", "by", "from", "and", "or", "but", "as",
            "is", "are", "was", "were", "be", "has", "have", "had", "that", "which", "who", "his", "her", "its",
            "my", "your", "our", "their", "this", "these", "those", "some", "any", "if", "than",
            "when", "while", "into", "about", "after", "before", "under"}
#: Words that lead on to a next word: a clue does not end on them either.
OPEN_ENDED = {"like", "so", "such", "not", "no", "very", "more", "most"}
TOKEN = re.compile(r"\w+")
#: After a trailing copy: its own count and marks, nothing else.
AFTER_COPY = re.compile(r"^[\s.,;:!?'\"’”)\]\-–—#*%$&>]*(?:\(\s*[\d\s,;.'\-–—/]*(?:and\s*\d+)?\s*\))?[\s.,;:!?'\"’”)\]\-–—#*%$&>]*$")
#: Before a leading copy: nothing but marks.
BEFORE_COPY = re.compile(r"^[\s.,;:!?'\"‘“(\[\-–—]*$")
#: The copy's count, right after it, in a leading copy: "(5,4)", a lost "()", or a count the reader garbled or
#: worded ("(? 12, hyphenated)", "(ll, two words)").
COUNT_AFTER = re.compile(r"^\s*\(\s*(?:[\d\s,;.'\-–—/]*(?:and\s*\d+)?|[^()]{0,16}(?:two words|three words|hyphenated|\d+\s*letters))\s*\)")
#: A clue number the reader garbled: digits with at most one letter or mark glued on ("181", "2z", "1$"), or a lone
#: mark ("%", ">7"). Stands alone between two clues.
JUNK_NUMBER = re.compile(r"(?<![\w(,\-.'/])(?:\d{1,4}[A-Za-z$%#&*]?|[%#>$&*]+\d?)[.):]?\s*$")
#: What may sit between two copies run together, or after a copy: marks, a count, a clue number.
GAP = re.compile(r"^[\s.,;:!?'\"’”)\]\-–—…]*(?:\([^()]{0,30}\))?[\s.,;:!?'\"’”)\]\-–—…]*"
                 r"(?:(?:\d{1,4}[A-Za-z$%#&*]?|[%#>$&*]+\d?)[.):]?)?[\s.…]*$")
#: A count the reader garbled at the end of a clue the light's `enumeration` holds: "(S)", "(44)", "(3.4)".
GARBLED_COUNT = re.compile(r"\s*\(\s*([\dSsIl][\dSsIl\s,.\-–'\"]{0,8})\s*\)$")
NUMBER_BEFORE = re.compile(r"(?<![\w])(\d{1,2})\s*([AaDd]|ac|dn|across|down)?\.?\s*$")
STRAY_NUMBER_END = re.compile(r"(?<![\w(,\-.'])\d{1,3}\.?\s*$")
#: A number glued to a letter ("3a", "2It"): the reader's mark of a clue number, bar the ordinals.
#: A lone capital letter stands for a clue number the reader garbled ("S" for "5"), bar the words "A" and "I".
LONE_LETTER = re.compile(r"(?<![\w(,\-.'/])[B-HJ-Z]\s*$")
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


class Coincidental(Refused):
    """The match is a short phrase or a fragment two clues share: not a run-on, so not reported."""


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


def _runs(text, toks, found):
    """The copies in `found` with those run together (only marks, a count or a clue number between) as one:
    [(first token, one past last, [lights], whether a count or a number sits between them)]."""
    runs = []
    for first, last, lid in found:
        if runs and GAP.match(text[toks[runs[-1][1] - 1][2]:toks[first][1]]):
            gap = text[toks[runs[-1][1] - 1][2]:toks[first][1]]
            runs[-1] = (runs[-1][0], last, runs[-1][2] + [lid], runs[-1][3] or bool(re.search(r"[\d(]", gap)))
        else:
            runs.append((first, last, [lid], False))
    return runs


def _garbled_count(kept, enum):
    """Where a count the reader garbled starts at the end of `kept` ("(S)", "(44)" for 4-4), or None."""
    g = GARBLED_COUNT.search(kept)
    if not g or enum is None:
        return None
    inner, want = g.group(1), re.sub(r"\D", "", enum)
    digits = re.sub(r"\D", "", inner)
    if (digits and digits == want) or (not digits and len(inner.strip()) <= 3):
        return g.start()
    return None


def mend_range(text, enum, others, number=None, rel=None):
    """((keep start, keep end), shape) of the text to keep, or None when `text` holds no other light's clue.
    Raises Refused (with the reason) where the cut is not unambiguous, Coincidental where the match is a short
    phrase or a fragment that two clues share, not a run-on."""
    toks, found = hits(text, others)
    if not found:
        return None
    start, end = 0, len(text)
    sides = []
    numbered = False
    joined = {}
    adjacent = {}
    wordy = []
    runs = _runs(text, toks, found)
    for first, last, lids, gapped in runs:
        s, e = toks[first][1], toks[last - 1][2]
        num = others[lids[0]][1]
        wordy.append(min(len(others[l][0].split()) for l in lids))
        if first == 0 and BEFORE_COPY.match(text[:s]):
            # leading copy: its count follows, then the clue's own words
            m = COUNT_AFTER.match(text[e:])
            cut = e + (m.end() if m else 0)
            j = re.match(rf"\s*{number}\d{{0,2}}[A-Za-z$%#&*]?[.):]?\s+(?=[A-Z\"'‘“(])", text[cut:]) if number else None
            if j:
                cut += j.end()
            start = max(start, cut)
            sides.append("leading")
            joined["leading"] = bool(m or j or gapped)
            adjacent["leading"] = (rel or {}).get(lids[-1]) == -1 and _capital(others[lids[-1]][0])
        elif AFTER_COPY.match(text[e:]):
            head = text[:s]
            h1 = head.rstrip(" \t.,;:'\"’”-–—…*")
            m = NUMBER_BEFORE.search(h1)
            j = JUNK_NUMBER.search(h1)
            if m and str(num) == m.group(1):
                head = h1[:m.start()].rstrip()
                numbered = True
                joined["trailing"] = True
            elif j and j.start() > 0 or LONE_LETTER.search(h1):
                # a garbled clue number: "181", "2z", "1$", a lone capital ("S"), up to two of them ("1 Y")
                head = h1
                for _ in range(2):
                    j = JUNK_NUMBER.search(head) or LONE_LETTER.search(head)
                    if not j or j.start() == 0:
                        break
                    head = head[:j.start()].rstrip(" \t.,;:'\"’”-–—*")
                joined["trailing"] = True
            else:
                head = re.sub(r"(\))[\s.…*]+$", r"\1", head)
                joined["trailing"] = gapped
            if re.match(r"\d{1,2}[a-z]", toks[first][0]):
                # the other light's number glued to its first word ("28A scheme"): the number marks the join
                joined["trailing"] = True
                numbered = numbered or re.match(r"\d+", toks[first][0]).group() == str(num)
            end = min(end, len(head))
            sides.append("trailing")
            adjacent["trailing"] = (rel or {}).get(lids[0]) == 1 and _capital(others[lids[0]][0])
        elif min(len(others[l][0].split()) for l in lids) <= 3 and not re.search(r"[\d…]|\.\.", text[max(0, s - 3):s]):
            raise Coincidental("a short phrase two clues share, not a run-on")
        else:
            raise Refused(f"{lids[0]}'s clue sits in the middle of it")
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
    if tail is None and (g := _garbled_count(kept, enum)) is not None:
        counted = True
        end = start + len(kept[:g].rstrip())
        kept = text[start:end]
        if len(tokens(kept)) < MIN_REMAIN_WORDS or _letters(kept) < MIN_REMAIN_LETTERS:
            raise Refused("too little is left of it")
    elif "trailing" in sides and tail is None and enum is not None and not counted:
        # a count whose brackets were lost ("radical 7" for "(7)")
        lost = re.search(r"\s(\d{1,2})$", kept)
        if lost and int(lost.group(1)) == sum(enumeration.counts(enum)):
            end = start + len(kept[:lost.start()].rstrip())
            kept = text[start:end]
            counted = True
    if "trailing" in sides and (tail is not None or counted):
        joined["trailing"] = True
    if (tail is not None and counted and enum is not None and sum(enumeration.counts(tail.group(1))) != sum(enumeration.counts(enum))
            and re.sub(r"\D", "", tail.group(1)) != re.sub(r"\D", "", enum)):
        raise Refused(f"its own count ({tail.group(1)}) is not the light's ({enum})")
    if tail is not None and (enum is not None or not counted):
        # its own count (the light's `enumeration` holds it) or a lost "()", as split() drops them
        end = start + len(kept[:tail.start()].rstrip())
        kept = text[start:end]
    elif tail is None and enum is None and not counted and not any(joined.values()):
        raise Refused("no count is left, and none is stored")
    bare = [side for side in sides if not joined.get(side) and adjacent.get(side)]
    for side in sides:
        if not joined.get(side) and not adjacent.get(side):
            mid = (side == "leading" and kept[:1].islower()) or (
                side == "trailing" and (end == 0 or text[:end].rstrip()[-1:] in ",-–—:;(" or
                                        tokens(text[:end])[-1][0] in DANGLING | OPEN_ENDED))
            if min(wordy) <= 3 or mid or any(not _capital(others[l][0]) for r in runs for l in r[2]):
                raise Coincidental("a short phrase or a fragment two clues share, not a run-on")
            raise Refused(f"no count or clue number marks where the {side} copy joins, and it is not the light's next or "
                          f"previous in the list or opens on a lower-case word (it may be a wrapped line)")
    if STRAY_NUMBER_END.search(kept) or STRAY_NUMBER_START.match(kept):
        raise Refused("a bare number is left at the join")
    if len(tokens(kept)) < MIN_REMAIN_WORDS or _letters(kept) < MIN_REMAIN_LETTERS:
        raise Refused("too little is left of it")
    if not counted and len(kept.split()) < MIN_UNCOUNTED_WORDS:
        # no count closes it and only a few words are left: a column's fragment, not a whole clue
        raise Refused("too little is left of it")
    if re.search(r"\(\s*\)", kept):
        raise Refused("a lost count \"()\" is left inside it")
    if any(m.group(1) in {str(v[1]) for v in others.values()} for m in re.finditer(r"[.?!]\s+(\d{1,2})\s+\w", kept)):
        raise Refused("another light's number is left inside it (more than one clue run together)")
    marked = counted or any(joined.values())
    if kept.count('"') % 2 or (kept.endswith(("…", "...")) and not marked) or GLUED_NUMBER.search(kept) or kept[-1] in "*&>#%$" or (
            kept[-1].isalpha() and len(tokens(kept)[-1][0]) == 1 and tokens(kept)[-1][0] not in ("a", "i")):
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


def cutter(keep, whole=None):
    """The mapper rewrite_entry takes: `whole` text cut to `keep`; any other string (a phrase an annotation
    quotes) goes through unchanged."""
    start, end = keep

    def mapper(text):
        if whole is not None and text != whole:
            return text, list(range(len(text) + 1))
        new = text[start:end]
        return new, [max(0, min(i - start, len(new))) for i in range(len(text) + 1)]
    return mapper


def _lid(e):
    return f"{e.get('number')}{str(e.get('direction') or '?')[0]}"


def plan(puzzle, annotated=False, skipped=None):
    """({light: (keep range, shape)}, {light: reason}) for a puzzle's clues. A puzzle with an annotated entry is
    not touched (its quotes point into the text) unless `annotated`. `skipped`, a dict, is filled with
    {light: reason} for the coincidental matches left unreported."""
    entries = puzzle.get("entries") or []
    if not annotated and (puzzle.get("annotatedBy") or any(isinstance(e.get("annotation"), dict) for e in entries)):
        return {}, {}
    ids = {}
    texts = {}
    for e in entries:
        c = e.get("clue")
        if isinstance(c, dict) and c.get("text"):
            lid = _lid(e)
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
        except Coincidental as why:
            if skipped is not None:
                skipped[lid] = str(why)
            continue
        except Refused as why:
            refused[lid] = str(why)
            continue
        if got:
            mends[lid] = got
    return mends, refused


def _quotes_cut(entry, keep):
    """Whether an annotation's quoted phrase of `entry` stands in the text being cut away."""
    text = entry["clue"]["text"]
    for holder, key in enumeration._quoted_strings(entry):
        phrase = holder[key]
        i = enumeration.find_words(text, phrase) if phrase else -1
        if i >= 0 and (i < keep[0] or i + len(phrase) > keep[1]):
            return True
    return False


def mend_puzzle(puzzle, annotated=False, skipped=None, queued=None):
    """Mend `puzzle` in place: ({light: shape}, {light: reason}). Rounds repeat while a mend frees another (a
    clue that held a clue that held a third). With `annotated`, an annotated puzzle is mended too: a clue whose
    annotation quotes the cut text is refused, one whose annotation stays has its light added to `queued`
    (a list) for a new annotation."""
    done, refused = {}, {}
    for _ in range(3):
        mends, refused = plan(puzzle, annotated, skipped)
        if not mends:
            break
        for e in puzzle["entries"]:
            lid = _lid(e)
            if lid in mends:
                if isinstance(e.get("annotation"), dict):
                    if _quotes_cut(e, mends[lid][0]):
                        refused[lid] = "its annotation quotes the text that would be cut"
                        continue
                    if queued is not None and lid not in queued:
                        queued.append(lid)
                enumeration.rewrite_entry(e, cutter(mends[lid][0], e["clue"]["text"]))
                done[lid] = mends[lid][1]
    return done, refused


def mend_file(path, write=False, annotated=False, queued=None, skipped=None):
    """(done, refused) for the puzzle file at `path`, rewritten when `write` and anything was mended. See
    mend_puzzle for `annotated`, `queued` and `skipped`."""
    import fetch_puzzle
    path = Path(path)
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    done, refused = mend_puzzle(puzzle, annotated, skipped, queued)
    if done and write:
        path.write_text(json.dumps(puzzle, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        fetch_puzzle.write_shim(path, puzzle)
    return done, refused


QUEUE_REASON = "clue had next clue run on"
UNMENDED_HEAD = ("# Clues that hold another light's whole clue (an OCR run-on) which tools/mend_run_on_clues.py would not cut, "
                 "and why.\n# puzzle id, light, reason. A snapshot of the last pass (`--unmended`): delete a row once the clue "
                 "is read again.\n")


def queue_clues(rows):
    """Add {puzzle id: [light]} to tools/data/shape_reannotate.json, once each, so the clue's hints are rebuilt."""
    import shape_queue
    with shape_queue.locked():
        have = json.loads(shape_queue.PATH.read_text())
        known = {r["id"] for r in have}
        for pid, lids in sorted(rows.items()):
            for lid in lids:
                if f"{pid}#{lid}" not in known:
                    have.append({"id": f"{pid}#{lid}", "reason": QUEUE_REASON})
        shape_queue.write(shape_queue.dump(have))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--annotated", action="store_true",
                    help="mend an annotated puzzle too; a clue whose annotation stays is queued (--write)")
    ap.add_argument("--report", help="write {path: {done, refused}} here")
    ap.add_argument("--unmended", help="write the refusals here as a tsv (puzzle id, light, reason)")
    args = ap.parse_args(argv)
    report, queue, dropped = {}, {}, 0
    for p in args.paths:
        queued, skipped = [], {}
        done, refused = mend_file(p, args.write, args.annotated, queued, skipped)
        dropped += len(skipped)
        if queued:
            queue[Path(p).stem] = queued
        if done or refused:
            report[p] = {"done": done, "refused": refused}
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1) + "\n", encoding="utf-8")
    if args.unmended:
        rows = sorted((Path(p).stem, lid, why) for p, r in report.items() for lid, why in r["refused"].items())
        Path(args.unmended).write_text(UNMENDED_HEAD + "".join("\t".join(r) + "\n" for r in rows), encoding="utf-8")
    if args.write and queue:
        queue_clues(queue)
    fixed = sum(1 for r in report.values() if r["done"])
    print(f"{fixed} puzzles {'mended' if args.write else 'mendable'}, "
          f"{sum(1 for r in report.values() if r['refused'])} with a refusal, {dropped} coincidental matches dropped, "
          f"{sum(map(len, queue.values()))} annotated clues queued")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
