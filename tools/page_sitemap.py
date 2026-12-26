"""The sitemap index and its parts.

Part of tools/build_seo_pages.py, which imports every name here.
"""

from datetime import timedelta

import difficulty  # the weights, bands and constants /difficulty/ quotes
import enjoyment  # the words /enjoyment/ explains
import series as series_meta  # what each series IS; see tools/series.py
from page_html import BASE, ROOT, site_url
from page_rows import datestr
from page_badges import LABEL_KINDS
from page_lists import listing_path, listings, series_path
from page_ratings import _SETTERS


# -------------------------------------------------------------------- sitemap

RECENT_DAYS = 60       # puzzle pages in the small, fast-changing sitemap
SITEMAP_MAX = 40000    # URLs per file; the protocol's limit is 50,000


def sitemap_urls(idx, pages=()):
    """(recent, archive): lists of (loc, changefreq, priority, lastmod).

    Recent is everything that changes daily (the site's own pages, the series
    landing pages and year listings) and the puzzles of the last RECENT_DAYS
    before the newest one; archive is every older puzzle. A small file Google
    re-reads often is what gets a new puzzle crawled the day it lands.
    """
    recent = [(f"{BASE}/", "daily", "1.0", None),
              (f"{BASE}/puzzles/", "daily", "0.9", None),
              (f"{BASE}/learn/", "monthly", "0.8", None),
              (f"{BASE}/abbreviations/", "weekly", "0.8", None),
              (f"{BASE}/indicators/", "weekly", "0.8", None),
              (f"{BASE}/difficulty/", "weekly", "0.6", None),
              (f"{BASE}/enjoyment/", "weekly", "0.6", None),
              *[(f"{BASE}/{LABEL_KINDS[k]}/{w}/", "weekly", "0.5", None)
                for k, ws in (("diff", [b.lower() for _, b in difficulty.BANDS]), ("joy", enjoyment.BANDS)) for w in ws],
              (f"{BASE}/setters/", "weekly", "0.6", None),
              *[(f"{BASE}/setters/{s}/", "weekly", "0.4", None) for s in sorted(_SETTERS)],
              (f"{BASE}/showcase/", "weekly", "0.7", None),
              (f"{BASE}/progress/", "daily", "0.5", None)]
    recent += [(u, "weekly", "0.6", None) for u in pages]
    for s, years in listings(idx).items():
        newest = next(iter(years.values()))[0]
        recent.append((site_url(series_path(s)), "daily", "0.9",
                       datestr(newest, "%Y-%m-%d") or None))
        for y, ps_y in years.items():
            recent.append((site_url(listing_path(s, y)), "weekly", "0.6",
                           datestr(ps_y[0], "%Y-%m-%d") or None))
    solved = [p for p in idx["puzzles"] if p.get("hasSolutions")]
    days = [d for p in solved if "year" not in p and (d := series_meta.puzzle_day(p))]
    since = max(days) - timedelta(days=RECENT_DAYS) if days else None
    archive = []
    for p in solved:
        day = None if "year" in p else series_meta.puzzle_day(p)
        url = (f"{BASE}/puzzles/{p['id']}/", "monthly", "0.7", datestr(p, "%Y-%m-%d") or None)
        (recent if day and since and day >= since else archive).append(url)
    return recent, archive


def urlset(urls):
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for loc, freq, prio, lastmod in urls:
        out.append("  <url>")
        out.append(f"    <loc>{loc}</loc>")
        if lastmod:
            out.append(f"    <lastmod>{lastmod}</lastmod>")
        out.append(f"    <changefreq>{freq}</changefreq>")
        out.append(f"    <priority>{prio}</priority>")
        out.append("  </url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def sitemaps(idx, pages=()):
    """[(path, text)]: /sitemap.xml as a sitemap index (the URL Search Console
    holds), sitemap-recent.xml, and the archive in SITEMAP_MAX-URL parts.
    `pages` are generated pages' URLs that only the build knows of."""
    recent, archive = sitemap_urls(idx, pages)
    parts = [("sitemap-recent.xml", recent)] + [
        (f"sitemap-archive-{i // SITEMAP_MAX + 1}.xml", archive[i:i + SITEMAP_MAX])
        for i in range(0, len(archive), SITEMAP_MAX)]
    index = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for name, urls in parts:
        index.append("  <sitemap>")
        index.append(f"    <loc>{BASE}/{name}</loc>")
        if (last := max((u[3] for u in urls if u[3]), default=None)):
            index.append(f"    <lastmod>{last}</lastmod>")
        index.append("  </sitemap>")
    index.append("</sitemapindex>")
    return ([(ROOT / "sitemap.xml", "\n".join(index) + "\n")]
            + [(ROOT / name, urlset(urls)) for name, urls in parts])
