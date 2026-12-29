#!/usr/bin/env python3
# Does tools/ft_puzzles.py read every layout fifteensquared prints an FT post
# in, and share a linked answer out the way the grid has it?
#
#     python3 tests/test_ft_puzzles.py
#
# A misread answer is a wrong light length, and a wrong light length rebuilds
# a wrong grid or none. The fixtures are hand-written posts, one per layout,
# and a hand-built 5x5, so nothing here reads the blog cache or the corpus.
# The layouts without counts are rows cut from real fifteensquared posts.
import io
import shutil
import sys
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import want_got_expected_brackets as check, fails


# Every fixture below prints one `KEY value` line per result into a buffer.
_stdout, sys.stdout = sys.stdout, io.StringIO()
import ft_puzzles as F

def show(html):
    entries, unsplit = F.parse_entries(html)
    got = [f"{e['number']}{e['direction'][0]}={e['answer']}|{e['clue']}" for e in entries]
    return "; ".join(got + [f"unsplit {u['answer_printed']}" for u in unsplit])

# The table layout: number, answer, then the clue, a wordplay row under each.
# A clue can open with a number of its own ("16 9 church").
print("TABLE", show("""
<table><tr><td>ACROSS</td></tr>
<tr><td>1</td><td><span>STEAKHOUSE</span></td><td><div><span>Restaurant</span><span> takes off (10)</span></div></td></tr>
<tr><td colspan="2"></td><td>[ TAKES ]* HOUSE</td></tr>
<tr><td>6</td><td>CARP</td><td>Complain about (4)</td></tr>
<tr><td>DOWN</td></tr>
<tr><td>3/11/20</td><td>SECRET INTELLIGENCE SERVICE</td><td>16 9 church in Leicester (6,12,7)</td></tr>
<tr><td>5</td><td>MACK THE KNIFE</td><td>Old woman trained (4,3,5)</td></tr>
</table>"""))

# The table whose clue is only the answer's hover text, beside a "vote" link;
# the blogger's definition slash is no part of the clue.
print("TITLED", show("""
<table><tr><td colspan="4"><strong>Across</strong></td></tr>
<tr><td><span title="Shrink&#8217;s terms / of employment (8)"><strong>9</strong></span></td>
<td><strong>CONTRACT</strong></td><td><a href="http://x/cod.aspx?clueId=9+across">vote</a></td>
<td>Double definition</td></tr>
<tr><td><span title="Preserve postgrad qualification in wood (6)"><strong>10</strong></span></td>
<td><strong>EMBALM</strong></td><td><a href="http://x/cod.aspx?clueId=10+across">vote</a></td>
<td>MBA in ELM</td></tr></table>"""))

# The list layout: "7. clue (n)", then the answer, then the wordplay.
print("LIST", show("""
<div class="fts-group">ACROSS</div>
<div><div><span>7. </span><span>She’s shown off wiles in Slam Era (6,8)</span></div>
<div>SERENA WILLIAMS</div><div><p>(WILES IN SLAM ERA)*</p></div></div>
<div><div><span>10. </span><span>When pub key’s on top of roof? (7)</span></div>
<div>ASPHALT</div><div><p>AS + PH + ALT</p></div></div>
<div class="fts-group">DOWN</div>
<div><div><span>1/9. </span><span>Nonpareil old city needs money (3,4,2,3,8)</span></div>
<div>THE BEST IN THE BUSINESS</div></div>"""))

# The older hand-made table: the number opens the clue's own cell.
print("OLD", show("""
<table><tr><td>ACROSS</td></tr>
<tr><td>1 Dismiss people in traditional event (4,4)</td><td> </td><td>SACK RACE</td><td> </td><td>SACK ( dismiss ) RACE</td></tr>
<tr><td>5 Booze cruises returning (6)</td><td> </td><td>SPIRIT</td><td> </td><td>TRIPS reversed</td></tr>
</table>"""))

