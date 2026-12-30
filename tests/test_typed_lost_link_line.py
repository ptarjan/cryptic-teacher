"""A linked clue whose line our reading lost, or set at the label's further light, keeps the typed label's lights."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft
import typed_forms


def linked(own, text="(43, 44) A favourite resort of the ancients"):
    clues = {"43-across": (text, None)}
    laid = {"43-across": {"text": text, "enumeration": None}}
    ft.label_tails(laid, own, clues, {"43-across": 5, "44-across": 4})
    return laid["43-across"].get("group")


def test_the_heads_clue_read_at_the_further_light_is_no_clue_of_its_own():
    assert linked({"43-across": {"text": ""}, "44-across": {"text": "A favourite resort of the ancients"}}) == ["43-across", "44-across"]


def test_another_clue_at_the_further_light_still_stops_the_label():
    assert linked({"43-across": {"text": ""}, "44-across": {"text": "Some other words"}}) is None


def test_a_line_our_reading_lost_whole_says_nothing_against_the_label():
    assert linked({}) == ["43-across", "44-across"]


def test_a_star_after_the_label_is_the_labels():
    assert typed_forms.LABEL_STARS.sub(r"\1 ", "A 14 (14, 15)* Presumably seen") == "A 14 (14, 15) Presumably seen"


if __name__ == "__main__":
    _calls.run(globals())
