#!/usr/bin/env python3
"""One shared RapidOCR process on the desktop's GPU, beside the CPU sessions.

    python ocr_gpu.py serve      # started by the sessions (ensure()), never by hand

RapidOCR's det+rec is ~90% of the desktop's CPU under tools/ocr_remote.py's
serve sessions. On CUDA it reads the same crop for ~1/6 of the CPU, but a
process holds ~5 GB of VRAM, so only one fits beside the VLM: this server,
on 127.0.0.1:PORT (the bound port is the one-server lock). serve() installs
GpuFirst in each session (install()): an engine call that the server takes
is read there; when the server is absent, busy (QUEUE requests already in
it), refuses, errs or is another version, the session reads on its own CPU
engine at once, so the GPU adds throughput and never holds a read back.

Its words and boxes are byte-identical to the CPU engine's (CUDA: cudnn's
HEURISTIC algorithm, no TF32, deterministic compute; rapidocr's own EXHAUSTIVE
search changes words); only the confidence differs, in the 7th digit, and no
reader uses it but rapidocr's own text_score cut. onnxruntime-gpu lives beside the venv in GPU_DIR (its CUDA 13
and cuDNN 9 wheels pip-installed there with --target), first on this
process's sys.path; the sessions keep the venv's CPU onnxruntime.

It yields like the sessions: it never starts, and exits, while a game
(desktop_busy.GAMES) runs or VRAM free is under HEADROOM_MB (before loading,
under HEADROOM_MB + LOAD_MB); either leaves HOLD so no session starts it again
for HOLD_SECONDS. desktop_busy's probe ends it with the sessions (its command
line names "serve") and leaves its CUDA work out of the 3D load. It exits
after IDLE_EXIT seconds unused, freeing the VRAM. Its log: LOG.

The queue on the PC (Linux, OCR_REMOTE= empty) uses the second half of this
file instead: the card is a small container's, and what travels is one model
run (an input tensor, its outputs), so every caller of the recogniser and the
detector is served (the readers that run the recogniser's batches themselves
too).

    python ocr_gpu.py card     # in the GPU container: holds no card memory, keeps one `worker` while allowed
    python ocr_gpu.py gate     # in the queue's container: writes GATE (games, video, talk) for the card
    python ocr_gpu.py status   # the gate and the worker's counts

Units use it while BOX/use.json names a "host" (install_sessions,
edition_queue). Whatever the server does not answer (absent, busy, talk, too
big, another version) the unit runs on its own CPU session at once.
The worker holds at most CARD_BUDGET_MB of card memory (an arena limit a
model, CARD_MODELS), starts only with CARD_START_MB free, and makes one run at
a time: the request waiting longest, and with it the waiting lines padded to the
same width for the same recogniser (lines_fit; a run costs the same whatever its size).
A unit whose turn would come after its own processor's run would end is told busy.
Between runs its arenas keep what they took while the card has room (Arenas); status gives "kept" and "kept_s",
the runs that did and their time, beside "runs" and "run_s".

The load must be steady (fast on/off swings of the card cut the PC's power):
one thread runs the card, busy `level` of the time (Pacer). The level climbs
slowly to the cap, USE's "load" (GENTLEST without one, read while it runs), and
winds down after a dry spell or on a normal stop (BOX/off, SIGTERM, OCR off,
the gate stopped). With nothing asked the card idles. A voice talk, a game, a stale gate or the memory
budget end the worker at once. A sizing: no word or key moves.
"""
import collections
import csv
import hashlib
import io
import json
import math
import os
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import ocr_remote

#: The desktop's directory (ocr_remote.HOME); OCR_GPU_HOME in tests.
DESKTOP = Path(os.environ.get("OCR_GPU_HOME") or ocr_remote.HOME)
GPU_DIR = DESKTOP / "gpu"
#: Present: no session asks the server (the CPU engine reads everything).
OFF = DESKTOP / "gpu-off"
#: {"until", "why"}: no session starts the server before `until`.
HOLD = DESKTOP / "gpu-hold.json"
HOLD_SECONDS = 600
#: Touched by the session that starts the server: no other starts one within START_EVERY.
STARTED = DESKTOP / "gpu-start.stamp"
START_EVERY = 60
LOG = DESKTOP / "gpu.log"
#: Each session's engine calls ({"gpu", "cpu", "busy", "absent", "gpu_cpu_s", "cpu_cpu_s"}), by pid.
STATS = DESKTOP / "gpu-stats"
STATS_EVERY = 5
PORT = 47311
#: VRAM kept free for the VLM and the desktop, and what the server's engines take.
HEADROOM_MB = 4096
LOAD_MB = 5500
#: Requests inside the server (reading or waiting) before it answers busy,
#: and how many read at once.
QUEUE = 3
WORKERS = 2
WATCH_EVERY = 10
IDLE_EXIT = 300
#: Seconds a session waits for an answer it was promised (not busy).
ANSWER_TIMEOUT = 120
#: Seconds a session leaves a server that did not connect or failed alone.
DOWN_FOR = 30
#: The CUDA provider's settings that read as the CPU does. HEURISTIC picks each convolution's method without trying
#: them out: with DEFAULT that was done again on every run (0.36 s a run of any size, 0.008 without; 2026-12-29).
#: On 504 saved inputs all 422 batches of lines read as on the processor; the page finder's map was at most 0.0005 off,
#: and crossed its 0.3 cut somewhere in 4 of 82 pages (DEFAULT: 1 of 25).
CUDA = {"device_id": 0, "cudnn_conv_algo_search": "HEURISTIC", "use_tf32": 0,
        "arena_extend_strategy": "kSameAsRequested", "do_copy_in_default_stream": True}
#: What the server reads: this file's text, so a session talks only to its own version.
VERSION = hashlib.sha1(Path(__file__).read_bytes()).hexdigest()[:12]
#: RapidOCR() keywords GpuFirst stands in for: any other makes a plain engine.
WRAPPED = {"rec_model_path", "intra_op_num_threads", "inter_op_num_threads"}


def log(line):
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} [{os.getpid()}] {line}\n")
    except OSError:
        pass


def held():
    """Why the server may not start now, or None."""
    try:
        got = json.loads(HOLD.read_text())
    except (OSError, ValueError):
        return None
    return got.get("why") if time.time() < got.get("until", 0) else None


def hold(why):
    HOLD.write_text(json.dumps({"until": time.time() + HOLD_SECONDS, "why": why}))


# ------------------------------------------------------------ the session side


