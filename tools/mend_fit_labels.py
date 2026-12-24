"""Drop the relation label ("A plain synonym:", "Example:") a clue's definitionFit opens with: noise for the
solver, and the prompt no longer asks for it (validate_definition.DEFINITION_FIT_HOW).

The fix is validate_definition.drop_fit_label: the label goes only where what remains still passes
check_definition_fit with no error, so it queues no puzzle for a redo and the validator gains no refusal.

Registered in tools/repairs.py MENDERS as fit_labels: annotate_check runs fresh(), `python3 tools/repairs.py
fit_labels` stored()."""
import validate_definition as V
from groups import entry_id


def stored(puzzle, path):
    """([mended], [left, with why]) over the puzzle's stored annotations."""
    done, left = [], []
    for e in puzzle.get("entries") or []:
        a = e.get("annotation")
        exp = a.get("explanation") if isinstance(a, dict) else None
        if V.fit_label_dropped(exp.get("definitionFit") if isinstance(exp, dict) else None) is None:
            continue
        if V.drop_fit_label(f"{puzzle.get('id')}#{e.get('number')}", {**a, "answer": e.get("solution")}):
            done.append(entry_id(e))
        else:
            left.append(f"{entry_id(e)} the rest fails check_definition_fit")
    return done, left


def fresh(a, entry, entries, puzzle):
    """The same for a clue of an _ann file, the sentence read as the checks read it."""
    from mend_common import seen_as
    if not (isinstance(a, dict) and entry is not None):
        return False
    holder = a if isinstance(a.get("definitionFit"), str) else (a.get("explanation") or {})
    if not (isinstance(holder, dict) and V.fit_label_dropped(holder.get("definitionFit"))):
        return False
    try:
        seen = seen_as(a, entry, entries)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False
    if not V.drop_fit_label(entry_id(entry), seen):
        return False
    holder["definitionFit"] = seen["explanation"]["definitionFit"]
    return True
