"""tools/push_checks.py refuses, before a push, what the changed scripts would turn CI red with.

    python3 tests/test_push_checks.py
"""
import _calls
import _path  # puts tools/ on sys.path
import ast
import json
import subprocess
import sys

import clobber_guard
import push_checks
import push_record

OCR_REMOTE = 'CALLS = {"here": print, "read": "reader.read"}\n'
READER = "def read():\n    import helper\n"
LOCK = "def lock():\n    import fcntl\n"
BASE = {
    "tools/ocr_remote.py": OCR_REMOTE,
    "tools/reader.py": READER,
    "tools/helper.py": LOCK,
    "tools/quotes.py": "def straight(t):\n    return t\n",
    "tools/entry.py": "import quotes\n",
    "tools/job.sh": "set -o pipefail\nps | grep x >/dev/null\n",
    "tests/test_copy.sh": 'cp tools/entry.py tools/quotes.py "$tmp/tools/"\n',
}


def shadows(source):
    return push_checks.shadowed(ast.parse(source))


def test_a_module_name_bound_to_something_else():
    assert shadows("import quotes\ndef quotes(a):\n    pass\ndef f(t):\n    return quotes.straight(t)\n") == {"quotes": 2}
    assert shadows("import index\nindex = load()\nindex.Index()\n") == {"index": 2}
    assert shadows("import index\nx = index.load()\nindex = 1\nprint(index)\n") == {}
    assert shadows("index = 1\nimport index\nindex.load()\n") == {}
    assert shadows("try:\n    import yaml\nexcept ImportError:\n    yaml = None\nyaml.load()\n") == {}
    assert shadows("import index\ndef f():\n    index = []\n    index.append(1)\nindex.load()\n") == {}


def test_a_posix_import_the_desktop_can_reach():
    assert push_checks.desktop_posix(BASE) == []
    top = BASE | {"tools/helper.py": "import os, fcntl\n"}
    assert [p.split(" at the top")[0] for p in push_checks.desktop_posix(top)] == ["tools/helper.py: imports fcntl"]
    assert push_checks.desktop_posix(BASE | {"tools/unreached.py": "import fcntl\n"}) == []
    assert push_checks.desktop_reach(BASE.get, []) == set(), "read() is by module name"


def test_the_desktop_call_table_is_read():
    assert push_checks.desktop_calls(OCR_REMOTE) == ["reader.read"]
    real = (push_checks.ROOT / "tools" / "ocr_remote.py").read_text(encoding="utf-8")
    assert "gale_listener.read_there" in push_checks.desktop_calls(real)


def test_new_only_ignores_line_numbers():
    assert push_checks.new_only(["a:3: x", "a:9: x", "b:1: y"], ["a:2: x"]) == ["a:9: x", "b:1: y"]


def push(repo, files):
    for name, text in files.items():
        path = repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    git = ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t"]
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "x"], check=True)


def problems(repo, monkeypatch, base, head):
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    push(repo, base)
    push(repo, head)
    monkeypatch.setattr(push_checks, "REPO", repo)
    return push_checks.script_problems("HEAD^", sorted(head))


def test_each_mistake_a_push_adds_is_named(tmp_path, monkeypatch):
    found = problems(tmp_path, monkeypatch, BASE, {
        "tools/helper.py": "import fcntl\n",
        "tools/entry.py": "import quotes\nimport helper\n",
        "tools/job.sh": "set -o pipefail\nps | grep -q x\n",
        "tools/file_it.py": 'def words(t):\n    return t.replace("\u2019", "\'")\n',
        "tools/shadow.py": "import quotes\n\n\ndef quotes():\n    return quotes.straight\n",
        "tools/broken.py": "def (:\n",
    })
    expected = ["tools/broken.py:1: syntax error", "tools/file_it.py:2 in words()",
                "tools/helper.py: imports fcntl", "tools/job.sh:2: `| grep -q`",
                "tools/shadow.py:4: `quotes` is a module",
                "tests/test_copy.sh copies tools/entry.py into a scratch tree without tools/helper.py"]
    assert len(found) == len(expected), found
    assert all(any(line.startswith(start) for line in found) for start in expected), found


def test_what_the_base_already_had_is_not_refused(tmp_path, monkeypatch):
    bad = BASE | {"tools/helper.py": "import fcntl\n", "tools/entry.py": "import quotes\nimport helper\n",
                  "tools/job.sh": "set -o pipefail\nps | grep -q x\n"}
    assert problems(tmp_path, monkeypatch, bad, {"tools/helper.py": "import fcntl\nimport os\n",
                                                 "tools/job.sh": "# moved down a line\n" + bad["tools/job.sh"]}) == []


