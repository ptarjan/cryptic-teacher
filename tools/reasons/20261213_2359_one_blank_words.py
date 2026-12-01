"""ONE_BLANK_WORDS (fa.capital_held in shared_printed; fa.split_glued_line's short runs, GLUED_SHORT; r346 clusters "blanks(1): '..': a
capital inside a word", "no other reading has '..'", "'..': not a word" across every Gale paper: 223 open rows; read-time, scan keys and
solution_key unchanged).
Tally (blank words of the 223 rows' last verdicts, 230 lights): "no other reading has" ~105 (Times 38, Sunday Telegraph 34, Independent 23, FT 14,
others), "not a word" ~75, "a capital inside a word" ~35, "both read, not a word" ~40 across them. By what the word is: (1) a clue's last
word or two that another reading lost with its line ("Tax", "Manchester", "A", "the", "Took"): the clue's list reader alone has it,
left for the VLM; (2) OCR glue, words run together with no mark ("totheland", "earntfrom", "ofdrinks", "orwatch", "cangothroughit",
"condescendtoinvader", "deferenceinparticular", "Heartyparts"): ~35; (3) a real term with capitals the lexicon lacks ("pH" x6, "PhD" x4,
"MoD", "MiG", "IoW", "PoW", "ChildLine", "MySpace", "AutoMint"): ~20, the rest of the capital class glued runs ("TheycloseMadejskiStadium")
or OCR noise capitals ("pAroduction", "viFMii", "EnD"); (4) a rare word or name ("selenonauts", "filiophobe", "contravener", "mellitus",
"brekker", "creetur", "Shuh-shuh-gah", "linguae"): ~15, only the print can say; (5) truncated halves and garbage ("ng", "tle", "andch", "dyy").
Rules (every paper, no year gate; the 2-reader rule is kept: each takes a second reader's agreement):
CAPITAL_HELD: a token suspect() flags only for a capital inside it that is a term's spelling (every piece cut before a capital after a small
letter is a listed word, or under three letters) and that every reading holding the clue (two at least) prints with the very same
capitals is the print's; a glued run or one reader's noise capital is not.
GLUED_SHORT: split_glued_line's glued-run floor (12 letters, parted at another reader's word breaks, GLUED_ALIKE alike) now reaches runs of six
letters and more that are no word, parted only where every part is a listed word of two letters or more; the read is kept only if
crop_window.score reads better, so a filed page cannot read worse.
Not mended: class (1) and (4) (a vote needs a reader that has the word; a rare word needs a crop re-OCR or the VLM's strip).
Due: a Gale row read before the cutoff, no older specific reason, last verdict not refused, one to three blank lights one of which is a
capital-term token or a glued-looking token (a lower-case run of six letters or more, no word, that splits into listed words)."""
import ast
import re

from fix_reasons import Reason

TEXT = "Gale page with a light blank for a term's capitals or a short run of words, both read since with a second reader's agreement"
REREAD = "2026-11-19T23:59:00+00:00"  # placeholder: the lander stamps the push minute (UTC)


def _token(why):
    m = re.match(r"(?:both read |no other reading has )?(['\"].*?['\"])(?:: | ?,|$)", str(why))
    if not m:
        return None
    try:
        t = ast.literal_eval(m.group(1))
    except (ValueError, SyntaxError):
        return None
    return t if isinstance(t, str) else None


def _splits(letters, is_word):
    """Whether `letters` parts into two to four listed words of two letters or more."""
    def go(rest, n):
        if not rest:
            return True
        return n < 4 and any(is_word(rest[:i]) and go(rest[i:], n + 1) for i in range(2, len(rest) + 1))
    return any(is_word(letters[:i]) and go(letters[i:], 2) for i in range(2, len(letters) - 1))


def due(row):
    import file_archive_org_puzzles as fa
    import ocr_clues
    rel = str((row or {}).get("edition") or "")
    if not rel.startswith("Gale") or "inputs" not in row or not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    if fa.specific_fix_reason(row):
        return False  # an older, specific reason makes the row due: it keeps the row and its rank
    verdicts = row.get("verdicts") or ()
    if not verdicts:
        return False
    v = verdicts[-1]
    blank = v.get("blank")
    if v.get("refused") or v.get("skip") or not isinstance(blank, dict) or not 1 <= len(blank) <= 3:
        return False
    for why in blank.values():
        tok = _token(why)
        if not tok:
            continue
        if str(why).endswith("a capital inside a word") and fa.capital_term(tok):
            return True
        core = tok.strip(ocr_clues.EDGE)
        if re.fullmatch(r"[a-z]{6,}", core.lower()) and not ocr_clues.is_word(core.lower()) \
                and _splits(core.lower(), ocr_clues.is_word):
            return True
    return False


REASON = Reason(TEXT, rank=2, unfiled_first=True, newest_landed=True, blanket=True, kept=True, due=due)
