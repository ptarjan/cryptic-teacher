"""The solution-grid reader's recogniser outputs, kept on disk by what they are of.

trove_solution_ocr.read_lights runs RapidOCR's word recogniser ~500 times a lattice (each light
in each rendering by each model): ~65 of the ~95 CPU-s of a Times solution grid's read, and the
ONNX sessions' load is ~5 s more. file_archive_org_puzzles.solved() keeps whole readings by the
reader's code (_SOLVED_CODE), so each reader fix pushed (several a day) read every grid again:
the same 1970-05-28 edition's answers-only reread took 15 s on 10-25 and 137 s on 10-26.

Here each recogniser call's (word, probabilities) is kept by its input: the light's raw cell crops
(their bytes, shapes and dtypes), the rendering (VARIANTS index) and the model (index), under an
engine version (version(): the model files' sha256, onnxruntime's version, and the code of
read_word, word_image and VARIANTS). A reader fix that cuts the same cells reads them off disk;
one that cuts others reads only those. The decision logic above (sure letters, matching, the
rules, the classifier) runs on every read, so no reading changes: the same input gives the same
recogniser output, kept exactly (its probabilities are float32 values, kept as float32).

The outputs one crop read needs are kept in one file, CROP_CACHE/<sha256 of the crop file>.json.z
(crop_scope), written atomically (a part file renamed over it): many units read at once.
A transport of results, not a reader: code_reach leaves this module out of every key
(code_reach.TRANSPORT), so solution_key() and _SOLVED_CODE do not move for an edit here."""
import base64
import hashlib
import json
import os
import re
import threading
import time
import types
import zlib
from contextlib import contextmanager
from pathlib import Path

import numpy as np

#: Where the per-crop files are kept (under the crops file_archive_org_puzzles.CROPS names).
CROP_CACHE = Path(os.path.expanduser("~/.cache/archive_org_crops")) / "grid_ocr"
#: A crop's file keeps the outputs read before alongside this read's up to this many; past it,
#: only this read's (a reader that cuts the cells otherwise leaves the old ones unused).
KEPT_MAX = 8000

#: {key: (word, (probability, ...))}: every output read or loaded this process, by its input.
_MEMO = {}
#: {tuple(model paths): version()}.
_VERSIONS = {}
_LOCAL = threading.local()
#: Lookups this process (hits, misses), for the stage log.
COUNTS = {"hit": 0, "miss": 0}


def version(models):
    """A hash of what a recogniser output depends on beyond its input: the model files `models`
    (their sha256), onnxruntime's version, and trove_solution_ocr's read_word, word_image and
    VARIANTS (code_reach)."""
    k = tuple(os.fspath(m) for m in models)
    got = _VERSIONS.get(k)
    if got is None:
        import importlib.metadata
        import code_reach
        try:
            ort = importlib.metadata.version("onnxruntime")
        except importlib.metadata.PackageNotFoundError:
            ort = None
        code = code_reach.key("trove_solution_ocr", {"read_word", "word_image", "VARIANTS"})
        sums = [[Path(m).name, hashlib.sha256(Path(m).read_bytes()).hexdigest()] for m in models]
        got = _VERSIONS[k] = hashlib.sha256(json.dumps([code, ort, sums]).encode()).hexdigest()[:16]
    return got


def recognised(crops, variant, model, models, read):
    """(word, [probabilities]) of recogniser `model` (index into `models`, the model files) on
    rendering `variant` (index) of the light whose cell images are `crops`: kept, else read()."""
    h = hashlib.blake2b(digest_size=16)
    h.update(f"{version(models)}:{variant}:{model}".encode())
    for x in crops:
        a = np.ascontiguousarray(x)
        h.update(f"|{a.dtype.str}{a.shape}".encode())
        h.update(a.tobytes())
    k = h.hexdigest()
    got = _MEMO.get(k)
    planned = getattr(_LOCAL, "plan", None)
    if planned is not None:  # plan(): asked what would be read, nothing read, nothing counted or touched
        if got is None:
            planned.setdefault(k, as_now(read))
            return "", []
        return got[0], list(got[1])
    if got is None:
        word, probs = read()
        got = (word, tuple(probs))
        _MEMO[k] = got
        COUNTS["miss"] += 1
    else:
        COUNTS["hit"] += 1
    touched = getattr(_LOCAL, "touched", None)
    if touched is not None:
        touched[k] = got
    return got[0], list(got[1])


