"""Each puzzle page's render in the workers, and the reuse of last build's (tools/page_cache.py).

Part of tools/build_seo_pages.py, which imports every name here.
"""

import collections
import functools
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import showcase  # which puzzles /showcase/ picks, and why
import puzzle_tags
import series as series_meta
import solver_pick
from puzzle_io import read_puzzle_view  # one glob, one reader for every tool
from shims import with_blog_facts  # one glob, one reader for every tool
import puzzle_paths  # one puzzles/ for every tool
import blog_store  # sidecar_of(): the blog-facts file beside a puzzle file
import page_cache  # last build's puzzle pages, reused when nothing moved
import card_heads
import annotation  # ABBR_ASKED: the abbreviation lookups a page re-checks
import parallel  # the corpus across the cores
import page_html
from page_html import ROOT, _asset
from page_write import PUZZLE_ROOT, omit_end_tags, relative_links, write_output
from page_ratings import setter_href
from page_puzzle import page_row, puzzle_page
from page_lexicon import clue_blocks, indicator_candidates, indicator_found, indicator_lexicon_hash


# ------------------------------------------------------------------------ run

#: (solved, neighbours, meta, check, fingerprint, stored) for
#: puzzle_page_job(), set by outputs() before its workers fork.
_PAGES = None


def series_neighbours(stubs):
    """[(newer, older)] for each stub of the newest-first list: the adjacent
    puzzle of the same series, or None. A pager that steps to whatever another
    paper printed the same day is a link to a random puzzle."""
    out, last = [None] * len(stubs), {}
    for i, p in enumerate(stubs):
        s = p.get("series") or "cryptic"
        j = last.get(s)
        out[i] = [stubs[j] if j is not None else None, None]
        if j is not None:
            out[j][1] = p
        last[s] = i
    return [tuple(n) for n in out]


_SETTER_ROWS = (None, {})  # (file stamp, {puzzle id: its rows' json})


def setter_rows(pid):
    """Puzzle `pid`'s rows of tools/data/setter_error.json (keyed "puzzle id/entry id"),
    as json text; None when it has none. A page's key holds them, as the global
    fingerprint leaves the file out (page_cache.PER_PUZZLE). Read again when the
    file's stamp moves."""
    global _SETTER_ROWS
    path = ROOT / "tools/data/setter_error.json"
    try:
        st = path.stat()
        stamp = (st.st_mtime_ns, st.st_size)
    except OSError:
        return None
    if _SETTER_ROWS[0] != stamp:
        by = {}
        for k, v in json.loads(path.read_text(encoding="utf-8")).items():
            by.setdefault(k.split("/", 1)[0], {})[k] = v
        _SETTER_ROWS = (stamp, {p: json.dumps(r, sort_keys=True) for p, r in by.items()})
    return _SETTER_ROWS[1].get(pid)


def page_key(i, under=None):
    """Puzzle page i's per-page inputs, under the build's fingerprint (or `under` in its place: own_key()): what
    tools/page_cache.py reuses a stored page by. Its puzzle file, its blog
    facts, the part of its index row it prints (page_row), its pager
    neighbours, its setter-error rows and whether its card is drawn; everything else it reads is
    code or data, in the fingerprint."""
    solved, neighbours, meta, _, fp, _ = _PAGES
    path, stub = solved[i]
    pid = stub["id"]
    h = hashlib.sha256()
    if under is not None:
        fp = under
    # The solver's code is not in fp: the puzzle's view, hashed in its index row,
    # stands for it. A row without the hash makes a key no stored page has.
    view = (meta.get(pid) or {}).get("pageView") or os.urandom(8).hex()
    for part in (fp, view, json.dumps(stub, sort_keys=True, default=str),
                 puzzle_paths.relative(path, ROOT) or str(path),
                 page_cache.blob_id(path),
                 page_cache.blob_id(blog_store.sidecar_of(path)),
                 setter_rows(pid),
                 # Whether the setter's name links to a page: the corpus, not the puzzle, decides.
                 setter_href((meta.get(pid) or {}).get("setter") or ""),
                 json.dumps(page_row(meta.get(pid)), sort_keys=True, default=str),
                 json.dumps(neighbours[i], sort_keys=True, default=str),
                 (ROOT / f"og/{pid}.png").exists()):
        h.update(f"{part}\0".encode("utf-8", "surrogateescape"))
    return h.hexdigest()


