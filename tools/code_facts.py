"""What tools/code_reach.py reads of each tools/ file, kept on disk by the file's own bytes.

code_reach keeps whole answers under a hash of every tools/*.py, so a push of one file made every answer again, and each
process that did parsed the ~65 modules a plan reaches (35-55 s for the queue's identities, 40 s cold on this repo's
box). Here each file's part is kept alone: a push costs the files it edited, and what reaches what across files is
still followed afresh by code_reach.reach, from these parts.

    seed()          # code_reach.reach and key read kept facts, in this process, instead of parsing
    facts(path)     # one file's: .imports .defs .methods .memo (what reach asks of a code_reach._Module), .top, .loads
    kept_many(qs, answer)   # code_reach._kept for many questions, with one read and one write of its store
    code_facts.py warm      # answer now, once, what was asked of the last tree (CI: beside eight scripts that all ask)
    code_facts.py asked     # keep what was asked of this tree, for the next one's `warm`

A file's facts depend on that file alone: its text, its own name (the module's), the Python that parsed it and the code
that made them (code_reach's and this module's, digested as loaded), and all four are in the record's key. Whether a used
name exists in another module is not a fact of this file, so every pair naming another module is kept, whatever that
module holds.

code_reach.py is not edited to do this on purpose. The plan identity and the readKey (code_reach.key of read_edition)
reach code_reach's own definitions (scan_keys calls key), so an edit there moves both: every saved plan is dropped and
every warmed read is made again. Nothing they reach names this module (tests/test_code_facts.py).

A record is written to a temporary file and renamed, and opens with the hash of what follows: a cut-off, damaged or
missing one is worked out again from the source, and two writers of one record write the same bytes."""
import ast
import hashlib
import json
import multiprocessing
import os
import sys
import tempfile
import time
import types
import zlib

import code_reach

#: Records kept per module, the newest: worktrees on different commits share the store.
KEEP = 4
#: The questions of code_reach._kept that _answer() can answer for a later tree.
ANSWERED = ("modules", "key", "text_key")
#: A record used is marked so (its mtime) at most this often, seconds.
TOUCH = 86400
#: Statements of a module's top level that code_reach follows by name. `top` hashes the others, which run at import
#: whatever a caller names.
_DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef, ast.Assign, ast.AnnAssign, ast.AugAssign, ast.Import, ast.ImportFrom)
#: What reach() is given for a definition's nodes: it asks only whether one is a class.
_CLASS, _OTHER = (ast.ClassDef(),), (None,)


def _digest_code(code):
    """A code object as text that is the same in every process: names, bytecode and constants, not line numbers."""
    consts = []
    for c in code.co_consts:
        if isinstance(c, types.CodeType):
            consts.append(_digest_code(c))
        elif isinstance(c, frozenset):
            consts.append(repr(sorted(map(repr, c))))
        else:
            consts.append(repr(c))
    return repr((code.co_name, code.co_code, code.co_names, code.co_varnames, code.co_freevars, code.co_cellvars, consts))


def _made_by():
    """A digest of the code that makes the facts, as this process loaded it (never read from the file, which a checkout
    may have moved since), and of the Python running it (ast.dump's form is its version's)."""
    if not _MADE_BY:
        out = [sys.implementation.cache_tag or "", hex(sys.hexversion)]
        for mod in (code_reach, sys.modules[__name__]):
            for name, obj in sorted(vars(mod).items()):
                if getattr(obj, "__module__", None) != mod.__name__:
                    continue
                for part, f in sorted(vars(obj).items()) if isinstance(obj, type) else [("", obj)]:
                    f = getattr(f, "fget", f)
                    if isinstance(f, types.FunctionType):
                        out.append(f"{mod.__name__}.{name}.{part} {f.__defaults__!r} {_digest_code(f.__code__)}")
        _MADE_BY.append(hashlib.sha256("\n".join(out).encode()).hexdigest())
    return _MADE_BY[0]


_MADE_BY = []


def _used(m, name, used):
    """`used` (what a definition uses) less what reach() makes nothing of: a repeat (it takes the last first, and the rest
    are then done) and a name of this module that this module neither defines nor imports (a builtin, a local)."""
    last = dict.fromkeys(reversed(used))
    return [list(u) for u in reversed(last) if u[0] != name or u[1] in m.defs or u[1] in m.imports]


