"""A link word filed as an anagram indicator (validate_shape_ops.bare_word_anagram_signals: "A dance
from Burma", ana<from>(Burma)), where the profile lets the anagram go unsignalled: file the bare
anagram with the standard note, and the freed word falls out as a link word.

Only the clue code can read one way is mended (refusal() says what is left to the model):
  * the anagram is the whole wordplay, its fodder the clue's words as printed, giving the answer's letters;
  * one definition, then the freed words, then the fodder (or fodder, freed words, definition), and no
    other word in the clue but an article;
  * the freed words are a plain link (PLAIN_LINKS);
  * nothing else in the clue could be the signal the model missed (signal_word());
  * no note explains the freed words as the signal (prose_refusal()). A walkthrough or surface sentence
    that does is reworded where it says nothing else (reword()), else the clue is left.

On a fresh annotation in a BANDED puzzle (a setter measured to leave the signal out often) the link may be any
words the checker says cannot signal (BARE_SIGNAL_WORDS), standing anywhere, beside other such words; and a
walkthrough that cannot be reworded is replaced by plain_walkthrough(). The definition's guard is unchanged.

Registered in tools/repairs.py MENDERS as bare_signal: annotate_check runs fresh() (mend_model, on a model-shape
annotation); `python3 tools/repairs.py bare_signal` runs stored() over the puzzles with a queued bareAnagramSignal row.
"""
import copy
import re

import annotation
import style_profile
import validate_annotations as V
import wordplay
from groups import entry_id
from apply_annotations import normalize
from validate_shape_ops import BARE_SIGNAL_WORDS, NO_SIGNAL_NOTE, unsignalled_anagrams

#: The link words that join a definition to its wordplay and never say "rearrange". "here", "so", "how",
#: "what", "it's", "there's", "does" and the like are as often part of the definition, or the joke: left.
PLAIN_LINKS = frozenset(
    ["in", "of", "for", "from", "as", "to", "by", "with", "at", "on", "is", "are", "be", "has", "have",
     "to be", "to have", "is in", "are in", "is for", "from being"]
    + [f"{p} {d}" for p in ("in", "for", "from", "of") for d in ("a", "an", "the", "this", "these", "it", "them")])

ARTICLES = frozenset({"a", "an", "the"})

#: The style bands whose fresh annotations get the wider mend (tools/data/style_profiles.json).
BANDED = frozenset({"canberra-sunday-1987-1990"})

#: Words a setter builds a signal from that the indicator counts do not all hold ("might make", "what one
#: may get from"): one anywhere in the definition leaves the clue to a reader.
_HEDGE = frozenset("""might may can could would should must will shall make makes made making get gets getting got
    become becomes becoming turn turns turned turning give gives given giving produce produces produced form forms
    formed use uses used possibly perhaps maybe somehow otherwise""".split())

#: A definition word filed as an anagram indicator at least this often may be the real signal.
_SIGNAL_USES = 3

#: A sentence about how the clue signals its shuffle: the word it names is no longer a signal.
_SIGNAL_TALK = re.compile(
    r"\b(?:signal\w*|indicat\w+|instruct\w*|cues?|cued|linking? words?|link(?:s|ed|ing)?|preposition\w*|"
    r"(?:small|little|short|light|faint|bare|tiny|slight|quiet|mild) (?:word|hint|nudge|touch)|"
    r"anagram\w* (?:word|hint|sign|marker)|no (?:other )?(?:word|sign|hint)|only (?:word|hint|sign|nudge)|"
    r"(?:hint|nudge|clue|licence|warrant|invitation|order)s? to (?:re|shuffle|mix|scramble|jumble)|"
    r"the word\b|word ['\"‘“]|(?:asks?|tells?) (?:you|us|for|the)\b|"
    r"anagrams|(?:lightly|loosely|faintly|barely)\b|x \w+ y\b|(?:old(?:er)?|early)[- ](?:style|times|clues?|puzzles?))", re.I)

#: Talk of the shuffle beside a named word: "made out of", "stands for", "means".
_SENSE_TALK = re.compile(r"\b(?:in the sense|meaning|read as|stands? for|as in|made (?:out )?of|made from|"
                         r"does the (?:work|job)|doing the (?:work|job))\b", re.I)

_OPEN, _SHUT = "(?<![A-Za-z])['‘\"“]", "['’\"”](?![A-Za-z])"


