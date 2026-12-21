import sys
sys.path.insert(0, "tools")
import ocr_clues

for text in ("American location on 0844 836 9769. Service Please note", "Better deal arranged by 01773 836000 Quote OT 78",
             "Single clues 09068 446 001. All A being coached", "Check today's answers by ringing 09015 622194. Calls"):
    assert ocr_clues.bled(text), text
for text in ("American location giving Apache key base possibly", "Year of the Armada 1588 or 1066 and 1945 in all",
             "978-0991245260 for the latest recycling bins", "Dad's army 24 7 365 rule 12345"):
    assert not ocr_clues.phone_in(text), text
print("telephone numbers in a clue: ok")
