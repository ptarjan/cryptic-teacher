"""An answer read off the printed solution's cells, light by light: a word one letter off, shifted, crossed out or split, put
right by the lexicon, the crossings, the linked lights and the clue's own count, and which lights stay unsure.

Split off tools/file_archive_org_puzzles.py ("an edition") unchanged, which imports every name back. Nothing here imports it. A
test that patches a name moved here patches it here: the functions beside it look it up in this module.
"""
import collections
import copy
import datetime
import itertools
import math
import re
from pathlib import Path

import edition_commit
import provenance
import puzzle_schema
import trove_solution_ocr
import vlm_reader as vlm
from fa_titles import entry_cells
from groups import cells, entry_id

TOOL = edition_commit.TOOL
#: The prompt of the VLM's one ask about a light the solution grid's cells left unread.
SOLUTION_PROMPT = Path(__file__).resolve().parent / "vlm_solution_prompt.md"

#: The least probability the cell classifier gives each letter of a word the VLM names. The VLM
#: reads a strip of squares as a word it expects: PLAT for FLAT (the classifier gave P 0.0004),
#: BISCUITS for BESOUGHT (0.0); the 17 it read right gave every letter 0.0078 or more.
VLM_FLOOR = trove_solution_ocr.CLASS_FLOOR

#: How likely the cell classifier must read each letter of a VLM word no list holds (vlm_word's
#: unlisted_word): the VLM and the classifier then both read the name. The VLM's wrong unlisted
#: words on 1940s-50s Times strips (STROGONOFF, MADITANA, BAROSMIA) each had a letter at 0.38 or
#: less; its right ones (PERSHORE, HARPAGON, DUNVEGAN, SPENNYMOOR) read every letter at 0.7+.
VLM_UNLISTED_TOP = 0.7

#: A VLM word with VLM_ALONE_OPEN or more open cells (no crossing holds them) the classifier reads
#: every one of under VLM_ALONE_P is the VLM's read alone: refused. 10-26, a 3-5-short 1993 Times grid:
#: RUMPLE for RUMPUS ("Strange cat lost tail in brawl", ?U????, its five open letters at 0.01-0.38);
#: none of 99 VLM words vlm_word took that were right (56 known lights held out, 43 last lights of
#: 1-2-short grids) was so (THESIS's 3 of 4 the most).
VLM_ALONE_OPEN, VLM_ALONE_P = 3, 0.5
#: long_word: the fewest letters of a light whose VLM reply it takes, and how much likelier (log odds over the
#: open cells) the classifier must read the reply than every other listed word the crossings leave.
LONG_MIN = 7
LONG_MARGIN = math.log(4)


def long_word(reply, pattern, sizes, probs):
    """The VLM's `reply` as read for a light of LONG_MIN+ letters whose crossings give `pattern`, where it agrees
    with every crossing, has no "?", each piece of `sizes` is listed and some print vouches for it
    (trove_solution_ocr.corpus_words, filed_words), and of every listed word of the light's length the crossings
    leave (trove_solution_ocr.listed_of, pieces listed) the cell classifier (`probs`, one list of 26 a cell) reads
    it likeliest over the open cells by LONG_MARGIN; never the VLM's read alone (VLM_ALONE_OPEN, VLM_ALONE_P);
    else None. floor_word judges a reply with a letter under VLM_FLOOR piece by piece and wants FLOOR_MARGIN:
    a phrase's piece alone has rivals the whole light has not (ROOTS/RYOTS of GRASSROOTS by 0.9, the light by
    21.7; WEIGHTS of PAPERWEIGHTS, RUSSIAN/ORARIAN of RUSSIAN ROULETTE), a place a surname list holds is refused
    (HUNGERFORD), and two faint letters refuse it (STAGNANT). 10-27 08:30Z, cached strip replies on blank lights
    of 1,552 unplanned 1-5-short Times grids every other mend refuses: 242 listed vouched replies fit every
    crossing; 42 are the classifier's likeliest listed word by log 2. Through checked_answers long_word gives 36
    words, 35 kept, 7 puzzles whole, each right by its clue (GRASSROOTS, PAPERWEIGHTS, HUNGERFORD, ROCK SALMON,
    GINGER BEER, LIFE PEERS, TRUMPED UP, TIME-LAPSE, MODESTINE, FREEFALL, HARD LUCK, METHANE, RUSSIAN ROULETTE,
    PENNY-PINCHER, GARDEN OF EDEN, SHREWSBURY, LAND FORCE, NEAR THING, OPERATOR, CAPTIOUS, PRODIGY, OIL WELL,
    HORIZON, CARAVAGGIO, RED PEPPER, OFF THE PEG, STAGNANT, DECARBONISATION, TOMBSTONE, HANGING GARDENS, APRIL
    SHOWERS, EXERCISE BOOK, CONJURING TRICK, WINSOME, OLD WIVES; DANCERS dropped uncrossed). The wrong are under
    the margin (KILOMETER for NILOMETER 1.1, DETECTABLE for DELECTABLE 0.2), short (LUNAR for LONER, TRIPPE for
    GRIPPE, BLECH for BEECH, CUBER), or a filed phrase the classifier spells (CHILD LIFE for CHILD WIFE)
    (LONG_FLOOR)."""
    t = trove_solution_ocr
    lines = (reply or "").strip().splitlines()
    if not lines or "?" in lines[0]:
        return None
    word = re.sub(r"[^A-Za-z]", "", lines[0]).upper()
    n = len(pattern)
    if n < LONG_MIN or len(word) != n or probs is None or len(probs) != n:
        return None
    if any(p != "?" and p != ch for p, ch in zip(pattern, word)) or not _pieces_listed(word, sizes):
        return None
    if not any(word in v for v in (t.corpus_words(), t.filed_words())):
        return None
    opened = [i for i, p in enumerate(pattern) if p == "?"]
    if not opened:
        return None
    try:
        cells = [[float(x) for x in probs[i]] for i in opened]
    except (IndexError, TypeError, ValueError):  # a cell with no 26 probabilities
        return None
    if any(len(cell) != len(t.AZ) for cell in cells):
        return None
    mine = [cell[t.AZ.index(word[i])] for cell, i in zip(cells, opened)]
    if len(opened) >= VLM_ALONE_OPEN and all(x < VLM_ALONE_P for x in mine):
        return None
    import numpy as np
    ws, arr = t.listed_of(n)
    ok = np.ones(len(ws), bool)
    for i, ch in enumerate(pattern):
        if ch != "?":
            ok &= arr[:, i] == t.AZ.index(ch)
    idx = np.nonzero(ok)[0]
    lp = np.log(np.maximum(np.array(cells, float), 1e-6))
    score = lp[np.arange(len(opened)), arr[idx][:, opened].astype(int)].sum(1)
    best = sum(math.log(max(x, 1e-6)) for x in mine)
    # Every other listed word within LONG_MARGIN of the reply (or likelier) refuses it.
    if any(ws[i] != word and _pieces_listed(ws[i], sizes) for i, s in zip(idx, score) if s > best - LONG_MARGIN):
        return None
    # So does an answer some print vouches for that no whole-light list holds: the reply with an open letter the
    # classifier reads otherwise put to its letter, or the classifier's own spelling (CHILD WIFE, Dora, its W at
    # 0.998, over the VLM's CHILD LIFE). Only a vouched one: such a swap spells listed pieces often (LIFE PEEDS,
    # GINSER BEER, FENNY PINCHER, OLD WINES), none a print's answer.
    top = [t.AZ[max(range(len(t.AZ)), key=cell.__getitem__)] for cell in cells]
    rivals = {word[:i] + ch + word[i + 1:] for i, ch in zip(opened, top) if ch != word[i]}
    own = list(word)
    for i, ch in zip(opened, top):
        own[i] = ch
    rivals.add("".join(own))
    if any(w != word and any(w in v for v in (t.corpus_words(), t.filed_words())) for w in rivals):
        return None
    return word


#: shifted_word: how likely the cell classifier must read the letter a mend adds where it reads another likelier.
SHIFT_ADDED_P = 0.25


def shifted_word(reply, pattern, sizes, probs):
    """The VLM's `reply`, one letter longer or shorter than the light whose crossings give `pattern`, mended by
    dropping one of its letters or adding one, to the word the cell classifier (`probs`, one list of 26 a cell)
    reads: agreeing with every crossing, each piece of `sizes` listed (_pieces_listed), the classifier's likeliest
    letter in every open cell (but the one a mend adds, read SHIFT_ADDED_P or more where another is likelier),
    the one such mend; a one-piece word only where some print vouches for it (trove_solution_ocr.corpus_words,
    filed_words); never the VLM's read alone (VLM_ALONE_OPEN, VLM_ALONE_P); else None. near_word mends only to
    the one word of the light's whole-word list (no phrase: ROUGE ET NOIR, BOBTAIL NAG) and never a listed reply
    (SPARED, LOTUS, ASSESS, DISCOVER); the VLM reads a faint strip's squares one too many or few on a phrase's
    doubled or dropped letter (RANTFINE for RAN IT FINE, TOPRESSED for TOP-DRESSED, BOTAILNAG, FIGUREDASS,
    BASRELIEF for BASS RELIEF, QUEENBEE). 10-27 10:00Z, cached strip replies on blank lights of the 1,577 reasonless
    1-5-short Times grids, 456 a letter long or short every other mend refuses: 21 so mended, each right by its
    clue (RAN IT FINE, SPARRED, TOP-DRESSED, CUTS NO ICE, DIVES, DOLLY GRAY, DISH COVER, BASS RELIEF, SELF-BINDER,
    FIGURED BASS, BHANG, QUEEN BEES, GAFFER, BOBTAIL NAG, AIX-LES-BAINS, UNDER THE RED ROBE, LOTS, AUBERGINES,
    SECOND LESSON, and on an added letter the classifier reads second, THE GOLDEN FLEECE, DEAD OF NIGHT); the
    one wrong the classifier also reads is a one-piece word no print vouches for (GUAY for QUAY), and where a
    letter of the VLM's own the classifier reads otherwise the mend goes wrong (ANUS for ONUS, BASS for PASS,
    BALING for PALING, OFFISH for UFFISH) (SHIFTED_WORD)."""
    t = trove_solution_ocr
    lines = (reply or "").strip().splitlines()
    word = re.sub(r"[^A-Za-z?]", "", lines[0]).upper() if lines else ""
    n = len(pattern)
    if not word.isalpha() or abs(len(word) - n) != 1 or probs is None or len(probs) != n:
        return None
    opened = [i for i, p in enumerate(pattern) if p == "?"]
    if not opened:
        return None
    try:
        cells = {i: [float(x) for x in probs[i]] for i in opened}
    except (IndexError, TypeError, ValueError):  # a cell with no 26 probabilities
        return None
    if any(len(cell) != len(t.AZ) for cell in cells.values()):
        return None
    top = {i: t.AZ[max(range(len(t.AZ)), key=cells[i].__getitem__)] for i in opened}
    mends = set()
    if len(word) < n:
        for j in range(n):
            for ch in (t.AZ if pattern[j] == "?" else pattern[j]):
                mends.add(word[:j] + ch + word[j:])
    else:
        mends = {word[:j] + word[j + 1:] for j in range(len(word))}
    clean, loose = set(), set()
    for w in mends:
        if any(p != "?" and p != ch for p, ch in zip(pattern, w)) or not _pieces_listed(w, sizes):
            continue
        off = [i for i in opened if top[i] != w[i]]
        if not off:
            clean.add(w)
            continue
        added = {j for j in range(n) if len(word) < n and w[:j] + w[j + 1:] == word}
        if len(off) == 1 and off[0] in added and cells[off[0]][t.AZ.index(w[off[0]])] >= SHIFT_ADDED_P:
            loose.add(w)
    got = clean or loose
    if len(got) != 1:
        return None
    w = next(iter(got))
    if len(opened) >= VLM_ALONE_OPEN and all(cells[i][t.AZ.index(w[i])] < VLM_ALONE_P for i in opened):
        return None
    if len(sizes) < 2 and not any(w in v for v in (t.corpus_words(), t.filed_words())):
        return None
    return w


