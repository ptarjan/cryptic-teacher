import { S } from "./state.js";
import { $ } from "./dom.js";
import { SYNC_RESERVED } from "./count.js";
import { store } from "./store.js";
import { ALIAS, buildTables, BY_ID, BY_NUMBER, canonicalId, INDEX, IS_ID } from "./ids.js";
import { savedProgress } from "./progress.js";
import { seriesName } from "./badges.js";
import { renderPicker, resetListCaches } from "./picker.js";
import { adoptRow, at } from "./open.js";

  // ---------- the list, on demand ----------
  // A progressive boot hands this file a PARTIAL index: INDEX.puzzles is only the newest rows, INDEX.partial is
  // true and INDEX.idx = {live, stat} is head-live.json and head-static's table (index.html, ctIdx.compose). The
  // rest comes from puzzles/idx/ when something needs it, a series and year at a time (loadShards).
  const IDX_ALL_MS = 1500;        // a focus waits this long for a typed series before loading the rest
  const IDX_BUNDLE_MIN = 12;      // more shards than this come as the one bundle
  const idxHave = new Set();      // "series/year" keys merged so far
  const idxFlight = {};           // key -> a promise of whether it came, while its fetch is out
  let idxGot = null;              // { rows, unlisted } of shards that came and are not in the list yet
  let idxWaiters = [];            // callbacks for the list being whole
  let idxBundleOut = false;
  let idxAllTimer = null;
  const idxManifest = () => (INDEX.idx && INDEX.idx.live && INDEX.idx.live.manifest) || {};
  // Whether INDEX.puzzles is every listed puzzle.
  export function listFull() { return !INDEX.partial; }
  function idxFinish(ok) {
    const w = idxWaiters;
    idxWaiters = [];
    w.forEach((f) => f(ok));
  }
  // Everything computed from the old list is stale once new rows are in, so rebuild and redraw.
  function idxMerge(rows, unlisted) {
    const seen = new Set(INDEX.puzzles.map((p) => p.id));
    rows.forEach((r) => { if (!seen.has(r.id)) { seen.add(r.id); INDEX.puzzles.push(r); } });
    if (unlisted && unlisted.length) {
      INDEX.unlisted = INDEX.unlisted || [];
      const have = new Set(INDEX.unlisted.map((p) => p.id));
      unlisted.forEach((r) => { if (!have.has(r.id)) INDEX.unlisted.push(r); });
    }
    INDEX.puzzles.sort(window.ctIdx.order);   // idx.js: the one order of the list
    if (Object.keys(idxManifest()).every((k) => idxHave.has(k))) INDEX.partial = false;
    idxRefresh();
  }
  function idxRefresh() {
    buildTables();
    // The open puzzle's row may have been made from its own file (fastOpen in boot.js): take the real one.
    if (S.meta && S.P && BY_ID[S.meta.id] !== S.meta) adoptRow(BY_ID[S.meta.id]);
    resetListCaches();
    migrateSavedIds();
    const panel = $("picker-panel");
    if (panel && !panel.classList.contains("hidden")) renderPicker();
  }
  function idxFlush() {
    if (!idxGot) return;
    const { rows, unlisted } = idxGot;
    idxGot = null;
    idxMerge(rows, unlisted);
  }
  // Fetches and merges the shards named (keys: "series/year" strings; all when omitted), then calls cb(true), or
  // cb(false) if any fetch failed. A shard already in flight is not asked for twice, but cb waits for it.
  export function loadShards(keys, cb) {
    cb = cb || function () {};
    if (listFull()) return cb(true);
    if (!INDEX.idx || !window.ctIdx || !window.fetch) { idxWaiters.push(cb); return undefined; }
    const manifest = idxManifest();
    const want = (keys || Object.keys(manifest)).filter((k) => k in manifest && !idxHave.has(k));
    if (!want.length) { idxFlush(); return cb(true); }
    const live = INDEX.idx.live, stat = INDEX.idx.stat, cuts = live.percentileCuts;
    const take = (key, compact) => {
      idxHave.add(key);
      idxGot = idxGot || { rows: [], unlisted: [] };
      window.ctIdx.expandShard(key, compact, stat, cuts).forEach((r) => { (r.unlisted ? idxGot.unlisted : idxGot.rows).push(r); });
    };
    const json = (name) => fetchWithin(at("puzzles/idx/" + name))
      .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
    // On a failure too: what did arrive is kept.
    const settle = (ok) => { idxFlush(); cb(ok); };
    if (want.length > IDX_BUNDLE_MIN && live.bundle) {
      if (idxBundleOut) { idxWaiters.push(cb); return undefined; }
      idxBundleOut = true;
      json(live.bundle).then((b) => {
        Object.keys(manifest).forEach((k) => { if (!idxHave.has(k) && b[k]) take(k, b[k]); });
        idxBundleOut = false;
        settle(true);
        idxFinish(true);
      }).catch(() => { idxBundleOut = false; settle(false); idxFinish(false); });
      return undefined;
    }
    Promise.all(want.map((key) => {
      idxFlight[key] = idxFlight[key] || json(key.replace("/", "-") + "." + manifest[key] + ".json")
        .then((c) => { take(key, c); return true; }).catch(() => false)
        .then((ok) => { delete idxFlight[key]; return ok; });
      return idxFlight[key];
    })).then((came) => settle(came.every(Boolean)));
    return undefined;
  }
  // Everything, in a moment: a focus on the search box says a search may be coming, but a series typed first
  // should be answered by its own shards.
  export function loadAllSoon() {
    if (listFull() || idxAllTimer !== null) return;
    idxAllTimer = setTimeout(() => { idxAllTimer = null; loadShards(); }, IDX_ALL_MS);
  }
  export function loadAllNow() {
    if (idxAllTimer !== null) { clearTimeout(idxAllTimer); idxAllTimer = null; }
    loadShards();
  }
  // The series a search term or the paper menu names.
  function idxSeriesNamed(term) {
    const out = [];
    Object.keys(idxManifest()).forEach((k) => {
      const s = k.split("/")[0];
      if (out.indexOf(s) < 0 && (s === term || seriesName(s).toLowerCase() === term)) out.push(s);
    });
    return out;
  }
  // What a query needs from the shards not here yet. A series with at most a number beside it ("281 genius") asks
  // for that series' shards first and the rest follow; any other query or menu needs every row now.
  export function loadForQuery(q) {
    if (listFull()) return;
    const terms = q.split(/\s+/).filter(Boolean);
    const paper = (($("picker-paper") || {}).value || "");
    const menus = ["picker-band", "picker-joy", "picker-tag"].some((id) => ($(id) || {}).value);
    const narrowed = terms.length || paper || menus;
    if (!narrowed) return;
    const series = paper ? paper.split(",") : [];
    terms.forEach((t) => { idxSeriesNamed(t).forEach((s) => { if (series.indexOf(s) < 0) series.push(s); }); });
    const others = menus ||
      terms.some((t) => !idxSeriesNamed(t).length && !/^\d+$/.test(t));
    if (!series.length || others) { loadAllNow(); return; }
    // Only a number beside the series: its shards answer it.
    const keys = Object.keys(idxManifest()).filter((k) => series.indexOf(k.split("/")[0]) >= 0);
    loadShards(keys, () => { loadAllSoon(); });
  }
  // A shared link whose id this list does not know: a series-date alias ("metro-20260105") needs that series'
  // shards. If they do not name it either, or the link is a bare number, every row is fetched.
  export function loadForLink(raw, cb) {
    if (listFull() || IS_ID[raw] || BY_ID[raw]) return cb();
    const series = Object.keys(idxManifest()).map((k) => k.split("/")[0])
      .filter((s, i, a) => a.indexOf(s) === i && raw.indexOf(s + "-") === 0);
    const keys = series.length ? Object.keys(idxManifest()).filter((k) => series.indexOf(k.split("/")[0]) >= 0) : null;
    loadShards(keys, () => {
      if (!IS_ID[raw] && !ALIAS[raw] && !BY_NUMBER[raw] && keys) loadShards(null, cb); else cb();
    });
  }

  // Saved progress moves with the id, once.
  export function migrateSavedIds() {
    const keys = store.keys().filter((k) => k.indexOf("ct:") === 0);
    keys.forEach((k) => {
      const old = k.slice(3);
      if (SYNC_RESERVED[old]) return;
      const id = canonicalId(old);
      if (id === old) return;
      const v = store.get(k, null);
      // Never clobber: a save already under the new id is the newer of the two.
      if (v && !store.get("ct:" + id, null)) store.set("ct:" + id, v);
      store.del(k);
    });
    const last = store.get("ct:last", null);
    if (last) store.set("ct:last", canonicalId(last));
  }

  // A fetch that cannot hang: a captive or dead wifi accepts the connection and never answers, and a bare fetch
  // then waits forever. This gives up when no headers have arrived in `ms`, with a rejection as a dead network
  // gives. A body that is slow once the answer began is left alone.
  const NET_WAIT_MS = 8000;
  function fetchWithin(url, opts, ms) {
    const ctl = window.AbortController ? new AbortController() : null;
    if (!ctl) return window.fetch(url, opts);
    const timer = setTimeout(() => ctl.abort(), ms || NET_WAIT_MS);
    return window.fetch(url, { ...(opts || {}), signal: ctl.signal })
      .then((r) => { clearTimeout(timer); return r; }, (e) => { clearTimeout(timer); throw e; });
  }

  // A puzzle drawn from its own file before its row is known (fastOpen in boot.js). The unstamped address is what
  // sw.js answers from a held copy, so what was served is kept: the update check compares it with the server's.
  export const served = { url: "", text: "" };
  export function fetchServed(id) {
    const url = at("puzzles/" + id + ".js.gz");
    return fetchWithin(url, { cache: "no-cache" })
      .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.arrayBuffer(); })
      .then(unzipText)
      .then((text) => {
        new Function("window", text)(window);
        served.url = url;
        served.text = text;
        return window.CRYPTIC_PUZZLES[id];
      });
  }

  // A puzzle file is fetched only when something needs its contents. puzzleLoad[id] is the queue of callbacks
  // while the file is in flight, and 1 once it has settled. Settled, not loaded: a file that 404s is never asked
  // for again.
  export const puzzleLoad = {};
  export function loadPuzzle(id, done) {
    const q = puzzleLoad[id];
    if (q === 1 || window.CRYPTIC_PUZZLES[id]) return done();
    if (q) { q.push(done); return; }
    const p = BY_ID[id];
    if (!p) return done();
    puzzleLoad[id] = [done];
    // Settled for good only when the server ANSWERED (a puzzle, or a 404). A network that never answered leaves
    // the id free to be asked for again, or one dropped connection would lose the puzzle until a reload.
    let answered = false;
    const settle = () => {
      const waiting = puzzleLoad[id];
      if (answered || window.CRYPTIC_PUZZLES[id]) puzzleLoad[id] = 1; else delete puzzleLoad[id];
      waiting.forEach((f) => f());
    };
    // ?v=<content hash> so an updated puzzle is never served from cache
    const v = p.v ? "?v=" + p.v : "";
    const script = () => {
      const s = document.createElement("script");
      s.src = at("puzzles/" + p.file + v);
      s.onload = s.onerror = settle;
      document.head.appendChild(s);
    };
    // The site ships puzzles/<id>.js.gz, not the .js (tools/stage_site.py: Pages counts the artifact uncompressed
    // and cannot serve a .gz with Content-Encoding), so it is inflated here and run as a script tag would run it.
    // The .js script tag is the fallback: file:// and the Node harnesses (no fetch), or a checkout with no .gz
    // built.
    if (!window.fetch) { answered = true; return script(); }
    fetchWithin(at("puzzles/" + p.file + ".gz" + v))
      .then((r) => { answered = true; if (!r.ok) throw new Error("HTTP " + r.status); return r.arrayBuffer(); })
      .then(unzipText)
      .then((text) => { new Function("window", text)(window); })
      // One or the other, never both: a callback that throws is that callback's own error, and is reported as it.
      .then(settle, () => (window.CRYPTIC_PUZZLES[id] || !answered ? settle() : script()));
  }

  // The text in a .gz's bytes. inflate.js is for browsers without DecompressionStream (Safari before 16.4, Firefox
  // before 113). Bytes that are not gzip are taken as the text itself, for a server that sent the .gz with
  // Content-Encoding and so had the browser inflate it already.
  let inflateLoad = null;
  export function unzipText(buf) {
    const bytes = new Uint8Array(buf);
    if (bytes[0] !== 0x1f || bytes[1] !== 0x8b) return new TextDecoder().decode(bytes);
    if (window.DecompressionStream) {
      return new Response(new Blob([bytes]).stream()
        .pipeThrough(new window.DecompressionStream("gzip"))).text();
    }
    inflateLoad = inflateLoad || new Promise((ok, fail) => {
      const s = document.createElement("script");
      s.src = at("inflate.js");
      s.onload = () => (window.ctGunzip ? ok(window.ctGunzip) : fail(new Error("no inflate")));
      s.onerror = () => { inflateLoad = null; fail(new Error("no inflate")); };
      document.head.appendChild(s);
    });
    return inflateLoad.then((gunzip) => new TextDecoder().decode(gunzip(bytes)));
  }

  // Fetches the puzzles the picker needs the answers for: the ones with letters saved. `then` runs once per
  // puzzle. Safe to call again, as the picker does when it opens: a sync pull can bring progress on a puzzle never
  // fetched here.
  export function loadStartedPuzzles(then) {
    Object.keys(savedProgress()).forEach((id) => { if (BY_ID[id]) loadPuzzle(id, then); });
  }
