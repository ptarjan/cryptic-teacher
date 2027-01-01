"""INTERLEAVED_CLUES: fa.interleaved_clues flags two columns' lines laid as one clue (plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_typed_pages
import file_archive_org_puzzles as fa
import puzzle_integrity as pi
import source_rows
from _check import quiet_want_got_args as check, fails


glued = {
    "9a": "Rebellion: it would 23A boat, scene of final impossible to settlement described, it except as 24To have done this with the enemy",
    "23a": "A boat, scene of final impossible to settlement described, it except as",
    "1d": "Downy. 6'Match without",
    "2d": "They would only in Yorkshire (two notice a food short words). age at the end",
    "3d": "It was certainly a across the columns very dark horse",
    "4d": "Petty perhaps, but 8He shows con-still serious",
}
check("glued clues flagged", {"9a", "23a", "1d", "2d", "3d", "4d"}, set(fa.interleaved_clues(glued)))
clean = {
    "1a": "Famous female linguist.",
    "5a": "10 across suggests one too many perhaps.",
    "6d": "Match without a foul? (two words).",
    "7d": "Fish, see 23A for the other, and 9D too (5)",
    "8d": "Double (take two words)",
    "9d": "Famous female linguist.",
    "26a": "(K) King (1050) in check in citadel",
}
check("clean clues not flagged", {}, fa.interleaved_clues(clean))

# A number inside a clue passes the write gate only as a printed reference: the text its page-read correction gives, naming a light.
lights = {"21-down": "Reduce 6D first to extract gunge", "6-down": "Furious with Port Corporation"}
said = lights["21-down"]
check("a corrected clue's reference to a light passes", True, pi.printed_reference("x-1", "21-down", lights, said))
check("the same words with no such correction do not", False, pi.printed_reference("x-1", "21-down", lights, "Reduce it"))
check("nor with no correction at all", False, pi.printed_reference("x-1", "21-down", lights))
check("nor when no light has that number", False, pi.printed_reference("x-1", "21-down", {"21-down": said}, said))
glue = "Look at 24To have done this"
check("nor a number glued to a word", False, pi.printed_reference("x-1", "9-across", {"9-across": glue, "24-across": "To"}, glue))
# A number and direction that name a light with a clue of its own are the setter's words (listener-1951 18-down, 2152 12-across).
own = {"18-down": "What 37D may eventually do", "37-down": "Leave the stage", "37-across": "Fine old horse",
       "12-across": "The bird following 44A is a slut", "44-across": "A sudden sharp blow"}


def without(light):
    return {k: t for k, t in own.items() if k != light}


check("a number that names a light", [True, True], [pi.names_a_light(k, own, set(own)) for k in ("18-down", "12-across")])
check("no such light", False, pi.names_a_light("18-down", own, set(own) - {"37-down"}))
check("the light named holds no clue", False, pi.names_a_light("18-down", without("37-down"), set(own)))
check("the number's other light holds none", False, pi.names_a_light("18-down", without("37-across"), set(own)))
check("the clue's own number", False, pi.names_a_light("37-down", {**own, "37-down": "What 37D may do"}, set(own)))
for held in ("A boat, scene of final", "Vessel seen in boat, scene of final"):
    run_in = {"9-across": "Rebellion: it would 23A boat, scene of final", "23-across": held}
    check(f"a clue run in, beside {held!r}", False, pi.names_a_light("9-across", run_in, set(run_in)))
# "Be first to arrive" holds the words after 21 down's "6D", so names_a_light refuses it and only the correction lets it pass.
for corrected, light6, want in ((said, "Be first to arrive", 0), (None, "Be first to arrive", 1),
                                (None, "Furious with Port Corporation", 0)):
    lights["6-down"] = light6
    pi.corrected_clue = lambda pid, lid, c=corrected: c if lid == "21-down" else None
    flags = []
    pi.check_new_interleaved(None, {"id": "x-1", "source": {"retrievedFrom": sorted(pi.provenance.OCR_CHANNELS)[0]}, "entries": [
        {"number": int(k.split("-")[0]), "direction": k.split("-")[1], "clue": {"text": t}} for k, t in lights.items()]}, flags)
    check(f"the gate's flags with the correction {corrected!r}", want, len(flags))
# A typed page's clue that two readings of the page agree on and a closer look reads the same (file_typed_pages
# printed_repeats): the number it prints names a light (sundaytimes-1256 2d).
# 20 down holds the words "as a" after "20D", so names_a_light refuses the clue and only the closer look lets it pass.
typed = {"2-down": "Just fancy a composite 20D as a bogy.", "20-down": "Such as a real beauty."}
pi.corrected_clue = lambda pid, lid: None
run_in = {**typed, "2-down": "Just fancy 20 Such as a real beauty"}
alone = {"2-down": typed["2-down"]}
for by, texts, want in ((["sonnet", "eye"], typed, set()), (["sonnet"], typed, {"2-down"}), (["sonnet"], run_in, {"2-down"}),
                        (["sonnet"], {**typed, "20-down": ""}, {"2-down"}), (["sonnet"], alone, {"2-down"}),
                        (["sonnet", "eye"], alone, {"2-down"})):
    puzzle = {"id": "x-1", "source": {"retrievedFrom": sorted(pi.provenance.OCR_CHANNELS)[0]}, "entries": [
        {"number": int(k.split("-")[0]), "direction": k.split("-")[1], "clue": {"text": t}} for k, t in texts.items()]}
    file_typed_pages.printed_repeats(puzzle, {k: by for k in texts}, {"sonnet": None})
    flags = []
    pi.check_new_interleaved(None, puzzle, flags)
    check(f"a printed reference read by {by}, lights {sorted(texts)}", want, {f[2].split(":")[0] for f in flags})
flags = []
pi.check_new_interleaved(None, {"id": "x-1", "source": {"retrievedFrom": sorted(pi.provenance.OCR_CHANNELS)[0]}, "entries": [
    {"number": n, "direction": d, "clue": {"text": "?"}} for n, d in ((11, "across"), (13, "down"))]}, flags)
check("two clues printed as a bare question mark (ftcryptic-9280) are no run-in", 0, len(flags))
# Two clues with no word in them (pictures, dashes): neither opens on the other, and the gate does not fall over.
flags = []
pi.check_new_interleaved(None, {"id": "x-1", "source": {"retrievedFrom": sorted(pi.provenance.OCR_CHANNELS)[0]}, "entries": [
    {"number": n, "direction": "across", "clue": {"text": "--"}} for n in (1, 4)]}, flags)
check("two wordless clues", [], flags)
# Clues a paper prints sharing words (telegraph-9031's 19a and 22a), one opening on the whole of another, or on a word
# and the whole of another: each stands where its own source_clue_wrong row prints exactly that text, and only there.
shared = {"19-across": "It would take a pro to make him discontinue meetings",
          "22-across": "It would take a pro to make him one to give an assurance",
          "1-down": "Member of the family", "2-down": "Member of the family who gives nothing away",
          "3-down": "Obviously not the proper thing", "4-down": "Gay obviously not the proper thing"}


def gate(texts):
    flags = []
    pi.check_new_interleaved(None, {"id": "x-2", "source": {"retrievedFrom": sorted(pi.provenance.OCR_CHANNELS)[0]},
        "entries": [{"number": int(k.split("-")[0]), "direction": k.split("-")[1], "clue": {"text": t}}
                    for k, t in texts.items()]}, flags)
    return {f[2].split(":")[0] for f in flags}


def rows(*lights, text=None):
    for lid in shared:
        source_rows.SOURCE_CLUE_WRONG.pop(("x-2", lid), None)
    for lid in lights:
        source_rows.SOURCE_CLUE_WRONG[("x-2", lid)] = ("", text or shared[lid], "Scan reads: " + (text or shared[lid]))


every = {"19-across", "22-across", "2-down", "4-down"}
rows()
check("printed alike, no row", every, gate(shared))
rows(*every)
check("each with its row", set(), gate(shared))
check("and the reader's rule reads the same rows", {}, fa.interleaved_clues(shared, "x-2"))
rows("19-across", "2-down", "4-down")
check("a row on one of a pair clears that one alone", {"22-across"}, gate(shared))
rows("19-across", text="It would take a pro to make him discontinue meeting")
check("a row printing other words clears nothing", every, gate(shared))
marked = dict(shared, **{"19-across": shared["19-across"] + " across the columns"})
rows(*every)
source_rows.SOURCE_CLUE_WRONG[("x-2", "19-across")] = ("", marked["19-across"], "Scan reads: it")
check("a row does not clear a stray mark", {"19-across"}, gate(marked))
rows()
remark = {"9-across": "Servant (that's an old word) in send", "10-across": "Servant (one of the four words) in send"}
check("a remark on a clue's own word is no count", {"10-across"}, gate(remark))
seen, source_rows.seen_print = source_rows.seen_print, lambda text: text == "The tailor's perquisite; it's 7D too"
numbered = {"3d": "The tailor's perquisite; it's 7D too", "4d": "The tailor's pay; it's 7D too"}
check("a number seen printed in the clue is the clue's", {"4d"}, set(fa.interleaved_clues(numbered)))
source_rows.seen_print = seen
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
