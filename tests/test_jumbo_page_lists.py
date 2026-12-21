"""PAGE_LISTS of tools/gale_jumbo_read.py: the cryptic's and the Concise's lists are told apart on the whole page's own words by geometry
(no heading, no stop after a clue number), and no light is laid with the Concise's clue or count (plain script, made-up word boxes in the
print of timesjumbo-964, -989 and -991, no OCR, no VLM)."""
import inspect
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj

LH, CHAR = 40, 20


def column(x, y, clues, width=22):
    """The word boxes of a printed column: numbers set to one right edge at `x`, each clue's lines hanging beside them."""
    out = []
    for number, clue in clues:
        lines, line = [], []
        for word in clue.split():
            if line and len(" ".join([*line, word])) > width:
                lines.append(line)
                line = []
            line.append(word)
        lines.append(line)
        out.append((x - CHAR * len(str(number)), y, x, y + LH, str(number)))
        for words in lines:
            at = x + CHAR
            for word in words:
                out.append((at, y, at + CHAR * len(word), y + LH, word))
                at += CHAR * (len(word) + 1)
            y += LH + 10
    return out


CRYPTIC = [
    (21, "Detectives probing group split up (7)"),
    (23, "Large organ's featuring in visceral composer's work (9,7)"),
    (27, "Animal \u2014 rub it around in lard (5,3)"),
    (31, "Turner, whose exhibition may have a twist? (7)"),
    (34, "Counting process reveals mountaineer lost (11)"),
    (36, "Try it out to reserve seat number, manually recorded (11)"),
    (38, "Flat sausage ending in pan, big, sliced at each end (10)"),
]
CONCISE = [
    (21, "Church perfume (7)"),
    (23, "Play by Tennessee Williams (3,2,1,3,3,4)"),
    (27, "Anita \u2014, novelist (4,4)"),
    (28, "Impudent talk (8)"),
    (31, "Hunter changed into a stag (7)"),
    (34, "Influencing each other (11)"),
    (36, "Section of a government department (11)"),
]
lists = gj.page_lists(column(100, 100, CRYPTIC) + column(900, 1200, CONCISE), LH)
assert [[n for n, _, _ in run] for run in lists[0]] == [[n for n, _ in CRYPTIC]], lists[0]
assert [[n for n, _, _ in run] for run in lists[1]] == [[n for n, _ in CONCISE]], lists[1]
assert lists[0][0][1] == (23, "Large organ's featuring in visceral composer's work", "9,7"), lists[0][0][1]

# two lists one under the other in a column are parted where the clue numbers restart
low = [(n - 20, clue) for n, clue in CRYPTIC]
both = gj.page_lists(column(100, 100, CRYPTIC + low), LH)
assert [run[0][0] for run in both[0]] == [21, 1] and both[1] == [], both
# a page of one puzzle has no Concise list, so nothing on it is foreign
alone = gj.page_lists(column(100, 100, CRYPTIC) + column(900, 100, CRYPTIC), LH)
assert alone[1] == [] and gj.page_foreign({"28-down": ("Impudent talk", "8", None)}, alone) == {}

# --- the refusal: the Concise's clue under the light's number comes off, in either direction; the cryptic's own stays
LENGTHS = {"21-down": 7, "23-down": 16, "27-down": 8, "28-down": 8, "34-down": 11, "36-across": 11}
laid = {
    "21-down": ("Detectives probing group split up", None, None),
    "27-down": ("Animal rub it around in lard", "5-3", None),  # the dash lost: still the cryptic's clue
    "28-down": ("Impudent talk", "8", None),  # the cryptic's 28 is not read on the page at all
    "34-down": ("Influencing each other", "11", None),
    "36-across": ("Section of a government department", None, None),
}
assert sorted(gj.page_foreign(laid, lists)) == ["28-down", "34-down", "36-across"], gj.page_foreign(laid, lists)

# --- the counts: the light's own line gives a lost one, and one that is the Concise's clue's
GRID = gj.fa.ocr_clues.GridCount
composer = "Large organ's featuring in visceral composer's work"
for was, now in ((None, "9,7"), (GRID(16), "9,7"), ("3,2,1,3,3,4", "9,7"), ("10,6", "9,7"), ("9-7", "9-7")):
    got, changed, shared = gj.page_counted({"23-down": (composer, was, None)}, LENGTHS, lists)
    assert got["23-down"] == (composer, now, None) and bool(changed) == (was != now) and not shared, (was, got, changed)
