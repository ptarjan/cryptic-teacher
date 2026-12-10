"""fetch_failed.json: {puzzle number: {"cause", "how"}} of the FT PDFs not fetched.

ft_pdf_puzzles.fetch writes it and coverage reads it. On the media disk's CIFS
share a rewrite that is shorter than the file before it can leave the old
length's tail as NUL bytes, which json refuses: load() drops them, and save()
writes the file whole or not at all (a temp file, then a rename over it), so a
reader never sees a half-written one and the tail is never left behind.
"""
import json

import downloads
import json_merge

PATH = downloads.FT_PDF / "fetch_failed.json"


def load(path=None):
    """The failures as {str(number): {"cause", "how"}}; {} when there is no file.
    NUL bytes after the JSON (a rewrite's stale tail) are ignored; any other
    damage raises ValueError rather than reading as no failures."""
    path = path or PATH
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return {}
    text = text.rstrip("\x00 \t\r\n")
    return json.loads(text) if text else {}


def save(failed, path=None):
    json_merge.write_atomic(path or PATH, json.dumps(failed, indent=0))
