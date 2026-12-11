"""MODEL_PRINT: a puzzle whose answers a model solved (solutions.origin "model") is not finished while the paper's printed solution
has not been read for it: its answers are our guess. Its solution page is held (a verdict with solutionFrom, the page found), and the
read that gave the puzzle those answers never applied it (the file held every answer, so answers_only and decide's held-whole merge
left it alone). Read once, answers-only, behind all other work (fix_reasons `checks`, edition_queue.urgency_tier's last tier): a print
that agrees marks the lights printed and, when it covers them all, makes the file published; one that differs replaces our guess,
graded (fa.merge_answers, settle_printed); a partial print changes only the lights it read.
Due: a row with a verdict that has its solution page (solutionFrom, not refused) for a filed puzzle that is model-solved (fa.filed_model,
filed_state's own parse) and whose read does not record the check: an answers-only verdict, a full read after answers_only held the file
(answersTried), or a full read of the page after the model solve (printChecked, read_puzzle). A row whose last read was answers-only
(full_row's copy shows "answersOnlyAt") is read already. No date stamp: the row's own read says it. The solution page is the one the
verdict links; a puzzle whose solution is known only as a heading in a scan's solutions list is not covered (due() sees the row alone).
Defers to any older or registered reason due for the row. Outside read_solution and scan(): no solution or scan key moves."""
from fix_reasons import Reason

TEXT = "answers solved by a model, the printed solution read to check them"


def due(row):
    import file_archive_org_puzzles as fa
    if not row or row.get("answersOnlyAt") or not row.get("verdicts"):
        return False
    for v in row["verdicts"]:
        s = v.get("solution")
        if (not v.get("id") or not v.get("solutionFrom") or not isinstance(s, dict) or s.get("refused")
                or v.get("refused") or v.get("pending") or v.get("wrongGrid")
                or v.get("answersOnly") or v.get("answersTried") or v.get("printChecked")):
            continue
        if fa.filed_model(v["id"].rsplit("-", 1)[0], v.get("number")):
            return not fa.deferring_reason(row)
    return False


REASON = Reason(TEXT, rank=2, solution_fix=True, kept=True, checks=True, due=due)
