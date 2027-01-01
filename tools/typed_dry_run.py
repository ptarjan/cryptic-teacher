#!/usr/bin/env python3
"""A dry run of tools/file_typed_pages.py on GitHub Actions, for the home server's typed folders.

    python3 tools/typed_dry_run.py --readings typed --out typed.jsonl [--show DIR] [--looks DIR] [--labels DIR ...]
                                   [--numbers TSV] [--told JSON] [--series S] [--one-reader] [--replace]

The flags are the filer's own. The typed text goes on a throwaway branch (typed-dry/<time>-<pid>), one commit with no
parent; .github/workflows/typed-dry-run.yml judges its pages on several runners with master's code; the verdict rows come
back to --out, the puzzles to --show, the differing lines to <out>.differ; the branch is deleted. Nothing is filed.

THE REPO IS PUBLIC, so the branch takes the readers' typed files and nothing else. Every line of each must be of the form
the filer reads (faults_of): a picture, a binary file, a page's raw text, a saved blog post or any file of another
name stops the run before anything is pushed. The runner looks again.

WHAT ONLY HOME HAS. Beside the typed files goes facts.json, a few plain facts a page: a Listener's number, date, title,
setter and page name, and which checks its runner cannot make (unchecked). A page that passes all the rest there is never
said to file: its result names those checks ("passes on Actions; not checked there: ..."), and file_typed_pages.py makes
them at home when it files. A page of another series not filed yet is judged against its scan from its first step, so it
is not sent: "not judged on Actions: ...".

On the runner: `plan DIR` prints the matrix, `judge DIR SHARD OUT` judges one part, `merge PARTS OUT` joins them.
"""
import argparse
import collections
import datetime
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import integrity_dates

REPO = Path(__file__).resolve().parent.parent
WORKFLOW = "typed-dry-run.yml"
BRANCH = re.compile(r"typed-dry/[\w-]+")
#: Pages a runner judges, and the most runners asked for: a page is under a second, the checkout about a minute.
PAGES_A_SHARD, SHARDS = 25, 6
#: The longest the home side waits for the run, and how often it asks.
WAIT_S, ASK_S = 45 * 60, 10

#: What a page's runner lacks, by name.
OWN_READING = "our own reading of the page (its words against the typed ones, its links, its preamble)"
PICTURE = "the page picture (the lines our reader reads, and its grid and printed numbers against the typed grid)"
SOURCES = "the other sources' answers and dates (tools/corroborate.py)"
DELETED = "the copy of the puzzle an earlier commit deleted"
UNTOLD = "whatever home holds of the page: no fact of it was sent"


# ------------------------------------------------------------ what may go on the public branch

#: The longest line and file a reader types. A verse clue or a preamble is one line.
LINE_MOST, PREAMBLE_MOST, FILE_MOST = 900, 6000, 64 * 1024
READER = re.compile(r"\w[\w.-]*")
STEM = r"(?P<stem>[a-z]+-[\w-]+)"
#: Marks of a saved page: a tag, an entity, an address.
MARKUP = re.compile(r"</?[A-Za-z][\w-]*(?:\s[^<>]*)?/?>|&(?:#\d+|[a-z]{2,8});|https?:|www\.", re.IGNORECASE)


def _clue_line(line):
    import file_held_copies as held
    import typed_forms as forms
    return line.startswith("CUT") or any(p.match(line) for p in (forms.SETTING, forms.HEADING, forms.NAMED, forms.THROUGH, forms.HALF_LINE)) or held.TYPED.match(held.apart(line)) or held.BARE.match(line)


def _note(lines):
    from file_typed_pages import NOTE
    return None if not lines or NOTE.match(lines[0]) else 0


def _each(test):
    """The index of the first of the lines that fails `test`, or None."""
    return lambda lines: next((n for n, line in enumerate(lines) if not test(line)), None)


