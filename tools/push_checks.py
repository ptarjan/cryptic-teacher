#!/usr/bin/env python3
"""The checks tools/push_checked.sh runs on the files its unpushed commits change, before it pushes them.

    python3 tools/push_checks.py [BASE]     # BASE default origin/master; exit 1 names what would turn CI red

Each is a CI test's own rule, asked of those files alone, at HEAD (the causes that turned master red most often in
the week to 2026-12-24, tools/ci_reds.py):

  * no commit adds or changes a picture, any other binary, or a long stretch of encoded bytes, but for the few files
    tools/picture_guard.py allows (its `banned`; asked of every commit, as each stays public);
  * no commit takes back what others pushed (files set to older bytes, new files deleted, new table rows gone), as one
    from a stale index does, unless its message names the commits undone (tools/clobber_guard.py's taken_back; not asked
    in a workflow, whose clone nobody shares: CI looks after the push);
  * no lint suppression comment in a changed .py (tools/no_noqa.sh, as tests/test_no_noqa.sh asks it);
  * a changed tests/test_*.py calls the tests it defines (tests/test_tests_are_called.py);
  * the SOURCE_CLUE_WRONG and SOURCE_ANSWER_WRONG rows of a changed puzzle, and the rows added or edited, hold
    against the puzzle file and sit in their own shard (tests/_source_rows.py);
  * a changed puzzle says truly where it and its answers came from, `solutions.origin` included
    (tools/provenance.py's check);
  * a changed puzzle names its setter where its series prints one on every puzzle (the SETTER check of
    tools/puzzle_integrity.py);
  * a changed puzzle leaves no clues-only copy of itself behind (tools/integrity_audit.py's FILED);
  * a commit titled "File <id>" leaves that puzzle in the repo (a file never staged is not in the commit, and
    its clues-only record may have gone with it: book-9015, 31 Dec 2026);
  * a newly filed or re-dated puzzle is dated between the puzzles numbered next below and above it (the DATE check
    of tools/puzzle_integrity.py, neighbours only);
  * a changed puzzle has the shape and key order of tools/data/puzzle.schema.json (tools/puzzle_schema.py's validate);
  * a changed annotated puzzle has no error of `validate_annotations.py --deploy`, and no wordplay `at` that a clue
    text change left behind (change clue text with definitions.set_clue_text); in a push of more than
    VALIDATE_ALL_UP_TO annotated puzzles, only those whose clue text or linked answers changed are asked;
  * a changed web/app/ breaks no module rule the site build refuses (tools/web_build.js --check);
  * a changed .py or .sh under tools/, tests/ or sync/:
      - parses (a .py);
      - binds no name of a module it imports to something else and then uses it as the module;
      - has no `| grep -q` under pipefail, and a test that copies tools/ modules into a scratch tree copies what
        they import (tools/code_checks.py);
      - imports no POSIX-only module at the top of a module the Windows OCR desktop can reach
        (tests/test_ocr_remote.py);
      - holds no OCR text fix outside the central modules (tests/test_ocr_text_central.py);
  * a push that adds a module of tools/, or changes what one imports, leaves each with a layer and importing only what
    that may (tests/_layers.py): eight times master went red on it on 30 Dec 2026.

Only what BASE did not already have wrong is refused.

    python3 tools/push_checks.py --hold BASE TIP     # tools/push_puzzle_commit.sh, at each push
    python3 tools/push_checks.py --quick BASE TIP    # --hold, but for puzzles the validator has not answered for in this push
    python3 tools/push_checks.py --arrived BASE TIP ASKED    # exit 1: ask --hold again

Refuses nothing whole: the scan filer and the hint burn would stall on a failed push, and drop or set aside the
commit. Run in the repo being pushed, it judges TIP against BASE and puts commits on top of TIP (the commits
themselves are left as they are, so their trees still know them as published, but where one holds a picture):

  * what picture_guard bans is taken out, and the commits are pushed as one, so that none of them holds it;
  * a clue set back to the raw reading its source_clue_wrong row corrects keeps the printed text (the full check
    refuses it instead);
  * a `seeClue` stamp a later edit left stale is cleared;
  * a changed puzzle that still has a validator or schema error BASE did not is put back as BASE has it;
  * a correction row the push adds or edits that does not hold is taken back to what BASE has. A row nobody
    edited, whose puzzle the push changed from under it, is only named: the puzzle is finished work and the row
    a correction, so neither is taken out.

Prints the commit to push, then a line per thing held or named. The validator is most of the work, and its answer on a
puzzle hangs on that puzzle alone: each is kept for the push's next ask, and a slow ask says what took the time
(tools/push_record.py).
"""
import ast
import collections
import functools
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import clobber_guard
import drop_credit
import gitio
import picture_guard
import push_record

ROOT = Path(__file__).resolve().parent.parent
TABLES = ("source_clue_wrong", "source_answer_wrong")
#: The commit judged.
HEAD = "HEAD"
#: The repository git is asked: this file's own, but for --hold, which is run in the pusher's.
REPO = ROOT
IN_ACTIONS = bool(os.environ.get("GITHUB_ACTIONS"))
#: A row that says wrong: what, the row as judged, the row BASE has (either None when absent), and its shard.
Fault = collections.namedtuple("Fault", "problems row was shard")
#: Python's POSIX-only modules: the OCR desktop is Windows.
POSIX_ONLY = {"fcntl", "termios", "pwd", "grp", "resource"}
#: A push of more annotated puzzles than this has only those whose clue text it changed validated: each takes 0.3 to
#: 1 s, so 400 would hold a push for minutes.
VALIDATE_ALL_UP_TO = 40
#: An import statement read off its line: (indent, the `from` module, the `import` list). Scanning the text
#: is 30 times as fast as parsing the desktop's 230 modules, and finds the same reach.
IMPORT = re.compile(r"^([ \t]*)(?:from[ \t]+(\w+)[\w.]*[ \t]+import\b|import[ \t]+([\w.]+(?:[ \t]+as[ \t]+\w+)?"
                    r"(?:[ \t]*,[ \t]*[\w.]+(?:[ \t]+as[ \t]+\w+)?)*))", re.MULTILINE)


