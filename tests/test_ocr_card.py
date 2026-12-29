# tools/ocr_gpu.py's card server: a run it takes comes back byte for byte; anything else (too big or small, busy,
# another version or model file, a server gone mid-answer) is the unit's own CPU run at once; a voice talk ends the
# process that holds the card at once, and no new one starts until the talk is over. No card, no onnxruntime, no model.
#
#     python3 tests/test_ocr_card.py
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import types
from pathlib import Path

import numpy as np

import _path  # puts tools/ on sys.path

os.environ["CT_GPU_BOX"] = tempfile.mkdtemp(prefix="ocr_card_")
os.environ["CT_TALK"] = os.path.join(os.environ["CT_GPU_BOX"], "d", "voice-talk")
import ocr_gpu as G
import ocr_parallel

tmp = Path(os.environ["CT_GPU_BOX"])
(tmp / "d").mkdir()
TOOLS = Path(_path.__file__).resolve().parent.parent / "tools"

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        fails += 1
        print(f"FAIL {what}: expected {want!r}, got {got!r}")


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def listen(server):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    sock.listen(16)
    threading.Thread(target=server.accept, args=(sock,), daemon=True).start()
    return sock.getsockname()[1]


REC, DET = "ch_PP-OCRv4_rec_infer.onnx", "ch_PP-OCRv4_det_infer.onnx"
for name in (REC, DET):
    (tmp / name).write_bytes(name.encode())
MODELS = {name: G.model_hash(str(tmp / name)) for name in (REC, DET)}


class Session:
    def __init__(self, name, providers=("CPUExecutionProvider",)):
        self._model_path, self.providers = str(tmp / name), list(providers)

    def get_providers(self):
        return self.providers

    def get_outputs(self):
        return [types.SimpleNamespace(name="out")]

    def run(self, output_names, input_feed, run_options=None):
        return ["cpu"]


def card_run(name, x):
    time.sleep(0.005)  # a run takes time
    return [(x.mean(axis=1) * np.float32(1 / 3)).astype(np.float32)]


def quick():
    return G.Pacer(ramp=0, wind=0, stop=0)  # no climb: these checks are not about the load


MIN_CARD_S = G.MIN_CARD_S
G.MIN_CARD_S = 0.05  # the checks below send small inputs: the floor has its own


def batch(w=320, n=2):
    return np.random.default_rng(w + n).random((n, 3, 48, w), dtype=np.float32)


rec = Session(REC)
server = G.CardServer(card_run, MODELS, pacer=quick(), off=lambda: None, duty=lambda: 1.0)
client = G.Sessions("127.0.0.1", listen(server))
G.USE.write_text(json.dumps({"host": "127.0.0.1"}))
x = batch()
got = client.run(rec, ["out"], {"x": x})
check("a run is the card's answer byte for byte", card_run(REC, x)[0].tobytes(), got and got[0].tobytes())
check("its shape kept", (2, 48, 320), got and got[0].shape)
big = batch(1800, 6)
check("a wide batch too", card_run(REC, big)[0].tobytes(), client.run(rec, None, {"x": big})[0].tobytes())
check("one short word stays on the CPU", None, client.run(rec, None, {"x": batch(96, 1)}))
G.MIN_CARD_S, small = MIN_CARD_S, G._STATS["small"]
check("an input the unit reads itself in under MIN_CARD_S is not sent", None, client.run(rec, None, {"x": x}))
check("and is counted", 1, G._STATS["small"] - small)
check("the commonest batch, 6 lines of 320, is sent", True, client.run(rec, None, {"x": batch(320, 6)}) is not None)
check("a longer one is sent", True, client.run(rec, None, {"x": batch(900, 6)}) is not None)
G.MIN_CARD_S = 0.05
check("past the recogniser's widest stays on the CPU", None, client.run(rec, None, {"x": batch(2100, 6)}))
check("past the detector's largest stays on the CPU", None,
      client.run(Session(DET), None, {"x": np.zeros((1, 3, 2100, 2100), np.float32)}))
