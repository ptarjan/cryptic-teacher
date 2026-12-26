"""List every case asked, by name (its failure message) and count, for the old self-tests or the new test files.
A case is one evaluation of an `if` whose body reports a failure."""
import ast, atexit, collections, json, re, subprocess, sys, types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SEEN = collections.Counter()


def __case(key, value):
    SEEN[key] += 1
    return value


def message(node):
    for s in node.body:
        if isinstance(s, ast.Expr) and isinstance(s.value, ast.Call):
            name, a = ast.unparse(s.value.func), s.value.args
            if a and (name in ("fail", "bad.append", "failures.append") or (name == "print" and "FAIL" in ast.unparse(a[0]))):
                return re.sub(r"\b(pp|sw|wu)\.", "", ast.unparse(a[0]))
    return None


class Count(ast.NodeTransformer):
    def visit_If(self, node):
        self.generic_visit(node)
        key = message(node)
        if key is not None:
            node.test = ast.Call(ast.Name("__case", ast.Load()), [ast.Constant(key), node.test], [])
        return node


def load(name, path, as_file):
    tree = ast.fix_missing_locations(Count().visit(ast.parse(path.read_text())))
    m = types.ModuleType(name)
    m.__file__, m.__case = str(as_file), __case
    sys.modules[name] = m
    exec(compile(tree, str(as_file), "exec"), m.__dict__)
    return m


def names_in(paths):
    return sorted(n.name for p in paths for n in ast.parse(p.read_text()).body
                  if isinstance(n, ast.FunctionDef) and (n.name.startswith("self_test") or n.name.endswith("_self_test")))


mode = sys.argv[1]
sys.path[:0] = [str(ROOT / "tests"), str(ROOT / "tools")]
NEW = sorted((ROOT / "tests").glob("test_planner_*.py")) + [ROOT / "tests/test_solutions_wanted.py", ROOT / "tests/test_weekly_usage.py"]
if mode == "one":
    out = Path(sys.argv[3])
    atexit.register(lambda: out.write_text(json.dumps(SEEN)))
    target = Path(sys.argv[2]).resolve()
    sys.argv = [str(target)]
    load("__main__", target, target)
elif mode == "old":
    olds = {n: load(n, ROOT / "_proof/before" / f"{n}.py", ROOT / "tools" / f"{n}.py")
            for n in ("weekly_usage", "prereset_plan", "solutions_wanted")}
    bad = olds["prereset_plan"].self_test()
    w = olds["weekly_usage"]
    bad += any([w.self_test(), w.reset_self_test(), w.fallback_self_test(), w.credentials_file_self_test(),
                w.retry_self_test(), w.sampler_self_test()])
    print("FUNCTIONS", *names_in((ROOT / "_proof/before").glob("*.py")), sep="\n")
    Path(sys.argv[2]).write_text(json.dumps(SEEN))
    sys.exit(bool(bad))
elif mode == "new":
    total, red = collections.Counter(), False
    for p in NEW:
        out = f"/tmp/cases-{p.stem}.json"
        red |= subprocess.run([sys.executable, __file__, "one", str(p), out], check=False).returncode != 0
        total.update(json.loads(Path(out).read_text()))
    print("FUNCTIONS", *names_in(NEW), sep="\n")
    Path(sys.argv[2]).write_text(json.dumps(total))
    sys.exit(red)