#: filed_word: the fewest letters of a reply another puzzle's filed answer vouches for.
FILED_MIN = 4


def filed_word(reply, pattern, sizes, probs):
    """The VLM's `reply` as read for a light whose crossings give `pattern`, where it is no listed word (a
    piece of `sizes` unlisted) but another puzzle's filed answer (trove_solution_ocr.filed_words: an OCR'd
    grid's, a model's, a typed one's); else None. The reply is FILED_MIN+ letters, the light's length, with no
    "?", agreeing with every crossing; the cell classifier (`probs`, one list of 26 a cell) gives its letter
    VLM_FLOOR or more in every open cell, and not under VLM_ALONE_P in all of VLM_ALONE_OPEN+ of them (the
    VLM alone). Three reads apart (the VLM's strip, the classifier's cells, another print's grid) spell the
    same name: the names unlisted_word refuses for a dictionary word one open letter off (ANNAM/ANNUM,
    THIERS/TRIERS, CLACTON/CLAPTON) or a faint letter (QUILP, RAREE, HELSTON, MADINGLEY, BRIGHOUSE), which
    the Times set again and again. 10-27 06:00Z, cached strip replies every other mend refuses on blank
    lights of Times grids left 1-5 short: 54 so filed elsewhere, each right by its clue (HERTFORD, ETAPLES,
    BARKIS, MABUSE, LUNARIA, PSKOV, OXTED, WEGG, ROSTAND, LAVATER, ITYS, IRUN, ABANA, TWENTYFOURMO, ST
    MARTINS SUMMER...). Of the 113 such replies refused for a dictionary word one letter off, the 16 wrong
    (TINEE, FLAA, KYDE, PLETITUDE, OUTDAGE, CHEAR, ELINT, BECANTED, MUNGO PAPK...) are none of them filed
    anywhere (FILED_NAME)."""
    t = trove_solution_ocr
    lines = (reply or "").strip().splitlines()
    if not lines or "?" in lines[0]:
        return None
    word = re.sub(r"[^A-Za-z]", "", lines[0]).upper()
    n = len(pattern)
    if n < FILED_MIN or len(word) != n or len(probs or ()) != n \
            or any(p != "?" and p != ch for p, ch in zip(pattern, word)):
        return None
    if _pieces_listed(word, sizes):
        return None
    try:
        got = [float(probs[i][t.AZ.index(ch)]) for i, (p, ch) in enumerate(zip(pattern, word)) if p == "?"]
    except (IndexError, TypeError, ValueError):  # a cell with no 26 probabilities
        return None
    if any(x < VLM_FLOOR for x in got) or (len(got) >= VLM_ALONE_OPEN and all(x < VLM_ALONE_P for x in got)):
        return None
    return word if word in t.filed_words() else None


#: twice_word: names the VLM's strip reply and the cell classifier's likeliest letters spelled alike, fitting
#: every crossing, on blank lights of two or more separate Times puzzles (cached replies, 10-27 r35), each copy
#: right by its clue; none yet filed anywhere, so filed_word cannot vouch for the first. Built off 2,026
#: refused cached replies on 1-2, 3-5 and 6+ short Times grids (r34 fits.pkl): 19 words so read on 2+ puzzles,
#: 49 lights, none wrong by its clue; the misreads unlisted_word refuses (TINEE, FLAA, KYDE, PLETITUDE, OVSTER,
#: CHEAR, OUTDAGE, BECANTED) are each read on one puzzle only. The VLM alone repeats words (MISCHIEF on five
#: puzzles, the classifier reading other letters each time), so a copy counts only where the classifier agrees.
#: Three-letter ones (MUS, TIB) are left out, as filed_word leaves them (FILED_MIN). Names read twice with the
#: classifier agreeing on one copy only (LAURIER, FONTHILL) are left out too.
TWICE_NAMES = frozenset((
    "ASPERN", "AULIS", "MOMUS", "ASSUR", "CROME", "ILION", "LADIN", "LACIE", "GARGERY", "GLASSE", "MURAT",
    "HATTA", "CLEON", "BIGOD", "LURGAN", "ANCRE", "ARCOT"))


def twice_word(reply, pattern, sizes, probs, enum=None):
    """The VLM's `reply` as read for a light whose crossings give `pattern`, where it is no listed word (a piece of
    `sizes` unlisted) but a name of TWICE_NAMES, read alike by the VLM and the classifier on two or more separate
    puzzles, and the cell classifier (`probs`, one list of 26 a cell) reads it here too: its likeliest letter in
    every open cell the reply's, at VLM_FLOOR or more; else None. FILED_MIN+ letters, the light's length, no "?",
    agreeing with every crossing, counted by the enumeration `enum` where it has numbers. unlisted_word refuses
    these for a dictionary word one open letter off (rival_away: ASPERN/ASPEN, MOMUS/MOMES, LADIN/LADEN), a
    guard that a misread one letter off a word needs, but no misread read alike on two puzzles came up: 10-27
    (r35), cached replies on 1-2-short Times grids, the 129 rival_away refusals hold ~20 misreads, none read
    twice; the 35 still blank lights so taken are each right by their clue (ASPERN "Papers James wrote on", MOMUS "Mocking
    old Greek who returns money order", LADIN "The boy's at home in the language of Romance") (TWICE_READ)."""
    t = trove_solution_ocr
    lines = (reply or "").strip().splitlines()
    if not lines or "?" in lines[0]:
        return None
    word = re.sub(r"[^A-Za-z]", "", lines[0]).upper()
    n = len(pattern)
    if word not in TWICE_NAMES or n < FILED_MIN or len(word) != n or len(probs or ()) != n \
            or any(p != "?" and p != ch for p, ch in zip(pattern, word)):
        return None
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    if parts and sum(parts) != n:
        return None
    if _pieces_listed(word, sizes):
        return None
    try:
        for i, (p, ch) in enumerate(zip(pattern, word)):
            if p != "?":
                continue
            row = [float(x) for x in probs[i]]
            k = t.AZ.index(ch)
            if row[k] < VLM_FLOOR or max(range(26), key=row.__getitem__) != k:
                return None
    except (IndexError, TypeError, ValueError):  # a cell with no 26 probabilities
        return None
    return word


def crossed_word(reply, pattern, probs, enum=None, clue=None):
    """The VLM's `reply` mended to the one crossing letter of `pattern` it reads otherwise, where the cell
    classifier (`probs`, one list of 26 a cell) spells the mend in every cell, crossed and open (its likeliest
    letter each), and some print vouches for it (trove_solution_ocr.corpus_words, filed_words) or clue text
    `clue`'s wordplay spells it (trove_solution_ocr.clue_spells, word_spells: LANCS "Clans come south", STRESA
    "Mixed asters", CAPET hidden in "landscape technique"; no wrong mend is so spelt); else None. The
    reply is FILED_MIN+ letters, the light's length, with no "?", counted by the enumeration `enum` where it has
    numbers. The VLM reads a name as the familiar word a letter off (SCHILL for OCHILL, KILOMETER for NILOMETER,
    CHILTON for CHILLON, BUCOPHALUS) and so clashes the held crossing; swap_word's mend is the same word but wants
    a listed one, and these are names. 10-27 (r41u), cached strip replies on blank lights of 1,889 unplanned
    reasonless 1-5-short Times grids: 508 replies clash one crossing; on 31 the classifier spells the mend in
    every cell, 23 right by clue. The 11 a print vouches for are each right (KOKO, NILOMETER twice, ASTURIAS,
    ASHENDEN, PLASSEY, DIDYMUS, EPIRUS, BUCEPHALUS, CHILLON, AMYAS); every wrong mend is vouched for by none
    (UNDIE, EIREDAMP, ELATTERY, EIDDLES, GUARDIANSMIP, RATESANDTAKES: both readers misread the crossing alike)
    (FORCED_WORD)."""
    t = trove_solution_ocr
    lines = (reply or "").strip().splitlines()
    if not lines or "?" in lines[0]:
        return None
    word = re.sub(r"[^A-Za-z]", "", lines[0]).upper()
    n = len(pattern)
    if n < FILED_MIN or len(word) != n or len(probs or ()) != n:
        return None
    clash = [i for i, (p, ch) in enumerate(zip(pattern, word)) if p != "?" and p != ch]
    if len(clash) != 1:
        return None
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    if parts and sum(parts) != n:
        return None
    got = "".join(p if p != "?" else ch for p, ch in zip(pattern, word))
    try:
        for i, ch in enumerate(got):
            row = [float(x) for x in probs[i]]
            if len(row) != len(t.AZ) or max(range(len(row)), key=row.__getitem__) != t.AZ.index(ch):
                return None
    except (IndexError, TypeError, ValueError):  # a cell with no 26 probabilities
        return None
    if got in t.corpus_words() or got in t.filed_words():
        return got
    return got if clue and (t.clue_spells(got, clue) or t.word_spells(got, clue)) else None


