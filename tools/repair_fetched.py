#!/usr/bin/env python3
"""Repair puzzle files that were written before the fetcher learned better.

    python3 tools/repair_fetched.py                          # say what is wrong, change nothing
    python3 tools/repair_fetched.py --apply                   # write the repairs
    python3 tools/repair_fetched.py --learned                 # only the clue-text mends learned from rereads
    python3 tools/repair_fetched.py --series cryptic          # one series only
    python3 tools/repair_fetched.py --from 27600 --to 27900   # one stretch of numbers
    python3 tools/repair_fetched.py --series cryptic --from 27600 --apply

Every defect below is one tools/fetch_puzzle.py refuses when it writes a file.
Files already on disk can still hold one — a long archive walk runs for days on
the code it started with — so this applies the same rules to what is stored, by
calling the fetcher's own functions rather than restating them: a repair that
disagreed with the fetcher would be a third opinion about what a puzzle file may
hold.

WHAT IT REPAIRS

Accented or mixed-case solutions. A cell holds one bare capital, so "ACORUÑA",
"eVEREST" and "office" are not what a solver writes. Normalised through
fetch_puzzle.bare_letters, which strips accents and raises case and touches
nothing else.

Masked solutions. An unexpired prize puzzle serves the SHAPE of an answer with
its letters withheld — "T?S?R" — and one masked light means the page is not
serving a key at all. So the whole puzzle goes unsolved, exactly as convert()
does it: half a key advertised as a full one is worse than none, and unsolved is
the state --refresh-unsolved already knows how to fill in later. A model's blind
solve is never at risk here, because tools/apply_solution.py writes bare letters
only, so nothing it wrote can read as masked.

Lights that were never part of a linked answer. A light whose own clue counts its
own cells in full is a finished answer, whatever group the paper put it in — it
is the parser reading wordplay as a cross-reference. Cryptic-27,884's 20-across
"See 5 across out to find another date (10)" got grouped with 5-across LURCHED
"(7)", storing RESCHEDULE as part of a seventeen-letter answer nobody wrote.
fetch_puzzle.dissolve_false_groups weighs that per light and not per group, so a
stranger hung off a real quotation leaves alone and the quotation keeps its other
lights; a group with nothing left that carries a clue goes whole. A bare "See 22"
leg never counts as the stranger, however the paper counted it. Gated off for the
series that genuinely enumerate light by light, so no Cyclops group is touched.

Linked answers the paper never grouped. The same markup that invented links also
lost real ones, leaving an enumeration that counts more letters than the lights
it was given — cryptic-23,816's 9-across TREAD "(5,3,6)" over five cells, with THE
BOARDS in 10-across under the clue "See above" and in no group at all.
fetch_puzzle.reconstruct_groups puts back the lights the counts cut into, taking
only lights the paper itself left spare (a pointer naming the clue, or no clue at
all) and only when the enumeration settles which — one membership that fits it,
or, where several hold the letters it counts, the one the clue list puts next
after the clue. A tie that survives both is left alone: a guess would be stored
as fact.

Link words filed as wordplay leaves. A letterless unchecked leaf in a charade
whose note says surface padding or joining words is a link word, and linkWords
is derived from the clue words nothing covers, so the repair is to take the leaf
out (--padding-only does just this). Left alone: other jobs in the note,
pronouns, placeholders, long phrases, and clues where padding is most of the
words; the tree must give the same answer after.

Word breaks an OCR'd count lost. A file tools/file_archive_org_puzzles.py filed
may print "(13)" for a light the paper counted "(8,5)". restore_word_breaks gives
it the breaks other puzzles print for the same letters (fetch_puzzle.
lost_word_breaks, from tools/data/answer_breaks.json: --write-breaks reads it off
the corpus's other files), and a light they print both ways, settling on neither,
is left, flagged for a read of the print (--write-flags). Letters alone never
decide it: a lexicon cut of the answer cut half the real one-word answers
the lexicon lacks. Marks an OCR left in a clue text (a
stray "·", a "." run on to the next word, a run of spaces) are mended as
punctuation.mend_puzzle and enumeration.collapse_entry_spaces mend them.
The edition queue writes each reading through mechanical(), so a re-read never
files what this would mend.

Answers filed to the side copy. A full reread decide() sent to --out wrote its
puzzle to CROPS/unfiled, answers and all, while the corpus held the same
puzzle with blank lights. --side-answers fills those blank lights from the
copy (repair_side_answers): only a blank, on the same grid, each answer
passing the answers-only rules (side_fills: misread_word, uncrossed and the
classifier, the cmudict-only name rule), crossing every held letter alike.

Answers blanked for a rival word. --uncrossed blanked 582 Times answers the
cell classifier reads, at a letter no other answer checks, as another listed
word (AGHASI read AGHAST), leaving each light for a reread that mostly never
came. --rivals fills the light, blank still, with that word where it stands
(repair_rivals, file_archive_org_puzzles.rival_stands), fitting every crossing.

WHAT IT ONLY REPORTS

A mis-filed date. convert() refuses a page whose two stated dates are more
than a month apart — /crosswords/cryptic/1183 serves Quiptic 1,183 under a date
of 1934-01-18 — but a stored file keeps only the one date, so the second
statement is gone and there is nothing left to compare it against. What survives
is the shape of a series: numbers and dates climb together, so a file whose date
its own numeric neighbours contradict by more than that same month is mis-filed.
Reported, never rewritten. The real date is on the publisher's page, and a date
interpolated from neighbours would be a plausible-looking fiction in a field the
archive, the sitemap and every "puzzles from 2016" page all read as fact. Fix
one by re-fetching that single puzzle — but not while a walk is working through
its number, or the two will write the same file.

FLAGS

--apply      write the repairs; without it nothing is written at all
--dry-run    the default, and accepted so a caller can say what it means
--series     limit to one series key ("cryptic", "quiptic", "everyman", …)
--from, --to limit to a range of puzzle numbers, either end on its own allowed

Files are read and written through fetch_puzzle's own reader and writer, which
keeps each file's own source.acquiredBy: the tool that ACQUIRED a puzzle is
a fact about where it came from, which repairing it does not change. That is
write_puzzle_file's default, so nothing here names a generator. A file with
nothing wrong is never opened for writing, so it cannot be reformatted by being
looked at.

Not reindexed afterwards. Blanking a masked puzzle's solutions changes what
puzzles/index.json says about it, and this deliberately leaves that to
`python3 tools/fetch_puzzle.py --reindex` — the index is rebuilt from the whole
corpus, and rebuilding it here would race any fetch that is running.
"""
import argparse
import bisect
import collections
import contextlib
import copy
import re
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from pathlib import Path

import enumeration
import fetch_puzzle as fetcher  # the rules being applied live there
import groups
import lesson_checks
import link_see_pointers
import punctuation
import puzzle_paths
import see_clue
from groups import cells, entry_id
from validate_committed import edit_distance
import series as series_meta


def normalise_solutions(puzzle):
    """Bare capitals in every solution. Returns the ones that were not."""
    changed = []
    for entry in puzzle["entries"]:
        was = entry.get("solution")
        now = fetcher.bare_letters(was)
        if now != was:
            entry["solution"] = now
            changed.append((entry_id(entry), was, now))
    return changed


def unmask_solutions(puzzle):
    """Take the whole puzzle unsolved if any one light is masked.

    The letters are withheld, not wrong, so there is nothing to repair them to;
    what convert() does with such a page is store no solutions at all, and this
    does the same to a stored one. Run AFTER normalise_solutions,
    as in convert(), so an accent is not mistaken for a mask.
    """
    masked = [(entry_id(e), e["solution"]) for e in puzzle["entries"]
              if e.get("solution") and not fetcher.is_bare_letters(e["solution"])]
    if not masked:
        return []
    print(f"WARNING: {puzzle['id']}: solution masked on "
          + ", ".join(f"{eid} {sol!r}" for eid, sol in masked)
          + f" — storing all {len(puzzle['entries'])} entries UNSOLVED",
          file=sys.stderr)
    for entry in puzzle["entries"]:
        entry["solution"] = None
    return masked


def dissolve(puzzle):
    """Break up groups that are not linked answers. Returns the ones broken.

    The fetcher's own rule and its own cyclops gate, called rather than copied.
    It reads the per-light shape, every member carrying its group, so repair()
    spreads the stored leader-only groups before calling it.
    """
    return fetcher.dissolve_false_groups(puzzle["entries"], series_meta.of(puzzle))


def rebuild(puzzle):
    """Reassemble linked answers the paper left short. Returns the groups rebuilt.

    The fetcher's own rule, called where convert() calls it: after dissolve, which
    is what settles whether a link is real before anything is rebuilt from one.
    """
    return fetcher.reconstruct_groups(puzzle["entries"], series_meta.of(puzzle))


#: The filer whose OCR'd files the two repairs below mend: a printed count and
#: a clue's marks are only ever misread in a file a reader wrote.
ARCHIVE_FILER = "tools/file_archive_org_puzzles.py"


def read_by_archive_filer(puzzle):
    """Whether tools/file_archive_org_puzzles.py acquired `puzzle` (an OCR'd
    newspaper page)."""
    return (puzzle.get("source") or {}).get("acquiredBy") == ARCHIVE_FILER


def restore_word_breaks(puzzle):
    """Give the bare count of each phrase answer its word breaks. Returns the
    (light, was, now) of the ones restored.

    An OCR'd count often loses its commas: a light printed "(8,5)" filed as
    "(13)". Only a count the grid gave (clue "countFrom": "grid": no reader's
    enumeration survived) is restored; a bare count a reader read is the
    print's own and stays. The same letters are the same phrase in every puzzle that clues
    them, so the breaks come from there (fetch_puzzle.settled_breaks), hyphens
    and all; a light the other puzzles print both ways is left for the print
    (flagged_word_breaks)."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    restored, done = [], []
    for eid, now in fetcher.lost_word_breaks(puzzle).items():
        if now is None:
            continue
        e = by_id[eid]
        was = e["clue"]["enumeration"]
        e["clue"] = {k: v for k, v in {**e["clue"], "enumeration": now}.items() if k != "countFrom"}
        # The restored break can make a known apostrophe answer ("WHAT'S THE BIG
        # IDEA", 5,3,3,4) count as said-but-unspelt on an annotated clue, which the
        # validator refuses (spelling.unsaid): write the spelling with the break.
        ann = e.get("annotation")
        if isinstance(ann, dict) and e.get("solution"):
            said = lesson_checks.spelling_unsaid(ann, e["solution"], now)
            if said:
                ann["spelling"] = said
        restored.append((eid, was, e["clue"]["enumeration"]))
        done.append(e)
    fetcher.enumeration_separators(done)
    return restored


def flagged_word_breaks(puzzle):
    """The lights of `puzzle` whose bare count the other puzzles print both
    ways, settling on neither: only the print says."""
    return [eid for eid, now in fetcher.lost_word_breaks(puzzle).items() if now is None]


def write_breaks(path=None):
    """Write the BREAKS file (fetch_puzzle.BREAKS, or `path`) from the files
    this corpus holds that no OCR reader wrote: every unlinked answer's
    printed enumerations, {enumeration: puzzles}, settled by
    fetch_puzzle.settled_breaks into {"breaks", "mixed"}. Returns
    (answers settled, answers mixed)."""
    seen = {}
    for p in fetcher.puzzle_files():
        puzzle = fetcher.read_puzzle_file(p)
        if read_by_archive_filer(puzzle):
            continue
        for e in puzzle.get("entries") or ():
            enum, solution = (e.get("clue") or {}).get("enumeration") or "", e.get("solution")
            if (solution and len(e.get("group") or ()) <= 1 and re.fullmatch(r"\d+(?:[,-]\d+)*", enum)
                    and sum(enumeration.counts(enum)) == len(solution)):
                seen.setdefault(solution, Counter())[enum] += 1
    breaks, mixed = {}, []
    for solution, printed in sorted(seen.items()):
        settled = fetcher.settled_breaks(printed)
        if settled:
            breaks[solution] = settled
        else:
            broken = sum(n for e, n in printed.items() if not re.fullmatch(r"\d+", e))
            if broken >= 2 and broken >= sum(printed.values()) - broken:
                mixed.append(solution)
    Path(path or fetcher.BREAKS).write_text(
        json.dumps({"breaks": breaks, "mixed": mixed}, separators=(",", ":"), ensure_ascii=False) + "\n",
        encoding="utf-8")
    return len(breaks), len(mixed)


#: The archive.org files flagged_word_breaks leaves for a read of the print:
#: {"at": when the sweep found them, "ids": [puzzle id]}. The queue
#: (file_archive_org_puzzles.settled) never skips an edition holding one.
FLAGS = Path(__file__).resolve().parent / "data" / "word_break_flags.json"


def write_flags(path, ids):
    """Write `ids` as the FLAGS file at `path`, stamped now."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    Path(path).write_text(json.dumps({"at": now, "ids": sorted(set(ids))}, indent=1) + "\n")


def mend_clue_marks(puzzle):
    """Cut each clue's runs of spaces to one and make punctuation's certain
    mends (a stray "·", a "." run on to the next word), in place, annotation
    and italics moved with the words. Returns {light: its clue now}. A clue
    these mends would leave one the write gate refuses stays as it was
    (punctuation.unmend_refused): mended, its held file's write went whole."""
    before = {entry_id(e): copy.deepcopy(e) for e in puzzle["entries"]}
    spaced = {entry_id(e): e["clue"]["text"] for e in puzzle["entries"]
              if isinstance(e.get("clue"), dict) and enumeration.collapse_entry_spaces(e)}
    return punctuation.unmend_refused(puzzle, before, {**spaced, **punctuation.mend_puzzle(puzzle)})


def offsets(old, new):
    """[new offset of each old offset 0..len(old)] for `old` rewritten as
    `new`: kept characters move with their block, an edited stretch's
    offsets land at the start of what replaced it."""
    import difflib
    at = [0] * (len(old) + 1)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        for i in range(i1, i2 + 1):
            at[i] = j1 + (i - i1 if tag == "equal" else 0)
    at[len(old)] = len(new)
    return at


#: Rules of clue_repair.mend_steps that --mends leaves out, found by reading the
#: dry run's diffs on held text. None now: mend_words (11 of 69 changes wrong:
#: "de rigueur" -> "bede rigueur", "to le" -> "tole", "haled" -> "hated") and
#: lead_speck (2 of 31: "D Day," lost its D, "1 Down's poet?" its reference)
#: were tightened in clue_repair until none of those changes is made.
EXCLUDED_MENDS = frozenset()
#: With --only: the mend_steps rules --mends leaves out so that only the named ones run.
ONLY_SKIP = frozenset()
#: Per-rule changes the last --mends run made: [(puzzle id, light, rule, was, now)].
MEND_LOG = []


def mend_clue_text(puzzle, learned_only=False, skip=(), log=None):
    """Mend each clue's text by clue_repair.mend_text (the count left after
    its words, a neighbour's count and number run into it, a drop capital, a
    word broken by a space, a one-letter misread of a word nobody prints),
    in place, annotation and italics moved with the words. Returns {light:
    its clue now}. The lights fetch_puzzle.clue_leftovers names are mended
    by the same function, so what it reports and what this repairs agree.
    `learned_only`: just clue_repair.learned_mends, the rules measured on the
    rereads (tools/learn_postproc.py), none of the older ones."""
    import clue_repair
    is_word, uses = clue_repair.lexicon()
    done = {}
    lights = {e["number"] for e in puzzle.get("entries") or () if isinstance(e.get("number"), int)}
    for e in puzzle.get("entries") or ():
        clue = e.get("clue") if isinstance(e.get("clue"), dict) else {}
        enum = clue.get("enumeration")

        def mapper(text, enum=enum, e=e):
            if learned_only:
                new = clue_repair.learned_mends(text, enum, is_word, lights)
            elif skip or log is not None:
                new, last = text, text
                for rule, new in clue_repair.mend_steps(text, enum, is_word, uses, lights=lights, skip=skip):
                    if log is not None and new != last and text == clue.get("text"):
                        log.append((puzzle.get("id"), entry_id(e), rule, last, new))
                    last = new
            else:
                new = clue_repair.mend_text(text, enum, is_word, uses, lights=lights)
            return new, offsets(text, new)

        if enumeration.rewrite_entry(e, mapper):
            done[entry_id(e)] = e["clue"]["text"]
    return done


def pointer_tails(puzzle):
    """Give each tail of a linked answer the pointer it is, where the page's words on it are no clue.
    Returns the (light, was) of the ones set.

    A linked answer's head prints the whole answer's count, and its other lights print "See 9". A tail
    left with words and no count of its own the print gave (clue "countFrom": "grid": no reader's count
    survived) over a head whose count fills the whole group is a pointer the reader lost: independent-6813's
    27-across read "August 2008" (the page's date), 6915's 25-down "14", 3966's 23-down "...? (See 18 across)".
    A tail with its own clue prints its own count (selfClued), so these are not that. The reading's own words
    would file as a clue, so the tail files as the pointer "See N" every other linked tail is (the sweep's
    LINKED_TAIL_DIGITS does the same for a tail with no letter in it)."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    done = []
    for lead, h in groups.linked(puzzle["entries"]):
        group = h["group"]
        lead_id = entry_id(lead)
        counts = enumeration.counts((h.get("clue") or {}).get("enumeration"))
        if not counts or (h.get("clue") or {}).get("countFrom") == "grid":
            continue
        if sum(counts) != sum(by_id[g]["length"] for g in group if g in by_id):
            continue
        for gid in group:
            tail = by_id.get(gid)
            clue = (tail or {}).get("clue")
            if (gid == lead_id or tail is None or not isinstance(clue, dict) or clue.get("countFrom") != "grid"
                    or gid in groups.self_clued(h) or fetcher.is_continuation(clue.get("text", ""))):
                continue
            done.append((gid, clue.get("text")))
            tail["clue"] = {"text": f"See {lead_id.split('-')[0]}"}
    return done


#: A clue opening on "see" or a misread of it ("se 9ac.", "Sec 2.", "See'1 down"): a pointer the scan garbled, no clue of its own.
SEE_OPENING = re.compile(r"\W*(?:\(\s*)?(?:s[eo][ec]?\b|set\W+\d)", re.I)


def _other_phrase(counts, group, by_id, gid):
    """Whether the answer's lights before `gid` begin another phrase the corpus attests under the same count, ending
    otherwise than on `gid`'s light (ftcryptic-10572: ROBERT + LOUIS + 3-down's own GRAVEYARD, where ROBERT LOUIS
    STEVENSON is attested under "(6,5,9)"): the group took a light by its length alone, and that light's clue is its own."""
    sols = [by_id[g].get("solution") for g in group]
    if not all(sols):
        return False
    before = "".join(sols[:group.index(gid)])
    joined = "".join(sols)
    breaks, _mixed = fetcher.answer_breaks()
    return any(p != joined and len(p) == len(joined) and p.startswith(before) and enumeration.counts(v) == counts
               for p, v in breaks.items())