#: What a commit named by its full id holds, which never changes: {(repo, commit): {path: bytes, None for no file}} and
#: {(repo, commit, series): the names of its puzzle files}. The checks ask for the same few files again and again, and on
#: a loaded machine each git took 1 to 6 s, most of a --hold's time (12-29).
_BLOBS = collections.defaultdict(dict)
_LISTED = {}
COMMIT_ID = re.compile(r"[0-9a-f]{40}")


def git(*args, **how):
    return gitio.out(*args, repo=REPO, **{"text": False, **how})


def blobs(rev, paths):
    """{path: bytes} of those of `paths` that commit `rev` holds, read by one git, and once where `rev` is a full id."""
    paths = sorted(set(paths))
    held = _BLOBS[str(REPO), rev] if COMMIT_ID.fullmatch(rev) else {}
    todo = [p for p in paths if p not in held]
    held.update(zip(todo, gitio.blobs([f"{rev}:{p}" for p in todo], repo=REPO)))
    return {p: held[p] for p in paths if held[p] is not None}


def series_files(rev, series):
    """The names of the files under puzzles/<series>/ in commit `rev`."""
    key = str(REPO), rev, series
    if key in _LISTED:
        return _LISTED[key]
    names = git("ls-tree", "-r", "--name-only", rev, f"puzzles/{series}/", text=True).splitlines()
    if COMMIT_ID.fullmatch(rev):
        _LISTED[key] = names
    return names


def noqa_problems(py):
    done = subprocess.run(["bash", "tools/no_noqa.sh", HEAD, *py], cwd=ROOT, check=False, capture_output=True, text=True)
    return [] if done.returncode == 0 else [done.stdout.strip() or done.stderr.strip()]


def module_faults(rev):
    """What the site build would refuse of web/app/ at `rev`."""
    with tempfile.TemporaryDirectory() as root:
        for path, text in blobs(rev, git("ls-tree", "-r", "--name-only", rev, "--", "web/app", text=True).split()).items():
            file = Path(root, path)
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(text)
        done = subprocess.run(["node", str(ROOT / "tools/web_build.js"), "--check", root], check=False,
                              capture_output=True, text=True)
    if done.returncode:   # a module missing, or one that does not parse
        return [next((x for x in done.stderr.splitlines() if "Error" in x), "tools/web_build.js --check failed")]
    return done.stdout.split("\n")[:-1] if done.stdout.strip() else []


def module_problems(base):
    if not (now := module_faults(HEAD)):
        return []
    return [f"{fault} (the site build refuses it)" for fault in new_only(now, module_faults(base))]


def taken_back_problems(commits):
    """What the unpushed `commits` take back of others' work. Not asked under GitHub Actions: a job's clone is its own,
    and a refusal there would stop every later run of it."""
    if IN_ACTIONS:
        return []
    return [clobber_guard.refusal(*found) for found in clobber_guard.taken_back(REPO, commits, HEAD)]


def uncalled_problems(tests):
    import test_tests_are_called
    out = []
    for path, source in blobs(HEAD, tests).items():
        if dead := test_tests_are_called.uncalled(source.decode("utf-8")):
            out.append(f"{path}: nothing calls {', '.join(dead)}; end it with "
                       '`if __name__ == "__main__": _calls.run(globals())` (tests/_calls.py)')
    return out


def texts(rev, paths):
    return {p: b.decode("utf-8", "replace") for p, b in blobs(rev, paths).items()}


def scripts(rev):
    """{path: text} of the modules of tools/ and the shell scripts of tools/ and tests/ at `rev`."""
    names = git("ls-tree", "-r", "--name-only", rev, "tools/", "tests/", text=True).splitlines()
    return texts(rev, [n for n in names if n.endswith(".sh") or re.fullmatch(r"tools/[^/]+\.py", n)])


def parsed_imports(source):
    """The modules `source` imports anywhere in it."""
    names = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            names |= {a.name.split(".")[0] for a in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            names.add(node.module.split(".")[0])
    return names


def line_imports(source, top=False):
    """The same, read off the lines; with `top`, only the unindented ones."""
    names = set()
    for indent, module, listed in IMPORT.findall(source):
        if not (top and indent):
            names |= {module} if module else {part.split()[0].split(".")[0] for part in listed.split(",")}
    return names


def desktop_calls(source):
    """The "module.function" entries of the CALLS table in ocr_remote.py's `source`."""
    for node in ast.parse(source).body:
        if isinstance(node, ast.Assign) and any(getattr(t, "id", "") == "CALLS" for t in node.targets):
            return [v.value for v in node.value.values if isinstance(v, ast.Constant)]
    return []


def desktop_reach(read, calls, imports=parsed_imports):
    """The tools/ modules the OCR desktop's serve path can import: each import statement, in a function or
    not, followed from ocr_remote and the modules `calls` names. `read(module)` is the module's source, or
    None when tools/ has no such module."""
    reach, todo = set(), ["ocr_remote", *(c.split(".")[0] for c in calls)]
    while todo:
        module = todo.pop()
        if module in reach or (source := read(module)) is None:
            continue
        reach.add(module)
        todo += imports(source)
    return reach


def desktop_posix(files):
    reach = desktop_reach(lambda m: files.get(f"tools/{m}.py"), desktop_calls(files["tools/ocr_remote.py"]),
                          line_imports)
    return [f"tools/{m}.py: imports {name} at the top, and the OCR desktop (Windows) can import this module: "
            "import it where it is used"
            for m in sorted(reach) for name in sorted(line_imports(files[f"tools/{m}.py"], top=True) & POSIX_ONLY)]


def shadowed(tree):
    """{name: line} of the modules `tree` imports, binds to something else at its top level (the line), and
    still uses as the module: any `name.x` for a def or class, one below the line for an assignment."""
    imports, bound, defined = collections.defaultdict(list), {}, set()

    def walk(nodes):
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                bound.setdefault(node.name, node.lineno)
                defined.add(node.name)
                continue
            if isinstance(node, (ast.ExceptHandler, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp,
                                 ast.GeneratorExp)):
                continue
            if isinstance(node, ast.Import):
                for a in node.names:
                    imports[a.asname or a.name.split(".")[0]].append(node.lineno)
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                bound.setdefault(node.id, node.lineno)
            walk(ast.iter_child_nodes(node))

    walk(tree.body)
    found = {}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name)):
            continue
        name, at = node.value.id, node.lineno
        if name in imports and name in bound and (name in defined or at > bound[name]
                                                  and not any(bound[name] < i <= at for i in imports[name])):
            found[name] = bound[name]
    return found


