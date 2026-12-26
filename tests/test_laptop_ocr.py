#!/usr/bin/env python3
# The laptop's reads (tools/laptop_ocr.py, tools/laptop_hold.py): does a held page stay unstarted here until its expiry
# (and come back after it, the file read again when it changes); is a request or result file taken only whole; does the
# runner skip a finished page, remove a half-written result, leave a page unfinished with nothing saved when the model
# stops answering or memory is short, and print its finished line; does the collector refuse a result that is not the
# one packed or not whole, skip a page whose ledger row moved here since, file the rest once and release its hold; and
# does the list keep to never-read pages with a source, not running here, ordinary in memory, in plan order; and does a
# scan's late titlers' reading (late_there) send back only what it read, the laptop's answer reach fa.scan_unit with the
# grid-first switch off and the answering put back, and a result made before late_there still collect?
#
#     python3 tests/test_laptop_ocr.py
#
# No ssh, no OCR, no model: temp dirs and stand-ins only.
import atexit
import contextlib
import io
import json
import os
import shutil
import sys
import tarfile
import tempfile
import types
from pathlib import Path

os.environ.update(CT_LOCAL_CONFIG="/nonexistent", CT_DESKTOP_USER="tester", CT_VLM_PORT="8000",
                  CT_DESKTOP_ADDRESSES="192.0.2.198 100.64.0.15", CT_DESKTOP_HOME="C:\\Users\\tester\\ocrw")
REPO = Path(__file__).resolve().parent.parent
os.chdir(REPO / "tools")
import _path  # puts tools/ on sys.path
tmp = Path(tempfile.mkdtemp())
atexit.register(shutil.rmtree, tmp, ignore_errors=True)
import laptop_hold
import laptop_ocr as lo
from _check import want_got_expected as check, fails


# ---- the hold file
hold = tmp / "hold.json"
unit = {"kind": "read", "paper": "telegraph", "rel": "GaleTelegraph1942UKEnglish/1942-11-12"}
other = {**unit, "rel": "GaleTelegraph1942UKEnglish/1942-11-13"}
check("no file: nothing held", False, laptop_hold.held(unit, now=1000, p=hold))
laptop_hold.write({laptop_hold.key(unit): 2000.0, "read|telegraph|old": 500.0}, hold, now=1000)
check("a listed unit is held before its expiry", True, laptop_hold.held(unit, now=1500, p=hold))
check("a unit not listed is not held", False, laptop_hold.held(other, now=1500, p=hold))
check("after its expiry the page returns", False, laptop_hold.held(unit, now=2500, p=hold))
check("write leaves out the expired", {laptop_hold.key(unit)}, set(json.loads(hold.read_text())))
hold.write_text(json.dumps({laptop_hold.key(unit): 9000.0}))
os.utime(hold, ns=(10**18, 10**18))
check("the file is read again when it changes", True, laptop_hold.held(unit, now=8000, p=hold))
hold.write_text("{not json")
os.utime(hold, ns=(2 * 10**18, 2 * 10**18))
check("a torn file holds nothing", False, laptop_hold.held(unit, now=1500, p=hold))
laptop_hold.write({}, hold, now=0)
laptop_hold.add([laptop_hold.key(unit)], 1, hold, now=1000)
laptop_hold.add([laptop_hold.key(unit)], 0.1, hold, now=1000)
check("add never cuts a hold short", 1000 + 3600, laptop_hold.load(hold)[laptop_hold.key(unit)])
laptop_hold.release([laptop_hold.key(unit)], hold, now=1000)
check("release drops it", {}, laptop_hold.load(hold))


def walked(units, held):
    """(the first unit the queue's walk weighs for a start, how many it marks tried) with `held` on the laptop's list: the walk of
    edition_queue's own loop, ended at the first unit it weighs."""
    import edition_queue as eq

    class Weighed(Exception):
        pass

    class Walk(eq._Dispatch):
        def __init__(self):
            keys = [eq.key_of(u) for u in units]
            self.queue, self.qkeys, self.qslots, self.fill = units, keys, ["read"] * len(units), []
            self.last_of, self.free, self.pools, self.tried = {"read": len(units)}, {"read": 1}, {"read": 1}, set()
            self.may_start, self.skip_walk, self.overruns = (lambda: True), False, {}
            self.media = types.SimpleNamespace(held=lambda: False)

        def hint_picks(self):
            return []

        def trial_pass(self, u):
            raise Weighed(u["rel"])
    walk, real = Walk(), laptop_hold.held
    laptop_hold.held = lambda u, *a, **k: u in held
    try:
        walk.walk()
        return None, len(walk.tried)
    except Weighed as got:
        return got.args[0], len(walk.tried)
    finally:
        laptop_hold.held = real


check("the queue's walk asks the hold before it starts a unit: a held one is passed over, and not asked again this pass",
      [(unit["rel"], 0), (other["rel"], 1), (None, 2)],
      [walked([unit, other], held) for held in ([], [unit], [unit, other])])

# ---- request and result files
data = lo.dump({"key": "k"}, b"payload")
f = tmp / "k.req"
f.write_bytes(data)
check("a whole file loads", ({"key": "k", "bytes": 7, "sha1": lo.hashlib.sha1(b"payload").hexdigest()}, b"payload"), lo.load(f))
f.write_bytes(data[:-3])
try:
    lo.load(f)
    got = "loaded"
except ValueError:
    got = "refused"
check("a file cut short is refused", "refused", got)
f.write_bytes(data[:-1] + b"X")
try:
    lo.load(f)
    got = "loaded"
except ValueError:
    got = "refused"
check("a file with a changed byte is refused", "refused", got)

buf = io.BytesIO()
with tarfile.open(fileobj=buf, mode="w") as t:
    for name, body in (("ed/Item/2000-01-01/pages.json", b"{}"), ("ed/Item/2000-01-01/leaf_0003.jpg", b"JPEGDATA")):
        m = tarfile.TarInfo(name)
        m.size = len(body)
        t.addfile(m, io.BytesIO(body))
small, images = lo.strip_images(buf.getvalue())
check("images are left out of the request", [{"arc": "ed/Item/2000-01-01/leaf_0003.jpg", "size": 8}], images)
with tarfile.open(fileobj=io.BytesIO(small)) as t:
    check("the rest stays", ["ed/Item/2000-01-01/pages.json"], t.getnames())
cache = tmp / "editions"
(cache / "Item" / "2000-01-01").mkdir(parents=True)
(cache / "Item" / "2000-01-01" / "leaf_0003.jpg").write_bytes(b"JPEGDATA")
with tarfile.open(fileobj=io.BytesIO(lo.restore_images(small, images, cache))) as t:
    check("the laptop adds them back from the share", {"ed/Item/2000-01-01/pages.json": b"{}", "ed/Item/2000-01-01/leaf_0003.jpg": b"JPEGDATA"},
          {m.name: t.extractfile(m).read() for m in t.getmembers()})
(cache / "Item" / "2000-01-01" / "leaf_0003.jpg").write_bytes(b"JPEG")
try:
    lo.restore_images(small, images, cache)
    got = "restored"
except FileNotFoundError:
    got = "refused"
check("an image of another size is refused", "refused", got)

# ---- the runner
out, inp = tmp / "out", tmp / "in"
out.mkdir()
inp.mkdir()
names = ["read_A.req", "read_B.req", "read_C.req", "read_D.req"]
(inp / "list.txt").write_text("\n".join(names) + "\n")
(out / "read_A.result").write_text("done earlier")
(out / "read_B.result.part").write_text("half")
calls = []


def fake_run(argv, **kw):
    key = Path(argv[argv.index("--req") + 1]).stem
    calls.append(key)
    if key == "read_B":
        (out / "read_B.result").write_text("ok")
        return types.SimpleNamespace(returncode=0)
    if key == "read_C":
        return types.SimpleNamespace(returncode=lo.EXIT_DEFER)
    return types.SimpleNamespace(returncode=1)


args = types.SimpleNamespace(list=str(inp / "list.txt"), indir=str(inp), out=str(out), share_root=tmp, vlm_url="http://x", tess="/t",
                             jobs=1, threads=2, min_free_mb=3072, ask_gap=1, attempts=2, retry_wait=0, max_wait=0)
lo.subprocess = types.SimpleNamespace(run=fake_run)
lo.gate = lambda a, say, *_: True
lo.gate = lambda a, say, vlm=True: True
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    rc = lo.cmd_run(args)
text = buf.getvalue()
check("a finished page is not read again", False, "read_A" in calls)
check("a half-written result is removed", False, (out / "read_B.result.part").exists())
check("the model stopping leaves the page unfinished and is retried", 2, calls.count("read_C"))
check("an unfinished page saves nothing", False, (out / "read_C.result").exists())
check("a failed page is not retried", 1, calls.count("read_D"))
check("the finished line says what happened", f"{lo.FINISHED}: 1 done, 1 already done, 1 unfinished, 1 failed", text.strip().splitlines()[-1])
check("it exits non-zero when a page failed", 1, rc)

lo.gate = lambda a, say, *_: False
lo.gate = lambda a, say, vlm=True: False
calls.clear()
(inp / "list.txt").write_text("read_E.req\n")
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    lo.cmd_run(args)
check("no memory or no model: the page is not started", [], calls)
check("... and is named unfinished", True, "unfinished: read_E" in buf.getvalue())

import importlib
importlib.reload(lo)
lo.available_mb = lambda: 1000
lo.health_ok = lambda url, timeout=5: True
g = types.SimpleNamespace(vlm_url="u", min_free_mb=3072, max_wait=0)
check("gate: under 3 GB free waits (gives up past max-wait)", False, lo.gate(g, lambda s: None))
lo.available_mb = lambda: 5000
lo.health_ok = lambda url, timeout=5: False
check("gate: the model not answering waits", False, lo.gate(g, lambda s: None))
lo.health_ok = lambda url, timeout=5: True
check("gate: memory and model: go", True, lo.gate(g, lambda s: None))

# ---- the collector
expect = {"versions": {"tesseract": "5"}, "readKey": "rk"}
pending = {"key": "read_X", "kind": "read", "paper": "telegraph", "rel": "Item/1950-01-01", "expect": expect}
header = {"key": "read_X", "kind": "read", "expect": expect, "made": {"versions": {"tesseract": "5"}, "readKey": "rk"},
          "cropsBytes": 3, "vlmBytes": 2}
check("a result as packed is taken", None, lo.check_result(header, b"abcde", pending, "read_X.result"))
check("another file name is refused", True, bool(lo.check_result(header, b"abcde", pending, "read_Y.result")))
check("parts that do not add up are refused", True, bool(lo.check_result(header, b"abc", pending, "read_X.result")))
check("another request is refused", True, bool(lo.check_result({**header, "expect": {**expect, "readKey": "z"}}, b"abcde", pending, "read_X.result")))
check("other reading code is refused", True, bool(lo.check_result({**header, "made": {"versions": {"tesseract": "5"}, "readKey": "other"}}, b"abcde", pending, "read_X.result")))
check("other packages are refused", True, bool(lo.check_result({**header, "made": {"versions": {"tesseract": "6"}, "readKey": "rk"}}, b"abcde", pending, "read_X.result")))

