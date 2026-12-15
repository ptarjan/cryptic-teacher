#!/usr/bin/env python3
"""Put back the words a filed newspaper clue lost at its line ends, or borrowed from the clue beside it, where the
page's own cached line readings hold the whole clue.

    python3 tools/mend_garbled_clues.py [--write] [--crops DIR] [--report FILE] [--unmended FILE] PATH [PATH ...]

A scanned page's clue lists were once cut into columns so that a line's last word, or a whole line of the second
list, fell outside its window ("It takes us ages when absorb oxygen in its natural"; 3-down's "Churchman's
fantastic!" with 4-down's word in it). The two line readers kept by the page read (RapidOCR `ch` and `en5`, one
box per printed line, cached as <date>_<number>.<reader>.json under ~/.cache/archive_org_crops/rapid) hold every
line whole. `readings(path)` lays each reader's lines into the page's clues (`segments`: a clue runs from its
number to the count that closes it, a lost number is filled by position when the list's lights and clues are
as many) and `mend_text` compares a filed clue with them.

A clue is mended only where

  * at least two readings give a clue closed by the count the light has (digits equal to the stored enumeration,
    summing to the light's length), so each reading holds the whole clue;
  * those readings carry the SAME edit of the filed words (same place, same words): words the filed text lost
    (an insertion), or a fragment or a borrowed run it holds where they read a whole (a replacement). A filed
    run a replacement drops must be a fragment of the words that replace it ("perts" of "of experts") or a run
    another light's text holds (the clue beside it); a deletion is only that second kind and only of two words or
    more (a lone word both readings lost is a reading's slip, not a splice); and words are never added before a
    clue's own capital first word (a line printed above the clue: an imprint, the clue before);
  * nothing else in the clue is left in dispute: what a reading still differs in from the mended text is a
    single misread word, in one reading only (the other reading and the filed text hold the word).

Anything else is a REFUSAL with its reason, listed, never guessed. Nothing is gated on a year, a paper or a
threshold: a clue the readings do not both hold whole stays as filed.

The text is written through definitions.set_clue_text (italics and an annotation's spans move with it; a clue
whose annotation the new words break is refused, listed), `asPrinted` words the clue no longer holds are dropped, and each
mended light gets a tools/data/source_clue_wrong row [the filed text, the mended text, evidence] (the fix_clue_text
row): a later reread or refile that reads the same garble (file_archive_org_puzzles passes the raw reading through
fetch_puzzle.source_clue) writes the mended words back. An annotated clue is mended too when its quotes fit the
new words (the report marks them), and --write queues it for a redo (shape_queue.TEXT_MENDED): its hint prose was
written against the garbled text.
"""
import argparse
import difflib
import json
import os
import re
import sys
from pathlib import Path

import dashes
import quotes
from clue_text import as_digits
from groups import entry_id

READERS = ("ch", "en5")
CROPS = Path(os.path.expanduser("~/.cache/archive_org_crops"))

#: A clue's number at the head of a line, spaced or glued to its first word ("9Acknowledge", "3...it's"); not an
#: ordinal ("1st") nor a figure inside the clue.
NUMBERED = re.compile(r"^\s*(\d{1,2})(?:\s+(?=\S)|(?=[A-Z\"'‘“(.…]))(.*)$")
#: The count that closes a clue, as a reader garbles it ("(S-4)", "(9", a lost bracket); group 1 its characters.
COUNT_END = re.compile(r"[(（]\s*([\dSsIlOo][\dSsIlOo,\-–.\s'’]*?)\s*[)）]?\s*$")
#: A line holding only a count (its bracket lost: "7", "(5)").
COUNT_LINE = re.compile(r"^[(（]?\s*([\dSsIlOo][\dSsIlOo,\-–.\s]*?)\s*[)）]?$")
#: How far a continuation line may run past the right of its column's numbered lines (it is set in from the number).
INDENT = 40
HEADING = re.compile(r"^\W*(across|down)\W*$", re.IGNORECASE)


