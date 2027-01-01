"""A match point by point (`openGrid` way `games`, Listener 2906, "Game, Set & Match"): each clue is a game and each letter of its answer a
point, won by one player or the other. The points of one, in the order of the match, fill the squares row by row, and those of the
other fill the same squares column by column. So the counts come to twice the squares, and each answer is cut, letter by letter, between
the next squares of the two readings."""
import re

#: The words of a preamble that give the page its way.
STATED = re.compile(r"\bacross squares working left to right, row by row, from top to bottom show the \d+ points won by A in correct order\b"
                    r".*\bdown squares working top to bottom, column by column, from left to right show the points won by B\b"
                    r".*\bEach clue represents one game and each letter of the answer represents in correct order one point\b", re.S)


def counted(item):
    """How many letters a clue's count gives its answer, "(3,3)" six."""
    return sum(map(int, re.findall(r"\d+", (item.get("clue") or {}).get("enumeration") or "")))


def ends(word, across, down, starts):
    """Every number of points that the first player can have after the game `word`, where he had one of `starts` before it. `starts` and
    the answer are each {his points: the other's}; `across` and `down` are the letters that each of them fills in turn."""
    states = set(starts.items())
    for ch in word:
        states = {to for a, b in states for to, held in (((a + 1, b), across[a:a + 1]), ((a, b + 1), down[b:b + 1])) if held == ch}
    return dict(states)


def faults(puzzle):
    """What is wrong with a page of the way `games`: its preamble does not say so, its counts do not fill the grid both ways, or, once
    solved, an answer is no run of the next points of the two players."""
    cols, rows = puzzle["dimensions"]["cols"], puzzle["dimensions"]["rows"]
    lines = puzzle.get("offGrid") or []
    if not STATED.search(puzzle.get("preamble") or ""):
        return ["openGrid games: the preamble does not fill the rows with one player's points and the columns with the other's"]
    if odd := [item.get("label") for k, item in enumerate(lines, 1) if item.get("label") != str(k)]:
        return [f"openGrid games: the clues are not numbered from 1 in the order of the games: {odd[:3]}"]
    if (many := sum(map(counted, lines))) != 2 * cols * rows:
        return [f"openGrid games: the counts come to {many}, not each of {cols * rows} squares twice"]
    if not all(e.get("solution") for e in puzzle["entries"]) or not all(item.get("solution") for item in lines):
        return []
    held = {(e["position"]["x"] + k, e["position"]["y"]): ch for e in puzzle["entries"] for k, ch in enumerate(e["solution"])}
    if len(held) != cols * rows:
        return ["openGrid games: the rows do not fill the grid"]
    across = "".join(held[x, y] for y in range(rows) for x in range(cols))
    down = "".join(held[x, y] for x in range(cols) for y in range(rows))
    score = {0: 0}
    for item in lines:
        word = re.sub(r"[^A-Z]", "", item["solution"])
        score = ends(word, across, down, score)
        if not score:
            return [f"openGrid games: clue {item['label']}, {word}, is not cut between the next squares of the rows and of the columns"]
    return [] if score == {len(across): len(down)} else ["openGrid games: the answers do not fill the rows and the columns"]
