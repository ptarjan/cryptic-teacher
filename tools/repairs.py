"""The one registry of mechanical wordplay repairs, and the drivers that run them.

A rule is a validator (or shape detector) key with two halves: `fix`, a node repair
(node, parent, ctx) -> new node or None that repair_tree runs bottom-up to a fixpoint,
and `count`, the detector that must fire before the fix runs and fire less after it.
The repairs themselves live in the fix_shape_* family modules; this file says which
of them answer which rule, and is the only place a caller gets fixers from:

  RULES          validator-keyed rules. apply_annotations runs every one on each fresh
                 annotation (mend_fresh); fix_shape_suspects --rule sweeps the stored
                 corpus with one; wordplay.translate uses doesNotGive.
  MODEL_MENDS    the rewrites annotate_check makes on the model's `wp` text before the
                 annotation is translated (mend_wp): trees the evaluator refuses outright
                 (an anagram inside a deletion) and a few RULES run on the model's tree.
  REPAIRS        the shape_suspects detector sweep's own repairs (fix_shape_suspects).
  FOLLOW_ON      chained after a rule's repair, on the tree it produced.

A new mechanical fixer is one entry here: a RULES entry runs on every fresh annotation
with no other edit. Each driver declines a repair that raises wordplay.WordplayError
(a fix that breaks its own tree); any other exception is a bug and surfaces.

  MENDERS        the mends of a whole annotation (notes, flags, offsets), not of one tree node.
                 annotate_check runs each on fresh annotations, and

                     python3 tools/repairs.py NAME [--write] [--report FILE] [ID|PATH ...]

                 sweeps it over the stored corpus (a dry run without --write).
"""
import copy
import importlib
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Optional

import clue_shapes as cs
import shape_queue
import shape_suspects as ss
import validate_annotations as V
import validate_shape_ops
import wordplay as W
from fix_shape_base import walk, leaf, unchecked, _splices
from fix_shape_leaves import (
    r_ins_split, r_del_removed, r_del_unwrap, r_link_leaf, r_sel_literal, r_arity_wrap, r_leaf_trim, r_ind_trim,
    r_leaf_check, r_leaf_fold, r_ind_in_leaf, r_own_ind_leaf, r_trunc_leaf, r_link_in_leaf, r_ind_leaf_overlap,
    r_half_cut, r_literal_operand, r_arity_ins, r_removed_leaf, r_literal_fodder, r_half_leaf, r_arity_other, r_span_overlap,
)
from fix_shape_indicators import (
    r_role_swap, r_role_move, r_ind_trade, r_shared_indicator, r_unindicated_move, r_unindicated_spare,
    r_hidden_link, r_hidden_possessive, r_swapped_pair, r_misplaced_indicator, r_shared_charade,
    r_split_shared_indicator, r_double_indicator, r_ana_double_indicator, r_link_indicator, r_link_hidden_pad, r_shared_paired_ends,
    r_compound_in,
)
from fix_shape_container import (
    r_container_inside, r_nested_container, r_container_cut, r_extremes_outer, r_extremes_pair, r_pool_gap,
    r_pool_absorb, r_pool_eject, r_container_gap, r_reversal_split, r_nested_same_op, r_del_wraps_charade,
)
from fix_shape_cuts import (
    r_sel_one_letter, r_sel_one_link, r_del_selection, r_deletion_inside, r_del_single, r_halved_deletion,
    r_trim_selection, r_moved_letter, r_cut_note_leaf, r_del_one_piece, r_repeated_selection, r_sel_edge,
    r_leaf_select, r_compound_pick,
)
from fix_shape_ana import (
    r_ana_synonym_charade, r_ana_stand_in, r_ana_of_container, r_ana_charade, r_ana_pull, r_ana_edge,
    r_ana_select_edge, r_scrambled_swap, r_ana_lone_edge, r_ana_flatten,
)
from fix_shape_notes import (
    unnoted_indicators, r_indicator_note, unnoted_blocks, r_block_note, r_does_not_give, r_doubled_apostrophe,
    note_deletions,
)


# ---------- the detector a rule must clear ----------

def hits(ann, clue, answer):
    """{shape_suspects detector: finding} for annotation `ann`: a repair may not add one."""
    wp = ann.get("wordplay")
    if not wp:
        return {}
    r = {"wp": wp, "andLit": bool(ann.get("andLit")), "defs": ann.get("definitions") or [],
         "sk": cs.analyse(wp)[0], "clue": clue, "sol": answer}
    out = {}
    for k, f in ss.DETECTORS.items():
        try:
            x = f(r)
        except Exception:
            x = None
        if x:
            out[k] = x
    return out


def _span_overlaps(tree, clue):
    """V.span_overlaps on a copy of `tree` with its places worked out (the rule reads them)."""
    try:
        return V.span_overlaps(W.locate(copy.deepcopy(tree), clue))
    except W.WordplayError:
        return 0


def _gives_not(tree, answer):
    """1 when `tree` does not give `answer` (the refusal the first check names), else 0."""
    try:
        W.evaluate(copy.deepcopy(tree), answer or "")
        return 0
    except W.WordplayError:
        return 1


