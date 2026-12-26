#!/usr/bin/env python3
# Does each filer that files through tools/filing.py report the same ids, reasons and text for a new puzzle, a reprint,
# a refused write, a puzzle with no answers and an answer SOURCE_ANSWER_WRONG corrects, dry run and real?
#
#     python3 tests/test_filing.py [--transcript]
#
# Each filer's reader is stood in by a page built back from a committed puzzle; its filing is real, written into a
# temporary folder. CT_TOOLS names another tools/ to run, so --transcript from two trees can be compared.
import collections
import contextlib
import copy
import datetime
import io
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
from _check import detailed_repr as check, fails

if os.environ.get("CT_TOOLS"):
    sys.path.insert(0, os.environ["CT_TOOLS"])

import andlit_azed
import fetch_puzzle as fp
import ft_pdf_puzzles
import ft_puzzles
import genius_posts
import genius_puzzles
import groups
import indy_puzzles
import puzzle_integrity
import puzzle_paths
import tls_image_keys
import tls_pdf_keys
import tls_puzzles

TMP = Path(tempfile.mkdtemp())
OUT = TMP / "out"
WRITTEN = {}
WRITE = fp.write_puzzle_file


def writer(path, puzzle, generator=None, dry_run=False, awaits=True):
    got = WRITE(path, puzzle, generator, dry_run, awaits)
    if not dry_run:
        filed = json.loads(Path(got).read_text(encoding="utf-8"))
        filed.get("source", {}).pop("acquiredOn", None)
        WRITTEN[Path(got).stem] = filed
    return got


# Every module that bound these names as it was imported (an older tools/ has no filing.py).
for mod in [fp, sys.modules.get("filing"), andlit_azed, ft_pdf_puzzles, ft_puzzles, genius_posts, genius_puzzles,
            indy_puzzles, tls_image_keys, tls_pdf_keys, tls_puzzles]:
    for name, stand_in in (("write_puzzle_file", writer),
                           ("puzzle_path", lambda series, number: OUT / f"{series}-{number}.json")):
        if hasattr(mod, name):
            setattr(mod, name, stand_in)

NEW, REPRINT, REFUSED, UNSOLVED, CORRECTED = range(5)
DAY = datetime.date(2024, 1, 5)


def answers(puzzle):
    return {groups.entry_id(e): e.get("solution") for e in puzzle["entries"]}


def cells(e):
    x, y = e["position"]["x"], e["position"]["y"]
    return [(y + i * (e["direction"] == "down"), x + i * (e["direction"] == "across")) for i in range(e["length"])]


def unsolve(p):
    for e in p["entries"]:
        e.pop("solution", None)
        e.pop("alteration", None)
    p["solutions"] = {"origin": "unsolved"}


def cases(series, first):
    """(the five puzzles by number, their numbers, the corrected one's (id, light), its right letters)."""
    puzzles = []
    for n in range(first, first + 5):
        p = json.loads(puzzle_paths.find(f"{series}-{n}").read_text(encoding="utf-8"))
        for e in p["entries"]:
            e.pop("annotation", None)
        puzzles.append(p)
    bad = puzzles[REFUSED]["entries"][0]
    bad["solution"] += "X"
    unsolve(puzzles[UNSOLVED])
    seen = collections.Counter(c for e in puzzles[CORRECTED]["entries"] for c in cells(e))
    e, i = next((e, i) for e in puzzles[CORRECTED]["entries"] for i, c in enumerate(cells(e))
                if seen[c] == 1 and e.get("solution") and not e.get("alteration"))
    served = e["solution"]
    right = served[:i] + ("B" if served[i] != "B" else "C") + served[i + 1:]
    key = (puzzles[CORRECTED]["id"], groups.entry_id(e))
    fp.SOURCE_ANSWER_WRONG[key] = (served, right, "stand-in")
    nums = list(range(first, first + 5))
    return dict(zip(nums, puzzles)), nums, key, (served, right)


def held_of(P, nums):
    return {puzzle_integrity.content_hash(P[nums[REPRINT]]): "elsewhere-1"}


def page(p):
    """A read page built back from puzzle `p`: its grid and clue list."""
    w, h = p["dimensions"]["cols"], p["dimensions"]["rows"]
    white = {c for e in p["entries"] for c in cells(e)}
    by = {groups.entry_id(e): e for e in p["entries"]}
    clues = []
    for e in p["entries"]:
        clue = e["clue"]
        if "enumeration" not in clue:
            continue
        lights = [(int(i.split("-")[0]), i.split("-")[1]) for i in e.get("group") or [groups.entry_id(e)]]
        assert all(f"{n}-{d}" in by for n, d in lights)
        clues.append({"lights": lights, "clue": f"{clue.get('text', 'x')} ({clue['enumeration']})",
                      "enumeration": clue["enumeration"]})
    return {"grid": ["".join("." if (y, x) in white else "#" for x in range(w)) for y in range(h)], "clues": clues,
            "setter": p["setter"], "origin": "published", "preamble": p.get("preamble") or "", "date": p["date"][:10],
            "number": p["number"]}


