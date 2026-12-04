"""tools/queue_debt.py: the grandfathered noIndicator (and other gated) allowances of modern papers are
queued for re-annotation, the redo gate holds a redo to them, and a redo lowers the allowance."""
import unittest

import _path  # puts tools/ on sys.path

import queue_debt as D
import requeue_drift as R
import shape_queue as Q
import validate_annotations as V


def info(year=2005, preamble=False, **flagged):
    return {"year": year, "preamble": preamble, "flagged": {f"wordplay.{k}": v for k, v in flagged.items()}}


class Plan(unittest.TestCase):
    def test_noindicator_queues_every_puzzle_with_an_allowance_outside_azed_genius(self):
        surveyed = {"times-1": info(noIndicator=["1a", "2d"]),
                    "guardian-1": info(year=1975, noIndicator=["3a"]),      # old era: still model debt
                    "azed-1": info(noIndicator=["4a"]),                      # a convention series
                    "genius-1": info(noIndicator=["5a"]),
                    "times-2": info(noIndicator=["6a"])}                     # no allowance: CI fails it already
        allowed = {"wordplay.noIndicator": {"times-1": 2, "guardian-1": 1, "azed-1": 1, "genius-1": 1}}
        over, seed, skipped = D.plan(surveyed, allowed)
        self.assertEqual(over, {"wordplay.noIndicator": {"times-1": ["1a", "2d"], "guardian-1": ["3a"]}})
        self.assertEqual(seed, {})

    def test_a_preamble_puzzle_keeps_its_allowance(self):
        surveyed = {"listener-1": info(preamble=True, noIndicator=["1a"])}
        over, _, skipped = D.plan(surveyed, {"wordplay.noIndicator": {"listener-1": 1}})
        self.assertEqual(over, {})
        self.assertEqual(skipped["noIndicator in a preamble puzzle"], 1)

    def test_other_gated_fields_are_queued_for_modern_papers_only(self):
        surveyed = {"times-1": info(singleLeaf=["1a"]), "times-2": info(year=1960, singleLeaf=["1a"])}
        allowed = {"wordplay.singleLeaf": {"times-1": 1, "times-2": 1}}
        over, _, _ = D.plan(surveyed, allowed)
        self.assertEqual(over, {"wordplay.singleLeaf": {"times-1": ["1a"]}})

    def test_a_promoted_rule_is_queued_and_seeded_at_its_count_unless_the_profile_exempts_the_puzzle(self):
        # bareInitial is no longer in the azed-genius-shape band (12-03 re-measure), so azed-1 is queued too;
        # a rule the band still exempts (anagramOfContainer) is left out for it.
        surveyed = {"times-1": info(year=1960, bareInitial=["1a", "2a"], anagramOfContainer=["3a"]),
                    "azed-1": info(bareInitial=["1a"], anagramOfContainer=["3a"])}
        over, seed, _ = D.plan(surveyed, {}, promote=["bareInitial", "anagramOfContainer"])
        self.assertEqual(over, {"wordplay.bareInitial": {"times-1": ["1a", "2a"], "azed-1": ["1a"]},
                                "wordplay.anagramOfContainer": {"times-1": ["3a"]}})
        self.assertEqual(seed, {"wordplay.bareInitial": {"times-1": 2, "azed-1": 1},
                                "wordplay.anagramOfContainer": {"times-1": 1}})

    def test_a_warn_only_rule_is_left_alone(self):
        surveyed = {"times-1": info(indFolded=["1a"])}
        over, seed, _ = D.plan(surveyed, {"wordplay.indFolded": {"times-1": 1}})
        self.assertEqual((over, seed), ({}, {}))


