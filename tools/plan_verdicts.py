"""Each paper's per-edition verdicts kept on disk between plans, so a plan after a push works out again only the editions the push moved.

plan_saved keeps a paper's finished plan, all or nothing: a push that moves the planner's code (a reason added, a helper
edited) plans every paper afresh, and 87% of a fresh plan is the same few functions asked of every ledger row again: fa's
_edition_reason (which calls fix_reason, ~100 registered reasons' due() each reading cached OCR files per page), unit_skip's
second fix_reason and scan_current's fix_reasons.rescans. 12-16: 12 of 23 plans in a day were "made by other code", 5
"reasons now registered which claim rows", each 1,500-3,500 s of CPU and 8-10 GB read, a plan running nearly always.

fa already keeps a PaperPlan per paper in the process (its reasons memo: `row`, memo key, why, per edition), but each plan is a
fresh child, so none of it ever stood. Here the answers are written to ~/.cache/corpus_queue/plan_paper/<paper>.verdicts.pickle
when a paper is planned afresh, and read back by the next fresh plan, which gives each edition its saved answer when every
one of these holds (any other edition is worked out as before, by the same code):

  - the request is the same (cache, paper, --reread) and the saved answers were first worked out under MAX_AGE ago (24 h, fa's
    PLAN_FULL: the backstop for what no key sees);
  - the code the verdicts are made of is the same: `core`, a key over what fa's _edition_reason, scan_of, fix_reason and
    _planned_known reach (code_reach, as plan_saved.reach_identity), fa's module-level statements, fix_reasons, and the data
    files that code names;
  - the ledger is the file the answers were made from, grown (plan_saved._appended), and the edition has no row appended since:
    its row is the very row the answer was made of;
  - the held puzzles of the edition's numbers (the file's stat, the day held) are as they were, and the memo key fa takes in
    _edition_reason (files hash, linked solutions, the VLM seen, ...) is as it was (fa compares it when it looks the answer up);
  - no reason that changed since (added, edited, or reaching an edited helper or a data file it names) claims its row: the
    four doors of plan_saved.claims, due(row), due(full_row), rescan(row), none of which holds, and the answer's reason text is
    not one a removed or edited reason held. An edition one claims is worked out afresh, the rest keep their answers.

Three answers are kept per edition: the _edition_reason's why (seeded into the PaperPlan's reasons memo), fix_reason(row)
(unit_skip and the likely predictions ask it again of every read row) and fix_reasons.rescans(row) (scan_current). fa is not
edited: fix_reason and fix_reasons.rescans are rebound in the plan's own child to a memo by the very row object (as
plan_stages rebinds the stage functions), so no scan key, solution key or plan identity moves.

Every failure is a plain miss: the paper is planned as before. CT_PLAN_VERDICTS=0 turns it off (and CT_PLAN_SAVED=0). why_not()
says why the last begin() took nothing, for the log."""
import hashlib
import os
import pickle
import re
import tempfile
import time
import zlib
from pathlib import Path

import plan_saved

#: Bump to drop every saved answer (the file's own layout changed).
VERSION = 1
#: Seconds the oldest answer a record holds may be, counted from its own working out (a record made from older ones keeps their
#: date). fa.PLAN_FULL is the same backstop for a PaperPlan kept in a process.
MAX_AGE = float(os.environ.get("CT_PLAN_VERDICTS_MAX_AGE", "86400"))
#: Share of MAX_AGE over which an edition's answer, worked out afresh, is dated back (by a hash of its name), so the answers of one
#: plan do not all come due on one day: each plan then works out again only the editions whose own answer is MAX_AGE old, about a
#: 24th of the paper an hour, never the whole paper at once (12-18: the plan after the 24 h cliff took 2,946 s, all papers afresh).
STAGGER = 0.75
#: More reasons changed than this: the plan is as good as afresh, and asking each one of every row costs about what a row costs.
MAX_CHANGED = 12
FA = plan_saved.FA
TOOLS = plan_saved.TOOLS
#: The fa definitions a verdict is made of (what code_reach follows from them): the reason of an edition, the scan it takes,
#: the registry's callers, and the fold that makes its row.
ROOTS = ("_edition_reason", "scan_of", "fix_reason", "_planned_known")
#: A data file's name in a definition's syntax tree or a reason's text (tools/data/<name>).
_DATA = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]*\.(?:json|jsonl|tsv|txt|csv)")
_MISS = []
_ID = []
_SHA = {}