def own_key(i):
    """Puzzle page i's own inputs alone: page_key() without the code. A live build (carry_live) leaves an older code's
    page up only while this is what it was, so a page whose puzzle was edited is never one of them.

    Beside page_key()'s parts it holds the puzzle's rows of the tables that page_key() leaves to the fingerprint, and
    page_cache.VERSION: a bump of that renders every page in the next deploy. So does any edit to what is hashed here."""
    stub = _PAGES[0][i][1]
    pid, paper = stub["id"], series_meta.of(stub) or "cryptic"
    book = series_meta.book_row(paper, stub.get("number")) if series_meta.is_book(paper) else None
    rows = [pid in puzzle_tags.blogged_ninas(), sorted(solver_pick.picks(pid)), book]
    return page_key(i, f"own {page_cache.VERSION} {json.dumps(rows, sort_keys=True, default=str)}")


def stamp_now(rel):
    """The asset's URL as it is today, None when the asset is gone (stamp_assets.digest() ends the build on one)."""
    try:
        return _asset(rel)
    except SystemExit:
        return None


def restamp(path, moved, check):
    """The stored page's text with each moved asset's old ?v= value replaced by
    the new one, written to `path` unless `check`; None when an old stamp is
    not in the page (then it is rendered). `moved` is [(rel, old absolute URL)].
    Every form of the URL (absolute, relative, in og:image or the JSON-LD)
    ends in "<rel>?v=<hash>", so replacing that is the render with the new
    hash: a stamp is the only thing an asset's bytes reach in a page."""
    text = Path(path).read_bytes().decode("utf-8")
    for rel, url in moved:
        old, new = f"{rel}?v={url.rsplit('?v=', 1)[1]}", f"{rel}?v={_asset(rel).rsplit('?v=', 1)[1]}"
        if old not in text:
            return None
        text = text.replace(old, new)
    if not check:
        Path(path).write_bytes(text.encode("utf-8"))
    return text


#: The archive a bounded build reads last build's pages from, set by outputs() before its workers fork.
_ARCHIVE = None


def stored_copy(path):
    """Where to read the stored page that belongs at `path`: there, or, for one a bounded build holds in memory and
    has not written (page_archive), a scratch copy. Written to its place and then again with its new stamps, each of
    the 4,000 waited for the disk to end the first write: up to 11 s of a push (run 51143070808)."""
    return path if not _ARCHIVE or path.exists() else _ARCHIVE.scratch(path.parent.name) or path


def reuse_page(i, apply=True):
    """(result, key, why) for puzzle page i of the solved list: `result` is the
    stored page's puzzle_page_job() result when every check passes (its key,
    the abbreviation pairs it looked up, the file on disk), the stamps of the
    assets it asked for rewritten when they moved (`apply`), else None and
    `why` names the check that failed. Shared by
    puzzle_page_job() and the parent-side first pass (reuse_first)."""
    solved, neighbours, meta, check, fp, stored = _PAGES
    path = puzzle_paths.PUZZLE_DIR / solved[i][1]["id"] / "index.html"
    key = page_key(i) if fp else None
    hit = stored.get(key) if key else None
    # Why a page is rendered, by series, for the log: its key moved, a stamped
    # asset it asked for did, or its file is not the one that was written.
    series = solved[i][1].get("series")
    why = f"key:{series}"
    # The store holds the showcase facts the file states; the index row's
    # (difficulty index, tags) move without the page, so they are added fresh.
    row = meta.get(solved[i][1]["id"])
    if hit:
        asked, digest, blocks, cands, lex, found, file_facts, abbrs, *made = hit
        moved = [(rel, url) for rel, url in asked if stamp_now(rel) != url]
        if not all((pair in annotation.abbreviation_pairs()) == known for pair, known in abbrs):
            why = f"abbr:{series}"
        elif moved and (not apply or any(stamp_now(rel) is None for rel, _ in moved)):
            # The parent's first pass leaves a moved stamp to a worker, so it
            # need not read the page: an app.js edit moves every page's, and
            # their files were hashed here and then again by who took them on.
            why = f"asset:{series}"
        elif page_cache.file_hash(at := stored_copy(path)) == digest:
            reused, stale, why = True, False, None
            if at != path and not moved:
                _ARCHIVE.write([path.parent.name])
            if moved:
                # Only a stamp moved: the stored page is the render with the
                # old ?v= values, so the new ones are written into it.
                text = restamp(at, moved, check or at != path)
                if text is None:
                    return None, key, f"asset:{series}"
                if at != path:
                    path.parent.mkdir(exist_ok=True)
                    path.write_bytes(text.encode("utf-8"))
                digest = page_cache.text_hash(text)
                asked = tuple((rel, _asset(rel)) for rel, _ in asked)
                reused, stale, why = False, True, f"asset:{series}"
            if lex != indicator_lexicon_hash():  # the lexicon moved, not the page
                found = indicator_found(cands)
                lex = indicator_lexicon_hash()
            hit = (asked, digest, blocks, cands, lex, found, file_facts, abbrs, *made)
            return ((path, stale, blocks, found, showcase.with_meta(file_facts, row),
                     (key, hit, reused, why)), key, why or "")
        else:
            why = f"file:{series}"
    return None, key, why


