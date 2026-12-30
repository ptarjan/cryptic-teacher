#!/usr/bin/env python3
"""The daily burn review, as a script and a ledger instead of a room's prose.

    python3 tools/burn_review.py                 # review the last 24h, append the row, wake on a trip
    python3 tools/burn_review.py --dry-run       # print the row and the digest, write and send nothing
    python3 tools/burn_review.py --backfill      # load tools/data/burn_review_backfill.jsonl (rows missing only)

One JSON row a day goes to ~/.cache/cryptic-burn-review.jsonl (BURN_REVIEW_LEDGER
overrides). A rerun on the same date replaces that day's row. A row is written
even when the burn did no work or the review itself broke: `status` is "ok",
"no-work" or "error" (with `error`).

A row holds, for the 24h ending now:
  puzzles, clues, usd, usd_per_clue, usd_per_puzzle   home and cloud together; a home run of a puzzle the cloud
                   had landed costs money but counts no puzzle or clue again
  home             the same five from the annotate cost ledger (home sessions)
  cloud            the same five from the cloud batches (tools/burn_cloud.py: a batch has one total, so a refused
                   puzzle's cost is its share of the batch; its puzzles are those landed or waiting to be), with
                   batches, and silent_batches / silent_puzzles: those that left no usage and are in no number
                   Rows from before these two keys hold home alone in the five.
  width_hours      {width: hours}                     from the status lines in .prereset.log and, for
                   the width and its limit, its sidecar .prereset.log.width (burn_log.py)
  cap_hours        {cap: hours}  memory, pressure, overnight, quota, load, cpu,
                   pace unknown (no pace: the last width held), waiting (nothing
                   may start), idle, none (no cap named)
  free_rate        puzzles/h the log reports at width 8+ (what width 1 loses against)
  top_causes       retry causes with sessions and post_fail_usd (the cost after a
                   first-check fail), no-lever causes dropped
  ranked           ONE list in "puzzles lost per day", biggest first:
                     width loss  = hours at width 1 x (free_rate - the done/h reported
                                   at width 1), split by the cap named at the time
                     retry loss  = post_fail_usd / home usd_per_puzzle
                     cloud loss  = cloud puzzles refused by home's checks, changed meanwhile or not brought back
                   width and retry losses are home's alone (a batch records no cause and no width-1 rate), and
                   say so; causes in tools/data/annotate_no_lever.json are not in it
  resets_left      "N of M manual resets left" from the last status line

The log carries HH:MM only (Alberta time); dates are recovered by walking back from
the file's mtime and counting each time the clock wraps. A status line holds until the
next one, at most GAP_CAP_MIN (a heartbeat is every 5 minutes), so a dead burn shows
as unlogged hours rather than as width.

  waste            the waste list (tools/burn_waste.py) from a random sample of the day's session
                   transcripts: share of spend and wall minutes by first-check failure cause, a paid
                   closing turn, other no-tool turns, refused tool calls, key names; plus estimated
                   live runs against the planned width, home and cloud together, and home's skips against starts
                   in the log; top_causes and every other item are home only
  waste.nothing    the share of the day's spend that changed nothing on the site, by class (tools/burn_nothing.py: a repeat
                   run whose work did not land, a "no change" answer, output thrown away, a run cut off, a cloud puzzle
                   that did not land), together and for home and cloud; above NOTHING_MAX (together or home) it is the
                   waste item `nothing`, raised like any other, and the digest always says the shares
  waste_raise      the item the day's wake named (None when everything is in hand)

The wake (wake.sh -q, no inference unless the room is already running) fires when the new
row, against the previous ok row, shows: a new top item in `ranked`, $/clue up more than
COST_RISE (together, home or cloud; or the cloud's over what the same kinds of puzzle cost in the week before,
burn_cloud.like_for_like, which a change of mix does not move), width-1 hours over WIDTH1_MAX, or status error/no-work; and EVERY day there is a
waste item not already in hand. That is the top of `waste` whose key is not marked in the
items file (BURN_WASTE_ITEMS, default ~/.cache/cryptic-burn-waste-items.json, seeded from
tools/data/burn_waste_seed.json), so steady waste is raised once, not daily, and an item marked
"fixed" is raised again if it is still FIXED_STILL of its size at the mark after FIXED_DAYS days:

    python3 tools/burn_review.py --mark KEY in-hand|decided|awaiting-decision|fixed [--note TEXT]
    python3 tools/burn_review.py --items              # the markings and the last list's sizes

The same hour, tools/burn_log.py's "starved" alarm fires when the planned width is 4 or more and
the mean live runs stay under half of it for 30 minutes with work queued for home, or the cloud runs under half of
its batches that long with puzzles waiting for it.
"""
import argparse
import collections
import datetime
import json
import os
import pathlib
import re
import sys
import traceback
from zoneinfo import ZoneInfo

