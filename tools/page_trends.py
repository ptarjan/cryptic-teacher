"""/progress/'s piles over time: the puzzles left by day, a small line for each kind of work and each paper's
pile, and what changed since the night before.

Part of tools/build_seo_pages.py. A night is {series: progress.Split} (progress.night_splits), and only a counted
night is drawn: a day with none is a gap. The history holds how many puzzles each pile had, not which ones, so where
a puzzle went is said only where the paper's own sums prove it (`changes`).
"""

import collections
from datetime import datetime, timedelta

import coverage_plans
from page_charts import CHART_DAYS, nice_step, short_day
from page_html import esc

#: Days the ledger began to count or sort the missing puzzles another way, and what changed, in a reader's words. No
#: change in a pile is told across one, as it would show counting as work. A change of tools/coverage.py that moves
#: puzzles between buckets, or in or out of the target, adds its first night here.
RECOUNTED = {
    "2026-12-27": "The puzzles were counted a new way. Copies of one puzzle in several books now count once, and many "
                  "were sorted into another kind of work, so the colours before and after do not compare.",
    "2027-01-01": "Puzzles whose only scan cannot be read whole, and those that each need a fix of their own, are now "
                  "counted apart, so the colours before and after do not compare.",
}
#: The kinds counted off the site's own puzzles, which no recount touches.
SITE_KINDS = ("hints", "answers")
#: A rise is explained under the chart when it is this share of the puzzles left, the MARKS largest first.
RISE, MARKS = .02, 4
#: What proves a change of several papers: the share of it whose cause is certain.
SURE = .75


def ordinal(day):
    return datetime.fromisoformat(day).toordinal()


def minus(n):
    return f"{n:+,}".replace("-", "\u2212")


def by_kind(series, key):
    return coverage_plans.plan(series, key).kind


def window(nights, today, splits):
    """The nights the page draws: CHART_DAYS of them up to today, whose splits are the page's own."""
    first = (datetime.fromisoformat(today) - timedelta(days=CHART_DAYS - 1)).date().isoformat()
    return {**{d: n for d, n in sorted(nights.items()) if first <= d < today}, today: splits}


def tally(night, group):
    """{group(series, key): puzzles} of a night's piles."""
    out = collections.Counter()
    for s, sp in night.items():
        for key, n in sp.piles.items():
            out[group(s, key)] += n
    return out


def left(night):
    return sum(sum(sp.piles.values()) for sp in night.values())


def recounted(a, b):
    """Whether the count itself changed after night `a`, up to `b`."""
    return any(a < day <= b for day in RECOUNTED)


def changes(before, after, group):
    """{group: Counter} of what is certain of each pile's change between two nights, summed over the papers: `new` came
    from outside the piles, `in` from another pile, `on` went to another pile or was finished, `out` left the target,
    and `unsure` could be either. No more of a rise is new than its paper's target grew, and no more of it moved in
    than the paper's other piles lost; a fall is bounded the same way."""
    out = collections.defaultdict(collections.Counter)
    for s in before.keys() | after.keys():
        a, b = before.get(s), after.get(s)
        was, now = (tally({s: x} if x else {}, group) for x in (a, b))
        grew = (b.target if b else 0) - (a.target if a else 0)
        done = (b.hinted if b else 0) - (a.hinted if a else 0)
        steps = {k: now[k] - was[k] for k in was.keys() | now.keys()}
        rose, fell = (sum(max(sign * d, 0) for d in (done, *steps.values())) for sign in (1, -1))
        for k, d in steps.items():
            inside, across, there, beyond = ("in", "new", fell, grew) if d > 0 else ("on", "out", rose, -grew)
            d = abs(d)
            sure = {inside: max(d - max(beyond, 0), 0), across: max(d - there, 0)}
            out[k].update({**sure, "unsure": d - sum(sure.values())})
    return out


#: What a pile's change is called, by its certain cause.
UP = {"new": "newly found", "in": "moved in"}
DOWN = {"on": "moved on", "out": "no longer counted"}


def why(kind, step, causes):
    """Why a pile of `kind` changed by `step`, in a few words."""
    names, other = (UP, "moved in or newly found") if step > 0 else (DOWN, "moved on or no longer counted")
    if kind == "hints" and step < 0:
        names = {**DOWN, "on": "finished"}
    total = sum(causes[c] for c in (*names, "unsure"))
    return next((names[c] for c in names if total and causes[c] >= SURE * total), other)


