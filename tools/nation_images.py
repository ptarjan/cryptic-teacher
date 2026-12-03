#!/usr/bin/env python3
"""The Nation's own pictures of its grids: the blank grid every page prints
(wp-content/uploads/YYYY/MM/grid<N>.jpg, 3198 on) and the filled solution
grid the next page prints beside the setters' notes (s<N>.jpg, from 3524
"solution<N>.jpg" alone, which is then the only key).

The blank grid is read by pixels, no model: the grid's outer lines are found
as the columns and rows that are mostly dark, the cells are cut evenly
between them, and a cell is a block when its middle is dark. A reading
counts only if its numbering is the clue list's, light for light (number,
direction, length; a linked light's length free but its group's total
held), so a misread cell is a refused grid, never a wrong one. It replaces
the search wherever the page prints a grid: 3505 and 3507 ran the search out
of budget, and an asymmetric grid (3348, 3442, 3481) the search never builds.

The solution grid is read by the VLM (tools/vlm_reader.py), row by row, and
is held to the grid it must fill: same blocks, one letter per white cell. An
answer comes from it only where the whole reading agrees with the pixels.
While the VLM is down the read is skipped (VlmDown), and the puzzle stays due
(memory: cryptic-defer-scans-when-vlm-down).

    python3 tools/nation_images.py grid 3505      # print the read grid
    python3 tools/nation_images.py solution 3524  # print the read letters
"""
import io
import re
import sys

import fetch_nation as fn
import http_fetch
import reconstruct_grid as rg

IMAGES = fn.DIR / "images"
UPLOAD = r"https?://[^\"' ]*?/wp-content/uploads/\d{4}/\d{2}/"
# The blank grid: "grid3505.jpg". The solution: "s3504.jpg", "Solution-3523.jpg",
# "solution3525.jpg", and 3527's page names 3526's "solution3536.jpg".
GRID_IMG = re.compile(UPLOAD + r"grid(\d+)\.(?:jpg|png)", re.I)
SOLUTION_IMG = re.compile(UPLOAD + r"(?:s|solution-?)(\d+)\.(?:jpg|png)", re.I)
# The pages reprinting Lewis's puzzles (Crossword Classic #1-25, and 3176, 653
# and others under their original number) print their grid as the page's one
# upload named by a timestamp ("1225388684-large2.jpg"). Any page's such upload
# is tried as the grid: a photo is refused by blocks() and fits() as a misread
# grid is, never filed.
CLASSIC_IMG = re.compile(UPLOAD + r"\d{9,10}-large2?\.(?:jpg|png)", re.I)
# 260's page (1948) prints its grid as "crossword-260-blank4.jpg" beside
# "crossword-260-solution2.jpg": tried only when the page has none of the
# others.
BLANK_IMG = re.compile(UPLOAD + r"crossword-\d+-blank\d*\.(?:jpg|png)", re.I)
DARK = 110          # a grey level below this is ink
LINE = 200          # below this is drawn on (a thin ruled line greys out in a JPEG)
BLOCK = 0.75        # a cell whose middle is this dark is a block; a letter's ink is far less


class VlmDown(Exception):
    """The solution read needs the VLM and it did not answer."""


def image_url(page, kind):
    """The page's blank grid ("grid") or the solution it prints ("solution",
    the previous puzzle's), full size, or None."""
    pattern = GRID_IMG if kind == "grid" else SOLUTION_IMG
    m = pattern.search(page)
    if m is None and kind == "grid":
        m = CLASSIC_IMG.search(page) or BLANK_IMG.search(page)
    return m.group(0) if m else None


def fetch(url):
    """The image's bytes, cached under downloads.NATION/images."""
    path = IMAGES / url.rsplit("/", 1)[1]
    if not path.is_file():
        # Old pages link http://www.thenation.com/..., which now ends the TLS
        # handshake with "EOF occurred in violation of protocol" (1588).
        url = re.sub(r"^http://", "https://", url)
        data = http_fetch.polite_bytes(url)
        IMAGES.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    return path.read_bytes()


