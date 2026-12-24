#!/usr/bin/env python3
"""Where the burn's money and wall time go, from a random sample of the last day's session transcripts.

    python3 tools/burn_waste.py                 # 24h ending now, SAMPLE sessions, ranked
    python3 tools/burn_waste.py --hours 48 --sample 600 --json

tools/burn_review.py calls waste_list() every day; this is also the cost split that was a
one-off hand study (cryptic-burn-spend-split.md), kept as a tool so the numbers can be re-derived.

A burn session is a transcript under projects/*cryptic*/ that tools/annotate_audit.session_kind
calls "annotate" or "hint". SAMPLE of the files modified in the window are read (seeded by the
date, so a rerun on the same day reads the same ones). Every share is of the sampled sessions'
list-price spend (token_prices.PRICES) or of their active wall time (gaps between records,
a gap over IDLE_GAP_S counted as idle). Items, each with `weight` = the larger of its spend share and
its wall share, the number the review ranks on:

  rule:<name>      first-check failure cause: the spend and wall time AFTER the first check, in sessions
                   whose first check named the rule (a session with two rules counts under both). A name
                   is a validator ERROR's check, or a section of the report that fails the run without an
                   ERROR line ("re-narrated walkthrough(s)", "answer leak(s)"): annotate_audit sees only the first
  closing          a text-only last turn: the run's paid "ok" after its work was done
  nonwork          other turns that ran no tool
  refused          tool calls the permission layer refused, priced as the turn that made each
  keys             key names in the annotation files the runs wrote (KEY_TOKENS output tokens each)
  width:live       capacity left idle while puzzles are queued, home and cloud together, over the times home may
                   run (its planned width above 0). Home: estimated live sessions (sampled active time, scaled to
                   the files not sampled) against the planned width the burn log reported, or the puzzles home had
                   queued when those were fewer: the rest wait for the cloud by design. Cloud, from the log's
                   "cloud X of Y batches out, Z puzzles there": Y batches of cloud_burn.RUN_WIDTH runs wanted, of
                   which at most X batches' worth and at most Z run (waiting puzzles count as running: an upper
                   bound). Weight is the capacity lost
  Every other item comes from home transcripts and the home launch loop, and says "(home only)".
  skips:crowd      puzzles skipped against puzzles started in the burn log, weighted by the capacity lost

`mend` (all spend after a failing first check) is reported as context, never raised: the rules are
its parts.
"""
import argparse
import collections
import datetime
import json
import random
import re
import sys

import annotate_audit as audit
import token_prices
import cloud_burn
import turn_cost

SAMPLE = 300
IDLE_GAP_S = 600           # a gap between records longer than this is the run waiting, not working
LIVE_FLOOR = 0.75          # live/planned under this makes width and skips items
KEEP_ITEMS = 12
REFUSED_KINDS = set(audit.REFUSED.values())
STARTED = re.compile(r"^\d\d:\d\d ▶ started (\d+):")
SKIPPED = re.compile(r"^\d\d:\d\d ✗ \S+(?: \d+)? skipped:")


KEY_TOKENS = 3             # a JSON key costs about this many output tokens: quote, name, quote and colon


def _key_count(node):
    """Keys in a parsed annotation file."""
    if isinstance(node, dict):
        return len(node) + sum(_key_count(v) for v in node.values())
    if isinstance(node, list):
        return sum(_key_count(v) for v in node)
    return 0


FINAL_LINE = re.compile(r"^annotate_check \S+: (.*)$", re.M)


def check_issues(report):
    """The sections of a solo check's final line that fail the run without an ERROR line:
    "3 re-narrated walkthrough(s)" gives "re-narrated walkthrough(s)". [] for a clean or advisory report."""
    m = FINAL_LINE.search(report)
    out = []
    for part in (m.group(1).split(", ") if m else []):
        if re.match(r"\d+ (ERROR|warn)\b|applied|index refreshed|clean|STOPPED", part) or "— done" in part:
            continue
        out.append(re.sub(r"^\d+ ", "", part).strip())
    return out