def as_now(read):
    """`read` with the enclosing variables it reads bound to what they hold now. read_lights' read is a lambda over its loop's
    light, rendering and model: called after the loop has gone on, it would read the last light for every key."""
    if not getattr(read, "__closure__", None):
        return read
    return types.FunctionType(read.__code__, read.__globals__, read.__name__, read.__defaults__,
                              tuple(types.CellType(c.cell_contents) for c in read.__closure__))


def plan(run):
    """{key: read} of the recogniser reads run() would make that are not kept, none of them made: within it a miss
    answers ("", []) and is noted, a hit is as always. For the caller to read them at once (keep) and then run() again."""
    planned = {}
    _LOCAL.plan = planned
    try:
        run()
    except Exception:  # whatever it raises, the real run raises again
        return {}
    finally:
        _LOCAL.plan = None
    return planned


def keep(read):
    """Keep `read`, {key: (word, probs)} of reads made at once for plan()'s keys: what recognised() finds for them (and counts
    as read now, not as found)."""
    for k, (word, probs) in read.items():
        _MEMO[k] = (word, tuple(probs))
    COUNTS["miss"] += len(read)
    COUNTS["hit"] -= len(read)


def _pack(got):
    word, probs = got
    a = np.asarray(probs, dtype=np.float32)
    # Kept only where float32 holds each probability exactly (read_word's are float32 values).
    if any(float(x) != p for x, p in zip(a, probs)):
        return None
    return [word, base64.b64encode(a.tobytes()).decode()]


def _unpack(v):
    word, b = v
    return word, tuple(float(x) for x in np.frombuffer(base64.b64decode(b), dtype=np.float32))


def _load(path):
    try:
        return json.loads(zlib.decompress(path.read_bytes()))
    except (OSError, ValueError, zlib.error):
        return {}


@contextmanager
def crop_scope(image):
    """Within it, the recogniser outputs read off solution-grid crop file `image` are loaded
    from, and the new ones written to, its file under CROP_CACHE. A nested scope (read_answers
    around read_framed) is the outer one's; an image that is no file is read with no file."""
    if getattr(_LOCAL, "touched", None) is not None or not isinstance(image, (str, os.PathLike)):
        yield
        return
    try:
        name = hashlib.sha256(Path(image).read_bytes()).hexdigest()[:32]
    except OSError:
        yield
        return
    path = CROP_CACHE / f"{name}.json.z"
    kept = _load(path)
    for k, v in kept.items():
        if k not in _MEMO:
            try:
                _MEMO[k] = _unpack(v)
            except (ValueError, TypeError):
                continue
    _LOCAL.touched = touched = {}
    try:
        yield
    finally:
        _LOCAL.touched = None
        new = {k: p for k, got in touched.items() if k not in kept and (p := _pack(got)) is not None}
        if new:
            out = {**kept, **new} if len(kept) + len(new) <= KEPT_MAX else \
                {k: p for k, got in touched.items() if (p := _pack(got)) is not None}
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.part")
                tmp.write_bytes(zlib.compress(json.dumps(out, separators=(",", ":")).encode(), 6))
                tmp.replace(path)
            except OSError:
                pass


# The checks after a reading (trove_solution_ocr._crop_framed and cell_probs: answers_only's
# checked_answers, late_strips, candidate_reads, clash_reads) frame a solution-grid crop (~3 s of CPU)
# and run the cell classifier over its every cell (~18 s of process CPU on 28 cores). read_framed
# keeps both in memory for a fresh reading; a unit whose reading solved() kept on disk read nothing
# in-process and paid 22-48 s in "checked" (10-26 live). Both are kept here too, by the crop file's
# bytes (sha256), the grid and framed_version(): the same pixels frame and classify alike.

