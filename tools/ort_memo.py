"""RapidOCR's text detector answers kept by its input, per process: speed only, no reading changes.

Both readers' engines (ch, en5) carry the same detector model, and a page's windows hand it the same image
again: the detector's answer is a function of the model and the input tensor alone. A traced cold read of Sunday
Times 1948-07-04 ran it 22 times on 13 distinct inputs (17 s of 1,022). So the last few answers of an
onnxruntime session whose model file is a detector (name holds "det") are kept by the model's path and the input
tensors' bytes, shapes and dtypes, and a caller gets copies of the arrays. The recognisers are not touched: their
inputs are never the same twice for one model (the same crops go to different models, which are different readers).

A sizing like framing_memo and ocr_parallel: no module a scan or solution key reaches imports this one; a queue unit
installs it (edition_queue)."""
import collections
import hashlib

#: Answers kept (a page's detector output is a few MB).
KEEP = 3

_KEPT = collections.OrderedDict()


def install(kept=None):
    """Patch onnxruntime.InferenceSession.run (once) to keep the detectors' answers; no onnxruntime, no change."""
    try:
        import onnxruntime
    except ImportError:
        return
    run = onnxruntime.InferenceSession.run
    if getattr(run, "memoed_det", False):
        return
    store = _KEPT if kept is None else kept

    def memoed(self, output_names, input_feed, run_options=None):
        path = str(getattr(self, "_model_path", "") or "")
        if "det" not in path.rsplit("/", 1)[-1] or not isinstance(input_feed, dict):
            return run(self, output_names, input_feed, run_options)
        try:
            import numpy as np
            h = hashlib.sha1()
            for name in sorted(input_feed):
                a = np.ascontiguousarray(input_feed[name])
                h.update(f"{name}|{a.dtype}|{a.shape}|".encode())
                h.update(a.tobytes())
            key = (path, repr(output_names), h.digest())
        except (AttributeError, TypeError, ValueError):
            return run(self, output_names, input_feed, run_options)
        got = store.get(key)
        if got is None:
            out = run(self, output_names, input_feed, run_options)
            try:
                store[key] = [a.copy() for a in out]
            except AttributeError:  # an output that is no array: not kept
                return out
            while len(store) > KEEP:
                try:
                    store.popitem(last=False)
                except KeyError:
                    break
            return out
        try:
            store.move_to_end(key)
        except KeyError:
            pass
        return [a.copy() for a in got]
    memoed.memoed_det = True
    onnxruntime.InferenceSession.run = memoed
