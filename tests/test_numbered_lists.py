"""A page that numbers each list of its clues from 1 (`numberedLists`, tools/numbered_lists.py): a made-up one, filed from two readers'
typing and held to the lights and numbers its lists and bars make."""
import _calls
import _listener_page  # before any tool: it sets the media folder

import copy

import numbered_lists
import puzzle_integrity
import puzzle_tags

GRID = "...r...\n...r...\n...r...\nbbb.bbb\n...r...\n...r...\n...r...\n"
ROWS = GRID.split()
#: The middle row and column are one light each, so a second page reads them alone and leaves the rest two to a line.
LISTS = "Home first | across | 1-3\nAway first | across | 5-7\nCentre | across | 4-4\nHome second | down | 1-7\n"
WORDS = "river stone cloud paper light table music bread glass horse train plant north south dance fruit money water chair house beach".split()


def page(lists=LISTS, grid=GRID, once=False, alone=False):
    """The files of the page whose lists and bars are these, each clue as the lists have it."""
    told = numbered_lists.read_lists(lists)
    found, why = numbered_lists.lights(told, grid.split())
    assert not why, why
    lines, at, heading = [], {}, None
    for n, (name, number, (ours, way), cells) in enumerate(found):
        if name != heading:
            lines.append(f"# {name.upper()} (TOTAL {n + 90})")
            heading = name
        lines.append(f"{way[0].upper()} {ours} [{number if alone else f'{number} {name}'}] The {WORDS[n % len(WORDS)]} by the old road number {n + 20} ({len(cells)})")
        at.setdefault(cells[0], []).append(number)
    numbers = [f"{n} {y} {x}" for (y, x), held in at.items() for n in (sorted(set(held)) if once else held)]
    return {"txt": "\n".join(lines) + "\n", "grid": grid, "lists": lists, "numbers": "\n".join(numbers) + "\n",
            "note.txt": "title: Made up\npreamble: The score card has four innings, each of its own list.\n"}


def checked(p):
    flags = []
    for check in (puzzle_integrity.check_paths, puzzle_integrity.check_numbering, puzzle_integrity.check_grid, puzzle_integrity.check_clue_groups):
        check(p, flags)
    return flags


def test_the_page_files_under_its_own_numbers(tmp_path, monkeypatch):
    result, p = _listener_page.filed(tmp_path, monkeypatch, page())
    assert result.startswith("passes on Actions"), result
    assert not checked(p), checked(p)
    assert "numberedLists" in puzzle_tags.KEY_TAGS["puzzle"]
    assert p["squareLabels"][0][0] == "1 1" and [g["heading"] for g in p["clueGroups"]][0].startswith("HOME FIRST")
    assert next(e for e in p["entries"] if e["label"] == "2 Home first")["position"] == {"x": 4, "y": 0}
    for wrong in (lambda p: p["entries"][0].update(label="2 Home first"), lambda p: p["squareLabels"][0].__setitem__(0, "1 2"),
                  lambda p: p["clueGroups"].reverse(), lambda p: p["numberedLists"].pop(), lambda p: p["numberedLists"][0].update(lines=[3, 1]),
                  lambda p: p["clueGroups"][0]["lights"].reverse(), lambda p: p.pop("lightPaths")):
        bad = copy.deepcopy(p)
        wrong(bad)
        assert numbered_lists.faults(bad, ROWS), "a page that is not what its lists make passes"


def test_lists_from_two_ends_share_each_line():
    rows = ["..r..", "...r.", "..r..", ".r...", "..r.."]
    lists = numbered_lists.read_lists("A | across | 1-5\nB | back | 5-1\nC | down | 1-5\n")
    assert numbered_lists.lights(lists, rows)[1], "a row of three squares and a lone one is no two lights"
    rows = ["..r...", "...r..", "..r...", "..r...", "...r..", "..r..."]
    lists = numbered_lists.read_lists("A | across | 1-6\nB | back | 6-1\nC | down | 1-6\n")
    found, why = numbered_lists.lights(lists, rows)
    assert not why, why
    assert [cells for name, n, _, cells in found if (name, n) == ("B", 1)] == [[(5, 5), (5, 4), (5, 3)]]
    twice = {(0, 0): [1, 1]}
    numbers = {(y, 0): [y + 1] for y in range(6)} | {(y, 5): [6 - y] for y in range(6)} | {(0, x): [x + 1] for x in range(1, 5)} | {(0, 5): [6]}
    assert numbered_lists.printed(found, {**numbers, **twice})[0, 0] == "1 1"
    assert numbered_lists.printed(found, numbers)[0, 0] == "1", "a number that is both lights' may be printed once"
    assert numbered_lists.printed(found, {**numbers, (2, 0): [4]}) == (2, 0)


def test_a_list_goes_on_from_the_one_before(tmp_path, monkeypatch):
    """Listener 3248: across 1 to 16, down 17 to 30, and a square that starts one of each prints both."""
    on = "Across | across | 1-7\nDown | down | 1-7 | from 14\n"
    result, p = _listener_page.filed(tmp_path, monkeypatch, page(on, alone=True))
    assert result.startswith("passes on Actions"), result
    assert not checked(p), checked(p)
    assert p["squareLabels"][0][0] == "1 14" and p["numberedLists"][1]["from"] == 14
    assert {e["label"] for e in p["entries"]} == {str(n) for n in range(1, 27)}
    for wrong in (lambda p: p["numberedLists"][1].pop("from"), lambda p: p["numberedLists"][1].update({"from": 15}),
                  lambda p: p["entries"][0].update(label="1 Across")):
        bad = copy.deepcopy(p)
        wrong(bad)
        assert numbered_lists.faults(bad, ROWS), "numbers that do not go on pass"
    assert "does not go on" in numbered_lists.lights(numbered_lists.read_lists(on.replace("14", "15")), ROWS)[1]


def test_what_the_readers_do_not_say_holds_it(tmp_path, monkeypatch):
    good = page()
    other = {"txt": good["txt"].replace("[2 Home first]", "[3 Home first]", 1)}
    for why, files, second in (("two readers who type", good, {"lists": LISTS.replace("1-7", "7-1")}),
                               ("two readers who type", good, {"numbers": good["numbers"].replace("1 0 0\n", "2 0 0\n", 1)}),
                               ("of every reader", good, {"lists": None}),
                               ("is typed as", {**good, **other}, None),
                               ("which the lists do not make", {**good, "numbers": good["numbers"].replace("1 0 0\n", "3 0 0\n", 1)}, None),
                               ("is in 0 lists", {**good, "lists": LISTS.replace("1-7", "1-6")}, None)):
        result, _ = _listener_page.filed(tmp_path, monkeypatch, files, second)
        assert why in result, (why, result)


if __name__ == "__main__":
    _calls.run(globals())
