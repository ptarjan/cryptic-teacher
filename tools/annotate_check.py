#!/usr/bin/env python3
"""Everything that must be true of a puzzle's annotations, in one command.

    python3 tools/annotate_check.py cryptic-30098
    python3 tools/annotate_check.py --view cryptic-30098   # the run's input
    python3 tools/annotate_check.py --view ID ID ...       # a bag: one load, a path per line
    python3 tools/annotate_check.py --show ID 6-down ...   # clues as filed: answer and annotation
    python3 tools/annotate_check.py --try ID 6-down "<wp>"  # does this wp give the answer?
    python3 tools/annotate_check.py --unhinted ID              # how many clues lack a hint a run could write
    python3 tools/annotate_check.py cryptic-30098 --patch FILE
    python3 tools/annotate_check.py --reread times-18749   # misread? ask the OCR again
    python3 tools/annotate_check.py cryptic-30098 --by claude-opus-5-5  # hints another session wrote
    python3 tools/annotate_check.py cryptic-30098 --withdraw "why"  # take back this run's work
    python3 tools/annotate_check.py --hook < event.json   # the run's PostToolUse hook: checks the file it just Wrote

The _ann file is in the model's shape (annotate_prompt.md's Schema: `def`,
`wp`, `notes`, ...), which apply_annotations translates (annotation.from_model)
into the stored tree; a `wp` that does not give the answer stops the apply
with a line naming the step that broke.

--patch merges FILE, {"8-down": {"wp": "...", "notes": {"in": "..."}}},
into tools/_ann_<ID>.json first: each named field replaced, null removing it,
except `notes` (and an `explanation` or `features` block), merged key by key (a null one removed);
a sentence or flag (`walkthrough`, `joke`) is a field of its own, nested or not. Deletes FILE.
Many clues' fixes are one Write and this one command, not a fix script, which
these runs cannot get approved.

An entry's `printedClue` (a misread clue mended), `setterError` (a setter's
slip) and `answerTypo` (the paper's key misprinted) are filed as its rows of
tools/data/source_clue_wrong/ and source_answer_wrong/ (shards), setter_error.json
and taken off the entry (FILED), so filing one is a
field in the same write, not a hand edit of a sorted table. An `answerTypo`
also puts the corrected letters in the puzzle file's grid before the apply.

An entry the _ann file has no key for is filled in as null (not done yet), so
a file written a few clues at a time applies as it stands, and an `answer`
typed with the enumeration's commas is respelt with spaces. The run's view
shows `existingAnnotations` in the model's shape too (in_notation).

Applies tools/_ann_<ID>.json, validates, runs both audit tools and
syntax-checks the file — and prints one report with a count at the
top and one instruction at the bottom.

It exists because of what the annotation runs actually cost. Cost tracks the
number of turns, and roughly as its square, since every turn resends the whole
transcript before it; it does not track the puzzle. Five commands after every
edit is five turns, and chaining them into one is worse, because a compound
command needs an approval these runs cannot give and aborts whole, having run
nothing. Worse still is the shape the transcripts showed: fix one warning,
re-run, read the next warning, fix that. One run already knows everything that
is wrong, so this says all of it at once and asks for one edit back.

--withdraw is how a run takes back its own work when it cannot pass the
check honestly (solve_prompt.md: annotate nothing, stop). Each check has
already applied tools/_ann_<ID>.json to the puzzle file, and a run's
permissions refuse `git checkout`, so it cannot put the file back itself: this
leaves tools/_withdrawn_<ID>.txt holding the reason, and the harness
(tools/puzzle_worker.sh, worker_withdrawn) restores the file, drops the
annotations and ships nothing the run wrote. genius-268 (10-13) asked for a
checkout it could not run, and its 29 hints and guessed fills were committed.

--reread, run by tools/prereset_backfill.sh on a finished run before it
commits or discards it, asks the scan filer to read an OCR'd puzzle's source
again (scan_queue.request_reread) when the run met a misread clue: it filed
a printedClue row HEAD does not have, or check_clue_unchanged or
check_anagram_letters fails, or it left a clue null. Exit 0 when a re-read was queued.

Exit code is the validator's: 0 when the puzzle is publishable. Warnings and
audit hits are worth fixing and do not fail the build. 2 when the annotations
were not applied at all (STOPPED), so the puzzle file is as it was.
"""
import yield_cpu  # a nice-19 burn's session yields too
import check_slot  # run as the program, waits for a slot before the heavy imports below
import regex_cache  # before the heavy imports: their patterns come compiled
import contextlib
import copy
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from annotate_audit import HOOK_CLEAN, HOOK_REPORT, rule_name, validator_templates
import annotation
import answer_typo
import annotate_rows
import apply_annotations
import await_preamble
import blog_post
import blog_prefetch
import discard_alert
import downloads
import puzzle_write
import source_rows
import puzzle_io
import clue_reads
import clue_types
import damaged_print
import definitions
import full_squares
import groups
import letter_sums
import mend_misprinted_clue
import link_see_pointers
import mend_run_on_clues
import repairs
repairs.load_menders()  # tools/check_chain.py loads this module, and what it will run, before it forks
from mend_common import seen_as
import paper_notes
import preamble_grants
import provenance
import put_back_filed
import puzzle_schema
import shape_queue
from groups import entry_id
import series
import style_profile
import validate_annotations
import web_clue_proof
import validate_committed
import validate_features
from validate_walkthrough import walkthrough_hedges
import wordplay
from apply_annotations import (
    annotate_only, apply_also, current_view, default_input, move_alteration, normalize, view_path)
from fetch_puzzle import resolve_puzzle
from puzzle_io import clued, read_puzzle_file
import sharded_table
from validate_annotations import letters
from find_answer_leaks import leaks, light_solutions, names, pieces_of, unname
from find_renarration import scan, without_assembly
import hint_leaks

yield_cpu.yield_autogroup()  # idempotent; the import already did it
check_slot.leave_if_orphaned()  # the imports can outlast the command on a slow box
TOOLS = Path(__file__).resolve().parent
ROOT = TOOLS.parent
# Printed under a clean report: the run's whole remaining job is one line.
STOP_NOW = ("Stop now: end your turn with one short line (a cold solve: its "
            "confidence line). No summary, no review, no further pass.")
# And the line under that one that ends the run with no further turn: puzzle_worker.sh gives a solo
# run a PostToolUse hook (tools/annotate_run_settings.json) that stops it on these words. That turn only
# said "ok", and to say it wrote every hint of the run to the prompt cache: 10% of the burn's spend, 12-09.
RUN_COMPLETE = "[run-complete %s]"


def run_apply(args):
    """(exit status, output) of `apply_annotations.py args`, as a process of its own: what it does to the modules'
    state, or a crash in it, never reaches this one. Forked from this process, which has loaded every module and
    table the apply loads: starting Python on them again was a third of a CPU second a check (12-24)."""
    if not (hasattr(os, "fork") and sys.platform == "linux"):
        p = subprocess.run([sys.executable, str(TOOLS / "apply_annotations.py"), *args],
                           capture_output=True, text=True, cwd=ROOT)
        return p.returncode, (p.stdout + p.stderr).strip()
    sys.stdout.flush()
    sys.stderr.flush()
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        pid = os.fork()
        if not pid:
            _apply_child(args, out, err)
        status = os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1])
        said = []
        for f in (out, err):
            f.seek(0)
            said.append(f.read().decode("utf-8", "replace"))
    return status, "".join(said).strip()


def _apply_child(args, out, err):
    """run_apply()'s child: the apply on its own stdout and stderr, then the end of the process as Python ends one
    (a SystemExit's message on stderr and 1, a traceback and 1). Never returns."""
    status = 1
    try:
        os.dup2(out.fileno(), 1)
        os.dup2(err.fileno(), 2)
        os.chdir(ROOT)
        sys.stdout = open(1, "w", encoding="utf-8", closefd=False)
        sys.stderr = open(2, "w", encoding="utf-8", errors="backslashreplace", closefd=False)
        sys.argv = [str(TOOLS / "apply_annotations.py"), *args]
        try:
            status = apply_annotations.main(args)
        except SystemExit as end:
            status = end.code
            if status is not None and not isinstance(status, int):
                print(status, file=sys.stderr)
                status = 1
        except BaseException:
            traceback.print_exc()
            status = 1
        sys.stdout.flush()
        sys.stderr.flush()
    finally:
        os._exit((status or 0) & 0xFF)


def blog_of(puzzle):
    """(host, search words) for a blog that explains this puzzle, or None."""
    s = series.of(puzzle)
    host = blog_prefetch.host_of(puzzle)
    if not host:
        return None
    kind = series.SERIES[s].get("kind", "")
    words = [host.split(".")[0], series.SERIES[s].get("publisher", "")]
    if kind not in ("", "Cryptic") and kind not in words[1]:
        words.append(kind)
    return host, " ".join(w for w in words + [str(puzzle.get("number", ""))] if w)


def unsolved(puzzle):
    """The clues still without a hint that a run can write (puzzle_io.unannotated), less a
    blind run's misses (validate_annotations decides those)."""
    misses = validate_annotations.blind_misses(puzzle["id"])
    return [e for cid, e in puzzle_io.unannotated(puzzle) if cid not in misses]


def is_blind(puzzle):
    """A blind run is hiding the key: a blog would hand it back."""
    return ((ROOT / ".blind" / f"{puzzle['id']}.json").exists()
            or not puzzle_io.puzzle_is_solved(puzzle))


# What the annotate run reads the puzzle from: the clues, answers and grid, and
# nothing that says where the answers came from. solutions.blog names the blog
# the key was taken from, and a run that can see that URL fetches it before
# trying a single clue; the blog is disclosed by notes() below, once the run is
# stuck, and not before. A whitelist, so a new top-level field stays hidden
# until someone decides the run should see it.
VIEW_KEYS = ("id", "number", "series", "name", "setter", "dimensions", "preamble",
             "preambleTable", "magicSquare", "steps", "passage", "figures", "preambleReport", "paperErrorNote",
             "preambleGrants", "themeClue", "cluesUnplaced", "sharedLights", "fullSquares", "entries")


def blog_due(puzzle):
    """{entry id: [blog warning, ...]} for a blog re-check bag (CT_BLOG_RECHECK set by
    tools/prereset_backfill.sh for that phase); {} in every other run, so an ordinary
    annotate run never takes a blog-flagged clue it was not sent."""
    if not os.environ.get("CT_BLOG_RECHECK"):
        return {}
    import blog_compare
    import puzzle_paths
    path = puzzle_paths.find(puzzle.get("id"))
    return blog_compare.clue_warnings(path) if path else {}


def field_due(puzzle):
    """{entry id: [warning, ...]} for a field backfill bag (CT_BACKFILL_FIELD=<field> set by
    tools/prereset_backfill.sh for that pool): the clues the validator warns lack the field
    (validate_annotations.BACKLOG_MARKERS), the warning saying what to write. {} in every other
    run. A puzzle-level warning (no clue to name, e.g. the preamble's hidden-letter device) is
    no clue's: that field is not backfilled in a bag."""
    field = os.environ.get("CT_BACKFILL_FIELD")
    markers = validate_annotations.BACKLOG_MARKERS.get(field or "")
    if not markers:
        return {}
    import copy

    import blog_compare
    out = {}
    for w in validate_annotations.validate_puzzle(copy.deepcopy(puzzle))[2]:
        cid = blog_compare.tag_id(w.split(":", 1)[0]) if any(m in w for m in markers) else None
        if cid:
            out.setdefault(cid, []).append(w.split(": ", 1)[-1])
    return out


def shape_due(puzzle):
    """The ids of the shape-list clues (shape_queue.flagged) a run can redo: none on a
    puzzle that awaits its preamble (puzzle_integrity.awaits_preamble: a run only parks it
    again, nation-3403), none on a numerical (puzzle_io.takes_no_hints), and not a clue published with no text (nothing to solve, nothing
    owed: listener-93 15-across, 21-across), the same two the annotate pickers leave out."""
    import puzzle_integrity
    flagged = shape_queue.flagged(puzzle)
    if not flagged or puzzle_integrity.awaits_preamble(puzzle) or puzzle_io.takes_no_hints(puzzle):
        return []
    # Nor a clue a run withheld for the text it still has: its row outlives the hint, and the burn
    # bought azed-1906 14-across three times on 12-04 for the same "withheld".
    readable = {entry_id(e) for e in clued(puzzle["entries"]) if not puzzle_io.withheld_stands(e)}
    return [cid for cid in flagged if cid in readable]


def unhinted(puzzle):
    """The ids of the clues a run could still write a first hint for: no annotation, readable
    (on an OCR'd puzzle also the blank ones, which the scan may print), and not withheld for the
    text they still have (puzzle_io.unannotated). A redo that changed nothing is a
    failure of the puzzle only when this is not empty; with none, it kept every old hint.
    Empty on a puzzle that takes no hints (puzzle_io.takes_no_hints)."""
    if puzzle_io.takes_no_hints(puzzle):
        return set()
    missing = {cid for cid, _ in puzzle_io.unannotated(puzzle)}
    if from_ocr(puzzle):
        # A clue the OCR lost is the run's too: the scan may print it, and
        # a source_clue_wrong row with "" served restores it.
        missing |= {cid for cid, e in puzzle_io.unannotated(puzzle, every=True)
                    if validate_annotations.is_blank_clue(e["clue"].get("text", ""))
                    # `lines` is a light with no clue of its own, never a lost one.
                    and "lines" not in e["clue"]
                    # `unprinted`: the page was looked at, and has no clue there to find.
                    and not e["clue"].get("unprinted")
                    and not puzzle_io.withheld_stands(e)}
    return missing


def refused_due(puzzle):
    """{clue id: why} for each clue withheld by an earlier run on grounds the check now refuses
    (validate_annotations.withheld_refused, withheld_pointers). The check fails the puzzle until such a clue is written, so
    the run it checks has to be allowed to write it: left out of annotateOnly, its fix was refused as a
    rewrite and bought a second pass (12-22: 40 of 81 burn sessions)."""
    withheld = puzzle_io.withheld_clues(puzzle)
    return {cid: withheld[cid]
            for cid in validate_annotations.withheld_refused(style_profile.of(puzzle), withheld, dict(puzzle_io.clues_by_id(puzzle)))
            + validate_annotations.withheld_pointers(puzzle, withheld)}


def unhinted_id(pid):
    """How many clues of puzzle `pid` unhinted() lists; 1 when it cannot be read, so a puzzle the
    worker cannot judge is still recorded as a run that wrote nothing."""
    try:
        return len(unhinted(read_puzzle_file(resolve_puzzle(pid))))
    except (SystemExit, OSError, ValueError, KeyError):
        return 1


def to_write(puzzle, before):
    """The ids a run on this puzzle annotates: the clues that lack a hint,
    plus `before`, the list the run started with, so a clue the run has since
    written stays its own to fix, and on an OCR'd puzzle the clues it shows
    blank. Every other annotation is fixed context.

    None, at the start of a run on a puzzle with no hints yet or none
    missing: the run takes the whole puzzle."""
    everything = puzzle_io.clues_by_id(puzzle)
    missing = unhinted(puzzle)
    only = [cid for cid, _ in everything if cid in (before or ()) or cid in missing]
    # The shape re-annotation list's clues (tools/shape_queue.py): hinted
    # already, and the hint stays until the new one validates.
    only += [cid for cid in shape_due(puzzle) if cid not in only]
    # The blog re-check's clues: hinted already, the hint stays until a new one lands (or is kept).
    only += [cid for cid in blog_due(puzzle) if cid not in only]
    # A field backfill's clues: hinted already, short of the field (CT_BACKFILL_FIELD).
    only += [cid for cid in field_due(puzzle) if cid not in only]
    only += [cid for cid in refused_due(puzzle) if cid not in only]
    if before is None and (not only or not any(e.get("annotation") for _, e in everything)):
        return None
    return only


def nothing_due(puzzle):
    """Whether a run on this puzzle would have nothing to write: it has hints,
    every clue a run could write has one, and no clue is on the shape list.
    to_write answers None for that case (the whole puzzle), which is right
    for a hand-started re-annotation and wrong for the burn: a queue entry
    gone stale (its shape rows pruned since the plan was read) bought a
    whole-puzzle rewrite of azed-2573 (b5320ba868, ~114k tokens, 36 clues
    already hinted). The burn skips such a puzzle (pool_launch). One owed a second
    solve of a blank light (failed_inputs.retry_owed) has that to do.
    Always so on a puzzle that takes no hints (puzzle_io.takes_no_hints)."""
    if puzzle_io.takes_no_hints(puzzle):
        return True
    import failed_inputs
    return (to_write(puzzle, None) is None
            and any(e.get("annotation") for _, e in puzzle_io.clues_by_id(puzzle))
            and not failed_inputs.retry_owed(puzzle))


def nothing_due_id(pid):
    """nothing_due for a puzzle id as 1 or 0, 0 when it cannot be read (the
    single-id --nothing-due answers exit 1 there), for a window of the burn's queue (launch_checks.py)."""
    try:
        return int(bool(nothing_due(read_puzzle_file(resolve_puzzle(pid)))))
    except (SystemExit, OSError, ValueError, KeyError):
        return 0


