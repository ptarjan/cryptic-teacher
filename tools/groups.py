"""Linked answers: one answer spread over several lights ("See 21").

The leader, the light that prints the answer's clue, carries `group`: the
answer's lights in word order, naming again any light the answer repeats.
The leader is first unless the paper printed the clue on a later light:
cryptic-21673 clues VESTED INTEREST at 26-across and prints nothing at
25-across, so 26-across holds ["25-across", "26-across"] (validate_annotations
check_groups says which lights may come before their leader). Every other
light of the answer carries nothing, neither a group nor an annotation. A light may continue more than
one answer: cryptic-27188's 12-across AND ONE ends both 1-across's HUNDRED AND
ONE and 13-across's THOUSAND AND ONE, so it is in both leaders' groups.

A light may also start more than one answer: Genius 209's 22-across IVOR
starts both IVOR HUGH JEGO and IVOR SORE BEACH BUM, two printed clues. The
first is the entry's own clue, group and annotation; each further one is an
item of the entry's `alsoLeads`, {clue, group, annotation}, in print order,
and its group starts on the light: the FT prints "28 and 7", "28 and 11" and
"28, 29 and 23" as three clues under head 28, and 11-across, 29-across and
23-across keep "See 28" as printed (join_shared files them; the clue is never
put on the pointer light). The holder of a
linked answer is the dict carrying its clue, group and annotation: the leader
entry itself, or one of those items.

A light may be an answer by itself and start a linked one as well: Listener
1418 prints "25. Site of mineral spring (3)" for 25-across alone, and
"25-1-52. Shaped like a spade..." for the run through 25, 1 and 52. The entry
is then as any unlinked light's, with no `group`, and its `alsoLeads` holds the
linked clue. clues_of(e) is every clue a light holds; holders(e) the linked
ones among them.

A light of a group may also be an answer of its own: cryptic-21893's 21-down
THERE and 1-across PUBLIC each carry a clue, and also finish 11-across's
BATTLE HYMN OF THE REPUBLIC. The holder names such lights in `selfClued`;
they keep their own clue, annotation and group, and are not that answer's
continuations (holder_of, leader_of and group_of pass them by). A pointer
light may be named too when it continues another answer: cryptic-25126's
20-across MINOR, "See 17", ends MAJOR AND MINOR and also ASIA MINOR.

A light may be read one way in one answer and the other way in another: Listener
439's 13-down, SA, starts "(13-37)" and ends "(52-13U)", ULNAS. The holder that
reads it against the way it is stored names it in `backwards`; read_in gives the
light as that answer reads it.

A light may also hold two answers at once, each with a clue printed for it
(`alsoClued`, Listener 3507), and one clue line may lead to two answers, each by
the whole of its words (`alsoAnswers`, Listener 3510). Every further clue or
answer has a hint of its own, on its own item. Which clues a light has is said
here and nowhere else: clues_of, further, also_clues and item_entry for a light,
line_clues and line_entry for a clue line.

A clue line may carry on another's answer the same way (Listener 2652's "See 10"): the leader line holds `group`, line
ids in word order, and line_entry reads it as the one answer (_joined). puzzle_write sets it (link_pointed_lines).
"""

import itertools
import re
from collections import Counter, defaultdict

# What a continuation leg's clue is made of once its enumeration is off: the
# word "see", the numbers it points at, the directions they name ("across",
# "dn", or glued on: "See 12a") and the words that join them. Nothing else.
# A clue that OPENS "See N" and goes on is wordplay referring to N, not a
# pointer: The Nation's 3257 printed 1-across "See 2 if confused about final two
# parts of clues (7)" (WITNESS, TWINS+ES), and cryptic 27,884 "See 5 across out
# to find another date". The space after "see" is optional because the paper's
# markup does not always print one: cryptic-23101's 9-across reads "See10".
# A page of two diagrams names its light's own: "See 24(A), 6(B), and 11(B)".
# This is the one statement of the shape: puzzle_io.is_continuation, the
# linked-enumeration normaliser, every parser and cross_validate read it here.
POINTER = re.compile(
    r"(?i)^see(?![a-z])(?:[\s\d½,&.]|(?<=\d)\([a-z]\))*"
    r"(?:(?:across|down|and|or|also|above|dn|ac|a|d)\b(?:[\s\d½,&.]|(?<=\d)\([a-z]\))*)*$")
# The leg's own cell count some papers print beside a pointer ("See 2 (6)").
_POINTER_COUNT = re.compile(r"\s*\(\s*\d[\d\s,.;'’\-–]*\)\s*$")
_WRAPPED = re.compile(r"(?i)^\(\s*(see\b[^()]*)\)")
_NUMBER = re.compile(r"\d+")
#: A printed number with a half, "3½" (lettered.HALF).
_HALVED = re.compile(r"(\d+)½")


def is_pointer(text, counted=False):
    """Is this clue text nothing but "See N" (a pointer at another light)?

    `counted` also accepts the leg's own count after it ("See 2 (6)",
    "(See 16 Across) (3)") for readers that see the raw printed line."""
    text = (text or "").strip(" .…\t\n")
    if counted:
        text = _POINTER_COUNT.sub("", _WRAPPED.sub(r"\1", text)).strip(" .…\t\n")
    return bool(POINTER.match(text)) and bool(_NUMBER.search(text))


#: The letter some papers print after a clue's number, its way in the grid: "22R." (reversed), "76u" (up).
_WAY_LETTER = re.compile(r"(?<=\d)[A-Za-z](?![A-Za-z])")


def points_on(text):
    """Is this clue line nothing but "See N", N as the paper names its lines ("See 22R.", "See 76u")? Its answer is line
    N's or a part of it, so there is nothing in it to hint (points_at_hint)."""
    return is_pointer(_WAY_LETTER.sub("", text or ""), counted=True)


# A pointer that opens a clue and is set off from the rest by brackets: "(See 14) (Lion, strong and
# willingly ancient!)" on canberra-880321, "See 1 (Alias Maria)" on canberra-841229.
_OPENING = re.compile(r"(?i)^(?:\(\s*(?P<wrapped>see\b[^()]*)\)\s*(?=\S)|(?P<bare>see\b[^()]*)(?=\(.*\)$))")


def opening_pointer(text):
    """The numbers named by a pointer that opens a clue with a definition of its own after it, else [].

    The brackets are what tell it from wordplay that refers to a light: "See 2 if confused about ..." is not one."""
    text = (text or "").strip(" .…\t\n")
    m = _OPENING.match(text)
    said = m and (m["wrapped"] or m["bare"]).strip()
    return [int(n) for n in _NUMBER.findall(said)] if said and is_pointer(said) else []


def pointer_target(text, counted=False):
    """The first number a pointer names, 3.5 for "See 3½" (lettered.place), or None for a real clue (is_pointer)."""
    if not is_pointer(text, counted):
        return None
    m = _NUMBER.search(text)
    return int(m.group()) + 0.5 if _HALVED.match(text, m.start()) else int(m.group())


