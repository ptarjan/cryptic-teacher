"""The rule of tests/test_layers.py, which tools/push_checks.py asks of a push too: every tools/*.py has a layer in TABLE and
imports only the layers that one may."""
import ast

TABLE = "tools/data/layers.json"


def imported(text):
    """The top-level names `text` imports, wherever in it."""
    out = set()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            out.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            out.add(node.module.split(".")[0])
    return out


def problems(table, sources):
    """What is wrong with `sources` ({module: text}) under `table`, a line each."""
    layers, out, layer_of = table["layers"], [], {}
    for layer, row in layers.items():
        for m in row["modules"]:
            if m in layer_of:
                out.append(f"{m} is in two layers, {layer_of[m]} and {layer}: keep one in {TABLE}")
            layer_of[m] = layer
    for m in sorted(set(sources) - set(layer_of)):
        out.append(f'tools/{m}.py has no layer: add "{m}" to the "modules" of one of {", ".join(layers)} '
                   f"in {TABLE} (docs/LAYOUT.md says what each holds)")
    wrong = set()
    for m, text in sources.items():
        if m not in layer_of:
            continue
        may = {layer_of[m], *layers[layer_of[m]]["may_import"]}
        wrong.update(f"{m}>{other}" for other in imported(text)
                     if other != m and other in sources and other in layer_of and layer_of[other] not in may)
    listed = set(table["exceptions"])
    for pair in sorted(wrong - listed):
        a, b = pair.split(">")
        out.append(f"tools/{a}.py ({layer_of[a]}) imports {b} ({layer_of[b]}), against the direction: {layer_of[a]} "
                   f"imports only {', '.join([layer_of[a], *layers[layer_of[a]]['may_import']])}. Move the code to "
                   "the layer that needs it; the exceptions list only shrinks")
    for pair in sorted(listed - wrong):
        a, b = pair.split(">")
        if a in sources and b in sources:
            out.append(f'the exception "{pair}" no longer happens: delete it from {TABLE} and lower CEILING in '
                       "tests/test_layers.py")
    return out