#: {the end of a typed file's name: (what tells the first line not of its form, the longest line)}; the first that fits.
FORMS = {
    ".note.txt": (_note, PREAMBLE_MOST),
    ".solution.grid": (_each(re.compile(r"[rb+.#]{3,40}").fullmatch), 40),
    ".grid": (_each(re.compile(r"[rb+.#]{3,40}").fullmatch), 40),
    ".numbers": (_each(re.compile(r"(?:\d{1,3}½?|[A-Za-z][A-Za-z0-9]{0,11})\s+\d{1,2}\s+\d{1,2}").fullmatch), 20),
    ".parts": (_each(re.compile(r"part(?: \d{1,2}){4} \S.{0,60}|paper white|clues [a-z ]{4,12}|unclued \S.*"
                                r"|solid (?:layers|net)|edges (?:and bars )?match|shut \d{1,2} \d{1,2}|idle \d{1,2}").fullmatch), 400),
    ".annex": (_each(re.compile(r"(?=.*\.|#+$)[.#A-Z]{1,40}|name: *\S.{0,60}|beside: *(?:right|left|below|above) +-?\d{1,2}").fullmatch), 70),
    ".blank": (_each(re.compile(r"whole|\d{1,2}[AD](?:\s+\d{1,2}[AD])*").fullmatch), 400),
    ".loose": (_each(re.compile(r"[-=#]\s*\S.*").fullmatch), PREAMBLE_MOST),  # a line may be the clues in one running text
    ".figures": (_each(re.compile(r"#\s*(?:code|piece|box|lines|stave|diagram|sketch)\b.*|(?:top|right|bottom|left|at|after|bars|shaded|size|line|circle|word):.*|\S{1,9}(?:\s+\S{1,9})*").fullmatch), 300),
    ".txt": (_each(_clue_line), LINE_MOST),
}


def text_faults(data, form):
    """Why the bytes `data` are not a typed file of the FORMS name `form`, or None."""
    test, longest = FORMS[form]
    if len(data) > FILE_MOST:
        return f"{len(data)} bytes: no typed page is so long"
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return "not text"
    if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", text.replace("\r\n", "\n")):
        return "not text: it holds control characters"
    if found := MARKUP.search(text):
        return f"it holds a web page's marks: {found[0][:40]!r}"
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    if (at := test(lines)) is not None:
        return f"a line not of the typed form: {lines[at][:60]!r}"
    if long := next((line for line in lines if len(line) > longest), None):
        return f"a line of {len(long)} characters: {long[:60]!r}"
    return None


def form_of(name):
    """(the page's stem, the FORMS end) of a typed file's name, or None."""
    for end in FORMS:
        if name.endswith(end) and (m := re.fullmatch(STEM, name[:-len(end)])):
            return m["stem"], end
    return None


def faults_of(folder):
    """[why each file of a --readings or --looks `folder` may not go on the branch]: anything but a typed file."""
    out = []
    for d in sorted(p for p in folder.iterdir() if p.is_dir()):
        if d.is_symlink() or not READER.fullmatch(d.name):
            out.append(f"{d}: no reader's folder")
            continue
        for p in sorted(d.iterdir()):
            form = form_of(p.name)
            if p.is_symlink() or not p.is_file() or not form:
                out.append(f"{p}: no typed file (a reader's folder holds <id>{', <id>'.join(FORMS)})")
            elif why := text_faults(p.read_bytes(), form[1]):
                out.append(f"{p}: {why}")
    return out


def told_faults(told):
    """Why the --told rows may not go on the branch, or None: they are grids, numbers and short remarks."""
    def strings(v):
        if isinstance(v, dict):
            for k, x in v.items():
                yield from (k, *strings(x))
        elif isinstance(v, list):
            for x in v:
                yield from strings(x)
        elif isinstance(v, str):
            yield v
    if bad := next((s for s in strings(told) if len(s) > 400 or MARKUP.search(s)), None):
        return f"--told holds more than grids and short remarks: {bad[:60]!r}"
    return None


# ------------------------------------------------------------ home: what goes, and what only home can say

