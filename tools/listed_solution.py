"""LISTED_SOLUTION: a solution printed as words, not as a grid. The wartime Daily Telegraph sets "Y'DAY'S SOLUTION. ACROSS: 1,
Pathos; 4, Psalms; ... DOWN: 1, Pushed; ..." in the column under the day's own grid, in type the whole-page reads drop, so no
heading was ever linked. The pure half: what the caption is, the list as file_archive_org_puzzles.list_runs takes it, and which
word two readers' readings of it give each light. The page half is fa.listed_solutions (the link) and fa.listed_answers."""
import re

#: The caption over the list, "Yesterday's solution" (or "Y'DAY'S", the Y torn or misread) run into its ACROSS. A named
#: weekday ("Saturday's solution") is not it: the letters before "day" are another word's.
CAPTION = re.compile(r"(?:(?<![a-z])y\W{0,2}|yester|(?<![a-z]))day\W{0,2}s?\W{0,3}s[o0][l1]ut[il1][o0]n\W{0,6}(?=acr[o0]ss)",
                     re.IGNORECASE)
#: The Quick crossword's own list, printed on after the cryptic's in the same strip.
QUICK = re.compile(r"quick\W{0,3}cr[o0]ss", re.IGNORECASE)
#: How far under a grid the list stands, in the grid's heights (the 1940-45 lists end under half of one).
DEPTH = 0.6
#: Pixels either side of the grid the column may start or end.
MARGIN = 20


def window(grid, size):
    """The strip (x0, y0, x1, y1) of a page of `size` under the grid box `grid`, the grid's width."""
    x0, y0, x1, y1 = grid
    return max(0, x0 - MARGIN), y1, min(size[0], x1 + MARGIN), min(size[1], y1 + int(DEPTH * (y1 - y0)))


def widened(box, size):
    """The strips a list under `box` (window's) is read in: the grid's width, and a quarter wider to the right, where the
    column is set past its grid and the narrow strip cuts every line's last words."""
    x0, y0, x1, y1 = box
    return [(x0, y0, x1, y1), (x0, y0, min(size[0], x1 + (x1 - x0) // 4), y1)]


def list_text(lines):
    """The list printed in `lines` (a window's printed lines, top to bottom) from its caption's ACROSS on, each item as
    list_runs reads one ("1 Pathos;"): a word divided at a line's end joined, the comma or stop after a number left out, a
    number 1 read as "I" or "l" restored. None where no caption heads a list."""
    text = "\n".join(lines)
    caption = CAPTION.search(text)
    if not caption:
        return None
    text = re.sub(r"(?<=[A-Za-z])-\s*\n\s*(?=[a-z])", "", text[caption.end():]).replace("\n", " ")
    quick = QUICK.search(text)
    text = text[:quick.start()] if quick else text
    text = re.sub(r"[:;|](?=\s*\d)", "; ", text)
    text = re.sub(r"(?<![\w'])[Il](?=\s*[,.]\s*[A-Z])", "1", text)
    return re.sub(r"(?<!\d)(\d{1,2})\s*[,.:]\s*(?=[A-Za-z])", r"\1 ", text)


def agreed(readings, is_word):
    """{light: word} of the {light: word} `readings`, one a reader: a light's word where every reader that read it reads the
    same, or where just one of its readings is a word (`is_word`(light, word)); a letter no crossing checks is then never one
    reader's slip."""
    out = {}
    for light in sorted({k for r in readings for k in r}):
        words = {r[light] for r in readings if light in r}
        if len(words) > 1 or sum(light in r for r in readings) < len(readings):
            words = {w for w in words if is_word(light, w)}
        if len(words) == 1:
            out[light] = words.pop()
    return out