def _words(text):
    return re.findall(r"[a-z0-9]+(?:'[a-z]+)*", str(text or "").lower().replace("’", "'"))


def _tokens(clue):
    """[(start, end, word)] of the clue's words, less a printed word count at its end ("(three words)")."""
    cut = re.search(r"\s*\([^()]*(?:\bwords?\b|\d)[^()]*\)\s*[.?!]*\s*$", clue)
    text = clue[:cut.start()] if cut else clue
    return [(m.start(), m.end(), m.group().lower().replace("’", "'"))
            for m in re.finditer(r"[^\W_]+(?:['’][^\W_]+)*", text)]


def _anagram_uses(phrase):
    return V._role_counts(V.indicator_role_key(phrase)).get("anagram", 0)


def signal_word(definition):
    """A word or phrase of `definition` that could be the anagram signal; "" when none. A definition of one word
    besides its articles is that word's own: the clue would have no definition if it signalled."""
    words = _words(definition)
    if hedge := [w for w in words if w in _HEDGE]:
        return hedge[0]
    if len([w for w in words if w not in ARTICLES]) < 2:
        return ""
    for n in (1, 2, 3):
        for i in range(len(words) - n + 1):
            run = words[i:i + n]
            if not set(run) <= BARE_SIGNAL_WORDS and _anagram_uses(" ".join(run)) >= _SIGNAL_USES:
                return " ".join(run)
    return ""


def _names(text, freed):
    """Whether `text` quotes the freed words: alone, one of them alone, or opening or ending a longer quotation."""
    words = _words(freed)
    phrase = r"[\s,]+".join(map(re.escape, words)).replace("'", "['’]")
    alone = "|".join(map(re.escape, [w for w in words if w not in ARTICLES])) or phrase
    pattern = (f"{_OPEN}{phrase}(?![A-Za-z])|(?<![A-Za-z]){phrase}[,.!?]?{_SHUT}|"
               f"{_OPEN}(?:{alone})[,.!?]?{_SHUT}")
    return bool(re.search(pattern, text, re.I))


def prose_refusal(ann, freed):
    """Why the hint's own words would still speak of the freed words as the signal; "" when none does."""
    prose = dict(annotation.explanation(ann))
    for i, d in enumerate(ann.get("definitions") or []):
        prose.update({f"definition {k}": d.get(k) for k in ("note", "meaning")})
    for i, p in enumerate(ann["wordplay"].get("parts") or []):
        prose[f"fodder note {i}"] = p.get("note")
    for key, text in prose.items():
        if not text:
            continue
        if _names(str(text), freed):
            return f"{key} quotes the freed word"
        if key in ("surface", "definitionFit") or key.startswith("definition "):
            continue
        for s, _ in _clauses(str(text).replace(STANDARD_SENTENCE, "").strip()):
            if _others_link(s, freed) or _FALSE_SIGNAL.search(s) and not _names(s, freed):
                continue
            if _SIGNAL_TALK.search(s):
                return f"{key} speaks of a signal"
            if _reads(s, freed):
                return f"{key} reads the freed word"
    return ""


#: The sentence a walkthrough gets in place of its talk of a signal, where nothing left says the letters move.
STANDARD_SENTENCE = f"The letters are rearranged, though {NO_SIGNAL_NOTE}."

_SHUFFLED = re.compile(r"rearrang|shuffl|scrambl|jumbl|recast|re-?order|reshuffl|rework|remade|swapp?|exchanged|"
                       r"\b(?:new|another|different) (?:order|form|arrangement)|\bmixed\b|\banagram of\b|\bis an anagram\b",
                       re.I)

#: A clause beside one taken out that compares it with other setters' signals ("modern setters would give a
#: plainer one") is about the same thing: it goes too where it says nothing else, else the clue is left.
#: A comparison with the signal wherever it stands ("a modern setter would give a plainer one").
_COMPARES = re.compile(r"\b(?:plainer|clearer|stronger|firmer|sharper|fuller) (?:\w+ )?(?:one|word|signal)\b|\bgive-?away\b|"
                       r"\b(?:this|so) loose(?:ly)?\b|\blooseness\b", re.I)

#: A verb that lets a clause stand alone once the one introducing it is gone ("The six letters rearranged." has none).
_FINITE = re.compile(r"\b(?:is|are|was|were|am|be|gives?|makes?|rearranges?|go(?:es)?|turns?|becomes?|lie|lies|appears?|"
                     r"spells?|finds?|has|have|had|can|must|will|would|needs?|supplies|forms?|yields?|hides?)\b", re.I)

