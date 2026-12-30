"""run_on_foot: a Quick clue set run on under the cryptic's own lists is cut off on any paper by the page's layout alone (plain
script, no pytest). The lines are those of the Sunday Telegraph's Two-in-One of 1998-03-01 (No 1915) and the Times's of 1974."""
import _calls
import _path  # puts tools/ on sys.path
import fa_page as fp


GRID = (0, 0, 900, 900)
CRYPTIC = [(1000, 100, 1200, 130, "ACROSS"), (1000, 140, 1500, 170, "1 Hothouses in a tangle (8)"),
           (1600, 100, 1800, 130, "DOWN"), (1600, 140, 2100, 170, "1 Pay for hostilities, we hear (8)")]
QUICKIE = [(1000, 500, 1400, 530, "Quickie 1630"),
           (1000, 540, 1500, 570, "ACROSS: 7 Report (8) 9 Kill (6)"), (1600, 540, 2100, 570, "DOWN: 1 Funny (8) 2 Error (4) 3"),
           (1600, 580, 2100, 610, "Swiss river (6)")]


def test_the_quick_set_under_the_lists_is_cut_at_its_band():
    assert fp.run_on_foot([[w] for w in CRYPTIC + QUICKIE], GRID) == 500
    assert fp.run_on_foot([[w] for w in CRYPTIC + QUICKIE]) == 500
    assert fp.run_on_foot([[w] for w in CRYPTIC], GRID) is None


def test_a_solution_a_first_clue_and_a_clues_end_are_no_second_set():
    solution = [(1000, 540, 1500, 570, "ACROSS: 5 Total, 8 Purse"), (1600, 540, 2100, 570, "DOWN: 1 Daises, 2 Icon")]
    assert fp.run_on_foot([[w] for w in CRYPTIC + solution], GRID) is None
    own_down = [CRYPTIC[0], CRYPTIC[1], (1000, 300, 1500, 330, "DOWN 1 Pay for hostilities (8)"),
                (1000, 340, 1500, 370, "2 Large in stature (4)")]
    assert fp.run_on_foot([[w] for w in own_down], GRID) is None
    ends = [(1600, 180, 2100, 210, "down 9 across (5)"), (1600, 220, 2100, 250, "3 Disuse (8)")]
    assert fp.run_on_foot([[w] for w in CRYPTIC + ends], GRID) is None


def test_a_columns_reply_is_cut_the_same_way():
    own = "DOWN\n1 Pay for hostilities, we hear (8)\n2 Large in stature (4)"
    assert fp.run_on_text_cut(own + "\nQuickie 1630\nDOWN: 1 Funny (8) 2 Error (4) 3\nSwiss river (6)") == own
    assert fp.run_on_text_cut(own) == own


def test_the_run_on_clues_are_told_apart():
    assert fp.run_on_clues(["DOWN: 1 Funny (8) 2 Error (4) 3", "Swiss river (6)"]) == ["Funny", "Error", "Swiss river"]


if __name__ == "__main__":
    _calls.run(globals())
