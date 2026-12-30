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
    show, add, commit, a bounded `git log -5` or `git log --since=3.days -- <file>`
    and the like. With a path, -n bounds nothing: git walks on for the matches.
  - in a linked worktree, a `git sparse-checkout` that brings in a whole paper
    of puzzles or all of them (see `sparse_verdict`).
  - a walk of the media disk (the local config's media_root): find, bfs, fd, du,
    tree, ls -R, grep -r, rg over a folder, or a shell glob with a wildcard in a
    folder part (see `media_verdict`). `media_manifest.py where` answers instead.
  - on the same machine, the same walks (and `git grep`) over the whole puzzle corpus: a checkout's root,
    puzzles/, clues_only/ or a whole paper (see `corpus_verdict`).
A command is split where the shell would split it (`_parse`): quoted text is
data to the programs in DATA_PROGRAMS, and is split as if bare for any other,
since it may run it. A command that will not parse is split at every operator.
What stays allowed: node --check, ruff, git, gh, reads, tools/prereset_*,
track-job.sh and wake.sh (track-job.sh --run is looked through: what it
wraps is judged like any other command).
"""
import json
import os
import re
import shlex
import sys

import local_config
import unroll_loops

REASON = ("Paul: run it in CI, not on this box - push and let tests.yml (or a "
          "workflow_dispatch) do it. Nothing in this command ran. Blocked by tools/local_guard.py: %s")

SPARSE_REASON = ("`%s` fills this worktree with whole papers of puzzles, gigabytes the host does not have. Add only the "
                 "years you need: `python3 tools/tree_puzzles.py ID [ID ...]`, or `--year PAPER/YEAR` for a puzzle not "
                 "in HEAD. Nothing in this command ran. Blocked by tools/local_guard.py.")

MEDIA_REASON = ("%s walks the media disk, a spinning drive that is never searched. Ask the lists on the SSD for an "
                "edition's folder: `python3 tools/media_manifest.py where 'listener_1959-09-17*'` (a glob on the item, "
                "the edition dir or item/dir), then ls that one folder or Read one named file. Nothing in this command "
                "ran. Blocked by tools/local_guard.py.")

CORPUS_REASON = ("%s walks the whole puzzle corpus (hundreds of thousands of files), which runs for minutes and "
                 "starves the disk. Search named paths instead: `git grep PATTERN -- tools web tests docs`. A puzzle's "
                 "file is puzzles/<paper>/<year>/<id>.json: `python3 tools/puzzle_paths.py <id>` prints it, and in a "
                 "tree without it `python3 tools/tree_puzzles.py <id>` adds it. Nothing in this command ran. Blocked "
                 "by tools/local_guard.py.")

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
#: Python code that can start a program, so its quoted text may be a command.
PY_RUNS = re.compile(r"subprocess|\bsystem\b|popen|\bspawn|\bexec[lv]")
#: Programs that never run their quoted arguments as shell (git's exceptions are GIT_RUNS; Python's, PY_RUNS).
DATA_PROGRAMS = {"git", "gh", "wake.sh", "track-job.sh", "push_checked.sh", "grep", "egrep", "fgrep", "rg", "echo",
                 "printf", "cat", "head", "tail", "ls", "wc", "sed", "sort", "uniq", "cut", "tr", "jq", "cd", "true"}
#: A git argument that makes git run a string.
GIT_RUNS = re.compile(r"^(-x.*|--exec(=.*)?|--extcmd(=.*)?|-c|config|foreach|run|filter-branch)$")
#: Programs whose heredoc is a message or a document, never run.
MESSAGE_TAKERS = {"git", "gh", "wake.sh", "track-job.sh", "push_checked.sh"}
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
#: With a path, -n does not stop the walk (it goes on for the Nth match): only a
#: start date or a revision range does.
GIT_PATH_BOUND = re.compile(r"^(--since(=.*)?|--after(=.*)?|\^.+)$|\.\.")
#: A word git reads as a path although no "--" says so.
GIT_PATHISH = re.compile(r"\.[A-Za-z]\w{0,5}$|/$|^(\.|docs|evidence|puzzles|sync|tests|tools|web)(/|$)")
#: Options whose next word is a value, not a path.
GIT_VALUED = {"--grep", "--author", "--committer", "--format", "--pretty", "--date", "-n",
              "--max-count", "--since", "--after", "--until", "--before"}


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
    paths = after or [a for n, a in enumerate(revs) if not a.startswith("-")
                      and ".." not in a and GIT_PATHISH.search(a)
                      and not (n and revs[n - 1] in GIT_VALUED)]
    if paths and sub in ("log", "rev-list", "shortlog", "whatchanged"):
        if any(GIT_PATH_BOUND.search(a) for a in revs):
            return None
        fixed = ["git", *rest[:i + 1], "--since=3.days", *args]
        return (f"git {sub} with a path walks all history hunting matches, which -n does not "
                f"bound: run `{' '.join(shlex.quote(a) for a in fixed)}`")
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


#: Shell wildcards, and what a quoted or escaped one is swapped for so only the shell's own stay.
WILD, MASK = "*?[", "\x01\x02\x03"
QUOTED = re.compile(r"""\\.|'[^']*'|"(?:\\.|[^"\\])*\"""", re.DOTALL)
TO_MASK, UNMASK = str.maketrans(WILD, MASK), str.maketrans(MASK, WILD)
#: A last path part that names a file, which rg reads without walking anything.
FILE_NAME = re.compile(r"\.[A-Za-z][A-Za-z0-9]{0,5}$")


