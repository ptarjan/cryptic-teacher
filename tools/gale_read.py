"""What the readers of saved Gale pages share (gale_jumbo_read, gale_mephisto_read, gale_tls_read; gale_listener where its
pages are the Times'): one copy, so a fix reaches every reader. What differs by paper (its citation's words, how its lists
and grid are cut, what each fix stamp re-dues) stays in the paper's own module and comes here as an argument.
"""
import contextlib
import datetime
import json
import re
import signal
import sys
from pathlib import Path
import archive_org_listener as al
import file_archive_org_puzzles as fa
import downloads
import gale_inbox as gi
import puzzle_write
import scan_queue


# ------------------------------------------------------------ the citation

def cited(cite, pattern):
    """(title, date) of the Gale citation `cite` ('"Answers." Times, 15 Nov. 2014, p. 152'), or None when it is not of the
    paper `pattern` names (groups: title, day, month, year)."""
    m = pattern.search(re.sub(r"\s+", " ", cite or ""))
    if not m:
        return None
    return m.group(1).strip(), datetime.date(int(m.group(4)), gi.MONTHS[m.group(3)[:3].lower()], int(m.group(2)))


def figure(text, numbers):
    """The number `text` spells ("1,033"), or None when the paper printed none such (`numbers`, a range)."""
    n = int(re.sub(r"\D", "", text or "") or 0)
    return n if n in numbers else None


def cite_of(cite, pattern, numbered, number=int):
    """(number or None, date) a page's citation gives, or None: `numbered` finds the number in its title, `number` reads it."""
    got = cited(cite, pattern)
    if got is None:
        return None
    n = numbered.search(got[0])
    return (number(n.group(1)) if n else None), got[1]


# ------------------------------------------------------------ the saved pages and the ledger

def page_files(saved):
    """The PDFs saved in the folder `saved`, by name; [] when it is not there."""
    d = Path(saved)
    return sorted(p for p in d.iterdir() if p.suffix.lower() == ".pdf" and p.is_file()
                  and not p.name.startswith(".")) if d.is_dir() else []


def load_rows(path, key="file"):
    """{row[key]: its last row} of the ledger at `path` (scan_queue.ledger_rows)."""
    return scan_queue.ledger_rows(Path(path), key)


def append_row(path, row):
    """Add `row` to the ledger at `path`, under its lock and the VLM rule (scan_queue.append): a read that lost the VLM it
    wanted leaves no row, so the page stays due."""
    scan_queue.append(Path(path), [row])


# ------------------------------------------------------------ which row stands, and why a page is read again

#: A page whose read crashed this many times is left as refused (a page that always raises).
CRASH_LIMIT = 3
#: CRASH_FIX 1: a crash row is a statement about the code that crashed. gale_listener.tesseract_safe (a tesseract killed
#: by a signal, e.g. -8 SIGFPE on a thin sliver, is retried at other psm/bands) landed after pages hit CRASH_LIMIT, so a
#: failed row without this stamp is due again (standing) with a fresh CRASH_LIMIT of attempts (only rows stamped at
#: the current CRASH_FIX count). Bump it when a crash is fixed. 2: gale_listener.read_words_safe (the READERS loop and
#: read_box read through ocr_clues.read_words, a path tesseract_safe never covered: pages re-crashed at CRASH_FIX 1).
#: 3: gale_tls_read.row_of_columns breaks a set of columns wider than tesseract's 32767 px into rows ("Image too large: (34008, 896)").
#: 4: gale_listener.tesseract_safe and read_words_safe read a picture over that width in parts, whichever code built it.
#: 5: gale_listener.times_read refuses a page no block was cut on ("list index out of range").
#: 6: gale_listener reads its kept words again where a power cut left the file empty ("Expecting value").
#: 7: archive_org_listener.lay takes a linked clue whose second number was not read ("min() iterable argument is empty").
CRASH_FIX = 7


