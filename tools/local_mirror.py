"""The queue reading a PC copy of the media share (CT_LOCAL_MIRROR=<ready file>, CT_DOWNLOADS=<the copy>).

Nothing the copy does not hold reads as absent. tools_local/media_copy.py fills it and appends to the ready file
one "<item>/<edition dir>" a line when that edition's folder (and its saved readings) is complete.

  - The queue leaves out a unit whose edition or "needs" are not ready: it waits, never tried.
  - In a unit's process (guard) a miss under the copy raises NotCopied instead: the unit defers with no row, the
    need goes to <ready>.wants, and the copier fetches that file or folder. A missed edition asks for every edition
    of the unit's item within REACH days too, so the unit waits once for them all. It answers in <ready>.got: "file",
    "dir" (exists, not listed), "listed" (every file of the folder is here) or "gone" (not on the share: from
    then on it reads as absent). A read error there is never answered, so its unit keeps waiting.
  - "Gale crosswords" is beside the share's root. Of it the copier fetches only one-page PDFs by name (Mephisto, Jumbo,
    TLS): it appends such a unit's rel ("mephisto:GALE_x.pdf") to the ready file, and the unit runs. It does so only in the
    pass it makes at its start, so such a unit also runs once its page is here (one copied later, when asked for by name,
    is never marked). Any other unit that
    reaches a file not here, or lists a folder there, waits; a folder listing is answered only once <ready>.got says
    "listed" of "!gale-crosswords/<folder>" (TLS/Fetched: every name is here, the uncopied ones as unreadable files).
  - Fetches and the Trove units wait while the copy is in use; so do Listener pages, never marked ready.
  - No new plan is made: the saved one stands, less the reads done since it was made.

laptop_ocr's collect files each answer as such a unit (run): one that waits is left pending.

Unset: every function here is a no-op, run() being its work() alone."""
import builtins
import datetime
import importlib
import io
import json
import os
import re
import sys
import time

#: Seconds between looks at the ready and got files (a change lays the whole queue out again).
EVERY = 60
EDITIONS = "archive_org_editions"
READINGS = "archiveorg-source"
GALE = "!gale-crosswords"
#: Days either side of an edition whose editions of its item a unit on it reads: the numbers the neighbouring issues
#: cite (file_archive_org_puzzles.CITED_NEAR_DAYS, 10) and the issues printing its solutions (HOST_REACH, 11). The
#: copier brings one a round trip in plan order: unasked, no unit got past its first missing neighbour (12-23).
REACH = 11
#: The one-page PDFs' rel prefixes and their folders of "Gale crosswords" (tools_local/media_copy.py PDFS).
PDF_FOLDERS = {"mephisto": "Mephisto", "jumbo": "TimesJumbo", "tls": "TLS"}

_STATE = {"path": None, "at": 0.0, "ready": set(), "got": {}, "wants": {}, "wants_at": 0, "sig": None}
_KEYS = {}
#: The NotCopied this unit process raised, if any (check).
_HIT = [None]


def path():
    return os.environ.get("CT_LOCAL_MIRROR") or None


def _rows(p):
    """The whole lines of `p`, none when it is missing."""
    try:
        with io.open(p, "rb") as f:
            data = f.read()
    except FileNotFoundError:
        return []
    return data[:data.rfind(b"\n") + 1].decode(errors="replace").split("\n")[:-1]


def _size(p):
    try:
        return os.stat(p).st_size
    except FileNotFoundError:
        return 0


def refresh(now=None, force=False):
    p = path()
    now = time.monotonic() if now is None else now
    if _STATE["path"] == p and not force and now - _STATE["at"] < EVERY:
        return
    sig = (p, _size(p), _size(p + ".got"), _size(p + ".wants"))
    _STATE.update(path=p, at=now)
    if sig == _STATE["sig"]:
        return
    got = {}
    for line in _rows(p + ".got"):
        r = _row(line)
        if r is None:
            continue
        got.setdefault(r["need"], set()).add(r["state"])
    _STATE.update(sig=sig, ready=set(_rows(p)), got=got, wants={}, wants_at=0)
    _new_wants()


