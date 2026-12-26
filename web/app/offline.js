import { S } from "./state.js";
import { $ } from "./dom.js";
import { store } from "./store.js";
import { BY_ID, INDEX } from "./ids.js";
import { listFull, loadShards } from "./index.js";
import { savedProgress } from "./progress.js";
import { syncFails } from "./sync.js";
import { isAppMode, pickerStatus, renderPicker } from "./picker.js";
import { at } from "./open.js";

  // ---------- offline ----------
  // sw.js keeps the app and every puzzle opened (see its header). This is the
  // page's half: tell the worker what the page loaded, let the solver save a
  // batch before a flight, and show which puzzles a dead connection can open.
  const PUZZLE_CACHE = "ct-puzzles-1";   // the name sw.js files puzzles under
  const OFFLINE_BATCH = 100;   // about 1 MB gzipped (median puzzle ~10 KB)
  const OFFLINE_CAP = 250;     // sw.js MAX_PUZZLES: the most the device keeps
  const offlineOK = () => !!(navigator.serviceWorker && window.caches && typeof fetch === "function");
  // Offline is the browser saying so, or the server not answering: wifi that
  // is up but dead (a plane) leaves navigator.onLine true.
  let netDown = false;
  export const isOffline = () => netDown || (typeof navigator !== "undefined" && navigator.onLine === false);
  export let offlineFiles = null;   // puzzle files held on this device, once read

  // sw.js is the one file the worker never answers, so fetching it asks the
  // server itself. Any change of state redraws what depends on it.
  const PROBE_MS = 5000;
  export function probeNet() {
    if (!offlineOK()) return;
    const ctl = window.AbortController ? new AbortController() : null;
    const timer = ctl && setTimeout(() => ctl.abort(), PROBE_MS);
    fetch(at("sw.js"), { cache: "no-store", method: "HEAD", ...(ctl ? { signal: ctl.signal } : {}) })
      .then((r) => r.ok, () => false)
      .then((ok) => {
        clearTimeout(timer);
        if (netDown === !ok) return;
        netDown = !ok;
        offlineRefresh(() => {
          if (!$("picker-panel").classList.contains("hidden")) renderPicker();
        }, true);
      });
  }

  // While offline with the cache read: a test of whether a puzzle row can be
  // opened here. Null otherwise (the list is the normal one).
  export function offlineList() {
    if (!isOffline() || !offlineFiles) return null;
    return (p) => offlineHas(p) === true;
  }

  const puzzleUrl = (p) => at("puzzles/" + p.file + ".gz" + (p.v ? "?v=" + p.v : ""));

  // true / false while offline and the cache has been read; null otherwise,
  // when nothing is to be said about it.
  export function offlineHas(p) {
    if (!isOffline() || !offlineFiles) return null;
    const own = BY_ID[p.reprintOf || p.id];
    return !!(own && offlineFiles.has(own.file));
  }

  export function offlineRefresh(then, always) {
    if (!offlineOK()) return;
    caches.open(PUZZLE_CACHE).then((c) => c.keys()).then((keys) => {
      const held = new Set(keys.map((k) => decodeURIComponent(new URL(k.url).pathname)
        .replace(/^.*\/puzzles\//, "").replace(/\.gz$/, "")));
      const changed = !offlineFiles || held.size !== offlineFiles.size;
      offlineFiles = held;
      renderOfflineBox();
      if ((changed || always) && then) then();
    }).catch(() => {});
  }

  // The next puzzles this solver would be handed: unfinished ones they have
  // started, then the newest annotated ones from the papers they play (every
  // paper while they have played none), skipping finished grids.
  // With `more` (the Save now button), only puzzles not held yet, so every
  // tap adds puzzles until the device holds OFFLINE_CAP.
  function offlineBatch(more) {
    const prog = savedProgress();
    const out = [], seen = {};
    const has = more && offlineFiles ? offlineFiles : new Set();
    const size = more ? Math.min(OFFLINE_BATCH, Math.max(0, OFFLINE_CAP - has.size)) : OFFLINE_BATCH;
    const add = (p) => {
      if (p && p.file && !p.reprintOf && !seen[p.id] && !has.has(p.file) && out.length < size) { seen[p.id] = 1; out.push(p); }
    };
    Object.keys(prog).forEach((id) => { if (BY_ID[id] && !pickerStatus(BY_ID[id]).done) add(BY_ID[id]); });
    const played = new Set(Object.keys(prog).map((id) => BY_ID[id] && BY_ID[id].series).filter(Boolean));
    for (const p of INDEX.puzzles) {
      if (out.length >= size) break;
      if (!p.annotated || (played.size && !played.has(p.series))) continue;
      if (prog[p.id] && pickerStatus(p).done) continue;
      add(p);
    }
    return out;
  }

  // Files of the puzzles this solver has completed. A finished puzzle is not
  // one to play, so it is not counted as "ready offline", but its file stays on
  // the device: the stats read every puzzle with a save (whenStartedLoaded).
  function solvedFiles() {
    const out = new Set(), prog = savedProgress();
    Object.keys(prog).forEach((id) => {
      const p = BY_ID[id], own = p && BY_ID[p.reprintOf || p.id];
      if (own && own.file && pickerStatus(p).done) out.add(own.file);
    });
    return out;
  }
  // How many saved puzzles are still worth having: held, and not completed.
  function offlineCount() {
    if (!offlineFiles) return 0;
    const solved = solvedFiles();
    let n = 0;
    offlineFiles.forEach((f) => { if (!solved.has(f)) n++; });
    return n;
  }

  // `flash` marks the answer to a tap: the line pulses even when its words are
  // the same as before, so a second tap that changes nothing still shows it ran.
  function offlineNote(msg, flash) {
    const el = $("offline-status");
    if (!el) return;
    el.textContent = msg;
    if (!flash) return;
    el.classList.remove("flash");
    void el.offsetWidth;   // restart the animation if it is already showing
    el.classList.add("flash");
  }

  const readyText = (n) => (n ? `${n} puzzle${n > 1 ? "s" : ""} ready offline` : "No puzzles saved offline yet");
  let offlineBusy = false;
  // The Save now button is its own progress display: while any save runs, the
  // automatic one included, it reads "saving…" and takes no taps. A disabled
  // button that still said "save now" looked live and swallowed taps silently.
  function offlineBtn(busy) {
    const b = $("btn-offline");
    if (!b) return;
    b.disabled = !!busy;
    b.textContent = busy ? "saving…" : "save now";
  }
  function renderOfflineBox() {
    const box = $("offline-box");
    if (!box || !offlineOK()) return;
    box.classList.remove("hidden");
    if (!offlineBusy) offlineNote(readyText(offlineCount()));
  }

  // Saving needs no tap: the page does it once idle after loading online, at
  // most every OFFLINE_EVERY_MS, and again when a puzzle is solved (`force`).
  const OFFLINE_EVERY_MS = 6 * 3600 * 1000;
  const OFFLINE_KEY = "ct:offline-at";
  const OFFLINE_BATCH_KEY = "ct:offline-batch";   // files the last batch held
  export function offlineAuto(force) {
    if (isOffline() || offlineBusy) return;
    const c = navigator.connection;
    if (c && c.saveData) return;
    const last = Number(store.get(OFFLINE_KEY, 0)) || 0;
    if (!force && Date.now() - last < OFFLINE_EVERY_MS) return;
    saveOffline(true);
  }

  function saveOffline(quiet, listed) {
    if (isOffline()) { offlineNote("You’re offline. Connect to wifi and try again.", !quiet); return; }
    // Offline search and the Library need every row, so the list is completed
    // first (once: a list that cannot be completed saves what it has).
    // Only the installed app does that on its own (it needs everything offline);
    // the automatic save in a browser tab saves what the page already has and
    // fetches no shard it was not asked for. Save now always completes the list.
    if (!listed && !listFull() && (!quiet || isAppMode())) {
      // Fetching the list takes a while on a slow line: the tap is answered now,
      // and the button is held so it cannot start a second fetch.
      if (offlineBusy) return;
      offlineBusy = true;
      offlineBtn(true);
      if (!quiet) offlineNote("Getting the full puzzle list…");
      loadShards(null, () => { offlineBusy = false; saveOffline(quiet, true); });
      return;
    }
    const more = !quiet;
    const rows = offlineBatch(more);
    if (offlineBusy) return;
    // Recycling. Dropped: one the last batch held that this pick no longer
    // includes. Kept: every puzzle with letters on it, finished or not (the
    // stats need its answers offline), and anything merely opened (the
    // worker's cap retires those, oldest first). A finished puzzle's file the
    // device lost (an older version dropped them) is fetched again. Letters live in localStorage and the sync
    // Worker, never in this cache, so a drop cannot lose progress; and while a
    // sync push is failing, nothing is dropped at all.
    const prog = savedProgress();
    const want = new Set(rows.map((p) => p.file));
    const started = new Set(), solved = new Set(), ownOf = {};
    Object.keys(prog).forEach((id) => {
      const p = BY_ID[id], own = p && BY_ID[p.reprintOf || p.id];
      if (!own || !own.file) return;
      ownOf[own.file] = own;
      (pickerStatus(p).done ? solved : started).add(own.file);
    });
    const prev = store.get(OFFLINE_BATCH_KEY, []) || [];
    // Save now adds to what the last batch held rather than replacing it.
    if (more) prev.forEach((f) => want.add(f));
    // Candidates: the last batch and (on the quiet,
    // automatic save) anything else held that is not in this pick, such as
    // puzzles merely opened once. The open puzzle stays.
    const cur = S.P && BY_ID[S.P.reprintOf || S.P.id];
    const stale = more || !offlineFiles ? [] : [...offlineFiles].filter((f) => !(cur && cur.file === f));
    // A partial list does not know every started puzzle, so it drops nothing.
    let dropFiles = syncFails || !listFull() ? [] : [...new Set([...prev, ...stale])].filter((f) => !want.has(f) && !started.has(f) && !solved.has(f));
    if (offlineFiles) for (let i = dropFiles.length - 1; i >= 0; i--) if (!offlineFiles.has(dropFiles[i])) dropFiles.splice(i, 1);
    // Both stored forms of a file: the .gz and the plain script.
    const drop = [];
    dropFiles.forEach((f) => { drop.push(at("puzzles/" + f + ".gz"), at("puzzles/" + f)); });
    // The worker's cap must not retire a puzzle with letters on it.
    const keep = [...started, ...solved].map((f) => at("puzzles/" + f + ".gz"));
    // Finished puzzles not held: the stats cannot count them offline.
    const owed = !offlineFiles ? [] : [...solved].filter((f) => !offlineFiles.has(f))
      .map((f) => ownOf[f]);
    const files = rows.concat(owed);
    // With the whole list here, the worker is to hold it too: offline, the
    // older saved puzzles are named nowhere else.
    const list = listFull();
    if (!files.length && !drop.length) {
      if (list && navigator.serviceWorker) navigator.serviceWorker.ready.then((reg) => reg.active.postMessage({ type: "save", keep, list })).catch(() => {});
      const n = offlineCount();
      offlineBtn(false);
      offlineNote(more && n >= OFFLINE_CAP ? `${n} puzzles ready offline, the most this device keeps`
        : more ? `Nothing new to save${n ? " — " + readyText(n) : ""}` : readyText(n), more);
      return;
    }
    if (!navigator.serviceWorker) { offlineBtn(false); offlineNote("Offline saving isn’t available in this browser.", more); return; }
    offlineBusy = true;
    offlineBtn(true);
    offlineNote(files.length ? `Saving 0 of ${files.length}…` : "Tidying saved puzzles…");
    // The count is read back from the cache before the line is written, so it
    // says what the device now holds.
    const end = (msg) => {
      offlineBusy = false;
      offlineBtn(false);
      offlineRefresh(() => {
        offlineNote(msg(offlineCount()), more);
        if (!$("picker-panel").classList.contains("hidden")) renderPicker();
      }, true);
    };
    navigator.serviceWorker.ready.then((reg) => {
      const ch = new MessageChannel();
      ch.port1.onmessage = (ev) => {
        const m = ev.data || {};
        if (!m.finished) { offlineNote(`Saving ${m.done + m.failed} of ${m.total}…`); return; }
        if (!m.failed && m.list !== false) {
          store.set(OFFLINE_KEY, Date.now());
          store.set(OFFLINE_BATCH_KEY, [...want]);
        }
        end((n) => (m.failed ? `Saved ${m.done} of ${m.total}; ${m.failed} couldn’t be reached. Will try again.`
          : more ? (m.done ? `Saved ${m.done} puzzle${m.done > 1 ? "s" : ""} — ${n} ready offline`
            : `Nothing new to save${n ? " — " + readyText(n) : ""}`) : readyText(n)));
      };
      reg.active.postMessage({ type: "save", urls: files.map(puzzleUrl), drop, keep, list }, [ch.port2]);
    }).catch(() => end(() => "Couldn’t save just now. Try again."));
  }

  export function offlineInit() {
    if (!offlineOK()) return;
    const btn = $("btn-offline");
    if (btn) btn.onclick = (ev) => { ev.preventDefault(); saveOffline(false); };
    // Registered here as well as when notifications are ticked: the app must
    // be offline-capable for someone who never touches notifications.
    // at(), not a bare "sw.js": opening a puzzle rewrites the bar to
    // /puzzles/<id>/, and a reload there would ask for /puzzles/<id>/sw.js (404).
    navigator.serviceWorker.register(at("sw.js")).then(() => navigator.serviceWorker.ready).then((reg) => {
      // The worker cannot see requests made before it controlled the page, so
      // say what this page loaded.
      const urls = [];
      document.querySelectorAll("script[src],link[rel~=stylesheet],link[rel~=icon],link[rel~=apple-touch-icon],link[rel=manifest]")
        .forEach((el) => urls.push(el.src || el.href));
      // The puzzle list's head is fetched, not a tag above, and before the worker had the page: left
      // out, a first visit held no list, and offline the app would not start.
      urls.push(at("inflate.js"), at("icon-192.png"), at("puzzles/idx/head-live.json"));
      if (reg.active) reg.active.postMessage({ type: "precache", urls });
    }).catch(() => {});
    offlineRefresh();
    probeNet();
    const again = () => {
      probeNet();
      renderOfflineBox();
      if (!$("picker-panel").classList.contains("hidden")) renderPicker();
    };
    // Once the page is idle, so it never competes with the first paint.
    const idle = () => offlineAuto(false);
    const later = () => (window.requestIdleCallback ? requestIdleCallback(idle, { timeout: 10000 }) : setTimeout(idle, 3000));
    if (document.readyState === "complete") later();
    else window.addEventListener("load", later);
    window.addEventListener("online", () => { again(); offlineAuto(false); });
    document.addEventListener("visibilitychange", () => { if (!document.hidden) probeNet(); });
    window.addEventListener("offline", again);
  }
