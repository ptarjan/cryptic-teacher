"""Whether a wordplay tree gives its answer: evaluate(), which refuses one that does not, the checks of each op, and
diagnose(), which words the refusal for the model to act on.

Split off tools/wordplay.py unchanged, which imports every name back. Nothing here imports it. A test that patches a
name moved here patches it here: the functions beside it look it up in this module.
"""
import collections
import copy
import functools
import re
import unicodedata
from pathlib import Path

import az_letters
from wordplay_parse import ARITY, NAMES, SELECT, WordplayError, fodder_pool, letters, parts_of, render
from wordplay_values import _NeedTarget, _bag, _scatters, _spoon_sound, leaf_letters, lengths, lettered, match, values


def _gives(node):
    try:
        vs = sorted(values(node), key=lambda v: (len(v), v))
    except _NeedTarget:
        b = sorted(_bag(node))
        return f"the letters {b[0]}" if len(b) == 1 else "letters in some order"
    except WordplayError:
        return "too many readings"
    if not vs:
        return "nothing"
    return vs[0] if len(vs) == 1 else " or ".join(vs[:4]) + (" …" if len(vs) > 4 else "")


def merge_hidden_leaves(pieces):
    """One leaf for the plain leaves of a `+` list under hid(): their clue words joined (a hidden word runs
    across words), or, for cross-references and numerals ([24D]FLAT + [10]MATES), the words they stand for
    in `gives`. None when a piece is anything else, or a looked-up word (a hidden word reads printed letters)."""
    if len(pieces) < 2 or any("op" in p or not p.get("words") for p in pieces):
        return None
    if all("gives" not in p for p in pieces):
        merged = {"words": " ".join(p["words"] for p in pieces)}
    elif all(re.search(r"\d", str(p["words"])) and p.get("gives") for p in pieces):
        merged = {"words": " ".join(p["words"] for p in pieces), "gives": "".join(p["gives"] for p in pieces)}
    else:
        return None
    if "at" in pieces[0]:
        merged["at"] = pieces[0]["at"]
    return merged


def _hid_over_reversal_hint(node, want):
    """hid(rev(words)) for a word hidden backwards: hid() takes a leaf, so the reversal goes round the hidden
    word, rev<indicator>(hid<indicator>([words])). Named only when that reading gives `want`."""
    parts = parts_of(node)
    if node.get("op") != "hidden" or len(parts) != 1 or parts[0].get("op") != "reversal":
        return None
    rev = parts[0]
    kids = parts_of(rev)
    if len(kids) != 1:
        return None
    kid = kids[0]
    if kid.get("op") == "charade":
        kid = merge_hidden_leaves(parts_of(kid))
    if not kid or "op" in kid:
        return None
    new = {**rev, "parts": [{**node, "parts": [kid]}]}
    try:
        if match(new, want) is None:
            return None
    except (_NeedTarget, WordplayError):
        return None
    return (f"hid() takes a leaf, so a word hidden backwards is {render(new)}: write the hid() inside "
            f"the rev(), with the reversal word as rev()'s indicator")


def _hint(node, want):
    """A one-sentence correction for two common right-parse-written-wrong shapes, or None:
    a selection or hidden word over a `+` run (the op applies to the run's letters, not
    to each word), and a spoonerism whose words are wrapped in sound()."""
    op, parts = node.get("op"), parts_of(node)
    if op == "hidden":
        said = _hid_over_reversal_hint(node, want)
        if said:
            return said
        if len(parts) == 1 and "op" not in parts[0] and not parts[0].get("gives") and len(want) > 2 \
                and want in letters(parts[0].get("words"))[::-1] and want not in letters(parts[0].get("words")):
            return (f"hid() reads forwards only: {want} is hidden BACKWARDS in these words, so write "
                    f"rev<reversal word>(hid<hidden-word indicator>([those words])), the reversal word as "
                    f"rev()'s indicator (hid() has no reading of its own for it)")
    if op in SELECT + ("hidden",) and len(parts) == 1 and parts[0].get("op") == "charade":
        pieces = parts_of(parts[0])
        name = NAMES[op]
        if op == "hidden":
            merged = merge_hidden_leaves(pieces)
            if merged:
                new = {**node, "parts": [merged]}
                try:
                    ok = match(new, want) is not None
                except (_NeedTarget, WordplayError):
                    ok = False
                if ok:
                    return f"hid() takes one leaf, so a hidden word across words is {render(new)}"
            return f"hid() takes one leaf, not a + list: put the words in one [bracket]"
        new = {**node, "parts": pieces}
        try:
            ok = match(new, want) is not None
        except (_NeedTarget, WordplayError):
            ok = False
        if ok:
            return f"{name}() over a + list works on the joined letters; commas apply it to each word: {render(new)}"
        return f"{name}() over a + list works on the joined letters; commas apply it to each word: {name}(a, b, c)"
    if op == "spoonerism" and "spelt" not in node and any(p.get("op") == "homophone" for p in parts):
        inner = [parts_of(p)[0] if p.get("op") == "homophone" else p for p in parts]
        if (len(inner) == 2 and all("op" not in p and leaf_letters(p) != want for p in inner)
                and _spoon_sound(" ".join(leaf_letters(p) for p in inner), want)):
            return (f"spoon() swaps the starts of its two words itself, so give it the clue words "
                    f"and the spelling heard, not sound(): {render({**node, 'parts': inner, 'spelt': want})}")
        return ("spoon() swaps the starts of its two words itself, so give it the clue words "
                "and the spelling heard, not sound(): spoon(a, b, SPELT)")
    return None


