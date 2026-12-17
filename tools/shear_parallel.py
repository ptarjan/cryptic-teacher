"""trove_solution_ocr.straightened()'s 82 shears scored side by side on idle cores: speed only, the same answer.

straightened() picks, for each axis, the shear (41 steps) whose sheared picture has the sharpest ink profile: 82 independent
scores, each a PIL affine transform of the grid picture and a mean/diff of its ink, one after another on the unit's one thread
(framings() calls it on every new picture, 24 of 636 stack samples of live reads sat in it, 12-16; Image.transform and numpy
release the GIL). A score is a function of the picture and one step alone, so they can be made at once; max() over the scores,
taken in the steps' own order (the first maximum wins, as in max(steps, key=...)), then gives the shears the serial loop gives.

The scores are made by the unit's own thread and extra threads holding ocr_parallel's tokens (idle cores only, off the
unit's core by ocr_parallel.wide, the tokens given back when the call ends); with none free, or CT_OCR_PARALLEL=0, or when
straightened() is not the function this copy was made from (SOURCE), the call is the library's own. A thread holds one
sheared picture and its ink mask at a time (the grid's crop, about a megapixel): a few MB beside the unit's hundreds.

A sizing, like grid_parallel and framing_memo: no module a scan or solution key reaches imports this one; a queue unit
rebinds trove_solution_ocr.straightened (edition_queue), so no key moves."""
import hashlib
import inspect
import os
import sys
import threading

import ocr_parallel

#: sha1 (first 16 hex) of the straightened() source this module reproduces: another source is not wrapped.
SOURCE = "126fb89d3ff977dc"


def source_of(fn):
    return hashlib.sha1(inspect.getsource(fn).encode()).hexdigest()[:16]


def scores(score, count, extra):
    """[score(i) for i in range(count)], the calls shared between the caller's thread and `extra` more taking the next index each
    time. A call that raises is raised again on the caller's thread."""
    out = [None] * count
    todo = list(range(count - 1, -1, -1))
    lock = threading.Lock()
    err = []

    def turns():
        while True:
            with lock:
                if err or not todo:
                    return
                i = todo.pop()
            try:
                out[i] = score(i)
            except BaseException as e:
                with lock:
                    err.append(e)
                return

    def spread():
        with ocr_parallel.wide():
            turns()

    threads = [threading.Thread(target=spread, daemon=True) for _ in range(min(extra, count - 1))]
    for t in threads:
        t.start()
    turns()
    for t in threads:
        t.join()
    if err:
        raise err[0]
    return out


def parallel(straightened, sheared, np, max_shear, shear_step):
    """`straightened` with its shears scored at once. `sheared`, `np` and the step sizes are trove_solution_ocr's own."""

    def sharpness(g, axis):
        prof = (np.asarray(g) < 128).mean(axis)
        return float((np.diff(prof) ** 2).sum())

    def straight(img):
        if os.environ.get("CT_OCR_PARALLEL") == "0" or not sys.platform.startswith("linux"):
            return straightened(img)
        steps = np.arange(-max_shear, max_shear + shear_step / 2, shear_step)
        n = len(steps)
        if n < 2:
            return straightened(img)
        held = ocr_parallel.take(min(ocr_parallel.MAX_EXTRA, 2 * n - 1))
        if not held:
            return straightened(img)
        try:
            # Jobs 0..n-1 score the rows' shears (sy), n..2n-1 the columns' (sx): the serial loop's two scans.
            got = scores(lambda i: sharpness(sheared(img, 0, steps[i]), 1) if i < n
                         else sharpness(sheared(img, steps[i - n], 0), 0), 2 * n, len(held))
        except Exception:  # the library's own call meets it again, alone
            return straightened(img)
        finally:
            for fd in held:
                os.close(fd)
        sy = max(range(n), key=lambda i: got[i])
        sx = max(range(n), key=lambda i: got[n + i])
        return sheared(img, steps[sx], steps[sy])
    straight.__doc__ = straightened.__doc__
    straight.parallel_shears = True
    return straight


def install():
    """Rebind trove_solution_ocr.straightened (framings looks it up by that name)."""
    import trove_solution_ocr as T
    if getattr(T.straightened, "parallel_shears", False) or source_of(T.straightened) != SOURCE:
        return
    T.straightened = parallel(T.straightened, T.sheared, T.np, T.MAX_SHEAR, T.SHEAR_STEP)