import gitio
import json_merge
import wake_room

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

REPO = HERE.parent
ABT = ZoneInfo("America/Edmonton")
CHICAGO = ZoneInfo("America/Chicago")
LEDGER = pathlib.Path(os.environ.get("BURN_REVIEW_LEDGER") or pathlib.Path.home() / ".cache" / "cryptic-burn-review.jsonl")
BACKFILL = HERE / "data" / "burn_review_backfill.jsonl"
NO_LEVER = HERE / "data" / "annotate_no_lever.json"
ROOM = os.environ.get("BURN_REVIEW_ROOM", "web.cryptic-crosswords")
WINDOW_H = 24
GAP_CAP_MIN = 20          # a status line is trusted this long without a newer one
COST_RISE = 0.25          # $/clue up more than this vs the previous ok row
WIDTH1_MAX = 6.0          # hours at width 1 above this trips
FREE_WIDTH = 8            # "unconstrained": the done/h reported at this width or wider
KEEP_CAUSES = 5
KEEP_RANKED = 10
ITEMS = pathlib.Path(os.environ.get("BURN_WASTE_ITEMS") or pathlib.Path.home() / ".cache" / "cryptic-burn-waste-items.json")
SEED = HERE / "data" / "burn_waste_seed.json"
STATES = ("in-hand", "decided", "awaiting-decision", "fixed")
FIXED_DAYS = 2            # a "fixed" item is judged this many days after the mark
FIXED_STILL = 0.8         # ... and raised again when its weight is still this share of the weight at the mark

STATUS = re.compile(r"^(\d\d):(\d\d) ── (.*)$")
AT_ONCE = re.compile(r"^(\d+) at once(?: \(([^)]*)\))?")
DONE_H = re.compile(r"(\d+) done(?:/h| last hour)")
RESETS = re.compile(r"(\d+) of (\d+) manual resets left")
CLOUD = re.compile(r"cloud (\d+) of (\d+) batches out, (\d+) puzzles there")   # cloud_burn.status()
HOME = re.compile(r"\d+ queued(?: \((\d+) for home\))?")   # the share is there while the rest waits for the cloud
CAP_WORDS = (("overnight", "overnight"), ("pace unknown", "pace unknown"), ("pressure", "pressure"),
             ("memory", "memory"), ("usage pace", "quota"), ("load", "load"), ("cpu", "cpu"))


def cap_of(paren):
    """The binding cap a status line names, as one of CAP_WORDS' labels ('none' for no limit)."""
    for word, label in CAP_WORDS:
        if paren and word in paren:
            return label
    return "none"


# ---- the burn log --------------------------------------------------------

def dated_lines(text, mtime):
    """[(datetime ABT, text after the time)] for every line starting HH:MM, oldest first.
    The last line takes mtime's date (or the day before when its clock is later than the
    file's); going backward, a clock that jumps up by over 6h is the previous day."""
    stamped = []
    for line in text.splitlines():
        if len(line) > 6 and line[2] == ":" and line[:2].isdigit() and line[3:5].isdigit() and line[5] == " ":
            stamped.append((int(line[:2]), int(line[3:5]), line[6:]))
    out, day, nxt = [], mtime.astimezone(ABT).date(), None
    for h, m, rest in reversed(stamped):
        minutes = h * 60 + m
        if nxt is None:
            if minutes > mtime.astimezone(ABT).hour * 60 + mtime.astimezone(ABT).minute + 60:
                day -= datetime.timedelta(days=1)
        elif minutes > nxt + 360:
            day -= datetime.timedelta(days=1)
        nxt = minutes
        out.append((datetime.datetime.combine(day, datetime.time(h, m), tzinfo=ABT), rest))
    out.reverse()
    return out


