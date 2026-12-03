"""Faster answers for what a plan pass asks of the media mount over and over, the same answers as fa's own.

Profile of one fa.plan of galesundaytelegraph (12-03, 140 s, 1,392 reads): 44% was the registered reason HANG_BLANK's
due(row) asking fa.hang_alts, which globs CROPS/rapid/ (a directory of ~100k files on the media mount) and parses each
cached window's JSON again, once per blank verdict and again per window edge (fa.ft_hang_edge); 12% was suntel_title_of
reading the same page's pages.json and whole-page reads for both of SUNTEL_TITLE's due() and rescan() of one row.

Rebound here for the length of a plan (scope), not edited in fa: hang_alts and ft_hang_edge are reached from the
read-time code, and a change to a function scan() reaches moves every scan key. The stand-ins return what fa's return:
the rapid/ listing comes from fa._crop_index("rapid") (listed once, fa._CROP_TTL["rapid"] seconds, as crop_headings'),
each cached window file is parsed once a scope, and suntel_title_of is asked once a row. Anything that does not look as
the originals expect (an edition name that is no date, a glob character in a name) goes to the original.
CT_PLAN_FAST=0 leaves fa's own functions in place."""
import contextlib
import json
import os
from pathlib import Path


_ACTIVE = []  # the scope open now (a plan thread's: one at a time)


def enabled():
    return os.environ.get("CT_PLAN_FAST", "1") not in ("", "0")


def _plain(*parts):
    return not any(c in str(p) for p in parts for c in "*?[]")


class Fast:
    """The stand-ins for one module `fa`, with the memos of one scope."""

    def __init__(self, fa):
        self.fa = fa
        self.orig = {name: getattr(fa, name) for name in ("hang_alts", "ft_hang_edge", "suntel_title_of") if hasattr(fa, name)}
        self.held = {}  # (edition name, number): [(file name, parsed JSON)] of its rapid/ windows
        self.titled = {}  # rel: suntel_title_of(rel)

    def windows(self, name, n):
        """[(file name, parsed window or None)] of the files glob would give for CROPS/rapid/<name>_<n>.*.json (sorted by
        name, as glob's full paths sort), less the .third.json and .times ones both callers skip; None when this cannot be
        told from the listing (fall back)."""
        if len(name) != 10 or not _plain(name, n):
            return None
        key = (name, n)
        got = self.held.get(key)
        if got is None:
            stem = f"{name}_{n}."
            names = sorted(f for f in self.fa._crop_index("rapid").get(name, ())
                           if f.startswith(stem) and f.endswith(".json") and len(f) >= len(stem) + 5)
            got = []
            for f in names:
                if f.endswith(".third.json") or ".times" in os.path.join(os.fspath(self.fa.CROPS), "rapid", f):
                    continue
                try:
                    got.append((f, json.loads((Path(os.fspath(self.fa.CROPS)) / "rapid" / f).read_text())))
                except (OSError, ValueError):
                    got.append((f, None))
            self.held[key] = got
        return got

    def ft_hang_edge(self, d, hit, x0):
        got = self.windows(d.name, hit.get("number"))
        if got is None:
            return self.orig["ft_hang_edge"](d, hit, x0)
        for _, held in got:
            if held is None:
                continue
            for win in [held] + list(held.get("more") or ()):
                try:
                    if abs(win["box"][0] - x0) > 60:
                        continue
                    hang = self.fa.ft_hang([tuple(w) for w in win["words"]])
                except (KeyError, IndexError, TypeError):
                    continue
                if hang:
                    return max(0, int(x0 - hang))
        return None

    def hang_alts(self, d, hit):
        got = self.windows(d.name, hit.get("number"))
        if got is None:
            return self.orig["hang_alts"](d, hit)
        edges = set()
        for _, held in got:
            if held is None:
                continue
            try:
                edges.update(int(w["box"][0]) for w in [held] + list(held.get("more") or ()))
            except (KeyError, IndexError, TypeError, AttributeError, ValueError):
                continue
        out = []
        for x in sorted(edges):
            wider = self.ft_hang_edge(d, hit, x)
            if wider is not None and ("lead", wider) not in out:
                out.append(("lead", wider))
        return out

    def suntel_title_of(self, rel):
        if rel not in self.titled:
            self.titled[rel] = self.orig["suntel_title_of"](rel)
        return self.titled[rel]


@contextlib.contextmanager
def scope(fa):
    """Within it, `fa`'s hang_alts, ft_hang_edge and suntel_title_of are the stand-ins; the originals come back (and the
    memos go) at its end, whatever happens. Nested, or switched off, it changes nothing."""
    if not enabled() or _ACTIVE or not {"hang_alts", "ft_hang_edge", "suntel_title_of"} <= set(dir(fa)):
        yield None
        return
    fast = Fast(fa)
    for name in fast.orig:
        setattr(fa, name, getattr(fast, name))
    _ACTIVE.append(fast)
    try:
        yield fast
    finally:
        for name, fn in fast.orig.items():
            setattr(fa, name, fn)
        _ACTIVE.clear()
