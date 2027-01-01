#!/usr/bin/env python3
"""Answers altered twice before entry, by steps that only a message the clues spell names (Listener 3519, "Fair Play": SWINGS ENTERED AS
ANAGRAMS ROUNDABOUTS BACK TO FRONT): the `twoSteps` grant, its count, its letters lost and gained, and its messages' words."""
import _path  # puts tools/ on sys.path
import apply_solution
import bridge_tricks
import hidden_messages
import preamble_grants
import source_rows
from _check import want_got_args as check, fails

GRANT = {"grants": ["twoSteps"], "count": 2, "words": "MIX OR TURN", "chains": [["deletion", "anagram"], ["insertion", "reversal"]]}
MESSAGES = [{"text": "LOSE OR GAIN", "kind": "clue", "order": "clues"}, {"text": "MIX OR TURN IT", "kind": "clue", "order": "clues", "last": True}]


def light(number, answer=None, text=None, **more):
    return {"number": number, "direction": "across", "position": {"x": 0, "y": number}, "length": len(answer or "ABCD"),
            "clue": {"text": text} if text else {"lines": []}, **({"solution": answer} if answer else {}), **more}


def turned(frm, between, ops):
    return {"alteration": {"from": frm, "steps": [{"op": ops[0], "gives": between}, {"op": ops[1]}]}}


SWING = light(1, "ARMS", **turned("MASSEUR", "MASR", GRANT["chains"][0]))
ROUND = light(2, "SLESUORAC", **turned("CAROLS", "CAROUSELS", GRANT["chains"][1]))


def page(*entries, **grant):
    return {"id": "x-1", "preamble": "One redundant word tells how to enter the answers.", "preambleGrants": [{**GRANT, **grant}],
            "messages": MESSAGES, "entries": list(entries)}


def enter(frm, via, word, **grant):
    out, why = apply_solution.altered(page(light(1), **grant), "1-across", frm, word, via)
    return [s["op"] for s in out["steps"]] if out else "refused"


check("a word's letters go and the rest is jumbled", ["deletion", "anagram"], enter("MASSEUR", ["MASR"], "ARMS"))
check("letters come in and the whole is turned", ["insertion", "reversal"], enter("CAROLS", ["CAROUSELS"], "SLESUORAC"))
check("no other two steps", "refused", enter("CAROLS", ["CAROUSELS"], "CAROUSLES"))
check("nor without the grant's chain", "refused", enter("CAROLS", ["CAROUSELS"], "SLESUORAC", chains=[["deletion", "anagram"]]))

check("lost letters are the gained ones, in the number counted", [], preamble_grants.problems(page(SWING, ROUND)))
check("one short of the count", 1, len(preamble_grants.problems(page(SWING, ROUND, count=3))))
check("letters gained that none loses", 1, len(preamble_grants.problems(page(SWING, light(2, "STOOBAES", **turned("SEAS", "SEABOOTS", GRANT["chains"][1]))))))
check("nothing asked of an unsolved page", [], preamble_grants.problems(page(light(1))))
check("the grant stands alone", 1, len(preamble_grants.problems(page(light(1), grants=["twoSteps", "noDefinition"], words="One redundant word"))))
check("and quotes a message", 1, len(preamble_grants.problems(page(light(1), words="BACK TO FRONT"))))

WORDS = ["loom", "ONI", "Sex", "echo", "over", "rot", "guru", "altar", "in", "nisi"]
CLUES = [light(k, text=f"Clue has {w} here") for k, w in enumerate(WORDS, 1)]
TEXTS = [{**MESSAGES[0]}, {**MESSAGES[1], "text": "MIX OR TURN I"}]
said = {**page(*CLUES), "messages": TEXTS}
check("one word a clue spells both messages", [], hidden_messages.quoted_word_problems(said))
check("a clue with no such word", 1, len(hidden_messages.quoted_word_problems({**said, "entries": [*CLUES[:4], light(5, text="Nothing"), *CLUES[5:]]})))
check("a clue too few", 1, len(hidden_messages.quoted_word_problems({**said, "entries": CLUES[:-1]})))
hinted = [{**e, "annotation": {"hiddenLetter": {"kind": "clue", "letter": w[0].upper(), "at": 9}}} for e, w in zip(CLUES, WORDS)]
check("hints read the last letters", ["MIXORTURNI", True], [("".join(g) if isinstance(g, list) else g) for g in
      hidden_messages.message_letters({**said, "entries": hinted}, TEXTS[1])])

# "Graceful", "restitution", "Indian": the first letters begin the message and the fourth ones carry it on (Listener 3911)
TURNS = [light(k, text=f"Clue has {w} here") for k, w in enumerate(["Graceful", "restitution", "Indian"], 1)]
FOURTH = [{"text": "GRI", "kind": "clue", "order": "clues"}, {"text": "CTI", "kind": "clue", "order": "clues", "fourth": True}]
carried = {**page(*TURNS, words="GRI"), "messages": FOURTH}
check("a word's first and fourth letters", [], hidden_messages.quoted_word_problems(carried))
check("a fourth letter that is another", 1, len(hidden_messages.quoted_word_problems(
      {**carried, "entries": [*TURNS[:2], light(3, text="Clue has Irish here")]})))
check("a word too short to have one", 1, len(hidden_messages.quoted_word_problems(
      {**carried, "entries": [*TURNS[:2], light(3, text="Clue has ivi here")]})))
turning = [{**e, "annotation": {"hiddenLetter": {"kind": "clue", "letter": w, "at": 9}}} for e, w in zip(TURNS, "GRI")]
check("hints read the fourth letters", ["CTI", True], [("".join(g) if isinstance(g, list) else g) for g in
      hidden_messages.message_letters({**carried, "entries": turning}, FOURTH[1])])

