#!/usr/bin/env python3
"""Turn one OCR'd clue list into the light spec tools/reconstruct_grid.py wants.

This parser is GATED: tests/test_acquire_book.py reproduces the ten-puzzle vol-5 control and
fails if any grid, or any node count, moves. It is that gate, not this
docstring, that makes a change here safe -- the search is deterministic, so a
node count that moves means the spec moved, and a spec that moves has to be
argued for.

tools/reconstruct_grid.py's parse_lights reads a direction's list POSITIONALLY: the
lights must be given in printed (row-major) order, numbers strictly
increasing where known, None in place where the OCR lost one. A linked field ("15,10") is not two
lights side by side in the direction the field was printed under: the second
light is printed at its own slot, which may be in the OTHER direction.

The rules, generic rather than per book:

1. LINKED FIELD. Only the first number is printed here; it keeps this slot.
   Each further number is placed at ITS own slot, found in this order:
     a. the "See N" redirect placeholder that carries that number, in
        whichever direction it was printed (this is what makes a
        cross-direction link -- a down clue "15,10" whose 10 is an across
        light -- come out right);
     b. failing that, by sorted insertion into the field's own direction.
        A slot reached this way has no printed entry of its own in what the
        OCR recovered, so its clue text is set to "See <leader>". That is
        not a guess at what the book said: it is the fixed convention every
        one of these books prints over a continuation, it is the exact text
        tools/normalise_linked_enumerations.py parses to tie the group back
        together, and it is what the corpus already stores (book-3003's
        17-down). The light carries synthesised=True so a caller can report
        which entries were written from convention rather than read.
   The enumeration's tokens are dealt out in the field's number order, the
   last number taking the sum of whatever tokens are left over; too few
   tokens means every light in the link gets an unknown length.

2. SWALLOWED CLUE. OCR that ran two clues together leaves the first clue's
   own enumeration embedded in the text, followed by the next clue's number
   and text ("...sniffer (8) _ 19 Northern seat"). Split there: the embedded
   enumeration is the first clue's length, and the leftover tokens of the
   entry's enumeration field -- those the embedded one does not account for
   -- are the swallowed clue's. No leftovers means its length is unknown.
   This recovers a light that would otherwise be missing entirely. A single
   split is a repair; an entry needing two or more is a smear, and the
   puzzle is excluded rather than guessed at.

4. WHAT THE BOOK PRINTED AT THIS SLOT rides along as a fourth element,
   {"clue": ..., "enumeration": ...}, so the caller can file the clue list
   without re-deriving which printed entry ended up at which slot -- the one
   thing rules 1 and 2 make impossible to work out from the outside, since
   they move entries between directions and split one entry into two. A slot
   with no printed clue of its own (rule 1b, a linked light whose partner
   printed no "See" placeholder) carries the "See <leader>" written from
   convention, marked synthesised=True. Its words are finished last, once
   rules 1 and 2 have cut and moved them, as every OCR reader's clue is
   (ocr_clues.alone): the book's text layer is the one reading of them.

3. IMPOSSIBLE NUMBER. A number that is 0, above MAX_LIGHT_NUMBER, or that
   does not strictly increase on the previous one in its direction, is OCR
   dropping a digit. It becomes
   None -- an unknown number in a known slot, which the solver constrains
   structurally -- rather than a hand-guessed value.
"""
import re

import clue_text
import ocr_clues

# "See 15", "See 1 down": a redirect, naming its light's direction or not.
SEE_RE = re.compile(
    rf"^{clue_text.SEE_WORD}\s+({clue_text.SEE_NUMBER})(?:\s*(?:across|down|ac|dn)\b)?(?:,\s*also\s+\d{{1,2}})?\s*\.?$",
    re.IGNORECASE)
