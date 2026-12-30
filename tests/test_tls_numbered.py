"""The number a TLS page heads itself by beats its Gale citation where the date order fits it (tls-629, cited as 639)."""
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import file_archive_org_puzzles as fa
import file_typed_pages as ft


def test_page_number_beats_citation_in_date_order():
    d = datetime.date
    held = {628: d(2005, 12, 9), 630: d(2005, 12, 23)}
    cited = (639, d(2005, 12, 16))
    assert ft.tls_numbered(fa, cited, 629, "", held)
    assert not ft.tls_numbered(fa, cited, 627, "", held)
    assert not ft.tls_numbered(fa, cited, 629, "2005-12-23", held)


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