def test_a_module_with_no_layer_or_one_that_imports_upward(tmp_path, monkeypatch):
    table = json.dumps({"layers": {"low": {"may_import": [], "modules": ["a"]}, "high": {"may_import": ["low"], "modules": ["b"]}},
                        "exceptions": []})
    base = {"tools/data/layers.json": table, "tools/a.py": "", "tools/b.py": "import a\n"}
    for k, (files, want) in enumerate((({"tools/a.py": "def f():\n    import b\n"}, "tools/a.py (low) imports b (high)"),
                                       ({"tools/c.py": ""}, "tools/c.py has no layer"), ({"tools/b.py": "import a\nx = 1\n"}, None))):
        repo = tmp_path / str(k)
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        push(repo, base)
        push(repo, files)
        monkeypatch.setattr(push_checks, "REPO", repo)
        found = push_checks.layer_problems("HEAD^", sorted(files))
        assert (len(found) == 1 and found[0].startswith(want)) if want else found == [], (files, found)


def test_a_web_app_the_site_build_would_refuse(tmp_path, monkeypatch):
    real = sorted((push_checks.ROOT / "web/app").glob("*.js"))
    app = {f"web/app/{f.name}": f.read_text(encoding="utf-8") for f in real}
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    monkeypatch.setattr(push_checks, "REPO", tmp_path)
    push(tmp_path, app)
    spare = app["web/app/newcomer.js"] + "  export const SPARE = 1;\n"
    push(tmp_path, {"web/app/newcomer.js": spare})
    found = push_checks.module_problems("HEAD^")
    assert len(found) == 1 and "exports SPARE, which nothing imports" in found[0], found
    push(tmp_path, {"web/app/newcomer.js": spare + "// more\n"})
    assert push_checks.module_problems("HEAD^") == [], "the base already had it"
    push(tmp_path, {"web/app/newcomer.js": "export const = ;\n"})
    assert push_checks.module_problems("HEAD^"), "a module that does not parse"


def test_a_puzzle_marked_unsolved_that_holds_an_answer(tmp_path, monkeypatch):
    path = "puzzles/telegraph/1950/telegraph-7688.json"

    def puzzle(origin):
        return json.dumps({"id": "telegraph-7688", "number": 7688, "source": {}, "solutions": {"origin": origin},
                           "entries": [{"number": 1, "direction": "across", "solution": "WORD"}]})

    def refused(repo, origin):
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        push(repo, {"README": "x"})
        push(repo, {path: puzzle(origin)})
        monkeypatch.setattr(push_checks, "REPO", repo)
        return [p for p in push_checks.provenance_problems("HEAD^", [path]) if "solutions.origin" in p]

    assert len(refused(tmp_path / "unsolved", "unsolved")) == 1
    assert refused(tmp_path / "published", "published") == []


CLUE = "Pet act out"


def annotated(clue=CLUE, definition=0, fodder=4, indicator=8):
    ann = {"definitions": [{"text": "Pet", "at": definition}],
           "wordplay": {"op": "anagram", "indicators": [{"text": "out", "at": indicator}],
                        "parts": [{"words": "act", "at": fodder}]}}
    return json.dumps({"id": "t-1", "entries": [{"number": 1, "direction": "across", "solution": "CAT",
                                                 "clue": {"text": clue, "enumeration": "3"}, "annotation": ann}]})


def moved(repo, monkeypatch, was, now):
    """The misplaced words the check names for a push that turns puzzle `was` into `now`."""
    path = "puzzles/t/2000/t-1.json"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    push(repo, {path: was})
    push(repo, {path: now})
    monkeypatch.setattr(push_checks, "REPO", repo)
    found = [line for line in push_checks.annotation_problems("HEAD^", [path]) if " is not at " in line]
    assert all(line.startswith(f"{path}: 1A: ") and "definitions.set_clue_text" in line for line in found), found
    return [line.split(": 1A: ")[1].split(" in the clue")[0] for line in found]


def test_a_definition_offset_a_clue_edit_left_behind(tmp_path, monkeypatch):
    assert moved(tmp_path, monkeypatch, annotated(), annotated(f"Prize {CLUE}", fodder=10, indicator=14)) == [
        "definition 'Pet' is not at 0"]