def grid_rows(puzzle):
    """The filled grid as one string per row, `.` a block and `-` a square no
    answer fills yet, so crossings are read off the view rather than rebuilt
    from the puzzle file's positions by a script."""
    dims = puzzle.get("dimensions") or {}
    cols, rows = dims.get("cols"), dims.get("rows")
    if not cols or not rows:
        return None
    grid = [["."] * cols for _ in range(rows)]
    for e in puzzle["entries"]:
        pos = e.get("position") or {}
        x, y = pos.get("x"), pos.get("y")
        if x is None or y is None:
            continue
        # A numerical puzzle's squares hold digits (puzzle["numeric"]).
        letters = source_rows.grid_alphabet(puzzle).sub("", (e.get("solution") or "").upper())
        for i, (cx, cy) in enumerate(groups.cells({**e, "length": e.get("length") or len(letters)})):
            if cy < rows and cx < cols:
                c = letters[i] if i < len(letters) else "-"
                if grid[cy][cx] in (".", "-"):
                    grid[cy][cx] = c
    return ["".join(r) for r in grid]


#: What the run's view shows for a clue we hold no words of. Ours, not the paper's, so it says what to
#: do and cannot be read as a clue: "(no clue printed)" was annotated as the clue itself (ftcryptic-11342 29-across).
NO_WORDS = "NO CLUE WORDS HELD: give this clue null, or printedClue if the page scan prints its words"


def view_line(e, leaders, model=()):
    """One entry as a line: id | group | SOLUTION | clue (enumeration). An
    answer in `model` is marked (MODEL): a cold solve's, which the run may
    correct (apply_annotations.model_corrections)."""
    clue = e["clue"]
    words = clue_reads.text_of(e) or f"[{NO_WORDS}]"
    if clue.get("enumeration"):
        words += f" ({clue['enumeration']})"
    eid = entry_id(e)
    group = "+".join(e["group"]) if e.get("group") else (
        f"in {leaders[eid]}" if eid in leaders else "-")
    solution = e.get("solution") or "?"
    if eid in model:
        solution += " (MODEL)"
    if e.get("solutionConfidence"):
        solution += f" ({e['solutionConfidence']})"
    if groups.shares_light(e):
        solution += (f" (the letters of {1 + len(e['alsoClued'])} clues' answers together"
                     + (", less those the preamble discards where they meet" if "joinLoses" in e else "")
                     + ": hint each clue under its own key, with that clue's answer as `answer`)")
    if e.get("alteration"):
        solution += f" (alteration from {e['alteration']['from']})"
    if annotation.whole_source(e):
        solution += f" (whole clue printed at {e['wordplaySource']})"
    elif e.get("wordplaySource"):
        solution += f" (wordplay in the clue of {e['wordplaySource']})"
    if clue_reads.KEY in clue:
        solution += " (clue as it reads, not as printed)"
    if e.get("definitionSource") and not annotation.whole_source(e):
        solution += f" (definition in the clue of {e['definitionSource']})"
    return f"{eid} | {group} | {solution} | {words}"