def segments(lines, start, end):
    """Status-line segments clipped to [start, end): [{width, cap, hours, done_h, cloud, own}].
    width 0 covers waiting/idle/stopped, with cap waiting/quota/idle/stopped. cloud is (batches out, batches
    wanted, puzzles there) as last said, at most GAP_CAP_MIN before, else None. own is how many puzzles home had
    queued while the rest waited for the cloud, None when home could take any."""
    marks, said = [], None
    for ts, rest in lines:
        if not rest.startswith("── "):
            continue
        body = rest[3:]
        lent = CLOUD.search(body)
        if lent:
            said = (ts, tuple(map(int, lent.groups())))
        cloud = said[1] if said and ts - said[0] <= datetime.timedelta(minutes=GAP_CAP_MIN) else None
        m = AT_ONCE.match(body)
        done = DONE_H.search(body)
        done_h = int(done.group(1)) if done else None
        home = HOME.search(body)
        own = int(home.group(1)) if home and home.group(1) else None
        if m:
            marks.append((ts, int(m.group(1)), cap_of(m.group(2)), done_h, cloud, own))
        elif body.startswith("waiting:"):
            marks.append((ts, 0, "quota" if "usage pace" in body else "waiting", None, cloud, None))
        elif body.startswith("idle:"):
            marks.append((ts, 0, "idle", None, cloud, None))
        elif body.startswith("stopping:"):
            marks.append((ts, 0, "stopped", None, cloud, None))
    cap = datetime.timedelta(minutes=GAP_CAP_MIN)
    segs = []
    for i, (ts, width, label, done_h, cloud, own) in enumerate(marks):
        stop = ts + cap
        if i + 1 < len(marks):
            stop = min(stop, marks[i + 1][0])
        a, b = max(ts, start), min(stop, end)
        if b > a:
            segs.append({"width": width, "cap": label, "hours": (b - a).total_seconds() / 3600, "done_h": done_h,
                         "cloud": cloud, "own": own,
                         "start": a.timestamp(), "end": b.timestamp()})
    return segs


def last_resets(lines, start):
    found = None
    for ts, rest in lines:
        if ts >= start:
            m = RESETS.search(rest)
            if m:
                found = int(m.group(1))
    return found


def summarise_log(segs):
    width_hours, cap_hours = collections.Counter(), collections.Counter()
    for s in segs:
        width_hours[str(s["width"])] += s["hours"]
        cap_hours[s["cap"]] += s["hours"]

    def mean_rate(pick):
        use = [s for s in segs if pick(s) and s["done_h"] is not None]
        h = sum(s["hours"] for s in use)
        return sum(s["done_h"] * s["hours"] for s in use) / h if h else None

    w1 = {}
    for s in segs:
        if s["width"] == 1:
            w1[s["cap"]] = w1.get(s["cap"], 0) + s["hours"]
    return {
        "width_hours": {k: round(v, 2) for k, v in sorted(width_hours.items(), key=lambda kv: int(kv[0]))},
        "cap_hours": {k: round(v, 2) for k, v in sorted(cap_hours.items())},
        "width1_cap_hours": {k: round(v, 2) for k, v in sorted(w1.items())},
        "free_rate": mean_rate(lambda s: s["width"] >= FREE_WIDTH),
        "width1_rate": mean_rate(lambda s: s["width"] == 1),
        "logged_hours": round(sum(s["hours"] for s in segs), 2),
    }


# ---- ranking -------------------------------------------------------------

