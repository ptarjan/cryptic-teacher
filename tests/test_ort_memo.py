"""ort_memo keeps a detector session's answers by its input (the model's path, the tensors' bytes, shapes and dtypes), copies to
each caller, and leaves a recogniser's run alone."""
import collections
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
try:
    import numpy as np
except ImportError:
    print("skip: no numpy")
    sys.exit(0)
import ort_memo

runs = []


class InferenceSession:
    def __init__(self, path):
        self._model_path = path

    def run(self, output_names, input_feed, run_options=None):
        runs.append(self._model_path)
        x = next(iter(input_feed.values()))
        return [x * 2.0]


fake = types.ModuleType("onnxruntime")
fake.InferenceSession = InferenceSession
sys.modules["onnxruntime"] = fake
kept = collections.OrderedDict()
ort_memo.install(kept)
ort_memo.install(kept)  # twice: patched once
det_a, det_b = InferenceSession("/m/ch_PP-OCRv4_det_infer.onnx"), InferenceSession("/m/ch_PP-OCRv4_det_infer.onnx")
rec = InferenceSession("/m/ch_PP-OCRv4_rec_infer.onnx")
x = np.arange(12, dtype=np.float32).reshape(1, 1, 3, 4)
first = det_a.run(None, {"x": x})
again = det_b.run(None, {"x": x.copy()})
assert len(runs) == 1, "a second session of the same detector model ran the same input again"
assert np.array_equal(first[0], again[0]) and again[0] is not first[0]
again[0][0, 0, 0, 0] = 99
assert det_a.run(None, {"x": x})[0][0, 0, 0, 0] == 0, "a caller's change reached the kept answer"
det_a.run(None, {"x": x + 1})
det_a.run(None, {"x": x.astype(np.float64)})
assert len(runs) == 3, "other pixels or another dtype are another answer"
rec.run(None, {"x": x})
rec.run(None, {"x": x})
assert len(runs) == 5, "a recogniser's runs are not kept"
for k in range(ort_memo.KEEP + 3):
    det_a.run(None, {"x": x + 10 + k})
assert len(kept) <= ort_memo.KEEP
print("ok")
