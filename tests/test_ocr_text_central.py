#!/usr/bin/env python3
"""Guard: OCR / text fixes live in the central modules, never in a per-source
reader or fetcher. See docs/OCR.md "One home for text fixes".

    python3 tests/test_ocr_text_central.py

An OCR / text fix is a rewrite of clue, heading, preamble or count text that
undoes damage done by the print, the scan, the OCR engine, the PDF or the page
encoding. This test finds one by what it is made of, whatever it is called, in
every tools/*.py that is not a central module (CENTRAL below):

  1. translate / maketrans: a character-for-character table;
  2. a sub / subn / replace whose string argument holds a typographic mark an
     OCR or encoding gives (dashes, curly quotes, ellipsis, ligatures, Mac
     Roman punctuation): dash, quote and ellipsis normalisation;
  3. a regex character class holding a letter-for-digit confusion
     ([|lI], [1l], [O0], ...): l/1/I/|/O/0 tables;
  4. a dict or str of single characters mapping to single characters, three or
     more of them: a confusion table.

Legitimate per-source code (page layout, finding the puzzle page, grid
geometry, HTML parsing, URL logic) holds none of these. A hit that is not a
text fix (a comparison key, a search index) is listed in ALLOWED with a reason;
a fix goes into tools/clue_text.py (or quotes.py, dashes.py, enumeration.py)
where every source gets it. The test fails with the file, line and call.
"""
import _path  # puts tools/ on sys.path
import ast
import re
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent.parent / "tools"

#: The modules that own text fixes: these may do anything.
CENTRAL = {
    "clue_text.py": "the one pipeline: headings, counts, numbering, see/run-on repair",
    "clue_repair.py": "list repair from voting readings",
    "ocr_clues.py": "the OCR readers and their vote",
    "quotes.py": "quote, ligature and apostrophe normalisation",
    "dashes.py": "dash normalisation",
    "enumeration.py": "enumeration/count text and space collapsing",
    "punctuation.py": "clue punctuation",
    "leading_quote.py": "a clue's opening quote",
    "vlm_reader.py": "the VLM reader",
}

