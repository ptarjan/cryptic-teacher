#!/usr/bin/env python3
"""Put back the words a filed newspaper clue lost at its line ends, laid whole by the filer's RELAY from the page's cached line readings.

Run by hand, on clues a later reread has cut short again.

    python3 tools/mend_relaid_clues.py [--write] [--report FILE] PATH [PATH ...]

file_archive_org_puzzles.relaid_clues lays each clue again from the lines both RapidOCR readers (ch, en5) print alike. A clue is mended here only
where the laid text is a PURE ADDITION to the filed one (`pure_addition`: every filed word stands in the laid text in order, and it holds more),
so no filed word is changed or dropped, and not where a quotation still
shows no blank (`lacks_blank`). The mend itself is mend_garbled_clues.mend_puzzle's, with the laid text as the two readings: its own
refusals stand (a word the lexicon lacks, a lone word lost, words before a clue's capital first word, an annotation the new words break),
the text goes in through definitions.set_clue_text, and each mended light gets its tools/data/source_clue_wrong row. An annotated clue is
queued for a redo as the other mends are.
"""
import argparse
import copy
import json
import re
import sys
from pathlib import Path

import file_archive_org_puzzles as filer
import mend_garbled_clues as mg
import sharded_table
from groups import entry_id


_QUOTED = re.compile(r'["\u201c\u201d]|\((?!\d)[A-Z][^)]*\)')
_BLANK = re.compile(r"[\u2014\u2013_\u2026]|--| -|- |-$|\.\.")


def _words(text):
    return [w for w in (filer._squeeze(x) or ("&" if "&" in x else "") for x in text.split()) if w]


def pure_addition(old, new):
    """Whether the clue `new` holds every word of `old` in order (letters and figures alone compared) and more words."""
    a, b = _words(old), _words(new)
    if not a or len(b) <= len(a):
        return False
    it = iter(b)
    return all(any(x == y for y in it) for x in a)


def lacks_blank(text):
    """Whether a quotation clue (a double quote mark, or a bracketed author or work) shows no blank: its printed dash was not read, so the
    laid text is not proven whole and the clue is left for a reread."""
    return bool(_QUOTED.search(text)) and not _BLANK.search(text)


def undoes_correction(new, row):
    """Whether the laid clue `new` is the text an earlier correction (`row`, a source_clue_wrong row or None) took a stray word out of:
    both readers print the stray, so laying it again would put it back."""
    return bool(row) and _words(new) == _words(row[0]) != _words(row[1])


def stray_tail(old, new):
    """Whether `new` only runs one unpunctuated word on past the ? or ! that ended `old`: the next column's or clue's first word."""
    return old.rstrip().endswith(("?", "!")) and bool(re.search(r"[?!] \w+$", new.rstrip()))


def unheld(raw, held):
    """`held` (the laid clue after the filer's _held_spelling) with each word that spelling swapped for a filed word a letter off put back as the
    readers print it where that word is a known one: _held_spelling keeps the filed spelling against a slip both readers share ("quarreis"), but
    a readers' word that is a word stands for the print, and the filed one is the slip ("a couple on firms" for "of", "to song" for "sing",
    "cause:" for "causes"). The words stand one for one; `held` stands where they do not."""
    a, b = (raw or "").split(), held.split()
    if len(a) != len(b):
        return held
    return " ".join(x if filer._squeeze(x) != filer._squeeze(y) and filer._known(x) else y for x, y in zip(a, b))


def stops_mid_clue(mended, laid):
    """Whether `mended` ends a word before its last with a stop (. ! ?) that the same word of `laid` lacks: a filed clue's last word, its stop
    the line's own or a misread, stood in the mended text where the laid words go on past it ("blood. will have blood.", "a! flick!")."""
    a, b = mended.split(), laid.split()
    return len(a) == len(b) and any(re.search(r"[.!?]$", x) and not re.search(r"[.!?]$", y) for x, y in zip(a[:-1], b[:-1]))


def relaid_additions(puzzle):
    """{light id: laid text} of the clues of `puzzle` that the RELAY lays as a pure addition to the filed text."""
    if not puzzle.get("date") or puzzle.get("number") is None:
        return {}
    ids = [entry_id(e) for e in puzzle["entries"]]
    laid, done = filer.relaid_clues(Path(str(puzzle["date"])), {"number": puzzle["number"]}, puzzle, ids)
    old = {entry_id(e): str((e.get("clue") or {}).get("text") or "") for e in puzzle["entries"]}
    new = {entry_id(e): str((e.get("clue") or {}).get("text") or "") for e in laid["entries"]}
    by = {entry_id(e): e for e in puzzle["entries"]}
    readers = filer.cached_readers(Path(str(puzzle["date"])), {"number": puzzle["number"]})
    for lid in done:
        cells = sum((by.get(g) or {}).get("length") or 0 for g in (by[lid].get("group") or [lid]) if g in by) or by[lid].get("length")
        if old[lid].strip() and cells:
            new[lid] = unheld(filer.relaid_text(readers, by[lid]["number"], filer._squeeze(old[lid])[:8], cells), new[lid])
    held = sharded_table.load("source_clue_wrong")
    return {lid: new[lid] for lid in done if pure_addition(old[lid], new[lid]) and not lacks_blank(new[lid])
            and not stray_tail(old[lid], new[lid]) and not undoes_correction(new[lid], held.get(f"{puzzle.get('id')}/{lid}"))}


def mend_file(path, write=False):
    """(done, left) for the puzzle file at `path`: the light's (was, now, annotated) and the reasons the rest were refused."""
    import fetch_puzzle
    import json_merge
    path = Path(path)
    puzzle = json.loads(path.read_text(encoding="utf-8"))
    adds = relaid_additions(puzzle)
    if not adds:
        return {}, {}
    byid = {entry_id(e): e for e in puzzle["entries"]}
    listings = mg.settled_listings({lid: mg._closing(byid[lid], t) for lid, t in adds.items()})
    trial, _, _ = mg.mend_puzzle(copy.deepcopy(puzzle), listings, only=set(adds))
    bad = {lid for lid, (_, now, _) in trial.items() if stops_mid_clue(now, adds[lid])}
    done, left, rows = mg.mend_puzzle(puzzle, listings, only=set(adds) - bad)
    left.update({lid: "its filed last word's stop would stand mid-clue" for lid in bad})
    if done and write:
        json_merge.save_puzzle(path, puzzle)
        fetch_puzzle.write_shim(path, puzzle)
        mg.file_rows(rows)
    return done, left


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", help="write {path: {done, left}} here")
    args = ap.parse_args(argv)
    report = {}
    for p in args.paths:
        done, left = mend_file(p, args.write)
        if done or left:
            report[p] = {"done": done, "left": left}
    redo = mg.queued(report)
    status = 0
    if args.write and redo:
        import mend_run_on_clues
        import requeue_drift
        import shape_queue
        mend_run_on_clues.queue_clues(redo, shape_queue.TEXT_MENDED)
        status = requeue_drift.settle_after_mend([p for p in report if Path(p).stem in redo], redo)
    if args.report:
        Path(args.report).write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"{sum(1 for r in report.values() if r['done'])} puzzles {'mended' if args.write else 'mendable'}, "
          f"{sum(len(r['done']) for r in report.values())} clues, {sum(len(r['left']) for r in report.values())} refused")
    return status


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
