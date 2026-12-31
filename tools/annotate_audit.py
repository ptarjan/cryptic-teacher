#!/usr/bin/env python3
"""What the annotation runs are spending their turns on, ranked — from the transcripts.

    python3 tools/annotate_audit.py              # last 48h vs the 48h before, ranked
    python3 tools/annotate_audit.py --hours 168  # a wider window
    python3 tools/annotate_audit.py --json
    python3 tools/annotate_audit.py --wake       # the daily job: save, wake with one fix target
    python3 tools/annotate_audit.py --wake --dry-run   # print the wake, send and record nothing

The bill is the fix loop. Nearly every headless annotate run fails its first
`tools/annotate_check.py`, and every turn after that re-sends the whole
transcript, so the next thing to fix is whichever check or refusal costs the
most sessions a turn. This reads the transcripts and says which, with no model
call: every figure is arithmetic over the JSONL the CLI already wrote.

--since/--until audit the sessions that ENDED (their last record) in [--since, --until), finished or
not: the ledger (annotate_ledger.py) partitions by end, so consecutive windows hold each run once.

A session is a transcript under $CLAUDE_CONFIG_DIR/projects/*cryptic*/ whose
first user message starts with turn_cost.ANNOTATE_PREFIX (or hands it over, as a cold-solve run does). Findings are ranked by the
share of the window's sessions they touch (one session counts once, however
many lines it produced), so the first line is what to fix next.

Error lines are named by the check that wrote them: every `f"{tag}: ..."`
message in tools/validate_annotations.py is read out of its AST and becomes a
pattern, so a reworded message moves with its check and nothing here has to be
kept in step by hand. A line no pattern matches is shown as its first words.

--wake is the scheduled form. It saves the report to .annotate_audit/ (ignored
by git) and wakes the room every run with exactly one fix target, chosen by
pick(): a finding the room was woken about that has since clearly grown (or a
cost or turns regression in one kind of run that is new or worse) comes first; otherwise the
highest-ranked finding not woken in the last COOLDOWN_DAYS, so successive days
work down the ranking instead of re-sending one item. Only findings touching at
least FIX_FLOOR of sessions qualify; when none does, it stays quiet. Each wake
is stamped on its item and appended to "attempts" in .annotate_audit/state.json,
and a target woken before says so, so the room knows the last fix did not move
it. Below MIN_SESSIONS sessions in the current window it reports and stays
quiet; a trend needs MIN_SESSIONS in both windows.
"""
import argparse
import ast
import collections
import datetime
import json
import os
import pathlib
import re
import signal
import sys
import time
import zlib

import gitio
import json_merge
import lean_tables
import token_prices
import transcripts
import wake_room
from turn_cost import (
    is_annotate_session,
    CLAUDE_DIR,
)

REPO = pathlib.Path(__file__).resolve().parent.parent
VALIDATOR = REPO / "tools" / "validate_annotations.py"


def validator_files():
    """The validator's source files: the entry point and the validate_* modules it re-exports
    (the checks, and so their messages, live in those). validate_scope.py is the CI scope
    decider, not a check."""
    return [VALIDATOR] + sorted(p for p in VALIDATOR.parent.glob("validate_*.py")
                                if p != VALIDATOR and p.name != "validate_scope.py")


def validator_source():
    """All of the validator's code as one text, for load_templates."""
    return "\n".join(p.read_text(encoding="utf-8") for p in validator_files())


# The scheduled run executes in a worktree (tools/annotate_audit.sh); what it
# last told the room lives in the main checkout so it survives the worktree.
STATE_DIR = gitio.live_checkout(REPO) / ".annotate_audit"
ROOM = os.environ.get("HOUSEHOLD_ROOM", "cryptic-crosswords")

# Priced by the session's own model id (token_prices), so runs with no .effort ("fable/?") cost the same.
RECENT_HOURS = 12          # the fix target is ranked on this many latest hours when they hold MIN_SESSIONS
MIN_SESSIONS = 30       # per window, before a trend or a finding may wake anyone
FIX_FLOOR = 0.03           # a finding must touch this share of sessions to be a fix target
COOLDOWN_DAYS = 7          # a woken finding is skipped this long unless it has grown
KEEP_ATTEMPTS = 60
WORSE_RATIO, WORSE_POINTS = 1.25, 0.10   # "clearly worse" than when last woken
REGRESSION = 0.15          # a kind of run's cost or turns up this much over what the window before says (group_rises)
FORGET_DAYS = 7            # a finding gone this long is new again if it returns
KEEP_REPORTS = 30
WHOLE_CLUES = 12           # a solo run that wrote this many clues annotated a puzzle, not a few redone clues

REFUSED = {  # tool_result error text -> kind; these are the permission layer saying no
    "brace with quote": "heredoc or inline fix script refused (brace with quote)",
    "multiple operations": "compound command refused (&&, ;, | or xargs)",
    "Output redirection": "output redirection outside the worktree refused",
    "was blocked": "path outside the worktree blocked",
    "sed command requires approval": "sed with a write flag refused",
    "requires approval": "command needs an approval the run cannot give",
    "needs approval": "command needs an approval the run cannot give",
}


# ---------------------------------------------------------------- rule names

# A message template with fewer literal characters than this matches nearly any line, so it
# would name every unmatched ERROR after itself (273 lines in 102 sessions were "shape_warnings").
MIN_TEMPLATE_CHARS = 12


def load_templates(source):
    """[(regex, check name, literal chars)] for every `f"{tag}: ..."` and
    `f"puzzle: ..."` message."""
    out = []
    for fn in ast.parse(source).body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        for node in ast.walk(fn):
            if not isinstance(node, ast.JoinedStr) or len(node.values) < 2:
                continue
            head, lit = node.values[0], node.values[1]
            if (isinstance(head, ast.FormattedValue) and isinstance(head.value, ast.Name)
                    and head.value.id == "tag" and isinstance(lit, ast.Constant)
                    and str(lit.value).startswith(": ")):
                body, prefix, first = node.values[1:], r"\S+", str(lit.value)
            elif isinstance(head, ast.Constant) and str(head.value).startswith("puzzle: "):
                body, prefix = node.values, ""
                first = ":" + " ".join(str(v.value) for v in body if isinstance(v, ast.Constant))[7:]
            else:
                continue
            parts, chars = [], 0
            for v in body:
                if isinstance(v, ast.Constant):
                    parts.append(re.escape(str(v.value)))
                    chars += len(str(v.value))
                else:
                    parts.append(".*?")
                if chars >= 40:
                    break
            # `f"{tag}: {p}"` passes on another function's message, and as a
            # pattern it would match every line, so it names nothing.
            words = re.sub(r"^(puzzle)?:", "", "".join(
                str(v.value) for v in body if isinstance(v, ast.Constant))).split()
            if not words:
                continue
            if chars < MIN_TEMPLATE_CHARS:
                continue    # shape_warnings' `{tag}: {k} {NAME}` is 5 literal chars: it matched every line
            name = fn.name
            if not name.startswith("check_"):
                # `f"{tag}: {field} contains ..."` opens with a bare ": ", so name it
                # by the literal words that follow the first placeholder.
                lead = first[2:].split() or words
                name = f"{fn.name}: {' '.join(lead[:4])}"
            out.append((re.compile(prefix + "".join(parts), re.DOTALL), name, chars))
    return out


def validator_templates():
    """load_templates(validator_source()), read one validator file at a time: each file's syntax tree is
    dropped before the next is parsed (the whole text's tree was ~55 MB at once). load_templates reads
    top-level functions only, so the files' templates are the joined text's, in the same order.
    Kept between processes while no validator file changes (lean_tables.cached): parsing them is ~0.35 CPU s, and
    annotate_check names every line of every report it prints."""
    def read():
        out = []
        for p in validator_files():
            out += load_templates(p.read_text(encoding="utf-8"))
        return out
    return lean_tables.cached("validator_templates", (*validator_files(), __file__), read)


# A message the validator no longer prints describes a check that has since
# changed, so its lines are named SUPERSEDED + check and kept out of the
# ranking: the fix for them has already landed.
SUPERSEDED = "superseded: "


def retired_templates(since, current):
    """Templates of every validator version in use since `since` that the
    current validator no longer has."""
    # In a snapshot (tools/nightly_worktree.sh CT_SNAPSHOT) the code has no history
    # of its own: it is read from the live checkout, at the commit the snapshot is of.
    rev = os.environ.get("CT_SNAPSHOT_REV")
    repo = gitio.live_checkout(REPO) if rev else REPO
    paths = [p.relative_to(REPO).as_posix() for p in validator_files()]
    revs = (gitio.out("log", "--format=%H", f"--since={since.isoformat()}", rev or "HEAD", "--", *paths,
                      repo=repo, check=False) or "").split()
    if not revs:
        return []
    # The id of every file of every old version, from one `git cat-file`: most are
    # the same file again, and each distinct one is parsed once, ever.
    named = gitio.out("cat-file", "--batch-check=%(objectname) %(objecttype)", repo=repo,
                      input="".join(f"{r}^:{p}\n" for r in revs for p in paths)).splitlines()
    ids = [w[0] if w[-1] == "blob" else None for w in map(str.split, named)]
    parsed = _blob_templates([i for i in dict.fromkeys(ids) if i], repo)
    out = {}
    for n in range(len(revs)):
        shown = [parsed[i] for i in ids[n * len(paths):(n + 1) * len(paths)] if i]
        if None in shown:       # a version that does not parse was never in use
            continue
        # load_templates reads top-level functions only, so the files' templates
        # in turn are those of their joined text.
        old = [t for one in shown for t in one]
        out.update((rx.pattern, t) for t in retire(old, current) for rx in [t[0]])
    return list(out.values())


