import { S } from "./state.js";
import { $, isTouchPrimary } from "./dom.js";
import { esc, puzzleDate } from "./text.js";
import { beacon } from "./count.js";
import { store } from "./store.js";
import { entryId, fitsGrid, offGridEntries, squareOf } from "./entry.js";
import { BY_ID, DATE_NUMBERED, displayNumber, INDEX, isDateNumbered } from "./ids.js";
import { listFull, loadAllNow, loadAllSoon, loadForQuery, loadPuzzle, loadStartedPuzzles } from "./index.js";
import { savedProgress } from "./progress.js";
import { onPaper } from "./paper.js";
import { stopScan } from "./sync.js";
import { focusKbd } from "./typing.js";
import { setHTML } from "./redraw.js";
import { toggleStats } from "./stats.js";
import {
  difficultyBadge, hasTag, hintsBadge, JOY, joyBadge, seriesBadge, seriesName, setterFansBadge, sourceBadge, tagBadges
} from "./badges.js";
import { at, openPuzzle } from "./open.js";
import { isOffline, offlineFiles, offlineHas, offlineList, offlineRefresh, probeNet } from "./offline.js";

  // What the picker lists, and why it isn't everything.
  //
  // This is a teaching site, so a puzzle with no hand-written annotations can't
  // do the thing the site is for: you can type letters into it and check them,
  // and that's all. Listing those alongside the taught ones would make the one
  // dialog whose job is "what should I do next" answer mostly with things that
  // won't teach you anything, and the ratio worsens every night, because
  // fetching is daily and annotating is one puzzle per run.
  //
  // Nor is it everything that IS annotated: the answer would be a catalogue you
  // scroll. So the default is the newest RECENT_ROWS, plus
  // whatever the solver has open or has left unfinished.
  //
  // Hidden is not gone. A query searches EVERY puzzle, annotated or not, so
  // typing a number you know still finds it; the archive page lists them all;
  // and ?p=<n> opens any of them. A finished grid drops out of the default list
  // rather than sitting in it forever: it is the one puzzle you have no reason
  // to open next, and "solved" is a search term for the days you do.
  const RECENT_ROWS = 12;
  // "Have I finished this one?" — the question a list of puzzles has to
  // answer before it can answer anything else. It is computed here rather than
  // stored: the saved letters are simply held against the solutions. A stored
  // `done` flag would be a second copy of a fact the data already knows, and
  // sync/merge.js would then have to have an opinion about merging it.
  //
  // The solutions are only fetched for puzzles with letters saved, which is why
  // the `!filled` test comes first: it is also what makes loadStartedPuzzles a
  // short list rather than the whole catalogue.
  //
  // Filled-but-wrong deliberately reads as unfinished rather than as "12 wrong":
  // the check buttons are for that, and a row in the picker is not the place to
  // tell someone their grid is broken.
  export function pickerStatus(p) {
    const id = p.reprintOf || p.id;
    const prog = savedProgress()[id];
    const puz = window.CRYPTIC_PUZZLES[id];
    const letters = (prog && (!puz || fitsGrid(prog, puz)) && prog.letters) || {};
    const filled = Object.keys(letters).filter((k) => !k.endsWith("-offgrid")).length;
    if (!filled || !puz) return { filled, total: 0, done: false };
    const want = {};   // "x,y" -> the letter that belongs there
    puz.entries.forEach((e) => {
      for (let i = 0; i < e.length; i++) want[squareOf(e, i)] = e.solution ? e.solution[i] : null;
    });
    // Squares only an unclued light covers are in the grid too; printed ones are
    // given, never saved, so they are not the solver's to fill.
    (puz.unclued || []).forEach((u) => u.cells.forEach(({ x, y }, i) => {
      const k = x + "," + y;
      if (!want[k]) want[k] = u.solution ? u.solution[i] : null;
    }));
    (puz.printed || []).forEach(({ x, y }) => { delete want[x + "," + y]; });
    const squares = Object.keys(want);
    // letters[k] is "A" or "A!" — a revealed letter still counts as done. You
    // used the escape hatch; the scorebar inside the puzzle is where that costs
    // you something.
    const done = squares.length > 0 && !onPaper(id)
      && squares.every((k) => want[k] && letters[k] && letters[k][0] === want[k])
      // An off-grid clue's whole answer is one value, under its entry id.
      && offGridEntries(puz).every((e) => e.solution && (letters[entryId(e)] || "").replace("!", "") === e.solution);
    return { filled, total: squares.length, done };
  }
  // The half of a puzzle's search text that cannot change while the page is
  // open: every word in it is read off INDEX, which is loaded once and never
  // written to. Built on first use and kept for the life of the page — nothing
  // invalidates it, because nothing can make it wrong.
  //
  // Kept because it is the search: rebuilding one per puzzle in the index on
  // every keystroke and every chip tap would cost tens of ms before a single row
  // was drawn, a quarter of it the `new Date` in puzzleDate.
  // An array beside pickerPuzzles(), read in step with it, not a table by id: at a
  // hundred thousand puzzles the lookups cost more than the matching.
  let staticHays = [];
  function pickerStaticHay(p) {
    const dd = puzzleDate(p);
    // Both spellings of the number: the site writes "No 30,074" everywhere, and
    // a solver copying that in shouldn't get nothing back.
    //
    // The weekday is searchable because the row shows it — showing "Sat" in the
    // row and then not matching "saturday" would be the worse half of the
    // feature. Both the series key and the name on its chip: "cryptic" is what
    // the file is called, "guardian" is what the paper is, and the one the row
    // shows has to be the one that matches.
    const series = p.series || "cryptic";
    return [p.number, String(p.number).replace(/(\d)(\d{3})$/, "$1,$2"),
      displayNumber(p), p.setter, dd.iso, dd.words, dd.day,
      series, seriesName(series),
      p.difficulty ? p.difficulty.band : "", p.joy || "",
      ...(p.tags || []).map((k) => ((INDEX.tags || {})[k] || {}).label || "")].join(" ").toLowerCase();
  }
  // "solved" and "started" are searchable for the same reason the row shows
  // them: "which ones have I already done" is a filter, not just a thing to read
  // off one row at a time. They are the only part of the haystack that moves
  // while the page is open, so they are added here instead of being baked into
  // the cache above — and only for the puzzles that have letters saved, which is
  // a handful, rather than asked of every puzzle in the index.
  function pickerHaystack(p, i, saves) {
    if (!saves[p.reprintOf || p.id]) return staticHays[i] || (staticHays[i] = pickerStaticHay(p));
    const st = pickerStatus(p);
    return pickerStaticHay(p) + " " + STATUS_WORDS[st.done ? 0 : 1] + " " + STATUS_WORDS[st.done ? 2 : 3];
  }
  const STATUS_WORDS = ["solved", "started", "done", "unfinished"];
  // What the panel offers as you type. Only the terms a solver could not be
  // expected to have spelled right from memory — setters and weekdays — plus the
  // two status filters. Papers and bands have menus of their own. Numbers are
  // deliberately absent: there would be too many, burying every word in the
  // list, and a number you can remember you can already type.
  //
  // Built from the index rather than listed, so a setter cannot appear in the
  // suggestions without appearing in the rows, or the other way round.
  //
  // Nothing is offered until two letters are in. The whole list on an empty box
  // buries the panel it is there to search, on an iPhone. Two
  // letters cuts the terms to a handful, and by then the suggestion is
  // about a word already being spelled — which is when a completion is worth
  // anything.
  //
  // Offered as chips, not through the input's list= attribute. A datalist popup
  // is native UI the page cannot place, and no CSS can move it. A chip row is
  // laid out by the panel, so where it appears is decided here and is the same
  // everywhere.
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

  // head-live's per-paper, band, enjoyment and tag counts, while the list is still only
  // the newest rows (a progressive boot); null once every row is here.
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

  // The menus under the search box, built from the index alone.
  //
  // Papers are grouped by index.json's `groups` table, which is tools/series.py's
  // `group` (the publisher unless a series says otherwise, as the Sunday Times
  // says Times): a series added there lands in its group with nothing to edit
  // here. A group with two or more series gets an "All" option at its head;
  // the single-series ones share one group, because a heading over one option
  // is only a longer way to say its name.
  // Biggest first at every level, because how much there is to solve is the
  // useful order when the question is which one to try. The notify list takes
  // the same order, so a paper sits in the same place in both.
  //
  // An option's value is the comma-joined series keys it stands for, so the
  // filter reads a key set straight off the menu and never matches a paper by
  // its name: "times" as a search term is inside "times quick" and "sunday
  // times", and a filter must not be.
  const titleCase = (s) => s.replace(/(^|\s)\S/g, (c) => c.toUpperCase());
  // What the picker searches and files under papers: every listed puzzle and a
  // row per reprint, which is the original's row under the reprinting paper's
  // series, number, date and id, and opens the original. Both lists are
  // newest-first, so the reprints merge in by date and sit among their paper's
  // own puzzles where its print date puts them.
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
  // Only the tags some listed puzzle carries, in the index's order: an option
  // that matches nothing is a dead end. Each reads as its /showcase/ heading
  // does (tools/showcase.feature_spec): the label with a capital first letter.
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
    // Every term has to match somewhere, so "imogen 2026" narrows rather than
    // widens — the useful behaviour when the list is long enough to need a
    // filter at all.
    // A menu set to anything but "all" is a query too, answered the same way.
    const terms = q.split(/\s+/).filter(Boolean);
    const keep = pickerFilter();
    // Offline, the list is what this device can open: the saved puzzles only,
    // newest first, searched and filtered as ever.
    const heldOnly = offlineList();
    if (heldOnly && !terms.length && !keep) return pickerPuzzles().filter((p) => !p.reprintOf && heldOnly(p));
    if (terms.length || keep) {
      // A run of digits is a NUMBER, and a number is not the digits sitting
      // inside a longer one: Globe and Mail 3,368 is inside Guardian cryptic
      // 23,368, so typing the number printed on the page you are looking at
      // would return two unrelated puzzles. A digits-only term has to start where
      // a number starts, which still narrows as you type — "233" opens 23,368 and
      // not 3,368 — and leaves every other term matching anywhere, because
      // "imogen" inside a setter's name is exactly what a search is for.
      const matchers = terms.map((t) => (/^\d+$/.test(t)
        ? new RegExp("(^|[^\\d])" + t) : null));
      const saves = savedProgress();
      // Only a term inside one of a saved puzzle's status words can match those and not its fixed text (no
      // term holds a space, and no digit is in them): without one, no row is asked whether it is saved.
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
      // Taught first, and the index's own order within each half. The default
      // view lists only annotated puzzles, so a filtered view that buries them
      // is the same list making a different promise.
      //
      // A dated series hides the problem: annotating follows fetching, so
      // newest-first already puts the taught ones near the top. A series with
      // no dates gets none of that. The book puzzles are reprints with no
      // publication date, which sorts them below every dated puzzle and orders
      // them among themselves by number — so the annotated ones would sit deep
      // in their own paper's list.
      return hits.filter((p) => p.annotated).concat(hits.filter((p) => !p.annotated));
    }
    // INDEX.puzzles is latest-first, so the cap counts down from today. The two
    // exemptions are the solver's own place and don't count against it.
    //
    // Both exemptions are known BY ID before the walk starts — savedProgress()
    // is the short list of puzzles with letters saved, and P is one puzzle — so
    // the walk stops the moment it has its RECENT_ROWS and has passed every
    // exemption it was looking for, instead of filtering every row to
    // produce a dozen every time the panel is drawn.
    //
    // Restricted to ids the index actually knows, because the stop condition
    // depends on the set emptying: progress saved for a puzzle that has since
    // left the corpus would otherwise hold the walk open to the last row.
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

  // One row. Pulled out of renderPicker so the list can be built a chunk at a
  // time rather than all at once.
  function pickerRow(p) {
    const li = document.createElement("li");
    const opens = p.reprintOf || p.id;
    if (S.P && opens === S.P.id) li.className = "current";
    const st = pickerStatus(p);
    // Offline, the list says which puzzles this device can open.
    const held = offlineHas(p);
    if (held === false) li.className = (li.className + " no-offline").trim();
    const dd = puzzleDate(p);
    // Abbreviated, and the weekday leads. The row is tight — see the note
    // below about the nowrap element shoving the line — and "Sat" in front is
    // read at a glance where a trailing full "Saturday" would just be length.
    const d = dd.short ? `${dd.short} ${dd.shortWords}` : dd.shortWords;
    // The date column carries the date on every row. A date-keyed paper prints
    // no number, so its title slot names the paper instead ("Canberra Times"),
    // as hub_row in build_seo_pages.py does.
    const title = isDateNumbered(p) ? DATE_NUMBERED[p.series] : displayNumber(p);
    const btn = document.createElement("button");
    // Order here is the grid's, not the eye's: the badges are markup-last but
    // render on their own second line (see .p-tags in web/app.css). Progress
    // sits with them because it is a status like they are, and because
    // gluing it onto the date made the one nowrap element in the row long
    // enough to shove everything else off the line.
    btn.innerHTML = `<span class="p-num" data-number="${p.number}">${title}</span>
        <span class="p-meta">${d}</span>
        <span class="p-tags">${seriesBadge(p)}${difficultyBadge(p)}${joyBadge(p)}${setterFansBadge(p)}${hintsBadge(p.annotated, p.blog)}${sourceBadge(p)}${tagBadges(p)}
          ${!st.filled ? ""
            : st.done ? `<span class="p-prog done" title="Every square filled in and correct">solved ✓</span>`
            : `<span class="p-prog">${st.filled}${st.total ? "/" + st.total : ""} letters filled</span>`}${held ? `<span class="p-prog">saved offline</span>` : ""}</span>`;
    // The row is one button, so a rating badge cannot be an <a> inside it; a
    // tap on the badge goes to the page explaining it instead.
    btn.onclick = (ev) => {
      const rating = ev && ev.target && ev.target.closest && ev.target.closest(".badge.diff, .badge.joy");
      if (rating) {
        location.href = at((/\bjoy\b/.test(rating.className) ? "enjoyment/" : "difficulty/") + encodeURIComponent(String(rating.textContent).trim().toLowerCase()) + "/");
        return;
      }
      if (held === false) {
        setHTML($("picker-note"), "You’re offline and that puzzle isn’t saved on this device. Puzzles marked “saved offline” will open.");
        return;
      }
      // The picker closes only once the puzzle is really there. A file that
      // cannot be fetched (offline, a captive network) used to fall through to
      // "open it", find nothing, and close the picker on the puzzle already
      // open, as if the tap had been ignored.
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

  // How many rows go in before the list has to be scrolled, and how many more
  // each time the bottom of it comes into view.
  //
  // A search matches as many puzzles as it matches — the "guardian" chip
  // matches thousands — and building every one of them on the tap that selected
  // the chip would mean parsing and laying out thousands of elements in one go.
  // The eye can see about a dozen.
  //
  // Comfortably more than RECENT_ROWS, so the default list — the newest twelve
  // plus whatever you have open or unfinished — is never a chunked one.
  const PICKER_CHUNK = 24;
  // The observer watching the last row drawn, or null. Exactly one at a time:
  // each render throws away the list the last one was watching.
  let pickerWatch = null;

  export function renderPicker() {
    const ul = $("picker-list");
    ul.innerHTML = "";
    const q = (($("picker-search") || {}).value || "").trim().toLowerCase();
    // Completions for the word being typed. Tapping one ADDS its words to the
    // box and tapping it again takes them out, so it is a way back out as well
    // as in; aria-pressed rings the ones already there. Matched lower-cased,
    // because a setter is offered as "Arachne" and the box is a lower-case query.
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
    // A chosen feature says what it means: choosing it is the asking.
    const tagInfo = (INDEX.tags || {})[($("picker-tag") || {}).value || ""];
    const offlineNow = !!offlineList();
    // Offline the plain list is every saved puzzle, and the older ones' rows are not among the
    // newest that the boot starts with: they come off the device (sw.js holds them), and this draws again.
    if (offlineNow && !listFull()) loadAllNow();
    setHTML($("picker-note"), offlineNow
      ? `You’re offline: these are the ${offlineFiles.size} puzzle${offlineFiles.size === 1 ? "" : "s"} saved on this device.`
      : tagInfo ? esc(tagInfo.blurb) : "");
    const filtered = !!(q || pickerFilter());
    const rows = pickerRows(q);
    // This render is throwing away the list the last observer was watching.
    if (pickerWatch) { pickerWatch.disconnect(); pickerWatch = null; }
    let drawn = 0;
    // The line under the list says two different things and has to keep them
    // apart. "More below" is about scrolling; "don't match" is about searching,
    // and the answer to it is to type something else. Rolling them into one
    // count would tell a solver who can see 24 of thousands of matching puzzles
    // that the undrawn ones "don’t match", which is a lie.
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
    // Without an IntersectionObserver nothing can tell us the bottom has been
    // reached, so the whole list goes in at once — slow on a search that
    // matches thousands, but better than a list that stops short with no way
    // to go on.
    const chunk = typeof IntersectionObserver === "function" ? PICKER_CHUNK : rows.length;
    const drawMore = () => {
      const upto = Math.min(rows.length, drawn + chunk);
      while (drawn < upto) ul.appendChild(pickerRow(rows[drawn++]));
      sayRest();
      if (pickerWatch) { pickerWatch.disconnect(); pickerWatch = null; }
      if (drawn >= rows.length) return;
      // Watching the last row drawn rather than a sentinel node: a sentinel
      // would be a child of #picker-list that is not a puzzle, and everything
      // that reads this list — Enter on the search box takes children[0] —
      // would have to learn about it.
      //
      // rootMargin so the next chunk is built while the bottom row is still a
      // panel-height away, rather than after the scroll has already hit the end.
      //
      // Against the PANEL, not the viewport. The panel is the scroller — see
      // `.panel { max-height: 70vh; overflow: auto }` in web/app.css — and a
      // rootMargin only grows the root's own rectangle: with the default root
      // the margin would be applied to the window and then clipped back by the
      // panel it is inside, so the lookahead would silently be no lookahead and
      // rows would arrive only once the scroll had already stopped on them.
      pickerWatch = new IntersectionObserver((seen) => {
        if (seen.some((r) => r.isIntersecting)) { loadAllNow(); drawMore(); }
      }, { root: $("picker-panel"), rootMargin: "400px" });
      pickerWatch.observe(ul.children[ul.children.length - 1]);
    };
    drawMore();
  }
  // The panels all live in one slot — same corner, same z-index, see .panel in
  // web/app.css — so two open at once is two panels drawn on top of each other,
  // and the DOM order decides which one you see. The picker is last in
  // index.html, so pressing Sync with the picker up opened the sync panel
  // underneath it, and the button would look broken.
  //
  // Opening one therefore closes the others, and every opener goes through
  // here, so no panel can overlap another by forgetting to.
  const PANELS = ["sync-panel", "notify-panel", "picker-panel", "fb-panel", "stats-panel"];
  function closePanel(id) {
    // Whatever the panel was doing to the outside world stops when it goes
    // away. The scanner holds the camera, so a panel closed by another one
    // opening has to release it just as the ✕ does.
    if (id === "sync-panel") stopScan();
    $(id).classList.add("hidden");
  }
  // Returns whether the panel ended up open, which is the caller's cue to fill
  // it in — rendering a panel nobody can see is wasted work.
  export function showPanel(id, show) {
    const want = (show === undefined) ? $(id).classList.contains("hidden") : show;
    if (!want) { closePanel(id); return false; }
    PANELS.forEach((other) => { if (other !== id) closePanel(other); });
    $(id).classList.remove("hidden");
    return true;
  }

  // The home-screen app's Puzzles and Stats tabs are pages: each has its own
  // hash (#picker, #stats), pushed when it opens or closes so the back gesture
  // walks between them, and applied again on popstate/hashchange. Browser tabs
  // keep the panels as they were and touch no history.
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
    // The search box starts empty, but the menus keep what they were last set
    // to: someone working through one paper at one difficulty opens a puzzle,
    // comes back for the next, and should not have to set them again. They are ringed "on" while set (renderPicker), which is what
    // tells a narrowed list from puzzles gone missing. A value the rebuilt menu
    // no longer offers falls back to "", each menu's "all".
    const box = $("picker-search");
    if (want) {
      // A page opens at its top: the panel kept the scroll it had when it was
      // closed, so the list came back already at its end and the next drag up
      // had nowhere to go but the page behind.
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
      // The progress numbers need the answers, and a sync pull may have handed
      // this browser progress on a puzzle whose file it has never fetched.
      loadStartedPuzzles(() => {
        if (!el.classList.contains("hidden")) renderPicker();
      });
      // Focus the search box for a keyboard user only. On a touch device the
      // focus raises the soft keyboard over the list before anyone has chosen
      // to search; tapping the box still focuses it.
      if (box && box.focus && !isTouchPrimary()) box.focus();
      loadAllSoon();
    }
    return want;
  }

  // The picker's button, and the address that opens a panel.
  export function bindPicker() {
    $("btn-picker").onclick = () => { if (togglePicker()) beacon("picker"); };
    $("btn-picker-close").onclick = () => togglePicker(false);
    // #picker opens it, as #stats does the stats: the home-screen app's
    // Puzzles tab (appnav.js) links here from pages that are not the app.
    if (location.hash === "#picker") togglePicker(true);
    window.addEventListener("popstate", applyRoute);
    window.addEventListener("hashchange", applyRoute);
  }

  // The search box and the menus over the list.
  export function bindPickerSearch() {
    // Typing is the whole navigation model once the list outgrows a screen, so
    // the box is focused on open and Enter takes the top row — number in, puzzle
    // open, no mouse. Escape gets you back out; the global key handler ignores
    // inputs, so it has to be handled here.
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
