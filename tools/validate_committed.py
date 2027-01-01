"""Checks of validate_annotations.py that read a clue or its text against what is committed: markup, groups, spelling, unchanged rows, abbreviation notes.

Moved out of validate_annotations.py unchanged; that module re-exports every name here.
"""

import contextlib
import difflib
import json
import re
import subprocess
import definitions
import enumeration
import full_squares
import furniture_words
import groups
import heading_words
import label_words
import preamble_rows
import provenance
import sharded_table
import web_clue_proof
from source_rows import corrected_clue, source_clue
from source_rows import SOURCE_CLUE_WRONG
from puzzle_io import clue_words, has_words, links_printed, names_leaders, prints_no_line
from groups import entry_id

from validate_base import ROOT

#: A tag, an entity, or a tag's remnant with its "<" lost to a reader that
#: began mid-tag: genius's article reader filed ` class="dcr-47amn7">` as
#: the preamble of 25 puzzles.
MARKUP_RE = re.compile(r"</?[a-zA-Z][^>]*>|&(?:[a-zA-Z]+|#\d+);"
                       r"|\b(?:class|style|id|href|src|data-[\w-]+)\s*=\s*[\"'][^\"']*[\"']"
                       r"|\bdcr-[a-z0-9]{4,}\b")
# Bytes 0x80-0x9F are punctuation in Windows-1252 and unprintable control
# codes in Unicode, so a source decoded as latin-1 turns every dash and curly
# quote into one of these and the browser draws a box. Some of them reached
# the site. Repairing them is a lookup, so the message carries it.
CP1252_C1 = {0x82: "\u201a", 0x83: "\u0192", 0x84: "\u201e", 0x85: "\u2026",
             0x86: "\u2020", 0x87: "\u2021", 0x88: "\u02c6", 0x89: "\u2030",
             0x8b: "\u2039", 0x91: "\u2018", 0x92: "\u2019", 0x93: "\u201c",
             0x94: "\u201d", 0x95: "\u2022", 0x96: "\u2013", 0x97: "\u2014",
             0x99: "\u2122", 0x9b: "\u203a"}
C1_RE = re.compile(r"[\x80-\x9f\ufffd]")


def verbatim_hint(fragment, clue):
    """What to say when a fragment is not verbatim in its clue: the clue's own
    spelling of it (definitions.respell), or the clue words its words skip."""
    spelt = definitions.respell(str(fragment), clue)
    if spelt != fragment:
        return (f" — the clue spells it {spelt!r}: copy it from the file rather "
                f"than retyping it")
    misread = respelt_words(str(fragment), clue)
    if misread:
        return (f" — the clue prints {' and '.join(f'{c!r} where this has {f!r}' for c, f in misread)}. "
                f"Quote the clue as it stands; if the page prints your word and the "
                f"clue is misread, give the entry `printedClue`: [\"<clue as printed, "
                f"no count>\", \"OCR misread: <what the wordplay needs>\"]")
    skipped = skipped_words(str(fragment), clue)
    if skipped:
        return (f" — its words are not consecutive in the clue, which prints "
                f"{' and '.join(map(repr, skipped))} between them. Quote one unbroken "
                f"run of clue words; the words between are their own block, "
                f"indicator or link word")
    return (" — copy it character for character from the clue, which is the "
            "only text it may be")


def respelt_words(fragment, clue):
    """[(clue word, fragment word)] where `fragment` is a run of clue words
    with one or two of them spelt a letter or two differently ("jumbled" for
    the clue's "iumbled"): a clue misread, or retyped. [] otherwise."""
    fold = lambda w: w.translate(definitions.LOOKALIKES).casefold()
    want = definitions.WORD.findall(fragment)
    words = definitions.WORD.findall(clue)
    for k in range(len(words) - len(want) + 1):
        pairs = [(c, f) for c, f in zip(words[k:k + len(want)], want) if fold(c) != fold(f)]
        if pairs and len(pairs) <= 2 and len(pairs) < len(want) + (len(want) == 1) and all(
                len(f) > 2 and difflib.SequenceMatcher(None, fold(c), fold(f)).ratio() >= 0.75
                for c, f in pairs):
            return pairs
    return []


def skipped_words(fragment, clue):
    """The clue words between `fragment`'s words, where its words are clue
    words in clue order with others between them: the fewest skipped of any
    such reading. [] when there is no such reading."""
    fold = lambda w: w.translate(definitions.LOOKALIKES).casefold()
    want = [fold(w) for w in definitions.WORD.findall(fragment)]
    words = list(definitions.WORD.finditer(clue))
    best = None
    for k in range(len(words)):
        at, gaps = k, []
        for j, w in enumerate(want):
            start = at
            while at < len(words) and fold(words[at].group()) != w:
                at += 1
            if at == len(words) or (j == 0 and at != k):
                break
            if at > start and j:
                gaps.append(clue[words[start].start():words[at - 1].end()])
            at += 1
        else:
            if want and gaps and (best is None or len(gaps) < len(best)):
                best = gaps
    return best or []


def is_pointer_text(e):
    """Is entry e's clue a bare pointer ("See 17", counted or not)?"""
    return groups.is_pointer(e["clue"].get("text", ""), counted=True)