#: A read the VLM's outage cut short is a deferral, never a crash: the page stays due, uncounted (rows written before
#: the readers re-raised it read "crashed: Down: ...").
DOWN_ROW = "crashed: Down:"


def down_row(row):
    return bool(row) and str(row.get("failed") or "").startswith(DOWN_ROW)


def crash_attempts(row):
    """The crashed attempts of `row` made at the current CRASH_FIX (older code's crashes and a VLM outage's row count
    for nothing)."""
    if down_row(row):
        return 0
    return (row or {}).get("attempts", 0) if (row or {}).get("crashFix") == CRASH_FIX else 0


def standing(row, version):
    """Whether a ledger row is a verdict of the reading at `version`: not a VLM outage's, nor a crash with attempts left
    or of an older CRASH_FIX. What a fix stamp re-dues of these is each paper's read_done."""
    return bool(row) and not down_row(row) and row.get("version") == version and not (
        row.get("failed") and (row.get("attempts", 1) < CRASH_LIMIT or row.get("crashFix") != CRASH_FIX))


#: UNREADABLE_FIX 1: a page with a clue read on every light, one of them (ocr_clues.suspect, ocr_clues' faults) text no
#: write may hold, was refused whole. That clue is filed missing and the rest files (unreadable_blanked), as the edition
#: filer files a clue the write gate refuses (scan_queue.file_puzzle `blank_flawed`); the doubtful text is never filed.
UNREADABLE_FIX = 1
UNREADABLE_REASON = "left unfiled for a doubtful clue before its fix"


#: GATE_FIX 1: a page was called whole on its clues' own words (fa.complete), and the write gate, which also sees them side
#: by side (a clue on two lights, one that runs into its neighbour's, a stray mark), refused it: a "whole" row is done for
#: good, so nothing read it again (48 pages on 12-26). Each reader now asks the gate itself of the clues it laid
#: (gate_checked), before its rereads of single lights and after them. A row refused so before the fix is read once more.
GATE_FIX = 1
#: What a light the gate names is blank for: gale_jumbo_read.lost_filled reads such a clue again in its own lines.
GATE_WHY = "refused at the write gate: "
#: The most lights a page may be filed without on the gate's word: more is a page laid wrong, not a clue or two.
GATED_MOST = 3


def gate_due(row):
    """Whether a ledger row is a page whose clues (not its date, nor a copy of a held puzzle) the write gate refused before
    GATE_FIX, or one filed without the clues the gate refused (its `gated` lights) and not read again since (gapsRead)."""
    if not row or row.get("failed"):
        return False
    if row.get("wrote"):
        return bool(row.get("gated")) and row.get("gapsRead", 0) < GATE_FIX
    return row.get("gateFix", 0) < GATE_FIX and " SHAPE " in str(row.get("refusedWrite") or "")


def gaps_filled(old, puzzle, unproven=()):
    """{light: clue text} after giving, in place, each light the held puzzle `old` has no clue on the clue of the reading
    `puzzle`, where both are one page: the same grid, and no held clue of which the reading prints another altogether.
    A held clue is never touched, nor a light given a clue of no line of the lists (`unproven`)."""
    def by_light(p):
        return {(e.get("number"), e.get("direction")): e for e in p.get("entries") or ()}

    def words(e):
        return al.clue_letters((e.get("clue") or {}).get("text"))
    now = by_light(puzzle)
    if {k: e.get("length") for k, e in by_light(old).items()} != {k: e.get("length") for k, e in now.items()}:
        return {}
    if any(words(e) and words(now[k]) and fa.ocr_clues.similar(words(e), words(now[k])) < al.CORROBORATE for k, e in by_light(old).items()):
        return {}
    out = {}
    for k, e in by_light(old).items():
        lid, clue = f"{k[0]}-{k[1]}", now[k].get("clue") or {}
        if words(e) or not words(now[k]) or lid in unproven \
                or fa.ocr_clues.unfit(clue["text"], clue.get("enumeration"), e.get("length"), clue.get("asPrinted") or ()):
            continue
        e["clue"], out[lid] = clue, clue["text"]
    return out


