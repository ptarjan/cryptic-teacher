"""ocr_clues.held on the pick of the VLM: the pick's own word is not overridden by the readers' stray letter or a lost apostrophe, and a
letter-spaced word the pick prints is closed up when a reader prints its letters (lookalikes aside). Pure: no page, no model."""
import _path  # puts tools/ on sys.path

import ocr_clues


def test_stray_letter_does_not_override():
    # sundaytimes-2968 17 down: three readers printed "n" for the print's "no"
    cands = ["No Welshman, apparently. n bound to get away without harr (4-4)",
             "No Welshman, apparently, n bound to get away without harr (4-4)",
             "No Welshman, apparently, n bound to get away without harr (4-4)"]
    pick = "No Welshman, apparently, no bound to get away without harm"
    assert ocr_clues.held(pick, cands) == pick


def test_lost_apostrophe_does_not_override():
    pick = "Hair-do which probably gave away the fleeing piper's son"
    assert ocr_clues.held(pick, ["Hair-do which probably gave away the fleeing pipers son (7)"]) == pick


def test_spaced_word_closed_up():
    # telegraph-3670 32 across: the print is letter-spaced, two readers read "A110W" and "A II o w"
    cands = ["A110W Henry enough to cause death (6)", "A110W Henry enough to cause death (6)", "A II o w Henry enough to cause death (6)"]
    assert ocr_clues.held("A l l o w Henry enough to cause death", cands) == "Allow Henry enough to cause death"


def test_spaced_word_needs_a_reader():
    # no reader prints the word: the spaced text is left as it was, and held() still refuses its lone letters
    assert ocr_clues.respaced_pick("A l l o w Henry enough", ["Something else entirely (6)"]) == "A l l o w Henry enough"


def test_one_letter_slip_still_mended():
    # the rule held() keeps: a word no reading has, where every reading has one known word a letter from it, takes that word
    cands = ["Seat of the gait (4)", "Seat of the gait (4)"]
    assert ocr_clues.held("Seat of the gain", cands) == "Seat of the gait"


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
    print("ok")
