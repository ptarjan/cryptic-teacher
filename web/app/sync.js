import { S } from "./state.js";
import { $ } from "./dom.js";
import { beacon, CODE_ALPHABET, INTERNAL_KEY, SYNC_ENDPOINT, SYNC_RESERVED } from "./count.js";
import { store } from "./store.js";
import { canonicalId } from "./ids.js";
import { flushState, restoreState } from "./progress.js";
import { showPanel } from "./picker.js";
import { at, keepView, refreshAll, setAddress } from "./open.js";

  /* ---------- sync engine ----------
     No account, no password: the eight-character code IS the identity. There is
     nothing here worth protecting with a login — it is which squares of a
     newspaper crossword you have filled in — and a password would only add a
     thing to forget, a reset flow to maintain, and an email address
     to store. Lose the code and nothing is lost either: the save still sits in
     localStorage on every machine you have used, so you mint a fresh code from
     one of them.

     Direction of travel is always "add": the client merges the server's copy
     into its own and the server merges the client's into its own, using the
     same rules, so an iPad that has been shut in a drawer for a week cannot
     push a stale grid over the laptop's afternoon. That is the property that
     makes this safe to run automatically in the background instead of behind a
     "sync now?" prompt nobody would press. */
  export const syncOn = () => !!(SYNC_ENDPOINT && store.get("ct:sync", null));

  function newSyncCode() {
    const n = 8;
    const out = [];
    const buf = new Uint8Array(n);
    if (window.crypto && window.crypto.getRandomValues) window.crypto.getRandomValues(buf);
    else for (let i = 0; i < n; i++) buf[i] = Math.floor(Math.random() * 256);
    // Rejection-free bias is irrelevant at 30 symbols and this stake; 8 symbols
    // is ~39 bits, and there is no endpoint that lets anyone enumerate them.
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

  // Returns true if anything about the puzzle currently on screen changed, so
  // the caller knows whether it has to redraw under the solver's hands.
  //
  // WHAT COMES BACK IS MERGED IN, NEVER WRITTEN OVER THE TOP. A reply is a
  // statement about the moment its request left — it cannot know about the
  // letter typed, or the rung opened, while it was in flight, and a request is
  // in flight for as long as a round trip takes. Writing it in as the truth
  // therefore deletes whatever the solver did during that second, in front of
  // them: full walkthrough could appear and then disappear. Merging is not
  // a precaution here, it is the only correct
  // reading of the reply, and merge.js is commutative and idempotent precisely
  // so that this side can do it without knowing what order anything happened in.
  function applyEnvelope(env, changedIds) {
    if (!env || !env.puzzles) return false;
    // Same rule one step earlier: an unwritten save is not in the store, so the
    // merge would not see it either.
    flushState();
    const openId = S.P ? String(S.P.id) : null;
    let openChanged = false;
    Object.keys(env.puzzles).forEach((raw) => {
      // A phone that has not reloaded is still uploading ct:30089. Map it on the
      // way in rather than writing back a key we would only migrate again.
      const id = canonicalId(raw);
      // Older pages uploaded settings such as offline-batch as if they were saves.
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
      // The Worker marks the site owner's own code, and this browser then
      // stays out of the counts until a sync says otherwise (sync/worker.js).
      if (r.status < 500) {
        // No storage: counted, which is the safe way to be wrong.
        if (r.headers.get("x-ct-internal") === "1") store.set(INTERNAL_KEY, 1);
        else store.del(INTERNAL_KEY);
      }
      if (r.status === 404 && method === "GET") return null; // code not used yet
      if (!r.ok) throw new Error("sync " + r.status);
      return r.json();
    });
  }

  // ---- sync scheduler (tests/test_sync_retry.js runs this block as is) ----
  /* Every save is in localStorage before any of this runs, and a push only
     ever reads from there, so a push that fails loses nothing: the letters
     are still on this device and go up with the next push. What a failure
     must not do is leave them there until the solver happens to type again —
     a finished puzzle never types again. So a failure schedules a retry of
     its own, backing off from 30 seconds to 15 minutes, and coming back
     online retries at once. The retry is a pull, which pushes only when the
     server turns out to lack something, so a retry after a push that did
     land in the end costs a read rather than a write.

     Pushes are at most one a minute. Each one that changes anything is a KV
     write, the free tier allows 1,000 a day across every solver, and with
     only "two seconds of quiet" a cryptic solved at thinking pace was a
     write per answer. A minute is still well inside "I picked up the iPad",
     and a tab being hidden pushes whatever is waiting straight away. */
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
  // A push waiting on its timer goes now: the tab is being put down.
  // Returns a promise for the push in flight (or none), so a caller about to
  // lose the page can wait for it rather than poll the busy flag.
  function syncFlush() {
    if (syncTimer !== null) {
      clearTimeout(syncTimer);
      syncTimer = null;
      syncPush();
    }
    return syncInFlight || Promise.resolve();
  }
  // The page is going away (tab hidden, closed, or reloading): every write
  // still waiting on a debounce timer goes now, local store first and then the
  // server, and the view on screen is kept for the page that comes back
  // (keepView). Resolves when the push settles, or after `ms` — whichever is first.
  export function pageLeaving(ms) {
    let done;
    try { flushState(); done = syncFlush(); keepView(); } catch (e) { done = done || Promise.resolve(); }
    return Promise.race([done, new Promise((r) => setTimeout(r, ms || 3000))]);
  }
  function syncFailed(retry) {
    syncFails++;
    // Known offline (a flight): nothing to retry against, and no alarm. The
    // letters are in localStorage, and the "online" listener below pulls and
    // pushes the moment the connection is back (syncFails is what arms it).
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
  function syncPush() {
    if (!syncOn()) return Promise.resolve();
    if (syncBusy) { syncAgain = true; return Promise.resolve(); }
    syncBusy = true;
    syncLastPush = Date.now();
    return (syncInFlight = syncFetch("PUT", localEnvelope())
      .then((merged) => {
        // The response is the merged truth, including anything another machine
        // pushed while this one was typing — so a push is also a pull.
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
  /* `missing` is what to do when the code has nothing stored under it, and only
     the join below passes one: there, a 404 means the code was typed wrong, and
     seeding it would upload these grids to a code nobody holds and say "Synced".
     Every other caller already owns its code, where a 404 is simply the first
     machine on it and pushing is right. */
  export function syncPull(missing) {
    if (!syncOn()) return Promise.resolve();
    return syncFetch("GET", null)
      .then((remote) => {
        if (!remote) return missing ? missing() : syncPush(); // first machine on this code
        const merged = CTMerge.mergeSaves(localEnvelope(), remote);
        if (applyEnvelope(merged)) { restoreState(); refreshAll(); }
        // Push back whatever the server did not have. Cheap, and it means the
        // machine you just opened is not the only one holding your morning.
        if (JSON.stringify(merged) !== JSON.stringify(remote)) return syncPush();
        syncOk();
      })
      // The join's own `missing` goes with the retry: without it a 404 on the
      // retry would seed a mistyped code with this device's grids.
      .catch(() => syncFailed(() => syncPull(missing)));
  }
  if (typeof window !== "undefined" && window.addEventListener)
    window.addEventListener("online", () => { if (syncFails && syncOn()) syncPull(); });
  // ---- end sync scheduler ----

  // One line of state, under the code, and never a modal or a toast: syncing is
  // background work, and interrupting someone mid-clue to tell them it went
  // fine is worse than saying nothing.
  function syncNote(msg) {
    const el = $("sync-status");
    if (el) el.textContent = msg;
  }

  // Showing the code is not the job; moving it to the other device is. Eight
  // characters is exactly the length that gets mistyped, so the clipboard is
  // the happy path — it needs a secure context and a user gesture, and running
  // inside the click gives us both. Where the browser withholds it the code is
  // still one tap from selected (user-select: all), and the status line says so
  // rather than leaving a button that looks broken.
  function copySyncCode() {
    const code = store.get("ct:sync", null);
    if (!code) return;
    const clip = typeof navigator !== "undefined" && navigator.clipboard;
    if (!clip) { syncNote("Press and hold the code to copy it."); return; }
    clip.writeText(code).then(
      () => syncNote("Code copied — paste it on the other device, or somewhere safe as a backup."),
      () => syncNote("Press and hold the code to copy it.")
    );
  }

  /* The QR is the same handover as the code, with the typing taken out: it
     encodes a link back to this page carrying the code, so the other device's
     camera - which is on its lock screen already - lands on the join panel with
     the code filled in. Drawn here rather than fetched from an image service
     for the same reason there is no login: the code IS the account, and that
     service would be handed every grid on it.

     Black on white whatever the theme. A scanner locks onto the quiet zone, and
     a code inverted into a dark panel is one a camera will sit and stare at. */
  const SYNC_QUIET = 4;    // modules of margin, as the standard requires
  const SYNC_QR_CSS_PX = 176;

  const syncJoinURL = (code) => at("?sync=" + encodeURIComponent(code));

  function drawSyncQr(code) {
    const canvas = $("sync-qr");
    if (!canvas || !canvas.getContext) return;
    let rows = null;
    try { rows = code && window.CTQR ? window.CTQR.encode(syncJoinURL(code)) : null; }
    catch (e) { rows = null; }
    // Nothing to encode, or qr.js never loaded: the code itself is still on
    // screen, so the panel loses a shortcut rather than the feature.
    canvas.hidden = !rows;
    if (!rows) return;
    const span = rows.length + 2 * SYNC_QUIET;
    const dpr = window.devicePixelRatio || 1;
    // Whole device pixels per module, or the modules land on half pixels and
    // the edges blur into each other.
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
     The square is a link, so the phone's own camera app can read it — and on iOS
     it opens that link in Safari, which is a different storage jar from the copy
     of this site sitting on the home screen. The code lands in an app the solver
     was not using and the one they were still shows nothing. So the scan has to
     happen in here.

     BarcodeDetector does it in Chrome and costs nothing. Safari has none, so
     vendor/jsQR-1.4.0.js is fetched on the first press of the button and never
     otherwise — see vendor/README.md for why that is a quarter of a megabyte. */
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
      // dontInvert: the thing being read is a screen, always dark on light, and
      // trying the negative as well doubles the work of every frame.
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

  /* A camera is a light on someone's phone: it goes off the moment this stops
     being the thing they are doing — a hit, the button, the panel closing. */
  export function stopScan(note) {
    if (scanStop) scanStop();
    scanStop = null;
    $("sync-scan-box").classList.add("hidden");
    if (note) syncNote(note);
  }

  function startScan() {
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
        // Permission can be granted after the panel was closed again, and a
        // stream that arrives then has to be put straight back.
        if (!live) { stream.getTracks().forEach((tr) => tr.stop()); return; }
        scanStop = () => {
          live = false;
          stream.getTracks().forEach((tr) => tr.stop());
          video.srcObject = null;
        };
        video.srcObject = stream;
        if (video.play) video.play();
        syncNote("Point the camera at the QR code on your other device.");
        // A frame every eighth of a second, not every frame: decoding is the
        // expensive part and a code held up to a camera is held there.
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

  /* What the square holds is a join URL, but a code photographed off a screen or
     printed on its own is worth taking too. Anything that does not come out as
     eight code characters is somebody's wifi QR and is ignored rather than
     joined: a scanner that pastes rubbish into the box is worse than one that
     goes on looking. */
  function codeFromScan(text) {
    if (!text) return null;
    const up = String(text).toUpperCase();
    const m = up.match(/[?&]SYNC=([A-Z0-9]+)/);
    const raw = (m ? m[1] : up).replace(/[^A-Z0-9]/g, "");
    if (raw.length !== 8) return null;
    return raw.split("").every((ch) => CODE_ALPHABET.indexOf(ch) >= 0) ? raw : null;
  }

  function joinCode(text) {
    const raw = String(text || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (raw.length !== 8) { syncNote("A sync code is 8 characters long."); return; }
    // CODE_ALPHABET has no 0, O, 1, I, L or U, so a code containing one was
    // misread rather than mistyped, and the character names itself.
    const stray = raw.split("").filter((ch) => CODE_ALPHABET.indexOf(ch) < 0);
    if (stray.length) {
      syncNote("Sync codes never contain " + stray.join(", ") + " — check the code on the other device again.");
      return;
    }
    const had = store.get("ct:sync", null);
    store.set("ct:sync", raw);
    renderSyncPanel();
    syncNote("Fetching…");
    // Pull, not push: the machine you are joining *from* is the one that knows
    // things, and the merge means joining can only ever add to what is here.
    syncPull(() => {
      // Nothing under that code. Put back whatever this device was doing before,
      // so a typo costs a sentence rather than the code it was on.
      if (had) store.set("ct:sync", had); else store.del("ct:sync");
      renderSyncPanel();
      syncNote("No progress is saved under " + raw + ". Nothing on this device has changed — "
               + "check the code on the other device, or make a new code here.");
    });
  }

  // ---- progress file ----
  /* Download my progress / Restore from a file: the same handover as the code,
     for someone who has lost the code or whose browser has cleared its data. It
     is the sync envelope (localEnvelope) wrapped with the code and a date, and
     restoring runs it through applyEnvelope, which is the merge a sync pull
     uses, so a file is only ever ADDED to what is here and an old backup cannot
     wipe newer work. Nothing leaves the page: no fetch, no upload.

     The file is untrusted. It is checked completely before anything is stored,
     and one bad entry rejects the whole file and changes nothing. Its text only
     ever reaches the page through textContent (syncNote). */
  const PROGRESS_APP = "cryptic-teacher-progress";
  const PROGRESS_MAX_BYTES = 25 * 1024 * 1024;
  const PROGRESS_ID = /^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$/;
  const PROGRESS_BAD = "That doesn’t look like a progress file from this site, so nothing was changed.";

  function progressFileName() {
    const d = new Date();
    const two = (n) => (n < 10 ? "0" : "") + n;
    return "cryptic-teacher-progress-" + d.getFullYear() + "-" + two(d.getMonth() + 1) + "-" + two(d.getDate()) + ".json";
  }

  function downloadProgress() {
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

  // Text in, { env, code } out, or null for anything that is not a whole,
  // well-formed progress file.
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
    // A browser with no code of its own takes the file's, so the progress is
    // backed up online again; one that has a code keeps it.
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

  function readProgressFile(file) {
    if (!file) return;
    if (file.size > PROGRESS_MAX_BYTES) { syncNote(PROGRESS_BAD); return; }
    const rd = new FileReader();
    rd.onload = () => restoreProgress(String(rd.result || ""));
    rd.onerror = () => syncNote("That file couldn’t be read, so nothing was changed.");
    rd.readAsText(file);
  }
  // ---- end progress file ----

  function renderSyncPanel() {
    const code = store.get("ct:sync", null);
    $("sync-code").textContent = code || "—";
    drawSyncQr(code);
    $("sync-on").classList.toggle("hidden", !code);
    $("sync-off").classList.toggle("hidden", !!code);
    /* A device with no code shows exactly one button, and someone arriving with
       a code in their hand presses it — "Turn on sync" reads as the way to turn
       on sync, and mints a second code instead. So the code box leads while sync
       is off, and goes back under the QR once this device has a code of its own,
       where it is the afterthought again. */
    $("sync-panel").insertBefore($("sync-join-row"), code ? $("sync-file-row") : $("sync-off"));
    // Taking a code is offered in both states, so the wording has to say what
    // pressing it does to a device that already has one.
    $("sync-join-label").textContent = code
      ? "Want this device on another device’s code instead? Enter it here. It replaces this code, and the progress on both is combined."
      : "Already have a code, from another device or saved earlier? Enter it here to get your progress back.";
    syncNote(code ? "" : "Not syncing — progress is saved on this device only.");
  }

  // The header's button and panel, wired once at boot (boot.js).
  export function bindSync() {
    // The button is only offered if there is somewhere to sync to. A control
    // that explains it cannot work is worse than no control.
    if (!SYNC_ENDPOINT) $("btn-sync").classList.add("hidden");
    $("btn-sync").onclick = () => {
      if (showPanel("sync-panel")) { renderSyncPanel(); if (syncOn()) syncPull(); beacon("sync"); }
    };
    $("btn-sync-close").onclick = () => showPanel("sync-panel", false);
    openScannedCode();
  }

  function openScannedCode() {
    /* Arriving from a scan. The code is filled in and the panel opened, but
       joining is still a press: a link is a thing anyone can send you, and a
       silent join would pour a stranger's crosswords into these ones. The
       parameter is dropped from the address bar either way, so a bookmark or a
       shared link is of the site and not of somebody's grids. */
    const params = new URLSearchParams(location.search);
    const scanned = (params.get("sync") || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
    if (scanned.length === 8) {
      params.delete("sync");
      const rest = params.toString();
      setAddress(location.pathname + (rest ? "?" + rest : ""));
      showPanel("sync-panel", true);
      const already = store.get("ct:sync", null) === scanned;
      if (!already) $("sync-join-code").value = scanned;
      renderSyncPanel();
      syncNote(already ? "Already syncing with this code."
                       : "Code scanned — press “Use this code” to sync with it.");
    }
  }

  // The panel's own buttons.
  export function bindSyncPanel() {
    $("sync-start").onclick = () => {
      store.set("ct:sync", newSyncCode());
      renderSyncPanel();
      syncNote("Uploading…");
      syncPush();
    };
    $("sync-copy").onclick = copySyncCode;
    $("sync-download").onclick = downloadProgress;
    $("sync-restore").onclick = () => $("sync-file").click();
    $("sync-file").onchange = (ev) => {
      readProgressFile(ev.target.files && ev.target.files[0]);
      ev.target.value = ""; // so choosing the same file again still fires
    };
    $("sync-join").onclick = () => joinCode($("sync-join-code").value);
    // A browser with no camera to offer is not shown a button that asks for one.
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia)
      $("sync-scan").classList.add("hidden");
    $("sync-scan").onclick = startScan;
    $("sync-scan-stop").onclick = () => stopScan("");
    $("sync-stop").onclick = () => {
      // Local progress is deliberately left alone. Stopping sync means "don't
      // send my crosswords anywhere any more", not "throw away my crosswords".
      store.del("ct:sync");
      renderSyncPanel();
    };
  }
