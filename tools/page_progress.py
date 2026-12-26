"""/progress/.

Part of tools/build_seo_pages.py, which imports every name here.
"""

from datetime import datetime, timedelta

import progress  # the phase history /progress/ draws
from page_html import BASE, FOOTER, breadcrumb_ld, esc, head, ld, masthead, site_url
from page_lists import listings, series_name, series_path
from page_ratings import svg


# -------------------------------------------------------------- progress page

# Every known puzzle is at one stage: hinted, or at the next thing it needs.
# The whole page is these six, with these colours, in this order. "Found, to
# retry" is what the coverage ledger flags actionable that is not an unread
# scan: a source is known and a reread, a fix or a fetch would file it (blank
# clues, no grid, a book not split, ...). The last is the rest: puzzles with no
# source found (most), and ones parked as not recoverable (answers only, by hand
# only): a (better) copy has to be found.
STAGES = (("hinted", "Hinted"), ("solved", "Need hints"), ("filed", "Need answers, then hints"),
          ("queued", "Scans to read"), ("reread", "Found, to retry"), ("known", "Still to find"))
CHART_DAYS = 45   # days of history /progress/ charts
PACE_DAYS = 7     # the days a pace, and so every date, is measured over
# Scans to read is dated only while scans were read in the last READING_DAYS:
# reading runs in bursts (the reader is shared with other work), and a past
# burst dates nothing. Read is downloaded less unread, so a batch of new scans
# that outgrew the reading for a day does not look like a stopped reader.
READING_DAYS = 3
# The three stages whose net count is masked by what joins them are paced by
# their outflow, the gain a day of a chain link in progress.nested() (the index
# into nested_totals()): "Need answers" empties as puzzles get answers (the
# solved link's gain; answers come from found printed solutions, and cold
# solves where none is found: tools/solutions_wanted.py); "Found, to retry" as puzzles
# are filed or become scans to read (the downloaded link's gain: the retry
# fetches, tools/ocr_retry.py and the rereads); "Still to find" as sources are
# found (the reachable link's gain: tools/gale_fetch.py,
# tools/fetch_archive_org_editions.py). The gain is an upper bound on the
# stage's own outflow where a puzzle can skip a stage. Under 1 a day the row
# reads WAITING, not a date.
OUTFLOW = {"filed": 3, "reread": 1, "known": 5}
WAITING = "waiting: no pace this week"
# What drains each stage, in plain words: the page's "Work on it" column.
WORK = {"hinted": "",
        "solved": "The hint burn writes the hints",
        "filed": "Finding printed solutions; where none is found, solving from the clues",
        "queued": "The scan reader reads the downloaded pages",
        "reread": "Re-fetching and re-reading from the source already found",
        "known": "Searching for free sources to download"}


def short_day(iso):
    return datetime.fromisoformat(iso).strftime("%-d %b")


def nice_step(top, ticks=4):
    """A 1, 2 or 5 times a power of ten that cuts 0..top into about `ticks`."""
    raw = max(top, 1) / ticks
    mag = 10 ** (len(str(int(raw))) - 1)
    return next(m * mag for m in (1, 2, 5, 10) if m * mag >= raw)


def at_stages(chain):
    """A progress.nested() chain as the puzzles at each of STAGES; they add up
    to the known."""
    known, downloaded, filed, solved, hinted, reachable = chain
    return [hinted, solved - hinted, filed - solved, downloaded - filed, reachable - downloaded,
            known - reachable]


