#!/usr/bin/env python3
"""Rebuild linked groups: which lights one answer runs over, and in what order, from what the source printed.

Model layer: nothing here writes."""

import functools
import itertools
import re
import sys
from collections import Counter
from pathlib import Path

import enumeration  # a clue's printed letter counts; see tools/enumeration.py
import groups  # linked answers; see tools/groups.py
import lean_tables  # tables held without building the whole thing
import series as series_meta  # what each series IS; see tools/series.py
from groups import entry_id
from puzzle_io import CLUE_ENUMERATION, CLUE_KEYS, is_continuation, leaders_named, separators

ROOT = Path(__file__).resolve().parent.parent

# Series whose LINKED clues are enumerated one light at a time, so a leg's count
# is its own and not the answer's — `perLightEnumeration` in tools/series.py.
# Private Eye does this: Cyclops 401's 2-down reads "(& 22dn.) … (4-6)" for its
# own ten cells while 22-down reads "see 2dn. (6)" for its six. The Guardian and
# the Independent do the opposite — the whole count on the leading clue,
# nothing at all on the continuations ("See 3"). dissolve_false_groups() reads a
# group's counts as evidence and tools/puzzle_integrity.py weighs the same
# counts in check_length, and both read this set.
PER_LIGHT_ENUMERATION = {s for s, m in series_meta.SERIES.items()
                         if m.get("perLightEnumeration")}


LEXICON = ROOT / "tools" / "data" / "lexicon.tsv"

# Past this many lights a linked answer's orders are not tried: 7! tails.
ORDER_LIMIT = 8

# Linked answers the lexicon cannot put in order, because more than one
# arrangement of the lights spells words and only the phrase says which:
# (puzzle id, leader) -> the answer's lights in order. Read by group_orders.
# A leader that prints its clue on a later light of its answer is pinned here
# too (tools/groups.py): the paper's data lists the clue's light first, and a
# re-fetch would put it back.
GROUP_ORDER = {
    ("cryptic-21673", "26-across"): ["25-across", "26-across"],
    ("cryptic-21684", "25-across"): ["24-across", "25-across"],
    ("cryptic-22037", "21-across"): ["21-across", "9-across", "23-down", "11-across"],
    ("cryptic-22069", "16-across"): ["16-across", "19-across", "22-across", "23-across"],
    ("cryptic-22333", "3-down"): ["3-down", "24-across", "16-across", "22-across",
                                  "10-across", "23-across"],
    ("cryptic-22779", "4-down"): ["4-down", "21-across", "8-down", "22-down", "25-across",
                                  "17-down"],
    ("cryptic-22847", "11-across"): ["11-across", "20-across", "1-across", "26-across",
                                     "13-across", "27-across"],
    ("cryptic-22983", "9-across"): ["9-across", "20-across", "25-across", "6-down",
                                    "17-across", "19-across", "22-across", "5-down"],
    ("cryptic-23104", "5-down"): ["5-down", "1-down", "21-across", "23-down", "6-down"],
    ("cryptic-23332", "13-across"): ["13-across", "14-across", "16-down", "19-across",
                                     "24-across", "27-down", "20-across", "11-across"],
    ("cryptic-23610", "18-down"): ["18-down", "9-across", "10-across", "22-down", "12-across"],
    ("cryptic-24261", "24-across"): ["24-across", "19-down", "23-down", "10-across", "1-down"],
    # printed (5,3,5) for RUGBY WORLD CUP: RUGBY CUP WORLD cuts it as well
    ("independent-6540", "13-across"): ["13-across", "15-across", "18-across"],
}


class LexiconWords:
    """The words of lexicon_words(), a set to every caller: `in`, len(), iteration. Its ~190k words
    cost ~22 MB as a set of strings, and most processes ask a handful (a write checks one light
    group; a ligature check one clue), so they are kept as the file's own first column, one text,
    searched per question (~0.1 ms), until a process asks LOOKUPS_BEFORE_SET of them: that one
    builds the set, as it always was."""
    LOOKUPS_BEFORE_SET = 300

    def __init__(self, path, extra=("A", "I", "O")):
        def first_column():
            """A header line goes; every other line keeps its first column (what split("\\t", 1)[0] gives)."""
            text = bytearray()
            with open(path, "rb") as f:
                for line in f:
                    if not line.startswith(b"#"):
                        text += line.partition(b"\t")[0].rstrip(b"\n") + b"\n"
            return bytes(text)
        # Every write of a puzzle asks this, and the loop over 190,000 lines is ~0.15 CPU s: kept between processes.
        words = lean_tables.cached("lexicon_column", (path, __file__), first_column)
        self._text = b"\n" + "\n".join(extra).encode("utf-8") + b"\n" + words
        self._set = None
        self._asked = 0

    def _words(self):
        if self._set is None:
            self._set = frozenset(self._text.decode("utf-8").split("\n")[1:-1])
            self._text = None
        return self._set

    def __contains__(self, word):
        if isinstance(word, str) and "\n" in word:
            return False    # the words are lines: none holds a newline, so the set holds none either
        if self._set is None:
            self._asked += 1
            try:
                if (self._asked <= self.LOOKUPS_BEFORE_SET and isinstance(word, str)
                        and self._text is not None):
                    return b"\n" + word.encode("utf-8") + b"\n" in self._text
            except UnicodeEncodeError:
                pass
        return word in self._words()

    def __iter__(self):
        return iter(self._words())

    def __len__(self):
        return len(self._words())