ledger = tmp / "filed.jsonl"
ledger.write_text(json.dumps({"edition": "Item/1949-12-31"}) + "\n")
size = ledger.stat().st_size
ctx = {"ledger": str(ledger), "ledgerSize": size}
pend = {**pending, "ctx": ctx}
st = types.SimpleNamespace(state=str(tmp / "state"), compare=False)
with ledger.open("a") as fh:
    fh.write(json.dumps({"edition": "Item/1950-01-01"}) + "\n")
check("a page read here meanwhile is skipped, and it says why", "skipped: its ledger row moved here since it was packed",
      lo.collect_one(st, None, {"key": "read_X", "cropsBytes": 0}, b"", pend))

# a scan's answer reaches fa.scan_unit with this desktop's grid-first switch off (on, scan_anywhere would ignore it)
import re
import ocr_remote as orr
seen = {}
empty = io.BytesIO()
with tarfile.open(fileobj=empty, mode="w"):
    pass


def fake_scan_unit(paper, rel, cache):
    seen["env"] = os.environ.get("CT_GRID_FIRST")
    seen["found"] = orr.scan(types.SimpleNamespace(parent=types.SimpleNamespace(name="Item"), name="1950-01-01"))
    return "scanned"


def untimed(outcome):
    return re.sub(r", \d+\.\d s\)$", ")", outcome)


fa_stub = types.SimpleNamespace(CROPS=tmp / "crops", CACHE=tmp, FILERS={"telegraph": "T"}, scan_unit=fake_scan_unit)
os.environ["CT_GRID_FIRST"] = "1"
scan_before = orr.scan
scan_pending = {"kind": "scan", "paper": "telegraph", "rel": "Item/1950-01-01"}
scan_head = {"key": "scan_X", "cropsBytes": len(empty.getvalue()), "got": {"found": {"puzzles": [], "solutions": []}}}
out_ = lo.collect_one(types.SimpleNamespace(compare=False, state=str(tmp / "s3")), fa_stub, scan_head, empty.getvalue(), scan_pending)
check("a scan made before the late titlers ran there is filed, they are read here",
      ("0", "filed: scan_unit says scanned (late titlers read here, the result has none)"), (seen["env"], untimed(out_)))
check("... the laptop's found answers the scan", {"puzzles": [], "solutions": []}, seen["found"])
check("... and the switch is back as it was", "1", os.environ.get("CT_GRID_FIRST"))
check("... and the answering is taken off", scan_before, orr.scan)
del os.environ["CT_GRID_FIRST"]
late_head = {**scan_head, "got": {**scan_head["got"], "late": {"found": {"puzzles": [{"number": 7}], "solutions": []}, "seconds": 3.0}}}
out_ = lo.collect_one(types.SimpleNamespace(compare=False, state=str(tmp / "s3")), fa_stub, late_head, empty.getvalue(), scan_pending)
check("a scan whose late titlers ran there says so, and the scan stays the laptop's first step's found",
      ("filed: scan_unit says scanned (late titlers read on the laptop)", {"puzzles": [], "solutions": []}), (untimed(out_), seen["found"]))
stopped = {**scan_head, "got": {**scan_head["got"], "late": {"error": "OSError: x", "seconds": 1.0}}}
check("a scan whose late titlers stopped there says why",
      "filed: scan_unit says scanned (late titlers read here, the laptop's stopped: OSError: x)",
      untimed(lo.collect_one(types.SimpleNamespace(compare=False, state=str(tmp / "s3")), fa_stub, stopped, empty.getvalue(), scan_pending)))
scan_expect = {**expect, "scanKey": "sk"}
check("a result with the late fields is taken as packed (its parts add up, the request and code keys are the same)", None,
      lo.check_result({**header, "kind": "scan", "expect": scan_expect, "got": late_head["got"], "lateKey": "lk", "cropsBytes": 5,
                       "vlmBytes": 0, "made": {"versions": {"tesseract": "5"}, "scanKey": "sk"}}, b"abcde",
                      {**pending, "kind": "scan", "expect": scan_expect}, "read_X.result"))
check("... other scan code is still refused", True,
      bool(lo.check_result({**header, "kind": "scan", "expect": scan_expect, "cropsBytes": 5, "vlmBytes": 0,
                            "made": {"versions": {"tesseract": "5"}, "scanKey": "other"}}, b"abcde",
                           {**pending, "kind": "scan", "expect": scan_expect}, "read_X.result")))

# late_there: the late titlers run over the laptop's found, on the request's files and the scan's own readings; what is sent
# back is what was read (the scan's and theirs), not what the desktop sent; a raise keeps what was read before it
def tar_of(files):
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w") as t_:
        for name, body in files.items():
            m = tarfile.TarInfo(name)
            m.size = len(body)
            t_.addfile(m, io.BytesIO(body))
    return b.getvalue()


request = tar_of({"ed/Item/1950-01-01/pages.json": b"{}", "crops/titles/Item_1950-01-01_0_sent.ch.json": b"sent"})
first_reads = tar_of({"titles/Item_1950-01-01_0_scan.ch.json": b"scan"})
late_seen = {}
late_fa = types.SimpleNamespace(CROPS=None)


def late_scan_anywhere(d):
    late_seen.update(env=os.environ.get("CT_GRID_FIRST"), first=orr.scan(d), other=orr.scan(d.with_name("1950-01-02")),
                     crops=late_fa.CROPS, sees=sorted(p.name for p in (late_fa.CROPS / "titles").iterdir()),
                     pages=(d / "pages.json").read_bytes())
    (late_fa.CROPS / "titles" / "Item_1950-01-01_0_1_2_3_4.times-x.json").write_bytes(b"late")
    if late_seen.get("raise"):
        raise RuntimeError("no corpus here")
    return {"puzzles": [{"number": 7}], "solutions": []}


late_fa.scan_anywhere = late_scan_anywhere
real_fa = sys.modules.get("file_archive_org_puzzles")
sys.modules["file_archive_org_puzzles"] = late_fa
os.environ["CT_GRID_FIRST"] = "1"
scan_found = {"puzzles": [], "solutions": []}
try:
    final, why, back = lo.late_there(request, "Item/1950-01-01", scan_found, first_reads)
    check("the late titlers run on the laptop's found, the grid-first switch off", ("0", scan_found), (late_seen["env"], late_seen["first"]))
    check("... the answer is for that edition alone", None, late_seen["other"])
    check("... on the request's files and the scan's readings, in a folder of their own",
          (b"{}", ["Item_1950-01-01_0_scan.ch.json", "Item_1950-01-01_0_sent.ch.json"]), (late_seen["pages"], late_seen["sees"]))
    check("... and the folder is gone, the switch and the answering back", (False, "1", scan_before),
          (late_seen["crops"].exists(), os.environ.get("CT_GRID_FIRST"), orr.scan))
    with tarfile.open(fileobj=io.BytesIO(back)) as t_:
        check("what is sent back is the scan's readings and the late ones, not what the desktop sent",
              ["titles/Item_1950-01-01_0_1_2_3_4.times-x.json", "titles/Item_1950-01-01_0_scan.ch.json"], sorted(t_.getnames()))
    check("... with the final found and no stop", ({"puzzles": [{"number": 7}], "solutions": []}, None), (final, why))
    late_seen["raise"] = True
    final, why, back = lo.late_there(request, "Item/1950-01-01", scan_found, first_reads)
    with tarfile.open(fileobj=io.BytesIO(back)) as t_:
        check("a step that raises stops the late titlers, says why, and what was read stays",
              (None, "RuntimeError: no corpus here", ["titles/Item_1950-01-01_0_1_2_3_4.times-x.json", "titles/Item_1950-01-01_0_scan.ch.json"]),
              (final, why, sorted(t_.getnames())))
finally:
    if real_fa is None:
        del sys.modules["file_archive_org_puzzles"]
    else:
        sys.modules["file_archive_org_puzzles"] = real_fa
    del os.environ["CT_GRID_FIRST"]

# the whole collection: filed once, hold released, a result not whole left
share = tmp / "share"
results = share / "_requests" / lo.BATCH / "out"
results.mkdir(parents=True)
state = tmp / "state2"
(state / "pending").mkdir(parents=True)
(state / "pending" / "read_X.json").write_text(json.dumps(pending))
(results / "read_X.result").write_bytes(lo.dump({**header, "got": {"results": [], "vlm": True}}, b"abcde"))
(results / "read_Z.result").write_bytes(lo.dump({"key": "read_Z"}, b"zz")[:-1])
os.environ["CT_LAPTOP_HOLD"] = str(tmp / "hold2.json")
laptop_hold.add(["read|telegraph|Item/1950-01-01"], 1)
filed = []
sys.modules["file_archive_org_puzzles"] = types.SimpleNamespace()
lo.expectations = lambda paper=None: {"readKey": "rk"}
lo.collect_one = lambda a, fa, h, p, pend_: filed.append(h["key"]) or "filed"
a = types.SimpleNamespace(state=str(state), results=str(results), share=str(share), compare=False, strict=False, warm=False)
buf = io.StringIO()
with contextlib.redirect_stdout(buf):
    lo.cmd_collect(a)
    lo.cmd_collect(a)
check("a good result is filed once", ["read_X"], filed)
check("a result not whole is left", True, "read_Z: not whole yet" in buf.getvalue())
check("the page's hold is released once it is filed", {}, laptop_hold.load())
a.strict = True
(state / "done" / "read_X.json").unlink()
lo.expectations = lambda paper=None: {"readKey": "newer"}
with contextlib.redirect_stdout(io.StringIO()):
    lo.cmd_collect(a)
check("--strict refuses results read by older code", ["read_X"], filed)

# ---- comparing and listing
a_ = {"id": "t-1", "entries": [{"clue": "x", "solution": "ab"}], "source": {"acquiredAt": "1"}}
b_ = {"id": "t-1", "entries": [{"clue": "x", "solution": "ac"}], "source": {"acquiredAt": "2"}}
check("a reading differing only in a stamp is identical", [], lo.diff_readings(a_, {**a_, "source": {"acquiredAt": "9"}}))
check("a changed answer is named", [("/entries[0]/solution", "ac", "ab")], lo.diff_readings(a_, b_))
reads = [{"paper": "telegraph", "rel": f"GaleTelegraph1942UKEnglish/1942-11-{d:02d}", "reason": "never read"} for d in range(1, 9)]
reads.insert(2, {"paper": "telegraph", "rel": "GaleTelegraph1942UKEnglish/1942-12-01", "reason": "annotation asked"})
reads.insert(3, {"paper": "times", "rel": "GaleTimes1942UKEnglish/1942-11-01", "reason": "never read"})
reads.append({"paper": "telegraph", "rel": "GaleTelegraph1962UKEnglish/1962-01-01", "reason": "never read"})
mb = 1 << 20
peaks = {"read telegraph GaleTelegraph1942UKEnglish": [900 * mb] * 10, "scan telegraph GaleTelegraph1942UKEnglish": [900 * mb] * 10,
         "read telegraph GaleTelegraph1962UKEnglish": [900 * mb] * 10, "scan telegraph GaleTelegraph1962UKEnglish": [900 * mb] * 10}
