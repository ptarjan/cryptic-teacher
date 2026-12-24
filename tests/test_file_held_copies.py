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


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