def width_losses(log):
    """Items for the ranked list: width-1 hours x the rate gap, split by cap. The overnight cap is
    the owner's rule, not a fault to fix, so it is left out."""
    free, w1 = log["free_rate"], log["width1_rate"]
    if free is None or w1 is None:
        return []
    gap = max(free - w1, 0)
    return [{"kind": "width", "key": f"width1:{cap}", "label": f"width 1 held by {cap} (home only): {h:.1f}h at {w1:.0f} done/h vs {free:.0f} unconstrained",
             "puzzles_lost": round(h * gap, 1)}
            for cap, h in log["width1_cap_hours"].items() if h * gap > 0 and cap != "overnight"]


def retry_losses(causes, usd_per_puzzle, no_lever):
    """(actionable items, dropped no-lever keys). Loss = post-fail $ / the day's $/puzzle."""
    items, dropped = [], []
    for c in causes:
        if c["key"] in no_lever:
            dropped.append(c["key"])
        elif usd_per_puzzle:
            items.append({"kind": "retry", "key": c["key"], "label": f"{c['label']}: {c['sessions']} sessions, ${c['post_fail_usd']:.2f} after the fail (home only)",
                          "puzzles_lost": round(c["post_fail_usd"] / usd_per_puzzle, 1)})
    return items, dropped


CLOUD_LOSSES = {"not_landed": "not landed at home", "moved": "changed on master meanwhile",
                "not_back": "that came back with no result"}


def cloud_losses(lost):
    """Items for the ranked list from the cloud's rows: {outcome: {puzzles, usd, causes}}. A puzzle lost is a
    puzzle. A row with `causes`, {cause: {puzzles, usd}}, is ranked cause by cause."""
    rows = []
    for k, v in lost.items():
        split = v.get("causes")
        rows += ([(f"{k}:{c}", f"{CLOUD_LOSSES[k]} ({c})", w) for c, w in split.items()] if split
                 else [(k, CLOUD_LOSSES[k], v)])
    return [{"kind": "cloud", "key": f"cloud:{key}", "puzzles_lost": w["puzzles"],
             "label": f"cloud: {w['puzzles']} puzzles {said}, ${w['usd']:.2f} of batch spend"}
            for key, said, w in rows if w["puzzles"]]


def rank(items):
    return sorted(items, key=lambda i: (-i["puzzles_lost"], i["key"]))


def read_no_lever():
    try:
        return json.loads(NO_LEVER.read_text())
    except (OSError, ValueError):
        return {}


# ---- the day's money and causes (from the existing ledgers) -----------------

def side(puzzles, clues, usd, priced_usd, priced_puzzles, priced_clues):
    """One side's five numbers; the rates are over what has a price."""
    return {"puzzles": puzzles, "clues": clues, "usd": None if usd is None else round(usd, 2),
            "usd_per_clue": round(priced_usd / priced_clues, 5) if priced_clues else None,
            "usd_per_puzzle": round(priced_usd / priced_puzzles, 4) if priced_puzzles else None}


def money(start, end):
    """The window's five numbers together, with `home` and `cloud` apart."""
    import annotate_ledger as led
    import burn_cloud
    rows = [r for r in led.read_all() if start <= led.parse(r["end"]) <= end
            and led.row_kind(r) in ("annotate", led.HINT)]   # the cloud's money comes from burn_cloud below
    p = sum(r.get("puzzles") or 0 for r in rows)
    c = sum(r.get("clues") or 0 for r in rows)
    # A row of unknown cost (a model with no price) leaves the day's dollars unknown and stays out of the rates.
    priced = [r for r in rows if r.get("cost") is not None]
    usd = sum(r["cost"] for r in priced)
    pp, pc = (sum(r.get(k) or 0 for r in priced) for k in ("puzzles", "clues"))
    home = side(p, c, usd if len(priced) == len(rows) else None, usd, pp, pc)
    batches = burn_cloud.load()
    got = burn_cloud.money(batches, start.timestamp(), end.timestamp())
    cloud = dict(side(*(got[k] for k in ("puzzles", "clues", "usd", "priced_usd", "priced_puzzles", "priced_clues"))),
                 **{k: got[k] for k in ("batches", "silent_batches", "silent_puzzles", "lost")},
                 like=burn_cloud.like_for_like(batches, start.timestamp(), end.timestamp()))
    known = home["usd"] is not None and got["usd"] is not None
    both = side(p + got["puzzles"], c + got["clues"], usd + got["priced_usd"] if known else None,
                usd + got["priced_usd"], pp + got["priced_puzzles"], pc + got["priced_clues"])
    return dict(both, home=home, cloud=cloud, priced=[usd + got["priced_usd"], pp + got["priced_puzzles"],
                                                      pc + got["priced_clues"]])