#: Per walking program: the short letters and long options whose next word is a value, not a path.
VALUED = {
    "grep": ("efmABCdD", {"--regexp", "--file", "--max-count", "--include", "--exclude", "--exclude-dir",
                          "--after-context", "--before-context", "--context"}),
    "rg": ("efgtTmMABCdEjr", {"--regexp", "--file", "--glob", "--iglob", "--type", "--type-not", "--max-count",
                              "--max-depth", "--maxdepth", "--after-context", "--before-context", "--context",
                              "--max-columns", "--max-filesize", "--threads", "--sort", "--sortr", "--color"}),
    "fd": ("etdEcjoS", {"--extension", "--type", "--max-depth", "--exclude", "--search-path", "--base-directory"}),
    "du": ("dtB", {"--max-depth", "--threshold", "--block-size", "--exclude"}),
    "tree": ("LIPo", set()),
    "ls": ("IwT", set()),
}
VALUED.update(egrep=VALUED["grep"], fgrep=VALUED["grep"], fdfind=VALUED["fd"])
#: Per walking program, the options that bound how deep it goes (du's --max-depth bounds only what it prints).
DEPTH_OPTS = {"find": ("-maxdepth",), "bfs": ("-maxdepth",), "rg": ("-d", "--max-depth", "--maxdepth"),
              "fd": ("-d", "--max-depth"), "fdfind": ("-d", "--max-depth"), "tree": ("-L",)}
REDIRECT = re.compile(r"^(\d*|&)(<<<|<<|>>|[<>])&?")


def _walk(argv, fed=False):
    """(program, arguments, folders it walks, depth bound or None) of the simple command `argv` (quoted
    wildcards masked, and left masked in the folders), or None if it walks nothing. `fed`: stdin is a pipe."""
    words, i = [], 1
    while i < len(argv):
        m = REDIRECT.match(argv[i])
        if m:
            fed = fed or "<" in m.group()
            i += 1 if argv[i][m.end():] else 2
        else:
            words.append(argv[i])
            i += 1
    prog, rest = os.path.basename(argv[0]), [a.translate(UNMASK) for a in words]
    letters, longs = VALUED.get(prog, ("", set()))
    named, value = [], False
    for word, a in zip(words, rest):
        if value:
            value = False
        elif a.startswith("-") and len(a) > 1:
            value = a in longs or a[1] != "-" and next(
                (n == len(a) - 2 for n, c in enumerate(a[1:]) if c in letters), False)
        else:
            named.append(word)
    short = "".join(a[1:] for a in rest if re.match(r"^-[A-Za-z]+$", a))
    depth = None
    for n, a in enumerate(rest):
        for opt in DEPTH_OPTS.get(prog, ()):
            got = rest[n + 1:n + 2] if a == opt else [a[len(opt):].lstrip("=")] if a.startswith(opt) else []
            if got and got[0].isdigit():
                depth = int(got[0])
    if prog in ("find", "bfs"):
        args = [w for w in words if w not in ("-H", "-L", "-P")]
        end = next((n for n, w in enumerate(args) if w[:1] in ("-", "(", "!")), len(args))
        paths = args[:end] or ["."]
    elif prog in ("du", "tree") or prog == "ls" and ("R" in short or "--recursive" in rest):
        paths = named or ["."]
    elif prog in ("fd", "fdfind"):
        paths = named[1:] + [a.split("=", 1)[1] for a in rest if a.startswith(("--search-path=", "--base-directory="))]
        paths += [rest[n + 1] for n, a in enumerate(rest[:-1]) if a in ("--search-path", "--base-directory")]
        paths = paths or ["."]
    elif prog == "rg" or prog in ("grep", "egrep", "fgrep") and (
            re.search("[rR]", short) or {"--recursive", "--dereference-recursive", "--directories=recurse"} & set(rest)):
        if {"--help", "--version", "--type-list"} & set(rest):
            return None
        given = any(a == "--files" or a.startswith(("--regexp", "--file=")) or re.match(r"^-[A-Za-z]*[ef]", a)
                    for a in rest)
        paths = named if given else named[1:]
        if not paths and not (prog == "rg" and fed and "--files" not in rest):
            paths = ["."]
        if prog == "rg":
            paths = [p for p in paths if not FILE_NAME.search(os.path.basename(p.translate(UNMASK)))]
    else:
        return None
    return prog, rest, paths, depth


