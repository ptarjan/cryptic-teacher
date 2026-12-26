import { S } from "./state.js";
import { esc } from "./text.js";
import { SYNC_ENDPOINT } from "./count.js";
import { store } from "./store.js";
import { entryKey } from "./entry.js";
import { renderHintPanel } from "./panel.js";
import { celebrate } from "./celebrate.js";

  /* ---------- what solvers thought of it ----------

     One tap, and only once the clue is out: before the answer is on the grid
     "was that a good clue" is a question about how stuck you are, not about the
     clue. The puzzle gets the same question when the last square goes in.

     The Worker stores a key per vote plus one running tally per puzzle (see /v
     in sync/worker.js), and nothing about who voted. The cost of that is the
     honest one: a ballot box that cannot identify a voter cannot spot a second
     ballot either, so one-vote-per-clue is this device remembering, and
     clearing the browser buys another vote. That is a fair price for keeping the votes anonymous.

     The whole puzzle's tally arrives in ONE request, not one per clue, and only
     when the first vote row is drawn: a grid opened and left, or loaded by a
     crawler, never shows a row, and fetching on open cost a KV read per page
     view (100k a day once a headless crawler walked the clue pages). Everything here is best-effort: no tally is a row with no numbers
     in it, never an error in front of somebody solving.  */
  const VOTES_KEY = "ct:votes";
  let myVotes = store.get(VOTES_KEY, {}) || {};
  let voteTally = {};

  export const voteTarget = (e) => (e ? `c:${S.P.id}:${entryKey(e)}` : `p:${S.P.id}`);

  let votesAsked = null;   // the puzzle id whose tally has been asked for

  export function forgetVotes() { voteTally = {}; votesAsked = null; }

  function fetchVotes(id) {
    if (votesAsked === id) return;
    votesAsked = id;
    if (!SYNC_ENDPOINT || typeof fetch !== "function" || !window.CTReader) return;
    // A KV read per page view is the cost a page nobody reads should not run up.
    window.CTReader.when(() => fetch(`${SYNC_ENDPOINT}/v?p=${encodeURIComponent(id)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((t) => {
        // The grid may have moved on while this was in the air; a tally is
        // about one puzzle and must never be shown against another.
        if (!t || !S.P || S.P.id !== id) return;
        voteTally = t;
        renderHintPanel();
        // The finish panel draws once and then holds still, so the arrival of
        // the numbers is the one thing allowed to make it draw again.
        S.tallyDrawn = false;
        celebrate(S.wasComplete === true, false);
      })
      .catch(() => {}));
  }

  function castVote(target, verdict) {
    if (myVotes[target]) return;
    myVotes[target] = verdict;
    store.set(VOTES_KEY, myVotes);
    // Counted here as well as at the Worker, so the row answers the tap rather
    // than waiting for a round trip it is not going to look at.
    const t = (voteTally[target] = voteTally[target] || { up: 0, down: 0 });
    t[verdict]++;
    S.tallyDrawn = false;
    const body = `${target}|${verdict}`;
    // A tally is a count like any other, so it waits on the same gate (reader.js).
    if (!SYNC_ENDPOINT || !window.CTReader) return;
    window.CTReader.when(() => {
      try {
        if (navigator.sendBeacon)
          navigator.sendBeacon(SYNC_ENDPOINT + "/v", new Blob([body], { type: "text/plain" }));
        else if (typeof fetch === "function")
          fetch(SYNC_ENDPOINT + "/v", { method: "POST", body, keepalive: true }).catch(() => {});
      } catch (e) { /* a vote is never worth an exception in the middle of a solve */ }
    });
  }

  // The row reads as a sentence once it has been answered: what you said, and
  // what everyone else said, in that order. Before that it is the question and
  // two buttons. Numbers only when there are any — "0 of 0 liked it" is a way
  // of saying nobody has been here, which is not a thing to tell a solver.
  export function voteRowHTML(target, ask, yes, no) {
    if (S.P) fetchVotes(S.P.id);
    const mine = myVotes[target];
    const t = voteTally[target] || { up: 0, down: 0 };
    const said = t.up + t.down;
    const others = said - (mine ? 1 : 0);
    const crowd = others > 0
      ? `<span class="vote-said">${t.up} of ${said} liked it</span>` : "";
    if (mine) {
      return `<div class="vote-row"><span class="vote-mine">${
        mine === "up" ? "You liked it" : "You didn’t like it"}</span>${crowd}</div>`;
    }
    return `<div class="vote-row"><span class="vote-ask">${ask}</span>` +
      `<button type="button" class="ghost small vote-btn" data-vote="${esc(target)}|up">${yes}</button>` +
      `<button type="button" class="ghost small vote-btn" data-vote="${esc(target)}|down">${no}</button>` +
      `${crowd}</div>`;
  }

  // Wires whatever vote buttons a freshly drawn container holds, and redraws it
  // through the same path that drew it: a vote changes the row it was cast in.
  export function wireVotes(el, redraw) {
    if (!el || !el.querySelectorAll) return;
    el.querySelectorAll("button.vote-btn").forEach((b) => {
      b.onclick = () => {
        const [target, verdict] = (b.getAttribute("data-vote") || "").split("|");
        if (!target || !verdict) return;
        castVote(target, verdict);
        redraw();
      };
    });
  }