def gate_checked(laid, blank, lengths, build, tool, lays, keep=()):
    """(laid, blank, {light: why}) with no clue the write gate refuses (scan_queue.gate_flaws, asked of `build(laid)`). A
    refused light takes the clue readers of two engines agree on (archive_org_listener.agreed_clue of `lays()`, their own lists)
    when that is another text and the gate passes it beside the other clues as they were laid; else it is blank, for the
    rereads, and named in the third value. A light of `keep` (read off the print by eye) is left as it is."""
    flaws, _ = scan_queue.gate_flaws(build(laid), tool)
    flaws = {lid: why for lid, why in flaws.items() if lid in lengths and lid not in keep and (laid.get(lid) or ("",))[0]}
    if not flaws:
        return laid, blank, {}
    laid, blank, readers = dict(laid), dict(blank), lays()
    again = {}
    for lid in flaws:
        got = None if laid[lid][2] else al.agreed_clue(lid, readers, lengths[lid], apart=True)
        if got and al.clue_letters(got[0]) != al.clue_letters(laid[lid][0]):
            again[lid] = (*got, None)
    if again:
        still, _ = scan_queue.gate_flaws(build({**laid, **again}), tool)
        again = {lid: clue for lid, clue in again.items() if lid not in still}
        laid.update(again)
    out = {lid: why for lid, why in flaws.items() if lid not in again}
    for lid, why in out.items():
        # a clue that is another light's was laid for a line of its own no reader numbered: that line is looked for
        blank[lid] = "no reading laid a clue on it" if why.startswith("the same clue as") else GATE_WHY + why
        laid[lid] = ("", None, laid[lid][2])
    return laid, blank, out


def gate_noted(verdict, blank, *named):
    """Note on `verdict` ("gated") the lights gate_checked blanked (`named`: its third values) that no reread filled."""
    if left := {lid: why[:80] for flaws in named for lid, why in flaws.items() if lid in blank}:
        verdict["gated"] = left


def unreadable_blanked(puzzle, gated=()):
    """(`puzzle` with each clue fa.complete refuses filed missing, those lights) when those clues are all that keeps
    it from whole: every light has text but the few of `gated` (gate_noted), and the rest is complete and holds no clue
    twice. Else (None, [])."""
    def lid(e):
        return f"{e.get('number')}-{e.get('direction')}"
    def words(e):
        return ((e.get("clue") or {}).get("text") or "").strip()
    entries = puzzle["entries"]
    if len(gated) > GATED_MOST or not all(words(e) or lid(e) in gated for e in entries):
        return None, []
    bad = set(gated) | {lid(e) for e in entries
           if fa.suspect(words(e), printed=(e.get("clue") or {}).get("asPrinted") or ())} | set(fa.faults(puzzle))
    if not bad or len(bad) >= len(entries):
        return None, []
    import source_rows
    out = source_rows.blank_lights(puzzle, bad)
    rest = {**out, "entries": [e for e in out["entries"] if lid(e) not in bad]}
    if fa.faults(out) or not fa.complete(rest) or fa.read_twice(out):
        return None, []
    return out, sorted(bad)


def file_unreadable(puzzle, verdict, tool, target):
    """File `puzzle` (a reading not whole) at `target` with its doubtful clues missing (unreadable_blanked), the lights
    noted on `verdict` as `unreadable`. A file already there is only given the clues it lacks (gaps_filled)."""
    from puzzle_write import write_puzzle_file
    blanked, lights = unreadable_blanked(puzzle, set(verdict.get("gated") or ()))
    if not lights:
        return
    verdict["unreadable"] = lights
    if target.exists():
        file_held(blanked, verdict, tool, target)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    scan_queue.file_puzzle(write_puzzle_file, tool, target, blanked, verdict, blank_flawed=True)