# another mark between the same pieces, a linked light and a count that does not fill the light are left
assert gj.page_counted({"27-down": laid["27-down"]}, LENGTHS, lists)[1] == {}
assert gj.page_counted({"23-down": (composer, None, ["23-down", "24-down"])}, LENGTHS, lists)[1] == {}
assert gj.page_counted({"23-down": (composer, None, None)}, {"23-down": 9}, lists)[1] == {}
# the Concise's parted count where the cryptic's own line is not read may be the cryptic's too: left, and named
got, changed, shared = gj.page_counted({"27-down": ("A clue no reader of the page read", "4,4", None)}, LENGTHS, lists)
assert not changed and shared == ["27-down"] and got["27-down"][1] == "4,4"

# --- the words: a dash given twice is one, a lost one is the line's, and words lost off the end are its too
for lid, was, now in (("27-down", "Animal \u2014\u2014' rub it around in lard", "Animal \u2014 rub it around in lard"),
                      ("27-down", "Animal rub it around in lard", "Animal \u2014 rub it around in lard"),
                      ("34-down", "Counting process reveals", "Counting process reveals mountaineer lost"),
                      ("31-down", "Turner, whose exhibition may have a twist?", "Turner, whose exhibition may have a twist?")):
    got, changed = gj.page_worded({lid: (was, None, None)}, {"27-down": 8, "31-down": 7, "34-down": 11}, lists)
    assert got[lid] == (now, None, None) and changed == ({lid: was} if was != now else {}), (was, got)
# a linked light's clue and one whose line's count does not fill the light take no words
assert gj.page_worded({"34-down": ("Counting process reveals", None, ["34-down", "1-across"])}, {"34-down": 11}, lists)[1] == {}
assert gj.page_worded({"34-down": ("Counting process reveals", None, None)}, {"34-down": 9}, lists)[1] == {}

# --- the entry form's label beside a line is not the clue's (1034's 43 down)
form = column(1000, 100, CRYPTIC) + [(1440, 116, 1580, 156, "Address")]
assert not any("Address" in clue for run in gj.page_lists(form, LH)[0] for _, clue, _ in run)

# --- the cryptic's last clues standing over the Concise's in one column, its 1 unread, are the cryptic's (974's 53-56 across)
LAST = [(51, "Ultimately, limits age favours in old city council (7)"), (53, "Evidently cold winter abroad, having blocked pipe (9)"),
        (54, "More old paintings passed over (5)")]
under = [c for c in CONCISE if c[0] != 1]
got = gj.page_lists(column(1000, 100, CRYPTIC) + column(2600, 100, LAST + under), LH)
assert not gj.page_foreign({"54-across": ("More old paintings passed over", "5", None)}, got)
assert gj.page_foreign({"28-down": ("Impudent talk", "8", None)}, got)

# --- the VLM's reply holding the Concise's clue alone lays nothing (964's 28 32 34 down)
texts = {"vlm": "28 Impudent talk (8)", "page": "Impudent talk"}
assert gj.vlm_laid(texts, {}, {"28-down": gj.UNLAID}, LENGTHS, {}, lists) == ({}, {"28-down": gj.UNLAID})
texts = {"vlm": "34 Influencing each other (11)\n34 Counting process reveals mountaineer lost (11)",
         "page": "Influencing each other Counting process reveals mountaineer lost"}
assert gj.vlm_laid(texts, {}, {"34-down": gj.UNLAID}, LENGTHS, {}, lists)[0] == {
    "34-down": ("Counting process reveals mountaineer lost", "11", None)}
# nor one of the reply's own run of Concise clues, with no list read off the page
short = "\n".join(f"{n} Short one here (8)" for n in range(20, 33))
assert gj.vlm_laid({"vlm": short, "page": "Short one here"}, {}, {"28-down": gj.UNLAID}, LENGTHS, {})[0] == {}

# --- the title the OCR reads "times?" is the Concise's (999)
assert gj.CONCISE_TITLE.match("times?") and gj.CONCISE_TITLE.match("times2") and not gj.CONCISE_TITLE.match("times")
# --- read_one_page holds what every stage laid against the page's lists, last of all
src = inspect.getsource(gj.read_one_page)
assert src.rindex("page_foreign(laid, lists)") > src.index("vlm_mended("), "the check must follow the last stage that lays a clue"
assert 'verdict["pageLists"] = PAGE_LISTS' in src
print("ok")
