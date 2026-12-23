#!/usr/bin/env python3
# Does anything in tools/ write a puzzle file in place? A job's checkout may
# share its puzzle files with the main one (tools/link_tree.py), one inode under
# two names, read-only: a write into the file itself is refused there, and were
# it not, it would change every checkout. A puzzle file is written by
# replacing it whole (json_merge.write_atomic or save_puzzle,
# fetch_puzzle.write_puzzle_file; worker_put_file in a shell script).
#
# Read from the source: a name given a path under puzzles/ is followed through
# its function, and a write_text, write_bytes, open for writing or shutil.copy
# onto it is a failure unless the same function then renames that file (it is the
# new copy of a whole replacement, whatever is replaced), or OWN lists it: a file under puzzles/ that git does
# not track, or no puzzle file. A path that reaches the writer as an
# argument is not followed; the read-only mode refuses that one when it runs.
#
#     python3 tests/test_inplace_puzzle_writers.py
import ast
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
#: What names a puzzle's path. The module tools/puzzle_paths.py is none by itself: its ROOT is the whole repo.
PUZZLE = re.compile(r"PUZZLES|PUZZLE_DIR|puzzle_files|puzzle_path\b|puzzle_paths\.(?:find|file_for|resolve_puzzle)|_puzzle_file|puzzle_file\b|\[._path.\]|['\"/ ]puzzles[/'\"]")

#: "file function" -> why its write is no write into a tracked puzzle file.
OWN = {
    "archive_org_jumbo.py run": "--out, a folder of readings",
    "archive_org_listener.py run": "--out, a folder of readings",
    "build_seo_pages.py reuse_page": "a page, generated and not tracked",
    "fetch_puzzle.py retire_yielded_book": "the table of book twins, under tools/data/",
    "fetch_puzzle.py write_index": "puzzles/index.json, generated and not tracked",
    "fetch_telegraph.py bucket_puzzle": "the fetch cache",
    "file_gale_listener.py run": "a folder of reports",
    "ft_pdf_puzzles.py orphans": "the PDF cache",
    "handed_index.py take": "puzzles/idx/, generated and not tracked",
    "page_archive.py write": "a page, generated and not tracked",
    "prefill_hidden.py main": "--out, a folder of reports",
    "prereset_plan.py incremental_self_test": "a scratch tree of its own",
    "privateeye_wayback.py fetch_ia": "the media folder",
    "requeue_drift.py main": "--drift-out, a report",
    "row_share.py copied": "shims, generated and not tracked",
    "solutions_wanted.py self_test": "a scratch tree of its own",
    "stage_site.py publish": "the record of the shims' .gz, not tracked",
}

WRITES = re.compile(r"write_text|write_bytes|shutil\.copy|open\(")


def names(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def writes(fn):
    """(line, the path written) of each in-place write in `fn`."""
    for c in ast.walk(fn):
        if not isinstance(c, ast.Call):
            continue
        f, args = c.func, c.args
        modes = [a.value for a in args[:2] if isinstance(a, ast.Constant) and isinstance(a.value, str)]
        modes += [k.value.value for k in c.keywords if k.arg == "mode" and isinstance(k.value, ast.Constant)]
        opens = any(re.fullmatch(r"[rwabxt+]+", m) and re.search(r"[wa+]", m) for m in modes)
        if isinstance(f, ast.Attribute) and f.attr in ("write_text", "write_bytes"):
            yield c.lineno, f.value
        elif isinstance(f, ast.Name) and f.id == "open" and args and opens:
            yield c.lineno, args[0]
        elif isinstance(f, ast.Attribute) and f.attr == "open" and opens:
            yield c.lineno, args[0] if ast.unparse(f.value) in ("io", "gzip") else f.value
        elif isinstance(f, ast.Attribute) and len(args) > 1 and \
                ast.unparse(f) in ("shutil.copy", "shutil.copy2", "shutil.copyfile"):
            yield c.lineno, args[1]


def renamed(fn):
    """The names `fn` moves over another file once written: os.replace(tmp, path), tmp.replace(path)."""
    out = set()
    for c in ast.walk(fn):
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute):
            of, args = c.func.value, c.args
            if ast.unparse(c.func) in ("os.replace", "os.rename") and args and isinstance(args[0], ast.Name):
                out.add(args[0].id)
            elif c.func.attr in ("replace", "rename") and len(args) == 1 and isinstance(of, ast.Name):   # a string's takes two
                out.add(of.id)
    return out


def said(node, lines):
    """The source text of an expression."""
    text = lines[node.lineno - 1:node.end_lineno]
    text[-1] = text[-1][:node.end_col_offset]
    text[0] = text[0][node.col_offset:]
    return " ".join(text)