#: (file, enclosing function) -> why a hit there is not an OCR/text fix.
#: Keep it short: a real text fix moves to clue_text.py instead of landing here.
ALLOWED = {
    ("file_typed_pages.py", "<module>"): "LOWERED: a figure printed under the line and the one typed on it, folded to compare two typings of one print",
    ("file_typed_pages.py", "squashed"): "comparison key: the letters and digits two typings share, a figure under the line as one on it; never written back",
    ("file_typed_pages.py", "lowered_as_typed"): "comparison key: whether two typings have the same figures; what it gives back is one reader's own characters",
    ("file_typed_pages.py", "columns_of"): "the marks a reader drew a diagram's bars with, as the letters a puzzle's `bars` hold; no text of a source",
    ("source_rows.py", "punctuated"): "builds the squares of a `punctuationSquares` answer, one mark a square; answers, not clue text",
    ("printed_blanks.py", "place"): "comparison key: whether the clue with its blank put back differs from the filed one in anything but dashes and spaces; never written back",
    ("file_typed_pages.py", "marked_by_two"): "comparison key: whether a closer look read the same words, dashes and quotes alike; only its stars are set, into the typed text as it stands",
    ("lettered_pages.py", "signs"): "comparison key: whether two readers typed the signs of a sum alike, a minus of any length; never written back",
    ("mend_run_on_clues.py", "mend_range"): "finds where a clue's own count ends in an OCR run-on by trimming debris after the ')' off a head slice; it only sets the cut offset, the clue text is cleaned by clue_text",
    ("definitions.py", "<module>"): "LOOKALIKES: one-to-one quote/dash fold so a model-typed definition can be found in the clue at the same offsets; a comparison key, never written back",
    ("definitions.py", "respell"): "folds both sides with LOOKALIKES to find a span in the clue, returns the clue's own characters; never written back",
    ("definitions.py", "near_run"): "LOOKALIKES comparison key for locating a near-matching run of clue words",
    ("definitions.py", "_with_edges"): "LOOKALIKES comparison key when widening a span to the clue's punctuation",
    ("definitions.py", "damaged_run"): "LOOKALIKES comparison key when matching a quote that skips a word",
    ("definitions.py", "nearest_span"): "LOOKALIKES comparison key when finding the clue run nearest a quote, for the refusal hint only; never written back",
    ("file_cryptonite.py", "mend_clue"): "restores characters Cryptonite lost to U+FFFD (cp1252 read as UTF-8); a source-encoding repair, not OCR normalisation",
    ("gale_listener.py", "lookalike"): "Greek-to-Latin comparison key between two readings; never written back",
    ("gale_listener.py", "<module>"): "the LOOKALIKE comparison table lookalike() uses",
    ("file_archive_org_puzzles.py", "<module>"): "HEADING_DIGITS: a heading's misread figures for its puzzle number (int), never clue text",
    ("fa_titles.py", "<module>"): "FIGURE_LIKE: the figures cited_figures_agree compares, a heading's misread digits; never clue text",
    ("fa_titles.py", "cited_figures_agree"): "comparison key: a heading's misread figures against the cited puzzle number; never written back",
    ("fa_clues.py", "alike_word"): "comparison key: whether a reread and an OCR reader differ in no more than lookalikes; the text kept is the reread's own, never the folded one",
    ("apply_solution.py", "_fold"): "folds an answer to a lookup key (definitions.LOOKALIKES); answers, not clue text",
    ("ctc_transcripts.py", "norm"): "word key for matching transcript words; never written back",
    ("fetch_abbreviations.py", "expansions"): "HTML parsing: drops bracketed/quoted notes round an abbreviation's meanings",
    ("puzzle_io.py", "separators"): "a format string's apostrophe, not clue text",
    ("ft_pdf_puzzles.py", "parse_clues"): "possessive 's stripped to compare words for a layout test",
    ("genius_puzzles.py", "read_pdf"): "layout: drops the numbers of a jigsaw's alphabetical list from its preamble",
    ("gale_tls_read.py", "dashed_affix"): "Gale TLS only: a quotation's blanked-answer dash set back before a lone s/d, kept only when ocr_clues.suspect flags fewer words; in a central module it would move every paper's scan key",
    ("file_trove_puzzles.py", "furniture"): "strips the scan's stray marks off a head line's edges to tell a title or byline from a note; a classification key, never written back (head_note keeps the raw lines)",
    ("parse_bigdave44.py", "rendered_lines"): "HTML parsing: writes the blog's answer separator, not repairing text",
}

CONFUSION_CLASS = re.compile(r"\[[^\]]*(?:1l|l1|0O|O0|Il|lI|1I|I1|\|[lI1])[^\]]*\]")
#: Typographic marks an OCR, a PDF or an encoding puts in text.
MARKS = re.compile("[‐-―‘-‟…−­ﬀ-ﬆ"
                   "ÕÔÒÓÐÑ«»‚„]")
CALLS = {"sub", "subn", "replace"}


def literals(node):
    return "".join(n.value for n in ast.walk(node) if isinstance(n, ast.Constant) and isinstance(n.value, str))


def scopes(tree):
    """Each node with the name of the function it sits in ("<module>" at top)."""
    out = {}

    def walk(node, where):
        for child in ast.iter_child_nodes(node):
            w = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else where
            out[child] = w
            walk(child, w)
    walk(tree, "<module>")
    return out


def hits(src):
    tree = ast.parse(src)
    where = scopes(tree)
    found = []
    for n in ast.walk(tree):
        why = None
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute):
            lits = literals(n)
            if n.func.attr in ("translate", "maketrans"):
                why = f"{n.func.attr}: a character table"
            elif n.func.attr in CALLS and MARKS.search(lits):
                why = "dash/quote/ellipsis/ligature normalisation"
            elif n.func.attr in CALLS and CONFUSION_CLASS.search(lits):
                why = "letter-for-digit confusion class"
            elif n.func.attr == "replace" and len(n.args) >= 2 and all(
                    isinstance(a, ast.Constant) and isinstance(a.value, str) and len(a.value) == 1 for a in n.args[:2]
            ) and {a.value.isdigit() for a in n.args[:2]} == {True, False} and any(
                    a.value in "lIO|SZBoq" for a in n.args[:2]):
                why = "a letter replaced by a lookalike digit (or back)"
        elif isinstance(n, ast.Dict) and len(n.keys) >= 3 and all(
                isinstance(k, ast.Constant) and isinstance(k.value, str) and len(k.value) == 1
                and isinstance(v, ast.Constant) and isinstance(v.value, str) and len(v.value) == 1
                for k, v in zip(n.keys, n.values)):
            why = "a table of single characters to single characters"
        if why:
            seg = (ast.get_source_segment(src, n) or "").replace("\n", " ")[:90]
            found.append((n.lineno, where.get(n, "<module>"), why, seg))
    return found


