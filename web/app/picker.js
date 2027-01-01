import { S } from "./state.js";
import { $, isTouchPrimary } from "./dom.js";
import { esc, puzzleDate } from "./text.js";
import { arrived, beacon } from "./count.js";
import { store } from "./store.js";
import { entryId, fits, fitsGrid, fullAt, offGridEntries, partOf, savedSquare, squareOf, unheld } from "./entry.js";
import { BY_ID, DATE_NUMBERED, displayNumber, INDEX, isDateNumbered } from "./ids.js";
import { listFull, loadAllNow, loadAllSoon, loadForQuery, loadPuzzle, loadStartedPuzzles } from "./index.js";
import { savedProgress } from "./progress.js";
import { onPaper } from "./paper.js";
import { stopScan } from "./sync.js";
import { focusKbd } from "./typing.js";
import { setHTML } from "./redraw.js";
import { toggleStats } from "./stats.js";
import {
  difficultyBadge, hasTag, hintsBadge, JOY, joyBadge, puzzleHas, rowCheckable, seriesBadge, seriesName, setterFansBadge, sourceBadge, tagBadges
} from "./badges.js";
import { at, openPuzzle } from "./open.js";
import { isOffline, offlineFiles, offlineHas, offlineList, offlineRefresh, probeNet } from "./offline.js";

  // What the picker lists by default: the newest RECENT_ROWS annotated puzzles, plus whatever the solver has open
  // or has left unfinished. An unannotated puzzle has no hints of ours, which is what the site is for.
  //
  // A query searches every puzzle, annotated or not; the archive page lists them all; and ?p=<id> opens any of
  // them.
  const RECENT_ROWS = 12;
  // Whether a puzzle is finished, computed by holding the saved letters against the solutions. A stored `done`
  // flag would be a second copy that sync/merge.js would have to merge.
  //
  // The `!filled` test comes first because solutions are fetched only for puzzles with letters saved
  // (loadStartedPuzzles). Filled but wrong reads as unfinished: saying so is the check buttons' job.
  const ANY = "?";
  export function pickerStatus(p) {
    const id = p.reprintOf || p.id;
    const prog = savedProgress()[id];
    const puz = window.CRYPTIC_PUZZLES[id];
    const letters = (prog && (!puz || fitsGrid(prog, puz)) && prog.letters) || {};
    const filled = Object.keys(letters).filter((k) => !k.endsWith("-offgrid")).length;
    if (!filled || !puz) return { filled, total: 0, done: false };
    const want = {};   // "x,y" -> the letter that belongs there, ANY where only an unheld light covers it
    puz.entries.forEach((e) => {
      for (let i = 0; i < e.length; i++) {
        const k = squareOf(e, i);
        want[k] = unheld(e) ? want[k] || ANY : e.solution ? partOf(e, i) : null;
      }
    });
    // Squares only an unclued light covers are in the grid too. Printed ones are given and never saved.
    (puz.unclued || []).forEach((u) => u.cells.forEach(({ x, y }, i) => {
      const k = x + "," + y;
      if (!want[k]) want[k] = u.solution ? partOf(u, i) : null;
    }));
    (puz.printed || []).forEach(({ x, y }) => { delete want[x + "," + y]; });
    const squares = Object.keys(want);
    // letters[k] is "A" or "A!": a revealed letter still counts as done.
    const done = squares.length > 0 && !onPaper(id)
      && squares.every((k) => want[k] === "" ? !letters[k] : want[k] && letters[k] && (want[k] === ANY || fits(savedSquare(letters[k]).l, want[k], fullAt(puz, k), puz)))
      // An off-grid clue's whole answer is one value, under its entry id.
      && offGridEntries(puz).every((e) => e.solution && (letters[entryId(e)] || "").replace("!", "") === e.solution);
    return { filled, total: squares.length, done };
  }
  // The half of a puzzle's search text that comes from its index row. Kept until the list grows (resetListCaches),
  // because building it for every puzzle on every keystroke takes tens of ms.
  // An array in step with pickerPuzzles(), not a table by id: at a hundred thousand puzzles the lookups cost more
  // than the matching.
  let staticHays = [];
  function pickerStaticHay(p) {
    const dd = puzzleDate(p);
    // Both spellings of the number, "30074" and the "30,074" the site prints. What the row shows must match: the
    // weekday, and the series name on its chip as well as its key.
    const series = p.series || "cryptic";
    return [p.number, String(p.number).replace(/(\d)(\d{3})$/, "$1,$2"),
      displayNumber(p), displayNumber(p).replace(/,/g, ""), p.setter, dd.iso, dd.words, dd.day,
      series, seriesName(series),
      p.difficulty ? p.difficulty.band : "", p.joy || "",
      ...(p.tags || []).map((k) => ((INDEX.tags || {})[k] || {}).label || "")].join(" ").toLowerCase();
  }
  // "solved" and "started" are searchable too. They change while the page is open, so they are added here and not
  // cached above, and only for puzzles with letters saved.
  function pickerHaystack(p, i, saves) {
    if (!saves[p.reprintOf || p.id]) return staticHays[i] || (staticHays[i] = pickerStaticHay(p));
    const st = pickerStatus(p);
    return pickerStaticHay(p) + " " + STATUS_WORDS[st.done ? 0 : 1] + " " + STATUS_WORDS[st.done ? 2 : 3];
  }
  const STATUS_WORDS = ["solved", "started", "done", "unfinished"];
  // What the panel offers as you type: setters, weekdays and the two status filters. Papers and bands have menus.
  // Numbers are left out: they would bury every word. Built from the index, so a suggested setter always has a
  // row.
  //
  // Nothing until two letters are in: the whole list on an empty box would bury the panel on a phone.
  //
  // Chips, not the input's list= attribute: a datalist popup is native UI that no CSS can place.
  const PICKER_SUGGEST_MIN = 2;
  let pickerTerms = null;
  function pickerSuggestTerms(q) {
    if (q.length < PICKER_SUGGEST_MIN) return [];
    if (pickerTerms === null) {
      const seen = { solved: 1, unfinished: 1 };
      INDEX.puzzles.forEach((p) => {
        [p.setter, puzzleDate(p).day].forEach((t) => { if (t) seen[t] = 1; });
      });
      pickerTerms = Object.keys(seen).sort((a, b) => a.localeCompare(b));
    }
    return pickerTerms.filter((t) => t.toLowerCase().includes(q));
  }

  // head-live's per-paper, band, enjoyment and tag counts while only the newest rows are here (a progressive
  // boot); null once every row is.
  function headCounts() {
    return (INDEX.partial && INDEX.idx && INDEX.idx.live && INDEX.idx.live.counts) || null;
  }
  let pickerBands = null;
  function pickerBandList() {
    if (pickerBands) return pickerBands;
    const at = {};
    if (headCounts()) Object.keys(headCounts().bands || {}).forEach((b) => { at[b] = Infinity; });
    INDEX.puzzles.forEach((p) => {
      const d = p.difficulty;
      if (!d || !d.band || d.percentile === null || d.percentile === undefined) return;
      if (at[d.band] === undefined || d.percentile < at[d.band]) at[d.band] = d.percentile;
    });
    pickerBands = Object.keys(at).sort((a, b) => at[a] - at[b]).map((b) => b.toLowerCase());
    return pickerBands;
  }

  // The menus under the search box.
  //
  // Papers are grouped by the index's `groups` table, which is tools/series.py's `group` (the publisher unless a
  // series says otherwise). A group with two or more series gets an "All" option at its head; the single-series
  // ones share one group. Biggest first at every level; the notify list takes the same order.
  //
  // An option's value is the comma-joined series keys it stands for. The filter matches keys, never names: "times"
  // is inside "times quick" and "sunday times".
  const titleCase = (s) => s.replace(/(^|\s)\S/g, (c) => c.toUpperCase());
  // What the picker searches: every listed puzzle and a row per reprint, which is the original's row under the
  // reprinting paper's series, number, date and id, and opens the original. Both lists are newest-first, so the
  // reprints merge in by date.
  let pickable = null;
  function pickerPuzzles() {
    if (pickable) return pickable;
    // A book's reprint row carries the book's year instead of a date.
    const reprints = (INDEX.reprints || []).filter((r) => BY_ID[r.reprintOf])
      .map((r) => {
        const row = Object.assign({}, BY_ID[r.reprintOf], {
          id: r.id, series: r.series, number: r.number, name: r.name, reprintOf: r.reprintOf });
        delete row.date; delete row.year;
        if (r.date !== undefined) row.date = r.date;
        if (r.year !== undefined) row.year = r.year;
        return row;
      });
    // The index's order: newest day (a year is its 1 January), then highest number.
    const day = (p) => p.date || (p.year !== undefined ? `${p.year}-01-01` : "");
    const before = (r, p) => day(r) > day(p) || (day(r) === day(p) && r.number > p.number);
    pickable = [];
    let i = 0;
    INDEX.puzzles.forEach((p) => {
      while (i < reprints.length && before(reprints[i], p)) pickable.push(reprints[i++]);
      pickable.push(p);
    });
    pickable.push(...reprints.slice(i));
    return pickable;
  }
  export function paperGroups() {
    const papers = INDEX.groups || {};
    const n = {};
    if (headCounts()) {
      // Only the newest rows are here: the head says how many each paper has.
      Object.assign(n, headCounts().series);
      (INDEX.reprints || []).forEach((r) => { n[r.series] = (n[r.series] || 0) + 1; });
    } else {
      pickerPuzzles().forEach((p) => { const s = p.series || "cryptic"; n[s] = (n[s] || 0) + 1; });
    }
    const size = (keys) => keys.reduce((t, s) => t + n[s], 0);
    const biggest = (a, b) => size(b) - size(a);
    const byPub = {};
    Object.keys(n).forEach((s) => { (byPub[papers[s] || ""] = byPub[papers[s] || ""] || []).push(s); });
    const multi = Object.keys(byPub).filter((pub) => pub && byPub[pub].length > 1)
      .map((pub) => byPub[pub].sort((a, b) => n[b] - n[a]))
      .sort(biggest);
    const single = Object.keys(n).filter((s) => !multi.some((g) => g.includes(s)))
      .sort((a, b) => n[b] - n[a]);
    return { papers, n, size, multi, single };
  }
  let paperMenu = null;
  function paperMenuHTML() {
    if (paperMenu !== null) return paperMenu;
    const { papers, size, multi, single } = paperGroups();
    const opt = (keys, label) => `<option value="${keys.join(",")}">${esc(label)} (${
      size(keys).toLocaleString("en-GB")})</option>`;
    const seriesOpt = (s) => opt([s], titleCase(seriesName(s)));
    paperMenu = `<option value="">Paper</option>`
      + multi.map((g) => `<optgroup label="${esc(papers[g[0]])}">`
        + opt(g, "All " + papers[g[0]]) + g.map(seriesOpt).join("") + "</optgroup>").join("")
      + (single.length ? `<optgroup label="${multi.length ? "Other papers" : "Papers"}">`
        + single.map(seriesOpt).join("") + "</optgroup>" : "");
    return paperMenu;
  }
  // The list grew: every memo above was made from the shorter one.
  export function resetListCaches() {
    staticHays = [];
    pickerTerms = null;
    pickerBands = null;
    pickable = null;
    paperMenu = null;
    joyMenu = null;
    tagMenu = null;
  }
  function bandMenuHTML() {
    return `<option value="">Difficulty</option>`
      + pickerBandList().map((b) => `<option value="${esc(b)}">${esc(titleCase(b))}</option>`).join("");
  }
  // Only the words some listed puzzle carries.
  let joyMenu = null;
  function joyMenuHTML() {
    if (joyMenu !== null) return joyMenu;
    const counted = (headCounts() || {}).joy || {};
    return joyMenu = `<option value="">Enjoyment</option>`
      + Object.keys(JOY).filter((j) => counted[j] > 0 || INDEX.puzzles.some((p) => p.joy === j))
        .map((j) => `<option value="${j}">${titleCase(j)}</option>`).join("");
  }
  // Only the tags some listed puzzle carries, in the index's order. Each reads as its /showcase/ heading does
  // (tools/showcase.py feature_spec): the label with a capital first letter.
  let tagMenu = null;
  function tagMenuHTML() {
    if (tagMenu !== null) return tagMenu;
    const info = INDEX.tags || {};
    const counted = headCounts() ? headCounts().tags || {} : null;
    const used = Object.keys(info).filter((t) => (counted ? counted[t] > 0 : false) || INDEX.puzzles.some((p) => hasTag(p, t)));
    const name = (s) => s[0].toUpperCase() + s.slice(1);
    return tagMenu = `<option value="">Feature</option>`
      + used.map((t) => `<option value="${esc(t)}">${esc(name(info[t].label))}</option>`).join("");
  }
  // The rows the menus allow, or null when all say "all".
  const PICKER_MENUS = ["picker-paper", "picker-band", "picker-joy", "picker-tag"];
  function pickerFilter() {
    const paper = ($("picker-paper") || {}).value || "";
    const band = ($("picker-band") || {}).value || "";
    const joy = ($("picker-joy") || {}).value || "";
    const tag = ($("picker-tag") || {}).value || "";
    if (!paper && !band && !joy && !tag) return null;
    const keys = new Set(paper.split(","));
    return (p) => (!paper || keys.has(p.series || "cryptic"))
      && (!band || (!!p.difficulty && String(p.difficulty.band).toLowerCase() === band))
      && (!joy || p.joy === joy)
      && (!tag || hasTag(p, tag));
  }

  function pickerRows(q) {
    // Every term has to match somewhere, so "imogen 2026" narrows. A menu that is set is a query too.
    const terms = q.split(/\s+/).filter(Boolean);
    const keep = pickerFilter();
    // Offline, the list is the saved puzzles only.
    const heldOnly = offlineList();
    if (heldOnly && !terms.length && !keep) return pickerPuzzles().filter((p) => !p.reprintOf && heldOnly(p));
    if (terms.length || keep) {
      // A digits-only term has to start where a number starts: 3,368 is inside 23,368 but is not that puzzle.
      // Typing "233" still finds 23,368. Any other term matches anywhere.
      const matchers = terms.map((t) => (/^\d+$/.test(t)
        ? new RegExp("(^|[^\\d])" + t) : null));
      const saves = savedProgress();
      // Only a term inside a status word can match a saved puzzle by its status and not its fixed text (no term
      // holds a space). Without one, no row is asked whether it is saved.
      const byStatus = terms.some((t) => STATUS_WORDS.some((w) => w.includes(t)));
      const hits = pickerPuzzles().filter((p, i) => {
        if (keep && !keep(p)) return false;
        if (heldOnly && !heldOnly(p)) return false;
        const hay = byStatus ? pickerHaystack(p, i, saves) : staticHays[i] || (staticHays[i] = pickerStaticHay(p));
        // includes first: it is the cheap test, and most rows fail it.
        for (let n = 0; n < terms.length; n++) {
          if (!hay.includes(terms[n]) || (matchers[n] && !matchers[n].test(hay))) return false;
        }
        return true;
      });
      // Annotated first, and the index's order within each half. Otherwise a series with no dates, such as the
      // books, sorts by number and its annotated puzzles sit deep in the list.
      return hits.filter((p) => p.annotated).concat(hits.filter((p) => !p.annotated));
    }
    // INDEX.puzzles is newest-first. The open and unfinished puzzles don't count against the cap. Both are known
    // by id before the walk, so it stops once it has RECENT_ROWS and has passed every one of them.
    //
    // Only ids the index knows: the stop needs the set to empty, and progress saved for a puzzle no longer listed
    // would hold the walk open to the last row.
    const want = new Set();
    if (S.P && BY_ID[S.P.id]) want.add(S.P.id);
    Object.keys(savedProgress()).forEach((id) => {
      if (BY_ID[id] && !pickerStatus(BY_ID[id]).done) want.add(id);
    });
    const out = [];
    let recent = 0;
    for (const p of INDEX.puzzles) {
      if (want.has(p.id)) { want.delete(p.id); out.push(p); }
      else if (p.annotated && recent < RECENT_ROWS) { recent += 1; out.push(p); }
      if (recent >= RECENT_ROWS && !want.size) break;
    }
    return out;
  }

  // One row of the list.
  function pickerRow(p) {
    const li = document.createElement("li");
    const opens = p.reprintOf || p.id;
    if (S.P && opens === S.P.id) li.className = "current";
    const st = pickerStatus(p);
    const held = offlineHas(p);
    if (held === false) li.className = (li.className + " no-offline").trim();
    const dd = puzzleDate(p);
    // Abbreviated because the row is tight.
    const d = dd.short ? `${dd.short} ${dd.shortWords}` : dd.shortWords;
    // A date-keyed paper prints no number, so its title slot names the paper ("Canberra Times"), as hub_row in
    // tools/page_lists.py does.
    const title = isDateNumbered(p) ? DATE_NUMBERED[p.series] : displayNumber(p);
    const btn = document.createElement("button");
    // The badges render on their own second line (.p-tags in web/shared.css). Progress sits with them: joined to
    // the date, which does not wrap, it would push everything else off the line.
    btn.innerHTML = `<span class="p-num" data-number="${p.number}">${title}</span>
        <span class="p-meta">${d}</span>
        <span class="p-tags">${seriesBadge(p)}${difficultyBadge(p)}${joyBadge(p)}${setterFansBadge(p)}${hintsBadge(puzzleHas(p.annotated, p.blog, rowCheckable(p)), p.blog)}${sourceBadge(p)}${tagBadges(p)}
          ${!st.filled ? ""
            : st.done ? `<span class="p-prog done" title="Every square filled in and correct">solved ✓</span>`
            : `<span class="p-prog">${st.filled}${st.total ? "/" + st.total : ""} letters filled</span>`}${held ? `<span class="p-prog">saved offline</span>` : ""}</span>`;
    // The row is one button, so a rating badge cannot be an <a> inside it: a tap on the badge goes to the page
    // explaining it.
    btn.onclick = (ev) => {
      const rating = ev && ev.target && ev.target.closest && ev.target.closest(".badge.diff, .badge.joy, .badge.unrated");
      if (rating) {
        if (/\bunrated\b/.test(rating.className)) { location.href = at("difficulty/") + "#unrated"; return; }
        location.href = at((/\bjoy\b/.test(rating.className) ? "enjoyment/" : "difficulty/") + encodeURIComponent(String(rating.textContent).trim().toLowerCase()) + "/");
        return;
      }
      if (held === false) {
        setHTML($("picker-note"), "You’re offline and that puzzle isn’t saved on this device. Puzzles marked “saved offline” will open.");
        return;
      }
      // Closed only once the puzzle is really there: a file that cannot be fetched must say so, not close the
      // picker on the puzzle already open.
      setHTML($("picker-note"), "Opening…");
      loadPuzzle(opens, () => {
        if (!window.CRYPTIC_PUZZLES[opens]) {
          setHTML($("picker-note"), isOffline()
            ? "You’re offline and that puzzle isn’t saved on this device. Puzzles marked “saved offline” will open."
            : "Couldn’t open that puzzle: the site didn’t answer. Check your connection and tap it again.");
          return;
        }
        openPuzzle(opens); togglePicker(false);
      });
    };
    li.appendChild(btn);
    return li;
  }

  // How many rows go in at first, and how many more each time the bottom comes into view. A search can match
  // thousands, too many to build on one tap.
  const PICKER_CHUNK = 24;
  // The observer watching the last row drawn, or null. One at a time.
  let pickerWatch = null;

  export function renderPicker() {
    const ul = $("picker-list");
    ul.innerHTML = "";
    const q = (($("picker-search") || {}).value || "").trim().toLowerCase();
    // Completions for the word being typed. Tapping one adds its words to the box, and tapping it again takes them
    // out; aria-pressed marks the ones in. Matched lower-cased, because the query is.
    const picked = q.split(/\s+/).filter(Boolean);
    const wordsOf = (w) => w.toLowerCase().split(/\s+/).filter(Boolean);
    const isOn = (w) => wordsOf(w).every((x) => picked.indexOf(x) >= 0);
    const suggest = pickerSuggestTerms(q);
    setHTML($("picker-filters"), suggest.length
      ? `<span class="muted small-note">Matching</span>` + suggest.map((w, i) =>
        `<button type="button" id="ps-${i}" class="badge term" aria-pressed="${isOn(w)}">${esc(w)}</button>`).join("")
      : "");
    suggest.forEach((w, i) => {
      const el = $("ps-" + i);
      if (!el) return;
      el.onclick = () => {
        const mine = wordsOf(w);
        $("picker-search").value = (isOn(w) ? picked.filter((x) => mine.indexOf(x) < 0)
          : picked.concat(mine.filter((x) => picked.indexOf(x) < 0))).join(" ");
        renderPicker();
      };
    });
    PICKER_MENUS.forEach((id) => $(id).classList.toggle("on", !!$(id).value));
    // A chosen feature says what it means.
    const tagInfo = (INDEX.tags || {})[($("picker-tag") || {}).value || ""];
    const offlineNow = !!offlineList();
    // Offline the plain list is every saved puzzle, and the older ones' rows are not among the newest that the
    // boot starts with: they come off the device (sw.js holds them), and this draws again.
    if (offlineNow && !listFull()) loadAllNow();
    setHTML($("picker-note"), offlineNow
      ? `You’re offline: these are the ${offlineFiles.size} puzzle${offlineFiles.size === 1 ? "" : "s"} saved on this device.`
      : tagInfo ? esc(tagInfo.blurb) : "");
    const filtered = !!(q || pickerFilter());
    const rows = pickerRows(q);
    if (pickerWatch) { pickerWatch.disconnect(); pickerWatch = null; }
    let drawn = 0;
    // "More below" is about scrolling and "don't match" is about searching, so they are counted apart: a matching
    // puzzle not drawn yet must not be said not to match.
    const sayRest = () => {
      const unmatched = pickerPuzzles().length - rows.length;
      const below = rows.length - drawn;
      const bits = [];
      if (below) bits.push(`${below} more match${below > 1 ? "es" : ""} — keep scrolling.`);
      if (offlineNow) bits.push("The rest open once you’re back online.");
      else if (unmatched) bits.push(filtered
        ? `${unmatched} other puzzle${unmatched > 1 ? "s" : ""} don’t match.`
        : `${unmatched} more — search by puzzle number, setter (the puzzle’s author) or day, type “solved” in the search box to see the ones you finished, or `
          + `<a href="${at("puzzles/")}">browse the whole archive</a>.`);
      setHTML($("picker-more"), bits.join(" "));
    };
    if (!rows.length) {
      const li = document.createElement("li");
      li.className = "picker-empty";
      li.innerHTML = `<span class="muted">${offlineNow && !filtered ? "No puzzles are saved on this device yet."
        : `Nothing matches${q ? ` “${esc(q)}”` : ""}.`}</span>`;
      ul.appendChild(li);
      sayRest();
      return;
    }
    // Without an IntersectionObserver nothing says the bottom has been reached, so the whole list goes in at once.
    const chunk = typeof IntersectionObserver === "function" ? PICKER_CHUNK : rows.length;
    const drawMore = () => {
      const upto = Math.min(rows.length, drawn + chunk);
      while (drawn < upto) ul.appendChild(pickerRow(rows[drawn++]));
      sayRest();
      if (pickerWatch) { pickerWatch.disconnect(); pickerWatch = null; }
      if (drawn >= rows.length) return;
      // The last row is watched, not a sentinel node: a sentinel would be a child of #picker-list that is not a
      // puzzle, and Enter on the search box takes children[0].
      //
      // rootMargin builds the next chunk before the scroll reaches the end. The root must be the panel, which is
      // the scroller (.panel in web/app.css): with the default root, the panel would clip the margin away.
      pickerWatch = new IntersectionObserver((seen) => {
        if (seen.some((r) => r.isIntersecting)) { loadAllNow(); drawMore(); }
      }, { root: $("picker-panel"), rootMargin: "400px" });
      pickerWatch.observe(ul.children[ul.children.length - 1]);
    };
    drawMore();
  }
  // The panels share one slot (.panel in web/app.css), so two open at once would overlap. Every opener goes
  // through showPanel, which closes the others.
  const PANELS = ["sync-panel", "notify-panel", "picker-panel", "fb-panel", "stats-panel"];
  function closePanel(id) {
    // The scanner holds the camera, so closing the sync panel by any route has to release it.
    if (id === "sync-panel") stopScan();
    $(id).classList.add("hidden");
  }
  // Returns whether the panel ended up open, which is the caller's cue to fill it in.
  export function showPanel(id, show) {
    const want = (show === undefined) ? $(id).classList.contains("hidden") : show;
    if (!want) { closePanel(id); return false; }
    PANELS.forEach((other) => { if (other !== id) closePanel(other); });
    $(id).classList.remove("hidden");
    return true;
  }

  // The home-screen app's Puzzles and Stats tabs are pages: each has its own hash (#picker, #stats), pushed when
  // it opens or closes so the back gesture walks between them, and applied again on popstate/hashchange. Browser
  // tabs touch no history.
  export const isAppMode = () => !!(document.documentElement && document.documentElement.classList &&
    document.documentElement.classList.contains("standalone"));
  const tabHash = () => !$("picker-panel").classList.contains("hidden") ? "#picker"
    : !$("stats-panel").classList.contains("hidden") ? "#stats" : "";
  let applyingRoute = false;
  export function syncRoute() {
    const h = window.history;
    if (applyingRoute || !isAppMode() || !h || !h.pushState) return;
    const want = tabHash();
    if (want === (location.hash || "")) return;
    try { h.pushState(null, "", location.pathname + location.search + want); } catch (e) { /* no history */ }
  }
  function applyRoute() {
    if (!isAppMode()) return;
    applyingRoute = true;
    try {
      const h = location.hash || "";
      if (h === "#picker") togglePicker(true);
      else if (h === "#stats") toggleStats(true);
      else { showPanel("picker-panel", false); showPanel("stats-panel", false); }
    } finally { applyingRoute = false; }
  }

  function togglePicker(show) {
    const open = togglePickerPanel(show);
    syncRoute();
    return open;
  }
  function togglePickerPanel(show) {
    const el = $("picker-panel");
    const want = showPanel("picker-panel", show);
    // The search box starts empty, but the menus keep what they were last set to, for someone working through one
    // paper at one difficulty. renderPicker rings the ones that are set. A value the rebuilt menu no longer offers
    // falls back to "", each menu's "all".
    const box = $("picker-search");
    if (want) {
      // The panel keeps its scroll while closed, so put it back at the top.
      el.scrollTop = 0;
      if (box) { box.value = ""; }
      const kept = store.get("ct:picker", null) || {};
      setHTML($("picker-paper"), paperMenuHTML());
      setHTML($("picker-band"), bandMenuHTML());
      setHTML($("picker-joy"), joyMenuHTML());
      setHTML($("picker-tag"), tagMenuHTML());
      $("picker-paper").value = kept.paper || "";
      $("picker-band").value = kept.band || "";
      $("picker-joy").value = kept.joy || "";
      $("picker-tag").value = kept.tag || "";
      renderPicker();
      offlineRefresh(() => { if (!el.classList.contains("hidden")) renderPicker(); });
      probeNet();
      // The progress numbers need the answers, and a sync pull may have brought progress on a puzzle never fetched
      // here.
      loadStartedPuzzles(() => {
        if (!el.classList.contains("hidden")) renderPicker();
      });
      // For a keyboard user only: on a touch device the focus raises the soft keyboard over the list.
      if (box && box.focus && !isTouchPrimary()) box.focus();
      loadAllSoon();
    }
    return want;
  }

  // The picker's button, and the address that opens a panel.
  export function bindPicker() {
    $("btn-picker").onclick = () => { if (togglePicker()) beacon("picker"); };
    $("btn-picker-close").onclick = () => togglePicker(false);
    // The first-visit box's way to a gentler puzzle: the same panel with its Difficulty menu set.
    const easier = $("easier-open");
    if (easier) easier.onclick = () => {
      store.set("ct:picker", { band: "gentle" });
      togglePicker(true);
      loadForQuery("");
      beacon("picker");
      arrived("easy");
    };
    // The home-screen app's Puzzles tab (appnav.js) links to #picker from pages that are not the app.
    if (location.hash === "#picker") togglePicker(true);
    window.addEventListener("popstate", applyRoute);
    window.addEventListener("hashchange", applyRoute);
  }

  // The search box and the menus over the list.
  export function bindPickerSearch() {
    // Enter takes the top row. The global key handler ignores inputs, so Escape has to be handled here.
    // Rows the list does not hold yet are asked for as the query needs them (loadForQuery).
    $("picker-search").addEventListener("input", () => {
      renderPicker();
      loadForQuery(($("picker-search").value || "").trim().toLowerCase());
    });
    $("picker-search").addEventListener("focus", loadAllSoon);
    PICKER_MENUS.forEach((id) => {
      $(id).addEventListener("focus", loadAllNow);
      $(id).addEventListener("mousedown", loadAllNow);
    });
    const keepMenus = () => {
      store.set("ct:picker", { paper: $("picker-paper").value || "", band: $("picker-band").value || "",
                               joy: $("picker-joy").value || "", tag: $("picker-tag").value || "" });
      renderPicker();
      loadForQuery(($("picker-search").value || "").trim().toLowerCase());
    };
    PICKER_MENUS.forEach((id) => $(id).addEventListener("change", keepMenus));
    $("picker-search").addEventListener("keydown", (ev) => {
      if (ev.key === "Escape") { togglePicker(false); focusKbd(); return; }
      if (ev.key !== "Enter") return;
      const first = $("picker-list").children[0];
      const btn = first && first.children[0];
      if (btn && btn.onclick) btn.onclick();
    });
  }