def reading_lines(words):
    """[(x1, y1, x2, y2, text)] of a reader's cached boxes (every window pooled), a clue's number box merged
    with the text box on its line, a line two windows both read once."""
    seen, boxes = [], []
    for w in words:
        if len(w) != 5 or not isinstance(w[4], str) or not w[4].strip():
            continue
        x1, y1, x2, y2, text = w
        if any(abs(x1 - b[0]) < 6 and abs((y1 + y2) - (b[1] + b[3])) < 10 and abs(x2 - b[2]) < 30 for b in seen):
            continue
        seen.append((x1, y1, x2, y2))
        boxes.append((x1, y1, x2, y2, text.strip()))
    lone = {i for i, b in enumerate(boxes) if re.fullmatch(r"\d{1,2}", b[4])}
    merged, used = [], set()
    for i in sorted(lone):
        b = boxes[i]
        cands = [(j, t) for j, t in enumerate(boxes) if j not in lone and j not in used and t[0] >= b[0]
                 and t[0] - b[2] < 60 and min(b[3], t[3]) - max(b[1], t[1]) > 0.5 * min(b[3] - b[1], t[3] - t[1])]
        if cands:
            j, t = min(cands, key=lambda c: c[1][0])
            used.update((i, j))
            merged.append((b[0], min(b[1], t[1]), max(b[2], t[2]), max(b[3], t[3]), f"{b[4]} {t[4]}"))
    keep = [b for i, b in enumerate(boxes) if i not in used]
    return sorted(keep + merged, key=lambda b: (b[1] + b[3]))


def plain_lines(text):
    """The lines of a reading with no places (a vision model's reply), set down the page in order."""
    return [(0, 30 * i, 100, 30 * i + 20, line.strip()) for i, line in enumerate(text.splitlines()) if line.strip()]


def _count_of(chars):
    """The digits of a count read as `chars` ("S-4" is [5, 4]), or None."""
    got = [int(n) for n in re.findall(r"\d+", as_digits(chars.replace("s", "S")))]
    return got or None


def _numbered(line, most):
    """Whether `line` opens on a clue number a puzzle of `most` numbers has."""
    m = NUMBERED.match(line[4])
    return bool(m) and 1 <= int(m.group(1)) <= most


def _columns(lines, most=99):
    """[[line]] the lines in the columns the clue numbers start, each read top to bottom. A line that starts
    where no column of numbered lines does, or runs past the right of its column's numbered lines (an article
    beside the lists), is left out, and so is a column whose numbers do not climb (an article's figures)."""
    heads = sorted(b[0] for b in lines if _numbered(b, most))
    if len(heads) < 3:
        return []
    lefts, group = [], [heads[0]]
    for x in heads[1:]:
        if x - group[-1] > 100:
            lefts.append(min(group))
            group = []
        group.append(x)
    lefts.append(min(group))
    cols = [[] for _ in lefts]
    for b in lines:
        i = max((k for k, left in enumerate(lefts) if left <= b[0] + 15), default=None)
        if i is not None:
            cols[i].append(b)
    # A column ends where its numbered lines do: a line running past that is another text (an article's).
    for i, col in enumerate(cols):
        nums = [int(NUMBERED.match(b[4]).group(1)) for b in col if _numbered(b, most)]
        edge = max((b[2] for b in col if _numbered(b, most)), default=0) + INDENT
        climbs = sum(a < b for a, b in zip(nums, nums[1:]))
        cols[i] = [b for b in col if b[2] <= edge] if climbs * 4 >= 3 * (len(nums) - 1) else []
    return [sorted(c, key=lambda b: b[1] + b[3]) for c in cols]


def segments(lines, most=99):
    """{"across": [(number or None, text, count)], "down": [...]}: each clue of a reading's lists, in page
    order. A clue runs from its numbered line to the line that ends on its count; a clue whose count (or
    number) the reader lost has `count` None (or number None) and is kept for its place in the list."""
    out = {"across": [], "down": []}
    way, last, cur, headed = "across", 0, None, False

    def close(count):
        nonlocal cur
        if cur is not None:
            n, parts = cur
            out[way].append((n, " ".join(parts), count))
        cur = None

    for col in _columns(lines, most):
        for x1, _y1, _x2, _y2, text in col:
            if (h := HEADING.match(text)):
                close(None)
                way, last, headed = h.group(1).lower(), 0, True
                continue
            if not last and not out[way] and re.match(r"^[Il|]\s+(?=[A-Z])", text):
                text = "1" + text[1:]       # a list's first number, read as a letter
            m = NUMBERED.match(text) if _numbered((0, 0, 0, 0, text), most) else None
            if m:
                close(None)
                n = int(m.group(1))
                if n < last and not headed and way == "across":
                    way = "down"
                last, cur, text = n, (n, []), m.group(2)
            elif cur is None:
                cur = (None, [])
            lone = COUNT_LINE.match(text)
            if lone and cur[1] and _count_of(lone.group(1)):
                close(_count_of(lone.group(1)))
                continue
            end = COUNT_END.search(text)
            if end and _count_of(end.group(1)):
                cur[1].append(text[:end.start()].strip())
                close(_count_of(end.group(1)))
            else:
                cur[1].append(text)
    close(None)
    for k, rows in out.items():
        out[k] = [r for r in rows if r[0] is not None or r[2] is not None]
    return out


