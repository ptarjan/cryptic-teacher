"""saved_scans and the typed-page filer: a scan nobody could look at holds its page with a plain reason, whichever way it is
missing, and is never taken for a scan that shows no grid."""
import _path  # puts tools/ on sys.path

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path
from types import SimpleNamespace

HOME = tempfile.TemporaryDirectory()  # stands in for the media disk, before downloads reads where it is
MEDIA = Path(HOME.name) / "media"
os.environ["CT_DOWNLOADS"] = str(MEDIA / "cryptic-setter-data")
os.environ["CT_DESKTOP_MEDIA_COPY"] = ""

import _calls
import _typed_sample as sample
import downloads
import file_archive_org_puzzles as fa
import file_held_copies as held
import file_typed_pages as typed
import gale_listener as gl
import grids_apart
import saved_scans
from test_typed_dry_run import PUZZLE

SCAN = b"%PDF a page"
SHA = hashlib.sha256(SCAN).hexdigest()
CANT = "held: the page's scan can't be reached: "


def saved(folder, name, data=SCAN):
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(data)
    return folder / name


def test_each_way_a_scan_can_be_missing_has_its_own_reason(tmp_path):
    folder = tmp_path / "Listener"
    assert saved_scans.local(folder, "a.pdf") == (None, "the folder of saved pages is not on this machine (Listener)")
    folder.mkdir()
    assert saved_scans.local(folder, "a.pdf") == (None, "a.pdf is not in the folder of saved pages")
    (folder / "a.pdf").symlink_to(folder / saved_scans.PLACEHOLDER)
    assert saved_scans.local(folder, "a.pdf") == (None, "a.pdf is not copied to this machine yet")
    saved(folder, "b.pdf", b"")
    assert saved_scans.local(folder, "b.pdf") == (None, "the saved file b.pdf is empty")
    there = saved(folder / "Fetched", "c.pdf")
    assert saved_scans.local(folder, "c.pdf") == (None, "c.pdf is not in the folder of saved pages")
    assert saved_scans.local(folder, "c.pdf", ("", "Fetched")) == (there, None)


def test_a_scan_not_here_is_copied_over_checked_and_deleted():
    asked = []

    def fetch(names):
        asked.append(names)
        return {n: SCAN for n in names if "/Fetched/" in n}
    scans = saved_scans.Scans(fetch)
    folder = downloads.GALE_CROSSWORDS / "Listener"
    got, lacking = scans.named(folder, {"a.pdf": SHA, "b.pdf": "0" * 64}, ("", "Fetched"))
    assert asked == [["Gale crosswords/Listener/a.pdf", "Gale crosswords/Listener/Fetched/a.pdf",
                      "Gale crosswords/Listener/b.pdf", "Gale crosswords/Listener/Fetched/b.pdf"]]
    assert list(got) == ["a.pdf"] and got["a.pdf"].read_bytes() == SCAN
    assert lacking == {"b.pdf": "the desktop's copy of b.pdf is not the file our reader read"}
    scans.clear()
    assert not got["a.pdf"].exists()
    # what is not the media folder's is never asked for
    assert saved_scans.Scans(None).named(Path(HOME.name) / "else", {"a.pdf": SHA})[0] == {}


def test_a_desktop_that_does_not_answer_is_said_to_be_why():
    def fetch(names):
        raise OSError("no route")
    got, lacking = saved_scans.Scans(fetch).named(downloads.GALE_CROSSWORDS / "Listener", {"a.pdf": SHA})
    assert not got and lacking["a.pdf"].endswith("and the desktop's copy could not be asked: no route")


def test_the_desktop_is_asked_by_stdin_for_names_with_spaces(tmp_path, monkeypatch):
    import desktop_hosts
    saved(tmp_path / "Gale crosswords" / "Listener", "a.pdf")
    ran = subprocess.run

    def run(command, input, **how):
        assert "Gale" not in command[-1] and command[-2] == "desk"
        return SimpleNamespace(stdout=ran(["tar", "-C", str(tmp_path), "--ignore-failed-read", "-cf", "-", "-T", "-"],
                                          input=input, capture_output=True).stdout, returncode=0)
    monkeypatch.setattr(desktop_hosts, "remotes", lambda: ["desk"])
    monkeypatch.setattr(subprocess, "run", run)
    names = ["Gale crosswords/Listener/a.pdf", "Gale crosswords/Listener/none.pdf"]
    assert saved_scans.from_desktop(names) == {}  # local_config names no copy
    monkeypatch.setattr(saved_scans.local_config, "get", lambda key: "box:/media")
    assert saved_scans.from_desktop(names) == {names[0]: SCAN}
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: SimpleNamespace(returncode=255, stdout=b"", stderr=b"x\nno route\n"))
    try:
        saved_scans.from_desktop(names)
    except OSError as e:
        assert str(e) == "no route"
    else:
        raise AssertionError("an ssh failure must not read as a scan the desktop lacks")


