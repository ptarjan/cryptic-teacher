#!/usr/bin/env python3
"""No tool calls a module function by a name its own body assigns later: the call reads the unset local and the read crashes
(UnboundLocalError; `spaced` and, 12-17, `counted` in _read_window_routed, every four-column 1930s Times page)."""
import ast
import dis
import pathlib
import types

TOOLS = pathlib.Path(__file__).resolve().parent.parent / "tools"


def codes(code):
    yield code
    for const in code.co_consts:
        if isinstance(const, types.CodeType):
            yield from codes(const)


def hidden(source, name="<source>"):
    """[(function, name, line)] of each call to a name that is a function of the module and, where called, a local maybe unset."""
    tree = ast.parse(source)
    defs = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    # A stage split off a module (fa_*.py) is imported back name by name: `spaced` and `counted` are such names now.
    defs |= {a.asname or a.name for n in tree.body if isinstance(n, ast.ImportFrom) and (n.module or "").startswith("fa_")
             for a in n.names}
    # Only code with a local of such a name can load one: the rest, nearly all of it, is not read.
    local = [code for code in codes(compile(tree, name, "exec"))
             if not defs.isdisjoint(code.co_varnames + code.co_cellvars + code.co_freevars)]
    called = {(n.func.lineno, n.func.col_offset) for n in ast.walk(tree)
              if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in defs} if local else ()
    return [(code.co_name, i.argval, i.positions.lineno) for code in local
            for i in dis.get_instructions(code)
            if i.opname == "LOAD_FAST_CHECK" and i.argval in defs and (i.positions.lineno, i.positions.col_offset) in called]


def test_the_rule_sees_a_hidden_function():
    bad = "def f(x):\n    return x\ndef g(a):\n    if a:\n        return f(a)\n    f = 1\n    return f\n"
    assert hidden(bad) == [("g", "f", 5)]
    assert not hidden(bad.replace("f = 1\n    return f", "h = 1\n    return h"))
    assert hidden(bad.replace("def f(x):\n    return x\n", "from fa_page import f\n")) == [("g", "f", 4)]


def test_no_tool_hides_a_function_it_calls():
    found = [(p.name, *h) for p in sorted(TOOLS.glob("*.py")) for h in hidden(p.read_text(encoding="utf-8"), p.name)]
    assert not found, found


if __name__ == "__main__":
    test_the_rule_sees_a_hidden_function()
    test_no_tool_hides_a_function_it_calls()
    print("ok")
