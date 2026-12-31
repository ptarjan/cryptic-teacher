#!/usr/bin/env python3
# The noIndicator and linkVocab findings give the line to write for each clue word nothing holds, on the condition only the
# run can judge, and the error a run reads quotes them whole. Neither ever makes a finding go away.
#
#     python3 tests/test_finding_lines.py
import _path  # puts tools/ on sys.path
import reopen_answers
import validate_annotations as V
import wordplay
from _check import indented as check, fails


def found(expr, clue, defs, marker, unsignalled=False, **more):
    ann = {"wordplay": wordplay.parse(expr, clue), "definitions": [{"text": d, "at": clue.index(d)} for d in defs], **more}
    return [w for w in V.shape_warnings("1A", ann, clue, None, unsignalled) if marker in w]


red = ("redhead circling American city", ["city"])
got = found("ins([redhead]TED, [American]US)", *red, V.NO_INDICATOR)
check("a bare container is told its whole wp with the free word", len(got) == 1
      and "if 'circling' says the container, write wp `ins<circling>([redhead]TED, [American]US)`" in got[0])
check("a signed one has no finding", found("ins<circling>([redhead]TED, [American]US)", *red, V.NO_INDICATOR) == [])
cats = ("strange cats here", ["here"])
got = found("ana([strange cats])", *cats, V.NO_INDICATOR)
check("with no word left it says so, and how to withhold", len(got) == 1 and "no clue word is left to say the anagram" in got[0]
      and '{"withheld": "no clue word signals the anagram"}' in got[0])
check("but not where the source may print no signal",
      "no clue word is left" not in found("ana([strange cats])", *cats, V.NO_INDICATOR, unsignalled=True)[0])
got = found("ana([cats])", "the cats in here", ["here"], V.NO_INDICATOR)
check("a word that never signals an anagram is not proposed", len(got) == 1 and "ana<in>" not in got[0])

flat = ("Talapoin memo part of flat", ["flat"])
got = found("[Talapoin]X + [part]Y", *flat, V.LINK_VOCAB)
check("a word that is no link is shown each place it can stand", len(got) == 1
      and "`[memo part]`" in got[0] and "`[Talapoin memo]`" in got[0] and "removedWord" not in got[0])
got = found("[Talapoin]X + [part]Y", *flat, V.LINK_VOCAB, _mayRemoveWord=True)
check("and as the removedWord where the preamble allows one", '`"removedWord": "memo"`' in got[0])
errors = V.backlog_errors("x-1", got, {"wordplay.linkVocab": {}})
check("the error quotes the lines and names the clue", len(errors) == 1 and '"removedWord": "memo"' in errors[0] and "1A" in errors[0])

# Every field's error names what is missing: an alert carries the error and none of the warnings.
said = [f"{n}A: no explanation.surface. Say how it reads" for n in range(1, 7)]
errors = V.backlog_errors("x-1", said, {"explanation.surface": {}})
check("any field's error quotes its findings and counts the rest", len(errors) == 1 and "1A: no explanation.surface. Say how it reads | 2A" in errors[0]
      and "and 2 more" in errors[0] and "warnings above" not in errors[0])

# The error leads with every clue it found, past the four it quotes: the dropper reads only that lead
# (times-2142 was discarded whole over 1A's link word, its error naming 1A only in the middle).
grid = {"entries": [{"number": n, "direction": "across"} for n in range(1, 7)]}
check("an error over the allowance leads with every clue it found, so only those are dropped",
      reopen_answers.named_clues(errors, grid) == {f"{n}-across" for n in range(1, 7)})
whole = V.backlog_errors("x-1", ["puzzle: no explanation.surface. Say how it reads"], {"explanation.surface": {}})
check("and a finding that names no clue leaves it naming none", len(whole) == 1 and reopen_answers.named_clues(whole, grid) is None)

raise SystemExit(1 if fails else 0)
