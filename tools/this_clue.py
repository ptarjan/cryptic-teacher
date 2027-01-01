"""The clue that runs from its answer to another word: `answerIsThis`.

"Taking dollar this waitress is stingy" does not build its answer. "This" stands for it, the word after "this" defines it, and
the clue says what it turns into: NIPPY, taking S, is SNIPPY, stingy. Its definition therefore stands in the middle, where a
solve's definition is otherwise refused (apply_solution.check_definitions), as a wrong parse puts one there too.

So the key is a claim, and fault() proves it or says why not. Its wordplay is written as any other's, from the other word
back to the answer, `del<Taking>([stingy]SNIPPY, [dollar]S)`, by an op whose undoing is what the clue says is done to the
answer: letters taken in (`del`), taken in and shuffled (`comp`), a shuffle (`ana`) or a turn (`rev`); or the answer is what stands at the other word's heart (`middle`), in the middle
to a letter, and the clue says heart, middle or centre. What the code cannot
know is that the clue's words mean the other word: its note says that, as any synonym's does.

The other way round, the answer loses letters ("If beheaded this room would measure very little": CELL, ELL). The wordplay still leads to the
answer: what is left of it is built from the clue's words as usual, and the letters it loses are written bare, at its ends
(`C +<If beheaded> [measure very little]ELL`) or inside it (`ins<heartless>([discovery]FIND, E)`); a letter the clue names keeps its words
(`ins<Short of>([top-hole]RIPPING, [50]L)`). The indicator on that join says which letters go, and _says() holds the
count and place of the bare letters to what its words say.
"""
import copy
import re

import wordplay
from groups import entry_id

KEY = "answerIsThis"

#: "this" or "these", straight before the definition.
THIS = re.compile(r"\b(?:this|these)\s+$", re.I)
#: The ops that undo what such a clue does to its answer.
OPS = ("deletion", "composite", "anagram", "reversal", "middle")
#: The words that may join the parts of the clue and have no job of their own.
LINKS = frozenset("this these is are be a an the to of and in it gives give giving gets get makes make making becomes become for with s".split())
#: The words by which another word has the answer at its heart ("Brer Rabbit creator takes this lesson to heart": LERE in UNCLE REMUS).
HEART = re.compile(r"\b(?:heart|middle|cent(?:re|er))\b", re.I)
HEART_LINKS = LINKS | frozenset("take takes taking has have having hold holds holding keep keeps keeping".split())

#: The joins whose bare letters are the ones the answer loses (module docstring); no op of OPS.
LOSES = ("charade", "container")
#: As LINKS, for a clue that says what is left: it frames that as a supposition ("if he lost his head he would ...").
LOSES_LINKS = LINKS | frozenset("if when you he she we one that then so were was would will could might may can have has had rather "
                                "merely apparently seems appear appears suggest suggests imagine".split())
#: "this" or "these", or "this is", straight before the definition.
_LOSES_THIS = re.compile(r"\b(?:this|these)(?:\s+is)?\s+$", re.I)

