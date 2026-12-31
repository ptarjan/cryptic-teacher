"""What the hint burn's cloud batches cost and what each puzzle of one came to, for tools/burn_review.py and
tools/burn_nothing.py. Home transcripts hold none of it.

    python3 tools/burn_cloud.py ledger [--dry-run]   # add the settled batches to the cost ledger, then its wake rule

A batch is one session with one total: the Cloud-Usage trailers of its report, which tools/cloud_burn.py writes
to its log.jsonl as a "usage" row (read from the fetched branch for a batch that has no row yet). So a puzzle's
cost is its share of the batch, the total over the puzzles sent, and a refused puzzle costs that same share: what
it in fact took is not known. A batch belongs to the window its report falls in. One with no usage (no report, or
one without the trailers) has no cost: it is counted apart, never as $0.

A puzzle's outcome is the last thing the log says of it:
    landed      committed to its file
    pending     back home, or still on its branch, not landed yet: no verdict
    not_landed  did not land at home; its log row says why (tools/cloud_why.py)
    moved       master changed it while the cloud had it
    not_back    the batch ended without a result home could take
"""
import argparse
import json
import sys

import annotate_ledger
import cloud_burn
import cloud_why
import token_prices

OUTCOMES = {"home": "pending", "landed": "landed", "not-landed": "not_landed", "moved": "moved", "freed": "not_back"}
DELIVERED = ("landed", "pending")   # the puzzles a batch's money bought


def price(usage):
    """The dollars of a report's usage rows, None when a model has no price."""
    costs = [token_prices.total_cost(u["model"], cloud_burn.as_usage(u)) for u in usage]
    return None if None in costs else sum(costs)


def batches(rows, report=lambda batch: None):
    """{batch: {sent, at, usage, usd, puzzles: {pid: {outcome, clues, at}}}} from the log's `rows`; `report` gives
    the report of a batch the log has no usage row for. `at` is the report's time, None without one."""
    out, latest = {}, {}
    for r in rows:
        event, batch, pid = r.get("event"), r.get("batch"), r.get("id")
        if event == "sent":
            b = out.setdefault(batch, {"sent": r["at"], "at": None, "usage": [], "usd": None, "clues": {}, "puzzles": {}})
            b["puzzles"][pid] = {"outcome": "pending", "clues": 0, "at": r["at"],
                                 **({"solve": r["solve"]} if "solve" in r else {})}
            latest[pid] = batch
        elif event == "usage" and batch in out:
            out[batch].update(at=r["at"], usage=r["usage"], clues=r.get("clues") or {})
        elif event in OUTCOMES:
            p = out.get(batch or latest.get(pid), {}).get("puzzles", {}).get(pid)
            if p:
                p.update(outcome=OUTCOMES[event], at=r["at"], why=r.get("why", ""))
    for batch, b in out.items():
        if b["at"] is None:
            got = report(batch)
            if got:
                b.update(at=got["at"], usage=got["usage"], clues=got["clues"])
        b["usd"] = price(b["usage"]) if b["usage"] else None
        for pid, p in b["puzzles"].items():
            p["clues"] = b["clues"].get(pid, 0)
    return out


def load():
    return batches(cloud_burn.log_rows(), lambda batch: cloud_burn.batch_report(cloud_burn.REF + batch))


def window(all_batches, start, end):
    """(priced, silent) for [start, end) (epoch seconds): the batches with usage whose report falls in it, and
    those with none that were sent in it and have had their report or their time."""
    priced = [b for b in all_batches.values() if b["usage"] and start <= b["at"] < end]
    silent = [b for b in all_batches.values() if not b["usage"] and start <= b["sent"] < end
              and (b["at"] is not None or end - b["sent"] > cloud_burn.HOURS * 3600)]
    return priced, silent


def money(all_batches, start, end):
    """The window's cloud puzzles, clues and dollars. usd is None when a batch ran a model with no price; that
    batch stays out of the rates, as do those with no usage (silent_batches)."""
    priced, silent = window(all_batches, start, end)
    known = [b for b in priced if b["usd"] is not None]

    def delivered(batch_list):
        got = [p for b in batch_list for p in b["puzzles"].values() if p["outcome"] in DELIVERED]
        return len(got), sum(p["clues"] for p in got)

    usd = sum(b["usd"] for b in known)
    lost = {k: {"puzzles": 0, "usd": 0.0} for k in OUTCOMES.values() if k not in DELIVERED}
    causes = {}   # of the puzzles home refused, by cloud_why.cause
    for b in priced + silent:
        for p in b["puzzles"].values():
            if p["outcome"] in lost:
                rows = [lost[p["outcome"]]]
                if p["outcome"] == "not_landed":
                    rows.append(causes.setdefault(cloud_why.cause(p.get("why")), {"puzzles": 0, "usd": 0.0}))
                for row in rows:
                    row["puzzles"] += 1
                    row["usd"] += (b["usd"] or 0) / len(b["puzzles"])
    for row in [*lost.values(), *causes.values()]:
        row["usd"] = round(row["usd"], 2)
    lost["not_landed"]["causes"] = causes
    puzzles, clues = delivered(priced)
    pp, pc = delivered(known)
    return {"puzzles": puzzles, "clues": clues, "usd": round(usd, 2) if len(known) == len(priced) else None,
            "priced_usd": usd, "priced_puzzles": pp, "priced_clues": pc,
            "batches": len(priced), "silent_batches": len(silent), "lost": lost,
            "silent_puzzles": sum(len(b["puzzles"]) for b in silent)}


