import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc, highFigures, preambleHTML, squareChars } from "./text.js";
import { wholeWord } from "./blocks.js";
import { clueKeys, entryId, holderOf, linesNaming, linesOffered, nameless, oneWay, shownName, spokenName } from "./entry.js";
import { partHolds } from "./parts.js";
import { pieceOut } from "./pieces.js";
import { boldHTML, breaksOf, clueText, enumHTML, italicsOf, markUp, placedFragments, placedPieces, plainClueHTML, typeMarkHTML } from "./marks.js";
import { codedHTML, listenTo, preambleFigures } from "./figures.js";
import { saveState } from "./progress.js";
import { paperHides } from "./paper.js";
import { selectLight } from "./model.js";
import { wayOf } from "./cube.js";
import { crossed, currentEntry, pickOffGrid, selectEntry, walkCells } from "./select.js";
import { scrollWithin } from "./typing.js";
import { checkSolvedEntries, isEntrySolved, noHintsSolve } from "./check.js";
import { indicatorKey, isShown } from "./steps.js";
import { refreshAll } from "./open.js";
import { holdsHalves, squaresHold } from "./values.js";

  // ---------- clue lists ----------
  // One tap can choose only one clue. Choosing one moves the list under the finger, and iOS can then synthesise a
  // second click on whatever row has slid there. So the guard is shared by all rows, not kept per row.
  const CLUE_TAP_GUARD_MS = 350;
  let lastClueTap = 0;
  // Touches only: a mouse cannot produce the stray click, and the test harness calls the click handlers directly
  // with no time between them.
  const clueTapIsAnAccident = () => {
    const now = Date.now();
    return now - S.clueTouchAt < CLUE_TAP_GUARD_MS && now - lastClueTap < CLUE_TAP_GUARD_MS;
  };
  // A jigsaw's clues are one list in their answers' alphabetical order, as the paper printed them, with no number
  // or direction.
  const jigsawOrder = (list) => list.slice().sort((a, b) =>
    String(a.solution || "").localeCompare(String(b.solution || ""))
    || clueText(a).localeCompare(clueText(b)));
  // The two columns of a puzzle whose page heads its clues its own way (clueGroups), a list of groups each: the groups
  // wholly of down lights at the end of the page's order make the second, and there may be none.
  // On a page with a list for each part of its grid (tools/grid_parts.py), the last part's lists are the second.
  // Clues in running text are one column in the page's order, whatever way their lights run.
  function headedColumns(printed) {
    if (S.P.runningClues) return { across: printed, down: [] };
    const parts = S.P.numberedParts, partAt = (g) => parts.findIndex((p) => partHolds(p, S.byId[g.lights[0]].position));
    const cut = parts ? printed.findIndex((g) => partAt(g) === partAt(printed[printed.length - 1])) : 0;
    if (cut > 0) return { across: printed.slice(0, cut), down: printed.slice(cut) };
    const down = (g) => g.lights.every((id) => S.byId[id].direction === "down");
    let at = Math.max(1, printed.findLastIndex((g) => !down(g)) + 1);
    while (printed[at] && printed[at].gap) at += 1;   // a group with no heading of its own stays under the one before
    return { across: printed.slice(0, at), down: printed.slice(at) };
  }
  // The lights of a page that prints its clues as one text with no headings, by number.
  const runningGroup = () => [{ lights: [...new Set(S.entries.filter((e) => !e.offGrid).map((e) => e.base || entryId(e)))] }];
  // The line breaks after a clue of running verse, where the next one starts a new line.
  const lineEnds = (e) => "<br>".repeat(S.P.runningClues ? breaksOf(e).filter((b) => b === clueText(e).length).length : 0);
  export function renderClues() {
    // Lights whose clue lines stand apart are no text to run on.
    const running = !!S.P.runningClues && S.P.entries.some((e) => clueText(e));
    // A label the page prints across both columns, with any clues under it, stands above or below them as one block.
    const wide = (S.P.clueGroups || []).find((g) => g.across);
    const groups = S.P.clueGroups ? S.P.clueGroups.filter((g) => g !== wide) : running && runningGroup();
    const headed = groups && headedColumns(groups);
    // Listed paths all filed one way are one list, as the page prints them.
    const oneList = headed ? !headed.down.length : S.jigsaw || oneWay() || !!S.P.noClueList;
    $("both-section").classList.toggle("hidden", !wide);
    $("both-section").classList.toggle("above", !!wide && S.P.clueGroups[0] === wide);
    $("clues-both-h").textContent = wide ? wide.heading : "";
    const lists = $("both-section").closest && $("both-section").closest(".clues-col");
    if (lists) lists.classList.toggle("labelled", !!wide);
    $("clues-across-section").classList.toggle("running", running);
    $("offgrid-section").classList.toggle("running", !!S.P.runningClues);
    $("clues-across-h").textContent = S.P.noClueList ? "What goes in" : headed ? headed.across[0].heading || "Clues"
      : !oneList ? "Across" : S.P.looseClues ? "Lights" : "Clues";  // loose clues have a list of their own
    $("clues-down-h").textContent = headed && !oneList ? headed.down[0].heading : "Down";
    $("clues-down-section").classList.toggle("hidden", oneList);
    // The rows of a grid whose lights the solver traces (`openGrid`) have no clue to list.
    // Nor have the squares of a page that only names each of them (`squaresHold`): its sums stand first.
    $("clues-across-section").classList.toggle("hidden", !!S.P.openGrid || (!!squaresHold() && !!S.P.looseClues && S.P.entries.every((e) => e.length === 1)) || oneList && !headed && S.P.entries.every(atItsLine));
    $("offgrid-section").classList.toggle("hidden", S.jigsaw || !(S.P.offGrid || []).length);
    $("offgrid-section").classList.toggle("loose", !!S.P.looseClues && !S.P.offGrid.every((o) => o.lights) && !S.P.entries.some((e) => clueText(e)));
    $("clues-offgrid-h").textContent = S.P.looseClues ? "Clues" : "Off the grid";
    ["across", "down", "both", "offgrid"].forEach((dir) => {
      const ol = $("clues-" + dir);
      ol.innerHTML = "";
      const column = dir === "both" ? (wide && wide.lights ? [wide] : []) : headed && headed[dir], inColumn = column && new Set(column.flatMap((g) => g.lights));
      // A light of a grid in parts with neither number nor clue has nothing to list.
      const list = column ? S.entries.filter((e) => inColumn.has(e.base || entryId(e)) && !(e.unnumbered && S.P.numberedParts))
        : S.jigsaw ? (dir === "across" ? jigsawOrder(S.entries) : [])
        // A light whose only clue is a line that names it is listed there, as on the page.
        : oneList && dir !== "offgrid" ? (dir === "across" ? S.entries.filter((e) => !e.offGrid && !atItsLine(e)) : [])
        // Those of a page headed by letters (`headLetters`) have neither number nor clue: the grid alone shows them.
        : S.entries.filter((e) => e.direction === dir && !(S.P.headLetters && e.unnumbered) && !atItsLine(e));
      // The lights of one printed block (`block`) stand together, under the first.
      list.filter((e) => e.block).forEach((e) => {
        const rest = e.block.slice(1).map((id) => S.byId[id]).filter((o) => list.includes(o));
        rest.forEach((o) => list.splice(list.indexOf(o), 1));
        list.splice(list.indexOf(e) + 1, 0, ...rest);
      });
      // A column of both ways says which light it means where a number starts one of each.
      const mixed = column && list.some((e) => e.direction !== list[0].direction);
      const twoWay = (e) => mixed && S.byId[e.number + "-across"] && S.byId[e.number + "-down"];
      // The line printed under a group's last clue (`foot`) goes in once the next group starts, or the list ends.
      const line = (cls, html) => {
        const li = document.createElement("li");
        li.className = cls;
        li.innerHTML = html;
        ol.appendChild(li);
      };
      // A page with no clue has its preamble here instead, over the names of its lights.
      if (S.P.noClueList && dir === "across") line("line-only", `<span class="clue-text">${preambleHTML(S.P, preambleFigures())}</span>`);
      const foot = (g) => { if (g && g.foot) line("line-only foot", `<span class="clue-text">${esc(g.foot)}</span>`); };
      list.forEach((e) => {
        const group = column && column.findIndex((g) => g.lights[0] === entryId(e));
        if (group > 0) {  // the first group's heading is the column's own
          foot(column[group - 1]);
          if (column[group].gap) line("line-only line-gap", ""); else line("line-heading", esc(column[group].heading));
        }
        const li = document.createElement("li");
        li.id = "clue-" + entryId(e);
        const name = nameless(e) || e.shares ? "" : e.offGrid ? (e.vid ? "" : e.label)
          : wayOf(e) === "through" ? parseInt(e.label, 10)   // its list is headed Through, or Up
          : (e.label && mixed ? shownName(e) : e.label && e.printedNumber ? e.label.replace(e.number, e.printedNumber) : e.label) || (e.vid ? 0 : e.printedNumber) || e.number + (twoWay(e) ? e.direction[0] : "");
        // A light's further printed clue, or a line's further answer, stands under the first with no number of its own.
        if (e.shares || (e.offGrid && e.vid)) li.classList.add("beneath");
        li.innerHTML = codedHTML(e) + (name ? `<span class="clue-num">${esc(name)}</span>` : "") +
          `<span class="clue-text"></span><span class="checkers"></span>`;
        // A line with neither an answer nor a count says nothing of what a box would take, but for one whose word goes in no square.
        if (e.named) {
          const first = e.named.map(([id]) => id);
          li.appendChild(lightButtons(first));
          // Lights listed at this line alone, whose names its label does not give (Listener 2266's couplets): paper shows them too.
          if (first.some((id) => atItsLine(S.byId[id]) && !labelNames(e.label, S.byId[id]))) li.classList.add("lights-here");
        } else if (e.offGrid && (e.length || (S.P.openGrid || {}).way === "sum")) li.appendChild(offGridBox(e));
        if (e.among) li.appendChild(lightButtons(e.among));
        li.insertAdjacentHTML("beforeend", lineEnds(e));
        // No focusKbd: picking a clue is not a decision to type, so it must not raise a keyboard. The mousedown
        // handler on these lists (keys.js) keeps one that is already up.
        li.addEventListener("click", () => {
          if (clueTapIsAnAccident()) return;
          lastClueTap = Date.now();
          selectEntry(e, true);
        });
        if (e.clue.coded) listenTo(li);
        if (!putAfter(e, li)) ol.appendChild(li);
      });
      if (column && list.length) foot(column[column.length - 1]);
    });
    if (S.P.looseClues) layLines($("clues-offgrid"));
    if (S.P.looseClues && !$("clues-offgrid").children.length) $("offgrid-section").classList.add("hidden");
    renderUncluedList();
    refreshClues();
  }

  // The rows of a looseClues puzzle's lines in the order printed, with what is no entry put in among them: a heading
  // over the lines after it, and a line with no answer of its own (a sum, a line of verse), which has no box.
  function layLines(ol) {
    const rows = [...ol.children];
    const add = (cls, html) => {
      const li = document.createElement("li");
      li.className = cls;
      li.innerHTML = html;
      ol.insertBefore(li, rows[0] || null);
    };
    S.P.offGrid.filter((o) => !o.after).forEach((o) => {
      if (o.heading) add("line-heading", esc(o.heading));
      if (o.noAnswer) add("line-only", clueLineHTML(o)); else rows.splice(0, 1 + (o.alsoAnswers || []).length);
    });
  }
  // Put a line the page prints under a numbered clue (`after`) there, in that clue's list; false for any other line.
  function putAfter(e, li) {
    const after = e.offGrid && S.P.offGrid[e.number - 1].after;
    const under = after && ["across", "down"].map((dir) => $("clues-" + dir))
      .find((ol) => [...ol.children].some((row) => row.id === "clue-" + after));
    if (!under) return false;
    const rows = [...under.children];
    let at = rows.findIndex((row) => row.id === "clue-" + after) + 1;
    while (rows[at] && /-offgrid$/.test(rows[at].id)) at += 1;
    under.insertBefore(li, rows[at] || null);
    return true;
  }
  // A clue line as printed, its name before its words.
  const clueLineHTML = (o) => (o.label ? `<span class="clue-num">${esc(o.label)}</span>` : "")
    + `<span class="clue-text">${plainClueHTML(o)}</span>` + lineEnds(o);
  const atItsLine = (e) => (e.clue.lines || []).length > 0 && linesNaming(e, S.P).length > 0;
  // Whether a line's printed label gives the light's name, or the number of one with no name.
  const wordsOf = (text) => ` ${(String(text || "").match(/\p{L}+|\p{N}+/gu) || []).join(" ")} `;
  const labelNames = (label, e) => wordsOf(label).includes(wordsOf(e.label || e.printedNumber || e.number));
  // The lines a light answers, once it is right: until then the page never says which they are, but where a line's own
  // label names the light. A light with a clue of its own may be named by a line as well.
  const listed = (lines) => lines.map((o) => (o.label ? `<b>${esc(o.label)}</b> ` : "") + plainClueHTML(o)).join("; ");
  export const linesHTML = (e) => listed(isEntrySolved(e) && e.clue.lines ? e.clue.lines.map((k) => S.P.offGrid[k - 1]) : linesNaming(e, S.P));
  // The few lines a light answers one of, which the page does say.
  export const offeredHTML = (e) => listed(linesOffered(e, S.P));

  // A line that names its lights has a button for each answer, which goes to its first light: they are typed in the grid.
  // So has one whose answer goes in one of a few, for each of them.
  function lightButtons(ids) {
    const span = document.createElement("span");
    span.className = "to-lights";
    ids.forEach((id) => {
      const light = S.byId[id], b = document.createElement("button");
      b.type = "button";
      b.className = "ghost";
      b.textContent = shownName(light);
      b.setAttribute("aria-label", `Go to light ${spokenName(light)}`);
      b.addEventListener("click", (ev) => { ev.stopPropagation(); selectEntry(light, true); });
      span.appendChild(b);
    });
    return span;
  }

  const UNCOUNTED_MAX = 30;
  // An off-grid clue's answer is typed into a box on its own row. The grid's key handler ignores inputs, so typing
  // here moves no cursor; focusing the box picks the clue without scrolling to the hint panel.
  function offGridBox(e) {
    const box = document.createElement("input");
    box.className = "offgrid-answer";
    // A clue printed with no count keeps its length to itself, as does one whose number counts something else
    // (tools/groups.py UNCOUNTED).
    const counted = !S.P.looseClues || !!e.clue.enumeration && !["split", "points", "sum"].includes((S.P.openGrid || {}).way);
    // The word an altered line's clue gives, which its count counts, is taken too, and becomes the letters that go in.
    const given = wholeWord((e.alteration || {}).from || "");
    box.maxLength = counted ? Math.max(e.length, given.length) : UNCOUNTED_MAX;
    box.size = counted ? e.length : 8;
    if (S.P.numeric) box.setAttribute("inputmode", holdsHalves() ? "decimal" : "numeric");   // a half is typed ".5"
    if (highFigures()) box.setAttribute("inputmode", "text");
    box.autocomplete = "off";
    box.spellcheck = false;
    box.setAttribute("autocapitalize", "characters");
    // Two answers entered as one letter (tools/open_grid.py value_letter): the box takes the longer first.
    const pair = S.P.openGrid && S.P.openGrid.way === "value";
    if (pair) { box.placeholder = "8, then 4"; box.size = 12; box.maxLength = 12; }
    box.setAttribute("aria-label", pair ? "Answers: the one of 8 letters, then the one of 4" : counted ? "Answer (" + (e.clue.enumeration || e.length) + ")" : "Answer");
    box.addEventListener("click", (ev) => ev.stopPropagation());
    box.addEventListener("focus", () => { if (S.pick !== e) pickOffGrid(e); });
    box.addEventListener("input", () => {
      const typed = squareChars(box.value).slice(0, box.maxLength), v = given && typed === given ? e.solution : typed;
      box.value = v;
      e.typed = v; e.revealed = false;
      // The page does not say which of a clue's answers comes first, so one typed in the other's box goes to its own.
      const own = e.nth && v !== e.solution && S.entries.find((o) => o.nth && o.number === e.number && o.solution === v && o.typed !== v);
      if (own) { own.typed = v; own.revealed = false; e.typed = ""; }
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

  // Which stretches of the clue are lit, and why. Kept apart from clueHTML because pickableClueHTML paints the
  // same ranges word by word.
  export function clueMarks(e) {
    // Link words are lit with the definition and have no rung of their own: they give away where the definition
    // ends.
    const rungOf = { def: "definition", def2: "definition", link: "definition" };
    // Each indicator is lit by its own step (indicatorKey).
    const marks = placedFragments(e)
      .filter((f) => isShown(e, f.kind === "ind" ? indicatorKey(f.unit) : rungOf[f.kind]))
      .map((f) => ({ i: f.i, len: f.text.length, cls: f.kind }));
    // The pieces already out wear the Pieces colour; a piece still to come stays plain.
    if (isShown(e, "blocks")) {
      const solved = isEntrySolved(e);
      // A piece that can only sit across another hint's words gives way: that mark stays whole, and the piece
      // still shows in its chip.
      const clash = (p) => marks.some((m) => (m.i !== p.i || m.len !== p.len)
        && p.i < m.i + m.len && m.i < p.i + p.len);
      placedPieces(e).filter((p) => (solved || pieceOut(e, p.k)) && !clash(p))
        .forEach((p) => marks.push({ i: p.i, len: p.len, cls: "blk" }));
    }
    // Where marks overlap, markUp gives the shared part to the first mark that covers it, so sort shortest first:
    // the more specific mark wins and the longer one keeps the rest. Two marks on exactly the same range (one word
    // can be both indicator and definition) become one mark with both classes, or a hint the solver paid for would
    // vanish.
    const merged = [];
    for (const m of marks.sort((a, b) => a.len - b.len)) {
      const same = merged.find((k) => k.i === m.i && k.len === m.len);
      if (same) same.cls += " " + m.cls;
      else merged.push({ ...m });
    }
    return merged;
  }

  const clueHTML = (e) => typeMarkHTML(e) + boldHTML(e, markUp(clueText(e), clueMarks(e), italicsOf(e), false, breaksOf(e))) + enumHTML(e);

  // One dot per checking square (one this entry shares with a crossing entry), in order, filled when the square
  // has a letter. Unchecked squares get no dot: no crossing answer will ever fill them.
  function checkerDots(e) {
    const dots = walkCells(e)
      .filter((c) => c && crossed(c))
      .map((c) => `<i class="${c.letter ? "on" : ""}"></i>`);
    if (!dots.length) return "";
    const got = dots.filter((d) => d.includes("on")).length;
    const label = `${got} of ${dots.length} crossing letters filled`;
    return `<span class="dots" title="${label}" aria-label="${label}" role="img">` +
      dots.join("") + "</span>";
  }

  // A linked answer's light the page prints nothing for, not even "See 14": its row says whose answer it is part of.
  const silentPartner = (e) => {
    if (!e.clue.missing || e.clue.text || e.clue.redacted || e.clue.unsourced) return "";
    const heads = S.entries.filter((h) => (h.group || []).includes(entryId(e)) && !(h.selfClued || []).includes(entryId(e)))
      .map(spokenName);
    return `<span class="muted">Part of ${esc([...new Set(heads)].join(" and of "))} (nothing is printed here)</span>`;
  };

  // What a clue printed under a wrong number says of the light it is for.
  const misnumberedHTML = (e) => (e.printedNumber && !e.vid
    ? ` <span class="muted misnumbered">(a misprint: this clue is for ${e.number} ${e.direction})</span>` : "");

  export function refreshClues() {
    const curE = currentEntry(), lit = curE ? clueKeys(curE) : [];
    S.entries.forEach((e) => {
      const li = $("clue-" + entryId(e));
      if (!li) return;
      const holder = holderOf(e);
      const solved = isEntrySolved(e);
      const lines = e.clue.lines && linesHTML(e);
      li.classList.toggle("bare", lines === "" || (!!e.unnumbered && !clueText(e) && !lines));
      li.querySelector(".clue-text").innerHTML = (e.offGrid && e.vid ? `<span class="muted">Answer ${e.nth} to the same clue</span>`
        : lines || (holder === e ? clueHTML(e) : silentPartner(e) || plainClueHTML(e)))
        + (e.route ? ` <span class="route">(${esc(e.route)})</span>` : "") + misnumberedHTML(e)
        + (solved && holder === e ? hiddenLetterHTML(e) : "");
      // A block prints one count for its lights, after the last line.
      const block = !e.vid && S.entries.find((o) => (o.block || []).includes(entryId(e))), count = block && li.querySelector(".clue-enum");
      if (count && block.block.at(-1) === entryId(e)) count.textContent = ` (${block.block.map((id) => S.byId[id].clue.enumeration).join(",")})`;
      else if (count) count.remove();
      // A finished clue needs no dots.
      li.querySelector(".checkers").innerHTML = (solved || S.jigsaw) ? "" : checkerDots(e);
      const box = e.offGrid && li.querySelector(".offgrid-answer");
      if (box) {
        if (box.value !== e.typed) box.value = e.typed;
        box.readOnly = solved;
      }
      li.classList.toggle("active", lit.length > 0 && clueKeys(e).some((k) => lit.includes(k)));
      li.classList.toggle("solved", solved);
      // The gold star must be right on every render, including a fresh boot that never ran celebrateSolve().
      li.classList.toggle("no-hints", solved && noHintsSolve(e));
    });
    renderHiddenMessage();
    keepActiveClueInView();
  }

  // The wide layout (web/app.css, "wide screens") gives each clue list its own scrollbar. Scroll only that box,
  // never the page; does nothing where the list does not scroll.
  function keepActiveClueInView() {
    const li = document.querySelector && document.querySelector(".clue-list li.active");
    const box = li && li.closest && li.closest(".clue-list");
    if (!box || box.scrollHeight <= box.clientHeight + 1) return;
    scrollWithin(box, li);
  }

  // A hidden-letter device (tools/hidden_messages.py): the letter a clue's wordplay adds, omits or misprints.
  // Shown only once the clue is solved, since it narrows the answer.
  const HIDDEN_KIND = { extra: "extra letter", omitted: "omitted letter",
    misprint: "misprint, corrected", clue: "letter from the clue",
    spare: "letters struck out of the clue" };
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

  // The phrase the hidden letters spell (P.messages), built under the grid one letter per solved clue. Spaces and
  // hyphens show from the start so the solver sees the phrase's shape.
  function renderHiddenMessage() {
    const el = $("hidden-message");
    if (!el) return;
    const msgs = (S.P && S.P.messages) || [];
    el.classList.toggle("hidden", !msgs.length || paperHides());
    el.innerHTML = msgs.map((m) => {
      // `from`: the clue the phrase starts at, read on round to the one before it.
      const start = Math.max(0, S.entries.findIndex((e) => entryId(e) === m.from));
      const givers = [...S.entries.slice(start), ...S.entries.slice(0, start)].filter((e) => holderOf(e) === e
        && (!m.direction || e.direction === m.direction)
        && [].concat(m.kind).includes((hiddenLetterOf(e) || {}).kind));
      // A message of several kinds reads both letters of a misprint.
      const paired = (e) => Array.isArray(m.kind) && hiddenLetterOf(e).kind === "misprint";
      const letterOf = (e) => {
        const h = hiddenLetterOf(e);
        return paired(e) ? h.printed + h.letter : m.printed ? h.printed : h.letter;
      };
      const phrase = m.text.replace(/[^A-Z]/g, "");
      // A giver's letter may be a whole name (ETA): it fills one slot per letter.
      const cells = (e) => [...(letterOf(e) || "")];
      const solved = givers.filter(isEntrySolved);
      // Unordered letters fill left to right as they come; ordered ones take their own clue's place.
      const queue = m.order === "unordered" ? solved.flatMap(cells) : null;
      let read = 0;
      const ordered = queue ? null : givers.flatMap((e) => {
        const cs = cells(e);
        // ... whichever way round the phrase has them.
        if (paired(e) && cs[0] !== phrase[read]) cs.reverse();
        read += cs.length;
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