def _seam_hint(node, want):
    """A charade whose pieces each give one string and join one letter over or under the answer: say which
    letter and where (HONEY + YTRAP is HONEYYTRAP, the answer HONEYTRAP: a letter doubled at the join), so the
    model changes the piece that is wrong and not the whole parse. Not mended in code: either side could be
    the slip. None unless exactly one letter is the difference."""
    pieces = parts_of(node)
    try:
        got = [next(iter(values(p))) if len(values(p)) == 1 else None for p in pieces]
    except (WordplayError, _NeedTarget):
        return None
    if len(pieces) < 2 or None in got:
        return None
    joined = "".join(got)
    bounds, at = [], 0
    for g in got:
        at += len(g)
        bounds.append(at)
    for i in range(len(joined)):
        if len(joined) == len(want) + 1 and joined[:i] + joined[i + 1:] == want:
            who = [render(p) for p, hi in zip(pieces, bounds) if hi - len(got[bounds.index(hi)]) <= i < hi]
            return (f"{render(node)} gives {joined}, one letter too many for {want}: the extra {joined[i]} "
                    f"is in {who[0]} (or the piece next to it repeats it); cut it from the piece whose letters "
                    f"are not its clue word's own")
        if len(joined) + 1 == len(want) and joined[:i] + want[i] + joined[i:] == want:
            near = [render(p) for p, hi in zip(pieces, bounds) if hi == i or hi - len(got[bounds.index(hi)]) == i]
            return (f"{render(node)} gives {joined}, one letter short of {want}: {want[i]} is missing at "
                    f"letter {i + 1}" + (f", at the join of {' and '.join(near)}" if near else "") +
                    "; a piece lacks it or a piece is missing")
    return None


def _hidden_looked_up_hint(node, want):
    """hid() over a leaf whose filed letters are a looked-up word ([US state]IDAHO): a hidden word reads the
    clue's own printed letters, so the answer sits in no printed word and the hid() is the slip."""
    parts = parts_of(node)
    if node.get("op") != "hidden" or len(parts) != 1 or "op" in parts[0] or not parts[0].get("gives"):
        return None
    lf = parts[0]
    if re.search(r"\d", str(lf.get("words"))) or letters(lf.get("words")) == letters(lf["gives"]):
        return None
    printed = letters(lf.get("words"))
    if want in printed and lf["gives"] != want and lf["gives"] not in printed:
        # the answer's own letters are printed in the leaf's words and the filed letters are not: a slip
        # in copying the run out, not a looked-up word
        return (f"hid() reads the letters printed in the clue: {lf.get('words')!r} prints {want}, not "
                f"{lf['gives']}; write {render({**node, 'parts': [{**lf, 'gives': want}]})}")
    if lf["gives"] == want:
        return (f"hid() reads the letters printed in the clue, and {lf.get('words')!r} does not print {want}: "
                f"hide it in the words the clue prints, or take it as a plain leaf ({render(lf)}) and drop the hid()")
    return (f"hid() reads the letters printed in the clue, and {lf.get('words')!r} does not print {want}: "
            f"{lf['gives']} is a word you looked up, so no hidden word. Take {want} from {lf['gives']} with "
            f"first(), last() or del() over {render(lf)}, or write the printed words in the hid() leaf")


