"""The difficulty, enjoyment and setter badges, and a paper's difficulty strip.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import series as series_meta  # what each series IS; see tools/series.py
import site_words
from page_html import BASE, esc
from puzzle_style import UNRATED


# ------------------------------------------------------------------ hub page

LABEL_KINDS = {"diff": "difficulty", "joy": "enjoyment"}


def label_url(kind, word):
    """The page for one label: /difficulty/gentle/, /enjoyment/loved/."""
    return f"{BASE}/{LABEL_KINDS[kind]}/{esc(word.lower())}/"


def rating_badge(kind, word, link=True, said=""):
    """A difficulty band (kind "diff") or an enjoyment word ("joy"), the ONE way
    any page draws one: the outlined pill the app's ratingBadge() draws, its
    colour fixed per label by web/shared.css, linking to the page for that label.
    `link=False` where the badge already sits inside a link or a button. Nothing
    for no label. `said` is its tooltip. Every use goes through here (tests/test_rating_badges.py)."""
    if not word:
        return ""
    w = esc(word.lower())
    cls = f"badge {kind} {kind}-{w}"
    tip = f' title="{esc(said)}"' if said else ""
    if link:
        return f'<a class="{cls}" href="{label_url(kind, word)}"{tip}>{w}</a>'
    return f'<span class="{cls}"{tip}>{w}</span>'


def diff_badge(band, link=True, pct=None):
    """A difficulty band as a rating_badge(), its percentile `pct` as the tooltip."""
    return rating_badge("diff", band, link, f"It is {harder_than(pct)}." if pct is not None else "")


def joy_badge(word, link=True):
    """How much solvers enjoyed a puzzle (tools/enjoyment.py) as a rating_badge()."""
    return rating_badge("joy", word, link, site_words.joy(word) if word else "")


def explained_badge(cls, text, said, href=""):
    """A badge with its meaning as its tooltip: a link to the page that says more, or plain inside a row."""
    attrs = f'class="badge {cls}" title="{esc(said)}"'
    return f'<a {attrs} href="{BASE}{href}">{esc(text)}</a>' if href else f"<span {attrs}>{esc(text)}</span>"


def unrated_badge(why, link=False):
    """What a hinted puzzle with no band says in the band's place: "not rated: ...", neutral as "answers only"
    is, from puzzle_style.UNRATED. The app's difficultyBadge() draws the same off the index's copy of the table."""
    if not why:
        return ""
    label, said = UNRATED[why]
    return explained_badge("auto unrated", f"not rated: {label}", said, "/difficulty/#unrated" if link else "")


def setter_fans_said(fans):
    """What the dashed "setter usually liked" pill means, in the app's words."""
    liked, rated = fans
    return site_words.badge("setterFans", liked=liked, rated=rated)


def setter_fans_badge(fans, link=False):
    """The dashed pill for an unrated puzzle whose setter's puzzles solvers mostly loved or liked
    (tools/enjoyment.py setter_fans); its colour and dashes are web/shared.css's."""
    return explained_badge("setter-fans", "setter usually liked", setter_fans_said(fans),
                           "/enjoyment/#setter-fans" if link else "")


def harder_than(pct):
    """A difficulty percentile in words, the one way every page says it. The
    app's difficultyBadge() tooltip says it the same way."""
    return f"harder than {pct}% of rated puzzles here"


def series_badge(series, setter="", paper=True):
    """A series' pill, as the app's seriesChip() draws it: the paper, and the
    setter as a second segment when there is one (and it is not the paper's
    own name said twice). On a page about one paper, `paper` False leaves the
    setter alone, or nothing."""
    name = series_meta.badge(series)
    alone = not setter or setter.lower() == name.lower()
    if alone and not paper:
        return ""
    if alone or not paper:
        said = esc(name) if paper else f'<span class="sr-only">Set by </span>{esc(setter)}'
        return f'<span class="badge series">{said}</span>'
    return (f'<span class="badge series has-setter"><span class="series-name">{esc(name)}</span>'
            f'<span class="series-setter"><span class="sr-only">, set by </span>{esc(setter)}</span></span>')


STRIP_BINS, STRIP_MIN = 20, 10


def difficulty_strip(name, ps):
    """Where a series' rated puzzles fall on the site-wide difficulty
    percentile: one bar per twentieth, coloured by the band most of its puzzles
    in that bar carry, scaled to the series' own tallest bar so it shows shape
    and never size, with the median puzzle marked. Every series is drawn on the
    same 0-100 axis, so they compare down the page. Empty for a series with
    fewer than STRIP_MIN rated puzzles, too few for a shape."""
    rated = sorted((d["percentile"], d["band"]) for p in ps
                   if (d := p.get("difficulty") or {}).get("percentile") is not None
                   and d.get("band"))
    if len(rated) < STRIP_MIN:
        return ""
    bins = [{} for _ in range(STRIP_BINS)]
    for pct, band in rated:
        b = bins[min(int(pct * STRIP_BINS / 100), STRIP_BINS - 1)]
        b[band] = b.get(band, 0) + 1
    top = max(sum(b.values()) for b in bins)
    W, H, step = 300, 24, 300 / STRIP_BINS
    body = [f'<line class="axis" x1="0" y1="{H + .5}" x2="{W}" y2="{H + .5}"/>']
    for i, b in enumerate(bins):
        if b:
            h = H * sum(b.values()) / top
            band = max(b, key=b.get)
            body.append(f'<rect class="band diff-{esc(band.lower())}" x="{i * step + .5:.1f}" '
                        f'y="{H - h:.1f}" width="{step - 1:.1f}" height="{h:.1f}"/>')
    med_pct, med_band = rated[len(rated) // 2]
    x = W * med_pct / 100
    body.append(f'<line class="median" x1="{x:.1f}" y1="0" x2="{x:.1f}" y2="{H + 4}"/>'
                f'<text x="0" y="{H + 15}">easier</text>'
                f'<text x="{W}" y="{H + 15}" text-anchor="end">harder</text>')
    band = med_band.lower()
    label = f"{name}: its typical puzzle is {band}, {harder_than(med_pct)}."
    return (f'<figure class="chart strip"><svg viewBox="0 -2 {W} {H + 19}" role="img" '
            f'aria-label="{esc(label)}">{"".join(body)}</svg>'
            f'<figcaption>Typical puzzle: {diff_badge(band)}</figcaption></figure>')
