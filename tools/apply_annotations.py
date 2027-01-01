#!/usr/bin/env python3
"""Put a puzzle's annotations into its file.

    python3 tools/apply_annotations.py 30098 tools/_ann_30098.json
    python3 tools/apply_annotations.py cryptic-30098          # the default path
    cat ann.json | python3 tools/apply_annotations.py 30098 -

The input is one JSON object keyed by entry id, each value an annotation in
the model's shape `tools/annotate_prompt.md` describes:

    {"1-across": {"def": "...", "wp": "[can]LOO + del<losing>([accept]BUY, [you]U)",
                  "notes": {...}, "surface": "...", "definitionFit": "...", "joke": "pun"},
     "12-across": null}

Every entry in the puzzle must appear as a key. A key whose value is `null` says
the clue is not done yet, which is very different from forgetting one — so
absence is an error and `null` is not. A clue the run cannot annotate honestly
is `{"withheld": "<why>"}`: null, with its reason kept on the entry
(take_withheld), so the rest of the puzzle ships round it.

Each clue is translated (annotation.from_model: the wordplay evaluated, a
parse that does not give the answer refused, naming the step) into the
stored tree (normalize).

Except when the run's copy of the puzzle (tools/_puzzle_<ID>.json, written by
`annotate_check.py --view`) lists `annotateOnly`: then only those ids need a
key, every other entry keeps its annotation byte for byte, and a key that
would change one is refused.

The annotations themselves are the work, and they are all that goes in the
JSON: the file I/O, markers and provenance are this tool's job, not the run's.

On a grid a model solved (solutions.origin "model"), an annotation whose
`answer` differs from its light's letters corrects them, once the new fill
agrees with every crossing, every answer the paper printed and every blog we
hold (model_corrections); the change is listed in solutions.corrected. Anything
else is refused whole. Elsewhere the grid is the key and the validator refuses
the mismatch.

Validation runs automatically once the write succeeds, because the write is never
the last step — `--no-validate` if you want it separately.

Every write records who wrote the hints, in the top-level `annotatedBy` (see
tools/provenance.py). Inside Claude Code that is the exact model id of the
session running this command, read off the session's own transcript, so it is
the model that actually ran and not the alias a script asked for. Outside a
session there is no model to read, so say who it was:

    python3 tools/apply_annotations.py 30098 ann.json --by human
    python3 tools/apply_annotations.py 30098 ann.json --by claude-opus-5-5
"""
import yield_cpu  # a nice-19 burn's session yields too
import regex_cache  # before the heavy imports: their patterns come compiled
import annotate_rows
import az_letters
import copy
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path
import dashes
import provenance
import puzzle_integrity
import quotes
import see_clue
import shape_queue
import definitions
import groups  # linked answers
from groups import entry_id
import lesson_checks
import preamble_grants
import repairs
import validate_annotations
import validate_annotations as V
from validate_shape_ops import puzzle_solutions, settle_unsignalled, stamp_device_ops
import style_profile
import validate_cut_letters
import wordplay
from validate_annotations import committed_entries
from validate_committed import committed_clue_row
from fetch_puzzle import resolve_puzzle
from puzzle_write import write_puzzle_file
from source_rows import corrected_clue, held_letters, reconstructed_clue, source_clue
from puzzle_io import RECHECK, WITHHELD, withheld_note, read_puzzle_file, withheld_recorded

yield_cpu.yield_autogroup()  # idempotent; the import already did it
TOOLS = Path(__file__).resolve().parent

# The commands whose Bash call is the one running this file right now.
LANDING_COMMANDS = ("apply_annotations", "annotate_check", "annotate_bag")


#: The _ann file's key for the puzzle's `messages` (tools/hidden_messages.py).
MESSAGES_KEY = "messages"
#: The _ann file's key for the puzzle's `wordplaySwap` (a preamble that swaps wordplay between clues).
SWAP_KEY = "wordplaySwap"
#: The _ann file's key for the puzzle's `definitionSwap` (a preamble that puts a definition in another clue).
DEFINITION_SWAP_KEY = "definitionSwap"


def default_input(path):
    """Beside the tools, named for the puzzle, ignored by git (`tools/_*`)."""
    return TOOLS / f"_ann_{path.stem}.json"


def view_path(path):
    """The annotate run's copy of the puzzle, beside the annotations file."""
    return TOOLS / f"_puzzle_{path.stem}.json"


# A run that is cut off resumes within hours; a copy
# older than this is a crashed run's leftover, not the current run's contract.
VIEW_MAX_AGE_S = 12 * 3600


