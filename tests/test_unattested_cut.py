#!/usr/bin/env python3
# The doesNotGive mend may cut a letter a leaf wrote only to a known reading of its clue words
# ([volume]VOL to V), never to whatever fits ([tinned]CAN to CN): that is refused, naming the piece
# and the letter.
#
#     python3 tests/test_unattested_cut.py
import _path  # puts tools/ on sys.path
import wordplay
from validate_shape_leaf import attested_cut

fails = 0


def check(name, ok):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name)
    fails += not ok


def translated(wp, clue, answer):
    """(the wp translate files, None), or (None, its refusal)."""
    try:
        return wordplay.render(wordplay.translate({"wp": wp, "notes": {}}, clue, answer)), None
    except wordplay.WordplayError as e:
        return None, str(e)


check("CN is no reading of 'tinned', V is one of 'volume'",
      not attested_cut("tinned", "CN") and attested_cut("volume", "V"))

filed, said = translated("ins([tinned]CAN, first<heads>([and], [pickled], [ostrich]))",
                         "Chicken and pickled ostrich heads tinned", "CAPON")
check("CAN is not cut to CN to make the answer fit", filed is None)
check("the refusal names the piece and the letter that does not fit",
      said is not None and "[tinned]CAN has a letter that does not fit, its A" in said)
check("and does not tell the model to write CN", said is not None and "write [tinned]CN" not in said)

filed, said = translated("ins<written during>([Christmas]NOEL, [volume]VOL)", "Christmas written during volume", "NOVEL")
check("a cut to a known reading is still mended", filed is not None and "[volume]V)" in filed)

raise SystemExit(1 if fails else 0)
