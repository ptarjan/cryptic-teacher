"""Memory pressure for the pre-reset burn's width (tools/prereset_plan.py).

Free memory alone misses a box that is thrashing its page cache: rereading
files the kernel keeps dropping does not lower MemAvailable, but it shows in
/proc/pressure/memory ("some avg10", the share of the last 10 s some task
stalled on memory) and, once it swaps, in /proc/vmstat as swap traffic. The burn
read ~950 MB/min of cache with 7.7 GB "free" (11-14).

Swap thrash is pages cycling both ways: the kernel evicts anon pages to swap
(pswpout) and faults others back in (pswpin) in the same window. Swap-in with
no swap-out is swap draining back into memory that has room for it (a process
touching pages swapped out long ago, or swap being emptied): nothing is being
pushed out, so it is not pressure, and any stall it does cause shows in PSI.
So the swap rate here is the smaller of the two directions.

`cap(state_path, alive, now)` returns (width cap or None, words). Hot: full
avg10 AND avg60 above HOT_PSI (every task stalled at once and
sustained: thrash, not one 10 s burst), or swap cycled (both in and out) above
HOT_SWAPIN_MB_MIN since the last call, and only while the machine really stalls
(full avg10 or avg60 at or above QUIET_FULL_PSI): swap traffic with PSI at its
ambient level is not pressure, and does not refuse quiet either. While
hot the cap is 3/4 of itself (of the runs alive when not yet held; never
under 1), lowered at most once per STEP_S. Calm (not hot) for BAND_S: the cap
rises by 1 per BAND_S. Quiet (full avg60 under QUIET_FULL_PSI, swap cycled
under QUIET_SWAPIN_MB_MIN) for QUIET_S straight: it rises by RAISE_STEP per STEP_S until
it is dropped. If either file is unreadable the cap is None: the old
free-memory behaviour. State is one JSON line at state_path."""
import json
import re
import sys
import time
from pathlib import Path

#: "full" PSI (all tasks stalled), the same bar as mem_gate.PSI_MAX. Ordinary
#: ambient "some" stall of 4-6% and "full" of ~3% with no swap-in (11-17, other
#: rooms' jobs) held the cap at 1 for hours; a width-1 burn cannot lower it.
HOT_PSI = 10.0
#: Swap-in of 1-4 MB/min (pages of a 2 GB swap touched now and then) held the
#: burn at width 1-3 on 11-17 with memory room for 5-9 runs and half the week
#: unspent; real thrash is hundreds of MB/min.
HOT_SWAPIN_MB_MIN = 20.0
QUIET_SWAPIN_MB_MIN = 2.0
QUIET_S = 300
#: Quiet needs only a low swap-in rate and full avg60 under this, not some avg10:
#: ambient some of 0.5-2 from other rooms (11-17: some 0.58/1.63, full 0.26/0.64,
#: swap-in 0.10 MB/min) kept the cap out of quiet at 1-2 for hours.
#: It is also the least stall that makes swap traffic count.
QUIET_FULL_PSI = 2.0
#: Calm but not quiet (PSI between quiet and hot), the pressure is usually other
#: rooms' doing and a burn held at the floor cannot lower it; raise anyway, one
#: run per this long, so the cap never sticks at 1 for hours (11-14). One timer
#: since the last hot reading: 11-15 the quiet and band timers reset each other
#: as avg10 wobbled around 0.5, neither ever ran out, and the cap sat at 1
#: for ~24h with memory room for 8-18 runs.
BAND_S = 300
STEP_S = 120
RAISE_STEP = 2
PAGE = 4096


def read_psi(text, field="avg10", kind="some"):
    """`kind` (some, full) `field` (avg10, avg60) from /proc/pressure/memory text, None if absent."""
    m = re.search(rf"^{kind} .*?\b{field}=([\d.]+)", text or "", re.MULTILINE)
    return float(m[1]) if m else None


def read_pswpin(text, name="pswpin"):
    """The `name` counter (pswpin, pswpout: pages swapped in, out) from /proc/vmstat text."""
    m = re.search(rf"^{name} (\d+)", text or "", re.MULTILINE)
    return int(m[1]) if m else None


