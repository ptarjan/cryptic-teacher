"""ocr_clues.read_scale keeps a Tesseract read's upscaled picture within the longest side Tesseract takes
(the queue crashed "tesseract failed (1): Image too large: (34088, 896)"), and leaves every other read at UPSCALE.

Run: python tests/test_read_scale.py"""
import _path
import ocr_clues

assert _path


def _tess():
    return next(iter(ocr_clues.TESS_MODELS))


def test_ordinary_reads_stay_at_upscale():
    assert ocr_clues.read_scale(2000, 900, _tess()) == ocr_clues.UPSCALE
    assert ocr_clues.read_scale(16383, 448, _tess()) == ocr_clues.UPSCALE
    assert ocr_clues.read_scale(100000, 448, "ch") == ocr_clues.UPSCALE


def test_wide_tesseract_strips_fit():
    for width, height in ((17044, 448), (16016, 448), (40000, 300), (600, 40000), (32767, 100), (32768, 100)):
        scale = ocr_clues.read_scale(width, height, _tess())
        assert 0 < scale <= ocr_clues.UPSCALE
        assert int(width * scale) <= ocr_clues.TESS_MAX_SIDE and int(height * scale) <= ocr_clues.TESS_MAX_SIDE, (width, height)
        # no smaller than needed: the full UPSCALE when that fits, else the side filled to the cap
        assert scale == ocr_clues.UPSCALE or max(int(width * scale), int(height * scale)) >= ocr_clues.TESS_MAX_SIDE - 1, (width, height)


def test_planes_follow_the_scale():
    from PIL import Image
    img = Image.new("L", (1001, 77), 255)
    planes = ocr_clues.upscaled_planes(img, 1.5)
    assert planes[0].size == (1501, 115), planes[0].size
    assert ocr_clues.upscaled_planes(img)[0].size == (1001 * ocr_clues.UPSCALE, 77 * ocr_clues.UPSCALE)


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            print(name, fn() or "ok", flush=True)
