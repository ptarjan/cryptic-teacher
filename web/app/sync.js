import { S } from "./state.js";
import { $ } from "./dom.js";
import { CODE_ALPHABET, INTERNAL_KEY, SYNC_ENDPOINT, SYNC_RESERVED } from "./count.js";
import { store } from "./store.js";
import { canonicalId } from "./ids.js";
import { flushState, restoreState } from "./progress.js";
import { at, keepView, refreshAll } from "./open.js";

  /* ---------- sync engine ----------
     No account and no password: the eight-character code IS the identity. A lost code loses nothing, because the
     save is still in localStorage on every machine used, and any of them can mint a new code.
     Sync only ever adds: the client merges the server's copy into its own and the server merges the client's, by the
     same rules (sync/merge.js). So a device with an old grid cannot overwrite newer work, and sync can run in the
     background without asking. */
  export const syncOn = () => !!(SYNC_ENDPOINT && store.get("ct:sync", null));

  export function newSyncCode() {
    const n = 8;
    const out = [];
    const buf = new Uint8Array(n);
    if (window.crypto && window.crypto.getRandomValues) window.crypto.getRandomValues(buf);
    else for (let i = 0; i < n; i++) buf[i] = Math.floor(Math.random() * 256);
    // The modulo bias does not matter here: 8 symbols of 30 is ~39 bits, and no endpoint lists codes.
    for (let i = 0; i < n; i++) out.push(CODE_ALPHABET[buf[i] % CODE_ALPHABET.length]);
    return out.join("");
  }

  // Everything this browser has saved, in the wire shape merge.js expects.
  function localEnvelope() {
    flushState();
    const puzzles = {};
    for (const k of store.keys()) {
      if (k.indexOf("ct:") !== 0) continue;
      const id = k.slice(3);
      if (SYNC_RESERVED[id]) continue;
      const v = store.get(k, null);
      if (v && typeof v === "object") puzzles[id] = v;
    }
    const env = { v: 1, puzzles };
    const last = store.get("ct:last", null);
    if (last) env.last = { id: String(last), updated: (puzzles[last] || {}).updated || 0 };
    return env;
  }

  // Returns true if the puzzle on screen changed, so the caller knows to redraw.
  //
  // What comes back is MERGED IN, never written over the top: a reply knows nothing of a letter typed while its
  // request was in flight, so writing it in would delete that letter in front of the solver. The merge is
  // commutative and idempotent, so the order things happened in does not matter.
  function applyEnvelope(env, changedIds) {
    if (!env || !env.puzzles) return false;
    // An unwritten save is not in the store, so the merge would not see it.
    flushState();
    const openId = S.P ? String(S.P.id) : null;
    let openChanged = false;
    Object.keys(env.puzzles).forEach((raw) => {
      // A page that has not reloaded may still upload an old id: map it rather than write back a key to migrate.
      const id = canonicalId(raw);
      // Some old uploads hold settings such as offline-batch as if they were saves.
      if (SYNC_RESERVED[id]) return;
      const mine = store.get("ct:" + id, null);
      const merged = CTMerge.mergePuzzle(mine, env.puzzles[raw]);
      const before = JSON.stringify(mine);
      const after = JSON.stringify(merged);
      if (before === after) return;
      store.set("ct:" + id, merged);
      if (changedIds) changedIds.push(id);
      if (id === openId) openChanged = true;
    });
    if (env.last && env.last.id && !store.get("ct:last", null))
      store.set("ct:last", canonicalId(env.last.id));
    return openChanged;
  }

  function syncFetch(method, body) {
    const code = store.get("ct:sync", null);
    if (!SYNC_ENDPOINT || !code) return Promise.reject(new Error("sync off"));
    return fetch(SYNC_ENDPOINT.replace(/\/$/, "") + "/s/" + encodeURIComponent(code), {
      method,
      headers: body ? { "content-type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    }).then((r) => {
      // The Worker marks the site owner's own code; this browser then stays out of the counts until a sync says
      // otherwise (sync/saves.js).
      if (r.status < 500) {
        // With no storage the browser is counted.
        if (r.headers.get("x-ct-internal") === "1") store.set(INTERNAL_KEY, 1);
        else store.del(INTERNAL_KEY);
      }
      if (r.status === 404 && method === "GET") return null; // code not used yet
      if (!r.ok) throw new Error("sync " + r.status);
      return r.json();
    });
  }

  // ---- sync scheduler (tests/test_sync_retry.js) ----
  /* A push only reads what localStorage already holds, so one that fails loses nothing. But it must not wait for the
     solver to type again, because a finished puzzle never does: a failure schedules its own retry, backing off from
     30 seconds to 15 minutes, and coming back online retries at once. The retry is a pull, which pushes only if the
     server lacks something, so when the failed push did land it costs a read and not a write.
     Pushes from typing are at most one a minute: each that changes anything is a KV write, and the free tier allows
     1,000 a day across every solver. Hiding the tab pushes whatever is waiting straight away. */
  const SYNC_QUIET_MS = 2000, SYNC_MIN_GAP_MS = 60 * 1000;
  const SYNC_RETRY_MS = 30 * 1000, SYNC_RETRY_MAX_MS = 15 * 60 * 1000;
  let syncTimer = null, syncBusy = false, syncAgain = false, syncInFlight = null;
  export let syncLastPush = 0, syncFails = 0, syncRetryTimer = null;
  export function syncPushSoon() {
    if (!syncOn()) return;
    clearTimeout(syncTimer);
    const wait = Math.max(SYNC_QUIET_MS, syncLastPush + SYNC_MIN_GAP_MS - Date.now());
    syncTimer = setTimeout(() => { syncTimer = null; syncPush(); }, wait);
  }
  // A push waiting on its timer goes now. Returns a promise for the push in flight (or none), so a caller about to
  // lose the page can wait for it.
  function syncFlush() {
    if (syncTimer !== null) {
      clearTimeout(syncTimer);
      syncTimer = null;
      syncPush();
    }
    return syncInFlight || Promise.resolve();
  }
  // The page is going away (hidden, closed or reloading): waiting writes go now, to the local store first and then
  // the server, and the view is kept for the page that comes back (keepView). Resolves when the push settles or
  // after `ms`, whichever is first.
  export function pageLeaving(ms) {
    let done;
    try { flushState(); done = syncFlush(); keepView(); } catch (e) { done = done || Promise.resolve(); }
    return Promise.race([done, new Promise((r) => setTimeout(r, ms || 3000))]);
  }
  function syncFailed(retry) {
    syncFails++;
    // Known offline: no timer and no alarm. The "online" listener below syncs when the connection is back
    // (syncFails is what arms it).
    if (typeof navigator !== "undefined" && navigator.onLine === false) {
      clearTimeout(syncRetryTimer);
      syncRetryTimer = null;
      syncNote("Offline — your progress is saved here and will sync when you’re back online");
      return;
    }
    syncNote("Can’t reach the sync server — will try again");
    clearTimeout(syncRetryTimer);
    const wait = Math.min(SYNC_RETRY_MAX_MS, SYNC_RETRY_MS * Math.pow(2, syncFails - 1));
    syncRetryTimer = setTimeout(() => { syncRetryTimer = null; (retry || syncPull)(); }, wait);
  }
  function syncOk() {
    syncFails = 0;
    clearTimeout(syncRetryTimer);
    syncRetryTimer = null;
    syncNote("Synced");
  }
  export function syncPush() {
    if (!syncOn()) return Promise.resolve();
    if (syncBusy) { syncAgain = true; return Promise.resolve(); }
    syncBusy = true;
    syncLastPush = Date.now();
    return (syncInFlight = syncFetch("PUT", localEnvelope())
      .then((merged) => {
        // The response is the merge of both sides, so a push is also a pull.
        if (applyEnvelope(merged)) { restoreState(); refreshAll(); }
        syncOk();
      })
      .catch(() => syncFailed())
      .then(() => {
        syncBusy = false;
        syncInFlight = null;
        if (syncAgain) { syncAgain = false; syncPushSoon(); }
      }));
  }
  /* `missing` is what to do when the code has nothing stored under it. Only the join below passes one: there a 404
     means the code was typed wrong, and pushing would upload these grids to a code nobody holds. Any other caller
     owns its code, and a 404 means it is the first machine on it. */
  export function syncPull(missing) {
    if (!syncOn()) return Promise.resolve();
    return syncFetch("GET", null)
      .then((remote) => {
        if (!remote) return missing ? missing() : syncPush();
        const merged = CTMerge.mergeSaves(localEnvelope(), remote);
        if (applyEnvelope(merged)) { restoreState(); refreshAll(); }
        // Push back whatever the server did not have.
        if (JSON.stringify(merged) !== JSON.stringify(remote)) return syncPush();
        syncOk();
      })
      // `missing` goes with the retry: without it a 404 there would seed a mistyped code with this device's grids.
      .catch(() => syncFailed(() => syncPull(missing)));
  }
  if (typeof window !== "undefined" && window.addEventListener)
    window.addEventListener("online", () => { if (syncFails && syncOn()) syncPull(); });
  // ---- end sync scheduler ----

  // One line of state under the code, never a modal or a toast: syncing must not interrupt a solver.
  export function syncNote(msg) {
    const el = $("sync-status");
    if (el) el.textContent = msg;
  }

  // The clipboard needs a secure context and a user gesture, so this must run inside the click. Where the browser
  // withholds it, the status line says to press and hold the code, which selects whole (user-select: all).
  export function copySyncCode() {
    const code = store.get("ct:sync", null);
    if (!code) return;
    const clip = typeof navigator !== "undefined" && navigator.clipboard;
    if (!clip) { syncNote("Press and hold the code to copy it."); return; }
    clip.writeText(code).then(
      () => syncNote("Code copied — paste it on the other device, or somewhere safe as a backup."),
      () => syncNote("Press and hold the code to copy it.")
    );
  }

  /* The QR is a link back to this page carrying the code, so another device's camera lands on the join panel with it
     filled in. It is drawn here and not by an image service, because the code IS the account. Black on white
     whatever the theme: a scanner needs the quiet zone, and may not read an inverted code. */
  const SYNC_QUIET = 4;    // modules of margin, as the standard requires
  const SYNC_QR_CSS_PX = 176;

  const syncJoinURL = (code) => at("?sync=" + encodeURIComponent(code));

  function drawSyncQr(code) {
    const canvas = $("sync-qr");
    if (!canvas || !canvas.getContext) return;
    let rows = null;
    try { rows = code && window.CTQR ? window.CTQR.encode(syncJoinURL(code)) : null; }
    catch (e) { rows = null; }
    // With nothing to encode, or no qr.js, the code itself is still on screen.
    canvas.hidden = !rows;
    if (!rows) return;
    const span = rows.length + 2 * SYNC_QUIET;
    const dpr = window.devicePixelRatio || 1;
    // Whole device pixels per module, or the edges blur.
    const px = Math.max(2, Math.round((SYNC_QR_CSS_PX / span) * dpr));
    canvas.width = canvas.height = span * px;
    canvas.style.width = canvas.style.height = (span * px) / dpr + "px";
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.fillStyle = "#000";
    for (let r = 0; r < rows.length; r++) {
      for (let c = 0; c < rows.length; c++) {
        if (rows[r][c]) ctx.fillRect((c + SYNC_QUIET) * px, (r + SYNC_QUIET) * px, px, px);
      }
    }
  }

  /* ---------- taking a code by camera ----------
     The scan has to happen in this page: on iOS the camera app opens the link in Safari, whose storage is separate
     from the copy of this site on the Home Screen, so the code would land in the wrong one.
     Safari has no BarcodeDetector, so vendor/jsQR-1.4.0.js is fetched on the first press of the button and never
     otherwise (vendor/README.md). */
  let scanStop = null;

  // Resolves to decode(canvas) -> Promise of the text in the square, or null.
  function loadDecoder() {
    if (window.BarcodeDetector) {
      const det = new window.BarcodeDetector({ formats: ["qr_code"] });
      return Promise.resolve((canvas) => det.detect(canvas).then(
        (hits) => (hits && hits[0] && hits[0].rawValue) || null, () => null));
    }
    const reader = () => (canvas) => {
      const px = canvas.getContext("2d").getImageData(0, 0, canvas.width, canvas.height);
      // dontInvert: a screen shows the code dark on light, and trying the negative doubles the work of every frame.
      const hit = window.jsQR(px.data, px.width, px.height, { inversionAttempts: "dontInvert" });
      return Promise.resolve((hit && hit.data) || null);
    };
    if (window.jsQR) return Promise.resolve(reader());
    return new Promise((ok, fail) => {
      const s = document.createElement("script");
      s.src = at("vendor/jsQR-1.4.0.js");
      s.onload = () => (window.jsQR ? ok(reader()) : fail(new Error("no decoder")));
      s.onerror = () => fail(new Error("no decoder"));
      document.head.appendChild(s);
    });
  }

  /* The camera goes off as soon as the scan ends: a hit, the button, or the panel closing. */
  export function stopScan(note) {
    if (scanStop) scanStop();
    scanStop = null;
    $("sync-scan-box").classList.add("hidden");
    if (note) syncNote(note);
  }

  export function startScan() {
    const media = navigator.mediaDevices;
    if (!media || !media.getUserMedia) {
      syncNote("This browser can’t use the camera here — type the code instead.");
      return;
    }
    const video = $("sync-scan-video");
    const canvas = document.createElement("canvas");
    let live = true;
    $("sync-scan-box").classList.remove("hidden");
    syncNote("Starting the camera…");
    Promise.all([loadDecoder(), media.getUserMedia({ video: { facingMode: "environment" } })])
      .then((both) => {
        const decode = both[0], stream = both[1];
        // Permission can be granted after the scan was stopped, and the stream that then arrives must be stopped too.
        if (!live) { stream.getTracks().forEach((tr) => tr.stop()); return; }
        scanStop = () => {
          live = false;
          stream.getTracks().forEach((tr) => tr.stop());
          video.srcObject = null;
        };
        video.srcObject = stream;
        if (video.play) video.play();
        syncNote("Point the camera at the QR code on your other device.");
        // Eight frames a second: decoding is the expensive part.
        const tick = () => {
          if (!live) return;
          const again = () => setTimeout(tick, 125);
          if (!video.videoWidth) { again(); return; }
          canvas.width = video.videoWidth;
          canvas.height = video.videoHeight;
          canvas.getContext("2d").drawImage(video, 0, 0, canvas.width, canvas.height);
          decode(canvas).then((text) => {
            const code = codeFromScan(text);
            if (!code) { again(); return; }
            stopScan();
            $("sync-join-code").value = code;
            joinCode(code);
          }, again);
        };
        tick();
      })
      .catch((err) => stopScan(err && err.name === "NotAllowedError"
        ? "Camera access was blocked — type the code instead."
        : "The camera wouldn’t start — type the code instead."));
  }

  /* Takes a join URL or a bare code. Anything that is not eight code characters is some other QR and is ignored, so
     the scanner goes on looking. */
  function codeFromScan(text) {
    if (!text) return null;
    const up = String(text).toUpperCase();
    const m = up.match(/[?&]SYNC=([A-Z0-9]+)/);
    const raw = (m ? m[1] : up).replace(/[^A-Z0-9]/g, "");
    if (raw.length !== 8) return null;
    return raw.split("").every((ch) => CODE_ALPHABET.indexOf(ch) >= 0) ? raw : null;
  }

  export function joinCode(text) {
    const raw = String(text || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (raw.length !== 8) { syncNote("A sync code is 8 characters long."); return; }
    // CODE_ALPHABET has no 0, O, 1, I, L or U, so a code containing one was misread; name the character.
    const stray = raw.split("").filter((ch) => CODE_ALPHABET.indexOf(ch) < 0);
    if (stray.length) {
      syncNote("Sync codes never contain " + stray.join(", ") + " — check the code on the other device again.");
      return;
    }
    const had = store.get("ct:sync", null);
    store.set("ct:sync", raw);
    renderSyncPanel();
    syncNote("Fetching…");
    // Pull, not push: the other machine has the progress, and the merge can only add to what is here.
    syncPull(() => {
      // Nothing under that code: put back whatever this device was on before.
      if (had) store.set("ct:sync", had); else store.del("ct:sync");
      renderSyncPanel();
      syncNote("No progress is saved under " + raw + ". Nothing on this device has changed — "
               + "check the code on the other device, or make a new code here.");
    });
  }

  // ---- progress file ----
  /* Download my progress / Restore from a file, for someone who has lost the code or whose browser cleared its data.
     The file is the sync envelope (localEnvelope) wrapped with the code and a date. Restoring runs it through
     applyEnvelope, the merge a sync pull uses, so an old backup cannot wipe newer work.
     The file is untrusted. It is checked completely before anything is stored, and one bad entry rejects the whole
     file. Its text only ever reaches the page through textContent (syncNote). */
  const PROGRESS_APP = "cryptic-teacher-progress";
  const PROGRESS_MAX_BYTES = 25 * 1024 * 1024;
  const PROGRESS_ID = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$/;
  const PROGRESS_BAD = "That doesn’t look like a progress file from this site, so nothing was changed.";

  function progressFileName() {
    const d = new Date();
    const two = (n) => (n < 10 ? "0" : "") + n;
    return "cryptic-teacher-progress-" + d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate()) + ".json";
  }

  export function downloadProgress() {
    const env = localEnvelope();
    const count = Object.keys(env.puzzles).length;
    if (!count) { syncNote("There is no progress in this browser to save yet."); return; }
    const file = { app: PROGRESS_APP, v: 1, saved: new Date().toISOString(), sync: store.get("ct:sync", null) || null, progress: env };
    const url = URL.createObjectURL(new Blob([JSON.stringify(file)], { type: "application/json" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = progressFileName();
    a.hidden = true;
    document.body.appendChild(a);
    a.click();
    // Revoked late: iOS Safari reads the blob after the click returns.
    setTimeout(() => { URL.revokeObjectURL(url); a.remove(); }, 4000);
    syncNote("Saved " + count + " puzzle" + (count === 1 ? "" : "s") + " to " + a.download + ". Keep it somewhere safe.");
  }

  // Text in, { env, code } out, or null for anything that is not a whole, well-formed progress file.
  function parseProgressFile(text) {
    let f;
    try { f = JSON.parse(text); } catch (e) { return null; }
    const isObj = (v) => !!v && typeof v === "object" && !Array.isArray(v);
    const isNum = (v) => typeof v === "number" && isFinite(v);
    if (!isObj(f) || f.app !== PROGRESS_APP || f.v !== 1 || !isObj(f.progress) || !isObj(f.progress.puzzles)) return null;
    let code = null;
    if (f.sync !== null && f.sync !== undefined) {
      code = typeof f.sync === "string" ? f.sync : "";
      if (code.length !== 8 || !code.split("").every((ch) => CODE_ALPHABET.indexOf(ch) >= 0)) return null;
    }
    const puzzles = {};
    const ids = Object.keys(f.progress.puzzles);
    for (const raw of ids) {
      const v = f.progress.puzzles[raw];
      if (SYNC_RESERVED[raw]) continue; // a setting, not a save: never restored
      if (!PROGRESS_ID.test(raw) || !isObj(v)) return null;
      if (v.letters !== undefined && !isObj(v.letters)) return null;
      if (v.letterAt !== undefined && !isObj(v.letterAt)) return null;
      if (v.updated !== undefined && !isNum(v.updated)) return null;
      puzzles[raw] = v;
    }
    if (!Object.keys(puzzles).length) return null;
    const env = { v: 1, puzzles };
    const last = f.progress.last;
    if (isObj(last) && typeof last.id === "string" && PROGRESS_ID.test(last.id) && !SYNC_RESERVED[last.id])
      env.last = { id: last.id, updated: isNum(last.updated) ? last.updated : 0 };
    return { env, code };
  }

  function restoreProgress(text) {
    const got = parseProgressFile(text);
    if (!got) { syncNote(PROGRESS_BAD); return; }
    const changed = [];
    if (applyEnvelope(got.env, changed)) { restoreState(); refreshAll(); }
    const total = Object.keys(got.env.puzzles).length;
    const plural = (n) => n + " puzzle" + (n === 1 ? "" : "s");
    let msg = changed.length
      ? "Restored " + plural(changed.length) + " from the file."
      : "Nothing new in that file: this browser already has all " + plural(total) + " in it.";
    // A browser with no code of its own takes the file's; one that has a code keeps it.
    if (got.code && !store.get("ct:sync", null)) {
      store.set("ct:sync", got.code);
      renderSyncPanel();
      syncNote(msg + " Syncing is back on with the code " + got.code + ".");
      syncPull().then(() => syncNote(msg + " Syncing is back on with the code " + got.code +
        (syncFails ? ", and will catch up when you are online." : ".")));
      return;
    }
    syncNote(msg);
  }

  export function readProgressFile(file) {
    if (!file) return;
    if (file.size > PROGRESS_MAX_BYTES) { syncNote(PROGRESS_BAD); return; }
    const rd = new FileReader();
    rd.onload = () => restoreProgress(String(rd.result || ""));
    rd.onerror = () => syncNote("That file couldn’t be read, so nothing was changed.");
    rd.readAsText(file);
  }
  // ---- end progress file ----

  export function renderSyncPanel() {
    const code = store.get("ct:sync", null);
    $("sync-code").textContent = code || "—";
    drawSyncQr(code);
    $("sync-on").classList.toggle("hidden", !code);
    $("sync-off").classList.toggle("hidden", !!code);
    /* The code box leads while sync is off: someone arriving with a code would otherwise press "Turn on sync" and
       mint a second one. Once this device has a code, the box goes back under the QR. */
    $("sync-panel").insertBefore($("sync-join-row"), code ? $("sync-file-row") : $("sync-off"));
    // Offered in both states, so the wording says what it does to a device that already has a code.
    $("sync-join-label").textContent = code
      ? "Want this device on another device’s code instead? Enter it here. It replaces this code, and the progress on both is combined."
      : "Already have a code, from another device or saved earlier? Enter it here to get your progress back.";
    syncNote(code ? "" : "Not syncing — progress is saved on this device only.");
  }
