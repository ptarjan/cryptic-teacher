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

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")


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
src = (REPO / "tools" / "rank_picker.py").read_text()  # the walk is _RankPicker's, moved out of edition_queue.py
check("the queue's walk asks the hold before it starts a unit", True,
      "if laptop_hold.held(u):" in src and src.index("if laptop_hold.held(u):") > src.index("def walk(self):"))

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

sys.exit(1 if fails else 0)