_LIGHT = r"\d{1,2}(?:\s*(?:across|down|acr|ac|dn)\b|\s*\((?:across|down)\)|[ad]\b)?\.?"
#: The print's head of a linked clue left in its words: "With 66 across in the pantomime", "and 20: Highlights",
#: "& 19 Extremely popular". Only at the start: "a flower with 1 across" and "He split a philtre with 23" are
#: references a clue makes in its own words, to another answer as often as to its own second half.
_HEAD = re.compile(rf"^[^\w&]*(?:with|and|&)\s*({_LIGHT}(?:\s*(?:,|and\b|&)\s*{_LIGHT})*)", re.IGNORECASE)


#: The same head printed as bare numbers, "5 11, 9 points altogether": the clue keeps "11, " at the front of its words.
#: A clue may open that way in its own words ("11, station in Australia"), so only head_names, against lights whose whole
#: clue points back at this one, makes it a head: a clue cannot define its answer by a light that has no clue but itself.
#: The number may carry its direction and then needs no comma: "10 across Wrongly lie on bed" over 10-across's "See 2".
#: The words after it must open like a clue, on a capital or a figure: "28 down from the tarmac" is TAKEOFF defined by
#: 28-down's SKIT, whose own "See 30 across" is its definition in turn, and the two are separate answers.
_SAID = r"\d{1,2}\s*(?:across|down|acr|ac|dn)\b\.?"
_BARE_HEAD = re.compile(rf"^((?i:(?:(?:{_SAID}|\d{{1,2}})\s*(?:,|&|and\b)\s*)*{_SAID})(?=\s*,?\s+\S)"
                        r"|\d{1,2}(?:\s*,\s*\d{1,2})*(?=\s*,\s+\S))\s*,?\s+(?!\W*[a-z])")


def bare_head(text):
    """The length of the bare numbers a clue's words open with ("11, ", "10 across "), else 0."""
    m = _BARE_HEAD.match(text or "")
    return m.end() if m else 0


def head_label(text):
    """[(number, "across"/"down"/None)] of the other lights the head of a linked clue's words names, else []."""
    m = _HEAD.match(text or "") or _BARE_HEAD.match(text or "")
    if not m:
        return []
    out = []
    for token in re.findall(_LIGHT, m.group(1), re.IGNORECASE):
        n, way = re.match(r"(\d+)\W*([A-Za-z]*)", token).groups()
        out.append((int(n), {"a": "across", "d": "down"}.get(way[:1].lower())))
    return out


def head_names(lead, others):
    """Whether `lead`'s clue opens by naming exactly the entries `others`, in that order."""
    label = head_label((lead.get("clue") or {}).get("text"))
    return bool(label) and len(label) == len(others) and all(
        o["number"] == n and way in (None, o["direction"]) for (n, way), o in zip(label, others))


#: The label of a linked clue copied into its words, in whatever state the reader left it: "10, 19 down", "15 & 7.",
#: "25d", ".26", "/20", ", 24 Across", "and 24", "across and 15 down" (the 1 before "across" lost). One light of it:
_LABEL_LIGHT = re.compile(r"(?:(\d{1,2})(?:(ac|dn|[ad])\b\.?|\s*((?i:across|down|acr|ac|dn))\b\.?|(?![\w'’]))|((?i:across|down))\b)")
_LABEL_JOIN = re.compile(r"\s*(?:[,&/]|and\b)\s*")
#: What follows it opens like a clue: a capital, after a quotation mark or a bracket or none.
_CLUE_OPENS = re.compile(r"[.,:;]?\s+(?=[\"'‘“(]*[A-Z])")
#: The end of the clue printed before, its count last, that ran in ahead of the label: "viewers (8) ".
_TAIL = re.compile(r"^([a-z][^()]*?)\s*\((\d{1,2}(?:\s*[,\-–]\s*\d{1,2})*)\)\s+")


def _read_label(text, number):
    """(the length of the label `text` opens on, [(number or None, direction or None)] of its other lights, whether a
    comma, an "and" or the clue's own `number` marks it as a label), or None."""
    at = len(text) - len(text.lstrip(" ./"))
    said, marked = [], False
    if m := _LABEL_JOIN.match(text, at):
        at, marked = m.end(), "/" not in m.group()
    while m := _LABEL_LIGHT.match(text, at):
        n, way = m.group(1), m.group(2) or m.group(3) or m.group(4)
        said.append((n and int(n), way and {"a": "across", "d": "down"}[way[0].lower()]))
        at = m.end()
        join = _LABEL_JOIN.match(text, at)
        if not join or not _LABEL_LIGHT.match(text, join.end()):
            break
        at, marked = join.end(), True
    opens = _CLUE_OPENS.match(text, at)
    if not said or not opens:
        return None
    if len(said) > 1 and said[0][0] == number:
        said = said[1:]
    return opens.end(), said, marked


def linked_label(text, number, others):
    """(tail, its count, cut, marked) when the clue `text` of light `number` opens on the label that names exactly the
    entries `others` in their order, else None. `tail` is the end of the clue before that ran in ahead of the label
    ("" for none), `cut` where the clue's own words start. "11 7's Friday" and "9 features back" are references: what
    follows a label opens like a clue. That `others` point back at this light is the caller's to know."""
    text = text or ""
    tail = _TAIL.match(text)
    start = tail.end() if tail else 0
    got = _read_label(text[start:], number)
    if not got:
        return None
    cut, said, marked = got
    if len(said) != len(others) or (tail and not marked) or not all(
            (n == o["number"] or (n is None and marked)) and way in (None, o["direction"])
            for (n, way), o in zip(said, others)):
        return None
    return (tail.group(1) if tail else ""), (tail.group(2) if tail else None), start + cut, marked


def may_label(text):
    """Whether a clue's words open on something that reads as a label, whoever it names."""
    text = text or ""
    tail = _TAIL.match(text)
    return _read_label(text[tail.end() if tail else 0:], None) is not None


def _strays(text, start):
    """Offsets of the quotation marks from `start` on that bad copying added, where the pairs left are certain: a mark
    doubled at a word's end ('"holy""') closed its quotation, so the next closing mark with none open is a stray."""
    gone, opened, doubled = set(), False, False
    for m in re.finditer('"+', text[start:]):
        a, b = start + m.start(), start + m.end()
        after_word, before_word = a > start and not text[a - 1].isspace() and text[a - 1] != "(", b < len(text) and text[b].isalnum()
        if after_word == before_word or b - a > 2:
            return set()
        if before_word:
            if opened or b - a > 1:
                return set()
            opened = True
        elif opened:
            opened = False
            if b - a == 2:
                doubled = True
                gone.add(b - 1)
        elif doubled and b - a == 1:
            doubled = False
            gone.add(a)
        else:
            return set()
    return set() if opened else gone


def label_offsets(text, cut):
    """The offsets of `text` that stay once the label up to `cut` and the stray quotation marks after it go."""
    gone = _strays(text, cut)
    return [i for i in range(cut, len(text)) if i not in gone]


def without_label(text, number, others):
    """The clue's own words where `text` opens on a label naming `others` (linked_label), else None."""
    got = linked_label(text, number, others)
    return got and "".join(text[i] for i in label_offsets(text, got[2]))