def _selectors_in_leaves(tree):
    """How many leaves give a letter while holding its selector word ("[socialist leader]S",
    "[leading Italian]I"): the committed-file check refuses these as a block with its selector
    inside, and r_leaf_select turns each into the selection op."""
    return sum(1 for n, parent in walk(tree)
               if leaf(n) and n.get("gives") and n.get("words") and not n.get("unchecked")
               and (parent or {}).get("op") not in W.SELECT
               and V.selector_in_block({"clueFragment": n["words"], "gives": n["gives"]}))


#: Queue rows that name a shape_suspects detector, not a validator rule: how they are counted.
_DETECTOR_RULES = {"unchecked_leaf": lambda wp, full, clue: "unchecked_leaf" in hits(full, clue, full.get("_answer")),
                   "del_single": lambda wp, full, clue: V.del_single(wp),
                   "arity_ins": lambda wp, full, clue: V.arity_ins(wp),
                   "arity_other": lambda wp, full, clue: V.arity_other(wp),
                   "ind_in_leaf": lambda wp, full, clue: V.ind_in_leaf(wp, clue),
                   "indicatorNote": lambda wp, full, clue: unnoted_indicators(wp),
                   "blockNote": lambda wp, full, clue: unnoted_blocks(wp, full.get("_answer"))}


def _counters():
    """{rule: fn(tree, annotation with _answer, clue) -> hits}: the detectors, then the shape
    queue's validator rules, then the counts the first check reads differently."""
    table = {**_DETECTOR_RULES, **shape_queue._validator_rules()}
    table["unindicatedBare"] = lambda t, a, c: V.unindicated_ops(t, a)
    table["trimAsSelection"] = lambda t, a, c: V.trims_as_selection(t, a.get("_answer"))
    table["repeatedSelection"] = lambda t, a, c: V.repeated_selections(t)
    table["spanOverlap"] = lambda t, a, c: _span_overlaps(t, c)
    table["doesNotGive"] = lambda t, a, c: _gives_not(t, a.get("_answer"))
    table["selectorInLeaf"] = lambda t, a, c: _selectors_in_leaves(t)
    return table


# ---------- the rules ----------

@dataclass(frozen=True)
class Rule:
    name: str
    fix: Callable              # (node, parent, ctx) -> new node or None
    count: Optional[Callable]  # (tree, annotation with _answer, clue) -> hits; None: nothing fires it


def r_meta_coincidence(node, parent, ctx):
    """metaCoincidence: a leaf or indicator note whose clause explains away a coincidental hidden run loses that
    clause ("N is the abbreviation for new; the run across 'no name' is a coincidence" -> "N is the abbreviation
    for new"). A note that is nothing but the aside is left for the model."""
    new = None
    if "op" not in node and (t := V.drop_coincidence_clause(node.get("note"))):
        new = {**node, "note": t}
    inds = node.get("indicators") or []
    fixed = [({**i, "note": t} if isinstance(i, dict) and (t := V.drop_coincidence_clause(i.get("note"))) else i)
             for i in inds]
    if fixed != inds:
        new = {**(new or node), "indicators": fixed}
    return new


def r_wrong_role(node, parent, ctx):
    """wrongRole: a leaf that folds a deletion into its words (r_leaf_fold), else indicators on
    the wrong one of two nested ops (r_role_swap), a selection indicator hung on a one-letter word
    (r_sel_one_letter)."""
    return r_leaf_fold(node, parent, ctx) or r_extremes_outer(node, parent, ctx) or r_extremes_pair(node, parent, ctx) \
        or r_role_swap(node, parent, ctx) or r_ind_trade(node, parent, ctx) \
        or r_container_cut(node, parent, ctx) or r_role_move(node, parent, ctx) or r_sel_one_letter(node, parent, ctx) \
        or r_sel_one_link(node, parent, ctx)


def _first(*fns):
    """A fix that tries `fns` in turn and takes the first repair."""
    def fix(n, p, c):
        for f in fns:
            new = f(n, p, c)
            if new:
                return new
        return None
    return fix


def _unindicated_bare(n, p, c):
    return _first(r_compound_in, r_unindicated_move, r_unindicated_spare, r_hidden_link, r_container_gap,
                  r_hidden_possessive)(n, p, c) \
        or r_unindicated_move(n, p, c, V.unindicated_ops) or r_unindicated_spare(n, p, c, V.unindicated_ops)


