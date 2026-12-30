"""The rules of tools/file_typed_pages.py for a linked label's silent partner (Listener 154). Made-up words."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as typed


GROUPS = [["4-down", "3-down"]]


def test_the_heads_line_typed_again_under_its_silent_partner_is_no_line():
    def left(tail):
        return typed.silent_labels_off({"4-down": ("Words here", None), "3-down": (tail, None)}, GROUPS, ["3-down"])
    assert "3-down" not in left("4 rev. & 3. Words here")
    assert "3-down" in left("4 rev. & 3. Other words")
    assert "3-down" in left("Words here")  # no label: a line of its own


def test_the_head_is_asked_for_the_marks_of_its_silent_partners_line():
    def why(label, silent=("3-down",), text="4 rev. & 3. Words here"):
        head = {"number": 4, "direction": "down", "clue": {"text": "Words here"}, "group": ["4-down", "3-down"], "label": label}
        tail = {"number": 3, "direction": "down", "clue": {"missing": True}}
        typing = {"4-down": ("Words here", None), "3-down": (text, None)}
        return typed.lost_print({"entries": [head, tail]}, {"opus": typing}, "", list(silent))
    assert why("4 rev. & 3.") is None
    assert "3-down" in why("4 & 3.")  # the head's label lost the "rev."
    assert "3-down" in why("4 rev. & 3.", silent=())
    assert "3-down" in why("4 rev. & 3.", text="3 rev. Another clue")


if __name__ == "__main__":
    _calls.run(globals())