def check_line_groups(puzzle, errors):
    """A linked answer over clue lines (`offGrid`): its `group` names its own line and others there are, and those
    carry no hint and no group. A line that is only "See N", for one line and no other, is linked."""
    lines, carried = dict(groups.off_grid(puzzle)), set()
    for cid, item in lines.items():
        group = item.get("group")
        if not group:
            continue
        if cid not in group or len(set(group)) < 2 or len(set(group)) != len(group) or any(g not in lines for g in group):
            errors.append(f"{cid}: group {group} must name this line and one or more other clue lines there are, once each")
            continue
        for other in group:
            if "alsoAnswers" in lines[other] or other in carried:
                errors.append(f"{cid}: group {group} names {other}, which holds several answers or is in another group")
            if other == cid:
                continue
            carried.add(other)
            if any(key in lines[other] for key in (*groups.HINT_KEYS, "group")):
                errors.append(f"{other}: carries on {cid}'s answer, so the hint and the group are {cid}'s alone")
    links, _ = groups.pointed_lines(puzzle)
    for lead, group in links.items():
        if not any(key in lines[cid] for cid in group for key in groups.HINT_KEYS):
            errors.append(f"{group[1]}: only points at {lead}, whose group must name both (groups.link_pointed_lines)")


def check_groups(puzzle, errors):
    """A linked answer is one answer over several lights. Its leader carries
    `group`, the answer's lights in word order, and the whole annotation;
    every other light carries neither a group nor an annotation. No group at
    all is the ordinary case: the entry is its own answer.

    The leader is the light that prints the clue, and it is first in its
    group unless the paper printed the clue on a later light of the answer:
    cryptic-21673 prints VESTED INTEREST's clue at 26-across, so 26-across
    holds ["25-across", "26-across"]. Each light before such a leader prints
    no clue of its own (blank, or a pointer), or is named in `selfClued`
    (cryptic-23821's 23-down RIGHT has its own clue and also starts 22-across's
    RIGHT AS RAIN).

    A light may continue more than one answer, and then it is in more than one
    group, but only when its own clue names more than one leader. Cryptic
    28,687's 1-down is CLUB, the second word of both GOLDFISH CLUB (8,4) at
    19-down and MONDAY CLUB (6,4) at 22-down, and reads "See 19, 22". A
    continuation naming one leader is in one group: Cyclops 683's 23-down reads
    "see 9ac.", so 11-across listing it too is an error. The count lives in
    puzzle_io.names_leaders on leaders_named, which prune_one_sided_members asks too, so the
    fetcher and this check exempt the same clues. A light the page prints no
    line for names no leader and contradicts none: Listener 3796's 4-down is in
    the chains headed at 1-across and 19-down, whose own printed heads list it. One whose line names a single leader may end
    two answers where each of their clues prints its link (puzzle_io.links_printed: Listener 946).
    Several clues of one leader are one leader named: cryptic-20514's 3-down heads three clues
    that all run through 4-down, and its tails read "See 3".

    A light may hold a plain clue of its own and further linked ones
    (alsoLeads, with no group on the entry): listener-1418's 25-across is "Site
    of mineral spring (3)" and also starts 25-1-52. That clue has words of its
    own; where the light prints none, the linked clue is the light's own.
    """
    check_line_groups(puzzle, errors)
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    held_by = {}
    for e in puzzle["entries"]:
        also = e.get("alsoLeads") or []
        if also and not e.get("group") and not e["clue"].get("unsourced") and (
                is_pointer_text(e) or not has_words(e["clue"].get("text", ""))):
            errors.append(f"{entry_id(e)}: alsoLeads with no group, and no clue of the light's own "
                          f"({e['clue'].get('text', '')!r}). A light's first linked answer is its own "
                          f"clue and group; alsoLeads holds the rest")
        seen = [e.get("group")]
        for k, item in enumerate(also):
            if not item.get("group"):
                errors.append(f"{entry_id(e)}: alsoLeads[{k}] has no group. It is a linked answer's "
                              f"clue, and names the lights that answer runs through")
                continue
            if item["group"] in seen:
                errors.append(f"{entry_id(e)}: alsoLeads repeats the group {item.get('group')}. "
                              f"Each linked answer it starts is listed once")
            seen.append(item["group"])
    for e, holder in groups.linked(puzzle["entries"]):
        group = holder["group"]
        if len(set(group)) < 2:
            errors.append(f"{entry_id(e)}: group {group} must name two or more "
                          f"different lights. A clue that is its own answer "
                          f"carries no group at all.")
            continue
        if entry_id(e) not in group:
            errors.append(f"{entry_id(e)}: group {group} does not name this entry. "
                          f"Only the leader carries the group, and it is one of its lights")
            continue
        clued = groups.self_clued(holder)
        for gid in sorted(clued - set(group) | (clued & {entry_id(e)})):
            errors.append(f"{entry_id(e)}: selfClued names {gid}, which is not another "
                          f"light of its group {group}")
        if holder is not e:
            # A shared head's further clue (alsoLeads): its group starts on its light (a shared
            # head prints its own number first), and it is a clue with words, not a pointer.
            if group[0] != entry_id(e):
                errors.append(f"{entry_id(e)}: alsoLeads group {group} does not start on this light. "
                              f"A shared head prints its own number first")
            if is_pointer_text(holder) or not has_words(holder["clue"].get("text", "")):
                errors.append(f"{entry_id(e)}: an alsoLeads clue has no words of its own "
                              f"({holder['clue'].get('text', '')!r}); it must be the clue the paper "
                              f"printed under this head, not a pointer")
        if group[0] != entry_id(e):
            if is_pointer_text(holder) or not has_words(holder["clue"].get("text", "")):
                errors.append(f"{entry_id(e)}: group {group} starts on another light, "
                              f"but this entry prints no clue to lead it from. A group "
                              f"starts with its leader unless the paper printed the "
                              f"clue on a later light")
            for gid in group[:group.index(entry_id(e))]:
                other = by_id.get(gid)
                if other is None or gid in clued:
                    continue
                if has_words(other["clue"].get("text", "")) and not is_pointer_text(other):
                    errors.append(f"{entry_id(e)}: group {group} starts on {gid}, whose "
                                  f"clue is a clue of its own. A leader prints its clue "
                                  f"on a later light only when the answer's first light "
                                  f"prints none (blank, or \"See N\"), or names that "
                                  f"light in selfClued")
        for gid in dict.fromkeys(group):
            if gid == entry_id(e):
                continue                  # the leader, or an answer that repeats it
            other = by_id.get(gid)
            if other is None:
                errors.append(f"{entry_id(e)}: group names {gid}, which is not in this puzzle")
                continue
            if gid in clued:
                # An answer of its own that this one also runs through: it
                # keeps its own clue (cryptic-21893's THERE in BATTLE HYMN OF
                # THE REPUBLIC), or it continues another answer (cryptic-25126's
                # MINOR, "See 17", ends both MAJOR AND MINOR and ASIA MINOR).
                # A pointer continuing nothing else is a plain continuation.
                elsewhere = any(gid in h["group"] and gid != entry_id(lead)
                                and gid not in groups.self_clued(h)
                                for lead, h in groups.linked(puzzle["entries"]))
                if is_pointer_text(other) and not elsewhere:
                    errors.append(f"{gid}: in {entry_id(e)}'s selfClued, but its clue is a "
                                  f"pointer and it continues no other answer; a light whose "
                                  f"clue is \"See N\" is a plain continuation")
                continue
            # A further clue (alsoLeads) over a light with a clue and that light's own count: unnamed, the length
            # check measures the count against the whole answer once the answers are in.
            text = other["clue"].get("text", "")
            if holder is not e and has_words(text) and not is_pointer_text(other) and not groups.opening_pointer(text) \
                    and sum(enumeration.counts(other["clue"].get("enumeration"))) == other.get("length"):
                errors.append(f"{entry_id(e)}: alsoLeads group {group} takes {gid}, which prints a clue and count of "
                              f"its own; the item names it in selfClued")
            held_by.setdefault(gid, []).append(entry_id(e))
            if other.get("annotation"):
                errors.append(f"{gid}: continues {entry_id(e)}'s linked answer, so it "
                              f"carries no annotation; the whole answer is "
                              f"annotated on {entry_id(e)}")
            if starts := groups.holders(other):
                errors.append(f"{gid}: continues {entry_id(e)}'s group {group} and "
                              f"leads its own {starts[0]['group']} — a light starts "
                              f"one answer at most, and only as its first light")
    for gid, leads in held_by.items():
        if len(set(leads)) > 1 and not names_leaders(by_id[gid]["clue"].get("text", ""), leads) \
                and not (len(set(leads)) == len(leads) and (prints_no_line(by_id[gid]["clue"]) or links_printed(by_id[gid], [by_id[k] for k in leads]))):
            errors.append(f"{gid}: in the groups of {' and '.join(leads)}, but its "
                          f"clue names one leader. A light continues more than "
                          f"one answer only when its clue says so")


