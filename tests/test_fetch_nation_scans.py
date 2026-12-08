"""tools/fetch_nation_scans.py and the scan_fetch pieces it uses: what the queue's "nation" source plans and how it finds
an issue's crossword leaf (no network)."""
import gzip
import io
import json
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import fetch_nation_scans as fns
import scan_fetch as sf


def item(day, tail="170_1", zero=False):
    return f"sim_nation_{day}_{tail}" + ("_0" if zero else "")


def test_issue_date_reads_the_identifier():
    assert sf.issue_date("sim_nation_1949-12-10_169_24_0") == "1949-12-10"
    assert sf.issue_date("sim_nation_july-december-1961_193_index") is None


def test_best_per_date_keeps_one_item_a_date():
    plain, zero = item("1949-02-12", "168_7"), item("1949-02-12", "168_7", zero=True)
    got = sf.best_per_date([{"item": zero, "pages": [3]}, {"item": plain, "pages": [3, 4]}])
    assert got["1949-02-12"]["item"] == plain
    got = sf.best_per_date([{"item": zero, "pages": [3]}, {"item": plain, "pages": [3]}])
    assert got["1949-02-12"]["item"] == plain, "a tie goes to the plain identifier"
    got = sf.best_per_date([{"item": plain, "pages": []}, {"item": zero, "pages": [5]}])
    assert got["1949-02-12"]["item"] == zero


def test_plan_lists_the_collection_first_when_it_has_no_listing():
    with tempfile.TemporaryDirectory() as t:
        assert [u["rel"] for u in fns.plan(t)] == ["_listing"]


def test_issue_days_keeps_the_weekly_cryptics_years_plain_item_first():
    plain, zero = item("1949-02-12", "168_7"), item("1949-02-12", "168_7", zero=True)
    got = fns.issue_days([zero, plain, item("1942-12-26"), item("1950-01-07"), item("1943-01-02")], {})
    assert got == {"1949-02-12": [plain, zero], "1943-01-02": [item("1943-01-02")]}, got


def test_plan_lays_out_each_issue_day_once_the_first_pass_hits_first():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        a, b, c = item("1946-03-02"), item("1946-03-09"), item("1946-03-16")
        (root / "ids.json").write_text(json.dumps({"at": time.time(), "ids": [c, b, a]}))
        (root / "index.json").write_text(json.dumps({b: {"item": b, "pages": [27]}}))
        got = fns.plan(root)
        assert [u["rel"] for u in got] == ["day/1946-03-09", "day/1946-03-02", "day/1946-03-16"], got
        assert got[0]["items"] == [b]
        sf.append_row(str(root), {"item": b, "date": "1946-03-09", "edition": "NationScans1946/1946-03-09", "leaves": [27]})
        assert [u["day"] for u in fns.plan(root)] == ["1946-03-02", "1946-03-16"]
        sf.append_row(str(root), {"item": a, "date": "1946-03-02", "edition": None, "leaves": []})
        assert [u["day"] for u in fns.plan(root)] == ["1946-03-16"], "a day with no crossword is dealt with too"


def test_plan_reads_the_first_pass_items_the_listing_lacks():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        old = item("1948-03-20")
        (root / "ids.json").write_text(json.dumps({"at": time.time(), "ids": []}))
        (root / "index.json").write_text(json.dumps({old: {"item": old, "date": "1948-03-20", "pages": [5]}}))
        assert [u["rel"] for u in fns.plan(root)] == ["day/1948-03-20"]


def test_plan_makes_the_listing_again_when_it_is_old():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        (root / "ids.json").write_text(json.dumps({"at": time.time() - fns.LISTING_SECONDS - 5, "ids": [item("1946-01-05")]}))
        assert [u["rel"] for u in fns.plan(root)] == ["_listing", "day/1946-01-05"]


def xml(texts):
    """A djvu.xml of leaves with `texts`, each OBJECT named by its leaf as archive.org's are."""
    return "".join(f'<OBJECT data="x"><PARAM name="PAGE" value="n_{i:04d}.djvu"/><WORD coords="1,2,3,4">{t}</WORD></OBJECT>'
                   for i, t in enumerate(texts))


def test_object_texts_are_by_the_leafs_number():
    assert fns.object_texts(xml(["a", "b c", "d"])) == ["a", "b c", "d"]
    assert fns.object_texts("") == []


def test_crossword_leaf_is_the_page_with_the_clue_lists():
    texts = ["masthead", "contents Crossword Puzzle No. 187 568"] + ["article"] * 25 \
        + ["Crossword Puzzle No. 187 ACROSS 1 Though DOWN 1 He is", "last page"]
    assert fns.crossword_leaves(texts, len(texts)) == [27]
    # a page of the front with both headings is passed over for one in the issue's last leaves
    texts[3] = "ACROSS and DOWN"
    assert fns.crossword_leaves(texts, len(texts)) == [27]
    # no page with both headings, a crossword named in the foot: the regular places from the end
    texts = ["x"] * 28 + ["a crossword puzzle"] + ["y"]
    assert fns.crossword_leaves(texts, len(texts)) == [28, 27, 26]
    # no text at all: the same places; a text that names no crossword: none
    assert fns.crossword_leaves(None, 31) == [29, 28, 27]
    assert fns.crossword_leaves(["x"] * 31, 31) == []


def test_hocr_texts_are_cut_by_the_page_index_or_none():
    text = "one two three"
    index = [[0, 3, 0, 0], [3, 7, 0, 0], [7, len(text), 0, 0]]
    held = {"_hocr_pageindex.json.gz": gzip.compress(json.dumps(index).encode()),
            "_hocr_searchtext.txt.gz": gzip.compress(text.encode())}
    had = sf.get
    try:
        sf.get = lambda url, tries=4: held.get("_hocr_" + url.split("_hocr_")[1]) if "_hocr_" in url else None
        assert fns.hocr_texts("https://x/y/y") == ["one", " two", " three"]
        held["_hocr_pageindex.json.gz"] = gzip.compress(json.dumps([[0, 3, 0, 0], [4, 7, 0, 0]]).encode())
        assert fns.hocr_texts("https://x/y/y") is None, "offsets that do not meet are no cut"
        held.clear()
        assert fns.hocr_texts("https://x/y/y") is None
    finally:
        sf.get = had


def test_padded_leaf_is_wider_and_as_tall():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("L", (100, 60), 0).save(buf, "JPEG")
    data, width, height = fns.padded(buf.getvalue())
    img = Image.open(io.BytesIO(data))
    assert (img.width, img.height, width, height) == (round(100 * fns.NATION_PAD), 60, img.width, 60)
    assert img.getpixel((img.width - 2, 30)) > 250 and img.getpixel((10, 30)) < 10


if __name__ == "__main__":
    for _name, _test in sorted(globals().items()):
        if _name.startswith("test_"):
            _test()
            print("ok  ", _name)
    print("all ok")