def spelt_word(reply, pattern, probs, enum=None, clue=None):
    """The VLM's `reply` as read for a light whose crossings give `pattern`, where clue text `clue`'s wordplay
    spells it letter for letter (trove_solution_ocr.clue_spells: an anagram of its words in a row, or hidden
    across a word break, forwards or back), the reply the light's length, agreeing with every crossing, with no
    "?", counted by the enumeration `enum` where it has numbers, and the cell classifier (`probs`, one list of 26
    a cell) giving its letter VLM_FLOOR or more in every open cell; else None. Two readers apart (the VLM's
    strip, the setter's fodder) spell the same word: a name no list holds (ZAMBESI "Current size Mab adjusted",
    THOTH hidden in "Otho the", THIERS "her sit awkwardly") or a word whose letter the classifier doubts
    (PITHECANTHROPE, its T read I at 0.43). 10-27 05:40Z, cached strip replies every other mend refuses on blank
    lights of Times grids left 1-5 short: 40 lights so spelt, 39 right by their clue; the one wrong, SEWIAL for
    BELIAL ("Eli was father to his sons", an anagram by chance), the classifier reads BELIAL at 0.00 for S and W:
    the floor refuses it, and no right one reads under 0.07. None of the replies refused as misreads one letter
    off (FLAA, KYDE, TINEE, PLETITUDE) is spelt (SPELT_SHORT). So too a reply one clue word spells
    (trove_solution_ocr.word_spells: an anagram of one word, or hidden or reversed inside one). 10-27 (r34), cached
    strip replies on blank lights of 616 unplanned 1-2-short Times grids: 129 names the VLM and the classifier
    spell alike stood refused for a listed word one open letter off (rival_away), ~20 of them misreads (TINEE,
    OVSTER, CHEAR, KYDE, OUTDAGE, BECANTED); 15 are so spelt and each right by its clue (ANCRE "Crane in a river",
    ARCOT "Displaced Croat", HATTA "from Manhattan", ODETS, MOYNE, ALDE, NOHS, LACIE, TIB, ASSUR); no misread is
    (ONE_WORD_SHORT)."""
    lines = (reply or "").strip().splitlines()
    if not lines or "?" in lines[0] or not clue:
        return None
    word = re.sub(r"[^A-Za-z]", "", lines[0]).upper()
    n = len(pattern)
    if not n or len(word) != n or len(probs or ()) != n or any(p != "?" and p != ch for p, ch in zip(pattern, word)):
        return None
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    if parts and sum(parts) != n:
        return None
    az = trove_solution_ocr.AZ
    try:
        if any(float(probs[i][az.index(ch)]) < VLM_FLOOR for i, (p, ch) in enumerate(zip(pattern, word)) if p == "?"):
            return None
    except (IndexError, TypeError, ValueError):  # a cell with no 26 probabilities
        return None
    t = trove_solution_ocr
    return word if t.clue_spells(word, clue) or t.word_spells(word, clue) else None


def _pieces_listed(word, sizes):
    """Whether every piece of `word` cut at `sizes` is a listed word (trove_solution_ocr.piece_listed)."""
    at = 0
    for size in sizes:
        if not trove_solution_ocr.piece_listed(word[at:at + size], len(sizes) > 1):
            return False
        at += size
    return True


#: swap_word: the VLM replies of the light's length it mends (a letter swapped), and the word it mends to.
SWAP_MAX = 1


def swap_word(reply, pattern, sizes, probs):
    """The one listed word (trove_solution_ocr.listed_of) of the light's length agreeing with every
    crossing letter of `pattern` that is the VLM's `reply` with one letter swapped, where the reply is the
    light's length but clashes a crossing letter or is no listed word, each piece of the mend is listed,
    and the classifier's likeliest letter (`probs`, one list of 26 a cell) is the mend's in every open cell
    (no crossing holds it): the print read twice, the VLM's other letters confirmed; else None. The VLM
    reads a faint square as the letter its word expects or the next one (BUSY for BUSS on the held S,
    ELGHT for EIGHT, BILLAGONG for BILLABONG). 10-26, cached replies on blank lights of 1,107 unplanned
    1-5-short Times grids: 83 one swap off one listed word; 8 pass the classifier, each right by its clue
    (BUSS, PHILANDER, EIGHT, DUPIN, BILLABONG, JUVENILIA, BADGERED, TURN THE TABLES). Every wrong mend
    (DISS for OILS, WELL for HEEL, REFF for REEF; CORONAL, COEVAL, RHODA, ANNUM, JERKINS, GLOCK for the
    VLM's right names) has an open cell the classifier reads otherwise (SWAP_WORD)."""
    t = trove_solution_ocr
    lines = (reply or "").strip().splitlines()
    word = re.sub(r"[^A-Za-z]", "", lines[0]).upper() if lines else ""
    n = len(pattern)
    if len(word) != n or not n or len(probs) != n or "?" in (lines[0] if lines else "?"):
        return None
    clash = any(p != "?" and p != ch for p, ch in zip(pattern, word))
    at, listed = 0, True
    for size in sizes:
        listed = listed and t.piece_listed(word[at:at + size], len(sizes) > 1)
        at += size
    if not clash and listed:
        return None
    import numpy as np
    ws, arr = t.listed_of(n)
    ok = np.ones(len(ws), bool)
    for i, ch in enumerate(pattern):
        if ch != "?":
            ok &= arr[:, i] == t.AZ.index(ch)
    idx = np.nonzero(ok)[0]
    if not len(idx):
        return None
    off = (arr[idx] != np.array([t.AZ.index(ch) for ch in word])).sum(1)
    near = [ws[i] for i, d in zip(idx, off) if d == SWAP_MAX]
    if len(near) != 1:
        return None
    got = near[0]
    at = 0
    for size in sizes:
        if not t.piece_listed(got[at:at + size], len(sizes) > 1):
            return None
        at += size
    for p, cell, ch in zip(pattern, probs, got):
        if p != "?":
            continue
        cell = [float(x) for x in cell]
        if len(cell) != len(t.AZ) or max(range(len(cell)), key=cell.__getitem__) != t.AZ.index(ch):
            return None
    return got


#: paired_word: the least probability the classifier gives its own letter in every open cell of a name no
#: list holds that the light's clue hints at.
PAIRED_TOP = 0.95


def paired_word(reply, pattern, sizes, probs, enum=None, clue=None):
    """The classifier's own word for a light whose VLM `reply` it reads in every open cell of `pattern` but
    one, where the VLM's letter there is under VLM_FLOOR (`probs`, one list of 26 a cell), the reply the
    light's length and agreeing with every crossing, and the clue text `clue` settles it; else None.
    Either both words are listed (each piece of `sizes`) and the clue's definition links the classifier's
    word alone, proper names counted (trove_solution_ocr.definition_linked with names: ARGON over ARSON,
    ETNA over ELNA, IRAN over PRAN); or neither is, and the classifier's word is a name unlisted_word
    refused that the classifier spells itself in every cell, the crossings too (its likeliest letter each),
    every open one at PAIRED_TOP+, the enumeration `enum` counts it and the clue names something past its
    first word (a capitalised word: ANNAM in "S.E. Asia", OXTED for "John Bull", NITH in "New Hampshire",
    DEVANT "Before French", RIGI "in Switzerland"); a listed word one letter off it (misread_word's, which
    checked_answers then spares it: paired_name) refuses it no more than such names. 10-27 05:20Z, cached strip
    replies on blank lights of 1,378 unplanned 1-2-short Times grids: 27 listed pairs one open letter
    apart, each side right about half the time (DONG, YARE, KISS, CAMES, LIFEPEEDS); the definition alone
    picks 3, each right, and none wrongly (BEDDED/WEDDED, SEEMS/SEEKS both linked: refused). 59 names
    with an unlisted reply: 16 right by their clue; these 5 pass, 0 wrong. Refused so: a crossing the
    classifier reads otherwise (RIPLE for RIFLE, YEATE, RARAT for RABAT, MUPTI), a clue with no name past
    its first word (TONAO for TONDO, SKIPUACK for SKIPJACK), an open letter under PAIRED_TOP (RILDA at
    0.85) (PAIRED_SHORT)."""
    t = trove_solution_ocr
    lines = (reply or "").strip().splitlines()
    word = re.sub(r"[^A-Za-z]", "", lines[0]).upper() if lines else ""
    n = len(pattern)
    if not n or not clue or len(word) != n or len(probs) != n or "?" in lines[0]:
        return None
    if any(p != "?" and p != ch for p, ch in zip(pattern, word)):
        return None
    cells = [[float(x) for x in cell] for cell in probs]
    if any(len(cell) != len(t.AZ) for cell in cells):
        return None
    top = [max(range(len(t.AZ)), key=cell.__getitem__) for cell in cells]
    got = "".join(p if p != "?" else t.AZ[j] for p, j in zip(pattern, top))
    off = [i for i in range(n) if got[i] != word[i]]
    if len(off) != 1 or cells[off[0]][t.AZ.index(word[off[0]])] >= VLM_FLOOR:
        return None
    listed, mine = _pieces_listed(word, sizes), _pieces_listed(got, sizes)
    if listed and mine:
        if t.definition_linked(got, clue, names=True) and not t.definition_linked(word, clue, names=True):
            return got
        return None
    if listed or mine or unlisted_word(got, pattern, probs, enum):
        return None
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    if not parts or sum(parts) != n or any(t.AZ[j] != ch for j, ch in zip(top, got)):
        return None
    if any(cells[i][top[i]] < PAIRED_TOP for i, p in enumerate(pattern) if p == "?"):
        return None
    toks = re.findall(r"[A-Za-z][A-Za-z'\-]*", clue)
    if not any(re.match(r"[A-Z][a-z]", w) for w in toks[1:]):
        return None
    return got


def _vlm_word(reply, pattern, sizes, probs, enum=None):
    """vlm_word's word of `reply` but its swap_word mend."""
    word = re.sub(r"[^A-Za-z?]", "", (reply or "").strip().splitlines()[0] if (reply or "").strip() else "").upper()
    added = None
    if len(word) != len(pattern) or "?" in word:
        mended = mend_word(word, pattern)
        if mended:
            # The cells the mend filled (a letter the reply lacks, or its "?"): every other letter is the VLM's.
            word, added = mended
    if len(word) != len(pattern) or "?" in word:
        return None
    if any(p != "?" and p != ch for p, ch in zip(pattern, word)):
        return None
    opened = [i for i, p in enumerate(pattern) if p == "?"]
    if len(opened) >= VLM_ALONE_OPEN and all(probs[i][trove_solution_ocr.AZ.index(word[i])] < VLM_ALONE_P for i in opened):
        return None
    low = [i for i, (p, ch) in enumerate(zip(probs, word)) if p[trove_solution_ocr.AZ.index(ch)] < VLM_FLOOR]
    if added is not None and any(pattern[i] == "?" and i not in added for i in low):
        # A mended word whose own open letter, as the VLM read it, the classifier reads under the floor:
        # the VLM misread that cell too (OFFISH for "Like Jabberwocky thought", its O read U, UFFISH).
        return None
    if low and not floor_word(word, pattern, sizes, probs, low):
        return None
    # A listed word, or a name the classifier reads too (unlisted_word): a name the lexicons lack
    # is also what both may misread together (BALINITY for SALINITY, 1973 print), so it stands
    # only with no listed word one open letter off.
    at = 0
    for size in sizes:
        if not trove_solution_ocr.piece_listed(word[at:at + size], len(sizes) > 1):
            return word if unlisted_word(word, pattern, probs, enum) else None
        at += size
    return word


