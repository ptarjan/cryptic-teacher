#!/usr/bin/env python3
"""Everything that must be true of a puzzle's annotations, in one command.

    python3 tools/annotate_check.py cryptic-30098
    python3 tools/annotate_check.py --view cryptic-30098   # the run's input
    python3 tools/annotate_check.py --view ID ID ...       # a bag: one load, a path per line
    python3 tools/annotate_check.py --show ID 6-down ...   # clues as filed: answer and annotation
    python3 tools/annotate_check.py --try ID 6-down "<wp>"  # does this wp give the answer?
    python3 tools/annotate_check.py --unhinted ID              # how many clues lack a hint a run could write
    python3 tools/annotate_check.py --nothing-due-many ID ...  # "ID 1|0" per line (1: nothing due); ids on stdin if none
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
import fetch_puzzle
import clue_types
import definitions
import groups
import mend_cryptic_definition
import mend_bare_signal
import mend_crossref_words
import mend_misprinted_clue
import mend_run_on_clues
import repairs
import provenance
import puzzle_schema
import shape_queue
from groups import entry_id
import series
import style_profile
import validate_annotations
import web_clue_proof
import validate_committed
import validate_definition
import validate_features
from validate_walkthrough import walkthrough_hedges
import wordplay
from apply_annotations import (
    annotate_only, apply_also, current_view, default_input, move_alteration, normalize, view_path)
from fetch_puzzle import clued, read_puzzle_file, resolve_puzzle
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
    """The clues still without a hint that a run can write (fetch_puzzle.unannotated), less a
    blind run's misses (validate_annotations decides those)."""
    misses = validate_annotations.blind_misses(puzzle["id"])
    return [e for cid, e in fetch_puzzle.unannotated(puzzle) if cid not in misses]


def is_blind(puzzle):
    """A blind run is hiding the key: a blog would hand it back."""
    return ((ROOT / ".blind" / f"{puzzle['id']}.json").exists()
            or not fetch_puzzle.puzzle_is_solved(puzzle))


