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
os.environ.pop("CT_GPU_DUTY", None)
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
    return [(x.mean(axis=1) * np.float32(1 / 3)).astype(np.float32)]


def batch(w=320, n=2):
    return np.random.default_rng(w + n).random((n, 3, 48, w), dtype=np.float32)


rec = Session(REC)
server = G.CardServer(card_run, MODELS, off=lambda: None, duty=lambda: 1.0)
client = G.Sessions("127.0.0.1", listen(server))
G.USE.write_text(json.dumps({"host": "127.0.0.1"}))
x = batch()
got = client.run(rec, ["out"], {"x": x})
check("a run is the card's answer byte for byte", card_run(REC, x)[0].tobytes(), got and got[0].tobytes())
check("its shape kept", (2, 48, 320), got and got[0].shape)
big = batch(1800, 6)
check("a wide batch too", card_run(REC, big)[0].tobytes(), client.run(rec, None, {"x": big})[0].tobytes())
check("the client says the card is serving", True, client.serving())
check("one short word stays on the CPU", None, client.run(rec, None, {"x": batch(96, 1)}))
check("past the recogniser's widest stays on the CPU", None, client.run(rec, None, {"x": batch(2100, 6)}))
check("past the detector's largest stays on the CPU", None,
      client.run(Session(DET), None, {"x": np.zeros((1, 3, 2100, 2100), np.float32)}))
check("another model stays on the CPU", None, client.run(Session("cls.onnx"), None, {"x": x}))
check("run options stay on the CPU", None, client.run(rec, None, {"x": x}, object()))
check("a session not on the CPU is left alone", None,
      client.run(Session(REC, ["CUDAExecutionProvider"]), None, {"x": x}))

server.inside = G.CARD_QUEUE
check("a full queue leaves the run to the CPU at once", (None, "busy"), (client.run(rec, None, {"x": x}), client.why))
server.inside = 0
check("and asks again the next time", True, client.run(rec, None, {"x": x}) is not None)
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
G.USE.write_text(json.dumps({"host": "127.0.0.1", "port": listen(G.CardServer(card_run, MODELS, off=lambda: None,
                                                                             duty=lambda: 1.0))}))
made = G.install_sessions()
check("with it a run goes to the card", card_run(REC, x)[0].tobytes(), Inference(REC).run(None, {"x": x})[0].tobytes())
check("what the card does not take runs as before", ["cpu"], Inference(REC).run(None, {"x": batch(96, 1)}))
check("installed once", True, G.install_sessions() is made)
check("a batch is not split while the card serves", True, ocr_parallel.elsewhere())
made.answered = 0
check("and is again when it stops", False, ocr_parallel.elsewhere())
G.USE.unlink()
made.talk = (-1.0, False)
check("use.json gone: every unit is back on its CPU", ["cpu"], Inference(REC).run(None, {"x": x}))
G.USE.write_text(json.dumps({"host": "127.0.0.1"}))


# The pacing.
class Clock:
    t = 100.0
    slept = []

    def now(self):
        return self.t

    def sleep(self, s):
        self.slept.append(round(s, 3))
        self.t += s


c = Clock()
p = G.Pacer(ramp=10, clock=c.now, sleep=c.sleep)
p.before()
c.t += 0.01
p.after(0.01, 0.5)
check("a soft start: nine parts idle to one busy", 0.09, round(p.next_at - c.t, 3))
for _ in range(400):
    p.before()
    c.t += 0.05
    p.after(0.05, 0.5)
check("then the duty asked: as long idle as busy", 0.05, round(p.next_at - c.t, 3))
c.t += 60
p.before()
c.t += 0.01
p.after(0.01, 0.5)
check("after a rest it starts softly again", 0.09, round(p.next_at - c.t, 3))
p.before()
c.t += 5
p.after(5, 0.1)
check("one long run never stalls the queue past MAX_GAP_S", G.MAX_GAP_S, round(p.next_at - c.t, 3))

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
G.DUTY_FILE.write_text("0.25")
G.write_gate(None)
check("the duty file reaches the worker", 0.25, G.duty_now())
G.CARD_OFF.touch()
check("BOX/off", True, "switched off" in G.card_off())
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
    time.sleep(float(x[0, 0, 0, 0]))
    return [x[:, 0]]
G.card_sessions = lambda paths: ({MODELS!r}, run)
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
G.CARD_OFF.touch()
sup.step()
check("BOX/off stops it", (True, None), (spawned[-1].poll() is not None, sup.child))
G.CARD_OFF.unlink()
keep_open.set()
sup.stop()

sys.exit(1 if fails else 0)
