"""Whether a clue reads like an across clue or a down one, by its wordplay.

Letters "rising" or "up" run backwards in a down light, letters "back" or
"returning" in an across; "A on B" is A then B in a down and B then A in an
across. The words alone say little ("give up" is in either), so they count by
what they do to the answer. `gives` is what clue words stand for, from held
puzzles' annotations ({"prime minister": {"PM"}}): a reversal's word beside
words whose letters are in the answer backwards is a reversal, and "on" is a
charade's where what stands either side of it is in the answer, in an order.

score() adds up every clue's log odds of being a down. One clue is seldom
sure; thirty can be. WEIGHTS (tools/data/clue_direction.json) are the 400 most
telling of a logistic regression's, fitted on the clues of the tuning half
(file_answer_lists --half tune), each with a `gives` its own puzzle is not in.
A weight's key is the kind, the clue's word, and what it was seen to do:
  R  a reversal's word: the longest run, of those beside it, that is in the
     answer backwards ("F": the whole answer)
  Q  the same of the longest anywhere in the clue, and "f" where a longer
     one beside the word is in the answer forwards, else "r"
  C  a charade's word: LR or RL, what is left of it coming first or last in
     the answer, and how many letters the two make
Not every paper is strict about it: the Telegraph's 2005-06 acrosses print
"up" for a reversal, so file_answer_lists asks this only of its WORDED.
"""
import collections
import functools
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data" / "clue_direction.json"
TOKEN = re.compile(r"[a-z]+(?:'[a-z]+)?|\d+")
#: The most clue words a run of letters comes from, and a wordplay word has.
SPAN, WORDS = 4, 3


@functools.cache
def weights():
    return json.loads(DATA.read_text(encoding="utf-8"))


@functools.cache
def phrases(kind):
    """The clue words `kind`'s weights are for ("R" or "C")."""
    return frozenset(k.split(":")[1] for k in weights() if k[0] in ("RQ" if kind == "R" else kind))


def tokens(clue):
    return TOKEN.findall(clue.lower().replace("’", "'"))


def blocks(wordplay):
    """(clue words, LETTERS) for each block of an annotation's `wordplay`."""
    if isinstance(wordplay, dict):
        letters = re.sub("[^A-Z]", "", (wordplay.get("gives") or "").upper())
        words = tokens(wordplay.get("words") or "")
        if letters and 0 < len(words) <= SPAN:
            yield " ".join(words), letters
        wordplay = wordplay.values()
    for part in wordplay:
        if isinstance(part, (dict, list)):
            yield from blocks(part)


def table(wordplays):
    """`gives` of some annotations."""
    out = collections.defaultdict(set)
    for w in wordplays:
        for words, letters in blocks(w):
            out[words].add(letters)
    return dict(out)


def features(clue, answer, gives, reversals=None, charades=None):
    """The weights' keys that hold of a clue and its answer."""
    reversals = phrases("R") if reversals is None else reversals
    charades = phrases("C") if charades is None else charades
    w = tokens(clue)
    n, turned = len(w), answer[::-1]
    spans = {}                  # (i, j): longest backwards, longest forwards, all forwards
    for i in range(n):
        for j in range(i + 1, min(n, i + SPAN) + 1):
            stand = gives.get(" ".join(w[i:j]), ())
            fore = [x for x in stand if x in answer]
            itself = re.sub("[^a-z]", "", "".join(w[i:j])).upper()
            back = [x for x in stand if len(x) > 1] + ([itself] if len(itself) > 2 else [])
            back = max((len(x) for x in back if x in turned and x != x[::-1]), default=0)
            if stand or back:
                spans[i, j] = back, max(map(len, fore), default=0), fore
    most = max((s[0] for s in spans.values()), default=0)
    out = set()
    for a in range(n):
        for b in range(a + 1, min(n, a + WORDS) + 1):
            word = " ".join(w[a:b])
            if word in reversals:
                beside = [s for (i, j), s in spans.items() if (j <= a and a - j <= 1) or (i >= b and i - b <= 1)]
                back = min(5, max((s[0] for s in beside), default=0))
                fore = max((s[1] for s in beside), default=0)
                out.add(f"R:{word}:{'F' if most >= len(answer) - 1 else back}")
                out.add(f"Q:{word}:{min(most, 5)}{'f' if fore > back else 'r'}")
            if word in charades:
                pairs = [(x, y) for (i, j), l in spans.items() if j == a for (p, q), r in spans.items() if p == b
                         for x in l[2] for y in r[2]]
                lr = max((len(x + y) for x, y in pairs if x + y in answer), default=0)
                rl = max((len(x + y) for x, y in pairs if y + x in answer), default=0)
                if lr != rl:
                    out.add(f"C:{word}:{'LR' if lr > rl else 'RL'}:{min(5, max(lr, rl))}")
    return out


def down(clue, answer, gives):
    """The log odds that the clue is a down."""
    return sum(weights().get(f, 0.0) for f in features(clue, answer, gives))


def score(fill, odds):
    """The log likelihood, but for a constant, of the directions `fill` gives
    the clues, `odds` their down()s in order."""
    return sum(odds[j] for (_, way), j in fill.items() if way == "down")