running = {("read", "telegraph", "GaleTelegraph1942UKEnglish/1942-11-02")}
got = lo.pick_list(reads, lambda rel: not rel.endswith("1942-11-04"), running, peaks, 4, r"GaleTelegraph19[345]\d", 1200)
check("the list keeps plan order, never-read, with a source, not running here, in range",
      ["1942-11-01", "1942-11-03", "1942-11-05", "1942-11-06"], [u["rel"].rsplit("/", 1)[1] for u in got])
big = {**peaks, "read telegraph GaleTelegraph1942UKEnglish": [2000 * mb] * 10}
check("a page heavier in memory than ordinary is left out", [], lo.pick_list(reads, lambda rel: True, set(), big, 4, r"GaleTelegraph19[345]\d", 1200))

# ---- what a read looks up that the request did not hold
import ocr_remote as orr
crops = tmp / "rd" / "crops"
t_ = f"{crops / 'titles'}{os.sep}"
miss = [f"{t_}It_1935-06-21_0_page.ch.json", f"{t_}It_1935-06-21_0_page.en5.gf.json", f"{t_}Other_1935-06-22_0_page.ch.json", str(tmp / "rd" / "ed" / "x.jpg")]
listed = {"prefixes": ["It_1935-06-21_", "1935-06-21_"], "have": ["It_1935-06-21_0_page.ch.json"]}
check("a scan's title misses are normal, any other file a gap", [miss[3]], orr.real_gaps(miss, crops))
check("a request that lists nothing refuses every miss", sorted(miss), orr.real_gaps(miss, crops, None))
check("a listed title not sent and one outside its prefixes are gaps, an unlisted one under them normal",
      sorted([miss[0], miss[2], miss[3]]), orr.real_gaps(miss, crops, listed))
r_ = f"{crops / 'rapid'}{os.sep}"
looked = [f"{r_}1947-08-16_224.ch.lift.json", f"{r_}1947-08-16_224.ch.json", f"{r_}1947-08-23_225.ch.json"]
rapid = {"prefixes": ["1947-08-16_"], "have": ["1947-08-16_224.ch.json"]}
check("a page reading the desktop has not cached either is normal, one it named and did not send or of another day a gap",
      sorted(looked[1:]), orr.real_gaps(looked, crops, listed, rapid))
check("a request silent on page readings refuses every such miss", sorted(looked), orr.real_gaps(looked, crops, listed))
notes = [str(crops / "lost_text" / "1947-08-16_224.json.gz"), str(crops / "solution_reads" / "spilled" / "x.1.json")]
check("a read's own notes, never sent, are no gap; another solution reading is", [str(crops / "solution_reads" / "x.json")],
      orr.real_gaps(notes + [str(crops / "solution_reads" / "x.json")], crops, None))
check("every gap is named, not five", 9, len(orr.real_gaps([str(tmp / f"f{i}") for i in range(9)], crops)))
titles_dir = tmp / "tt"
titles_dir.mkdir()
for n in ("It_1935-06-21_0_page.ch.json", "1935-06-21_3_page.ch.json", "It_1935-06-22_0_page.ch.json"):
    (titles_dir / n).write_text("{}")
check("title_caches takes the files of the edition's two key forms",
      ["crops/titles/1935-06-21_3_page.ch.json", "crops/titles/It_1935-06-21_0_page.ch.json"],
      sorted(orr.title_caches(titles_dir, orr.title_prefixes(Path("c/It/1935-06-21")))))
check("no titles folder: none", {}, orr.title_caches(tmp / "nowhere", ["a"]))
# A solution's crop and the files kept by its bytes are packed with its kept reading, those that exist.
import grid_ocr_cache
sc = tmp / "sc"
for f in ("solutions", "grid_ocr", "framed", "near_strips"):
    (sc / f).mkdir(parents=True)
check("no crop: nothing is packed", {}, orr.solution_caches(sc, "1936-04-08", 3273))
(sc / "solutions" / "1936-04-08_3273.png").write_bytes(b"crop bytes")
(sc / "solutions" / "1936-04-08_3274.png").write_bytes(b"other crop")
sha = grid_ocr_cache.framed_paths(sc / "solutions" / "1936-04-08_3273.png", [])[0].name.split(".")[0]
other = grid_ocr_cache.framed_paths(sc / "solutions" / "1936-04-08_3274.png", [])[0].name.split(".")[0]
for rel in (f"grid_ocr/{sha}.json.z", f"grid_ocr/{other}.json.z", f"framed/{sha}.t1.framing.npz", f"framed/{sha}.t1.probs.npz",
            f"framed/{other}.t1.probs.npz", f"near_strips/{sha}.t1.x.cut.json"):
    (sc / rel).write_text("x")
got = orr.solution_caches(sc, "1936-04-08", 3273)
check("the crop alone when nothing is kept by its bytes", ["crops/solutions/1936-04-08_3274.png"],
      list(orr.solution_caches(sc, "1936-04-08", 3274))[:1])
check("the crop, its recogniser outputs, framing, probabilities and strips: no other crop's",
      sorted(["crops/solutions/1936-04-08_3273.png", f"crops/grid_ocr/{sha}.json.z", f"crops/framed/{sha}.t1.framing.npz",
              f"crops/framed/{sha}.t1.probs.npz", f"crops/near_strips/{sha}.t1.x.cut.json"]), sorted(got))
check("each is the file under the folder", sc / "framed" / f"{sha}.t1.probs.npz", got[f"crops/framed/{sha}.t1.probs.npz"])
rd = tmp / "rd2"
(rd / "filing" / "held").mkdir(parents=True)
(rd / "filing" / "held" / "3026.json").write_text('{"id": "t-3026"}')
orr._WATCH[:] = [str(rd), []]
sys.addaudithook(orr._audit)
read = orr.held_reader({"held": {"times": {"3026": "1935-06-21", "1026": "1935-06-14"}}, "filing": {"series": "times", "held": [3026, 1026, 2999]}}, rd)
check("a number not on the list is not held, with no file opened", (None, []), (read("times", 1111), orr._WATCH[1]))
check("a number on the list that was sent is read", {"id": "t-3026"}, read("times", 3026))
try:
    read("times", 1026)
except OSError:
    pass
check("a number on the list that was not sent opens its file, which the refusal names", [str(rd / "filing" / "held" / "1026.json")], orr._WATCH[1])
check("another series' number is not held", None, read("sundaytimes", 3026))
orr._WATCH[:] = [None, []]
fa_ = sys.modules["file_archive_org_puzzles"]
fa_.WRONG_GRID_REACH = 7
fa_.held_numbers = lambda series: {3026, 3030, 3040, 3047, 3060, 1026, 4026, 3500}
fa_.filed_number = lambda d, found, hit: (3026, None, None)
sol = {"dir": Path("c/Sol/1935-06-21"), "number": 3500}
got = orr.held_neighbours(Path("c/It/1935-06-21"), {"puzzles": [{"leaf": 1}]}, {3500: sol, 1: {**sol, "dir": Path("c/Sol/1935-07-01"), "number": 3501}}, "times")
check("a page's neighbours are the held numbers within reach, one digit off, and its day's solutions'",
      [1026, 3026, 3030, 3040, 3500, 4026], got)

# ---- warm reads: only caches go back, merged into the PC's, nothing filed
import vlm_reader
del sys.modules["file_archive_org_puzzles"]  # the empty stand-in above: these checks use the readers' own module
import file_archive_org_puzzles as fa_

check("the warm window cap is the readers'", fa_.MORE_WINDOWS, lo.MORE_WINDOWS)
win = lambda x, t="w": {"box": [x, 0, x + 10, 10], "words": [[x, 0, x + 5, 5, t]]}
pc = {**win(0, "pc"), "more": [win(100, "pc")]}
laptop = {**win(0, "laptop"), "more": [win(100, "laptop"), win(200), win(300)]}
merged, added = lo.merge_cache(pc, laptop)
check("a merge keeps every window the PC has, in order, with the PC's reading of a box both have",
      [[0, "pc"], [100, "pc"], [200, "w"], [300, "w"]], [[w["box"][0], w["words"][0][4]] for w in [merged, *merged["more"]]])
check("the PC's first window stays first and its other keys stay", ([0, 0, 10, 10], True), (merged["box"], added))
check("nothing new: the PC's file stands as it is", (pc, False), lo.merge_cache(pc, {**win(0), "more": [win(100)]}))
full = {**win(0), "more": [win(100 * i) for i in range(1, lo.MORE_WINDOWS + 1)]}
check("a full file gains nothing (the PC's own writes keep 1 + MORE_WINDOWS)", (full, False), lo.merge_cache(full, laptop))
room = {**win(0), "more": [win(100 * i) for i in range(1, lo.MORE_WINDOWS)]}
check("one place left: one window taken, the first the laptop has that the PC lacks", (1 + lo.MORE_WINDOWS, 1000),
      (len(lo.merge_cache(room, {**win(1000), "more": [win(1100)]})[0]["more"]) + 1, lo.merge_cache(room, {**win(1000), "more": [win(1100)]})[0]["more"][-1]["box"][0]))
check("no PC file: the laptop's as it is", (laptop, True), lo.merge_cache(None, laptop))
lift_pc, lift_new = {"1,2,3,4": [[1, 1, 2, 2, "a"]]}, {"1,2,3,4": [[9, 9, 9, 9, "b"]], "5,6,7,8": [[1, 1, 2, 2, "c"]]}
check("a lift gains the strips it lacks and keeps its own reading of one both have",
      {"1,2,3,4": [[1, 1, 2, 2, "a"]], "5,6,7,8": [[1, 1, 2, 2, "c"]]}, lo.merge_cache(lift_pc, lift_new)[0])
check("a bare list the PC holds (no crop kept) is left as it is", ([[1, 2]], False), lo.merge_cache([[1, 2]], laptop))

crops_pc = tmp / "crops_pc"
dest = crops_pc / "rapid" / "1947-08-16_224.ch.json"
check("a new file is installed whole", "added", lo.install_cache_file(dest, json.dumps(laptop).encode()))
check("the same again adds nothing", "kept", lo.install_cache_file(dest, json.dumps(laptop).encode()))
dest.write_text(json.dumps({**win(0, "newer"), "more": [win(500, "newer")]}))  # the PC read it since
check("a newer PC file gains the laptop's windows and loses none of its own", "added", lo.install_cache_file(dest, json.dumps(laptop).encode()))
got = json.loads(dest.read_text())
check("... its own windows first, then the laptop's other boxes", [0, 500, 100, 200, 300], [w["box"][0] for w in [got, *got["more"]]])
check("... and no part file left", [], [p.name for p in dest.parent.iterdir() if p.name.endswith(".tmp")])
dest.write_text("{")
check("an unreadable PC file is a miss to the readers: replaced", ("added", laptop["box"]),
      (lo.install_cache_file(dest, json.dumps(laptop).encode()), json.loads(dest.read_text())["box"]))