#: A figure a scan prints for the letter it looks like.
_DIGIT_LOOKALIKES = {"1": "IL", "0": "O", "5": "S", "8": "B", "2": "Z"}


def _digit_slip_hint(node, short):
    """The OCR fix for an anagram fodder holding a figure (it gives no letters) when the letters the
    anagram lacks are what that figure looks like: 'A1' for 'AI'. None when no figure matches."""
    for leaf in fodder_pool(node).get("parts") or [fodder_pool(node)]:
        for word in str(leaf.get("words") or "").split():
            for i, ch in enumerate(word):
                if short and ch in _DIGIT_LOOKALIKES and short in _DIGIT_LOOKALIKES[ch]:
                    return (f"{word!r} holds the figure {ch}, which gives no letters, and {short} is what it "
                            f"looks like: if the clue prints {short} there (an OCR slip), give the entry "
                            f"printedClue with {word[:i] + short + word[i + 1:]!r} for {word!r}, and write "
                            f"the fodder with the letter")
    return None


def diagnose(node, want):
    """The deepest node that fails to give its share of `want`, in words."""
    op = node.get("op")
    hint = _hint(node, want)
    if hint:
        return hint
    ls = lengths(node)
    hint = _container_reversed_hint(node, want) or _charade_container_hint(node, want) or _repeat_count_hint(node, want) or _hidden_looked_up_hint(node, want)
    hint = hint or _surplus_piece_hint(node, want) or _leaf_trim_hint(node, want)
    hint = hint or _container_inner_hint(node, want) or _partial_reversal_hint(node, want)
    if hint:
        return hint
    if op == "charade" and all(lengths(p) and len(lengths(p)) == 1 for p in parts_of(node)):
        sizes = [next(iter(lengths(p))) for p in parts_of(node)]
        if sum(sizes) == len(want):
            at = 0
            for p, n in zip(parts_of(node), sizes):
                if match(p, want[at:at + n]) is None:
                    return diagnose(p, want[at:at + n])
                at += n
    if op == "reversal" and (not ls or len(want) in ls):
        child = parts_of(node)[0]
        if "op" not in child and leaf_letters(child) == want:
            return (f"{render(child)} already reads {want}, but a leaf gives its letters "
                    f"before the reversal: write {render({**child, 'gives': want[::-1]})} inside rev()")
        return diagnose(child, want[::-1]) + " (inside the reversal, read backwards)"
    if op == "palindrome":
        if want != want[::-1]:
            return f"{render(node)}: {want} does not read the same backwards"
        real = lettered(parts_of(node))
        return diagnose(real[0] if len(real) == 1 else {"op": "charade", "parts": real}, want)
    if op == "composite":
        fodder, minus = parts_of(node)
        try:
            bags, taken = _bag(fodder), values(minus)
        except (WordplayError, _NeedTarget) as e:
            return str(e)
        if not bags or not taken:
            return f"{render(node)} gives no letters"
        bag, m = min(bags, key=len), min(taken, key=len)
        extra = "".join(sorted((_count(bag) - _count(want + m)).elements()))
        short = "".join(sorted((_count(want + m) - _count(bag)).elements()))
        return (f"{render(node)}: the fodder has the letters {bag}, which must be the answer {want} "
                f"plus the letters taken out ({m}), {len(want + m)} in all" +
                (f"; the fodder has {extra} to spare" if extra else "") +
                (f"; it lacks {short}" if short else ""))
    if op == "anagram":
        try:
            bags = _bag(fodder_pool(node))
        except WordplayError as e:
            return str(e)
        if not bags:
            return _gives_nothing(fodder_pool(node))
        bag = min(bags, key=len)
        extra = "".join(sorted((_count(bag) - _count(want)).elements()))
        short = "".join(sorted((_count(want) - _count(bag)).elements()))
        slip = _digit_slip_hint(node, short)
        if slip:
            return (f"{render(node)} has the letters {bag}; the answer needs an anagram of {want} here "
                    f"(it lacks {short}): {slip}")
        return (f"{render(node)} has the letters {bag}; the answer needs an anagram of {want} "
                f"here" + (f" (the fodder has {extra} to spare" if extra else " (") +
                (f"{'; ' if extra else ''}it lacks {short})" if short else ")") +
                (f": one letter swapped. If the clue prints {extra} where the anagram needs {short} (an OCR "
                 f"slip: m/rn, o/u, I/l), give the entry printedClue with that letter corrected; otherwise "
                 f"the fodder is the wrong words" if len(extra) == 1 == len(short) else ""))
    seam = _seam_hint(node, want) if op == "charade" else None
    if seam:
        return seam
    seam = _leaf_trim_hint(node, want, choice=True)    # after the join messages, which name the letter exactly
    if seam:
        return seam
    msg = f"{render(node)} gives {_gives(node)}; the answer needs {want} here"
    if op is None and leaf_letters(node)[::-1] == want:
        msg += (f". {leaf_letters(node)} reads backwards: a leaf's letters come before any "
                f"operation, so write rev<indicator>(...) round it")
    elif ls and len(want) not in ls:
        msg += f" ({'/'.join(map(str, sorted(ls)))} letters against {len(want)})"
    return msg