def waits(days, today):
    """Days until each of STAGES empties, by how fast it usually shrank a day over the last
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
    for i, n in enumerate(at_stages(progress.nested_totals(days[today]))[1:], 1):
        points = [(d, c[i]) for d, c in hist]
        fell = -(progress.steady_rate(points, PACE_DAYS) or 0)
        if STAGES[i][0] == "queued":
            fell = (progress.steady_rate(read, PACE_DAYS) or 0) - max(progress.rate(grabbed, PACE_DAYS) or 0, 0)
            if (progress.rate(read, READING_DAYS) or 0) < 1:
                fell = 0   # not being read now: last week's pace says nothing
        if STAGES[i][0] in OUTFLOW:
            fell = progress.steady_rate([(d, t[OUTFLOW[STAGES[i][0]]]) for d, t in nest.items()], PACE_DAYS) or 0
        out.append(0 if n <= 0 else n / fell if fell >= 1 else None)
    # Need hints is refilled as puzzles get answers, so it may stay level while hints
    # are written: its date is the hints' own pace over the puzzles that have answers.
    solved = at_stages(progress.nested_totals(days[today]))[1]
    pace = progress.steady_rate([(d, c[0]) for d, c in hist], PACE_DAYS) or 0
    if solved > 0 and pace >= 1:
        out[1] = solved / pace
    return out


def done_by(wait, today):
    """The day `wait` days after today: a date within 60 days, a month within
    ten years. wait is None for work that is not shrinking."""
    if wait is None or wait > 3650:
        return "no date yet"
    if wait <= 0:
        return "done"
    when = datetime.fromisoformat(today) + timedelta(days=max(1, round(wait)))
    return when.strftime("%-d %b" if wait < 60 else "%b %Y")


def stage_bar(counts):
    """One bar, a piece a stage, as wide as its share of the known puzzles."""
    total = sum(counts) or 1
    return '<span class="hbar">' + "".join(
        f'<span class="seg ph-{cls}" style="width:{100 * n / total:.2f}%" title="{label}: {n:,}"></span>'
        for (cls, label), n in zip(STAGES, counts) if n > 0) + "</span>"


def stage_table(counts, wait, today):
    """The bar's key: each stage, its puzzles and the day it is done. The
    OUTFLOW stages with no pace this week read WAITING; WORK says what drains each."""
    def when(i, cls, n):
        if i == 0:
            return ""
        if cls in OUTFLOW and wait[i] is None:
            return WAITING
        return done_by(wait[i], today)
    rows = [f'<tr><td><span class="key-dot ph-{cls}"></span>{label}</td><td>{n:,}</td>'
            f'<td>{when(i, cls, n)}</td><td>{WORK[cls]}</td></tr>'
            for i, ((cls, label), n) in enumerate(zip(STAGES, counts))]
    return ('<table class="progress-table"><tr><th></th><th>Puzzles</th><th>Done by</th><th>Work on it</th></tr>'
            + "".join(rows) + "</table>")


def hint_chart(days, today, wait):
    """Puzzles on the site and those with hints, by day, and with `wait` (days)
    a dashed line from today's hinted to the day it meets the site's."""
    lines = {cls: progress.funnel_series(days, st)[-CHART_DAYS:] for cls, st in (("filed", 2), ("hinted", 4))}
    if len(lines["hinted"]) < 2:
        return ""
    first, last = (datetime.fromisoformat(lines["hinted"][i][0]) for i in (0, -1))
    ahead = max(1, round(wait)) if wait and wait <= 60 else 0
    span = (last - first).days + ahead
    top = max(n for pts in lines.values() for _, n in pts)
    step = nice_step(top)
    ymax = step * -(-top // step)
    W, H, L, R, T, B = 640, 260, 60, 30, 12, 26

    def px(day):
        return L + (day - first).days / span * (W - L - R)

    def py(n):
        return T + (1 - n / ymax) * (H - T - B)
    body = [f'<line class="grid" x1="{L}" y1="{py(v):.1f}" x2="{W - R}" y2="{py(v):.1f}"/>'
            f'<text x="{L - 6}" y="{py(v) + 4:.1f}" text-anchor="end">{v:,}</text>'
            for v in range(0, ymax + 1, step)]
    for cls, pts in lines.items():
        xy = " ".join(f"{px(datetime.fromisoformat(d)):.1f},{py(n):.1f}" for d, n in pts)
        body.append(f'<polyline class="line ph-{cls}" points="{xy}"/>')
    mid = len(lines["hinted"]) // 2
    for cls, text, dy in (("filed", "on the site", -8), ("hinted", "with hints", 20)):
        d, n = lines[cls][mid]
        body.append(f'<text class="key ph-{cls}" x="{px(datetime.fromisoformat(d)):.1f}" '
                    f'y="{py(n) + dy:.1f}" text-anchor="middle">{text}</text>')
    body.append(f'<text x="{px(first):.1f}" y="{H - 6}" text-anchor="start">{short_day(first.date().isoformat())}</text>')
    label = "Puzzles on the site, and those with hints"
    if ahead:
        end = last + timedelta(days=ahead)
        body.append(f'<line class="pace" x1="{px(last):.1f}" y1="{py(lines["hinted"][-1][1]):.1f}" '
                    f'x2="{px(end):.1f}" y2="{py(lines["filed"][-1][1]):.1f}"/>'
                    f'<text x="{px(end):.1f}" y="{H - 6}" text-anchor="middle">{short_day(end.date().isoformat())}</text>')
        label += "; dashed, where the usual day of the last week leads"
    else:
        body.append(f'<text x="{px(last):.1f}" y="{H - 6}" text-anchor="end">{short_day(last.date().isoformat())}</text>')
    return svg(W, H, "".join(body), label)


def paper_bars(row, pages=()):
    """Each paper's own bar of STAGES, the most unhinted first, with how many
    it has left; the finished ones are named in a line after. A paper in
    `pages` links to its page (Paul 10-12: "clicking By series should take you
    to that series")."""
    papers = {s: at_stages(progress.nested(c)) for s, c in row.items()}
    papers = {s: c for s, c in papers.items() if sum(c)}

    def name(s):
        label = esc(series_name(s))
        return f'<a href="{site_url(series_path(s))}">{label}</a>' if s in pages else label
    left = sorted((s for s, c in papers.items() if sum(c[1:])), key=lambda s: -sum(papers[s][1:]))
    done = sorted((s for s in papers if s not in left), key=lambda s: -papers[s][0])
    bars = "".join(f'<div class="hrow"><span class="hl">{name(s)}</span>{stage_bar(papers[s])}'
                   f'<span class="hn">{sum(papers[s][1:]):,} left</span></div>' for s in left)
    return (f'<div class="hbars"><div class="hgrid">{bars}</div></div>'
            + (f'<p>Finished: {", ".join(map(name, done))}.</p>' if done else ""))


def progress_page(idx, today=None, now=None):
    """/progress/: what is left and when it will be done, for the puzzles on
    the site, for every puzzle known, and paper by paper. Filed, solved and
    hinted are this build's (every deploy); the rest are the newest recorded
    night's (tools/progress.py). now is the build's London time the page says
    it is as of."""
    if now is None and today is None:
        from zoneinfo import ZoneInfo
        now = datetime.now(ZoneInfo("Europe/London"))
    today = (today or now.date()).isoformat()
    as_of = f"{now:%H:%M} on {short_day(today)}" if now else short_day(today)
    days = progress.with_today(progress.load(), progress.index_counts(idx["puzzles"]), today)
    counts = at_stages(progress.nested_totals(days[today]))
    wait = waits(days, today)
    held, known, todo = sum(counts[:3]), sum(counts), counts[1] + counts[2]
    # The site's puzzles are all hinted when the slower of their two queues is empty.
    site = None if None in wait[1:3] else max(wait[1:3])
    if not todo:
        lead = f"All {held:,} puzzles on the site have hints."
    else:
        lead = f"{todo:,} of the {held:,} puzzles on the site still need hints."
        if done_by(site, today) != "no date yet":
            lead += f" They should all have them by about {done_by(site, today)}."
    title = "Progress: what\u2019s left to do"
    desc = (f"{counts[0]:,} of the {known:,} cryptic crosswords known to exist have full hints on "
            "Cryptic Teacher: what is left, and when it will be done.")
    canonical = f"{BASE}/progress/"
    crumbs = [("Cryptic Teacher", "/"), ("Progress", "")]
    page_ld = {"@context": "https://schema.org", "@type": "Article", "headline": title,
               "url": canonical, "description": desc, "isAccessibleForFree": True}
    body = [masthead(crumbs), '<main class="static-main tutorial-static">', f"<h1>{title}</h1>",
            f'<p class="takeaway">{lead}</p>',
            hint_chart(days, today, site),
            f"<h2>All {known:,} puzzles we know of</h2>",
            f'<div class="hbars">{stage_bar(counts)}</div>', stage_table(counts, wait, today),
            "<h2>By paper</h2>", paper_bars(days[today], set(listings(idx))),
            f'<p class="muted small-note">As of {as_of}. Dates assume the usual day of the last week, so one burst does not count. Need answers, Found to retry and Still to find are dated by what leaves them a day (answers arriving, puzzles filed or found, sources found), not by their count, which new puzzles refill; under one a day they say so. Scans to read have a date only while they are being read.</p>',
            f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>',
            "</main>"]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER
