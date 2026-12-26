#!/usr/bin/env python3
# wordplay.mend_syntax and annotate_check.mend_wp_syntax: wordplay the grammar refuses, written
# one of a few ways with one reading, is rewritten in the form it takes (real first-check refusals,
# 12-03: link word on the join inside ana(), comma list in ana()/hid(), `[a] A`, a dangling join).
#
#     python3 tests/test_wp_syntax_mend.py
import json
import tempfile
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import annotate_check as C
from _draft import step
import wordplay as w

fails = 0


def check(name, ok, got=None):
    global fails
    print(("  ok: " if ok else "  FAIL: ") + name + ("" if ok else f"  got {got!r}"))
    fails += not ok


def refused(text):
    try:
        w.parse(text)
    except w.WordplayError:
        return True
    return False


CASES = [
    ("link word on an anagram's join",
     "ana<liquid>([when]AS +<introducing> [the])", None,
     "ana<liquid>([when]AS + [the])"),
    ("link word 'and' on the join",
     "ana<Possible synthesis of>([an egg] +<and> [a bird])", None,
     "ana<Possible synthesis of>([an egg] + [a bird])"),
    ("two link words in one fodder",
     "ana<gets confused>([slut] +<takes to> [drink]RUM +<and> [x])", None,
     "ana<gets confused>([slut] + [drink]RUM + [x])"),
    ("comma list in ana",
     "ana<The ruination of>([parties], [a])", None,
     "ana<The ruination of>([parties] + [a])"),
    ("comma list in ana inside a charade",
     "[Ale] + ana<mixed>([No MS], [Worst])", None,
     "[Ale] + ana<mixed>([No MS] + [Worst])"),
    ("hid over two side-by-side clue words",
     "hid<sealed in>([bistro], [theoretically])", "Vessel sealed in bistro theoretically (4)",
     "hid<sealed in>([bistro theoretically])"),
    ("spaced letters after a leaf",
     "[Stick]YARD + [a] A + [marine]RM", None,
     "[Stick]YARD + [a]A + [marine]RM"),
    ("spaced letters before a close",
     "ins<round>([As the chorus]CHORIC, [a] A)", None,
     "ins<round>([As the chorus]CHORIC, [a]A)"),
    ("dangling join after one piece",
     "ana<Take>([a long aim]) + <to hit the right>", None,
     "ana<Take>([a long aim])"),
    ("dangling join then an empty leaf",
     "[Ale] + ana<that might go>([pop]) +<in the end> []", None,
     "[Ale] + ana<that might go>([pop])"),
]
for name, was, clue, now in CASES:
    got = w.mend_syntax(was, clue)
    check(name, got == now, got)
    check(name + ": the original is refused", refused(was))
    check(name + ": the mended form parses", not refused(now))

# Declined: more than one reading, or nothing to mend.
for name, text, clue in (
        ("hid words not side by side", "hid<sealed in>([bistro], [theoretically])", "bistro is theoretically here"),
        ("hid with no clue to check against", "hid<sealed in>([bistro], [theoretically])", None),
        ("a good expression", "ana<liquid>([when]AS + [the])", None),
        ("a join indicator that parses", "[a] +<after> [b]", None),
        ("sound with one argument: which letters are heard is not ours to say",
         "sound<sounds>([entirely sticky]ALLGUM)", None),
        ("a join indicator inside a container inside an anagram", "ana<x>(ins<in>([a] +<y> [b], [c]))", None),
        ("letters after the bracket of an op", "ana<badly>([rated])TREAD + [factories]MILLS", None),
        ("an empty indicator", "ana<>([Large])", None)):
    check("declined: " + name, w.mend_syntax(text, clue) is None, w.mend_syntax(text, clue))

# The refusals that stay say the form.
for text, needle in (("sound<sounds>([entirely sticky]ALLGUM)", "sound<ind>([clue words]HEARD, SPELT)"),
                     ("hid<at heart>([kingdom], [Arabian])", "hid<ind>([bistro theoretically])"),
                     ("del<Almost>([satisfy]FILL)", "del<almost>([satisfy]FILL, L)"),
                     ("ana<x>([a], [b])", "ana<ind>([a] + [b])")):
    try:
        w.parse(text)
        check("refusal names the form: " + text, False)
    except w.WordplayError as e:
        check("refusal names the form: " + text, needle in str(e), str(e))

# annotate_check.mend_wp_syntax rewrites a model-shape clue's wp in the file, only when it mends.
entries = [{"id": "1-across", "clue": {"text": "Vessel sealed in bistro theoretically (4)"}},
           {"id": "2-across", "clue": {"text": "Mixed Poets join the fleet (6)"}},
           {"id": "3-across", "clue": {"text": "Fine (4)"}}]
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "pending.json"
    ann = {"1-across": {"def": "Vessel", "wp": "hid<sealed in>([bistro], [theoretically])", "surface": "s"},
           "2-across": {"def": "Mixed", "wp": "ana<in confusion>([Poets] +<join> [the fleet]RN)", "surface": "s",
                        "notes": {"join": "j", "the fleet": "f", "in confusion": "c"}},
           "3-across": {"def": "Fine", "wp": "ana<>([Large])", "surface": "s"}}
    p.write_text(json.dumps(ann), encoding="utf-8")
    with mock.patch.object(C, "read_puzzle_file", return_value={"entries": entries}), \
            mock.patch.object(C, "entry_id", side_effect=lambda e: e["id"]):
        changed = step("mend_wp_syntax", None, p)
    after = json.loads(p.read_text(encoding="utf-8"))
    check("mend_wp_syntax names the entries it changed", changed == ["1-across", "2-across"], changed)
    check("hid merged", after["1-across"]["wp"] == "hid<sealed in>([bistro theoretically])", after["1-across"])
    check("link word dropped", after["2-across"]["wp"] == "ana<in confusion>([Poets] + [the fleet]RN)", after["2-across"])
    check("its note goes with it, the others stay",
          after["2-across"]["notes"] == {"the fleet": "f", "in confusion": "c"}, after["2-across"])
    check("an unmendable wp is left", after["3-across"]["wp"] == "ana<>([Large])")

# annotate_check --patch: an _ann or patch file whose objects were shut early is mended before
# patch() reads it (Extra data, 9 STOPPED first checks in 36h).
with tempfile.TemporaryDirectory() as d:
    d = Path(d)
    pending, fix = d / "_ann_x.json", d / "_patch_x.json"
    pending.write_text('{"1-across": {"def": "a"}},\n"2-down": {"def": "b"}}\n')
    fix.write_text('{"2-down": {"def": "c"}}')
    for each in (pending, fix):
        C.mend_json(each)
    check("shut-early _ann parses once mended", json.loads(pending.read_text()) == {"1-across": {"def": "a"}, "2-down": {"def": "b"}})
    check("patch merges after the mend", C.patch(pending, fix) is None
          and json.loads(pending.read_text())["2-down"]["def"] == "c")

print("FAILED" if fails else "ok")
raise SystemExit(1 if fails else 0)
