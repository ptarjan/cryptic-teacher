#!/usr/bin/env python3
# Does first_reads scout every big group early and order the rest by what its first reads filed?
#
#     python3 tests/test_first_reads.py
#
# Pure: units are dicts, the tally rows are lists. Each paper keeps its turns; unit kinds other than
# never-read reads keep their places; a failure past FAIL_HOURS no longer counts.
import _path  # puts tools/ on sys.path
import first_reads as F

F.TARGET = 20  # the pages below are laid out for groups of this size

fails = []


def check(name, ok, *detail):
    if not ok:
        fails.append(name)
        print("FAIL", name, *detail)


def page(paper, series, date, reason="never read", kind="read"):
    return {"kind": kind, "paper": paper, "rel": f"{series}/{date}", "reason": reason, "date": date, "needs": [f"{series}/{date}"]}


def days(series, year, n, paper):
    return [page(paper, series, f"{year}-{1 + i // 28:02d}-{1 + i % 28:02d}") for i in range(n)]


tele50 = days("GaleTelegraph1950UKEnglish", 1950, 90, "telegraph")
tele60 = days("GaleTelegraph1960UKEnglish", 1960, 60, "telegraph")
indy80 = days("GaleIndependent1988UKEnglish", 1988, 50, "galeindependent")
fix = page("telegraph", "GaleTelegraph1951UKEnglish", "1951-01-01", reason="some fix reread")
tele = tele50[:60] + tele60
reads = []
for i in range(len(tele)):  # paper turns: telegraph, indy, telegraph ...
    reads.append(tele[i])
    if i < len(indy80):
        reads.append(indy80[i])
reads.insert(3, fix)

check("group_of", F.group_of("GaleTelegraph1950UKEnglish/1950-01-01") == "GaleTelegraph 1950s")

NOW, CODE = 1_000_000.0, "c1"
rows = [[NOW - 60, "GaleTelegraph 1950s", 0, CODE]] * 9 + [[NOW - 60, "GaleTelegraph 1960s", 1, CODE]] * 12
counts = F.valid_counts(rows, NOW, CODE)
check("valid_counts", counts == {"GaleTelegraph 1950s": [0, 9], "GaleTelegraph 1960s": [12, 12]}, counts)
check("a failure of an older code still counts", F.valid_counts(rows, NOW, "c2") == counts)
check("a failure past FAIL_HOURS is dropped", F.valid_counts([[NOW - (F.FAIL_HOURS + 1) * 3600, "g", 0, CODE]], NOW, CODE) == {})
check("a filed one past FAIL_HOURS stands", F.valid_counts([[NOW - (F.FAIL_HOURS + 1) * 3600, "g", 1, CODE]], NOW, CODE) == {"g": [1, 1]})

out, scouts, held = F.arrange(reads, counts)
check("same units", sorted(u["rel"] for u in out) == sorted(u["rel"] for u in reads) and len(out) == len(reads))
check("scouts are marked, the plan's own units are not", all(u.get("scout") for u in scouts) and not any("scout" in u for u in reads))
check("fix reread keeps its place", out.index(fix) == reads.index(fix))
by = {}
for u in scouts:
    by.setdefault(F.group_of(u["rel"]), []).append(u)
check("only the unmeasured group is scouted, 1950s has 9 outcomes: 4 more", len(by.get("GaleTelegraph 1950s", [])) == 4, by.keys())
check("indy 1980s (no outcomes) gets a handful", len(by.get("GaleIndependent 1980s", [])) == 4)
check("1960s (12 outcomes, 60 pages) gets 4 too", len(by.get("GaleTelegraph 1960s", [])) == 4)
check("scouts spread over the dates", len({u["date"][:7] for u in by["GaleTelegraph 1950s"]}) >= 2,
      [u["date"] for u in by["GaleTelegraph 1950s"]])
