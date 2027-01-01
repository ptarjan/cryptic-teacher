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

COUNT-CLOSED (a puzzle read off a newspaper scan only, `closed_range`): a clue's printed count is its last item, so
the one count in the text that fills the light (or the stored enumeration's total), with no count before it, ends the
clue; what follows it is other print (a neighbour's line wrapped under it, the next clue, a footer, a notice) and is
cut, the count kept as the clue's enumeration when it has none. A count the reader never read (countFrom "grid") with
all-capital words ending the text ("... lawyer JOTTER PAD": a box heading) is cut the same way ("count-lost+caps"),
and so is what follows the count's empty brackets ("... misfortune () with names of": "count-lost+empty").
A count that does not fill the light with text after it, a bracketed note after the count, a count before it: refused,
listed. An `annotationWithheld` written against the old text goes, and the clue is queued with the annotated ones.

HALF-WORD (a scanned puzzle only, `whole_words`): the half of a word a printed line ended on, kept before the whole
word ("is art- artificially produced"), is dropped; what an annotation quotes moves with it, so nothing is queued.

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

import clue_text
import enumeration
import mend_common

#: tools/file_archive_org_puzzles.py queues through this module.
queue_clues = mend_common.queue_clues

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


#: A bracket holding a clue's count as the OCR kept it: figures and the marks between them, nothing else.
COUNT_IN = re.compile(r"\(\s*(\d{1,2}(?:\s*[,.\-–]\s*\d{1,2})*)\s*\)")
#: A run of all-capital words closing a clue, after lower-case ones: a box heading, a notice or a solution's words.
CAPS_RUN = re.compile(r"(?<=[a-z.,;:?!'’”)])\s+((?:[A-Z][A-Z'’\-]+[,.]?(?:\s+|$)){2,})$")


def _scanned(puzzle):
    """Whether the puzzle was read off a newspaper scan (the filer's, or a Gale page): only there is a count in the
    middle of a clue's text the reader's, and not the paper's own."""
    src = puzzle.get("source") or {}
    return src.get("acquiredBy") == "tools/file_archive_org_puzzles.py" or "gale" in str(src).lower()


#: A table's figure ("169.64"): the stock prices printed beside a column of clues.
FIGURE = re.compile(r"(?<![\w.])\d{2,3}\.\d{2}(?![\w.])\s?")


#: What follows a count the clue carries on from: "... at Cumnor Place (3) as 12", whose light's own count the reader took off.
AS_LIGHT = re.compile(r"\s*as\s+\d{1,2}\s*[;.]?\s*$")


def closed_range(text, enum, cells, count_from=None, others=None):
    """((0, end), shape) of the clue `text` cut where its own count closes it, or None when nothing follows the count.
    The paper prints a clue's count last, so a count that fills the light (`cells`, or the stored `enum`'s total) ends
    the clue, and what the reader put after it is other print: a neighbour's line wrapped under it ("for sound"), the
    next clue's number and words, a page footer's figures, a TV listing. Only where that count is the one count in
    the text that fills the light and no other count stands before it (two that fill leave a copy of another light's
    clue, which `mend_range` reads). A count the reader never read (`count_from` "grid") with all-capital words ending
    the text is the same: the box or notice under the last clue, not the clue. Raises Refused where a count stands
    inside the text with other text after it and this is not clear."""
    fits = {cells} if cells else set()
    if enum:
        fits.add(sum(enumeration.counts(enum)))
    found = [(m, sum(enumeration.counts(m.group(1)))) for m in COUNT_IN.finditer(text)]
    found = [(m, n) for m, n in found if 0 < n <= enumeration.JUNK_LIMIT]
    if not found and count_from == "grid" and (head := clue_text.empty_count_cut(text)) != text:
        if len(tokens(head)) < MIN_REMAIN_WORDS + 1 or _letters(head) < MIN_REMAIN_LETTERS:
            raise Refused("an empty bracket stands where the count would, but too little is left before it")
        if not _balanced(head):
            raise Refused("a bracket is left unpaired")
        _whole(head, others)
        return (0, len(head)), "count-lost+empty"
    if not found:
        caps = CAPS_RUN.search(text) if count_from == "grid" else None
        if not caps:
            return None
        head = text[:caps.start()].rstrip()
        if len(tokens(head)) < MIN_REMAIN_WORDS + 1 or not any(w.islower() for w in head.split()):
            raise Refused("capital words end a clue whose count was never read, but too little is left of it")
        if not _balanced(head):
            raise Refused("a bracket is left unpaired")
        _whole(head, others)
        return (0, len(head)), "count-lost+caps"
    fitting = [(m, n) for m, n in found if n in fits]
    if len(fitting) > 1:
        return None
    if not fitting:
        for m, n in found:
            if not AFTER_COPY.match(text[m.end():]):
                raise Refused(f"a count ({m.group(1)}) that does not fill the light ({cells}) has more text after it")
        return None
    m = fitting[0][0]
    tail = text[m.end():]
    if AFTER_COPY.match(tail):
        return None
    if AS_LIGHT.match(tail):
        return None
    if re.match(r"/(?=[A-Z][a-z])", tail):
        return None  # a stroke straight after the count joins the clue's second part: "Swimming aid (3)/Attack (4)"
    if any(o.start() < m.start() for o, _ in found):
        raise Refused(f"another count stands before the count ({m.group(1)}) that fills the light")
    if tail.lstrip().startswith("(") and re.search(r"[A-Za-z]", tail):
        raise Refused(f"a bracketed note follows the count ({m.group(1)}), which may be the clue's own")
    head = text[:m.start()].rstrip()
    head = re.sub(r"(?<=[?!])\.$", "", head)
    if len(tokens(head)) < MIN_REMAIN_WORDS or _letters(head) < MIN_REMAIN_LETTERS:
        raise Refused(f"too little is left of it before the count ({m.group(1)})")
    if not _balanced(head):
        raise Refused("a bracket is left unpaired")
    _whole(head, others)
    drops = []
    if len(FIGURE.findall(tail)) >= 3:
        # a table's figures run on after the count: the same figures standing inside the clue are the table's too
        drops = [f.span() for f in FIGURE.finditer(head)]
    return ((0, len(head), *drops) if drops else (0, len(head))), "count-closed"


def _whole(head, others):
    """Raises Refused unless `head` can be a whole clue: it does not stop on a word no clue closes on, and it is not
    the words of a neighbouring light's clue (the reader laid that clue's own words here, not this clue's)."""
    toks = [t[0] for t in tokens(head)]
    if toks[-1] in DANGLING | OPEN_ENDED or (len(toks[-1]) == 1 and toks[-1] not in ("a", "i")):
        raise Refused("what is left stops mid-sentence")
    words = [w for w in toks if len(w) > 1]
    if len(words) >= 3:
        for lid, (otext, _) in (others or {}).items():
            theirs = {t[0] for t in tokens(otext)}
            if sum(w in theirs for w in words) >= 0.8 * len(words):
                raise Refused(f"what is left is the words of {lid}'s clue")


def cutter(keep, whole=None):
    """The mapper rewrite_entry takes: `whole` text cut to `keep`; any other string (a phrase an annotation
    quotes) goes through unchanged."""
    start, end, *drops = keep

    def mapper(text):
        if whole is not None and text != whole:
            return text, list(range(len(text) + 1))
        if drops:
            # spans inside the kept text that go too (a table's figures), the spaces round them closed
            gone = set()
            for a, b in drops:
                gone.update(range(a, b))
            kept, at = [], []
            for i in range(len(text) + 1):
                at.append(len(kept))
                if start <= i < end and i not in gone:
                    kept.append(text[i])
            new = "".join(kept).strip()
            new = re.sub(r" {2,}", " ", new)
            return new, [min(a, len(new)) for a in at]
        new = text[start:end]
        return new, [max(0, min(i - start, len(new))) for i in range(len(text) + 1)]
    return mapper


#: A word's half left at the end of a printed line ("art-"), the space the join kept, and the word whole after it.
HALF_WORD = re.compile(r"(?<![\w'’-])([A-Za-z]{2,})-\s+(?=\1[A-Za-z])")


def whole_words(text):
    """The mapper rewrite_entry takes that drops a half word standing before the whole word it starts ("is art-
    artificially produced": the line ended on "arti-" and one reader read the word whole): (text, offsets)."""
    gone = set()
    for m in HALF_WORD.finditer(text):
        gone.update(range(*m.span()))
    kept, at = [], []
    for i, ch in enumerate(text):
        at.append(len(kept))
        if i not in gone:
            kept.append(ch)
    return "".join(kept), at + [len(kept)]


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
    scanned = _scanned(puzzle)
    lengths = {_lid(e): e.get("length") or 0 for e in entries}
    for e in entries:
        lid = ids.get(id(e))
        if lid is None:
            continue
        others = {k: v for k, v in texts.items() if k != lid}
        # a linked clue's count fills all its lights (group: "5-across", ...)
        cells = sum(lengths.get(re.sub(r"^(\d+)-(\w)\w*$", r"\1\2", str(g)), 0) for g in (e.get("group") or ())) \
            or e.get("length")
        try:
            got = mend_range(texts[lid][0], e["clue"].get("enumeration"), others, e.get("number"),
                             {k: order.index(k) - order.index(lid) for k in others})
            why = None
        except Coincidental as why_:
            got, why = None, why_
        except Refused as why_:
            got, why = None, why_
        if got is None and scanned:
            # No other light's whole clue to cut (or none the copy rules would): the clue's own count closes it
            try:
                got = closed_range(texts[lid][0], e["clue"].get("enumeration"), cells, e["clue"].get("countFrom"), others)
                if got:
                    why = None
            except Refused as why_:
                if not isinstance(why, Refused) or isinstance(why, Coincidental):
                    why = why_
        if got:
            mends[lid] = got
        elif isinstance(why, Coincidental):
            if skipped is not None:
                skipped[lid] = str(why)
        elif why is not None:
            refused[lid] = str(why)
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


def _keep_count(clue, was, end):
    """The count a cut made at `end` of `was` took out of the text, kept as the clue's own when it holds none."""
    m = COUNT_IN.search(was, end)
    if m and not clue.get("enumeration"):
        got = enumeration.clue(f"x ({m.group(1)})")
        for key in ("enumeration", "separators"):
            if key in got:
                clue[key] = got[key]


def mend_puzzle(puzzle, annotated=False, skipped=None, queued=None):
    """Mend `puzzle` in place: ({light: shape}, {light: reason}). Rounds repeat while a mend frees another (a
    clue that held a clue that held a third). With `annotated`, an annotated puzzle is mended too: a clue whose
    annotation quotes the cut text is refused, one whose annotation stays has its light added to `queued`
    (a list) for a new annotation."""
    done, refused = {}, {}
    for e in (puzzle.get("entries") or ()) if _scanned(puzzle) else ():
        was = (e.get("clue") or {}).get("text") if isinstance(e.get("clue"), dict) else None
        if was and enumeration.rewrite_entry(e, whole_words):
            done[_lid(e)] = "half-word"
            withheld = e.get("annotationWithheld")
            if isinstance(withheld, dict) and withheld.get("clue") == was:
                withheld["clue"] = e["clue"]["text"]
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
                was = e["clue"]["text"]
                enumeration.rewrite_entry(e, cutter(mends[lid][0], was))
                if mends[lid][1] == "count-closed":
                    _keep_count(e["clue"], was, mends[lid][0][1])
                withheld = e.get("annotationWithheld")
                if isinstance(withheld, dict) and withheld.get("clue") == was:
                    # a note written against the text that held the other print: the clue is read again
                    del e["annotationWithheld"]
                    if queued is not None and lid not in queued:
                        queued.append(lid)
                done[lid] = mends[lid][1]
    return done, refused


def _texts(puzzle):
    from groups import entry_id
    return {entry_id(e): e["clue"].get("text") or "" for e in puzzle.get("entries") or ()
            if isinstance(e.get("clue"), dict)}


#: Added to the evidence of a correction row whose printed clue a mend here cut.
ROW_CUT = "; then another light's whole clue was cut out of that reading (tools/mend_run_on_clues.py)"


def moved_rows(pid, before, after, held):
    """The source_clue_wrong rows of `held` that printed a clue this mend cut, as sharded_table.update takes them:
    each now prints the clue as mended, or is dropped (None) when that is the text first served. A row left alone
    would name a clue the file no longer holds (nation-1253 4-down, 22 Dec 2026)."""
    from validate_committed import clue_words, count_off
    changed = {}
    for eid, text in after.items():
        was, row = before.get(eid), held.get(f"{pid}/{eid}")
        if was == text or not row or clue_words(count_off(row[1])) != clue_words(count_off(was)):
            continue
        served, _, why = row
        same = clue_words(count_off(served)) == clue_words(count_off(text))
        changed[f"{pid}/{eid}"] = None if same else [served, text, why + ROW_CUT]
    return changed


def mend_file(path, write=False, annotated=False, queued=None, skipped=None):
    """(done, refused) for the puzzle file at `path`, rewritten when `write` and anything was mended. See
    mend_puzzle for `annotated`, `queued` and `skipped`."""
    path = Path(path)
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    before = _texts(puzzle)
    done, refused = mend_puzzle(puzzle, annotated, skipped, queued)
    if done and write:
        mend_common.save(path, puzzle)
        import sharded_table
        rows = moved_rows(path.stem, before, _texts(puzzle), sharded_table.load("source_clue_wrong"))
        if rows:
            sharded_table.update("source_clue_wrong", rows)
    return done, refused


UNMENDED_HEAD = ("# Clues that hold another light's whole clue, or print on after a bracketed count (an OCR run-on), which "
                 "tools/mend_run_on_clues.py would not cut, and why.\n# puzzle id, light, reason. A snapshot of the last pass (`--unmended`): delete a row once the clue "
                 "is read again.\n")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--annotated", action="store_true",
                    help="mend an annotated puzzle too; a clue whose annotation stays is queued (--write)")
    ap.add_argument("--report", help="write {path: {done, refused}} here")
    ap.add_argument("--unmended", help="write the refusals here as a tsv (puzzle id, light, reason)")
    ap.add_argument("--skip", nargs="*", default=[], help="puzzle ids left alone (another fix is reading them again)")
    args = ap.parse_args(argv)
    report, queue, dropped = {}, {}, 0
    for p in args.paths:
        if Path(p).stem in args.skip:
            continue
        queued, skipped = [], {}
        done, refused = mend_file(p, args.write, args.annotated, queued, skipped)
        dropped += len(skipped)
        if queued:
            queue[Path(p).stem] = queued
        if done or refused:
            report[p] = {"done": done, "refused": refused}
    if args.report:
        mend_common.write_report(args.report, report)
    if args.unmended:
        mend_common.write_unmended(args.unmended, report, "refused", UNMENDED_HEAD)
    status = mend_common.queue_and_settle(queue, report) if args.write else 0
    fixed = sum(1 for r in report.values() if r["done"])
    print(f"{fixed} puzzles {'mended' if args.write else 'mendable'}, "
          f"{sum(1 for r in report.values() if r['refused'])} with a refusal, {dropped} coincidental matches dropped, "
          f"{sum(map(len, queue.values()))} annotated clues queued")
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
