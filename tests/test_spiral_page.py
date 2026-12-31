#!/usr/bin/env python3
"""A page whose Along answers are one spiral over the whole grid and whose Athwart ones go straight in across it (Listener 3902)."""
import _path  # puts tools/ on sys.path
import open_grid

SIZE = (7, 7)
WORDS = 'The "Along" entries fill the whole grid, but the last one is an unclued abbreviation.'


def page():
    """A 7 x 7 one, down its left edge first, whose last two squares no Athwart answer comes to."""
    run = next(run for run in open_grid.spirals(SIZE) if run[:2] == [(0, 0), (0, 1)])
    letters = {sq: chr(65 + k * 11 % 26) for k, sq in enumerate(run)}

    def line(squares, **more):
        return {**more, "clue": {"text": "x"}, "solution": "".join(letters[sq] for sq in squares), "path": " ".join(f"{x},{y}" for x, y in squares)}
    cuts = [0, 8, 15, 22, 30, 38, 47, 49]
    lines = [line(run[a:b]) for a, b in zip(cuts, cuts[1:])]
    lines[0]["heading"], lines[6]["clue"] = "ALONG", {"text": "See preamble"}
    # the last strip and the first are one answer's, and the second strip has no number
    first, _, *rest = [[sq for sq in strip if sq not in run[47:]] for strip in open_grid.strips_athwart(run, SIZE)]
    lines.append(line([*first, *rest[-1]], label=f"1, {len(rest) + 1}", heading="ATHWART"))
    lines += [line(strip, label=str(n)) for n, strip in enumerate(rest[:-1], 2)]
    lines.append({"label": str(len(rest) + 1), "clue": {"text": "See 1"}, "noAnswer": True})
    entries = open_grid.row_entries(["." * 7] * 7)
    for e in entries:
        e["solution"] = "".join(letters[x, e["position"]["y"]] for x in range(7))
    return {"preamble": WORDS, "dimensions": {"cols": 7, "rows": 7}, "lightPaths": "line", "looseClues": True, "openGrid": {"way": "spiral"},
            "squareLabels": [[""] * 7 for _ in range(7)], "entries": entries, "offGrid": lines,
            "preambleGrants": [{"grants": ["noDefinition"], "clues": ["7-offgrid"], "count": 1, "words": "the last one is an unclued abbreviation"}]}


def refused(why, change):
    p = page()
    change(p)
    found = open_grid.faults(p)
    assert any(why in one for one in found), (why, found)


def test_there_are_eight_spirals_in_and_each_takes_every_square_once():
    found = list(open_grid.spirals(SIZE))
    assert len(found) == 8 == len({tuple(run) for run in found}) and all(len(run) == 49 == len(set(run)) for run in found)
    assert found[0][-1] == (3, 3)


def test_a_strip_goes_in_as_far_as_the_spiral_turns_beside_it():
    run = next(run for run in open_grid.spirals((13, 13)) if run[:2] == [(0, 0), (0, 1)])
    strips = {strip[0]: strip for strip in open_grid.strips_athwart(run, (13, 13))}
    assert len(strips) == 36
    assert strips[0, 1] == [(0, 1), (1, 1)] and strips[10, 0] == [(10, 0), (10, 1)] and len(strips[0, 4]) == 5
    assert max(map(len, strips.values())) == 7      # to the middle, and not out again


def test_a_page_of_one_spiral_proves_its_athwart_answers():
    assert open_grid.faults(page()) == []
    p = page()
    for item in (*p["entries"], *p["offGrid"]):
        item.pop("solution", None)
        item.pop("path", None)
    assert open_grid.faults(p) == []       # not solved yet


def test_what_is_no_such_page_is_refused():
    refused("does not say that the Along entries", lambda p: p.update(preamble="The method of entry must be deduced."))
    refused("are not 1, 2, 3", lambda p: p["offGrid"][8].update(label="40"))
    refused("its lists are Along", lambda p: p["offGrid"][7].update(heading="DOWN"))


def test_a_fill_that_is_no_spiral_or_goes_in_another_way_is_refused():
    def swap(p):
        p["offGrid"][0], p["offGrid"][1] = p["offGrid"][1], p["offGrid"][0]
        p["offGrid"][0]["heading"] = p["offGrid"][1].pop("heading")

    def renumber(p):
        p["offGrid"][8]["label"], p["offGrid"][9]["label"] = p["offGrid"][9]["label"], p["offGrid"][8]["label"]

    def reverse(p):
        item = p["offGrid"][9]
        item["path"], item["solution"] = " ".join(reversed(item["path"].split())), item["solution"][::-1]
    refused("are not one spiral", swap)
    refused("does not come after number", renumber)
    refused("does not go straight in from the edge", reverse)
    refused("does not read in the grid", lambda p: p["offGrid"][9].update(solution="?" * len(p["offGrid"][9]["solution"])))


def test_only_the_entry_said_to_be_unclued_may_be_crossed_by_none():
    refused("the preamble does not say that it is unclued", lambda p: p.pop("preambleGrants"))


def test_a_few_athwart_answers_do_not_prove_the_grid():
    def few(p):
        p["offGrid"][7:] = [{**p["offGrid"][8], "label": "1", "heading": "ATHWART"}]
        p["preambleGrants"][0]["clues"] = [f"{k}-offgrid" for k in range(1, 8)]
    refused("too few to prove a fill", few)


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