def from_ocr(puzzle):
    """Whether the puzzle's clues were read off a scan."""
    return (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS


#: False while nobody will read the view (cloud_burn.put_hints, which lands hints a run has already written): write_view
#: then cuts no page picture, which was most of landing a bag of picture puzzles.
PICTURES = True


def scan_path(puzzle):
    """tools/_scan_<id>.png, the printed clues of a puzzle OCR'd off an
    archive.org scan (tools/scan_crop.py), copied beside the run's view so
    its Read reaches it; None when the puzzle has no scan to show."""
    return scan_state(puzzle)[0]


#: The ids, comma-separated, of puzzles home lent out though it has a page image of them (cloud_burn.home_only):
#: set only in a cloud session (cloud_run.sh) and the landing runner (cloud_publish.sh).
SCAN_AT_HOME_ENV = "CT_SCAN_AT_HOME"


def scan_at_home(puzzle):
    """Whether this process runs where the page image home has of `puzzle` cannot be opened."""
    return puzzle["id"] in os.environ.get(SCAN_AT_HOME_ENV, "").split(",")


def page_out_of_reach(puzzle):
    """Whether a page image of `puzzle` may exist and this run certainly cannot open it: home kept it when it lent the
    puzzle out (scan_at_home) and lent no picture of it, or the run is at home while the media disk is away. What needs
    the page is then no question for the run: the check withholds it, marked to be read again (drop_unread_rewords)."""
    import scan_crop
    if scan_crop.lent(puzzle["id"]):
        return False
    return scan_at_home(puzzle) or (from_ocr(puzzle) and scan_state(puzzle) == (None, False) and downloads.away())


def _lent_beside(pid):
    """The pictures home lent this cloud session of `pid` (scan_crop.lent), copied beside its view; [] when none."""
    import scan_crop
    out = []
    for picture in scan_crop.lent(pid):
        out.append(TOOLS / f"_scan_{picture.name}")
        if not out[-1].exists():
            shutil.copyfile(picture, out[-1])
    return out


def no_page_image(puzzle):
    """Whether scan_state would answer (None, True), a certain no, asked without cutting a crop."""
    import edition_commit
    import scan_crop
    if scan_crop.lent(puzzle["id"]):
        return False
    if not (edition_commit.off_a_scan(puzzle) or scan_crop.has_gale_doc(puzzle)):
        return True
    if not from_ocr(puzzle) or downloads.share_unreachable():
        return False
    return not scan_crop.can_crop(puzzle["id"])


def scan_state(puzzle):
    """(path, none): scan_path's answer, and whether a None is certain. Not when
    the share is down or dropped mid-read (nothing concluded), nor when the
    puzzle is outside provenance.OCR_CHANNELS but scan_crop would still cut a
    crop for it: only a puzzle scan_crop answers "no crop" for is certain.
    CT_NO_PAGE_IMAGE=1 says that home, which has the pages, has answered so (tools/cloud_run.sh), but for the
    puzzles of SCAN_AT_HOME_ENV: theirs exist, and cannot be opened where the run is. One whose pictures home lent
    this session (scan_crop.lent) has them, each copied beside the view."""
    if pictures := _lent_beside(puzzle["id"]):
        return pictures[0], False
    if os.environ.get("CT_NO_PAGE_IMAGE") == "1":
        return None, not scan_at_home(puzzle)
    import edition_commit
    import scan_crop
    off_scan = edition_commit.off_a_scan(puzzle) or scan_crop.has_gale_doc(puzzle)  # else scan_crop.crop raises NoCrop before reading anything
    if not from_ocr(puzzle):
        return None, not off_scan
    out = TOOLS / f"_scan_{puzzle['id']}.png"
    if out.exists():
        return out, False
    if not off_scan:
        return None, True
    if downloads.share_unreachable():
        return None, False  # the ledgers and pages are on the share: no crop this run, nothing concluded
    import scan_crop
    try:
        shutil.copyfile(scan_crop.crop(puzzle["id"]), out)
    except scan_crop.NoCrop:
        return None, True
    except OSError as e:
        if downloads.media_down(e):  # the share dropped mid-read: the same, no crop
            return None, False
        raise
    return out, False


def in_notation(ann, entry, puzzle):
    """A stored annotation as the run writes one (annotation.to_model: `def`,
    `wp`, `notes`), so the context it reads is in its own notation; one
    to_model cannot render is shown as stored."""
    try:
        out = annotation.to_model(ann)
        if entry.get("wordplaySource"):
            out["wordplaySource"] = entry["wordplaySource"]
        if entry.get("definitionSource"):
            out["definitionSource"] = entry["definitionSource"]
        return out
    except (ValueError, KeyError, TypeError, IndexError, StopIteration):
        return ann


def recheck_view(puzzle, only):
    """{clue id: what to do} for each clue to write whose withheld note carries `recheck`
    (tools/recheck_withheld.py): an earlier run withheld it for its text, and the page scan is
    shown now, so it is looked at once more. The note says what the earlier run gave; each clue
    is bought once, as a run that withholds it again writes a note without the mark.

    Also each clue whose stored note the check refuses (refused_due)."""
    pointers = validate_annotations.withheld_pointers(puzzle, puzzle_io.withheld_clues(puzzle))
    out = {cid: f"withheld before ({why}), but {preamble_grants.POINTER_HOW}." if cid in pointers else
                f"withheld before ({why}), which the check refuses for this source and era: write its `wp` "
                f"with no `def` and `\"wordplayOnly\": true`, or, if something else stops it, withhold it "
                f"again giving that reason."
           for cid, why in refused_due(puzzle).items() if only is None or cid in only}
    for cid, e in puzzle_io.clues_by_id(puzzle):
        held = e.get(puzzle_io.WITHHELD)
        if (isinstance(held, dict) and held.get(puzzle_io.RECHECK) and "annotation" not in e
                and (only is None or cid in only)):
            if held[puzzle_io.RECHECK] == puzzle_io.RECHECK_POINTER:
                out[cid] = f"withheld before ({held.get('why', '')}), but {preamble_grants.POINTER_HOW}."
                continue
            if held[puzzle_io.RECHECK] == puzzle_io.RECHECK_PREAMBLE:
                out[cid] = (
                    f"withheld before ({held.get('why', '')}); looked at again because {held[puzzle_io.RECHECK]}. "
                    f"Read `preamble` and hint it. If it still cannot be hinted honestly, withhold it again with "
                    f"{{\"withheld\": \"<why>\"}}.")
                continue
            if scan_at_home(puzzle):
                out[cid] = (
                    f"withheld before ({held.get('why', '')}); the page that would settle its text cannot be opened here "
                    f"either. Hint it only if the text proves sound as it stands; else withhold it again with "
                    f"{{\"withheld\": \"<what its text lacks>\"}}, and it is read off the page at home.")
                continue
            out[cid] = (
                f"withheld before ({held.get('why', '')}); looked at again because {held[puzzle_io.RECHECK]}. "
                f"Open the scan first (`python3 tools/scan_crop.py {puzzle['id']}`). If the print differs from our text, "
                f"give the corrected clue as `printedClue` with evidence opening {validate_annotations.SCAN_READ!r}, then hint it. "
                f"If the print matches our text and it still cannot be hinted honestly, withhold it again with "
                f"{{\"withheld\": \"<why>\"}}.")
    return out


def sent_back_view(puzzle, only):
    """{clue id: what to do} for each blank light the run may answer with its hint
    (apply_solution.reopened_lights): what was sent back, and the letters its crossings give."""
    import apply_solution
    import solve_packet
    lights = apply_solution.reopened_lights(puzzle)
    if not lights:
        return {}
    held = {cell: ch for e in puzzle["entries"] if e.get("solution") for cell, ch in full_squares.single(puzzle, e)}
    sent = provenance.solution_detail(puzzle)["reopened"]
    return {entry_id(e): f"no answer on file ({''.join(held.get(c, '-') for c in groups.cells(e))} from its crossings): "
                         f"{solve_packet.sent_back_line(puzzle, e, sent[entry_id(e)])}. Solve it, and give the word as "
                         f"`answer` beside its `def` and `wp`. If you cannot, give the clue null: it is then solved by itself"
            for e in puzzle["entries"] if entry_id(e) in lights and (only is None or entry_id(e) in only)}


def hidden_drafts(puzzle, only):
    """{entry id: `def`/`wp`/`notes`} for each clue the run writes that
    tools/prefill_hidden.py reads as a hidden word and whose draft validates:
    the mechanical wordplay, shown in `draftAnnotations` for the run to keep and
    complete with `explanation` and `features` (the prompt says how). Computed
    on the fly; a prefill that fails is a bug and raises, never "no drafts"."""
    import prefill_hidden  # here, not at the top: prefill_hidden imports this module
    drafts = prefill_hidden.prefill_puzzle(puzzle)
    return {eid: d for eid, d in drafts.items() if only is None or eid in only}


def keep_words(puzzle, only):
    """{entry id: "w1 w2 ..."} for each clue being redone (hinted already): the
    old annotation's words the redo gate (validate_annotations.redo_regressions)
    refuses to lose, so the run keeps them in the new tree up front."""
    out = {}
    for e in puzzle["entries"]:
        eid = entry_id(e)
        if eid in only and e.get("annotation"):
            e = annotation.as_read(e, puzzle)
            words = validate_annotations.redo_keep_words(e["annotation"], (e.get("clue") or {}).get("text"))
            if words:
                out[eid] = " ".join(words)
    return out


def awaiting_preamble(path, vout, errors):
    """The entries whose only fault is a preamble the puzzle lacks (await_preamble.which: the
    file validates once given a stand-in), else []. Their runs used to search for the preamble,
    then withdraw, and a fix run followed (annotate audit 10-30: 17 sessions)."""
    if not errors or not any(p in vout for p in discard_alert.PREAMBLE_ERRORS):
        return []
    return await_preamble.which(path, read_puzzle_file(path))


def write_view(path):
    """Write the annotate run's copy of the puzzle file, current as of now.

    JSON, since apply_annotations reads `annotateOnly` back out of it, but
    with `entries` one line each (`1-across | group | SOLUTION | clue (enum)`)
    in place of an object per entry: the run needs the clue, the answer and
    which lights are linked, and a pretty-printed object per entry was five
    times the reading for it. An annotation already on an entry the run
    leaves alone is kept in `existingAnnotations` only when linked (same group)
    to one being written; the others are left out of the view."""
    puzzle = read_puzzle_file(path)
    top = {**puzzle, "series": series.of(puzzle), "name": series.display_name(puzzle)}
    view = {k: top[k] for k in VIEW_KEYS if k in top and k != "entries"}
    if report := view.get("preambleReport"):
        view["preambleReport"] = {"is": preamble_grants.REPORT_NOTE[report["from"]], "text": report["text"]}
    if note := view.get("paperErrorNote"):
        view["paperErrorNote"] = {"is": paper_notes.IS, "text": note}
    if (puzzle.get("source") or {}).get("retrievedFrom"):
        view["source"] = {"retrievedFrom": puzzle["source"]["retrievedFrom"]}
    own = puzzle.get("alphabet")
    if isinstance(own, dict):
        view["alphabet"] = (f"some answers are entered in {own['some']}, a letter that looks like a Latin one held as that letter: `wp` "
                            "builds the English word, the `alteration.from`, never the one entered")
    elif own:
        view["alphabet"] = (f"{own}: the letters a piece gives, in `wp`, are that alphabet's capitals without accents, as the answers "
                            f"are; write notes and explanation in English")
    if puzzle.get("punctuationSquares"):
        view["punctuationSquares"] = ("every space, apostrophe, hyphen and exclamation mark of an answer takes a square, a space "
                                      'written "_" (JUDGES\'_RULES): `wp` builds the letters')
    if puzzle.get("respelt"):
        view["respelt"] = ("some answers are entered as the dictionary's pronunciation of them, a stress mark (') in a square of its "
                           "own: `wp` builds the word itself, the `alteration.from`, never the pronunciation")
    if letter_sums.KEY in puzzle:
        view[letter_sums.KEY] = letter_sums.told(puzzle)
    if puzzle.get("sharedSigns"):
        view["sharedSigns"] = ("a square with a printed sign stands for the letters each of its two answers has there, which together "
                               "spell the sign's name (ASTE and RISK, *): `wp` builds the word itself, the `alteration.from`, and the "
                               "walkthrough says which letters of it the sign stands for")
    if puzzle.get("unannouncedSigns"):
        view["unannouncedSigns"] = (f"a square with {puzzle['unannouncedSigns']['sign']} stands for a whole word in each answer there, not always the "
                                    "same one (LION in LIONHEART, LEO in LEOTARD): `wp` builds the word itself, the `alteration.from`. The "
                                    "preamble does not say so, and the walkthrough does")
    if hurt := {entry_id(e): said for e in puzzle["entries"] if (said := damaged_print.told(e.get("clue") or {}))}:
        view["damagedPrint"] = hurt
    # A run that started on the whole puzzle stays on it; one that started on
    # the missing clues keeps that list.
    allowed = [f for f in style_profile.CLUE_FLAGS if style_profile.of(puzzle).allows_flag(f)]
    if allowed:
        view["flagsAllowed"] = allowed      # annotate_prompt.md: no key, no wordplayOnly
    # A key left out says too little (runs still set the flag after it landed, each on a clue with no
    # `def`): the refusal is said here, with the ways out the check would give.
    refused = {f: style_profile.NO_DEFINITION_WAYS_OUT[f] for f in style_profile.CLUE_FLAGS if f not in allowed}
    if refused:
        view["flagsRefused"] = refused
    proven = [] if "wordplayOnly" in allowed else \
        [entry_id(e) for e in puzzle["entries"] if style_profile.of(puzzle).allows_flag("wordplayOnly", e)]
    if proven:
        view["wordplayOnlyClues"] = proven      # annotate_prompt.md: the flag for these alone
    if style_profile.of(puzzle).level("anagram.unsignalled") != "error":
        view["unsignalledAnagrams"] = style_profile.UNSIGNALLED_VIEW    # annotate_prompt.md: no key, not allowed
    if style_profile.of(puzzle).level("homophone.unsignalled") != "error":
        view["unsignalledHomophones"] = style_profile.UNSIGNALLED_SOUND_VIEW
    started = current_view(path)
    only = None if started is not None and "annotateOnly" not in started else \
        to_write(puzzle, (started or {}).get("annotateOnly"))
    pending = default_input(path)
    view["annotationsFile"] = (
        f"{pending.name} exists: Read it and continue from it" if pending.exists()
        else f"no {pending.name} yet: write it")
    if only is not None:
        view["annotateOnly"] = only
        # Why a hinted clue is being redone, so the run knows what was wrong.
        flagged = {c: r for c, r in shape_queue.flagged(puzzle).items() if c in only}
        if flagged:
            view["flagged"] = {c: r if shape_queue.reason_names(r) == ["fillerFit"] else
                               f"the hint on file has a wrongly shaped wordplay tree ({r}): "
                                  f"parse the clue again and write a new `wp`; the check refuses "
                                  f"a tree with that fault, the old one included"
                               for c, r in flagged.items()}
        blog = {c: " | ".join(w) for c, w in blog_due(puzzle).items() if c in only}
        if blog:
            view["blogFlagged"] = blog
        # A field backfill: what each clue lacks, with the hint on file to add it to.
        missing = {c: " | ".join(w) for c, w in field_due(puzzle).items() if c in only}
        if missing:
            view["fieldMissing"] = missing
        if blog or missing:
            view["ourAnnotations"] = {entry_id(e): in_notation(e["annotation"], e, puzzle) for e in puzzle["entries"]
                                      if (entry_id(e) in blog or entry_id(e) in missing) and e.get("annotation")}
        keep = keep_words(puzzle, only)
        if keep:
            view["keepWords"] = keep
    sent = sent_back_view(puzzle, only)
    if sent:
        view["sentBack"] = sorted(sent)
    elif (started or {}).get("sentBack"):       # answered since by this run's own check: still its own
        view["sentBack"] = started["sentBack"]
    again = {**recheck_view(puzzle, only), **sent}
    if again:
        view["recheck"] = again
    owed = preamble_grants.fit_owed(puzzle, only if only is not None else map(entry_id, puzzle["entries"]))
    if owed:
        view[preamble_grants.FIT_OWED_KEY] = owed
    if taken := preamble_grants.removed_clued(puzzle, only if only is not None else map(entry_id, puzzle["entries"])):
        view[preamble_grants.REMOVED_KEY] = {"clues": taken, "is": preamble_grants.REMOVED_HOW}
    pointers = [cid for cid, e in puzzle_io.clues_by_id(puzzle)
                if (only is None or cid in only) and preamble_grants.pointed_at(puzzle, e)]
    if pointers:
        view["onlyPoints"] = {"clues": pointers, "is": f"for each of these, {preamble_grants.POINTER_HOW}"}
    drafts = hidden_drafts(puzzle, only)
    if drafts:
        view["draftAnnotations"] = drafts
    leaders = groups.leader_of(puzzle["entries"])
    printed = provenance.printed_answers(puzzle)
    model = ({entry_id(e) for e in puzzle["entries"] if entry_id(e) not in printed}
             if provenance.solution_origin_from_file(puzzle) == "model" else set())
    view["entries"] = [view_line(e, leaders, model) for e in puzzle["entries"]]
    # Each further clue of a light (groups.further) is its own line, keyed
    # "22-across/2": annotate it under that key.
    for cid, i, k, _ in groups.also_clues(puzzle["entries"]):
        line = view_line(groups.as_leader(puzzle, i, k)["entries"][i], leaders, model)
        view["entries"].insert(view["entries"].index(view_line(puzzle["entries"][i], leaders, model)) + 1 + k,
                               cid + line[len(entry_id(puzzle["entries"][i])):])
    # Each answer entered off the grid (offGrid) is its own line, "1-offgrid", or "1-offgrid/2" where the whole of one
    # clue leads to two.
    for cid, _ in groups.line_clues(puzzle):
        e = groups.line_entry(puzzle, cid)
        line = cid + view_line(e, leaders)[len(entry_id(e)):]
        if joined := puzzle["offGrid"][int(cid.split("-")[0]) - 1].get("group"):    # an answer split over lines
            line = line.replace("| - |", f"| {'+'.join(joined)} |", 1)
        view["entries"].append(line)
    # A (MODEL) answer may be corrected only to one its crossings agree with.
    if model:
        grid = grid_rows(puzzle)
        if grid:
            view["grid"] = grid
    # Only annotations of lights linked (same group) to one being written are
    # context worth sending; the rest were ~90% of a tail run's puzzle read and
    # nothing in the check or apply path reads them back from the view.
    linked_ids = set()
    for e in puzzle["entries"]:
        eid = entry_id(e)
        members = set(e.get("group") or ()) | ({eid, leaders[eid]} if eid in leaders else set())
        if members and (members | {eid}) & set(only or ()):
            linked_ids |= members | {eid}
    kept = {entry_id(e): in_notation(e["annotation"], e, puzzle) for e in puzzle["entries"]
            if e.get("annotation") and only is not None and entry_id(e) not in only
            and entry_id(e) in linked_ids}
    kept.update({cid: in_notation(item["annotation"], groups.as_leader(puzzle, i, k)["entries"][i], puzzle)
                 for cid, i, k, item in groups.also_clues(puzzle["entries"])
                 if item.get("annotation") and only is not None and cid not in only
                 and entry_id(puzzle["entries"][i]) in linked_ids})
    if kept:
        view["existingAnnotations"] = kept
    scan, none = scan_state(puzzle) if PICTURES else (None, no_page_image(puzzle))
    if scan:
        view["scan"] = f"{scan.relative_to(ROOT)}: the page these clues were OCR'd from"
        import scan_crop
        if lent := _lent_beside(puzzle["id"]):
            view["scan"] += ("; cut in tiles, this is the first, Read the others too: "
                             + ", ".join(str(p.relative_to(ROOT)) for p in lent[1:]) if lent[1:] else "")
            view["scan"] += "; the whole page is not here, so there is no zoom"
        elif scan_crop.from_pdf(puzzle["id"]):  # a best-effort window of a page PDF, not the filer's clue box
            more = scan_crop.more_tiles(puzzle["id"])
            view["scan"] += ("; the Gale page cut in tiles for reading" + (
                f", this is the first, Read the others too: {', '.join(map(str, more))}" if more else "")
                + f"; `python3 tools/scan_crop.py {puzzle['id']} x0 y0 x1 y1` (fractions of the page) prints the path of a zoom"
                + " (several `ID x0 y0 x1 y1` groups go in that one command; a shell function or loop is refused)")
    elif none:  # not a path: the model would Read it, or ask tools/scan_crop.py and spend a turn on "no crop"
        view["scan"] = "none: no page image can be read for this puzzle, and tools/scan_crop.py finds no crop"
    elif scan_at_home(puzzle):
        view["scan"] = ("none: the page image is kept elsewhere and cannot be opened here. Withhold a clue that needs it, "
                        "saying so; that clue is read again off the page. The check itself withholds a `printedClue` that "
                        f"changes more than {validate_annotations.OCR_MISREAD_EDITS} letters")
        import solve_packet
        # A clue already in `recheck` is told there. Nobody reads the view of hints being landed (PICTURES).
        if doubted := {cid: why for cid, why in (solve_packet.damaged(puzzle) if PICTURES else {}).items()
                       if (only is None or cid in only) and cid not in again}:
            view["pageAway"] = {
                "is": "the text of these clues may be misprinted or cut short, and only the page would show it: hint one if "
                      "its text proves sound, else withhold it in the first write, saying what the text lacks",
                "clues": doubted}
    view_path(path).write_text(json.dumps(view, indent=1, ensure_ascii=False) + "\n",
                               encoding="utf-8")
    return view_path(path)


def stuck_allowance(total):
    """How few nulls count as the last few: everything else is done."""
    return max(3, total // 10)


def notes(puzzle, only=None):
    """Things worth knowing at this point in the run that are not failures.

    Each is said here rather than in tools/annotate_prompt.md because it only
    matters in the state that triggers it, and a rule in the prompt is paid for
    on every run whether or not it is about to matter.

    The blog lookup in particular is disclosed only once every clue but the
    last few is done. Stated up front as "look it up last", every trial run
    looked it up first, and a blog read before the clue is attempted replaces
    the solve rather than rescuing it.
    """
    out = []
    # Advice about annotations this run may not change (`only`) is no use to it.
    mine = [e for e in annotation.view_puzzle(puzzle)["entries"]
            if only is None or entry_id(e) in only]
    cds = [entry_id(e) for e in mine
           if (e.get("annotation") or {}).get("type") == ["cryptic_definition"]]
    if cds:
        out.append(
            f"{', '.join(cds)} typed `cryptic definition`: the one type with no "
            f"checkable wordplay, and the one an unparsed clue can hide in. Hunt for "
            f"the charade or container first (\"Periods on horseback where British "
            f"king into himself?\" reads as a whole-clue definition of CHUKKAS and is "
            f"CHAS around UK + K); keep the type only if the clue has no wordplay.")
    likely = [entry_id(e) for e in mine
              if e.get("solutionConfidence") == "LIKELY" and e.get("annotation")]
    if likely:
        out.append(
            f"{', '.join(likely)} have LIKELY letters: a model filled them from the "
            f"definition and crossings and their wordplay did not parse, and no "
            f"official key will ever correct them. Keep an annotation only if you "
            f"derived the whole answer from the clue yourself; otherwise set it to "
            f"null, because the site would present an invented parse as fact.")
    left = unsolved(puzzle)
    blog = blog_of(puzzle)
    if (left and blog and not is_blind(puzzle)
            and len(left) <= stuck_allowance(len(puzzle["entries"]))):
        host, words = blog
        how = (f"`python3 tools/blog_post.py {puzzle['id']}` prints its post and comments, "
               f"already fetched for you: do not WebSearch for it"
               if blog_post.find(puzzle["id"]) else
               f"WebSearch `{words}`, then WebFetch the post and its comments "
               f"(a lookup before this run found none)")
        out.append(
            f"Stuck on {', '.join(entry_id(e) for e in left)}? {host} blogs this puzzle "
            f"clue by clue: {how} (the comments often have what the blogger missed). "
            f"Take only the mechanism and write every field yourself in this file's "
            f"voice; if the blog does not settle it either, the clue stays null.")
    return out


_DECODER = json.JSONDecoder()


def _ws(text, i):
    while i < len(text) and text[i] in " \t\r\n":
        i += 1
    return i


def _node(text, i):
    """(start, end, members) of the JSON value at text[i]: members is
    [(key or index, key start, child node)] for a container, None
    for a scalar. Raises ValueError on anything that is not JSON."""
    i = _ws(text, i)
    if i >= len(text) or text[i] not in "{[":
        _, end = _DECODER.raw_decode(text, i)
        return i, end, None
    close, members, j = "}" if text[i] == "{" else "]", [], _ws(text, i + 1)
    if text[j:j + 1] == close:
        return i, j + 1, members
    while True:
        k0 = j
        if close == "}":
            key, j = _DECODER.raw_decode(text, j)
            j = _ws(text, j)
            if text[j:j + 1] != ":":
                raise ValueError(f"no colon at {j}")
        else:
            key, j = len(members), j - 1
        child = _node(text, j + 1)
        members.append((key, k0, child))
        j = _ws(text, child[1])
        if text[j:j + 1] == close:
            return i, j + 1, members
        if text[j:j + 1] != ",":
            raise ValueError(f"no comma at {j}")
        j = _ws(text, j + 1)


def _same(a, b):
    return json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def _splice(text, node, new):
    """`new` written in the layout of the value `node` spans in `text`: every
    part `new` shares with it keeps its own characters, and only what changed
    is written afresh, on one line."""
    start, end, members = node
    if _same(json.loads(text[start:end]), new):
        return text[start:end]
    is_obj = isinstance(new, dict)
    if not members or is_obj != (text[start] == "{") or not isinstance(new, (dict, list)):
        return json.dumps(new, ensure_ascii=False)
    keys = list(new) if is_obj else range(len(new))
    old = {m[0]: (n, m) for n, m in enumerate(members)}
    seps = [text[members[n - 1][2][1]:members[n][1]] for n in range(1, len(members))]
    sep = seps[-1] if seps else ", "
    out = [text[start:members[0][1]]]
    for n, key in enumerate(keys):
        if key in old:
            k, (_, k0, child) = old[key]
            if n:
                out.append(seps[k - 1] if k else sep)
            out.append(text[k0:child[0]] + _splice(text, child, new[key]))
        else:
            out.append((sep if n else "")
                       + (json.dumps(key, ensure_ascii=False) + ": " if is_obj else "")
                       + json.dumps(new[key], ensure_ascii=False))
    out.append(text[members[-1][2][1]:end])
    return "".join(out)


def write_pending(pending, ann):
    """Write `ann` over `pending` keeping the run's own layout.

    The run edits the _ann file with string replacements of text it wrote;
    re-dumping the whole file in another layout after a fix-up here made its
    next replacement miss, a wasted turn in one run of eight. So only the
    values that changed are rewritten, and everything else stays byte for byte."""
    try:
        text = pending.read_text(encoding="utf-8")
        node = _node(text, 0)
        if text[_ws(text, node[1]):]:
            raise ValueError("trailing text")
        body = text[:node[0]] + _splice(text, node, ann) + text[node[1]:]
    except (OSError, ValueError):
        body = json.dumps(ann, ensure_ascii=False, indent=2) + "\n"
    pending.write_text(body, encoding="utf-8")


def patch(pending, fix):
    """Merge `fix`, {entry: {field: value or null}}, into `pending`; what is
    wrong, or None."""
    if fix is None or not fix.exists():
        return f"--patch needs a file of {{entry: {{field: value}}}}; got {fix}"
    if not pending.exists():
        return f"no {pending.name} to patch: edit the puzzle file directly"
    try:
        ann, changes = json.loads(pending.read_text(encoding="utf-8")), json.loads(fix.read_text(encoding="utf-8"))
    except ValueError as e:
        return f"not valid JSON: {e}"
    unknown = sorted(set(changes) - set(ann))
    if unknown:
        return f"{fix.name} names entries {pending.name} lacks: {', '.join(unknown)} (keys look like {next(iter(ann), '1-across')!r})"
    for eid, fields in changes.items():
        if not isinstance(fields, dict):     # a whole annotation, or null
            ann[eid] = fields
            continue
        if isinstance(ann[eid], list):       # an array open_rows could not read
            return f"{eid}: give the whole clue in {fix.name}, as an array or an object, not some of its fields"
        if not ann[eid] or annotation.is_model(ann[eid]):
            # The run's shape: explanation and features flat in the clue, whichever
            # shape the file or the patch nests them in, so their keys merge one by one.
            ann[eid], fields = annotation.flatten(ann[eid] or {}), annotation.flatten(fields)
        for k, v in fields.items():
            if v is None:
                ann[eid].pop(k, None)
                for flat in annotation.NESTED.get(k, ()):   # a null block takes its flat keys
                    ann[eid].pop(flat, None)
            elif k in ("notes", "explanation", "features") and isinstance(v, dict) \
                    and isinstance(ann[eid].get(k), dict):
                # One note or sentence is the usual fix: these merge key by key, null
                # removing one, so a patch never re-sends (or loses) the rest.
                merged = {**ann[eid][k], **v}
                ann[eid][k] = {n: t for n, t in merged.items() if t is not None}
            else:
                ann[eid][k] = v
        # Every field nulled is the clue taken back, so it is null, not {}:
        # apply counted {} as landed ("24/24 annotations") while the validator
        # called it blank (timesquick-1703 17A, telegraph-30078 2D, 10-23).
        if ann[eid] == {}:
            ann[eid] = None
    write_pending(pending, ann)
    fix.unlink()
    return None


DATA = TOOLS / "data"
# _ann field -> (table it is filed in, what it must hold, an example). A row is
# keyed "<ID>/<entry id>"; printedClue's row opens with the clue as shown,
# answerTypo's with the letters the paper printed.
FILED = {
    "printedClue": ("source_clue_wrong", '["<the clue corrected to what the paper printed, no count>", "<evidence>"]',
                    '["Fudge the issue", "OCR misread: the anagram needs fudge"]'),
    "setterError": ("setter_error", '["<fodder words as printed>", "<letters the anagram should give>", "<evidence>"]',
                    '["skis Elf oil", "KISSOFLIFE", "the page prints Elf oil: one F short, one L over"]'),
    "answerTypo": ("source_answer_wrong", '["<letters the wordplay builds>", "<evidence>"]',
                   '["MINUSCULE", "NUS + CU in MILE; the grid prints MINISCULE, which the wordplay cannot give"]'),
    # Ours checked against a blog's reading and kept (validate_annotations.BLOG_DISAGREE).
    "blogDisagree": ("blog_disagree", '["<definition|type|blocks, comma separated>", "<why ours stands>"]',
                     '["definition", "the blog underlines Drink, which is the wordplay\'s DRAG; the definition is painter"]'),
}


def clue_as_shown(held, entry, committed, eid=None):
    """The clue a `printedClue` corrects, as file_rows and drop_noop_printed_clue measure it: the
    filed row's served text when the key is filed, else the puzzle file's clue text. A file whose
    clue already differs from HEAD's with no row filed for it (the row lost, e.g. a tree sync
    over tools/data, while apply had written the corrected text: times-24375, 20993, 22276,
    23246, 12-10) is measured against HEAD's clue, the source's reading, so the same
    `printedClue` files the row the validator wants ("clue changed ... under an annotation")
    instead of being dropped as correcting nothing. `committed` is validate_annotations.
    committed_entries(path). `eid` is the clue's id, where `entry` is a clue line, which holds none."""
    text = entry["clue"].get("text") or ""
    if held:
        return held[0]
    was = (committed or {}).get(eid or entry_id(entry))
    if was is not None:
        import enumeration
        if (validate_annotations.clue_words(enumeration.printed(was["clue"]))
                != validate_annotations.clue_words(enumeration.printed(entry["clue"]))):
            return was["clue"].get("text") or text
    return text


class Stopped(Exception):
    """A step's refusal: what the run must put right before anything of its file is applied."""


class Draft:
    """The _ann file `pending` of the puzzle at `path`, as the STEPS mend it: parsed once, and what they
    measure it against worked out once, when first asked for. write() saves a step's changes, and load() then
    reads the file again, so a step always sees what the file holds."""

    def __init__(self, path, pending, data=DATA):
        self.path, self.pending, self.data = path, pending, data
        self.load()

    def load(self):
        """Read the file, forgetting everything worked out from the last reading. `ann` is None when it holds no
        object: apply_annotations says what is wrong with it."""
        for name in ("puzzle", "held", "clue_rows", "committed", "corrected", "by_id"):
            vars(self).pop(name, None)
        self.changed = False
        try:
            ann = json.loads(self.pending.read_text(encoding="utf-8"))
        except ValueError:
            ann = None
        self.ann = ann if isinstance(ann, dict) else None

    def write(self):
        """Save `ann` over the file, in the run's own layout."""
        write_pending(self.pending, self.ann)
        self.changed = True

    @cached_property
    def puzzle(self):
        """The puzzle file as it stands."""
        return read_puzzle_file(self.path)

    @cached_property
    def held(self):
        """{clue id: the entry as the puzzle file holds it, or the clue line no light holds ("7-offgrid")}"""
        return dict(groups.clue_holders(self.puzzle))

    @cached_property
    def clue_rows(self):
        return sharded_table.of_puzzle("source_clue_wrong", self.puzzle.get("id"), self.data)

    @cached_property
    def committed(self):
        return validate_annotations.committed_entries(self.path) or {}

    @cached_property
    def corrected(self):
        """The puzzle with each clue's text as the apply will write it (corrected_puzzle)."""
        return corrected_puzzle(self.path, self.ann)

    @cached_property
    def by_id(self):
        """{clue id: the entry, or the clue line of no light (offGrid) as one, that its hint is read against} (read_by_id), of
        the corrected puzzle. Every mend finds the clue and the answer here (Listener 4269: 60 lines, none of them mended)."""
        lines = {cid: groups.as_entry(self.corrected, cid) for cid, _ in groups.off_grid(self.corrected)}
        return {**lines, **read_by_id(self.corrected["entries"], self.ann)}

    def row(self, eid):
        """The source_clue_wrong row filed for `eid`, or None."""
        return self.clue_rows.get(f"{self.puzzle['id']}/{eid}")

    def shown(self, eid):
        """The clue a `printedClue` of `eid` corrects (clue_as_shown)."""
        return clue_as_shown(self.row(eid), self.held[eid], self.committed, eid)

    def clue(self, eid):
        """The corrected clue text of `eid`; "" for a key that names no clue."""
        return str(((self.by_id.get(eid) or {}).get("clue") or {}).get("text") or "")


def printed_clue(a, eid, draft):
    """The `printedClue` list of `a` when it opens with a clue text and `eid` is a clue of the puzzle, else None."""
    v = a.get("printedClue")
    return v if isinstance(v, list) and v and isinstance(v[0], str) and eid in draft.held else None


def cut_printed_counts(a, eid, draft):
    """Cut the light's own count off a `printedClue` that ends in it ("... senseless pun"
    (7)). The file keeps the count apart from the words, so a row with it
    prints a clue the file never holds, and the check refused the correction it had just
    filed (times-4649, 12-08). Another bracketed figure is the clue's own and stays."""
    import enumeration
    v = printed_clue(a, eid, draft)
    text, count = enumeration.split(v[0]) if v else (None, None)
    if not (text and count and count == draft.held[eid]["clue"].get("enumeration")):
        return False
    a["printedClue"] = [text, *v[1:]]
    return True


def drop_noop_printed_clue(a, eid, draft):
    """Drop a `printedClue` whose corrected clue is the clue as shown. It corrects nothing, so
    removing it is unambiguous: the run meant the clue is fine (or copied it by mistake), and
    file_rows' "corrects nothing" refusal was the top first-check failure in annotation sessions.
    "Shown" is what file_rows measures against (clue_as_shown)."""
    v = printed_clue(a, eid, draft)
    if not v or v[0].strip() != draft.shown(eid).strip():
        return False
    del a["printedClue"]
    return True


def clue_to_mend(held, text):
    """The clue mend_misprinted_clues reads the run's quotes against: the clue as already
    corrected when a source_clue_wrong row is filed (`held`, [served, printed, why]), else the
    file's `text`. The row's served text would have the mend re-derive a one-word fix from the
    quotes and file it over the run's fuller correction: the check that filed a row said OK,
    and the next check (the burn's own, on the _ann file with its printedClue already filed)
    overwrote it and refused (cryptic-21452, 5A "Clevis, a Carolinglan" -> "Clovis, a
    Carolingian": the second word alone came back). A held row's correction is the clue the
    quotes are judged against; file_rows keeps its served text."""
    return held[1] if held and held[1].strip() else text


def corrected_puzzle(path, ann, data=DATA):
    """The puzzle at `path` with each clue's text as the apply will write it: the run's
    `printedClue` in `ann` (the _ann file as parsed), else the clue's filed source_clue_wrong
    row (clue_to_mend), else the file's own text. The mends that measure a hint against the
    clue read this, not the file: a `printedClue` filed on an earlier check is off the _ann
    file, and the file still shows the old text until the hints apply, so a mend that read it
    widened a corrected clue's definition back over the feed's words and set a right
    misdirectedWord to "none" on every check (times-396 26-across, 28-down; the apply then
    refused, and the burn's re-check after restore_puzzle did too, discarding two solves)."""
    puzzle = read_puzzle_file(path)
    clue_rows = sharded_table.of_puzzle("source_clue_wrong", puzzle.get("id"), data)
    for eid, e in groups.clue_holders(puzzle):
        clue = e.get("clue")
        if not isinstance(clue, dict):
            continue
        a = ann.get(eid) if isinstance(ann, dict) else None
        row = a.get("printedClue") if isinstance(a, dict) else None
        if isinstance(row, list) and row and isinstance(row[0], str) and row[0].strip():
            clue["text"] = row[0]
        else:
            clue["text"] = clue_to_mend(clue_rows.get(f"{puzzle.get('id')}/{eid}"), clue.get("text") or "")
    if isinstance(ann, dict) and (puzzle.get("solutions") or {}).get("reopened"):
        # a light sent back holds the answer the apply will file for it
        import apply_solution
        apply_solution.file_reopened(puzzle, ann, apply_annotations.sent_back(path))
    return puzzle


def read_by_id(entries, ann):
    """{entry id: the entry as `ann`'s clue is read against it} (annotation.as_read): one whose whole clue is
    printed at another number (`wordplaySource` and `definitionSource` naming one entry) holds that clue.
    The mends measure a hint against these; a source the puzzle lacks is left for the apply to name."""
    out = {}
    for e in entries:
        a = ann.get(entry_id(e)) if isinstance(ann, dict) else None
        try:
            out[entry_id(e)] = annotation.as_read(e, {"entries": entries}, a)
        except wordplay.WordplayError:
            out[entry_id(e)] = e
    return out


_SURPLUS = r"(?:superfluous|redundant|surplus|extra|extraneous)"
#: The two ways a walkthrough says which word of the clue the preamble takes out: "'memo' is the superfluous word",
#: "the redundant word is 'food'".
SAID_REMOVED = re.compile(rf"""['"‘“]([^'"‘’“”]+)['"’”]\s+is\s+(?:the|an?)\s+{_SURPLUS}\s+word\b"""
                          rf"""|\b{_SURPLUS}\s+word\s+is\s+['"‘“]([^'"‘’“”]+)['"’”]""", re.IGNORECASE)


def fill_removed_word(a, eid, draft):
    """Give `removedWord` to a clue whose own walkthrough names the word the preamble takes out and whose run left the
    field out, which the check met as a word that is no link (linkVocab). Only where the preamble lets the clue hold one,
    the walkthrough names one word, the clue prints it once, and no `def`, leaf or indicator holds it."""
    clue = draft.clue(eid)
    if "removedWord" in a or not a.get("wp") or not definitions.removed_word_device(draft.puzzle, eid):
        return False
    said = str((annotation.nest(a).get("explanation") or {}).get("walkthrough") or "")
    named = {(m.group(1) or m.group(2)).strip().casefold() for m in SAID_REMOVED.finditer(said)}
    found = [m for w in named for m in re.finditer(r"(?<!\w)" + re.escape(w) + r"(?!\w)", clue, re.IGNORECASE)]
    if len(named) != 1 or len(found) != 1:
        return False
    at, end = found[0].span()
    defs = a.get("def") if isinstance(a.get("def"), list) else [a.get("def")]
    held = []
    for text in defs:
        if not isinstance(text, str) or clue.count(text) != 1:
            return False        # where the definition stands is not known
        held.append((clue.index(text), clue.index(text) + len(text)))
    try:
        tree = wordplay.locate(wordplay.parse(a["wp"], clue), clue, held)
    except wordplay.WordplayError:
        return False
    held += [(s, s + len(text)) for s, text in annotation.tree_spans(tree)]
    if any(s < end and at < e for s, e in held):
        return False
    a["removedWord"] = clue[at:end]
    return True


def mend_misprinted_clues(a, eid, draft):
    """Give `printedClue` to a clue of an OCR'd source whose quotes name a clue
    word the clue prints misspelt (mend_misprinted_clue: the quote a word, the clue's not).
    file_rows then files it, so no model turn goes on the refusal."""
    if not from_ocr(draft.puzzle) or eid not in draft.held:
        return False
    shown = clue_to_mend(draft.row(eid), draft.held[eid]["clue"].get("text") or "")
    # a no-op printedClue (the clue as shown) is mended too, from its own evidence, so this
    # runs before drop_noop_printed_clue throws that evidence away
    row = mend_misprinted_clue.mend(a, shown, True)
    if row:
        a["printedClue"] = row
    return bool(row)


def _short_misread_evidence(shown, printed, why):
    """The evidence for an "OCR misread: <word>" note too short to argue the case, built from the
    one place the corrected clue differs from the clue as shown; None unless that is a single run
    of words and the model's own word is among the words that changed (so the note pointed at
    the same spot the code found)."""
    import difflib
    old, new = shown.split(), printed.split()
    ops = [o for o in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
           if o[0] != "equal"]
    if len(ops) != 1:
        return None
    tag, i1, i2, j1, j2 = ops[0]
    gone, came = " ".join(old[i1:i2]), " ".join(new[j1:j2])
    key = lambda t: re.sub(r"\W", "", t).casefold()
    said = {key(t) for t in why[len("OCR misread: "):].split()} - {""}
    changed = {key(t) for t in old[i1:i2] + new[j1:j2]} - {""}
    if not said & changed:
        return None
    if tag == "replace":
        what = f"the feed reads {gone!r} where the corrected clue has {came!r}"
    elif tag == "insert":
        what = f"the feed lacks {came!r}, which the corrected clue has"
    else:
        what = f"the feed has a stray {gone!r}, which the corrected clue drops"
    return f"OCR misread: {what}"


def mend_short_misread_evidence(a, eid, draft):
    """Replace a `printedClue` evidence that is just "OCR misread: <word>" and under the filing
    floor (validate_annotations.clue_row_problems) with the facts code checked: what the feed
    reads and what the corrected clue has there. The word was right; the note was terse, and
    the refusal cost a model turn."""
    v = printed_clue(a, eid, draft)
    if not (v and len(v) == 2 and isinstance(v[1], str) and v[1].startswith("OCR misread: ")):
        return False
    held = draft.row(eid)
    shown = held[0] if held else (draft.held[eid]["clue"].get("text") or "")
    if validate_annotations.is_blank_clue(shown) or shown.strip() == v[0].strip():
        return False
    short = lambda why: any("characters" in x for x in validate_annotations.clue_row_problems(shown, v[0], why))
    why = _short_misread_evidence(shown, v[0], v[1]) if short(v[1]) else None
    if not why or short(why):
        return False
    a["printedClue"] = [v[0], why]
    return True


def drop_unread_rewords(draft):
    """["<entry id> <what was done>"] for each OCR'd clue whose `printedClue` changes more than
    OCR_MISREAD_EDITS letters of the feed's text without evidence opening "Scan reads: ", on a puzzle
    with no scan to read it off (scan_state: certain none). The only outcome of file_rows' refusal
    there is a clue left without a hint, and it stopped the whole check: 10 of 67 burn sessions on
    12-20 lost 2-6 more checks of their bag (ftcryptic-11569 20-down, sundaytimes-2131 6-down,
    independent-5452 11-across ...), none had a crop to look at. The row goes out of the file and
    the clue's text is not touched; what is left of the entry depends on the hint:
      withheld: no committed hint. The entry becomes {"withheld": why} (apply_annotations.
        take_withheld), why built from what the code holds: the clue as held, that no page image
        exists or that this run cannot open it (page_out_of_reach: then marked `recheck`), the run's own reading and
        evidence quoted as what the wordplay would need. A bare null is "not done yet": the burn
        (prereset_plan) lists a blank clue again and again unless withheld_stands, and all_written calls the
        file unfinished.
      left null: a clue held with no words, which takes nothing else (apply_annotations.wordless_clues); or
        a committed hint. A bare null keeps it (apply_annotations.keep_on_null: same answer and clue
        text), so the hint is not discarded and the run's reworded one is not written.
      taken out: the run already withheld the clue; only its stale printedClue goes (the patch merge
        left it beside `withheld`).
    A run lent the puzzle without its page (scan_at_home) has seen no scan, so there a row whose evidence says "Scan
    reads: " goes the same way. With a crop the refusal stays: the run may still read it off (tools/scan_crop.py)."""
    V = validate_annotations
    if not from_ocr(draft.puzzle):
        return []
    import scan_crop
    unseen = scan_at_home(draft.puzzle) and not scan_crop.lent(draft.puzzle["id"])
    stands = (V.WEB_PAGE,) if unseen else (V.SCAN_READ, V.WEB_PAGE)
    out = {}
    for eid, a in draft.ann.items():
        v = printed_clue(a, eid, draft) if isinstance(a, dict) else None
        if not (v and len(v) == 2 and isinstance(v[1], str)):
            continue
        shown, filed = draft.shown(eid), draft.row(eid)
        if filed and list(filed[1:]) == v:
            continue        # read off the page by an earlier run, and sent again
        if not v[1].startswith(stands) and V.ocr_misread_edits(shown, v[0]) > V.OCR_MISREAD_EDITS:
            out[eid] = (shown, v)
    away = bool(out) and page_out_of_reach(draft.puzzle)
    if not out or not (away or scan_state(draft.puzzle)[1]):
        return []
    no_page = ("the page image is not at hand here to read it off, so it could not be checked" if away else
               "no page image exists to read it off, so it cannot be checked")
    wordless = apply_annotations.wordless_clues(draft.puzzle)
    done = []
    for eid, (shown, v) in out.items():
        if eid in wordless:
            draft.ann[eid] = None
            how = "left null (we hold no words of it) in"
        elif "withheld" in draft.ann[eid]:
            del draft.ann[eid]["printedClue"]
            how = "taken out of the withheld clue in"
        elif (draft.committed.get(eid) or {}).get("annotation"):
            draft.ann[eid] = None
            how = "left null (the committed hint stays) in"
        else:
            draft.ann[eid] = {"withheld": (
                f"Clue as held: {shown!r}. The OCR text may be misread or garbled and {no_page}; "
                f"the run's reading would need {v[0]!r} ({v[1]}), which is more than a misread and has no scan behind it.")}
            if away:
                draft.ann[eid][puzzle_io.RECHECK] = puzzle_io.RECHECK_SCAN
            how = "withheld in"
        done.append(f"{eid} {how} {draft.pending.name}")
    return done


def null_wordless(draft):
    """["<entry id> <what went>"] for each clue held with no words (apply_annotations.wordless_clues) that the
    run withheld, or hinted with a `def` quoted from the view's own NO_WORDS: set to null, the one value
    the apply takes there, so the refusal bought a turn to type it (12-29: ftcryptic-11342 29-across,
    telegraph-7323 21-across; `withheld` since 12-23). Runs after file_printed_rows, so a clue the run
    read off the scan has its words by now and keeps its hint. A hint quoting any other words may be a
    clue the scan prints whose `printedClue` was forgotten: it stays for the apply to refuse."""
    words = lambda t: f" {' '.join(re.findall(r'[a-z]+', str(t).lower()))} "
    ours = words(NO_WORDS)
    done = []
    for eid in sorted(apply_annotations.wordless_clues(draft.puzzle) & set(draft.ann)):
        a = draft.ann[eid]
        if not isinstance(a, dict) or "printedClue" in a or draft.clue(eid).strip():
            continue
        if apply_annotations.WITHHELD_KEY in a:
            done.append(f"{eid} (was withheld: {a[apply_annotations.WITHHELD_KEY]})")
        else:
            quotes = a.get("def") if isinstance(a.get("def"), list) else [a.get("def")]
            if not (quotes and all(len(words(q).split()) > 1 and words(q) in ours for q in quotes)):
                continue
            done.append(f"{eid} (its `def` quoted our note, not a clue)")
        draft.ann[eid] = None
    return done


def file_rows(path, pending, data=DATA, page_get=None):
    """file_printed_rows on the _ann file `pending`: (["<field> <entry id>" filed], what is wrong or None)."""
    draft = Draft(path, pending, data)
    try:
        filed = file_printed_rows(draft, page_get) if draft.ann is not None else []
    except Stopped as err:
        return [], str(err)
    if filed:
        draft.write()
    return filed, None


def file_printed_rows(draft, page_get=None):
    """Move each entry's `printedClue`, `setterError` and `answerTypo` in the draft into
    their tables (FILED); ["<field> <entry id>" filed]. Raises Stopped with what is wrong.

    printedClue's row is [clue as shown, clue as printed, evidence], and
    answerTypo's [answer printed, letters corrected, evidence]. What was shown
    or printed is the row's own when the key is already filed, so a re-run does
    not record the mended text as what the source served. An answerTypo's
    letters go into the puzzle file's grid.

    A printedClue whose evidence opens "Web page: <url>" is judged by fetching that page here
    (web_clue_proof: the clue whole in a listing or post for the answer, ours a damaged copy of it)
    and files the proof in the row's evidence; `page_get(url)` stands in for the fetch in tests."""
    ann, puzzle, by_id = draft.ann, draft.puzzle, draft.held
    wants = [(field, eid, a[field]) for field in FILED for eid, a in ann.items()
             if isinstance(a, dict) and field in a]
    if not wants:
        return []
    for field, eid, v in wants:
        width = FILED[field][1].count('"<')
        if not (isinstance(v, list) and len(v) == width
                and all(isinstance(x, str) and x.strip() for x in v)):
            raise Stopped(f"{eid}: {field} must be {FILED[field][1]}, "
                          f"e.g. {FILED[field][2]}; it is {json.dumps(v, ensure_ascii=False)}")
    # Of a clue line only its words are corrected: the other tables are read by light.
    unknown = sorted({eid for field, eid, _ in wants if eid not in by_id or field != "printedClue" and "direction" not in by_id[eid]})
    if unknown:
        raise Stopped(f"{', '.join(unknown)}: not an entry of {puzzle['id']}, so nothing to file")
    answer_rows = sharded_table.of_puzzle("source_answer_wrong", puzzle.get("id"), draft.data)
    printed = provenance.printed_answers(puzzle)
    fixes = {eid: source_rows.held_letters(puzzle, v[0], letters) for field, eid, v in wants if field == "answerTypo"}
    # A misprint crossing a wrong model answer is judged beside that answer's own correction
    # (`answer`, in the same file), which apply checks against the whole grid: judged against the
    # old answer, each correction waited for the other and both clues shipped wrong
    # (telegraph-14885, FRAMES crossing the model's AENEAS, really FRAMED and BEHEAD).
    crossing_fixes = {**apply_annotations.model_corrections(puzzle, ann)[0], **fixes}
    served = {}
    wrong = []
    proved = {}     # entry id -> the evidence code wrote after reading the web page it names
    for field, eid, v in wants:
        if field == "blogDisagree":
            problems = [f"names {f!r}; the fields are {', '.join(validate_annotations.BLOG_FIELDS)}"
                        for f in (x.strip() for x in v[0].split(","))
                        if f not in validate_annotations.BLOG_FIELDS]
        elif field == "setterError":
            problems = validate_annotations.setter_error_problems(puzzle, eid, v, ann[eid])
        elif field == "answerTypo":
            key = f"{puzzle['id']}/{eid}"
            served[eid] = (answer_rows[key][0] if key in answer_rows
                           else source_rows.held_letters(puzzle, printed.get(eid), letters))
            problems = answer_typo.judge(puzzle, eid, v, served[eid], crossing_fixes)
        elif field == "printedClue":
            shown = draft.shown(eid)
            why = v[1]
            if why.startswith(validate_annotations.WEB_PAGE):
                if validate_annotations.web_page_read(shown, v[0], why):
                    pass        # the proof is in the row already (a filed row, sent again)
                elif validate_annotations.is_blank_clue(shown):
                    wrong.append(f"{eid}: printedClue cites a web page for a clue we hold blank: nothing of ours "
                                 f"to show it is this clue's text, so withhold the clue")
                    continue
                else:
                    url = (why[len(validate_annotations.WEB_PAGE):].split() or [""])[0]
                    why, refused = web_clue_proof.evidence(
                        url, shown, v[0], str(by_id[eid].get("solution") or ""), get=page_get,
                        sleep=(lambda _s: None) if page_get else time.sleep)
                    if refused:
                        wrong.append(f"{eid}: printedClue is not proved by the web page: {refused}. "
                                     f"Withhold the clue now ({{\"withheld\": \"<why>\"}}); do not search again")
                        continue
                    proved[eid] = why
            problems = validate_annotations.clue_row_problems(
                "" if validate_annotations.is_blank_clue(shown) else shown, v[0], why)
            # A fixed clue is the words the file holds: a stray digit still
            # glued to a short word ("2as") is a scan speck left in.
            glued = re.search(r"\b\d(?:as|so|in|on|to|of|or|an|at|is|it|be|by|he|me|we)\b", v[0])
            if glued:
                problems.append(f"still has the scan speck {glued.group(0)!r} glued to a word: "
                                f"the fixed clue must read as the clue's own words")
            # The corpus check's rule, held at filing: an OCR'd clue's row
            # mends a misread, never rewords the clue, unless read off the scan.
            V = validate_annotations
            reworded = (from_ocr(puzzle)
                        and V.ocr_misread_edits(shown, v[0]) > V.OCR_MISREAD_EDITS)
            # The validator must open the scan to accept such a row, and ends the whole run without a
            # verdict while the media disk is away (times-20658, 12-05: 29 checked clues put back).
            if reworded and why.startswith(V.WEB_PAGE):
                pass            # proved above, from the page itself
            elif reworded and v[1].startswith(V.SCAN_READ) and downloads.disk_missing() and not _lent_beside(puzzle["id"]):
                problems.append("cites the scan, which cannot be opened now (the media disk is away): drop the row, "
                                "put the clue's text back as it was and leave the entry null")
            elif reworded and not v[1].startswith(V.SCAN_READ):
                problems.append(
                    f"changes more than {V.OCR_MISREAD_EDITS} letters of the OCR's {shown!r}: "
                    f"a misread is a letter or two (judge for fudge), not a reword. Either the scan "
                    f"(`python3 tools/scan_crop.py {puzzle['id']}`) shows the clue and the evidence opens {V.SCAN_READ!r}, "
                    f"or a web page lists the whole clue for this answer and the evidence is "
                    f"\"{V.WEB_PAGE}<its https URL>\" (code fetches it; a page that refuses code cannot be cited), "
                    f"or withhold the clue ({{\"withheld\": \"<why>\"}}). Do not search for more")
        else:
            continue
        if problems:
            wrong.append(f"{eid}: {field} " + "; ".join(problems))
    if wrong:       # every one at once: told of the first only, a run spent a check on each
        raise Stopped("\n  also ".join(wrong))
    tables = {}
    for field, eid, v in wants:
        rows = tables.setdefault(FILED[field][0], {})   # this run's own, never a sibling's
        key = f"{puzzle['id']}/{eid}"
        row = [x.strip() for x in v]
        if field == "printedClue":
            row[1] = proved.get(eid, row[1])
            shown = draft.shown(eid)
            row = ["" if validate_annotations.is_blank_clue(shown) else shown] + row
            source_rows.SOURCE_CLUE_WRONG[(puzzle["id"], eid)] = tuple(row)
        elif field == "answerTypo":
            answer_typo.file_row(puzzle["id"], by_id[eid], served[eid], fixes[eid], row[1], rows)
            del ann[eid][field]
            continue
        elif field == "blogDisagree":
            row[0] = ",".join(x.strip() for x in row[0].split(","))
            validate_annotations.BLOG_DISAGREE[(puzzle["id"], eid)] = tuple(row)
        else:
            validate_annotations.SETTER_ERROR[(puzzle["id"], eid)] = tuple(row)
        rows[key] = row
        del ann[eid][field]
    if fixes:
        # The model answers corrected beside a misprint go in with it: the grid is written once,
        # and a write whose crossings disagree is refused.
        beside, problems = apply_annotations.model_corrections(puzzle, ann)
        if problems:
            raise Stopped("an `answer` beside an answerTypo fails the grid: " + "; ".join(problems))
        if beside:
            puzzle = apply_annotations.with_corrections(puzzle, beside)
    for name, rows in tables.items():
        sharded_table.update(name, rows, draft.data)
    if fixes:
        puzzle_write.write_puzzle_file(draft.path, puzzle)
    take_into_scope(draft.path, puzzle, ann, [eid for field, eid, _ in wants if field == "printedClue"])
    return [f"{field} {eid}" for field, eid, _ in wants]


def take_into_scope(path, puzzle, ann, corrected):
    """A clue the run corrects outside its annotateOnly (stray words another clue's correction
    needs out of it: times-1264 19-across) is no rewrite of a hint. Its entry, emptied by the
    filing, leaves `ann`; with no hint on file it is due for one under its new words, so it
    joins annotateOnly."""
    view = apply_annotations.current_view(path)
    only = apply_annotations.annotate_only(path)
    if only is None:
        return
    hinted = {cid for cid, e in groups.clue_holders(puzzle) if e.get("annotation")}
    outside = [eid for eid in corrected if eid not in only]
    for eid in outside:
        if ann.get(eid) == {}:
            del ann[eid]
    if due := [eid for eid in outside if eid not in hinted]:
        view["annotateOnly"] = only + due
        apply_annotations.view_path(path).write_text(json.dumps(view, ensure_ascii=False, indent=1), encoding="utf-8")


def applied_mends(path, shown):
    """Run each repairs.MENDERS of the "applied" stage on the puzzle file at `path`, rewritten when one mended it,
    saying what each changed and left; the issues that keep the check open."""
    issues = []
    for m in repairs.MENDERS:
        if m.stage != "applied":
            continue
        puzzle = read_puzzle_file(path)
        done, left = repairs.mender_fn(m, "stored")(puzzle, path)
        if done:
            puzzle_write.write_puzzle_file(path, puzzle)
            print(f"\n{m.said} in {shown}: {', '.join(done)}")
        if left:
            print(f"\n{m.left_said}:")
            for line in left:
                print(f"  {line}")
            if m.issue:
                issues.append(m.issue.format(len(left)))
    return issues


def cut_run_on_clues(path):
    """["7d (trailing)"] clues of the unannotated puzzle file at `path` that held another light's whole clue
    (an OCR run-on), mended in the file where unambiguous (mend_run_on_clues). A puzzle with an annotation is
    not touched: its quotes point into the text."""
    done, _ = mend_run_on_clues.mend_file(path, write=True)
    return [f"{lid} ({shape})" for lid, shape in done.items()]


def mend_json(pending):
    """Mend stray closing braces or brackets in `pending`; what was done, or None.

    The run's Write sometimes shuts the top-level object early, after an entry
    (`...}}` then `,` and the next key), or leaves closers too many at the end:
    json.loads says "Extra data" and apply_annotations stops on it, 16 of the 59
    STOPPED first checks in the 11-04 08:00-09:40 UTC window. The run that does it
    usually does it on every entry (`}},` between all 27 of telegraph-27478's, 86 of
    90 STOPPED first checks in the 11-04 14:30-20:30 UTC window, after the single
    mend landed), so the deletion is repeated until the file parses. Deleting the
    one closer that ends the parsed prefix is the only edit that parses, so it is
    made; any other parse error is the run's to read, with the text around it
    (apply_annotations says where)."""
    try:
        text = pending.read_text(encoding="utf-8")
    except OSError:
        return None
    removed = 0
    other = []                                # the other mends made, in words
    if text.lstrip().startswith("```"):       # a code fence opened the file
        text = text.lstrip().split("\n", 1)[1] if "\n" in text.lstrip() else ""
        other.append("opening code fence removed")
    while removed + len(other) <= 2000:
        try:
            data = json.loads(text)
            break
        except ValueError as e:
            if getattr(e, "msg", "") != "Extra data":
                return None
        try:
            first, end = _DECODER.raw_decode(text, _ws(text, 0))
        except ValueError:
            return None
        rest = text[_ws(text, end):]
        if rest.startswith("```") and not rest.strip("`\n\r\t ").strip("json"):
            text = text[:end]                          # a closing code fence
            other.append("trailing code fence removed")
        elif rest[:1].isalpha() and "{" not in rest:   # prose after the object
            text = text[:end]
            other.append("trailing prose removed")
        elif rest[:1] in ("{", "[") and _same_tail(first, rest):
            text = text[:end]                          # the value written twice
            other.append("duplicate copy removed")
        elif text[end - 1:end] not in ("}", "]"):
            return None
        elif rest.startswith(",") and len(rest) > 1:   # object shut early: drop its closer
            text = text[:end - 1] + text[end:]
            removed += 1
        elif re.match(r'"\d+-(?:across|down)"\s*:', rest):   # shut early, comma missing too
            text = text[:end - 1] + "," + text[end:]
            removed += 1
        elif rest and not rest.strip("}] \t\r\n"):    # closers after the end
            text = text[:end]
            removed += 1
        else:
            return None
    else:
        return None
    if not (removed or other) or not isinstance(data, dict):
        return None
    pending.write_text(text, encoding="utf-8")
    said = list(dict.fromkeys(other))
    if removed:
        said.append(f"{removed} stray closing bracket{'s' if removed > 1 else ''} removed "
                    f"(the object was shut early, or had closers after the end)")
    return "; ".join(said)


def _same_tail(first, rest):
    """Whether `rest` is nothing but another copy of the value `first`."""
    try:
        again, end = _DECODER.raw_decode(rest)
    except ValueError:
        return False
    return again == first and not rest[end:].strip("}] \t\r\n`")


def open_rows(pending):
    """Write each clue `pending` gives as an array out as its object (annotate_rows), so
    everything after this reads one shape; what is wrong with an array, or None."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None                # apply_annotations says where
    opened, bad = annotate_rows.from_rows(ann) if isinstance(ann, dict) else (ann, [])
    if opened != ann:
        write_pending(pending, opened)
    return f"write these clues of {pending.name} again (one --patch of whole clues):\n" + "\n".join(bad) if bad else None


def two_values_refusal(pending):
    """What to write when `pending` holds a second, different JSON object after the
    first, or None. Which of the two is meant is not the checker's to guess."""
    try:
        text = pending.read_text(encoding="utf-8")
        json.loads(text)
        return None
    except (OSError, ValueError) as e:
        if getattr(e, "msg", "") != "Extra data":
            return None
    try:
        _, end = _DECODER.raw_decode(text, _ws(text, 0))
    except ValueError:
        return None
    if not text[_ws(text, end):].startswith(("{", "[")):
        return None
    return (f"{pending.name} holds two different JSON values (a second one starts at "
            f"character {_ws(text, end)}): write ONE object keyed by entry id, "
            f"with every clue in it, and nothing after its closing brace")


def fix_directions(draft):
    """Rename each key naming a clue in the wrong direction (`21-down` in a puzzle
    whose only 21 is across), and drop each null keyed by no clue of the puzzle;
    returns ["21-down -> 21-across", "5-down (null, dropped)"].

    Done only when the key is no clue of the puzzle, its other direction is one
    that has no annotation yet, and the two are the only possible reading: the
    run's typo cost a whole STOPPED turn (2 of 59, 11-04)."""
    ann, entries = draft.ann, draft.puzzle["entries"]
    ids = {*draft.held, *groups.leader_of(entries), *(cid for cid, _, _, _ in groups.also_clues(entries))}
    flip = {"across": "down", "down": "across"}
    # A null for a clue the puzzle has not got ("21-down": null beside 21-across) says nothing, and
    # refused the whole file (46 runs, 12-09).
    stray = [k for k, v in ann.items() if v is None and k not in ids and re.fullmatch(r"\d+-(across|down)", k)]
    for key in stray:
        del ann[key]
    renamed = {}
    for key in ann:
        num, _, direction = key.partition("-")
        other = f"{num}-{flip.get(direction, '')}"
        if key not in ids and num.isdigit() and other in ids and ann.get(other) is None \
                and other not in renamed.values():
            renamed[key] = other
    draft.ann = {renamed.get(k, k): v for k, v in ann.items()
                 if not (v is None and k in renamed.values())}    # a renamed key's null placeholder
    return [f"{k} -> {v}" for k, v in renamed.items()] + [f"{k} (null, dropped)" for k in stray]


def fill_missing(draft):
    """Write null for every entry the file has no key for; the ids filled.

    A missing key and a null mean the same thing to the run (not done yet), and
    refusing the whole file over it costs a turn to type nulls."""
    entries = draft.puzzle["entries"]
    continuations = groups.leader_of(entries)
    only = annotate_only(draft.path)
    ids = [entry_id(e) for e in entries if entry_id(e) not in continuations]
    ids += [cid for cid, _, _, _ in groups.also_clues(entries)]
    ids += [cid for cid, _ in groups.line_clues(draft.puzzle)]
    missing = [i for i in ids if i not in draft.ann and (only is None or i in only)]
    draft.ann.update(dict.fromkeys(missing))
    return missing


def respell_answers(a, eid, draft):
    """Rewrite an `answer` typed with the enumeration's commas ("TITUS,
    ANDRONICUS") in display form, spaced.

    The comma is the enumeration's word break, and the letter strip counts it
    as a square; the separator check then fails on a fix no judgement goes into."""
    if not (isinstance(a.get("answer"), str) and "," in a["answer"]):
        return False
    a["answer"] = re.sub(r"\s*,\s*", " ", a["answer"]).strip()
    return True


def drop_derived_keys(a, eid, draft):
    """Remove the keys view() derives (`assembly`, `type`, `blocks`, `indicators`,
    `linkWords`, and `definitions` beside a `def`).
    The validator's "Give `assembly.pieces`" warning invites a run to write them,
    and from_model refuses the whole file over "unknown key assembly" (658
    mentions in 48h): the key is derived from `wp`, so dropping it loses nothing
    and saves the turn."""
    if "wp" not in a:
        return False
    # Stored-shape keys a run copies from the validator's own wording
    # ("or the op is not in the clue" -> noIndicator; "spelling" is `answer`
    # here; `andLit: false` is the key left out): "unknown key noIndicator"
    # was 27 refusals, "spelling" 4, "andLit: false" 5, "wordplay" 3 in the
    # 10-15..17 window. The model shape cannot say the first and last
    # two, so dropping them loses nothing; `spelling` is renamed.
    changed = "spelling" in a and "answer" not in a and isinstance(a["spelling"], str)
    if changed:
        a["answer"] = a.pop("spelling")
    drop = [k for k in annotation.DERIVED_KEYS + ("noIndicator", "spelling", "wordplay")
            if k in a and (k != "definitions" or "def" in a)] + ["andLit"] * (a.get("andLit") is False)
    for k in drop:
        del a[k]
    return changed or bool(drop)


def _parses(wp):
    try:
        wordplay.parse(wp)
        return True
    except wordplay.WordplayError:
        return False


def _mend_unparsed(a, mend):
    """Put `mend`(wp) in place of a `wp` that fails to parse, when that parses; whether it did."""
    wp = a.get("wp")
    mended = mend(wp) if isinstance(wp, str) and not _parses(wp) else None
    if not mended or not _parses(mended):
        return False
    a["wp"] = mended
    return True


def mend_charade_indicators(a, eid, draft):
    """Rewrite a charade order word the parser refuses (`A + B +<after>` with no piece after it,
    `A + B + +<after>` C, a prefix `+<after>(A, B)`) in the shape it takes
    (wordplay.mend_charade_indicator)."""
    return _mend_unparsed(a, lambda wp: wordplay.mend_charade_indicator(wp) if "+" in wp else None)


def mend_wp_syntax(a, eid, draft):
    """Rewrite a `wp` the grammar refuses in a way wordplay.mend_syntax reads one way (a link word
    on the join inside an anagram, a comma list where ana/hid take one piece, letters set off by a
    space, a join with nothing after it)."""
    wp = a.get("wp")
    if not _mend_unparsed(a, lambda wp: wordplay.mend_syntax(wp, draft.clue(eid))):
        return False
    repairs.drop_join_notes(a, wp)
    return True


def mend_model_shapes(a, eid, draft):
    """Run every repairs.MODEL_MENDS rewrite; the names of those that changed the clue. Each mend
    keeps only a rewrite that still gives the answer."""
    return repairs.mend_wp(a, draft.clue(eid), (draft.by_id.get(eid) or {}).get("solution"))


def mend_jokingly(a, eid, draft):
    """Drop the word "jokingly" from a walkthrough that uses it in
    its own voice. It is pure filler ("the pawnbroker is jokingly called
    'uncle'" says the same without it) and the one hedge validate_walkthrough.HEDGES refuses the
    model for over and over: 23 of the 23 hedge refusals in the 11-23 burn were this word. A
    walkthrough whose clue prints the word, or that quotes it, is left to the detector."""
    walk, clue = a.get("walkthrough"), draft.clue(eid).lower()
    if not (isinstance(walk, str) and eid in draft.by_id and "jokingly" not in clue):
        return False
    new = re.sub(r"(^|(?<=[.!?]) )jokingly,? (\w)", lambda m: m[1] + m[2].upper(),
                 re.sub(r"\s+jokingly\b(?![\w'\"’”])", "", walk, flags=re.I),
                 flags=re.I)
    if new == walk or walkthrough_hedges(new, clue):
        return False
    a["walkthrough"] = new
    return True


def mend_misdirected_word(a, eid, draft):
    """Make features.misdirectedWord (nested, or flat on the clue as the model writes it) a word of
    the clue; "widened" or "none", what was done.
    A word that is no clue word but sits inside exactly one is widened to it ("wreck" for
    "shipwreck": validate_features.containing_clue_word). Any other word the clue does not hold is
    "none", the flag's own no: it was a misread the run read past ("layers" for "lavers",
    "hatch" for "haten"), and refused, 4 runs of 5 bought a turn to name an arbitrary other word
    (12-20 audit). The clue is the one its `printedClue` gives, when it has one."""
    # A flat key wins over the nested one (annotation.nest).
    holder = a if "misdirectedWord" in a else a.get("features")
    word = holder.get("misdirectedWord") if isinstance(holder, dict) else None
    if not isinstance(word, str):
        return None
    word = re.sub(r"#\d+$", "", word.strip())
    if len(word.split()) != 1 or word.rstrip(".").lower() == "none":
        return None
    clue = draft.clue(eid)
    if not clue.strip() or validate_features.word_in_clue(word, clue):
        return None
    whole = validate_features.containing_clue_word(word, clue)
    holder["misdirectedWord"] = whole or "none"
    return "widened" if whole else "none"


def mend_assembly_walkthroughs(a, eid, draft):
    """Drop, from a walkthrough, the clauses that are nothing
    but assembly ("'about' puts AN round GNOME": find_renarration.without_assembly);
    a walkthrough left empty becomes "none", the word for a hint that shows
    everything. The app draws every block and indicator step directly above the walkthrough, so
    such a clause adds nothing, and it was the largest single cause of a failed first check (301
    of 600 sampled burn runs, 12-10): the prompt's own rule asked for it. A clause with any
    other content (a convention, a false path, a gloss) stays, and the check still flags the
    clue if what is left names its pieces."""
    walk = a.get("walkthrough")
    new = without_assembly(walk) if isinstance(walk, str) else None
    if new:
        a["walkthrough"] = new
    return bool(new)


def mend_thin_definition_notes(a, eid, draft):
    """Drop, in a clue with one `def`, the `notes` entry for the
    definition's words when it is under 25 characters (validate_annotations: "definition note ... is
    too thin"). Such a note ("noun", "plural ok") says nothing the
    part-of-speech check can use, and the message itself says "explain it or drop it": dropping adds
    no content, and if the definition did disagree with the answer that check now says so."""
    words, notes, wp = a.get("def"), a.get("notes"), a.get("wp")
    if not (isinstance(notes, dict) and isinstance(words, str)):
        return False
    note = notes.get(words)
    if not (isinstance(note, str) and len(note.strip()) < 25) or (isinstance(wp, str) and words in wp):
        return False
    del notes[words]
    return True


def mend_wordplay_only(a, eid, draft):
    """Set `"wordplayOnly": true` on a clue that has a `wp` and
    no `def`, no `definedByPreamble` and no flag, when the flag would pass its own check
    (validate_annotations.wordplay_only_errors: every clue word a leaf or indicator of the
    wordplay). A clue whose wordplay covers every word has no word left
    to define the answer, so the missing `def` can only mean "no definition" (old Times
    "Toad in tripe (anag.)"): 145 + 124 first checks failed on "missing annotation field
    'definitions'" / the schema's `definitions` key over exactly these (12-02). A clue with a word
    left over is a `def` the run forgot, which only the run can name, so it is left. Only a puzzle
    whose style profile allows the clue the flag is mended (docs/STYLE_PROFILES.md 4.3):
    elsewhere the check refuses it, and the run must find the def."""
    if not (isinstance(a.get("wp"), str) and a["wp"] and not a.get("def") and eid in draft.by_id
            and not any(k in a for k in ("wordplayOnly", "definedByPreamble", "andLit"))
            and not a["wp"].lstrip().startswith("cd(")
            and style_profile.of(draft.corrected).allows_flag("wordplayOnly", draft.by_id[eid])):
        return False
    try:
        seen = seen_as(a, draft.by_id[eid], draft.corrected["entries"])
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    if (seen.get("definitions") or seen.get("definedByPreamble") or not seen.get("blocks")
            or validate_annotations.wordplay_only_errors(eid, {**seen, "wordplayOnly": True}, draft.clue(eid))):
        return False
    a["wordplayOnly"] = True
    return True


def mend_and_lit(a, eid, draft):
    """Set `"andLit": true` on a clue whose one `def` is the whole clue
    and whose wordplay uses some of those words, which the check refuses (inDefinition) unless the
    clue is &lit. A definition of every word beside a parse of the same words
    is what &lit means, and the flag's place in a clue's array is the optional object after it: 0 of
    1,792 first checks failed so before the arrays, 9 of 454 after (12-10), each mended with this flag.
    A leaf that is itself the whole clue (a rebus, "HIJKLMNO") is no &lit and is left."""
    if not (isinstance(a.get("wp"), str) and isinstance(a.get("def"), str)
            and not any(k in a for k in ("wordplayOnly", "definedByPreamble", "andLit", "wordplaySource", "definitionSource"))):
        return False
    whole = letters(draft.clue(eid))
    if not whole or letters(a["def"]) != whole:
        return False
    try:
        seen = normalize(a, draft.by_id[eid], draft.corrected["entries"])
        spans = [letters(str(s[k])) for s, k in wordplay._spans(wordplay.parse(a["wp"]))]
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    if whole in spans or not validate_annotations.in_definition(seen):
        return False
    a["andLit"] = True
    return True


def _rewrite(a, mended):
    """Make clue `a` the annotation `mended`, when there is one; whether there was."""
    if mended:
        a.clear()
        a.update(mended)
    return bool(mended)


def mend_phrase_recut(a, eid, draft):
    """Write, into a clue whose `wp` is a `phrase` cut where the
    enumeration cuts (the refusal of validate_shape_ops.phrase_recut), the double definition that
    refusal asks for (annotation.double_def_for_phrase_recut). Only the
    unambiguous shape, with the notes the clue already gives."""
    entry = draft.by_id.get(eid)
    return entry is not None and _rewrite(a, annotation.double_def_for_phrase_recut(
        a, draft.clue(eid), (entry.get("clue") or {}).get("enumeration"), entry.get("solution")))


def mend_bare_cryptic_definition(a, eid, draft):
    """Write `wp` `cd([the clue])` into a clue with one `def` that is
    the whole clue and no `wp` (annotation.cryptic_wp_for_bare_def), dropping an `andLit` it carried.
    The apply refused every one as "no `wp`: only a double definition has no
    wordplay": 48 clues in 17 sessions of 12-12, each a cryptic definition whose run forgot the leaf."""
    return eid in draft.by_id and _rewrite(a, annotation.cryptic_wp_for_bare_def(a, draft.clue(eid)))


FEATURE_KEYS = ("features", "explanation", "misdirectedWord", "joke", "aptDefinition",
                "surface", "walkthrough", "definitionFit")


def mend_flag_features(a, eid, draft):
    """Give `"features": {}` to a clue that carries `wordplayOnly` or
    `definedByPreamble` and none of the explanation or feature keys. The
    prompt says a wordplayOnly clue has no `definitionFit` to write, and a run may write only the flag,
    `wp` and `notes`; no `explanation` means no `features` block: "N clue(s) missing features" was
    576 of 580 clues in 424 first checks (12-07 window). `{}` is "no flag set", which
    annotation.from_model completes with aptDefinition false, as it does for any
    written clue."""
    if not (a.get("wp") and (a.get("wordplayOnly") is True or a.get("definedByPreamble") is True)) \
            or any(k in a for k in FEATURE_KEYS):
        return False
    a["features"] = {}
    return True


def mend_refused_flag(a, eid, draft):
    """Drop a per-clue flag (style_profile.CLUE_FLAGS) the puzzle's style profile refuses ("wordplayOnly
    is not allowed for <source>") from a clue that also has a `def`.
    The flag says the clue has no defining word and the `def` says it has,
    so the flag is the redundant half. The edit is kept only when the file, previewed with the flag
    gone, has no finding left for that clue; otherwise it is put back and the refusal still reaches
    the run. A clue with no `def` (the run must find it) or a `definedByPreamble` is left alone."""
    flags = [f for f in style_profile.CLUE_FLAGS if f in a and not style_profile.of(draft.corrected).allows_flag(f, draft.by_id.get(eid))]
    if not (flags and eid in draft.by_id and a.get("def") and not a.get("definedByPreamble")):
        return False
    entries = draft.corrected["entries"]
    entry = next(e for e in entries if entry_id(e) == eid)
    tag = f"{entry['number']}{'A' if entry['direction'] == 'across' else 'D'}:"
    saved = {f: a.pop(f) for f in flags}
    draft.write()
    errors, _ = preview(draft.path, draft.pending)
    # preview skips a clue whose wordplay is refused, so ask for that too
    if any(m.startswith(tag) for m in errors) or apply_annotations.landed(
            copy.deepcopy(a), copy.deepcopy(entry), entries, "", [], draft.corrected) is None:
        a.update(saved)
        draft.write()
        return False
    return True


def unname_block_notes(a, eid, draft):
    """Rewrite each block note that names its answer, where find_answer_leaks.unname
    can do it without judgement, or else blank the answer's words in the note
    ("...").
    check_block_notes_dont_name_the_answer is the commonest rejection, and each
    one it sends back costs a turn."""
    by_id = draft.by_id
    if not (isinstance(a.get("notes"), dict) and eid in by_id):
        return False
    # The model's notes are its blocks' notes: read each against the
    # block it becomes (the view), rewrite it in `notes`.
    try:
        seen = seen_as(a, by_id[eid], draft.corrected["entries"])
    except (ValueError, KeyError, TypeError):
        return False
    changed = False
    lights = light_solutions(by_id[eid], by_id)
    pieces = pieces_of(seen)
    for key, note in list(a["notes"].items()):
        if not isinstance(note, str):
            continue
        # A block's note is the run's note, or one that leads with more (a
        # rebus's reading, "XC; part of the word excessive is XC ...", a
        # sounded charade's joined leaf notes) and holds it.
        blocks = seen.get("blocks") or []
        block = next((b for b in blocks if b.get("note") == note), None) \
            or next((b for b in blocks if note in str(b.get("note"))), None)
        if block is None:
            continue
        # Rewriting for one name can leave another ("William Tell ... Will
        # Tell": TELL then WILL), so go round until no name is left.
        for _ in range(3):
            again = False
            for name in names(seen["answer"], lights):
                gives = block.get("gives") if name == seen["answer"] else ""
                # What no rule clears is blanked ("...") rather than sent back:
                # 10-24, 8 of 8 refusals were quotes or fragments (apron strings,
                # 'P and A') the model would only have written the same way
                # with a word taken out, at a turn each.
                new = unname(note, name, gives, draft.clue(eid), pieces, blank=True)
                if new:
                    a["notes"][key] = note = new
                    changed = again = True
            if not again:
                break
    return changed


#: What a Step's function is given: each clue written in the model's shape, each clue, or the whole draft.
MODEL, CLUE, DRAFT = "model", "clue", "draft"


@dataclass(frozen=True)
class Step:
    """One mend of the _ann file. `do` is called as `of` says:

      MODEL, CLUE   do(a, entry id, draft)   mends the clue `a` in place; whether it did, or what it did
                                             (a name or names) when `said` has a sentence for each
      DRAFT         do(draft)                mends draft.ann; the ids it changed

    `said` is what the check prints of it, `{file}` the _ann file's name and `{ids}` what was changed."""
    name: str
    do: Callable
    said: str | dict
    of: str = MODEL
    join: str = ", "

    def run(self, draft):
        """Mend `draft`, saved when anything changed: {what was done: [ids]}, the one key True when `said` is one
        sentence."""
        done = {}
        if draft.ann is None:
            return done
        if self.of == DRAFT:
            if ids := self.do(draft):
                done[True] = ids
        else:
            for eid, a in draft.ann.items():
                if annotation.is_model(a) if self.of == MODEL else isinstance(a, dict):
                    what = self.do(a, eid, draft)
                    for each in what if isinstance(what, list) else [what] if what else []:
                        done.setdefault(each, []).append(eid)
        if done:
            draft.write()
        if draft.changed:
            draft.load()
        return done

    def sentences(self, done, draft):
        """What the check prints of run()'s `done`, in the order of `said`."""
        said = self.said if isinstance(self.said, dict) else {True: self.said}
        return [text.format(file=draft.pending.name, ids=self.join.join(done[what])) + "\n"
                for what, text in said.items() if done.get(what)]


def menders(stage):
    """The repairs.MENDERS of `stage` as Steps."""
    def fresh(m):
        return lambda a, eid, draft: bool(repairs.mender_fn(m, "fresh")(
            a, draft.by_id.get(eid), draft.corrected["entries"], draft.corrected))
    return [Step(m.name, fresh(m), m.said + " in {file}: {ids}", CLUE) for m in repairs.MENDERS if m.stage == stage]


# In the order check() runs them.
STEPS = (
    Step("cut_printed_counts", cut_printed_counts,
         "printedClue that ended in its light's count, cut to the clue's words in {file}: {ids}", CLUE),
    Step("mend_misprinted_clues", mend_misprinted_clues,
         "quotes of a clue word the OCR misspelt (the quote a word, the clue's not), "
         "given a printedClue in {file}: {ids}"),
    Step("mend_short_misread_evidence", mend_short_misread_evidence,
         "printedClue evidence that was only the corrected word, rewritten in "
         "{file} from the words that differ: {ids}", CLUE),
    Step("drop_noop_printed_clue", drop_noop_printed_clue,
         "printedClue that corrects nothing (it is the clue as shown), dropped from {file}: {ids}", CLUE),
    Step("drop_unread_rewords", drop_unread_rewords,
         f"printedClue that rewords the OCR's clue by more than {validate_annotations.OCR_MISREAD_EDITS} "
         f"letters with no \"{validate_annotations.SCAN_READ}\" or \"{validate_annotations.WEB_PAGE}\" evidence, "
         "and this run has no scan to read it off, so the row is not filed (the clue's text is unchanged, "
         "the rest of the puzzle is checked): {ids}. Do not file them again.", DRAFT, "; "),
    Step("file_rows", file_printed_rows, "filed in tools/data/ and taken off {file}: {ids}", DRAFT),
    Step("null_wordless", null_wordless,
         "clues we hold no words of, which take null, set to null in {file}: {ids}", DRAFT, "; "),
    Step("respell_answers", respell_answers, "answers written with commas, now spaced in {file}: {ids}", CLUE),
    Step("drop_derived_keys", drop_derived_keys,
         "keys worked out from `wp` (assembly, type, blocks, ...), dropped from {file}: {ids}"),
    Step("unname_block_notes", unname_block_notes,
         "block notes that named the answer, rewritten without it in {file}: {ids}"),
    Step("mend_charade_indicators", mend_charade_indicators,
         "charade order words the parser refuses, moved to the join they name in {file}: {ids}"),
    Step("mend_wp_syntax", mend_wp_syntax,
         "wordplay written in a form the grammar refuses, rewritten in the one form it "
         "takes (no clue word changed) in {file}: {ids}"),
    Step("mend_model_shapes", mend_model_shapes, {
        **{m.name: m.said + " in {file}: {ids}" for m in repairs.MODEL_MENDS},
        repairs.IN_NOTE: "notes saying a leaf's words mean being in its letters, given the words \"so it means in "
                         "...\" that a bare `ins()` needs, in {file}: {ids}"}),
    Step("mend_bare_cryptic_definition", mend_bare_cryptic_definition,
         "clues whose one `def` is the whole clue and that had no `wp`, given the "
         "cryptic definition `cd([the clue])` in {file}: {ids}"),
    Step("mend_phrase_recut", mend_phrase_recut,
         "a `phrase` reading cut where the enumeration cuts, written as the double definition "
         "it is (two `def`s with the notes given, no `wp`) in {file}: {ids}"),
    Step("fill_removed_word", fill_removed_word,
         "clues whose walkthrough names the word the preamble takes out, given it as `removedWord` in {file}: {ids}"),
    *menders("blocks"),
    Step("mend_jokingly", mend_jokingly,
         "walkthroughs using the hedge 'jokingly', the word dropped in {file}: {ids}"),
    Step("mend_misdirected_word", mend_misdirected_word, {
        "none": "misdirectedWord that is no word of the printed clue, set to \"none\" in "
                "{file} (nothing to do): {ids}",
        "widened": "misdirectedWord that sat inside one clue word, widened to the whole word in {file}: {ids}"}),
    Step("mend_assembly_walkthroughs", mend_assembly_walkthroughs,
         "walkthrough clauses that only placed the blocks' pieces (the app draws them), dropped in {file}: {ids}"),
    *menders("signals"),
    Step("mend_thin_definition_notes", mend_thin_definition_notes,
         "definition notes too thin to say anything, dropped in {file}: {ids}"),
    Step("mend_wordplay_only", mend_wordplay_only,
         "clues with no `def` whose wordplay covers every clue word, flagged wordplayOnly in {file}: {ids}"),
    Step("mend_and_lit", mend_and_lit,
         "clues whose `def` is the whole clue the wordplay is built from, flagged andLit in {file}: {ids}"),
    Step("mend_flag_features", mend_flag_features,
         "flagged clues with no features block, given an empty one (no flag set) in {file}: {ids}"),
    Step("mend_refused_flag", mend_refused_flag,
         "clues with a `def` and a flag this source's style profile refuses, the flag dropped in {file}: {ids}"),
    *menders("labels"),
    Step("fix_directions", fix_directions, "keys naming no clue of this puzzle, mended in {file}: {ids}", DRAFT),
    Step("fill_missing", fill_missing, "{file} had no key for {ids}: filled in as null (not done yet)", DRAFT),
)


def wrote(pending):
    """The entry ids the run's annotations file holds an annotation for."""
    try:
        return {k for k, v in json.loads(pending.read_text(encoding="utf-8")).items() if v}
    except (ValueError, OSError, AttributeError):
        return set()


def all_written(path, pending):
    """Whether the run's annotations file holds every clue it was asked for: there is one, and no
    entry in it is null (not done yet) but a linked answer's other lights and the clues held with no
    words (apply_annotations.wordless_clues), which take null. A clean
    check of a half-written file (a redo, whose other clues keep their old hints) is not the end."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        puzzle = read_puzzle_file(path)
        never = set(groups.leader_of(puzzle["entries"])) | apply_annotations.wordless_clues(puzzle)
        return bool(ann) and set(ann) - wrote(pending) <= never
    except (ValueError, OSError, TypeError):
        return False


#: Claude Code keeps 10,000 characters of a hook's context and files the rest away unread.
HOOK_LIMIT = 9500


def hook(raw, env=None):
    """The PostToolUse hook of a fresh run of one puzzle (tools/annotate_run_settings.json):
    the JSON to print when the run has just Written its `tools/_ann_<ID>.json` whole, else "".

    The run used to Write the file, end its turn, and run this check in the next one: a turn
    (and its whole transcript sent again) for a command with nothing to decide. Here the check
    runs on the Write and its report comes back with the Write's result, in the same turn the
    run would have spent on it. Nothing is loosened: it is `main([ID])` itself, and a run that
    ends without a clean report is judged by the harness as before. A file with a clue still
    null is the run in progress and is not checked; one that does not parse is (the check
    mends what it can), and so is a cold solve's once its answers are applied: a puzzle still
    without any has nothing to check hints against. The launcher names the puzzle in CT_AUTO_CHECK,
    so a bag and a resumed run are never checked behind their back. A clean report ends the run, as
    the Bash hook does for a check the run typed itself."""
    env = os.environ if env is None else env
    try:
        event = json.loads(raw)
        written = Path(event["tool_input"]["file_path"])
    except (ValueError, KeyError, TypeError):
        return ""
    named = re.fullmatch(r"_ann_(?!bag_)(.+)\.json", written.name)
    if not named or env.get("CT_AUTO_CHECK") != named.group(1):
        return ""
    stem = named.group(1)
    try:
        path = resolve_puzzle(stem)
    except SystemExit:
        return ""
    pending = default_input(path)
    if written.resolve() != pending.resolve():
        return ""
    try:
        json.loads(pending.read_text(encoding="utf-8"))
        parses = True
    except ValueError:
        parses = False
    except OSError:
        return ""
    if parses and not all_written(path, pending):
        return ""
    try:
        if not any(e.get("solution") for e in read_puzzle_file(path)["entries"]):
            return ""
    except (OSError, ValueError, KeyError):
        return ""
    if event.get("session_id"):
        os.environ["CLAUDE_CODE_SESSION_ID"] = event["session_id"]   # who wrote the hints
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            main([stem])
        except SystemExit as stopped:
            if stopped.code not in (None, 0):
                print(stopped.code)
    report = out.getvalue().strip()
    if len(report) > HOOK_LIMIT:
        report = (report[:HOOK_LIMIT * 2 // 3] + "\n[... the middle of the report left out ...]\n"
                  + report[-HOOK_LIMIT // 3:])
    reply = {"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                    "additionalContext": HOOK_REPORT.format(stem) + "\n" + report}}
    if (RUN_COMPLETE % stem) in report.splitlines():
        reply.update({"continue": False, "stopReason": HOOK_CLEAN})
    return json.dumps(reply)


def unflagged(pending):
    """entry id -> the annotation.ASKED_FLAGS its new annotation does not answer, for each clue
    the run wrote in the model's shape."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return {}
    out = {}
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if isinstance(a, dict) and ("def" in a or "wp" in a):
            feats = annotation.nest(a).get("features")
            left = [k for k in annotation.ASKED_FLAGS if not isinstance(feats, dict) or k not in feats]
            if left:
                out[eid] = left
    return out


def renarrated(path, pending):
    """tools/find_renarration.py's worst rows for the clues this run wrote (every clue when
    it edits the puzzle in place and has no annotations file). A redo of one clue used to be
    failed for the stored walkthroughs of its neighbours: 12-04, 1,534 of a bag day's 1,663
    such rows named clues the session had not written, and cost it an extra check round."""
    mine = wrote(pending) if pending.exists() else None
    return [r for r in scan(path) if r[0] == 0 and (mine is None or r[2] in mine)]


def hint_leak_report(path, pending):
    """[(entry id, answer, [leak, ...])] for the clues this run wrote whose hint
    notes spell a later piece (hint_leaks.leaks_in). Stored annotations the run did not write are the
    corpus's, not this run's to redo."""
    mine = wrote(pending)
    try:
        view = puzzle_io.read_puzzle_view(path)
    except (ValueError, OSError, KeyError, AttributeError):
        return []
    out = []
    for e in view.get("entries", []):
        if entry_id(e) in mine and isinstance(e.get("annotation"), dict):
            found = [l for l in hint_leaks.leaks_in(e["annotation"])]
            if found:
                out.append((entry_id(e), e["annotation"].get("answer"), found))
    return out


BLANK_LINE = re.compile(r"^(\d+[AD](?:,\d+[AD])*): no annotation\. Every clue")


def drop_refused_blanks(line, refused):
    """`line` without the clues in `refused`, or "" if none is left.

    A clue the write refused is still blank in the previewed puzzle, so
    check_every_clue_is_annotated called it unwritten as well, though the run
    wrote it and the refusal above names it with the real reason. That echo
    was 56 of the 80 sessions the 10-14 audit counted as missing a clue
    (38% of first-check failures): runs went looking for a clue they had
    written. Only a clue absent from the _ann file is reported here now."""
    m = BLANK_LINE.match(line)
    if not m or not refused:
        return line
    tags = m.group(1).split(",")
    left = [t for t in tags if t not in refused]
    if not left:
        return ""
    line = ",".join(left) + line[m.end(1):]
    return re.sub(r"With \d+ blank", f"With {len(left)} blank", line) if len(left) > 1 else \
        re.sub(r" With \d+ blank, write every one before running the check again: "
               r"a check of a half-written file costs a turn\.", "", line)


def preview(path, pending):
    """(errors, warnings) the validator would give once `pending` applied.

    When the write is refused, the refusal is only the schema's half of what is
    wrong; without this the rest arrives one turn later, after the refusal is
    fixed. Best effort: an annotation too broken to validate yields nothing."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        puzzle = corrected_puzzle(path, ann)
        continuations = groups.leader_of(puzzle["entries"])
        only = annotate_only(path)
        refused = set()
        # A null keeps a hint exactly as apply keeps it (apply_annotations.keep_on_null): the
        # preview must not report a blank apply would never write.
        committed = apply_annotations.committed_for_run(path)
        relisted = shape_queue.listed_for_run(puzzle)
        withheld = {k: {"why": " ".join(str(v[apply_annotations.WITHHELD_KEY]).split()), "recheck": v.get(puzzle_io.RECHECK)}
                    for k, v in ann.items()
                    if isinstance(v, dict) and apply_annotations.WITHHELD_KEY in v}
        for e in puzzle["entries"]:
            if entry_id(e) in continuations or (only is not None and entry_id(e) not in ann):
                continue
            if ann.get(entry_id(e)) is None or entry_id(e) in withheld:
                if apply_annotations.keep_on_null(e, committed.get(entry_id(e)) or {}, relisted, withheld):
                    continue
                e.pop("annotation", None)
                if entry_id(e) in withheld:
                    e[apply_annotations.WITHHELD] = puzzle_io.withheld_note(entry=e, **withheld[entry_id(e)])
            else:
                # A clue whose wordplay does not check is named by the refusal;
                # the rest are still worth validating.
                new = apply_annotations.landed(ann[entry_id(e)], e, puzzle["entries"], "", [], puzzle)
                if new is None:
                    refused.add(f"{e['number']}{'A' if e['direction'] == 'across' else 'D'}")
                    continue
                e["annotation"] = new
                move_alteration(e)
        apply_also(puzzle, {k: None if k in withheld else v for k, v in ann.items()}, [], withheld,
                   committed, relisted, only)
        try:
            definitions.place_puzzle(puzzle)
        except ValueError as err:
            return [str(err)], []
        with contextlib.redirect_stdout(io.StringIO()):
            _, errors, warnings = validate_annotations.validate_puzzle(puzzle)
        # The refusal above already names the schema's findings by entry id.
        errors = [drop_refused_blanks(e, refused) for e in errors if not e.startswith("schema:")]
        return [e for e in errors if e], warnings
    except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
        # An annotation too malformed to validate: the refusal itself still shows.
        return [], []


NO_NOTE_RE = re.compile(
    r"^\s*(?:ERROR|warn):\s*(\d+)([AD]): block ('(?:[^'\\]|\\.)*'|\"(?:[^\"\\]|\\.)*\") "
    r"> '(\w+)' " + re.escape(validate_annotations.BLOCK_NO_NOTE))


def note_skeleton(report):
    """One --patch file naming every block the report says has no note, so the
    commonest first-check failure (a leaf with letters and no note, in over half
    of all runs) is one Write and one command rather than a fix per clue."""
    import ast
    notes = {}
    for line in report.splitlines():
        m = NO_NOTE_RE.match(line)
        if not m:
            continue
        num, d, frag, gives = m.groups()
        try:
            frag = ast.literal_eval(frag)
        except (ValueError, SyntaxError):
            continue
        key = f"{num}-{'across' if d == 'A' else 'down'}"
        notes.setdefault(key, {"notes": {}})["notes"][frag] = f"<why {frag!r} gives {gives}>"
    return json.dumps(notes, indent=1, ensure_ascii=False) if notes else ""


def name_checks(report):
    """`report` with each validator line ending in the check that wrote it.

    Without the name, a run wanting `--explain` guesses one from the message's
    words (`definition-overlap`) and is refused, a turn each time."""
    templates = None  # read at the first line that has a check to name
    out = []
    for line in report.splitlines():
        if line.startswith((validate_annotations.ERROR_PREFIX, validate_annotations.WARN_PREFIX)):
            if templates is None:
                templates = validator_templates()
            name = rule_name(re.sub(r"^\s*(ERROR|warn):\s*", "", line), templates)
            if name.startswith("check_"):
                line += f" [{name}]"
        out.append(line)
    return "\n".join(out)


def misread(path):
    """([(entry id, printed clue)] as HEAD has the puzzle (the source's
    reading), [what met a misread]) for the puzzle at `path`: "printedClue"
    for a source_clue_wrong row HEAD lacks, scan_queue.DOUBTED_ANSWER for an
    answer a solve set aside as misread (solutions.setAside), and each misread
    check that fails: check_clue_unchanged (the run rewrote the clue to fit its parse) and
    check_anagram_letters (the clue's fodder cannot give the answer's letters),
    and "lostClue" for an entry the run left null (a clue it could not parse,
    which on a scan is most often a garbled reading)."""
    puzzle = read_puzzle_file(path)
    pid = puzzle["id"]
    committed = validate_annotations.committed_entries(path)
    entries = committed if committed is not None else {entry_id(e): e for e in puzzle["entries"]}
    import enumeration
    clues = [(eid, enumeration.printed(e["clue"])) for eid, e in entries.items()]
    why = []
    shard = f"source_clue_wrong/{sharded_table.shard_of(pid)}.json"
    path_rows = DATA / shard
    rows = json.loads(path_rows.read_text(encoding="utf-8")) if path_rows.exists() else {}
    head = subprocess.run(["git", "show", f"HEAD:tools/data/{shard}"], cwd=ROOT,
                          capture_output=True, text=True, check=False)
    held = json.loads(head.stdout) if head.returncode == 0 else {}
    if any(k.split("/", 1)[0] == pid and held.get(k) != v for k, v in rows.items()):
        why.append("printedClue")
    if provenance.set_aside(puzzle):
        import scan_queue
        why.append(scan_queue.DOUBTED_ANSWER)
    errors = []
    validate_annotations.check_clue_unchanged(puzzle, path, errors)
    if errors:
        why.append("check_clue_unchanged")
    # A tree whose anagram fodder cannot give its letters fails the
    # evaluator, so view_puzzle leaves its annotation out: its problem is the
    # misread check_anagram_letters names.
    problems = []
    viewed = annotation.view_puzzle(puzzle, problems)
    failed = {where for where, _ in problems}

    def has_anagram(node):
        return node.get("op") == "anagram" or any(has_anagram(p) for p in wordplay.parts_of(node))
    if any(where in failed and has_anagram(ann.get("wordplay") or {})
           for where, _, ann in puzzle_schema.annotations(puzzle)):
        why.append("check_anagram_letters")
    for e in [] if "check_anagram_letters" in why else viewed["entries"]:
        errors = []
        if e.get("annotation"):
            tag = f"{e['number']}{'A' if e['direction'] == 'across' else 'D'}"
            validate_annotations.check_anagram_letters(pid, entry_id(e), tag, e["annotation"], errors)
        if errors:
            why.append("check_anagram_letters")
            break
    if any("annotation" in e and e["annotation"] is None for e in puzzle["entries"]):
        why.append("lostClue")
    return clues, why


def reread(pid):
    """Queue an OCR re-read of `pid`'s source when its run met a misread;
    0 when one was queued."""
    import scan_queue
    path = resolve_puzzle(pid)
    clues, why = misread(path)
    req = why and scan_queue.request_reread(read_puzzle_file(path), clues, why, one=True)
    if not req:
        return 1
    print(f"{pid}: queued an OCR re-read of {req['filer']} {req['source']} ({', '.join(req['why'])})")
    return 0


def reread_all(pids):
    """reread() for each of `pids`; 0 when one was queued. One that fails is said and costs only itself."""
    rc = 1
    for pid in pids:
        try:
            rc = min(rc, reread(pid))
        except (Exception, SystemExit) as why:
            print(f"{pid}: no OCR re-read asked: {type(why).__name__}: {why}", file=sys.stderr)
    return rc


def withdrawn_path(path):
    """The marker a withdrawn run leaves for the harness (tools/puzzle_worker.sh)."""
    return default_input(path).with_name(f"_withdrawn_{path.stem}.txt")


def withdraw(path, args):
    """Mark this run's work on puzzle `path` as taken back: the harness puts
    the puzzle file back as committed and ships nothing the run wrote.

    `args` is the reason, and for a run stopped only by a rule the preamble
    lifts and `preambleGrants` does not, `--grant KIND` (once per kind) and
    `--clues ids`: kept in a .grant file beside the marker, for the harness to
    have the preamble read again (tools/read_preamble.py --missing)."""
    why, grants, clues = [], [], []
    args = iter(args)
    for a in args:
        if a == "--grant":
            grants.append(next(args, ""))
        elif a == "--clues":
            clues += [c for c in re.split(r"[,\s]+", next(args, "")) if c]
        else:
            why.append(a)
    kinds = puzzle_schema.SCHEMA["properties"]["preambleGrants"]["items"]["properties"]["grants"]["items"]["enum"]
    if unknown := [g for g in grants if g not in kinds]:
        print(f"not withdrawn: no grant is called {', '.join(map(repr, unknown))}. The kinds are {', '.join(kinds)}. "
              f"Run it again with one of those, or with no --grant.")
        return 2
    asked = withdrawn_path(path).with_suffix(".grant")
    if grants:
        asked.write_text(json.dumps({"grants": grants, "clues": clues}) + "\n")
    else:
        asked.unlink(missing_ok=True)
    withdrawn_path(path).write_text((" ".join(why).strip() or "no reason given") + "\n")
    shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    print(f"withdrawn: when this run ends, {shown} is put back as committed and "
          f"nothing this run wrote ships. Do not edit it or run git. Stop now: end "
          f"with your final line naming the entries that beat you.")
    return 0


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    if argv[0] == "--hook":  # the PostToolUse hook's event on stdin; see hook()
        print(hook(sys.stdin.read()))
        return 0
    if argv[0] == "--reread":
        return reread_all(argv[1:])
    if argv[0] == "--refused" and len(argv) > 1:  # ID [SINCE]: the clues the checker refused, and the rule
        print(apply_annotations.refusal_summary(argv[1], argv[2] if len(argv) > 2 else ""))
        return 0
    if argv[0] == "--nothing-due":  # exit 0: hinted, nothing missing, nothing listed
        try:
            return 0 if nothing_due(read_puzzle_file(resolve_puzzle(argv[1]))) else 1
        except (SystemExit, OSError, ValueError, KeyError):
            return 1
    if argv[0] == "--unhinted":  # prints how many clues have no hint a run could write
        print(unhinted_id(argv[1]))
        return 0
    if argv[0] in ("--show", "--try") and len(argv) > 3 - (argv[0] == "--show"):
        import clue_peek
        puzzle = read_puzzle_file(resolve_puzzle(argv[1]))
        print(clue_peek.show(puzzle, argv[2:]) if argv[0] == "--show"
              else clue_peek.try_wp(puzzle, argv[2], " ".join(argv[3:])))
        return 0
    if argv[0] == "--view" and len(argv) > 2:  # a bag: one load, each id's view path
        failed = 0
        for pid in argv[1:]:
            try:
                print(write_view(resolve_puzzle(pid)).relative_to(ROOT))
            except (SystemExit, OSError, ValueError, KeyError) as err:
                print(f"--view {pid} failed: {err}", file=sys.stderr)
                failed = 1
        return failed
    if argv[0] == "--view":
        print(write_view(resolve_puzzle(argv[1])).relative_to(ROOT))
        # `python3 -c` over this file failed in ~100 runs a window: `entries` is a
        # list of STRINGS (d['entries'][0].get raises), and before this command ran
        # the file did not exist. Say both once, where the path is handed out.
        # (stderr: daily_update.sh captures stdout as the path)
        print("(JSON: `entries` is a list of strings '1-across | group | ANSWER | clue (enum)', "
              "not objects: Read the file, no script needed. The full puzzle is "
              "puzzles/<series>/<year>/<id>.json, whose entries have `number` and "
              "`direction`, no `id`: see them with `annotate_check.py --show <ID> 6-down`.)", file=sys.stderr)
        return 0
    if argv[1:2] == ["--withdraw"]:
        return withdraw(resolve_puzzle(argv[0]), argv[2:])
    with validate_committed.steady_head():
        return check(argv)


def check(argv):
    """main() for a puzzle id: mend its _ann file, apply it, and report what the validator says; the exit status."""
    by = []
    if "--partial" in argv:   # a bag run: write the clues that pass, report the rest
        argv.remove("--partial")
        by = ["--partial"]
    if "--by" in argv:
        at = argv.index("--by")
        by += argv[at:at + 2]
        del argv[at:at + 2]
    path = resolve_puzzle(argv[0])
    stem = path.stem
    shown = path.relative_to(ROOT) if path.is_relative_to(ROOT) else path
    pending = default_input(path)
    # A blog-series puzzle is cross-checked against the posts on the media share: with the share
    # away nothing is applied or saved (never a save that skips the cross-check), and the run ends
    # here, deferred (75), for the worker to retry (12-14: four sessions polled the share for up to
    # 14 minutes and the puzzles were parked as failed). One home lent out, having found it has no post, has
    # nothing to be checked against (corroborate.lent_without_post).
    import corroborate
    if corroborate.needs_posts(stem) and not corroborate.lent_without_post(stem) and downloads.away():
        print(f"annotate_check {stem}: deferred, the blog cross-check needs the media share, which is away. "
              f"{downloads.STOP_NOW}.")
        return downloads.DEFERRED_RC
    issues = []
    patched = None
    if argv[1:2] == ["--patch"]:
        # The run's Write shuts objects early in a patch file as in the _ann file, and patch()
        # reads both before the mend below would see them: 9 STOPPED first checks in 36h.
        for each in (pending, Path(argv[2]) if len(argv) > 2 else None):
            if each is not None and each.exists():
                said = mend_json(each)
                if said:
                    print(f"{each.name} did not parse; {said}\n")
        # The _ann file's arrays only: one in the patch is that whole clue, replaced (as a bad one is).
        open_rows(pending)
        err = patch(pending, Path(argv[2]) if len(argv) > 2 else None)
        if err:
            print(f"annotate_check {stem}: STOPPED — {err}")
            return 2
        patched = Path(argv[2]).name
        print(f"merged {patched} into {pending.name} and deleted it\n")

    put_back = put_back_filed.put_back(path)
    if put_back:
        print(f"filed apart from the hints and changed in {shown}, put back as filed: {', '.join(put_back)}\n")

    run_on = cut_run_on_clues(path)
    if run_on:
        print(f"clues that held another light's whole clue (an OCR run-on), cut to their own words in "
              f"{shown}: {', '.join(run_on)}\n")

    linked = link_see_pointers.mend_file(path)
    if linked:
        print(f"linked clues whose printed label had been copied into their words, linked and cut to their own words in "
              f"{shown}: {', '.join(linked)}\n")

    if pending.exists():
        mended = mend_json(pending)
        if mended:
            print(f"{pending.name} did not parse; {mended}\n")
        refusal = two_values_refusal(pending) or open_rows(pending)
        if refusal:
            print(f"annotate_check {stem}: STOPPED — {refusal}")
            return 2
        draft = Draft(path, pending)
        try:
            for step in STEPS:
                for line in step.sentences(step.run(draft), draft):
                    print(line)
        except Stopped as err:
            print(f"annotate_check {stem}: STOPPED — {err}")
            return 2
        bare = unflagged(pending)
        if bare:
            # Asked for, never refused: the exit code is the validator's, and a clue left
            # unanswered lands with a no.
            print('flags not answered (write each one, a no too: joke "pun", "absurd" or "none"; '
                  'aptDefinition true or false): '
                  + "; ".join(f"{eid} {' and '.join(ks)}" for eid, ks in bare.items()) + "\n")
            issues.append(f"{len(bare)} clue(s) with flags not answered")
        rc, out = run_apply([stem, str(pending), "--no-validate", *by])
        print(out)
        if rc == downloads.DEFERRED_RC:   # apply met the share away or a refused file: nothing was saved
            why = downloads.STOP_REFUSED if downloads.REFUSED_LINE in out else downloads.STOP_NOW
            print(f"annotate_check {stem}: deferred, nothing was applied and {shown} is unchanged. {why}.")
            return downloads.DEFERRED_RC
        # A bag run (--partial) writes the clues that pass and keeps the old hint
        # on the ones apply refused. The file as it stands may then validate, and
        # "done" would end the run on a redo that never landed: 150 bag puzzles in
        # one burn (11-03) committed nothing, logged as "produced no change". The
        # refusals are this run's to fix (or null), so they keep the check open.
        left = re.search(r"(\d+) clue\(s\) left out, the rest written", out)
        if left:
            issues.append(f"{left[1]} clue(s) left out by apply_annotations (reasons above; "
                          f"fix each or give it null to keep the old hint)")
        if rc:
            # Nothing downstream is about this puzzle if the annotations never
            # landed in it, and reporting the old file's state as this run's
            # would be a lie in the direction of "fine".
            errs, warns = preview(path, pending)
            if errs or warns:
                print("\nwhat the validator says about the same annotations, so both "
                      "lists are fixed in one edit:")
                print(name_checks("\n".join(
                    [f"{validate_annotations.WARN_PREFIX}{w}" for w in warns]
                    + [f"{validate_annotations.ERROR_PREFIX}{e}" for e in errs])))
            print(f"\nannotate_check {stem}: STOPPED — the annotations were not "
                  f"applied, so {shown} is unchanged. Fix everything above in "
                  f"{pending.name} in one edit and re-run.")
            return 2
    else:
        print(f"no {pending.name}, so nothing to apply — checking "
              f"{shown} as it stands")

    issues += applied_mends(path, shown)

    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        vrc = validate_annotations.main([stem])
    vout = buf.getvalue().rstrip()
    print("\n" + name_checks(vout))
    errors = sum(l.startswith(validate_annotations.ERROR_PREFIX)
                 for l in vout.splitlines())
    warns = sum(l.startswith(validate_annotations.WARN_PREFIX)
                for l in vout.splitlines())

    skeleton = note_skeleton(vout)
    if skeleton:
        print("\nthe missing block notes as one --patch file (fill each \"<why ...>\" "
              "with the sentence, Write it, add `--patch <file>`):")
        print(skeleton)

    given = hint_leak_report(path, pending) if pending.exists() else []
    if given:
        print("\npiece notes that spell a later piece (one hint buys one unit, one piece "
              "per hint):")
        for eid, answer, found_here in given:
            print(f"  {eid} ({answer})")
            for l in found_here:
                print(f"      note on {l['at']!r} spells {l['names']!r} "
                      f"({hint_leaks.SHAPES[l['shape']]}): {l['note']}")
        print(hint_leaks.REDO)
        issues.append(f"{sum(len(f) for _, _, f in given)} piece note(s) spelling a later piece")

    found = list(leaks([stem]))
    if found:
        print("\nblock notes that say the answer out loud "
              "(the walkthrough is the reveal, not the blocks):")
        for f in found:
            print(f"  {f['entry']} ({f['answer']}, {clue_types.labels(f['type'])})")
            for n in f["notes"]:
                print(f"      {n['clueFragment']}: {n['note']}")
        issues.append(f"{sum(len(f['notes']) for f in found)} answer leak(s)")

    rows = renarrated(path, pending)
    if rows:
        print("\nwalkthroughs that only re-narrate their own blocks "
              "(say what the blocks CANNOT show; this is a review list, not a validator check, "
              "so there is nothing to --explain: reword the walkthrough):")
        for _, _, cid, answer, hits, walk in rows:
            print(f"  {cid} {answer} names {', '.join(hits)}\n      {walk}")
        issues.append(f"{len(rows)} re-narrated walkthrough(s)")

    # The puzzle is JSON; the .js shim is build output, so the file that has
    # to parse is this one, and json does it without shelling out to node.
    try:
        json.loads(path.read_text(encoding="utf-8"))
    except ValueError as err:
        print(f"\n{shown} is not valid JSON:\n{err}")
        issues.append("the file is not valid JSON")

    write_view(path)
    advice = notes(read_puzzle_file(path), annotate_only(path))
    if advice:
        print("\nworth knowing now (not failures):")
        for line in advice:
            print(f"  - {line}")

    # Warnings alone leave the annotations applied and valid. Runs that chased
    # them (nation-1621: 6 of 7 post-OK rounds on one advisory line; across 82
    # sessions 305 checks after the first no-ERROR report, most of them on the
    # cryptic-definition cap and "never shows the intermediate letters") are
    # told here that the run is over. Blog warnings are the exception: a blog
    # backfill is asked to clear exactly those.
    blog = any("_against_blog]" in l for l in vout.splitlines()
               if l.startswith(validate_annotations.WARN_PREFIX))
    advisory = bool(warns) and not errors and not issues and not blog
    counts = ([f"{errors} ERROR"] if errors else []) + \
             ([f"{warns} warn"] if warns else []) + issues
    print(f"\nannotate_check {stem}: " + (
        "applied, index refreshed, " + f"{warns} advisory warn — done" if advisory
        else ", ".join(counts) if counts else "clean, index refreshed — done"))
    waits = awaiting_preamble(path, vout, errors)
    if waits:
        print(f"{', '.join(waits)} lean on a preamble this puzzle's file does not hold, and "
              f"that is the only thing wrong. No edit mends it and you cannot fetch it "
              f"(a search will not find it): leave {pending.name} as it stands, do not "
              f"withdraw, and end the run now. The puzzle is held until its preamble is filed.")
        print(STOP_NOW)
    if advisory:
        print("The annotations are applied and valid; the warns above are advisory "
              "and several (the cryptic-definition cap, 'never shows the "
              "intermediate letters') often cannot be satisfied honestly. Do not "
              "run this command again to chase them. If one fix is obvious and "
              "cheap, make it in the same single edit and do not re-check.")
    if not counts or advisory:
        # Otherwise a clean run spends its last turn trying to `rm` the patch
        # file, which needs an approval the run cannot give.
        print("Nothing to tidy up: --patch files are deleted when merged and "
              "tools/_* is ignored by git. The run is finished.")
        # Runs kept going after a clean check, re-reading and summarising,
        # ~3-4% of the burn's spend (10-08..12): said here, where they look.
        print(STOP_NOW)
        if all_written(path, pending):
            print(RUN_COMPLETE % stem)
    if counts and not advisory and not waits:
        # Two callers: the annotate run, which hands over tools/_ann_<ID>.json,
        # and the field backfills, which edit the puzzle in place. Naming a file
        # that is not there is an invitation to go looking for it.
        where = (f"tools/{pending.name}" if pending.exists()
                 else f"{shown}")
        via = (" (for many clues, Write {entry: {field: value}} to a file and add "
               "`--patch <file>` to this command)" if pending.exists() else "")
        print(f"Fix ALL of these in one edit of {where}{via}, then run "
              f"this command again. Re-running to confirm one fix at a time "
              f"costs a turn per warning and tells you nothing this run did not.")
        print("Any line you cannot act on: "
              "`python3 tools/validate_annotations.py --explain <the [check_name] "
              "after it>` prints that check's own source. Do not open the file itself.")
    return vrc


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