# What the annotate run reads the puzzle from: the clues, answers and grid, and
# nothing that says where the answers came from. solutions.blog names the blog
# the key was taken from, and a run that can see that URL fetches it before
# trying a single clue; the blog is disclosed by notes() below, once the run is
# stuck, and not before. A whitelist, so a new top-level field stays hidden
# until someone decides the run should see it.
VIEW_KEYS = ("id", "number", "series", "name", "setter", "dimensions", "preamble",
             "preambleGrants", "themeClue", "cluesUnplaced", "sharedLights", "entries")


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
    again, nation-3403), none on a numerical (`numeric`: no hint of it can be checked), and not a clue published with no text (nothing to solve, nothing
    owed: listener-93 15-across, 21-across), the same two the annotate pickers leave out."""
    import puzzle_integrity
    flagged = shape_queue.flagged(puzzle)
    if not flagged or puzzle_integrity.awaits_preamble(puzzle) or puzzle.get("numeric") is True:
        return []
    # Nor a clue a run withheld for the text it still has: its row outlives the hint, and the burn
    # bought azed-1906 14-across three times on 12-04 for the same "withheld".
    readable = {entry_id(e) for e in clued(puzzle["entries"]) if not fetch_puzzle.withheld_stands(e)}
    return [cid for cid in flagged if cid in readable]


def unhinted(puzzle):
    """The ids of the clues a run could still write a first hint for: no annotation, readable
    (on an OCR'd puzzle also the blank ones, which the scan may print), and not withheld for the
    text they still have (fetch_puzzle.unannotated). A redo that changed nothing is a
    failure of the puzzle only when this is not empty; with none, it kept every old hint."""
    missing = {cid for cid, _ in fetch_puzzle.unannotated(puzzle)}
    if (puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS:
        # A clue the OCR lost is the run's too: the scan may print it, and
        # a source_clue_wrong row with "" served restores it.
        missing |= {cid for cid, e in fetch_puzzle.unannotated(puzzle, every=True)
                    if validate_annotations.is_blank_clue(e["clue"].get("text", ""))
                    and not fetch_puzzle.withheld_stands(e)}
    return missing


def refused_due(puzzle):
    """{clue id: why} for each clue withheld by an earlier run on grounds the check now refuses
    (validate_annotations.withheld_refused). The check fails the puzzle until such a clue is written, so
    the run it checks has to be allowed to write it: left out of annotateOnly, its fix was refused as a
    rewrite and bought a second pass (12-22: 40 of 81 burn sessions)."""
    withheld = fetch_puzzle.withheld_clues(puzzle)
    return {cid: withheld[cid]
            for cid in validate_annotations.withheld_refused(style_profile.of(puzzle), withheld)}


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
    everything = fetch_puzzle.clues_by_id(puzzle)
    clues = [e for _, e in everything if e.get("direction") != groups.OFF_GRID]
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
    if before is None and (not only or not any(e.get("annotation") for e in clues)):
        return None
    return only


def nothing_due(puzzle):
    """Whether a run on this puzzle would have nothing to write: it has hints,
    every clue a run could write has one, and no clue is on the shape list.
    to_write answers None for that case (the whole puzzle), which is right
    for a hand-started re-annotation and wrong for the burn: a queue entry
    gone stale (its shape rows pruned since the plan was read) bought a
    whole-puzzle rewrite of azed-2573 (b5320ba868, ~114k tokens, 36 clues
    already hinted). The burn skips such a puzzle (pool_launch)."""
    clues = [e for e in puzzle["entries"] if entry_id(e) not in groups.leader_of(puzzle["entries"])]
    return (to_write(puzzle, None) is None
            and any(e.get("annotation") for e in clues))


def nothing_due_id(pid):
    """nothing_due for a puzzle id as 1 or 0, 0 when it cannot be read (the
    single-id --nothing-due answers exit 1 there): the batch form's value."""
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
        letters = fetch_puzzle.grid_alphabet(puzzle).sub("", (e.get("solution") or "").upper())
        for i in range(e.get("length") or len(letters)):
            cx, cy = (x + i, y) if e.get("direction") == "across" else (x, y + i)
            if cy < rows and cx < cols:
                c = letters[i] if i < len(letters) else "-"
                if grid[cy][cx] in (".", "-"):
                    grid[cy][cx] = c
    return ["".join(r) for r in grid]


def view_line(e, leaders, model=()):
    """One entry as a line: id | group | SOLUTION | clue (enumeration). An
    answer in `model` is marked (MODEL): a cold solve's, which the run may
    correct (apply_annotations.model_corrections)."""
    clue = e["clue"]
    words = clue.get("text") or "(no clue printed)"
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
    if e.get("alteration"):
        solution += f" (alteration from {e['alteration']['from']})"
    if annotation.whole_source(e):
        solution += f" (whole clue printed at {e['wordplaySource']})"
    elif e.get("wordplaySource"):
        solution += f" (wordplay in the clue of {e['wordplaySource']})"
    if e.get("definitionSource") and not annotation.whole_source(e):
        solution += f" (definition in the clue of {e['definitionSource']})"
    return f"{eid} | {group} | {solution} | {words}"


def scan_path(puzzle):
    """tools/_scan_<id>.png, the printed clues of a puzzle OCR'd off an
    archive.org scan (tools/scan_crop.py), copied beside the run's view so
    its Read reaches it; None when the puzzle has no scan to show."""
    return scan_state(puzzle)[0]


def no_page_image(puzzle):
    """Whether scan_state would answer (None, True), a certain no, asked without cutting a crop."""
    import edition_commit
    import scan_crop
    if not (edition_commit.off_a_scan(puzzle) or scan_crop.has_gale_doc(puzzle)):
        return True
    if (puzzle.get("source") or {}).get("retrievedFrom") not in provenance.OCR_CHANNELS or downloads.share_unreachable():
        return False
    return not scan_crop.can_crop(puzzle["id"])


def scan_state(puzzle):
    """(path, none): scan_path's answer, and whether a None is certain. Not when
    the share is down or dropped mid-read (nothing concluded), nor when the
    puzzle is outside provenance.OCR_CHANNELS but scan_crop would still cut a
    crop for it: only a puzzle scan_crop answers "no crop" for is certain.
    CT_NO_PAGE_IMAGE=1 says that home, which has the pages, has answered so (tools/cloud_run.sh)."""
    if os.environ.get("CT_NO_PAGE_IMAGE") == "1":
        return None, True
    import edition_commit
    import scan_crop
    off_scan = edition_commit.off_a_scan(puzzle) or scan_crop.has_gale_doc(puzzle)  # else scan_crop.crop raises NoCrop before reading anything
    if (puzzle.get("source") or {}).get("retrievedFrom") not in provenance.OCR_CHANNELS:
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
    out = {cid: f"withheld before ({why}), which the check refuses for this source and era: write its `wp` "
                f"with no `def` and `\"wordplayOnly\": true`, or, if something else stops it, withhold it "
                f"again giving that reason."
           for cid, why in refused_due(puzzle).items() if only is None or cid in only}
    for cid, e in fetch_puzzle.clues_by_id(puzzle):
        held = e.get(fetch_puzzle.WITHHELD)
        if (isinstance(held, dict) and held.get(fetch_puzzle.RECHECK) and "annotation" not in e
                and (only is None or cid in only)):
            if held[fetch_puzzle.RECHECK] == fetch_puzzle.RECHECK_PREAMBLE:
                out[cid] = (
                    f"withheld before ({held.get('why', '')}); looked at again because {held[fetch_puzzle.RECHECK]}. "
                    f"Read `preamble` and hint it. If it still cannot be hinted honestly, withhold it again with "
                    f"{{\"withheld\": \"<why>\"}}.")
                continue
            out[cid] = (
                f"withheld before ({held.get('why', '')}); looked at again because {held[fetch_puzzle.RECHECK]}. "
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
    held = {cell: ch for e in puzzle["entries"] if e.get("solution") for cell, ch in zip(groups.cells(e), e["solution"])}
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
    if (puzzle.get("source") or {}).get("retrievedFrom"):
        view["source"] = {"retrievedFrom": puzzle["source"]["retrievedFrom"]}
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
    if style_profile.of(puzzle).level("anagram.unsignalled") != "error":
        view["unsignalledAnagrams"] = style_profile.UNSIGNALLED_VIEW    # annotate_prompt.md: no key, not allowed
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
            view["flagged"] = {c: f"the hint on file has a wrongly shaped wordplay tree ({r}): "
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
    drafts = hidden_drafts(puzzle, only)
    if drafts:
        view["draftAnnotations"] = drafts
    leaders = groups.leader_of(puzzle["entries"])
    printed = provenance.printed_answers(puzzle)
    model = ({entry_id(e) for e in puzzle["entries"] if entry_id(e) not in printed}
             if provenance.solution_origin_from_file(puzzle) == "model" else set())
    view["entries"] = [view_line(e, leaders, model) for e in puzzle["entries"]]
    # Each further answer a light starts (alsoLeads) is its own line, keyed
    # "22-across/2": annotate it under that key.
    for cid, i, k, _ in groups.also_clues(puzzle["entries"]):
        line = view_line(groups.as_leader(puzzle, i, k)["entries"][i], leaders, model)
        view["entries"].insert(view["entries"].index(view_line(puzzle["entries"][i], leaders, model)) + 1 + k,
                               cid + line[len(entry_id(puzzle["entries"][i])):])
    # Each clue entered off the grid (offGrid) is its own line, "1-offgrid".
    view["entries"] += [view_line(groups.as_entry(puzzle, cid), leaders) for cid, _ in groups.off_grid(puzzle)]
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
    scan, none = scan_state(puzzle)
    if scan:
        view["scan"] = f"{scan.relative_to(ROOT)}: the page these clues were OCR'd from"
        import scan_crop
        if scan_crop.from_pdf(puzzle["id"]):  # a best-effort window of a page PDF, not the filer's clue box
            more = scan_crop.more_tiles(puzzle["id"])
            view["scan"] += ("; the Gale page cut in tiles for reading" + (
                f", this is the first, Read the others too: {', '.join(map(str, more))}" if more else "")
                + f"; `python3 tools/scan_crop.py {puzzle['id']} x0 y0 x1 y1` (fractions of the page) prints the path of a zoom"
                + " (several `ID x0 y0 x1 y1` groups go in that one command; a shell function or loop is refused)")
    elif none:  # not a path: the model would Read it, or ask tools/scan_crop.py and spend a turn on "no crop"
        view["scan"] = "none: no page image can be read for this puzzle, and tools/scan_crop.py finds no crop"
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


def clue_as_shown(held, entry, committed):
    """The clue a `printedClue` corrects, as file_rows and drop_noop_printed_clue measure it: the
    filed row's served text when the key is filed, else the puzzle file's clue text. A file whose
    clue already differs from HEAD's with no row filed for it (the row lost, e.g. a tree sync
    over tools/data, while apply had written the corrected text: times-24375, 20993, 22276,
    23246, 12-10) is measured against HEAD's clue, the source's reading, so the same
    `printedClue` files the row the validator wants ("clue changed ... under an annotation")
    instead of being dropped as correcting nothing. `committed` is validate_annotations.
    committed_entries(path)."""
    text = entry["clue"].get("text") or ""
    if held:
        return held[0]
    was = (committed or {}).get(entry_id(entry))
    if was is not None:
        import enumeration
        if (validate_annotations.clue_words(enumeration.printed(was["clue"]))
                != validate_annotations.clue_words(enumeration.printed(entry["clue"]))):
            return was["clue"].get("text") or text
    return text


def cut_printed_counts(path, pending):
    """Cut the light's own count off each `printedClue` that ends in it ("... senseless pun"
    (7)); the ids changed. The file keeps the count apart from the words, so a row with it
    prints a clue the file never holds, and the check refused the correction it had just
    filed (times-4649, 12-08). Another bracketed figure is the clue's own and stays."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except ValueError:
        return []
    if not isinstance(ann, dict) or not any(
            isinstance(a, dict) and "printedClue" in a for a in ann.values()):
        return []
    import enumeration
    by_id = {entry_id(e): e for e in read_puzzle_file(path)["entries"]}
    cut = []
    for eid, a in ann.items():
        v = a.get("printedClue") if isinstance(a, dict) else None
        if not (isinstance(v, list) and v and isinstance(v[0], str) and eid in by_id):
            continue
        text, count = enumeration.split(v[0])
        if text and count and count == by_id[eid]["clue"].get("enumeration"):
            a["printedClue"] = [text, *v[1:]]
            cut.append(eid)
    if cut:
        write_pending(pending, ann)
    return cut


def drop_noop_printed_clue(path, pending, data=DATA):
    """Drop each `printedClue` whose corrected clue is the clue as shown; the
    ids dropped. It corrects nothing, so removing it is unambiguous: the run
    meant the clue is fine (or copied it by mistake), and file_rows' "corrects
    nothing" refusal was the top first-check failure in annotation sessions.
    "Shown" is what file_rows measures against: the filed row's first value
    when the key is filed, else the puzzle file's clue text."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except ValueError:
        return []
    if not isinstance(ann, dict) or not any(
            isinstance(a, dict) and "printedClue" in a for a in ann.values()):
        return []
    puzzle = read_puzzle_file(path)
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    clue_rows = sharded_table.of_puzzle("source_clue_wrong", puzzle.get("id"), data)
    committed = validate_annotations.committed_entries(path)
    dropped = []
    for eid, a in ann.items():
        v = a.get("printedClue") if isinstance(a, dict) else None
        if not (isinstance(v, list) and v and isinstance(v[0], str) and eid in by_id):
            continue
        shown = clue_as_shown(clue_rows.get(f"{puzzle['id']}/{eid}"), by_id[eid], committed)
        if v[0].strip() == shown.strip():
            del a["printedClue"]
            dropped.append(eid)
    if dropped:
        write_pending(pending, ann)
    return dropped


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
    for e in puzzle["entries"]:
        clue = e.get("clue")
        if not isinstance(clue, dict):
            continue
        eid = entry_id(e)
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


def mend_misprinted_clues(path, pending, data=DATA):
    """Give `printedClue` to each model-shaped entry of an OCR'd source whose quotes name a clue
    word the clue prints misspelt (mend_misprinted_clue: the quote a word, the clue's not); the
    entry ids changed. file_rows then files it, so no model turn goes on the refusal."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        puzzle = read_puzzle_file(path)
    except (ValueError, OSError, KeyError):
        return []
    if not isinstance(ann, dict) or (puzzle.get("source") or {}).get("retrievedFrom") not in provenance.OCR_CHANNELS:
        return []
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    clue_rows = sharded_table.of_puzzle("source_clue_wrong", puzzle.get("id"), data)
    changed = []
    for eid, a in ann.items():
        if not (isinstance(a, dict) and annotation.is_model(a) and eid in by_id):
            continue
        shown = clue_to_mend(clue_rows.get(f"{puzzle['id']}/{eid}"), by_id[eid]["clue"].get("text") or "")
        # a no-op printedClue (the clue as shown) is mended too, from its own evidence, so this
        # runs before drop_noop_printed_clue throws that evidence away
        row = mend_misprinted_clue.mend(a, shown, True)
        if row:
            a["printedClue"] = row
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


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


def mend_short_misread_evidence(path, pending, data=DATA):
    """Replace each `printedClue` evidence that is just "OCR misread: <word>" and under the filing
    floor (validate_annotations.clue_row_problems) with the facts code checked: what the feed
    reads and what the corrected clue has there. The word was right; the note was terse, and
    the refusal cost a model turn. Returns the entry ids changed."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        puzzle = read_puzzle_file(path)
    except (ValueError, OSError, KeyError):
        return []
    if not isinstance(ann, dict):
        return []
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    clue_rows = sharded_table.of_puzzle("source_clue_wrong", puzzle.get("id"), data)
    short = lambda s, p, w: any("characters" in x
                                for x in validate_annotations.clue_row_problems(s, p, w))
    changed = []
    for eid, a in ann.items():
        v = a.get("printedClue") if isinstance(a, dict) else None
        if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v)
                and eid in by_id and v[1].startswith("OCR misread: ")):
            continue
        held = clue_rows.get(f"{puzzle['id']}/{eid}")
        shown = held[0] if held else (by_id[eid]["clue"].get("text") or "")
        if validate_annotations.is_blank_clue(shown) or shown.strip() == v[0].strip():
            continue
        if not short(shown, v[0], v[1]):
            continue
        why = _short_misread_evidence(shown, v[0], v[1])
        if why and not short(shown, v[0], why):
            a["printedClue"] = [v[0], why]
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def drop_unread_rewords(path, pending, data=DATA):
    """{entry id: what was done} for each OCR'd clue whose `printedClue` changes more than
    OCR_MISREAD_EDITS letters of the feed's text without evidence opening "Scan reads: ", on a puzzle
    with no scan to read it off (scan_state: certain none). The only outcome of file_rows' refusal
    there is a clue left without a hint, and it stopped the whole check: 10 of 67 burn sessions on
    12-20 lost 2-6 more checks of their bag (ftcryptic-11569 20-down, sundaytimes-2131 6-down,
    independent-5452 11-across ...), none had a crop to look at. The row goes out of `pending` and
    the clue's text is not touched; what is left of the entry depends on the hint:
      "withheld": no committed hint. The entry becomes {"withheld": why} (apply_annotations.
        take_withheld), why built from what the code holds: the clue as held, that no page image
        exists, the run's own reading and evidence quoted as what the wordplay would need. A bare
        null is "not done yet": the burn (prereset_plan) lists a blank clue again and again unless
        withheld_stands, and all_written calls the file unfinished.
      "kept": a committed hint. A bare null keeps it (apply_annotations.keep_on_null: same answer
        and clue text), so the hint is not discarded and the run's reworded one is not written.
      "row": the run already withheld the clue; only its stale printedClue goes (the patch merge
        left it beside `withheld`).
    With a crop the refusal stays: the run may still read it off (tools/scan_crop.py)."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        puzzle = read_puzzle_file(path)
    except (ValueError, OSError, KeyError):
        return {}
    V = validate_annotations
    if (not isinstance(ann, dict) or (puzzle.get("source") or {}).get("retrievedFrom") not in provenance.OCR_CHANNELS
            or not any(isinstance(a, dict) and "printedClue" in a for a in ann.values())):
        return {}
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    clue_rows = sharded_table.of_puzzle("source_clue_wrong", puzzle.get("id"), data)
    committed = V.committed_entries(path) or {}
    out = {}
    for eid, a in ann.items():
        v = a.get("printedClue") if isinstance(a, dict) else None
        if not (isinstance(v, list) and len(v) == 2 and all(isinstance(x, str) for x in v) and eid in by_id):
            continue
        shown = clue_as_shown(clue_rows.get(f"{puzzle['id']}/{eid}"), by_id[eid], committed)
        if (not V.is_blank_clue(shown) and not v[1].startswith((V.SCAN_READ, V.WEB_PAGE))
                and V.ocr_misread_edits(shown, v[0]) > V.OCR_MISREAD_EDITS):
            out[eid] = (shown, v)
    if not out or not scan_state(puzzle)[1]:
        return {}
    done = {}
    for eid, (shown, v) in out.items():
        if "withheld" in ann[eid]:
            del ann[eid]["printedClue"]
            done[eid] = "row"
        elif (committed.get(eid) or {}).get("annotation"):
            ann[eid] = None
            done[eid] = "kept"
        else:
            ann[eid] = {"withheld": (
                f"Clue as held: {shown!r}. The OCR text may be misread or garbled and no page image "
                f"exists to read it off, so it cannot be checked; the run's reading would need "
                f"{v[0]!r} ({v[1]}), which is more than a misread and has no scan behind it.")}
            done[eid] = "withheld"
    write_pending(pending, ann)
    return done


def file_rows(path, pending, data=DATA, page_get=None):
    """Move each entry's `printedClue`, `setterError` and `answerTypo` in `pending` into
    their tables (FILED); returns (["<field> <entry id>" filed], what is wrong
    or None).

    printedClue's row is [clue as shown, clue as printed, evidence], and
    answerTypo's [answer printed, letters corrected, evidence]. What was shown
    or printed is the row's own when the key is already filed, so a re-run does
    not record the mended text as what the source served. An answerTypo's
    letters go into the puzzle file's grid.

    A printedClue whose evidence opens "Web page: <url>" is judged by fetching that page here
    (web_clue_proof: the clue whole in a listing or post for the answer, ours a damaged copy of it)
    and files the proof in the row's evidence; `page_get(url)` stands in for the fetch in tests."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except ValueError:
        return [], None
    if not isinstance(ann, dict):
        return [], None
    wants = [(field, eid, a[field]) for field in FILED for eid, a in ann.items()
             if isinstance(a, dict) and field in a]
    if not wants:
        return [], None
    for field, eid, v in wants:
        width = FILED[field][1].count('"<')
        if not (isinstance(v, list) and len(v) == width
                and all(isinstance(x, str) and x.strip() for x in v)):
            return [], (f"{eid}: {field} must be {FILED[field][1]}, "
                        f"e.g. {FILED[field][2]}; it is {json.dumps(v, ensure_ascii=False)}")
    puzzle = read_puzzle_file(path)
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    unknown = sorted({eid for _, eid, _ in wants} - set(by_id))
    if unknown:
        return [], f"{', '.join(unknown)}: not an entry of {puzzle['id']}, so nothing to file"
    answer_rows = sharded_table.of_puzzle("source_answer_wrong", puzzle.get("id"), data)
    clue_rows = sharded_table.of_puzzle("source_clue_wrong", puzzle.get("id"), data)
    printed = provenance.printed_answers(puzzle)
    committed = validate_annotations.committed_entries(path)
    fixes ={eid: letters(v[0]) for field, eid, v in wants if field == "answerTypo"}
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
                           else letters(printed.get(eid)))
            problems = answer_typo.judge(puzzle, eid, v, served[eid], crossing_fixes)
        elif field == "printedClue":
            key = f"{puzzle['id']}/{eid}"
            shown = clue_as_shown(clue_rows.get(key), by_id[eid], committed)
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
            reworded = ((puzzle.get("source") or {}).get("retrievedFrom") in provenance.OCR_CHANNELS
                        and V.ocr_misread_edits(shown, v[0]) > V.OCR_MISREAD_EDITS)
            # The validator must open the scan to accept such a row, and ends the whole run without a
            # verdict while the media disk is away (times-20658, 12-05: 29 checked clues put back).
            if reworded and why.startswith(V.WEB_PAGE):
                pass            # proved above, from the page itself
            elif reworded and v[1].startswith(V.SCAN_READ) and downloads.disk_missing():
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
        return [], "\n  also ".join(wrong)
    tables = {}
    for field, eid, v in wants:
        rows = tables.setdefault(FILED[field][0], {})   # this run's own, never a sibling's
        key = f"{puzzle['id']}/{eid}"
        row = [x.strip() for x in v]
        if field == "printedClue":
            row[1] = proved.get(eid, row[1])
            shown = clue_as_shown(clue_rows.get(key), by_id[eid], committed)
            row = ["" if validate_annotations.is_blank_clue(shown) else shown] + row
            fetch_puzzle.SOURCE_CLUE_WRONG[(puzzle["id"], eid)] = tuple(row)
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
            return [], ("an `answer` beside an answerTypo fails the grid: " + "; ".join(problems))
        if beside:
            puzzle = apply_annotations.with_corrections(puzzle, beside)
    for name, rows in tables.items():
        sharded_table.update(name, rows, data)
    if fixes:
        fetch_puzzle.write_puzzle_file(path, puzzle)
    take_into_scope(path, puzzle, ann, [eid for field, eid, _ in wants if field == "printedClue"])
    write_pending(pending, ann)
    return [f"{field} {eid}" for field, eid, _ in wants], None