@functools.lru_cache(maxsize=None)
def lexicon_words():
    """Every word in tools/data/lexicon.tsv, and the one-letter words it
    leaves out (a grid filler's list has no use for them; a phrase does)."""
    return LexiconWords(LEXICON)


def spells_words(counts, letters):
    """Does `letters`, cut by an enumeration's `counts`, read as lexicon words?"""
    words, i = lexicon_words(), 0
    for n in counts:
        if letters[i:i + n] not in words:
            return False
        i += n
    return i == len(letters)


def group_orders(puzzle):
    """{leader id: the order its lights belong in} for each linked answer whose
    group lists them in another.

    A group's order is the answer's word order, and the paper's data does not
    always say it: the Guardian's pre-2015 markup gives each continuation a
    pair naming the leader and itself, so reconcile_groups has only a guess
    for the rest, and a blog-reconstructed grid knows the lights but not their
    sequence. The enumeration cannot settle it when it cuts every arrangement:
    cryptic-24447's ALL, AND, SUN, DRY under "(3,3,6)" cut as ALL SUN ANDDRY
    as readily as ALL AND SUNDRY. The words can: the leader's enumeration cut
    over the joined letters must read as lexicon words, and a stored order that
    does not, against exactly one other order that does, is the wrong order.
    GROUP_ORDER pins the answers where several orders read as words."""
    by_id = {entry_id(e): e for e in puzzle.get("entries") or []}
    out = {}
    for lead, g in groups.leaders(puzzle.get("entries") or []).items():
        pinned = GROUP_ORDER.get((puzzle.get("id"), lead))
        if pinned:
            if pinned != g and sorted(pinned) == sorted(g):
                out[lead] = list(pinned)
            continue
        if g[0] != lead or len(g) < 3 or len(set(g)) != len(g) or not set(g) <= set(by_id):
            continue
        if len(g) > ORDER_LIMIT or not all(by_id[m].get("solution") for m in g):
            continue
        counts = enumeration.counts((by_id[lead].get("clue") or {}).get("enumeration"))
        if sum(counts) != sum(len(by_id[m]["solution"]) for m in g):
            continue
        if spells_words(counts, "".join(by_id[m]["solution"] for m in g)):
            continue
        fits = [tail for tail in itertools.permutations(g[1:]) if list(tail) != g[1:]
                and spells_words(counts, "".join(by_id[m]["solution"] for m in (lead, *tail)))]
        if len(fits) == 1:
            out[lead] = [lead, *fits[0]]
    return out


def order_groups(puzzle, orders=None):
    """`puzzle` with every group in `orders` ({leader id: lights}, by default
    group_orders') and its word breaks split across the lights again in that
    order. Run on every write."""
    orders = group_orders(puzzle) if orders is None else orders
    if not orders:
        return puzzle
    puzzle = {**puzzle, "entries": [dict(e) for e in puzzle["entries"]]}
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    for lead, order in orders.items():
        print(f"WARNING: {puzzle.get('id')} {lead}: group "
              f"{' + '.join(by_id[lead]['group'])} reordered to "
              f"{' + '.join(order)}", file=sys.stderr)
        by_id[lead]["group"] = order
        fmt = by_id[lead]["clue"].get("enumeration", "")
        if not CLUE_ENUMERATION.fullmatch(fmt):
            continue
        members = [by_id[m] for m in order]
        for m, seps in zip(members, separators(fmt, [m["length"] for m in members])):
            clue = {k: v for k, v in m["clue"].items() if k != "separators"}
            if seps:
                clue["separators"] = seps
            m["clue"] = {k: clue[k] for k in CLUE_KEYS if k in clue}
    return puzzle


def _cuts_into(counts, lengths):
    """Can `counts` be cut into consecutive runs summing to each of `lengths`?

    "(4,5,5,2,1,3)" over ROME / WASNT / BUILTIN / ADAY is 4 | 5 | 5,2 | 1,3 —
    one light can hold several enumerated words, so this is a partition test
    and not a pairing.
    """
    i = 0
    for n in lengths:
        got = 0
        while got < n and i < len(counts):
            got += counts[i]
            i += 1
        if got != n:
            return False
    return i == len(counts)


