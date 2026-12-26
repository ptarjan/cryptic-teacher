/* The service worker does two jobs: it delivers pushes, and it lets the app
   open with no network (a puzzle on a plane).

   Offline caching, by kind of request (same-origin GETs only; the sync Worker
   is another origin and is never touched here):
   - A STAMPED asset (a URL with ?v=<content hash>, tools/stamp_assets.py: the
     JS, CSS, icons, and each puzzle's .gz) is CACHE-FIRST. Its
     URL changes whenever its bytes do, so a cached copy can never be stale.
   - An UNSTAMPED puzzle file (the page opening the one it is on) is served
     from the puzzle cache at once if any stamp of it is held.
   - The home page (HTML), and anything unstamped (head-live.json, the
     manifest), is STALE-WHILE-REVALIDATE: the held copy answers at once and
     the network refreshes it behind the page, so a launch never waits on a
     network that is slow, dead or a wifi with no internet. Nothing is lost by
     it being a visit behind: the page compares its own stamps and its index
     with the server's (autoUpdateInit) and offers or does the reload when
     they have moved. Before that reload it hands the worker the exact copies
     it compared ("adopt"), so the reloaded page boots on them and finds
     nothing newer. Of two writes of one held copy, the one begun later wins:
     a refresh already under way when a copy is adopted does not overwrite it
     with what the server said a moment earlier. With no copy held yet, the
     network answers.
   - Puzzle files live in their own cache, capped at MAX_PUZZLES, oldest out
     first. Every puzzle the solver opens lands there, and the page sends a
     batch of URLs in a "save" message by itself: once idle after an online
     load (at most every 6h) and after a solve, with no tap needed. A new
     worker skips waiting and claims the page, so the first load is covered.
     One puzzle file holds the grid, the annotations and the hints.
   - puzzles/idx/ (the progressive puzzle list) is kept in the shell cache:
     head-live.json stale-while-revalidate, the content-named head-static, shards and
     bundle cache-first. When a new head-live arrives, a held head-static or
     bundle is replaced by the one it names, and idx files it no longer names
     are deleted. A "save" sent with `list` ends only once the bundle is held:
     the page may have read it before this worker had the page.
     Offline, the boot reads all of it from there.
   - sw.js itself is never cached here, so a new worker is always picked up.
   Stamped copies no page uses are dropped when the page announces its current
   set of assets in a "precache" message (the first visit has no worker yet to
   see the page's own requests, so the page tells it what it loaded).

   What is not kept: the /learn/ and archive pages, and anything the sync Worker
   serves. Offline, a navigation to one of those is redirected to the app
   (offlineHome); anything else fails quietly. */

const SHELL = "ct-shell-1";
const PUZZLES = "ct-puzzles-1";
const MAX_PUZZLES = 250;        // above the page's batch of 100
const MAX_FILE_BYTES = 300 * 1024;   // a single puzzle file bigger than this is skipped
const KEEP_KEY = new URL("offline-keep.json", new URL("./", self.location)).href;   // in SHELL
const FETCH_GIVE_UP_MS = 8000;   // no answer at all: the network is dead

// A fetch that cannot hang. A captive or dead wifi accepts the connection and
// never answers, so a bare fetch holds the page blank forever. With no answer
// (headers) in FETCH_GIVE_UP_MS this rejects like a dead network, and each
// caller's offline path (a held copy, an error the page shows) takes over.
function fetchTimed(req) {
  // A race, not an abort signal: a navigation request cannot take an init
  // object without changing its mode, and a stalled fetch left running costs nothing.
  let timer;
  const giveUp = new Promise((ok, no) => {
    timer = setTimeout(() => no(new TypeError("no answer in " + FETCH_GIVE_UP_MS + "ms: " + req.url)), FETCH_GIVE_UP_MS);
  });
  return Promise.race([fetch(req), giveUp]).finally(() => clearTimeout(timer));
}

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

const SCOPE = new URL("./", self.location).href;
// Not puzzles: all of puzzles/idx/.
const isPuzzleFile = (url) => /\/puzzles\/.+\.js(\.gz)?$/.test(url.pathname)
  && !isIdxFile(url);
