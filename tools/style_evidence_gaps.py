"""Three more measurements for tools/style_evidence.py: the clue kinds the hint checker refuses.

Read-only; changes no validator rule. docs/STYLE_PROFILES.md section 2.5 holds the result.

  1. indicator-less anagram / homophone / hidden words (`gap_facts`: <kind>Clues, <kind>None, <kind>Mark, <kind>MarkNf)
  2. words joining wordplay and definition that the link list lacks (`link_phrase_facts`: linkRun*, filedOther*)
  3. one-letter abbreviations no dictionary of ours holds (`bare_initial_pairs`)

plus `refusal_rows`: the refusals still queued in tools/data/shape_reannotate (the hints never stored).
"""
import json
import re
from pathlib import Path

import validate_shape_ops
import validate_shape_inside
import validate_shape_warn
from validate_shape_base import _walk
from validate_link import link_vocabulary

KINDS = {"anagram": "ana", "homophone": "sound", "hidden": "hid"}
SHAPES = ("to+verb", "modal+verb", "worth", "in..of", "other")
_MODAL = r"(?:should|could|would|might|may|must|will|can|shall|ought)"
QUEUE_DIR = Path(__file__).resolve().parent / "data" / "shape_reannotate"
#: shape_queue reasons that are the three refusals measured here (the text before the first colon, or a prefix)
REFUSAL_KEYS = {"linkVocab": "link", "noIndicator": "noInd", "unindicatedBare": "noInd", "bareInitial": "bareInitial"}


def _is_mark(text):
    return not re.search(r"[^\W_]", str(text or ""))


def gap_facts(ann, text):
    """{count: 0/1} per kind: clues with a checked, preamble-unexcused op of the kind (<k>Clues), and of those the
    ones with no indicator word and no ? or ! in the clue (<k>None), a "?" or "!" filed as the only indicator
    (<k>Mark), no indicator filed but the clue carries ? or ! (<k>MarkNf)."""
    out = {}
    tree = ann.get("wordplay")
    if not isinstance(tree, dict):
        return out
    excused = validate_shape_ops.preamble_ops(tree, ann)
    try:
        bare = {id(n) for n in validate_shape_ops.unindicated_op_nodes(tree, ann, marks=True)}
    except (TypeError, AttributeError, KeyError):
        bare = set()
    signal = bool(re.search(r"[?!]", text or ""))
    for kind in KINDS:
        nodes = [n for n in _walk(tree) if n.get("op") == kind and not n.get("unchecked") and id(n) not in excused]
        if not nodes:
            continue
        out[kind + "Clues"] = 1
        miss = [n for n in nodes if id(n) in bare]
        if not miss:
            continue
        marks = [n for n in miss if n.get("indicators")]   # a bare node with an indicator holds only marks
        if marks and any(_is_mark(i.get("text") if isinstance(i, dict) else i) for n in marks for i in n["indicators"]):
            out[kind + "Mark"] = 1
        elif signal:
            out[kind + "MarkNf"] = 1
        else:
            out[kind + "None"] = 1
    return out


def shape_of(run, vocab):
    """The shape of a link phrase, read off its words: to+verb, modal+verb, worth, in..of, other."""
    toks = [t.lower().replace("’", "'") for t in re.findall(r"[^\W\d_][\w'’]*", run)]
    for i, t in enumerate(toks):
        nxt = toks[i + 1] if i + 1 < len(toks) else ""
        if t == "to" and nxt and nxt not in vocab:
            return "to+verb"
        if re.fullmatch(_MODAL, t) and nxt:
            return "modal+verb"
    if "worth" in toks:
        return "worth"
    if re.search(r"\bin \w+ of\b", " ".join(toks)):
        return "in..of"
    return "other"


def _runs(misuse):
    """The phrases of a link_vocab_misuse message, "'a b' (b); 'c' (c)"."""
    return [m.group(2) for m in re.finditer(r"""(?:^|; )(['"])(.*?)\1 \(""", misuse)]