#: Where a crop's framing and cell probabilities are kept (beside the recogniser outputs).
FRAMED_CACHE = CROP_CACHE.parent / "framed"
#: {(crop path, size, mtime_ns): sha256 of its bytes}, for a crop asked of more than once a process.
_CROP_SHAS = {}
_FRAMED_VERSION = []


def framed_version():
    """A hash of what a crop's framing and cell probabilities depend on beyond the crop and grid:
    trove_solution_ocr's framings, sure_framing, block_agreement, glyph, classified and cell_model
    (code_reach), the classifier's weights (CELL_MODEL_SHA) and numpy's version."""
    if not _FRAMED_VERSION:
        import code_reach
        import trove_solution_ocr
        code = code_reach.key("trove_solution_ocr", {"framings", "sure_framing", "block_agreement", "glyph",
                                                     "classified", "cell_model", "lights", "_crop_framed",
                                                     "cell_probs"})
        _FRAMED_VERSION.append(hashlib.sha256(json.dumps(
            [code, trove_solution_ocr.CELL_MODEL_SHA, np.__version__]).encode()).hexdigest()[:16])
    return _FRAMED_VERSION[0]


def framed_paths(image, grid):
    """(framing file, probabilities file) under FRAMED_CACHE of solution-grid crop file `image` for
    `grid` (rows of text), or None for an image that is no readable file."""
    try:
        st = os.stat(image)
        k = (os.fspath(image), st.st_size, st.st_mtime_ns)
        sha = _CROP_SHAS.get(k)
        if sha is None:
            sha = _CROP_SHAS[k] = hashlib.sha256(Path(image).read_bytes()).hexdigest()[:32]
    except (OSError, TypeError):
        return None
    tail = hashlib.sha256(json.dumps([framed_version(), ["".join(r) for r in grid]]).encode()).hexdigest()[:16]
    return FRAMED_CACHE / f"{sha}.{tail}.framing.npz", FRAMED_CACHE / f"{sha}.{tail}.probs.npz"


def strips_paths(paths, cells):
    """keep_probs/kept_probs paths, beside framed_paths' `paths`, of crop_strips' own classifier batch
    over `cells` (in order): the classifier's float32 rows move with the batch they are read in (10-26:
    3 in 4 rows of a light's cells read alone differ from cell_probs' whole-grid batch, up to 3e-7, 1-2
    strips' rounded probabilities a crop), so a strip's cells are kept as the batch they were read."""
    if paths is None:
        return None
    digest = hashlib.sha256(json.dumps([[int(r), int(c)] for r, c in cells]).encode()).hexdigest()[:16]
    stem = paths[1].name[:-len(".probs.npz")]
    return None, paths[1].with_name(f"{stem}.strips.{digest}.npz")


def _scalar(x):
    # A rule's place as it was: a Python int or float, or a numpy scalar of its dtype, exactly.
    if isinstance(x, np.generic):
        return ["n", x.dtype.str, base64.b64encode(x.tobytes()).decode()]
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        raise TypeError(type(x))
    return ["i", x] if isinstance(x, int) else ["f", float.hex(x)]


def _unscalar(v):
    kind = v[0]
    if kind == "n":
        return np.frombuffer(base64.b64decode(v[2]), dtype=np.dtype(v[1]))[0]
    return int(v[1]) if kind == "i" else float.fromhex(v[1])


def _rules(xs):
    if isinstance(xs, np.ndarray):
        return {"array": True}, xs
    return {"array": False, "items": [_scalar(x) for x in xs]}, None


def _unrules(meta, arr):
    return arr.copy() if meta["array"] else [_unscalar(v) for v in meta["items"]]


def _write(path, **arrays):
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(f"{path.name}.{os.getpid()}.{threading.get_ident()}.part")
        with open(tmp, "wb") as f:
            np.savez_compressed(f, **arrays)
        tmp.replace(path)
    except (OSError, TypeError, ValueError):
        pass


def _meta(d):
    return np.frombuffer(json.dumps(d).encode(), np.uint8)