def label_cut(served, printed, eid, entries):
    """Whether `printed` is `served` with only the label of its linked answer taken off (without_label): `eid` leads the
    group that label names, so no word of the clue changed. Marks do not count."""
    by_id = {entry_id(e): e for e in entries}
    lead = by_id.get(eid) or {}
    ids = lead.get("group") or []
    if ids[:1] != [eid] or not all(i in by_id for i in ids):
        return False
    words = without_label(served, lead["number"], [by_id[i] for i in ids[1:]])
    return words is not None and re.findall(r"\w+", words) == re.findall(r"\w+", printed or "")


def share_lights(groups, runs, by_id):
    """Lay answers that share a light into `groups` ({entry id: ids}): each leader's lights are its
    run (`runs`: {leader id: ids in reading order}), and a member clued for itself (`by_id`'s clue
    text) keeps its own group and is named in the leader's `selfClued`."""
    for leader, ids in runs.items():
        groups[leader] = ids
        for member in dict.fromkeys(m for m in ids[1:] if m != leader):
            if not is_pointer(by_id[member]["clue"], counted=True):
                by_id[leader].setdefault("selfClued", []).append(member)
            elif set(groups.get(member, ids)) == set(ids):
                groups[member] = ids


def entry_id(e):
    """An entry's id, "<number>-<direction>" ("21-across"): what `group` lists
    and annotations are keyed by. Derived, never stored."""
    return f"{e['number']}-{e['direction']}"


def unaltered_answer(e, word):
    """The refusal text, else None, for writing `word` as the answer of light `e`.

    A light the file marks `alteration` (a Genius or Azed whose rule enters a letter other than the
    answer's) holds the entered word; `alteration.from` is the answer before the alteration, and its
    crossing partners are altered too. No answer writer (hand_answers, apply_blog_answers,
    source_rows.correct_source_answers) may put that word in the light: the rule lives here once."""
    unaltered = "".join(c for c in ((e.get("alteration") or {}).get("from") or "").upper() if "A" <= c <= "Z")
    if unaltered and (word or "").upper() == unaltered:
        return (f"{entry_id(e)} is entered altered by the puzzle's own rule: the grid holds "
                f"{e.get('solution')}, and {word} is the answer before the alteration, not the entry")
    return None


def square_named(edges, name):
    """The one square (x, y) that `name` ("B3", "3B", "Hr", or "B3-B7" by its first) calls by the names along the
    grid's `edges` (`edgeLabels`), or None. Where one side's letters are capitals and the other's small (Listener 1841),
    their case tells a column from a row."""
    first = re.split(r"\s*[-\u2013\u2014]\s*", name)[0].replace(" ", "")

    def names(*sides):
        """The names of each column or row, which either of its two ends may give."""
        printed = [(edges.get(side) or {}).get("labels") or [] for side in sides]
        return [{text for text in ends if text} for ends in itertools.zip_longest(*printed)]
    for fold in (str, str.upper):
        found = [(x, y) for x, cols in enumerate(names("top", "bottom")) for y, rows in enumerate(names("left", "right"))
                 if any(fold(first) in (fold(c + r), fold(r + c)) for c in cols for r in rows)]
        if found:
            break
    return found[0] if len(found) == 1 else None


def cells(e):
    """The (x, y) squares entry e covers, in order: the ones it lists (`cells`, a light of a puzzle with
    `lightPaths`), else its plain run across or down from `position`."""
    if e.get("cells"):
        return [(c["x"], c["y"]) for c in e["cells"]]
    x, y = e["position"]["x"], e["position"]["y"]
    return [(x + i, y) if e["direction"] == "across" else (x, y + i) for i in range(e["length"])]


def shared_squares(entries):
    """How many squares the lights `entries` of one linked answer have twice: an answer that turns from one light into the
    other where they cross has one letter there, and the print may count it once ("19 and 20 An embarrassing dependent (11)"
    over an across light that ends where the down one starts: Times 3,491). A light no grid has placed yet has none to share,
    and one the clue names twice (Guardian 22,575's "10,12,10") crosses nothing by it."""
    lights = {id(e): e for e in entries}.values()
    squares = [at for e in lights if e.get("cells") or e.get("position") for at in cells(e)]
    return len(squares) - len(set(squares))


#: Words a preamble or a cell of its table prints in italics, "_A_", kept as typed.
PREAMBLE_ITALIC = re.compile(r"(?<!\w)_(?=[^\s_])([^_]*[^\s_])_(?!\w)")
#: Single letters a preamble joins by underscores it prints, a number's digits in groups: "X_Y_Z" (Listener 4088).
PRINTED_UNDERSCORES = re.compile(r"(?<!\w)[A-Za-z](?:_[A-Za-z])+(?!\w)")


def preamble_tables(table):
    """The tables of a `preambleTable`, in the order they stand: a page prints one, `{"after", "rows"}`, or a list of them."""
    return table if isinstance(table, list) else [table] if table else []


def has_paths(puzzle):
    """Whether any light of the puzzle may follow its own squares."""
    return bool(puzzle.get("lightPaths"))


def ways_through(puzzle, entries):
    """{(x, y): {"across", "down"}}: which ways the lights of `puzzle`, its `entries` and unclued ones, run through each square."""
    # An unclued light, straight or bent, is a light an entry can cross: at a square it steps to or from the other way.
    ways = defaultdict(set)
    for light in puzzle.get("unclued") or []:
        run = [(c.get("x"), c.get("y")) for c in light.get("cells") or []]
        for a, b in zip(run, run[1:]):
            for at in (a, b):
                ways[at].update(way for way, same in (("across", 0), ("down", 1)) if a[same] != b[same])
    for entry in entries:
        for at in cells(entry):
            ways[at].add(entry["direction"])
    return ways


def crossing_nothing(puzzle, entries):
    """The ids of those `entries` of two squares or more, plain runs, that no other of them and no unclued light crosses.
    A light that the `spread` lines give a letter for each square is checked by their answers, and is none of them."""
    ways = ways_through(puzzle, entries)
    spread = Counter(lid for item in puzzle.get("offGrid") or () for lid in item.get("spread") or ())
    return {entry_id(e) for e in entries if e["length"] > 1 and spread[entry_id(e)] != e["length"]
            and all(ways[at] == {e["direction"]} for at in cells(e))}


def straight(squares):
    """"across" or "down" when the squares are one line, each next to the one before, going one way (either way)
    without wrapping; else None."""
    steps = {(b[0] - a[0], b[1] - a[1]) for a, b in zip(squares, squares[1:])}
    if len(steps) != 1:
        return None
    return {(1, 0): "across", (-1, 0): "across", (0, 1): "down", (0, -1): "down"}.get(steps.pop())