def _gray(data):
    from PIL import Image
    img = Image.open(io.BytesIO(data)).convert("L")
    return img, img.load()


def _lines(px, w, h, horizontal, lo=0, hi=None):
    """Indices (rows if `horizontal`, else columns) at least 60% dark over
    [lo, hi) of the other axis: the grid's ruled lines and block runs."""
    hi = hi if hi is not None else (w if horizontal else h)
    span = hi - lo
    out = []
    for i in range(h if horizontal else w):
        dark = sum(1 for j in range(lo, hi)
                   if (px[j, i] if horizontal else px[i, j]) < LINE)
        if dark >= 0.6 * span:
            out.append(i)
    return out


def frame(data):
    """(left, top, right, bottom) of the grid in the image: the outermost
    mostly-dark columns, then the outermost mostly-dark rows between them.
    A solution picture's notes beside the grid are text, never 60% ink."""
    img, px = _gray(data)
    w, h = img.size
    cols = _lines(px, w, h, horizontal=False)
    if len(cols) < 2:
        return None
    left, right = cols[0], cols[-1]
    rows = _lines(px, w, h, horizontal=True, lo=left, hi=right + 1)
    if len(rows) < 2:
        return None
    return left, rows[0], right, rows[-1]


def blocks(data, size):
    """The grid as rows of "." and "#", read as `size` x `size` cells, or None."""
    box = frame(data)
    if box is None:
        return None
    img, px = _gray(data)
    left, top, right, bottom = box
    cw, ch = (right - left) / size, (bottom - top) / size
    if min(cw, ch) < 6:
        return None
    out = []
    for y in range(size):
        row = ""
        for x in range(size):
            # The middle half of the cell, clear of the lines and of the
            # clue number in its corner.
            # A filled grid's bold letter can ink the middle as dark as a
            # block, so a corner no letter reaches must be dark too: the
            # lower-right, or the upper-left (s3524's last column is cut off
            # at the picture's edge). A white cell's middle is never dark, so
            # a blank grid's clue number in that corner cannot make a block.
            ink = lambda xs, ys: _ink(px, left, top, cw, ch, x, y, xs, ys)
            dark = min(ink((0.3, 0.75), (0.35, 0.75)),
                       max(ink((0.78, 0.9), (0.8, 0.9)), ink((0.1, 0.22), (0.1, 0.22))))
            row += "#" if dark >= BLOCK else "."
        out.append(row)
    return tuple(out)


BAR = 5             # a bar is this many dark pixels across its line (5-11 over the Nation pictures); a thin rule is 1-4


def bars(data, cols, rows):
    """The barred grid as `rows` strings of `cols` cells in puzzle.schema.json's
    `bars` form ("r" a bar to the cell's right, "b" below, "+" both, "." none),
    or None. Each edge between two cells is sampled along its middle 80% and
    the dark pixels counted across the line: 5-11 for a bar, 1-4 for the thin
    rule between cells (tools/fetch_nation.py BARRED_GRIDS, read the same way
    by hand off 3450's picture, is what the reading was checked against)."""
    box = frame(data)
    if box is None:
        return None
    img, px = _gray(data)
    left, top, right, bottom = box
    cw, ch = (right - left) / cols, (bottom - top) / rows
    if min(cw, ch) < 12:
        return None

    def thick(x0, y0, horizontal):
        run = 0
        for k in range(-8, 9):
            dark = 0
            for s in range(10, 91, 2):
                x = int(x0 + (cw * s / 100 if horizontal else k))
                y = int(y0 + (k if horizontal else ch * s / 100))
                dark += px[min(x, img.size[0] - 1), min(y, img.size[1] - 1)] < 150
            run += dark > 0.5 * 41
        return run
    out = []
    for y in range(rows):
        row = ""
        for x in range(cols):
            r = x + 1 < cols and thick(left + (x + 1) * cw, top + y * ch, False) >= BAR
            b = y + 1 < rows and thick(left + x * cw, top + (y + 1) * ch, True) >= BAR
            row += "+" if r and b else "r" if r else "b" if b else "."
        out.append(row)
    return tuple(out)


