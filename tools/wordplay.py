#!/usr/bin/env python3
"""A clue's wordplay as one line the model writes, and the tree a puzzle stores.

The model writes an expression; `parse` turns it into the stored tree,
`evaluate` works out the letters at every node and refuses a tree whose
letters are not the answer, and `render` writes a tree back as the expression.

Grammar
-------
    [clue words]LETTERS   a leaf: these clue words give LETTERS, before any
                          operation on them (papers gives ID; rev makes DI)
    [clue words]          a leaf whose letters are the words as written
                          (anagram fodder, hidden-word text)
    [in#2]                the second "in" in the clue; #n picks a repeat (an
                          indicator the clue prints twice is written <in#1> or
                          <in#2>, never bare, when it could sit at either)
    LETTERS               letters with no clue words (a preamble's piece, or
                          the letters a del/sub indicator names: del(x, H))
    A + B                 a charade, in answer order, pieces side by side (ins
                          only where one piece is cut open by another). Every
                          clue piece that gives letters is a term: none is left
                          out (inside ana() they are the fodder's parts)
    op<indicator>(...)    an operation; <indicator words> follow the op they
                          signal, one <...> per phrase; `+<under>` is an
                          indicator on the charade. Every op but + needs its
                          indicator: no clue word signals it, the op is not there. Three
                          exceptions, each said in the leaf's note: a word that itself
                          means "in X" ("tinned" is in a CAN) is a bare ins([tinned]CAN, x),
                          note "tinned means in a can" ('in', then the letters the leaf
                          gives: [shipped]SS is "shipped means in an SS"); and, only in these sources and years
                          UNSIGNALLED_SPANS
                          where every other clue word is the definition or a link, a bare
                          ana([the fodder]) for the whole answer, note "no word signals the
                          shuffle; setters of the day left that out" ("Dry aim of many" MYRIAD).
                          That fodder is the clue's words as printed: a synonym, an
                          abbreviation or a deletion's leftover with no signal word is
                          `withheld`, never this note; and, only in
                          UNSIGNALLED_SOUND_SPANS
                          a bare sound([words]HEARD, SPELT) for the whole answer, the other
                          words the definition or a link, note "no word signals the sound;
                          setters of the day left that out" ("Desert pass?" GOBI)
    ana(x)                anagram of x's letters; ana(x + y + z) shuffles several
                          of the clue's own pieces as one pool. A single letter, a
                          pick at the answer's end, an abbreviation or a synonym
                          is spelt beside it, ana(x) + N, never scrambled in
                          (unless its clue word stands between the fodder words,
                          "This fine gift may be exchanged": F is fodder, ana(This + [fine]F +
                          gift): the pool is the clue's words in order)
                          A short word next to the indicator may be fodder:
                          the fodder's letter count must equal what the
                          anagram makes. A joining word inside the fodder
                          ('and' in gale and waves) is no fodder: two leaves,
                          ana(gale + waves), joined by a plain `+` (never `+<and>`,
                          never a comma: ana takes ONE argument). A possessive 's is no letter
                          (Croatian's: [Croatian's]CROATIAN)
    rev(x)                x backwards; an indicator naming a stretch (last pair
                          of, first three, half) turns only that stretch, 2+
                          letters: rev<last pair of>([mini vehicles]KARTS) for KARST.
                          A leaf under rev() gives its word forwards, never pre-turned,
                          and rev() wraps only the piece it turns: [Use a browser]SURF
                          + rev<looking up>([link]TIE), never rev(TIE + FRUS)
    rep(x)                x twice (leaf gives one copy): rep<twice>([boy]AL) for ALAL
    ins(outer, inner)     inner put inside outer (the answer decides where)
    del(from, removed)    removed taken out of from (the answer decides where):
                          one run, or scattered in the same order
                          (del([Equably], [by]BY) for EQUAL)
    hid(x)                letters hidden in x's words, ONE leaf of all the clue words
                          the run crosses (never a comma list): hid([say no before]YNOBE),
                          or hid([say no before]) to let the answer pick them
    sound(x, SPELT)       x sounds like SPELT, the letters entered. x is ONE leaf
                          naming the word said aloud: sound<ind>([clue words]HEARD,
                          SPELT). Leaves side by side (a dash or "has to" between)
                          are merged for you; over a step (first, del, hid, or a
                          charade with an indicator) write ONE leaf holding the
                          step's letters, never the step inside sound()
    spoon(a, b)           a and b with their first consonants swapped (written
                          letters); spoon(a, b, SPELT) when the swap is by sound,
                          SPELT the letters entered. Never put sound() round a
                          Spoonerism: spoon<Spooner's>([marry]MARRY, [fan]FAN, FERRYMAN)
    sub(x, OLD, NEW)      OLD in x replaced by NEW
    cyc(x)                x with letters moved from one end to the other
    move(x, MOVED)        MOVED, one run of x's letters, taken out and put back
                          elsewhere in x (the answer decides where), one step:
                          move<dropping>([England]ALBION, [ball]O) for ALBINO,
                          never ALBION + O with the first O deleted
    [$$$$$$]KNIGHT=N      a redacted word (a run of $) of which the wordplay takes an
                          abbreviation or initial: the hidden word, then the letters it gives
                          (the hidden word has as many letters as the run has marks)
    pal(x)                x, which reads the same backwards; pal() with no x
                          when the answer itself is all the wordplay
    first(x) last(x) middle(x) outer(x) alt(x) regular(x) nth(n)(x)
                          letters picked from x's words: first letter (or
                          each word's), middle letter(s) or all but the
                          ends, first and last, alternate, every 2nd/3rd, the nth.
                          x is the words picked FROM, never the pick:
                          alt<regularly>([most]) for MS, not ([most]MS). Over
                          several words it takes a comma list, never +:
                          outer<fringes of>([Argive], [Greece], [Anatolian]).
                          The indicator needs a note; the pick needs none
    cd([words])           cryptic definition: the words, no letters (a wp that
                          is one leaf is refused; no mechanism means a cd or a
                          double definition)
    comp(x, y)            composite anagram: x's letters are the answer plus y's
                          (never ana(del(...))): comp<sadly>([thirsted], [it's])
                          for DERTH
    reverse([words], "reading")
                          a reverse clue: the words read as wordplay that would
                          build the answer; "reading" spells it in the pieces,
                          capitals joined by spaces or +: reverse([What makes
                          pets], "OUT + STEP") for OUTSTEP. The whole wordplay;
                          the definition stays a `def`. Only when the reading
                          names the clue's own last words rearranged (pets ->
                          STEP); a phrase of 3+ words with no such word is
                          refused (reversePhrase): write what the words do
                          (ana, hid, charade), or cd([words]) if nothing builds
                          the answer
    phrase([words], "NO MEN")
                          the answer read as a phrase: the clue words, 2 or more,
                          mean or spell what that phrase says ("Only females" is
                          NO MEN for NOMEN, "outskirts of Coventry" is C AND Y
                          for CANDY). "reading" is the answer re-cut into words
                          in capitals; each is a word of the lexicon or one or
                          two letters, one at least a word. Never the cut the
                          enumeration prints, hyphens included: FLY OFF (3,3) as
                          "FLY OFF" is refused (so RED PLUM for a (3,4) answer
                          is always refused). Clue words that mean the answer
                          as printed are a second definition: two `def`s, each
                          with a note, no `wp` ("Dash!" / "The trout has
                          dislodged the bait"); or a charade, if each piece has
                          its own words ([Stone]HARD + [Age]TIMES). The whole
                          wordplay; the definition stays a `def`, never the same
                          words as these, &lit included (refused). Only where the
                          words are no charade, anagram or other op that builds
                          the answer
    rebus([words], "reading")
                          a picture of letters or figures, "reading" saying what
                          it shows: rebus([HIJKLMNO], "H to O") for WATER. The
                          whole wordplay; with no `def` it is the whole clue
A double definition has no wordplay: two definitions and no expression.

Unchecked nodes: a tree filed before trees were checked may hold an
`"unchecked": true` node: an op node or leaf whose `gives` is taken as
stated, its parts shown but not checked, where the old blocks could not be
rebuilt step by step (a deletion of scattered letters, a selection from a
synonym). The expression has no way to write one, so a new annotation
cannot add any.

Stored tree: a leaf is {"words", "at", "gives"?, "note"?} ({"gives"} alone
for letters with no words); an op is {"op", "indicators"?: [{"text", "at",
"pick"?, "note"?}], "parts": [...]}, with "spelt" on homophone/spoonerism and
"n" on nth. "at" is filled when `parse` is given the clue. "pick" is the copy
number the model wrote (`<in#1>`, `<in#2>`) for an indicator the clue prints
twice: the choice is the model's, where a bare word's `at` is a guess.

An anagram's parts are its fodder, one pool of letters: `ana(x + y)` stores
x and y as the anagram's own parts, never a charade under it, since nothing
is joined in order (fodder_pool, and validate_annotations refuses a charade
directly under an anagram).

Shapes that read wrongly are refused for a new annotation (validate_annotations):
join pieces in one charade, never a charade with no indicator inside a charade;
give every op that needs one its indicator word (ana, rev, ins, del, hid, sound,
first/last/...); a cryptic definition is one cd([clue words]); no clue word sits
in two leaves or indicators, or in both the definition and the wordplay (unless
&lit); a selection over several words is one op with a comma list of leaves; a
leaf that gives a stretch of its own words is the selection, deletion or hidden
word as an op; the wordplay is never one leaf; every charade piece has clue words
(a bare-letters piece belongs in a leaf of the clue word that supplies it); an
anagram's container is the outer step, ins(outer, ana(x)), not ana(ins(...)).
"""
import argparse
import clue_text
import copy
import itertools
import json
import re
import sys
import unicodedata

