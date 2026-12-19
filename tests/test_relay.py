"""RELAY: a clue held cut is laid again whole from the page's cached lines, where both readers print its lines alike. A pure test: the lines are
built here (a column of filler clues sets the page's pitch and indent; the target clues' lines are as RapidOCR's two readers printed them on
telegraph-9764 6 down and telegraph-9835 25 down, split over two lines), no OCR, no page."""
import _path  # puts tools/ on sys.path
import importlib.util
from pathlib import Path

import file_archive_org_puzzles as fa

RIGHT = 1000


def column(clues, glued=None):
    """One reader's window: [(right edge, lines)] with `clues` [(number, first line variants [(text, x1)], last line variants)] a clue each 84 px
    down, each first line at x 100 and its last line at x 130, under a block of eight filler clues that give the page its pitch (and its column's right edge, x 440)."""
    lines, y = [], 10
    for n in range(20, 28):
        lines += [(100, y, 440, y + 20, f"{n} Some filler words in a row"), (130, y + 21, 300, y + 41, "more filler words (5)")]
        y += 84
    for number, firsts, lasts in clues:
        for text, x1 in firsts:
            lines.append((100, y, x1, y + 20, f"{number} {text}"))
        for text, x1 in lasts:
            lines.append((130, y + 21, x1, y + 41, text))
        y += 84
    if glued:
        lines.append((100, y, 700, y + 20, glued))
    return [(RIGHT, lines)]


def lay(readers, number, text, cells):
    return fa.relaid_text(readers, number, fa._squeeze(text)[:8], cells)


def test_laid():
    # 9764 6 down: the first line cut short in one window, the count's bracket full-width in the other reader's
    ch = column([(6, [("A miss the", 220), ("A miss the toreador may well", 420)], [("score abull with\uff088)", 330)])])
    en = column([(6, [("A miss the toreador may well", 420)], [("score a bull with (8)", 330)])])
    held = "A miss the toreador score a bull with"
    assert lay([ch, en], 6, held, 8) == "A miss the toreador may well score a bull with"
    assert fa._holds_words("A miss the toreador may well score a bull with", held)
    # 9835 25 down: a hyphen-free two-line clue; the count is the light's (4), not (5)
    ch = column([(25, [("Moral lacking the larger", 380)], [("number of speech (4)", 330)])])
    en = column([(25, [("Moral lacking the larger", 380)], [("number of speech (4)", 331)])])
    assert lay([ch, en], 25, "Moral lacking the of speech", 4) == "Moral lacking the larger number of speech"
    assert lay([ch, en], 25, "Moral lacking the of speech", 5) is None, "the printed count is not the light's"
    # the readers print the line's last word differently and neither is a known word: not settled
    one = column([(25, [("Moral lacking the larger", 380)], [("number of spaech (4)", 330)])])
    two = column([(25, [("Moral lacking the larger", 380)], [("number of spxech (4)", 330)])])
    assert lay([one, two], 25, "Moral lacking the of speech", 4) is None


def test_glued():
    # a first line that runs past the column's right margin (the next print's words glued on) is no line of the clue
    glued = "7 Tenders from the hundred Club. 2.00 p.m. Tony Brandon. missing from"
    ch = column([(6, [("A miss the toreador may well", 420)], [("score a bull with (8)", 330)])], glued=glued)
    assert lay([ch, ch], 7, "Tenders from the hundred Club missing from", 7) is None


def test_beside_the_column():
    # the print beside the column on a clue's row (a prize heading, a radio listing, the next column's clue) is no part of the clue, whether
    # the reader boxed it apart from the clue's line or glued to it; the column's edge is where the page's own full lines end
    held = "Tenders from the club"
    apart = [(100, 0, 420, 20, "9 Tenders from the hundred"), (600, 0, 700, 20, "2.00 p.m. Tony Brandon.")]
    glued = [(100, 0, 700, 20, "9 Tenders from the hundred 2.00 p.m. Tony Brandon.")]
    for first in (apart, glued):
        cols = []
        for _ in range(2):
            (right, lines), = column([(6, [("A miss the toreador may well", 420)], [("score a bull with (8)", 330)])])
            y = max(ln[1] for ln in lines) + 84
            lines += [(a, y + b, c, y + d, t) for a, b, c, d, t in first] + [(130, y + 21, 250, y + 41, "club (7)")]
            cols.append([(right, lines)])
        want = "Tenders from the hundred club" if first is apart else None
        assert lay(cols, 9, held, 7) == want, (first, lay(cols, 9, held, 7))
    assert fa._column_edge(cols[0], 100, 30, 18) == 440
    # a ragged column (no three lines end alike) has no edge
    ragged = [(1000, [(100, 10 + 30 * i, 200 + 17 * i, 30 + 30 * i, f"{i + 1} words here") for i in range(10)])]
    assert fa._column_edge(ragged, 100, 30, 18) is None


