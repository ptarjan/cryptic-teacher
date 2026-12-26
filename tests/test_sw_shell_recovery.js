// The home-screen app must never boot as bare HTML (Paul 10-30: "My css seems
// broken in my app" — Times text, every panel open, no app). sw.js is run
// here in a vm against an in-memory Cache Storage and a network that can be
// switched off:
//
//   1. Offline, a navigation to /puzzles/<id>/ (the app writes that into the
//      bar) is a redirect to ./?p=<id>, never the home HTML served at that
//      address, where its relative style.css and app.js resolve to
//      /puzzles/<id>/style.css and fail.
//   2. Offline, a stamp the cache does not hold falls back to another stamp
//      of the same file, so a held home page whose stamps were dropped still
//      gets a stylesheet; a client already in that state heals.
//   3. A "precache" from an older page does not delete the stamps the held
//      (newer) home page names, and fetches them if missing.
//   4. Online, a stamped file still comes from the network and is cached.
//   9. One update, one reload: the copies the page's update check fetched are
//      adopted before it reloads, so the reloaded page boots on them, and a
//      launch refresh still on the way with the older answer does not
//      overwrite them (else the reloaded page sees "newer" again: the pill).
//  10. A phone holding the home page from before app.js, its cache emptied,
//      still gets every script it names; after the update the worker drops
//      them, being named by no page.
//  11. A phone holding the home page from before app.css and site.js starts
//      offline on its own files, and the new names, not held yet, fall back to
//      the old ones; one online launch holds the new files.
//
//     node tests/test_sw_shell_recovery.js
"use strict";
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const ORIGIN = "https://ct.test";
const SCOPE = ORIGIN + "/";
const { noted: assert, fails } = require("./_check.js");

function harness(site) {
  let online = true, hung = false, gate = null;
  const stores = new Map();
  const keyOf = (r) => (typeof r === "string" ? r : r.url);
  const bare = (u) => u.split("?")[0];
  class FakeCache {
    constructor() { this.m = new Map(); }
    async match(r, opts) {
      const k = keyOf(r);
      if (this.m.has(k)) return this.m.get(k).clone();
      if (opts && opts.ignoreSearch) {
        for (const [u, res] of this.m) if (bare(u) === bare(k)) return res.clone();
      }
      return undefined;
    }
    async put(r, res) { this.m.delete(keyOf(r)); this.m.set(keyOf(r), res.clone()); }
    async add(r) {
      const res = await fakeFetch(r);
      if (!res.ok) throw new TypeError("bad status");
      await this.put(r, res);
    }
    async delete(r, opts) {
      let hit = false;
      for (const u of [...this.m.keys()]) {
        if (u === keyOf(r) || (opts && opts.ignoreSearch && bare(u) === bare(keyOf(r)))) { this.m.delete(u); hit = true; }
      }
      return hit;
    }
    async keys() { return [...this.m.keys()].map((u) => new Request(u)); }
  }
  const caches = {
    async open(n) { if (!stores.has(n)) stores.set(n, new FakeCache()); return stores.get(n); },
    async match(r) { for (const c of stores.values()) { const x = await c.match(r); if (x) return x; } return undefined; },
  };
  // The server, like GitHub Pages, ignores the query string.
  async function fakeFetch(r) {
    if (hung) return new Promise(() => {});   // wifi up, no internet: never answers
    if (!online) throw new TypeError("Load failed");
    // The server answers as it stands when asked; a gate holds the answer back.
    const p = new URL(keyOf(r)).pathname;
    const res = !(p in site) ? new Response("nope", { status: 404 })
      : new Response(site[p][0], { status: 200, headers: { "content-type": site[p][1] } });
    if (gate) await gate;
    return res;
  }
  const handlers = {};
  const self = {
    location: new URL(ORIGIN + "/sw.js"),
    addEventListener: (t, f) => { handlers[t] = f; },
    skipWaiting() {}, clients: { claim: async () => {} }, registration: {},
  };
  const ctx = vm.createContext({ self, caches, fetch: fakeFetch, Request, Response, Headers, URL, setTimeout, clearTimeout, console, TypeError, Promise });
  vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "sw.js"), "utf8"), ctx);

  // Fires a fetch event. undefined: the worker left it to the network.
  function request(url, mode, cache) {
    let out;
    const req = { url, method: "GET", mode: mode || "no-cors", cache: cache || "default", headers: new Headers() };
    handlers.fetch({ request: req, respondWith: (p) => { out = p; }, waitUntil: () => {} });
    return out;
  }
  async function message(data, port) {
    let p;
    handlers.message({ data, ports: port ? [port] : [], waitUntil: (x) => { p = x; } });
    await p;
  }
  return { request, message, caches, setOnline: (v) => { online = v; }, setHung: (v) => { hung = v; },
           setGate: (v) => { gate = v; } };
}

