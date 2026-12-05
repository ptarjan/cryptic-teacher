"""TELE_PAIR_HEADS (fa.tele_pair_heads, quick_lists): 87 filed Gale Telegraph (47: 1965-76 and 1999-10..2000-11) and Sunday
Telegraph (40: 441, 1787-2049) puzzles hold the Quick's clues on the cryptic's grid, and the pages the write-time refusal
(concise_gale, 57971b0bcf) turned away as "quick-set". The scan's title box is the Quick's ACROSS (grid-first windows round
the Quick's grid; the cryptic's "Crossword No N" row outside them), so the read took the Quick's grid and lists; the cryptic's
own ACROSS/DOWN pair over the Quick's caption is now the heading of the "numbered" window, and quick_held lets a cryptic
reading replace a held list of one direction. Due: a Gale Telegraph or Sunday Telegraph row read before the stamp whose verdict
was refused "quick-set" or whose filed puzzle's list is the Quick's."""
from fix_reasons import Reason

TEXT = "a Gale Telegraph or Sunday Telegraph page filed with (or refused for) the Quick's clue list, the cryptic's own clue columns read since"
REREAD = "2026-12-05T15:25:00+00:00"


#: The 87 filed puzzles whose clue list was the Quick's (concise_gale's test over every filed Telegraph and Sunday Telegraph file, 12-05).
HELD = frozenset((
    'telegraph-14568', 'telegraph-14358', 'telegraph-14603', 'telegraph-13986',
    'telegraph-13971', 'telegraph-14745', 'telegraph-14896', 'telegraph-14644',
    'telegraph-14843', 'telegraph-14819', 'telegraph-14645', 'telegraph-14806',
    'telegraph-22973', 'telegraph-22997', 'telegraph-22979', 'telegraph-22931',
    'telegraph-22936', 'telegraph-22930', 'telegraph-23057', 'telegraph-23098',
    'telegraph-23279', 'telegraph-23254', 'telegraph-23201', 'telegraph-23050',
    'telegraph-23009', 'telegraph-23007', 'telegraph-23036', 'telegraph-23090',
    'telegraph-23015', 'telegraph-23006', 'telegraph-23211', 'telegraph-23175',
    'telegraph-23151', 'telegraph-23193', 'telegraph-23026', 'telegraph-15833',
    'telegraph-15378', 'telegraph-14109', 'telegraph-21515', 'telegraph-12853',
    'telegraph-12845', 'telegraph-12824', 'telegraph-13182', 'telegraph-13217',
    'telegraph-13282', 'telegraph-12277', 'telegraph-13621', 'sundaytel-1947',
    'sundaytel-1911', 'sundaytel-1918', 'sundaytel-1914', 'sundaytel-1932',
    'sundaytel-1987', 'sundaytel-1962', 'sundaytel-1967', 'sundaytel-1999',
    'sundaytel-1976', 'sundaytel-1991', 'sundaytel-1970', 'sundaytel-1986',
    'sundaytel-1880', 'sundaytel-1878', 'sundaytel-1885', 'sundaytel-1888',
    'sundaytel-1889', 'sundaytel-1876', 'sundaytel-1886', 'sundaytel-1884',
    'sundaytel-1858', 'sundaytel-2049', 'sundaytel-1819', 'sundaytel-1836',
    'sundaytel-1804', 'sundaytel-1833', 'sundaytel-1809', 'sundaytel-1825',
    'sundaytel-1807', 'sundaytel-1830', 'sundaytel-1847', 'sundaytel-1821',
    'sundaytel-1846', 'sundaytel-1820', 'sundaytel-1803', 'sundaytel-1812',
    'sundaytel-1787', 'sundaytel-1800', 'sundaytel-441'))


def due(row):
    """A Gale Telegraph or Sunday Telegraph row read before REREAD with a verdict refused "quick-set" or on one of HELD."""
    rel = row.get("edition") or ""
    if not (rel.startswith("GaleTelegraph") or rel.startswith("GaleSundayTelegraph")) or "inputs" not in row:
        return False
    import file_archive_org_puzzles as fa
    if not fa.scan_queue.read_before(row, fa.scan_queue.when(REREAD)):
        return False
    return any(v.get("cause") == "quick-set" or v.get("id") in HELD for v in row.get("verdicts") or ())


REASON = Reason(TEXT, rank=2, fix_landed=True, kept=True, due=due)
