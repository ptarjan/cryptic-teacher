#!/usr/bin/env python3
# Does a scan's key (tools/file_archive_org_puzzles.py scan_key, tools/code_reach.py) move with the code scan() runs,
# with a paper's own definition, and with nothing else?
#
#     python3 tests/test_scan_keys.py
#
# Apart from test_file_archive_org_puzzles.py, which they were part of: parsing that 2 MB module again for each edit
# tried is ~14 of its 45 s.
import os
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"
os.chdir(TOOLS)
import _path  # puts tools/ on sys.path
import file_archive_org_puzzles as f
import code_facts; code_facts.seed()  # what tools/ code reaches is read from the facts kept by each file's bytes, not parsed again here
from _check import want_got_expected as check, fails


# A scan cached by older heading code is made again, and a title it finds
# that no verdict covers makes the edition due.
import code_reach
reached = {d for m, d in code_reach.reach("file_archive_org_puzzles", f.SCAN_ROOTS)
           if m == "file_archive_org_puzzles" or m.startswith("fa_")}  # fa_*: the stages split off it
check("the scan key follows every name scan() reaches: the title pattern, the title OCR, the Gale page's "
      "headings and their band re-reads, the 1930 headings, the Paper method scan calls", set(),
      {"TITLE", "SOLUTION", "ocr_titles", "ocr_headings", "mend_misreads", "solution_bands", "band_solutions", "SOLUTION_BAND",
       "hint_strips", "HEADING_HINT", "PAGE_READERS", "HINT_PAD",
       "times1930_headings", "Paper.headings"} - reached)
check("and not the filing code: a change to it rescans nothing", set(), {"read_puzzle", "read_solution"} & reached)
# The mirror: the key moves with code scan() runs and stays with code it
# does not, here and in another module.
base = {"m": "import n\nclass P:\n    def __init__(self):\n        self.k = K\n    def used(self, x):\n"
             "        return n.helper(x)\n    def unused(self):\n        return 1\nK = 1\n"
             "def scan():\n    \"\"\"Doc.\"\"\"\n    page = P().used(2)  # a local named like a def\n    return page\n"
             "def page():\n    return 9\ndef other():\n    return 3\n",
        "n": "def helper(x):\n    return x + 1\ndef spare():\n    return 0\n"}
def key_of(**edits):
    texts = dict(base)
    for mod, (old, new) in edits.items():
        assert old in texts[mod], old
        texts[mod] = texts[mod].replace(old, new)
    return code_reach.key("m", {"scan"}, texts=texts)
k0 = key_of()
check("an edit scan() runs moves the key: a called method, a class constant, another module's helper",
      [True, True, True],
      [key_of(m=("return n.helper(x)", "return n.helper(x) * 2")) != k0, key_of(m=("K = 1", "K = 2")) != k0,
       key_of(n=("return x + 1", "return x + 2")) != k0])
check("an edit it never runs leaves it: an uncalled method, another function, another module's spare, "
      "a docstring, a comment, a def named like a local",
      [k0] * 6,
      [key_of(m=("return 1", "return 7")), key_of(m=("return 3", "return 4")), key_of(n=("return 0", "return 5")),
       key_of(m=("Doc.", "Other doc.")), key_of(m=("# a local", "# the local")), key_of(m=("return 9", "return 8"))])
helper_out = code_reach.TRANSPORT + ("n.helper",)
check("a definition named opaque (code_reach.SIZING's form) leaves the key: its edit moves nothing",
      [code_reach.key("m", {"scan"}, texts=base, opaque=helper_out), False],
      [code_reach.key("m", {"scan"}, texts={**base, "n": base["n"].replace("return x + 1", "return x + 2")},
                      opaque=helper_out), code_reach.key("m", {"scan"}, texts=base, opaque=helper_out) == k0])
# text_key (rows, pages and the deploy's scope) is told the same code by its names and text, not by its files.
def text_key_of(texts, roots=("scan",)):
    return code_reach.text_key_of(code_reach.reach("m", roots, texts=texts))
P_CLASS = base["m"][base["m"].index("class P:"):base["m"].index("K = 1")]
split = {**base, "m": base["m"].replace(P_CLASS, "from o import P\n"), "o": "import n\nfrom m import K\n" + P_CLASS}
t0 = text_key_of(base)
check("text_key: a class moved to a new file and imported back keeps it, and key() moves", (t0, False),
      (text_key_of(split), code_reach.key("m", {"scan"}, texts=split) == k0))