def check_no_markup(puzzle, errors):
    """No HTML anywhere in a puzzle file. Every string here is displayed
    escaped, so a tag reaches the solver as a tag: "<span>Film part of </span><i>
    Black Narcissus</i>?" would appear on the page verbatim. Both papers ship clues as
    HTML and tools/puzzle_io.plain_text flattens them on the way in; this
    is the guard that says so out loud if a third source, or a hand edit, ever
    puts one back.

    It also protects the hint highlighting, which locates its <mark> spans by
    character offset into the clue string: markup in the clue shifts every
    offset after it, so an annotation could no longer point at its own words.
    Walks the whole object rather than a list of fields, because the next
    field someone adds should not have to be remembered here.
    """
    for e in puzzle["entries"]:
        text = e["clue"].get("text", "")
        for r in e["clue"].get("italics") or []:
            at, length = r.get("at"), r.get("length")
            ok = (isinstance(at, int) and isinstance(length, int)
                  and at >= 0 and length > 0 and at + length <= len(text))
            if not ok:
                errors.append(f"{entry_id(e)}: clue.italics range {r!r} is not inside the "
                              f"{len(text)}-character clue text. The ranges index the clue "
                              f"text, so editing one without the other silently italicises "
                              f"the wrong words.")
        lost = [t for t in e["clue"].get("asPrinted") or () if t not in text.split()]
        if lost:
            errors.append(f"{entry_id(e)}: clue.asPrinted {lost!r} is no token of the clue text "
                          f"{text!r}: it keeps the print's own spelling of words in the text, so "
                          f"an edit to the text must carry it.")

    text_errors(puzzle, errors)


