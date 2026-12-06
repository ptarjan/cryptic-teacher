"""RapidOCR's recogniser with its batches run side by side on idle cores.

RapidOCR's TextRecognizer.__call__ sorts the line images by width/height,
cuts them into consecutive groups of rec_batch_num and runs the groups one
after the other, one onnxruntime thread each. install() wraps it so the same
groups, cut the same way and padded to the same widest line, run in a few
threads at once. Every group is read by the library's own code, so the words
are the same; only when they are read differs. (A sizing, like
ocr_clues.engine_threads, and left out of every code key the same way: no
module a key reaches imports this one. A queue unit calls hook() from
edition_queue, which patches the recogniser when RapidOCR is first imported.)

How many threads: never more than the box has idle. Machine-wide tokens are
non-blocking flocks on small files in CORES_DIR:
  unit_<k>  one per OCR process, held for its life from its first recogniser
            call, so the files held are the units running;
  x_<i>     an extra thread's token, held for the length of one call.
A call may hold tokens x_0 .. x_(n-1), n = usable cores - RESERVE - the units
running, at most MAX_EXTRA of them. A descriptor is opened in the process that
uses it, close-on-exec, and closed in a forked child (register_at_fork), so a
flock is never inherited. Without the directory, flock or Linux, or with
CT_OCR_PARALLEL=0, a call is the library's own."""
import math
import os
import sys
import threading
import time
from pathlib import Path

#: Most extra threads one recogniser call takes (the caller's thread is one more).
MAX_EXTRA = 3
#: Most units counted, most extra tokens.
MAX_UNITS = 64
MAX_TOKENS = 32
#: Cores left to everything else (the VLM client, Tesseract, the queue): CT_IDLE_MIN's, at least 2.
RESERVE = max(2, math.ceil(float(os.environ.get("CT_IDLE_MIN") or 1)))
#: Seconds a count of running units is reused.
COUNT_FOR = 2.0
CORES_DIR = Path(os.environ.get("CT_OCR_CORES_DIR") or Path.home() / ".cache" / "corpus_queue" / "ocr_cores")

_STATE = {"unit": None, "pid": None, "count": (0.0, 0), "off": False}
_LOCK = threading.Lock()
#: .busy on a thread already reading a group for run_groups: its batch is not split again.
_LOCAL = threading.local()


def _forked():
    """In a forked child: drop the parent's unit slot (closing its descriptor
    releases only the child's copy; the parent still holds the lock)."""
    fd = _STATE["unit"]
    _STATE.update(unit=None, pid=None, count=(0.0, 0))
    if fd is not None:
        try:
            os.close(fd)
        except OSError:
            pass


if hasattr(os, "register_at_fork"):
    os.register_at_fork(after_in_child=_forked)


def _open(name, create):
    flags = os.O_RDWR | getattr(os, "O_CLOEXEC", 0) | (os.O_CREAT if create else 0)
    return os.open(CORES_DIR / name, flags, 0o644)


def _cores():
    try:
        return len(os.sched_getaffinity(0))
    except (AttributeError, OSError):
        return os.cpu_count() or 1


def _claim_unit():
    """Hold a unit_<k> token for this process's life; False without one."""
    import fcntl
    if _STATE["unit"] is not None and _STATE["pid"] == os.getpid():
        return True
    CORES_DIR.mkdir(parents=True, exist_ok=True)
    for k in range(MAX_UNITS):
        fd = _open(f"unit_{k}", True)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            os.close(fd)
            continue
        _STATE.update(unit=fd, pid=os.getpid(), count=(0.0, 0))
        return True
    return False


def _units():
    """How many unit_<k> tokens are held now, this process's own among them."""
    import fcntl
    at, n = _STATE["count"]
    if time.monotonic() - at < COUNT_FOR:
        return n
    n = 0
    for k in range(MAX_UNITS):
        try:
            fd = _open(f"unit_{k}", False)
        except OSError:
            break
        try:
            fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            fcntl.flock(fd, fcntl.LOCK_UN)
        except OSError:
            n += 1
        finally:
            os.close(fd)
    _STATE["count"] = (time.monotonic(), n)
    return n


