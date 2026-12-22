// A real headless Chromium, emulating an iPhone running the home-screen app:
// 390x844 touch viewport, display-mode standalone, coarse pointer, no hover,
// and touch input dispatched as real touchStart/Move/End events (a swipe).
// The fake-DOM tests cannot see scrolling or :hover/:active at all; this can.
//
//     const { withPhone } = require("./mobile_browser.js");
//     await withPhone(async ({ goto, ev, swipe, sleep }) => { ... });
//
// Serves the repo root on an ephemeral port, drives Chromium over the DevTools
// protocol (Node's global WebSocket, so no npm dependency). withPhone resolves
// to false, after saying why, when there is no Chromium: callers skip (in CI it throws).
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const http = require("http");
const zlib = require("zlib");
const { spawn } = require("child_process");
const ROOT = path.join(__dirname, "..");
const SERVED = ROOT + path.sep;
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json", ".png": "image/png" };

function findChromium() {
  for (const p of [process.env.CHROMIUM, "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]) {
    if (p && fs.existsSync(p)) return p;
  }
  return null;
}

// Chromium's folder read from end to end, so that it starts out of memory. On a fresh CI runner none of it has been
// read yet, and the browser pages its 300 MB program in a few kB at a time: 16 to 22 s to the first page on an idle
// machine, and over a minute on one with a slow disk (run 51170431661, red twice over). Read in a row it takes
// 5 s, and the page is there 0.3 to 1 s after (lab runs 51173536701, 51173899934). Already in memory: 0.1 s.
function readAhead(bin) {
  const dir = path.dirname(fs.realpathSync(bin));
  const buf = Buffer.allocUnsafe(1 << 22);
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (!e.isFile()) continue;
    const fd = fs.openSync(path.join(dir, e.name), "r");
    try { while (fs.readSync(fd, buf, 0, buf.length, null) > 0); } finally { fs.closeSync(fd); }
  }
}