def current_view(path):
    """The current run's copy of the puzzle as a dict, or None."""
    try:
        if time.time() - view_path(path).stat().st_mtime > VIEW_MAX_AGE_S:
            return None
        view = json.loads(view_path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return view if isinstance(view, dict) else None


def annotate_only(path):
    """The ids the run may write, from its copy's `annotateOnly`; None for all.

    A puzzle that already has hints and lacks some, most often because a data
    fix cleared the entries whose clue or answer changed, is annotated only
    where it lacks them: re-solving the rest buys hints it already has and
    risks rewriting good ones."""
    only = (current_view(path) or {}).get("annotateOnly")
    return list(only) if isinstance(only, list) else None


def load_annotations(spec):
    if spec == "-":
        raw, where = sys.stdin.read(), "stdin"
    else:
        where = str(spec)
        if not Path(spec).exists():
            raise SystemExit(f"apply_annotations: no such file {where} — write the "
                             f"annotations there first, as one JSON object keyed by "
                             f"entry id")
        raw = Path(spec).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as e:
        # The whole point is that this file is hand-written, so say where.
        near = raw[max(e.pos - 50, 0):e.pos].replace("\n", " ")
        raise SystemExit(f"apply_annotations: {where} is not valid JSON — "
                         f"{e.msg} at line {e.lineno} column {e.colno}, right after "
                         f"`{near}` and before `{raw[e.pos:e.pos + 30]!r}`: fix that spot "
                         f"in the file (a quote not escaped, a comma or bracket missing "
                         f"or extra) and re-run")
    if not isinstance(data, dict):
        raise SystemExit(f"apply_annotations: {where} must be a JSON object keyed "
                         f"by entry id, got {type(data).__name__}")
    data, bad = annotate_rows.from_rows(data)
    if bad:
        raise SystemExit(f"apply_annotations: {where}: fix these clues:\n" + "\n".join(bad))
    return data


def session_model(session_id, pid):
    """The exact model id of the Claude Code session running this command.

    The CLI writes each assistant turn to its transcript before running the
    tool calls in it, so the Bash call that started this process is already on
    disk, carrying `message.model`. A subagent shares its parent's session id
    and writes its own transcript under <session>/subagents/, so all of them
    are read and the newest call to this tool wins, preferring one that names
    this puzzle. A call naming this puzzle's _ann file (a Write, or a Bash that
    builds it) counts as that call too: tools/puzzle_worker.sh runs
    annotate_check itself after a cold solve, so a model that only wrote the
    file never ran either command. None when no
    transcript holds such a call.
    """
    root = Path(os.environ.get("CLAUDE_CONFIG_DIR")
                or Path.home() / ".claude") / "projects"
    files = (list(root.glob(f"*/{session_id}.jsonl"))
             + list(root.glob(f"*/{session_id}/subagents/*.jsonl")))
    # The call that started this process was written moments ago, so only the
    # transcripts touched in the last few minutes can hold it — a long
    # interactive session has hundreds of finished subagents.
    mtimes = {f: f.stat().st_mtime for f in files}
    newest = max(mtimes.values(), default=0)
    number = pid.rsplit("-", 1)[-1]
    ann_name = default_input(Path(pid)).name
    best = None
    for f in (f for f, t in mtimes.items() if t >= newest - 600):
        try:
            lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in reversed(lines):
            if '"tool_use"' not in line or not (
                    ann_name in line or "_ann_bag_" in line or any(c in line for c in LANDING_COMMANDS)):
                continue
            try:
                rec = json.loads(line)
            except ValueError:
                continue
            msg = rec.get("message") or {}
            for block in msg.get("content") or []:
                if not (isinstance(block, dict) and block.get("type") == "tool_use"):
                    continue
                command = json.dumps(block.get("input"))
                # A bag session (tools/annotate_bag.py) writes one _ann_bag_<first>.json
                # holding every puzzle's part, keyed by id: that Write is the
                # evidence for each id it names.
                wrote = ann_name in command or ("_ann_bag_" in command and pid in command)
                if not (wrote or any(c in command for c in LANDING_COMMANDS)):
                    continue
                if not provenance.MODEL_ID.fullmatch(msg.get("model") or ""):
                    continue
                rank = (wrote or number in command, rec.get("timestamp") or "")
                if best is None or rank > best[0]:
                    best = (rank, msg.get("model"))
            if best and best[0][0]:
                break
    return best[1] if best else None


def annotator(by, pid):
    """Who is writing these hints: --by, else the running session's model."""
    if by:
        return by
    session = os.environ.get("CLAUDE_CODE_SESSION_ID")
    if not session:
        raise SystemExit(
            "apply_annotations: not inside a Claude Code session "
            "(no CLAUDE_CODE_SESSION_ID), so there is no model to record as "
            "the author of these hints. Say who wrote them: --by <exact model "
            "id>, --by human, or --by published.")
    model = session_model(session, pid)
    if not model:
        raise SystemExit(
            f"apply_annotations: session {session} has no transcript under "
            f"{os.environ.get('CLAUDE_CONFIG_DIR') or '~/.claude'}/projects "
            f"showing the call to this tool, so the model that wrote these "
            f"hints cannot be read. Pass --by <exact model id>.")
    return model


#: Derived keys a run may not write: a clue carrying one goes to from_model,
#: which names them and says to write `def`, `wp` and `notes`.
VIEW_KEYS = ("type", "answer", "blocks", "indicators", "linkWords", "assembly", "markAt")


def normalize(ann, entry, entries, puzzle=None):
    """`ann` as the file stores it. The model's shape (annotation.is_model:
    `def`, `wp`, `notes`) is translated by annotation.from_model, which
    evaluates the wordplay against the answer and raises
    wordplay.WordplayError when it does not give it, or names a key the
    model may not write. A stored annotation (a tree: a commit's own
    annotation re-applied, a human edit) is taken as it is."""
    import annotation
    if not isinstance(ann, dict):
        return ann
    held = puzzle if puzzle is not None else {"entries": entries}
    if annotation.is_model(ann) or any(k in ann for k in VIEW_KEYS):
        fresh = annotation.from_model(ann, entry, held)
        annotation.refuse_bare_repeated_indicator(fresh, entry, held)
        return fresh
    if not any(k in ann for k in ("definitions", "wordplay", "definedByPreamble", "wordplayOnly", "seeClue")):
        # A clue given only its explanation or features (a --patch onto a null entry): the file
        # would hold a stub the first check then calls missing type, definitions and blocks
        # (annotate audit 10-24/25: 82 sessions). Say what the clue is missing, once.
        raise wordplay.WordplayError(
            f"has {sorted(ann) or 'nothing'} but no `def` and no `wp`: write the clue whole, "
            f"{{\"def\": \"<definition words>\", \"wp\": \"<expression>\", \"notes\": {{...}}, ...}} "
            f"(a double definition has two `def`s and no `wp`)")
    out = dict(ann)
    if isinstance(out.get("wordplay"), dict):
        # a stored tree is parse -> evaluate -> normalize too: letters checked, shape made canonical
        out["wordplay"] = wordplay.normalize(
            out["wordplay"], annotation.wordplay_clue(entry, held)[0], entry.get("solution", ""))[0]
    if isinstance(out.get(annotation.ALSO), list):
        out[annotation.ALSO] = [
            wordplay.normalize(t, annotation.wordplay_clue(entry, held)[0], entry.get("solution", ""))[0]
            if isinstance(t, dict) else t for t in out[annotation.ALSO]]
    return out


def move_alteration(entry):
    """Move an `alteration` the annotation carries onto the entry, where the
    schema keeps it: the preamble's change to the answer before grid entry.
    A `wordplaySource` goes the same way: the clue whose printed words hold
    this entry's wordplay, where the preamble swaps wordplay between clues."""
    ann = entry.get("annotation")
    alteration = ann.pop("alteration", None) if isinstance(ann, dict) else None
    if alteration:
        entry["alteration"] = alteration
    source = ann.pop("wordplaySource", None) if isinstance(ann, dict) else None
    if source:
        entry["wordplaySource"] = source
    # And the mirror: `definitionSource`, the clue whose printed words hold this entry's definition.
    source = ann.pop("definitionSource", None) if isinstance(ann, dict) else None
    if source:
        entry["definitionSource"] = source


def letters(text):
    return re.sub(r"[^A-Z]", "", str(text or "").upper()) or az_letters.letters(text)


def model_corrections(puzzle, annotations):
    """(entry id -> new letters, problems) for the lights of a model-solved grid
    whose annotation's `answer` spells something else.

    A cold solve's answer is a guess the crossings could not rule out, and the
    annotator reading the clue word by word is the first thing that can. So it
    may replace one, but only with a fill the solve's own gate would pass:
    every crossing agreeing, every printed answer and blog answer kept. A
    correction that needs a crossing changed must change that light's answer
    too, in the same file. ({}, []) on any other grid, and for an entry whose
    answer is altered before entry, or shares its light with another clue's
    (its `answer` is not the grid's word)."""
    import apply_solution
    import full_squares
    if provenance.solution_origin_from_file(puzzle) != "model" or not full_squares.answered(puzzle):
        return {}, []
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    fixes = {}
    for eid, ann in annotations.items():
        if not isinstance(ann, dict) or eid not in by_id or ann.get("alteration") or groups.shares_light(by_id[eid]):
            continue
        lights = [by_id.get(i) for i in by_id[eid].get("group") or [eid]]
        if not all(lights) or any(l.get("alteration") for l in lights):
            continue
        want, have = held_letters(puzzle, ann.get("answer"), letters), "".join(l.get("solution", "") for l in lights)
        if not want or want == have or len(want) != len(have):
            continue                     # a wrong length is the validator's to name
        at = 0
        for light in lights:
            new = want[at:at + light["length"]]
            at += light["length"]
            if new != light.get("solution", ""):
                fixes[entry_id(light)] = new
    if not fixes:
        return {}, []
    fill = {eid: fixes.get(eid, full_squares.as_filled(puzzle, e)) for eid, e in by_id.items()}
    _, _, problems = apply_solution.check_fill(puzzle, fill)
    problems += apply_solution.check_printed(puzzle, fill)
    if not problems:
        problems = apply_solution.check_sources(puzzle, fill)
    return fixes, problems


def with_corrections(puzzle, fixes):
    """`puzzle` with model_corrections' `fixes` in its grid, each logged in solutions.corrected."""
    by_id = {entry_id(e): e for e in puzzle["entries"]}
    today = time.strftime("%Y-%m-%d")
    log = list(provenance.solution_detail(puzzle).get("corrected") or [])
    for eid, new in fixes.items():
        log.append({"entry": eid, "was": by_id[eid]["solution"], "now": new, "date": today})
        by_id[eid]["solution"] = new
    return provenance.with_solution_detail(
        puzzle, {**provenance.solution_detail(puzzle), "corrected": log})


ENTRY_PATH = re.compile(r"\$\.entries\[(\d+)\]")


REFUSAL_LOG = Path(os.environ.get("REFUSAL_LOG_ROOT") or Path.home() / ".cache" / "cryptic-teacher" / "refusals")


def log_refusals(pid, errors, annotations):
    """Keep what the checker refused, per puzzle, outside the tree. A run that meets a refusal usually ends by
    giving the clue null (the old hint stays), and nothing then records which tree it tried or which check said
    no: 12-04, ~100 puzzles "wrote no annotation" with no reason left to read. One JSON line per refused clue:
    {"time", "clue", "wp", "why"}, appended to <REFUSAL_LOG>/<puzzle id>.jsonl (the ledger's refusal record is
    the failed_inputs reason; this is the detail). Never fails the apply."""
    if not errors:
        return
    import time
    try:
        REFUSAL_LOG.mkdir(parents=True, exist_ok=True)
        with open(REFUSAL_LOG / f"{pid}.jsonl", "a") as fh:
            for e in errors:
                eid, _, why = str(e).partition(": ")
                tried = (annotations or {}).get(eid)
                fh.write(json.dumps({"time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "clue": eid,
                                     "wp": tried.get("wp") if isinstance(tried, dict) else None,
                                     "why": why[:1200]}, ensure_ascii=False) + "\n")
    except OSError:
        pass


_REFUSAL_TAIL = re.compile(r"\. (?:Write the wordplay tree again|Or give null|Keep every clue word)")
_REFUSAL_SHAPE = re.compile(r"is on the shape re-annotation list \((\w+)[^)]*\) and this "
                            r"(tree is still flagged|is the same tree as the one on file): (.*)", re.S)


def refusal_summary(pid, since):
    """What the checker refused for puzzle `pid` since UTC time `since` (log_refusals' lines), one clause
    per clue, last refusal of each: "4-across: shape_queue.py re-annotation list (bareInitial), the tree
    is still flagged: span_overlap; selectIndEndsLeaf". "" when the log holds none. A redo that kept every
    old hint says this in its ledger reason, naming the clue and the rule; naming the module makes the row
    due again when that module changes (failed_inputs.code_version)."""
    try:
        rows = [json.loads(line) for line in open(REFUSAL_LOG / f"{pid}.jsonl") if line.strip()]
    except (OSError, ValueError):
        return ""
    last = {r["clue"]: r.get("why") or "" for r in rows if r.get("time", "") >= since and r.get("clue")}
    out = []
    for clue, why in last.items():
        why = _REFUSAL_TAIL.split(why)[0]
        m = _REFUSAL_SHAPE.match(why)
        if m:
            found = "; ".join(f.split(":")[0] for f in re.split(r"; (?=\w+: )", m[3]))
            what = f"shape_queue.py re-annotation list ({m[1]}), the {m[2]}: {found}"
        elif "gives up what the annotation on file had" in why:
            what = "shape_queue.py regressions: " + why.split("on file had: ", 1)[-1][:200]
        else:
            what = "apply_annotations.py: " + why[:200]
        out.append(f"{clue}: {what}")
    return " | ".join(out)


def swap_definitions(entry, new, puzzle, annotations, swap):
    """The definitions printed in the clue that `new`, a hint of a wordplay-swap run, takes its wordplay from: the only
    ones that wordplay can overlap. Read off the run's own hint for that clue, since the puzzle on file holds neither the
    swap nor the new definitions until the run is written. None when this is no swapped hint (annotation.swapped_definitions)."""
    import annotation
    swap = puzzle.get(SWAP_KEY) if swap is None else swap
    source = (new or {}).get("wordplaySource") or entry.get("wordplaySource")
    if not swap or not source:
        return None
    entries = []
    for e in puzzle["entries"]:
        if entry_id(e) == source and isinstance(annotations.get(source), dict):
            hint = landed(copy.deepcopy(annotations[source]), e, puzzle["entries"], source, [], puzzle)
            e = {**e, "annotation": hint} if hint else e
        entries.append(e)
    return annotation.swapped_definitions({**entry, "wordplaySource": source}, {**puzzle, "entries": entries, SWAP_KEY: swap})


def redo_refusal(entry, new, relisted, pid, held=None):
    """Why a redo `new` of `entry` is refused, in the words apply prints after the clue id; None when it
    passes. The one gate apply and `annotate_check --try` both run (a draft that passes --try is not then
    refused for a reason --try could have said). `relisted` is shape_queue.listed_for_run(puzzle).
    A listed clue is held to the detectors, and to what the old hint had; any other annotated clue, to
    what the old hint had (timesjumbo-1784 6d: a redo dropped "displayed, in"): the comparison is
    validate_annotations.redo_regressions. An annotated clue not on the list may not add a fault
    the validator's shape rules find (shape_queue.introduced). `held` is swap_definitions()."""
    eid = entry_id(entry)
    if eid in relisted:
        detected = shape_queue.findings(entry, new, pid, held)
        found = detected + shape_queue.regressions(entry, new)
        if not detected and found:   # only what the redo lost: not the old fault
            return ("this redo gives up what the annotation on file had: "
                    f"{'; '.join(found)}. Or give null to keep the old hint.")
        if all(f.startswith("fillerFit:") for f in found) and found:
            return f"{'; '.join(found)}. Or give null to keep the old hint."
        if found:
            same = new.get("wordplay") == (entry.get("annotation") or {}).get("wordplay")
            return (f"is on the shape re-annotation list ({relisted[eid]}) "
                    f"and this {'is the same tree as the one on file' if same else 'tree is still flagged'}: "
                    f"{'; '.join(found)}. Write the wordplay tree again so no step has those faults "
                    f"(changing only the prose does not settle it), or give null to keep the old hint.")
    elif entry.get("annotation"):
        if lost := shape_queue.regressions(entry, new):
            return ("this redo gives up what the annotation on file had: "
                    f"{'; '.join(lost)}. Keep every clue word explained and the wordplay tree "
                    f"as real as it was, or give null to keep the old hint.")
        if added := shape_queue.introduced(entry, new, pid, held):
            return ("this redo adds what the validator refuses: "
                    f"{'; '.join(added)}. Write the wordplay tree again without those faults, "
                    f"or give null to keep the old hint.")
    return None


def refusal(path, puzzle, err):
    """One line per finding, keyed by the id the _ann file uses, not entries[N]."""
    lines = []
    for kind, _, what in err.flags:
        m = ENTRY_PATH.search(what)
        if m and int(m[1]) < len(puzzle["entries"]):
            eid = entry_id(puzzle["entries"][int(m[1])])
            rest = what[m.end():].removeprefix(".annotation")
            what = eid + (" " + rest[1:] if rest.startswith(".") else rest)
        else:
            what = f"{kind} {what}"
        lines.append("  " + what)
    return (f"apply_annotations: {path.name}: refused to write, fix these in "
            f"the _ann file:\n" + "\n".join(lines))


def superseded_clue(pid, eid, text, path):
    """The clue light `eid`'s source_clue_wrong row prints, when `text`, the file's, is an
    earlier correction of the same clue; else `text`. source_clue() mends only the text the
    source served, so a correction filed again in other words never reached a file that
    held the first: the check said "clue changed under an annotation" whatever the run
    filed (times-15948 4-down, 12-10; seven more runs since 12-02). `text` is an earlier
    correction when HEAD's clue is what the row corrects (the file's is this run's own), or
    when HEAD's row printed it."""
    def house(t):
        return dashes.normal(quotes.straight(" ".join((t or "").split())))
    printed = corrected_clue(pid, eid)
    if printed is None or house(printed) == house(text):
        return text
    was = ((committed_entries(path) or {}).get(eid) or {}).get("clue")
    if was is not None and was.get("text") != text and source_clue(pid, eid, was.get("text")) == printed:
        return printed
    row = committed_clue_row(pid, eid)
    return printed if row and house(row[1]) == house(text) else text


def mend_clues(puzzle, rewriting=(), path=None):
    """Write each source_clue_wrong row into `puzzle`'s clues, over an earlier correction
    too where `path`, its file, is given (superseded_clue). A row that
    gives a blank clue its printed words makes it a clue with words, so it
    stops being marked missing; one whose words are a reconstruction
    (source_rows.RECONSTRUCTED) marks the clue `reconstructed`.

    A hint on file that quotes the words a row corrects cannot follow the new text
    (definitions.set_clue_text raises). For a clue in `rewriting` (the ids this run
    writes a new hint for) that hint is the one being replaced, so it is set aside
    and the corrected clue stands bare for the new hint to land on: {id: (the clue
    and annotation as they were)}, for the caller to put back if the new hint is
    refused. Any other clue still raises: nothing here writes it a hint.
    book-27016 9-across (second look, 12-07): the run's file had the reopened light
    blank, so its check passed; the worker's re-application on HEAD's file, which
    holds the old hint, died in this call with a traceback and the hints were dropped."""
    displaced = {}
    for eid, entry in groups.clue_holders(puzzle):
        text = entry["clue"].get("text")
        printed = source_clue(puzzle["id"], eid, text)
        again = printed == text and path is not None
        if again:
            printed = superseded_clue(puzzle["id"], eid, text, path)
        if printed != text:
            was = copy.deepcopy((entry["clue"], entry.get("annotation")))
            try:
                definitions.set_clue_text(entry, printed, f"{puzzle['id']} {eid}")
            except ValueError:
                if eid not in rewriting or not entry.get("annotation"):
                    if again:
                        continue   # the correction the hint was written for stands
                    raise
                del entry["annotation"]
                definitions.set_clue_text(entry, printed, f"{puzzle['id']} {eid}")
                displaced[eid] = was
            # asPrinted keeps the misprinted spelling of words in the text it
            # was filed against (an OCR's 'ior', a glued run of words); a
            # corrected clue no longer holds those tokens, and the validator
            # refuses a token the text lacks ("asPrinted [...] is no token of
            # the clue text"). The correction supersedes them.
            if entry["clue"].get("asPrinted"):
                words = printed.split()
                kept = [t for t in entry["clue"]["asPrinted"] if t in words]
                if kept:
                    entry["clue"]["asPrinted"] = kept
                else:
                    del entry["clue"]["asPrinted"]
            if printed.strip():
                entry["clue"].pop("missing", None)
                entry["clue"].pop("missingNote", None)
                entry["clue"].pop("redacted", None)
                entry["clue"].pop("unsourced", None)
                entry["clue"].pop("unprinted", None)
        if (reconstructed_clue(puzzle["id"], eid)
                and entry["clue"].get("text") == corrected_clue(puzzle["id"], eid)):
            entry["clue"]["reconstructed"] = True
    return displaced


def drop_spare_preamble_flag(new, puzzle):
    """`new` without a `definedByPreamble` it gives beside a definition, in a puzzle that
    prints no preamble and names no theme clue: the clue defines the answer, so the flag is spare, and the validator
    would refuse it ("definedByPreamble, but the puzzle has no preamble", the audit's 10-30
    cause: 17 sessions). Unambiguous, so mended here instead of sent back. A puzzle with
    either, or one not given, is left to the validator; a flag with no definition is the
    preamble we lack and stays (puzzle_worker.sh holds the puzzle for it)."""
    if (isinstance(new, dict) and isinstance(puzzle, dict) and "entries" in puzzle
            and not puzzle.get("preamble") and not puzzle.get("themeClue") and new.get("definedByPreamble") is True
            and new.get("definitions")):
        return {k: v for k, v in new.items() if k != "definedByPreamble"}
    return new


def add_pointer_flag(ann, puzzle, entry):
    """`ann` with the `definedByPreamble` it left off a hint with no `def` and no `wp`, for a clue that gives no words to
    work (preamble_grants.pointed_at): no other form can hold it, so it is mended rather than sent back."""
    if (isinstance(ann, dict) and isinstance(puzzle, dict) and "entries" in puzzle
            and not any(ann.get(k) for k in ("def", "wp", "definitions", "wordplay", "blocks", "seeClue",
                                             "wordplayOnly", "definedByPreamble"))
            and any(k in ann for k in ("def", "wp", "definitionFit", "explanation"))
            and preamble_grants.pointed_at(puzzle, entry)):
        return {**ann, "definedByPreamble": True}
    return ann


def landed(ann, entry, entries, eid, errors, puzzle=None, fired=None):
    """normalize(), with a wordplay that does not check appended to `errors`
    as "<eid>: why" (None back). `puzzle`, when given, lets a flag the puzzle cannot
    honour be dropped (drop_spare_preamble_flag). `fired`, a dict, gains {rule: [eid]} for each
    repairs.RULES repair kept (mend_rules)."""
    import annotation
    try:
        rules = []
        entry = annotation.as_read(entry, {"entries": entries}, ann)    # the clue it is solved from
        # An op the puzzle's preamble itself signs (a "mixture of the letters" puzzle) is marked device, before the
        # repairs too: a bare anagram they take for one missing its indicator gets a spare clue word for it, and
        # that word was another route's (listener-2284 22-down: "comic" of "Greek comic").
        grants = preamble_grants.of_entry(puzzle, (eid or entry_id(entry)).split("/")[0]) if puzzle else []
        ann = add_pointer_flag(ann, puzzle, entry)
        new = stamp_device_ops(normalize(ann, entry, entries, {**(puzzle or {}), "entries": entries}), grants, puzzle_solutions(puzzle))
        if (isinstance(new, dict) and new.get("wordplay") and puzzle
                and style_profile.of(puzzle).level("anagram.unsignalled") != "error"):
            new = {**new, "wordplay": settle_unsignalled(new["wordplay"])}
        new = drop_spare_preamble_flag(carry_indicators(mend_rules(new, entry, entries, rules), entry), puzzle)
        new = stamp_device_ops(new, grants, puzzle_solutions(puzzle))
        if fired is not None:
            for name in rules:
                fired.setdefault(name, []).append(eid)
        return new
    except wordplay.WordplayError as e:
        errors.append(f"{eid}: {e}")
    return None


def land_proven(puzzle, hints, committed, relisted, mended):
    """Land each of `hints` ({entry id: the run's hint}) once more, on the light whose answer it has just proved
    (apply_solution.file_proven); why one is refused. The first landing had no answer to mend or judge the tree by, though
    the validator has one: the run's first check failed on a shape its second, made on the answered file, had mended, and
    home, which lands the same hints on the blank light, refused what the run had seen pass (mephisto-149 7-down, 12-30)."""
    import annotation
    errors = []
    for entry in puzzle["entries"]:
        eid = entry_id(entry)
        if eid not in hints:
            continue
        was = committed.get(eid) or {}
        new = landed(hints[eid], entry, puzzle["entries"], eid, errors, puzzle, mended)
        if new is None:
            continue
        read = annotation.as_read(entry, puzzle, new)
        keep_spelling(new, read, was)
        new, moved, why = cut_letter_gate(new, read if groups.shares_light(entry) else entry, puzzle["entries"], puzzle, was,
                                          relisted.get(eid))
        if moved:
            mended.setdefault("cutLetters", []).append(f"{eid} ({', '.join(moved)})")
        if why:
            errors.append(f"{eid}: {why}")
            continue
        entry["annotation"] = new
        move_alteration(entry)
    return errors


def cut_letter_gate(new, entry, entries, puzzle, was=None, relisted=None):
    """(`new`, what was mended, why it is refused or None): validate_cut_letters on a new tree, one that
    differs from the annotation `was` on file or answers a shape re-annotation row. Anagram fodder is left
    alone where something else changes it: a preamble's gimmick, a genius or listener puzzle, a declared
    setter's error."""
    wp = new.get("wordplay") if isinstance(new, dict) else None
    old = ((was or {}).get("annotation") or {}).get("wordplay")
    if not isinstance(wp, dict) or sourced(new, entry) \
            or (old and not relisted and wordplay.render(old) == wordplay.render(wp)):
        return new, [], None
    if isinstance(new.get("alteration"), dict):
        entry = {**entry, "alteration": new["alteration"]}
    pid = str((puzzle or {}).get("id", ""))
    answer = whole_answer(entry, entries)
    fodder = not ((puzzle or {}).get("preamble") or pid.startswith(("genius-", "listener-"))
                  or new.get("setterError") or (pid, entry_id(entry)) in V.SETTER_ERROR)
    tree, done = validate_cut_letters.mended(wp, answer, fodder)
    found = validate_cut_letters.findings(tree, answer, fodder)
    why = validate_cut_letters.messages(found) if found else None
    return ({**new, "wordplay": tree} if done else new), done, why


def sourced(new, entry):
    """Whether the wordplay of annotation `new` quotes another clue than `entry`'s own
    (a `wordplaySource`, on the entry or still on the annotation). Not so when the whole clue is printed
    elsewhere: `entry` is then handed over as read (annotation.as_read), holding that clue."""
    import annotation
    if annotation.whole_source(entry, new):
        return False
    return bool(entry.get("wordplaySource") or (isinstance(new, dict) and new.get("wordplaySource")))


def carry_indicators(new, entry):
    """`new` with an indicator the redo trimmed ("after leaving" -> "leaving") given back the
    words the annotation on file had on it, so the redo gate's dropped_words (the biggest
    first-check refusal in the audit) never fires on a trim. Else `new` as it was."""
    import annotation
    old = entry.get("annotation")
    if not isinstance(new, dict) or not isinstance(old, dict) or sourced(new, entry):
        return new
    if (entry.get("definitionSource") or new.get("definitionSource")) and not annotation.whole_source(entry, new):
        return new    # its definitions are offsets in another clue: no span of this one to keep clear of
    return V.carry_old_indicators(old, new, (entry.get("clue") or {}).get("text", ""))


def whole_answer(entry, entries=None):
    """The letters the entry's wordplay must give: a linked answer's lights joined in order
    (HEAD OF + STATE on 2-down and 28-across), not the leader's own light, which is a part."""
    import annotation
    solution = entry.get("solution", "")
    if built := annotation.alteration_from(entry, {"entries": entries} if entries else None):
        return letters(built)   # the preamble alters the answer: the wordplay builds `from`, not the form entered
    if entries and entry.get("group") and solution:
        try:
            return letters(annotation.display_answer(entry, {"entries": entries})) or solution
        except (KeyError, TypeError, AttributeError):
            return solution
    return solution


def mend_rules(new, entry, entries=None, fired=None):
    """`new` with every mechanical repair whose rule fires on its tree made (repairs.mend_fresh: the
    one registry, gated there), else `new` as it was. The model never sees a fault a fixer owns.
    The names of the rules that repaired it are appended to the list `fired`, when given."""
    wp = new.get("wordplay") if isinstance(new, dict) else None
    clue = (entry.get("clue") or {}).get("text", "")
    if not isinstance(wp, dict) or not clue or sourced(new, entry):
        return new       # a wordplay quoted from another clue: the repairs read this clue's words
    if isinstance(new.get("alteration"), dict):
        entry = {**entry, "alteration": new["alteration"]}   # the redo's own alteration, not the one on file
    fixed = repairs.mend_fresh(new, clue, whole_answer(entry, entries), fired)
    return new if fixed is wp else {**new, "wordplay": fixed}


def keep_spelling(new, entry, was):
    """Give `new` the `spelling` it left out when the value is not the model's to choose:
    the one the committed annotation of the same answer carries (check_spelling_kept
    refused 68 sessions' first checks in 48h) or the apostrophe/accent form the
    spelling.unsaid warning prescribes (66 sessions). Changes `new` in place."""
    if new.get("spelling"):
        return
    was_ann = (was or {}).get("annotation") or {}
    same = (was or {}).get("solution", "").upper() == (entry.get("solution") or "").upper()
    said = was_ann.get("spelling") if same else None
    said = said or lesson_checks.spelling_unsaid(new, entry.get("solution") or "",
                                                 (entry.get("clue") or {}).get("enumeration"))
    if said:
        new["spelling"] = said


# The fields that only word a hint: a redo that changes nothing else has
# changed nothing a learner can use.
PROSE_KEYS = frozenset({"note", "meaning", "walkthrough", "surface", "definitionFit",
                        "joke", "misdirectedWord", "explanation", "features"})
# A listed clue whose reason is about the prose is redone for the prose. metaDraft is one: the
# explanation narrates "the draft", and the true redo is the same tree with that sentence
# rewritten (12-04: 149 clues of ~140 puzzles redone cleanly, refused as "unchanged").
# So is a clue whose ANSWER changed under its hint (the other half of a linked answer was joined on, a
# misread key was mended): a cryptic definition of the new answer has the old one's tree, and only its
# words differ (12-05: OLD MOTHER, now OLD MOTHER HUBBARD, redone and thrown away as "unchanged").
PROSE_REASONS = ("walkthrough", "ddMisses", "model-fixable", "metaDraft", shape_queue.LINK_JOINED, "answer_key_mend",
                 shape_queue.TEXT_MENDED, "fillerFit")


def bones(ann):
    """`ann` less its prose: the tree, its letters, indicators, positions and
    flags (an `unchecked` still on a step is a difference)."""
    if isinstance(ann, dict):
        return {k: bones(v) for k, v in ann.items() if k not in PROSE_KEYS}
    if isinstance(ann, list):
        return [bones(v) for v in ann]
    return ann


def redo_adds_nothing(old, new, reason=None):
    """True when the redo `new` of the hint `old` is the same tree and letters
    in other words (or not different at all): the old hint stays, byte for
    byte (10-16..18: ~6% of reruns). A clue listed for its prose is exempt."""
    if (not old or not new or os.environ.get("CT_BACKFILL_FIELD")  # a field backfill adds what bones() ignore
            or any(r in str(reason or "") for r in PROSE_REASONS)):
        return False
    return bones(old) == bones(new)


def apply_also(puzzle, annotations, errors=None, withheld=None, committed=None, relisted=(), only=None, held=None):
    """Write the annotation of each further clue of a light, keyed by its clue id
    ("22-across/2", groups.clue_id), in place: normalized as its light
    standing as that answer's leader (groups.as_leader); likewise that of each answer
    off the grid (groups.line_clues). Others untouched, and so is every clue outside `only` (annotateOnly). A null
    keeps a hint as a light's does (keep_on_null, against `committed`, committed_for_run, and `relisted`), its id
    added to `held`: a run that answered null for the clues it was not asked for wiped 59 of the 60 hints of
    listener-4269. A clue whose wordplay does not check is left
    as it was and named in `errors`. `withheld` (take_withheld's) is the clues the
    run will not annotate: a further clue, and a clue line, keeps the reason as its own `annotationWithheld`, as a
    light does, so it is not asked for again (ftcryptic-9794 20-across/2: the run withheld it three
    times, 12-10..13, and each time apply dropped the reason, the clue stayed due and was bought again)."""
    errors = [] if errors is None else errors
    withheld, committed = withheld or {}, committed or {}
    held = [] if held is None else held

    def kept(cid, item, now, was):
        """keep_on_null for a further clue or a clue line, `now` and `was` its answer and clue as an entry."""
        if not keep_on_null(now, was, relisted, withheld, cid):
            return False
        item["annotation"] = now["annotation"]
        held.append(cid)
        return True

    for cid, i, k, item in groups.also_clues(puzzle["entries"]):
        if cid not in annotations or (only is not None and cid not in only):
            continue
        if annotations[cid] is None:
            entry = puzzle["entries"][i]
            was = committed.get(entry_id(entry)) or {}
            was = groups.item_entry(was, k) if k < len(groups.further(was)) else {}
            if kept(cid, item, groups.item_entry(entry, k), was):
                continue
            item.pop("annotation", None)
            if cid in withheld:
                item[WITHHELD] = withheld_note(entry=item if "clue" in item else {"clue": item}, **withheld[cid])
        else:
            seen = groups.as_leader(puzzle, i, k)
            view = seen["entries"]
            new = landed(annotations[cid], view[i], view, cid, errors, puzzle if groups.shares_light(view[i]) else seen)
            if new is not None:
                item["annotation"] = new
                item.pop(WITHHELD, None)
    # A clue entered off the grid (offGrid, "1-offgrid"): normalized on a
    # light of its own (groups.alone).
    lines = dict(groups.off_grid(puzzle))
    for cid, item in groups.line_clues(puzzle):
        if cid not in annotations or (only is not None and cid not in only):
            continue
        if annotations[cid] is None:
            if kept(cid, item, line_answer(lines, cid), line_answer(committed, cid)):
                continue
            item.pop("annotation", None)
            if cid in withheld:
                item[WITHHELD] = withheld_note(entry=groups.line_entry(puzzle, cid), **withheld[cid])
        else:
            view = groups.alone(puzzle, cid)       # with the preamble's grants, as the validator reads it
            new = landed(annotations[cid], view["entries"][0], view["entries"], cid, errors, view)
            if new is not None:
                keep_line_spelling(new, view["entries"][0], line_answer(lines, cid), line_answer(committed, cid))
                item["annotation"] = new
                item.pop(WITHHELD, None)
                move_alteration(item)


def keep_line_spelling(new, entry, held, was):
    """keep_spelling for the answer `entry` of a clue line: `held` and `was` are line_answer's now and as committed."""
    same = was and was["solution"] == held.get("solution")
    keep_spelling(new, entry, {"annotation": was["annotation"], "solution": entry.get("solution") or ""} if same else {})


def line_answer(lines, cid):
    """The answer `cid` of groups.line_clues as keep_on_null compares it: its hint, the letters of its line (of each
    line its `group` names) with its own, and its line's words. `lines`: {line id: offGrid item}. {} for none."""
    line, _, nth = cid.partition("/")
    item = lines.get(line)
    more = (item or {}).get("alsoAnswers") or []
    if item is None or nth and int(nth) - 2 >= len(more):
        return {}
    own = more[int(nth) - 2] if nth else item
    letters = [(lines.get(x) or {}).get("solution") for x in item.get("group") or [line]]
    return {"annotation": own.get("annotation"), "solution": (*letters, own.get("solution")),
            "clue": {"text": (item.get("clue") or {}).get("text")}}


#: The _ann file's field for a clue the run will not annotate: {"withheld": "<why>"}.
WITHHELD_KEY = "withheld"


def wordless_clues(puzzle):
    """The ids of the clues held with no words (`missing`: the paper left them blank, or the source lost
    them). Each takes null in the _ann file, never a hint and never `withheld`, unless `printedClue`
    gives it the words the page prints (mend_clues then clears `missing`)."""
    return {entry_id(e) for e in puzzle["entries"] if e["clue"].get("missing")}


def take_withheld(path, annotations):
    """{entry id: {"why": its reason, "recheck": why it is due once more, or None}} for each value of
    `annotations` that withholds its clue, each of those set to null in place. A `recheck` beside
    `withheld` is no run's word: code adds it (cloud_burn.store, annotate_check.drop_unread_rewords).

    A withheld clue is a null with its reason: the clue as held is cut short
    or garbled and no source gives the rest, or its only parse has one word
    doing two jobs that the grammar refuses. It ships without a hint while the
    rest of the puzzle ships with theirs, and the reason stays on the entry
    (puzzle_io.WITHHELD) for whoever fixes the clue. A value that withholds
    wins over any other field beside it, so `--patch` onto a written clue
    withholds it; a reason is required, because a reasonless null is the
    silent blank check_every_clue_is_annotated exists to stop."""
    out, bad = {}, []
    for cid, value in annotations.items():
        if not (isinstance(value, dict) and WITHHELD_KEY in value):
            continue
        why = value[WITHHELD_KEY]
        if not (isinstance(why, str) and why.strip()):
            bad.append(cid)
            continue
        out[cid] = {"why": " ".join(why.split()), "recheck": value.get(RECHECK)}
        annotations[cid] = None
    if bad:
        raise SystemExit(
            f"apply_annotations: {path.name}: {', '.join(bad)}: `withheld` needs the "
            f"reason as a sentence — the clue as held, and what is missing or which "
            f"word does two jobs")
    return out


def committed_for_run(path):
    """{entry id: entry} as HEAD has the puzzle, in the form a write stores it (the flags a write
    drops, annotation.RETIRED_FLAGS, are not in it), {} when it is not committed. A run's first
    apply rewrites every hint it keeps without them; compared with HEAD's own copy those hints
    would then look changed, and the next check would blank them (genius-211, 12-10)."""
    import annotation
    was = committed_entries(path) or {}
    annotation.drop_retired_flags({"entries": list(was.values())})
    return was


def keep_on_null(entry, was, relisted, withheld, eid=None):
    """True when a null (or a key the run left out) for `entry` keeps the hint on file, putting the
    committed hint back when the file's is the run's own from an earlier apply. `was` is HEAD's
    entry. The one rule apply and annotate_check's preview share: a null never blanks a hint
    HEAD has for the same answer and clue, nor one listed for a redo (shape_queue), unless the run
    withholds the clue (`{"withheld": why}`, ids in `withheld`) or the file has no hint to keep.
    A clue without a committed hint is the run's own, and it may still null it. `eid`: the clue's id, where `entry`
    is a further clue or a clue line seen as one (apply_also)."""
    eid = eid or entry_id(entry)
    if not entry.get("annotation") or eid in withheld:
        return False
    stands = (bool(was.get("annotation")) and was.get("solution") == entry.get("solution")
              and (was.get("clue") or {}).get("text") == entry["clue"].get("text"))
    if not (stands or eid in relisted):
        return False
    if stands:
        entry["annotation"] = copy.deepcopy(was["annotation"])
    return True


def sent_back(path):
    """The lights that were blank when this run's view was written and are its to answer (`sentBack`,
    annotate_check.write_view), so that each check of the run judges them afresh."""
    return (current_view(path) or {}).get("sentBack") or []


def apply(path, annotations, by=None, only=None, partial=False):
    """Write `annotations` into the puzzle at `path`. `only` (entry ids) is the
    annotateOnly list a caller passes directly, in place of the run's view file
    (tools/prefill_hidden.py --write): the other entries keep their hints."""
    puzzle = read_puzzle_file(path)
    # The phrase a hidden-letter device spells is the puzzle's, not a clue's:
    # the _ann file carries it under "messages" beside the entry ids.
    # A caller handing over a run's own file may hold clues as arrays (load_annotations opens them too).
    annotations, bad = annotate_rows.from_rows(annotations)
    if bad:
        raise SystemExit(f"apply_annotations: {path.name}: fix these clues:\n" + "\n".join(bad))
    messages = annotations.pop(MESSAGES_KEY, None)
    swap = annotations.pop(SWAP_KEY, None)
    definition_swap = annotations.pop(DEFINITION_SWAP_KEY, None)
    withheld = take_withheld(path, annotations)
    # Which clue states the theme is filed by hand, not by the annotator.
    if "themeClue" in annotations:
        raise SystemExit(
            f"apply_annotations: {path.name}: themeClue is the puzzle's, filed at "
            f"filing or review, and no annotation sets or changes it. Drop the key; "
            f"if a clue states the theme and the puzzle names none, withdraw and say which")
    # Nor does it say what the preamble allows (tools/read_preamble.py reads that first).
    if "preambleGrants" in annotations:
        raise SystemExit(
            f"apply_annotations: {path.name}: preambleGrants is the puzzle's, read off the preamble before "
            f"the hints, and no annotation sets or changes it. Drop the key")
    continuations = groups.leader_of(puzzle["entries"])
    ids = [entry_id(e) for e in puzzle["entries"] if entry_id(e) not in continuations]
    # A further clue of a light (groups.further) is a clue of its own.
    also = [cid for cid, _, _, _ in groups.also_clues(puzzle["entries"])]
    also += [cid for cid, _ in groups.line_clues(puzzle)]   # and each answer off the grid
    ids += also
    only = annotate_only(path) if only is None else list(only)
    if only is not None:
        current = {entry_id(e): e.get("annotation") for e in puzzle["entries"]}
        current.update({cid: item.get("annotation") for cid, _, _, item in groups.also_clues(puzzle["entries"])})
        current.update({cid: item.get("annotation") for cid, item in groups.line_clues(puzzle)})
        by_id = {entry_id(e): e for e in puzzle["entries"]}
        kept = [k for k in ids if k in annotations and k not in only and k not in also
                and current[k] not in (annotations[k], landed(
                    annotations[k], by_id[k], puzzle["entries"], k, [], puzzle))]
        if kept:
            raise SystemExit(
                f"apply_annotations: {path.name}: {', '.join(kept)} already "
                f"annotated, and those annotations stay as they are — this run "
                f"writes only {', '.join(only)} ({view_path(path).name} "
                f"annotateOnly). Drop the other keys.")
    # A clue the annotator found misprinted lands as SOURCE_CLUE_WRONG prints
    # it, whatever channel served it.
    # The hint on file of a clue this run writes anew gives way to its correction; any other
    # hint that quotes a corrected word is the run's to say what to do with, so it is refused
    # in the _ann file's terms (a traceback here left the alert with no reason to print).
    try:
        displaced = mend_clues(puzzle, {k for k, v in annotations.items()
                                        if isinstance(v, dict) and (only is None or k in only)}, path)
    except ValueError as err:
        raise SystemExit(
            f"apply_annotations: {path.name}: refused to write, fix these in the _ann "
            f"file:\n  {err}\n  The hint on file quotes words a clue correction (printedClue) changes, and "
            f"this run writes no new hint for that clue: give it one, written for the corrected clue, "
            f"or leave the correction out.")
    # A clue we hold no words of has nothing to explain: it takes null.
    blank = wordless_clues(puzzle)
    required = [i for i in (ids if only is None else [i for i in ids if i in only])
                if i not in blank]
    missing = [i for i in required if i not in annotations]
    wordless = [k for k in annotations if k in blank and annotations[k] is not None]
    extra = [k for k in annotations if k not in ids and k not in continuations]
    covered = [f"{k} (annotate it on {continuations[k]})" for k in annotations
               if k in continuations and annotations[k] is not None]
    if missing or extra or covered or wordless:
        why = []
        if missing:
            why.append("no annotation for " + ", ".join(missing) +
                       " — every entry needs a key, and null means you could not "
                       "solve it")
        if extra:
            near = []
            for k in extra:
                same = [i for i in ids if i.partition("-")[0] == k.partition("-")[0]]
                near.append(f"{k} (this puzzle has {' and '.join(same)}: key it so)"
                            if same else k)
            why.append("not a clue in this puzzle: " + ", ".join(near) +
                       " — the ids are " + ", ".join(ids[:4]) + ", ...")
        if covered:
            why.append("continues a linked answer, so it takes null and its "
                       "leader's annotation covers the whole answer: "
                       + ", ".join(covered))
        if wordless:
            why.append("we hold no clue words for " + ", ".join(wordless) +
                       ", so there is no wordplay to explain — give them null (or, where the page scan "
                       "prints the clue, its words as `printedClue`)")
        raise SystemExit(f"apply_annotations: {path.name}: " + "; ".join(why))
    # A light sent back to be solved again takes its hint's own `answer`, first of all: the hints are
    # read against the grid it leaves. One that is refused stays blank, its hint with it.
    import apply_solution
    answered, unanswered = apply_solution.file_reopened(puzzle, annotations, sent_back(path))
    errors = []
    if unanswered:
        tried = [i for i in apply_solution.reopened_lights(puzzle) if isinstance(annotations.get(i), dict)]
        errors = [f"{i}: its `answer` {annotations[i].get('answer')!r} is not filed, so it stays blank: "
                  f"{'; '.join(unanswered[:4])}" for i in tried]
        annotations = {k: v for k, v in annotations.items() if k not in tried}
    by_id_all = {entry_id(e): e for e in puzzle["entries"]}
    # The model's shape names a corrected answer as `answer` itself, and is
    # translated only once the grid holds it.
    fixes, problems = model_corrections(puzzle, {
        k: v for k, v in annotations.items()
        if k in required and k in by_id_all and isinstance(v, dict)})
    if problems:
        raise SystemExit(
            f"apply_annotations: {path.name}: refused to write — an `answer` here "
            f"replaces the model's {', '.join(f'{k} with {v}' for k, v in fixes.items())}, "
            f"but the fill it makes fails the grid:\n"
            + "\n".join(f"  {p}" for p in problems)
            + "\nA corrected answer must agree with every crossing and every answer "
            "the paper printed. Correct the crossing light's answer too if its clue "
            "gives that letter, or put the model's answer back and leave the clue null.")
    if fixes:
        puzzle = with_corrections(puzzle, fixes)
    had_hints = provenance.has_hints(puzzle)
    def written():
        return [e.get("annotation") for e in puzzle["entries"]] + [
            item.get("annotation") for _, _, _, item in groups.also_clues(puzzle["entries"])] + [
            item.get("annotation") for _, item in groups.line_clues(puzzle)]
    before = written()
    # A null cannot blank a hint that is committed for the same answer and
    # clue: that hint validated and shipped, and a re-annotation that could not
    # parse the clue again knows less than the run that did (nation-3405 22D,
    # 10-12: run 2 nulled what run 1 had hinted, and the puzzle was discarded
    # for it). Its own uncommitted hints a run may still null.
    committed = committed_for_run(path)
    held = []
    unchanged = []   # redone clues whose tree and letters did not change
    refused = []     # clues whose new annotation was refused: the old one stays
    # A clue on the shape re-annotation list (tools/shape_queue.py) keeps its
    # old hint against a null too, committed or not: it is live until a new
    # one validates.
    # The detectors are its gate: a tree they still flag is refused, so the
    # old tree re-filed with new prose does not pass for a re-annotation.
    relisted = shape_queue.listed_for_run(puzzle)
    # Wordplay that does not check refuses the write (`errors`).
    mended = {}      # {repairs.RULES name: [entry ids]} the rule repaired on a fresh annotation
    for entry in puzzle["entries"]:
        if entry_id(entry) in continuations or entry_id(entry) not in annotations:
            continue
        # A run scoped to some clues (annotateOnly) writes only those: the
        # others stay byte for byte, even when the run sends them back as
        # they are (landing them again re-derives their positions and prose).
        if only is not None and entry_id(entry) not in only:
            continue
        ann = annotations[entry_id(entry)]
        was = committed.get(entry_id(entry)) or {}
        # A withheld clue (`{"withheld": why}`) is the run's deliberate word that the clue as printed
        # cannot be annotated: it replaces a committed hint that is now stale (listed for a redo or
        # not), where a bare null keeps it.
        if ann is None and keep_on_null(entry, was, relisted, withheld):
            held.append(entry_id(entry))
            continue
        if ann is None:
            entry.pop("annotation", None)
            if entry_id(entry) in withheld:
                entry[WITHHELD] = withheld_note(entry=entry, **withheld[entry_id(entry)])
            elif not withheld_recorded(entry):
                # A bare null is "not done yet": it keeps a record that still matches (same clue text, a `recheck` mark too),
                # as it keeps a committed hint. times-8473: a bag run for one clue filled the other
                # 31 keys with null and dropped the 14 withheld records among them.
                entry.pop(WITHHELD, None)
        else:
            new = landed(ann, entry, puzzle["entries"], entry_id(entry), errors, puzzle, mended)
            if new is not None:
                import annotation
                read = annotation.as_read(entry, puzzle, new)
                keep_spelling(new, read, was)
                new, moved, why = cut_letter_gate(new, read if groups.shares_light(entry) else entry, puzzle["entries"], puzzle, was,
                                                  relisted.get(entry_id(entry)))
                if moved:
                    mended.setdefault("cutLetters", []).append(f"{entry_id(entry)} ({', '.join(moved)})")
                if why:
                    errors.append(f"{entry_id(entry)}: {why}")
                    new = None
            if new is not None and (why := redo_refusal(
                    read, new, relisted, puzzle.get("id"), swap_definitions(entry, new, puzzle, annotations, swap))):
                errors.append(f"{entry_id(entry)}: {why}")
                new = None
            old = (was.get("annotation") if (
                was.get("solution") == entry.get("solution")
                and (was.get("clue") or {}).get("text") == entry["clue"].get("text")) else None)
            # Only a scoped run (a re-annotation by hand takes the whole puzzle
            # to refresh its prose), and only against the committed hint (the
            # run's own earlier write may still be getting its prose mended).
            if (new is not None and only is not None
                    and redo_adds_nothing(old, new, relisted.get(entry_id(entry)))):
                entry["annotation"] = copy.deepcopy(old)
                entry.pop(WITHHELD, None)
                unchanged.append(entry_id(entry))
                continue
            if new is not None:
                entry["annotation"] = new
                entry.pop(WITHHELD, None)
                move_alteration(entry)
            else:
                refused.append(entry_id(entry))
    # A new hint refused leaves the clue as it was, hint and all: the correction rode on the
    # hint that replaced it (the row stays filed; the commit drops rows its file does not show,
    # tools/discard_clue_rows.py).
    for entry in puzzle["entries"]:
        if entry_id(entry) in refused and entry_id(entry) in displaced:
            entry["clue"], entry["annotation"] = displaced[entry_id(entry)]
    # A light answered above rests on its hint: with one refused the lights sent back are blank again, all of
    # them, as they were judged in one grid.
    if set(answered) & set(refused):
        for entry in puzzle["entries"]:
            if entry_id(entry) in answered:
                entry.pop("solution", None)
                entry.pop("annotation", None)
                if entry_id(entry) not in refused:
                    errors.append(f"{entry_id(entry)}: left blank with {', '.join(sorted(set(answered) & set(refused)))}")
        answered = []
    apply_also(puzzle, annotations, errors, withheld, committed, relisted, only, held)
    for cid, item in groups.off_grid(puzzle):       # and so for a clue line, whose hint apply_also lands
        if cid in displaced and isinstance(annotations.get(cid), dict) and not item.get("annotation"):
            item["clue"], item["annotation"] = displaced[cid]
    log_refusals(puzzle.get("id") or path.stem, errors, annotations)
    if errors:      # a refused parse is no kept hint (shape_queue.kept)
        shape_queue.note_refused(puzzle.get("id") or path.stem, [str(e).partition(": ")[0] for e in errors])
    if errors and partial:
        # A bag run: each failing clue is already left as it was (its new tree is
        # None above), so the clues that passed are written and these are reported
        # one per line ("<id>: why", which annotate_audit parses).
        print(f"apply_annotations: {path.name}: {len(errors)} clue(s) left out, "
              f"the rest written; the left-out ones keep their old annotation:")
        for e in errors:
            print(e)
    elif errors:
        raise SystemExit(
            f"apply_annotations: {path.name}: refused to write — fix these in the _ann "
            f"file:\n" + "\n".join(f"  {e}" for e in errors))
    if swap is not None:
        if swap:
            puzzle["wordplaySwap"] = swap
        else:
            puzzle.pop("wordplaySwap", None)
    if definition_swap is not None:
        if definition_swap:
            puzzle["definitionSwap"] = definition_swap
        else:
            puzzle.pop("definitionSwap", None)
    # One that a grant quotes was filed with the solution, whose filled squares rest on it: it stays.
    if messages is not None and not any(preamble_grants.quoted_message(puzzle, g) for g in puzzle.get("preambleGrants") or []):
        if messages:
            puzzle["messages"] = messages
        else:
            puzzle.pop("messages", None)
    # Credited only for hints it changed: re-applying the file as it stands
    # writes nothing, and must not put a second name on someone else's work.
    changed = before != written()
    if changed and provenance.has_hints(puzzle):
        try:
            puzzle = provenance.credit_annotator(
                puzzle, annotator(by, path.stem), had_hints)
        except ValueError as err:
            raise SystemExit(f"apply_annotations: cannot credit these hints: {err}")
    # A bare "See N" light the clue at N clues is stamped by code, after the credit above: a stamp is
    # no writer's work. It releases a null or a withheld record on such a light, so a bare null keeps
    # the stamp as it keeps a committed hint, and a hint whose only definition is the pointer is replaced.
    stamped = see_clue.stamp(puzzle)
    # A light the cold solve left blank for a mid-clue definition is answered once its hint proves the answer.
    proven = apply_solution.file_proven(puzzle)
    hints = {k: annotations[k] for k in proven if isinstance(annotations.get(k), dict)}
    if why := land_proven(puzzle, hints, committed, relisted, mended):
        raise SystemExit(f"apply_annotations: {path.name}: refused to write — fix these in the _ann "
                         f"file:\n" + "\n".join(f"  {e}" for e in why))
    try:
        write_puzzle_file(path, puzzle)
    except puzzle_integrity.RefusedWrite as err:
        raise SystemExit(refusal(path, puzzle, err))
    # A refused redo (a bag run writes the rest, --partial) is not a written clue:
    # done() would judge the old hint on file and prune a row whose reason no
    # detector re-checks (sundaytimes-4689 23a, "unchecked_step", 11-03), so it
    # is marked tried like a held one. A redo that came out the same over a mended clue
    # confirms the hint (shape_queue.CLUE_MENDED), and so does one that read a preamble filed
    # after the hint (shape_queue.PREAMBLE_FILED): the row is settled. A refused redo is not
    # "unchanged": it is in `refused`, its row stays.
    same = {k for k in unchanged if not shape_queue.confirms_on_same(relisted.get(k))}
    # A misplacedIndicator row whose redo kept the hint, with no op in the charade of the type the word
    # signals, is settled for good (shape_queue.indicator_no_target): the word has nowhere to move to.
    by_eid = {entry_id(e): e for e in puzzle["entries"]}
    nowhere = {k for k in same if shape_queue.indicator_no_target(by_eid.get(k), relisted.get(k))}
    shape_queue.done(puzzle, {k for k, v in annotations.items() if v is not None and k not in held
                      and k not in same and k not in refused and (only is None or k in only)},
                     {k for k in [*held, *same, *refused] if k in relisted}, nowhere)
    for eid, new in fixes.items():
        print(f"apply_annotations: {eid} corrected to {new} — it agrees with every "
              f"crossing and printed answer (solutions.corrected)")
    for eid in answered:
        print(f"apply_annotations: {eid} answered again: it passes every check of a solve's answer")
    for eid, answer in proven.items():
        print(f"apply_annotations: {eid} answered {answer}: its hint proves it and every crossing agrees "
              f"(left blank by the solve, solutions.partial)")
    for name, ids in mended.items():
        print(f"apply_annotations: rule {name} repaired the tree of {', '.join(ids)} "
              f"(repairs.RULES, run on every fresh annotation)")
    if stamped:
        print(f"apply_annotations: {', '.join(stamped)} stamped seeClue (tools/see_clue.py): the clue that "
              f"names the light is its hint")
    if held:
        print(f"apply_annotations: {', '.join(held)} kept the committed hint your null "
              f"would have blanked — it validated before; give a hint to replace it")
    if unchanged:
        print(f"apply_annotations: {', '.join(unchanged)} redone as the same tree and letters "
              f"as the hint on file — the old hint stays as it was")
    solved = sum(1 for k in required if annotations.get(k) is not None or k in held)
    return solved, len(required)


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    validate = "--no-validate" not in argv
    partial = "--partial" in argv
    argv = [a for a in argv if a not in ("--no-validate", "--partial")]
    by = None
    if "--by" in argv:
        at = argv.index("--by")
        if at + 1 >= len(argv):
            raise SystemExit("apply_annotations: --by needs a value — an exact "
                             "model id, human, or published")
        by = argv[at + 1]
        del argv[at:at + 2]
    path = resolve_puzzle(argv[0])
    spec = argv[1] if len(argv) > 1 else default_input(path)
    solved, total = apply(path, load_annotations(spec), by, partial=partial)
    unsolved = total - solved
    tail = f", {unsolved} left null" if unsolved else ""
    print(f"apply_annotations: {solved}/{total} annotations -> "
          f"{os.path.relpath(path, TOOLS.parent)}{tail}")
    if not validate:
        return 0
    return subprocess.run([sys.executable, str(TOOLS / "validate_annotations.py"),
                           path.stem]).returncode


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