# Clues printed with no count, Independent 8934 / Dac: number, clue, then the
# answer and wordplay. The count is the one the answer spells.
print("NOCOUNT", show("""
<table><tbody><tr><td colspan="3"><strong>Across</strong></td></tr>
<tr><td>1</td><td><strong> </strong></td><td><span><em><span>Remember</span> everything taking place behind play area</em></span></td></tr>
<tr><td></td><td><strong>RECALL</strong></td><td><span>ALL</span> (everything) after <span>REC</span> (play area)</td></tr>
<tr><td>4</td><td><strong> </strong></td><td><span><em>Trawl netting most of favourite <span>type of fish</span></em></span></td></tr>
<tr><td></td><td><strong>SEA PERCH</strong></td><td><span>SEARCH</span> (trawl) around or ‘netting’ <span>PE</span><del>t</del> (favourite)</td></tr>
<tr><td>13</td><td><strong> </strong></td><td><span><em>Serviceman’s uniform</em></span></td></tr>
<tr><td></td><td><strong>REGULAR</strong></td><td>Double definition</td></tr>
</tbody></table>"""))

# Independent 7699 / Klingsor: the number opens the clue's own line.
print("NOCOUNT_INLINE", show("""
<p><strong>Across</strong></p>
<p>1  <span>TV comedy Addams Family&#8217;s final run?  Could be</span><br />
<strong>DAD&#8217;S ARMY</strong><br />
(ADDAMS Y R)*  The Y and the R are in the anagram fodder.</p>
<p>5  <span>Clubs reportedly want people who&#8217;ll give a hand for pay</span><br />
<strong>CLAQUE</strong><br />
Okay, I put in CLIQUE because nothing else seemed to fit.</p>"""))

# Independent 18,702 / Bluth: the answer first, the clue, then the wordplay.
# An answer with only its wordplay after it has no clue to take.
print("NOCOUNT_AFTER", show("""
<table><tbody><tr><td><strong>Across</strong></td><td></td><td></td></tr>
<tr><td><strong>01</strong></td><td><strong>ELBOW GREASE</strong></td><td>Sally Bowles missing start of stage musical – it’s<em> hard work</em></p>
<p>*(<strong>BOWLE</strong>&lt;s&gt;) + GREASE (=musical)</td></tr>
<tr><td><strong>07</strong></td><td><strong>DUE</strong></td><td>Short song <em>expected</em></p>
<p><strong>DUE</strong>&lt;t&gt; (=song); “short” means last letter is dropped</td></tr>
<tr><td><strong>09</strong></td><td><strong>LOCUM</strong></td><td>*(<strong>COLUM</strong>&lt;n&gt;)</td></tr>
</tbody></table>"""))

# FT 18,399 / Guy: no counts, and one answer broken over two lines of its cell.
print("NOCOUNT_BROKEN", show("""
<table><tbody><tr><td><strong>DOWN</strong></td></tr>
<tr><td>7d</td><td><strong>STEAKHOUSE</strong></td><td>Restaurant takes off</td></tr>
<tr><td></td><td></td><td>[TAKES]* + HOUSE</td></tr>
<tr><td>8d</td><td><strong>HERE AND<br />
THERE</strong></td><td><span><u>Scattered</u> 24 4 14 picked up.</span></td></tr>
<tr><td></td><td></td><td>[ER + EH + T + HERE + AND]&lt;</td></tr>
</tbody></table>"""))

# FT 15,350 / Crux: a count typed with a dot for its comma.
print("DOTTED", show("""
<table><tr><td>DOWN</td></tr>
<tr><td>4</td><td>ICE SHOW</td><td><span>How the Church is involved in</span><span> popular entertainment </span><span>(3.4)</span></td></tr>
<tr><td>5</td><td>NOT ONCE</td><td>Neocon and Democrat finally negotiated? Never! (3,4)</td></tr>
</table>"""))

# Counts printed, answers not in capitals: Independent 8208 / Quixote prints
# "Facial", Independent 8231 / Nestor ends the wordplay "= PENDULUM".
print("BYCOUNT", show("""
<table><tr><td></td><td><b>Across</b></td></tr>
<tr><td valign="top">1.</td><td colspan="3"><font color="blue">Beauty treatment? Female having a cold one gets a line reduced (6)</font></td></tr>
<tr><td></td><td valign="top"><font color="red"><b>Facial</b></font></td><td></td><td valign="top">F(emale) = a c I + a l[ine]</td></tr>
<tr><td valign="top">12.</td><td colspan="3"><font color="blue">A learner just getting excited about the old man who was a philosopher? (4-4,6)</font></td></tr>
<tr><td></td><td valign="top"><font color="red"><b>Jean-Paul Sartre</b></font></td><td></td><td valign="top">(A learner just)* around pa</td></tr>
</table>
<p><strong>DOWN</strong></p>
<p>6 <span>Vacillator</span>&#8216;s choice about finishing university(8)</p>
<p>Plum (choice) about end (finishing) + u (university) = PENDULUM</p>"""))

