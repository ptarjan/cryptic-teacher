"""What the burn's re-plan reads off each puzzle file, one stored row a file.

    rows = plan_rows.rows(paths)         # [{"facts": ..., "indicators": ...}], in the order of `paths`
    said = plan_rows.indicators(paths)   # their "indicators" alone

The re-plan asks two questions of the whole corpus: which puzzles /showcase/ would pick
(showcase.corpus_facts) and which indicators an annotation already links
(indicator_cover.linked_pairs). Both read the same ~110k files, so one map reads each file
once for both, and rows made for the first question answer the second.

The re-plan has minutes, shared with its other work, and a cold corpus does not fit in them, so
the rows are kept off everything that moves daily (tests/test_plan_rows.py holds the list):
  - the raw file is read, not its view, whose code is the whole hint evaluator;
  - an indicator is kept as its type and its phrase's words, and looked up in the lexicon by the
    caller: indicators.json carries clue counts that every blog-facts run rewrites;
  - whether a blog found a nina in the puzzle is in its row's deps (row_cache.VERDICTS).
A re-plan that runs out of time keeps the rows it made (tools/row_cache.py), and the next goes on
from them.
"""
import indicator_cover
import puzzle_paths
import puzzle_tags
import showcase
from fetch_puzzle import read_puzzle_file


def plan_row(path):
    puz = read_puzzle_file(path)
    return {"facts": showcase.printed_facts(puz), "indicators": indicator_cover.phrases(puz)}


def plan_row_deps(path, row):
    """What plan_row() read besides the file: whether a blog found a nina in the puzzle."""
    return row["facts"]["id"] in puzzle_tags.blogged_ninas()


def rows(paths):
    import row_cache
    got = row_cache.cached_map("plan_rows", plan_row, paths, deps=plan_row_deps)
    _indicators().update((p, r["indicators"]) for p, r in zip(paths, got))
    return got


def _indicators():
    """{path: its row's indicators} of the rows this plan has read, while it holds the corpus as it
    listed it (puzzle_paths.hold_snapshot); a dict nobody keeps otherwise. The indicators alone: the
    facts of 105k puzzles are hundreds of megabytes."""
    return puzzle_paths.snapshot("plan_rows indicators", dict)


def indicators(paths):
    """Each path's "indicators", in the order of `paths`. A row a plan has read already is not read
    again: 86 MB off a busy disk was a minute of a re-plan's ten (12-23)."""
    said = _indicators()
    rest = [p for p in paths if p not in said]
    more = dict(zip(rest, (r["indicators"] for r in rows(rest)))) if rest else {}
    return [said[p] if p in said else more[p] for p in paths]