def take_into_scope(path, puzzle, ann, corrected):
    """A clue the run corrects outside its annotateOnly (stray words another clue's correction
    needs out of it: times-1264 19-across) is no rewrite of a hint. Its entry, emptied by the
    filing, leaves `ann`; with no hint on file it is due for one under its new words, so it
    joins annotateOnly."""
    view = apply_annotations.current_view(path)
    only = apply_annotations.annotate_only(path)
    if only is None:
        return
    hinted = {entry_id(e) for e in puzzle["entries"] if e.get("annotation")}
    outside = [eid for eid in corrected if eid not in only]
    for eid in outside:
        if ann.get(eid) == {}:
            del ann[eid]
    if due := [eid for eid in outside if eid not in hinted]:
        view["annotateOnly"] = only + due
        apply_annotations.view_path(path).write_text(json.dumps(view, ensure_ascii=False, indent=1), encoding="utf-8")


def mend_stale_definition_offsets(path):
    """([mended], [refused]) stale definition offsets in the puzzle file at `path`:
    definitions.mend_stale_offsets, with the file rewritten when any was mended.
    The nightly smoke test fails a clue whose `at` points elsewhere; this fails it
    at the check."""
    puzzle = read_puzzle_file(path)
    mended, refused = definitions.mend_stale_offsets(puzzle)
    if mended:
        fetch_puzzle.write_puzzle_file(path, puzzle)
    return mended, refused


