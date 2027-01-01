"""A puzzle whose clue lines are the cards of a hand of bridge, four to a trick, and whose preamble alters an answer by the card
it is (Listener 3185): a card of another suit than the one led loses a letter, the winning card has one doubled, and a trump
that wins does both. Each line's count is of its answer as clued. Read from the preamble's words alone; the headings of the
clue lines ("TRICK 1") say where each trick starts."""
import re
from collections import Counter

#: The rule as it is printed: what a discard does, what the winning card does, and that one card may do both.
RULE = re.compile(r"(?i)\bif a card is a discard\b[^.]*(?:\(i\.e\.[^)]*\))?[^.]*\bone letter must be discarded\b.*\bthe winning card in each trick "
                  r"must have one letter doubled\b.*\bboth a letter discarded and a letter doubled\b", re.S)
#: The phrase the preamble says is made of every discarded letter.
DISCARDS = re.compile(r"\b[Dd]iscarded letters can be found in ([A-Z][A-Z ?]*[A-Z])")


def stated(puzzle):
    """Whether the preamble alters its loose clue lines by the cards they are (RULE)."""
    return bool(puzzle and puzzle.get("looseClues") and RULE.search(puzzle.get("preamble") or ""))


def tricks(puzzle):
    """The numbers of the clue lines of each trick, which a heading starts."""
    out = []
    for k, item in enumerate(puzzle.get("offGrid") or [], 1):
        if item.get("heading") or not out:
            out.append([])
        out[-1].append(k)
    return out


def doubled(before, after):
    """Whether `after` is `before` with one of its letters doubled."""
    return any(before[:i] + before[i - 1] + before[i:] == after for i in range(1, len(before) + 1))


def discarded(before, after):
    """The letter that `before` loses to be `after`, or None."""
    return next((before[i] for i in range(len(before)) if before[:i] + before[i + 1:] == after), None)


def faults(puzzle):
    """What breaks the rule in a solved puzzle: a line altered any other way, a trick without one winning card, or discarded
    letters that are not those of the phrase the preamble prints. Nothing until every line has its answer."""
    lines = puzzle.get("offGrid") or []
    if not stated(puzzle) or not all(x.get("solution") for x in lines):
        return []
    out, lost, winners = [], [], set()
    for k, item in enumerate(lines, 1):
        whole = (item.get("alteration") or {}).get("from")
        if not whole:
            continue
        steps, word = item["alteration"]["steps"], whole
        ops = [s["op"] for s in steps]
        for step in steps:
            after = step.get("gives") or item["solution"]
            if step["op"] == "deletion" and (letter := discarded(word, after)):
                lost.append(letter)
            elif step["op"] == "insertion" and doubled(word, after):
                winners.add(k)
            else:
                ops = None
                break
            word = after
        if ops not in (["deletion"], ["insertion"], ["deletion", "insertion"]):
            out.append(f"{k}-offgrid: {item['solution']} is not {whole} with one letter discarded, one doubled, or both in that order")
    for n, trick in enumerate(tricks(puzzle), 1):
        won = [k for k in trick if k in winners]
        if len(trick) != 4 or len(won) != 1:
            out.append(f"trick {n}: {len(won)} of its {len(trick)} cards have a letter doubled, and the one winning card of four does")
    phrase = DISCARDS.search(puzzle["preamble"])
    if phrase and Counter(lost) != Counter(re.sub(r"[^A-Z]", "", phrase[1])):
        out.append(f"the letters discarded ({''.join(sorted(lost))}) are not those of {phrase[1]}")
    return out
