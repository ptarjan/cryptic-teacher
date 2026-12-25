"""No tool module gives a name used by its functions a second value further down: the functions above it then read the
new one (gale_jumbo_read's _WORDS, a pattern, became a string on 12-25 and every page with two clue lists crashed)."""
import ast, sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
#: Reused names that stood when this check was written: never add one, give the new value its own name.
KNOWN = {("build_seo_pages.py", "INDICATOR_TYPES"), ("file_archive_org_puzzles.py", "CLUE_OPENING")}


def reused(source):
    """The upper-case names a module assigns twice at its top level, the second value not made from the first."""
    seen, out = set(), []
    for node in ast.parse(source).body:
        if not isinstance(node, ast.Assign):
            continue
        read = {n.id for n in ast.walk(node.value) if isinstance(n, ast.Name)}
        for t in node.targets:
            if isinstance(t, ast.Name) and t.id.upper() == t.id and t.id.strip("_"):
                if t.id in seen and t.id not in read:
                    out.append(t.id)
                seen.add(t.id)
    return out


assert reused("_W = 1\n_W = 'a'\n") == ["_W"] and not reused("_W = 1\n_W = _W + 1\n")
bad = [(p.name, n) for p in sorted(TOOLS.glob("*.py")) for n in reused(p.read_text()) if (p.name, n) not in KNOWN]
print("reused names:", bad or "none")
sys.exit(bool(bad))