def take(want):
    """Descriptors of up to `want` extra-thread tokens held (close them to give
    them back); [] when there are none or the token files cannot be used."""
    import fcntl
    if want < 1 or os.environ.get("CT_OCR_PARALLEL") == "0" or _STATE["off"] or not sys.platform.startswith("linux"):
        return []
    try:
        with _LOCK:
            if not _claim_unit():
                return []
            n = min(MAX_TOKENS, _cores() - RESERVE - _units())
        held = []
        for i in range(max(0, n)):
            if len(held) >= want:
                break
            fd = _open(f"x_{i}", True)
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                os.close(fd)
                continue
            held.append(fd)
        return held
    except (OSError, ImportError):
        _STATE["off"] = True
        return []


def groups(img_list, batch_num):
    """The index lists the library runs one after the other: the images'
    positions sorted by width/height (its own np.argsort), cut into
    consecutive runs of batch_num."""
    import numpy as np
    width = [img.shape[1] / float(img.shape[0]) for img in img_list]
    order = [int(i) for i in np.argsort(np.array(width))]
    return [order[b:b + batch_num] for b in range(0, len(order), batch_num)]


def run_groups(read, img_list, batch_num, extra):
    """The library's (results, elapse) for img_list, each group read by
    read(images) on its own, `extra` more threads beside the caller's helping.
    Results are in img_list's order."""
    parts = groups(img_list, batch_num)
    res = [("", 0.0)] * len(img_list)
    todo = list(range(len(parts)))  # pop() takes the widest group first: the slowest starts earliest
    done = {"elapse": 0.0, "err": None}
    lock = threading.Lock()

    def work():
        was, _LOCAL.busy = getattr(_LOCAL, "busy", False), True
        try:
            turns()
        finally:
            _LOCAL.busy = was

    def turns():
        while True:
            with lock:
                if done["err"] is not None or not todo:
                    return
                g = todo.pop()
            try:
                out, elapse = read([img_list[i] for i in parts[g]])
            except BaseException as e:  # re-raised on the caller's thread
                with lock:
                    done["err"] = done["err"] or e
                return
            with lock:
                for i, one in zip(parts[g], out):
                    res[i] = one
                done["elapse"] += elapse

    threads = [threading.Thread(target=work, daemon=True) for _ in range(min(extra, len(parts) - 1))]
    for t in threads:
        t.start()
    work()
    for t in threads:
        t.join()
    if done["err"] is not None:
        raise done["err"]
    return res, done["elapse"]


def run_rows(run, batch, extra):
    """run(batch)'s outputs, the batch's lines (its rows) shared between the
    caller's thread and `extra` more. The model reads each line by itself, at
    the width the batch was padded to, so the outputs joined are the whole's."""
    from concurrent.futures import ThreadPoolExecutor
    import numpy as np
    parts = np.array_split(batch, min(extra + 1, len(batch)))
    with ThreadPoolExecutor(max(1, len(parts) - 1)) as pool:
        others = [pool.submit(run, part) for part in parts[1:]]
        out = [run(parts[0])] + [o.result() for o in others]
    return [np.concatenate(column) for column in zip(*out)]


def install_rows(session_class):
    """Wrap the model session's call once, for the readers that run the
    recogniser's batches themselves (ocr_clues.windowed_words, narrow_words)."""
    original = session_class.__call__
    if getattr(original, "parallel_original", None):
        return

    def call(self, batch):
        if (os.environ.get("CT_OCR_PARALLEL") == "0" or getattr(_LOCAL, "busy", False)
                or getattr(batch, "ndim", 0) != 4 or len(batch) < 2
                or self.session.get_providers() != ["CPUExecutionProvider"]):
            return original(self, batch)
        held = take(min(MAX_EXTRA, len(batch) - 1))
        if not held:
            return original(self, batch)
        try:
            return run_rows(lambda rows: original(self, rows), batch, len(held))
        finally:
            for fd in held:
                os.close(fd)

    call.parallel_original = original
    session_class.__call__ = call


#: The detector's module, and the height over width past which RapidOCR's own letterbox leaves an image alone though it
#: pads one as wide for its height (its config's width_height_ratio).
DETECTOR = "rapidocr_onnxruntime.ch_ppocr_det.text_detect"
TALL = 8


