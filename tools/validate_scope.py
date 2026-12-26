#!/usr/bin/env python3
"""What the deploy's validate job has to check, from what changed since the
last deployed commit.

    python3 tools/validate_scope.py BASE      # the diff BASE..HEAD, decided
    -> "full <reason>"                          one line: check every puzzle
    -> "files" then one puzzle path per line    check just these (maybe none)

A puzzle's check reads its own file plus the validator's code and the data
files that code opens, so a change can only alter another puzzle's answer if
it touches one of those. Nothing here is a list somebody keeps: the code is
what tools/code_reach.py says validate_annotations.main (and the authored
puzzle's builder) reach, and the data files are the names those modules'
sources mention. A tools/*.py edit that leaves every reached definition's
syntax tree alone (a comment, a helper nothing reached calls, a script that is
not imported) leaves the check incremental; so does any file no reached module
names (tests, other workflows).

A backlog allowance and an entry-table row each name one puzzle, so a change to
either (raised or lowered) adds just that puzzle's file to the list, found in
git's tree because the CI checkout is sparse; the workflow's "files" step adds
each listed path's folder to the checkout and checks it. A puzzle with no file,
or a backlog whose fields changed, is a full check.

Conservative by construction: a name that merely appears in a comment of a
reached module counts as read, an added or removed module that is reached is
a full check, and anything that cannot be compared (a base file git cannot
show) is a full check too.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import code_reach

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
#: (module, root definition) the check starts from: the validator, and the
#: builder of the one puzzle the full check covers that is not a file.
ROOTS = (("validate_annotations", "main"), ("build_authored_puzzle", "main"))
#: Changed puzzle files are checked one by one; these folders no check reads.
UNREAD = ("clues_only/", "docs/")
#: Work-queue state the burn jobs rewrite thousands of times a day. The reached
#: modules name it only in comments and messages, never open it, so it is no
#: input of any puzzle's check. Without this line the name match below made
#: every push that touched it a full check (~4 minutes the deploy waited on).
QUEUE_STATE = ("tools/data/shape_reannotate.json", "tools/data/shape_reannotate/*.json")


def queue_state(path):
    """True for a file of QUEUE_STATE (the one-file list of old, or a shard of the folder)."""
    for q in QUEUE_STATE:
        head, star, tail = q.partition("*")
        if path == q or (star and path.startswith(head) and path.endswith(tail)
                         and "/" not in path[len(head):]):
            return True
    return False
#: The annotator's prompts. Reached modules name them only in a docstring
#: (validate_annotations.py) and a hint message (annotation.py), never open
#: them (build_annotate_prompt, which does, is not reached), so they are no
#: input of any puzzle's check.
PROMPTS = ("tools/annotate_prompt.md", "tools/annotate_bag_prompt.md")
WORKFLOW = ".github/workflows/pages.yml"
#: Every other workflow. Reached modules name some (tests.yml) in comments
#: only; tests/test_validate_scope.py proves no string of theirs does. The name
#: match below made each edit of tests.yml a full check, sixteen jobs of the
#: twenty that may run at once.
OTHER_WORKFLOW = re.compile(r"\.github/workflows/(?!pages\.yml$)[^/]+\.ya?ml")
#: The jobs of WORKFLOW that run the check. An edit of any other job (the
#: build, the deploy) cannot change a puzzle's answer.
CHECK_JOBS = ("validate", "annotate")
_HEAD = []
#: Left out of the reach, beside the transports. validate_committed.scan_read asks scan_crop.can_crop only of a
#: clue whose words differ from HEAD's, and the deploy checks HEAD, so that code cannot change an answer here.
#: It reaches the scan filer (file_archive_org_puzzles), so following it made every edit of what it reaches
#: there a full check.
UNREACHED = (*code_reach.TRANSPORT, "scan_crop")


def reached(texts=None):
    """{(module, definition): hashed form} for everything ROOTS reach; the
    answer for tools/ as it stands is worked out once per process (it parses
    twenty modules)."""
    if texts is None and _HEAD:
        return _HEAD[0]
    out = {}
    for module, root in ROOTS:
        out.update(code_reach.reach(module, [root], texts, opaque=UNREACHED))
    if texts is None:
        _HEAD.append(out)
    return out


def sources(modules, texts=None):
    """The text of each module's source, from `texts` or tools/."""
    texts = texts or {}
    return {m: texts[m] if m in texts else (TOOLS / f"{m}.py").read_text(encoding="utf-8") for m in modules}


