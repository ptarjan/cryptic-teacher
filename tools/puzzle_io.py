#!/usr/bin/env python3
"""Read a puzzle: its file, the words of its clues, and which clues are solved, annotated or withheld.

Model layer: nothing here writes. tools/fetch_puzzle.py files puzzles; tools/shims.py makes the browser's view."""

import functools
import html
import json
import re
import unicodedata

import enumeration  # a clue's printed letter counts; see tools/enumeration.py
import groups  # linked answers; see tools/groups.py
import provenance  # where each puzzle came from; see tools/provenance.py
from groups import entry_id


TAG_RE = re.compile(r"<(/?)([a-zA-Z][a-zA-Z0-9]*)[^>]*>")
ITALIC_TAGS = {"i", "em"}
DIRECTIONS = ("across", "down")


def visible(s):
    """Drop Unicode format characters (U+200B zero-width space, U+200E
    left-to-right mark and friends).

    They are not clue text. They render as nothing, they survive a paste out of
    a word processor into a paper's CMS, and a clue made only of them looks
    like a clue to everything downstream and is unsolvable by anyone. They also
    take up offsets that every annotation fragment then has to step over.
    """
    return "".join(c for c in s if unicodedata.category(c) != "Cf")


def clue_words(clue):
    """A clue's words, which an annotation is written against: letters and
    digits only, in any script, accents folded, case dropped. Punctuation,
    quotes, dashes and spacing are typography; any other difference is a
    different clue, and an annotation written for one does not describe the
    other."""
    folded = unicodedata.normalize("NFKD", plain_text(clue) or "").lower()
    return "".join(c for c in folded if c.isalnum() and not unicodedata.combining(c))


def quoted(ann):
    """Every piece of clue text the stored annotation `ann` quotes: its
    definitions and their indicators, and every indicator and leaf of its
    wordplay tree."""
    import wordplay
    tree = ann.get("wordplay")
    defs = [d for d in ann.get("definitions") or [] if isinstance(d, dict)]
    texts = ([d.get("text") for d in defs]
             + [i.get("text") for d in defs for i in d.get("indicators") or [] if isinstance(i, dict)]
             + ([d.get(k) for d, k in wordplay._spans(tree)] if isinstance(tree, dict) else []))
    return [t for t in texts if isinstance(t, str) and t]


def written_against(puzzle):
    """{entry id: (annotation, clue text)}: the words each of `puzzle`'s
    annotations was written for."""
    return {entry_id(e): (e["annotation"], (e.get("clue") or {}).get("text") or "")
            for e in puzzle.get("entries") or [] if isinstance(e.get("annotation"), dict)}


def has_words(clue):
    """A clue's text (its enumeration is kept apart, in `enumeration`) has to
    hold something, or the paper published nothing to solve.

    Something, not a letter, and not even a digit. A bare cross-reference is a
    whole clue — "␣␣␣␣␣ 9 (5)" is cryptic-30059 14-down, where the printed gap IS
    the wordplay and the 9 points at the rest of it. So is a clue with no
    alphanumerics at all: ")" is the whole of CLOSE BRACKETS, "?" of I HAVEN'T A
    CLUE, a line of morse of MORSE. Any character the setter printed is a clue,
    and only an empty remainder means the paper printed nothing to solve.

    Unicode format characters are already gone by the time this sees a clue —
    visible() and the italic-aware parser beside it both drop category Cf — so a
    clue built out of zero-width spaces is the empty string here, and still reads
    as blank rather than as punctuation the setter chose.
    """
    return bool(ENUMERATION_ONLY.sub("", clue or "").strip())


# A bare count in parentheses, "(8)" or "(3,4)": what the OCR keeps when it loses
# the words of a clue and reads only the enumeration printed after them. The
# enumeration has its own key, so text of nothing but one is an empty clue.
# tests/test_solve_queue_clues.sh restates this pattern on purpose.
ENUMERATION_ONLY = re.compile(r"\([\d,\-. ]*\)")


