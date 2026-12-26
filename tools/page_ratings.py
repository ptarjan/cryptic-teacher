"""/difficulty/, /enjoyment/, the page of each rating label, and the setter pages.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import collections
import json
import re
from datetime import date, datetime

import difficulty  # the weights, bands and constants /difficulty/ quotes
import difficulty_check  # the held-out scorecard /difficulty/ quotes
import enjoyment  # the words /enjoyment/ explains
import enjoyment_stats  # the counts and sentences under /enjoyment/'s charts
from enjoyment_stats import listed
import nice_clue  # the rule /enjoyment/ describes
import solver_pick  # the other mark's rule and counts
import series as series_meta  # what each series IS; see tools/series.py
import setters  # which setters have a page, and under what name
from fetch_puzzle import read_puzzle_view  # one glob, one reader for every tool
import puzzle_paths  # one puzzles/ for every tool
from groups import entry_id
from page_html import BASE, FOOTER, ROOT, breadcrumb_ld, esc, head, ld, masthead, solve_url
from page_rows import display_number, number_day, row_date
from page_badges import LABEL_KINDS, diff_badge, joy_badge, rating_badge
from page_lists import series_name, series_path


# ------------------------------------------------------------ difficulty page

DIFFICULTY_TEMPLATE = ROOT / "tools" / "difficulty_page.html"
COMPONENT = re.compile(r"<!-- component: (\w+) \| ([^>]*?) -->\n(.*?)(?=<!-- component:|\Z)", re.DOTALL)


def signed(x):
    """+0.50, &minus;0.25, and 0.00 for anything that rounds to zero."""
    x = round(x, 2)
    return "0.00" if x == 0 else f"{x:+.2f}".replace("-", "&minus;")


def difficulty_bands(idx):
    """The band table: where each band is cut, how many puzzles are in it now,
    and the NITCH range its Times badges quote. All of it read off
    difficulty.BANDS and the index."""
    counts = {}
    for p in idx["puzzles"]:
        b = (p.get("difficulty") or {}).get("band")
        if b:
            counts[b] = counts.get(b, 0) + 1
    total = sum(counts.values()) or 1
    ranges = idx.get("snitchRanges") or {}
    quoted = [s for s in difficulty.SNITCH_SERIES if ranges.get(s)]
    head = ("<tr><th>Band</th><th>Score</th><th>Puzzles here now</th>"
            + "".join(f"<th>{esc(series_name(s))} NITCH</th>" for s in quoted) + "</tr>")
    rows, lo = [], None
    for hi, band in difficulty.BANDS:
        cut = (f"below {signed(hi)}" if lo is None else
               f"above {signed(lo)}" if hi == float("inf") else f"{signed(lo)} to {signed(hi)}")
        n = counts.get(band, 0)
        nitch = "".join(
            f"<td>{r["q1"]}&ndash;{r["q3"]}</td>" if (r := ranges[s].get(band)) else "<td>&ndash;</td>"
            for s in quoted)
        rows.append(f'<tr><td>{diff_badge(band)}</td><td>{cut}</td>'
                    f"<td>{n:,} ({round(100 * n / total)}%)</td>{nitch}</tr>")
        lo = hi
    return f"<table>{head}{''.join(rows)}</table>"


def svg(w, h, body, label):
    """An inline chart. Colours come from web/site.css (.chart), so it follows
    the site's light and dark themes."""
    return (f'<figure class="chart"><svg viewBox="0 0 {w} {h}" role="img" '
            f'aria-label="{esc(label)}">{body}</svg><figcaption>{esc(label)}</figcaption></figure>')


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