def new_only(now, was):
    """Those of the messages `now` that `was` has none like, line numbers aside."""
    def bare(message):
        return re.sub(r":\d+\b", "", message, count=1)

    had = collections.Counter(map(bare, was))
    out = []
    for message in now:
        if had[bare(message)]:
            had[bare(message)] -= 1
        else:
            out.append(message)
    return out


def script_problems(base, changed):
    """What the changed scripts have wrong at HEAD that BASE had not, one line each."""
    import code_checks
    import test_ocr_text_central as central

    paths = [p for p in changed if p.endswith((".py", ".sh")) and p.startswith(("tools/", "tests/", "sync/"))]
    now, was = texts(HEAD, paths), texts(base, paths)
    problems = []
    trees = {}
    for path, source in now.items():
        if not path.endswith(".py"):
            continue
        try:
            trees[path] = ast.parse(source)
        except SyntaxError as err:
            problems.append(f"{path}:{err.lineno}: syntax error: {err.msg}")
    def before(path):
        try:
            return ast.parse(was.get(path, ""))
        except SyntaxError:
            return ast.parse("")

    for path, tree in trees.items():
        if found := shadowed(tree):
            had = shadowed(before(path))
            problems += [f"{path}:{line}: `{name}` is a module this file imports, bound here to something else "
                         "and still used as the module; rename one"
                         for name, line in found.items() if name not in had]
        if path.startswith("tools/") and path.count("/") == 1:
            name = path.split("/")[1]
            if found := central.unlisted(name, now[path])[0]:
                found = new_only(found, central.unlisted(name, was[path])[0] if before(path).body else [])
            problems += [f"{hit} -- an OCR text fix belongs in tools/clue_text.py; a key or typography is listed "
                         "in ALLOWED of tests/test_ocr_text_central.py" for hit in found]

    def shell(files):
        return code_checks.check_pipefail_grep({p: t for p, t in files.items() if p.endswith(".sh")})

    problems += new_only(shell(now), shell(was))

    # The two that read other files than the changed ones: only when the change can have moved their answer.
    moved = any(set(IMPORT.findall(now[p])) != set(IMPORT.findall(was.get(p, "")))
                for p in trees if p.startswith("tools/") and p.count("/") == 1)
    whole = []
    if moved or any(code_checks.SHELL_TEST.fullmatch(p) for p in now):
        whole.append(code_checks.check_copies)
    if moved or "tools/ocr_remote.py" in trees:
        whole.append(desktop_posix)
    if whole:
        head = scripts(HEAD)
        found = [(check, check(head)) for check in whole]
        if any(lines for _, lines in found):
            old = scripts(base)
            problems += [line for check, lines in found if lines for line in new_only(lines, check(old))]
    return problems


def puzzle_paths(rev, ids, near=()):
    """{puzzle id: its path in `rev`} for those of `ids` that have one file there. The paths `near` are looked at first:
    a series' folders are listed only for a puzzle at none of them."""
    found = {Path(p).stem: p for p in blobs(rev, [p for p in near if p.startswith("puzzles/") and p.endswith(".json")
                                                  and Path(p).stem in ids])}
    for series in sorted({pid.rsplit("-", 1)[0] for pid in ids if pid not in found}):
        for name in series_files(rev, series):
            found[name.rsplit("/", 1)[-1].removesuffix(".json")] = name
    return {pid: found[pid] for pid in ids if pid in found}


def ledger_faults(base, first, changed, head):
    """(misfiled, {(table, "puzzle/entry"): Fault}): what the rows a push answers for say wrong at `head` that they
    did not at `base`; `first` is the commit its own edits start from."""
    import sharded_table

    ids = {Path(p).stem for p in changed if p.startswith("puzzles/") and p.endswith(".json")}
    shards = {f"tools/data/{table}/{sharded_table.shard_of(pid)}.json" for table in TABLES for pid in ids}
    edited_shards = [p for p in changed if any(p.startswith(f"tools/data/{t}/") for t in TABLES)]
    read = {rev: {p: json.loads(b) for p, b in blobs(rev, shards | set(edited_shards)).items()}
            for rev in (head, base, first)}
    misfiled = [{f"{p.split('/')[2]} {key}: filed in shard {Path(p).stem}, not its own"
                 for p in edited_shards for key in read[rev].get(p, {})
                 if sharded_table.shard_of(key) != Path(p).stem} for rev in (head, base)]
    # A row only moved to another shard is not an edit: all of a table is not judged again when it is re-cut.
    at = {rev: {(p.split("/")[2], key): (p, row) for p, rows in read[rev].items() for key, row in rows.items()}
          for rev in (head, base, first)}
    keys = {k for k, (p, row) in at[head].items()
            if k[1].split("/")[0] in ids or (p in edited_shards and at[first].get(k, (None, None))[1] != row)}
    new_misfiled = misfiled[0] - misfiled[1]
    if not keys:
        return new_misfiled, {}
    import _source_rows

    pids = {key.split("/")[0] for _, key in keys}

    def judged(rev):
        # Its own paths: a puzzle the push deleted or renamed is still there at `base`.
        paths = puzzle_paths(rev, pids, changed)
        files = blobs(rev, paths.values())
        puzzles = {pid: json.loads(files[path]) for pid, path in paths.items() if path in files}
        problems = {}
        for table, key in keys & at[rev].keys():
            pid, eid = key.split("/")
            rule = _source_rows.clue_problems if table == "source_clue_wrong" else _source_rows.answer_problems
            if found := rule(pid, [(eid, tuple(at[rev][table, key][1]))], puzzles.get(pid)):
                problems[table, key] = set(found)
        return problems

    now, had = judged(head), judged(base)
    return new_misfiled, {k: Fault(sorted(found), at[head][k][1], at[base].get(k, (None, None))[1], at[head][k][0])
                          for k, problems in now.items() if (found := problems - had.get(k, set()))}