def named_files(modules):
    """The data file names (anything with a .ext that is not .py) the reached
    modules' sources mention, plus the clues file the workflow feeds the
    authored builder: a change to a file with such a name may change a check."""
    names = set()
    for text in sources(modules).values():
        names.update(re.findall(r"[\w.\-]+\.(?:json|tsv|txt|md|csv|yaml|yml)\b", text))
    flow = ROOT / WORKFLOW
    if flow.exists():
        names.update(Path(m).name for m in re.findall(r"--clues\s+(\S+)", flow.read_text(encoding="utf-8")))
    return names


BACKLOG = "tools/annotation_backlog.json"
#: Per-entry tables keyed "<puzzle id>/<entry id>" (tools/puzzle_rows.py
#: ENTRY_TABLES): a row only ever speaks about its own puzzle (the validator
#: and the blog checks look one up by that key), so an added or edited row is
#: an input of that puzzle's check alone. Burn commits file them beside the
#: puzzle they describe and used to force the full suite and a full check.
ENTRY_TABLES = tuple(f"tools/data/{n}.json" for n in ("setter_error",))
#: The big ledgers are folders of shards (tools/sharded_table.py): a shard
#: added or edited is the same kind of change as an edit of a table.
ENTRY_SHARD_GLOBS = ("tools/data/source_clue_wrong/*.json", "tools/data/blog_disagree/*.json",
                     "tools/data/source_answer_wrong/*.json")
ENTRY_SHARDS = re.compile(r"tools/data/(?:source_clue_wrong|blog_disagree|source_answer_wrong)/[\w\-]+\.json")


def entry_table_change(path, st):
    """Whether (st, path) is an added or edited entry-table file: a table is
    edited, a shard of a sharded one is edited or new."""
    return (path in ENTRY_TABLES and st == "M") or (bool(ENTRY_SHARDS.fullmatch(path)) and st in ("A", "M"))


def entry_rows_moved(old_text, new_text):
    """The puzzle ids whose rows an edit of an entry table added or changed,
    or None when a row was removed or either text is not the table's shape
    (removing a row can change the answer for a puzzle nobody re-checks)."""
    try:
        old, new = json.loads(old_text), json.loads(new_text)
        if not isinstance(old, dict) or not isinstance(new, dict) or set(old) - set(new):
            return None
        return {k.split("/", 1)[0] for k, v in new.items() if old.get(k) != v}
    except (ValueError, TypeError):
        return None


#: Keyed by puzzle id, a row speaking of that puzzle alone (the twin the
#: validator reads for a held book file, corroborate.py): a changed, added or
#: removed key moves just that puzzle's check, and a puzzle the commit deleted
#: has none left to check. The burn's renumbering commits rewrite it.
TWINS = "tools/data/book_twins.json"
#: {old id: new id}: only fetchers the check's reach touches read it, never a
#: puzzle's own check, so a row added moves nothing; one changed or dropped is
#: not told apart from a rewrite, and stays a full check.
RENAMED = "tools/data/renamed_ids.json"


def keys_moved(old_text, new_text):
    """The keys of a flat id table an edit added, dropped or changed, or None
    when either text is not a JSON object."""
    try:
        old, new = json.loads(old_text), json.loads(new_text)
        if not isinstance(old, dict) or not isinstance(new, dict):
            return None
        return {k for k in set(old) | set(new) if old.get(k) != new.get(k)}
    except (ValueError, TypeError):
        return None


def rows_only_added(old_text, new_text):
    """Whether an edit of a flat id table only added keys."""
    try:
        old, new = json.loads(old_text), json.loads(new_text)
        return isinstance(old, dict) and isinstance(new, dict) and all(k in new and new[k] == v for k, v in old.items())
    except (ValueError, TypeError, AttributeError):
        return False