def reuse_verdict(i):
    """reuse_page(i) as a worker sends it back: (the stored entry's key, its
    indicators if the lexicon moved, else None) when page i can be reused, else
    None. A key is 64 characters; the result it stands for carries the page's
    clue blocks and candidates."""
    reused, key, _ = reuse_page(i, apply=False)
    if not reused:
        return None
    return key, None if _PAGES[5][key][4] == indicator_lexicon_hash() else reused[3]


def rematched(key):
    """The stored entry's candidates matched against a lexicon that moved since
    the entry was made, None when it did not."""
    entry = _PAGES[5][key]
    return None if entry[4] == indicator_lexicon_hash() else indicator_found(entry[3])


#: {store key: rematched() of it}, once match_ahead() has run: what carry_stale() then need not match itself.
_MATCHED = {}


def match_ahead(stored):
    """Every stored entry matched against today's lexicon, into _MATCHED. No index is asked, so a build that waits
    for one does it meanwhile: 100,000 pages took 12 s after the wait (run 51145360832)."""
    keys = [key for key, entry in stored.items() if entry[4] != indicator_lexicon_hash()]
    if not keys:
        return
    indicator_found([])  # the lexicon, read once, before the fork
    _clue_matches.cache_clear()
    global _TO_MATCH
    _TO_MATCH = stored
    _MATCHED.update(zip(keys, parallel.pmap(_matched_key, keys, chunksize=256)))


#: The store match_ahead()'s workers read, there before the fork.
_TO_MATCH = None


def _matched_key(key):
    """indicator_found() of the entry's candidates. What a clue's indicators match does not hang on the clue, and
    most clues share theirs with others ("about", a container), so it is asked once of each set of them."""
    found = {}
    for ours, depth, day, pid, eid, inds in _TO_MATCH[key][3]:
        for at, exact in _clue_matches(tuple((i.get("text"), i.get("for")) for i in inds)):
            rank = (ours, exact, depth, day)
            if at not in found or found[at][0] < rank:
                found[at] = (rank, pid, eid)
    return found


@functools.cache
def _clue_matches(indicators):
    """((type, key), exact) of each key that a clue with these (text, for) indicators matches."""
    alone = [(0, 0, 0, 0, 0, [{"text": text, "for": what} for text, what in indicators])]
    return tuple((at, rank[1]) for at, (rank, _, _) in indicator_found(alone).items())


def reused_from_store(i, key, again):
    """reuse_page(i)'s result for page i, rebuilt in the parent from the
    stored entry under `key`, which reuse_page has already passed: the same
    tuple reuse_page returns, made from the same entry. `again` is
    rematched(key), made by a worker: in the parent, one page at a time,
    100,000 of them took 24 s of a 96 s build (run 50918759428)."""
    solved, _, meta, _, _, stored = _PAGES
    pid = solved[i][1]["id"]
    asked, digest, blocks, cands, lex, found, file_facts, abbrs, *made = hit = stored[key]
    if again is not None:  # the lexicon moved, not the page
        found = again
        hit = (asked, digest, blocks, cands, indicator_lexicon_hash(), found, file_facts, abbrs, *made)
    return (puzzle_paths.PUZZLE_DIR / pid / "index.html", False, blocks, found,
            showcase.with_meta(file_facts, meta.get(pid)), (key, hit, True, None))


