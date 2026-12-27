"""The speed-only patches a process that reads a page here runs under: a queue's scan or read unit (edition_queue) and
`laptop_ocr.py collect`, which files what the laptop read and reads whatever the laptop could not (a page titled only by
its neighbouring issues is read further here). None changes what is read, and none moves a key.

Call install() after file_archive_org_puzzles is imported and before the first read."""


def install():
    # trove_solution_ocr.framings() kept by its picture.
    import framing_memo
    framing_memo.install()
    # Recogniser and detector runs made by the card server while one is switched on (tools/ocr_gpu.py use.json; nothing without
    # it; the same words). Before ort_memo, so a kept detector answer is never sent.
    import ocr_gpu
    ocr_gpu.install_sessions()
    # RapidOCR's detectors' answers kept by their input (the same input, the same answer).
    import ort_memo
    ort_memo.install()
    # The solution grid's recogniser reads made side by side on idle cores (each read is the same function of the same input,
    # so the same words; ocr_parallel's tokens, CT_OCR_PARALLEL=0 off).
    import grid_parallel
    grid_parallel.install()
    # trove_solution_ocr.straightened()'s 82 shear scores made side by side on idle cores (each score is a function of the
    # picture and one step, the first maximum wins as in the serial loop, so the same shears; ocr_parallel's tokens).
    import shear_parallel
    shear_parallel.install()
