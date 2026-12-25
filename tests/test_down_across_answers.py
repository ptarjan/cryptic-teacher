#!/usr/bin/env python3
"""DOWN and ACROSS are answers too: the blog readers that look for list
headings must not take such an answer for one, and an answer cell with a stray
mark is still an answer. Inline snippets; CI has no post cache."""
import _path  # puts tools/ on sys.path
import apply_blog_answers
import blog_lights
import corroborate
import parse_timesforthetimes as tftt


def test_corroborate():
    def row(*cells):
        return "<tr>" + "".join(f"<td>{c}</td>" for c in cells) + "</tr>"
    same_row = ('<table><tr><td colspan="3">ACROSS</td></tr>'
                + row("11", "<span>DOWN</span>", "Feathers (4)")
                + row("12", "<b>CAT</b>", "Pet, a reversal <u>down</u> (3)")
                + '<tr><td colspan="3">DOWN</td></tr>' + row("1", "<b>DOG</b>", "Pet (3)") + "</table>")
    assert [(k, f[0]) for k, f in corroborate.blog_rows(same_row)] == [
        ((11, "across"), "DOWN"), ((12, "across"), "CAT"), ((1, "down"), "DOG")]
    under = ('<p><b>Across</b></p><table>' + row("10.", "A bad-tempered over (6)")
             + row("", "<b>ACROSS</b>", "A + CROSS") + row("23.", "Pet (3)") + row("", "<b>CAT</b>", "")
             + row("", "<b>Down</b>") + row("1.", "Pet (3)") + row("", "<b>DOG</b>", "") + "</table>")
    assert [k for k, _f in corroborate.blog_rows(under)] == [(10, "across"), (23, "across"), (1, "down")]


def test_blog_lights():
    post = "ACROSS\n11\nDOWN\nFeathers (4)\n12\nPET\nDOWN\n1\nHARD=BOILED EGG\n"
    assert blog_lights.rows(post, ["DOWN", "PET", "HARDBOILEDEGG"]) == [
        ("DOWN", 11, "across"), ("PET", 12, "across"), ("HARDBOILEDEGG", 1, "down")]


def test_answer_lines():
    post = ("Across<br />11 Feathers (4)<br />DOWN<br />12 Pet (3)<br />CAT, a cat<br />"
            "Down<br />1 Pet (3)<br />DOG")
    assert apply_blog_answers.answer_lines(post) == [
        ("across", 11, "DOWN"), ("across", 12, "CAT, a cat"), ("down", 1, "DOG")]


def test_times_stray_marks():
    for printed, enum, answer in (("HARD=BOILED EGG", "4-6,3", "HARDBOILEDEGG"), ("ATHL;ETIC", "8", "ATHLETIC"),
                                  ("BEAT \u2018EM", "4,2", "BEATEM")):
        entries, _ = tftt.read_entries(["Across", "1", f"Some clue here ({enum})", printed])
        assert [e["answer"] for e in entries] == [answer], (printed, entries)


if __name__ == "__main__":
    for name, test in sorted(globals().items()):
        if name.startswith("test_"):
            test()
    print("ok")