def text_errors(obj, errors):
    """check_no_markup's walk: every string in `obj`, a puzzle or a
    clues-only record, free of markup and of C1 control characters."""
    def walk(o, path):
        if isinstance(o, dict):
            for k, v in o.items():
                walk(v, f"{path}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")
        elif isinstance(o, str):
            m = MARKUP_RE.search(o)
            if m:
                errors.append(f"{path.lstrip('.')}: HTML in text — {m.group(0)!r} in "
                              f"{o[:70]!r}. Puzzle text is displayed escaped; run it "
                              f"through puzzle_io.plain_text().")
            c1 = C1_RE.search(o)
            if c1:
                want = CP1252_C1.get(ord(c1.group()), "")
                errors.append(f"{path.lstrip('.')}: U+{ord(c1.group()):04X} is not text "
                              f"— it draws as a box"
                              + (f", and is Windows-1252's {want!r}: the source was "
                                 f"decoded as latin-1, decode it as cp1252"
                                 if want else ", so a byte was lost in decoding")
                              + f". In {o[:70]!r}.")
    walk(obj, "")


def committed_entries(path):
    """{clue id: entry} as HEAD has this puzzle, or None when it is not committed. A clue line no light holds
    ("7-offgrid") is there too, the line itself."""
    was = committed_top(path)
    return None if was is None else dict(groups.clue_holders(was))


#: {path under ROOT: its text at HEAD, None for one not there} while steady_head() holds, else None.
_steady = None


@contextlib.contextmanager
def steady_head():
    """Hold HEAD's files as first read, for a check of one puzzle: it asks for the same file up to nine times and
    commits nothing itself. Not for a process that commits between its questions."""
    global _steady
    was, _steady = _steady, {}
    try:
        yield
    finally:
        _steady = was


def _at_head(rel):
    """The text of `rel` (a path under ROOT) as HEAD has it, None when it is not there."""
    if _steady is not None and rel in _steady:
        return _steady[rel]
    shown = subprocess.run(["git", "show", f"HEAD:{rel}"], cwd=ROOT, capture_output=True, text=True, check=False)
    text = None if shown.returncode else shown.stdout
    if _steady is not None:
        _steady[rel] = text
    return text


def committed_top(path):
    """The puzzle as HEAD has it, or None when it is not committed. Parsed at each call: callers change it."""
    try:
        rel = path.resolve().relative_to(ROOT)
    except ValueError:
        return None
    text = _at_head(rel.as_posix())
    return None if text is None else json.loads(text)


def committed_clue_row(pid, eid):
    """Light `eid`'s source_clue_wrong row [served, printed, why] as HEAD has it, or None."""
    text = _at_head(f"tools/data/source_clue_wrong/{sharded_table.shard_of(pid)}.json")
    return None if text is None else json.loads(text).get(f"{pid}/{eid}")


#: What is filed apart from the hints, never by an annotator.
HAND_FILED = ("themeClue", "preambleReport", "preambleGrants", "fullSquares")


def filed_value(key, was, puzzle):
    """(whether `puzzle`'s `key` is as filed, the filed value, None for none), `was` being HEAD's file. HEAD's value
    is the filed one. Where HEAD has none, a write of a puzzle with no preamble puts on the key from its row of
    tools/data/preambles.json (puzzle_write.prepared), and that is filed too."""
    head, now = was.get(key), puzzle.get(key)
    if now == head:
        return True, head
    if key == "fullSquares":
        return full_squares.filed_by_fill(was, puzzle), head
    row = preamble_rows.held().get(was.get("id") or puzzle.get("id"), {})
    beside = (row.get("preambleReport") or {}).get("beside")
    if head is None and (beside or not was.get("preamble")):
        if row.get(key) and not (key == "preambleReport" and puzzle.get("preamble") and not beside):
            return now == row[key], row[key]
    return False, head


def check_hand_filed_unchanged(puzzle, path, errors):
    """`themeClue` and `preambleGrants` are filed apart from the hints, never by an annotator:
    they are what lets a run's clue-word-less blocks and definition-less clues stand, so a run that
    wrote one would be granting itself the exception. A file where one of HAND_FILED is not as filed
    (added, changed or dropped) is refused; tools/put_back_filed.py puts it back first."""
    was = committed_top(path)
    if was is None:
        return
    changed = {key for key in HAND_FILED if not filed_value(key, was, puzzle)[0]}
    if "themeClue" in changed:
        errors.append(
            f"themeClue changed from {was.get('themeClue')!r} to "
            f"{puzzle.get('themeClue')!r}. It names the clue that states the theme "
            f"and is filed by hand, not by the annotator: put it back. If a clue "
            f"states the theme and none is filed, withdraw and say which")
    if "preambleReport" in changed:
        errors.append("preambleReport changed. It is filed by hand (tools/data/preambles.json), not by the "
                      "annotator: put it back")
    if "preambleGrants" in changed:
        errors.append(
            "preambleGrants changed. It is the reading of the preamble, made and committed before the "
            "hints (tools/read_preamble.py): put it back. If it misreads the preamble, withdraw and quote "
            "the words it misreads")
    if "fullSquares" in changed:
        errors.append("fullSquares changed. The squares that take several letters are filed apart from the hints, "
                      "with the solve that proves them (tools/apply_solution.py) or by hand (tools/hand_answers.py "
                      "--squares): put it back")


