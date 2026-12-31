"""tools/cards_back.py: the social cards of the last site built, put back when the cache that held them is gone.

The archive is made here as GitHub hands it over: a zip of one stored, streamed file, the site's sorted tar.
"""
import io
import json
import pathlib
import struct
import sys
import tarfile
import zipfile

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "tools"))
import cards_back


def png(text=b"", size=cards_back.SIZE):
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", *size) + text


class Stream(io.BytesIO):
    """A download: read forwards only, and how far."""

    def seekable(self):
        return False


class Out(io.RawIOBase):
    """Where a zip is written that cannot go back, so that its sizes follow the file, as in GitHub's."""

    def __init__(self):
        self.got = b""

    def writable(self):
        return True

    def write(self, data):
        self.got += bytes(data)
        return len(data)


def archive(files, method=zipfile.ZIP_STORED):
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as t:
        for name in sorted({str(pathlib.PurePosixPath(f).parent) for f in files}):
            d = tarfile.TarInfo("./" + name)
            d.type = tarfile.DIRTYPE
            t.addfile(d)
        for name in sorted(files):
            info = tarfile.TarInfo("./" + name)
            info.size = len(files[name])
            t.addfile(info, io.BytesIO(files[name]))
    out = Out()
    with zipfile.ZipFile(out, "w", method) as z, z.open("artifact.tar", "w") as f:
        f.write(tar.getvalue())
    return out.got


def artifact(id, size, branch="master", fork=False, expired=False):
    return {"id": id, "size_in_bytes": size, "expired": expired, "created_at": "2026-12-31T13:58:23Z",
            "workflow_run": {"head_branch": branch, "repository_id": 1, "head_repository_id": 2 if fork else 1, "head_sha": "a" * 40}}


def github(files, artifacts, asked):
    def ask(path):
        asked.append(path)
        if path.endswith("/zip"):
            return Stream(archive(files))
        return Stream(json.dumps({"artifacts": artifacts}).encode())
    return ask


SITE = {"index.html": b"home", "og.png": png(b"site"), "og/1.png": png(b"one"), "og/2.png": png(b"two"),
        "og/page/help.png": png(b"help"), "og/page/cards.json": b"{}", "og/3.png": b"<html>", "puzzles/1.html": b"page"}


def test_the_cards_that_are_missing_come_back_and_nothing_else(tmp_path):
    (tmp_path / "og").mkdir()
    (tmp_path / "og" / "2.png").write_bytes(b"drawn since")
    asked = []
    assert cards_back.main(["o/r"], tmp_path, github(SITE, [artifact(7, 10)], asked)) == 0
    got = {str(p.relative_to(tmp_path)): p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}
    assert got == {"og/1.png": png(b"one"), "og/2.png": b"drawn since", "og/page/help.png": png(b"help")}
    assert asked[-1] == "o/r/actions/artifacts/7/zip"


def test_with_the_cache_there_nothing_is_asked(tmp_path, monkeypatch):
    monkeypatch.setattr(cards_back, "ENOUGH", 1)
    (tmp_path / "og").mkdir()
    (tmp_path / "og" / "1.png").write_bytes(png())
    asked = []
    assert cards_back.main(["o/r"], tmp_path, github(SITE, [artifact(7, 10)], asked)) == 0 and not asked


def test_the_largest_of_our_own_master_sites_is_taken():
    full = artifact(1, 72)
    kept = [artifact(2, 68), full, artifact(3, 99, fork=True), artifact(4, 99, branch="x"), artifact(5, 99, expired=True)]
    assert cards_back.fullest(kept) is full
    assert cards_back.fullest(kept[2:]) is None


def test_no_site_kept_is_said_and_fails(tmp_path):
    assert cards_back.main(["o/r"], tmp_path, github(SITE, [], [])) == 1


def test_reading_stops_at_the_end_of_the_cards():
    site = Stream(archive({**SITE, **{f"puzzles/{n}.html": b"x" * 100_000 for n in range(50)}}))
    size = len(site.getvalue())
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        assert cards_back.take(cards_back.open_tar(site), pathlib.Path(folder)) == 3
    assert site.tell() < size / 10


def test_no_name_in_the_archive_leads_out_of_the_cards_folder(tmp_path):
    names = ["og/../../x.png", "og/page/../../../x.png", "og/a/b.png", "../og/x.png", "og/.hidden.png"]
    tar = io.BytesIO()
    with tarfile.open(fileobj=tar, mode="w") as t:
        for name in names:
            info = tarfile.TarInfo("./" + name)
            info.size = len(png())
            t.addfile(info, io.BytesIO(png()))
        link = tarfile.TarInfo("./og/link.png")
        link.type, link.linkname = tarfile.SYMTYPE, "/etc/passwd"
        t.addfile(link)
    tar.seek(0)
    with tarfile.open(fileobj=tar, mode="r|") as t:
        assert cards_back.take(t, tmp_path) == 0
    assert not list(tmp_path.rglob("*"))


def test_an_archive_of_another_form_is_refused():
    try:
        cards_back.open_tar(Stream(archive(SITE, zipfile.ZIP_DEFLATED)))
    except ValueError as e:
        assert "stored" in str(e)
    else:
        raise AssertionError("a deflated archive was read as a tar")


if __name__ == "__main__":
    import _calls
    _calls.run(globals())