def install_detector():
    """Wrap TextDetector.__call__ once: an image over TALL times as tall as it is wide is padded with white on its right to that
    shape first, its boxes kept to the image. The detector enlarges every image until its short side is 736 px, and RapidOCR
    letterboxes only wide ones, so a 30 x 1421 strip of one column (top_lifted) was read as 25M pixels, at 4.7 GB in a unit of
    0.9 (a page is 4M at most)."""
    try:
        import importlib
        import numpy as np
        cls = importlib.import_module(DETECTOR).TextDetector
    except (ImportError, AttributeError):
        return
    original = cls.__call__
    if getattr(original, "tall_original", None):
        return

    def call(self, img):
        if img is None or getattr(img, "ndim", 0) != 3 or not img.shape[1] or img.shape[0] <= TALL * img.shape[1]:
            return original(self, img)
        height, width, depth = img.shape
        padded = np.full((height, -(-height // TALL), depth), 255, dtype=img.dtype)
        padded[:, :width] = img
        boxes, elapse = original(self, padded)
        if boxes is None or not len(boxes):
            return boxes, elapse
        boxes = np.array(boxes)
        boxes[..., 0] = np.minimum(boxes[..., 0], width - 1)
        # RapidOCR's own floor for a box (filter_tag_det_res): one left in the padding has no width.
        return boxes[boxes[..., 0].max(axis=1) - boxes[..., 0].min(axis=1) > 3], elapse

    call.tall_original = original
    cls.__call__ = call


def install():
    """Wrap rapidocr_onnxruntime's TextRecognizer.__call__ once (a no-op where
    it is missing)."""
    if not sys.platform.startswith("linux"):
        return
    text_recognize = sys.modules.get(TARGET)
    if text_recognize is None:
        try:
            import importlib
            text_recognize = importlib.import_module(TARGET)
        except ImportError:
            return
    install_detector()
    if getattr(text_recognize, "OrtInferSession", None) is not None:
        install_rows(text_recognize.OrtInferSession)
    cls = text_recognize.TextRecognizer
    if getattr(cls.__call__, "parallel_original", None):
        return
    original = cls.__call__

    def call(self, img_list, return_word_box=False):
        if os.environ.get("CT_OCR_PARALLEL") == "0":
            return original(self, img_list, return_word_box)
        if not isinstance(img_list, (list, tuple)) or len(img_list) <= self.rec_batch_num:
            return original(self, img_list, return_word_box)
        try:
            providers = self.session.session.get_providers()
        except Exception:  # an unknown session: the library's way
            providers = None
        if providers != ["CPUExecutionProvider"]:
            return original(self, img_list, return_word_box)
        held = take(min(MAX_EXTRA, math.ceil(len(img_list) / self.rec_batch_num) - 1))
        if not held:
            return original(self, img_list, return_word_box)
        try:
            return run_groups(lambda imgs: original(self, imgs, return_word_box), img_list,
                              self.rec_batch_num, len(held))
        finally:
            for fd in held:
                os.close(fd)

    call.parallel_original = original
    cls.__call__ = call


TARGET = "rapidocr_onnxruntime.ch_ppocr_rec.text_recognize"


class _Loader:
    """The module's own loader, install() run once it has executed."""

    def __init__(self, inner):
        self.inner = inner

    def create_module(self, spec):
        return self.inner.create_module(spec)

    def exec_module(self, module):
        self.inner.exec_module(module)
        install()


class _Finder:
    def find_spec(self, name, path=None, target=None):
        if name != TARGET:
            return None
        from importlib.machinery import PathFinder
        spec = PathFinder.find_spec(name, path)
        if spec is not None and spec.loader is not None:
            spec.loader = _Loader(spec.loader)
        return spec


def hook():
    """Have install() run when RapidOCR's recogniser module is first imported
    (now, if it has been): no RapidOCR is imported by asking."""
    if not sys.platform.startswith("linux") or os.environ.get("CT_OCR_PARALLEL") == "0":
        return
    if TARGET in sys.modules:
        install()
    elif not any(isinstance(f, _Finder) for f in sys.meta_path):
        sys.meta_path.insert(0, _Finder())