check("text_key: a one-token edit, a changed constant and a renamed definition each move it, moved file or not", 6,
      len({t0} | {text_key_of({**texts, mod: texts[mod].replace(old, new)}) for texts, mod, old, new in (
          (base, "n", "x + 1", "x + 2"), (base, "m", "K = 1", "K = 2"), (split, "o", "n.helper(x)", "n.helper(x) * 2"),
          (split, "o", "class P:", "class P(int):"))} | {text_key_of({k: v.replace("helper", "aided") for k, v in base.items()})}))
twins = {"m": "import n\ndef f():\n    return 1\ndef scan():\n    return f() + n.f()\n", "n": "def f():\n    return 1\n"}
check("text_key: two modules' definitions of one name both count: alike, they are not one; each one's edit moves it", 4,
      len({text_key_of(twins), text_key_of({**twins, "n": ""}), text_key_of({**twins, "n": twins["n"].replace("1", "2")}),
           text_key_of({**twins, "m": twins["m"].replace("return 1", "return 3")})}))
sized = {f"{m}.{d}" for m, d in code_reach.reach("file_archive_org_puzzles", f.SCAN_ROOTS)}
narrow = {f"{m}.{d}" for m, d in code_reach.reach("file_archive_org_puzzles", f.SCAN_ROOTS,
                                                  opaque=code_reach.TRANSPORT + code_reach.SIZING)}
check("scan() reaches each thread-pool sizing definition, and its key leaves them out: a thread cap rescans nothing",
      (set(code_reach.SIZING), set(), True),
      (set(code_reach.SIZING) & sized, set(code_reach.SIZING) & narrow, f.sized_scan_key() != f.scan_key()))
# Each paper's scan key covers the shared scan code and its own definition
# only: adding a paper (and listing it in the tables) or changing one moves
# that paper's key and no other, so it never re-scans the corpus; a change
# to the shared scan code moves every key.
src, papers = Path("file_archive_org_puzzles.py").read_text(), Path("fa_papers.py").read_text()
opaque = code_reach.TRANSPORT + code_reach.SIZING
keys = f.scan_keys(opaque)
added = papers.replace('''TELEGRAPH = Paper("telegraph", "telegraph", re.compile(r"(?:TheDaily|Sunday)Telegraph(19\\d\\d)UKEnglish$"),
                  "Telegraph cryptic crossword No {:,}", telegraph_expected_number, telegraph_headings, margin=15,''',
                    '''TELEGRAPH = Paper("telegraph", "telegraph", re.compile(r"(?:TheDaily|Sunday)Telegraph(19\\d\\d)UKEnglish$"),
                  "Telegraph cryptic crossword No {:,}", telegraph_expected_number, telegraph_headings, margin=16,''')
added = added.replace("FILERS = {**PAPERS, ", "NEWP = Paper('newp', 'newp', re.compile('NewP$'), "
                      "'New No {:,}', expected_number, ft_headings)\nFILERS = {**PAPERS, NEWP.key: NEWP, ")
moved = f.scan_keys(opaque, {"fa_papers": added})
shared = f.scan_keys(opaque, {"file_archive_org_puzzles": src.replace(
    "    if paper is TIMES and not found[\"puzzles\"]:", "    if paper is TIMES and not found[\"puzzles\"] and leaves:")})
check("adding a paper and changing another moves only the changed one's scan key; the new one gets its own",
      (added != papers, {"TELEGRAPH"}, True),
      (added.count("NEWP") == 3, {k for k in keys if moved[k] != keys[k]}, "NEWP" in moved and moved["NEWP"] not in keys.values()))
check("(mirror) a change to the shared scan code moves every paper's scan key",
      set(keys), {k for k in keys if shared[k] != keys[k]})
check("a paper's scan key is its own: no two papers share one; scan_key() is the Times's",
      (len(keys), keys["TIMES"], keys["GALE_TELEGRAPH"]),
      (len(set(keys.values())), f.scan_key(), f.scan_key(f.GALE_TELEGRAPH)))
print(f"test_scan_keys: {len(fails)} FAILED" if fails else "test_scan_keys: all passed")
sys.exit(1 if fails else 0)
