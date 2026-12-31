"""tools/code_checks.py names a module bound to something else and still used as the module.

    python3 tests/test_code_checks.py
"""
import _calls
import _path  # puts tools/ on sys.path
import ast

import code_checks


def shadows(source):
    return code_checks.shadowed(ast.parse(source))


def test_a_module_name_bound_to_something_else():
    assert shadows("import quotes\ndef quotes(a):\n    pass\ndef f(t):\n    return quotes.straight(t)\n") == {"quotes": 2}
    assert shadows("import index\nindex = load()\nindex.Index()\n") == {"index": 2}
    assert shadows("import index\nx = index.load()\nindex = 1\nprint(index)\n") == {}
    assert shadows("index = 1\nimport index\nindex.load()\n") == {}
    assert shadows("try:\n    import yaml\nexcept ImportError:\n    yaml = None\nyaml.load()\n") == {}
    assert shadows("import index\ndef f():\n    index = []\n    index.append(1)\nindex.load()\n") == {}


def test_the_check_names_the_file_and_line():
    found = code_checks.check_shadowed({"tools/shadow.py": "import quotes\n\n\ndef quotes():\n    return quotes.straight\n",
                                        "tools/job.sh": "import x\n"})
    assert len(found) == 1 and found[0].startswith("tools/shadow.py:4: `quotes` is a module"), found


if __name__ == "__main__":
    _calls.run(globals())
