#!/usr/bin/env python3
# fetch_globeandmail.convert() takes the puzzle's number from a title with or
# without the syndication notice, and refuses any title it does not know.
import _path  # noqa: F401  puts tools/ on sys.path

import fetch_globeandmail as g

NOTICE = "(©News Licensing/Times Media Limited)"


def convert(title, author="Hurley"):
    return g.convert({"title": title, "author": author, "box": [], "placedWords": [], "w": 13, "h": 13}, "20261223")


for title in ("No 3451", "No. 3,451", f"No 3451 {NOTICE}", "No 3451 / ©News Licensing/Times Media Limited"):
    assert convert(title)["number"] == 3451, title
for author in (f"Hurley {NOTICE}", "Hurley / ©News Licensing/Times Media Limited"):
    assert convert("No 3451", author)["setter"] == "Hurley", author
for title in ("Christmas Special", "Christmas Special 2026", "No 3451 (replacement)", NOTICE):
    try:
        convert(title)
    except ValueError:
        continue
    raise AssertionError(f"{title!r} was accepted")
print("ok")
