"""Letters cut or shifted between wordplay pieces to make the answer fit, refused on a new hint.

apply_annotations asks `refusal` of every tree it is about to land that differs from the one on file
(`mended` first puts right what has one right form). Hints already filed are not read: a sweep queued
them (tools/data/shape_reannotate/, reasons `trimmedLeaf:`).

Every rule needs positive evidence of the right shape. A reading the lookup merely lacks is never refused
by itself: most of those are sound.
"""

import copy
import re
import string

import wordplay as W
from validate_shape_base import CUT_WORDS
from validate_shape_folds import _lexicon_letters
from validate_shape_leaf import attested_cut

_DRESS = re.compile(r"^(?:a|an|the)\s+|,?\s+(?:possibly|perhaps|maybe|say|for one)$", re.I)
_POSSESSIVE = re.compile(r"['’]s\b", re.I)


def reads(words, gives, dressed=True):
    """Whether `gives` is what clue words `words` are known to write: their own letters (or those of a run of
    whole words, "a sound" SOUND), or a reading the lookup holds, with or without article and "possibly"."""
    text = str(words)
    for each in (text, _POSSESSIVE.sub("", text)):
        tokens = [W.letters(t) for t in re.split(r"[\s\-]+", each) if W.letters(t)]
        if any("".join(tokens[i:j]) == gives for i in range(len(tokens)) for j in range(i + 1, len(tokens) + 1)):
            return True
    if re.search(r"\bnot$", text, re.I) and gives == W.letters(text)[:-3] + "NT":
        return True
    return attested_cut(text, gives) or (dressed and attested_cut(_DRESS.sub("", text).strip(), gives))


_COMPASS_WORDS = frozenset("POINT QUARTER DIRECTION BEARING".split())


def _filed(words, gives):
    """`reads`, allowing what the lookup lacks only as filed: a plural's singular reading ([honours]OBE) and
    a compass point ([point]SE)."""
    if reads(words, gives) or reads(re.sub(r"s\b", "", str(words)), gives):
        return True
    return W.letters(words) in _COMPASS_WORDS and gives in ("N", "S", "E", "W", "NE", "NW", "SE", "SW")


def _nodes(tree, above=()):
    yield tree, above
    for p in tree.get("parts") or []:
        if isinstance(p, dict):
            yield from _nodes(p, (*above, tree))


def _plain(node):
    """A leaf that says its words write its letters: no op, no pick, no unchecked or redacted reading."""
    if "op" in node or not node.get("words") or any(node.get(k) for k in ("unchecked", "select", "redacted")):
        return False
    return not re.search(r"[\d$]", str(node["words"]))


def _gives(leaf):
    return W.letters(leaf["gives"] if leaf.get("gives") else leaf["words"])


def _leaves(tree):
    """[(index among all nodes, leaf, ancestors)] of the plain leaves, in tree order."""
    return [(k, n, above) for k, (n, above) in enumerate(_nodes(tree)) if _plain(n)]


def _spells(tree, answer):
    try:
        return W.gives(tree, answer)
    except (W.WordplayError, W._NeedTarget, IndexError, KeyError, TypeError, ValueError):
        return False


def _with(tree, changes):
    """A copy of `tree` whose k-th node gives changes[k], without a note that quotes the letters it gave."""
    new = copy.deepcopy(tree)
    for k, (n, _) in enumerate(_nodes(new)):
        if k in changes:
            if re.search(rf"\b{_gives(n)}\b", str(n.get("note", ""))):
                del n["note"]
            n["gives"] = changes[k]
    return new


def shifts(tree, answer):
    """Neighbouring leaves where moving one letter from one to the other makes both known readings and still
    spells the answer, neither being one as filed (S inside PETER for ST inside PEER). Each is
    (tree with the letter moved, leaf, its new letters, neighbour, its new letters)."""
    found, seen = [], set()
    leaves = _leaves(tree)
    for x, y in zip(leaves, leaves[1:]):
        for (ka, a, _), (kb, b, _) in ((x, y), (y, x)):
            ga, gb = _gives(a), _gives(b)
            if len(ga) < 2 or _filed(a["words"], ga) or _filed(b["words"], gb):
                continue
            for i, letter in enumerate(ga):
                short = ga[:i] + ga[i + 1:]
                if not reads(a["words"], short, dressed=False):
                    continue
                for j in range(len(gb) + 1):
                    long = gb[:j] + letter + gb[j:]
                    key = (ka, short, kb, long)
                    if key in seen or not reads(b["words"], long, dressed=False):
                        continue
                    seen.add(key)
                    new = _with(tree, {ka: short, kb: long})
                    if _spells(new, answer):
                        found.append((new, a, short, b, long))
    return found


#: an indicator that also says a letter goes or a word counts twice ("Half-hearted", "one of the
#: disunited", "repeated helpings of")
_CUTTING = CUT_WORDS | frozenset("missing one less without headless endless endlessly heartless repeated".split())


def _cuts(anagram, above):
    """Whether something may take a letter from this anagram's fodder: two indicators on it, or a word that
    cuts on its own or on an op above it ("Endless, asinine rubbish")."""
    texts = lambda n: [str(i.get("text", "")) for i in n.get("indicators") or [] if isinstance(i, dict)]
    return len(texts(anagram)) > 1 or any(w in _CUTTING for n in above for t in texts(n)
                                          for w in re.split(r"[\s\-,]+", t.lower()))