def quote_crossref_words(path):
    """([mended], [ambiguous]) words-less `gives` blocks of the puzzle file at `path` that stand for a
    cross-reference number of the clue ("about 6": the OO of 6 down): `words` and `at` set to the number
    (mend_crossref_words), with the file rewritten when any was mended. Several candidates are listed, not chosen."""
    puzzle = read_puzzle_file(path)
    done, left = mend_crossref_words.mend_puzzle(puzzle)
    if done:
        fetch_puzzle.write_puzzle_file(path, puzzle)
    return done, left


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


def fix_directions(path, pending):
    """Rename each key naming a clue in the wrong direction (`21-down` in a puzzle
    whose only 21 is across), and drop each null keyed by no clue of the puzzle;
    returns ["21-down -> 21-across", "5-down (null, dropped)"].

    Done only when the key is no clue of the puzzle, its other direction is one
    that has no annotation yet, and the two are the only possible reading: the
    run's typo cost a whole STOPPED turn (2 of 59, 11-04)."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except ValueError:
        return []
    if not isinstance(ann, dict):
        return []
    entries = read_puzzle_file(path)["entries"]
    ids = {entry_id(e) for e in entries}
    ids |= set(groups.leader_of(entries))
    ids |= {cid for cid, _, _, _ in groups.also_clues(entries)}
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
    if renamed or stray:
        mended = {}
        for k, v in ann.items():
            if k in renamed:
                mended[renamed[k]] = v
            elif not (v is None and k in renamed.values()):    # its null placeholder
                mended[k] = v
        write_pending(pending, mended)
    return [f"{k} -> {v}" for k, v in renamed.items()] + [f"{k} (null, dropped)" for k in stray]


def fill_missing(path, pending):
    """Write null into `pending` for every entry it has no key for; the ids filled.

    A missing key and a null mean the same thing to the run (not done yet), and
    refusing the whole file over it costs a turn to type nulls."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except ValueError:
        return []
    if not isinstance(ann, dict):
        return []
    puzzle = read_puzzle_file(path)
    entries = puzzle["entries"]
    continuations = groups.leader_of(entries)
    only = annotate_only(path)
    missing = [entry_id(e) for e in entries
               if entry_id(e) not in continuations and entry_id(e) not in ann
               and (only is None or entry_id(e) in only)]
    missing += [cid for cid, _, _, _ in groups.also_clues(entries)
                if cid not in ann and (only is None or cid in only)]
    missing += [cid for cid, _ in groups.off_grid(puzzle)
                if cid not in ann and (only is None or cid in only)]
    if missing:
        ann.update(dict.fromkeys(missing))
        write_pending(pending, ann)
    return missing