#: like_for_like: the days a kind's usual price is taken from, the clues it needs in them, the clues under which a
#: puzzle is a redo of a few hints, and the numbers of one paper that are of one era.
BASE_S, KIND_CLUES, FEW, ERA = 7 * 86400, 200, 10, 2000
#: The last hours whose price the cost alarm compares with the usual one: long enough for several batches.
ALARM_S = 6 * 3600


def kind_of(pid, clues):
    """What a puzzle's price per clue goes by: its paper, its era there, and whether it was a redo of a few hints."""
    series, _, number = pid.rpartition("-")
    if clues < FEW:
        return f"{series}:few"
    return f"{series}:{int(number) // ERA}" if number.isdigit() and int(number) < 100000 else series


def _mixes(all_batches, start, end):
    """[({kind: clues}, usd)] of the window's priced batches that brought hints."""
    out = []
    for b in window(all_batches, start, end)[0]:
        mix = {}
        for pid, p in b["puzzles"].items():
            if p["outcome"] in DELIVERED and p["clues"]:
                kind = kind_of(pid, p["clues"])
                mix[kind] = mix.get(kind, 0) + p["clues"]
        if mix and b["usd"] is not None:
            out.append((mix, b["usd"]))
    return out


def _rates(mixes, rounds=60):
    """{kind: $/clue} for the kinds with KIND_CLUES clues. A batch says only what it cost in all, so its dollars are
    shared among its kinds by their rates so far, until the rates agree with every batch."""
    clues = {}
    for mix, _ in mixes:
        for kind, n in mix.items():
            clues[kind] = clues.get(kind, 0) + n
    rates = dict.fromkeys(clues, 1.0)
    for _ in range(rounds):
        spent = dict.fromkeys(clues, 0.0)
        for mix, usd in mixes:
            whole = sum(n * rates[k] for k, n in mix.items())
            for kind, n in mix.items():
                spent[kind] += usd * n * rates[kind] / whole if whole else 0
        rates = {k: spent[k] / clues[k] for k in clues}
    return {k: r for k, r in rates.items() if clues[k] >= KIND_CLUES}


def like_for_like(all_batches, start, end):
    """{"ratio", "clues"}: what the window's cloud hints cost over what the same kinds of puzzle (kind_of) cost in the
    BASE_S before it, so that another mix of papers moves nothing and a slow rise adds up; None with nothing to compare.
    `clues` is how many it speaks for: a batch mostly of kinds with no usual price yet is left out."""
    rates = _rates(_mixes(all_batches, start - BASE_S, start))
    usd = usual = clues = 0
    for mix, cost in _mixes(all_batches, start, end):
        known = {k: n for k, n in mix.items() if k in rates}
        n = sum(known.values())
        if n < 0.8 * sum(mix.values()):
            continue
        usd += cost * n / sum(mix.values())
        usual += sum(m * rates[k] for k, m in known.items())
        clues += n
    return {"ratio": round(usd / usual, 3), "clues": clues} if usual else None


def classified(all_batches, start, end):
    """[(class, usd)], one a puzzle sent, as burn_nothing.summarise takes them: each puzzle's share of its batch."""
    out = []
    for b in window(all_batches, start, end)[0]:
        share = None if b["usd"] is None else b["usd"] / len(b["puzzles"])
        out += [("first_hints" if p["outcome"] == "landed" else p["outcome"], share) for p in b["puzzles"].values()]
    return out


def landed(all_batches, since):
    """[(pid, sent, landed at)] of the puzzles the cloud landed after `since`, for the home run that repeats
    one."""
    return [(pid, b["sent"], p["at"]) for b in all_batches.values() for pid, p in b["puzzles"].items()
            if p["outcome"] == "landed" and p["at"] >= since]


def cloud_kinds(batch, b, record):
    """{pid: (cold, listener)} of a batch; None when neither its "sent" lines nor its record say which puzzles
    were cold solves."""
    solve = {p: j["solve"] for j in (cloud_burn.jobs_of(record) if record else []) for p in j["ids"]}
    out = {}
    for pid, p in b["puzzles"].items():
        cold = p.get("solve", solve.get(pid))
        if cold is None:
            return None
        out[pid] = (bool(cold), pid.lower().startswith("listener-"))
    return out


def record_rows(dry_run=False, now=None):
    """Append the ledger rows of the batches settled since the last call; the kinds that got one."""
    led = annotate_ledger
    now = now or led.now_utc()
    with led.audit._exclusive():
        batches = load()
        recs = cloud_burn.batches()
        kinds = {n: cloud_kinds(n, b, recs.get(n)) for n, b in batches.items()}
        have = {r["batch"] for r in led.read_all() if r.get("batch")}
        withheld = {r["batch"]: r["withheld"] for r in cloud_burn.log_rows()
                    if r.get("event") == "usage" and "withheld" in r}
        rows = led.cloud_rows(batches, kinds, withheld, led.master_sha(), have, now)
        for row in rows:
            print("annotate ledger cloud row: " + json.dumps(row))
        if rows and not dry_run:
            led.LEDGER.parent.mkdir(parents=True, exist_ok=True)
            with led.LEDGER.open("a") as fh:
                fh.writelines(json.dumps(r) + "\n" for r in rows)
    return {r["kind"] for r in rows}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cmd", choices=["ledger"])
    ap.add_argument("--dry-run", action="store_true", help="print the rows and any wake, write and send nothing")
    args = ap.parse_args(argv)
    try:
        fresh = record_rows(args.dry_run)
        now = annotate_ledger.now_utc()
        end = now.timestamp()
        return annotate_ledger.decide_cloud(fresh, args.dry_run, now, like_for_like(load(), end - ALARM_S, end))
    except Exception as e:  # never fail the burn
        print(f"annotate ledger: cloud rows skipped, {type(e).__name__}: {e}")
        return 0


if __name__ == "__main__":
    sys.exit(main())
