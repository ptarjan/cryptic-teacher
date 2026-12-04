"""TELE_NO_ACROSS: the cryptic's heading row "No. N ACROSS" titles a page / opens its clue window; the reason is registered."""
import os
import sys
os.environ.setdefault("HOME", "/tmp")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
import file_archive_org_puzzles as fa


def word(x, y, text, w=100):
    return (x, y, x + w, y + 40, text)


# the row as the two readers print it: the column's text, then "No. 13,273", then ACROSS
row = [word(2318, 2979, "notably interrupted", 400), word(3089, 2964, "No. 13,273"), word(3267, 2964, "ACROSS", 155)]
assert fa.tele_numbered_heads([row]) == [(13273, (3267, 2964, 3422, 3004))]
# the number and ACROSS glued into one word
assert fa.tele_numbered_heads([[word(3667, 3688, "No. 13,189 ACROSS", 386)]]) == [(13189, (3667, 3688, 4053, 3728))]
# the Quick's own ACROSS prints no number; the solution heading no ACROSS
assert fa.tele_numbered_heads([[word(3109, 4077, "ACROSS")], [word(3684, 4748, "SOLUTION NO. 13,272")]]) == []
# a heading under a Quick caption is the Quick's
caption = [word(3106, 4005, "QUICK CROSSWORD", 300)]
assert fa.tele_numbered_heads([caption, [word(3089, 4100, "No. 13,273"), word(3267, 4100, "ACROSS")]], fa.quick_captions([caption])) == [], (
    "a 'No. N ACROSS' row under a Quick caption was taken as the cryptic's: fa.quick_captions must still find `caption` "
    "(its wording and width are what it matches); if it now wants a different caption, edit `caption` above to a real one")
# no edition dir: no title measured under a Quick, no window
assert not fa.tele_title_under_quick(None, {"box": (3073, 4248, 3203, 4297), "number": 13326})
assert fa.tele_numbered_hit(None, None, {"box": (3073, 4248, 3203, 4297), "number": 13326}) is None
import fix_reasons
reason = fix_reasons.registered()["20261229_2359_tele_no_across"]
assert not reason.due({"edition": "GaleTimes1971UKEnglish/1971-10-27", "inputs": "x"})
print("ok")