def respell_answers(pending):
    """Rewrite each `answer` typed with the enumeration's commas ("TITUS,
    ANDRONICUS") in display form, spaced; the entry ids changed.

    The comma is the enumeration's word break, and the letter strip counts it
    as a square; the separator check then fails on a fix no judgement goes into."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except ValueError:
        return []
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if isinstance(a, dict) and isinstance(a.get("answer"), str) and "," in a["answer"]:
            a["answer"] = re.sub(r"\s*,\s*", " ", a["answer"]).strip()
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def seen_as(a, entry, entries):
    """The model-shape clue `a` as the checks read it: translated
    (apply_annotations.normalize) and viewed (annotation.view)."""
    stored = normalize(a, entry, entries)
    entry = annotation.as_read(entry, {"entries": entries}, stored)
    here = {**entry, **{k: stored[k] for k in ("alteration", "wordplaySource", "definitionSource") if k in stored
                          and not (k != "alteration" and annotation.whole_source(stored))}}
    return annotation.view(stored, here, {"entries": entries})


def drop_derived_keys(pending):
    """Remove the keys view() derives (`assembly`, `type`, `blocks`, `indicators`,
    `linkWords`, and `definitions` beside a `def`) from each clue written in the
    model's shape; the entry ids changed.
    The validator's "Give `assembly.pieces`" warning invites a run to write them,
    and from_model refuses the whole file over "unknown key assembly" (658
    mentions in 48h): the key is derived from `wp`, so dropping it loses nothing
    and saves the turn."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except ValueError:
        return []
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if not (isinstance(a, dict) and "wp" in a and annotation.is_model(a)):
            continue
        # Stored-shape keys a run copies from the validator's own wording
        # ("or the op is not in the clue" -> noIndicator; "spelling" is `answer`
        # here; `andLit: false` is the key left out): "unknown key noIndicator"
        # was 27 refusals, "spelling" 4, "andLit: false" 5, "wordplay" 3 in the
        # 10-15..17 window. The model shape cannot say the first and last
        # two, so dropping them loses nothing; `spelling` is renamed.
        if "spelling" in a and "answer" not in a and isinstance(a["spelling"], str):
            a["answer"] = a.pop("spelling")
            changed.append(eid)
        for k in annotation.DERIVED_KEYS + ("noIndicator", "spelling", "wordplay"):
            if k in a and (k != "definitions" or "def" in a):
                del a[k]
                if eid not in changed:
                    changed.append(eid)
        if a.get("andLit") is False:
            del a["andLit"]
            if eid not in changed:
                changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_charade_indicators(pending):
    """Rewrite, in each clue written in the model's shape, a charade order word the parser
    refuses (`A + B +<after>` with no piece after it, `A + B + +<after>` C, a prefix
    `+<after>(A, B)`) in the shape it takes (wordplay.mend_charade_indicator); the entry
    ids changed. Only a `wp` that fails to parse and parses once mended is touched."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        wp = a.get("wp") if isinstance(a, dict) else None
        if not (isinstance(wp, str) and "+" in wp and annotation.is_model(a)):
            continue
        try:
            wordplay.parse(wp)
            continue
        except wordplay.WordplayError:
            pass
        mended = wordplay.mend_charade_indicator(wp)
        if not mended:
            continue
        try:
            wordplay.parse(mended)
        except wordplay.WordplayError:
            continue
        a["wp"] = mended
        changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_wp_syntax(path, pending):
    """Rewrite, in each clue written in the model's shape, a `wp` the grammar refuses in a way
    wordplay.mend_syntax reads one way (a link word on the join inside an anagram, a comma list
    where ana/hid take one piece, letters set off by a space, a join with nothing after it); the
    entry ids changed. Only a `wp` that fails to parse and parses once mended is touched."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError):
        return []
    clues = {i: (e.get("clue") or {}).get("text") for i, e in read_by_id(entries, ann).items()}
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        wp = a.get("wp") if isinstance(a, dict) else None
        if not (isinstance(wp, str) and annotation.is_model(a)):
            continue
        try:
            wordplay.parse(wp)
            continue
        except wordplay.WordplayError:
            pass
        mended = wordplay.mend_syntax(wp, clues.get(eid))
        if not mended:
            continue
        try:
            wordplay.parse(mended)
        except wordplay.WordplayError:
            continue
        a["wp"] = mended
        repairs.drop_join_notes(a, wp)
        changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_model_shapes(path, pending):
    """Run every repairs.MODEL_MENDS rewrite on each clue written in the model's shape;
    {mend name: [entry ids it changed]}. Each mend keeps only a rewrite that still gives the answer."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError):
        return {}
    by_id = read_by_id(entries, ann)
    changed = {}
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        e = by_id.get(eid) or {}
        if isinstance(a, dict) and annotation.is_model(a):
            for name in repairs.mend_wp(a, (e.get("clue") or {}).get("text"), e.get("solution")):
                changed.setdefault(name, []).append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_cryptic_definitions(path, pending):
    """Drop `gives` from, and strip bare "= ANSWER" notes out of, the blocks of each
    pure cryptic definition written in the stored shape (mend_cryptic_definition);
    the entry ids changed. check_cryptic_definition_blocks sends these back at a turn each."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError):
        return []
    solutions = {entry_id(e): e.get("solution") for e in entries}
    changed = [eid for eid, a in (ann.items() if isinstance(ann, dict) else ())
               if mend_cryptic_definition.mend(a, solutions.get(eid))]
    if changed:
        write_pending(pending, ann)
    return changed