lead = [u for u in out if F.is_first_read(u)][:len(scouts)]
check("scouts lead the never-read reads", {id(u) for u in lead} == {id(u) for u in scouts})
rest = [u for u in out if F.is_first_read(u)][len(scouts):]
order = []
for u in rest:
    g = F.group_of(u["rel"])
    if g not in order:
        order.append(g)
check("within telegraph the filing 1960s go before the failing 1950s",
      [g for g in order if g.startswith("GaleTelegraph")] == ["GaleTelegraph 1960s", "GaleTelegraph 1950s"], order)
check("held names the failing group", [h[0] for h in held] == ["GaleTelegraph 1950s"] and held[0][1:3] == (0, 9), held)
shares = [F.share(counts, F.group_of(u["rel"])) for u in rest]
check("behind the scouts the never-read reads of every paper go by their group's measured share, best first",
      shares == sorted(shares, reverse=True), shares[:3])
done2 = {"GaleTelegraph 1950s": [1, 20], "GaleTelegraph 1960s": [2, 20], "GaleIndependent 1980s": [15, 20]}
out2 = [u for u in F.arrange(reads, done2)[0] if F.is_first_read(u)]
firsts = []
for u in out2:
    if F.group_of(u["rel"]) not in firsts:
        firsts.append(F.group_of(u["rel"]))
check("papers have no turns: the best group of any paper goes first, its whole run",
      firsts == ["GaleIndependent 1980s", "GaleTelegraph 1960s", "GaleTelegraph 1950s"]
      and all(u["paper"] == "galeindependent" for u in out2[:50]), firsts)
out3 = [u for u in F.arrange(reads, done2, (), ("galeindependent",))[0] if F.is_first_read(u)]
check("the pages of a last paper stay behind every other paper's, whatever its share",
      all(u["paper"] == "galeindependent" for u in out3[-50:]) and out3[0]["paper"] == "telegraph")
_held = [{**u, "heldPuzzles": True} if i == 0 else u for i, u in enumerate(reads)]
out4 = [u for u in F.arrange(_held, done2)[0] if F.is_first_read(u)]
check("a page with held puzzles goes behind the other papers' pages of a lower share too",
      out4[-1].get("heldPuzzles") and sum(1 for u in out4 if u.get("heldPuzzles")) == 1)
check("exempt paper not moved", F.arrange(reads, counts, {"telegraph", "galeindependent"})[0] == reads)
check("log line names both", "scouting" in F.log_line(out, scouts, held) and "0 of 9 filed, held behind others" in F.log_line(out, scouts, held),
      F.log_line(out, scouts, held))

done = {k: [20, 20] for k in ("GaleTelegraph 1950s", "GaleTelegraph 1960s", "GaleIndependent 1980s")}
check("measured groups are not scouted", F.arrange(reads, done)[1] == [])

need = {(u["paper"], r) for u in scouts for r in [u["rel"]]}
scans = [{"kind": "scan", "paper": "telegraph", "rel": f"x/{i}"} for i in range(5)] + [{"kind": "scan", "paper": scouts[0]["paper"], "rel": scouts[0]["rel"]}]
check("scouts' scans lead", F.scouts_scans(scans, scouts)[0]["rel"] == scouts[0]["rel"] and len(F.scouts_scans(scans, scouts)) == 6)
check("only the scouts' scans are marked, the plan's own units untouched",
      all(("scout" in u) == (u["rel"] in {r for s in scouts for r in [s["rel"], *(s.get("needs") or ())]})
          for u in F.scouts_scans(scans, scouts)) and not any("scout" in u for u in scans))

two = [{"kind": "read", "paper": "p", "rel": f"GalePaper19{d}{i}UKEnglish/19{d}{i}-01-0{i + 1}", "needs": [f"h/{d}{i}"]}
       for d in (6, 5) for i in range(2)]