_ABOUT_SETTERS = re.compile(r"\b(?:setters?|solvers?|modern|nowadays|today)\b", re.I)

#: Every word a sentence about how a clue signals its shuffle may use and still say nothing else. A word not here
#: (a definition, a place, a person, "looks", "split") is another fact, and the clue is left to the model.
_TALK_WORDS = frozenset("""a about age all allow allowed almost alone also an and anagram anagrams another answer
    answer's any are arrangement as ask asks at avoid bare barely be become becomes becoming being beyond built but
    by can candidate care carries change changed changing clear clearer clearly firmer sharper fuller clue clue's clues common contain contained
    convention conventional could do does due early easily eight eleven else entry era exactly exchange exchanged
    faint faintly fashioned fifteen first five fodder for form formed found four fourteen from gave general give given
    gives giving habit hardly has have here hide hides hint hints hold holds in inclined indicate indicator
    instead instruction into is it it's its itself join joining joins just kind lay leave leaves left let letter
    letters light lighter lightly like link links little loose loosely looseness looser made make makes manner many mark
    marked marking marks material mean meaning means meant measure mere merely modern modern's more much must need
    needed new nine no not notice notices now of offers often old older on one only or order ordinary other out over
    period plain plainer plainly plus point points puzzle puzzles quiet raw read reads rearrange rearranged rearrangement
    rearrangements rearranges rearranging recast remade reordered result reworked rule same say saying says second
    sense set setter setter's setters seven shape short shuffle shuffled sign signal signalled signalling signals
    simply six slender slight slightly slim small so sole solver solver's some something sometimes speaking
    standards stand statement still strong stronger style such supplies swap swapped swapping take taken takes tell
    tells ten than that the them themselves then there these they thin thing this those three times to traded turn
    turned turning turns twelve two typical unusual unusually up us use used uses usual usually very wanted was way
    we weak were what when where which while whole whose with within word words work working works would yet
    you""".split())

_QUOTED = re.compile(r"(?<![A-Za-z])['‘\"“](.+?)['’\"”](?![A-Za-z])")
_CAPS = re.compile(r"(?<![A-Za-z])[A-Z][A-Z.'’\-]*(?![a-z])(?:[ ,]+[A-Z][A-Z.\-]*(?![a-z]))*")

#: A clause that says another word only looks like the signal stays true with no signal at all.
_FALSE_SIGNAL = re.compile(r"\b(?:looks|sounds|seems|reads) (?:like|as)\b.*\b(?:signal|indicator|anagram word)\b.*\bbut\b",
                           re.I)

#: A clause opening like this leans on the one before it.
_LEANS = frozenset("it its it's this that these those which so such both instead and but yet then hence thus also "
                   "here they he she as meaning because either neither too".split())


#: "'a' is a link word", of a word not freed: true as it stands, and says nothing of the shuffle.
_OTHERS_LINK = re.compile(r"\s*(?:the )?['‘\"“]([\w ]+)['’\"”] (?:is|only|just)(?: (?:a|the|only|merely|just))? "
                          r"(?:link(?:ing)?(?: word)?|links|joins|joiner)[.;:]*\s*", re.I)

#: A kept clause that offers something else as the nudge to shuffle ("'Range' may also hint at arranging",
#: "which helps the hint along"): perhaps the real signal, and either way not "no word signals it". Also a
#: clause that leans on the signal taken out.
_OTHER_HINT = re.compile(r"\b(?:the|that) (?:surface )?(?:hint|nudge)\b|\bhints? at (?:re)?arrang|"
                         r"\bhints? at (?:an|the) anagram|"
                         # "one" meaning the signal taken out: "'Dirty' looks like one", "often left one unmarked"
                         r"\b(?:looks?|sounds?|seems?) like one\b|\bsuggests one\b|\b(?:left|leave) one\b", re.I)


#: "made from AN APE": says what the answer is made of, in words that stand whatever the clue's own word does.
_MADE_OF = re.compile(r"\b[Mm]ade (?:out )?(?:from|of) (?=[A-Z]+(?![a-z]))")


def _reads(clause, freed):
    """Whether `clause` reads the freed words as a way of saying the letters move ("'of', in the sense made from")."""
    return bool(_SENSE_TALK.search(_MADE_OF.sub("", clause))
                and re.search(r"(?<!\w)" + re.escape(freed) + r"(?!\w)", _MADE_OF.sub("", clause), re.I))