def read_facts(path):
    """One transcript's turns: [{cost, tools, wall_s, refused, key_usd}], active seconds, first/last time.
    A message id's records (one per block) are one turn; wall_s is the time since the record before it."""
    turns = collections.OrderedDict()
    calls, prev, model = {}, None, None
    check_ids, first_check = set(), None
    active = t0 = t1 = 0.0
    errs = collections.defaultdict(int)
    try:
        fh = open(path, "rb")
    except OSError:
        return None
    with fh:
        for raw in fh:
            try:
                rec = json.loads(raw)
            except ValueError:
                continue
            if not rec.get("timestamp"):
                continue
            now = audit.parse_ts(rec["timestamp"]).timestamp()
            t0 = t0 or now
            t1 = now
            if prev is not None and now > prev:
                active += min(now - prev, IDLE_GAP_S)
            msg = rec.get("message") or {}
            if rec.get("type") == "assistant":
                model = msg.get("model") or model
                mid = msg.get("id") or rec.get("uuid")
                t = turns.setdefault(mid, {"usage": None, "tools": 0, "wall_s": 0.0, "refused": 0, "key_usd": 0.0, "keys": 0, "model": model})
                t["usage"] = msg.get("usage") or t["usage"]
                t["model"] = model
                t["wall_s"] += min(max(now - prev, 0.0), IDLE_GAP_S) if prev is not None else 0.0
                for b in msg.get("content") or []:
                    if isinstance(b, dict) and b.get("type") == "tool_use":
                        t["tools"] += 1
                        inp = b.get("input") or {}
                        cmd = inp.get("command") or inp.get("file_path") or ""
                        calls[b.get("id")] = (b.get("name"), cmd, mid)
                        if b.get("name") == "Bash" and "annotate_check" in cmd and "annotate_bag" not in cmd:
                            check_ids.add(b.get("id"))
                        if b.get("name") == "Write" and audit.WRITE_ANN.search(cmd):
                            body = str(inp.get("content") or "")
                            try:
                                keys = _key_count(json.loads(body))
                            except ValueError:
                                keys = 0
                            t["keys"] += keys
                            p = token_prices.price(model)
                            if p:
                                t["key_usd"] += keys * KEY_TOKENS * p[1] / 1e6
            elif rec.get("type") == "user":
                content = msg.get("content")
                for b in content if isinstance(content, list) else []:
                    if isinstance(b, dict) and b.get("type") == "tool_result" and first_check is None \
                            and b.get("tool_use_id") in check_ids:
                        first_check = audit.text_of(b.get("content"))
                    if isinstance(b, dict) and b.get("type") == "tool_result" and b.get("is_error") and b.get("tool_use_id") in calls:
                        tool, cmd, mid = calls[b["tool_use_id"]]
                        kind = audit.tool_error_kind(tool, cmd, audit.text_of(b.get("content")))
                        if kind in REFUSED_KINDS:
                            turns[mid]["refused"] += 1
                            errs[kind] += 1
            prev = now
    out = []
    for t in turns.values():
        cost = token_prices.cost(t["model"], t["usage"]) if t["usage"] else None
        out.append(dict(t, cost=cost or 0.0))
    return {"turns": out, "active_s": active, "t0": t0, "t1": t1, "refused_kinds": dict(errs),
            "issues": check_issues(first_check or "")}


def sample_paths(start, end, n, seed):
    """(sampled paths, files modified in the window): the sample is seeded, so the same day reads the same files."""
    lo, hi = start.timestamp(), end.timestamp()
    found = []
    for p in turn_cost.CLAUDE_DIR.glob("projects/*cryptic*/*.jsonl"):
        try:
            if lo <= p.stat().st_mtime <= hi:
                found.append(p)
        except OSError:
            continue
    found.sort()
    return random.Random(seed).sample(found, min(n, len(found))), len(found)


def analyse(start, end, n=SAMPLE, seed=None):
    """The sample's totals and items (without the burn-log items): see the module docstring."""
    seed = seed if seed is not None else end.date().toordinal()
    paths, candidates = sample_paths(start, end, n, seed)
    templates = audit.load_templates(audit.validator_source())
    retired = audit.retired_templates(start, templates)
    tot = collections.Counter()
    rules = collections.defaultdict(lambda: collections.Counter())
    first_checks = collections.Counter()
    refused_kinds = collections.Counter()
    sessions = 0
    spans = []                 # (first, last record time) of each sampled burn session
    for path in paths:
        s = None
        for kind in ("annotate", "hint"):
            s = audit.read_session(path, templates, retired, kind)
            if s:
                break
        if not s or s["cost"] is None:
            continue
        f = read_facts(path)
        if not f or not f["turns"]:
            continue
        sessions += 1
        tot["usd"] += s["cost"]
        tot["wall_s"] += f["active_s"]
        spans.append((f["t0"], f["t1"]))
        tot["turns"] += len(f["turns"])
        turns = f["turns"]
        for i, t in enumerate(turns):
            if t["tools"] == 0:
                key = "closing" if i == len(turns) - 1 else "nonwork"
                tot[key + "_usd"] += t["cost"]
                tot[key + "_wall_s"] += t["wall_s"]
                tot[key + "_turns"] += 1
            if t["refused"]:
                tot["refused_usd"] += t["cost"]
                tot["refused_wall_s"] += t["wall_s"]
                tot["refused_calls"] += t["refused"]
            tot["keys_usd"] += t["key_usd"]
            tot["keys_n"] += t["keys"]
        if f["refused_kinds"]:
            tot["refused_sessions"] += 1
        for k, v in f["refused_kinds"].items():
            refused_kinds[k] += v
        first_checks["units"] += s["first_units"]
        issues = set(f["issues"])
        first_checks["failed"] += bool(s["first_failed"] or issues)
        if s["first_failed"] or issues:
            tot["mend_usd"] += s["cost_after_check"]
            tot["mend_wall_s"] += s["wall_after_check_min"] * 60
            tot["mend_sessions"] += 1
        for rule in set(s["first_rules"]) | issues:
            r = rules[rule]
            r["sessions"] += 1
            r["usd"] += s["cost_after_check"]
            r["wall_s"] += s["wall_after_check_min"] * 60
            r["turns"] += s["turns_after_check"]
    return {"sessions": sessions, "sampled": len(paths), "candidates": candidates, "tot": tot, "rules": rules,
            "first_checks": first_checks, "refused_kinds": refused_kinds, "spans": spans}