def printed_bars(page, across, down, counts_are_answers=False):
    """(bars, None) from the page's blank grid picture read as a barred grid
    that numbers exactly as the clue list does (every light's number and, where
    the list prints one, its length), or (None, why not). The picture's size
    is the one of cols x rows, 5 to 20 each, whose cells come out near square
    and whose numbering is the list's: a misread bar is a refused grid. With
    `counts_are_answers` (fetch_nation.COUNTS_ARE_ANSWERS) a reading that
    numbers as the list, whatever the counts, is taken once none fits them."""
    url = image_url(page, "grid")
    if url is None:
        return None, "the page prints no grid picture"
    try:
        data = fetch(url)
    except OSError as e:
        return None, f"grid picture not fetched: {e}"
    box = frame(data)
    if box is None:
        return None, "no grid frame in the picture"
    left, top, right, bottom = box
    for strict in (True, False) if counts_are_answers else (True,):
        for cols in range(5, 21):
            for rows in range(5, 21):
                ratio = ((right - left) / cols) / ((bottom - top) / rows)
                if not 0.85 < ratio < 1.18:
                    continue
                got = bars(data, cols, rows)
                if got is None:
                    continue
                ac, dn = fn.barred_lights(got)
                if all(sorted(lg[0] for lg in lights) == sorted(found)
                       and (not strict or all(lg[1] in (None, found[lg[0]][2])
                                              or lg[2].startswith("linked") for lg in lights))
                       for lights, found in ((across, ac), (down, dn))):
                    return got, None
    return None, "no barred reading of the picture numbers as the clue list"


def _ink(px, left, top, cw, ch, x, y, xs, ys):
    """The dark share of cell (x, y)'s part xs x ys (fractions of the cell)."""
    x0, x1 = int(left + (x + xs[0]) * cw), int(left + (x + xs[1]) * cw)
    y0, y1 = int(top + (y + ys[0]) * ch), int(top + (y + ys[1]) * ch)
    cells = [px[i, j] for i in range(x0, max(x1, x0 + 1)) for j in range(y0, max(y1, y0 + 1))]
    return sum(1 for v in cells if v < DARK) / len(cells)


def fits(grid, across, down, groups):
    """Does `grid` number exactly as the clue list does? Every light's number
    and direction, its length where the list prints one, and each linked
    group's total."""
    got = {(n, d): length for n, d, length in rg.lights_from_grid(grid)}
    want = [(lg[0], d, lg[1]) for d, ls in (("across", across), ("down", down)) for lg in ls]
    if len(got) != len(want):
        return False
    for n, d, length in want:
        if (n, d) not in got or (length is not None and got[(n, d)] != length):
            return False
    lights = {"across": across, "down": down}
    for members, total in groups or ():
        if sum(got[(lights[d][i][0], d)] for d, i in members) != total:
            return False
    return True


# A picture whose numbering is the clue list's, light for light, but which
# disagrees with this many printed counts or fewer is the page misprinting the
# counts, not a misread: a misread block shifts the numbering, which fits()
# and misprints() both refuse. Crossword Classic 24 prints (6-9) over
# CROSS-REFERENCE's 14 cells, (6) over CUBES and (6) over SAILS.
MAX_MISPRINTS = 3


# A picture that is not half-turn symmetric is the paper's own asymmetric grid
# (3348, 3352, 3481 number exactly) or a misread; it is trusted only when it
# numbers exactly and disagrees with this many printed counts or fewer (3442:
# 12-across 7 against 8 cells, 22-across 8 against 7; 3529: 10-across 6
# against 3).
MAX_ASYMMETRIC_MISPRINTS = 2


