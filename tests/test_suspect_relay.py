"""SUSPECT_RELAY's check on the relaid text (fa.suspect_relay_ok): a clue held for a made-up word takes the readers' lines only where
the words it drops are OCR's own. Pure strings, as the replay over held 1950s Telegraphs printed them: no OCR, no page."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa


def ok(new, held, bad, printed=()):
    return fa.suspect_relay_ok(new, held, bad, set(printed))


def test_made_up_words_give_way():
    new = "Good parents don't let a child have it"
    assert ok(new, "Good parents don't lct a chlld have it", ["lct", "chlld"]) == new
    # a made-up word the lines print apart
    new = "There's nothing in the roll to indicate a bird"
    assert ok(new, "There's nothing intheroll to indicate a bird", ["intheroll"]) == new


def test_sound_words_keep_their_stops():
    # the held clue's own comma stands; only the made-up word was in doubt
    assert ok("To have this bone treated you must, of course. lie to begin with",
              "To have this bone treated vou must, of course, lie to", ["vou"]) == \
        "To have this bone treated you must, of course, lie to begin with"


def test_refused():
    # a held word a reader prints in the clue's lines ("is") is not simply lost
    assert not ok("Most of this country away from the sea", "Most of this country s awaj country is away from the sea",
                  ["s", "awaj"], ["is", "away"])
    # a lone letter left out with nothing in its place was a word of the print ("to be important")
    assert not ok("Wilde thought it important to this", "Wilde thought it important to b important this", ["b"])
    # a stub of the made-up word is no word of the print
    assert not ok("This fairy potentate might rob", "This fairy potentate might robam", ["robam"])
    # a stray sign for a letter
    assert not ok("Pole has only one $ for title", "Pole has only one t for title", ["t"])


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