class Trends:
    """The change and the line of every pile, grouped by `group`(series, key), over the nights of window(). `at` is
    the night of the newest count: until tonight's is in, the piles it holds are still the night before's, and only
    the site's own have changed."""

    def __init__(self, nights, group, at=None):
        self.days = list(nights)
        self.today = self.days[-1]
        self.counts = {d: tally(n, group) for d, n in nights.items()}
        self.before = self.days[-2] if len(self.days) > 1 else None
        self.week = max((d for d in self.days if ordinal(self.today) - ordinal(d) in (7, 8)), default=None)
        self.stale = bool(at and self.before and at <= self.before)
        self.causes = changes(nights[self.before], nights[self.today], group) if self.before else {}

    def step(self, name, kind, since):
        """The pile's change since a night, or None where the two do not compare."""
        if since is None or (kind not in SITE_KINDS and recounted(since, self.today)):
            return None
        return self.counts[self.today][name] - self.counts[since][name]

    def said(self, name, kind):
        """The pile's change since the night before and over seven days."""
        out = []
        step = None if self.stale and kind not in SITE_KINDS else self.step(name, kind, self.before)
        if step == 0:
            out.append(f"no change since {since(self.before, self.today)}")
        elif step:
            text = f"<b>{minus(step)}</b> since {since(self.before, self.today)}, {why(kind, step, self.causes[name])}"
            out.append(f'<span class="won">{text}</span>' if kind == "hints" and step < 0 else text)
        week = self.step(name, kind, self.week)
        if week is not None:
            out.append(f"<b>{minus(week)}</b> in 7 days" if week else "no change in 7 days")
        if not out and self.before and (late := recount_day(self.today)):
            return f"counted a new way on {short_day(late)}"
        return " \u00b7 ".join(out)

    def show(self, name, kind):
        """The pile's line and its change in words; nothing for a pile with no night before this one."""
        said, line = self.said(name, kind), spark({d: c[name] for d, c in self.counts.items()}, kind)
        return f'<span class="trend">{line}<span>{said}</span></span>' if said or line else ""


def since(day, today):
    return "yesterday" if ordinal(today) - ordinal(day) == 1 else short_day(day)


def spark(counts, kind):
    """A pile's counts by day as a small line from zero up. At a recount a dashed upright divides it, and the
    line before it is faint, runs level up to it and then up or down it to the first count made the new way."""
    days, top = list(counts), max(counts.values(), default=0)
    if len(days) < 2 or not top:
        return ""
    W, H, PAD = 144, 44, 4
    first, span = ordinal(days[0]), max(ordinal(days[-1]) - ordinal(days[0]), 1)
    runs, last, bars, since = [[]], None, "", ""

    def x_of(day):
        return f"{PAD + (ordinal(day) - first) * (W - 2 * PAD) / span:.0f}"

    for day, n in counts.items():
        y = f"{H - PAD - n * (H - 2 * PAD) / top:.0f}"
        if last and kind not in SITE_KINDS and recounted(last, day):
            runs[-1] += [f"{x_of(day)},{runs[-1][-1].split(',')[1]}", f"{x_of(day)},{y}"]
            runs.append([])
            bars += f'<line x1="{x_of(day)}" x2="{x_of(day)}" y1="0" y2="{H}"/>'
            since = f", counted a new way since {short_day(day)}"
        runs[-1].append(f"{x_of(day)},{y}")
        last = day
    lines = ""
    for run in runs:
        old = "" if run is runs[-1] else ' class="old"'
        lines += f'<polyline{old} points="{" ".join(run)}"/>' if len(run) > 1 else ""
    x, y = runs[-1][-1].split(",")
    label = f"{counts[days[0]]:,} on {short_day(days[0])}, {counts[days[-1]]:,} now{since}"
    return (f'<svg class="spark ph-{kind}" viewBox="0 0 {W} {H}" role="img" aria-label="{label}">{bars}{lines}'
            f'<circle cx="{x}" cy="{y}" r="4"/></svg>')


def sums(night):
    """(known, outside the target, hinted) of a night."""
    hinted, outside = sum(sp.hinted for sp in night.values()), sum(sp.outside for sp in night.values())
    return hinted + left(night) + outside, outside, hinted


def rise_text(before, after):
    """Why more puzzles are left than the night before, from what grew: each part worth a tenth of the rise."""
    known, outside, hinted = (b - a for a, b in zip(sums(before), sums(after)))
    rise = left(after) - left(before)
    parts = [(-outside, "a free copy was found of {} puzzles we had none for"),
             (known, "{} puzzles we had not known of were added"),
             (-hinted, "{} fewer puzzles had full hints, so they went back to be done")]
    said = [text.format(f"{n:,}") for n, text in parts if n >= rise / 10]
    return f"{rise:,} more left" + (f": {', and '.join(said)}." if said else ".")


def marks(nights):
    """[(day, why)] of the days the chart explains: every recount, and the largest rises, oldest first."""
    days = list(nights)
    out = {d: RECOUNTED[d] for d in days[1:] if d in RECOUNTED}
    rises = [(left(nights[b]) - left(nights[a]), a, b) for a, b in zip(days, days[1:])
             if not recounted(a, b) and left(nights[b]) - left(nights[a]) > RISE * left(nights[a])]
    out.update({b: rise_text(nights[a], nights[b]) for _, a, b in sorted(rises, reverse=True)[:MARKS]})
    return sorted(out.items())


