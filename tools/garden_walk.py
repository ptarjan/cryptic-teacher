"""An open grid that a queen and her dog each walk round, beside trees that no answer enters (Listener 2488, a grid of 12 by 12 with 16 trees).

The preamble has the whole rule, so the page needs no key of its own: stated() reads its words. The queen goes from a square to one beside
it, across or down, and the dog by knight's moves. Each visits every square but the trees once and ends one move from the start the two
share, and the answers of a list, one after another, are the letters of one walk. The dog examines each tree before he goes on to the next:
the eight squares round a tree are a ring of knight's moves, so he goes round that ring in eight steps, one way or the other. He may set off in
the middle of a ring, which his closed walk then ends with (2488's printed starts ask for that). His moves are the same turned half round, and the queen's are the same in a mirror.

A tree is an empty square of the solved page (`fullSquares`), and a reader of the printed solution types # there. The page prints where each
of the dog's answers begins, and of the queen's the first alone, so bits_queen() and bits_dog() price what is left to choose, each from above."""
import re
from math import log2

import preamble_grants
import unclued_counts
from knight_tours import LEAPS, TRIES

#: The dog's sentence, which no other page has: it switches the form on, and counts the trees.
TREES = re.compile(r"\bdog\b[^.]{0,40}\bdashing\s+about\s+like\s+a\s+joyful\s+knight,?\s+thoroughly\s+examines\s+each\s+of\s+the\s+([a-z]+|\d+)\s+trees\s+before\s+"
                   r"moving\s+on\s+to\s+the\s+next\b", re.I)
#: What else the preamble has to say, each in its own words.
SAYS = {name: re.compile(said, re.I) for name, said in {
    "that the queen moves across or down": r"\bqueen\b[^.]{0,40}\balways\s+moves\s+(?:vertically\s+or\s+horizontally|horizontally\s+or\s+vertically)\b",
    "that each visits every available square once": r"\beach\s+visiting\s+each\s+available\s+square\s+once\s+only,\s+consecutively\s+spelling\s+out\s+the\s+answers\b",
    "that each ends one move from the start": r"\bfinishing\s+one\s+move\s+from\s+their\s+starts\b",
    "that the dog's moves have half-turn symmetry": r"\bhis\s+outing\s+giving\s+180\s+degrees\s+symmetry\s+to\s+the\s+halves\s+of\s+the\s+grid\b",
    "that the queen's have mirror symmetry": r"\bplan\s+of\s+the\s+queen.s\s+walk\s+would\s+have\s+mirror\s+symmetry\b",
}.items()}
LISTS = "Queen", "Dog"
BESIDE = (1, 0), (-1, 0), (0, 1), (0, -1)
RING = 8    # the squares round a tree


def stated(puzzle):
    """Whether the preamble of an open grid sends a dog round each of its trees."""
    return "openGrid" in puzzle and bool(TREES.search(preamble_grants.stated(puzzle)))


def trees(puzzle):
    """The squares marked as trees: the one mark that the page prints more than once."""
    at = {}
    for mark in puzzle.get("marked") or ():
        at.setdefault(mark.get("text"), set()).add((mark["x"], mark["y"]))
    many = [squares for squares in at.values() if len(squares) > 1]
    return many[0] if len(many) == 1 else set()


def lines(puzzle):
    """[(0 the queen's or 1 the dog's, which of that list's answers, the line)] in the list's order, or None where the lists are not so named."""
    out, walker, count = [], None, 0
    for item in puzzle.get("offGrid") or ():
        if "heading" in item:
            if item["heading"] not in LISTS:
                return None
            walker, count = LISTS.index(item["heading"]), 0
        count += 1
        if walker is None or item.get("label") != (f":{count}" if walker else f"{count}:"):
            return None
        out.append((walker, count, item))
    return out


def begins(puzzle):
    """{(0 or 1, which answer): its printed square}. The mark 1:1 is both walkers' start."""
    out = {}
    for mark in puzzle.get("marked") or ():
        if m := re.fullmatch(r"(\d*):(\d*)", mark.get("text") or ""):
            out |= {(walker, int(said)): (mark["x"], mark["y"]) for walker, said in enumerate(m.groups()) if said}
    return out