check("a shape this does not know is refused", "refused", lo.install_cache_file(crops_pc / "rapid" / "x.json", b'{"a": 1}'))
check("... and a file that is not JSON", "refused", lo.install_cache_file(crops_pc / "rapid" / "y.json", b"{"))
check("... and none was written", False, (crops_pc / "rapid" / "x.json").exists() or (crops_pc / "rapid" / "y.json").exists())
h = "ab" + "0" * 62
wdest = tmp / "wc" / "ab" / f"{h}.json"
check("a words file the PC lacks is added", "added", lo.install_words_file(wdest, b'{"words": []}'))
check("one it has is never replaced", ("kept", '{"words": []}'), (lo.install_words_file(wdest, b'{"words": [[1,2,3,4,"x"]]}'), wdest.read_text()))
check("a words file without words is refused", "refused", lo.install_words_file(tmp / "wc" / "cd" / "z.json", b"[]"))

tar = lo.warm_tar({"rapid/1947-08-16_300.ch.json": json.dumps(laptop).encode(), f"words/ab/{h}.json": b'{"words": []}',
                   "titles/It_x.json": b"{}", "rapid/../evil.json": b"{}", "words/ab/short.json": b"{}", f"words/cd/{h}.json": b"{}"})
counts = lo.install_warm(tar, crops_pc, tmp / "wc2")
check("only the two families are installed; a title cache, a path out of the folder, a words name that is not its hash are skipped",
      {"rapid added": 1, "words added": 1, "skipped other": 4}, counts)
check("... and nothing outside the two folders was made", [tmp / "wc2" / "ab" / f"{h}.json"], list((tmp / "wc2").rglob("*.json")))

# which files a read sends back: asked nothing, all it wrote; asked, those at its first ask; deferred or failed still sends them
wdir = tmp / "wdir"
(wdir / "ab").mkdir(parents=True)
(wdir / "ab" / f"{h}.json").write_text('{"words": []}')
(wdir / "ab" / "x.tmp").write_text("part")
back = lo.warm_tar({"rapid/a.ch.json": b"1", "rapid/b.lift.json": b"2", "titles/t.json": b"3", "grids/g.png": b"4"})
files = lo.warm_files(back, None, {}, wdir)
check("asked nothing: every window file it wrote and its words, no title, grid or part file", sorted(["rapid/a.ch.json", "rapid/b.lift.json", f"words/ab/{h}.json"]), sorted(files))
cr = tmp / "cr" / "crops"
snap = {cr / "rapid" / "a.ch.json": b"before", cr / "rapid" / "same.ch.json": b"s"}
files = lo.warm_files(back, snap, {"crops": cr, "sent": {cr / "rapid" / "same.ch.json": b"s"}}, wdir)
check("asked: the files as they stood at its first ask that differ from the PC's, not those it wrote after, and all its words",
      {"rapid/a.ch.json": b"before", f"words/ab/{h}.json": b'{"words": []}'}, files)

# a deferred read (every ask "spooled") and a read that raised: the caches made stay; one that opened an unsent file sends no window
orr = sys.modules["ocr_remote"]
real = orr.read_edition_here
seen = {}


def stub(req, blob, ask, keep=False):
    seen["keep"] = keep
    cr.parent.mkdir(parents=True, exist_ok=True)
    orr.sent_crops(cr.parent)  # nothing sent: the PC had no window file
    (cr / "rapid").mkdir(parents=True, exist_ok=True)
    (cr / "rapid" / "a.ch.json").write_bytes(b"first")
    seen["ask"] = ask({"ask": "p", "max_tokens": 5, "png": False}, b"png")
    seen["more"] = ask({"ask": "q", "max_tokens": 5, "png": False}, b"png")
    return seen["got"], lo.warm_tar({"rapid/a.ch.json": b"1"})


orr.read_edition_here = stub
old_crops = fa_.CROPS
fa_.CROPS = cr
try:
    seen["got"] = {"results": [], "vlm": False, "decided": None}
    got, files, asker = lo.warm_read({}, b"", wdir)
    check("a deferred read asks the model nothing: every ask is spooled, counted", (True, 2, True), (seen["ask"].get("spooled"), asker.asks, seen["keep"]))
    check("... and still returns its caches", sorted(["rapid/a.ch.json", f"words/ab/{h}.json"]), sorted(files))
    seen["got"] = {"error": "a title crashed there: x"}
    check("a failed read returns the caches it made", True, bool(lo.warm_read({}, b"", wdir)[1]))
    seen["got"] = {"error": "opened files it was not sent: crops/rapid/q.json"}
    check("a read that opened a file it was not sent sends words, no page window",
          [f"words/ab/{h}.json"], sorted(lo.warm_read({}, b"", wdir)[1]))
finally:
    orr.read_edition_here = real
    fa_.CROPS = old_crops
check("the spooled ask is marked as the drainer's are", ("spooled", True), (vlm_reader._CAUSE[0], vlm_reader._UNANSWERED[0] >= 2))

# the real read_edition_here: `keep` returns the crops of a read that raised; without it the raise stands
fa_real = (fa_.read_edition, fa_.set_solutions, fa_.CROPS)
req = {"vlm": True, "held": {}, "edition": "It/1935-06-21", "found": {"puzzles": []}, "solutions": {}, "reprints": {}, "png": None,
       "keepVlm": True, "rapid": {"prefixes": [], "have": []}}


def boom(d, found):
    (fa_.CROPS / "rapid").mkdir(parents=True, exist_ok=True)
    (fa_.CROPS / "rapid" / "new.ch.json").write_text("{}")
    raise ValueError("boom")


fa_.read_edition = boom
try:
    got, back = orr.read_edition_here(req, lo.warm_tar({}), lambda h, d: {}, keep=True)
    check("keep: a read that raised returns its error and the crops it wrote", (True, ["rapid/new.ch.json"]),
          (got["error"].startswith("ValueError"), [m.name for m in tarfile.open(fileobj=io.BytesIO(back)).getmembers()]))
    try:
        orr.read_edition_here(req, lo.warm_tar({}), lambda h, d: {})
        check("without keep a raise stands", True, False)
    except ValueError:
        check("without keep a raise stands", True, True)
finally:
    fa_.read_edition, fa_.set_solutions, fa_.CROPS = fa_real

# collect --warm: caches only, no ledger row, no read_unit, and not a result made by other code
calls = []
ledgers = lambda: {str(p): p.read_bytes() for p in tmp.rglob("filed.jsonl")}  # the checks above wrote one of their own
ledgers_before = ledgers()
fa_.read_unit = fa_.scan_unit = lambda *a_, **k_: calls.append(a_)
state = tmp / "wstate"
(state / "pending").mkdir(parents=True)
res = tmp / "wres"
res.mkdir()
expect = {"versions": {"v": 1}, "readKey": "k1"}
files = {"rapid/1947-08-16_900.ch.json": json.dumps(laptop).encode(), f"words/ab/{h}.json": b'{"words": []}'}
payload = lo.warm_tar(files)
for key, made_key in (("warm_good_k1", "k1"), ("warm_other_k1", "k0")):
    (state / "pending" / f"{key}.json").write_text(json.dumps({"key": key, "kind": "warm", "paper": "telegraph", "rel": "x/y", "expect": expect}))
    (res / f"{key}.result").write_bytes(lo.dump({"v": 1, "key": key, "kind": "warm", "paper": "telegraph", "rel": "x/y", "expect": expect,
                                                 "made": {"versions": {"v": 1}, "readKey": made_key}, "got": {"warm": {"asks": 3, "error": None}},
                                                 "cropsBytes": len(payload), "vlmBytes": 0}, payload))
lo.read_key = lambda: "k1"
crops_c, words_c = tmp / "crops_c", tmp / "words_c"
lo.main(["collect", "--warm", "--state", str(state), "--results", str(res), "--share", str(tmp / "sh"), "--crops", str(crops_c), "--words-cache", str(words_c)])
check("collect --warm installs the result made by the packed code", True, (crops_c / "rapid" / "1947-08-16_900.ch.json").exists() and (words_c / "ab" / f"{h}.json").exists())
check("... marks it done, and refuses the one made by other code", (True, False), ((state / "done" / "warm_good_k1.json").exists(), (state / "done" / "warm_other_k1.json").exists()))
check("... files nothing: no read_unit, no scan_unit, no ledger", ([], ledgers_before), (calls, ledgers()))
lo.main(["collect", "--warm", "--state", str(state), "--results", str(res), "--share", str(tmp / "sh"), "--crops", str(crops_c), "--words-cache", str(words_c)])
check("a second pass leaves the done one alone", True, (state / "done" / "warm_good_k1.json").exists())
lo.read_key = lambda: "k2"
(state / "done" / "warm_good_k1.json").unlink()
before = (crops_c / "rapid" / "1947-08-16_900.ch.json").read_bytes()
lo.main(["collect", "--warm", "--state", str(state), "--results", str(res), "--share", str(tmp / "sh"), "--crops", str(crops_c), "--words-cache", str(words_c)])
check("a read key that moved here since packing refuses the caches", False, (state / "done" / "warm_good_k1.json").exists())

# which pages to warm
row = lambda reason, ort, at=9000.0, paper="ft": {"kind": "read", "paper": paper, "reason": reason, "samples": 100, "wall": 200.0,
                                                  "at": at, "inner": {"ort_memo:memoed": ort, "vlm_reader:ask": 30, "x:y": 100 - ort - 30}}
check("recogniser seconds of a profile row: its ort_memo samples of its samples, over its wall", 80.0, lo.ort_seconds(row("a", 40)))
rows = [row("big", 50)] * 6 + [row("small", 5)] * 6 + [row("never read", 60)] * 6 + [row("few", 60)] * 2 + [row("old", 50, at=1.0)] * 5
cls = lo.warm_classes(rows, now=10000.0, hours=2.0)
check("classes: enough reads, enough recogniser seconds, rereads only", [("ft", "big"), ("ft", "old")], sorted(cls))
check("... the PC's own pace through a class is its reads an hour lately", (3.0, 0.0), (cls[("ft", "big")]["rate"], cls[("ft", "old")]["rate"]))
plan_reads = [{"paper": "ft", "rel": f"E/{i:03d}", "reason": r, "needs": []} for i in range(10) for r in ("big", "old")]
units, notes = lo.pick_warm(plan_reads, cls, 4, lead_hours=2.0, skip=lambda u: u["rel"] == "E/006", horizon_hours=100)
check("pick: a class starts rate x lead entries down its own list; one skipped (packed, held) still counts as ahead",
      ["E/007", "E/008", "E/009"], [u["rel"] for u in units if u["reason"] == "big"][:3])
check("... the class with the most recogniser seconds first, up to n", (3, "big"), (len(units), units[0]["reason"]))
check("... a class the PC has not read lately is not listed (it is not reached soon)", [], lo.pick_warm(plan_reads, {("ft", "old"): {"ort": 60.0, "rate": 0.0}}, 5, 3.0, horizon_hours=100)[0])
check("... n stops the list", 2, len(lo.pick_warm(plan_reads, {("ft", "big"): {"ort": 60.0, "rate": 1.0}, ("ft", "old"): {"ort": 50.0, "rate": 1.0}}, 2, 1.0, horizon_hours=100)[0]))
check("... and no further than rate x (lead + horizon): 3 an hour, lead 2 h, horizon 1 h is entries 6 to 8", ["E/006", "E/007", "E/008"],
      [u["rel"] for u in lo.pick_warm(plan_reads, {("ft", "big"): {"ort": 60.0, "rate": 3.0}}, 9, 2.0, horizon_hours=1.0)[0]])
