"""Lights a page numbers with a half, "3½" (tools/lettered.py): a made-up page filed from two readers' typing, its links, its order,
the solver's packet and the crawlable page."""
import _listener_page  # before any tool: it sets the media folder

import copy

import _calls
import apply_solution
import groups
import lettered
import page_puzzle
import puzzle_integrity
import see_clue
import solve_packet
import typed_dry_run
import typed_forms

GRID = "..r...\n....b.\n......\n.b....\n......\n..r...\n"
NUMBERS = "1 0 0\n2 0 1\n3 0 2\n3½ 0 3\n4 0 5\n5 1 0\n6 2 0\n6½ 2 4\n7 3 0\n8 4 0\n9 5 0\n10 5 3\n"
LENGTHS = {("A", "1"): 3, ("A", "[3½]"): 3, ("A", "5"): 6, ("A", "6"): 6, ("A", "7"): 6, ("A", "8"): 6, ("A", "9"): 3, ("A", "10"): 3,
           ("D", "1"): 6, ("D", "2"): 4, ("D", "3"): 6, ("D", "[3½]"): 6, ("D", "4"): 6, ("D", "[6½]"): 4}
WORDS = "river stone cloud paper light table music bread glass horse train plant world night".split()
CLUES = {light: f"The {word} by the old road ({n})" for word, (light, n) in zip(WORDS, LENGTHS.items())}
LINK = {("A", "[3½]"): "(3½, 7) The whale by the old road (9)", ("A", "7"): "See 3½"}


def text(changed=()):
    return "".join(f"{way} {name} {clue}\n" for (way, name), clue in {**CLUES, **dict(changed)}.items() if clue)


def filed(folder, patch, changed=(), numbers=NUMBERS, **more):
    return _listener_page.filed(folder, patch, {"txt": text(changed), "grid": GRID, "numbers": numbers,
                                                "note.txt": "title: Made up\npreamble: The clues are made up.\n"}, **more)


def named(puzzle):
    return {(e.get("label") or str(e["number"]), e["direction"]): e for e in puzzle["entries"]}


def faults(puzzle):
    flags = []
    for check in (puzzle_integrity.check_paths, puzzle_integrity.check_numbering, puzzle_integrity.check_grid):
        check(puzzle, flags)
    return [why for *_, why in flags]


def test_what_a_half_is():
    assert lettered.names("3½") == ["3½"] and not lettered.names("3½ a") and not lettered.names("½")
    assert [lettered.place(e) for e in ({"number": 4}, {"number": 31, "label": "3½"}, {"number": 4, "label": "4D"})] == [4, 3.5, 4]
    assert lettered.written(3.5) == "3½" and lettered.written(3) == "3"
    assert not lettered.by_letter([["3½", "4"]]) and lettered.by_letter([["3½", "a"]])
    # a half names both of its square's lights, also where capitals and small letters are apart
    assert [lettered.name_of([["3½", "A a"]], 0, 0, way) for way in ("across", "down")] == ["3½", "3½"]


def test_a_page_is_filed_with_its_numbers_as_printed(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch)
    assert result.startswith("passes on Actions"), result
    assert p["squareLabels"][0] == ["1", "2", "3", "3½", "", "4"] and faults(p) == []
    lights = named(p)
    assert lights["3½", "across"]["number"] == lights["3½", "down"]["number"] == 11 and lights["6½", "down"]["number"] == 12
    assert [name for name, way in lights if way == "down"] == ["1", "2", "3", "3½", "4", "6½"]
    assert "label" not in lights["4", "down"]
    # a reader may leave the brackets out
    plain = text().replace("[", "").replace("]", "")
    assert _listener_page.filed(tmp_path, monkeypatch, {"txt": plain, "grid": GRID, "numbers": NUMBERS,
                                                        "note.txt": "title: Made up\npreamble: The clues are made up.\n"})[1]["entries"] == p["entries"]


def test_a_cross_reference_links_to_it(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch, LINK)
    assert result.startswith("passes"), result
    head, tail = named(p)["3½", "across"], named(p)["7", "across"]
    assert head["group"] == ["11-across", "7-across"] and head["clue"] == {"text": "The whale by the old road", "enumeration": "9"}
    assert tail["clue"]["text"] == "See 3½"
    # the head prints no label, or is the one with the whole number, or the tail has the half
    for changed, ids in (({**LINK, ("A", "[3½]"): "The whale by the old road (9)"}, ["11-across", "7-across"]),
                         ({("A", "5"): "(5, 3½) The whale by the old road (9)", ("A", "[3½]"): "See 5"}, ["5-across", "11-across"]),
                         ({("A", "[3½]"): "(3½, 6½D) The whale by the old road (7)", ("D", "[6½]"): "See 3½ across"}, ["11-across", "12-down"])):
        result, p = filed(tmp_path, monkeypatch, changed)
        assert result.startswith("passes") and [e["group"] for e in p["entries"] if e.get("group")] == [ids], (result, ids)
        assert not any("11" in (e["clue"].get("text") or "") or "12" in (e["clue"].get("text") or "") for e in p["entries"])


