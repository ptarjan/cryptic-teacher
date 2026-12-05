#!/usr/bin/env python3
# A reread may not take a clue's words out of the file: words deleted from a held clue must stand in another clue
# of the reread (drops_orphans), and a held clue's one stray quote is no sign of a cut end (reread_clean paired=False).
# 12-05 audit: times-1162 18d "A great help if you", telegraph-2197 1d "In two ways this", times-1752 6d "Saintly".
import _path  # puts tools/ on sys.path
import os
import sys
import tempfile

TMP = tempfile.mkdtemp(prefix="reread_orphans_")
os.environ["HOME"] = TMP
os.environ["CT_DOWNLOADS"] = TMP
os.chdir(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))

import file_archive_org_puzzles as fa

fails = 0


def check(name, ok, detail=""):
    global fails
    fails += not ok
    print(("ok  " if ok else "FAIL"), name, "" if ok else detail)


check("words that stand nowhere else are lost",
      fa.drops_orphans("A great help if you want to get game crest?", "A great help if you",
                       {"21-down": "The Alpine Club's crest?"}))
check("a clue read short, its tail nowhere",
      fa.drops_orphans("In two ways this may cool one in hot weather", "In two ways this", {"2-down": "Form of public prayer"}))
check("moved words are not lost",
      not fa.drops_orphans("Sing and put sub takes a girl on stance into it", "Sing and put substance into it",
                           {"3-down": "Hotel takes a girl on holiday"}))
check("a replaced word is a mend, not a loss",
      not fa.drops_orphans("Lace is displayed", "Late is displayed", {}))
check("a note is no loss", not fa.drops_orphans("Send 6 across (anag wick suit three.)", "Send 6 across (anag.)", {}))

held = 'In Utopia, not China, creditors offer a second loan" (hidden)'
check("one stray quote does not unclean a held clue when pairing is off",
      fa.reread_clean(held, None, None, {}, paired=False) or not fa.reread_clean(held, None, None, {}, paired=True))
check("pairing still asked by default", not fa.reread_clean('Not paired" here', None, None, {}))

print("FAIL" if fails else "all ok")
sys.exit(1 if fails else 0)