# Order matters: mend_fresh runs the rules in this order on each fresh tree.
_FIXES = (
    ("doubledApostrophe", r_doubled_apostrophe), ("repeatedSelection", r_repeated_selection),
    ("delWrapsCharade", r_del_wraps_charade), ("nestedSameOp", r_nested_same_op), ("delOnePiece", r_del_one_piece),
    ("cutNoteLeaf", r_cut_note_leaf), ("movedLetter", r_moved_letter), ("halvedAsDeletion", r_halved_deletion),
    ("trimAsSelection", r_trim_selection), ("reversalSplit", r_reversal_split),
    ("reversedCharadeOrder", r_reversal_split), ("anaLoneEdge", r_ana_lone_edge),
    ("splitSharedIndicator", r_split_shared_indicator), ("scrambledLeaf", r_scrambled_swap),
    ("anaCharade", _first(r_ana_charade, r_ana_pull, r_ana_edge, r_ana_flatten)), ("anaSelectEdge", r_ana_select_edge),
    ("linkInLeaf", r_link_in_leaf), ("indLeafOverlap", r_ind_leaf_overlap), ("swappedPair", r_swapped_pair),
    ("halfLeaf", r_half_leaf), ("arity_other", _first(r_arity_other, r_arity_ins)),
    ("unchecked_step", r_literal_fodder), ("unchecked_leaf", r_removed_leaf), ("arity_ins", r_arity_ins),
    ("anaSynonym", r_ana_synonym_charade), ("anaStandIn", r_ana_stand_in), ("anagramOfContainer", r_ana_of_container),
    ("containerInside", r_container_inside), ("nestedContainer", r_nested_container),
    ("wrongRole", r_wrong_role), ("delSelection", r_del_selection),
    ("sharedIndicator", _first(r_shared_indicator, r_shared_charade, r_shared_paired_ends)),
    ("poolGap", _first(r_pool_gap, r_pool_absorb, r_pool_eject)),
    ("misplacedIndicator", r_misplaced_indicator), ("doubleIndicator", r_double_indicator),
    ("anaDoubleInd", r_ana_double_indicator),
    ("deletionInside", r_deletion_inside), ("deletionScope", r_deletion_inside), ("deletionScopeAnswer", r_deletion_inside),
    ("unindicatedBare", _unindicated_bare), ("spanOverlap", r_span_overlap),
    ("del_single", r_del_single), ("indInLeaf", r_ind_in_leaf), ("ind_in_leaf", r_ind_in_leaf),
    ("selectWordInLeaf", r_own_ind_leaf), ("ownIndInLeaf", r_own_ind_leaf), ("truncInLeaf", r_trunc_leaf),
    ("doesNotGive", r_does_not_give), ("indicatorNote", r_indicator_note), ("blockNote", r_block_note),
    ("selectorInLeaf", r_leaf_select), ("linkVocab", _first(r_link_indicator, r_link_hidden_pad)),
    ("metaCoincidence", r_meta_coincidence),
    ("bareInitial", r_compound_pick), ("nonWordOperand", r_literal_operand),
)
_COUNTS = _counters()
RULES = {name: Rule(name, fix, _COUNTS.get(name)) for name, fix in _FIXES}


def fixers(*names):
    """{name: fix} for repair_tree, from RULES."""
    return {n: RULES[n].fix for n in names}


#: The shape_suspects detector sweep's repairs (fix_shape_suspects without --rule).
REPAIRS = {"ins_split": r_ins_split, "del_removed": r_del_removed, "del_unwrap": r_del_unwrap,
           "arity_wrap": r_arity_wrap, "half_cut": r_half_cut, "leaf_trim": r_leaf_trim, "ind_trim": r_ind_trim,
           "leaf_check": r_leaf_check, "link_leaf": r_link_leaf, "sel_literal": r_sel_literal}

#: Chained after a rule's own repair, on the tree it produced: a role move leaves the selection
#: indicator both on the op and at the edge of its source leaf, and the leaf then loses it.
FOLLOW_ON = {"leaf_trim": r_leaf_trim, "ind_trim": r_ind_trim, "sel_edge": r_sel_edge, "leaf_select": r_leaf_select}


# ---------- the node driver ----------

def repair_tree(tree, clue, answer=None, repairs=None, ann=None):
    """(new tree, [repair names]) after applying `repairs` (default REPAIRS) to a fixpoint, bottom-up.
    A RULES repair that yields a plain charade under a plain charade is spliced into it."""
    repairs = repairs or REPAIRS
    tree = copy.deepcopy(tree)
    had_at = any("at" in x for n, _ in walk(tree) for x in [n, *(n.get("indicators") or [])])
    try:
        # Stored trees mostly carry no offsets: place every span on a copy, as view() does.
        tree = W.locate(copy.deepcopy(tree), clue)
    except W.WordplayError:
        pass
    used = []
    ctx = {"clue": clue, "answer": answer, "ann": ann}   # ann: the annotation's definitions, for a fix that reads them
    for _ in range(12):
        ctx["under_unchecked"] = under_unchecked(tree)
        ctx["tree"] = tree
        changed = False
        for n, parent in reversed(list(walk(tree))):
            for name, fn in repairs.items():
                try:
                    new = fn(n, parent, ctx)
                except (W.WordplayError, IndexError, KeyError, TypeError, ValueError):
                    new = None
                if new is None:
                    continue
                if parent is None:
                    tree = new
                else:
                    i = [id(x) for x in parent["parts"]].index(id(n))
                    if name in RULES and _splices(new, parent):
                        parent["parts"][i:i + 1] = new["parts"]
                    else:
                        parent["parts"][i] = new
                used.append(name)
                changed = True
                break
            if changed:
                break
        if not changed:
            break
    if not had_at:
        for n, _ in walk(tree):
            n.pop("at", None)
            for i in n.get("indicators") or []:
                i.pop("at", None)
    return tree, used


