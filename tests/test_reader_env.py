"""reader_env.enter() restarts a tool on the readers' Python once, and only where the machine has one; and every
command in tools/ that can reach a read on the desktop calls it."""
import ast
import sys
import tempfile
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
sys.path.insert(0, str(TOOLS))
import reader_env

with tempfile.TemporaryDirectory() as home:
    ran = []

    def note(*args):
        ran.append(args)

    reader_env.enter(home, "/usr", note)
    assert not ran, "a machine without the venv keeps its Python"
    venv = Path(home) / ".local/ocr-venv"
    (venv / "bin").mkdir(parents=True)
    python = venv / "bin/python3"
    python.write_text("#!/bin/sh\n")
    python.chmod(0o755)
    reader_env.enter(home, "/usr", note)
    assert len(ran) == 1, ran
    exe, argv, env = ran[0]
    assert exe == str(python) and argv == [str(python), *sys.orig_argv[1:]], ran
    assert env["PATH"].split(":")[0] == str(venv / "bin"), env["PATH"]
    reader_env.enter(home, str(venv), note)
    assert len(ran) == 1, "already on it: not started again"

#: The calls of tools/ocr_remote.py that open a session with the desktop, which takes only its own readers' versions.
READS = {"call", "connect", "edition", "reconstruct", "scan", "session", "there", "words"}
#: Commands the walk finds that never read on the desktop: {module: why}.
EXEMPT = {"laptop_ocr": "it reads on the machine it runs on, OCR_REMOTE dropped (env()); what it names as scan() only "
                        "replaces ocr_remote's with answers it was given"}


def is_main(node):
    return isinstance(node, ast.If) and "__name__" in ast.unparse(node.test) and "__main__" in ast.unparse(node.test)


def commands_reading(trees):
    """The modules of `trees` ({name: ast}) whose __main__ block reaches one of READS, followed name by name through
    the functions, classes and tables it uses, in its own module and those it imports."""
    defs, alias, frm = {}, {}, {}
    for m, tree in trees.items():
        nodes = list(tree.body)
        for node in nodes:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defs.setdefault((m, node.name), []).append(node)
            elif isinstance(node, (ast.Assign, ast.AnnAssign)):
                for target in node.targets if isinstance(node, ast.Assign) else [node.target]:
                    if isinstance(target, ast.Name):
                        defs.setdefault((m, target.id), []).append(node)
            elif isinstance(node, ast.Try) or (isinstance(node, ast.If) and not is_main(node)):
                nodes += [*node.body, *node.orelse]  # walked by this same loop
        alias[m], frm[m] = {}, {}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                alias[m].update({a.asname or a.name: a.name for a in node.names if a.name in trees})
            elif isinstance(node, ast.ImportFrom) and node.module in trees:
                frm[m].update({a.asname or a.name: (node.module, a.name) for a in node.names})

    edges = {}

    def used(m, node):
        """(whether `node` of module `m` calls one of READS, the definitions it names)."""
        if (m, node) not in edges:
            reads, out = False, set()
            for n in ast.walk(node):
                if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name):
                    there = alias[m].get(n.value.id)
                    if there == "ocr_remote":
                        reads = reads or n.attr in READS
                    else:
                        out.add((there, n.attr))
                elif isinstance(n, ast.Name):
                    out.add((m, n.id) if (m, n.id) in defs else frm[m].get(n.id))
            edges[m, node] = reads, out & defs.keys()
        return edges[m, node]

    found = set()
    for m, tree in trees.items():
        todo, seen = [(m, node) for node in tree.body if is_main(node)], set()
        while todo and m not in found:
            reads, out = used(*todo.pop())
            if reads:
                found.add(m)
            for key in out - seen:
                seen.add(key)
                todo += [(key[0], node) for node in defs[key]] if key[0] != "ocr_remote" else []
    return found


def enters(tree):
    return any("reader_env.enter()" in ast.unparse(node) for node in tree.body if is_main(node))


def parsed(sources):
    return {name: ast.parse(text) for name, text in sources.items()}


new = {"ocr_remote": "", "reading": "import ocr_remote\ndef main():\n    ocr_remote.call('x', 'y')\n",
       "new_tool": "import reading\nif __name__ == '__main__':\n    reading.main()\n",
       "no_read": "import ocr_remote\nif __name__ == '__main__':\n    ocr_remote.hosts()\n"}
assert commands_reading(parsed(new)) == {"new_tool"}
assert not enters(parsed(new)["new_tool"])

trees = parsed({p.stem: p.read_text(encoding="utf-8") for p in TOOLS.glob("*.py")})
reading = commands_reading(trees)
assert {"gale_fetch", "gale_listener", "file_gale_listener", "file_typed_pages"} <= reading, sorted(reading)
missing = sorted(m for m in reading - EXEMPT.keys() if not enters(trees[m]))
assert not missing, ("these can reach a read on the desktop; call reader_env.enter() first under their "
                     f"__main__: {missing}")
print("ok")