LEADING_NUM_RE = re.compile(r"^(\d{1,2})\b")
# THE PRINTED CLUE NUMBER IS NOT PART OF THE CLUE. The book prints "23" and
# then the clue; the scan sometimes puts a rule fragment, a leader dot or a
# stray dash between the two ("23 = The little devil...", "11 —Runcinate...",
# "| Took advantage..."), and the number then fails whatever pattern the
# segmenter strips a clean "23 " with, so it rides into the clue text and out
# the far end onto the page a solver reads. Measured on The Herald Crossword
# Book 2, where the numbers survived the scan: 125 of 1,276 clues, 9.8%.
#
# Two things keep this from eating a clue that really does start with a digit.
# The number must be followed by whitespace or by one of those separator
# glyphs, so "20th century" is untouched; and the digits must be the number
# this slot already has, so a number that is part of the clue has nothing to
# match. A bare glyph with no digits is stripped on its own — no clue starts
# with a pipe, and a pipe is what this scan makes of a 1.
GLYPHS = r"|!\[\]l—–‐~=_.,:;«»*•·+<>/\\-"
LEADING_LABEL_RE = re.compile(
    rf"^[\s{GLYPHS}]*"
    rf"(?:(?P<num>\d{{1,2}})(?=[\s{GLYPHS}])|(?P<pipe>[|!\[\]]))?"
    # An "l" run on into small letters is the clue's own first word ("little").
    # Two figures in a row are the clue's number and the other clue its words open on ("23 29 from vales").
    rf"[\s{GLYPHS}]*(?:(?<!l)|(?![a-z]))(?=[A-Za-z(“‘\"']|(?<=\d )\d{{1,2}} +[a-z])")


def _strip_label(clue, number):
    """The clue as the book set it, with the printed number and the scan's
    leftovers in front of it taken off. Returns the clue unchanged unless the
    leading digits ARE this light's number."""
    m = LEADING_LABEL_RE.match(clue)
    if not m or not m.end():
        return clue
    if m.group("num") is not None and (number is None or int(m.group("num")) != number):
        return clue
    end = m.end()
    # An ellipsis in front of a clue is the book's own punctuation — it is how
    # the second half of a clue split over two lights is printed ("...he was
    # officially secretary to Mary") — so the separator run stops before one
    # rather than swallowing it.
    dots = re.search(r"\.{2,}\s*$", clue[:end])
    if dots:
        end = dots.start()
    return clue[end:]
NUM_RE = re.compile(r"\d+")
# "<clue text> (8) <junk> 19 <next clue text>"
SWALLOW_RE = re.compile(
    r"^(?P<head>.{8,}?)\s*\(\s*(?P<enum>\d{1,2}(?:\s*[,\-–]\s*\d{1,2})*)\s*\)"
    r"\s*(?:\S{1,2}\s+)?(?P<num>\d{1,2})\s+(?P<tail>[^\s].{6,})$", re.S)
MAX_LIGHT_NUMBER = 60


def _tokens(enum):
    return [int(t) for t in NUM_RE.findall(enum)] if enum else []


def _num_of(field):
    if isinstance(field, int):
        return field
    if isinstance(field, str) and field.strip().isdigit():
        return int(field.strip())
    return None


def _split_swallowed(entries, notes, direction, damage):
    """Rule 2. Returns a new entry list with run-together clues separated."""
    out = []
    for e in entries:
        clue = (e.get("clue") or "").strip()
        m = SWALLOW_RE.match(clue)
        if not m:
            out.append(e)
            continue
        if SWALLOW_RE.match(m.group("tail").strip()):
            damage.append(f"{direction} entry '{clue[:50]}...' has three or "
                          f"more clues smeared into one; not repairable")
            out.append(e)
            continue
        embedded = _tokens(m.group("enum"))
        field = _tokens(e.get("enumeration"))
        leftover = list(field)
        for t in embedded:          # remove the embedded tokens once each
            if t in leftover:
                leftover.remove(t)
        first_num = _num_of(e.get("number"))
        second_num = int(m.group("num"))
        out.append({"number": e.get("number"),
                    "clue": m.group("head").strip(),
                    "enumeration": ",".join(str(t) for t in embedded)})
        out.append({"number": str(second_num),
                    "clue": m.group("tail").strip(),
                    "enumeration": ",".join(str(t) for t in leftover) or None})
        notes.append(
            f"{direction} {first_num}/{second_num}: OCR ran two clues into one "
            f"entry; split at the embedded enumeration "
            f"({m.group('enum')} -> {first_num}, leftover "
            f"{leftover or 'none, length unknown'} -> {second_num})")
    return out


