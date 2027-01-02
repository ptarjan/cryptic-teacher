#!/usr/bin/env python3
"""File a puzzle: every mend and refusal (prepared), the disk half that ends in its shim (write_puzzle_file),
merging annotations into a refetch, and the reprint and book yields."""

import atexit
import importlib
import json
import os
import subprocess
import sys
from pathlib import Path

import batched_rows  # a magic square clued in batches
import index_marks  # names entered as marks, two squares to a label
import boilerplate  # the paper's publishing notes in the preamble; see tools/boilerplate.py
import corroborate  # every other source we hold; see tools/corroborate.py
import dashes  # and one spelling of a dash and an ellipsis; see tools/dashes.py
import definitions  # where each definition sits in its clue; see tools/definitions.py
import deleted_paths  # the commit that last deleted a path; see tools/deleted_paths.py
import errata  # a paper's corrections in the preamble; see tools/errata.py
import label_words  # the label words kept out of a leader's clue; see tools/label_words.py
import listed_routes  # squares exchanged between two lists; see tools/listed_routes.py
import leading_quote  # and no stray quote or leaked number at an OCR clue's start; see tools/leading_quote.py
import paper_notes  # our note of what the paper got wrong; see tools/paper_notes.py
import full_squares  # squares that take several letters; see tools/full_squares.py
import preamble_grants  # the special instructions held, printed or described; see tools/preamble_grants.py
import provenance  # where each puzzle came from; see tools/provenance.py
import punctuation  # the marks no print breaks; see tools/punctuation.py
import puzzle_paths  # where each file lives; see tools/puzzle_paths.py
import puzzle_schema  # the file's shape and presence rule; see tools/puzzle_schema.py
import quotes  # clue text is stored with straight quotes; see tools/quotes.py
import reprints  # a book and a paper printing one puzzle; see tools/reprints.py
import series as series_meta  # what each series IS; see tools/series.py
import small_print  # the page's competition small print in a clue; see tools/small_print.py
import square_sums  # a magic square whose clues are sums on its squares
import square_values  # squares that hold a value of several characters
import style_profile  # its bands, which the views in an index row depend on
import clue_index as clue_store  # its store by itself, for one rewrite
from clue_index import THRESHOLD, ClueIndex, StoredClueIndex, clue_keys # which puzzles share clues
from group_repair import order_groups
import groups
from groups import entry_id
from json_merge import dump_lines, puzzle_text, write_atomic  # every puzzle file's layout, written whole or not at all
from puzzle_io import (
    CLUE_KEYS, RECHECK, RECHECK_PREAMBLE, WITHHELD, clue_words, clued, clues_by_id, has_words, puzzle_is_solved,
    quoted, read_puzzle_file, withheld_recorded, written_against)
from puzzle_paths import puzzle_files
from shims import write_shim
from source_rows import (
    clue_rivals, corrected_clue, high_figures_stated, mend_found_words, drop_stale_breaks, mend_left_counts, mend_printed_counts, number_clues,
    alphabet_clued, alphabet_titled, blocks_stated, numbers_stated, put_back, refresh_rows, set_back_lights, source_clue, source_row)

ROOT = Path(__file__).resolve().parent.parent


def quoted_in(clue):
    """Whether a light's further printed clue (an `alsoClued` item) still has every word its annotation quotes."""
    return not clue.get("annotation") or all(q in (clue.get("text") or "") for q in quoted(clue["annotation"]))


def drop_stale_annotations(puzzle, *written):
    """`puzzle` without each annotation whose clue text has changed, since the
    first of `written` (written_against) holding that same annotation, to
    other words, or to text missing a phrase the annotation quotes. The entry
    goes back to the annotate backlog (annotate_check's annotateOnly) rather
    than reaching disk explained by words its clue does not have. New text
    that is SOURCE_CLUE_WRONG's correction of the old (a scan's slip mended,
    repair_fetched --annotated-mends) keeps an annotation quoting none of the
    mended words, as validate_annotations.check_clue_unchanged lets it stand."""
    entries = []
    for e in puzzle.get("entries") or []:
        ann, text = e.get("annotation"), (e.get("clue") or {}).get("text") or ""
        before = next((w[entry_id(e)][1] for w in written
                       if entry_id(e) in w and w[entry_id(e)][0] == ann), text)
        corrected = (clue_words(source_clue(puzzle.get("id"), entry_id(e), before)) == clue_words(text)
                     and corrected_clue(puzzle.get("id"), entry_id(e)) is not None)
        if text != before and ((clue_words(text) != clue_words(before) and not corrected)
                               or not all(q in text for q in quoted(ann))):
            e = {k: v for k, v in e.items() if k != "annotation"}
        if any(not quoted_in(clue) for clue in e.get("alsoClued") or ()):    # the other clues of a light they share
            e = {**e, "alsoClued": [clue if quoted_in(clue) else {k: v for k, v in clue.items() if k != "annotation"}
                                    for clue in e["alsoClued"]]}
        entries.append(e)
    return {**puzzle, "entries": entries}


def generator_of(path):
    """The tool source.acquiredBy already names as the acquirer, or the default for a
    new file.

    This records what ACQUIRED the puzzle, which is a fact about the fetcher and
    not about whichever tool most recently rewrote the annotations inside it.
    Restamping it destroys the acquisition record, so preserving is the
    DEFAULT below, so a caller cannot silently
    relabel a puzzle by forgetting an argument; a fetcher that really is the
    acquirer says so explicitly.

    source.acquiredBy is the record, and the only one: provenance.acquired_by()
    checks it against the tools that can fetch from the series and host, so a
    caller's string cannot relabel it as an impossible one.
    """
    if not path.exists():
        return "tools/fetch_puzzle.py"
    source = read_puzzle_file(path).get("source") or {}
    return source.get("acquiredBy") or "tools/fetch_puzzle.py"


def committed_copy(puzzle):
    """The puzzle's file as last committed, or None: what a puzzle that was
    deleted and is being filed again looked like before. That is HEAD's copy,
    or for a file deleted in an earlier commit, the copy that commit removed."""
    path = puzzle_paths.file_for(puzzle)
    if path is None or not path.is_relative_to(ROOT):
        return None
    rel = path.relative_to(ROOT).as_posix()
    out = subprocess.run(["git", "-C", str(ROOT), "show", f"HEAD:{rel}"],
                         capture_output=True, text=True)
    if out.returncode != 0:
        gone = deleted_paths.last_deletion(
            ROOT, rel, puzzle_paths.PUZZLE_DIR.relative_to(ROOT).as_posix())
        if gone:
            out = subprocess.run(["git", "-C", str(ROOT), "show", f"{gone}^:{rel}"],
                                 capture_output=True, text=True)
    try:
        return json.loads(out.stdout) if out.returncode == 0 else None
    except ValueError:
        return None


def keep_reading(old, puzzle):
    """Give `puzzle` the held file's `preambleGrants` while its preamble (or the report of it) and theme clue are
    the ones they were read from."""
    if old is None or "preambleGrants" not in old:
        return
    if all(puzzle.get(k) == old.get(k) for k in ("preamble", "preambleReport", "themeClue")):
        puzzle.setdefault("preambleGrants", old["preambleGrants"])
    elif puzzle.get("preambleGrants") == old["preambleGrants"]:
        puzzle.pop("preambleGrants")


def lay_reading(puzzle):
    """Give `puzzle` the reading PREAMBLE_ROWS holds of the preamble it carries. One built from its clues alone
    brings its preamble and no reading, and its hints were refused for want of it (book-9053). What the row reads out of
    the preamble beside the grants (the names of notes, the bases a grid is entered in: listener-3329) goes on with it."""
    row = PREAMBLE_ROWS.get(puzzle["id"], {})
    if puzzle.get("preamble") and row.get("preamble", puzzle["preamble"]) == puzzle["preamble"]:
        for key in ("preambleGrants", "noteNames", "numberBases"):
            if key in row:
                puzzle.setdefault(key, row[key])