async function withPhone(body) {
  const bin = findChromium();
  // CI has both; skipped there (Node 20 has no WebSocket), these tests passed for weeks having run nothing.
  if ((!bin || typeof WebSocket !== "function") && process.env.GITHUB_ACTIONS) throw new Error(`no ${bin ? "global WebSocket: Node 22 or later has one" : "Chromium"}`);
  if (!bin || typeof WebSocket !== "function") { console.log("SKIP: no Chromium (set CHROMIUM) or no global WebSocket"); return false; }
  // puzzles/idx is generated, as for fake_dom; a rebuild reads every puzzle
  // file (minutes), so one already on disk is used as it is, unless its shims
  // were not all checked (puzzles/shims.lazy: tools/reindex.js).
  if (!fs.existsSync(path.join(ROOT, "puzzles", "idx", "head-live.json"))
      || fs.existsSync(path.join(ROOT, "puzzles", "shims.lazy"))) require("./reindex.js").reindex();
  // `up` false is a dead connection: every request, the service worker's too,
  // has its socket dropped unanswered.
  let up = true;
  const server = http.createServer((req, res) => {
    if (!up) { req.socket.destroy(); return; }
    let rel = decodeURIComponent(req.url.split("?")[0].split("#")[0]);
    if (rel.endsWith("/")) rel += "index.html";
    // Each path is resolved and checked against the checkout before any file
    // access, so nothing outside it is served.
    const p = path.resolve(ROOT, "." + rel);
    if (!p.startsWith(SERVED)) { res.writeHead(404); res.end(); return; }
    // The deploy ships each puzzle shim as <id>.js.gz (tools/stage_site.py);
    // the checkout holds the .js, so it is gzipped here as asked for.
    if (rel.endsWith(".js.gz") && !fs.existsSync(p)) {
      const js = path.resolve(ROOT, "." + rel.slice(0, -3));
      if (js.startsWith(SERVED) && fs.existsSync(js)) {
        res.writeHead(200, { "content-type": "application/gzip" });
        res.end(zlib.gzipSync(fs.readFileSync(js)));
        return;
      }
    }
    if (!fs.existsSync(p) || fs.statSync(p).isDirectory()) { res.writeHead(404); res.end(); return; }
    res.writeHead(200, { "content-type": TYPES[path.extname(p)] || "application/octet-stream" });
    fs.createReadStream(p).pipe(res);
  });
  await new Promise((r) => server.listen(0, "127.0.0.1", r));
  const site = "http://127.0.0.1:" + server.address().port;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ct-phone-"));
  if (process.env.GITHUB_ACTIONS) readAhead(bin);
  const says = path.join(dir, "stderr"), err = fs.openSync(says, "w");
  const port = 9300 + Math.floor(Math.random() * 500);
  const ch = spawn(bin, ["--headless=new", "--no-sandbox", "--disable-gpu", "--remote-debugging-port=" + port,
    "--user-data-dir=" + dir, "about:blank"], { stdio: ["ignore", "ignore", err] });
  fs.closeSync(err);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  try {
    let tgt;
    // Up to a minute: on a CI runner sharing its cores with three other tests, 12 s was not enough.
    for (const end = Date.now() + 60000; !tgt && Date.now() < end && ch.exitCode === null && ch.signalCode === null;) {
      try { tgt = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === "page"); } catch (e) { /* not up */ }
      if (!tgt) await sleep(200);
    }
    if (!tgt) throw new Error("Chromium never opened a page: " + (ch.exitCode === null && ch.signalCode === null ? "it is still running"
      : `it exited ${ch.exitCode === null ? ch.signalCode : ch.exitCode}`) + "; it said: " + (fs.readFileSync(says, "utf8").trim().slice(-1500) || "nothing"));
    const ws = new WebSocket(tgt.webSocketDebuggerUrl);
    await new Promise((r) => { ws.onopen = r; });
    let id = 0; const pend = new Map();
    ws.onmessage = (m) => { const d = JSON.parse(m.data); const cb = d.id && pend.get(d.id); if (typeof cb === "function") { cb(d); pend.delete(d.id); } };
    const send = (method, params = {}) => new Promise((r) => { pend.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
    const ev = async (e) => {
      const r = await send("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true });
      if (r.error) throw new Error("the page could not be asked: " + r.error.message);   // e.g. mid-navigation
      if (r.result.exceptionDetails) throw new Error("page threw: " + JSON.stringify(r.result.exceptionDetails).slice(0, 300));
      return r.result.result.value;
    };
    await send("Page.enable");
    await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 3, mobile: true });
    await send("Emulation.setTouchEmulationEnabled", { enabled: true, maxTouchPoints: 5 });
    await send("Emulation.setEmulatedMedia", { features: [{ name: "display-mode", value: "standalone" },
      { name: "pointer", value: "coarse" }, { name: "hover", value: "none" }] });
    await send("Page.addScriptToEvaluateOnNewDocument", { source: "Object.defineProperty(navigator,'standalone',{get:()=>true})" });
    // Polls a page expression until it is truthy; the value, or null at the deadline. For anything the
    // page loads: a fixed sleep is a guess a busy machine outlasts.
    const until = async (js, ms = 60000) => {
      for (const end = Date.now() + ms; Date.now() < end; await sleep(100)) {
        try { const v = await ev(js); if (v) return v; } catch (e) { /* mid-navigation */ }
      }
      return null;
    };
    const touch = (type, x, y) => send("Input.dispatchTouchEvent", { type, touchPoints: type === "touchEnd" ? [] : [{ x, y }] });
    // A finger dragging from y1 to y2; with `hold`, it stays down (no lift) so
    // a caller can look at the page mid-gesture.
    const swipe = async (x, y1, y2, hold) => {
      await touch("touchStart", x, y1);
      for (let i = 1; i <= 8; i++) { await touch("touchMove", x, y1 + (y2 - y1) * i / 8); await sleep(16); }
      if (!hold) { await touch("touchEnd"); await sleep(300); }
    };
    const lift = () => touch("touchEnd");
    // Until the app has drawn its tab bar: the 14MB index and the sandbox's
    // missing network (analytics) make the load slow, so poll rather than guess.
    const goto = async (p) => {
      await send("Page.navigate", { url: site + p });
      for (let i = 0; i < 150; i++) {
        await sleep(200);
        try { if (await ev("!!document.querySelector('.tabbar a') && typeof window.CRYPTIC_PUZZLES === 'object'")) break; } catch (e) { /* mid-navigation */ }
      }
      // A fresh profile gets the first-visit welcome dialog (a fixed, full-screen
      // modal), which would catch every touch; the people this tests are returning.
      await ev("(document.getElementById('welcome-skip') || { click() {} }).click()");
      await sleep(500);
    };
    // A plane: the server stops answering and the page reads navigator.onLine
    // false. (DevTools' offline switch alone leaves the service worker's own
    // fetches live, hence the server.)
    // CI's tests have loopback and nothing else (.github/offline.sh), and Chromium then reads
    // navigator.onLine false whatever DevTools asks for: the app lists only saved puzzles. So the
    // page is told what this network is, here and in every page it goes on to.
    let told = null;
    const network = async (on) => {
      up = on;
      const say = `Object.defineProperty(Navigator.prototype, "onLine", { configurable: true, get: () => ${on} })`;
      if (told) await send("Page.removeScriptToEvaluateOnNewDocument", { identifier: told });
      told = (await send("Page.addScriptToEvaluateOnNewDocument", { source: say })).result.identifier;
      // Asked until it is so: just after Chromium starts its first page is still being replaced.
      if (!await until(`(${say}, navigator.onLine === ${on})`)) throw new Error(`the page would not be told it is ${on ? "on" : "off"}line`);
      await send("Network.enable");
      await send("Network.emulateNetworkConditions", { offline: !on, latency: 0, downloadThroughput: -1, uploadThroughput: -1 });
    };
    await network(true);   // the phone starts on wifi
    await body({ goto, ev, until, swipe, lift, sleep, send, site, network });
    ws.close();
    return true;
  } finally {
    if (ch.exitCode === null && ch.signalCode === null) await new Promise((r) => { ch.once("exit", r); ch.kill("SIGKILL"); });
    server.close();
    fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
}
module.exports = { withPhone };