print("TITLE", [(F.post_number(t), F.post_setter(t)) for t in (
    "Financial Times 18,489 by XELA", "Financial Times 18480 Mudd",
    "Financial Times 18,484 by Julius", "FT 16,342 / Rosa Klebb",
    "Financial Times 13,150/Glow-worm", "Financial Times 13,151 Mudd - Ups", "Financial Times by Gozo 13,975",
    "Financial Times 16,570, by DOGBERRY.")])

# A linked answer the post prints whole: the grid's lights say where it breaks.
TINY = ("..#..",
        ".....",
        "#...#",
        ".....",
        "..#..")
lights = F.tg.rg.light_cells(TINY)
fill = {k: "".join(chr(65 + (y * 5 + x) % 26) for y, x in cs) for k, cs in lights.items()}
linked = [k for k in lights if len(lights[k]) == 5 and k[1] == "across"]
rec = {"entries": [{"number": n, "direction": d, "answer": a, "clue": "c (9)", "enumeration": None}
                   for (n, d), a in fill.items() if (n, d) not in linked],
       "unsplit": [{"lights": [list(k) for k in linked], "clue": "Linked (2,3,5)",
                    "enumeration": "2,3,5",
                    "answer_printed": f"{fill[linked[0]][:2]} {fill[linked[0]][2:]} {fill[linked[1]]}"}]}
split = F.tg.split_by(rec, TINY)
print("SPLIT", [(e["number"], e["answer"], e["clue"]) for e in split["entries"]
                if (e["number"], e["direction"]) in linked],
      [(k[0], fill[k]) for k in linked])

# A run-on answer, one word across two lights ("18, 23" PUTRID), and the
# light whose direction the head leaves unsaid: the grid settles both.
runon = [k for k in lights if len(lights[k]) == 5 and k[1] == "down"]
rec = {"entries": [{"number": n, "direction": d, "answer": a, "clue": "c (9)", "enumeration": None}
                   for (n, d), a in fill.items() if (n, d) not in runon],
       "unsplit": [{"lights": [list(runon[0]), [runon[1][0], None]], "clue": "Run on (10)",
                    "enumeration": "10", "answer_printed": fill[runon[0]] + fill[runon[1]]}]}
split = F.tg.split_by(rec, TINY)
print("RUNON_SPLIT", [(e["number"], e["direction"], e["answer"]) for e in split["entries"]
                      if (e["number"], e["direction"]) in runon], "unsplit" in split)
# fifteensquared-214562 typed the anagram mark onto the answer itself. Below
# the clue a marked word is the wordplay's letters, so 15 stays, unanswered.
print("MARKED", show("""
<table><tr><td>DOWN</td></tr>
<tr><td>14</td><td><span>*SECATEURS</span></td><td>Uses crate ordering garden tool (9)</td></tr>
<tr><td colspan="2"></td><td>*USES CRATE (anagram indicated by ordering)</td></tr>
<tr><td>15</td><td></td><td>Pure sort of small packet (6)</td></tr>
<tr><td colspan="2"></td><td>*CHASTE</td></tr></table>"""))
# fifteensquared-202141 and -182494 typed on after the clue's count; a count that is not the answer's is no clue's.
print("REMARK", show("""
<table><tr><td>DOWN</td></tr>
<tr><td>19</td><td><span>SMELLED</span></td><td>Guy left on board 26 vehicle honked (7). Honk is slang for smell.</td></tr>
<tr><td colspan="2"></td><td>ME (Guy) + L (left) in (on board) SLED (26 vehicle)</td></tr>
<tr><td>23</td><td><span>AVERT</span></td><td>Turn aside commercial junking Democrat (5)[</td></tr>
<tr><td colspan="2"></td><td>A[d]VERT</td></tr>
<tr><td>24</td><td><span>BLESS</span></td><td>B (4) and LESS (3) here</td></tr></table>"""))
print("CUTS", [[(n, d, w) for (n, d), w in c] for c in F.tg.splits(
    {"lights": [[18, "across"], [23, None]], "answer_printed": "PUTRID"})])