def near_word(word, pattern):
    """The VLM's `word` mended to its light: the one listed word (trove_solution_ocr.listed_of) of the
    light's length, agreeing with every crossing letter of `pattern`, that is `word` with one letter
    added or dropped, when `word` itself is one letter longer or shorter than the light and no listed
    word (a misread word the VLM spells right, BASIS for "Permit hand to get through"'s PASS, is
    no strip's); else None (mend_word, which also fills a reply's unread "?" squares). vlm_word judges
    the mended word as any other (its classifier floor, the VLM alone, its listing), and refuses one
    whose own letter, as the VLM read it, the classifier reads under the floor in an open cell. The VLM
    reads a faint strip's squares one too many or few (CELEVEREST for CLEVEREST, CASCAS for CASCA,
    ARSAC for BARSAC) and the word was thrown away for its length. 10-26, the cached replies on blank
    lights of 908 unplanned 1-5-short Times grids: 16 mend to one word; vlm_word takes 10, each right
    by its clue (BROOMSTICK, THREE-LEGGED RACE, AMIENS, EDWARD LEAR, ORFE), and refuses EONS, DUBUC
    and OFFISH ("Like Jabberwocky thought": UFFISH, no list's). On 1,836 logged strip asks of lights
    filed since, 5 mend: 4 right (ANTEBELLUM, GOALMOUTH, ENDED, PART-SONGS); vlm_word refuses the
    fifth, EANES for ERNES, on the classifier's R."""
    got = mend_word(word, pattern)
    return got[0] if got else None


#: mend_word: the most cells a VLM reply may leave "?" (unread) and be filled from the word list.
MEND_GAPS = 2


def mend_word(word, pattern):
    """(near_word's word, the indexes of its cells the VLM gave no letter of) for the VLM's `word`
    (upper case, "?" kept) on a light whose crossings give `pattern`, or None. Also a reply of the
    light's length with 1 to MEND_GAPS cells "?" (the VLM saw a square it could not read: HOR?PIPE,
    ?RFE) is filled to the one listed word agreeing with its letters and every crossing."""
    n = len(pattern)
    import numpy as np
    gaps = [i for i, ch in enumerate(word) if ch == "?"]
    if gaps:
        if len(word) != n or len(gaps) > MEND_GAPS or not word.replace("?", "").isalpha():
            return None
        if any(p != "?" and ch != "?" and p != ch for p, ch in zip(pattern, word)):
            return None
        fixed = "".join(p if p != "?" else ch for p, ch in zip(pattern, word))
        if "?" not in fixed:
            return None
    elif abs(len(word) - n) != 1 or not word.isalpha() or trove_solution_ocr.listed(word):
        return None
    else:
        fixed = pattern
    ws, arr = trove_solution_ocr.listed_of(n)
    ok = np.ones(len(ws), bool)
    for i, ch in enumerate(fixed):
        if ch != "?":
            ok &= arr[:, i] == trove_solution_ocr.AZ.index(ch)
    longer, shorter = (word, None) if len(word) > n else (None, word) if len(word) < n else (None, None)
    near = []
    for i in np.nonzero(ok)[0]:
        w = ws[i]
        if gaps or (longer and any(longer[:j] + longer[j + 1:] == w for j in range(len(longer)))) \
                or (shorter and any(w[:j] + w[j + 1:] == shorter for j in range(len(w)))):
            near.append(w)
        if len(near) > 1:
            return None
    if not near:
        return None
    w = near[0]
    added = set(gaps) if gaps else {j for j in range(n) if shorter and w[:j] + w[j + 1:] == shorter}
    return w, added


#: floor_word: a listed VLM word the classifier reads under VLM_FLOOR in at most FLOOR_CELLS cells, each
#: piece holding one the likeliest listed word its crossings leave (trove_solution_ocr.decoded) by
#: FLOOR_MARGIN (log odds) over the next. 10-25: 650 Times puzzles stood 1-2 lights short after their
#: VLM_UNLISTED reread; 176 of their lights had a VLM word thrown away under the floor alone, the right
#: ones one faint letter off the classifier's (LATITUDINARIANS' L at 0.003, ANTIPODES' D at 0.005, the
#: classifier's own pick by 2-50 log odds), the wrong ones not listed (ACCED, ULTRE) or another listed
#: word the classifier likes better (HOSTER for its HOSIER, LIGHT for EIGHT). Of 67 so taken, 62 with one
#: cell under fit their clues, every one; a second (CUBER for "Die content", both at 0.0) does not.
FLOOR_CELLS = 1
FLOOR_MARGIN = math.log(7)


def floor_word(word, pattern, sizes, probs, low):
    """Whether VLM word `word` stands though the classifier reads its cells `low` (indexes) under
    VLM_FLOOR: at most FLOOR_CELLS of them, every piece of `sizes` a listed word, and each piece
    holding one no surname alone (name_only) and decoded() the likeliest listed word agreeing with the
    crossings `pattern` by FLOOR_MARGIN: the two readers name it."""
    import numpy as np
    if len(low) > FLOOR_CELLS:
        return False
    held = {i: ch for i, ch in enumerate(pattern) if ch != "?"}
    cells = {i: np.asarray(p, float) for i, p in enumerate(probs)}
    at = 0
    for size in sizes:
        span, piece = list(range(at, at + size)), word[at:at + size]
        at += size
        if not trove_solution_ocr.piece_listed(piece, len(sizes) > 1):
            return False
        if not any(i in span for i in low):
            continue
        if trove_solution_ocr.name_only(piece):
            return False
        top, margin = trove_solution_ocr.decoded(span, cells, {i: held[i] for i in span if i in held})
        if top != piece or margin < FLOOR_MARGIN:
            return False
    return True


def unlisted_word(word, pattern, probs, enum):
    """Whether VLM word `word`, which no list holds, stands for its light (crossings
    `pattern`, the classifier's `probs`). 10-25: 135 Times strips in 3 h of answer rereads
    (1940s-50s names: PERSHORE, TAKORADI, LAETITIA) were asked, answered and thrown away for
    want of a list holding the word. The classifier reads each letter at least VLM_UNLISTED_TOP likely, the light's
    enumeration `enum` counts its letters (a linked light's "See 8" has none), and no listed
    word, of the light or of a piece of its enumeration, differs from it in one letter no
    crossing holds (rival_away; answers_only's misread_word drops such a word anyway), a
    surname alone not counted (word_away). A piece of a phrase is so tried only when it is no word itself (piece_listed) and
    longer than PIECE_SHORT: a listed piece is one letter off another as often as any listed word is,
    which vlm_word takes outright, and nearly every string of 1-3 letters lies one off some word.
    10-25: 12 Times phrase strips stood refused so after their rereads, the classifier reading every
    letter at 0.74+ (FEMME DE CHAMBRE's DE, UN-ENGLISH's UN, ST SWITHINS DAY's ST, ARNOLD BAX's BAX, ECO-
    LABELLING's ECO); 11 now stand, each right by its clue, and DEFINATE ARTICLE stays refused."""
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    if not parts or sum(parts) != len(word):
        return False
    if any(p[trove_solution_ocr.AZ.index(ch)] < VLM_UNLISTED_TOP for p, ch in zip(probs, word)) \
            and not agreed_word(word, probs):
        return False
    return not rival_away(word, pattern, enum, names=False)


def rival_away(word, pattern, enum, names=True):
    """Whether a listed word lies one open letter (no crossing of `pattern` holds it) off `word`, or off a
    piece of its enumeration `enum` (not listed itself, longer than PIECE_SHORT): unlisted_word's refusal.
    Without `names` such a word counts only when it is no surname alone (word_away): a name the VLM and the
    classifier both spell one letter off another name (CORUNNA, CORINNA) is no misread of a word."""
    held = {i: ch for i, ch in enumerate(pattern) if ch != "?"}
    away = trove_solution_ocr.one_away if names else word_away
    if away(word, list(range(len(word))), held):
        return True
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    at = 0
    for size in (parts if len(parts) > 1 and sum(parts) == len(word) else ()):
        span, piece = list(range(at, at + size)), word[at:at + size]
        at += size
        if size <= PIECE_SHORT or trove_solution_ocr.piece_listed(piece, True):
            continue
        if away(piece, span, held):
            return True
    return False


def word_away(word, cells, held):
    """trove_solution_ocr.one_away counting only a listed word that is no surname alone (not name_only: a
    dictionary's, the lexicon's or a corpus answer): a listed word of `word`'s length agreeing with `held`
    ({index: letter}) and one letter off it on `cells` held does not hold. cmudict spells ~60,000 surnames
    and names, so nearly any name lies one letter off one of them. 10-27 05:00Z, cached strip replies on
    blank lights of 1,378 unplanned 1-2-short Times grids: 136 names the VLM and the classifier spell alike
    (every letter 0.7+, or each cell's likeliest) stood refused for a listed word one open letter off. The 28
    whose every such word is a surname alone are each right by their clue (CORUNNA/CORINNA, CARNERA/CARRERA,
    DEWET/DEWIT, SELIMA/SELINA, RIMMON/RIMSON, KEIGHLEY, HELSTON, SORDELLO, TULGEY); each of the 15 wrong
    has a dictionary word there (TINEE/TINGE, FLAA/FLEA, JJMPOFF/JUMP, KYDE/HYDE, ELINT/FLINT) (NAME_RIVALS)."""
    t = trove_solution_ocr
    ws, arr = t.listed_of(len(word))
    if not len(ws):
        return False
    import numpy as np
    mine = np.array([t.AZ.index(ch) for ch in word], np.int8)
    ok = np.ones(len(ws), bool)
    diff = np.zeros(len(ws), np.int16)
    for i, rc in enumerate(cells):
        if rc in held:
            ok &= arr[:, i] == mine[i]
        else:
            diff += arr[:, i] != mine[i]
    return any(not t.name_only(ws[i]) for i in np.nonzero(ok & (diff == 1))[0])


#: unlisted_word: the longest piece of a phrase not tried one letter off a listed word.
PIECE_SHORT = 3

#: agreed_word: the least probability the cell classifier may give a letter of an unlisted VLM word
#: under VLM_UNLISTED_TOP, the classifier's own likeliest letter in every cell of it.
AGREED_TOP = 0.4


