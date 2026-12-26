import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc, squareChars } from "./text.js";
import { entryId, entryKey, holderOf } from "./entry.js";
import { pieceOut } from "./pieces.js";
import { clueText, enumHTML, italicsOf, markUp, placedFragments, placedPieces, plainClueHTML } from "./marks.js";
import { saveState } from "./progress.js";
import { paperHides } from "./paper.js";
import { selectLight } from "./model.js";
import { currentEntry, selectEntry } from "./select.js";
import { scrollWithin } from "./typing.js";
import { checkSolvedEntries, entryCells, isEntrySolved, noHintsSolve } from "./check.js";
import { indicatorKey, isShown } from "./steps.js";
import { refreshAll } from "./open.js";

  // ---------- clue lists ----------
  // The guard is on the LIST, not on a row: the two clicks land on different
  // rows, which is the whole symptom. See the click handler below.
  const CLUE_TAP_GUARD_MS = 350;
  let lastClueTap = 0;
  // Touches only. The stray second click is something a touchscreen does — iOS
  // synthesises a click for a finger that came down before the list moved and
  // went up after it — and a mouse cannot produce it at all, so a pointer user
  // keeps every click they make. It also keeps this off the test harness, which
  // calls the click handlers directly and would otherwise lose every selection
  // it makes inside one millisecond.
  const clueTapIsAnAccident = () => {
    const now = Date.now();
    return now - S.clueTouchAt < CLUE_TAP_GUARD_MS && now - lastClueTap < CLUE_TAP_GUARD_MS;
  };
  // A jigsaw's clues are one list in their answers' alphabetical order, as the
  // paper printed them: no number, no direction, nothing that says where.
  const jigsawOrder = (list) => list.slice().sort((a, b) =>
    String(a.solution || "").localeCompare(String(b.solution || ""))
    || clueText(a).localeCompare(clueText(b)));
  export function renderClues() {
    $("clues-across-h").textContent = S.jigsaw ? "Clues" : "Across";
    $("clues-down-section").classList.toggle("hidden", S.jigsaw);
    $("offgrid-section").classList.toggle("hidden", S.jigsaw || !S.entries.some((e) => e.offGrid));
    ["across", "down", "offgrid"].forEach((dir) => {
      const ol = $("clues-" + dir);
      ol.innerHTML = "";
      const list = S.jigsaw ? (dir === "across" ? jigsawOrder(S.entries) : [])
        : S.entries.filter((e) => e.direction === dir);
      list.forEach((e) => {
        const li = document.createElement("li");
        li.id = "clue-" + entryId(e);
        li.innerHTML = (S.jigsaw || e.offGrid ? "" : `<span class="clue-num">${e.number}</span>`) +
          `<span class="clue-text"></span><span class="checkers"></span>`;
        if (e.offGrid) li.appendChild(offGridBox(e));
        // No focusKbd: picking a clue off the list is not a decision to type,
        // so it must not raise a keyboard over half the screen. See the
        // mousedown handler on these lists for the other half of that rule.
        //
        // One tap can only choose one clue. Choosing one rewrites the hint panel
        // and scrolls it into view, so the list moves under the finger between
        // the touch going down and the click coming out — and on an iPad a
        // second click then lands on whatever row has slid into that spot, which
        // is the clue that was selected a moment ago. Nobody picks two clues a third of a
        // second apart on purpose, so the second one is the accident.
        li.addEventListener("click", () => {
          if (clueTapIsAnAccident()) return;
          lastClueTap = Date.now();
          selectEntry(e, true);
        });
        ol.appendChild(li);
      });
    });
    renderUncluedList();
    refreshClues();
  }

  // An off-grid clue's answer is typed into a box on its own row. The grid's
  // key handler ignores inputs, so typing here moves no cursor; focusing the
  // box picks the clue for the hint panel without scrolling to it.
  function offGridBox(e) {
    const box = document.createElement("input");
    box.className = "offgrid-answer";
    box.maxLength = e.length;
    box.size = e.length;
    box.autocomplete = "off";
    box.spellcheck = false;
    box.setAttribute("autocapitalize", "characters");
    box.setAttribute("aria-label", "Answer (" + (e.clue.enumeration || e.length) + ")");
    box.addEventListener("click", (ev) => ev.stopPropagation());
    box.addEventListener("focus", () => { if (S.pick !== e) { S.hintFocus = null; S.pick = e; refreshAll(); } });
    box.addEventListener("input", () => {
      const v = squareChars(box.value).slice(0, e.length);
      box.value = v;
      e.typed = v; e.revealed = false;
      checkSolvedEntries(true);
      refreshAll(); saveState();
    });
    return box;
  }

  // Unclued lights have no clue to show, only what the puzzle says they are.
  function renderUncluedList() {
    const ol = $("clues-unclued");
    if (!ol) return;
    ol.innerHTML = "";
    $("unclued-section").classList.toggle("hidden", !S.unclued.length);
    (S.P.unclued || []).forEach((u, n) => {
      const li = document.createElement("li");
      li.className = "unclued-light";
      li.innerHTML = `<span class="clue-text">${esc(u.note || "Unclued light")}</span>`
        + (u.enumeration ? `<span class="clue-enum"> (${esc(u.enumeration)})</span>` : "");
      li.addEventListener("click", () => {
        if (clueTapIsAnAccident()) return;
        lastClueTap = Date.now();
        selectLight(S.unclued[n]);
      });
      ol.appendChild(li);
    });
  }

  // Which stretches of the clue are lit, and why. Kept apart from clueHTML
  // because the same ranges have to be painted twice over: once across the whole
  // string, and once word by word when the words themselves are the targets of a
  // question — see pickableClueHTML.
  export function clueMarks(e) {
    // Link words ride with the definition rung: all they do is show where the
    // definition stops and the wordplay starts, which gives away where the
    // definition ends. They do not have a rung of their own.
    const rungOf = { def: "definition", def2: "definition", link: "definition" };
    // Each indicator is a unit of its own (indicatorKey): it is lit by its own step.
    const marks = placedFragments(e)
      .filter((f) => isShown(e, f.kind === "ind" ? indicatorKey(f.unit) : rungOf[f.kind]))
      .map((f) => ({ i: f.i, len: f.text.length, cls: f.kind }));
    // The pieces already on the table wear the Pieces colour, the same way the
    // other rungs' words wear theirs. A piece still to come stays plain.
    if (isShown(e, "blocks")) {
      const solved = isEntrySolved(e);
      // A piece that can only sit across a bought hint's words gives way: the
      // hint's mark stays whole, and the piece is still shown in its chip.
      const clash = (p) => marks.some((m) => (m.i !== p.i || m.len !== p.len)
        && p.i < m.i + m.len && m.i < p.i + p.len);
      placedPieces(e).filter((p) => (solved || pieceOut(e, p.k)) && !clash(p))
        .forEach((p) => marks.push({ i: p.i, len: p.len, cls: "blk" }));
    }
    // Where two marks still overlap — an indicator genuinely sitting inside the
    // definition — markUp gives each cut piece to the FIRST mark that covers it,
    // so shortest-first hands the overlap to the more specific of the two and
    // the longer one keeps everything either side. Both stay visible; neither is
    // thrown away.
    //
    // Two marks on the EXACTLY same range have no more-specific one to choose
    // between: a word can be its own anagram indicator and the definition at
    // once ("Held Ruby's piano composition"). They become one mark wearing both
    // classes, because handing the range to whichever was pushed first takes a
    // hint the solver has paid for off the screen.
    const merged = [];
    for (const m of marks.sort((a, b) => a.len - b.len)) {
      const same = merged.find((k) => k.i === m.i && k.len === m.len);
      if (same) same.cls += " " + m.cls;
      else merged.push({ ...m });
    }
    return merged;
  }

  const clueHTML = (e) => markUp(clueText(e), clueMarks(e), italicsOf(e)) + enumHTML(e);

  // A CHECKING letter is the crossword term for a square this entry shares with
  // one crossing the other way — the letters another answer hands you for free.
  // They are what decides which clue to attack next, and the grid makes you hunt
  // for them: you have to find the entry, run your eye along it and count what is
  // already there. One dot per checking square, in order along the entry, filled
  // when that square has a letter, says the same thing at a glance and from the
  // list you are already reading.
  //
  // Deliberately NOT a count of every filled square: letters you typed yourself
  // are not checking letters, they are your own guess, and counting them would
  // make a half-typed answer look like a well-supported one. Unchecked squares
  // get no dot at all rather than a permanently empty one — nothing will ever
  // fill them for you, so a dot there would only ever read as a gap.
  function checkerDots(e) {
    const dots = entryCells(e)
      .filter((c) => c && c.across && c.down)
      .map((c) => `<i class="${c.letter ? "on" : ""}"></i>`);
    if (!dots.length) return "";
    const got = dots.filter((d) => d.includes("on")).length;
    const label = `${got} of ${dots.length} crossing letters filled`;
    return `<span class="dots" title="${label}" aria-label="${label}" role="img">` +
      dots.join("") + "</span>";
  }

  export function refreshClues() {
    const curE = currentEntry();
    S.entries.forEach((e) => {
      const li = $("clue-" + entryId(e));
      if (!li) return;
      const holder = holderOf(e);
      const solved = isEntrySolved(e);
      li.querySelector(".clue-text").innerHTML = ((holder === e) ? clueHTML(e) : plainClueHTML(e))
        + (solved && holder === e ? hiddenLetterHTML(e) : "");
      // Nothing to tell you about a clue you have finished — the row greys out
      // and a full row of dots would just be noise on every solved line.
      li.querySelector(".checkers").innerHTML = (solved || S.jigsaw) ? "" : checkerDots(e);
      const box = e.offGrid && li.querySelector(".offgrid-answer");
      if (box) {
        if (box.value !== e.typed) box.value = e.typed;
        box.readOnly = solved;
      }
      li.classList.toggle("active", !!curE && entryKey(curE) === entryKey(e));
      li.classList.toggle("solved", solved);
      // The gold star is a standing fact about how this clue was solved, not a
      // moment — it must be right on every render, including a fresh boot that
      // never ran celebrateSolve() at all.
      li.classList.toggle("no-hints", solved && noHintsSolve(e));
    });
    renderHiddenMessage();
    keepActiveClueInView();
  }

  // The wide layout (web/app.css, "wide screens") gives each clue list its own
  // scrollbar, so the page no longer carries the active clue into view. Scroll
  // only that list's box (scrollWithin, margin from its CSS scroll-padding),
  // never the page; a no-op where the list does not scroll.
  function keepActiveClueInView() {
    const li = document.querySelector && document.querySelector(".clue-list li.active");
    const box = li && li.closest && li.closest(".clue-list");
    if (!box || box.scrollHeight <= box.clientHeight + 1) return;
    scrollWithin(box, li);
  }

  // A hidden-letter device (tools/hidden_messages.py): the letter a clue's
  // wordplay adds, omits or misprints, shown on the clue once it is solved and
  // never before, since it narrows the answer.
  const HIDDEN_KIND = { extra: "extra letter", omitted: "omitted letter",
    misprint: "misprint, corrected", clue: "letter from the clue" };
  function hiddenLetterOf(e) {
    const h = (e.annotation || {}).hiddenLetter;
    return h && h.letter ? h : null;
  }
  function hiddenLetterHTML(e) {
    const h = hiddenLetterOf(e);
    if (!h) return "";
    const what = h.kind === "misprint" ? `${esc(h.printed)}→${esc(h.letter)}` : esc(h.letter);
    return ` <span class="hidden-letter" title="${esc(HIDDEN_KIND[h.kind] || "")}">${what}</span>`;
  }

  // The phrase the hidden letters spell (P.messages), built under the grid one
  // letter per solved clue, in the message's order; spaces and hyphens show
  // from the start so the solver sees the phrase's shape.
  function renderHiddenMessage() {
    const el = $("hidden-message");
    if (!el) return;
    const msgs = (S.P && S.P.messages) || [];
    el.classList.toggle("hidden", !msgs.length || paperHides());
    el.innerHTML = msgs.map((m) => {
      const givers = S.entries.filter((e) => holderOf(e) === e
        && (!m.direction || e.direction === m.direction)
        && (hiddenLetterOf(e) || {}).kind === m.kind);
      const letterOf = (e) => (m.printed ? hiddenLetterOf(e).printed : hiddenLetterOf(e).letter);
      // A giver's letter may be a whole name (ETA): it fills one slot per letter.
      const cells = (e) => [...(letterOf(e) || "")];
      const solved = givers.filter(isEntrySolved);
      // Unordered letters fill left to right as they come; ordered ones take
      // their own clue's place.
      const queue = m.order === "unordered" ? solved.flatMap(cells) : null;
      const ordered = queue ? null : givers.flatMap((e) => {
        const cs = cells(e);
        return isEntrySolved(e) ? cs : cs.map(() => "");
      });
      let i = 0;
      const slots = [...m.text].map((ch) => {
        if (!/[A-Z]/.test(ch)) return `<span class="hm-gap">${esc(ch)}</span>`;
        const got = queue ? queue.shift() : ordered[i++];
        return got ? `<span class="hm-letter">${esc(got)}</span>` : `<span class="hm-slot"></span>`;
      }).join("");
      return `<span class="hm-row">${slots}</span>`;
    }).join("");
  }
