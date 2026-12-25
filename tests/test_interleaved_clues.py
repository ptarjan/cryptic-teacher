"""INTERLEAVED_CLUES: fa.interleaved_clues flags two columns' lines laid as one clue (plain script, no pytest)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa
import puzzle_integrity as pi
import fetch_puzzle

fails = 0


def check(name, want, got):
    global fails
    if want != got:
        fails += 1
        print("FAIL", name, "want", want, "got", got)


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
for corrected, want in ((said, 0), (None, 1)):
    pi.corrected_clue = lambda pid, lid, c=corrected: c if lid == "21-down" else None
    flags = []
    pi.check_new_interleaved(None, {"id": "x-1", "source": {"retrievedFrom": sorted(pi.provenance.OCR_CHANNELS)[0]}, "entries": [
        {"number": int(k.split("-")[0]), "direction": k.split("-")[1], "clue": {"text": t}} for k, t in lights.items()]}, flags)
    check(f"the gate's flags with the correction {corrected!r}", want, len(flags))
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
        fetch_puzzle.SOURCE_CLUE_WRONG.pop(("x-2", lid), None)
    for lid in lights:
        fetch_puzzle.SOURCE_CLUE_WRONG[("x-2", lid)] = ("", text or shared[lid], "Scan reads: " + (text or shared[lid]))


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
fetch_puzzle.SOURCE_CLUE_WRONG[("x-2", "19-across")] = ("", marked["19-across"], "Scan reads: it")
check("a row does not clear a stray mark", {"19-across"}, gate(marked))
rows()
print("FAILED" if fails else "ok")
sys.exit(1 if fails else 0)
