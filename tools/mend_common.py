"""What the menders (mend_garbled_clues, mend_relaid_clues, mend_run_on_clues, mend_label_words, and the annotation
menders of tools/repairs.py MENDERS) share: write the puzzle, queue the hints new clue words leave behind, run the deploy's
drift step on them, report, and read a run's clue as the checks do. A label cut (mend_label_words) is written only: every
write of a puzzle makes it, and validate_committed reads the cut clue as the same clue.

A report is {puzzle path: {"done": {light: mend}, <refused key>: {light: why}}}.
"""
import json
from pathlib import Path


def save(path, puzzle):
    """The one write of a mended puzzle: the file and its shim."""
    import fetch_puzzle
    import json_merge
    json_merge.save_puzzle(path, puzzle)
    fetch_puzzle.write_shim(path, puzzle)


def seen_as(a, entry, entries):
    """The model-shape clue `a` as the checks read it: translated
    (apply_annotations.normalize) and viewed (annotation.view)."""
    import annotation
    from apply_annotations import normalize
    stored = normalize(a, entry, entries)
    entry = annotation.as_read(entry, {"entries": entries}, stored)
    here = {**entry, **{k: stored[k] for k in ("alteration", "wordplaySource", "definitionSource") if k in stored
                          and not (k != "alteration" and annotation.whole_source(stored))}}
    return annotation.view(stored, here, {"entries": entries})


def mend_paths(paths, mend_file):
    """The report of `mend_file`(path) -> (done, left) over `paths`, holding the puzzles it says anything of."""
    report = {}
    for p in paths:
        done, left = mend_file(p)
        if done or left:
            report[p] = {"done": done, "left": left}
    return report


def queue_clues(rows, reason=None):
    """Add {puzzle id: [light]} to the re-annotation list (tools/shape_queue.py), once each, so the clue's hints are
    rebuilt; `reason` is shape_queue.CLUE_MENDED unless given. A light is a shape_queue.clue_key ("5d")."""
    import shape_queue
    reason = reason or shape_queue.CLUE_MENDED
    with shape_queue.locked():
        have = shape_queue.load_all()
        known = {r["id"] for r in have}
        for pid, lids in sorted(rows.items()):
            for lid in lids:
                if f"{pid}#{lid}" not in known:
                    have.append({"id": f"{pid}#{lid}", "reason": reason})
        shape_queue.save_all(have)


def queue_and_settle(redo, paths, reason=None):
    """After a write: queue the redo of `redo` ({puzzle id: [clue key]}, queue_clues) and run the deploy's drift step on the files of
    `paths` those are (requeue_drift.settle_after_mend). The mend tool's exit status."""
    if not redo:
        return 0
    import requeue_drift
    queue_clues(redo, reason)
    return requeue_drift.settle_after_mend([p for p in paths if Path(p).stem in redo], redo)


def write_report(path, report):
    """--report."""
    Path(path).write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")


def write_unmended(path, report, key, head=""):
    """--unmended: each light the report refused under `key`, as a tsv (puzzle id, light, reason) under `head`."""
    rows = sorted((Path(p).stem, lid, why) for p, r in report.items() for lid, why in r[key].items())
    Path(path).write_text(head + "".join("\t".join(r) + "\n" for r in rows), encoding="utf-8")