def enabled():
    return os.environ.get("CT_PLAN_VERDICTS", "1") not in ("", "0") and plan_saved.enabled()


def why_not():
    """Why the last begin() took no saved answer, in a few words ("" when it took some or was not asked)."""
    return _MISS[0] if _MISS else ""


def _miss(why):
    _MISS[:] = [why]
    return None


def _path(paper_key):
    return plan_saved.dir_() / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', paper_key)}.verdicts.pickle"


# ---------------------------------------------------------------- what the code and the data are

def _reach_facts(module, roots, memo):
    """(a digest of the definitions `roots` reach in `module`, the data file names those definitions name). `memo` keeps each
    definition's own hash and names ({(module, name): (sha1, names)}), so the ~2,000 a reason reaches are hashed once for all,
    and each answer (under "reach"): many reasons take the same few names of a module."""
    import code_reach
    asked, ask = memo.setdefault("reach", {}), (module, frozenset(roots))
    if ask in asked:
        return asked[ask]
    h, names = hashlib.sha256(), set()
    got = code_reach.reach(module, sorted(roots))
    for k in sorted(got):
        facts = memo.get(k)
        if facts is None:
            facts = memo[k] = (hashlib.sha1(got[k].encode()).hexdigest()[:16], frozenset(_DATA.findall(got[k])))
        h.update(f"{k}\n{facts[0]}\n".encode())
        names |= facts[1]
    asked[ask] = h.hexdigest()[:16], frozenset(names)
    return asked[ask]


def _top(tools, module, memo):
    """plan_saved._top_level(tools, module), asked of the store once for all the reasons `memo` serves."""
    tops = memo.setdefault("top", {})
    if module not in tops:
        tops[module] = plan_saved._top_level(tools, module)
    return tops[module]


def _core(tools, memo):
    """{"key", "data"}: a key over what fa's _edition_reason, scan_of, fix_reason and _planned_known reach, fa's own module-level
    statements and the registry's module, and the names of the data files that code names."""
    tools = Path(tools)
    digest, names = _reach_facts(FA, ROOTS, memo)
    h = hashlib.sha256(digest.encode())
    h.update(_top(tools, FA, memo).encode())
    h.update(hashlib.sha1((tools / "fix_reasons.py").read_bytes()).digest())
    return {"key": h.hexdigest()[:16], "data": sorted(names)}


def _reason(tools, stem, memo):
    """{"key", "data"} of the reason tools/reasons/<stem>.py: a key over its bytes, what fa and the modules it takes names of reach
    (plan_saved.reach_identity's, for this reason alone), and the names of the data files it and that code name."""
    tools = Path(tools)
    raw = (tools / "reasons" / f"{stem}.py").read_bytes()
    data = set(_DATA.findall(raw.decode(errors="replace")))
    h = hashlib.sha256(raw)
    try:
        mods = memo.get("mods") or memo.setdefault("mods", {p.stem for p in tools.glob("*.py")})
        fa_names, modules = plan_saved._reason_facts(tools, mods, {stem})
        uses = plan_saved._module_uses(tools, mods, modules, {stem})
        digest, found = _reach_facts(FA, fa_names, memo)
        h.update(digest.encode())
        data |= found
        for m in sorted(modules):
            if uses[m] is None:
                whole = (tools / f"{m}.py").read_bytes()
                h.update(m.encode() + b"\0" + hashlib.sha1(whole).digest())
                data.update(_DATA.findall(whole.decode(errors="replace")))
            else:
                digest, found = _reach_facts(m, uses[m], memo)
                h.update(m.encode() + b"\0reach\0" + digest.encode() + _top(tools, m, memo).encode())
                data |= found
    except Exception:
        # What this reason reaches cannot be told (a star import, a module that does not parse): its key moves
        # with the bytes of fa and its stages (fa_*.py).
        h.update(b"whole\0" + b"".join(hashlib.sha1(p.read_bytes()).digest()
                                       for p in (tools / f"{FA}.py", *sorted(tools.glob("fa_*.py")))))
    return {"key": h.hexdigest()[:16], "data": sorted(data)}


