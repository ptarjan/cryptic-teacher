/* The service worker: it delivers pushes, and it lets the app open with no network.
   Offline caching covers same-origin GETs only; the sync Worker is another origin and is never touched here.
   - A STAMPED asset (?v=<content hash>, tools/stamp_assets.py) is CACHE-FIRST: its URL changes with its bytes,
     so a cached copy is never stale.
   - An UNSTAMPED puzzle file (the direct open, fastOpen in web/app/boot.js) is served from the puzzle cache if any
     stamp of it is held. The page then compares what it was served with the server's copy, and hands over a
     corrected one the same way as below ("adopt"). The cache holds one copy of a puzzle: a newer stamp replaces
     the older.
   - The home page and anything unstamped (head-live.json, the manifest) is STALE-WHILE-REVALIDATE, so a launch
     never waits on a slow or dead network. The page compares its stamps and its index with the server's
     (autoUpdateInit in web/app/update.js) and, before it reloads, hands over the copies it compared ("adopt"),
     so the reloaded page finds nothing newer.
   - Puzzle files have their own cache, capped at MAX_PUZZLES, oldest out first. Every puzzle opened lands there,
     and the page sends batches in "save" messages (web/app/offline.js).
   - puzzles/idx/ (the progressive puzzle list) is in the shell cache: head-live.json stale-while-revalidate, the
     content-named head-static, shards and bundle cache-first. A new head-live replaces a held head-static or
     bundle with the one it names and deletes idx files it does not name. A "save" sent with `list` ends only
     once the bundle is held: the page may have read it before this worker had the page.
   - sw.js itself is never cached here, so a new worker is always picked up.
   The page lists its assets in a "precache" message, because the first visit's requests are made before there is
   a worker to see them. Stamped copies no page uses are dropped then.
   Not kept: the /learn/ and archive pages, and anything the sync Worker serves. Offline, a navigation to one of
   those pages is redirected to the app (offlineHome). */

const SHELL = "ct-shell-1";
const PUZZLES = "ct-puzzles-1";
const MAX_PUZZLES = 250;        // OFFLINE_CAP in web/app/offline.js is the same number
const MAX_FILE_BYTES = 300 * 1024;   // a single puzzle file bigger than this is skipped
const KEEP_KEY = new URL("offline-keep.json", new URL("./", self.location)).href;   // in SHELL
const FETCH_GIVE_UP_MS = 8000;

// A fetch that cannot hang: a captive or dead wifi accepts the connection and never answers. With no headers in
// FETCH_GIVE_UP_MS this rejects like a dead network, and the caller's offline path takes over.
function fetchTimed(req) {
  // A race, not an abort signal: a navigation request cannot take an init object without changing its mode.
  let timer;
  const giveUp = new Promise((ok, no) => {
    timer = setTimeout(() => no(new TypeError("no answer in " + FETCH_GIVE_UP_MS + "ms: " + req.url)), FETCH_GIVE_UP_MS);
  });
  return Promise.race([fetch(req), giveUp]).finally(() => clearTimeout(timer));
}

self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));

const SCOPE = new URL("./", self.location).href;
const isPuzzleFile = (url) => /\/puzzles\/.+\.js(\.gz)?$/.test(url.pathname)
  && !isIdxFile(url);
// The progressive index (tools/index_idx.py): head-live.json is rewritten on every filing; head-static.<hash>.js,
// <series>-<year>.<hash>.json and bundle.<hash>.json are named by their content and never change.
const IDX_PATH = new URL("puzzles/idx/", SCOPE).pathname;
function isIdxFile(url) { return url.pathname.startsWith(IDX_PATH); }
const isIdxLive = (url) => url.pathname === IDX_PATH + "head-live.json";
// The idx files head-live names, as file names.
function idxNamed(live) {
  const keep = new Set(["head-live.json", live.static, live.bundle]);
  const m = live.manifest || {};
  for (const k of Object.keys(m)) keep.add(k.replace("/", "-") + "." + m[k] + ".json");
  return keep;
}
// Fetches one idx file by name unless it is held. Resolves to whether it is held now.
async function holdIdx(cache, name) {
  const url = new URL("puzzles/idx/" + name, SCOPE).href;
  try {
    if (!(await cache.match(url))) await cache.add(new Request(url));
    return true;
  } catch (e) { return false; }
}
// Holds what the offline Library reads the whole list from, as the held head-live names it.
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
    // What was held is fetched in its new version, or going offline before the next launch would leave the
    // list short.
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

