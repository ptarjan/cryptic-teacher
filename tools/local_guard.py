#!/usr/bin/env python3
"""PreToolUse hook for Bash: refuse heavy work on the home server.

Paul: "We shouldn't do much on this box." Test suites, the smoke test, whole-
corpus scans and full runs of the corpus jobs steal CPU from the quota burn,
and every one of them already runs in GitHub Actions (tests.yml, or a
workflow_dispatch). An agent that reaches for them locally gets a refusal
that says so, rather than a memory of a rule it has since forgotten.

Wired in .claude/settings.json (matcher "Bash"). Claude Code feeds the hook
JSON on stdin ({"tool_name": "Bash", "tool_input": {"command": ...}, ...});
a refusal is printed as a PreToolUse permissionDecision "deny" and exit 0.
A hint run's `for` loop over literal words is handed back written out
(tools/unroll_loops.py). Anything else (allowed, or input it cannot read) prints nothing and exits 0:
a guard that wedges every Bash call on a parse error is worse than a leak.

Only agent tool calls pass through a hook. The scheduled jobs (LaunchAgents,
tools/*.sh run from cron) never do, so they are not touched by this file.

What is refused (see `verdict`):
  - pytest, python -m pytest / unittest
  - node tools/smoke_test*.js, any tools/test_* or tests/test_* file, run by
    node, python or bash
  - the corpus jobs below, and the whole-corpus form of the checkers that
    take a file list (no file argument = the whole corpus)
  - python that loops over every puzzles/**/*.json (-c, heredoc or stdin)
  - git history walks (see `_git_verdict`): the repo is 8+ GB, so a walk of
    every ref, a pickaxe, a glob pathspec or a log with no bound reads GBs
    and trips the disk-reread alarm. Git itself stays allowed: status, diff,
    show, add, commit, a bounded `git log -5 -- <file>` and the like.
  - in a linked worktree, a `git sparse-checkout` that brings in a whole paper
    of puzzles or all of them (see `sparse_verdict`).
What stays allowed: node --check, ruff, git, gh, reads, tools/prereset_*,
track-job.sh and wake.sh (track-job.sh --run is looked through: what it
wraps is judged like any other command).
"""
import json
import os
import re
import shlex
import sys

import unroll_loops

REASON = ("Paul: run it in CI, not on this box - push and let tests.yml (or a "
          "workflow_dispatch) do it. Blocked by tools/local_guard.py: %s")

SPARSE_REASON = ("`%s` fills this worktree with whole papers of puzzles, gigabytes the host does not have. Add only the "
                 "years you need: `python3 tools/tree_puzzles.py ID [ID ...]`, or `--year PAPER/YEAR` for a puzzle not "
                 "in HEAD. Blocked by tools/local_guard.py.")

# Scripts that are heavy however they are called (--help is always fine).
HEAVY = {
    "blog_facts.py", "difficulty_check.py", "snitch_report.py",
    "requeue_drift.py", "coverage.py", "series_health.py", "coverage.sh",
    "archive_coverage.py", "smoke_test.js", "build_seo_pages.py",
    "build_clue_joints.py", "build_fill_floors.py", "code_checks.py",
    "ci_shards.js", "check_shapes.js",
}
# Heavy only with no file argument (the whole corpus); with files they are
# the pre-commit hooks' per-file form and cheap.
HEAVY_UNSCOPED = {"validate_annotations.py", "puzzle_integrity.py",
                  "puzzle_schema.py"}
# Wrappers to see through to the command they run.
WRAPPERS = {"env", "time", "nohup", "setsid", "sudo", "nice", "ionice",
            "command", "exec", "stdbuf", "xargs"}
ALLOWED_PROGRAMS = {"git", "gh", "wake.sh", "track-job.sh"}
SHELLS = {"bash", "sh", "zsh"}
PYTHONS = re.compile(r"^python[\d.]*$")
PUZZLE_SCAN = re.compile(
    r"(puzzles/\*\*|rglob\(|os\.walk\(|glob\.(?:i?glob)\()", re.IGNORECASE)