def ledger_problems(base, first, changed):
    """The rows' new faults at HEAD, one line each."""
    misfiled, faults = ledger_faults(base, first, changed, HEAD)
    return sorted(misfiled | {f"{table} {p}" for (table, _), f in faults.items() for p in f.problems})


def puzzle_problems(base, changed, check, head=None):
    """What `check(puzzle)` finds wrong in the changed puzzles at `head` (HEAD) that it did not at `base`, a line each."""
    def findings(source):
        puzzle = json.loads(source) if source else None
        return check(puzzle) if isinstance(puzzle, dict) and "entries" in puzzle else []

    puzzles = [p for p in changed if p.startswith("puzzles/") and p.endswith(".json")]
    now = {path: found for path, source in blobs(head or HEAD, puzzles).items() if (found := findings(source))}
    # By id, so a puzzle moved to another year's folder is held against its old file.
    paths = puzzle_paths(base, {Path(p).stem for p in now}, changed)
    old = blobs(base, paths.values())
    return [f"{path}: {finding}" for path, found in sorted(now.items())
            for finding in new_only(found, findings(old.get(paths.get(Path(path).stem))))]


def provenance_problems(base, changed):
    """What the changed puzzles' provenance says wrong at HEAD that it did not at `base`, one line each."""
    import provenance

    return puzzle_problems(base, changed, provenance.check)


def setter_problems(base, changed):
    """The changed puzzles whose byline is missing or no name at HEAD and was not so at `base`, one line each: CI's
    SETTER check (puzzle_integrity.py). --hold does not ask it: a puzzle is never held out for its byline."""
    import puzzle_integrity

    def check(puzzle):
        flags = []
        puzzle_integrity.check_setter(puzzle, flags)
        return [f"{kind} {text}" for kind, _, text in flags]

    return puzzle_problems(base, changed, check)


def date_problems(base, changed, head=None):
    """The newly filed or re-dated puzzles whose date at `head` (HEAD) does not fall between those of the dated puzzles
    numbered next below and above them there: CI's DATE check (puzzle_integrity.py), asked of the neighbours alone."""
    import integrity_dates
    import series as series_meta

    head = head or HEAD

    def day_of(source):
        puzzle = json.loads(source) if source else None
        return integrity_dates.date_of(puzzle) if isinstance(puzzle, dict) else None

    puzzles = blobs(head, [p for p in changed if p.startswith("puzzles/") and p.endswith(".json")])
    days = {path: day for path, source in puzzles.items() if (day := day_of(source))}
    paths = puzzle_paths(base, {Path(p).stem for p in days}, changed)
    old = blobs(base, paths.values())
    listed, lines = {}, []
    for path, day in sorted(days.items()):
        pid = Path(path).stem
        series, number = series_meta.parse_id(pid)
        if (day == day_of(old.get(paths.get(pid))) or series_meta.is_book(series)
                or series_meta.is_special(series, number)):
            continue
        if series not in listed:
            names = series_files(head, series)
            listed[series] = {series_meta.parse_id(Path(n).stem)[1]: n for n in names if n.endswith(".json")}
        run = integrity_dates._numbering(series, number)
        others = sorted(n for n in listed[series] if n != number and not series_meta.is_special(series, n)
                        and integrity_dates._numbering(series, n) == run)

        def nearest(numbers):
            for n in numbers:
                found = day_of(blobs(head, [listed[series][n]]).get(listed[series][n]))
                if found and not integrity_dates.is_out_of_order(f"{series}-{n}", found):
                    return n, found, f"{series}-{n}"
            return None

        def jumbo(who, _day):
            at = listed[series][series_meta.parse_id(who)[1]]
            return integrity_dates.is_jumbo(json.loads(blobs(head, [at])[at]))

        flags = integrity_dates.order_flags(day, pid, nearest(n for n in reversed(others) if n < number),
                                            nearest(n for n in others if n > number), jumbo)
        lines += [f"{path}: {flag} {finding}" for flag, _, finding in flags]
    return lines


def twin_problems(base, changed, head=None):
    """The changed puzzles whose clues-only copy `head` still holds, unless BASE already held both."""
    import drop_clues_only_twin

    head = head or HEAD
    puzzles = blobs(head, [p for p in changed if p.startswith("puzzles/") and p.endswith(".json")])
    twins = {p: drop_clues_only_twin.twin_of(p).as_posix() for p in puzzles}
    now = blobs(head, twins.values())
    if not now:
        return []
    import integrity_audit

    had, paths = blobs(base, now), puzzle_paths(base, {Path(p).stem for p in puzzles}, changed)
    return [f"{p}: {t} is its clues-only copy: drop it (tools/drop_clues_only_twin.py {p})"
            for p, t in sorted(twins.items())
            if t in now and Path(p).stem not in integrity_audit.KEPT_TWINS
            and not (t in had and Path(p).stem in paths)]