def run(call):
    """call()'s result, its printed text and what it wrote, in a fresh output folder."""
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    WRITTEN.clear()
    said = io.StringIO()
    with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
        got = call(said.write)
    return got, said.getvalue().replace(str(TMP), "TMP"), dict(WRITTEN)


def rows(path, items):
    path.write_text("".join(json.dumps(r) + "\n" for r in items), encoding="utf-8")


def genius(write, anonymous=False):
    G = genius_puzzles
    P, nums, key, pair = cases("genius", 245)
    if anonymous:       # no setter anywhere: a reprint is still called one, the rest are refused for it
        P[nums[NEW]]["setter"] = P[nums[REPRINT]]["setter"] = None
        G.setter_missing = lambda puzzle: puzzle.get("setter") is None
    G.INDEX = TMP / "index.json"
    G.INDEX.write_text(json.dumps({"puzzles": {str(n): {"date": P[n]["date"][:10], "url": f"https://www.theguardian.com/crosswords/genius/{n}"}
                                              for n in nums}}))
    G.blog_posts, G.blog_post, G.have_file = (lambda: {}), (lambda pid: None), (lambda kind, n: True)
    G.LOST, G.DATED = {}, {}
    G.read_puzzle = lambda n, post: page(P[n])
    why = sorted(G.UNSOLVED_FALLBACK)[0]
    G.assemble = lambda n, *a: (None, (why, "stand-in")) if n == nums[UNSOLVED] else (copy.deepcopy(P[n]), None)
    G.assemble_altered = lambda *a: (None, "stand-in")
    G.instructions_unheld = lambda pdf: False
    held = held_of(P, nums)
    ft_puzzles.held_by_content = lambda series="ftcryptic": dict(held)
    (filed, blocked, counts), said, written = run(lambda say: G.file(write=write, log=lambda s: say(s + "\n")))
    return P, nums, key, pair, filed, dict(blocked), said, written


def posts(write):
    G, gp = genius_posts, genius_posts.gp
    P, nums, key, pair = cases("genius", 245)
    gp.blog_posts, gp.blog_post = (lambda: {n: n for n in nums}), (lambda pid: {"id": pid})
    G.reads = lambda: {n: {"post": n} for n in nums}
    G.build = lambda n, read, post: (copy.deepcopy(P[n]), None)
    (filed, blocked), said, written = run(lambda say: G.file(write=write, log=lambda s: say(s + "\n")))
    return P, nums, key, pair, filed, blocked, said, written


def pdf(write):
    F = ft_pdf_puzzles
    P, nums, key, pair = cases("ftcryptic", 17617)
    ledger = TMP / "ledger.jsonl"
    ledger.unlink(missing_ok=True)
    F.read_index = lambda move=False: {"puzzles": {}}
    F.blog_posts, F.held = (lambda: {}), (lambda: {n: {} for n in nums})
    F.local = lambda path, move=True: ledger
    F.fitted_dates = lambda todo, idx, found: {n: DAY for n in todo}
    F.neighbour_date = lambda n, idx: DAY
    F.how_of, F.pdf_bytes, F.read_pdf = (lambda n, row: "live"), (lambda n, row: n), (lambda data: data)
    F.assemble = lambda n, *a: (copy.deepcopy(P[n]), None)
    F.judged_on = lambda *a: "key"
    held = held_of(P, nums)
    ft_puzzles.held_by_content = lambda series="ftcryptic": dict(held)
    (filed, skipped), said, written = run(lambda say: F.file(write=write, log=lambda s: say(s + "\n")))
    said += ledger.read_text() if ledger.exists() else ""
    return P, nums, key, pair, filed, dict(skipped), said, written


def blog_cache(mod, series, nums, P):
    mod.CACHE = TMP / "cache"
    mod.CACHE.mkdir(exist_ok=True)
    lines = [{"post_id": n, "number": n, "series": series, "date": P[n]["date"][:10]} for n in nums]
    rows(mod.CACHE / "parsed.jsonl", lines)
    rows(mod.CACHE / "grids.jsonl", lines)
    mod.ftp.build = lambda rec, row, series_, day: (copy.deepcopy(P[row["number"]]), None)
    return lines