# What makes such a python a scan rather than a lookup of named ids: os.walk, or a wildcard FILE name
# (a `*` left in the last part of a quoted or unquoted path). `puzzles/*/*/` + an id + `.json` has none.
WILD_NAME = re.compile(r"""os\.walk\(|\*[^/'"\s\\]*\\?['"]|puzzles/[^\s'"]*\*[^/\s'"]*(?=\s|$)""")
# Quoted paths outside the puzzle tree, whose wildcards say nothing about it.
ELSEWHERE = re.compile(r"""(['"])(?:tools|/tmp)/[^'"\s]*?\\?\1""")
PUZZLE_WORD =re.compile(r"puzzles", re.IGNORECASE)
JSON_WORD = re.compile(r"\.json|\*\*", re.IGNORECASE)
SPLIT = re.compile(r"\|\||&&|[;|\n&]")


def _tokens(seg):
    try:
        return shlex.split(seg, comments=False, posix=True)
    except ValueError:
        return seg.split()


def _strip(argv):
    """Drop env assignments and wrapper words; return argv starting at the program."""
    i = 0
    while i < len(argv):
        w = argv[i]
        if re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", w) or w in WRAPPERS:
            i += 1
        elif w == "timeout":
            i += 2 if i + 1 < len(argv) else 1
        elif w.startswith("-") and i and argv[i - 1] in WRAPPERS:
            i += 1
        else:
            break
    return argv[i:]


#: git subcommands that walk commits (blame is one file's lines: not here).
GIT_WALKS = {"log", "rev-list", "shortlog", "whatchanged", "bisect", "reflog",
             "cherry", "merge-base"}
#: Options that make a walk cover all of history, whatever else is bounded.
GIT_WIDE = re.compile(r"^(--all|--branches(=.*)?|--remotes(=.*)?|--tags(=.*)?|--glob=.*"
                      r"|--follow|-[SGL].*|--pickaxe-.*|--ancestry-path)$")
#: A bound on how far a log/rev-list walks.
GIT_BOUND = re.compile(r"^(-\d+|-n\d*|--max-count(=.*)?|--since(=.*)?|--after(=.*)?"
                       r"|--until(=.*)?|--before(=.*)?)$|\.\.")


def _git_verdict(rest):
    """Why this git command walks too much history, or None. Global options
    (-C dir, --no-pager ...) are skipped to find the subcommand."""
    i = 0
    while i < len(rest) and rest[i].startswith("-"):
        i += 2 if rest[i] in ("-C", "-c", "--git-dir", "--work-tree") else 1
    if i >= len(rest) or rest[i] not in GIT_WALKS:
        return None
    sub, args = rest[i], rest[i + 1:]
    if sub == "merge-base":
        return "git merge-base walks the whole history: use tools/git_ancestry.py"
    revs = args[:args.index("--")] if "--" in args else args
    for a in revs:
        if GIT_WIDE.match(a):
            return (f"git {sub} {a} walks every commit of the 8 GB history: scope it to a file "
                    "with -n, or use rg on evidence/ and docs/")
    after = args[args.index("--") + 1:] if "--" in args else []
    if any(re.search(r"[*?\[]", p) for p in after):
        return f"git {sub} with a glob pathspec ({' '.join(after)}) walks all history: name the file exactly"
    if sub in ("log", "rev-list") and not any(GIT_BOUND.search(a) for a in revs):
        return f"git {sub} with no -n/--since/range bound walks all history: add -n N"
    return None


#: Shell words a command can follow.
LEADS = {"do", "then", "else", "elif", "if", "while", "until", "{", "!"}