def clue_text(text):
    """A reading's clue as the filed text is written (ocr_clues.clean joins the line ends)."""
    import ocr_clues
    return dashes.normal(ocr_clues.clean(re.sub(r"\s+", " ", text).strip()))


def laid(listing, lights):
    """{light id: (text, count)} the clues of one reading `listing` (segments) hold for `lights`, a list of
    (id, number, direction, length): by number where it was read, and by place where the list holds as many
    clues as the puzzle has lights and every number read agrees with its place."""
    got = {}
    for way in ("across", "down"):
        mine = sorted((l for l in lights if l[2] == way), key=lambda l: l[1])
        rows = listing.get(way) or []
        head = rows[:len(mine)]
        if len(head) == len(mine) and all(r[0] in (None, l[1]) for r, l in zip(head, mine)):
            for r, l in zip(head, mine):
                got[l[0]] = (r[1], r[2])
            continue
        for l in mine:
            same = [r for r in rows if r[0] == l[1]]
            if len(same) == 1:
                got[l[0]] = (same[0][1], same[0][2])
    return got


def readings(key, crops=None, most=99):
    """{reader: segments} of the cached readers of page `key` ("1987-10-24_326") that hold a clue list."""
    out = {}
    for which in READERS:
        path = Path(crops or CROPS) / "rapid" / f"{key}.{which}.json"
        if not path.exists():
            continue
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        best = None
        for o in [d, *(d.get("more") or [])]:
            # one window at a time: windows overlap, and a line two of them read twice reads two ways
            listing = segments(reading_lines(o.get("words") or []), most)
            score = len(listing["across"]) + len(listing["down"]) if listing["across"] and listing["down"] else 0
            if score and (best is None or score > best[0]):
                best = (score, listing)
        if best:
            out[which] = best[1]
    return out


def reply_listing(texts, most=99):
    """The segments of a vision model's replies (its ACROSS list, then its DOWN list), whole text each."""
    return segments(plain_lines("\n".join(texts)), most)


def _key(token):
    return re.sub(r"[^a-z0-9]", "", token.lower())


def units(text):
    """[(key, words)] of a clue: each word that has letters or figures, with the marks that stand alone before
    or after it (an ellipsis, a dash) so an edit moves them with it."""
    out, lead = [], []
    for tok in text.split():
        k = _key(tok)
        if k:
            out.append([k, [*lead, tok]])
            lead = []
        elif out:
            out[-1][1].append(tok)
        else:
            lead.append(tok)
    return [(k, " ".join(w)) for k, w in out]


def edits(filed, reading):
    """[(i1, i2, words, units)] how `reading`'s units differ from `filed`'s: filed units i1..i2 stand for
    the reading's `units`, whose keys are `words`."""
    a, b = [u[0] for u in filed], [u[0] for u in reading]
    ops = difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes()
    return [(i1, i2, tuple(b[j1:j2]), tuple(reading[j1:j2])) for tag, i1, i2, j1, j2 in ops if tag != "equal"]


def _fragment(gone, new):
    """Whether each word of the filed run `gone` is the tail ("perts" of "experts": the head went with the line before) or the head
    ("fi" of "finest?", "me" of "melted": a window's right edge cut the word) of one of the words `new` that stand for it, not a
    word split again ("want ed" for "wanted")."""
    return bool(new) and all(k and any(k != n and (n.endswith(k) or n.startswith(k)) for n, _ in new) for k, _ in gone)


def _words(new, rival_keys):
    """Whether every unit of `new` is a word the lexicon holds, a figure, or one another light prints: a reading's
    stray letters ("digl", "pos sibly") are no words to write."""
    import ocr_clues
    known = {k for r in rival_keys for k in r}
    for key, text in new:
        parts = [p for p in re.sub(r"[^\w'-]", "", quotes.straight(text)).split("-") if p]
        if key not in known and not (parts and all(p.isdigit() or ocr_clues.is_word(p.lower()) for p in parts)):
            return False
    return True


