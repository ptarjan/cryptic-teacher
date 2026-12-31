"""The difficulty, enjoyment and setter badges, and a paper's difficulty strip.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import series as series_meta  # what each series IS; see tools/series.py
from page_html import BASE, esc
from puzzle_style import UNRATED


# ------------------------------------------------------------------ hub page

LABEL_KINDS = {"diff": "difficulty", "joy": "enjoyment"}


def label_url(kind, word):
    """The page for one label: /difficulty/gentle/, /enjoyment/loved/."""
    return f"{BASE}/{LABEL_KINDS[kind]}/{esc(word.lower())}/"


def rating_badge(kind, word, link=True):
    """A difficulty band (kind "diff") or an enjoyment word ("joy"), the ONE way
    any page draws one: the outlined pill the app's ratingBadge() draws, its
    colour fixed per label by web/shared.css, linking to the page for that label.
    `link=False` where the badge already sits inside a link or a button. Nothing
    for no label. Every use goes through here (tests/test_rating_badges.py)."""
    if not word:
        return ""
    w = esc(word.lower())
    cls = f"badge {kind} {kind}-{w}"
    if link:
        return f'<a class="{cls}" href="{label_url(kind, word)}">{w}</a>'
    return f'<span class="{cls}">{w}</span>'


def diff_badge(band, link=True):
    """A difficulty band as a rating_badge()."""
    return rating_badge("diff", band, link)


def joy_badge(word, link=True):
    """How much solvers enjoyed a puzzle (tools/enjoyment.py) as a rating_badge()."""
    return rating_badge("joy", word, link)


def unrated_badge(why):
    """What a hinted puzzle with no band says in the band's place: "not rated: ...", neutral as "answers only"
    is, from puzzle_style.UNRATED. The app's difficultyBadge() draws the same off the index's copy of the table."""
    if not why:
        return ""
    label, said = UNRATED[why]
    return f'<span class="badge auto unrated" title="{esc(said)}">not rated: {esc(label)}</span>'


def setter_fans_said(fans):
    """What the dashed "setter usually liked" pill means, the one way every page says it
    (the app's setterFansBadge() tooltip says it the same way)."""
    liked, rated = fans
    return (f"Nobody has rated this puzzle. Solvers loved or liked {liked} of the {rated} puzzles by this "
            "setter that they rated. That is a forecast from who set it, not a rating.")


def setter_fans_badge(fans):
    """The dashed pill for an unrated puzzle whose setter's puzzles solvers mostly loved or liked
    (tools/enjoyment.py setter_fans); its colour and dashes are web/shared.css's."""
    return f'<span class="badge setter-fans" title="{esc(setter_fans_said(fans))}">setter usually liked</span>'


def harder_than(pct):
    """A difficulty percentile in words, the one way every page says it. The
    app's difficultyBadge() tooltip says it the same way."""
    return f"harder than {pct}% of rated puzzles here"


def series_badge(series, setter=""):
    """A series' pill, as the app's seriesChip() draws it: the paper, and the
    setter as a second segment when there is one (and it is not the paper's
    own name said twice)."""
    name = series_meta.badge(series)
    if not setter or setter.lower() == name.lower():
        return f'<span class="badge series">{esc(name)}</span>'
    return (f'<span class="badge series has-setter"><span class="series-name">{esc(name)}</span>'
            f'<span class="series-setter"><span class="sr-only">, set by </span>{esc(setter)}</span></span>')


# The badges and the difficulty scale, said once in words. Every listing page
# carries it: a reader arriving from a search lands there, not on the hub.
BADGE_KEY = ("<strong>full hints</strong>: every clue explained. "
             "<strong>hints via</strong> a blog: definitions and wordplay marked up from that "
             "blog's write-up, our own explanations not written yet. "
             "<strong>answers only</strong>: answers now, no explanations yet. "
             "<strong>unverified answers</strong>: our own solve, not confirmed by the "
             "paper (a recent prize puzzle's are confirmed when the paper prints its key); "
             "<strong>a few unverified answers</strong>: all but one or two confirmed. Difficulty runs <strong>gentle</strong>, <strong>moderate</strong>, "
             f'<strong>tough</strong>, <strong>brutal</strong> (<a href="{BASE}/difficulty/">'
             'how difficulty is rated</a>); a puzzle that scale does not fit says '
             '<strong>not rated</strong> and why. What solvers said makes some puzzles '
             "<strong>loved</strong>, <strong>liked</strong>, <strong>average</strong> or <strong>mixed</strong> "
             f'(<a href="{BASE}/enjoyment/">how enjoyment is rated</a>).')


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
            f'<figcaption>Typical puzzle {diff_badge(band)}, {harder_than(med_pct)}.'
            '</figcaption></figure>')
