"""A page in an alphabet of its own signs, with some lights entered upside-down as wholes (Listener 2979, More's Utopian alphabet: "he has inserted
half the Across and half the Down lights upside-down"): the light is read from its other end, and each sign, turned, is another letter's. LYNX goes in as UPYL.

The puzzle files `turnedAlphabet`: {"words": the preamble's own, "signs": the name of the signs the app draws (web/app/turned.js), "letters": the
alphabet, "turns": the pairs that turn into one another}. A letter in no pair looks the same turned. A square holds the letter its sign is when the page is
upright; a pair such as "AV", whose V the alphabet has not, names a turned A, which is no upright letter. So two lights that cross agree when they hold
the same letter. A light entered upside-down has the answer in `alteration.from`, with the step `turnedOver`."""
import re

import groups
import preamble_grants

STATED = re.compile(r"\blights\b[^.;]*\bupside[- ]down\b", re.I)


def table(turned):
    """letter -> the letter it is with the page turned."""
    out = {c: c for c in turned["letters"]}
    for a, b in turned["turns"]:
        out[a], out[b] = b, a
    return out


def turned_over(turned, word):
    """`word` entered upside-down, as its squares hold it; None where a letter is not one of the alphabet."""
    turn = table(turned)
    return "".join(turn[c] for c in reversed(word)) if word and set(word) <= set(turned["letters"]) else None


def turns(puzzle):
    """The `turnedOver` op of a puzzle that files `turnedAlphabet`."""
    return lambda before, after: turned_over(puzzle["turnedAlphabet"], before) == after


def faults(puzzle):
    """What is wrong with the `turnedAlphabet` a puzzle files, and with the solved lights that are in no letters of it."""
    if "turnedAlphabet" not in puzzle:
        return []
    turned, said, out = puzzle["turnedAlphabet"], preamble_grants.stated(puzzle), []
    if not STATED.search(said):
        out.append("turnedAlphabet: the preamble does not have lights entered upside-down")
    if " ".join(turned["words"].split()) not in " ".join(said.split()):
        out.append("turnedAlphabet: its `words` are not in the preamble")
    if ("shown" in turned or "unnamed" in turned) and turned.get("after", "\0") not in puzzle.get("preamble", ""):
        out.append("turnedAlphabet: the words its signs stand `after` are not in the preamble")
    paired = "".join(turned["turns"])
    if len(set(paired)) != len(paired) or len(set(turned["letters"])) != len(turned["letters"]):
        out.append("turnedAlphabet: a letter is named twice in `letters` or `turns`")
    if any(not set(pair) & set(turned["letters"]) for pair in turned["turns"]):
        out.append("turnedAlphabet: a pair of `turns` has no letter of the alphabet")
    if out:
        return out
    for e in puzzle.get("entries") or []:
        entered = e.get("solution") or ""
        if strange := sorted(set(entered) - set(table(turned))):
            out.append(f"{groups.entry_id(e)}: {entered} has {''.join(strange)}, which no sign of the alphabet is, upright or turned")
        elif not set(entered) <= set(turned["letters"]) and not (e.get("alteration") or {}).get("from"):
            out.append(f"{groups.entry_id(e)}: {entered} has a turned sign, and no `alteration` says which answer it is upside-down")
    return out