// The progressive index (tools/index_idx.py): head-live.json is rewritten on
// every filing; head-static.<hash>.js, <series>-<year>.<hash>.json and
// bundle.<hash>.json are named by their content and never change.
const IDX_PATH = new URL("puzzles/idx/", SCOPE).pathname;
function isIdxFile(url) { return url.pathname.startsWith(IDX_PATH); }
const isIdxLive = (url) => url.pathname === IDX_PATH + "head-live.json";
// The idx files head-live names, as file names: all other held versions go.
function idxNamed(live) {
  const keep = new Set(["head-live.json", live.static, live.bundle]);
  const m = live.manifest || {};
  for (const k of Object.keys(m)) keep.add(k.replace("/", "-") + "." + m[k] + ".json");
  return keep;
}
// Fetches one idx file by name unless it is held; whether it is held now.
async function holdIdx(cache, name) {
  const url = new URL("puzzles/idx/" + name, SCOPE).href;
  try {
    if (!(await cache.match(url))) await cache.add(new Request(url));
    return true;
  } catch (e) { return false; }
}
// Everything the offline Library reads the whole list from, as the held
// head-live names it.
async function holdList() {
  try {
    const cache = await caches.open(SHELL);
    if (!(await holdIdx(cache, "head-live.json"))) return false;
    const live = await (await cache.match(new URL("puzzles/idx/head-live.json", SCOPE).href)).json();
    for (const name of [live.static, live.bundle]) if (name && !(await holdIdx(cache, name))) return false;
    return true;
  } catch (e) { return false; }
}
async function sweepIdx(res) {
  try {
    const live = await res.json(), keep = idxNamed(live);
    const cache = await caches.open(SHELL);
    // What was held stays held in its new version, or going offline before the
    // next launch would leave the list short.
    const held = (await cache.keys()).map((k) => new URL(k.url)).filter(isIdxFile).map((u) => u.pathname.slice(IDX_PATH.length));
    if (live.static && held.some((n) => n.startsWith("head-static."))) await holdIdx(cache, live.static);
    if (live.bundle && held.some((n) => n.startsWith("bundle."))) await holdIdx(cache, live.bundle);
    for (const k of await cache.keys()) {
      const u = new URL(k.url);
      if (isIdxFile(u) && !keep.has(u.pathname.slice(IDX_PATH.length))) await cache.delete(k);
    }
  } catch (e) { /* unreadable: keep everything */ }
}
// The home page however it was opened (?p=<id>, a Home Screen start URL).
const isHome = (url) => {
  const at = url.origin + url.pathname;
  return at === SCOPE || at === SCOPE + "index.html";
};

// `keep`: paths of puzzles with saves on them (started or finished: the stats
// read every one), never retired by the cap. The page sends it with each save
// and the worker holds the last one, so a trim made while a puzzle is merely
// being opened honours it too.
async function heldKeep() {
  try {
    const shell = await caches.open(SHELL);
    const r = await shell.match(KEEP_KEY);
    return r ? await r.json() : [];
  } catch (e) { return []; }
}
async function trimPuzzles(cache, keep) {
  if (!keep) keep = await heldKeep();
  const keys = await cache.keys();            // oldest first
  const safe = new Set((keep || []).map((u) => new URL(u, SCOPE).pathname));
  let over = keys.length - MAX_PUZZLES;
  for (let i = 0; i < keys.length && over > 0; i++) {
    if (safe.has(new URL(keys[i].url).pathname.replace(/\.gz$/, "") + ".gz") || safe.has(new URL(keys[i].url).pathname)) continue;
    await cache.delete(keys[i]); over--;
  }
}