def under_unchecked(tree):
    """ids of the nodes with an unchecked node above them."""
    out = set()

    def go(n, below):
        if below:
            out.add(id(n))
        for p in n.get("parts") or []:
            go(p, below or bool(n.get("unchecked")))
    go(tree, False)
    return out


def attempt(name, tree, clue, answer, ann=None):
    """`tree` with rule `name` repaired and the FOLLOW_ON trims chained after it, or None when the
    rule makes no repair. Not yet normalized or gated: each caller gates it its own way."""
    fixed, used = repair_tree(tree, clue, answer, fixers(name), ann)
    if not used:
        return None
    return note_deletions(repair_tree(fixed, clue, answer, FOLLOW_ON)[0])


def _size(x):
    """How many hits a detector's answer stands for (a count, a list or a bool)."""
    try:
        return len(x)
    except TypeError:
        return int(x or 0)


# ---------- fresh annotations (apply_annotations) ----------

def mend_fresh(new, clue, answer, fired=None):
    """The stored tree of fresh annotation `new` with every rule that fires on it repaired, in RULES
    order; the names of the rules whose repair was kept are appended to the list `fired`, when given. A repair is kept when its rule fires less after it (a poolGap: not at all), it opens no
    poolGap, no shape detector newly fires and no step newly goes unchecked."""
    wp = new["wordplay"]
    for rule in RULES.values():
        count = rule.count
        if count is None or not count(wp, {**new, "wordplay": wp, "_answer": answer}, clue):
            continue
        try:
            fixed = attempt(rule.name, wp, clue, answer, new)
            if fixed is None:
                continue
            fixed = W.normalize(fixed, clue, answer)[0]
            now = {**new, "wordplay": wp, "_answer": answer}
            after = {**new, "wordplay": fixed, "_answer": answer}
            left = _size(count(fixed, after, clue))
            better = left < _size(count(wp, now, clue))
            if rule.name == "poolGap" and left:
                better = False
            if rule.name != "poolGap" and better:
                # a mend that opens a poolGap (anaLoneEdge pulling F out of "This fine gift") trades one refusal for one the model cannot meet
                if V.pool_gaps(fixed, clue) > V.pool_gaps(wp, clue):
                    better = False
            if better and set(hits(after, clue, answer)) <= set(hits(now, clue, answer)) \
                    and unchecked(fixed) <= unchecked(wp):
                wp = fixed
                if fired is not None:
                    fired.append(rule.name)
        except W.WordplayError:  # a repair that breaks its own tree is declined
            continue
    return wp


# ---------- the model's wp text (annotate_check) ----------

@dataclass(frozen=True)
class Mend:
    name: str
    said: str                   # what annotate_check prints before " in <file>: <ids>"
    guard: tuple                # substrings the wp must hold for the mend to be tried
    transform: Callable         # (parsed tree, clue, answer, annotation) -> new wp text or None


def _rule_mend(name, no_new_pool_gap=False):
    """A RULES rule run on the model's tree: kept when it fires less, the tree gives the answer
    and (`no_new_pool_gap`) no poolGap opens."""
    def transform(tree, clue, answer, a):
        rule = RULES[name]
        full = {**(a if isinstance(a, dict) else {}), "_answer": answer}  # hiddenLetter: preamble_ops
        before = rule.count(tree, full, clue)
        if not before:
            return None
        fixed, used = repair_tree(tree, clue, answer, fixers(name))
        if not used:
            return None
        fixed = W.normalize(fixed, clue, answer)[0]
        W.evaluate(copy.deepcopy(fixed), answer)
        if rule.count(fixed, full, clue) >= before:
            return None
        if no_new_pool_gap and V.pool_gaps(fixed, clue) > V.pool_gaps(tree, clue):
            return None
        new = W.render(fixed)
        W.parse(new, clue)
        return new
    return transform


def _literal_pulls(tree, answer, clue):
    """{render: tree} of every tree where one edge part of one anagram is pulled out, the tree still
    gives the answer, no poolGap opens and the literal-edge count drops."""
    base = V.ana_literal_edge(tree, answer, clue)
    out = {}
    for node in V._walk(tree):
        parts = node.get("parts") or []
        if node.get("op") != "anagram" or node.get("unchecked") or len(parts) < 2:
            continue
        for idx in (0, len(parts) - 1):
            t = V._pull_part(tree, node, idx, idx == 0)
            if t is None:
                continue
            try:
                W.evaluate(copy.deepcopy(t), answer)
            except W.WordplayError:
                continue
            if V.pool_gaps(t, clue) > V.pool_gaps(tree, clue) or V.ana_literal_edge(t, answer, clue) >= base:
                continue
            out[W.render(t)] = t
    return out


