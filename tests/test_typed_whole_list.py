"""A typed list that is whole: each light has its own numbered line. What two clues share is then the setter's joke and a
figure in a clue is its own, while a line with another run into it is still refused. Every puzzle here is made up."""
import _path  # puts tools/ on sys.path

from types import SimpleNamespace

import file_held_copies as held
import file_typed_pages as typed
import ocr_clues
import provenance
import puzzle_integrity
import source_rows
from fa_clues import read_twice

FA = SimpleNamespace(concise_gale=lambda *a, **k: False, GALE_TELEGRAPH=None)
READERS = {"opus": None, "sonnet": None}


def copy_of(lengths):
    return {"id": "x-1", "source": {"retrievedFrom": sorted(provenance.OCR_CHANNELS)[0]}, "entries": [
        {"number": int(k.split("-")[0]), "direction": k.split("-")[1], "length": n, "clue": {"text": "Old", "enumeration": str(n)}}
        for k, n in lengths.items()]}


def refused(lengths, clues):
    """Why typed `clues` are not filed on lights of `lengths`: typed_copy's gate, or the lights the write gates name."""
    copy_ = copy_of(lengths)
    laid, groups = typed.link_groups(copy_, clues)
    puzzle, why = held.typed_copy(FA, copy_, laid, groups=groups)
    if why:
        return why
    typed.printed_repeats(puzzle, {k: ["opus", "sonnet"] for k in lengths}, READERS)
    flags = []
    puzzle_integrity.check_new_interleaved(None, puzzle, flags)
    return sorted({f[2].split(":")[0] for f in flags} | {k for ids in source_rows.duplicated_clues(puzzle["entries"]) for k in ids}
                  | {k for pair in read_twice(puzzle) for k in pair}
                  | {held.light_of(e) for e in puzzle["entries"]
                     if ocr_clues.bled(e["clue"]["text"], e["clue"].get("asPrinted") or ())})


LENGTHS = {"1-across": 5, "4-across": 7, "6-across": 5, "2-down": 4, "3-down": 6}
PLAIN = {"1-across": ("Tree by the old gate", "5"), "4-across": ("Sailor takes a turn", "7"), "6-across": ("Stop singing", "5"),
         "2-down": ("Little one weeps", "4"), "3-down": ("Baker lost a dozen", "6")}


def with_(**lines):
    return refused(LENGTHS, {**PLAIN, **{k.replace("_", "-"): v for k, v in lines.items()}})


def test_a_joke_two_clues_share_passes():
    assert with_() == []
    joke = "Duck seen on the pond"
    assert with_(**{"1_across": (joke, "5"), "6_across": (joke, "5")}) == []  # one clue twice
    assert with_(**{"1_across": ("One of my aunt's old hats is green", "5"), "3_down": ("One of my aunt's old hats is lost", "6")}) == []
    assert with_(**{"1_across": ("Garden furniture", "5"), "4_across": ("Swing on garden furniture", "7")}) == []  # a whole clue at its end
    assert with_(**{"1_across": ("Garden furniture", "5"), "4_across": ("Garden furniture we burn", "7")}) == []  # at its start


def test_a_line_run_into_another_is_refused_in_a_whole_list_too():
    other = "Sailor takes a turn"
    assert with_(**{"1_across": (f"Tree by the gate {other}", "5")}) == ["1-across"]  # the next line, its capital with it
    assert with_(**{"1_across": (f"{other} Tree by the gate", "5")}) == ["1-across"]  # the last line, before this one's
    assert with_(**{"1_across": (f"Tree by the gate 4 {other}", "5")}) == ["1-across"]  # with its number
    assert with_(**{"1_across": (f"Tree by the gate (5) {other}", "5")}) == ["1-across"]  # two counts, two clues
    assert with_(**{"1_across": ("Tree by the gate (5) Fellow drinks up", "5")}) == ["1-across"]  # whoever's the second is
    assert "does not fit" in with_(**{"1_across": (f"Tree by the gate {other}", "7")})  # the count is the other light's
    # a neighbour's tail, which leaves the neighbour short of its count
    assert "does not fit" in with_(**{"1_across": ("Tree by the old gate takes a turn", "5"), "4_across": ("Sailor", None)})
    copy_ = {k: v for k, v in PLAIN.items() if k != "4-across"}  # the other light has no line
    assert "missing ['4-across']" in refused(LENGTHS, {**copy_, "1-across": (f"Tree by the gate {other}", "5")})