def difficulty_page(idx):
    """Render tools/difficulty_page.html as /difficulty/.

    The prose is hand-written; every number and list is filled in here from
    the code that computes it, so the page cannot describe a rating other than
    the one the badges show. The held-out numbers come from
    tools/data/difficulty_check.json, which the nightly job rewrites, and are
    quoted only if that file was measured under today's weights and baseline.
    """
    text = DIFFICULTY_TEMPLATE.read_text(encoding="utf-8")
    text = re.sub(r"\A<!--.*?-->\n", "", text, flags=re.DOTALL)
    blocks = {m.group(1): (m.group(2).strip(), m.group(3).strip()) for m in COMPONENT.finditer(text)}
    text = text[:m.start()].rstrip() + "\n" if (m := COMPONENT.search(text)) else text
    if set(blocks) != set(difficulty.WEIGHTS):
        raise SystemExit(f"{DIFFICULTY_TEMPLATE.name} describes components "
                         f"{sorted(blocks)}, but difficulty.WEIGHTS has "
                         f"{sorted(difficulty.WEIGHTS)}: add or remove a block to match")

    check = json.loads(difficulty_check.OUT.read_text(encoding="utf-8")) \
        if difficulty_check.OUT.exists() else {}
    live = bool(check) and difficulty_check.current(check)
    order = sorted(difficulty.WEIGHTS, key=lambda k: -difficulty.WEIGHTS[k])
    total = sum(difficulty.WEIGHTS.values())
    comps = []
    for k in order:
        label, prose = blocks[k]
        w = difficulty.WEIGHTS[k]
        alone = (f" &middot; on its own {signed(check['components'][k]['mean'])}"
                 if live and k in check.get("components", {}) else "")
        comps.append(f'<h3 id="{esc(k)}">{esc(label)}</h3>\n'
                     f'<p class="muted">Weight {w:g}, {round(100 * w / total)}% of the rating{alone}</p>\n'
                     f"{prose}")

    base = difficulty.load_baseline()
    blend = base.get("comment_blend") or {}
    blended = listed([f"the {esc(series_name(s))} ({blend[s]['index']['n']:,} puzzles)"
                      for s in sorted(blend, key=lambda s: -blend[s]["index"]["n"])]) or "no series yet"
    labels = {k: blocks[k][0].lower() for k in difficulty.WEIGHTS}
    portable = listed([labels[k] for k in order if k in difficulty.PORTABLE])

    if live:
        h, b = check["heldout"], check["blended"]
        def row(name, key):
            c, cb = h[key], b[key]
            return (f"<tr><td>{name}</td><td>{c['n']:,}</td><td>{signed(c['mean'])}</td>"
                    f"<td>{signed(cb['mean'])}</td></tr>")
        checks = ("<table><tr><th>Puzzles tested</th><th>Number</th><th>Clue rating</th>"
                  "<th>With posted times</th></tr>"
                  + row("Times, with our hints", "annotated")
                  + row("Times, using only the measures that need no hints", "portable")
                  + row("Sunday Times, with our hints (plain NITCH)", "sunday")
                  + "</table>"
                  f'<p class="muted">Each figure is the average over the three periods. Measured '
                  f"on SNITCH ratings up to {esc(check['snitch_newest'])}.</p>")
        g = check["gentle_margin"]
        margin = (f"The rating puts them {g['margin']:.2f} standard deviations below the other "
                  f"series ({g['gentle_n']:,} gentle puzzles against {g['other_n']:,} others). "
                  f"A change that pushed this below {g['floor']:g} would be rejected.")
    else:
        checks = ("<p>These figures are being re-measured for the current version of the "
                  "rating and will be back after the next nightly run.</p>")
        margin = ("The rating has to put them clearly below the other series, by at least "
                  f"{difficulty.MARGIN_FLOOR:g} standard deviations.")

    fill = {"bands": difficulty_bands(idx), "bands_chart": bands_chart(idx),
            "weights_chart": weights_chart(order, {k: blocks[k][0] for k in order}),
            "scatter": scatter(idx), "component_count": str(len(order)),
            "components": "\n".join(comps), "comment_min_times": str(difficulty.COMMENT_MIN_TIMES),
            "comment_series_min": str(difficulty.COMMENT_SERIES_MIN), "blended_series": blended,
            "checks": checks, "margin": margin, "portable_measures": portable,
            "base": BASE}
    unused = set(fill) - set(re.findall(r"\{\{(\w+)\}\}", text))   # {{base}} is used twice
    text = re.sub(r"\{\{(\w+)\}\}", lambda m: fill[m.group(1)], text)
    if unused:
        raise SystemExit(f"{DIFFICULTY_TEMPLATE.name} never uses "
                         + ", ".join("{{" + k + "}}" for k in sorted(unused)))

    title = "How the difficulty rating works"
    desc = ("How Cryptic Teacher rates a cryptic crossword gentle, moderate, tough or brutal: "
            "what it measures, how each part is weighted, and how it is checked against real "
            "solve times.")
    canonical = f"{BASE}/difficulty/"
    crumbs = [("Cryptic Teacher", "/"), ("How difficulty is rated", "")]
    page_ld = {"@context": "https://schema.org", "@type": "Article",
               "headline": title, "url": canonical, "description": desc,
               "isAccessibleForFree": True}
    body = [masthead(crumbs), '<main class="static-main tutorial-static">',
            f"<h1>{title}</h1>", text,
            f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>',
            "</main>"]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER

# ------------------------------------------------------------ enjoyment page

ENJOYMENT_TEMPLATE = ROOT / "tools" / "enjoyment_page.html"
CTC_CHANNEL = "https://www.youtube.com/@CrackingTheCryptic"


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


def paper_link(series):
    """A paper's name, linking to its page in the archive."""
    return f'<a href="{BASE}{series_path(series)}">{esc(series_name(series))}</a>'


#: The clue /enjoyment/ shows as a worked example: a filed puzzle's clue that
#: earns both marks. The build reads it from the file and refuses to show it if
#: it no longer earns them, so the example cannot go stale.
EXAMPLE_CLUE = ("times-29716", "27-across")


def spaced(answer, enumeration):
    """An answer printed as the enumeration says: TAXIRANK (4,4) as TAXI RANK. A hyphen
    or a one-word enumeration is left as it is."""
    sizes = [int(n) for n in re.findall(r"\d+", str(enumeration or ""))]
    if len(sizes) < 2 or sum(sizes) != len(answer) or "," not in str(enumeration) or "-" in str(enumeration):
        return answer
    out, at = [], 0
    for n in sizes:
        out.append(answer[at:at + n])
        at += n
    return " ".join(out)


def nice_example():
    """The example clue with its explanation, or "" where its puzzle is not held."""
    path = puzzle_paths.find(EXAMPLE_CLUE[0])
    if path is None:
        return ""
    puz = read_puzzle_view(path)
    for e in puz["entries"]:
        ann = e.get("annotation")
        if entry_id(e) == EXAMPLE_CLUE[1] and isinstance(ann, dict):
            break
    else:
        raise SystemExit(f"{EXAMPLE_CLUE} is not in {path.name}")
    if not nice_clue.is_nice(ann, nice_clue.mostly_definitions(puz)) or EXAMPLE_CLUE[1] not in solver_pick.picks(puz["id"]):
        raise SystemExit(f"{EXAMPLE_CLUE} no longer earns both marks: pick another example for /enjoyment/")
    parts = (ann.get("wordplay") or {}).get("parts") or []
    note = parts[0].get("note") if (ann.get("wordplay") or {}).get("op") == "cryptic" and parts else None
    if not note:
        raise SystemExit(f"{EXAMPLE_CLUE} has no cryptic-definition note to explain it with")
    return (f"<p>A real clue that earns both marks, from a Times puzzle:</p>"
            f'<div class="mini"><p class="clue">{esc(e["clue"]["text"])} '
            f'({esc(str(e["clue"].get("enumeration") or ""))})</p>'
            f"<p>Answer: <strong>{esc(spaced(e['solution'], e['clue'].get('enumeration')))}</strong>, "
            f"from {esc(puz['name'])}.</p>"
            f"<p>It is a cryptic definition: the whole clue is the definition, with no separate wordplay. "
            f"Here, {esc(note)}.</p></div>")


