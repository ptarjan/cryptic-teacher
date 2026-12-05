"""PARA_MARK takes a bracket of shared lights joined by "and" and a reversed light's ", rev." (No 530's "(5 and 15)" and
"(23, rev.)"), as it took "(5, 15)" and "(23 rev.)". Plain script; CI runs it."""
import sys

sys.path.insert(0, "tools")
import gale_listener as gl

for text, number in (("(5 and 15) An emperor's cartwheel.", 5), ("(23, rev.) Castled if English.", 23),
                     ("(23 rev.) Castled if English.", 23), ("(5, 15) An emperor's cartwheel.", 5)):
    m = gl.PARA_MARK.match(text)
    assert m and int(m.group(1)) == number and m.end() == text.index(")") + 1, text
assert not gl.PARA_MARK.match("(5 and 15 are) words")
print("ok")