def ft(write):
    F = ft_puzzles
    P, nums, key, pair = cases("ftcryptic", 17617)
    blog_cache(F, F.SERIES, nums, P)
    F.ftp.sequence_window = lambda recs: (lambda date, number: True)
    F.print_dates, F.listing_dates, F.filed_without_post = (lambda r: {}), (lambda d: {}), (lambda posted: [])
    held = held_of(P, nums)
    F.held_by_content = lambda series="ftcryptic": dict(held)
    (filed, skipped), said, written = run(lambda say: F.file(write=write))
    return P, nums, key, pair, filed, dict(skipped), said, written


def indy(write):
    D = indy_puzzles
    P, nums, key, pair = cases("independent", 11614)
    posted = blog_cache(D, D.DAILY, nums, P)
    D.retext_held = lambda write=True: 0
    D.file_blog_puzzles.sequence_window = lambda ps: (lambda date, number: True)
    D.ft.print_dates, D.sunday_dates, D.printed_days = (lambda r: {}), (lambda r: {}), (lambda r: {})
    held = held_of(P, nums)
    D.ft.held_by_content = lambda series="ftcryptic": dict(held)
    (filed, skipped), said, written = run(lambda say: D.file(posted, write=write))
    return P, nums, key, pair, filed, dict(skipped), said, written


def azed(write):
    A = andlit_azed
    P, nums, key, pair = cases("azed", 2690)
    A.index = lambda: {n: (P[n]["date"][:10], "") for n in nums}
    A.urls, A.blog_records, A.can_ocr = (lambda: {}), (lambda: {}), (lambda: False)
    A.cached, A.read = (lambda n: TMP / str(n)), (lambda path, number=None, scans=True: {})
    A.assemble = lambda n, *a: (copy.deepcopy(P[n]), None, "")
    A.HELD = TMP / "held.json"
    A.HELD.unlink(missing_ok=True)
    (filed, held), said, written = run(lambda say: A.file(write=write, log=lambda s: say(s + "\n")))
    said += A.HELD.read_text() if A.HELD.exists() else ""
    return P, nums, key, pair, filed, dict(held), said, written


def tls_keys(mod, write):
    """tls_pdf_keys and tls_image_keys: held unsolved puzzles filled from a later page."""
    P, nums, key, pair = cases("tls", 1508)
    fills = {P[n]["id"]: answers(P[n]) for n in nums}
    P[nums[REFUSED]]["entries"][0]["solution"] = fills[P[nums[REFUSED]]["id"]][key_of(P[nums[REFUSED]])] = \
        P[nums[REFUSED]]["entries"][0]["solution"][:-1]
    P[nums[REFUSED]]["bogus"] = True        # what the write gate refuses whatever the fill
    store = TMP / "tls-held"
    shutil.rmtree(store, ignore_errors=True)
    (store / "pdf").mkdir(parents=True)
    paths = {}
    for i, n in enumerate(nums):
        p = copy.deepcopy(P[n])
        unsolve(p)
        paths[n] = store / f"{p['id']}.json"
        paths[n].write_text(json.dumps(p), encoding="utf-8")
        (store / "pdf" / f"{n + mod.SOLUTION_LAG}.pdf").write_text("")
    tls_pdf_keys.held_unsolved = lambda: paths
    return P, nums, key, pair, fills, store


def key_of(p):
    return groups.entry_id(p["entries"][0])


def pdf_keys(write):
    K = tls_pdf_keys
    P, nums, key, pair, fills, store = tls_keys(K, write)
    K.CACHE = store
    K.answers = lambda puzzle, path: ((None, "no grid letters in the PDF text") if puzzle["number"] == nums[UNSOLVED]
                                      else (fills[puzzle["id"]], None))
    got, said, written = run(lambda say: K.main(["--write"] if write else []))
    return P, nums, key, pair, sorted(written), {}, said, written


class Pool:
    def __init__(self, workers):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    imap_unordered = staticmethod(map)


def image_keys(write):
    T = tls_image_keys
    P, nums, key, pair, fills, store = tls_keys(T, write)
    T.CACHE, T.Pool, T.page_image = store / "none", Pool, (lambda number: True)
    T.read_one = lambda job: ((job[0], None, "no grid") if job[0] == nums[UNSOLVED]
                              else (job[0], fills[P[job[0]]["id"]], "read"))
    got, said, written = run(lambda say: T.main(["--write"] if write else []))
    return P, nums, key, pair, sorted(written), {}, said, written


def no_answers():
    """tls_puzzles.unsolved, the no-answers builder it shares with Genius."""
    P, *_ = cases("tls", 1508)
    out = []
    for n, p in P.items():
        puzzle, why = tls_puzzles.unsolved(n, page(p), "u")
        out.append([puzzle, why])
    return out


FILERS = {"genius_puzzles": genius, "genius_posts": posts, "ft_pdf_puzzles": pdf, "ft_puzzles": ft,
          "indy_puzzles": indy, "andlit_azed": azed, "tls_pdf_keys": pdf_keys, "tls_image_keys": image_keys}
