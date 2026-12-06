"""fa.one_number_per_box: one solution heading box read as two numbers keeps the number its date sequence has (FT 2006-03-16:
12098 and 12096 at one box, the page's title 12,099), or neither where none or both stand there; other headings are
untouched; linked_solutions applies it to every paper. Pure on made-up pages."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


BOX = [1332, 5454, 1692, 5488]


def page(*sols, title=12099):
    return {"date": "2006-03-16", "puzzles": [{"number": title, "leaf": 0, "box": [128, 4729, 1088, 4829]}],
            "solutions": [{"number": n, "leaf": 0, "box": b} for n, b in sols]}


def numbers(found, held=None):
    return [s["number"] for s in fa.one_number_per_box(found, held)]


same("12098 stands where 12096 is read at its box (the title is 12099)", [12098], numbers(page((12098, BOX), (12096, BOX))))
same("whichever order they were read", [12098], numbers(page((12096, BOX), (12098, BOX))))
same("a box read slightly off is the same heading", [12098],
     numbers(page((12098, BOX), (12096, [1340, 5456, 1690, 5490]))))
same("neither stands: neither is kept", [], numbers(page((12090, BOX), (12096, BOX))))
same("both stand: neither is kept", [], numbers(page((12098, BOX), (12093, BOX))))
same("one number twice is one heading's", [12098, 12098], numbers(page((12098, BOX), (12098, BOX))))
same("two headings in two boxes both stand", [12098, 12093], numbers(page((12098, BOX), (12093, [100, 100, 400, 140]))))
same("a heading on another leaf is another heading", [12098, 12096],
     numbers({**page((12098, BOX)), "solutions": [{"number": 12098, "leaf": 0, "box": BOX}, {"number": 12096, "leaf": 1, "box": BOX}]}))
same("headings with no box stand as read", [12098, 12096],
     numbers({**page(), "solutions": [{"number": 12098, "leaf": 0}, {"number": 12096, "leaf": 0}]}))
same("linked_solutions of the FT page links one", [12098],
     [s["number"] for s in fa.linked_solutions(fa.GALE_FT, page((12098, BOX), (12096, BOX)), None)])

if fails:
    raise SystemExit(1)
print("ok")