// `keep`: paths of puzzles with saves on them, never retired by the cap (the stats read every one). The page sends
// it with each save and the worker stores it, so a trim made when a puzzle is opened honours it too.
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

// The held copies of a puzzle file whatever their stamps, oldest first.
async function copiesOf(cache, req) {
  const bare = req.url.split("?")[0];
  return (await cache.keys(req, { ignoreSearch: true })).filter((k) => k.url.split("?")[0] === bare);
}
// Holds a puzzle file as its only copy. Put before the others go, so a failed write loses nothing.
async function holdPuzzle(cache, req, res) {
  await cache.put(req, res);
  for (const k of await copiesOf(cache, req)) if (k.url !== req.url) await cache.delete(k);
}

// With no network, a stamp missing from the cache falls back to any other stamp of the same file: an old stylesheet
// beats none. The held home page can name stamps that were dropped or never fetched. A renamed file has no other
// stamp yet, so the held copy under its old name stands in.
const FORMER = { "app.css": "style.css", "site.js": "appnav.js" };
async function cacheFirst(req, name) {
  const cache = await caches.open(name);
  const hit = await cache.match(req);
  if (hit) return hit;
  let res;
  try { res = await fetchTimed(req); } catch (e) { res = null; }
  if (res && res.ok && !res.redirected) {
    if (name === PUZZLES) { await holdPuzzle(cache, req, res.clone()); await trimPuzzles(cache); }
    else await cache.put(req, res.clone());
    return res;
  }
  let older = await cache.match(req, { ignoreSearch: true });
  const was = req.url.startsWith(SCOPE) && FORMER[req.url.slice(SCOPE.length).split("?")[0]];
  if (!older && was) older = await cache.match(SCOPE + was, { ignoreSearch: true });
  if (older) return older;
  if (res) return res;
  throw new TypeError("offline and not cached: " + req.url);
}

// Where a page the worker cannot fetch is sent instead. A redirect, never the home HTML served at that address: its
// CSS and JS links are relative, so at /puzzles/<id>/ none would load. The puzzle is kept as ?p=<id>.
function offlineHome(url) {
  const rest = url.pathname.slice(new URL(SCOPE).pathname.length);
  const m = rest.match(/^puzzles\/([A-Za-z0-9_.-]+)\/?(?:index\.html)?$/);
  return m && m[1] !== "series" ? SCOPE + "?p=" + encodeURIComponent(m[1]) : SCOPE;
}

// Each write of a held copy (a refresh, an adoption) takes a number when it begins, and lands only if no write begun
// later has landed on that key: a slow refresh must not overwrite an adopted copy. Memory is enough, because a write
// in flight holds the worker awake.
let writeSeq = 0;
const landed = new Map();
async function putNewest(cache, key, res, begun) {
  if ((landed.get(key.url) || 0) > begun) return false;
  landed.set(key.url, begun);
  await cache.put(key, res);
  return true;
}

// The held copy at once, refreshed behind it; the network answers only when none is held. `key` is what the copy is
// filed under: the home page is one entry whatever its ?p=<id>. `onFresh` runs on each refreshed copy and is waited
// for with the refresh. The refresh uses cache "no-cache", because the browser's HTTP cache can hold a copy older
// than an adopted one.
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
  // A dead network just leaves the held copy.
  const quiet = refresh.catch(() => null);
  if (event.waitUntil) event.waitUntil(quiet);
  return held;
}

// A held puzzle file (the newest of its stamps) at once; the network answers only when none is held.
async function heldFirst(req) {
  const cache = await caches.open(PUZZLES);
  const newest = (await copiesOf(cache, req)).pop();
  const held = newest && await cache.match(newest);
  if (held) return held;   // the page checks it against the server (web/app/update.js)
  const res = await fetchTimed(req);
  if (res.ok && !res.redirected) {
    await holdPuzzle(cache, req, res.clone());
    await trimPuzzles(cache);
  }
  return res;
}