def page_faults(puzzle):
    """What is wrong with the page, solved or not."""
    said, dark = preamble_grants.stated(puzzle), trees(puzzle)
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    out = [f"openGrid, a queen and her dog: the preamble does not say {name}" for name, words in SAYS.items() if not words.search(said)]
    if puzzle["openGrid"] != {"ownNames": True}:
        out.append("openGrid, a queen and her dog: the preamble says how the lines go, so `openGrid` is `ownNames` alone")
    count = TREES.search(said)[1]
    if str(len(dark)) != count and len(dark) != unclued_counts.NUMBER_WORDS.get(count.lower()):
        out.append(f"openGrid, a queen and her dog: {len(dark)} trees are `marked`, and the preamble says {count}")
    if any(sum(abs(x - u) < 2 and abs(y - v) < 2 for u, v in dark) != 1 for x in range(cols) for y in range(rows)) or len(dark) * (RING + 1) != cols * rows \
            or {(cols - 1 - x, rows - 1 - y) for x, y in dark} != dark or cols % 2 or rows % 2:
        out.append("openGrid, a queen and her dog: each tree is not in the middle of its own nine squares, the same turned half round")
    if (listed := lines(puzzle)) is None:
        out.append("openGrid, a queen and her dog: its lists are Queen, labelled 1: 2: and on, and Dog, :1 :2 and on")
    elif set(begins(puzzle)) != {(0, 1)} | {(walker, k) for walker, k, _ in listed if walker}:
        out.append("openGrid, a queen and her dog: the squares `marked` are not the start and where each of the dog's answers begins")
    return out


