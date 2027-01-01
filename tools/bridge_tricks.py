"""A puzzle whose clue lines are the cards of a hand of bridge, four to a trick, and whose preamble alters an answer by the card
it is (Listener 3185): a card of another suit than the one led loses a letter, the winning card has one doubled, and a trump
that wins does both. Each line's count is of its answer as clued. Read from the preamble's words alone; the headings of the
clue lines ("TRICK 1") say where each trick starts.

Or each answer has its card's letters added (Listener 3376): S, H, D or C for its suit, and A, K, Q or J besides for an honour. The
clue lines are then a whole deal played out, and the square grid is the table, each player's answers running inwards from his side."""
import itertools
import re
from collections import Counter

#: The rule as it is printed: what a discard does, what the winning card does, and that one card may do both.
RULE = re.compile(r"(?i)\bif a card is a discard\b[^.]*(?:\(i\.e\.[^)]*\))?[^.]*\bone letter must be discarded\b.*\bthe winning card in each trick "
                  r"must have one letter doubled\b.*\bboth a letter discarded and a letter doubled\b", re.S)
#: The phrase the preamble says is made of every discarded letter.
DISCARDS = re.compile(r"\b[Dd]iscarded letters can be found in ([A-Z][A-Z ?]*[A-Z])")
#: The other rule as it is printed: a letter for each card's suit, and one more for each honour.
ADDED = re.compile(r"(?i)\bto\s+each\s+answer\s+the\s+letter\s+S,\s*H,\s*D\s+or\s+C\s+must\s+be\s+added\b.*"
                   r"\bto\s+16\s+answers\s+A,\s*K,\s*Q\s+or\s+J\s+must\s+also\s+be\s+added\b", re.S)
TRUMPS = re.compile(r"(?i)\bwith\s+(spade|heart|diamond|club)s\s+as\s+trumps\b")
AT_END = re.compile(r"(?i)\bonly\s+(\d+)\s*\(([a-d])\)\s+has\s+an\s+added\s+letter\s+at\s+the\s+end\b")
NO_SHARED = re.compile(r"(?i)\bno\s+square\s+contains\s+a\s+letter\s+that\s+is\s+added\s+for\s+both\s+the\s+across\s+and\s+the\s+down\b")
PLAYERS, SUITS, HONOURS = ("North", "East", "South", "West"), "SHDC", "AKQJ"


def cards_added(puzzle):
    """Whether the preamble has each loose clue line's answer take the letters of the card it is (ADDED)."""
    return bool(puzzle and puzzle.get("looseClues") and ADDED.search(puzzle.get("preamble") or ""))


def stated(puzzle):
    """Whether the preamble alters its loose clue lines by the cards they are (RULE, ADDED)."""
    return bool(puzzle and puzzle.get("looseClues") and RULE.search(puzzle.get("preamble") or "")) or cards_added(puzzle)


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


def _added_at(whole, word):
    """Every set of places in `word` whose letters may be the ones added to `whole`."""
    return [set(at) for at in itertools.combinations(range(len(word)), max(0, len(word) - len(whole)))
            if "".join(c for i, c in enumerate(word) if i not in at) == whole]


def _deal(puzzle):
    """({line number: (trick, player, suit, honour or "", word, its _added_at)}, the faults met reading it)."""
    lines, cards, out = puzzle["offGrid"], {}, []
    for n, trick in enumerate(tricks(puzzle), 1):
        said = lines[trick[0] - 1].get("heading") or ""
        lead = next((i for i, name in enumerate(PLAYERS) if name in said), None)
        if len(trick) != 4 or lead is None:
            out.append(f"trick {n}: {len(trick)} cards under {said!r}, and a trick is four, led by the player its heading names")
            continue
        for i, k in enumerate(trick):
            word, whole = lines[k - 1]["solution"], re.sub("[^A-Z]", "", ((lines[k - 1].get("alteration") or {}).get("from") or "").upper())
            places = _added_at(whole, word) if whole else []
            new = [word[x] for x in sorted(places[0])] if places else []
            suit, honour = [c for c in new if c in SUITS], [c for c in new if c in HONOURS]
            if len(suit) != 1 or len(honour) > 1 or len(new) != len(suit) + len(honour):
                out.append(f"{k}-offgrid: {word} is not {whole or 'an answer'} with one of S, H, D and C added, and at most one of A, K, Q and J")
            else:
                cards[k] = n, PLAYERS[(lead + i) % 4], suit[0], "".join(honour), word, places
    return cards, out


