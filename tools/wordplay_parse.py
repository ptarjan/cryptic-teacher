"""The wordplay expression read and written: parse() and the slips it mends, where each piece sits in the clue
(find_at, locate), and render() back to the line the model writes.

Split off tools/wordplay.py unchanged, whose docstring holds the grammar and which imports every name back. Nothing
here imports it. A test that patches a name moved here patches it here: the functions beside it look it up in this module.
"""
import html
import re

import az_letters

# Expression name -> stored op.
OPS = {"ana": "anagram", "rev": "reversal", "ins": "container", "del": "deletion",
       "hid": "hidden", "sound": "homophone", "spoon": "spoonerism",
       "sub": "substitution", "cyc": "cycling", "move": "move", "cd": "cryptic", "pal": "palindrome",
       "rebus": "rebus", "comp": "composite", "reverse": "reverse", "phrase": "phrase", "sum": "sum",
       "first": "first", "last": "last", "middle": "middle", "outer": "outer",
       "alt": "alternate", "regular": "regular", "nth": "nth", "rep": "repeat"}
NAMES = {v: k for k, v in OPS.items()}
# The fewest parts the written form takes where a stored tree may carry fewer: a spoonerism
# filed as one leaf with `soundsLike` (HAD MATTER), a substitution of the centre (sub(x, NEW)).
_STORED_SHORT = {"spoonerism": 2, "substitution": 3}
SELECT = ("first", "last", "middle", "outer", "alternate", "regular", "nth")
# A selection over a list takes at most this many words (the middle letter of each of the 10 words
# of "it's not about odd man Charlie and the Chocolate Factory's", TOO DARN HOT).
SELECT_MAX = 12
# How many parts each op takes: (fewest, most).
# ana() takes one argument; a charade written there becomes its parts (_fodder_parts).
ARITY = {"anagram": (1, 1), "reversal": (1, 1), "container": (2, 2), "deletion": (2, 9),
         "hidden": (1, 1), "homophone": (2, 2), "spoonerism": (1, 3),
         "substitution": (2, 3), "cycling": (1, 1), "move": (2, 2), "cryptic": (1, 9), "palindrome": (0, 1),
         "rebus": (2, 2), "composite": (2, 2), "reverse": (2, 2), "phrase": (2, 2), "sum": (2, 2), "repeat": (1, 1),
         **{s: (1, SELECT_MAX) for s in SELECT}}  # a selection over a list: several parts, each giving its pick


class WordplayError(ValueError):
    """A parse or evaluation failure, worded for the model to act on."""


#: A-Z, accents folded (É is E), everything else dropped: az_letters owns it.
letters = az_letters.letters


def parts_of(node):
    """An op's parts. A file stores no empty list (puzzle_schema.prune: an
    absent key means empty), so `pal()` over the answer alone is stored with
    no `parts` key and every reader goes through here."""
    return node.get("parts") or []


# ---------- parse ----------

_ARITY_HINT = {
    "anagram": lambda n, w: ": the fodder is ONE argument, pieces joined with +: ana<ind>([a] + [b])" if n > 1 else "",
    "hidden": lambda n, w: ": the hidden word's host is ONE leaf of the clue words it runs across, as the clue "
                           "prints them: hid<ind>([bistro theoretically])" if n > 1 else "",
    "homophone": lambda n, w: ": x is ONE leaf with the word said aloud, then the letters entered: "
                              "sound<ind>([clue words]HEARD, SPELT)" if n == 1 else "",
    "deletion": lambda n, w: ": name what is dropped as a second argument: del<almost>([satisfy]FILL, L), "
                             "or del<headless>([word]WORD, W)" if n == 1 else "",
}


