"""A page whose labels are co-ordinates that its own answers write (`openGrid` way `coordinates`, Listener 2086, "Jabberish"). The
clues whose names the diagram prints are its edges: one that reads down gives a letter to each row, one that reads across a letter to each
column, and a square has those of the edges nearest to it. Every other clue's label is two such letters, so the page itself says
where its answer starts, as far as a letter that an edge repeats leaves that open; from there it reads right or down. The preamble
then names squares by the same letters: groups that each spell a word, and words that start at one square each. A solved page
records those words (`openGrid.words`), and they are held to TEXTS, the writing they are all from.

What a fill has to pay for is every choice that this leaves. A line costs the number of its layings that fit in the grid, from
every square that its label could name in either order, for the page does not say which letter comes first. A named word costs the
choice of one name of the cast as well. The groups, row before column, cost that order, the choice of a text and of their words
in it, and for each letter the number of squares its pair could name. A letter of a group checks something only where a line
runs through every square it could name; any other group letter does no more than fill its square, and then the groups have to
leave one way to fill those squares. open_grid.unproved weighs the lines without the groups, and then with them."""
import re
from math import comb, log2

import full_squares
import preamble_grants
from groups import cells, off_grid
from unclued_counts import COUNT, number

WAY = "coordinates"
#: What such a page says: its edges come first, and give the letters of the rows and the columns.
EDGES = re.compile(r"\bletter positions can be ascertained for the columns and rows\b", re.I)
PAIR = "[A-Z]{2}"
#: One of its groups, "(HN. ED. EA. TL.)".
GROUP = re.compile(rf"\(({PAIR}(?:[.,\s\u2014\u2013-]+{PAIR})*)[.,]?\)")
#: What divides the groups: those before it are out of the text, those after it out of the text's title.
NEEDED = re.compile(r"\bare all necessary for\b", re.I)
#: The words that start at squares it names: "four words starting from SL, BR, ON, IJ respectively, are characters in the same idiom".
CAST = re.compile(rf"\b{COUNT} words starting from ({PAIR}(?:,? (?:and )?{PAIR})*),? respectively,? are characters in the same idiom\b")

#: The writings such a page may quote: a title, the passage its groups are out of, and the cast of its author's books. A claimed word that
#: is not here is refused, so a changed letter cannot make another word of a group. Another page's text is a row of its own.
TEXTS = (
    {"title": "The Hunting of the Snark",       # Lewis Carroll, 1876; the cast is that of the two Alice books too
     "passage": "They sought it with thimbles, they sought it with care; they pursued it with forks and hope; "
                "they threatened its life with a railway-share; they charmed it with smiles and soap",
     "cast": ("ALICE", "BAKER", "BANDERSNATCH", "BANKER", "BARRISTER", "BEAVER", "BELLMAN", "BILL", "BILLIARDMARKER", "BONNETMAKER", "BOOJUM", "BOOTS",
              "BOROGOVE", "BROKER", "BUTCHER", "CARPENTER", "CATERPILLAR", "CHESHIRECAT", "COOK", "DAISY", "DINAH", "DODO", "DORMOUSE", "DUCHESS",
              "DUCK", "EAGLET", "FAWN", "GNAT", "GOAT", "GRYPHON", "HAIGHA", "HATTA", "HATTER", "HUMPTYDUMPTY", "JABBERWOCK", "JUBJUB",
              "KINGOFHEARTS", "KNAVEOFHEARTS", "LILY", "LION", "LOBSTER", "LORY", "MADHATTER", "MARCHHARE", "MOCKTURTLE", "MOUSE", "OYSTER", "PIGEON",
              "PUPPY", "QUEENOFHEARTS", "RATH", "REDKING", "REDKNIGHT", "REDQUEEN", "ROSE", "SHEEP", "SNARK", "TIGERLILY", "TOVE", "TWEEDLEDEE",
              "TWEEDLEDUM", "UNICORN", "WALRUS", "WHITEKING", "WHITEKNIGHT", "WHITEQUEEN", "WHITERABBIT")},
)


def tokens(text):
    """The words of `text` in capitals, a hyphened one whole."""
    return [re.sub("[^A-Z]", "", word) for word in text.upper().split()]


def groups_said(puzzle):
    """([the pairs of each group out of the passage], [of each out of the title]) in the preamble's order."""
    told = preamble_grants.stated(puzzle)
    cut = NEEDED.search(told)
    found = ([], [])
    for m in GROUP.finditer(told):
        found[bool(cut) and m.start() > cut.start()].append(re.findall(PAIR, m[1]))
    return found