# The rule printed only with the solution (Listener 3769): odd letters, then the last one
ODD = {"grants": ["twoSteps"], "count": 1, "words": "entered using only their odd letters and their final letter", "chains": [["deletion", "insertion"]]}
COR = light(1, "CRR", **turned("COR", "CR", ["deletion", "insertion"]))
HAAR = light(2, "HAR", alteration={"from": "HAAR", "steps": [{"op": "deletion"}]})


def noted(*entries, note="Hence answers were to be " + ODD["words"] + ".", **grant):
    return {**page(*entries), "messages": [], "solutionNote": {"page": "x-4", "text": note}, "preambleGrants": [{**ODD, **grant}]}


check("odd letters, then the last", [], preamble_grants.problems(noted(COR, HAAR)))
check("the count holds there too", 1, len(preamble_grants.problems(noted(COR, HAAR, count=2))))
check("an answer entered another way", 1, len(preamble_grants.problems(noted(COR, light(2, "HAA", alteration=HAAR["alteration"])))))
check("an answer entered whole", 1, len(preamble_grants.problems(noted(COR, light(2, "HAAR")))))
check("words the note does not print", 1, len(preamble_grants.problems(noted(COR, HAAR, note="Answers were to be entered backwards."))))
check("words of the note that give no rule read here", 1, len(preamble_grants.problems(noted(COR, HAAR, words="Hence answers were to be"))))

# Two steps and then the entry run the other way (Listener 3007)
THREE = {"grants": ["twoSteps"], "count": 1, "words": "after some hanky-panky", "chains": [["deletion", "anagram", "reversal"]]}
TURNED = light(1, "TESPOT", alteration={"from": "SPOTTED", "steps": [{"op": "deletion", "gives": "SPOTTE"}, {"op": "anagram", "gives": "TOPSET"},
                                                                     {"op": "reversal"}]})


def run_back(*entries, said="Some run from the rim inwards, the others vice versa, after some hanky-panky.", **grant):
    return {**page(*entries), "messages": [], "preamble": said, "preambleGrants": [{**THREE, **grant}]}


check("two steps and a turn", [], preamble_grants.problems(run_back(TURNED)))
check("no turn where no entry runs the other way", 1, len(preamble_grants.problems(run_back(TURNED, said="Done after some hanky-panky."))))
check("a third step that is no turn", 1, len(preamble_grants.problems(run_back(light(1), chains=[["deletion", "reversal", "anagram"]]))))

# Each answer's letters replaced within it (Listener 3017), on clue lines entered off the lights
REPLACED = {"grants": ["twoSteps"], "count": 1, "words": "the curtains are pulled back", "chains": [["deletion", "insertion"]]}
LINE = {"clue": {"text": "Coach"}, "solution": "BRIETOAD", **turned("BERLINE", "BRIE", REPLACED["chains"][0])}


def lines(*off, **grant):
    return {"id": "x-1", "preamble": "Before entry the curtains are pulled back.", "preambleGrants": [{**REPLACED, **grant}],
            "entries": [light(1, "BRIE")], "offGrid": list(off)}


check("a clue line's answer is counted, and gains other letters than it loses", [], preamble_grants.problems(lines(LINE)))
check("the count holds for clue lines", 1, len(preamble_grants.problems(lines(LINE, count=2))))

# a hand of bridge: a discard loses a letter, the winning card has one doubled, a winning trump does both (Listener 3185)
HAND = ("Clues are normal. (a) if a card is a discard (i.e. the player plays another suit), then one letter must be discarded. (b) the winning card in "
        "each trick must have one letter doubled. (c) if a trick is won by trumping, there must be both a letter discarded and a letter doubled. "
        "Discarded letters can be found in BE ?.")


def card(word, frm=None, *steps):
    return {"clue": {"text": "Card"}, "solution": word, **({"alteration": {"from": frm, "steps": list(steps)}} if frm else {})}


def hand(*cards):
    return {"id": "x-1", "preamble": HAND, "looseClues": True, "entries": [], "offGrid": [{**cards[0], "heading": "TRICK 1"}, *cards[1:]]}


LOSE, GAIN = {"op": "deletion"}, {"op": "insertion"}
TRUMP = card("ORRBI", "CORBI", {**LOSE, "gives": "ORBI"}, GAIN)
PLAIN, SHORT, WON = card("TRANT"), card("NTERS", "ENTERS", LOSE), card("BITTENN", "BITTEN", GAIN)
GONE = card("RIDGE", "BRIDGE", LOSE)
check("a discard, a winner and two that follow suit", [], bridge_tricks.faults(hand(WON, SHORT, GONE, PLAIN)))
check("two winning cards in a trick", 1, len(bridge_tricks.faults(hand(WON, SHORT, GONE, WON))))
check("a trick nobody wins", 1, len(bridge_tricks.faults(hand(PLAIN, SHORT, GONE, PLAIN))))
check("a trump is discarded and doubled, and its letter is not in the phrase", ["the letters discarded (BCE) are not those of BE"],
      bridge_tricks.faults(hand(TRUMP, SHORT, GONE, PLAIN)))
check("a letter added is a letter doubled", 2, len(bridge_tricks.faults(hand(card("BITTENS", "BITTEN", GAIN), SHORT, GONE, PLAIN))))
check("nothing is asked of an unsolved hand", [], bridge_tricks.faults(hand(WON, {"clue": {"text": "Card"}}, GONE, PLAIN)))
check("its counts are of the answers clued", [True, False], [source_rows.count_waived(p, "1-offgrid", [6], 7)
                                                             for p in (hand(WON), {**hand(WON), "preamble": "Clues are normal."})])

raise SystemExit(1 if fails else 0)