def drop_repeats(row, repeats):
    """A home run of a puzzle the cloud had landed: its money stays, its puzzle and clues are not counted twice."""
    usd, puzzles, clues = row.pop("priced")
    n, c = repeats.get("puzzles", 0), repeats.get("clues", 0)
    if n:
        row.update(side(max(row["puzzles"] - n, 0), max(row["clues"] - c, 0), row["usd"], usd,
                        max(puzzles - n, 0), max(clues - c, 0)))


def retry_causes(start, end):
    import annotate_audit as audit
    import annotate_ledger as led
    merged = {}
    for kind in ("annotate", led.HINT):
        res = audit.window_audit(start, end, kind)
        for c in res["causes"]:
            m = merged.setdefault(c["key"], {"key": c["key"], "label": c["label"], "sessions": 0, "post_fail_usd": 0.0})
            m["sessions"] += c["sessions"]
            m["post_fail_usd"] += c["cost_after_check"] or 0   # unknown: no loss is ranked from it
    out = [dict(c, post_fail_usd=round(c["post_fail_usd"], 2)) for c in merged.values() if c["post_fail_usd"] > 0]
    return sorted(out, key=lambda c: (-c["post_fail_usd"], c["key"]))


# ---- the waste list and the items file ------------------------------------

def waste_of(lines, segs, start, end):
    """burn_waste.waste_list for the window, with the planned width and the skips and starts the log gives."""
    import burn_waste
    skips, starts = burn_waste.count_log(lines, start, end)
    waste = burn_waste.waste_list(start, end, segs, skips, starts)
    # The share of the day's spend that changed nothing on the site (tools/burn_nothing.py), every session of the
    # window rather than the sample: a repeat is only seen against the session before it. Over NOTHING_MAX it is
    # a waste item like any other, raised by the daily wake until it is marked or fixed.
    import burn_nothing
    nothing = burn_nothing.analyse(start, end)
    waste["nothing"] = nothing
    it = burn_nothing.item(nothing)
    if it:
        waste["items"] = sorted(waste["items"] + [it], key=lambda i: (-i["weight"], i["key"]))
    return waste


def read_items():
    """{key: {state, date, weight, note}}: the seed file, then the items file over it."""
    out = {}
    for path in (SEED, ITEMS):
        try:
            out.update(json.loads(path.read_text()).get("items", {}))
        except (OSError, ValueError):
            pass
    return out


def item_state(items, key):
    """The marking for `key`: the exact key, or a marked key that is the head of it (`rule:wordplay_only_errors`
    covers `rule:wordplay_only_errors: wordplayOnly, but ...`)."""
    if key in items:
        return items[key]
    for k, v in items.items():
        if key.startswith(k + ":"):
            return v
    return None


def mark(key, state, note="", weight=None, today=None):
    """Write one marking to the items file (it keeps only the markings, not the seed)."""
    if state not in STATES:
        raise ValueError(f"state must be one of {', '.join(STATES)}")
    try:
        mine = json.loads(ITEMS.read_text())
    except (OSError, ValueError):
        mine = {}
    mine.setdefault("items", {})[key] = {"state": state, "date": (today or datetime.date.today()).isoformat(),
                                         "weight": weight, "note": note}
    ITEMS.parent.mkdir(parents=True, exist_ok=True)
    json_merge.write_atomic(ITEMS, json.dumps(mine, indent=1) + "\n", sync=False)


