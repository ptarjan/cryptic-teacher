"""The sums of a puzzle whose clues are sums on its answers (`sums`, docs/PUZZLE_FORMAT.md), worked out exactly.

`sums.in` "letters" (Listeners 240, 287, 408): a word is a number in the scale of 26, A=1 ... Y=25 and Z=0. An equation holds
`?`, the light's answer; words in capitals; other lights, `5D`; whole numbers; + - * / ^ and !, root(n, x) and rev(x), the
letters backwards. solve() tries every word of the lexicon for `@` and every whole number for `n` (tools/search_sums.py).

`sums.in` "squares" (Listener 4023): a clue is the product of the numbers in its light's squares, A ten and B eleven.

`sums.in` "product" (Listener 861): a clue is the product of the values of its answer's letters, A=1 ... Z=26.

`sums.in` "total" (Listeners 1207, 1068, 1119, 1171, 1317): the same, added up. 1207 prints each row's and column's totals at its end,
the others a list of clues ("66." for UPON), which on 1317 name no light (`looseClues`): loose_faults() works out each answer there.
1236 prints its totals in letters, one a figure, and "a problem in multiplication (the letters represent numbers)" in the same letters.
Solved, `sums.key` is the ten that stand for 0 to 9, `?` for a figure it has no letter for: found_key() works it out from the answers
and the multiplication, and coded_faults() proves every total and the multiplication by it.

`sums.in` "order" (Listener 660): a clue gives each letter of its answer its place among them all in the order of the alphabet,
equal letters from left to right: NAPOLEON is 4-1-8-6-3-2-7-5.

`sums.in` "code" (Listener 2878): a clue is a sum in base 16 whose digits are letters, as its answer's are. `sums.key` is the code,
the sixteen letters that stand for 0 to F, in that order.

A hint of any is `sum([the clue's words], "the equation")`, and faults() proves it. The answers of the last two are proved with no
hint as well: page_faults() works out each clue."""
import re
from fractions import Fraction
from itertools import permutations
from math import isqrt, prod

import az_letters
import groups
from wordplay_check import _lexicon_words as lexicon_words

KEY = "sums"
#: What the preamble's `words` have to say for each kind.
SAID = {"letters": re.compile(r"(?i)\bA\s*=\s*1\b.*\bZ\s*=\s*0\b.*\bscale of (?:xxvi|26|twenty-six)\b", re.DOTALL),
        "squares": re.compile(r"(?i)\bclues give the product of the entries\b"),
        "product": re.compile(r"(?i)\bclue is the product of the (?:numerical )?values? of (?:its|the) letters\b.*\bA\s*=\s*1\b.*\bZ\s*=\s*26\b",
                              re.DOTALL),
        "total": re.compile(r"(?i)(?:\bare the numerical totals of the letters in each word\b"
                            r"|\beach word is clued by a number, which is the sum of the positional numbers of its letters in the alphabet\b"
                            r"|\bthe number for each word being the sum of the positional numbers of its letters in the alphabet\b"
                            r"|\bthe resulting number represents the sum of the positional numbers of its letters\b"
                            r"|\blights have been clued by summation\b)"
                            r".*\bA\s*=?\s*1\b.*\bZ\s*=?\s*26\b", re.DOTALL),
        "order": re.compile(r"(?i)\beach letter in a word is given a number representing its relative position in the alphabet\b"),
        "code": re.compile(r"(?i)\bnumbers, all in base 16, have been encoded, each letter always representing the same hexadecimal digit\b")}
#: The kinds whose clue is made of the values of its answer's letters, A=1 ... Z=26: the sign between them, how it is said, the sum.
OF_LETTERS = {"product": ("*", "multiplied", "multiply to", prod), "total": ("+", "added", "add to", sum)}
#: The kinds whose hint is no more than the clue, "=" and the answer, which the clue alone proves: _wrong().
OF_CLUE = ("order", "code")
FIGURES = {**{str(n): n for n in range(10)}, "A": 10, "B": 11}
#: The most values of `n`, and of an equation with `?` in it twice, that are tried.
MOST_N, MOST_TRIED = 400, 26 ** 4