def _points_to(light):
    """The number a light's own printed "See 4", "see 4dn" or "see I3ac" names; None for any other clue."""
    m = re.match(rf"\s*{clue_text.SEE_DIRECTED}", clue_text.see_one((light[3] or {}).get("clue") or ""), re.IGNORECASE)
    return m and clue_text.see_number(m.group(1))


def _redirect_slots(parsed):
    """{number: (direction, index)} for every unfilled 'See N' placeholder."""
    slots = {}
    for direction, lights in parsed.items():
        for i, lg in enumerate(lights):
            if lg[2] == "redirect" and lg[0] is not None:
                slots[lg[0]] = (direction, i)
    return slots


def _insert_sorted(lights, number, length, source, notes, direction, printed=None):
    lo, hi = 0, len(lights)
    for i, lg in enumerate(lights):
        if lg[0] is not None and lg[0] < number:
            lo = i + 1
        if lg[0] is not None and lg[0] > number:
            hi = i
            break
    at = max(lo, hi) if hi >= lo else lo
    if any(lights[i][0] is None for i in range(lo, at)):
        notes.append(f"{direction} {number}: linked light placed after the "
                     f"unnumbered light(s) it prints near; its exact slot "
                     f"among them is not recoverable from the OCR")
    lights.insert(at, [number, length, source, printed])


def _parse_direction(entries, notes, direction, damage):
    """First pass: one slot per printed entry, linked extras held back."""
    entries = _split_swallowed(entries, notes, direction, damage)
    lights = []
    pending = []          # (number, length) printed at some other slot
    last = None
    for e in entries:
        clue = (e.get("clue") or "").strip()
        field = e.get("number")
        enum = e.get("enumeration")

        # A linked field printing the group's enumeration is its leader even
        # when its clue is a cross-reference: 3466's "8, 14A and 26 See 12
        # (2,8,2,8,...)" puts the wordplay at 12, the answer here.
        m = SEE_RE.match(clue_text.see_one(clue))
        if m and not (isinstance(field, str) and "," in field and enum):
            own = _num_of(field)
            lights.append([own, None, "redirect", {"clue": clue, "enumeration": enum}])
            if own is not None:
                last = own if last is None else max(last, own)
            continue

        if isinstance(field, str) and "," in field:
            nums = [int(x) for x in field.split(",") if x.strip().isdigit()]
            tok = _tokens(enum)
            if len(tok) >= len(nums) and nums:
                lengths = tok[:len(nums) - 1] + [sum(tok[len(nums) - 1:])]
            else:
                lengths = [None] * len(nums)
                notes.append(f"{direction} {nums}: linked field '{field}' "
                             f"enumeration '{enum}' has too few tokens to "
                             f"split; all lengths left unknown")
            if not nums:
                continue
            lights.append([nums[0], lengths[0], "linked",
                           {"clue": clue, "enumeration": enum}])
            last = nums[0] if last is None else max(last, nums[0])
            # The leader rides along so a slot filled by rule 1b can be
            # given the continuation text that points back at it.
            pending.extend((n, l, nums[0]) for n, l in zip(nums[1:], lengths[1:]))
            continue

        number = _num_of(field)
        if number is None and field is not None:
            notes.append(f"{direction}: number field {field!r} is not a "
                         f"number (OCR); slot kept, number unknown")
        if number is None:
            mm = LEADING_NUM_RE.match(clue)
            if mm and (last is None or int(mm.group(1)) > last):
                number = int(mm.group(1))
                notes.append(f"{direction} {number}: number recovered from a "
                             f"digit embedded in the OCR'd clue text")
        if number is not None and (number == 0 or number > MAX_LIGHT_NUMBER
                                   or (last is not None and number <= last)):
            notes.append(f"{direction}: number '{number}' cannot follow "
                         f"'{last}' in printed order (OCR dropped a digit); "
                         f"slot kept, number unknown")
            number = None
        tok = _tokens(enum)
        length = sum(tok) or None
        lights.append([number, length, "plain",
                       {"clue": _strip_label(clue, number), "enumeration": enum}])
        if number is not None:
            last = number
    return lights, pending


