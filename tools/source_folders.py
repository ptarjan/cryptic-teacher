"""A series whose files the queue's local copy does not hold says so (tools/local_mirror.py).

The queue plans and reads from a PC copy of the media share. A series whose folder is not in the copy yields no
file, so no unit starts and nothing fails: 12-26 the Listener had 2 of its page PDFs there and nothing said so.
lines() compares each series' folder with what its media manifest or page ledger lists and words each one short.
The queue logs the lines when it takes a plan (notes) and keeps them for `corpus_queue.py status` (saved).
It only reads the copy and the manifests: nothing is left out of the plan, and one series that cannot be checked
does not stop the check of the others.
"""
import json
import os
import stat
import time
from pathlib import Path

import downloads
import media_manifest

#: A folder holding less than this share of what is listed for it is short.
FEW = 0.5
#: Seconds between the queue's checks: ~100k stats of the copy's editions, not every plan.
EVERY = 3600
#: Where the last check is kept for `corpus_queue.py status`.
STATE = Path(os.path.expanduser("~/.cache/corpus_queue/source_folders.json"))

_LAST = [None]  # time.monotonic() of the last check


def _listed(manifest, key):
    """How many distinct `key` values manifest `manifest` lists."""
    return len({r[key] for r in media_manifest.each_row(manifest) if r.get(key) is not None})


def _ledger_files(path):
    """How many page files the page ledger at `path` (this PC's own) names."""
    names = set()
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            try:
                names.add(json.loads(line.strip("\x00 \t\r\n"))["file"])
            except (ValueError, KeyError, TypeError):
                pass
    return len(names)


def _held(folders, pattern):
    """How many files matching `pattern` = (start of the name, end of it) `folders` hold. A placeholder does not
    count: a file of mode 0, or a link to the copier's one "not copied" file (tools_local/media_copy.py)."""
    start, end = pattern
    n = 0
    for folder in folders:
        try:
            entries = os.scandir(folder)
        except FileNotFoundError:
            continue
        with entries:
            for e in entries:
                if not (e.name.startswith(start) and e.name.endswith(end)) or e.name.startswith("."):
                    continue
                if e.is_symlink():
                    n += not os.readlink(e.path).endswith(".not-copied")
                elif e.is_file():
                    n += bool(stat.S_IMODE(e.stat().st_mode))
    return n


def folder_line(name, folders, pattern, listed):
    """The line for series `name`, kept in `folders` (the first is its own), or None when it is not short.
    `listed()` is how many files are listed for it; `listed` None: nothing lists it, so only a missing folder says."""
    top = Path(folders[0])
    count, unknown = None, "no manifest lists it, so how many files it should hold is not known"
    if listed is not None:
        try:
            count = listed()
        except (OSError, SystemExit) as e:  # SystemExit: a manifest never built (media_manifest.rows)
            unknown = f"the list of its files did not load ({e})"
    if not top.is_dir():
        size = unknown if count is None else f"{count:,} files are listed for it"
        return f"{name}: the folder {top} is not in the local copy; {size}"
    if count is None:
        return None if listed is None else f"{name}: {unknown}"
    held = _held(folders, pattern)
    if held >= count * FEW:
        return None
    return f"{name}: the local copy holds {held:,} of the {count:,} files listed for it ({top})"


def page_series():
    """[(series, folders, (name start, name end), listed)] of the series whose files are not archive editions. The
    folders are the readers' own, so this list moves with them."""
    import gale_jumbo_read
    import gale_listener
    import gale_mephisto_read
    import gale_tls_read
    pdf, saved = ("", ".pdf"), gale_listener.SAVED
    out = [("Listener pages", (saved, saved / gale_listener.FETCHED, saved / gale_listener.TIMES), pdf,
            lambda: _listed(gale_listener.LEDGER_MANIFEST, "sha")),
           ("Listener readings", (gale_listener.STORE,), ("listener-", ".json"),
            lambda: _listed(gale_listener.READINGS_MANIFEST, "number"))]
    for name, reader in (("Mephisto pages", gale_mephisto_read), ("Times Jumbo pages", gale_jumbo_read),
                         ("TLS pages", gale_tls_read)):
        out.append((name, (reader.SAVED,), pdf, lambda r=reader: _ledger_files(r.STORE / r.LEDGER)))
    out += [("Mephisto solution pages", (gale_mephisto_read.SOLUTIONS,), pdf, None),
            ("Times Jumbo solution pages", (gale_jumbo_read.SOLUTIONS,), pdf, None),
            ("TLS back issues", (gale_tls_read.back_root(),), ("", ""), None)]
    return out