self.addEventListener("fetch", (event) => {
  const req = event.request;
  if (req.method !== "GET" || req.headers.has("range")) return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin || url.pathname.endsWith("/sw.js")) return;
  // The page's update check uses cache "no-store" because it wants the server's copy, so the worker stays out.
  if (req.cache === "no-store") return;

  if (req.mode === "navigate") {
    if (isHome(url)) {
      event.respondWith(staleWhileRevalidate(event, req, SHELL, new Request(SCOPE)).catch(() =>
        caches.match(new Request(SCOPE)).then((r) => r || Response.error())));
    } else {
      // Another page: live when online; offline, a redirect to the app.
      event.respondWith(fetchTimed(req).catch(() =>
        caches.match(new Request(SCOPE)).then((r) => (r ? Response.redirect(offlineHome(url), 302) : Response.error()))));
    }
    return;
  }
  if (isIdxFile(url)) {
    // In the shell cache, never the puzzle cache, which evicts.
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
    // The page opens a puzzle by its bare address, but a saved copy is filed under its stamped one, so it is
    // found by path. It is served at once: a saved puzzle must not wait on a crawling connection.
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

// The page's messages. "precache": the assets it was loaded with. "save": a batch of puzzle files, answered on the
// port with {done, failed, total}, and at the end {list, finished} too. "adopt": the home page, head-live.json and
// corrected puzzle file the update check fetched, answered on the port once written.
self.addEventListener("message", (event) => {
  const d = event.data || {};
  const port = event.ports && event.ports[0];
  if (d.type === "precache") event.waitUntil(precache(d.urls || []));
  if (d.type === "save") event.waitUntil(savePuzzles(d.urls || [], port, d.drop || [], d.keep || [], !!d.list));
  if (d.type === "adopt") event.waitUntil(adopt(d.entries || [], port));
});

// Makes the copies the update check compared the held ones, so the reload boots on exactly what the check saw.
// Only the home page, head-live.json and puzzle files are taken.
async function adopt(entries, port) {
  const begun = ++writeSeq;
  const cache = await caches.open(SHELL);
  let fresh = null;
  for (const e of entries) {
    try {
      const url = new URL(e.url, SCOPE);
      if (url.origin !== self.location.origin) continue;
      if (isPuzzleFile(url)) {
        const puzzles = await caches.open(PUZZLES);
        await holdPuzzle(puzzles, new Request(url.href), new Response(e.body));
        await trimPuzzles(puzzles);
        continue;
      }
      if (typeof e.body !== "string") continue;
      const live = isIdxLive(url);
      if (!live && !isHome(url)) continue;
      const key = new Request(live ? url.origin + url.pathname : SCOPE);
      const res = new Response(e.body, { headers: { "content-type": live ? "application/json" : "text/html" } });
      if (await putNewest(cache, key, res.clone(), begun) && live) fresh = res;
    } catch (err) { /* unreadable: the next refresh brings it */ }
  }
  // Answered first: the reload waits for this, and must not wait for the new list to download.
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
  // The held home page can be newer than the page sending this, because its refresh lands behind the page. The next
  // launch asks for its stamps, so they are fetched and kept too.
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
  // A stamped URL neither page uses would otherwise stay on the device for good.
  for (const k of await cache.keys()) {
    if (k.url.includes("?v=") && !keep.has(k.url)) await cache.delete(k);
  }
}

async function savePuzzles(urls, port, drop, keep, wantList) {
  const cache = await caches.open(PUZZLES);
  // Files the page no longer wants held, whatever their stamp.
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
        if (buf.byteLength <= MAX_FILE_BYTES) await holdPuzzle(cache, req, new Response(buf, { headers: res.headers }));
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

/* A push MUST show a notification, even when its payload will not parse. A browser that sees a silent push shows its
   own "this site was updated in the background", and revokes the permission if it keeps happening. */
self.addEventListener("push", (event) => {
  let d = {};
  try { d = event.data ? event.data.json() : {}; } catch (e) { d = {}; }
  event.waitUntil(self.registration.showNotification(d.title || "A new puzzle is up", {
    body: d.body || "",
    icon: "icon-192.png",
    badge: "icon-192.png",
    // One per puzzle: a second push for the same one replaces it rather than stacking.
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
  // Steer a tab already on the site, which holds the solver's grid, rather than open a second copy of the app.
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
