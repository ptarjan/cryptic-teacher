"""A paper's erratum is a fix to the puzzle, not a preamble.

The Guardian prints its corrections in the note above the clues, the same
field that carries a themed puzzle's special instructions, so a fetch reads
"Clue 5 down should read: ..." as if it were one. apply() reads each erratum
out of the preamble and acts on it:

- "N [across|down] should read <text> [(enumeration)]": that entry's clue
  becomes the text (and enumeration, through enumeration.split).
- "In N across, 'word' should be in italics": the clue gets that italic span.
- "the word X in 6d was changed to Y", "the spelling has been corrected to
  'Y'": the clue already reading Y confirms it; X still there is replaced.
- "For N across read 'word'": the clue's word that reads the same but for
  accents becomes it; "For 'X' read 'Y'" replaces X in the one clue holding it.
- "The following clues should be asterisked: 9 and 16 across, ...": those
  clues get the "* " the page left off.
- "the clue for N has been corrected" (modified, altered, a word restored or
  removed, no longer appears) with no text: the page that carries the note
  carries the corrected clue, so the note is dropped.

A misspelt keyword ("shoould read") is still an erratum.

What is left of the preamble is kept (a themed puzzle's instructions); none
left means no preamble. An erratum that cannot be acted on raises ValueError
naming it, and find() is the write gate's test that no stored preamble still
holds one (puzzle_integrity.check_preamble).

A clue whose words the erratum changes (fold) loses its annotation: it
explained the old words."""

import difflib
import re
import unicodedata

import definitions
import enumeration
from groups import entry_id

DIRECTION = r"(?P<dir>acc?ross|down|ac|dn|a|d)\b"
NUMS = r"(?P<nums>\d+(?:\s*(?:,|&|\band\b|an')\s*\d+)*)"
REF = NUMS + r"\s*(?:" + DIRECTION + ")?"
QUOTE = {'"': '"', "'": "'", "“": "”", "‘": "’"}
QUOTED = r"[\"'‘“][^\"'’”]+[\"'’”]"


def _fuzzy(word):
    """`word`, also when a letter is doubled ("shoould")."""
    return "".join(re.escape(c) + "+" for c in word)


SHOULD = r"(?:" + _fuzzy("should") + r"|shoud|shuold|sould)"
READ = r"(?:" + _fuzzy("read") + r"|raed)"

SHOULD_READ = re.compile(
    r"(?:(?:The )?clue (?:for |to |at )?|In (?:clue )?)?" + REF
    + r"(?:\s*-\s*(?P<last>last word))?\s*(?:[-:,]\s*)?(?:clue\s*)?"
    + SHOULD + r" (?:" + READ + r"\s*[:;,]?|be\s*[:;])\s*", re.I)

#: "For 21 across read 'derrière'" (a word of the clue) or "For 'X' read 'Y'".
FOR_READ = re.compile(
    r"\bFor (?:(?:clue )?" + REF + r"|(?P<q0>" + QUOTED + r")),?\s*" + READ
    + r"\s*:?\s*(?P<q1>" + QUOTED + r")\s*\.?", re.I)

#: "The following clues should be asterisked: 9 and 16 across, 3 down."
ASTERISKED = re.compile(r"(?:The following )?clues? " + SHOULD + r" be asterisked\s*:?\s*"
                        r"(?P<refs>[^.]+)(?:\.|$)", re.I)

ITALIC_WORD = r"(?:in italics|italicised|italicized)"
ITALIC = re.compile(r"[^.]*\b" + ITALIC_WORD + r"\b[^.]*(?:\.|$)", re.I)
#: A sentence naming clues as a set ("the first 12 italicised clues", Genius 219; "clued in italics", bracketed too (Listener 2368),
#: and "the other italicized clues", Azed 2376), or the letter each of them holds (Listener 1479), is the setter's instruction, no correction to the clue
#: a number in it names.
#: A preamble that has its words in italics entered, cut where it prints a slash (Telegraph 17629: "The words in italics,
#: divided as above, are to be fitted into the solution square"): no clue's words are fixed by it.
ITALICS_FITTED = re.compile(r"\bwords\s+in\s+italics\b[^.]*\bare\s+to\s+be\s+(?:fitted|entered)\b", re.I)
ITALIC_COUNT = re.compile(r"\b(?:italicised|italicized)\s+clues\b|\b\d+\s+clues\s+in\s+italics\b"
                          r"|\bclued \(?in italics\b|\ba letter of the alphabet \(in italics\)|" + ITALICS_FITTED.pattern, re.I)