def _subset_that_fits(lead, rest, counts, by_id):
    """The lights of `rest` the leader's enumeration actually counts, and the ones
    it does not. Both empty when the answer is not decided by arithmetic alone.

    Asked only when NO arrangement of the whole closure cuts into the leader's
    count, which is the union having gone too far. The Guardian's older markup
    writes a themed puzzle's cross-references as pairs — cryptic-23228 hangs six
    lines of Wordsworth's Lucy off 9-across, each leg storing [9-across, itself]
    — and a union over pairs sharing one hub makes eight lights of what the clue
    counts as two. The leading clue counts its whole answer and nothing else, so
    the subset its counts cut into is the answer; the rest were never in it.

    Taken only when exactly one subset cuts, for reconstruct_groups' reason: two
    readings that both add up are two answers this data cannot tell apart.
    """
    if len(rest) > RECONSTRUCT_LIMIT:
        return [], []
    found = {}
    for size in range(1, len(rest)):
        for sub in itertools.combinations(rest, size):
            ok = [tail for tail in itertools.permutations(sub)
                  if _cuts_into(counts, [by_id[m]["length"] for m in (lead, *tail)])]
            if ok:
                found[frozenset(sub)] = ok
    if len(found) != 1:
        return [], []
    (keep, ok), = found.items()
    return ok, [m for m in rest if m not in keep]


def reconcile_groups(entries):
    """Make every member of a linked clue name the same group.

    The Guardian writes a `group` on each entry, and on one puzzle in the corpus
    the members disagree: Prize 29,069's 3-down says [3-down, 21-across] while
    13-across says [3-down, 13-across], so LONDON SYMPHONY ORCHESTRA is stored
    as two answers that hold 15 of the clue's promised 23 letters. A linked
    group is an equivalence class — if 13-across is grouped with 3-down then it
    is grouped with everything 3-down is — so the union is the only reading the
    paper's own data supports, and taking it costs nothing on the 4,339 groups
    whose members already agree (they are left untouched, order included).

    The union fixes membership; ORDER then comes from the clue, because the
    members' lists do not settle it. The leading light carries the enumeration
    for the whole answer, so the one arrangement whose lights the enumeration
    cuts into is the answer's own word order: (6,8,9) over LONDON 6, SYMPHONY 8,
    ORCHESTRA 9 admits 3-down, 13-across, 21-across and nothing else. If the
    enumeration leaves it open the leader's stated order is kept and the
    newcomers are appended in grid reading order, which is a guess, and the
    order is the answer's spelling: order_groups replaces it on write wherever
    the words settle it (group_orders).
    """
    by_id = {entry_id(e): e for e in entries}
    closure = {}
    for e in entries:
        for eid in e.get("group") or []:
            closure.setdefault(eid, set()).update(e["group"])
    merging = True
    while merging:                      # groups are tiny; this settles at once
        merging = False
        for eid, members in closure.items():
            grown = members.union(*(closure.get(m, {m}) for m in members))
            if grown != members:
                closure[eid], merging = grown, True

    for members in {frozenset(v) for v in closure.values()}:
        if len(members) < 2 or not members <= set(by_id):
            continue
        stated = [by_id[m].get("group") or [] for m in members]
        if all(set(s) == members for s in stated):
            continue                    # the paper already agrees with itself
        # A light whose own clue is a bare pointer does not lead, however the
        # paper ordered the pair it wrote. The Guardian's older markup writes
        # every link as a two-element group that names ITSELF first, so in a
        # chain (26 pairs with 8, 26 pairs with 17, 17 pairs with 20) the middle
        # light claims to lead on nothing but list order, and the count riding
        # on its "See 26 (7,8)" is its own legs' cells, never the answer's.
        # Counted as a claimant it would win the election against the real
        # leading clue and take the whole group down with it: cryptic-22249's
        # EVERYONE SUDDENLY BURST OUT SINGING would be read as 8 of its 31 cells.
        leads = {s[0] for s in stated
                 if s and not is_continuation(by_id[s[0]]["clue"].get("text", ""))}

        # Several lights each claiming to lead. The enumeration settles it,
        # because a leading clue counts its WHOLE answer: weigh each claimant's
        # own count against the lights it own claims, and the claim that does not
        # add up is the one to drop. Cryptic 28,627 resolves its bare "See 22" to
        # 22-across, whose own finished clue reads "(6)" for a six-letter OPTICS,
        # making a ten-letter answer out of a six-letter count; 22-down's "(5-4)"
        # over ORANG and UTAN is exactly nine. So 22-down leads, and 22-across —
        # in the closure only because the paper put it there — has its group
        # removed and goes back to being its own answer.
        if len(leads) > 1:
            def adds_up(claim):
                said = by_id[claim]["clue"].get("enumeration")
                own = [m for m in by_id[claim].get("group") or []]
                return bool(said) and _cuts_into(
                    enumeration.counts(said), [by_id[m]["length"] for m in own])
            winners = [c for c in sorted(leads) if adds_up(c)]
            if len(winners) != 1:
                # Every claim adds up, so they are all true and the light they
                # share is in more than one answer — cryptic 28,687's 1-down CLUB
                # ends both GOLDFISH CLUB (8,4) and MONDAY CLUB (6,4), and its own
                # clue says "See 19, 22". Each leading clue keeps its own group,
                # so once collapse() runs the shared light sits in both, which is
                # what the paper published.
                print(f"WARNING: {'/'.join(sorted(members))}: "
                      + ("a light shared by several answers — left as published"
                         if winners else "no claim on this group adds up — left alone"),
                      file=sys.stderr)
                continue
            keep = by_id[winners[0]].get("group") or []
            for m in members:
                by_id[m]["group"] = list(keep) if m in keep else None
                if by_id[m]["group"] is None:
                    del by_id[m]["group"]
            print(f"WARNING: {winners[0]}'s group was contested; reading it as "
                  + " + ".join(keep), file=sys.stderr)
            continue

        rest = sorted(members - leads, key=lambda m: (by_id[m]["position"]["y"],
                                                      by_id[m]["position"]["x"]))
        if not leads:
            continue
        lead = leads.pop()
        counts = enumeration.counts(by_id[lead]["clue"].get("enumeration"))
        fits = [tail for tail in itertools.permutations(rest)
                if _cuts_into(counts, [by_id[m]["length"] for m in (lead, *tail)])]
        freed = []
        if not fits and counts:
            fits, freed = _subset_that_fits(lead, rest, counts, by_id)
            rest = [m for m in rest if m not in freed]
        if len(fits) == 1:
            order = [lead, *fits[0]]
        else:
            named = [m for m in by_id[lead].get("group") or []
                     if m != lead and m in rest]
            order = [lead, *named, *(m for m in rest if m not in named)]
        print(f"WARNING: {lead}'s group was stated inconsistently; reading it as "
              + " + ".join(order)
              + (f", leaving {' + '.join(freed)} out of it" if freed else ""),
              file=sys.stderr)
        for m in freed:
            del by_id[m]["group"]
        for m in order:
            by_id[m]["group"] = order