def _shared_tail(parsed, pending, direction, number, leader, sides):
    """Whether the tail `number` of `leader`'s answer is a light with a clue and count of its own, and if so cut the
    leader's length to what is left: "2,31 (3,2,4)" beside "31 ... (4)" is OUT OF and TRUE, one 31, not a second.

    The tail has no "See" entry. Its own count must be the last words of the leader's, and the other list must not
    hold the number. A tail no list places (`sides`) needs a count of three words or more: of two, the own clue's
    count matches by chance, and the lost "See" of the other direction is as likely."""
    side = sides.get(number, direction)
    other = "down" if side == "across" else "across"
    own = [lg for lg in parsed[side] if lg[0] == number and lg[2] == "plain"]
    lead = [lg for lg in parsed[direction] if lg[0] == leader and lg[2] == "linked"]
    if (len(own) != 1 or len(lead) != 1 or not own[0][1] or any(lg[0] == number for lg in parsed[other])
            or sum(to == leader for _, _, to in pending[direction]) != 1):
        return False
    tok = _tokens((lead[0][3] or {}).get("enumeration"))
    if len(tok) < (2 if number in sides else 3):
        return False
    cut = [k for k in range(1, len(tok)) if sum(tok[k:]) == own[0][1]]
    if not cut:
        return False
    lead[0][1] = sum(tok[:cut[0]])
    return True


