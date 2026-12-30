"""Two forms the early papers print, which are no reader's slip: a quotation opening on a clipped 'Ere (two raised marks
side by side) and a word count that says how long the words are, "(two words of four)";
and a note that speaks of each word, "(one letter omitted in each word)"."""
import _calls
import _path  # puts tools/ on sys.path
import fa_clues
import interleaved
import punctuation


def test_a_quote_opens_on_a_clipped_ere():
    assert not punctuation.faults("It fell off the table, saying, ''Ere we go!'")
    assert punctuation.faults("It fell off the table, saying, ''Erect it!'")


def test_a_word_count_names_their_length():
    assert not fa_clues.count_spliced("Every shepherd liked to make this boast (two words of four).")
    assert not fa_clues.count_spliced("A boast (two words of four letters)")
    assert fa_clues.count_spliced("Every shepherd liked to make this boast (two words of the day).")


def test_a_note_may_speak_of_each_word():
    said = "suam non intermisceat undam (one letter omitted in {} word)."
    assert all(not interleaved._COUNT_WITH_WORDS.search(said.format(which)) for which in ("a", "each", "every"))
    assert interleaved._COUNT_WITH_WORDS.search(said.format("the next"))


if __name__ == "__main__":
    _calls.run(globals())
