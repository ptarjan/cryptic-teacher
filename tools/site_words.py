"""The words the app and the pages both say, from the data files the puzzle index carries to the app
(fetch_puzzle.write_index): site_words.json (`words`) and series_blurbs.json (`series`)."""
import functools
import json
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


def ladder():
    """[(step key, button label), ...] in ladder order: the file's key order is the order."""
    return list(json.loads((DATA / "site_words.json").read_text(encoding="utf-8"))["steps"].items())


def tips():
    """{key: the sentence a tooltip of the app shows}."""
    return json.loads((DATA / "site_words.json").read_text(encoding="utf-8"))["tips"]


@functools.cache
def series_blurbs():
    """{series: the sentence the app and the pages say about it}."""
    return json.loads((DATA / "series_blurbs.json").read_text(encoding="utf-8"))