class _Parser:
    def __init__(self, text):
        self.s = text
        self.i = 0

    def fail(self, msg):
        raise WordplayError(f"wordplay {self.s!r}: {msg} at column {self.i} "
                            f"(…{self.s[self.i:self.i + 15]!r})")

    def ws(self):
        while self.i < len(self.s) and self.s[self.i].isspace():
            self.i += 1

    def peek(self):
        self.ws()
        return self.s[self.i] if self.i < len(self.s) else ""

    def take(self, ch):
        if self.peek() != ch:
            self.fail(f"expected {ch!r}")
        self.i += 1

    def until(self, close):
        j = self.s.find(close, self.i)
        if j < 0:
            self.fail(f"no closing {close!r}")
        out, self.i = self.s[self.i:j], j + 1
        return out

    def indicators(self):
        out = []
        while self.peek() == "<":
            self.i += 1
            text = self.until(">").strip()
            if not text:
                self.fail("empty <indicator>")
            out.append({"text": text})
        return out

    def expr(self):
        parts, inds = [self.term()], []
        while self.peek() == "+":
            self.i += 1
            inds += self.indicators()
            parts.append(self.term())
        if len(parts) == 1:
            if inds:
                self.fail("an indicator on a charade needs a '+'")
            return parts[0]
        node = {"op": "charade", "parts": parts}
        if inds:
            node["indicators"] = inds
        return node

    def term(self):
        c = self.peek()
        if c == "(":
            self.i += 1
            node = self.expr()
            self.take(")")
            return node
        if c == "[":
            self.i += 1
            words = self.until("]").strip()
            if not words:
                self.fail("empty [clue words]")
            leaf = {"words": words}
            # Letters may carry the answer's own spaces and apostrophes (SIT ON,
            # DAHLIA'S): they are no letters, so the leaf gives the bare run.
            m = _LEAF_LETTERS.match(self.s, self.i)
            if m:
                leaf["gives"] = _NOT_CAPITAL.sub("", m.group())
                self.i = m.end()
                # A redacted word's abbreviation or initial: [$$$$$$]KNIGHT=N (the word the run
                # hides, then what the wordplay takes of it)
                m = _LEAF_LETTERS.match(self.s, self.i + 1) if self.s[self.i:self.i + 1] == "=" else None
                if m and re.fullmatch(r"\$+", words):
                    leaf["redacted"], leaf["gives"] = leaf["gives"], _NOT_CAPITAL.sub("", m.group())
                    self.i = m.end()
            return leaf
        m = re.compile(rf"[a-z{az_letters.CAPITALS}]+").match(self.s, self.i)
        if not m:
            c = self.s[self.i:self.i + 1]
            if c == "<":
                self.fail("expected [clue words], LETTERS, '(' or an op; an <indicator> sits right after the "
                          "op or '+' it signals, never before a piece: ins<in>(A, B), or A +<after> B")
            if c.isdigit():
                self.fail("expected [clue words], LETTERS, '(' or an op; first/last take no count "
                          "(first<ind>([words]) picks one letter, each word's first over a list): write the "
                          "letters picked as a leaf, [arbiters]JUD, or nth(3)(x) for the nth letter")
            if c == "":
                self.fail("expected [clue words], LETTERS, '(' or an op; a '+' (or '+<indicator>') needs "
                          "the piece it joins after it: A + B, or A +<after> B")
            self.fail("expected [clue words], LETTERS, '(' or an op")
        word = m.group()
        after = self.s[m.end():].lstrip()
        if word.isupper() and not after.startswith(("(", "<")):
            self.i = m.end()
            return {"gives": word}
        if word not in OPS:
            self.fail(f"unknown op {word!r}; ops are {', '.join(OPS)}")
        self.i = m.end()
        op = OPS[word]
        node = {"op": op}
        if op == "nth":
            self.take("(")
            n = re.compile(r"\s*(\d+)\s*").match(self.s, self.i)
            if not n:
                self.fail("nth needs a number: nth(3)(x)")
            node["n"] = int(n.group(1))
            self.i = n.end()
            self.take(")")
        inds = self.indicators()
        self.take("(")
        args = [] if op == "palindrome" and self.peek() == ")" else [self.expr()]
        while args and self.peek() == ",":
            self.i += 1
            args.append(self.quoted() if op in ("rebus", "reverse", "phrase", "sum") else self.expr())
        self.take(")")
        inds += self.indicators()
        if inds:
            node["indicators"] = inds
        lo, hi = ARITY[op]
        if op in _STORED_SHORT:  # the one-leaf spoon and two-part sub are stored forms, not written ones
            lo = _STORED_SHORT[op]
        if not lo <= len(args) <= hi:
            want = {"homophone": "sound(x, SPELT)", "spoonerism": "spoon(a, b) or spoon(a, b, SPELT)",
                    "container": "ins(outer, inner)", "deletion": "del(from, removed, ...)",
                    "substitution": "sub(x, OLD, NEW)", "move": "move(x, MOVED)",
                    "rebus": 'rebus([words], "reading")',
                    "composite": "comp(fodder, taken out)",
                    "reverse": 'reverse([words], "PIECE + PIECE")',
                    "phrase": 'phrase([words], "WORD WORD")',
                    "sum": 'sum([words], "5 * (? + 14) = AQDSP")'}.get(op, f"{word}(x)")
            self.fail(f"{word} takes {want}, got {len(args)} argument(s)"
                      + _ARITY_HINT.get(op, lambda n, w: "")(len(args), word))
        if op in ("homophone", "spoonerism") and len(args) == hi:
            spelt = args.pop()
            if set(spelt) != {"gives"}:
                self.fail(f"{word}'s last argument is the spelling entered, bare LETTERS")
            node["spelt"] = spelt["gives"]
        if op == "rebus":
            if "reading" not in args[1] or "words" not in args[0] or set(args[0]) - {"words"}:
                self.fail('rebus takes rebus([picture words], "what it reads as"): the clue words '
                          'with no letters, then the reading in double quotes')
            node["reading"] = args.pop()["reading"]
        if op == "phrase":
            if "reading" not in args[1] or "words" not in args[0] or set(args[0]) - {"words"}:
                self.fail('phrase takes phrase([clue words], "WORD WORD"): the clue words '
                          'with no letters, then the answer cut into its words, in double quotes')
            node["reading"] = args.pop()["reading"]
        if op == "sum":
            if "reading" not in args[1] or "words" not in args[0] or set(args[0]) - {"words"}:
                self.fail('sum takes sum([clue words], "5 * (? + 14) = AQDSP"): the clue words '
                          'with no letters, then the equation in double quotes')
            node["reading"] = args.pop()["reading"]
        if op == "reverse":
            if "reading" not in args[1] or "words" not in args[0] or set(args[0]) - {"words"}:
                self.fail('reverse takes reverse([clue words], "PIECE + PIECE"): the clue words '
                          'with no letters, then the answer in its pieces, in double quotes')
            node["reading"] = args.pop()["reading"]
        node["parts"] = _fodder_parts(args[0], self) if op == "anagram" else args
        return node

    def quoted(self):
        """A "reading": text in double quotes (rebus's second argument)."""
        if self.peek() != '"':
            self.fail('expected the reading in double quotes: rebus([words], "reading")')
        self.i += 1
        text = self.until('"').strip()
        if not text:
            self.fail("empty reading")
        return {"reading": text}