# A dated note in front: "Note added 7 November 2018:", "15/9/2021", "April 20 2023".
DATE = (r"(?:\w+day )?(?:\d{1,2}\s*[A-Z][a-z]+(?: \d{4})?|[A-Z][a-z]+ \d{1,2}(?: \d{4})?"
        r"|\d{1,2}[./]\d{1,2}[./]\d{2,5}|[A-Z][a-z]+ \d{4})")
#: What a note's sentence split leaves behind: "Note added 16 August 2011."
#: or "7 August 2017: 15 down."
LEFTOVER = re.compile(r"(?:Note(?: added| posted)?[,:]?\s*)?(?:" + DATE + r")?\s*[:.,]?\s*(?:"
                      + REF + r")?\s*[:.,]?", re.I)

# A correction that names no new text. Each reads as the paper owning up to a
# change made on the page, never as an instruction for solving: what "may have been altered" (the spacing of a
# Printer's Devilry clue, Listener 2487) is the solver's to find.
FIXED = "|".join(_fuzzy(w) for w in ("corrected", "amended", "changed", "edited", "replaced",
                                     "altered", "deleted", "reinstated", "modified", "updated"))
#: "Some questions have been edited for space purposes" (Cyclops 329): the setter cutting what he quotes, no correction.
NOT_FOR_SPACE = r"(?!\s+for\s+(?:space|length|brevity)\b)"
CORRECTED = re.compile(
    r"\b(?:has|(?<!\bmay )(?<!\bmight )have) been (?:" + FIXED + r")\b" + NOT_FOR_SPACE +
    r""
    r"|\bclues? (?:for |to |at )?\d+\s*(?:" + DIRECTION + r")?\s*(?:was |were |has been |have been )?"
    r"(?:" + FIXED + r")\b"
    r"|\b(?:has|have) been (?:restored|removed|added|inserted) (?:to|from|in|into) (?:clue )?\d"
    r"|\bchanges?\b[^.]*\b(?:has|have) been made to\b[^.]*\bclues?\b"
    r"|\bno longer appears? in the clue\b"
    r"|\b(?:was|were) (?:corrected|amended|changed|edited|garbled|wrongly (?:numbered|listed)|"
    r"(?:originally |inadvertently |temporarily )?(?:left out|omitted|missing)|"
    r"(?:\w+ )?(?:published|uploaded|reprinted) in error)\b"
    # "The misprints and the corrected letters give two ways to complete the title" (Listener 3035): what the
    # solver corrects, not the paper.
    # "Each clue contains a misprint that must be corrected before solving" (Listener 4111, 4180) is the same.
    r"|(?<!\bmust be )(?<!\bmust first be )(?<!\bmust each be )(?<!\bshould be )(?<!\bto be )"
    # "... but the corrected clue does not necessarily make sense" (Listener 3332) says what the solver's mending gives.
    r"\bcorrected\b(?!(?:/\w+)*\s+(?:letters?|misprints?)\b)"
    r"(?!\s+(?:clues?|words?|versions?|forms?)\s+(?:(?:does|do|will|is|are) not (?:necessarily|always)"
    r"|(?:need|may|might) not|(?:(?:does|do|will) )?(?:(?:still|also|always) )?makes? (?:\w+ )?sense)\b)"
    r"|\bnot originally (?:published|uploaded)\b|\bare now in the correct order\b"
    r"|\bchanged solution\b|\bwas missing\b|\bpublished in error\b|\bshould have been\b"
    r"|\bgave the number of letters\b|\bto correct an error\b|\boriginally failed\b"
    # "All clues to six-letter words are wrongly numbered" is the setter's instruction, not the paper's slip.
    # "Clues marked * have been wrongly numbered; their solutions should be entered where ..." (FT 6,997) is the
    # setter's misplaced-clue instruction too: it goes on to say where the solutions go.
    r"|(?<!\bare )\bwrongly (?:listed|numbered)\b(?!\s*[;,:]?\s*their (?:solutions|answers)\b)"
    r"|\bAs originally published, the clue\b",
    re.I)