def enjoyment_page(idx, facts=()):
    """Render tools/enjoyment_page.html as /enjoyment/.

    Like difficulty_page(), the prose is hand-written and every number, chart
    and the sentence under it is filled in from the code that decides the
    rating or the mark, or from the puzzles this build has just read, so the
    page cannot describe a rule other than the one in force. A chart with too
    little data under it is left out, with its sentence.
    """
    text = ENJOYMENT_TEMPLATE.read_text(encoding="utf-8")
    text = re.sub(r"\A<!--.*?-->\n", "", text, flags=re.DOTALL)
    stats = enjoyment_stats
    puzzles, facts = idx["puzzles"], list(facts)

    thirds = stats.by_difficulty(puzzles)
    top_setters = stats.by_setter(puzzles)
    split = stats.named_split(facts)
    picks = solver_pick.flatten(solver_pick.load())
    m = solver_pick.MEASURED
    marks = ('<div class="clue-marks">'
             f'<details class="nice-clue"><summary>Nice clue</summary>{esc(stats.NICE_SENTENCE)}</details>'
             f'<details class="nice-clue pick-clue"><summary>Solvers\' pick</summary>'
             f'{esc(stats.PICK_SENTENCE)}</details></div>')

    fill = {
        "base": BASE,
        "joy_key": joy_key(),
        "joy_badges": " ".join(joy_badge(w) for w in enjoyment.BANDS),
        "setter_fans_badge": '<span class="badge setter-fans">setter usually liked</span>',
        "fans_rated": str(enjoyment.SETTER_FANS[0]),
        "fans_share": f"{round(100 * enjoyment.SETTER_FANS[1])}%",
        "fans_years": str(enjoyment.SETTER_YEARS),
        "rated": f"{sum(1 for p in puzzles if p.get('joy')):,}",
        "loved_top": f"{round(100 * (1 - enjoyment.CUTS[0]))}%",
        "liked_top": f"{round(100 * (1 - enjoyment.CUTS[1]))}%",
        "average_top": f"{round(100 * (1 - enjoyment.CUTS[2]))}%",
        "same_people": esc(stats.same_people_takeaway(enjoyment.SAME_PEOPLE, "cryptic", series_name)),
        "difficulty_chart": hbars(joy_rows([((s, word), c) for s, cs in thirds for word, c in zip(stats.THIRDS, cs)],
                                           lambda k: f"{paper_link(k[0])}: {k[1]}"),
                                  "How the easiest, middle and hardest third of each paper's rated puzzles split into "
                                  "loved, liked, average and mixed"),
        "difficulty_takeaway": esc(stats.difficulty_takeaway(thirds, series_name)),
        "ctc": f'<a href="{CTC_CHANNEL}">Cracking the Cryptic</a>',
        "min_trust": f"{round(100 * enjoyment.MIN_TRUST)}%",
        "setter_chart": hbars(joy_rows(top_setters, setter_link),
                              "How each setter's rated puzzles split into loved, liked, average and mixed"),
        "setter_takeaway": esc(stats.setter_takeaway(top_setters)),
        "marks_demo": marks,
        "nice_tight": f"{nice_clue.TIGHT:g}",
        "nice_example": nice_example(),
        "nice_named_takeaway": esc(stats.named_takeaway(split)),
        "nice_takeaway": esc(stats.nice_takeaway(stats.nice_counts(facts))),
        "pick_blogs": listed(list(solver_pick.BLOGS.values())),
        "pick_min": str(solver_pick.MIN_NAMES),
        "pick_counts": (f"solvers have picked {sum(map(len, picks.values())):,} clues in {len(picks):,} puzzles"
                        if picks else "no clue has been picked yet"),
        "pick_date": esc(m["date"]),
        "pick_checked": str(m["checked"]),
        "pick_right": str(m["right"]),
        "pick_right_pct": f"{round(100 * m['right'] / m['checked'])}%",
        "pick_same": f"{m['same_half']}%",
        "pick_chance": f"{m['chance']}%",
    }
    text = re.sub(r"\{\{(\w+)\}\}", lambda mo: fill.pop(mo.group(1)), text)
    if fill:
        raise SystemExit(f"{ENJOYMENT_TEMPLATE.name} never uses " + ", ".join("{{" + k + "}}" for k in fill))
    text = re.sub(r'<p class="takeaway"></p>\n?', "", text)

    title = "How enjoyment is rated"
    desc = ("Where the heart on a cryptic crossword, the Nice clue mark and the Solvers' pick mark come "
            "from: what solvers wrote, how each was checked, and what they cannot tell you.")
    canonical = f"{BASE}/enjoyment/"
    crumbs = [("Cryptic Teacher", "/"), (title, "")]
    page_ld = {"@context": "https://schema.org", "@type": "Article",
               "headline": title, "url": canonical, "description": desc,
               "isAccessibleForFree": True}
    body = [masthead(crumbs), '<main class="static-main tutorial-static">',
            f"<h1>{title}</h1>", text,
            f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>',
            "</main>"]
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join(body) + "\n" + FOOTER

# ------------------------------------------------------------- label pages

LABEL_CAP = 20   # puzzles a label or setter page lists per paper, newest first


def newest_first(ps):
    """Puzzles newest day first, then highest number: a puzzle's day is its date
    (or a book's year), whatever form the index holds it in."""
    return sorted(ps, key=lambda p: (series_meta.puzzle_day(p) or date.min, p.get("number") or 0), reverse=True)