check("another model stays on the CPU", None, client.run(Session("cls.onnx"), None, {"x": x}))
check("run options stay on the CPU", None, client.run(rec, None, {"x": x}, object()))
check("a session not on the CPU is left alone", None,
      client.run(Session(REC, ["CUDAExecutionProvider"]), None, {"x": x}))



def queued(n, w=640):
    """n requests waiting in the server, none of which another can join (each of its own width)."""
    return [{"name": REC, "shape": [2, 3, 48, w + 8 * k]} for k in range(n)]


class Held(G.CardServer):
    """The server with `others` standing before every new request."""
    others = []

    def ahead(self, job):
        self.waiting, was = self.others + self.waiting, self.waiting
        try:
            return super().ahead(job)
        finally:
            self.waiting = was


server.__class__ = Held
server.others = queued(G.CARD_QUEUE)
check("a full queue leaves the run to the CPU at once", (None, "busy"), (client.run(rec, None, {"x": x}), client.why))
server.others = []
check("and asks again the next time", True, client.run(rec, None, {"x": x}) is not None)

# A unit is told busy when its turn would come after its own run would end.
own = G.CPU_S_PER_MPX[REC] * 2 * 48 * 320 / 1e6  # what the unit says its processor would take
server.others, server.run_avg = queued(2), own
before = server.stats()["late"]
check("a turn later than the unit's own run is busy", (None, "busy"), (client.run(rec, None, {"x": x}), client.why))
check("and counted as a long wait", 1, server.stats()["late"] - before)
server.run_avg = own / 10
check("a sooner one is taken", True, client.run(rec, None, {"x": x}) is not None)
server.others, server.run_avg = [], own * 9
check("an idle card takes it whatever the average", True, client.run(rec, None, {"x": x}) is not None)
check("and the average follows the run just made", True, own * 7 < server.run_avg < own * 8)
server.run_avg = 0.0
(tmp / "d" / "voice-talk").touch()
client.talk = (-1.0, False)
check("in a talk the unit does not ask", (None, "off"), (client.run(rec, None, {"x": x}), client.why))
os.utime(tmp / "d" / "voice-talk", (time.time() - G.TALK_HOLD - 5,) * 2)
client.talk = (-1.0, False)
check("after the talk it does", True, client.run(rec, None, {"x": x}) is not None)
server.version = "other"
check("a server of another version is not used", (None, "absent"), (client.run(rec, None, {"x": x}), client.why))
server.version = G.VERSION
client.down_until = 0
server.models = {REC: "0" * 12}
check("another model file is refused", (None, "refused"), (client.run(rec, None, {"x": x}), client.why))
check("and not sent again", None, client.plan(rec, None, {"x": x}, None))
server.models = MODELS
client.refused.clear()


def broken(name, x):
    raise RuntimeError("Failed to allocate memory")


server.run = broken
check("a run past the arena's limit is the CPU's", (None, "refused"), (client.run(rec, None, {"x": x}), client.why))
server.run = card_run
check("the server goes on serving after it", True, client.run(rec, None, {"x": x}) is not None)
server.off = lambda: "voice talk"
check("a server switched off runs nothing", (None, "absent"), (client.run(rec, None, {"x": x}), client.why))
client.down_until = 0
check("no server: the CPU at once", None, G.Sessions("127.0.0.1", free_port()).run(rec, None, {"x": x}))

# install_sessions: nothing without use.json; with it onnxruntime's run goes to the card and falls back.
G.USE.unlink()
fake = types.ModuleType("onnxruntime")


class Inference(Session):
    pass


fake.InferenceSession = Inference
sys.modules["onnxruntime"] = fake
plain = Inference.run
G.install_sessions()
check("without use.json nothing is patched", plain, Inference.run)
G.USE.write_text(json.dumps({"host": "127.0.0.1", "port": listen(G.CardServer(card_run, MODELS, pacer=quick(),
                                                                             off=lambda: None, duty=lambda: 1.0))}))
made = G.install_sessions()
check("with it a run goes to the card", card_run(REC, x)[0].tobytes(), Inference(REC).run(None, {"x": x})[0].tobytes())
check("what the card does not take runs as before", ["cpu"], Inference(REC).run(None, {"x": batch(96, 1)}))
check("installed once", True, G.install_sessions() is made)