def _tree_gives(node, want):
    try:
        return match(node, want) is not None
    except (WordplayError, _NeedTarget, IndexError, KeyError, TypeError, ValueError):
        return False


def _surplus_piece_hint(node, want):
    """[A] + [way]LANE round PT for PLANET: the charade is the answer once one piece is cut. Named only
    when exactly one piece, anywhere in `node`, can be cut (a charade keeps two or more) to make it give
    `want`; the message says to cut it and leave its clue words to the definition or as link words."""
    if node.get("op") is None:
        return None
    found = []
    for k, n in enumerate(_walk(node)):
        parts = n.get("parts") or []
        if n.get("op") != "charade" or len(parts) < 2:
            continue
        for i in range(len(parts)):
            new = copy.deepcopy(node)
            m = _walk(new)[k]
            del m["parts"][i]
            if len(m["parts"]) == 1:
                only = m["parts"][0]
                m.clear()
                m.update(only)
            if _tree_gives(new, want):
                found.append(parts[i])
    if len(found) != 1:
        return None
    return (f"{render(node)} gives {_gives(node)}, but the piece {render(found[0])} is surplus: without it "
            f"the wordplay gives {want}. Cut it from the wordplay; if its clue word only links or points "
            f"at the definition, it is a link word and needs no leaf")


def _no_word_leaf(leaf):
    """The validator's own test (validate_shape_leaf.leaf_is_no_word) of a leaf this module would suggest: a cut
    that leaves letters that are no word (DEFENCE cut to DEFECE) is no advice. Imported where used: the
    validator imports this module."""
    from validate_shape_leaf import leaf_is_no_word
    return leaf_is_no_word(leaf)


def _leaf_trim_hint(node, want, choice=False):
    """[article]AN in ins(MINE, AN) for MAINE: one leaf's letters are one letter too long. Every leaf that,
    with one letter dropped (an end, or inside: [cube]DICE -> DIE), makes `node` give `want` is named; one
    candidate is said plainly; two or three (`choice`) as a choice, since only the clue word's meaning picks one."""
    if node.get("op") is None:
        return None
    found, seen = [], set()
    for k, n in enumerate(_walk(node)):
        g = str(n.get("gives") or "")
        if n.get("op") is not None or len(g) < 2 or not g.isalpha():
            continue
        for i in range(len(g)):
            short = g[:i] + g[i + 1:]
            if (k, short) in seen:
                continue
            seen.add((k, short))
            new = copy.deepcopy(node)
            _walk(new)[k]["gives"] = short
            if _tree_gives(new, want) and not _no_word_leaf({**n, "gives": short}):
                where = "end" if i == len(g) - 1 else "start" if i == 0 else f"inside, its {g[i]}"
                found.append((n, short, where))
    if not found or len(found) > 3 or (len(found) > 1 and not choice):
        return None
    if len(found) == 1:
        n, short, where = found[0]
        from validate_shape_leaf import attested_cut
        if not attested_cut(n.get("words"), short):
            g = str(n["gives"])
            extra = next(g[i] for i in range(len(g)) if g[:i] + g[i + 1:] == short)
            return (f"{render(node)} gives {_gives(node)}; the answer needs {want} here. {render(n)} has a letter "
                    f"that does not fit, its {extra}, and {short} is no known way to write {str(n.get('words'))!r}, "
                    f"so nothing is cut: give the letters those clue words mean, or if another piece is the one "
                    f"that brings the {extra}, take that piece out")
        return (f"{render(node)} gives {_gives(node)}; the answer needs {want} here. It would give it with "
                f"{render(n)} shortened at its {where} to {short}: write {render({**n, 'gives': short})} if that "
                f"is what the clue word means, else another piece is wrong")
    opts = " or ".join(render({**n, "gives": short}) for n, short, _ in found)
    return (f"{render(node)} gives {_gives(node)}; the answer needs {want} here. One leaf is a letter too long: "
            f"write {opts}, whichever is what its clue word means (if neither is, another piece is wrong)")