class Client:
    """One session's connection to the server (one per thread: a reply is read in turn)."""

    def __init__(self):
        self.local = threading.local()
        self.down_until = 0.0

    def ask(self, img, model):
        """(res, elapse) of the server's read of `img`, or (None, why not)."""
        if OFF.exists():
            return None, "off"
        if time.monotonic() < self.down_until:
            return None, "absent"
        conn = getattr(self.local, "conn", None)
        if conn is None:
            try:
                conn = socket.create_connection(("127.0.0.1", PORT), timeout=1)
            except OSError:
                self.down(DOWN_FOR)
                ensure()
                return None, "absent"
            conn.settimeout(ANSWER_TIMEOUT)
            self.local.conn, self.local.f = conn, conn.makefile("rb")
        data = img.tobytes()
        head = {"v": VERSION, "model": model, "shape": list(img.shape), "bytes": len(data)}
        try:
            conn.sendall(json.dumps(head).encode() + b"\n" + data)
            line = self.local.f.readline()
            got = json.loads(line) if line else {"error": "server closed the connection"}
        except (OSError, ValueError) as e:
            got = {"error": f"{type(e).__name__}: {e}"}
        if "res" in got:
            return (got["res"], got["elapse"]), None
        if "busy" in got:
            return None, "busy"
        self.close()
        self.down(DOWN_FOR)
        return None, "absent"

    def down(self, seconds):
        self.down_until = time.monotonic() + seconds

    def close(self):
        conn = getattr(self.local, "conn", None)
        self.local.conn = self.local.f = None
        if conn is not None:
            conn.close()


_CLIENT = Client()
_STATS = {"gpu": 0, "cpu": 0, "busy": 0, "absent": 0, "off": 0, "refused": 0, "small": 0, "gpu_cpu_s": 0.0, "cpu_cpu_s": 0.0}
_STATS_AT = [0.0]


def count(**kw):
    for k, v in kw.items():
        _STATS[k] += v
    if time.monotonic() - _STATS_AT[0] > STATS_EVERY:
        save_stats()


def save_stats():
    if not any(_STATS.values()):
        return
    _STATS_AT[0] = time.monotonic()
    try:
        STATS.mkdir(exist_ok=True)
        (STATS / f"{os.getpid()}.json").write_text(json.dumps({**_STATS, "t": time.time()}))
    except OSError:
        pass


class GpuFirst:
    """A RapidOCR engine whose plain reads (an image array, use_cls=False,
    nothing else) the GPU server makes when it takes them, the rest made by
    the CPU engine `make()` gives (made when first needed)."""

    def __init__(self, make, model):
        self._make, self._cpu, self.model = make, None, model

    def cpu(self):
        if self._cpu is None:
            self._cpu = self._make()
        return self._cpu

    def __getattr__(self, name):
        return getattr(self.cpu(), name)

    def __call__(self, img, use_det=None, use_cls=None, use_rec=None, **kw):
        import numpy as np
        plain = (use_det is None and use_rec is None and use_cls is False and not kw
                 and isinstance(img, np.ndarray) and img.dtype == np.uint8 and img.ndim == 3)
        why = {}
        if plain:
            t = time.process_time()
            got, no = _CLIENT.ask(np.ascontiguousarray(img), self.model)
            if got is not None:
                count(gpu=1, gpu_cpu_s=time.process_time() - t)
                return got
            why[no] = 1
        t = time.process_time()
        got = self.cpu()(img, use_det=use_det, use_cls=use_cls, use_rec=use_rec, **kw)
        count(cpu=1, cpu_cpu_s=time.process_time() - t, **why)
        return got


def install():
    """Make every RapidOCR engine this process creates a GpuFirst, when
    GPU_DIR is installed: tools/ocr_remote.py's serve() calls it."""
    if not GPU_DIR.is_dir():
        return
    import rapidocr_onnxruntime
    real = rapidocr_onnxruntime.RapidOCR
    if getattr(real, "gpu_first", False):
        return

    def make(*args, **kw):
        if args or set(kw) - WRAPPED:
            return real(*args, **kw)
        model = kw.get("rec_model_path")
        return GpuFirst(lambda: real(**kw), None if model is None else str(model))
    make.gpu_first = True
    rapidocr_onnxruntime.RapidOCR = make
    import atexit
    atexit.register(save_stats)


def ensure():
    """Start the server, detached, unless it is held (HOLD) or another
    session started one within START_EVERY: it checks the rest itself."""
    if held():
        return
    try:
        if time.time() - STARTED.stat().st_mtime < START_EVERY:
            return
    except OSError:
        pass
    try:
        STARTED.touch()
        # DETACHED_PROCESS, CREATE_NEW_PROCESS_GROUP, BELOW_NORMAL_PRIORITY_CLASS:
        # a child of an idle-priority session is idle too, and starves behind
        # the below-normal scans before it gets to its own full_speed().
        flags = 0x00000008 | 0x00000200 | 0x00004000
        cmd = [sys.executable, str(Path(__file__).resolve()), "serve"]
        try:
            subprocess.Popen(cmd, creationflags=flags | 0x01000000, stdin=subprocess.DEVNULL,  # BREAKAWAY_FROM_JOB
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
        except OSError:
            subprocess.Popen(cmd, creationflags=flags, stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True)
    except (OSError, ValueError) as e:
        log(f"cannot start the server: {type(e).__name__}: {e}")


# ------------------------------------------------------------ the server


def games():
    """The desktop_busy.GAMES processes running here."""
    import desktop_busy
    want = {g.lower() for g in desktop_busy.GAMES}
    out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True, check=False,
                         creationflags=0x08000000).stdout  # CREATE_NO_WINDOW
    return sorted({row[0] for row in csv.reader(io.StringIO(out))
                   if row and row[0].lower().removesuffix(".exe") in want})


def vram_free():
    """The GPU's free memory in MB (nvidia-smi), or None when unreadable."""
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=30, check=False,
                             creationflags=0x08000000).stdout
        return int(out.split()[0])
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


def unfit(need):
    """Why the server may not run (a game, VRAM free under `need` MB), or None."""
    g = games()
    if g:
        return "playing " + ", ".join(g)
    free = vram_free()
    if free is None:
        return "nvidia-smi gives no free VRAM"
    if free < need:
        return f"VRAM free {free} MB < {need} MB"
    return None


def stop(why, keep_away=True):
    log(f"exiting: {why}")
    if keep_away:
        hold(why)
    os._exit(0)