def mend_cryptic_definition_notes(path, pending):
    """Blank, in each pure cryptic definition written in the model's shape (`wp` is `cd(...)`),
    the note words that hold the answer's letters (mend_cryptic_definition.blank_note_words);
    the entry ids changed. check_cryptic_definition_blocks reads letters, so "Lancelot" in a
    note for LANCE sends the run back at a turn each (28 of 51 sessions it failed, 11-12/13).
    A clue that hides its own answer is left: that one is retyped as a hidden word."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError):
        return []
    by_id = read_by_id(entries, ann)
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if not (annotation.is_model(a) and isinstance(a.get("notes"), dict) and eid in by_id
                and str(a.get("wp") or "").lstrip().startswith("cd(")):
            continue
        try:
            seen = seen_as(a, by_id[eid], entries)
        except (ValueError, KeyError, TypeError):
            continue
        if seen.get("type") != ["cryptic_definition"]:
            continue
        ans = seen.get("answer")
        if mend_cryptic_definition._bare(ans) in mend_cryptic_definition._bare(
                " / ".join(definitions.texts(seen))):
            continue
        for key, note in list(a["notes"].items()):
            new = mend_cryptic_definition.blank_note_words(note, ans, before=key)
            if new:
                a["notes"][key] = new
                changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return sorted(set(changed), key=changed.index)


def mend_jokingly(path, pending):
    """Drop the word "jokingly" from each walkthrough written in the model's shape that uses it in
    its own voice; the entry ids changed. It is pure filler ("the pawnbroker is jokingly called
    'uncle'" says the same without it) and the one hedge validate_walkthrough.HEDGES refuses the
    model for over and over: 23 of the 23 hedge refusals in the 11-23 burn were this word. A
    walkthrough whose clue prints the word, or that quotes it, is left to the detector."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError, TypeError):
        return []
    clues = {i: str((e.get("clue") or {}).get("text") or "").lower() for i, e in read_by_id(entries, ann).items()}
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        walk = a.get("walkthrough") if isinstance(a, dict) and annotation.is_model(a) else None
        if not (isinstance(walk, str) and eid in clues and "jokingly" not in clues[eid]):
            continue
        new = re.sub(r"(^|(?<=[.!?]) )jokingly,? (\w)", lambda m: m[1] + m[2].upper(),
                     re.sub(r"\s+jokingly\b(?![\w'\"’”])", "", walk, flags=re.I),
                     flags=re.I)
        if new != walk and not walkthrough_hedges(new, clues[eid]):
            a["walkthrough"] = new
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_misdirected_word(path, pending):
    """Make features.misdirectedWord (nested, or flat on the clue as the model writes it) a word of
    the clue, on each clue in the model's shape; (the entry ids widened, those set to "none").
    A word that is no clue word but sits inside exactly one is widened to it ("wreck" for
    "shipwreck": validate_features.containing_clue_word). Any other word the clue does not hold is
    "none", the flag's own no: it was a misread the run read past ("layers" for "lavers",
    "hatch" for "haten"), and refused, 4 runs of 5 bought a turn to name an arbitrary other word
    (12-20 audit). The clue is the one its `printedClue` gives, when it has one."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError, TypeError):
        return [], []
    clues = {i: str((e.get("clue") or {}).get("text") or "") for i, e in read_by_id(entries, ann).items()}
    widened, dropped = [], []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if eid not in clues or not (isinstance(a, dict) and annotation.is_model(a)):
            continue
        # A flat key wins over the nested one (annotation.nest).
        holder = a if "misdirectedWord" in a else a.get("features")
        word = holder.get("misdirectedWord") if isinstance(holder, dict) else None
        if not isinstance(word, str):
            continue
        word = re.sub(r"#\d+$", "", word.strip())
        if len(word.split()) != 1 or word.rstrip(".").lower() == "none":
            continue
        clue = clues[eid]
        if not clue.strip() or validate_features.word_in_clue(word, clue):
            continue
        whole = validate_features.containing_clue_word(word, clue)
        holder["misdirectedWord"] = whole or "none"
        (widened if whole else dropped).append(eid)
    if widened or dropped:
        write_pending(pending, ann)
    return widened, dropped


def mend_assembly_walkthroughs(path, pending):
    """Drop, from each walkthrough written in the model's shape, the clauses that are nothing
    but assembly ("'about' puts AN round GNOME": find_renarration.without_assembly), the entry
    ids changed; a walkthrough left empty becomes "none", the word for a hint that shows
    everything. The app draws every block and indicator step directly above the walkthrough, so
    such a clause adds nothing, and it was the largest single cause of a failed first check (301
    of 600 sampled burn runs, 12-10): the prompt's own rule asked for it. A clause with any
    other content (a convention, a false path, a gloss) stays, and the check still flags the
    clue if what is left names its pieces."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        walk = a.get("walkthrough") if isinstance(a, dict) and annotation.is_model(a) else None
        new = without_assembly(walk) if isinstance(walk, str) else None
        if new:
            a["walkthrough"] = new
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_bare_signals(path, pending):
    """Free, in each clue written in the model's shape, a link word filed as the anagram indicator where the
    anagram may go unsignalled and the clue reads one way (mend_bare_signal.mend_model): the bare anagram
    with the standard note; the entry ids changed. Any other is left to the check's refusal."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        puzzle = corrected_puzzle(path, ann)
        entries = puzzle["entries"]
    except (ValueError, OSError, KeyError):
        return []
    by_id = read_by_id(entries, ann)
    changed = [eid for eid, a in (ann.items() if isinstance(ann, dict) else ())
               if eid in by_id and mend_bare_signal.mend_model(a, by_id[eid], entries, puzzle)]
    if changed:
        write_pending(pending, ann)
    return changed


def mend_thin_definition_notes(path, pending):
    """Drop, in each clue written in the model's shape with one `def`, the `notes` entry for the
    definition's words when it is under 25 characters (validate_annotations: "definition note ... is
    too thin"); the entry ids changed. Such a note ("noun", "plural ok") says nothing the
    part-of-speech check can use, and the message itself says "explain it or drop it": dropping adds
    no content, and if the definition did disagree with the answer that check now says so."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if not (isinstance(a, dict) and annotation.is_model(a) and isinstance(a.get("notes"), dict)
                and isinstance(a.get("def"), str)):
            continue
        note = a["notes"].get(a["def"])
        wp = a.get("wp")
        if (isinstance(note, str) and len(note.strip()) < 25
                and not (isinstance(wp, str) and a["def"] in wp)):
            del a["notes"][a["def"]]
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_wordplay_only(path, pending):
    """Set `"wordplayOnly": true` on each clue written in the model's shape that has a `wp` and
    no `def`, no `definedByPreamble` and no flag, when the flag would pass its own check
    (validate_annotations.wordplay_only_errors: every clue word a leaf or indicator of the
    wordplay); the entry ids changed. A clue whose wordplay covers every word has no word left
    to define the answer, so the missing `def` can only mean "no definition" (old Times
    "Toad in tripe (anag.)"): 145 + 124 first checks failed on "missing annotation field
    'definitions'" / the schema's `definitions` key over exactly these (12-02). A clue with a word
    left over is a `def` the run forgot, which only the run can name, so it is left. Only a puzzle
    whose style profile allows the flag (Times 1930-1948) is mended: elsewhere the check refuses it."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        puzzle = corrected_puzzle(path, ann)
        entries = puzzle["entries"]
    except (ValueError, OSError, KeyError):
        return []
    if not style_profile.of(puzzle).allows_flag("wordplayOnly"):
        return []       # this source/era's profile refuses the flag (docs/STYLE_PROFILES.md 4.3): the run must find the def
    by_id = read_by_id(entries, ann)
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if not (annotation.is_model(a) and a.get("wp") and not a.get("def") and eid in by_id
                and not any(k in a for k in ("wordplayOnly", "definedByPreamble", "andLit"))
                and isinstance(a.get("wp"), str) and not a["wp"].lstrip().startswith("cd(")):
            continue
        try:
            seen = seen_as(a, by_id[eid], entries)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if seen.get("definitions") or seen.get("definedByPreamble") or not seen.get("blocks"):
            continue
        flagged = {**seen, "wordplayOnly": True}
        clue = (by_id[eid].get("clue") or {}).get("text") or ""
        if not validate_annotations.wordplay_only_errors(eid, flagged, clue):
            a["wordplayOnly"] = True
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_and_lit(path, pending):
    """Set `"andLit": true` on each clue written in the model's shape whose one `def` is the whole clue
    and whose wordplay uses some of those words, which the check refuses (inDefinition) unless the
    clue is &lit; the entry ids changed. A definition of every word beside a parse of the same words
    is what &lit means, and the flag's place in a clue's array is the optional object after it: 0 of
    1,792 first checks failed so before the arrays, 9 of 454 after (12-10), each mended with this flag.
    A leaf that is itself the whole clue (a rebus, "HIJKLMNO") is no &lit and is left."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError):
        return []
    by_id = read_by_id(entries, ann)
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if not (annotation.is_model(a) and eid in by_id and isinstance(a.get("wp"), str) and isinstance(a.get("def"), str)
                and not any(k in a for k in ("wordplayOnly", "definedByPreamble", "andLit", "wordplaySource", "definitionSource"))):
            continue
        whole = letters((by_id[eid].get("clue") or {}).get("text") or "")
        if not whole or letters(a["def"]) != whole:
            continue
        try:
            seen = normalize(a, by_id[eid], entries)
            spans = [letters(str(s[k])) for s, k in wordplay._spans(wordplay.parse(a["wp"]))]
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if whole not in spans and validate_annotations.in_definition(seen):
            a["andLit"] = True
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_phrase_recut(path, pending):
    """Write, into each clue written in the model's shape whose `wp` is a `phrase` cut where the
    enumeration cuts (the refusal of validate_shape_ops.phrase_recut), the double definition that
    refusal asks for (annotation.double_def_for_phrase_recut); the entry ids changed. Only the
    unambiguous shape, with the notes the clue already gives."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError):
        return []
    by_id = read_by_id(entries, ann)
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if not (annotation.is_model(a) and eid in by_id):
            continue
        clue = by_id[eid].get("clue") or {}
        mended = annotation.double_def_for_phrase_recut(a, clue.get("text"), clue.get("enumeration"),
                                                           by_id[eid].get("solution"))
        if mended:
            a.clear()
            a.update(mended)
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_bare_cryptic_definition(path, pending):
    """Write `wp` `cd([the clue])` into each clue written in the model's shape with one `def` that is
    the whole clue and no `wp` (annotation.cryptic_wp_for_bare_def), dropping an `andLit` it carried;
    the entry ids changed. The apply refused every one as "no `wp`: only a double definition has no
    wordplay": 48 clues in 17 sessions of 12-12, each a cryptic definition whose run forgot the leaf."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError):
        return []
    by_id = read_by_id(entries, ann)
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if not (annotation.is_model(a) and eid in by_id):
            continue
        mended = annotation.cryptic_wp_for_bare_def(a, (by_id[eid].get("clue") or {}).get("text") or "")
        if mended:
            a.clear()
            a.update(mended)
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


FEATURE_KEYS = ("features", "explanation", "misdirectedWord", "joke", "aptDefinition",
                "surface", "walkthrough", "definitionFit")