def backlog_tightened(old_text, new_text):
    """The puzzle ids whose allowance the backlog lowered, or None when anything
    else moved: a raised or new allowance, a field added or dropped, or text
    that is not the file's shape. The file only ever shrinks (ratchet_backlog), so
    a change that lowers allowances can alter the answer only for the puzzles it
    names; one that raises any can alter any."""
    try:
        old, new = json.loads(old_text), json.loads(new_text)
        fields = {k for k in old if not k.startswith("_")}
        if fields != {k for k in new if not k.startswith("_")}:
            return None
        lowered = set()
        for f in fields:
            for pid in set(old[f]) | set(new[f]):
                a, b = old[f].get(pid, 0), new[f].get(pid, 0)
                if b > a:
                    return None
                if b < a:
                    lowered.add(pid)
        return lowered
    except (ValueError, AttributeError, TypeError):
        return None


def backlog_moved(old_text, new_text):
    """The puzzle ids whose allowance the backlog changed (raised, lowered, added
    or dropped), or None when a field was added or dropped or the text is not
    the file's shape. An allowance is per puzzle, so a change can alter the
    answer only for the puzzle it names."""
    try:
        old, new = json.loads(old_text), json.loads(new_text)
        fields = {k for k in old if not k.startswith("_")}
        if fields != {k for k in new if not k.startswith("_")}:
            return None
        return {pid for f in fields for pid in set(old[f]) | set(new[f])
                if old[f].get(pid, 0) != new[f].get(pid, 0)}
    except (ValueError, AttributeError, TypeError):
        return None


def check_jobs_text(text):
    """The CHECK_JOBS blocks of a workflow, comments and blank lines dropped:
    equal texts mean an edit left every step that runs the check alone."""
    out, keep = [], False
    for line in text.splitlines():
        m = re.match(r"  ([\w-]+):\s*$", line)
        if m:
            keep = m.group(1) in CHECK_JOBS
        elif re.match(r"\S", line):
            keep = False  # a top-level key: the jobs block is over
        if keep and line.strip() and not line.lstrip().startswith("#"):
            out.append(line.rstrip())
    return "\n".join(out)


def git_puzzle_paths(stems):
    """{stem: path} for each puzzle id in `stems` that has a puzzle file at HEAD,
    from git's tree rather than the disk (the CI checkout is sparse)."""
    out = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "-r", "--name-only", "HEAD", "--", "puzzles/"],
                         check=True, capture_output=True, text=True).stdout
    found = {}
    for line in out.splitlines():
        if re.fullmatch(r"puzzles/[^/]+/[^/]+/[^/]+\.json", line) and Path(line).stem in stems:
            found[Path(line).stem] = line
    return found