check("the PC's pace is counted over the span the profile covers when that is shorter than the window",
      6.0, lo.warm_classes([row("big", 50, at=9000.0)] * 6 + [row("x", 50, at=9000.0 - 3600)], now=10000.0, hours=24.0, min_reads=1)[("ft", "big")]["rate"])

# the wait between this laptop's asks: only while the server answers one at a time
import time as time_
import vlm_reader as vr_
with tempfile.TemporaryDirectory() as td_:
    old_ = vr_.ask_png, vr_._SLOTS[0], vr_.CACHE
    try:
        vr_.CACHE = Path(td_) / "cache"
        vr_.ask_png = lambda *a, **k: "read"
        waits_ = {}
        for n_ in (1, 2):
            out_ = Path(td_) / str(n_)
            out_.mkdir()
            vr_._SLOTS[0] = n_
            got_ = lo.vlm_asker(types.SimpleNamespace(out=str(out_), ask_gap=60.0))({"ask": "p"}, b"png")
            waits_[n_] = (got_, float((out_ / "vlm.pace").read_text()) - time_.time() > 1)
        check("one slot: the next ask waits --ask-gap; two slots: it does not", {1: ({"text": "read"}, True), 2: ({"text": "read"}, False)}, waits_)
    finally:
        vr_.ask_png, vr_._SLOTS[0], vr_.CACHE = old_

# ---- the standing pool: topup keeps requests standing, run --follow takes the oldest, a failure answers back, collect settles it
import hashlib
import importlib
import re
import subprocess as sp_
import time as tm_

importlib.reload(lo)


