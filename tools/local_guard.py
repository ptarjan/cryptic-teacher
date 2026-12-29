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


def _media_walk(argv, cwd, root):
    """Why the simple command `argv` (quoted wildcards masked), run in `cwd`, walks the disk at `root`, or None."""
    def full(word):
        return os.path.normpath(os.path.join(cwd, os.path.expanduser(word)))

    def on_disk(path):
        return path == root or path.startswith(root + os.sep)

    def reaches(path):  # a walk from here goes over the disk
        return on_disk(path) or root.startswith(path.rstrip(os.sep) + os.sep)

    for word in argv:
        path = full(word)
        if on_disk(path) and any(c in part for part in path.split(os.sep)[:-1] for c in WILD):
            return f"the glob `{word.translate(UNMASK)}`"
    prog, rest = os.path.basename(argv[0]), [a.translate(UNMASK) for a in argv[1:]]
    named = [a for a in rest if not a.startswith("-") and not re.match(r"^\d*[<>]", a)]
    short = "".join(a[1:] for a in rest if re.match(r"^-[A-Za-z]+$", a))
    if prog in ("find", "bfs"):
        args = [a for a in rest if a not in ("-H", "-L", "-P")]
        end = next((i for i, a in enumerate(args) if a[:1] in ("-", "(", "!")), len(args))
        paths = args[:end] or ["."]
    elif prog in ("du", "tree") or prog == "ls" and ("R" in short or "--recursive" in rest):
        paths = named or ["."]
    elif prog in ("fd", "fdfind"):
        paths = named[1:] or ["."]
        paths += [a.split("=", 1)[1] for a in rest if a.startswith(("--search-path=", "--base-directory="))]
    elif prog == "rg" or prog in ("grep", "egrep", "fgrep") and (
            re.search("[rR]", short) or {"--recursive", "--dereference-recursive", "--directories=recurse"} & set(rest)):
        given = any(a in ("-e", "-f", "--files") or a.startswith(("--regexp", "--file=")) for a in rest)
        paths = (named if given else named[1:]) or ["."]
        if prog == "rg":
            paths = [p for p in paths if not FILE_NAME.search(os.path.basename(full(p)))]
    else:
        return None
    if any(reaches(full(p)) for p in paths):
        return f"`{' '.join([prog, *rest])[:200]}`"
    return None


def media_verdict(command, cwd, depth=0):
    """Why `command`, run in `cwd`, would walk the media disk, or None. No disk is touched to judge it."""
    root = local_config.get("media_root").rstrip("/")
    if root in ("", local_config.DEFAULTS["media_root"]) or depth > 4:
        return None  # no media disk set on this machine
    root = os.path.normpath(os.path.expanduser(root))
    try:
        parts = [(s.text, s.subs, s.bodies) for s in _parse(command)[0]]
    except (ValueError, RecursionError):
        parts = [(s, [], []) for s in SPLIT.split(command)]
    for text, subs, bodies in parts:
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
            if why := media_verdict(body.translate(UNMASK), cwd, depth + 1):
                return why
        if prog == "cd" and argv[1:]:
            cwd = os.path.join(cwd, os.path.expanduser(argv[-1].translate(UNMASK)))
        elif argv and (why := _media_walk(argv, cwd, root)):
            return why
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