#: A sentence opening on a condition ("When the misprinted letter has been corrected, punctuation may need altering")
#: is the setter's instruction to the solver, not the paper owning up to a correction.
#: Words "deleted" or "altered" on their way into the grid are the puzzle's rule ("These drinking words have been
#: deleted before being put in the diagram"), no correction of the print.
ENTERED = re.compile(r"\bbefore\s+(?:entry\b|being\s+(?:put|entered)\s+in(?:to)?\s+the\s+(?:diagram|grid)\b)", re.I)
CONDITIONAL = re.compile(r"\W*(?:when|once|after|before|if|as soon as)\b", re.I)
#: What the setter did to the clues as a set is the puzzle's rule too: "the definitions in these clues have been modified"
#: (Listener 3695), digits "replaced by underscores" (3802). A correction names its clue, or the new words.
#: So is any sentence naming no number and speaking of "these clues" or "some or all of the" clues, and "Each of the
#: 13 items of food or drink is clued (in italics) by ..." (2368), or of words in the grid "replaced by an x" (3273).
#: So is what a clue's wordplay leads to: "the subsidiary indication of the misprinted light refers to its corrected form" (2604).
#: And what the solver is to find out: "the best indication as to how the lettering of the legend has been modified" (1602).
SET_RULE = re.compile(r"\bdefinitions in (?:these|those|the|all|most|some) clues have been (?:" + FIXED + r")\b"
                      r"|\breplaced by (?:underscores|dashes|asterisks|dots|blanks)\b"
                      r"|\beach of\b[^.]*\bclued\b"
                      r"|\b(?:refers?|leads?|appl(?:y|ies)) to (?:its|their) corrected forms?\b"
                      r"|\bas to how the [^.\d]*\b(?:has|have) been (?:" + FIXED + r")\b"
                      r"|\A(?!\D*\d)[\s\S]*\b(?:these clues|some or all of the|words have been replaced by an? [a-z])\b", re.I)


def _corrects(sentence):
    """Whether a sentence is the paper owning up to a correction, not the setter stating a rule."""
    return bool(CORRECTED.search(sentence)) and not any((
        CONDITIONAL.match(sentence), ENTERED.search(sentence), SET_RULE.search(sentence)))

# The paper saying its puzzle is wrong without printing a fix.
CONFESSED = re.compile(
    r"\bThere (?:was|is) an error in\b|\bis a misspelling\b|\bThere is a spelling mistake\b",
    re.I)

#: A target the note says the clue now reads: "changed to 'Drambuie'".
NOW_READS = re.compile(
    r"(?:reads|show) (?P<q2>[\"'‘“][^\"'’”]+[\"'’”]) rather than (?P<q3>[\"'‘“][^\"'’”]+[\"'’”])"
    r"|(?:corrected|changed|amended)(?: from (?P<q0>[\"'‘“][^\"'’”]+[\"'’”]))?"
    r" (?:to|reads) (?P<q1>[\"'‘“][^\"'’”]+[\"'’”]|\(?[\w-]+\)?(?=[.;]?$))"
    r"|(?:The word |the word )(?P<q4>[\"'‘“][^\"'’”]+[\"'’”]) [^.]*?(?:changed|corrected) to "
    r"(?P<q5>[\"'‘“][^\"'’”]+[\"'’”])",
    re.I)

#: An instruction the paper amended in place: "Five 5 solutions are not
#: further defined, not six as originally indicated" keeps all but the clause.
AMENDED = re.compile(r",?\s*not [\w ]+? as originally (?:indicated|stated|printed)", re.I)

#: "17 down should contain symbol for Pi and + but our tool cannot input these":
#: the clue spells out symbols the page could not print.
SHOULD_CONTAIN = re.compile(r"\b" + REF + r"\s*should contain (?:the )?symbols? for "
                            r"(?P<what>.+?)\s+but\b[^.]*(?:\.|$)", re.I)
SYMBOLS = {"pi": (r"(?i)(?<![a-z])pi(?![a-z])", "π"), "+": (r"(?i)\s*(?<![a-z])plus(?![a-z])\s*", " + ")}

ORDINAL = {"first": 1, "second": 2, "third": 3}