def cuda_engines():
    """{model: RapidOCR on CUDA} made on first use, rapidocr's sessions given CUDA's settings."""
    sys.path.insert(0, str(GPU_DIR))
    import onnxruntime
    if not str(Path(onnxruntime.__file__)).startswith(str(GPU_DIR)):
        raise RuntimeError(f"onnxruntime {onnxruntime.__file__} is not {GPU_DIR}'s")
    onnxruntime.preload_dlls(directory="")
    from rapidocr_onnxruntime import RapidOCR
    from rapidocr_onnxruntime.utils import infer_engine

    def eps(self):
        self.use_cuda, self.use_directml = True, False
        return [("CUDAExecutionProvider", CUDA), ("CPUExecutionProvider", {"arena_extend_strategy": "kSameAsRequested"})]
    opts = infer_engine.OrtInferSession._init_sess_opts

    def sess_opts(config):
        o = opts(config)
        o.use_deterministic_compute = True
        return o
    infer_engine.OrtInferSession._get_ep_list = eps
    infer_engine.OrtInferSession._init_sess_opts = staticmethod(sess_opts)
    made, lock = {}, threading.Lock()

    def engine(model):
        with lock:
            if model not in made:
                kw = {"intra_op_num_threads": 2, "inter_op_num_threads": 1}
                made[model] = RapidOCR(rec_model_path=model, **kw) if model else RapidOCR(**kw)
                log(f"loaded {model or 'the default recogniser'}; VRAM free {vram_free()} MB")
            return made[model]
    return engine


class Server:
    """The requests of every session's Client, read by `engine(model)` (cuda_engines)."""

    def __init__(self, engine, version=VERSION):
        self.engine, self.version = engine, version
        self.lock, self.workers = threading.Lock(), threading.Semaphore(WORKERS)
        self.inside, self.used, self.reads = 0, time.monotonic(), 0

    def reply(self, head, data):
        """The answer to one request: {"res", "elapse"}, {"busy"} with QUEUE
        requests inside already, or {"error"}."""
        import numpy as np
        if head.get("v") != self.version:
            return {"error": f"version {self.version}, not {head.get('v')}"}
        with self.lock:
            if self.inside >= QUEUE:
                return {"busy": True}
            self.inside += 1
        try:
            with self.workers:
                img = np.frombuffer(data, dtype=np.uint8).reshape(head["shape"])
                res, elapse = self.engine(head["model"])(img, use_cls=False)
            return {"res": res, "elapse": elapse}
        except Exception as e:  # any raise: the session reads it on its CPU and the log says why
            log(f"read failed: {type(e).__name__}: {e}")
            return {"error": f"{type(e).__name__}: {e}"}
        finally:
            with self.lock:
                self.inside -= 1
                self.used = time.monotonic()
                self.reads += 1

    def handle(self, conn):
        f = conn.makefile("rb")
        with conn:
            while True:
                line = f.readline()
                if not line:
                    return
                head = json.loads(line)
                conn.sendall(json.dumps(self.reply(head, f.read(head["bytes"]))).encode() + b"\n")

    def accept(self, sock):
        while True:
            conn, _ = sock.accept()
            threading.Thread(target=self.handle, args=(conn,), daemon=True).start()

    def idle(self):
        with self.lock:
            return not self.inside and time.monotonic() - self.used > IDLE_EXIT


def serve():
    why = held() or unfit(HEADROOM_MB + LOAD_MB)
    if why:
        log(f"not starting: {why}")
        return
    sock = socket.socket()
    try:
        sock.bind(("127.0.0.1", PORT))
    except OSError:
        return  # another server holds the port
    sock.listen(64)
    ocr_remote.full_speed("scan")  # below normal: above the CPU sessions, below a game
    os.environ["OCR_THREADS"] = "2"
    import ocr_clues
    ocr_clues.engine_threads()
    server = Server(cuda_engines())
    log(f"serving on {PORT}, version {VERSION}; VRAM free {vram_free()} MB")
    threading.Thread(target=server.accept, args=(sock,), daemon=True).start()
    while True:
        time.sleep(WATCH_EVERY)
        g = games()
        if g:
            stop("playing " + ", ".join(g))
        free = vram_free()
        if free is not None and free < HEADROOM_MB:
            stop(f"VRAM free {free} MB < {HEADROOM_MB} MB")
        if server.idle():
            stop(f"idle {IDLE_EXIT}s after {server.reads} reads", keep_away=False)


# ------------------------------------------------- the card: one model run at a time, across containers

#: Switches, gate and packages of the card server, on the volume both containers mount (the GPU one
#: read-only, and with CT_GPU_BOX naming its path there when its home is another).
BOX = Path(os.environ.get("CT_GPU_BOX") or Path.home() / ".cache" / "corpus_queue" / "ocr_card")
SITE = BOX / "site"  # onnxruntime-gpu and its CUDA wheels, pip install --target
USE = BOX / "use.json"  # {"host", "port"}: units use the card server while it is there
GATE = BOX / "gate.json"  # {"t", "why"}, written by `gate` every second
CARD_OFF = BOX / "off"  # present: no worker, no unit asks
OCR_OFF_UNTIL = Path.home() / ".cache" / "corpus_queue" / "ocr_off_until"
#: The voice talk flag (tools_local/memory_brake.py's SIGNAL and HOLD: a talk while its mtime is fresh).
TALK = Path(os.environ.get("CT_TALK") or "/mnt/d/cryptic-archive/voice-talk")
TALK_HOLD = 130
GATE_STALE = 10
CARD_PORT = 47311
#: The models the card runs, by file name: each one's arena limit in MB (gpu_mem_limit). Their sum plus the CUDA
#: context and libraries (under CARD_BUDGET_MB - sum) is what the worker can hold.
CARD_MODELS = {"ch_PP-OCRv4_det_infer.onnx": 1200, "ch_PP-OCRv4_rec_infer.onnx": 600,
               "en_PP-OCRv5_rec_mobile_infer.onnx": 400}
CARD_BUDGET_MB = 3072  # #desktop: the whole process, context included
CARD_START_MB = 4096  # card memory free before a worker starts
CARD_FLOOR_MB = 300  # less than this free while it runs: another program needs the card
#: The arenas keep what they took between runs (with each run giving it all back and the next taking it again, a run
#: of one short line took 0.14 s on 2026-12-26, at a new shape or a repeated one), and give it back while the card has less than KEEP_FREE_MB free or its use has risen past KEEP_RISE_MB, after
#: RELEASE_S without a request, and with "keep": false in USE (read before every run).
KEEP_FREE_MB = 1500
KEEP_RISE_MB = 2048
RELEASE_S = 10
#: Largest inputs sent: the detector's pixels, the recogniser's lines x width.
DET_PIXELS = 2048 * 2048
REC_COLUMNS = 6 * 2000
#: Runs inside the worker (the one running and those waiting; requests that join one count once) before it answers busy,
#: at the most: it says busy sooner when a unit's turn would come later than the unit's own run would end
#: (CardServer.turn_s).
CARD_QUEUE = 6
#: Processor seconds one thread takes for a million input pixels of each model (proof samples read on the card and on
#: one thread in turn, load 30 on 28 threads, 2026-12-26): what a unit's own run would take.
CPU_S_PER_MPX = {"ch_PP-OCRv4_det_infer.onnx": 1.3, "ch_PP-OCRv4_rec_infer.onnx": 9.8,
                 "en_PP-OCRv5_rec_mobile_infer.onnx": 6.6}
