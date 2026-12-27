// Reporting a bad hint.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc } from "./text.js";
import { SYNC_ENDPOINT } from "./count.js";
import { entryId, entryKey } from "./entry.js";
import { currentEntry } from "./select.js";
import { shownRungs } from "./steps.js";
import { refreshAll } from "./open.js";

  // Reporting a wrong hint from the clue it is on, in the panel's "More". It sends the note and what the site
  // already knows: which clue, and the last step opened.
  export function reportHTML() {
    if (!S.report) return `<button id="rp-open" class="ghost small">Report a bad hint</button>`;
    if (S.report.phase === "sent") return `<span class="muted">Thanks — noted.</span>`;
    // The reason, not "try again later": otherwise a reader cannot tell an outage from something they did.
    if (S.report.phase === "failed") {
      return `<span class="muted">Couldn’t send (error: ${esc(S.report.msg)}).</span> `
        + `<button id="rp-open" class="ghost small">Try again</button>`;
    }
    // A textarea, so the start of a long note stays in sight. Enter is a paragraph break in it, so Send is a
    // button.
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
  // Takes no entry, on purpose. These handlers are bound behind setHTML, and this row's markup is the same for
  // most unsolved clues, so moving between two of them rebinds nothing. A handler that closed over its entry would
  // file the report against a clue the reader had left, so each reads the current entry when it fires.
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
      // The box grows with the text. CSS caps the height; past that it scrolls.
      const grow = () => {
        if (typeof note.scrollHeight !== "number") return;
        note.style.height = "auto";
        note.style.height = note.scrollHeight + "px";
      };
      note.addEventListener("input", grow);
      note.addEventListener("keydown", (ev) => {
        // Enter breaks a line here. Ctrl/Cmd+Enter sends, as the Send button does.
        if (ev.key === "Enter" && (ev.metaKey || ev.ctrlKey)) sendReport(currentEntry());
      });
    }
  }
