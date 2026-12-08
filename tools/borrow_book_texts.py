#!/usr/bin/env python3
"""Borrow archive.org books one at a time and save each one's page text to disk.

Standalone on purpose: standard library only, no local imports, no sourcing, so
the vault can pin this one file as the only code that sees the archive.org
password. It does the archive.org login, the loan, the page-text fetches and
the return, and nothing else: no reading, no filing, no git, no network but
archive.org. Reading and pushing run afterwards from the saved text with no
login (tools/acquire_books.sh --reads).

    secret.py run internet-archive --env IA_USERNAME=username --stdin=password -- \
        python3 tools/borrow_book_texts.py --out DIR ID [ID ...]

The password is read from stdin; the username from $IA_USERNAME (or --user).
Neither is printed, and neither it nor the session is written anywhere: the
cookies live in this process only. DIR/<id>.txt (pages joined by form feed, the
same text tools/fetch_ia_book.py saves) is written whole and atomically, only
after every page was read. tools/book_queue.py --adopt DIR files them as the
books' text.

Exit: 0 every book saved or skipped with its reason printed; 3 archive.org's
lending limit (the rest are not asked for); 1 login failure or anything
unexpected. A loan is returned on every path out, including Ctrl-C.
"""
import argparse
import http.cookiejar
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

BASE = "https://archive.org"
UA = "cryptic-teacher book reader (archive.org lending)"
TIMEOUT = 60
PAGE_PAUSE = 1.5
BOOK_PAUSE = 30
PAGE_RETRY_PAUSES = (30, 120)
LIMIT_REFUSED = 3


class Refused(Exception):
    pass


class Client:
    def __init__(self):
        jar = http.cookiejar.CookieJar()
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
        self.opener.addheaders = [("User-Agent", UA)]

    def call(self, url, form=None, body=None, headers=None):
        """(status, bytes); HTTP errors come back as their status, not raised."""
        data = urllib.parse.urlencode(form).encode() if form is not None else body
        req = urllib.request.Request(url, data=data, headers=headers or {})
        try:
            with self.opener.open(req, timeout=TIMEOUT) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as err:
            return err.code, err.read()

    def login(self, user, password):
        status, raw = self.call(f"{BASE}/services/csrf-token")
        token = json.loads(raw)["value"]["token"]
        body = json.dumps({"username": user, "password": password, "t": token}).encode()
        status, raw = self.call(f"{BASE}/services/account/login/", body=body, headers={
            "Content-Type": "application/x-www-form-urlencoded", "X-Csrf-Token": token})
        try:
            result = json.loads(raw)
        except ValueError:
            raise SystemExit(f"archive.org login returned no JSON (HTTP {status})")
        if not result.get("success"):
            raise SystemExit("archive.org login failed: " + str(result.get("value", "unknown")))

    def loan(self, action, identifier):
        return self.call(f"{BASE}/services/loans/loan/", form={"action": action, "identifier": identifier})


def page_text(xml_bytes):
    """One page's OCR text from its djvu.xml (empty where there is none)."""
    if not xml_bytes.strip():
        return ""
    try:
        hidden = ET.fromstring(xml_bytes).find("HIDDENTEXT")
    except ET.ParseError:
        return ""
    if hidden is None:
        return ""
    paragraphs = []
    for region in hidden.iter("REGION"):
        for para in region.findall("PARAGRAPH"):
            lines = [" ".join(w.text or "" for w in line.findall("WORD")) for line in para.findall("LINE")]
            text = "\n".join(line for line in lines if line)
            if text:
                paragraphs.append(text)
    return "\n\n".join(paragraphs)


def full_text(client, identifier):
    status, raw = client.call(f"{BASE}/metadata/{urllib.parse.quote(identifier)}")
    if status != 200:
        raise SystemExit(f"metadata for {identifier}: HTTP {status}")
    meta = json.loads(raw)
    server, item_dir = meta.get("server"), meta.get("dir")
    count = meta.get("metadata", {}).get("imagecount")
    if not (server and item_dir and count):
        raise SystemExit(f"metadata for {identifier} lacks server/dir/imagecount")
    path = f"{item_dir}/{identifier}_djvu.xml"
    pages = []
    for page in range(1, int(count) + 1):
        query = urllib.parse.urlencode({"path": path, "mode": "djvu_xml", "page": page})
        url = f"https://{server}/BookReader/BookReaderGetTextWrapper.php?{query}"
        for pause in PAGE_RETRY_PAUSES + (None,):
            time.sleep(PAGE_PAUSE)
            try:
                status, raw = client.call(url)
            except OSError:
                status, raw = 0, b""
            if status == 200:
                break
            if pause is None:
                raise SystemExit(f"page {page}/{count} of {identifier}: HTTP {status}; the loan may have expired")
            time.sleep(pause)
        pages.append(page_text(raw))
    return "\x0c".join(pages)


def save(out, identifier, text):
    tmp = out / f".{identifier}.txt.part"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, out / f"{identifier}.txt")


def one_book(client, out, identifier):
    """Returns True when the text was saved."""
    status, raw = client.loan("browse_book", identifier)
    held = False
    if status == 400:
        err = raw.decode(errors="replace")
        if "lending limit" in err:
            raise Refused(err[:300])
        if "not available to borrow" not in err:
            print(f"{identifier}: browse_book refused: {err[:200]}", file=sys.stderr)
            return False
        # Either a free copy (no loan needed) or every copy is out; the page
        # fetch below tells them apart (a loan-less read of a lending book is a 403).
    elif status != 200:
        print(f"{identifier}: browse_book HTTP {status}", file=sys.stderr)
        return False
    else:
        held = True
        client.loan("create_token", identifier)
    try:
        text = full_text(client, identifier)
    except SystemExit as err:
        print(f"{identifier}: skipped: {err}", file=sys.stderr)
        return False
    finally:
        if held:
            status, raw = client.loan("return_loan", identifier)
            print(f"{identifier}: loan returned" if status == 200
                  else f"{identifier}: RETURN FAILED HTTP {status}", file=sys.stderr)
    save(out, identifier, text)
    print(f"{identifier}: saved {len(text)} chars")
    return True


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--user", default=os.environ.get("IA_USERNAME", ""))
    ap.add_argument("ids", nargs="+")
    args = ap.parse_args(argv)
    password = sys.stdin.readline().strip()
    if not args.user or not password:
        raise SystemExit("needs the username ($IA_USERNAME or --user) and the password on stdin")
    args.out.mkdir(parents=True, exist_ok=True)
    client = Client()
    client.login(args.user, password)
    del password
    for n, identifier in enumerate(args.ids):
        if n:
            time.sleep(BOOK_PAUSE)
        try:
            one_book(client, args.out, identifier)
        except Refused as err:
            print(f"lending limit: {err}; no more loans asked for", file=sys.stderr)
            return LIMIT_REFUSED
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