const page = (v) => `<!doctype html><link rel="stylesheet" href="style.css?v=${v}"><script src="app.js?v=${v}"></script>`;

(async () => {
  const site = {
    "/": [page("bbbb"), "text/html"],
    "/style.css": ["body{font-family:system-ui}", "text/css"],
    "/app.js": ["1", "text/javascript"],
  };

  // ---- 1. offline navigation to the bar the app writes
  {
    const h = harness(site);
    await h.message({ type: "precache", urls: [SCOPE + "style.css?v=bbbb", SCOPE + "app.js?v=bbbb"] });
    h.setOnline(false);
    const res = await h.request(SCOPE + "puzzles/times-29687/", "navigate");
    assert(res && res.status === 302, "offline /puzzles/<id>/ is a redirect, not the home HTML at that address: status " + (res && res.status));
    assert(res && res.headers.get("location") === SCOPE + "?p=times-29687", "the redirect keeps the puzzle: " + (res && res.headers.get("location")));
    const other = await h.request(SCOPE + "learn/", "navigate");
    assert(other && other.status === 302 && other.headers.get("location") === SCOPE, "offline /learn/ goes to the front door");
    const home = await h.request(SCOPE + "?p=times-29687", "navigate");
    assert(home && home.status === 200 && /style\.css\?v=bbbb/.test(await home.text()), "the front door itself is the held home page");
  }

  // ---- 2. a held page naming a stamp the cache lost: the bad state heals
  {
    const h = harness(site);
    const shell = await h.caches.open("ct-shell-1");
    await shell.put(new Request(SCOPE), new Response(page("bbbb"), { headers: { "content-type": "text/html" } }));
    await shell.put(new Request(SCOPE + "style.css?v=aaaa"), new Response("body{font-family:old}", { headers: { "content-type": "text/css" } }));
    h.setOnline(false);
    let css = null;
    try { css = await h.request(SCOPE + "style.css?v=bbbb"); } catch (e) { css = null; }
    assert(css && css.ok && (await css.text()) === "body{font-family:old}", "offline, a missing stamp falls back to the held copy of style.css");
  }

  // ---- 3. an older page's precache keeps (and fetches) the held page's stamps
  {
    const h = harness(site);
    const shell = await h.caches.open("ct-shell-1");
    await shell.put(new Request(SCOPE), new Response(page("bbbb"), { headers: { "content-type": "text/html" } }));
    await shell.put(new Request(SCOPE + "style.css?v=bbbb"), new Response("new", { headers: { "content-type": "text/css" } }));
    await h.message({ type: "precache", urls: [SCOPE + "style.css?v=aaaa", SCOPE + "app.js?v=aaaa"] });
    assert(await shell.match(SCOPE + "style.css?v=bbbb"), "precache from an older page left the held page's stylesheet");
    assert(await shell.match(SCOPE + "app.js?v=bbbb"), "precache fetched the held page's app.js it lacked");
    assert(await shell.match(SCOPE + "style.css?v=aaaa"), "and kept the sending page's own");
    h.setOnline(false);
    const css = await h.request(SCOPE + "style.css?v=bbbb");
    assert(css && (await css.text()) === "new", "offline, the held page's exact stylesheet is served");
  }

  // ---- 4. online, unchanged behaviour
  {
    const h = harness(site);
    const css = await h.request(SCOPE + "style.css?v=cccc");
    assert(css && css.ok && /system-ui/.test(await css.text()), "online, a stamped file comes from the network");
    const shell = await h.caches.open("ct-shell-1");
    assert(await shell.match(SCOPE + "style.css?v=cccc"), "and is cached under its stamp");
    assert(h.request(SCOPE + "puzzles/times-29687/", "navigate") !== undefined, "navigations are still handled");
    const live = await h.request(SCOPE + "puzzles/times-29687/", "navigate");
    assert(live.status === 404, "online, /puzzles/<id>/ is whatever the server says (here 404)");
  }

  // ---- 5. a saved puzzle opens at once on a crawling connection (Paul 11-20)
  {
    const h = harness(site);
    const pz = await h.caches.open("ct-puzzles-1");
    await pz.put(new Request(SCOPE + "puzzles/times-1.js.gz?v=aaaa"), new Response("held", { headers: { "content-type": "application/gzip" } }));
    // A network that never answers: the held copy must still come back.
    h.setOnline(false);
    const res = await h.request(SCOPE + "puzzles/times-1.js.gz");
    assert(res && (await res.text()) === "held", "a puzzle saved under its stamp is served for the bare address, no network wait");
  }

  // ---- 6. a launch on wifi with no internet paints from the held copy at once
  {
    const h = harness(site);
    const shell = await h.caches.open("ct-shell-1");
    await shell.put(new Request(SCOPE), new Response(page("bbbb"), { headers: { "content-type": "text/html" } }));
    await shell.put(new Request(SCOPE + "puzzles/idx/head-live.json"), new Response("{\"held\":1}", { headers: { "content-type": "application/json" } }));
    h.setHung(true);
    const never = new Promise((ok) => setTimeout(() => ok("waited"), 1000));
    for (const [what, p] of [["the home page", h.request(SCOPE + "?p=times-1", "navigate")],
                              ["head-live.json", h.request(SCOPE + "puzzles/idx/head-live.json")]]) {
      const got = await Promise.race([p, never]);
      assert(got !== "waited" && got.ok, what + " answers from the held copy while the network never does");
    }
  }

  // ---- 7. online, a held page is refreshed behind the answer for the next launch
  {
    const h = harness({ ...site, "/": [page("cccc"), "text/html"] });
    const shell = await h.caches.open("ct-shell-1");
    await shell.put(new Request(SCOPE), new Response(page("bbbb"), { headers: { "content-type": "text/html" } }));
    const first = await h.request(SCOPE, "navigate");
    assert(/bbbb/.test(await first.text()), "the held page answers first");
    await new Promise((ok) => setTimeout(ok, 20));
    const next = await shell.match(new Request(SCOPE));
    assert(next && /cccc/.test(await next.text()), "and the network's copy replaced it behind the page");
  }

  // ---- 8. a puzzle with a save (finished too: the stats read it) survives the cap
  {
    const h = harness({ "/puzzles/new.js.gz": ["n", "application/gzip"] });
    const pz = await h.caches.open("ct-puzzles-1");
    for (let i = 0; i < 250; i++) await pz.put(new Request(SCOPE + "puzzles/old" + i + ".js.gz?v=aa"), new Response("o"));
    await h.message({ type: "save", urls: [], drop: [], keep: [SCOPE + "puzzles/old0.js.gz"] });
    // Opened with no save message at all: the worker still honours the last keep.
    await h.request(SCOPE + "puzzles/new.js.gz");
    await new Promise((ok) => setTimeout(ok, 20));
    assert(await pz.match(new Request(SCOPE + "puzzles/old0.js.gz?v=aa")), "the oldest file, kept by the page, is not retired by the cap");
    assert(!(await pz.match(new Request(SCOPE + "puzzles/old1.js.gz?v=aa"))), "the next-oldest, unkept, is");
  }

  // ---- 9. detect a newer head, reload: the booted head is the live one, so no pill
  {
    const LIVE = "puzzles/idx/head-live.json";
    const server = { "/": [page("bbbb"), "text/html"], ["/" + LIVE]: ['{"v":1}', "application/json"] };
    const h = harness(server);
    const shell = await h.caches.open("ct-shell-1");
    await shell.put(new Request(SCOPE), new Response(page("bbbb"), { headers: { "content-type": "text/html" } }));
    await shell.put(new Request(SCOPE + LIVE), new Response('{"v":1}', { headers: { "content-type": "application/json" } }));
    // The launch: answered from the held copies; their refreshes have asked
    // the server and are slow to come back.
    let land;
    h.setGate(new Promise((ok) => { land = ok; }));
    const booted = await (await h.request(SCOPE + LIVE)).text();
    const home = await h.request(SCOPE + "?p=times-1", "navigate");
    assert(booted === '{"v":1}' && /bbbb/.test(await home.text()), "the launch boots on the held copies");
    // A deploy lands. The page's update check asks past the worker and sees it.
    server["/"] = [page("cccc"), "text/html"];
    server["/" + LIVE] = ['{"v":2}', "application/json"];
    assert(h.request(SCOPE + LIVE, "cors", "no-store") === undefined, "the update check's no-store ask goes past the worker");
    const seen = server["/" + LIVE][0];
    assert(seen !== booted, "the check sees a head newer than the one booted on");
    // It hands the worker what it saw, and reloads only once that is written.
    let written = false;
    await h.message({ type: "adopt", entries: [{ url: SCOPE, body: server["/"][0] }, { url: SCOPE + LIVE, body: seen }] },
      { postMessage: () => { written = true; } });
    assert(written, "the worker says the adopted copies are written");
    // The launch's refreshes land now, with the server's answer from before the deploy.
    land();
    await new Promise((ok) => setTimeout(ok, 20));
    h.setGate(null);
    // The reload.
    const rebooted = await (await h.request(SCOPE + LIVE)).text();
    const rehome = await (await h.request(SCOPE + "?p=times-1", "navigate")).text();
    assert(rebooted === seen, "the reloaded page boots on the head the check saw, not the late older refresh: " + rebooted);
    assert(/cccc/.test(rehome), "and on the home page the check saw");
    // Its own update check compares that with the server: equal, so no pill.
    assert(rebooted === server["/" + LIVE][0], "the check after the reload finds nothing newer, so no pill");
    // Only the check's two files can be adopted.
    await h.message({ type: "adopt", entries: [{ url: SCOPE + "app.js", body: "other" }] });
    assert(!(await shell.match(new Request(SCOPE + "app.js"))), "adopt takes only the home page and head-live.json");
    // A refresh begun after the adoption is newer, and lands.
    server["/" + LIVE] = ['{"v":3}', "application/json"];
    await h.request(SCOPE + LIVE);
    await new Promise((ok) => setTimeout(ok, 20));
    const later = await shell.match(new Request(SCOPE + LIVE));
    assert(later && (await later.text()) === '{"v":3}', "a refresh begun after the adoption still replaces it");
  }

  // ---- 10. the home page from before app.js on an emptied cache, then the update
  {
    const { RETIRED } = require("../tools/web_build.js");
    const html = (text) => new Response(text, { headers: { "content-type": "text/html" } });
    const old = RETIRED.map((f) => `<link rel="preload" as="script" href="${f}?v=aaaa">`).join("");
    const server = { "/": [page("bbbb"), "text/html"], "/style.css": ["css", "text/css"], "/app.js": ["new", "text/javascript"] };
    for (const f of RETIRED) server["/" + f] = ["", "text/javascript"];
    const h = harness(server);
    const shell = await h.caches.open("ct-shell-1");
    await shell.put(new Request(SCOPE), html(old));
    const named = RETIRED.map((f) => SCOPE + f + "?v=aaaa");
    for (const u of named) {
      const res = await h.request(u);
      assert(res && res.ok, "a retired name still answers the old page: " + u);
    }
    await shell.put(new Request(SCOPE), html(page("bbbb")));
    await h.message({ type: "precache", urls: [SCOPE + "style.css?v=bbbb", SCOPE + "app.js?v=bbbb"] });
    for (const u of named) assert(!(await shell.match(u)), "the update drops a file no page names: " + u);
    assert(await shell.match(SCOPE + "app.js?v=bbbb"), "and holds app.js");
  }

  // ---- 11. the home page from before app.css and site.js: it starts offline, then updates
  {
    const { outputs } = require("../tools/web_build.js");
    const built = outputs(path.join(__dirname, ".."));
    const before = ["style.css", "reader.js", "analytics.js", "appnav.js", "app.js"];
    const after = ["app.css", "site.js", "app.js"];
    const linked = (names, v) => `<!doctype html>` + names.map((f) => f.endsWith(".css")
      ? `<link rel="stylesheet" href="${f}?v=${v}">` : `<script src="${f}?v=${v}"></script>`).join("");
    const server = { "/": [linked(after, "bbbb"), "text/html"] };
    for (const f of [...before, ...after]) {
      assert(built[f], "the build writes " + f);
      server["/" + f] = [built[f], f.endsWith(".css") ? "text/css" : "text/javascript"];
    }
    const h = harness(server);
    const shell = await h.caches.open("ct-shell-1");
    const hold = (url, body, type) => shell.put(new Request(url), new Response(body, { headers: { "content-type": type } }));
    await hold(SCOPE, linked(before, "aaaa"), "text/html");
    for (const f of before) await hold(SCOPE + f + "?v=aaaa", "old " + f, server["/" + f][1]);
    h.setOnline(false);
    const home = await (await h.request(SCOPE, "navigate")).text();
    assert(home.includes('href="style.css?v=aaaa"'), "offline, the old home page opens");
    for (const f of before) {
      const res = await h.request(SCOPE + f + "?v=aaaa");
      assert(res && (await res.text()) === "old " + f, "offline, with its own " + f);
    }
    // A new home page held before its files were fetched: the old names stand in.
    await hold(SCOPE, linked(after, "bbbb"), "text/html");
    for (const [name, was] of [["app.css", "style.css"], ["site.js", "appnav.js"]]) {
      const res = await h.request(SCOPE + name + "?v=bbbb");
      assert(res && (await res.text()) === "old " + was, "offline, " + name + " not held yet, " + was + " answers");
    }
    // Online again: the update fetches the new files, then drops the old.
    await hold(SCOPE, linked(before, "aaaa"), "text/html");
    h.setOnline(true);
    await h.request(SCOPE, "navigate");
    await new Promise((ok) => setTimeout(ok, 20));
    await h.message({ type: "precache", urls: after.map((f) => SCOPE + f + "?v=bbbb") });
    h.setOnline(false);
    const fresh = await (await h.request(SCOPE, "navigate")).text();
    assert(fresh === server["/"][0], "after one online launch the new home page is held");
    for (const f of after) {
      const res = await h.request(SCOPE + f + "?v=bbbb");
      assert(res && (await res.text()) === built[f], "and " + f + " is held whole");
    }
    for (const f of before.slice(0, -1)) assert(!(await shell.match(SCOPE + f + "?v=aaaa")), "the update drops " + f);
  }

  if (fails.length) { console.log("FAIL\n  " + fails.join("\n  ")); process.exit(1); }
  console.log("PASS test_sw_shell_recovery");
})().catch((e) => { console.log("FAIL", e); process.exit(1); });