def fold(text):
    """Letters and digits only, accents folded, lower case."""
    text = unicodedata.normalize("NFKD", text or "")
    return re.sub(r"[^a-z0-9]", "", text.lower())


def _direction(word):
    if not word:
        return None
    return "across" if word.lower().startswith("a") else "down"


def _numbers(text):
    return [int(n) for n in re.findall(r"\d+", text)]


def _unquote(text):
    text = text.strip()
    if text and text[0] in QUOTE and text.endswith(QUOTE[text[0]]):
        return text[1:-1].strip()
    return text


def _resolve(puzzle, nums, direction, new_text=None):
    """The entry an erratum names, or None when the reference is not unique."""
    entries = [e for e in puzzle.get("entries", []) if e.get("number") == nums[0]
               and (direction is None or e.get("direction") == direction)]
    if len(nums) > 1:
        # "1,3,16 across" names the group by its numbers; the direction
        # printed is the last light's, not necessarily the leader's.
        linked = [e for e in puzzle.get("entries", []) if e.get("number") == nums[0]
                  and [int(g.split("-")[0]) for g in e.get("group", [])] == nums]
        entries = linked or entries
    if len(entries) > 1:
        texted = [e for e in entries if e.get("clue", {}).get("text")
                  and not re.match(r"(?i)see\b", e["clue"]["text"])]
        entries = texted or entries
    if len(entries) > 1 and new_text:
        score = sorted(((difflib.SequenceMatcher(None, fold(e["clue"].get("text")),
                                                 fold(new_text)).ratio(), k)
                        for k, e in enumerate(entries)), reverse=True)
        if score[0][0] >= 0.6 and score[0][0] - score[1][0] >= 0.25:
            entries = [entries[score[0][1]]]
    return entries[0] if len(entries) == 1 else None


def _set_text(puzzle, entry, text, enum, reworded):
    """Give `entry` the clue text (and enumeration); note it in `reworded`
    when its words changed."""
    clue = entry["clue"]
    old = clue.get("text", "")
    if fold(old) != fold(text):
        reworded.add(entry_id(entry))
    definitions.set_clue_text(entry, text, f"{puzzle.get('id')} {entry_id(entry)}")
    if enum and enum != clue.get("enumeration"):
        clue["enumeration"] = enum
        clue.pop("countFrom", None)  # the paper's correction prints it
        if not entry.get("group") and entry.get("length"):
            import puzzle_io  # lazy: it imports this module
            seps = puzzle_io.separators(enum, [entry["length"]])[0]
            if seps:
                clue["separators"] = seps
            else:
                clue.pop("separators", None)


def _adds(old, new):
    """Whether erratum text `new` says more than the stored `old`: other words,
    or a letter or symbol the page lost (an accent, "£", "°"). Text the same
    but for punctuation, a garbled character ("m¿ge") or an explanatory aside
    in brackets ("6 1/4% (six and a quarter per cent)") adds nothing."""
    if re.search(r"[¿\ufffd]", new) or fold(re.sub(r"\([^()]*\)", "", new)) == fold(old) != fold(new):
        return False
    if fold(old) != fold(new):
        return True
    return any(unicodedata.category(c)[0] in "LSN" and not c.isascii() or c in "£€°+=%&"
               for c in set(new) - set(old))


def _quoted_text(rest):
    """(text, consumed) for the clue text an erratum's "should read" starts:
    a quoted string with any enumeration printed after it, or the rest of the
    note up to the next erratum."""
    nxt = SHOULD_READ.search(rest)
    while nxt and nxt.start() and not re.search(r"[\s.\"'’”)]$", rest[:nxt.start()]):
        nxt = SHOULD_READ.search(rest, nxt.end())
    # The next erratum starts at its own number, so a clue ending in a quote
    # ("...(6,4)'17 across should read") is not read on into it.
    end = nxt.start() if nxt else len(rest)
    if nxt:
        head = re.search(r"(?:(?:The )?clue (?:for |to |at )?|In (?:clue )?)$", rest[:end], re.I)
        end = head.start() if head else end
    body = rest[:end]
    if body[:1] in QUOTE:
        # The closing quote is the first one the note goes on from: into an
        # enumeration, a new sentence, or nothing.
        closes = [k for k in range(1, len(body)) if body[k] in (QUOTE[body[0]], "’")
                  and re.match(r"\s*(?:\([^()]*\))?\s*[.;]?\s*(?:$|[A-Z0-9])", body[k + 1:])]
        close = closes[0] if closes else -1
        if close > 0:
            tail = re.match(r"\s*(\([^()]*\))?\s*[.;]?\s*", body[close + 1:])
            text = body[1:close].strip()
            if tail.group(1):
                text = f"{text} {tail.group(1)}"
            return text, close + 1 + tail.end()
        return body[1:].strip().rstrip("."), end
    text = body.strip()
    if text.endswith(".") and not text.endswith("..."):
        text = text[:-1]
    return text, end