def _own_count(entry):
    """What an entry's own clue says its answer counts, or None if it says nothing."""
    counts = enumeration.counts(entry["clue"].get("enumeration"))
    return sum(counts) if counts else None


def prints_own_count(entry, group=()):
    """Is the count beside this clue its own light's cells, not the answer's?

    With the linked `group` it sits in, also a leg that opens by pointing at another light of that group and then
    adds a bracketed definition of its own: canberra-841229's 5-down "See 1 (Alias Maria) (3,4)", THE WIND inside
    TAKING THE WIND OUT OF ONE'S SAILS. The count must be its own light's, so a wrong one is still reported.

    Otherwise two shapes, both from the Guardian's pre-2015 markup. A counted pointer —
    "See 2 (6)" — which is_continuation settles. And a leg the pointer was lost
    from altogether, left wordless over a single number that is exactly its own
    light: cryptic-21762's 26-across is " (8)" over the AURELIUS that finishes
    25-across MARCUS "(6,8)".

    An enumeration that cuts the light into WORDS is an answer's count and not a
    light's, wordless or not — cryptic-29345's "(1,6,3,1,4)" over I HAVEN'T GOT
    A CLUE is a finished answer whose joke is that nothing is printed to solve.

    Read by _spare_light, to know which wordless lights a linked answer may be
    put back together from, and by tools/puzzle_integrity.py check_length, so
    that a leg counting its own cells is not read as the group's enumeration and
    reported against it. One rule, because the two must agree about it.
    """
    clue = entry["clue"].get("text", "")
    if is_continuation(clue):
        return True
    named = groups.opening_pointer(clue)
    if named and {str(n) for n in named} <= {eid.split("-")[0] for eid in group if eid != entry_id(entry)}:
        return _own_count(entry) == entry.get("length")
    said = entry["clue"].get("enumeration")
    if not said or clue.strip():
        return False
    return _own_count(entry) == entry.get("length") and "," not in said


