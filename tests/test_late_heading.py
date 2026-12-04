"""LATE_HEADING: the heading hunts held by the alts (fa.LateAlt) are made only for a page whose first read is weak, and (LATE_ON_REACH)
only when the window loop reaches their window: a window before them that reads whole ends the loop first."""
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

CALLS = []


def hunt(name, edge):
    def make():
        CALLS.append(name)
        return edge
    return fa.LateAlt(make)


def run(weak, settle=False):
    CALLS.clear()

    def fake_read(d, found, hit, solutions, vlm_for, alt, alts, lent=None, defer=False):
        if alts is not None:
            alts.append(("plain", None))
            alts.append(("heading", hunt("heading", 500)))
            alts.append(("above", hunt("above", None)))
            alts.append(("lead", 7))
        poor = weak and not (settle and alt == ("plain", None))
        return {"weak": poor, "blank": {"1-across": "x"} if poor else {}}, object()

    saved = {n: getattr(fa, n) for n in ("_read_page", "hang_blank", "quarter_plain_short", "first_clue_cut", "indy_blank_clue",
                                          "glue_suspect")}
    saved_poor, saved_unanswered, saved_score = fa.crop_window.poor, fa.vlm.unanswered, fa.crop_window.score
    fa._read_page = fake_read
    fa.hang_blank = fa.quarter_plain_short = fa.first_clue_cut = fa.indy_blank_clue = fa.glue_suspect = lambda *a, **k: False
    fa.crop_window.poor = lambda v, **k: v["weak"]
    fa.vlm.unanswered = lambda: 0
    fa.crop_window.score = lambda v, p: (0, 0)
    seen = []
    try:
        fa._read_best_windows(None, {}, {}, [], vlm_for=False)
    except Exception as e:  # the window loop after the hunts needs a page: only the hunts are under test
        seen.append(e)
    finally:
        for n, f in saved.items():
            setattr(fa, n, f)
        fa.crop_window.poor, fa.vlm.unanswered, fa.crop_window.score = saved_poor, saved_unanswered, saved_score
    return list(CALLS)


if __name__ == "__main__":
    assert run(False) == [], "a page whose first read is not weak made a hunt"
    assert run(True) == ["heading", "above"], "a weak page makes its hunts in the order they were appended"
    assert run(True, settle=True) == [], "a window before the hunts read whole, and the hunts were made"
    alts = [("plain", None), ("heading", hunt("h", 500)), ("above", hunt("a", None)), ("lead", 7)]
    fa.resolve_alts(alts)
    assert alts == [("plain", None), ("heading", 500), ("lead", 7)], alts
    alts = [("heading", hunt("h", None)), ("above", hunt("a", 9))]
    assert fa.alts_any(alts) and alts == [("above", 9)], alts
    alts = [("heading", hunt("h", None)), ("lead", 7)]
    CALLS.clear()
    assert fa.alts_any(alts) and CALLS == [], "a window already known settles it: no hunt is made"
    alts = [("plain", None), ("heading", hunt("h2", 500))]
    CALLS.clear()
    assert fa.alts_after(alts, 0, None) and CALLS == ["h2"] and alts == [("plain", None), ("heading", 500)]
    alts = [("plain", None), ("heading", hunt("h3", 500)), ("lead", 7)]
    CALLS.clear()
    assert fa.alts_after(alts, 0, None) and CALLS == [], "a window already known decides it"
    print("ok")
