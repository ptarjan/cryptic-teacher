"""INDY_UNDER_SPAN: the third clue column's right edge (indy_under: its number's x plus one pitch, less 20) is moved out to the end of the column's own
measured span, where a white strip closes it. A pure test on the words both readers cached for independent-4030 (1999-09-17): first lines to x 1268, the
article's boxes from x 1326 beside them. No OCR, no page."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa


def words():
    out = []
    for i, (n, text, end) in enumerate([("3", "Type that is seen wearing", 1268), ("", "glasses (7)", 1088), ("5", "Greek character in Egypt", 1265)]):
        y = 4069 + 29 * i
        if n:
            out.append((918, y + 7, 933, y + 27, n))
        out.append((962, y, end, y + 34, text))
        out.append((1326, y, 1685, y + 30, "article words in the next print column"))
    return out


def test_span():
    ws = words()
    # the column's span ends at its longest line, before the article's white strip
    assert fa.indy_span_end(ws, 918, 4000, 4300, 2089) == 1268
    # no white strip: a box across the strip joins the article to the column, nothing is measured
    glued = ws + [(1260, 4160, 1700, 4190, "line run across")]
    assert fa.indy_span_end(glued, 918, 4000, 4300, 1700) is None
    # a span that runs to the crop's edge is not closed by anything
    assert fa.indy_span_end(ws, 918, 4000, 4300, 1268) is None
    # the edge indy_under sets (head 918 + pitch 364 - 20 = 1262) is moved out to it
    assert max(1262, fa.indy_span_end(ws, 918, 4000, 4300, 2089) or 0) == 1268


if __name__ == "__main__":
    test_span()
    print("ok")