def data_now(names, tools=TOOLS):
    """{data file name: sha1 of its bytes, None when it is not there} for each of `names` (tools/data/<name>); a file is read
    again only when its size or mtime moved."""
    out, root = {}, Path(tools) / "data"
    for name in sorted(names):
        p = root / name
        try:
            st = p.stat()
            k = (str(p), st.st_size, st.st_mtime_ns)
            sha = _SHA.get(k)
            if sha is None:
                if len(_SHA) > 400:
                    _SHA.clear()
                sha = _SHA[k] = hashlib.sha1(p.read_bytes()).hexdigest()
        except OSError:
            sha = None
        out[name] = sha
    return out


def _names(code):
    out = set(code["core_data"])
    for info in code["reasons"].values():
        out.update(info["data"])
    return out


def identity(tools=TOOLS):
    """The code the verdicts are made of ({"core", "core_data", "reasons": {stem: {"key", "data"}}, "texts": {stem: reason text},
    "data0": the data files' sha1 now}), once a process, as it loaded them (edition_queue calls it at its start, so a plan child
    forked from it inherits the answer); None when it cannot be worked out. The keys are kept per tree by code_reach, a reason's
    by its own bytes too (tools/reasons/ is no part of code_reach's tree): a push moves a few, a reach worked out once."""
    if not _ID:
        try:
            import code_facts
            import code_reach
            import fix_reasons
            if Path(tools).resolve() != Path(code_reach.TOOLS).resolve():
                raise ValueError("not code_reach's tree")
            code_facts.seed()
            memo = {}
            core = code_reach._kept(["plan_verdicts.core", VERSION], lambda: _core(tools, memo))
            state = plan_saved.reasons_state(Path(tools))
            stems = list(state)
            reasons = dict(zip(stems, code_facts.kept_many([["plan_verdicts.reason", VERSION, stem, state[stem]] for stem in stems],
                                                           lambda i: _reason(tools, stems[i], memo))))
            got = {"core": core["key"], "core_data": core["data"], "reasons": reasons,
                   "texts": {stem: r.text for stem, r in fix_reasons.registered().items()}}
            got["data0"] = data_now(_names(got), tools)
            _ID.append(got)
            if memo:  # a reach was worked out here: the parsed modules are no use to this process, which only starts units
                code_reach._PARSED.clear()
                code_facts.seed()
        except Exception:
            _ID.append(None)
    return _ID[0]


# ---------------------------------------------------------------- a row's held puzzles, a reason's claim

def held_fp(series, row, held, paths):
    """What the held puzzles of `row`'s numbers (its scan's titles and the numbers its verdicts filed) are: for each, the day
    held and the file's stat. `held` is fa.held_dates(series), `paths` fa's {(series, number): file}."""
    nums = set()
    for p in (row.get("scan") or {}).get("puzzles") or ():
        if isinstance(p, dict) and p.get("number") is not None:
            nums.add(p["number"])
    for v in row.get("verdicts") or ():
        if isinstance(v, dict):
            for k in ("number", "read_as"):
                if v.get(k) is not None:
                    nums.add(v[k])
    out = []
    for n in sorted(nums, key=repr):
        stat = None
        p = paths.get((series, n))
        if p is not None:
            try:
                st = os.stat(p)
                stat = (st.st_mtime_ns, st.st_size)
            except OSError:
                pass
        out.append((n, held.get(n), stat))
    return tuple(out)