#: An input the unit's own thread reads sooner than this is not sent: a run costs the server about 0.01 processor
#: seconds and the trip there and back about as much again. One line of 320 is 0.15 (v4) and 0.1 (v5).
MIN_CARD_S = 0.05
CONNECT_S = 0.5
REPLY_S = 15
MAX_BYTES = 64 << 20
#: The load: the share of the time the card runs our inputs. Its cap is USE's "load" in (0, 1]; no file, no "load"
#: or anything else there is GENTLEST. 1 is back to back.
GENTLEST = 0.1
#: The level climbs from nothing to the cap over RAMP_S, holds through WARM_S without a request, then falls to nothing
#: over WIND_S, or over STOP_S on a normal stop. No gap the load asks for is over MAX_GAP_S (runs long enough to
#: need a longer one get more than the cap).
RAMP_S = 120
WARM_S = 30
WIND_S = 60
STOP_S = 20
KILL_AFTER = 5  # past STOP_S, a worker that has not left is killed
MAX_GAP_S = 0.5
IDLE_WAIT = 0.1
LOG_S = 10
#: card_off()'s reasons that wind down; every other one ends the worker at once.
SOFT = ("switched off", "OCR off at Paul's request", "the gate stopped")
EXIT_MEMORY = 3


def say(line):
    print(f"{time.strftime('%Y-%m-%d %H:%M:%S%z')} ocr_gpu [{os.getpid()}] {line}", file=sys.stderr, flush=True)


def talking():
    try:
        return time.time() - TALK.stat().st_mtime < TALK_HOLD
    except OSError:
        return False


def read_json(path):
    try:
        got = json.loads(path.read_text())
    except (OSError, ValueError):
        return None
    return got if isinstance(got, dict) else None


def card_off():
    """Why the card may hold nothing of ours now, or None."""
    if not TALK.parent.is_dir():
        return f"the talk flag's folder {TALK.parent} is not visible"
    if talking():
        return "voice talk"
    if CARD_OFF.exists():
        return f"switched off ({CARD_OFF})"
    got = read_json(GATE)
    if got is None or time.time() - got.get("t", 0) > GATE_STALE:
        return "no fresh gate (python ocr_gpu.py gate)"
    return got.get("why")


def soft(why):
    """True when `why` (card_off's) lets the load wind down first."""
    return why.startswith(SOFT)


def load_cap():
    got = (read_json(USE) or {}).get("load")
    return float(got) if type(got) in (int, float) and 0 < got <= 1 else GENTLEST


_HASHES = {}


def model_hash(path):
    if path not in _HASHES:
        _HASHES[path] = hashlib.sha1(Path(path).read_bytes()).hexdigest()[:12]
    return _HASHES[path]


# ---------------- the unit's side


def own_s(name, shape):
    """Processor seconds the unit's own run of this input would take."""
    n, _, h, w = shape
    return CPU_S_PER_MPX[name] * n * h * w / 1e6


class Sessions:
    """One unit's connections to the card server: run() is onnxruntime.InferenceSession.run's answer from the card,
    or None (the caller runs it itself)."""

    def __init__(self, host, port=CARD_PORT):
        self.addr = (host, int(port))
        self.lock = threading.Lock()
        self.idle, self.refused = [], set()
        self.down_until = 0.0
        self.talk = (-1.0, False)
        self.why = None

    def plan(self, sess, output_names, feed, run_options):
        """(model path, the input) of a run the card may make, or None."""
        if run_options is not None or len(feed) != 1:
            return None
        x = next(iter(feed.values()))
        path = self.fits(sess, x)
        if path is None:
            return None
        if output_names is not None and list(output_names) != [o.name for o in sess.get_outputs()]:
            return None
        if own_s(os.path.basename(path), x.shape) < MIN_CARD_S:
            count(small=1)
            return None
        return path, x

    def fits(self, sess, x):
        """The model's path when the card has the model and room for an input like `x`, or None."""
        path = str(getattr(sess, "_model_path", "") or "")
        name = os.path.basename(path)
        if name not in CARD_MODELS or name in self.refused:
            return None
        if getattr(x, "ndim", 0) != 4 or x.shape[1] != 3 or str(x.dtype) != "float32":
            return None
        n, _, h, w = x.shape
        if (n * h * w > DET_PIXELS) if "_det_" in name else (n * w > REC_COLUMNS):
            return None
        return path if sess.get_providers() == ["CPUExecutionProvider"] else None

    def resting(self):
        """Why the card is not asked now ("off", "absent"), or None."""
        if time.monotonic() - self.talk[0] > 0.5:
            self.talk = (time.monotonic(), CARD_OFF.exists() or not USE.exists() or talking())
        return "off" if self.talk[1] else "absent" if time.monotonic() < self.down_until else None

    def whole(self, sess, x):
        """The card's outputs for the batch `x` in one piece, or None: ocr_parallel asks before it splits a batch."""
        path = self.fits(sess, x)
        if path is None or own_s(os.path.basename(path), x.shape) < MIN_CARD_S:
            return None
        return self.run(sess, None, {"x": x})

    def run(self, sess, output_names, feed, run_options=None):
        got = self.plan(sess, output_names, feed, run_options)
        if got is None:
            return None
        self.why = self.resting()
        if self.why is None:
            t = time.process_time()
            out, self.why = self.ask(*got)
            if out is not None:
                count(gpu=1, gpu_cpu_s=time.process_time() - t)
                return out
        count(cpu=1, **{self.why: 1})
        return None

    def connect(self):
        conn = socket.create_connection(self.addr, timeout=CONNECT_S)
        conn.settimeout(REPLY_S)
        return conn, conn.makefile("rb")

    def ask(self, path, x):
        """(the outputs, None), or (None, "busy" | "refused" | "absent")."""
        import numpy as np
        x = np.ascontiguousarray(x)
        name = os.path.basename(path)
        head = {"v": VERSION, "op": "run", "model": name, "sha": model_hash(path),
                "shape": list(x.shape), "bytes": x.nbytes, "cpu_s": round(own_s(name, x.shape), 3)}
        while True:
            with self.lock:
                pooled = self.idle.pop() if self.idle else None
            conn = f = None
            try:
                conn, f = pooled or self.connect()
                conn.sendall(json.dumps(head).encode() + b"\n")
                conn.sendall(memoryview(x).cast("B"))
                got = json.loads(f.readline() or b"null")
                if not isinstance(got, dict):
                    raise ConnectionError("server closed the connection")
                out = None
                if "shapes" in got:
                    out = [np.empty(shape, dtype=np.float32) for shape in got["shapes"]]
                    for a in out:
                        view = memoryview(a).cast("B")
                        while view.nbytes:
                            n = f.readinto(view)
                            if not n:
                                raise ConnectionError("server closed mid-answer")
                            view = view[n:]
            except (OSError, ValueError) as e:
                if conn is not None:
                    conn.close()
                if pooled is not None and not isinstance(e, TimeoutError):
                    continue  # a connection to a worker that has since restarted: once more, on a new one
                self.drop()
                return None, "absent"
            if out is not None or "busy" in got or "refuse" in got:
                with self.lock:
                    self.idle.append((conn, f))
                if "unserved" in got:
                    self.refused.add(head["model"])
                return out, None if out is not None else "busy" if "busy" in got else "refused"
            conn.close()
            self.drop()
            return None, "absent"

    def drop(self):
        self.down_until = time.monotonic() + DOWN_FOR
        with self.lock:
            idle, self.idle = self.idle, []
        for conn, _ in idle:
            conn.close()


