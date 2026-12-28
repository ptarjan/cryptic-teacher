"""file_held_copies: the ledger verdict it judges a held copy with, and the reason it names for the page's having been held."""
import _path  # puts tools/ on sys.path

import json
import tempfile
from pathlib import Path

import file_held_copies as held


class Fa:
    LEDGER_NAMES = {"gale": "filed-gale.jsonl"}

    def __init__(self, cache):
        self.CACHE = Path(cache)


def row(edition, *verdicts, at="2999-01-01"):
    return json.dumps({"edition": edition, "readAt": at, "verdicts": list(verdicts)}) + "\n"


def test_last_verdict_of_each_puzzle_over_the_ledgers():
    with tempfile.TemporaryDirectory() as tmp:
        Path(tmp, "filed.jsonl").write_text(row("A/1", {"id": "telegraph-1", "number": 1, "agreed": 2})
                                            + row("A/1", {"id": "telegraph-1", "number": 1, "answersOnly": True}))
        Path(tmp, "filed-gale.jsonl").write_text(row("B/1", {"id": "times-2", "number": 2}))
        got = held.verdicts(Fa(tmp))
    assert got["telegraph-1"][1]["agreed"] == 2 and got["times-2"][0] == "B/1"


class Edge:
    """A clues-above page of 1000 px with its grid at y 600-900, its two readers' windows cached under `crops`."""
    READERS = ("ch", "en5")
    GRID_RIGHT = ()

    class paper:
        clues_above = True

    def __init__(self, tmp):
        self.CACHE, self.CROPS = Path(tmp), Path(tmp)

    def paper_of(self, d):
        return self.paper

    def grid_under_clues(self, img, box):
        return (100, 600, 700, 900)

    def reader_key(self, which):
        return which


def test_window_over_the_grid_cut_at_its_right_edge():
    from PIL import Image, ImageDraw
    with tempfile.TemporaryDirectory() as tmp:
        page = Image.new("L", (1000, 1000), 255)
        draw = ImageDraw.Draw(page)
        lines = [(400, 100 + 60 * n, 600, 130 + 60 * n, f"{n + 1} Clue that runs on past") for n in range(6)]
        for x0, y0, _, y1, _ in lines:
            draw.rectangle((x0, y0, 660, y1), fill=0)  # the print runs 60 px past the window
        (Path(tmp) / "A" / "1").mkdir(parents=True)
        page.save(Path(tmp) / "A" / "1" / "leaf_0000.jpg")
        (Path(tmp) / "rapid").mkdir()
        hit, verdict = {"box": [100, 20, 300, 60]}, {"number": 5, "leaf": 0}
        assert held.right_edge(Edge(tmp), "A/1", verdict, hit) == "unjudged: no cached window"
        for which in Edge.READERS:
            (Path(tmp) / "rapid" / f"1_5.{which}.json").write_text(json.dumps({"box": [50, 80, 600, 600], "words": lines}))
        assert held.right_edge(Edge(tmp), "A/1", verdict, hit) == "window cut at its right edge"
        for which in Edge.READERS:
            (Path(tmp) / "rapid" / f"1_5.{which}.json").write_text(json.dumps({"box": [50, 80, 750, 600], "words": lines}))
        assert held.right_edge(Edge(tmp), "A/1", verdict, hit) is None
        assert held.right_edge(Edge(tmp), "A/2", verdict, hit) == "unjudged: no page picture"


def test_why_held():
    assert held.why_held_before({"refusedWrite": "x"}, {"changed": {}}).startswith("a write gate")
    assert held.why_held_before({}, {"changed": {"1-across": ["a", "b"]}}).startswith("older code")
    assert held.why_held_before({"cutClues": ["1-across"]}, {"changed": {}}).startswith("older code")


def test_a_reads_derived_marks_are_judged_again():
    assert {"cutClues", "wrote", "refusedWrite", "cutReply"} <= set(held.DERIVED)


def test_a_solution_grids_letters_run_onto_a_clue():
    tail = held.letters_tail
    assert "Native vehicle or South Sea island E R 1 O R 2 R R U V E L"[:tail("Native vehicle or South Sea island E R 1 O R 2 R R U V E L")] == "Native vehicle or South Sea island "
    assert tail("A B C D F or G") is None
    assert tail("Hidden in A B C D and E F, five of them") is None
    assert tail("Few R.A.s go in for such biscuits") is None