#: How the title of a commit that files a puzzle opens; "File listener-1's kept answers" is not one.
FILES_ONE = re.compile(r"File ([a-z][a-z0-9-]*-\d+)(?![\w'’-])")


def unfiled_problems(base):
    """The unpushed commits titled "File <id>" whose puzzle is not at HEAD."""
    titles = git("log", "--no-merges", "--format=%s", f"{base}..{HEAD}", text=True).splitlines()
    ids = sorted({m[1] for t in titles if (m := FILES_ONE.match(t))})
    held = puzzle_paths(HEAD, ids) if ids else {}
    return [f"{pid}: a commit is titled \"File {pid}\" and holds no such puzzle: `git add` its file and amend"
            for pid in ids if pid not in held]


def schema_problems(base, changed, head=None):
    """Where the changed puzzles depart at `head` from the schema, key order included, and did not at `base`."""
    import puzzle_schema

    return puzzle_problems(base, changed, puzzle_schema.validate, head)


def clue_texts(node):
    """Every clue's text in the puzzle `node`."""
    if isinstance(node, dict):
        clue = node.get("clue")
        if isinstance(clue, dict) and isinstance(clue.get("text"), str):
            yield clue["text"]
        node = list(node.values())
    if isinstance(node, list):
        for child in node:
            yield from clue_texts(child)


def linked_shape(puzzle):
    """What a puzzle's hints hang on besides themselves: its clue texts and linked answers."""
    import groups
    return list(clue_texts(puzzle)), [[h.get("group") for h in groups.clues_of(e)]
                                      for e in puzzle.get("entries") or ()]


def annotation_problems(base, changed, head=None):
    """What the changed annotated puzzles have wrong at `head` (HEAD) that they had not at `base`, one line each: the errors
    of `validate_annotations.py --deploy`, as CI runs it, and each wordplay `at` that no longer holds its words."""
    puzzles = [p for p in changed if p.startswith("puzzles/") and p.endswith(".json")]
    now = {p: b for p, b in blobs(head or HEAD, puzzles).items() if b'"annotation"' in b}
    if not now:
        return []
    paths = puzzle_paths(base, {Path(p).stem for p in now}, changed)
    old = blobs(base, paths.values())
    if len(now) > VALIDATE_ALL_UP_TO:
        def edited(path, source):
            was = old.get(paths.get(Path(path).stem))
            return was is not None and linked_shape(json.loads(source)) != linked_shape(json.loads(was))

        now = {p: b for p, b in now.items() if edited(p, b)}
    return [f"{path}: {finding} -- change clue text with definitions.set_clue_text (tools/definitions.py), "
            "which carries the offsets"
            for path, source in sorted(now.items()) for stem in [Path(path).stem]
            for finding in push_record.once(stem, validator_findings, stem, source, old.get(paths.get(stem)))]


@functools.cache
def validator():
    """(validate_annotations, its backlog), loaded where a puzzle has to be asked: a second or two of work."""
    import validate_annotations as va

    return va, va.load_backlog()


def validator_findings(stem, source, was):
    """What the validator finds wrong in the puzzle file `source` and not in `was`, the file it replaces (None: none)."""
    va, allowed = validator()

    def findings(puzzle, allowed):
        """(errors, {backlog field: clues short of it})"""
        annotated, errors, warnings = va.validate_puzzle(puzzle, corpus=True)
        if annotated:
            errors += va.backlog_errors(stem, warnings, allowed, va.style_profile.of(puzzle))
        errors += [w for w in warnings if w.endswith(va.STALE_OFFSET)]
        # A message quotes the clue: an edit to the text must not make an old fault look new.
        for text in clue_texts(puzzle):
            errors = [e.replace(repr(text), "the clue") for e in errors]
        return errors, va.count_backlog(warnings)

    found = findings(json.loads(source), allowed)[0]
    if not found or not was:
        return found
    had, counts = findings(json.loads(was), allowed)
    # A puzzle may stay as short of a backlog field as `base` left it, over its allowance or not.
    raised = {f: {**held, stem: max(held.get(stem, 0), counts.get(f, 0))} for f, held in allowed.items()}
    return new_only(findings(json.loads(source), raised)[0], had)


def tree_with(tree, files):
    """The id of the git tree `tree` (None: an empty one) with each {path in it: bytes} of `files` written, or removed
    where None; None when that leaves nothing. Only the folders on the way are read and written: an index of the whole
    repository is tens of MB, written again for each file."""
    entries = {}
    for line in git("ls-tree", "-z", tree).split(b"\0")[:-1] if tree else ():
        meta, name = line.split(b"\t", 1)
        entries[name] = meta
    inside = collections.defaultdict(dict)
    for path, data in files.items():
        name, _, rest = path.partition("/")
        if rest:
            inside[name.encode()][rest] = data
        elif data is None:
            entries.pop(name.encode(), None)
        else:
            entries[name.encode()] = b"100644 blob " + git("hash-object", "-w", "--stdin", input=data).strip()
    for name, below in inside.items():
        held = entries.pop(name, b"")
        if made := tree_with(held.split()[2].decode() if held.startswith(b"040000 ") else None, below):
            entries[name] = b"040000 tree " + made.encode()
    if not entries:
        return None
    return git("mktree", "-z", input=b"".join(meta + b"\t" + name + b"\0" for name, meta in entries.items())).decode().strip()


def commit_files(tip, files, message):
    """A commit on `tip` with each {path: bytes} of `files` written, or removed where None."""
    tree = tree_with(git("rev-parse", f"{tip}^{{tree}}", text=True).strip(), files)
    return git("commit-tree", tree, "-p", tip, "-m", message, text=True).strip()