def moves(puzzle):
    """(the queen's moves, the dog's round a tree, the dog's from one tree to another), each {square: squares}."""
    cols, rows, dark = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"], trees(puzzle)
    of = {(x, y): (x // 3, y // 3) for x in range(cols) for y in range(rows) if (x, y) not in dark}
    go = lambda by, fits: {(x, y): {to for dx, dy in by if (to := (x + dx, y + dy)) in of and fits(of[x, y], of[to])} for x, y in of}
    return go(BESIDE, lambda a, b: True), go(LEAPS, lambda a, b: a == b), go(LEAPS, lambda a, b: a != b)


def turns(puzzle):
    """(the half-turn, [the mirrors across and down]), each {square: square}. No other mirror will do: a closed walk turned over keeps two of its
    squares or two of its moves in place, and each diagonal has more squares than that."""
    cols, rows, dark = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"], trees(puzzle)
    squares = [(x, y) for x in range(cols) for y in range(rows) if (x, y) not in dark]
    return {(x, y): (cols - 1 - x, rows - 1 - y) for x, y in squares}, [
        mirror for mirror in ({(x, y): (cols - 1 - x, y) for x, y in squares}, {(x, y): (x, rows - 1 - y) for x, y in squares})
        if set(mirror.values()) == set(squares)]


def closed(text, pins, letters, rules):
    """The first two closed walks that spell `text` with the squares `pins` ({step: square}) at their steps; None when TRIES steps do not
    settle it. Each of `rules` is (go, turn, mate): go(step) is the moves from that step to the next, and the square at mate(step) is the turn of
    that at `step`."""
    size, found, tries = len(text), [], 0
    step_of = {sq: step for step, sq in pins.items()}
    for go, turn, mate in rules:
        here = [{sq for sq in letters if letters[sq] == text[step] and pins.get(step, sq) == sq and step_of.get(sq, step) == step} for step in range(size)]
        live, after = [None] * size, {pins[0]}
        for step in range(size - 1, -1, -1):
            live[step] = after = {sq for sq in here[step] if go(step)[sq] & after and turn[sq] in here[mate(step)]}
        stack, walk, used = [(0, sq) for sq in live[0]], [], set()
        while stack and len(found) < 2:
            step, sq = stack.pop()
            used.difference_update(walk[step:])
            del walk[step:]
            if (tries := tries + 1) > TRIES:
                return None
            walk.append(sq)
            used.add(sq)
            if step + 1 == size:
                if walk not in found:
                    found.append(list(walk))
                continue
            twin = mate(step + 1)
            stack += [(step + 1, to) for to in sorted(go(step)[sq] & live[step + 1] - used)
                      if (turn[to] == walk[twin] if twin <= step else turn[to] not in used)]
    return found


def lay(puzzle, letters, told):
    """({line id: its `path`}, None) where the answers `told` ({line id: ANSWER}) lie on the filled grid `letters` ({square: letter}) in one way
    only, the queen's one after another along her walk and the dog's along his, or (None, why)."""
    if why := page_faults(puzzle):
        return None, why[0]
    dark, (beside, ring, across) = trees(puzzle), moves(puzzle)
    if set(letters) != set(beside):
        odd = sorted(set(letters) ^ set(beside))[0]
        return None, "row {1} column {0} {2}".format(odd[0] + 1, odd[1] + 1, "is a tree, and holds a letter" if odd in dark else "holds no letter, and is no tree")
    half, mirrors = turns(puzzle)
    listed, at, paths, size = lines(puzzle), begins(puzzle), {}, len(letters)
    for walker, name in enumerate(LISTS):
        own = [(f"{k}-offgrid", which) for k, (who, which, _) in enumerate(listed, 1) if who == walker]
        text, pins = "", {}
        for cid, which in own:
            if (walker, which) in at:
                pins[len(text)] = at[walker, which]
            text += told[cid]
        if len(text) != size:
            return None, f"the answers of the {name} have {len(text)} letters, and the grid {size} squares"
        if walker:
            found = closed(text, pins, letters, [(lambda step, s=s: across if (step + 1) % RING == s else ring, half, lambda step: (step + size // 2) % size)
                                                 for s in range(RING)])
        else:       # the mirror turns her walk round: the step k is the mirror of the step c - k, whose two middles are moves over the mirror
            found = closed(text, pins, letters, [(lambda step: beside, mirror, lambda step, c=c: (c - step) % size) for mirror in mirrors for c in range(1, size, 2)])
        if found is None or len(found) != 1:
            ways = "more ways than can be tried" if found is None else "several ways" if found else "no way"
            return None, f"the answers of the {name} go round the garden in {ways}"
        step = 0
        for cid, _ in own:
            paths[cid] = " ".join(f"{x},{y}" for x, y in found[0][step:step + len(told[cid])])
            step += len(told[cid])
    return paths, None


def bits_queen(puzzle):
    """The choice, in bits, of the queen's walk, from above: every walk of her half of the garden, as many steps as it has squares, from a square at
    the mirror by way of the start to a square at the mirror, also one that comes to a square twice. The mirror has the other half."""
    beside, start, ways = moves(puzzle)[0], begins(puzzle)[0, 1], 0
    for mirror in turns(puzzle)[1]:
        side = {sq for sq in beside if (sq < mirror[sq]) == (start < mirror[start])}
        edge = {sq for sq in side if mirror[sq] in beside[sq]}
        here, to_edge = {start: 1}, []
        for _ in range(len(side)):
            to_edge.append(sum(many for sq, many in here.items() if sq in edge))
            on = {}
            for sq, many in here.items():
                for to in beside[sq] & side:
                    on[to] = on.get(to, 0) + many
            here = on
        ways += sum(a * b for a, b in zip(to_edge, reversed(to_edge)))
    return log2(ways) if ways else None


def bits_dog(puzzle, lengths):
    """The choice, in bits, of the dog's walk whose answers have `lengths`, from above: for half his trees in turn, the square he comes to and the way he
    goes round, with the numbers of both halves in their places, also where he comes to a tree twice. The turn has the other half."""
    _, ring, across = moves(puzzle)
    half, at, pins, step = turns(puzzle)[0], begins(puzzle), {}, 0
    size = len(ring)
    for which, length in enumerate(lengths, 1):
        pins[step] = at[1, which]
        step += length
    held = lambda k, sq: pins.get(k % size, sq) == sq and pins.get((k + size // 2) % size, half[sq]) == half[sq]
    ways = 0
    for begin, entry in ((begin, sq) for begin in range(1 - RING, 1) for sq in ring):     # the first ring has the start in it
        here = {entry: 1}
        for first in range(begin, begin + size // 2, RING):
            on = {}
            for sq, many in here.items():
                for second in ring[sq] if held(first, sq) else ():
                    run = [sq, second]
                    while len(run) < RING:
                        run += ring[run[-1]] - {run[-2]}
                    if all(held(first + k, to) for k, to in enumerate(run)):
                        for to in across[run[-1]]:
                            on[to] = on.get(to, 0) + many
            here = on
        ways += here.get(half[entry], 0)
    return log2(ways) if ways else None


def laid(puzzle, letters):
    """(faults, the name of each line, its squares, its bits of choice, those of both walks) of a solved page whose grid holds `letters`, {square: letter}."""
    out, title, runs, own, walks = [], [], [], [], ([], [])
    beside, ring, across = moves(puzzle)
    listed, at, (half, mirrors) = lines(puzzle), begins(puzzle), turns(puzzle)
    say = "openGrid, a queen and her dog: {}".format
    if odd := sorted(set(letters) ^ set(beside)):
        return [say("the squares with no letter are not the trees: " + " ".join(f"{x},{y}" for x, y in odd[:5]))], title, runs, own, 0
    for walker, which, item in listed:
        word, run = item.get("solution") or "", [tuple(map(int, square.split(","))) for square in item.get("path", "").split()]
        name = f"{item['label']} {word}"
        if not word or [letters.get(sq) for sq in run] != list(word):
            out.append(say(f"{item['label']} {word or 'no answer'} does not read along its `path`"))
            continue
        if run[0] != at.get((walker, which), run[0]):
            out.append(say(f"{name} does not start at its number"))
        title.append(name)
        runs.append(run)
        walks[walker].extend(run)
    if out:
        return out, title, runs, own, 0
    edges = [{frozenset(step) for step in zip(walk, walk[1:] + walk[:1])} for walk in walks]
    for walk, name in zip(walks, LISTS):
        if len(walk) != len(letters) or set(walk) != set(letters):
            out.append(say(f"the {name} does not visit each square but the trees once: {len(walk)} steps, {len(set(walk))} of {len(letters)} squares"))
        steps = list(zip(walk, walk[1:] + walk[:1]))
        if off := [step for step in steps if step[1] not in (beside[step[0]] if name == LISTS[0] else ring[step[0]] | across[step[0]])]:
            out.append(say("the {} has no such move, {},{} to {},{}".format(name, *off[0][0], *off[0][1])))
        elif name == LISTS[1] and len({k % RING for k, (a, b) in enumerate(steps) if b in across[a]}) != 1:
            out.append(say("the Dog goes on from a tree before he has been to the eight squares round it"))
    same = lambda made, turn: {frozenset(turn[sq] for sq in edge) for edge in made} == made
    if not out and not any(same(edges[0], mirror) for mirror in mirrors):
        out.append(say("the queen's walk is not the same in a mirror"))
    if not out and not same(edges[1], half):
        out.append(say("the dog's walk is not the same turned half round"))
    if out:
        return out, title, runs, own, 0
    prices = bits_queen(puzzle), bits_dog(puzzle, [len(run) for (walker, *_), run in zip(listed, runs) if walker])
    either = {sq: ring[sq] | across[sq] for sq in ring}
    for k, ((walker, *_), run) in enumerate(zip(listed, runs)):
        after = runs[k + 1][0] if k + 1 < len(runs) and listed[k + 1][0] == walker else walks[walker][0]
        here = {run[0]: 1}
        for _ in run:
            on = {}
            for sq, many in here.items():
                for to in (either if walker else beside)[sq]:
                    on[to] = on.get(to, 0) + many
            here = on
        own.append(log2(here[after]))
    return out, title, runs, own, sum(prices)
