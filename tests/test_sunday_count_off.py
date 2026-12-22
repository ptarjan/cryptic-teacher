"""sunday_count_off refuses a title off an unbroken weekly run (1985-11-17 read 3104 for 3106)."""
import datetime

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

D = datetime.date


def held():
    return {3101: D(1985, 10, 13), 3110: D(1985, 12, 15), 3113: D(1986, 1, 5)}


def test_two_low_inside_unbroken_run_refused():
    assert fa.sunday_count_off(3104, D(1985, 11, 17), held())


def test_right_number_kept():
    assert fa.sunday_count_off(3106, D(1985, 11, 17), held()) is None


def test_skipped_number_run_not_forced():
    h = {3267: D(1988, 12, 18), 3270: D(1989, 1, 15)}
    assert fa.sunday_count_off(3269, D(1989, 1, 1), h) is None


def test_prior_week_title_takes_next_number():
    h = {2947: D(1982, 10, 3), 2949: D(1982, 10, 17)}
    assert fa.weekly_prior_week_number(2947, D(1982, 10, 10), h) == 2948


def test_prior_week_title_refused_when_run_disagrees_or_taken():
    assert fa.weekly_prior_week_number(2947, D(1982, 10, 10), {2947: D(1982, 10, 3), 2948: D(1982, 10, 17)}) is None
    assert fa.weekly_prior_week_number(2947, D(1982, 10, 10), {2947: D(1982, 10, 3), 2948: D(1982, 10, 24)}) is None
    assert fa.weekly_prior_week_number(2947, D(1982, 10, 10), {2947: D(1982, 9, 26)}) is None


def test_run_below_title_takes_next_number():
    # the week before is not filed: the unbroken run (2705 on 01-09, 2716 on 03-27) leaves 2707 for 01-23; a title 2706 is last week's heading
    h = {2705: D(1977, 1, 9), 2716: D(1977, 3, 27)}
    assert fa.weekly_prior_week_number(2706, D(1977, 1, 23), h) == 2707
    assert fa.weekly_prior_week_number(2710, D(1977, 1, 23), h) is None
    assert fa.weekly_prior_week_number(2706, D(1977, 1, 23), {2705: D(1977, 1, 9)}) is None


def test_weekly_run_fixed_reason_shapes():
    import fix_reasons
    reason = fix_reasons.registered()["20261213_2359_weekly_run_fixed"]
    row = {"edition": "GaleTimes1999UKEnglish/1999-09-19", "inputs": "x", "readAt": "2026-11-07T21:38:17+00:00",
           "verdicts": [{"number": 601, "cause": "number-date-mismatch", "refused": "No 601 is not near the 3837 the date 1999-09-19 implies"}]}
    assert fa.sunday_implied(D(1999, 9, 19), {3825: D(1999, 9, 12), 3827: D(1999, 9, 26)}) == 3826
    assert not reason.due(row)


def test_stray_neighbour_set_aside_by_steady_held():
    # 3533 filed for 1994-06-19 (the page's 3553) is a spike off the run 3532 (01-23) .. 3559: not a witness
    h = {3529 + i: D(1994, 1, 2) + datetime.timedelta(days=7 * i) for i in range(0, 34) if i not in (6, 7, 8, 9, 10, 11)}
    h.pop(3553, None)
    h[3533] = D(1994, 6, 19)
    steady = fa.steady_held(h, fa.GALE_SUNDAY_TIMES)
    assert 3533 not in steady and 3532 in steady
    assert fa.placed(3535, D(1994, 2, 13), steady)[0] == 3535
    assert fa.sunday_count_off(3535, D(1994, 2, 13), steady) is None


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
