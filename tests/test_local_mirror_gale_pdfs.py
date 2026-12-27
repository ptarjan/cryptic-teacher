"""On a partial PC copy a one-page Gale PDF's unit runs once the copier marked it ready or its page is here; everything else of "Gale crosswords"
still waits, and TLS/Fetched may be listed only once the copier says every name is there."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import local_mirror as lm

base = Path(tempfile.mkdtemp())
root, tls = base / "setter", base / "Gale crosswords" / "TLS" / "Fetched"
(root / ".mirror").mkdir(parents=True)
tls.mkdir(parents=True)
ready = root / ".mirror" / "ready.txt"
ready.write_text("mephisto:GALE_FP1.pdf\ntls:GALE_EX1.pdf\n")
os.environ.update(CT_LOCAL_MIRROR=str(ready), CT_DOWNLOADS=str(root))


def unit(rel, paper="listener", kind="read"):
    return {"kind": kind, "paper": paper, "rel": rel, "needs": []}


def missed(f, *a):
    try:
        f(*a)
    except lm.NotCopied as e:
        return e.args
    return None


units = [unit(r) for r in ("mephisto:GALE_FP1.pdf", "mephisto:GALE_FP2.pdf", "tls:GALE_EX1.pdf", "GM2500195201.pdf", "rejoin:9")]
units += [unit("tls:GALE_EX1.pdf", "trove"), unit("tls:GALE_EX1.pdf", kind="fetch")]
assert lm.ready_only(units) == [units[0], units[2]]
# A Nation edition runs once copied, like any paper's.
nation = unit("mephisto:GALE_FP1.pdf", "nationmag")
assert lm.ready_only([nation]) == [nation]

# a page copied after the copier's own pass is never marked: its being here is enough
jumbo = base / "Gale crosswords" / "TimesJumbo" / "Fetched"
jumbo.mkdir(parents=True)
late = unit("jumbo:GALE_J1.pdf")
assert lm.waits(late)
(jumbo / "GALE_J1.pdf").write_bytes(b"%PDF-1")
assert not lm.waits(late)
(jumbo / "GALE_J2.pdf").write_bytes(b"")
(jumbo / "GALE_J3.pdf").symlink_to(base / "Gale crosswords" / ".awaited.not-copied")
assert lm.waits(unit("jumbo:GALE_J2.pdf")) and lm.waits(unit("jumbo:GALE_J3.pdf"))
assert lm.waits(unit("GALE_J1.pdf")) and lm.waits(unit("jumbo:GALE_J1.pdf", "trove"))

(tls / "GALE_EX1.pdf").write_bytes(b"%PDF-1")
(base / "Gale crosswords" / ".not-copied").touch(mode=0)
(tls / "GALE_EX2.pdf").symlink_to(base / "Gale crosswords" / ".not-copied")
undo = lm.guard()
try:
    assert (tls / "GALE_EX1.pdf").read_bytes() == b"%PDF-1"
    assert missed((tls / "GALE_EX2.pdf").read_bytes) == ("!gale-crosswords/TLS/Fetched/GALE_EX2.pdf", "read")
    docs = base / "Gale crosswords" / "Mephisto" / "docs.json"
    assert missed(docs.read_text) == ("!gale-crosswords/Mephisto/docs.json", "read")
    listed = "!gale-crosswords/TLS/Fetched"
    assert missed(os.listdir, tls) == (listed, "list")
    lm.want(units[0], listed, "list")
    assert lm.waits(units[0]) and not lm.waits(units[2])
    with open(f"{ready}.got", "a") as f:
        f.write('{"need": "%s", "state": "listed"}\n' % listed)
    lm.refresh(force=True)
    assert not lm.waits(units[0])
    assert sorted(p.name for p in tls.iterdir() if p.is_file()) == ["GALE_EX1.pdf", "GALE_EX2.pdf"]
    assert missed(os.listdir, tls.parent) == ("!gale-crosswords/TLS", "list")
finally:
    undo()
lm.want(units[2], "!hold-x")
assert lm.waits(units[2])
print("ok")