# A clue line made only of a pointer at clues printed somewhere else: "See
# special instructions", "See clues page", "Follow the link below to see today's
# clues". The Guardian's 2000-02 alphabetical jigsaws carry one on every light,
# because the clues went up on a separate page.
ELSEWHERE = re.compile(
    r"(?i)^\W*(?:please\W+)?(?:see|follow|click)\b"
    r"(?:\W*\b(?:the|link|below|here|to|see|today['’]?s|for|special|"
    r"instructions?|preamble|clues?|page)\b)+\W*$")


def placeholder_clues(entries):
    """{entry id} of the clues that are only pointers at clues printed elsewhere.

    Per puzzle, not per clue: one "(See special instructions)" among real clues
    is a light the preamble defines (cryptic-26741's 5-down), and is a clue.
    When every clue with words is such a pointer, the puzzle has no clues here
    at all, and each pointer counts as a missing clue."""
    worded = [e for e in entries if has_words(e["clue"].get("text", ""))]
    if worded and all(ELSEWHERE.match(e["clue"]["text"]) for e in worded):
        return {entry_id(e) for e in worded}
    return set()


def clued(entries):
    """The entries a solver can read a clue for: has_words, less placeholders."""
    if placeholder_clues(entries):
        return []
    return [e for e in entries if has_words(e["clue"].get("text", ""))]


# What a continuation leg's clue is made of once its enumeration is off: the
# word "see", the numbers it points at, and the words that join them. Nothing
# else — "See 5 across out to find another date" is wordplay that opens the
# same way and must not read as a pointer (cryptic 27,884).
# The space after "see" is optional because the paper's markup does not always
# print one: cryptic-23101's 9-across reads "See10" and cryptic-24418's 19- and
# 20-across both read "See17". A \b there would match nothing between "e" and
# "1", and those legs would read as wordplay.
# Stated once, in tools/groups.py, so every reader agrees on it.
CONTINUATION = groups.POINTER


def is_continuation(clue):
    """Is this clue nothing but a pointer at the light that carries the answer?

    "See 2", "See 1 down and 7", "See 23 13 across, or 11" — what the paper
    prints on the legs of a linked answer, and a clue with no wordplay in it.

    It matters because a count riding along with one — "See 2 (6)" on
    cryptic-23578's 7-down LOYOLA, six cells of IGNATIUS LOYOLA "(8,6)" — is the
    leg's OWN cell count and not a statement about the answer. The Guardian
    printed those routinely before about 2015. So a counted continuation is
    neither evidence that a group is false (dissolve_false_groups), nor a claim
    to lead the group it sits in (reconcile_groups), nor a length contradiction
    when it disagrees with the group's total (tools/puzzle_integrity.py
    check_length); all three ask here.
    """
    # Stripped of the ellipsis the paper chains consecutive clues with, because
    # a pointer wears it too: cryptic-21642's 5-down is "... see 22", the tail of
    # 22-down's own "... not to mention their friend ... (2,3,7,2,3,3)", and the
    # dots are the chain and not wordplay. Anchored on "see" without this, that
    # leg would read as a clue of its own. Leading dots only ever join a clue to its neighbour;
    # anything else in front of "see" still refuses, which is what keeps
    # "Follow, see 12 across" wordplay.
    return bool(CONTINUATION.match((clue or "").strip(" .…\t\n")))


# The exemption every rule about linked groups needs, stated once. Read by
# prune_one_sided_members below and by tools/validate_annotations.py
# check_groups, which must agree about which disagreements are the
# paper's doing rather than a fetch's.
_LEADER_REF = r"\d++(?:\([a-z]\))?\s*+(?:across|down|ac|dn|[ad]\b)?\.?"
LEADERS_NAMED = re.compile(
    rf"\s*See\s*({_LEADER_REF}(?:\s*+,?\s*+(?:(?:&|and)\s*+)?(?:also\s+)?{_LEADER_REF})*)"
    r"\s*(?:\(\d+(?:[,-]\d+)*\))?\.?\s*", re.IGNORECASE)


def leaders_named(clue):
    """How many leading clues a bare continuation ("See 19, 22") points at.

    A light can end MORE THAN ONE answer. Cryptic 28,687's 1-down is CLUB, the
    second word of both GOLDFISH CLUB (8,4) at 19-down and MONDAY CLUB (6,4) at
    22-down, and its clue reads "See 19, 22" — it names both, so it sits in
    both leaders' groups.

    A number may carry its direction ("See 1 across and 22", "See 22 and
    21down", the Listener's "See 8D and 43A."), or its diagram ("see 24(A), 6(B), and 11(B)"), and the pointer may end on the leg's own count ("See 2 and 24
    across (4)"). Zero for a clue with words of its own, which is not a
    continuation, and zero for a pointer that says anything else, "or" above
    all. That narrowness is the point: a continuation naming ONE leader is an
    ordinary leg and stays held to its group, which is what keeps the rules
    downstream worth anything.
    """
    m = LEADERS_NAMED.fullmatch(clue or "")
    return len(re.findall(r"\d+", m.group(1))) if m else 0


#: "See 25 across, or 14 down", "See 17 or 22", "See 5 Across, 16 Down or 18 Down": a pointer at one leader or another, the
#: last after "or".
_EITHER_REF = r"\d+(?:\s+(?:across|down))?"
_EITHER_LEADER = re.compile(rf"\s*See\s+((?:{_EITHER_REF}(?:,\s*|,?\s+or\s+))*{_EITHER_REF},?\s+or\s+{_EITHER_REF})\.?\s*", re.IGNORECASE)


def names_leaders(clue, leads):
    """Whether a bare continuation says it ends every answer of `leads` (their entry ids): it names several (leaders_named),
    or names just these by "or" (The Nation, No 729's 18 across, "See 25 across, or 14 down"; Independent 6125's 19 across,
    "See 17 or 22"). A direction it prints must be the leader's, and it may leave them off only where the leaders all run one
    way: bare numbers over an across and a down name neither."""
    if leaders_named(clue) >= 2:
        return True
    m = _EITHER_LEADER.fullmatch(clue or "")
    if not m:
        return False
    named = sorted((int(n), way.lower()) for n, way in re.findall(r"(\d+)(?:\s+(across|down))?", m.group(1), re.IGNORECASE))
    led = sorted((int(n), way) for n, way in (i.split("-", 1) for i in leads))
    bare = len({d for _, d in led}) == 1
    return len(named) == len(led) and all(n == k and (way == d or bare and not way) for (n, way), (k, d) in zip(named, led))


def links_printed(tail, leaders):
    """Whether the entry `tail`, which ends the answers of several `leaders` (entries), may point back at one of them alone ("See
    3A." at 3 down): each leader's clue prints its link, in its `label` ("3A-3D") or in the bracket its words open on, and the
    links name this light's number after their own (Listener 946). "See above" points at no one of them: the printed links
    alone say whose it is (FT 8150's 27 down ends six answers)."""
    said = re.sub(r"\((\d+)\)", r"\1", tail["clue"].get("text") or "")  # "See (20)." (Listener 244)
    said = re.sub(r"^\W*R\W+(?=see\b)", "", said, flags=re.IGNORECASE)  # "R. See 32 Dn.": the light's mark, no word of the pointer
    pointed = {int(n) for n in re.findall(r"\d+", said)} if leaders_named(said) else set()

    def names(e):
        said = e.get("label") or next(iter(re.findall(r"^\(([^()]*)\)", e["clue"].get("text") or "")), "")
        named = [(int(n), way) for n, way in re.findall(r"(\d+)\s?([ADU]?)", said)]
        return named[:1] and named[0][0] == e["number"] and any(
            n == tail["number"] and way in ("", *("A" if tail["direction"] == "across" else "DU")) for n, way in named[1:])
    unnumbered = re.fullmatch(r"\W*see\s+(?:above|below|elsewhere)\W*", said, re.IGNORECASE)
    return bool(unnumbered or pointed and pointed <= {e["number"] for e in leaders}) and all(map(names, leaders))


def prints_no_line(clue):
    """Whether a light's `clue` says the page prints nothing for it, no words and no count: beside a `group` that names
    it, a partner whose number stands only in its leaders' own heads ("14 and 15." and no "15. See 14", Listener 650)."""
    return bool(clue.get("missing")) and not any(clue.get(k) for k in ("text", "enumeration", "unsourced", "redacted"))


def separators(fmt, lengths):
    """A clue's `separators` from an enumeration like "4,2,3", one list per entry.

    "4,2,3" over one 9-letter entry -> [[{"at": 4, "mark": ","}, {"at": 6,
    "mark": ","}]]; the final boundary is the end of the answer and is not a
    separator. For a linked clue the offsets are split across the entries and
    re-based on each one, which is what the Guardian's own data does: "4,3,5,5"
    over TURNTHE + OTHERCHEEK puts marks at 4 and 7 on the first and at 5 on
    the second. An apostrophe is a mark of its own, not a word break: "6,1'8"
    gives "," at 6 and "'" at 7 (puzzle_integrity.check_apostrophes). A dash
    directly after a comma ("6,-3") is the comma's one word break.
    """
    out = [[] for _ in lengths]
    pos = 0
    for piece in re.split(r"([,\-'])", (fmt or "").replace("’", "'").replace(",-", ",")):
        if piece in (",", "-", "'"):
            if not pos:
                continue  # a print's "(0,5,8)": a part of no letters breaks no word
            # Which entry does this boundary fall in? The last one that ends at
            # or after it, so a separator sitting exactly on an entry boundary
            # is recorded on the entry that ends there.
            end = 0
            for i, n in enumerate(lengths):
                end += n
                if pos <= end:
                    out[i].append({"at": pos - (end - n), "mark": piece})
                    break
        elif piece:
            pos += int(piece)
    return [sorted(seps, key=lambda s: (s["at"], s["mark"])) for seps in out]


def separator_list(locations):
    """The Guardian's word breaks, {mark: [positions]}, as a clue's
    `separators`: [{"at", "mark"}] sorted by (at, mark)."""
    return sorted(({"at": at, "mark": mark} for mark, ats in (locations or {}).items() for at in ats),
                  key=lambda s: (s["at"], s["mark"]))


#: The keys of an entry's `clue`, in the order every writer spells them.
CLUE_KEYS = ("text", "reads", "enumeration", "damagedCount", "countNote", "countFrom", "separators", "italics", "bold", "breaks", "damaged", "missing", "redacted", "unsourced", "unprinted", "missingNote", "pairedCount",
             "printedTwice", "printedRepeat",
             "printedReference", "typeMark", "coded")

#: An enumeration separators() can read: counts joined by "," "-", "'" or ",-".
CLUE_ENUMERATION = re.compile(r"\d+(?:(?:,-|[,\-'])\d+)*")


def enumeration_separators(entries):
    """Set clue.separators on entries from each clue's printed
    `enumeration`, for sources that ship the clue text but no word
    breaks.

    The enumeration must add up to the entry's own length, or to its linked
    group's in group order, and is then split across the group as
    separators() does. Anything else (no enumeration, a total that fits
    neither) leaves the entry as it was. An apostrophe is filed as an "'"
    mark, which starts no new word."""
    by_id = {entry_id(e): e for e in entries}
    for e in entries:
        fmt = e["clue"].get("enumeration", "")
        if not CLUE_ENUMERATION.fullmatch(fmt):
            continue
        total = sum(enumeration.counts(fmt))
        group = [by_id[g] for g in e.get("group") or [] if g in by_id]
        if total == e["length"]:
            targets = [e]
        elif group and group[0] is e and total == sum(g["length"] for g in group):
            targets = group
        else:
            continue
        for t, seps in zip(targets, separators(fmt, [t["length"] for t in targets])):
            if seps:
                clue = {**t["clue"], "separators": seps}
                # the print's own odd words stay vouched for (asPrinted)
                t["clue"] = {k: clue[k] for k in (*CLUE_KEYS, "asPrinted") if k in clue}
    return entries


