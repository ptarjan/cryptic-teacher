"""tools/fetch_nation_scans.py and the scan_fetch pieces it uses: what the queue's "nation" source plans and how it finds
an issue's crossword leaf (no network)."""
import datetime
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


def volumes(root, found=None):
    """volumes.json made just now, holding `found` ({identifier: year})."""
    (Path(root) / "volumes.json").write_text(json.dumps({"at": time.time(), "volumes": found or {}}))


def test_issue_date_reads_the_identifier():
    assert sf.issue_date("sim_nation_1949-12-10_169_24_0") == "1949-12-10"
    assert sf.issue_date("sim_nation_july-december-1961_193_index") is None


def test_plan_lists_the_collection_first_when_it_has_no_listing():
    with tempfile.TemporaryDirectory() as t:
        assert [u["rel"] for u in fns.plan(t)] == ["_listing", "_volumes"]


def test_issue_days_keeps_the_weekly_cryptics_years_plain_item_first():
    plain, zero = item("1949-02-12", "168_7"), item("1949-02-12", "168_7", zero=True)
    after = (datetime.date.fromisoformat(fns.LAST_DAY) + datetime.timedelta(days=1)).isoformat()
    got = fns.issue_days([zero, plain, item("1942-12-26"), item("1950-01-07"), item(after), item("1943-01-02")], {})
    assert got == {"1949-02-12": [plain, zero], "1943-01-02": [item("1943-01-02")], "1950-01-07": [item("1950-01-07")]}, got


def test_plan_lays_out_each_issue_day_once_the_first_pass_hits_first():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        a, b, c = item("1946-03-02"), item("1946-03-09"), item("1946-03-16")
        volumes(root)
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
        volumes(root)
        (root / "ids.json").write_text(json.dumps({"at": time.time(), "ids": []}))
        (root / "index.json").write_text(json.dumps({old: {"item": old, "date": "1948-03-20", "pages": [5]}}))
        assert [u["rel"] for u in fns.plan(root)] == ["day/1948-03-20"]


def test_plan_makes_the_listing_again_when_it_is_old():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        volumes(root)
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
    texts[28] = "Cross-Word Puzzle No. 6 By JACK BARRETT"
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


def test_a_bound_volumes_link_is_the_viewers_page_not_the_leaf_number():
    # nation176jannewy leaves its leaf 0 and its last leaf out of the access formats, so leaf 412 is the viewer's n411
    def leaf(n, shown="true"):
        return f'<page leafNum="{n}"><addToAccessFormats>{shown}</addToAccessFormats></page>'
    scandata = ("<book><pageData>" + leaf(0, "false") + "".join(leaf(n) for n in range(1, 675)) + leaf(675, "false")
                + "</pageData></book>").encode()
    assert fns.viewer_page(scandata, 412) == 411
    assert fns.viewer_page(scandata, 0) is None and fns.viewer_page(scandata, 675) is None
    assert fns.viewer_page(b'<book><pageData><page leafNum="0"/></pageData></book>', 0) == 0


def test_a_laid_out_issue_is_kept_for_the_gaming_pc_as_it_is_on_the_share():
    from PIL import Image
    buf = io.BytesIO()
    Image.new("L", (40, 60), 200).save(buf, "JPEG")
    held = {}
    saved = fns.downloads.ARCHIVE_ORG, fns.media_manifest.record_edition, fns.page_push.stage
    with tempfile.TemporaryDirectory() as t:
        try:
            fns.downloads.ARCHIVE_ORG = Path(t)
            fns.media_manifest.record_edition = lambda d: None
            fns.page_push.stage = lambda item, name, files, log=None: held.update({(item, name): files})
            d = fns.lay_out("1947-02-01", "sim_nation_x", {29: buf.getvalue()}, 32)
        finally:
            fns.downloads.ARCHIVE_ORG, fns.media_manifest.record_edition, fns.page_push.stage = saved
        assert held == {("NationScans1947", "1947-02-01"): {f.name: f.read_bytes() for f in d.iterdir()}}
        assert set(held["NationScans1947", "1947-02-01"]) == {"leaf_0029.jpg", "pages.json"}


def head(day, n=1):
    """A running head's text for ISO `day`, repeated n times."""
    d = datetime.date.fromisoformat(day)
    return " ".join(f"{d.strftime('%B').upper()} {d.day}, {d.year}" for _ in range(n))


PUZZLE = "Crossword Puzzle No. 5 ACROSS 1 Tea (4) DOWN 1 Tee (3)"