def _should_read(puzzle, text, reworded, unresolved):
    """Apply every "should read" erratum; the preamble without them."""
    out, pos = [], 0
    while m := SHOULD_READ.search(text, pos):
        new, used = _quoted_text(text[m.end():])
        nums, direction = _numbers(m.group("nums")), _direction(m.group("dir"))
        # The group's numbers printed in front ("11 an'12,25: Kipling's ...")
        # are the label, not the clue.
        new = re.sub(r"^\d+(?:\s*(?:,|&|an'|and)\s*\d+)*\s*:\s*(?=\D)", "", new) if len(nums) > 1 else new
        body, enum = enumeration.split(new)
        if body and not enum and (tail := re.search(r"\s*\(\d[^()]*\)$", body)):
            body = body[:tail.start()]  # a count only a group's leader prints in words
        entry = _resolve(puzzle, nums, direction, body)
        if entry is None or not body:
            unresolved.append(text[m.start():m.end() + used].strip())
        elif m.group("last"):
            # "3 down - last word should read 'caf": the word as printed, cut short.
            words = entry["clue"].get("text", "").split()
            if not words or not fold(words[-1]).startswith(fold(body)):
                unresolved.append(text[m.start():m.end() + used].strip())
        elif _adds(entry["clue"].get("text", ""), body):
            _set_text(puzzle, entry, body, enum, reworded)
        out.append(text[pos:m.start()])
        pos = m.end() + used
    out.append(text[pos:])
    return " ".join(" ".join(out).split())


def _italic(puzzle, sentence, unresolved):
    """Apply an "in italics" erratum; False when the sentence is not one."""
    ref = re.search(r"(?:clue (?:for )?|In |at )?\b" + REF, sentence, re.I)
    if not ref:
        return False
    q = re.search(r"([\"'‘“])(.+?)([\"'’”])(?=\W|$)", sentence)
    word = q.group(2) if q else None
    if not word:
        m = (re.search(r"The words? (?P<q>.+?) in (?:clue )?\d", sentence, re.I)
             or re.search(r"In (?:clue )?" + REF + r",? (?:the words? )?(?P<q>.+?) "
                          r"(?:should|is|are|appears?)\b", sentence, re.I))
        word = m and m.group("q")
    nums, direction = _numbers(ref.group("nums")), _direction(ref.group("dir"))
    pattern = word and re.compile(r"(?<!\w)" + re.escape(word) + r"(?!\w)", re.I)
    entry = _resolve(puzzle, nums, direction)
    if word and not (entry and pattern.search(entry["clue"].get("text", ""))):
        # The note's direction is wrong or missing: the light of that number
        # whose clue holds the words.
        holding = [e for e in puzzle.get("entries", []) if e.get("number") == nums[0]
                   and pattern.search(e["clue"].get("text", ""))]
        entry = holding[0] if len(holding) == 1 else None
    text = entry and entry["clue"].get("text", "")
    nth = re.search(r"\b(first|second|third) use\b", sentence, re.I)
    found = [k.start() for k in pattern.finditer(text)] if word and text else []
    k = ORDINAL[nth.group(1).lower()] - 1 if nth else 0
    if not entry or len(found) <= k or (len(found) > 1 and not nth):
        unresolved.append(sentence)
        return True
    span = {"at": found[k], "length": len(word)}
    italics = entry["clue"].setdefault("italics", [])
    if not any(r["at"] <= span["at"] and span["at"] + span["length"] <= r["at"] + r["length"]
               for r in italics):
        italics.append(span)
        italics.sort(key=lambda r: r["at"])
    return True


