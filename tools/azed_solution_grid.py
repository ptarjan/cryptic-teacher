#!/usr/bin/env python3
"""Answer an Azed the Observer's own later page keys: the solution grid it prints a few weeks on.

    python3 tools/azed_solution_grid.py read N [N ...]    # print the grid read for each, file nothing
    python3 tools/azed_solution_grid.py file N [N ...]    # write the answers of each unsolved puzzle held
    python3 tools/azed_solution_grid.py all               # every held Azed with no answers (all-dry: write none)

Every Observer printable copy (tools/andlit_azed.py caches them) carries a box "AZED n Solution & notes" with the
solution grid of puzzle n, three weeks back from 2009 (No 1927 is keyed on No 1930's page, No 2480 on No 2483's) and
set as real text. The letters are read with their positions, gathered into the puzzle's columns and rows, and every
light of the held puzzle is spelled off them. Free, published, and the paper's own key: no model, no blog.

A puzzle is only answered when the grid read has the puzzle's own dimensions, every cell a letter, and every
crossing agreeing (apply_solution.check_fill). The answers are the ones entered, so a special whose clues
mislead (Spoonerisms, mutilated answers) is keyed as the paper printed it.
"""
import io
import pdf_matrix
from pathlib import Path
import logging
import re
import statistics
import sys

import andlit_azed as aa
import apply_solution
import downloads
import provenance
from fetch_puzzle import puzzle_path
from puzzle_write import write_puzzle_file
from puzzle_io import read_puzzle_file
from groups import OFF_GRID, entry_id, line_lights, off_grid

TOOL = "tools/azed_solution_grid.py"
PUZZLES = Path(__file__).resolve().parent.parent / "puzzles" / "azed"
#: Weeks later than a puzzle that its solution can be printed (2009-20: 3; the heading names it, so a few are tried).
LAGS = (3, 2, 4, 1, 5, 6)
HEADING = re.compile(r"(?i)AZED\s+(?:No\.?\s*)?(\d{1,2}),?(\d{3})\s+sol")
#: Letters of the box are bold single capitals; a grid cell holds one.
CELL = re.compile(r"^[A-Z]$")


def page_items(data):
    """[(x, y, text)] of every string the first page shows, in upright page coordinates (y up)."""
    import pypdf
    logging.getLogger("pypdf").setLevel(logging.CRITICAL)
    data = aa.upright(data)
    page = pypdf.PdfReader(io.BytesIO(data)).pages[0]
    items = []

    def visit(text, cm, tm, _font, _size):
        if text and text.strip():
            m = pdf_matrix.mul(list(tm), list(cm))
            items.append((m[4], m[5], text))

    page.extract_text(visitor_text=visit)
    return items


def cell_pitch(xs):
    """The width of a grid cell: the commonest gap (to the pixel) between letters set one to a string."""
    xs = [c[0] for c in clusters(xs, 3.5)] if xs else []
    gaps = [round(b - a) for a, b in zip(xs, xs[1:]) if b - a > 6]
    return float(min(gaps)) if gaps else 15.0


def grid_rows(ys, rows):
    """The rows (y clusters, top first) of the grid itself: the run of rows `rows` long, each the commonest gap below the last. Other
    letters on the page (the prize rules' capitals, a heading) stand apart or at another spacing; with no run of
    that length every row is returned and the caller refuses the count."""
    mids = [sum(g) / len(g) for g in ys]
    gaps = [a - b for a, b in zip(mids, mids[1:])]
    if not gaps:
        return ys
    unit = statistics.median(gaps)      # not the least: two headings a point apart make a gap of their own
    runs, cur = [], [0]
    for i, gap in enumerate(gaps):
        if unit / 1.3 <= gap <= unit * 1.3:
            cur.append(i + 1)
        else:
            runs.append(cur)
            cur = [i + 1]
    runs.append(cur)
    fit = [r for r in runs if len(r) == rows]
    return [ys[i] for i in fit[0]] if len(fit) == 1 else ys


def clusters(values, gap):
    """Sorted values grouped into runs closer than `gap`: [[v, ...], ...]."""
    out = []
    for v in sorted(values):
        if out and v - out[-1][-1] <= gap:
            out[-1].append(v)
        else:
            out.append([v])
    return out


def heading_at(items, number):
    """(x, y) where the page heads puzzle `number`'s solution box, else None. The heading's strings are read together
    along their line: later copies set "Azed No. 2,628" and "solution & notes" apart. One string can hold the
    page's own title before it."""
    for x, y, t in items:
        line = " ".join(u.strip() for v, w, u in sorted(items) if abs(w - y) <= 1.5 and v >= x)
        found = [*HEADING.finditer(t), HEADING.match(line)]
        if any(m and int(m.group(1) + m.group(2)) == number for m in found):
            return x, y
    return None