def claimed(chosen, cuts, row, reg):
    """Whether any reason of `chosen` (changed since the answers were made) claims `row`: plan_saved.claims' four doors, due(row),
    due(full_row(row)) and rescan(row), a due() whose cutoff the row was read after left unasked (fix_reasons.due does the same).
    True too when it cannot be told."""
    try:
        asked = (row, reg.full_row(row))
        for r in chosen:
            if r.due is not None:
                cut = cuts.get(r.text)
                for a in asked:
                    if cut is not None and reg.read_since(a, cut):
                        continue
                    if r.due(a):
                        return True
            if r.rescan is not None and r.rescan(row):
                return True
    except Exception:
        return True
    return False


class _Real:
    """The registry and its helpers as fa uses them (a test passes its own)."""

    @staticmethod
    def registered():
        import fix_reasons
        return fix_reasons.registered()

    @staticmethod
    def cutoffs():
        import fix_reasons
        return fix_reasons.cutoffs()

    @staticmethod
    def read_since(row, cut):
        import fix_reasons
        return fix_reasons.read_since(row, cut)

    @staticmethod
    def full_row(row):
        import edition_commit
        return edition_commit.full_row(row)


def staggered(rel, now, span=None):
    """The day an answer worked out `now` for edition `rel` is dated: back by a share of `span` (MAX_AGE) fixed by the name, so
    its age cap (MAX_AGE from this day) falls anywhere in the next 1 - STAGGER of MAX_AGE to MAX_AGE, never later than a whole
    MAX_AGE after it was worked out."""
    span = MAX_AGE if span is None else span
    return now - STAGGER * span * (zlib.crc32(rel.encode()) % 1000) / 1000.0


class _Memo:
    """`fn(row)` kept by the very row object while a plan runs (a row of the planner's fold is one object a plan long):
    {id(row): (row, answer)}. A row that is empty is not kept (each ask of a missing row is a new dict)."""

    def __init__(self, fn):
        self.fn = fn
        self.seen = {}

    def __call__(self, row):
        if row:
            hit = self.seen.get(id(row))
            if hit is not None and hit[0] is row:
                return hit[1]
        got = self.fn(row)
        if row:
            self.seen[id(row)] = (row, got)
        return got


# ---------------------------------------------------------------- a paper's session

def load(paper_key):
    return plan_saved.read_record(_path(paper_key), VERSION)


def _write(paper_key, rec):
    try:
        d = plan_saved.dir_()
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