def none_current(stored):
    """Whether every stored entry asked for an asset whose stamp has moved since: then reuse_page() passes no
    page in the first pass, and asking the ~104,000 one by one was 21-35 s of finding that out (runs
    50928779728, 50930011675). The first current entry ends the look.

    CI's cards are cut to their headers (card_heads.cut, all of og/ at once), and those bytes are the same for
    every card, so the first one's stamp is every card's: reading each was 35 s (run 50931040803)."""
    moved, head = collections.Counter(), None

    def is_old(rel, url):
        nonlocal head
        if not rel.startswith("og/"):
            return stamp_now(rel) != url
        if not head and not (ROOT / rel).exists():
            return True     # the store is newer than the restored cards: page_key() misses for this page too
        if head is None:
            cut = (ROOT / rel).stat().st_size == card_heads.HEAD
            head = _asset(rel).rpartition("?v=")[2] if cut else ""
        return url.rpartition("?v=")[2] != head if head else _asset(rel) != url

    for entry in stored.values():
        old = [rel for rel, url in entry[0] if is_old(rel, url)]
        if not old:
            return False
        moved.update(old)
    if moved:
        print("page cache: no stored page is current; moved: " + ", ".join(
            f"{rel} {n}" for rel, n in moved.most_common(6)), file=sys.stderr)
    return True


def reuse_first(n, none_can=False):
    """[(index, result)] for the pages of 0..n-1 that reuse_page() can reuse,
    and the indexes it cannot. `none_can`: the store is another code's
    (page_cache.by_other_code) or none of it is current (none_current), so no page is asked.

    A warm cache reuses nearly every page, and in puzzle_page_job that costs
    more in the pipe than in the check: each result carries the page's clue
    blocks and candidates back from a worker (a shard's reuse of 10.7k pages
    took 10s on four cores, run 39236355785). Checked serially in the parent
    instead, the ~61k pages took 52s of a 92s step (run 43325878825): a key
    hashes the puzzle file and the check hashes the page on disk. So the
    checks run across the cores and each worker sends back only the key it
    passed, and the few indicators it had to match again (reuse_verdict);
    the parent rebuilds those results from the store
    it already holds, and only the pages that fail go on to render. The same
    checks decide, so the same files come out."""
    if n:
        reuse_verdict(0)  # the lazy tables (assets, abbreviations), once, before the fork
    if none_can:
        return {}, list(range(n))
    got, missed = {}, []
    for i, verdict in enumerate(parallel.pmap(reuse_verdict, range(n), chunksize=256)):
        if verdict is None:
            missed.append(i)
        else:
            got[i] = reused_from_store(i, *verdict)
    return got, missed


def page_digest(pid):
    """The hash of a puzzle's page on disk, None when there is none: what
    a stored entry's digest says the page it describes is."""
    return page_cache.file_hash(puzzle_paths.PUZZLE_DIR / pid / "index.html")


