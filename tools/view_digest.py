"""A digest of each puzzle's view, so a row that reads the view is keyed on what the view says.

    digests(paths)   # {path: 20 hex digits}: sha1 of fetch_puzzle.read_puzzle_view(path), canonical JSON

The index, difficulty and card rows (row_cache.VIEWED) read each puzzle through
annotation.view_puzzle, which reaches the whole hint evaluator (wordplay.py, ~100
definitions) and most of annotation.py. Keyed on that code, every edit to a hint rule
made all ~100k rows of the three maps again (~6 ms a row, ~3 of it the view), though
most edits change the view of a few puzzles or none.

Here the view is made once a puzzle, by a map of its own (row_cache.cached_map, keyed on the
code view_puzzle reaches and the file's content), and only its digest is kept. The three
maps leave view_puzzle's code out of their key (row_cache.opaque_for) and carry the digest
in their deps instead: a row is made again when its puzzle's digest moved, and not otherwise.
Code a row reaches by any other route stays in its key.

The digest is of the whole view, every key, so it covers whatever a row reads from it. The
JSON is dumped with sorted keys: a dict's insertion order and the hash seed do not move it
(tests/test_view_digest.py runs it under two seeds).
"""
import hashlib
import json

import fetch_puzzle
import puzzle_paths
import row_cache
import style_profile


def digest_of(view):
    """The digest of a viewed puzzle."""
    text = json.dumps(view, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:20]


def digest_row(path):
    return digest_of(fetch_puzzle.read_puzzle_view(path))


def digest_deps(path, row):
    """The style bands that can match the puzzle: no part of the digest's code key (row_cache.STYLE),
    so an edit to a band makes again only the digests of the series it names."""
    return style_profile.series_hash(path.stem)


def digests(paths, listed=None, max_miss=None):
    """{path: digest of its view}, rows reused for a file and view code unchanged.
    More than `max_miss` to make raises row_cache.TooManyMisses, making none."""
    paths = list(paths)

    def read():
        return dict(zip(paths, row_cache.cached_map("view_digest", digest_row, paths, deps=digest_deps, listed=listed,
                                                     max_miss=max_miss)))
    # Two of a reindex's maps ask for the whole corpus: the second reads the first's answer.
    return puzzle_paths.snapshot(("view digests", tuple(paths)), read)
