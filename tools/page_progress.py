"""/progress/.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import collections
from datetime import date, datetime, timedelta

import set_aside
import solutions_wanted
import coverage_plans
import progress  # the phase history /progress/ draws
import puzzle_io
from coverage_plans import PLANS
from page_html import BASE, asset, esc, site_url, static_page
from page_lists import listings, series_name, series_path
from page_charts import hint_chart, kind_bar, short_day
from page_trends import Trends, by_kind, left_chart, news, recount_note, window

# -------------------------------------------------------------- progress page

# Every puzzle of the target is hinted, or in one pile with a plan (tools/coverage_plans.py, off the coverage
# ledger's buckets). The page counts and colours the piles by their plan's kind, and dates them by its stage. The
# target is every known puzzle but those no free copy is known of; those have a section of their own.
STAGES = ("hinted", "solved", "filed", "queued", "reread", "known")
PACE_DAYS = 7     # the days a pace, and so every date, is measured over
# Scans to read is dated only while scans were read in the last READING_DAYS:
# reading runs in bursts (the reader is shared with other work), and a past
# burst dates nothing. Read is downloaded less unread, so a batch of new scans
# that outgrew the reading for a day does not look like a stopped reader.
READING_DAYS = 3
# "Need answers" is refilled as puzzles are filed, so it is paced by its outflow, the solved link's gain a day
# in progress.nested() (the index into nested_totals()): answers come from found printed solutions, and cold
# solves where none is found (tools/solutions_wanted.py).
SOLVED_LINK = 3
#: The stages a measured pace dates. The last two have none: what empties them is a fix or a find, not a rate.
DATED = ("solved", "filed", "queued")
NO_DATE = "no date yet"
#: When each pile was last worked on, pushed every five minutes by tools/pile_track.py; GitHub keeps an answer five
#: minutes and lets any site read it. piles.js reads it, so the times move with no deploy.
LIVE_PILES = "https://raw.githubusercontent.com/ptarjan/cryptic-teacher/live-status/piles.json"


def at_stages(chain):
    """A progress.nested() chain as the puzzles at each of STAGES; they add up
    to the known."""
    known, downloaded, filed, solved, hinted, reachable = chain
    return [hinted, solved - hinted, filed - solved, downloaded - filed, reachable - downloaded,
            known - reachable]


def split_stages(sp):
    """A progress.Split as the puzzles at each of STAGES; they add up to its target."""
    out = dict.fromkeys(STAGES, 0)
    out["hinted"] = sp.hinted
    for key, n in sp.piles.items():
        out[PLANS[key].stage] += n
    return list(out.values())


def waits(days, today, counts=None):
    """Days until each of STAGES empties (`counts`, else the recorded row's own), by how fast it usually shrank a day over the last
    PACE_DAYS net of what joined it (progress.steady_rate: one burst day is not
    the pace): 0 for an empty one (and for hinted, where
    puzzles stay), None for one not shrinking. Nights that did not count the
    scans are left out, as progress.funnel_series() leaves them out, and so are
    nights that repeat the night before (progress.measured): a count carried
    over is no zero pace.

    Scans to read has two series, not one net: reads (downloaded less queued) are
    steady, so their median is the pace out; new downloads come in bursts that
    are real arrivals, so their mean over the window counts in full. It is dated
    by queued / (reads - arrivals) a day, None under 1 a day."""
    counted = {d: row for d, row in days.items()
               if any(c[progress.QUEUED] is not None for c in row.values())}
    nest = {d: progress.nested_totals(row) for d, row in progress.measured(counted).items()}
    hist = [(d, at_stages(t)) for d, t in nest.items()]
    queue = progress.measured(counted, (progress.DOWNLOADED, progress.QUEUED))
    read, grabbed = [], []
    for d, row in queue.items():
        have = [c for c in row.values() if c[progress.QUEUED] is not None and c[progress.DOWNLOADED] is not None]
        read.append((d, sum(c[progress.DOWNLOADED] - c[progress.QUEUED] for c in have)))
        grabbed.append((d, sum(c[progress.DOWNLOADED] for c in have)))
    out = [0]
    counts = counts or at_stages(progress.nested_totals(days[today]))
    for i, n in enumerate(counts[1:], 1):
        points = [(d, c[i]) for d, c in hist]
        fell = -(progress.steady_rate(points, PACE_DAYS) or 0)
        if STAGES[i] == "queued":
            fell = (progress.steady_rate(read, PACE_DAYS) or 0) - max(progress.rate(grabbed, PACE_DAYS) or 0, 0)
            if (progress.rate(read, READING_DAYS) or 0) < 1:
                fell = 0   # not being read now: last week's pace says nothing
        if STAGES[i] == "filed":
            fell = progress.steady_rate([(d, t[SOLVED_LINK]) for d, t in nest.items()], PACE_DAYS) or 0
        if STAGES[i] not in DATED:
            fell = 0
        out.append(0 if n <= 0 else n / fell if fell >= 1 else None)
    # Need hints is refilled as puzzles get answers, so it may stay level while hints
    # are written: its date is the hints' own pace over the puzzles that have answers.
    solved = counts[1]
    pace = progress.steady_rate([(d, c[0]) for d, c in hist], PACE_DAYS) or 0
    if solved > 0 and pace >= 1:
        out[1] = solved / pace
    return out


def done_by(wait, today):
    """The day `wait` days after today: a date within 60 days, a month within
    ten years. wait is None for work that is not shrinking."""
    if wait is None or wait > 3650:
        return NO_DATE
    if wait <= 0:
        return "done"
    when = datetime.fromisoformat(today) + timedelta(days=max(1, round(wait)))
    return when.strftime("%-d %b" if wait < 60 else "%b %Y")


def hold_days(puzzles, today, later):
    """{series: days from `today` to the last release of its filed puzzles that lack answers and are held from a
    solve (tools/data/cold_hold.tsv), none of them set aside}."""
    now = date.fromisoformat(today)
    holds = {pid: until for pid, (until, _, _) in solutions_wanted.hold_lines()[0].items() if now < until}
    aside = {*set_aside.load(), *later}
    out = {}
    for p in puzzles:
        pid = p.get("id")
        if pid in holds and pid not in aside and not p.get("hasSolutions"):
            out[p["series"]] = max(out.get(p["series"], 0), (holds[pid] - now).days)
    return out


def held_to(wait, days):
    """`wait` (waits()) with no date for answers, or for the hints that follow them, before a hold of `days` ends."""
    return [max(w, days) if STAGES[i] in ("solved", "filed") and w is not None else w for i, w in enumerate(wait)]


def split_kinds(series, sp):
    """A Split's puzzles left, by kind of work; they add up to its target less its hinted."""
    out = dict.fromkeys(coverage_plans.KINDS, 0)
    for key, n in sp.piles.items():
        out[coverage_plans.plan(series, key).kind] += n
    return out


def left_table(kinds, wait, today, trends=None):
    """What's left: a row a kind that has puzzles, the most first, and their total. `trends` (page_trends.Trends by
    kind) adds how each has moved."""
    # A kind's piles are all dated by one stage (tests/test_coverage_plans.py).
    stage = {p.kind: STAGES.index(p.stage) for p in PLANS.values()}
    rows = "".join(
        f'<tr><td class="kind"><span class="key-dot ph-{k}"></span>{coverage_plans.KINDS[k].name}</td>'
        f'<td class="n">{n:,}</td><td class="what">{coverage_plans.KINDS[k].text}{trends.show(k, k) if trends else ""}</td>'
        f'<td class="by">{done_by(wait[stage[k]], today)}</td></tr>'
        for k, n in sorted(kinds.items(), key=lambda kv: -kv[1]) if n)
    return ('<table class="progress-table left-table"><tr><th class="kind">Work</th><th class="n">Puzzles</th>'
            '<th class="what">What is being done</th><th class="by">Done by</th></tr>'
            f'{rows}<tr class="total"><td class="kind">Total left</td><td class="n">{sum(kinds.values()):,}</td>'
            '<td class="what"></td><td class="by"></td></tr></table>')


def pile_line(plan, n, when, moved=None, pile="", trend=""):
    """One pile of one paper: how many, its kind of work, the date it is done or how it stands, the day it last
    shrank, and its plan where that says more than the kind's. `pile`, "<paper>/<key>", is what piles.js knows it by:
    it puts when the pile was last worked on in place of the day. `trend` is how it has moved (page_trends)."""
    kind = coverage_plans.KINDS[plan.kind]
    notes = [coverage_plans.STATES[plan.state] if when == NO_DATE else f"done by {when}"]
    more = "" if plan.text == kind.text else f'<span class="more">{esc(plan.text)}</span>'
    return (f'<li><span class="key-dot ph-{plan.kind}"></span><b>{n:,}</b> {kind.name} '
            f'<span class="muted">\u00b7 {" \u00b7 ".join(notes)}'
            f'<span class="live" data-pile="{pile}">{f" \u00b7 last moved {short_day(moved)}" if moved else ""}</span></span>{more}{trend}</li>')


def pile_list(series, sp, wait, today, moved=None, trends=None):
    """One paper's piles, largest first. `moved` is the day each last shrank, by pile, off the nightly counts."""
    out = []
    for key, n in sorted(sp.piles.items(), key=lambda kv: -kv[1]):
        plan = coverage_plans.plan(series, key)
        out.append(pile_line(plan, n, done_by(wait[STAGES.index(plan.stage)], today), (moved or {}).get(key),
                             f"{series}/{key}", trends.show((series, key), plan.kind) if trends else ""))
    return f'<ul class="piles">{"".join(out)}</ul>'


#: What a paper's row says of its puzzles set aside (tools/better_scan.py), by pile.
#: The piles set aside, said as one line under their paper, their reasons in one fold (aside_fold).
ASIDE = ("cut-scan", "by-hand")


def paper_bars(splits, wait, today, pages=(), moved=None, trends=None, holds=None):
    """Each paper's own bar over its target, the most left first, opening to its piles; the
    finished ones are named in a line after. A paper in `pages` links to its page (Paul 10-12: "clicking By
    series should take you to that series")."""
    papers = {s: sp for s, sp in splits.items() if sp.target}

    def name(s):
        label = esc(series_name(s))
        return f'<a href="{site_url(series_path(s))}">{label}</a>' if s in pages else label
    left = sorted((s for s, sp in papers.items() if sp.piles or any(map(sp.absent.get, ASIDE))),
                  key=lambda s: -sum(papers[s].piles.values()))

    def aside(s):
        n = sum(papers[s].absent.get(key, 0) for key in ASIDE)
        return f'<p class="hl">{n:,} set aside</p>' if n else ""
    done = sorted((s for s in papers if s not in left), key=lambda s: -papers[s].hinted)
    rows = "".join(f'<details class="paper"><summary><span class="hl">{name(s)}</span>'
                   f'{kind_bar(papers[s].hinted, split_kinds(s, papers[s]))}'
                   f'<span class="hn">{sum(papers[s].piles.values()):,} left</span></summary>'
                   f'{pile_list(s, papers[s], held_to(wait, (holds or {}).get(s, 0)), today, (moved or {}).get(s), trends)}{aside(s)}</details>' for s in left)
    return (f'<div class="hbars papers">{rows}</div>'
            + (f'<p>Finished: {", ".join(map(name, done))}. Every puzzle of theirs with a known free copy is done.</p>'
               if done else ""))


def aside_fold(splits, filed, entries=None, onsite=()):
    """The one closed fold saying why the puzzles set aside are, each reason with its count, the commonest first.
    `filed` is the ids on the site, `entries` set_aside.load()'s answer, `onsite` the sentence of each puzzle on the
    site that is set aside (set_aside.on_site)."""
    entries = set_aside.load() if entries is None else entries
    why = collections.Counter(set_aside.said(e) for e in entries.values()
                              if e.id not in filed and any(map(splits[e.series].absent.get, ASIDE) if e.series in splits else ()))
    why.update(onsite)
    if not why:
        return ""
    rows = "".join(f"<li><b>{n:,}</b> {esc(text)}</li>" for text, n in sorted(why.items(), key=lambda kv: (-kv[1], kv[0])))
    return f'<details><summary>Set aside for later: why</summary><ul class="piles">{rows}</ul></details>'


def outside_section(splits):
    """The puzzles left out of the target, never dropped in silence: the total, each paper's, and the plan."""
    why = collections.Counter()
    for sp in splits.values():
        why.update(sp.absent)
    aside = sum(why.pop(key, 0) for key in ASIDE)  # said once, under its own paper (paper_bars)
    out = {s: n for s, sp in splits.items() if (n := sp.outside - sum(sp.absent.get(key, 0) for key in ASIDE))}
    if not out:
        return ""
    parked = why.pop("no-form", 0)  # said apart: a free copy of these may well be held
    reasons = "".join(f"<li><b>{n:,}</b> {esc(coverage_plans.PLANS[key].text)}</li>" for key, n in why.most_common())
    rows = "".join(f"<tr><td>{esc(series_name(s))}</td><td>{n:,}</td></tr>"
                   for s, n in sorted(out.items(), key=lambda kv: -kv[1]))
    more = sum(out.values())
    target = sum(sp.target for sp in splits.values())
    left = target - sum(sp.hinted for sp in splits.values())
    said = []
    if more > parked:
        said.append(f"<b>{more - parked:,}</b> more puzzles were printed, but we know of no free copy of them.")
    if parked:
        said.append(f"<b>{parked:,}</b> {'more ' if said else ''}wait for a new puzzle form on this site "
                    "(number puzzles, round grids and so on).")
    said.append(f"Counting them, {left + more + aside:,} of all {target + more + aside:,} puzzles we know of are still missing.")
    if more > parked:
        said.append(coverage_plans.OUTSIDE_PLAN)
    return (f"<h2>Not in our target{'' if parked else ': no free source found'}</h2>"
            f'<p>{" ".join(said)}</p><ul class="piles">{reasons}</ul>'
            f'<table class="progress-table"><tr><th>Paper</th><th>Puzzles</th></tr>{rows}</table>')


def progress_page(idx, today=None, now=None, counts=None, nights=None):
    """/progress/: how much of the target is hinted, what is left and what gets it done, paper by paper,
    then the puzzles outside the target. Filed, solved and hinted are this build's (every deploy); the rest
    are the newest recorded night's (tools/progress.py; `counts` its load_counts(), and `nights` its load_nights(), what each night before counted). now is the build's
    London time the page says it is as of; the day its live counts are drawn as is progress.live_day()."""
    if now is None and today is None:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("Europe/London"))
    today = (today or now.date()).isoformat()
    as_of = f"{now:%H:%M} on {short_day(today)}" if now else short_day(today)
    held_nights = progress.load_nights() if nights is None else nights
    if now:
        today = progress.live_day(now, held_nights)
    counts =progress.load_counts() if counts is None else counts
    days = progress.with_today(progress.load(), progress.index_counts(idx["puzzles"]), today)
    days[today] = progress.with_counts(days[today], counts)
    lists = progress.clue_lists()
    held_aside = progress.aside_clue_lists()
    since = progress.held_since(idx["puzzles"], counts["waiting"]) if "waiting" in counts else None
    splits = {s: progress.split(c, counts.get("piles", {}).get(s, {}), lists[s], held_aside[s],
                                None if since is None else since.get(s, {}))
              for s, c in days[today].items()}
    stages = [sum(col) for col in zip(*map(split_stages, splits.values()))]
    wait = waits(days, today, stages)
    if stages[3] and counts.get("readPace", 0) >= 1:  # the unread pages' own nightly fall, where it is recorded
        wait[3] = stages[3] / counts["readPace"]
    later = set_aside.load_later()
    holds = hold_days(idx["puzzles"], today, later)
    # A paper's piles are floored by its own holds (paper_bars), every sum over papers by the last of them.
    unheld, wait = wait, held_to(wait, max(holds.values(), default=0))
    moved = {s: dict(fell) for s, fell in counts.get("moved", {}).items()}
    for (s, key), (_, day) in progress.site_piles(days).items():
        moved.setdefault(s, {})[key] = day
    target = sum(stages)
    kinds = dict.fromkeys(coverage_plans.KINDS, 0)
    for s, sp in splits.items():
        for kind, n in split_kinds(s, sp).items():
            kinds[kind] += n
    nights = window(progress.night_splits(days, held_nights), today, splits)
    left, held, todo = target - stages[0], sum(stages[:3]), stages[1] + stages[2]
    share = f"{1000 * stages[0] // max(target, 1) / 10:.1f}%"
    # The site's puzzles are all hinted when the slower of their two queues is empty, the target when every one is.
    site = None if None in wait[1:3] else max(wait[1:3])
    whole = done_by(None if None in wait else max(wait), today)
    lead = f"{stages[0]:,} of the {target:,} puzzles in our target have full hints: {share}. {left:,} left"
    lead += f", done by about {whole}." if left and whole != NO_DATE else "."
    onsite = [why for p in idx["puzzles"] if (why := set_aside.on_site(
        p.get("id"), p.get("hasSolutions"), p.get("annotated") or puzzle_io.takes_no_hints(p), p.get("later"), later))]
    held += len(onsite)  # set aside, and on the site still
    here = f"All {held:,} puzzles on the site have hints" + (f" but {len(onsite):,} set aside." if onsite else ".")
    if todo:
        here = f"{todo:,} of the {held:,} puzzles on the site still need hints"
        here += f", and {len(onsite):,} more are set aside." if onsite else "."
        if done_by(site, today) != NO_DATE:
            here += f" They should all have them by about {done_by(site, today)}."
    numbers = sum(1 for p in idx["puzzles"] if p.get("hasSolutions") and puzzle_io.number_puzzle(p))
    answers_only = (f'<p class="muted small-note">Also counted as finished: {numbers:,} number puzzle{"" if numbers == 1 else "s"}, '
                    'shown with answers and no hints.</p>') if numbers else ""
    title = "Progress: what\u2019s left to do"
    desc = (f"{stages[0]:,} of the {target:,} cryptic crosswords in our target have full hints on "
            "Cryptic Teacher: what is left, and what is being done about it.")
    canonical = f"{BASE}/progress/"
    crumbs = [("Cryptic Teacher", "/"), ("Progress", "")]
    page_ld = {"@context": "https://schema.org", "@type": "Article", "headline": title,
               "url": canonical, "description": desc, "isAccessibleForFree": True}
    body = [f"<h1>{title}</h1>",
            f'<p class="takeaway">{lead}</p>', answers_only,
            f'<div class="hbars">{kind_bar(stages[0], kinds)}</div>',
            "<h2>What\u2019s left</h2>", news(nights, counts.get("at")), left_chart(nights),
            left_table(kinds, wait, today, Trends(nights, by_kind, counts.get("at"))), recount_note(today),
            "<h2>By paper</h2>", f'<p>Open a paper to see its piles.<span id="piles-age" data-from="{LIVE_PILES}"></span></p>',
            paper_bars(splits, unheld, today, set(listings(idx)), moved, Trends(nights, lambda s, key: (s, key), counts.get("at")), holds),
            aside_fold(splits, {p.get("id") for p in idx["puzzles"]}, onsite=onsite),
            "<h2>On the site</h2>", f"<p>{here}</p>", hint_chart(days, today, site),
            outside_section(splits),
            (f'<p class="muted small-note">As of {as_of}. Dates assume the usual day of the last week.</p>'),
            f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>']
    return static_page(title, desc, canonical, crumbs, page_ld, body, lesson=True,
                       after=[f'<script src="{asset("piles.js")}" defer></script>'])
