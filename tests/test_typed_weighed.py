"""What settles a clue the looks differ on (file_typed_pages.weigh), and a clue of figures and signs."""
import tempfile
from pathlib import Path

import _calls
import _path  # puts tools/ on sys.path
import file_typed_pages as ft
import ocr_clues


def weighed(typed, looks, line):
    """(each look's clues after weigh() has read the .settled `line`, what it settled, why the page is held)."""
    with tempfile.TemporaryDirectory() as tmp:
        def laid(kind, texts):
            out = {}
            for k, text in enumerate(texts):
                (folder := Path(tmp) / kind / f"look{k}").mkdir(parents=True)
                (folder / "x-1.txt").write_text(text, encoding="utf-8")
                out[folder.name] = folder
            return out
        typings, seen = laid("typed", [typed]), laid("looks", looks)
        (Path(tmp) / "looks" / "look0" / "x-1.settled").write_text(line, encoding="utf-8")
        out, so, why = ft.weigh(typings, seen, "x-1", Path(tmp) / "weighed")
        assert [(f / "x-1.txt").read_text(encoding="utf-8") for f in seen.values()] == looks  # what is on file stays
        now = ft.uncut(typings, out, "x-1", Path(tmp) / "uncut")
        return ({n: (f / "x-1.txt").read_text(encoding="utf-8").strip() for n, f in out.items()}, so, why,
                "CUT" not in (now["look0"] / "x-1.txt").read_text(encoding="utf-8"))


def test_the_printed_solution_settles_a_count_or_a_cut_end_one_look_agrees_with():
    typed, right, wrong = "D 5 Finished crossing! (5,4)\n", "D 5 Finished crossing! (3,4)", "D 5 Finished crossing! (5,4)\n"
    line = right + "\ta flat-topped 3\tALL OVER\t13 January 1970\n"
    out, so, why, _ = weighed(typed, [right + "\n", wrong], line)
    assert why is None and out == {"look0": right, "look1": "", "the printed solution": right}
    assert "ALL OVER" in so["5-down"][2] and "look1 read Finished crossing! (5,4)" in so["5-down"][2]
    # a look that left the end open agrees; one that read other letters, a wrong length, or no look at all does not
    cut, root = "D 2 Half of the roo{?} (6)\nCUT D 2\n", "D 2 Half of the root (6)\tthe t's foot\tCARROT\t23 December 1948\n"
    assert weighed(cut, ["D 2 Half of the root{?} (6)\n"], root)[2:] == (None, True)
    for typing, looks, said in ((cut, ["D 2 Half of the roof (6)\n"], root), (typed, [wrong], line),
                                (typed, [right + "\n"], line.replace("ALL OVER", "OVER ALL")), (typed, [right + "\n"], line.replace("a flat-topped 3", "")),
                                (typed, [right + "\n", "D 5 Finishing crossings! (3,4)\n"], line)):
        assert weighed(typing, looks, said)[2], (looks, said)


def test_a_blotted_count_stands_on_the_light_and_the_printed_solution():
    words = "D 21 A bit of a tremor seldom shows in this."
    line = f"{words} (6)\tone blot, 6 or 8\tMORSEL\t20 January 1952\n"
    out, so, why, _ = weighed(f"{words} ({{?}})\n", [f"{words} (8)\n"], line)
    assert why is None and out == {"look0": "", "the printed solution": f"{words} (6)"}
    assert so["21-down"][2].startswith(ft.BLOTTED) and "MORSEL" in so["21-down"][2] and "look0 read" in so["21-down"][2]
    # a count every typing read, one the digits seen do not allow, an answer of another length, other words: none stands
    for typed, said in ((f"{words} (8)", line), (f"{words} (1#)", line), (f"{words} ({{?}})", line.replace("MORSEL", "MORSELS")),
                        (f"{words.replace('bit', 'bite')} ({{?}})", line)):
        assert weighed(typed + "\n", [f"{words} (8)\n"], said)[2], (typed, said)
    assert ft.count_allowed(("Words (3, 1#)", None), "3,12") and not ft.count_allowed(("Words (3, 1#)", None), "4,12")


def test_the_note_of_a_blotted_count_is_written_once():
    puzzle = {"source": {}, "entries": [{"number": 21, "direction": "down", "clue": {"text": "Words", "enumeration": "6"}}]}
    row = {"rebuiltCounts": {"21-down": "6"}, "blottedCounts": {"21-down": "6"}}
    ft.mark_rebuilt(puzzle, row)
    ft.mark_rebuilt(puzzle, row)
    assert puzzle["source"]["readNote"] == ("The count of 21 down is blotted in the print and could not be read for sure; it is given "
                                            "as (6), which fits the grid and the paper's own solution.")
    assert puzzle["entries"][0]["clue"]["countFrom"] == "grid"