def pool_tests():
    d = tmp / "pool_t"
    d.mkdir()
    exp = {"versions": {"t": "5"}, "readKey": "aaaaaa111111", "scanKey": "bbbbbb222222"}
    check("pool key: a read is named for the readKey it was made for", "read_Item_1950-01-01_aaaaaa", lo.pool_key("read", "Item/1950-01-01", exp))
    check("pool key: a scan is named for its scanKey", "scan_Item_1950-01-01_bbbbbb", lo.pool_key("scan", "Item/1950-01-01", exp))
    os.environ["CT_LAPTOP_HOLD"] = str(d / "hold.json")
    pool, state = d / "pool", d / "state"
    inp, out = pool / "in", pool / "out"
    inp.mkdir(parents=True)
    out.mkdir()

    def req(kind, rel, expect=exp, at=1000.0, bundle="c" * 12, record=True):
        k = lo.pool_key(kind, rel, expect)
        (state / "pending").mkdir(parents=True, exist_ok=True)
        if record:
            (state / "pending" / f"{k}.json").write_text(json.dumps({"key": k, "kind": kind, "paper": "telegraph", "rel": rel, "expect": expect,
                                                                    "at": at, "bundle": bundle, "sha1": "s" + k}))
        (inp / f"{k}.req").write_bytes(lo.dump({"v": 1, "key": k, "kind": kind, "paper": "telegraph", "rel": rel, "expect": expect, "sha1": "s" + k}, b"tar"))
        return k

    # ---- where a request stands
    k_stand, k_scan, k_ans, k_col, k_orph = (req("read", "I/1950-01-01"), req("scan", "I/1950-01-02"), req("read", "I/1950-01-03"),
                                             req("read", "I/1950-01-04"), req("read", "I/1950-01-05", record=False))
    (out / f"{k_ans}.result").write_bytes(b"x" * 10)
    (state / "done").mkdir()
    (state / "done" / f"{k_col}.json").write_text("{}")
    (inp / "list.txt").write_text("not a request")
    (inp / "read_half.req.part").write_text("half")
    st = lo.pool_state(inp, out, state)
    check("standing: no result, no done marker, a record", sorted([k_stand, k_scan]), sorted(st["standing"]))
    check("answered: a result and no marker; collected: a marker; orphan: no record", ([k_ans], [k_col], [k_orph]), (st["answered"], st["collected"], st["orphans"]))

    # ---- code moved: the requests made by other code are withdrawn, by the key that kind depends on
    mine = {"versions": {"t": "5"}, "readKey": "NEWREADKEY", "scanKey": exp["scanKey"]}
    got = lo.stale_requests(st["standing"], lambda paper: mine)
    check("a read made by other reading code is stale, a scan on the same scanKey is not", [k_stand], [k for k, _ in got])
    check("... and the reason names the key", True, "readKey" in got[0][1])
    got = lo.stale_requests(st["standing"], lambda paper: {**mine, "scanKey": "other", "versions": {"t": "6"}})
    check("other packages: every request is stale", sorted([k_stand, k_scan]), sorted(k for k, _ in got))
    lo.withdraw(inp, state, k_stand, st["standing"][k_stand], "code moved", 5.0)
    check("withdraw: the marker stands, the request and its record are gone",
          (True, False, False), ((state / "withdrawn" / f"{k_stand}.json").exists(), (inp / f"{k_stand}.req").exists(), (state / "pending" / f"{k_stand}.json").exists()))
    check("withdraw: the marker keeps the hold key to release", "read|telegraph|I/1950-01-01", json.loads((state / "withdrawn" / f"{k_stand}.json").read_text())["hold"])

    # ---- the laptop away
    two = {"a": {"at": 100.0}, "b": {"at": 500.0}}
    check("away: oldest request packed 9 h ago, no result since", True, lo.laptop_away(two, {}, 100.0 + 9 * 3600, 8))
    check("not away: a result came in 1 h ago", False, lo.laptop_away(two, {"x": 100.0 + 8 * 3600}, 100.0 + 9 * 3600, 8))
    check("not away: the oldest request is 1 h old", False, lo.laptop_away(two, {}, 100.0 + 3600, 8))
    check("not away: nothing standing", False, lo.laptop_away({}, {}, 10**9, 8))

    # ---- a failed page: the answer file, collect and topup settle it, the hold goes back
    import laptop_hold as lh
    rel_f = "I/1950-02-01"
    k_f = req("read", rel_f)
    lh.add([f"read|telegraph|{rel_f}"], 1)
    ans = lo.failed_answer(k_f, {"kind": "read", "paper": "telegraph", "rel": rel_f, "sha1": "s" + k_f}, "RuntimeError: boom")
    (out / f"{k_f}.result").write_bytes(ans)
    hdr, pay = lo.load(out / f"{k_f}.result")
    check("a failed answer is a whole file of kind failed with no payload", ("failed", b"", "RuntimeError: boom"), (hdr["kind"], pay, hdr["failed"]))
    k_wrong = req("read", "I/1950-02-02")
    lh.add(["read|telegraph|I/1950-02-02"], 1)
    (out / f"{k_wrong}.result").write_bytes(lo.failed_answer(k_wrong, {"kind": "read", "paper": "telegraph", "rel": "I/1950-02-02", "sha1": "other"}, "x"))
    (out / "read_big.result").write_bytes(b"y" * 9000)
    check("topup settles the failed answer of the request packed, not another's, and leaves big results alone", [k_f], lo.settle_failed_results(state, out))
    row = json.loads((state / "done" / f"{k_f}.json").read_text())
    check("settled: a done marker says it failed on the laptop", True, row["outcome"].startswith("failed on the laptop: RuntimeError: boom"))
    check("settled: its hold is released at once, the other page's is not", ["read|telegraph|I/1950-02-02"], sorted(lh.load()))
    check("settled once", [], lo.settle_failed_results(state, out))

    # ---- collect on the standing folder: files a reading, settles a failure, says nothing of a withdrawn request
    E = {"versions": {"t": "5"}, "readKey": "rk"}
    results, state2 = d / "res2", d / "state2"
    results.mkdir()
    (state2 / "pending").mkdir(parents=True)
    (state2 / "withdrawn").mkdir()
    for key, rel in (("read_G", "I/1951-01-01"), ("read_F", "I/1951-01-02"), ("read_W", "I/1951-01-03")):
        lh.add([f"read|telegraph|{rel}"], 1)
        if key != "read_W":
            (state2 / "pending" / f"{key}.json").write_text(json.dumps({"key": key, "kind": "read", "paper": "telegraph", "rel": rel, "expect": E, "sha1": "s"}))
    (state2 / "withdrawn" / "read_W.json").write_text("{}")
    (results / "read_G.result").write_bytes(lo.dump({"key": "read_G", "kind": "read", "expect": E, "made": E, "cropsBytes": 3, "vlmBytes": 2,
                                                     "got": {"results": [], "vlm": True}}, b"abcde"))
    (results / "read_F.result").write_bytes(lo.failed_answer("read_F", {"kind": "read", "paper": "telegraph", "rel": "I/1951-01-02", "sha1": "s"}, "no grid"))
    (results / "read_W.result").write_bytes(lo.dump({"key": "read_W", "kind": "read"}, b"zz"))
    filed = []
    real = (lo.expectations, lo.collect_one, sys.modules.get("file_archive_org_puzzles"))
    sys.modules["file_archive_org_puzzles"] = types.SimpleNamespace()
    lo.expectations = lambda paper=None: {"readKey": "rk"}
    lo.collect_one = lambda a, fa, h, p, pend_: filed.append(h["key"]) or "filed"
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            lo.cmd_collect(types.SimpleNamespace(state=str(state2), results=str(results), share=str(d), compare=False, strict=True, warm=False))
    finally:
        lo.expectations, lo.collect_one = real[0], real[1]
        if real[2] is None:
            del sys.modules["file_archive_org_puzzles"]
        else:
            sys.modules["file_archive_org_puzzles"] = real[2]
    text = buf.getvalue()
    check("collect: the reading is filed, the failed page and the withdrawn request are not", ["read_G"], filed)
    check("collect: a failure is settled and said", True, "read_F: failed on the laptop: no grid" in text)
    check("collect: a withdrawn request's result is not said to lack a request", False, "read_W" in text)
    check("collect: the totals count the withdrawn", True, "1 withdrawn" in text and "1 failed on the laptop" in text and "1 filed" in text)
    check("collect: the failed page's hold and the filed page's are released, the withdrawn one's is left to topup",
          ["read|telegraph|I/1951-01-03"], [k for k in sorted(lh.load()) if "1951" in k])

    # ---- the laptop service's two subcommands: peek (key, kind, commit, order, no payload) and fail
    def mkreq(name, **extra):
        path = d / "svc" / f"{name}.req"
        path.parent.mkdir(exist_ok=True)
        path.write_bytes(lo.dump({"v": 1, "key": name, "kind": "read", "paper": "telegraph", "rel": "I/" + name, "commit": "c" * 40, "seq": 4,
                                  "at": 9.0, **extra}, b"payload-bytes"))
        return path
    whole = mkreq("read_a")

    def peek(path):
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            rc = lo.main(["peek", str(path)])
        return rc, buf.getvalue().strip()
    check("peek: key, kind, commit, seq, at and rel as one JSON line, exit 0", (0, {"key": "read_a", "kind": "read", "commit": "c" * 40, "seq": 4, "at": 9.0, "rel": "I/read_a"}),
          (lambda r: (r[0], json.loads(r[1])))(peek(whole)))
    check("peek: a request that is not there: 3", 3, peek(d / "svc" / "read_nowhere.req")[0])
    data = whole.read_bytes()
    cutp = d / "svc" / "read_cut.req"
    cutp.write_bytes(data[:-3])
    check("peek: a request shorter than its header says (a copy in progress): 4", 4, peek(cutp)[0])
    cutp.write_bytes(data[:20])
    check("peek: no whole header line yet: 4", 4, peek(cutp)[0])
    cutp.write_bytes(b"not json at all\n" + b"xx")
    check("peek: a whole line that is not a request's header: 5", 5, peek(cutp)[0])
    cutp.write_bytes(data + b"extra")
    check("peek: longer than its header says: 5", 5, peek(cutp)[0])
    res = d / "svc_out"
    res.mkdir()
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = lo.main(["fail", str(whole), "--out", str(res), "--why", "RuntimeError: no grid"])
    h3, p3 = lo.load(res / "read_a.result")
    check("fail: writes <out>/<key>.result, a whole `failed` answer with the reason and the request's sha1", (0, "failed", "RuntimeError: no grid", b"", lo.peek_header(whole)["sha1"]),
          (rc, h3["kind"], h3["failed"], p3, h3["requestSha1"]))
    with contextlib.redirect_stderr(io.StringIO()):
        rc2 = lo.main(["fail", str(whole), "--out", str(res), "--why", "again"])
    check("fail: a result that is there is never replaced: 2", (2, "RuntimeError: no grid"), (rc2, lo.load(res / "read_a.result")[0]["failed"]))
    with contextlib.redirect_stdout(io.StringIO()):
        rc3 = lo.main(["fail", str(d / "svc" / "read_gone.req"), "--out", str(res), "--why", "x"])
    check("fail: a request that cannot be read is still answered, by its file name", (0, True), (rc3, (res / "read_gone.result").exists()))
    # a `one` killed midway: its result is written last, by rename, so there is none and the page can be run again
    one_prog = ("import os, signal, sys, types\nsys.path.insert(0, sys.argv[1])\nimport laptop_ocr as lo, ocr_remote\n"
                "lo.expectations = lambda paper=None: {}\nlo.mismatch = lambda *a: None\nlo.restore_images = lambda tar, *a: tar\n"
                "ocr_remote._scan_there = lambda tar, rel: ({'found': 1}, b'crops')\n"
                "if sys.argv[4] == 'kill':\n    os.replace = lambda *a: os.kill(os.getpid(), signal.SIGKILL)\n"
                "sys.exit(lo.cmd_one(types.SimpleNamespace(req=sys.argv[2], out=sys.argv[3], share='none', no_late=True)))\n")
    onereq, oneout = d / "one_k.req", d / "one_out"
    onereq.write_bytes(lo.dump({"key": "one_k", "kind": "scan", "rel": "r", "paper": "times", "expect": {}, "images": []}, b"tar"))
    oneout.mkdir()
    ones = []
    for how in ("kill", "go"):
        r_ = sp_.run([sys.executable, "-I", "-c", one_prog, str(REPO / "tools"), str(onereq), str(oneout), how], capture_output=True, text=True)
        whole_ = (oneout / "one_k.result").exists() and lo.load(oneout / "one_k.result")[1]
        ones.append((r_.returncode, whole_) if r_.returncode in (0, -9) else r_.stderr[-600:])
    check("one killed as it puts its result in place leaves none; run again it leaves a whole one", [(-9, False), (0, b"crops")], ones)
    killdir = d / "killed"
    killdir.mkdir()
    prog = ("import os, signal, sys\nsys.path.insert(0, sys.argv[1])\nimport laptop_ocr as lo\n"
            "if sys.argv[3] == 'kill':\n    os.replace = lambda *a: os.kill(os.getpid(), signal.SIGKILL)\n"
            "lo.write_atomic(sys.argv[2] + '/read_k.result', b'whole result')\n")
    r1 = sp_.run([sys.executable, "-I", "-c", prog, str(REPO / "tools"), str(killdir), "kill"], capture_output=True)
    left = sorted(e.name for e in os.scandir(killdir))
    check("killed while writing its result: no .result, only the .part", (-9, ["read_k.result.part"]), (r1.returncode, left))
    r2 = sp_.run([sys.executable, "-I", "-c", prog, str(REPO / "tools"), str(killdir), "go"], capture_output=True)
    check("... and it can be run again: the result is whole, the .part gone", (0, ["read_k.result"], b"whole result"),
          (r2.returncode, sorted(e.name for e in os.scandir(killdir)), (killdir / "read_k.result").read_bytes()))
    # the ask log: one line a model ask, the PC's vlm_asks.log format, q = the wait for the slot, s = the model's time
    import vlm_reader as vr_
    old_ = vr_.ask_png, vr_._SLOTS[0], vr_.CACHE
    try:
        vr_.CACHE = d / "vcache"
        vr_._SLOTS[0] = 2
        vr_.ask_png = lambda *a_, **k_: "read"
        askout = d / "askout"
        askout.mkdir()
        lo.vlm_asker(types.SimpleNamespace(out=str(askout), ask_gap=60.0), "read_unit1")({"ask": "p"}, b"png")
        line = (askout / "vlm_asks.log").read_text().strip()
        check("one logs each answered ask: time, `vlm ask`, unit, kind, key, q= (slot wait) and s= (model)",
              True, bool(re.fullmatch(r"\d\d:\d\d:\d\d vlm ask read_unit1 \S+ [0-9a-f]{12} q=\d+\.\d s=\d+\.\d", line)))
    finally:
        vr_.ask_png, vr_._SLOTS[0], vr_.CACHE = old_

    # ---- code id and the master commit of a git tree
    repo = d / "repo"
    (repo / "tools").mkdir(parents=True)
    (repo / "vendor").mkdir()
    (repo / "tools" / "x.py").write_text("X = 1\n")
    (repo / "vendor" / "v.js").write_text("v\n")
    (repo / "notes.md").write_text("a puzzle-only change goes here\n")

    def git(*args):
        return sp_.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false", *args],
                       check=True, capture_output=True, text=True).stdout.strip()
    git("init", "-q")
    git("add", ".")
    git("commit", "-q", "-m", "one")
    c1 = git("rev-parse", "HEAD")
    id1 = lo.code_id(repo)
    check("code id: 12 hex digits, the same when asked again", (True, id1), (bool(re.fullmatch(r"[0-9a-f]{12}", id1)), lo.code_id(repo)))
    try:
        lo.master_commit(repo)
        stopped = False
    except SystemExit as e:
        stopped = "git fetch origin first" in str(e)
    check("master commit: no origin/master known: a clear stop", True, stopped)
    git("update-ref", "refs/remotes/origin/master", c1)
    check("master commit: the tip of origin/master when its tools/ and vendor/ are this tree's", c1, lo.master_commit(repo))
    (repo / "tools" / "x.py").write_text("X = 2\n")
    try:
        lo.code_id(repo)
        stopped = False
    except SystemExit:
        stopped = True
    check("code id: an edited tools/ is refused", True, stopped)
    git("commit", "-q", "-am", "two")
    c2 = git("rev-parse", "HEAD")
    check("code id: another commit of tools/ is another id", True, id1 != lo.code_id(repo))
    try:
        lo.master_commit(repo)
        stopped = False
    except SystemExit as e:
        stopped = "on no commit of origin/master" in str(e)
    check("master commit: tools/ on no commit of origin/master: one clear line, nothing packed", True, stopped)
    git("update-ref", "refs/remotes/origin/master", c2)
    (repo / "notes.md").write_text("changed\n")
    git("commit", "-q", "-am", "puzzle-only, local")
    check("master commit: a local commit that leaves tools/ and vendor/ alone does not matter", c2, lo.master_commit(repo))
    git("checkout", "-q", "--detach", c2)
    (repo / "notes.md").write_text("elsewhere\n")
    git("commit", "-q", "-am", "later on master, tools unchanged")
    c3 = git("rev-parse", "HEAD")
    git("update-ref", "refs/remotes/origin/master", c3)
    git("checkout", "-q", "--detach", c2)
    check("master commit: master moved on without touching tools/: its tip has this tree's tools/", c3, lo.master_commit(repo))
    (repo / "tools" / "x.py").write_text("X = 3\n")
    git("commit", "-q", "-am", "master moves tools/ on")
    c4 = git("rev-parse", "HEAD")
    git("update-ref", "refs/remotes/origin/master", c4)
    git("checkout", "-q", "--detach", c2)
    check("master commit: master's tools/ moved on: the newest commit of master with this tree's tools/", c2, lo.master_commit(repo))

    # ---- the pinned commit: kept while the keys, packages and request shape stand, moved when one changes
    pst_ = d / "pin_state"
    real_pin = (lo.expectations, lo.pack_key, lo.master_commit, lo.git_out)
    calls_ = []
    cur_ = {"exp": exp, "pk": "pk1", "master": "1" * 40, "onmaster": True}

    def fake_git(tree, *args, **kw):
        if args[:1] == ("merge-base",) and not cur_["onmaster"]:
            raise sp_.CalledProcessError(1, "git")
        return ""
    lo.expectations = lambda paper=None: cur_["exp"]
    lo.pack_key = lambda: cur_["pk"]
    lo.master_commit = lambda tree=None, **k: calls_.append(cur_["master"]) or cur_["master"]
    lo.git_out = fake_git
    try:
        got1 = lo.pinned_commit(repo, pst_, "telegraph", 1.0)
        check("pinned commit: first time, master's commit is pinned and recorded", (("1" * 40, "no commit pinned yet"), ["1" * 40]), (got1, calls_))
        cur_["master"] = "2" * 40
        got2 = lo.pinned_commit(repo, pst_, "telegraph", 2.0)
        check("pinned commit: keys, packages and pack key the same: the pin stands, master is not even asked", (("1" * 40, None), 1), (got2, len(calls_)))
        for what, change, word in (("readKey", {"readKey": "newreadkey000"}, "readKey"), ("scanKey", {"scanKey": "newscankey000"}, "scanKey"),
                                   ("packages", {"versions": {"t": "6"}}, "t:")):
            cur_["exp"] = {**exp, **change}
            cur_["master"] = {"readKey": "3" * 40, "scanKey": "4" * 40, "packages": "5" * 40}[what]
            got = lo.pinned_commit(repo, pst_, "telegraph", 3.0)
            check(f"pinned commit: another {what}: the pin moves to master's commit", (cur_["master"], True), (got[0], word in got[1]))
            cur_["exp"] = exp
            cur_["master"] = "6" * 40
            lo.pinned_commit(repo, pst_, "telegraph", 3.5)  # back to the first keys: the pin moves again (it was made with the changed ones)
        cur_["pk"] = "pk2"
        cur_["master"] = "7" * 40
        got = lo.pinned_commit(repo, pst_, "telegraph", 4.0)
        check("pinned commit: the code that makes a request moved (pack_key): the pin moves", ("7" * 40, True), (got[0], "packKey" in got[1]))
        cur_["onmaster"] = False
        cur_["master"] = "8" * 40
        got = lo.pinned_commit(repo, pst_, "telegraph", 5.0)
        check("pinned commit: a pin no longer on origin/master moves", ("8" * 40, True), (got[0], "no longer on origin/master" in got[1]))
        check("pinned commit: the record is in the state folder", "8" * 40, json.loads((pst_ / "pinned.json").read_text())["commit"])
    finally:
        lo.expectations, lo.pack_key, lo.master_commit, lo.git_out = real_pin

    # ---- pack_pages: the shared writer; the pool's keys, bundle and order of files; the old call unchanged
    import ocr_remote as orr_
    saved = {n: sys.modules.get(n) for n in ("file_archive_org_puzzles", "ocr_remote", "scan_queue")}
    wrote = []
    sys.modules["file_archive_org_puzzles"] = types.SimpleNamespace(
        FILERS={"telegraph": "T"}, brief=lambda filer, rel, cache, **kw: None if rel.endswith("none") else
        ({"found": {"puzzles": []}, "ask": "a"}, b"tar-" + rel.encode(), {"ledger": "L", "ledgerSize": 1}))
    sys.modules["ocr_remote"] = types.SimpleNamespace(scan_request=lambda p: b"scan-" + p.name.encode())
    sys.modules["scan_queue"] = types.SimpleNamespace(when=lambda x: x)
    real_pp = (lo.expectations, lo.scan_ready, lo.strip_images, lo.write_atomic)
    lo.expectations = lambda paper=None: exp
    lo.scan_ready = lambda fa, paper, cache, rel, own: not rel.endswith("stale")
    lo.strip_images = lambda tar: (tar, [])

    def logging_write(path, data):
        wrote.append(Path(path).name)
        real_pp[3](path, data)
    lo.write_atomic = logging_write
    pages = [{"paper": "telegraph", "rel": "I/p1", "needs": []}, {"paper": "telegraph", "rel": "I/p2", "needs": ["I/n-stale"]},
             {"paper": "telegraph", "rel": "I/p3", "needs": []}, {"paper": "telegraph", "rel": "I/p4none", "needs": []}]
    a_ = types.SimpleNamespace(grid_first=False, compare=False)
    pin, pst = d / "pp_in", d / "pp_state"
    held_before = []
    seqs = iter(range(10, 99))
    try:
        names_, holds_, waiting_, new_ = lo.pack_pages(a_, pages, pin, pst, d, None, None, keyer=lo.pool_key,
                                                       extra={"commit": "c" * 40, "at": 7.0, "seq": lambda: next(seqs)}, before=lambda kind, paper, rel, key: held_before.append((kind, rel, sorted(wrote))))
        check("pack_pages (pool): a page with a stale scan asks for the scan and waits; the others are read (one is not due)", (3, 1), (new_, waiting_))
        k1 = lo.pool_key("read", "I/p1", exp)
        hd_ = lo.peek_header(pin / f"{k1}.req")
        check("pack_pages (pool): the request is named for its key, and says its commit, time and place in the order", (True, "c" * 40, 7.0, 10),
              ((pin / f"{k1}.req").exists(), hd_.get("commit"), hd_.get("at"), hd_.get("seq")))
        pend_ = json.loads((pst / "pending" / f"{k1}.json").read_text())
        check("pack_pages (pool): the record keeps the request's sha1, the time, the commit and seq", (hashlib.sha1(b"tar-I/p1").hexdigest(), 7.0, "c" * 40, 10),
              (pend_["sha1"], pend_["at"], pend_["commit"], pend_["seq"]))
        check("pack_pages (pool): the record is written before the request, and the hold before both",
              (f"{k1}.json", f"{k1}.req"), tuple(n for n in wrote if n.startswith(k1) and not n.endswith(".part"))[:2])
        check("pack_pages (pool): the hold callback ran before that page's files stood", [], [w for w in held_before if w[1] == "I/p1"][0][2])
        check("pack_pages: the hold keys are the pages and their stale scans", ["read|telegraph|I/p1", "read|telegraph|I/p2", "scan|telegraph|I/n-stale",
                                                                                   "read|telegraph|I/p3", "read|telegraph|I/p4none"], holds_)
        names2, _, _, new2 = lo.pack_pages(a_, pages, pin, pst, d, None, None, keyer=lo.pool_key, extra={"commit": "c" * 40, "at": 8.0, "seq": lambda: next(seqs)})
        check("pack_pages: asked again, requests that stand are not written again", 0, new2)
        pin2 = d / "pp_in2"
        _, _, _, new3 = lo.pack_pages(a_, pages, pin2, d / "pp_state2", d, None, None, failed=lambda k: k == "scan_I_n-stale", limit=2)
        check("pack_pages: a page the laptop failed on is left out; limit stops it; no keyer: the old plain key, no commit",
              (["read_I_p1.req", "read_I_p3.req"], None), (sorted(e.name for e in os.scandir(pin2)), lo.peek_header(pin2 / "read_I_p1.req").get("commit")))
        check("... and wrote two requests", 2, new3)
        pin3, pst3 = d / "pp_in3", d / "pp_state3"
        _, holds3, wait3, new4 = lo.pack_pages(a_, pages, pin3, pst3, d, None, None, keyer=lo.pool_key, scans_only=True,
                                               extra={"commit": "c" * 40, "at": 9.0, "seq": lambda: next(seqs)})
        sk_ = lo.pool_key("scan", "I/n-stale", exp)
        check("pack_pages (scans only): the stale scans only, no read; the hold is the scan's; the record says extra", (1, ["scan|telegraph|I/n-stale"], True),
              (new4, holds3, json.loads((pst3 / "pending" / f"{sk_}.json").read_text()).get("extra")))
        check("... and the scan request is the ordinary kind, to be collected as any scan", ("scan", [f"{sk_}.req"]),
              (lo.peek_header(pin3 / f"{sk_}.req")["kind"], sorted(e.name for e in os.scandir(pin3))))
    finally:
        lo.expectations, lo.scan_ready, lo.strip_images, lo.write_atomic = real_pp
        for n, m in saved.items():
            if m is None:
                sys.modules.pop(n, None)
            else:
                sys.modules[n] = m

    # ---- topup's choice of pages: not those held by another list, standing here, or in another batch
    home = d / "home"
    (home / ".cache" / "corpus_queue").mkdir(parents=True)
    peaks = {f"{k} telegraph GaleTelegraph1950UKEnglish": [1] * 5 for k in ("read", "scan")}
    (home / ".cache" / "corpus_queue" / "mem_peaks.json").write_text(json.dumps(peaks))
    share = d / "share"
    reads = []
    for i in range(1, 8):
        rel = f"GaleTelegraph1950UKEnglish/1950-01-0{i}"
        (share / "archive_org_editions" / rel).mkdir(parents=True)
        (share / "archive_org_editions" / rel / "pages.json").write_text("{}")
        reads.append({"paper": "telegraph", "rel": rel, "needs": [], "reason": "never read"})
    R = [u["rel"] for u in reads]
    other = d / "other_batch"
    (other / "in").mkdir(parents=True)
    (other / "out").mkdir()
    (other / "in" / f"{lo.key_of('read', R[2])}.req").write_text("")  # page 3: in another list
    (other / "in" / f"{lo.key_of('read', R[3])}.req").write_text("")
    (other / "out" / f"{lo.key_of('read', R[3])}.result").write_text("")  # page 4: that list has its result
    lh.write({f"read|telegraph|{R[1]}": 9e12, f"read|telegraph|{R[4]}": 9e12, f"scan|telegraph|{R[5]}": 9e12})  # page 2 and 5: held by another; 6's scan: not our page's
    ours_ = {f"read|telegraph|{R[4]}": {"req": "r", "at": 0}}  # ... but page 5's hold is this pool's own
    seen = {}
    real_pm = (lo.pack_pages, lo.plan_of, lo.queue_args, lo.running_units, lo.refuse_corpus, lo.read_json)
    ed_ = sys.modules.get("edition_queue")
    sys.modules["edition_queue"] = types.SimpleNamespace(load_caches=lambda: None)
    sys.modules["file_archive_org_puzzles"] = types.SimpleNamespace()
    lo.pack_pages = lambda *a, **k: seen.update(pages=[u["rel"] for u in a[1]], limit=k["limit"], keyer=k["keyer"], extra=k["extra"], scans_only=k.get("scans_only", False)) or ([], [], 0, 5)
    lo.plan_of = lambda path: [[], reads]
    lo.queue_args = lambda: (None, None)
    lo.running_units = lambda: set()
    lo.refuse_corpus = lambda fa, puzzles: None
    old_home = os.environ.get("HOME")
    os.environ["HOME"] = str(home)
    ours_file = d / "ours.json"
    pa = types.SimpleNamespace(share=str(share), reread=None, puzzles=None, plan="p", rel_re=r"GaleTelegraph19[345]\d", max_peak_mb=1200, window=400,
                               grid_first=False, skip_batch=[str(other)], hold_hours=6.0)
    try:
        standing_ = {"k": {"kind": "read", "rel": R[0]}, "s": {"kind": "scan", "rel": R[6]}}
        n = lo.pack_more(pa, pool, inp, state, repo, "9" * 40, standing_, ours_, ours_file, 9, 1.0, lh)
        check("pack_more: the plan's order, less a page standing here (a scan standing is no reason), held by another, or in another list",
              [R[3], R[4], R[6]], seen["pages"])
        ex_ = seen["extra"]
        check("pack_more: asks for the deficit, with the pool's keys and the commit given", (9, lo.pool_key, "9" * 40, 5), (seen["limit"], seen["keyer"], ex_["commit"], n))
        check("pack_more: the order numbers go up from the state's last, kept in the state folder", (1, 2, 2), (ex_["seq"](), ex_["seq"](), json.loads((state / "pool_seq.json").read_text())))
        scans_plan = [{"paper": "telegraph", "rel": r, "reason": "never scanned"} for r in R]
        lo.plan_of = lambda path: [scans_plan, []]
        seen.clear()
        lh.write({f"scan|telegraph|{R[1]}": 9e12, f"read|telegraph|{R[4]}": 9e12})
        n = lo.pack_more(pa, pool, inp, state, repo, "9" * 40, {"s": {"kind": "scan", "rel": R[6]}, "k": {"kind": "read", "rel": R[0]}}, {}, ours_file, 3, 1.0, lh,
                         scan_only=True)
        check("pack_more (scan only): the plan's scans in order, less a page standing here (scan or read), a scan or read held, one in another list",
              [R[3], R[5]], seen["pages"])
        check("... packed through the same writer, scans only", (3, True), (seen["limit"], seen["scans_only"]))
    finally:
        (lo.pack_pages, lo.plan_of, lo.queue_args, lo.running_units, lo.refuse_corpus, lo.read_json) = real_pm
        if ed_ is None:
            sys.modules.pop("edition_queue", None)
        else:
            sys.modules["edition_queue"] = ed_
        if saved["file_archive_org_puzzles"] is None:
            sys.modules.pop("file_archive_org_puzzles", None)
        else:
            sys.modules["file_archive_org_puzzles"] = saved["file_archive_org_puzzles"]
        if old_home is None:
            del os.environ["HOME"]
        else:
            os.environ["HOME"] = old_home

    # ---- topup works only in a folder it made
    old_batch = d / "old_batch"
    (old_batch / "in").mkdir(parents=True)
    (old_batch / "in" / "read_X.req").write_text("")
    try:
        lo.cmd_topup(types.SimpleNamespace(pool=str(old_batch), state=str(d / "ob_state"), share=None))
        refused = False
    except SystemExit as e:
        refused = "not a pool made by topup" in str(e)
    check("topup refuses a folder that holds requests and no pool.json (an older batch), and leaves them", (True, True), (refused, (old_batch / "in" / "read_X.req").exists()))

    # ---- topup makes in/ and out/ (and the state folder) when they are missing
    newpool, ran_ = d / "newpool", []
    real_tp = lo.topup_pass
    lo.topup_pass = lambda *a, **k: ran_.append(1) or 0
    try:
        lo.cmd_topup(types.SimpleNamespace(pool=str(newpool), state=str(d / "newstate"), share=None))
    finally:
        lo.topup_pass = real_tp
    check("topup: in/ and out/ are made when missing, the pool is marked, the pass runs", (True, True, True, [1]),
          ((newpool / "in").is_dir(), (newpool / "out").is_dir(), (newpool / "pool.json").exists(), ran_))

    # ---- one pass of topup
    tp, tin, tout, tstate = d / "tp", d / "tp" / "in", d / "tp" / "out", d / "tp_state"
    for x in (tin, tout):
        x.mkdir(parents=True)
    (tstate / "pending").mkdir(parents=True)
    (tstate / "done").mkdir()

    def treq(kind, rel, expect, at):
        k = lo.pool_key(kind, rel, expect)
        (tstate / "pending" / f"{k}.json").write_text(json.dumps({"key": k, "kind": kind, "paper": "telegraph", "rel": rel, "expect": expect, "at": at, "commit": "e" * 40}))
        (tin / f"{k}.req").write_bytes(b"r")
        return k
    old = {**exp, "readKey": "oldoldold000"}
    r_old1, r_old2, s_cur, r_cur, r_ans, r_done = (treq("read", "I/a1", old, 100.0), treq("read", "I/a2", old, 101.0), treq("scan", "I/a3", exp, 102.0),
                                                   treq("read", "I/a4", exp, 103.0), treq("read", "I/a5", exp, 104.0), treq("read", "I/a6", exp, 105.0))
    (tout / f"{r_ans}.result").write_bytes(b"x" * 20)
    (tstate / "done" / f"{r_done}.json").write_text("{}")
    lh.write({})
    lh.add([f"read|telegraph|I/a{i}" for i in (1, 2, 4, 5)] + ["scan|telegraph|I/a3", "read|telegraph|I/zz"], 1)
    (tstate / "pool_holds.json").write_text(json.dumps({**{f"read|telegraph|I/a{i}": {"req": r, "at": 1.0} for i, r in ((1, r_old1), (2, r_old2), (4, r_cur), (5, r_ans))},
                                                         "scan|telegraph|I/a3": {"req": s_cur, "at": 1.0}, "read|telegraph|I/gone": {"req": "read_gone_x", "at": 1.0}}))
    lh.add(["read|telegraph|I/gone"], 1)
    asked = []
    real_t = (lo.code_id, lo.expectations, lo.pack_more, lo.pinned_commit, lo.listing)

    def fake_pinned(tree, state_, paper, now):
        lo.write_atomic(Path(state_) / "pinned.json", json.dumps({"commit": "p" * 40}).encode())
        return "p" * 40, None
    lo.code_id = lambda tree=None: "f" * 12
    lo.expectations = lambda paper=None: exp
    lo.pinned_commit = fake_pinned
    lo.pack_more = lambda *a, **k: asked.append(a[9]) or 0
    ta = types.SimpleNamespace(target=5, away_hours=8.0, probe=2, check_hours=1.0, min_batch=2, hold_hours=6.0)
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            lo.topup_pass(ta, tp, tin, tout, tstate, lh)
        check("topup: requests made by other reading code are withdrawn (marker, no file), current ones stay", (True, True, False, False),
              ((tstate / "withdrawn" / f"{r_old1}.json").exists(), (tstate / "withdrawn" / f"{r_old2}.json").exists(), (tin / f"{r_old1}.req").exists(), (tin / f"{r_old2}.req").exists()))
        check("topup: a collected request's file is removed; a standing and an answered one stay", (False, True, True, True),
              ((tin / f"{r_done}.req").exists(), (tin / f"{r_cur}.req").exists(), (tin / f"{s_cur}.req").exists(), (tin / f"{r_ans}.req").exists()))
        check("topup: packs the deficit (target 5 less 2 standing)", [3], asked)
        check("topup: holds the standing and the answered-not-collected pages, releases the withdrawn and the gone, leaves a hold not its own",
              sorted(["read|telegraph|I/a4", "read|telegraph|I/a5", "scan|telegraph|I/a3", "read|telegraph|I/zz"]), sorted(lh.load()))
        check("topup: remembers the holds it keeps, with the request each is for", {"read|telegraph|I/a4": r_cur, "read|telegraph|I/a5": r_ans, "scan|telegraph|I/a3": s_cur},
              {k: v["req"] for k, v in json.loads((tstate / "pool_holds.json").read_text()).items()})
        asked.clear()
        # one cut-short listing of in/: the requests the last pass knew are found by stat; nothing withdrawn, no hold released
        before_holds = sorted(lh.load())
        real_listing = lo.listing
        lo.listing = lambda f, suf: {} if Path(f) == tin else real_listing(f, suf)
        lo.expectations = lambda paper=None: 1 / 0
        ta.target = 3
        with contextlib.redirect_stdout(buf):
            lo.topup_pass(ta, tp, tin, tout, tstate, lh)
        lo.listing = real_listing
        check("topup: a listing of in/ cut to nothing: no request removed, no hold released, nothing packed", (before_holds, [], 3),
              (sorted(lh.load()), asked, len(real_listing(tin, ".req"))))
        ta.target = 5
        asked.clear()
        lo.listing = lambda f, suf: {} if Path(f) == tin else real_listing(f, suf)
        lo.expectations = lambda paper=None: exp
        lo.code_id = lambda tree=None: "e" * 12
        with contextlib.redirect_stdout(buf):
            lo.topup_pass(ta, tp, tin, tout, tstate, lh)
        lo.listing = real_listing
        check("topup: a full pass on a cut listing asks for the deficit of what it knows (2 standing, the rest found by stat), not the whole target", [3], asked)
        check("... and every hold is still there", before_holds, sorted(lh.load()))
        asked.clear()
        lo.expectations = lambda paper=None: 1 / 0  # a quiet pass checks no key
        ta.target = 3
        with contextlib.redirect_stdout(buf):
            lo.topup_pass(ta, tp, tin, tout, tstate, lh)
        check("topup: a pass with the code unmoved and less than --min-batch to add checks nothing and packs nothing", [], asked)
        # cut-short listings of out/ in two passes: no result seen, but a stat finds the answer, so the laptop is not away
        lo.listing = lambda f, suf: {} if Path(f) == tout else real_listing(f, suf)
        ta.probe = 1
        for _ in range(2):
            with contextlib.redirect_stdout(buf):
                lo.topup_pass(ta, tp, tin, tout, tstate, lh)
        lo.listing = real_listing
        ta.probe = 2
        check("topup: two cut listings of out/ in a row withdraw nothing", True, all((tin / f"{k}.req").exists() for k in (r_cur, s_cur, r_ans)))
        lo.code_id = lambda tree=None: "9" * 12
        lo.expectations = lambda paper=None: exp
        with contextlib.redirect_stdout(buf):
            lo.topup_pass(ta, tp, tin, tout, tstate, lh)
        check("topup: the code moved: checked again, packs the deficit", [1], asked)
        # the laptop away: the pool is cut to the probe, the oldest kept
        asked.clear()
        for k, p in ((r_cur, 1.0), (s_cur, 2.0)):
            row = json.loads((tstate / "pending" / f"{k}.json").read_text())
            (tstate / "pending" / f"{k}.json").write_text(json.dumps({**row, "at": p}))
        extra_ = treq("read", "I/a7", exp, 3.0)
        for e in os.scandir(tout):
            os.unlink(e.path)
        ta.probe = 2
        with contextlib.redirect_stdout(buf):
            lo.topup_pass(ta, tp, tin, tout, tstate, lh)
        check("topup: no result for 8 h seen once: to be confirmed by the next pass, nothing withdrawn", 4, len(lo.listing(tin, ".req")))
        with contextlib.redirect_stdout(buf):
            lo.topup_pass(ta, tp, tin, tout, tstate, lh)
        left = sorted(lo.listing(tin, ".req"))
        check("topup: no result for 8 h in two passes: only the --probe oldest stay, the rest withdrawn and their holds released", sorted([r_cur, s_cur]), left)
        check("... a withdrawn page's hold is released", False, "read|telegraph|I/a5" in lh.load())
    finally:
        lo.code_id, lo.expectations, lo.pack_more, lo.pinned_commit, lo.listing = real_t