def recheck_for_preamble(old, puzzle):
    """A preamble filed or changed by this write marks the standing withheld clues of `puzzle` `recheck`
    (tools/recheck_withheld.py): the note may explain what stopped them. Once per change, since the run that
    withholds one again writes a record without the mark. A change of spacing or punctuation alone is none."""
    words = lambda p: "".join(c for c in preamble_grants.stated(p).lower() if c.isalnum())
    if old is None or not words(puzzle) or words(puzzle) == words(old):
        return
    import recheck_withheld  # here, not at the top: it is a tool that imports this module
    for _, e in clues_by_id(puzzle):
        if recheck_withheld.refusal(e, puzzle) is None:
            e[WITHHELD] = {**e[WITHHELD], RECHECK: RECHECK_PREAMBLE}


#: What a write imports only as it needs it: most of this module's importers never write, and many of these import it.
LATE = ("annotation", "answer_typo", "blog_store", "book_twins", "clue_answer_fit", "clue_repair", "clue_text",
        "clues_only", "grid_halfturn", "indicator_doubt", "interleaved", "key_fit", "link_see_pointers", "ocr_clues",
        "peer_puzzles", "puzzle_integrity", "recheck_withheld", "renamed_ids", "reprint_rows", "shape_queue",
        "validate_annotations")


def load():
    """Import all a write needs, for a process that must be able to write later whatever happens to the code on
    disk meanwhile (claude_call.run)."""
    for name in LATE:
        importlib.import_module(name)