def _container_inner_hint(node, want):
    """ins(SCARCE, F) for SCARFACE: the outer piece is right, the answer is that piece with a run of letters
    dropped in (SCAR + FA + CE), and the inner piece gives other letters or a different count. Names the run the
    answer needs inside, so the model re-reads the inner clue words for it and not the whole parse. Quiet when the
    outer gives several strings, no position fits, or more than three runs do."""
    parts = parts_of(node)
    if node.get("op") != "container" or len(parts) != 2 or _scatters(node):
        return None
    outer, inner = parts
    try:
        outs = values(outer)
    except (WordplayError, _NeedTarget):
        return None
    if len(outs) != 1:
        return None
    o = next(iter(outs))
    need = len(want) - len(o)
    if need < 1 or len(o) < 2:
        return None
    runs = {want[i:i + need]: i for i in range(1, len(o)) if want[:i] == o[:i] and want[i + need:] == o[i:]}
    if not runs or len(runs) > 3:
        return None
    return (f"{render(node)} gives {_gives(node)}; with {render(outer)} outside, the answer {want} needs "
            f"{' or '.join(runs)} inside it, but {render(inner)} gives {_gives(inner)}: write the inner piece "
            f"so it gives {' or '.join(runs)} (re-read its clue words), or another piece is wrong")


def _partial_reversal_hint(node, want):
    """rev(FELT) for LEFT: the answer is the leaf with only a stretch of it turned round (FEL to LEF), which rev()
    cannot say (it turns the whole leaf); sub<indicator>(leaf, FEL, LEF) can. Named only when the leaf is a plain
    lettered leaf and one stretch of two or more letters, turned, makes `want`."""
    parts = parts_of(node)
    if node.get("op") != "reversal" or len(parts) != 1 or "op" in parts[0]:
        return None
    x = leaf_letters(parts[0])
    if len(x) != len(want) or x == want or x[::-1] == want:
        return None
    lo = next(i for i in range(len(x)) if x[i] != want[i])
    hi = max(i for i in range(len(x)) if x[i] != want[i])
    if hi <= lo or x[lo:hi + 1][::-1] != want[lo:hi + 1]:
        return None
    seg = x[lo:hi + 1]
    ind = " ".join(i.get("text", "") for i in node.get("indicators") or []) or "indicator"
    return (f"rev<{ind}> turns the whole of {render(parts[0])}, but {want} is {x} with only {seg} turned round "
            f"(needs {want}): write "
            f"sub<{ind}>({render(parts[0])}, {seg}, {seg[::-1]}), keeping the clue words for the turning as the indicator")


def _container_reversed_hint(node, want):
    """ins(LATE, CO) for LOCATE: one argument reads backwards in the answer (LATE round OC), which
    only rev<indicator>(...) round it can say. Named only when exactly one argument, reversed, makes the
    container give `want`."""
    parts = parts_of(node)
    if node.get("op") != "container" or len(parts) != 2:
        return None
    ok = []
    for i in (0, 1):
        new = copy.deepcopy(node)
        new["parts"][i] = {"op": "reversal", "parts": [new["parts"][i]]}
        try:
            if match(new, want) is not None:
                ok.append(i)
        except (WordplayError, _NeedTarget, IndexError, KeyError, TypeError):
            pass
    if len(ok) != 1:
        return None
    arg = render(parts[ok[0]])
    msg = (f"{render(node)} gives the answer {want} only with {arg} read backwards: write "
           f"rev<indicator>({arg}) as that argument, with a reversal word from the clue as its indicator")
    leaf = parts[ok[0]]
    if "op" not in leaf and leaf.get("words") and len(letters(leaf.get("gives") or "")) == 2:
        # 3 of the 61 still-failing refusals on 11-16 were CO written where OC (the officer
        # commanding) is the abbreviation: no reversal word exists, the letters just run the other way
        back = letters(leaf["gives"])[::-1]
        msg += (f". If no clue word reverses it, the clue's own abbreviation is the other way round: "
                f"write [{leaf['words']}]{back} as a plain leaf (no rev) in its place")
    return msg


_TIMES = re.compile(r"\b(three|thrice|triple|treble|trebled|tripled|four|quadruple|five)\b", re.I)


