#!/usr/bin/env python3
"""What a failed cold solve should be told, and why a run that wrote no fill
stopped. The code half of the room rule "validator failures are redone inside
the burn": tools/puzzle_worker.sh (worker_apply, worker_mendable) calls these.

    solve_feedback.py why-no-fill LOG
        the ledger reason for a run that ended without writing its fill, always
        starting "run wrote no fill:" with the cause read from the run's output.
        A cause that is ours or the network's (timeout, quota, lockout) matches
        failed_inputs.TRANSIENT, so `failed_inputs.py record` refuses it.
    solve_feedback.py mend ID FILL VERDICT
        the note to resume the solve with when the applier refused FILL for a
        grid the answers do not make (tools/clues_only.py derive_grid): which
        clue lacks an answer, which answers are the wrong length, which crossings
        disagree. Nothing printed when this is not that refusal.

A clue-list solve (clues-only puzzle: {"across": [...], "down": [...]}, one
answer per clue in order) is the only fill these name clues for.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

GRID_REFUSAL = re.compile(r"no single grid holds these answers|the answers fit no single grid|fill no way of the printed grid")
LAST_WORDS = 160


def _letters(answer):
    if isinstance(answer, dict):
        answer = answer.get("answer")
    return re.sub(r"[^A-Za-z]", "", answer or "").upper()


def _clue_text(light):
    clue = light.get("clue")
    text = clue.get("text") if isinstance(clue, dict) else clue
    enum = clue.get("enumeration") if isinstance(clue, dict) else None
    return f"{text} ({enum})" if enum else str(text)


def _label(direction, index):
    return f"{direction} clue {index + 1}"


def why_no_fill(log_text):
    """The ledger reason for a run whose output is `log_text` and that wrote no fill."""
    text = (log_text or "").strip()
    head = "run wrote no fill: "
    if not text:
        return head + "run timed out or was killed, the CLI printed nothing"
    import failed_inputs
    hit = failed_inputs.TRANSIENT.search(text[-4000:])
    if hit:
        return head + f"{hit.group(0)} (transient, the run did not get to solve)"
    if "Reached max turns" in text:
        return head + "ran out of turns (--max-turns) before writing it"
    if "output token maximum" in text:
        return head + "hit the output token ceiling before writing it"
    if re.search(r"can(?:'|no)t (?:help|assist|continue)|unable to (?:help|assist|comply)|usage polic", text[-1500:], re.I):
        return head + "the model refused: " + _last_line(text)
    return head + "the run ended its turn with the fill never written; its last words: " + _last_line(text)


def _last_line(text):
    lines = [ln.strip(" -*") for ln in text.splitlines() if ln.strip()]
    return (lines[-1] if lines else "")[:LAST_WORDS]


def _count_feedback(record, fill, direction):
    """Lines for a direction whose answer count is not its clue count: which
    clue has no answer, found by walking both lists until a length disagrees."""
    lights = record["clues"][direction]
    given = fill.get(direction) or []
    n, m = len(lights), len(given)
    out = [f"{direction}: you gave {m} answers for {n} clues."]
    if m < n:
        at = next((i for i in range(m) if len(_letters(given[i])) != _length(lights[i])), m)
        out.append(f"Reading both lists in order, they first part at {_label(direction, at)}: "
                   f"{_clue_text(lights[at])}. "
                   + (f"Your answer {at + 1} there is {_letters(given[at])} ({len(_letters(given[at]))} letters), "
                      "so you most likely left that clue out and shifted every answer after it up one. "
                      if at < m else "Every answer you gave fits its clue, so the clues missing answers are the last ones. ")
                   + f"Give every clue its own answer, in clue order ({n - m} more needed), "
                   "adding \"guess\": true to one you are unsure of.")
    else:
        out.append(f"You gave {m - n} too many: check for a clue answered twice or an answer split in two.")
    return out


def _length(light):
    """A light's letter count: its own, else its enumeration's digits summed."""
    if light.get("length"):
        return light["length"]
    clue = light.get("clue")
    enum = clue.get("enumeration") if isinstance(clue, dict) else None
    return sum(int(n) for n in re.findall(r"\d+", enum or ""))


def _length_problems(record, fill):
    out = []
    for direction in ("across", "down"):
        for i, (light, ans) in enumerate(zip(record["clues"][direction], fill.get(direction) or [])):
            want, got = _length(light), len(_letters(ans))
            # A light holding no length of its own leads a linked answer: its
            # count is the whole answer's, shared with the "See" lights.
            shared = not light.get("length")
            if want and (got > want if shared else got != want):
                out.append(f"{_label(direction, i)}: {_clue_text(light)} wants "
                           f"{'at most ' if shared else ''}{want} letters, "
                           f"you gave {_letters(ans)} ({got})")
    return out


def _clashes(record, fill, search=None):
    """(lines, found) for the crossings that disagree when the answers go in the
    grid the clue lengths alone give: the one on file that prints them
    (tools/known_grids.py), else the one a search finds; found False when lengths alone name no
    one grid (several fit, or none), so no crossing can be named."""
    import known_grids
    import reconstruct_grid
    spec = []
    for direction in ("across", "down"):
        given = fill.get(direction) or []
        for i, light in enumerate(record["clues"][direction]):
            # As derive_grid: a linked light's length is its answer's part.
            part = len(_letters(given[i])) if i < len(given) else 0
            spec.append((None, direction, light.get("length") or part or None))
    dims = record["dimensions"]
    known = known_grids.matches([n for _, d, n in spec if d == "across"], [n for _, d, n in spec if d == "down"],
                                dims["cols"], dims["rows"])
    grid = known[0] if len(known) == 1 else reconstruct_grid.unique_grid(
        spec, cols=dims["cols"], rows=dims["rows"], search=search)[0]
    if grid is None:
        return [], False
    cells = reconstruct_grid.light_cells(grid)
    order = {d: sorted(n for (n, dd) in cells if dd == d) for d in ("across", "down")}
    at = {}   # (y, x) -> [(label, number, letter position, letter)]
    for direction in ("across", "down"):
        for i, number in enumerate(order[direction]):
            word = _letters((fill.get(direction) or [None] * (i + 1))[i])
            for k, cell in enumerate(cells[(number, direction)]):
                if k < len(word):
                    at.setdefault(cell, []).append((_label(direction, i), word, k, word[k]))
    bad = {}
    lines = []
    for cell, hits in sorted(at.items()):
        if len({h[3] for h in hits}) > 1:
            (la, wa, ka, xa), (lb, wb, kb, xb) = hits[0], hits[1]
            lines.append(f"{la} ({wa}) letter {ka + 1} is {xa} but {lb} ({wb}) letter {kb + 1} is {xb}")
            for h in hits:
                bad[h[0]] = bad.get(h[0], 0) + 1
    worst = sorted(bad.items(), key=lambda kv: -kv[1])
    if worst and len(worst) > 1:
        lines.append("Most involved: " + ", ".join(f"{k} ({v})" for k, v in worst[:5]))
    return lines, True


def _guesses(record, fill):
    """Labels of the answers the solver itself marked "guess": the likeliest
    wrong ones when the lengths alone name no grid to read crossings off (a
    leave-one-out search proved too slow and too often out of budget)."""
    out = []
    for direction in ("across", "down"):
        for i, ans in enumerate(fill.get(direction) or []):
            if isinstance(ans, dict) and ans.get("guess"):
                out.append(f"{_label(direction, i)} ({_letters(ans)})")
    return out


def mend(pid, fill_path, verdict_path, search=None):
    """The note to resume the solve with, or "" when the verdict is not a refusal
    of the grid these answers would make."""
    verdict = Path(verdict_path).read_text(errors="replace")
    if not GRID_REFUSAL.search(verdict):
        return ""
    import clues_only
    record = clues_only.read(pid)
    try:
        fill = json.loads(Path(fill_path).read_text())
    except (OSError, ValueError):
        return ""
    if not record and "fill no way of the printed grid" in verdict:
        # A filed grid whose lights the answers cannot fill (tools/jigsaw_fit.py
        # fit_grid): its own account names what has no light or no answer.
        line = next(ln.strip() for ln in verdict.splitlines() if "fill no way" in ln)
        return (f"The check refused your fill in {fill_path}: {line}\n"
                "Redo the answers it names (a wrong length, or a count that does not match the grid's lights), "
                "write the whole fill again, and run "
                f"python3 tools/apply_solution.py {pid} --fill {fill_path} --check-only until it passes. "
                f"Then carry on as tools/solve_prompt.md says and run python3 tools/annotate_check.py {pid} until it reports clean. Do not commit.")
    if not record or not isinstance(fill, dict) or record.get("cluesUnplaced"):
        return ""
    lines = []
    for direction in ("across", "down"):
        if len(fill.get(direction) or []) != len(record["clues"][direction]):
            lines += _count_feedback(record, fill, direction)
    if not lines:
        lines = _length_problems(record, fill)
        if lines:
            lines.insert(0, "These answers are the wrong length for their clues:")
        else:
            clash, found = _clashes(record, fill, search)
            guesses = _guesses(record, fill)
            if not clash and guesses:
                lines = ["Every answer is the right length, but they cannot all cross in one grid, "
                         "and the clash cannot be pinned to a crossing. Your own guesses are the "
                         "likeliest wrong ones: " + "; ".join(guesses[:10]) + "."]
            elif clash:
                lines = ["Every answer is the right length, but these crossings disagree "
                         "(a letter two answers share is different in each), so at least "
                         "one answer of each pair is wrong:"] + clash[:14]
            else:
                why = verdict.strip().splitlines()[-1].strip()
                lines = [f"Every answer is the right length, and the applier still says: {why}. "
                         "Its grid search cannot name the clash, so re-solve the answers "
                         "you are least sure of against their crossings."]
    return ("The check refused your fill in " + str(fill_path) + " because no single grid holds "
            "its answers:\n" + "\n".join(lines) + "\n"
            "Fix exactly these, keeping every answer you are sure of, and write the whole fill again "
            "({\"across\": [...], \"down\": [...]}, one answer per clue in clue order). Then run "
            f"python3 tools/apply_solution.py {pid} --fill {fill_path} --check-only until it passes. "
            "Then carry on as tools/solve_prompt.md says: apply the fill, make the copy you annotate, "
            f"finish the annotation, and run python3 tools/annotate_check.py {pid} until it reports clean. "
            "Do not commit.")


def main(argv):
    if len(argv) == 3 and argv[1] == "why-no-fill":
        try:
            text = Path(argv[2]).read_text(errors="replace")
        except OSError:
            text = ""
        print(why_no_fill(text))
        return 0
    if len(argv) == 5 and argv[1] == "mend":
        # The search on the lengths alone often spends its whole budget, ~30 s of processor time: on the
        # desktop when one answers, here when not, as the applier's own (clues_only.derive_grid).
        import ocr_remote
        print(mend(argv[2], argv[3], argv[4], search=ocr_remote.reconstruct))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main(sys.argv))
