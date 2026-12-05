"""A clue the print stars ("16* Wine and Water (7)") keeps its asterisk: starred() names the lights in at least half
the readings, by their heading. Plain script; CI runs it."""
import sys

sys.path.insert(0, "tools")
import archive_org_listener as al

one = "Across\n1. Top spot (3)\n16* Wine and Water (7)\nDown\n16. Plain (4)\n5* Minimum cover (4)\n"
two = "Across\n1. Top spot (3)\n16*Wine and Water (7)\nDown\n16. Plain (4)\n5 * Minimum cover (4)\n"
three = "Across\n1. Top spot (3)\n16. Wine and Water (7)\nDown\n16. Plain (4)\n5. Minimum cover (4)\n"
got = al.starred([one, two, three])
assert got == {"16-across", "5-down"}, got
assert al.starred([three]) == set()
assert al.starred([]) == set()
print("ok")