def _borrowed(gone, rivals):
    """Whether the filed run `gone` runs through another light's text in a row."""
    keys = [k for k, _ in gone]
    return bool(keys) and any(keys == r[i:i + len(keys)] for r in rivals for i in range(len(r) - len(keys) + 1))


def _agreed(got):
    """The edits at least two readings (each a list of `edits`) make alike, by place and words, in place order."""
    seen = {}
    for g in got:
        for e in g:
            seen.setdefault(e[:3], [e, 0])[1] += 1
    return sorted((e for e, n in seen.values() if n >= 2), key=lambda e: (e[0], e[1]))


def _disputed(mended, reads):
    """Why the readings still differ from the `mended` units in more than a misread word of one reading, or None."""
    spans = []
    for r in reads:
        for i1, i2, words, _ in edits(mended, r):
            if i2 - i1 != len(words) or not words:
                return f"a reading still differs: {[w for _, w in mended[i1:i2]]} against {list(words)}"
            if any(i1 < b and a < i2 for a, b in spans):
                return "two readings differ from the mended clue in one place"
            spans.append((i1, i2))
    return None


def mend_text(text, held, rivals=()):
    """(new text, why): `text`, a filed clue, put right by the readings in `held` ([clue text of each reading
    that holds the whole clue]); new text None when it stays, and `why` says so. `rivals` are the texts of the
    puzzle's other lights."""
    if len(held) < 2:
        return None, "fewer than two readings hold the whole clue"
    filed = units(text)
    rival_keys = [[k for k, _ in units(r)] for r in rivals]
    reads = [units(h) for h in held]
    got = [edits(filed, r) for r in reads]
    if not any(got):
        return None, "the readings hold the filed words"
    agreed = _agreed(got)
    if not agreed:
        return None, "the readings differ from the filed words only where they differ from each other"
    last = 0
    taken = {k for i1, i2, _, _ in agreed for k, _ in filed[i1:i2]}
    if taken & {k for _, _, w, _ in agreed for k in w}:
        return None, "the readings agree on a reordering, not on words lost"
    mine = {k for k, _ in filed}
    for i1, i2, words, new in agreed:
        gone = filed[i1:i2]
        if any(k.isdigit() and k not in mine for k in words):
            return None, f"readings agree on a figure {[w for w in words if w.isdigit()]} the filed clue lacks: another clue's number"
        if gone and new and "".join(k for k, _ in gone) == "".join(words):
            return None, "the readings differ from the filed words only in their spacing"
        if not _words(new, rival_keys):
            return None, f"readings agree on {[w for _, w in new]}, which are not all words"
        if i1 < last:
            return None, "two agreed edits overlap"
        last = i2
        if gone and new and not _fragment(gone, new) and not _borrowed(gone, rival_keys):
            return None, f"readings agree on {[w for _, w in new]} for {[w for _, w in gone]}, neither a fragment nor a borrowed run"
        if gone and not new and (len(gone) < 2 or not _borrowed(gone, rival_keys)):
            return None, f"readings agree to drop {[w for _, w in gone]}: a lone word both lost, or words no other light holds"
        if new and not gone and i1 == 0 and filed[0][1][:1].isupper():
            return None, f"readings agree on {[w for _, w in new]} before the clue's capital: a line printed above it"
    mended = list(filed)
    for i1, i2, words, new in reversed(agreed):
        mended[i1:i2] = list(new)
    why = _disputed(mended, reads)
    if why:
        return None, why
    return " ".join(w for _, w in mended), None


def light_listing(texts):
    """The segments of one-clue replies, {light id: its text "N words (count)"} (a close-up of one clue's lines, which reply_listing's
    lists cannot place: a list that opens at number 22 is no list): each clue under its own direction with the count it closes on."""
    out = {"across": [], "down": []}
    for lid, text in texts.items():
        m = NUMBERED.match(text.strip())
        c = COUNT_END.search(m.group(2)) if m else None
        if not c or int(m.group(1)) != int(lid.split("-")[0]):
            continue
        out["across" if lid.endswith("across") else "down"].append((int(m.group(1)), m.group(2)[:c.start()].strip(), _count_of(c.group(1))))
    return out