def _row(line):
    """The JSON object `line` holds, or None: one torn or garbled line is skipped, never a crash of the queue (12-24)."""
    try:
        r = json.loads(line)
    except ValueError:
        return None
    return r if isinstance(r, dict) else None


def _new_wants():
    """Take in the rows appended to <ready>.wants since the last look: a unit that just deferred waits at once, not
    from the next refresh (12-23: one restarted every second meanwhile). version() stays."""
    p = _STATE["path"] + ".wants"
    if _size(p) <= _STATE["wants_at"]:
        return
    with io.open(p, "rb") as f:
        f.seek(_STATE["wants_at"])
        data = f.read()
    end = data.rfind(b"\n") + 1
    for line in data[:end].split(b"\n")[:-1]:
        r = _row(line)
        if r is None:
            continue
        _STATE["wants"].setdefault(r["unit"], set()).add((r["need"], r["op"]))
    _STATE["wants_at"] += end


def version(now=None):
    """Moves when the copy grew; 0 when off."""
    if not path():
        return 0
    refresh(now)
    return _STATE["sig"]


def _key(unit):
    return "|".join((unit.get("kind") or "", unit.get("paper") or "", unit.get("rel") or ""))


def _edition_of(need):
    """"<item>/<edition>" when `need` names an edition folder, else None."""
    parts = need.split("/")
    return "/".join(parts[1:]) if len(parts) == 3 and parts[0] == EDITIONS and "." not in parts[2] else None


def _satisfied(need, op):
    if need.startswith("!"):  # the copier fetches none of these for the asking, but may say one is here
        return bool(_STATE["got"].get(need))
    edition = _edition_of(need)
    if edition:
        return edition in _STATE["ready"]
    got = _STATE["got"].get(need, ())
    if op == "list":
        return "listed" in got or _gone(need)
    return bool(got) or _gone(need)


def _gone(rel):
    parts = rel.split("/")
    return any("gone" in _STATE["got"].get("/".join(parts[:n]), ()) for n in range(1, len(parts) + 1))


def _page_here(rel):
    """Whether `rel` is a one-page PDF's unit whose page is on this PC: a file is renamed into place whole, and an uncopied
    page's placeholder has no "%PDF" to read."""
    kind, _, name = rel.partition(":")
    top = os.environ.get("CT_DOWNLOADS")
    if kind not in PDF_FOLDERS or not name or "/" in name or not top:
        return False
    page = os.path.join(os.path.dirname(os.path.abspath(top)), "Gale crosswords", PDF_FOLDERS[kind], "Fetched", name)
    try:
        with io.open(page, "rb") as f:
            return f.read(4) == b"%PDF"
    except OSError:
        return False


def waits(unit):
    """Whether `unit` must wait for the copy."""
    if not path():
        return False
    refresh()
    _new_wants()
    return _waits(unit)


def _waits(unit):
    if unit.get("kind") == "fetch" or unit.get("paper") == "trove":
        return True
    ready = _STATE["ready"]
    if any(rel not in ready and not _page_here(rel) for rel in (unit["rel"], *(unit.get("needs") or ()))):
        return True
    return not all(_satisfied(*w) for w in _STATE["wants"].get(_key(unit), ()))


def ready_only(units):
    """`units` without those that wait."""
    if not path():
        return units
    refresh()
    _new_wants()
    return [u for u in units if not _waits(u)]


class NotCopied(BaseException):
    """A unit touched something not copied yet. A BaseException: no `except Exception` or `except OSError` between
    here and unit_main may turn it into "that file is not there" and record a verdict. args: (need, op)."""


