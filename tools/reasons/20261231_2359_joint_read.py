"""JOINT_READ (trove_solution_ocr.swapped_read, enum_clashes, light_enums; read_framed): a solution grid read short because an accepted
crossing is a misread that holds a light's own word out.
Cause (12-15, 60 short FT grids sampled of 796, 48 replayable on cached words; 60 more of the Times, Telegraph and Independent): a light
the recogniser read whole as a listed word was left blank because an accepted crossing disagreed with it in one cell, the crossing's word
being the misread: FLANLESS accepted for FLAWLESS (24-across WAXEN blank), ALLTHERINGS for ALLTHEKINGS (4-down KINDLES blank),
PALLOUT for FALLOUT (an Independent, the filed word itself wrong). The accepted word was one of the first rules' (a whole read the
dictionary and the cells let through, no rival tried), and corroborated_light, which does look for rivals, never saw it again.
Rule (every paper, no year or paper gate, no new threshold): when corroborated_reads takes no more lights, a light it refused is tried with
each one crossing taken off the grid in turn: that crossing is read again by corroborated_light on the letters of every other crossing
and the sure cells (the recogniser read it whole as the word, a listed or enumerated word, the cell classifier agreeing where a cell
is open, and no other such word fitting), and where it returns another word than the accepted one, the light is read by the same rule
on it. Both words pass the two-reader rule as every corroborated word does; an accepted word corroborated_light itself returns is
never replaced; if two crossings would each do it, or none, nothing changes. The swap is kept in the reading's stats ("swapped":
{light: [old, new]}) for the held-file check. A clue whose count spans lights (group) has no count of one light's own (light_enums),
and a light whose count's figures do not add to its cells (enum_clashes) is taken by no rule, so a word of the wrong length stands
for no crossing's letter.
Replay on cached recogniser words and kept probabilities, the same tree with the rules off and on: 48 FT + 60 Times/Telegraph/
Independent short grids: 3 puzzles whole (ftcryptic-1679, 4270, independent-3701), 3 words swapped, each right by its clue (KINGS,
FLAWLESS, FALLOUT "outcome of nuclear tests could make you have a disagreement"), no light lost, no other word changed.
Keys: read_solution's code moved (solution_key raw f5294915f7ff3922, solved's 92a92c4ae5fa46c1), pinned to the keys they stood at
(432a5818529a9b11, 38e723ed4569aa42): no row is due by key; scan keys unchanged.
Due (12-15, chosen by replay, not by rule): only the puzzles listed in tools/data/joint_read_ids.tsv, the ones whose short solution grid,
replayed on its cached recogniser words and kept probabilities with these rules on, swaps a light or accepts a light the filed puzzle
holds blank (2,147 short grids of every paper replayed; broad rereads of all of them would have made about 3 puzzles whole in 100).
A row read before the stamp, whose verdict is for a listed puzzle with a linked solution grid, filed with answers still blank (filed_state),
no specific fix due, whose kept reading has no "joint" mark. solved() reads such a kept reading again once (joint_stale)."""
from pathlib import Path

from fix_reasons import Reason

TEXT = "solution grid read short of a light blocked by a misread accepted crossing, read again with that crossing swapped for the word the same rule gives"
REREAD = "2026-12-15T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def ids():
    """The listed puzzle ids (tools/data/joint_read_ids.tsv: id, host, what the replay found)."""
    global _IDS
    if _IDS is None:
        path = Path(__file__).resolve().parent.parent / "data" / "joint_read_ids.tsv"
        try:
            _IDS = {line.split("\t")[0] for line in path.read_text().splitlines()[1:] if line.strip()}
        except OSError:
            _IDS = set()
    return _IDS


_IDS = None


def due(row):
    import edition_commit
    import file_archive_org_puzzles as fa
    if not row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    paper = fa.paper_of(row.get("edition", ""))
    full = edition_commit.full_row(row) or row
    for r in (row, full):
        for v in r.get("verdicts") or ():
            s = v.get("solution")
            if not v.get("solutionFrom") or v.get("id") not in ids() or v.get("refused") or not isinstance(s, dict):
                continue
            name = str(v["solutionFrom"]).split(" leaf ")[0]
            filed = fa.filed_state(fa.filing_series(paper), v.get("number"))
            if filed is not None and not filed[0] and not fa.specific_fix_reason(row) \
                    and fa.joint_scope(name, v.get("number")):
                return True
    return False


REASON = Reason(TEXT, rank=1, unfiled_first=True, newest_landed=True, solution_fix=True, kept=True, due=due)