class Session:
    """One paper's plan with saved verdicts: begin() makes it (seeding fa's PaperPlan and putting the memos in), finish() takes the
    memos off and keeps what the plan worked out."""

    def __init__(self, fa, paper, cache, reread, ledger, stamp, code, data, known, fps, reg, now):
        self.fa, self.paper, self.cache, self.reread, self.ledger = fa, paper, cache, reread, ledger
        self.stamp, self.code, self.data, self.known, self.fps, self.reg, self.now = stamp, code, data, known, fps, reg, now
        self.born = now
        self.seeded = self.offered = 0
        self.note = ""
        self.fix = self.rescans = None
        self.births = {}  # edition: the day its answers (seeded ones keep theirs) were worked out
        self._undo = []

    # -- what a saved record still stands for
    def seed(self, rec):
        """Fill fa's PaperPlan and the memos from `rec` (the saved record), for each edition whose answers stand; the note says
        how many. False (why_not() says why) when none can be taken."""
        if rec is None:
            return bool(_miss("none saved"))
        if tuple(rec["req"]) != (str(self.cache), self.paper.key, self.reread):
            return bool(_miss("another request"))
        age = self.now - rec["born"]
        births = rec.get("births") or {}
        if not age >= 0:
            return bool(_miss(f"worked out {age / 3600:.1f} h ago"))
        if not any(self.now - b < MAX_AGE for b in [rec["born"], *births.values()]):
            return bool(_miss(f"worked out {age / 3600:.1f} h ago"))
        code, data = self.code, self.data
        if rec["core"] != code["core"] or any(rec["data"].get(n) != data.get(n) for n in code["core_data"]):
            return bool(_miss("the code or data the verdicts are made of moved"))
        old_texts, new_texts = rec["texts"], code["texts"]
        changed, dead = set(), set()
        for stem, info in code["reasons"].items():
            old = rec["reasons"].get(stem)
            if old is None or old["key"] != info["key"] or any(rec["data"].get(n) != data.get(n) for n in info["data"]):
                changed.add(stem)
                dead.update((old_texts.get(stem), new_texts.get(stem)))
        for stem in rec["reasons"]:
            if stem not in code["reasons"]:
                dead.add(old_texts.get(stem))
        removed = [stem for stem in rec["reasons"] if stem not in code["reasons"]]
        dead.discard(None)
        if len(changed) > MAX_CHANGED:
            return bool(_miss(f"{len(changed)} reasons changed"))
        chosen, cuts = [], {}
        if changed:
            registered = self.reg.registered()
            if any(s not in registered for s in changed):
                return bool(_miss("a changed reason is not loaded"))
            chosen = [registered[s] for s in sorted(changed)]
            cuts = self.reg.cutoffs()
        moved = plan_saved._appended(rec)
        if moved is None:
            return bool(_miss("ledger is not the saved file grown"))
        known, fps, saved_fps = self.known, self.fps, rec["fps"]
        verdict = {}

        def stands(rel):
            """Whether the answers of edition `rel` are the answers its row would be given now."""
            ok = verdict.get(rel)
            if ok is None:
                row = known.get(rel)
                ok = verdict[rel] = (bool(row) and 0 <= self.now - births.get(rel, rec["born"]) < MAX_AGE and rel not in moved and rel in saved_fps and saved_fps[rel] == fps.get(rel)
                                     and not (chosen and claimed(chosen, cuts, row, self.reg)))
            return ok
        st = self.fa.paper_plan(self.cache, self.paper, self.ledger, self.reread, None)
        taken = 0
        self.births = {}
        for rel, (key, why) in rec["memo"].items():
            if why not in dead and stands(rel):
                st.reasons[rel] = (known[rel], key, why)
                self.births[rel] = births.get(rel, rec["born"])
                taken += 1
        kept = 0
        for rel, why in rec["fixes"].items():
            if why not in dead and stands(rel):
                self.fix.seen[id(known[rel])] = (known[rel], why)
                self.births.setdefault(rel, births.get(rel, rec["born"]))
                kept += 1
        for rel, got in rec["rescans"].items():
            # A rescan that held may have been a reason since edited or removed: only a "no" (which no removal turns into a "yes",
            # and an edit is asked in `claimed`) or a registry that is all as it was stands.
            if (not got or not (changed or removed)) and stands(rel):
                self.rescans.seen[id(known[rel])] = (known[rel], got)
                self.births.setdefault(rel, births.get(rel, rec["born"]))
                kept += 1
        self.seeded, self.offered = taken, len(rec["memo"])
        self.note = (f"{self.paper.key}: verdicts of {taken} of {len(rec['memo'])} saved editions taken "
                     f"(worked out {age / 60:.0f} min ago; {len(changed)} reasons changed, {len(moved)} editions' rows appended since)")
        return True

    # -- the memos in fa
    def install(self):
        fa = self.fa
        fr = fa.fix_reasons
        self.fix = _Memo(fa.fix_reason)
        self.rescans = _Memo(fr.rescans)
        self._undo = [(fa, "fix_reason", fa.fix_reason), (fr, "rescans", fr.rescans)]
        fa.fix_reason, fr.rescans = self.fix, self.rescans

    def uninstall(self):
        for obj, name, fn in reversed(self._undo):
            setattr(obj, name, fn)
        self._undo = []

    def finish(self, out=None, now=None):
        """Take the memos off and keep what this plan worked out (the answers it was given and the rest, for the rows that are the
        ledger's rows still). True when a file was written."""
        self.uninstall()
        fa, known = self.fa, self.known
        st = getattr(fa, "_PAPER_PLANS", {}).get((str(self.cache), self.paper.key, str(self.ledger)))
        stamp0 = self.stamp[0] if self.stamp else None
        if st is None or not stamp0:
            return False
        memo = {}
        for rel, hit in list(st.reasons.items()):
            row = hit[0]
            if row and known.get(rel) is row:
                memo[rel] = (hit[1], hit[2])
        fixes, rescans = {}, {}
        for rel, row in known.items():
            if not row:
                continue
            hit = self.fix.seen.get(id(row))
            if hit is not None and hit[0] is row:
                fixes[rel] = hit[1]
            hit = self.rescans.seen.get(id(row))
            if hit is not None and hit[0] is row:
                rescans[rel] = hit[1]
        size = stamp0[1]
        births = {rel: self.births.get(rel) or staggered(rel, self.now) for rel in {*memo, *fixes, *rescans}}
        rec = {"v": VERSION, "req": (str(self.cache), self.paper.key, self.reread), "core": self.code["core"],
               "reasons": self.code["reasons"], "texts": self.code["texts"], "data": self.data,
               "ledger": str(self.ledger), "size": size, "tail": plan_saved._tail(self.ledger, size), "stamp": (stamp0,),
               "at": time.time() if now is None else now, "born": self.born, "births": births, "memo": memo, "fixes": fixes, "rescans": rescans,
               "fps": {rel: self.fps[rel] for rel in {*memo, *fixes, *rescans} if rel in self.fps}}
        return _write(self.paper.key, rec)


