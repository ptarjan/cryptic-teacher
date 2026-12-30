"""A word of the preamble that the print has lost: two readers' {?} in one place, filed as a mark and never guessed."""
import _listener_page  # before any tool: it sets the media folder

import _calls
import damaged_print
import page_puzzle
import puzzle_integrity
import reconstruct_grid
import solve_packet

ROWS = [".....", ".....", ".....", ".....", "....."]
CLUES = "".join(f"{way[0].upper()} {n} The old road by clue {n}{way[0]} ({len(cells)})\n" for (n, way), cells in reconstruct_grid.light_cells(ROWS).items())
SAID = "The unchecked letters name a farmer, {?} Norfolk miller and a weaver of long ago."


def filed(folder, patch, one, two):
    return _listener_page.filed(folder, patch, {"txt": CLUES, "grid": "\n".join(ROWS) + "\n", "note.txt": f"title: Made up\npreamble: {one}\n"},
                                {"note.txt": f"title: Made up\npreamble: {two}\n"})


def test_two_readers_who_mark_one_place(tmp_path, monkeypatch):
    result, p = filed(tmp_path, monkeypatch, SAID, SAID)
    assert result.startswith("passes on Actions"), result
    assert p["preamble"] == SAID.replace("{?}", "\u25af") and damaged_print.preamble_faults(p["preamble"]) == []
    assert "a word the print has lost" in "\n".join(solve_packet.preamble_lines(p))
    assert "farmer, <em>[a word unreadable in print]</em> Norfolk" in "".join(page_puzzle.special_instructions(p))


def test_readers_who_do_not_agree_hold_it(tmp_path, monkeypatch):
    for other in (SAID.replace("{?}", "the"), SAID.replace("farmer, {?}", "{?} farmer,"), SAID.replace("{?}", "{the?}"), SAID.replace("Norfolk", "Suffolk")):
        assert filed(tmp_path, monkeypatch, SAID, other)[0].startswith("held"), other
    assert filed(tmp_path, monkeypatch, *[SAID.replace("name", "{?} {?} {?}")] * 2)[0].startswith("held")
    assert damaged_print.preambles_agreed([SAID]) == [SAID] and damaged_print.preambles_agreed(["a w{?}rd"] * 2) == ["a w{?}rd"] * 2


def test_the_mark_is_a_whole_word():
    for text, needle in (("a w\u25afrd", "stands alone"), ("a \u25af\u25af word", "stands alone"), ("\u25af a \u25af b \u25af c", "3 words lost")):
        flags = []
        puzzle_integrity.check_preamble({"id": "x-1", "entries": [], "preamble": text}, flags)
        assert any(needle in why for *_, why in flags), (text, flags)


if __name__ == "__main__":
    _calls.run(globals())