def _lights(puzzle):
    return [(entry_id(e), e["number"], e["direction"], e.get("length") or 0)
            for e in puzzle.get("entries") or ()]



def closes(e, count):
    """Whether `count` (the digits a clue's last line closes on) is the light `e`'s own: its enumeration's digits (summing to its
    length), or, where the file kept no enumeration (an early Telegraph clue, a Nation one), digits that sum to its length."""
    want = [int(n) for n in re.findall(r"\d+", (e.get("clue") or {}).get("enumeration") or "")]
    if not count or "group" in e:
        return False
    if want:
        return count == want and sum(want) == (e.get("length") or sum(want))
    return bool(e.get("length")) and sum(count) == e["length"]


def held_clues(puzzle, listings):
    """{light id: {reading: clue text}} of the readings (`listings`, {name: segments}) that hold the light
    whole: a reading's clue counts when its closing count is the light's own (`closes`)."""
    lights = _lights(puzzle)
    byid = {entry_id(x): x for x in puzzle["entries"]}
    out = {}
    for name, listing in listings.items():
        for lid, (text, count) in laid(listing, lights).items():
            if closes(byid[lid], count):
                out.setdefault(lid, {})[name] = clue_text(text)
    return out


def plan(puzzle, listings):
    """({light id: (new text, {reading: its clue})}, {light id: why not}) for `puzzle` read against `listings`
    ({reading name: segments})."""
    held = held_clues(puzzle, listings)
    texts = {entry_id(e): (e.get("clue") or {}).get("text") or "" for e in puzzle.get("entries") or ()}
    mends, refused = {}, {}
    for lid, reads in held.items():
        new, why = mend_text(texts[lid], list(reads.values()), [t for k, t in texts.items() if k != lid])
        if new is not None and new != texts[lid]:
            mends[lid] = (new, reads)
        elif why and why not in ("the readings hold the filed words",):
            refused[lid] = why
    return mends, refused


def _spelled(text):
    """A clue's letters and figures run together: two readings spell a clue alike when these are equal, however each spaced it."""
    return "".join(k for k, _ in units(text))


def _closing(e, text):
    """`text` of light `e` as a one-clue reading's line, "N words (count)", for light_listing."""
    count = (e.get("clue") or {}).get("enumeration") or e.get("length") or ""
    return f"{e['number']} {text} ({count})"


def pooled(puzzle, crops=None):
    """{light id: {reader: [clue text, the longest first]}}: every clue of every cached window of each reader that is the light's
    (by number, or by place where the window's list holds as many clues as the puzzle has lights) and closes on its count
    (`closes`). `readings` keeps one window a reader, the one with most clues in both lists, and a column window cut at its right
    edge can be that one: the clue stands whole in another window of the same print (CUT_POOL)."""
    key = f"{puzzle['date']}_{puzzle['number']}"
    most = max(e["number"] for e in puzzle["entries"])
    lights = _lights(puzzle)
    byid = {entry_id(e): e for e in puzzle["entries"]}
    out = {}
    for which in READERS:
        path = Path(crops or CROPS) / "rapid" / f"{key}.{which}.json"
        if not path.exists():
            continue
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            continue
        for o in [d, *(d.get("more") or [])]:
            listing = segments(reading_lines(o.get("words") or []), most)
            rows = {lid: [r] for lid, r in laid(listing, lights).items()}
            for way in listing:
                for n, text, count in listing[way]:
                    for lid, number, _, _ in lights:
                        if number == n:
                            rows.setdefault(lid, []).append((text, count))
            for lid, found in rows.items():
                for text, count in found:
                    if closes(byid[lid], count):
                        out.setdefault(lid, {}).setdefault(which, set()).add(clue_text(text))
    return {lid: {w: sorted(ts, key=lambda t: (-len(_spelled(t)), t)) for w, ts in by.items()} for lid, by in out.items()}


def _extra_real(new, filed):
    """Whether every word of the mended clue `new` that the `filed` clue lacks is a word of the lexicon (`_words`): a stray letter, a
    scrap ("st", "oe") or a figure the readers print where the page has none is the page's noise, not what the filed clue lost."""
    have = [k for k, _ in units(filed)]
    extra = []
    for k, w in units(new):
        if k in have:
            have.remove(k)
        else:
            extra.append((k, w))
    # a lone capital or a lone letter other than "a" is a misread mark (a clue's number read "I"), not a word the clue lost
    return _words(extra, []) and all(len(k) > 1 or k == "a" for k, _ in extra)


