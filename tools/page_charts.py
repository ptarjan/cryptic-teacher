"""The charts of /difficulty/, /enjoyment/, /progress/ and the setter pages.

Part of tools/build_seo_pages.py, which imports every name here.
"""

from datetime import datetime, timedelta

import coverage_plans
import difficulty  # the weights, bands and constants /difficulty/ quotes
import enjoyment  # the words /enjoyment/ explains
import progress  # the phase history /progress/ draws
from page_html import esc
from page_badges import diff_badge, joy_badge

CHART_DAYS = 45   # days of history /progress/ charts


def signed(x):
    """+0.50, &minus;0.25, and 0.00 for anything that rounds to zero."""
    x = round(x, 2)
    return "0.00" if x == 0 else f"{x:+.2f}".replace("-", "&minus;")


def svg(w, h, body, label):
    """An inline chart. Colours come from web/site.css (.chart), so it follows
    the site's light and dark themes."""
    return (f'<figure class="chart"><svg viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{esc(label)}">{body}</svg><figcaption>{esc(label)}</figcaption></figure>')


def short_day(iso):
    return datetime.fromisoformat(iso).strftime("%-d %b")


def nice_step(top, ticks=4):
    """A 1, 2 or 5 times a power of ten that cuts 0..top into about `ticks`."""
    raw = max(top, 1) / ticks
    mag = 10 ** (len(str(int(raw))) - 1)
    return next(m * mag for m in (1, 2, 5, 10) if m * mag >= raw)


def weights_chart(order, labels):
    """Horizontal bars, one per component, from difficulty.WEIGHTS."""
    total = sum(difficulty.WEIGHTS.values())
    top = max(difficulty.WEIGHTS.values())
    row, left, width = 22, 170, 300
    body = []
    for i, k in enumerate(order):
        w = difficulty.WEIGHTS[k]
        y = i * row
        body.append(f'<text x="{left - 8}" y="{y + 15}" text-anchor="end">{esc(labels[k])}</text>'
                    f'<rect class="bar" x="{left}" y="{y + 4}" width="{width * w / top:.1f}" height="14"/>'
                    f'<text x="{left + width * w / top + 6:.1f}" y="{y + 15}">'
                    f'{round(100 * w / total)}%</text>')
    return svg(left + width + 50, len(order) * row + 4, "".join(body),
               "Share of the rating each measure carries")


def bands_chart(idx):
    """One stacked bar: how the badged puzzles split across the bands now, with
    each band's badge and share beneath."""
    counts = {}
    for p in idx["puzzles"]:
        b = (p.get("difficulty") or {}).get("band")
        if b:
            counts[b] = counts.get(b, 0) + 1
    total = sum(counts.values())
    if not total:
        return ""
    bands = [band for _, band in difficulty.BANDS if counts.get(band)]
    bar = "".join(f'<span class="seg diff-{esc(b.lower())}" style="width:{100 * counts[b] / total:.2f}%"></span>'
                  for b in bands)
    key = "".join(f"<span>{diff_badge(b)} {round(100 * counts[b] / total)}%</span>" for b in bands)
    return (f'<figure class="chart hbars" role="group" aria-label="How the {total:,} badged puzzles split '
            f'across the bands"><div class="hbar">{bar}</div><div class="hkey">{key}</div></figure>')