#: A module is a source reader when its name says it fetches, files or parses a
#: paper's puzzles, or when it imports an OCR / PDF / image library or the OCR
#: readers: that catches a new reader under any name.
READER_NAME = re.compile(r"(puzzle_io|puzzle_write|source_rows|group_repair|shims|fetch_|file_|parse_|.*_puzzles|privateeye_|andlit_|gale_|archive_org_|ft_|ctc_|trove_|"
                         r"cyclops_|listener_|scan_|train_|clues_only|apply_solution|acquire_|book_|recover_)")
READER_IMPORT = {"ocr_clues", "pypdf", "pdfplumber", "fitz", "pytesseract", "rapidocr_onnxruntime", "PIL", "cv2"}


def imports(tree):
    names = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            names |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module:
            names.add(n.module.split(".")[0])
    return names


def is_reader(stem, src):
    return bool(READER_NAME.match(stem)) or bool(imports(ast.parse(src)) & READER_IMPORT)


def unlisted(name, src):
    """(the hits of tools/<name>, whose text is `src`, that ALLOWED does not list; the ALLOWED keys its
    other hits use)."""
    bad, used = [], set()
    if name.startswith("test_") or name in CENTRAL or not is_reader(name.removesuffix(".py"), src):
        return bad, used
    for line, fn, why, seg in hits(src):
        if (name, fn) in ALLOWED:
            used.add((name, fn))
        else:
            bad.append(f"tools/{name}:{line} in {fn}(): {why}: {seg}")
    return bad, used


def violations():
    bad, used = [], set()
    for path in sorted(TOOLS.glob("*.py")):
        found, listed = unlisted(path.name, path.read_text(encoding="utf-8"))
        bad += found
        used |= listed
    return bad, used


def main():
    bad, used = violations()
    stale = sorted(set(ALLOWED) - used)
    missing = sorted(f for f in CENTRAL if not (TOOLS / f).exists())
    if bad or stale or missing:
        for b in bad:
            print("FAIL", b)
        if bad:
            print("\nDecide what each hit does to text:\n"
                  "  - it UNDOES damage a print, scan, OCR engine, PDF or encoding did to a source's"
                  " text (fixes a misread dash, quote, digit, ligature): move it into tools/clue_text.py"
                  " (or quotes.py, dashes.py, enumeration.py) with a test in tests/test_clue_text.py,"
                  " and call it from the reader, so every source gets it;\n"
                  "  - it MAKES typography for output, or builds a comparison/search key, and is never"
                  " reading damage back out of a source (a typesetter turning straight quotes curly, a"
                  " lookalike fold used to find a span): add the line below to ALLOWED in"
                  " tests/test_ocr_text_central.py, with a reason saying which.\n"
                  "Paste-ready ALLOWED lines for the hits above:")
            for key in sorted({(re.match(r"tools/([^:]+):\d+ in (.+)\(\):", b).group(1),
                                re.match(r"tools/([^:]+):\d+ in (.+)\(\):", b).group(2)) for b in bad}):
                print(f'    ("{key[0]}", "{key[1]}"): "<why this is typography or a key, not an OCR fix>",')
        for s in stale:
            print("FAIL stale ALLOWED entry (no hit there any more, remove it):", s)
        for m in missing:
            print("FAIL CENTRAL names a module that is gone:", m)
        return 1
    print(f"ok   no OCR/text fix outside the {len(CENTRAL)} central modules ({len(ALLOWED)} allowed non-fixes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