class Wrapped:  # RapidOCR's own session class: the batch's lines are shared between threads where cores are idle
    def __init__(self):
        self.session = Inference(REC)

    def __call__(self, rows):
        shapes.append(rows.shape)
        return [rows.mean(axis=1)]


shapes = []
ocr_parallel.install_rows(Wrapped)
take, ocr_parallel.take = ocr_parallel.take, lambda want: [os.open(os.devnull, os.O_RDONLY) for _ in range(want)]
six = batch(320, 6)
G.MIN_CARD_S = MIN_CARD_S
check("a batch goes to the card in one piece", (card_run(REC, six)[0].tobytes(), []),
      (Wrapped()(six)[0].tobytes(), shapes))
Wrapped()(batch(320, 2))
check("one under the floor is split as before", [(1, 3, 48, 320)] * 2, shapes)
shapes.clear()
made.talk = (time.monotonic() + 60, True)
Wrapped()(six)
check("and so is any while the card is off", 6, sum(s[0] for s in shapes) if len(shapes) > 1 else None)
G.MIN_CARD_S, ocr_parallel.take = 0.05, take
G.USE.unlink()
made.talk = (-1.0, False)
check("use.json gone: every unit is back on its CPU", ["cpu"], Inference(REC).run(None, {"x": x}))
G.USE.write_text(json.dumps({"host": "127.0.0.1"}))


# The load: a slow climb to the cap, held through a short dry spell, then a slow fall; no long gap while warm.
class Clock:
    t = 100.0

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += s


def run_for(p, c, seconds, cap=0.5, asked=True, stopping=False):
    for _ in range(int(seconds * 10)):
        c.t += 0.1
        if asked:
            p.request()
        p.move(cap, stopping)
    return round(p.level, 2)


c = Clock()
p = G.Pacer(ramp=100, wind=10, stop=4, clock=c.now, sleep=c.sleep)
check("nothing asked: no load", 0.0, run_for(p, c, 5, asked=False))
check("half way up the climb half the cap", 0.25, run_for(p, c, 50))
check("then the cap", 0.5, run_for(p, c, 60))
check("a higher cap is climbed to, not jumped to", 0.55, run_for(p, c, 5, cap=1.0))
run_for(p, c, 30)
check("a short dry spell changes nothing", 0.5, run_for(p, c, G.WARM_S - 1, asked=False))
run_for(p, c, 1, asked=False)
check("a long one falls slowly", True, abs(run_for(p, c, 5, asked=False) - 0.25) <= 0.02)
check("to nothing", 0.0, run_for(p, c, 6, asked=False))
run_for(p, c, 120)
check("a normal stop winds down", 0.25, run_for(p, c, 2, stopping=True))
check("and ends", 0.0, run_for(p, c, 3, stopping=True))
p.level = 0.5
p.after(0.05)
check("half load: as long idle as busy", 0.05, round(p.next_at - c.t, 3))
p.level = 0.1
p.after(5)
check("no gap over MAX_GAP_S", G.MAX_GAP_S, round(p.next_at - c.t, 3))
p.level = 1.0
p.after(0.02)
check("short runs at full load still start MIN_PERIOD_S apart", round(G.MIN_PERIOD_S - 0.02, 3),
      round(p.next_at - c.t, 3))
p.after(0.3)
check("long ones follow at once", 0.0, round(p.next_at - c.t, 3))

kept = G.USE.read_text()
G.USE.unlink()
check("no use.json: the gentlest", G.GENTLEST, G.load_cap())
for bad in ({}, {"load": 2}, {"load": 0}, {"load": "1"}, {"load": True}, {"load": float("nan")}):
    G.USE.write_text(json.dumps(bad))
    check(f"{bad}: the gentlest", G.GENTLEST, G.load_cap())
G.USE.write_text(json.dumps({"load": 0.4}))
check("a cap as set", 0.4, G.load_cap())
G.USE.write_text(kept)

# Waiting requests of one recogniser and one width are one run, each answered with its own lines.
def job(n, w, name=REC):
    return {"name": name, "shape": [n, 3, 48, w]}