def unturned(puzzle):
    """A copy of a puzzle with `lightPaths` in which each listed light is the plain run over the same squares, for
    the checks of a grid's runs; None when a light is no straight run (bent, diagonal, wrapped, listed out of line)."""
    entries = []
    for e in puzzle.get("entries") or []:
        if e.get("cells"):
            squares = cells(e)
            way = straight(squares)
            if not way:
                return None
            x, y = min(squares)
            e = {k: v for k, v in e.items() if k != "cells"}
            e.update(direction=way, position={"x": x, "y": y}, length=len(squares))
        entries.append(e)
    return {**puzzle, "entries": entries}


#: The entry keys that list further clues of one light, each an item with a hint of its own.
FURTHER = ("alsoLeads", "alsoClued")
#: What an item holds of its hint. The rest of an `alsoClued` item is the clue itself.
HINT_KEYS = ("annotation", "annotationWithheld")


def further(e):
    """[the item that carries the hint] of each clue entry e holds beside its own: a linked answer it starts
    (`alsoLeads`), or a clue printed for another answer in the same squares (`alsoClued`)."""
    return [item for key in FURTHER for item in e.get(key) or []]


def clues_of(e):
    """The clues entry e holds, each as the dict carrying its hint: e itself, whose
    clue may be the light's alone or a linked answer's, then its further ones."""
    return [e, *further(e)]


def shares_light(e):
    """Whether entry e (or item_entry's view of one of its clues) is a light that holds the answers of several clues
    at once (`alsoClued`). Its `solution` is then what the squares hold and no clue's answer: each hint says its own
    (`spelling`; annotation.own_answer)."""
    return bool(e.get("alsoClued"))


def _seen_as(e, k, dropped):
    """Entry e with its further clue k in place of its own, less the keys of `dropped`."""
    item, own = further(e)[k], {key: v for key, v in e.items() if key not in (*FURTHER, *dropped)}
    if "clue" in item:
        return {**own, **item}
    clue = {key: v for key, v in item.items() if key not in HINT_KEYS}
    beside = [{**e["clue"]}] + [x for x in e["alsoClued"] if x is not item]
    return {**own, "clue": clue, "alsoClued": beside, **{key: item[key] for key in HINT_KEYS if key in item}}


def holders(e):
    """The linked answers entry e starts, as holders: the clues it holds that
    have a group. A light's plain clue is none of them; [] when it leads none."""
    return [h for h in clues_of(e) if h.get("group")]


def linked(entries):
    """[(leader entry, holder)] for every linked answer in the puzzle, in
    entry order, a leader's own answer before its alsoLeads."""
    return [(e, h) for e in entries for h in holders(e)]


def clue_id(e, k):
    """The id the annotate run gives entry e's further clue k: "22-across/2",
    the second clue of 22-across (its own is the first)."""
    return f"{entry_id(e)}/{k + 2}"


def also_clues(entries):
    """[(clue id, entry index, k, item)] for every further clue of a light."""
    return [(clue_id(e, k), i, k, item) for i, e in enumerate(entries) for k, item in enumerate(further(e))]


def item_entry(e, k):
    """Entry e's further clue k as an entry of its own: the light's number,
    direction, length and solution, with the item's clue, group and
    annotation in place of the light's (the light's withheld note and blog
    facts, which are about the light's own clue, left off). What a reader written for one
    clue per light reads to score or count that clue."""
    # `selfClued` is the light's own group's: an item's group is its own, and only an item's own selfClued applies to it.
    return _seen_as(e, k, (*HINT_KEYS, "blog", "selfClued", "backwards"))


def clue_entries(entries):
    """Every printed clue as an entry: each light, then its further ones
    (item_entry) straight after it, as the app lists them."""
    return [x for e in entries for x in [e, *(item_entry(e, k) for k in range(len(further(e))))]]


def as_leader(puzzle, i, k):
    """A copy of puzzle in which entries[i]'s further clue k is that light's
    own clue, group and annotation, and it leads nothing else: what a check
    written for one answer per light reads to check that answer."""
    entries = list(puzzle["entries"])
    entries[i] = _seen_as(entries[i], k, ("annotation", "selfClued", "backwards"))
    return {**puzzle, "entries": entries}


def join_shared(puzzle, shared):
    """Put each shared-head clue on its light as an alsoLeads item, in print
    order, and fill the lights it stands in for ("-") with "See N".

    `shared` is [(clue, whole answer or None)], a clue {lights: [(number,
    direction), ...] in the order its head prints them, clue: its text,
    enumeration: its count}: a clue whose head starts on a light another
    clue's head starts on (Genius 209's "22,17,3" and "22,2,5", the FT's "28
    and 7" and "28 and 11"), with the clue's `separators` over its first light
    when it has them, and the `label` the page prints at its number where that
    says more than its lights ("16R-57"), and the `selfClued` of its lights that are answers of their own too. The item's group
    starts on that light. A light
    that only that clue reaches was laid as "-" and now reads "See N", with
    the direction when it is not the head's. Any other
    tail (one the paper printed as "See N") is left as it is.

    `shared` is the whole of what the page prints at those heads: items an earlier reading of the page laid there (the
    machine's copy the typed clues go into: nation-648's 1 down) give way to it, and are not listed twice."""
    import enumeration
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    for head in {f"{c['lights'][0][0]}-{c['lights'][0][1]}" for c, _ in shared}:
        by_id[head].pop("alsoLeads", None)
    for c, _ in shared:
        (n, way), ids = c["lights"][0], [f"{x}-{d}" for x, d in c["lights"]]
        lead = by_id[ids[0]]
        keys = {"separators": c["separators"]} if c.get("separators") else {}
        lead.setdefault("alsoLeads", []).append({**({"label": c["label"]} if c.get("label") else {}),
                                                 "clue": enumeration.clue(c["clue"], **keys), "group": ids,
                                                 **({"selfClued": c["selfClued"]} if c.get("selfClued") else {})})
        for x, d in c["lights"][1:]:
            e = by_id[f"{x}-{d}"]
            if e["clue"].get("text") == "-":
                e["clue"] = {"text": f"See {n}" if d == way else f"See {n} {way}"}
    return puzzle


OFF_GRID = "offgrid"


def page_order(puzzle):
    """The entries in the order the page lists their clues: that of its own lists (`clueGroups`), any other after them; else across
    by number, then down."""
    entries = sorted(puzzle.get("entries") or [], key=lambda e: (e["direction"] != "across", e["number"]))
    at = {i: k for k, i in enumerate(i for g in puzzle.get("clueGroups") or () for i in g.get("lights") or ())}
    return sorted(entries, key=lambda e: at.get(entry_id(e), len(at)))


def off_grid(puzzle):
    """[(id, item)] for each clue whose answer takes no light (`offGrid`):
    item k (1-based) is "<k>-offgrid", what entry_id gives its as_entry. A line that has no answer of its own
    (`noAnswer`) is passed over: nothing answers, checks or explains it."""
    return [(f"{k}-{OFF_GRID}", item) for k, item in enumerate(puzzle.get("offGrid") or [], 1)
            if not item.get("noAnswer")]


def clue_holders(puzzle):
    """[(id, the object that holds the clue's words and its hint)] of every clue the paper printed: each entry, then each of
    off_grid's lines. What corrects a clue's words, or asks whether they were changed, goes over these."""
    return [(entry_id(e), e) for e in puzzle.get("entries") or []] + off_grid(puzzle)