def _others_link(clause, freed):
    m = _OTHERS_LINK.fullmatch(clause)
    return bool(m and not set(_words(m.group(1))) & set(_words(freed)))


def _talk_about(clause, freed):
    """Whether `clause` names the freed words as the signal, or speaks of how the shuffle is signalled."""
    if _others_link(clause, freed):
        return False
    return bool(_names(clause, freed) or _SIGNAL_TALK.search(clause) or _reads(clause, freed))


def _only_talk(clause, freed, fodder, answer):
    """Whether `clause` says nothing but how the shuffle is signalled: its words are _TALK_WORDS, the freed
    words, the fodder or the answer."""
    words = [w for p in fodder for w in p["words"].split()]
    own = {wordplay.letters(" ".join(words[i:j])) for i in range(len(words)) for j in range(i + 1, len(words) + 1)}
    own |= {wordplay.letters(answer)}
    allowed_quotes = (_words(freed), _words(" ".join(words)))
    for quoted in _QUOTED.findall(clause):
        got = _words(quoted)
        if got not in allowed_quotes and not set(got) <= _TALK_WORDS:
            return False
    rest = _QUOTED.sub(" ", clause)
    for run in _CAPS.findall(rest):
        if wordplay.letters(run) in own:
            rest = rest.replace(run, " ", 1)
        elif len(wordplay.letters(run)) > 1:
            return False
    return all(w in _TALK_WORDS or re.fullmatch(r"19\d\ds?", w) or w == "s" for w in _words(rest))


def _clauses(text):
    """[(clause, the space after it)] of `text`: its sentences, cut again at ";" and ":". Nothing is cut inside
    a quotation or after an initial."""
    held = _QUOTED.sub(lambda m: "x" * len(m.group()), text)
    cuts = [(m.start(), m.end()) for m in re.finditer(
        r"(?:(?<=[;:])|(?<=[.!?])(?<![\s.][A-Z]\.)(?<!Mr\.)(?<!Dr\.)(?<!St\.)(?<!Mrs\.))\s+", held)]
    out, start = [], 0
    for a, b in cuts:
        out.append((text[start:a], text[a:b]))
        start = b
    out.append((text[start:], ""))
    return out


def reword(walk, freed, fodder, answer):
    """The walkthrough `walk` with each clause that only says how the freed words signal the shuffle taken out,
    every other clause as it was; STANDARD_SENTENCE stands in the first one's place unless what is left says the
    letters move. None where a clause says more than that, or what is left leans on one taken out."""
    units = _clauses(walk)
    gone = set()
    for i, (clause, _) in enumerate(units):
        if not _talk_about(clause, freed) or (_FALSE_SIGNAL.search(clause) and not _names(clause, freed)):
            continue
        if not _only_talk(clause, freed, fodder, answer):
            return None
        gone.add(i)
    if not gone:
        return walk     # only a remark on another word matched
    fodder_run = re.compile(r"(?<![A-Za-z])(?:" + "|".join(re.escape(p["words"]) for p in fodder) + r")(?![A-Za-z])", re.I)

    def leftover(i):
        """Whether kept clause `i` was part of the talk taken out: it compares signals, or it is a fragment the
        removed clause introduced, naming no fodder."""
        clause = units[i][0]
        return bool(_COMPARES.search(clause) or {i - 1, i + 1} & gone and _ABOUT_SETTERS.search(clause)
                    or i - 1 in gone and units[i - 1][0].endswith(":") and not _FINITE.search(clause)
                    and not fodder_run.search(clause))

    while more := {i for i in range(len(units)) if i not in gone and leftover(i)}:
        if not all(_only_talk(units[i][0], freed, fodder, answer) for i in more):
            return None
        gone |= more
    for i, (clause, _) in enumerate(units):
        if i in gone:
            continue
        # "the 'a' itself gives no letter": a remark on a word of the freed ones, whose talk is gone
        if any(set(_words(q)) & set(_words(freed)) for q in _QUOTED.findall(clause) if len(_words(q)) == 1):
            return None
        if _OTHER_HINT.search(clause):
            return None
        first = (_words(clause) or [""])[0]
        if i - 1 in gone and first in _LEANS or i + 1 in gone and clause.endswith(":"):
            return None
    kept = [c for i, (c, _) in enumerate(units) if i not in gone]
    say = None if any(_SHUFFLED.search(c) for c in kept) else min(gone)
    out = []
    after = False   # the clause before this one was taken out or added
    for i, (clause, space) in enumerate(units):
        if i in gone:
            if i == say:
                out.append(STANDARD_SENTENCE)
            after = True
            continue
        if clause.endswith((";", ":")) and (i + 1 in gone or i + 1 == len(units)):
            clause = clause[:-1] + "."
        if (after or not out or out[-1].endswith(".")) and clause[:1].islower():
            clause = clause[0].upper() + clause[1:]
        out.append(clause)
        after = False
    return " ".join(out)