def solution_letters(data, number, cols, rows):
    """([row strings top to bottom], why): the letters of puzzle `number`'s solution grid on this page."""
    items = page_items(data)
    head = heading_at(items, number)
    if not head:
        return None, "the page does not print this solution"
    _hx, hy = head
    near = [(x, y, t) for x, y, t in items if y < hy and hy - y < 260 and re.fullmatch(r"[A-Z ]+\n?", t)]
    lines = clusters([y for _x, y, _t in near], 3.5)
    # A row of the grid holds a letter a column; a lone capital of the notes set between two of its rows is no row.
    lines = [g for g in lines if sum(len(re.findall("[A-Z]", t)) for _x, y, t in near if g[0] <= y <= g[-1]) >= cols / 2]
    ys = grid_rows(sorted(lines, key=lambda g: -g[0]), rows)
    if len(ys) != rows:
        return None, f"{len(ys)} letter rows, the grid has {rows}"
    near = [(x, y, t) for x, y, t in near if any(abs(y - sum(g) / len(g)) <= 3.5 for g in ys)]
    alone = [x for x, _y, t in near if len(t.strip()) == 1]
    pitch = cell_pitch(alone)
    # Letters alone in both edge columns give the pitch to the fraction, which a string of nine cells needs (2674's row 6).
    if cols > 1 and alone and abs((across := (max(alone) - min(alone)) / (cols - 1)) - pitch) < 1.5:
        pitch = across
    cells = []
    for x, y, t in near:
        t = t.rstrip("\n")
        # a string is consecutive cells, one letter each, a space between (a run of spaces skips cells)
        k = 0
        for m in re.finditer(r"[A-Z]| +", t):
            if m.group() == " ":
                continue
            gap = len(re.search(r" *$", t[:m.start()]).group())
            k += max(gap - 1, 0) if k else 0
            cells.append((x + k * pitch, y, m.group()))
            k += 1
    xs = clusters([x for x, _y, _t in cells], 3.5)[:cols]
    if len(xs) != cols:
        return None, f"{len(xs)} letter columns, the grid has {cols}"
    cells = [c for c in cells if c[0] <= xs[-1][-1] + 3.5]
    grid = [[None] * cols for _ in range(rows)]
    for x, y, t in cells:
        c = min(range(cols), key=lambda i: abs(sum(xs[i]) / len(xs[i]) - x))
        r = min(range(rows), key=lambda i: abs(sum(ys[i]) / len(ys[i]) - y))
        if grid[r][c] is not None and grid[r][c] != t:
            return None, f"two letters in row {r + 1} column {c + 1}"
        grid[r][c] = t
    for r, row in enumerate(grid):
        if None in row:
            return None, f"row {r + 1} has a blank cell"
    return ["".join(row) for row in grid], ""


def find_copy(number, cols, rows):
    """(rows of letters, copy number, why): the first later page that prints this puzzle's grid."""
    why = "no later copy cached"
    for lag in LAGS:
        path = aa.cached(number + lag)
        if path is None or path.suffix != ".pdf":
            continue
        got, said = solution_letters(downloads.read_bytes(path), number, cols, rows)
        if got:
            return got, number + lag, ""
        if not said.startswith("the page does not"):
            why = said
    return None, None, why


def fill_of(puzzle, letters):
    """{entry id: word} spelled off the letter rows by each entry's position and length."""
    fill = {}
    for e in puzzle["entries"]:
        x, y = e["position"]["x"], e["position"]["y"]
        dx, dy = (1, 0) if e["direction"] == "across" else (0, 1)
        fill[entry_id(e)] = "".join(letters[y + dy * i][x + dx * i] for i in range(e["length"]))
    return fill


def name_lines(puzzle, fill):
    """A Right and Left (andlit_azed.right_and_left) prints each clue once for two lights of one number, so its lights name
    no line until they are solved: give each light its `clue.lines` by the number and way of its `label`, and `fill` each
    line's answers run together, in entry order. A puzzle whose lights have clues of their own, or name lines, is left."""
    way, at = None, {}
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        way = item.get("heading") or way
        if way and item.get("label") and "answers" in item:
            at[item["label"] + way[0]] = k
    for e in puzzle["entries"]:
        k = at.get((e.get("label") or "").split(" ")[0])
        if k and e["clue"].get("lines") == []:
            e["clue"]["lines"] = [k]
    for k, lights in line_lights(puzzle).items():
        fill[f"{k}-{OFF_GRID}"] = "".join(fill[entry_id(e)] for e in lights)