def prune_one_sided_members(entries):
    """Drop every group that names a light not in it. Returns (id, group) per
    entry it frees.

    A group is the lights one answer is spread over, and the paper writes it on
    every one of them. So a light that is not in the puzzle at all, or that
    stores a group of its own instead, is not in this one — the membership is
    stated by one side only, and there is nothing on the other side to hold it
    up. The Guardian's pre-2015 markup produced both:

      A light that does not exist — cryptic-24640's 13-across and 17-across are
      grouped with "18-down", and the puzzle has an 18-ACROSS holding the NEW of
      FROM THE NEW WORLD. Which light was meant is not in the data, and reading
      the direction as a typo would be writing a membership the paper never
      stated.

      A light that is in another answer — cryptic-25126's 6-down "(4,5)" claims
      20-across for ASIA MINOR while 20-across stores MAJOR AND MINOR, and
      cryptic-27173's 25-across LINCOLN "(7)" claims 23-down OXFORD, which is a
      cathedral in the theme and not half of an answer.

    The whole group goes, never the naming alone: the lights that are left are
    an answer with a hole in it, and shortening the group to them would say the
    letters are all here when the paper said they are not. Cryptic-24640 is the
    case that settles it — drop "18-down" from 13-across's group and FROM THE +
    WORLD is stored as a finished answer with the NEW missing out of the middle.
    An unlinked light is a true statement about a puzzle; a short answer is not.

    What may be rebuilt from the paper's arithmetic is rebuilt by
    reconstruct_groups, which runs after this and is the one rule that decides
    which lights an enumeration covers. This one only takes away what nothing
    supports.

    A light whose own clue names SEVERAL leading clues is exempt and holds any
    group it is named in: it ends more than one answer, so it cannot store every
    group it is in and its silence is not evidence against anybody's claim. See
    leaders_named, which tools/validate_annotations.py check_groups asks
    the same way — the fetcher and that check must exempt the same clues, or one
    of them is writing what the other rejects.

    Run AFTER reconcile_groups, which is the chance for a disagreement to be
    read rather than pruned: a group that survives reconcile contested is one it
    declined to settle, and every rule after this one — dissolve_false_groups,
    reconstruct_groups — reads a group its members agree about.
    """
    by_id = {entry_id(e): e for e in entries}
    stated = {entry_id(e): list(e["group"]) for e in entries if e.get("group")}
    pruned = []
    for eid, group in sorted(stated.items()):
        if len(group) < 2 or eid not in group:
            continue
        one_sided = [m for m in group
                     if m != eid and (m not in by_id
                                      or (stated.get(m) != group
                                          and leaders_named(by_id[m]["clue"].get("text", "")) < 2))]
        if not one_sided:
            continue
        del by_id[eid]["group"]
        pruned.append((eid, group))
        print(f"WARNING: {eid}: {' + '.join(one_sided)} is in no group with it, "
              f"so {' + '.join(group)} is an answer with a light missing "
              "— group dropped", file=sys.stderr)
    return pruned


def dissolve_false_groups(entries, series):
    """Take out of a linked group every light that is a whole answer already.
    Returns the lists of lights removed, one per group it touched.

    A linked answer is enumerated ONCE, on the leading light, for the whole
    phrase: cryptic-29069's 3-down says "(6,8,9)" and its two continuations say
    "See 3". So a light whose own clue counts exactly its own cells has already
    told the solver that light is finished, and it is not carrying part of
    anybody else's answer — whatever the paper's `group` says. Cryptic 27,884's
    20-across is "See 5 across out to find another date (10)", where "See 5" is
    the wordplay; the Guardian grouped it with 5-across LURCHED "(7)" and left
    RESCHEDULE stored as half of a seventeen-letter answer that nobody wrote.

    Weighed per light rather than over the whole group, because the two shapes
    it takes need different answers and the older markup is full of both:

      Every member counts itself — 27,884 above, and cryptic-23987's DIS, TEN,
      CON and TED, four three-letter answers the paper linked because three of
      them read "See 13". Nothing here is linked to anything; the group goes.

      One member counts itself and the rest are bare "See 22" continuations —
      cryptic-23468's 8-down HEAD "(4)" with 26-across LIGHT "See 8". HEAD is
      complete at four letters, so LIGHT is its own answer too and the group
      goes with it, there being nothing left for it to link.

      One member counts itself and two or more real legs remain — cryptic-25430,
      where the Guardian hung 19-down ALL RIGHT "(3,5)" off the group carrying
      NATURE I LOVED AND NEXT TO NATURE ART. Only the intruder leaves; the
      answer that was really there keeps its remaining lights.

    A bare continuation is never the intruder, however it is counted: "See 2 (6)"
    is the Guardian's older way of printing the leg's own cell count beside the
    pointer, and it says nothing about whether the link is real. See
    is_continuation.

    Gated off for PER_LIGHT_ENUMERATION series, where a full count on every leg
    is the house style rather than evidence of anything: dissolving Cyclops
    401's 2-down/22-down would break 1,538 clues that are exactly as published.

    Run AFTER reconcile_groups, and only over groups whose members already agree
    about their membership — a group still contested there is one reconcile
    declined to read, and reading it here would be a second opinion.
    """
    if series in PER_LIGHT_ENUMERATION:
        return []
    by_id = {entry_id(e): e for e in entries}
    dissolved, seen = [], set()
    for e in entries:
        members = e.get("group") or []
        if len(members) < 2 or frozenset(members) in seen:
            continue
        seen.add(frozenset(members))
        if not set(members) <= set(by_id):
            continue
        if any(set(by_id[m].get("group") or []) != set(members) for m in members):
            continue
        # The paper's own arithmetic first: if any light's count covers the whole
        # group, the group IS one answer and nothing below applies. Cryptic
        # 29,069's 3-down says "(6,8,9)" over LONDON, SYMPHONY and ORCHESTRA,
        # and its legs may carry full clues and counts of their own — which is
        # the shape a false link has too, so the total is what tells them apart.
        total = sum(by_id[m].get("length") or 0 for m in members)
        if any(_own_count(by_id[m]) == total for m in members):
            continue
        # A leader whose clue opens by naming the rest ("With 66 across") says it is linked, whatever it counts.
        if groups.head_names(by_id[members[0]], [by_id[m] for m in members[1:]]):
            continue
        carriers = [m for m in members if not is_continuation(by_id[m]["clue"].get("text", ""))]
        complete = [m for m in carriers
                    if _own_count(by_id[m]) == by_id[m].get("length")]
        if not complete and carriers:
            continue
        keep = [m for m in members if m not in complete]
        counters, every = list(complete), not keep
        if len(keep) < 2 or all(is_continuation(by_id[m]["clue"].get("text", ""))
                                for m in keep):
            # What is left is not an answer: one light cannot be a linked one,
            # and a set of bare "See 13" legs with nothing that carries a clue
            # is four answers the paper cross-referenced (cryptic-23987's DIS,
            # TEN, CON and TED), not one spread over four lights. Either way the
            # group goes; the pointer survives in the clue text, where the paper
            # put it.
            complete, keep = list(members), []
        for m in complete:
            del by_id[m]["group"]
        for m in keep:
            by_id[m]["group"] = keep
        dissolved.append(list(complete))
        if keep:
            print(f"WARNING: {' + '.join(complete)}: counts its own light in "
                  f"full, so it is not part of {' + '.join(keep)}'s answer — "
                  "taken out of the group", file=sys.stderr)
            continue
        print(f"WARNING: {' + '.join(members)}: "
              + ("every light carries a full enumeration of its own"
                 if every else
                 f"{' + '.join(counters)} counts its own light in full and "
                 "what is left carries no clue of its own")
              + ", so this is a cross-reference in the "
              "wordplay and not a linked answer — group dissolved",
              file=sys.stderr)
    return dissolved