def begin(fa, paper, cache, reread, ledger, stamp, out=None, now=None, reg=None, code=None, tools=TOOLS):
    """The Session for planning `paper` (fa's module, its Paper) in a child that exits with the plan, or None (why_not()): the
    memos are in, the PaperPlan seeded with every edition's answers that stand. `stamp` is fa.plan_stamp as the plan child took
    it first; `ledger` the paper's ledger. The caller runs fa.plan, then finish()."""
    _MISS[:] = []
    if not enabled():
        return _miss("CT_PLAN_VERDICTS=0")
    if not stamp or not stamp[0]:
        return _miss("no stamp")
    code = code or identity(tools)
    if not code:
        return _miss("code identity not worked out")
    data = data_now(_names(code), tools)
    if data != code["data0"]:
        return _miss("a data file moved since this process started")
    reg = reg or _Real
    now = time.time() if now is None else now
    series = fa.filing_series(paper)
    held = fa.held_dates(series)  # lists the series: fa._HELD_PATH is filled from it
    known = fa._planned_known(ledger)
    paths = getattr(fa, "_HELD_PATH", {})
    fps = {rel: held_fp(series, row, held, paths) for rel, row in known.items() if row}
    sess = Session(fa, paper, cache, reread, ledger, stamp, code, data, known, fps, reg, now)
    sess.install()
    try:
        sess.seed(load(paper.key))
    except Exception as e:
        _miss(f"{type(e).__name__} reading the saved verdicts")
        sess.seeded = 0
    if out is not None:
        if sess.note:
            out.append(sess.note)
        elif why_not() not in ("", "none saved"):
            out.append(f"{paper.key}: saved verdicts not taken ({why_not()}); worked out afresh")
    return sess