def unreadable_due(row):
    """Whether a ledger row is a page left unfiled with no blank light and a clue no write may hold (its `unfit` or
    `unwhole`), read before UNREADABLE_FIX."""
    return bool(row) and row.get("unreadableFix", 0) < UNREADABLE_FIX and not row.get("whole") \
        and not row.get("wrote") and not row.get("refused") and not row.get("failed") and not row.get("blank") \
        and bool(row.get("unfit") or (row.get("unwhole") or {}).get("suspects") or (row.get("unwhole") or {}).get("faults"))


NEVER_READ = "never read (Gale fetch)"
#: The reason a page read at its reader's VERSION is planned under when a fix's stamp re-dues it: the Listener pool's
#: fix-reread reason (gale_listener.SHORT). Under NEVER_READ such pages fell under edition_queue.LOW_YIELD, which starts none
#: while the VLM has a backlog: 11-28 17:18 to 11-29 12:40 local no Mephisto page started, so no stamped fix was ever read again.
STAMP_REREAD = "refused clues-short before its fix"


def due_reason(row, version):
    """Why a page not done is read: NEVER_READ for one with no ledger row, an older version's or a crash's (the whole page
    unread at present code); STAMP_REREAD for one read at `version` that a fix stamp (CRASH_FIX, GATE_FIX too) re-dues."""
    if not row or row.get("version") != version:
        return NEVER_READ
    if unreadable_due(row):
        return UNREADABLE_REASON
    if not row.get("failed") or row.get("crashFix") != CRASH_FIX or down_row(row):
        return STAMP_REREAD
    return NEVER_READ


#: The reasons a filed puzzle leaves nothing to read for (filed_whole). A reread asked for by name keeps its place.
FILED_ENDS = (NEVER_READ, STAMP_REREAD, UNREADABLE_REASON)
_HELD = {}


def held_whole(path):
    """The date of the puzzle filed at `path` when every light of it has its clue text, else None (kept by file time)."""
    try:
        at = path.stat().st_mtime_ns
    except OSError:
        return None
    if _HELD.get(path, (None,))[0] != at:
        puzzle = json.loads(path.read_text())
        whole = all(((e.get("clue") or {}).get("text") or "").strip() for e in puzzle["entries"])
        docs = downloads.GALE_DOC_ID.findall((puzzle.get("source") or {}).get("url") or "")
        _HELD[path] = (at, puzzle.get("date") if whole else None, docs)
    return _HELD[path][1]


def filed_whole(series, ledger):
    """{page file name} of the pages in `ledger` whose number and date, as last read, are those of a puzzle filed with a clue
    on every light, and of the pages such puzzles were filed from (source.url): a page may be misnumbered as read (12-31: 57
    Mephistos, most one low) or only ever have crashed. A read gives a held puzzle only the clues it lacks (file_held), so theirs can give nothing: 12-30, after
    the typed pages were filed, 2,900 of the 3,450 Mephisto, Jumbo and TLS pages due were such, at 5 to 25 minutes each.
    The last row with a number is asked, since a crash's row has none."""
    import puzzle_paths
    from fetch_puzzle import puzzle_path
    seen = {}
    try:
        lines = Path(ledger).read_text().splitlines()
    except OSError:
        return set()
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if row.get("file") and row.get("number") and row.get("date"):
            seen[row["file"]] = (row["number"], row["date"])
    # Listed only once a ledger is there to plan from: the listing walks the whole corpus.
    linked = {doc for path in puzzle_paths.puzzle_files(series) if held_whole(path) for doc in _HELD[path][2]}
    return {name for name, (n, day) in seen.items() if held_whole(puzzle_path(series, n)) == day} \
        | {f"GALE_{doc}.pdf" for doc in linked}