def _fodder_parts(arg, parser=None):
    """ana(x)'s stored parts: x's pieces when x is a charade (nested ones too),
    in the order written, since an anagram's fodder is one pool and nothing
    under it is joined in sequence. A join with an indicator of its own is
    refused: order means nothing to a pool, so a word between pieces is a link
    word, and an anagram indicator goes on ana<...>."""
    if arg.get("op") != "charade" or arg.get("unchecked"):
        return [arg]
    if arg.get("indicators") and parser is not None:
        words = ", ".join(repr(i["text"]) for i in arg["indicators"])
        parser.fail(f"ana(x + y) is one pool of letters, not a charade, so +<{words}> has nothing "
                    f"to order: leave a word that only joins the pieces out (it is a link word), "
                    f"and write an anagram indicator as ana<...>")
    return [q for p in parts_of(arg) for q in _fodder_parts(p, parser)]


def fodder_pool(node):
    """An anagram's fodder as one node: its part, or its parts as a run (a
    reading of the pool in stored order). Built fresh, so never a key of
    evaluate()'s result."""
    parts = parts_of(node)
    return parts[0] if len(parts) == 1 else {"op": "charade", "parts": parts}


def _masked(text):
    """`text` with the inside of every [..], <..> and ".." blanked to 'x' (same length), so
    the structure characters left are the expression's own."""
    out, close = [], None
    for ch in text:
        if close:
            out.append(ch if ch == close else "x")
            close = None if ch == close else close
        elif ch in "[<\"":
            out.append(ch)
            close = {"[": "]", "<": ">", '"': '"'}[ch]
        else:
            out.append(ch)
    return "".join(out)


def _top_level(masked, sep):
    """Offsets of `sep` in `masked` outside every bracket pair."""
    depth, hits = 0, []
    for i, ch in enumerate(masked):
        depth += ch == "(" or -(ch == ")")
        if ch == sep and depth == 0:
            hits.append(i)
    return hits


def _pieces(text, masked, sep):
    cuts = [-1] + _top_level(masked, sep) + [len(text)]
    return [text[a + 1:b].strip() for a, b in zip(cuts, cuts[1:])]


_TRAILING_PLUS = re.compile(r"\+\s*((?:<[^<>]*>\s*)+)(?=[,)]|$)")


_PREFIX_PLUS = re.compile(r"\+\s*(<[^<>]*>(?:\s*<[^<>]*>)*)\s*\(")


def mend_charade_indicator(text):
    """`text` with a charade indicator written the way the parser does not take it, said
    in the one way it does; None when `text` has no such slip. Only the syntax moves: the
    pieces, their order and every word stay, and the answer still decides whether the
    result is right (translate checks it). Three slips, all 'the order word of a charade':
      A + B +<after>         the indicator written after the last piece with nothing to join
                             (the commonest refusal, 11-13): it signals the join before that
                             piece, so it moves there: A +<after> B
      A + B + +<after>C      the doubled '+' (the indicator IS the join): A + B +<after> C
      +<after>(A, B)         the join written as a prefix op over its pieces, comma list or
      +<after>(A + B)        a sum: (A +<after> B), the pieces nested when they are sums."""
    masked = _masked(text)
    changed = False
    # the doubled '+': the first one is the join's, the second only repeats it
    while (m := re.search(r"\+\s*(?=\+\s*<)", masked)):
        text, masked = text[:m.start()] + text[m.end():], masked[:m.start()] + masked[m.end():]
        changed = True
    # the trailing indicator: `A + B +<ind>` has no piece after it; it names the last join
    for m in reversed(list(_TRAILING_PLUS.finditer(masked))):
        depth, k, at = 0, m.start() - 1, None
        while k >= 0:
            c = masked[k]
            if c == ")":
                depth += 1
            elif c == "(" or (c == "," and depth == 0):
                if depth == 0:
                    break
                depth -= 1
            elif c == "+" and depth == 0:
                at = k
                break
            k -= 1
        if at is None or masked[at + 1:].lstrip().startswith("<"):
            continue
        inds = text[m.start(1):m.end(1)].strip()
        head = text[:m.start()].rstrip()
        text = head[:at + 1] + inds + head[at + 1:] + text[m.end():]
        masked = _masked(text)
        changed = True
    # the prefix op: the last one first, so a nested one is mended before its parent
    for m in reversed(list(_PREFIX_PLUS.finditer(masked))):
        if masked[:m.start()].rstrip()[-1:] not in ("", "(", ","):
            continue            # `A +<after>(B + C)` is a join with a bracketed piece: it parses
        inner_at, depth, j = m.end(), 1, m.end()
        while j < len(masked) and depth:
            depth += masked[j] == "(" or -(masked[j] == ")")
            j += 1
        if depth:
            continue
        body, mbody = text[inner_at:j - 1], masked[inner_at:j - 1]
        args = _pieces(body, mbody, ",")
        if len(args) == 1:
            args = _pieces(body, mbody, "+")        # +<ind>(a + b): the sum's pieces
            keep = False
        else:
            keep = True                             # +<ind>(a, b): each arg stays one piece
        if len(args) < 2 or not all(args):
            continue
        parts = [f"({a})" if keep and _top_level(_masked(a), "+") else a for a in args]
        joined = f"({parts[0]} +{text[m.start(1):m.end(1)]} " + " + ".join(parts[1:]) + ")"
        text, masked = text[:m.start()] + joined + text[j:], masked[:m.start()] + _masked(joined) + masked[j:]
        changed = True
    return text if changed else None