def agreed_word(word, probs):
    """Whether the cell classifier's `probs` (one list of 26 a cell) read VLM word `word` as it stands,
    each cell's likeliest letter its letter, at AGREED_TOP or more: the two readers spell the same name,
    though not every letter at VLM_UNLISTED_TOP (unlisted_word's other checks stand). 10-26: of 666
    Times puzzles 1-2 short with no unit planned, such names stood blank on one faint letter (PALGRAVE
    for "Treasury man", its A at 0.58; BAYSWATER's A 0.48; TICHBORNE's B 0.54); on held-out lights of
    the same prints whose classifier word fit the crossings but was wrong (SPINOEF, ELASHMAN, HOLET),
    the VLM's plain strip read spelled it so none of 55 times (see CLUE_SHORT)."""
    t = trove_solution_ocr
    for p, ch in zip(probs, word):
        q = [float(x) for x in p]
        i = t.AZ.index(ch)
        if q[i] < AGREED_TOP or max(q) > q[i]:
            return False
    return True


def strip_prompt(prompt, sizes, pattern):
    """SOLUTION_PROMPT's text `prompt` for a light of words of `sizes` letters whose crossings give
    `pattern` (vlm_lights' ask; strip_near finds its cached reply by it)."""
    shape = (f"one word of {len(pattern)} letters" if len(sizes) == 1 else
             "words of " + ", ".join(map(str, sizes[:-1])) + f" and {sizes[-1]} letters, run together")
    known = f" The letters already known, ? for the others: {pattern}." if set(pattern) != {"?"} else ""
    return prompt.format(count=len(pattern), shape=shape, known=known)


def clue_texts(entries):
    """{light id: clue text} of a puzzle's `entries` (vlm_word's clue for defined_word)."""
    return {entry_id(e): (e.get("clue") or {}).get("text") for e in entries if (e.get("clue") or {}).get("text")}


def linked_groups(entries):
    """[(light ids in order, the group's enumeration, {light: held answer})] of each linked answer of
    `entries` (a head entry's "group", two lights or more: "Anger (10)" 11-across, "See 11" 12-across)."""
    held = {entry_id(e): re.sub(r"[^A-Z]", "", (e.get("solution") or "").upper())
            for e in entries if (e.get("solution") or "").strip()}
    out = []
    for e in entries:
        group = e.get("group") or ()
        if len(group) >= 2:
            out.append((list(group), (e.get("clue") or {}).get("enumeration"),
                        {k: held[k] for k in group if k in held}))
    return out


def linked_fragment(reply, pattern, probs):
    """The VLM `reply` as read for a light whose crossings give `pattern`, where its letters are as many
    as the light's, agree with every crossing letter and each open one is at least VLM_FLOOR likely in its
    cell by the classifier's `probs`; else None. No list test: linked_reads judges the whole group's. A reply a
    letter long or short stands as the classifier's reading (its likeliest letter a cell) where that is the
    reply with one letter dropped or added (linked_shifted: ALICEST for ALICE SIT BY THE FIRE's ALICESIT,
    KINGSLOMONS, PORTOM for POOR TOM BOWLING's POORTOM)."""
    lines = (reply or "").strip().splitlines()
    word = re.sub(r"[^A-Za-z?]", "", lines[0]).upper() if lines else ""
    if probs is None or len(probs) != len(pattern):
        return None
    if word and abs(len(word) - len(pattern)) == 1 and word.isalpha():
        word = linked_shifted(word, probs) or word
    if not word or len(word) != len(pattern) or "?" in word:
        return None
    if any(p != "?" and p != ch for p, ch in zip(pattern, word)):
        return None
    try:
        if any(float(probs[i][trove_solution_ocr.AZ.index(ch)]) < VLM_FLOOR
               for i, (p, ch) in enumerate(zip(pattern, word)) if p == "?"):
            return None
    except (IndexError, TypeError, ValueError):  # a cell with no 26 probabilities
        return None
    return word


def linked_shifted(word, probs):
    """The cell classifier's reading of a light (`probs`, 26 a cell: each cell's likeliest letter) where VLM reply
    `word`, a letter longer or shorter than the light, is it with one letter added or dropped; else None.
    linked_fragment's checks (crossings, VLM_FLOOR) and linked_reads' of the whole stand. 10-28 (r21), cached
    replies on linked answers' lights of 1-2-short Times grids: 35 a letter or more off the light's length, the
    VLM reading a faint square twice or not at all (MAIDSOFF for MAIDS OF ALL WORK's MAIDSOF, BELLEBOOK)."""
    t = trove_solution_ocr
    try:
        read = "".join(t.AZ[max(range(26), key=lambda j: float(p[j]))] for p in probs)
    except (IndexError, TypeError, ValueError):  # a cell with no 26 probabilities
        return None
    longer, shorter = (word, read) if len(word) > len(read) else (read, word)
    if len(longer) != len(shorter) + 1:
        return None
    return read if any(longer[:j] + longer[j + 1:] == shorter for j in range(len(longer))) else None


def linked_reads(groups, answers, refused, lts, letters=None):
    """{light: word} for lights of linked answers whose VLM reply vlm_word refused (`refused`: {light:
    (reply, pattern, probs)}): each reply as read (linked_fragment) stands where every other light of its
    group (`groups`, linked_groups) holds an answer (`answers`, else the held file's) or such a reply too,
    and the group's whole answer, its lights' words in order, splits by the group's enumeration into words
    each listed (trove_solution_ocr.piece_listed; one listed word where it prints one count). A fragment
    is no word (EXASP, ERATE; MUNICATED; OFHORRORS) so vlm_word's lists refused every one: 10-28 cached
    replies on 1-2-short Times grids, 136 groups so whole, ~100 puzzles one or two lights short only
    there (LINKED_ANSWER). A piece no list holds stands as a name both readers spell alike (linked_name:
    OMNIUM GATHERUM, DIGGORY VENN, EBBW VALE, CAVALLERIA RUSTICANA; LINKED_NAME). `letters` ({cell:
    letter}) gets each taken word's letters."""
    t = trove_solution_ocr
    took = {}
    for ids, enum, held in groups:
        if not any(k in refused and k not in answers for k in ids):
            continue
        words = []
        frag = {}
        # (crossing letter or "?", the classifier's 26 probabilities) of each cell of a fragment, in group
        # order; None for a cell of a light whose answer was held or read.
        cells = []
        for k in ids:
            w = answers.get(k) or took.get(k) or held.get(k)
            if not w and k in refused:
                w = linked_fragment(*refused[k])
                if w:
                    frag[k] = w
                    cells += list(zip(refused[k][1], refused[k][2]))
                    words.append(w)
                    continue
            if not w:
                break
            words.append(w)
            cells += [None] * len(w)
        else:
            whole = "".join(words)
            sizes = t.pieces_of(enum, len(whole))
            at, ok = 0, True
            for size in sizes:
                if not t.piece_listed(whole[at:at + size], len(sizes) > 1) \
                        and not linked_name(whole[at:at + size], cells[at:at + size], enum, len(whole)):
                    ok = False
                    break
                at += size
            if ok and frag:
                took.update(frag)
                if letters is not None:
                    for k, w in frag.items():
                        n, _, dr = k.partition("-")
                        letters.update(zip(lts.get((int(n), dr), ()), w))
    return took


def linked_name(piece, cells, enum, total):
    """Whether `piece`, a word of a linked answer's whole (`total` letters, enumeration `enum`) that no list
    holds, stands as a name for linked_reads: unlisted_word's tests across the group's lights. The enumeration
    counts the whole's letters; the piece is longer than PIECE_SHORT; the classifier (`cells`: a cell's
    (crossing letter or "?", 26 probabilities) where a VLM fragment lies, None where a held or read answer does)
    reads every fragment letter of it at VLM_UNLISTED_TOP, or as its likeliest (agreed_word); and no listed word,
    a surname too (one_away: KELYIN for "A famous name in science", KELVIN), lies one letter off it on a cell no
    fragment's crossing holds (a held answer's cells count open). 10-28 (r21), cached replies on 1-2-short Times
    grids: 67 linked groups stood refused for an unlisted piece; the right ones names both readers spell (OMNIUM
    GATHERUM, DIGGORY VENN, HAYLING ISLAND, GRAND MARNIER), the wrong ones a word one letter off (THRBUGH,
    KELYIN, APPLINTMENT, ANADEMICIAN, DIPLOHATS, SARIENCE) or a fragment the classifier reads otherwise."""
    parts = [int(x) for x in re.findall(r"\d+", enum or "")]
    if not parts or sum(parts) != total or len(piece) <= PIECE_SHORT or not piece.isalpha() \
            or len(cells) != len(piece):
        return False
    t = trove_solution_ocr
    read = [(ch, c[1]) for ch, c in zip(piece, cells) if c is not None]
    try:
        if read and any(float(p[t.AZ.index(ch)]) < VLM_UNLISTED_TOP for ch, p in read) \
                and not agreed_word("".join(ch for ch, _ in read), [p for _, p in read]):
            return False
    except (IndexError, TypeError, ValueError):  # a cell with no 26 probabilities
        return False
    held = {i: c[0] for i, c in enumerate(cells) if c is not None and c[0] != "?"}
    return not t.one_away(piece, list(range(len(piece))), held)


def unsure_lone(answers, near):
    """The lights of `near` (uncrossed's: an answer of `answers` a listed word lies one lone letter off) left out
    of a grid the classifier has no reading of (cell_probs None: no framing's blocks sure, a 1970s-80s heavy or
    grey print): each but a corpus answer. Every other uncrossed answer stands, as on a classified grid. Before
    10-27 every uncrossed answer went: 223 Times held 6+ short so (8417cfb08f3a9706 and since), their grids'
    readings 2,837 lights, 907 kept. On the cached readings of such grids of puzzles filed since, the crossed
    answers all right: 2,527 of 2,559 plain uncrossed answers right (the 32 another light's length, a cached
    grid not the held one's), and of the near ones 2,212 of 2,228 corpus answers (the 16 whole other words, none
    a letter off), 144 of 152 filed-only words and 0 of 27 unlisted (HEELTADS, BAGAN, DULLOVER: misreads)."""
    corpus = trove_solution_ocr.corpus_words()
    return {k for k in near if re.sub(r"[^A-Z]", "", answers[k].upper()) not in corpus}


def lone_cells(k, lts, on, answers):
    """[(index, cell, letter)] of light `k`'s answer in `answers` where no other answer holds the
    cell, whether another light crosses there unanswered or none does: letters checked by nothing
    (uncrossed)."""
    return [(i, rc, ch) for i, (rc, ch) in enumerate(zip(lts.get(_light_key(k), ()), answers[k].upper()))
            if len(on[rc]) == 1 or any(o not in answers for o in on[rc] if o != k)]