# The number a pointer names, and the direction if it bothers to say: "See 16",
# "See 16 Down", "see 19 across", "See 23 13 across, or 11". Only ever applied to
# a clue is_continuation has already agreed is nothing but a pointer, so every
# number in it is a light it points at.
POINTER = re.compile(r"(\d+)\s*(across|down|ac|dn)?\b", re.I)
SHORT_DIRECTIONS = {"ac": "across", "dn": "down"}

# The most lights one answer may be reassembled over. The search is every subset
# of the spare lights against every order of the result, so it has to stop
# somewhere; the longest linked answer in the corpus runs to nine lights, and
# nothing that needs more than this is being reconstructed from an enumeration
# anyway.
RECONSTRUCT_LIMIT = 9


def _points_at(entry, lead, entries):
    """Does this pointer name `lead`?

    A pointer that names no light at all — cryptic-23816's 10-across "See above",
    printed under the clue it continues — names whatever it turns out to fit, and
    the enumeration is left to say which. A pointer that names lights names only
    those, and a direction it states is held to: "See 16 Down" is not about
    16-across.

    A number no OTHER light in the grid carries names nothing either, and is
    dropped before that test: everyman-3306's 17-across is "See 17" over fourteen
    cells, and 17-across is the only light numbered 17, so the pointer has lost
    whatever it was printed to name. A number without a direction is the paper's
    ordinary way of naming the other light of that number — "See 1" on 1-down is
    1-across, thirteen times in this corpus — which is why the light's own number
    is dropped only when no other light answers to it. What is left when every
    number goes is "See above": the enumeration says which light it is, or
    nothing does.
    """
    named = [(int(n), SHORT_DIRECTIONS.get(d.lower(), d.lower()) or None)
             for n, d in POINTER.findall(entry["clue"].get("text", ""))]
    named = [(n, d) for n, d in named
             if any(entry_id(o) != entry_id(entry) and o["number"] == n
                    and d in (None, o["direction"]) for o in entries)]
    return not named or any(n == lead["number"] and d in (None, lead["direction"])
                            for n, d in named)


def _spare_light(entry, lead, entries):
    """Is this light free to be part of `lead`'s answer, on the paper's own say-so?

    Two shapes qualify, and both are the paper saying this light is not an answer
    by itself. A pointer naming the lead — "See 16", "See 1 across and 9" — is the
    Guardian's continuation leg, which is_continuation settles. And a light the
    paper printed NO clue for is a leg whose pointer the old markup lost outright:
    cryptic-23609's 8-down RUST arrives with an empty clue beside 7-down's "Doubt
    if small droplets corrode (8)", which counts eight cells over a four-cell
    light.

    Nothing else is spare. A light carrying words of its own is an answer of its
    own, whatever it crosses, and a blank one that still states a count is
    complete as it stands — cryptic-29345's 5-down is wordless over "(1,6,3,1,4)"
    because I HAVEN'T GOT A CLUE is the joke, and it is finished. A counted
    continuation is exempt from that, as everywhere else: "See 2 (6)" is the leg's
    own cell count printed beside the pointer, not a claim to be a whole answer.

    A light the paper has already put in somebody else's group is not spare
    either, unless its own clue names both leaders (leaders_named) and `lead`
    is one of them: then it ends both answers. cryptic-23753's 51-across LIKE
    reads "See 6 and 48 down" while the page groups it with 6-across alone, and
    48-down WAR's "(7)" is WARLIKE. Taking a light whose clue names one leader
    would be quietly deciding which answer loses it — cryptic-24951's
    24-across THE reads "See 16" yet sits in 18-down's LET THE DOG SEE THE
    RABBIT.
    """
    group = entry.get("group") or []
    clue = entry["clue"].get("text", "")
    if (len(group) > 1 and entry_id(lead) not in group
            and leaders_named(clue) < 2):
        return False
    if is_continuation(clue):
        return _points_at(entry, lead, entries)
    if clue.strip():
        return False
    # Wordless, so the only question is what the count beside it counts. One
    # number equal to this light's own cells is the leg's cell count, printed
    # the way "See 2 (6)" prints it with the pointer gone: cryptic-21762's
    # 26-across is " (8)" over the AURELIUS that finishes 25-across MARCUS
    # "(6,8)". An enumeration that cuts the light into WORDS is an answer,
    # finished as it stands — cryptic-29345's "(1,6,3,1,4)" over I HAVEN'T GOT
    # A CLUE — and so is a count that is not this light's at all.
    return _own_count(entry) is None or prints_own_count(entry)