def pick_raise(waste_items, items, today):
    """The first waste item (biggest first) to wake the room with, or None: one with no marking, or one marked
    fixed FIXED_DAYS or more ago that still weighs FIXED_STILL of its weight at the mark. In-hand, decided and
    awaiting-decision items are not raised. The item comes back with a `why` note."""
    for it in waste_items or []:
        st = item_state(items, it["key"])
        if st is None:
            return dict(it, why="")
        if st["state"] != "fixed":
            continue
        age = (today - datetime.date.fromisoformat(st["date"])).days
        was = st.get("weight")
        if age >= FIXED_DAYS and (not was or it["weight"] >= FIXED_STILL * was):
            return dict(it, why=f"marked fixed {st['date']}, still {it['weight']:.1%}" + (f" against {was:.1%} then" if was else ""))
    return None


# ---- the row -------------------------------------------------------------

def build_row(now, log_path):
    start = now - datetime.timedelta(hours=WINDOW_H)
    row = {"date": now.astimezone(CHICAGO).date().isoformat(), "source": "script",
           "window_start": start.isoformat(), "window_end": now.isoformat(), "status": "ok"}
    stat = log_path.stat()
    mtime = datetime.datetime.fromtimestamp(stat.st_mtime, tz=datetime.timezone.utc)
    lines = dated_lines(log_path.read_text(errors="replace"), mtime)
    # The status line no longer says the width and its limit (tools/burn_log.py): its sidecar does, in the old form.
    side = log_path.with_name(log_path.name + ".width")
    if side.exists():
        lines = sorted(lines + dated_lines(side.read_text(errors="replace"),
                                           datetime.datetime.fromtimestamp(side.stat().st_mtime, tz=datetime.timezone.utc)),
                       key=lambda row: row[0])
    segs = segments(lines, start, now)
    log = summarise_log(segs)
    row.update(width_hours=log["width_hours"], cap_hours=log["cap_hours"], width1_hours=log["width_hours"].get("1", 0),
               free_rate=log["free_rate"], width1_rate=log["width1_rate"], logged_hours=log["logged_hours"],
               resets_left=last_resets(lines, start))
    row.update(money(start, now))
    causes = retry_causes(start, now)
    items, dropped = retry_losses(causes, row["home"]["usd_per_puzzle"], read_no_lever())
    row["top_causes"] = causes[:KEEP_CAUSES]
    row["no_lever_dropped"] = dropped
    row["ranked"] = rank(width_losses(log) + items + cloud_losses(row["cloud"]["lost"]))[:KEEP_RANKED]
    row["top_key"] = row["ranked"][0]["key"] if row["ranked"] else None
    try:
        row["waste"] = waste_of(lines, segs, start, now)
    except Exception as exc:  # the sample failing must not cost the day's row
        traceback.print_exc()
        row["waste"] = None
        row["waste_error"] = "".join(traceback.format_exception_only(type(exc), exc)).strip()[:300]
    drop_repeats(row, ((row["waste"] or {}).get("nothing") or {}).get("cloud_repeats") or {})
    if not row["puzzles"]:
        row["status"] = "no-work"
    return row


def error_row(now, exc):
    return {"date": now.astimezone(CHICAGO).date().isoformat(), "source": "script", "window_end": now.isoformat(),
            "status": "error", "error": "".join(traceback.format_exception_only(type(exc), exc)).strip()[:500],
            "puzzles": None, "clues": None, "usd": None, "usd_per_clue": None, "ranked": [], "top_key": None}


# ---- ledger and trips ----------------------------------------------------

def read_rows(path=None):
    rows = []
    try:
        for line in (path or LEDGER).read_text().splitlines():
            if line.strip():
                rows.append(json.loads(line))
    except OSError:
        pass
    return sorted(rows, key=lambda r: r["date"])


def write_rows(rows, path=None):
    path = path or LEDGER
    path.parent.mkdir(parents=True, exist_ok=True)
    json_merge.write_atomic(path, "".join(json.dumps(r) + "\n" for r in sorted(rows, key=lambda r: r["date"])), sync=False)