def listener_facts(number, gl, idx):
    """(the plain facts of Listener `number` its join needs, [the checks only home can make]), or (None, why)."""
    import file_typed_pages as typed
    import saved_scans
    import shared_pages
    path, ledger = gl.STORE / f"listener-{number}.json", gl.load_ledger(gl.STORE, {number})
    scans = saved_scans.Scans()  # as the filer reaches them: a scan this machine lacks is on the desktop's copy
    try:
        named = {e["file"]: sha for sha, e in shared_pages.of_number(ledger, number).items()}
        where, unreached = scans.named(gl.SAVED, named, ("", gl.FETCHED, gl.TIMES))
        if unreached and not where:
            return None, saved_scans.unreached(unreached)
        if path.exists():
            reading = json.loads(path.read_text(encoding="utf-8"))
        elif not (reading := typed.unread_reading(gl, number, idx(), ledger, where)):
            return None, "gate: no stored reading, and no saved page the index names as the number"
    finally:
        scans.clear()
    unchecked = [OWN_READING] if reading.get("preamble") or any(c.get("text") for c in reading["clues"].values()) else []
    unchecked += [PICTURE] if where else []
    kept = {k: reading.get(k) for k in ("id", "number", "series", "name", "setter", "date")}
    kept["source"] = {k: reading["source"].get(k) for k in ("publisher", "retrievedFrom", "file", "url")}
    return kept, unchecked


def corroborated(series):
    """Whether a source of tools/corroborate.py can speak of `series`: those stores are home's."""
    import corroborate
    named = {s for table, _ in corroborate.GEORGEHO_SOURCES.values() for _, s in table} | corroborate.BLOG_SERIES_NAMED
    return series in named or series.startswith(("times", "sundaytimes"))


def deleted_before(pid, date):
    """Whether an earlier commit deleted the file of `pid`, dated `date`: the runner's checkout has the newest commit alone."""
    import deleted_paths
    import puzzle_paths
    path = puzzle_paths.file_for({"id": pid, "date": date}).relative_to(REPO).as_posix()
    return bool(deleted_paths.last_deletion(REPO, path, "puzzles"))


def sort_pages(args):
    """({stem: its puzzle id} to send, facts.json's rows, [the verdict rows home gives itself])."""
    import file_held_copies as held
    import file_typed_pages as typed
    stems = {s for s in typed.readers_of(args.readings) if s.split("-")[0] in (args.series or typed.SERIES)}
    printed = {r["page"]: r.get("number_printed", "") for r in typed.tsv(args.numbers)} if args.numbers else {}
    ids, unknown = typed.identified(stems, printed, {}, lambda series, day: None)
    rows = [{"id": stem, "series": stem.split("-")[0], "result": why} for stem, why in unknown.items()]
    filed = held.filed_ids(REPO, set(ids)) if ids else set()
    send, facts, index, listener = {}, {}, [], None
    for pid, (stem, _) in sorted(ids.items()):
        series, number = pid.rpartition("-")[0], int(pid.rpartition("-")[2])
        row = {"id": pid, "series": series, **({"given": stem} if stem != pid else {})}
        if pid in filed and not args.replace:
            rows.append({**row, "result": "already filed"})
            continue
        if pid not in filed and series != "listener":
            rows.append({**row, "result": f"not judged on Actions: a {series} page is judged on its scan, its held copy and "
                                          "its ledger row from the first step, which only home has: run tools/file_typed_pages.py there"})
            continue
        fact = {"unchecked": [SOURCES] if corroborated(series) else []}
        if pid not in filed:
            if listener is None:
                import gale_listener as listener
            reading, said = listener_facts(number, listener, lambda: index or index.extend(listener.index(fetch=False, times=True)) or index)
            if reading is None:
                rows.append({**row, "result": said})
                continue
            fact = {"reading": reading, "unchecked": said + fact["unchecked"] + ([DELETED] if deleted_before(pid, reading["date"]) else [])}
        send[stem], facts[pid] = pid, fact
    return send, facts, rows


