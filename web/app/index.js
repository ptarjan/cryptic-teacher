import { S } from "./state.js";
import { $ } from "./dom.js";
import { SYNC_RESERVED } from "./count.js";
import { store } from "./store.js";
import { ALIAS, buildTables, BY_ID, BY_NUMBER, canonicalId, INDEX, IS_ID } from "./ids.js";
import { savedProgress } from "./progress.js";
import { SERIES_BADGE } from "./badges.js";
import { renderPicker, resetListCaches } from "./picker.js";
import { adoptRow, at } from "./open.js";

  // ---------- the list, on demand ----------
  // Paul 11-02: "It should be progressive. Download what we show."
  // (DESIGN-progressive-index.md.) A progressive boot hands this file a PARTIAL
  // index: INDEX.puzzles is only the newest rows, INDEX.partial is true and
  // INDEX.idx = {live, stat} is head-live.json and head-static's table. The
  // rest of the list comes from puzzles/idx/ when something needs it, a series
  // and year at a time (loadShards), and each arrival is merged in the order
  // fetch_puzzle.py sorts the index in.
  //
  // index.html's loader sets INDEX.idx (ctIdx.compose of head-live and
  // head-static). If a shard will not load, loadShards calls back false.
  const IDX_ALL_MS = 1500;        // a focus waits this long for a typed series before loading the rest
  const IDX_BUNDLE_MIN = 12;      // more shards than this come as the one bundle
  const idxHave = new Set();      // "series/year" keys merged so far
  const idxFlight = {};           // key -> true while its fetch is out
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
  // New rows in; everything computed from the old list is stale, so rebuild and redraw.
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
    // The row the open puzzle was drawn from may have been made from its own
    // file (fastOpen) before the real one arrived: adoptRow takes the real one.
    if (S.meta && S.P && BY_ID[S.meta.id] !== S.meta) adoptRow(BY_ID[S.meta.id]);
    resetListCaches();
    migrateSavedIds();
    const panel = $("picker-panel");
    if (panel && !panel.classList.contains("hidden")) renderPicker();
  }
  // The shards named (keys: "series/year" strings; all when omitted) are
  // fetched, merged, and cb(true) called; cb(false) if the list could not be
  // completed at all. Safe to call again before an answer: a shard already in
  // flight is not asked for twice.
  export function loadShards(keys, cb) {
    cb = cb || function () {};
    if (listFull()) return cb(true);
    if (!INDEX.idx || !window.ctIdx || !window.fetch) { idxWaiters.push(cb); return undefined; }
    const manifest = idxManifest();
    const want = (keys || Object.keys(manifest)).filter((k) => k in manifest && !idxHave.has(k));
    if (!want.length) return cb(true);
    const live = INDEX.idx.live, stat = INDEX.idx.stat, cuts = live.percentileCuts;
    const rows = [], unlisted = [];
    const take = (key, compact) => {
      idxHave.add(key);
      window.ctIdx.expandShard(key, compact, stat, cuts).forEach((r) => { (r.unlisted ? unlisted : rows).push(r); });
    };
    const json = (name) => fetchWithin(at("puzzles/idx/" + name))
      .then((r) => { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); });
    const settle = (ok) => {
      if (ok) { idxMerge(rows, unlisted); cb(true); return; }
      // puzzles/idx is not whole: keep what did arrive and say the list is not complete.
      if (rows.length) idxMerge(rows, unlisted);
      cb(false);
    };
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
    let left = want.length, bad = false;
    want.forEach((key) => {
      if (idxFlight[key]) { left -= 1; return; }
      idxFlight[key] = true;
      json(key.replace("/", "-") + "." + manifest[key] + ".json")
        .then((c) => { take(key, c); }, () => { bad = true; })
        .then(() => {
          delete idxFlight[key];
          if (--left === 0) settle(!bad);
        });
    });
    if (left === 0) { settle(!bad); }
    return undefined;
  }
  // Everything, in a moment: a focus on the search box says a search may be
  // coming, but a series typed first should be answered by its own shards.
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
      if (out.indexOf(s) < 0 && (s === term || (SERIES_BADGE[s] || [""])[0].toLowerCase() === term)) out.push(s);
    });
    return out;
  }
  // What a query needs from the shards not here yet. A term that names a
  // series ("281 genius") asks for that series' shards first and the rest
  // follow in a moment; any other query or menu needs every row now.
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
  // A shared link whose id is not one this list knows: a series-date alias
  // ("metro-20260105") needs that series' shards, and if they do not name it
  // either, or the link is a bare number, every row is fetched.
  export function loadForLink(raw, cb) {
    if (listFull() || IS_ID[raw] || BY_ID[raw]) return cb();
    const series = Object.keys(idxManifest()).map((k) => k.split("/")[0])
      .filter((s, i, a) => a.indexOf(s) === i && raw.indexOf(s + "-") === 0);
    const keys = series.length ? Object.keys(idxManifest()).filter((k) => series.indexOf(k.split("/")[0]) >= 0) : null;
    loadShards(keys, () => {
      if (!IS_ID[raw] && !ALIAS[raw] && !BY_NUMBER[raw] && keys) loadShards(null, cb); else cb();
    });
  }

  // Saved progress moves with the id, once. Anyone mid-grid keeps their grid.
  export function migrateSavedIds() {
    const keys = store.keys().filter((k) => k.indexOf("ct:") === 0);
    keys.forEach((k) => {
      const old = k.slice(3);
      if (SYNC_RESERVED[old]) return;
      const id = canonicalId(old);
      if (id === old) return;
      const v = store.get(k, null);
      // Never clobber: if this browser has already played the namespaced one,
      // that save is the newer of the two and the old key is just debris.
      if (v && !store.get("ct:" + id, null)) store.set("ct:" + id, v);
      store.del(k);
    });
    const last = store.get("ct:last", null);
    if (last) store.set("ct:last", canonicalId(last));
  }

  // A puzzle file is fetched when something needs it, and not before.
  //
  // Loading every puzzle in the index before painting would be hundreds of
  // requests and over a megabyte to put one crossword on the screen. Two things
  // need a puzzle's contents — openPuzzle, and pickerStatus for a puzzle you
  // have already put letters in — and both of them ask for it.
  //
  // puzzleLoad[id] is the queue of callbacks while the file is in flight, and 1
  // once it has settled. Settled, not loaded: a file that 404s answers everyone
  // waiting and is never asked for again, because a loader that retries on
  // missing is a loader that spins.
  // A fetch that cannot hang. A captive or dead wifi accepts the connection and
  // never answers, and a bare fetch then waits forever: the page sat blank (Paul,
  // 11-27). This gives up when no ANSWER (headers) has arrived in `ms`, with the
  // same rejection a dead network gives, so every caller has exactly one failure
  // path. A body that is slow once the answer began is left alone.
  const NET_WAIT_MS = 8000;
  export function fetchWithin(url, opts, ms) {
    const ctl = window.AbortController ? new AbortController() : null;
    if (!ctl) return window.fetch(url, opts);
    const timer = setTimeout(() => ctl.abort(), ms || NET_WAIT_MS);
    return window.fetch(url, { ...(opts || {}), signal: ctl.signal })
      .then((r) => { clearTimeout(timer); return r; }, (e) => { clearTimeout(timer); throw e; });
  }

  export const puzzleLoad = {};
  export function loadPuzzle(id, done) {
    const q = puzzleLoad[id];
    if (q === 1 || window.CRYPTIC_PUZZLES[id]) return done();
    if (q) { q.push(done); return; }
    const p = BY_ID[id];
    if (!p) return done();
    puzzleLoad[id] = [done];
    // Settled for good only when the server ANSWERED (a puzzle, or a 404 that
    // means it is gone). A network that never answered leaves the id free to be
    // asked for again: otherwise one dropped connection made a puzzle
    // permanently "missing" until the page was reloaded.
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
    // The site ships puzzles/<id>.js.gz, not the .js (tools/stage_site.py:
    // Pages counts the artifact uncompressed, and cannot serve a .gz with
    // Content-Encoding), so it is fetched and inflated here and run the way
    // the script tag would run it. The .js script tag is the way in wherever
    // that fails: file:// (no fetch), a checkout served as it stands (no .gz
    // built), and the Node harnesses, whose window has no fetch.
    if (!window.fetch) { answered = true; return script(); }
    fetchWithin(at("puzzles/" + p.file + ".gz" + v))
      .then((r) => { answered = true; if (!r.ok) throw new Error("HTTP " + r.status); return r.arrayBuffer(); })
      .then(unzipText)
      .then((text) => { new Function("window", text)(window); settle(); })
      .catch(() => (window.CRYPTIC_PUZZLES[id] || !answered ? settle() : script()));
  }

  // The text in a .gz's bytes. DecompressionStream where the browser has it;
  // inflate.js, loaded on first need, where it does not (Safari before 16.4,
  // Firefox before 113). Bytes that are not gzip are taken as the text itself,
  // for a server that sent the .gz with Content-Encoding and so had the
  // browser inflate it already.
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

  // The puzzles the picker needs the answers for: the ones with letters saved.
  // pickerStatus stops at the saved progress for anything else, so fetching the
  // rest would buy nothing. Idempotent, and called again when the picker opens,
  // because a sync pull can hand this browser progress on a puzzle it has never
  // held.
  export function loadStartedPuzzles(then) {
    // Driven off the SAVES, which are a handful, rather than off the whole
    // catalogue filtered down to that handful — the picker calls this every
    // time it opens. The two are the same set from opposite sides:
    // savedProgress() holds only ids with letters, and BY_ID is the membership
    // test the filter was making.
    Object.keys(savedProgress()).forEach((id) => { if (BY_ID[id]) loadPuzzle(id, then); });
  }
