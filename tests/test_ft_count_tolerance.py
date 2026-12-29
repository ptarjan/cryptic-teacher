"""ft_count_off refuses a Gale FT title a few numbers off what a near filed neighbour counts to
(ftcryptic-2420 filed for 1974-03-16, 5 under the 2425 that 2419 of 03-08 counts to; the true number was 2426)."""
import datetime
import sys
import tempfile
from pathlib import Path

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa
from _check import got_want_line as check, fails

D = datetime.date

held = {2415: D(1974, 3, 4), 2417: D(1974, 3, 6), 2419: D(1974, 3, 8), 2427: D(1974, 3, 18), 2428: D(1974, 3, 19)}
check("2420 on 03-16 refused", fa.ft_count_off(2420, D(1974, 3, 16), held) is not None, True)
check("2426 on 03-16 kept", fa.ft_count_off(2426, D(1974, 3, 16), held), None)
check("one off (a skipped holiday) kept", fa.ft_count_off(2425, D(1974, 3, 16), held), None)
far = {5000: D(2000, 1, 3), 5050: D(2000, 3, 11)}
check("a far neighbour keeps a wider tolerance", fa.ft_count_off(5033, D(2000, 2, 20), far), None)
check("tolerance grows with the gap, capped", [fa.count_tolerance(g) for g in (0, 6, 40, 10000)],
      [3, 3, 8, fa.STEADY_TOLERANCE])
# A stoppage (no FT 1972-07-23..27): the title is the number the editions held count to (ftcryptic-1929).
with tempfile.TemporaryDirectory() as d:
    fa.CACHE = Path(d)
    for day in (21, 22, 28, 29):
        (fa.CACHE / "GaleFT1972UKEnglish" / f"1972-07-{day}").mkdir(parents=True)
    stopped = {1926: D(1972, 7, 20), 1930: D(1972, 7, 29)}
    check("1929 after the stoppage kept", fa.ft_count_off(1929, D(1972, 7, 28), stopped), None)
    check("1923 after it is not", fa.ft_count_off(1923, D(1972, 7, 28), stopped) is not None, True)
sys.exit(1 if fails else 0)