def build_spec(puzzle):
    """-> (across, down, notes, damage).

    Lights are [number|None, length|None, source, printed|None], where
    `printed` is {"clue", "enumeration"} exactly as the book set it at that
    slot -- see rule 4.
    """
    notes, damage = [], []
    parsed, pending = {}, {}
    for d in ("across", "down"):
        parsed[d], pending[d] = _parse_direction(puzzle.get(d, []), notes, d, damage)

    _garbled_redirects(parsed, pending, notes)

    # Rule 1b/1a: place each linked extra at its own printed slot.
    slots = _redirect_slots(parsed)
    # A label naming no direction ("6, 25, 26 and 27") whose extras the other
    # list prints itself, linked back to this leader (Nation 1614's down list:
    # "26 and 27 See 6 across"), means those extras are the other
    # direction's: synthesising 26- and 27-across too invents two lights.
    elsewhere = {}
    for d in ("across", "down"):
        od = "down" if d == "across" else "across"
        own = {}
        for lg in parsed[od]:
            if lg[0] is not None and lg[2] != "plain" and (to := _points_to(lg)):
                own[lg[0]] = to
        for number, _, leader in pending[od]:
            own.setdefault(number, ("via", leader))
        elsewhere[d] = own
    def printed_elsewhere(d, number, leader):
        seen, n = set(), number
        while n in elsewhere[d] and n not in seen:
            seen.add(n)
            to = elsewhere[d][n]
            n = to[1] if isinstance(to, tuple) else to
            if n == leader:
                return True
        return False
    placed, settled, heading = {}, set(), {}   # heading: {(list, leader): [(number, list) of each tail that heads an answer itself]}
    # A tail's direction where the clue list says it (a head's `linkSides`: "23/4dn", or the
    # caller's grid), for one with no "See" entry of its own.
    sides = {int(n): side for d in ("across", "down") for row in puzzle.get(d, [])
             for n, side in (row.get("linkSides") or {}).items()}
    heads = {d: {leader for _, _, leader in pending[d]} for d in ("across", "down")}
    for d in ("across", "down"):
        od = "down" if d == "across" else "across"
        for number, length, leader in pending[d]:
            # A light two linked groups share (Cyclops 147's 52 down, "15/52dn"
            # across and "45/52" down): the first group placed it, the second
            # names the same light, not a second one.
            # Unless each group has one of its own: "19 & 21" heads across, "11 & 21" down, and down's 21 says
            # "See 11" (a Telegraph Toughie): the across answer ends in an unprinted 21 across.
            if number in slots and number not in sides and not any(lg[0] == number for lg in parsed[d]) \
                    and any(lg[0] == number and lg[2] == "redirect" and (to := _points_to(lg)) != leader
                            and (number, to) in {(n, h) for n, _, h in pending[od]} for lg in parsed[od]):
                _insert_sorted(parsed[d], number, length, "linked", notes, d,
                               {"clue": f"See {leader}", "enumeration": None, "synthesised": True})
                notes.append(f"{d} {number}: ends {leader}'s answer; {od} {number} is another answer's, by its own 'See'")
                continue
            if number in placed:
                notes.append(f"{d} {number}: shared by the linked groups of {placed[number]} "
                             f"and {leader}; one light")
                continue
            placed[number] = leader
            if number not in slots and _shared_tail(parsed, pending, d, number, leader, sides):
                settled.add((d, leader))
                notes.append(f"{sides.get(number, d)} {number}: has its own clue and ends {leader}'s answer; one light")
                continue
            if number not in slots and printed_elsewhere(d, number, leader):
                notes.append(f"{d} {number}: linked to {leader} but printed under the "
                             f"other direction's list; not synthesised as {d}")
                continue
            hit = slots.pop(number, None)
            # A tail that heads a linked answer of its own is that light (Cyclops 18's 21 down in
            # "10/21" and "21/12", 250's 17 across in "12/17/21" and "17/14"), not a second one.
            headed = [x for x, y in ((d, od), (od, d))
                      if number in heads[x] and not any(lg[0] == number for lg in parsed[y])]
            # Two heads naming each other ("18, 1 dn" across, "1,18" down) are two lights, each printed at its head.
            headed = headed or [x for x in (d, od) if (leader, number) in {(n, h) for n, _, h in pending[x]}]
            # "24, 24dn": the tail bears its own head's number, in the other list.
            headed = [] if number == leader else headed
            if hit is None and headed:
                notes.append(f"{headed[0]} {number}: heads its own linked answer and is in {leader}'s; one light")
                heading.setdefault((d, leader), []).append((number, headed[0]))
                continue
            if hit is not None:
                # Found by number now: an insertion since _redirect_slots
                # ran may have moved it.
                hd = hit[0]
                i = next(k for k, lg in enumerate(parsed[hd])
                         if lg[0] == number and lg[2] == "redirect")
                # The redirect's OWN printed text ("See 15") stays on this
                # slot: it is what the book prints here, and the leader keeps
                # the full clue at its own slot.
                parsed[hd][i] = [number, length, "linked"
                                 + ("" if hd == d else f" (cross-direction, printed under {d})"),
                                 parsed[hd][i][3]]
                if hd != d:
                    notes.append(f"{hd} {number}: light printed under {d} as "
                                 f"part of a linked clue but redirected from "
                                 f"{hd}'s own 'See' entry; filed as {hd}")
            else:
                # The group's label names no direction ("1, 13") and this
                # direction already prints its own plain 13 while the other
                # prints none: the extra is the other direction's, whose
                # "See" entry the OCR lost (Cyclops 123, 287).
                od = "down" if d == "across" else "across"
                own = any(lg[0] == number for lg in parsed[d])
                if number in sides:
                    ins = sides[number]
                elif own and not any(lg[0] == number for lg in parsed[od]):
                    ins = od
                    notes.append(f"{od} {number}: linked to {leader} but {d} prints its own "
                                 f"{number} and {od} none; filed as {od}")
                else:
                    ins = d
                # A printed "See <leader>" whose own number the OCR lost is
                # this light's slot: filling it keeps the list at the count
                # the print has, where a second "See" light repeats one.
                bare = next((lg for lg in parsed[ins] if lg[0] is None and lg[2] == "redirect"
                             and _points_to(lg) == leader), None)
                if bare is not None:
                    bare[0], bare[1], bare[2] = number, length, "linked"
                    notes.append(f"{ins} {number}: its printed 'See {leader}' lost its number; "
                                 f"the slot is this light's")
                    continue
                _insert_sorted(parsed[ins], number, length, "linked", notes, ins,
                               {"clue": f"See {leader}", "enumeration": None,
                                "synthesised": True})
                notes.append(f"{d} {number}: no 'See {leader}' entry survived the "
                             f"OCR for this linked light, so its clue is written "
                             f"from the convention every continuation is printed "
                             f"under rather than read off the page")

    # Where no tail of an answer prints "See N", each having a clue and answer of its own ("1,18" JACKBOOT and "18, 1 dn"
    # BOOTJACK in one pair of lights, book-2055), the leader's row says which lights are its answer's.
    for (d, leader), tails in heading.items():
        lead = [lg for lg in parsed[d] if lg[0] == leader and lg[2] == "linked"]
        if len(lead) == 1 and len(tails) == sum(h == leader for _, _, h in pending[d]):
            lead[0][3]["group"] = [f"{leader}-{d}", *(f"{n}-{side}" for n, side in tails)]

    # An unfilled redirect is a real light whose clue is glued onto its
    # partner's plain entry: neither length can be trusted.
    for number, (hd, i) in slots.items():
        notes.append(f"{hd} {number}: 'See' redirect with no linked field to "
                     f"pair with; kept as a light of unknown length")
        for d in ("across", "down"):
            for lg in parsed[d]:
                if lg[0] == number and lg[2] != "redirect" and lg[1] is not None:
                    lg[1] = None
                    notes.append(f"{d} {number}: enumeration shared with that "
                                 f"redirect; length forced to unknown")

    for d in ("across", "down"):
        last = None
        for lg in parsed[d]:
            if lg[0] is None:
                continue
            if last is not None and lg[0] <= last:
                damage.append(f"{d} numbers print out of order ({lg[0]} after "
                              f"{last}) even after repair")
            last = lg[0]
        for lg in parsed[d]:
            printed = lg[3] if len(lg) > 3 else None
            if printed and printed.get("clue") and not printed.get("synthesised"):
                printed["clue"] = ocr_clues.alone(printed["clue"], f"{lg[0] or ''}-{d}",
                                                  printed.get("enumeration"))
    _split_linked_counts(puzzle, parsed, notes)
    _unplaced_breaks(puzzle, parsed, notes, damage, settled)
    return parsed["across"], parsed["down"], notes, damage