def _literal_edge(tree, clue, answer, a):
    """anaLiteralEdge: an anagram's first or last fodder piece is 2+ clue letters taken as written that
    the answer shows unscrambled at its edge (ZERO + ana(TO + CLEANER)); it goes beside the anagram in a
    charade. Up to three pulls, each the one pull that keeps the answer; two readings stop it."""
    wp = None
    for _ in range(3):
        try:
            if not V.ana_literal_edge(tree, answer, clue):
                break
            cands = _literal_pulls(tree, answer, clue)
            if len(cands) != 1:
                break
            wp = next(iter(cands))
            tree = W.parse(wp, clue)
        except W.WordplayError:
            break
    return wp


ANA_DELETION_REFUSED = "sits where its letters have to be known"


def _ana_in_deletion(node):
    """Whether `node` (or anything under it) changed; deletions of an anagram become composites in place."""
    changed = False
    for p in node.get("parts") or []:
        changed |= _ana_in_deletion(p)
    parts = node.get("parts") or []
    if node.get("op") == "deletion" and len(parts) >= 2 and parts[0].get("op") == "anagram" \
            and not parts[0].get("unchecked") and not node.get("unchecked"):
        ana = parts[0]
        cut = parts[1:]
        node["op"] = "composite"
        node["indicators"] = list(node.get("indicators") or []) + list(ana.get("indicators") or [])
        node["parts"] = [W.fodder_pool(ana), cut[0] if len(cut) == 1 else {"op": "charade", "parts": cut}]
        changed = True
    return changed


def _spare_in_fodder(tree):
    """del(ana(A + B), X) or del(C + ana(A + B), X) with X a bare letter no clue word gives, as the same tree with X taken
    out of the one piece that holds it, ana(A + del(B, X)); None where X stands twice or outside the anagram."""
    parts = tree.get("parts") or []
    if tree.get("op") != "deletion" or tree.get("indicators") or len(parts) != 2 or parts[1].get("op") or parts[1].get("words"):
        return None
    spare = W.letters(parts[1].get("gives") or "")
    beside = parts[0]["parts"] if parts[0].get("op") == "charade" else [parts[0]]
    leaves = [(top, leaf) for top in beside for leaf in (top["parts"] if top.get("op") == "anagram" else [top])]
    if len(spare) != 1 or any(leaf.get("op") for _, leaf in leaves):
        return None
    holders = [(top, leaf) for top, leaf in leaves for ch in W.letters(leaf.get("gives") or leaf.get("words") or "") if ch == spare]
    if len(holders) != 1 or holders[0][0].get("op") != "anagram":
        return None
    leaf = holders[0][1]
    held = dict(leaf)
    leaf.clear()
    leaf.update({"op": "deletion", "parts": [held, parts[1]]})
    return parts[0]


def _ana_deletion(tree, clue, answer, a):
    """del(ana(F), D), which the evaluator refuses (the cut needs the anagram's letters in order), is the
    composite anagram comp(F, D): the letters are F's minus D's and the answer gives the order. Where D is a letter
    the clue does not speak of (a preamble's spare one), it comes out of the piece that holds it (_spare_in_fodder). Both
    indicators are kept (the deletion's first). Anagrams inside sub, a selection or a homophone stay
    refused: where the cut falls in the rearranged letters is not the clue's to say."""
    try:
        W.evaluate(copy.deepcopy(tree), answer)
        return None  # it already gives the answer: nothing to mend
    except W.WordplayError as e:
        if ANA_DELETION_REFUSED not in str(e):
            return None
    fixed = _spare_in_fodder(copy.deepcopy(tree))
    if fixed is None:
        fixed = copy.deepcopy(tree)
        if not _ana_in_deletion(fixed):
            return None
    W.evaluate(copy.deepcopy(fixed), answer)
    new = W.render(fixed)
    W.parse(new, clue)
    return new


_NOTE_WORDS = re.compile(r"\b(?:notes?|keys?)\b", re.I)


def _note_letters(tree, clue, answer, a):
    """singleLeaf on the musical-letters clue ([notes]ACCEDE, [a bunch of keys]DEFACE): the whole wordplay
    is one leaf of "notes"/"keys" words and the answer is spelt only with A-G, so it is a charade of one
    note per letter, written `[words]A + [words]C + ...` with a note saying so. A leaf naming no notes,
    or an answer with a letter outside A-G, is a synonym or a real mechanism: left."""
    letters = re.sub(r"[^A-Za-z]", "", answer).upper()
    if len(letters) < 3 or re.search(r"[^A-G]", letters):
        return None
    if not V.single_leaf(tree):
        return None
    words = tree.get("words") or ""
    if not _NOTE_WORDS.search(words):
        return None
    new = " + ".join(f"[{words}]{c}" for c in letters)
    fixed = W.parse(new, clue)
    W.evaluate(copy.deepcopy(fixed), answer)
    if V.single_leaf(fixed) or V.span_overlaps(fixed):
        return None
    notes = a.get("notes")
    if isinstance(notes, dict) and words not in notes:
        notes[words] = "each letter is a musical note or key"
    return new


