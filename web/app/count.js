// The sync server's address, and the counts sent to it.
import { S } from "./state.js";
import { store } from "./store.js";

  // ---------- sync across machines ----------
  // The Worker in sync/. Blank it and every path below goes inert and the Sync
  // button hides itself, so the page keeps working exactly as it did offline —
  // which is also what happens for anyone who never turns sync on.
  export const SYNC_ENDPOINT = "https://cryptic-teacher-sync.curly-unit-b9e0.workers.dev";
  // Reserved localStorage names, so scanning for saves cannot pick up settings.
  // Every key this app writes is "ct:<something>"; the rest are puzzle ids.
  export const SYNC_RESERVED = { last: 1, sync: 1, seen: 1, nux: 1, notify: 1, "notify-after": 1, votes: 1, paper: 1, picker: 1, view: 1, "offline-at": 1, "offline-batch": 1 };
  export const CODE_ALPHABET = "23456789ABCDEFGHJKMNPQRSTVWXYZ"; // no 0/O/1/I/L to mistype

  /* ---------- counting solves, not solvers ----------
     Solving happens in localStorage, so the only thing anybody outside this
     browser can see is that the page loaded. Whether a visitor typed a letter,
     took a hint or finished the grid was unknowable, and every question about
     whether the teaching works starts there.

     What is sent is one name from sync/events.js and nothing else — no puzzle,
     no clue, no identifier, no time. sync/worker.js stores it as a key name.

     AT MOST ONCE PER NAME PER PUZZLE PER SESSION. A solver climbing six rungs on
     thirty clues owes six beacons, not a hundred and eighty; the set below is
     what makes the difference, and openPuzzle empties it.

     Fire and forget. sendBeacon hands the request to the browser to send when it
     likes, there is no reply and nothing to await, and a browser without it — or
     with sync/events.js blocked — simply reports nothing. Nothing on this path
     may delay a keystroke or throw into one.

     Unrelated to sync. Sync moves a solver's own grids between their own
     devices; this is a counter. Someone who has never opened the sync panel is
     counted the same as someone who has. */
  // Not "ct:"-prefixed, so localEnvelope() never mistakes it for a puzzle.
  // analytics.js reads the same key by name.
  export const INTERNAL_KEY = "ct-internal";
  // Nothing goes anywhere until reader.js says a person is reading this page
  // (CTReader.when, the one gate every count on the site waits on); until then
  // the send waits there, and on a page that never gets a reader it never runs.
  export function beacon(name) {
    if (S.eventsSent.has(name)) return;
    S.eventsSent.add(name);
    if (window.CTReader) window.CTReader.when(() => sendEvent(name));
  }
  function sendEvent(name) {
    if (store.get(INTERNAL_KEY, null)) return;
    // The list is the contract with the Worker and is checked at both ends, so a
    // name that is not on it is a bug in this file and stops here.
    if (typeof CTEvents === "undefined" || CTEvents.indexOf(name) < 0) return;
    // The same milestone goes to GA, which otherwise sees the arrival and
    // nothing after it — the two would be one story told in two places, and the
    // interesting half only exists here. GA4 event names take letters and
    // underscores, so the hyphen goes and "hint-type" reads as "hint_type".
    try {
      if (window.gtag) window.gtag("event", name.replace(/-/g, "_"));
    } catch (e) { /* a counter is never worth an exception in the middle of a solve */ }
    try {
      if (SYNC_ENDPOINT && navigator.sendBeacon)
        navigator.sendBeacon(SYNC_ENDPOINT.replace(/\/$/, "") + "/e",
                             new Blob([name], { type: "text/plain" }));
    } catch (e) { /* a counter is never worth an exception in the middle of a solve */ }
  }