def line_clues(puzzle):
    """[(id, the item that carries the hint)] for each answer owed a hint off the grid: off_grid's items, each followed by
    the further answers its whole clue leads to (`alsoAnswers`), "3-offgrid/2" the second of line 3. A line another
    line's `group` carries on (line_leader_of) owes none of its own, and a torn one (clue_reads.torn_lines) none at all."""
    from clue_reads import torn_lines  # clue_reads reads this module
    carried = {*line_leader_of(puzzle), *(f"{k}-{OFF_GRID}" for k in torn_lines(puzzle))}
    return [x for cid, item in off_grid(puzzle) if cid not in carried
            for x in [(cid, item), *((f"{cid}/{n}", more) for n, more in enumerate(item.get("alsoAnswers") or [], 2))]]


def line_entry(puzzle, cid):
    """The answer `cid` of line_clues seen as an entry, as as_entry shows a line. Of a line with `alsoAnswers` it is that
    one answer: its hint, and its share of the line's letters, which are the answers end to end, all of one length."""
    line, _, nth = cid.partition("/")
    e = as_entry(puzzle, line)
    if e.get("group"):
        return _joined(puzzle, e)
    if not e.get("alsoAnswers"):
        return e
    n, size = int(nth or 1) - 1, e["length"] // (1 + len(e["alsoAnswers"]))
    out = {k: v for k, v in e.items() if k != "alsoAnswers" and (not n or k not in HINT_KEYS)}
    out.update(e["alsoAnswers"][n - 1] if n else {}, length=size)
    if n:
        out[LINE_ID] = cid    # entry_id gives its line alone (answer_id)
    if e.get("solution"):
        out["solution"] = e["solution"][n * size:(n + 1) * size]
    return out


def answer_id(e):
    """entry_id, but "3-offgrid/2" of a line_entry that is its line's second answer: which of a line's answers it is."""
    return e.get(LINE_ID) or entry_id(e)


def line_leader_of(puzzle):
    """{line id: its leader's} of the clue lines that carry on another line's answer ("See 10"): the leader's `group`
    names its own line and theirs, in word order, as a linked entry's names lights."""
    return {other: cid for cid, item in off_grid(puzzle) for other in item.get("group") or () if other != cid}


#: One number a pointer or a line's label names, with the direction or way letter that follows it, if any.
_PLACE = re.compile(r"(?i)(\d+)\s*(across|down|ac|dn|[a-z])?(?![a-z])")
_WAY = {"across": "a", "ac": "a", "down": "d", "dn": "d"}


def _places(text):
    """[(number, way)] that `text` names: "a", "d", a way letter of the paper's own ("22R", "76u"), or "" for none."""
    return [(int(n), _WAY.get(way.lower(), way.lower())) for n, way in _PLACE.findall(text)]


def _hinted_places(puzzle):
    """_places of each light and clue line that has its hint, a part of a linked answer by its leader's. A line with no
    label is named by the lights its words open with ("[17a-41u-18a]")."""
    entries, out, heading = puzzle["entries"], [], ""
    by_id, lights = {entry_id(e): e for e in entries}, leader_of(entries)
    for eid, e in by_id.items():
        if any(x.get("annotation") for x in (*clues_of(e), *clues_of(by_id.get(lights.get(eid), e)))):
            out.append((e["number"], _WAY.get(e["direction"], "")))
    items, carried = dict(off_grid(puzzle)), line_leader_of(puzzle)
    for k, line in enumerate(puzzle.get("offGrid") or [], 1):
        heading = line.get("heading", heading)
        if (items.get(carried.get(f"{k}-{OFF_GRID}")) or line).get("annotation"):
            listed = _WAY.get((heading or "").split(" ")[0].lower(), "")
            label = line.get("label") or "".join(re.findall(r"^\[([^\]]*)\]", line["clue"].get("text") or ""))
            out += [(n, way or listed) for n, way in _places(label)]
    return out


def points_at_hint(puzzle, text):
    """Whether `text` only points (points_on) and every clue it names has its hint. A number printed with no way is met
    by any clue of that number."""
    if not points_on(text):
        return False
    hinted = _hinted_places(puzzle)
    named = _places(_POINTER_COUNT.sub("", _WRAPPED.sub(r"\1", text.strip(" .…"))))
    return bool(named) and all(any(n == m and (way == other or not way or not other) for m, other in hinted)
                               for n, way in named)


def _joined(puzzle, leader):
    """as_entry(leader) seen as the one answer of the lines its `group` names: their letters end to end, a word break
    between lines unless the leader's own count speaks for the whole, and for lines altered before entry the words
    they were made from, side by side. The stored lines keep their own letters and alterations."""
    import enumeration
    legs = [as_entry(puzzle, cid) for cid in leader["group"]]
    out = {k: v for k, v in leader.items() if k != "group"}
    solutions = [leg.get("solution") for leg in legs]
    if all(solutions):
        out["solution"] = "".join(solutions)
    sizes = [len(leg.get("solution") or "") or leg["length"] for leg in legs]
    out["length"] = sum(sizes)
    clue = leader["clue"]
    if sum(enumeration.counts(clue.get("enumeration"))) != out["length"]:
        marks = []
        for k, (leg, size) in enumerate(zip(legs, sizes)):
            at = sum(sizes[:k])
            marks += [{**m, "at": at + m["at"]} for m in leg["clue"].get("separators") or () if m["at"] < size]
            if k < len(legs) - 1:
                marks.append({"at": at + size, "mark": ","})
        out["clue"] = {**clue, "separators": marks}
        # each line printed its own count ("(2,5)" and "(5)"): the answer's is all of them; else none speaks for it
        said = [leg["clue"].get("enumeration") for leg in legs]
        if all(said):
            out["clue"]["enumeration"] = ",".join(said)
        else:
            out["clue"].pop("enumeration", None)
    alts = [leg.get("alteration") for leg in legs]
    if any(alts):
        froms = [(alt or {}).get("from") or leg.get("solution") for alt, leg in zip(alts, legs)]
        steps = [(alt or {}).get("steps") or [] for alt in alts]
        if len({tuple(x["op"] for x in one) for one in steps}) == 1:      # every line altered the same way
            merged = [{"op": x["op"], **({"gives": " ".join(one[n]["gives"] for one in steps)} if all("gives" in one[n] for one in steps) else {})}
                      for n, x in enumerate(steps[0])]
        else:
            merged = [{"op": op} for op in dict.fromkeys(x["op"] for one in steps for x in one)]
        out["alteration"] = {"from": " ".join(f for f in froms if f), "steps": merged,
                             **({"builds": "entered"} if all((alt or {}).get("builds") == "entered" for alt in alts) else {})}
    return out