def plan_pages(prefix, pages, done, reason, filed=()):
    """One unit per saved page of `pages` (paths) not `done(name)`, newest first, each planned under `reason(name)`; a page of
    `filed` (filed_whole) is planned only for a reason that is not of FILED_ENDS."""
    todo = sorted((p for p in pages if not done(p.name)), key=lambda p: p.stat().st_mtime, reverse=True)
    return [{"rel": prefix + p.name, "rank": fa.RANKS[r], "reason": r, "needs": []} for p in todo for r in (reason(p.name),)
            if not (p.name in filed and r in FILED_ENDS)]


# ------------------------------------------------------------ one page's unit

def unit_name(rel, prefix):
    """The page a unit's rel ("jumbo:NAME", or NAME by hand) names."""
    return rel[len(prefix):] if rel.startswith(prefix) else rel


def file_whole(puzzle, verdict, tool, target, mend=None):
    """File the whole `puzzle` at `target`; a held file is mended from it instead (file_held)."""
    from puzzle_write import write_puzzle_file
    if target.exists():
        file_held(puzzle, verdict, tool, target, mend)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    scan_queue.file_puzzle(write_puzzle_file, tool, target, puzzle, verdict)


def file_held(puzzle, verdict, tool, target, mend=None):
    """Mend the held file at `target` from the reading `puzzle`, never written over it: the lights it has no clue on take the
    reading's (gaps_filled), and `mend(old, puzzle, verdict)`, where the paper has one, sets its faulty clues and returns
    the lights changed. The verdict's "corrected" names both."""
    from puzzle_write import write_puzzle_file
    old = json.loads(target.read_text())
    fixed = {**(mend(old, puzzle, verdict) if mend else {}), **gaps_filled(old, puzzle, verdict.get("unproven") or ())}
    if fixed and scan_queue.file_puzzle(write_puzzle_file, tool, target, old, verdict):
        verdict["corrected"] = fixed
    else:
        verdict["skip"] = "already held"


def read_unit(name, before, read, append, version, tool, series, row, mend=None, refuse=None):
    """Read the page `name` (its last ledger row `before`): `read()` gives (verdict, puzzle or None). A whole puzzle is filed
    (file_whole), one short of a doubtful clue only is filed without it (file_unreadable), and `row(verdict)`, the verdict with
    the paper's stamps, goes to `append`. `refuse(puzzle)`, where the paper has one, names {light: why} of the clues that
    keep a reading from being filed: no new file is written from it, a held file takes none of them, and the row is not
    "whole" ("heldBack"). A raise is a crash row, the page due again until CRASH_LIMIT of them; the VLM
    going down is neither (scan_queue.vlm_down): nothing is recorded. Returns "read" or "failed"."""
    from fetch_puzzle import puzzle_path
    try:
        verdict, puzzle = read()
    except Exception as e:  # any raise: the page stays due (standing) until CRASH_LIMIT attempts
        if scan_queue.vlm_down(e):
            raise  # the VLM is down: a deferral, nothing recorded
        attempts = crash_attempts(before) + 1
        verdict = {"file": name, "failed": f"crashed: {type(e).__name__}: {e}", "attempts": attempts}
        print(verdict["failed"], file=sys.stderr)
        append({**verdict, "crashFix": CRASH_FIX, "version": version if attempts >= CRASH_LIMIT else None})
        return "failed"
    if verdict.get("failed"):  # the reader's own word that there is no page to read
        append({**verdict, "crashFix": CRASH_FIX, "version": version})
        return "failed"
    scan_queue.vlm_guard(f"{name} row")  # a read the VLM spooled or lost is deferred before anything is filed
    if puzzle is not None:
        target = puzzle_path(series, verdict["number"])
        if held_back := refuse(puzzle) if refuse else {}:
            verdict["whole"] = False
            verdict["heldBack"] = {lid: why[:200] for lid, why in held_back.items()}
            verdict["unproven"] = sorted({*(verdict.get("unproven") or ()), *held_back})
        if held_back and not target.exists():
            pass  # stays unfiled, and due at the next fix
        elif verdict.get("whole"):
            file_whole(puzzle, verdict, tool, target, mend)
        else:
            file_unreadable(puzzle, verdict, tool, target)
    if (before or {}).get("gated") and before.get("wrote"):
        verdict["gapsRead"] = GATE_FIX  # the one more read of a page filed with gaps (gate_due) is made
    append(row(verdict))
    print(json.dumps(verdict))
    return "read"