def _charade_container_hint(node, want):
    """[cold]C + [New York]NY for EMERGENCY (EMERGE, then C inside NY): two neighbouring pieces that only give
    the answer with one inside the other. Named only when exactly one such container does it; the
    container word is the clue's to supply."""
    parts = parts_of(node)
    if node.get("op") != "charade" or len(parts) < 2:
        return None
    found = []
    for i in range(len(parts) - 1):
        for outer, inner in ((i, i + 1), (i + 1, i)):
            box = {"op": "container", "parts": [copy.deepcopy(parts[outer]), copy.deepcopy(parts[inner])]}
            new = box if len(parts) == 2 else {**node, "parts": [*parts[:i], box, *parts[i + 2:]]}
            try:
                ok = match(new, want) is not None
            except (WordplayError, _NeedTarget, IndexError, KeyError, TypeError):
                ok = False
            if ok:
                found.append((outer, inner))
    if len(found) != 1:
        return None
    o, n = found[0]
    return (f"{render(node)} gives {_gives(node)}, but {render(parts[n])} goes inside {render(parts[o])}: write "
            f"ins<indicator>({render(parts[o])}, {render(parts[n])}) in place of those two pieces, with a "
            f"container word from the clue as its indicator")


def _repeat_count_hint(node, want):
    """rep<three times>(CHA) is CHA twice: rep() doubles its piece and no more. A piece written three or
    more times is the piece, then rep<again>(piece), the doubling after it."""
    if node.get("op") != "repeat" or not any(_TIMES.search(str(i.get("text", ""))) for i in node.get("indicators") or []):
        return None
    return (f"{render(node)} doubles its piece, one copy short of {want}: rep() writes a piece twice, never "
            f"three times; write the piece once, then + rep<indicator>(piece) after it")


def _gives_nothing(node):
    """The deepest node under `node` that can give no letters at all, in words
    (anagram fodder whose deletion finds no run to take out)."""
    for p in node.get("parts") or []:
        try:
            if not values(p):
                return _gives_nothing(p)
        except (_NeedTarget, WordplayError):
            pass
    if node.get("op") == "deletion":
        whole, *gones = parts_of(node)
        gone = gones[0] if len(gones) == 1 else {"op": "charade", "parts": gones}
        return (f"{render(node)} gives nothing: {render(gone)} is not letters of "
                f"{render(whole)} in order (one run, or scattered but in the same order). "
                f"Letters taken in another order are one del per piece, e.g. del(del(x, N), OT)")
    return f"{render(node)} gives no letters"


def _count(s):
    return collections.Counter(s)


#: The ops whose evaluation reads a fixed part by position, so the count must be
#: exact. The rest take their shape from elsewhere (a charade has any number, a
#: homophone may carry its spelling in `spelt`, ana() takes a charade's parts).
COUNTED = ("reversal", "repeat", "container", "deletion", "hidden", "substitution", "cycling", "move",
           "spoonerism", *SELECT)


def _check_arity(node):
    """A stored tree is not parsed, so an op filed with the wrong number of parts
    reaches the evaluator as it is; refuse it with the count it wants. An
    unchecked node stands for its `gives` and is not looked into."""
    if node.get("unchecked"):
        return
    op = node.get("op")
    parts = node.get("parts") or []
    if op in COUNTED:
        lo, hi = ARITY[op]
        if not lo <= len(parts) <= hi:
            want = str(lo) if lo == hi else f"{lo} to {hi}"
            raise WordplayError(f"{NAMES[op]}() takes {want} part(s), the tree files {len(parts)}: "
                                f"{render(node)}")
        if op == "spoonerism" and len(parts) == 1 and not (
                "op" not in parts[0] and len((parts[0].get("soundsLike") or "").split()) == 2):
            raise WordplayError(f"spoon() takes 2 to 3 part(s), the tree files 1 (a one-part spoon is a leaf whose soundsLike is the two words "
                                f"before the swap, HAD MATTER): {render(node)}")
    for p in parts:
        _check_arity(p)


