"""The surface of a football (a truncated icosahedron) laid out flat: twelve pentagons and twenty hexagons, a letter at each side and
each corner of a face, and words that run end to end round each (Listener 3617). A row of listener_boards_eye.tsv says which five
hexagons lie round each pentagon, clockwise, which settles the whole ball; the net is laid here, each face whole with a ring of
cells of its own, so a side is two cells and a corner three that hold the same (`edgesMatch`). tools/figure_pages.py has its form."""
import math
import re
from collections import Counter, defaultdict

import groups
import ring_lights
import tiles

#: How long a side is, how much of it the cell in its middle takes, and how deep the cells are: so that a pentagon's
#: corner cell is a kite and every side cell one rectangle.
SIDE, PART = 2.5, 0.42
DEEP = (1 - PART) / 2 / math.tan(math.pi / 5)

BALL = re.compile(r"\b(?:complete|whole|entire)\s+surface\s+of\s+a\s+(?:soccer\s+ball|football)\b", re.IGNORECASE)
COUNT = {"two": 2, "three": 3, "four": 4}
ROUND = re.compile(rf"\b({'|'.join(COUNT)})\s+(?:entries|answers|words)\s+running\s+round\s+each\s+(?:shape|face)\b([^.]*)", re.IGNORECASE)
EITHER = re.compile(r"\bnot\s+necessarily\s+in\s+the\s+same\s+direction\b|\bin\s+either\s+direction\b", re.IGNORECASE)


#: What a hexagon's clues do to one answer of the two (Listener 3617).
OMITTED = re.compile(r"\bone\s+of\s+each\s+pair\s+of\s+hexagon\s+clues\s+must\s+be\s+entered\s+with\s+a\s+letter\s+omitted\s+wherever\s+it\s+occurs\b",
                     re.IGNORECASE)


def words_said(preamble):
    """How many words the preamble has run round each face, each either way, or None."""
    said = ROUND.search(preamble or "")
    return COUNT[said[1].lower()] if said and EITHER.search(said[2]) else None


def faces(pentagons):
    """{face: the faces at its sides, clockwise}: the hexagons 1 to 20, and the pentagons after them in the order of the row, from the
    hexagons round each. Raises ValueError where those make no ball."""
    if len(pentagons) != 12 or any(len(p) != 5 or len(set(p)) != 5 for p in pentagons) or Counter(
            h for p in pentagons for h in p) != Counter({h: 3 for h in range(1, 21)}):
        raise ValueError("a football has twelve pentagons of five hexagons each, and every hexagon 1 to 20 at three of them")
    if pentagons != sorted(pentagons) or any(p[0] != min(p) for p in pentagons):
        raise ValueError("the hexagons round a pentagon are typed from the lowest, and the pentagons in order")
    out, after = {n: list(p) for n, p in enumerate(pentagons, 21)}, defaultdict(dict)
    for n, p in out.items():
        for a, b in zip(p, p[1:] + p[:1], strict=True):   # n, a and b meet at a corner: round a come b and n, round b n and a
            after[a][b] = n
            after[b][n] = a
    for h in range(1, 21):
        run = [min(after[h])]
        while (then := after[h].get(run[-1])) is not None and then != run[0] and len(run) < 7:
            run.append(then)
        if then != run[0] or len(run) != 6:
            raise ValueError(f"the faces round the hexagon {h} do not go once round it")
        out[h] = run
    if odd := [(f, g) for f, run in out.items() for g in run if f not in out[g]]:
        raise ValueError(f"the faces {odd[0][0]} and {odd[0][1]} do not meet from both sides")
    return dict(sorted(out.items()))


def _shape(sides, middle, turn):
    """The corners of a regular face clockwise, corner k between side k - 1 and side k, whose side 0 faces `turn` degrees."""
    far, half = SIDE / 2 / math.sin(math.pi / sides), 180 / sides
    return [(middle[0] + far * math.cos(math.radians(a)), middle[1] + far * math.sin(math.radians(a)))
            for a in (turn - half + 360 / sides * k for k in range(sides))]


