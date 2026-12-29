// The sync server's address, and the counts sent to it.
import { S } from "./state.js";
import { store } from "./store.js";

  // The Worker in sync/. Blank it and sync goes inert and the Sync button hides itself.
  export const SYNC_ENDPOINT = "https://cryptic-teacher-sync.curly-unit-b9e0.workers.dev";
  // Reserved names after "ct:", so scanning for saves cannot pick up settings; the other "ct:" keys are puzzle ids.
  export const SYNC_RESERVED = { last: 1, sync: 1, seen: 1, nux: 1, from: 1, notify: 1, "notify-after": 1, votes: 1, paper: 1, picker: 1, view: 1, "offline-at": 1, "offline-batch": 1 };
  export const CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"; // no 0/O/1/I/L to mistype

  // ---------- counting solves, not solvers ----------
  //
  // What is sent is one name from sync/events.js and nothing else: no puzzle, no clue, no identifier, no time.
  // sync/worker.js stores it as a key name. Unrelated to sync: solvers without it are counted the same.
  //
  // At most once per name per puzzle per session: S.eventsSent holds the names, and opening a puzzle empties it.
  //
  // Fire and forget: a browser without sendBeacon, or with sync/events.js blocked, reports nothing. Nothing on
  // this path may delay a keystroke or throw into one.
  // Not "ct:"-prefixed, so localEnvelope() never mistakes it for a puzzle. analytics.js reads the same key by name.
  export const INTERNAL_KEY = "ct-internal";
  // Nothing is sent until reader.js says a person is reading this page (CTReader.when, the gate every count on the
  // site waits on).
  export function beacon(name) {
    if (S.eventsSent.has(name)) return;
    S.eventsSent.add(name);
    if (window.CTReader) window.CTReader.when(() => sendEvent(name));
  }
  /* Which first page works better, the home page or the first-visit box: how far the newcomers who met each one get.
     ct:from holds the one met first and the steps already counted, so a browser counts once for each step, ever.
     `from` is given where a newcomer arrives; a browser with no ct:from was here before this was counted, and is left
     out. The home page counts its own "seen" (#ct-arrive in index.html), or this does if a quick tap beat it. */
  const FROM_KEY = "ct:from";
  export function arrived(step, from) {
    if (window.CTReader) window.CTReader.when(() => {
      const met = store.get(FROM_KEY, null) || (from ? { from, did: [] } : null);
      if (!met || !Array.isArray(met.did)) return;
      ["seen", step].filter((s, i, all) => all.indexOf(s) === i && !met.did.includes(s)).forEach((s) => {
        met.did.push(s);
        sendEvent(met.from + "-" + s);
      });
      store.set(FROM_KEY, met);
    });
  }
  function sendEvent(name) {
    if (store.get(INTERNAL_KEY, null)) return;
    // The list is the contract with the Worker, checked at both ends.
    if (typeof CTEvents === "undefined" || CTEvents.indexOf(name) < 0) return;
    // The same milestone goes to GA. GA4 event names take letters and underscores, so the hyphen goes.
    try {
      if (window.gtag) window.gtag("event", name.replace(/-/g, "_"));
    } catch (e) { /* a counter is never worth an exception in the middle of a solve */ }
    try {
      if (SYNC_ENDPOINT && navigator.sendBeacon)
        navigator.sendBeacon(SYNC_ENDPOINT.replace(/\/$/, "") + "/e",
                             new Blob([name], { type: "text/plain" }));
    } catch (e) { /* a counter is never worth an exception in the middle of a solve */ }
  }