#: A lone letter the classifier reads another letter over at this or more, that letter making a
#: listed word, is a misread (misread_rival). On 373 suspects of the Times answers filed 10-18..25
#: (a lone cell, a listed word one letter off there), .5 named 27: 24 misreads by their clues
#: (LOUCHING for TOUCHING, REMOTED for REMOTER, TOBAGI, ARELARD, MUCKLE for BUCKLE...), 3 right
#: (BUFF, DUMAS, CESSION); the plain UNLISTED_TOP bar on the filed letter took ~5 misreads in 40.
RIVAL_P = 0.5


def misread_rival(word, lone, probs):
    """The listed word answer `word` turns into where the classifier's `probs` read one of its `lone`
    letters [(index, cell, letter)] (lone_cells) as another at RIVAL_P and over its own, or None:
    8,564's BATES for PATES, its B read .035 and R over it (RATES)."""
    t = trove_solution_ocr
    w = word.upper()
    for i, rc, ch in lone:
        p = probs.get(rc)
        if p is None or ch not in t.AZ:
            continue
        own = float(p[t.AZ.index(ch)])
        for j in sorted(range(26), key=lambda j: -float(p[j])):
            if float(p[j]) < RIVAL_P or float(p[j]) <= own:
                break
            rival = w[:i] + t.AZ[j] + w[i + 1:]
            if t.AZ[j] != ch and t.listed(rival):
                return rival
    return joint_rival(w, lone, probs)


def joint_rival(word, lone, probs):
    """The listed word `word` (capitals) turns into where the classifier reads two or more of its `lone` letters as
    others at RIVAL_P and over their own, those letters all changed together, or None: no letter alone makes a word
    (times-4050's SINHA, 23-down "Naturally this is lighting up time": its I, H and A uncrossed, read U, U, P at
    1.0, .99 and 1.0 for SUNUP). Of the cells' letters over RIVAL_P the likeliest listed word, by the classifier's
    log likelihood."""
    t = trove_solution_ocr
    options = []
    for i, rc, ch in lone:
        p = probs.get(rc)
        if p is None or ch not in t.AZ:
            continue
        own = float(p[t.AZ.index(ch)])
        options.append((i, [(t.AZ[j], float(p[j])) for j in range(26)
                            if t.AZ[j] != ch and float(p[j]) >= RIVAL_P and float(p[j]) > own]))
    options = [(i, o) for i, o in options if o]
    if len(options) < 2:
        return None
    best, best_p = None, 0.0
    for picks in itertools.product(*[[None, *o] for _, o in options]):
        chosen = [(i, c) for (i, _), c in zip(options, picks) if c]
        if len(chosen) < 2:
            continue
        rival = list(word)
        for i, (letter, _) in chosen:
            rival[i] = letter
        rival, odds = "".join(rival), math.prod(q for _, (_, q) in chosen)
        if odds > best_p and t.listed(rival):
            best, best_p = rival, odds
    return best


#: vlm_stands: the least probability the cell classifier gives the VLM's own letter where it reads the rival's.
VLM_RIVAL_OWN = 0.2


def vlm_stands(word, rival, own, clue=None):
    """Whether a VLM word `word` (vlm_word took it off its strip) that misread_rival reads as listed word `rival`
    on a letter nothing checks (uncrossed, held_blank_unchecked) stands as the VLM read it, not left blank: the
    classifier gives the VLM's letter `own` VLM_RIVAL_OWN or more (torn, not sure of its rival), `word` is a corpus
    answer or another puzzle's filed one (trove_solution_ocr.filed_words), and `rival` no corpus answer, or the
    clue text `clue` favours `word`: its definition linked (definition_linked) or its wordplay spelling it
    (clue_spells), the rival's not. 10-27, cached strip replies of 1,829 unplanned 1-5-short Times: of 30 VLM
    words the checks so dropped, 19 right by their clues, 11 wrong (BALMS for PALMS, BRUNELLO, PUFFER for BUFFER,
    TESS for LESS, NAILBAGS, TANYARD for LANYARD...), each its letter at .137 or under; their rival's probability
    tells nothing (MANGO's .956, right; TANYARD's .549). This takes 13, all right (OBI, FIRING, OPEN, COSTERS, MUM,
    INTERJECT, ODDS, KIND, GARTER, ROOM, RETREAD, AMBIT, EASED); on 1,500 whole held Times grids the corpus and
    clue tests alone keep 3.2% of a lone letter's listed misreads over the filed answer (VLM_RIVALED)."""
    t = trove_solution_ocr
    w, r = (word or "").upper(), (rival or "").upper()
    if not w or not r or own is None or float(own) < VLM_RIVAL_OWN:
        return False
    if w not in t.corpus_words() and w not in t.filed_words():
        return False
    if r not in t.corpus_words():
        return True
    if not clue:
        return False
    return bool((t.definition_linked(w, clue, names=True) and not t.definition_linked(r, clue, names=True))
                or (t.clue_spells(w, clue) and not t.clue_spells(r, clue)))


def rival_own(word, rival, cells, probs):
    """The classifier's probability (`probs` {cell: 26}) of `word`'s own letter at the one cell of `cells` (its
    light's, in order) where listed word `rival` differs from it, or None."""
    w, r = (word or "").upper(), (rival or "").upper()
    diff = [i for i in range(min(len(w), len(r), len(cells))) if w[i] != r[i]]
    if len(diff) != 1 or len(w) != len(r) or not probs or w[diff[0]] not in trove_solution_ocr.AZ:
        return None
    p = probs.get(cells[diff[0]]) if isinstance(probs, dict) else (probs[diff[0]] if diff[0] < len(probs) else None)
    if p is None:
        return None
    try:
        return float(p[trove_solution_ocr.AZ.index(w[diff[0]])])
    except (IndexError, TypeError, ValueError):
        return None


def _left_blank(puzzle, had):
    """The lights answers_only's `puzzle` (its held file's entries, the reading's answers) leaves blank
    that its held file leaves blank too (not in `had`, the held file's answered lights)."""
    return sum(1 for e in puzzle["entries"] if not e.get("solution") and entry_id(e) not in had)


def prepped_strip(png):
    """Base64 PNG `png`, a light's strip, prepared for a fresh ask (PREPPED_STRIPS): gray, doubled in size
    (Lanczos), stretched between its 2nd and 98th percentiles (faint prints use a sliver of the range), then a
    mild unsharp mask. The same cells in the same order: the classifier's probabilities for the strip stand."""
    import base64
    import io
    import numpy as np
    from PIL import Image, ImageFilter
    img = Image.open(io.BytesIO(base64.b64decode(png))).convert("L")
    img = img.resize((img.width * 2, img.height * 2), Image.LANCZOS)
    a = np.asarray(img, dtype=np.float32)
    lo, hi = np.percentile(a, (2, 98))
    if hi - lo >= 8:
        a = np.clip((a - lo) * (255.0 / (hi - lo)), 0, 255)
    img = Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.UnsharpMask(radius=2, percent=80, threshold=2))
    out = io.BytesIO()
    img.save(out, format="PNG")
    return base64.b64encode(out.getvalue()).decode("ascii")


def agreed_held(reply, word, pattern, sizes, probs, crossing):
    """`word`, the grid reading's answer for a light that misread_word dropped (no listed word, one letter
    off one), where the VLM's plain strip read `reply` of the light spells it letter for letter: two readers
    agree on a word the lists lack (a name, an old form: ARCHIMAGO, LATINISTS, CARIBS, NESSUS, PENDINE); else
    None. It is the light's length, agrees with every crossing letter of `pattern`, each piece of a phrase
    (`sizes`) is a listed word, the classifier's likeliest letter (`probs`, one list of 26 a cell) is its letter
    in every open cell (so no listed word one open letter off is the one the classifier prefers), and no listed
    word one letter off it on a crossed cell is so with the crossing's answer (`crossing` {index: (word, its
    index there)}) a corpus answer by the same letter: a held crossing's misread the VLM was told (BOPED on
    BUSK's B, the corpus's DUSK: DOPED). 10-26, cached late-strip replies on Times lights misread_word dropped
    (MISREAD_STRIPS): 18 spelled the reading's word; the phrase rule refuses BEAGREEN (PEA-GREEN, 3-5) and the
    crossing rule BOPED; of the 16 left, 15 are right by their clues (EARRI doubtful) (AGREED_HELD)."""
    t = trove_solution_ocr
    w = (word or "").upper()
    if not w or reply_word(reply) != w or len(w) != len(pattern) or not w.isalpha():
        return None
    if any(p != "?" and p != ch for p, ch in zip(pattern, w)):
        return None
    if len(sizes) > 1 and not _pieces_listed(w, sizes):
        return None
    if len(probs) != len(w):
        return None
    for i, (p, ch) in enumerate(zip(pattern, w)):
        if p == "?" and int(max(range(26), key=lambda j: float(probs[i][j]))) != t.AZ.index(ch):
            return None
    corpus = t.corpus_words()
    for i, x in t.one_change(w):
        if i in crossing:
            cw, j = crossing[i]
            if (cw[:j] + x[i] + cw[j + 1:]).upper() in corpus:
                return None
    return w


def read_agreed(reply, reads, cells, held):
    """The word of the VLM's `reply` to a light's strip (asked with no clue, no known letter, no candidate) when it is
    exactly one of the recogniser's own whole reads of that light (`reads`, trove_solution_ocr.strip_reads) and agrees
    with every letter `held` ({cell: letter}: the accepted and held answers) gives the light's `cells`; else None. Two
    readers of the picture name the word, so no list is asked: a name or a phrase no list holds stands. 12-11, 40 asks of
    the strip of a Telegraph, FT, Independent or Times light (20 left blank by the grid's reading, 20 known lights
    hidden): the VLM's word was a whole read agreeing with the crossings in 32, right by its clue or the held answer
    every time; the 8 it spelled otherwise (SYLPHIDE for SHALIMAR, DOE for DBE, NOTHAVETINONE, BASICUE) were none."""
    w = reply_word(reply)
    if not w or "?" in w or w not in set(reads or ()) or len(w) != len(cells):
        return None
    return w if all(held.get(rc, ch) == ch for rc, ch in zip(cells, w)) else None


def agreed_lights(known, strips, grid, enums):
    """{light: word} of the lights of `strips` ({"12-across": {"png", "reads"}}, read_framed's "readStrips": a grid read
    with no classifier probabilities, 1 to STRIP_MAX lights left) whose strip the VLM reads as one of the light's
    whole reads agreeing with the crossings (read_agreed), each asked once with no clue and no known letters
    (strip_prompt: the shape alone), the letters of `known` ({light: word}: held and read answers) and of the words taken
    so far the crossings. An ask the spool or the server did not answer leaves its light blank (the read ends deferred
    and runs again once the drainer has answered). The lights asked are in the second result."""
    import base64
    import io
    from PIL import Image
    lts = trove_solution_ocr.lights(grid)
    held = {}
    for lid, w in known.items():
        for rc, ch in zip(lts.get(_light_key(lid), ()), w):
            held[rc] = ch
    prompt = SOLUTION_PROMPT.read_text()
    got, asked = {}, []
    for lid, strip in sorted(strips.items()):
        key = _light_key(lid)
        cells = lts.get(key)
        if not cells or not strip.get("reads"):
            continue
        sizes = trove_solution_ocr.pieces_of(enums.get(key), len(cells))
        try:
            with vlm.because("solution:" + lid):
                reply = vlm.ask(Image.open(io.BytesIO(base64.b64decode(strip["png"]))),
                                strip_prompt(prompt, sizes, "?" * len(cells)), max_tokens=40)
        except RuntimeError:  # spooled, or the server is down: asked again when the read runs again
            continue
        asked.append(lid)
        word = read_agreed(reply, strip["reads"], cells, held)
        if word:
            got[lid] = word
            held.update(zip(cells, word))
    return got, asked


