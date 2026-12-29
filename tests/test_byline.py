"""Plain ok/FAIL checks of tools/byline.py and the TLS byline pattern (no pytest)."""
import sys
from pathlib import Path
import _path  # puts tools/ on sys.path
import byline
from _check import got_want_line as check, fails

check("independent weekday", byline.name_in("No.5466 Saturday 24 April by Phi ACROSS"), "Phi")
check("upper BY", byline.name_in("CRYPTIC CROSSWORD 7344 BY PHI ACROSS"), "Phi")
check("ft set by", byline.name_in("CROSSWORD No.7,124 Set by CINEPHILE"), "Cinephile")
check("not a day", byline.name_in("solutions received by Wednesday March 23"), None)
check("ft 1980 unprinted", byline.is_unprinted("ftcryptic", "1982-01-02"), True)
check("ft 1990 printed", byline.is_unprinted("ftcryptic", "1990-01-02"), False)
check("tls 2008 unprinted", byline.is_unprinted("tls", "2008-05-16"), True)
check("independent printed", byline.is_unprinted("independent", "2004-04-24"), False)

class Paper:
    """The filer's side of byline.of_typed_page: no picture at hand, the series' files naming two setters."""
    CACHE = Path("/nowhere")

    def page(self, d, leaf):
        raise OSError

    def byline(self, img, hit, series, day):
        return hit.get("setterRead")

    def setters(self, series):
        return {None, "Dinmutz", "Quixote"}


def of(noted=(), read=None, setter=None, series="ftcryptic", date="1990-05-03"):
    hit = {"box": [0, 0, 1, 1], "leaf": 0, **({"setterRead": read} if read else {})}
    return byline.of_typed_page(Paper(), {"id": f"{series}-1", "date": date, "setter": setter},
                                ("Item/day", {"leaf": 0}, "", hit), noted)


check("typed page: our reading's", of(read="Dinmutz"), "Dinmutz")
check("typed page: the copy's kept", of(read="Dinmutz", setter="Dante"), None)
check("typed page: a note's known name", of(["Set by DINMUTZ", None]), "Dinmutz")
check("typed page: any paper", of(["Quixote"], series="indysunday", date="2009-09-27"), "Quixote")
check("typed page: an unknown name", of(["Dimnutz"]), None)
check("typed page: notes differ", of(["Dinmutz", "Quixote"]), None)
sys.exit(1 if fails else 0)