def rated_row(p, kinds):
    """One row of a label or setter page: the puzzle's number, its date and the
    rating badges of `kinds` ("diff", "joy") it has, as plain spans because the
    whole row is the link (as hub_row's are)."""
    title = (series_meta.date_numbered()[p.get("series")] if number_day(p) else display_number(p))
    band = (p.get("difficulty") or {}).get("band")
    tags = (diff_badge(band, False) if "diff" in kinds and band else "") \
        + (joy_badge(p.get("joy"), False) if "joy" in kinds else "")
    return (f'<li><a href="{solve_url(p["id"])}"><span class="p-num">{esc(title)}</span>'
            f'<span class="p-meta">{esc(row_date(p))}</span><span class="p-tags">{tags}</span></a></li>')


def paper_sections(puzzles, kinds):
    """The puzzles under one heading per paper (busiest first, each heading
    linking the paper's page), newest first, LABEL_CAP to a paper, each row
    with the badges of `kinds`."""
    by = collections.defaultdict(list)
    for p in puzzles:
        by[p["series"]].append(p)
    body = []
    for series in sorted(by, key=lambda s: (-len(by[s]), s)):
        ps = newest_first(by[series])
        items = "".join(rated_row(p, kinds) for p in ps[:LABEL_CAP])
        more = f" (newest {LABEL_CAP} of {len(ps):,})" if len(ps) > LABEL_CAP else f" ({len(ps):,})"
        body.append(f'<h2><a href="{BASE}{series_path(series)}">{esc(series_name(series))}</a>{more}</h2>'
                    f'<ul class="s-index">{items}</ul>')
    return body


