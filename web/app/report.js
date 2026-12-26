// Reporting a bad hint.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc } from "./text.js";
import { SYNC_ENDPOINT } from "./count.js";
import { entryId, entryKey } from "./entry.js";
import { currentEntry } from "./select.js";
import { shownRungs } from "./steps.js";
import { refreshAll } from "./open.js";

  // Reporting a hint that is wrong, from the clue it is wrong on. It lives in the
  // strip the reveal button is already in rather than getting a page or a form:
  // a reader who has just been taught something false is two taps from saying so,
  // and there is no address to find and nothing to sign up for. What goes with it
  // is only what the site already knows — which clue, and which rung was open.
  export function reportHTML() {
    if (!S.report) return `<button id="rp-open" class="ghost small">Report a bad hint</button>`;
    if (S.report.phase === "sent") return `<span class="muted">Thanks — noted.</span>`;
    // The reason, not "try again later": a reader told only that it failed cannot
    // tell an outage from something they did.
    if (S.report.phase === "failed") {
      return `<span class="muted">Couldn’t send (error: ${esc(S.report.msg)}).</span> `
        + `<button id="rp-open" class="ghost small">Try again</button>`;
    }
    // A box you can see what you wrote in: the 400 characters this accepts need
    // more than one line, or the start of your own sentence scrolls out of sight
    // while you finish it. It opens at two lines and grows with
    // the text; Send is the button, because in a box this shape Enter is a
    // paragraph break and not a submit.
    return `<textarea id="rp-note" class="rp-note" rows="2" maxlength="400"`
      + ` placeholder="What’s wrong with this hint?"></textarea>`
      + `<button id="rp-send" class="ghost small">Send</button>`;
  }
  function sendReport(e) {
    const el = $("rp-note");
    const note = ((el && el.value) || "").trim();
    if (!note) return;
    const key = entryKey(e), from = S.P;
    fetch(SYNC_ENDPOINT.replace(/\/$/, "") + "/r", {
      method: "POST", headers: { "content-type": "application/json" },
      body: JSON.stringify({ puzzle: S.P && S.P.id, clue: entryId(e),
                             rung: shownRungs(e).slice(-1)[0] || "", note }),
    }).then((r) => {
      if (!r.ok) throw new Error("HTTP " + r.status);
      if (S.P !== from) return;   // the panel is another puzzle's by now
      S.report = { key, phase: "sent" };
      refreshAll();
    }).catch((err) => {
      if (S.P !== from) return;
      S.report = { key, phase: "failed", msg: (err && err.message) || String(err) };
      refreshAll();
    });
  }
  // Takes no entry, on purpose. These handlers are bound behind setHTML, which
  // rewrites nothing when the new markup equals the old — and the escape hatch's
  // markup is identical for every unsolved, revealable clue whose report is not
  // open, which is most of them. So moving between two such clues rebinds
  // nothing, and a handler that had closed over the entry it was bound on would
  // still be answering for that one several clues later: the report would be
  // filed against a clue the reader had left. That is the rule stated over
  // setHTML — no handler in this panel may close over state the compared value
  // does not contain — so each handler reads the current entry at the moment
  // of the click rather than being rebound more often.
  export function bindReport() {
    const open = $("rp-open");
    if (open) open.onclick = () => {
      S.report = { key: entryKey(currentEntry()), phase: "open" };
      refreshAll();
    };
    const send = $("rp-send");
    if (send) send.onclick = () => sendReport(currentEntry());
    const note = $("rp-note");
    if (note && note.addEventListener) {
      // The box follows the text rather than making you scroll inside it. CSS
      // caps the height; past that it scrolls, which is the point at which you
      // have written more than the strip can hold.
      const grow = () => {
        if (typeof note.scrollHeight !== "number") return;
        note.style.height = "auto";
        note.style.height = note.scrollHeight + "px";
      };
      note.addEventListener("input", grow);
      note.addEventListener("keydown", (ev) => {
        // Enter breaks a line here. Ctrl/Cmd+Enter still sends, for the hands
        // that expect it, but the Send button is the way this is meant to go.
        if (ev.key === "Enter" && (ev.metaKey || ev.ctrlKey)) sendReport(currentEntry());
      });
    }
  }
