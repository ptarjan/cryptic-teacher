"""The solution grid's recogniser reads (trove_solution_ocr.read_lights) side by side on idle cores: speed only, the same
words.

A grid's read asks the word recogniser (RapidOCR's ch model, and the English one when present) for every light in every
rendering by every model, ~500 calls a lattice (~65 of a Times grid's ~95 CPU-s), one after another on the unit's one
thread, each a single small image: no batch for ocr_parallel's recogniser wrapper to split. The reads do not depend on one
another, so they can be made at once. read_lights is run once with grid_ocr_cache.plan (what it would read and
has not kept is noted, nothing is read), the reads are made by the unit's own thread and extra threads holding
ocr_parallel's tokens (idle cores only, at the unit's nice 19, given back when the call ends), each by read_word on its
own light's image exactly as read_lights would, and read_lights then runs as it always did and finds every
output kept. Each read is the same function of the same input, so every word and probability is what a serial read gives
(an onnxruntime session's run is safe to call from several threads, one intra-op thread each as before).

A sizing, like ocr_parallel: no module a scan or solution key reaches imports this one; a queue unit rebinds
trove_solution_ocr.read_lights (edition_queue), so no key moves. CT_OCR_PARALLEL=0 leaves read_lights alone."""
import os
import sys
import threading

import grid_ocr_cache
import ocr_parallel


def read_at_once(planned, extra):
    """{key: (word, probs)} of each (key, read) in `planned` read, by the caller's thread and `extra` more taking the next
    each time; a read that raises is left out (the real run raises it again, alone)."""
    todo = list(planned.items())
    out = {}
    lock = threading.Lock()

    def turns():
        while True:
            with lock:
                if not todo:
                    return
                key, one = todo.pop()
            try:
                out[key] = one()
            except Exception:
                continue

    def spread():
        with ocr_parallel.wide():
            turns()

    threads = [threading.Thread(target=spread, daemon=True) for _ in range(min(extra, len(todo) - 1))]
    for t in threads:
        t.start()
    turns()
    for t in threads:
        t.join()
    return out


def parallel(read_lights, recognisers):
    """`read_lights` with its recogniser reads made at once first. `recognisers` makes the sessions (once, here, on the
    caller's thread: a read asks for them by name from its own thread)."""

    def lights(lts, crop, rendered=None):
        if os.environ.get("CT_OCR_PARALLEL") == "0" or not sys.platform.startswith("linux"):
            return read_lights(lts, crop, rendered)
        # The same dict for the plan and the real run: a cell is rendered once.
        rendered = {} if rendered is None else rendered
        planned = grid_ocr_cache.plan(lambda: read_lights(lts, crop, rendered))
        if len(planned) > 1:
            held = ocr_parallel.take(min(ocr_parallel.MAX_EXTRA, len(planned) - 1))
            try:
                if held:
                    recognisers()
                    grid_ocr_cache.keep(read_at_once(planned, len(held)))
            except Exception:  # the real run meets it again, alone
                pass
            finally:
                for fd in held:
                    os.close(fd)
        planned = None  # its reads' images are not held through the real run
        return read_lights(lts, crop, rendered)
    lights.__doc__ = read_lights.__doc__
    lights.parallel_lights = True
    return lights


def install():
    """Rebind trove_solution_ocr.read_lights (read_lattice and the other readers look it up by that name)."""
    import trove_solution_ocr
    if not getattr(trove_solution_ocr.read_lights, "parallel_lights", False):
        trove_solution_ocr.read_lights = parallel(trove_solution_ocr.read_lights,
                                                  lambda: trove_solution_ocr.recognisers())