print("RUNON_CUTS", [[w for _l, w in c] for c in F.tg.splits(
    {"lights": [[1, "down"], [4, "down"], [23, "down"]], "answer_printed": "ABCDEFG HIJ"})])
print("WORD_CUTS", [[(n, d, w) for (n, d), w in c] for c in F.tg.splits(
    {"lights": [[24, "down"], [29, "across"]], "answer_printed": "GEORGE ORWELL"})])

# Rows cut from fifteensquared-198979 and -161126.
def unsplit_of(rows, way="DOWN"):
    entries, unsplit = F.parse_entries(f"<table><tr><td>{way}</td></tr>{rows}</table>")
    return [(u["lights"], u["answer_printed"]) for u in unsplit], [
        f"{e['number']}{e['direction'][0]}={e['answer']}|{e['clue']}" for e in entries]
GEORGE = """<tr><td class=" fts-subgroup">{}</td>
<td class=" fts-subgroup"><span style="font-weight: bold;">GEORGE ORWELL</span></td>
<td class=" fts-subgroup"><div><span style="color: #0000ff;">Writer</span><span> completes psycho thriller competently on autopilot (6,6)</span></div></td></tr>
<tr class=" fts-subgroup"><td colspan=" 2"></td><td>GEORGE ( autopilot, nickname of ) OR WELL ( competently )</td></tr>"""
print("UNSAID", unsplit_of(GEORGE.format("24/29")))
print("NAMED", unsplit_of(GEORGE.format("24d/29a")))
print("RUNON", unsplit_of("""<tr><td class=" fts-subgroup fts-clue">18, 23</td>
<td class=" fts-subgroup"><span class=" fts-answer">PUTRID</span></td>
<td class=" fts-subgroup"><div><span class=" fts-definition">Disgusting</span><span class=" fts-clue"> place repelled director (6)</span></div></td></tr>
<tr class=" fts-subgroup"><td colspan=" 2"></td><td>PUT (‘place’) + reversal of DIR[ector].</td></tr>""", "ACROSS"))

# An answer that is the word "ACROSS" or "DOWN" is no section heading, and a
# heading after an unanswered clue of that length still is one.
def answers(html):
    return " ".join(f"{e['number']}{e['direction'][0]}={e['answer']}" for e in F.parse_entries(html)[0])
def table(*rows):
    return "<table>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>"
print("HEADWORDS", answers(table(
    ["ACROSS"], ["5"], ["ACROSS"], ["A clue like this (6)"], ["10", "DWELL", "Lodge (5)"],
    ["DOWN"], ["1"], ["DOWN"], ["9 across’ opposite (4)"], ["2", "SORE", "Sensitive (4)"],
    ["20", "DOWN", "Fluffy and sad (4)"])))
print("UNANSWERED", answers(table(
    ["ACROSS"], ["29", "", "Feathers (4)"], ["DOWN"], ["1", "SORE", "Sensitive (4)"])))

# Stray punctuation in an answer cell costs no answer.
print("SLIPPED", answers(table(
    ["ACROSS"], ["11", "HARD=BOILED EGG", "Cynical (4-6,3)"], ["12", "ATHL;ETIC", "Robust (8)"],
    ["13", "EDNA O”BRIEN", "Writer (4,6)"], ["14", "IF YOU CAN’T BEAT ‘EM", "Resignation (2,3,4,4,2)"])))

# Slips of the blogger's that hid a clue, each from a real post.
def paragraphs(*rows):
    return "".join(f"<p>{r}</p>" for r in rows)
def groups(html):
    return [(g["lights"], g["answer"]) for g in F.parse_entries(html)[1]]
print("COUNTALONE", show(paragraphs("ACROSS", "1 Complain about (4)", "CARP",
    "25 Unfortunate wordplay for traders?", "(3- 7)", "BAD-MOUTHED", "27 Sensitive (4)", "SORE")))
print("GLUED", show(paragraphs("DOWN", *(x for n in range(1, 18) for x in (f"{n}Craftsman employed (4)", "CARP")),
    "1915 equals 500 plus 4 (7)", "DELIGHT", "20Sensitive one (4)", "SORE")).split("; ")[-2])
print("ZERO", answers(table(["ACROSS"], ["18", "CARP", "Complain about (4)"], ["0", "SORE", "Sensitive (4)"],
    ["21", "PUT", "Place (3)"])))