def prefer_pointers(puzzle):
    """Put a pointer that names a head in the head's group in place of a light of its own chosen by length. Returns the
    (head, pointer, light left out) swaps made.

    A linked head's group is found by the cells its count cuts into, and a light with a clue and count of its own
    that happens to be as long as the pointer's fills it as well: cryptic-20892's 18-down "(6,8)" CHALET BUNGALOW took
    1-down WOOLPACK "(8)" while 15-down "See 18" (BUNGALOW) stood in no group, ftcryptic-10953's 11-across
    "(10,3,6)" took 3-down BROWNBEAR "(5,4)" over 13-down "See 11 across". The pointer names the head, so it is the
    tail (see_clue.unheld_pointers: a pointer listed in no group at a head whose group already fills its count),
    and the light with its own clue goes back to being an answer of its own. Done only when exactly one light of the
    group can give way and the count still cuts into the lights after the swap."""
    entries = puzzle["entries"]
    by_id = {entry_id(e): e for e in entries}
    done = []
    for ptr, target, how in see_clue.unheld_pointers(entries):
        if how != "full":
            continue
        pid = entry_id(ptr)
        for h in groups.holders(target):
            group = h["group"]
            counts = enumeration.counts((h.get("clue") or {}).get("enumeration"))
            if not counts or (h.get("clue") or {}).get("countFrom") == "grid" or entry_id(target) != group[0]:
                continue
            fits = []
            for gid in group[1:]:
                tail = by_id.get(gid)
                tc = (tail or {}).get("clue")
                if (tail is None or not isinstance(tc, dict) or gid in groups.self_clued(h) or tc.get("countFrom") == "grid"
                        or not fetcher.has_words(tc.get("text") or "") or groups.is_pointer(tc.get("text"), counted=True)
                        or not tc.get("enumeration") or sum(enumeration.counts(tc["enumeration"])) != tail["length"]):
                    continue
                now = [pid if g == gid else g for g in group]
                if fetcher._cuts_into(counts, [by_id[g]["length"] for g in now]):
                    fits.append((gid, now))
            if len(fits) == 1:
                gid, now = fits[0]
                h["group"] = now
                done.append((entry_id(target), pid, gid))
            break
    return done