def cost_pairs(row, prev):
    """[(name, new, old)] to compare $/clue over, like with like: a row from before cloud was counted is home's."""
    if "home" not in row:
        return [("", row, prev)]
    if "home" not in prev:
        return [("home ", row["home"], prev)]
    return [("", row, prev), ("home ", row["home"], prev["home"]), ("cloud ", row["cloud"], prev["cloud"])]


def sides_text(row):
    if "home" not in row:
        return ""

    def one(name):
        s = row[name]
        usd, each, clue = s["usd"], s["usd_per_puzzle"], s["usd_per_clue"]
        return (f"{name} {s['puzzles']} puzzles {'cost unknown' if usd is None else f'${usd:.2f}'} "
                f"({'?' if each is None else f'${each:.3f}'}/puzzle, {'?' if clue is None else f'${clue:.4f}'}/clue)")
    silent, like = row["cloud"], row["cloud"].get("like")
    return (f" Of which {one('home')}; {one('cloud')}."
            + (f" Like for like (paper, era, whole or redo) the cloud's clues cost {like['ratio']:.2f} times the week "
               "before's." if like else "")
            + (f" {silent['silent_batches']} cloud batches ({silent['silent_puzzles']} puzzles) left no usage and are "
               "not in these numbers." if silent["silent_batches"] else ""))


def trips(row, prev):
    """Reasons to wake the room, from the new row and the previous ok row (None if none)."""
    out = []
    if row["status"] != "ok":
        out.append(f"status {row['status']}" + (f" ({row['error']})" if row.get("error") else ""))
        return out
    if row.get("top_key") and prev and prev.get("top_key") and row["top_key"] != prev["top_key"]:
        out.append("new top item")
    for name, new, old in cost_pairs(row, prev) if prev else []:
        was, now = old.get("usd_per_clue"), new.get("usd_per_clue")
        if was and now and now > was * (1 + COST_RISE):
            out.append(f"{name}$/clue {was:.4f} -> {now:.4f} (+{now / was - 1:.0%})")
    # The day before may have had other papers, and three rises of a tenth pass it one by one.
    like = (row.get("cloud") or {}).get("like")
    if like and like["ratio"] > 1 + COST_RISE:
        out.append(f"cloud $/clue is {like['ratio'] - 1:.0%} over the same kinds of puzzle in the week before")
    if (row.get("width1_hours") or 0) > WIDTH1_MAX:
        out.append(f"{row['width1_hours']:.1f}h at width 1 (limit {WIDTH1_MAX:g}h)")
    return out


def waste_text(raised, waste):
    """The wake's paragraph for the day's top waste item: the cause, its size, the evidence, how to mark it."""
    live = ""
    if waste.get("live") is not None:
        live = (f" Live runs (home and cloud) averaged about {waste['live']:g} of a planned width of {waste['planned']:g}; "
                f"at home {waste['skips']} puzzles were skipped against {waste['starts']} started.")
    ctx = waste.get("context") or {}
    mend = f" All mending after a first check is {ctx['mend_spend_share']:.0%} of spend." if ctx.get("mend_spend_share") else ""
    return (f" Top waste not in hand: {raised['label']}, {raised['weight']:.1%} of the day "
            f"(spend {raised['spend_share']:.1%}, wall minutes {raised['wall_share']:.1%})"
            + (f" [{raised['why']}]" if raised.get("why") else "") + f". Evidence: {raised['evidence']}.{live}{mend} "
            f"Sample: {waste['sample']['sessions']} sessions of {waste['sample']['files']} files. "
            f"When it is taken up: python3 tools/burn_review.py --mark '{raised['key']}' in-hand|decided|awaiting-decision|fixed.")