def _blob_templates(ids, repo):
    """{blob id: load_templates of it, None if it does not parse} for `ids`, kept in _CACHE_DIR between
    runs: a blob never changes, so only a change to load_templates makes one be read again."""
    import inspect
    import pickle
    path = _CACHE_DIR / "audit-templates.pickle"
    reader = f"{MIN_TEMPLATE_CHARS}\n{inspect.getsource(load_templates)}"
    try:
        held = pickle.loads(path.read_bytes())
        books = held["blobs"] if held["reader"] == reader else {}
    except (OSError, ValueError, KeyError, TypeError, pickle.PickleError, EOFError, AttributeError, ImportError):
        books = {}
    new = [i for i in ids if i not in books]
    now = time.time()
    try:
        for i, data in zip(new, gitio.blobs(new, repo=repo)):
            try:
                books[i] = (now, load_templates(data.decode("utf-8")))
            except SyntaxError:
                books[i] = (now, None)
    finally:        # a run stopped while parsing keeps the ones it did
        if any(i in books for i in new):
            books.update((i, (now, books[i][1])) for i in ids if i in books)
            floor = now - KEEP_CACHE_DAYS * 86400
            keep = {i: v for i, v in books.items() if v[0] >= floor}
            try:
                _CACHE_DIR.mkdir(parents=True, exist_ok=True)
                json_merge.write_atomic(path, pickle.dumps({"reader": reader, "blobs": keep},
                                                           protocol=pickle.HIGHEST_PROTOCOL), sync=False)
            except OSError:
                pass
    return {i: books[i][1] for i in ids}


def retire(old, current):
    """The templates of `old` that `current` lacks, named SUPERSEDED + check."""
    have = {rx.pattern for rx, _, _ in current}
    return [(rx, SUPERSEDED + name, chars) for rx, name, chars in old if rx.pattern not in have]


# validate_annotations.backlog_errors' "3 clue(s) missing features, and this puzzle is allowed 0": one class
# per KEY, whatever the count ("missing wordplay.reversePhrase"). Named by its first words it was one class
# per count AND key (1,494 sessions of one fault ranked as dozens, 12-08); lumped as one class it hid ~15
# unrelated rules behind one label (a mute or a no-lever note on it covered them all).
_MISSING_LINE = re.compile(r"(?:[\w,]+: )?\d+ clue\(s\) missing (\S+?), and this puzzle")
# A quoted word, not the apostrophe of "the OCR's 'War secrets'": read as a quote, that one let the clue's
# own words into the name and made a class of every clue.
QUOTED = re.compile(r"(?<!\w)'[^']*'(?!\w)|\"[^\"]*\"")


def rule_name(line, templates, retired=()):
    """The check an ERROR line came from, or its first words if none matches.
    A line only a retired template matches is named SUPERSEDED + its check."""
    body = re.sub(r"^\s*ERROR:\s*", "", line).strip()
    missing = _MISSING_LINE.match(body)
    if missing:
        return f"missing {missing[1]}"
    for pool in (templates, retired):
        best = max(((c, n) for rx, n, c in pool if rx.match(body)), default=None)
        if best:
            return best[1]
    if body.startswith("schema:"):
        return "schema: " + re.sub(r"\$\.entries\[\d+\]\.?", "", body[7:]).strip()[:70]
    body = re.sub(r"^\S+:\s*", "", body)
    # 'wordplay: phrase([a job of team selection], "PICK A BACK"): the reading cuts ...' quotes the clue's own
    # parse before it says what is wrong: named by it, 933 sessions of one fault (12-08) were 1,100 classes.
    body = re.sub(r"^(wordplay: \w+)[(<].*[)\]]: ", r"\1: ", body)
    body = QUOTED.sub("'…'", body)
    return " ".join(body.split()[:7])


def stopped_names(text):
    """Why annotate_check refused to apply: each schema complaint, entry index dropped."""
    found = {"schema " + re.sub(r"\$\.entries\[\d+\]\.?", "", m).strip()
             for m in re.findall(r"SCHEMA (\$[^;\n]*)", text)}
    # apply_annotations' refusal: one "  <entry id>: finding" per line, after a header
    # that reads "refused to write, fix these in" or "refused to write — fix these in".
    listed = re.split(r"refused to write[^\n]*:\n", text, maxsplit=1)[1:]
    for line in (listed[0].split("\n\n")[0].splitlines() if listed else []):
        # a refusal may carry a tag before the id: "  QUOTE 9-across: indicator ..."
        m = re.match(r"\s+(?:[A-Z]+ )?\d+-(?:across|down)\s*(.*)$", line)
        if m:
            found.add(refusal_class(m.group(1)))
    if "STOPPED" in text:
        # The bag's compact() strips the header, leaving "  <id>: finding" lines (the
        # first unindented); the colon after the id tells them from walkthrough lines.
        for m in re.finditer(r"^[ \t]*(?:[A-Z]+ )?\d+-(?:across|down):[ \t]*(.*)$", text, re.MULTILINE):
            found.add(refusal_class(m.group(1)))
    # apply_annotations stops on one line, no list: "apply_annotations: <file> is not valid
    # JSON — Extra data at line 1 column 772, right after ..." (143 of the 150 sessions
    # once ranked as the bare STOPPED catch-all, 11-03..05; mend_json now shuts that shape).
    for m in re.finditer(r"^apply_annotations: \S+ is not valid JSON — ([A-Za-z' ]+?) at line", text, re.MULTILINE):
        found.add("file is not valid JSON: " + m.group(1))
    if not found:
        for m in re.finditer(r"^apply_annotations: (?:\S+\.json: )?([^\n]*)", text, re.M):
            found.add(refusal_class(m.group(1)))
    if found:
        return {f"apply refused: {f}" for f in found}
    crash = crash_name(text)
    if crash:
        return {crash}
    m = re.search(r"STOPPED — (.{0,200})", text)
    # The path ends the sentence the same way every time: one class, not one per series.
    if not m:
        return {"STOPPED: ?"}
    # An entry id ("20-across:", tagged or not) and the clue's own words are per-instance:
    # normalise_refusal cuts them, so every instance of one complaint is one name.
    rest = re.sub(r"^(?:[A-Z]+ )?\d+-(?:across|down)\s*:?\s*", "", m.group(1))
    return {"STOPPED: " + re.sub(r"puzzles/\S+", "<puzzle>", normalise_refusal(rest))}


def crash_name(text):
    """A Python traceback's final exception line as one class ("crashed: FileNotFoundError: No such
    file or directory"), paths, quoted words, [Errno N] and numbers cut; "" when text holds none."""
    if "Traceback (most recent call last):" not in text:
        return ""
    last = text.rsplit("Traceback (most recent call last):", 1)[1]
    # frames are indented; the exception line is the first unindented "Name[.Dotted]: message" after them
    m = re.search(r"^([A-Za-z_][\w.]*)(?::[ \t]*(.*))?$", last, re.MULTILINE)
    if not m:
        return ""
    msg = re.sub(r"\[Errno \d+\]\s*", "", m.group(2) or "")
    msg = QUOTED.sub("", msg)
    msg = re.sub(r"(?:[A-Za-z]:)?(?:/[^\s/'\"]+)+/?", "", msg)
    msg = re.sub(r"\d+", "N", msg)
    msg = " ".join(msg.replace(": :", ":").split()).strip(": ")
    return f"crashed: {m.group(1)}" + (f": {msg}" if msg else "")


def refusal_class(rest):
    """Name one apply_annotations refusal line (entry id already cut), with the clue's own
    words, numbers and offsets taken out so every instance of a class is one name."""
    rest = rest.lstrip(": ").strip()
    if "re-annotation list" in rest:
        why = re.search(r"still flagged: (\w+)", rest)
        return "redo gate: " + (why.group(1) if why else re.sub(r"\(.*?\)", "", rest)[:40].strip())
    if rest.startswith("this redo gives up"):
        return "redo gate: gives up what the hint had"
    named = (("name no span of the wordplay", "notes name no span"), ("unknown op", "unknown op"),
             ("does not give", "wordplay does not give the answer"),
             ("is not in the clue", "quote not in clue"))
    for needle, name in named:
        if needle in rest:
            return name
    return "schema " + normalise_refusal(rest)


def normalise_refusal(rest):
    """A refusal's wording with its instance parts out: entry paths, indexes, quoted words
    (the clue's own) and numbers, cut to the first nine words."""
    rest = re.sub(r"\$\.entries\[\d+\]\.?", "", rest.partition(" — ")[0])
    rest = re.sub(r"\[\d+\]", "[]", rest)
    if "missing required key" not in rest:    # the key named is the class; other quotes are the clue's
        rest = QUOTED.sub("'…'", rest)
    rest = re.sub(r"(?<![\w'])\d+", "N", rest)
    return " ".join(rest.split()[:9])


def failed_command(command):
    """The command whose status a Bash call returned: the last of a `;` or `|` chain.

    The commands before it ran and delivered their output, so naming the call by
    its first word blames a `cat` for the `ls` after it. Quoted strings and heredoc
    bodies are blanked first, so a `;` inside `python3 -c "..."` splits nothing."""
    body = re.sub(r"<<-?\s*['\"]?(\w+)['\"]?.*?\n\1\b", "", command, flags=re.DOTALL)
    body = re.sub(r"'[^']*'|\"(?:[^\"\\]|\\.)*\"", "''", body)
    return ([seg.strip() for seg in re.split(r"[;|\n]", body) if seg.strip()] or [""])[-1]