def keep_framing(paths, framing, own):
    """Keep crop framing `framing` ((gray, ys, xs), or None: no sure lattice) at framed_paths'
    `paths`; `own`: its gray is the crop file's own (read again on load, not kept)."""
    if paths is None:
        return
    if framing is None:
        _write(paths[0], meta=_meta({"none": True}))
        return
    g, ys, xs = framing
    try:
        my, ay = _rules(ys)
        mx, ax = _rules(xs)
    except TypeError:
        return
    arrays = {"meta": _meta({"none": False, "own": bool(own), "ys": my, "xs": mx})}
    if ay is not None:
        arrays["ys"] = ay
    if ax is not None:
        arrays["xs"] = ax
    if not own:
        arrays["gray"] = np.asarray(g)
    _write(paths[0], **arrays)


def kept_framing(paths, own_gray):
    """(framing,) kept at framed_paths' `paths` (None inside: no sure lattice), or None when none
    is kept or its file is unreadable; `own_gray()` reads the crop's own gray for a framing on it."""
    if paths is None:
        return None
    try:
        with np.load(paths[0], allow_pickle=False) as z:
            meta = json.loads(z["meta"].tobytes())
            if meta["none"]:
                return (None,)
            ys = _unrules(meta["ys"], z["ys"] if meta["ys"]["array"] else None)
            xs = _unrules(meta["xs"], z["xs"] if meta["xs"]["array"] else None)
            g = None if meta["own"] else z["gray"].copy()
    except Exception:  # an unreadable file (a torn zip, another layout) is none kept
        return None
    if g is None:
        try:
            g = own_gray()
        except (OSError, ValueError):
            return None
    return ((g, ys, xs),)


def keep_probs(paths, probs):
    """Keep cell_probs' {cell: probabilities} `probs` at framed_paths' `paths`, exactly (in order,
    each cell's array of its dtype)."""
    if paths is None or not probs:
        return
    cells = list(probs)
    try:
        arrays = {"cells": np.asarray(cells, dtype=np.int64).reshape(len(cells), 2),
                  "probs": np.stack([np.asarray(probs[k]) for k in cells])}
    except (ValueError, TypeError):
        return
    _write(paths[1], **arrays)


def kept_probs(paths):
    """cell_probs' {cell: probabilities} kept at framed_paths' `paths`, or None (none kept, or unreadable)."""
    if paths is None:
        return None
    try:
        with np.load(paths[1], allow_pickle=False) as z:
            cells, probs = z["cells"], z["probs"].copy()
    except Exception:  # an unreadable file is none kept
        return None
    if len(cells) != len(probs) or not len(cells):
        return None
    return {(int(r), int(c)): probs[i] for i, (r, c) in enumerate(cells)}


