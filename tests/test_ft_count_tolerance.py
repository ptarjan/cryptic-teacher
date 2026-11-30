"""ft_count_off refuses a Gale FT title a few numbers off what a near filed neighbour counts to
(ftcryptic-2420 filed for 1974-03-16, 5 under the 2425 that 2419 of 03-08 counts to; the true number was 2426)."""
import datetime
import sys

import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as fa

D = datetime.date
bad = []


def check(name, got, want):
    if got != want:
        bad.append(name)
        print(f"FAIL {name}: got {got!r}, want {want!r}")
    else:
        print(f"ok   {name}")


held = {2415: D(1974, 3, 4), 2417: D(1974, 3, 6), 2419: D(1974, 3, 8), 2427: D(1974, 3, 18), 2428: D(1974, 3, 19)}
check("2420 on 03-16 refused", fa.ft_count_off(2420, D(1974, 3, 16), held) is not None, True)
check("2426 on 03-16 kept", fa.ft_count_off(2426, D(1974, 3, 16), held), None)
check("one off (a skipped holiday) kept", fa.ft_count_off(2425, D(1974, 3, 16), held), None)
far = {5000: D(2000, 1, 3), 5050: D(2000, 3, 11)}
check("a far neighbour keeps a wider tolerance", fa.ft_count_off(5033, D(2000, 2, 20), far), None)
check("tolerance grows with the gap, capped", [fa.count_tolerance(g) for g in (0, 6, 40, 10000)],
      [3, 3, 8, fa.STEADY_TOLERANCE])
sys.exit(1 if bad else 0)
