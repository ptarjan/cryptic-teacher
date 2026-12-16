"""Each paper's finished plan kept on disk as it lands, reused by any later process while nothing it is made of moved.

edition_queue._plan works every paper's fa.plan out in a forked child and only the whole answer reaches the parent:
a restart, a reload or a killed child in the middle (17-65 minutes a pass) threw every planned paper away, so new work
waited hours (12-03: no plan finished from 10:26 to past 17:40). Here each paper's raw fa.plan answer (before
only_evidence, so edition_queue's own code is not part of it) is written to ~/.cache/corpus_queue/plan_paper/<paper>.pickle
(tmp + rename) with

  - the paper's fa.plan_stamp (its ledger, sister ledgers, edition manifests, held folders, scan and solution keys, the
    VLM version, the request) and the request it was made for,
  - the planner's code identity (code_identity): the bytes of fa, its top-level imports and tools/reasons/*.py,
  - the wall time it was made and where its ledger ended then.

A later pass takes the saved plan when the code identity and the request are the same, it is under MAX_AGE old, and
either the stamp is the same, or only what the queue's own units move differs: its ledger grew (the scans and reads the
rows appended since record are left out of the reused plan), its sister ledgers, or the held puzzle folders. The asked set
(the editions annotation asked to have read again) moves the same way: an edition leaves it when its read lands, so an
asked set that only lost editions the ledger shows read since is the same plan with those units out, and one that gained
an edition already planned as a first read is the same plan too (asked_blocked). Anything else (a manifest, a scan or
solution key, the VLM, any other asked edition) plans afresh. Every failure to read or write a file is a plain miss: the
paper is planned as before. CT_PLAN_SAVED=0 turns it all off. why_not() says why the last reuse() refused, for the log.

The held listing's version (stamp[3]) counts a process's listings, so it means nothing across processes: it is never
compared here (the folders' stats, stamp[4], say what it says)."""
import ast
import datetime
import hashlib
import os
import pickle
import re
import tempfile
import time
from pathlib import Path

#: Bump to drop every saved plan (the file's own layout changed).
VERSION = 1
#: Seconds a saved plan is taken at most. The queue consumes one plan for hours (fa.PLAN_FULL, 24 h, is when a paper's
#: in-process plan is made whole again, fa.PLAN_REUSE 3600 s its stamp's backstop), so two hours, about two full passes, is
#: well under what a running queue already works from; and a plan whose ledger moved this long is the same plan with
#: fewer units, which the queue's own `tried` set takes out anyway.
MAX_AGE = float(os.environ.get("CT_PLAN_SAVED_MAX_AGE", "7200"))
#: Indexes of fa._plan_stamp's tuple that may differ while a saved plan is still taken (the queue's own units move
#: them): the ledger's stat, the sister ledgers' stats, the held year folders' stats. Index 3, the held listing's
#: version, is a per-process counter: ignored altogether.
MOVES = (0, 1, 4)
PER_PROCESS = (3,)
#: Index of the asked set (a frozenset of editions) in fa._plan_stamp's tuple; reuse() judges it apart from the rest.
ASKED = 9
#: The reasons of an edition's first read: fa._plan_paper_fresh leaves them as they are for an asked edition, so asking
#: an edition planned for one of these moves no unit.
FIRST_READS = ("never read", "never read (Gale fetch)", "just laid out")
#: Why the last reuse() refused (one text, or empty): read through why_not().
_MISS = []
#: How much of the ledger's end is hashed to know it is the same file, appended to.
TAIL = 4096
#: Module names the planner does not reach that fa imports at its top: fetchers and filers of other sources.
SKIP = re.compile(r"^(fetch_|file_(?!archive_org_puzzles$)|daily_fetch$|http_fetch$|trove_|desktop_|ocr_)")

TOOLS = Path(__file__).resolve().parent
_ID = []
_FILES_ID = []


def enabled():
    return os.environ.get("CT_PLAN_SAVED", "1") not in ("", "0")


def dir_():
    return Path(os.path.expanduser("~/.cache/corpus_queue/plan_paper"))


