import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ftp


def test_one_unread_part_is_rebuilt_from_the_light():
    said = {"13-across": ("Query method (3, 2, {?}, 2)", None), "6-down": ("Stanza (7,{?},5)", None),
            "1-down": ("Two lost ({?}, 2, {?})", None), "2-down": ("All lost ({?})", None),
            "3-down": ("Too short ({?}, 6)", None), "4-down": ("(4, 6) Linked ({?}, 6)", None),
            "5-down": ("(5, 7) Master (4, 2) of none ({?}, 6)", None)}
    lengths = {"13-across": 10, "6-down": 15, "1-down": 9, "2-down": 9, "3-down": 6, "4-down": 15, "5-down": 15, "7-down": 15}
    kept = dict(said)
    assert ftp.rebuilt_counts({"sonnet": said}, lengths) == {"13-across": "3,2,3,2", "6-down": "7,3,5", "4-down": "24,6"}
    assert said["13-across"] == ("Query method", "3,2,3,2")
    assert {k: v for k, v in said.items() if k not in ("13-across", "4-down", "6-down")} \
        == {k: v for k, v in kept.items() if k not in ("13-across", "4-down", "6-down")}


def test_a_down_clue_under_an_across_number():
    lengths = {"19-across": 6, "20-down": 7}
    clues = {"19-across": ("A", "6"), "19-down": ("B", "7")}
    assert ftp.misnumbered_across(lengths, clues) == ("19-down", "20-down")
    assert ftp.misnumbered_across(lengths, {**clues, "19-down": ("B", "6")}) is None
    assert ftp.misnumbered_across({"20-down": 7}, {"19-down": ("B", "7")}) is None


if __name__ == "__main__":
    _calls.run(globals())
