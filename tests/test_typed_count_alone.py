"""file_typed_pages.count_alone: the lights a list prints as a number and its count alone."""
import _path  # puts tools/ on sys.path

import file_typed_pages as typed


def test_count_alone():
    a = {"5-across": ("", "6"), "1-across": ("A hero", "8")}
    assert typed.count_alone({"opus": a, "sonnet": dict(a)}, {}) == {"5-across"}
    assert typed.count_alone({"opus": a}, {}) == set()  # one reader is not enough
    assert typed.count_alone({"opus": a, "sonnet": dict(a)}, {"5-across": ("Words our reading has", "6")}) == set()


def test_addresses_solvers():
    assert typed.addresses_solvers("Solvers are asked to imagine a party")
    assert not typed.addresses_solvers("Yesterday's solution")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
