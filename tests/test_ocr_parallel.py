#!/usr/bin/env python3
# Does tools/ocr_parallel.py cut the line images into the groups RapidOCR's
# recogniser cuts them into (sorted by width/height, rec_batch_num to a group),
# give the results back in the caller's order with the elapse summed, keep a
# one-batch call on the calling thread, hold no more extra tokens than there are
# idle cores and give them back, and does CT_OCR_PARALLEL=0 turn it off?
#
#     python3 tests/test_ocr_parallel.py
#
# Offline: a fake recogniser, no RapidOCR, no onnxruntime; token files in a temp dir.
import os
import sys
import tempfile
import threading
import time
from pathlib import Path

import _path  # puts tools/ on sys.path
import numpy as np

import ocr_parallel as P

P.CORES_DIR = Path(tempfile.mkdtemp()) / "ocr_cores"
_real_cores = P._cores  # the token checks below stub it

fails = 0


def check(what, want, got):
    global fails
    if want == got:
        print(f"ok   {what}")
    else:
        print(f"FAIL {what}: want [{want}] got [{got}]")
        fails += 1


def img(w, h=10):
    return np.zeros((h, w, 3), dtype=np.uint8)


# 14 lines of distinct widths (by shuffled position), batches of 6.
widths = [90, 10, 50, 30, 130, 70, 20, 110, 60, 40, 120, 80, 100, 140]
imgs = [img(w) for w in widths]
parts = P.groups(imgs, 6)
check("three groups", [6, 6, 2], [len(g) for g in parts])
check("groups hold consecutive widths, narrowest first",
      [sorted(widths)[:6], sorted(widths)[6:12], sorted(widths)[12:]],
      [sorted(widths[i] for i in g) for g in parts])
check("every line once", list(range(14)), sorted(i for g in parts for i in g))

seen = []
threads_used = set()
# The first two batches each wait for the other: only two threads reading at once get past.
meet = threading.Barrier(2)
first_two = threading.Semaphore(2)


def read(images):
    """The fake recogniser: one batch per call, as the library does it for <= rec_batch_num lines."""
    seen.append(sorted(i.shape[1] for i in images))
    threads_used.add(threading.get_ident())
    if first_two.acquire(blocking=False):
        meet.wait(60)
    return [(f"w{i.shape[1]}", 1.0) for i in images], 0.5 * len(images)


res, elapse = P.run_groups(read, imgs, 6, 2)
check("results in the caller's order", [(f"w{w}", 1.0) for w in widths], res)
check("elapse summed", 7.0, elapse)
check("the library's groups were read", sorted(sorted(widths)[b:b + 6] for b in (0, 6, 12)), sorted(seen))
check("more than one thread read", True, len(threads_used) > 1)

res, elapse = P.run_groups(read, imgs, 6, 0)
check("no extra thread: same results", [(f"w{w}", 1.0) for w in widths], res)


# A batch's lines shared between threads: the outputs joined in the batch's order.
met_rows = threading.Barrier(3)


def rows(batch):
    met_rows.wait(60)
    return [batch * 2, batch[:, :1]]


batch = np.arange(7 * 3).reshape(7, 3)
out = P.run_rows(rows, batch, 2)
check("lines shared: outputs whole and in order", [(batch * 2).tolist(), batch[:, :1].tolist()], [o.tolist() for o in out])


def boom(images):
    raise ValueError("bad batch")


try:
    P.run_groups(boom, imgs, 6, 2)
    check("a failed batch raises", True, False)
except ValueError:
    check("a failed batch raises", True, True)

# Tokens: the box's cores less RESERVE less the units running; they are given back.
if sys.platform.startswith("linux"):
    P._cores = lambda: P.RESERVE + 1 + 5  # this unit, and 5 idle
    held = P.take(3)
    check("three tokens when five are idle", 3, len(held))
    more = P.take(3)
    check("two more, then the cores are spoken for", 2, len(more))
    check("none beyond", 0, len(P.take(3)))
    for fd in held + more:
        os.close(fd)
    check("given back on close", 3, len(P.take(3)))
    P._STATE["off"] = False
    P._cores = lambda: P.RESERVE + 1  # no idle core
    check("no idle core, no token", 0, len(P.take(3)))
    # A forked child does not keep the parent's unit slot, nor inherit a held lock.
    P._cores = lambda: P.RESERVE + 1 + 5
    pid = os.fork()
    if pid == 0:
        os._exit(0 if P._STATE["unit"] is None else 1)
    check("a forked child drops the unit slot", 0, os.waitpid(pid, 0)[1])
    os.environ["CT_OCR_PARALLEL"] = "0"
    check("kill switch: no tokens", 0, len(P.take(3)))
    del os.environ["CT_OCR_PARALLEL"]

