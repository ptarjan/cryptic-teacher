import { S } from "./state.js";
import { esc } from "./text.js";
import { SYNC_ENDPOINT } from "./count.js";
import { store } from "./store.js";
import { entryKey } from "./entry.js";
import { renderHintPanel } from "./panel.js";
import { celebrate } from "./celebrate.js";

  /* ---------- what solvers thought of it ----------
     Asked only once the clue is out: before that the answer is about how stuck you are, not about the clue. The
     puzzle gets the same question when the last square goes in.
     The Worker (sync/votes.js) stores nothing about who voted, so it cannot spot a second ballot: one vote per clue
     is this device remembering, and clearing the browser buys another.
     The whole puzzle's tally arrives in one request, and only when the first vote row is drawn: each is a KV read,
     and crawlers open many pages. All of it is best-effort: with no tally the row has no numbers, never an error. */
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
    window.CTReader.when(() => fetch(`${SYNC_ENDPOINT}/v?p=${encodeURIComponent(id)}`)
      .then((r) => (r.ok ? r.json() : null))
      .then((t) => {
        // The grid may have moved on meanwhile, and a tally is about one puzzle.
        if (!t || !S.P || S.P.id !== id) return;
        voteTally = t;
        renderHintPanel();
        // The finish panel draws once and then holds still, so it has to be told to draw the numbers.
        S.tallyDrawn = false;
        celebrate(S.wasComplete === true, false);
      })
      .catch(() => {}));
  }

  function castVote(target, verdict) {
    if (myVotes[target]) return;
    myVotes[target] = verdict;
    store.set(VOTES_KEY, myVotes);
    // Counted here as well as at the Worker, so the row answers the tap without a round trip.
    const t = (voteTally[target] = voteTally[target] || { up: 0, down: 0 });
    t[verdict]++;
    S.tallyDrawn = false;
    const body = `${target}|${verdict}`;
    // Waits on the same gate as every count (reader.js).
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

  // Before a vote: the question and two buttons. After: what you said. The crowd's numbers show only when somebody
  // else has voted.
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

  // Wires the vote buttons in a freshly drawn container. `redraw` draws it again after a vote.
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