def _walked(command, cwd, judge, depth=0):
    """The first answer `judge(argv, cwd, fed)` gives for a simple command of `command`, run in `cwd`: argv with
    quoted wildcards masked, the folder it is in after any `cd`, and whether a pipe feeds it."""
    if depth > 4:
        return None
    try:
        parts = [(s.text, s.subs, s.bodies, s.piped) for s in _parse(command)[0]]
    except (ValueError, RecursionError):
        parts = [(s, [], [], False) for s in SPLIT.split(command)]
    fed = False
    for text, subs, bodies, piped in parts:
        masked = QUOTED.sub(lambda m: m.group().translate(TO_MASK), text)
        argv = _tokens(masked.strip().lstrip("({ "))
        while argv and argv[0] in LEADS:
            argv = argv[1:]
        argv = _strip(argv)
        if argv and os.path.basename(argv[0]) == "track-job.sh" and "--" in argv:
            argv = _strip(argv[argv.index("--") + 1:])
        prog = os.path.basename(argv[0]) if argv else ""
        inner = list(subs)
        if prog in SHELLS:
            inner += [argv[i + 1] for i, a in enumerate(argv[:-1]) if re.match(r"^-[a-z]*c$", a)]
            inner += [body for body, _ in bodies]
        elif prog == "eval":
            inner.append(" ".join(argv[1:]))
        elif prog == "ssh":  # the far command: one quoted word, or the words after the host
            inner += [a for a in argv[1:] if " " in a] + [" ".join(argv[2:])]
        for body in inner:
            if why := _walked(body.translate(UNMASK), cwd, judge, depth + 1):
                return why
        if prog == "cd" and argv[1:]:
            cwd = os.path.join(cwd, os.path.expanduser(argv[-1].translate(UNMASK)))
        elif argv and (why := judge(argv, cwd, fed)):
            return why
        fed = piped
    return None


def _media_disk():
    """The media disk's mount, or None. Only the home server's local config sets one (not CI, not a cloud
    session), so it also says whether the walks below are refused here."""
    root = local_config.get("media_root").rstrip("/")
    if root in ("", local_config.DEFAULTS["media_root"]):
        return None
    return os.path.normpath(os.path.expanduser(root))


def _full(word, cwd):
    return os.path.normpath(os.path.join(cwd, os.path.expanduser(word)))


def _shown(prog, rest):
    return f"`{' '.join([prog, *rest])[:200]}`"


def _media_walk(argv, cwd, fed, root):
    """Why the simple command `argv`, run in `cwd`, walks the disk at `root`, or None."""
    def on_disk(path):
        return path == root or path.startswith(root + os.sep)

    def reaches(path):  # a walk from here goes over the disk
        return on_disk(path) or root.startswith(path.rstrip(os.sep) + os.sep)

    for word in argv:
        path = _full(word, cwd)
        if on_disk(path) and any(c in part for part in path.split(os.sep)[:-1] for c in WILD):
            return f"the glob `{word.translate(UNMASK)}`"
    walk = _walk(argv, fed)
    if walk and any(reaches(_full(p.translate(UNMASK), cwd)) for p in walk[2]):
        return _shown(*walk[:2])
    return None