def _note_phrase(tree, clue, answer, a):
    """singleLeaf on an answer read as a phrase ([What journalist says]IMPRESS, its note saying "a reporter
    might announce 'I'm press'"): the whole wordplay is one leaf of two or more clue words and that leaf's
    note spells the answer as a run of two or more words, so it is `phrase([words], "IM PRESS")`. A note
    that never spells the answer re-cut leaves the reading unsaid: left for the model."""
    words, notes = tree.get("words") or "", a.get("notes") if isinstance(a, dict) else None
    if not V.single_leaf(tree) or len(words.split()) < 2 or not isinstance(notes, dict):
        return None
    want, readings = W.letters(answer), set()
    for key, note in notes.items():
        if _named(key) != _named(words):
            continue
        said = [x for x in (W.letters(t) for t in str(note).split()) if x]
        for i in range(len(said)):
            for j in range(i + 2, len(said) + 1):
                if "".join(said[i:j]) == want:
                    readings.add(" ".join(said[i:j]))
    if len(readings) != 1:
        return None
    new = f'phrase([{words}], "{readings.pop()}")'
    W.evaluate(W.parse(new, clue), answer)   # refuses a reading of single letters or of no known word
    return new


_CD_RUN = re.compile(r"(?:[ ,;:—–-]+[\w'’]+)*")   # words run on by spaces and plain punctuation, no quote or bracket


def _cd_grow(clue, lo, hi):
    """(lo, hi) widened over the clue words either side of a cryptic definition's span that the link
    vocabulary cannot name. Right: to the last such word, closing a bracket it sits in ("(six words)")
    and running on over the words after it up to a quote mark or bracket (the closing quote and the
    poet's name stay out, as the corpus files them). Left: to the first such word."""
    vocab = V.link_vocabulary()

    def bad(text):
        return [m for m in re.finditer(r"[^\W\d_][\w'’]*", text) if V.bad_link_tokens(m.group(), vocab)]
    right, left = bad(clue[hi:]), bad(clue[:lo])
    if right:
        hi += right[-1].end()
        if clue[lo:hi].count("(") > clue[lo:hi].count(")") and ")" in clue[hi:]:
            hi += clue[hi:].index(")") + 1
        else:
            hi += len(_CD_RUN.match(clue, hi).group())
    if left:
        lo = left[0].start()
        if clue[lo - 1:lo] == "(":
            lo -= 1
    return lo, hi


def _cd_whole(tree, clue, answer, a):
    """linkVocab on a cryptic definition: the clue is its own definition, so a word it leaves outside the
    one leaf and the one definition (the "(six words)" a Times clue ends with, the rest of a quotation to
    complete after its gap) is no link word. Leaf and `def` grow over those words, as the stored
    cryptic definitions of those clues have them; the notes keyed by the leaf's words are rekeyed."""
    parts = tree.get("parts") or []
    if tree.get("op") != "cryptic" or len(parts) != 1 or not parts[0].get("words") or not isinstance(a, dict):
        return None
    words, text = parts[0]["words"], a.get("def")
    at = clue.find(words)
    if at < 0 or not isinstance(text, str) or _named(text) != _named(words) or tree.get("indicators"):
        return None
    lo, hi = _cd_grow(clue, at, at + len(words))
    if (lo, hi) == (at, at + len(words)):
        return None
    new_words = clue[lo:hi]
    fixed = copy.deepcopy(tree)
    fixed["parts"][0].pop("at", None)
    fixed["parts"][0]["words"] = new_words
    new = W.render(fixed)
    W.parse(new, clue)
    a["def"] = new_words
    notes = a.get("notes")
    if isinstance(notes, dict):
        for key in [k for k in notes if _named(k) == _named(words)]:
            notes[new_words] = notes.pop(key)
    return new


def _ana_double(tree, clue, answer, a):
    """anaDoubleInd: the rule run on the model's tree, and the notes of the two indicators it merged
    rewritten under the one indicator's words (the two keys left behind would name no span)."""
    def inds(t):
        return [i["text"] for n, _ in walk(t) if n.get("op") == "anagram" for i in n.get("indicators") or []]
    new = _rule_mend("anaDoubleInd")(tree, clue, answer, a)
    if new is None:
        return None
    notes = a.get("notes") if isinstance(a, dict) else None
    old = set(inds(tree))
    added = [t for t in inds(W.parse(new, clue)) if t not in old]
    if isinstance(notes, dict) and len(added) == 1:
        gone = [k for k in list(notes) if _named(k) in {_named(t) for t in old if _named(t) in _named(added[0])}]
        text = " ".join(dict.fromkeys(str(notes.pop(k)) for k in gone if notes.get(k)))
        notes[added[0]] = text or "these words together tell the letters to be rearranged"
    return new


