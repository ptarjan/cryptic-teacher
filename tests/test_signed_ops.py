"""The two indicator rules (noIndicator, unindicatedBare) agree on which ops a clue signs without a word of their own."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import validate_annotations as V
import validate_shape_ops as ops


def counts(tree):
    return V.unindicated_ops(tree), V.unindicated_uncovered(tree)


def holder(note):
    return {"op": "container", "parts": [{"words": "canned", "gives": "TIN", "note": note},
                                         {"words": "Provided", "gives": "IF"}]}


def picks(*indicators):
    words = ("dance", "yourself", "dizzy", "deserving")
    return {"op": "charade", "parts": [
        {"op": "first" if i == 0 else "nth", **({"n": i + 1} if i else {}), "parts": [{"words": w}],
         **({"indicators": [{"text": ind}]} if ind else {})}
        for i, (w, ind) in enumerate(zip(words, indicators))]}


class SignedOps(unittest.TestCase):
    def test_a_phrase_meaning_in_x_signs_its_container(self):
        self.assertEqual(counts(holder("canned means in a tin")), (0, 0))

    def test_a_note_that_does_not_say_in_x_leaves_it_unsigned(self):
        self.assertEqual(V.unindicated_ops(holder("a tin is a can")), 1)

    def test_a_noted_unsignalled_anagram_is_the_eras_to_allow(self):
        # times-6810 20a MON AMI, 22d NEATH
        import style_profile

        def bare(note, **extra):
            return {"op": "anagram", "parts": [{"words": "Dry aim", "note": note, **extra}]}

        said = bare("no word signals the shuffle")
        self.assertEqual(counts(said), (0, 0))
        self.assertEqual(V.unindicated_ops(bare("a dry target")), 1)
        self.assertEqual(V.unindicated_ops(bare("no word signals the shuffle", gives="MYRIAD")), 1)
        inside = {"op": "charade", "parts": [said, {"words": "king", "gives": "R"}]}
        self.assertEqual(V.unindicated_ops(inside), 1)
        for date, want in (("1952-01-01", 0), ("1969-12-31", 0), ("1970-01-01", 1), (None, 1)):
            errors = []
            style = style_profile.of({"id": "times-1", "date": date})
            style_profile.emit(style, "anagram.unsignalled", errors, [], ops.check_unsignalled_anagram,
                               "1A", {"wordplay": said}, errors)
            self.assertEqual(len(errors), want, date)

    def test_a_noted_unsignalled_homophone_is_the_eras_to_allow(self):
        # times-3696 11a DULAC
        import style_profile

        def bare(note):
            return {"op": "homophone", "spelt": "DULAC",
                    "parts": [{"words": "are you short of anything", "gives": "DYOULACK", "note": note}]}

        said = bare("D'you lack? No word signals the sound")
        self.assertEqual(counts(said), (0, 0))
        self.assertEqual(V.unindicated_ops(bare("D'you lack?")), 1)
        inside = {"op": "charade", "parts": [said, {"words": "king", "gives": "R"}]}
        self.assertEqual(V.unindicated_ops(inside), 1)
        for pid, date, want in (("times-1", "1941-12-31", 0), ("times-1", "1960-01-01", 1), ("times-1", None, 1),
                                ("sundaytimes-1", "1950-01-01", 1)):
            errors = []
            style = style_profile.of({"id": pid, "date": date})
            style_profile.emit(style, "homophone.unsignalled", errors, [], ops.check_unsignalled_sound,
                               "1A", {"wordplay": said}, errors)
            self.assertEqual(len(errors), want, (pid, date))

    def test_a_pin_up_signs_its_reversal(self):
        tree = {"op": "reversal", "parts": [{"words": "a glamour girl", "gives": "PIN", "note": "a pin-up"}]}
        self.assertEqual(counts(tree), (0, 0))

    def test_one_indicator_signs_a_diagonal(self):
        self.assertEqual(counts(picks("Progressively", None, None, None)), (0, 0))
        self.assertGreater(V.unindicated_ops(picks(None, None, None, None)), 0)

    def test_a_compound_names_its_own_pick(self):
        # telegraph-21636 20d TROOP, independent-10190 6d STARLING, ftcryptic-14530 18a EPIC
        import repairs
        for word, letter in (("Tynemouth", "T"), ("Redpoll", "R"), ("Eraserhead", "E")):
            tree = {"op": "charade", "parts": [{"words": word, "gives": letter}, {"words": "movie", "gives": "PIC"}]}
            fixed, used = repairs.repair_tree(tree, f"{word}, movie", None, repairs.fixers("bareInitial"))
            self.assertEqual(used, ["bareInitial"], word)
            self.assertEqual(fixed["parts"][0], {"op": "first", "parts": [{"words": word}]})
            self.assertEqual(counts(fixed), (0, 0), word)

    def test_a_preamble_that_picks_initials_signs_the_pick(self):
        # ftcryptic-15000 2d INBRIEF
        says = [{"grants": ["first"]}]
        tree = {"op": "charade", "parts": [{"op": "first", "parts": [{"words": "Bradman"}]},
                                           {"words": "king", "gives": "ROI"}]}
        self.assertGreater(V.unindicated_ops(tree), 0)
        stamped = ops.stamp_device_ops({"wordplay": tree}, says)["wordplay"]
        self.assertTrue(stamped["parts"][0]["device"])
        self.assertEqual(counts(stamped), (0, 0))

    def test_a_preamble_pick_shares_no_indicator(self):
        # ftcryptic-15000 7d NECTAR: "first tempted" is T, Alberich's A is the preamble's pick
        def tree(**mark):
            return {"op": "charade", "parts": [
                {"op": "first", "indicators": [{"text": "first"}], "parts": [{"words": "tempted"}]},
                {"op": "first", **mark, "parts": [{"words": "Alberich"}]}]}
        self.assertEqual(V.split_shared_indicators(tree(device=True)), 0)
        self.assertEqual(V.split_shared_indicators(tree()), 1)

    def test_mouth_and_poll_opening_a_word_are_no_pick(self):
        for word in ("mouthful", "pollen", "Sleuth"):
            self.assertFalse(V.compound_pick("first", word), word)

    def test_a_lone_unsigned_op_is_still_no_indicator(self):
        self.assertEqual(V.unindicated_ops({"op": "anagram", "parts": [{"words": "Beg idol"}]}), 1)


class RealFaultsStayFlagged(unittest.TestCase):
    """Four clues the shared definition let go on 12-04 though nothing signs the op: noIndicator, the
    strict reading, flags them; unindicatedBare, the lenient one, keeps its old allowances."""

    def test_two_deletions_do_not_share_an_indicator(self):
        # cryptic-29669 25a UNSHEATHE: "some of" cuts one piece; the repeated HEAT has no word
        tree = {"op": "charade", "parts": [
            {"op": "deletion", "indicators": [{"text": "some of"}],
             "parts": [{"words": "sun's heat"}, {"gives": "S"}]},
            {"op": "deletion", "parts": [{"words": "twice", "gives": "HEAT"}, {"gives": "AT"}]}]}
        self.assertEqual(V.unindicated_ops(tree), 1)
        self.assertEqual(V.unindicated_uncovered(tree), 0)

    def test_two_deletions_either_side_of_one_word_each_want_a_word(self):
        # timesclub-20266 14a THYMI
        tree = {"op": "charade", "indicators": [{"text": "directly alongside"}], "parts": [
            {"op": "deletion", "indicators": [{"text": "sandwiches"}],
             "parts": [{"words": "unhealthy"}, {"gives": "UNHEAL"}]},
            {"op": "deletion", "parts": [{"words": "mincemeat"}, {"gives": "NCEMEAT"}]}]}
        self.assertEqual(V.unindicated_ops(tree), 1)

    def test_a_question_mark_is_no_indicator(self):
        # nation-3303 8d CORONATION: first<?>(Chad) + first(Oman)
        tree = {"op": "charade", "parts": [
            {"op": "first", "indicators": [{"text": "?"}], "parts": [{"words": "Chad"}]},
            {"op": "first", "parts": [{"words": "Oman"}]}]}
        self.assertEqual(V.unindicated_marked_ops(tree), 2)
        self.assertEqual(V.unindicated_uncovered(tree), 0)

    def test_a_long_indicator_inside_the_fodder_word_is_flagged(self):
        # cryptic-21668 25a DEPRIVE: ana([prefabrication]PRE); outrage -> RAGE stays signed
        def tree(word, gives):
            return {"op": "container", "indicators": [{"text": "in"}], "parts": [
                {"words": "place of disrepute", "gives": "DIVE"},
                {"op": "anagram", "parts": [{"words": word, "gives": gives}]}]}
        self.assertEqual(V.unindicated_ops(tree("prefabrication", "PRE")), 1)
        self.assertEqual(V.unindicated_ops(tree("outrage", "RAGE")), 0)


class MarksThatSign(unittest.TestCase):
    """The clue's own sign is an indicator: a figure, an arithmetic sign, a percent sign, the apostrophe of a
    dropped letter. Only punctuation that says nothing is no indicator (the 12-04 deploy refused 500+ of
    the first kind). The message names each op it counts."""

    def test_a_figure_or_sign_signs_the_op(self):
        for mark in ("11", "50%", "\u00f7", "-", "\u2014", "/", "*", "#1"):
            tree = {"op": "deletion", "indicators": [{"text": mark}],
                    "parts": [{"words": "load of rubbish", "gives": "DUSTBIN"}, {"gives": "B"}]}
            self.assertEqual(V.unindicated_marked_ops(tree), 0, mark)

    def test_the_apostrophe_of_a_dropped_letter_signs_a_deletion(self):
        # times-18925 18D "'ide in a shady retreat" ARBOUR
        tree = {"op": "deletion", "indicators": [{"text": "'"}],
                "parts": [{"words": "ide", "gives": "HARBOUR"}, {"gives": "H"}]}
        self.assertEqual(V.unindicated_marked_ops(tree), 0)
        self.assertEqual(V.unindicated_marked_ops({"op": "hidden", "indicators": [{"text": "'"}],
                                            "parts": [{"words": "Carpenters", "gives": "ENTER"}]}), 1)

    def test_bare_punctuation_signs_nothing_and_is_named(self):
        # cryptic-25862 24A "Sunlit cheek?" INSULT; times-8832 7D "Press on mine pig !" IMPINGE
        for mark in ("?", "!", ",", ":"):
            tree = {"op": "anagram", "indicators": [{"text": mark}], "parts": [{"words": "Sunlit"}]}
            self.assertEqual(V.unindicated_marked_ops(tree), 1, mark)
            self.assertEqual(V.unindicated_op_names(tree, marks=True), [f"anagram {mark!r}"])
            self.assertEqual(V.unindicated_ops(tree), 0, "the deploy's noIndicator leaves the mark to the redo gate")
        self.assertEqual(V.unindicated_op_names({"op": "anagram", "parts": [{"words": "Sunlit"}]}), ["anagram"])

    def test_the_redo_gate_still_refuses_the_mark(self):
        import shape_queue
        tree = {"op": "anagram", "indicators": [{"text": "?"}], "parts": [{"words": "Sunlit"}]}
        self.assertTrue(shape_queue._validator_rules()["noIndicator"](tree, {}, ""))

    def test_one_indicator_signs_two_containers_that_share_a_piece(self):
        # independent-11829 1a WISHLIST, timesjumbo-1610 35d TOASTMASTER, nation-3260 19a WALLAWALLA
        def box(outer, ind=None, inner="is"):
            return {"op": "container", **({"indicators": [{"text": ind}]} if ind else {}),
                    "parts": [{"words": outer, "gives": "WH"}, {"words": inner, "gives": "IS"}]}
        tree = {"op": "charade", "parts": [box("Married couple", "cuddling"), box("lieutenant")]}
        self.assertEqual(counts(tree), (0, 0))
        # near misses: unrelated insertions, or neither signed, or both a different inner piece
        other = box("lieutenant"); other["parts"][1] = {"words": "xs", "gives": "XS"}
        self.assertGreater(V.unindicated_ops({"op": "charade", "parts": [box("Married couple", "cuddling"), other]}), 0)
        self.assertGreater(V.unindicated_ops({"op": "charade", "parts": [box("Married couple"), box("lieutenant")]}), 0)
        self.assertGreater(V.unindicated_ops({"op": "charade", "parts": [box("a", "in"), box("b"), box("c")]}), 0)


if __name__ == "__main__":
    unittest.main()