def _top_imports(text, mods):
    names = set()
    for m in re.finditer(r"^(?:from\s+([A-Za-z_]\w*)[^\n]*|import\s+([^\n#]+))", text, re.M):
        if m.group(1):
            names.add(m.group(1))
        else:
            names.update(re.split(r"\s*,\s*", re.sub(r"\s+as\s+\w+", "", m.group(2)).strip()))
    return {n for n in names if n in mods and not SKIP.match(n)}


def code_files(tools=TOOLS):
    """The files whose bytes are the planner's code: file_archive_org_puzzles, fix_reasons and tools/reasons/*.py, and
    every module they import at the top of a file, transitively (not the fetchers and filers of other sources). Not
    edition_queue and the modules only it reaches: its part of a plan (only_evidence and the rest) runs on what is
    saved, so other rooms' pushes there do not move this."""
    mods = {p.stem for p in tools.glob("*.py")}
    seen, todo = set(), ["file_archive_org_puzzles", "fix_reasons"]
    while todo:
        m = todo.pop()
        if m in seen or m not in mods:
            continue
        seen.add(m)
        try:
            todo.extend(_top_imports((tools / f"{m}.py").read_text(errors="replace"), mods))
        except OSError:
            pass
    return [tools / f"{m}.py" for m in sorted(seen)] + sorted((tools / "reasons").glob("*.py"))


def files_identity(tools=TOOLS):
    """A hash of code_files' bytes: any edit of fa, of what it imports at its top or of a reason moves it."""
    h = hashlib.sha1(f"plan_saved {VERSION}".encode())
    for p in code_files(tools):
        h.update(p.name.encode() + b"\0")
        h.update(hashlib.sha1(p.read_bytes()).digest())
    return h.hexdigest()


#: The fa definitions a plan starts from: fa.plan, and by name everything it uses (code_reach.reach).
ROOTS = ("plan",)
FA = "file_archive_org_puzzles"
#: Statements of a module's top level that code_reach follows by name (definitions, assignments, imports: reach hashes the
#: ones the plan uses). Any other (a module-level if, try, loop, call) runs at import whatever the plan names, so the
#: identity holds all of them.
_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Import, ast.ImportFrom)


def _reason_files(tools, only=None):
    """tools/reasons/*.py in name order, or only those whose stem is in `only`."""
    return [p for p in sorted((Path(tools) / "reasons").glob("*.py")) if only is None or p.stem in only]


def _reason_facts(tools, mods, only=None):
    """(the fa names, the other tools modules) the registered reasons use: every `fa.X` (any alias of fa), every
    `from fa import X`, every tools module they import or read through fa (`fa.scan_queue`). A reason's due() is the
    planner's code too, and fix_reasons.registered() loads it by file name, so no import reaches it. Raises for what it
    cannot tell (a star import, a file that does not parse): the identity then falls back to the files'."""
    names, modules = set(), {"fix_reasons"}
    for path in _reason_files(tools, only):
        tree = ast.parse(path.read_bytes())
        aliases = {FA}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    top = a.name.split(".")[0]
                    if top == FA:
                        aliases.add(a.asname or a.name)
                    elif top in mods:
                        modules.add(top)
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                top = n.module.split(".")[0]
                if top == FA:
                    if any(a.name == "*" for a in n.names):
                        raise ValueError(f"{path.name}: star import of {FA}")
                    names.update(a.name for a in n.names)
                elif top in mods:
                    modules.add(top)
        for n in ast.walk(tree):
            if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id in aliases:
                names.add(n.attr)
    modules |= {n for n in names if n in mods}
    return names - modules, modules