def test_a_wordplay_offset_a_clue_edit_left_behind(tmp_path, monkeypatch):
    assert moved(tmp_path, monkeypatch, annotated(), annotated("Pet now act out")) == [
        "wordplay 'out' is not at 8", "wordplay 'act' is not at 4"]


def test_an_offset_already_wrong_in_the_base(tmp_path, monkeypatch):
    assert moved(tmp_path, monkeypatch, annotated(fodder=1), annotated(f"{CLUE} today", fodder=1)) == []


def test_a_clean_clue_edit(tmp_path, monkeypatch):
    assert moved(tmp_path, monkeypatch, annotated(),
                 annotated(f"Prize {CLUE}", definition=6, fodder=10, indicator=14)) == []


def test_a_big_push_asks_only_the_puzzles_whose_clue_text_changed(tmp_path, monkeypatch):
    monkeypatch.setattr(push_checks, "VALIDATE_ALL_UP_TO", 0)
    assert moved(tmp_path / "text", monkeypatch, annotated(), annotated("Pet now act out"))
    assert moved(tmp_path / "hints", monkeypatch, annotated(), annotated(fodder=1)) == []


def linked(group):
    """A pair lit "with 14" and "See 13"; 14-down's stamp holds only while no group links them."""
    head = {"number": 13, "direction": "down", "length": 4,
            "clue": {"text": "Shift up a bit with 14 and build", "enumeration": "4"}, "solution": "MAKE"}
    tail = {"number": 14, "direction": "down", "length": 4, "clue": {"text": "See 13"}, "solution": "ROOM",
            "annotation": {"seeClue": "13-down"}}
    if group:
        head["group"] = ["13-down", "14-down"]
        head["clue"]["enumeration"] = "4,4"
    return json.dumps({"id": "t-1", "entries": [head, tail]})


def held(repo, monkeypatch, was, now):
    """(the pushed puzzle, the lines held) of a push that turns puzzle `was` into `now`."""
    path = "puzzles/t/2000/t-1.json"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    for name, value in (("user.name", "t"), ("user.email", "t@t")):
        subprocess.run(["git", "-C", str(repo), "config", name, value], check=True)
    push(repo, {path: was})
    push(repo, {path: now})
    monkeypatch.setattr(push_checks, "REPO", repo)
    base, tip = push_checks.git("rev-parse", "HEAD^", "HEAD", text=True).split()
    out, lines = push_checks.hold_puzzles(base, tip, [path])
    return json.loads(push_checks.blobs(out, [path])[path]), lines


def test_a_stamp_a_new_group_left_stale_is_cleared_at_push(tmp_path, monkeypatch):
    puzzle, lines = held(tmp_path, monkeypatch, linked(False), linked(True))
    assert lines == []
    assert "annotation" not in puzzle["entries"][1]
    assert puzzle["entries"][0]["group"] == ["13-down", "14-down"]


def test_a_puzzle_the_validator_refuses_does_not_go_out(tmp_path, monkeypatch):
    puzzle, lines = held(tmp_path, monkeypatch, annotated(), annotated("Pet now act out"))
    assert lines and all(line.startswith("puzzles/t/2000/t-1.json: ") for line in lines), lines
    assert puzzle == json.loads(annotated())


def test_a_clue_set_back_to_the_reading_its_row_corrects_goes_out_as_printed(tmp_path, monkeypatch):
    path, shard = "puzzles/t/2000/t-1.json", "tools/data/source_clue_wrong/t-00.json"

    def pointer(text):
        tail = {"number": 14, "direction": "down", "length": 4, "position": {"x": 0, "y": 0}, "clue": {"text": text}, "solution": "ROOM"}
        return json.dumps({"id": "t-1", "entries": [tail]})

    def rows(printed):
        return json.dumps({"t-1/14-down": ["See 13", printed, "The page prints it so."]})

    def pushed(name, before, after):
        repo = tmp_path / name
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        for key, value in (("user.name", "t"), ("user.email", "t@t")):   # printed_kept commits
            subprocess.run(["git", "-C", str(repo), "config", key, value], check=True)
        push(repo, before)
        push(repo, after)
        monkeypatch.setattr(push_checks, "REPO", repo)
        base, tip = push_checks.git("rev-parse", "HEAD^", "HEAD", text=True).split()
        out = push_checks.printed_kept(base, tip, sorted(after))
        return (json.loads(push_checks.blobs(out, [path])[path])["entries"][0]["clue"]["text"],
                push_checks.set_back_problems(base, sorted(after)))

    for name, printed in (("words", "See 13D."), ("marks", "See 13.")):
        text, said = pushed(name, {path: pointer(printed), shard: rows(printed)}, {path: pointer("See 13")})
        assert text == printed and len(said) == 1 and "14-down" in said[0], (text, said)
    start = {path: pointer("See 13D."), shard: rows("See 13D.")}
    assert pushed("dropped", start, {path: pointer("See 13"), shard: "{}"}) == ("See 13", [])
    assert pushed("another", start, {path: pointer("See 15")}) == ("See 15", [])