def mended(tip, changed):
    """{path: bytes} of the changed puzzles at `tip` that a push rewrites and takes out: keys out of the schema's order
    (a writer that started before the schema gained a key), put in puzzle_schema.order(); and a `seeClue` stamp that a
    later edit (a new group, a reread clue) left stale, cleared (see_clue.drop_stale)."""
    import json_merge
    import puzzle_schema

    out = {}
    puzzles = [p for p in changed if p.startswith("puzzles/") and p.endswith(".json")]
    for path, source in blobs(tip, puzzles).items():
        puzzle = json.loads(source)
        if not isinstance(puzzle, dict) or "entries" not in puzzle:
            continue
        ids = []
        if b'"seeClue"' in source:
            import see_clue

            if ids := see_clue.drop_stale(puzzle):
                print(f"push_checks: {path}: stale seeClue cleared on {', '.join(ids)}", file=sys.stderr)
        ordered = puzzle_schema.order(puzzle)
        # Compared as text: two dicts in different key order are equal.
        if reordered := json.dumps(ordered) != json.dumps(puzzle):
            print(f"push_checks: {path}: keys put in the schema's order", file=sys.stderr)
        if ids or reordered:
            out[path] = json_merge.puzzle_text(ordered).encode("utf-8")
    return out


def set_back(base, tip, changed):
    """{path: (puzzle at `base`, puzzle at `tip`, [lights])} of the changed puzzles in which `tip` takes a light off the text its
    source_clue_wrong row prints, back to the raw reading the row corrects, and leaves the row as it was. A reader whose
    rows are older than the puzzle does this (nation-1161)."""
    import sharded_table
    import source_rows

    paths = {Path(p).stem: p for p in changed if p.startswith("puzzles/") and p.endswith(".json")}
    shards = {f"tools/data/source_clue_wrong/{sharded_table.shard_of(pid)}.json" for pid in paths}
    now, was = blobs(tip, sorted(shards)), blobs(base, sorted(shards))
    ruled = {}  # {puzzle id: {light: row}}, the rows both have
    for shard in shards & now.keys() & was.keys():
        before = json.loads(was[shard])
        for key, row in json.loads(now[shard]).items():
            pid, _, lid = key.partition("/")
            if pid in paths and before.get(key) == row:
                ruled.setdefault(pid, {})[lid] = row
    at_base = puzzle_paths(base, set(ruled), changed) if ruled else {}
    old, new = blobs(base, at_base.values()), blobs(tip, [paths[pid] for pid in ruled])
    out = {}
    for pid, rows in ruled.items():
        if paths[pid] in new and at_base.get(pid) in old:
            before, after = json.loads(old[at_base[pid]]), json.loads(new[paths[pid]])
            if lights := source_rows.set_back_lights(before, after, rows):
                out[paths[pid]] = (before, after, lights)
    return out


def printed_kept(base, tip, changed):
    """`tip`, or a commit on it with the set_back() lights as `base` has them."""
    import json_merge
    import source_rows

    if not (back := set_back(base, tip, changed)):
        return tip
    for path, (_, _, lights) in back.items():
        print(f"push_checks: {path}: {', '.join(lights)} put back to what the source_clue_wrong row prints", file=sys.stderr)
    # "Revert": the subject by which tools/clobber_guard.py knows a meant roll-back.
    return commit_files(tip, {path: json_merge.puzzle_text(source_rows.put_back(old, new, lights)).encode("utf-8")
                              for path, (old, new, lights) in back.items()},
                        f"Revert {len(back)} puzzle(s)' corrected clues to the printed text")


def set_back_problems(base, changed):
    """The set_back() lights of HEAD, one line each."""
    return [f"{path}: {', '.join(lights)}: set back to the reading its source_clue_wrong row corrects; keep the printed text, or drop the row"
            for path, (_, _, lights) in sorted(set_back(base, HEAD, changed).items())]


def as_base_has(base, changed, pids):
    """{path: its bytes at `base`, None where it is not there} of the `changed` files of the puzzles `pids`."""
    # A new puzzle's clues-only file, which its commit deletes, comes back with it held: else it is in neither.
    paths = [p for p in changed if p.startswith(("puzzles/", "clues_only/")) and Path(p).stem in pids]
    was = blobs(base, paths)
    return {p: was.get(p) for p in paths}


def hold_puzzles(base, tip, changed):
    """(the commit to push for `tip`, what was held out of it): keys reordered and stale stamps cleared (mended), and
    each puzzle that would still turn CI red (schema, validator, date order, clues-only copy left) put back as `base` has it (or left off, when new)."""
    push_record.phase("corrected clues")
    push = tip = printed_kept(base, tip, changed)
    push_record.phase("key order")
    if fixes := mended(tip, changed):
        push = commit_files(push, fixes, "Put puzzle keys in the schema's order, clear stale seeClue stamps")
    lines = []
    for name, problems in (("schema", schema_problems), ("dates", date_problems), ("clues-only copies", twin_problems),
                           ("validator", annotation_problems)):
        push_record.phase(name)
        lines += problems(base, changed, push)
    push_record.phase("holding back")
    if lines:
        stems = {Path(line.split(": ", 1)[0]).stem for line in lines}
        back = as_base_has(base, changed, stems)
        # A copy dropped in favour of a puzzle now held waits with it (tools/drop_credit.py).
        there = blobs(tip, changed)
        deleted = [p for p in changed if p.startswith("puzzles/") and p not in there]
        waits = drop_credit.orphaned(tip, tree_with(git("rev-parse", f"{push}^{{tree}}", text=True).strip(), back),
                                     changed, deleted, repo=REPO)
        back.update(blobs(base, waits))
        lines += [f"{Path(gone).stem}: kept, {Path(path).stem} is held and does not credit it" for gone, path in waits.items()]
        # "Revert": tools/clobber_guard.py reads a puzzle put back under any other subject as an accidental roll-back.
        push = commit_files(push, back,
                            f"Revert {len(stems)} puzzle(s) that would turn CI red\n\n" + "\n".join(lines))
    return push, lines