def install_sessions():
    """Have this process's recogniser and detector runs made by the card server while USE is there; nothing is
    changed without it. Before ort_memo.install(), so a detector answer ort_memo keeps is never sent."""
    global STATS
    use = read_json(USE)
    if not use or not use.get("host"):
        return None
    try:
        import onnxruntime
    except ImportError:
        return None
    run = onnxruntime.InferenceSession.run
    if getattr(run, "gpu_sessions", None) is not None:
        return run.gpu_sessions
    client = Sessions(use["host"], use.get("port") or CARD_PORT)
    STATS = BOX / "stats"

    def routed(self, output_names, input_feed, run_options=None):
        out = client.run(self, output_names, input_feed, run_options)
        return run(self, output_names, input_feed, run_options) if out is None else out
    routed.gpu_sessions = client
    onnxruntime.InferenceSession.run = routed
    import atexit
    atexit.register(save_stats)
    import ocr_parallel
    ocr_parallel.WHOLE = client.whole
    return client


# ---------------- the card's side


class Pacer:
    """The load now and the gaps that make it: the card busy `level` of the time. `level` moves slowly: up to the cap
    over `ramp` s, down to nothing over `wind` s once no request came for WARM_S, over `stop` s on a normal stop."""

    def __init__(self, ramp=RAMP_S, wind=WIND_S, stop=STOP_S, clock=time.monotonic, sleep=time.sleep):
        self.ramp, self.wind, self.stop, self.clock, self.sleep = ramp, wind, stop, clock, sleep
        self.level = 0.0
        self.next_at, self.at, self.asked = 0.0, clock(), -math.inf

    def request(self):
        self.asked = self.clock()

    def move(self, cap, stopping=False):
        """The level after the time since the last call."""
        now = self.clock()
        dt, self.at = min(now - self.at, 2.0), now
        target = 0.0 if stopping or now - self.asked > WARM_S else cap
        if self.level < target:
            self.level = min(target, self.level + cap * dt / self.ramp) if self.ramp > 0 else target
        elif self.level > target:
            over = self.stop if stopping else self.wind
            self.level = max(target, self.level - max(self.level, cap) * dt / over) if over > 0 else target
        return self.level

    def before(self):
        wait = self.next_at - self.clock()
        if wait > 0:
            self.sleep(wait)

    def after(self, took):
        d = max(0.01, self.level)
        self.next_at = self.clock() + min(MAX_GAP_S, took * (1 - d) / d)


def lines_fit(a, b, held):
    """True when request `b` can be read in one run with `a`, which holds `held` lines by now: both of one recogniser,
    their lines padded to the same height and width. A line's reading depends on the width it is padded to, never on
    the lines beside it (1,359 real lines read alone and joined by 2, 3 and 6 requests on the card, 2026-12-29: none
    read otherwise), so only the line count grows, up to the widest input one request may bring."""
    return ("_rec_" in a["name"] and a["name"] == b["name"] and a["shape"][1:] == b["shape"][1:]
            and (held + b["shape"][0]) * b["shape"][3] <= REC_COLUMNS)