from wordplay_parse import (  # moved there; every name stays this module's too
    ARITY, NAMES, OPS, SELECT, SELECT_MAX, WordplayError, _ARITY_HINT, _BARE_LEAF, _CALL, _DANGLING_JOIN, _ELLIPSIS,
    _ENTITY, _JOIN_IND, _LEAF_LETTERS, _MARKS, _PREFIX_PLUS, _Parser, _SPACED_LETTERS, _STORED_SHORT, _TOKEN,
    _TRAILING_PLUS, _bare_at, _close_of, _fodder_parts, _gapped_runs, _masked, _pieces, _reordered_run, _spans,
    _split_ellipsis, _split_fodder_gap, _strip_inner_marks, _token_run, _top_level, _without_possessive,
    close_words_exist, find_at, fodder_pool, fold_marks, letters, locate, masked_replace, mend_charade_indicator,
    mend_syntax, not_in_clue, parse, parts_of, render)
from wordplay_values import (  # moved there; every name stays this module's too
    CAP, PARTS_TRIED, SLIP_FILE, _ENDS, _MIDDLE, _NeedTarget, _SCATTER, _SIZES, _SLIP_TABLE, _bag, _default_pick,
    _defaulted, _each_flipped, _each_flipped_ok, _fill, _flipped_run, _is_plain_charade, _match_composite,
    _match_container, _match_parts, _match_run, _moves, _onset, _removals, _removals_all, _scatter_positions,
    _scatters, _select, _span_flips, _span_words, _spoon_sound, _spread_in, _words, leaf_letters, lengths, lettered,
    match, run_slip, slipped_run, values)
