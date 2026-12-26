"""A finished page to disk: relative links, optional end tags, the checks on every page, the write.

Part of tools/build_seo_pages.py, which imports every name here.
"""

import re

from page_html import BASE, ROOT


def write_output(p, text, check):
    """Check one generated file and write it if it changed; whether it did."""
    assert_no_root_relative(p, text)
    assert_no_answer_links(p, text)
    if p.exists() and p.read_text(encoding="utf-8") == text:
        return False
    if not check:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    return True


# The site root as seen from /puzzles/<id>/, the directory every puzzle page and
# redirect lives in.
PUZZLE_ROOT = "../../"

#: A </p> or </li> that HTML lets a page leave out, because what follows ends
#: the element anyway: the browser builds the same page without it.
OPTIONAL_END = re.compile(r"</p>(?=<(?:p>|p |ul>|details>|/details>|/article>))|</li>(?=<li>|</ul>)")


def omit_end_tags(page):
    """page without the end tags HTML makes optional: ~3% of the puzzle pages'
    bytes. Done to the finished text, so everything that builds or tests a page
    sees whole elements."""
    return OPTIONAL_END.sub("", page)


def relative_links(page, root):
    """page with every href and src to this site made relative to root, bar
    rel=canonical.

    BASE is thirty bytes, and a puzzle page links home a dozen times; across the
    puzzle pages that would be tens of megabytes of one repeated string. The
    canonical keeps it, as do og:url, og:image and the JSON-LD, which are
    content= and JSON rather than href/src: all of them are read by machines
    that want an absolute URL.
    """
    # str.split rather than one regex: the pattern has no literal prefix for the
    # engine to skip ahead by, so it tried every position of a 100 KB page.
    needle, bare = f'="{BASE}/', f'="{root}'
    parts = page.split(needle)
    out = [parts[0]]
    for before, part in zip(parts, parts[1:]):
        for name in ("href", "src"):
            if before.endswith(name):
                head = before[:-len(name)]
                if (not head or not (head[-1].isalnum() or head[-1] == "_")) \
                        and not head.endswith('rel="canonical" '):
                    out.append(bare)
                    break
        else:
            out.append(needle)
        out.append(part)
    return "".join(out)


def assert_no_root_relative(path, text):
    """No generated link may start at /.

    Relative hrefs are what let the generated pages be opened straight off
    disk, and what make a move to another host or path a one-line change to
    BASE instead of a rewrite.

    Nothing in a browser catches a wrong link — the page renders fine and only a
    crawler notices — so it is checked here, where every generated href passes
    through. Links are absolute (BASE + path) or relative to the page.
    """
    if path.suffix != ".html":
        return
    bad = [m.group(1) for m in re.finditer(r'(?:href|src)="(/[^/][^"]*)"', text)]
    if bad:
        raise SystemExit(f"root-relative links in {path.relative_to(ROOT)} (the site lives "
                         f"at {BASE}/, so these 404):\n  " + "\n  ".join(bad[:20]))


# The pages a reader browses for puzzles to try. Their puzzle links open the
# app (solve_url); the answer pages are for search engines.
READER_PAGES = ("learn", "abbreviations", "indicators", "difficulty", "enjoyment", "showcase")
ANSWER_LINK = re.compile(r'href="[^"]*\bpuzzles/(?!series/)[^/"?#]+/[^"]*"')
# A puzzle row in a list (hub_row). The chooser legacy_redirects() writes for an old
# /puzzles/<number>/ is not one: it was an answer page's URL, and its links
# are where that page went.
ROW_LIST = re.compile(r'<ul class="s-index">(.*?)</ul>', re.S)
ROW_LINK = re.compile(r'<li><a href="([^"]*)"')


def assert_no_answer_links(path, text):
    """No reader page links a puzzle's answer page, and every list row's own
    link, the one a reader clicks, opens the app: an archive row may add a
    small "answers" link beside it, and nothing more."""
    if path.suffix != ".html":
        return
    reader = (path.parent in (ROOT / "showcase", ROOT / "setters")
              or path.parent.parent in (ROOT / "showcase", ROOT / "setters", ROOT / "difficulty", ROOT / "enjoyment"))
    bad = [h for rows in ROW_LIST.findall(text) for h in ROW_LINK.findall(rows)
           if reader and "?p=" not in h or not reader and "?p=" in h]
    if path.name == "index.html" and (
            path.parent.name in READER_PAGES and path.parent.parent == ROOT
            or reader):
        bad += ANSWER_LINK.findall(text)
    if bad:
        raise SystemExit(f"{path.relative_to(ROOT)} links puzzles to their answer pages; "
                         "a reader's puzzle link opens the app (solve_url):\n  "
                         + "\n  ".join(bad[:20]))