turns = F.scouts_scans([{"kind": "scan", "paper": "p", "rel": r} for u in two for r in (u["rel"], *u["needs"])], two)
check("each group's first scout is scanned before any group's second, its hosts with it",
      [s["rel"][-2:] for s in turns if s["rel"].startswith("h/")] == ["50", "60", "51", "61"])

# A page whose Gale citation prints no number is a group of its own, measured apart from its decade's numbered pages.
check("unnumbered: no digit in any citation", F.unnumbered([{"cited": "Today's Crossword Puzzle"}]))
check("unnumbered: a numbered citation", not F.unnumbered([{"cited": "Today's Crossword Puzzle No. 1,618"}]))
check("unnumbered: no citation at all", not F.unnumbered([{"file": "x"}]) and not F.unnumbered([]))
F._SHAPES_LOADED.append(True)
F._SHAPES["GaleTelegraph1926UKEnglish/1926-03-02"] = True
check("group_of splits an unnumbered page", F.group_of("GaleTelegraph1926UKEnglish/1926-03-02") == "GaleTelegraph 1920s" + F.NO_NUMBER)
check("group_of keeps a numbered page in its decade", F.group_of("GaleTelegraph1928UKEnglish/1928-03-02") == "GaleTelegraph 1920s")
F._SHAPES.clear()

# A page whose citation names no crossword to read (an article, a letter, the Saturday Children's puzzle) is a group of its own
# too, ahead of "prints no number" (it has none), but a numbered citation under a wrong "grid": false is a puzzle's page.
G = F.gale_citation
check("names_no_puzzle: an article Gale gives no grid", G.names_no_puzzle([{"cited": "Slow-Work Crosswords", "grid": False}]))
check("names_no_puzzle: the Children's Crossword Puzzle", G.names_no_puzzle([{"cited": "Children's Crossword Puzzle", "grid": True}]))
check("names_no_puzzle: a crossword with a grid is a puzzle's page", not G.names_no_puzzle([{"cited": "'The Daily Telegraph' Crosswords", "grid": True}]))
check("names_no_puzzle: a numbered citation with grid false is a puzzle's page",
      not G.names_no_puzzle([{"cited": "Crossword Puzzle No. 2,109", "grid": False}]))
check("names_no_puzzle: the Children's with another page's puzzle", not G.names_no_puzzle([{"cited": "Children's Crossword Puzzle"}, {"cited": "Crossword Puzzle No. 2,109"}]))
check("names_no_puzzle: no citation at all", not G.names_no_puzzle([{"file": "x"}]) and not G.names_no_puzzle([]) and not G.names_no_puzzle(None))
F._SHAPES["GaleTelegraph1933UKEnglish/1933-04-15"] = True
F._PUZZLELESS["GaleTelegraph1933UKEnglish/1933-04-15"] = True
check("group_of splits a page naming no crossword from the unnumbered ones", F.group_of("GaleTelegraph1933UKEnglish/1933-04-15") == "GaleTelegraph 1930s" + F.NO_PUZZLE)
F._SHAPES["GaleTelegraph1933UKEnglish/1933-04-18"] = True
check("group_of keeps an unnumbered page that names a crossword apart", F.group_of("GaleTelegraph1933UKEnglish/1933-04-18") == "GaleTelegraph 1930s" + F.NO_NUMBER)
F._SHAPES.clear()
F._PUZZLELESS.clear()

# The Nation's editions (NationScans<year>/<day>) are a group of their own per decade and run behind every other
# paper's never-read pages (edition_queue.behind_last puts them last first): their scouts still lead, the rest stay last.
nation = [page("nationmag", "NationScans1946", f"1946-{1 + i // 28:02d}-{1 + i % 28:02d}") for i in range(30)]
check("group_of names a Nation edition's decade", F.group_of(nation[0]["rel"]) == "NationScans194 1940s", F.group_of(nation[0]["rel"]))
behind = [u for u in reads if u["paper"] != "nationmag"] + nation
n_out, n_scouts, _ = F.arrange(behind, {}, (), ("nationmag",))
nation_scouts = [u for u in n_scouts if u["paper"] == "nationmag"]
nation_rest = [u for u in nation if u["rel"] not in {v["rel"] for v in nation_scouts}]
check("the Nation's group is scouted like any other: 4 pages", len(nation_scouts) == 4, len(nation_scouts))
check("the Nation's scouts stand among the other scouts, ahead of every unscouted never-read page",
      all(n_out.index(u) < n_out.index(next(v for v in n_out if v not in n_scouts and F.is_first_read(v))) for u in nation_scouts))
