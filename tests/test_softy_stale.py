"""fa.softy_stale: a kept solution reading with an answer in consonant + y that wordnet() no longer inflects (OLIGOPOLYS,
LADYS) is read again once (no "softy" mark); a right -ys (TOYS, KENNEDYS) and a marked reading stand. Pure on words."""
import _path  # puts tools/ on sys.path

import file_archive_org_puzzles as fa

fa.trove_solution_ocr.corpus_words = lambda: frozenset()  # no corpus answer vouches for a test's word
fails = 0


def same(label, want, got):
    global fails
    if want != got:
        fails += 1
        print(f"FAIL {label}: want {want!r}, got {got!r}")


def kept(*words, mark=False):
    return {"answers": {f"{i + 1}-across": w for i, w in enumerate(words)}, **({"softy": True} if mark else {})}


same("OLIGOPOLYS is read again", True, fa.softy_stale(kept("SMALL", "OLIGOPOLYS")))
same("LADYS is read again", True, fa.softy_stale(kept("LADYS")))
same("STUDYED is read again", True, fa.softy_stale(kept("STUDYED")))
same("the plural -ies stands", False, fa.softy_stale(kept("OLIGOPOLIES", "LADIES")))
same("a vowel + y plural stands", False, fa.softy_stale(kept("TOYS", "BOYS", "PLAYED")))
same("a name's plural with no -ies stands", False, fa.softy_stale(kept("KENNEDYS")))
same("a reading already read by the rule stands", False, fa.softy_stale(kept("OLIGOPOLYS", mark=True)))
same("a reading with no answers stands", False, fa.softy_stale({}))

if fails:
    raise SystemExit(1)
print("ok")