def budget_split(missed, ids, adoptable, first, limit, rendered_at=None):
    """(render, carry): which of the pages `missed` (indexes of the solved list,
    newest first) a bounded build renders, and which it carries as they are.

    A page with no stored page on disk to carry (`adoptable`: {index: stored
    key}) is rendered whatever the limit: it is new, or the store is cold. A
    page whose id is in `first` (the puzzles the smoke test owes a first check)
    is rendered too, so an edited puzzle is never carried. Of the rest the
    newest are rendered until `limit` pages are, and the others carried: the
    nightly renders them all (nightly-smoke.yml).

    `rendered_at` ({index: when its stored page was rendered}, a live build's): half of what the limit leaves goes to
    the pages rendered longest ago. With the newest alone, code pushed before the last change had reached every page
    would begin at the newest again each time, and the oldest puzzles' pages would never be rendered."""
    render = [i for i in missed if i not in adoptable or ids[i] in first]
    chosen = set(render)
    if rendered_at is not None and len(chosen) < limit:
        longest = sorted((i for i in missed if i not in chosen), key=lambda i: rendered_at[i])
        chosen.update(longest[:(limit - len(chosen)) // 2])
    for i in missed:
        if len(chosen) >= limit:
            break
        chosen.add(i)
    return sorted(chosen), [i for i in missed if i not in chosen]


#: The ids of the puzzle pages a bounded build carried from last build's
#: render, one a line, for tests/test_og_tags.js: those pages were made by older
#: code, so a rule that moved with the code is checked on them by the nightly.
CARRIED_FILE = ROOT / ".pages-carried.txt"


def carry_stale(missed, limit, first, on_disk):
    """(results, still_missed): a bounded build's carried pages, as the stored
    entry that wrote each file on disk describes it, and the indexes to render.
    `on_disk`: page_digest() of each page of the list. Writes CARRIED_FILE."""
    solved, _, _, _, _, stored = _PAGES
    by_digest = {entry[1]: key for key, entry in stored.items()}
    adoptable = {}
    for i in missed:
        if on_disk[i] in by_digest:
            adoptable[i] = by_digest[on_disk[i]]
    ids = [stub["id"] for _, stub in solved]
    render, carry = budget_split(missed, ids, adoptable, first, limit)
    CARRIED_FILE.write_text("".join(f"{ids[i]}\n" for i in carry), encoding="utf-8")
    print(f"page cache: carrying {len(carry)} of {len(missed)} page(s) the code moved "
          f"(limit {limit}); the nightly renders them", file=sys.stderr)
    indicator_found([])  # the lexicon, read once, before the fork
    late = [i for i in carry if adoptable[i] not in _MATCHED
            and stored[adoptable[i]][4] != indicator_lexicon_hash()]
    _MATCHED.update(zip((adoptable[i] for i in late),
                        parallel.pmap(rematched, [adoptable[i] for i in late], chunksize=256)))
    again = [_MATCHED.get(adoptable[i]) for i in carry]
    return {i: reused_from_store(i, adoptable[i], found) for i, found in zip(carry, again)}, render


#: ({page digest: store key}, the fingerprint the store was saved under), for carry_live()'s workers: there before the fork.
_LIVE = None


def carry_verdict(i):
    """(stored key, own key) when a live build may leave page i as an older code rendered it, else None: its file is
    the one the store describes, nothing of its own moved (own_key), the abbreviations it glosses are answered as they
    were, and every asset it links is still there."""
    stored = _PAGES[5]
    by_digest, old_fp = _LIVE
    key = by_digest.get(page_digest(_PAGES[0][i][1]["id"]))
    if key is None:
        return None
    entry = stored[key]
    own = own_key(i)
    if len(entry) > 8:
        same = entry[8] == own
    else:
        # Stored before pages had an own key. Its key was made of its own inputs under the fingerprint in the store's
        # name: made again of today's, it is the same only when none of them moved.
        same = page_cache.VERSION == page_cache.LAST_WITHOUT_OWN_KEYS and old_fp and page_key(i, old_fp) == key
    if not same or any((pair in annotation.abbreviation_pairs()) != known for pair, known in entry[7]) \
            or any(stamp_now(rel) is None for rel, _ in entry[0]):
        return None
    return key, own


def carry_page(job):
    """(asked, digest, rematched()) of a page a live build carries, its stamps rewritten to the assets' of today where
    they moved: the old page then loads the current site.css and site.js. None when one cannot be (it is rendered)."""
    i, key = job
    asked, digest = _PAGES[5][key][:2]
    moved = [(rel, url) for rel, url in asked if stamp_now(rel) != url]
    if moved:
        text = restamp(puzzle_paths.PUZZLE_DIR / _PAGES[0][i][1]["id"] / "index.html", moved, _PAGES[3])
        if text is None:
            return None
        asked, digest = tuple((rel, stamp_now(rel)) for rel, _ in asked), page_cache.text_hash(text)
    return asked, digest, rematched(key)


def carry_live(missed, limit):
    """(results, still_missed) of the deploy's bounded build: of the pages `missed`, those carry_verdict() passes may
    stay as an older code rendered them, and budget_split() says which do. A carried page's entry keeps its key, so the
    next deploy misses it again, and renders the next `limit` of them."""
    global _LIVE
    solved, _, meta, _, _, stored = _PAGES
    if len(missed) <= limit or not stored:
        return {}, missed
    _LIVE = {entry[1]: key for key, entry in stored.items()}, page_cache.matched_fingerprint()
    carry_verdict(missed[0])  # the lazy tables, once, before the fork
    indicator_found([])
    may = {i: v for i, v in zip(missed, parallel.pmap(carry_verdict, missed, chunksize=256)) if v}
    when = {i: stored[key][9] if len(stored[key]) > 9 else 0 for i, (key, _) in may.items()}
    render, carry = budget_split(missed, [stub["id"] for _, stub in solved], may, (), limit, when)
    results = {}
    for i, now in zip(carry, parallel.pmap(carry_page, [(i, may[i][0]) for i in carry], chunksize=256)):
        if now is None:
            render.append(i)
            continue
        key, own = may[i]
        asked, digest, again = now
        was, _, blocks, cands, lex, found, file_facts, abbrs, *_ = stored[key]
        if again is not None:  # the lexicon moved, not the page
            lex, found = indicator_lexicon_hash(), again
        entry = (asked, digest, blocks, cands, lex, found, file_facts, abbrs, own, when[i])
        stub, moved = solved[i][1], asked != was
        results[i] = (puzzle_paths.PUZZLE_DIR / stub["id"] / "index.html", moved, blocks, found,
                      showcase.with_meta(file_facts, meta.get(stub["id"])),
                      (key, entry, not moved, f"asset:{stub.get('series')}" if moved else None))
    print(f"page cache: {len(missed)} page(s) are an older code's: {len(render)} rendered now, {len(missed) - len(may)} "
          f"of them because they must be, and {len(results)} carried to the next deploys (limit {limit})", file=sys.stderr)
    return results, sorted(render)


#: Where each render worker leaves its running totals (set by render_timed() before the fork; None
#: elsewhere, and nothing is recorded): one json file a worker, read back by the parent.
_TIMES_DIR = None
#: This worker's {phase: [wall s, cpu s]}, its job count and when its first job began.
_TIMES = {"phases": {}, "jobs": 0, "began": None}


def _lap(name, last):
    """Charge the time since `last` ((wall, cpu) of the previous lap) to phase `name`; the new mark."""
    now = (time.perf_counter(), time.process_time())
    t = _TIMES["phases"].setdefault(name, [0.0, 0.0])
    t[0] += now[0] - last[0]
    t[1] += now[1] - last[1]
    return now


def _save_times(every=16):
    """Every `every` jobs, this worker's totals and what the kernel counted for it, to its file."""
    _TIMES["jobs"] += 1
    if not _TIMES_DIR or _TIMES["jobs"] % every:
        return
    import resource
    ru = resource.getrusage(resource.RUSAGE_SELF)
    out = {"phases": _TIMES["phases"], "jobs": _TIMES["jobs"], "wall": time.perf_counter() - _TIMES["began"],
           "cpu": ru.ru_utime + ru.ru_stime, "maxrss_mb": ru.ru_maxrss / 1024, "majflt": ru.ru_majflt,
           "minflt": ru.ru_minflt, "nvcsw": ru.ru_nvcsw, "nivcsw": ru.ru_nivcsw, "load": os.getloadavg()[0]}
    tmp = Path(_TIMES_DIR) / f"{os.getpid()}.tmp"
    tmp.write_text(json.dumps(out), encoding="utf-8")
    os.replace(tmp, Path(_TIMES_DIR) / f"{os.getpid()}.json")


def render_timed(missed):
    """parallel.pmap(puzzle_page_job, missed), and on stderr what the workers spent: seconds of
    wall and CPU by phase summed over the workers, their own wall against CPU, peak resident
    size, major page faults, context switches, and the load average before and after."""
    global _TIMES_DIR
    import shutil
    import tempfile
    _TIMES_DIR = tempfile.mkdtemp(prefix="page-times-")
    load0, began = os.getloadavg()[0], time.monotonic()
    try:
        out = parallel.pmap(puzzle_page_job, missed)
        mine = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(Path(_TIMES_DIR).glob("*.json"))]
    finally:
        shutil.rmtree(_TIMES_DIR, ignore_errors=True)
        _TIMES_DIR = None
    if mine:
        phases = collections.defaultdict(lambda: [0.0, 0.0])
        for w in mine:
            for name, (wall, cpu) in w["phases"].items():
                phases[name][0] += wall
                phases[name][1] += cpu
        print(f"build_seo_pages: render workers: {len(mine)} workers, {sum(w['jobs'] for w in mine)} of "
              f"{len(missed)} jobs counted, in {time.monotonic() - began:.0f}s; by phase (wall/cpu seconds, "
              "summed): " + ", ".join(f"{k} {v[0]:.0f}/{v[1]:.0f}" for k, v in phases.items()), file=sys.stderr)
        print("build_seo_pages: render workers: " + "; ".join(
            f"wall {w['wall']:.0f}s cpu {w['cpu']:.0f}s maxrss {w['maxrss_mb']:.0f}MB majflt {w['majflt']} "
            f"minflt {w['minflt']} vcsw {w['nvcsw']} ivcsw {w['nivcsw']}" for w in mine), file=sys.stderr)
        print(f"build_seo_pages: render load average {load0:.1f} before, {os.getloadavg()[0]:.1f} after, "
              f"{os.cpu_count()} cpus", file=sys.stderr)
    return out


def puzzle_page_job(i):
    """Render, check and write puzzle page i of the solved list, in a worker,
    or reuse last build's (tools/page_cache.py).

    Returns (path, stale, blocks, found, facts, stored): whether the file on
    disk differed, this page's own clue_blocks() and clue_indicators()
    candidates, which outputs() merges in page order into exactly what one
    serial pass builds, what /showcase/ needs to know about the puzzle, and
    (key, entry, reused) for the store, or None with the store off.
    The text stays in the worker, so no page crosses a pipe.
    """
    solved, neighbours, meta, check, fp, stored = _PAGES
    path = puzzle_paths.PUZZLE_DIR / solved[i][1]["id"] / "index.html"
    mark = (time.perf_counter(), time.process_time())
    if _TIMES["began"] is None:
        _TIMES["began"] = mark[0]
    reused, key, why = reuse_page(i)
    mark = _lap("reuse-check", mark)
    if reused:
        _save_times()
        return reused
    puz, text, blocks, found, file_facts, entry, mark = render_page(i, mark)
    assert path == puzzle_paths.PUZZLE_DIR / puz["id"] / "index.html"
    row = meta.get(solved[i][1]["id"])
    result = (path, write_output(path, text, check), blocks, found,
              showcase.with_meta(file_facts, row),
              (key, (*entry, own_key(i), int(time.time())), False, why) if key else None)
    _lap("write", mark)
    _save_times()
    return result


def render_page(i, mark):
    """Everything that decides puzzle page i's text and its stored entry, apart from reuse, timing
    and the write (puzzle_page_job). tools/page_cache.py fingerprints this, not the job: an edit
    here re-renders every page, an edit to the job's timing or reuse does not.

    Returns (puzzle, text, blocks, found, file facts, entry, lap mark); `mark` is the lap clock."""
    solved, neighbours, meta = _PAGES[:3]
    row = meta.get(solved[i][1]["id"])
    # The list is newest-first, so "next" is the older neighbour.
    prev_p, next_p = neighbours[i]
    page_html._ASKED = set()
    annotation.ABBR_ASKED = set()  # view() glosses leaves as the file is read
    try:
        puz = with_blog_facts(read_puzzle_view(solved[i][0]))
        mark = _lap("read-and-view", mark)
        page = puzzle_page(puz, row, prev_p, next_p)
        asked = tuple((rel, _asset(rel)) for rel in sorted(page_html._ASKED))
        abbrs = tuple((pair, pair in annotation.abbreviation_pairs())
                      for pair in sorted(annotation.ABBR_ASKED))
        mark = _lap("page", mark)
    finally:
        page_html._ASKED = None
        annotation.ABBR_ASKED = None
    blocks = {}
    clue_blocks(blocks, puz, page)
    cands = indicator_candidates(puz, page)
    found = indicator_found(cands)
    mark = _lap("blocks-and-indicators", mark)
    text = omit_end_tags(relative_links(page, PUZZLE_ROOT))
    file_facts = showcase.file_facts(puz)
    entry = (asked, page_cache.text_hash(text), blocks, cands, indicator_lexicon_hash(), found,
             file_facts, abbrs)
    mark = _lap("links-and-hash", mark)
    return puz, text, blocks, found, file_facts, entry, mark