def media_verdict(command, cwd):
    """Why `command`, run in `cwd`, would walk the media disk, or None. No disk is touched to judge it."""
    root = _media_disk()
    return root and _walked(command, cwd, lambda *a: _media_walk(*a, root))


#: This checkout, or the main one it is a worktree of: a walk from above it goes through every tree.
CHECKOUT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))).split(os.sep + ".claude" + os.sep)[0]


def _holds_corpus(path, levels=None):
    """Whether a walk from `path`, `levels` deep at most, goes over the puzzle files: from a checkout's root or
    above it, its .git, puzzles/, clues_only/ or a whole paper. A year's folder and tools/ are small."""
    tree = path
    while not os.path.isfile(os.path.join(tree, "tools", "local_guard.py")) and tree != os.path.dirname(tree):
        tree = os.path.dirname(tree)
    if tree != os.path.dirname(tree):
        rel = [p for p in os.path.relpath(path, tree).split(os.sep) if p != "."]
        heavy = (not rel or rel in ([".claude"], [".claude", "worktrees"])
                 or rel[0] in (".git", "puzzles", "clues_only") and len(rel) <= 2)
        at = len(rel)
    else:
        above = path.rstrip(os.sep) + os.sep
        heavy = (CHECKOUT + os.sep).startswith(above)
        at = -len([p for p in CHECKOUT[len(above):].split(os.sep) if p])
    # A puzzle file is four levels down (puzzles/paper/year/id.json): listing three deep stops at the years.
    return heavy and (levels is None or at + levels > 3)


def _walk_start(word, cwd):
    """(folder a walk of the shell word really starts from, levels of wildcard below it), or None for a glob
    that matches only files by their extension."""
    parts = _full(word, cwd).split(os.sep)
    first = next((n for n, p in enumerate(parts) if any(c in p for c in WILD)), None)
    if first is None:
        return os.sep.join(parts).translate(UNMASK) or os.sep, 0
    if first == len(parts) - 1 and FILE_NAME.search(parts[-1]):
        return None
    return os.sep.join(parts[:first]).translate(UNMASK) or os.sep, len(parts) - first


def _git_grep_walk(argv, cwd):
    """Why this `git grep` reads the whole corpus, or None. With no path it reads every file under its folder."""
    rest, i = [a.translate(UNMASK) for a in argv[1:]], 0
    while i < len(rest) and rest[i].startswith("-"):
        if rest[i] == "-C" and i + 1 < len(rest):
            cwd = _full(rest[i + 1], cwd)
        i += 2 if rest[i] in ("-C", "-c", "--git-dir", "--work-tree") else 1
    if rest[i:i + 1] != ["grep"]:
        return None
    args = rest[i + 1:]
    cut = args.index("--") if "--" in args else len(args)
    named, given, value = [], False, False
    for a in args[:cut]:
        if value:
            value = False
        elif a.startswith("-") and len(a) > 1:
            given = given or bool(re.match(r"^-[A-Za-z]*[ef]", a))
            value = bool(re.match(r"^-[A-Za-z]*[efABCm]$", a)) or a in ("--max-depth", "--threads")
        else:
            named.append(a)
    paths = named if given else named[1:]
    if "--" in args:
        paths = args[cut + 1:]
    else:  # a word that is no file here is a revision
        paths = [p for p in paths if p.startswith(":") or any(c in p for c in WILD) or os.path.exists(_full(p, cwd))]
    excluded = [p for p in paths if re.match(r"^:(!|\^|\(exclude\))", p)]
    paths = [p for p in paths if p not in excluded]
    for p in paths or ["."]:
        parts = re.sub(r"^:(/|\([a-z,]*\))", "", p).split("/")
        first = next((n for n, x in enumerate(parts) if any(c in x for c in WILD)), len(parts))
        # git's wildcards cross folders, and the puzzles are all .json.
        if first < len(parts) and FILE_NAME.search(parts[-1]) and not parts[-1].endswith(".json"):
            continue
        start = _full("/".join(parts[:first]) or ".", cwd)
        if _holds_corpus(start) and not (os.path.basename(start) != "puzzles"
                                         and any(x.rstrip("/").endswith("puzzles") for x in excluded)):
            return _shown("git", rest)
    return None


def _corpus_walk(argv, cwd, fed):
    """Why the simple command `argv`, run in `cwd`, walks the whole puzzle corpus, or None."""
    if os.path.basename(argv[0]) == "git":
        return _git_grep_walk(argv, cwd)
    walk = _walk(argv, fed)
    if not walk:
        return None
    prog, rest, paths, depth = walk
    for start in filter(None, (_walk_start(p, cwd) for p in paths)):
        folder, below = start
        if _holds_corpus(folder, None if depth is None else depth + below):
            return _shown(prog, rest)
    return None


def corpus_verdict(command, cwd):
    """Why `command`, run in `cwd`, would walk the whole puzzle corpus on the home server, or None."""
    return _media_disk() and _walked(command, cwd, _corpus_walk)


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
    if prog == "eval":
        return _command_verdict(" ".join(rest), depth + 1)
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


class _Segment:
    """One simple command, cut at the operators the shell itself would cut at."""

    def __init__(self):
        self.raw = ""       # as written, comments and continuations gone
        self.text = ""      # raw with each substitution as `$_` and heredoc marks gone
        self.subs = []      # bodies of its $(...) and backticks
        self.bodies = []    # (body, delimiter was quoted) of its heredocs
        self.redirect = False
        self.piped = False  # its output feeds the next segment

    def add(self, raw, text=None):
        self.raw += raw
        self.text += raw if text is None else text


HEREDOC = re.compile(r"""<<(-?)[ \t]*((?:\\.|'[^'\n]*'|"[^"\n]*"|[^\s;|&()<>'"\\])+)""")
SINGLE_QUOTED = re.compile(r"'[^']*'|\$'(?:\\.|[^'\\])*'", re.DOTALL)


def _closing_tick(s, i):
    """(body, end) of the backtick substitution opening at s[i]."""
    j = i + 1
    while j < len(s):
        if s[j] == "\\":
            j += 2
        elif s[j] == "`":
            return re.sub(r"\\([`\\$])", r"\1", s[i + 1:j]), j + 1
        else:
            j += 1
    raise ValueError("unclosed backtick")


def _substitution(s, i):
    """(body or None for arithmetic, end) of the `$(` or backtick at s[i]."""
    if s[i] == "`":
        return _closing_tick(s, i)
    if s.startswith("$((", i):
        depth, j = 0, i + 1
        while j < len(s):
            depth += {"(": 1, ")": -1}.get(s[j], 0)
            j += 1
            if not depth:
                inner = s[i + 3:j - 2]
                if "$(" not in inner and "`" not in inner:
                    return None, j
                break
    end = _parse(s, i + 2, closer=True)[1]
    return s[i + 2:end - 1], end


def _take_substitution(s, i, seg):
    body, end = _substitution(s, i)
    if body is None:
        seg.add(s[i:end])
    else:
        seg.subs.append(body)
        seg.add(s[i:end], "$_")
    return end


def _double_quoted(s, i, seg):
    """Read the double-quoted string opening at s[i] into `seg`; return where it ends."""
    seg.add('"')
    i += 1
    while i < len(s):
        if s[i] == '"':
            seg.add('"')
            return i + 1
        if s[i] == "\\":
            seg.add(s[i:i + 2])
            i += 2
        elif s[i] == "`" or s.startswith("$(", i):
            i = _take_substitution(s, i, seg)
        else:
            seg.add(s[i])
            i += 1
    raise ValueError("unclosed double quote")


def _heredoc_body(s, i, dash, delim, closer):
    """(body, end) of the heredoc whose body starts at s[i]."""
    j = i
    while j < len(s):
        eol = s.find("\n", j)
        eol = len(s) if eol < 0 else eol
        line = s[j:eol].lstrip("\t") if dash else s[j:eol]
        if line == delim:
            return s[i:j], min(eol + 1, len(s))
        if closer and line.startswith(delim + ")"):
            return s[i:j], eol - len(line) + len(delim)
        j = eol + 1
    raise ValueError("unclosed heredoc")