def _share(part, whole):
    return part / whole if whole else 0.0


def _item(key, label, usd, wall_s, tot, evidence, **extra):
    spend, wall = _share(usd, tot["usd"]), _share(wall_s, tot["wall_s"])
    return dict({"key": key, "label": label, "spend_share": round(spend, 4), "wall_share": round(wall, 4),
                 "weight": round(max(spend, wall), 4), "evidence": evidence}, **extra)


def items_of(res):
    """Ranked items from analyse()'s result (largest weight first), plus the aggregate context."""
    tot, n = res["tot"], res["sessions"]
    if not n or not tot["usd"]:
        return [], {}
    out = []
    fc = res["first_checks"]
    for rule, r in res["rules"].items():
        out.append(_item(f"rule:{rule}", f"first check fails on '{rule}'", r["usd"], r["wall_s"], tot,
                         f"{r['sessions']} of {n} sampled sessions failed their first check on it; "
                         f"${r['usd']:.2f} and {r['wall_s'] / 60:.0f} min after that check, {r['turns']} turns "
                         f"(of ${tot['usd']:.2f} and {tot['wall_s'] / 60:.0f} min sampled)"))
    for key, name, what in (("closing", "a paid closing turn after the work", "last turns that ran no tool"),
                            ("nonwork", "turns that run no tool before the last", "mid-run turns with no tool call")):
        c = tot[key + "_turns"]
        if c:
            out.append(_item(key, name, tot[key + "_usd"], tot[key + "_wall_s"], tot,
                             f"{c} {what} in {n} sampled sessions: ${tot[key + '_usd']:.2f}, {tot[key + '_wall_s'] / 60:.0f} min"))
    if tot["refused_calls"]:
        kinds = ", ".join(f"{k} x{v}" for k, v in res["refused_kinds"].most_common(3))
        out.append(_item("refused", "tool calls the permission layer refused", tot["refused_usd"], tot["refused_wall_s"], tot,
                         f"{tot['refused_calls']} calls in {tot['refused_sessions']} of {n} sampled sessions ({kinds}); "
                         f"priced as the turns that made them: ${tot['refused_usd']:.2f}"))
    if tot["keys_usd"]:
        out.append(_item("keys", "key names in the annotation files the runs write", tot["keys_usd"], 0, tot,
                         f"{tot['keys_n']} keys written, about {KEY_TOKENS} output tokens each: ${tot['keys_usd']:.2f} of the sample"))
    context = {"mend_spend_share": round(_share(tot["mend_usd"], tot["usd"]), 4),
               "mend_wall_share": round(_share(tot["mend_wall_s"], tot["wall_s"]), 4),
               "first_check_fail_rate": round(_share(fc["failed"], fc["units"]), 4),
               "usd_per_session": round(tot["usd"] / n, 4), "wall_min_per_session": round(tot["wall_s"] / n / 60, 2)}
    return sorted(out, key=lambda i: (-i["weight"], i["key"])), context


def cloud_estimate(segs):
    """(live, planned) cloud runs, the means over the same segments live_estimate takes."""
    run = [s for s in segs if s["width"] > 0]
    hours = sum(s["hours"] for s in run)
    if not hours:
        return 0.0, 0.0
    live = planned = 0.0
    for s in run:
        out, want, there = s.get("cloud") or (0, 0, 0)
        live += min(there, out * cloud_burn.RUN_WIDTH) * s["hours"]
        planned += want * cloud_burn.RUN_WIDTH * s["hours"]
    return round(live / hours, 2), round(planned / hours, 2)