def assigned(tree):
    for n in ast.walk(tree):
        if isinstance(n, ast.Assign):
            yield n.value, n.targets
        elif isinstance(n, (ast.For, ast.comprehension)):
            yield n.iter, [n.target]
        elif isinstance(n, ast.NamedExpr):
            yield n.value, [n.target]


def in_place(source):
    """[(line, function)] of the writes into a puzzle's path in a module."""
    tree = ast.parse(source)
    defs = (ast.FunctionDef, ast.AsyncFunctionDef)
    lines = source.splitlines()

    def flows(node):
        """[(whether a value names a puzzle's path, the names in it, the names it is given to)]"""
        return [(bool(PUZZLE.search(said(value, lines))), names(value), {x for t in targets for x in names(t)})
                for value, targets in assigned(node)]

    def reached(pairs, held):
        while more := set().union(*(to for puzzle, of, to in pairs if puzzle or of & held)) - held:
            held = held | more
        return held

    top = ast.Module(body=[n for n in tree.body if not isinstance(n, (*defs, ast.ClassDef))], type_ignores=[])
    everywhere = reached(flows(ast.Module(body=[n for n in top.body if isinstance(n, ast.Assign)], type_ignores=[])), set())
    found = {}
    for fn in [*(n for n in ast.walk(tree) if isinstance(n, defs)), top]:
        sites = list(writes(fn))
        if not sites:
            continue
        held, moved = reached(flows(fn), everywhere), renamed(fn)
        for line, target in sites:
            if isinstance(target, ast.Name) and target.id in moved:
                continue
            if names(target) & held or PUZZLE.search(said(target, lines)):
                found.setdefault(line, getattr(fn, "name", "<module>"))   # the outermost function comes first
    return sorted(found.items())


def in_place_shell(text):
    """Lines of a shell script that copy or redirect onto a path tools/puzzle_paths.py named."""
    held = set(re.findall(r"(\w+)=\"?\$\(python3 tools/puzzle_paths\.py", text))
    to = "|".join([r"\"\$\(python3 tools/puzzle_paths\.py[^)]*\)\"", *(rf"\"?\$\{{?{v}\}}?\"?" for v in sorted(held))])
    return [i for i, line in enumerate(text.splitlines(), 1)
            if not line.lstrip().startswith("#")
            and re.search(rf"\bcp (?:[^;&|]* )?(?:{to})\s*(?:$|[;&|)])|(?<![0-9&])>>? *(?:{to})|\btee (?:-a )?(?:{to})", line)]


fails = []


def check(what, got, want):
    print(("ok   " if got == want else "FAIL ") + what + ("" if got == want else f": want {want!r}, got {got!r}"))
    if got != want:
        fails.append(what)


check("a write into a puzzle found by name is seen",
      in_place("def f():\n for p in puzzle_paths.puzzle_files():\n  q = p\n  q.write_text('x')\n"), [(4, "f")])
check("so is an open for writing",
      in_place("def f():\n p = puzzle_path('times', 1)\n with open(p, 'w') as h: h.write('')\n"), [(3, "f")])
check("a whole-file replacement is not", in_place("def f():\n p = puzzle_path('times', 1)\n write_atomic(p, 'x')\n"), [])
check("nor is a file written beside it and renamed over it",
      in_place("def f():\n p = puzzle_path('times', 1)\n t = p.with_suffix('.tmp')\n t.write_text('x')\n os.replace(t, p)\n"), [])
check("a cache under the repo's root is no puzzle",
      in_place("ROOT = puzzle_paths.ROOT\nSTORE = ROOT / 'raw' / 'pages'\ndef f():\n STORE.write_bytes(b'')\n"), [])
check("a shell copy onto a puzzle is seen, one from it is not",
      in_place_shell('f=$(python3 tools/puzzle_paths.py "$id")\ncp "$f" "$aside"\ncp "$aside" "$f"\ncat x > "$f"\n'), [3, 4])

used = set()
for path in sorted((REPO / "tools").glob("*.py")):
    text = path.read_text(encoding="utf-8")
    if path.name.startswith("_") or not (PUZZLE.search(text) and WRITES.search(text)):
        continue
    for line, fn in in_place(text):
        used.add(f"{path.name} {fn}")
        if f"{path.name} {fn}" not in OWN:
            check(f"{path.name}:{line} ({fn}) writes a puzzle file in place; use json_merge.write_atomic", 1, 0)
for path in sorted((REPO / "tools").glob("*.sh")):
    for line in in_place_shell(path.read_text(encoding="utf-8")):
        check(f"{path.name}:{line} writes a puzzle file in place; use worker_put_file (tools/puzzle_worker.sh)", 1, 0)
check("every entry of OWN is still a write", sorted(set(OWN) - used), [])

if fails:
    sys.exit(1)
print("ok: no tool writes a tracked puzzle file in place")