_UNITS = "nought one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
_TENS = {w: 10 * n for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)}
_ORDINALS = {"third": 3, "fourth": 4, "fifth": 5, "sixth": 6, "seventh": 7, "eighth": 8, "ninth": 9, "tenth": 10, "eleventh": 11, "twelfth": 12,
             "twentieth": 20, "hundredth": 100}
_OTHERS = {"zero": 0, "a": 1, "an": 1, "half": 2, "twice": 2, "double": 2, "pair": 2, "square": 2, "thrice": 3, "treble": 3, "triple": 3, "cube": 3,
           "quarter": 4, "dozen": 12, "score": 20, "hundred": 100, "gross": 144, "thousand": 1000}
_TOKEN = re.compile(r"\s*(?:(\d+)([AD])\b|(\d+)|(root|rev)\b|([A-Z]+)|([?@n()+\-*/^!=,]))")


class SumError(ValueError):
    """An equation that is not one, worded for whoever wrote it."""


def value(word):
    """The number a word is in the scale of 26: A=1 ... Y=25, Z=0."""
    out = 0
    for ch in word:
        out = out * 26 + (ord(ch) - 64) % 26
    return out


def spelt(number, length):
    """The word of `length` letters that is `number`, or None: it takes more, or is no whole number."""
    if not 0 <= number < 26 ** length or number != int(number):
        return None
    number, out = int(number), ""
    for _ in range(length):
        number, digit = divmod(number, 26)
        out = (chr(64 + digit) if digit else "Z") + out
    return out


def parse(text):
    """The tree of an equation or a sum: ("=", a, b), ("+", a, b) ..., ("int", 5), ("word", "AQDSP"), ("light", "5-down"), ("?",)."""
    tokens, at = [], 0
    while at < len(text.rstrip()):
        m = _TOKEN.match(text, at)
        if not m:
            raise SumError(f"{text[at:at + 12]!r} is no part of a sum: numbers, WORDS, lights (5D), ?, + - * / ^ !, root(n, x), rev(x)")
        light, way, number, name, word, sign = m.groups()
        tokens.append(("light", f"{light}-{'across' if way == 'A' else 'down'}") if light else ("int", int(number)) if number
                      else ("name", name) if name else ("word", word) if word else ("sign", sign))
        at = m.end()

    def peek():
        return tokens[0] if tokens else (None, None)

    def take(sign):
        if peek() != ("sign", sign):
            raise SumError(f"{text!r}: {sign!r} is missing" + (f" before {peek()[1]!r}" if tokens else " at the end"))
        tokens.pop(0)

    def binary(signs, below):
        left = below()
        while peek()[0] == "sign" and peek()[1] in signs:
            left = (tokens.pop(0)[1], left, below())
        return left

    def atom():
        kind, said = tokens.pop(0) if tokens else (None, None)
        if kind == "name":
            take("(")
            args = [total()]
            if said == "root":
                take(",")
                args.append(total())
            take(")")
            return (said, *args)
        if (kind, said) == ("sign", "("):
            inner = total()
            take(")")
            return inner
        if kind == "sign" and said in "?@n":
            return (said,)
        if kind in ("int", "word", "light"):
            return (kind, said)
        raise SumError(f"{text!r}: a number, a word or a light is missing" + (f" before {said!r}" if said else " at the end"))

    def power():
        base = atom()
        while peek() == ("sign", "!"):
            tokens.pop(0)
            base = ("!", base)
        if peek() == ("sign", "^"):
            tokens.pop(0)
            return ("^", base, power())
        return base

    def total():
        return binary("+-", lambda: binary("*/", power))
    tree = total()
    if peek() == ("sign", "="):
        tokens.pop(0)
        tree = ("=", tree, total())
    if tokens:
        raise SumError(f"{text!r}: {peek()[1]!r} is left over")
    return tree


def leaves(tree):
    """The atoms of a parsed sum, left to right."""
    return [tree] if tree[0] in ("int", "word", "light", "?", "@", "n") else [leaf for part in tree[1:] for leaf in leaves(part)]


