"""Two closer looks alike go before a typing's slip that is no word, and before nothing else (file_typed_pages.looked_over_slips)."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft


def over(typed, *looks, names=("opus", "second", "sonnet"), count="6"):
    said = {n: {"11-down": v if isinstance(v, tuple) else (v, count)} for n, v in zip(names, looks)}
    out = ft.looked_over_slips(said, [{"11-down": (typed, count)}])
    return out.get("11-down", (None,))[0]


HELPS = "This helps to keep a train on the rails"


def test_a_slip_that_is_no_word_yields_to_two_looks():
    assert over("This heips to keep a train on the rails", HELPS, HELPS) == HELPS
    assert over("There is one sailor n the middle", *["There is one sailor in the middle"] * 2, count=None) == "There is one sailor in the middle"
    spaced = "These people tried to strengthen the navy"
    assert over("These people t r i e d t o strengthen the navy", spaced, spaced) == spaced


def test_a_known_word_or_a_count_is_no_slip():
    assert over("This helped to keep a train on the rails", HELPS, HELPS) is None
    assert over("This heips to keep the train on the rails", HELPS, HELPS) is None
    assert over("This heips to keep a train on the rails", (HELPS, "5"), (HELPS, "5")) is None
    assert over(HELPS, HELPS, HELPS) is None


def test_an_odd_word_two_typings_have_alike_may_be_the_prints():
    odd = {"11-down": ("This heips to keep a train on the rails", "6")}
    said = {n: {"11-down": (HELPS, "6")} for n in ("opus", "sonnet")}
    assert ft.looked_over_slips(said, [odd, odd]) == {}
    assert ft.looked_over_slips(said, [odd, {"11-down": ("This hclps to keep a train on the rails", "6")}])


def test_one_reader_or_a_look_apart_settles_nothing():
    typed = "This heips to keep a train on the rails"
    assert over(typed, HELPS) is None
    assert over(typed, HELPS, HELPS, names=("opus", "opusb")) is None
    assert over(typed, HELPS, HELPS, "This keeps to keep a train on the rails") is None
    assert over("This helps to keep a train on the rails", *["This heips to keep a train on the rails"] * 2) is None


if __name__ == "__main__":
    _calls.run(globals())