def evaluate(tree, answer, explain=True):
    """{id(node): letters} with every node of `tree` giving its share of
    `answer`'s letters; raises WordplayError naming the node that breaks. `explain=False` (see gives())
    skips the diagnosis a failed match would build, for a caller that only wants pass or fail."""
    want = letters(answer)
    if any(node.get("op") == "sum" for node in _walk(tree)):
        # proved with the whole puzzle to hand (tools/letter_sums.py faults): its answer may be all figures, and it lays no letters
        if tree.get("op") != "sum" or "words" not in (parts_of(tree) or [{}])[0]:
            raise WordplayError(f"{render(tree)}: a sum is the whole wordplay, never a piece of it; write sum(...) alone")
        return {}
    if not want:
        raise WordplayError(f"this entry has no answer filed yet, so no wordplay can be checked against it: "
                            f"set `answer` to the letters {render(tree)} builds if that is the solution")
    _check_arity(tree)
    try:
        got = match(tree, want)
        if got is None:
            raise WordplayError(f"the wordplay does not give {want}" + (f": {diagnose(tree, want)}" if explain else ""))
    except _NeedTarget as e:
        raise WordplayError(f"{render(e.args[0])} sits where its letters have to be known in "
                            f"order (inside del, sub, a selection or a homophone): write the "
                            f"letters it gives as a leaf instead") from None
    except (IndexError, KeyError, TypeError) as e:
        raise WordplayError(f"the tree is not shaped as its ops need ({type(e).__name__} {e}): "
                            f"{render(tree)}") from None
    _check_ops(tree, got)
    _check_rebus(tree, want)
    _check_reverse(tree, want)
    _check_phrase(tree, want)
    return got


def gives(tree, answer):
    """True when `tree` gives `answer` (evaluate() succeeds), without building the diagnosis a miss would
    carry: the pass-or-fail probe for callers that discard the message."""
    try:
        evaluate(tree, answer, explain=False)
    except (WordplayError, KeyError, TypeError, ValueError, IndexError, StopIteration):
        return False
    return True


#: A run of capitals and figures in a reading, naming the picture's own
#: characters: H, O2, W-H-E-A-T. A word with a lower-case letter is prose.
PICTURE_TOKEN = re.compile(r"(?<![\w'’])[A-Z0-9](?:-?[A-Z0-9])*(?![\w'’])")


def _alnum(s):
    return re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFD", str(s or "")).upper())


def _in_order(token, picture):
    """`token`'s characters appear in `picture` in order (IOU in IO2U)."""
    it = iter(picture)
    return all(ch in it for ch in token)


def _check_rebus(tree, want):
    """A rebus is the whole wordplay, and its reading names characters
    the picture shows (so it reads the picture rather than restating the
    answer) without being the answer itself."""
    for node in _walk(tree):
        if node.get("op") != "rebus" or node.get("unchecked"):
            continue
        if node is not tree:
            raise WordplayError(f"{render(node)}: a rebus is the whole wordplay, "
                                f"never a piece of it; write rebus(...) alone")
        words = parts_of(node)[0].get("words")
        reading = node.get("reading") or ""
        named = PICTURE_TOKEN.findall(reading)
        if not named:
            raise WordplayError(f"{render(node)}: the reading names none of the picture's "
                                f"characters; say what it shows in its own capitals and "
                                f"figures (\"H to O\", \"P, the core of apple\")")
        missing = [t for t in named if not _in_order(_alnum(t), _alnum(words))]
        if missing:
            raise WordplayError(f"{render(node)}: the reading names {', '.join(missing)}, "
                                f"which the picture {words!r} does not show")
        if letters(reading) == want:
            raise WordplayError(f"{render(node)}: the reading is the answer; say what the "
                                f"picture shows that turns into it")


@functools.lru_cache(maxsize=1)
def _lexicon_words():
    """The words of tools/data/lexicon.tsv as capital letter strings; empty when the file is absent."""
    data = Path(__file__).resolve().parent / "data"
    path = data / "lexicon.tsv"
    if not path.exists():
        return frozenset()
    words = set()
    # lexicon_extra.tsv: words the frequency list lacks, one per line with the dictionary that attests it.
    for name in ("lexicon.tsv", "lexicon_extra.tsv"):
        extra = data / name
        if not extra.exists():
            continue
        with extra.open(encoding="utf-8", errors="ignore") as f:
            words.update(letters(line.split("\t", 1)[0]) for line in f if line[:1] != "#")
    return frozenset(words)


