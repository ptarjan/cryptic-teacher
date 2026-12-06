"""A tall thin image is padded to the detector's letterbox shape, its boxes kept to the image (ocr_parallel.install_detector)."""
import sys
import types
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
try:
    import numpy as np
except ImportError:
    print("skip: no numpy")
    sys.exit(0)
import ocr_parallel

seen = []


class TextDetector:
    def __call__(self, img):
        seen.append(img.shape)
        # one box reaching into the padding, one wholly in it
        return np.array([[[2, 5], [40, 5], [40, 15], [2, 15]], [[60, 5], [90, 5], [90, 15], [60, 15]]], dtype=float), 0.1


sys.modules[ocr_parallel.DETECTOR] = types.SimpleNamespace(TextDetector=TextDetector)
ocr_parallel.install_detector()
ocr_parallel.install_detector()
boxes, _ = TextDetector()(np.zeros((800, 30, 3), dtype=np.uint8))
assert seen == [(800, 100, 3)], seen
assert len(boxes) == 1 and boxes[0][:, 0].max() == 29 and boxes[0][:, 0].min() == 2, boxes
boxes, _ = TextDetector()(np.zeros((800, 100, 3), dtype=np.uint8))
assert seen[-1] == (800, 100, 3) and len(boxes) == 2
print("ok")