def rekey_problems(table, key, row, puzzle):
    """Why the row `key` of `table` cannot move onto `puzzle`, its renamed puzzle's file: the entry is not there, or
    does not show what the row says is printed."""
    import _source_rows

    pid, _, eid = key.partition("/")
    if puzzle is None:
        return [f"{pid}: no such puzzle file"]
    if table in TABLES:
        rule = _source_rows.clue_problems if table == "source_clue_wrong" else _source_rows.answer_problems
        return rule(pid, [(eid, tuple(row))], puzzle)
    if table == "shape_reannotate":   # its "17a" is "17-across"
        eid = f"{eid[:-1]}-{ {'a': 'across', 'd': 'down'}.get(eid[-1:], '') }"
    if not re.fullmatch(r"\d+-(across|down)", eid):   # a puzzle's row, or a diagram cell's
        return []
    entry = {f"{e['number']}-{e['direction']}": e for e in puzzle.get("entries") or ()}.get(eid)
    if entry is None:
        return [f"{pid} {eid}: no such entry"]
    if table == "setter_error" and row[0] not in (entry.get("clue") or {}).get("text", ""):
        return [f"{pid} {eid}: the clue does not print {row[0]!r}"]
    return []


def rekeyed(base, tip, changed):
    """(the commit, the table files it writes): each row `tip` adds or edits under an id tools/data/renamed_ids.json
    has moved (a job still holding the old id committed it) put under the id the puzzle has now, where that puzzle
    shows it (rekey_problems); any other row is left for the checks. A row the new id already has is kept."""
    import puzzle_rows
    import renamed_ids
    import shape_queue
    import sharded_table
    from json_merge import dump_lines

    queue = puzzle_rows.QUEUE

    def table_of(path):
        return queue if path.startswith(f"tools/data/{queue}/") else sharded_table.table_of(path)

    def load(path, source):
        """A table file as {key: row}; the queue's list is keyed "<id>/<17a>"."""
        held = json.loads(source)
        return {r["id"].replace("#", "/"): r for r in held} if table_of(path) == queue else held

    files = [p for p in changed if table_of(p) in (*puzzle_rows.TABLES, queue)]
    now, was = blobs(tip, files), blobs(base, files)
    rows = {p: load(p, b) for p, b in now.items()}
    added = [(p, key, row) for p in rows for before in [load(p, was[p]) if p in was else {}]
             for key, row in rows[p].items() if before.get(key) != row]
    table_map = renamed_ids.MAP.relative_to(renamed_ids.ROOT).as_posix()
    renamed = json.loads(blobs(tip, [table_map]).get(table_map, b"{}")) if added else {}
    chain = set()
    for pid in {puzzle_rows.key_id(key) for _, key, _ in added}:
        while pid in renamed and pid not in chain:
            chain.add(pid)
            pid = renamed[pid]
        chain.add(pid)
    paths = puzzle_paths(tip, chain) if chain & renamed.keys() else {}
    moved_to = renamed_ids.current({i: renamed[i] for i in chain & renamed.keys()}, paths)
    if not moved_to:
        return tip, []
    puzzles = {pid: json.loads(b) for p, b in blobs(tip, paths.values()).items() for pid in [Path(p).stem]}
    written, count = set(), 0
    for path, key, row in added:
        old = puzzle_rows.key_id(key)
        if old not in moved_to:
            continue
        table, moved = table_of(path), moved_to[old] + key[len(old):]
        dest = (f"tools/data/{table}/{sharded_table.shard_of(moved)}.json"
                if table == queue or sharded_table.sharded(table) else path)
        if dest not in rows:
            found = blobs(tip, [dest]).get(dest)
            rows[dest] = load(dest, found) if found else {}
        if moved not in rows[dest]:
            if rekey_problems(table, moved, row, puzzles.get(moved_to[old])):
                continue
            rows[dest][moved] = {**row, "id": moved.replace("/", "#")} if table == queue else row
        else:
            print(f"push_checks: {table} {moved}: has its own row, kept", file=sys.stderr)
        del rows[path][key]
        written |= {path, dest}
        count += 1
        print(f"push_checks: {table} {key}: renamed, filed as {moved}", file=sys.stderr)
    if not written:
        return tip, []
    files = {p: (shape_queue.dump(list(rows[p].values())) if table_of(p) == queue else dump_lines(rows[p])).encode("utf-8")
             if rows[p] else None for p in sorted(written)}
    return commit_files(tip, files, f"Re-key {count} correction row(s) to their puzzles' new ids"), sorted(written)


def without_pictures(base, tip):
    """(the commit to push for `tip`, what may not be public): `tip` itself, or, where picture_guard bans a file of any
    commit since `base`, one commit on `base` with the banned files as they are there."""
    bad = picture_guard.pushed(base, tip, REPO)
    if not bad:
        return tip, []
    changed = {path for _, path, *_ in picture_guard.changes(base, tip, REPO)}
    now, was = blobs(tip, changed), blobs(base, changed)
    files = {p: was.get(p) for p, data in now.items()
             if p not in picture_guard.ALLOWED and picture_guard.banned(p, data, was.get(p, b""))}
    if files:
        tip = commit_files(tip, files, "Without the pictures")
    push = git("commit-tree", f"{tip}^{{tree}}", "-p", base, "-m", "Commits joined to leave out what may not be public",
               text=True).strip()
    return push, bad