def _read(path):
    try:
        return Path(path).read_text()
    except OSError:
        return None


def step(state, psi, pswpin, alive, now, psi60=None, full=None, full60=None, pswpout=0):
    """(new state, cap or None, words) from the previous state and readings.
    `psi60` (some avg60) defaults to `psi`; `full`/`full60` (full avg10/avg60,
    the hot test) default to `psi`/`psi60`. `pswpin`/`pswpout` are the vmstat
    page counters; the swap rate is the smaller direction's MB/min (see the
    module doc). A state without both counters starts a new window."""
    st = dict(state or {})
    psi60 = psi if psi60 is None else psi60
    full = psi if full is None else full
    full60 = psi60 if full60 is None else full60
    rate = None
    if "pswpout" not in st:  # a state from before swap-out was read: its rate was swap-in alone
        st.pop("t", None)
        st.pop("rate", None)
    if st.get("t") is not None and st.get("pswpin") is not None and now > st["t"]:
        cycled = min(max(0, pswpin - st["pswpin"]), max(0, pswpout - st["pswpout"]))
        rate = cycled * PAGE / 1048576 / ((now - st["t"]) / 60)
    # a window shorter than 20 s is too short to call a rate
    if rate is not None and now - st["t"] < 20:
        rate = None
    else:
        st["t"], st["pswpin"], st["pswpout"] = now, pswpin, pswpout
    swap = rate if rate is not None else st.get("rate", 0.0)
    st["rate"] = swap
    # a short window's burst (new runs paging in after a reload) is not thrash
    long_win = rate is not None and now - state["t"] >= 60
    # swap traffic with no real stall is not pressure (12-09: 86 MB/min cycled,
    # some avg60 0.04, 5 GB available, held a burn to width 2 of 23; 12-21: 108
    # MB/min, some and full about 0.5, 4.6 GB available, held one to 1 of 4)
    stalled = max(full, full60) >= QUIET_FULL_PSI
    swap_hot = stalled and swap > HOT_SWAPIN_MB_MIN and (long_win or swap >= 3 * HOT_SWAPIN_MB_MIN or rate is None)
    hot = (full > HOT_PSI and full60 > HOT_PSI) or swap_hot
    quiet = (swap < QUIET_SWAPIN_MB_MIN or not stalled) and full60 < QUIET_FULL_PSI
    cap = st.get("cap")
    st.pop("band_since", None)  # pre-11-15 state: the calm timer replaced it
    if hot:
        st["quiet_since"] = st["calm_since"] = None
        if cap is None or now - st.get("moved", 0) >= STEP_S:
            # cut the cap itself: the runs alive under a held cap are few
            # (1-2 at width 1), and cutting from them dropped a cap of 6 to 1
            # on one hot reading (11-15)
            base = max(1, alive) if cap is None else cap
            cap = max(1, int(base * 3 / 4))
            st["moved"] = now
    else:
        if st.get("calm_since") is None:
            st["calm_since"] = now
        if not quiet:
            st["quiet_since"] = None
        elif st.get("quiet_since") is None:
            st["quiet_since"] = now
        since = now - st.get("moved", 0)
        if cap is not None:
            if quiet and now - st["quiet_since"] >= QUIET_S and since >= STEP_S:
                cap += RAISE_STEP
                st["moved"] = now
            elif now - st["calm_since"] >= BAND_S and since >= BAND_S:
                cap += 1
                st["moved"] = now
            if st["moved"] == now and cap > max(alive, 1) + RAISE_STEP:
                cap = None
    st["cap"] = cap
    words = f"pressure some avg10 {psi:.2f} avg60 {psi60:.2f}, full avg10 {full:.2f} avg60 {full60:.2f}, swap cycled {swap:.2f} MB/min" + (
        f", held to {cap}" if cap is not None else "")
    return st, cap, words