def listener(tmp_path, monkeypatch, numbers=True, ledgered=True, grids=lambda path, sha: [], away=False):
    """The filer's row for No 9001, typed alike by two readers and with a stored reading of ours."""
    gl.STORE.mkdir(parents=True, exist_ok=True)
    (gl.STORE / "listener-9001.json").write_text(json.dumps({**sample.fact(PUZZLE)["reading"], "clues": {
        f"{e['number']}-{e['direction']}": e["clue"] for e in PUZZLE["entries"]}}))
    row = {"sha": SHA, "file": "a.pdf", "number": 9001, "why": None}
    (gl.STORE / gl.LEDGER).write_text(json.dumps(row) + "\n" if ledgered else "")
    sample.lay(PUZZLE, tmp_path / "typed", numbers=numbers)
    for reader in ("one", "two"):  # each one's own answer: two typings that agree
        (tmp_path / "typed" / reader / f"{PUZZLE['id']}.answer.json").write_text(json.dumps({"model": reader, "text": "{}"}))
    (tmp_path / "repo" / "puzzles" / "listener").mkdir(parents=True, exist_ok=True)  # the light checkout has no puzzles/
    monkeypatch.setattr(fa, "ROOT", tmp_path / "repo")
    monkeypatch.setattr(held, "filed_ids", lambda *a, **k: set())
    monkeypatch.setattr(grids_apart, "page_grids", grids)
    out = tmp_path / "out.jsonl"
    more = []
    if away:
        (tmp_path / "away.json").write_text(json.dumps({"listener-9001": ["the picture"]}))
        more = ["--away", str(tmp_path / "away.json")]
    typed.main(["--readings", str(tmp_path / "typed"), "--out", str(out), *more])
    return json.loads(out.read_text())


def test_a_listener_whose_folder_is_not_mounted_is_held(tmp_path, monkeypatch):
    """Its grid list was empty, as if the scan had been searched and showed none, and the readers' word filed it."""
    assert not gl.SAVED.exists()
    for numbers in (True, False):
        row = listener(tmp_path, monkeypatch, numbers)
        assert row["result"] == CANT + "the folder of saved pages is not on this machine (Listener)", row


def test_a_listener_whose_file_is_missing_or_ledgered_nowhere_is_held(tmp_path, monkeypatch):
    saved(gl.SAVED, "another.pdf")
    assert listener(tmp_path, monkeypatch)["result"] == CANT + "a.pdf is not in the folder of saved pages"
    assert listener(tmp_path, monkeypatch, ledgered=False)["result"].startswith("held: no saved page is on record for the number")


def test_a_listener_whose_search_fails_is_not_filed(tmp_path, monkeypatch):
    path = saved(gl.SAVED / gl.FETCHED, "a.pdf")

    def fails(page, sha):
        raise subprocess.CalledProcessError(1, "grids_apart")
    row = listener(tmp_path, monkeypatch, grids=fails)
    path.unlink()
    assert row["result"].startswith("error: CalledProcessError"), row


def test_a_listener_searched_and_with_no_grid_says_so(tmp_path, monkeypatch):
    path = saved(gl.SAVED / gl.FETCHED, "a.pdf")
    looked = []
    row = listener(tmp_path, monkeypatch, grids=lambda page, sha: looked.append((page, sha)) or [])
    path.unlink()
    assert looked == [(path, SHA)] and row["scans"] == {"searched": 1, "grids": 0} and CANT not in row["result"], row


def test_a_run_away_from_home_needs_no_scan(tmp_path, monkeypatch):
    row = listener(tmp_path, monkeypatch, away=True)
    assert CANT not in row["result"] and "scans" not in row, row


def test_a_mephisto_or_jumbo_whose_file_is_missing_is_held():
    folder = downloads.GALE_CROSSWORDS / "Mephisto" / "Fetched"
    reader = SimpleNamespace(SAVED=folder, load_ledger=lambda: {"a.pdf": {"file": "a.pdf", "number": 7, "date": "2001-01-07"},
                                                                "b.pdf": {"file": "b.pdf", "number": None}})
    rows = typed.saved_pages(reader)
    assert list(rows) == [7]  # known by its ledger, reached or not
    assert typed.reached_pages(saved_scans.Scans(), reader, rows[7]) \
        == (None, None, CANT + "the folder of saved pages is not on this machine (Fetched)")
    path = saved(folder, "a.pdf")
    assert typed.reached_pages(saved_scans.Scans(), reader, rows[7]) == (rows[7], {"a.pdf": path}, None)
    assert typed.reached_pages(saved_scans.Scans(), reader, []) == ([], {}, None)


def test_an_editions_page_with_no_leaf_here_is_held(tmp_path):
    """A grid told from the picture was filed with the picture never asked for."""
    edition = "GaleIndependentSunday2008UKEnglish/2008-06-22"
    grid = ["." * 15 if r % 2 == 0 else ".#" * 7 + "." for r in range(15)]
    at = tmp_path / edition
    at.mkdir(parents=True)
    (at / "pages.json").write_text("{}")
    stub = SimpleNamespace(CACHE=tmp_path, CROPS=tmp_path, PAGE_URL=fa.PAGE_URL, paper_of=fa.paper_of,
                           edition_date=fa.edition_date, filing_series=fa.filing_series, build=fa.build)
    pages = {edition: (edition, {"number": 958, "leaf": 0}, "", {"number": 958, "leaf": 0})}
    for grids, told in (({}, grid), ({"one": grid, "two": grid}, None)):
        assert typed.new_copy(stub, pages, grids, told=told, series="indysunday")[2] \
            == CANT + "leaf_0000.jpg is not in the folder of saved pages"
    saved(at, "leaf_0000.jpg")
    assert typed.new_copy(stub, pages, {}, told=grid, series="indysunday")[2] is None


if __name__ == "__main__":
    _calls.run(globals())
