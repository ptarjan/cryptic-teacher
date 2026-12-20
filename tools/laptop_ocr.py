#!/usr/bin/env python3
"""Read archive.org / Gale editions on a second machine (Paul's laptop), file the results on this one.

The laptop has no corpus and cannot write the media share, so this is the desktop protocol of tools/ocr_remote.py
(an edition's request out, its readings back) carried by files instead of ssh:

  here    list      the pages to hand over (the saved plan's never-read Telegraph 1930s-50s, in plan order), and
          pack      one request file each into <share>/_requests/laptop_ocr_1215/in/ (the request ocr_remote.edition_request
                    or scan_request makes, with the edition's page images left out: the laptop reads those from the share),
                    the list files naming them, and a hold on each page (tools/laptop_hold.py: the queue starts none of them
                    here until the hold's expiry);
  laptop  run       reads a list, 2 requests at once, niced, a page only while memory and the model's /health allow;
          one       (run's child) one request: ocr_remote.read_edition_here or _scan_there with the VLM asked directly,
                    paced, one ask in flight; a scan then runs the late titlers fa.scan_anywhere runs after it (late_there), so
                    the title bands they read come back cached too; its result is written under a .part name and renamed
                    when whole;
  here    collect   takes the finished result files (<share>/_requests/laptop_ocr_1215/out/), checks each is whole and made
                    by the reading code and packages the request named, then files it through the code a read here files by:
                    a read's results are handed to fa.read_unit as the desktop's answer (CT_EDITION_ANSWER), which decides
                    and writes against THIS corpus and appends the ledger row; a scan's found is handed to fa.scan_unit, which
                    runs the late titlers here against this corpus and finds the bands they read cached (a result made before
                    late_there has none cached: they are read here, as they were).
                    A page whose ledger row moved since it was packed is skipped. `--compare` files nothing: it diffs each
                    read against the raw reading this desktop made (archiveorg-source/<id>.json).

  warm    a third kind (pack --warm / one / collect --warm): a REREAD the PC is due to make, read on the laptop with no model asked
          (every ask answers "spooled", as the PC's own first pass does when its asks go to the drainer), its recogniser work
          sent back as cache files only (rapid windows and lifts, the words cache) and merged into the PC's; nothing is decided,
          filed or held, and the PC's own read then finds them cached. See WARM below.

A page that needs the VLM (nearly every puzzle page: grid picks, clue counts) is read only while the model answers: if it
stops mid-page (a game on the PC) the page is left unfinished, nothing saved, and tried again.
"""
import argparse
import contextlib
import hashlib
import io
import json
import os
import queue
import re
import subprocess
import sys
import tarfile
import threading
import time
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
BATCH = "laptop_ocr_1215"
#: The exit status of a page left unfinished (the model not answering): retried, nothing saved.
EXIT_DEFER = 10
#: ... of a request this laptop cannot answer the same way (versions or code differ): not retried.
EXIT_MISMATCH = 12
HOLD_HOURS = 24
MIN_FREE_MB = 3072
#: The shape of a page image in a request tar: left out of the file, read from the share.
IMAGE = re.compile(r"^ed/.+/leaf_\d+\.jpg$")
FINISHED = "LAPTOP_OCR FINISHED"
WARM = "warm"
#: Where a reader keeps its page windows (file_archive_org_puzzles.CROPS) and its recogniser words (ocr_clues.WORDS_CACHE).
CROPS_DEFAULT = Path(os.path.expanduser("~/.cache/archive_org_crops"))
WORDS_DEFAULT = Path(os.path.expanduser("~/.cache/ocr_words"))
#: file_archive_org_puzzles.MORE_WINDOWS: the windows a page's cache file keeps beside its first (tests/test_laptop_ocr.py checks it).
MORE_WINDOWS = 8


def share_root():
    import downloads
    return downloads.ROOT


def batch_dir(root=None):
    return Path(root or share_root()) / "_requests" / BATCH


def key_of(kind, rel):
    return f"{kind}_{rel.replace('/', '_')}"


def write_atomic(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".part")
    tmp.write_bytes(data)
    os.replace(tmp, path)


# ----------------------------------------------------------------------------- the file format


def dump(header, payload):
    """A request or result file: one JSON line, then `payload`; the header says its length and sha1."""
    header = {**header, "bytes": len(payload), "sha1": hashlib.sha1(payload).hexdigest()}
    return json.dumps(header).encode() + b"\n" + payload


def load(path):
    """(header, payload) of a file made by dump(); ValueError when it is not whole."""
    data = Path(path).read_bytes()
    line, nl, payload = data.partition(b"\n")
    if not nl:
        raise ValueError("no header line")
    header = json.loads(line)
    if len(payload) != header.get("bytes") or hashlib.sha1(payload).hexdigest() != header.get("sha1"):
        raise ValueError(f"payload is {len(payload)} bytes, header says {header.get('bytes')}, or its sha1 differs")
    return header, payload


def strip_images(tar_bytes):
    """(tar without the page images, [{"arc", "size"}] of those left out): the laptop adds them from the share."""
    out, images = io.BytesIO(), []
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as src, tarfile.open(fileobj=out, mode="w") as dst:
        for m in src.getmembers():
            if m.isfile() and IMAGE.match(m.name):
                images.append({"arc": m.name, "size": m.size})
            else:
                dst.addfile(m, src.extractfile(m) if m.isfile() else None)
    return out.getvalue(), images


def restore_images(tar_bytes, images, cache):
    """`tar_bytes` with each of `images` added from the editions folder `cache`; a missing or other-sized file raises."""
    out = io.BytesIO(tar_bytes)
    with tarfile.open(fileobj=out, mode="a") as dst:
        for im in images:
            p = Path(cache) / im["arc"][len("ed/"):]
            if not p.is_file() or p.stat().st_size != im["size"]:
                raise FileNotFoundError(f"{p}: missing or not the {im['size']} bytes the request was made from")
            dst.add(p, arcname=im["arc"])
    return out.getvalue()


# ----------------------------------------------------------------------------- what must match


def read_key():
    """The readKey of expectations(), made without importing the corpus (code_reach reads the sources): 14 s, 0.4 GB."""
    import code_reach
    return code_reach.key("file_archive_org_puzzles", {"read_edition"}, opaque=code_reach.TRANSPORT + code_reach.SIZING)


def expectations(paper=None):
    """What a reading depends on, made here for a request and by the laptop for its result: {"versions" (the packages,
    tesseract and models: ocr_remote.versions() less the code hash), "readKey" (a hash of the code a read reaches, so an
    unrelated push to tools/ changes nothing), "scanKey" (of `paper`'s scan code, when given)}."""
    import file_archive_org_puzzles as fa
    import ocr_remote
    versions = {k: v for k, v in ocr_remote.versions().items() if k != "code"}
    out = {"versions": versions, "readKey": read_key()}
    if paper:
        out["scanKey"] = fa.scan_key(fa.FILERS[paper])
    return out


def mismatch(expect, mine, kind):
    """Why `mine` (expectations()) is not the `expect` a request was made with, or None."""
    for k in sorted(set(expect["versions"]) | set(mine["versions"])):
        if expect["versions"].get(k) != mine["versions"].get(k):
            return f"{k}: asked {expect['versions'].get(k)!r}, have {mine['versions'].get(k)!r}"
    want = "scanKey" if kind == "scan" else "readKey"
    if expect.get(want) != mine.get(want):
        return f"{want}: asked {expect.get(want)}, have {mine.get(want)} (update the clone to the code the requests were packed from)"
    return None


# ----------------------------------------------------------------------------- here: list and pack


