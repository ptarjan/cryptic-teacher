"""CUT_SHORT: a line ending short of its window's right edge is a cut line where a wider window's longer line runs past that edge."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

NARROW = (3699, [(3388, 4101, 3677, 4122, "21 A mischievous child"), (3417, 4130, 3698, 4150, "feature of an ancient")])
WIDE = (4031, [(3388, 4101, 3828, 4123, "21 A mischievous child reveals one"), (3417, 4130, 3782, 4150, "feature of an ancient city (6)")])


def test_short_line_pairs_with_longer_line_past_the_edge():
    pairs = fa.edge_short_pairs([NARROW, WIDE])
    assert (["a", "mischievous", "child"], ["child", "reveals", "one"]) in pairs
    assert not fa.edge_pairs([NARROW, WIDE])  # no box touches the window's edge: the old rule found no cut line


def test_short_line_stays_when_the_longer_line_stops_inside_the_edge():
    inside = (4031, [(3388, 4101, 3690, 4123, "21 A mischievous child xx")])
    assert not [p for p in fa.edge_short_pairs([NARROW, inside]) if p[0][-1] == "child"]


def test_clue_is_laid_with_the_longer_line():
    pairs = fa.edge_short_pairs([NARROW, WIDE])
    assert fa.edge_laid("A mischievous child feature of an ancient city", pairs, fragment=False) == "A mischievous child reveals one feature of an ancient city"


def test_misread_tail_is_not_laid():
    wide = (4031, [(3388, 4101, 3828, 4123, "21 A mischievous child reveals sbout")])
    assert not fa.edge_short_pairs([NARROW, wide])


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
