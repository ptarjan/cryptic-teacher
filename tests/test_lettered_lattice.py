"""LETTERED_LATTICE: lettered_fit stands the lights of a grid read under SOLUTION_BLOCKS only where they fit as a grid's do
(plain script, no pytest)."""
import _path
import file_archive_org_puzzles as fa

assert _path.__file__
grid = ("...", "#.#", "...")  # 1 across (0,0-2), 2 down (0,1)-(2,1), 3 across (2,0-2)
read = {(1, "across"): "CAT", (2, "down"): "ATE", (3, "across"): "SEA"}
assert fa.lettered_fit(read, grid, {}) == read
# a crossing that disagrees (3 across's middle letter is 2 down's last), a word twice, a light of the wrong length, too few lights
assert fa.lettered_fit({**read, (3, "across"): "SIT"}, grid, {}) is None
assert fa.lettered_fit({(1, "across"): "CAT", (3, "across"): "CAT"}, grid, {}) is None
assert fa.lettered_fit({**read, (2, "down"): "AT"}, grid, {}) is None
assert fa.lettered_fit({}, grid, {}) is None
# solved()'s kept reading refused for its blocks and not yet read with this rule is stale; a marked one is not
refused = {"stats": {"refused": fa.BLOCKS_REFUSED}}
assert fa.fitted_stale(refused) and not fa.fitted_stale({**refused, "fitted": True}) and not fa.fitted_stale({"stats": {}})
# a reading that stands by lettered_fit is refused against any filed answer it reads otherwise (a slip of two letters is no clash)
held = [{"number": 1, "direction": "across", "solution": "CATS"}]
assert fa.lettered_clash({"lettered": True}, held, {"1-across": "DOGS"})
assert fa.lettered_clash({"lettered": True}, held, {"1-across": "CAT5"}) is None
assert fa.lettered_clash({}, held, {"1-across": "DOGS"}) is None
print("ok")