def check_spelling_kept(puzzle, path, errors):
    """A re-annotation may not drop the `spelling` HEAD's annotation of the same
    answer carries. The `spelling.unsaid` ratchet counts clues per puzzle, not
    which clue, so an allowance left over from before the spelling was filled
    (book-26021 22D, APERÇU, 10-17) absorbed the loss and CI caught it
    hours later. Comparing with HEAD sees it in the run itself."""
    committed = committed_entries(path)
    if committed is None:
        return
    for e in puzzle["entries"]:
        was = committed.get(entry_id(e))
        if not was or (was.get("solution") or "").upper() != (e.get("solution") or "").upper():
            continue
        spelling = (was.get("annotation") or {}).get("spelling")
        if spelling and e.get("annotation") and not e["annotation"].get("spelling"):
            errors.append(
                f"{entry_id(e)}: the committed annotation spells the answer {spelling!r} "
                f"and this one has no spelling. Keep it: in the model's shape write "
                f"`answer` as {spelling!r}")


#: The letters an OCR'd clue's SOURCE_CLUE_WRONG correction may change: a
#: misread letter or two ("judge" for "fudge", "rn" for "m"), never a reword.
OCR_MISREAD_EDITS = 3


def edit_distance(a, b):
    """Levenshtein distance between two strings."""
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1]


#: The Canberra Times's line under its clue lists, which a page's text runs on after the last clue. The reader cuts it
#: now (file_trove_puzzles.LIST_FOOTER); clues filed before hold it.
FOOTER_TAIL = re.compile(r"\s+Solution tomorrow\W*$")


def ocr_misread_edits(served, printed):
    """The letters an OCR'd clue's correction changes, by clue_words. A run of
    capitals the OCR glued on before the clue ("BEBGOWNAURWN A second
    Cromwell?", a page header read into the column) is stray text dropped,
    not the clue reworded, so it is measured without that run when the
    printed clue does not open with it."""
    edits = edit_distance(clue_words(served), clue_words(printed))
    head = re.match(r"\s*([A-Z]{6,})\s+(?=\S)", served or "")
    if head and not clue_words(printed).startswith(head.group(1).lower()):
        edits = min(edits, edit_distance(clue_words(served[head.end():]), clue_words(printed)))
    # A list's heading ("Down", "Across") read onto the clue's head is stray text as well (heading_words).
    label = heading_words.LABEL.match(served or "")
    if label:
        edits = min(edits, edit_distance(clue_words(served[label.end():]), clue_words(printed)))
    # A dateline, running head or run of grid letters read onto the clue is stray text too (furniture_words).
    edits = min(edits, edit_distance(clue_words(furniture_words.stripped(served)), clue_words(printed)))
    # So is the line under the lists (FOOTER_TAIL).
    return min(edits, edit_distance(clue_words(FOOTER_TAIL.sub("", served or "")), clue_words(printed)))


#: How a SOURCE_CLUE_WRONG row's evidence opens when its clue was read off
#: the printed page (tools/scan_crop.py), not mended from the wordplay.
SCAN_READ = "Scan reads: "

#: How the evidence opens of a row tools/mend_garbled_clues.py wrote: the page's own cached line readings (two
#: readers, each holding the whole clue closed by its count, carrying the same edit) restore the words the feed's
#: column cut dropped or borrowed. That reads the printed page, as SCAN_READ does, so the row may change more than
#: OCR_MISREAD_EDITS letters; what it asserts is checked where the row is written, not by this prefix.
PAGE_READINGS = "Page readings: "

#: How the evidence opens of a row whose clue was taken from archive.org's own text of the printed page (The Nation's
#: issues), naming the item: a second reading of the page, so it restores words our copy cut or took from a neighbour.
PAGE_TEXT = "Page text: "

#: How the evidence opens of a row whose clue nobody read: a light another light's clue runs on into, where the page
#: prints no line of its own and the filer wrote the pointer at that clue ("See 18A."). Nothing was read, so such a row
#: may print a bare pointer alone (supplied_pointer).
SUPPLIED = "Supplied: "


def supplied_pointer(printed, why):
    """Whether a SOURCE_CLUE_WRONG row gives a light the pointer the filer wrote for it, which rewords no clue."""
    return why.startswith(SUPPLIED) and groups.is_pointer(printed, counted=True)


#: How the evidence opens of a row whose clue was read off a web page by code (tools/web_clue_proof.py), which wrote
#: the page's own words after it: "Web page: <url> prints: <words>". It may change more than OCR_MISREAD_EDITS
#: letters only when web_page_read finds the words prove it, which needs no network.
WEB_PAGE = web_clue_proof.WEB_PAGE


def web_page_read(served, printed, why):
    """Whether a SOURCE_CLUE_WRONG row [served, printed, why] is proved by the web page its evidence names
    (web_clue_proof.proof_problems, from the words the row holds), and so is no OCR misread to hold to
    OCR_MISREAD_EDITS."""
    return why.startswith(WEB_PAGE) and not web_clue_proof.proof_problems(served, printed, why)