def test_a_commit_that_takes_back_a_pushed_one_is_refused(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for text in ("0", "1", "0"):
        push(tmp_path, {"code.py": f"x = {text}\n"})
    monkeypatch.setattr(push_checks, "REPO", tmp_path)
    head = push_checks.git("rev-parse", "HEAD", text=True).split()
    monkeypatch.setattr(push_checks, "IN_ACTIONS", False)
    said = push_checks.taken_back_problems(head)
    assert len(said) == 1 and "code.py" in said[0], said
    monkeypatch.setattr(push_checks, "IN_ACTIONS", True)
    assert push_checks.taken_back_problems(head) == [], "a job's push is judged by CI, after it"


def test_a_hold_says_it_is_a_meant_roll_back(tmp_path, monkeypatch):
    held(tmp_path, monkeypatch, annotated(), annotated("Pet now act out"))
    base, tip = push_checks.git("rev-parse", "HEAD^", "HEAD", text=True).split()
    out, _ = push_checks.hold_puzzles(base, tip, ["puzzles/t/2000/t-1.json"])
    assert push_checks.git("log", "-1", "--format=%s", out, text=True).startswith(clobber_guard.MEANT)


def with_group_first():
    """linked(True) as telegraph-9101 was pushed: an entry's `group` written ahead of its `solution`."""
    puzzle = json.loads(linked(True))
    head = puzzle["entries"][0]
    head["solution"] = head.pop("solution")
    return json.dumps(puzzle)


def test_keys_out_of_the_schemas_order_are_refused(tmp_path, monkeypatch):
    path = "puzzles/t/2000/t-1.json"

    def refused(repo, was, now):
        subprocess.run(["git", "init", "-q", str(repo)], check=True)
        push(repo, {path: was})
        push(repo, {path: now})
        monkeypatch.setattr(push_checks, "REPO", repo)
        return push_checks.schema_problems("HEAD^", [path])

    found = refused(tmp_path / "wrong", linked(True), with_group_first())
    assert len(found) == 1 and found[0].startswith(f"{path}: $.entries[0]: keys in the order "), found
    assert refused(tmp_path / "right", linked(False), linked(True)) == []
    assert refused(tmp_path / "before", with_group_first(), with_group_first() + "\n") == []


def test_keys_out_of_the_schemas_order_are_reordered_at_push(tmp_path, monkeypatch):
    puzzle, lines = held(tmp_path, monkeypatch, linked(False), with_group_first())
    assert lines == []
    assert puzzle["entries"][0]["group"] == ["13-down", "14-down"], "the change still goes out"
    keys = list(puzzle["entries"][0])
    assert keys.index("solution") < keys.index("group")


def test_a_new_puzzle_held_back_keeps_its_clues_only_file(tmp_path, monkeypatch):
    path, clues = "puzzles/t/2000/t-1.json", "clues_only/t/t-1.json"
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for name, value in (("user.name", "t"), ("user.email", "t@t")):
        subprocess.run(["git", "-C", str(tmp_path), "config", name, value], check=True)
    push(tmp_path, {clues: "{}"})
    (tmp_path / clues).unlink()
    push(tmp_path, {path: annotated("Pet now act out")})
    monkeypatch.setattr(push_checks, "REPO", tmp_path)
    base, tip = push_checks.git("rev-parse", "HEAD^", "HEAD", text=True).split()
    out, lines = push_checks.hold_puzzles(base, tip, [clues, path])
    assert lines
    assert push_checks.blobs(out, [clues, path]) == {clues: b"{}"}


def dated(number, day):
    return json.dumps({"id": f"telegraph-{number}", "number": number, "date": day})


def filed(number):
    return f"puzzles/telegraph/1983/telegraph-{number}.json"


def test_a_new_puzzle_dated_out_of_order_with_its_neighbours_does_not_go_out(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for name, value in (("user.name", "t"), ("user.email", "t@t")):
        subprocess.run(["git", "-C", str(tmp_path), "config", name, value], check=True)
    push(tmp_path, {filed(17720): dated(17720, "1983-01-11"), filed(17727): dated(17727, "1983-01-12")})
    push(tmp_path, {filed(17724): dated(17724, "1983-01-08")})
    monkeypatch.setattr(push_checks, "REPO", tmp_path)
    base, tip = push_checks.git("rev-parse", "HEAD^", "HEAD", text=True).split()
    out, lines = push_checks.hold_puzzles(base, tip, [filed(17724)])
    assert [line for line in lines if " DATE " in line] == [
        f"{filed(17724)}: DATE dated 1983-01-08, not after telegraph-17720's 1983-01-11"], lines
    assert push_checks.blobs(out, [filed(17724)]) == {}


def test_only_a_new_or_moved_date_is_held_to_its_neighbours(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    push(tmp_path, {filed(17720): dated(17720, "1983-01-11"), filed(17724): dated(17724, "1983-01-08")})
    push(tmp_path, {filed(17724): dated(17724, "1983-01-08") + "\n", filed(17727): dated(17727, "1983-01-12")})
    monkeypatch.setattr(push_checks, "REPO", tmp_path)
    assert push_checks.date_problems("HEAD^", [filed(17724), filed(17727)]) == []


def test_a_new_puzzle_without_the_byline_its_series_prints(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    path = "puzzles/ftcryptic/2020/ftcryptic-16570.json"
    puzzle = {"id": "ftcryptic-16570", "number": 16570, "source": {"acquiredBy": "tools/ft_puzzles.py"}, "entries": []}
    push(tmp_path, {"x": ""})
    push(tmp_path, {path: json.dumps(puzzle)})
    monkeypatch.setattr(push_checks, "REPO", tmp_path)
    assert push_checks.setter_problems("HEAD^", [path]) == [
        f"{path}: SETTER no setter, but ftcryptic prints a byline on every puzzle"]
    push(tmp_path, {path: json.dumps(puzzle | {"setter": "Dogberry"})})
    assert push_checks.setter_problems("HEAD^", [path]) == []


def test_a_picture_in_any_commit(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    for name, value in (("user.name", "t"), ("user.email", "t@t")):   # without_pictures commits
        subprocess.run(["git", "-C", str(tmp_path), "config", name, value], check=True)
    monkeypatch.setattr(push_checks, "REPO", tmp_path)
    push(tmp_path, {"x": "", "favicon.svg": "<svg/>"})
    push(tmp_path, {"x": "words", "favicon.svg": "<svg></svg>"})
    assert push_checks.picture_guard.pushed("HEAD^", "HEAD", tmp_path) == [], "the site's own icon, and text"
    push(tmp_path, {"page.png": "drawn", "x": "more words"})
    push(tmp_path, {"y": "later"})
    (tmp_path / "page.png").unlink()
    push(tmp_path, {"z": "last"})
    base, tip = push_checks.git("rev-parse", "HEAD~3", "HEAD", text=True).split()
    assert [line.split(": ")[1] for line in push_checks.picture_guard.pushed(base, tip, tmp_path)] == [
        "page.png is named as a picture, a page or an archive"]
    # A burn's push goes out without it: every other change, and no commit that holds it.
    for end in (tip, f"{tip}^"):
        out, held = push_checks.without_pictures(base, end)
        assert len(held) == 1 and push_checks.git("rev-list", f"{base}..{out}", text=True).split() == [out]
        assert push_checks.git("ls-tree", "--name-only", out, text=True).split() == ["favicon.svg", "x", "y", "z"][:4 if end == tip else 3]
        assert push_checks.git("show", f"{out}:x", text=True) == "more words"
    assert push_checks.without_pictures(tip, tip) == (tip, [])


def test_a_commit_that_says_it_files_a_puzzle_holds_it(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    push(tmp_path, {"clues_only/book/book-1.json": "{}"})
    monkeypatch.setattr(push_checks, "REPO", tmp_path)

    def titled(title, files):
        push(tmp_path, files)
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q",
                        "--amend", "-m", title], check=True)
        return push_checks.unfiled_problems("HEAD^")

    assert "book-1" in titled("File book-1, with linked lights", {"tools/x.py": ""})[0]
    assert titled("File book-1's kept answers", {"z": ""}) == []
    assert titled("File book-1", {"puzzles/book/2005/book-1.json": "{}"}) == []
    assert titled("File 3 crosswords from typed pages", {"y": ""}) == []


def test_a_filed_puzzle_with_its_clues_only_copy_left(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    twin, filed = "clues_only/book/book-1.json", "puzzles/book/2005/book-1.json"
    push(tmp_path, {twin: "{}"})
    push(tmp_path, {filed: "{}"})
    monkeypatch.setattr(push_checks, "REPO", tmp_path)
    assert push_checks.twin_problems("HEAD^", [filed]) == [
        f"{filed}: {twin} is its clues-only copy: drop it (tools/drop_clues_only_twin.py {filed})"]
    base, tip = push_checks.git("rev-parse", "HEAD^", "HEAD", text=True).split()
    assert push_checks.twin_problems(base, [filed], tip), "a burn's push asks of the commit it is about to push"
    push(tmp_path, {filed: "{ }"})
    assert push_checks.twin_problems("HEAD^", [filed]) == [], "BASE already held both"


def test_a_commit_is_read_once(tmp_path, monkeypatch):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    here, was, now = "puzzles/s/2026/s-1.json", "puzzles/s/2025/s-2.json", "puzzles/s/2026/s-2.json"
    push(tmp_path, {here: "1", was: "2"})
    (tmp_path / was).unlink()
    push(tmp_path, {here: "3", now: "4"})
    monkeypatch.setattr(push_checks, "REPO", tmp_path)
    base, tip = push_checks.git("rev-parse", "HEAD^", "HEAD", text=True).split()
    listed, real = [], push_checks.git
    monkeypatch.setattr(push_checks, "git", lambda *a, **how: listed.append(a[0]) or real(*a, **how))
    assert push_checks.puzzle_paths(base, {"s-1"}, [here]) == {"s-1": here}
    assert listed == [], "a puzzle at a path the push names needs no listing"
    for _ in range(2):
        assert push_checks.puzzle_paths(base, {"s-1", "s-2"}, [here, now]) == {"s-1": here, "s-2": was}, "a moved one is found"
    assert listed == ["ls-tree"], "a commit's folder is listed once"
    assert push_checks.blobs(base, [here, now]) == {here: b"1"}
    monkeypatch.setattr(push_checks.gitio, "blobs", lambda names, repo: [b"new"] * len(names))
    assert push_checks.blobs(base, [here, now]) == {here: b"1"}, "nor is a file of it read twice"
    assert push_checks.blobs("HEAD", [here]) == {here: b"new"}, "a name that moves is read each time"


def recorded(folder, code):
    """(exit code, stdout, stderr) of a check in a process of its own, with `folder` as the record of its push."""
    ran = subprocess.run([sys.executable, "-c", f"import sys; sys.path.insert(0, {str(push_checks.ROOT / 'tools')!r})\n"
                          "import os, signal, push_record\n" + code],
                         capture_output=True, text=True, env={push_record.FOLDER: str(folder)})
    return ran.returncode, ran.stdout, ran.stderr


ASK = "def ask(n):\n    print('asked', n)\n    return ['wrong ' + n]\n"


def test_a_check_cut_off_says_where_and_keeps_what_it_found(tmp_path):
    rc, out, err = recorded(tmp_path, ASK + "def cut(n):\n    os.kill(os.getpid(), signal.SIGTERM)\n"
                            "push_record.start('check')\npush_record.phase('validator')\n"
                            "push_record.once('a-1', ask, '1')\npush_record.once('a-2', cut, '2')\nprint('went on')\n")
    assert (rc, out) == (124, "asked 1\n"), err
    assert err.startswith("check: cut off after ") and " in validator, at a-2, " in err, err
    assert (tmp_path / "phase").read_text() == "check: validator\n"
    again = "print(push_record.once('a-1', ask, '1'), push_record.once('a-2', ask, '2'))\npush_record.finish('x')\n"
    rc, out, err = recorded(tmp_path, ASK + "push_record.start('check', quick=True)\n" + again)
    assert (rc, out, err) == (0, "['wrong 1'] []\n", "check: 1 left unasked: a-2\n")
    rc, out, err = recorded(tmp_path, ASK + "push_record.start('check')\n" + again)
    assert (rc, out, err) == (0, "asked 2\n['wrong 1'] ['wrong 2']\n", ""), "asked on from there"


def test_a_slow_check_says_what_took_the_time(tmp_path):
    rc, _, err = recorded(tmp_path, "import time\npush_record.SLOW = 0\npush_record.start('check')\n"
                          "push_record.phase('schema')\ntime.sleep(0.1)\npush_record.finish('3 files')\n")
    assert rc == 0 and " for 3 files, " in err and "schema 0." in err, err


if __name__ == "__main__":
    _calls.run(globals())