def tool_error_kind(tool, command, text):
    """Name a failed tool call, or None when nothing was wasted: annotate_check
    reporting errors, or an `ls` answering that a file is not there yet."""
    if ("annotate_check" in command or "annotate_bag.py check" in command
            or ("apply_solution.py" in command and re.search(r"--(check-only|view)\b", command))) and text.startswith("Exit code"):
        return None
    for needle, kind in REFUSED.items():
        if needle in text[:200]:
            return kind
    if re.search(r"no `[^`]+` in validate_annotations\.py", text):
        return "--explain given a field name, not a check name"
    if "File does not exist" in text:
        return f"{tool} of a file that does not exist"
    if "No changes to make" in text:
        return "Edit with old_string == new_string"
    if re.search(r"Found \d+ matches", text):
        return "Edit whose old_string matches more than once"
    if "String to replace not found" in text:
        return "Edit whose old_string is not in the file"
    if text.startswith("Exit code"):
        last = failed_command(command)
        if (re.match(r"ls\b", last) and "ls:" in text and all(
                "No such file or directory" in ln for ln in text.splitlines() if ln.startswith("ls:"))):
            return None     # an existence probe answered "not yet": no call wasted
        word = (last.split() or ["?"])[0]
        word = "python3 -c" if last.startswith("python3 -c") else word
        return f"{tool} `{word}` exited non-zero"
    return f"{tool}: " + " ".join(text.split()[:5])


# ---------------------------------------------------------------- one session

#: A Write aimed at an annotation file.
WRITE_ANN = re.compile(r"/_ann_[^/]*\.json$")


def text_of(content):
    if isinstance(content, str):
        return content
    return "\n".join(c.get("text", "") for c in content or [] if isinstance(c, dict))


#: The first line of the check's report when the run did not ask for it: a PostToolUse hook runs
#: annotate_check on the _ann file the run Wrote (annotate_check.hook) and the CLI keeps the
#: report in the transcript as an attachment, not as a Bash call's result.
HOOK_REPORT = "annotate_check.py {} ran on the file you just wrote; its report:"
HOOK_REPORT_RE = re.compile(r"annotate_check\.py (\S+) ran on the file you just wrote; its report:\n")
#: What the hook says when it ends the run at a clean check (a run's last word, never a report).
HOOK_CLEAN = "the check is clean"


def hook_report(rec):
    """(puzzle id, id of the Write it followed, report) when transcript record `rec` is the
    check report that hook handed back; (None, id of the Write, "") when it is the hook ending
    the run at a clean check (the CLI may keep the stop and not the report); else None."""
    att = rec.get("attachment") if rec.get("type") == "attachment" else None
    if not isinstance(att, dict) or not str(att.get("hookName", "")).startswith("PostToolUse:Write"):
        return None
    if att.get("type") == "hook_stopped_continuation":
        return (None, att.get("toolUseID"), "") if att.get("message") == HOOK_CLEAN else None
    if att.get("type") != "hook_additional_context":
        return None
    text = "\n".join(c for c in att.get("content") or [] if isinstance(c, str))
    m = HOOK_REPORT_RE.match(text)
    return (m.group(1), att.get("toolUseID"), text[m.end():]) if m else None


BAG_PREFIX = "Annotate these crosswords"
BAG_IDS = re.compile(r"^Annotate these crosswords[^:\n]*:\s*(.+?)\.(?:\s|$)", re.DOTALL)
ENTRY_KEY = re.compile(r'^\s*"\d+-(?:across|down)"\s*:\s*[{\[]', re.MULTILINE)


def is_audited(first_user):
    """An annotate run: solo, cold-solve handoff, or a bag of puzzles in one session."""
    return is_annotate_session(first_user) or (first_user or "").strip().startswith(BAG_PREFIX)


# A hint backfill: the burn's runs over already-annotated puzzles (a field added in place, a shape
# or blog redo, bagged or solo; the prompts in tools/prereset_backfill.sh). Their cost goes to the
# ledger as its own `kind: "hint"` row, never into the annotation window.
HINT_PREFIXES = ("In this repo, add the missing", "In this repo, the annotated crossword",
                 "These crosswords are already annotated")


def session_kind(first_user):
    """"annotate", "hint" (a backfill over annotated puzzles) or None for any other run."""
    text = (first_user or "").strip()
    if is_audited(text):
        return "annotate"
    return "hint" if text.startswith(HINT_PREFIXES) else None


def bag_ids(first_user):
    """The puzzle ids a bag session was handed; a solo or handoff run is one puzzle."""
    m = BAG_IDS.match((first_user or "").strip())
    return m.group(1).split() if m else []


def clues_written(writes):
    """Annotations in the session's annotation files: entry keys of the last Write to
    each tools/_ann_*.json (a solo file's keys, or every puzzle's keys in a bag file).
    A value is that count; a cache saved before counts were kept holds the file's text."""
    return sum(n if isinstance(n, int) else len(ENTRY_KEY.findall(n)) for n in writes.values())


USAGE_KEYS = ("input_tokens", "output_tokens", "cache_read_input_tokens",
              "cache_creation_input_tokens", "cache_creation")


def _slim_usage(usage):
    """The token counts token_prices.cost and _finish read; a turn's other usage fields would only fill the cache."""
    return {k: usage[k] for k in USAGE_KEYS if k in usage}


#: What a run's prompt or view holds when it was handed a page image to read, or clues to look at
#: again (annotate_check's view as JSON, or the lines of a bag's).
SCAN_SHOWN = re.compile(r'\bscan"?: "tools/_scan_')
RECHECK_SHOWN = re.compile(r'recheck, clue by clue: |"recheck": \{')


def _note_job(st, text):
    """Mark what the text a run was shown says its job is (work_group)."""
    st["scan"] = st.get("scan") or bool(SCAN_SHOWN.search(text))
    st["recheck"] = st.get("recheck") or bool(RECHECK_SHOWN.search(text))


def work_group(st, puzzles, clues):
    """The kind of run a session was, by what it was handed and the clues a puzzle it wrote: cost and
    turns are compared only within one. A redo of 2 clues a puzzle with a page scan to read is another
    job than a whole puzzle from clean text, and a whole Azed is another job than a whole FT."""
    job = ("recheck of withheld clues" if st.get("recheck")
           else "cold solve" if st["first_user"].startswith("Solve the cryptic") else "annotate")
    each = clues / puzzles
    band = ("no" if not clues else "up to 2" if each <= 2 else "2-5" if each <= 5
            else "5-12" if each < WHOLE_CLUES else f"{WHOLE_CLUES}+")
    # A whole puzzle's cost goes by its paper. A solo cold solve works a whole grid and may write no
    # clue, so its count cannot say so: a book's takes some seven times an FT's.
    whole = not st["ids"] and (clues >= WHOLE_CLUES or job == "cold solve")
    return (f"{'bag' if st['ids'] else 'solo'} {st['source'] + ' ' if whole else ''}{job}{' with a page scan' if st.get('scan') else ''}, "
            f"{band} clues a puzzle")


def _derive(st):
    """What _finish reads of the first prompt, kept in place of the prompt (a bag's runs to 5 KB)."""
    fu = st["first_user"]
    st["ids"] = bag_ids(fu)
    st["source"] = (re.search(r"\b([a-z]+)-\d+\b", fu) or [None, "?"])[1]
    st["first_user"] = fu[:120]


def _pack(text):
    return zlib.compress(text.encode("utf-8", errors="replace"), 1)


def _unpack(text):
    return zlib.decompress(text).decode("utf-8") if isinstance(text, bytes) else text


def _reject(st):
    """A transcript that is not a run of the wanted kind: all that is kept is the verdict (and the
    prompt's head), so the cache holds one tiny entry for it instead of a parse state."""
    head = (st.get("first_user") or "")[:120]
    st.clear()
    st.update(rejected=True, first_user=head)


def _new_state():
    return {"first_user": None, "t0": None, "t1": None, "model": None, "rejected": False,
            "turns": collections.OrderedDict(),      # message id -> (usage, after first check)
            "calls": {}, "check_ids": set(), "check_outs": [], "writes": {},
            "tool_errors": collections.Counter(), "memory": False, "validator_reads": 0,
            "max_tokens": 0, "t_check": None,
            "t_prev": None, "active_s": 0.0, "active_after_check_s": 0.0}


# A bag's notice (puzzle_worker.sh) heads the same words with a line and a puzzle id.
RESUME_LEAD = re.compile(r"\s*(?:This session holds several puzzles; for each one:\s*)?(?:\[[\w-]+\]\s*)?"
                         r"You were stopped from outside")


def parse_ts(t):
    return datetime.datetime.fromisoformat(t.replace("Z", "+00:00"))


def _is_resume(rec):
    """The record that resumes a session stopped from outside: the queued enqueue or the user
    message carrying the restart notice. The idle gap before it is not work."""
    c = rec.get("content") if rec.get("type") == "queue-operation" else (rec.get("message") or {}).get("content")
    return rec.get("type") in ("queue-operation", "user") and isinstance(c, (str, list)) \
        and RESUME_LEAD.match(text_of(c)) is not None