#: A cross-reference whose number the OCR misread ("see Yac", "see 2Idn").
GARBLED_SEE_RE = re.compile(r"\W*see\s+\w{1,5}\.?$", re.IGNORECASE)


def _garbled_redirects(parsed, pending, notes):
    """Read a linked light's own "See N" whose N the OCR lost off the label that names it: 24's "see Yac", where
    "9,24ac" heads the clue, is "See 9". Only where one light holds that number and one head names it."""
    heads = {}
    for d in pending:
        for number, _, leader in pending[d]:
            heads.setdefault(number, set()).add(leader)
    for number, leaders in heads.items():
        held = [(d, lg) for d in parsed for lg in parsed[d] if lg[0] == number]
        if len(held) != 1 or len(leaders) != 1:
            continue
        d, lg = held[0]
        text = (lg[3] or {}).get("clue") or ""
        if lg[2] == "plain" and lg[1] is None and GARBLED_SEE_RE.match(text):
            leader = next(iter(leaders))
            lg[2], lg[3] = "redirect", {"clue": f"See {leader}", "enumeration": None}
            notes.append(f"{d} {number}: {text!r} is the 'See {leader}' of the clue that names it")


#: The longest light a book's grid has room for.
LONGEST_LIGHT = 15


def _unplaced_breaks(puzzle, parsed, notes, damage, settled=()):
    """Leave unknown the lengths of a linked group whose one count was broken where no light can be.

    "9,24ac Ice with orange, OK? (5,3,3,3,6,8)" prints 28 cells for two lights and not which are whose. Broken
    after the first figure it makes a light of 23: the break is this reader's, not the print's, so it is taken
    back, and the count stays the clue's. A count its lights could not hold however broken ("(1)", or 40 cells
    for two), or whose own marks were put back (`countMended`), is misread: it is reported, or its impossible
    length is left for the screen to refuse. The first figure is only the usual break, so a list no grid can hold
    takes back every break its count leaves in doubt. `settled`: the (direction, head) whose break the tail's own
    printed count places (_shared_tail): not in doubt, whatever else the list lacks."""
    import clues_only
    no_grid = clues_only.implausible_lengths([lg[1] for lg in parsed["across"]], [lg[1] for lg in parsed["down"]])
    linked = {d: [e for e in puzzle.get(d, []) if isinstance(e.get("number"), str) and "," in e["number"]]
              for d in ("across", "down")}
    heads = {int(n) for d in linked for e in linked[d] if (n := e["number"].split(",")[0].strip()).isdigit()}
    for d in linked:
        for e in linked[d]:
            nums = [int(x) for x in e["number"].split(",") if x.strip().isdigit()]
            tok = _tokens(e.get("enumeration"))
            if len(nums) < 2 or not tok or (d, nums[0]) in settled:
                continue
            if sum(tok) < 2 * len(nums):
                damage.append(f"{d} {nums}: the count '{e.get('enumeration')}' is too short for {len(nums)} lights")
                continue
            group = [lg for od in ("across", "down") for lg in parsed[od] if lg[2].startswith("linked")
                     and ((lg[0] == nums[0] and od == d) or (lg[0] in nums[1:] and lg[0] not in heads))]
            if (not e.get("countMended") and sum(tok) <= LONGEST_LIGHT * len(nums)
                    and (no_grid and len(tok) > len(nums)
                         or any(lg[1] is not None and not 2 <= lg[1] <= LONGEST_LIGHT for lg in group))):
                for lg in group:
                    lg[1] = None
                notes.append(f"{d} {nums}: no grid has the lights the count's first break makes; "
                             f"which figures are whose is left unknown")