def cast_said(puzzle):
    """[the pair each named word starts at], or [] where the preamble names none or not as many as it counts."""
    said = CAST.search(preamble_grants.stated(puzzle))
    pairs = re.findall(PAIR, said[2]) if said else []
    return pairs if said and number(said[1]) == len(pairs) == len(set(pairs)) else []


def word_names(puzzle):
    """The names of the words a solved page records: its groups "1", "2"... in the order printed, and the pairs its cast starts at."""
    return [str(k) for k in range(1, sum(map(len, groups_said(puzzle))) + 1)] + cast_said(puzzle)


def page_faults(puzzle):
    """What is wrong with the page before it is solved."""
    printed = [name for row in puzzle["squareLabels"] for name in row if name]
    labels = [item.get("label") or "" for _, item in off_grid(puzzle)]
    first, last = groups_said(puzzle)
    out = []
    if not EDGES.search(preamble_grants.stated(puzzle)):
        out.append(f"openGrid {WAY}: the preamble does not say that letter positions are ascertained for the columns and rows")
    if not first or not last or not cast_said(puzzle):
        out.append(f"openGrid {WAY}: the preamble does not group its squares by what is necessary for what, or not count the words it starts "
                   "at squares of their own")
    if extra := sorted(set(puzzle["openGrid"]) - {"way", "words"}):
        out.append(f"openGrid {WAY}: takes no `{extra[0]}`")
    if not printed or len(set(printed)) != len(printed) or sorted(name for name in labels if name in printed) != sorted(printed):
        out.append(f"openGrid {WAY}: each name that the diagram prints is one clue's, and printed once")
    if odd := [name for name in labels if name not in printed and not re.fullmatch(PAIR, name)]:
        out.append(f"openGrid {WAY}: a label is a name the diagram prints or two letters, a row's and a column's: {odd[:5]}")
    if any(set(item) & {"path", "starts", "ends"} for _, item in off_grid(puzzle)):
        out.append(f"openGrid {WAY}: its labels say where its lines start, so none states its squares")
    return out


def named_squares(edges, white):
    """({the letters of a row and a column: the squares of `white` they name}, [the squares that the edges give no such name])."""
    at, lost = {}, []

    def letter(sq, along):
        """The letter that the nearest edge running `along` (0 across, 1 down) has beside `sq`."""
        near = sorted((abs(end[1 - along] - sq[1 - along]), ch) for edge in edges for end, ch in edge.items()
                      if end[along] == sq[along] and len({square[1 - along] for square in edge}) == 1)
        return near[0][1] if near and (len(near) == 1 or near[0][0] < near[1][0]) else None
    for sq in sorted(white):
        row, column = letter(sq, 1), letter(sq, 0)
        if row and column:
            at.setdefault(row + column, []).append(sq)
        else:
            lost.append(sq)
    return at, lost


def text_bits(first, last, cast):
    """The bits it takes to choose, out of TEXTS, the words `first` of a passage, `last` of its title and `cast`: (of the first two
    together, of one of the cast), or why they are not from one of them. The choice of a text is put at that of a listed word, for
    a solver may quote any. A title's word may be in the plural."""
    for text in TEXTS:
        passage, title = tokens(text["passage"]), tokens(text["title"])
        left, over = iter(passage), iter(title)
        if all(word in left for word in first) and all(any(word in (one, one + "S") for one in over) for word in last) \
                and len(set(cast)) == len(cast) and set(cast) <= set(text["cast"]):
            return (log2(len(full_squares._words())) + log2(comb(len(passage), len(first))) + log2(comb(len(title), len(last))) + len(last),
                    log2(len(text["cast"]))), None
    return None, f"{', '.join([*first, *last, *cast])} are not, in that order, the words of one text, its title and its cast (label_squares.TEXTS)"


def fillings(free, pairs, at, letters):
    """How many ways, up to two, the squares `free`, which no line runs through, take letters so that each of `pairs` (two letters, and the
    letter it is to find) still has its letter in a square it names, and each square one that some pair looks for there."""
    wants = {sq: sorted({ch for pair, ch in pairs if sq in at[pair]}) for sq in free}
    # a pair whose letter a line already holds asks nothing of these squares
    asks = [([sq for sq in at[pair] if sq in wants], ch) for pair, ch in pairs
            if not any(letters[sq] == ch for sq in at[pair] if sq not in wants)]
    order = sorted(free, key=lambda sq: len(wants[sq]))

    def count(k, held):
        if any(not any(held.get(sq, ch) == ch for sq in squares) for squares, ch in asks):
            return 0
        if k == len(order):
            return 1
        found = 0
        for ch in wants[order[k]]:
            found += count(k + 1, {**held, order[k]: ch})
            if found > 1:
                break
        return found
    return count(0, {})