_CALL = re.compile(r"\b(ana|hid)\b\s*(?:<[^<>]*>\s*)*\(")
_JOIN_IND = re.compile(r"\+\s*<[^<>]*>(?:\s*<[^<>]*>)*")
_SPACED_LETTERS = re.compile(rf"\]\s+(?=[{az_letters.CAPITALS}]+(?:[ '’]+[{az_letters.CAPITALS}]+)*['’]?\s*(?:[+,)]|$))")
_DANGLING_JOIN = re.compile(r"\s*\+\s*(?:<[^<>]*>\s*)+(?:\[\s*\]\s*)?(?=[,)]|$)")
_BARE_LEAF = re.compile(r"\[([^\[\]]+)\]$")


def _close_of(masked, open_at):
    """Offset of the ')' that closes the '(' at `open_at` in `masked`, or -1."""
    depth = 0
    for k in range(open_at, len(masked)):
        depth += masked[k] == "(" or -(masked[k] == ")")
        if not depth:
            return k
    return -1


def _bare_at(masked, pos):
    """Whether every '(' enclosing `pos` in `masked` is a plain group (after '+', '(', ',' or
    the start) and none is an op's own argument list."""
    stack = []
    for k in range(pos):
        if masked[k] == "(":
            stack.append(masked[:k].rstrip()[-1:] in ("", "+", "(", ","))
        elif masked[k] == ")" and stack:
            stack.pop()
    return all(stack)


def mend_syntax(text, clue=None):
    """`text` with the commonest ways the model writes wordplay the grammar does not take,
    said in the one way it does; None when `text` has none of them. Only the syntax moves:
    no clue word is added, dropped from a leaf or re-read, and the answer still decides whether
    the result is right (translate checks it). The slips, each the one reading it can have:
      ana(x, y)                   the fodder as a comma list: one pool, ana(x + y)
      ana<i>(x +<and> y)          a link word on the join inside an anagram's fodder: a pool has
                                  no order for it to name (the refusal says to leave it out)
      hid<i>([bistro], [theor..]) a hidden word over a comma list of the clue words it runs across:
                                  one leaf of those words, when they sit side by side in the clue
      [a] A                       the letters a leaf gives, set off by a space
      A +<after>  (nothing after) an order word at the very end, and `+<w> []` with an empty leaf:
                                  nothing to join, so the dangling join is dropped"""
    out = text
    for m in reversed(list(_CALL.finditer(_masked(out)))):
        masked = _masked(out)      # fresh: an inner call mended first moved what follows it
        op, open_at = m.group(1), m.end() - 1
        close = _close_of(masked, open_at)
        if close < 0:
            continue
        body, mbody = out[open_at + 1:close], masked[open_at + 1:close]
        if op == "ana":
            args = _pieces(body, mbody, ",")
            if len(args) > 1 and all(args):
                body = " + ".join(args)
            mb = _masked(body)
            for j in reversed([j for j in _JOIN_IND.finditer(mb) if _bare_at(mb, j.start())]):
                body = body[:j.start()] + "+" + body[j.end():]
                mb = _masked(body)
        else:
            args = _pieces(body, mbody, ",")
            leaves = [_BARE_LEAF.match(a) for a in args]
            if clue is None or len(args) < 2 or not all(leaves):
                continue
            joined = " ".join(l.group(1).strip() for l in leaves)
            if re.sub(r"\s+", " ", joined).casefold() not in re.sub(r"\s+", " ", clue).casefold():
                continue                  # not side by side in the clue: which words is not ours to say
            body = f"[{joined}]"
        out = out[:open_at + 1] + body + out[close:]
    masked = _masked(out)
    out = masked_replace(out, masked, _SPACED_LETTERS, "]")
    masked = _masked(out)
    if not out.rstrip().endswith("()"):
        for d in reversed(list(_DANGLING_JOIN.finditer(masked))):
            out = out[:d.start()] + out[d.end():]
    return out if out != text else None