def test_repeats():
    # a printed "&" stays, and a word laid again beside the fused or split form of itself is no word the clue lost
    assert fa._tidy("Many love tea & coffee") == "Many love tea & coffee"
    assert fa._repeats("Many love tea a coffee", "Many love tea & coffee")
    assert fa._repeats("A Across with a cross: it's charming", "Across with a cross: it's charming")
    assert fa._repeats("Stands around one one type of rock", "Stands around one type of rock")
    assert fa._repeats("Composer-a a Frenchman with skill", "Composer-a Frenchman with skill")
    assert fa._repeats("A famous painter depicts a small bird and a a Scot", "A famous painter depicts small bird and a Scot")
    assert not fa._repeats("Hold up that black stuff trimmed with red.", "Hold up that black stuff trimmed")
    assert not fa._repeats("Ship's officer advises how to succeed on board", "Ship's officer advises how succeed on board")
    assert not fa._repeats("Many love tea & coffee", "Many love tea & coffee")


def test_checks():
    # held words stand in order; a short known word the laid clue lacks is a loss, the tail of a word the held clue broke is not
    assert fa._holds_words("The cup-bearer, a flying type maybe", "The cup-bearer, a flying be")
    assert not fa._holds_words("Introduction work of Chopin", "Introduction to work of Chopin")
    # a slip both readers share is no word: the held spelling goes back; a laid word that is a word is not replaced, and the clue is not laid
    assert fa._held_spelling("Held a quarreis in Wales", "Held a quarrels") == "Held a quarrels in Wales"
    assert not fa._held_conflicts("Held a quarreis in Wales", "Held a quarrels")
    assert fa._held_spelling("Unnecessary pointers of top of Snowdon", "Unnecessary pointers on top Snowdon") == "Unnecessary pointers of top of Snowdon"
    assert fa._held_conflicts("Unnecessary pointers of top of Snowdon", "Unnecessary pointers on top Snowdon")
    assert fa._held_spelling("Natural tendency in one's character to sing.", "Natural tendency in one's sing.") == "Natural tendency in one's character to sing."
    assert not fa._held_conflicts("Natural tendency in one's character to sing.", "Natural tendency in one's sing.")
    assert fa._held_conflicts("Natural tendency in one's character to sing.", "Natural tendency in one's song.")
    # a figure alone, "rn" read as "m", a place and a winner's name under the puzzle are refused; a clue's name ("15 across") is not
    assert fa._relay_doubt("Something 8 mathematician rarely reckons on", "Something mathematician reckons on")
    assert not fa._relay_doubt("Treated with 15 across, possibly", "Treated with")
    assert fa._relay_doubt("Italian composer tumed up", "Italian composer up")
    assert fa._relay_doubt("Jobs useful to men in retirement. Northampton: Mrs. M. Mellows,", "Jobs useful to men in retirement.")
    assert fa._tidy('Like a black sheep in # pen? "') == "Like a black sheep in a pen?"


def test_reason():
    spec = importlib.util.spec_from_file_location("relay_reason", Path(__file__).resolve().parent.parent / "tools/reasons/20261231_2359_relay.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    fa.specific_fix_reason = lambda r: None
    listed = sorted(mod.ids())
    assert listed and "telegraph-9764" in listed, listed[:5]
    verdict = {"id": "telegraph-9764", "wrote": True, "complete": False, "cutClues": ["6-down"]}
    row = {"edition": "GaleTelegraph1957UKEnglish/1957-04-06", "inputs": "x", "readAt": "2026-12-15T17:00:00+00:00", "verdicts": [verdict]}
    assert mod.due(row), "a listed page held for a cut clue, read before the stamp"
    assert not mod.due({**row, "readAt": "2999-01-01T00:00:00+00:00"}), "read after the stamp"
    assert not mod.due({**row, "verdicts": [{**verdict, "cutClues": []}]}), "no cut clue"
    assert not mod.due({**row, "verdicts": [{**verdict, "id": "telegraph-1"}]}), "not a listed page"


if __name__ == "__main__":
    test_laid()
    test_glued()
    test_beside_the_column()
    test_repeats()
    test_checks()
    test_reason()
    print("ok")