def held_agreed(info):
    """The lights of reading stats `info` that checked_answers' misread_word spares: agreed_held's
    ("agreedHeld"), vlm_named's ("vlmNamed") and agreed_lights' ("readAgreed") words, two readers' alike."""
    return set(info.get("agreedHeld") or ()) | set(info.get("vlmNamed") or ()) | set(info.get("readAgreed") or ())


def reply_word(reply):
    """The letters (A-Z and ?) of the first line of a VLM reply, in capitals."""
    lines = (reply or "").strip().splitlines()
    return re.sub(r"[^A-Z?]", "", lines[0].upper()) if lines else ""


def candidate_pick(free, reply, offered, cells, probs, held, enum):
    """The word candidate_reads takes for a light, or None: the VLM's `reply` to its ask (the strip,
    the clue and the `offered` candidates) is one of them and is the word its plain strip read `free`
    (vlm_lights' ask, which offers no word) spells letter for letter; each piece of it is a word
    (piece_listed, and no name only cmudict lists), and the classifier's `probs` read none of its
    letters no taken crossing in `held` holds as another letter at trove_solution_ocr.CLUE_SURE.
    10-25, held out on 370 known lights of 1930s-90s Times grids left with 2+ candidates: the pick alone
    was the held word 291 times, another 72 (ONWARD read INWARD, ADIT EDIT, REGIMENT EFFERENT, STEAL
    STEAM); the two asks agreeing (133), every one was but 4, each right by its clue and the held file
    wrong (SWAY for AWAY, REBATE, SNIPE, OAFS); past these checks 116 stand (31%), none wrong."""
    t = trove_solution_ocr
    word = reply_word(reply)
    if word not in offered or reply_word(free) != word:
        return None
    sizes = t.pieces_of(enum, len(cells))
    at = 0
    for size in sizes:
        piece = word[at:at + size]
        at += size
        if not t.piece_listed(piece, len(sizes) > 1) or t.name_only(piece):
            return None
    for rc, ch in zip(cells, word):
        p = probs[rc]
        if rc not in held and float(p.max()) >= t.CLUE_SURE and int(p.argmax()) != t.AZ.index(ch):
            return None
    return word


#: solutions.model of a Times file whose blank lights clue_solved_reads filled: the answers are our solve
#: of the clue, not the paper's print (provenance "model"; the paper's own in solutions.printed).
CLUE_SOLVER = puzzle_schema.CLUE_SOLVER


def model_solved(held):
    """Whether held file `held` carries a model's solve (solutions.model): its answers are ours until the paper's print says
    them, so a whole set of answers is no reason to leave the printed solution unread or its words unapplied."""
    return "model" in provenance.solution_detail(held or {})


def clue_solvable(held):
    """Whether held file `held` may take clue_solved_reads' words: a file of this tool with no
    solution detail but ours (no blog's write-up, whose answers stand as printed, and no other solve)."""
    detail = provenance.solution_detail(held)
    return ((held.get("source") or {}).get("acquiredBy") == TOOL
            and (not detail or detail.get("model") == CLUE_SOLVER))


def our_lights(held):
    """The entry ids of held file `held` that are our own clue solve's (solutions.model CLUE_SOLVER): every answered
    light outside solutions.printed and solutions.hand; set() for a file no solver filled."""
    sol = held.get("solutions") or {}
    if sol.get("model") != CLUE_SOLVER:
        return set()
    firm = set(sol.get("printed") or ()) | set(sol.get("hand") or ())
    return {entry_id(e) for e in held.get("entries") or [] if e.get("solution") and entry_id(e) not in firm}


def unsupported_cells(lts, cells, firm):
    """The cells of light `cells` that another light crosses (`lts`: {key: cells}) where no letter of `firm`
    ({cell: letter} of the print's own answers) stands: its crossing is blank or our own solve's."""
    crossing = collections.Counter(rc for other in lts.values() for rc in other)
    return [rc for rc in cells if crossing[rc] > 1 and rc not in firm]


def unprinted(old, puzzle):
    """`puzzle` (a reading) without the answers of the lights held file `old` lists in solutions.printed: the print was read
    for them already, and a second reading of it does not replace the first's word."""
    done = set((old.get("solutions") or {}).get("printed") or ())
    if not done:
        return puzzle
    puzzle = copy.deepcopy(puzzle)
    for e in puzzle["entries"]:
        if entry_id(e) in done:
            e["solution"] = None
    return puzzle


def unconflicted(old, puzzle):
    """`puzzle` (a reading of the paper's grid) for model-solved file `old` that holds every answer, without each word that
    differs from ours and crosses, on another letter, an answer of ours this reading did not itself read (a word left out
    leaves its light unread for the rest, so the check repeats until none is). A check never leaves a light blank that was
    answered: both lights stay as held for this read (nothing is graded or marked printed for them); where the reading read
    both lights, it wins as ever."""
    held = {entry_id(e): e for e in old["entries"]}
    read = {entry_id(e): e["solution"] for e in puzzle["entries"] if e.get("solution") and entry_id(e) in held}
    left = set()
    while True:
        unread = {}
        for lid, e in held.items():
            if lid not in read and e.get("solution"):
                unread.update(zip(entry_cells(e), e["solution"]))
        more = {lid for lid, w in read.items()
                if w != held[lid]["solution"] and any(unread.get(rc, ch) != ch for rc, ch in zip(entry_cells(held[lid]), w))}
        if not more:
            break
        left |= more
        read = {lid: w for lid, w in read.items() if lid not in more}
    if not left:
        return puzzle
    puzzle = copy.deepcopy(puzzle)
    for e in puzzle["entries"]:
        if entry_id(e) in left:
            e["solution"] = None
    return puzzle


def settle_printed(old, before, guessed, changed, ours, read=()):
    """After merge_answers took a reading of the paper's grid into model-solved file `old` (`before` its copy then, `guessed`
    provenance.model_answers(before), `changed` the merge's changes): each of our guesses the print replaced is graded through
    fetch_puzzle.grade_model_fill (the miss recorded, its annotation dropped for redo), the one grader every key's arrival
    uses; and when every light is now the print's (solutions.printed lists them all) the model's detail goes, the origin
    published (previousOrigin "model"). A light in `ours` (words this tool solved) is never the print's: nothing is graded
    or dropped then.

    A write-up's file settles the same way once a person has read every light off the print (solutions.hand): the print is
    its key then, and the write-up's url and count go, which a published file has no place for. In either, an offGrid
    answer must be hand-read or workedOut, and an unclued one crossed in every square or among the `read` numbers (the
    unclued lights this run read off the print)."""
    if any(k in ours for k in changed):
        return
    miss = {k: guessed[k] for k, now in changed.items() if now and guessed.get(k) and guessed[k] != now}
    if miss:
        from fetch_puzzle import grade_model_fill
        grade_model_fill(old, miss, held=before)
    detail = provenance.solution_detail(old)
    hand = provenance.hand_lights(old)
    if "model" in detail:
        printed = provenance.printed_answers(old)
    elif "blog" in detail:
        printed = hand
    else:
        return
    if not all(e.get("solution") and entry_id(e) in printed for e in old["entries"]):
        return
    worked = (old.get("solutions") or {}).get("workedOut") or {}
    if any(line.get("solution") and f"{n}-offgrid" not in hand and f"{n}-offgrid" not in worked
           for n, line in enumerate(old.get("offGrid") or (), 1)):
        return
    crossed = {(c["x"], c["y"]) for u in old.get("unclued") or () for c in u.get("cells") or ()}
    for e in old["entries"]:
        crossed.difference_update(cells(e))
    if any(u.get("solution") and n not in read and crossed & {(c["x"], c["y"]) for c in u["cells"]}
           for n, u in enumerate(old.get("unclued") or (), 1)):
        return
    solutions = provenance.drop_solution_detail(old)["solutions"]
    if "model" in detail:
        solutions["previousOrigin"] = "model"
    old["solutions"] = {**solutions, "origin": "published"}


def sync_printed(old, changed):
    """Keep a model-solved held file's solutions.printed (and the count its `check` states) true after
    merge_answers took a reading of the paper's grid into it: a light the reading answers is the print's,
    one it dropped is nobody's. mark_clue_solved then takes our own lights back out."""
    sol = old.get("solutions") or {}
    if "model" not in provenance.solution_detail(old) or not changed:
        return
    printed = dict(sol.get("printed") or {})
    for lid, now in changed.items():
        if now:
            printed[lid] = now
        else:
            printed.pop(lid, None)
    _set_printed(sol, printed)


def _set_printed(sol, printed):
    if printed:
        sol["printed"] = printed
    else:
        sol.pop("printed", None)
    if isinstance(sol.get("check"), str):
        sol["check"] = provenance.PRINTED_COUNT.sub(f"agrees with the {len(printed)} answers the paper printed",
                                                    sol["check"])


#: The tag PRINTED_FIT's fills carry: solutions.check ends "; printed-crossing fills: 5-down, 7-across". Those lights
#: stand on print's own crossings alone, so clear_weak_fills leaves them, whatever else crosses their cells.
FIT_TAG = "; printed-crossing fills: "


def fit_lights(sol):
    """The light ids solutions detail `sol` tags as PRINTED_FIT's fills (FIT_TAG); set() where none."""
    check = sol.get("check") if isinstance(sol, dict) else None
    if not isinstance(check, str) or FIT_TAG not in check:
        return set()
    return {x.strip() for x in check.rsplit(FIT_TAG, 1)[1].split(",") if x.strip()}


def set_fit_lights(sol, lids):
    """Tag solutions detail `sol` with PRINTED_FIT's fills `lids` (FIT_TAG; none: no tag), in its check text."""
    check = sol.get("check")
    if not isinstance(check, str):
        return
    check = check.split(FIT_TAG, 1)[0]
    sol["check"] = check + FIT_TAG + ", ".join(sorted(lids)) if lids else check