#: Those that look for a reprint before writing, and those whose answers SOURCE_ANSWER_WRONG corrects.
REPRINTS = {"genius_puzzles", "ft_pdf_puzzles", "ft_puzzles", "indy_puzzles"}
CORRECTS = {"genius_puzzles", "ft_pdf_puzzles", "ft_puzzles", "andlit_azed"}
KEYS = {"tls_pdf_keys", "tls_image_keys"}
#: How each names the reprint and the refusal.
SAYS = {"genius_puzzles": ("{n}: reprint: elsewhere-1\n", "{n}: refused on write: "),
        "genius_posts": (None, "{n}: refusing to write genius-{n}: "),
        "ft_pdf_puzzles": ("{n}: reprint of elsewhere-1\n", "{n}: refused on write: "),
        "andlit_azed": (None, "No {n}: refused on write: refusing to write azed-{n}: "),
        "tls_pdf_keys": (None, "tls-{n}: refused on write: refusing to write tls-{n}: "),
        "tls_image_keys": (None, '"number": {n}, "refused": "RefusedWrite: refusing to write tls-{n}: ')}


def expect(name, write, got):
    P, nums, key, (served, right), filed, blocked, said, written = got
    label = f"{name} {'real' if write else 'dry'}"
    ids = {n: P[n]["id"] for n in nums}
    # ft_puzzles, indy_puzzles and andlit_azed run no write checks in a dry run, the others do.
    checked = write or name in {"ft_pdf_puzzles", "genius_posts"}
    want = {ids[nums[i]] for i in (NEW, REPRINT, REFUSED, UNSOLVED, CORRECTED)}
    if name in REPRINTS:
        want.discard(ids[nums[REPRINT]])
    if checked:
        want.discard(ids[nums[REFUSED]])
    if name in KEYS:    # no key off the page for the unsolved one; a dry run writes nothing
        want = want - {ids[nums[UNSOLVED]], ids[nums[REPRINT]] if not write else None} if write else set()
    check(f"{label}: filed ids", set(filed) == want, sorted(filed))
    check(f"{label}: writes what it files", set(written) == (want if write else set()), sorted(written))
    reprint, refused = SAYS.get(name, (None, None))
    if name in REPRINTS:
        if reprint:
            check(f"{label}: reprint reason", reprint.format(n=nums[REPRINT]) in said, said)
        else:
            check(f"{label}: reprint reason", blocked.get("reprint of elsewhere-1") == 1, blocked)
    if checked and (name not in KEYS):
        if refused:
            check(f"{label}: refusal text", refused.format(n=nums[REFUSED]) in said, said)
        else:
            ours = [k for k in blocked if k.startswith("refused on write: ") and "refusing to write" not in k]
            check(f"{label}: refusal reason", len(ours) == 1 and blocked[ours[0]] == 1, blocked)
    elif name in KEYS and write:
        check(f"{label}: refusal text", refused.format(n=nums[REFUSED]) in said, said)
    if write:
        if name not in KEYS:
            check(f"{label}: no answers filed as none", not any(answers(written[ids[nums[UNSOLVED]]]).values()),
                  answers(written[ids[nums[UNSOLVED]]]))
        word = answers(written[ids[nums[CORRECTED]]])[key[1]]
        check(f"{label}: the corrected answer", word == (right if name in CORRECTS else served), (word, served, right))


transcript = {}
try:
    for name, filer in FILERS.items():
        for write in (False, True):
            got = filer(write)
            transcript[f"{name} {write}"] = got[4:]
            if "--transcript" not in sys.argv:
                expect(name, write, got)
    for write in (False, True):
        got = genius(write, anonymous=True)
        nums, blocked = got[1], got[5]
        transcript[f"genius_puzzles anonymous {write}"] = got[4:]
        if "--transcript" not in sys.argv:
            check("genius_puzzles: no setter is refused, a reprint is still a reprint",
                  blocked.get(genius_puzzles.NO_SETTER) == [nums[NEW]] and blocked.get("reprint") == [nums[REPRINT]], blocked)
    transcript["tls_puzzles"] = no_answers()
    built = [p for p, why in transcript["tls_puzzles"] if p]
    if "--transcript" in sys.argv:
        print(json.dumps(transcript, indent=1, sort_keys=True, default=str))
    else:
        check("tls_puzzles: builds with no answers", len(built) >= 4 and not any(
            any(answers(p).values()) for p in built), [why for p, why in transcript["tls_puzzles"]])
        check("tls_puzzles: source", all(p["source"] == {"url": "u", "gridOrigin": "published"} for p in built), built)
finally:
    shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if fails else 0)