def _split_linked_counts(puzzle, parsed, notes):
    """Place the break of a linked pair's one count where the grid says.

    "18, 23 What prizewinners must do (4-2,3,3,5)" prints one count for two
    lights, its figures the words of both answers: _parse_direction gives the
    leader the first figure and the partner the rest, which is right only when
    the leader's answer is one word. When that leaves the lists no grid can
    hold (clues_only.implausible_lengths) and exactly one break between the
    figures leaves them one, that break is the pair's. Any doubt (a list that
    holds already, none or several breaks) leaves the first reading."""
    import clues_only
    import itertools
    groups = []
    for d in ("across", "down"):
        for e in puzzle.get(d, []):
            field = e.get("number")
            if not (isinstance(field, str) and "," in field):
                continue
            nums = [int(x) for x in field.split(",") if x.strip().isdigit()]
            tok = _tokens(e.get("enumeration"))
            if len(nums) != 2 or len(tok) < 3:
                continue
            lead = next((lg for lg in parsed[d] if lg[0] == nums[0] and lg[2] == "linked"), None)
            mate = next((lg for od in (d, "down" if d == "across" else "across") for lg in parsed[od]
                         if lg[0] == nums[1] and lg[2].startswith("linked")), None)
            if lead is not None and mate is not None:
                groups.append((d, nums, tok, lead, mate))
    if not groups or len(groups) > 3:
        return

    def holds():
        return clues_only.implausible_lengths([lg[1] for lg in parsed["across"]],
                                              [lg[1] for lg in parsed["down"]]) is None
    if holds():
        return
    fits = []
    for ks in itertools.product(*(range(1, len(g[2])) for g in groups)):
        for (d, nums, tok, lead, mate), k in zip(groups, ks):
            lead[1], mate[1] = sum(tok[:k]), sum(tok[k:])
        if holds():
            fits.append(ks)
    ks = fits[0] if len(fits) == 1 else (1,) * len(groups)
    for (d, nums, tok, lead, mate), k in zip(groups, ks):
        lead[1], mate[1] = sum(tok[:k]), sum(tok[k:])
        if len(fits) == 1 and k != 1:
            notes.append(f"{d} {nums}: the count's break after figure {k} is the one that makes a grid")


def coverage(a, d):
    lights = a + d
    if not lights:
        return 0.0
    return sum(1 for lg in lights if lg[0] is not None) / len(lights)