def _word_splits(counts, lengths):
    """How many of these lights start in the middle of an enumerated word.

    Zero is what _cuts_into calls a fit. Above zero the answer still holds every
    letter the enumeration counts, but at least one word straddles two lights —
    legal, and printed that way, so it is the tiebreak reconstruct_groups uses
    to order such a group rather than a reason to refuse it.
    """
    edges = set(itertools.accumulate(counts))
    return sum(1 for cut in itertools.accumulate(lengths[:-1]) if cut not in edges)


def _continues_it(lead, candidates, by_id):
    """Which of these sets of spare lights the clue list says is `lead`'s
    continuation, or None if it does not say.

    Asked only when the arithmetic leaves more than one reading — several sets of
    spare lights each holding exactly the letters the enumeration counts — and it
    is the clue list's own order that tells them apart: a leg the paper left
    unclued is one whose "See 7" went missing, and the clue it continues was
    printed EARLIER in the numbering. Every blank leg in the corpus is arranged
    that way, and ten of the twelve continue the clue immediately before them in
    their own direction.

    So a set is a candidate only if every light in it is numbered after the lead,
    and the one taken is the set that stays nearest to it — cryptic-23609 prints
    "Doubt if small droplets corrode (8)" at 7-down over four cells with two
    unclued four-cell lights in the grid, 8-down and 23-down, and MIST is finished
    by the RUST beside it, not by the DOWN eleven rows below that finishes
    22-down's "Pull out tail feathers (4,4)".

    Nearest means the set that reaches least far down the clue list, ties broken
    by the total distance, and a tie that survives both is not settled: two
    readings equally far from the lead are two answers this data cannot tell
    apart, and the enumeration is left to keep failing where
    tools/puzzle_integrity.py reports it.
    """
    reach = {}
    for extra in candidates:
        gaps = [by_id[m]["number"] - lead["number"] for m in extra]
        if min(gaps) > 0:
            reach[extra] = (max(gaps), sum(gaps))
    if not reach:
        return None
    nearest = min(reach.values())
    winners = [extra for extra, r in reach.items() if r == nearest]
    if len(winners) != 1:
        return None
    print(f"WARNING: {entry_id(lead)}: {len(candidates)} sets of spare lights hold the "
          f"letters it counts; taking {' + '.join(sorted(winners[0]))}, the one "
          "that follows it in the clue list", file=sys.stderr)
    return winners[0]


