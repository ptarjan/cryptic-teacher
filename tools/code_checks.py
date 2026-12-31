#!/usr/bin/env python3
"""The code lint CI runs (tests.yml, "generated files are current").

    python3 tools/code_checks.py

Over every .py and .sh under tools/ and sync/, prints the cause of each failure
and exits 1:
  - ruff's syntax and undefined-name rules (E9, F63, F7, F82);
  - no `| grep -q` in a .sh that sets pipefail (SIGPIPE makes it 141);
  - the scratch-copy check: a test that copies tools/X.py into a scratch tree
    must copy every tools/ module X imports at module level, or X dies there
    with ModuleNotFoundError;
  - no module name bound to something else and still used as the module;
  - no new exact copy of a big function across tools/*.py (check_exact_clones).
"""

import ast
import collections
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"


def top_imports(tree):
    """The modules `tree` imports as it loads: outside any function, and not under an ImportError guard."""
    found = set()

    def walk(nodes):
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
                continue
            if isinstance(node, ast.Try) and any(
                    isinstance(h.type, ast.Name) and h.type.id in ("ImportError", "ModuleNotFoundError")
                    for h in node.handlers):
                continue
            if isinstance(node, ast.Import):
                found.update(a.name.split(".")[0] for a in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                found.add(node.module.split(".")[0])
            walk(ast.iter_child_nodes(node))

    walk(tree.body)
    return found


def module_imports(files, stem):
    """The tools/ modules tools/<stem>.py of `files` ({path: text}) imports as it loads: the ones that must
    be importable for it to load at all."""
    try:
        tree = ast.parse(files.get(f"tools/{stem}.py", ""))
    except SyntaxError:
        return set()
    return {m for m in top_imports(tree) if f"tools/{m}.py" in files}


def import_closure(files, stem, memo):
    if stem not in memo:
        memo[stem] = set()
        todo = module_imports(files, stem)
        memo[stem] = set(todo)
        for dep in todo:
            memo[stem] |= import_closure(files, dep, memo)
    return memo[stem]


CP = re.compile(r"^\s*cp\s+(?P<args>[^|;&#]*)", re.MULTILINE)
#: The shell tests the scratch-copy check reads.
SHELL_TEST = re.compile(r"tests/test_[^/]+\.sh|tools/[^/]+_test\.sh")


def check_copies(files):
    """Every test of `files` ({path: text} of tools/ and tests/) that copies tools/X.py by name copies X's
    module-level imports too."""
    problems, memo = [], {}
    for test in sorted(p for p in files if SHELL_TEST.fullmatch(p)):
        copied, wholesale = set(), False
        for m in CP.finditer(files[test]):
            args = m.group("args")
            if re.search(r'tools"?/\*\.py', args) or (
                    re.match(r"-\w*[rR]", args.strip()) and re.search(r'/tools"?/?\.?(\s|$)', args)):
                wholesale = True
            copied |= set(re.findall(r"tools/(\w+)\.py", args))
        if wholesale or not copied:
            continue
        for stem in sorted(copied):
            if f"tools/{stem}.py" not in files:
                continue
            missing = sorted(import_closure(files, stem, memo) - copied)
            if missing:
                problems.append(f"{test} copies tools/{stem}.py into a scratch tree "
                                f"without {', '.join(f'tools/{d}.py' for d in missing)}, which it imports; "
                                "copy those too or it fails there with ModuleNotFoundError")
    return problems


GREP_Q = re.compile(r"\|\s*grep\s+(?:-[A-Za-z]*\s+)*-[A-Za-z]*q")


def check_pipefail_grep(files):
    """Under `set -o pipefail`, `cmd | grep -q PAT` fails even when PAT
    matches: grep exits at the first match, cmd dies of SIGPIPE, and the
    pipeline returns 141. `grep PAT >/dev/null` reads to the end instead."""
    problems = []
    for rel, text in files.items():
        if not re.search(r"set\s+-\S*o\s+pipefail|set\s+-o\s+pipefail|pipefail", text):
            continue
        for n, line in enumerate(text.splitlines(), 1):
            if not line.lstrip().startswith("#") and GREP_Q.search(line):
                problems.append(f"{rel}:{n}: `| grep -q` under pipefail returns 141 when the writer "
                                f"gets SIGPIPE; use `grep PAT >/dev/null`: {line.strip()}")
    return problems


#: Exact copies of a function: the AST nodes below which a repeat is a one-liner, not a copy.
CLONE_MIN_NODES = 40
CLONE_BASELINE = TOOLS / "data" / "clone_baseline.json"


def _bare(fn):
    """`fn` with its docstring, name and decorators dropped, dumped: two functions with one dump are the same code."""
    body = fn.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:] or [ast.Pass()]
    return ast.dump(ast.FunctionDef(name="_", args=fn.args, body=body, decorator_list=[], returns=fn.returns,
                                    type_params=[]))


