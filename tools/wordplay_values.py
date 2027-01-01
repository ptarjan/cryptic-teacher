"""The letters a wordplay tree can give: values(), every string a node allows, and match(), the readings that spell an
answer, with the setter's slips tools/data/setter_error.json forgives.

Split off tools/wordplay.py unchanged, which imports every name back. Nothing here imports it. A test that patches a
name moved here patches it here: the functions beside it look it up in this module.
"""
import collections
import itertools
import math
import json
import re
from pathlib import Path

from wordplay_parse import NAMES, SELECT, WordplayError, fodder_pool, letters, parts_of, render

# A search that grows past this many candidate strings stops: no clue needs it.
CAP = 20000


def run_slip(text, gives):
    """Whether `gives` is a run of `text` with a setter's slip: one wrong letter, or
    two letters swapped (TORORE printed where TORERO was meant). Both are letter
    strings. False for a run `text` holds exactly, or one further out."""
    n = len(gives)
    for a in range(len(text) - n + 1):
        d = [i for i in range(n) if text[a + i] != gives[i]]
        if len(d) == 1 or (len(d) == 2 and text[a + d[0]] == gives[d[1]] and text[a + d[1]] == gives[d[0]]):
            return True
    return False


_SLIP_TABLE = ("", None)   # (stamp, {(fodder letters, gives letters)})
# A str, not a Path: row_cache keys a row on every tools/data Path its code reaches, and the card rows of
# og_list reach wordplay without reading this table (tests/test_og_card_key.py).
SLIP_FILE = str(Path(__file__).resolve().parent / "data" / "setter_error.json")   # the tests point it elsewhere


def slipped_run(text, gives):
    """Whether tools/data/setter_error.json names `text` (a hidden leaf's words, as
    letters) as printed with a slip whose corrected run is `gives`, and `gives` is
    run_slip() of it. Read again whenever the file changes: annotate_check files a
    row mid-run. A row's key is its puzzle and light, but the pair (fodder, gives)
    is what is looked up, so evaluating a tree needs no puzzle."""
    global _SLIP_TABLE
    path = Path(SLIP_FILE)
    try:
        stamp = f"{path}:{path.stat().st_mtime_ns}"
    except OSError:
        return False
    if _SLIP_TABLE[0] != stamp:
        rows = json.loads(path.read_text(encoding="utf-8"))
        _SLIP_TABLE = (stamp, {(letters(r[0]), letters(r[1])) for r in rows.values()
                               if isinstance(r, list) and len(r) >= 2})
    return (text, gives) in _SLIP_TABLE[1] and run_slip(text, gives)


class _NeedTarget(Exception):
    """An anagram's order is only known against the answer."""


def leaf_letters(node):
    return letters(node["gives"] if "gives" in node else node.get("words"))


def lettered(parts):
    """The parts that give letters: an unchecked leaf filed with no letters (an
    unchecked `gives: ""`, a note riding along) gives none."""
    return [p for p in parts if not (p.get("unchecked") and not letters(p.get("gives")))]


def _words(node):
    """The letters of each word under a selection, when it is a plain leaf."""
    if "op" not in node and "gives" not in node:
        return [w for w in (letters(x) for x in re.split(r"[\s\-–—/]+", node["words"])) if w]
    return None