def _confirmed(puzzle, sentence, unresolved):
    """A correction note naming its new text: the clue (or answer) reading it
    confirms the page holds the fix; the old text still there is replaced."""
    m = NOW_READS.search(sentence)
    if not m:
        return
    new = _unquote(m.group("q1") or m.group("q2") or m.group("q5") or "").strip("()")
    old = _unquote(m.group("q0") or m.group("q3") or m.group("q4") or "")
    new, old = new.rstrip(". "), old.rstrip(". ")
    texts = [(e, e["clue"].get("text", "")) for e in puzzle.get("entries", [])]
    ref = re.search(r"\b" + NUMS + r"\s*" + DIRECTION, sentence, re.I)
    if ref:
        entry = _resolve(puzzle, _numbers(ref.group("nums")), _direction(ref.group("dir")))
        texts = [(entry, entry["clue"].get("text", ""))] if entry else []
    seen = " ".join(f"{t} {e['clue'].get('enumeration', '')} {e.get('solution', '')}"
                    for e, t in texts)
    if fold(new) and fold(new) in fold(seen):
        return
    hit = [(e, t) for e, t in texts if old and old.rstrip(".").strip() in t]
    if len(hit) == 1:
        e, t = hit[0]
        definitions.set_clue_text(e, t.replace(old.rstrip(".").strip(), new, 1),
                                  f"{puzzle.get('id')} {entry_id(e)}")
        return
    unresolved.append(sentence)


def _span(text, words):
    """(start, end) of the one run of words in `text` reading `words` but for
    accents and punctuation; None when there is not exactly one."""
    n = len(words.split())
    toks = list(re.finditer(r"[^\W_](?:[\w'’-]*[^\W_])?", text))
    hits = [(toks[k].start(), toks[k + n - 1].end()) for k in range(len(toks) - n + 1)
            if fold(text[toks[k].start():toks[k + n - 1].end()]) == fold(words)]
    return hits[0] if len(hits) == 1 else None


def _for_read(puzzle, text, reworded, unresolved):
    """Apply every "For N across read 'word'" and "For 'X' read 'Y'" erratum;
    the preamble without them."""
    def one(m):
        new = _unquote(m.group("q1"))
        if m.group("nums"):
            entry = _resolve(puzzle, _numbers(m.group("nums")), _direction(m.group("dir")))
            at = entry and _span(entry["clue"].get("text", ""), new)
        else:
            old = _unquote(m.group("q0"))
            pattern = re.compile(r"(?<!\w)" + re.escape(old) + r"(?!\w)")
            holding = [e for e in puzzle.get("entries", []) if pattern.search(e["clue"].get("text", ""))]
            entry = holding[0] if len(holding) == 1 else None
            at = entry and pattern.search(entry["clue"]["text"]).span()
            if not holding and any(re.search(r"(?<!\w)" + re.escape(new) + r"(?!\w)",
                                             e["clue"].get("text", "")) for e in puzzle.get("entries", [])):
                return ""  # the page already reads Y
        if not at:
            unresolved.append(m.group(0).strip())
            return ""
        old_text = entry["clue"]["text"]
        _set_text(puzzle, entry, old_text[:at[0]] + new + old_text[at[1]:], None, reworded)
        return ""
    return FOR_READ.sub(one, text)


def _asterisked(puzzle, text, unresolved):
    """Apply "the following clues should be asterisked"; the preamble without it."""
    def one(m):
        refs, pending = [], []
        for num, word in re.findall(r"(\d+)|\b(across|down|ac|dn)\b", m.group("refs"), re.I):
            if num:
                pending.append(int(num))
            else:
                refs += [(n, _direction(word)) for n in pending]
                pending = []
        refs += [(n, None) for n in pending]
        for n, direction in refs:
            # A linked clue's direction is printed loosely ("26 across and 28
            # down" for 26,28 across): the number alone when that finds it.
            entry = _resolve(puzzle, [n], direction) or _resolve(puzzle, [n], None)
            if entry is None:
                unresolved.append(f"{m.group(0).strip()} ({n})")
                continue
            clue = entry["clue"].get("text", "")
            if clue and not re.match(r"(?i)see\b", clue) and not clue.startswith("*"):
                _set_text(puzzle, entry, "* " + clue, None, set())
        return ""
    return ASTERISKED.sub(one, text)