def scatter(idx):
    """The badge rating of every rated Times daily against its NITCH minus
    the weekday mean of all rated Times dailies, with the rank correlation of
    exactly the points drawn."""
    sn = difficulty.load_snitch()
    by = {}
    for pid, v in sn.items():
        if pid.rpartition("-")[0] == "times":
            by.setdefault(datetime.fromisoformat(v["date"]).weekday(), []).append(v["nitch"])
    means = {d: sum(x) / len(x) for d, x in by.items()}
    pts = []
    for p in idx["puzzles"]:
        d, v = p.get("difficulty") or {}, sn.get(p.get("id"))
        if v and d.get("index") is not None and p.get("series") == "times":
            pts.append((d["index"], v["nitch"] - means[datetime.fromisoformat(v["date"]).weekday()]))
    if len(pts) < 30:
        return ""
    rho = difficulty._spearman([a for a, _ in pts], [b for _, b in pts])
    xs, ys = sorted(a for a, _ in pts), sorted(b for _, b in pts)
    # The middle 98% sets the axes, so a few outliers do not squash the rest.
    lo_x, hi_x = xs[len(xs) // 100], xs[-1 - len(xs) // 100]
    lo_y, hi_y = ys[len(ys) // 100], ys[-1 - len(ys) // 100]
    W, H, L, B = 520, 300, 40, 30
    def px(a):
        return L + (min(max(a, lo_x), hi_x) - lo_x) / (hi_x - lo_x) * (W - L - 10)
    def py(b):
        return (H - B) - (min(max(b, lo_y), hi_y) - lo_y) / (hi_y - lo_y) * (H - B - 10)
    body = [f'<line class="axis" x1="{L}" y1="{py(0):.1f}" x2="{W - 10}" y2="{py(0):.1f}"/>',
            f'<line class="axis" x1="{px(0):.1f}" y1="10" x2="{px(0):.1f}" y2="{H - B}"/>']
    body += [f'<circle class="dot" cx="{px(a):.1f}" cy="{py(b):.1f}" r="2.2"/>' for a, b in pts]
    body.append(f'<text x="{W - 10}" y="{H - 8}" text-anchor="end">our rating, easier &#8594; harder</text>'
                f'<text x="12" y="{H / 2}" transform="rotate(-90 12 {H / 2})" text-anchor="middle">'
                f"NITCH minus weekday mean</text>"
                f'<text class="big" x="{L + 8}" y="26">rho {signed(rho)}, {len(pts):,} Times puzzles</text>')
    return svg(W, H, "".join(body),
               "Each dot is a Times daily with full hints: the rating its badge shows, posted times "
               "included where there are enough, against how much "
               "slower than usual for its weekday the SNITCH solvers were. The rho is over every dot, "
               "not held out.")


def hbars(rows, label):  # a row's label is HTML: pass esc()'d text or a badge
    """Horizontal bars as HTML (web/site.css .hbars): text stays its size, a label
    shows in full, and on a phone it sits above its bar. Each row is (label,
    [(css class, fraction of the bar)], note): a stacked bar for the parts of a
    whole, a single part for a share. Nothing for no rows."""
    if not rows:
        return ""
    out = []
    for text, segs, note in rows:
        bar = "".join(f'<span class="seg {esc(cls)}" style="width:{100 * frac:.2f}%"></span>'
                      for cls, frac in segs if frac > 0)
        out.append(f'<div class="hrow"><span class="hl">{text}</span>'
                   f'<span class="hbar">{bar}</span><span class="hn">{esc(note)}</span></div>')
    return (f'<figure class="chart hbars" role="group" aria-label="{esc(label)}">'
            f'<div class="hgrid">{"".join(out)}</div></figure>')


def joy_rows(items, name=lambda k: esc(str(k))):
    """hbars rows for [(key, Counter(joy))]: the four words stacked, whole bar = every rated puzzle."""
    rows = []
    for k, c in items:
        total = sum(c.values())
        rows.append((name(k), [(f"joy-{w}", c[w] / total) for w in enjoyment.BANDS], f"{total:,}"))
    return rows


def joy_key():
    """The one colour key for every chart that stacks the four enjoyment words."""
    return '<div class="hbars"><div class="hkey">' + "".join(joy_badge(w) for w in enjoyment.BANDS) + "</div></div>"


def kind_bar(hinted, kinds):
    """One bar, the hinted then a piece a kind, each as wide as its share."""
    parts = [("hinted", "Hinted", hinted)] + [(k, coverage_plans.KINDS[k].name, n) for k, n in kinds.items()]
    total = sum(n for *_, n in parts) or 1
    return '<span class="hbar">' + "".join(
        f'<span class="seg ph-{cls}" style="width:{100 * n / total:.2f}%" title="{label}: {n:,}"></span>'
        for cls, label, n in parts if n > 0) + "</span>"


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