def laid_lines(puzzle, lay):
    """(why the solved page does not stand, its lines, its groups), each of the two (names, the squares of each, the bits each cost) as
    open_grid.unproved takes them. `lay(at, n)`: every run of `n` squares, right or down, from a square."""
    letters = {sq: ch for e in puzzle["entries"] for sq, ch in zip(cells(e), e["solution"], strict=True)}
    printed = {name: (x, y) for y, row in enumerate(puzzle["squareLabels"]) for x, name in enumerate(row) if name}
    items, out = [item for _, item in off_grid(puzzle)], []
    names, laid, own, nothing = [], [], [], ([], [], [])
    first, last = groups_said(puzzle)
    given, keys = puzzle["openGrid"].get("words"), word_names(puzzle)
    if not isinstance(given, dict) or set(given) != set(keys) or not all(isinstance(w, str) and re.fullmatch("[A-Z]+", w) for w in given.values()):
        return [f"openGrid {WAY}: a solved page has a word in capitals for each group of its preamble and each square a word starts at, and "
                f"no other (`words`; in a fill {', '.join(f'{key}-word' for key in keys)})"], nothing, nothing

    def reads(name, word, starts, extra=0.0):
        """Lay `word` from one of `starts`; its squares, or None."""
        ways = [run for sq in starts for run in lay(sq, len(word)) if all(square in letters for square in run)]
        found = [run for run in ways if "".join(letters[sq] for sq in run) == word]
        if not found:
            out.append(f"openGrid: {name} {word} does not read right or down from " + (
                f"{' or '.join(f'({x}, {y})' for x, y in starts)}" if starts else "any square, for no square has that name"))
            return None
        names.append(f"{name} {word}")
        laid.append(found[0])
        own.append(log2(len(ways)) + extra)
        return found
    edges = []
    for item in items:
        if item.get("label") in printed and (found := reads(item["label"], item["solution"], [printed[item["label"]]])):
            if len(found) > 1:
                return [f"openGrid: {names[-1]} reads both right and down, so it does not say which letters it gives"], nothing, nothing
            edges.append(dict(zip(found[0], item["solution"])))
    if out:
        return out, nothing, nothing
    at, lost = named_squares(edges, letters)
    if lost:
        return [f"openGrid: the edges give these squares no one letter for the row and one for the column: {lost[:5]}"], nothing, nothing
    for item in items:
        if (label := item.get("label")) not in printed:
            reads(label, item["solution"], sorted({*at.get(label, ()), *at.get(label[::-1], ())}))
    spelt = [given[key] for key in keys]
    grouped, cast = spelt[:len(first) + len(last)], spelt[len(first) + len(last):]
    bits, why = text_bits(grouped[:len(first)], grouped[len(first):], cast)
    if why:
        return [*out, f"openGrid: {why}"], nothing, nothing
    for pair, word in zip(cast_said(puzzle), cast, strict=True):
        reads(pair, word, at.get(pair, []), bits[1])
    if out:
        return out, nothing, nothing
    ways = {}
    for name, run in zip(names, laid):
        for sq in run if len(run) > 1 else ():
            if (had := ways.setdefault((sq, run[1][0] > run[0][0]), name)) != name:
                out.append(f"openGrid: {had} and {name} run the same way over ({sq[0]}, {sq[1]})")
    pairs = []
    for group, word in zip([*first, *last], grouped, strict=True):
        if len(group) != len(word) or any(ch not in {letters[sq] for sq in at.get(pair, ())} for pair, ch in zip(group, word)):
            out.append(f"openGrid: the squares {' '.join(group)} of the preamble do not spell {word}")
        pairs += zip(group, word)
    if out:
        return out, nothing, nothing
    lined = {sq for run in laid for sq in run}
    free = sorted(set(letters) - lined)
    if bare := [sq for sq in free if not any(sq in at[pair] and letters[sq] == ch for pair, ch in pairs)]:
        return [f"openGrid: no line runs through these squares, and no group has their letters: {bare[:5]}"], nothing, nothing
    if fillings(free, pairs, at, letters) != 1:
        return ["openGrid: the preamble's groups can fill the squares that no line runs through in more ways than one"], nothing, nothing
    checks = [(pair, ch) for pair, ch in pairs if lined.issuperset(at[pair])]
    squares = [next(sq for sq in at[pair] if letters[sq] == ch) for pair, ch in checks]
    return [], (names, laid, own), (["the preamble's groups"], [squares], [1 + bits[0] + sum(log2(len(at[pair])) for pair, _ in checks)])