# The wrapper around a stand-in TextRecognizer: the original on one batch, on the kill switch,
# and on a session that is not the CPU's; the pieces otherwise.
calls = []


class Fake:
    rec_batch_num = 6

    class session:
        class session:
            providers = ["CPUExecutionProvider"]

            @staticmethod
            def get_providers():
                return Fake.session.session.providers

    def __call__(self, img_list, return_word_box=False):
        calls.append(len(img_list))
        return [(f"w{i.shape[1]}", float(return_word_box)) for i in img_list], 1.0


def wrapped(fake_cls):
    original = fake_cls.__call__
    import types
    mod = types.ModuleType("rapidocr_onnxruntime.ch_ppocr_rec.text_recognize")
    mod.TextRecognizer = fake_cls
    for name in ("rapidocr_onnxruntime", "rapidocr_onnxruntime.ch_ppocr_rec"):
        sys.modules.setdefault(name, types.ModuleType(name))
    sys.modules["rapidocr_onnxruntime.ch_ppocr_rec"].text_recognize = mod
    sys.modules["rapidocr_onnxruntime.ch_ppocr_rec.text_recognize"] = mod
    P.install()
    P.install()  # twice is once
    return original


if sys.platform.startswith("linux"):
    original = wrapped(Fake)
    check("installed once", original, Fake.__call__.parallel_original)
    f = Fake()
    P._STATE["off"] = False
    out, el = f(imgs, return_word_box=True)
    check("wrapper: order and the word-box flag", [(f"w{w}", 1.0) for w in widths], out)
    check("wrapper: three batches of the library's size", [2, 6, 6], sorted(calls))
    calls.clear()
    f(imgs[:6])
    check("one batch stays whole", [6], calls)
    calls.clear()
    os.environ["CT_OCR_PARALLEL"] = "0"
    out, el = f(imgs)
    check("kill switch: one call over every line", [14], calls)
    del os.environ["CT_OCR_PARALLEL"]
    calls.clear()
    Fake.session.session.providers = ["CUDAExecutionProvider", "CPUExecutionProvider"]
    f(imgs)
    check("a GPU session: one call over every line", [14], calls)

# hook(): a recogniser module imported later is patched as it loads; none is imported by asking.
if sys.platform.startswith("linux"):
    for name in [n for n in sys.modules if n.startswith("rapidocr_onnxruntime")]:
        del sys.modules[name]
    with tempfile.TemporaryDirectory() as tmp:
        pkg = Path(tmp) / "rapidocr_onnxruntime" / "ch_ppocr_rec"
        pkg.mkdir(parents=True)
        (pkg.parent / "__init__.py").write_text("")
        (pkg / "__init__.py").write_text("")
        (pkg / "text_recognize.py").write_text("class TextRecognizer:\n    def __call__(self, img_list, return_word_box=False):\n        return [], 0.0\n")
        sys.path.insert(0, tmp)
        P.hook()
        check("asking imports nothing", False, "rapidocr_onnxruntime.ch_ppocr_rec.text_recognize" in sys.modules)
        import rapidocr_onnxruntime.ch_ppocr_rec.text_recognize as tr
        check("patched as it loads", True, hasattr(tr.TextRecognizer.__call__, "parallel_original"))
        sys.path.remove(tmp)