def mend_flag_features(pending):
    """Give `"features": {}` to a clue written in the model's shape that carries `wordplayOnly` or
    `definedByPreamble` and none of the explanation or feature keys; the entry ids changed. The
    prompt says such a clue has no `definitionFit` to write, so the run writes only the flag, `wp`
    and `notes`, and no `explanation` means no `features` block: "N clue(s) missing features" was
    576 of 580 clues in 424 first checks (12-07 window). `{}` is "no flag set", which
    annotation.from_model completes with aptDefinition false, as it does for any
    written clue."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        return []
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if (isinstance(a, dict) and annotation.is_model(a) and a.get("wp")
                and (a.get("wordplayOnly") is True or a.get("definedByPreamble") is True)
                and not any(k in a for k in FEATURE_KEYS)):
            a["features"] = {}
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def mend_refused_flag(path, pending):
    """Drop a per-clue flag (style_profile.CLUE_FLAGS) the puzzle's style profile refuses ("wordplayOnly
    is not allowed for <source>") from each clue written in the model's shape that also has a `def`;
    the entry ids changed. The flag says the clue has no defining word and the `def` says it has,
    so the flag is the redundant half. The edit is kept only when the file, previewed with the flag
    gone, has no finding left for that clue; otherwise it is put back and the refusal still reaches
    the run. A clue with no `def` (the run must find it) or a `definedByPreamble` is left alone."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        puzzle = corrected_puzzle(path, ann)
    except (ValueError, OSError, KeyError):
        return []
    style = style_profile.of(puzzle)
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        flags = [f for f in style_profile.CLUE_FLAGS if isinstance(a, dict) and f in a and not style.allows_flag(f)]
        if not (flags and eid in by_id and annotation.is_model(a) and a.get("def")
                and not a.get("definedByPreamble")):
            continue
        entry = by_id[eid]
        tag = f"{entry['number']}{'A' if entry['direction'] == 'across' else 'D'}:"
        saved = {f: a.pop(f) for f in flags}
        write_pending(pending, ann)
        errors, _ = preview(path, pending)
        # preview skips a clue whose wordplay is refused, so ask for that too
        if any(m.startswith(tag) for m in errors) or apply_annotations.landed(
                json.loads(json.dumps(a)), json.loads(json.dumps(entry)), puzzle["entries"], "", [], puzzle) is None:
            a.update(saved)
            write_pending(pending, ann)
        else:
            changed.append(eid)
    return changed


def mend_fit_labels(path, pending):
    """Drop the relation label ("A plain synonym:", "Example:") a clue's definitionFit opens with,
    where what is left still passes check_definition_fit; the entry ids changed. Noise for the
    solver, and the prompt no longer asks for it (validate_definition.DEFINITION_FIT_HOW)."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError):
        return []
    by_id = read_by_id(entries, ann)
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if not (isinstance(a, dict) and eid in by_id):
            continue
        holder = a if isinstance(a.get("definitionFit"), str) else (a.get("explanation") or {})
        if not (isinstance(holder, dict) and validate_definition.fit_label_dropped(holder.get("definitionFit"))):
            continue
        try:
            seen = seen_as(a, by_id[eid], entries)
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if validate_definition.drop_fit_label(eid, seen):
            holder["definitionFit"] = seen["explanation"]["definitionFit"]
            changed.append(eid)
    if changed:
        write_pending(pending, ann)
    return changed


def unname_block_notes(path, pending):
    """Rewrite each block note that names its answer, where find_answer_leaks.unname
    can do it without judgement, or else blank the answer's words in the note
    ("..."); the entry ids changed.
    check_block_notes_dont_name_the_answer is the commonest rejection, and each
    one it sends back costs a turn."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        entries = corrected_puzzle(path, ann)["entries"]
    except (ValueError, OSError, KeyError):
        return []
    clues = {i: (e.get("clue") or {}).get("text") or "" for i, e in read_by_id(entries, ann).items()
             if isinstance(e.get("clue"), dict)}
    by_id = read_by_id(entries, ann)
    changed = []
    for eid, a in (ann.items() if isinstance(ann, dict) else ()):
        if annotation.is_model(a) and isinstance(a.get("notes"), dict) and eid in by_id:
            # The model's notes are its blocks' notes: read each against the
            # block it becomes (the view), rewrite it in `notes`.
            try:
                seen = seen_as(a, by_id[eid], entries)
            except (ValueError, KeyError, TypeError):
                continue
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
                        new = unname(note, name, gives, clues.get(eid, ""), pieces,
                                     blank=True)
                        if new:
                            a["notes"][key] = note = new
                            changed.append(eid)
                            again = True
                    if not again:
                        break
    if changed:
        write_pending(pending, ann)
    return sorted(set(changed), key=changed.index)


def wrote(pending):
    """The entry ids the run's annotations file holds an annotation for."""
    try:
        return {k for k, v in json.loads(pending.read_text(encoding="utf-8")).items() if v}
    except (ValueError, OSError, AttributeError):
        return set()


def all_written(path, pending):
    """Whether the run's annotations file holds every clue it was asked for: there is one, and no
    entry in it is null (not done yet) but a linked answer's other lights, which always are. A clean
    check of a half-written file (a redo, whose other clues keep their old hints) is not the end."""
    try:
        ann = json.loads(pending.read_text(encoding="utf-8"))
        return bool(ann) and set(ann) - wrote(pending) <= set(groups.leader_of(read_puzzle_file(path)["entries"]))
    except (ValueError, OSError, TypeError):
        return False


#: Claude Code keeps 10,000 characters of a hook's context and files the rest away unread.
HOOK_LIMIT = 9500