print("WRONGLENGTH", answers(paragraphs("DOWN", "1 Like a rash (8)", "STEEPLE", "2 Sensitive (4)", "SORE")))
print("MISCOUNTED", answers(paragraphs("DOWN", "1 The outcome, turning out (2,4,5)", "IN THE EVENT – anagram of something",
    "2 Sensitive (4)", "SORE")))
by_letter = [x for i in range(26) for x in (f"{chr(65 + i)} Complain about (4)", f"{i + 1}{'ad'[i % 2]} CARP – a fish")]
by_letter[0:2] = ["A Complain about sensitive (4,4)", "1a,1d CARP SORE – a fish"]
def lettered_post(rows, title="FT Christmas Crossword No 17,286 Set by Gozo"):
    rec = F.parse_post({"id": 1, "date": "2022-12-24T00:00:00", "categories": [6], "title": {"rendered": title},
                        "content": {"rendered": paragraphs(*rows, "ACROSS", "30 Place (3)", "PUT", "DOWN", "31 Place (3)", "PUT")}}, 6)
    first = [f"{e['number']}{e['direction'][0]}={e['answer']}|{e['clue']}" for e in rec["entries"] if e["number"] in (1, 2)]
    return rec["setter"], len(rec["entries"]), rec.get("cluesUnplaced"), first
print("LETTERED", lettered_post(by_letter))
print("LETTERSHORT", lettered_post(by_letter[:-2])[1:3])
print("JUMBOTITLE", lettered_post([], "FT 17,823 Jumbo crossword by Buccaneer")[0],
      F.parse_post({"id": 1, "date": "2022-12-24T00:00:00", "categories": [6], "title": {"rendered": "Jumbo 12 by Gozo"},
                    "content": {"rendered": ""}}, 6))
of = lambda series, n: {"series": series, "entries": [{}] * n}
print("BOUNDS", [F.plausible(of(s, n)) for s, n in (("FT", 72), ("FT", 73), ("independent", 72))],
      F.tg.size(of("FT", 72)), F.tg.size(of("timesjumbo", 90)))
print("NUMBERPROSE", answers(table(["DOWN"], ["2", "CARP", "Complain about (4)"], ["3", "MASSIF", "Range (6)"],
    ["", "", "12 MIDNIGHT + MASS"], ["4", "SORE", "Sensitive (4)"], ["5", "PUT", "Place (3)"])))
print("PREAMBLE", groups(paragraphs("Thanks to the setter.", "10. Endlessly in quest underwater (3,6) SEA URCHIN",
    "ACROSS", "1 Complain about (4)", "CARP", "DOWN", "2 Sensitive (4)", "SORE")))
print("SECONDHEADS", groups(table(["ACROSS"], ["1", "CARP", "Complain about (4)"], ["10", "", "See 8 Down"], ["DOWN"],
    ["7", "PUT", "Place (3)"], ["10", "BREATH YOU TAKE", "Every one, by the Police (6,3,4)"])))
print("LINKEDSLIP", groups(table(["ACROSS"], ["1", "CARP", "Complain about (4)"],
    ["8, 3", "GERRY AND THE PACMAKERS", "Band (5,3,3,10)"], ["12", "SORE", "Sensitive (4)"])))

# The Saturday prize is blogged on the Monday with Monday's puzzle, and a
# Wednesday blogged a day late on the Thursday with Thursday's.
recs = [{"number": n, "date": d} for n, d in ((100, "2026-09-14"), (101, "2026-09-15"),
        (102, "2026-09-16"), (103, "2026-09-17"), (104, "2026-09-18"),
        (105, "2026-09-21"), (106, "2026-09-21"), (107, "2026-09-22"),
        (108, "2026-09-24"), (109, "2026-09-24"))]
dates = F.print_dates(recs)
print("DATES", " ".join(f"{n}:{dates[n]:%a}" for n in sorted(dates)))
# The FT numbers Christmas Day, so each of these was blogged the day it is dated (ft_puzzles.CHRISTMAS_FROM).
dates = F.print_dates([{"number": n, "date": d} for n, d in (
    (246, "2025-12-22"), (247, "2025-12-23"), (248, "2025-12-24"),
    (249, "2025-12-25"), (250, "2025-12-26"))])