def exact_clones():
    """["file.py:name", ...] of every function in tools/*.py (nested ones too) that has an exact copy in
    another place and is CLONE_MIN_NODES or more nodes, one entry per function."""
    groups = {}
    for path in sorted(TOOLS.glob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for fn in ast.walk(tree):
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and sum(1 for _ in ast.walk(fn)) >= CLONE_MIN_NODES:
                groups.setdefault(_bare(fn), []).append(f"{path.name}:{fn.name}")
    return sorted(m for members in groups.values() if len(members) > 1 for m in members)


def check_exact_clones():
    """No new exact copy of a function of CLONE_MIN_NODES or more nodes across tools/*.py: move the
    function to one owner and import it. The copies that stood when this check began are listed in
    tools/data/clone_baseline.json, which only shrinks: a listed copy that has been merged away (or
    changed) must be taken out of it."""
    import json
    now = collections.Counter(exact_clones())
    held = collections.Counter(json.loads(CLONE_BASELINE.read_text(encoding="utf-8")))
    problems = [f"{k}: an exact copy of another function (or one more copy of one); keep one owner and import it"
                for k in sorted(now - held)]
    problems += [f"{k}: no longer an exact copy; take it out of tools/data/clone_baseline.json"
                 for k in sorted(held - now)]
    return problems


REPLACE_LIST = TOOLS / "data" / "os_replace.json"


def own_replaces(source):
    """How many times `source` renames a file over another by hand: os.replace(tmp, path), tmp.replace(path)."""
    return sum(1 for c in ast.walk(ast.parse(source)) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
               and c.func.attr == "replace" and (ast.unparse(c.func.value) == "os" or (len(c.args) == 1 and not c.keywords)))


def check_own_replace(files, held=None):
    """No new os.replace in tools/*.py: write with json_merge.write_atomic or json_merge.atomic (sync=False for a cache),
    which name the temp file, flush it and clear it away. tools/data/os_replace.json has how many each module held when
    this check began: a file rotated, moved or written by another program, and writers not moved yet. Lower a number
    with each one that goes; never raise it."""
    if held is None:
        import json
        held = json.loads(REPLACE_LIST.read_text(encoding="utf-8"))
    problems = []
    for rel, text in files.items():
        if re.fullmatch(r"tools/[^/]+\.py", rel) and "replace(" in text:
            try:
                n = own_replaces(text)
            except SyntaxError:
                continue
            if n > held.get(rel[6:-3], 0):
                problems.append(f"{rel}: {n} os.replace, {held.get(rel[6:-3], 0)} allowed: write with json_merge.write_atomic "
                                "or json_merge.atomic (sync=False for a cache)")
    return problems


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


def check_shadowed(files):
    """No module a .py imports is bound to something else at its top level and still used as the module."""
    problems = []
    for rel, text in files.items():
        if not rel.endswith(".py"):
            continue
        try:
            found = shadowed(ast.parse(text))
        except SyntaxError:   # ruff's to say
            continue
        problems += [f"{rel}:{line}: `{name}` is a module this file imports, bound here to something else "
                     "and still used as the module; rename one" for name, line in found.items()]
    return problems


def main():
    fails = []
    py = sorted(p.relative_to(ROOT).as_posix() for d in ("tools", "tests", "sync") if (ROOT / d).is_dir()
                for p in (ROOT / d).rglob("*.py") if "node_modules" not in p.parts)
    sh = sorted(p.relative_to(ROOT).as_posix() for d in ("tools", "tests", "sync") if (ROOT / d).is_dir()
                for p in (ROOT / d).rglob("*.sh"))
    files = {p: (ROOT / p).read_text(encoding="utf-8", errors="replace") for p in py + sh}
    last = time.monotonic()

    def lap(what):
        nonlocal last
        now = time.monotonic()
        if os.environ.get("CT_CHECK_TIMES"):
            print(f"code_checks: {what} {now - last:.1f}s", file=sys.stderr, flush=True)
        last = now
    if shutil.which("ruff"):
        r = subprocess.run(["ruff", "check", "--no-cache", "--isolated", "--select", "E9,F63,F7,F82",
                            "--output-format", "concise", *py], cwd=ROOT, capture_output=True, text=True, check=False)
        if r.returncode:
            fails.append(("ruff (syntax errors, undefined names)", r.stdout.splitlines()[-25:]))
    else:
        print("code_checks: ruff is not installed; skipping it", file=sys.stderr)
    lap("ruff")
    for what, check in (("`| grep -q` under pipefail", lambda: check_pipefail_grep({p: files[p] for p in sh})),
                        ("the scratch-copy check", lambda: check_copies(files)),
                        ("a hand-made os.replace", lambda: check_own_replace(files)),
                        ("a shadowed module name", lambda: check_shadowed(files)),
                        ("exact copies of a function", check_exact_clones)):
        problems = check()
        lap(what)
        if problems:
            fails.append((what, problems))
    for what, lines in fails:
        print(f"code_checks: FAILED {what}:", file=sys.stderr)
        for line in lines:
            print(f"    {line}", file=sys.stderr)
    return 1 if fails else 0


if __name__ == "__main__":
    raise SystemExit(main())