# ------------------------------------------------------------ one puzzle's solution unit

#: A solution unit stops itself after this long (the queue kills one at 1,800 s and records nothing).
UNIT_SECONDS = 1200


class UnitTimeout(Exception):
    pass


@contextlib.contextmanager
def deadline(seconds):
    """Raise UnitTimeout in the running code after `seconds` (SIGALRM; no deadline off the main thread)."""
    def fire(signum, frame):
        raise UnitTimeout(f"over {seconds} s")
    try:
        before = signal.signal(signal.SIGALRM, fire)
    except ValueError:  # not the main thread
        yield
        return
    signal.alarm(seconds)
    try:
        yield
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, before)


def write_solved(target, old, new, tool):
    """Write `new` (the held puzzle `old` with answers read) at `target`: None, or why it was refused (a provenance fault
    `old` did not have, or the write gate's word: the file stands as held)."""
    import copy
    import provenance
    from puzzle_write import write_puzzle_file
    before = provenance.check(old)
    try:
        stamped = provenance.stamp(copy.deepcopy(new), (old.get("source") or {}).get("acquiredBy") or tool)
    except ValueError as e:
        return f"provenance: {e}"
    faults = [f for f in provenance.check(stamped) if f not in before]
    if faults:
        return f"provenance: {faults[0]}"
    try:
        write_puzzle_file(target, new, generator=tool)
    except Exception as e:  # the write gate's refusal
        return f"write refused: {type(e).__name__}: {e}"
    return None


def take_solution(verdict, last, todo, solve, target, old, tool, judge=None, note=None):
    """Fill the solved row `verdict` from `solve()` ((finding, the puzzle with its answers or None), over the pages `todo`)
    and write the puzzle at `target`. `last` is the puzzle's row before, `judge(new, finding)` a paper's own refusal of the
    answers (None when they stand), `note` what it adds to every finding. A raise or the deadline is a crash: no verdict,
    so the row has no version and the puzzle stays due, until CRASH_LIMIT attempts. Returns the puzzle written, or None."""
    try:
        with deadline(UNIT_SECONDS):
            found, new = solve()
    except Exception as e:  # any raise (or the deadline): a bad page is a verdict
        found, new = {"tried": todo, "refused": f"crashed: {type(e).__name__}: {e}"}, None
        print(found["refused"], file=sys.stderr)
    found.update(note or {})
    verdict.update(found)
    verdict["tried"] = sorted(set(found.get("tried") or ()) | set(last.get("tried") or ()))
    if new is not None:
        refused = (judge(new, found) if judge else None) or write_solved(target, old, new, tool)
        if refused:
            puzzle_write.ungrade(new["id"])    # a refusal before the write leaves no grade either
            verdict["refused"] = refused
            new = None
        else:
            verdict["wrote"] = True
    if str(verdict.get("refused", "")).startswith("crashed"):
        verdict["attempts"] = (last.get("attempts") or 0) + 1
        if verdict["attempts"] < CRASH_LIMIT:
            verdict.pop("version")
    return new


# ------------------------------------------------------------ the clue columns

def lined_up(xs, step, least):
    """The runs of `least` or more of the positions `xs`, each within `step` of the one before: where clue numbers line up,
    a column's left edge."""
    runs = []
    for x in sorted(xs):
        if runs and x - runs[-1][-1] <= step:
            runs[-1].append(x)
        else:
            runs.append([x])
    return [r for r in runs if len(r) >= least]