def running_units():
    """{(kind, paper, rel)} of the units running on this host now (edition_queue.py unit KIND PAPER REL)."""
    out = set()
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            argv = (d / "cmdline").read_bytes().decode(errors="replace").split("\0")
        except OSError:
            continue
        for i, a in enumerate(argv):
            if a.endswith("edition_queue.py") and argv[i + 1:i + 2] == ["unit"] and len(argv) >= i + 5:
                out.add(tuple(argv[i + 2:i + 5]))
    return out


def queue_args():
    """(reread, out) the running queue was started with (edition_queue.py run --reread X --out Y), or (None, None)."""
    for d in Path("/proc").iterdir():
        if not d.name.isdigit():
            continue
        try:
            argv = (d / "cmdline").read_bytes().decode(errors="replace").split("\0")
        except OSError:
            continue
        if any(a.endswith("edition_queue.py") for a in argv) and "run" in argv:
            def after(flag):
                return argv[argv.index(flag) + 1] if flag in argv and argv.index(flag) + 1 < len(argv) else None
            return after("--reread"), after("--out")
    return None, None


def refuse_corpus(fa, puzzles):
    """Stop when `puzzles`, the folder for readings with a clue still blank, is a checkout's puzzles/ (or inside one): they were
    published so, flat in puzzles/ (five Nations, 2026-12-16). fa.destination files a whole puzzle in the corpus by itself."""
    if puzzles and any(p.name == "puzzles" and (p.parent / "tools" / "puzzle_paths.py").exists()
                       for p in (Path(puzzles).resolve(), *Path(puzzles).resolve().parents)):
        raise SystemExit(f"laptop_ocr: {puzzles} is the published corpus; incomplete readings go to {fa.CROPS / 'unfiled'}")


def peak_ok(peaks, kind, paper, item, limit_mb):
    """Whether the recent 90th-percentile peak of `kind` units of `paper`'s `item` (mem_peaks.json) is within `limit_mb`."""
    vals = sorted(peaks.get(f"{kind} {paper} {item}") or ())
    if not vals:
        return False
    return vals[min(len(vals) - 1, int(len(vals) * 0.9))] <= limit_mb * (1 << 20)


def pick_list(reads, have_source, running, peaks, n, rel_re, limit_mb):
    """The first `n` of the plan's `reads` (its order is the queue's) that are never-read Telegraph pages matching `rel_re`,
    with the source on the share (`have_source(rel)`), not running here, and ordinary in memory."""
    out = []
    for u in reads:
        if len(out) >= n:
            break
        if u["paper"] != "telegraph" or not re.match(rel_re, u["rel"]) or not str(u.get("reason", "")).startswith("never read"):
            continue
        item = u["rel"].split("/")[0]
        if ("read", u["paper"], u["rel"]) in running or ("scan", u["paper"], u["rel"]) in running:
            continue
        if not peak_ok(peaks, "read", u["paper"], item, limit_mb) or not peak_ok(peaks, "scan", u["paper"], item, limit_mb):
            continue
        if not have_source(u["rel"]):
            continue
        out.append({"paper": u["paper"], "rel": u["rel"], "needs": list(u.get("needs") or []), "reason": u["reason"]})
    return out


def cmd_list(a):
    plan = json.loads(Path(a.plan).read_text())["plan"]
    cache = share_root() / "archive_org_editions"
    peaks_path = Path(os.environ.get("HOME", "/tmp")) / ".cache" / "corpus_queue" / "mem_peaks.json"
    try:
        peaks = json.loads(peaks_path.read_text())
    except (OSError, ValueError):
        peaks = {}
    units = pick_list(plan[1], lambda rel: (cache / rel / "pages.json").exists(), running_units(), peaks, a.n, a.rel_re, a.max_peak_mb)
    Path(a.out).write_text(json.dumps({"units": units}, indent=1))
    print(f"{len(units)} pages listed in {a.out}")
    return 0


def scan_ready(fa, paper, cache, rel, own):
    """Whether `rel`'s scan stands: the page's own must be current for its files, a neighbour's need only exist."""
    d = Path(cache) / rel
    if not d.is_dir():
        return True  # no such edition: nothing to scan
    row = fa.ledger_row(fa.ledger_of(cache, fa.FILERS[paper]), rel) or {}
    if own:
        return bool(fa.scan_current(row, fa.input_hash(d), rel))
    return bool(row.get("scan"))


def cmd_pack(a):
    if a.warm:
        return cmd_pack_warm(a)
    import edition_queue
    import file_archive_org_puzzles as fa
    import laptop_hold
    import ocr_remote
    import scan_queue
    edition_queue.load_caches()
    root = batch_dir(a.share)
    inp, state = root / "in", Path(a.state)
    cache = Path(a.share or share_root()) / "archive_org_editions"
    reread, out = queue_args()
    reread = a.reread or reread
    puzzles = a.puzzles or out
    refuse_corpus(fa, puzzles)
    pages = json.loads(Path(a.pages).read_text())["units"]
    names, holds, waiting, scans_asked = [], [], 0, set()
    for u in pages:
        paper, rel = u["paper"], u["rel"]
        expect = expectations(paper)
        wanted = [rel, *(r for r in u.get("needs") or [] if r != rel)]
        stale = [r for r in wanted if not scan_ready(fa, paper, cache, r, r == rel)]
        holds += [f"read|{paper}|{rel}"] + [f"scan|{paper}|{r}" for r in stale]
        for r in stale:
            if (paper, r) in scans_asked:
                continue
            scans_asked.add((paper, r))
            k = key_of("scan", r)
            if (inp / f"{k}.req").exists() or (state / "done" / f"{k}.json").exists():
                names.append(f"{k}.req")
                continue
            tar, images = strip_images(ocr_remote.scan_request(cache / r))
            write_atomic(inp / f"{k}.req", dump({"v": 1, "key": k, "kind": "scan", "paper": paper, "rel": r, "images": images,
                                                   "expect": expect, "gridFirst": bool(a.grid_first)}, tar))
            write_atomic(state / "pending" / f"{k}.json", json.dumps({"key": k, "kind": "scan", "paper": paper, "rel": r,
                                                                      "expect": expect, "compare": a.compare}).encode())
            names.append(f"{k}.req")
        if stale:
            waiting += 1
            continue
        k = key_of("read", rel)
        if (inp / f"{k}.req").exists() or (state / "done" / f"{k}.json").exists():
            names.append(f"{k}.req")
            continue
        made = fa.brief(fa.FILERS[paper], rel, cache, puzzles=puzzles and Path(puzzles), reread=reread and scan_queue.when(reread),
                        force=a.compare, wide=True)
        if made is None:
            print(f"skipped {rel}: not due, or its own scan went stale")
            continue
        head, tar, ctx = made
        if any(p.get("heldTitle") for p in head["found"]["puzzles"]):
            print(f"skipped {rel}: a held title is read answers-only here")
            continue
        tar, images = strip_images(tar)
        write_atomic(inp / f"{k}.req", dump({"v": 1, "key": k, "kind": "read", "paper": paper, "rel": rel,
                                               "head": {**head, "vlm": True}, "images": images, "expect": expect}, tar))
        write_atomic(state / "pending" / f"{k}.json", json.dumps({
            "key": k, "kind": "read", "paper": paper, "rel": rel, "ctx": ctx, "expect": expect, "force": a.compare,
            "reread": reread, "puzzles": puzzles and str(puzzles), "compare": a.compare}).encode())
        names.append(f"{k}.req")
    if not a.compare:
        laptop_hold.add(holds, a.hold_hours)
    names = list(dict.fromkeys(names))
    write_atomic(inp / a.list_name, ("\n".join(names) + "\n").encode())
    print(f"{len(names)} requests in {inp / a.list_name} ({sum(n.startswith('scan_') for n in names)} scans, "
          f"{sum(n.startswith('read_') for n in names)} reads; {waiting} pages wait on scans: pack again once those are collected)")
    return 0