def self_clue_tails(puzzle):
    """Name in `selfClued` each tail of a linked answer that is an answer of its own too. Returns the (head, tail)
    pairs named.

    A tail with a clue of its own (words, not a pointer) and its own printed count filling its own cells, under a
    head whose printed count cuts into the whole group's lights at word breaks (fetch_puzzle._cuts_into), is the double duty tools/groups.py
    models: cryptic-21100's 6-down GAINED "(6)" is a clue of its own and the middle of 9-down's "(7,2,4,6,7,2,4)"
    RICHARD OF YORK GAINED BATTLES IN VAIN; ftcryptic-6802's 17-down GREENWOOD and 26-down TREE finish 12-across's
    "(5,3,9,4)". Nothing reader-side set `selfClued` (it was written by hand), so the gate held each tail's own
    count against the whole answer's and refused. A head whose count is one word over two lights (independent-1592's "(14)" over 7 + 7, its words merged with
    the tail's) or whose label contradicts the group (4026) is a misread and is never touched; nor is a tail whose
    count the grid gave."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    done = []
    for lead, h in groups.linked(puzzle["entries"]):
        group = h["group"]
        lead_id = entry_id(lead)
        clue = h.get("clue") or {}
        counts = enumeration.counts(clue.get("enumeration"))
        if (not counts or clue.get("countFrom") == "grid" or any(g not in by_id for g in group)
                or not fetcher._cuts_into(counts, [by_id[g]["length"] for g in group])):
            continue
        # A head whose words open on the print's direction label ("Across ...") names the direction of its next lights:
        # a group whose tail runs the other way is not the print's (independent-4026's "Across" over 22-down).
        label, _ = link_see_pointers.label_of(clue.get("text"))
        if label and [by_id[g]["direction"] for g in group[1:1 + len(label)]] != label:
            continue
        for gid in group:
            tail = by_id.get(gid)
            tc = (tail or {}).get("clue")
            if tail is not None and gid != lead_id and _other_phrase(counts, group, by_id, gid):
                continue
            if (gid == lead_id or tail is None or not isinstance(tc, dict) or gid in groups.self_clued(h)
                    or not fetcher.has_words(tc.get("text") or "") or groups.is_pointer(tc.get("text"), counted=True)
                    or SEE_OPENING.match(tc.get("text") or "")
                    or tc.get("countFrom") == "grid" or not tc.get("enumeration")
                    or sum(enumeration.counts(tc["enumeration"])) != tail["length"]):
                continue
            h["selfClued"] = [*(h.get("selfClued") or ()), gid]
            done.append((lead_id, gid))
    return done


def mechanical(puzzle, filer=None):
    """(puzzle mended, notes): the repairs above, on a copy, for an archive.org
    filer's file (or any puzzle `filer`, the tool about to write it, names
    so); any other file comes back as it was. The queue writes each
    reading through this (tools/scan_queue.file_puzzle), so a re-read never
    files what the sweep would have mended."""
    if any("number" not in e or "direction" not in e for e in puzzle.get("entries") or ()):
        return puzzle, []  # not a laid-out puzzle (a reading mid-build): nothing to name a light by
    if not (read_by_archive_filer(puzzle) or filer == ARCHIVE_FILER):
        return puzzle, []
    fixed = copy.deepcopy(puzzle)
    notes = []
    before = {entry_id(e): copy.deepcopy(e) for e in fixed["entries"]}
    tails = pointer_tails(fixed)
    if tails:
        notes.append(f"{len(tails)} linked tail(s) set to their pointer: " + ", ".join(sorted(t for t, _ in tails)))
    swaps = prefer_pointers(fixed)
    if swaps:
        notes.append(f"{len(swaps)} linked answer(s) given the pointer that names the head, not a light of its own: "
                     + ", ".join(sorted(f"{h} {p}" for h, p, _ in swaps)))
    selves = self_clue_tails(fixed)
    if selves:
        notes.append(f"{len(selves)} clued tail(s) of a linked answer named in selfClued: " + ", ".join(sorted(t for _, t in selves)))
    marks = mend_clue_marks(fixed)
    if marks:
        notes.append(f"{len(marks)} clue(s) with stray marks or spaces mended")
    # A slip's mend that leaves its clue one the write gate refuses stays unmade (punctuation.unmend_refused).
    texts = mend_clue_text(fixed)
    texts = punctuation.unmend_refused(fixed, before, texts) if texts else texts
    if texts:
        notes.append(f"{len(texts)} clue(s) with a scan's slips mended: " + ", ".join(sorted(texts)))
    breaks = restore_word_breaks(fixed)
    if breaks:
        notes.append(f"{len(breaks)} word-break count(s) restored: "
                     + ", ".join(f"{eid} ({was})->({now})" for eid, was, now in breaks))
    return (fixed, notes) if notes else (puzzle, [])


def misfiled_dates(dated):
    """Which of a series' puzzles are dated against the run of their own numbers?

    `dated` is (number, datetime.date or None) for one series, and the rule it is weighed
    against is that the two climb together: puzzle n+1 is never published before
    puzzle n. So the dates that CAN all be true together are a non-decreasing
    subsequence, and the longest one is the reading that calls fewest files
    liars. Everything outside it is dated against its neighbours.

    Being outside it is not yet evidence of mis-filing — one paper's numbering
    hiccup puts a puzzle a day out — so each candidate is then measured against
    the window its surviving neighbours leave it: the date of the last good
    puzzle below it and the first good one above. Only a date more than
    fetch_puzzle.MISFILED outside that window is reported, which is the same
    month convert() refuses a live page for.

    Returns {number: (stored, earliest, latest)}, the bounds being None where
    there is no neighbour on that side.
    """
    seq = [(n, d) for n, d in sorted(dated) if d is not None]
    if not seq:
        return {}

    # Longest non-decreasing subsequence by date, over numbers in order.
    tails, tail_at, came_from = [], [], [-1] * len(seq)
    for k, (_n, d) in enumerate(seq):
        at = bisect.bisect_right(tails, d)
        if at == len(tails):
            tails.append(d)
            tail_at.append(k)
        else:
            tails[at], tail_at[at] = d, k
        came_from[k] = tail_at[at - 1] if at else -1
    keep, k = set(), tail_at[-1]
    while k != -1:
        keep.add(k)
        k = came_from[k]

    flagged = {}
    for k, (number, stored) in enumerate(seq):
        if k in keep:
            continue
        below = [seq[j][1] for j in keep if j < k]
        above = [seq[j][1] for j in keep if j > k]
        earliest = max(below) if below else None
        latest = min(above) if above else None
        out_by = max((earliest - stored) if earliest is not None else timedelta(0),
                     (stored - latest) if latest is not None else timedelta(0))
        if out_by > fetcher.MISFILED:
            flagged[number] = (stored, earliest, latest)
    return flagged


#: An archive.org FT page url's edition title: "Jul 16 1975, Financial Times, #26722, UK (en)".
FT_EDITION_URL = re.compile(r"/details/([^/]+)/([^/]+)/page/")
FT_EDITION_TITLE = re.compile(r"([A-Z][a-z]{2}) (\d\d?) (\d{4}), Financial Times, #(\d+)")


def ft_edition(url):
    """(item, "<date>_<issue>" edition dir name) of an archive.org FT page
    `url`, or None."""
    import urllib.parse
    m = FT_EDITION_URL.search(url or "")
    t = m and FT_EDITION_TITLE.match(urllib.parse.unquote(m.group(2)))
    if not t:
        return None
    try:
        when = datetime.strptime(f"{t[1]} {t[2]} {t[3]}", "%b %d %Y").date()
    except ValueError:
        return None
    return m.group(1), f"{when.isoformat()}_{t[4]}"


def misdated_ft(rows, listing=lambda item: ()):
    """[(number, stored, fixed, clash, why)] of the FT puzzles `rows`
    ([(number, date, source url)]) whose date clashes: a Sunday (the FT
    printed none), a day another number is dated, or not strictly between
    the dates of the puzzles numbered either side. `fixed` is the day those
    two count to, six issues a week (file_archive_org_puzzles.issue_step),
    when they agree, it is free and its year the stored one's, and the
    edition's issue neighbours (issue_dated over `listing(item)`, its
    item's edition dir names) do not vouch for a stored weekday no other
    number holds (then the number is the misread); else None and `why`
    says what stands in the way. The filer weighs a new title the same way
    (file_archive_org_puzzles.ft_dated)."""
    import file_archive_org_puzzles as archive
    held = {n: d for n, d, _ in rows if d is not None}
    urls = {n: url for n, _, url in rows}
    on_day = {}
    for n, d in held.items():
        on_day.setdefault(d, []).append(n)
    nums = sorted(held)
    out = []
    for k, n in enumerate(nums):
        stored = held[n]
        lo = nums[k - 1] if k else None
        hi = nums[k + 1] if k + 1 < len(nums) else None
        others = [m for m in on_day[stored] if m != n]
        clash = []
        if stored.weekday() == 6:
            clash.append("a Sunday")
        if others:
            clash.append(f"No {others[0]}'s day")
        if lo is not None and held[lo] >= stored or hi is not None and held[hi] <= stored:
            clash.append("out of order with " + " and ".join(
                f"No {m} on {held[m]}" for m in (lo, hi) if m is not None))
        if not clash:
            continue
        counted = {archive.issue_step(held[m], n - m) for m in (lo, hi) if m is not None}
        edition = ft_edition(urls.get(n))
        issue = edition and archive.issue_dated(edition[1], date_of(edition[1]), listing(edition[0]))
        fixed, why = None, ""
        if lo is None or hi is None or len(counted) != 1:
            why = "its numbered neighbours do not count to one day"
        elif (day_ := counted.pop()) == stored:
            why = "its numbered neighbours count to its day: the other number there is the misdated one"
        elif day_.weekday() == 6 or on_day.get(day_) or day_.year != stored.year:
            why = f"its numbered neighbours count to {day_}, {'a Sunday' if day_.weekday() == 6 else 'taken' if on_day.get(day_) else 'another year'}"
        elif issue and issue[2] and issue[0] == stored and stored.weekday() != 6 and not others:
            why = f"its edition's issue neighbours vouch for {stored}: the number may be the misread"
        else:
            fixed = day_
        out.append((n, stored, fixed, "; ".join(clash), why))
    return out


def date_of(name):
    """The date of a "<date>_<issue>" edition dir name."""
    from datetime import date
    return date.fromisoformat(name[:10])


def repair_ft_dates(apply_it=False):
    """misdated_ft over every ftcryptic file, the archive.org edition cache's
    listings weighing each edition's issue; each `fixed` one is written
    with its new date when `apply_it`."""
    import file_archive_org_puzzles as archive
    rows, paths = [], {}
    for path in fetcher.puzzle_files():
        series, number = series_meta.parse_id(path.stem)
        if series != "ftcryptic":
            continue
        puzzle = fetcher.read_puzzle_file(path)
        rows.append((number, series_meta.puzzle_day(puzzle), (puzzle.get("source") or {}).get("url")))
        paths[number] = path
    found = misdated_ft(rows, lambda item: archive.dir_cache.listed(archive.CACHE / item))
    for n, _stored, fixed, _clash, _why in found:
        if fixed and apply_it:
            puzzle = fetcher.read_puzzle_file(paths[n])
            puzzle["date"] = fixed.isoformat()
            fetcher.write_puzzle_file(paths[n], puzzle)
    return found


def day(when):
    """A datetime.date as a readable day, for the report."""
    return "—" if when is None else when.isoformat()


def in_range(number, args):
    return ((args.start is None or number >= args.start)
            and (args.end is None or number <= args.end))


# Link words misfiled as letterless wordplay leaves. linkWords is derived (the
# clue words no span covers), so the repair is to take the leaf out of the tree.
PAD_NOTE = re.compile(r"^(?:the extra word, )?(?:surface padding|joins the|a joining word|joining word)",
                      re.I)
# A note that gives the leaf another job: a letter it supplies, a preamble
# rule, a cross-reference, an Azed meaning, a reference back.
PAD_BAD = re.compile(r"letter|preamble|theme|cross-ref|meaning|definition|indicator|superfluous"
                     r"|spare|refer|stands for|hidden|split|halves|removed", re.I)
LINK_WORDS = {"and", "with", "a", "an", "the", "on", "in", "to", "at", "of", "for", "by", "from",
              "is", "be", "as", "so", "or", "but", "then", "while", "when", "that", "which"}
PRONOUNS = {"it", "this", "he", "she", "they", "them", "her", "him", "his", "its", "their", "these",
            "those", "there's", "'ll"}
SKIPPED = collections.Counter()  # why a candidate was left alone, for the report


# A link word whose note says only what it does between the pieces: "joins the two
# sets of letters", "places the first piece before the second", "simply joins the
# pieces", "link joining rook to crow", "on places the betting term before the blow".
JOIN_NOTE = re.compile(r"^(?:\w+ )?(?:simply |just )?(?:joins?\b|joining\b|places?\b|placement\b|puts\b"
                       r"|link\b|surface link\b|a link\b)", re.I)
# What a joining note must not say: the leaf stands for letters that are taken out,
# a theme, a cross-reference, a meaning. "letters" alone is fine ("joins the two sets
# of letters"); the evaluator then confirms the answer survives the move.
JOIN_BAD = re.compile(r"preamble|theme|cross-ref|meaning|definition|indicator|superfluous|spare"
                      r"|refer|stands for|hidden|split|removed|\bout\b|\bremove", re.I)
# Words a setter uses to join pieces, beyond LINK_WORDS (wordplay.CONNECTIVE_WORDS in the validator).
JOIN_WORDS = LINK_WORDS | {"has", "having", "giving", "making", "gets", "get", "gives", "makes", "makes",
                           "after", "before", "next", "beside", "plus", "next to", "alongside", "over",
                           "under", "above", "below", "against", "into", "upon", "round", "about",
                           "puts", "put", "see", "seeing", "bearing", "taking", "takes", "holding"}
# "gives no letters", "adds no letters" say the leaf is padding; the bare word "letter"
# in PAD_BAD is what catches a leaf that supplies or loses one.
NO_LETTERS = re.compile(r"\b(?:gives?|adds?|supplies|has|contributes|giving|adding|with)\s+no\s+letters?\b", re.I)


def _padding_kind(leaf):
    """None when the leaf is not a candidate; 'ok' when it is a link word;
    otherwise the reason it is skipped."""
    if "op" in leaf or not leaf.get("unchecked") or not leaf.get("words") or leaf.get("gives"):
        return None
    words, note = leaf["words"].strip().lower(), leaf.get("note") or ""
    padded = bool(PAD_NOTE.match(note))
    joins = words in JOIN_WORDS and bool(JOIN_NOTE.match(note))
    if not padded and not joins and not (note == "" and words in LINK_WORDS):
        return "other note or word, not clearly padding"
    if joins:
        if JOIN_BAD.search(note):
            return "note gives it another job"
    elif PAD_BAD.search(NO_LETTERS.sub("", note)):
        return "note gives it another job"
    if words in PRONOUNS:
        return "pronoun, may refer back"
    if len(words.split()) > 4:
        return "long phrase, may be wordplay"
    if re.search(r"\d|\bacross\b|\bdown\b", words):
        return "placeholder or cross-reference"
    return "ok"


def unpad_charades(entry, puzzle):
    """Take padding leaves out of the charades of one entry's wordplay. Returns
    the words removed. Only a leaf the tree can lose without changing the
    answer: the tree is evaluated before and after, and the change is dropped
    if it differs."""
    ann = entry.get("annotation") or {}
    tree = ann.get("wordplay")
    if not isinstance(tree, dict):
        return []
    work = copy.deepcopy(tree)
    removed = []

    def go(node):
        dropped = False
        if node.get("op") == "charade":
            parts = node.get("parts") or []
            kinds = [_padding_kind(p) if isinstance(p, dict) else None for p in parts]
            keep = [p for p, k in zip(parts, kinds) if k != "ok"]
            SKIPPED.update(k for k in kinds if k and k != "ok")
            # A charade of one piece with nothing else of its own is that piece.
            # One with fields of its own, or whose piece is a bare leaf (the
            # validator then wants singleLeaf) or an unchecked step (arity),
            # needs a rewrite, not code: the leaf stays where it is.
            if len(keep) < len(parts) and len(keep) == 1 \
                    and (set(node) > {"op", "parts"} or "op" not in keep[0] or keep[0].get("unchecked")):
                SKIPPED["removal would leave a one-piece charade needing a rewrite"] += 1
            elif len(keep) < len(parts) and keep:
                removed.extend(p["words"] for p, k in zip(parts, kinds) if k == "ok")
                dropped = True
                node["parts"] = keep
        for i, p in enumerate(node.get("parts") or []):
            if isinstance(p, dict):
                node["parts"][i] = go(p)
        if dropped and len(node["parts"]) == 1:
            return node["parts"][0]
        return node

    work = go(work)
    if not removed:
        return []
    # Padding that is most of the clue is a themed or odd clue, not link words.
    clue_words = len((entry.get("clue") or {}).get("text", "").split())
    if len(removed) > 2 or sum(len(w.split()) for w in removed) * 2 > clue_words:
        SKIPPED["padding is most of the clue"] += len(removed)
        return []
    import annotation
    try:
        was = annotation.view(copy.deepcopy(ann), entry, puzzle)["answer"]
        now_ann = dict(ann, wordplay=work)
        now = annotation.view(now_ann, entry, puzzle)["answer"]
    except Exception:
        SKIPPED["tree no longer evaluates"] += len(removed)
        return []
    if was != now:
        SKIPPED["tree no longer evaluates"] += len(removed)
        return []
    ann["wordplay"] = work
    return removed


def repair(path, puzzle, apply_it, padding_only=False, learned=False, mends=False):
    """Repair one file. Returns the one-line report, or None if it was clean."""
    before = json.dumps(puzzle, sort_keys=True, ensure_ascii=False)
    fixed = copy.deepcopy(puzzle)

    notes = []
    if mends:
        # The full clue_repair.mend_text (less EXCLUDED_MENDS) on clue text alone,
        # on an archive.org filer's file: the rules written since the file was.
        if not read_by_archive_filer(fixed):
            return None
        if any("number" not in e or "direction" not in e for e in fixed.get("entries") or ()):
            return None
        found = []
        texts = mend_clue_text(fixed, skip=EXCLUDED_MENDS | ONLY_SKIP, log=found)
        if not texts:
            return None
        # A clue with a hand annotation moves its quoted phrases with the words
        # (enumeration.rewrite_entry); one whose phrase no longer sits in the new
        # text would lose its hand-made link, so that file is left as it is.
        for e in fixed["entries"]:
            note = e.get("annotation")
            if entry_id(e) in texts and isinstance(note, dict):
                for holder, key in enumeration._quoted_strings(e):
                    if holder[key] not in texts[entry_id(e)]:
                        return f"{path.stem}: left alone, annotation of {entry_id(e)} would lose its phrase {holder[key]!r}"
        MEND_LOG.extend(found)
        line = f"{path.stem}: {len(texts)} clue(s) mended: " + ", ".join(sorted(texts))
        if apply_it:
            import puzzle_integrity
            try:
                fetcher.write_puzzle_file(path, fixed)
            except puzzle_integrity.RefusedWrite as refused:
                return f"{path.stem}: left alone, the write was refused: {refused}"
        return line
    if learned:
        # Only the mends learned from the rereads (clue_repair.learned_mends), on
        # an archive.org filer's file: what a reread of the same file would
        # otherwise do by hand. No other repair, nor an older text rule.
        if not read_by_archive_filer(fixed):
            return None
        texts = mend_clue_text(fixed, learned_only=True)
        if not texts:
            return None
        line = f"{path.stem}: {len(texts)} clue(s) with a learned mend: " + ", ".join(sorted(texts))
        if apply_it:
            import puzzle_integrity
            try:
                fetcher.write_puzzle_file(path, fixed)
            except puzzle_integrity.RefusedWrite as refused:
                # A defect the mend did not make and cannot mend: the file stays as it is.
                return f"{path.stem}: left alone, the write was refused: {refused}"
        return line
    if padding_only:
        unpadded = [(entry_id(e), w) for e in fixed["entries"] for w in unpad_charades(e, fixed)]
        if not unpadded:
            return None
        if apply_it:
            fetcher.write_puzzle_file(path, fixed)
        return f"{path.stem}: link words taken out of the wordplay: " \
               + ", ".join(f"{eid} {w!r}" for eid, w in unpadded)
    letters = normalise_solutions(fixed)
    if letters:
        notes.append(f"{len(letters)} solution(s) normalised: "
                     + ", ".join(f"{was}→{now}" for _id, was, now in letters))
    masked = unmask_solutions(fixed)
    if masked:
        notes.append(f"masked ({', '.join(f'{eid} {sol}' for eid, sol in masked)})"
                     f" — all {len(fixed['entries'])} entries stored unsolved")
    # The group rules reason over every member's claim; the file keeps the
    # group on the leader alone. See tools/groups.py.
    kept = groups.off_start(fixed["entries"])
    groups.spread(fixed["entries"])
    broken = dissolve(fixed)
    if broken:
        notes.append(f"{len(broken)} false cross-reference(s) dissolved: "
                     + ", ".join(" + ".join(g) for g in broken))

    rebuilt = rebuild(fixed)
    if rebuilt:
        notes.append(f"{len(rebuilt)} linked answer(s) reassembled: "
                     + ", ".join(" + ".join(g) for g in rebuilt))
    groups.collapse(fixed["entries"], kept)

    unpadded = [(entry_id(e), w) for e in fixed["entries"] for w in unpad_charades(e, fixed)]
    if unpadded:
        notes.append("link words filed as wordplay leaves taken out: "
                     + ", ".join(f"{eid} {w!r}" for eid, w in unpadded))

    fixed, archive_notes = mechanical(fixed)
    notes += archive_notes

    if json.dumps(fixed, sort_keys=True, ensure_ascii=False) == before:
        return None
    if apply_it:
        # No generator argument: write_puzzle_file keeps the acquirer the file
        # already names, and a repair is not an acquisition.
        fetcher.write_puzzle_file(path, fixed)
    return f"{path.stem}: " + "; ".join(notes)


def git_out(*args):
    """The stdout of a git command run in the repo, or "" when it fails."""
    done = subprocess.run(["git", "-C", str(fetcher.ROOT), *args], capture_output=True, text=True)
    return done.stdout if done.returncode == 0 else ""


def spoiled_commits(since, ref="origin/master"):
    """{puzzle id: [parent-side shas, newest first]} for each puzzle an
    "Update" commit on `ref` since `since` rewrote ("Update times-N", or a
    batched "Update N puzzles" naming its files)."""
    touched = {}
    log = git_out("log", f"--since={since}", "--format=@%H", "--name-only", "--grep=^Update ", ref)
    sha = None
    for line in log.splitlines():
        if line.startswith("@"):
            sha = line[1:]
        elif line.endswith(".json") and sha and Path(line).stem.startswith("times-"):
            touched.setdefault(Path(line).stem, []).append((sha, line))
    return touched


def repair_spoiled_clues(since="2026-10-20", apply_it=False, ref="origin/master"):
    """[(id, light, was, now)] for each clue a reread of a times puzzle
    spoiled with the neighbouring print's words and this restores. For each
    puzzle an "Update times-" commit since `since` rewrote, each commit's
    parent copy is the held file and the current file the reading:
    file_archive_org_puzzles.keep_held_clues takes back each held clue the
    new text does not corrects() (a restored "a" or "and" does, so stays).
    Answers and all else stay the current file's. Only the touched puzzles
    are loaded."""
    import file_archive_org_puzzles as archive
    restored = []
    for pid, commits in sorted(spoiled_commits(since, ref).items()):
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        puzzle = fetcher.read_puzzle_file(path)
        done = set()
        for sha, rel in commits:
            try:
                old = json.loads(git_out("show", f"{sha}^:{rel}"))
            except ValueError:
                continue
            # keep_held_clues also takes back a held clue the reread fixed
            # ("enter tained"), so only the lights the reread grew words in
            # are taken from its copy.
            kept = copy.deepcopy(puzzle)
            lost = {entry_id(e): e for e in kept["entries"]}
            for lid in archive.keep_held_clues(kept, old):
                e = next(e for e in puzzle["entries"] if entry_id(e) == lid)
                was, now = (e.get("clue") or {}).get("text") or "", lost[lid]["clue"]["text"]
                if lid in done or not grown(now, was):
                    continue
                done.add(lid)
                e["clue"] = lost[lid]["clue"]
                if "annotation" in lost[lid]:
                    e["annotation"] = lost[lid]["annotation"]
                restored.append((pid, lid, was, now))
        if done and apply_it:
            fetcher.write_puzzle_file(path, puzzle)
    return restored


def repair_regressed_clues(since="5 days ago", apply_it=False, ref="origin/master"):
    """[(id, light, was, now)] for each clue a reread of a times puzzle made
    worse and this restores from git history. Each "Update" commit on `ref`
    since `since` is compared clue by clue with its parent: where
    file_archive_org_puzzles.regressed says the new words lost the held
    ones' print (a lexicon word turned non-word, a word cut at its edge,
    "1st Earl" to "st Earl") and the file still reads the commit's words,
    the parent's clue (and annotation) comes back. Oldest commit first, so
    a chain of rereads ends on the last good words. Nothing else in the
    file changes; with `apply_it` False nothing is written."""
    import file_archive_org_puzzles as archive
    restored = []
    for pid, commits in sorted(spoiled_commits(since, ref).items()):
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        puzzle = fetcher.read_puzzle_file(path)
        now_by = {entry_id(e): e for e in puzzle["entries"]}
        changed = False
        for sha, rel in reversed(commits):
            try:
                before = json.loads(git_out("show", f"{sha}^:{rel}"))
                after = json.loads(git_out("show", f"{sha}:{rel}"))
            except ValueError:
                continue
            was_by = {entry_id(e): e for e in before["entries"]}
            for e in after["entries"]:
                lid = entry_id(e)
                h, cur = was_by.get(lid), now_by.get(lid)
                held, new = ((h or {}).get("clue") or {}), (e.get("clue") or {})
                if cur is None or not (held.get("text") or "").strip() or held.get("text") == new.get("text") \
                        or (cur.get("clue") or {}).get("text") != new.get("text") \
                        or held.get("enumeration") != new.get("enumeration") \
                        or not archive.regressed(held["text"], new.get("text") or "", new.get("asPrinted") or ()):
                    continue
                restored.append((pid, lid, new.get("text"), held["text"]))
                cur["clue"] = held
                if h.get("annotation"):
                    cur["annotation"] = h["annotation"]
                changed = True
        if changed and apply_it:
            fetcher.write_puzzle_file(path, puzzle)
    return restored


def repair_lost_breaks(since="2026-10-21", apply_it=False, ref="origin/master"):
    """[(id, light, was, now)] (counts) for each clue whose count a reread of a
    times puzzle slipped and this restores from git history: each "Update"
    commit on `ref` since `since` is compared clue by clue with its parent,
    and where file_archive_org_puzzles.count_slipped says the new count
    traded word breaks the answer bears out for other breaks ("2,3,2,3,2"
    over ONTHEUPANDUP to "5,7", a neighbour's count) or is the grid's
    length over a held count with breaks, the words stand and the file
    still holds the commit's count, the parent's count and its marks come
    back. A lone count read off the print ("5,2" to "7") stays: it is the
    print's. Nothing else in the file changes; with `apply_it` False
    nothing is written."""
    import file_archive_org_puzzles as archive
    restored = []
    for pid, commits in sorted(spoiled_commits(since, ref).items()):
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        puzzle = fetcher.read_puzzle_file(path)
        now_by = {entry_id(e): e for e in puzzle["entries"]}
        changed = False
        for sha, rel in reversed(commits):
            try:
                before = json.loads(git_out("show", f"{sha}^:{rel}"))
                after = json.loads(git_out("show", f"{sha}:{rel}"))
            except ValueError:
                continue
            was_by = {entry_id(e): e for e in before["entries"]}
            for e in after["entries"]:
                lid = entry_id(e)
                h, cur = was_by.get(lid), now_by.get(lid)
                held, new = ((h or {}).get("clue") or {}), (e.get("clue") or {})
                if cur is None or not held.get("enumeration") or held.get("text") != new.get("text") \
                        or held.get("enumeration") == new.get("enumeration") \
                        or (cur.get("clue") or {}).get("enumeration") != new.get("enumeration") \
                        or not archive.count_slipped(held, new, cur.get("solution") or (h or {}).get("solution")):
                    continue
                restored.append((pid, lid, new.get("enumeration"), held["enumeration"]))
                cur["clue"] = archive.held_count(cur["clue"], held)
                changed = True
        if changed and apply_it:
            fetcher.write_puzzle_file(path, puzzle)
    return restored


#: Answers-only rereads dropped every held answer they did not read again from here to 10-25
#: (file_archive_org_puzzles.decide: 312 Times files, 986 answers; times-7522 all 26).
LOST_ANSWERS_SINCE = "2026-10-22"


def repair_lost_answers(since=LOST_ANSWERS_SINCE, apply_it=False, ref="origin/master"):
    """([(id, light, answer, sha)] restored, [(id, light, answer, why)] left) for each Times answer
    an "Update" commit on `ref` since `since` blanked and this takes back from git history. A light
    is restored when the last commit to change it was such an "Update" blanking it (no later
    reread, repair or hand edit settled it otherwise), the current file leaves it blank, the old
    answer fills its light and fits every letter crossing it in the current file (and every other
    answer restored), and no misread rule names it (misread_word; MISREAD_NAMES). Its annotation
    comes back with it. Nothing else changes; with `apply_it` False nothing is written."""
    import file_archive_org_puzzles as archive
    named = {(p, lid) for p, lid, _w in MISREAD_NAMES}
    restored, left = [], []
    # Every commit since `since` touching a Times file, one log pass; blobs through one cat-file.
    touched, sha, subject = {}, None, ""
    for line in git_out("log", f"--since={since}", "--format=@%H %s", "--name-only", ref, "--", "puzzles/times").splitlines():
        if line.startswith("@"):
            sha, _, subject = line[1:].partition(" ")
        elif line.endswith(".json") and sha:
            touched.setdefault(line, []).append((sha, subject))
    cat = subprocess.Popen(["git", "-C", str(fetcher.ROOT), "cat-file", "--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    def entries(spec):
        cat.stdin.write((spec + "\n").encode())
        cat.stdin.flush()
        head = cat.stdout.readline().split()
        if len(head) < 3 or head[1] == b"missing":
            return {}
        data = cat.stdout.read(int(head[2]))
        cat.stdout.read(1)
        try:
            return {entry_id(e): e for e in json.loads(data)["entries"]}
        except (ValueError, KeyError):
            return {}
    for rel, log in sorted(touched.items()):
        pid = Path(rel).stem
        if not pid.startswith("times-") or not any(s.startswith("Update") for _h, s in log):
            continue
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        last = {}  # light: (sha, subject, entry before, entry after) of the newest commit changing its answer
        before = entries(f"{log[-1][0]}^:{rel}")
        for sha, subject in reversed(log):
            after = entries(f"{sha}:{rel}")
            for lid in set(before) | set(after):
                was, now = (before.get(lid) or {}).get("solution"), (after.get(lid) or {}).get("solution")
                if (was or None) != (now or None):
                    last[lid] = (sha, subject, before.get(lid) or {}, now)
            before = after
        puzzle = fetcher.read_puzzle_file(path)
        if "blog" in (puzzle.get("solutions") or {}):
            continue
        letters = {rc: ch for e in puzzle["entries"] if e.get("solution") for rc, ch in zip(cells(e), e["solution"])}
        changed = False
        for e in puzzle["entries"]:
            lid = entry_id(e)
            sha, subject, held, now = last.get(lid) or (None, "", {}, None)
            word = held.get("solution")
            if not subject.startswith("Update") or not word or now or e.get("solution"):
                continue
            why = ("its light's length" if len(word) != e["length"]
                   else "named a misread" if (pid, lid) in named
                   or archive.misread_word(word, (e.get("clue") or {}).get("enumeration"))
                   else "a crossing letter" if any(letters.get(rc, ch) != ch for rc, ch in zip(cells(e), word)) else None)
            if why:
                left.append((pid, lid, word, why))
                continue
            e["solution"] = word
            if held.get("annotation") and not e.get("annotation"):
                e["annotation"] = held["annotation"]
            letters.update(zip(cells(e), word))
            restored.append((pid, lid, word, sha[:11]))
            changed = True
        if changed and apply_it:
            fetcher.write_puzzle_file(path, puzzle)
    cat.stdin.close()
    cat.wait()
    return restored, left


#: (puzzle id, light, answer filed) for Times answers a solution-grid read filed since the
#: classifier's 50-to-1 decode (2026-10-22) that are a surname cmudict alone lists, misread
#: off a word one or two letters away (TROEGER for TRIGGER, the case trove_solution_ocr.name_only
#: now stops): each was judged against its clue, of the 437 such answers filed then (the rest
#: names the clue bears out: NORGE, SCHEER, COSIMA).
MISREAD_NAMES = (
    ("times-4666", "4-down", "BOAN"), ("times-4747", "24-down", "LEONI"), ("times-5136", "1-across", "CALES"),
    ("times-5640", "21-down", "BARTLE"), ("times-5771", "22-down", "BRESSER"), ("times-6453", "3-down", "BASWELL"),
    ("times-6849", "13-across", "BUCHE"), ("times-14430", "6-down", "BUCHE"),
    ("times-9443", "5-down", "UNDERTHETAGLE"), ("times-11756", "10-across", "ARANA"),
    ("times-12814", "26-across", "ARANA"), ("times-10958", "26-down", "BEEL"), ("times-11020", "13-across", "FLAD"),
    ("times-11770", "9-across", "PINEDO"), ("times-12325", "13-across", "GAUDET"), ("times-13353", "25-across", "BEALS"),
    ("times-13595", "20-down", "FRISKE"), ("times-13817", "1-across", "MASTERCABO"), ("times-14160", "4-down", "GARR"),
    ("times-14336", "20-down", "BESSERT"), ("times-14780", "24-down", "HORD"), ("times-14999", "16-across", "ALDA"),
    ("times-16123", "25-down", "TONIA"), ("times-16577", "23-across", "HAGE"), ("times-16627", "10-across", "RABEL"),
    ("times-16997", "22-down", "RISA"), ("times-22232", "28-across", "STAI"), ("times-5671", "4-down", "ELSTON"),
    ("times-10098", "27-across", "ASBRIDGE"), ("times-22707", "9-across", "ORMAND"),
)


def repair_misread_names(apply_it=False, rows=MISREAD_NAMES):
    """[(id, light, answer)] for each of `rows` whose file still holds that answer: the answer is
    blanked (a light left for a reread to fill, not a wrong word). Nothing else in the file
    changes; with `apply_it` False nothing is written."""
    blanked = []
    by_pid = {}
    for pid, lid, word in rows:
        by_pid.setdefault(pid, []).append((lid, word))
    for pid, lights in sorted(by_pid.items()):
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        puzzle = fetcher.read_puzzle_file(path)
        changed = False
        for e in puzzle["entries"]:
            for lid, word in lights:
                if entry_id(e) == lid and e.get("solution") == word and lid not in (puzzle.get("solutions") or {}).get("hand", ()):
                    e["solution"] = None
                    blanked.append((pid, lid, word))
                    changed = True
        if changed and apply_it:
            fetcher.write_puzzle_file(path, puzzle)
    return blanked


def foreign_links(cache=None):
    """({times id: {light: {word: source}}}, {times id: {light: {word}}}): the answers each Times
    verdict of every ledger line (not only each edition's last) read off another paper's solution
    grid - a Guardian, FT or Telegraph page whose heading bore the Times number (sister_solutions
    linked every filed.jsonl row as the Times's before 10-25) - and those its Times-linked grid
    readings give. A foreign answer is one at the same light of the verdict's "answered", of the
    cached reading of that page (CROPS/solution_reads/<dir>_<number>.json; read again since, it
    may give other lights), or one the first commit after a verdict that wrote answers gave the
    file (filed_at: times-6003 was filed 5 minutes after its FT-linked read, all 7 answers the FT's)."""
    import os
    import file_archive_org_puzzles as archive
    cache = Path(cache or archive.CACHE)
    items = sorted(p.name for p in cache.iterdir() if p.is_dir())
    where, years = {}, set()

    def item_of(name):
        """The items holding edition dir `name`, Times ones first: each year's items listed once."""
        if name.startswith("per_"):  # a 1930s Times item holds one edition, named as it is
            return [name]
        year = name[:4]
        if year not in years:
            years.add(year)
            for i in items:
                if year in i and not i.startswith("per_"):
                    for e in os.listdir(cache / i):
                        where.setdefault(e, []).append(i)
        return sorted(where.get(name, ()), key=lambda i: archive.paper_of(cache / i / name).series != "times")

    def reading(name, number):
        try:
            return json.loads((archive.CROPS / "solution_reads" / f"{name}_{number}.json").read_text())["answers"] or {}
        except (OSError, ValueError, KeyError):
            return {}

    foreign, times, filings = {}, {}, {}
    for paper in (archive.GALE, archive.TIMES):
        path = archive.ledger_of(cache, paper)
        if not path.exists():
            continue
        with open(path, encoding="utf-8") as f:
            for line in f:
                if "solutionFrom" not in line or '"times-' not in line:
                    continue
                try:
                    row = json.loads(line)
                except ValueError:
                    continue
                for v in row.get("verdicts", ()):
                    pid, src = str(v.get("id") or ""), v.get("solutionFrom")
                    if not pid.startswith("times-") or not src or not v.get("number"):
                        continue
                    name = src.rsplit(" leaf ", 1)[0]
                    have = item_of(name)
                    if not have:
                        continue
                    read = reading(name, v["number"])
                    if archive.paper_of(cache / have[0] / name).series == "times":
                        for lid, word in read.items():
                            if word:
                                times.setdefault(pid, {}).setdefault(lid, set()).add(word)
                        continue
                    src = f"{have[0]}/{name}"
                    got = foreign.setdefault(pid, {})
                    for lid, word in [*((v.get("answered") or {}).items()), *read.items()]:
                        if word:
                            got.setdefault(lid, {}).setdefault(word, src)
                    if v.get("wrote") and v.get("answers") and row.get("readAt"):
                        filings.setdefault(pid, []).append((row["readAt"], src))
    for pid, reads in filings.items():
        path = puzzle_paths.find(pid)
        rel = path and Path(path).resolve().relative_to(fetcher.ROOT.resolve()).as_posix()
        for at, src in reads:
            for lid, word in filed_at(rel, at).items():
                foreign[pid].setdefault(lid, {}).setdefault(word, src)
    return foreign, times


def filed_at(rel, at):
    """{light: answer} the first commit after ISO time `at` touching repo file `rel` gave it (an
    answer it holds that its parent did not hold there): the answers a read of `at` filed."""
    if not rel:
        return {}
    sha = (git_out("log", f"--since={at}", "--reverse", "--format=%H", "--", rel).split() or [""])[0]
    if not sha:
        return {}
    try:
        after = json.loads(git_out("show", f"{sha}:{rel}") or "{}")
        before = json.loads(git_out("show", f"{sha}^:{rel}") or "{}")
    except ValueError:
        return {}
    was = {entry_id(e): e.get("solution") for e in before.get("entries") or ()}
    return {entry_id(e): e["solution"] for e in after.get("entries") or ()
            if e.get("solution") and was.get(entry_id(e)) != e["solution"]}


def repair_foreign_grids(apply_it=False, links=None):
    """[(id, light, answer, foreign page)] for each Times answer held that another paper's solution
    grid gave (foreign_links): the answer is blanked, unless a Times-linked grid reading or the
    file's blog write-up gives the same word there. The edition's verdict then names a page that no
    longer links it ("solution moved"), so it is read again off the Times's own grid. With
    `apply_it` False nothing is written."""
    foreign, times = links or foreign_links()
    blanked = []
    for pid in sorted(foreign, key=lambda i: int(i.split("-")[1])):
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        puzzle = fetcher.read_puzzle_file(path)
        blog = (puzzle.get("solutions") or {}).get("blog") or {}
        changed = False
        for e in puzzle.get("entries") or ():
            lid, word = entry_id(e), e.get("solution")
            src = foreign[pid].get(lid, {}).get(word) if word else None
            if not src or word in times.get(pid, {}).get(lid, ()) or blog or lid in (puzzle.get("solutions") or {}).get("hand", ()):
                continue
            e["solution"] = None
            blanked.append((pid, lid, word, src))
            changed = True
        if changed and apply_it:
            fetcher.write_puzzle_file(path, puzzle)
    return blanked


#: The day from which repair_uncrossed looks at the answers filed to Times files: 8,564's BATES for
#: PATES ("They're made of paste") was filed 10-18.
UNCROSSED_SINCE = "2026-10-18"
#: How many days after a puzzle's own date its solution grid's crop may be dated (the host edition).
CROP_DAYS = 14


def answered_since(since=UNCROSSED_SINCE, ref="HEAD"):
    """{puzzle id: {light: answer}} of the Times answers `ref`'s files hold that the last commit
    before `since` did not (a file new since then gives every answer it holds)."""
    base = git_out("rev-list", "-1", f"--before={since}T00:00", ref).strip()
    if not base:
        return {}
    got = {}
    for rel in git_out("diff", "--name-only", base, ref, "--", "puzzles/times").split():
        if not rel.endswith(".json") or not (fetcher.ROOT / rel).exists():
            continue
        now = json.loads((fetcher.ROOT / rel).read_text())
        try:
            was = json.loads(git_out("show", f"{base}:{rel}") or "{}")
        except ValueError:
            was = {}
        held = {entry_id(e): e.get("solution") for e in was.get("entries") or ()}
        new = {entry_id(e): e["solution"] for e in now.get("entries") or ()
               if e.get("solution") and not held.get(entry_id(e))}
        if new:
            got[Path(rel).stem] = new
    return got


def grid_crops(root=None):
    """{puzzle number: [(date, path)]} of the solution grid crops file_archive_org_puzzles.read_solution
    leaves (CROPS/solutions/<edition>_<number>.png)."""
    import file_archive_org_puzzles as archive
    by = {}
    for p in Path(root or archive.CROPS / "solutions").glob("*.png"):
        num = p.stem.rsplit("_", 1)[-1]
        try:
            day = datetime.strptime(p.stem[:10], "%Y-%m-%d").date()
        except ValueError:
            continue
        if num.isdigit():
            by.setdefault(int(num), []).append((day, p))
    return by


def grid_crop(puzzle, crops):
    """The earliest crop of `crops` (grid_crops) for `puzzle`'s number dated from its own date
    to CROP_DAYS after, or None."""
    try:
        day = datetime.strptime(puzzle.get("date") or "", "%Y-%m-%d").date()
    except ValueError:
        return None
    near = sorted(c for c in crops.get(puzzle.get("number"), ()) if 0 <= (c[0] - day).days <= CROP_DAYS)
    return near[0][1] if near else None


def misread_alternative(word, lone):
    """Whether one letter's change at a lone cell (`lone`: the letters' indices) of `word` makes a
    listed word: a misread there has a word to have been (BATES for PATES)."""
    import trove_solution_ocr as tso
    return any(i in lone for i, _ in tso.one_change(word.upper()))


def uncrossed_suspects(puzzle, lights=None):
    """{light: [lone letter indices]} of `puzzle`'s answers (those of `lights`, all by default)
    file_archive_org_puzzles.uncrossed leaves out, short of the classifier's reading of its cells,
    where a misread_alternative lies. The rest it leaves out (a word no change at its lone letters
    makes another listed word) are not looked at: their crop's classifier read costs ~5 s a puzzle."""
    import file_archive_org_puzzles as archive
    import trove_solution_ocr as tso
    es = puzzle.get("entries") or ()
    answers = {entry_id(e): e["solution"] for e in es if e.get("solution")}
    if not answers:
        return {}
    grid = tso.puzzle_grid(puzzle)
    enums = {(e["number"], e["direction"]): (e.get("clue") or {}).get("enumeration") for e in es}
    lts = tso.lights(grid)
    on = {}
    for (n, dr), cells in lts.items():
        for rc in cells:
            on.setdefault(rc, []).append(f"{n}-{dr}")
    out = {}
    for k in sorted(archive.uncrossed(answers, grid, enums)):
        if lights is not None and k not in lights:
            continue
        idx = [i for i, _, _ in archive.lone_cells(k, lts, on, answers)]
        if misread_alternative(answers[k], idx):
            out[k] = idx
    return out


#: grid_crops() for the workers of uncrossed_reads (forked: read once, not sent with each puzzle).
_CROPS = {}


def crop_probs(crop, grid):
    """trove_solution_ocr.cell_probs of `crop` for `grid`, kept under CROPS/cell_probs by the crop's
    size and time and the grid, so a dry run's reads serve the --apply that follows."""
    import hashlib
    import numpy as np
    import file_archive_org_puzzles as archive
    import trove_solution_ocr as tso
    st = Path(crop).stat()
    key = hashlib.sha256(json.dumps([str(crop), st.st_size, st.st_mtime_ns, ["".join(r) for r in grid]]).encode()).hexdigest()[:20]
    kept = archive.CROPS / "cell_probs" / f"{key}.npz"
    if kept.exists():
        with np.load(kept) as z:
            return None if not len(z["cells"]) else {tuple(int(v) for v in rc): p for rc, p in zip(z["cells"], z["p"])}
    probs = tso.cell_probs(crop, grid)
    kept.parent.mkdir(parents=True, exist_ok=True)
    cells = sorted(probs or ())
    tmp = kept.with_suffix(".part.npz")
    np.savez(tmp, cells=np.array(cells, dtype=np.int16).reshape(-1, 2),
             p=np.array([probs[rc] for rc in cells], dtype=np.float32).reshape(-1, 26))
    tmp.replace(kept)
    return probs


def _uncrossed_one(item):
    """(id, [(light, answer, lowest lone-cell probability or None: no crop read, rival)]) of one
    puzzle's uncrossed_suspects, `rival` the listed word the classifier reads its lone letters as
    (file_archive_org_puzzles.misread_rival), None where it stands."""
    pid, lights = item
    import file_archive_org_puzzles as archive
    import trove_solution_ocr as tso
    path = puzzle_paths.find(pid)
    if path is None:
        return pid, []
    puzzle = fetcher.read_puzzle_file(path)
    # A blog's write-up keys the file (merge_answers' _fill_writeup_blanks): its answers a person typed.
    if (puzzle.get("source") or {}).get("acquiredBy") != archive.TOOL or "blog" in (puzzle.get("solutions") or {}):
        return pid, []
    sus = uncrossed_suspects(puzzle, lights)
    if not sus:
        return pid, []
    grid = tso.puzzle_grid(puzzle)
    crop = grid_crop(puzzle, _CROPS)
    probs = crop_probs(crop, grid) if crop else None
    es = puzzle["entries"]
    answers = {entry_id(e): e["solution"] for e in es if e.get("solution")}
    lts = tso.lights(grid)
    on = {}
    for (n, dr), cells in lts.items():
        for rc in cells:
            on.setdefault(rc, []).append(f"{n}-{dr}")
    got = []
    for k in sus:
        lone = archive.lone_cells(k, lts, on, answers)
        low = None if not probs else round(min((float(probs[rc][tso.AZ.index(ch)]) if rc in probs and ch in tso.AZ
                                                else 0.0 for _, rc, ch in lone), default=1.0), 3)
        got.append((k, answers[k], low, archive.misread_rival(answers[k], lone, probs) if probs else None))
    return pid, got


def uncrossed_reads(answered, workers=1, crops=None):
    """[(id, light, answer, lowest lone-cell probability, rival)] of _uncrossed_one over
    `answered` ({id: lights}, answered_since)."""
    _CROPS.clear()
    _CROPS.update(grid_crops() if crops is None else crops)
    items = [(pid, set(lights)) for pid, lights in sorted(answered.items())]
    found = []
    import multiprocessing
    with multiprocessing.get_context("fork").Pool(workers) if workers > 1 else contextlib.nullcontext() as pool:
        for i, got in enumerate(pool.imap(_uncrossed_one, items, chunksize=4) if pool else map(_uncrossed_one, items)):
            found.append(got)
            if i % 500 == 499:
                print(f"{i + 1} of {len(items)} puzzles read", file=sys.stderr, flush=True)
    return [(pid, k, a, low, rival) for pid, rows in found for k, a, low, rival in rows]


def repair_uncrossed(since=UNCROSSED_SINCE, apply_it=False, workers=1, answered=None, crops=None):
    """[(id, light, answer, the listed word the classifier reads it as)] for each Times answer filed
    since `since` (answered_since) that file_archive_org_puzzles.uncrossed leaves out by the
    classifier's reading of the grid's crop (cell_probs): a lone letter (unchecked, or crossed by a
    blank light) read as another at RIVAL_P and over its own, making a listed word (misread_rival).
    Each is blanked, a light left for a reread to fill, not a wrong word (8,564's BATES for PATES,
    its B read .035); an answer whose crop is not read stands. One pass over the files as they
    stand: a blank made here leaves no other answer out. With `apply_it` False nothing is written."""
    answered = answered_since(since) if answered is None else answered
    bad = {}
    for pid, k, a, low, rival in uncrossed_reads(answered, workers, crops):
        if rival:
            bad.setdefault(pid, []).append((k, a, rival))
    blanked = []
    for pid, rows in sorted(bad.items()):
        path = puzzle_paths.find(pid)
        puzzle = fetcher.read_puzzle_file(path)
        drop = {k: a for k, a, _ in rows}
        for e in puzzle["entries"]:
            if drop.get(entry_id(e)) and e.get("solution") == drop[entry_id(e)] \
                    and entry_id(e) not in (puzzle.get("solutions") or {}).get("hand", ()):
                e["solution"] = None
                e.pop("annotation", None)
        blanked += [(pid, k, a, rival) for k, a, rival in rows]
        if apply_it:
            fetcher.write_puzzle_file(path, puzzle)
    return blanked


#: The commit of repair_uncrossed's --apply over the Times answers filed 10-18..25: 582 answers blanked.
UNCROSSED_BLANKED = "45074e48bb7"


def blanked_by(commit=UNCROSSED_BLANKED):
    """{puzzle id: {light: answer}} of the Times answers `commit` blanked (held by its parent's file,
    none by its own)."""
    out = {}
    for rel in git_out("show", "--name-only", "--format=", commit).split():
        if not rel.startswith("puzzles/times/") or not rel.endswith(".json"):
            continue
        try:
            old, new = (json.loads(git_out("show", f"{ref}:{rel}")) for ref in (f"{commit}^", commit))
        except ValueError:
            continue
        was = {entry_id(e): e.get("solution") for e in old.get("entries") or ()}
        gone = {entry_id(e): was[entry_id(e)] for e in new.get("entries") or ()
                if not e.get("solution") and was.get(entry_id(e))}
        if gone:
            out[new["id"]] = gone
    return out


def repair_rivals(apply_it=False, blanked=None, crops=None):
    """[(id, light, answer blanked, the word filed)] for each Times answer repair_uncrossed blanked
    (`blanked`: blanked_by()) whose light is blank still: its lone letters read off the grid's crop
    again (crop_probs, kept from that run) with the answers its file holds now, the listed word the
    classifier reads it as (misread_rival) is filed where it stands (file_archive_org_puzzles.rival_stands:
    AGHASI's lone I read as T, AGHAST; 18,314's "Part in drag has Thespian terrified"), fitting its light
    and every crossing answer. Only a blank is filled: no held answer changes. With `apply_it` False
    nothing is written."""
    import file_archive_org_puzzles as archive
    import trove_solution_ocr as tso
    blanked = blanked_by() if blanked is None else blanked
    crops = grid_crops() if crops is None else crops
    filled = []
    for pid, gone in sorted(blanked.items()):
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        puzzle = fetcher.read_puzzle_file(path)
        if (puzzle.get("source") or {}).get("acquiredBy") != archive.TOOL or "blog" in (puzzle.get("solutions") or {}):
            continue
        es = puzzle["entries"]
        answers = {entry_id(e): e["solution"] for e in es if e.get("solution")}
        open_ = {k: w for k, w in gone.items() if k not in answers}
        if not open_:
            continue
        grid = tso.puzzle_grid(puzzle)
        crop = grid_crop(puzzle, crops)
        probs = crop_probs(crop, grid) if crop else None
        if not probs:
            continue
        lts = tso.lights(grid)
        on = {}
        for (n, dr), cells in lts.items():
            for rc in cells:
                on.setdefault(rc, []).append(f"{n}-{dr}")
        enums = {entry_id(e): (e.get("clue") or {}).get("enumeration") for e in es}
        took = {}
        for k, w in sorted(open_.items()):
            cells = lts.get(archive._light_key(k), ())
            lone = archive.lone_cells(k, lts, on, {**answers, **took, k: w})
            rival = archive.misread_rival(w, lone, probs)
            if not rival or len(rival) != len(cells) or not archive.rival_stands(w, rival, enums.get(k)):
                continue
            held = {**answers, **took}
            if any(o in held and held[o].upper()[lts[archive._light_key(o)].index(rc)] != ch
                   for rc, ch in zip(cells, rival) for o in on[rc] if o != k):
                continue
            took[k] = rival
            filled.append((pid, k, w, rival))
        if not took:
            continue
        for e in es:
            if entry_id(e) in took and not e.get("solution"):
                e["solution"] = took[entry_id(e)]
        if apply_it:
            fetcher.write_puzzle_file(path, puzzle)
    return filled


#: How long after a ledger row's read its write must have reached a commit (the live pass commits in
#: batches within minutes): a row younger may be waiting on one.
LOST_WRITE_DAYS = 1


def unwritten_answers(rows, last_commit, now=None, blank=None):
    """[(id, {light: answer})] of the Times verdicts of `rows` (ledger rows) that wrote answers
    ("answered") a file never took: no commit touched the file since the read (`last_commit(id)`, its
    last commit's time, or None), the read LOST_WRITE_DAYS old. 17,764's 30 answers read 10-24 off
    1988-09-03's grid, "wrote", its file untouched since 10-13. `blank(id, answered)`, when given,
    names the verdicts worth a git look (a light of theirs blank in the file)."""
    now = now or datetime.now(timezone.utc)
    out = []
    for row in rows:
        try:
            read = datetime.fromisoformat(row.get("readAt") or "")
        except ValueError:
            continue
        if now - read < timedelta(days=LOST_WRITE_DAYS):
            continue
        for v in row.get("verdicts") or ():
            pid = v.get("id") or ""
            # heldSkip: the held file was kept over the reading on purpose (14,507's full read).
            if not pid.startswith("times-") or not v.get("wrote") or not v.get("answered") or v.get("heldSkip") \
                    or (blank is not None and not blank(pid, v["answered"])):
                continue
            last = last_commit(pid)
            if last is not None and last < read:
                out.append((pid, dict(v["answered"])))
    return out


def repair_unwritten_answers(apply_it=False, rows=None, last_commit=None):
    """[(id, light, answer)] filled from a verdict whose written answers the file never took
    (unwritten_answers): each blank light whose answer fits it, is no misread (file_archive_org_puzzles.
    misread_word) and crosses every answer held or taken on the same letter. Only a blank is filled:
    no held answer changes. With `apply_it` False nothing is written."""
    import file_archive_org_puzzles as archive
    if rows is None:
        rows = [row for paper in (archive.TIMES, archive.GALE)
                for row in archive.load_known(archive.ledger_of(paper=paper)).values()]
    if last_commit is None:
        def last_commit(pid):
            path = puzzle_paths.find(pid)
            when = path and git_out("log", "-1", "--format=%cI", "--", str(path)).strip()
            return datetime.fromisoformat(when) if when else None

    def blank(pid, answered):
        path = puzzle_paths.find(pid)
        if path is None:
            return False
        held = {entry_id(e) for e in fetcher.read_puzzle_file(path).get("entries") or () if e.get("solution")}
        return any(k not in held for k in answered)
    filled = []
    for pid, answered in unwritten_answers(rows, last_commit, blank=blank):
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        puzzle = fetcher.read_puzzle_file(path)
        if (puzzle.get("source") or {}).get("acquiredBy") != archive.TOOL:
            continue
        cells = {}
        for e in puzzle["entries"]:
            if e.get("solution"):
                x, y = e["position"]["x"], e["position"]["y"]
                for ch in e["solution"].upper():
                    cells[x, y] = ch
                    x, y = x + (e["direction"] == "across"), y + (e["direction"] == "down")
        took = []
        for e in puzzle["entries"]:
            word = (answered.get(entry_id(e)) or "").upper()
            if e.get("solution") or len(word) != e["length"] \
                    or archive.misread_word(word, (e.get("clue") or {}).get("enumeration")):
                continue
            x, y = e["position"]["x"], e["position"]["y"]
            at = []
            for _ in word:
                at.append((x, y))
                x, y = x + (e["direction"] == "across"), y + (e["direction"] == "down")
            if any(cells.get(rc, ch) != ch for rc, ch in zip(at, word)):
                continue
            cells.update(zip(at, word))
            e["solution"] = word
            took.append((pid, entry_id(e), word))
        filled += took
        if took and apply_it:
            fetcher.write_puzzle_file(path, puzzle)
    return filled


#: How many days on an edition's next issue may lie (a Sunday, a holiday, a missing paper).
NEXT_ISSUE_DAYS = 4


def misnumbered_titles(titles, headings, held):
    """[(number, day, title, why)], newest first, of the puzzles `held` ({number: date})
    filed one below the title their own page prints, then (r34) one above it: `titles`
    ({date: [title numbers]} of each edition) reads No `title` = `number` + 1 (or
    `number` - 1) alone on `day` and not `number`, and a solution heading bears the title
    out (`headings`, {date: [numbers]}): the page's own of the issue before (`title` - 1)
    or, on a Saturday, of the Saturday before's prize (`title` - 6), or the next issue's of
    the title. The filer's count of issues from a neighbour filed a number off once
    overruled such titles (file_archive_org_puzzles.placed: vouched). `why` is None for one
    to renumber to `title`: its title free, or freed by one renumbered before it (newest
    first for the ones below their title, oldest first for the ones above); "duplicate"
    when the title is the same day's other file (one page filed twice); else what holds the
    title. Filed one above (10-29 r34: Times 21884 on 2001-11-12, 22039 on 2002-05-13, 22302
    on 2003-03-17, each 30 lights blank and the page after refused "already filed"): the
    count ran over a day whose puzzle was never filed, so the title's own number stood free."""
    days = sorted(titles)
    moving, out = set(), []

    def vouched(day, title):
        k = bisect.bisect_right(days, day)
        later = days[k] if k < len(days) and (days[k] - day).days <= NEXT_ISSUE_DAYS else None
        own = headings.get(day, ())
        return (title - 1 in own or (day.weekday() == 5 and title - 6 in own)
                or (later is not None and title in headings.get(later, ())))

    for step, newest_first in ((1, True), (-1, False)):
        for number, day in sorted(held.items(), reverse=newest_first):
            title = number + step
            if titles.get(day) != [title] or not vouched(day, title):
                continue
            if title in held and title not in moving:
                why = "duplicate" if held[title] == day else f"No {title} is filed for {held[title]}"
            else:
                why = None
                moving.add(number)
            out.append((number, day, title, why))
    return out


def renumber_file(path, puzzle, number, apply_it=False):
    """The path puzzle file `path` (holding `puzzle`) moves to as No `number`: its id and number
    set, written beside it (the same day, so the same year folder) in the corpus's own form, the
    old file removed, and its generated puzzles/<id>.js shim (and .gz) replaced by the new id's
    when one was built. Nothing is written without `apply_it`."""
    series, _ = series_meta.parse_id(puzzle["id"])
    pid = f"{series}-{number}"
    dest = path.with_name(f"{pid}.json")
    if not apply_it:
        return dest
    moved = dict(puzzle, id=pid, number=number)
    fetcher.write_atomic(dest, fetcher.puzzle_text(moved))
    path.unlink()
    shim = puzzle_paths.shim_path(path)
    if shim.exists():
        fetcher.write_shim(dest, moved)
    for old in (shim, shim.with_name(shim.name + ".gz")):
        if old.exists():
            old.unlink()
    return dest


def times_title_reads():
    """({date: [title numbers]}, {date: [solution heading numbers]}) of every Times
    edition's last ledger row whose page is one day's paper (a Gale page,
    file_archive_org_puzzles.ONE_DAY_ITEM): an archive.org item binds the next days'
    papers too (NewsUK 1981-03-05 holds 15465 and the 6th's 15466), so its scan's
    date is not each title's day."""
    import file_archive_org_puzzles as archive
    from datetime import date
    titles, headings = {}, {}
    for paper in (archive.GALE, archive.TIMES):
        for edition, row in archive.load_known(archive.ledger_of(paper=paper)).items():
            scan = row.get("scan") or {}
            if not scan.get("date") or archive.paper_of(edition).series != "times" \
                    or not archive.ONE_DAY_ITEM.match(edition.split("/")[0]):
                continue
            day = date.fromisoformat(scan["date"])
            titles.setdefault(day, []).extend(p["number"] for p in scan.get("puzzles", ()) if "fromSolutions" not in p)
            headings.setdefault(day, []).extend(s["number"] for s in scan.get("solutions", ()))
    return {d: sorted(set(t)) for d, t in titles.items()}, headings


def repair_renumbered(apply_it=False, reads=None, held=None):
    """misnumbered_titles over the Times puzzles held one below a title read (`reads`:
    times_title_reads(); `held`: {number: date}, the filer's held_dates), only the files
    it names read; each free one is renamed to its title, newest first, so none lands on
    another (renumber_file), and a duplicate's misnumbered copy is removed when it is the
    same page as the title's file. [(number, day, title, why)]; nothing is written
    without `apply_it`."""
    if held is None:
        import file_archive_org_puzzles as archive
        held = dict(archive.held_dates("times"))
    titles, headings = reads or times_title_reads()
    found = misnumbered_titles(titles, headings, held)
    load = lambda n: (lambda p: (p, fetcher.read_puzzle_file(p)))(puzzle_paths.find(f"times-{n}"))
    for number, _day, title, why in found:
        path, puzzle = load(number)
        if why is None:
            renumber_file(path, puzzle, title, apply_it)
        elif why == "duplicate" and apply_it \
                and (puzzle.get("source") or {}).get("url") == (load(title)[1].get("source") or {}).get("url"):
            path.unlink()
    return found


def side_shape(puzzle):
    """The grid and every light's (number, direction, x, y, length) of `puzzle`: two files whose
    shapes are equal lie on one grid, numbered alike."""
    import trove_solution_ocr as tso
    return tso.puzzle_grid(puzzle), sorted((e["number"], e["direction"], e["position"]["x"], e["position"]["y"],
                                            e["length"]) for e in puzzle.get("entries") or ())


def side_fills(held, side, crops=None):
    """({light: answer} of `side`'s answers the held file `held` may take, {light: why} of those it may
    not) for one Times puzzle whose full reread decide() sent to --out (the side copy `side`, in
    CROPS/unfiled) while the corpus held it with blank lights: only a light the held file leaves blank,
    by the rules answers_only and decide's heldWhole merge file such a reading's answers under. Each
    taken answer fills its light, crosses every held letter and every other taken answer alike
    (fits_lights), is no misread (misread_word; MISREAD_NAMES), and stands where its letters are
    checked by nothing (uncrossed, the classifier's read of the grid's crop through crop_probs and
    misread_rival); a surname cmudict alone lists (trove_solution_ocr.name_only) stands only on every
    unchecked cell read at UNLISTED_TOP, or with none unchecked. ({}, {"*": why}) for a whole file
    refused: another grid, a reading at odds with itself, or another puzzle's answers (wrong_grid)."""
    import file_archive_org_puzzles as archive
    import trove_solution_ocr as tso
    pid = held["id"]
    if (held.get("source") or {}).get("acquiredBy") != archive.TOOL:
        return {}, {"*": "held file not the archive filer's"}
    if side_shape(held) != side_shape(side):
        return {}, {"*": "another grid"}
    es = held["entries"]
    read = {entry_id(e): e["solution"] for e in side["entries"] if e.get("solution")}
    if not read:
        return {}, {}
    if not archive.fits_lights(side["entries"], read):
        return {}, {"*": "side reading at odds with itself"}
    if archive.wrong_grid(es, read, "times", held["number"]):
        return {}, {"*": "another puzzle's answers (wrong_grid)"}
    grid = tso.puzzle_grid(held)
    enums = {(e["number"], e["direction"]): (e.get("clue") or {}).get("enumeration") for e in es}
    lts = tso.lights(grid)
    have = {entry_id(e): e["solution"] for e in es if e.get("solution")}
    letters = {rc: ch for k, w in have.items() for rc, ch in zip(lts[archive._light_key(k)], w)}
    named = {(p, lid, w) for p, lid, w in MISREAD_NAMES}
    took, why = {}, {}
    for e in es:
        lid = entry_id(e)
        word = read.get(lid)
        if e.get("solution") or not word:
            continue
        cells = lts[archive._light_key(lid)]
        if len(word) != e["length"]:
            why[lid] = "its light's length"
        elif (pid, lid, word) in named or archive.misread_word(word, enums.get(archive._light_key(lid))):
            why[lid] = "a misread (misread_word)"
        elif any(letters.get(rc, ch) != ch for rc, ch in zip(cells, word)):
            why[lid] = "a held crossing letter"
        else:
            took[lid] = word
    if not took:
        return {}, why
    # The classifier's read of the grid's crop, asked only when a rule needs it (~5 s a puzzle), kept
    # under CROPS/cell_probs so the --apply after a dry run reads none again.
    got = {}
    def probs():
        if "p" not in got:
            crop = grid_crop(held, crops if crops is not None else _CROPS)
            got["p"] = crop_probs(crop, grid) if crop else None
        return got["p"]
    lone = archive.uncrossed({**have, **took}, grid, enums, probs=probs)
    for lid in sorted(lone & set(took)):
        why[lid] = "uncrossed, the crop read as another word" if got.get("p") else "uncrossed, no crop read"
        del took[lid]
    final = {**have, **took}
    on = {}
    for (n, dr), cells in lts.items():
        for rc in cells:
            on.setdefault(rc, []).append(f"{n}-{dr}")
    for lid in sorted(took):
        if not tso.name_only(took[lid]):
            continue
        unchecked = archive.lone_cells(lid, lts, on, final)
        if not unchecked:
            continue
        p = probs()
        cells, bare = lts[archive._light_key(lid)], {rc for _i, rc, _c in unchecked}
        if not p or not tso.cells_sure(took[lid], cells, p, {rc: ch for rc, ch in zip(cells, took[lid]) if rc not in bare}):
            why[lid] = "a cmudict-only name, unchecked cells not sure"
            del took[lid]
    return took, why


def repair_side_answers(apply_it=False, side=None, crops=None):
    """For each Times copy in CROPS/unfiled (`side`) a full reread's decide() wrote to --out, of a
    puzzle the corpus holds with blank lights: those lights take the copy's answers that side_fills
    passes, merged as decide()'s heldWhole merge does (file_archive_org_puzzles.merge_answers keep:
    no held answer changes or goes; a blog-keyed file's partial list kept). Written through
    fetch_puzzle.write_puzzle_file (its shim, provenance.stamp's origin: "published" once our reads
    answer it, as an answers-only merge leaves it), a file provenance.check faults left unwritten.
    {"filled": [(id, light, answer)], "whole": [ids now fully answered], "refused": [(id, light,
    answer or None, why)], "files": n}. With `apply_it` False nothing is written."""
    import file_archive_org_puzzles as archive
    import provenance
    side = Path(side or archive.CROPS / "unfiled")
    _CROPS.clear()
    _CROPS.update(grid_crops() if crops is None else crops)
    out = {"filled": [], "whole": [], "refused": [], "files": 0, "blog": 0}
    for q in sorted(side.glob("times-*.json"), key=lambda p: int(p.stem.split("-")[1]) if p.stem.split("-")[1].isdigit() else 0):
        pid = q.stem
        path = puzzle_paths.find(pid)
        if path is None:
            continue
        held = fetcher.read_puzzle_file(path)
        if all(e.get("solution") for e in held.get("entries") or ()):
            continue
        try:
            copy_ = json.loads(q.read_text())
        except (OSError, ValueError):
            out["refused"].append((pid, "*", None, "side copy unreadable"))
            continue
        if not any(e.get("solution") for e in copy_.get("entries") or ()):
            continue
        out["files"] += 1
        took, why = side_fills(held, copy_)
        read = {entry_id(e): e.get("solution") for e in copy_["entries"]}
        out["refused"] += [(pid, lid, read.get(lid), w) for lid, w in sorted(why.items())]
        if not took:
            continue
        before = provenance.check(held)
        new = copy.deepcopy(held)
        reading = copy.deepcopy(held)
        for e in reading["entries"]:
            e["solution"] = took.get(entry_id(e))
        changed = archive.merge_answers(new, reading, keep=True)
        if not changed:
            continue
        try:
            stamped = provenance.stamp(copy.deepcopy(new), held["source"]["acquiredBy"])
        except ValueError as err:
            out["refused"] += [(pid, lid, w, f"provenance: {err}") for lid, w in sorted(changed.items())]
            continue
        faults = [f for f in provenance.check(stamped) if f not in before]
        if faults:
            out["refused"] += [(pid, lid, w, f"provenance: {faults[0]}") for lid, w in sorted(changed.items())]
            continue
        if apply_it:
            try:
                fetcher.write_puzzle_file(path, new)
            except Exception as err:  # the write gate's refusal: the file stands as held
                out["refused"] += [(pid, lid, w, f"write refused: {type(err).__name__}") for lid, w in sorted(changed.items())]
                continue
        out["blog"] += "blog" in (held.get("solutions") or {})
        out["filled"] += [(pid, lid, w) for lid, w in sorted(changed.items())]
        if all(e.get("solution") for e in new["entries"]):
            out["whole"].append(pid)
    return out


def count_parts(enum):
    """[part lengths] of a clue's count "(4,3-5)" -> [4, 3, 5]; [] when it gives none."""
    return [int(n) for n in re.findall(r"\d+", enum or "")]


def crossing_fills(puzzle):
    """({light: word}, {light: (word, why)}) for each blank light of `puzzle` whose every cell its held
    answers already give (1930's NYASSA, RAREE: a light the reader left blank though each letter of
    it is crossed by an answer filed). The crossing letters are taken only as a word: listed whole
    (trove_solution_ocr.listed) or, under a count of several words, each word of it listed, none a
    surname cmudict alone lists (name_only: 1954's SUTRO for "OUTS with an r in it", SUTOR); the
    clue's count fits the light; and it is no other light's held answer (a word printed twice in one
    grid is a misread crossing, not the setter's). A cell two held answers give differently gives
    none."""
    import trove_solution_ocr as tso
    es = puzzle.get("entries") or ()
    letters, clash = {}, set()
    for e in es:
        if e.get("solution"):
            for rc, ch in zip(cells(e), e["solution"].upper()):
                if letters.setdefault(rc, ch) != ch:
                    clash.add(rc)
    held = {e["solution"].upper() for e in es if e.get("solution")}
    took, why = {}, {}
    for e in es:
        if e.get("solution") or not e.get("length"):
            continue
        at = cells(e)
        if any(rc not in letters or rc in clash for rc in at):
            continue
        word = "".join(letters[rc] for rc in at)
        lid = entry_id(e)
        parts = count_parts((e.get("clue") or {}).get("enumeration"))
        if not word.isalpha():
            why[lid] = (word, "not letters")
        elif parts and sum(parts) != len(word):
            why[lid] = (word, "the clue's count is not the light's length")
        elif word in held:
            why[lid] = (word, "another light's held answer")
        elif tso.listed(word) and not tso.name_only(word):
            took[lid] = word
        elif len(parts) > 1 and all(tso.listed(w) and not tso.name_only(w) for w in
                                    (word[sum(parts[:i]):sum(parts[:i + 1])] for i in range(len(parts)))):
            took[lid] = word
        elif tso.listed(word):
            why[lid] = (word, "a cmudict-only name")
        else:
            why[lid] = (word, "no listed word")
    return took, why


def _write_fills(path, held, took, apply_it, out, tier=None):
    """The `took` {light id: word} filled into the held file `path`, merged as repair_side_answers merges
    (file_archive_org_puzzles.merge_answers keep), stamped, provenance-checked and written unless `apply_it`
    is False; `tier` ({light id: tier}, from clue_fills) says the words are clue-solved, so they are marked
    so (mark_clue_solved) and each filled row carries its tier. Adds to out["files"], "refused", "filled"
    and "whole"."""
    import file_archive_org_puzzles as archive
    import provenance
    if not took:
        return
    pid, day = held.get("id"), held.get("date")
    out["files"] += 1
    before = provenance.check(held)
    new = copy.deepcopy(held)
    reading = copy.deepcopy(held)
    for e in reading["entries"]:
        e["solution"] = e.get("solution") or took.get(entry_id(e))
    changed = archive.merge_answers(new, reading, keep=True)
    if tier is not None:
        archive.mark_clue_solved(new, {"solution": {"clueSolved": took}}, changed)
        changed = {k: w for k, w in changed.items() if w}
    if not changed:
        return
    try:
        stamped = provenance.stamp(copy.deepcopy(new), held["source"]["acquiredBy"])
    except ValueError as err:
        out["refused"] += [(pid, day, lid, w, f"provenance: {err}") for lid, w in sorted(changed.items())]
        return
    faults = [f for f in provenance.check(stamped) if f not in before]
    if faults:
        out["refused"] += [(pid, day, lid, w, f"provenance: {faults[0]}") for lid, w in sorted(changed.items())]
        return
    if apply_it:
        try:
            fetcher.write_puzzle_file(path, new)
        except Exception as err:  # the write gate's refusal: the file stands as held
            out["refused"] += [(pid, day, lid, w, f"write refused: {type(err).__name__}: {err}")
                               for lid, w in sorted(changed.items())]
            return
    out["filled"] += [(pid, day, lid, w) + (() if tier is None else (tier.get(lid),))
                      for lid, w in sorted(changed.items())]
    if all(e.get("solution") for e in new["entries"]):
        out["whole"].append(pid)


def repair_crossing_fills(apply_it=False, paths=None):
    """Each held Times file (the archive filer's) with a blank light its crossing answers spell
    whole (crossing_fills) has the light filled, merged as repair_side_answers merges (file_archive_org_
    puzzles.merge_answers keep: no held answer changes or goes, a blog-keyed file's write-up answers
    stand, its solutions.partial follows) and written through fetch_puzzle.write_puzzle_file
    (provenance.stamp's origin), a file provenance.check faults left unwritten. `paths`: the files
    looked at (default every puzzles/times file). {"filled": [(id, date, light, word)], "whole":
    [ids now fully answered], "refused": [(id, date, light, word, why)], "files": n}. With
    `apply_it` False nothing is written."""
    import file_archive_org_puzzles as archive
    if paths is None:
        paths = puzzle_paths.puzzle_files("times")
    out = {"filled": [], "whole": [], "refused": [], "files": 0}
    for path in paths:
        try:
            held = fetcher.read_puzzle_file(path)
        except (OSError, ValueError):
            continue
        es = held.get("entries") or ()
        if (held.get("source") or {}).get("acquiredBy") != archive.TOOL or all(e.get("solution") for e in es):
            continue
        took, why = crossing_fills(held)
        out["refused"] += [(held.get("id"), held.get("date"), lid, w, r) for lid, (w, r) in sorted(why.items())]
        _write_fills(path, held, took, apply_it, out)
    return out


#: Held Times answers misread at the one cell a blank light's VLM strip reading crosses them, each judged
#: right by its clue (10-27, FORCED_WORD study r41u: listed VLM word, the grid classifier reading its
#: letter at the crossed cell and its own on every open one; the held crossing unlisted after the change,
#: so settle_held/CLASSED_CLASH kept it): (id, blank light, VLM word, crossing light, held, corrected).
#: Left, the one-letter change still wrong: CALASH/AETON (AFTON), HORNBILL/BAMROD, ANTIBES/BOBIN (ROBIN),
#: RIBGRASS/LONGRORE (LONG ROBE), SHUCK/KENTIEDGE (KENTLEDGE), FACELESS/SADS (SAPS); blog-keyed:
#: NOGOAREAS/DONNE (23975), SPINSTER/RUBUNDI (25048, BURUNDI).
CROSSING_MISREADS = (
    ("times-9462", "19-across", "DECANAL", "20-down", "DHILLON", "CHILLON"),  # "- ! thy prison..." (Byron)
    ("times-9800", "24-across", "OWING", "25-down", "ANDRE", "INDRE"),  # hidden in tamarIND REdwood
    ("times-9920", "1-down", "TROUBLE", "11-across", "MULTITUDE", "BULTITUDE"),  # Vice Versa; M to B, a cold
    ("times-10329", "1-down", "HARDWORDS", "14-across", "PISCA", "RISCA"),  # town that does not play safe
    ("times-10353", "29-across", "TOPBOOTS", "20-down", "RECLASS", "RECLASP"),  # "Scalper" anagram
    ("times-11245", "10-down", "PROTECTORATE", "9-across", "OERSTED", "OERSTEP"),  # Hamlet: o'erstep not
    ("times-11265", "5-down", "LORDSANDLADIES", "25-across", "BONWELL", "DONWELL"),  # Knightley's Abbey
    ("times-12000", "18-across", "INDEPENDENCE", "17-down", "ANAMITES", "ADAMITES"),  # "Tea-maids" anagram
    ("times-12446", "25-across", "MANDOLINE", "25-down", "ASS", "MSS"),  # MISS less I: my writings
)


def repair_crossing_misreads(apply_it=False, rows=CROSSING_MISREADS):
    """{"replaced": [(id, date, crossing light, held, corrected)], "filled": [(id, date, light, word)],
    "whole": [ids], "left": [(id, light, word, why)]} for each of `rows` (CROSSING_MISREADS) whose file
    still holds that crossing answer: a held archive filer's file, no blog's write-up keying it, the
    corrected word one letter off the held one at the one cell the blank light crosses it, that letter
    the VLM word's there. The crossing answer is replaced. The blank light then takes the VLM word when
    it is blank still and the word stands as answers-only rereads' would: listed to the clue's count
    (file_archive_org_puzzles._pieces_listed), the count fitting the light, no other light's held answer,
    every held crossing letter its own. Written through fetch_puzzle.write_puzzle_file, a file
    provenance.check faults left unwritten. With `apply_it` False nothing is written."""
    import file_archive_org_puzzles as archive
    import provenance
    import trove_solution_ocr as tso
    out = {"replaced": [], "filled": [], "whole": [], "left": []}
    by_pid = {}
    for row in rows:
        by_pid.setdefault(row[0], []).append(row[1:])
    for pid, items in sorted(by_pid.items(), key=lambda kv: int(kv[0].split("-")[1])):
        path = puzzle_paths.find(pid)
        if path is None:
            out["left"] += [(pid, r[2], r[4], "no file") for r in items]
            continue
        held = fetcher.read_puzzle_file(path)
        if (held.get("source") or {}).get("acquiredBy") != archive.TOOL or "blog" in (held.get("solutions") or {}):
            out["left"] += [(pid, r[2], r[4], "not the archive filer's, or blog-keyed") for r in items]
            continue
        new = copy.deepcopy(held)
        es = new["entries"]
        by_lid = {entry_id(e): e for e in es}
        lts = tso.lights(tso.puzzle_grid(new))
        cells = lambda lid: lts.get(archive._light_key(lid), ())
        replaced, filled = [], []
        for blank, word, cross, was, fixed in items:
            e, c = by_lid.get(blank), by_lid.get(cross)
            if e is None or c is None or (c.get("solution") or "").upper() != was:
                out["left"].append((pid, cross, fixed, "the crossing no longer holds " + was))
                continue
            shared = [rc for rc in cells(cross) if rc in cells(blank)]
            off = [i for i, (a, b) in enumerate(zip(was, fixed)) if a != b]
            if (len(shared) != 1 or len(was) != len(fixed) or len(off) != 1
                    or cells(cross)[off[0]] != shared[0] or word[cells(blank).index(shared[0])] != fixed[off[0]]):
                out["left"].append((pid, cross, fixed, "not the one letter the VLM word gives the crossing"))
                continue
            c["solution"] = fixed
            c.pop("annotation", None)
            replaced.append((cross, was, fixed))
        for blank, word, cross, was, fixed in items:
            e = by_lid.get(blank)
            if e is None or e.get("solution") or not any(r[0] == cross for r in replaced):
                continue
            at = cells(blank)
            parts = count_parts((e.get("clue") or {}).get("enumeration")) or [len(word)]
            letters = {}
            for o in es:
                if o is not e and o.get("solution"):
                    for rc, ch in zip(cells(entry_id(o)), o["solution"].upper()):
                        letters.setdefault(rc, set()).add(ch)
            if len(at) != len(word) or sum(parts) != len(word):
                why = "the clue's count is not the light's length"
            elif not archive._pieces_listed(word, parts):
                why = "not listed to the clue's count"
            elif any((o.get("solution") or "").upper() == word for o in es):
                why = "another light's held answer"
            elif any(rc in letters and letters[rc] != {ch} for rc, ch in zip(at, word)):
                why = "a held crossing letter is not its own"
            else:
                e["solution"] = word
                filled.append((blank, word))
                continue
            out["left"].append((pid, blank, word, why))
        if not replaced:
            continue
        before = provenance.check(held)
        try:
            stamped = provenance.stamp(copy.deepcopy(new), held["source"]["acquiredBy"])
        except ValueError as err:
            out["left"] += [(pid, k, w, f"provenance: {err}") for k, _, w in replaced]
            continue
        faults = [f for f in provenance.check(stamped) if f not in before]
        if faults:
            out["left"] += [(pid, k, w, f"provenance: {faults[0]}") for k, _, w in replaced]
            continue
        if apply_it:
            try:
                fetcher.write_puzzle_file(path, new)
            except Exception as err:  # the write gate's refusal: the file stands as held
                out["left"] += [(pid, k, w, f"write refused: {type(err).__name__}: {err}") for k, _, w in replaced]
                continue
        day = held.get("date")
        out["replaced"] += [(pid, day, k, was, w) for k, was, w in replaced]
        out["filled"] += [(pid, day, k, w) for k, w in filled]
        if all(e.get("solution") for e in es):
            out["whole"].append(pid)
    return out


#: clue_fills: the most blank lights a held Times file may have to be looked at (rereads of 1-2 short
#: files came back "already held": their last lights are the VLM's refused misreads of old prints).
CLUE_FILLS_BLANK = 2


def clue_fills(puzzle, most_blank=CLUE_FILLS_BLANK, define=False):
    """({light: word}, {light: tier}, {light: (pattern or word, why)}) for the blank lights of held Times
    file `puzzle` (1..`most_blank` of them, the file clue_solvable: no blog's write-up, no other solve)
    that their clues solve on the held crossing letters, as answers-only rereads' clue_solved_reads does:
    - "wordplay": file_archive_org_puzzles.wordplay_fit's one word (an anagram, hidden or reversed word of
      the clue, a listed word of the light's count, 2+ letters crossed) that WordNet links to the clue's
      definition (trove_solution_ocr.definition_linked);
    - "definition" (with `define`): the crossings give all but one letter at most, exactly one listed word
      (trove_solution_ocr.listed_of) fits them and the clue's count, and definition_linked links it.
    Never a surname cmudict alone lists (name_only) nor another light's held answer; a word taken lends its
    letters to the next. Every word stands only past checked_answers' guards (misread_word, uncrossed with
    no classifier read: a word crossing a light still blank goes) beside the held answers. No page, crop
    or OCR is read. 10-26, the 2,832 blank lights of 2,159 Times files 1-2 short: wordplay 2 (SEPIA, UNDID,
    both right, 2 whole); 35 wordplay words WordNet links no definition to (mostly right: TRANSEPT,
    OLYMPIANS; some not: ARCDE, HAVED) left; "definition" 0 (39 lights crossed but a letter, 2 with one
    listed word, ARERE and ITD, unlinked), so it is off by default: unchecked on any word yet."""
    import file_archive_org_puzzles as archive
    import trove_solution_ocr as tso
    import numpy as np
    es = puzzle.get("entries") or ()
    blank = [entry_id(e) for e in es if not e.get("solution")]
    if not blank or len(blank) > most_blank or not archive.clue_solvable(puzzle):
        return {}, {}, {}
    grid = tso.puzzle_grid(puzzle)
    lts = tso.lights(grid)
    enums = {(e["number"], e["direction"]): (e.get("clue") or {}).get("enumeration") for e in es}
    clue = {entry_id(e): (e.get("clue") or {}).get("text") if isinstance(e.get("clue"), dict) else e.get("clue")
            for e in es}
    have = {entry_id(e): e["solution"].upper() for e in es if e.get("solution")}
    letters, clash = {}, set()
    for lid, w in have.items():
        for rc, ch in zip(lts.get(archive._light_key(lid), ()), w):
            if letters.setdefault(rc, ch) != ch:
                clash.add(rc)
    for rc in clash:
        letters.pop(rc, None)
    held = set(have.values())
    ours = archive.our_lights(puzzle)
    firm = {rc: ch for lid, w in have.items() if lid not in ours
            for rc, ch in zip(lts.get(archive._light_key(lid), ()), w)}
    by, tier, why = {}, {}, {}
    while True:
        new = False
        for lid in blank:
            key = archive._light_key(lid)
            cells = lts.get(key)
            if lid in by or not cells or not clue.get(lid):
                continue
            pattern = "".join(letters.get(rc, "?") for rc in cells)
            if "?" not in pattern:
                why[lid] = (pattern, "every letter crossed (--crossing-fills)")
                continue
            word, how = archive.wordplay_fit(clue[lid], pattern, enums.get(key)), "wordplay"
            if word and not tso.definition_linked(word, clue[lid]):
                why[lid] = (word, "wordplay word, definition not linked")
                word = None
            if word and tso.clue_wordplay(clue[lid], len(pattern)).get(word) != "anagram" \
                    and archive.unsupported_cells(lts, cells, firm):
                why[lid] = (word, "hidden or reversed word, a crossing not printed (WEAK_FILLS)")
                word = None
            if not word and define and pattern.count("?") <= 1:
                parts = count_parts(enums.get(key))
                words, arr = tso.listed_of(len(pattern))
                mask = np.ones(len(words), bool)
                for i, ch in enumerate(pattern):
                    if ch != "?":
                        mask &= arr[:, i] == ord(ch) - ord("A")
                fits = [words[i] for i in np.flatnonzero(mask)]
                if parts and sum(parts) != len(pattern):
                    why[lid] = (pattern, "the clue's count is not the light's length")
                elif len(fits) != 1:
                    why.setdefault(lid, (pattern, f"{len(fits)} listed words fit"))
                elif tso.definition_linked(fits[0], clue[lid]):
                    word, how = fits[0], "definition"
                else:
                    why.setdefault(lid, (fits[0], "one listed word fits, definition not linked"))
            if not word:
                why.setdefault(lid, (pattern, "no wordplay word"))
                continue
            word = word.upper()
            if word in held or word in by.values():
                why[lid] = (word, "another light's held answer")
            elif tso.name_only(word):
                why[lid] = (word, "a cmudict-only name")
            else:
                by[lid], tier[lid] = word, how
                why.pop(lid, None)
                letters.update(zip(cells, word))
                new = True
        if not new:
            break
    if not by:
        return {}, {}, why
    checked, _, _ = archive.checked_answers(es, {**have, **by}, grid, enums, {}, None)
    for lid in sorted(by):
        if checked.get(lid) != by[lid]:
            why[lid] = (by.pop(lid), "the answers-only checks (checked_answers)")
            tier.pop(lid)
    return by, tier, why


def repair_clue_fills(apply_it=False, paths=None, define=False):
    """Each held Times file (the archive filer's, clue_solvable) 1-2 lights short has the lights its clues
    solve (clue_fills) filled, recorded as answers-only rereads record clue_solved_reads' words: merged by
    file_archive_org_puzzles.merge_answers keep (no held answer changes or goes), then mark_clue_solved
    (solutions model CLUE_SOLVER, origin "model" at stamp, the paper's own answers in solutions.printed),
    written through fetch_puzzle.write_puzzle_file (provenance.stamp, puzzle_integrity.refuse_bad_write), a
    file provenance.check faults left unwritten. `paths`: the files looked at (default every puzzles/times
    file). {"filled": [(id, date, light, word, tier)], "whole": [ids], "refused": [(id, date, light, word,
    why)], "files": n}. With `apply_it` False nothing is written."""
    import file_archive_org_puzzles as archive
    if paths is None:
        paths = puzzle_paths.puzzle_files("times")
    out = {"filled": [], "whole": [], "refused": [], "files": 0}
    for path in paths:
        try:
            held = fetcher.read_puzzle_file(path)
        except (OSError, ValueError):
            continue
        es = held.get("entries") or ()
        if (held.get("source") or {}).get("acquiredBy") != archive.TOOL or all(e.get("solution") for e in es):
            continue
        took, tier, why = clue_fills(held, define=define)
        out["refused"] += [(held.get("id"), held.get("date"), lid, w, r) for lid, (w, r) in sorted(why.items())]
        _write_fills(path, held, took, apply_it, out, tier=tier)
    return out


#: --annotated-mends. The annotation's prose fields read for notes on the clue's text.
ANNOTATED_PROSE = ("note", "meaning", "walkthrough", "definitionFit", "surface")
#: A note that blames the scan or its OCR for the text (not the paper): "the scan reads sca", "OCR misread".
SCAN_BLAMED = re.compile(r"(?i:\bscan(?:'s|ned|ning)?\b|\bmisread)|\bOCR\b")
#: A note that says the paper itself printed it: "the page prints", "The paper printed", "printed slop".
PAPER_PRINTED = re.compile(r"(?i)\b(?:paper|page|newspaper)\b[^.;]{0,20}\b(?:printed|prints)\b|newspaper misprint"
                           r"|\b(?:printed|prints) '?\w")
#: A note naming the clue text broken in a way only the page can settle (a scan-blamed note none of the
#: patterns below turns into an edit is a reread).
SCAN_DEFECT = re.compile(r"(?i)garble|\blost\b|merged|run on|spliced|unreadable|corrupt|unreliable|repeat"
                         r"|misread|misprint|split|fragment|neighbouring|in place of")
#: Only a note naming the scan or its OCR asks for a reread ("Pilots misread their chart" is the clue's own).
SCAN_NAMED = re.compile(r"(?i:\bscan(?:'s|ned|ning)?\b)|\bOCR\b")
#: A definition's or part's note saying its own words are not the clue's: they are cut.
NOTE_HOLDER_DEBRIS = re.compile(r"(?i)not clue words|debris from|run on by the scan|not part of this clue")


def _note_q(name):
    """A note's quoted ('x' or "x") or bare word, captured as `name`1/2/3."""
    return (rf"(?:'(?P<{name}0>\w+'\w{{1,2}})'|'(?P<{name}1>[^']{{1,40}}?)'|\"(?P<{name}2>[^\"]{{1,40}}?)\""
            rf"|(?P<{name}3>[^\s'\"]+))")


_B, _G = _note_q("b"), _note_q("g")
#: (bad -> good) one-span swaps the notes state.
NOTE_SWAPS = tuple(re.compile(p, re.I) for p in (
    rf"{_B} is (?:an? )?(?:\w+ )?(?:misprint|misreading|misread|split)(?: or misreading)? (?:for|of) (?:the word )?{_G}",
    rf"scan(?:'s text)? (?:reads|shows|prints|has) {_B}(?: here)?(?:,| where| but)(?:(?!OCR)[^.;]){{0,40}}?\b(?:printed"
    rf"|prints|read|reads|misread of|misreading of|misprint for|misprint of|must be|needs)"
    rf"(?: clue (?:read|reads|had)| word (?:must be|was))? (?:the word |word )?{_G}",
    rf"scan's {_B} must be {_G}",
    rf"misreads the printed word {_G} as {_B}",
    rf"garbles {_G} as {_B}",
    rf"printed {_B} should read {_G}",
    rf"(?:printed|prints) {_B},? (?:an? )?(?:\w+ )?misprint (?:for|of) {_G}",
    rf"in {_B} is (?:scan |scanning )?debris for {_G}",
    rf"{_B} is {_G} with the \w+ lost",
))
#: A misprint note on a definition or part whose own one word is the bad span: "a misprint for automaton".
NOTE_HOLDER_SWAP = re.compile(rf"(?:misprint|misreading|misread) (?:for|of) {_G}", re.I)
#: Spans the notes call debris or a neighbour's words: dropped.
NOTE_DROPS = tuple(re.compile(p, re.I) for p in (
    rf"(?:stray |word |the ){_B} (?:is|are) (?:scan |scanning )?debris(?! for)",
    rf"trailing {_B} is the next clue",
))
NOTE_REPEAT = re.compile(rf"(?:repeats|repeated) {_B}", re.I)
NOTE_APOSTROPHE = re.compile(rf"apostrophe after {_B} is (?:scan |scanning )?debris", re.I)
#: The clue's words as the note says the page prints them: "the clue reads 'Town to write about in French?'".
NOTE_TARGET = re.compile(r"(?:clue|definition|; it(?= reads)) (?:as printed |almost certainly |simply )*(?:reads|read|is) "
                         r"'(?P<g1>[^']{3,80}?)'(?=[.,;: ]|$)", re.I)
#: The answer a note names where the file holds its misread: "The answer is HEIR APPARENT; the stored grid's
#: HETRAPPARENT is an OCR misreading".
NOTE_ANSWER = re.compile(r"\banswer is ([A-Z][A-Z' -]*[A-Z])\b")
#: Glyph pairs a scan's OCR trades (bad -> good, both ways): c/e, rn/m, li/h, h/b, l/t, v/y...
GLYPH_SWAPS = frozenset(
    p for a, b in (("c", "e"), ("rn", "m"), ("in", "m"), ("ni", "m"), ("li", "h"), ("h", "b"), ("l", "i"),
                   ("l", "t"), ("f", "t"), ("n", "u"), ("cl", "d"), ("ri", "n"), ("v", "y"), ("ii", "u"),
                   ("o", "u"))
    for p in ((a, b), (b, a)))
#: The most letters a mend may change (validate_annotations.OCR_MISREAD_EDITS: more is not the OCR's to mend).
ANNOTATED_EDITS = 3


def _picked(m, name):
    """The quoted or bare word a NOTE_* match captured as `name`, trailing punctuation off a bare word."""
    for i in (0, 1, 2):
        if m.groupdict().get(f"{name}{i}"):
            return m.group(f"{name}{i}")
    bare = m.groupdict().get(f"{name}3")
    return bare.rstrip(".,;:)") if bare else None


def glyph_confusion(bad, good):
    """Whether `good` is `bad` with only glyphs a scan's OCR trades (GLYPH_SWAPS) or digits read for letters
    ("10" for "to", "9" for "a") changed, at least one."""
    bad, good = bad.lower(), good.lower()
    seen = {(0, 0, False)}
    todo = [(0, 0, False)]
    while todo:
        i, j, changed = todo.pop()
        if i == len(bad) and j == len(good):
            if changed:
                return True
            continue
        steps = []
        if i < len(bad) and j < len(good):
            if bad[i] == good[j]:
                steps.append((i + 1, j + 1, changed))
            elif bad[i].isdigit() and good[j].isalpha():
                steps.append((i + 1, j + 1, True))
        for x, y in GLYPH_SWAPS:
            if bad.startswith(x, i) and good.startswith(y, j):
                steps.append((i + len(x), j + len(y), True))
        for s in steps:
            if s not in seen:
                seen.add(s)
                todo.append(s)
    return False


def _span_at(text, span):
    """[start] of each place `span` stands in `text` with no word character either side."""
    return [m.start() for m in re.finditer(r"(?<!\w)" + re.escape(span) + r"(?!\w)", text)]


def _note_strings(ann):
    """[(holder dict, prose)] of each ANNOTATED_PROSE string in annotation `ann`."""
    out = []

    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k in ANNOTATED_PROSE and isinstance(v, str):
                    out.append((x, v))
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(ann)
    return out


def _target_window(text, target, is_word):
    """(start, end) of the shortest run of `text`'s words that is `target` with at most ANNOTATED_EDITS letters
    and any punctuation more (debris or a repeat the note names cut out of it), or None."""
    want = fetcher.clue_words(target)
    words = re.findall(r"[A-Za-z]+", target)
    if len(target.split()) < 2 or not want or not all(is_word(w) for w in words):
        return None
    toks = list(re.finditer(r"\S+", text))
    best = None
    for i in range(len(toks)):
        for j in range(i, len(toks)):
            have = fetcher.clue_words(text[toks[i].start():toks[j].end()])
            if len(have) - len(want) > ANNOTATED_EDITS:
                break
            it = iter(have)
            if (len(have) >= len(want) and all(c in it for c in want)
                    and have.startswith(fetcher.clue_words(target.split()[0])[:1])
                    and (best is None or toks[j].end() - toks[i].start() < best[1] - best[0])):
                best = (toks[i].start(), toks[j].end())
    return best


def annotated_mends(puzzle, is_word):
    """What the annotation's notes on each clue of `puzzle` say its text should be:
    ({light: [(was, now, kind, note)]}, {light: (held answer, corrected, note)},
    {light: note} to read again, [(light, was, now, why, note)] left).

    The edits made, in each clue's text: a swap the note states ("docs is a misprint for does", "the scan
    reads sca where the paper printed sea", "The scanned first word 'Pnde' is a misprint of 'Pride'") whose
    corrected words are listed (ocr_clues.is_word) and whose bad word is not, or is a glyph the OCR trades
    (glyph_confusion: c/e, rn/m, a digit for a letter) or, on a note blaming the scan, a few letters off; a
    repeat across a line break ("pun- punishment", "golfing ing", "dis disconcerting"); a span the note
    calls debris or the next clue run on ("110>", "hai"); the clue's words the note quotes, where the clue
    is them with a few letters or marks more ("to-write -about"). None changes more than ANNOTATED_EDITS
    letters. A swap the note says the paper printed (or calls a misprint without blaming the scan) between
    two listed words that is no glyph trade ("Modes" for "Medes", "overhead" for "overheard") is the
    paper's misprint, left as printed. A note blaming the scan that gives no such edit is a reread.
    An answer a note names ("The answer is HEIR APPARENT; the stored grid's HETRAPPARENT ...") where the
    file holds a word that many letters of it off (validate_annotations' TYPO_LETTERS) is the corrected
    answer, the crossings checked by the caller."""
    edits, answers, asks, left = {}, {}, {}, []
    for e in puzzle.get("entries") or ():
        ann = e.get("annotation")
        clue = e.get("clue") if isinstance(e.get("clue"), dict) else None
        if not isinstance(ann, dict) or not clue or not isinstance(clue.get("text"), str):
            continue
        lid = entry_id(e)
        text = clue["text"]
        found, unsettled = [], []
        for holder, note in _note_strings(ann):
            scan = bool(SCAN_BLAMED.search(note))
            paper = bool(PAPER_PRINTED.search(note)) and not scan
            sol = (e.get("solution") or "").upper()
            m = NOTE_ANSWER.search(note)
            if m and sol and sol in note:
                good = re.sub(r"[^A-Z]", "", m.group(1))
                off = sum(a != b for a, b in zip(sol, good))
                if len(good) == len(sol) and 0 < off <= 2:
                    answers[lid] = (sol, good, note)
            pairs = [(_picked(m, "b"), _picked(m, "g"), "swap") for p in NOTE_SWAPS for m in p.finditer(note)]
            if not pairs:
                own = holder.get("text") or holder.get("words")
                pairs = [(own, _picked(m, "g"), "swap") for m in NOTE_HOLDER_SWAP.finditer(note)
                         if isinstance(own, str) and len(own.split()) == 1]
            pairs += [(_picked(m, "b"), "", "debris") for p in NOTE_DROPS for m in p.finditer(note)]
            own = holder.get("text") or holder.get("words")
            if NOTE_HOLDER_DEBRIS.search(note) and isinstance(own, str) and own.strip():
                pairs.append((own.strip(), "", "debris"))
            pairs += [(_picked(m, "b"), "", "repeat") for m in NOTE_REPEAT.finditer(note)]
            pairs += [(_picked(m, "b") + "'", _picked(m, "b"), "apostrophe") for m in NOTE_APOSTROPHE.finditer(note)]
            pairs += [(None, m.group("g1"), "target") for m in NOTE_TARGET.finditer(note) if SCAN_NAMED.search(note)]
            named = False
            for bad, good, kind in pairs:
                if kind == "target":
                    span = _target_window(text, good, is_word)
                    if span is None:
                        continue
                    good = _cased(text[span[0]:span[1]], good)
                    if text[span[0]:span[1]] == good:
                        continue
                    found.append((text[span[0]:span[1]], good, kind, note, span))
                    named = True
                    continue
                if not bad or bad == good:
                    continue
                if kind == "repeat":
                    bad = bad.rstrip("-")
                    hits = ([(m.start(), m.end()) for m in re.finditer(
                        r"(?<!\w)" + re.escape(bad) + r"-?\s+(?=" + re.escape(bad) + ")", text)]
                        + [(m.start(), m.end()) for m in re.finditer(
                            r"(?<=\w" + re.escape(bad) + r")\s+" + re.escape(bad) + r"(?!\w)", text)])
                    if len(hits) == 1:
                        found.append((text[hits[0][0]:hits[0][1]], "", kind, note, hits[0]))
                        named = True
                    continue
                at = _span_at(text, bad)
                if not at:
                    named = named or bool(good and _span_at(text, good))   # mended already
                    continue
                named = True
                if len(at) != 1:
                    unsettled.append((lid, bad, good, "the span stands more than once", note))
                    continue
                start, end = at[0], at[0] + len(bad)
                if kind == "debris":
                    if start and text[start - 1] in " -":
                        start -= 1
                    elif end < len(text) and text[end] == " ":
                        end += 1
                    found.append((text[start:end], "", kind, note, (start, end)))
                    continue
                if kind == "apostrophe":
                    found.append((bad, good, kind, note, (start, end)))
                    continue
                good = _cased(bad, good)
                words = re.findall(r"[A-Za-z]+", good)
                listed = bool(words) and all(is_word(w) for w in words)
                bad_listed = (not re.search(r"\d", bad) and all(
                    is_word(w) for w in (t.strip(".,;:!?\"()") for t in bad.split()) if w))
                glyph = glyph_confusion(bad, good)
                letters = edit_distance(fetcher.clue_words(bad), fetcher.clue_words(good))
                if not listed:
                    why = "the corrected word is not listed"
                elif letters > ANNOTATED_EDITS:
                    why = f"{letters} letters change"
                elif scan and bad_listed and not glyph and abs(len(bad) - len(good)) > 1:
                    why = "a listed word read for another of a different length: a lost word, not a misread"
                elif glyph or scan or not (bad_listed or paper):
                    found.append((bad, good, kind, note, (start, end)))
                    continue
                else:
                    left.append((lid, bad, good, "the paper's misprint: " + (
                        "both listed words" if bad_listed else "the note says the page prints it")
                        + ", no glyph trade", note))
                    continue
                if scan:
                    unsettled.append((lid, bad, good, why, note))
                else:                 # a misprint the scan is not blamed for: a reread reads the same
                    left.append((lid, bad, good, why + "; the note does not blame the scan", note))
            if (not named and not m and SCAN_NAMED.search(note) and SCAN_DEFECT.search(note)
                    and fetcher.corrected_clue(puzzle.get("id"), lid) != text):
                unsettled.append((lid, None, None, "the note gives no edit", note))
        if any(r[0] == lid and r[3].startswith("the paper's misprint") for r in left):
            unsettled = []            # the paper printed it: a reread reads the same
        # Apply right to left so each span's offsets stand; overlapping edits keep the first found.
        taken, cuts = [], []
        for was, now, kind, note, (s, t) in found:
            if any(s < t2 and s2 < t for s2, t2 in cuts):
                continue
            cuts.append((s, t))
            taken.append((s, t, was, now, kind, note))
        if taken:
            new = text
            for s, t, was, now, kind, note in sorted(taken, reverse=True):
                new = new[:s] + now + new[t:]
            new = re.sub(r" {2,}", " ", new).strip()
            letters = edit_distance(fetcher.clue_words(text), fetcher.clue_words(new))
            if letters > ANNOTATED_EDITS:
                unsettled += [(lid, was, now, f"{letters} letters change in all", note)
                              for s, t, was, now, kind, note in taken]
            else:
                edits[lid] = (new, [(was, now, kind, note) for s, t, was, now, kind, note in sorted(taken)])
                unsettled = []        # the note's own edit made: what is left of it the annotators see
        if unsettled:
            asks[lid] = unsettled[0][4]
            left += unsettled
    once = {}
    for row in left:
        once.setdefault(row[:3], row)
    left = list(once.values())
    return edits, answers, asks, left


def _cased(was, now):
    """`now` opening in the case `was` opens in ("Recants" -> "Recruits", not "recruits")."""
    if was[:1].isalpha() and now[:1].isalpha() and was[:1].isupper() != now[:1].isupper():
        return (now[:1].upper() if was[:1].isupper() else now[:1].lower()) + now[1:]
    return now


#: The filers whose Times clue text is a scan's OCR (pre-2015 prints), the only files --annotated-mends touches.
OCR_TEXT_FILERS = ("tools/file_archive_org_puzzles.py", "tools/file_trove_puzzles.py")
ANNOTATED_BEFORE = "2015"
#: The table a clue correction is filed in (tools/data/source_clue_wrong/, sharded_table), so every re-fetch
#: writes it and validate_annotations lets the annotation stand beside it (check_clue_unchanged,
#: check_clue_rows_held).
CLUE_TABLE = "source_clue_wrong"


def _drop_emptied(ann):
    """Take out of annotation `ann` the definitions and wordplay leaves a mend left quoting nothing."""
    if isinstance(ann.get("definitions"), list):
        ann["definitions"] = [d for d in ann["definitions"] if not (isinstance(d, dict) and d.get("text") == "")]

    def walk(node):
        if isinstance(node, dict):
            if isinstance(node.get("parts"), list):
                node["parts"] = [p for p in node["parts"] if not (isinstance(p, dict) and p.get("words") == ""
                                                                   and not p.get("parts"))]
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)
    walk(ann.get("wordplay"))


def repair_annotated_mends(apply_it=False, paths=None, request=True):
    """Mend the clue text (and an answer) the annotation's notes say the scan broke (annotated_mends), in each
    Times file an OCR filer (OCR_TEXT_FILERS) filed for a print before ANNOTATED_BEFORE, no blog's write-up
    keying it. Each clue mend is written through enumeration.rewrite_entry, so every annotation `at` after
    the edit moves by its length change and a phrase quoting the bad span becomes the mended words (one
    left quoting nothing goes), and filed as a source_clue_wrong row [as served, as printed, "OCR
    misread: ..."], so a re-fetch writes it and validate_annotations lets the annotation stand. A mend
    that leaves validate_annotations an error the held file lacked is not made. A named answer is taken
    only at its light's length, every held crossing letter its own (solutions.printed follows it where it
    held the misread). The lights whose notes blame the scan and give no edit are asked of the scan queue
    again (scan_queue.request_reread, why "annotatorNote") when `apply_it` and `request`. With `apply_it`
    False nothing is written.
    {"mended": [(id, light, was, now, kind)], "answers": [(id, light, was, now)], "asked": [(id, light,
    note)], "left": [(id, light, was, now, why)], "refused": [(id, light, error)], "requests": n}"""
    import clue_repair
    import corroborate
    import provenance
    import validate_annotations as V
    import sharded_table
    is_word, _ = clue_repair.lexicon()
    if paths is None:
        paths = puzzle_paths.puzzle_files("times")
    out = {"mended": [], "answers": [], "asked": [], "left": [], "refused": [], "requests": 0}
    rows, added = sharded_table.load(CLUE_TABLE), {}
    for path in paths:
        if path.parent.name.isdigit() and path.parent.name >= ANNOTATED_BEFORE:
            continue
        try:
            held = fetcher.read_puzzle_file(path)
        except (OSError, ValueError):
            continue
        source = held.get("source") or {}
        if (source.get("acquiredBy") not in OCR_TEXT_FILERS or (held.get("date") or "9") >= ANNOTATED_BEFORE
                or "blog" in (held.get("solutions") or {})
                or not any(isinstance(e.get("annotation"), dict) for e in held.get("entries") or ())):
            continue
        edits, answers, asks, left = annotated_mends(held, is_word)
        pid = held["id"]
        out["left"] += [(pid, lid, was, now, why) for lid, was, now, why, _note in left if lid not in asks]
        if not (edits or answers or asks):
            continue
        new = copy.deepcopy(held)
        by_lid = {entry_id(e): e for e in new["entries"]}
        base = set(V.run_errors(path, held))
        mended, new_rows = [], {}
        for lid, (fixed, steps) in sorted(edits.items()):
            e = by_lid[lid]
            text = e["clue"]["text"]
            trial = copy.deepcopy(e)
            enumeration.rewrite_entry(trial, lambda t, fixed=fixed: (fixed, offsets(t, fixed)))
            _drop_emptied(trial["annotation"])
            key = f"{pid}/{lid}"
            served = rows[key][0] if key in rows else text
            said = "; ".join(f"{was.strip()!r} cut" if not now else f"{was.strip()!r} read for {now!r}"
                             for was, now, *_ in steps)
            row = [served, fixed, f"OCR misread: the annotator's note on the scan: {said}"
                                  f" ({steps[0][3][:160]})"]
            saved = fetcher.SOURCE_CLUE_WRONG.get((pid, lid))
            fetcher.SOURCE_CLUE_WRONG[(pid, lid)] = tuple(row)
            idx = new["entries"].index(e)
            new["entries"][idx] = trial
            errs = [x for x in V.run_errors(path, new) if x not in base]
            if errs:
                new["entries"][idx] = e
                if saved is None:
                    fetcher.SOURCE_CLUE_WRONG.pop((pid, lid), None)
                else:
                    fetcher.SOURCE_CLUE_WRONG[(pid, lid)] = saved
                out["refused"].append((pid, lid, errs[0]))
                asks.setdefault(lid, steps[0][3])
                continue
            by_lid[lid] = trial
            new_rows[key] = row
            mended += [(pid, lid, was, now, kind) for was, now, kind, _note in steps]
        took = []
        for lid, (was, now, note) in sorted(answers.items()):
            e = by_lid[lid]
            mine = corroborate.cells(e)
            clash = [o for o in new["entries"] if o is not e and o.get("solution")
                     and len(o["solution"]) == o.get("length")
                     for cell, ch in zip(corroborate.cells(o), o["solution"].upper())
                     if cell in mine and now[mine.index(cell)] != ch]
            if len(now) != e.get("length") or clash:
                out["left"].append((pid, lid, was, now, "the corrected answer does not fit its light and crossings"))
                continue
            e["solution"] = now
            printed = (new.get("solutions") or {}).get("printed")
            if isinstance(printed, dict) and (printed.get(lid) or "").upper() == was:
                printed[lid] = now
            took.append((pid, lid, was, now))
        if mended or took:
            errs = [x for x in V.run_errors(path, new) if x not in base]
            faults = [f for f in provenance.check(new) if f not in provenance.check(held)]
            if errs or faults:
                out["refused"] += [(pid, lid, (errs or faults)[0]) for lid in {r[1] for r in mended + took}]
                mended, took = [], []
            elif apply_it:
                try:
                    fetcher.write_puzzle_file(path, new)
                except Exception as err:  # the write gate's refusal: the file stands as held
                    out["refused"] += [(pid, lid, f"write refused: {type(err).__name__}: {err}")
                                       for lid in {r[1] for r in mended + took}]
                    mended, took = [], []
        if mended:
            added.update(new_rows)
        out["mended"] += mended
        out["answers"] += took
        ask = {lid: note for lid, note in asks.items() if lid not in {r[1] for r in mended}}
        out["asked"] += [(pid, lid, note) for lid, note in sorted(ask.items())]
        if ask and apply_it and request:
            import scan_queue
            clues = [(lid, by_lid[lid]["clue"]["text"]) for lid in sorted(ask)]
            if scan_queue.request_reread(held, clues, ["annotatorNote"]):
                out["requests"] += 1
    if apply_it:
        sharded_table.update(CLUE_TABLE, added)
    return out


def grown(held, now):
    """Whether the clue text `now` is the held `held` with a few words added
    and none lost: a reread laying neighbouring print in a clue. A run of
    four words or more is the rest of a clue the held copy cut short."""
    words = lambda text: re.findall(r"\w+(?:'\w+)?", text.lower())
    held_w, now_w = words(held), words(now)
    it = iter(now_w)
    if len(now_w) <= len(held_w) or not all(w in it for w in held_w):
        return False
    runs = SequenceMatcher(None, held_w, now_w, autojunk=False).get_opcodes()
    return all(j2 - j1 < 4 for op, _i1, _i2, j1, j2 in runs if op == "insert")


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--spoiled-clues", nargs="?", const="2026-10-20", metavar="SINCE",
                    help="only restore the held clue of each times puzzle an 'Update times-' commit since SINCE "
                         "(default 2026-10-20) spoiled with a reread's neighbouring words; --apply writes")
    ap.add_argument("--regressed-clues", nargs="?", const="5 days ago", metavar="SINCE",
                    help="only restore, from git history, the held clue of each times puzzle an 'Update' commit "
                         "since SINCE (default '5 days ago') made worse: a word cut or turned non-word "
                         "(file_archive_org_puzzles.regressed); --apply writes")
    ap.add_argument("--lost-breaks", nargs="?", const="2026-10-21", metavar="SINCE",
                    help="only restore, from git history, the held count of each times puzzle an 'Update' commit "
                         "since SINCE (default 2026-10-21) slipped: word breaks the answer bears out traded for "
                         "a neighbour's, or the grid's length over them "
                         "(file_archive_org_puzzles.count_slipped); --apply writes")
    ap.add_argument("--lost-answers", nargs="?", const=LOST_ANSWERS_SINCE, metavar="SINCE",
                    help="only restore, from git history, each Times answer an 'Update' commit since SINCE "
                         "(default " + LOST_ANSWERS_SINCE + ") blanked, an answers-only reread dropping held "
                         "answers it did not read again, where it fits every crossing (repair_lost_answers); "
                         "--apply writes")
    ap.add_argument("--ft-dates", action="store_true",
                    help="only list the ftcryptic files dated on a Sunday, another number's day or out of "
                         "number order (misdated_ft), with the day their numbered neighbours settle; "
                         "--apply writes those")
    ap.add_argument("--misread-names", action="store_true",
                    help="only blank the Times answers in MISREAD_NAMES (a surname cmudict alone lists, "
                         "misread off a word: BOAN for ROAN); --apply writes")
    ap.add_argument("--foreign-grids", action="store_true",
                    help="only blank the Times answers read off another paper's solution grid under the same "
                         "number (a Guardian, FT or Telegraph heading linked as the Times's: "
                         "repair_foreign_grids); --apply writes")
    ap.add_argument("--uncrossed", nargs="?", const=UNCROSSED_SINCE, metavar="SINCE",
                    help="only blank the Times answers filed since SINCE (default " + UNCROSSED_SINCE + ") "
                         "with a letter no other answer checks that the cell classifier reads, off the grid's "
                         "crop, as another making a listed word (repair_uncrossed: BATES for PATES); "
                         "--apply writes")
    ap.add_argument("--rivals", action="store_true",
                    help="only fill each Times light --uncrossed blanked (" + UNCROSSED_BLANKED + ") and blank "
                         "still with the word the classifier reads it as, where that word stands "
                         "(repair_rivals: AGHASI -> AGHAST); --apply writes")
    ap.add_argument("--unwritten-answers", action="store_true",
                    help="only fill the blank Times lights a ledger verdict wrote answers for that its file "
                         "never took (no commit since the read: repair_unwritten_answers), each fitting its light "
                         "and crossings and no misread; --apply writes")
    ap.add_argument("--side-answers", action="store_true",
                    help="only fill the blank lights of each held Times file from its --out copy in "
                         "CROPS/unfiled (a full reread's answers decide() filed there), never a held answer, "
                         "by the answers-only rules (side_fills); --apply writes")
    ap.add_argument("--crossing-fills", action="store_true",
                    help="only fill each blank light of a held Times file whose every cell its crossing answers "
                         "give, where those letters make a listed word (or listed words to the clue's count) that "
                         "no other light holds (crossing_fills); --apply writes")
    ap.add_argument("--crossing-misreads", action="store_true",
                    help="only replace the held Times answers CROSSING_MISREADS judged misread at the cell a "
                         "blank light's VLM word crosses, and fill that light with the word where it then "
                         "stands (repair_crossing_misreads); never a blog-keyed file; --apply writes")
    ap.add_argument("--clue-fills", action="store_true",
                    help="only fill the blank lights of each held Times file 1-2 short that their clues solve on the "
                         "held crossings (clue_fills: one wordplay word WordNet links to the definition), recorded "
                         "as our solve (mark_clue_solved); --apply writes")
    ap.add_argument("--annotated-mends", action="store_true",
                    help="only mend the pre-2015 OCR'd Times clue text (and answers) the annotation's notes say the "
                         "scan broke ('docs is a misprint for does', 'the scan repeats pun-', \"'110>' is scan "
                         "debris\"), filed as source_clue_wrong rows, annotation offsets moved; the paper's "
                         "own misprints left; notes giving no edit asked of the scan queue again "
                         "(repair_annotated_mends); --apply writes")
    ap.add_argument("--define", action="store_true",
                    help="with --clue-fills, also the definition-only tier: crossings give all but one letter, "
                         "one listed word fits, WordNet links it (unchecked: it found none on 10-26)")
    ap.add_argument("--workers", type=int, default=1, metavar="N",
                    help="with --uncrossed, classify the grid crops in N processes")
    ap.add_argument("--renumbered", action="store_true",
                    help="only rename the Times puzzles filed one below the title their page prints, "
                         "a solution heading bearing the title out (misnumbered_titles), newest first; "
                         "--apply writes")
    ap.add_argument("--apply", action="store_true",
                    help="write the repairs; without it nothing is written")
    ap.add_argument("--dry-run", action="store_true",
                    help="report only, which is what happens anyway")
    ap.add_argument("--padding-only", action="store_true",
                    help="only take link words out of the wordplay; no other repair")
    ap.add_argument("--learned", action="store_true",
                    help="only the clue-text mends learned from the rereads (clue_repair.learned_mends: "
                         "stray underscore, figure speck, specked count, word stub) of archive.org "
                         "filers' files; no group, solution, padding or older text repair")
    ap.add_argument("--mends", action="store_true",
                    help="the full clue_repair.mend_text (less EXCLUDED_MENDS) on the clue text of archive.org "
                         "filers' files, for files written before its rules existed; no other repair. "
                         "Prints the changes per rule. --samples N shows N random diffs")
    ap.add_argument("--only", nargs="+", metavar="RULE",
                    help="with --mends, run only these clue_repair.mend_steps rules (e.g. stray_ampersand), "
                         "so a new rule's sweep makes no other rule's changes")
    ap.add_argument("--samples", type=int, default=0, metavar="N",
                    help="with --mends, print N random before/after clue texts")
    ap.add_argument("--series", help="one series key: cryptic, quiptic, everyman…")
    ap.add_argument("--from", dest="start", type=int,
                    help="lowest puzzle number to consider")
    ap.add_argument("--to", dest="end", type=int,
                    help="highest puzzle number to consider")
    ap.add_argument("--write-flags", nargs="?", const=str(FLAGS), metavar="PATH",
                    help="write the archive.org files whose word breaks only the print can give "
                         f"(default {FLAGS}): the queue reads those again, and no others for them")
    ap.add_argument("--write-breaks", action="store_true",
                    help=f"rebuild {fetcher.BREAKS} (the word breaks other puzzles print for an answer) and stop")
    return ap


def report_write_breaks():
    settled, mixed = write_breaks()
    print(f"{settled} answers with settled word breaks, {mixed} printed both ways -> {fetcher.BREAKS}")
    return 0


def report_ft_dates(args):
    found = repair_ft_dates(args.apply)
    for n, stored, fixed, clash, why in found:
        print(f"ftcryptic-{n}: dated {stored} ({clash}) -> "
              + (f"{fixed}" if fixed else f"left: {why}"))
    fixed = sum(1 for r in found if r[2])
    print(f"{len(found)} misdated, {fixed} {'redated' if args.apply else 'would be redated'}, "
          f"{len(found) - fixed} left to look at")
    return 0


def report_renumbered(args):
    found = repair_renumbered(args.apply)
    for number, when, title, why in found:
        print(f"times-{number} ({when}): titled No {title} -> " + (f"times-{title}" if why is None else f"left: {why}"))
    moved = [r for r in found if r[3] is None]
    print(f"{len(found)} filed below their title, {len(moved)} {'renamed' if args.apply else 'would be renamed'}"
          + "".join(f", {decade}s {n}" for decade, n in sorted(Counter(r[1].year // 10 * 10 for r in moved).items())))
    return 0


def report_crossing_fills(args):
    got = repair_crossing_fills(args.apply)
    for pid, dated, lid, word in got["filled"]:
        print(f"{pid} ({dated}) {lid}: blank -> {word}")
    for pid, dated, lid, word, why in got["refused"]:
        print(f"{pid} ({dated}) {lid}: {word} left: {why}")
    decade = lambda day: f"{(day or '0000')[:3]}0s"
    verb = "filled" if args.apply else "would be filled"
    print(f"{len({r[0] for r in got['filled']})} puzzle(s), {len(got['filled'])} answer(s) {verb} ("
          + ", ".join(f"{d} {n}" for d, n in sorted(Counter(decade(r[1]) for r in got["filled"]).items()))
          + f"), {len(got['whole'])} made fully answered; left "
          + ", ".join(f"{why} {n}" for why, n in Counter(r[4] for r in got["refused"]).most_common()))
    return 0


def report_crossing_misreads(args):
    got = repair_crossing_misreads(args.apply)
    for pid, dated, lid, was, word in got["replaced"]:
        print(f"{pid} ({dated}) {lid}: {was} -> {word}")
    for pid, dated, lid, word in got["filled"]:
        print(f"{pid} ({dated}) {lid}: blank -> {word}")
    for pid, lid, word, why in got["left"]:
        print(f"{pid} {lid}: {word} left: {why}")
    verb = "" if args.apply else "would be "
    print(f"{len(got['replaced'])} held answer(s) {verb}replaced, {len(got['filled'])} blank(s) {verb}filled, "
          f"{len(got['whole'])} puzzle(s) made fully answered, {len(got['left'])} left")
    return 0


def report_annotated_mends(args):
    got = repair_annotated_mends(args.apply)
    for pid, lid, was, now, kind in got["mended"]:
        print(f"{pid} {lid} [{kind}]: {was!r} -> {now!r}")
    for pid, lid, was, now in got["answers"]:
        print(f"{pid} {lid} [answer]: {was} -> {now}")
    for pid, lid, err in got["refused"]:
        print(f"{pid} {lid}: refused: {err}")
    for pid, lid, note in got["asked"]:
        print(f"{pid} {lid}: reread: {note[:140]}")
    for pid, lid, was, now, why in got["left"]:
        print(f"{pid} {lid}: left {was!r} -> {now!r}: {why}")
    verb = "" if args.apply else "would be "
    print(f"{len({r[:2] for r in got['mended']})} clue(s) {verb}mended ({len(got['mended'])} edits), "
          f"{len(got['answers'])} answer(s) {verb}corrected, {len(got['asked'])} light(s) {verb}asked again "
          f"({got['requests']} request(s) filed), {len(got['refused'])} refused, {len(got['left'])} left")
    return 0


def report_clue_fills(args):
    got = repair_clue_fills(args.apply, define=args.define)
    for pid, dated, lid, word, tier in got["filled"]:
        print(f"{pid} ({dated}) {lid}: blank -> {word} [{tier}]")
    verb = "filled" if args.apply else "would be filled"
    print(f"{len({r[0] for r in got['filled']})} puzzle(s), {len(got['filled'])} answer(s) {verb} ("
          + ", ".join(f"{t} {n}" for t, n in sorted(Counter(r[4] for r in got["filled"]).items()))
          + f"), {len(got['whole'])} made fully answered; left "
          + ", ".join(f"{why} {n}" for why, n in Counter(
              r[4] if not r[4].endswith("fit") else "N listed words fit" for r in got["refused"]).most_common()))
    return 0


def report_side_answers(args):
    got = repair_side_answers(args.apply)
    for pid, lid, word in got["filled"]:
        print(f"{pid} {lid}: blank -> {word}")
    for pid, lid, word, why in got["refused"]:
        print(f"{pid} {lid}: {word or '-'} left: {why}")
    verb = "filled" if args.apply else "would be filled"
    print(f"{got['files']} side copies with answers for a held file short of some; "
          f"{len({r[0] for r in got['filled']})} puzzle(s), {len(got['filled'])} answer(s) {verb} "
          f"({got['blog']} blog-keyed file(s)), {len(got['whole'])} made fully answered; refused "
          + ", ".join(f"{why} {n}" for why, n in Counter(
              "write refused" if r[3].startswith("write refused") else "provenance" if r[3].startswith("provenance")
              else r[3] for r in got["refused"]).most_common()))
    return 0


def report_uncrossed(args):
    blanked = repair_uncrossed(args.uncrossed, args.apply, args.workers)
    for pid, lid, word, rival in blanked:
        print(f"{pid} {lid}: {word} -> blank (the classifier reads {rival})")
    print(f"{len({r[0] for r in blanked})} puzzle(s), {len(blanked)} answer(s) "
          f"{'blanked' if args.apply else 'would be blanked'}")
    return 0


def report_rivals(args):
    filled = repair_rivals(args.apply)
    for pid, lid, word, rival in filled:
        print(f"{pid} {lid}: blank (was {word}) -> {rival}")
    print(f"{len({r[0] for r in filled})} puzzle(s), {len(filled)} answer(s) "
          f"{'filled' if args.apply else 'would be filled'}")
    return 0


def report_unwritten_answers(args):
    filled = repair_unwritten_answers(args.apply)
    for pid, lid, word in filled:
        print(f"{pid} {lid}: blank -> {word}")
    print(f"{len({r[0] for r in filled})} puzzle(s), {len(filled)} answer(s) "
          f"{'filled' if args.apply else 'would be filled'}")
    return 0


def report_foreign_grids(args):
    blanked = repair_foreign_grids(args.apply)
    for pid, lid, word, src in blanked:
        print(f"{pid} {lid}: {word} -> blank (read off {src})")
    print(f"{len({r[0] for r in blanked})} puzzle(s), {len(blanked)} answer(s) "
          f"{'blanked' if args.apply else 'would be blanked'}")
    return 0


def report_misread_names(args):
    blanked = repair_misread_names(args.apply)
    for pid, lid, word in blanked:
        print(f"{pid} {lid}: {word} -> blank")
    print(f"{len({r[0] for r in blanked})} puzzle(s), {len(blanked)} answer(s) "
          f"{'blanked' if args.apply else 'would be blanked'} of {len(MISREAD_NAMES)} listed")
    return 0


def report_lost_answers(args):
    restored, left = repair_lost_answers(args.lost_answers, args.apply)
    for pid, lid, word, sha in restored:
        print(f"{pid} {lid}: blank -> {word} (blanked by {sha})")
    for pid, lid, word, why in left:
        print(f"{pid} {lid}: {word} left blank: {why}")
    print(f"{len({r[0] for r in restored})} puzzle(s), {len(restored)} answer(s) "
          f"{'restored' if args.apply else 'would be restored'}; {len(left)} left blank "
          + ", ".join(f"{why} {n}" for why, n in sorted(Counter(r[3] for r in left).items())))
    return 0


def report_lost_breaks(args):
    restored = repair_lost_breaks(args.lost_breaks, args.apply)
    for pid, lid, was, now in restored:
        print(f"{pid} {lid}: {was!r} -> {now!r}")
    print(f"{len({r[0] for r in restored})} puzzle(s), {len(restored)} count(s) "
          f"{'restored' if args.apply else 'would be restored'}")
    return 0


def report_regressed_clues(args):
    restored = repair_regressed_clues(args.regressed_clues, args.apply)
    for pid, lid, was, now in restored:
        print(f"{pid} {lid}: {was!r} -> {now!r}")
    print(f"{len({r[0] for r in restored})} puzzle(s), {len(restored)} clue(s) "
          f"{'restored' if args.apply else 'would be restored'}")
    return 0


def report_spoiled_clues(args):
    restored = repair_spoiled_clues(args.spoiled_clues, args.apply)
    for pid, lid, was, now in restored:
        print(f"{pid} {lid}: {was!r} -> {now!r}")
    print(f"{len({r[0] for r in restored})} puzzle(s), {len(restored)} clue(s) "
          f"{'restored' if args.apply else 'would be restored'}")
    return 0


# The one-purpose repairs: each runs alone and ends the program, tried in this order.
MODE_REPORTS = (
    ("ft_dates", report_ft_dates),
    ("renumbered", report_renumbered),
    ("crossing_fills", report_crossing_fills),
    ("crossing_misreads", report_crossing_misreads),
    ("annotated_mends", report_annotated_mends),
    ("clue_fills", report_clue_fills),
    ("side_answers", report_side_answers),
    ("uncrossed", report_uncrossed),
    ("rivals", report_rivals),
    ("unwritten_answers", report_unwritten_answers),
    ("foreign_grids", report_foreign_grids),
    ("misread_names", report_misread_names),
    ("lost_answers", report_lost_answers),
    ("lost_breaks", report_lost_breaks),
    ("regressed_clues", report_regressed_clues),
    ("spoiled_clues", report_spoiled_clues),
)


def check_options(ap, args):
    if args.only:
        import clue_repair
        is_word, uses = clue_repair.lexicon()
        names = [n for n, _t in clue_repair.mend_steps("", is_word=is_word, uses=uses)]
        if not args.mends or set(args.only) - set(names):
            ap.error("--only takes --mends and rules of " + ", ".join(names))
        global ONLY_SKIP
        ONLY_SKIP = frozenset(names) - set(args.only)
    if args.series and args.series not in series_meta.SERIES:
        ap.error(f"no series {args.series!r} — " + ", ".join(sorted(series_meta.SERIES)))


def scan_files(args):
    """Repair the selected files; return the tallies the later reports need."""
    # One read per file. Dates are judged against a WHOLE series, so the
    # neighbours of a selected puzzle are collected even when the number range
    # excludes them — a range of ten puzzles cannot say which of the ten is out
    # of line. Only the selected ones are repaired, and only they are reported.
    examined, repaired, by_series, wanted, unsettled = 0, 0, {}, set(), []
    for path in fetcher.puzzle_files():
        series, number = series_meta.parse_id(path.stem)
        if args.series and series != args.series:
            continue
        puzzle = fetcher.read_puzzle_file(path)
        # A book's numbers are this repo's registry order, not a publication
        # sequence, so there is no run of dates for them to climb with.
        if not series_meta.is_book(series):
            by_series.setdefault(series, []).append((number, series_meta.puzzle_day(puzzle)))
        if not in_range(number, args):
            continue
        examined += 1
        wanted.add(path.stem)
        if args.write_flags and read_by_archive_filer(puzzle):
            unsettled.extend(puzzle["id"] for _ in flagged_word_breaks(puzzle)[:1])
        line = repair(path, puzzle, args.apply, args.padding_only, args.learned, args.mends)
        if line:
            repaired += 1
            print(line)
    return examined, repaired, by_series, wanted, unsettled


def report_mends(args):
    for rule, n in sorted(Counter(r for _p, _l, r, _w, _n in MEND_LOG).items()):
        print(f"rule {rule}: {n} clue(s)")
    import random
    for pid, lid, rule, was, now in random.Random(1).sample(MEND_LOG, min(args.samples, len(MEND_LOG))):
        print(f"SAMPLE {pid} {lid} [{rule}]\n   - {was}\n   + {now}")


def report_misfiled(by_series, wanted):
    misfiled = 0
    for series, dated in sorted(by_series.items()):
        for number, (stored, earliest, latest) in sorted(misfiled_dates(dated).items()):
            pid = series_meta.puzzle_id(series, number)
            if pid not in wanted:
                continue
            misfiled += 1
            # The lowest and highest puzzle of a series have a neighbour on one
            # side only, and "between — and 2015-07-25" is not a sentence.
            if earliest is None:
                window = f"no later than {day(latest)}"
            elif latest is None:
                window = f"no earlier than {day(earliest)}"
            else:
                window = f"between {day(earliest)} and {day(latest)}"
            print(f"{pid}: dated {day(stored)}, but its neighbours put it "
                  f"{window} — mis-filed, re-fetch it")
    return misfiled


def report_totals(args, examined, repaired, misfiled, unsettled):
    for why, count in sorted(SKIPPED.items()):
        print(f"padding-like leaf left alone ({why}): {count}")
    if args.write_flags:
        write_flags(args.write_flags, unsettled)
        print(f"{len(unsettled)} archive.org file(s) hold a word-break count the lexicon cannot settle "
              f"-> {args.write_flags}")
    verb = "repaired" if args.apply else "would repair"
    print(f"{examined} file(s) examined, {verb} {repaired}, "
          f"{misfiled} mis-filed date(s) to re-fetch by hand")
    if repaired and not args.apply:
        print("nothing was written — pass --apply")
    return 0


def main(argv):
    ap = build_parser()
    args = ap.parse_args(argv)
    if args.write_breaks:
        return report_write_breaks()
    if args.apply and args.dry_run:
        ap.error("--apply and --dry-run say opposite things; pass one")
    for flag, report in MODE_REPORTS:
        if getattr(args, flag):
            return report(args)
    check_options(ap, args)
    examined, repaired, by_series, wanted, unsettled = scan_files(args)
    if args.mends:
        report_mends(args)
        by_series, wanted = {}, set()  # a mends run says nothing of dates
    misfiled = report_misfiled(by_series, wanted)
    return report_totals(args, examined, repaired, misfiled, unsettled)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