print("CLASH", " ".join(f"{n}:{dates[n]:%d}" for n in sorted(dates)))

# The FT reprints an old puzzle under a new number: the copy is skipped, named
# by the file already holding it, and a puzzle of its own still files.
import json, tempfile
from pathlib import Path
tmp = Path(tempfile.mkdtemp())
def built(number, clue):
    return {"id": f"ftcryptic-{number}", "number": number, "dimensions": {"cols": 5, "rows": 5},
            "entries": [{"number": 1, "direction": "across",
                         "position": {"x": 0, "y": 0}, "length": 5, "clue": {"text": clue}, "solution": "ABCDE"}]}
(tmp / "parsed.jsonl").write_text("".join(json.dumps({"post_id": n, "number": n, "date": "2026-09-01"}) + "\n"
                                          for n in (300, 301)))
(tmp / "grids.jsonl").write_text("".join(json.dumps({"post_id": n, "number": n, "date": "2026-09-01", "grid": []}) + "\n"
                                         for n in (300, 301)))
F.CACHE = tmp
F.ftp.sequence_window = lambda recs: (lambda date, number: True)
F.print_dates = lambda recs: {}
F.puzzle_path = lambda series, number: tmp / f"{series}-{number}.json"
F.ftp.build = lambda rec, row, series, day: (built(row["number"], "Old clue (5)" if row["number"] == 300 else "New clue (5)"), None)
F.held_by_content = lambda: {F.puzzle_integrity.content_hash(built(100, "Old clue (5)")): "ftcryptic-100"}
filed, skipped = F.file(write=False)
print("BRACKETS", F.tidy("Having paid, he [he] recovers (6)"), "|", F.tidy("Mark character [sic] as weary (7)"))
print("REPRINT", filed, sorted(k for k in skipped if k.startswith("reprint")))

# A file holding untidied clues is tidied on the next run:
# the blogger's definition slash goes from the clue and from the annotation's
# quotation of it. A file another tool wrote is left alone.
held = {**built(300, "Withdraw / cash"), "source": {"acquiredBy": F.GENERATOR}}
held["entries"][0]["clue"]["enumeration"] = "5"
held["entries"][0]["annotation"] = {"definition": "Withdraw /"}
(tmp / "ftcryptic-300.json").write_text("{}")
written = {}
F.read_puzzle_file = lambda path: json.loads(json.dumps(held))
F.write_puzzle_file = lambda path, puzzle, **kw: written.update({path.name: puzzle})
F.held_by_content = lambda: {}
F.file(write=True)
e = written["ftcryptic-300.json"]["entries"][0]
print("RETEXT", e["clue"]["text"], "|", e["annotation"]["definition"])
held["source"]["acquiredBy"] = "tools/ft_pdf_puzzles.py"
held["date"] = "2026-09-01"
written.clear()
import datetime
F.print_dates = lambda recs: {300: datetime.date(2026, 9, 2)}
F.file(write=True)
print("RETEXT_OTHER", "ftcryptic-300.json" in written)


out = sys.stdout.getvalue()
sys.stdout = _stdout
shutil.rmtree(tmp, ignore_errors=True)


def field(key):
    return "\n".join(l[len(key) + 1:] for l in out.splitlines() if l.startswith(key + " "))


check('the table layout, answer before clue, a clue opening with a number',
      '1a=STEAKHOUSE|Restaurant takes off (10); 6a=CARP|Complain about (4); 5d=MACKTHEKNIFE|Old woman trained (4,3,5); unsplit SECRET INTELLIGENCE SERVICE',
      field('TABLE'))
check('the list layout, and a linked answer with more words than lights left unsplit',
      '7a=SERENAWILLIAMS|She’s shown off wiles in Slam Era (6,8); 10a=ASPHALT|When pub key’s on top of roof? (7); unsplit THE BEST IN THE BUSINESS',
      field('LIST'))
check('the older table, number and clue in one cell',
      '1a=SACKRACE|Dismiss people in traditional event (4,4); 5a=SPIRIT|Booze cruises returning (6)',
      field('OLD'))
check('clues with no count: the count from the answer, a verdict is no clue',
      '1a=RECALL|Remember everything taking place behind play area (6); 4a=SEAPERCH|Trawl netting most of favourite type of fish (3,5); 13a=REGULAR|Serviceman’s uniform (7)',
      field('NOCOUNT'))