def masked_replace(text, masked, rx, repl):
    """`text` with every match of `rx` over `masked` (same length) replaced by `repl`."""
    pieces, last = [], 0
    for m in rx.finditer(masked):
        pieces.append(text[last:m.start()] + repl)
        last = m.end()
    return "".join(pieces) + text[last:]


def parse(text, clue=None):
    """The tree for expression `text`; with `clue`, every leaf and indicator
    gets its `at` (offset in the clue) and words not in the clue are refused."""
    p = _Parser(str(text or ""))
    if not p.peek():
        raise WordplayError("wordplay is empty: write the expression, or leave `wp` out "
                            "for a double definition")
    node = p.expr()
    if p.peek():
        p.fail("unexpected text after the expression")
    if clue is not None:
        locate(node, clue)
    return node


def _spans(node, bare=False):
    """(dict, key) for every indicator and leaf's words in tree order; with
    `bare`, letters with no clue words too, keyed by those letters."""
    for ind in node.get("indicators") or []:
        yield ind, "text"
    if "words" in node:
        yield node, "words"
    elif bare and "op" not in node:
        yield node, "gives"
    for part in node.get("parts") or []:
        yield from _spans(part, bare)


def find_at(clue, text, nth=1, taken=()):
    """Offset of the nth whole-word copy of `text` in `clue` (any copy if no
    whole-word one), skipping copies that overlap `taken` spans; None if absent.

    str.find, not re.finditer(re.escape(text)): the same non-overlapping
    copies, but a pattern per distinct text overflowed re's cache and compiled
    afresh nearly every call -- most of annotation.view()'s time, which every
    deploy pays per puzzle on a full reindex and render."""
    hits, h = [], clue.find(text)
    while h >= 0:
        hits.append(h)
        h = clue.find(text, h + (len(text) or 1))
    whole = [h for h in hits if (h == 0 or not clue[h - 1].isalnum())
             and (h + len(text) == len(clue) or not clue[h + len(text)].isalnum())]
    pool = whole or hits
    if nth == 1:
        free = [h for h in pool if not any(h < b and a < h + len(text) for a, b in taken)]
        pool = free or pool
    return pool[nth - 1] if len(pool) >= nth else None


_LEAF_LETTERS = re.compile(rf"[{az_letters.CAPITALS}]+(?:[ '’]+[{az_letters.CAPITALS}]+)*['’]?")
_NOT_CAPITAL = re.compile(f"[^{az_letters.CAPITALS}]")
_MARKS = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"', "–": "-", "—": "-",
                        "‑": "-", "‐": "-", "−": "-"})


def fold_marks(s):
    """`s` with curly quotes and dash kinds made straight, one character for one."""
    return s.translate(_MARKS)


def _gapped_runs(text, clue):
    """(the clue's stretch from the first to the last of `text`'s words, its runs of
    adjacent matched words) when the words all occur in the clue in order but with
    other words between; else None."""
    toks = [(m.group().lower(), m.start(), m.end())
            for m in re.finditer(r"[\w'’]+", fold_marks(clue))]
    words = [w.lower() for w in re.findall(r"[\w'’]+", fold_marks(text))]
    if len(words) < 2:
        return None
    for start in range(len(toks)):
        i, hit = start, []
        for w in words:
            while i < len(toks) and toks[i][0] != w:
                i += 1
            if i == len(toks):
                break
            hit.append(i)
            i += 1
        else:
            if hit[0] != start or hit[-1] - hit[0] + 1 == len(hit):
                continue
            runs, cur = [], [hit[0]]
            for a, b in zip(hit, hit[1:]):
                if b == a + 1:
                    cur.append(b)
                else:
                    runs.append(cur)
                    cur = [b]
            runs.append(cur)
            return (clue[toks[hit[0]][1]:toks[hit[-1]][2]],
                    [clue[toks[r[0]][1]:toks[r[-1]][2]] for r in runs])
    return None