# The crop images under CROP_ROOT take disk the readings do not: a solution grid's crop (CROP_ROOT/solutions/<edition>_<number>.png,
# 0.7 MB each, 39,500 of them: 27 of the cache's 41 GB on 12-21, when the disk filled) is cut afresh from its page scan on every
# read (read_solution), so a crop absent is cut again by the next read of its grid, to the same bytes. The readings of it are not
# lost with it: this module's per-crop file is named by the sha256 of the crop's bytes (crop_scope), and so are the framed probabilities
# (framed_paths); both are kept whole, and the re-cut crop (the same pixels, so the same name) finds them again. The clue crops
# (CROP_ROOT/clues/<id>.png, <id>.t2.png ..., <id>.zoom.png: scan_crop's cuts of a Gale page PDF or of an archive.org leaf for the
# annotator, 26 GB on the laptop on 12-22) are cut again by scan_crop.crop when the png is missing, whatever its .json/.box/.miss
# memos say. What is kept: every JSON/npz reading (rapid, titles, solution_reads, grid_ocr, framed, cell_probs, near_strips,
# lost_text, reconstruct, retry), the fetched copies (unfiled) and clues' json/box/miss: only CROP_CAPS' images go.
CROP_ROOT = CROP_CACHE.parent
#: {folder under CROP_ROOT: the most its crop images keep, in bytes}: images re-cut from a page scan held elsewhere
#: (file_archive_org_puzzles.page for solutions; scan_crop's PDF or leaf for clues). Oldest read or cut first out.
#: solutions 8 GB (a grid is read from its crop once per reader change and not again between). clues 8 GB: an annotation run
#: reads its crop within minutes of the cut (annotate_check copies the first png, asks the model to Read the tiles from here), so
#: a day of the annotator's own cuts (~1-2 GB) fits several times over; a reread of an older id re-cuts it from the PDF.
CROP_CAPS = {"solutions": 8 * 10 ** 9, "clues": 8 * 10 ** 9}
#: A crop read or cut within this many seconds is never evicted, whatever the cap: a run that was handed its path is still reading.
CROP_MIN_AGE = 3600
#: The seconds between two passes of crop_cap_tick (stamped by CROP_STAMP's mtime, so every process of the queue shares it).
CROP_EVERY = 3600
CROP_STAMP = CROP_ROOT / ".crop_cap_stamp"
#: A crop's companions (scan_crop's tiles after the first, and a hand zoom) go and stay with its <id>.png: a crop whose
#: .png is there is not cut again, so a tile gone alone would stay gone.
_CROP_COMPANION = re.compile(r"(\.t\d+|\.zoom\d*)?\.png$")


def evict_crops(caps=None, keep=None, root=None, delete=True, now=None, min_age=CROP_MIN_AGE):
    """{folder: (bytes left, [(<id>.png path, bytes of it and its companions)] removed or, with delete=False, to remove)}: the crop
    images of each folder of `caps` (CROP_CAPS: folder -> bytes; under root, CROP_ROOT) kept to its cap, the least recently read or
    cut (the later of a file's access and modification time, a crop and its companions as one) first, none read or cut in the last
    `min_age` seconds. `keep[folder](<id>.png path)` true leaves a crop alone though it is old; it still counts toward the total
    (file_archive_org_puzzles.crop_kept: solutions' held late reads, clues' page not held anywhere else). A file that cannot be
    removed is left (and not counted as freed)."""
    root, now = Path(root or CROP_ROOT), time.time() if now is None else now
    out = {}
    for folder, cap in (CROP_CAPS if caps is None else caps).items():
        groups = {}
        try:
            with os.scandir(root / folder) as it:
                for e in it:
                    if e.name.endswith(".png"):
                        try:
                            st = e.stat()
                        except OSError:
                            continue
                        g = groups.setdefault(_CROP_COMPANION.sub("", e.name), [0, []])
                        g[0] = max(g[0], st.st_atime, st.st_mtime)
                        g[1].append((e.path, st.st_size))
        except OSError:
            continue
        total = sum(size for g in groups.values() for _, size in g[1])
        gone = []
        held = (keep or {}).get(folder)
        for stem, (seen, files) in sorted(groups.items(), key=lambda kv: kv[1][0]):
            if total <= cap or seen > now - min_age:
                break
            primary = str(root / folder / (stem + ".png"))
            if held is not None and held(primary):
                continue
            freed = 0
            for path, size in files:
                if not delete or _unlink(path):
                    freed += size
            total -= freed
            gone.append((primary, freed))
        out[folder] = (total, gone)
    return out


def _unlink(path):
    """Whether `path` was removed (or already gone)."""
    try:
        os.unlink(path)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return True


def crop_cap_tick(keep=None, every=CROP_EVERY, now=None):
    """evict_crops' result when this call took the pass (none this process or another ran in the last `every` seconds, by
    CROP_STAMP's mtime), else None. Cheap otherwise: one stat. The stamp is touched before the pass, so a crash leaves it
    for the next hour, and a second process starting meanwhile skips."""
    now = time.time() if now is None else now
    try:
        if now - CROP_STAMP.stat().st_mtime < every:
            return None
    except OSError:
        pass
    try:
        CROP_STAMP.touch()
        os.utime(CROP_STAMP, (now, now))
    except OSError:
        return None
    return evict_crops(keep=keep, now=now)