def trove_line(folder=None):
    """The Canberra Times articles (file_trove_puzzles): one folder each, holding meta.json."""
    folder = Path(folder or downloads.TROVE)
    try:
        listed = _listed(media_manifest.TROVE_INPUTS, "article")
    except (OSError, SystemExit) as e:
        return f"Trove articles: the list of its files did not load ({e})"
    held = 0
    if folder.is_dir():
        with os.scandir(folder) as entries:
            held = sum(os.path.isfile(os.path.join(e.path, "meta.json")) for e in entries)
    if held >= listed * FEW:
        return None
    return f"Trove articles: the local copy holds meta.json for {held:,} of the {listed:,} articles listed for it ({folder})"


def edition_lines(papers, root=None):
    """Of each paper of `papers` ({key: a file_archive_org_puzzles paper}), the editions the two edition manifests
    list against those the copy holds: a folder that is there and not a mode-0 placeholder."""
    root = Path(root or downloads.ARCHIVE_ORG)
    listed = set()
    for name in (media_manifest.ARCHIVE_EDITIONS, media_manifest.GALE_EDITIONS):
        listed.update(r["edition"] for r in media_manifest.each_row(name) if "/" in r.get("edition", ""))
    keys, counts = {}, {}
    for rel in listed:
        item = rel.split("/", 1)[0]
        if item not in keys:
            keys[item] = [k for k, p in papers.items() if any(q.item.match(item) for q in (p, *p.also))]
        if not keys[item]:
            continue
        try:
            held = bool(stat.S_IMODE(os.stat(root / rel).st_mode))
        except (FileNotFoundError, NotADirectoryError):
            held = False
        for k in keys[item]:
            c = counts.setdefault(k, [0, 0])
            c[0] += held
            c[1] += 1
    return [f"{k} editions: the local copy holds {held:,} of the {n:,} listed for it ({root})"
            for k, (held, n) in sorted(counts.items()) if held < n * FEW]


def lines(papers):
    """Every short series, in plain words. `papers`: the queue's archive papers, {key: paper}."""
    out = []

    def check(name, make):
        try:
            got = make()
        except (Exception, SystemExit) as e:  # one series' check never costs the others theirs, nor the queue
            got = f"{name}: could not be checked ({type(e).__name__}: {e})"
        out.extend(got if isinstance(got, list) else [got] if got else [])

    try:
        series = page_series()
    except Exception as e:
        series = []
        out.append(f"page series: could not be checked ({type(e).__name__}: {e})")
    for name, folders, pattern, listed in series:
        check(name, lambda: folder_line(name, folders, pattern, listed))
    check("Trove articles", trove_line)
    check("archive editions", lambda: edition_lines(papers))
    return out


def notes(papers, now=None, state=None):
    """The queue's log lines when its copy is checked (at most every EVERY s), [] between checks; keeps them for
    `corpus_queue.py status`. Only for a queue on a local copy (the caller's local_mirror.path())."""
    now = time.monotonic() if now is None else now
    if _LAST[0] is not None and now - _LAST[0] < EVERY:
        return []
    _LAST[0] = now
    found = lines(papers)
    state = Path(state or STATE)
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        tmp = state.with_name(f"{state.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps({"at": time.time(), "lines": found}))
        os.replace(tmp, state)
    except OSError as e:
        found = [*found, f"not saved for the status command ({e})"]
    return [f"source short: {line}" for line in found]


def saved(state=None):
    """The last check's lines for `corpus_queue.py status`, [] when none was short or none was made."""
    try:
        got = json.loads(Path(state or STATE).read_text())
        at = time.strftime("%F %T", time.localtime(got["at"]))
        return [f"source short (checked {at}): {line}" for line in got["lines"]]
    except (OSError, ValueError, KeyError, TypeError):
        return []