class Exempted(unittest.TestCase):
    """Azed and Genius lost their blanket exemption: only 9 named rules stay exempt, the rest queue like any paper's."""

    def test_a_newly_counted_rule_is_queued_and_allowed_its_count(self):
        surveyed = {"azed-1": info(inDefinition=["1a", "2d"], anagramOfContainer=["3a"]), "times-1": info(inDefinition=["1a"])}
        over, seed, _ = D.plan_exempted(surveyed, {})
        self.assertEqual(over, {"wordplay.inDefinition": {"azed-1": ["1a", "2d"]}})     # anagramOfContainer stays exempt
        self.assertEqual(seed, {"wordplay.inDefinition": {"azed-1": 2}})

    def test_an_allowance_is_the_count_never_wider(self):
        surveyed = {"azed-1": info(deletionInside=["1a"]), "azed-2": info(deletionInside=[])}
        over, seed, _ = D.plan_exempted(surveyed, {"wordplay.deletionInside": {"azed-1": 3, "azed-2": 1}})
        self.assertEqual(over, {})
        self.assertEqual(seed, {"wordplay.deletionInside": {"azed-1": 1, "azed-2": 0}})

    def test_noindicator_is_queued_unless_a_preamble_licenses_it(self):
        surveyed = {"azed-1": info(noIndicator=["1a"]), "genius-1": info(preamble=True, noIndicator=["2a"])}
        allowed = {"wordplay.noIndicator": {"azed-1": 1, "genius-1": 1}}
        over, seed, _ = D.plan_exempted(surveyed, allowed)
        self.assertEqual(over, {"wordplay.noIndicator": {"azed-1": ["1a"]}})
        self.assertEqual(seed, {})


class Gate(unittest.TestCase):
    def test_the_redo_gate_knows_the_debt_rules(self):
        for r in Q.DEBT_RULES:
            self.assertIn(r, Q.gated())

    def test_the_deploy_never_raises_a_debt_allowance(self):
        fields = R.rule_fields()
        for r in Q.DEBT_RULES:
            self.assertNotIn(f"wordplay.{r}", fields)

    def test_a_queued_noindicator_row_says_debt_and_names_its_rule(self):
        rows, added = R.requeue({"wordplay.noIndicator": {"times-1": ["1a"]}}, {"wordplay.noIndicator": "noIndicator"}, [])
        self.assertEqual(added, 1)
        self.assertIn("noIndicator debt", rows[0]["reason"])
        self.assertEqual(Q.reason_names(rows[0]["reason"]), ["noIndicator"])

    def test_a_tree_with_an_unindicated_anagram_is_still_flagged(self):
        tree = {"op": "anagram", "parts": [{"words": "ab", "at": 0, "gives": "AB"}]}
        self.assertTrue(Q._validator_rules()["noIndicator"](tree, {}, "ab"))
        tree["indicators"] = [{"text": "odd", "at": 3}]
        self.assertFalse(Q._validator_rules()["noIndicator"](tree, {}, "ab odd"))


class Ratchet(unittest.TestCase):
    def test_a_redo_lowers_the_allowance_and_never_raises_it(self):
        allowed = {"wordplay.noIndicator": {"times-1": 3, "times-2": 1}}
        observed = {"times-1": {f: 0 for f in V.BACKLOG_MARKERS}, "times-2": {f: 5 for f in V.BACKLOG_MARKERS}}
        observed["times-1"]["wordplay.noIndicator"] = 1
        out = V.ratchet_backlog(observed, allowed, full=False)["wordplay.noIndicator"]
        self.assertEqual(out, {"times-1": 1, "times-2": 1})
        observed["times-1"]["wordplay.noIndicator"] = 0
        self.assertEqual(V.ratchet_backlog(observed, allowed, full=False)["wordplay.noIndicator"], {"times-2": 1})

    def test_count_backlog_counts_clues_not_warnings(self):
        w = [f"1A: 1 {V.NO_INDICATOR}(s) (anagram)", f"1A: again {V.NO_INDICATOR}", f"2D: 1 {V.NO_INDICATOR}(s)"]
        self.assertEqual(V.count_backlog(w)["wordplay.noIndicator"], 2)


if __name__ == "__main__":
    unittest.main()
