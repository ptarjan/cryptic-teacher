"""A preamble that tells of another paper's Editor holds no prize notice, and one may say what "1D" is with the way closed up."""
import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft


DIGEST = ("The Editor of Reader's Digest once was heard to remark that his job consisted of 'cutting out the boring bits'. "
          "In order that the newly appointed Reader's Digest Editor may get in some early practice we offer this exercise.")


def test_another_papers_editor_is_no_notice():
    assert not ft.loose_notice(DIGEST)


def test_the_notice_beside_that_story_still_is():
    assert ft.loose_notice(DIGEST + " Entries should be sent to the Editor.")
    assert ft.loose_notice("Entries should be addressed to the Editor of The Listener.")
    assert ft.loose_notice("Entries should be addressed to the Editor of THE LISTENER, Broadcasting House.")


def test_a_light_named_with_its_way_closed_up():
    said = "1D is an appropriate phrase from the stanza, the 116 letters of which may be found useful."
    assert ft.told_of_light(said, {"1-down", "2-down"}) == {"1-down"}
    assert not ft.told_of_light("In 1 a word from the verse is used.", {"1-across"})


if __name__ == "__main__":
    _calls.run(globals())
