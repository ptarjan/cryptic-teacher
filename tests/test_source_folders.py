#!/usr/bin/env python3
# Does a series whose folder the queue's local copy does not hold get a line (tools/source_folders.py)?
#
#     python3 tests/test_source_folders.py
#
# 12-26: the copy had 2 of the Listener's page PDFs, its pages waited, and nothing said so.
import json
import os
import re
import tempfile
import types
from pathlib import Path

import _path  # puts tools/ on sys.path
# downloads and media_manifest read both when they are imported
os.environ["CT_DOWNLOADS"] = os.path.join(tempfile.mkdtemp(), "data")
os.environ["CT_MANIFEST"] = os.path.join(os.path.dirname(os.environ["CT_DOWNLOADS"]), "manifest")
import source_folders as sf

tmp = Path(os.environ["CT_DOWNLOADS"]).parent
(tmp / "manifest").mkdir()


def manifest(name, rows):
    (tmp / "manifest" / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))


listed = lambda: 4
folder = tmp / "Gale crosswords" / "Listener"
pdf = ("", ".pdf")

# a missing folder names the series and the count
got = sf.folder_line("Listener pages", (folder, folder / "Fetched"), pdf, listed)
assert got.startswith("Listener pages: the folder ") and "not in the local copy; 4 files are listed" in got, got
# one nothing lists still says it is missing, and says nothing once it is there
assert "how many files it should hold is not known" in sf.folder_line("TLS back issues", (tmp / "none",), pdf, None)
assert sf.folder_line("TLS back issues", (tmp,), pdf, None) is None

# far fewer: a placeholder (mode 0) and a link to the copier's "not copied" file do not count
(folder / "Fetched").mkdir(parents=True)
(folder / "a.pdf").write_bytes(b"%PDF")
(folder / "Fetched" / "b.pdf").write_bytes(b"")
(folder / "Fetched" / "b.pdf").chmod(0)
(folder / "Fetched" / "c.pdf").symlink_to(tmp / ".not-copied")
(folder / "Fetched" / "notes.json").write_text("{}")
got = sf.folder_line("Listener pages", (folder, folder / "Fetched"), pdf, listed)
assert "holds 1 of the 4 files listed" in got, got
(folder / "Fetched" / "d.pdf").write_bytes(b"%PDF")
assert sf.folder_line("Listener pages", (folder, folder / "Fetched"), pdf, listed) is None

# archive editions, by the paper whose items they are
manifest("archiveorg-editions", [{"edition": f"Times1970/1970-01-0{n}"} for n in range(1, 5)])
manifest("gale-editions", [{"edition": "Telegraph1970/1970-01-01"}])
(tmp / "data" / "archive_org_editions" / "Times1970" / "1970-01-01").mkdir(parents=True)
(tmp / "data" / "archive_org_editions" / "Telegraph1970" / "1970-01-01").mkdir(parents=True)
paper = lambda name: types.SimpleNamespace(item=re.compile(name), also=())
papers = {"times": paper("Times"), "telegraph": paper("Telegraph")}
got = sf.edition_lines(papers)
assert len(got) == 1 and got[0].startswith("times editions: the local copy holds 1 of the 4 "), got

# one series that cannot be checked does not stop the others
manifest("trove-inputs", [{"article": str(n)} for n in range(3)])


def broken():
    raise RuntimeError("boom")


sf.page_series = lambda: [("Broken pages", (tmp,), pdf, broken), ("Listener pages", (tmp / "gone",), pdf, listed)]
found = sf.lines(papers)
assert [line.split(":")[0] for line in found] == ["Broken pages", "Listener pages", "Trove articles", "times editions"], found
assert "could not be checked (RuntimeError: boom)" in found[0], found

# the queue's notes are made once an EVERY, and the status command reads them back
state = tmp / "state.json"
first = sf.notes(papers, now=100.0, state=state)
assert first and all(n.startswith("source short: ") for n in first), first
assert sf.notes(papers, now=101.0, state=state) == []
assert sf.notes(papers, now=101.0 + sf.EVERY, state=state) == first
assert [line.split(": ", 1)[1] for line in sf.saved(state)] == found
assert sf.saved(tmp / "absent.json") == []

print("ok: a series short in the local copy is named, with counts")
