"""The page builder's source, for the tests that read it: tools/build_seo_pages.py and every
tools/page_*.py it imports its names from. Those import lines are the list, so it cannot fall behind.

Mirror: tools/builder_src.js.
"""
import re
from pathlib import Path


def files(root):
    main = Path(root) / "tools" / "build_seo_pages.py"
    parts = re.findall(r"^from (page_\w+) import", main.read_text(encoding="utf-8"), re.M)
    return [main, *(main.with_name(f"{p}.py") for p in parts)]


def read(root):
    return "".join(f.read_text(encoding="utf-8") for f in files(root))