def _is_new_order(rec):
    """A message from outside the run. The first one after the CLI went idle resumes the session
    (a check's refusal, hours later), so the gap before it is not work; a finished background
    task's notice is the run's own, and the wait for it is."""
    if rec.get("type") not in ("queue-operation", "user"):
        return False
    c = rec.get("content") if rec["type"] == "queue-operation" else (rec.get("message") or {}).get("content")
    said = text_of(c).strip()
    return bool(said) and not said.startswith("<task-notification")


def _advance(st, path, offset, kind):
    """Parse the complete records of `path` from byte `offset` into the resumable state `st`;
    returns the new offset (a half-written last line is left for the next run)."""
    if st["rejected"]:
        return offset
    tail = transcripts.Tail(off=offset)
    try:
        recs = tail.records(path)
    except OSError:
        return offset
    for rec in recs:
        if rec.get("timestamp"):
            st["t1"] = rec["timestamp"]
            st["t0"] = st["t0"] or st["t1"]
            resumed = _is_resume(rec) or (st.get("done") and _is_new_order(rec))
            st["done"] = False      # any dated record after the CLI's idle marker: work went on
            # active time: gaps between consecutive records, minus the idle gap that ends
            # at a resume (a stopped or finished run may sit hours before --resume)
            now = parse_ts(rec["timestamp"])
            prev = st.get("t_prev")
            if prev is not None and not resumed and now > prev:
                gap = (now - prev).total_seconds()
                st["active_s"] += gap
                if st.get("t_check"):
                    st["active_after_check_s"] += gap
            if prev is None or now > prev or resumed:
                st["t_prev"] = now
        if rec.get("type") == "cost-state":
            # The CLI writes this undated record each time the run goes idle, and the run's
            # last record when its process exits (759 of 759 transcripts older than 10 min).
            st["done"] = True
            continue
        msg = rec.get("message") or {}
        hooked = hook_report(rec)
        if hooked:
            # A check the run did not type: the first report counts as the run's first check,
            # whichever of the report and the stop (both come back, or only one) is read first.
            pid, tid, report = hooked
            if tid not in st["check_ids"]:
                named = re.search(r"/_ann_(.+)\.json$", st["calls"].get(tid, ("", ""))[1])
                pid = pid or (named.group(1) if named else "")
                st["check_ids"].add(tid)
                st["check_outs"].append((f"annotate_check.py {pid}", _pack(report)))
                if st.get("t_check") is None and rec.get("timestamp"):
                    st["t_check"] = rec["timestamp"]
            continue
        if rec.get("type") == "user":
            content = msg.get("content")
            if st["first_user"] is None:
                st["first_user"] = fu_text = text_of(content) if isinstance(content, (str, list)) else ""
                if session_kind(st["first_user"]) != kind:
                    _reject(st)
                    break
                _derive(st)
                _note_job(st, fu_text)
            for b in transcripts.blocks(rec, "tool_result"):
                text = text_of(b.get("content"))
                _note_job(st, text)
                if b.get("tool_use_id") in st["check_ids"]:
                    st["check_outs"].append((st["calls"][b["tool_use_id"]][1], _pack(text)))
                    # 11-21: when the first check report came back: wall time after it is the
                    # cost of whatever it found (states cached before this lack the key)
                    if st.get("t_check") is None and rec.get("timestamp"):
                        st["t_check"] = rec["timestamp"]
                if b.get("is_error"):
                    tool, cmd = st["calls"].get(b.get("tool_use_id"), ("?", ""))
                    ek = tool_error_kind(tool, cmd, text)
                    if ek:
                        st["tool_errors"][ek] += 1
        elif rec.get("type") == "assistant":
            if not str(msg.get("model") or "<").startswith("<"):   # "<synthetic>": the CLI's own error line
                st["model"] = msg["model"]
            mid = transcripts.turn_id(rec)
            if mid not in st["turns"]:
                st["turns"][mid] = (_slim_usage(msg.get("usage") or {}), bool(st["check_ids"]))
                st["max_tokens"] += msg.get("stop_reason") == "max_tokens"
            for b in transcripts.blocks(rec, "tool_use"):
                inp = b.get("input") or {}
                cmd = inp.get("command") or inp.get("file_path") or ""
                st["calls"][b.get("id")] = (b.get("name"), cmd)
                if b.get("name") == "Write" and WRITE_ANN.search(cmd):
                    st["writes"][cmd] = len(ENTRY_KEY.findall(str(inp.get("content") or "")))
                blob = json.dumps(inp)
                if "/memory/" in blob or "MEMORY.md" in blob:
                    st["memory"] = True
                if "validate_annotations.py" in cmd and "--explain" not in cmd and (
                        b.get("name") == "Read" or re.search(r"\b(grep|sed|cat|head|tail|awk)\b", cmd)):
                    st["validator_reads"] += 1
                if b.get("name") == "Bash" and is_check(cmd):
                    st["check_ids"].add(b.get("id"))
    return tail.off