def _top_level(tools, module=FA):
    """A hash of `module`'s (fa by default) module-level statements that are not definitions (code_reach follows
    definitions by name only)."""
    import code_reach

    def answer():
        body = code_reach._parsed(tools / f"{module}.py").tree.body
        keep = [ast.dump(n) for i, n in enumerate(body)
                if not isinstance(n, _DEFS) and not (i == 0 and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
        return hashlib.sha1("\n".join(keep).encode()).hexdigest()
    return code_reach._kept(["plan_saved.top", module], answer)


#: Modules the registry itself is made of: hashed whole whatever the reasons name of them (fix_reasons.registered() loads
#: every reason by file name, so the module's every definition is the planner's).
WHOLE = ("fix_reasons",)


def _module_uses(tools, mods, modules, only=None):
    """{module: the names the registered reasons take of it} for each of `modules` (_reason_facts' second answer), or None
    for a module that is to be hashed whole: one in WHOLE, one a reason takes by `import *` or in any way but by the name of
    one of its attributes (`mod.name`, `from mod import name`, `fa.mod.name`, `from fa import mod` then `mod.name`: a module
    passed on, assigned or called is a doubt), or one the reasons name no attribute of. Used by reach_identity: a reason
    that calls `ocr_clues.is_word` depends on that function and what it reaches (code_reach.key), not on the other 280 KB
    of the reader's file."""
    uses = {m: set() for m in modules}
    whole = set(WHOLE)
    for path in _reason_files(tools, only):
        tree = ast.parse(path.read_bytes())
        parent = {id(c): n for n in ast.walk(tree) for c in ast.iter_child_nodes(n)}
        fa_alias, mod_alias = {FA}, {}
        for n in ast.walk(tree):
            if isinstance(n, ast.Import):
                for a in n.names:
                    top = a.name.split(".")[0]
                    if top == FA:
                        fa_alias.add(a.asname or a.name)
                    elif top in uses:
                        if "." in a.name:
                            whole.add(top)
                        else:
                            mod_alias[a.asname or a.name] = top
            elif isinstance(n, ast.ImportFrom) and n.module and not n.level:
                top = n.module.split(".")[0]
                if top == FA:
                    for a in n.names:
                        if a.name in uses:
                            mod_alias[a.asname or a.name] = a.name
                elif top in uses:
                    if "." in n.module:
                        whole.add(top)
                    for a in n.names:
                        if a.name == "*":
                            whole.add(top)
                        else:
                            uses[top].add(a.name)

        def take(node, module):
            up = parent.get(id(node))
            if isinstance(up, ast.Attribute) and up.value is node and isinstance(up.ctx, ast.Load):
                uses[module].add(up.attr)
            else:
                whole.add(module)
        for n in ast.walk(tree):
            if isinstance(n, ast.Name) and n.id in mod_alias:
                take(n, mod_alias[n.id])
            elif (isinstance(n, ast.Attribute) and n.attr in uses and isinstance(n.value, ast.Name)
                  and n.value.id in fa_alias):
                take(n, n.attr)
    return {m: None if m in whole or not uses[m] else tuple(sorted(uses[m])) for m in modules}


def reach_identity(tools=TOOLS, only=None):
    """A hash of the code a plan is made of and no more: the definitions fa.plan reaches by name (code_reach.key: across
    this repo's modules, a def's syntax tree with comments and docstrings left out), those the registered reasons name, fa's
    own module-level statements, the registry and each reason file's bytes, and of each other module a reason loads the
    names it takes of it (_module_uses: what they reach by code_reach.key, and the module's statements outside definitions;
    the whole file only for the registry or a module a reason uses in a way the names do not tell).
    An edit of the reader (read_page, scan, a filer's own helpers) moves none of it: the plan's inputs it changes are in
    the stamp (the scan and solution keys) already. Raises when `tools` is not the tree code_reach reads, or on any
    doubt (reason_facts): the caller falls back to files_identity. `only` (a set of reason file stems): the identity the planner
    had with just those reasons registered (what a saved plan made before later reasons were added was made by)."""
    import code_reach
    if Path(tools).resolve() != Path(code_reach.TOOLS).resolve():
        raise ValueError("not code_reach's tree")
    mods = {p.stem for p in Path(tools).glob("*.py")}
    names, modules = _reason_facts(Path(tools), mods, only)
    h = hashlib.sha1(f"plan_saved {VERSION} reach".encode())
    h.update(code_reach.key(FA, sorted(set(ROOTS) | names)).encode())
    h.update(_top_level(Path(tools)).encode())
    uses = _module_uses(Path(tools), mods, modules, only)
    for m in sorted(modules):
        if uses[m] is None:
            h.update(m.encode() + b"\0" + hashlib.sha1((Path(tools) / f"{m}.py").read_bytes()).digest())
        else:
            h.update(m.encode() + b"\0reach\0" + code_reach.key(m, uses[m]).encode() + _top_level(Path(tools), m).encode())
    for p in _reason_files(tools, only):
        h.update(p.name.encode() + b"\0" + hashlib.sha1(p.read_bytes()).digest())
    return h.hexdigest()


def reasons_state(tools=TOOLS):
    """{reason file stem: sha1 of its bytes} of tools/reasons/*.py."""
    return {p.stem: hashlib.sha1(p.read_bytes()).hexdigest() for p in _reason_files(tools)}


def code_identity(tools=TOOLS):
    """What a saved plan's code is: reach_identity, or files_identity when that cannot be worked out (or CT_PLAN_IDENTITY=files).
    The two never equal, so a record made under one is never taken under the other. Taken once a process."""
    _MODE[:] = ["files (CT_PLAN_IDENTITY=files)"]
    if os.environ.get("CT_PLAN_IDENTITY", "reach") != "files":
        try:
            got = reach_identity(tools)
            _MODE[:] = ["reach"]
            return got
        except Exception as e:
            _MODE[:] = [f"files, the reach one failed: {type(e).__name__}: {e}"[:160]]
    return files_identity(tools)


#: Which identity code_identity last gave ("reach", or the files' one and why): told in the log.
_MODE = []


def mode():
    return _MODE[0] if _MODE else ""


def identity():
    """code_identity once a process; "" (never matches) when it cannot be worked out."""
    if not _ID:
        try:
            _ID.append(code_identity())
            _STATE.append(reasons_state() if mode() == "reach" else None)
        except Exception:
            _ID[:] = [""]
            _STATE[:] = [None]
    return _ID[0]


#: reasons_state() as of the same moment as identity() (once a process), or None when the identity is not the reach one.
_STATE = []


def state():
    identity()
    return _STATE[0] if _STATE else None


def tally_identity():
    """files_identity once a process: what the first-read tallies are kept under (a yield measured with other reader code is
    not this code's), unchanged by the narrower plan identity."""
    if not _FILES_ID:
        try:
            _FILES_ID.append(files_identity())
        except Exception:
            _FILES_ID.append("")
    return _FILES_ID[0]


def _path(paper_key):
    return dir_() / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', paper_key)}.pickle"


def _tail(ledger, size):
    """Hash of the `size`-byte ledger's last TAIL bytes up to `size`, or None."""
    try:
        with open(ledger, "rb") as f:
            lo = max(0, size - TAIL)
            f.seek(lo)
            return hashlib.sha1(f.read(size - lo)).hexdigest()
    except OSError:
        return None


def _request(cache, paper_key, reread, asked):
    return (str(cache), paper_key, reread, tuple(sorted(asked)))


def save(paper_key, cache, reread, asked, stamp, ledger, scans, reads, planned_dirs, code=None):
    """Keep one paper's raw plan (False when it cannot be: no stamp, a failed write)."""
    if not enabled() or stamp is None or not (code or identity()):
        return False
    try:
        size = stamp[0][1] if stamp[0] else None
        rec = {"v": VERSION, "code": code or identity(), "req": _request(cache, paper_key, reread, asked), "stamp": stamp,
               "at": time.time(), "ledger": str(ledger), "size": size, "reasons": state() if code is None else None,
               "tail": None if size is None else _tail(ledger, size), "dirs": planned_dirs,
               "scans": scans, "reads": reads}
        d = dir_()
        d.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=d, prefix=".plan.", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                pickle.dump(rec, f, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, _path(paper_key))
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return True
    except Exception:
        return False


def read_record(path, version):
    """The record saved at `path` by this `version`; None when there is none, it is another version's or it cannot be read."""
    try:
        with open(path, "rb") as f:
            rec = pickle.load(f)
        return rec if isinstance(rec, dict) and rec.get("v") == version else None
    except Exception:
        return None


def load(paper_key):
    return read_record(_path(paper_key), VERSION)


def _appended(rec):
    """{edition: whether it was read since} of the ledger rows appended since the saved plan's stamp, or None when the
    ledger is no longer that file grown (shorter, or its end is not what the plan saw). A scan appends its edition's row
    too, with the old "readAt": that page's read is still to be done."""
    size, ledger = rec.get("size"), rec.get("ledger")
    if size is None or not ledger:
        return None
    try:
        if os.stat(ledger).st_size < size or _tail(ledger, size) != rec.get("tail"):
            return None
        with open(ledger, "rb") as f:
            f.seek(size)
            data = f.read()
    except OSError:
        return None
    # The saved size may end inside a row being appended (stat taken mid-write): start at the next line.
    if size and not _ends_line(ledger, size):
        data = data.split(b"\n", 1)[-1] if b"\n" in data else b""
    import scan_queue
    out, since = {}, rec["stamp"][0][0] / 1e9  # the ledger's last append before the plan
    for line in data.split(b"\n"):
        for row in scan_queue.parse_line(line) if line.strip() else ():
            if "edition" in row:
                out[row["edition"]] = out.get(row["edition"], False) or _read_since(row, since)
    return out


def _read_since(row, since):
    """Whether the row's own read ("readAt") is later than `since` (epoch seconds; "readAt" is whole seconds)."""
    try:
        at = datetime.datetime.fromisoformat(row["readAt"])
    except (KeyError, TypeError, ValueError):
        return False
    return at.timestamp() >= int(since)


def _ends_line(ledger, size):
    try:
        with open(ledger, "rb") as f:
            f.seek(size - 1)
            return f.read(1) == b"\n"
    except OSError:
        return False


def added_reasons(rec, tools=TOOLS):
    """The stems of the reasons registered now that the saved plan `rec` was made without, when they are the only difference
    between its code and this process's: every reason it was made with is here with the same bytes, and the planner's code
    with just those reasons is the identity it was saved under (reach_identity(only=)), and the tools tree is still what this
    process started on. Else None. What an added reason can change is claims()."""
    old, now = rec.get("reasons"), state()
    if not old or not now or mode() != "reach" or any(now.get(s) != h for s, h in old.items()):
        return None
    added = sorted(set(now) - set(old))
    if not added:
        return None
    try:
        if reach_identity(tools, only=set(old)) != rec.get("code") or reach_identity(tools) != identity():
            return None
    except Exception:
        return None
    return added


def claims(stems, rows):
    """Whether the registered reasons `stems` (added since a plan was made, added_reasons) claim any of `rows`, the paper's
    ledger rows as the planner reads them ({} for an edition with none): True when one's due() holds for a row or its
    full_row, or its rescan() for the row, or when it cannot be told (a reason not loaded, a call that raises).

    Why False means the plan stands: a registered reason reaches the planner by four doors. fix_reasons.due(row), asked by
    fa.fix_reason of the row and its full_row (every caller passes a ledger row of the paper: due_reason, _edition_reason,
    unit_skip, keeps_vlm), answers the first reason, in file order, whose due() holds, so a reason whose due() holds for
    neither moves no answer; fix_reasons.rescans(row), asked by scan_current, the same through rescan(); the lists
    (BLANKET_PASSES, SOLUTION_FIXES, corrects ...) and RANKS, which hold its text and are read by membership of a reason the
    planner has given a unit, which this reason's text is not while it claims no row; and waits(), which the planner never asks.
    The old reasons' answers, and everything else the plan is made of, are as they were (added_reasons)."""
    import edition_commit
    import fix_reasons
    reg = fix_reasons.registered()
    chosen = [reg[s] for s in stems if s in reg]
    if len(chosen) != len(stems):
        return True
    for row in rows:
        try:
            asked = (row, edition_commit.full_row(row) if row else row)
            for r in chosen:
                if r.due is not None and any(r.due(a) for a in asked):
                    return True
                if r.rescan is not None and r.rescan(row):
                    return True
        except Exception:
            return True
    return False


def _rewrite(paper_key, rec):
    """Keep `rec` (a loaded record, changed) as the paper's saved plan; False when it cannot be written."""
    try:
        d = dir_()
        fd, tmp = tempfile.mkstemp(dir=d, prefix=".plan.", suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                pickle.dump(rec, f, protocol=pickle.HIGHEST_PROTOCOL)
            os.replace(tmp, _path(paper_key))
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return True
    except Exception:
        return False


def why_not():
    """Why the last reuse() gave None, in a few words ("" when it did not refuse)."""
    return _MISS[0] if _MISS else ""


def _miss(why):
    _MISS[:] = [why]
    return None


def asked_blocked(then, now, gone, reads):
    """None when the asked set `now` may stand in for `then` (the one the saved plan was made with), else why not.
    `gone` is _appended's {edition: read since}, `reads` the saved plan's read units. An edition that left the set must
    show a read since (a request closes when its source is read after it). One that joined must be a first read the plan
    already holds, not read since: fa gives an asked first read no reason of its own."""
    for e in sorted(then - now):
        if not gone.get(e):
            return f"asked edition {e} left the set with no read since"
    first = {u.get("rel") for u in reads if u.get("reason") in FIRST_READS}
    for e in sorted(now - then):
        if e in gone or e not in first:
            return f"edition {e} newly asked"
    return None


def reuse(paper_key, cache, reread, asked, stamp, now=None, code=None, rows=None):
    """(scans, reads, planned dirs, note) of the saved plan of `paper_key` when it stands, else None (why_not() says why).
    The scans and reads the ledger rows appended since record are left out; `note` says what was done.
    `rows`: a function giving the paper's ledger rows as the planner reads them ({} among them), asked only when the plan
    was made by the same code less some reasons registered since (added_reasons): it stands when none of them claims a row."""
    _MISS[:] = []
    if not enabled():
        return _miss("CT_PLAN_SAVED=0")
    if stamp is None:
        return _miss("no stamp")
    try:
        rec = load(paper_key)
        if rec is None:
            return _miss("none saved")
        extra = ""
        if rec["code"] != (code or identity()) or not rec["code"]:
            added = added_reasons(rec) if code is None and rows is not None and rec["code"] else None
            if not added:
                return _miss(f"made by other code (this one's identity: {mode() or 'not worked out'})")
            if claims(added, rows()):
                return _miss(f"made before {len(added)} reasons now registered, which claim rows of this paper ({added[0]}...)")
            extra = f", made before {len(added)} reasons that claim none of its rows"
            rec["code"], rec["reasons"] = identity(), state()
            _rewrite(paper_key, rec)
        elif code is None and rec.get("reasons") is None and state():
            rec["reasons"] = state()  # same code, a record from before reasons were noted: noted now
            _rewrite(paper_key, rec)
        if tuple(rec["req"][:3]) != _request(cache, paper_key, reread, ())[:3]:
            return _miss("another request")
        age = (time.time() if now is None else now) - rec["at"]
        if not 0 <= age < MAX_AGE:
            return _miss(f"{age / 60:.0f} min old")
        old = rec["stamp"]
        if old is None or len(old) != len(stamp):
            return _miss("stamp of another shape")
        then, asked_now = frozenset(rec["req"][3]), frozenset(asked)
        moved = then != asked_now
        if moved and (len(stamp) <= ASKED or old[ASKED] != then or stamp[ASKED] != asked_now):
            return _miss("asked set not as stamped")
        differ = [i for i in range(len(stamp)) if i not in PER_PROCESS and not (moved and i == ASKED) and old[i] != stamp[i]]
        if any(i not in MOVES for i in differ):
            return _miss("stamp part " + ", ".join(str(i) for i in differ if i not in MOVES) + " moved")
        scans, reads = rec["scans"], rec["reads"]
        note = f"{paper_key}: saved plan of {age / 60:.0f} min ago taken ({len(scans)} scans, {len(reads)} reads){extra}"
        gone = None
        if differ or moved:
            gone = _appended(rec)
            if gone is None:
                return _miss("ledger is not the saved file grown")
        if moved:
            why = asked_blocked(then, asked_now, gone, reads)
            if why:
                return _miss(why)
            note += f", asked set moved by {len(then - asked_now)} reads since and {len(asked_now - then)} first reads"
        if gone:
            before = len(scans) + len(reads)
            scans = [u for u in scans if u["rel"] not in gone]
            reads = [u for u in reads if not gone.get(u["rel"])]
            note += f", {before - len(scans) - len(reads)} units of {len(gone)} edition rows appended since left out"
        return list(scans), list(reads), rec.get("dirs"), note
    except Exception as e:
        return _miss(f"{type(e).__name__} reading the saved plan")