def digest(row, reasons, raised=None):
    top = row["ranked"][0] if row.get("ranked") else None
    head = f"Burn review {row['date']}: {'; '.join(reasons)}."
    if row["status"] != "ok":
        tail = " The burn log and cost ledger gave no usable day; check .prereset.log and the plugin's log."
    else:
        usd, rate = row["usd"], row["usd_per_clue"]
        tail = (f" {row['puzzles']} puzzles, {row['clues']} clues, "
                f"{'cost unknown' if usd is None else f'${usd:.2f}'} ({'?' if rate is None else f'${rate:.4f}'}/clue), "
                f"{row['width1_hours']:.1f}h at width 1.")
        tail += sides_text(row)
        tail += (f" Top of the ranked list: {top['label']} = {top['puzzles_lost']:g} puzzles lost/day."
                 if top else " Nothing ranked.")
        nothing = (row.get("waste") or {}).get("nothing")
        if nothing and nothing.get("usd"):
            apart = "".join(f", {s} {nothing[s]['nothing_share']:.1%}" for s in ("home", "cloud") if s in nothing)
            tail += (f" Spend that changed nothing on the site: {nothing['nothing_share']:.1%} "
                     f"({nothing['nothing_calls']} of {nothing['calls']} sessions or cloud puzzles, "
                     f"${nothing['nothing_usd']:.2f}{apart}).")
    if raised and row.get("waste"):
        tail += waste_text(raised, row["waste"])
    return head + tail + f" Full row in {LEDGER}."


def backfill(dry_run):
    have = {r["date"] for r in read_rows()}
    new = [json.loads(line) for line in BACKFILL.read_text().splitlines() if line.strip()]
    new = [r for r in new if r["date"] not in have]
    print(f"burn review: backfilling {len(new)} rows")
    if new and not dry_run:
        write_rows(read_rows() + new)
    return 0


def items_command(args):
    items = read_items()
    last = next((r for r in reversed(read_rows()) if r.get("waste")), None)
    weights = {i["key"]: i["weight"] for i in (last["waste"]["items"] if last else [])}
    if args.mark:
        key, state = args.mark
        mark(key, state, args.note, weights.get(key))
        print(f"marked {key} {state}" + (f" at {weights[key]:.1%}" if key in weights else ""))
        return 0
    for key, st in sorted(items.items()):
        print(f"{st['state']:<18} {st['date']} {key}" + (f"  was {st['weight']:.1%}" if st.get("weight") else "")
              + (f"  now {weights[key]:.1%}" if key in weights else "") + (f"  ({st['note']})" if st.get("note") else ""))
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--backfill", action="store_true")
    ap.add_argument("--log", help="burn log (default: .prereset.log in the main checkout)")
    ap.add_argument("--mark", nargs=2, metavar=("KEY", "STATE"), help="mark a waste item: " + ", ".join(STATES))
    ap.add_argument("--note", default="", help="with --mark: why")
    ap.add_argument("--items", action="store_true", help="print the markings and the last list's sizes")
    args = ap.parse_args(argv)
    if args.mark or args.items:
        return items_command(args)
    if args.backfill:
        return backfill(args.dry_run)
    now = datetime.datetime.now(datetime.timezone.utc)
    try:
        row = build_row(now, pathlib.Path(args.log) if args.log else gitio.live_checkout(REPO) / ".prereset.log")
    except Exception as exc:  # a broken review still writes its row and tells the room
        traceback.print_exc()
        row = error_row(now, exc)
    rows = [r for r in read_rows() if r["date"] != row["date"]]
    prev = next((r for r in reversed(rows) if r["status"] == "ok"), None)
    reasons = trips(row, prev)
    raised = pick_raise((row.get("waste") or {}).get("items"), read_items(), datetime.datetime.now(CHICAGO).date()) \
        if row["status"] == "ok" else None
    if raised:
        reasons.append(f"waste not in hand: {raised['label']}")
    row["waste_raise"] = raised["key"] if raised else None
    print(json.dumps(row))
    text = digest(row, reasons, raised) if reasons else None
    print(f"burn review: {'WAKE: ' + text if text else 'quiet'}")
    if args.dry_run:
        return 0
    write_rows(rows + [row])
    if text:
        rc = wake_room.wake(text, ROOM)
        if rc:
            print(f"burn review: wake.sh exited {rc}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