def answer(number, write=False, log=print):
    """Whether puzzle azed-`number`'s answers were found (and written when `write`); the reason when not
    is the last thing logged, and answer_why(number) names it."""
    ok, why = answer_why(number, write, log)
    return ok


def link_shared_clues(puzzle):
    """Make the multi-answer clues of a special linked answers (groups.py): a clue printed once for several lights
    (azed-2350's "mini-reviews" of three answers, enumeration 7,5,9) was filed on each light with its whole text and
    enumeration. The first light carries the clue and `group`, the others "See <leader>". Only where the lights
    sharing a clue, in number order, have exactly the lengths its enumeration counts (the rest are left, and
    the write gate says why). Returns the ids it linked."""
    by = {}
    for e in puzzle["entries"]:
        c = e.get("clue") or {}
        if c.get("enumeration") and "," in c["enumeration"] and not e.get("group"):
            by.setdefault((c.get("text"), c["enumeration"]), []).append(e)
    linked = []
    for (_text, enum), lights in by.items():
        if len(lights) < 2:
            continue
        counts = [int(v) for v in re.findall(r"\d+", enum)]
        order = sorted(lights, key=lambda e: (e["number"], e["direction"] != "across"))
        if [e["length"] for e in order] != counts:
            continue
        lead = order[0]
        lead["group"] = [entry_id(e) for e in order]
        for e in order[1:]:
            e["clue"] = {"text": f"See {lead['number']} {lead['direction']}"}
        linked.append(entry_id(lead))
    return linked


def answer_why(number, write=False, log=print):
    """(found, reason): see answer."""
    path = puzzle_path("azed", number)
    puzzle = read_puzzle_file(path)
    dims = puzzle["dimensions"]
    letters, copy, why = find_copy(number, dims["cols"], dims["rows"])
    if not letters:
        log(f"azed-{number}: {why}")
        return False, why
    link_shared_clues(puzzle)
    fill = fill_of(puzzle, letters)
    name_lines(puzzle, fill)
    _cells, crossings, bad = apply_solution.check_fill(puzzle, fill)
    bad += apply_solution.check_off_grid(puzzle, fill)
    if bad:
        why = f"{len(bad)} problems, first: {bad[0]}"
        log(f"azed-{number}: {why}")
        return False, why
    log(f"azed-{number}: keyed by the Observer's No {copy} page, {crossings} crossings agree")
    for r in letters:
        log("   " + r)
    if not write:
        return True, ""
    for e in puzzle["entries"]:
        e["solution"] = fill[entry_id(e)]
    for cid, item in off_grid(puzzle):
        item["solution"] = fill[cid]
    url = aa.urls().get(copy) or aa.ROUTER.format(copy)
    puzzle = provenance.with_solution_detail(puzzle, {
        "url": url,
        "check": (f"{len(puzzle['entries'])} entries, {crossings} crossings, 0 conflicts; read off the solution "
                  f"grid the Observer printed on its No {copy} page")})
    puzzle["solutions"]["origin"] = "published"
    try:
        write_puzzle_file(path, puzzle, generator=TOOL)
    except ValueError as e:     # puzzle_integrity's write gate: that puzzle's reason
        why = f"refused on write: {str(e)[:160]}"
        log(f"azed-{number}: {why}")
        return False, why
    return True, ""


def unsolved():
    """Numbers of the held Azed that carry no answer at all."""
    out = []
    for path in sorted(PUZZLES.glob("*/azed-*.json")):
        puzzle = read_puzzle_file(path)
        if not any((e.get("solution") or "").strip() for e in puzzle.get("entries") or []):
            out.append(int(puzzle["number"]))
    return sorted(out)


def answer_all(write=True, numbers=None, log=print):
    """({number: reason}, [numbers answered]) over every unanswered held Azed with a later copy cached."""
    left, done = {}, []
    for n in numbers or unsolved():
        if not any(aa.cached(n + lag) for lag in LAGS):
            left[n] = "no later copy cached"
            continue
        ok, why = answer_why(n, write, lambda *_a: None)
        if ok:
            done.append(n)
        else:
            left[n] = why
    return left, done


def main(argv):
    if len(argv) >= 2 and argv[1] in ("all", "all-dry"):
        left, done = answer_all(write=argv[1] == "all")
        print(f"{'answered' if argv[1] == 'all' else 'would answer'} {len(done)}: " + " ".join(map(str, done)))
        for n, why in sorted(left.items()):
            print(f"  azed-{n}: {why}")
        return 0
    if len(argv) < 3 or argv[1] not in ("read", "file"):
        print(__doc__)
        return 2
    done = [answer(int(n), write=argv[1] == "file") for n in argv[2:]]
    return 0 if all(done) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