def _net(ring):
    """{face: (its middle, the way its side 0 faces)}: from the hexagon 1 outwards, each next face the one that can lie nearest the
    middle against one already laid, over none of them."""
    flat = lambda f: SIDE / 2 / math.tan(math.pi / len(ring[f]))
    laid, shapes = {1: ((0.0, 0.0), 90.0)}, {1: _shape(6, (0, 0), 90)}
    while len(laid) < len(ring):
        found = []
        for f, (middle, turn) in laid.items():
            for k, g in enumerate(ring[f]):
                if g in laid:
                    continue
                way = turn + 360 / len(ring[f]) * k
                far = flat(f) + flat(g)
                at = (middle[0] + far * math.cos(math.radians(way)), middle[1] + far * math.sin(math.radians(way)))
                found.append((round(math.hypot(*at), 6), f, g, at, (way + 180 - 360 / len(ring[g]) * ring[g].index(f)) % 360))
        for _, _, g, at, turn in sorted(found):
            mine = _shape(len(ring[g]), at, turn)
            if not any(tiles.overlap(mine, other) for other in shapes.values()):
                laid[g], shapes[g] = (at, turn), mine
                break
        else:
            raise ValueError("no net of the ball lies flat")
    return laid


def board(pentagons):
    """({(column, row): the corners of its cell}, {face: the middle of it}, the pairs of cells that are one on the ball). Face n is row
    n - 1: a cell at each side and each corner, clockwise from the top left."""
    ring = faces(pentagons)
    cells, hubs, place = {}, {}, {}
    for f, (middle, turn) in _net(ring).items():
        n = len(ring[f])
        rim = _shape(n, middle, turn)
        part = lambda a, b, t: (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        inner = [part(middle, q, 1 - DEEP * math.tan(math.pi / n) * 2) for q in rim]
        cut = []
        for k in range(n):   # the two places where the cell of side k begins and ends, and those inside them
            a, b = rim[k], rim[(k + 1) % n]
            way = turn + 360 / n * k
            in_ = lambda q, way=way: (q[0] - DEEP * SIDE * math.cos(math.radians(way)), q[1] - DEEP * SIDE * math.sin(math.radians(way)))
            p, q = part(a, b, (1 - PART) / 2), part(a, b, (1 + PART) / 2)
            cut.append((p, q, in_(q), in_(p)))
        made = {}
        for k in range(n):
            j = (k + 1) % n
            made["side", k] = list(cut[k])
            made["corner", k] = [cut[k][1], rim[j], cut[j][0], cut[j][3], *([inner[j]] if n == 6 else []), *([cut[k][2]] if n == 6 else [])]
        mid = lambda some: [sum(q[i] for q in some) / len(some) for i in (0, 1)]
        angle = lambda key: (math.degrees(math.atan2(mid(made[key])[1] - middle[1], mid(made[key])[0] - middle[0])) + 135) % 360
        for x, key in enumerate(sorted(made, key=angle)):
            cells[x, f - 1], place[(f, *key)] = made[key], (x, f - 1)
        hubs[f] = middle
    met = set()
    for f, run in ring.items():
        for k, g in enumerate(run):
            h = run[(k + 1) % len(run)]   # f, g and h meet at the corner after side k
            met.add(frozenset((place[f, "side", k], place[g, "side", ring[g].index(f)])))
            met.add(frozenset((place[f, "corner", k], place[g, "corner", (ring[g].index(f) - 1) % len(ring[g])])))
            met.add(frozenset((place[f, "corner", k], place[h, "corner", ring[h].index(f)])))
    return cells, hubs, sorted(sorted(pair) for pair in met)


def omitted(word):
    """{what is left of a word with one of its letters omitted wherever it occurs: that letter}."""
    return {word.replace(letter, ""): letter for letter in word}


def _word_faults(puzzle):
    """What is wrong with the words of the solved lights: the light's letters are those of the two answers its lines clue, one after the
    other and each either way, whole but for one round each
    hexagon that is short of a letter wherever it occurs, where the preamble says so (OMITTED). And cells that are one on the ball
    hold one letter."""
    lines, out, short_one = puzzle.get("offGrid") or [], [], OMITTED.search(puzzle.get("preamble") or "")
    for e in puzzle["entries"]:
        if not (entered := e.get("solution")):
            continue
        name, mine = f"{e['number']}-{e['direction']}", (e.get("clue") or {}).get("lines") or []
        words = [re.sub("[^A-Z]", "", (lines[k - 1].get("solution") or "").upper()) for k in mine if 0 < k <= len(lines)]
        if len(mine) != 2 or len(set(mine)) != 2 or len(words) != 2 or not all(words):
            out.append(f"{name}: a solved light round a face names the two clue lines whose answers run round it, both answered")
            continue
        one, two = words
        ways = [(one, two)] if not short_one or len(entered) == 10 else [(short, two) for short in omitted(one)] + [(one, short) for short in omitted(two)]
        if not any(entered == a + b for first, last in ways for a in (first, first[::-1]) for b in (last, last[::-1])):
            out.append(f"{name}: {entered} is not {one} and {two} one after the other, each either way"
                       + (", with a letter of one of them omitted wherever it occurs" if short_one and len(entered) != 10 else ""))
    held = {at: letter for e in puzzle["entries"] if e.get("solution") for at, letter in zip(groups.cells(e), e["solution"], strict=True)}
    for a, b in puzzle["edgesMatch"]:
        a, b = tuple(a), tuple(b)
        if a in held and b in held and held[a] != held[b]:
            out.append(f"{a} and {b} are one place on the ball, and hold {held[a]} and {held[b]}")
    return out


def faults(puzzle):
    """What is wrong with the lights, their words and the `edgesMatch` of a ball (`startHidden` `words`): every pair is checked against the ball
    itself, as the cells of a side and of a corner are two and three that hold the same and not of one shape."""
    rule, said = ring_lights.rule_of(puzzle), puzzle.get("preamble") or ""
    if not BALL.search(said) or words_said(said) != rule.get("words"):
        return [f"startHidden has {rule.get('words')} words round each light, and the preamble does not say that of the surface of a football"]
    if {k for k in rule if k != ring_lights.LAID} != {"squares", "words"} or rule["squares"] != "light":
        return ["startHidden `words` goes with `squares` light alone: each word goes either way"]
    lights = {n: ring_lights.clockwise(groups.cells(e), rule) for n, e in enumerate(puzzle["entries"])}
    of = {at: (n, k) for n, run in lights.items() for k, at in enumerate(run)}
    if Counter(map(len, lights.values())) != Counter({12: 20, 10: 12}) or len(of) != 360:
        return ["the lights of a football are twenty rings of twelve cells and twelve of ten, none sharing a cell"]
    pairs = [tuple(map(tuple, pair)) for pair in puzzle.get("edgesMatch") or ()]
    if odd := [at for pair in pairs for at in pair if at not in of]:
        return [f"edgesMatch: {odd[0]} is no cell of a light"]
    same = defaultdict(set)
    for a, b in pairs:
        same[a].add(b)
        same[b].add(a)
    if len({frozenset(pair) for pair in pairs}) != len(pairs) or len(pairs) != 90 + 180:
        return ["edgesMatch on a football is its 90 sides, two cells each, and the three pairs of each of its 60 corners"]
    for n, run in lights.items():
        first = next((k for k, at in enumerate(run) if len(same[at]) == 1), 0)
        turned = run[first:] + run[:first]
        sides, corners = turned[::2], turned[1::2]
        if any(len(same[at]) != 1 for at in sides) or any(len(same[at]) != 2 for at in corners):
            return [f"edgesMatch: round the light at {run[0]} the cells are not a side's and a corner's in turn"]
        meets = [next(iter(same[at])) for at in sides]
        names = [of[at][0] for at in meets]
        if n in names or len(set(names)) != len(names) or len(run) == 10 and any(len(lights[m]) != 12 for m in names):
            return [f"edgesMatch: the faces round the light at {run[0]} are not those of a football"]
        for k, at in enumerate(corners):
            # the corner after a side here is the corner before that side in the face over it, and the other way about
            j = (k + 1) % len(sides)
            over, next_ = lights[names[k]], lights[names[j]]
            want = {over[(of[meets[k]][1] - 1) % len(over)], next_[(of[meets[j]][1] + 1) % len(next_)]}
            if same[at] != want:
                return [f"edgesMatch: the corner {at} is not beside {sorted(same[at])} on the ball"]
    return _word_faults(puzzle)