def pointed_lines(puzzle):
    """(links, unclear) for the clue lines that are nothing but a pointer ("See 10"): links {leader line id: group}
    for those that name one line and no other could be meant, unclear [(pointer line id, why)] for the rest not yet
    linked. A line a light answers (line_lights) is that light's business and is left alone."""
    lines, heads, head = off_grid(puzzle), {}, None
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        head = item.get("heading", head)
        heads[f"{k}-{OFF_GRID}"] = head
    placed = {f"{k}-{OFF_GRID}" for k in line_lights(puzzle)} if lines else set()
    done, links, unclear = line_leader_of(puzzle), {}, []
    for cid, item in lines:
        text = item["clue"].get("text")
        if cid in done or item.get("group") or not is_pointer(text, counted=True) or cid in placed:
            continue
        named = _NUMBER.findall(_POINTER_COUNT.sub("", _WRAPPED.sub(r"\1", text.strip(" .…"))))
        way = {m[0].lower() for m in re.findall(r"(?i)(?<![a-z])(across|down|ac|dn|a|d)(?![a-z])", text)}
        found = [(other, x) for other, x in lines if other != cid and named[:1] == _NUMBER.findall(x.get("label") or "")
                 and (not way or (heads[other] or "")[:1].lower() in way)]
        if len(named) != 1:
            why = f"{text!r} names {len(named)} lines"
        elif len(found) != 1:
            why = f"{text!r} names {len(found)} lines labelled {named[0]}"
        else:
            other, lead = found[0]
            if is_pointer(lead["clue"].get("text"), counted=True) or other in placed or other in done:
                why = f"{text!r} names a line that has no clue of its own here"
            elif any(x.get(key) for x in (item, lead) for key in ("answers", "alsoAnswers")):
                why = f"{text!r}: a line with several answers"
            else:
                links.setdefault(other, [other]).append(cid)
                continue
        unclear.append((cid, why))
    return links, unclear


def link_pointed_lines(puzzle):
    """Gives each leader of pointed_lines its `group`, in place; returns [leader ids linked]. A pair either of whose
    lines holds a hint or a withheld note is left: what was written about one line is not about the joined answer."""
    links, _ = pointed_lines(puzzle)
    out = []
    for lead, group in links.items():
        items = [puzzle["offGrid"][int(cid.split("-")[0]) - 1] for cid in group]
        if not any(key in item for item in items for key in HINT_KEYS):
            items[0]["group"] = group
            out.append(lead)
    return out


def shared_answers(puzzle):
    """[(clue id, the answer seen as an entry)] of each clue after the first of a light that holds several clues'
    answers, and of every answer of a clue line that leads to several: the hints a check of the entries alone misses."""
    return [(clue_id(e, k), item_entry(e, k)) for e in puzzle.get("entries") or [] if shares_light(e)
            for k in range(len(further(e)))] + [
        (cid, line_entry(puzzle, cid)) for cid, _ in line_clues(puzzle)
        if puzzle["offGrid"][int(cid.split("-")[0]) - 1].get("alsoAnswers")]


def unclued(puzzle):
    """[(id, light)] for each `unclued` light: light k (1-based) is "<k>-unclued", the name a fill gives its letters by."""
    return [(f"{k}-unclued", light) for k, light in enumerate(puzzle.get("unclued") or [], 1)]


#: A preamble whose clues under two numbers lead to one word each, entered at neither: "At the first of the two numbers a
#: synonym, at the second an antonym, of the word must be entered" (Listener 1583).
_WORD_PAIRS = re.compile(r"\bprefixed\s+by\s+two\s+numbers\b.{0,200}?\bat\s+the\s+first\s+of\s+the\s+two\s+numbers\b"
                         r".{0,80}?\bat\s+the\s+second\b", re.IGNORECASE | re.DOTALL)


def word_pairs(preamble):
    """Whether `preamble` says a clue under two numbers leads to a word that goes in neither light, but one it calls for in
    each. So the clue's count is of no light, and a light may be named by several such clues."""
    return bool(_WORD_PAIRS.search(preamble or ""))


def line_lights(puzzle):
    """{k: [entry]} of a `looseClues` puzzle: the lights that answer clue line k (`offGrid`, from 1), as their
    `clue.lines` say, in entry order, or as the line's own `lights` do, in the order printed, each as the line reads it
    (read_in). A line no light names is not in it."""
    out, named = {}, {k: item for k, item in enumerate(puzzle.get("offGrid") or [], 1) if "lights" in item}
    if named:
        by_id = {entry_id(e): e for e in puzzle["entries"]}
        out = {k: [read_in(item, by_id[lid]) for answer in item["lights"] for lid in answer if lid in by_id]
               for k, item in named.items()}
    for e in puzzle.get("entries") or []:
        for k in (e.get("clue") or {}).get("lines") or []:
            if k not in named:
                out.setdefault(k, []).append(e)
    return out


def joined_lines(puzzle, word_of):
    """The clue lines that each hold a part of one light: a light names two or more lines no other light
    names, and their solutions, joined in `clue.lines` order, are its word (`word_of(entry)`, before any
    alteration). A chain's lines are chain_faults'."""
    items, named, out = puzzle.get("offGrid") or [], line_lights(puzzle), set()
    for e in puzzle.get("entries") or []:
        lines = (e.get("clue") or {}).get("lines") or []
        if "chain" in e or len(lines) < 2 or any(not 1 <= k <= len(items) or len(named[k]) > 1 for k in lines):
            continue
        parts = [items[k - 1].get("solution") for k in lines]
        if all(parts) and "".join(parts) == word_of(e):
            out.update(lines)
    return out


def line_name(puzzle, k):
    """What the paper calls clue line k: its `label`, else its place in the list."""
    item = puzzle["offGrid"][k - 1]
    if item.get("label") or not item.get("after"):
        return item.get("label") or f"line {k}"
    number, way = item["after"].split("-")
    return f"clue under {number} {way.title()}"


#: The `openGrid` ways (tools/open_grid.py, which holds the lines to it) whose clues print something other than their
#: answer's letters: the difference of its two parts, the squares it uses, nothing.
UNCOUNTED = ("split", "points", "sum")


#: The count a line prints is the length of one of its two lights, as entered (Listener 3746).
ACROSS_COUNTED = re.compile(r"\bnumbers in brackets refer to the length of the entry at the across number\b", re.I)


def across_counted(puzzle):
    """Whether the preamble says each loose line's count is of the across light its label numbers, and not of its answers."""
    return bool(puzzle.get("looseClues") and ACROSS_COUNTED.search(puzzle.get("preamble") or ""))


def across_count_faults(puzzle):
    """The lines of an across_counted() page whose printed count is not the length of the across light of their number, which names them."""
    import enumeration
    if not across_counted(puzzle):
        return []
    across = {str(e["number"]): e for e in puzzle["entries"] if e["direction"] == "across"}
    out = []
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        light, clue = across.get(item.get("label")), item["clue"]
        # "(6; one of two words)" says how its answer is broken, and the 6 is the light's all the same.
        counts = enumeration.counts(clue.get("enumeration")) or [int(n) for n in re.findall(r"\((\d+);[^()]*\)$", clue.get("text") or "")]
        if not light or k not in ((light.get("clue") or {}).get("lines") or ()):
            out.append(f"{line_name(puzzle, k)}: its count is of the across light of its number, and no such light names it")
        elif light["length"] != sum(counts) and sum(counts):
            out.append(f"{line_name(puzzle, k)}: it counts {sum(counts)}, and {entry_id(light)} has {light['length']} squares")
    return out