def left_chart(nights):
    """The puzzles left by day, a column a night, stacked by kind of work in the colours of the table under it, with
    the days that need a word numbered and explained."""
    days = list(nights)
    if len(days) < 2:
        return ""
    kinds = {d: tally(n, by_kind) for d, n in nights.items()}
    totals = {d: sum(c.values()) for d, c in kinds.items()}
    step = nice_step(max(totals.values()))
    ymax = step * -(-max(totals.values()) // step) or step
    W, H, L, R, T, B = 360, 220, 30, 2, 18, 18
    first, span = ordinal(days[0]), ordinal(days[-1]) - ordinal(days[0]) + 1
    slot, tall = (W - L - R) / span, H - T - B
    wide = min(slot * .84, 24)

    def mid(day):
        return L + (ordinal(day) - first + .5) * slot

    def py(n):
        return T + (1 - n / ymax) * tall

    def tick(v):
        return f"{v // 1000}k" if v and step >= 1000 else f"{v:,}"
    body = [f'<line class="grid" x1="{L}" y1="{py(v):.1f}" x2="{W - R}" y2="{py(v):.1f}"/>'
            f'<text x="{L - 4}" y="{py(v) + 4:.1f}" text-anchor="end">{tick(v)}</text>'
            for v in range(0, ymax + 1, step)]
    base = dict.fromkeys(days, 0)
    for kind in coverage_plans.KINDS:
        path = ""
        for day in days:
            if n := kinds[day][kind]:
                path += f"M{mid(day) - wide / 2:.1f} {py(base[day]):.1f}h{wide:.1f}V{py(base[day] + n):.1f}h-{wide:.1f}z"
                base[day] += n
        if path:
            body.append(f'<path class="ph-{kind}" d="{path}"/>')
    told = marks(nights)
    for i, (day, _) in enumerate(told, 1):
        y = py(totals[day]) - 9
        body.append(f'<circle class="mark" cx="{mid(day):.1f}" cy="{y:.1f}" r="6.5"/>'
                    f'<text class="mark" x="{mid(day):.1f}" y="{y + 3.5:.1f}" text-anchor="middle">{i}</text>')
    body.append(f'<text x="{L}" y="{H - 4}">{short_day(days[0])}</text>'
                f'<text x="{W - R}" y="{H - 4}" text-anchor="end">{short_day(days[-1])}</text>')
    a, b = totals[days[0]], totals[days[-1]]
    label = f"Puzzles left each day: {a:,} on {short_day(days[0])}, {b:,} now. The colours are the kinds of work in the table below."
    notes = "".join(f"<li><b>{short_day(day)}</b> {esc(text[0].upper() + text[1:])}</li>" for day, text in told)
    return (f'<figure class="chart left-chart"><svg viewBox="0 0 {W} {H}" role="img" aria-label="{esc(label)}">{"".join(body)}</svg>'
            f'<figcaption>{esc(label)}</figcaption>' + (f'<ol class="marks">{notes}</ol>' if notes else "") + "</figure>")


def news(nights, at=None):
    """What changed since the night before, as a sum that ends at the puzzles left, then the piles that puzzles moved
    out of and into. Across a recount only the finished are told, and
    until tonight's count is in (`at`, as Trends has it) only the moves of the site's own puzzles."""
    days = list(nights)
    if len(days) < 2:
        return ""
    before, today = days[-2:]
    a, b = nights[before], nights[today]
    done = sums(b)[2] - sums(a)[2]
    came = left(b) - left(a) + done
    when = since(before, today)
    finished = f"{done:,} finished" if done >= 0 else f"{-done:,} fewer with full hints"
    if recounted(before, today):
        return f'<p class="news"><b>Since {when}:</b> {finished}. The way of counting changed too, so nothing else compares.</p>'
    parts = [finished] if done else []
    if came:
        parts.append(f"{came:,} newly found" if came > 0 else f"{-came:,} no longer counted")
    out = [f"<b>Since {when}:</b> {', '.join(parts) or 'nothing finished and nothing new'}. "
           f"{left(a):,} left then, {left(b):,} now."]
    causes = changes(a, b, by_kind)
    if at and at <= before:
        causes = {k: c for k, c in causes.items() if k in SITE_KINDS}
    was, now = tally(a, by_kind), tally(b, by_kind)
    net = {k: now[k] - was[k] for k in causes}
    for cause, word in (("on", "Moved out of"), ("in", "Moved into")):
        moved = sorted(((min(c[cause], abs(net[k])) if (net[k] > 0) == (cause == "in") else 0, k) for k, c in causes.items()
                        if not (k == "hints" and cause == "on")), reverse=True)
        said = [f"{coverage_plans.KINDS[k].name} {n:,}" for n, k in moved[:3] if n > 0]
        if said:
            out.append(f"{word}: {', '.join(said)}.")
    return f'<p class="news">{" ".join(out)}</p>'


def recount_day(today):
    """The newest recount, while it still hides the week's change; else None."""
    late = max((d for d in RECOUNTED if d <= today), default=None)
    return late if late and ordinal(today) - ordinal(late) < 7 else None


def recount_note(today):
    """The line under the table while a recount still hides the week's change."""
    late = recount_day(today)
    if late is None:
        return ""
    return (f'<p class="muted small-note">The counting changed on {short_day(late)}. Lines before it are faint, and '
            "changes over 7 days come back a week after it.</p>")