def flatten_clue(s):
    """HTML clue text -> (plain text, italic ranges into that text as
    [{"at": start, "length": n}]).

    Both papers ship clues as HTML: an italicised title arrives as
    "<span>Case for </span><i>Turandot</i><span> lyrics…</span>". Storing that
    markup is wrong — the app escapes puzzle text, so the solver would read the
    tags — but so is throwing it away, because the italics are part of the clue: "<i>Times</i>
    desperately stifling question" is telling you the newspaper, not the plural
    of time.

    So the clue stays ONE plain string and the italics travel beside it as
    {"at", "length"} ranges, the clue's `italics`. The string has to stay plain because every
    annotation fragment is found in it with indexOf and highlighted by
    character offset; a tag in the middle would move every offset after it.
    Ranges are just a second list over the same offsets, so the two agree by
    construction, and app.js can cut the clue at the boundaries of both.

    The flatten runs character by character rather than as a regex sub so that
    unescaping entities and collapsing runs of whitespace — both of which
    change the length — carry the italic flags along with the characters they
    belong to.
    """
    # Nothing to flatten, so nothing is touched. Collapsing whitespace in a
    # clue that never had markup would edit the paper's own text — the
    # Independent really does print "Unsuitable pix?  I need ten developed" —
    # and worse, silently move every annotation offset in a file that had no
    # problem to fix.
    if "<" not in s and "&" not in s:
        return visible(s), []

    chars, depth, pos = [], 0, 0
    for m in TAG_RE.finditer(s):
        chars.extend((c, depth > 0) for c in html.unescape(s[pos:m.start()]))
        if m.group(2).lower() in ITALIC_TAGS:
            depth = max(0, depth + (-1 if m.group(1) else 1))
        pos = m.end()
    chars.extend((c, depth > 0) for c in html.unescape(s[pos:]))

    out = []
    for c, italic in chars:
        if unicodedata.category(c) == "Cf":
            continue
        if not c.isspace():
            out.append((c, italic))
        elif out and not out[-1][0].isspace():
            out.append((" ", italic))
    while out and out[-1][0].isspace():
        out.pop()

    ranges, start = [], None
    for i, (_, italic) in enumerate(out):
        if italic and start is None:
            start = i
        elif not italic and start is not None:
            ranges.append({"at": start, "length": i - start})
            start = None
    if start is not None:
        ranges.append({"at": start, "length": len(out) - start})
    return "".join(c for c, _ in out), ranges


def plain_text(s):
    """The text half of flatten_clue, for the strings that have no ranges to
    keep — annotation fragments, definitions, walkthroughs. Defined in terms of
    flatten_clue so the two can never disagree about where a character lands."""
    return flatten_clue(s)[0] if isinstance(s, str) else s


@functools.lru_cache(maxsize=None)
def blog_fact_hashes():
    """{puzzle id: a hash of its blog-facts sidecar}: what a row read off a
    puzzle's blog facts depends on (tools/row_cache.py), found without parsing."""
    import blog_store
    return blog_store.hashes()


def blog_facts_for(puzzle):
    """This puzzle's row of blog facts (the sidecar puzzles/<series>/<year>/<id>.blog,
    tools/blog_store.py), or None: the blog, its name, the post's url, and per
    entry id what the write-up marks."""
    import blog_store
    return blog_store.row_for(puzzle)