def names_squares(puzzle, said):
    """Whether the `said` after a clue, "20-40", is no count but two of an `aslant` page's printed numbers, which "denote the squares at which
    entries begin and end" (Listener 1222)."""
    if (puzzle.get("openGrid") or True) is True or puzzle["openGrid"].get("way") != "aslant":
        return False
    printed = {name for m in puzzle.get("marked") or [] for name in (m.get("text") or "").split()}
    ends = str(said or "").split("-")
    return len(ends) == 2 and set(ends) <= printed


def off_grid_count(puzzle, cid):
    """The letters the `offGrid` clue `cid` has a count for, 0 for none: the printed count, or the one meant where that is
    not all of what is printed (source_rows.meant_count). A line that says it has several `answers` and prints one count
    is counted once a light where each light that names it is that long ("Each clue is really two clues", Listener 4198),
    or where each answer is the whole clue's (`alsoAnswers`), whose count is then every answer's. The count of a word that
    goes in no light (word_pairs) is none of the line's, and nor is one that the preamble says is of its across light (ACROSS_COUNTED).
    Two answers written on one light with squares in common (`overlap`) have those letters once."""
    import enumeration
    from source_rows import meant_count
    if (puzzle.get("openGrid") or True) is not True and puzzle["openGrid"].get("way") in UNCOUNTED:
        return 0
    if across_counted(puzzle):
        return 0
    k = int(cid.split("-")[0])
    item = puzzle["offGrid"][k - 1]
    if names_squares(puzzle, item["clue"].get("enumeration")):
        return 0
    if "lights" in item and word_pairs(puzzle.get("preamble")):
        return 0
    said = item["clue"].get("enumeration")
    count = sum(enumeration.counts(meant_count(puzzle, cid, said) or said))
    named = line_lights(puzzle).get(k) or []
    if len(named) == 1 and "overlap" in named[0]:
        return count - named[0]["overlap"]
    lights = [e.get("length") for e in named]
    # in a grid of parts a line may leave open how many of its like-numbered lights it clues: those that name it count
    many = item.get("answers") or "numberedParts" in puzzle and len(lights)
    if many and (item.get("alsoAnswers") or lights == [count] * many):
        return count * many
    return count


def as_entry(puzzle, cid):
    """The `offGrid` clue `cid` seen as an entry ({number: k, direction:
    "offgrid", length: its enumeration's}), its clue, solution and annotation
    the item's own objects: what a reader of entries reads to treat it as a clue."""
    k = int(cid.split("-")[0])
    item = puzzle["offGrid"][k - 1]
    # A line altered before entry (`alteration`) is as long as what goes in; its count is of the answer it was made from.
    length = len(item["solution"]) if item.get("alteration") and item.get("solution") else (
        off_grid_count(puzzle, cid) or len(item.get("solution") or ""))
    return {"number": k, "direction": OFF_GRID, "length": length, **item}


#: What an `alone` copy keeps of the puzzle it was cut from: every clue line as an entry, and which line it shows.
SOURCE_LINES, LINE_ID = "_sourceLines", "_lineId"


def source_lines(puzzle):
    """{id: the `offGrid` line seen as an entry} of a puzzle, or of an `alone` copy of it: where a `wordplaySource`
    that names a line, not a light, is looked up."""
    return puzzle.get(SOURCE_LINES) or {cid: as_entry(puzzle, cid) for cid, _ in off_grid(puzzle)}


def alone(puzzle, cid):
    """A copy of puzzle whose one entry is the answer `cid` of line_clues on a
    light of its own (position 0,0 of a grid just its size): what a check
    written for entries reads to check that clue, with no crossings. It holds
    those of the preamble's grants that reach the line, said of any clue: the
    light's id is made up, and no list's or light's name means it there."""
    import preamble_grants    # it imports this module
    e = {**line_entry(puzzle, cid), "direction": "across", "position": {"x": 0, "y": 0}}
    grants = [{k: v for k, v in g.items() if k != "clues"} for g in preamble_grants.of_entry(puzzle, cid)]
    return {**{k: v for k, v in puzzle.items() if k != "offGrid"}, **({"preambleGrants": grants} if "preambleGrants" in puzzle else {}),
            "dimensions": {"cols": max(e["length"], 1), "rows": 1}, "entries": [e],
            SOURCE_LINES: source_lines(puzzle), LINE_ID: cid}


def leaders(entries):
    """{leader id: its first group} for every leader in the puzzle; linked()
    gives a leader's alsoLeads groups too."""
    return {entry_id(e): e["group"] for e in entries if e.get("group")}


def read_in(holder, light):
    """The entry `light` as holder's answer reads it: turned round, its squares with its letters, where `backwards` names it."""
    if entry_id(light) not in (holder.get("backwards") or ()):
        return light
    out = {**light, "cells": [{"x": x, "y": y} for x, y in reversed(cells(light))]}
    if out.get("solution"):
        out["solution"] = out["solution"][::-1]
    if out.get("split"):
        out["split"] = "/".join(reversed(out["split"].split("/")))
    return out


#: The numbers of a linked clue's printed name, each with the mark that says its light is read backwards: "52-13U", "21R-50",
#: "40 and 38U", "10 (R), 12".
_NAMED = re.compile(r"(\d{1,2})(?:\s?([BUR])(?![A-Za-z])|\s?\(([BUR])\))?")
#: Such a name in brackets at the head of the clue's words.
_NAME_AHEAD = re.compile(r"^\(\s*(\d{1,2}(?:\s?[ADBUR](?![A-Za-z])|\s?\([BUR]\))?"
                         r"(?:\s*(?:,|&|and\b|-)\s*\d{1,2}(?:\s?[ADBUR](?![A-Za-z])|\s?\([BUR]\))?)+)\s*\.?\s*\)")


#: The opening of a clue whose answer follows another light's: "(After 40U) Over there ...", "Coming after 62 Dn. they have
#: a row ...". The light's way is said, by a letter set close or a short name; a capital O set for a nought is one.
_FOLLOWS = re.compile(r"\(?(?:(?:[Cc]oming|[Rr]ead) )?[Aa]fter ([1-9][\dO]?)(?:([ADUB])\b| ?(Ac|Dn|[Aa]cross|[Dd]own)\b)\.?\)?")


def follows(text):
    """(light id, its letter or "") of the light the clue `text` opens by saying its answer comes after, or None."""
    m = _FOLLOWS.match(text or "")
    if not m:
        return None
    way = "across" if (m.group(2) or m.group(3)).upper()[0] in "AB" else "down"
    return f"{m.group(1).replace('O', '0')}-{way}", m.group(2) or ""