def misprints(grid, across, down, groups, recorded=()):
    """[(number, direction, printed, cells)] where `grid` numbers exactly as
    the clue list does except for printed counts: at most MAX_MISPRINTS of
    them when it is half-turn symmetric, MAX_ASYMMETRIC_MISPRINTS when not;
    else None. A count with a fetch_puzzle.PRINTED_COUNT_WRONG row (`recorded`,
    {(number, direction)}) is a finding already made and is not counted:
    Crossword Classic 14 prints five wrong. [] is a strict fit."""
    symmetric = [row[::-1] for row in grid[::-1]] == list(grid)
    got = {(n, d): length for n, d, length in rg.lights_from_grid(grid)}
    want = [(lg[0], d, lg[1]) for d, ls in (("across", across), ("down", down)) for lg in ls]
    if len(got) != len(want) or any((n, d) not in got for n, d, _ in want):
        return None
    lights = {"across": across, "down": down}
    for members, total in groups or ():
        if sum(got[(lights[d][i][0], d)] for d, i in members) != total:
            return None
    # A linked light's length is not printed: read_page fills it from the
    # mirror light a symmetric grid would give, which an asymmetric picture
    # (3529's 10-across) overrules; the group's total is held above and again
    # when the answer's words are laid out.
    free = {(lg[0], d) for d, ls in (("across", across), ("down", down)) for lg in ls
            if lg[2].startswith("linked")}
    wrong = [(n, d, length, got[(n, d)]) for n, d, length in want
             if length is not None and got[(n, d)] != length and (n, d) not in free]
    new = [w for w in wrong if (w[0], w[1]) not in recorded]
    cap = MAX_MISPRINTS if symmetric else MAX_ASYMMETRIC_MISPRINTS
    return wrong if len(new) <= cap else None


def numbers_as(grid, across, down):
    """Does `grid` number exactly as the clue list does, every light's number
    and direction, whatever the printed counts and groups say of lengths? For
    the pages whose counts are the themed answers', not the grid's
    (fetch_nation.COUNTS_ARE_ANSWERS)."""
    free = lambda lights: [[lg[0], None, *lg[2:]] for lg in lights]
    return fits(grid, free(across), free(down), None)


def printed_grid(page, across, down, groups, misprinted=None, counts_are_answers=False):
    """(grid, None) from the page's blank grid picture, or (None, why not).
    Given a list as `misprinted`, a picture that misprints() accepts is taken
    too, the printed counts it overrules appended to the list. With
    `counts_are_answers` the picture is held to the numbering alone: its
    lights' lengths are the grid's, and the counts stay as printed."""
    url = image_url(page, "grid")
    if url is None:
        return None, "the page prints no grid picture"
    try:
        data = fetch(url)
    except OSError as e:
        return None, f"grid picture not fetched: {e}"
    for size in fn.SIZES:
        grid = blocks(data, size)
        if grid is not None and fits(grid, across, down, groups):
            return grid, None
    if counts_are_answers:
        for size in fn.SIZES:
            grid = blocks(data, size)
            if grid is not None and numbers_as(grid, across, down):
                return grid, None
    if misprinted is not None:
        number = fn.meta(page)["number"]
        recorded = {(int(k[1].split("-")[0]), k[1].split("-")[1])
                    for k in fn.PRINTED_COUNT_WRONG if k[0] == f"nation-{number}"}
        for size in fn.SIZES:
            grid = blocks(data, size)
            wrong = misprints(grid, across, down, groups, recorded) if grid is not None else None
            if wrong is not None:
                misprinted.extend(wrong)
                return grid, None
    return None, "the grid picture does not number as the clue list"


ROWS_PROMPT = """This is a filled-in {size}x{size} crossword grid. Transcribe it row by row, top to bottom: one line per row, exactly {size} characters each, a capital letter for each white square and # for each black square. Output only the {size} lines."""