def test_one_clue_needs_two_like_readings_of_the_missing_light_with_a_fitting_count():
    copy_ = {"entries": [{"number": 1, "direction": "across", "length": 5, "clue": {"missing": True}},
                         {"number": 2, "direction": "down", "length": 4, "clue": {"text": "Kept", "enumeration": "4"}}]}
    puzzle, typed, why = held.one_clue(copy_, ["A 1 \u201cOdd\u201d one (5)", "A 1 \"Odd\"  one (5)."])
    assert not why and typed == {"1-across"} and puzzle["entries"][0]["clue"] == {"text": '"Odd" one', "enumeration": "5"}
    for lines, word in ((["A 1 Odd one (5)", "A 1 Old one (5)"], "differ"), (["A 1 Odd one (4)"] * 2, "fit"),
                        (["D 2 Odd one (5)"] * 2, "another light"), (["A 1 Od{?} one (5)"] * 2, "unread"),
                        (["A 1 Odd one"] * 2, "no printed count"), (["A 1 Odd one (5)", "NOT HERE"], "not two readings")):
        assert word in held.one_clue(copy_, lines)[2], lines
    odd = held.one_clue(copy_, ["A 1 One between 135\u00b0 and 45\u00b0 (5)"] * 2)[0]["entries"][0]["clue"]
    assert odd["asPrinted"] == ["135\u00b0", "45\u00b0"]


def test_one_clue_of_a_paper_that_prints_no_counts():
    def typed(line, other):
        copy_ = {"entries": [{"number": 1, "direction": "across", "length": 9, "clue": {"missing": True}},
                             {"number": 2, "direction": "down", "length": 4, "clue": {"text": "Kept", **other}}]}
        puzzle, _, why = held.one_clue(copy_, [line] * 2)
        return why or {k: v for k, v in puzzle["entries"][0]["clue"].items() if k != "text"}
    assert typed("A 1 Odd one", {"enumeration": "4", "countFrom": "grid"}) == {"enumeration": "9", "countFrom": "grid"}
    assert typed("A 1 Odd one (two words)", {}) == {}
    assert typed("A 1 Odd one (two words\u20145, 4)", {"enumeration": "4"}) == {"enumeration": "5,4"}
    assert "does not fit" in typed("A 1 Odd one (two words\u20145, 5)", {"enumeration": "4"})
    assert "no printed count" in typed("A 1 Odd one", {"enumeration": "4"})
    assert "no printed count" in typed("A 1 ?", {})


def test_a_whole_typed_list_of_a_paper_that_prints_no_counts():
    """telegraph-2037: every light was refused for its count, which the 1930s Telegraph never printed."""
    import file_archive_org_puzzles as fa

    def typed(second, other):
        copy_ = {"entries": [{"number": 1, "direction": "across", "length": 9, "clue": {"text": "Od", **other}},
                             {"number": 2, "direction": "down", "length": 4, "clue": {"text": "Kept", **other}}]}
        puzzle, why = held.typed_copy(fa, copy_, {"1-across": ("Odd one", None), "2-down": second})
        return why or [{k: v for k, v in e["clue"].items() if k != "text"} for e in puzzle["entries"]]
    grid = {"enumeration": "4", "countFrom": "grid"}
    assert typed(("Kept", None), grid) == [{"enumeration": "9", "countFrom": "grid"}, {"enumeration": "4", "countFrom": "grid"}]
    assert "does not fit" in typed(("Kept", "4"), grid)
    # The Nation counts an answer of several words alone, and such a count must still fill its light.
    assert typed(("Kept", "1-3"), grid) == [{"enumeration": "9", "countFrom": "grid"},
                                             {"enumeration": "1-3", "separators": [{"at": 1, "mark": "-"}]}]
    assert "does not fit" in typed(("Kept", "1-4"), grid)
    assert "does not fit" in typed(("Kept", "1-3"), {"enumeration": "4"})
    assert "does not fit" in typed(("Kept", None), {"enumeration": "4"})
    assert "does not fit" in typed(("Kept (two words\u20142, 2)", None), {"enumeration": "4"})


def test_a_copy_holding_the_quicks_list_is_not_written():
    """sundaytel-841: one clue typed into a copy whose others were the Quick's filed all of them."""
    import file_archive_org_puzzles as fa
    import quick_set_held

    class Decide(Fa):
        def held_numbers(self, series):
            return set()

        def decide(self, verdict, puzzle, series, puzzles, filed, commit):
            verdict["wrote"] = commit(("held", verdict["number"]), puzzle, verdict)

    wrote = []
    for text, want in (("Wild", "gate: " + quick_set_held.HELD),
                       ("Honours one who said the British were coming", "files")):
        copy_ = {"id": "sundaytel-841", "source": {"acquiredBy": fa.TOOL},
                 "entries": [{"number": n, "direction": "across", "length": 4, "clue": {"text": text}}
                             for n in range(1, 31)]}
        got, _ = held.judge(Decide("."), lambda series, dry: lambda *a: not wrote.append(a), "sundaytel-841", copy_,
                            ("A/1", {"number": 841}), {}, False, typed=True)
        assert got["result"] == want, got
    assert len(wrote) == 1


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
