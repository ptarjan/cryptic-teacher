#!/usr/bin/env python3
"""apply_blog_answers reads an answer off a write-up line however the era prints it."""
import json
import tempfile
from pathlib import Path
from unittest import mock

import _path  # puts tools/ on sys.path
import apply_blog_answers as a

CASES = [
    ("R.U. for Rugby Union before BY PORT for left = RUBY PORT.  A drink", 8, "RUBYPORT"),
    ("CARD + US for Sir John Frederick Neville Cardus CBE, music critic", 6, "CARDUS"),
    ("E[LE]VEN", 6, "ELEVEN"),
    ("MUZZLE=guard,LOADER=ordeal*", 12, "MUZZLELOADER"),
    ("(hu)T, W.O. = Warrant Officer, HANDED = passed", 9, "TWOHANDED"),
    ("THISTLE, TH(anagram of LIST)E. Fortunately, a well-known plant", 7, "THISTLE"),
    ("Omitted.  Ask if you can't pick it.", 4, None),
]

TABLE = """<table><tr><th colspan="2"><b>Across</b></th></tr>
<tr><td>1</td><td>R.U. = RUBY PORT</td></tr></table>
<table><tr><th colspan="2"><b>Down</b></th></tr>
<tr><td>2</td><td>Omitted.</td></tr></table>"""

BREAKS = ("<p><strong>ACROSS</strong><br />1 <strong>MEALY BUG</strong> *(a blue gym)<br />"
          "9 <strong>ACAPULCO </strong>Cha of A CAP</p><p><strong>DOWN</strong><br />"
          "2 <strong>ENVISAGE </strong>ENVy</p>")


def tried():
    """would_file: only a post that still gives answers keeps a puzzle waiting for the filing run."""
    blank = {"id": "independent-1", "entries": [{}, {"solution": "A"}]}
    fill = {"1-across": "A"}
    for puzzle, verdict, want in (
            (blank, (fill, []), True),
            (blank, (fill, ["unmatched"]), False),
            ({**blank, "solutions": {"partial": ["1-across"]}}, (fill, []), False),
            ({**blank, "entries": [{"solution": "A"}]}, (fill, []), False),
            ({**blank, "id": "everyman-1"}, (fill, []), False)):
        with mock.patch.object(a, "cache_records", lambda p: [{}]), \
             mock.patch.object(a, "judge", lambda p, rec, partial, verdict=verdict: verdict):
            assert a.would_file(puzzle) is want, (puzzle, verdict)


def filed_from_the_cache():
    """file_cached: a blank puzzle of a cached series gets its post's answers; no other puzzle is written."""
    def puzzle(pid, *answers, **more):
        return {"id": pid, "number": 1, "entries": [{"solution": x} if x else {} for x in answers], **more}
    held = {p["id"]: p for p in (puzzle("independent-1", "", "A"), puzzle("independent-2", "A", "B"), puzzle("independent-3", ""),
                                 puzzle("independent-4", "", solutions={"partial": ["1-across"]}), puzzle("everyman-5", ""))}
    wrote = []
    with mock.patch.object(a.puzzle_paths, "find", lambda pid: pid if pid in held else None), \
         mock.patch.object(a, "read_puzzle_file", held.get), \
         mock.patch.object(a, "cache_records", lambda p: [{"link": "https://example.invalid/p"}]), \
         mock.patch.object(a, "judge", lambda p, rec, partial: ({}, ["unmatched"] if p["id"].endswith("3") else [])), \
         mock.patch.object(a, "write", lambda path, p, rec, fill: wrote.append(path)):
        assert a.file_cached([*held, "independent-9"], log=lambda line: None) == ["independent-1"]
    assert wrote == ["independent-1"], wrote


def missing_post():
    """A post the index names with no file in the cache is no post, not a write that raises."""
    row = {"id": 8190, "link": "https://example.invalid/p", "date": "2009-05-29"}
    puzzle = {"id": "independent-1", "number": 1, "date": "2009-05-22"}

    def gone(post_id):
        raise FileNotFoundError(post_id)

    with mock.patch.object(a, "cache_index", lambda: {("independent", 1): [row]}):
        assert a.post_posts(puzzle, gone) == []
        assert a.cache_records(puzzle, gone) == []