def _check_phrase(tree, want):
    """The answer read as a phrase ("Only females" is NO MEN, NOMEN): the whole wordplay, two or more
    clue words, and a reading that cuts the answer into capital words, each a word of the lexicon or
    one or two letters, at least one a word. One piece or all single letters says nothing a
    definition or a charade does not (a letters-only reading is a list of abbreviations: write it as
    a charade). The enumeration is the validator's: validate_shape_ops.phrase_recut."""
    for node in _walk(tree):
        if node.get("op") != "phrase" or node.get("unchecked"):
            continue
        if node is not tree:
            raise WordplayError(f"{render(node)}: a phrase reading is the whole wordplay, "
                                f"never a piece of it; write phrase(...) alone")
        leaf = parts_of(node)[0]
        reading = str(node.get("reading") or "")
        if "words" not in leaf or "op" in leaf or len(str(leaf["words"]).split()) < 2:
            raise WordplayError(f"{render(node)}: a phrase reading takes two or more clue words, "
                                f"as they are printed: phrase([Only females], \"NO MEN\")")
        pieces = reading.split()
        if len(pieces) < 2 or any(not re.fullmatch(f"[{az_letters.CAPITALS}]+", x) for x in pieces):
            raise WordplayError(f"{render(node)}: the reading is the answer cut into its words in "
                                f"capitals, two or more, spaces between: \"NO MEN\"")
        if letters(reading) != want:
            raise WordplayError(f"{render(node)}: the reading's words spell {letters(reading)}, "
                                f"not the answer {want}")
        if all(len(x) == 1 for x in pieces):
            raise WordplayError(f"{render(node)}: a reading of single letters is a list of "
                                f"abbreviations, not a phrase: write them as a charade")
        lex = _lexicon_words()
        odd = [x for x in pieces if len(x) > 2 and lex and x not in lex]
        if odd:
            raise WordplayError(f"{render(node)}: {', '.join(odd)} is no word of the lexicon: "
                                f"the reading is words, or one or two letters")


def _check_reverse(tree, want):
    """A reverse clue is the whole wordplay, and its reading spells the
    answer in pieces: two or more, capitals joined by spaces or +, whose
    letters in order are the answer (OUT + STEP for OUTSTEP). One piece is
    the answer itself and says nothing."""
    for node in _walk(tree):
        if node.get("op") != "reverse" or node.get("unchecked"):
            continue
        if node is not tree:
            raise WordplayError(f"{render(node)}: a reverse clue is the whole wordplay, "
                                f"never a piece of it; write reverse(...) alone")
        reading = node.get("reading") or ""
        pieces = [x for x in re.split(r"[\s+]+", reading) if x]
        if len(pieces) < 2 or any(x != x.upper() or not letters(x) for x in pieces):
            raise WordplayError(f"{render(node)}: the reading is the answer's pieces in capitals, "
                                f"two or more joined by spaces or +: \"OUT + STEP\"")
        if letters(reading) != want:
            raise WordplayError(f"{render(node)}: the reading's pieces spell {letters(reading)}, "
                                f"not the answer {want}")


def _walk(node):
    out = []

    def go(n):  # a list, not a generator: nested yields cost per level
        out.append(n)
        for p in n.get("parts") or ():
            go(p)
    go(node)
    return out


def _spells_in_order(parts, want):
    """Whether `parts` read as a plain charade can give `want`: match() may
    have placed an insertion so the anagram above it looks like it moves
    letters, when another placement spells the answer with none moved."""
    ops = {n.get("op") for p in parts for n in _walk(p) if n.get("parts")}
    if "container" not in ops or not ops <= {"container", "charade"}:
        return False  # a deletion or the like picks its letters to fit any target
    try:
        return match({"op": "charade", "parts": parts}, want) is not None
    except (_NeedTarget, IndexError, KeyError, TypeError):
        return False


def _check_ops(node, got):
    """Steps that leave their letters as they were say nothing."""
    if node.get("unchecked"):
        return
    op = node.get("op")
    for p in node.get("parts") or []:
        _check_ops(p, got)
    if op == "anagram":
        parts = parts_of(node)
        read = "".join(got[id(p)] for p in parts) if all(id(p) in got for p in parts) else None
        if read != got.get(id(node)) and got.get(id(node)) and _spells_in_order(parts, got[id(node)]):
            read = got[id(node)]  # the match scrambled a container the fodder can give in order
        if read is not None and read == got.get(id(node)):
            raise WordplayError(f"{render(node)}: the fodder already reads "
                                f"{got[id(node)]}, so there is no anagram")
    if op == "reversal" and got.get(id(node)) and got[id(node)] == got[id(node)][::-1]:
        raise WordplayError(f"{render(node)}: {got[id(node)]} reads the same backwards, "
                            f"so the reversal does nothing")
