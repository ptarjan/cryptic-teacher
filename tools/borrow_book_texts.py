#!/usr/bin/env python3
"""Borrow archive.org books one at a time through a signed-in Chrome tab and
save each one's page text to disk.

    python3 tools/borrow_book_texts.py --tab TARGET_ID --out DIR ID [ID ...]

No password, no cookie, no session is ever in this process. The owner signs the
tab in to archive.org with the vault (`secret.py signin`, typed into
archive.org's own login page), and this script drives THAT tab over the Chrome
DevTools protocol, the way tools/fetch_anagrammer.py reaches the same Chrome
(CHROME_CDP, default http://172.18.0.1:9334): every loan call and every page of
text is a request the tab itself makes (Runtime.evaluate of a fetch(), with the
tab's own cookies, which are never read out). It opens no tab and closes none:
the Chrome is shared, and the tab it is given stays open and stays the owner's.

The page text is on a per-item server named by the item's metadata. A request
goes there only when the host is archive.org or a subdomain of it, https, and
the path is the reader's own BookReaderGetTextWrapper.php; anything else stops
the book. The same request the in-browser book reader makes.

DIR/<id>.txt is the pages' text joined by form feed (what tools/fetch_ia_book.py
saves), written whole and atomically, only after every page was read.
tools/book_queue.py --adopt DIR files them as the books' text. Reading, filing
and pushing run afterwards with no login at all (tools/acquire_books.sh --reads).

The loan is returned on every path out (normal, error, Ctrl-C, SIGTERM). Pauses:
PAGE_PAUSE between pages, BOOK_PAUSE between books.

Exit: 0 every book saved or skipped with its reason printed; 3 archive.org's
lending limit (no more loans are asked for); 2 the tab is not usable or not
signed in; 1 anything unexpected.

--allow-signed-out is for testing on a free book (no loan is taken or needed).
"""
import argparse
import asyncio
import json
import os
import re
import signal
import sys
import urllib.parse
import urllib.request
from pathlib import Path
import xml.etree.ElementTree as ET

CDP = os.environ.get("CHROME_CDP", "http://172.18.0.1:9334")
PAGE_PAUSE = 1.5
BOOK_PAUSE = 30
PAGE_RETRY_PAUSES = (30, 120)
EXIT_UNUSABLE = 2
EXIT_LIMIT = 3
HOST_OK = re.compile(r"^([a-z0-9-]+\.)*archive\.org$")
TEXT_PATH = "/BookReader/BookReaderGetTextWrapper.php"


class Unusable(Exception):
    pass


class Refused(Exception):
    """archive.org's account-level lending limit."""


class Skip(Exception):
    """This book only: said, and the next one is tried."""


class Tab:
    def __init__(self, target):
        self.target = target
        self.ws = None
        self.n = 0

    async def open(self):
        import websockets
        try:
            tabs = json.loads(urllib.request.urlopen(CDP + "/json", timeout=15).read())
        except Exception as err:
            raise Unusable(f"Chrome unreachable: {err}")
        mine = [t for t in tabs if t.get("id") == self.target and t.get("type") == "page"]
        if not mine:
            raise Unusable(f"no page tab with target id {self.target}")
        self.ws = await websockets.connect(mine[0]["webSocketDebuggerUrl"], max_size=50_000_000)

    async def call(self, method, params=None):
        self.n += 1
        mine = self.n
        await self.ws.send(json.dumps({"id": mine, "method": method, "params": params or {}}))
        while True:
            m = json.loads(await asyncio.wait_for(self.ws.recv(), 120))
            if m.get("id") == mine:
                if "error" in m:
                    raise Unusable(f"{method}: {m['error']}")
                return m["result"]

    async def js(self, expression):
        r = await self.call("Runtime.evaluate", {"expression": expression, "awaitPromise": True,
                                                 "returnByValue": True})
        if "exceptionDetails" in r:
            raise Unusable("page script failed: " + str(r["exceptionDetails"].get("text", ""))[:200])
        return r["result"].get("value")

    async def request(self, url, form=None):
        """{status, text} of a request the tab makes (cookies included). A
        network failure comes back as status 0 with the reason in text."""
        init = {"credentials": "include"}
        if form is not None:
            init.update(method="POST", headers={"Content-Type": "application/x-www-form-urlencoded"},
                        body=urllib.parse.urlencode(form))
        return await self.js(
            f"fetch({json.dumps(url)},{json.dumps(init)}).then(async r=>({{status:r.status,text:await r.text()}}))"
            f".catch(e=>({{status:0,text:String(e)}}))")

    async def at_archive(self):
        """Make the tab's own origin archive.org (the login page is already
        there; the tab is only moved when it is elsewhere)."""
        host = await self.js("location.hostname")
        if not HOST_OK.match(host or ""):
            await self.call("Page.navigate", {"url": "https://archive.org/"})
            for _ in range(20):
                await asyncio.sleep(1)
                if await self.js("document.readyState") == "complete":
                    break

    async def close(self):
        if self.ws:
            await self.ws.close()