class CardServer:
    """The units' requests, run by `run(model, x)` -> the outputs, of `models` {name: hash}; `duty()` is the load's cap.
    One thread (drive) makes every run, one at a time; a run takes the request waiting longest and those behind it whose
    lines fit beside its own (lines_fit), as a run costs the same whatever its size."""

    def __init__(self, run, models, pacer=None, off=card_off, duty=load_cap, version=VERSION):
        self.run, self.models, self.off, self.duty, self.version = run, models, off, duty, version
        self.pacer = pacer or Pacer()
        self.lock, self.runner = threading.Lock(), None
        self.asked = threading.Condition(self.lock)
        self.waiting, self.running = [], 0  # the requests not begun, in turn; 1 while a run is made
        self.failed, self.memory = 0, {}
        self.ran_at, self.run_avg = -math.inf, 0.0
        self.stopping = False  # winding down to leave: no new request is taken
        self.lap, self.batches, self.lap_at = collections.Counter(), collections.Counter(), time.monotonic()
        self.reset()

    def reset(self):
        self.tally = {"runs": 0, "joined": 0, "busy": 0, "late": 0, "refused": 0, "run_s": 0.0, "kept": 0, "kept_s": 0.0}
        self.since, self.cpu0 = time.monotonic(), time.process_time()

    def note(self, key, n=1):
        self.tally[key] += n
        self.lap[key] += n

    def stats(self):
        return {**self.tally, "seconds": time.monotonic() - self.since, "cpu_s": time.process_time() - self.cpu0,
                "duty": self.duty(), "level": self.pacer.level, **self.memory}

    def line(self):
        """The log line of the time since the last one, or None when the card was left alone."""
        now = time.monotonic()
        lap, self.lap = self.lap, collections.Counter()
        batches, self.batches = self.batches, collections.Counter()
        secs, self.lap_at = max(now - self.lap_at, 1e-9), now
        peak = self.memory.pop("power_lap_w", None)
        if not lap and self.pacer.level <= 0:
            return None
        sizes = ", ".join(f"{k} x{n}" for k, n in sorted(batches.items())) or "none"
        mem = self.memory
        each = f"{1000 * lap['run_s'] / lap['runs']:.0f}" if lap["runs"] else "-"
        return (f"last {secs:.0f} s: requests {lap['runs'] + lap['joined']} in {lap['runs']} runs (busy {lap['busy']}, {lap['late']} of them for a long "
                f"wait, refused {lap['refused']}, "
                f"arenas kept {lap['kept']}), {each} ms a run, "
                f"batches {sizes}; load {self.pacer.level:.3f} of cap {self.duty()}, ran "
                f"{100 * lap['run_s'] / secs:.0f}% of the time; card used {mem.get('used_mb')} MB (rise "
                f"{mem.get('peak_rise_mb')}), free {mem.get('free_mb')} MB; power max {peak} W")

    @property
    def inside(self):
        """Requests taken and not yet answered, those of the run being made counted once."""
        return len(self.waiting) + self.running

    @staticmethod
    def take_run(waiting):
        """The requests of the next run, taken out of `waiting`."""
        first, held, got, rest = waiting[0], 0, [], []
        for job in waiting:
            if job is first or lines_fit(first, job, held):
                got.append(job)
                held += job["shape"][0]
            else:
                rest.append(job)
        waiting[:] = rest
        return got

    def ahead(self, job):
        """How many runs come before the one `job` would be in, asked now."""
        waiting, n = self.waiting + [job], self.running
        while not any(one is job for one in self.take_run(waiting)):
            n += 1
        return n

    def turn_s(self, ahead):
        """Seconds until a request made now is answered, with `ahead` before it: runs as long as the latest ones,
        with the load's gaps."""
        d = max(0.01, self.pacer.level)
        each = self.run_avg + min(MAX_GAP_S, self.run_avg * (1 - d) / d)
        return ahead * each + self.run_avg

    def answer(self, head, data):
        """(the reply's line, its outputs)."""
        import numpy as np
        if head.get("v") != self.version:
            return {"error": f"version {self.version}, not {head.get('v')}"}, []
        name = head.get("model")
        if self.models.get(name) != head.get("sha"):
            return {"refuse": f"{name} is not loaded here, or another file", "unserved": True}, []
        shape = head.get("shape")
        if not (isinstance(shape, list) and len(shape) == 4 and all(type(d) is int and d > 0 for d in shape)
                and 4 * math.prod(shape) == len(data)):
            return {"refuse": "the shape is not the data's"}, []
        job = {"name": name, "data": data, "shape": shape, "done": threading.Event(), "out": []}
        with self.lock:
            # An idle card takes it whatever the estimate, which also keeps run_avg current.
            ahead = self.ahead(job)
            late = ahead > 0 and "cpu_s" in head and self.turn_s(ahead) > head["cpu_s"]
            if self.stopping or late or ahead >= CARD_QUEUE:
                self.note("busy")
                self.note("late", int(late))
                return {"busy": True}, []
            self.waiting.append(job)
            self.asked.notify()
            if self.runner is None:
                self.runner = threading.Thread(target=self.drive, daemon=True)
                self.runner.start()
        job["done"].wait()
        return job["reply"], job["out"]

    def drive(self):
        try:
            while True:
                self.step()
        except BaseException as e:  # no card thread, no server: the supervisor starts another
            say(f"exiting: the card thread died: {type(e).__name__}: {e}")
            os._exit(1)

    def step(self):
        """One turn of the card: the gap, then the request waiting longest, if any."""
        self.pacer.before()
        if self.waiting:
            self.pacer.request()
        self.pacer.move(self.duty(), self.stopping)
        with self.lock:
            if not self.waiting:
                self.asked.wait(IDLE_WAIT)
            jobs = self.take_run(self.waiting) if self.waiting else []
            self.running = int(bool(jobs))
        if not jobs:
            if getattr(self.run, "kept", None) and time.monotonic() - self.ran_at > RELEASE_S:
                self.run.release()
            return
        self.pacer.request()
        try:
            why = self.off()
            if why and not soft(why):  # nothing more on the card
                for job in jobs:
                    job["reply"] = {"error": why}
                return
            self.make(jobs)
        finally:
            with self.lock:
                self.running = 0
            for job in jobs:
                job.setdefault("reply", {"error": "the run did not finish"})
                job["done"].set()

    def make(self, jobs):
        """One run of `jobs`' lines together, each job given its own lines of the outputs."""
        import numpy as np
        name, made = jobs[0]["name"], False
        t = time.monotonic()
        try:
            parts = [np.frombuffer(job["data"], dtype=np.float32).reshape(job["shape"]) for job in jobs]
            x = parts[0] if len(parts) == 1 else np.concatenate(parts)
            out = self.run(name, x)
            if len(jobs) > 1 and any(a.shape[0] != x.shape[0] for a in out):
                raise ValueError("an output without a row for each line")
        except Exception as e:  # any raise (the arena's limit among them): the unit runs it on its CPU, the log says why
            self.failed += 1
            self.note("refused", len(jobs))
            say(f"run of {name} {[job['shape'] for job in jobs]} failed: {type(e).__name__}: {str(e)[:300]}")
            if self.failed >= 20:
                say("exiting: 20 runs in a row failed")
                os._exit(1)
            for job in jobs:
                job["reply"] = {"refuse": type(e).__name__}
        else:
            made, self.failed = True, 0
            self.note("runs")
            self.note("joined", len(jobs) - 1)
            self.batches[f"{'det' if '_det_' in name else 'rec'} n={x.shape[0]}"] += 1
            at = 0
            for job in jobs:
                n = job["shape"][0]
                job["out"] = out if len(jobs) == 1 else [a[at:at + n] for a in out]
                job["reply"] = {"shapes": [list(a.shape) for a in job["out"]]}
                at += n
        finally:
            took = time.monotonic() - t
            self.ran_at = t + took
            if made:
                self.run_avg = 0.8 * self.run_avg + 0.2 * took if self.run_avg else took
            self.note("run_s", took)
            if made and getattr(self.run, "last_kept", False):
                self.note("kept")
                self.note("kept_s", took)
            self.pacer.after(took)

    def handle(self, conn):
        try:
            with conn, conn.makefile("rb") as f:
                while True:
                    line = f.readline(4096)
                    if not line:
                        return
                    head, out = json.loads(line), []
                    if head.get("op") == "stats":
                        reply = self.stats()
                        if head.get("reset"):
                            self.reset()
                            self.memory.pop("peak_rise_mb", None)
                    else:
                        size = int(head["bytes"])
                        if not 0 < size <= MAX_BYTES:
                            return
                        data = bytearray(size)
                        view = memoryview(data)
                        while view.nbytes:
                            n = f.readinto(view)
                            if not n:
                                return
                            view = view[n:]
                        reply, out = self.answer(head, data)
                    conn.sendall(json.dumps(reply).encode() + b"\n")
                    for a in out:
                        conn.sendall(memoryview(a).cast("B"))
        except (OSError, ValueError, KeyError) as e:  # a unit that went away or sent nonsense: its connection only
            say(f"connection dropped: {type(e).__name__}: {e}")

    def accept(self, sock):
        while True:
            conn, _ = sock.accept()
            threading.Thread(target=self.handle, args=(conn,), daemon=True).start()


def smi():
    """nvidia-smi: under WSL it is in the mounted driver folder, not on the PATH."""
    wsl = "/usr/lib/wsl/lib/nvidia-smi"
    return wsl if os.path.exists(wsl) else "nvidia-smi"