def test_three_looks_to_one_settle_a_cut_line_and_no_fewer():
    cut, one, other = "D 2 Finished i{?} charge (9)\nCUT D 2\n", "D 2 Finished in charge (9)\n", "D 2 Finished by charge (9)\n"
    line = one.strip() + "\tan n's two feet\n"
    out, so, why, cleared = weighed(cut, [one, one, one, other], line)
    assert (why, cleared, out["look3"]) == (None, True, "") and "look3 read Finished by charge (9)" in so["2-down"][2]
    for typing, looks in ((cut, [one, one, other]), (cut, [one, one, one, other, other]), (cut.split("CUT")[0], [one, one, one, other])):
        assert weighed(typing, looks, line)[2], looks


def looked_alike(typed, looks, line, misprinted=False):
    """(why the page is held, or None; the clue settled() files; what weigh() says of it): `typed` and `looks` are {reader: clue}."""
    with tempfile.TemporaryDirectory() as tmp:
        folders = {}
        for kind, of in (("typed", typed), ("looks", looks)):
            for name, clue in of.items():
                (folder := Path(tmp) / kind / name).mkdir(parents=True)
                (folder / "x-1.txt").write_text(f"D 37 {clue}\n", encoding="utf-8")
                folders.setdefault(kind, {})[name] = folder
        (next(iter(folders["looks"].values())) / "x-1.settled").write_text(line, encoding="utf-8")
        out, so, why = ft.weigh(folders["typed"], folders["looks"], "x-1", Path(tmp) / "weighed", misprinted)
        read = lambda of: {n: ft.held_copies.typed_clues([f / "x-1.txt"])[0] or {} for n, f in of.items()}
        return why, ft.settled(read(folders["typed"]), looks=read(out))[0].get("37-down"), (so.get("37-down") or [None])[-1]


ARGYLE = "(Last four letters missing) God bless the Duke of {}."


def test_a_look_alike_word_is_the_dictionary_word_one_reader_was_sure_of():
    typed = {"opus": ARGYLE.format("{Argyle?}"), "sonnet": ARGYLE.format("Argyie")}
    looks = {"opus-old": "God bless the Duke of Argyle.", "opus-c": ARGYLE.format("{Argyie?}"), "sonnet-m": ARGYLE.format("Argyie")}
    line = f"D 37 {ARGYLE.format('Argyle')}\ta stem, a gap and a dot; read Argyle, {{Argyle?}}, {{Argyie?}} and Argyie\n"
    right = (ARGYLE.format("Argyle"), None)
    why, clue, said = looked_alike(typed, looks, line)
    assert why is None and clue == right, (why, clue)
    assert "read for sure by opus-old" in said and "sonnet-m read Argyie" in said and "opus-c read {Argyie?}" in said
    # the sure reader may be one who typed the page
    assert looked_alike({**typed, "opus": right[0]}, {k: v for k, v in looks.items() if k != "opus-old"}, line)[:2] == (None, right)

    def held(typed=typed, looks=looks, line=line, **kw):
        return looked_alike(typed, looks, line, **kw)[0]
    swap = lambda of, a, b: {k: v.replace(a, b) for k, v in of.items()}
    assert "for sure" in held(looks={**looks, "opus-old": "God bless the Duke of {Argyle?}."})
    assert "does not say it was read Argyie" in held(line=line.replace(" and Argyie", ""))
    assert "does not say it was read {Argyie?}" in held(line=line.replace("{Argyie?}", "Argyie"))
    assert "Argyle is a word too" in held(line=line.replace("Duke of Argyle", "Duke of Argyie"))
    assert held(misprinted=True)  # the non-word may be the setter's
    # both spellings are words; letters that look nothing alike; another word differs, or is doubted, too
    words = lambda of: swap(swap(of, "Argyle", "bum"), "Argyie", "burn")
    assert "burn is a word too" in held(words(typed), words(looks), words({0: line})[0])
    assert "other words" in held(swap(typed, "Argyie", "Argyxe"), swap(looks, "Argyie", "Argyxe"), line.replace("Argyie", "Argyxe"))
    assert "other words" in held(looks={**looks, "sonnet-m": ARGYLE.format("Argyie").replace("bless", "save")})
    assert "differ in 2 words" in held(looks={**looks, "opus-c": ARGYLE.format("{Argyie?}").replace("Duke", "{Duke?}")})
    # one model's word is not two readers'
    assert "two readers" in held({"opus": typed["opus"]}, {k: looks[k] for k in ("opus-old", "opus-c")}, line)


def test_a_clue_of_figures_and_signs_alone_has_no_word_to_check():
    def odd(text):
        clue = {"text": text, "enumeration": "4"}
        ft.keep_printed({"id": "x-1", "entries": [{"number": 29, "direction": "across", "length": 4, "clue": clue}]}, set())
        return ocr_clues.suspect(text, printed=clue.get("asPrinted") or ())
    assert not odd("9\u22121+0=0") and odd("9\u22121+O=0") and odd("Nine\u22121 soneone")


if __name__ == "__main__":
    _calls.run(globals())
