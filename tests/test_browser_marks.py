#!/usr/bin/env python3
# Does the browser's copy of a puzzle say what the app works out for itself today? shims.with_blog_marks()
# ships where each of a blog hint's indicators is lit (blog.markAt) and a hidden word's carrier note;
# provenance.solve_note() ships the line that says which answers are ours. Each is held here to the app's own
# placedFragments, blogAnn and unverifiedNote, lifted out of its source by name. When the app reads the
# shipped fields and drops its copies, the expected values written below are what is left to check.
# Every clue here is invented.
#
#     python3 tests/test_browser_marks.py
import datetime
import json
import os
import subprocess
import sys
from pathlib import Path

os.chdir(Path(__file__).resolve().parent.parent)
import _path  # puts tools/ on sys.path
import fetch_puzzle as fp
import puzzle_io
import shims
import provenance
from _check import got_want_expected as same, fails

JS = r"""
const src = require("./tools/app_src").read(".");
// One definition of the app's outermost scope: its line, or down to the line that closes it at the same indent.
const lift = (name) => {
  const m = new RegExp(`^  (?:function ${name}\\(|const ${name} = )(?:[^\\n]*[;}]\\n|[^]*?\\n  \\}[^\\n]*\\n)`, "m").exec(src);
  if (!m) throw new Error(`the app has no ${name}: if it now reads the shipped fields, drop it here`);
  return m[0];
};
const NAMES = ["entryId", "buildLeaderOf", "holderOf", "sharesLight", "annOf", "clueAnswer", "turnedIn", "cpToIdx", "blogAnn", "carrierNote", "wholeWord",
  "clueText", "isLetter", "bestOccurrence", "wordplayQuoted", "definitionQuoted", "treeSpans", "treeIndicatorAts",
  "placedFragments", "unverifiedNote"];
const app = new Function("S", NAMES.map(lift).join("\n") + `\nreturn { ${NAMES.join(", ")} };`);
const { puzzles, solved } = JSON.parse(require("fs").readFileSync(0, "utf8"));
const read = (p) => {
  const S = { byId: {}, holders: new Map(), leaderOf: {} }, a = app(S);
  p.entries.forEach((e) => { S.byId[a.entryId(e)] = e; });
  S.leaderOf = a.buildLeaderOf(p.entries);
  return p.entries.map((e) => {
    if (!e.blog || a.holderOf(e) !== e) return null;
    const at = (e.blog.indicators || []).map(() => -1);
    a.placedFragments(e).filter((f) => f.kind === "ind")
      .forEach((f) => { at[f.unit] = [...e.clue.text.slice(0, f.i)].length; });
    return { at, notes: a.annOf(e).blocks.map((b) => b.note || ""), ann: a.annOf(e) };
  });
};
console.log(JSON.stringify({ read: puzzles.map(read),
  notes: solved.map(([kind, p]) => app({}).unverifiedNote({ solutionsUnofficial: kind }, p)) }));
"""


def clue(number, text, solution, fact, **more):
    return ({"number": number, "direction": "across", "position": {"x": 0, "y": number}, "length": len(solution or "x"),
             "clue": {"text": text}, "solution": solution, **more}, fact)


def block(gives, frag, **more):
    return {"clueFragment": frag, "gives": gives, **more}


def ind(*texts):
    return [{"text": t} for t in texts]


