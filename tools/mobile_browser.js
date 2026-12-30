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
//
// withPhone(body, { files, root }) serves a built site instead: the paths in `files` as they are under `root` (the
// checkout unless said), and 404 for the rest.
//
// A script that exits red prints what its page went through (`story`): where it navigated, its
// errors, the requests that failed.
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const http = require("http");
const zlib = require("zlib");
const { spawn } = require("child_process");
const ROOT = path.join(__dirname, "..");
const TYPES = { ".html": "text/html", ".js": "text/javascript", ".css": "text/css", ".json": "application/json",
  ".svg": "image/svg+xml", ".webmanifest": "application/manifest+json", ".png": "image/png" };

function findChromium() {
  for (const p of [process.env.CHROMIUM, "/usr/bin/chromium", "/usr/bin/chromium-browser",
    "/usr/bin/google-chrome", "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"]) {
    if (p && fs.existsSync(p)) return p;
  }
  return null;
}

async function withPhone(body, { files, root = ROOT } = {}) {
  const served = root + path.sep;
  const bin = findChromium();
  // CI has both; skipped there (Node 20 has no WebSocket), these tests passed for weeks having run nothing.
  if ((!bin || typeof WebSocket !== "function") && process.env.GITHUB_ACTIONS) throw new Error(`no ${bin ? "global WebSocket: Node 22 or later has one" : "Chromium"}`);
  if (!bin || typeof WebSocket !== "function") { console.log("SKIP: no Chromium (set CHROMIUM) or no global WebSocket"); return false; }
  // puzzles/idx is generated, as for fake_dom; a rebuild reads every puzzle
  // file (minutes), so one already on disk is used as it is, unless its shims
  // were not all checked (puzzles/shims.lazy: tools/reindex.js).
  if (!files && (!fs.existsSync(path.join(ROOT, "puzzles", "idx", "head-live.json"))
      || fs.existsSync(path.join(ROOT, "puzzles", "shims.lazy")))) require("./reindex.js").reindex();
  // `up` false is a dead connection: every request, the service worker's too,
  // has its socket dropped unanswered.
  let up = true;
  // The app as the deploy builds it: a checkout holds only its sources (web/app/).
  const app = files ? {} : require("./web_build.js").outputs(ROOT);
  const server = http.createServer((req, res) => {
    if (!up) { req.socket.destroy(); return; }
    let rel = decodeURIComponent(req.url.split("?")[0].split("#")[0]);
    if (rel.endsWith("/")) rel += "index.html";
    if (files && !files.has(rel.slice(1))) { res.writeHead(404); res.end(); return; }
    if (Object.hasOwn(app, rel.slice(1))) {
      res.writeHead(200, { "content-type": TYPES[path.extname(rel)] });
      res.end(app[rel.slice(1)]);
      return;
    }
    // Each path is resolved and checked against the checkout before any file
    // access, so nothing outside it is served.
    const p = path.resolve(root, "." + rel);
    if (!p.startsWith(served)) { res.writeHead(404); res.end(); return; }
    // The deploy ships each puzzle shim as <id>.js.gz (tools/stage_site.py);
    // the checkout holds the .js, so it is gzipped here as asked for.
    if (rel.endsWith(".js.gz") && !fs.existsSync(p)) {
      const js = path.resolve(root, "." + rel.slice(0, -3));
      if (js.startsWith(served) && fs.existsSync(js)) {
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
  // On CI its profile is in memory: Chromium syncs it to the disk as it goes, which on a runner that is still
  // writing the checkout's 110,000 files waits for them.
  const dir = fs.mkdtempSync(path.join(process.env.GITHUB_ACTIONS && fs.existsSync("/dev/shm") ? "/dev/shm" : os.tmpdir(), "ct-phone-"));
  const began = Date.now();
  const says = path.join(dir, "stderr"), err = fs.openSync(says, "w");
  // Port 0: Chromium takes a free one and writes it in its own profile. A number picked here can be one that another
  // Chromium has: the second then runs on with no port at all, and its script drives the first one's page.
  const ch = spawn(bin, ["--headless=new", "--no-sandbox", "--disable-gpu", "--remote-debugging-port=0",
    // No other host: the tests have no network in CI, and the deploy's gate has one, with the live counters on it.
    "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
    "--user-data-dir=" + dir, "about:blank"], { stdio: ["ignore", "ignore", err] });
  fs.closeSync(err);
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const lines = [];
  const uncaught = [];   // every error the page let go, for a script to judge
  const note = (what) => { lines.push(`${((Date.now() - began) / 1000).toFixed(1)}s ${String(what).slice(0, 400)}`); };
  const story = () => (lines.length > 60 ? [`(${lines.length - 60} earlier)`, ...lines.slice(-60)] : lines).join("\n");
  process.once("exit", (code) => {
    if (ch.exitCode === null && ch.signalCode === null) ch.kill("SIGKILL");   // the script left without waiting for it
    if (code) console.error(`What the page at ${site} went through:\n${story()}`);
  });
  const over = () => ch.exitCode !== null || ch.signalCode !== null;
  let close = () => {};
  try {
    let tgt;
    // Up to a minute: on a CI runner sharing its cores with three other tests, 12 s was not enough.
    for (const end = Date.now() + 60000; !tgt && Date.now() < end && ch.exitCode === null && ch.signalCode === null;) {
      try {
        const [port, browser] = fs.readFileSync(path.join(dir, "DevToolsActivePort"), "utf8").split("\n");
        if (browser) tgt = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find((t) => t.type === "page");
      } catch (e) { /* not up */ }
      if (!tgt) await sleep(200);
    }
    if (!tgt) throw new Error("Chromium never opened a page: " + (ch.exitCode === null && ch.signalCode === null ? "it is still running"
      : `it exited ${ch.exitCode === null ? ch.signalCode : ch.exitCode}`) + "; it said: " + (fs.readFileSync(says, "utf8").trim().slice(-1500) || "nothing"));
    console.log(`(Chromium's first page after ${((Date.now() - began) / 1000).toFixed(1)}s)`);
    const ws = new WebSocket(tgt.webSocketDebuggerUrl);
    await new Promise((r) => { ws.onopen = r; });
    let id = 0; const pend = new Map();
    // What the page does unasked, for `story`.
    const heard = (method, p) => {
      if (method === "Page.frameNavigated" && !p.frame.parentId) {
        note(p.frame.unreachableUrl ? `navigated to an error page, for ${p.frame.unreachableUrl}` : `navigated to ${p.frame.url}`);
      } else if (method === "Page.navigatedWithinDocument") note(`address now ${p.url}`);
      else if (method === "Runtime.exceptionThrown") {
        uncaught.push((p.exceptionDetails.exception || {}).description || p.exceptionDetails.text);
        note("uncaught: " + uncaught.at(-1));
      }
      else if (method === "Runtime.consoleAPICalled" && p.type === "error") note("console.error: " + p.args.map((a) => a.description || a.value).join(" "));
      else if (method === "Log.entryAdded" && p.entry.level === "error") note(`${p.entry.source} error: ${p.entry.text} ${p.entry.url || ""}`);
      else if (method === "Inspector.targetCrashed") note("the page crashed");
    };
    ws.onmessage = (m) => {
      const d = JSON.parse(m.data);
      if (!d.id) { heard(d.method, d.params); return; }
      const cb = pend.get(d.id);
      pend.delete(d.id);
      if (typeof cb === "function") cb(d);
    };
    // A Chromium that dies leaves no question waiting for ever.
    ws.onclose = () => { for (const cb of pend.values()) cb({ error: { message: "Chromium closed the connection" } }); pend.clear(); };
    const send = (method, params = {}) => new Promise((r) => {
      if (ws.readyState !== WebSocket.OPEN) { r({ error: { message: "Chromium closed the connection" } }); return; }
      pend.set(++id, r); ws.send(JSON.stringify({ id, method, params }));
    });
    const ev = async (e) => {
      const r = await send("Runtime.evaluate", { expression: e, awaitPromise: true, returnByValue: true });
      if (r.error) throw new Error("the page could not be asked: " + r.error.message);   // e.g. mid-navigation
      const threw = r.result.exceptionDetails;
      if (threw) throw new Error("page threw: " + ((threw.exception && threw.exception.description) || JSON.stringify(threw)).slice(0, 600));
      return r.result.result.value;
    };
    close = () => { send("Browser.close"); };
    for (const domain of ["Page", "Runtime", "Log", "Inspector"]) await send(domain + ".enable");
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
    // A page that never draws it is an error here, saying what is there instead.
    const goto = async (p, ms = 30000) => {
      note(`goto ${p}`);
      // The page being left has a tab bar too, and may still answer once the navigation is under way: it is marked.
      await ev("window.ctLeft = true");
      const went = await send("Page.navigate", { url: site + p });
      const failed = went.error ? went.error.message : went.result.errorText;
      if (failed) await until("!window.ctLeft", 5000);   // the browser's own error page is in
      if (failed || !await until("!window.ctLeft && !!document.querySelector('.tabbar a') && typeof window.CRYPTIC_PUZZLES === 'object'", ms)) {
        const held = await ev("`${document.readyState}, at ${location.href}, its body starting: ${document.body ? document.body.innerHTML.trim().slice(0, 300) : '(none)'}`")
          .catch((e) => e.message);
        throw new Error(`goto ${p}: ${failed || `no tab bar in ${ms / 1000}s`}; the page is ${held}`);
      }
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
    // The people these tests are have solved here before, so `/` is the solver and not the home page (#ct-front in
    // index.html). The save is of no real puzzle: nothing is fetched for it or counted. Nor do they get the first
    // visit's welcome (ct:nux), a full-screen dialog that would catch every touch: closed by a click on each load, it
    // threw where the machine was slow, since no puzzle was drawn yet and no visitor sees it before one is.
    await send("Page.addScriptToEvaluateOnNewDocument", { source:
      'try { localStorage.setItem("ct:cryptic-0", JSON.stringify({ letters: {} })); localStorage.setItem("ct:nux", "9"); } catch (e) { /* no page yet */ }' });
    await body({ goto, ev, until, swipe, lift, sleep, send, site, network, story, uncaught });
    return true;
  } finally {
    // Asked to close, it ends its helpers first. Killed, it left them writing in the profile while that was deleted
    // (ENOTEMPTY, and a script whose checks had all passed was red).
    if (!over()) {
      const gone = new Promise((r) => { ch.once("exit", r); });
      close();
      const late = setTimeout(() => ch.kill("SIGKILL"), 5000);
      await gone;
      clearTimeout(late);
    }
    server.closeAllConnections();
    server.close();
    fs.rmSync(dir, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
  }
}
module.exports = { withPhone };
