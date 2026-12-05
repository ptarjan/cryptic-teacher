"""INDY_STACKED: the Independent's 1987 heading ("THE INDEPENDENT" over "CROSSWORD" over "No. 130 ... by Marcy", a three-figure number) is
read by indy_two_line; a four-figure heading still is; the reason's rescan is due once for an untitled Independent row."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa
import fix_reasons

fails = 0


def check(name, ok):
    global fails
    print(("ok   " if ok else "FAIL ") + name)
    fails += 0 if ok else 1


def line(x0, y0, x1, y1, text):
    ws = text.split()
    step = (x1 - x0) / len(ws)
    return [(x0 + k * step, y0, x0 + (k + 1) * step - 4, y1, w) for k, w in enumerate(ws)]


top = line(388, 3087, 790, 3128, "THE INDEPENDENT")
low = line(460, 3133, 720, 3172, "CROSSWORD")
num = line(216, 3186, 289, 3211, "No. 130")
by = line(850, 3186, 946, 3214, "by Marcy")
check("stacked banner over a three-figure number", [n for n, _ in fa.indy_two_line([top, low, num, by], 132)] == [130])
check("no CROSSWORD line, no heading", not fa.indy_two_line([top, num, by], 132))
check("a CROSSWORD line far below the first is no banner", not fa.indy_two_line(
    [top, line(460, 3500, 720, 3540, "CROSSWORD"), num, by], 132))
check("a figure past the slack is not", not fa.indy_two_line([top, low, num, by], 900))
check("no setter, no heading", not fa.indy_two_line([top, low, num], 132))
check("four figures still read", [n for n, _ in fa.indy_two_line(
    [top, low, line(216, 3186, 289, 3211, "No. 2297"), by], 2307)] == [2297])
row = {"edition": "GaleIndependent1987UKEnglish/1987-03-10", "readAt": "2026-12-04T17:44:05+00:00", "inputs": "x",
       "scan": {"date": "1987-03-10", "item": "GaleIndependent1987UKEnglish", "puzzles": [], "solutions": [], "indyLooked": True,
                "wholeUntitled": True}, "verdicts": []}
reason = [r for r in fix_reasons.registered().values() if "stacked lines" in r.text][0]
row["scanKey"] = sorted(fa.current_keys(fa.GALE_INDEPENDENT))[0]
check("an untitled 1987 Independent row is rescanned", reason.rescan(row))
row["scan"] = {**row["scan"], fa.INDY_STACKED_LOOKED: True}
check("not twice", not reason.rescan(row))
raise SystemExit(1 if fails else 0)