def _reworded(ann, freed, fodder, answer):
    """(refusal, the explanation with its walkthrough and surface reworded) for a hint whose prose speaks of the
    freed words as the signal."""
    prose = dict(annotation.explanation(ann))
    changed = False
    for key in ("walkthrough", "surface"):
        text = str(prose.get(key) or "")
        if not text or not (_talk_about(text, freed) if key == "walkthrough" else _names(text, freed)):
            continue
        new = reword(text, freed, fodder, answer)
        # a surface says what the clue seems to mean: the standard sentence is no such thing
        if new is None or key == "surface" and STANDARD_SENTENCE in new:
            return f"{key} says more than the signal", None
        prose[key], changed = new, True
    return "", prose if changed else None


def _fodder(tree):
    """The anagram's leaves as the clue's words as printed, or None."""
    out = []
    for p in tree.get("parts") or []:
        if not isinstance(p, dict) or "op" in p or not p.get("words") or p.get("redacted") or p.get("unchecked"):
            return None
        if p.get("gives"):
            if wordplay.letters(p["gives"]) != wordplay.letters(p["words"]):
                return None
            p = {k: v for k, v in p.items() if k != "gives"}
        out.append(dict(p))
    return out or None


def refusal(ann, clue, answer):
    """Why the stored annotation `ann` is left to the model; "" when mend() takes it."""
    return _judge(ann, clue, answer)[0]


def plain_walkthrough(fodder):
    """The walkthrough of a banded fresh clue whose own cannot be reworded: the letters used, and no signal."""
    used = " + ".join(wordplay.letters(p["words"]).upper() for p in fodder)
    return f"The letters of {used} give the answer. {STANDARD_SENTENCE}"


def mend(ann, clue, answer, banded=False):
    """A copy of the stored annotation `ann` with its link-word indicator freed and the anagram noted as
    unsignalled; None where refusal() says why not."""
    why, fodder, freed = _judge(ann, clue, answer, banded)
    if why:
        return None
    new = copy.deepcopy(ann)
    tree = new["wordplay"]
    del tree["indicators"]
    at = next((i for i, p in enumerate(fodder) if not p.get("note")), 0)
    note = str(fodder[at].get("note") or "").rstrip(" .;")
    fodder[at]["note"] = f"{note}; {NO_SIGNAL_NOTE}" if note else NO_SIGNAL_NOTE
    tree["parts"] = fodder
    if prose := _prose(ann, freed, fodder, answer, banded)[1]:
        new["explanation"] = prose
    feats = new.get("features")
    if isinstance(feats, dict) and set(_words(feats.get("misdirectedWord"))) & set(_words(freed)):
        del feats["misdirectedWord"]
    return new


def _prose(ann, freed, fodder, answer, banded):
    """_reworded(), or for a banded clue whose walkthrough cannot be reworded, plain_walkthrough() in its place."""
    why, prose = _reworded(ann, freed, fodder, answer)
    if not banded:
        return why, prose
    new = {**ann, "explanation": prose} if prose else ann
    if not why and not prose_refusal(new, freed).startswith("walkthrough"):
        return why, prose
    rest = {k: v for k, v in annotation.explanation(ann).items() if k != "walkthrough"}
    why, prose = _reworded({**ann, "explanation": rest}, freed, fodder, answer)
    return why, None if why else {**(prose or rest), "walkthrough": plain_walkthrough(fodder)}