def label_page(kind, word, idx):
    """/difficulty/<band>/ or /enjoyment/<word>/: what the label means, in one
    line linking to the page that explains the rating, then its puzzles
    grouped by paper, newest first, LABEL_CAP to a paper, each with its date
    and its other badge."""
    word = word.lower()
    mine = [p for p in idx["puzzles"]
            if ((p.get("difficulty") or {}).get("band") or "").lower() == word] if kind == "diff" \
        else [p for p in idx["puzzles"] if p.get("joy") == word]
    if kind == "diff":
        means = f"puzzles our rating puts at {word}, compared with the other puzzles on this site"
        why = f'<a href="{BASE}/difficulty/">How difficulty is rated</a>'
    else:
        means = f"puzzles solvers enjoyed {enjoyment_stats.JOY_MEANING[word]} rated puzzles"
        why = f'<a href="{BASE}/enjoyment/">How enjoyment is rated</a>'
    body = paper_sections(mine, ("joy",) if kind == "diff" else ("diff",))
    title = f"{word.capitalize()} cryptic crosswords"
    desc = f"{len(mine):,} {means}."
    canonical = f"{BASE}/{LABEL_KINDS[kind]}/{word}/"
    crumbs = [("Cryptic Teacher", "/"), (LABEL_KINDS[kind].capitalize(), f"/{LABEL_KINDS[kind]}/"), (word, "")]
    page_ld = {"@context": "https://schema.org", "@type": "CollectionPage", "headline": title,
               "url": canonical, "description": desc, "isAccessibleForFree": True}
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join([masthead(crumbs), '<main class="static-main tutorial-static">',
                     f"<h1>{rating_badge(kind, word, False)} puzzles</h1>",
                     f"<p>{len(mine):,} {means}. {why}.</p>", *body,
                     f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>', "</main>"]) \
        + "\n" + FOOTER


def label_pages(idx):
    """Every label page, as (path, text)."""
    for kind, words in (("diff", [b.lower() for _, b in difficulty.BANDS]), ("joy", list(enjoyment.BANDS))):
        for word in words:
            yield ROOT / LABEL_KINDS[kind] / word / "index.html", label_page(kind, word, idx)

# ------------------------------------------------------------ setter pages

#: Rated puzzles a setter needs before "typical" difficulty or enjoyment is said.
SETTER_MIN_RATED = 3

#: {slug: (name, [puzzles])} of every setter with a page, set by the build before
#: any page is drawn; empty where nothing has set it, so a page drawn on its own
#: links no setter.
_SETTERS = {}


def setter_href(name):
    """The page for a setter's name as a puzzle holds it, or None where that setter has none."""
    s = setters.slug(name)
    return f"{BASE}/setters/{s}/" if s in _SETTERS and setters.is_name(name) else None


def setter_link(name):
    """A setter's name, linking to their page where they have one."""
    href = setter_href(name)
    return f'<a href="{href}">{esc(name)}</a>' if href else esc(name)


def typical(labels, order):
    """The middle label of `labels` on the scale `order` (best or easiest first), or
    None with fewer than SETTER_MIN_RATED of them."""
    ranked = sorted(order.index(w) for w in labels if w in order)
    return order[ranked[(len(ranked) - 1) // 2]] if len(ranked) >= SETTER_MIN_RATED else None


def setter_bars(ps):
    """The typical difficulty and enjoyment of a setter's puzzles as rating badges,
    each with the share bar of its labels: only for the ratings they have."""
    bands = [b.lower() for _, b in difficulty.BANDS]
    out = []
    for kind, word_of, order, name in (
            ("diff", lambda p: ((p.get("difficulty") or {}).get("band") or "").lower(), bands, "Difficulty"),
            ("joy", lambda p: p.get("joy"), list(enjoyment.BANDS), "Enjoyment")):
        got = collections.Counter(w for w in map(word_of, ps) if w in order)
        mid = typical(list(got.elements()), order)
        if mid is None:
            continue
        total = sum(got.values())
        bar = hbars([(esc(name), [(f"{kind}-{w}", got[w] / total) for w in order], f"{total:,} rated")],
                    f"How the {total:,} rated puzzles split by {name.lower()}")
        out.append(f"<p>Typical {name.lower()}: {rating_badge(kind, mid)}</p>{bar}")
    return out


def setter_page(slug, name, ps):
    """/setters/<slug>/: the setter's name, one line of what we hold, their typical
    difficulty and enjoyment, then their puzzles by paper, newest first."""
    papers = sorted({p["series"] for p in ps}, key=lambda s: (-sum(p["series"] == s for p in ps), s))
    years = sorted({y for y in map(series_meta.puzzle_year, ps) if y})
    span = "" if not years else f", {years[0]}" if years[0] == years[-1] else f", {years[0]}&ndash;{years[-1]}"
    line = f"{len(ps):,} puzzles in {listed([paper_link(s) for s in papers])}{span}."
    title = f"{name}: cryptic crossword setter"
    desc = f"{len(ps):,} cryptic crosswords set by {name}, in {', '.join(series_name(s) for s in papers)}."
    canonical = f"{BASE}/setters/{slug}/"
    crumbs = [("Cryptic Teacher", "/"), ("Setters", "/setters/"), (name, "")]
    page_ld = {"@context": "https://schema.org", "@type": "CollectionPage", "headline": title,
               "url": canonical, "description": desc, "isAccessibleForFree": True}
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join([masthead(crumbs), '<main class="static-main tutorial-static">',
                     f"<h1>{esc(name)}</h1>", f"<p>{line}</p>", *setter_bars(ps),
                     *paper_sections(ps, ("diff", "joy")),
                     f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>', "</main>"]) \
        + "\n" + FOOTER


def setters_index(found):
    """/setters/: every setter with a page, the most puzzles first."""
    rows = sorted(found.items(), key=lambda kv: (-len(kv[1][1]), kv[1][0].lower()))
    items = "".join(f'<li><a href="{BASE}/setters/{s}/">{esc(n)}</a> ({len(ps):,})</li>' for s, (n, ps) in rows)
    title = "Cryptic crossword setters"
    desc = (f"{len(rows):,} cryptic crossword setters with {setters.MIN_PUZZLES} or more puzzles on this "
            "site, each with how hard and how enjoyed their puzzles typically are.")
    canonical = f"{BASE}/setters/"
    crumbs = [("Cryptic Teacher", "/"), ("Setters", "")]
    page_ld = {"@context": "https://schema.org", "@type": "CollectionPage", "headline": title,
               "url": canonical, "description": desc, "isAccessibleForFree": True}
    return head(title, desc, canonical, ld(page_ld) + ld(breadcrumb_ld(crumbs))) \
        + "\n".join([masthead(crumbs), '<main class="static-main tutorial-static">',
                     f"<h1>{title}</h1>", f"<p>{desc}</p>", f'<ul class="s-setters">{items}</ul>',
                     f'<p class="s-cta"><a class="cta" href="{BASE}/">Pick a puzzle &rarr;</a></p>', "</main>"]) \
        + "\n" + FOOTER


def set_setters(idx):
    """Decide which setters have a page, before any page is drawn."""
    _SETTERS.clear()
    _SETTERS.update(setters.groups(idx["puzzles"]))


def setter_pages():
    """/setters/ and every setter's page, as (path, text)."""
    yield ROOT / "setters" / "index.html", setters_index(_SETTERS)
    for s, (name, ps) in sorted(_SETTERS.items()):
        yield ROOT / "setters" / s / "index.html", setter_page(s, name, ps)