def pack(args, into):
    """Lay the branch's files in the folder `into`; the verdict rows of the pages not sent. SystemExit where a file may not go."""
    if args.labels:
        import file_typed_pages as typed
        args.readings = Path(tempfile.mkdtemp(prefix="labels-", dir=into.parent))
        if refused := typed.from_labels(args.labels, args.readings):
            raise SystemExit("\n".join(f"{stem}: {why}" for stem, why in refused.items()))
    folders = {"readings": args.readings, **({"looks": args.looks} if args.looks else {})}
    if faults := [why for folder in folders.values() for why in faults_of(folder)]:
        raise SystemExit("nothing was pushed; this repo is public, and these are not typed pages:\n" + "\n".join(faults))
    send, facts, rows = sort_pages(args)
    for name, folder in folders.items():
        for d in (p for p in folder.iterdir() if p.is_dir()):
            for p in d.iterdir():
                if form_of(p.name)[0] in send:
                    (into / name / d.name).mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(p, into / name / d.name / p.name)
    told = json.loads(args.told.read_text(encoding="utf-8")) if args.told else {}
    told = {pid: said for pid, said in told.items() if pid in facts}
    if why := told_faults(told):
        raise SystemExit("nothing was pushed: " + why)
    if facts:
        (into / "facts.json").write_text(json.dumps({
            "pages": {pid: {**fact, "stem": next(s for s, p in send.items() if p == pid)} for pid, fact in facts.items()},
            "told": told, "oneReader": args.one_reader, "replace": args.replace}, ensure_ascii=False, indent=1) + "\n",
            encoding="utf-8")
    return rows


# ------------------------------------------------------------ home: the branch, the run and its artifact

def git(*args, env=None):
    return subprocess.run(["git", *args], cwd=REPO, capture_output=True, text=True, check=True,
                          env={**os.environ, **(env or {})}).stdout.strip()


def push_branch(folder, branch):
    """Push the files of `folder` as `branch`'s one commit, which has no parent, by an index of its own."""
    with tempfile.TemporaryDirectory() as tmp:
        env = {"GIT_INDEX_FILE": str(Path(tmp) / "index"), "GIT_WORK_TREE": str(folder)}
        # --sparse: a worker's tree is a sparse checkout, whose git adds no path outside it
        subprocess.run(["git", "--git-dir", git("rev-parse", "--absolute-git-dir"), "add", "--sparse", "-A", "-f", "."],
                       cwd=folder, check=True, capture_output=True, env={**os.environ, **env})
        commit = git("commit-tree", git("write-tree", env=env), "-m", "Typed pages for a dry run")
    git("push", "-q", "--no-verify", "origin", f"{commit}:refs/heads/{branch}")


def drop_branch(branch):
    """Delete `branch`; said where it cannot be: typed text is not left public in silence."""
    try:
        git("push", "-q", "--no-verify", "origin", "--delete", branch)
    except subprocess.CalledProcessError as e:
        print(f"the branch {branch} is still there, delete it by hand: {e.stderr.strip()[-200:]}", file=sys.stderr)


def api(*args, **how):
    import cache_sync
    return cache_sync.gh(*args, **how)


def run_of(branch, runs=None):
    """The run the dispatch for `branch` started (its title names the branch), or None while GitHub lists none."""
    import cache_sync
    runs = runs or json.loads(api(f"repos/{cache_sync.REPO}/actions/workflows/{WORKFLOW}/runs?event=workflow_dispatch&per_page=30"))
    return next((r for r in runs["workflow_runs"] if r["display_title"].endswith(f" {branch}")), None)