from wordplay_check import (  # moved there; every name stays this module's too
    COUNTED, PICTURE_TOKEN, _DIGIT_LOOKALIKES, _TIMES, _alnum, _charade_container_hint, _check_arity, _check_ops,
    _check_phrase, _check_rebus, _check_reverse, _container_inner_hint, _container_reversed_hint, _count,
    _digit_slip_hint, _gives, _gives_nothing, _hid_over_reversal_hint, _hidden_looked_up_hint, _hint, _in_order,
    _leaf_trim_hint, _lexicon_words, _no_word_leaf, _partial_reversal_hint, _repeat_count_hint, _seam_hint,
    _spells_in_order, _surplus_piece_hint, _tree_gives, _walk, diagnose, evaluate, gives, merge_hidden_leaves)


def _fold(text):
    """Words only, lower case, accents off: 'T-shirts' -> 't shirts', 'ciné' -> 'cine'."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text.lower()) if not unicodedata.combining(c))
    return " ".join(re.findall(r"\w+", plain))


def _rekey(notes, tree):
    """Land each leftover note on the one span with no note whose words are the
    note's key apart from case, punctuation and spacing, or (when exactly one
    span qualifies) contain it or are contained in it. Those keys name the span
    plainly and the run was only sent back to retype them (172 of the
    'name no span' refusals in 48h). A key that is one span's letters run together
    ('TSHIRTS' for [T-shirts]) lands on it too. Anything ambiguous stays refused."""
    for key in list(notes):
        want = _fold(re.sub(r"#\d+$", "", key))
        if not want:
            continue
        free = [(s, k) for s, k in _spans(tree, True) if "note" not in s and _fold(s[k])]
        same = [x for x in free if _fold(x[0][x[1]]) == want]
        near = [x for x in free if f" {want} " in f" {_fold(x[0][x[1]])} "
                or (len(_fold(x[0][x[1]]).split()) > 1 and f" {_fold(x[0][x[1]])} " in f" {want} ")]
        if len(same) == 1 or (not same and len(near) == 1):
            (same or near)[0][0]["note"] = notes.pop(key)
        elif not same and not near and len(squashed := [x for x in free if _fold(x[0][x[1]]).replace(" ", "")
                                                        == want.replace(" ", "")]) == 1:
            squashed[0][0]["note"] = notes.pop(key)  # 'TSHIRTS' for [T-shirts]: its letters run together
        elif not same:  # no one span names it: spans that together spell it may
            _rekey_parts(notes, key, want, free)
            if key in notes:
                _rekey_run_together(notes, key, want, free)


_SMALL_WORDS = {"the", "and", "for", "but", "with", "from", "into", "over", "its", "are", "was", "has"}


def _rekey_parts(notes, key, want, free):
    """A note keyed by several free spans' words joined ('Munch nuts' for the
    free [Munch] and [nuts], 'held by' for [held], [by]) lands on each of them;
    one keyed by a phrase round exactly one free span ('Labour leader' for
    [Labour]) lands on that span. The spans' words must be the key's words with
    nothing over (as a multiset, in any order) for the joined form, and a lone
    span must be a word of 3+ letters that is not a small link word. Any other
    overlap stays refused."""
    words = want.split()
    inside = [x for x in free if _is_sub(_fold(x[0][x[1]]).split(), words)]
    if len(inside) > 1:
        got = sorted(w for x in inside for w in _fold(x[0][x[1]]).split())
        if got == sorted(words) and len({id(x[0]) for x in inside}) == len(inside):
            note = notes.pop(key)
            for span, _ in inside:
                span["note"] = note
    elif len(inside) == 1:
        text = _fold(inside[0][0][inside[0][1]])
        if len(words) > len(text.split()) and (len(text.split()) > 1 or
                                                 (len(text) >= 3 and text not in _SMALL_WORDS)):
            inside[0][0]["note"] = notes.pop(key)


def _rekey_run_together(notes, key, want, free):
    """A note keyed by two or three free spans' words run into one word ('cheerleader' for
    the free [leader] and [cheer]) lands on each of them, when those words, in one order,
    spell the key exactly and no two free spans have the same words."""
    flat = want.replace(" ", "")
    near = [x for x in free if _fold(x[0][x[1]]).replace(" ", "") in flat]
    texts = [_fold(x[0][x[1]]) for x in near]
    if not 2 <= len(near) <= 3 or len(set(texts)) < len(texts):
        return
    if any("".join(t.replace(" ", "") for t in order) == flat for order in itertools.permutations(texts)):
        note = notes.pop(key)
        for span, _ in near:
            span["note"] = note


def _spans_owed_a_note(tree):
    """(dict, key) of each span still without a note that the prompt says needs one. A leaf
    a pick (first/last/..., hidden) reads from goes without, so a leftover note beside only
    those is a stray extra (a note on a charade's link word beside `last<end of>([candle])`).
    An own-letters leaf (`[a]A`) is not exempt: a stray note beside one may be its mistyped key."""
    owed = [(s, k) for s, k in _spans(tree, True) if "note" not in s]
    exempt = set()

    def walk(node):
        if node.get("op") in SELECT + ("hidden",):
            exempt.update(id(p) for p in node.get("parts") or [] if "words" in p)
        for p in node.get("parts") or []:
            walk(p)
    walk(tree)
    return [(s, k) for s, k in owed if id(s) not in exempt]


def _is_sub(small, big):
    """Whether `small` (a list of words) is a run of `big`, or, for one word, among them."""
    n = len(small)
    return bool(n) and any(big[i:i + n] == small for i in range(len(big) - n + 1))


def _with_fodder_trimmed(tree, answer):
    """`tree` with one link word cut from an anagram's fodder (tools/wordplay_fodder_mend.py) when
    that makes it give `answer`, else None."""
    import wordplay_fodder_mend
    repaired = copy.deepcopy(tree)
    if not wordplay_fodder_mend.drop_surplus_fodder_word(repaired, answer):
        return None
    if not gives(repaired, answer):
        return None
    return repaired


def _with_fodder_filled(tree, clue, answer, taken):
    """`tree` with the one uncovered clue word that spells an anagram's missing letters added to its
    fodder (tools/wordplay_fodder_mend.py) when that makes it give `answer`, else None."""
    import wordplay_fodder_mend
    repaired = copy.deepcopy(tree)
    if not wordplay_fodder_mend.add_missing_fodder_word(repaired, answer, uncovered_words(tree, clue, taken)):
        return None
    if not gives(repaired, answer):
        return None
    return repaired


def _with_rule_mends(tree, clue, answer):
    """`tree` mended by the doesNotGive rule (repairs.RULES, the one registry the old puzzles' sweep
    reads too): arguments of a container the wrong way round, a charade out of order, each only when
    exactly one edit gives the answer. None when it does not mend."""
    import repairs
    try:
        fixed, used = repairs.repair_tree(tree, clue, answer, repairs.fixers("doesNotGive"))
        if used:
            evaluate(fixed, answer)
            return fixed
    except WordplayError:
        pass
    return None


#: Words that, ending a compound clue word, say "its first letter" (dogface: the face of dog).
SPLIT_FIRST_TAILS = ("head", "face", "front", "top", "start")
_BARE_INITIAL_LEAF = re.compile(r"\[([A-Za-z]+)\]([A-Z])(?![A-Za-z])")


_FIRST_OVER_COMPOUND = re.compile(r"first<([A-Za-z]+)>\(\[([A-Za-z]+)\]\)")


def _first_over_prefix(m, clue_words):
    """`first<head>([Hothead])` as `first<head>([Hot])`: the indicator is the tail of the very word it
    picks from, so the leaf and the indicator would share letters (span_overlap). The one correction
    is the word without its tail; only when the clue prints the word whole and the rest is 3+ letters."""
    tail, word = m.group(1), m.group(2)
    head = word[:-len(tail)]
    if (tail.lower() in SPLIT_FIRST_TAILS and word.lower().endswith(tail.lower()) and len(head) >= 3
            and word.lower() in clue_words and head.lower() not in clue_words):
        return f"first<{word[-len(tail):]}>([{head}])"
    return m.group(0)


def _split_initial_mended(clue_out, clue):
    """`clue_out` with a compound clue word that gives its first letter by a tail indicator
    written as the split word it is: `[dogface]D` becomes `first<face>([dog])` (the pieces dog +
    face spell the clue word exactly, the standard split-word device the redo gate already keeps).
    The one correction the bare-initial rule leaves: the tail names the pick, the rest is what
    is picked from. The model's note on the whole word moves to the indicator. Only a word the
    clue prints whole, a 3+ letter remainder, and a leaf whose letter is the word's first."""
    wp = clue_out.get("wp") or ""
    notes = dict(clue_out.get("notes") or {})
    clue_words = {w.lower() for w in re.findall(r"[A-Za-z]+", clue)}

    def mend(m):
        word, letter = m.group(1), m.group(2)
        for tail in SPLIT_FIRST_TAILS:
            head = word[:-len(tail)]
            if (word.lower().endswith(tail) and len(head) >= 3 and word.lower() in clue_words
                    and head.lower() not in clue_words and notes.get(tail) is None and letter == word[0].upper()):
                if word in notes:
                    notes[tail] = notes.pop(word)
                return f"first<{word[-len(tail):]}>([{head}])"
        return m.group(0)
    mended = _BARE_INITIAL_LEAF.sub(mend, wp)
    mended = _FIRST_OVER_COMPOUND.sub(lambda m: _first_over_prefix(m, clue_words), mended)
    return clue_out if mended == wp else {**clue_out, "wp": mended, "notes": notes}


def translate(clue_out, clue, answer, taken=(), respell=None, lost=False):
    """The stored tree for one clue of model output ({"wp", "notes"}),
    checked against `answer`. Notes are keyed by span words (`#2` for a
    repeat), or a bare piece's letters, and land on the span they name.
    `taken` are (start, end) clue spans already used (the definitions), so a
    word in both picks another copy; `respell(text, clue)` spells each span's
    words as the clue prints them first (a retyped apostrophe or capital).
    `lost`: the answer may lose letters (tools/this_clue.py), so the bare
    letters of a charade or container are those, and are given no words."""
    clue_out = _split_initial_mended(clue_out, clue)
    tree = parse(clue_out["wp"])
    _split_ellipsis(tree, clue)
    if respell:
        for span, key in _spans(tree):
            if not re.search(r"#\d+$", span[key]):
                span[key] = respell(span[key], clue)
    locate(tree, clue, taken)
    notes = dict(clue_out.get("notes") or {})
    seen = {}
    raw_tree = parse(clue_out["wp"])
    _split_ellipsis(raw_tree, clue)
    raw = list(_spans(raw_tree, True))
    for (span, key), (orig, _) in zip(_spans(tree, True), raw):
        name = orig[key]
        base = re.sub(r"#\d+$", "", name)
        seen[base] = seen.get(base, 0) + 1
        for k in (name, base if seen[base] == 1 else f"{base}#{seen[base]}"):
            if k in notes:
                span["note"] = notes.pop(k)
                break
    if notes:
        _rekey(notes, tree)
    for k in [k for k, v in notes.items() if v is None]:
        del notes[k]    # a null note says nothing and names no span: dropping it loses nothing
    if notes and not _spans_owed_a_note(tree):
        # Every span that needs a note has one: a leftover is a stray extra (the commonest
        # 'name no span' refusal in the annotate bag), and dropping it loses nothing.
        notes.clear()
    if notes:
        keys = [s[k] for s, k in _spans(tree, True) if "note" not in s]
        raise WordplayError(f"notes {sorted(notes)} name no span of the wordplay; key each "
                            f"note by its words as written in the expression (a note on a link word "
                            f"or indicator the expression does not write needs it written as "
                            f"`<indicator>`, else drop the note)"
                            + (f" (spans with no note yet: {keys})" if keys else
                               " (every span has a note already)"))
    if not (lost and tree.get("op") in ("charade", "container")):
        _free_swallowed_word(tree)
        _quote_bare_words(tree, clue, taken)
        _requote_sibling_words(tree)
        _quote_lone_bare_leaf(tree, clue, taken)
    try:
        evaluate(tree, answer)
    except WordplayError as err:
        tree = (_with_picks_dropped(tree, answer) or _with_hidden_merged(tree, clue, answer)
                or _with_after_swapped(tree, answer) or _with_fodder_trimmed(tree, answer)
                or _with_fodder_filled(tree, clue, answer, taken)
                or _with_rule_mends(tree, clue, answer))
        if tree is None:
            left = unaccounted_words(locate_copy(clue_out, clue, taken), clue, taken)
            if left and "does not give" in str(err):
                raise WordplayError(f"{err}; clue words no leaf, indicator or definition covers "
                                    f"(a piece may be missing, or they are link words): "
                                    f"{', '.join(repr(w) for w in left)}") from None
            raise err
    return normalize(tree, clue, answer)[0]


def _free_swallowed_word(tree):
    """`ins<going around>([a stoker]FIRER, A)`: the leaf quoted 'a' with 'stoker', and the A has no
    word of its own (the first check's 'a block with no clueFragment'). A bare piece that spells
    exactly one whole word at the edge of exactly one leaf's words, where that leaf's letters do not
    contain the piece (the word is not spelt in it) and at least one other word remains, takes the
    word; the leaf keeps the rest and its note. Two bare pieces for the word, two leaves holding it,
    or a leaf that spells it, stays as filed."""
    nodes = [(n, i, p) for n in _all_nodes(tree) for i, p in enumerate(parts_of(n))]
    bare = [(n, i, p) for n, i, p in nodes
            if "op" not in p and "words" not in p and not p.get("unchecked") and not _preamble_letters(p)
            and str(p.get("gives") or "").isalpha()
            and not (i and n.get("op") in REMOVED_LETTER_OPS)]
    for _, _, piece in bare:
        want = piece["gives"].lower()
        if sum(1 for _, _, q in bare if q["gives"].lower() == want) != 1:
            continue
        hits = []
        for n, _, leaf in nodes:
            if "op" in leaf or "words" not in leaf or "at" not in leaf or leaf.get("unchecked") \
                    or n.get("op") in SELECT + ("hidden", "anagram"):
                continue
            toks = list(re.finditer(r"[\w'’]+", leaf["words"]))
            if len(toks) < 2:
                continue
            for k in (0, -1):
                if toks[k].group(0).lower() == want and want not in str(leaf.get("gives") or "").lower():
                    hits.append((leaf, toks, k))
        if len(hits) != 1:
            continue
        leaf, toks, k = hits[0]
        start = leaf["at"]
        if k == 0:
            rest = leaf["words"][toks[1].start():]
            piece["words"], piece["at"] = toks[0].group(0), start
            leaf["words"], leaf["at"] = rest, start + toks[1].start()
        else:
            rest = leaf["words"][:toks[-2].end()]
            piece["words"], piece["at"] = toks[-1].group(0), start + toks[-1].start()
            leaf["words"] = rest


def _quote_bare_words(tree, clue, taken=()):
    """Bare letters that spell, whole, a word or run of 2-3 words the clue prints
    exactly once and no leaf, indicator or definition covers get those words
    quoted: `ins<helmeted>(HAT, ...)` for the clue word 'hat' becomes
    `ins<helmeted>([hat]HAT, ...)`. The first check's 'a block with no
    clueFragment' (110 sessions in the 10-24/25 audit) is for letters the preamble
    supplies, and letters that are a clue word, spelt out, are that word's. Only
    3+ letters, one copy and one reading (a second uncovered run spelling the same
    letters is ambiguous): the rest stays refused."""
    used = [(s["at"], s["at"] + len(s[k])) for s, k in _spans(tree) if "at" in s] + list(taken)
    words = [(m.start(), m.end()) for m in re.finditer(r"[\w'’]+", clue)]
    for node in _all_nodes(tree):
        if "op" in node or "words" in node or node.get("unchecked"):
            continue
        want = re.sub(r"[^a-z]", "", str(node.get("gives") or "").lower())
        if len(want) < 3 or not str(node.get("gives") or "").isalpha():
            continue
        hits = []
        for i in range(len(words)):
            for j in range(i, min(i + 3, len(words))):
                a, b = words[i][0], words[j][1]
                if re.sub(r"[^a-z]", "", clue[a:b].lower()) == want and not any(a < y and x < b for x, y in used):
                    hits.append((a, b))
        if len(hits) == 1:
            a, b = hits[0]
            node["words"], node["at"] = clue[a:b], a
            used.append((a, b))


def _preamble_letters(p):
    """Whether the bare leaf `p` has a note saying the puzzle's preamble supplies its letters (Listener 2284:
    "S", one letter added to the shorter word CRAM): they are no clue word's, so no mend may quote one for them."""
    return "op" not in p and "words" not in p and bool(re.search(r"\bpreamble\b", str(p.get("note") or ""), re.I))


def _requote_sibling_words(tree):
    """One quote that spells several pieces ([two letters]DEE + ESS for D and S spelt
    out, [Three musical neighbours]D + EFLAT + E) leaves the later pieces bare, and the
    first check's 'a block with no clueFragment' refuses them. In a charade whose quoted
    leaves all quote the same words, bare alphabetic leaves next to a run of those leaves
    take the words again (what `[two letters#2]ESS` writes). Two different quotes among the
    siblings, or a bare piece not touching a quoted one, is ambiguous and stays refused. A
    piece noted as the preamble's letters (_preamble_letters) is left bare."""
    for node in _all_nodes(tree):
        if node.get("op") != "charade":
            continue
        parts = parts_of(node)
        quoted = {(p["words"].lower(), p.get("at")) for p in parts if "op" not in p and "words" in p}
        if len(quoted) != 1:
            continue
        words, at = next((p["words"], p.get("at")) for p in parts if "op" not in p and "words" in p)
        have = [("op" not in p and "words" in p) for p in parts]
        bare = [("op" not in p and "words" not in p and not p.get("unchecked") and not _preamble_letters(p)
                 and str(p.get("gives") or "").isalpha()) for p in parts]
        grow = list(have)
        for _ in parts:  # a bare piece joins when it touches a quoted one
            for i, b in enumerate(bare):
                if b and not grow[i] and ((i and grow[i - 1]) or (i + 1 < len(parts) and grow[i + 1])):
                    grow[i] = True
        if any(b and not g for b, g in zip(bare, grow)):
            continue  # a bare piece apart from the quote: leave it to the refusal
        for p, b in zip(parts, bare):
            if b:
                p["words"], p["at"] = words, at


def _quote_lone_bare_leaf(tree, clue, taken=()):
    """One bare letter piece and exactly one clue word that nothing else covers (not a
    link word) is that piece's word: the first check's 'a block with no clueFragment'
    would send the run to quote it. Two bare pieces or two spare words stay refused. The letters
    a deletion, substitution or move names (its later pieces) are no block and stay bare, and so do
    the preamble's (_preamble_letters)."""
    bare = [p for n in _all_nodes(tree) for i, p in enumerate(parts_of(n))
            if "op" not in p and "words" not in p and not p.get("unchecked") and not _preamble_letters(p)
            and str(p.get("gives") or "").isalpha()
            and not (i and n.get("op") in REMOVED_LETTER_OPS)]
    if len(bare) != 1:
        return
    left = unaccounted_words(tree, clue, taken)
    if len(left) != 1 or left[0].lower() in LONE_LEAF_LINKS:
        return
    at = [m.start() for m in re.finditer(r"(?<![\w'’])%s(?![\w'’])" % re.escape(left[0]), clue)]
    if len(at) == 1:
        bare[0]["words"], bare[0]["at"] = left[0], at[0]


#: Ops whose later bare letters are the letters an indicator names (`del<topless>([beefcake]HUNK, H)`):
#: annotation._blocks gives them no block, so they are never a spare clue word's letters. Binding the H
#: to the one spare word ('showing') made a block nobody could note (the first check's blocks.note).
REMOVED_LETTER_OPS = ("deletion", "substitution", "move")

LONE_LEAF_LINKS = frozenset({"a", "an", "the", "and", "of", "in", "to", "for", "is", "with", "by",
                             "from", "as", "at", "on", "that", "has", "gives", "makes", "see"})


def _all_nodes(node):
    yield node
    for p in node.get("parts") or []:
        yield from _all_nodes(p)


def locate_copy(clue_out, clue, taken):
    """The model's wp parsed and located against `clue`, for reading spans only."""
    tree = parse(clue_out["wp"])
    _split_ellipsis(tree, clue)
    locate(tree, clue, taken)
    return tree


def unaccounted_words(tree, clue, taken=()):
    """The clue's words that no leaf, indicator or taken span (the definition) covers,
    in clue order: a wordplay that misses the answer has often left a piece out."""
    return [w for w, _ in uncovered_words(tree, clue, taken)]


def uncovered_words(tree, clue, taken=()):
    """[(word, offset)] for unaccounted_words, in clue order."""
    covered = list(taken)
    if label := clue_text.LETTER_LABEL.match(clue):
        covered.append(label.span())
    for span, key in _spans(tree):
        if "at" in span:
            covered.append((span["at"], span["at"] + len(span[key])))
    out = []
    for m in re.finditer(r"[\w'’]+", clue):
        if not any(a < m.end() and m.start() < b for a, b in covered):
            out.append((m.group(0), m.start()))
    return out


#: Indicators that put the first piece of a two-piece charade after (or under) the second.
AFTER_WORDS = frozenset({
    "after", "following", "follows", "to follow", "behind", "pursuing", "chasing", "trailing",
    "on", "put on", "supporting", "in support of", "under", "underneath", "beneath", "below",
    "undermining"})


def _with_after_swapped(tree, answer):
    """A copy of `tree` with swap_after_pieces() applied when that makes it give
    `answer`, else None."""
    repaired = copy.deepcopy(tree)
    if not swap_after_pieces(repaired):
        return None
    if not gives(repaired, answer):
        return None
    return repaired


def swap_after_pieces(tree):
    """[Politician]MP +<after> [tea]CHA is MP after CHA, written in clue order where a
    charade is in answer order (CHA + MP): the commonest charade slip among the
    'does not give the answer' refusals. A two-piece charade whose indicator says the
    first piece sits after (or under) the second has its pieces swapped. Returns how
    many charades changed; translate() keeps the change only when the tree then
    gives the answer, so a charade written in answer order, or an indicator that
    is not a placement, is never touched."""
    changed = 0
    for node in _walk(tree):
        parts = node.get("parts") or []
        inds = node.get("indicators") or []
        if (node.get("op") == "charade" and len(parts) == 2 and len(inds) == 1
                and inds[0].get("text", "").strip().lower() in AFTER_WORDS):
            parts.reverse()
            changed += 1
    return changed


def _with_hidden_merged(tree, clue, answer):
    """A copy of `tree` with merge_hidden_run() applied when that makes it give
    `answer`, else None."""
    repaired = copy.deepcopy(tree)
    if not merge_hidden_run(repaired, clue):
        return None
    if not gives(repaired, answer):
        return None
    return repaired


def merge_hidden_run(tree, clue):
    """hid<ind>([Sign] + [a] + [road's]) is hid<ind>([Sign a road's]): a hidden word
    runs across the clue's words, which the run writes as a charade of one leaf per
    word where hid() wants one leaf (the 'hid() takes one leaf' refusal, the commonest
    sub-cause of 'wordplay does not give the answer'). The leaves, plain clue words
    with no letters of their own, that sit side by side in the clue are joined in
    place into one leaf, their notes joined. Returns how many hid() nodes changed;
    translate() keeps the change only when the tree then gives the answer."""
    changed = 0
    for node in _walk(tree):
        parts = node.get("parts") or []
        if node.get("op") != "hidden" or len(parts) != 1 or parts[0].get("op") != "charade":
            continue
        leaves = parts[0].get("parts") or []
        if (len(leaves) < 2 or parts[0].get("indicators")
                or not all("op" not in p and p.get("words") and "at" in p
                           and ("gives" not in p or re.search(r"\d", str(p["words"])))
                           and not p.get("select") and not p.get("unchecked") for p in leaves)):
            continue
        if any(clue[a["at"] + len(a["words"]):b["at"]].strip(" \t,;:") or b["at"] < a["at"] + len(a["words"])
               for a, b in zip(leaves, leaves[1:])):
            continue
        first, last = leaves[0], leaves[-1]
        merged = {"words": clue[first["at"]:last["at"] + len(last["words"])], "at": first["at"]}
        if any("gives" in p for p in leaves):
            # a cross-reference ([16]MEDALLION + [I confess]): the words it stands for, then the printed ones
            merged["gives"] = "".join(letters(p["gives"]) if "gives" in p else letters(p["words"]) for p in leaves)
        notes = [p["note"].rstrip(". ") for p in leaves if p.get("note")]
        if notes:
            merged["note"] = "; ".join(notes)
        node["parts"] = [merged]
        changed += 1
    return changed


def _with_picks_dropped(tree, answer):
    """A copy of `tree` with drop_written_picks() applied when that makes it give
    `answer`, else None."""
    repaired = copy.deepcopy(tree)
    if not drop_written_picks(repaired):
        return None
    if not gives(repaired, answer):
        return None
    return repaired


def drop_written_picks(tree):
    """Drop the letters of each leaf a selection op picks from that are already
    the op's pick from the leaf's own words: alt<regularly>([most]MS) is
    alt<regularly>([most]), since MS is the alternate letters of "most" and
    alternating MS again would give M or S. The commonest refusal in the
    annotate runs (a third of them): the run writes what the selection gives
    where the op wants the clue words it picks from. A leaf whose letters are
    no pick of its words ([dog]CUR under last) is a synonym the op picks
    from, and stays. Returns how many leaves changed; translate() keeps the
    change only when the tree then gives the answer."""
    changed = 0
    for node in _walk(tree):
        if node.get("op") not in SELECT:
            continue
        for leaf in parts_of(node):
            if ("op" in leaf or "gives" not in leaf or not leaf.get("words")
                    or leaf.get("select") or leaf.get("unchecked")):
                continue
            bare = {k: v for k, v in leaf.items() if k != "gives"}
            try:
                picks = values({**node, "parts": [bare]})
            except (WordplayError, _NeedTarget):
                continue
            if letters(leaf["gives"]) in picks:
                del leaf["gives"]
                changed += 1
    return changed


def normalize(tree, clue, answer):
    """(tree, [rewrites]): the canonical shape of a tree whose letters already check, by code
    (tools/tree_normalize.py: deletion inside the piece it cuts, one selection over a list,
    one reversal over adjacent reversed pieces). Run after evaluate(); a rewrite is kept only
    when evaluate() still gives the answer, so the letters are proved unchanged."""
    import tree_normalize
    try:
        new, used = tree_normalize.normalize(tree, clue, answer)
    except Exception:
        return tree, []
    if used:
        evaluate(new, answer)
    return (new, used) if used else (tree, [])


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("expression")
    ap.add_argument("--answer")
    ap.add_argument("--clue")
    a = ap.parse_args()
    try:
        tree = parse(a.expression, a.clue)
        if a.answer:
            evaluate(tree, a.answer)
    except WordplayError as e:
        sys.exit(str(e))
    print(json.dumps(tree, indent=1))


if __name__ == "__main__":
    main()