def test_a_pair_is_not_excused_in_a_list_that_is_not_whole():
    entries = copy_of(LENGTHS)["entries"]
    for e in entries:
        e["clue"] = dict(zip(("text", "enumeration"), PLAIN[held.light_of(e)]))
    entries[0]["clue"]["text"] = entries[2]["clue"]["text"] = "Duck seen on the pond"
    assert len(typed.standing({"entries": entries})) == 5
    entries[1]["clue"] = {}
    puzzle = {"entries": entries}
    typed.printed_repeats(puzzle, {}, READERS)
    assert typed.standing(puzzle) == set() and source_rows.duplicated_clues(entries) == [["1-across", "6-across"]]


def test_a_figure_in_a_clue_is_its_own():
    for text in ("Tenant of No. 10 Downing", "Read about it (51) going ahead", "It may be (4, 6) and red too", "Fill it to 50. Drivers check it",
                 "25 Franc gold coin", "Selfish (more than one word) fellow", "4 Dog's finger"):
        assert with_(**{"1_across": (text, "5")}) == [], text
    # the figure is a light's and its own words follow
    assert with_(**{"1_across": ("Tree by the gate. 4 Sailor takes a turn", "5")}) == ["1-across"]
    assert with_(**{"1_across": ("No. 4 Sailor takes a turn", "5")}) == ["1-across"]


def test_a_groups_count_is_its_lights_however_the_link_is_typed():
    lengths = {"1-across": 4, "5-across": 4, "7-across": 6, "2-down": 4, "3-down": 7, "7-down": 5}

    def links(**lines):
        clues = {"1-across": ("Tree", "4"), "5-across": ("Seat", "4"), "7-across": ("Baker", "6"), "2-down": ("Bird", "4"),
                 "3-down": ("Sailor", "7"), "7-down": ("Songs", "5")}
        clues.update({k.replace("_", "-"): v for k, v in lines.items() if v})
        copy_ = copy_of(lengths)
        for k in [k.replace("_", "-") for k, v in lines.items() if v is None]:
            del clues[k]
        laid, groups = typed.link_groups(copy_, clues)
        puzzle, why = held.typed_copy(FA, copy_, laid, groups=groups)
        return why or {held.light_of(e): (e["group"], e.get("selfClued")) for e in puzzle["entries"] if e.get("group")}
    # two heads run into one light, which has a line for neither, or one that names both
    two = {"1-across": (["1-across", "2-down"], None), "5-across": (["5-across", "2-down"], None)}
    heads = {"1_across": ("(1, 2) Old tree", "4,4"), "5_across": ("(5, 2) Old seat", "4,4")}
    assert links(**heads, **{"2_down": None}) == two
    assert links(**heads, **{"2_down": ("See 1 and 5", None)}) == two
    # a label that names another light first, one with a clue of its own; and one light heading and ending
    assert links(**{"5_across": ("(1, 5) Old seat", "4,4")}) == {"5-across": (["1-across", "5-across"], ["1-across"])}
    chain = links(**{"1_across": ("(1, 5) Old tree", "8"), "5_across": ("(5, 2) Old seat", "4-4"), "2_down": ("See 5", None)})
    assert chain == {"1-across": (["1-across", "5-across"], ["5-across"]), "5-across": (["5-across", "2-down"], None)}
    # two tails and no label: the order the count cuts into
    assert links(**{"1_across": ("Old tree", "4,6,5"), "7_across": ("See 1", None), "7_down": ("See 1", None)}) \
        == {"1-across": (["1-across", "7-across", "7-down"], None)}
    # the count says which of 7 across and 7 down is meant; one that says neither, or a light there is not, stays refused
    assert links(**{"1_across": ("(1, 7) Old tree", "4,5")}) == {"1-across": (["1-across", "7-down"], ["7-down"])}
    assert "not linked" in links(**{"1_across": ("(1, 7) Old tree", "4,4")})
    assert "not linked" in links(**{"1_across": ("(1, 9) Old tree", "4")})


def test_a_count_is_read_as_the_page_prints_it():
    lengths = {"1-across": 8, "2-down": 4}

    def clue(text, count=None, other=("Bird.", "4"), shown=None):
        puzzle, why = held.typed_copy(FA, copy_of(lengths), {"1-across": (text, count), "2-down": other}, shown=shown)
        return why or {k: v for k, v in puzzle["entries"][0]["clue"].items() if k != "text"}
    assert clue("Old form (8 or 4,4)") == {"pairedCount": True} == clue("Old form (7 or 4,4)")
    assert "does not fit" in clue("Old form (7 or 4,5)")
    assert clue("Old form (8, two words)") == {} == clue("Old form (two words 8)")
    # no count on this line, two readings of it: the light's own length, marked as ours; one misprinted stays refused
    ours = {"enumeration": "8", "countFrom": "grid"}
    assert clue("Old form!", shown=lambda k, text: True) == ours
    assert "does not fit" in clue("Old form!") and "does not fit" in clue("Old form!", "7")
    assert clue("Old form", other=("Bird", None)) == ours  # and a list with no figure at all, in a paper that counts


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