def wait_for(branch, sleep=time.sleep):
    """The finished run of `branch`, or SystemExit when none finishes in WAIT_S."""
    import cache_sync
    run = None
    for _ in range(WAIT_S // ASK_S):
        sleep(ASK_S)
        run = json.loads(api(f"repos/{cache_sync.REPO}/actions/runs/{run['id']}")) if run else run_of(branch)
        if run and run["status"] == "completed":
            return run
    raise SystemExit(f"no verdict in {WAIT_S // 60} minutes: {run['html_url'] if run else 'GitHub lists no run'}")


def fetch(run, into):
    """Unpack the verdicts of `run` in the folder `into`."""
    import cache_sync
    said = json.loads(api(f"repos/{cache_sync.REPO}/actions/runs/{run['id']}/artifacts"))
    art = next((a for a in said["artifacts"] if a["name"] == "typed-verdicts" and not a["expired"]), None)
    if not art:
        raise SystemExit(f"the run left no verdicts ({run['conclusion']}): {run['html_url']}")
    with tempfile.TemporaryFile() as tmp:
        api(f"repos/{cache_sync.REPO}/actions/artifacts/{art['id']}/zip", out=tmp, timeout=cache_sync.DOWNLOAD_TIMEOUT)
        tmp.seek(0)
        with zipfile.ZipFile(tmp) as z:
            z.extractall(into)


def send(folder, branch, got):
    """Have the pages in `folder` judged by way of `branch`, which is gone at the end however it ends; the verdicts in `got`."""
    import gitio
    try:
        push_branch(folder, branch)
        if why := gitio.start_workflow(WORKFLOW, REPO, branch=branch):
            raise SystemExit(f"the workflow did not start: {why}")
        fetch(wait_for(branch), got)
    finally:
        drop_branch(branch)


def bring(got, args, rows, asked):
    """Write the artifact's folder `got` and home's own `rows` to --out, --show and <out>.differ. A page of `asked` ({id:
    stem}) the runners gave no row for says so. The tally."""
    import json_merge
    back = {r["id"]: r for r in map(json.loads, (got / "verdicts.jsonl").read_text(encoding="utf-8").splitlines())} \
        if (got / "verdicts.jsonl").exists() else {}
    lost = [{"id": pid, "series": pid.rpartition("-")[0], "result": "not judged on Actions: its runner gave no verdict"}
            for pid in asked if pid not in back]
    rows = sorted([*rows, *back.values(), *lost], key=lambda r: r["id"])
    for name, folder in (("differ", args.out.with_name(args.out.name + ".differ")), ("show", args.show)):
        if folder:
            folder.mkdir(parents=True, exist_ok=True)
            for p in sorted((got / name).glob("*")) if (got / name).is_dir() else ():
                shutil.copyfile(p, folder / p.name)
    json_merge.write_atomic(args.out, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    for r in rows:
        print(r["id"], r["result"])
    return collections.Counter(r["result"].split(":")[0] for r in rows)


def home(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--readings", type=Path)
    ap.add_argument("--labels", type=Path, action="append")
    ap.add_argument("--looks", type=Path)
    ap.add_argument("--numbers", type=Path)
    ap.add_argument("--told", type=Path)
    ap.add_argument("--series", action="append")
    ap.add_argument("--one-reader", action="store_true")
    ap.add_argument("--replace", action="store_true")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--show", type=Path)
    ap.add_argument("--pack", type=Path, help=argparse.SUPPRESS)  # pack() alone, in a process of its own
    args = ap.parse_args(argv)
    if bool(args.readings) == bool(args.labels):
        ap.error("give --readings or --labels")
    if args.pack:
        rows = pack(args, args.pack)
        (args.pack.parent / "rows.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
        return 0
    with tempfile.TemporaryDirectory(prefix="typed-dry-") as tmp:
        folder, got = Path(tmp) / "branch", Path(tmp) / "got"
        folder.mkdir()
        got.mkdir()
        # what a page needs is read by the filer's modules, ~100 MB: they are gone before the wait
        if rc := subprocess.run([sys.executable, __file__, *argv, "--pack", str(folder)]).returncode:
            return rc
        rows, asked = json.loads((Path(tmp) / "rows.json").read_text(encoding="utf-8")), {}
        if (folder / "facts.json").exists():
            asked = json.loads((folder / "facts.json").read_text(encoding="utf-8"))["pages"]
            branch = f"typed-dry/{datetime.datetime.now(datetime.UTC):%Y%m%d-%H%M%S}-{os.getpid()}"
            print(f"{len(asked)} pages go on {branch}", flush=True)
            send(folder, branch, got)
        tally = bring(got, args, rows, asked)
    print(f"{sum(tally.values())} typed pages: {dict(tally)}")
    return 0


# ------------------------------------------------------------ the runner

def shards_of(pages):
    """[[id]]: the pages dealt over the runners, as many as they fill."""
    n = min(SHARDS, max(1, -(-len(pages) // PAGES_A_SHARD)))
    return [sorted(pages)[k::n] for k in range(n)]


def facts_in(folder):
    """facts.json of the branch's checkout `folder`, its typed files looked at again; SystemExit where one is none."""
    if faults := [why for name in ("readings", "looks") if (folder / name).is_dir() for why in faults_of(folder / name)]:
        raise SystemExit("not typed pages:\n" + "\n".join(faults))
    return json.loads((folder / "facts.json").read_text(encoding="utf-8"))


def judge(folder, shard, out):
    """Run the filer over the pages of part `shard`, each Listener's facts standing where its stored reading does at home."""
    facts = facts_in(folder)
    pages = {pid: facts["pages"][pid] for pid in shards_of(facts["pages"])[shard]}
    import downloads
    out.mkdir(parents=True, exist_ok=True)
    store = downloads.LISTENER / "gale"
    store.mkdir(parents=True, exist_ok=True)
    for pid, page in pages.items():
        if page.get("reading"):
            (store / f"{pid}.json").write_text(json.dumps({**page["reading"], "clues": {}, "verdict": {}}), encoding="utf-8")
    stems = {page["stem"] for page in pages.values()}
    with tempfile.TemporaryDirectory() as tmp:
        mine = Path(tmp)
        for name in ("readings", "looks"):
            (mine / name).mkdir()
            for p in (folder / name).glob("*/*") if (folder / name).is_dir() else ():
                if form_of(p.name)[0] in stems:
                    (mine / name / p.parent.name).mkdir(exist_ok=True)
                    shutil.copyfile(p, mine / name / p.parent.name / p.name)
        (mine / "told.json").write_text(json.dumps(facts["told"]), encoding="utf-8")
        (mine / "away.json").write_text(json.dumps({pid: page["unchecked"] for pid, page in pages.items()}), encoding="utf-8")
        # a stem that names its day files under the number home knew it by
        (mine / "numbers.tsv").write_text("page\tnumber_printed\n" + "".join(
            f"{page['stem']}\t{pid.rpartition('-')[2]}\n" for pid, page in pages.items()), encoding="utf-8")
        import file_typed_pages
        file_typed_pages.main(["--readings", str(mine / "readings"), "--looks", str(mine / "looks"), "--told", str(mine / "told.json"),
                               "--numbers", str(mine / "numbers.tsv"), "--away", str(mine / "away.json"),
                               "--out", str(out / "verdicts.jsonl"), "--show", str(out / "show"),
                               *(["--one-reader"] if facts["oneReader"] else []), *(["--replace"] if facts["replace"] else [])])
    (out / "verdicts.jsonl.differ").rename(out / "differ")


def merge(parts, out):
    """Join the runners' folders under `parts` in `out`. Two pages of one series and day, which one run holds apart by
    itself, may have gone to two runners: the later id is held here as it is there. A lone runner's files lie in
    `parts` itself: the download gives one artifact no folder."""
    rows, taken = {}, {}
    for part in [parts, *sorted(p for p in parts.iterdir() if p.is_dir())]:
        for line in (part / "verdicts.jsonl").read_text(encoding="utf-8").splitlines() if (part / "verdicts.jsonl").exists() else ():
            row = json.loads(line)
            rows[row["id"]] = row
        for name in ("show", "differ"):
            (out / name).mkdir(parents=True, exist_ok=True)
            for p in (part / name).glob("*") if (part / name).is_dir() else ():
                shutil.copyfile(p, out / name / p.name)
    for pid in sorted(rows):
        row, day = rows[pid], str(rows[pid].get("date"))[:10]
        if (out / "show" / f"{pid}.json").exists() and row.get("date") and "changed" not in row:
            if why := integrity_dates.day_refusal(pid, day, taken.setdefault((row["series"], day), pid)):
                row["result"] = why
                (out / "show" / f"{pid}.json").unlink()
    (out / "verdicts.jsonl").write_text("".join(json.dumps(rows[pid], ensure_ascii=False) + "\n" for pid in sorted(rows)),
                                        encoding="utf-8")


def main(argv):
    if argv[:1] == ["plan"]:
        print(json.dumps(list(range(len(shards_of(facts_in(Path(argv[1]))["pages"]))))))
    elif argv[:1] == ["judge"]:
        judge(Path(argv[1]), int(argv[2]), Path(argv[3]))
    elif argv[:1] == ["merge"]:
        merge(Path(argv[1]), Path(argv[2]))
    else:
        return home(argv)
    return 0


if __name__ == "__main__":
    import reader_env
    reader_env.enter()
    sys.exit(main(sys.argv[1:]))