def solution_letters(number, grid):
    """{(y, x): letter} for Nation `number`'s solution picture, held to
    `grid`, or (None, why). Raises VlmDown when the model does not answer.
    Two reads: the grid, and the grid with its cells laid out column by
    column (each cell pasted upright, so a column reads as a row). Each read
    line counts only where its letter runs are the grid line's white runs;
    a cell read in both must agree."""
    import vlm_reader
    path = fn.PAGES / f"puzzle-no-{number + 1}.html"
    if not path.is_file():
        return None, "the next page, which prints the solution, is not held"
    url = image_url(path.read_text(), "solution")
    if url is None:
        return None, "the next page prints no solution picture"
    data = fetch(url)
    size = len(grid)
    seen = blocks(data, size)
    if seen is None or seen != tuple(grid):
        return None, "the solution picture's blocks are not the grid's"
    if not vlm_reader.wanted():
        raise VlmDown("the VLM is down")
    prompt = ROWS_PROMPT.format(size=size)
    try:
        by_row = vlm_reader.ask(_cells(data, size, False), prompt, max_tokens=800)
        by_col = vlm_reader.ask(_cells(data, size, True), prompt, max_tokens=800)
    except RuntimeError as e:
        raise VlmDown(str(e)) from e
    columns = ["".join(row[x] for row in grid) for x in range(size)]
    rows = read_lines(by_row, grid)
    cols = read_lines(by_col, columns)
    out, disputed = dict(rows), set()
    for (x, y), ch in cols.items():
        if out.get((y, x), ch) != ch:
            disputed.add((y, x))   # the two reads differ: neither is kept
        out[(y, x)] = ch
    for cell in disputed:
        del out[cell]
    if not out:
        return None, "no line of either read is the grid's"
    return out, None


def _cells(data, size, transpose):
    """The picture's grid redrawn cell by cell, column by column when
    `transpose` (cell (x, y) drawn at (y, x)), every letter upright."""
    from PIL import Image
    img, _ = _gray(data)
    left, top, right, bottom = frame(data)
    cw, ch = (right - left) / size, (bottom - top) / size
    w, h = int(round(cw)), int(round(ch))
    out = Image.new("L", (w * size, h * size), 255)
    for y in range(size):
        for x in range(size):
            box = (int(left + x * cw), int(top + y * ch), int(left + x * cw) + w, int(top + y * ch) + h)
            at = (y * w, x * h) if transpose else (x * w, y * h)
            out.paste(img.crop(box), at)
    return out


def read_lines(reply, lines):
    """{(i, j): letter} for square j of line i, from the model's lines, kept
    only for a line whose letter runs (split at any number of blocks: the
    model writes "###" as "#" and drops a trailing one) are, in count and
    length, that line's white runs in `lines`."""
    got = [re.sub(r"[^A-Z#.]", "", line.upper()) for line in reply.splitlines()]
    got = [g for g in got if g]
    out = {}
    if len(got) != len(lines):
        return out
    for i, (text, want) in enumerate(zip(got, lines)):
        runs = [m for m in re.finditer(r"[^#]+", want)]
        letters = [r for r in re.split(r"[#.]+", text) if r]
        if [len(r) for r in letters] != [m.end() - m.start() for m in runs]:
            continue
        for m, word in zip(runs, letters):
            for k, c in enumerate(word):
                out[(i, m.start() + k)] = c
    return out


def key_from_letters(letters, grid, across, down):
    """nation_key's key ({(direction, index): (letters, note)}) from a read
    solution grid: every light whose squares all read, in clue-list order."""
    cells = rg.light_cells(grid)
    key = {}
    for d, lights in (("across", across), ("down", down)):
        for i, lg in enumerate(lights):
            run = cells.get((lg[0], d))
            if run and all(c in letters for c in run):
                key[(d, i)] = ("".join(letters[c] for c in run), "")
    return key


def main(argv):
    if len(argv) != 2 or argv[0] not in ("grid", "solution"):
        raise SystemExit(__doc__)
    n = int(argv[1])
    page = (fn.PAGES / f"puzzle-no-{n}.html").read_text()
    read, why = fn.read_page(page, fn.original_dates())
    if read is None:
        raise SystemExit(why)
    _, _, across, down, groups = read
    grid, why = printed_grid(page, across, down, groups)
    if grid is None:
        raise SystemExit(why)
    if argv[0] == "grid":
        print("\n".join(grid))
        return
    letters, why = solution_letters(n, grid)
    if letters is None:
        raise SystemExit(why)
    print("\n".join("".join(letters.get((y, x), "#") for x in range(len(grid)))
                    for y in range(len(grid))))


if __name__ == "__main__":
    main(sys.argv[1:])
