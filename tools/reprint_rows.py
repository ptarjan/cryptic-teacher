#!/usr/bin/env python3
"""Move every table row keyed by a folded reprint's id onto its original's id (tools/fold_reprints.py, and
puzzle_write when a Guardian original is filed over its held Canberra reprint)."""
import functools
import json
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
#: The tree whose tables rekey() writes. Reassignable, as puzzle_paths.PUZZLE_DIR is: tools/push_fold.py folds in a scratch one.
ROOT = TOOLS.parent

#: Tables keyed by puzzle id, whose rows follow a folded id to its original,
#: rewritten by text (source_clue_wrong is re-keyed row by row: clue_rows).
REKEYED = ("tools/data/yt_solvers/cryptics_uncovered_moments.json",
           "tools/data/yt_solvers/cryptics_uncovered_unstick.json",
           "tools/data/yt_solvers/cryptics_uncovered_parse_check.json",
           "tools/data/yt_solvers/cryptics_uncovered_solve_times.json",
           "tools/blog_facts_gold.jsonl")


def rekeyer(pairs):
    """The text substitution that renames {reprint id: original id}: an id is
    a whole string ("globeandmail-3334") or leads one
    ("globeandmail-3334 2-down MOSS", "canberra-750213/11-across")."""
    import re
    pattern = re.compile(r'"(%s)(?=[" /])' % "|".join(map(re.escape, pairs)))
    return lambda text: pattern.sub(lambda m: f'"{pairs[m.group(1)]}', text)


def rekey(pairs):
    """Move every table row keyed by a folded id onto its original's id:
    {reprint id: original id}."""
    if not pairs:
        return
    import validate_annotations as va
    import discard_clue_rows
    import sharded_table
    # Worked out before any table is written: a clash stops the re-key with every table as it was.
    clue_before = sharded_table.load("source_clue_wrong")
    clue_after, clashes = clue_rows(pairs, functools.cache(discard_clue_rows.shown_texts), clue_before)
    if clashes:
        raise SystemExit(f"rekey would put two rows on one clue: {'; '.join(clashes)}")
    root = ROOT
    sub = rekeyer(pairs)
    for name in REKEYED:
        path = root / name
        path.write_text(sub(path.read_text(encoding="utf-8")), encoding="utf-8")
    from json_merge import dump_lines
    sharded_table.update("source_clue_wrong", sharded_table.changes(clue_before, clue_after))
    import puzzle_rows
    import puzzle_paths
    # Every other per-puzzle table: a row left on the folded id names no file.
    for old, new in pairs.items():
        moving = {name: {k for k in puzzle_rows.load_table(name, root) if puzzle_rows.key_id(k) == old} for name in COPYS_OWN}
        puzzle_rows.retire(old, new, root)
        for name, keys in moving.items():
            if keys:
                held = json.loads(puzzle_paths.find(new).read_text(encoding="utf-8"))
                rows = puzzle_rows.load_table(name, root)
                puzzle_rows.update_table(name, rows, COPYS_OWN[name](rows, {new + k[len(old):] for k in keys}, held), root)
    ninas = root / "tools" / "data" / "ninas.json"
    held = ninas.read_text(encoding="utf-8")
    if (text := sub(held)) != held:
        ninas.write_text(dump_lines(json.loads(text)), encoding="utf-8")
    backlog_path = root / va.BACKLOG_PATH.relative_to(TOOLS.parent)
    held = backlog_path.read_text(encoding="utf-8")
    if (text := sub(held)) != held:   # else left as it is laid out
        backlog_path.write_text(json.dumps(
            {k: v if k == "_why" else dict(sorted(v.items(), key=va._sort_key))
             for k, v in json.loads(text).items()}, indent=1) + "\n")
    import blog_store
    held = blog_store.files()
    moved = {}
    for old, new in pairs.items():
        if old in held:
            moved[new] = blog_store.read(held[old])
            held[old].unlink()
    for new, row in moved.items():
        target = puzzle_paths.find(new)
        if target is None:
            sys.exit(f"fold_reprints: no puzzle file for {new}, which blog facts moved to")
        blog_store.put(blog_store.sidecar_of(target), blog_store.encode(row))


def clue_rows(pairs, texts, rows):
    """(source_clue_wrong `rows` with each folded id's moved onto its original's, [what clashes]). `pairs` is
    {reprint id: original id}, `texts(oid)` the original's {entry id: clue text}. A moved row whose printed clue
    the original does not show is dropped: it corrected the folded copy's own scan. A moved row saying what the
    original's own row says (the same words) is dropped for that row. One saying otherwise on the same light is
    a clash: it is named, and nothing may be written."""
    import validate_committed  # lazy, with puzzle_io's clue_words: the tables' own rules
    from puzzle_io import clue_words
    sub = rekeyer(pairs)
    out = {k: v for k, v in rows.items() if k.split("/", 1)[0] not in pairs}
    clashes = []
    for key, row in rows.items():
        if key.split("/", 1)[0] not in pairs:
            continue
        new, row = json.loads(sub(json.dumps([key, row])))
        pid, eid = new.split("/", 1)
        shown = texts(pid)
        if eid not in shown or validate_committed.clue_row_disk_problems(shown[eid], *row):
            continue
        if new not in out:
            out[new] = row
        elif clue_words(out[new][1]) != clue_words(row[1]):
            clashes.append(f"{key} corrects it to {row[1]!r}, {new} to {out[new][1]!r}")
    return out, clashes


def clash(rid, oid, original):
    """Why folding `rid` into `original` (the puzzle as it will be written) cannot re-key the tables, or None.
    Asked before anything is written."""
    import sharded_table
    from groups import entry_id
    texts = {entry_id(e): e["clue"].get("text") or "" for e in original["entries"]}
    _, clashes = clue_rows({rid: oid}, lambda pid: texts, sharded_table.load("source_clue_wrong"))
    return f"two source_clue_wrong rows on one clue: {'; '.join(clashes)}" if clashes else None


def true_answers(rows, moved, held):
    """The source_answer_wrong `rows` less the `moved` keys whose corrected answer is not the one the original
    `held` stores: the row corrected the folded copy's own key."""
    stored = {f"{e['number']}-{e['direction']}": e.get("solution") for e in held["entries"]}
    return {k: row for k, row in rows.items() if k not in moved or stored.get(k.split("/", 1)[1]) == row[1]}


def true_counts(rows, moved, held):
    """The printed_count_wrong `rows` less the `moved` keys whose misprinted count is not the one the original
    `held` prints: the misprint was the folded copy's own."""
    from groups import entry_id, off_grid
    printed = {entry_id(e): e["clue"].get("enumeration") for e in held["entries"]}
    printed.update({eid: line["clue"].get("enumeration") for eid, line in off_grid(held)})
    return {k: row for k, row in rows.items()
            if k not in moved or (eid := k.split("/", 1)[1]) in printed and printed[eid] == row[0]}


#: Tables whose rows describe one paper's own page: a folded copy's row follows it only where the original's file says the same.
COPYS_OWN = {"source_answer_wrong": true_answers, "printed_count_wrong": true_counts}
