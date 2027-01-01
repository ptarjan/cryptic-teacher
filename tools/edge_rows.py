"""A page that letters its rows at the grid's edge for the clues of the lights that fill them whole, and prints numbers in
the squares for its other clues (Listeners 2572, 3127). A light named so has the number its first square prints, or none:
its `number` is then ours, after the last printed, its entry `unnumbered`, and its `label` the name at the edge."""
import collections

import grid_lights


def numbering(rows, numbers):
    """{light_cells id: (number, whether it is ours)} of every light of the grid `rows`, whose squares print `numbers`
    ({(row, column): number}): the acrosses with no number first, then the downs, in reading order."""
    last, out = max(numbers.values()), {}
    for (n, way), cells in sorted(grid_lights.light_cells(rows).items(), key=lambda kv: (kv[0][1], kv[1][0])):
        ours = cells[0] not in numbers
        last += ours
        out[f"{n}-{way}"] = (last if ours else numbers[cells[0]], ours)
    return out


def names(rows, edges, numbers):
    """{(name, way): light_cells id} of the lights that fill whole a row or column the page names at its edge (`edges`, its
    `edgeLabels`); none of a name that
    two such lights of a way share, or that is a square's, and none without `numbers`."""
    from puzzle_integrity import line_named, square_named
    if not (rows and edges and numbers):
        return {}
    page, found = {"dimensions": {"cols": len(rows[0]), "rows": len(rows)}, "edgeLabels": edges}, collections.defaultdict(list)
    for (n, way), cells in grid_lights.light_cells(rows).items():
        light = {"direction": way, "length": len(cells), "position": {"x": cells[0][1], "y": cells[0][0]}}
        for name in line_named(page, light):
            found[name, way].append(f"{n}-{way}")
    return {k: ids[0] for k, ids in found.items() if len(ids) == 1 and not square_named(edges, k[0])}


def typed_ids(rows, edges, numbers):
    """{(name, way): `numbering`'s id} of names(); none where a square prints anything but a number."""
    found = names(rows, edges, numbers) if all(isinstance(n, int) for n in (numbers or {}).values()) else {}
    ids = numbering(rows, numbers) if found else {}
    return {k: f"{ids[old][0]}-{k[1]}" for k, old in found.items()}


def renumbered(puzzle, rows, numbers, label):
    """`puzzle`, built under the grid's own numbers, under the page's (`numbering`): the lists as it prints them, the
    acrosses by row, and `label` ({light_cells id: name}) on the lights it names."""
    ids = numbering(rows, numbers)
    new = {old: f"{n}-{old.split('-')[1]}" for old, (n, _) in ids.items()}
    for e in puzzle["entries"]:
        old = f"{e['number']}-{e['direction']}"
        if old in label:
            e["label"] = label[old]
        e["number"], ours = ids[old]
        if ours:
            e["unnumbered"] = True
        if "id" in e:
            e["id"] = new[old]
        if "group" in e:
            e["group"] = [new[k] for k in e["group"]]
    order = lambda e: (e["position"]["y"], e["position"]["x"]) if e["direction"] == "across" else (e["number"], 0)
    listed = [{"heading": way.title(), "lights": [f"{e['number']}-{way}" for e in
               sorted((e for e in puzzle["entries"] if e["direction"] == way), key=order)]} for way in ("across", "down")]
    printed = [[str(numbers.get((y, x), "")) for x in range(len(rows[0]))] for y in range(len(rows))]
    return {**puzzle, "squareLabels": printed, "clueGroups": listed}


def puzzle_of(fgl, laid, typed, carried, edges, named, fit):
    """(the unsolved puzzle, None) of such a page, or (None, why it is held). `laid`: the reading, its clues under
    `numbering`'s ids; `typed`, `carried`: the grid and the numbers of each reader, two at least and alike; `named`: {light:
    the name typed of it}; `fit`: why clues under the grid's own numbers do not fit it, or None."""
    rows, numbers = next(iter(typed.values()), None), next(iter(carried), None)
    if len(typed) < 2 or len(carried) != len(typed) or any(g != rows for g in typed.values()) or any(v != numbers for v in carried):
        return None, "held: clues named at the grid's edge want two readers who type the grid and its numbers alike"
    ids = numbering(rows, numbers)
    own = {f"{n}-{old.split('-')[1]}": old for old, (n, _) in ids.items()}
    if len(own) != len(ids):
        return None, "held: clues named at the grid's edge: two squares print one number"
    label = {old: name for (name, _), old in names(rows, edges, numbers).items()}
    if {own.get(k): name for k, name in named.items()} != label:
        return None, "held: the names typed are not those of the rows or columns the page names, one for one"
    if off := sorted(set(own) ^ set(laid["clues"])):
        return None, f"held: clues named at the grid's edge: a light with no clue, or a clue with no light: {off}"
    if bare := sorted(k for k, old in own.items() if ids[old][1] and old not in label):
        return None, f"held: lights the page neither numbers nor names: {bare}"
    clues = {own[k]: {**c, **({"group": [own.get(g, g) for g in c["group"]]} if c.get("group") else {})}
             for k, c in laid["clues"].items()}
    if why := fit(rows, {k: (c["text"], c.get("enumeration")) for k, c in clues.items()}):
        return None, f"held: the typed grid: {why}"
    return renumbered(fgl.build({**laid, "clues": clues}, rows), rows, numbers, label), None
