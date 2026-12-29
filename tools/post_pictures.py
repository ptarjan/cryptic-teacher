#!/usr/bin/env python3
"""The grid a fifteensquared post pictures.

Many bloggers add a picture of the completed grid. Its blocks are read by
pixels (nation_images.blocks), and the reading counts only when the post's own
answers fill it: a light for every clue, no light over, every crossing agreed.
A photograph, a cartoon or a misread cell therefore gives no grid, never a
wrong one. A grid so confirmed is the paper's, so it stands in place of the
search, which rebuilds only symmetric grids and spends its budget on a jumbo.
"""
import io
import re
import urllib.error

import downloads
import http_fetch
import nation_images
import reconstruct_grid as rg
import times_grids as tg

#: Only the blog's own uploads are fetched, whatever else a post links.
UPLOAD = re.compile(r"https?://(?:www\.)?fifteensquared\.net(/wp-content/uploads/\d{4}/\d{2}/"
                    r"[\w.%()+~-]+?\.(?:png|jpe?g|gif|webp))(?![\w.])", re.IGNORECASE)
#: WordPress's smaller copies of one upload: "IMG_0642-300x300.jpeg".
RESIZED = re.compile(r"-\d+x\d+(?=\.\w+$)")
#: The pictures looked at in one post, and the most pixels read in one.
MOST_PICTURES = 4
MOST_PIXELS = 16_000_000


def urls(rendered):
    """The post's uploaded pictures, each once at its full size, in order."""
    full = ["https://fifteensquared.net" + RESIZED.sub("", m.group(1)) for m in UPLOAD.finditer(rendered)]
    return list(dict.fromkeys(full))


def fetch(url):
    """The picture's bytes, or None when the blog no longer has it. A blog that
    does not answer is a deferral, so the post stays due."""
    try:
        return http_fetch.polite_bytes(url)
    except urllib.error.HTTPError as e:
        if e.code in http_fetch.RETRY_STATUSES:
            raise downloads.SourceUnavailable(f"{url} -> HTTP {e.code} after every retry") from e
        return None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        raise downloads.SourceUnavailable(f"{url} unreachable after every retry ({e})") from e


def blocks(data, n):
    """The picture as `n` rows of "." and "#", or None when it holds no grid."""
    from PIL import Image
    try:
        w, h = Image.open(io.BytesIO(data)).size
        return nation_images.blocks(data, n) if w * h <= MOST_PIXELS else None
    except (OSError, ValueError, Image.DecompressionBombError):
        return None


def filled(rec, grid):
    """rec with its answers in `grid`'s lights (linked answers shared out), or
    None unless they fill every light, name no other and agree at each crossing."""
    lights = rg.light_cells(grid)
    whole = tg.split_by(rec, grid)
    whole = tg.numbered_by(tg.headed_by(whole, grid), grid)
    named = [(e["number"], e["direction"]) for e in whole["entries"]]
    if whole.get("unsplit") and len(whole["entries"]) == len(rec["entries"]):
        return None
    if len(set(named)) != len(named) or set(named) != set(lights):
        return None
    if any(not e["answer"] and tg.length(e) not in (None, len(lights[k])) for e, k in zip(whole["entries"], named)):
        return None
    return whole if tg.answers_fit(grid, whole) else None


def solve(rec, max_nodes=tg.DEFAULT_MAX_NODES, get=fetch):
    """times_grids.solve, but the grid the post pictures first. rec is marked
    `pictured`, its picture's address, when that is the one taken."""
    for url in rec.get("pictures", ())[:MOST_PICTURES]:
        data = get(url)
        grid = data and blocks(data, tg.size(rec))
        whole = grid and filled(rec, grid)
        if whole:
            rec["entries"], rec["pictured"] = whole["entries"], url
            return [list(grid)], "unique, the grid the post pictures"
    return tg.solve(rec, max_nodes=max_nodes)
