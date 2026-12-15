"""SOL_AFTER_TITLE: titled_solutions reads a "SOLUTION TO PUZZLE No N" heading against the page's late-found title (plain script, no pytest)."""
import _path
import file_archive_org_puzzles as fa

assert _path.__file__


def row_of(words):
    return [(i * 100, 10, i * 100 + 90, 30, w) for i, w in enumerate(words)]


read = fa.titled_solutions(fa.FT_SOLUTION_SPAN)
# 1969-05-06 (title 955): the heading mid-row, the next column's words run on after it
assert [n for n, _ in read([row_of("do you Solution TO PUZZLE No. 954 OSLO 5.876".split())], [955])] == [954]
# a number the title does not imply, and the title's own number, are no heading
assert not read([row_of("Solution TO PUZZLE No. 700 OSLO".split())], [955])
assert not read([row_of("Solution TO PUZZLE No. 955 OSLO".split())], [955])
# 1970-04-30 (title 1,256): "Solution TO PUZZLE" with its "No. 1,255" centred on the line under it, its top inside the heading's height
assert [n for n, _ in read([[(651, 4333, 972, 4376, "Solution TO PUZZLE")], [(795, 4362, 877, 4395, "No. 1,255")]], [1256])] == [1255]
# a number line not under the heading, or a number the title does not imply, is none
assert not read([[(651, 4333, 972, 4376, "Solution TO PUZZLE")], [(1500, 4362, 1580, 4395, "No. 1,255")]], [1256])
assert not read([[(651, 4333, 972, 4376, "Solution TO PUZZLE")], [(795, 4362, 877, 4395, "No. 1,100")]], [1256])
# the Telegraph's span is its solution headings'
assert fa.sol_after_span(fa.Path("GaleTelegraph1974UKEnglish/1974-10-19")) == fa.TELEGRAPH_SOLUTION_SPAN
assert fa.sol_after_span(fa.Path("GaleFT1974UKEnglish/1974-10-19")) == fa.FT_SOLUTION_SPAN
# the stamp is distinct from the run-on stamps
assert fa.SOL_AFTER_TITLE not in (fa.FT_SOL_RUN_ON, fa.TELE_SOL_RUN_ON)
print("ok")