// A stamp missing from the cache with no network (the held home page can name
// stamps a later "precache" dropped, or that were never fetched) falls back to
// any other stamp of the same file: last week's stylesheet beats none, and
// "none" is a page of bare Times text with every panel open (Paul, 10-30).
// A renamed file has no other stamp yet, so the held copy under its old name
// stands in (a refreshed home page can name it before it is fetched).
const FORMER = { "app.css": "style.css", "site.js": "appnav.js" };
async function cacheFirst(req, name) {
  const cache = await caches.open(name);
  const hit = await cache.match(req);
  if (hit) return hit;
  let res;
  try { res = await fetchTimed(req); } catch (e) { res = null; }
  if (res && res.ok && !res.redirected) {
    await cache.put(req, res.clone());
    if (name === PUZZLES) await trimPuzzles(cache);
    return res;
  }
  let older = await cache.match(req, { ignoreSearch: true });
  const was = req.url.startsWith(SCOPE) && FORMER[req.url.slice(SCOPE.length).split("?")[0]];
  if (!older && was) older = await cache.match(SCOPE + was, { ignoreSearch: true });
  if (older) return older;
  if (res) return res;
  throw new TypeError("offline and not cached: " + req.url);
}

// Where a page the worker cannot fetch is sent instead. The home HTML links
// its CSS and JS relatively, so it must never be served at another address:
// at /puzzles/<id>/ (where the app itself puts the bar) "app.css" means
// /puzzles/<id>/app.css, nothing loads, and the app shows as raw HTML. So
// it is a redirect to the front door, keeping the puzzle as ?p=<id>.
function offlineHome(url) {
  const rest = url.pathname.slice(new URL(SCOPE).pathname.length);
  const m = rest.match(/^puzzles\/([A-Za-z0-9_.-]+)\/?(?:index\.html)?$/);
  return m && m[1] !== "series" ? SCOPE + "?p=" + encodeURIComponent(m[1]) : SCOPE;
}

// Each write of a held copy (a refresh, an adoption) takes a number when it
// begins; a write lands only if no write begun later has landed on that key.
// So the newest answer the device has seen is the one kept, whichever
// finished last. Kept in memory: a write in flight holds the worker awake.
let writeSeq = 0;
const landed = new Map();
async function putNewest(cache, key, res, begun) {
  if ((landed.get(key.url) || 0) > begun) return false;
  landed.set(key.url, begun);
  await cache.put(key, res);
  return true;
}

// The held copy at once, refreshed behind it; the network answers only when
// none is held. `key` is what the copy is filed under: the home page is one
// entry however many ?p=<id> addresses it was opened as. `onFresh` runs on each
// refreshed copy and is waited for with the refresh. The refresh asks the
// server itself (cache "no-cache"), never the browser's HTTP cache, which can
// hold a copy older than the one adopted from the page's update check.
async function staleWhileRevalidate(event, req, name, key, onFresh) {
  const cache = await caches.open(name);
  const held = await cache.match(key);
  const begun = ++writeSeq;
  const refresh = fetchTimed(new Request(req.url, { cache: "no-cache", credentials: "same-origin" })).then(async (res) => {
    if (res.ok && !res.redirected) {
      if (await putNewest(cache, key, res.clone(), begun) && onFresh) await onFresh(res.clone());
    }
    return res;
  });
  if (!held) return refresh;
  // Nobody reads the refresh's outcome: a dead network just leaves the copy.
  const quiet = refresh.catch(() => null);
  if (event.waitUntil) event.waitUntil(quiet);
  return held;
}