# In the order annotate_check runs them.
MODEL_MENDS = (
    Mend("anaLiteralEdge", "anagrams holding a clue word as written at their edge, the word set beside the "
         "anagram in a charade", ("ana",), _literal_edge),
    Mend("anaLoneEdge", "anagrams holding a lone letter the answer shows at its edge, the letter set beside the "
         "anagram in a charade", ("ana",), _rule_mend("anaLoneEdge", no_new_pool_gap=True)),
    Mend("anaInDeletion", "anagrams inside a deletion, rewritten as the composite anagram they read as",
         ("del", "ana"), _ana_deletion),
    Mend("halvedAsDeletion", "deletions whose indicator says half, rewritten as the first/last selection they are",
         ("del",), _rule_mend("halvedAsDeletion")),
    Mend("truncInLeaf", "leaves giving a word one letter short of the word they hold, rewritten as a deletion",
         (), _rule_mend("truncInLeaf")),
    Mend("noteLetters", "a lone leaf of notes/keys over an A-G answer, spelt out one note per letter",
         (), _note_letters),
    Mend("notePhrase", "a lone leaf whose note spells the answer as two or more words, written as the phrase "
         "reading it is", (), _note_phrase),
    Mend("nonWordOperand", "deletion, substitution and homophone operands that give exactly their own clue words, "
         "the words left as written", (), _rule_mend("nonWordOperand")),
    Mend("misplacedIndicator", "indicators filed on a charade that signal another op, moved onto that op",
         ("+",), _rule_mend("misplacedIndicator")),
    Mend("doubleIndicator", "reversals, deletions, hidden words and selections with two separate indicators, "
         "cut to the one the corpus files under the op", ("><",), _rule_mend("doubleIndicator")),
    Mend("cdWhole", "cryptic definitions with clue words left outside (a trailing \"(six words)\", the rest of a "
         "quotation), the definition and its one leaf widened over them", ("cd(",), _cd_whole),
    Mend("anaDoubleInd", "anagrams with two indicators joined in the clue by only a link word or punctuation, "
         "made one indicator spanning both", ("><",), _ana_double),
)


_JOIN_WORDS = re.compile(r"\+\s*((?:<[^<>]*>\s*)+)")


def _named(words):
    """A span's or note key's words for comparing: no `#2`, case or punctuation."""
    return W._fold(re.sub(r"#\d+$", "", words.strip()))


def drop_join_notes(a, old):
    """Drop from model-shape `a` the note on each `+<word>` of wordplay `old` that `a["wp"]`, its
    mended form, no longer writes as a span of its own. Left behind, the note named no span and
    failed the first check (27 of 29 such failures on 12-10 were a mend's own), or landed on the
    leaf the word was folded into ("takes" on `[Doctor takes]MO`) in place of that leaf's note."""
    notes, wp = a.get("notes"), a.get("wp")
    if not isinstance(notes, dict) or not isinstance(wp, str) or wp == old:
        return
    joins = {_named(w) for m in _JOIN_WORDS.finditer(old) for w in re.findall(r"<([^<>]*)>", m[1])} - {""}
    if not joins:
        return
    try:
        joins -= {_named(str(s[k])) for s, k in W._spans(W.parse(wp), True)}
    except W.WordplayError:
        return
    for key in [k for k in notes if _named(k) in joins]:
        del notes[key]


def _in_notes(a, clue):
    """validate_shape_ops.mend_in_phrase_notes on model-shape `a`: a note saying a bare container's leaf means "in" its letters in
    other words than the rule reads. Changes a note only, never the `wp`."""
    wp, notes = a.get("wp"), a.get("notes")
    if not (isinstance(wp, str) and clue and isinstance(notes, dict)):
        return False
    try:
        return validate_shape_ops.mend_in_phrase_notes(W.parse(wp, clue), notes)
    except W.WordplayError:
        return False


#: mend_wp's name for _in_notes, which is no MODEL_MENDS entry as it rewrites a note and leaves the wp.
IN_NOTE = "inPhraseNote"


def mend_wp(a, clue, answer, only=None):
    """Rewrite model-shape annotation `a`'s `wp` in place with each MODEL_MENDS mend (or those named in
    `only`) in turn; the names of the mends that changed it."""
    done = []
    for m in MODEL_MENDS:
        if only is not None and m.name not in only:
            continue
        wp = a.get("wp") if isinstance(a, dict) else None
        if not (isinstance(wp, str) and clue and answer and all(g in wp for g in m.guard)):
            continue
        try:
            tree = W.parse(wp, clue)
            if validate_shape_ops.declared_unsignalled(tree, a.get("notes")):
                continue
            new = m.transform(W.parse(wp, clue), clue, answer, a)
        except W.WordplayError:
            continue
        if new is None or new == wp:
            continue
        a["wp"] = new
        drop_join_notes(a, wp)
        done.append(m.name)
    if isinstance(a, dict) and (only is None or IN_NOTE in only) and _in_notes(a, clue):
        done.append(IN_NOTE)
    return done


# ---------- annotation menders ----------

@dataclass(frozen=True)
class Mender:
    """One annotation mender. Its module holds only what it detects and changes:

      stored(puzzle, path) -> (done, left[, after_write])   mend a puzzle's stored annotations in place;
                                                            `after_write` is called once the file is written
      fresh(a, entry, entries, puzzle) -> bool              mend one clue `a` of a run's _ann file in place
                                                            (`entry` None: a key naming no clue)

    The walk, dry run, write and report are sweep()'s, and annotate_check's STEPS and applied_mends()'s."""
    name: str          # the sweep's argument
    stage: str         # where annotate_check runs it (STAGES)
    module: str        # imported when it runs: the menders import modules that import this one
    said: str          # annotate_check's line on what it changed
    left_said: str = ""    # "applied" stage: the line over what it left
    issue: str = ""        # "applied" stage: what keeps the check open while something is left ({} clues)
    stored: str = "stored"
    fresh: str = "fresh"
    ids: str = ""          # the function giving the puzzles a bare sweep walks ("": every one)