# plan files: the handoff plan has more lines after the first
(tmp / "plan1").write_text(json.dumps({"plan": [[1], [2]]}) + "\nmore\n")
(tmp / "plan2").write_text(json.dumps({"plan": [[1], [2]]}, indent=1))
check("the plan is the first line of the file, or else the whole file", ([[1], [2]], [[1], [2]]), (lo.plan_of(tmp / "plan1"), lo.plan_of(tmp / "plan2")))
check("pick_list leaves out what `skip` says", ["GaleTelegraph1950UKEnglish/a"], [u["rel"] for u in lo.pick_list(
    [{"paper": "telegraph", "rel": "GaleTelegraph1950UKEnglish/a", "reason": "never read"}, {"paper": "telegraph", "rel": "GaleTelegraph1950UKEnglish/b", "reason": "never read"}],
    lambda rel: True, set(), {"read telegraph GaleTelegraph1950UKEnglish": [1], "scan telegraph GaleTelegraph1950UKEnglish": [1]}, 5, r"GaleTelegraph19[345]\d", 1200,
    skip=lambda u: u["rel"].endswith("b"))])
check("pick_list for scans: any reason, the scan's memory only", ["GaleTelegraph1950UKEnglish/a"], [u["rel"] for u in lo.pick_list(
    [{"paper": "telegraph", "rel": "GaleTelegraph1950UKEnglish/a", "reason": "scan stale"}], lambda rel: True, set(),
    {"scan telegraph GaleTelegraph1950UKEnglish": [1]}, 5, r"GaleTelegraph19[345]\d", 1200, reason="", kinds=("scan",))])
check("extras: the standing scan-only requests are the ones flagged", {"b"}, lo.extras_of({"a": {"kind": "scan"}, "b": {"kind": "scan", "extra": True}}))
check("extras wanted: model off, 200 wanted, 150 standing: 50; model on: none; a gap under min-batch: none", (50, 0, 0),
      (lo.extras_wanted(150, 200, 4, False), lo.extras_wanted(150, 200, 4, True), lo.extras_wanted(198, 200, 4, False)))
pool_tests()

sys.exit(1 if fails else 0)
