"""A page whose squares each take the symbol of a chemical element, of one letter or two (Listener 1635: "The lights consist of sequences
of symbols for the elements, one symbol appearing in each square ... The symbol of each element from At. Nos. 1 to 92 occurs at least once").

The preamble's own count is what checks the squares an answer is cut into: every square holds one symbol, the two answers that cross
at a square have the same one there, and all 92 are somewhere in the grid."""
import re

import preamble_grants

STATED = re.compile(r"\bsymbols? (?:for|of) (?:the )?elements\b[^.;]{0,20}\bone symbol appearing in each square\b"
                    r".*\bsymbol of each element from At\. Nos\. 1 to 92 occurs at least once\b", re.I | re.S)
#: By atomic number, from 1. Argon was A until 1957, and a page may have either.
SYMBOLS = ("H HE LI BE B C N O F NE NA MG AL SI P S CL AR K CA SC TI V CR MN FE CO NI CU ZN GA GE AS SE BR KR RB SR Y ZR NB MO TC RU RH PD "
           "AG CD IN SN SB TE I XE CS BA LA CE PR ND PM SM EU GD TB DY HO ER TM YB LU HF TA W RE OS IR PT AU HG TL PB BI PO AT RN FR RA "
           "AC TH PA U").split()
OLDER = {"A": "AR"}


def stated(puzzle):
    return bool(STATED.search(preamble_grants.stated(puzzle or {})))


def unproved(held):
    """Why the squares `held` ({square: {entry id: what its answer puts there}}) of a complete fill are not such a page's, or None."""
    clash = sorted(c for c, at in held.items() if len(set(at.values())) > 1)
    if clash:
        return f"the answers put different symbols in {clash}"
    there = {OLDER.get(part, part) for at in held.values() for part in at.values()}
    if odd := sorted(there - set(SYMBOLS)):
        return f"{', '.join(odd)} is the symbol of no element from 1 to 92"
    if lost := [s for s in SYMBOLS if s not in there]:
        return f"the preamble has every element from 1 to 92 in the grid, and {', '.join(lost)} is not"
    return None