def _select(op, n, s, words, half=False, unsignalled=False):
    """Every string `op` can pick from `s`. Where the leaf's words are known the pick
    is also made from any run of them (the leaf may carry an indicator word, "strain
    of MRSA"), and a first/last/outer pick is a stretch of any length ("40% of Truro"
    is TR), a middle pick any centred stretch (ACHE from teachers). `half`: the middle op's
    indicator says "half", so the pick is also half the letters, from the middle (LIC, the central
    three of POLICE: a half of an even length cannot be centred, so either side of the centre)."""
    out = set()
    if not s:
        return out
    words = words or [s]
    runs = [words[i:j] for i in range(len(words)) for j in range(i + 1, len(words) + 1)]
    if op in ("first", "last", "nth") and 2 < len(words) <= 7:
        # a linking word between them is skipped ("blancmange and jelly" for L, E)
        runs += [list(c) for k in range(2, len(words)) for c in itertools.combinations(words, k)
                 if c not in map(tuple, runs)]
    for run in runs:
        t = "".join(run)
        if op == "first":
            out |= {t[:k] for k in range(1, len(t))}
            out.add("".join(w[0] for w in run))
        elif op == "last":
            out |= {t[-k:] for k in range(1, len(t))}
            out.add("".join(w[-1] for w in run))
        elif op == "middle":
            h = len(t) // 2
            # the plain centre (a lone letter is its own middle), then wider stretches
            out.add(t[h] if len(t) % 2 else t[h - 1:h + 1])
            out |= {t[k:len(t) - k] for k in range(1, (len(t) + 1) // 2)}
            if half and len(t) >= 4:
                for size in {len(t) // 2, (len(t) + 1) // 2}:
                    out |= {t[k:k + size] for k in {(len(t) - size) // 2, (len(t) - size + 1) // 2}}
        elif op == "outer":
            out |= {t[:k] + t[-k:] for k in range(1, len(t) // 2 + 1)}
            out.add("".join(w[0] + w[-1] for w in run if len(w) > 1))
        elif op == "alternate":
            out |= {t[0::2], t[1::2]}
            # a run that stops short of the last word's end ("Does Joan vouch" for DEJAVU,
            # the odd letters of DOESJOANVOU)
            out |= {t[0::2][:-1], t[1::2][:-1]} if len(t) >= 9 else set()
        elif op == "regular":
            out |= {t[k::step] for step in (2, 3, 4) for k in range(step)}
            # a step nothing in the clue signals (Listener 1644, every fifth letter), which the puzzle's grant of `regular`
            # holds to its answers (preamble_grants.regular_faults)
            out |= {t[::step] for step in range(5, 8)} if unsignalled else set()
            # every other pair (DEEP from deCRepIT's pairs) and the letters left once
            # every 2nd/3rd is discarded (LUBE from pLUMBER's P, M, R)
            for step in (2, 3):
                chunks = [t[i:i + step] for i in range(0, len(t), step)]
                out |= {"".join(chunks[k::2]) for k in (0, 1)}
                out |= {"".join(c for i, c in enumerate(t) if i % step != k) for k in range(step)}
        elif op == "nth":
            if len(t) >= n:
                out.add(t[n - 1])
            if all(len(w) >= n for w in run):
                out.add("".join(w[n - 1] for w in run))
            out |= {t[n - 1:n - 1 + k] for k in (2, 3) if len(t) >= n - 1 + k}
    return {x for x in out if x}


def _spoon_sound(sounds, gives):
    """Whether `gives` can be the swap by sound of the two words in `sounds`: spelling
    shifts with the sound (BEST GEAR -> GUESTBEER), so the check is the frame, not the
    letters: it opens and closes as the second word does, and the first word's opening
    letter now sits inside."""
    ws = [letters(w) for w in (sounds or "").split()]
    if len(ws) != 2 or not all(ws) or len(gives) < 4:
        return False
    a, b = ws
    return gives[0] == b[0] and gives[-1] == b[-1] and a[0] != b[0] and a[0] in gives[1:]


def _onset(s):
    m = re.match(r"[^AEIOU][^AEIOUY]*|", s)
    return m.group() if m.group() != s else s[:1]


def _removals_all(f, rs):
    """Letters of each piece of `rs` taken out of `f` in turn (BASTARDS minus T, minus R)."""
    out = {f}
    for r in rs:
        out = set().union(*(_removals(x, r) for x in out)) if out else out
    return out


def _removals(f, r):
    """Every string left when the letters of `r` are taken out of `f`, each once, in
    order: one run (STING from NESTING), or scattered letters (B, Y from EQUABLY)."""
    if not r:
        return {f}
    states = {(0, "")}  # (letters of r gone so far, letters kept so far)
    for i, ch in enumerate(f):
        left = len(f) - i - 1  # letters after this one
        nxt = set()
        for j, kept in states:
            if len(r) - j <= left:
                nxt.add((j, kept + ch))
            if j < len(r) and ch == r[j] and len(r) - j - 1 <= left:
                nxt.add((j + 1, kept))
        states = nxt
        if len(states) > CAP:
            raise WordplayError(f"del({f}, {r}) has too many readings to check: delete in two steps")
    return {kept for j, kept in states if j == len(r)}


def _moves(f, m):
    """Every string `f` becomes when one run `m` of its letters is taken out and put
    back somewhere else (ALBION with its O dropped is ALBINO); never `f` itself."""
    if not m or len(m) >= len(f):
        return set()
    out = set()
    for k in range(len(f) - len(m) + 1):
        if f.startswith(m, k):
            rest = f[:k] + f[k + len(m):]
            out |= {rest[:j] + m + rest[j:] for j in range(len(rest) + 1)}
    return out - {f}


# What a reversal's indicators say about the stretch it turns round, not the whole word.
_ENDS = {"first": 0, "initial": 0, "opening": 0, "start": 0, "head": 0, "top": 0, "front": 0,
         "leading": 0, "beginning": 0, "last": 1, "final": 1, "closing": 1, "end": 1, "tail": 1,
         "bottom": 1, "finally": 1}
_SIZES = {"pair": 2, "couple": 2, "two": 2, "three": 3, "four": 4}
_MIDDLE = {"middle", "centre", "center", "central", "essentially", "inside"}


_SCATTER = {"separately", "variously", "individually", "scattered", "spread", "distributed",
            "dispersed", "apart", "each"}


def _scatters(node):
    """True when a container's indicators say the inner letters go in one by one
    ("variously interrupting", "separately within"), or when the inner argument is itself
    several separate letters: a repeat (rep<twice>(U) cutting TREBLE is TRUEBLUE) or a selection
    over a comma list of words (first<bits of>(Hong, Kong) in PACINO is PACHINKO)."""
    toks = re.findall(r"[a-z]+", " ".join(i.get("text", "") for i in node.get("indicators") or []).lower())
    if any(t in _SCATTER for t in toks):
        return True
    inner = (node.get("parts") or [None, None])[-1]
    if node.get("op") == "container" and len(node.get("parts") or []) == 2 and isinstance(inner, dict):
        if inner.get("op") == "repeat":
            return True
        return inner.get("op") in SELECT and len(inner.get("parts") or []) >= 2
    return False


def _spread_in(o, i):
    """`o` with the letters of `i` dropped in one by one, in order, each at a different
    place inside it (never at either end): "AB variously interrupting LEVEE" is LEAVEBE."""
    if len(i) < 2 or len(i) > len(o) - 1:
        return set()
    return {"".join(o[a:b] + c for a, b, c in zip((0,) + gaps, gaps + (len(o),), tuple(i) + ("",)))
            for gaps in itertools.combinations(range(1, len(o)), len(i))}


def _span_words(node):
    """(sides, sizes, halves, middle): the position words in a reversal's indicators,
    or None when they name no stretch (an ordinary whole-word reversal)."""
    toks = re.findall(r"[a-z]+|\d+", " ".join(i.get("text", "") for i in node.get("indicators") or []).lower())
    sides = {_ENDS[t] for t in toks if t in _ENDS}
    sizes = {_SIZES[t] for t in toks if t in _SIZES} | {int(t) for t in toks if t.isdigit()}
    half = "half" in toks
    middle = any(t in _MIDDLE for t in toks)
    return (sides, sizes, half, middle) if sides or sizes or half or middle else None


def _span_flips(node, v):
    """The strings `v` becomes when the reversal turns round only the stretch its
    indicators name ("last pair of", "turning tail", "half sent back"): a proper stretch
    of 2+ letters at the end they name, of the size they name."""
    named = _span_words(node)
    if not named or len(v) < 3:
        return set()
    sides, sizes, half, middle = named
    out = set()
    for a in range(len(v)):
        for b in range(a + 2, len(v) + 1):
            n = b - a
            if n == len(v):
                continue
            if sizes and n not in sizes:
                continue
            if half and not sizes and n not in (len(v) // 2, (len(v) + 1) // 2):
                continue
            if sides and not middle and not ((0 in sides and a == 0) or (1 in sides and b == len(v))):
                continue
            out.add(v[:a] + v[a:b][::-1] + v[b:])
    return out - {v}


def values(node):
    """Every string `node` can give, without the answer to steer it."""
    if node.get("unchecked"):
        return {letters(node.get("gives"))}
    if "op" not in node:
        return {leaf_letters(node)}
    op, parts = node["op"], parts_of(node)
    if op == "anagram":
        raise _NeedTarget(node)
    if op in ("cryptic", "rebus", "reverse", "phrase", "sum", "composite"):
        raise _NeedTarget(node)
    if op == "charade":
        out = {""}
        for p in parts:
            out = {a + b for a in out for b in values(p)}
            if len(out) > CAP:
                raise WordplayError(f"{render(node)} has too many readings to check: "
                                    f"write the letters each part gives")
        return out
    if op == "reversal":
        vs = values(parts[0])
        out = {v[::-1] for v in vs}.union(*(_span_flips(node, v) for v in vs))
        return out | _each_flipped(parts[0])
    if op == "container":
        outs = {o[:k] + i + o[k:] for o in values(parts[0]) for i in values(parts[1])
                for k in range(1, len(o))}
        if _scatters(node):
            for o in values(parts[0]):
                for i in values(parts[1]):
                    outs |= _spread_in(o, i)
        return outs
    if op == "deletion":
        out = set()
        for f in values(parts[0]):
            for rs in itertools.product(*(sorted(values(p)) for p in parts[1:])):
                out |= _removals_all(f, rs)
        return out
    if op == "hidden":
        leaf = parts[0]
        text = letters(leaf.get("words"))
        # '&' is read AND by a hidden word as everywhere else ('Accident & Emergency' hides TANDEM)
        also = letters(str(leaf.get("words") or "").replace("&", " and ")) if "&" in str(leaf.get("words")) else ""
        if re.search(r"\d", str(leaf.get("words"))) and leaf.get("gives"):
            # a cross-reference or numeral ('6', '70s'): the words it stands for are what hides the answer
            text = letters(leaf["gives"])
        elif "gives" in leaf:
            g = leaf["gives"]
            # a setter's slip in the printed run, named in tools/data/setter_error.json
            return {g} if g in text or g in also or slipped_run(text, g) else set()
        return {t[a:b] for t in (text, also) for a in range(len(t)) for b in range(a + 1, len(t) + 1)}
    if op == "homophone":
        return {node["spelt"]}
    if op == "spoonerism":
        if "spelt" in node:
            return {node["spelt"]}
        if len(parts) == 1:
            g = letters(parts[0].get("gives"))
            return {g} if _spoon_sound(parts[0].get("soundsLike"), g) else set()
        out = set()
        for a in values(parts[0]):
            for b in values(parts[1]):
                for oa, ob in ((_onset(a), _onset(b)), (a[:1], b[:1])):
                    out.add(ob + a[len(oa):] + oa + b[len(ob):])
        return out
    if op == "substitution" and len(parts) == 2:
        # the centre of x swapped for the other piece, in whichever order they are filed
        out = set()
        for a, b in ((0, 1), (1, 0)):
            for x in values(parts[a]):
                for new in values(parts[b]):
                    out |= {x[:k] + new + x[len(x) - k:] for k in range(1, (len(x) + 1) // 2)}
        return out
    if op == "substitution":
        out = set()
        for x in values(parts[0]):
            for old in values(parts[1]):
                for new in values(parts[2]):
                    out |= {x[:k] + new + x[k + len(old):] for k in range(len(x)) if x.startswith(old, k)}
        return out
    if op == "cycling":
        return {v[k:] + v[:k] for v in values(parts[0]) for k in range(1, len(v))}
    if op == "repeat":
        return {v + v for v in values(parts[0]) if v}
    if op == "move":
        return {r for f in values(parts[0]) for m in values(parts[1]) for r in _moves(f, m)}
    if op == "palindrome":
        real = lettered(parts)
        if not real:
            # pal() alone: the answer is the wordplay, known only against it.
            raise _NeedTarget(node)
        out = values(real[0] if len(real) == 1 else {"op": "charade", "parts": real})
        return {v for v in out if v == v[::-1]}
    if op in SELECT and len(parts) > 1:
        # one indicator over a list: outer<fringes of>(Argive, Greece, Anatolian) picks from
        # each part in turn and joins the picks in order
        out = {""}
        for p in parts:
            out = {a + b for a in out for b in values({**node, "parts": [p]})}
            if len(out) > CAP:
                raise WordplayError(f"{render(node)} has too many readings to check")
        if op in ("alternate", "regular", "nth") and all(_words(p) for p in parts):
            # alternate/regular/nth letters of "gear on a site" run along the words as one
            # string (ERNST, Painter: alt<dropping odd bits of>([gear], [on], [a], [site])), not
            # word by word: the joined words are a reading too
            # (only the whole joined string, though: _select's drop-the-last-letter variants
            # for a run that stops short would read fanned vitriol as ANDIR + ON, ahead of
            # ANDIRO + N, for ANDIRON)
            if op == "alternate":
                t = "".join(w for p in parts for w in _words(p))
                out |= {x for x in (t[0::2], t[1::2]) if x}
            else:
                joined = {"words": " ".join(p["words"] for p in parts)}
                out |= values({**node, "parts": [joined]})
        return out
    if op in SELECT:
        leaf = parts[0]
        half = op == "middle" and any(re.search(r"\bhalf\b", i.get("text", ""), re.I)
                                      for i in node.get("indicators") or [])
        if "op" not in leaf and leaf.get("words") and (leaf.get("select") or "gives" not in leaf):
            # a leaf that names its own pick (select: last, gives AM), or the bare clue words
            # (last<last>([Observer's]) is R): the pick is made here from the clue words, with
            # or without a possessive 's
            raw = re.split(r"[\s\-–—/]+", leaf["words"])
            out = set()
            for drop in (False, True):
                ws = [w for w in (letters(re.sub(r"['’]s$", "", w) if drop else w) for w in raw) if w]
                out |= _select(op, node.get("n"), "".join(ws), ws, half, bool(node.get("device")))
            return out
        words = _words(leaf)
        return set().union(*(_select(op, node.get("n"), v, words, half, bool(node.get("device"))) for v in values(leaf)))
    raise WordplayError(f"unknown op {op!r}")


def _is_plain_charade(child):
    return (isinstance(child, dict) and child.get("op") == "charade" and not child.get("unchecked")
            and len(child.get("parts") or []) >= 2)


def _flipped_run(charade):
    """A copy of a charade with each piece turned round where it stands (sharing the pieces, so
    their gives fill in): one reversal indicator over a charade reads PAM + PER for PAMPER's
    plan + agent as well as the whole run backwards (setters: 'plan agent coming back')."""
    return {**charade, "parts": [{"op": "reversal", "parts": [p]} for p in charade["parts"]]}


def _each_flipped(child):
    """The readings of `child` when it is a charade whose every piece is reversed in place."""
    if not _is_plain_charade(child):
        return set()
    return values(_flipped_run(child))


def _each_flipped_ok(child, want):
    try:
        return want in _each_flipped(child)
    except (_NeedTarget, WordplayError):
        return False


def lengths(node):
    """Every length `node` can give."""
    op = node.get("op")
    if node.get("unchecked"):
        return {len(letters(node.get("gives")))}
    if op == "anagram":
        return lengths(fodder_pool(node))
    if op == "reversal":
        return lengths(parts_of(node)[0])
    if op in ("cryptic", "rebus", "reverse", "phrase", "sum"):
        return None
    if op == "composite":
        try:
            return {len(f) - len(m) for f in _bag(parts_of(node)[0]) for m in values(parts_of(node)[1])}
        except (_NeedTarget, WordplayError):
            return None
    if op == "charade":
        out = {0}
        for p in parts_of(node):
            ls = lengths(p)
            if ls is None:
                return None
            out = {a + b for a in out for b in ls}
        return out
    if op == "container":
        a, b = lengths(parts_of(node)[0]), lengths(parts_of(node)[1])
        return None if a is None or b is None else {x + y for x in a for y in b}
    try:
        return {len(v) for v in values(node)}
    except _NeedTarget:
        return None


def _bag(node):
    """The sorted letters of `node` where its order is open (anagram fodder)."""
    try:
        return {"".join(sorted(v)) for v in values(node)}
    except _NeedTarget:
        op = node["op"]
        if op == "anagram":
            return _bag(fodder_pool(node))
        if op == "reversal":
            return _bag(parts_of(node)[0])
        if op == "repeat":
            return {"".join(sorted(b + b)) for b in _bag(parts_of(node)[0])}
        if op == "charade":
            out = {""}
            for p in parts_of(node):
                out = {"".join(sorted(a + b)) for a in out for b in _bag(p)}
            return out
        if op == "container":
            return {"".join(sorted(a + b)) for a in _bag(parts_of(node)[0]) for b in _bag(parts_of(node)[1])}
        raise WordplayError(f"{render(node)}: an anagram inside {NAMES[op]}() can't be "
                            f"checked; write the letters it gives as a leaf")


def match(node, want, got=None):
    """{id(node): letters} for `node` and everything under it giving `want`,
    or None when it can't."""
    got = {} if got is None else got
    op = node.get("op")
    if node.get("unchecked"):
        # Its letters are its `gives`, none when absent (a file stores no ""),
        # as values() and lengths() read it.
        ok = letters(node.get("gives")) == want
        for p in node.get("parts") or []:
            _fill(p, got)
    elif op is None:
        ok = leaf_letters(node) == want
    elif op in ("cryptic", "rebus", "reverse", "phrase", "sum"):
        ok = True
        for p in parts_of(node):
            _fill(p, got)
    elif op == "composite":
        ok = _match_composite(node, want, got)
    elif op == "charade":
        ok = _match_run(parts_of(node), want, got)
    elif op == "reversal":
        ok = match(parts_of(node)[0], want[::-1], got) is not None
        if not ok and _each_flipped_ok(parts_of(node)[0], want):
            ok = match(_flipped_run(parts_of(node)[0]), want, got) is not None
        if not ok and _span_words(node):
            try:
                whole = sorted(v for v in values(parts_of(node)[0]) if want in _span_flips(node, v))
            except _NeedTarget:
                whole = []
            if whole:
                ok = match(parts_of(node)[0], whole[0], got) is not None
    elif op == "repeat":
        half = len(want) // 2
        ok = bool(want) and len(want) % 2 == 0 and want[:half] == want[half:] \
            and match(parts_of(node)[0], want[:half], got) is not None
    elif op == "anagram":
        child = fodder_pool(node)
        ok = False
        if "".join(sorted(want)) in _bag(child):
            try:
                # A reading that is a real anagram first (one already in the
                # answer's order is no anagram: _check_ops), then the first in
                # order, so the result never depends on set order.
                same = sorted((v for v in values(child) if sorted(v) == sorted(want)),
                              key=lambda v: (v == want, v))
            except _NeedTarget:
                same = []
            ok = True
            if same:
                match(child, same[0], got)
                if len(parts_of(node)) > 1:
                    got.pop(id(child), None)
    elif op == "container":
        ok = _match_container(node, want, got)
    elif op == "deletion":
        ok = False
        for f in sorted(values(parts_of(node)[0])):
            for rs in itertools.product(*(sorted(values(p)) for p in parts_of(node)[1:])):
                if want in _removals_all(f, rs):
                    match(parts_of(node)[0], f, got)
                    for p, r in zip(parts_of(node)[1:], rs):
                        match(p, r, got)
                    ok = True
                    break
            if ok:
                break
    elif op == "move":
        ok = False
        for f in sorted(values(parts_of(node)[0])):
            m = next((m for m in sorted(values(parts_of(node)[1])) if want in _moves(f, m)), None)
            if m is not None:
                match(parts_of(node)[0], f, got)
                match(parts_of(node)[1], m, got)
                ok = True
                break
    elif op == "palindrome":
        real = lettered(parts_of(node))
        ok = want == want[::-1] and (not real or _match_run(real, want, got))
        for p in parts_of(node):
            if not any(p is r for r in real):
                _fill(p, got)
    elif op in ("homophone", "spoonerism") and "spelt" in node:
        ok = node["spelt"] == want
        for p in parts_of(node):
            _fill(p, got)
    else:
        ok = want in values(node)
        if ok and op == "cycling" and len(parts_of(node)) == 1:
            # the reading of the part that cycles into the answer, not its default
            for v in sorted(values(parts_of(node)[0])):
                if want in values({**node, "parts": [{"gives": v, "unchecked": True}]}):
                    match(parts_of(node)[0], v, got)
                    break
            else:
                _fill(parts_of(node)[0], got)
        elif ok and op == "substitution" and _match_parts(node, want, got):
            pass
        elif ok and op in SELECT and len(parts_of(node)) == 1 and "op" in parts_of(node)[0]:
            # A pick from a step: the step's reading the pick is taken from, not its default
            # (first<half of>(middle<peeled>([banana]))) is AN of ANAN, never of NA)
            child = parts_of(node)[0]
            v = next((v for v in sorted(values(child), key=lambda v: (len(v), v))
                      if want in values({**node, "parts": [{"gives": v, "unchecked": True}]})), None)
            if v is None:
                _fill(child, got)
            else:
                match(child, v, got)
        elif ok:
            for p in parts_of(node):
                if op == "hidden":
                    got[id(p)] = want
                else:
                    _fill(p, got)
    if not ok:
        return None
    got[id(node)] = want
    return got


def _match_composite(node, want, got):
    """The fodder's letters are the answer's plus the letters taken out."""
    fodder, minus = parts_of(node)
    bags = _bag(fodder)
    for m in sorted(values(minus)):
        if "".join(sorted(want + m)) in bags:
            match(minus, m, got)
            try:
                same = sorted(v for v in values(fodder) if sorted(v) == sorted(want + m))
            except _NeedTarget:
                same = []
            if same:
                match(fodder, same[0], got)
            return True
    return False


#: The most readings of a node's parts _match_parts tries together.
PARTS_TRIED = 4096


def _match_parts(node, want, got):
    """Match each part of `node` to the reading of it that makes `want`, shortest
    readings first, and say whether one did. _fill's defaults are each part's
    plainest reading, which need not be the one the answer takes: "first letter
    of European" is EU in sub(VOYEUR, EU, AGE) for VOYAGER, not E."""
    parts = parts_of(node)
    pools = [sorted(values(p), key=lambda v: (len(v), v)) for p in parts]
    if not all(pools) or math.prod(len(v) for v in pools) > PARTS_TRIED:
        return False
    for combo in itertools.product(*pools):
        if want in values({**node, "parts": [{"gives": v, "unchecked": True} for v in combo]}):
            for p, v in zip(parts, combo):
                match(p, v, got)
            return True
    return False


def _fill(node, got):
    """Record a concrete reading of `node` where no answer steers it."""
    try:
        # The shortest reading first: a selection's default is one letter, and a
        # longer stretch is only the answer's to ask for.
        vs = sorted(values(node), key=lambda v: (len(v), v))
    except _NeedTarget:
        return
    if vs:
        # Readings where every selection takes its plain default come first.
        try:
            plain = sorted(values(_defaulted(node)), key=lambda v: (len(v), v))
        except (_NeedTarget, WordplayError):
            plain = []
        match(node, next((v for v in plain if v in vs), vs[0]), got)


def _defaulted(node):
    """A copy of `node` with each selection over a leaf replaced by the letters its
    indicator plainly picks."""
    if not isinstance(node, dict) or node.get("unchecked") or "op" not in node:
        return node
    pick = _default_pick(node)
    if pick:
        return {"gives": pick, "unchecked": True}
    return {**node, "parts": [_defaulted(p) for p in node.get("parts") or []]}


def _default_pick(node, vs=None):
    """What a selection's indicator plainly asks of the leaf's letters (the first,
    the last, the outer pair, the centre, the nth), when that is a reading of it."""
    op, parts = node.get("op"), parts_of(node)
    if op not in ("first", "last", "outer", "middle", "nth") or len(parts) != 1:
        return None
    try:
        for s in sorted(values(parts[0])):
            h = len(s) // 2
            pick = {"first": s[:1], "last": s[-1:], "outer": s[:1] + s[-1:] if len(s) > 1 else "",
                    "middle": s[h] if len(s) % 2 else s[h - 1:h + 1],
                    "nth": s[node["n"] - 1:node["n"]] if node.get("n") else ""}[op]
            if pick and (vs is None or pick in vs):
                return pick
    except _NeedTarget:
        pass
    return None


def _match_run(parts, want, got):
    if not parts:
        return want == ""
    head, rest = parts[0], parts[1:]
    ls = lengths(head)
    cands = range(len(want) + 1) if ls is None else sorted(ls)
    for n in cands:
        if n > len(want):
            continue
        trial = dict(got)
        if match(head, want[:n], trial) is not None and _match_run(rest, want[n:], trial):
            got.update(trial)
            return True
    return False


def _scatter_positions(want, n, gives, bag):
    """The position sets (ascending tuples inside `want`, edges excluded) of size `n` whose letters could be
    the scattered inner argument, in the order itertools.combinations gives them. `gives` is the exact set of
    strings the inner argument spells, `bag` the sorted-letter strings it may spell in any order; with
    neither, every combination. Only sets that spell a given string (or fit a bag) are walked, so a long
    answer costs the matches, not C(len, n)."""
    lo, hi = 1, len(want) - 1
    if gives is None and bag is None:
        yield from itertools.combinations(range(lo, hi), n)
        return
    found = set()
    if gives is not None:
        def walk(v, i, start, acc):
            if i == len(v):
                found.add(tuple(acc))
                return
            for j in range(start, hi - (len(v) - i - 1)):
                if want[j] == v[i]:
                    acc.append(j)
                    walk(v, i + 1, j + 1, acc)
                    acc.pop()
        for v in gives:
            if len(v) == n:
                walk(v, 0, lo, [])
    else:
        def fit(left, i, start, acc):
            if i == n:
                found.add(tuple(acc))
                return
            for j in range(start, hi - (n - i - 1)):
                if left.get(want[j], 0):
                    left[want[j]] -= 1
                    acc.append(j)
                    fit(left, i + 1, j + 1, acc)
                    acc.pop()
                    left[want[j]] += 1
        for b in bag:
            if len(b) == n:
                fit(collections.Counter(b), 0, lo, [])
        found = {t for t in found if "".join(sorted(want[j] for j in t)) in bag}
    yield from sorted(found)


def _match_container(node, want, got):
    outer, inner = parts_of(node)
    for n in sorted(lengths(inner) or range(1, len(want))):
        for k in range(1, len(want) - n):
            trial = dict(got)
            if (match(inner, want[k:k + n], trial) is not None
                    and match(outer, want[:k] + want[k + n:], trial) is not None):
                got.update(trial)
                return True
    if _scatters(node):
        # A selection (or a bare leaf) matches exactly the strings values() gives, so ask
        # values() once: the combinations whose letters are not among them fail without
        # a match() each, which re-ran values() on every one (C(14,7) of them).
        gives = bag = None
        if not inner.get("unchecked") and (inner.get("op") is None or inner.get("op") in SELECT):
            try:
                gives = values(inner)
            except (_NeedTarget, WordplayError):
                gives = None
        if gives is None and not inner.get("unchecked"):
            try:
                bag = _bag(inner)
            except (_NeedTarget, WordplayError, KeyError, IndexError, TypeError):
                bag = None
        for n in sorted(lengths(inner) or range(2, len(want))):
            for pos in _scatter_positions(want, n, gives, bag):
                trial = dict(got)
                rest = "".join(c for j, c in enumerate(want) if j not in pos)
                if (match(inner, "".join(want[j] for j in pos), trial) is not None
                        and match(outer, rest, trial) is not None):
                    got.update(trial)
                    return True
    return False