def cut_fodder(tree):
    """Anagram fodder that is its clue words' own letters with one cut or added, and no known reading of them
    ([paints] filed as PINTS). Each is (node index, leaf, the words' own letters)."""
    found = []
    for k, leaf, above in _leaves(tree):
        inside = next((n for n in reversed(above) if n.get("op") != "charade"), None)
        if not inside or inside.get("op") != "anagram" or _cuts(inside, above) \
                or any(n.get("op") in ("repeat", "deletion", "substitution", "composite") for n in above):
            continue
        gives, own = _gives(leaf), W.letters(leaf["words"])
        longer, short = sorted((gives, own), key=len, reverse=True)
        if len(longer) - len(short) != 1 or len(short) < 3 or reads(leaf["words"], gives):
            continue
        if any(longer[:i] + longer[i + 1:] == short for i in range(len(longer))):
            found.append((k, leaf, own))
    return found


def split_words(tree):
    """A word a move indicator rearranges, filed as two pieces (LIDO as IDO plus a separate L): inside a
    cycling, a leaf that is no known reading of its words becomes one with its one-letter neighbour's letter.
    Each is (leaf, neighbour, the word)."""
    found = []
    leaves = _leaves(tree)
    for x, y in zip(leaves, leaves[1:]):
        for (_, a, above), (_, b, _) in ((x, y), (y, x)):
            ga, gb = _gives(a), _gives(b)
            if len(gb) != 1 or len(ga) < 2 or not any(n.get("op") in ("cycling", "move") for n in above) \
                    or reads(a["words"], ga):
                continue
            whole = sorted({ga[:i] + gb + ga[i:] for i in range(len(ga) + 1)})
            found += [(a, b, w) for w in whole if reads(a["words"], w)]
    return found


def cut_spoonerism(tree):
    """Spoonerism pieces that are no word, one letter short of a reading of their words and no reading
    themselves (PUL for PULL, CORT for COURT): what is swapped is words, so the piece is the whole word. Each is
    (node index, leaf, [the longer readings])."""
    found, lexicon = [], _lexicon_letters()
    for k, leaf, above in _leaves(tree):
        if not any(n.get("op") == "spoonerism" for n in above):
            continue
        gives = _gives(leaf)
        if not lexicon or gives.lower() in lexicon or reads(leaf["words"], gives):
            continue
        longer = {gives[:i] + c + gives[i:] for i in range(len(gives) + 1) for c in string.ascii_uppercase}
        if known := sorted(w for w in longer if reads(leaf["words"], w)):
            found.append((k, leaf, known))
    return found


def mended(tree, answer, fodder=True):
    """(`tree` with what has one right form put right, what was done as strings): a letter moved back to the
    neighbour it came from, when one such move exists and leaves three or more letters on both sides (a
    shorter reading, UNA and RM for UN and ARM, is too easily a chance one: refused instead), and fodder or
    a spoonerism piece given its whole word when the tree then spells the answer."""
    done = []
    moves = shifts(tree, answer)
    if len(moves) == 1 and min(len(moves[0][2]), len(moves[0][4])) >= 3:
        tree, a, short, b, long = moves[0]
        done.append(f"[{a['words']}] {short} and [{b['words']}] {long}")
    for k, leaf, own in cut_fodder(tree) if fodder else []:
        new = _with(tree, {k: own})
        if _spells(new, answer):
            tree, done = new, [*done, f"[{leaf['words']}] {own}"]
    for k, leaf, known in cut_spoonerism(tree):
        new = _with(tree, {k: known[0]}) if len(known) == 1 else None
        if new and _spells(new, answer):
            tree, done = new, [*done, f"[{leaf['words']}] {known[0]}"]
    return tree, done


def messages(found):
    """findings() as one refusal."""
    return "; ".join(f"{rule}: {said}" for rule, each in found.items() for said in each)


def findings(tree, answer, fodder=True):
    """{rule: [message naming the piece and the reading that fits]} for `tree`; rules that found nothing
    are absent. `fodder=False` leaves anagram fodder alone: a preamble puzzle's gimmick or a declared setter's
    error changes it."""
    out = {}
    for _, a, short, b, long in shifts(tree, answer):
        out.setdefault("shiftedLetter", []).append(
            f"[{a['words']}] gives {_gives(a)}, which it is no known way to write, and [{b['words']}] gives "
            f"{_gives(b)}: a letter has moved between the two. Write [{a['words']}]{short} and "
            f"[{b['words']}]{long}")
    for _, leaf, own in cut_fodder(tree) if fodder else []:
        out.setdefault("cutFodder", []).append(
            f"anagram fodder [{leaf['words']}] is filed as {_gives(leaf)}, but those words are {own}: fodder is "
            f"its words' own letters, so a letter that goes is a deletion with its own indicator, else the "
            f"fodder is other words")
    for a, b, word in split_words(tree):
        out.setdefault("splitWord", []).append(
            f"[{a['words']}] is {word}, filed as {_gives(a)} with the {_gives(b)} as a piece of its own: write "
            f"[{a['words']}]{word} whole and move its letter with the op the indicator names")
    for _, leaf, known in cut_spoonerism(tree):
        out.setdefault("cutSpoonerism", []).append(
            f"Spoonerism piece [{leaf['words']}] is filed as {_gives(leaf)}, short of {' or '.join(known)}: "
            f"give the whole word that is swapped, and in `spelt` the letters the swap makes")
    return out