def read_puzzle_file(path):
    """The puzzle in a puzzle file. Plain JSON — the file IS the payload."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as err:
        raise SystemExit(f"{path}: not valid JSON — {err}")


def read_puzzle_view(path):
    """The puzzle as every reader of derived fields wants it: through
    annotation.view_puzzle() (series, name, and each annotation's type,
    answer, indicators, linkWords, blocks, assembly derived). Read-only: a
    tool that writes the puzzle back reads the raw file with
    read_puzzle_file, or it would write the derived fields into the file."""
    import annotation
    import view_spool   # one view per puzzle for a cold build's four maps (CT_VIEW_SPOOL; off elsewhere)
    return view_spool.view(path, lambda p: annotation.view_puzzle(read_puzzle_file(p)))


def puzzle_is_annotated(puzzle):
    """Every clue that CAN be annotated has been. A linked answer's
    continuation is annotated by its leader's annotation.

    A clue the paper published with no words in it is not a gap in this site's
    work and never will be: there is nothing to explain, and no annotator,
    model or human, can write a ladder for it. Counting one against its puzzle
    marks that puzzle permanently un-annotated, which buys a full annotation
    run on it every night, for ever, to solve the clues that were already done.

    A number puzzle is never annotated (number_puzzle), though its clues may all be loose lines no hint waits on.
    """
    return not number_puzzle(puzzle) and not unannotated_clues(puzzle)


def puzzle_is_solved(puzzle):
    """Every light, and every clue entered off the grid (but a `noAnswer` line), has its answer: the index's hasSolutions, and what
    /progress/ counts as solved (tools/progress_record.py reads it too)."""
    # A row whose every square is listed as left empty has no answer to hold (full_squares.left_bare).
    bare = {(s["x"], s["y"]) for s in puzzle.get("fullSquares") or [] if s.get("empty")}
    return (all(e.get("solution") or bare and set(groups.cells(e)) <= bare for e in puzzle["entries"])
            and all(item.get("solution") for _, item in groups.off_grid(puzzle)))


def clues_by_id(puzzle):
    """[(clue id, entry)] for every clue a hint is written for: each light that is not a
    continuation (its leader's hint covers it), then every further clue of a light
    (groups.further, id groups.clue_id, read as its light's own by groups.item_entry; a
    light read as a continuation still has its own items), then each answer entered off the grid
    (groups.line_clues)."""
    continuations = groups.leader_of(puzzle["entries"])
    return ([(entry_id(e), e) for e in puzzle["entries"] if not continuations or entry_id(e) not in continuations]
            + [(groups.clue_id(e, k), groups.item_entry(e, k))
               for e in puzzle["entries"] for k in range(len(groups.further(e)))]
            + [(cid, groups.line_entry(puzzle, cid)) for cid, _ in groups.line_clues(puzzle)])


def takes_no_hints(puzzle):
    """Whether `puzzle` (a puzzle file or its index row) is owed no hint, and no solve a hint would follow: a
    numerical (`numeric`), whose answers are numbers and whose clues are arithmetic, with no definition or wordplay
    for an annotation to hold; or a quotation quiz (`quotations`), whose clues are quotations with a word left out.
    Every picker and annotate_check's --unhinted and --nothing-due ask here."""
    return number_puzzle(puzzle) or quotation_quiz(puzzle)


def number_puzzle(puzzle):
    """Whether `puzzle` (a file or its index row) is marked `numeric`: it is shown with its answers, where held, and
    never with hints."""
    return puzzle.get("numeric") is True


def quotation_quiz(puzzle):
    """Whether `puzzle` (a file or its index row) is marked `quotations` (puzzle_integrity.check_quotations): it is
    complete with no hint."""
    return puzzle.get("quotations") is True


def hints_complete(puzzle):
    """Whether the progress page counts a puzzle (a file, or for takes_no_hints its index row) as finished once
    solved: it is owed no hint (takes_no_hints), or every clue that can hold one has one (puzzle_is_annotated, the
    index's `annotated`)."""
    return takes_no_hints(puzzle) or puzzle_is_annotated(puzzle)


def unannotated(puzzle, every=False):
    """[(clue id, entry)] for the clues of clues_by_id with no annotation, the ones a run can
    be asked to write: a clue the paper printed no words for is not owed one, and a clue
    withheld on purpose (withheld_stands) is not waiting, since the run that met it shipped
    the rest of the puzzle round it and a nightly retry of the same text would meet the same
    wall. Nor is a clue that only points at others, on the grid or off it ("See 7."), once they have their
    hints (groups.points_at_hint).
    `every` lists the wordless, the withheld and the pointing lines too, for a reader that sorts them itself."""
    pairs = clues_by_id(puzzle)
    on_grid = [e for _, e in pairs if e.get("direction") != groups.OFF_GRID]
    # In a numerical a bare "(13)" is the clue, not a count that lost its words (Listener 1916).
    readable = {id(e) for e in ([e for e in on_grid if (e["clue"].get("text") or "").strip()] if takes_no_hints(puzzle) else clued(on_grid))}
    return [(cid, e) for cid, e in pairs if not e.get("annotation")
            and (every or ((e.get("direction") == groups.OFF_GRID or id(e) in readable) and not withheld_stands(e)
                           and not groups.points_at_hint(puzzle, e["clue"].get("text"))))]


def unannotated_clues(puzzle):
    """The clues puzzle_is_annotated is still waiting on (unannotated)."""
    return [e for _, e in unannotated(puzzle)]


#: An entry's record of a clue its annotation run could not annotate honestly:
#: {"why": the run's reason, "clue": the clue text it read}.
WITHHELD = "annotationWithheld"
#: Optional key of that record: why the clue is due again though its text is unchanged.
RECHECK = "recheck"
#: The `recheck` reason a write gives when it files or changes the puzzle's preamble.
RECHECK_PREAMBLE = "the puzzle's preamble was filed or changed"
#: The one for a clue a cloud run withheld for its text on a puzzle whose page image it could not open (cloud_burn.store).
RECHECK_SCAN = "the page image is kept at home and that run could not open it"

#: The one for a clue that only points at the preamble, withheld while such a hint needed a grant or a wordplay.
RECHECK_POINTER = "a clue that only points at the preamble needs no definition and no wordplay now"


def withheld_note(why, entry, recheck=None):
    """The annotationWithheld record for `entry`: the reason, the clue text and, when the
    entry has one, the answer it was withheld against (a note argued against an answer
    since corrected must not keep the clue from its hint: withheld_stands). `recheck` says why
    the clue is due once more all the same (RECHECK)."""
    note = {"why": why, "clue": entry["clue"].get("text", "")}
    if entry.get("solution"):
        note["answer"] = entry["solution"]
    if recheck:
        note[RECHECK] = recheck
    return note


def withheld_recorded(entry):
    """Whether `entry` carries a withheld record written against the clue text and answer it
    holds now, a `recheck` mark or not. What a reader that only asks "is there a reason on file"
    wants (the validator, the loss check, a bare null that must not drop the record)."""
    held = entry.get(WITHHELD)
    return (isinstance(held, dict) and "annotation" not in entry
            and held.get("clue") == entry["clue"].get("text", "")
            and held.get("answer", entry.get("solution")) == entry.get("solution"))


def blank_lights_asked_again(puzzle):
    """Whether a solve may be asked for the puzzle's blank lights. A light a model's solve left
    blank whose clue is withheld (its definition sits mid-clue) is not asked for again: a retry
    meets the same wall and withdraws the hints of every other clue; the puzzle is hinted round
    it. withheld_recorded is the one test of a withheld clue (a `recheck` mark is still one: the
    solve is not the thing asked for again). Nor is a light set aside for a misread scan answer
    (provenance.set_aside): no fill puts a word there, only its hint does. Nor is a light whose printed clue
    we do not hold (clue.unsourced): its answer waits for the clue. Here, not in the planner: a
    puzzle's write asks it (recheck_for_preamble), and the planner's imports must not come with every write."""
    blank = [e for e in puzzle["entries"] if not e.get("solution") and not e["clue"].get("unsourced")]
    if blank and provenance.model_partial(puzzle) and all(
            withheld_recorded(e) or entry_id(e) in provenance.set_aside(puzzle) for e in blank):
        return False
    return bool(blank)


def stuck_unsolved(puzzle):
    """Why no run can finish the answers of an unsolved puzzle, for set_aside.on_site: "numbers", a number puzzle
    whose answers we do not hold; "withheld", a model's solve left blank only lights whose clue is withheld or not
    held and every other clue is hinted or withheld; else None."""
    if puzzle_is_solved(puzzle):
        return None
    if number_puzzle(puzzle):
        return "numbers"
    if (provenance.model_partial(puzzle) and not blank_lights_asked_again(puzzle) and puzzle_is_annotated(puzzle)
            and all(item.get("solution") for _, item in groups.off_grid(puzzle))):
        return "withheld"
    return None


def withheld_stands(entry):
    """Whether `entry` is withheld and its clue still reads as it did when the
    run withheld it. A clue cut short in the OCR, mended since (a re-read, a
    source_clue_wrong row), is due again; so is any clue whose text moved, and
    any whose answer is no longer the one the note was written against (a note
    with no recorded answer stands on the clue text alone). So is a clue whose
    note carries `recheck` (tools/recheck_withheld.py: new evidence, such as the page
    scan, is worth one more look): the run that withholds it again writes a fresh note
    without the key, so each clue is bought once."""
    return withheld_recorded(entry) and not entry[WITHHELD].get(RECHECK)


def withheld_clues(puzzle):
    """{entry id: why} for every withheld clue whose record still matches (withheld_recorded:
    one marked `recheck` is due again but still has its reason on file).

    One per clue rather than one per puzzle, because the alternative was the
    puzzle: until 11-04 a run that met one clue it could not annotate honestly
    (a clue cut short in the copy we hold, or a word doing two jobs that the
    wordplay grammar refuses) withdrew the whole puzzle, and 46 puzzles that
    day lost the hints for every other clue over one or two. The reason is kept
    on the entry so the clue can be fixed or retried later; the app does not
    read it."""
    return {cid: e[WITHHELD].get("why", "") for cid, e in clues_by_id(puzzle) if withheld_recorded(e)}


def clue_coverage(puzzle):
    """How many of a puzzle's entries a solver can read, out of how many there are.

    A count and not a flag. "Has clues" collapses two cases that want opposite
    answers: a puzzle missing one clue of 28 is still a solvable grid, and one
    missing all 28 is a picture of a lattice. Only the ratio separates them, so
    the ratio is what the index carries and each reader picks its own line.

    Readable is clued(), the same test puzzle_is_annotated excuses.

    A one-character clue counts as present, because it is one: ")" is the whole
    of CLOSE BRACKETS and a line of morse the whole of MORSE. What stays
    uncounted is an entry the paper printed nothing for. Even so, a reader
    deciding anything off this wants a ratio with room in it rather than a line
    at one missing entry — a setter who prints a blank clue on purpose leaves a
    grid that is still entirely solvable.

    In a `looseClues` puzzle a light whose clue is one of the lines lacks none: the lines are counted in its place.
    """
    if puzzle.get("noClueList"):   # the preamble says what every light holds
        return {"present": len(puzzle["entries"]), "total": len(puzzle["entries"])}
    if puzzle.get("looseClues"):
        own = [e for e in puzzle["entries"] if "lines" not in e["clue"]]
        lines = puzzle.get("offGrid") or []
        return {"present": len(clued(own)) + sum(has_words(i["clue"].get("text")) for i in lines),
                "total": len(own) + len(lines)}
    return {"present": len(clued(puzzle["entries"])),
            "total": len(puzzle["entries"])}


def cold_solvable(row):
    """Whether a model may solve an index row's puzzle cold: its answer key is
    not a blog's write-up (`writeupKeyed`, provenance.writeup_keyed: a blank
    there is a parser miss, and apply_solution.py refuses the fill), and it can
    read the clues of a majority of the entries (a row without `clues` has
    them all).

    A majority, not "any clue at all": unclued entries come out of the
    crossings, and apply_solution.py's crossing check cannot tell an invented
    fill that happens to interlock from a solved one. A gap or two the rest of
    the grid pins down is fine; past that the model is writing the puzzle."""
    if row.get("writeupKeyed"):
        return False
    coverage = row.get("clues")
    return not coverage or coverage["present"] * 2 > coverage["total"]


# A sentence of the page's note that is only a link: "Click here for a
# printable version of this crossword.", "For a printable version of this
# crossword, click here", and any sentence pointing "here" at annotated
# solutions or a printable/pdf copy. The link is not in the text, so on our
# page it is a promise of something that is not there. Anchored on a
# sentence's start, so "To see the clues please click here Method: Solve the
# clues ..." keeps its method. A note left with no word at all ("x") is none.
LINK_SENTENCE = re.compile(
    r"(?:^|(?<=[.!?a-z]))\s*(?:Click here|For an? (?:printable|pdf))\b[^.]*(?:\.|$)"
    r"|(?:^|(?<=[.!?)a-z]))\s*(?:(?:To see|For (?:the|an?)|An?)\b|(?=Annotated))[^.!?)]*"
    r"\b(?i:annotated|printable|pdf)\b[^.!?]*\bhere\b[^.!?]*(?:[.!?]|$)")