def _sentences(text):
    """The note cut into sentences, a bracketed "(Note ...)" aside whole."""
    out = []
    for k, chunk in enumerate(re.split(r"([\[(]\s*Note\b[^\])]*[\])])", text)):
        if k % 2:
            out.append(chunk[1:-1])
        else:
            out += re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\[(])", chunk)
    return [p.strip() for p in out if p and p.strip()]


def _symbols(puzzle, text, reworded, unresolved):
    """Apply every "should contain symbol for" erratum; the preamble without them."""
    def one(m):
        entry = _resolve(puzzle, _numbers(m.group("nums")), _direction(m.group("dir")))
        names = [w.strip().lower() for w in re.split(r",|\band\b", m.group("what")) if w.strip()]
        if entry is None or any(n not in SYMBOLS for n in names):
            unresolved.append(m.group(0))
            return ""
        new = entry["clue"].get("text", "")
        for n in names:
            new = re.sub(SYMBOLS[n][0], SYMBOLS[n][1], new)
        _set_text(puzzle, entry, " ".join(new.split()), None, reworded)
        return ""
    return SHOULD_CONTAIN.sub(one, text)


def find(preamble):
    """The errata a preamble still holds, as text; [] when it has none."""
    text = preamble or ""
    found = [m.group(0) for m in SHOULD_READ.finditer(text)]
    found += [m.group(0) for p in (FOR_READ, ASTERISKED, SHOULD_CONTAIN, AMENDED)
              for m in p.finditer(text)]
    if CONFESSED.search(text):
        return found
    # An italics note names the clue it fixes (_italic acts on no other): a
    # special's "eight clues in italics must be encoded" is an instruction.
    found += [s for s in _sentences(text)
              if ITALIC.search(s) and re.search(r"\d", s) and not ITALIC_COUNT.search(s) and not SET_RULE.search(s)
              or _corrects(s)]
    return found


def apply(puzzle):
    """Act on every erratum in `puzzle`'s preamble and take it out (in place);
    return the entry ids whose words changed, after clearing their annotation.
    Raises ValueError naming any erratum it cannot act on."""
    text = puzzle.get("preamble")
    if not text or not find(text):
        return set()
    reworded, unresolved = set(), []
    text = _should_read(puzzle, text, reworded, unresolved)
    text = _asterisked(puzzle, _for_read(puzzle, text, reworded, unresolved), unresolved)
    text = AMENDED.sub("", _symbols(puzzle, text, reworded, unresolved))
    if CONFESSED.search(text):
        # The paper owning up to a flaw the grid keeps (an answer misspelt to
        # fit): no fix to apply, and the solver needs telling. Kept whole.
        if unresolved:
            raise ValueError(f"{puzzle.get('id')}: erratum not applied: " + " | ".join(unresolved))
        puzzle["preamble"] = text
        return reworded
    kept = []
    for sentence in _sentences(text):
        bare = sentence.strip()
        if SET_RULE.search(bare):
            kept.append(bare)
            continue
        if ITALIC.search(bare) and not ITALIC_COUNT.search(bare) and _italic(puzzle, bare, unresolved):
            continue
        if _corrects(bare):
            before = {entry_id(e): e["clue"].get("text") for e in puzzle.get("entries", [])}
            _confirmed(puzzle, bare, unresolved)
            reworded |= {entry_id(e) for e in puzzle.get("entries", [])
                         if fold(e["clue"].get("text")) != fold(before[entry_id(e)])}
            continue
        if not LEFTOVER.fullmatch(bare):
            kept.append(bare)
    if unresolved:
        raise ValueError(f"{puzzle.get('id')}: erratum not applied: " + " | ".join(unresolved))
    import puzzle_io  # lazy: it imports this module
    rest = puzzle_io.LINK_SENTENCE.sub("", " ".join(kept)).strip()
    rest = re.sub(r"^[\s\[\]().:;,-]+$", "", rest)
    if re.search(r"\w\w", rest):
        puzzle["preamble"] = rest
    else:
        puzzle.pop("preamble", None)
    for e in puzzle.get("entries", []):
        if entry_id(e) in reworded:
            e.pop("annotation", None)
    return reworded