def _spans(ann, tree, clue):
    leaf, ind, deff = [], [], []
    for d in ann.get("definitions") or []:
        if isinstance(d, dict) and d.get("text"):
            at = d["at"] if isinstance(d.get("at"), int) else clue.find(d["text"])
            if at >= 0:
                deff.append((at, at + len(d["text"])))
    for n in _walk(tree):
        if "words" in n and isinstance(n.get("at"), int):
            leaf.append((n["at"], n["at"] + len(n["words"])))
        for i in n.get("indicators") or []:
            if isinstance(i, dict) and isinstance(i.get("at"), int):
                ind.append((i["at"], i["at"] + len(str(i.get("text") or ""))))
    return leaf, ind, deff


def _inside(spans, a, b):
    return any(s <= a and b <= e for s, e in spans)


def _edge_phrases(clue, deff):
    """For each definition, the two or three clue words next to it on each side, nearest the definition first
    as written: [(side, [(word, start, end)])]."""
    toks = [(m.group(0).lower(), m.start(), m.end()) for m in re.finditer(r"[^\W\d_][\w'’]*", clue)]
    out = []
    for a, b in deff:
        after = [t for t in toks if t[1] >= b][:3]
        before = [t for t in toks if t[2] <= a][-3:]
        if after:
            out.append(("after", after))
        if before:
            out.append(("before", before))
    return out


def link_phrase_facts(ann, text):
    """Two ways a link phrase shows in a stored clue.
    linkRun<shape>: a stored link run holds a word outside the link vocabulary (what the checker calls linkVocab).
    filedOther<shape>: the words beside a definition read "to + verb", "should + verb" or "worth" and the verb is
    filed as a leaf or an indicator, not left as a link: the same phrase filed some other way (an upper bound:
    a real indicator or leaf such as "to" in a charade also matches). Counted only when the clue has no linkRun."""
    out = {}
    tree = ann.get("wordplay")
    if not isinstance(tree, dict) or not (tree.get("op") or "words" in tree or "gives" in tree):
        return out
    try:
        miss = validate_shape_warn.link_vocab_misuse(tree, ann, text)
    except (TypeError, AttributeError, KeyError, ValueError):
        miss = ""
    vocab = link_vocabulary()
    if miss:
        runs = _runs(miss)
        out["linkRun"] = 1
        out["linkRun:" + (shape_of(runs[0], vocab) if runs else "other")] = 1
        return out
    leaf, ind, deff = _spans(ann, tree, text)
    for _side, win in _edge_phrases(text, deff):
        words = [w[0] for w in win]
        for i, w in enumerate(words[:-1]):
            nxt = win[i + 1]
            if w == "to" and nxt[0] not in vocab:
                shape = "to+verb"
            elif re.fullmatch(_MODAL, w) and nxt[0] not in vocab:
                shape = "modal+verb"
            else:
                continue
            if _inside(leaf, nxt[1], nxt[2]) or _inside(ind, nxt[1], nxt[2]):
                out["filedOther"] = 1
                out["filedOther:" + shape] = 1
                return out
        for w in win:
            if w[0] == "worth" and (_inside(leaf, w[1], w[2]) or _inside(ind, w[1], w[2])):
                out["filedOther"] = 1
                out["filedOther:worth"] = 1
                return out
    return out


def bare_initial_pairs(ann):
    """[(clue words, letter)] of every leaf the bareInitial rule flags (word of 5+ letters giving its first letter)."""
    tree = ann.get("wordplay")
    if not isinstance(tree, dict):
        return []
    try:
        return [(str(n["words"]).lower(), str(n["gives"]).upper()) for n in validate_shape_inside.bare_initial_leaves(tree)]
    except (TypeError, AttributeError, KeyError):
        return []


def refusal_rows():
    """{clue id: kind} for the rows still queued in tools/data/shape_reannotate whose reason is one of REFUSAL_KEYS:
    hints the checker refused and never stored (a row can be redone and leave the queue, so this undercounts)."""
    out = {}
    for f in sorted(QUEUE_DIR.glob("*.json")):
        try:
            rows = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for r in rows if isinstance(rows, list) else []:
            reason = str(r.get("reason") or "")
            for key, kind in REFUSAL_KEYS.items():
                if key in reason:
                    out[(r.get("id"), kind)] = r.get("cause") or ""
    return out