def test_what_the_filer_holds(tmp_path, monkeypatch):
    for how, needle in (({"changed": {("A", "7"): "See 9½"}}, "names 9½, which no square"),
                        ({"changed": {**LINK, ("A", "[3½]"): "(3½, 7) The whale by the old road (8)"}}, "'3½-across'"),
                        ({"changed": {("D", "[6½]"): None}}, "no clue is typed for the light 6½"),
                        ({"changed": {("D", "[3½]"): None, ("D", "[2½]"): "The whale by the old road (6)"}}, "at the letter 2½"),
                        ({"numbers": NUMBERS.replace("3½ 0 3", "12½ 0 3"), "changed": {
                            ("A", "[3½]"): None, ("D", "[3½]"): None, ("A", "[12½]"): "The whale by the old road (3)", ("D", "[12½]"): "The snail by the old road (6)"}},
                         "no number 12"),
                        ({"second": {"numbers": NUMBERS.replace("6½", "5½")}}, "held")):
        result, _ = filed(tmp_path, monkeypatch, **how)
        assert result.startswith("held") and needle in result, (needle, result)


def test_a_page_with_no_half_is_read_as_before():
    assert typed_forms.our_halves("(3, 7) The whale (9)", None) == ("(3, 7) The whale (9)", None)
    assert typed_forms.our_halves("3½ pints, say", {("3½", "across"): (11, 3)}) == ("3½ pints, say", None)
    p = {"entries": [{"number": 7, "direction": "across", "clue": {"text": "See 11"}}, {"number": 11, "direction": "across", "clue": {"text": "(11, 7) A"}}]}
    was = copy.deepcopy(p)
    assert typed_forms.printed_halves(p) is None and p == was


def test_pointers():
    assert groups.is_pointer("See 3½") and groups.pointer_target("See 3½ down") == 3.5 and groups.pointer_target("See 3") == 3
    assert not groups.is_pointer("See 3½ pints")
    entry = lambda number, words, **more: {"number": number, "direction": "across", "length": 3, "clue": {"text": words}, **more}
    entries = [entry(3, "Made with 7"), entry(7, "See 3½"), entry(11, "The other half of 7 (3)", label="3½")]
    assert see_clue.pointer(entries[1]) == (3.5, None) and see_clue.source(entries, entries[1])[0] is entries[2]
    assert "no clued light numbered 4½" in see_clue.source(entries, entry(8, "See 4½"))[1]
    assert see_clue.spans("With 3½ or 3", 3) == [(11, 12)] and see_clue.spans("With 3½ or 3", 3.5) == [(5, 7)]


def test_the_packet_and_the_page_say_the_printed_number(tmp_path, monkeypatch):
    p = filed(tmp_path, monkeypatch, LINK)[1]
    packet = solve_packet.packet(p)
    assert "11-across is 3½ across" in packet and "[printed 3½]" in packet and "LIGHTS NAMED BY LETTERS" not in packet
    assert packet.index("\n3-down") < packet.index("\n11-down") < packet.index("\n4-down")
    down = "".join(page_puzzle.clue_list("Down", sorted((e for e in p["entries"] if e["direction"] == "down"), key=lettered.place), p, False))
    assert down.index("<span>3 down") < down.index("<span>3½ down") < down.index("<span>4 down") and "11 down" not in down
    bare = page_puzzle.no_explanation({"label": "3½", "lineName": "3½ down", "clue": {"missing": True}})
    assert "only its number in the grid" in bare


def test_a_fill_is_held_to_the_crossings(tmp_path, monkeypatch):
    p = filed(tmp_path, monkeypatch)[1]
    assert apply_solution.check_geometry(p) == []
    rows = ["ABCDEF", "GHIJKL", "MNOPQR", "STUVWX", "YZABCD", "EFGHIJ"]
    fill = {groups.entry_id(e): "".join(rows[y][x] for x, y in groups.cells(e)) for e in p["entries"]}
    assert apply_solution.check_fill(p, fill)[2] == []
    assert apply_solution.check_fill(p, {**fill, "11-down": "XJPVBH"})[2] != []


def test_the_dry_run_takes_the_typing():
    for end, typed in ((".numbers", NUMBERS), (".txt", text(LINK)), (".txt", "A 3½ The whale (3)\n")):
        assert typed_dry_run.text_faults(typed.encode(), end) is None, typed_dry_run.text_faults(typed.encode(), end)


if __name__ == "__main__":
    _calls.run(globals())
