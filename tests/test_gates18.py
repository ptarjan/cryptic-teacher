"""Rules of tools/file_typed_pages.py for a black-square grid printed lopsided, and a look that saw no count. Made-up words."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


LOPSIDED = ["...#.", ".#...", ".....", ".#.#.", "....."]


def full_clues(rows):
    return {light: ("Words here", str(n)) for light, n in typed.lengths_of(rows).items()}


def test_a_lopsided_grid_stands_only_where_every_count_is_its_lights():
    clues = full_clues(LOPSIDED)
    assert typed.lopsided(LOPSIDED, clues)
    light = next(iter(clues))
    assert not typed.lopsided(LOPSIDED, {**clues, light: ("Words here", None)})
    assert not typed.lopsided(LOPSIDED, {**clues, light: ("Words here", "2")})
    assert not typed.lopsided(LOPSIDED, {k: v for k, v in clues.items() if k != light})
    assert not typed.lopsided(LOPSIDED, None)


def test_a_look_that_saw_no_count_drops_a_typed_one():
    def left(look, row=True, more=None, reader="Iron used so."):
        readings, looks = {"sonnet": {"4-down": (reader, "7")}}, {"opus-1": {"4-down": (look, None)}, **(more or {})}
        typed.counts_unseen("x-1", readings, looks, {"x-1": {"4-down": "seen"}} if row else {})
        return readings["sonnet"]["4-down"][1], looks["opus-1"]["4-down"][0]
    assert left("Iron used so. (no count printed)") == (None, "Iron used so.")
    assert left("Iron used so.") == ("7", "Iron used so.")  # a look that says nothing of the count
    assert left("Iron used so. (no count printed)", row=False)[0] == "7"
    assert left("Tin used so. (no count printed)")[0] == "7"
    assert left("Iron used so. (no count printed)", more={"opus-2": {"4-down": ("Iron used so.", "7")}})[0] == "7"


if __name__ == "__main__":
    _calls.run(globals())
