"""fa.read_stretched_or_raw: a solution crop is read as printed first and as faint_stretch makes it only where lights stay unaccepted,
by block agreement (up to SURE_BLOCKS), then lights accepted; the two pictures are never mixed or mistaken for each other. The
RAW_SAMPLE scope, raw_stale and the reason file's due. Recognisers and framings are stubbed: pure."""
import importlib.util
import os
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
from PIL import Image, ImageDraw

import file_archive_org_puzzles as fa

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
fails = 0
SURE = fa.trove_solution_ocr.SURE_BLOCKS


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


# --- crop_rank: blocks count up to SURE_BLOCKS, then lights, then blocks; higher is better
same("blocks come first below the sure level", True, fa.crop_rank({1: "A"}, {"blocks": 0.95}) > fa.crop_rank({1: "A", 2: "B"}, {"blocks": 0.9}))
same("past the sure level more lights stand over more blocks", True,
     fa.crop_rank({1: "A", 2: "B"}, {"blocks": SURE}) > fa.crop_rank({1: "A"}, {"blocks": 1.0}))
same("a tie in both is broken by the blocks", True, fa.crop_rank({1: "A"}, {"blocks": 1.0}) > fa.crop_rank({1: "A"}, {"blocks": 0.99}))
same("a reading with no blocks ranks last", True, fa.crop_rank({}, {}) < fa.crop_rank({}, {"blocks": 0.1}))

# --- a crop faint_stretch changes (black blocks, a pale tile with a faint letter), and one it leaves alone (no dark ink)
tiles = Image.new("RGB", (60, 60), (0, 0, 0))
draw = ImageDraw.Draw(tiles)
draw.rectangle((2, 2, 28, 28), fill=(120, 120, 120))
draw.rectangle((10, 10, 20, 20), fill=(70, 70, 70))
draw.rectangle((32, 2, 58, 28), fill=(250, 250, 250))
blank = Image.new("RGB", (30, 30), (200, 200, 200))
same("the stretched picture is another picture", True, fa.faint_stretch(tiles) is not tiles)
same("a crop with no blocks is left as it is", True, fa.faint_stretch(blank) is blank)

tmp = Path(tempfile.mkdtemp())
GRID = ["...", "...", "..."]


def run(label, reads, blocks, cut=tiles):
    """read_stretched_or_raw with a scripted recogniser: `reads` {"raw"/"stretched": (answers, stats)}, `blocks` {...: counted blocks}.
    (answers, stats, kinds read, the crop file's bytes, the bytes each picture was written as, side file left)."""
    path = tmp / f"{label.replace(' ', '_')}.png"
    seen, wrote = [], {}

    def read_png(png):
        kind = "stretched" if png.name.endswith(".stretched.png") else "raw"
        seen.append(kind)
        wrote[kind] = Path(png).read_bytes()
        return reads[kind]

    def blocks_of(pic):
        # read_stretched_or_raw counts the picture it was given as printed, and the one it made by stretching it.
        return blocks["raw" if pic is cut else "stretched"]
    answers, stats = fa.read_stretched_or_raw(cut, GRID, path, read_png, blocks_of)
    side = path.with_name(f"{path.stem}.stretched.png")
    return answers, stats, seen, path.read_bytes(), wrote, side.exists()


whole = ({(1, "across"): "ABC", (2, "across"): "DEF", (3, "across"): "GHI"}, {"blocks": 0.99, "lights": 3})
short = ({(1, "across"): "ABC"}, {"blocks": 0.99, "lights": 3})
more = ({(1, "across"): "ABC", (2, "across"): "DEF"}, {"blocks": 0.99, "lights": 3})

got = run("whole as printed", {"raw": whole, "stretched": more}, {"raw": 0.99, "stretched": 0.99})
same("a whole first reading reads no second picture", ["raw"], got[2])
same("... and stands, unmarked", (whole[0], False), (got[0], "stretched" in got[1]))
same("... its file left", False, got[5])

got = run("stretched reads more", {"raw": short, "stretched": more}, {"raw": 0.99, "stretched": 0.99})
same("a short first reading reads the stretched picture too", ["raw", "stretched"], got[2])
same("the one with more lights stands, marked", (more[0], True), (got[0], got[1].get("stretched")))
same("the crop file is then the stretched picture, not the raw one", (got[4]["stretched"], True),
     (got[3], got[4]["stretched"] != got[4]["raw"]))
same("no side file is left", False, got[5])
same("the letters of the two readings are not mixed", True, got[0] is more[0])

got = run("raw stands on a tie", {"raw": short, "stretched": short}, {"raw": 0.99, "stretched": 0.99})
same("a tie keeps the picture as printed", (short[0], got[4]["raw"], None), (got[0], got[3], got[1].get("stretched")))

got = run("fewer lights stretched", {"raw": more, "stretched": short}, {"raw": 0.99, "stretched": 0.99})
same("the stretched picture with fewer lights loses", (more[0], got[4]["raw"]), (got[0], got[3]))

lower = ({(1, "across"): "ABC", (2, "across"): "DEF", (3, "across"): "GHI"}, {"blocks": 0.9, "lights": 3})
got = run("blocks lie under", {"raw": short, "stretched": lower}, {"raw": 0.99, "stretched": 0.9})
same("a stretched picture whose blocks lie under a sure first reading is not read", ["raw"], got[2])
same("... the first reading stands", short[0], got[0])

poor = ({}, {"blocks": 0.6, "lights": 3})
sure_stretched = ({(1, "across"): "ABC", (2, "across"): "DEF"}, {"blocks": 0.99, "lights": 3})
got = run("raw blocks poor", {"raw": poor, "stretched": sure_stretched}, {"raw": 0.6, "stretched": 0.99})
same("a picture whose blocks lie over the first's is read alone, before the recogniser reads the other", ["stretched"], got[2])
same("... and stands, its file the crop file", (sure_stretched[0], True, got[3] == got[4]["stretched"]),
     (got[0], got[1].get("stretched"), True))

