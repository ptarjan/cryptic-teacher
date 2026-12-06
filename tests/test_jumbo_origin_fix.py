"""ORIGIN_FIX of tools/gale_jumbo_read.py on timesjumbo-798's lines (plain script, pure functions, no OCR): a clue is laid on a light only
if its printed line stands in a list of the cryptic's own set under the light's direction; the Concise's across lines numbered like
the cryptic's down lights (26 33 35 46) are the other lists', whatever their counts, and never replace a held clue."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import gale_jumbo_read as gj

CRYPTIC_DOWN = {
    25: "Government deceit securing husband's vote for monster (6)",
    26: "Welsh town game noted as heartless (8)",
    28: "Joint bank lone that's spelled wrong, with an e (5,4)",
    29: "Say what I should do with this pill, darling (6)",
    31: "Mull over here secret partner man's secured (5,8)",
    33: "One going on foot to spa town for somewhere to soak (7,4)",
    34: "Brilliant work getting our defector out (4,2,5)",
    35: "Fool caught by Ripper, a sad tale (4-6)",
    36: "The foreign aristocrat's group express frustration (3,3,5)",
    40: "Physician keeping daughter in West College (9)",
    41: "Dangerous animal, after a lines cut, off round city (8)",
    43: "Infer entering runs makes one slimmer (7)",
    45: "Piece for piano and cymbal, lad explained, not complete (7)",
    46: "Safety device unfinished observe I worry (7)",
    47: "Skip school? No time to run away (6)",
}
CONCISE_ACROSS = {
    1: "Carefully selected (4-6)",
    6: "Experience difficult times (3,1,3,2)",
    14: "Not deserved (5)",
    22: "Working in an orderly manner (8)",
    24: "Showing care and thought for the future (7)",
    26: "Long-running sci-fi series (4,4)",
    27: "Set fire to (6)",
    30: "French Jacobin leader, guillotined in 1794 (11)",
    32: "Crime and Punishment author; TV odyssey OK (anag.) (11)",
    33: "Coming out of sleep again (11)",
    35: "Rear molars (6,5)",
    37: "Cannabis cigarette (6)",
    38: "1066 battle (8)",
    39: "US upper house member (7)",
    42: "Cost when buying shares (3,5)",
    44: "God of the north wind (6)",
    46: "Tragic heroine of Irish myth (7)",
    48: "Brother to Romulus (5)",
}


def lines(table, x, y0):
    return [(y0 + i * 40, y0 + i * 40 + 30, x, x + 400, f"{n} {t}") for i, (n, t) in enumerate(sorted(table.items()))]


cryptic_down = lines(CRYPTIC_DOWN, 100, 3000)
cryptic_across = lines({n: "Black workers accept action on race (10)" for n in range(1, 30)}, 100, 0)
concise_across = lines(CONCISE_ACROSS, 1500, 0)
page_orig = [cryptic_across, cryptic_down + concise_across]
page_kept = [cryptic_across, cryptic_down]


class Gale:
    def page_words(self, img, key):
        return "words"



gale = Gale()
gale.page_columns = gj.cryptic_columns(lambda words: page_orig)
assert gale.page_columns.original(None) == page_orig
kept, foreign = gj.list_membership([("img", "key")], gale)
assert {n for n, *_ in kept["down"]} == set(CRYPTIC_DOWN), kept["down"]
assert set(foreign) == set(CONCISE_ACROSS), sorted(foreign)

laid = {
    "25-down": ("Government deceit securing husband's vote for monster", "6", None),
    "26-down": ("Long-running sci-fi series", "8", None),  # the Concise's across 26 (4,4): the count fits the light
    "33-down": ("Coming out of sleep again", "7,4", None),
    "35-down": ("Rear molars", None, None),  # (6,5) ran past the 10-letter light and its count was dropped
    "46-down": ("Tragic heroine of Irish myth", "7", None),
    "47-down": ("Skip school? No time to run away", "6", None),
    "9-down": ("A spelling the OCR made of a line it lost", "8", None),
}
bad, origin, unproven = gj.foreign_lights(laid, kept, foreign)
assert sorted(bad) == ["26-down", "33-down", "35-down", "46-down"], bad
assert sorted(origin) == ["25-down", "47-down"] and origin["25-down"].startswith("down 1/1 x100"), origin
assert unproven == ["9-down"], unproven

# the held merge: a reread clue with no member line never replaces a held one
def puzzle(texts):
    return {"entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": 8, "clue": {"text": t}}
                        for k, t in texts.items()]}

held = puzzle({"26-down": "Something continuing to exist from an earlier period"})
reread = puzzle({"26-down": "Long-running sci-fi series"})
assert gj.held_mended(held, reread, unproven=("26-down",)) == {}
before = gj.held_replaced({"entries": list(held["entries"])}, reread, ("26-down",))
assert before == {}, before

# a held clue that opens with a line of the page's other list is replaced alone, by a proven clue; without that evidence one apart stays
other = {"26": [gj.line_norm("26 Long-running sci-fi series (4,4)")[:gj.OTHER_LINE_CUT]]}
held = puzzle({"26-down": "Long-running sci-fi series", "27-down": "Anything in the held file's own words"})
reread = puzzle({"26-down": "Welsh town game noted as heartless", "27-down": "Anything at all different from the held one here"})
assert gj.held_replaced({"entries": [dict(e) for e in held["entries"]]}, reread) == {}
assert gj.held_replaced({"entries": [dict(e) for e in held["entries"]]}, reread, ("26-down",), other) == {}
got = gj.held_replaced({"entries": [dict(e) for e in held["entries"]]}, reread, (), other)
assert got == {"26-down": "Welsh town game noted as heartless"}, got

# the ledger stamp: a corrected write read before ORIGIN_FIX is due, by that property
assert gj.origin_due({"file": "GALE_X.pdf", "corrected": {"1-down": "x"}})
assert not gj.origin_due({"file": "GALE_X.pdf", "corrected": {"1-down": "x"}, "originFix": gj.ORIGIN_FIX})
assert not gj.origin_due({"file": "GALE_X.pdf"})

# SAME_CLUE: a held cryptic clue stays over a worse reading of the same clue (timesjumbo-866's corrected write)
for held_text, worse in (("Weapon making graze \u2014 not good", "Weapon making graze not good"),
                         ("I grow sensitive \u2014 married, am I so awful?", "I grow sensitive \u2014 married, am so awful (?)"),
                         ("Holy mountain saint favoured \u2014 excellent", "Holy mountain saint favoured excellent")):
    assert gj.same_clue_held(held_text, worse), held_text
    held866 = puzzle({"2-down": held_text})
    held866["entries"][0]["annotation"] = {"kept": True}
    reread866 = puzzle({"2-down": worse})
    assert gj.held_mended(held866, reread866) == {} and gj.held_replaced(held866, reread866) == {}
    assert held866["entries"][0]["clue"]["text"] == held_text and held866["entries"][0]["annotation"] == {"kept": True}
# a dash the held clue lacks, a lost count's "()", more words and another clue altogether are not "the same clue, nothing added"
assert not gj.same_clue_held("Weapon making graze not good", "Weapon making graze \u2014 not good")
assert not gj.same_clue_held("Weapon making graze ()", "Weapon making graze")
assert not gj.same_clue_held("Weapon making", "Weapon making graze not good")
assert not gj.same_clue_held("Something continuing to exist from an earlier period", "Long-running sci-fi series")
print("ok")
