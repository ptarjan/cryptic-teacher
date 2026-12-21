"""CLOSEUP_WHY: a garbled blank records why its close-up did not fill it, as the reading "close-up" of the one `lostWhy` field; the
blank, the clue and the filing are unchanged (plain script)."""
import inspect

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

fails = []


def check(name, ok):
    print(("ok   " if ok else "FAIL ") + name)
    if not ok:
        fails.append(name)


lengths = {f"{n}-down": 5 for n in range(1, 6)}
stray = {"3-down": "'c': a stray letter"}
for blank, want in (({f"{n}-down": "'c': a stray letter" for n in range(1, 5)}, "page not asked: 4 blanks, at most 3"),
                    ({"3-down": "'c': a stray letter", "4-down": "no two readers printed it"}, "page not asked: a blank of another kind")):
    notes = {}
    out = fa.garbled_lines(None, {}, {}, dict(blank), lengths, {}, notes=notes)
    check("a page the gate turns away says so: " + want, notes.get("3-down") == want and out[1] == blank)
notes = {}
fa.garbled_lines(None, {}, {}, dict(stray), lengths, {}, notes=notes)
check("a light no reader holds a line for says so", notes == {"3-down": "no reader line"})
refused = []
check("a reply that opens on no number is refused and says so",
      fa.garbled_accept("Not a clue at all", "3-down", 5, (), "", (), None, False, refused) is None
      and refused == ["reply does not open on the number"])
got = fa.closeup_why({"3-down": {"ch": "no line"}}, {"3-down": "no reader line", "9-down": "x"}, {"3-down": "w"})
check("the note joins the light's lostWhy and a light not blank gets none",
      got == {"3-down": {"ch": "no line", "close-up": "no reader line"}})
src = inspect.getsource(fa._read_window_routed)
check("the read merges the notes inside the lostWhy guard", "closeup_why(lost_why(blank" in src and "notes=closeup" in src)
raise SystemExit(1 if fails else 0)