def card_memory():
    """(used, free) card memory in MB, or None."""
    try:
        out = subprocess.run([smi(), "--query-gpu=memory.used,memory.free", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=30, check=False).stdout
        used, free = out.splitlines()[0].split(",")
        return int(used), int(free)
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        return None


class Watch:
    """The card's memory and power while the worker runs, sample by sample: the worker's budget is checked as the
    rise in card memory use since before it loaded (WSL names no process's own use)."""

    def __init__(self, base, memory):
        self.base, self.memory, self.over, self.power = base, memory, 0, []

    def sample(self, line):
        """Why the worker must go, or None."""
        try:
            used, free, power = [p.strip() for p in line.split(",")]
            used, free = int(used), int(free)
        except ValueError:
            return None
        rise = used - self.base
        self.memory["peak_rise_mb"] = max(rise, self.memory.get("peak_rise_mb", 0))
        self.memory["used_mb"], self.memory["free_mb"], self.memory["base_mb"] = used, free, self.base
        try:
            self.memory["power_w"] = float(power)
            self.memory["power_max_w"] = max(float(power), self.memory.get("power_max_w", 0))
            self.memory["power_lap_w"] = max(float(power), self.memory.get("power_lap_w", 0))
        except ValueError:
            pass
        self.over = self.over + 1 if rise > CARD_BUDGET_MB else 0
        if self.over >= 3:
            return f"card memory use rose {rise} MB > {CARD_BUDGET_MB} MB"
        if free < CARD_FLOOR_MB:
            return f"card memory free {free} MB < {CARD_FLOOR_MB} MB"
        return None


class Arenas:
    """run(model, x) over `raw(model, x, shrink)`. A model's arena keeps what a run took for the next one while
    `room()`; `shrink` gives it back at the end of the run. Only when memory is freed differs, not what is computed."""

    def __init__(self, raw, room):
        self.raw, self.room = raw, room
        self.kept, self.last_kept = set(), False

    def __call__(self, name, x):
        keep = self.room()
        if keep:
            self.kept.add(name)  # before the run: one that fails may leave memory behind too
            try:
                out = self.raw(name, x, False)
            except Exception as e:  # kept pieces can leave no room for a larger one: give all back, run once more
                say(f"run of {name} {x.shape} failed with arenas kept, again without: {type(e).__name__}")
                keep = False
        if not keep:
            self.release()
            out = self.raw(name, x, True)
        self.last_kept = keep
        return out

    def release(self):
        """Every kept arena gives back what it holds, by a run of the smallest input that shrinks it."""
        import numpy as np
        while self.kept:
            name = self.kept.pop()
            self.raw(name, np.zeros((1, 3, 32, 32) if "_det_" in name else (1, 3, 48, 32), dtype=np.float32), True)


def room(memory, use=USE):
    """True while the arenas may stay as they are: `memory` is Watch's latest sample."""
    if (read_json(use) or {}).get("keep") is False:
        return False
    used, free, base = memory.get("used_mb"), memory.get("free_mb"), memory.get("base_mb")
    return used is not None and free >= KEEP_FREE_MB and used - base <= KEEP_RISE_MB


def card_sessions(paths, memory):
    """({name: hash}, run) of CUDA sessions of `paths` {name: file}, each arena capped; `memory` is Watch's."""
    sys.path.insert(0, str(SITE))
    import onnxruntime
    if not str(Path(onnxruntime.__file__)).startswith(str(SITE)):
        raise RuntimeError(f"onnxruntime {onnxruntime.__file__} is not {SITE}'s")
    onnxruntime.preload_dlls(directory="")
    made = {}
    for name, path in paths.items():
        o = onnxruntime.SessionOptions()
        o.log_severity_level = 3
        o.intra_op_num_threads, o.inter_op_num_threads = 1, 1
        o.enable_mem_pattern = False
        o.use_deterministic_compute = True
        cuda = {**CUDA, "gpu_mem_limit": CARD_MODELS[name] << 20}
        made[name] = onnxruntime.InferenceSession(str(path), o, providers=[("CUDAExecutionProvider", cuda),
                                                                          "CPUExecutionProvider"])
        if made[name].get_providers()[0] != "CUDAExecutionProvider":
            raise RuntimeError(f"{name} did not get CUDA: {made[name].get_providers()}")
        say(f"loaded {name}; card (used, free) MB {card_memory()}")
    # Shrinkage: at the end of a run the arena frees what it took beyond the weights.
    shrink = onnxruntime.RunOptions()
    shrink.add_run_config_entry("memory.enable_memory_arena_shrinkage", "gpu:0")

    def raw(name, x, shrinking):
        sess = made[name]
        return sess.run(None, {sess.get_inputs()[0].name: x}, shrink if shrinking else None)
    return {name: model_hash(str(path)) for name, path in paths.items()}, Arenas(raw, lambda: room(memory))


def model_paths():
    """{name: file} of CARD_MODELS found here (CT_GPU_MODELS: a comma list of name parts to load only those)."""
    import importlib.util
    spec = importlib.util.find_spec("rapidocr_onnxruntime")
    folders = [Path(spec.origin).parent / "models"] if spec and spec.origin else []
    folders.append(Path(os.path.expanduser("~/.cache/rapidocr")))
    want = [w for w in os.environ.get("CT_GPU_MODELS", "").split(",") if w]
    return {name: folder / name for name in CARD_MODELS for folder in folders
            if (folder / name).exists() and (not want or any(w in name for w in want))}


def worker():
    """The one process that holds card memory: leaves when card_off() says so, at once or winding down (SOFT)."""
    import signal
    told, made = [], []
    signal.signal(signal.SIGTERM, lambda *_: told.append("stopped"))
    signal.signal(signal.SIGINT, lambda *_: told.append("stopped"))
    why = card_off()
    if why:
        say(f"not starting: {why}")
        return
    mem = card_memory()
    if mem is None or mem[1] < CARD_START_MB:
        say(f"not starting: card (used, free) MB {mem}, {CARD_START_MB} MB free needed")
        sys.exit(EXIT_MEMORY)

    memory = {}
    watch = Watch(mem[0], memory)

    def flags():
        said = False
        while True:
            why = card_off()
            if why and not soft(why):
                say(f"leaving the card: {why}")
                os._exit(0)
            why = why or (told[0] if told else None)
            server = made[0] if made else None
            if server:
                server.stopping = bool(why)
            if why and (server is None or server.pacer.level <= 0 and not server.inside):
                say(f"left the card: {why}")
                os._exit(0)
            if why and not said:
                say(f"winding down over {STOP_S} s: {why}")
            said = bool(why)
            time.sleep(0.1)

    def gauge():
        proc = subprocess.Popen([smi(), "--query-gpu=memory.used,memory.free,power.draw",
                                 "--format=csv,noheader,nounits", "-lms", "200"], stdout=subprocess.PIPE, text=True)
        for line in proc.stdout:
            why = watch.sample(line)
            if why:
                say(f"leaving the card: {why}; most seen {memory}")
                os._exit(EXIT_MEMORY)
        say("leaving the card: nvidia-smi ended")
        os._exit(EXIT_MEMORY)

    threading.Thread(target=flags, daemon=True).start()
    threading.Thread(target=gauge, daemon=True).start()
    models, run = card_sessions(model_paths(), memory)
    server = CardServer(run, models)
    server.memory = memory
    made.append(server)
    sock = socket.socket()
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    # This container's own address on the docker network, where the units' containers reach it by name; no other interface.
    sock.bind((os.environ.get("CT_GPU_BIND") or socket.gethostbyname(socket.gethostname()), CARD_PORT))
    sock.listen(64)
    say(f"serving on {CARD_PORT}, version {VERSION}, load cap {load_cap()}, card (used, free) MB {card_memory()}, "
        f"{sorted(models)}")
    threading.Thread(target=server.accept, args=(sock,), daemon=True).start()
    while True:
        time.sleep(LOG_S)
        line = server.line()
        if line:
            say(line)


class Supervisor:
    """Keeps one worker while the card is allowed: step() every tenth of a second. `spawn()` is a Popen."""

    def __init__(self, spawn, off=card_off, memory=card_memory, clock=time.monotonic):
        self.spawn, self.off, self.memory, self.clock = spawn, off, memory, clock
        self.child, self.next_at, self.fails, self.said = None, 0.0, 0, None
        self.leaving = None  # since when the worker has had a reason to go

    def say_once(self, line):
        if line != self.said:
            self.said = line
            say(line)

    def stop(self):
        if self.child is not None:
            self.child.kill()
            self.child.wait()
            self.child = None

    def leave(self):
        """SIGTERM the worker and give it its wind-down, then make sure."""
        if self.child is not None:
            self.child.terminate()
            try:
                self.child.wait(STOP_S + KILL_AFTER)
            except subprocess.TimeoutExpired:
                pass
        self.stop()

    def step(self):
        why, now = self.off(), self.clock()
        if self.child is not None:
            rc = self.child.poll()
            self.leaving = (self.leaving if self.leaving is not None else now) if why else None
            # It leaves by itself; the kill is for one stuck in a driver call, or past its wind-down.
            if why and (rc is not None or not soft(why) or now - self.leaving > STOP_S + KILL_AFTER):
                self.leaving = None
                self.stop()
                self.say_once(f"no worker: {why}")
            elif rc is not None:
                self.child = None
                if rc:
                    self.fails += 1
                    wait = HOLD_SECONDS if rc == EXIT_MEMORY else min(HOLD_SECONDS, 30 * 2 ** (self.fails - 1))
                    self.next_at = now + wait
                    self.say_once(f"worker ended with {rc}: next in {wait} s")
        elif why:
            self.say_once(f"no worker: {why}")
        elif now >= self.next_at:
            mem = self.memory()
            if mem is None or mem[1] < CARD_START_MB:
                self.next_at = now + 30
                self.say_once(f"no worker: card memory free {mem and mem[1]} MB < {CARD_START_MB} MB")
            else:
                self.say_once(f"starting a worker; card memory free {mem[1]} MB")
                self.child = self.spawn()


def card():
    """The GPU container's first process. It never loads CUDA."""
    import signal
    sup = Supervisor(lambda: subprocess.Popen([sys.executable, str(Path(__file__).resolve()), "worker"]))

    def end(*_):
        sup.leave()
        say("stopped")
        os._exit(0)
    signal.signal(signal.SIGTERM, end)
    signal.signal(signal.SIGINT, end)
    say(f"card supervisor, version {VERSION}")
    while True:
        sup.step()
        time.sleep(0.1)


def write_gate(why):
    tmp = GATE.with_suffix(f".{os.getpid()}.part")
    tmp.write_text(json.dumps({"t": time.time(), "why": why}))
    tmp.replace(GATE)


def gate_why(reading, now):
    """What the card server must hear: `reading` is (when, desktop_busy.busy's answer) of the last probe."""
    if CARD_OFF.exists():
        return "switched off"
    if talking():
        return "voice talk"
    try:
        if now < float(OCR_OFF_UNTIL.read_text()):
            return "OCR off at Paul's request"
    except (OSError, ValueError):
        pass
    at, why = reading
    if now - at > 90:  # one probe can take 60 s
        return "no reading of the desktop's games"
    return why


def gate():
    """Run beside the queue (it has the ssh to the desktop the card container has not): the card server's permission,
    rewritten every second; a server that reads none for GATE_STALE seconds leaves the card."""
    import signal

    import desktop_busy
    hosts = [h for h in os.environ.get("CT_YIELD_HOSTS", "").split(",") if h] or [
        f"{desktop_busy.USER}@{a}" for a in desktop_busy.DESKTOPS]
    if not hosts:
        sys.exit("no desktop to watch (CT_YIELD_HOSTS)")
    BOX.mkdir(parents=True, exist_ok=True)
    reading = [(0.0, None)]

    def probe():
        while True:
            why = desktop_busy.busy(hosts)
            reading[0] = (time.time(), why)
            time.sleep(5)

    def end(*_):
        write_gate("the gate stopped")
        os._exit(0)
    signal.signal(signal.SIGTERM, end)
    signal.signal(signal.SIGINT, end)
    thread = threading.Thread(target=probe, daemon=True)
    thread.start()
    said = object()
    while thread.is_alive():
        why = gate_why(reading[0], time.time())
        write_gate(why)
        if why != said:
            said = why
            say(f"gate: {why or 'open'}")
        time.sleep(1)
    write_gate("the gate stopped")
    sys.exit("the game probe died")


def card_stats(reset=False):
    """The worker's counts, or None when none answers."""
    use = read_json(USE) or {}
    host = os.environ.get("CT_GPU_HOST") or use.get("host")
    if not host:
        return None
    try:
        with socket.create_connection((host, use.get("port") or CARD_PORT), timeout=2) as conn:
            conn.sendall(json.dumps({"op": "stats", "reset": reset}).encode() + b"\n")
            return json.loads(conn.makefile("rb").readline())
    except (OSError, ValueError):
        return None


MODES = {"serve": serve, "card": card, "worker": worker, "gate": gate,
         "status": lambda: print(json.dumps({"off": card_off(), "gate": read_json(GATE), "server": card_stats()}))}


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) == 2 else None
    if mode not in MODES:
        sys.exit(f"usage: ocr_gpu.py {'|'.join(MODES)}")
    try:
        MODES[mode]()
    except Exception as e:  # the log is all a detached process has; re-raised
        if mode == "serve":
            log(f"crashed: {type(e).__name__}: {e}")
        raise