def _lost_words(filed, reading):
    """Whether `reading` differs from the `filed` clue only by words the filed one lost (an insertion) or cut short at a window's edge
    (a fragment of a word the reading holds whole): no word of the filed clue is dropped or swapped for another, so a reading's slip
    in a word both hold ("Music"/"Musie", "boy"/"hoy") is no cut clue."""
    return all(i1 == i2 or (words and _fragment(filed[i1:i2], new)) for i1, i2, words, new in edits(filed, reading))


def _settling(pool, lid, filed, rivals):
    """[(new clue, reading text, reader)] the whole mend would write over light `lid`'s `filed` clue from a pooled reading of
    `pool` ({light id: {reader: [text]}}) were a second reading to spell it. The reading goes in twice, as the two readings
    mend_text compares: the close-up (spelled alike) is to be the second."""
    by = pool.get(lid) or {}
    made = []
    for who in sorted(by):
        for t in by[who]:
            if _spelled(t) != _spelled(filed) and _lost_words(units(filed), units(t)):
                new, _ = mend_text(filed, [t, t], rivals)
                if new is not None and new != filed and _extra_real(new, filed):
                    made.append((new, t, who))
    return made


def cut_clues(puzzle, pool):
    """{light id: (reader, its clue)} of each filed clue that a pooled clue of one reader (any window: `pooled`) would have the whole mend
    rewrite, were a second reading to spell it (CUT_CLOSEUP): the extra words real, the new words fitting the clue's annotation, no
    word still in dispute. The longest rewrite stands. The caller asks a close-up and mends only where it spells that clue."""
    texts = {entry_id(e): (e.get("clue") or {}).get("text") or "" for e in puzzle.get("entries") or ()}
    byid = {entry_id(e): e for e in puzzle.get("entries") or ()}
    out = {}
    for lid in pool:
        for new, t, who in sorted(_settling(pool, lid, texts.get(lid, ""), [x for k, x in texts.items() if k != lid]),
                                  key=lambda m: -len(m[0])):
            done, _, _ = mend_puzzle(json.loads(json.dumps(puzzle)), settled_listings({lid: _closing(byid[lid], t)}, (who, "close-up")),
                                     only={lid})
            if lid in done:
                out[lid] = (who, t)
                break
    return out


def settled_listings(texts, names=("ch", "en5")):
    """{name: segments} that hold each light of `texts` ({light id: "N words (count)"}) once under each of `names`: two readings that
    spell it alike."""
    return {n: light_listing(texts) for n in names}


def cut_mend(puzzle, replies, skip=(), crops=None):
    """({light: (was, now, annotated)}, {light: why left}, rows) after `puzzle` is mended in place at each light of `replies` ({light: a
    close-up's text}) that CUT_CLOSEUP asked about (`cut_clues`) and whose close-up the caller has found to spell that pooled clue
    letter for letter: the close-up and the reader are the two readings. Not the lights of `skip`."""
    byid = {entry_id(e): e for e in puzzle.get("entries") or ()}
    done, left, rows = {}, {}, []
    for lid, (who, t) in sorted(cut_clues(puzzle, pooled(puzzle, crops)).items()):
        if lid in replies and lid not in skip:
            d, l, r = mend_puzzle(puzzle, settled_listings({lid: _closing(byid[lid], t)}, (who, "close-up")), only={lid})
            done.update(d)
            left.update(l)
            rows += r
    return done, left, rows


EVIDENCE = ("the cached line readings {names} each hold the whole clue as {text!r} and carry the same words "
            "the feed text dropped or borrowed at its line ends")