def cap(state_path, alive, now=None, psi_text=None, vmstat_text=None):
    """(cap or None, words or None); None, None when either file is missing."""
    now = time.time() if now is None else now
    psi_text = _read("/proc/pressure/memory") if psi_text is None else psi_text
    psi, psi60 = read_psi(psi_text), read_psi(psi_text, "avg60")
    vmstat = _read("/proc/vmstat") if vmstat_text is None else vmstat_text
    pin, pout = read_pswpin(vmstat), read_pswpin(vmstat, "pswpout")
    if psi is None or pin is None or pout is None:
        return None, None
    try:
        state = json.loads(Path(state_path).read_text())
    except (OSError, ValueError):
        state = None
    full, full60 = read_psi(psi_text, kind="full"), read_psi(psi_text, "avg60", "full")
    state, held, words = step(state, psi, pin, alive, now, psi60, full, full60, pout)
    try:
        Path(state_path).write_text(json.dumps(state) + "\n")
    except OSError:
        pass
    return held, words


def self_test():
    bad = 0

    def check(label, got, want):
        nonlocal bad
        if got != want:
            print(f"FAIL mem_pressure {label}: {got} (want {want})", file=sys.stderr)
            bad += 1
    check("psi", read_psi("some avg10=2.50 avg60=1.00 avg300=0.10 total=5\nfull avg10=0.00"), 2.5)
    check("psi missing", read_psi(""), None)
    check("pswpin", read_pswpin("pgpgin 5\npswpin 77\n"), 77)
    check("pswpout", read_pswpin("pswpin 77\npswpout 9\n", "pswpout"), 9)
    s, c, _ = step(None, 0.1, 0, 20, 1000)
    check("first quiet", c, None)
    s, c, _ = step(s, 12.0, 0, 20, 1060)
    check("hot lowers", c, 15)
    s, c, _ = step(s, 12.0, 0, 15, 1100)
    check("hot rate-limited", c, 15)
    s, c, _ = step(s, 12.0, 0, 15, 1200)
    check("hot again", c, 11)
    s, c, _ = step(s, 0.6, 0, 11, 1300, 0.6, 3.0, 3.0)
    check("band holds", c, 11)
    s, c, _ = step(s, 0.1, 0, 11, 1400)
    s, c, _ = step(s, 0.1, 0, 11, 1600)
    check("band raises before quiet sustained", c, 12)
    s, c, _ = step(s, 0.1, 0, 12, 1750)
    check("quiet raises", c, 14)
    s, c, _ = step(s, 0.1, 0, 14, 1900)
    check("raises stepwise", c, 16)
    check("avg60", read_psi("some avg10=2.50 avg60=1.25 avg300=0.10 total=5", "avg60"), 1.25)
    # 11-15: a 10 s burst (avg10 hot, avg60 calm) is another room's blip, not a cut
    s, c, _ = step({"t": 0, "pswpin": 0, "cap": 6, "moved": 0}, 15.0, 0, 1, 1000, psi60=0.4)
    check("avg10 spike alone holds", c, 6)
    # 11-15: hot under a held cap cuts the cap, not the 1 run alive (was 6 -> 1)
    s, c, _ = step({"t": 0, "pswpin": 0, "cap": 6, "moved": 0}, 15.0, 0, 1, 1000, psi60=12.0)
    check("hot cuts the cap, not alive", c, 4)
    # 11-15: avg10 wobbling around 0.5 still accrues calm time and climbs
    s = {"t": 0, "pswpin": 0, "cap": 1, "moved": 0}
    for i in range(12):
        s, c, _ = step(s, 0.3 if i % 2 else 0.7, 0, 1, 60 * (i + 1))
    check("wobble climbs", c, None)
    # 11-17: ambient some 5 / full 3 with no swap-in is not hot
    s, c, _ = step({"t": 0, "pswpin": 0, "cap": 6, "moved": 0}, 5.0, 0, 1, 1000, 4.0, 3.0, 3.0)
    check("ambient stall holds", c, 6)
    s, c, _ = step({"t": 0, "pswpin": 0, "cap": 6, "moved": 0}, 5.0, 0, 1, 1000, 4.0, 12.0, 11.0)
    check("full stall cuts", c, 4)
    check("full", read_psi("some avg10=1 avg60=2\nfull avg10=3.5 avg60=1", kind="full"), 3.5)
    # swap cycling: 8192 pages = 32 MB in and out over a minute is hot with a stall
    z = {"t": 0, "pswpin": 0, "pswpout": 0}
    s, c, _ = step(dict(z, cap=None), 0.0, 8192, 8, 60, 2.6, pswpout=8192)
    check("swap cycling hot", c, 6)
    # 12-21: 108 MB/min cycled, some 0.47/0.52, full 0.47/0.51, no run alive: held to 1 of 4
    s, c, _ = step(dict(z, cap=None), 0.47, 27648, 0, 60, 0.52, 0.47, 0.51, pswpout=27648)
    check("swap cycling under an ambient stall is not hot", c, None)
    # 12-09: 86 MB/min cycled, some 0.00/0.04, full 0.00/0.03: no stall, not hot, and quiet
    s, c, _ = step(dict(z, cap=4, moved=0), 0.0, 22000, 8, 60, 0.04, 0.0, 0.03, pswpout=22000)
    check("swap cycling without a stall is not hot", c, 4)
    s, c, _ = step(dict(s, quiet_since=0), 0.0, 44000, 8, 60 + QUIET_S, 0.04, 0.0, 0.03, pswpout=44000)
    check("swap cycling without a stall is quiet", c, 6)
    s, c, _ = step(dict(z, cap=None), 0.0, 100, 8, 60, pswpout=100)
    check("swap cycling small", c, None)
    # 11-26: 107 MB/min in, nothing out, swap used falling 0.8 -> 0.0 GB, full PSI
    # under 1, 5 GB available: swap draining into room, which cut a width of 5 to 1
    s, c, _ = step(dict(z, cap=None), 0.7, 27392, 5, 60, 8.7, 0.7, 6.6, pswpout=0)
    check("swap draining is not hot", c, None)
    s, c, _ = step(dict(z, cap=None), 0.0, 27392, 5, 60, pswpout=40)
    check("one-way swap with a trickle out is not hot", c, None)
    # a state written before swap-out was read starts a new window, its old rate dropped
    s, c, _ = step({"t": 0, "pswpin": 0, "rate": 50.0, "cap": None}, 0.0, 99999, 8, 60, pswpout=99999)
    check("old state restarts the window", (c, s["rate"], s["pswpout"]), (None, 0.0, 99999))
    # band with swap-in quiet: holds, then creeps up after BAND_S
    s, c, _ = step({"t": 0, "pswpin": 0, "cap": 1, "moved": 0}, 0.5, 0, 1, 60, 0.5, 3.0, 3.0)
    check("band floor holds", c, 1)
    s, c, _ = step(s, 0.5, 0, 1, 60 + BAND_S, 0.5, 3.0, 3.0)
    check("band creeps up", c, 2)
    s, c, _ = step(s, 0.5, 0, 2, 120 + BAND_S, 0.5, 3.0, 3.0)
    check("band creep rate-limited", c, 2)
    # 11-17: ambient some 0.6/1.6, full 0.3/0.6, no swap-in is quiet: climbs
    s = {"t": 0, "pswpin": 0, "cap": 1, "moved": 0}
    s, c, _ = step(s, 0.6, 0, 3, 100, 1.6, 0.3, 0.6)
    s, c, _ = step(s, 0.6, 0, 3, 100 + QUIET_S + STEP_S, 1.6, 0.3, 0.6)
    check("ambient some still quiet", c, 1 + RAISE_STEP)
    # a 10 MB burst over a 30 s window is 20 MB/min: not hot; 100 MB/min is
    s, c, _ = step(dict(z, cap=4, moved=0), 0.0, 3000, 8, 30, pswpout=3000)
    check("short burst holds", c, 4)
    s, c, _ = step(dict(z, cap=4, moved=-1000), 2.6, 12000, 8, 30, pswpout=12000)
    check("huge short burst cuts", c, 3)
    return bad


if __name__ == "__main__":
    sys.exit(1 if self_test() else 0)
