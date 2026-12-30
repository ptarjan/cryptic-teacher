"""The clue that runs from its answer to another word: `answerIsThis`.

"Taking dollar this waitress is stingy" does not build its answer. "This" stands for it, the word after "this" defines it, and
the clue says what it turns into: NIPPY, taking S, is SNIPPY, stingy. Its definition therefore stands in the middle, where a
solve's definition is otherwise refused (apply_solution.check_definitions), as a wrong parse puts one there too.

So the key is a claim, and fault() proves it or says why not. Its wordplay is written as any other's, from the other word
back to the answer, `del<Taking>([stingy]SNIPPY, [dollar]S)`, by an op whose undoing is what the clue says is done to the
answer: letters taken in (`del`), taken in and shuffled (`comp`), a shuffle (`ana`) or a turn (`rev`). What the code cannot
know is that the clue's words mean the other word: its note says that, as any synonym's does.
"""
import copy
import re

import wordplay
from groups import entry_id

KEY = "answerIsThis"

#: "this" or "these", straight before the definition.
THIS = re.compile(r"\b(?:this|these)\s+$", re.I)
#: The ops that undo what such a clue does to its answer.
OPS = ("deletion", "composite", "anagram", "reversal")
#: The words that may join the parts of the clue and have no job of their own.
LINKS = frozenset("this these is are be a an the to of and in it gives give giving gets get makes make making becomes become for with s".split())


def _turned_into(op, answer, other, taken):
    """Whether `op`, undone, makes the word `other` of `answer` and the letters `taken` in."""
    if op == "deletion":
        return bool(taken) and any(answer[:k] + taken + answer[k:] == other for k in range(len(answer) + 1))
    if op == "composite":
        return bool(taken) and sorted(answer + taken) == sorted(other)
    if op == "anagram":
        return not taken and answer != other and sorted(answer) == sorted(other)
    return not taken and answer != other and answer[::-1] == other


def fault(clue, defs, tree, answer):
    """Why the clue `clue` is not proved to say what its `answer` turns into, or None: it is. `defs`: its definitions,
    [{"text", "at"}]; `tree`: its located wordplay (wordplay.translate, or as stored); `answer`: the letters it leads to."""
    if len(defs or ()) != 1 or not isinstance(defs[0].get("at"), int):
        return "it has one definition, the word or words after \"this\""
    at, end = defs[0]["at"], defs[0]["at"] + len(defs[0]["text"])
    before = THIS.search(clue[:at])
    if not before:
        return f"its definition {defs[0]['text']!r} does not stand straight after \"this\" or \"these\""
    if not isinstance(tree, dict) or tree.get("op") not in OPS or tree.get("unchecked"):
        return ("its wordplay goes from the other word back to the answer, by one of del<...>, comp<...>, ana<...> or "
                "rev<...>: del<Taking>([stingy]SNIPPY, [dollar]S)")
    if not tree.get("indicators"):
        return "no word of the clue is named as saying what is done to the answer"
    tree = copy.deepcopy(tree)
    nodes = wordplay._walk(tree)
    if any(n.get("unchecked") or n.get("device") for n in nodes) or any("op" not in n and not n.get("words") for n in nodes):
        return "every letter of its wordplay comes from words of the clue"
    parts = wordplay.parts_of(tree)
    if "op" in parts[0]:
        return "the word the answer turns into is one piece, the clue's words for it and the word itself: [stingy]SNIPPY"
    try:
        got = wordplay.evaluate(tree, answer)
    except wordplay.WordplayError as why:
        return str(why)
    other, taken = got.get(id(parts[0])) or "", "".join(got.get(id(p)) or "" for p in parts[1:])
    if len(parts) > 2 or not _turned_into(tree["op"], answer, other, taken):
        return f"what the clue does to {answer} does not make {other or 'another word'} of it"
    # The other word is either defined, and then a word we know, or printed in the clue letter for letter.
    if other != wordplay.letters(parts[0]["words"]) and other not in wordplay._lexicon_words():
        return f"{other} is no word of the lexicon"
    spans = [(n["at"], n["at"] + len(n[k])) for n, k in wordplay._spans(tree) if isinstance(n.get("at"), int)]
    if any(a < end and before.start() < b for a, b in spans):
        return "the words of its wordplay are not \"this\" and not the definition"
    if spare := [w for w in wordplay.unaccounted_words(tree, clue, [(at, end)])
                 if re.sub(r"[^a-z]", "", w.lower()) not in LINKS]:
        return f"no part of it accounts for {', '.join(spare)}"
    return None


def fill_fault(clue, definition, expression, answer):
    """fault() of what a solve's fill says: `definition`, words of `clue`, and `expression`, its wordplay as a hint writes it."""
    spots = [m.start() for m in re.finditer(re.escape(str(definition)), clue, re.I) if THIS.search(clue[:m.start()])]
    if not isinstance(expression, str) or len(spots) != 1:
        return (f"its {KEY!r} is the clue's wordplay from the other word back to the answer, and its definition stands straight "
                "after \"this\" or \"these\"")
    at = spots[0]
    try:
        tree = wordplay.translate({"wp": expression}, clue, answer, [(at, at + len(definition))])
    except wordplay.WordplayError as why:
        return str(why)
    return fault(clue, [{"text": clue[at:at + len(definition)], "at": at}], tree, answer)


def problems(puzzle):
    """[(entry id, what is wrong)] of the hints that claim it."""
    import annotation    # it passes the key through
    out = []
    for e in puzzle.get("entries") or []:
        ann = e.get("annotation")
        if isinstance(ann, dict) and KEY in ann:
            answer = annotation.alteration_from(e) or e.get("solution") or ""
            if why := ("its definition and its wordplay are its own clue's" if e.get("wordplaySource") or e.get("definitionSource")
                       else fault((e.get("clue") or {}).get("text") or "", ann.get("definitions"), ann.get("wordplay"), answer)):
                out.append((entry_id(e), why))
    return out