#: annotate_check's places for a mender, in the order it reaches them: three in its mends of the _ann file
#: (`fresh`), then the puzzle file as applied (`stored`).
STAGES = ("blocks", "signals", "labels", "applied")

# In the order annotate_check runs them.
MENDERS = (
    Mender("cryptic_definition", "blocks", "mend_cryptic_definition",
           "cryptic definition blocks that gave letters or named the answer, mended"),
    Mender("cryptic_definition_notes", "blocks", "mend_cryptic_definition",
           "cryptic definition notes holding the answer's letters inside a longer word, blanked to ...",
           stored="stored_notes", fresh="fresh_notes"),
    Mender("bare_signal", "signals", "mend_bare_signal",
           "link words filed as anagram indicators, the anagram filed unsignalled with the standard note",
           ids="queued"),
    Mender("fit_labels", "labels", "mend_fit_labels", "definitionFit relation labels dropped"),
    Mender("crossref_words", "applied", "mend_crossref_words",
           "blocks with no clue words that stand for a cross-reference number, given it as their `words`",
           left_said="blocks with no clue words, and the clue's bare numbers do not pair with them one to one "
                     "(give each such block its number as `words`, with its `at`)"),
    Mender("stale_offsets", "applied", "repairs",
           "definition `at` offsets that did not point at their text, set to the one place it occurs",
           left_said="definition `at` offsets that do not point at their text, and the text does not occur "
                     "exactly once, so none is chosen (set `at` to the right offset)",
           issue="{} definition offset(s) not at their text", stored="stale_offsets"),
    Mender("removed_word_ends", "applied", "repairs",
           "definitions that quoted the clue's `removedWord` at an end, cut to the words before or after it",
           stored="removed_word_ends"),
)


def stale_offsets(puzzle, path):
    """The "stale_offsets" mender (definitions.mend_stale_offsets)."""
    import definitions
    return definitions.mend_stale_offsets(puzzle)


def removed_word_ends(puzzle, path):
    """The "removed_word_ends" mender (definitions.mend_removed_word_ends)."""
    import definitions
    return definitions.mend_removed_word_ends(puzzle)


def mender_fn(mender, half):
    """The function `mender` names as `half` ("stored", "fresh", "ids")."""
    return getattr(importlib.import_module(mender.module), getattr(mender, half))


def load_menders():
    """Import every mender's module now (tools/check_chain.py loads what it will run before it forks)."""
    for m in MENDERS:
        importlib.import_module(m.module)


def sweep(mender, targets=(), write=False):
    """`mender`'s stored half over the puzzles `targets` (ids or files; none named: those its `ids` gives, else every
    published file), written only when `write`. mend_common's report: {path: {"done": {entry id: {"old", "new"}},
    "left": [why]}}."""
    import fetch_puzzle
    import puzzle_io
    import mend_common
    import puzzle_paths
    from groups import entry_id
    stored = mender_fn(mender, "stored")

    def mend_file(path):
        path = Path(path)
        puzzle = puzzle_io.read_puzzle_file(path)
        before = copy.deepcopy(puzzle.get("entries") or [])
        _, left, *after_write = stored(puzzle, path)
        done = {entry_id(e): {"old": old, "new": e} for old, e in zip(before, puzzle.get("entries") or []) if old != e}
        if write and done:
            mend_common.save(path, puzzle)
            for settle in after_write:
                settle()
        return done, left

    with puzzle_paths.listed_once():
        if targets:
            paths = [fetch_puzzle.resolve_puzzle(t) for t in targets]
        elif mender.ids:
            paths = [p for p in map(puzzle_paths.find_listed, mender_fn(mender, "ids")()) if p]
        else:
            paths = puzzle_paths.puzzle_files()
        return mend_common.mend_paths(map(str, paths), mend_file)


def main(argv):
    import argparse
    import mend_common
    ap = argparse.ArgumentParser(description="Sweep one annotation mender over stored puzzles; a dry run without "
                                             "--write.")
    ap.add_argument("name", choices=[m.name for m in MENDERS])
    ap.add_argument("targets", nargs="*", help="puzzle ids or files (default: every puzzle the mender walks)")
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", help="write {path: {done: {entry: {old, new}}, left: [why]}} here")
    args = ap.parse_intermixed_args(argv)
    report = sweep(next(m for m in MENDERS if m.name == args.name), args.targets, args.write)
    if args.report:
        mend_common.write_report(args.report, report)
    verb = "mended" if args.write else "mendable"
    for path, r in report.items():
        if r["done"]:
            print(Path(path).stem, ", ".join(r["done"]), verb)
        for line in r["left"]:
            print("LEFT", Path(path).stem, line)
    clues = sum(len(r["done"]) for r in report.values())
    print(f"{clues} clues in {sum(bool(r['done']) for r in report.values())} puzzles {verb}; "
          f"{sum(len(r['left']) for r in report.values())} left")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