#: (what, entry and blog fact, the indicators' places, the blocks' notes)
CLUES = [
    ("the definition's 'in' is taken, so the second is lit", clue(1, "in bed, sailor in ward", "ABED", {
        "definitions": [{"text": "in bed", "at": 0}], "indicators": ind("in")}), [15], []),
    ("a whole word beats a syllable", clue(2, "Raining in Paris", "WET", {"indicators": ind("in")}), [8], []),
    ("the longer text is placed first", clue(3, "Cut back a cut", "TUC", {"indicators": ind("ut", "ut back")}), [12, 1], []),
    ("two alike take two places, in order", clue(4, "Drink about one about noon", "TEA", {
        "indicators": ind("about", "one", "about")}), [6, 12, 16], []),
    ("places count characters, not UTF-16 units", clue(5, "\U0001F600 drink in bar", "ALE", {"indicators": ind("in")}), [8], []),
    ("an edge that is no letter may touch a word", clue(6, "Pound’s gone round", "EZRA", {"indicators": ind("’s gone")}), [5], []),
    ("both halves of a double definition are taken", clue(7, "on top on stage", "UP", {
        "type": ["double_definition"], "definitions": [{"text": "on top", "at": 0}, {"text": "on stage", "at": 7}],
        "indicators": ind("on")}), [0], []),
    ("a second definition of no double definition is not", clue(8, "on top on stage", "UP", {
        "type": ["charade"], "definitions": [{"text": "on top", "at": 0}, {"text": "on stage", "at": 7}],
        "indicators": ind("on")}), [7], []),
    ("a hidden word's carrier has its run in capitals", clue(9, "saw Hizbollah prodigy", "WHIZ", {
        "blocks": [block("WHIZ", "saw Hizbollah")]}), [], ["hidden in saW HIZbollah"]),
    ("backwards too, and no other block has a note", clue(10, "whom sin a grotesque and drinks", "ORGANISM", {
        "blocks": [block("ORGANISM", "whom sin a grotesque"), block("GINS", "drinks")]}), [],
     ["hidden backwards in whoM SIN A GROtesque", ""]),
    ("nor has a heard one, or words that are the run alone", clue(11, "a whiz, whiz", "WHIZ", {
        "blocks": [block("WHIZ", "a whiz", soundsLike="WIZ"), block("WHIZ", "whiz")]}), [], ["", ""]),
    ("a piece that gives other letters than the answer has none", clue(12, "saw Hizbollah", "WHIZ", {
        "blocks": [block("WHI", "saw Hizbollah")]}), [], [""]),
    ("a linked answer is every light's", clue(13, "cabin so farm cabin so", "INSO", {
        "blocks": [block("INSOFAR", "cabin so farm"), block("INSO", "cabin so")]}, group=["13-across", "14-across"]),
     [], ["hidden in cabIN SO FARm", ""]),
    ("(its second light)", clue(14, "", "FAR", None), None, None),
    ("a linked answer with a blank light is this one's", clue(15, "cabin so farm", "INSO", {
        "blocks": [block("INSO", "cabin so farm")]}, group=["15-across", "16-across"]), [], ["hidden in cabIN SO farm"]),
    ("(its blank light)", clue(16, "", None, None), None, None),
    ("an altered answer is the clue's own word", clue(17, "saw Hizbollah prodigy", "WHIP", {
        "blocks": [block("WHIZ", "saw Hizbollah")]}, alteration={"from": "WHIZ"}), [], ["hidden in saW HIZbollah"]),
]
facts = {fp.entry_id(e): f for _, (e, f), _, _ in CLUES if f}
shims.blog_facts_for = lambda p: {"name": "Blog", "url": "u", "entries": facts}
puzzle = {"id": "odd-1", "entries": [e for _, (e, _), _, _ in CLUES]}
plain, shipped = shims.with_blog_facts(puzzle), shims.with_blog_marks(puzzle)
same("every fact is shown", sum("blog" in e for e in plain["entries"]), len(facts))


def solved(n, printed=0, date="1954-03-02", **writeups):
    """A model's solve of n answers: the first `printed` the paper's, then so many of each write-up's."""
    ids = [f"{i + 1}-across" for i in range(n)]
    graded = dict(zip(ids[printed:], [b for b, k in writeups.items() for _ in range(k)]))
    return {"id": "cryptic-30066", "date": date,
            "entries": [{"number": i + 1, "direction": "across", "clue": {"text": "c"}, "solution": "ABC"} for i in range(n)],
            "solutions": {"origin": "model", "model": "opus", "date": "2026-12-01", "check": "x",
                          "printed": dict.fromkeys(ids[:printed], "ABC"), "graded": graded}}


recent = (datetime.date.today() - datetime.timedelta(days=5)).isoformat()
blank = solved(10, 4)
blank["entries"][9]["solution"] = ""
SOLVED = [
    ("a recent prize puzzle's key to come", solved(10, date=recent), "We solved this ourselves. Every answer fits its crossings, but the paper has not confirmed them. It prints"),
    ("nothing confirmed", solved(10), "We solved this ourselves."),
    ("some answers printed", solved(10, 4), "The paper confirms 4 of 10 answers. The other 6 are our own solve and not confirmed."),
    ("some a write-up's", solved(10, fifteensquared=3), "Fifteensquared's write-up gives 3 of 10 answers. The other 7 are"),
    ("some two write-ups'", solved(10, bigdave44=2, fifteensquared=3),
     "The bigdave44 and fifteensquared write-ups give 5 of 10 answers."),
    ("some of each, one ours", solved(10, 4, fifteensquared=5),
     "The paper confirms 4 of 10 answers and fifteensquared's write-up gives 5 more. The other one is our own solve"),
    ("a blank light, which is no answer", blank, "The paper confirms 4 of 9 answers. The other 5 are"),
    ("none ours", solved(4, 4), ""),
]
counted = [[provenance.index_kind(p), {"entries": p["entries"], **provenance.shim_facts(p)}] for _, p, _ in SOLVED]
got = json.loads(subprocess.run(["node", "-e", JS], input=json.dumps({"puzzles": [plain, shipped], "solved": counted}),
                                stdout=subprocess.PIPE, text=True, check=True).stdout)
for (what, _, at, notes), e, today, with_new in zip(CLUES, shipped["entries"], *got["read"]):
    if at is None:
        continue
    b = e["blog"]
    ships = (b.get("markAt", {}).get("indicators", []), [x.get("note", "") for x in b.get("blocks", [])])
    same(what, ships, (at, notes))
    same("  as the app has it", (today["at"], today["notes"]), ships)
    same("  and the app shows the same with the new fields", with_new, today)
for (what, p, start), app in zip(SOLVED, got["notes"]):
    note = provenance.solve_note(p)
    same(f"the line of a puzzle with {what}", note.startswith(start) and bool(note) == bool(start), True)
    same("  as the app words it", note, app)
sys.exit(1 if fails else 0)