def _judge(ann, clue, answer, banded=False):
    """(refusal, fodder leaves, freed words)."""
    def no(why):
        return why, None, None
    tree = (ann or {}).get("wordplay")
    if not isinstance(tree, dict) or tree.get("op") != "anagram" or tree.get("unchecked") \
            or not V.bare_word_anagram_signals(tree):
        return no("not a bare anagram with a link-word indicator")
    if ann.get("alsoWordplay"):
        return no("a second route")
    if extra := set(ann) - {"definitions", "wordplay", "explanation", "features", "spelling"}:
        return no("flagged " + ",".join(sorted(extra)))
    fodder = _fodder(tree)
    if fodder is None:
        return no("the fodder is not the clue's words as printed")
    letters = "".join(wordplay.letters(p["words"]) for p in fodder)
    want = wordplay.letters(answer)
    if sorted(letters) != sorted(want) or letters == want:
        return no("the fodder's letters are not the answer's, shuffled")
    defs = ann.get("definitions") or []
    if len(defs) != 1 or defs[0].get("indicators") or "at" not in defs[0]:
        return no("not one definition")
    inds = tree["indicators"]
    if any("at" not in x for x in inds + fodder):
        return no("a word has no place in the clue")
    inds = sorted(inds, key=lambda i: i["at"])
    start, end = inds[0]["at"], inds[-1]["at"] + len(inds[-1]["text"])
    freed = clue[start:end]
    if _words(freed) != [w for i in inds for w in _words(i["text"])]:
        return no("the indicator is two separate runs")
    if banded:
        if not set(_words(freed)) <= BARE_SIGNAL_WORDS:
            return no("a freed word may be a signal")
    elif " ".join(_words(freed)) not in PLAIN_LINKS:
        return no("the freed words are no plain link")
    d0, d1 = defs[0]["at"], defs[0]["at"] + len(defs[0]["text"])
    f0 = min(p["at"] for p in fodder)
    f1 = max(p["at"] + len(p["words"]) for p in fodder)
    if not banded and not (d1 <= start and end <= f0 or f1 <= start and end <= d0):
        return no("the freed words are not between the definition and the fodder")
    spans = [(d0, d1), (start, end)] + [(p["at"], p["at"] + len(p["words"])) for p in fodder]
    for a, b, word in _tokens(clue):
        if not any(x <= a and b <= y for x, y in spans) and word not in (BARE_SIGNAL_WORDS if banded else ARTICLES):
            return no("another word of the clue is uncovered")
    if found := signal_word(defs[0]["text"]):
        return no(f"the definition holds a possible signal ({found})")
    why, prose = _prose(ann, freed, fodder, answer, banded)
    if why:
        return no(why)
    new = {**ann, "explanation": prose} if prose else ann
    if why := prose_refusal(new, freed):
        return no(why)
    return "", fodder, freed


def mend_model(a, entry, entries, puzzle):
    """mend() for the model-shape clue `a` (`wp`, `notes`), in place; True when it was mended. Only where the
    puzzle's style profile lets an anagram go unsignalled, and only where the mended clue reads back as that."""
    wp = a.get("wp") if isinstance(a, dict) else None
    if not (isinstance(wp, str) and wp.lstrip().startswith("ana<") and annotation.is_model(a)) \
            or style_profile.of(puzzle).level("anagram.unsignalled") == "error" \
            or entry.get("group") or entry.get("alteration") or entry.get("wordplaySource") \
            or entry.get("definitionSource"):
        return False
    clue = (entry.get("clue") or {}).get("text") or ""
    banded = bool(BANDED & set(style_profile.of(puzzle).ids))
    try:
        stored = normalize(a, entry, entries)
        new = mend(stored, clue, entry.get("solution") or "", banded)
        if new is None:
            return False
        out = copy.deepcopy(a)
        out["wp"] = re.sub(r"^(\s*ana)(?:<[^<>]*>)+", r"\1", wp)
        out["wp"] = re.sub(r"\](?=[A-Za-z])[A-Za-z.'’]+", "]", out["wp"])
        gone = {tuple(_words(i["text"])) for i in stored["wordplay"]["indicators"]}
        notes = {k: v for k, v in (out.get("notes") or {}).items()
                 if tuple(_words(re.sub(r"#\d+$", "", k))) not in gone}
        notes.update({p["words"]: p["note"] for p in new["wordplay"]["parts"] if p.get("note")})
        out["notes"] = notes
        for key, text in annotation.explanation(new).items():
            if text != annotation.explanation(stored).get(key):
                (out if key in out else out.setdefault("explanation", {}))[key] = text
        if "misdirectedWord" in out and "misdirectedWord" not in (new.get("features") or {}):
            out["misdirectedWord"] = "none"
        read = normalize(out, entry, entries)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    if not unsignalled_anagrams(read.get("wordplay")) or V.bare_word_anagram_signals(read["wordplay"]):
        return False
    a.clear()
    a.update(out)
    return True