check("the Nation's other pages stay behind every other paper's", n_out[-len(nation_rest):] == nation_rest, len(nation_rest))

# 12-10: a first read counts by new puzzles; old-shape rows count for nothing; held-puzzle pages go last and are not scouts.
import json
import os
import tempfile

_tmp = tempfile.mkdtemp()
_path = os.path.join(_tmp, "first_reads.json")
_old = [[NOW - 60, "GaleFT 1970s", 1, CODE]] * 30
with open(_path, "w") as _f:
    json.dump(_old, _f)
_t = F.Tally(path=lambda: _path, clock=lambda: NOW)
check("rows without the new field are ignored", _t.rows() == [] and _t.counts(CODE) == {}, _t.rows())
_ft = page("ft", "GaleFT1975UKEnglish", "1975-01-01")
_t.note(_ft, 0, CODE)  # wrote only held puzzles: no new one
_t.note(_ft, 2, CODE)
check("a first read counts by its new puzzles, the old rows dropped on the write",
      _t.counts(CODE) == {"GaleFT 1970s": [1, 2]}, _t.counts(CODE))
check("a write of held puzzles is a failure", F.valid_counts([[NOW, "g", 0, CODE, 1]], NOW, CODE) == {"g": [0, 1]})

_hp = [{**page("ft", "GaleFT1975UKEnglish", f"1975-02-{1 + i:02d}"), "heldPuzzles": i < 5} for i in range(30)]
_o, _sc, _ = F.arrange(_hp, {"GaleFT 1970s": (10, 20)})
check("held-puzzle pages go behind the pages with none held", all(not u.get("heldPuzzles") for u in _o[:25]) and
      all(u.get("heldPuzzles") for u in _o[25:]), [u["rel"] for u in _o[:3]])
_o, _sc, _ = F.arrange(_hp, {})
check("a scout is a page with no puzzle held", _sc and not any(u.get("heldPuzzles") for u in _sc), len(_sc))
check("no page is dropped", len(_o) == 30)

# 12-15: a group whose failures aged out is scouted again, but keeps its place by every outcome of the last OK_HOURS.
_stale = [[NOW - (F.FAIL_HOURS + 1) * 3600, "GaleIndependent 1980s", 0, CODE, 1]] * 16
_rows = _stale + [[NOW - 60, "GaleTelegraph 1950s", int(i < 6), CODE, 1] for i in range(20)] + [[NOW - 60, "GaleTelegraph 1960s", int(i < 12), CODE, 1] for i in range(20)]
_o, _sc, _ = F.arrange(reads, F.valid_counts(_rows, NOW, CODE), order=F.standing_counts(_rows, NOW))
_after = [u for u in _o if F.is_first_read(u)][len(_sc):]
check("a group failing all its reads is scouted again when they age out, its other pages last",
      len(_sc) == 4 and all(u["paper"] == "galeindependent" for u in _sc + _after[-46:]), len(_sc))
check("an unmeasured group stands between the groups above and below the share of all together",
      F.share({"a": [12, 20], "b": [2, 20]}, "b") < F.share({"a": [12, 20], "b": [2, 20]}, "c") < F.share({"a": [12, 20], "b": [2, 20]}, "a"))

print("first reads:", "all checks passed" if not fails else f"FAILED {fails}")
raise SystemExit(1 if fails else 0)