def home_planned(segs):
    """The mean of the runs home could have had going, over the same segments: its width, or what it had queued."""
    run = [s for s in segs if s["width"] > 0]
    hours = sum(s["hours"] for s in run)
    could = sum((s["width"] if s.get("own") is None else min(s["width"], s["own"])) * s["hours"] for s in run)
    return round(could / hours, 2) if hours else 0.0


def live_estimate(res, segs):
    """Mean live sessions over the burn log's running segments ({width, start, end}, width above 0): the sampled
    sessions' time inside those segments, scaled up to every file of the window. None when there is nothing to scale."""
    run = [s for s in segs if s["width"] > 0]
    secs = sum(s["end"] - s["start"] for s in run)
    if not secs:
        return None
    if not res["candidates"]:
        return 0.0      # no session file at all: home ran nothing
    if not res["sessions"] or not res["sampled"]:
        return None
    inside = sum(max(0.0, min(t1, s["end"]) - max(t0, s["start"])) for t0, t1 in res["spans"] for s in run)
    burn_files = res["candidates"] * res["sessions"] / res["sampled"]
    return round(inside * burn_files / res["sessions"] / secs, 2)


def log_items(live, planned, skips, starts, tot, cloud=(0.0, 0.0)):
    """The width and skips items from the burn log's numbers (None live: no estimate, no items). `live` and
    `planned` are home's, `cloud` is cloud_estimate's pair; width is judged over both, skips are home's."""
    if live is None or not planned + cloud[1]:
        return []
    out = []
    all_live, all_planned = live + cloud[0], planned + cloud[1]
    if all_live / all_planned < LIVE_FLOOR:
        lost = max(0.0, 1 - all_live / all_planned)
        out.append({"key": "width:live", "label": f"live runs average {all_live:g} of a capacity of {all_planned:g} "
                    f"(home {live:g} of {planned:g}, cloud {cloud[0]:g} of {cloud[1]:g})",
                    "spend_share": 0.0, "wall_share": round(lost, 4), "weight": round(lost, 4),
                    "evidence": f"estimated from the sample's active time and the log's cloud batches; {lost:.0%} of the "
                                "capacity is empty"})
    if skips and planned and live / planned < LIVE_FLOOR:
        lost, share = max(0.0, 1 - live / planned), skips / (skips + starts)
        out.append({"key": "skips:crowd", "label": f"{skips} puzzles skipped against {starts} started (home only)",
                    "spend_share": 0.0, "wall_share": round(lost * share, 4), "weight": round(lost * share, 4),
                    "evidence": f"skips are {share:.0%} of the launch loop's decisions in the log while home capacity sits empty"})
    return out


def count_log(lines, start, end):
    """(skips, starts) in the burn log's dated lines [(datetime, text)] within [start, end)."""
    skips = starts = 0
    for ts, rest in lines:
        if not start <= ts < end:
            continue
        if SKIPPED.match("00:00 " + rest):
            skips += 1
        m = STARTED.match("00:00 " + rest)
        if m:
            starts += int(m.group(1))
    return skips, starts


def waste_list(start, end, segs, skips, starts, n=SAMPLE):
    """The day's ranked waste list for the review row: {sample, context, live, planned, skips, starts, items}.
    `segs` are the burn log's status segments (tools/burn_review.segments)."""
    res = analyse(start, end, n)
    items, context = items_of(res)
    items = [dict(i, label=f"{i['label']} (home only)") for i in items]
    planned_avg = home_planned(segs)
    live = live_estimate(res, segs)
    cloud = cloud_estimate(segs)
    items = sorted(items + log_items(live, planned_avg, skips, starts, res["tot"], cloud), key=lambda i: (-i["weight"], i["key"]))
    return {"sample": {"sessions": res["sessions"], "sampled": res["sampled"], "files": res["candidates"]},
            "context": context, "live": None if live is None else round(live + cloud[0], 2),
            "planned": round(planned_avg + cloud[1], 2), "live_home": live, "planned_home": planned_avg,
            "live_cloud": cloud[0], "planned_cloud": cloud[1], "skips": skips, "starts": starts,
            "items": items[:KEEP_ITEMS]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--hours", type=float, default=24)
    ap.add_argument("--sample", type=int, default=SAMPLE)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    end = datetime.datetime.now(datetime.timezone.utc)
    start = end - datetime.timedelta(hours=args.hours)
    res = analyse(start, end, args.sample)
    items, context = items_of(res)
    if args.json:
        print(json.dumps({"sessions": res["sessions"], "context": context, "items": items}, indent=1))
        return 0
    print(f"{res['sessions']} burn sessions of {res['sampled']} sampled ({res['candidates']} files); {context}")
    for i in items:
        print(f"{i['weight']:6.1%}  {i['key']:<40} {i['label']}: {i['evidence']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