def _finish(st, templates, retired=()):
    """The session's numbers from a parsed state (the state is not modified), or None."""
    if st["rejected"]:
        return None
    first_user, t0, t1, model, turns = st["first_user"], st["t0"], st["t1"], st["model"], st["turns"]
    if not first_user or not turns or not t0:
        return None
    ids = st["ids"]
    s = {"tool_errors": collections.Counter(st["tool_errors"]), "memory": st["memory"],
         "validator_reads": st["validator_reads"], "max_tokens": st["max_tokens"]}
    # is_check again: a state cached before it counted every mode of annotate_check.
    check_outs, writes = [c for c in st["check_outs"] if is_check(c[0])], st["writes"]
    # No model answered at all (the usage limit refused the run): the CLI's own error line, which costs nothing.
    unanswered = model is None and not any(v for u, _ in turns.values() for v in u.values() if isinstance(v, (int, float)))
    costs = [(0 if unanswered else token_prices.cost(model, u), after) for u, after in turns.values()]
    priced = all(c is not None for c, _ in costs)
    first_usage = next(iter(turns.values()))[0]
    s.update(
        start=datetime.datetime.fromisoformat(t0.replace("Z", "+00:00")),
        end=datetime.datetime.fromisoformat(t1.replace("Z", "+00:00")),
        done=bool(st.get("done")),     # states cached before the marker was read lack it: age decides
        model=model, turns=len(turns),
        puzzles=len(ids) or 1, clues=clues_written(writes),
        source=st["source"],
        group=work_group(st, len(ids) or 1, clues_written(writes)),
        whole=not ids and clues_written(writes) >= WHOLE_CLUES,
        wall_min=st["active_s"] / 60,
        wall_after_check_min=st["active_after_check_s"] / 60 if st.get("t_check") else 0.0,
        # unknown, not 0, for a model token_prices has no row for
        cost=sum(c for c, _ in costs) if priced else None,
        cost_after_check=sum(c for c, after in costs if after) if priced else None,
        turns_after_check=sum(1 for _, after in costs if after),
        first_ctx=sum(first_usage.get(k, 0) for k in
                      ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens")),
        cache_1h=any((u.get("cache_creation") or {}).get("ephemeral_1h_input_tokens")
                     for u, _ in turns.values()),
        checks=len(check_outs), first_fail=None, first_rules=collections.Counter(),
        all_rule_lines=collections.Counter())
    s["first_units"] = s["first_failed"] = 0
    seen_pids = set()
    for cmd, out in check_outs:
        out = _unpack(out)
        # A unit is one puzzle's first check: a solo session has one; a bag has one per
        # puzzle, whether it ran `annotate_bag.py check` or annotate_check on each.
        if "annotate_bag.py check" in cmd:
            reports = bag_reports(out)
        else:
            reports = [(single_check_id(cmd) if ids else "", out)]
        units = [(pid, text) for pid, text in reports if pid not in seen_pids]
        seen_pids.update(pid for pid, _ in units)
        for _, text in units:
            names = report_names(text, templates, retired)
            s["all_rule_lines"].update(names)
            s["first_units"] += 1
            s["first_failed"] += bool(names)
            s["first_rules"].update(names)
            s["first_fail"] = bool(s["first_failed"])
    return s


def read_session(path, templates, retired=(), kind="annotate"):
    """One transcript's numbers, or None if it is not a run of `kind` (annotate or hint)."""
    st = _new_state()
    _advance(st, path, 0, kind)
    return _finish(st, templates, retired)


#: annotate_check's modes that check nothing (its usage, a look at a clue, one wp tried, a
#: withdrawal). --help prints the word STOPPED: 5 of the 201 sessions of 12-20 were ranked as
#: first checks failing on `STOPPED: ?` for asking it.
NOT_A_CHECK = re.compile(r"\s(?:-h|--(?:help|hook|refused|reread|nothing-due(?:-many)?|unhinted|show|try|view|withdraw))\b")
#: The program run, not its source read (sed, grep, cat of tools/annotate_check.py).
CHECK_RUN = re.compile(r"(?:^|[;&|(\n]|\bdo\b)\s*(?:\w+=\S*\s+)*(?:(?:timeout|nice)\s+(?:-\S+\s+)*\w*\s*)?"
                       r"(?:\S*python3?\s+)?[^\s;&|]*annotate_check(?:\.py)?(\s[^;&|\n]*)")


def is_check(cmd):
    """Whether a command runs a check of a puzzle's annotations."""
    return "annotate_bag.py check" in cmd or any(
        m.group(1).strip() and not NOT_A_CHECK.search(m.group(1)) for m in CHECK_RUN.finditer(cmd))


def single_check_id(cmd):
    """The puzzle a `tools/annotate_check.py ID ...` command checks (the command itself if unclear)."""
    m = re.search(r"annotate_check(?:\.py)?\b.*?\b([a-z][a-z0-9]*-\d+)\b", cmd)
    return m.group(1) if m else cmd


def report_names(text, templates, retired=()):
    """The failing checks named in one annotate_check report."""
    errs = [ln for ln in text.splitlines() if ln.lstrip().startswith("ERROR:")]
    names = collections.Counter(rule_name(ln, templates, retired) for ln in errs)
    if "STOPPED" in text:
        names.update(stopped_names(text))
    return names


def bag_reports(out):
    """[(puzzle id, report text)] from one `annotate_bag.py check` output: a failing puzzle
    is a `--- <id>` section with its full report, a clean one a line `<id>: clean ...`."""
    found = [(m.group(1), "") for m in re.finditer(r"^(\S+): (?:clean|advisory)", out, re.MULTILINE)]
    parts = re.split(r"^--- (\S+)\n", out, flags=re.MULTILINE)
    # parts = [preamble, id, body, id, body...]; a body runs to the next section
    for pid, body in zip(parts[1::2], parts[2::2]):
        found.append((pid, body))
    return found


_CACHE_DIR = pathlib.Path(os.environ.get("CT_MTIME_CACHE_DIR") or pathlib.Path.home() / ".cache" / "ct-mtime")
_SESSION_CACHE_FILE = _CACHE_DIR / "audit-sessions.pickle"
_LOCK_FILE = _CACHE_DIR / "annotate_audit.lock"
_CACHE_VERSION = 7
KEEP_CACHE_DAYS = 10
SAVE_EVERY_S = 30       # a run killed while reading keeps all but the last this many seconds of it
_saved_at = 0.0
_SESSION_CACHE = {}     # (path, kind) -> (mtime, packed entry), or the unpacked {"ino", "size", "offset", "mtime", "state"}
_cache_loaded = False
_cache_dirty = False
_lock_depth = 0


class _Inflate:
    """A read-only file over a zlib stream, so the cache unpickles as it inflates: the whole
    inflated pickle (and the compressed bytes beside it) is never held at once."""

    def __init__(self, fh):
        self.fh, self.z, self.buf = fh, zlib.decompressobj(), b""

    def _fill(self, n):
        while len(self.buf) < n:
            chunk = self.fh.read(1 << 20)
            if not chunk:
                self.buf += self.z.flush()
                break
            self.buf += self.z.decompress(chunk)

    def read(self, n=-1):
        self._fill(1 << 62 if n < 0 else n)
        out, self.buf = (self.buf, b"") if n < 0 else (self.buf[:n], self.buf[n:])
        return out

    def readline(self):
        while b"\n" not in self.buf:
            before = len(self.buf)
            self._fill(len(self.buf) + (1 << 20))
            if len(self.buf) == before:
                break
        i = self.buf.find(b"\n") + 1 or len(self.buf)
        out, self.buf = self.buf[:i], self.buf[i:]
        return out

    def readinto(self, b):
        data = self.read(len(b))
        b[:len(data)] = data
        return len(data)


class _Deflate:
    """A write-only file that compresses what is pickled into it, chunk by chunk."""

    def __init__(self, fh):
        self.fh, self.z = fh, zlib.compressobj(1)

    def write(self, data):
        self.fh.write(self.z.compress(data))
        return len(data)

    def close(self):
        self.fh.write(self.z.flush())


def _compact(st):
    """Shrink a state saved by an older version to the form _advance writes now."""
    if st.get("rejected"):
        if len(st) > 2 or len(st.get("first_user") or "") > 120:
            _reject(st)
        return
    if "ids" not in st and st["first_user"] is not None:
        _derive(st)
    st["check_outs"] = [(c, _pack(o) if isinstance(o, str) else o) for c, o in st["check_outs"]]
    st["writes"] = {k: n if isinstance(n, int) else len(ENTRY_KEY.findall(n)) for k, n in st["writes"].items()}
    st["turns"] = collections.OrderedDict((k, (_slim_usage(u), after)) for k, (u, after) in st["turns"].items())


def _pack_ent(ent):
    """(mtime, packed entry): the cache holds one such tuple per transcript and unpacks only the
    transcripts a window touches, so a run's memory is the window's, not ten days'."""
    import pickle
    return (ent["mtime"], zlib.compress(pickle.dumps(ent, protocol=pickle.HIGHEST_PROTOCOL), 1))


def _entry(key):
    """The unpacked cache entry of (transcript, kind), or None."""
    import pickle
    v = _SESSION_CACHE.get(key)
    if isinstance(v, tuple):
        v = _SESSION_CACHE[key] = pickle.loads(zlib.decompress(v[1]))
    return v


def _load_cache():
    """Load the per-transcript resumable states (once per lock hold)."""
    import pickle
    global _cache_loaded, _cache_dirty, _saved_at
    _saved_at = time.monotonic()
    _SESSION_CACHE.clear()
    _cache_dirty = False
    _cache_loaded = True
    try:
        with open(_SESSION_CACHE_FILE, "rb") as fh:
            data = pickle.load(_Inflate(fh))
        if isinstance(data, dict) and data.get("v") == _CACHE_VERSION:
            files = data["files"]
            for key in list(files):
                v = files[key]
                if isinstance(v, dict):     # a cache saved before entries were kept packed
                    _compact(v["state"])
                    v = _pack_ent(v)
                _SESSION_CACHE[key] = v
                files[key] = None
    except (OSError, ValueError, pickle.PickleError, EOFError, AttributeError, ImportError, zlib.error):
        pass


def save_session_cache():
    """Write the states back (compressed), keeping every transcript touched in the last
    KEEP_CACHE_DAYS: a count cap smaller than the audit window made every run re-read the rest."""
    import pickle
    global _cache_dirty, _saved_at
    if not _cache_dirty:
        return
    _saved_at = time.monotonic()
    floor = (time.time() - KEEP_CACHE_DAYS * 86400) * 1e9
    keep = {}
    for k, v in _SESSION_CACHE.items():
        if (v[0] if isinstance(v, tuple) else v["mtime"]) >= floor:
            keep[k] = v if isinstance(v, tuple) else _pack_ent(v)
    try:
        _SESSION_CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = _SESSION_CACHE_FILE.with_suffix(f".{os.getpid()}.tmp")
        with open(tmp, "wb") as fh:
            out = _Deflate(fh)
            pickle.dump({"v": _CACHE_VERSION, "files": keep}, out, protocol=pickle.HIGHEST_PROTOCOL)
            out.close()
        tmp.replace(_SESSION_CACHE_FILE)
        _cache_dirty = False
    except OSError:
        pass


class _exclusive:
    """One audit at a time on this machine. A second caller blocks on the flock, then loads the
    cache the first one just saved and finds nothing new to read. Re-entrant within a process
    (the ledger calls window_audit twice)."""

    def __enter__(self):
        global _lock_depth
        if _lock_depth == 0:
            import fcntl
            try:
                _LOCK_FILE.parent.mkdir(parents=True, exist_ok=True)
                self.fh = open(_LOCK_FILE, "a")  # closed in __exit__
                fcntl.flock(self.fh, fcntl.LOCK_EX)
            except OSError:
                self.fh = None
            _load_cache()
        _lock_depth += 1
        return self

    def __exit__(self, *exc):
        global _lock_depth, _cache_loaded
        _lock_depth -= 1
        if _lock_depth == 0:
            save_session_cache()
            _cache_loaded = False
            if self.fh:
                self.fh.close()      # releases the flock
        return False


def _cached_session(path, templates, retired, kind):
    """The transcript's numbers. Per (transcript, kind) the parse state and byte offset are kept:
    an unchanged file reads nothing, a grown one only its appended bytes, a shrunk or replaced
    one (inode changed) is read again in full."""
    global _cache_dirty
    if not _cache_loaded:
        _load_cache()
    try:
        st = path.stat()
    except OSError:
        return None
    key = (str(path), kind)
    ent = _entry(key)
    if ent and transcripts.Tail(ent["ino"], ent["size"]).moved(st):
        ent = None
    if ent is None:
        ent = {"ino": st.st_ino, "size": 0, "offset": 0, "mtime": st.st_mtime_ns, "state": _new_state()}
        _SESSION_CACHE[key] = ent
    if st.st_size > ent["size"]:
        try:
            ent["offset"] = _advance(ent["state"], path, ent["offset"], kind)
        except BaseException:
            # Stopped partway: the state holds records the offset does not, and
            # saving it would count them twice next time.
            _SESSION_CACHE.pop(key, None)
            raise
        ent["size"] = st.st_size
        ent["mtime"] = st.st_mtime_ns
        _cache_dirty = True
    elif ent["mtime"] != st.st_mtime_ns:
        ent["mtime"] = st.st_mtime_ns
    result = _finish(ent["state"], templates, retired)
    # Only under _exclusive (every reader holds it), and save replaces the file whole.
    if _cache_dirty and time.monotonic() - _saved_at >= SAVE_EVERY_S:
        save_session_cache()
        _SESSION_CACHE.update((k, _pack_ent(v)) for k, v in _SESSION_CACHE.items() if isinstance(v, dict))
    return result


# A session is FINISHED once its last record is the CLI's idle marker (`cost-state`, see _advance)
# and DONE_GRACE_S have passed with nothing after it (a stop hook that sends the run on again does
# so within seconds: 1.9 s in the one case seen), or, for a run killed before it could write the
# marker, once it has been silent for QUIET_S.
DONE_GRACE_S = 300
QUIET_S = 1800


def finished(s, now):
    """True when session `s` (from sessions()) will write nothing more, as of `now`."""
    idle = (now - s["end"]).total_seconds()
    return idle >= (DONE_GRACE_S if s.get("done") else QUIET_S)


def sessions(since, templates, retired=(), kind="annotate", by="start"):
    """Sessions of `kind` that STARTED at or after `since` (by="start"), or that ENDED at or after it
    (by="end": the last record's time, which the ledger partitions by, so each run is counted once,
    when it has finished)."""
    # mtime is the LAST write: a run that started before `since` may still be writing; one that
    # ended at or after it was written at or after it
    floor = since.timestamp() - (86400 if by == "start" else 60)
    for path in transcripts.files(CLAUDE_DIR / "projects", floor, "*cryptic*"):
        s = _cached_session(path, templates, retired, kind)
        if s and s[by] >= since:
            yield s


# ---------------------------------------------------------------- the report

def med(xs):
    xs = [x for x in xs if x is not None]
    import statistics  # here: annotate_check loads this module for its rule names alone
    return statistics.median(xs) if xs else None


def pooled(rows, field, per):
    """Sum of `field` over the sum of `per` across the rows that have both: a bag of 11
    redo puzzles and a solo run of one full puzzle weigh by the work they did, not 1 each."""
    use = [r for r in rows if r.get(field) is not None and r.get(per)]
    d = sum(r[per] for r in use)
    return sum(r[field] for r in use) / d if d else None


def fail_by_source(checked):
    """{source: (failed, checked)} over the whole-puzzle solo runs, and "" for all of them. A bag's or a
    redo's puzzle (a few clues) fails 2-8% of first checks and a whole one 20-70% by source, so the plain
    rate moves with the mix: 13% to 36% on 12-08 was mostly 4,000 bag puzzles leaving the window and
    1,900 old Times puzzles coming in."""
    out = {}
    for r in checked:
        if r.get("whole"):
            for key in ("", r.get("source", "?")):
                failed, units = out.get(key, (0, 0))
                out[key] = (failed + r["first_failed"], units + r["first_units"])
    return out


def summarise(rows):
    checked = [r for r in rows if r["first_fail"] is not None]
    priced = [r for r in rows if r["cost"] is not None]
    total = sum(r["cost"] for r in priced)
    return {
        "n": len(rows),
        "puzzles": sum(r.get("puzzles", 1) for r in rows),
        "clues": sum(r.get("clues", 0) for r in rows),
        "cost_per_puzzle": pooled(rows, "cost", "puzzles"),
        "cost_per_clue": pooled(rows, "cost", "clues"),
        "turns_per_clue": pooled(rows, "turns", "clues"),
        "turns": med(r["turns"] for r in rows),
        "cost": med(r["cost"] for r in rows),
        "wall_min": med(r["wall_min"] for r in rows),
        "wall_total_min": sum(r["wall_min"] for r in rows),
        "wall_s_per_clue": (lambda w: None if w is None else w * 60)(pooled(rows, "wall_min", "clues")),
        "checks": med(r["checks"] for r in rows),
        # per checked unit: a solo session is one, a bag session one per puzzle in it
        "first_fail": (sum(r["first_failed"] for r in checked)
                       / max(sum(r["first_units"] for r in checked), 1)) if checked else None,
        "first_units": sum(r["first_units"] for r in checked),
        "whole_fail": fail_by_source(checked),
        "first_errors": med(sum(r["first_rules"].values()) for r in checked),
        "after_check_share": (sum(r["cost_after_check"] for r in priced) / total) if total else None,
        "turns_after_check": med(r["turns_after_check"] for r in rows),
        "first_ctx": med(r["first_ctx"] for r in rows),
    }


def findings(rows):
    """[{key, title, share, detail}] ranked by share of sessions touched."""
    n = len(rows)
    if not n:
        return []
    out = []
    failed = [r for r in rows if r["first_fail"]]
    by_sessions, by_lines = collections.Counter(), collections.Counter()
    after = collections.Counter()
    for r in rows:
        for name in r["first_rules"]:
            by_sessions[name] += 1
            after[name] += r.get("cost_after_check") or 0
        for name, lines in r["first_rules"].items():
            by_lines[name] += lines
    for name, k in by_sessions.items():
        if name.startswith(SUPERSEDED):
            continue
        out.append({"key": f"rule:{name}", "title": f"first check fails on `{name}`", "share": k / n,
                        "detail": f"{k} of {n} sessions ({k / max(len(failed), 1):.0%} of first-check "
                               f"failures), {by_lines[name]} error lines, "
                               f"${after[name]:.2f} spent after the check in those sessions"})
    kinds, calls = collections.Counter(), collections.Counter()
    for r in rows:
        kinds.update(set(r["tool_errors"]))
        calls.update(r["tool_errors"])
    for kind, k in kinds.items():
        out.append({"key": f"tool:{kind}", "title": kind, "share": k / n,
                        "detail": f"{k} of {n} sessions, {calls[kind]} calls"})
    waste = [
        ("waste:memory", "auto-memory touched", lambda r: r["memory"], None),
        ("waste:validator", "validate_annotations.py read instead of --explain",
         lambda r: r["validator_reads"], "validator_reads"),
        ("waste:max_tokens", "turn hit the output-token ceiling", lambda r: r["max_tokens"], "max_tokens"),
        ("waste:cache_1h", "1-hour cache writes (5m TTL not applied)", lambda r: r["cache_1h"], None),
    ]
    for key, title, hit, field in waste:
        k = sum(1 for r in rows if hit(r))
        if k:
            extra = f", {sum(r[field] for r in rows)} turns" if field else ""
            out.append({"key": key, "title": title, "share": k / n, "detail": f"{k} of {n} sessions{extra}"})
    out.sort(key=lambda f: (-f["share"], f["key"]))
    return out


def recent_findings(rows, now):
    """The findings the fix target is chosen from: each cause's rate in the sessions of the last
    RECENT_HOURS when they number MIN_SESSIONS, else in all of `rows`. A cause fixed hours ago
    is at 0 there, so a window's old failures never keep it the target. The detail says which."""
    recent = [r for r in rows if r["start"] >= now - datetime.timedelta(hours=RECENT_HOURS)]
    if len(recent) < MIN_SESSIONS:
        return findings(rows)
    out = findings(recent)
    for f in out:
        f["detail"] = f"in the last {RECENT_HOURS}h ({len(recent)} sessions): {f['detail']}"
    return out


def group_rises(cur_rows, prev_rows, field):
    """[(group, sessions, spent, expected, earlier sessions)] for `field` ("cost" or "turns") in each
    kind of run (work_group) that has MIN_SESSIONS in both windows. Expected is what the earlier
    window's sessions of that kind say these sessions, puzzles and clues take (annotate_ledger's fit
    of a session's, a puzzle's and a clue's share, as its slowdown alarm does), so neither the mix of
    kinds nor the sizes within one can raise it."""
    from annotate_ledger import least_squares, work   # imports this module, so only at call time

    def by_group(rows):
        out = collections.defaultdict(list)
        for r in rows:
            if r.get(field) is not None:
                out[r["group"]].append((work(dict(r, sessions=1)), r[field]))
        return out
    before, out = by_group(prev_rows), []
    for group, now in sorted(by_group(cur_rows).items()):
        then = before.get(group, [])
        if len(now) < MIN_SESSIONS or len(then) < MIN_SESSIONS:
            continue
        coef = least_squares([x for x, _ in then], [y for _, y in then], [1] * len(then))
        if not coef:
            continue
        said = lambda pairs: sum(c * v for x, _ in pairs for c, v in zip(coef, x))
        # the fit's own miss on the rows it was fitted on is not a rise
        expected = said(now) * sum(y for _, y in then) / said(then) if said(then) else 0
        if expected:
            out.append((group, len(now), sum(y for _, y in now), expected, len(then)))
    return out


TREND_FIELDS = (("cost", "cost", "${:,.2f}"), ("turns", "turns", "{:,.0f}"))


def trend_items(cur_rows, prev_rows):
    """A kind of run that got dearer than its own kind was in the window before, as a finding; the
    one with the most spent over expectation first."""
    out = []
    for field, label, fmt in TREND_FIELDS:
        rises = group_rises(cur_rows, prev_rows, field)
        for group, n, spent, expected, earlier in sorted(rises, key=lambda g: g[3] - g[2]):
            if spent >= expected * (1 + REGRESSION):
                out.append({"key": f"trend:{field}:{group}", "title": f"{label} regressed: {group}",
                            "share": 1.0, "value": round(spent / expected, 3),
                            "detail": f"{fmt.format(spent)} over {n} sessions, where the {earlier} of this kind "
                                      f"in the window before say {fmt.format(expected)} for the same puzzles "
                                      f"and clues ({spent / expected - 1:+.0%})"})
    return out


def group_lines(cur_rows, prev_rows):
    """The report's cost by kind of run: each comparable kind against expectation, and how many
    sessions are of a kind with no baseline (a new kind of work is seen here, not ranked)."""
    rises = group_rises(cur_rows, prev_rows, "cost")
    seen = sum(n for _, n, _, _, _ in rises)
    lines = [f"  cost by kind of run, against its own kind in the window before; {len(cur_rows) - seen} of "
             f"{len(cur_rows)} sessions are of a kind with under {MIN_SESSIONS} in a window:"]
    lines += [f"    {group}: ${spent:,.2f} over {n} sessions, expected ${expected:,.2f} ({spent / expected - 1:+.0%})"
              for group, n, spent, expected, _ in sorted(rises, key=lambda g: -g[2])]
    return lines


def grown(item, last):
    """Clearly worse than when the room was last woken about it."""
    value = item.get("value", item["share"])
    if item["key"].startswith("trend:"):
        return value >= last["value"] * (1 + REGRESSION / 2)
    return value >= last["value"] * WORSE_RATIO and value - last["value"] >= WORSE_POINTS


def level(key, value):
    return f"{value:g}" if key.startswith("trend:") else f"{value:.0%}"


def ledger_muted():
    """key -> bool: the room settled this cause as having no code lever (annotate_ledger
    --no-lever), by the ledger's own `muted` (lapses at 1.5x the recorded $/clue or after 14 days)."""
    import annotate_ledger as L   # imports this module, so only at call time
    commit = L.code_commit()
    rows = L.read_ledger()
    if commit[1]:
        rows = [r for r in rows if parse_ts(r["end"]) >= parse_ts(commit[1])]
    book = L.read_no_lever()
    return lambda key: L.muted(book.get(key), L.cause_per_clue(rows, key)[0])


def settled_note(ranked):
    """Lines naming each ranked cause the room settled as no-lever (annotate_ledger --no-lever),
    with 'investigated N times, last <date>'; '' when none. Never a fix target (see pick)."""
    try:
        import annotate_ledger as L
        book = L.read_no_lever()
        is_muted = ledger_muted()
        out = [f"  {f['title']}: {L.investigated(book[f['key']])}" for f in ranked
               if f["key"] in book and is_muted(f["key"])]
    except Exception:    # a note must never break the audit
        return ""
    return "\n\nsettled, no code lever (not a fix target):\n" + "\n".join(out) if out else ""


def pick(ranked, trends, state, now, muted=lambda key: False):
    """The one fix target as (item, why), or None when nothing reaches FIX_FLOOR.
    An item `muted(key)` calls no-lever is never the target.

    A woken item that has clearly grown, or a new trend, jumps the cooldown;
    otherwise the highest-ranked item not woken within COOLDOWN_DAYS."""
    seen = state.get("items", {})
    pool = [f for f in trends + [f for f in ranked if f["share"] >= FIX_FLOOR] if not muted(f["key"])]
    for item in pool:
        last = seen.get(item["key"])
        if last and grown(item, last):
            return item, f"up from {level(item['key'], last['value'])} on {last['woken'][:10]}"
        if not last and item["key"].startswith("trend:"):
            return item, "new regression"
    for item in pool:
        last = seen.get(item["key"])
        if last is None:
            return item, "never targeted"
        age = (now - datetime.datetime.fromisoformat(last["woken"])).days
        if age >= COOLDOWN_DAYS:
            return item, (f"targeted {last['woken'][:10]} at {level(item['key'], last['value'])}"
                          f" and still here: that fix did not take, try another way")
    return None


def record(live_items, state, now):
    """Stamp what is still live; forget a woken item gone FORGET_DAYS, so its return is a fresh target."""
    seen = state.setdefault("items", {})
    stamp = now.isoformat(timespec="seconds")
    live = {i["key"] for i in live_items}
    for key in list(seen):
        if key in live:
            seen[key]["seen"] = stamp
        elif (now - datetime.datetime.fromisoformat(seen[key]["seen"])).days >= FORGET_DAYS:
            del seen[key]


def mark_woken(item, why, state, now):
    """Stamp the target for the cooldown and log the attempt."""
    stamp = now.isoformat(timespec="seconds")
    value = item.get("value", item["share"])
    state.setdefault("items", {})[item["key"]] = {"value": value, "woken": stamp, "seen": stamp}
    attempts = state.setdefault("attempts", [])
    attempts.append({"woken": stamp, "key": item["key"], "title": item["title"],
                     "value": value, "why": why})
    del attempts[:-KEEP_ATTEMPTS]


def share(f):
    return "REGR" if f["key"].startswith("trend:") else f"{f['share']:.0%}"


def fmt_money(x):
    return "—" if x is None else f"${x:.2f}"


def whole_fail_line(cur, prev):
    """[the like-for-like first-check line], or []: whole-puzzle solo runs only, and the five sources with
    the most failures, each against its own rate in the window before (fail_by_source)."""
    if "" not in cur:
        return []

    def rate(key):
        failed, units = cur[key]
        was = prev.get(key)
        return f"{failed / max(units, 1):.0%} of {units}" + (f" (was {was[0] / max(was[1], 1):.0%} of {was[1]})" if was else "")
    top = sorted((k for k in cur if k), key=lambda k: (-cur[k][0], k))[:5]
    return [f"  like for like, whole puzzles in solo runs: {rate('')}; "
            + ", ".join(f"{k} {rate(k)}" for k in top)]


def report(cur, prev, ranked, trends, hours, n_prev_note, groups=()):
    def delta(field, fmt):
        a, b = cur[field], prev[field]
        if a is None:
            return "—"
        s = fmt.format(a)
        if b is not None and prev["n"] >= MIN_SESSIONS and cur["n"] >= MIN_SESSIONS:
            s += f" (was {fmt.format(b)})"
        return s
    lines = [(f"annotate audit: {cur['n']} sessions ({cur['puzzles']} puzzles, {cur['clues']} clues) in the "
              f"last {hours}h, {prev['n']} ({prev['puzzles']} puzzles, {prev['clues']} clues) in the "
              f"{hours}h before{n_prev_note}"),
             (f"  per session, median {delta('turns', '{:.0f}')} turns, {delta('cost', '${:.2f}')}, "
              f"{delta('wall_min', '{:.1f}')} min, {delta('checks', '{:.0f}')} annotate_check runs"),
             (f"  normalised: {delta('cost_per_puzzle', '${:.2f}')} a puzzle, "
              f"{delta('cost_per_clue', '${:.3f}')} a clue, {delta('turns_per_clue', '{:.2f}')} turns a clue")]
    if cur["first_fail"] is not None:
        lines.append(f"  first check fails {delta('first_fail', '{:.0%}')} of {cur['first_units']} "
                     f"checked puzzles (solo runs and each bag puzzle) (median "
                     f"{cur['first_errors'] or 0:.0f} error lines); after it: "
                     f"{cur['after_check_share'] or 0:.0%} of cost, "
                     f"{cur['turns_after_check'] or 0:.0f} turns; first-turn context "
                     f"{(cur['first_ctx'] or 0) / 1000:.1f}k tokens")
    lines += whole_fail_line(cur.get("whole_fail") or {}, prev.get("whole_fail") or {})
    lines += groups
    lines.append("")
    lines.append("ranked by share of sessions touched — the first line is what to fix next:")
    for i, f in enumerate(trends + ranked[:15], 1):
        lines.append(f"{i:3d}. {share(f):>4}  {f['title']} — {f['detail']}")
    if not ranked and not trends:
        lines.append("  nothing to rank")
    return "\n".join(lines)


WAKE_CAP = 2500
REFUSAL_KEY = "rule:apply refused: wordplay does not give"


def refusal_section(item, hours, now):
    """The mechanical replay for a wordplay-refusal target (tools/refusal_replay.py), else ''."""
    if not item["key"].startswith(REFUSAL_KEY):
        return ""
    import refusal_replay
    try:
        return refusal_replay.audit_section(now - datetime.timedelta(hours=hours), 1500)
    except Exception as e:      # the wake must still go out without its extra
        return f"replay failed: {e}"


def wake_text(item, why, cur, extra=""):
    tail = ("Spawn a fix worker to land a fix for this today and push it. Prefer a tool, "
         "validator or check change (a message that says what to write, an auto-fix in "
         "annotate_check) over prose in annotate_prompt.md: if the prompt already states "
         "the rule, the prose is not working. If it cannot be fixed, say why in the room. "
         "`python3 tools/annotate_audit.py` reprints the ranking; full report in "
         ".annotate_audit/latest.txt.")
    head = (f"annotate audit ({cur['n']} runs, median {cur['turns'] or 0:.0f} turns, "
            f"{fmt_money(cur.get('cost_per_puzzle'))}/puzzle, first check fails {cur['first_fail'] or 0:.0%}). "
            f"Today's fix target [{why}]:\n{item['title']} ({share(item)}): {item['detail']}")
    room = max(WAKE_CAP - len(head) - len(tail) - 2, 0)
    # the section is cut at a line end, so a half example never ships
    extra = extra if len(extra) <= room else extra[:room].rsplit("\n", 1)[0] if room else ""
    return "\n".join(p for p in (head, extra, tail) if p)[:WAKE_CAP]


def total_cost(rows, field="cost"):
    """The dollars of `field` over sessions, None (unknown) when any of them has no price."""
    costs = [r.get(field) for r in rows]
    return None if None in costs else round(sum(costs), 4)


def causes(rows):
    """Ranked causes as data: [{label, sessions, share, wall_after_check_min, cost_after_check}],
    most wall time after the first failing check first (Paul 11-21: "It is wall time"), then
    sessions. Dollars ride along as the secondary column. One session counts once per cause."""
    n, out = len(rows), []
    for f in findings(rows):
        hit = [r for r in rows if _touches(r, f["key"])]
        out.append({"label": f["title"], "key": f["key"], "sessions": len(hit),
                    "share": round(len(hit) / n, 4) if n else 0,
                    "wall_after_check_min": round(sum(r.get("wall_after_check_min") or 0 for r in hit), 2),
                    "cost_after_check": total_cost(hit, "cost_after_check")})
    out.sort(key=lambda c: (-c["wall_after_check_min"], -c["sessions"], -(c["cost_after_check"] or 0), c["key"]))
    return out


def _touches(r, key):
    kind, _, name = key.partition(":")
    if kind == "rule":
        return name in r["first_rules"]
    if kind == "tool":
        return name in r["tool_errors"]
    return bool({"waste:memory": r["memory"], "waste:validator": r["validator_reads"],
                 "waste:max_tokens": r["max_tokens"], "waste:cache_1h": r["cache_1h"]}.get(key))


def window_audit(since, until, kind="annotate", now=None, min_start=None):
    """The exact window [since, until) as one dict: what the ledger row and --json print.
    The sessions are those that ENDED in it (their last record), each exactly once across
    consecutive windows. With `now`, only sessions finished by then count (see finished()); with
    `min_start`, only those that started at or after it (the changeover from start-partitioned rows)."""
    with _exclusive():
        return _window_audit(since, until, kind, now, min_start)


def settled_until(since, until, now, min_start=None, kinds=("annotate", "hint")):
    """The end of the ledger window that starts at `since`: `until`, or the last record of the earliest
    session (of any kind) still running at `now`, whichever is first. Every session that ended before it has
    finished, and a running one ends at or after it, so the next window (which starts here) takes it
    whole when it finishes: nothing is lost, nothing counted twice."""
    with _exclusive():
        templates = validator_templates()
        retired = retired_templates(since, templates)
        cut = until
        for kind in kinds:
            for r in sessions(since, templates, retired, kind, by="end"):
                if (min_start is None or r["start"] >= min_start) and not finished(r, now):
                    cut = min(cut, r["end"])
        save_session_cache()
        return cut


def _window_audit(since, until, kind, now=None, min_start=None):
    templates = validator_templates()
    retired = retired_templates(since, templates)
    rows = [r for r in sessions(since, templates, retired, kind, by="end")
            if (not until or r["end"] < until) and (not now or finished(r, now))
            and (min_start is None or r["start"] >= min_start)]
    save_session_cache()
    s = summarise(rows)
    cost = total_cost(rows)
    return {"since": since.isoformat(), "until": until.isoformat() if until else None,
            "sessions": s["n"], "puzzles": s["puzzles"], "clues": s["clues"],
            "cost": cost, "cost_per_clue": None if cost is None else s["cost_per_clue"],
            "unpriced": sorted({str(r["model"]) for r in rows if r["cost"] is None}), "turns_per_clue": s["turns_per_clue"],
            "wall_min": round(s["wall_total_min"], 2), "wall_s_per_clue": s["wall_s_per_clue"],
            "first_fail": s["first_fail"], "causes": causes(rows)}


def save_report(text, now):
    """Today's report where its readers look, in the live checkout."""
    STATE_DIR.mkdir(exist_ok=True)
    (STATE_DIR / f"{now:%Y-%m-%d}.txt").write_text(text + "\n")
    (STATE_DIR / "latest.txt").write_text(text + "\n")
    for old in sorted(STATE_DIR.glob("20*.txt"))[:-KEEP_REPORTS]:
        old.unlink()


def parse_time(text):
    t = datetime.datetime.fromisoformat(text.replace("Z", "+00:00"))
    return t if t.tzinfo else t.astimezone()


def _stop(signum, frame):
    sys.exit(128 + signum)      # unwinds _exclusive, which saves what was read


def main(argv=None):
    signal.signal(signal.SIGTERM, _stop)
    with _exclusive():
        return _main(argv)


def _main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--hours", type=int, default=48)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--since", help="audit the sessions that ENDED in [--since, --until) (ISO time; finished or not) instead of --hours windows")
    ap.add_argument("--until", help="with --since: end of the window (default now)")
    ap.add_argument("--save", action="store_true", help="write the report to .annotate_audit/ without waking")
    ap.add_argument("--wake", action="store_true", help="save the report, wake the room with one fix target")
    ap.add_argument("--dry-run", action="store_true", help="with --wake: print, send nothing")
    args = ap.parse_args(argv)

    now = datetime.datetime.now(datetime.timezone.utc)
    if args.since:
        res = window_audit(parse_time(args.since), parse_time(args.until) if args.until else None)
        if args.json:
            json.dump(res, sys.stdout, indent=1, default=str)
            print()
        else:
            print(f"{res['since']} .. {res['until'] or 'now'}: {res['sessions']} sessions, "
                  f"{res['puzzles']} puzzles, {res['clues']} clues, {fmt_money(res['cost'])}, "
                  f"{fmt_money(res['cost_per_clue']) if res['cost_per_clue'] is None else '$%.3f' % res['cost_per_clue']}/clue, "
                  f"{res['turns_per_clue'] or 0:.2f} turns/clue")
            for i, c in enumerate(res["causes"][:10], 1):
                print(f"{i:3d}. {c['sessions']:3d} sessions {c['wall_after_check_min']:.1f} min "
                      f"{fmt_money(c['cost_after_check'])}  {c['label']}")
        return 0
    took = [time.monotonic()]
    templates = validator_templates()
    window = datetime.timedelta(hours=args.hours)
    retired = retired_templates(now - 2 * window, templates)
    took.append(time.monotonic())
    rows = list(sessions(now - 2 * window, templates, retired))
    took.append(time.monotonic())
    print(f"annotate audit: validator templates {took[1] - took[0]:.0f}s, transcripts {took[2] - took[1]:.0f}s",
          file=sys.stderr)
    cur_rows = [r for r in rows if r["start"] >= now - window]
    prev_rows = [r for r in rows if r["start"] < now - window]
    cur, prev = summarise(cur_rows), summarise(prev_rows)
    ranked = findings(cur_rows)
    trends = trend_items(cur_rows, prev_rows)
    note = "" if cur["n"] >= MIN_SESSIONS else f" — under {MIN_SESSIONS}, so no wake"

    if args.json:
        json.dump({"current": cur, "previous": prev, "trends": trends, "findings": ranked},
                  sys.stdout, indent=1, default=str)
        return 0
    text = report(cur, prev, ranked, trends, args.hours, note, group_lines(cur_rows, prev_rows))
    gone = collections.Counter(n for r in cur_rows for n in set(r["first_rules"])
                               if n.startswith(SUPERSEDED))
    if gone:
        text += "\n\nnot ranked, the validator has since reworded or dropped the message:\n" + "\n".join(
            f"  {n[len(SUPERSEDED):]} — {k} of {cur['n']} sessions" for n, k in gone.most_common())
    text += settled_note(ranked)
    print(text)
    if args.save:
        save_report(text, now)
    if not args.wake:
        return 0

    STATE_DIR.mkdir(exist_ok=True)
    state_path = STATE_DIR / "state.json"
    state = json.loads(state_path.read_text()) if state_path.exists() else {}
    target = pick(recent_findings(cur_rows, now), trends, state, now, ledger_muted()) if cur["n"] >= MIN_SESSIONS else None
    extra = refusal_section(target[0], args.hours, now) if target else ""
    if args.dry_run:
        print("\n--- would wake ---\n" + wake_text(*target, cur, extra) if target
              else "\n--- nothing to fix: would stay quiet ---")
        return 0
    save_report(text, now)
    if cur["n"] >= MIN_SESSIONS:
        record(trends + ranked, state, now)
    if target:
        msg = wake_text(*target, cur, extra)
        rc = wake_room.wake(msg, ROOM, quiet=False)
        if rc:
            # Unrecorded, so tomorrow's run tries again; non-zero, so the
            # plugin runner tells the room this job is broken.
            print(f"annotate audit: wake.sh exited {rc}; nothing recorded", file=sys.stderr)
            return rc
        mark_woken(*target, state, now)
    state_path.write_text(json.dumps(state, indent=1, sort_keys=True) + "\n")
    print(f"\n{'woke #' + ROOM if target else 'nothing to fix; stayed quiet'}")
    return 0