check("clues with no count, opening on the number's own line",
      '1a=DADSARMY|TV comedy Addams Family’s final run? Could be (4,4); 5a=CLAQUE|Clubs reportedly want people who’ll give a hand for pay (6)',
      field('NOCOUNT_INLINE'))
check('clues with no count after the answer, wordplay alone is no clue',
      '1a=ELBOWGREASE|Sally Bowles missing start of stage musical – it’s hard work (5,6); 7a=DUE|Short song expected (3); 9a=LOCUM|None',
      field('NOCOUNT_AFTER'))
check('clues with no count: an answer broken over two lines is one answer (ftcryptic-18399)',
      '7d=STEAKHOUSE|Restaurant takes off (10); 8d=HEREANDTHERE|Scattered 24 4 14 picked up. (4,3,5)',
      field('NOCOUNT_BROKEN'))
check('a count typed with a dot is read with its comma (ftcryptic-15350)',
      '4d=ICESHOW|How the Church is involved in popular entertainment (3,4); 5d=NOTONCE|Neocon and Democrat finally negotiated? Never! (3,4)',
      field('DOTTED'))
check("an answer not in capitals read off the clue's count",
      '1a=FACIAL|Beauty treatment? Female having a cold one gets a line reduced (6); 12a=JEANPAULSARTRE|A learner just getting excited about the old man who was a philosopher? (4-4,6); 6d=PENDULUM|Vacillator‘s choice about finishing university(8)',
      field('BYCOUNT'))
check("a clue held only in the answer's title is the clue, never the vote link; the slash goes",
      '9a=CONTRACT|Shrink’s terms of employment (8); 10a=EMBALM|Preserve postgrad qualification in wood (6)',
      field('TITLED'))
check("an FT blogger's bracketed words stay bracketed; an aside goes",
      'Having paid, he [he] recovers (6) | Mark character as weary (7)',
      field('BRACKETS'))
check("a held file of this tool's is tidied, its annotation's quotation with it",
      'Withdraw cash | Withdraw',
      field('RETEXT'))
check("a held file another tool wrote (the PDF's, dated by the FT's page) is neither tidied nor redated",
      'False',
      field('RETEXT_OTHER'))
check('number and setter off each title shape',
      "[(18489, 'Xela'), (18480, 'Mudd'), (18484, 'Julius'), (16342, 'Rosa Klebb'), (13150, 'Glow-worm'), (13151, 'Mudd'), (13975, 'Gozo'), (16570, 'Dogberry')]",
      field('TITLE'))
check("a linked answer shared out at the grid's light break",
      "[(5, 'FGHIJ', 'Linked (2,3,5)'), (8, 'PQRST', 'See 5')] [(5, 'FGHIJ'), (8, 'PQRST')]",
      field('SPLIT'))
check("a one-word answer run across two lights, its second light's direction unsaid, split by the grid",
      "[(2, 'down', 'BGLQV'), (3, 'down', 'DINSX')] False",
      field('RUNON_SPLIT'))
check("a clue the blogger typed on after is cut at its count, and only at the answer's own",
      '19d=SMELLED|Guy left on board 26 vehicle honked (7); 23d=AVERT|Turn aside commercial junking Democrat (5); 24d=BLESS|None',
      field('REMARK'))
check("an answer typed with the blog's anagram mark is read; marked letters under the clue are not",
      '14d=SECATEURS|Uses crate ordering garden tool (9); 15d=|Pure sort of small packet (6)',
      field('MARKED'))
check('a one-word answer cut between letters, no light under three, an unsaid direction both ways',
      "[[(18, 'across', 'PUT'), (23, 'across', 'RID')], [(18, 'across', 'PUT'), (23, 'down', 'RID')]]",
      field('CUTS'))
check('a run-on answer cut at its word break and once more inside a word',
      "[['ABC', 'DEFG', 'HIJ'], ['ABCD', 'EFG', 'HIJ']]",
      field('RUNON_CUTS'))
check('an answer of as many words as lights cut only at its word break',
      "[[(24, 'down', 'GEORGE'), (29, 'across', 'ORWELL')]]",
      field('WORD_CUTS'))
check("a linked head leaves its second light's direction to the grid (fifteensquared-198979)",
      "([([[24, 'down'], [29, None]], 'GEORGE ORWELL')], [])",
      field('UNSAID'))