def clue_solved_for(old, puzzle, verdict):
    """Reading `puzzle` as merge_answers may take it into held file `old`: clue_solved_reads' words
    (verdict solution.clueSolved) left out where `old` is not clue_solvable (a blog's file, another solve's)."""
    sol = verdict.get("solution") if isinstance(verdict.get("solution"), dict) else {}
    ours = sol.get("clueSolved")
    if not ours or old is None or clue_solvable(old):
        return puzzle
    puzzle = copy.deepcopy(puzzle)
    for e in puzzle["entries"]:
        if entry_id(e) in ours:
            e["solution"] = None
    return puzzle


def clue_solved_lights(verdict):
    """The light ids of `verdict`'s solution.clueSolved: words clue_solved_reads solved here, never the print's."""
    sol = verdict.get("solution")
    return set((sol.get("clueSolved") if isinstance(sol, dict) else None) or ())


def mark_clue_solved(old, verdict, answered):
    """Record in held file `old` (merged in place by merge_answers, `answered` its changes) which of
    its answers are clue_solved_reads' (verdict solution.clueSolved), never the paper's: solutions
    model CLUE_SOLVER, the date, a check, and the paper's own answers in solutions.printed (provenance:
    every other answer is ours; the site badges the puzzle "unverified answers"). A file another solve
    or a blog keyed (clue_solvable false) takes none of ours (clue_solved_for leaves them out of the
    merge; any that got in go blank again)."""
    ours = {k: w for k, w in ((verdict.get("solution") or {}).get("clueSolved") or {}).items()
            if answered.get(k) == w}
    if not ours:
        return
    if not clue_solvable(old):
        for e in old["entries"]:
            if entry_id(e) in ours:
                e["solution"] = None
                answered.pop(entry_id(e), None)
        return
    sol = old.setdefault("solutions", {})
    if sol.get("model") != CLUE_SOLVER:
        sol.update({"model": CLUE_SOLVER, "date": datetime.date.today().isoformat(),
                    "check": f"{len(old['entries'])} entries; each light the paper's grid did not give solved "
                             f"here from its clue's wordplay (an anagram or hidden word, the one listed word "
                             f"fitting every crossing) and its definition (WordNet), as the answer another "
                             f"puzzle gave the same clue, or as the one past answer "
                             f"its crossings left that the printed letters allow, agrees with the 0 "
                             f"answers the paper printed"})
        printed = {entry_id(e): e["solution"] for e in old["entries"] if e.get("solution") and entry_id(e) not in ours}
    else:
        printed = {k: w for k, w in (sol.get("printed") or {}).items() if k not in ours}
    _set_printed(sol, printed)
    set_fit_lights(sol, (fit_lights(sol) | set((verdict.get("solution") or {}).get("fitFills") or ())) & our_lights(old))
    verdict["clueSolved"] = sorted(ours)


def classed_clash(word, pattern, p):
    """Whether the cell classifier's likeliest letter (`p`, 26 probabilities a cell of the light) is VLM word
    `word`'s on every cell `pattern` leaves open ("?": no crossing letter, or a held crossing's it clashes with).
    10-27 (r33): of 1,045 cached VLM replies on Times lights left blank that clash with a held crossing, 23 listed,
    no misread, read so by the classifier; every one right by its clue (MIRANDA over SAN for SAD, NOGOAREAS over
    DONNE for DONNA, SUDANESE over ADOS for ADDS), the held letter the misread."""
    if len(p) != len(word) or len(pattern) != len(word):
        return False
    t = trove_solution_ocr
    try:
        return all(t.AZ[max(range(26), key=lambda j: float(p[i][j]))] == ch
                   for i, (q, ch) in enumerate(zip(pattern, word)) if q == "?")
    except (TypeError, IndexError, ValueError):
        return False


def lone_answers(answers, grid, info, spared=()):
    """(answers, info) of a solution grid's reading `answers` ({"12-across": word}) without the answers nothing
    corroborates, when no second reader vouches for the reading's letters. Two things can be wrong with a read, and
    each leaves a lone answer unchecked:
    - the picture is not the puzzle's grid: a reading of blocks under trove_solution_ocr.SURE_BLOCKS that no heavy print's
      every block found (info "heavy": the classifier read its cells) vouches for keeps only a light bounded_light passed,
      which a word of another puzzle's grid can by one chance fit (sundaytel-29, 1961: STOCKING off the 1977-02-13 page,
      blocks 0.858, 8 of the puzzle's 65 blocks read as lights);
    - the picture is the grid, its letters misread: blocks at or over SURE_BLOCKS say nothing of the
      letters, which the recogniser alone read when the cell classifier never ran on them (no "vetoed" in the stats, set
      by read_framed's classifier pass for every sure lattice it read). A print the recogniser reads surely in only part of
      its cells (sundaytimes-3406, 3419, 3435, 3436, 3443 off one 1991-92 Gale scan batch: cellsSure 76-149 of 160,
      cellsMatched 1-7, 11-24 of 28-32 lights accepted, blocks .97-1.0) gave whole other words at the lights no crossing
      read (BEGATS for REVOLT, DIAL for ISLE, URATE for YETIS, AARE for CLAD and for ONCE), none of them vetoed or
      rivalled (uncrossed's misread_rival asks the classifier, and checked_answers never ran for a paper outside
      CELLS_CLASSIFIED, full_read_answers' first line): 10 of the 12 answers of those five files that no other answer crossed
      were wrong (the five are measured: the sure share of cells 0.47-0.93, fully accepted reads' median 0.98). Where the
      classifier read, a lone answer is rare and right (unsure_lone: 2,527 of 2,559); where no pass did it is 5 times as
      common, 1,527 of 364,917 filed answers against 625 of 731,533, in 698 puzzles of every paper (12-05 list).
    An answer stands on a reading so unvouched only when another answer crosses it on the same letter; one that none
    crosses so (a lone answer, or two crossing on different letters) goes, {light: word} in info["lone"], its light blank
    for the VLM's strip read. A light of `spared` (read twice over: the VLM's, the agreed ones) stands. A reading the
    classifier vetted (info "vetoed"), or one with no blocks, is returned as read."""
    blocks = info.get("blocks")
    if not answers or info.get("refused") or info.get("heavy") or not isinstance(blocks, (int, float)) or blocks <= 0 \
            or "vetoed" in info:
        return answers, info
    lts = trove_solution_ocr.lights(grid)
    at = {}
    for k, w in answers.items():
        for rc, ch in zip(lts.get(_light_key(k), ()), w):
            at.setdefault(rc, []).append((k, ch))
    lone = {}
    for k, w in answers.items():
        cells = lts.get(_light_key(k))
        if k in spared or cells is None or len(cells) != len(w):
            continue
        if not any(o != k and ch == c for rc, c in zip(cells, w) for o, ch in at.get(rc, ())):
            lone[k] = w
    if not lone:
        return answers, info
    return ({k: w for k, w in answers.items() if k not in lone},
            {**info, "lone": {**(info.get("lone") or {}), **lone}, "accepted": info.get("accepted", 0) - len(lone)})


def held_blank_unchecked(entries, answers, grid, skip=()):
    """{light: [(index, cell, letter)]} of the answers in `answers` (but `skip`) for lights a held file's
    `entries` leave blank, the file holding some answer, each light's letters on cells no other light of
    `grid` holds, where a listed word lies one such letter off (trove_solution_ocr.one_change): the ones
    checked_answers' misread_rival reads again."""
    if not any(e.get("solution") for e in entries):
        return {}
    blank = {entry_id(e) for e in entries if not e.get("solution")}
    lts = trove_solution_ocr.lights(grid)
    on = {}
    for key, cells in lts.items():
        for rc in cells:
            on[rc] = on.get(rc, 0) + 1
    out = {}
    for k, a in answers.items():
        if k not in blank or k in skip:
            continue
        cells = [(i, rc, ch) for i, (rc, ch) in enumerate(zip(lts.get(_light_key(k), ()), a.upper())) if on[rc] == 1]
        if cells and any(i in {j for j, _, _ in cells} for i, _ in trove_solution_ocr.one_change(a.upper())):
            out[k] = cells
    return out


#: ATTESTED_LONE: a word the grid's own reader (not the VLM) read for a light with a letter nothing checks stands over the rival the
#: classifier names (misread_rival) when attested_stands. 12-10, the 54 Times puzzles 1930-86 still short of answers whose kept readings
#: held a word uncrossed left out: 16 of the words were corpus answers whose rival was no corpus answer (ALIGHTED for ALIGHTER, STRING
#: for SYRING, RAIDER for SAIDER, LAWYER for LAWVER, KELPIES for KELLIES, GAFFED for GUNNED, MARS for MALS, POOP for POOF), every one
#: right by its clue, the classifier's letter at 0.0005-0.2 (vlm_stands' own floor of VLM_RIVAL_OWN kept only 4 of the 16).
def attested_stands(word, rival, clue=None):
    """Whether `word`, the grid reader's own word for a light with a letter nothing checks, stands where misread_rival names `rival`:
    `word` is an attested answer (a corpus answer or another puzzle's filed one: a word a setter has used) and `rival` is no corpus
    answer, or both are and the clue favours `word` alone (definition linked, or its wordplay spelling it). The classifier's own
    probability of `word`'s letter is not asked (vlm_stands asks VLM_RIVAL_OWN of a VLM's word): the reader here read the letter in
    a word-level model, and a print the classifier misreads (a 1930s Times V for Y) reads a rival over it at 1.0."""
    t = trove_solution_ocr
    w, r = (word or "").upper(), (rival or "").upper()
    if not w or not r or w == r:
        return False
    if w not in t.corpus_words() and w not in t.filed_words():
        return False
    if r not in t.corpus_words():
        return True
    if not clue:
        return False
    return bool((t.definition_linked(w, clue, names=True) and not t.definition_linked(r, clue, names=True))
                or (t.clue_spells(w, clue) and not t.clue_spells(r, clue)))


def _attested_stood(named, answers, entries):
    """The lights of `named` ({light: misread_rival's rival}, words of `answers` the grid's reader gave) attested_stands keeps."""
    if not named:
        return set()
    clues = clue_texts(entries)
    return {k for k, rival in named.items() if rival and attested_stands(answers[k], rival, clues.get(k))}


def attested_lights(stats):
    """The lights of a solution reading's `stats` that uncrossed or held_blank_unchecked left out for a rival the classifier named and
    that no rival word took the place of ("uncrossed" / "unchecked" less "rivals"): the lights attested_stands may keep."""
    stats = stats or {}
    took = set(stats.get("rivals") or ())
    return sorted((set(stats.get("uncrossed") or ()) | set(stats.get("unchecked") or ())) - took)


def _light_key(lid):
    """(number, direction) of a light id "12-down"."""
    n, _, d = lid.partition("-")
    return (int(n), d) if n.isdigit() else (lid, d)