def marked_in(holder, marks="BUR"):
    """The lights of holder's group that its printed name (its `label`, else a bracket its words open on) marks as read
    backwards with one of `marks`; None where it prints no name that numbers just those lights in their order. A clue of
    two lights that opens on "After 40U" names the first of them so."""
    if (said := follows((holder.get("clue") or {}).get("text"))) and len(holder.get("group") or []) == 2 and holder["group"][0] == said[0]:
        return {said[0]} if said[1] and said[1] in marks else set()
    ahead = _NAME_AHEAD.match((holder.get("clue") or {}).get("text") or "")
    said = [_NAMED.findall(name) for name in (holder.get("label"), ahead and ahead.group(1)) if name]
    group = holder.get("group") or []
    named = next((s for s in said if [int(n) for n, _, _ in s] == [int(i.split("-")[0]) for i in group]), None)
    return None if named is None else {i for i, (_, bare, ringed) in zip(group, named) if (bare or ringed or "-") in marks}


def runs_back(light):
    """Whether the squares of entry `light` are stored from its far end back to its first in reading order."""
    at = [(y, x) for x, y in cells(light)]
    return at[0] > at[-1]


def answer_shares(lights, letters, held):
    """The part of `letters`, the answer of one clue, that each of `lights` (its group's entries, in order)
    takes, or None when it does not fill them: a length that is not theirs together, or a filled light holding
    other letters. A blank light's share is what the answer puts there, so a clue whose lights are only partly
    filled (two answers of its own, its definition mid-clue) is still read whole. `held` reads a solution as
    the letters its cells hold."""
    if len(letters) != sum(x.get("length") or 0 for x in lights):
        return None
    shares, at = [], 0
    for x in lights:
        share, at = letters[at:at + x["length"]], at + x["length"]
        if x.get("solution") and held(x["solution"]) != share:
            return None
        shares.append(share)
    return shares


def self_clued(holder):
    """The lights of holder's group that are answers of their own too
    (`selfClued`): not its continuations."""
    return set(holder.get("selfClued") or ())


def group_of(entries):
    """{light id: the group it is in} for every linked light. A light in more
    than one group maps to the first it leads, else the first leader's in
    entry order. A self-clued light is in no group but its own, and so is one
    that starts linked answers beside a plain clue of its own."""
    out = dict(leaders(entries))
    for lead, h in linked(entries):
        for eid in h["group"]:
            if eid not in self_clued(h) and eid != entry_id(lead):
                out.setdefault(eid, h["group"])
    return out


def holder_of(entries):
    """{continuation id: the holder of its answer}, the first in entry order:
    where its clue, group and annotation live."""
    out = {}
    for lead, h in linked(entries):
        for eid in h["group"]:
            if eid != entry_id(lead) and eid not in self_clued(h):
                out.setdefault(eid, h)
    return out


def leader_of(entries):
    """{continuation id: its leader's id}, first leader in entry order."""
    out = {}
    for lead, h in linked(entries):
        for eid in h["group"]:
            if eid != entry_id(lead) and eid not in self_clued(h):
                out.setdefault(eid, entry_id(lead))
    return out


def spread(entries):
    """Give every light of a group that group, in place: the per-light claims
    the Guardian ships and fetch_puzzle's reconciliation reasons over. Undone
    by collapse() before the puzzle is written. alsoLeads stay where they are;
    one on a light with a plain clue is claimed by none of its lights, as that
    light makes no claim for the rules to set theirs against."""
    claims = group_of([e if e.get("group") else {k: v for k, v in e.items() if k != "alsoLeads"} for e in entries])
    for e in entries:
        if entry_id(e) in claims:
            e["group"] = list(claims[entry_id(e)])
    return entries


def off_start(entries):
    """{leader id: group} for each leader that is not its group's first light
    (it prints the clue on a later light): what collapse() needs told, since
    after spread() the first light carries the same group."""
    return {entry_id(e): list(e["group"]) for e in entries
            if e.get("group") and e["group"][0] != entry_id(e)}


def collapse(entries, kept=None):
    """Drop `group` from every light that does not lead it, in place. A
    group leads from its first light, or from the light `kept` ({leader id:
    group}, off_start() read before spread()) names as its leader."""
    kept = kept or {}
    for e in entries:
        g, eid = e.get("group"), entry_id(e)
        if not g:
            continue
        if g[0] != eid:
            if kept.get(eid) != g:
                del e["group"]
        elif any(k != eid and v == g for k, v in kept.items()):
            del e["group"]
    return entries


#: Where one word of an answer ends and the next begins, as printed. An
#: apostrophe is inside a word (CAT O' NINE TAILS is four words); a comma is a
#: word break in the eras that print RICE,PAPER.
WORD_BREAK = re.compile(r"[ ,\-–—]+")
#: No light in any of these puzzles, blocked or barred, is shorter than this.
#: A "split" that hands a light one or two letters has found a word break that
#: is not a light break — A,TSIXES,AND,SEVENS is one light and four words.
MIN_LIGHT = 3


def answer_words(printed):
    """The words of a printed answer: "YORKSHIRE DALES" -> ["YORKSHIRE", "DALES"]."""
    return [w for w in (re.sub(r"[^A-Z]", "", part)
                        for part in WORD_BREAK.split(printed)) if w]


def splits(group):
    """Every way to share a linked answer's words out among its lights, in
    order and at word breaks: [[(light, letters), ...], ...]. The words are
    the printed answer's, or where the parser kept only its letters, the
    enumeration's counts cut from them. An answer of fewer words than lights
    runs a word on from one light into the next ("18, 23" PUTRID): it is cut
    at every word break and between letters as many times more as it needs,
    no light shorter than MIN_LIGHT. A light whose direction the post
    left unsaid (None), or a continuation the post numbered with no suffix
    and no pointer of its own to place (the Times blog parser's `guessed`), is tried
    both ways."""
    if group.get("answer_printed"):
        words = answer_words(group["answer_printed"])
    else:
        counts = [int(n) for n in re.findall(r"\d+", group.get("enumeration") or "")]
        letters = group.get("answer") or ""
        if sum(counts) != len(letters):
            return []
        words, at = [], 0
        for n in counts:
            words.append(letters[at:at + n])
            at += n
    lights = [tuple(x) for x in group["lights"]]
    whole = "".join(words)
    breaks = list(itertools.accumulate(len(w) for w in words))[:-1]
    if len(words) >= len(lights):
        cuts_of = itertools.combinations(breaks, len(lights) - 1)
    else:
        inside = [i for i in range(1, len(whole)) if i not in breaks]
        cuts_of = (sorted({*breaks, *more}) for more in
                   itertools.combinations(inside, len(lights) - len(words)))
    cuts_of = list(cuts_of)
    loose = set(group.get("guessed") or ())
    ways = [[(n, d)] if d and i not in loose else [(n, "across"), (n, "down")]
            for i, (n, d) in enumerate(lights)]
    out = []
    for named in itertools.product(*ways):
        for cuts in cuts_of:
            bounds = (0, *cuts, len(whole))
            if len(words) < len(lights) and min(
                    b - a for a, b in itertools.pairwise(bounds)) < MIN_LIGHT:
                continue
            out.append([(light, whole[a:b])
                        for light, a, b in zip(named, bounds, bounds[1:])])
    return out