def reconstruct_groups(entries, series):
    """Put back the lights a linked answer's enumeration counts and its group lost.
    Returns the rebuilt groups, one list of lights per group.

    The mirror of dissolve_false_groups, and the other half of the same damage:
    the Guardian's pre-2015 markup read cross-references in the wordplay as links,
    and failed to record links that were really there. What is left after the
    false ones go is an enumeration counting more letters than the lights the
    paper grouped — cryptic-23816's 9-across TREAD "(5,3,6)", fourteen letters over
    five cells, with THE BOARDS sitting in 10-across under the clue "See above" and
    in no group at all.

    The lights that may be put back are the spare ones — see _spare_light — and
    the enumeration is what chooses among them: a Guardian leading clue counts the
    whole answer word by word, so the lights of that answer are the ones its counts
    cut into (_cuts_into), one light per run of words. A membership is taken when
    it is the ONLY one that cuts, or — for the answers whose words straddle two
    lights, where nothing cuts at all — the only one that adds up. Several
    readings that all add up are separated by _continues_it, on the clue list's
    own order; a tie it declines to settle is two answers this data cannot tell
    apart, and a guess between them would be written into the file as fact, so the
    enumeration keeps failing to match instead, where tools/puzzle_integrity.py
    reports it.

    Order comes from the enumeration too when it is settled, and otherwise from
    reconcile_groups' rule — the stated order kept and the newcomers appended in
    grid reading order, which order_groups replaces on write wherever the words
    settle it.

    Gated off for PER_LIGHT_ENUMERATION series, where a leg's count is its own
    light's and says nothing about the rest of the answer, so there is no
    arithmetic here to reconstruct from.

    Run AFTER dissolve_false_groups, which is what decides which links are real:
    a group broken there is not one to be rebuilt here, and cannot be — a light
    it frees counts its own cells in full, which is exactly what _spare_light
    refuses.
    """
    if series in PER_LIGHT_ENUMERATION:
        return []
    by_id = {entry_id(e): e for e in entries}
    claimed, rebuilt = {}, []
    # Two passes, because a spare light finishes one answer and not two. A lead
    # whose candidate sets the first pass cannot tell apart is asked again with
    # the lights another lead's enumeration already took removed, which is often
    # the whole of the ambiguity: cryptic-21673 prints two unclued six-cell
    # lights, and once 8-across's SPEAKERS has taken the CORNER that follows it,
    # VESTED is the only reading left for 26-across INTEREST's "(6,8)" — a count
    # whose spare light is numbered BEFORE the clue, where _continues_it can
    # never settle anything and elimination is the only thing that can.
    for _pass in (1, 2):
        spent = frozenset(m for _order, extra in claimed.values() for m in extra)
        for lead in entries:
            if entry_id(lead) in claimed:
                continue
            if is_continuation(lead["clue"].get("text", "")):
                continue                    # a pointer counts its own light, not an answer
            counts = enumeration.counts(lead["clue"].get("enumeration"))
            if not counts:
                continue
            members = list(lead.get("group") or [entry_id(lead)])
            if entry_id(lead) not in members or not set(members) <= set(by_id):
                continue
            held = sum(by_id[m].get("length") or 0 for m in members)
            if sum(counts) == held:
                continue                    # the lights the paper grouped already hold it
            spare = [entry_id(e) for e in entries
                     if entry_id(e) not in members and entry_id(e) not in spent
                     and _spare_light(e, lead, entries)]
            if not spare or len(members) + len(spare) > RECONSTRUCT_LIMIT:
                continue
            tail = [m for m in members if m != entry_id(lead)]
            fits, adds_up = {}, {}
            for size in range(1, len(spare) + 1):
                for extra in itertools.combinations(spare, size):
                    if held + sum(by_id[m]["length"] for m in extra) != sum(counts):
                        continue
                    arrangements = list(itertools.permutations(tail + list(extra)))
                    adds_up[frozenset(extra)] = arrangements
                    orders = [rest for rest in arrangements
                              if _cuts_into(counts, [by_id[m]["length"]
                                                     for m in (entry_id(lead), *rest)])]
                    if orders:
                        fits[frozenset(extra)] = orders
            if fits:
                extra = (next(iter(fits)) if len(fits) == 1
                         else _continues_it(lead, fits, by_id))
                if extra is None:
                    continue
                orders = fits[extra]
            elif adds_up:
                # The letters are all accounted for, but no arrangement puts a light
                # boundary on every word boundary — because a WORD is split across
                # two lights. Quiptic 306's "(13)" is WOOL over 16-across and
                # GATHERING over 17-across, one word in two halves, and
                # cryptic-23182's "(5,3,4,5)" cuts START ALL into STAR and TALL.
                # _cuts_into is a word-boundary test, so it can only refuse these;
                # the arithmetic is what settles membership. Order is then the
                # arrangement that splits the fewest words, and a tie falls through
                # to the stated order as everywhere else, for order_groups to settle
                # on write.
                extra = (next(iter(adds_up)) if len(adds_up) == 1
                         else _continues_it(lead, adds_up, by_id))
                if extra is None:
                    continue
                arrangements = adds_up[extra]
                splits = {rest: _word_splits(counts, [by_id[m]["length"]
                                                      for m in (entry_id(lead), *rest)])
                          for rest in arrangements}
                fewest = min(splits.values())
                orders = [rest for rest in arrangements if splits[rest] == fewest]
            else:
                continue
            if len(orders) == 1:
                order = [entry_id(lead), *orders[0]]
            else:
                order = [entry_id(lead), *tail,
                         *sorted(extra, key=lambda m: (by_id[m]["position"]["y"],
                                                       by_id[m]["position"]["x"]))]
            claimed[entry_id(lead)] = (order, extra)

    # One light, one answer. Two leading clues whose enumerations both reach the
    # same spare light are the shared-light case again, arrived at from the other
    # side, and `group` still cannot hold it — so neither claim is written.
    taken = Counter(m for _order, extra in claimed.values() for m in extra)
    for lead_id, (order, extra) in sorted(claimed.items()):
        if any(taken[m] > 1 for m in extra):
            print(f"WARNING: {lead_id}: {', '.join(sorted(m for m in extra if taken[m] > 1))} "
                  "would finish more than one answer — left as published",
                  file=sys.stderr)
            continue
        for m in order:
            by_id[m]["group"] = list(order)
        rebuilt.append(list(order))
        print(f"WARNING: {lead_id}: its enumeration counts "
              f"{' + '.join(sorted(extra))}, which the paper left out of the group "
              f"— reading the answer as {' + '.join(order)}", file=sys.stderr)
    return rebuilt