def hold(base, tip):
    """(the commit to push for `tip`, what was held out of it, what goes out wrong), the last two one line each."""
    push_record.phase("pictures")
    tip, banned = without_pictures(base, tip)
    changed = git("diff-tree", "-r", "--no-renames", "--name-only", base, tip, text=True).split("\n")
    changed = [p for p in changed if p]
    push, puzzle_lines = hold_puzzles(base, tip, changed)
    push_record.phase("correction rows")
    push, rekeys = rekeyed(base, push, changed)
    changed = sorted({*changed, *rekeys})
    misfiled, faults = ledger_faults(base, base, changed, push)
    held = {k: f for k, f in faults.items() if f.row != f.was}
    lines = [f"{table} {p}" for (table, _), f in sorted(held.items()) for p in f.problems]
    if held:
        import legacy_table

        shards = {f.shard: json.loads(blobs(push, [f.shard])[f.shard]) for f in held.values()}
        for (_, key), f in held.items():
            if f.was is None:
                del shards[f.shard][key]
            else:
                shards[f.shard][key] = f.was
        message = (f"Hold {len(held)} correction row(s) their puzzle files do not show\n\n" + "\n".join(lines))
        push = git("commit-tree", legacy_table.write_rows(push, shards), "-p", push, "-m", message, text=True).strip()
        # A held row put back to BASE's may still be wrong of the puzzle as pushed: that one only gets named.
        misfiled, faults = ledger_faults(base, base, changed, push)
    wrong = sorted(misfiled | {f"{table} {p}" for (table, _), f in faults.items() for p in f.problems})
    return push, banned + puzzle_lines + lines, wrong


def arrived(base, tip, asked):
    """What master gained from ASKED to BASE that may change the answer --hold gave for TIP's change when it sat on ASKED,
    one line each. The change itself is the same, files, blobs and the blobs it replaced, so whatever is judged of those
    alone (schema, validator, pictures, keys) stands. Left are a puzzle's neighbours by date, its clues-only copy and its
    correction rows, each asked again where a file of its series or its rows' shard arrived."""
    import sharded_table

    def names(old, new, *how):
        return [p for p in git("diff-tree", "-r", "--no-renames", "--name-only", *how, old, new, text=True).split("\n") if p]

    changed, theirs = names(base, tip), names(asked, base)
    if gone := [p for p in names(base, tip, "--diff-filter=D") if p.startswith("puzzles/")]:
        return [f"{p} is taken out" for p in gone]
    if (renamed := "tools/data/renamed_ids.json") in theirs:
        return [f"{renamed} changed"]
    ids = {Path(p).stem for p in changed if p.startswith("puzzles/") and p.endswith(".json")}
    series = tuple({pid.rpartition("-")[0] + "-" for pid in ids})
    shards = {f"tools/data/{table}/{sharded_table.shard_of(pid)}.json" for table in TABLES for pid in ids}
    if not any(p in shards or (p.startswith(("puzzles/", "clues_only/")) and Path(p).stem.startswith(series))
               for p in theirs):
        return []
    misfiled, faults = ledger_faults(base, base, changed, tip)
    return [*date_problems(base, changed, tip), *twin_problems(base, changed, tip), *sorted(misfiled),
            *(f"{table} {p}" for (table, _), f in sorted(faults.items()) for p in f.problems)]


def layer_problems(base, changed):
    """The modules this push leaves with no layer, or importing against the layers' direction."""
    import _layers

    def table_and_imports(rev, paths):
        return {p: t if p == _layers.TABLE else sorted(set(IMPORT.findall(t))) for p, t in texts(rev, paths).items()}

    asked = [p for p in changed if p == _layers.TABLE or re.fullmatch(r"tools/[^/]+\.py", p)]
    if table_and_imports(HEAD, asked) == table_and_imports(base, asked):
        return []

    def faults(rev):
        read = texts(rev, [_layers.TABLE, *git("ls-tree", "--name-only", rev, "tools/", text=True).splitlines()])
        if _layers.TABLE not in read:
            return []
        try:
            return _layers.problems(json.loads(read[_layers.TABLE]), {Path(p).stem: t for p, t in read.items() if p.endswith(".py")})
        except SyntaxError:   # script_problems names it
            return []

    return new_only(found, faults(base)) if (found := faults(HEAD)) else []


def main(argv):
    global REPO
    sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
    if argv[:1] in (["--hold"], ["--quick"], ["--arrived"]):
        import yield_cpu

        yield_cpu.own_share()
        push_record.start("push_checks", quick=argv[0] == "--quick")
        REPO = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                                   check=True).stdout.strip())
        if argv[0] == "--arrived":
            push_record.phase("what arrived")
            found = arrived(*argv[1:4])
            push_record.finish("what arrived")
            for line in found:
                print(f"push_checks: what master gained asks for the checks again: {line}")
            return 1 if found else 0
        push, held, wrong = hold(*argv[1:3])
        push_record.finish(git("diff", "--shortstat", *argv[1:3], text=True).strip())
        print("\n".join([push, *(f"held: {line}" for line in held), *(f"on master: {line}" for line in wrong)]))
        return 0
    base = argv[0] if argv else "origin/master"
    commits = git("rev-list", f"{base}..{HEAD}", text=True).split()
    if not commits:
        return 0
    log = git("log", "--no-merges", "--no-renames", "--name-only", "--format=", f"{base}..{HEAD}", text=True)
    changed = sorted(set(log.split("\n")) - {""})
    py = sorted(blobs(HEAD, [p for p in changed if p.endswith(".py")]))
    tests = [p for p in py if p.startswith("tests/test_") and p.count("/") == 1]
    bad = picture_guard.pushed(base, HEAD, REPO)
    bad += taken_back_problems(commits)
    bad += noqa_problems(py) if py else []
    bad += uncalled_problems(tests) if tests else []
    bad += unfiled_problems(base)
    bad += module_problems(base) if any(p.startswith("web/app/") for p in changed) else []
    if any(p.startswith(("puzzles/", *(f"tools/data/{t}/" for t in TABLES))) for p in changed):
        bad += ledger_problems(base, f"{commits[-1]}^", changed)
        bad += set_back_problems(base, changed)
        bad += provenance_problems(base, changed)
        bad += setter_problems(base, changed)
        bad += twin_problems(base, changed)
        bad += date_problems(base, changed)
        bad += schema_problems(base, changed)
        bad += annotation_problems(base, changed)
    bad += script_problems(base, changed)
    bad += layer_problems(base, changed)
    for problem in bad:
        print(f"push_checks: {problem}")
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
