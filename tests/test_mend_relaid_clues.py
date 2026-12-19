import _path  # puts tools/ on sys.path
import mend_relaid_clues as m


def test_pure_addition():
    assert m.pure_addition("Hold up that black stuff trimmed", "Hold up that black stuff trimmed with red.")
    assert m.pure_addition("Tropical tree-I note one", "Tropical tree-I \u2014 I note one")  # a dash is no word, the added I is
    assert not m.pure_addition("Cut it", "Cut it"), "nothing added"
    assert not m.pure_addition("Tea & coffee", "Tea a coffee"), "a word of the filed clue changed"
    assert not m.pure_addition("More than half the flat is on one side", "More than half the flat is one one side")


def test_lacks_blank():
    assert m.lacks_blank('"Ye have taken away the key" of (Luke)')
    assert not m.lacks_blank('"Ye have taken away the key of \u2014" (Luke)')
    assert not m.lacks_blank("Hold up that black stuff trimmed (6)"), "no quotation"


def test_undoes_correction():
    row = ["Buildings on with southerly bias?", "Buildings with southerly bias?", "OCR misread"]
    assert m.undoes_correction("Buildings on with southerly bias?", row)
    assert not m.undoes_correction("New buildings with southerly bias?", row)
    assert not m.undoes_correction("Buildings on with southerly bias?", None), "never corrected"


def test_stray_tail():
    assert m.stray_tail("She's always back at 10!", "She's always back at 10! I")
    assert m.stray_tail("Fur felt design dug up from somewhere or other!", "Fur felt design dug up from somewhere or other! And")
    assert not m.stray_tail("Typical home in store for 4?", "Typical home in store for 4? down?")
    assert not m.stray_tail("Hold up that black stuff trimmed", "Hold up that black stuff trimmed with red")


for name, test in list(globals().items()):
    if name.startswith("test_"):
        test()
print("ok")