def _play_faults(cards, trumps):
    """What is wrong with the play of a whole deal: a card led or won by the wrong player, or a suit not followed by one who had it."""
    out, by = [], {}
    for k in sorted(cards):
        by.setdefault(cards[k][0], []).append(cards[k])
    for n, trick in by.items():
        led = trick[0][2]
        best = [c for c in trick if c[2] == trumps] or [c for c in trick if c[2] == led]
        top = [c for c in best if c[3]]
        won = {min(top, key=lambda c: HONOURS.index(c[3]))[1]} if top else {c[1] for c in best}
        if n + 1 in by and by[n + 1][0][1] not in won:
            out.append(f"trick {n + 1} is led by {by[n + 1][0][1]}, and trick {n} was won by {' or '.join(sorted(won))}")
        out += [f"trick {n}: {who} plays {suit} on {led}, and has {led} later" for _, who, suit, *_ in trick
                if suit != led and any(c[1] == who and c[2] == led for c in cards.values() if c[0] > n)]
    return out


def _table_faults(puzzle, cards):
    """What is wrong with the grid as the table: across trick n's row run West's word and East's turned, down its column North's and
    South's turned. And no square takes a letter added both ways, where the preamble says so."""
    size, out, added = len(cards) // 4, [], {}
    at = {(c[0], c[1]): c for c in cards.values()}
    rows = {e["position"]["y"] + 1: e.get("solution") for e in puzzle.get("entries") or () if e["direction"] == "across"}
    grid = [rows.get(n) or "" for n in range(1, size + 1)]
    if any(len(row) != size for row in grid):
        return [f"the table is {size} rows of {size} squares, one for each trick"]
    for near, far, ways in (("West", "East", grid), ("North", "South", ["".join(col) for col in zip(*grid, strict=True)])):
        for n, line in enumerate(ways, 1):
            one, two = at[n, near], at[n, far]
            if one[4] + two[4][::-1] != line:
                out.append(f"trick {n}: {near}'s {one[4]} and {far}'s {two[4]} do not fill their line of the table, {line}")
            for sure, place in ((set.intersection(*one[5]), lambda i: i), (set.intersection(*two[5]), lambda i: size - 1 - i)):
                for i in map(place, sure):
                    added.setdefault((i, n - 1) if near == "West" else (n - 1, i), []).append(line)
    if NO_SHARED.search(puzzle["preamble"]):
        out += [f"the square {spot} takes a letter added both across and down" for spot, by in sorted(added.items()) if len(by) > 1]
    return out


def added_faults(puzzle):
    """What breaks ADDED in a solved puzzle: the lines are the 52 cards, each once as far as its letters tell, played as bridge
    is, and fill the table."""
    cards, out = _deal(puzzle)
    if out or len(cards) != 52:
        return out or [f"{len(cards)} clue lines are no pack of 52 cards"]
    suits, tops = Counter(c[2] for c in cards.values()), Counter(c[2] + c[3] for c in cards.values() if c[3])
    if set(suits.values()) != {13}:
        out.append(f"a pack has thirteen cards of each suit, and the letters added give {dict(sorted(suits.items()))}")
    if tops != Counter(s + h for s in SUITS for h in HONOURS):
        out.append(f"each suit has one ace, king, queen and jack, and the letters added give {' '.join(sorted(tops.elements()))}")
    if last := AT_END.search(puzzle["preamble"]):
        mine = (int(last[1]) - 1) * 4 + "abcd".index(last[2].lower()) + 1
        for k, (*_, word, places) in cards.items():
            ends = [len(word) - 1 in at for at in places]
            if k != mine and all(ends) or k == mine and not any(ends):
                out.append(f"{k}-offgrid: {word} has {'an' if k != mine else 'no'} added letter at its end, and the preamble says only {last[1]}({last[2]}) has")
    trumps = TRUMPS.search(puzzle["preamble"])
    return out + _play_faults(cards, trumps[1][0].upper() if trumps else None) + _table_faults(puzzle, cards)


def faults(puzzle):
    """What breaks the rule in a solved puzzle: a line altered any other way, a trick without one winning card, or discarded
    letters that are not those of the phrase the preamble prints. Nothing until every line has its answer."""
    lines = puzzle.get("offGrid") or []
    if not stated(puzzle) or not all(x.get("solution") for x in lines):
        return []
    if cards_added(puzzle):
        return added_faults(puzzle)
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