def _root(n, x):
    """The whole number whose `n`th power is `x`."""
    if x != int(x) or x < 0 or n != int(n) or not 1 <= n <= 64:
        raise SumError(f"no whole root: root({n}, {x})")
    x, n = int(x), int(n)
    low, high = 0, 1 << (x.bit_length() // n + 1)
    if n == 2:
        low = high = isqrt(x)
    while low < high:
        mid = (low + high + 1) // 2
        low, high = (mid, high) if mid ** n <= x else (low, mid - 1)
    if low ** n != x:
        raise SumError(f"{x} is no whole number to the power {n}")
    return low


def work(tree, words, n=None):
    """The number a sum comes to, exactly. `words`: {"?", "@", or a light's id: its letters}; `n`: what `n` stands for."""
    kind = tree[0]
    if kind == "int":
        return tree[1]
    if kind == "word":
        return value(tree[1])
    if kind == "n":
        return n
    if kind in ("?", "@", "light"):
        name = tree[1] if kind == "light" else kind
        if not words.get(name):
            raise SumError(f"{name} has no answer yet")
        return value(words[name])
    if kind == "rev":
        inner = tree[1]
        if inner[0] not in ("word", "?", "@", "light"):
            raise SumError("rev() turns the letters of one word or light round")
        return value((inner[1] if inner[0] == "word" else words.get(inner[1] if inner[0] == "light" else inner[0]) or "")[::-1])
    if kind == "!":
        x = work(tree[1], words, n)
        if x != int(x) or not 0 <= x <= 100:
            raise SumError(f"no factorial: {x}!")
        return prod(range(1, int(x) + 1))
    a, b = (work(part, words, n) for part in tree[1:])
    if kind == "root":
        return _root(a, b)
    if kind == "^":
        if b != int(b) or not 0 <= b <= 200:
            raise SumError(f"no power: {a}^{b}")
        return a ** int(b)
    if kind == "/":
        if not b:
            raise SumError("a division by nought")
        out = Fraction(a) / Fraction(b)
        return int(out) if out.denominator == 1 else out
    return a + b if kind == "+" else a - b if kind == "-" else a * b


def true(tree, words, n=None):
    """Whether an equation holds."""
    try:
        return tree[0] == "=" and work(tree[1], words, n) == work(tree[2], words, n)
    except SumError:
        return False


def undo(tree, target, words, n):
    """[(number, whether it is the answer read backwards)]: what the one `?` of `tree` has to be for it to come to `target`."""
    kind = tree[0]
    if kind in ("?", "rev"):
        return [(target, kind == "rev")]
    if kind == "!":
        return [got for k in range(2, 40) if prod(range(1, k + 1)) == target for got in undo(tree[1], k, words, n)]
    left = ("?",) in leaves(tree[1])
    held, other = (tree[1], tree[2]) if left else (tree[2], tree[1])
    known = work(other, words, n)
    if kind == "+":
        back = [target - known]
    elif kind == "-":
        back = [target + known if left else known - target]
    elif kind == "*":
        back = [Fraction(target) / known] if known else []
    elif kind == "/":
        back = [target * known] if left else [Fraction(known) / target] if target else []
    elif kind == "root" and not left:
        back = [target ** int(known)]
    elif kind == "^" and left:
        back = [_root(known, target)]
    else:
        raise SumError("a power or a root of an unknown number: put ? where it can be worked out")
    return [got for x in back for got in undo(held, x, words, n)]


def _words_that_fit(get, listed, top):
    """The part of `listed` ([(value, word)] in order) whose answers `get(word)` lie from 0 to `top`: `get` only rises, or only falls."""
    ends = [get(listed[0][1]), get(listed[-1][1])]
    if None in ends:
        return listed
    rising = ends[0] <= ends[1]

    def first(past):
        low, high = 0, len(listed)
        while low < high:
            mid = (low + high) // 2
            got = get(listed[mid][1])
            if got is None:
                return None
            low, high = (low, mid) if past(got) else (mid + 1, high)
        return low
    cuts = [first((lambda x: x >= 0) if rising else (lambda x: x <= top)), first((lambda x: x > top) if rising else (lambda x: x < 0))]
    return listed if None in cuts else listed[cuts[0]:cuts[1]]


def solve(text, length, words=None, pattern=None, lexicon=None):
    """[(answer, the word for `@` or None, `n` or None)]: every word of `length` letters for `?` that makes the equation `text`
    true and fits `pattern` ("..R.."). `words`: {light's id: letters}."""
    tree, words = parse(text), dict(words or {})
    parts = leaves(tree)
    if tree[0] != "=" or ("?",) not in parts:
        raise SumError("a search needs an equation with ? in it, the light's answer")
    fits = re.compile(pattern.upper().replace("?", ".")) if pattern else None
    lexicon = sorted((value(w), w) for w in (lexicon if lexicon is not None else lexicon_words()) if len(w) > 1)
    left = ("?",) in leaves(tree[1])
    held, other = (tree[1], tree[2]) if left else (tree[2], tree[1])
    once, wild = parts.count(("?",)) == 1, parts.count(("@",))
    steady = once and wild == 1 and not re.search(r"rev|root|!", text)
    if not once:
        tried = [w for _, w in lexicon if len(w) == length] if 26 ** length > MOST_TRIED else [spelt(k, length) for k in range(26 ** length)]

    def numbers(word, n):
        said = {**words, "@": word}
        try:
            return undo(held, work(other, said, n), said, n)
        except SumError as err:
            if "no answer yet" in str(err):
                raise
            return []
    out = {}
    for n in range(1, MOST_N) if ("n",) in parts else [None]:
        listed = lexicon if wild else [(0, None)]
        if steady:
            listed = _words_that_fit(lambda w, n=n: next((x for x, _ in numbers(w, n)), None), listed, 26 ** length - 1)
        for _, word in listed:
            if once:
                got = [back[::-1] if turned else back for x, turned in numbers(word, n) if (back := spelt(x, length))]
            else:
                got = [w for w in tried if true(tree, {**words, "@": word, "?": w}, n)]
            out.update({(answer, word, n): None for answer in got if not fits or fits.fullmatch(answer)})
    return list(out)


def said_numbers(clue):
    """The whole numbers a clue names: in figures, in words, as a part ("one-sixth", "a quarter") or a power ("the tenth root")."""
    out, run = {int(n.replace(",", "")) for n in re.findall(r"\d[\d,]*", clue)}, None
    for word in re.findall(r"[a-z]+", clue.lower()):
        base = word[:-1] if word.endswith("s") and word[:-1] in _ORDINALS else word
        n = _UNITS.index(word) if word in _UNITS else _TENS.get(word, _ORDINALS.get(base, _OTHERS.get(word)))
        if n is None:
            run = None if word != "and" else run
            continue
        out.add(n)
        if run and (run % 10 == 0 and 0 < n < 10 or run % 100 == 0 and n < 100):    # twenty-six; two hundred and six
            n += run
        elif run and n in (100, 1000):
            n *= run
        out.add(n)
        run = n
    return out


def places(word):
    """The place of each letter of `word` among them all in the order of the alphabet, equal ones from left to right."""
    order = sorted(range(len(word)), key=lambda i: (word[i], i))
    return [order.index(i) + 1 for i in range(len(word))]


def decoded(word, key):
    """The number a word of a "code" puzzle is, or a SumError where the key has not all its letters."""
    if strange := [ch for ch in word if ch not in key]:
        raise SumError(f"{word}: {strange[0]} stands for no digit")
    return int("".join(f"{key.index(ch):X}" for ch in word), 16)


def coded_sum(clue):
    """The clue of a "code" puzzle in the signs parse() knows."""
    return re.sub(r"\s+", " ", re.sub("[\u2010-\u2015\u2212]", "-", clue).replace("\u00d7", "*")).strip()


def _wrong(said, clue, answer):
    """Why an answer of an OF_CLUE puzzle is not what its clue says, or None."""
    if said["in"] == "order":
        made = "-".join(map(str, places(answer)))
        return None if made == clue.strip() else f"the letters of {answer} go {made}, never {clue}"

    def numbers(tree):
        if tree[0] == "word":
            return ("int", decoded(tree[1], said["key"]))
        return tree if tree[0] == "int" else (tree[0], *map(numbers, tree[1:]))
    try:
        tree = parse(coded_sum(clue))
        if any(leaf[0] != "word" for leaf in leaves(tree)):
            raise SumError(f"{clue!r} is a sum of coded numbers alone")
        made, held = work(numbers(tree), {}), decoded(answer, said["key"])
    except SumError as err:
        return str(err)
    return None if made == held else f"{clue} comes to {f'{made:X}' if made == int(made) and made >= 0 else made} in base 16, {answer} is {held:X}"


def clue_reading(puzzle, clue, answer):
    """The equation of a hint of an OF_CLUE puzzle: the clue and the answer."""
    return f"{coded_sum(clue) if puzzle[KEY]['in'] == 'code' else clue.strip()} = {az_letters.letters(answer)}"


def answers(puzzle):
    return {groups.entry_id(e): az_letters.letters(e["solution"]) for e in puzzle["entries"] if e.get("solution")}


#: A multiplication printed in the letters that the totals are (Listener 1236), its rows parted by strokes.
PROBLEM = re.compile(r"\ba problem in multiplication \(the letters represent numbers\)\.?\s*((?:[A-Z] )*[A-Z](?: ?/ ?(?:[A-Z] ?)*[A-Z])+)(?![A-Za-z])")
#: A clue that is such a total, and the down light that is the same word.
CODED = re.compile(r"=\s*([A-Z]{2,3})(?:\s*=\s*\d+D)?")


def problem(puzzle):
    """The rows of the multiplication a page prints in letters, [] for none: the two numbers, what each figure of the second makes
    from its last on, and the product."""
    said = PROBLEM.search(" ".join(str(puzzle.get("preamble") or "").split()))
    return [row.replace(" ", "") for row in said[1].split("/")] if said else []


def coded(puzzle):
    """[(the total's letters, the answer's or "")] of a page whose every clue is a total in the letters of its multiplication, else []."""
    if (puzzle.get(KEY) or {}).get("in") != "total" or not problem(puzzle):
        return []
    found = [(CODED.fullmatch(((item.get("clue") or {}).get("text") or "").strip()), az_letters.letters(item.get("solution") or ""))
             for item in puzzle.get("offGrid") or ()]
    return [(m[1], word) for m, word in found] if all(m for m, _ in found) else []


def multiplies(rows, figures):
    """Whether the multiplication `rows` is true where each letter is its figure in `figures`, and none begins with nought."""
    if any(figures[row[0]] == 0 for row in rows):
        return False
    top, by, *parts, made = (int("".join(str(figures[ch]) for ch in row)) for row in rows)
    return parts == [top * int(ch) for ch in reversed(str(by))] and made == top * by


def found_key(puzzle):
    """(the `key` of a coded() page, None), or (None, why): the totals of its answers give their letters, and the multiplication the rest."""
    figures, rows = {}, problem(puzzle)
    for clue, answer in coded(puzzle):
        made = str(total(answer))
        if len(made) != len(clue):
            return None, f"the letters of {answer or 'no answer'} come to {made}, and its clue is {clue}"
        for ch, n in zip(clue, map(int, made)):
            if figures.setdefault(ch, n) != n:
                return None, f"{ch} is {figures[ch]} in one total and {n} in {clue}, the {made} of {answer}"
    if len(set(figures.values())) != len(figures):
        return None, f"two letters stand for one figure: {figures}"
    rest, free = sorted(set("".join(rows)) - set(figures)), sorted(set(range(10)) - set(figures.values()))
    ways = [way for more in permutations(free, len(rest)) if multiplies(rows, way := {**figures, **dict(zip(rest, more))})]
    if len(ways) != 1:
        return None, f"the page's multiplication is true in {len(ways)} ways with {figures}"
    return "".join(next((ch for ch, n in ways[0].items() if n == k), "?") for k in range(10)), None


def coded_faults(puzzle):
    """What is wrong with the key of a coded() page: filed before its answers, one that is not ten different letters or `?`, a total or
    the multiplication that is not true by it."""
    lines, key = coded(puzzle), puzzle[KEY].get("key")
    if not all(answer for _, answer in lines):
        return [f"{KEY}: `key` is for the solver to find, and the page has no answers yet"] if key else []
    used = [ch for ch in str(key) if ch != "?"]
    if not re.fullmatch(r"[A-Z?]{10}", str(key)) or len(set(used)) != len(used):
        return [f"{KEY}: its `key` is ten letters, all different, for 0 to 9, `?` for a figure with none, never {key!r}"]
    if lost := sorted(set("".join([*problem(puzzle), *(clue for clue, _ in lines)])) - set(used)):
        return [f"{KEY}: `key` has no figure for {', '.join(lost)}"]
    return [f"{KEY}: the letters of {answer} come to {total(answer)}, and its clue {clue} is {made} by `key`"
            for clue, answer in lines if total(answer) != (made := int("".join(str(key.index(ch)) for ch in clue)))] + (
        [] if multiplies(problem(puzzle), {ch: key.index(ch) for ch in used}) else [f"{KEY}: the page's multiplication is not true by `key`"])


def figured(puzzle, clue):
    """The total a clue prints: in figures as it stands, and in letters by the page's `key`."""
    said, key = CODED.fullmatch(clue.strip()), (puzzle.get(KEY) or {}).get("key") or ""
    if puzzle[KEY]["in"] != "total" or not said or not coded(puzzle) or set(said[1]) - set(key):
        return clue
    return "".join(str(key.index(ch)) for ch in said[1])


def total(word):
    """The values of a word's letters added up, A=1 ... Z=26."""
    return sum(value(ch) or 26 for ch in word)


#: What a preamble says of a list whose answers, not its clues, are in the order of the alphabet (Listener 1317).
ALPHABETICAL = re.compile(r"(?i)\blights have been clued in alphabetical order\b")


def _number(clue):
    """The total a clue line prints, in figures, or None: "66.", and "=1-25=34;", spaced or not, after the squares its word runs between (Listener 916, 997)."""
    said = re.fullmatch(r"(?:=\s*(?:\d+-\d+\s*=\s*)?)?(\d+)\s*[.;]?", clue.replace(",", "").strip())
    return int(said[1]) if said else None


def loose_faults(puzzle):
    """What is wrong with the answers of a "total" page whose clues name no light: each comes to its clue, and they stand in the order of
    the alphabet where the preamble says so."""
    lines = [((item.get("clue") or {}).get("text") or "", az_letters.letters(item["solution"]))
             for item in puzzle.get("offGrid") or () if item.get("solution")]
    out = [f"{KEY}: the letters of {answer} come to {total(answer)}, and its clue is {clue}" for clue, answer in lines
           if _number(clue) not in (None, total(answer))]
    if ALPHABETICAL.search(" ".join(str(puzzle.get("preamble") or "").split())):
        out += [f"{KEY}: {after} stands after {before}, and the clues are in the order of the alphabet"
                for (_, before), (_, after) in zip(lines, lines[1:]) if after < before]
    return out


def page_faults(puzzle):
    """What is wrong with the puzzle's `sums`: `words` are the preamble's, and say what the kind needs."""
    if KEY not in puzzle:
        return []
    said, plain = puzzle[KEY], lambda text: " ".join(str(text or "").split())
    if said.get("in") not in SAID:
        return [f"{KEY}: `in` is {' or '.join(SAID)}, never {said.get('in')!r}"]
    if not plain(said.get("words")) or plain(said["words"]) not in plain(puzzle.get("preamble")):
        return [f"{KEY}: its `words` are not the preamble's"]
    out = [] if SAID[said["in"]].search(plain(said["words"])) else [f"{KEY}: its `words` do not say that the clues are sums in {said['in']}"]
    if puzzle.get("numeric"):
        out.append(f"{KEY} beside numeric: such a puzzle takes no hints")
    if said["in"] == "total":
        out += loose_faults(puzzle)
    if coded(puzzle):
        return out + coded_faults(puzzle)
    if said["in"] not in OF_CLUE:
        return out + ([f"{KEY}: `key` is the code of a puzzle in code"] if "key" in said else [])
    held = answers(puzzle)
    if said["in"] == "code" and (held or "key" in said) and not re.fullmatch(r"(?:([A-Z])(?!.*\1)){16}", str(said.get("key"))):
        return out + [f"{KEY}: its `key` is sixteen letters, all different, for 0 to F, never {said.get('key')!r}"]
    return out + [f"{eid}: {why}" for e in puzzle["entries"] if (eid := groups.entry_id(e)) in held
                  and (why := _wrong(said, (e.get("clue") or {}).get("text") or "", held[eid]))]


def faults(puzzle, entry, tree):
    """What is wrong with a hint's `sum`, []: the equation is true of the filed answers, of this answer and no other near it, and
    every number, word and light in it is in the clue, or, a word the clue describes, in the note on it."""
    if isinstance(tree, dict) and tree.get("op") == "cryptic" and (puzzle.get(KEY) or {}).get("in") in ("squares", *OF_LETTERS, *OF_CLUE):
        return ["such a clue is worked out, and is no cryptic definition: sum([the clue], \"5 * 5 * 9 = 225\"), with `def` null"]
    if not isinstance(tree, dict) or tree.get("op") != "sum":
        return []
    if KEY not in puzzle:
        return ["sum() is only for a puzzle whose file has `sums`, words of its preamble that make its clues sums"]
    clue, answer, leaf = (entry.get("clue") or {}).get("text") or "", str(entry.get("solution") or ""), tree["parts"][0]
    if puzzle[KEY]["in"] in OF_CLUE:
        if (tree.get("reading") or "").strip() != (want := clue_reading(puzzle, clue, answer)):
            return [f"sum: it is the clue and the answer: {want}"]
        return [f"sum: not true: {why}" for why in [_wrong(puzzle[KEY], clue, az_letters.letters(answer))] if why]
    try:
        sum_ = parse(tree.get("reading") or "")
        if sum_[0] != "=":
            raise SumError("write an equation, with = in it")
        if puzzle[KEY]["in"] == "squares":
            return _squares_faults(sum_, clue, answer)
        if puzzle[KEY]["in"] in OF_LETTERS:
            return _letters_faults(puzzle[KEY]["in"], sum_, figured(puzzle, clue), az_letters.letters(answer))
        words = {**answers(puzzle), "?": az_letters.letters(answer)}
        if ("?",) not in leaves(sum_):
            raise SumError("the equation has no ?, the answer of this light")
        if {("@",), ("n",)} & set(leaves(sum_)):
            raise SumError("@ and n are for the search: write the word or the number found")
        if work(sum_[1], words) != work(sum_[2], words):
            raise SumError(f"not true: the left side is {work(sum_[1], words)}, the right side {work(sum_[2], words)}")
    except SumError as err:
        return [f"sum: {err}"]
    at, out = value(words["?"]), []
    near = [spelt(at + k, len(words["?"])) for k in range(-60, 61) if k and at + k >= 0]
    if any(w and true(sum_, {**words, "?": w}) for w in near):
        out.append("sum: another answer makes the equation true as well, so it does not give this one")
    printed, note = clue.upper(), leaf.get("note") or ""
    numbers = said_numbers(clue)
    for kind, *said in leaves(sum_):
        if kind == "int" and said[0] not in numbers:
            out.append(f"sum: {said[0]} is no number the clue names")
        elif kind == "word" and not re.search(rf"(?<![A-Z]){said[0]}(?![A-Z])", printed) and not re.search(rf"\b{said[0]}\b", note):
            out.append(f"sum: {said[0]} is not printed in the clue, so its note says which words mean it, in capitals")
        elif kind == "light" and not re.search(rf"(?i)(?<!\d){said[0].split('-')[0]}\s*(?:{said[0].split('-')[1][0]}\b|{said[0].split('-')[1]})", clue):
            out.append(f"sum: {said[0]} is no light the clue names")
    return out


def _squares_faults(sum_, clue, answer):
    """The same where the clue is the product of the light's squares: its factors are those squares, in their order."""
    factors, held = leaves(sum_[1]), [FIGURES[ch] for ch in answer if ch in FIGURES]
    if [f[1] for f in factors if f[0] == "int"] != held or len(held) != len(answer) or prod(held) != work(sum_[1], {}):
        return [f"sum: the left side is the numbers in the light's squares multiplied, in order: {squares_reading(clue, answer).split(' = ')[0]}"]
    if sum_[2] != ("int", int(clue)) if clue.isdigit() else True:
        return ["sum: the right side is the number the clue prints"]
    return [] if prod(held) == int(clue) else [f"sum: not true: the squares multiply to {prod(held)}, the clue is {clue}"]


def squares_reading(clue, answer):
    """The equation of a light of a "squares" puzzle, true or not."""
    return " * ".join(str(FIGURES[ch]) for ch in answer) + f" = {clue}"


def _letters_faults(kind, sum_, clue, answer):
    """faults() of a clue that is the product, or the total, of its answer's letter values."""
    sign, done, comes, made = OF_LETTERS[kind]
    parts, values = leaves(sum_[1]), [value(ch) or 26 for ch in answer]
    if [f[1] for f in parts if f[0] == "int"] != values or len(parts) != len(values) or made(values) != work(sum_[1], {}):
        return [f"sum: the left side is the values of the answer's letters {done}, in order: {f' {sign} '.join(map(str, values))}"]
    number = _number(clue)
    if number is None or sum_[2] != ("int", number):
        return ["sum: the right side is the number the clue prints"]
    return [] if made(values) == number else [f"sum: not true: the letters of {answer} {comes} {made(values)}, never {clue}"]


def product_reading(clue, answer):
    """The equation of a hint whose clue is the product of its answer's letter values."""
    return " * ".join(str(value(ch) or 26) for ch in az_letters.letters(answer)) + f" = {clue.replace(',', '')}"


def told(puzzle):
    """What a run is told of the form: in the hint view, and with the tool in the solver's packet."""
    if puzzle[KEY]["in"] == "squares":
        return ('each clue is the product of the numbers in its light\'s squares, A ten and B eleven. Its `wp` is sum([4356], "11 * 11 * 9 * 2 * 2 = 4356"), '
                "the squares in order, and `def` is null: never cd(). The note says how the clue is read; the walkthrough, how the factors and the "
                "crossings settle which square holds what")
    if puzzle[KEY]["in"] == "product":
        return ('each clue is the product of the values of its answer\'s letters, A=1 to Z=26. Its `wp` is sum([345,600], "8 * 5 * 16 * 1 * 20 * 9 * 3 = '
                '345600"), the letters in order, and `def` is null: never cd(). The note says how the clue is read; the walkthrough, how the factors '
                "of the number and the crossings settle the word")
    if coded(puzzle):
        key = puzzle[KEY].get("key")
        return ("each clue is the total of the values of its answer's letters, A=1 to Z=26, in letters that each stand for one figure, as in "
                "the preamble's multiplication" + (f": 0 to 9 are {key}, `?` a figure with no letter" if key else "")
                + '. Its `wp` is sum([the whole clue], "3 + 1 + 20 = 24"), the letters of the answer in order and the total in figures, and '
                "`def` is null: never cd(). The note says what the clue's letters stand for; the walkthrough, how the total and the "
                "crossings settle the word")
    if puzzle[KEY]["in"] == "total":
        return ('each clue is the total of the values of its answer\'s letters, A=1 to Z=26. Its `wp` is '
                'sum([24], "3 + 1 + 20 = 24"), the letters in order, and `def` is null: never cd(). The note says how the clue is read; the '
                "walkthrough, how the total and the crossings settle the word")
    if puzzle[KEY]["in"] == "order":
        return ('each clue gives every letter of its answer its place among them all in the order of the alphabet, equal letters from left '
                'to right: 4-1-8-6-3-2-7-5 is NAPOLEON. Its `wp` is sum([4-1-8-6-3-2-7-5], "4-1-8-6-3-2-7-5 = NAPOLEON"), the clue and the '
                "answer, and `def` is null: never cd(). The note says how the clue is read; the walkthrough, how the order and the crossings "
                "settle the word")
    if puzzle[KEY]["in"] == "code":
        key = puzzle[KEY].get("key")
        return ("each clue is a sum in base 16 whose digits are letters, one letter a digit all through"
                + (f": 0 to F are {key}" if key else "") + '. Its `wp` is sum([the whole clue], "ON + US = AB"), the clue and the answer, '
                "with - and * for its signs, and `def` is null: never cd(). The note works the sum in figures; the walkthrough, how it and "
                "the crossings settle the light")
    return ("a word is a number in the scale of 26, A=1 ... Y=25 and Z=0, and many clues are sums on such words. The `wp` of one is "
            'sum([the clue\'s words, all of them], "5 * (? + 14) = AQDSP"): ? is this answer, 5D another light\'s, a WORD one the clue prints or '
            "that some of its words mean, which the note then names in capitals; + - * / ^ !, root(n, x) and rev(x). `def` is null, or the words "
            "that define the answer. The check works it out and refuses a number the clue does not name. Never cd() for a sum. Do no sums "
            "yourself: tools/search_sums.py does them and searches the word list")