def prepared(path, puzzle, generator=None, dry_run=False, awaits=True, yielded=None):
    """`puzzle` as write_puzzle_file would file it at `path`: every mend made and every refusal raised, and nothing
    written but the corroboration ledger (not even that with `dry_run`). `generator` and `awaits` are
    write_puzzle_file's. A list given as `yielded` gets the book files that give way to this puzzle
    (check_not_copy), which the writer retires once it is written."""
    # The file is named by the id, and the id carries the series, so two papers
    # that reach the same number cannot land on the same file — the collision is
    # impossible rather than guarded against. This assert is the one thing left
    # that could break that: a caller writing a puzzle under another id's name.
    path = Path(path)
    assert path.name == f"{puzzle['id']}.json", (
        f"{path.name} is not where {puzzle['id']} goes — that is "
        f"{puzzle['id']}.json. Ask puzzle_path() for it.")
    corpus = puzzle_paths.in_corpus(path)
    held = puzzle_paths.find(puzzle["id"]) if corpus else (path if path.exists() else None)
    old = read_puzzle_file(held) if held else None
    generator = generator or generator_of(held or path)
    # A flag no longer asked or stored goes from every clue of a puzzle written (annotation.RETIRED_FLAGS),
    # and from the held copy it is compared with: an annotation carried unchanged must still equal the held one.
    import annotation
    annotation.drop_retired_flags(puzzle)
    if old is not None:
        annotation.drop_retired_flags(old)
    # A clue its source_clue_wrong row corrects is not set back to the reading the row corrects, whichever writer brings it. The
    # rows are the disk's as it is now, not as this process first read them. To undo a row, drop the row first.
    refresh_rows()
    if old is not None:
        rows = {entry_id(e): row for e in old.get("entries") or () if (row := source_row(puzzle["id"], entry_id(e)))}
        if back := set_back_lights(old, puzzle, rows):
            print(f"{puzzle['id']}: {', '.join(back)} kept as printed, not as first read (source_clue_wrong)", file=sys.stderr)
            puzzle = put_back(old, puzzle, back)
    # The held clues the writer keeps as they are (kept_held_clues, below).
    kept = kept_clues(old, puzzle)
    # What each annotation was written for: the held file's words, or the
    # writer's own for one it wrote now.
    written = (written_against(old) if old is not None else {}), written_against(puzzle)
    # Every write to the corpus is corroborated against the other sources we
    # hold for the puzzle, here, so that a new fetcher cannot skip it. Only the
    # real corpus: the caches describe the real puzzles and the ledger records
    # them, so a fixture written anywhere else is neither looked up nor ledgered.
    # See tools/corroborate.py.
    # A linked answer's lights in the order that reads as words, before the
    # sources are compared against the joined answer.
    puzzle = order_groups(puzzle)
    # A count the paper printed wrong: the answer's breaks are the intended one's.
    puzzle = mend_printed_counts(puzzle)
    # A clue with the next clue's number and words spliced onto its end loses them.
    puzzle = mend_spliced_clues(puzzle)
    # A clue that has its words now is no longer one the paper printed none for.
    puzzle = mend_found_words(puzzle)
    # The page's competition small print read into a clue goes (tools/small_print.py).
    small_print.mend(puzzle)
    # A puzzle built fresh from a page names its `series` and `name`; the file
    # stores neither, only the prize/title/label facts display_name needs.
    if "series" in puzzle or "name" in puzzle:
        puzzle = {**{k: v for k, v in puzzle.items() if k not in ("series", "name")},
                  **series_meta.name_facts(puzzle)}
    # The setter's instructions recorded for this puzzle (PREAMBLE_ROWS) go on
    # whatever rewrites it: a page reader brings clues and no preamble.
    row = PREAMBLE_ROWS.get(puzzle.get("id"), {})
    if corpus and (not puzzle.get("preamble") or (row.get("preambleReport") or {}).get("beside")):
        puzzle = {**puzzle, **{k: row[k] for k in ("preamble", "preambleReport", "themeClue", "preambleGrants")
                               if row.get(k) and not puzzle.get(k)}}
    # Our note of the paper's error is paper_notes' alone.
    if corpus:
        puzzle = {k: v for k, v in puzzle.items() if k != "paperErrorNote"}
        if note := paper_notes.of(puzzle["id"]):
            puzzle["paperErrorNote"] = note
    # A printed wording replaces a description of it.
    preamble_grants.drop_replaced(puzzle)
    # A paper's publishing notes in the preamble go, and its erratum fixes
    # its clue, whoever wrote the file: tools/boilerplate.py, tools/errata.py.
    boilerplate.apply(puzzle)
    errata.apply(puzzle)
    listed_routes.mend(puzzle)
    # A Listener whose clues are sums, or whose preamble says every entry is a number, is a numerical: flagged here, once
    # its preamble is on it, whichever reader filed it, and no hint run gets it.
    if series_meta.of(puzzle) == "listener" and (number_clues(puzzle) or numbers_stated(puzzle)):
        puzzle["numeric"] = True
    # So with a magic square whose clues come in batches, a row each, and its squares hold whole numbers.
    batched_rows.lay(puzzle)
    # And one whose labels are squares, for names that go in in a form the puzzle explains.
    index_marks.lay(puzzle)
    # Or whose clues are sums on its squares, whole numbers and halves.
    square_sums.lay(puzzle)
    # Or whose preamble has 10 and 11 as digits of the duodecimal scale.
    square_values.lay(puzzle)
    # And the figures above nine its preamble says its squares hold.
    if puzzle.get("numeric") is True and "squaresHold" not in puzzle and (high := high_figures_stated(puzzle)):
        puzzle["highFigures"] = high
    # So with one whose title is the language it is answered in ("Greek"), or one of whose clues proves it.
    if series_meta.of(puzzle) == "listener" and "alphabet" not in puzzle and (named := alphabet_titled(puzzle) or alphabet_clued(puzzle)):
        puzzle["alphabet"] = named
    # And one whose preamble says squares of its open grid are black.
    if series_meta.of(puzzle) == "listener" and blocks_stated(puzzle):
        puzzle["blocksToAdd"] = True
    # The reading of a preamble stays with that preamble, whatever writer rewrites the file; a
    # changed one is read again (tools/read_preamble.py).
    keep_reading(old, puzzle)
    if corpus:
        lay_reading(puzzle)
    # What the code has since learnt to read of it goes on beside it.
    if late := preamble_grants.behind(puzzle):
        puzzle["preambleGrants"] = [*puzzle["preambleGrants"], *late]
    # A puzzle awaiting its preamble awaits it until one is filed, whatever
    # writer rewrites it; then it is annotated again.
    # A themeClue stands in for the preamble (tools/file_preambles.py).
    # Nor does one of a paper and year that printed clues with no definition (wordplayOnly) await any.
    if (preamble_grants.stated(puzzle) or puzzle.get("themeClue")
            or style_profile.of(puzzle).allows_flag("wordplayOnly")):
        puzzle.pop("awaitsPreamble", None)
    elif awaits and old is not None and old.get("awaitsPreamble") is True:
        puzzle["awaitsPreamble"] = True
    if path.resolve().is_relative_to((ROOT / "puzzles").resolve()):
        if dry_run:
            import tempfile
            with tempfile.TemporaryDirectory() as scratch:
                puzzle = corroborate.corroborate(puzzle, ledger=Path(scratch) / "ledger.json")
        else:
            puzzle = corroborate.corroborate(puzzle)
    # Whatever changed a clue's text (the writer's re-read, an erratum, the
    # corroborated reading above), an annotation written for the old words
    # does not reach disk on the new ones.
    # Clue text is stored with straight quotes, whoever served it curled, and
    # that comes FIRST: a re-fetch serving "resident’s" for our stored
    # "resident's" is the same clue, not a changed one, and judged curly it
    # failed the quoted-phrase test below and lost the annotation of every clue
    # with an apostrophe (cryptic-30140, stripped and re-annotated in a loop).
    puzzle = quotes.straighten(puzzle)
    puzzle = drop_stale_annotations(puzzle, *written)
    # The count a scan reader left on a clue's words goes; no filer's reading keeps it (enumeration.left_count).
    # A puzzle built fresh from a page names no channel yet (provenance.stamp gives it below): the generator's is the one.
    puzzle = mend_left_counts(puzzle, generator)
    # A puzzle built fresh from a page names only its url; the file's own
    # source says when it was acquired, and re-fetching it does not change
    # that. The old answers' origin is carried under whatever solutions the
    # writer gives, so a replaced model fill is remembered (provenance.derive),
    # and the hints' credits so hints merged back in keep them. The old
    # solution detail is not: a writer that keeps the old answers carries it.
    if old is not None:
        puzzle = {**puzzle, "source": {**(old.get("source") or {}),
                                       **(puzzle.get("source") or {})}}
        puzzle["solutions"] = {
            **provenance.drop_solution_detail(old)["solutions"],
            **(puzzle.get("solutions") or {})}
        if "annotatedBy" not in puzzle and old.get("annotatedBy"):
            puzzle["annotatedBy"] = old["annotatedBy"]
    # A light the paper printed is no second-solve's or re-solve's: the print settles what those records doubted, so a
    # re-read that brings printed answers to a model-solved puzzle is written, not refused whole by provenance.check.
    if isinstance((puzzle.get("solutions") or {}).get("printed"), dict):
        puzzle = {**puzzle, "solutions": {k: (dict(v) if isinstance(v, dict) else v)
                                          for k, v in puzzle["solutions"].items()}}
        provenance.drop_second_looks(puzzle)
    # The arrival date only ever moves earlier. A writer's puzzle can carry a
    # later one (a cache copy stamped the day it was read), and a puzzle
    # deleted and filed again has no file on disk, only its committed copy.
    prior = old if old is not None else (committed_copy(puzzle) if corpus else None)
    dates = [d for d in ((prior or {}).get("source", {}).get("acquiredOn"),
                         (puzzle.get("source") or {}).get("acquiredOn"))
             if provenance.ISO_DATE.fullmatch(d or "")]
    if dates:
        puzzle = {**puzzle, "source": {**(puzzle.get("source") or {}),
                                       "acquiredOn": min(dates)}}
    # Every write of a puzzle file records where the puzzle came from, here,
    # rather than in each tool that writes one. See
    # provenance.stamp.
    puzzle = provenance.stamp(puzzle, generator)
    # The label words a scan's reader left at the head of a linked leader's clue go. After the stamp: a puzzle
    # filed fresh names its channel only there, and cut before it, nothing was cut (nation-697, nation-599).
    puzzle = label_words.mended(puzzle)
    # An OCR channel's clue is written with punctuation's certain mends made
    # ("by.clever", "''" for '"'), whoever read it; what is left is refused
    # below (puzzle_integrity.check_new_punctuation).
    if (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS and punctuation.faulted(puzzle):
        puzzle = json.loads(json.dumps(puzzle))
        punctuation.mend_puzzle(puzzle)
    # Clue text spells the house dash " \u2014 " and ellipsis "\u2026", offsets moved.
    puzzle = dashes.normalise(puzzle)
    # An OCR clue opens with a quote only when it is a quotation: a stray one,
    # or a clue number leaked after it, goes (tools/leading_quote.py).
    puzzle = leading_quote.normalise(puzzle)
    # A leader whose clue opens "With 66 across" over a bare "See 22" light is one answer: every writer links it.
    import link_see_pointers  # lazy: most of this module's importers never write
    link_see_pointers.link_heads(puzzle)
    # Word breaks we laid on a grid-given count go when the answer they were laid for does.
    puzzle = drop_stale_breaks(puzzle)
    # An absent key means empty, so no writer can put a null or an empty value
    # on disk: tools/puzzle_schema.py.
    puzzle = puzzle_schema.prune(puzzle)
    # A kept annotation follows a clue text that changed (a reread's new dash): its wordplay
    # offsets move with the words, as set_clue_text moves them.
    puzzle = definitions.carry_changed_texts(old, puzzle)
    # Writers name a definition's words; its offset in the clue is computed.
    puzzle = definitions.place_puzzle(puzzle)
    # `asymmetric` stays with the grid it was confirmed for, whatever writer rewrites the file, and comes
    # over from the clues-only record of a puzzle filed with its grid (tools/grid_halfturn.py carry).
    import clues_only  # lazy: it imports this module
    import grid_halfturn
    grid_halfturn.carry(prior, puzzle, clues_only.read(puzzle["id"]) if corpus and prior is None else None)
    # So do the squares that take several letters, and the answers cut to fit them.
    full_squares.carry(prior, puzzle)
    # A clue line that is only "See N" carries on line N's answer (groups.link_pointed_lines).
    import groups
    groups.link_pointed_lines(puzzle)
    # Every object's keys in the schema's order, so no writer's order survives.
    puzzle = puzzle_schema.order(puzzle)
    puzzle = kept_held_clues(old, puzzle, kept)
    # A `spelling` held on a light with no answer becomes derived once a solve brings one.
    puzzle_schema.drop_carried_spellings(old, puzzle)
    recheck_for_preamble(old, puzzle)
    # Every write goes through the corpus sweep's per-puzzle checks, so no
    # fetcher can write what tools/puzzle_integrity.py would report.
    import puzzle_integrity  # lazy: it imports this module
    puzzle_integrity.refuse_bad_write(puzzle, old)
    # Nor what its cross-file DATE check would: a date out of order with the
    # puzzles filed either side, or a filed puzzle moved to a later reprint.
    if corpus:
        puzzle_integrity.refuse_misdated_write(puzzle, old)
    # A new id is refused when its clues are another held puzzle's, whichever
    # filer wrote it, and every corpus write enters the index, so a second
    # copy filed by the same run is refused too.
    # An unsolved, unannotated book file of its clues gives way (unsolved_book_yields): retired once this is written.
    if corpus and held is None:
        try:
            gone = check_not_copy(puzzle, record=not dry_run, index=dry_index() if dry_run else None)
        except (LookupError, clue_store.sqlite3.Error) as err:
            if not dry_run:
                raise
            print(f"clue index store: {err}; listing the corpus instead", file=sys.stderr)
            gone = check_not_copy(puzzle, record=False)
        if yielded is not None:
            yielded.extend(gone)
    if corpus and old is not None:
        check_not_become_copy(old, puzzle)
    return puzzle


FORM_PARKED = puzzle_paths.ROOT / "tools" / "data" / "form_parked.json"  # scan_queue reads it as its own


def unpark(pid, path=None):
    """Drop `pid`, now filed, from the puzzles parked for want of a form to show them in (form_parked.json): no puzzle is
    both. True when it had a row; tools/commit_puzzles.sh commits the list with the puzzle."""
    path = path or FORM_PARKED
    parked = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    if parked.pop(pid, None) is None:
        return False
    write_atomic(path, dump_lines(parked))
    return True


def write_puzzle_file(path, puzzle, generator=None, dry_run=False, awaits=True):
    """Write `puzzle` and its shim; return the path written. Every mend and refusal is prepared()'s.

    awaits=False lets the write drop `awaitsPreamble` with no preamble filed
    (tools/await_preamble.py --withhold); any other writer keeps the mark.

    dry_run runs every check and refusal exactly as a write would, then returns
    the path without writing a file, shim, index entry, ledger line or book
    twin: a caller's count of what would file is the real run's count.

    A grade of this puzzle (grade_model_fill) stands only with the file: its misses are in
    tools/data/blind_misses.json while the write is judged, and a write that raises before the file is
    replaced puts the puzzle's former row back (ungrade).

    Inside the corpus the caller's path names the puzzle, not the place: the
    file goes where puzzle_paths.file_for() puts it, and any copy of the same
    id in another year folder is removed, so a corrected date moves the file
    and no writer can file a puzzle under the wrong year. Outside it (fixtures,
    a fetcher's --out-dir) the path is used as given."""
    path = Path(path)
    if dry_run:
        prepared_puzzle = prepared(path, puzzle, generator, dry_run, awaits, [])
        return puzzle_paths.file_for(prepared_puzzle) if puzzle_paths.in_corpus(path) else path
    pid = puzzle.get("id")
    _lay_grade(pid, puzzle)
    try:
        dest = _write_judged(path, puzzle, generator, awaits)
    except BaseException:
        ungrade(pid)    # nothing once the file is written (_write_judged settles the grade there)
        raise
    return dest


def _write_judged(path, puzzle, generator, awaits):
    """write_puzzle_file's write, its grade's misses in the ledger."""
    yielded = []
    puzzle = prepared(path, puzzle, generator, False, awaits, yielded)
    corpus = puzzle_paths.in_corpus(path)
    held = puzzle_paths.find(puzzle["id"]) if corpus else (path if path.exists() else None)
    dest = puzzle_paths.file_for(puzzle) if corpus else path
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Whole or not at all: a long job's checkpoint (tools/durable.sh) commits
    # the corpus while its writer is still filing, and a kill mid-write must
    # not leave half a file for the next start to salvage.
    text = puzzle_text(puzzle)
    clues_were = clue_store.keys_in(held) if held else None
    write_atomic(dest, text)
    _GRADES.pop(puzzle["id"], None)    # on disk, so its misses stand whatever the steps below meet
    if corpus and puzzle_paths.PUZZLE_DIR == puzzle_paths.ROOT / "puzzles" and clues_were != clue_keys(puzzle):
        clue_store.keep(text)   # another process's rewrite is judged against it before it is committed
    if held and held.resolve() != dest.resolve():
        held.unlink()
    # A puzzle filed with its grid leaves the clues-only state: one id, one
    # state (tools/clues_only.py).
    if corpus:
        import clues_only  # lazy: it imports this module
        if (waiting := clues_only.find(puzzle["id"])) is not None:
            waiting.unlink()
        if held is None and puzzle_paths.PUZZLE_DIR == puzzle_paths.ROOT / "puzzles":
            unpark(puzzle["id"])
        if held is None or (_CLUE_INDEX is not None
                            and _CLUE_INDEX_DIR[0] == puzzle_paths.PUZZLE_DIR):
            clue_index().add(puzzle["id"], puzzle)
        for other, other_path in yielded:
            if is_book(other):
                retire_yielded_book(other, other_path, puzzle["id"])
            else:   # a Canberra reprint held before its original (check_not_copy)
                fold_held_reprint(other, other_path, dest)
    # The browser cannot fetch() off file:// (README: the site runs from disk),
    # so it is fed a generated script instead. Written here as well as by
    # --reindex because a fetcher that has just rewritten a puzzle must not
    # leave the copy the site loads showing yesterday's.
    write_shim(dest, puzzle)
    return dest


def kept_clues(old, puzzle):
    """{light: clue text} of each OCR clue (provenance.OCR_CHANNELS) `puzzle` keeps word for word
    from the held file `old`: a writer merging answers into it, or mending another clue."""
    if old is None or (puzzle.get("source") or {}).get("retrievedFrom") not in provenance.OCR_CHANNELS:
        return {}
    def text(e):
        clue = e.get("clue")
        return clue.get("text") if isinstance(clue, dict) else None
    was = {(e.get("number"), e.get("direction")): text(e) for e in old.get("entries") or ()}
    return {(e.get("number"), e.get("direction")): text(e) for e in puzzle.get("entries") or ()
            if text(e) and was.get((e.get("number"), e.get("direction"))) == text(e)}


def kept_held_clues(old, puzzle, kept):
    """`puzzle` with each clue of `kept` (kept_clues: one the writer gave as `old` holds it) that this
    write's own mends changed into one the write gate refuses as new (punctuation.gate_refuses: a
    stop dropped from "one . , owner" leaving "one , owner"; a run of spaces cut from "Gaping ,
    mouth heartily  taking" leaving a spaced comma) put back as `old` holds it, its annotation too.
    The held words pass the gate, so the write stands; mended, it was refused whole, the answers it
    merged with it (10-25: 17 Times grids). The clue stays due for its re-read (edition_commit.strayed)."""
    if not kept:
        return puzzle
    was = {(e.get("number"), e.get("direction")): e for e in old.get("entries") or ()}
    back = []
    for i, e in enumerate(puzzle.get("entries") or ()):
        key = (e.get("number"), e.get("direction"))
        clue = e.get("clue")
        if key in kept and isinstance(clue, dict) and clue.get("text") != kept[key] and punctuation.gate_refuses(clue):
            back.append((i, key))
    if not back:
        return puzzle
    puzzle = json.loads(json.dumps(puzzle))
    for i, key in back:
        e, h = puzzle["entries"][i], was[key]
        e["clue"] = json.loads(json.dumps(h["clue"]))
        if h.get("annotation") and h.get("solution") == e.get("solution"):
            e["annotation"] = json.loads(json.dumps(h["annotation"]))
    return puzzle


def mend_spliced_clues(puzzle):
    """`puzzle` with a neighbouring clue's words cut from the end of any clue
    that ends in another light's number and that light's clue (the source's
    cut ran one into the next; clue_repair.spliced says which, and only the
    unambiguous are cut). Run on every write, any channel; the same rule
    puzzle_integrity.check_new_spliced refuses by."""
    import clue_repair
    entries = puzzle.get("entries") or []
    cut = {}
    for i, e in enumerate(entries):
        text = (e.get("clue") or {}).get("text") if isinstance(e.get("clue"), dict) else None
        if text and (new := clue_repair.spliced(text, clue_rivals(entries, e))) != text:
            cut[i] = new
    if not cut:
        return puzzle
    return {**puzzle, "entries": [
        {**e, "clue": {**e["clue"], "text": cut[i]}} if i in cut else e
        for i, e in enumerate(entries)]}


def merge_annotations(new_puzzle, old_puzzle):
    """Carry our own work across a re-fetch: annotations always, and a model's
    solved grid until the paper publishes its own.

    A prize puzzle can be solved here before its answers are out (see
    tools/apply_solution.py), and refresh_unsolved re-fetches it every night
    until they are. Without the carryover each of those nightly re-fetches
    would wipe the fill and the annotations written off it; with it, the day
    the official key appears it simply replaces the model's, the unofficial
    marker comes off, and the differences get printed — which is the only
    grading of a blind solve that ever happens automatically.

    Where the puzzle came from and who wrote the hints are carried by
    write_puzzle_file from the file it replaces."""
    # The hand-written note on a blank clue: it has no words for a model to
    # read, so its explanation can only come from a person. Carry it, or a
    # re-fetch silently drops the one sentence that makes that clue make sense.
    notes = {entry_id(e): e["clue"].get("missingNote") for e in old_puzzle.get("entries", [])}
    for e in new_puzzle["entries"]:
        if notes.get(entry_id(e)):
            e["clue"]["missingNote"] = notes[entry_id(e)]
    # A clue the puzzle's own device redacted stays redacted (its words are not in any copy), and one marked as
    # printed but not held, or as printed without a clue, stays so until a copy with its words comes.
    for mark in ("redacted", "unsourced", "unprinted"):
        marked = {entry_id(e) for e in old_puzzle.get("entries", []) if e["clue"].get(mark)}
        for e in new_puzzle["entries"]:
            if entry_id(e) in marked and not has_words(e["clue"].get("text") or ""):
                e["clue"] = {**{k: v for k, v in e["clue"].items() if k != "text"}, "missing": True, mark: True}

    carry_recovered_clues(new_puzzle, old_puzzle)

    # With the recovered clues back, an annotation crosses only to the same
    # words: a clue the paper corrected is re-annotated, not explained by notes
    # quoting the text it replaced. The fetched clues take the stored spelling of
    # a dash and an ellipsis first: an annotation quotes that spelling, its
    # offsets count it, and one carried onto the page's own " – " is dropped at
    # the write as quoting words the clue has not got.
    new_puzzle["entries"] = dashes.normalise(new_puzzle)["entries"]
    old = {entry_id(e): e for e in old_puzzle.get("entries", [])}
    for e in new_puzzle["entries"]:
        held = old.get(entry_id(e))
        if not held or clue_words(held["clue"].get("text", "")) != clue_words(e["clue"].get("text", "")):
            continue
        if held.get("annotation") is not None:
            e["annotation"] = held["annotation"]
        elif withheld_recorded(held):
            # Or the clue is bought again. An answer that changes ends the note (withheld_recorded).
            e[WITHHELD] = held[WITHHELD]
    carry_shared_hints(new_puzzle, old_puzzle)

    # A waiver a solve filed (`digits`, `symbols`, `figuresAsLetters`, `alphabet`, `respelt`) and the preamble it stands on: no fetch states the flag,
    # and the kept fill is refused without it.
    for key in ("digits", "symbols", "sharedSigns", "unannouncedSigns", "figuresAsLetters", "alphabet", "respelt"):
        if old_puzzle.get(key) and not puzzle_is_solved(new_puzzle):
            new_puzzle[key] = old_puzzle[key]
            new_puzzle["preamble"] = new_puzzle.get("preamble") or old_puzzle.get("preamble")

    was_model = "model" in provenance.solution_detail(old_puzzle)
    if not was_model:
        return None
    official = puzzle_is_solved(new_puzzle)
    if not official:
        # Paper still silent — keep the fill and stay flagged.
        for e in new_puzzle["entries"]:
            kept = old.get(entry_id(e)) or {}
            if not e.get("solution") and kept.get("solution"):
                e["solution"] = kept["solution"]
                if kept.get("alteration"):
                    e["alteration"] = kept["alteration"]
        new_puzzle["solutions"] = old_puzzle["solutions"]
        return None
    return grade_model_fill(new_puzzle, provenance.model_answers(old_puzzle), held=old_puzzle)


def carry_shared_hints(new_puzzle, old_puzzle):
    """Give each further clue of a light that holds several answers (`alsoClued`), and each answer of a clue line that
    leads to several (`alsoAnswers`), the hint `old_puzzle` has for the same words, in place."""
    def words(clue):
        return clue_words(clue.get("text") or "")

    def give(new, held):
        for key in groups.HINT_KEYS:
            if key in held and not any(k in new for k in groups.HINT_KEYS):
                new[key] = held[key]
    old = {entry_id(e): e for e in old_puzzle.get("entries") or ()}
    for e in new_puzzle["entries"]:
        for clue in e.get("alsoClued") or ():
            for held in (old.get(entry_id(e)) or {}).get("alsoClued") or ():
                if words(held) == words(clue):
                    give(clue, held)
    for line, held in zip(new_puzzle.get("offGrid") or (), old_puzzle.get("offGrid") or ()):
        if line.get("alsoAnswers") and words(line["clue"]) == words(held["clue"]):
            for new, was in zip([line, *line["alsoAnswers"]], [held, *(held.get("alsoAnswers") or ())]):
                give(new, was)


def carry_recovered_clues(new_puzzle, old_puzzle):
    """Keep clue text a re-fetch would replace with nothing.

    The Guardian's crossword data for its 2005-08 PRIZE puzzles carries the grid
    and the answers and no clue text at all — the clues were published as prose
    on the paper's old site, which the puzzle page still links to ("click here
    to see the clues"), and they were never folded back into the data. Fetching
    one therefore writes a grid with no puzzle in it, which is what
    tools/puzzle_integrity.py's "all N clues are blank" reports.

    That is not a routing mistake and cannot be fixed by asking for a different
    URL: /crosswords/cryptic/<n> 404s for every one of them, and
    /crosswords/prize/<n> — the right page, the one whose number and date match
    — is the page serving the blanks.

    So the recovery is by hand, off those linked pages, and this is what keeps
    it: an entry whose stored clue has words and whose freshly-fetched one does
    not keeps the stored one. Without it, one --refresh-unsolved or one
    re-fetch silently empties every recovered puzzle.

    The group travels with the clue for the same reason. It is not the paper's
    group — the paper sent none — it is the statement of which lights the
    recovered clue's enumeration counts, and a clue that keeps its count while
    losing its group contradicts itself at the next length check.
    """
    old = {entry_id(e): e for e in clued(old_puzzle.get("entries", []))}
    for e in new_puzzle["entries"]:
        was = old.get(entry_id(e))
        if not was or has_words(e["clue"].get("text", "")):
            continue
        clue = {**{k: v for k, v in e["clue"].items()
                   if k not in ("text", "enumeration", "countFrom", "damagedCount", "countNote", "italics", "bold", "breaks", "damaged", "missing",
                                "unsourced", "unprinted")},
                **{k: v for k, v in was["clue"].items() if k in ("text", "enumeration", "countFrom", "damagedCount", "countNote", "italics", "bold", "breaks", "damaged")}}
        e["clue"] = {k: clue[k] for k in CLUE_KEYS if k in clue}
        e.pop("group", None)
        if was.get("group"):
            e["group"] = was["group"]


def grade_model_fill(puzzle, guessed, held=None):
    """Mark a model's fill against answers that have now been published.

    `puzzle` already holds the published answers; `guessed` maps each entry
    id being marked to what we filled it with before they were out
    (provenance.model_answers: a light the source printed, or one already
    graded, is not marked again). Returns the misses as (entry id, ours,
    theirs), which is the ONLY automatic grading a cold solve ever gets.

    A published answer can be the typo: where our stored annotation is an exact
    letter-level wordplay (answer_typo.blind_typos) that builds ours and not
    theirs, and no crossing holds theirs, it is filed as the publisher's
    misprint, not a miss, and the annotation stays. `held` is the puzzle as the
    model left it, for a vote that has already dropped the annotation.

    Every road to that moment grades here, so all grade the same way: the
    Guardian re-fetches a whole page and merges, Everyman
    (tools/fetch_observer.py) re-reads one hashed field, a Cyclops
    (tools/fetch_privateeye.py) gets fifteensquared's answers, and any other
    copy that arrives with answers, a solver's blog above all, is put to
    tools/cross_validate.py's vote (`all --model`)."""
    have = {entry_id(e): e.get("solution") for e in puzzle["entries"]}
    wrong = [(eid, mine, have[eid]) for eid, mine in guessed.items()
             if eid in have and mine != have[eid]]
    import answer_typo
    import sharded_table
    former = sharded_table.of_puzzle(TYPOS, puzzle["id"]) if wrong else {}
    typos, wrong = answer_typo.blind_typos(puzzle, wrong, held)
    # An annotation explains how the clue yields the answer, so an annotation
    # written off a wrong answer is wrong all the way through — definition,
    # blocks, walkthrough. Drop it and let the queue write it again against
    # the real answer, rather than leaving a confident explanation of a word
    # that was never the answer.
    missed = {eid for eid, _, _ in wrong}
    for e in puzzle["entries"]:
        if entry_id(e) in missed:
            e.pop("annotation", None)
    record_misses(puzzle["id"], wrong, guessed)
    if typos:
        _GRADES[puzzle["id"]]["typos"].update(_typo_rows(puzzle["id"], typos, former))
    return wrong


#: The table of misprinted answers, where answer_typo.blind_typos files the ones a grade finds.
TYPOS = "source_answer_wrong"


def _typo_rows(pid, typos, former):
    """{light: (its row in TYPOS before this grade or None, the row the grade filed)} of blind_typos' `typos`. A light an
    earlier grade of the same unwritten puzzle filed keeps the row from before that one."""
    import source_rows
    earlier = _GRADES[pid]["typos"]
    return {eid: (earlier[eid][0] if eid in earlier else former.get(f"{pid}/{eid}"),
                  list(source_rows.SOURCE_ANSWER_WRONG[(pid, eid)])) for eid, _mine, _theirs in typos}


def _lay_typos(pid, grade, puzzle=None):
    """Put the grade's misprint rows in TYPOS for `puzzle`, about to be written with the corrected answers, or with none
    given take them back out. A row another process has since changed is left."""
    import sharded_table
    import source_rows
    if not grade["typos"]:
        return
    now = sharded_table.of_puzzle(TYPOS, pid)
    have = {entry_id(e): e.get("solution") for e in (puzzle or {}).get("entries", ())}
    changed = {}
    for eid, (former, filed) in grade["typos"].items():
        want = filed if have.get(eid) == filed[1] else former
        if now.get(f"{pid}/{eid}") in (former, filed) and now.get(f"{pid}/{eid}") != want:
            changed[f"{pid}/{eid}"] = want
            if want is None:
                source_rows.SOURCE_ANSWER_WRONG.pop((pid, eid), None)
            else:
                source_rows.SOURCE_ANSWER_WRONG[(pid, eid)] = tuple(want)
    sharded_table.update(TYPOS, changed)


def record_misses(pid, wrong, marked=None):
    """Write down which entries a grader blanked, for validate_annotations.py.

    Its check_every_clue_is_annotated errors on a missing annotation, because a
    blank is otherwise how an annotator escapes every other rule in the file.
    The blanks the graders make are the one kind it cannot choose: they are
    decided after the annotation run has ended, by comparing what the model
    derived against the published key.

    Lives here, beside grade_model_fill, because the blanking and the writing
    down of it have to happen together or the alert is a lie: a grader that
    blanks without recording leaves an unexplained blank in a published puzzle.

    Each light `marked` (every light of the puzzle when None) is rewritten
    rather than merged into, so a later pass that gets the clue right clears
    the exemption instead of leaving it standing for ever, while the misses of
    lights an earlier grade marked and this one did not stand.

    The row stands only once the puzzle is written: until then it is a grade
    write_puzzle_file's refusal, or ungrade(), takes back.
    """
    mine = {eid: ours for eid, ours, _theirs in wrong}
    grade = _GRADES.get(pid)

    def graded(row):
        kept = {eid: ours for eid, ours in row.items() if marked is not None and eid not in marked}
        return {**kept, **mine}
    path = _misses_path()
    if grade is None or grade["path"] != path:
        grade = _GRADES[pid] = {"path": path, "process": os.getpid(), "former": None, "marked": set(), "misses": {}, "laid": None,
                                "typos": {}}
    before, after = _edit_misses(path, pid, graded)
    if grade["laid"] is None:
        grade["former"] = before
    # None: every light of the puzzle, for good
    grade["marked"] = None if marked is None or grade["marked"] is None else grade["marked"] | set(marked)
    grade["misses"] = {**{eid: ours for eid, ours in grade["misses"].items() if marked is not None and eid not in marked}, **mine}
    grade["laid"] = after


#: {puzzle id: its grade} for each puzzle graded in this process whose file is not written yet: the ledger's `path`, the
#: `process` that graded it, the puzzle's `former` row, the lights `marked` (None: all), the `misses` {light: our answer},
#: the row `laid` in the ledger (None: taken back out by ungrade), and the `typos` it filed (_typo_rows).
_GRADES = {}


def _misses_path():
    return ROOT / "tools" / "data" / "blind_misses.json"


def _edit_misses(path, pid, change):
    """Replace the row of `pid` in the ledger at `path` by change(its row, {} for none); (the row before, the row after).

    Filing units run at once (a read that takes a print over a model's solve grades here): the file is read, changed and
    replaced whole under a lock file, as reprints._edit_pending does its list."""
    import fcntl  # POSIX only: the desktop imports this module too
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_suffix(".lock"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        before = dict(data.get(pid) or {})
        after = change(dict(before))
        if after:
            data[pid] = after
        else:
            data.pop(pid, None)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(dump_lines(data), encoding="utf-8")
        tmp.replace(path)
    return before, after


def _lay_grade(pid, puzzle):
    """Put in the ledger what the grade of `pid` says of `puzzle`, about to be written: a light is a miss while the
    file's answer is not ours. So a write tried again after a refusal (scan_queue.file_puzzle blanks a clue and asks
    once more) has its row, and a file that keeps our answers after a grade was given up has none."""
    grade = _GRADES.get(pid)
    if grade is None or grade["path"] != _misses_path():
        return
    _lay_typos(pid, grade, puzzle)
    have = {entry_id(e): e.get("solution") for e in puzzle["entries"]}
    stand = {eid: ours for eid, ours in grade["misses"].items() if have.get(eid) not in (None, "", ours)}
    given_up = grade["misses"].keys() - stand.keys()
    marked = grade["marked"]

    def lay(now):
        if grade["laid"] is None:
            grade["former"] = now    # taken back out since, and perhaps changed by another process
        kept = {eid: ours for eid, ours in grade["former"].items()
                if eid in given_up or (marked is not None and eid not in marked)}
        return {**kept, **stand}
    _before, grade["laid"] = _edit_misses(grade["path"], pid, lay)


def ungrade(pid):
    """Put back the ledger row `pid` had before the grade whose file was never written: for a caller that grades and then
    leaves the puzzle as it was. Nothing for a puzzle with no such grade, or whose row another process has since changed.
    The grade is remembered, for a second try at the write (_lay_grade)."""
    grade = _GRADES.get(pid)
    if grade is None:
        return
    _lay_typos(pid, grade)
    if grade["laid"] is None or not grade["path"].exists():
        return
    laid, former = grade["laid"], grade["former"]
    _edit_misses(grade["path"], pid, lambda row: dict(former) if row == laid else row)
    grade["laid"] = None


@atexit.register
def _ungrade_unwritten():
    """A grade whose puzzle this process never wrote (a dry run, a later refusal) leaves no row."""
    for pid, grade in _GRADES.items():
        if grade["process"] == os.getpid():
            ungrade(pid)


def print_grade(puzzle, graded, marked=None, against="the published answers"):
    """The grade, on stdout, in the shape tools/daily_update.sh alerts on:
    out of the `marked` lights (every light when None), against `against`.

    It greps for BLIND SOLVE GRADED, so this wording is load-bearing: a grade
    that only reaches .update.log is a measurement nobody reads."""
    total = len(puzzle["entries"]) if marked is None else len(marked)
    print(f"BLIND SOLVE GRADED {puzzle['id']}: {total - len(graded)}/{total} correct "
          f"against {against}")
    for eid, mine, theirs in graded:
        print(f"  miss {eid}: model said {mine}, answer is {theirs}")


# What the paper's own page lacks, by puzzle id: tools/data/preambles.json (also
# the table tools/file_preambles.py files from). Its `preamble` is the setter's
# words where the page's note is only a link to a PDF (preamble() drops the
# link), and `cluesUnplaced` marks a prize whose PDF printed the clues lettered
# A to Z by answer with no grid numbers: the solver finds where each goes,
# though the paper never said "jigsaw".
PREAMBLE_ROWS = json.loads((ROOT / "tools" / "data" / "preambles.json").read_text(encoding="utf-8"))


_CLUE_INDEX = None
_CLUE_INDEX_DIR = None


def _whole_edits():
    """What clue_index() does unless told. False in a page reader's unit (`edition_queue.py unit`): each is a process
    of its own, and git's stat of all ~167k files for the edited ones read 0.4 to 1.5 GB off a cold disk a page
    (12-29). What the others filed since is new files, still read by their bytes. Asked at the call: a unit is forked
    with this module loaded (tools/unit_zygote.py)."""
    return sys.argv[1:2] != ["unit"]


def clue_index(edits=None):
    """The clue index of puzzle_paths.PUZZLE_DIR, made once per process and
    again whenever PUZZLE_DIR names another tree. The checkout's own corpus is
    read off the shared store (StoredClueIndex: a lookup per write, no parse
    of the corpus); a scratch corpus a test points it at is built in memory,
    so the test is checked against that corpus alone. Not `edits`: a tracked file
    edited and not staged may be read as git's index has it (puzzle_integrity.listing)."""
    global _CLUE_INDEX, _CLUE_INDEX_DIR
    edits = _whole_edits() if edits is None else edits
    if _CLUE_INDEX is None or _CLUE_INDEX_DIR not in ((puzzle_paths.PUZZLE_DIR, True), (puzzle_paths.PUZZLE_DIR, edits)):
        stored = puzzle_paths.PUZZLE_DIR == puzzle_paths.ROOT / "puzzles"
        _CLUE_INDEX = StoredClueIndex.open(edits=edits) if stored else ClueIndex.build()
        _CLUE_INDEX_DIR = (puzzle_paths.PUZZLE_DIR, edits)
    return _CLUE_INDEX


def rewrite_index():
    """What check_not_become_copy asks which puzzles share a held puzzle's clues: the index this process has open, else
    the store by itself (clue_index.Covered). Listing the corpus for it has git stat every file, and each puzzle of a
    bag's check is applied in a process of its own: a bag of twenty with corrected clues did it twenty times over
    (12-28: 15 MB/s for over 6 minutes). The one time the store covers no commit yet, the corpus is listed."""
    open_here = _CLUE_INDEX is not None and _CLUE_INDEX_DIR[0] == puzzle_paths.PUZZLE_DIR
    if open_here or puzzle_paths.PUZZLE_DIR != puzzle_paths.ROOT / "puzzles":
        return clue_index()
    if (index := clue_store.covered()) is None:
        try:
            clue_store.cover_head()
        except clue_store.UNCOVERED as err:
            print(f"clue index: this checkout's commit could not be covered: {err!r}", file=sys.stderr)
        index = clue_store.covered()
    return index or clue_index()


_DRY_INDEX = None


def dry_index():
    """What a dry run's check_not_copy asks, and a look at a few records (the burn's plan and launch checks):
    rewrite_index(), opened once a process, so that neither lists the corpus either. The store holds what is committed
    and what write_puzzle_file wrote since; the write itself still asks clue_index()."""
    global _DRY_INDEX
    if puzzle_paths.PUZZLE_DIR != puzzle_paths.ROOT / "puzzles" or _CLUE_INDEX is not None:
        return clue_index()
    if _DRY_INDEX is None:
        _DRY_INDEX = rewrite_index()
    return _DRY_INDEX


def is_book(pid):
    return pid.rsplit("-", 1)[0] == series_meta.BOOK_SERIES


def unsolved_book_yields(puzzle, other):
    """The held file of book `other` when it gives way to newspaper copy
    `puzzle`, else None: `other` is a book id, `puzzle` is not, every entry of
    `puzzle` holds an answer, and no entry of the held book file holds an
    answer or an annotation (acquire_book filed it unsolved and nothing has
    solved or annotated it since). 10-28 failure shapes r29: 76 Gale Times
    pages were refused over such a book file (the 1989-2005 Times anthologies),
    45 of them read with every answer from the printed solution grid; the book
    file had none, so refusing kept the poorer copy. A book with one answer or
    one annotation stands, as every book did before (4371cd2b25e: book-25035,
    solved and annotated, would have been lost to a blog's rebuild)."""
    if is_book(puzzle["id"]):
        return None
    entries = puzzle.get("entries") or ()
    if not entries or not all((e.get("solution") or "").strip() for e in entries):
        return None
    return unsolved_book(other)


def unsolved_book(pid):
    """The held file of book `pid` when no entry of it holds an answer or an
    annotation, else None (not a book id, not held, or unreadable)."""
    if not is_book(pid):
        return None
    path = puzzle_paths.find(pid)
    if path is None:
        return None
    try:
        held = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not held.get("entries") or any((e.get("solution") or "").strip() or e.get("annotation")
                                      for e in held["entries"]):
        return None
    return Path(path)


def same_grid(a, b):
    """Whether puzzles `a` and `b` have one grid and one set of counts: the same
    dimensions where both give them, and the same (number, direction, length) of
    every entry. A held book file that gave way only on shared clue text could be
    another puzzle with a repeated clue set; this is the proof it is the same one."""
    if a.get("dimensions") and b.get("dimensions") and a["dimensions"] != b["dimensions"]:
        return False

    def shape(p):
        return sorted((e.get("number"), e.get("direction"), e.get("length")) for e in p.get("entries") or ())
    return bool(a.get("entries")) and shape(a) == shape(b)


def held_book_yields(a_id, b_id):
    """(book id, newspaper id, book path) when held ids `a_id` and `b_id` are an
    unsolved book file and a newspaper file of every answer on one grid
    (unsolved_book_yields and same_grid), else None. The one test both the
    integrity audit (a NEARDUP of such a pair is not a wrong id) and
    retire_held_yielded_books read."""
    for book, paper in ((a_id, b_id), (b_id, a_id)):
        if not is_book(book) or is_book(paper):
            continue
        path = puzzle_paths.find(paper)
        held = unsolved_book(book)
        if path is None or held is None:
            continue
        try:
            puzzle = json.loads(Path(path).read_text(encoding="utf-8"))
            book_puzzle = json.loads(held.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if unsolved_book_yields(puzzle, book) is not None and same_grid(puzzle, book_puzzle):
            return book, paper, held
    return None


def retire_held_yielded_books(write=True):
    """Point every held unsolved book file at its newspaper copy (retire_yielded_book:
    a renamed_ids.json row, no file deleted) when that copy is also held with
    every answer on the same grid and shares 80% of its clues (check_not_copy's
    rule, which runs only when a newspaper puzzle is filed: a pair already held
    when later clue corrections raised their overlap past the line was never
    looked at, and the audit's NEARDUP went red on it). Returns
    [(book id, newspaper id)] of those retired (only listed when `write` is
    false), and prints how many book files read by the clue index sit below 80%
    of a newspaper puzzle that is the same grid (OCR differences; reported, not
    retired). Only a book with exactly one such newspaper copy is retired."""
    import renamed_ids
    table = puzzle_paths.PUZZLE_DIR.parent / "tools" / "data" / "renamed_ids.json"
    pointed = renamed_ids.read(table) if table.exists() else {}
    index = clue_index()
    out, near = [], []
    for path in puzzle_files("book"):
        book = path.stem
        if unsolved_book(book) is None:
            continue
        keys = clue_keys(read_puzzle_file(path))
        mates = {m[0] for m in index.matches(book, keys) if not is_book(m[0])}
        if pointed.get(book) in mates:
            continue   # pointed at its copy by an earlier run
        yielding = [(h[1], h[2]) for other in sorted(mates) if (h := held_book_yields(book, other))]
        if len(yielding) == 1:
            out.append((book, yielding[0][0], yielding[0][1]))
        elif len(yielding) > 1:
            print(f"retire_held_yielded_books: {book} yields to {len(yielding)} newspaper copies; left")
        else:
            for other, _, _, _ in index.garbled_matches(book, keys):
                if not is_book(other) and held_book_yields(book, other):
                    near.append((book, other))
    if write:
        for book, paper, path in out:
            retire_yielded_book(book, path, paper)
    print(f"retire_held_yielded_books: {len(out)} book file(s) {'retired' if write else 'would be retired'}"
          + "".join(f"\n  {b} -> {p}" for b, p, _ in out)
          + f"; {len(near)} more match a newspaper copy only through OCR differences (left)"
          + "".join(f"\n  {b} ~ {p}" for b, p in near))
    return [(b, p) for b, p, _ in out]


def retire_yielded_book(book, path, new_id):
    """Point unsolved book `book` (unsolved_book_yields, held at `path`) at `new_id`, the newspaper copy held with
    every answer: tools/data/renamed_ids.json maps `book` to it, as clues_only.fold_copies does for a clue list. A
    puzzle once fetched is never deleted: the book's own file, its table rows and its book_twins pair all stay, being
    what the book printed. Its clue-index entry goes, so the copy is not judged against the newspaper puzzle again.
    Returns whether the row was not there yet."""
    import renamed_ids
    if _CLUE_INDEX is not None and _CLUE_INDEX_DIR[0] == puzzle_paths.PUZZLE_DIR:
        _CLUE_INDEX.discard(book)
    m = puzzle_paths.PUZZLE_DIR.parent / "tools" / "data" / "renamed_ids.json"
    m.parent.mkdir(parents=True, exist_ok=True)
    rows = renamed_ids.read(m) if m.exists() else {}
    if rows.get(book) == new_id:
        return False
    renamed_ids.write({**rows, book: new_id}, m)
    return True


def held_reprint_folds(puzzle, other):
    """The held file of `other` when it is a Canberra Times reprint of the Guardian puzzle `puzzle` being
    filed, else None (reprints.folds_into, the nightly fold's own test)."""
    if series_meta.parse_id(puzzle["id"])[0] != "cryptic" or series_meta.parse_id(other)[0] != "canberra":
        return None
    path = puzzle_paths.find(other)
    if path is None:
        return None
    return path if reprints.folds_into(puzzle, read_puzzle_file(path)) else None


def fold_held_reprint(rid, path, dest):
    """Fold the held reprint `rid` (at `path`) into its original just written at `dest`, as
    tools/fold_reprints.py does: the original takes what the reprint holds and it lacks (reprints.merged:
    answers, counts, annotated clues and their credits), the reprint's file goes, and its table rows move to
    the original (reprint_rows.rekey). A fold that would lose something leaves both files, saying why, for
    the nightly pass; that reason is returned, None once folded."""
    import reprint_rows
    import shape_queue
    reprint = read_puzzle_file(path)
    original = reprints.merged(read_puzzle_file(dest), reprint)
    why = reprints.lost(reprint, original)
    if why := (f"it would lose {', '.join(why)}" if why else reprint_rows.clash(rid, original["id"], original)):
        print(f"{rid}: not folded into {original['id']}: {why}", file=sys.stderr)
        return why
    # The reprint goes first: its clues are the original's.
    path.unlink()
    puzzle_paths.shim_path(path).unlink(missing_ok=True)
    clue_index().discard(rid)
    write_puzzle_file(dest, original)
    reprint_rows.rekey({rid: original["id"]})
    shape_queue.drop_puzzle(rid)
    return None


def cut_copies(pid, keys, index):
    """The held puzzles whose clues are those of new id `pid`, some cut short or misread, as clue_index matches:
    a clue one of the two lost the tail of counts as shared (garbled_matches), and THRESHOLD of the smaller puzzle's
    must be, as for an exact copy. Only for a book beside a newspaper puzzle: a book's scan loses line ends, and a
    paper's rerun of its own puzzle with clues reworded is filed. Measured on the Brain Sharpener book
    (book-23001 on), filed beside the Telegraph puzzles it reprints: of 32 pairs with one grid and the same answers,
    14 reach THRESHOLD on exact clues and all 32 on these; no puzzle of the book shares even
    clue_index.GARBLED_MIN_SHARED clues with another's original."""
    return [m for m in index.garbled_matches(pid, keys, threshold=THRESHOLD) if is_book(pid) != is_book(m[0])]


def pointed_reprint(puzzle, other):
    """Whether tools/data/renamed_ids.json already points held book `other` at
    newspaper puzzle `puzzle` (a row written by someone who compared the two:
    the book reprints it) and the two still agree: every light at one place with
    one length, and no light both answer answered differently. Such a newspaper
    puzzle is filed beside its book's file, which stays."""
    import renamed_ids
    table = puzzle_paths.PUZZLE_DIR.parent / "tools" / "data" / "renamed_ids.json"
    if is_book(puzzle["id"]) or not is_book(other) or not table.exists():
        return False
    path = puzzle_paths.find(other)
    if path is None or renamed_ids.read(table).get(other) != puzzle["id"]:
        return False
    held = json.loads(Path(path).read_text(encoding="utf-8"))

    def lights(p):
        return {(e["number"], e["direction"], e["length"], e["position"]["x"], e["position"]["y"]):
                (e.get("solution") or "").strip() for e in p.get("entries") or ()}
    a, b = lights(puzzle), lights(held)
    return bool(a) and a.keys() == b.keys() and all(a[k] == b[k] for k in a if a[k] and b[k])


def check_not_copy(puzzle, record=True, index=None):
    """Refuse a page whose clues are another held puzzle's, of any series or
    number. /crosswords/cryptic/591 answers 200 as "cryptic 591" dated 1932 with
    Quiptic 591's clues; /cryptic/2545 served cryptic 25,545's. Filing either
    would make two files hold one puzzle. A new id is a copy too when a book's
    clues are a newspaper puzzle's cut short or misread (cut_copies).

    The held file stands, a book or reprint copy included: a newspaper
    id whose clues are a held book file's is refused like any copy, so no
    filer can replace a solved and annotated book file with a blog's rebuild.
    The pair goes in tools/book_twins.py, where the newspaper copy's blog
    rows cross-check the book. One exception: a book file with no answer and
    no annotation gives way to a newspaper copy holding every answer
    (unsolved_book_yields). The other: a Canberra Times reprint held before its
    Guardian original folds into it (held_reprint_folds). A book already
    pointed at this newspaper id (pointed_reprint) is its reprint, not a copy
    that blocks it. Returns [(held id,
    held path)] of both, for the writer to retire or fold once the puzzle is
    written. `index`: what to ask, clue_index() by default."""
    import puzzle_integrity  # lazy: it imports this module
    index, keys = index or clue_index(), clue_keys(puzzle)
    hits = index.matches(puzzle["id"], keys)
    if not hits and puzzle_paths.find(puzzle["id"]) is None:
        hits = cut_copies(puzzle["id"], keys, index)
    yields = []
    for other, shared, m, _ in hits:
        # A book and a newspaper puzzle already both filed and answering alike are
        # one puzzle printed twice (reprints.same_print), as a REPRINTS row would
        # say: correcting its clues is no copy. A new id is still refused below.
        if puzzle_paths.find(puzzle["id"]) is not None and reprints.held_same_print(puzzle, other):
            continue
        if pointed_reprint(puzzle, other):
            continue
        if (path := held_reprint_folds(puzzle, other)) is not None:
            yields.append((other, path))
            continue
        if (path := unsolved_book_yields(puzzle, other)) is not None:
            yields.append((other, path))
            continue
        if record and is_book(other) and not is_book(puzzle["id"]):
            import book_twins
            book_twins.add(other, puzzle["id"], root=puzzle_paths.PUZZLE_DIR.parent)
        why = f"{shared} of {m} clues are {other}'s"
        raise puzzle_integrity.RefusedWrite(
            f"requested {puzzle['id']} but the page served the clues of "
            f"{other} ({shared} of {m} clues are the same) — refusing to file a copy",
            [("NEARDUP", puzzle["id"], why)])
    return yields


def check_not_become_copy(old, puzzle):
    """Refuse the rewrite of held `old` as `puzzle` when it makes the file a
    copy of another held puzzle: its clues cross clue_index's threshold (the
    NEARDUP test) that the held file's did not. A solve or an annotation
    corrects the OCR's clue text, so a book file at 23 of 30 clues, which
    check_not_copy let in on its first write, reached 24 of 30 as the burn
    solved it (book-23005 = telegraph-19859, five more pairs). A file that
    already matched is left to be repaired by whatever rewrites it."""
    keys = clue_keys(puzzle)
    if keys == clue_keys(old):
        # The same clues were looked up for the held file and are looked up
        # for this one: the answers are the same, and so is the index's
        # reading of them (a match returns; no match raises nothing). A solve
        # or an annotation that leaves the clue text alone never opens the
        # index (the corpus listing and its store, ~70 MB a process).
        return
    idx = rewrite_index()
    try:
        if not idx.matches(puzzle["id"], clue_keys(old)):
            check_not_copy(puzzle, record=False, index=idx)
    except LookupError as err:
        print(f"clue index store: {err}; listing the corpus instead", file=sys.stderr)
        if not clue_index().matches(puzzle["id"], clue_keys(old)):
            check_not_copy(puzzle, record=False)