def not_in_clue(text, clue, nth=1, gives=None):
    """The refusal for words a span names that the clue does not hold, saying
    what to change: a repeat that has no such copy, words the clue has but not
    side by side (write each run as its own [..] piece), or words it lacks."""
    head = f"{text!r} is not in the clue {clue!r}: "
    low = clue.lower()
    if nth > 1:
        # Count what find_at counts: whole-word copies when there are any ("a" in
        # "inhabiting a region" is one copy, not the seven letters a inside words).
        have = (len(re.findall(rf"(?<!\w){re.escape(text.lower())}(?!\w)", low))
                or len(re.findall(re.escape(text.lower()), low)))
        return head + (f"the clue has {have} copy of those words, so there is no copy #{nth}: "
                       f"drop the `#{nth}`" if have == 1 else f"the clue has {have} copies, "
                       f"so there is no copy #{nth}")
    words = re.findall(r"[\w'’]+", text.lower())
    absent = [w for w in words if w not in low]
    if "#" in text:
        fixed = re.sub(r"#(\d+)(?=\s)", "", text)
        n = int(re.search(r"#(\d+)", text).group(1))
        hint = (f": write {fixed + '#' + str(n)!r}"
                if fixed != text and low.count(fixed.lower()) >= n else "")
        return head + ("`#n` goes once, at the very end of the quote (`fond#2`), and the "
                       "quote itself must be one unbroken run of clue words" + hint)
    runs = _gapped_runs(text, clue)
    if runs:
        return head + (f"those words sit in the clue in order but not side by side: the clue has "
                       f"{runs[0]!r} there. Quote that whole run if the words between belong to it; "
                       f"otherwise give each run its own piece: "
                       f"{', '.join(repr(r) for r in runs[1])} (an indicator: one <..> per run; "
                       f"wordplay: one [..] per run)")
    if len(words) > 1 and not absent:
        toks = re.findall(r"[\w'’]+", low)
        if all(w in toks for w in words):
            pos = [toks.index(w) for w in words]
            if pos != sorted(pos):
                return head + ("those words are in the clue but in a different order than "
                               "you wrote them: quote them as the clue has them, "
                               + ", ".join(repr(words[i]) for i in sorted(range(len(words)), key=pos.__getitem__))
                               + " (each run its own piece if other words sit between)")
        return head + ("each word is in the clue but not side by side: give each run of "
                       "clue words its own [..] piece (the words between belong to other pieces "
                       "or are link words)")
    import definitions
    near = definitions.near_run(text, clue)
    if near:
        return head + (f"the clue as given reads {near!r} there, a letter off from your quote: "
                       f"quote the clue's own words")
    if absent and not close_words_exist(absent, clue):
        # A quote that names letters or digits (ON, 1, A) is the leaf's derived letters, not clue words.
        derived = gives or (text.upper() if len(words) == 1 and (len(text) <= 3 or text.isdigit()) else None)
        if derived:
            have = ", ".join(map(repr, dict.fromkeys(re.findall(r"[\w'’]+", clue))))
            return head + (f"{derived!r} is what this piece gives, not words of the clue: quote the clue "
                           f"words that give {derived} (the clue's words are {have}) and write the "
                           f"letters after the bracket")
    if absent:
        import difflib
        clue_words = list(dict.fromkeys(re.findall(r"[\w'’]+", clue)))
        close = {w: difflib.get_close_matches(w, [c.lower() for c in clue_words], n=2, cutoff=0.6)
                 for w in absent}
        hint = "; ".join(f"for {w!r} the clue has {' or '.join(repr(c) for c in cs)}"
                         for w, cs in close.items() if cs)
        tail = (f"nearest clue words: {hint}. Quote the clue's own word (a possessive 's, a "
                f"corrected spelling or another word is not in the clue), and give any "
                f"scan-garbled reading as printedClue" if hint else
                f"the clue's words are {', '.join(map(repr, clue_words))}: quote only those")
        return head + (f"{', '.join(repr(w) for w in absent)} {'is' if len(absent) == 1 else 'are'} "
                       f"not among its words: {tail}")
    return head + "copy the clue words exactly"


_ELLIPSIS = re.compile(r"\s*(?:\.\.\.|…)\s*")


def close_words_exist(absent, clue):
    """Whether the clue has a word close to each of `absent` (the nearest-word hint can speak)."""
    import difflib
    cw = [c.lower() for c in re.findall(r"[\w'’]+", clue)]
    return all(difflib.get_close_matches(w, cw, n=1, cutoff=0.6) for w in absent)


def _split_ellipsis(node, clue):
    """An indicator written 'taking ... into' (a phrase split round other words) is
    two indicators, 'taking' and 'into': the refusal asked for one <..> per run
    and the gap words are the model's own pieces. Only a text the clue does not
    print as it is (an ellipsis in the clue itself stays one indicator)."""
    inds = node.get("indicators")
    if inds:
        out = []
        for ind in inds:
            text = ind.get("text")
            parts = [p for p in _ELLIPSIS.split(text) if p.strip()] if isinstance(text, str) else []
            if len(parts) > 1 and text not in clue and _ELLIPSIS.search(text):
                out += [{**ind, "text": p} for p in parts]
                continue
            # 'putting on' for the clue's 'putting warning light on': an indicator
            # phrase split round the words it acts on is its runs, the split the
            # refusal would ask for (15 of the audit's 'quote not in clue' refusals
            # in one day). Only when no other reading finds the text in the clue.
            gapped = (_gapped_runs(text, clue) if isinstance(text, str)
                      and fold_marks(text).lower() not in fold_marks(clue).lower()
                      and not _reordered_run(text, clue) else None)
            if gapped and len(gapped[1]) > 1:
                out += [{**ind, "text": r} for r in gapped[1]]
            else:
                out.append(ind)
        node["indicators"] = out
    _split_fodder_gap(node, clue)
    for p in node.get("parts") or ():
        _split_ellipsis(p, clue)