_HIS = r"(?:(?:his|her|its|their|the) )?"
_BEHEAD = rf"behead\w*|headless|decapitat\w*|topless|head off|(?:lost?|loses?|losing|without|no) {_HIS}head"
#: (words of the indicator, what they say of letters lost from the ends: `a` from the front, `b` from the back, `n` in all)
_ENDS = (
    (_BEHEAD, lambda a, b, n: a == 1 and not b),
    (r"curtail\w*|endless\w*|unending|docked|tailless", lambda a, b, n: not a and b == 1),
    (r"cut short|short", lambda a, b, n: not a and 0 < b < n - b),
    (r"most of|almost|nearly all", lambda a, b, n: a + b == 1),
    (r"more than half", lambda a, b, n: not a * b and n - a - b == n // 2 + 1),
    (r"half", lambda a, b, n: not a * b and n - a - b in (n // 2, (n + 1) // 2)),
    (r"(?:end|back|tail|last part) of", lambda a, b, n: a >= 1 and not b and n - a >= 2),
    (r"(?:first part|beginning|opening|start|part) of|start", lambda a, b, n: not a and b >= 1 and n - b >= 2),
    (r"heart|middle|cent(?:re|er)", lambda a, b, n: a >= 1 and b >= 1 and abs(a - b) <= 1))
#: Letters lost from inside, unnamed: (words, what they say of the `a` letters before them, the `b` after and the `m` lost).
_INSIDE = (
    (rf"heartless\w*|disheartened|(?:lost?|loses?|losing|without|no) {_HIS}heart", lambda a, b, m: abs(a - b) <= 1 and m <= 2),
    (r"beginning and end|outside|outskirts|ends of|extremes", lambda a, b, m: abs(a - b) <= 1))
#: Letters the clue names, lost from inside.
_NAMED = r"short of|not in|without|lacking|loses?|losing|lost|less|drops?|dropping|minus|missing|no"
#: A letter a clue names by the number it is in Roman figures ("short of 50").
_ROMAN = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
#: Any of those words, for a solve's refusal to offer the form where the clue has one.
LOSES_WORDS = re.compile(r"\b(?:%s)\b" % "|".join([w for w, _ in _ENDS + _INSIDE]), re.I)


def lost_parts(ann):
    """The parts of a stored hint's wordplay that are letters its answer loses, not letters it is built of; [] for any
    other hint."""
    tree = ann.get("wordplay")
    if not ann.get(KEY) or not isinstance(tree, dict) or tree.get("op") not in LOSES:
        return []
    parts = wordplay.parts_of(tree)
    return parts[1:] if tree["op"] == "container" else [p for p in parts if "op" not in p and "words" not in p]


def _says(rules, said, *counts):
    return any(re.search(rf"\b(?:{words})\b", said) and holds(*counts) for words, holds in rules)


def _stands_in(clue, at, end, indicators):
    """Whether the definition at clue[at:end] is what the answer stands as: after "this", or touched by the words that say
    what it loses ("Cut short the talk", "the girl's head off", "an unfriendly start")."""
    if _LOSES_THIS.search(clue[:at]):
        return True
    for i in indicators:
        a, b = i["at"], i["at"] + len(i["text"])
        if b <= at and re.fullmatch(r"\s*(?:the\s+)?", clue[b:at], re.I) or a >= end and not clue[end:a].strip():
            return True
    return False


def _loses_fault(clue, at, end, tree, answer):
    """fault() of the clue whose answer loses the letters the wordplay writes bare."""
    indicators = [i for i in tree.get("indicators") or [] if isinstance(i, dict) and isinstance(i.get("at"), int)]
    if not indicators:
        return "no word of the clue is named as saying which letters the answer loses"
    if not _stands_in(clue, at, end, indicators):
        return ("its definition does not stand straight after \"this\" or \"these\", nor against the words saying what the "
                "answer loses")
    tree = copy.deepcopy(tree)
    if any(n.get("unchecked") or n.get("device") for n in wordplay._walk(tree)):
        return "every letter of its wordplay is proved"
    parts = wordplay.parts_of(tree)

    def bare(p):
        return "op" not in p and "words" not in p
    how = ("what is left of the answer is built from the clue's words and the letters it loses are bare, at its ends "
           "(C +<If beheaded> [measure very little]ELL) or inside it (ins<heartless>([discovery]FIND, E))")
    if tree["op"] == "container":
        if len(parts) != 2 or "op" in parts[1]:
            return how
        front, kept, back, inner = 0, [parts[0]], 0, parts[1]
    else:
        front = next((i for i, p in enumerate(parts) if not bare(p)), len(parts))
        back = next((i for i, p in enumerate(reversed(parts)) if not bare(p)), 0)
        kept, inner = parts[front:len(parts) - back], None
        if not kept or not front + back:
            return how
    if any("op" not in n and not n.get("words") for k in kept for n in wordplay._walk(k)):
        return how
    try:
        got = wordplay.evaluate(tree, answer)
    except wordplay.WordplayError as why:
        return str(why)
    said = " ".join(i["text"].lower() for i in indicators)
    if inner is None:
        lost_front = "".join(got.get(id(p)) or "" for p in parts[:front])
        result = "".join(got.get(id(p)) or "" for p in kept)
        lost_back = "".join(got.get(id(p)) or "" for p in parts[len(parts) - back:])
        if lost_front + result + lost_back != answer:
            return f"{answer} less {lost_front + lost_back} does not leave {result}"
        if not _says(_ENDS, said, len(lost_front), len(lost_back), len(answer)):
            return f"{said!r} does not say that {answer} loses {' and '.join(filter(None, (lost_front, lost_back)))} to leave {result}"
    else:
        result, lost = got.get(id(parts[0])) or "", got.get(id(inner)) or ""
        places = [k for k in range(1, len(result)) if result[:k] + lost + result[k:] == answer]
        if not lost or not places:
            return f"{answer} less {lost} from inside does not leave {result}"
        if "words" in inner:
            import annotation    # its abbreviation table
            if not (re.search(rf"\b(?:{_NAMED})\b", said) and (wordplay.letters(inner["words"]) == lost
                    or inner["words"] == str(_ROMAN.get(lost)) or (annotation._abbr_key(inner["words"]), lost) in annotation.abbreviation_pairs())):
                return f"the clue does not say that {answer} loses {lost}, named by {inner['words']!r}"
        elif not any(_says(_INSIDE, said, k, len(result) - k, len(lost)) for k in places):
            return f"{said!r} does not say that {answer} loses {lost} to leave {result}"
    # What is left is either built by an op or a charade of pieces, or one word: then a word we know, or printed.
    if len(kept) == 1 and "op" not in kept[0] and result != wordplay.letters(kept[0]["words"]) \
            and result not in wordplay._lexicon_words():
        return f"{result} is no word of the lexicon"
    before = _LOSES_THIS.search(clue[:at])
    start = before.start() if before else at
    if any(n["at"] < end and start < n["at"] + len(n[k]) for n, k in wordplay._spans(tree) if isinstance(n.get("at"), int)):
        return "the words of its wordplay are not \"this\" and not the definition"
    if spare := [w for w in wordplay.unaccounted_words(tree, clue, [(at, end)])
                 if re.sub(r"[^a-z]", "", w.lower()) not in LOSES_LINKS]:
        return f"no part of it accounts for {', '.join(spare)}"
    return None


def _turned_into(op, answer, other, taken):
    """Whether `op`, undone, makes the word `other` of `answer` and the letters `taken` in."""
    if op == "deletion":
        return bool(taken) and any(answer[:k] + taken + answer[k:] == other for k in range(len(answer) + 1))
    if op == "composite":
        return bool(taken) and sorted(answer + taken) == sorted(other)
    if op == "anagram":
        return not taken and answer != other and sorted(answer) == sorted(other)
    if op == "middle":
        k, odd = divmod(len(other) - len(answer), 2)
        return not taken and k >= 1 and any(other[at:at + len(answer)] == answer for at in {k, k + odd})
    return not taken and answer != other and answer[::-1] == other


def fault(clue, defs, tree, answer):
    """Why the clue `clue` is not proved to say what its `answer` turns into, or None: it is. `defs`: its definitions,
    [{"text", "at"}]; `tree`: its located wordplay (wordplay.translate, or as stored); `answer`: the letters it leads to."""
    if len(defs or ()) != 1 or not isinstance(defs[0].get("at"), int):
        return "it has one definition, the word or words after \"this\""
    at, end = defs[0]["at"], defs[0]["at"] + len(defs[0]["text"])
    # A charade that writes no letter bare loses none: it only builds the answer, and is refused below.
    if isinstance(tree, dict) and tree.get("op") in LOSES and not tree.get("unchecked") and (tree["op"] == "container" or any(
            "op" not in p and "words" not in p for p in wordplay.parts_of(tree))):
        return _loses_fault(clue, at, end, tree, answer)
    before = THIS.search(clue[:at])
    if not before:
        return f"its definition {defs[0]['text']!r} does not stand straight after \"this\" or \"these\""
    if not isinstance(tree, dict) or tree.get("op") not in OPS or tree.get("unchecked"):
        return ("its wordplay goes from the other word back to the answer, by one of del<...>, comp<...>, ana<...>, "
                "rev<...> or middle<...>: del<Taking>([stingy]SNIPPY, [dollar]S); or, where the answer loses letters, writes them bare: "
                "C +<If beheaded> [measure very little]ELL")
    if not tree.get("indicators"):
        return "no word of the clue is named as saying what is done to the answer"
    if tree["op"] == "middle" and not any(HEART.search(str(i.get("text"))) for i in tree["indicators"] if isinstance(i, dict)):
        return "no word of its indicator says that the answer stands at the other word's heart"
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
                 if re.sub(r"[^a-z]", "", w.lower()) not in (HEART_LINKS if tree["op"] == "middle" else LINKS)]:
        return f"no part of it accounts for {', '.join(spare)}"
    return None


def fill_fault(clue, definition, expression, answer):
    """fault() of what a solve's fill says: `definition`, words of `clue`, and `expression`, its wordplay as a hint writes it."""
    found = [m.start() for m in re.finditer(re.escape(str(definition)), clue, re.I)]
    # A definition printed twice is the one after "this"; fault() says where the one it is may stand.
    spots = [i for i in found if THIS.search(clue[:i])] or found
    if not isinstance(expression, str) or len(spots) != 1:
        return (f"its {KEY!r} is the clue's wordplay from the other word back to the answer, and its definition stands straight "
                "after \"this\" or \"these\"")
    at = spots[0]
    try:
        tree = wordplay.translate({"wp": expression}, clue, answer, [(at, at + len(definition))], lost=True)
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