def _near(rel):
    """The editions ("<item>/<date>") of `rel`'s item dated within REACH days of it and not copied, nearest first."""
    item, _, name = rel.partition("/")
    try:
        day = datetime.date.fromisoformat(name)
    except ValueError:
        return []
    listed, out = {}, []
    for k in sorted(range(-REACH, REACH + 1), key=abs)[1:]:
        other = day + datetime.timedelta(days=k)
        folder = re.sub(r"(?:19|20)\d\d(?=UKEnglish$)", str(other.year), item)
        if folder not in listed:
            try:
                listed[folder] = set(os.listdir(os.path.join(os.environ["CT_DOWNLOADS"], EDITIONS, folder)))
            except FileNotFoundError:
                listed[folder] = set()
        if other.isoformat() in listed[folder] and f"{folder}/{other.isoformat()}" not in _STATE["ready"]:
            out.append(f"{folder}/{other.isoformat()}")
    return out


def want(unit, need, op="read"):
    asked = [(need, op)]
    if _edition_of(need):
        refresh()
        asked += [(f"{EDITIONS}/{rel}", "list") for rel in _near(unit.get("rel") or "") if f"{EDITIONS}/{rel}" != need]
    with io.open(path() + ".wants", "a") as f:
        f.write("".join(json.dumps({"unit": _key(unit), "need": n, "op": o}) + "\n" for n, o in asked))
    _STATE["sig"], _STATE["at"] = None, 0.0


def check():
    """Raise again a NotCopied something swallowed (a bare except, a thread): called before a unit writes."""
    if _HIT[0] is not None:
        raise _HIT[0]


def unmet(unit):
    """The needs `unit` asked for (want) that the copier has not answered yet, sorted."""
    if not path():
        return []
    refresh()
    _new_wants()
    return sorted(n for n, op in _STATE["wants"].get(_key(unit), ()) if not _satisfied(n, op))


def run(unit, work):
    """`work()`, `unit`'s, under guard(): (its result, None), or (None, the need) when it met something not copied yet, the
    need asked for (want). Either way the guard is off again and nothing is held over to the next unit of this process."""
    restore = guard()
    try:
        out = work()
        check()
        return out, None
    except NotCopied as e:
        want(unit, *e.args)
        return None, e.args[0]
    finally:
        _HIT[0] = None
        restore()


def _saved_names():
    p = path() + ".keys"
    if p not in _KEYS:
        _KEYS[p] = set(_rows(p))
    return _KEYS[p]


def _no_reprint(pid):
    """Whether the book reprints' manifest, complete, names no reading of puzzle `pid`: the share holds none, as the
    plan itself takes it (media_manifest.book_reprints)."""
    import media_manifest
    return media_manifest.complete(media_manifest.BOOK_REPRINTS) and pid not in media_manifest.book_reprints()


def _need(rel, op, refused):
    """What must be copied before `op` on `rel` (under the copy's root) can be answered, or None when the answer
    the disk just gave stands."""
    if rel.startswith("!"):
        refresh()
        return None if op == "list" and "listed" in _STATE["got"].get(rel, ()) else rel
    parts = rel.split("/")
    if parts[0] in ("", ".", ".mirror"):
        return None
    refresh()
    if parts[0] == EDITIONS:
        if op == "list" and not refused:
            return None  # every edition of the manifests has its folder or placeholder
        if len(parts) >= 3 and "." not in parts[2]:
            return "/".join(parts[:3]) if refused else None
        if refused or len(parts) > 3 or "." not in parts[-1]:
            return None
    elif parts[0] == READINGS:
        if op == "list":
            return "!the-saved-readings-listed" if len(parts) == 1 else None
        if len(parts) != 2 or parts[1] not in _saved_names():
            return None
    elif parts[0] == "book-reprints" and len(parts) > 1 and _no_reprint(parts[1]):
        return None  # asked of the copier, each read's OCR was thrown away once to hear "gone" (12-23)
    elif op == "list":
        return None if "listed" in _STATE["got"].get(rel, ()) or _gone(rel) else rel
    if _gone(rel) or "listed" in _STATE["got"].get("/".join(parts[:-1]), ()):
        return None
    return rel