got = run("stretched blocks poor", {"raw": ({}, {"blocks": 0.7, "lights": 3}), "stretched": sure_stretched}, {"raw": 0.7, "stretched": 0.5})
same("a poor first picture beats a poorer one unread", (["raw"], False), (got[2], "stretched" in got[1]))

got = run("no stretch", {"raw": short, "stretched": more}, {"raw": 0.99, "stretched": 0.99}, cut=blank)
same("a crop the stretch leaves alone is read once, as printed", (["raw"], short[0], False), (got[2], got[0], got[5]))

# --- scope: the Gale FT readings under the stretch alone, a sample of the rest


def sampled(n):
    return fa.raw_sampled("2008-08-27", n)


same("the sample is about one page in RAW_SAMPLE", True, 60 <= sum(sampled(n) for n in range(6300)) <= 150)
same("the same page is sampled every time", sampled(12856), sampled(12856))
n_in = next(n for n in range(10000, 20000) if sampled(n))
n_out = next(n for n in range(10000, 20000) if not sampled(n))
same("a Gale FT read under the stretch is in scope whatever its hash", (True, True), (
    fa.raw_scope("galeft", "2008-08-27", n_in, True), fa.raw_scope("galeft", "2008-08-27", n_out, True)))
same("a Gale FT read before it, or another paper's, only if sampled", (True, False, True, False), (
    fa.raw_scope("galeft", "2008-08-27", n_in, False), fa.raw_scope("galeft", "2008-08-27", n_out, False),
    fa.raw_scope("galetelegraph", "2008-08-27", n_in, True), fa.raw_scope("galetelegraph", "2008-08-27", n_out, True)))

refused = {"refused": fa.BLOCKS_REFUSED, "blocks": 0.7, "lights": 30, "accepted": 0}
same("a grid refused for its blocks is short", True, fa.raw_short(refused))
same("a grid whose blocks match with a light unaccepted is short", True, fa.raw_short({"blocks": 0.99, "lights": 30, "accepted": 29}))
same("a whole grid, a grid under the bar not refused, and no stats are not", (False, False, False), (
    fa.raw_short({"blocks": 0.99, "lights": 30, "accepted": 30}), fa.raw_short({"blocks": 0.5, "lights": 30, "accepted": 2}),
    fa.raw_short(None)))

edition = tmp / "GaleFT2008UKEnglish" / "2008-08-27"
same("a kept reading refused, read under the stretch, is stale until it is read again", (True, False), (
    fa.raw_stale({"stats": refused, "faint": True}, edition, n_out), fa.raw_stale({"stats": refused, "faint": True, "raw": True}, edition, n_out)))
same("a whole kept reading is not", False, fa.raw_stale({"stats": {"blocks": 1.0, "lights": 3, "accepted": 3}, "faint": True}, edition, n_out))
same("a kept reading from before the stretch is stale only if sampled", (True, False), (
    fa.raw_stale({"stats": refused}, edition, n_in), fa.raw_stale({"stats": refused}, edition, n_out)))

# --- the reason file's due
spec = importlib.util.spec_from_file_location("raw_first", os.path.join(ROOT, "tools", "reasons", "20261231_2359_raw_first.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def row(number, read="2026-12-01T00:00:00+00:00", solution=refused, edition="GaleFT2008UKEnglish/2008-08-26"):
    return {"inputs": "x", "edition": edition, "readAt": read,
            "verdicts": [{"id": f"ftcryptic-{number}", "number": number, "solutionFrom": "2008-08-27 leaf 0", "solution": dict(solution)}]}


real_state, real_fix = fa.filed_state, fa.specific_fix_reason
try:
    fa.specific_fix_reason = lambda r: None
    fa.filed_state = lambda series, n: (False, True)
    same("a Gale FT grid refused for its blocks, read under the stretch, of a puzzle held short is due", True, bool(mod.due(row(n_out))))
    same("... as is one whose blocks match with a light unaccepted", True, bool(mod.due(
        row(n_out, solution={"blocks": 0.99, "lights": 30, "accepted": 20}))))
    same("a Gale FT row read before the stretch is due only if sampled", (True, False), (
        bool(mod.due(row(n_in, read="2026-11-01T00:00:00+00:00"))), bool(mod.due(row(n_out, read="2026-11-01T00:00:00+00:00")))))
    same("another paper's row only if sampled", (True, False), (
        bool(mod.due(row(n_in, edition="GaleTelegraph2000UKEnglish/2000-01-01"))),
        bool(mod.due(row(n_out, edition="GaleTelegraph2000UKEnglish/2000-01-01")))))
    same("a whole grid is not", False, bool(mod.due(row(n_out, solution={"blocks": 1.0, "lights": 30, "accepted": 30}))))
    same("a grid refused for another cause is not", False, bool(mod.due(row(n_out, solution={"refused": "no ink under the heading"}))))
    same("a row read after the push is not", False, bool(mod.due(row(n_out, read="2999-01-01T00:00:00+00:00"))))
    fa.filed_state = lambda series, n: (True, True)
    same("a puzzle held with every answer is not", False, bool(mod.due(row(n_out))))
    fa.filed_state = lambda series, n: None
    same("a puzzle not filed is not", False, bool(mod.due(row(n_out))))
finally:
    fa.filed_state, fa.specific_fix_reason = real_state, real_fix

print("raw first: all checks passed" if not fails else f"raw first: {fails} FAILED")
raise SystemExit(1 if fails else 0)