def page_read(why):
    """Whether a SOURCE_CLUE_WRONG row's evidence says its clue was read off the printed page (SCAN_READ, by eye
    off the crop; PAGE_READINGS, by the page's line readers; PAGE_TEXT, in archive.org's text of the page), and so
    is no OCR misread to hold to OCR_MISREAD_EDITS."""
    return why.startswith((SCAN_READ, PAGE_READINGS, PAGE_TEXT))


def clue_row_problems(served, printed, why):
    """What stops a SOURCE_CLUE_WRONG row [served, printed, why] being a
    correction with evidence: it must change the text, and its note must argue
    the case (an OCR misread needs only a short one, a clue read off the scan
    is evidenced by the page however short the clue). One rule for the filer
    (annotate_check) and tests/test_source_answer_wrong.py."""
    floor = (len(SCAN_READ) + 1 if why.startswith(SCAN_READ)
             else 25 if why.startswith("OCR misread: ") else 40)
    problems = []
    if served.strip() == printed.strip():
        problems.append("corrects nothing: the clue as printed is the clue as shown, "
                        "so put the corrected clue first and the evidence second")
    if len(why) < floor:
        problems.append(f"the evidence {why!r} is under {floor} characters: say what the "
                        f"OCR read and what the page prints")
    return problems


#: A closing count of words in a digit, "(7, 2 words)": the Independent on Sunday Beelzebub's print, which
#: its clue text keeps (file_archive_org_puzzles.restore_worded; enumeration.WORDED has the spelt "(7, two words)").
DIGIT_WORDED = re.compile(r"\(\s*\d{1,2}\s*,\s*\d\s+words?\s*\)\s*$", re.IGNORECASE)


def count_off(text):
    """`text` without the printed count of words it ends in. The count is the enumeration, not a word of
    the clue, so a SOURCE_CLUE_WRONG row that prints the clue with it and one that prints it without name
    the same clue as a file text that keeps it."""
    return DIGIT_WORDED.sub("", enumeration.WORDED.sub("", text or "")).rstrip()


def clue_row_disk_problems(disk_text, served, printed, why):
    """What stops a SOURCE_CLUE_WRONG row being true of the puzzle file: the
    file's clue text must hold the row's printed clue (compared as clue_words),
    and clue_row_problems must find nothing. One rule for
    tests/test_source_answer_wrong.py and tools/discard_clue_rows.py, which
    drops a row that fails it before the burn commits (telegraph-19919
    13-across: 'Deliver reformedsinner' against a file 'O deliver reformed
    sinner')."""
    problems = []
    if clue_words(count_off(disk_text)) != clue_words(count_off(printed)):
        problems.append(f"stored {disk_text!r}, table prints {printed!r}")
    return problems + clue_row_problems(served, printed, why)


def scan_read(pid, eid):
    """Whether light `eid`'s SOURCE_CLUE_WRONG row was read off `pid`'s scan,
    which tools/scan_crop.py can show: a clue read off the page is the
    print's, however far the OCR strayed from it."""
    why = SOURCE_CLUE_WRONG.get((pid, eid), (None, None, ""))[2]
    if not why.startswith(SCAN_READ):
        return False
    import scan_crop
    if not scan_crop.can_crop(pid):  # a yes or no alone: nothing is cut
        try:  # no clue window was read (a Gale page): the cached page itself shows the print
            scan_crop.page_leaf(pid)
        except scan_crop.NoCrop:
            return False
    return True