def main():
    tried()
    missing_post()
    filed_from_the_cache()
    for text, length, want in CASES:
        got = a.candidates(text, length)
        assert (got[0] if got else None) == want, (text, got, want)
    assert a.table_lines(TABLE)[0] == ("across", 1, "R.U. = RUBY PORT")
    assert a.table_lines(TABLE)[1][:2] == ("down", 2)
    rows = a.break_lines(BREAKS)
    assert [(d, n) for d, n, _ in rows] == [("across", 1), ("across", 9), ("down", 2)], rows
    assert a.candidates(rows[0][2], 8) == ["MEALYBUG"]
    # The number's cell spans the clue's row and the answer's, whose one cell is no heading; the
    # blogger's solving order stands before the answer (times-25975).
    spanned = ('<table><tr><td colspan="2"><strong>Across</strong></td></tr>'
               '<tr><td rowspan="2">1</td><td><u>Painting</u>, dull sort, capturing daughter poorly (8,4)</td></tr>'
               '<tr><td><strong>(16) FLATFORD MILL</strong> &#8211; FLAT + FORM around D, + ILL</td></tr>'
               '<tr><td colspan="2"><strong>Down</strong></td></tr>'
               '<tr><td rowspan="2">1</td><td>Pro, slack, finds excuse (7)</td></tr>'
               '<tr><td><strong>FORGIVE</strong> &#8211; FOR + GIVE</td></tr></table>')
    rows = a.table_lines(spanned)
    assert [(d, n) for d, n, _ in rows] == [("across", 1), ("down", 1)], rows
    assert a.candidates(rows[0][2], 12)[0] == "FLATFORDMILL", rows
    assert a.candidates(rows[1][2], 7)[0] == "FORGIVE", rows
    print("ok   apply_blog_answers reads table and <br> write-ups")

    daily = ("<p><strong>Across<br />\n</strong></p><p>1. Spider (5)<br />\n"
             "{<span style=\"color:#fff;\">WIDOW</span>} &#8211; hint</p>"
             "<p>9a &amp; 21d    Raging hell (6,4)<br />\n{<span>GRANGE HILL</span>} &#8211; anagram</p>"
             "<p><strong>Down</strong></p><p>2d  Typo (9)<br />\n{<span>DISORDERD</span>} &#8211; x</p>")
    assert [r[:3] for r in a.bigdave_rows(daily)] == [("across", 1, "WIDOW"), ("across", 9, "21d|GRANGE HILL"),
                                     ("down", 2, "DISORDERD")], a.bigdave_rows(daily)
    sunday = ("<p><strong>Across</strong></p><p>1a   Warship (10)<br />\n"
              "SUBMISSIVE &#8211; SUB + MISSIVE.</p><p>6a   Presidents (4)<br />\nThe first refers to Bush.</p>"
              "<p>24a   Perform (5,2)<br />\nSTAND-IN &#8211; hidden.</p>")
    assert [r[:3] for r in a.bigdave_rows(sunday)] == [("across", 1, "SUBMISSIVE"), ("across", 6, ""),
                                      ("across", 24, "STAND-IN")], a.bigdave_rows(sunday)
    linked = a.break_lines("<p><strong>Across</strong><br />28,7 <strong>FINGAL</strong> FIN GAL</p>", linked=True)
    assert linked == [("across", 28, "7|FINGAL – FINGAL FIN GAL")], linked
    puzzle = {"entries": [
        {"number": 28, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}},
        {"number": 7, "direction": "across", "length": 3, "position": {"x": 0, "y": 2}}]}
    assert a.blog_fill(puzzle, {"rows": linked})[0] == {"28-across": "FIN", "7-across": "GAL"}
    print("ok   apply_blog_answers reads bigdave44 posts and linked clues")

    # "24/17ac CHENIN BLANC" read as 24 across alone goes over the lights the file links (independent-8365).
    for e in puzzle["entries"]:
        e["group"] = ["28-across", "7-across"]
    whole = [("across", 28, "FIN GAL")]
    assert a.blog_fill(puzzle, {"rows": whole})[0] == {"28-across": "FIN", "7-across": "GAL"}
    # Not when its letters do not fill them exactly, nor over a light the post answers itself: the leading
    # light then reads its own line as any light does, and the other takes nothing from it.
    assert a.blog_fill(puzzle, {"rows": [("across", 28, "FIN GALA")]})[0] == {"28-across": "FIN"}
    assert a.blog_fill(puzzle, {"rows": whole + [("across", 7, "GUM")]})[0] == {"28-across": "FIN", "7-across": "GUM"}
    print("ok   apply_blog_answers splits a linked answer given whole on its leading light")

    grid = {"entries": [
        {"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}},
        {"number": 3, "direction": "across", "length": 3, "position": {"x": 0, "y": 2}},
        {"number": 2, "direction": "down", "length": 4, "position": {"x": 1, "y": 0}}]}
    fill = {"1-across": "ABC", "3-across": "DEF"}
    a.prose_fill(grid, fill, {"2-down": "A drink, BREW or tea, no brew on its own"})
    assert fill["2-down"] == "BREW", fill
    # Two words fit the crossings, so the prose does not settle it.
    fill = {"1-across": "ABC", "3-across": "DEF"}
    a.prose_fill(grid, fill, {"2-down": "Either BREW or BLEW"})
    assert "2-down" not in fill, fill
    # One crossing letter is too little for a capitalised word.
    fill = {"1-across": "ABC"}
    a.prose_fill(grid, fill, {"2-down": "A drink, BREW"})
    assert "2-down" not in fill, fill
    print("ok   apply_blog_answers fills a light only from a unique prose word that fits its crossings")

    # "BREWS" typed for the four-letter BREW: dropping the S is the only word that fits.
    fill = {"1-across": "ABC", "3-across": "DEF"}
    a.repair_fill(grid, fill, {"2-down": "BREWS"})
    assert fill["2-down"] == "BREW", fill
    # A typed answer already the right length, or three letters off, is left alone.
    fill = {"1-across": "ABC", "3-across": "DEF"}
    a.repair_fill(grid, fill, {"2-down": "BREWERS"})
    assert "2-down" not in fill, fill
    print("ok   apply_blog_answers mends a misprinted answer only to a unique lexicon word")

    # A light the post leaves out is no disagreement with the file's answer;
    # a different answer for a light the post does give still is.
    real = a.blog_fill
    puz = {"entries": [
        {"number": 1, "direction": "across", "length": 3, "solution": "ABC",
         "position": {"x": 0, "y": 0}},
        {"number": 2, "direction": "down", "length": 3, "solution": "XYZ",
         "position": {"x": 2, "y": 0}}]}
    try:
        a.blog_fill = lambda p, r: ({"2-down": "XYZ"}, [])
        assert not any("disagrees" in x for x in a.judge(puz, {}, True)[1])
        a.blog_fill = lambda p, r: ({"1-across": "ABC", "2-down": "QQQ"}, [])
        assert a.judge(puz, {}, True)[1][0].startswith("disagrees"), a.judge(puz, {}, True)
    finally:
        a.blog_fill = real
    print("ok   apply_blog_answers: a left-out light does not clash with the file")

    # A light entered altered by the puzzle's rule is never given its pre-alteration answer,
    # whether it is blank or holds the entry (groups.unaltered_answer, shared by every writer).
    for held_word in ("", "ABD"):
        alt = {"entries": [
            {"number": 1, "direction": "across", "length": 3, "solution": held_word,
             "alteration": {"from": "ABC"}, "position": {"x": 0, "y": 0}}]}
        try:
            a.blog_fill = lambda p, r: ({"1-across": "ABC"}, [])
            why = a.judge(alt, {}, True)[1]
            assert why and "altered" in why[0], why
        finally:
            a.blog_fill = real
    print("ok   apply_blog_answers refuses an altered light's pre-alteration answer")

    import contextlib
    import io
    import source_rows
    saved = dict(source_rows.SOURCE_ANSWER_WRONG)
    try:
        source_rows.SOURCE_ANSWER_WRONG.clear()
        source_rows.SOURCE_ANSWER_WRONG[("p-1", "1-across")] = ("ABD", "ABC", "test")
        ents = [{"number": 1, "direction": "across", "length": 3, "solution": "ABD",
                 "alteration": {"from": "ABC"}}]
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            source_rows.correct_source_answers("p-1", ents)
        assert ents[0]["solution"] == "ABD" and "altered" in err.getvalue(), (ents, err.getvalue())
        del ents[0]["alteration"]
        source_rows.correct_source_answers("p-1", ents)
        assert ents[0]["solution"] == "ABC"
    finally:
        source_rows.SOURCE_ANSWER_WRONG.clear()
        source_rows.SOURCE_ANSWER_WRONG.update(saved)
    print("ok   correct_source_answers leaves an altered light alone")

    # A post whose answers differ from the annotated answers is another puzzle's.
    ann = {"entries": [
        {"number": 1, "direction": "across", "length": 4, "position": {"x": 0, "y": 0},
         "annotation": {"spelling": "ALMS"}},
        {"number": 2, "direction": "down", "length": 6, "position": {"x": 0, "y": 0},
         "annotation": {"wordplay": {"op": "deletion", "gives": "LANCER"}}}]}
    assert "2-down" in a.annotation_clash(ann, {"2-down": "GALUMP"})
    assert a.annotation_clash(ann, {"1-across": "ALMS"}) == ""
    assert a.annotation_clash(ann, {"2-down": "LANCER"}) == ""
    assert "1-across" in a.annotation_clash(ann, {"1-across": "LAMP"})
    real = a.blog_fill
    try:
        a.blog_fill = lambda p, r: ({"1-across": "LAMP"}, [])
        assert a.judge(ann, {}, True)[1][0].startswith("disagrees with the annotated"), a.judge(ann, {}, True)
    finally:
        a.blog_fill = real
    print("ok   apply_blog_answers refuses a post that contradicts the annotated answers")

    # A row whose answer has the wrong length is dropped, not guessed: the
    # light is left out of the fill (so --partial lists it) and the rest stays.
    grid = {"entries": [
        {"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}},
        {"number": 4, "direction": "down", "length": 4, "position": {"x": 5, "y": 5}}]}
    fill, why = a.blog_fill(grid, {"blog": "bigdave44", "rows": [
        ("across", 1, "ROCKS"), ("down", 4, "MOIST")]})
    assert fill == {}, fill
    assert any(w.startswith("1-across") for w in why), why
    print("ok   apply_blog_answers drops a wrong-length row")

    # A clue in the numbered row and its answer in the unnumbered row below.
    table = ("<table><tr><th>Across</th></tr>"
             "<tr><td>1</td><td>Swallow displaying feathers (4)</td></tr>"
             "<tr><td> </td><td>Down &#8211; doubly defined</td></tr>"
             "<tr><td>3</td><td>ABC &#8211; a note</td></tr><tr><td></td><td>more on it</td></tr></table>")
    assert a.table_lines(table) == [("across", 1, "Down – doubly defined"), ("across", 3, "ABC – a note")], \
        a.table_lines(table)
    assert a.omitted_limit({"entries": [0] * 30}) == 3 and a.omitted_limit({"entries": [0] * 62}) == 6
    # A line read as its anagram's fodder does not contradict the answer on file.
    cross = {"dimensions": {"cols": 3, "rows": 3}, "entries": [
        {"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}, "solution": "TEA"},
        {"number": 1, "direction": "down", "length": 3, "position": {"x": 0, "y": 0}}]}
    real = a.blog_fill
    try:
        a.blog_fill = lambda p, r: ({"1-across": "EAT", "1-down": "TOE"}, [])
        assert a.judge(cross, {}) == ({"1-across": "TEA", "1-down": "TOE"}, []), a.judge(cross, {})
        a.blog_fill = lambda p, r: ({"1-across": "TIN", "1-down": "TOE"}, [])
        assert a.judge(cross, {})[1][0].startswith("disagrees with the file"), a.judge(cross, {})
    finally:
        a.blog_fill = real
    three = {"entries": [
        {"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}},
        {"number": 1, "direction": "down", "length": 3, "position": {"x": 0, "y": 0}},
        {"number": 2, "direction": "down", "length": 3, "position": {"x": 2, "y": 0}}]}
    assert a.misread(three, {"1-across": "GIS", "1-down": "TOE", "2-down": "ANT"}) == {"1-across"}
    assert a.misread(three, {"1-across": "TIS", "1-down": "TOE", "2-down": "ANT"}) == {"1-across", "2-down"}   # a tie
    assert a.misread(three, {"1-across": "TEA", "1-down": "TOE", "2-down": "ANT"}) == set()
    print("ok   apply_blog_answers reads two-row tables, a Jumbo's omissions and fodder lines")

    # The cached fifteensquared posts: a title names the series and the exact number.
    for title, want in [("Financial Times 15,218 by CRUX", ("ftcryptic", 15218)),
                        ("Financial Times 12476/Highlander &#8211; Gentle start", ("ftcryptic", 12476)),
                        ("Guardian Genius No 281", ("genius", 281)),
                        ("Guardian 23,914 by Brummie &#8211; Pretty tough", ("cryptic", 23914)),
                        ("Independent 6256 / Phi", ("independent", 6256)),
                        ("Guardian Quiptic 1,234 by Pipeline", None),
                        ("Independent on Sunday 1,123 by Cyclops", ("indysunday", 1123)),
                        ("Independent 26 November", None),
                        ("Starting today - the Financial Times crossword", None)]:
        assert a.title_key(title) == want, (title, a.title_key(title), want)
    # A line of clue then a line of answer (the FT's, the Independent's older posts).
    post = ("<p>ACROSS<br />1 Spray it over again (3)<br />ABC &#8211; anagram</p>"
            "<p>DOWN<br />2 Not a clue<br />x<br />1 Tree (3)<br />ADE &#8211; hmm</p>")
    assert a.answer_lines(post) == [("across", 1, "ABC – anagram"), ("down", 1, "ADE – hmm")], a.answer_lines(post)
    # A clue with no enumeration, its answer alone in bold capitals on the next line.
    post = ("<p><strong>Across</strong></p><p>1 Made-up clue<br /><strong>TEA</strong><br />A charade.</p>"
            "<p>4/2 Another made-up clue<br /><strong>GREEN TEA</strong><br />2 of these</p>"
            "<p>5 A note with no answer<br />then more prose</p>")
    assert a.answer_lines(post) == [("across", 1, "TEA"), ("across", 4, "GREEN TEA")], a.answer_lines(post)
    # Down headed and Across not, and a heading in the first of a table row's cells.
    table = ("<table><tr><td>1</td><td><b>TEA</b></td></tr>"
             "<tr><td>Down:</td><td><b> </b></td><td></td></tr><tr><td>1</td><td><b>TOE</b></td></tr></table>")
    assert a.post_rows(table)[0] == [("across", 1, "TEA"), ("down", 1, "TOE")], a.post_rows(table)
    # Capitals spread through the wordplay answer a light only where two crossings agree and they make a word.
    spread = {"entries": [
        {"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}},
        {"number": 1, "direction": "down", "length": 3, "position": {"x": 0, "y": 0}},
        {"number": 2, "direction": "down", "length": 3, "position": {"x": 2, "y": 0}}]}
    lines = [("across", 1, "a caT EAts"), ("down", 1, "TOE"), ("down", 2, "ANT")]
    assert a.blog_fill(spread, {"blog": "fifteensquared", "rows": lines})[0].get("1-across") == "TEA"
    for other in ([("across", 1, "a caT OAts"), *lines[1:]], lines[:2]):
        assert "1-across" not in a.blog_fill(spread, {"blog": "fifteensquared", "rows": other})[0], other
    # Only a post inside the window of the puzzle's date answers it; the first reading
    # that passes judge() stands for the post, and no request is made.
    puz = {"id": "ftcryptic-77", "number": 77, "date": "2020-01-10", "dimensions": {"cols": 3, "rows": 3},
           "entries": [
               {"number": 1, "direction": "across", "length": 3, "position": {"x": 0, "y": 0}, "solution": None},
               {"number": 1, "direction": "down", "length": 3, "position": {"x": 0, "y": 0}, "solution": None}]}
    body = {"content": {"rendered": "<p>ACROSS<br />1 Spray it over again (3)<br />ABC &#8211; x</p>"
                                    "<p>DOWN<br />1 Tree (3)<br />ADE &#8211; y</p>"}}
    held = dict(a._index)
    try:
        a._index.clear()
        a._index["rows"] = {("ftcryptic", 77): [
            {"id": 1, "date": "2020-01-12T00:00:00", "link": "https://x/1"},
            {"id": 2, "date": "2021-06-01T00:00:00", "link": "https://x/2"}]}
        got = a.cache_records(puz, read=lambda post_id: body)
        assert [r["link"] for r in got] == ["https://x/1"], got
        assert not a.judge(puz, got[0])[1]
        assert a.cache_records({**puz, "number": 78, "id": "ftcryptic-78"}, read=lambda post_id: body) == []
    finally:
        a._index.clear()
        a._index.update(held)
    print("ok   apply_blog_answers reads the cached fifteensquared posts by title, number and date")

    # Grading a puzzle of ours against its post: all lights fit, then confirmed / changed
    # (half or more ours, differing answers words) / conflicting (fewer ours).
    def post(across, down, extra=""):
        return {"content": {"rendered": f"<p>ACROSS<br />1 Spray (3)<br />{across} &#8211; x{extra}</p>"
                                        f"<p>DOWN<br />1 Tree (3)<br />{down} &#8211; y</p>"}}
    mine = {**puz, "entries": [{**puz["entries"][0], "solution": "COT"}, {**puz["entries"][1], "solution": "COW"}]}
    held = dict(a._index)
    try:
        a._index.clear()
        a._index["rows"] = {("ftcryptic", 77): [{"id": 1, "date": "2020-01-12T00:00:00", "link": "https://x/1"}]}
        for body, want in [(post("COT", "COW"), "confirmed"), (post("CAT", "COW"), "changed"),
                           (post("CAT", "CAR"), "conflicting"), (post("COT", "COW", " Update: see comment 3"), "confirmed")]:
            outcome, fill, _link = a.fitting_fill(mine, read=lambda post_id, body=body: body)
            assert outcome == want, (outcome, want)
        assert a.fitting_fill(mine, read=lambda post_id: post("CAT", "COW", " Update: see comment 3"))[0] == "confirmed"
        assert a.fitting_fill({**mine, "number": 78}, read=lambda post_id: body)[0] == "no post"
        # A post differing from an answer our solver was sure of, in a cell no light crosses,
        # is left for a reader; where the solver was not sure it stands.
        sure = {**mine, "solutions": {"looked": {"1-across": {"answer": "COT", "sure": 95, "flag": False}}}}
        assert a.fitting_fill(sure, read=lambda post_id: post("CAT", "COW"))[0] == "hand"
        unsure = {**mine, "solutions": {"looked": {"1-across": {"answer": "COT", "sure": 35, "flag": True}}}}
        assert a.fitting_fill(unsure, read=lambda post_id: post("CAT", "COW"))[0] == "changed"
        # A post that doubts its own answer ("(?)") does not dissent.
        assert a.fitting_fill(unsure, read=lambda post_id: post("CAT", "COW", " (?)"))[0] == "confirmed"
    finally:
        a._index.clear()
        a._index.update(held)
    print("ok   apply_blog_answers grades a puzzle of ours against its cached post")
    model_solve_graded()


def model_solve_graded():
    """A model's solve whose write-up arrives later takes the blog's answers, records the miss
    and loses that clue's hint; a graded one or a post short of a light is left alone."""
    def entry(direction, answer):
        return {"number": 1, "direction": direction, "length": 3, "position": {"x": 0, "y": 0},
                "solution": answer, "annotation": {"definitions": []}}
    puz = {"id": "timesjumbo-9999", "number": 9999, "date": "2013-03-30", "dimensions": {"cols": 3, "rows": 3},
           "entries": [entry("across", "COT"), entry("down", "COW")],
           "solutions": {"origin": "model", "model": "opus", "date": "2026-01-01"}}
    assert a.ungraded_solve(puz)
    assert not a.ungraded_solve({**puz, "solutions": {}})
    assert not a.ungraded_solve({**puz, "solutions": {**puz["solutions"], "graded": {"1-down": "x"}}})

    def rec(*rows):
        return {"link": "https://x/1", "date": "2013-04-01", "readings": [list(rows)]}
    import puzzle_write
    wrote, root, write = [], puzzle_write.ROOT, a.write_puzzle_file
    with tempfile.TemporaryDirectory() as tmp:
        puzzle_write.ROOT = Path(tmp)
        a.write_puzzle_file = lambda path, puzzle: wrote.append(puzzle)
        try:
            short = rec(("across", 1, "CAT"))
            assert a.grade_post(None, puz, [short], False, lambda line: None) != "graded"
            assert not wrote
            full = rec(("across", 1, "CAT"), ("down", 1, "COW"))
            assert a.grade_post(None, puz, [full], False, lambda line: None) == "graded"
            misses = json.loads((Path(tmp) / "tools" / "data" / "blind_misses.json").read_text())
        finally:
            puzzle_write.ROOT, a.write_puzzle_file = root, write
    across, down = wrote[0]["entries"]
    assert across["solution"] == "CAT" and "annotation" not in across, across
    assert down["solution"] == "COW" and "annotation" in down, down
    assert wrote[0]["solutions"]["blog"] and "model" not in wrote[0]["solutions"], wrote[0]["solutions"]
    assert misses == {"timesjumbo-9999": {"1-across": "COT"}}, misses
    print("ok   apply_blog_answers grades a model's solve against its write-up")


if __name__ == "__main__":
    main()