def volume_texts(days, gap=6, missing=()):
    """A half-year volume's leaves: for each of `days` (ISO, weekly) `gap` leaves with the day's running head on every other
    one, the last the puzzle page, except for the days in `missing` (no puzzle page: the binder left it out)."""
    out = []
    for day in days:
        out += [head(day) if i % 2 == 0 else "text" for i in range(gap - 1)]
        out.append("a page of advertisements" if day in missing else PUZZLE + " " + head(day))
    return out


def test_a_puzzle_page_has_the_clue_lists_or_many_letter_counts():
    assert fns.is_puzzle_page(PUZZLE)
    assert fns.is_puzzle_page("1 Tea (4) 2 Tee (3, 4) " * fns.MIN_COUNTS)
    assert not fns.is_puzzle_page("a chapter with one (3) count and no lists")


def test_head_dates_are_real_days_of_the_years_asked():
    got = fns.head_dates("JANUARY 4, 1958 and February 30, 1958 and March 3 1957 and July 7, 1969", (1958, 1959))
    assert got == {"1958-01-04"}, got


def test_issue_weekday_and_window_date_follow_the_running_heads():
    days = ["1958-01-04", "1958-01-11", "1958-01-18"]
    texts = volume_texts(days)
    assert fns.issue_weekday(texts, (1958, 1959)) == 5
    # a letter's date on another weekday, and one date printed once, do not outweigh the running head
    assert fns.window_date([head("1958-01-11"), "see March 4, 1958", head("1958-01-11"), "see January 4, 1958"],
                           (1958, 1959), 5) == "1958-01-11"
    assert fns.window_date(["text"], (1958, 1959), 5) is None
    # all dates printed once: the first (the front page's), not the last
    assert fns.window_date([head("1958-02-22"), "text", head("1958-01-11")], (1958, 1959), 5) == "1958-02-22"


def test_volume_issues_date_each_puzzle_page_and_skip_a_missing_one():
    days = ["1958-01-04", "1958-01-11", "1958-01-18", "1958-01-25", "1958-02-01"]
    got = fns.volume_issues(volume_texts(days), 1958)
    assert got == [(d, 5 + 6 * i) for i, d in enumerate(days)], got
    # the second issue's page is missing: it is no edition, and it does not lend its date to the next
    got = fns.volume_issues(volume_texts(days, missing=("1958-01-11",)), 1958)
    assert [d for d, _ in got] == [d for d in days if d != "1958-01-11"], got


def test_volume_issues_prefer_the_clue_lists_over_a_page_of_letter_counts():
    days = ["1969-07-07", "1969-07-14", "1969-07-21"]
    texts = volume_texts(days)
    texts[1] = "1 Tea (4) 2 Tee (3, 4) " * fns.MIN_COUNTS  # an article's counts early in the first issue
    got = fns.volume_issues(texts, 1969)
    assert got[0] == ("1969-07-07", 5), got


def test_a_volume_is_due_until_its_row_and_again_when_a_deferred_day_has_no_edition():
    rows = [{"item": "other", "date": "1951-01-13", "edition": None}]
    assert fns.volume_due("v", rows)
    rows.append({"item": "v", "date": None, "volume": True, "deferred": ["1946-03-02"]})
    assert not fns.volume_due("v", rows)
    rows.append({"item": "sim_y", "date": "1946-03-02", "edition": None})
    assert fns.volume_due("v", rows), "its per-issue item held no crossword: the volume's page is laid out"
    rows.append({"item": "v", "date": None, "volume": True, "deferred": []})
    assert not fns.volume_due("v", rows), "its newest row stands"


def test_plan_puts_the_volumes_before_the_days_and_not_again_once_laid_out():
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        volumes(root, {"nation172jannewy": 1951, "nation156jannewy": 1943, "nation148decnewy": 1939})
        (root / "ids.json").write_text(json.dumps({"at": time.time(), "ids": [item("1946-03-02")]}))
        got = [u["rel"] for u in fns.plan(root)]
        assert got == ["volume/nation156jannewy", "volume/nation172jannewy", "day/1946-03-02"], got
        sf.append_row(str(root), {"item": "nation156jannewy", "date": None, "volume": True, "deferred": []})
        assert [u["rel"] for u in fns.plan(root)] == ["volume/nation172jannewy", "day/1946-03-02"]
        assert fns.dealt_days(root) == set(), "a volume's own row names no day"


if __name__ == "__main__":
    for _name, _test in sorted(globals().items()):
        if _name.startswith("test_"):
            _test()
            print("ok  ", _name)
    print("all ok")
