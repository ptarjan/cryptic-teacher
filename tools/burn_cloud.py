"""What the hint burn's cloud batches cost and what each puzzle of one came to, for tools/burn_review.py and
tools/burn_nothing.py. Home transcripts hold none of it.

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
import cloud_burn
import cloud_why
import token_prices

OUTCOMES = {"home": "pending", "landed": "landed", "not-landed": "not_landed", "moved": "moved", "freed": "not_back"}
DELIVERED = ("landed", "pending")   # the puzzles a batch's money bought


def price(usage):
    """The dollars of a report's usage rows, None when a model has no price."""
    costs = [token_prices.total_cost(u["model"], {
        "input_tokens": u["input"], "output_tokens": u["output"], "cache_read_input_tokens": u["cache_read"],
        "cache_creation": {"ephemeral_5m_input_tokens": u["cache_5m"], "ephemeral_1h_input_tokens": u["cache_1h"]}})
        for u in usage]
    return None if None in costs else sum(costs)


def batches(rows, report=lambda batch: None):
    """{batch: {sent, at, usage, usd, puzzles: {pid: {outcome, clues, at}}}} from the log's `rows`; `report` gives
    the report of a batch the log has no usage row for. `at` is the report's time, None without one."""
    out, latest = {}, {}
    for r in rows:
        event, batch, pid = r.get("event"), r.get("batch"), r.get("id")
        if event == "sent":
            b = out.setdefault(batch, {"sent": r["at"], "at": None, "usage": [], "usd": None, "clues": {}, "puzzles": {}})
            b["puzzles"][pid] = {"outcome": "pending", "clues": 0, "at": r["at"]}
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