check('a linked head naming each direction is split by the post',
      "([], ['24d=GEORGE|Writer completes psycho thriller competently on autopilot (6,6)', '29a=ORWELL|See 24'])",
      field('NAMED'))
check('a one-word answer under two numbers is left to the grid, not given to the first (fifteensquared-161126)',
      "([([[18, 'across'], [23, None]], 'PUTRID')], [])",
      field('RUNON'))
check('an answer that is the word ACROSS or DOWN is not read as a heading',
      '5a=ACROSS 10a=DWELL 1d=DOWN 2d=SORE 20d=DOWN',
      field('HEADWORDS'))
check('a heading after an unanswered clue of its length is still a heading',
      '29a= 1d=SORE',
      field('UNANSWERED'))
check('an answer cell with stray punctuation is read by its letters',
      '11a=HARDBOILEDEGG 12a=ATHLETIC 13a=EDNAOBRIEN 14a=IFYOUCANTBEATEM',
      field('SLIPPED'))
check('a count on a line of its own joins the clue above it (ftcryptic-18313)',
      '1a=CARP|Complain about (4); 25a=BADMOUTHED|Unfortunate wordplay for traders? (3- 7); 27a=SORE|Sensitive (4)',
      field('COUNTALONE'))
check('a number typed onto a clue that opens with another (ftcryptic-16527)',
      '19d=DELIGHT|15 equals 500 plus 4 (7)',
      field('GLUED'))
check('a light numbered 0 keeps it for the grid to number (ftcryptic-15393)',
      '18a=CARP 0a=SORE 21a=PUT',
      field('ZERO'))
check('an answer of the wrong length ends its light, unread (ftcryptic-18448)',
      '1d= 2d=SORE',
      field('WRONGLENGTH'))
check('an answer of the wrong length with its parse on the line ends its light too (ftcryptic-17286)',
      '1d= 2d=SORE',
      field('MISCOUNTED'))
check('clues printed by letter take their lights from the answers, and stay unplaced (ftcryptic-17286)',
      "('Gozo', 29, True, ['1a=CARP|(A) Complain about sensitive (4,4)', '1d=SORE|See 1 across', "
      "'2d=CARP|(B) Complain about (4)'])",
      field('LETTERED'))
check('a run of letters short of Z is not an alphabetical puzzle',
      '(2, None)',
      field('LETTERSHORT'))
check('a jumbo in the weekday numbering is read, any other jumbo is not (ftcryptic-17823)',
      'Buccaneer None',
      field('JUMBOTITLE'))
check('an FT jumbo of 72 lights is a 23x23 (ftcryptic-17286), and a Times one of 90 still a 27x27',
      '[True, False, False] 23 27',
      field('BOUNDS'))
check('prose that opens with a number is no light when lower ones follow (ftcryptic-17102)',
      '2d=CARP 3d=MASSIF 4d=SORE 5d=PUT',
      field('NUMBERPROSE'))
check('a clue printed above the first heading leaves its direction to the grid (ftcryptic-16570)',
      "[([[10, None]], 'SEAURCHIN')]",
      field('PREAMBLE'))
check('a linked answer headed by its second light goes to the first its "See" names (ftcryptic-16906)',
      "[([[8, 'down'], [10, 'across']], 'BREATHYOUTAKE')]",
      field('SECONDHEADS'))
check('a linked answer a letter out is kept as printed, to be corrected (ftcryptic-15357)',
      "[([[8, 'across'], [3, None]], 'GERRYANDTHEPACMAKERS')]",
      field('LINKEDSLIP'))
check('a puzzle blogged late dated to its own day: the prize to its Saturday',
      '100:Mon 101:Tue 102:Wed 103:Thu 104:Fri 105:Sat 106:Mon 107:Tue 108:Wed 109:Thu',
      field('DATES'))
check('a puzzle blogged on Christmas Day dated that day, and none before it moved',
      '246:22 247:23 248:24 249:25 250:26',
      field('CLASH'))
check('an FT reprint under a new number skipped as the puzzle it repeats',
      "['ftcryptic-301'] ['reprint of ftcryptic-100']",
      field('REPRINT'))

if fails:
    print(f"{len(fails)} failure(s)")
    sys.exit(1)
print("all ok")
