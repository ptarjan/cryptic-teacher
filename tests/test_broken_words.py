"""Words broken over two lines of a clue (nation-337, 1949-11-19; nation-310, 1949-04-23) and a blank's last letter (nation-133)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa
import ocr_clues


def test_split_word_after_another_pair_is_joined():
    # one reader lost the hyphen: "no conse / quence." The pair "no conse" was taken first, so "conse quence" was never tried
    assert ocr_clues.clean("A quartet in a test of no conse quence.") == "A quartet in a test of no consequence."


def test_space_after_initials():
    assert ocr_clues.clean("F.D.is associated with the R this implies.") == "F.D. is associated with the R this implies."
    assert ocr_clues.clean("e.g.this") == "e.g.this"


def test_blank_keeping_its_last_letter_stands_when_every_reading_sets_it():
    text = '"When Adam — d, and Eve span, Who was then the gentleman?"'
    held = fa.held_strays(text, [text, text])
    assert held == ["d,"]
    assert ocr_clues.suspect(text, printed=held) == []
    assert fa.held_strays(text, [text]) == []
    assert ocr_clues.suspect(text) == [("d,", "a stray letter")]


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