# ---------------------------------------------------------------- incremental jsonl

def read_jsonl_incremental(path):
    """The parsed rows of a jsonl file that only grows (the cost ledger), reading just the bytes
    appended since the last call. A shrunk file or a new inode is read in full again. Rows are
    copies, so a caller may edit them."""
    import copy
    import pickle
    cache_file = _CACHE_DIR / "audit-ledgers.pickle"
    try:
        books = pickle.loads(cache_file.read_bytes())
    except (OSError, ValueError, pickle.PickleError, EOFError, AttributeError, ImportError):
        books = {}
    key = str(path)
    try:
        st = os.stat(path)
    except OSError:
        return []
    ent = books.get(key)
    try:
        with open(path, "rb") as fh:
            head = fh.read(256)
    except OSError:
        return []
    if (not ent or transcripts.Tail(ent["ino"], ent["offset"]).moved(st)
            or not head.startswith(ent["head"][:min(256, ent["offset"])])):
        ent = {"ino": st.st_ino, "offset": 0, "rows": [], "head": b""}
    if st.st_size > ent["offset"]:
        tail = transcripts.Tail(off=ent["offset"])
        try:
            ent["rows"] += tail.records(path)
        except OSError:
            return []
        ent["offset"] = tail.off
        ent["head"] = head
        books[key] = ent
        try:
            _CACHE_DIR.mkdir(parents=True, exist_ok=True)
            tmp = cache_file.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_bytes(pickle.dumps(books, protocol=pickle.HIGHEST_PROTOCOL))
            tmp.replace(cache_file)
        except OSError:
            pass
    return copy.deepcopy(ent["rows"])


if __name__ == "__main__":
    sys.exit(main())

