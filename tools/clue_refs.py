"""Which of several ways to fill a grid the clues' references to one another fit.

Clues name other lights by number: "Author of 12", "4 down's partner", "See
5". Filled another way (across and down exchanged, two answers swapped), the
same numbers name other answers, and "Author of 12" points at a vegetable. So
each fill is scored on every reference: whether the light is there, whether
the answer it names has to do with the answer it is in the clue of (this from
what the clues of held puzzles say of the two), whether its letters are in it,
whether "See 5" continues a phrase. margin() is the best fill's lead in nats
over the next; file_answer_lists files on it above SURE.

WEIGHTS are a logistic regression's, fitted to tell the held puzzles of the
tuning half (file_answer_lists --half tune) from themselves with across and
down exchanged.
"""
import collections
import math
import re

REF = re.compile(r"\b(\d{1,2})[\s,-]*(across|acr?|down|dn)\b", re.IGNORECASE)
SEE = re.compile(r"\W*see\s+(\d{1,2})\b(?:\s*(across|acr?|down|dn)\b)?", re.IGNORECASE)
#: A number alone: not money, a decimal, a time, a share or "20th".
BARE = re.compile(r"(?<![\d.,£$])\b(\d{1,2})\b(?![\d%.:]|\s*(?:st|nd|rd|th)\b)")
WORD = re.compile(r"[a-z]{3,}")
COMMON = set("the and for with from his her that this has have are was not one out who may but its can get got all "
             "into some about off put they them our your you".split())

#: Per reference: the light is not there; its number is given with a
#: direction and both lights have it, or only the one; it is the clue's own
#: light; one of the two answers has its letters (four or more) in the other,
#: or is in it whole; clues of one say the other's name; how alike the two's
#: clues are; and for "See 5", that 5 is another "See", or itself, or that the two
#: run on into a phrase held as an answer.
WEIGHTS = {"lacks": -1.66, "both": 1.33, "only": -0.51, "self": -1.02, "letters": 1.79, "inside": 1.27, "said": 4.64,
           "alike": 3.54, "see_see": -1.5, "see_self": -0.75, "phrase": 3.72}


def _words(clue):
    return [w for w in WORD.findall(clue.lower()) if w not in COMMON]


class Said:
    """What held puzzles' clues say of each answer. `pairs` are (ANSWER, clue)."""

    def __init__(self, pairs):
        self.clues = collections.defaultdict(list)
        often = collections.Counter()
        for answer, clue in pairs:
            self.clues[answer].append(clue)
            often.update(set(_words(clue)))
        n = sum(map(len, self.clues.values()))
        self.rare = {w: math.log(n / k) for w, k in often.items()}
        self.top = math.log(n + 1)

    def held(self, answer, clue):
        """The clues held for an answer, this one left out."""
        texts = list(self.clues.get(answer, ()))
        if clue in texts:
            texts.remove(clue)
        return texts

    def says(self, answer, clue, word):
        """How telling it is (0 to 1) that a held clue to `answer` says `word`."""
        word = word.lower()
        if not any(word in _words(t) for t in self.held(answer, clue)):
            return 0.0
        return min(1.0, max(0.0, self.rare[word] / self.top * 2 - 0.8))

    def vector(self, answer, clue):
        """{word: weight} of what is said of an answer, its own clue included."""
        tally = collections.Counter(w for t in self.held(answer, clue) for w in set(_words(t)))
        out = {w: (1 + math.log(k)) * self.rare.get(w, self.top) for w, k in tally.items()}
        for w in set(_words(clue)):
            out[w] = out.get(w, 0) + self.rare.get(w, self.top)
        return out


def _alike(a, b):
    dot = sum(x * b[w] for w, x in a.items() if w in b)
    return dot / math.sqrt(sum(x * x for x in a.values()) * sum(x * x for x in b.values())) if dot else 0.0


def _way(word):
    return None if not word else "across" if word[0] in "aA" else "down"


def refs(clues, top):
    """[(index of the clue, number, direction or None, whether it is a "See")];
    `top` is the highest number a light has."""
    out = []
    for k, clue in enumerate(clues):
        m = SEE.match(clue)
        if m:
            out.append((k, int(m.group(1)), _way(m.group(2)), True))
            continue
        # "1 across" is as often wordplay as a light: "Crazy type of fellow, 1 ac".
        out += [(k, int(n), _way(d), False) for n, d in REF.findall(clue) if int(n) > 1]
        out += [(k, int(n), None, False) for n in BARE.findall(REF.sub(" ", clue)) if 1 < int(n) <= top]
    return out


class Puzzle:
    """One puzzle's answers and clues, to score fills of."""

    def __init__(self, words, clues, top, said):
        self.words, self.clues, self.said = words, clues, said
        self.refs = refs(clues, top)
        self.memo = {}

    def vector(self, j):
        if j not in self.memo:
            self.memo[j] = self.said.vector(self.words[j], self.clues[j])
        return self.memo[j]

    def named(self, k, j):
        """What clue k naming answer j has going for it."""
        if (k, j) not in self.memo:
            a, b = self.words[k], self.words[j]
            short, long = sorted((a, b), key=len)
            self.memo[k, j] = {
                "letters": len(short) > 3 and not collections.Counter(short) - collections.Counter(long),
                "inside": len(short) > 2 and (short in long or short[::-1] in long),
                "said": max(self.said.says(a, self.clues[k], b), self.said.says(b, self.clues[j], a)),
                "alike": _alike(self.vector(k), self.vector(j))}
        return self.memo[k, j]

    def features(self, fill):
        out = collections.Counter()
        for k, n, way, see in self.refs:
            here = [fill[n, w] for w in ("across", "down") if (n, w) in fill and way in (None, w)]
            if not here:
                out["lacks"] += 1
            elif see:
                out["see_self"] += here == [k]
                out["see_see"] += all(SEE.match(self.clues[j]) for j in here)
                out["phrase"] += any(self.words[j] + self.words[k] in self.said.clues for j in here)
            else:
                if way:
                    out["both" if (n, "across") in fill and (n, "down") in fill else "only"] += 1
                others = [j for j in here if j != k]
                out["self"] += not others
                if others:
                    out.update(max((self.named(k, j) for j in others), key=lambda f: sum(map(float, f.values()))))
        return out

    def score(self, fill):
        return sum(WEIGHTS[f] * x for f, x in self.features(fill).items())


def margin(puzzle, fills):
    """(index of the fill the references fit best, its lead over the next)."""
    scores = [puzzle.score(f) for f in fills]
    best = max(range(len(fills)), key=scores.__getitem__)
    return best, scores[best] - max((s for i, s in enumerate(scores) if i != best), default=-math.inf)