def cmd_hold(a):
    import laptop_hold
    if a.release:
        laptop_hold.release(a.keys)
    else:
        laptop_hold.add(a.keys, a.hours)
    print(json.dumps(laptop_hold.load(), indent=0))
    return 0


# ----------------------------------------------------------------------------- the laptop: run and one


def available_mb():
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemAvailable:"):
                return int(line.split()[1]) // 1024
    except (OSError, ValueError):
        pass
    return 0


def health_ok(url, timeout=5):
    import urllib.request
    try:
        with urllib.request.urlopen(f"{url}/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:
        return False


def gate(a, say, model=True):
    """Wait until a page may start: memory free and the model answering (`model`; a warm read asks none). False when `--max-wait` seconds pass first."""
    began, told = time.monotonic(), 0.0
    while True:
        mem, up = available_mb(), (health_ok(a.vlm_url) if model else True)
        if mem >= a.min_free_mb and up:
            return True
        if time.monotonic() - began >= a.max_wait:
            return False
        if time.monotonic() - told > 60:
            say(f"waiting: {mem} MB free (need {a.min_free_mb}), model {'up' if up else 'not answering'}")
            told = time.monotonic()
        time.sleep(15)


def child_env(a, key):
    out = Path(a.out)
    env = {**os.environ, "PATH": f"{a.tess}{os.pathsep}{os.environ.get('PATH', '')}", "OCR_THREADS": str(a.threads),
           "OMP_NUM_THREADS": str(a.threads), "OPENBLAS_NUM_THREADS": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "XDG_CACHE_HOME": str(out / "cache"), "TMPDIR": str(out / "tmp"), "CT_VLM_CACHE": str(out / "vlm" / key),
           "VLM_READER_URL": a.vlm_url, "CT_VLM_PIPELINE": "0", "CT_DOWNLOADS": str(a.share_root)}
    env.pop("OCR_REMOTE", None)
    return env


def _child_setup():
    os.nice(5)
    try:
        import ctypes
        ctypes.CDLL("libc.so.6").prctl(1, 15)  # PR_SET_PDEATHSIG, SIGTERM: a child never outlives the run
    except Exception:
        pass


def cmd_run(a):
    out, inp = Path(a.out), Path(a.indir)
    for d in ("tmp", "cache", "vlm"):
        (out / d).mkdir(parents=True, exist_ok=True)
    for p in out.glob("*.part"):
        p.unlink(missing_ok=True)  # a result a kill left half written
    lock = threading.Lock()

    def say(line):
        with lock:
            print(time.strftime("%H:%M:%S ") + line, flush=True)
    names = [n.strip() for n in Path(a.list).read_text().splitlines() if n.strip() and not n.startswith("#")]
    todo = queue.Queue()
    skipped, results = 0, {"done": [], "unfinished": [], "failed": []}
    for n in names:
        if (out / f"{Path(n).stem}.result").exists():
            skipped += 1
        else:
            todo.put(n)

    def worker():
        while True:
            try:
                n = todo.get_nowait()
            except queue.Empty:
                return
            key = Path(n).stem
            status = "unfinished"
            for attempt in range(a.attempts):
                if not gate(a, say, not key.startswith(f"{WARM}_")):
                    break
                say(f"start {key} (attempt {attempt + 1})")
                rc = subprocess.run([sys.executable, str(Path(__file__).resolve()), "one", "--req", str(inp / n), "--out", str(out),
                                     "--share", str(a.share_root), "--vlm-url", a.vlm_url, "--ask-gap", str(a.ask_gap),
                                     *(["--no-late"] if getattr(a, "no_late", False) else [])],
                                    env=child_env(a, key), preexec_fn=_child_setup, check=False).returncode
                if rc == 0:
                    status = "done"
                    break
                if rc == EXIT_DEFER:
                    say(f"{key}: the model stopped answering; nothing saved, tried again after a wait")
                    time.sleep(a.retry_wait)
                    continue
                status = "failed"
                say(f"{key}: failed (rc={rc}); see {out / (key + '.failed')}")
                break
            results[status].append(key)
            say(f"{status} {key}")
    threads = [threading.Thread(target=worker) for _ in range(a.jobs)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    for key in results["unfinished"]:
        print(f"unfinished: {key}", flush=True)
    print(f"{FINISHED}: {len(results['done'])} done, {skipped} already done, {len(results['unfinished'])} unfinished, "
          f"{len(results['failed'])} failed", flush=True)
    return 0 if not results["failed"] else 1


def vlm_asker(a):
    """ask_mac(head, data) for ocr_remote.read_edition_here: the model asked directly, one ask in flight on this laptop
    and, while the server answers one at a time, the next not before max(--ask-gap, the last ask's own time) later, so
    this desktop's own asks keep the model. A server of two slots or more has one for them: no wait between asks."""
    import fcntl
    import vlm_reader
    out = Path(a.out)
    pace = out / "vlm.pace"

    def ask(head, data):
        prompt = head["ask"]
        hit = vlm_reader.CACHE / f"{vlm_reader.ask_key(data, prompt)}.txt"
        if hit.exists():
            return {"text": hit.read_text()}
        with open(out / "vlm.lock", "a+") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                allowed = float(pace.read_text())
            except (OSError, ValueError):
                allowed = 0.0
            time.sleep(max(0.0, allowed - time.time()))
            began = time.time()
            try:
                got = {"text": vlm_reader.ask_png(data, prompt, head.get("max_tokens", 1500), spool=False)}
            except Exception as e:  # any raise: the model is not answering, the page is left unfinished
                got = {"error": f"{type(e).__name__}: {e}"}
            rest = max(a.ask_gap, time.time() - began) if vlm_reader.slots() < 2 else 0.0
            pace.write_text(str(time.time() + rest))
        return got
    return ask


def cache_tar():
    """A tar of the answers this page's asks left in vlm_reader.CACHE (a folder of its own per page)."""
    import vlm_reader
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for p in sorted(vlm_reader.CACHE.glob("*.txt")) if vlm_reader.CACHE.is_dir() else ():
            t.add(p, arcname=p.name)
    return buf.getvalue()


def scan_there_grid_first(data, rel):
    """ocr_remote._scan_there with fa.grid_first_scan in place of fa._scan: the same scan, its recogniser reading only the
    lines in the windows a title or solution heading can stand in. (found, tar of the title readings it cached)."""
    import gc
    import tempfile

    import file_archive_org_puzzles as fa
    import ocr_remote
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            t.extractall(root, filter="data")
        crops, sent = ocr_remote.sent_crops(root)
        fa.CROPS = crops
        ocr_remote._WATCH[:] = [(str(root), str(TOOLS.parent)), []]
        try:
            found = fa.grid_first_scan(root / "ed" / rel)
        finally:
            missing, ocr_remote._WATCH[:] = ocr_remote._WATCH[1], [None, []]
        gc.collect()
        missing = ocr_remote.real_gaps(missing, crops)  # a title reading the desktop has not cached is a miss there too
        if missing:
            raise FileNotFoundError("opened files it was not sent: " + ", ".join(missing))
        return found, ocr_remote.changed(crops, sent)


@contextlib.contextmanager
def scan_given(found, rel):
    """fa.scan_anywhere's first step (the scan itself) answered with `found` for edition `rel`, as the desktop's answer is
    (ocr_remote.scan), so the late titlers it goes on to run, and fa.scan_unit's ledger row, are what a scan here makes.
    This machine's grid-first switch (CT_GRID_FIRST, or the file ~/.cache/corpus_queue/grid_first = 1) makes scan_anywhere
    call grid_first_scan and never ocr_remote.scan: left on, the answer would be ignored and the page scanned again."""
    import ocr_remote
    was, flag = ocr_remote.scan, os.environ.get("CT_GRID_FIRST")
    ocr_remote.scan = lambda d: found if f"{d.parent.name}/{d.name}" == rel else None
    os.environ["CT_GRID_FIRST"] = "0"
    try:
        yield
    finally:
        ocr_remote.scan = was
        if flag is None:
            del os.environ["CT_GRID_FIRST"]
        else:
            os.environ["CT_GRID_FIRST"] = flag


def late_key():
    """A hash of the code fa.scan_anywhere reaches, the late titlers included (scan_key's is of the scan alone: they stand
    outside it). Kept in a result next to the code keys it was made by, to tell a desktop whose late steps differ."""
    import code_reach
    return code_reach.key("file_archive_org_puzzles", {"scan_anywhere"}, opaque=code_reach.TRANSPORT + code_reach.SIZING)


def late_there(data, rel, found, back):
    """(the final found or None, why it stopped or None, a tar of every file written under crops) of the late titlers of
    fa.scan_anywhere run over `found`, the scan of edition `rel` (its files and cached readings in the tar `data`, the scan's
    own cached readings in the tar `back`), with the readings they make cached beside those.

    Found alone, a collect here had them to run: on a page with no title read (lattice_titled's bands round each ruled lattice
    block, three readers each: 3-27 title readings, 10-180 s here) it read the bands the scan never did. Run there, the same
    steps read the same bands (the band's box and the reader are the cache's key) and the desktop finds them cached; what it
    decides it decides itself, against its own corpus, from the same step code. This machine has no corpus and not the
    neighbouring pages' readings, so a step that needs them finds none, or raises: the steps stop there, the files read so far
    are sent and the desktop reads the rest. What it opens is not watched (as the scan's is): a missing file only means a
    reading the desktop makes itself."""
    import gc
    import tempfile

    import file_archive_org_puzzles as fa
    import ocr_remote
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            t.extractall(root, filter="data")
        crops, sent = ocr_remote.sent_crops(root)  # what the desktop sent: not sent back
        with tarfile.open(fileobj=io.BytesIO(back)) as t:
            t.extractall(crops, filter="data")
        fa.CROPS = crops
        final, why = None, None
        try:
            with scan_given(found, rel):
                final = fa.scan_anywhere(root / "ed" / rel)
        except Exception as e:  # any raise, as _scan_there's caller: what was read stays
            why = f"{type(e).__name__}: {e}"
        gc.collect()  # closes the leaves' files, which Windows will not delete open
        return final, why, ocr_remote.changed(crops, sent)


def cmd_one(a):
    out = Path(a.out)
    header, tar = load(a.req)
    key, kind, rel = header["key"], header["kind"], header["rel"]
    failed = out / f"{key}.failed"
    sys.path.insert(0, str(TOOLS))
    import ocr_remote
    ocr_remote.KEPT = out / "cache" / "ocr_remote"  # nothing is written outside the out folder
    try:
        mine = expectations(header["paper"])
        why = mismatch(header["expect"], mine, kind)
        if why:
            failed.write_text(f"not made: {why}\n")
            print(f"{key}: {why}", file=sys.stderr)
            return EXIT_MISMATCH
        tar = restore_images(tar, header["images"], Path(a.share) / "archive_org_editions")
        sys.addaudithook(ocr_remote._audit)
        if kind == "scan":
            scanner = scan_there_grid_first if header.get("gridFirst") else ocr_remote._scan_there
            found, back = scanner(tar, rel)
            got, votes = {"found": found}, b""
            if not a.no_late:
                began = time.monotonic()
                final, why, back = late_there(tar, rel, found, back)
                got["late"] = {"error": why} if why else {"found": final}
                got["late"]["seconds"] = round(time.monotonic() - began, 1)
            payload, crops = back, len(back)
        elif kind == WARM:
            got, files, asker = warm_read(header["head"], tar, out / "words" / key)
            if not files:
                failed.write_text(f"warm read made no cache: {got.get('error') or 'nothing'}\n")
                print(f"{key}: {got.get('error') or 'no cache made'}", file=sys.stderr)
                return 1
            payload = warm_tar(files)
            crops, votes = len(payload), b""
            got = {"warm": {"asks": asker.asks, "rapid": sum(bool(RAPID_NAME.match(n)) for n in files),
                            "words": sum(bool(WORDS_NAME.match(n)) for n in files), "error": got.get("error"),
                            "vlm": got.get("vlm")}}
        else:
            import vlm_reader
            if not vlm_reader.reachable():
                print(f"{key}: the model does not answer", file=sys.stderr)
                return EXIT_DEFER
            got, back = ocr_remote.read_edition_here(header["head"], tar, vlm_asker(a))
            if "error" in got:
                failed.write_text(f"read failed: {got['error']}\n")
                print(f"{key}: {got['error']}", file=sys.stderr)
                return 1
            if not got["vlm"]:
                print(f"{key}: the model stopped answering mid-page; nothing saved", file=sys.stderr)
                return EXIT_DEFER
            votes = cache_tar()
            got, payload, crops = {"results": got["results"], "vlm": True}, back + votes, len(back)
        result = {"v": 1, "key": key, "kind": kind, "paper": header["paper"], "rel": rel, "expect": header["expect"],
                  "made": mine, "got": got, "cropsBytes": crops, "vlmBytes": len(votes) if kind == "read" else 0,
                  "requestSha1": header["sha1"], **({"lateKey": late_key()} if "late" in got else {})}
        write_atomic(out / f"{key}.result", dump(result, payload))
        failed.unlink(missing_ok=True)
        print(f"{key}: result written ({len(payload)} bytes)")
        return 0
    except Exception as e:  # any raise: the page stays unfinished and says why
        failed.write_text(f"{type(e).__name__}: {e}\n")
        print(f"{key}: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


# ----------------------------------------------------------------------------- here: collect


def check_result(header, payload, pending, name):
    """Why a result file is not to be filed, or None: whole (load), its own key, made from the request packed and by the
    code and packages that request named."""
    if header.get("key") != Path(name).stem:
        return f"its key {header.get('key')} is not its file name"
    if header.get("cropsBytes", 0) + header.get("vlmBytes", 0) != len(payload):
        return "its parts do not add up to its payload"
    if header.get("expect") != pending.get("expect"):
        return "it answers a request other than the one packed here"
    made = header.get("made") or {}
    kind = header["kind"]
    want = "scanKey" if kind == "scan" else "readKey"
    if made.get("versions") != pending["expect"]["versions"] or made.get(want) != pending["expect"].get(want):
        return "made by other packages or other reading code than the request named"
    return None


def flat(obj, prefix=""):
    """{path: leaf} of a JSON value."""
    out = {}
    if isinstance(obj, dict):
        for k, sub in obj.items():
            out.update(flat(sub, f"{prefix}/{k}"))
        return out
    if isinstance(obj, list):
        for i, sub in enumerate(obj):
            out.update(flat(sub, f"{prefix}[{i}]"))
        return out
    return {prefix: obj}


VOLATILE = re.compile(r"(acquiredAt|readAt|At\b|timestamp|/source/(url|readingPath))")


def diff_readings(laptop, desktop):
    """[(path, desktop value, laptop value)] where two puzzle readings differ, dates and stamps left out."""
    a, b = flat(desktop), flat(laptop)
    return [(p, a.get(p), b.get(p)) for p in sorted(set(a) | set(b)) if a.get(p) != b.get(p) and not VOLATILE.search(p)]


def install_crops(fa, tar_bytes):
    """The files the laptop's crops tar holds, written under fa.CROPS. Written one by one, not tarfile's extractall(filter="data"),
    which refuses a file under a crops folder that is a link to another disk (grids, framed here): "would be extracted to ...,
    which is outside the destination", and the whole collect stopped there, every page after it unfiled."""
    root = Path(fa.CROPS)
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as t:
        for m in t.getmembers():
            parts = Path(m.name).parts
            if not m.isfile() or not parts or Path(m.name).is_absolute() or ".." in parts:
                continue
            dest = root.joinpath(*parts)
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_name(dest.name + ".part")
            tmp.write_bytes(t.extractfile(m).read())
            try:
                os.utime(tmp, (m.mtime, m.mtime))
            except OSError:  # the other disk (drvfs) takes no times
                pass
            tmp.replace(dest)


def install_votes(tar_bytes):
    """The model's answers the laptop got, into this desktop's cache (those it holds already stay)."""
    import vlm_reader
    n = 0
    vlm_reader.CACHE.mkdir(parents=True, exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as t:
        for m in t.getmembers():
            dest = vlm_reader.CACHE / Path(m.name).name
            if m.isfile() and dest.suffix == ".txt" and not dest.exists():
                tmp = dest.with_suffix(".part")
                tmp.write_bytes(t.extractfile(m).read())
                tmp.replace(dest)
                n += 1
    return n


def collect_one(a, fa, header, payload, pending):
    """What became of one whole, expected result: "filed", "skipped: ..." or "refused: ..."."""
    import edition_commit
    import scan_queue
    paper, rel, kind = pending["paper"], pending["rel"], pending["kind"]
    if kind == "scan":
        if pending.get("compare") or a.compare:
            return "compared: scan not compared"
        install_crops(fa, payload[:header["cropsBytes"]])
        late = header["got"].get("late")  # absent: made before the laptop ran the late titlers, which are read here
        began = time.monotonic()
        with scan_given(header["got"]["found"], rel):
            got = fa.scan_unit(fa.FILERS[paper], rel, fa.CACHE)
        how = ("late titlers read on the laptop" if late and "found" in late else
               f"late titlers read here, the laptop's stopped: {late['error']}" if late else "late titlers read here, the result has none")
        say = f"scan_unit says {got} ({how}, {time.monotonic() - began:.1f} s)"
        return f"filed: {say}" if got in ("scanned", "current") else f"skipped: {say}"
    ctx = pending["ctx"]
    ledger = Path(ctx["ledger"])
    crops, votes = payload[:header["cropsBytes"]], payload[header["cropsBytes"]:]
    if a.compare or pending.get("compare"):
        return compare_one(header, rel)
    if edition_commit.read_since(ledger, ctx["ledgerSize"], rel):
        return "skipped: its ledger row moved here since it was packed"
    refuse_corpus(fa, pending.get("puzzles"))
    install_crops(fa, crops)
    install_votes(votes)
    answer = Path(a.state) / "answers" / f"{header['key']}.json"
    write_atomic(answer, json.dumps({"edition": rel, "results": header["got"]["results"], "vlm": header["got"]["vlm"]}).encode())
    os.environ["CT_EDITION_ANSWER"] = str(answer)
    try:
        got = fa.read_unit(fa.FILERS[paper], rel, fa.CACHE, puzzles=pending.get("puzzles") and Path(pending["puzzles"]),
                           reread=pending.get("reread") and scan_queue.when(pending["reread"]), force=pending.get("force"))
    finally:
        os.environ.pop("CT_EDITION_ANSWER", None)
        answer.unlink(missing_ok=True)
    return "filed" if got == "read" else f"later: read_unit says {got}"


def compare_one(header, rel):
    """Diff each puzzle the laptop read against the raw reading this desktop kept (archiveorg-source/<id>.json)."""
    import downloads
    lines = []
    for verdict, puzzle in header["got"]["results"]:
        if not puzzle:
            lines.append(f"{verdict.get('number')}: no puzzle read ({verdict.get('refused') or 'nothing'})")
            continue
        raw = Path(downloads.ARCHIVE_ORG_SOURCE) / f"{puzzle['id']}.json"
        if not raw.exists():
            lines.append(f"{puzzle['id']}: no raw reading here to compare with")
            continue
        diffs = diff_readings(puzzle, json.loads(raw.read_text()))
        lines.append(f"{puzzle['id']}: " + ("IDENTICAL" if not diffs else f"{len(diffs)} differences"))
        lines += [f"    {p}: desktop {x!r} laptop {y!r}" for p, x, y in diffs[:12]]
    return "compared:\n  " + "\n  ".join(lines or ["no title read"])


def cmd_collect(a):
    if a.warm:
        return cmd_collect_warm(a)
    import file_archive_org_puzzles as fa
    import laptop_hold
    root = batch_dir(a.share)
    results = Path(a.results or root / "out")
    state = Path(a.state)
    code_now = expectations()["readKey"]
    late_now = None
    counts = {}
    for f in sorted(results.glob("*.result")):
        key = f.stem
        done = state / "done" / f"{key}.json"
        if done.exists() or key.startswith(f"{WARM}_"):  # warm results: collect --warm
            continue
        try:
            header, payload = load(f)
            pending = json.loads((state / "pending" / f"{key}.json").read_text())
        except (OSError, ValueError) as e:
            print(f"{key}: not whole yet or no request packed for it ({e}); left")
            counts["left"] = counts.get("left", 0) + 1
            continue
        why = check_result(header, payload, pending, f.name)
        if why:
            print(f"{key}: refused: {why}")
            counts["refused"] = counts.get("refused", 0) + 1
            continue
        if header["kind"] == "scan" and header.get("lateKey"):
            late_now = late_now or late_key()
            if header["lateKey"] != late_now:
                print(f"{key}: note: the late titlers' code here moved since the laptop ran them ({header['lateKey']} -> {late_now}): "
                      "the bands they read stay cached, any others are read here")
        if header["kind"] == "read" and code_now != pending["expect"]["readKey"]:
            print(f"{key}: note: the reading code here moved since it was packed ({pending['expect']['readKey']} -> {code_now})")
            if a.strict:
                counts["refused"] = counts.get("refused", 0) + 1
                continue
        outcome = collect_one(a, fa, header, payload, pending)
        print(f"{key}: {outcome}")
        counts[outcome.split(":")[0]] = counts.get(outcome.split(":")[0], 0) + 1
        if not outcome.startswith("later") and not (a.compare or pending.get("compare")):
            write_atomic(done, json.dumps({"outcome": outcome, "at": time.time(), "sha1": header["sha1"]}).encode())
            laptop_hold.release([f"{pending['kind']}|{pending['paper']}|{pending['rel']}"])
    print("collect: " + ", ".join(f"{n} {k}" for k, n in sorted(counts.items())) if counts else "collect: nothing new")
    return 0


# ----------------------------------------------------------------------------- warm: pick, pack, read, merge
#
# A page the PC is due to REREAD spends 31% of all read time (47% on 1980s FT) in the text recogniser, always on a cache miss
# (ocr_clues.read_words: the words cache by pixels, ocr_words/, and the page windows by box, crops/rapid/). The laptop makes
# those caches ahead of the PC's own read; nothing is decided, filed, held or asked there.
#
# Why each family is safe to send back, and the others are not:
#   ocr_words/<hash>.json  the recogniser's words for one upscaled image, named for a hash of its pixels, the reader's key and the
#                          code and packages that read (ocr_clues._reader_identity): a pure function of its name. A read that finds
#                          it saves the recogniser and nothing else; a page it was made on and not read on this PC is never
#                          looked up. Always sent, whatever the read did, even when it stopped.
#   crops/rapid/*.json     (rapid_lines) one page's windows: {"box", "words", "more": [...]}, each window's words the recogniser's
#   crops/rapid/*.lift.json reading of crop(box) (a lift's strips: {"x0,y0,x1,y1": words}). A window is a pure function of its
#                          box; but the set of windows is read back by cache-only readers (readers_of, indy_*_read,
#                          heading_words.mended), so a window the PC's own read would not have made can change what it files.
#                          The laptop's read takes the path the PC's takes from the caches it was sent, up to its first ask; past
#                          an ask the PC may hold the answer the laptop did not (the laptop's every ask is "spooled"). So when
#                          the read asked anything, only the files as they stood at its first ask are sent; asking nothing, all.
#   everything else under crops (titles, grids, solutions, solution_reads, clues, framed, grid_ocr, near_strips, retry,
#   reconstruct)           is left out: read back by existence (a missing file is another branch), made from the neighbours or the
#                          corpus, or a reading whose answers were decided (solution_reads, titles), or growing without a rule
#                          (grid_ocr, KEPT_MAX).
# A read that opened a file the request did not send (ocr_remote.real_gaps) sends no rapid file: it took another path than the PC.

RAPID_NAME = re.compile(r"^rapid/[^/\\\0]+\.json$")
WORDS_NAME = re.compile(r"^words/([0-9a-f]{2})/([0-9a-f]{64})\.json$")
LIFT_KEY = re.compile(r"^-?\d+(,-?\d+){3}$")


def ort_seconds(row):
    """Seconds a unit_profile.jsonl row spent in the recogniser: its `inner` samples named ort_memo*, of its `samples`, over its `wall`."""
    n = row.get("samples") or 0
    if not n:
        return 0.0
    return sum(v for k, v in (row.get("inner") or {}).items() if str(k).startswith("ort_memo")) / n * (row.get("wall") or 0)


def warm_classes(rows, now, hours=24.0, min_reads=5, min_ort=40.0):
    """{(paper, reason): {"reads", "ort" (mean recogniser seconds a read of it spends), "rate" (reads an hour in the last `hours`, or
    in the whole span the rows cover when that is shorter: unit_profile.jsonl keeps only a few hours)}} of the reread classes in
    unit_profile rows: never-read pages and annotation asks left out, as are classes under `min_reads` reads or `min_ort`
    seconds (too little to be worth a request)."""
    ats = [r["at"] for r in rows if r.get("kind") == "read" and r.get("at")]
    hours = max(1.0, min(hours, (max(ats) - min(ats)) / 3600)) if ats else hours
    got = {}
    for r in rows:
        if r.get("kind") != "read" or not r.get("samples") or not r.get("reason"):
            continue
        c = got.setdefault((r.get("paper"), r["reason"]), {"reads": 0, "ort": 0.0, "recent": 0})
        c["reads"] += 1
        c["ort"] += ort_seconds(r)
        c["recent"] += r.get("at", 0) >= now - hours * 3600
    return {k: {"reads": c["reads"], "ort": round(c["ort"] / c["reads"], 1), "rate": c["recent"] / hours}
            for k, c in got.items()
            if c["reads"] >= min_reads and c["ort"] / c["reads"] >= min_ort
            and "never read" not in k[1] and not k[1].startswith("annotation asked")}


def pick_warm(reads, classes, n, lead_hours, skip=lambda u: False, horizon_hours=6.0):
    """([unit], [note]): up to `n` of the plan's `reads` (the queue's start order), the classes with the most recogniser seconds a
    read first, each class from `rate x lead_hours` entries down its own list to `rate x (lead_hours + horizon_hours)`: the queue
    starts a class's reads in plan order at about its own rate, so a page that far down is read by the PC after the laptop has made
    it (the lead) and before the reading code has moved on (the horizon: a result is refused once the readKey moves). `skip(u)`:
    a unit left out (packed, running, held, too big), which still counts as an entry."""
    import math
    by = {}
    for u in reads:
        if (u["paper"], u.get("reason")) in classes:
            by.setdefault((u["paper"], u.get("reason")), []).append(u)
    out, notes = [], []
    for k in sorted(by, key=lambda k: -classes[k]["ort"]):
        ahead = math.ceil(classes[k]["rate"] * lead_hours)
        took = 0
        for u in by[k][ahead:math.ceil(classes[k]["rate"] * (lead_hours + horizon_hours))]:
            if len(out) >= n:
                break
            if not skip(u):
                out.append({"paper": u["paper"], "rel": u["rel"], "needs": list(u.get("needs") or []), "reason": u["reason"]})
                took += 1
        notes.append(f"{took:4d} of {len(by[k]):5d} from entry {ahead:4d} (PC {classes[k]['rate']:.1f} an hour, {classes[k]['ort']:.0f} s recogniser a read): "
                     f"{k[0]} {k[1][:70]}")
    return out, notes


def warm_key(rel, rkey):
    """The key of a warm request: kind, edition and the first 6 of the readKey it was made for (a repack on new code is another file)."""
    return f"{key_of(WARM, rel)}_{rkey[:6]}"


def cmd_warm_list(a):
    import laptop_hold
    plan = json.loads(Path(a.plan).read_text())["plan"]
    rows = []
    for p in a.profile or [str(Path(os.environ.get("HOME", "/tmp")) / ".cache" / "corpus_queue" / f)
                           for f in ("unit_profile.jsonl.1", "unit_profile.jsonl")]:
        try:
            for line in Path(p).read_text().splitlines():
                try:
                    rows.append(json.loads(line))
                except ValueError:
                    pass
        except OSError:
            pass
    classes = warm_classes(rows, time.time(), a.rate_hours, a.min_reads, a.min_ort)
    peaks_path = Path(os.environ.get("HOME", "/tmp")) / ".cache" / "corpus_queue" / "mem_peaks.json"
    try:
        peaks = json.loads(peaks_path.read_text())
    except (OSError, ValueError):
        peaks = {}
    running, rkey, holds, state = running_units(), read_key(), laptop_hold.load(), Path(a.state)

    def skip(u):
        k = warm_key(u["rel"], rkey)
        return (("read", u["paper"], u["rel"]) in running or f"read|{u['paper']}|{u['rel']}" in holds
                or (state / "pending" / f"{k}.json").exists()
                or not peak_ok(peaks, "read", u["paper"], u["rel"].split("/")[0], a.max_peak_mb))
    units, notes = pick_warm(plan[1], classes, a.n, a.lead_hours, skip, a.horizon_hours)
    Path(a.out).write_text(json.dumps({"units": units}, indent=1))
    print("\n".join(notes))
    print(f"{len(units)} pages listed in {a.out} (readKey {rkey})")
    return 0


def cmd_pack_warm(a):
    """pack --warm: one warm request a page of --pages, no hold, no scan request: a page whose scans are stale is left out."""
    import edition_queue
    import file_archive_org_puzzles as fa
    import scan_queue
    edition_queue.load_caches()
    root = batch_dir(a.share)
    inp, state = root / "in", Path(a.state)
    cache = Path(a.share or share_root()) / "archive_org_editions"
    reread, out = queue_args()
    reread = a.reread or reread
    puzzles = a.puzzles or out
    refuse_corpus(fa, puzzles)
    names = []
    for u in json.loads(Path(a.pages).read_text())["units"]:
        paper, rel = u["paper"], u["rel"]
        expect = expectations(paper)
        k = warm_key(rel, expect["readKey"])
        if (inp / f"{k}.req").exists() or (state / "done" / f"{k}.json").exists():
            names.append(f"{k}.req")
            continue
        if not all(scan_ready(fa, paper, cache, r, r == rel) for r in [rel, *(r for r in u.get("needs") or [] if r != rel)]):
            print(f"skipped {rel}: a scan it needs is stale")
            continue
        made = fa.brief(fa.FILERS[paper], rel, cache, puzzles=puzzles and Path(puzzles), reread=reread and scan_queue.when(reread),
                        force=False, wide=True)
        if made is None:
            print(f"skipped {rel}: not due, or its own scan went stale")
            continue
        head, tar, _ = made
        if any(p.get("heldTitle") for p in head["found"]["puzzles"]):
            print(f"skipped {rel}: a held title is read answers-only here")
            continue
        tar, images = strip_images(tar)
        write_atomic(inp / f"{k}.req", dump({"v": 1, "key": k, "kind": WARM, "paper": paper, "rel": rel,
                                               "head": {**head, "vlm": True}, "images": images, "expect": expect}, tar))
        write_atomic(state / "pending" / f"{k}.json", json.dumps({"key": k, "kind": WARM, "paper": paper, "rel": rel,
                                                                  "expect": expect, "at": time.time()}).encode())
        names.append(f"{k}.req")
    names = list(dict.fromkeys(names))
    write_atomic(inp / a.list_name, ("\n".join(names) + "\n").encode())
    print(f"{len(names)} warm requests in {inp / a.list_name}")
    return 0


class WarmAsker:
    """ask_mac for ocr_remote.read_edition_here in a warm read: no model is asked. Every ask is answered "spooled", the way
    vlm_reader.ask_png ends one given to the drainer (the read goes on without the answer and ends deferred), and counted. The
    first ask also takes the page windows then on disk (`first`): what the PC's own read has made by that point."""

    def __init__(self):
        self.asks, self.first = 0, None

    def __call__(self, head, data):
        import file_archive_org_puzzles as fa
        import vlm_reader
        if self.first is None:
            rapid = Path(fa.CROPS) / "rapid"
            self.first = {p: p.read_bytes() for p in rapid.rglob("*.json")} if rapid.is_dir() else {}
        self.asks += 1
        vlm_reader._CAUSE[0] = "spooled"
        vlm_reader._UNANSWERED[0] += 1
        return {"spooled": True, "error": "warm read: the model is not asked"}


@contextlib.contextmanager
def recording_sent(box):
    """Within the block ocr_remote.sent_crops also notes (crops folder, {file: bytes} sent) in `box`."""
    import ocr_remote
    real = ocr_remote.sent_crops

    def wrapped(root):
        crops, sent = real(root)
        box.update(crops=crops, sent=sent)
        return crops, sent
    ocr_remote.sent_crops = wrapped
    try:
        yield
    finally:
        ocr_remote.sent_crops = real


def warm_files(back, first, box, words_dir):
    """{name: bytes} a warm read sends: its words cache files, and the page windows (RAPID_NAME) it made: all of `back` (the tar of
    the crops it wrote) when it asked nothing (`first` None), else only those of `first` that differ from what was sent."""
    out = {}
    if first is None:
        with tarfile.open(fileobj=io.BytesIO(back)) as t:
            for m in t.getmembers():
                if m.isfile() and RAPID_NAME.match(m.name):
                    out[m.name] = t.extractfile(m).read()
    else:
        sent, crops = box.get("sent") or {}, box.get("crops")
        for p, data in first.items():
            if sent.get(p) != data and crops is not None:
                out[p.relative_to(crops).as_posix()] = data
    for f in sorted(Path(words_dir).rglob("*.json")) if Path(words_dir).is_dir() else ():
        if WORDS_NAME.match(f"words/{f.parent.name}/{f.name}"):
            out[f"words/{f.parent.name}/{f.name}"] = f.read_bytes()
    return out


def warm_tar(files):
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as t:
        for name, data in sorted(files.items()):
            m = tarfile.TarInfo(name)
            m.size = len(data)
            t.addfile(m, io.BytesIO(data))
    return buf.getvalue()


def warm_read(head, tar, words_dir):
    """(read_edition_here's answer, {name: bytes} to send, the WarmAsker) of one warm request. The words cache is a folder of this
    page's own (CT_OCR_WORDS_CACHE), so what it holds afterwards is what this read made. A read that opened a file it was not sent
    (its answer an {"error": "opened files it was not sent..."}) sends no page window: it took another path than the PC would."""
    import ocr_remote
    os.environ["CT_OCR_WORDS_CACHE"] = str(words_dir)
    Path(words_dir).mkdir(parents=True, exist_ok=True)
    asker, box = WarmAsker(), {}
    with recording_sent(box):
        got, back = ocr_remote.read_edition_here(head, tar, asker, keep=True)
    files = warm_files(back, asker.first, box, words_dir)
    if str(got.get("error", "")).startswith("opened files it was not sent"):
        files = {n: d for n, d in files.items() if WORDS_NAME.match(n)}
    return got, files, asker


# -- here: merge into the PC's caches


def windows_of(data):
    """[{"box", "words"}, ...] (first, then "more") of a page window file's JSON, or None when it is not one."""
    if isinstance(data, dict) and isinstance(data.get("box"), list) and isinstance(data.get("words"), list) \
            and isinstance(data.get("more", []), list):
        wins = [{"box": data["box"], "words": data["words"]}, *data.get("more", [])]
        if all(isinstance(w, dict) and isinstance(w.get("box"), list) and isinstance(w.get("words", []), list) for w in wins):
            return wins
    return None


def is_lift(data):
    """Whether `data` is a *.lift.json: {"x0,y0,x1,y1": [words]}, at least one strip."""
    return isinstance(data, dict) and bool(data) and all(LIFT_KEY.match(str(k)) and isinstance(v, list) for k, v in data.items())


def merge_cache(old, new):
    """(value, added): the cache file value `old` (the PC's now, None when it has none or it does not parse) with what `new` (the laptop's)
    holds that it lacks. A window file keeps all of `old`'s windows in their order and gains `new`'s windows of another box while it has
    room (1 + MORE_WINDOWS: the PC's own writes keep no more); a lift gains the strips it has no reading of. Nothing in `old` is
    replaced or dropped, so a newer file stays what it is; a file of another shape, or one `old` holds in another, is left as `old`."""
    if old is None:
        return new, True
    ow, nw = windows_of(old), windows_of(new)
    if ow is not None and nw is not None:
        have, add = {tuple(w["box"]) for w in ow}, []
        for w in nw:
            if tuple(w["box"]) not in have and len(ow) + len(add) < 1 + MORE_WINDOWS:
                add.append({"box": w["box"], "words": w.get("words", [])})
                have.add(tuple(w["box"]))
        return ({**old, "more": [*old.get("more", []), *add]}, True) if add else (old, False)
    if is_lift(old) and is_lift(new):
        add = {k: v for k, v in new.items() if k not in old}
        return ({**old, **add}, True) if add else (old, False)
    return old, False


def install_cache_file(dest, new_bytes, tries=5):
    """Merge the laptop's cache file `new_bytes` into `dest` as the readers write one (fa.write_cache: a part file named for this pid, then
    os.replace): "added", "kept" (nothing the PC lacks), "refused" (not a shape this knows) or "raced". The PC's file is read, merged and
    read again just before the rename; if it moved meanwhile (a read of the PC wrote it) the merge is made again on the newer file."""
    dest = Path(dest)
    try:
        new = json.loads(new_bytes)
    except ValueError:
        return "refused"
    if windows_of(new) is None and not is_lift(new):
        return "refused"
    for _ in range(tries):
        try:
            old_bytes = dest.read_bytes()
        except OSError:
            old_bytes = None
        try:
            old = json.loads(old_bytes) if old_bytes is not None else None
        except ValueError:
            old = None  # unreadable: a miss to the readers (read_cache)
        merged, added = merge_cache(old, new)
        if not added:
            return "kept"
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(f"{dest.name}.{os.getpid()}.tmp")
        tmp.write_text(json.dumps(merged))
        try:
            now = dest.read_bytes()
        except OSError:
            now = None
        if now == old_bytes:
            os.replace(tmp, dest)
            return "added"
        tmp.unlink(missing_ok=True)
    return "raced"


def install_words_file(dest, data):
    """A words cache file (ocr_clues.words_cache_put's shape) put at `dest` when the PC has none: "added", "kept" or "refused"."""
    dest = Path(dest)
    if dest.exists():
        return "kept"
    try:
        ok = isinstance(json.loads(data).get("words"), list)
    except (ValueError, AttributeError):
        ok = False
    if not ok:
        return "refused"
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(f"{dest.name}.{os.getpid()}.tmp")
    tmp.write_bytes(data)
    os.replace(tmp, dest)
    return "added"


def install_warm(tar_bytes, crops, words):
    """{"rapid added|kept|refused|raced": n, "words ...": n} of a warm result's tar installed under the crops folder `crops` and the
    words cache `words`. Only the two families (RAPID_NAME, WORDS_NAME) are taken: any other name is skipped."""
    counts = {}
    with tarfile.open(fileobj=io.BytesIO(tar_bytes)) as t:
        for m in t.getmembers():
            if not m.isfile():
                continue
            w = WORDS_NAME.match(m.name)
            if w and w.group(2)[:2] == w.group(1):
                what = "words " + install_words_file(Path(words) / w.group(1) / f"{w.group(2)}.json", t.extractfile(m).read())
            elif RAPID_NAME.match(m.name):
                what = "rapid " + install_cache_file(Path(crops) / "rapid" / m.name[len("rapid/"):], t.extractfile(m).read())
            else:
                what = "skipped other"
            counts[what] = counts.get(what, 0) + 1
    return counts


def cmd_collect_warm(a):
    """collect --warm: install the warm results' caches. No ledger row, no fa.read_unit, no corpus import (code_reach reads sources)."""
    import fcntl
    root = batch_dir(a.share)
    results, state = Path(a.results or root / "out"), Path(a.state)
    crops, words = Path(a.crops or CROPS_DEFAULT), Path(a.words_cache or WORDS_DEFAULT)
    state.mkdir(parents=True, exist_ok=True)
    counts, now_key = {}, None
    with open(state / "warm.lock", "a+") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        for f in sorted(results.glob(f"{WARM}_*.result")):
            key = f.stem
            done = state / "done" / f"{key}.json"
            if done.exists():
                continue
            try:
                header, payload = load(f)
                pending = json.loads((state / "pending" / f"{key}.json").read_text())
            except (OSError, ValueError) as e:
                print(f"{key}: not whole yet or no request packed for it ({e}); left")
                counts["left"] = counts.get("left", 0) + 1
                continue
            why = check_result(header, payload, pending, f.name) if header.get("kind") == WARM else "not a warm result"
            now_key = now_key or read_key()
            if not why and pending["expect"]["readKey"] != now_key:
                why = f"the reading code moved since it was packed ({pending['expect']['readKey']} -> {now_key})"
            if why:
                print(f"{key}: refused: {why}")
                counts["refused"] = counts.get("refused", 0) + 1
                continue
            got = install_warm(payload, crops, words)
            print(f"{key}: warmed {json.dumps(got, sort_keys=True)} ({header['got']['warm']['asks']} asks, {header['got']['warm'].get('error') or 'whole'})")
            write_atomic(done, json.dumps({"outcome": "warmed", "at": time.time(), "sha1": header["sha1"], "installed": got}).encode())
            counts["warmed"] = counts.get("warmed", 0) + 1
    print("collect --warm: " + ", ".join(f"{n} {k}" for k, n in sorted(counts.items())) if counts else "collect --warm: nothing new")
    return 0


# ----------------------------------------------------------------------------- command line


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("list", help="here: the pages to hand over, from the saved plan")
    s.add_argument("--plan", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("-n", type=int, default=100)
    s.add_argument("--rel-re", default=r"GaleTelegraph19[345]\d")
    s.add_argument("--max-peak-mb", type=int, default=1200)
    s = sub.add_parser("pack", help="here: request files, list file and holds for a page list")
    s.add_argument("--pages", required=True, help="the file `list` (or --compare's own list) wrote")
    s.add_argument("--list-name", required=True)
    s.add_argument("--state", required=True, help="where this machine keeps what it packed (pending/, done/)")
    s.add_argument("--share")
    s.add_argument("--reread")
    s.add_argument("--puzzles")
    s.add_argument("--hold-hours", type=float, default=HOLD_HOURS)
    s.add_argument("--grid-first", action="store_true", help="the laptop's scans read only the windows a title can stand in "
                   "(fa.grid_first_scan, as this desktop's queue does while its grid_first switch is 1): faster, untried there")
    s.add_argument("--compare", action="store_true", help="pages already read here: forced, no hold, collect only compares")
    s.add_argument("--warm", action="store_true", help="warm requests (rereads due now, caches only): no hold, no scan request; "
                   "--pages is warm-list's file")
    s = sub.add_parser("warm-list", help="here: the rereads to warm, the classes with the most recogniser seconds, ahead of the PC")
    s.add_argument("--plan", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--state", required=True, help="the state folder pack --warm uses: a page packed for this readKey is left out")
    s.add_argument("-n", type=int, default=100)
    s.add_argument("--profile", action="append", help="unit_profile.jsonl files (default: the queue's, and its .1)")
    s.add_argument("--lead-hours", type=float, default=3.0, help="how far down each class's list to start, in hours of the PC's own pace through it")
    s.add_argument("--horizon-hours", type=float, default=6.0, help="how many hours of the PC's pace through each class to list past the lead")
    s.add_argument("--rate-hours", type=float, default=24.0, help="the window the PC's pace is counted over")
    s.add_argument("--min-ort", type=float, default=40.0, help="recogniser seconds a read of a class spends at least")
    s.add_argument("--min-reads", type=int, default=5)
    s.add_argument("--max-peak-mb", type=int, default=1800, help="the 90th-percentile peak of a read of the page's item here (mem_peaks.json), "
                   "which holds the corpus the laptop has none of: 1,800 MB here is about 1,000 MB there")
    s = sub.add_parser("hold", help="here: add or release holds by hand")
    s.add_argument("keys", nargs="+")
    s.add_argument("--hours", type=float, default=HOLD_HOURS)
    s.add_argument("--release", action="store_true")
    s = sub.add_parser("run", help="laptop: read a list of requests")
    s.add_argument("--list", required=True)
    s.add_argument("--indir", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--share-root", required=True, type=Path, help="where this laptop mounts the downloads share")
    s.add_argument("--vlm-url", default="http://100.68.145.15:8090")
    s.add_argument("--tess", required=True, help="the folder holding this laptop's tesseract")
    s.add_argument("--jobs", type=int, default=2)
    s.add_argument("--threads", type=int, default=3)
    s.add_argument("--min-free-mb", type=int, default=MIN_FREE_MB)
    s.add_argument("--ask-gap", type=float, default=8.0)
    s.add_argument("--attempts", type=int, default=3)
    s.add_argument("--retry-wait", type=float, default=300.0)
    s.add_argument("--max-wait", type=float, default=6 * 3600.0)
    s.add_argument("--no-late", action="store_true", help="a scan is not followed by the late titlers' readings (late_there)")
    s = sub.add_parser("one", help="laptop: one request (run's child)")
    s.add_argument("--req", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--share", required=True)
    s.add_argument("--vlm-url", default="")
    s.add_argument("--ask-gap", type=float, default=8.0)
    s.add_argument("--no-late", action="store_true")
    s = sub.add_parser("collect", help="here: file the finished results")
    s.add_argument("--state", required=True)
    s.add_argument("--results")
    s.add_argument("--share")
    s.add_argument("--compare", action="store_true")
    s.add_argument("--strict", action="store_true", help="refuse results read by code older than this tree's")
    s.add_argument("--warm", action="store_true", help="install the warm results' caches only (merged into this PC's; no ledger, no corpus import)")
    s.add_argument("--crops", help="the page cache folder the windows merge under (default fa.CROPS's)")
    s.add_argument("--words-cache", help="the recogniser words cache the words files are added to (default ocr_clues.WORDS_CACHE's)")
    a = p.parse_args(argv)
    return {"list": cmd_list, "pack": cmd_pack, "warm-list": cmd_warm_list, "hold": cmd_hold, "run": cmd_run, "one": cmd_one, "collect": cmd_collect}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
