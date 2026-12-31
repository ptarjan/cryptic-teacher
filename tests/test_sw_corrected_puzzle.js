/* A returning visitor who opens a corrected puzzle directly ends up with the correction. sw.js answers the direct
   open's unstamped address from the held copy at once, so the update check compares what the page was served with the
   server's, hands the worker the new bytes and reloads. Offline, and on a silent network, the held copy opens.

     node tests/test_sw_corrected_puzzle.js */
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");
const { plain: check, fails } = require("./_check.js");
const { page } = require("./_page.js");

const SCOPE = "https://cryptic.test/";
const FILE = SCOPE + "puzzles/p-1.js.gz";
// Plain text under the .gz name: unzipText takes bytes that are not gzip as the text itself.
const puzzle = (answer) => `window.CRYPTIC_PUZZLES=window.CRYPTIC_PUZZLES||{};window.CRYPTIC_PUZZLES["p-1"]={answer:"${answer}"};`;
const tick = async () => { for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 5)); };

// The server ignores the query string, as GitHub Pages does.
const net = { online: true, body: puzzle("OLD"), asked: [] };
async function server(r) {
  const url = typeof r === "string" ? r : r.url;
  net.asked.push(url);
  if (!net.online) throw new TypeError("Load failed");
  if (url.split("?")[0] !== FILE) return new Response("nope", { status: 404 });
  return new Response(net.body);
}

// sw.js over an in-memory Cache API.
function worker() {
  const stores = new Map();
  const bare = (u) => u.split("?")[0];
  class FakeCache {
    constructor() { this.m = new Map(); }
    async match(r, o) {
      for (const [u, res] of this.m) if (u === r.url || (o && o.ignoreSearch && bare(u) === bare(r.url))) return res.clone();
      return undefined;
    }
    async put(r, res) { this.m.delete(r.url); this.m.set(r.url, res.clone()); }
    async delete(r) { return this.m.delete(r.url); }
    async keys() { return [...this.m.keys()].map((u) => new Request(u)); }
  }
  const caches = {
    async open(n) { if (!stores.has(n)) stores.set(n, new FakeCache()); return stores.get(n); },
    async match() { return undefined; },
  };
  const handlers = {};
  const self = {
    location: new URL(SCOPE + "sw.js"), addEventListener: (t, f) => { handlers[t] = f; },
    skipWaiting() {}, clients: { claim: async () => {} }, registration: {},
  };
  vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "sw.js"), "utf8"), vm.createContext(
    { self, caches, fetch: server, Request, Response, Headers, URL, setTimeout, clearTimeout, console, TypeError, Promise }));
  return {
    caches,
    // A request of the page's: through the worker, or to the network when it stays out.
    fetch(url, opts) {
      let out;
      const req = { url, method: "GET", mode: "cors", cache: (opts && opts.cache) || "default", headers: new Headers() };
      handlers.fetch({ request: req, respondWith: (p) => { out = p; }, waitUntil() {} });
      return out || server(req);
    },
    message(data, ports) { handlers.message({ data, ports: ports || [], waitUntil() {} }); },
  };
}

(async () => {
  const p = page();
  const sw = worker();
  global.fetch = window.fetch = sw.fetch;
  navigator.serviceWorker = { controller: { postMessage: sw.message }, getRegistration: async () => null };
  let reloads = 0;
  location.reload = () => { reloads++; };
  const { fetchServed } = await import("../web/app/index.js");
  const { autoUpdateInit } = await import("../web/app/update.js");

  // One launch: the direct open, then the update check, as boot.js runs them.
  async function launch() {
    await p.clear();
    delete window.CRYPTIC_PUZZLES["p-1"];
    const drawn = (await fetchServed("p-1")).answer;
    autoUpdateInit();
    (p.winListeners.load || []).forEach((f) => f());
    await tick();
    return drawn;
  }

  // The visitor holds the old copy under its stamped address, as an offline save files it.
  const held = await sw.caches.open("ct-puzzles-1");
  await held.put(new Request(FILE + "?v=aaaa"), new Response(puzzle("OLD")));

  check((await launch()) === "OLD" && reloads === 0, "an unchanged puzzle opens from the held copy and nothing reloads");

  net.online = false;
  check((await launch()) === "OLD" && reloads === 0, "offline, the held copy opens");

  net.online = true;
  net.body = "<html>Sign in to this wifi</html>";
  await launch();
  check(reloads === 0 && (await held.keys()).length === 1, "a page that is no puzzle never replaces the held copy");

  net.body = puzzle("NEW");
  net.asked = [];
  check((await launch()) === "OLD", "the open itself is answered at once from the held copy");
  check(reloads === 1, "the correction is found and the page reloads");
  check((await launch()) === "NEW", "the reloaded page is served the corrected puzzle");
  check(reloads === 1, "and finds nothing newer, so one correction is one reload");
  check((await held.keys()).length === 1, "the old copy is gone");

  net.online = false;
  check((await launch()) === "NEW", "offline afterwards, the corrected copy opens");

  // A newer stamp saved beside an older one replaces it, and an unstamped open gets the newer.
  net.online = true;
  net.body = puzzle("NEWER");
  sw.message({ type: "save", urls: [FILE + "?v=bbbb"], keep: [] });
  await tick();
  const keys = (await held.keys()).map((k) => k.url);
  check(keys.length === 1 && keys[0] === FILE + "?v=bbbb", "a saved newer stamp is the only copy: " + keys.join(" "));
  check((await launch()) === "NEWER", "and it is what a direct open gets");

  // Someone mid-word: the reload waits, unannounced, until the app is hidden and shown again.
  const heard = {};
  document.addEventListener = (type, fn) => { (heard[type] = heard[type] || []).push(fn); };
  net.body = puzzle("NEWEST");
  await p.clear();
  delete window.CRYPTIC_PUZZLES["p-1"];
  await fetchServed("p-1");
  autoUpdateInit();
  heard.keydown.forEach((f) => f());
  const before = reloads, shown = p.made.length;
  (p.winListeners.load || []).forEach((f) => f());
  await tick();
  check(reloads === before && p.made.length === shown, "a newer copy found mid-word neither reloads nor puts a notice up");
  document.hidden = false;
  heard.visibilitychange.forEach((f) => f());
  await tick();
  check(reloads === before + 1, "shown again, the page reloads");

  if (fails.length) console.error(fails.length + " failed");
  process.exit(fails.length ? 1 : 0);
})();