def mend_puzzle(puzzle, listings, only=None):
    """Mend `puzzle` in place from `listings`: ({light: (was, now, annotated)}, {light: why left}, [(row key, was, now, readings)]).
    With `only` (light ids) no other light is mended."""
    import definitions
    done, left, rows = {}, {}, []
    mends, refused = plan(puzzle, listings)
    left.update(refused)
    for e in puzzle.get("entries") or ():
        lid = entry_id(e)
        if lid not in mends or (only is not None and lid not in only):
            continue
        new, reads = mends[lid]
        was = e["clue"]["text"]
        trial = json.loads(json.dumps(e))
        try:
            definitions.set_clue_text(trial, new, f"{puzzle['id']} {lid}")
        except ValueError as err:
            left[lid] = f"its annotation does not fit the new words: {err}"
            continue
        e.clear()
        e.update(trial)
        clue = e["clue"]
        if clue.get("asPrinted"):
            kept = [t for t in clue["asPrinted"] if t in new.split()]
            if kept:
                clue["asPrinted"] = kept
            else:
                del clue["asPrinted"]
        done[lid] = (was, new, isinstance(e.get("annotation"), dict))
        rows.append((f"{puzzle['id']}/{lid}", was, new, ", ".join(sorted(reads))))
    return done, left, rows


def evidence(names, text):
    """A row's evidence: opens validate_committed.PAGE_READINGS, which lets the row change more words than an OCR
    misread may (OCR_MISREAD_EDITS): the page's own line readings hold the clue whole."""
    import validate_committed
    return validate_committed.PAGE_READINGS + EVIDENCE.format(names=names, text=text)


def file_rows(rows):
    """Put each mend into tools/data/source_clue_wrong as [served text, printed, evidence], the served text of a
    row already there kept (fix_clue_text's rule), so a re-fetch or reread of the same garble writes the mend."""
    import sharded_table
    held = sharded_table.load("source_clue_wrong")
    changed = {k: [held.get(k, [was])[0], new, evidence(names, new)] for k, was, new, names in rows}
    sharded_table.update("source_clue_wrong", changed)


def mend_file(path, write=False, crops=None, replies=()):
    """(done, left) for the puzzle file at `path`; the file and its rows written when `write`. `replies` are
    the texts of vision-model replies that read the page's lists: one more reading."""
    import fetch_puzzle
    import json_merge
    path = Path(path)
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    key = f"{puzzle['date']}_{puzzle['number']}"
    most = max(e["number"] for e in puzzle["entries"])
    listings = readings(key, crops, most)
    if replies:
        listings["vision-model reply"] = reply_listing(replies, most)
    if len(listings) < 2:
        return {}, {"*": "fewer than two cached readings of the page's lists"}
    done, left, rows = mend_puzzle(puzzle, listings)
    if done and write:
        json_merge.save_puzzle(path, puzzle)
        fetch_puzzle.write_shim(path, puzzle)
        file_rows(rows)
    return done, left


def queued(report):
    """{puzzle id: [clue key]} of the annotated lights a report's mends reworded."""
    out = {}
    for path, r in report.items():
        keys = [n + direction[:1] for n, _, direction in (lid.partition("-") for lid, d in r["done"].items() if d[2])]
        if keys:
            out[Path(path).stem] = keys
    return out


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--reply", action="append", default=[], metavar="FILE",
                    help="a vision model's reply holding the page's lists (ACROSS file, then DOWN file): one more reading")
    ap.add_argument("--crops", help="the archive_org_crops directory (default ~/.cache/archive_org_crops)")
    ap.add_argument("--report", help="write {path: {done, left}} here")
    ap.add_argument("--unmended", help="write the lights left as a tsv (puzzle id, light, reason)")
    args = ap.parse_args(argv)
    report = {}
    for p in args.paths:
        done, left = mend_file(p, args.write, args.crops, [Path(f).read_text(encoding="utf-8") for f in args.reply])
        if done or left:
            report[p] = {"done": done, "left": left}
    redo = queued(report)
    status = 0
    if args.write and redo:
        import mend_run_on_clues
        import requeue_drift
        import shape_queue
        mend_run_on_clues.queue_clues(redo, shape_queue.TEXT_MENDED)
        status = requeue_drift.settle_after_mend([p for p in report if Path(p).stem in redo], redo)
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    if args.unmended:
        rows = sorted((Path(p).stem, lid, why) for p, r in report.items() for lid, why in r["left"].items())
        Path(args.unmended).write_text("".join("\t".join(r) + "\n" for r in rows), encoding="utf-8")
    print(f"{sum(1 for r in report.values() if r['done'])} puzzles {'mended' if args.write else 'mendable'}, "
          f"{sum(len(r['done']) for r in report.values())} clues "
          f"({sum(d[2] for r in report.values() for d in r['done'].values())} annotated), "
          f"{sum(len(r['left']) for r in report.values())} left")
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