def _make(path, name, data):
    """The record of the file `path` (module `name`) whose bytes are `data`."""
    text = data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")  # as path.read_text gives it
    m = code_reach._Module(path, text)
    defs = {}
    for what, nodes in m.defs.items():
        body, used, seen = code_reach._def_facts(m, name, nodes)
        defs[what] = [any(isinstance(n, ast.ClassDef) for n in nodes), body, _used(m, name, used), sorted(seen)]
    methods = {}
    for cls, of in m.methods.items():
        methods[cls] = {}
        for meth, node in of.items():
            body, used, seen = code_reach._method_facts(m, name, node)
            methods[cls][meth] = [body, _used(m, name, used), sorted(seen)]
    loads = []
    for node in ast.walk(m.tree):
        if isinstance(node, ast.Import):
            loads += [a.name.split(".")[0] for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            loads.append(node.module.split(".")[0])
    top = [ast.dump(n) for i, n in enumerate(m.tree.body)
           if not isinstance(n, _DEFS) and not (i == 0 and isinstance(n, ast.Expr) and isinstance(n.value, ast.Constant))]
    return {"imports": m.imports, "defs": defs, "methods": methods, "loads": sorted(set(loads)),
            "top": hashlib.sha1("\n".join(top).encode()).hexdigest()}


def _dir():
    return code_reach.STORE / "files"


def _read(path, key):
    """The record at `path`, or None when there is none whole for `key`."""
    try:
        raw = path.read_bytes()
        if raw[:32] != hashlib.sha256(raw[32:]).digest():
            return None
        rec = json.loads(zlib.decompress(raw[32:]))
        if rec["key"] != key:
            return None
        if time.time() - path.stat().st_mtime > TOUCH:
            os.utime(path)
        return rec
    except (OSError, ValueError, KeyError, TypeError, zlib.error):
        return None


def _write(path, rec):
    """Keep `rec` at `path`, and only the newest KEEP of its module's; a store that cannot be written keeps nothing."""
    body = zlib.compress(json.dumps(rec).encode(), 1)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(hashlib.sha256(body).digest() + body)
            os.replace(tmp, path)
        except OSError:
            os.unlink(tmp)
            raise
        dated = []
        for old in [*path.parent.glob(f"{path.name.split('.')[0]}.*.z"), *path.parent.glob("*.tmp")]:
            try:
                dated.append((old.stat().st_mtime, old))
            except OSError:
                pass  # another process's, renamed or removed under this loop
        records = sorted((d for d in dated if d[1].suffix == ".z"), reverse=True)
        stale = [d for d in dated if d[1].suffix == ".tmp" and d[0] < time.time() - 3600]
        for _, old in records[KEEP:] + stale:
            old.unlink(missing_ok=True)
    except OSError:
        pass


class _Facts:
    """One file's facts, read (or made) when first asked for: what code_reach.reach asks of a code_reach._Module."""

    def __init__(self, path):
        self.path, self._rec, self._memo = path, None, {}

    def rec(self):
        if self._rec is None:
            name, data = self.path.stem, self.path.read_bytes()
            key = hashlib.sha256(f"{name}\0{_made_by()}\0".encode() + data).hexdigest()
            at = _dir() / f"{name}.{key[:32]}.z"
            rec = _read(at, key)
            if rec is None:
                rec = {"key": key, **_make(self.path, name, data)}
                _write(at, rec)
            rec["imports"] = {k: tuple(v) for k, v in rec["imports"].items()}
            self._nodes = {k: _CLASS if v[0] else _OTHER for k, v in rec["defs"].items()}
            self._rec = rec
        return self._rec

    @property
    def imports(self):
        return self.rec()["imports"]

    @property
    def defs(self):
        self.rec()
        return self._nodes

    @property
    def methods(self):
        return self.rec()["methods"]

    @property
    def loads(self):
        """The first part of every module name the file imports, anywhere in it."""
        return self.rec()["loads"]

    @property
    def top(self):
        """A hash of the module-level statements that are not definitions, the file's docstring left out."""
        return self.rec()["top"]

    def memo(self, key, make):
        """(text, used, attribute names) of the ("def", name) or ("meth", class, name) `key`; `make`, which reads the
        syntax tree there is none of here, is not called."""
        got = self._memo.get(key)
        if got is None:
            rec = self.rec()
            text, used, seen = rec["defs"][key[1]][1:] if key[0] == "def" else rec["methods"][key[1]][key[2]]
            got = self._memo[key] = (text, [tuple(u) for u in used], frozenset(seen))
        return got


def _settled(st):
    """Whether a file's (size, mtime) is trusted to mean its bytes (code_reach.RACY)."""
    return time.time_ns() - st.st_mtime_ns > code_reach.RACY * 10**9


def facts(path):
    """The _Facts of the tools file `path`, one a process while it stands unchanged."""
    st = path.stat()
    k = (str(path), st.st_size, st.st_mtime_ns)
    hit = code_reach._PARSED.get(k)
    if not isinstance(hit, _Facts):
        hit = _Facts(path)
        if _settled(st):
            code_reach._PARSED[k] = hit
    return hit


def seed():
    """Have code_reach read every tools/ file through its facts from now on in this process: its cache of parsed files is
    given one for each file, which reads nothing until asked. A file edited after this is parsed as it always was."""
    parsed, root = code_reach._PARSED, code_reach.TOOLS
    for e in os.scandir(root):
        if e.name.endswith(".py"):
            st = e.stat()
            k = (str(root / e.name), st.st_size, st.st_mtime_ns)
            if k not in parsed and _settled(st):
                parsed[k] = _Facts(root / e.name)


def _reached(name):
    seen, todo = set(), [name]
    while todo:
        m = todo.pop()
        path = code_reach._source(m)
        if m in seen or path is None:
            continue
        seen.add(m)
        todo += _Facts(path).loads  # not facts(): the queue asks this at its start and would hold every file's
    return seen


def modules(name):
    """code_reach.modules(name), off the kept facts: every tools/ module `name` may load, itself among them."""
    return set(code_reach._kept(["modules", name], lambda: sorted(_reached(name))))


def kept_many(questions, answer):
    """[code_reach._kept(q, lambda: answer(i)) for i, q in enumerate(questions)], in one read and one write of the store. One
    at a time, each answer made hashed every tools/ file and wrote the store again (the queue asks ~370 reasons)."""
    tree = code_reach._tree()
    path = code_reach.STORE / f"{tree}.json"

    def read():
        try:
            kept = json.loads(path.read_text())
            return kept if isinstance(kept, dict) else {}
        except (OSError, ValueError):
            return {}
    kept, keys = read(), [json.dumps(q) for q in questions]
    made = {q: answer(i) for i, q in enumerate(keys) if q not in kept}
    if made and code_reach._tree(fresh=True) == tree:
        try:
            code_reach.STORE.mkdir(parents=True, exist_ok=True)
            fd, tmp = tempfile.mkstemp(dir=code_reach.STORE, suffix=".tmp")
            with os.fdopen(fd, "w") as f:
                json.dump({**read(), **made}, f)
            os.replace(tmp, path)
        except OSError as e:
            print(f"code_facts: {path} not written: {e}", file=sys.stderr)
    return [made[q] if q in made else kept[q] for q in keys]


def _asked():
    """Where the questions of an earlier tree wait for the next: a list of code_reach._kept's, as JSON texts."""
    return _dir() / "asked.json"


def _answer(question):
    """The answer code_reach or this module gives to a kept `question`, worked out afresh for this tree, or None for a
    question put by another module, which that module answers when it asks."""
    if question[0] == "modules":
        return sorted(_reached(question[1]))
    if question[0] == "key":
        # A text for a module there is none of: key() then answers without a look at the store, once for each question.
        return code_reach.key(question[1], set(question[2]), texts={"": ""}, opaque=tuple(question[3]))
    if question[0] == "text_key":
        return code_reach.text_key_of(code_reach.reach(question[1], question[2], opaque=tuple(question[3])))
    return None


def _record(path):
    _Facts(path).rec()


def _make_all():
    """Have the record of every file that has had one before, a core to each: one after the other the files of a push that
    leaves all without (an edit here, a lost store) took 9 to 15 s (run 51200666251)."""
    known = {p.name.split(".")[0] for p in _dir().glob("*.z")}
    paths = [p for p in sorted(code_reach.TOOLS.glob("*.py")) if p.stem in known]
    if len(paths) > 1:
        with multiprocessing.get_context("fork").Pool() as pool:
            pool.map(_record, paths, chunksize=1)


def warm():
    """Answer for this tree, from the kept facts, every question of `asked`: how many there were. A store holds one
    tree's answers, so after an edit each process that asked worked the same ones out again, eight at once (40 of the
    180 core-seconds of a CI shard)."""
    try:
        asked = [json.loads(q) for q in json.loads(_asked().read_text())]
    except (OSError, ValueError):
        return 0
    _make_all()
    seed()
    asked = [q for q in asked if q and q[0] in ANSWERED and code_reach._source(q[1])]
    kept_many(asked, lambda i: _answer(asked[i]))
    return len(asked)


def keep_asked():
    """Add the questions this tree's store holds to `asked`, less those of modules that are gone: how many it has."""
    asked, now = set(), set()
    for path, into in ((_asked(), asked), (code_reach.STORE / f"{code_reach._tree()}.json", now)):
        try:
            into.update(json.loads(path.read_text()))
        except (OSError, ValueError):
            pass
    want = sorted(q for q in asked | now if json.loads(q)[0] in ANSWERED and code_reach._source(json.loads(q)[1]))
    if want != sorted(asked):
        _asked().parent.mkdir(parents=True, exist_ok=True)
        _asked().write_text(json.dumps(want))
    return len(want)


if __name__ == "__main__":
    t0 = time.monotonic()
    n = {"warm": warm, "asked": keep_asked}[sys.argv[1]]()
    print(f"code_facts {sys.argv[1]}: {n} questions, {time.monotonic() - t0:.1f}s")