# A scan pinned to one core (edition_queue.pin_scan) still counts the box's cores as before the pin (set_cpus), and its extra
# threads run on the cores no pinned scan holds (spare_cpus, by the scans' ct_scan_cpu_<n>.lock flocks) and give the
# affinity back: affinity is per thread, so the caller's own stays on its core.
if sys.platform.startswith("linux") and hasattr(os, "sched_getaffinity"):
    import fcntl
    mine = os.sched_getaffinity(0)
    if len(mine) >= 3:
        keep = sorted(mine)
        P._cores = _real_cores
        P.set_cpus(keep)
        check("cores counted as set", len(keep), P._cores())
        P._cores = lambda: P.RESERVE + 1 + 5  # 5 idle again, however few cores the test box has
        tmpdir = tempfile.mkdtemp()
        import tempfile as _tf
        was_tmp = _tf.tempdir
        _tf.tempdir = tmpdir
        held_fds = []
        for cpu in keep[:2]:
            fd = os.open(os.path.join(tmpdir, P.SCAN_LOCK.format(cpu)), os.O_CREAT | os.O_RDWR, 0o666)
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            held_fds.append(fd)
        P._STATE["spare"] = (0.0, None)
        check("spare cores leave out the pinned scans'", set(keep[2:]), set(P.spare_cpus()))
        os.sched_setaffinity(0, {keep[0]})
        seen_affinity = []

        def probe(images):
            seen_affinity.append(os.sched_getaffinity(0))
            time.sleep(0.2)
            return [("w", 1.0) for _ in images], 0.1

        P.run_groups(probe, imgs, 6, 2)
        check("extra threads read off the pinned core", True, any(a == set(keep[2:]) for a in seen_affinity))
        check("the caller's thread keeps its core", {keep[0]}, os.sched_getaffinity(0))
        with P.wide():
            inside = os.sched_getaffinity(0)
        check("wide(): spare cores inside, the pin after", ({*keep[2:]}, {keep[0]}), (inside, os.sched_getaffinity(0)))
        os.sched_setaffinity(0, mine)
        for fd in held_fds:
            os.close(fd)
        _tf.tempdir = was_tmp
        P.set_cpus(mine)
        P._STATE["spare"] = (0.0, None)


# install_blocks(): each onnxruntime session's options raise malloc's thresholds first, once, the options as they were.
if sys.platform.startswith("linux"):
    import types
    utils = types.ModuleType("rapidocr_onnxruntime.utils")
    infer = types.ModuleType("rapidocr_onnxruntime.utils.infer_engine")

    class Ort:
        @staticmethod
        def _init_sess_opts(config):
            return ("opts", config)

    infer.OrtInferSession = Ort
    utils.infer_engine = infer
    for name, mod in (("rapidocr_onnxruntime.utils", utils), ("rapidocr_onnxruntime.utils.infer_engine", infer)):
        sys.modules[name] = mod
    raised = []
    P.raise_thresholds = lambda: raised.append(1)
    P.install_blocks()
    P.install_blocks()
    check("session options unchanged", ("opts", 3), Ort._init_sess_opts(3))
    check("thresholds raised once a session, wrapped once", [1], raised)
    os.environ["CT_BIG_BLOCKS"] = "0"
    Ort._init_sess_opts = staticmethod(lambda config: ("opts", config))
    P.install_blocks()
    del os.environ["CT_BIG_BLOCKS"]
    raised.clear()
    Ort._init_sess_opts(1)
    check("CT_BIG_BLOCKS=0 leaves them", [], raised)

    # install_shared(): a second engine's session for the same model file and options is the first's; other options or files
    # are their own; CT_SHARE_SESSIONS=0 leaves the class as it was.
    class Opts:
        def __init__(self, intra=1, arena=False):
            self.intra_op_num_threads, self.inter_op_num_threads, self.enable_mem_pattern = intra, 1, False
            self.enable_cpu_mem_arena, self.graph_optimization_level, self.execution_mode = arena, 99, 0

    made = []

    def make(path, sess_options=None, providers=None):
        made.append(path)
        return object()

    infer.InferenceSession = make
    os.environ["CT_SHARE_SESSIONS"] = "0"
    P.install_shared()
    check("CT_SHARE_SESSIONS=0 leaves it", make, infer.InferenceSession)
    del os.environ["CT_SHARE_SESSIONS"]
    P.install_shared()
    P.install_shared()
    one = infer.InferenceSession("det.onnx", sess_options=Opts(), providers=[("CPUExecutionProvider", {"a": 1})])
    two = infer.InferenceSession("det.onnx", sess_options=Opts(), providers=[("CPUExecutionProvider", {"a": 1})])
    check("same file and options: one session", True, one is two)
    check("made once, wrapped once", ["det.onnx"], made)
    check("other threads: its own", False, one is infer.InferenceSession("det.onnx", sess_options=Opts(2), providers=[("CPUExecutionProvider", {"a": 1})]))
    check("other file: its own", False, one is infer.InferenceSession("rec.onnx", sess_options=Opts(), providers=[("CPUExecutionProvider", {"a": 1})]))
    check("no options to read: made as asked", ["det.onnx", "det.onnx", "rec.onnx", "x.onnx"],
          (infer.InferenceSession("x.onnx", sess_options=None), made)[1])

sys.exit(1 if fails else 0)