def check_clue_unchanged(puzzle, path, errors):
    """An annotation explains the clue it was written against, and the clue is
    the source's. An annotated entry whose clue's words differ from the
    committed file's is a run that rewrote the clue to suit its parse, unless
    the new words are the ones source_rows.SOURCE_CLUE_WRONG prints for that
    light: a correction filed there is what every re-fetch writes, so the
    annotation written for it stands in the same run. An OCR'd clue
    (provenance.OCR_CHANNELS) takes one only within OCR_MISREAD_EDITS letters,
    unless it was read off the scan (scan_read). Typography (quotes,
    dashes, accents, spacing) is not a different clue."""
    committed = committed_entries(path)
    if committed is None:
        return                  # not committed yet: nothing to compare with
    was = {i: enumeration.printed(e["clue"]) for i, e in committed.items()}
    for eid, e in groups.clue_holders(puzzle):
        now = enumeration.printed(e["clue"])
        if (e.get("annotation") is None or eid not in was
                or clue_words(was[eid]) == clue_words(now)):
            continue
        # The linking head a scan's reader left on a leader's clue ("And down ...") comes off on every
        # write (label_words.mended), so the clue a session read with it is the same clue without it.
        # Only that head: every other word must stand.
        if ((e.get("group") or [None])[0] == eid and (cut := label_words.cut(was[eid])) is not None
                and clue_words(cut) == clue_words(now)):
            continue
        # So does the label that names the lights of its linked answer ("10, 19 down"), whatever ran in ahead of it.
        if "direction" in e and groups.label_cut(committed[eid]["clue"].get("text"), e["clue"].get("text"), eid, puzzle["entries"]):
            continue
        filed = corrected_clue(puzzle.get("id"), eid)
        ocr = (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS
        if filed is not None and clue_words(filed) == clue_words(e["clue"].get("text")):
            # Measured on the committed clue's text, as the row's printed words are: its count's digits
            # are no letter the correction changes ("Pnde" for "Pride" under (6,4) is 2, not 4).
            misread = ocr_misread_edits(committed[eid]["clue"].get("text") or was[eid], filed)
            if (not ocr or misread <= OCR_MISREAD_EDITS or scan_read(puzzle.get("id"), eid)
                    or web_page_read(*SOURCE_CLUE_WRONG.get((puzzle.get("id"), eid), ("", "", "")))):
                continue
            errors.append(
                f"{eid}: SOURCE_CLUE_WRONG changes {misread} letters of the "
                f"OCR's {was[eid]!r}; a misread is at most {OCR_MISREAD_EDITS} "
                f"(judge for fudge). A clue that needs more is not the OCR's to mend: "
                f"put it back and leave the entry null, unless the puzzle has a scan "
                f"(tools/scan_crop.py) and the row's evidence opens {SCAN_READ!r}, or a web page holds the clue "
                f"whole ({WEB_PAGE!r} + its URL in `printedClue`, which code fetches)")
            continue
        errors.append(
            f"{eid}: clue changed from {was[eid]!r} to {now!r} "
            f"under an annotation. The clue text is the source's, not the "
            f"annotator's: put it back, or, when the source serves it wrong, "
            f"give its _ann entry \"printedClue\": [\"<clue as printed, no "
            f"count>\", \"<evidence>\"], which files the change so it and this "
            f"annotation pass together. Nothing needs searching: write that "
            f"printedClue (the clue as it should read, and the evidence) for "
            f"{eid} in a --patch file and run python3 "
            f"tools/annotate_check.py {puzzle.get('id')} --patch <file>; "
            f"the check files the row itself, even when the file already holds "
            f"the corrected words")


def check_clue_rows_held(puzzle, errors):
    """A puzzle holds every tools/data/source_clue_wrong/ row filed for
    it: a clue still as the source served it, where the row prints it
    otherwise, ships the misprint beside the row that mends it.
    tools/annotate_check.py writes the rows in (apply_annotations.mend_clues)."""
    for eid, e in groups.clue_holders(puzzle):
        text = e["clue"].get("text")
        printed = source_clue(puzzle.get("id"), eid, text)
        if clue_words(printed) != clue_words(text):
            errors.append(
                f"{eid}: tools/data/source_clue_wrong/ prints this clue "
                f"as {printed!r}, but the file holds {text!r}. Run python3 "
                f"tools/annotate_check.py {puzzle.get('id')}, which writes the row in")


# The indicators rung is a tier below the building blocks, and a note written as
# the operation happens hands the blocks over: "returning means RATS becomes
# STAR" solves the clue before the solver has found a piece. A note never names
# a block's letters (its `gives` where that is not just its clue words) or the
# answer, and this check holds every note in the corpus to that, so the app
# renders a note as written. Naming the clue word a piece comes from, or what it
# means, is the same fault one unit later: tools/hint_leaks.py finds it, and
# tools/annotate_check.py sends a run's new notes back for it.
def letters_given_in(note, ann):
    """The capitalised words of `note` that spell a block's letters, where those
    are not just its own clue words, or the answer or one of its words."""
    bare = lambda s: re.sub(r"[^A-Za-z]", "", str(s or "")).upper()
    blocks = ann.get("blocks") or []
    letters = {bare(b.get("gives")) for b in blocks
               if bare(b.get("gives")) and bare(b.get("gives")) != bare(b.get("clueFragment"))}
    answer = str(ann.get("answer") or "")
    letters |= {bare(w) for w in [answer, *re.split(r"[\s-]+", answer)] if bare(w)}
    return [w for w in re.findall(r"\b[A-Z]+\b", str(note or ""))
            if w in letters and w not in ("A", "I")]


def check_indicator_notes_name_no_block(tag, ann, errors):
    """An indicator note spells no block's letters and not the answer."""
    for ind in ann.get("indicators") or []:
        if not isinstance(ind, dict):
            continue
        named = letters_given_in(ind.get("note"), ann)
        if named:
            errors.append(
                f"{tag}: note on indicator {ind.get('text')!r} gives away the "
                f"letters {', '.join(dict.fromkeys(named))} — {ind.get('note')!r}. "
                f"The indicators rung comes before the blocks, so say what these "
                f"words do; never a block's letters, its clue words or the answer: "
                f"\"returning means going back, so what it points at is read "
                f"backwards\", not \"returning means RATS becomes STAR\"")


# "the two end letters of touchy" reads as the last two letters, HY, beside a
# block that takes the outer pair, TY (timesquick-3456 23A, reported). Every one
# of the 1,486 corpus uses meant first and last, so the phrase is banned outright.
# "the end letters" alone is not caught: the corpus also uses it, fairly, for the
# last letters of several words.
TWO_END_LETTERS = re.compile(r"\btwo end letters?\b", re.I)


def _prose_strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from _prose_strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from _prose_strings(v)


def check_no_two_end_letters(tag, ann, errors):
    """No prose says "two end letters": solvers read it as the last two."""
    for s in dict.fromkeys(_prose_strings(ann)):
        if TWO_END_LETTERS.search(s):
            errors.append(
                f"{tag}: {s!r} says \"two end letters\", which reads as the last "
                f"two letters. Say \"first and last letters\" (\"extremely means "
                f"the first and last letters of touchy are taken\"), or \"last two "
                f"letters\" if that is what is meant")


# A selector is an indicator: "capital of Bahrain" giving B is the indicator
# "capital of" and the block "Bahrain" (telegraph-31356 24D). A block that swallows its selector teaches the
# letters with the instruction hidden inside them. The phrases are the ones the
# corpus uses to take a word's first, last or middle letters; a block is held to
# the rule only when its letters are that selection of the words left over, so
# "head of state" giving some other piece is not caught. Checked on the entries
# a run wrote, the way check_clue_unchanged is.
SELECT_NOUNS = {
    "first": "first|capital|head|heads|leader|leaders|start|starts|beginning|beginnings"
             "|opening|openings|top|front|source|origin|origins|onset|starter|starters"
             "|introduction|tip|foremost|entrance|face",
    "last": "last|end|ends|ending|close|back|tail|rear|finish|conclusion|finale|bottom"
            "|edge|terminal|ultimate",
    "middle": "middle|centre|center|heart|core|focus|inside",
}
SELECT_ADVERBS = {
    "first": "initially|originally|primarily|principally|firstly|at first|first of all"
             "|first|to begin with|for starters|at the outset|in the beginning|to start"
             "|beginning to|starting to|starts to|start to|first to|heading for|heading to"
             "|head for|leading",
    "last": "finally|ultimately|at last|lastly|in the end|at the end|eventually|last",
    "middle": "essentially|centrally|at heart|at the centre",
}


def _select_groups(table):
    return "|".join(f"(?P<{k}>{v})" for k, v in table.items())


SELECTOR_LEADS = [
    re.compile(r"^(?P<sel>(?:the\s+)?(?:" + _select_groups(SELECT_NOUNS)
               + r")\s+(?:of|to|for|in|from))\s+(?P<rest>.+)$", re.IGNORECASE),
    re.compile(r"^(?P<sel>" + _select_groups(SELECT_ADVERBS) + r"),?\s+(?P<rest>.+)$",
               re.IGNORECASE),
]
SELECTOR_TAIL_WORDS = _select_groups(
    {k: f"{SELECT_ADVERBS[k]}|(?:(?:at|in|to)\\s+(?:the\\s+)?)?(?:{SELECT_NOUNS[k]})"
     for k in SELECT_NOUNS})
SELECTOR_TAIL = re.compile(
    r"^(?P<rest>.+?)(?:['\u2019]s)?,?\s+(?P<sel>" + SELECTOR_TAIL_WORDS + r")$",
    re.IGNORECASE)
SELECTOR_ALONE = re.compile(r"^(?:" + SELECTOR_TAIL_WORDS + r")$", re.IGNORECASE)


def selector_in_block(block):
    """(selector words, source words) when `block`'s clue words are a letter
    selector plus the words it selects from and its letters are that selection
    (a first, last or middle letter, or one from each word); else None."""
    bare = lambda s: re.sub(r"[^A-Za-z]", "", str(s or "")).upper()
    fragment = str(block.get("clueFragment") or "").strip()
    gives = bare(block.get("gives"))
    if not gives or len(fragment.split()) < 2 or SELECTOR_ALONE.match(fragment):
        return None
    for pattern in [*SELECTOR_LEADS, SELECTOR_TAIL]:
        m = pattern.match(fragment)
        if not m:
            continue
        where = next(k for k in SELECT_NOUNS if m.group(k))
        words = [bare(w) for w in m.group("rest").split() if bare(w)]
        run = "".join(words)
        if not run:
            continue
        kept = {"first": {run[0], "".join(w[0] for w in words)},
                "last": {run[-1], "".join(w[-1] for w in words)},
                "middle": {run[(len(run) - 1) // 2:len(run) // 2 + 1]}}[where]
        if gives in kept:
            return m.group("sel").strip(" ,"), m.group("rest").strip(" ,")
    return None


def check_selectors_are_indicators(puzzle, path, errors):
    """A new or changed annotation's letter-selection block holds only the
    words it selects from; the selector is an indicator."""
    import annotation
    committed = committed_entries(path) or {}
    # Changed is judged on the stored annotation; the blocks are derived
    # (the file stores a tree, so they come from view()).
    for e, seen in zip(puzzle["entries"], annotation.view_puzzle(puzzle)["entries"]):
        ann = e.get("annotation")
        if not isinstance(ann, dict) or ann == (committed.get(entry_id(e)) or {}).get("annotation"):
            continue
        for b in (seen.get("annotation") or {}).get("blocks") or []:
            found = isinstance(b, dict) and selector_in_block(b)
            if found:
                sel, rest = found
                errors.append(
                    f"{entry_id(e)}: block {b.get('clueFragment')!r} gives "
                    f"{b.get('gives')!r} with its selector inside it. {sel!r} is the "
                    f"instruction, so it is an indicator ({{\"text\": {sel!r}, \"for\": "
                    f"\"letter_selection\"}}, letter_selection in type), and the block "
                    f"is the source alone: {{\"clueFragment\": {rest!r}, \"gives\": "
                    f"{b.get('gives')!r}, \"select\": ...}}")