def _parse(s, i=0, closer=False):
    """(segments, end) of the shell text at s[i:]; with `closer`, up to the `)` that closes a substitution.
    Raises ValueError on what it cannot follow."""
    segs, seg, pending, depth, word_start = [], _Segment(), [], 0, True

    def cut(piped=False):
        nonlocal seg
        seg.piped = piped
        segs.append(seg)
        seg = _Segment()

    while i < len(s):
        c = s[i]
        starts, word_start = word_start, c in " \t\n;|&()<>"
        if c == "\\":
            if s[i + 1:i + 2] == "\n":
                word_start = starts
            else:
                seg.add(s[i:i + 2])
            i += 2
        elif c == "#" and starts and seg.raw.count("{") <= seg.raw.count("}"):  # not inside ${...}
            end = s.find("\n", i)
            i = len(s) if end < 0 else end
        elif c == "'" or s.startswith("$'", i):
            m = SINGLE_QUOTED.match(s, i)
            if not m:
                raise ValueError("unclosed single quote")
            seg.add(m.group())
            i = m.end()
        elif c == '"':
            i = _double_quoted(s, i, seg)
        elif c == "`" or s.startswith("$(", i):
            i = _take_substitution(s, i, seg)
        elif s.startswith("<<<", i):
            seg.add("<<<")
            i += 3
        elif s.startswith("<<", i):
            m = HEREDOC.match(s, i)
            if not m:
                raise ValueError("heredoc with no delimiter")
            word = m.group(2)
            delim = re.sub(r"""\\(.)|['"]""", lambda q: q.group(1) or "", word)
            pending.append((seg, m.group(1), delim, delim != word))
            seg.add(m.group(), " ")
            i = m.end()
        elif c == "&" and (i and s[i - 1] in "<>" or s[i + 1:i + 2] == ">"):
            seg.add(c)  # 2>&1, &>file
            i += 1
        elif c == "\n":
            cut()
            i += 1
            for owner, dash, delim, quoted in pending:
                body, i = _heredoc_body(s, i, dash, delim, closer)
                owner.bodies.append((body, quoted))
            pending = []
        elif c in ";|&":
            op = s[i:i + 2] if s[i:i + 2] in ("||", "&&", "|&", ";;") else c
            cut(piped=op in ("|", "|&"))
            i += len(op)
        elif c == "(":
            depth += 1
            cut()
            i += 1
        elif c == ")":
            if closer and not depth:
                if pending:
                    raise ValueError("heredoc with no body")
                cut()
                return segs, i + 1
            depth -= 1
            cut()
            i += 1
        else:
            seg.redirect = seg.redirect or c == ">"
            seg.add(c)
            i += 1
    if closer or pending:
        raise ValueError("unclosed substitution or heredoc")
    cut()
    return segs, i


def _program(seg):
    """(program, arguments) of a segment, past `then`, `do` and the wrappers."""
    argv = _tokens(seg.text)
    while argv and argv[0] in LEADS:
        argv = argv[1:]
    argv = _strip(argv)
    return (os.path.basename(argv[0]), argv[1:]) if argv else ("", [])


def _keeps_quotes(seg):
    """Whether the segment's program leaves its quoted text as text."""
    prog, rest = _program(seg)
    if prog == "git":
        return not any(GIT_RUNS.match(a) for a in rest)
    if prog in ("echo", "printf", "cat") and seg.redirect:
        return False  # it may be writing a script
    if PYTHONS.match(prog):
        return not PY_RUNS.search(seg.raw)
    return prog in DATA_PROGRAMS or prog.startswith("prereset_")


def _runs_text(seg):
    """Whether the segment makes a shell run text from elsewhere in the command: a heredoc, a pipe, a variable."""
    prog, rest = _program(seg)
    if prog == "eval" or prog in ("source", ".") and any(a.startswith(("<", "/dev/")) for a in rest):
        return True
    if prog not in SHELLS:
        return False
    for i, a in enumerate(rest):
        if re.match(r"^-[a-z]*c$", a):
            return bool(seg.subs) or "$" in "".join(rest[i + 1:i + 2])
    args, target = [], False
    for a in rest:
        if target:
            target = False
        elif re.match(r"^\d*[<>&]", a):
            target = bool(re.match(r"^\d*(<<<|<|>>|>|&>)$", a))
        elif not a.startswith("-"):
            args.append(a)
    return "-s" in rest or not args


def _named(why, part):
    """The refusal, naming the part of the command it is about (the innermost, once)."""
    if "(refused part: " in why:
        return why
    part = " ".join(part.split())
    return f"{why} (refused part: `{part[:200]}{'...' if len(part) > 200 else ''}`)"