def page_text(xml_text):
    if not xml_text.strip():
        return ""
    try:
        hidden = ET.fromstring(xml_text).find("HIDDENTEXT")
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


def text_url(server, item_dir, identifier, page):
    """The reader's page-text URL, only on an archive.org https host."""
    if not HOST_OK.match(server or "") or not str(item_dir).startswith("/"):
        raise Skip(f"metadata names a page server or directory outside archive.org: {server!r} {item_dir!r}")
    query = urllib.parse.urlencode({"path": f"{item_dir}/{identifier}_djvu.xml", "mode": "djvu_xml", "page": page})
    return f"https://{server}{TEXT_PATH}?{query}"


async def full_text(tab, identifier):
    r = await tab.request(f"https://archive.org/metadata/{urllib.parse.quote(identifier)}")
    if r["status"] != 200:
        raise Skip(f"metadata HTTP {r['status']}")
    meta = json.loads(r["text"])
    server, item_dir = meta.get("server"), meta.get("dir")
    count = meta.get("metadata", {}).get("imagecount")
    if not (server and item_dir and count):
        raise Skip("metadata lacks server/dir/imagecount")
    pages = []
    for page in range(1, int(count) + 1):
        url = text_url(server, item_dir, identifier, page)
        for pause in PAGE_RETRY_PAUSES + (None,):
            await asyncio.sleep(PAGE_PAUSE)
            r = await tab.request(url)
            if r["status"] == 200:
                break
            if pause is None:
                raise Skip(f"page {page}/{count}: HTTP {r['status']} {r['text'][:120]!r}; the loan may have expired")
            await asyncio.sleep(pause)
        pages.append(page_text(r["text"]))
    return "\x0c".join(pages)


async def one_book(tab, out, identifier, signed_out_ok=False):
    loan = lambda action: tab.request("https://archive.org/services/loans/loan/",
                                      {"action": action, "identifier": identifier})
    r = await loan("browse_book")
    held = False
    if r["status"] == 400:
        if "lending limit" in r["text"]:
            raise Refused(r["text"][:300])
        if "not available to borrow" not in r["text"]:
            raise Skip(f"browse_book refused: {r['text'][:200]}")
        # A free copy (no loan needed) or every copy out: the page fetch tells them apart.
    elif r["status"] == 401 and signed_out_ok:
        pass  # a test on a free book: no login, no loan
    elif r["status"] != 200:
        raise Skip(f"browse_book HTTP {r['status']} {r['text'][:120]!r}")
    else:
        held = True
        await loan("create_token")
    try:
        text = await full_text(tab, identifier)
    finally:
        if held:
            back = await asyncio.shield(loan("return_loan"))
            print(f"{identifier}: loan returned" if back["status"] == 200
                  else f"{identifier}: RETURN FAILED HTTP {back['status']} {back['text'][:120]}", file=sys.stderr)
    tmp = out / f".{identifier}.txt.part"
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, out / f"{identifier}.txt")
    print(f"{identifier}: saved {len(text)} chars", flush=True)


async def run(args):
    tab = Tab(args.tab)
    await tab.open()
    try:
        await tab.at_archive()
        if not args.allow_signed_out:
            who = await tab.request("https://archive.org/services/user.php?op=whoami")
            try:
                ok = bool(json.loads(who["text"])["value"].get("itemname"))
            except (ValueError, KeyError, AttributeError):
                ok = False
            if not ok:
                raise Unusable("the tab is not signed in to archive.org (secret.py signin first)")
        args.out.mkdir(parents=True, exist_ok=True)
        for n, identifier in enumerate(args.ids):
            if n:
                await asyncio.sleep(BOOK_PAUSE)
            try:
                await one_book(tab, args.out, identifier, args.allow_signed_out)
            except Skip as err:
                print(f"{identifier}: skipped: {err}", file=sys.stderr)
            except Refused as err:
                print(f"lending limit: {err}; no more loans asked for", file=sys.stderr)
                return EXIT_LIMIT
        return 0
    finally:
        await tab.close()


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tab", required=True, help="the signed-in tab's target id")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--allow-signed-out", action="store_true")
    ap.add_argument("ids", nargs="+")
    args = ap.parse_args(argv)
    loop = asyncio.new_event_loop()
    main_task = loop.create_task(run(args))
    # SIGTERM unwinds like Ctrl-C, so the finally that returns the loan runs.
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, main_task.cancel)
    try:
        return loop.run_until_complete(main_task)
    except Unusable as err:
        print(f"borrow_book_texts: {err}", file=sys.stderr)
        return EXIT_UNUSABLE
    except (asyncio.CancelledError, KeyboardInterrupt):
        print("borrow_book_texts: interrupted", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