# ---------- the stored sweep ----------

RULE = V.BARE_SIGNAL_RULE


def _only_bare_signal(reason):
    names = re.findall(r"(?:^|; )([A-Za-z][\w-]*)(?=:|;|$)", str(reason))
    return bool(names) and set(names) == {RULE}


def _queued_rows():
    """{puzzle id: {clue key: row}} of the queue's rows for this finding."""
    import shape_queue as Q
    by_pid = {}
    for r in Q.load_all():
        pid, _, clue = r["id"].partition("#")
        if RULE in str(r.get("reason")):
            by_pid.setdefault(pid, {})[clue] = r
    return by_pid


def queued():
    """The puzzles a sweep that names none walks."""
    return sorted(_queued_rows())


def fresh(a, entry, entries, puzzle):
    """mend_model, for a clue of an _ann file."""
    return entry is not None and mend_model(a, entry, entries, puzzle)


def stored(puzzle, path):
    """Mend the puzzle's queued clues, each mend the validator passes with its queue row gone: (ids mended, [left,
    with why], the queue rows' removal once the file is written)."""
    import fix_shape_suspects
    import shape_queue as Q
    rows = _queued_rows().get(puzzle["id"])
    if not rows:
        return [], []
    profile = style_profile.of(puzzle).level("anagram.unsignalled")
    fixes, left = [], []
    for k, e in enumerate(puzzle["entries"]):
        row = rows.get(Q.clue_key(e))
        ann = e.get("annotation")
        if not row:
            continue
        if not ann:
            left.append(f"{row['id']}: no hint")
            continue
        clue = e["clue"].get("text", "")
        if not _only_bare_signal(row.get("reason", "")):
            why = "queued for another finding too"
        elif profile == "error":
            why = "the profile refuses an unsignalled anagram"
        elif e.get("group") or e.get("alteration") or e.get("wordplaySource") or e.get("definitionSource") \
                or e.get("alsoLeads"):
            why = "a linked or altered entry"
        else:
            why = refusal(ann, clue, e.get("solution") or "")
        if why:
            left.append(f"{row['id']}: {why}")
            continue
        fixes.append((k, row, mend(ann, clue, e.get("solution") or "")))
    if not fixes:
        return [], left
    allowed = V.load_backlog()
    base = fix_shape_suspects.puzzle_errors(puzzle, path, allowed)

    def judge(chosen):
        """The errors the chosen mends add, judged with their rows gone; and the hidden clues among them."""
        trial = copy.deepcopy(puzzle)
        for k, _, new in chosen:
            trial["entries"][k]["annotation"] = copy.deepcopy(new)
        gone = {row["id"] for _, row, _ in chosen}
        with Q.locked():
            held = Q.load_all()
            Q.save_all([r for r in held if r["id"] not in gone])
        try:
            added = fix_shape_suspects.puzzle_errors(trial, path, allowed, committed=puzzle) - base
            _, _, warnings = V.validate_puzzle(copy.deepcopy(trial))
            _, _, before = V.validate_puzzle(copy.deepcopy(puzzle))
            tags = tuple(f"{trial['entries'][k]['number']}{trial['entries'][k]['direction'][0].upper()}:"
                         for k, _, _ in chosen)
            added |= {w for w in set(warnings) - set(before) if w.startswith(tags)}
            hidden = Q.listed(trial)
        finally:
            with Q.locked():
                Q.save_all(held)
        return sorted(added), [entry_id(trial["entries"][k]) for k, _, _ in chosen if entry_id(trial["entries"][k]) in hidden]

    kept = fixes
    added, hidden = judge(fixes)
    if added or hidden:
        kept = []
        for f in fixes:
            added, hidden = judge(kept + [f])
            if added or hidden:
                left.append(f"{f[1]['id']}: the validator refuses the mend: {added}")
            else:
                kept.append(f)
    for k, _, new in kept:
        puzzle["entries"][k]["annotation"] = new
    gone = {row["id"] for _, row, _ in kept}

    def drop_rows():
        with Q.locked():
            Q.save_all([r for r in Q.load_all() if r["id"] not in gone])

    return [entry_id(puzzle["entries"][k]) for k, _, _ in kept], left, drop_rows