def _split_fodder_gap(node, clue):
    """A leaf quoted as one run round the node's own indicator ('a sling' for the clue's 'a twisted
    sling' under ana<twisted>; 'two numbers' for 'two back-to back numbers' under pal<back-to back>)
    is the leaf's two runs: the refusal asks for exactly that split, and the words it skipped are the
    indicator, so nothing else is guessed. Only a leaf with two runs and a gap that is one of the
    node's indicators whole. An anagram's fodder with letters of its own is left alone. Any op: a leaf's own `gives` stays on its first run and the second run
    gives nothing, so the letters are unchanged."""
    inds = node.get("indicators")
    if not inds or not node.get("parts"):
        return
    fold = lambda t: re.findall(r"[\w'’]+", fold_marks(t).lower())
    parts = []
    for part in node["parts"]:
        text = part.get("words")
        runs = (_gapped_runs(text, clue) if isinstance(text, str) and "op" not in part
                and not (node.get("op") == "anagram" and "gives" in part)
                and fold_marks(text).lower() not in fold_marks(clue).lower()
                and not _reordered_run(text, clue) else None)
        if runs and len(runs[1]) == 2:
            whole, (first, last) = runs
            gap = fold(whole[len(first):len(whole) - len(last)])
            if any(fold(i.get("text") or "") == gap for i in inds):
                head = {**part, "words": first}
                tail = {"words": last, **({"gives": ""} if "gives" in part else {})}
                parts += [head, tail]
                continue
        parts.append(part)
    node["parts"] = parts


def _strip_inner_marks(text):
    """(`text` without `#n` marks, n) for a quote that put the mark inside it
    ('Greek#2 goddess', 'guy#2 at#2 St#2 Andrews') when every mark is the same n:
    the copy asked for is the quote's. None otherwise."""
    marks = set(re.findall(r"#(\d+)(?=\s|$)", text))
    if len(marks) != 1 or not re.search(r"#\d+\s", text):
        return None
    return re.sub(r"#\d+(?=\s|$)", "", text), int(marks.pop())


def _without_possessive(text, clue):
    """(offset, clue text) of the one whole-word run the clue prints for a quote that put a
    possessive 's on a word the clue prints bare ("professional's" for 'professional'), when
    the quote is not in the clue as written and the bare run is there exactly once; else None."""
    bare = re.sub(r"(?<=\w)['\u2019]s\b", "", text)
    if bare == text or not bare.strip():
        return None
    hits = [m.start() for m in re.finditer(rf"(?<!\w){re.escape(bare)}(?!\w)", clue, re.I)]
    return (hits[0], clue[hits[0]:hits[0] + len(bare)]) if len(hits) == 1 else None


def _reordered_run(text, clue):
    """The clue's run of words that are `text`'s words in another order
    ('flambé, perhaps' for the clue's 'perhaps flambé'), when exactly one run of
    the clue has them; else None."""
    want = sorted(w.lower() for w in re.findall(r"[\w'’]+", fold_marks(text)))
    if len(want) < 2:
        return None
    toks = [(m.group().lower(), m.start(), m.end()) for m in re.finditer(r"[\w'’]+", fold_marks(clue))]
    runs = {(toks[i][1], toks[i + len(want) - 1][2]) for i in range(len(toks) - len(want) + 1)
            if sorted(t[0] for t in toks[i:i + len(want)]) == want}
    if len(runs) != 1:
        return None
    a, b = runs.pop()
    return a, clue[a:b]


_ENTITY = re.compile(r"&#?\w+;")
_TOKEN = re.compile(r"[^\W_]+(?:'[^\W_]+)*")


def _token_run(text, clue, nth, used):
    """(offset, the clue's own characters) when `text` is the clue's words and only punctuation
    differs: an HTML entity or stray mark in the clue ('quarry&gt;''), apostrophe forms ("'e 'as" for
    "e as"), a missing space after a stop ('elected.MP' for 'elected MP'), case. Compares the runs of
    letters and digits, so differing letters or an added/removed word ('tea'/'the', 'Go down'/'Down')
    never match."""
    if not isinstance(text, str):
        return None
    want = [t.casefold().replace("'", "") for t in _TOKEN.findall(fold_marks(html.unescape(text)))]
    if not want:
        return None
    flat = _ENTITY.sub(lambda m: " " * len(m.group()), fold_marks(clue))
    toks = [(m.group().casefold().replace("'", ""), m.start(), m.end()) for m in _TOKEN.finditer(flat)]
    n = len(want)
    hits = [(toks[i][1], toks[i + n - 1][2]) for i in range(len(toks) - n + 1)
            if [t[0] for t in toks[i:i + n]] == want]
    free = [h for h in hits if not any(h[0] < b and a < h[1] for a, b in used)]
    pool = (free or hits) if nth == 1 else hits
    if len(pool) < nth:
        return None
    a, b = pool[nth - 1]
    return a, clue[a:b]