def guard(root=None):
    """In a unit's process: raise NotCopied where the copy cannot answer. Returns a function undoing it."""
    if not path():
        return lambda: None
    _HIT[0] = None
    top = os.path.abspath(root or os.environ["CT_DOWNLOADS"])
    gale = os.path.join(os.path.dirname(top), "Gale crosswords")
    undo = []

    def under(p, k):
        if not isinstance(p, (str, bytes, os.PathLike)) or k.get("dir_fd") is not None:
            return None
        s = os.path.abspath(os.fsdecode(p))
        if s == gale or s.startswith(gale + os.sep):
            return GALE + s[len(gale):]
        return s[len(top) + 1:] if s.startswith(top + os.sep) else None

    def judge(p, op, k, refused=False):
        rel = under(p, k)
        need = None if rel is None else _need(rel, op, refused)
        if need is not None:
            _HIT[0] = NotCopied(need, op)
            raise _HIT[0]

    def writes(name, a, k):
        if name == "open_fd":
            return bool((a[0] if a else k.get("flags", 0)) & os.O_CREAT)
        mode = a[0] if a else k.get("mode", "r")
        return name == "open" and any(c in mode for c in "wax")

    def wrap(mod, attr, kind):
        real = getattr(mod, attr)

        def guarded(p=".", *a, **k):
            try:
                out = real(p, *a, **k)
            except PermissionError:
                judge(p, "list" if kind == "list" else "read", k, refused=True)
                raise
            except FileNotFoundError:
                if kind == "list":
                    judge(p, "list", k)
                elif not (kind.startswith("open") and writes(kind, a, k)):
                    judge(p, "read", k)
                raise
            if kind == "list":
                judge(p, "list", k)  # a folder holding only what was asked for so far is not its listing
            return out
        setattr(mod, attr, guarded)
        undo.append((mod, attr, real))
    for mod, attr, kind in ((os, "stat", "stat"), (os, "lstat", "stat"), (os, "listdir", "list"), (os, "scandir", "list"),
                            (os, "open", "open_fd"), (builtins, "open", "open"), (io, "open", "open")):
        wrap(mod, attr, kind)
    cv2 = sys.modules.get("cv2")
    if cv2 is not None:  # it opens files itself and answers None for a missing one
        imread = cv2.imread

        def read_image(p, *a, **k):
            out = imread(p, *a, **k)
            if out is None and under(p, {}) is not None:
                os.stat(p)
            return out
        cv2.imread = read_image
        undo.append((cv2, "imread", imread))

    def restore():
        for mod, attr, real in reversed(undo):
            setattr(mod, attr, real)
    return restore


_READ_AT = {}
#: _read_at's "stood" of a row whose read found a puzzle: whatever its files do since, it is no page never read.
FOUND = True


def _read_at(ledger):
    """({edition: its latest "readAt"}, {edition: what its last row's read stands on}) of `ledger`, only the appended lines
    parsed (a rewritten file read whole). The second holds FOUND for a read that found a puzzle, the "inputs" of one that
    found none, and nothing for a row never read (a scan alone, or its "inputs" taken away to have it read again)."""
    try:
        st = os.stat(ledger)
    except FileNotFoundError:
        return {}, {}
    ino, done, last, stood = _READ_AT.get(ledger, (None, 0, {}, {}))
    if ino != st.st_ino or st.st_size < done:
        done, last, stood = 0, {}, {}
    with io.open(ledger, "rb") as f:
        f.seek(done)
        data = f.read()
    end = data.rfind(b"\n") + 1
    for line in data[:end].split(b"\n"):
        try:
            r = json.loads(line.replace(b"\x00", b""))
            last[r["edition"]] = max(last.get(r["edition"], ""), r.get("readAt") or "")
            if "inputs" in r:
                found = r.get("verdicts") or (r.get("scan") or {}).get("puzzles")
                stood[r["edition"]] = FOUND if found else r["inputs"]
            else:
                stood.pop(r["edition"], None)
        except (ValueError, KeyError, TypeError):
            pass
    _READ_AT[ledger] = (st.st_ino, done + end, last, stood)
    return last, stood