def hook(raw, env=None):
    """The PostToolUse hook of a fresh run of one keyed puzzle (tools/annotate_run_settings.json):
    the JSON to print when the run has just Written its `tools/_ann_<ID>.json` whole, else "".

    The run used to Write the file, end its turn, and run this check in the next one: a turn
    (and its whole transcript sent again) for a command with nothing to decide. Here the check
    runs on the Write and its report comes back with the Write's result, in the same turn the
    run would have spent on it. Nothing is loosened: it is `main([ID])` itself, and a run that
    ends without a clean report is judged by the harness as before. A file with a clue still
    null is the run in progress and is not checked; one that does not parse is (the check
    mends what it can). The launcher names the puzzle in CT_AUTO_CHECK, so a bag, a cold solve
    (its puzzle has no answers yet) and a resumed run are never checked behind their back. A clean
    report ends the run, as the Bash hook does for a check the run typed itself."""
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
        view = fetch_puzzle.read_puzzle_view(path)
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
        withheld = {k: " ".join(str(v[apply_annotations.WITHHELD_KEY]).split()) for k, v in ann.items()
                    if isinstance(v, dict) and apply_annotations.WITHHELD_KEY in v}
        for e in puzzle["entries"]:
            if entry_id(e) in continuations or (only is not None and entry_id(e) not in ann):
                continue
            if ann.get(entry_id(e)) is None or entry_id(e) in withheld:
                if apply_annotations.keep_on_null(e, committed.get(entry_id(e)) or {}, relisted, withheld):
                    continue
                e.pop("annotation", None)
                if entry_id(e) in withheld:
                    e[apply_annotations.WITHHELD] = fetch_puzzle.withheld_note(withheld[entry_id(e)], e)
            else:
                # A clue whose wordplay does not check is named by the refusal;
                # the rest are still worth validating.
                new = apply_annotations.landed(ann[entry_id(e)], e, puzzle["entries"], "", [], puzzle)
                if new is None:
                    refused.add(f"{e['number']}{'A' if e['direction'] == 'across' else 'D'}")
                    continue
                e["annotation"] = new
                move_alteration(e)
        apply_also(puzzle, {k: None if k in withheld else v for k, v in ann.items()}, [], withheld)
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
    if argv[0] == "--nothing-due-many":  # ids as args, or one per line on stdin if none
        for pid in (argv[1:] or sys.stdin.read().split()):
            print(pid, nothing_due_id(pid))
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
    # 14 minutes and the puzzles were parked as failed).
    import corroborate
    if corroborate.needs_posts(stem) and downloads.away():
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

    run_on = cut_run_on_clues(path)
    if run_on:
        print(f"clues that held another light's whole clue (an OCR run-on), cut to their own words in "
              f"{shown}: {', '.join(run_on)}\n")

    if pending.exists():
        mended = mend_json(pending)
        if mended:
            print(f"{pending.name} did not parse; {mended}\n")
        refusal = two_values_refusal(pending) or open_rows(pending)
        if refusal:
            print(f"annotate_check {stem}: STOPPED — {refusal}")
            return 2
        counted = cut_printed_counts(path, pending)
        if counted:
            print(f"printedClue that ended in its light's count, cut to the clue's words in "
                  f"{pending.name}: {', '.join(counted)}\n")
        misprint = mend_misprinted_clues(path, pending)
        if misprint:
            print(f"quotes of a clue word the OCR misspelt (the quote a word, the clue's not), "
                  f"given a printedClue in {pending.name}: {', '.join(misprint)}\n")
        short = mend_short_misread_evidence(path, pending)
        if short:
            print(f"printedClue evidence that was only the corrected word, rewritten in "
                  f"{pending.name} from the words that differ: {', '.join(short)}\n")
        noop = drop_noop_printed_clue(path, pending)
        if noop:
            print(f"printedClue that corrects nothing (it is the clue as shown), dropped "
                  f"from {pending.name}: {', '.join(noop)}\n")
        unread = drop_unread_rewords(path, pending)
        if unread:
            how = {"withheld": "withheld in", "kept": "left null (the committed hint stays) in",
                   "row": "taken out of the withheld clue in"}
            print(f"printedClue that rewords the OCR's clue by more than {validate_annotations.OCR_MISREAD_EDITS} "
                  f"letters with no \"{validate_annotations.SCAN_READ}\" or \"{validate_annotations.WEB_PAGE}\" evidence, and this puzzle has no scan to read "
                  f"it off, so the row is not filed (the clue's text is unchanged, the rest of the puzzle is checked): "
                  + "; ".join(f"{eid} {how[w]} {pending.name}" for eid, w in unread.items())
                  + ". Do not file them again.\n")
        filed, err = file_rows(path, pending)
        if err:
            print(f"annotate_check {stem}: STOPPED — {err}")
            return 2
        if filed:
            print(f"filed in tools/data/ and taken off {pending.name}: "
                  f"{', '.join(filed)}\n")
        spaced = respell_answers(pending)
        if spaced:
            print(f"answers written with commas, now spaced in {pending.name}: "
                  f"{', '.join(spaced)}\n")
        derived = drop_derived_keys(pending)
        if derived:
            print(f"keys worked out from `wp` (assembly, type, blocks, ...), dropped "
                  f"from {pending.name}: {', '.join(derived)}\n")
        unnamed = unname_block_notes(path, pending)
        if unnamed:
            print(f"block notes that named the answer, rewritten without it in "
                  f"{pending.name}: {', '.join(unnamed)}\n")
        cim = mend_charade_indicators(pending)
        if cim:
            print(f"charade order words the parser refuses, moved to the join they name in "
                  f"{pending.name}: {', '.join(cim)}\n")
        wsm = mend_wp_syntax(path, pending)
        if wsm:
            print(f"wordplay written in a form the grammar refuses, rewritten in the one form it "
                  f"takes (no clue word changed) in {pending.name}: {', '.join(wsm)}\n")
        mended_shapes = mend_model_shapes(path, pending)
        for m in repairs.MODEL_MENDS:
            if mended_shapes.get(m.name):
                print(f"{m.said} in {pending.name}: {', '.join(mended_shapes[m.name])}\n")
        if mended_shapes.get(repairs.IN_NOTE):
            print(f"notes saying a leaf's words mean being in its letters, given the words \"so it means in "
                  f"...\" that a bare `ins()` needs, in {pending.name}: {', '.join(mended_shapes[repairs.IN_NOTE])}\n")
        bcd = mend_bare_cryptic_definition(path, pending)
        if bcd:
            print(f"clues whose one `def` is the whole clue and that had no `wp`, given the "
                  f"cryptic definition `cd([the clue])` in {pending.name}: {', '.join(bcd)}\n")
        prc = mend_phrase_recut(path, pending)
        if prc:
            print(f"a `phrase` reading cut where the enumeration cuts, written as the double definition "
                  f"it is (two `def`s with the notes given, no `wp`) in {pending.name}: {', '.join(prc)}\n")
        cdm = mend_cryptic_definitions(path, pending)
        if cdm:
            print(f"cryptic definition blocks that gave letters or named the answer, mended "
                  f"in {pending.name}: {', '.join(cdm)}\n")
        cdn = mend_cryptic_definition_notes(path, pending)
        if cdn:
            print(f"cryptic definition notes holding the answer's letters inside a longer "
                  f"word, blanked to ... in {pending.name}: {', '.join(cdn)}\n")
        jk = mend_jokingly(path, pending)
        if jk:
            print(f"walkthroughs using the hedge 'jokingly', the word dropped in {pending.name}: "
                  f"{', '.join(jk)}\n")
        mdw, no_mdw = mend_misdirected_word(path, pending)
        if no_mdw:
            print(f"misdirectedWord that is no word of the printed clue, set to \"none\" in "
                  f"{pending.name} (nothing to do): {', '.join(no_mdw)}\n")
        if mdw:
            print(f"misdirectedWord that sat inside one clue word, widened to the whole word in "
                  f"{pending.name}: {', '.join(mdw)}\n")
        asm = mend_assembly_walkthroughs(path, pending)
        if asm:
            print(f"walkthrough clauses that only placed the blocks' pieces (the app draws them), "
                  f"dropped in {pending.name}: {', '.join(asm)}\n")
        bare = mend_bare_signals(path, pending)
        if bare:
            print(f"link words filed as anagram indicators, the anagram filed unsignalled with the standard "
                  f"note in {pending.name}: {', '.join(bare)}\n")
        thin = mend_thin_definition_notes(path, pending)
        if thin:
            print(f"definition notes too thin to say anything, dropped in {pending.name}: "
                  f"{', '.join(thin)}\n")
        wpo = mend_wordplay_only(path, pending)
        if wpo:
            print(f"clues with no `def` whose wordplay covers every clue word, flagged "
                  f"wordplayOnly in {pending.name}: {', '.join(wpo)}\n")
        lit = mend_and_lit(path, pending)
        if lit:
            print(f"clues whose `def` is the whole clue the wordplay is built from, flagged "
                  f"andLit in {pending.name}: {', '.join(lit)}\n")
        ff = mend_flag_features(pending)
        if ff:
            print(f"flagged clues with no features block, given an empty one (no flag set) in "
                  f"{pending.name}: {', '.join(ff)}\n")
        rf = mend_refused_flag(path, pending)
        if rf:
            print(f"clues with a `def` and a flag this source's style profile refuses, the flag "
                  f"dropped in {pending.name}: {', '.join(rf)}\n")
        fl = mend_fit_labels(path, pending)
        if fl:
            print(f"definitionFit relation labels dropped in {pending.name}: {', '.join(fl)}\n")
        flipped = fix_directions(path, pending)
        if flipped:
            print(f"keys naming no clue of this puzzle, mended in {pending.name}: "
                  f"{', '.join(flipped)}\n")
        filled = fill_missing(path, pending)
        if filled:
            print(f"{pending.name} had no key for {', '.join(filled)}: filled in as null "
                  f"(not done yet)\n")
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

    quoted, unsure = quote_crossref_words(path)
    if quoted:
        print(f"\nblocks with no clue words that stand for a cross-reference number, given it as their "
              f"`words` in {shown}: {', '.join(quoted)}")
    if unsure:
        print("\nblocks with no clue words, and the clue's bare numbers do not pair with them one to one "
              "(give each such block its number as `words`, with its `at`):")
        for line in unsure:
            print(f"  {line}")

    stale, stuck = mend_stale_definition_offsets(path)
    if stale:
        print(f"\ndefinition `at` offsets that did not point at their text, set to the one "
              f"place it occurs in {shown}: {', '.join(stale)}")
    if stuck:
        print("\ndefinition `at` offsets that do not point at their text, and the text does "
              "not occur exactly once, so none is chosen (set `at` to the right offset):")
        for line in stuck:
            print(f"  {line}")
        issues.append(f"{len(stuck)} definition offset(s) not at their text")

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