def locate(node, clue, taken=()):
    """Fill `at` on every span of `node` from `clue`; `#n` suffixes pick the
    nth copy and come off the stored text.

    Spans that already have an `at` are claimed first, then the rest longest
    first (tree order among equals): a short span placed first takes the first
    free copy of its words even when that copy sits inside a longer span
    ("in" inside "lost in": genius-209 22A, "Short key, article lost in
    pilgrimage, in great journey"), leaving the clue's other "in" uncovered,
    so it was derived as a link word."""
    used = list(taken)
    todo = []
    for span, key in _spans(node):
        text, nth = span[key], 1
        m = re.fullmatch(r"(.+?)#(\d+)", text) if "#" in text else None
        if m and text not in clue:
            text, nth = m.group(1), int(m.group(2))
            span[key] = text
            if key == "text":
                span["pick"] = nth    # the model chose this copy of a repeated indicator: kept, not a guess
        elif "#" in text and text not in clue and _strip_inner_marks(text):
            text, nth = _strip_inner_marks(text)
            span[key] = text
        if "at" in span:
            used.append((span["at"], span["at"] + len(text)))
        else:
            todo.append((span, text, nth, key))
    todo.sort(key=lambda t: -len(t[1]))
    low = clue.lower() if len(clue.lower()) == len(clue) else None
    repeated = {t.lower() for _, t, n, _ in todo if n > 1}
    for span, text, nth, key in todo:
        # "fruit" and "fruit#2" for "Fruit fly turning peeled fruit": the first
        # copy is capitalised, so counting exact-case copies finds one and the
        # run was told there is no copy #2 (51 refusals in 48h). A text the
        # tree repeats is counted without regard to case, both copies alike.
        at = None
        if low and text.lower() in repeated:
            at = find_at(low, text.lower(), nth, used)
        if at is None:
            at = find_at(clue, text, nth, used)
        if at is None and low:
            at = find_at(low, text.lower(), nth, used)
        if at is None:
            # Curly vs straight quotes and dash kinds: a 1:1 character fold, so the
            # offset is the clue's own and the stored text is the clue's spelling.
            folded = fold_marks(clue).lower()
            if len(folded) == len(clue):
                at = find_at(folded, fold_marks(text).lower(), nth, used)
        if at is None and "#" not in text:
            run = _token_run(text, clue, nth, used)
            if run:
                at, text = run
                span[key] = text
        if at is None and nth > 1 and "#" not in text:
            # '#2' for a word the clue prints once: the only copy there is.
            if len(re.findall(rf"(?<!\w){re.escape(text.lower())}(?!\w)", clue.lower())) == 1:
                at = find_at(clue.lower(), text.lower(), 1, used) if low else find_at(clue, text, 1, used)
        if at is None and nth == 1 and "#" not in text:
            run = _reordered_run(text, clue)  # the words are there, in the clue's order
            if run:
                at, text = run
                span[key] = text
        if at is None and nth == 1 and "#" not in text:
            bare = _without_possessive(text, clue)  # "professional's" for the clue's 'professional'
            if bare:
                at, text = bare
                span[key] = text
        if at is None and nth == 1 and "#" not in text:
            import definitions  # scan debris in the clue: the quote of the run as the clue prints it
            run = definitions.damaged_run(text, clue)
            if run:
                at, text = clue.find(run), run
                span[key] = text
        if at is not None and clue[at:at + len(text)] != text:
            span[key] = text = clue[at:at + len(text)]
        if at is None:
            raise WordplayError(not_in_clue(text, clue, nth, span.get("gives") if key == "words" else None))
        span["at"] = at
        used.append((at, at + len(text)))
    return node


# ---------- render ----------

def render(node):
    """The expression for a tree: parse(render(t)) == t, `at` aside. An
    unchecked node renders as `?op(...)=GIVES`, which does not parse."""
    if node.get("unchecked") and "op" in node:
        inner = render({k: v for k, v in node.items() if k not in ("unchecked", "gives")})
        return f"?{inner}={node.get('gives', '')}"
    if "op" not in node:
        if "words" not in node:
            return node.get("gives", "")
        if node.get("redacted"):
            return f"[{node['words']}]{node['redacted']}={node.get('gives', '')}"
        return f"[{node['words']}]{node.get('gives', '')}"
    inds = "".join(f"<{i['text']}#{i['pick']}>" if i.get("pick") else f"<{i['text']}>"
                   for i in node.get("indicators") or [])
    op = node["op"]
    if op == "charade":
        out = []
        for k, part in enumerate(parts_of(node)):
            s = render(part)
            if part.get("op") == "charade":
                s = f"({s})"
            out.append(s)
        joiner = f" +{inds} " if inds else " + "
        return joiner.join(out) if not inds else out[0] + joiner + " + ".join(out[1:])
    if op == "anagram" and len(parts_of(node)) > 1:
        return f"ana{inds}({render(fodder_pool(node))})"
    args = [render(p) for p in parts_of(node)]
    if "spelt" in node:
        args.append(node["spelt"])
    if op in ("rebus", "reverse", "phrase", "sum"):
        args.append(f'"{node.get("reading", "")}"')
    head = NAMES[op] + (f"({node['n']})" if op == "nth" else "")
    return f"{head}{inds}({', '.join(args)})"