def decide(changes, base_text=None, head_text=None, resolve=None):
    """("full", reason) or ("files", [puzzle paths]) for `changes`, a list of
    (git status letter, path). base_text(path) is the file as at the base
    (None when git cannot show it); it is only called for a modified tools/
    module the check reaches, or the backlog. head_text(path) is the file as it
    stands (default: read from the tree). resolve(stems) maps puzzle ids named
    by a changed allowance or entry-table row, whose file the commit did not
    touch, to their paths (default: git's tree at HEAD); those puzzles are
    returned to check along with the edited ones."""
    head = reached()
    modules = {m for m, _ in head}
    names = None
    check, edited = [], {}
    moved_ids = set()
    rows = set()
    twins = set()
    for st, path in changes:
        if path in (TWINS, RENAMED) and st == "M" and base_text:
            old = base_text(path)
            new = head_text(path) if head_text else (ROOT / path).read_text(encoding="utf-8")
            if old is not None and path == RENAMED and rows_only_added(old, new):
                continue
            moved = keys_moved(old, new) if old is not None and path == TWINS else None
            if moved is None:
                return "full", f"{path} changed, a file the check reads"
            twins |= moved
            continue
        if path.startswith(UNREAD) or queue_state(path) or path in PROMPTS or OTHER_WORKFLOW.fullmatch(path):
            continue
        if entry_table_change(path, st) and base_text:
            old = "{}" if st == "A" else base_text(path)
            new = head_text(path) if head_text else (ROOT / path).read_text(encoding="utf-8")
            moved = entry_rows_moved(old, new) if old is not None else None
            if moved is None:
                return "full", f"{path} lost a row or changed shape"
            rows |= moved
            continue
        if path == BACKLOG and st == "M" and base_text:
            old = base_text(path)
            new = head_text(path) if head_text else (ROOT / path).read_text(encoding="utf-8")
            moved = backlog_moved(old, new) if old is not None else None
            if moved is None:
                return "full", f"{path} changed, a file the check reads"
            moved_ids |= moved
            continue
        if re.fullmatch(r"puzzles/[^/]+/[^/]+/[^/]+\.json", path):
            if st in ("A", "M"):
                check.append(path)
            elif st != "D":
                return "full", f"{st} {path}"
            continue
        if re.fullmatch(r"puzzles/[^/]+/[^/]+/[^/]+\.blog", path):
            # A puzzle's blog facts (tools/blog_store.py): its puzzle is checked again.
            if st in ("A", "M"):
                check.append(path[:-len(".blog")] + ".json")
            elif st != "D":
                return "full", f"{st} {path}"
            continue
        if path == WORKFLOW:
            # Only an edit of the jobs that run the check can move an answer.
            # Every edit used to be a full check, and while one waited on the
            # live deploy (the diff base) every push behind it ran twelve
            # shards too, which kept the runners busy and the deploy waiting.
            old = base_text(path) if base_text and st == "M" else None
            if old is None:
                return "full", f"{path} changed"
            new = head_text(path) if head_text else (ROOT / path).read_text(encoding="utf-8")
            if check_jobs_text(old) != check_jobs_text(new):
                return "full", f"{path} changed in a job that runs the check"
            continue
        m = re.fullmatch(r"tools/([^/]+)\.py", path)
        if m:
            if m.group(1) not in modules:
                continue  # not imported by anything the check runs (a deleted one included)
            if st != "M":
                return "full", f"{st} {path}"
            old = base_text(path) if base_text else None
            if old is None:
                return "full", f"{path} changed and its old text is not to hand"
            edited[m.group(1)] = old
            continue
        if names is None:
            names = named_files(modules)
        if Path(path).name in names:
            return "full", f"{path} changed, a file the check reads"
    # An allowance or an entry-table row speaks about one puzzle, so the puzzle
    # it names is checked as if the commit had edited it. Its file is looked up
    # in git (the CI checkout is sparse); one that cannot be found is a full check.
    stems = {Path(p).stem for p in check}
    unchanged = (moved_ids | rows) - stems
    if unchanged:
        found = (resolve or git_puzzle_paths)(unchanged)
        gone = sorted(unchanged - set(found))
        if gone:
            return "full", "an allowance or entry table row names a puzzle with no file: " + ", ".join(gone[:3])
        check.extend(found[s] for s in sorted(found))
    if twins - stems:
        check.extend(f for _, f in sorted(git_puzzle_paths(twins - stems).items()) if f not in check)
    if edited:
        before = reached(edited)
        after = head
        if before != after:
            moved = sorted(f"{m}.{d}" for m, d in set(before) ^ set(after)
                           | {k for k in before if k in after and before[k] != after[k]})
            return "full", "the check's code changed: " + ", ".join(moved[:6]) + (" ..." if len(moved) > 6 else "")
    return "files", check


def git_changes(base):
    out = subprocess.run(["git", "-C", str(ROOT), "diff", "--no-renames", "--name-status", base, "HEAD"],
                         check=True, capture_output=True, text=True).stdout
    return [tuple(line.split("\t", 1)) for line in out.splitlines() if line]


def git_show(base):
    def show(path):
        r = subprocess.run(["git", "-C", str(ROOT), "show", f"{base}:{path}"], capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None
    return show


def main(argv):
    if len(argv) != 1:
        print(__doc__)
        return 2
    changes = git_changes(argv[0])
    print(f"since {argv[0]} (last deployed): {len(changes)} path(s) changed", file=sys.stderr)
    for st, path in changes[:60]:
        print(f"  {st}\t{path}", file=sys.stderr)
    if len(changes) > 60:
        print(f"  ... and {len(changes) - 60} more", file=sys.stderr)
    mode, what = decide(changes, git_show(argv[0]))
    if mode == "full":
        print(f"full {what}")
    else:
        # No bare newline for an empty list: the workflow's `[ -s check.txt ]`
        # would read it as a file and xargs would then run the check with no
        # arguments, which is the whole corpus.
        print("\n".join(["files", *what]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
