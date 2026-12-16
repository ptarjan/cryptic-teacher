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
# 1969-07-04 (title 1,005): the heading's line goes on with the next column's words ("phone circuits."), its "No.1,004" a line under
assert [n for n, _ in read([[(622, 4396, 946, 4434, "Solution TO PUZZLE"), (988, 4417, 1157, 4451, "phone circuits.")],
                            [(727, 4422, 841, 4455, "No.1,004")]], [1005])] == [1004]
# 1970-05-08 (title 1,263): the number line's middle is under the heading's middle though its top is half a pixel above it
assert [n for n, _ in read([[(693, 4361, 1002, 4404, "Solution TO PUZZLE")], [(779, 4382, 909, 4427, "No. 1,262")]], [1263])] == [1262]
# 1971-02-27 (title 1,506): the "No." and the number are two lines
assert [n for n, _ in read([[(671, 4037, 992, 4079, "Solution TO PUZZLE")], [(769, 4069, 818, 4096, "No.")], [(820, 4069, 896, 4096, "1,505")]],
                           [1506])] == [1505]
# 1969-11-12 (title 1,116): the lone word "Solution" with "No. 1,115" overlapping it down, "resolution" no heading
assert [n for n, _ in read([[(648, 4094, 794, 4125, "Solution")], [(743, 4112, 864, 4150, "No. 1,115")]], [1116])] == [1115]
assert not read([[(648, 4094, 794, 4125, "position")], [(743, 4112, 864, 4150, "No. 1,115")]], [1116])  # like() takes "position" for "solution"
# a word that is no heading before the real one in the same row does not hide it
assert [n for n, _ in read([[(100, 4094, 300, 4125, "Solution"), (648, 4094, 972, 4125, "Solution TO PUZZLE")], [(743, 4112, 864, 4150, "No. 1,115")]], [1116])] == [1115]
assert not read([[(648, 4094, 794, 4125, "resolution")], [(743, 4112, 864, 4150, "No. 1,115")]], [1116])
# a line that starts above the heading's middle, or beside it, is no number line
assert not read([[(693, 4361, 1002, 4404, "Solution TO PUZZLE")], [(779, 4340, 909, 4375, "No. 1,262")]], [1263])
assert fa.SOL_OVER_NUMBER not in (fa.SOL_AFTER_TITLE, fa.FT_SOL_RUN_ON, fa.TELE_SOL_RUN_ON)
# another Gale paper (not the Times): the heading's own box stands (span 0); a Gale Times page, or an edition with no Gale words, is none
assert fa.sol_after_span(fa.Path("GaleSundayTimes1951UKEnglish/1951-02-04")) == 0
assert fa.sol_after_span(fa.Path("GaleSundayTelegraph1982UKEnglish/1982-11-07")) == 0
assert fa.sol_after_span(fa.Path("GaleIndependent1988UKEnglish/1988-02-10")) == 0
assert fa.sol_after_span(fa.Path("GaleTimes1987UKEnglish/1987-01-06")) is None
assert fa.sol_after_span(fa.Path("GaleTLS1987UKEnglish/1987-01-02")) is None  # not measured
own = fa.titled_solutions(0)
assert own([[(651, 4333, 972, 4376, "Solution TO PUZZLE"), (980, 4333, 1100, 4376, "No. 954")]], [955]) == [(954, (651, 4333, 1100, 4376))]
print("ok")