def never_read_stands(unit, stood, top):
    """Whether `unit`, planned "never read", is a page its ledger row shows read (`stood`, _read_at's): its files are the
    ones that read was made with (file_archive_org_puzzles.emptied of a row with no puzzle, on input_hash's hash, which
    media_manifest holds or takes). False: it is still to be read, once, for that read's row moves past the plan."""
    was = stood.get(unit["rel"])
    if was is None or was is FOUND:
        return was is FOUND
    import media_manifest
    d = os.path.join(top, unit["rel"])
    try:
        held = media_manifest.on_media(d) and media_manifest.edition_rows().get(media_manifest.edition_rel(d), {}).get("files")
        return was == (held or media_manifest.edition_files(d))
    except OSError:  # not copied yet: it waits as before
        return False


#: The readers of the one-page Gale PDFs, by the prefix of their units' names.
PDF_READERS = {"mephisto": "gale_mephisto_read", "jumbo": "gale_jumbo_read", "tls": "gale_tls_read"}


def pdf_done(rel, ledgers):
    """Whether `rel` is a one-page Gale PDF whose own reader's ledger row says it is read (its read_done). Those
    readers keep their rows apart from the filed ledgers; `ledgers` holds each one loaded once."""
    kind, sep, name = rel.partition(":")
    if not sep or kind not in PDF_READERS:
        return False
    if kind not in ledgers:
        reader = importlib.import_module(PDF_READERS[kind])
        ledgers[kind] = reader, reader.load_ledger(reader.STORE)
    reader, rows = ledgers[kind]
    row = rows.get(name)
    return bool(row) and bool(reader.read_done(row))


def saved_plan(plan_file, asked_at=None, back=None):
    """(scans, reads, fetches) of the saved plan, without the reads a ledger row shows done since it was made,
    or since the unit's own reread cutoff ("again") where a fix landed later than the plan. A read "annotation asked" has one
    more cutoff, when its page was last asked for (`asked_at`, {(paper, rel): time} of the open requests): without it a
    page read at any time since the plan was made, then asked again, was never queued and nothing said so (1-1: seven
    asked reads at the front of the file). The read asked for is newer than that time, so it drops again. `back`, a list,
    gets the rels only that ask keeps. A page added by hand as
    "never read" and in truth read before the plan was made is dropped too (never_read_stands): no read could close it, its
    unit finding nothing due and writing no row (12-30: 211 Sunday Times pages, up to 26 starts each, one a queue restart).
    Read directly: its key holds the cache's folder, which moved; its units name editions only."""
    try:
        with io.open(plan_file) as f:
            kept = json.load(f)
        scans, reads, fetches = kept["plan"]
    except (FileNotFoundError, ValueError, KeyError):
        raise SystemExit(f"CT_LOCAL_MIRROR: no saved plan at {plan_file}, and none is made against a partial copy")
    since = datetime.datetime.fromtimestamp(kept.get("at") or 0, datetime.timezone.utc).isoformat(timespec="seconds")
    top = os.path.join(os.environ["CT_DOWNLOADS"], EDITIONS)
    rows = {name: _read_at(os.path.join(top, name)) for name in ("filed.jsonl", "filed-gale.jsonl")}
    done, stood = ({name: both[i] for name, both in rows.items()} for i in (0, 1))

    def ledger(u):
        return "filed-gale.jsonl" if u.get("paper") == "gale" else "filed.jsonl"
    def due(u):
        read = done[ledger(u)].get(u["rel"], "")
        if read <= max(since, u.get("again") or ""):
            return True
        if u.get("reason") != "annotation asked" or read > (asked_at or {}).get((u.get("paper"), u["rel"]), ""):
            return False
        if back is not None:
            back.append(u["rel"])
        return True
    left = [u for u in reads
            if due(u)
            and not (u.get("reason") == "never read" and not u.get("again") and never_read_stands(u, stood[ledger(u)], top))]
    # The queue starts over from this plan at each code change (12-25: every ~30 min): 128 finished PDFs were read 4-5 times.
    ledgers = {}
    # A page added to the saved plan by hand never met edition_queue's own filter: one from before cryptics files nothing.
    import cryptic_epoch
    return (cryptic_epoch.without_early(scans),
            cryptic_epoch.without_early(u for u in left if not pdf_done(u["rel"], ledgers)), fetches)