def _commands(command):
    """The simple commands of `command` as word lists, quoted text kept in one word, heredoc bodies left out."""
    command = re.sub(r"(<<-?\s*(['\"]?)(\w+)\2[^\n]*)\n(?:.*?\n)??[ \t]*\3(?=\n|$)", r"\1", command, flags=re.DOTALL)
    lex = shlex.shlex(command.replace("\\\n", " "), posix=True, punctuation_chars=";|&()\n")
    lex.whitespace, lex.commenters, lex.whitespace_split = " \t\r", "", True
    try:
        words = list(lex)
    except ValueError:
        return [_tokens(seg) for seg in SPLIT.split(command)]
    out = [[]]
    for w in words:
        if w and not w.strip(";|&()\n"):
            out.append([])
        else:
            out[-1].append(w)
    return out


def _whole_paper(arg):
    """Whether a sparse-checkout argument names puzzles/ or a paper with no year."""
    parts = [x for x in arg.split("/") if x not in ("", ".")]
    return parts[:1] == ["puzzles"] and (len(parts) < 3 or re.search(r"[*?\[{]", parts[2]) is not None)


def _in_linked_tree(where):
    """Whether `where` is in an agent's or a leased tree. A folder that is not there yet, or that only the shell can
    name, is taken for one: the main checkout is never sparse."""
    import tree_puzzles
    if not os.path.isdir(where):
        return True
    try:
        return tree_puzzles.linked(where)
    except (tree_puzzles.Refused, OSError):
        return False


def sparse_verdict(command, cwd, depth=0):
    """Why `command`, run in `cwd`, would fill a worktree with whole papers of puzzles, or None."""
    if "sparse-checkout" not in command or depth > 4:
        return None
    for argv in _commands(command):
        while argv and argv[0] in LEADS:
            argv = argv[1:]
        argv = _strip(argv)
        if not argv:
            continue
        prog, rest = os.path.basename(argv[0]), argv[1:]
        if prog == "cd" and rest:
            cwd = os.path.join(cwd, os.path.expanduser(rest[-1]))
        elif prog in SHELLS and "-c" in rest[:-1]:
            if why := sparse_verdict(rest[rest.index("-c") + 1], cwd, depth + 1):
                return why
        elif prog == "git" and "sparse-checkout" in rest:
            at = rest.index("sparse-checkout")
            where, (sub, *args) = cwd, rest[at + 1:] or [""]
            for flag, value in zip(rest[:at], rest[1:at]):
                if flag == "-C":
                    where = os.path.join(where, os.path.expanduser(value))
            wide = sub == "disable" or sub in ("add", "set") and any(_whole_paper(a) for a in args)
            if wide and _in_linked_tree(where):
                return SPARSE_REASON % " ".join(["git sparse-checkout", sub, *args])
    return None


def _script_hits(base, path):
    return base in HEAVY or any(
        re.search(p, path) for p in (r"(^|/)tools/smoke_test[^/]*\.js$",
                                     r"(^|/)tools/test_[^/]*$",
                                     r"(^|/)tests/test_[^/]*$",
                                     r"(^|/)tools/[^/]*_test\.(sh|js|py)$"))