// A held puzzle file (any stamp of it) at once; the network answers only when
// none is held.
async function heldFirst(req) {
  const cache = await caches.open(PUZZLES);
  const held = await cache.match(req, { ignoreSearch: true });
  if (held) return held;   // freshness comes from the page's stamped saves
  const res = await fetchTimed(req);
  if (res.ok && !res.redirected) {
    await cache.put(req, res.clone());
    await trimPuzzles(cache);
  }
  return res;
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || req.headers.has("range")) return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || url.pathname.endsWith("/sw.js")) return;
  // The page's update check asks for the home HTML and head-live.json with
  // cache "no-store": it wants the server's copy now, not the held one, so the
  // worker stays out (and the page adopts what it got; see "adopt").
  if (req.cache === "no-store") return;

  if (req.mode === "navigate") {
    if (isHome(url)) {
      event.respondWith(staleWhileRevalidate(event, req, SHELL, new Request(SCOPE)).catch(() =>
        caches.match(new Request(SCOPE)).then((r) => r || Response.error())));
    } else {
      // Another page (archive, /learn/, a /puzzles/<id>/ bar): live when
      // online; offline, a redirect to the app (see offlineHome).
      event.respondWith(fetchTimed(req).catch(() =>
        caches.match(new Request(SCOPE)).then((r) => (r ? Response.redirect(offlineHome(url), 302) : Response.error()))));
    }
    return;
  }
  if (isIdxFile(url)) {
    // Beside the shell, never in the evictable puzzle cache. head-live is
    // stale-while-revalidate (the cache is the offline copy); the rest is content-named.
    if (isIdxLive(url)) {
      const key = new Request(url.origin + url.pathname);
      event.respondWith(staleWhileRevalidate(event, req, SHELL, key, sweepIdx).catch(() =>
        caches.match(key).then((r) => r || Response.error())));
    } else {
      event.respondWith(cacheFirst(req, SHELL));
    }
    return;
  }
  const name = isPuzzleFile(url) ? PUZZLES : SHELL;
  if (name === PUZZLES && !url.searchParams.has("v")) {
    // The page opens the puzzle it is on by its bare address, but the copy
    // saved for offline is filed under its stamped one (?v=). Held is found
    // by path and served at once: on a
    // slow connection that is up but crawling, a saved puzzle must not wait
    // on the network and leave the page blank.
    event.respondWith(heldFirst(req));
    return;
  }
  if (url.searchParams.has("v")) {
    event.respondWith(cacheFirst(req, name));
  } else {
    const key = new Request(url.origin + url.pathname);
    event.respondWith(staleWhileRevalidate(event, req, name, key).catch(() =>
      caches.match(key).then((r) => r || Response.error())));
  }
});

// The page's messages. "precache": the assets it was loaded with. "save": a
// batch of puzzle files, answered on the port with {done, total, failed}.
// "adopt": the home page and head-live.json the update check fetched, held as
// the copies the next load boots on; answered on the port once written.
self.addEventListener("message", (event) => {
  const d = event.data || {};
  const port = event.ports && event.ports[0];
  if (d.type === "precache") event.waitUntil(precache(d.urls || []));
  if (d.type === "save") event.waitUntil(savePuzzles(d.urls || [], port, d.drop || [], d.keep || [], !!d.list));
  if (d.type === "adopt") event.waitUntil(adopt(d.entries || [], port));
});

// The update check found a newer version and is about to reload (or offer
// to): the copies it compared become the held ones, so the reload boots on
// exactly what the check saw. Only the two files the check fetches are taken.
async function adopt(entries, port) {
  const begun = ++writeSeq;
  const cache = await caches.open(SHELL);
  let fresh = null;
  for (const e of entries) {
    try {
      const url = new URL(e.url, SCOPE);
      if (url.origin !== self.location.origin || typeof e.body !== "string") continue;
      const live = isIdxLive(url);
      if (!live && !isHome(url)) continue;
      const key = new Request(live ? url.origin + url.pathname : SCOPE);
      const res = new Response(e.body, { headers: { "content-type": live ? "application/json" : "text/html" } });
      if (await putNewest(cache, key, res.clone(), begun) && live) fresh = res;
    } catch (err) { /* unreadable: the next refresh brings it */ }
  }
  // Answered first: the reload waits for this, not for the new list to download.
  if (port) port.postMessage({ adopted: true });
  if (fresh) await sweepIdx(fresh);
}

