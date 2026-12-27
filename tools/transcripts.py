"""The CLI's session transcripts, read one way: which files there are, their records, their turns.

    files(root, since)     # every transcript under `root` written at or after epoch `since`
    records(path)          # each record of one, in order; a line that does not parse is passed over
    turns(path)            # its API turns by message id: Turns, a dict of Turn
    Tail(ino, off).records(path)   # only what was appended since the last read

The CLI writes one JSONL line per CONTENT BLOCK and stamps every one of a turn's lines with the whole turn's
usage: counting lines bills a turn once per block, and a line with only the text of a turn that also called a
tool looks like a turn that called nothing. So a turn is told by the API's own message id (turn_id).

What tokens cost is tools/token_prices.py's to say.
"""
import json
import os
from pathlib import Path

#: Directories under a project that hold no transcripts: a session's tool outputs, thousands of files each. A
#: `glob("**/*.jsonl")` walked them all every call (~110 MB of directory reads a minute, the page cache dropped under it).
NO_TRANSCRIPTS = frozenset({"tool-results", "memory", "node_modules", ".git"})


def files(root, since=None, project=None):
    """The transcripts under the projects directory `root`, those last written before epoch `since` left out: every
    one, subagents' included, or with `project` (a glob) the sessions' own of the projects it matches."""
    for path in Path(root).glob(f"{project}/*.jsonl") if project else _walk(root):
        try:
            if since is None or path.stat().st_mtime >= since:
                yield path
        except OSError:   # gone since it was listed
            continue


def _walk(root):
    stack = [str(root)]
    while stack:
        try:
            with os.scandir(stack.pop()) as it:
                entries = list(it)
        except OSError:
            continue
        for e in entries:
            try:
                if e.is_dir(follow_symlinks=False):
                    if e.name not in NO_TRANSCRIPTS:
                        stack.append(e.path)
                elif e.name.endswith(".jsonl"):
                    yield Path(e.path)
            except OSError:
                continue


def _record(raw):
    """The record on line `raw`, None when it holds none."""
    try:
        rec = json.loads(raw.decode("utf-8", errors="replace"))
    except ValueError:
        return None
    return rec if isinstance(rec, dict) else None


def records(path):
    """Each record of the transcript at `path`, in order. An unreadable file raises OSError here, not at the first record."""
    return Tail().records(path)


class Tail:
    """How far a file that only grows has been read: its inode and the byte offset."""

    def __init__(self, ino=None, off=0):
        self.ino, self.off = ino, off

    def moved(self, st):
        """Whether `st` is no longer the file read so far but another one under its name (tools/transcript_prune.py
        rewrites a finished session's), or a shorter one: the offset then means nothing in it."""
        return self.ino != st.st_ino or st.st_size < self.off

    def records(self, path, wanted=None):
        """The records from the offset on, which goes past each as it is given out, so a caller may stop at any. A last
        line with no newline yet is taken when it is whole, and else left for the next read. With `wanted`, a line
        (bytes) it says no to is passed over unparsed."""
        return self._read(open(path, "rb"), wanted)

    def _read(self, fh, wanted):
        with fh:
            fh.seek(self.off)
            for raw in fh:
                rec = _record(raw) if wanted is None or wanted(raw) else None
                if rec is None and not raw.endswith(b"\n"):
                    return
                self.off += len(raw)
                if rec is not None:
                    yield rec


def message(rec):
    return rec.get("message") or {}


def turn_id(rec):
    """The id of the API turn an assistant record is a line of."""
    return message(rec).get("id") or rec.get("uuid")


def blocks(rec, kind):
    """The content blocks of `rec` that are of type `kind` ("tool_use", "tool_result", "text")."""
    content = message(rec).get("content")
    return [b for b in content if isinstance(b, dict) and b.get("type") == kind] if isinstance(content, list) else []


class Turn:
    """One API turn: the lines the CLI wrote of it, and what came back for its tool calls."""

    def __init__(self, tid):
        self.id, self.lines, self.results = tid, [], []   # results: tool_result blocks

    @property
    def model(self):
        return next((message(r)["model"] for r in reversed(self.lines) if message(r).get("model")), None)

    @property
    def usage(self):
        """The turn's token counts, off its first line."""
        return message(self.lines[0]).get("usage") or {}

    @property
    def stop(self):
        return message(self.lines[0]).get("stop_reason")

    @property
    def tools(self):
        """[(name, input)] of its tool calls."""
        return [(b.get("name") or "?", b.get("input") or {}) for r in self.lines for b in blocks(r, "tool_use")]

    @property
    def text(self):
        """The last text it wrote, "" for none."""
        said = [t for r in self.lines for b in blocks(r, "text") if (t := b.get("text", "").strip())]
        return said[-1] if said else ""

    @property
    def times(self):
        """The timestamps of its lines."""
        return [r["timestamp"] for r in self.lines if r.get("timestamp")]


class Turns(dict):
    """{message id: Turn} of one session in order, with its `started` and `ended` timestamps and the content of its
    first user message, `opening` (None without one)."""

    def __init__(self, recs):
        super().__init__()
        self.started = self.ended = self.opening = None
        calls, opened = {}, False
        for rec in recs:
            if rec.get("timestamp"):
                self.started, self.ended = self.started or rec["timestamp"], rec["timestamp"]
            if rec.get("type") == "user":
                if not opened:
                    self.opening, opened = message(rec).get("content"), True
                for b in blocks(rec, "tool_result"):
                    if b.get("tool_use_id") in calls:
                        calls[b["tool_use_id"]].results.append(b)
            elif rec.get("type") == "assistant":
                tid = turn_id(rec)
                turn = self.get(tid)
                if turn is None:
                    turn = self[tid] = Turn(tid)
                turn.lines.append(rec)
                calls.update((b.get("id"), turn) for b in blocks(rec, "tool_use"))


def turns(path):
    """The Turns of the transcript at `path`; OSError when it cannot be read."""
    return Turns(records(path))
