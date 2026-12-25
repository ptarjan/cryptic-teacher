"""trove_solution_ocr.outread: a solution grid's word the readers' own letters do not bear goes blank."""
import _path  # puts tools/ on sys.path
import _calls
import trove_solution_ocr as tso

CELLS = [(0, 0), (0, 1), (0, 2), (0, 3)]


def outread(word, sure="....", top="????", wholes=()):
    sures = {rc: set(ch) for rc, ch in zip(CELLS, sure) if ch != "."}
    return tso.outread(word, CELLS, sures, dict(zip(CELLS, top)), set(wholes))


def test_a_word_no_reader_names_a_letter_of():
    assert outread("FETE", top="EFES", wholes={"FETE", "FEEE"})


def test_a_sure_letter_the_word_does_not_hold():
    assert outread("SEEN", sure="ME..", top="EEAA", wholes={"SEEN"})


def test_a_sure_misread_the_dictionary_settles():
    cells = [(0, i) for i in range(8)]
    sures = {rc: {ch} for rc, ch in zip(cells, "PAYEMENT")}
    assert not tso.outread("PAVEMENT", cells, sures, {}, set())


def test_the_classifier_may_outvote_a_sure_letter():
    assert not outread("FISH", sure="XISH", top="FISH", wholes={"XISH"})


def test_but_not_over_a_word_read_whole_that_keeps_every_sure_letter():
    assert outread("LULL", sure="PUM.", top="LILL", wholes={"PUMP"})
    assert not outread("LULL", sure="LULL", top="LULL", wholes={"PUMP", "LULL"})


def test_a_word_read_whole_and_named_by_the_classifier_outvotes_a_sure_letter():
    cells = [(0, i) for i in range(6)]
    sures = {rc: {ch} for rc, ch in zip(cells, "BAZZLE")}
    top = dict(zip(cells, "DAZZLE"))
    assert not tso.outread("DAZZLE", cells, sures, top, {"BAZZLE", "DAZZLE"})
    assert tso.outread("DAZZLE", cells, sures, top, {"BAZZLE"})


def test_a_word_no_reading_contradicts():
    assert not outread("DUFF", sure="DU..", wholes={"DUFF"})


def test_only_the_doubted_lights_ask_the_classifier():
    lts = {(1, "across"): CELLS}
    asked = []

    def glyphs_of(cells):
        asked.extend(cells)
        return {}

    everys = [dict(zip(CELLS, "DUFF"))]
    assert tso.outread_lights(lts, {(1, "across"): "DUFF"}, everys, [{}], None, glyphs_of)[0] == {}
    assert asked == []


if __name__ == "__main__":
    _calls.run(globals())