def _argv_verdict(argv, depth):
    argv = _strip(argv)
    if not argv:
        return None
    prog = os.path.basename(argv[0])
    rest = argv[1:]
    if prog == "git":
        v = _git_verdict(rest)
        if v:
            return v
    if prog in ALLOWED_PROGRAMS or prog.startswith("prereset_"):
        if prog == "track-job.sh" and "--" in rest:
            return _command_verdict(" ".join(shlex.quote(a) for a in rest[rest.index("--") + 1:]), depth + 1)
        return None
    if prog in ("ruff", "ls", "cat", "head", "tail", "grep", "rg", "sed", "wc"):
        return None
    if prog in ("pytest", "py.test"):
        return "pytest"
    if prog in SHELLS and "-c" in rest[:3]:
        i = rest.index("-c")
        if i + 1 < len(rest):
            return _command_verdict(rest[i + 1], depth + 1)
    is_py = bool(PYTHONS.match(prog))
    if is_py and "-m" in rest:
        mod = rest[rest.index("-m") + 1:][:1]
        if mod and mod[0].split(".")[0] in ("pytest", "unittest"):
            return f"python -m {mod[0]}"
    helpish = any(a in ("-h", "--help", "--explain") for a in rest)
    if prog == "node" and "--check" in rest[:2] or prog == "node" and "-c" in rest[:1]:
        return None
    if prog in SHELLS or is_py or prog in ("node", "uv", "poetry"):
        script = next((a for a in rest if not a.startswith("-")
                       and re.search(r"\.(py|js|sh)$", a)), None)
        if script and not helpish:
            base = os.path.basename(script)
            if _script_hits(base, script):
                return f"{prog} {script}"
            if base in HEAVY_UNSCOPED:
                files = [a for a in rest[rest.index(script) + 1:]
                         if not a.startswith("-")]
                if not files:
                    return f"{base} over the whole corpus (give it files, or use CI)"
        if script and os.path.basename(script) == "difficulty.py" and "--validate" in rest:
            return "difficulty.py --validate"
    elif prog.endswith((".sh", ".py", ".js")) and not helpish:
        base = os.path.basename(prog)
        if _script_hits(base, prog):
            return prog
    return None


def _command_verdict(cmd, depth=0):
    if depth > 4:
        return None
    first = _strip(_tokens(cmd.lstrip()))[:1]
    first = os.path.basename(first[0]) if first else ""
    if first in ALLOWED_PROGRAMS and "<<" in cmd:
        cmd = cmd.split("\n", 1)[0]  # a commit message body is prose, not commands
    # A python that scans every puzzle: inline (-c), heredoc or stdin.
    if (first not in ALLOWED_PROGRAMS and PUZZLE_SCAN.search(cmd)
            and PUZZLE_WORD.search(cmd) and JSON_WORD.search(cmd)
            and WILD_NAME.search(ELSEWHERE.sub("", cmd))
            and re.search(r"python[\d.]*\s+(-\w*c\b|-\s|-$)|python[\d.]*.*<<", cmd)):
        return ("python scanning every puzzles/**/*.json. To read ONE puzzle: "
                "`python3 tools/puzzle_paths.py <id>` prints its file (then Read it), and "
                "`python3 tools/annotate_check.py --show <id> 6-down ...` prints clues as filed. "
                "For several ids, glob each file by name: glob.glob(f'puzzles/*/*/{i}.json')")
    # $(...) and backticks run too: judge their bodies as commands.
    for sub in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", cmd):
        for body in sub:
            if body:
                v = _command_verdict(body, depth + 1)
                if v:
                    return v
    for seg in SPLIT.split(cmd):
        seg = seg.strip().lstrip("({ ").strip()
        if not seg:
            continue
        v = _argv_verdict(_tokens(seg), depth)
        if v:
            return v
    return None


def verdict(command):
    """Why `command` must not run here, or None if it may."""
    return _command_verdict(command or "")


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    if data.get("tool_name") != "Bash":
        return 0
    tool_input = data.get("tool_input") or {}
    command = tool_input.get("command", "")
    # A hint run's (CT_TASK_PUZZLE: tools/puzzle_worker.sh) loop over literal words, written out:
    # the CLI refuses the loop's variable, and checks the plain commands one by one.
    plain = unroll_loops.unroll(command) if os.environ.get("CT_TASK_PUZZLE") else None
    heavy = verdict(command) or (plain and verdict(plain))
    why = REASON % heavy if heavy else sparse_verdict(command, data.get("cwd") or os.getcwd())
    if why:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": why}}))
    elif plain:
        # No permissionDecision: an "allow" here would skip the check.
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "updatedInput": {**tool_input, "command": plain}}}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