def _split_everywhere(text, depth):
    """The verdict on `text` cut at every operator, quoted or not: for text that may be run."""
    # $(...) and backticks run too: judge their bodies as commands.
    for sub in re.findall(r"\$\(([^()]*)\)|`([^`]*)`", text):
        for body in sub:
            if body:
                v = _command_verdict(body, depth + 1)
                if v:
                    return v
    for seg in SPLIT.split(text):
        seg = seg.strip().lstrip("({ ").strip()
        if not seg:
            continue
        v = _argv_verdict(_tokens(seg), depth)
        if v:
            return _named(v, seg)
    return None


def _body_verdict(body, depth):
    """The verdict on the $(...) and backticks the shell expands in an unquoted heredoc."""
    i = 0
    while i < len(body):
        if body[i] == "\\":
            i += 2
        elif body[i] == "`" or body.startswith("$(", i):
            try:
                sub, i = _substitution(body, i)
            except ValueError:
                return _split_everywhere(body, depth)
            if sub and (v := _command_verdict(sub, depth + 1)):
                return v
        else:
            i += 1
    return None


def _segments_verdict(segs, depth, run_all, message):
    """`run_all`: some shell here runs text from elsewhere, so no quoted text or heredoc is safe.
    `message`: these are inside an argument to a program that only reads it."""
    run_all = run_all or any(_runs_text(s) for s in segs)
    keeps, downstream = [False] * len(segs), True
    for i in reversed(range(len(segs))):
        keeps[i] = not run_all and _keeps_quotes(segs[i]) and (not segs[i].piped or downstream)
        downstream = keeps[i]
    for seg, data in zip(segs, keeps):
        v = _argv_verdict(_tokens(seg.text.strip().lstrip("{ ")), depth)
        if v:
            return _named(v, seg.raw)
        if not data and (v := _split_everywhere(seg.raw, depth)):
            return v
        for sub in seg.subs:
            if v := _command_verdict(sub, depth + 1, run_all, data):
                return v
        prog = _program(seg)[0]
        for body, quoted in seg.bodies:
            prose = data and (prog in MESSAGE_TAKERS or prog == "cat" and message and not seg.piped)
            if not prose:
                v = _split_everywhere(body, depth)
            elif not quoted:
                v = _body_verdict(body, depth)
            if v:
                return v
    return None


def _command_verdict(cmd, depth=0, run_all=False, message=False):
    if depth > 4:
        return None
    first = _strip(_tokens(cmd.lstrip()))[:1]
    first = os.path.basename(first[0]) if first else ""
    try:
        segs = _parse(cmd)[0]
    except (ValueError, RecursionError):
        segs = None
        if first in ALLOWED_PROGRAMS and "<<" in cmd:
            cmd = cmd.split("\n", 1)[0]  # a commit message body is prose, not commands
    # A python that scans every puzzle: inline (-c), heredoc or stdin.
    if (first not in ALLOWED_PROGRAMS and PUZZLE_SCAN.search(cmd)
            and PUZZLE_WORD.search(cmd) and JSON_WORD.search(cmd)
            and WILD_NAME.search(ELSEWHERE.sub("", cmd))
            and (run := re.search(r"python[\d.]*\s+(-\w*c\b|-\s|-$)|python[\d.]*.*<<", cmd))):
        return _named("python scanning every puzzles/**/*.json. To read ONE puzzle: "
                      "`python3 tools/puzzle_paths.py <id>` prints its file (then Read it), and "
                      "`python3 tools/annotate_check.py --show <id> 6-down ...` prints clues as filed. "
                      "For several ids, glob each file by name: glob.glob(f'puzzles/*/*/{i}.json')",
                      cmd[run.start():].split("\n", 1)[0])
    if segs is None:
        return _split_everywhere(cmd, depth)
    return _segments_verdict(segs, depth, run_all, message)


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
    cwd = data.get("cwd") or os.getcwd()
    why = REASON % heavy if heavy else sparse_verdict(command, cwd)
    walk = not why and (media_verdict(command, cwd) or (plain and media_verdict(plain, cwd)))
    if walk:
        why = MEDIA_REASON % walk
    elif not why:
        walk = corpus_verdict(command, cwd) or (plain and corpus_verdict(plain, cwd))
        why = walk and CORPUS_REASON % walk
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