async function precache(urls) {
  const cache = await caches.open(SHELL);
  const keep = new Set();
  for (const u of urls) {
    try {
      const url = new URL(u, SCOPE);
      if (url.origin !== self.location.origin || url.pathname.endsWith("/sw.js")) continue;
      keep.add(url.href);
      if (!(await cache.match(url.href))) await cache.add(new Request(url.href));
    } catch (e) { /* offline or a bad URL: the next load tries again */ }
  }
  try {
    if (!(await cache.match(new Request(SCOPE)))) await cache.add(new Request(SCOPE));
  } catch (e) { /* same */ }
  // The held home page can be newer than the page sending this (the network
  // copy lands after a slow launch fell back to the held one). Its stamps are
  // what the next offline launch asks for, so they are fetched and kept too,
  // never dropped as "no longer used".
  try {
    const home = await cache.match(new Request(SCOPE));
    const html = home ? await home.text() : "";
    for (const m of html.match(/(?:src|href)="[^"]*\?v=[0-9a-f]+"/g) || []) {
      const url = new URL(m.slice(m.indexOf('"') + 1, -1), SCOPE);
      if (url.origin !== self.location.origin) continue;
      keep.add(url.href);
      try { if (!(await cache.match(url.href))) await cache.add(new Request(url.href)); } catch (e) { /* next time */ }
    }
  } catch (e) { /* unreadable: keep only the page's own */ }
  // A stamped URL neither page uses: an older stamp, or a file no page names
  // any more, which would otherwise stay on the device for good.
  for (const k of await cache.keys()) {
    if (k.url.includes("?v=") && !keep.has(k.url)) await cache.delete(k);
  }
}

async function savePuzzles(urls, port, drop, keep, wantList) {
  const cache = await caches.open(PUZZLES);
  // Recycling: files the page says are solved or out of the batch (any ?v=).
  for (const u of drop) {
    try { await cache.delete(new Request(new URL(u, SCOPE).href), { ignoreSearch: true }); } catch (e) { /* skip */ }
  }
  let done = 0, failed = 0;
  for (const u of urls) {
    try {
      const req = new Request(new URL(u, SCOPE).href);
      if (!(await cache.match(req))) {
        const res = await fetchTimed(req);
        if (!res.ok) throw new Error("HTTP " + res.status);
        const buf = await res.arrayBuffer();
        // Oversize: not saved, not an error (the puzzle still opens online).
        if (buf.byteLength <= MAX_FILE_BYTES) await cache.put(req, new Response(buf, { headers: res.headers }));
      }
      done++;
    } catch (e) { failed++; }
    if (port) port.postMessage({ done, failed, total: urls.length });
  }
  try {
    await (await caches.open(SHELL)).put(KEEP_KEY, new Response(JSON.stringify(keep), { headers: { "content-type": "application/json" } }));
  } catch (e) { /* the page sends it again with the next save */ }
  await trimPuzzles(cache, keep);
  const list = wantList ? await holdList() : true;
  if (port) port.postMessage({ done, failed, total: urls.length, list, finished: true });
}

/* A push MUST result in a visible notification. A browser that sees one pass
   silently substitutes its own "this site was updated in the background", and
   revokes the permission if it keeps happening — so a payload that will not
   parse still shows something rather than nothing. */
self.addEventListener("push", (event) => {
  let d = {};
  try { d = event.data ? event.data.json() : {}; } catch (e) { d = {}; }
  event.waitUntil(self.registration.showNotification(d.title || "A new puzzle is up", {
    body: d.body || "",
    icon: "icon-192.png",
    badge: "icon-192.png",
    // One notification per puzzle: a second push for the same one replaces it
    // rather than stacking, which is what happens if a run is retried.
    tag: d.tag || "cryptic-teacher",
    data: { url: d.url || "./" },
  }));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const raw = (event.notification.data && event.notification.data.url) || "./";
  // src=push lets the page count the tap as its own event ("push-open").
  const url = raw + (raw.indexOf("?") < 0 ? "?" : "&") + "src=push";
  const scope = new URL("./", self.location).href;
  // A tab already on the site is the one with the solver's grid in it, so the
  // notification steers that tab instead of opening a second copy of the app.
  event.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true })
    .then((wins) => {
      for (const w of wins) {
        if (!w.url.startsWith(scope)) continue;
        if (w.navigate) return w.navigate(url).then((c) => (c || w).focus());
        return w.focus();
      }
      return self.clients.openWindow(url);
    }));
});