first, other, second, det = job(6, 320), job(6, 328), job(2, 320), job(1, 320, DET)
waiting = [first, det, other, second, job(1, 320, "en_PP-OCRv5_rec_mobile_infer.onnx")]
check("the next run takes the first and those of its width", [first, second], G.CardServer.take_run(waiting))
check("the rest keep their order", [det, other], waiting[:2])
check("detector pages are never joined", 1, len(G.CardServer.take_run([det, job(1, 320, DET)])))
check("nor past the widest input", G.REC_COLUMNS // (6 * 320), len(G.CardServer.take_run([job(6, 320) for _ in range(9)])))
gate, runs = threading.Event(), []


def held_run(name, a):
    runs.append(a.shape)
    gate.wait(5)
    return card_run(name, a)


joining = G.CardServer(held_run, MODELS, pacer=quick(), off=lambda: None, duty=lambda: 1.0)
client = G.Sessions("127.0.0.1", listen(joining))
inputs = [batch(640, 3), batch(320, 6), batch(320, 2), batch(328, 4)]
answers = {}
asks = []
for k, a in enumerate(inputs):
    asks.append(threading.Thread(target=lambda k=k, a=a: answers.update({k: client.run(rec, None, {"x": a})})))
    asks[-1].start()
    until = time.monotonic() + 5
    while joining.inside < k + 1 and time.monotonic() < until:
        time.sleep(0.01)
check("a request that joins one waiting has only the run before it", 1, joining.ahead(job(1, 320)))
check("one that cannot stands behind them all", 3, joining.ahead(job(1, 400)))
gate.set()
for one in asks:
    one.join()
check("four requests, three runs", [(3, 3, 48, 640), (8, 3, 48, 320), (4, 3, 48, 328)], runs)
check("each has its own lines byte for byte", [card_run(REC, a)[0].tobytes() for a in inputs],
      [answers[k][0].tobytes() for k in range(4)])
check("the counts say so", (3, 1), (joining.stats()["runs"], joining.stats()["joined"]))
check("a shape that is not the data's is refused", "refuse", next(iter(joining.answer(
    {"v": G.VERSION, "model": REC, "sha": MODELS[REC], "shape": [2, 3, 48, 320]}, bytearray(8))[0])))

# With nothing asked the card idles; a normal stop takes nothing new.
runs = []
idle = G.CardServer(lambda n, a: runs.append(a.shape) or card_run(n, a), MODELS, pacer=quick(), off=lambda: None,
                    duty=lambda: 0.5)
client = G.Sessions("127.0.0.1", listen(idle))
got = client.run(rec, None, {"x": x})
time.sleep(0.5)
check("the answer is the request's own", card_run(REC, x)[0].tobytes(), got[0].tobytes())
check("one request is one run", [(2, 3, 48, 320)], runs)
line = idle.line()
check("the interval line counts it", True, all(w in line for w in ("requests 1 in 1 runs", "rec n=2 x1", "cap 0.5")))
idle.stopping = True
check("winding down, a new request is the CPU's", (None, "busy"), (client.run(rec, None, {"x": x}), client.why))
time.sleep(0.3)
check("and the load has ended", 0.0, idle.pacer.level)

# The arenas: kept between runs while there is room, given back without it.
calls, may = [], [True]


def raw(name, a, shrinking):
    calls.append((name, a.shape, shrinking))
    if not shrinking and a.shape[0] == 5:
        raise RuntimeError("Failed to allocate memory")
    return card_run(name, a)


arenas = G.Arenas(raw, lambda: may[0])
arenas(REC, x)
arenas(DET, x)
check("with room a run keeps its arena", ([False, False], True), ([c[2] for c in calls], arenas.last_kept))
may[0], calls[:] = False, []
arenas(REC, x)
check("without it every kept arena gives back, then the run does",
      [(REC, (1, 3, 48, 32), True), (DET, (1, 3, 32, 32), True), (REC, x.shape, True)],
      sorted(calls[:2], key=lambda c: c[0] != REC) + calls[2:])
check("and nothing is left to give", (set(), False), (arenas.kept, arenas.last_kept))
may[0], calls[:] = True, []
five = batch(n=5)
check("a run that fails with arenas kept is run again without", card_run(REC, five)[0].tobytes(),
      arenas(REC, five)[0].tobytes())
check("after giving back", [(five.shape, False), ((1, 3, 48, 32), True), (five.shape, True)],
      [(c[1], c[2]) for c in calls])
use = tmp / "keep.json"
mem = {"used_mb": 21000, "free_mb": 3000, "base_mb": 20000}
check("room with memory free", True, G.room(mem, use))
check("none while the card is near full", False, G.room({**mem, "free_mb": G.KEEP_FREE_MB - 1}, use))
check("none past our rise", False, G.room({**mem, "used_mb": 20001 + G.KEEP_RISE_MB}, use))
check("none before the first sample", False, G.room({}, use))
use.write_text(json.dumps({"keep": False}))
check("none when switched off", False, G.room(mem, use))

# The server gives the arenas back after RELEASE_S without a request, and counts the runs that kept theirs.
may[0], calls[:] = True, []
held = G.CardServer(G.Arenas(raw, lambda: may[0]), MODELS, pacer=quick(), off=lambda: None, duty=lambda: 1.0)
check("a kept run is the card's answer", card_run(REC, x)[0].tobytes(),
      G.Sessions("127.0.0.1", listen(held)).run(rec, None, {"x": x})[0].tobytes())
time.sleep(0.3)
check("and counted", (1, 1), (held.stats()["kept"], held.stats()["runs"]))
check("kept while requests are recent", {REC}, held.run.kept)
held.ran_at -= G.RELEASE_S
time.sleep(0.4)
check("given back after a while without", (set(), True), (held.run.kept, calls[-1][2]))

# The memory budget.
w = G.Watch(19000, {})
check("within budget", None, w.sample("21900, 2500, 180.5"))
over = [w.sample("22200, 2200, 190.0") for _ in range(3)]
check("over 3 GB three samples running ends the worker", (None, None, True), (over[0], over[1], "3072" in over[2]))
check("card nearly full ends it at once", True, "free" in (G.Watch(19000, {}).sample("19100, 120, [N/A]") or ""))
check("the peaks are kept", (3200, 190.0), (w.memory["peak_rise_mb"], w.memory["power_max_w"]))

# The gate.
G.OCR_OFF_UNTIL = tmp / "off_until"
os.utime(tmp / "d" / "voice-talk", (time.time() - G.TALK_HOLD - 5,) * 2)
now = time.time()
check("a game the probe sees", "game: playing Wow", G.gate_why((now, "game: playing Wow"), now))
check("open", None, G.gate_why((now, None), now))
check("a stale probe is no permission", True, bool(G.gate_why((now - 120, None), now)))
G.OCR_OFF_UNTIL.write_text(str(now + 60))
check("OCR off at Paul's request", True, bool(G.gate_why((now, None), now)))
G.OCR_OFF_UNTIL.unlink()
(tmp / "d" / "voice-talk").touch()
check("a talk", "voice talk", G.gate_why((now, None), now))
os.utime(tmp / "d" / "voice-talk", (time.time() - G.TALK_HOLD - 5,) * 2)
G.GATE.unlink(missing_ok=True)
check("no gate: the card stays off", True, "gate" in G.card_off())
G.write_gate(None)
check("a fresh open gate", None, G.card_off())
G.CARD_OFF.touch()
check("BOX/off winds down", (True, True), ("switched off" in G.card_off(), G.soft(G.card_off())))
(tmp / "d" / "voice-talk").touch()
check("a talk while switched off still ends at once", ("voice talk", False), (G.card_off(), G.soft(G.card_off())))
os.utime(tmp / "d" / "voice-talk", (time.time() - G.TALK_HOLD - 5,) * 2)
G.CARD_OFF.unlink()

# The real supervisor and worker() processes (CUDA, the card's memory and nvidia-smi stood in): a talk that starts
# while a run is in flight ends the worker at once, the waiting unit reads on its CPU, and none starts until it is over.
smi = tmp / "nvidia-smi"
smi.write_text('#!/bin/sh\nwhile :; do echo "19000, 5000, 100" || exit; sleep 0.1; done\n')
smi.chmod(0o755)
PORT = free_port()
stand = tmp / "stand.py"
stand.write_text(f'''import sys, time
sys.path.insert(0, {str(TOOLS)!r})
import ocr_gpu as G
def run(name, x):
    time.sleep(max(0.01, float(x[0, 0, 0, 0])))
    return [x[:, 0]]
G.Pacer.__init__.__defaults__ = (0.5, 60, 1.5, time.monotonic, time.sleep)  # climb 0.5 s, stop 1.5 s
G.card_sessions = lambda paths, memory: ({MODELS!r}, run)
G.model_paths = lambda: {{}}
G.card_memory = lambda: (19000, 5000)
G.smi = lambda: {str(smi)!r}
G.CARD_PORT = {PORT}
G.worker()
''')
os.environ["CT_GPU_BIND"] = "127.0.0.1"
keep_open = threading.Event()


def keep_gate():
    while not keep_open.wait(0.5):
        G.write_gate(None)


threading.Thread(target=keep_gate, daemon=True).start()
G.write_gate(None)
spawned = []


def spawn():
    spawned.append(subprocess.Popen([sys.executable, str(stand)]))
    return spawned[-1]


sup = G.Supervisor(spawn, memory=lambda: (19000, 3000))
sup.step()
check("under 4 GB free no worker starts", 0, len(spawned))
sup = G.Supervisor(spawn, memory=lambda: (19000, 5000))
sup.step()
check("with 4 GB free one does", 1, len(spawned))


def up():
    for _ in range(200):
        try:
            socket.create_connection(("127.0.0.1", PORT), timeout=1).close()
            return True
        except OSError:
            time.sleep(0.1)
    return False


check("and serves", True, up())
client = G.Sessions("127.0.0.1", PORT)
slow = np.full((1, 3, 48, 640), 0.0, np.float32)
check("a run through the real worker", True, client.run(rec, None, {"x": slow}) is not None)
slow = np.full((1, 3, 48, 640), 10.0, np.float32)
answer = {}
t = threading.Thread(target=lambda: answer.update(got=client.run(rec, None, {"x": slow}), at=time.monotonic()))
t.start()
time.sleep(0.5)
touched = time.monotonic()
(tmp / "d" / "voice-talk").touch()
try:
    spawned[0].wait(timeout=5)
    left = time.monotonic() - touched
except subprocess.TimeoutExpired:
    left = None
t.join(timeout=5)
check("the talk ends the worker within a second, its run unfinished", True, left is not None and left < 1)
check("the waiting unit goes to its CPU at once", (True, None),
      ("at" in answer and answer["at"] - touched < 1.5, answer.get("got", "no answer")))
for _ in range(5):
    sup.step()
    time.sleep(0.1)
check("no new worker during the talk", 1, len(spawned))
os.utime(tmp / "d" / "voice-talk", (time.time() - G.TALK_HOLD - 5,) * 2)
sup.next_at = 0
sup.step()
sup.step()
check("one again after it", 2, len(spawned))
check("which serves", True, up())


def warm():
    client = G.Sessions("127.0.0.1", PORT)
    ok = client.run(rec, None, {"x": np.zeros((1, 3, 48, 640), np.float32)}) is not None
    time.sleep(1)  # up the climb
    return ok


def gone():
    began = time.monotonic()
    while spawned[-1].poll() is None and time.monotonic() - began < 8:
        sup.step()
        time.sleep(0.05)
    sup.step()
    return spawned[-1].poll(), time.monotonic() - began > 1


check("warmed", True, warm())
G.CARD_OFF.touch()
check("BOX/off: it winds down, then leaves by itself", ((0, True), None), (gone(), sup.child))
G.CARD_OFF.unlink()
G.write_gate(None)
sup.next_at = 0
sup.step()
check("and again", (True, True), (up(), warm()))
began = time.monotonic()
sup.leave()
check("SIGTERM winds down too", (0, True), (spawned[-1].returncode, time.monotonic() - began > 1))
keep_open.set()

sys.exit(1 if fails else 0)
