import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc, localDay } from "./text.js";
import { beacon } from "./count.js";
import { stateKey, store } from "./store.js";
import { buildLeaderOf, entryId, expandEntries, fitsGrid, offGridEntries, squareOf, tag } from "./entry.js";
import { BY_ID, INDEX } from "./ids.js";
import { loadPuzzle } from "./index.js";
import { flushState, isJigsaw, savedProgress, writeState } from "./progress.js";
import { onPaper } from "./paper.js";
import { TYPES } from "./steps.js";
import { lettersCharged } from "./ledger.js";
import { setHTML } from "./redraw.js";
import { cleanSolve, frozenCharge } from "./score.js";
import { fireworksAt } from "./fireworks.js";
import { SERIES_BADGE, seriesChip } from "./badges.js";
import { showPanel, syncRoute } from "./picker.js";
import { at } from "./open.js";
import { offlineHas } from "./offline.js";

  // ---------- stats ----------
  // Everything on the stats panel is read off the saves (one ct:<id> per puzzle
  // started, merged across devices by sync/merge.js) and nothing is written: a
  // stored total is a second copy of what the saves already say, and two
  // devices would disagree about it. The score counts hints, never time, so no
  // figure here is a duration or a speed.
  //
  // A clue counts once every square of it is right in the save, the test the
  // scorebar makes live. It costs its charged rungs (frozenCharge) plus the
  // letters revealed on it, so a cost of 0 is exactly cleanSolve. When it was
  // solved is the latest letterAt stamp on its squares. Its types are its
  // annotation's, else the blog's: what annOf hands the ladder's type rung.
  //
  // Every clue of a loaded puzzle not yet solved is in `open`, the pool the
  // practice link picks from: a puzzle with no save is all open.
  function clueLedger() {
    const clues = [], open = [], totals = {};
    const saves = savedProgress();
    Object.keys(window.CRYPTIC_PUZZLES).forEach((id) => {
      const puz = window.CRYPTIC_PUZZLES[id];
      if (!puz || !puz.entries) return;
      const s = (fitsGrid(saves[id], puz) && saves[id]) || {}, letters = s.letters || {}, stamps = s.letterAt || {};
      const all = expandEntries(puz.entries).concat(offGridEntries(puz));
      const lead = buildLeaderOf(all);
      const legs = {};
      all.forEach((e) => {
        const key = lead[entryId(e)] || entryId(e);
        (legs[key] = legs[key] || []).push(e);
      });
      totals[id] = Object.keys(legs).length;
      // A puzzle on paper has solved nothing yet and offers no clue to
      // practise: its ladder is switched off.
      if (onPaper(id)) return;
      Object.keys(legs).forEach((key) => {
        let at = 0, solved = true;
        legs[key].forEach((e) => {
          if (e.offGrid) {
            const id = entryId(e);
            if (!e.solution || (letters[id] || "").replace("!", "") !== e.solution) solved = false;
            at = Math.max(at, stamps[id] || 0);
            return;
          }
          for (let i = 0; i < e.length; i++) {
            const sq = squareOf(e, i);
            if (!e.solution || !letters[sq] || letters[sq][0] !== e.solution[i]) solved = false;
            at = Math.max(at, stamps[sq] || 0);
          }
        });
        const head = legs[key].find((e) => entryId(e) === key) || legs[key][0];
        const types = ((head.annotation || head.blog || {}).type || []).filter((t) => TYPES[t]);
        if (!solved) {
          // A practice link opens on its clue, which a jigsaw cannot do.
          if (head.solution && types.length && !head.offGrid && !isJigsaw(BY_ID[id])) open.push({ id, ref: tag(head), types, started: !!saves[id] });
          return;
        }
        const hints = frozenCharge(s.solvedWith || {}, legs[key].map(entryId));
        const reveals = lettersCharged(s.lettersRevealed || {}, (s.revealsUsed || {})[key], legs[key]);
        const t = s.timing || {};
        clues.push({ id, key, at: at || t.solvedAt || t.lastAt || s.updated || 0, cost: hints + reveals, types,
                     clean: cleanSolve(hints, reveals) });
      });
    });
    clues.sort((a, b) => a.at - b.at);
    return { clues, open, totals };
  }

  // Ranks go on clean solves and on how few hints the recent ones took, never
  // on volume: a clue that needed hints moves nobody up. The share is of the
  // last RANK_WINDOW clues so the rank says how you solve now, and it can fall.
  // Computed on every draw and never stored.
  const RANK_WINDOW = 50;
  const RANKS = [
    { name: "Novice", clean: 0, low: 0 },
    { name: "Apprentice", clean: 5, low: 0 },
    { name: "Solver", clean: 25, low: 0.3 },
    { name: "Adept", clean: 75, low: 0.45 },
    { name: "Expert", clean: 200, low: 0.6 },
    { name: "Master", clean: 500, low: 0.75 },
    { name: "Setter", clean: 1000, low: 0.85 },
  ];
  // Each is reached on the one solve that first makes its test true, so the
  // walk below knows the date and the clue, and the solve can say so.
  // Milestones never run out: each kind climbs 1, 5, 10, 25, 50, 100, 250, …,
  // and the ladder is ordered by roughly how many clues each takes, a puzzle
  // being about 30 clues and a clean clue about two plain ones, so the next
  // three ahead are always within reach of each other.
  const MILESTONE_KINDS = [
    ["clues", 1, "clue solved", "clues solved", 100],
    ["clean", 1.5, "clue with no hints", "clues with no hints", 10],
    ["puzzles", 30, "puzzle finished", "puzzles finished", 5],
    ["cleanPuzzles", 60, "puzzle with no hints", "puzzles with no hints", 5],
  ];
  const MILESTONES = MILESTONE_KINDS.flatMap(([key, weight, one, many, from]) => {
    const steps = [1];
    for (let d = 1; d * weight <= 1e6; d *= 10) [d, 2.5 * d, 5 * d].forEach((k) => k >= from && k * weight <= 1e6 && steps.push(k));
    return steps.map((k) => ({ k, cost: k * weight, label: k === 1 ? `First ${one}` : `${k.toLocaleString("en")} ${many}`,
      test: (n) => n[key] >= k }));
  }).filter((m, i, all) => all.findIndex((o) => o.label === m.label) === i)
    .sort((a, b) => a.cost - b.cost).map((m) => [m.label, m.test]);
  const DAY_MS = 864e5;

  // A local calendar day, as a number that sorts: a streak is about the
  // solver's days, and a UTC day would split an evening in two.
  const dayNum = (d) => d.getFullYear() * 10000 + (d.getMonth() + 1) * 100 + d.getDate();
  const dayBefore = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate() - 1);
  // Consecutive local days with a puzzle finished on them (timing.solvedAt).
  // Today not finished yet still leaves yesterday's run alive.
  // `skip` leaves one puzzle out: the streak as it stood before that finish.
  function puzzleStreak(now, skip) {
    const days = {};
    const saves = savedProgress();
    Object.keys(saves).forEach((id) => {
      const t = id !== skip && saves[id].timing && saves[id].timing.solvedAt;
      if (t) days[dayNum(new Date(t))] = new Date(t);
    });
    let d = new Date(now), current = 0;
    if (!days[dayNum(d)]) d = dayBefore(d);
    while (days[dayNum(d)]) { current++; d = dayBefore(d); }
    let best = 0;
    Object.keys(days).forEach((k) => {
      if (days[dayNum(dayBefore(days[k]))]) return;
      let run = 0;
      for (let e = days[k]; days[dayNum(e)]; e = new Date(e.getFullYear(), e.getMonth(), e.getDate() + 1)) run++;
      best = Math.max(best, run);
    });
    return { current, best };
  }

  // The rank a list of solved clues earns, oldest first.
  function rankOf(clues) {
    const clean = clues.filter((c) => c.clean).length;
    const recent = clues.slice(-RANK_WINDOW);
    const low = recent.length ? recent.filter((c) => c.cost <= 1).length / recent.length : 0;
    let rank = 0;
    while (rank + 1 < RANKS.length && clean >= RANKS[rank + 1].clean && low >= RANKS[rank + 1].low) rank++;
    return { rank, low };
  }

  const perClue = (list) => list.reduce((n, c) => n + c.cost, 0) / list.length;
  const oneDp = (x) => (Math.round(x * 10) / 10).toFixed(1);

  function solverStats(now) {
    const { clues, open, totals } = clueLedger();
    const n = { clues: 0, clean: 0, puzzles: 0, cleanPuzzles: 0 };
    const got = {}, dirty = {}, finished = {};
    const milestones = MILESTONES.map(([label]) => ({ label, at: 0, id: null }));
    clues.forEach((c) => {
      n.clues++;
      if (c.clean) n.clean++; else dirty[c.id] = true;
      got[c.id] = (got[c.id] || 0) + 1;
      if (got[c.id] === totals[c.id]) {
        n.puzzles++;
        if (!dirty[c.id]) n.cleanPuzzles++;
        finished[c.id] = { at: c.at, clean: !dirty[c.id] };
      }
      MILESTONES.forEach(([, test], i) => {
        if (!milestones[i].id && test(n)) Object.assign(milestones[i], { at: c.at, id: c.id });
      });
    });
    const hist = [0, 0, 0, 0];
    clues.forEach((c) => { hist[Math.min(c.cost, 3)]++; });
    const { rank, low } = rankOf(clues);
    // Hints per clue for each of the last twelve weeks, oldest first; null for
    // a week with nothing solved, which the sparkline leaves as a gap.
    const weeks = [];
    for (let w = 11; w >= 0; w--) {
      const inWeek = clues.filter((c) => c.at <= now - w * 7 * DAY_MS && c.at > now - (w + 1) * 7 * DAY_MS);
      weeks.push(inWeek.length ? perClue(inWeek) : null);
    }
    const last30 = clues.filter((c) => c.at > now - 30 * DAY_MS);
    const prev30 = clues.filter((c) => c.at > now - 60 * DAY_MS && c.at <= now - 30 * DAY_MS);
    return { clues, open, finished, now, n, hist, low, rank, milestones, weeks, streak: puzzleStreak(now),
             trend: last30.length >= 5 && prev30.length >= 5 ? [perClue(prev30), perClue(last30)] : null };
  }

  // The panel is these sections in order, each a function of the one computed
  // solverStats. Another view of the same saves is another entry here.
  function statsSummaryHTML(st) {
    const solved = st.n.clues;
    const cell = (v, label) => `<div class="stat"><strong>${v}</strong><span>${label}</span></div>`;
    const bars = st.hist.map((count, i) => {
      const pct = st.hist.some(Boolean) ? Math.round(100 * count / Math.max(...st.hist)) : 0;
      return `<div class="hist-row${i ? "" : " clean"}"><span class="hist-label">${i === 3 ? "3+" : i}</span>`
        + `<span class="hist-bar" style="width:max(1.6em, ${pct}%)">${count}</span></div>`;
    }).join("");
    return `<div class="stat-row">${cell(st.n.puzzles, "puzzles finished")}${cell(solved, "clues solved")}`
      + cell(solved ? Math.round(100 * st.n.clean / solved) + "%" : "–", "with no hints")
      + cell(solved ? oneDp(perClue(st.clues)) : "–", "hints per clue") + `</div>`
      + `<h3 class="stats-h">Hints per clue</h3><div class="hist">${bars}</div>`
      + `<p class="muted small-note">A revealed letter counts as a hint, so 0 is a clue solved with no help at all.</p>`;
  }
  function statsTrendHTML(st) {
    const pts = st.weeks.map((v, i) => (v === null ? null : [i * 10, v]));
    const top = Math.max(3, ...st.weeks.filter((v) => v !== null));
    const y = (v) => (2 + 26 * (1 - v / top)).toFixed(1);
    // One polyline per unbroken run of weeks, so an empty week is a gap rather
    // than a line drawn through a week nobody solved in.
    const runs = [[]];
    pts.forEach((p) => { if (p) runs[runs.length - 1].push(p); else if (runs[runs.length - 1].length) runs.push([]); });
    const lines = runs.filter((r) => r.length).map((r) => r.length > 1
      ? `<polyline points="${r.map(([x, v]) => x + 2 + "," + y(v)).join(" ")}"/>`
      : `<circle cx="${r[0][0] + 2}" cy="${y(r[0][1])}" r="1.8"/>`).join("");
    let line = "Solve clues on a few different weeks and your trend shows up here.";
    if (st.trend) {
      const [a, b] = st.trend.map(oneDp);
      line = a === b ? `Your hints per clue held at ${b} over 30 days.`
        : `Your hints per clue ${+b < +a ? "fell" : "rose"} from ${a} to ${b} over 30 days.`;
    }
    return `<h3 class="stats-h">Trend</h3>`
      + `<svg class="spark" viewBox="0 0 114 30" role="img" aria-label="Hints per clue, week by week, for the last twelve weeks">`
      + `<line x1="0" y1="28" x2="114" y2="28"/>${lines}</svg>`
      + `<p class="stats-line">${line}</p>`
      + `<p class="muted small-note">Hints per clue each week for the last twelve weeks. Lower is better.</p>`;
  }
  function statsRankHTML(st) {
    const next = RANKS[st.rank + 1];
    let need = "The top rank. Every clue from here is for the love of it.";
    if (next) {
      const more = next.clean - st.n.clean;
      const wants = [];
      if (more > 0) wants.push(`${more} more clue${more > 1 ? "s" : ""} with no hints`);
      if (st.low < next.low) wants.push(`${Math.round(next.low * 100)}% of your last ${RANK_WINDOW} clues on one hint or none (now ${Math.round(st.low * 100)}%)`);
      need = `Next, ${next.name}: ${wants.join(", and ")}.`;
    }
    return `<h3 class="stats-h">Rank</h3><p class="rank"><strong>${RANKS[st.rank].name}</strong></p>`
      + `<p class="stats-line">${need}</p>`;
  }
  function statsStreakHTML(st) {
    const days = (k) => `${k} day${k === 1 ? "" : "s"}`;
    return `<h3 class="stats-h">Streak</h3><p class="stats-line"><strong>${days(st.streak.current)}</strong> in a row with a puzzle finished`
      + ` · best ${days(st.streak.best)}</p>`;
  }
  function statsMilestonesHTML(st) {
    // 0 is a save from before letters were stamped: the day is unknown, not 1970.
    const when = (t) => t ? localDay(new Date(t)) : "";
    // The journey, not the map: the last few reached and the next two ahead.
    const reached = st.milestones.filter((m) => m.id).sort((a, b) => a.at - b.at).slice(-3);
    const ahead = st.milestones.filter((m) => !m.id).slice(0, 2);
    return `<h3 class="stats-h">Milestones</h3><ul class="milestones">`
      + reached.map((m) => `<li class="reached">${m.label}<span class="muted">${when(m.at)}</span></li>`).join("")
      + ahead.map((m) => `<li class="ahead">${m.label}</li>`).join("") + `</ul>`;
  }
  // Per clue type: the share of its solved clues that cost nothing, and hints
  // per clue. A compound clue counts for each type it is. Only a type with
  // TYPE_MIN solved clues is ranked, since three clues say nothing about a skill.
  // The weakest ranked type, lowest clean share and then most hints, gets a
  // link to an unsolved clue of it in a loaded puzzle, one already started if
  // there is one: the ?c= deep link a shared clue uses.
  const TYPE_MIN = 5;
  function statsTypesHTML(st) {
    const by = {};
    st.clues.forEach((c) => c.types.forEach((t) => (by[t] = by[t] || []).push(c)));
    const rows = Object.keys(by).map((t) => {
      const clean = by[t].filter((c) => c.clean).length;
      return { t, list: by[t], clean, share: clean / by[t].length };
    });
    if (!rows.length) return "";
    const ranked = rows.filter((r) => r.list.length >= TYPE_MIN)
      .sort((a, b) => b.share - a.share || perClue(a.list) - perClue(b.list));
    const few = rows.filter((r) => r.list.length < TYPE_MIN).sort((a, b) => b.list.length - a.list.length);
    const weakest = ranked.length > 1 ? ranked[ranked.length - 1] : null;
    const row = (r) => {
      // 100 * clean / n, not 100 * share: 23/40 is 0.575, and 100 * 0.575 is
      // 57.49999… in floating point, so it would round down to 57%.
      const pct = Math.round(100 * r.clean / r.list.length), rankable = r.list.length >= TYPE_MIN;
      return `<div class="type-row${rankable ? "" : " few"}${r === weakest ? " weakest" : ""}">`
        + `<span class="type-label">${esc(TYPES[r.t].label)}</span>`
        + `<span class="type-track"><span class="type-fill" style="width:${rankable ? pct : 0}%"></span></span>`
        + `<span class="type-num">${rankable ? pct + "%" : "–"} · ${oneDp(perClue(r.list))}</span>`
        + `<span class="type-n muted">${r.list.length}</span></div>`;
    };
    let practise = "";
    if (weakest) {
      const pool = st.open.filter((o) => o.types.includes(weakest.t));
      const pick = pool.find((o) => o.started) || pool[0];
      practise = pick
        ? `<p class="stats-line"><a class="practise" href="${at(`?p=${encodeURIComponent(pick.id)}&c=${pick.ref}`)}">`
          + `Practise your weakest: ${esc(TYPES[weakest.t].label.toLowerCase())}</a></p>` : "";
    }
    return `<h3 class="stats-h">By clue type</h3><div class="types">${ranked.concat(few).map(row).join("")}</div>`
      + practise
      + `<p class="muted small-note">Share solved with no hints, then hints per clue, then clues solved. `
      + `A type is ranked from ${TYPE_MIN} clues.</p>`;
  }

  // Puzzles finished in each series with a save in it, most first; bars are
  // scaled to the top series, never to the archive size.
  function statsShelfHTML(st) {
    const done = {}, touched = {};
    Object.keys(savedProgress()).forEach((id) => { if (BY_ID[id]) touched[BY_ID[id].series] = true; });
    Object.keys(st.finished).forEach((id) => { if (BY_ID[id]) done[BY_ID[id].series] = (done[BY_ID[id].series] || 0) + 1; });
    const list = Object.keys(touched).filter((s) => SERIES_BADGE[s])
      .sort((a, b) => (done[b] || 0) - (done[a] || 0) || a.localeCompare(b));
    if (!list.length) return "";
    const top = Math.max(1, ...list.map((s) => done[s] || 0));
    return `<h3 class="stats-h">Finished by series</h3><div class="shelf">` + list.map((s) => {
      const k = done[s] || 0;
      return `<div class="shelf-row">${seriesChip(s)}<span class="type-track"><span class="type-fill" `
        + `style="width:${k ? `${(100 * k / top).toFixed(1)}%` : 0}"></span></span>`
        + `<span class="shelf-n">${k.toLocaleString()}</span></div>`;
    }).join("") + `</div>`;
  }

  // The last 52 weeks, a column a week from Sunday, today in the last column.
  // A day's shade is the clues solved on it and a ring marks a puzzle finished
  // with no hints. Local days, as the streak counts them.
  function statsYearHTML(st) {
    const count = {}, clean = {};
    st.clues.forEach((c) => { const k = dayNum(new Date(c.at)); count[k] = (count[k] || 0) + 1; });
    Object.keys(st.finished).forEach((id) => { if (st.finished[id].clean) clean[dayNum(new Date(st.finished[id].at))] = true; });
    const today = new Date(st.now);
    const start = new Date(today.getFullYear(), today.getMonth(), today.getDate() - today.getDay() - 51 * 7);
    const level = (k) => (!k ? 0 : k < 5 ? 1 : k < 15 ? 2 : k < 30 ? 3 : 4);
    const fmt = localDay;
    let cells = "";
    for (let i = 0; ; i++) {
      const d = new Date(start.getFullYear(), start.getMonth(), start.getDate() + i);
      if (d > today) break;
      const k = dayNum(d), c = count[k] || 0;
      cells += `<rect x="${Math.floor(i / 7) * 11}" y="${(i % 7) * 11}" width="9" height="9" rx="1.5" `
        + `class="l${level(c)}${clean[k] ? " clean" : ""}"><title>${fmt(d)}: ${c} clue${c === 1 ? "" : "s"}`
        + `${clean[k] ? ", a puzzle with no hints" : ""}</title></rect>`;
    }
    return `<h3 class="stats-h">Year</h3>`
      + `<svg class="year" viewBox="0 0 571 76" role="img" aria-label="Clues solved each day for the last 52 weeks">${cells}</svg>`
      + `<p class="muted small-note">Darker is more clues solved that day. A ring is a puzzle finished with no hints.</p>`;
  }
  const STATS_SECTIONS = [statsSummaryHTML, statsTrendHTML, statsRankHTML, statsStreakHTML, statsTypesHTML,
                          statsYearHTML, statsShelfHTML, statsMilestonesHTML];

  // Every started puzzle's file, then `then` once: the ledger needs each
  // puzzle's answers, and a sync pull can bring saves for files never fetched.
  // With `fresh`, the newest annotated puzzle not started too, so the practice
  // link has unsolved clues to pick from when everything started is finished.
  let statsMissing = 0;
  function whenStartedLoaded(then, fresh) {
    const saves = savedProgress();
    // Offline, a file the device does not hold is not asked for: on a wifi
    // with no internet each ask would hold the stats for the full wait. They
    // are counted so the panel can say what it left out.
    statsMissing = 0;
    const ids = Object.keys(saves).filter((id) => {
      if (!BY_ID[id]) return false;
      if (offlineHas(BY_ID[id]) === false && !window.CRYPTIC_PUZZLES[id]) { statsMissing++; return false; }
      return true;
    });
    const unstarted = fresh && INDEX.puzzles.find((p) => p.annotated && p.hasSolutions && !saves[p.id]);
    if (unstarted) ids.push(unstarted.id);
    let left = ids.length + 1;
    const one = () => { if (--left === 0) then(); };
    ids.forEach((id) => loadPuzzle(id, one));
    one();
  }
  function renderStats() {
    const st = solverStats(Date.now());
    const gap = statsMissing
      ? `<p class="muted small-note">${statsMissing} puzzle${statsMissing > 1 ? "s" : ""} you started ${statsMissing > 1 ? "aren’t" : "isn’t"} saved on this device, so ${statsMissing > 1 ? "they’re" : "it’s"} left out until you’re back online.</p>`
      : "";
    setHTML($("stats-body"), gap + STATS_SECTIONS.map((f) => f(st)).join(""));
  }
  // Both toggles return whether the panel ended up open, so a click that
  // opened it can be counted and one that closed it is not.
  export function toggleStats(show) {
    const open = toggleStatsPanel(show);
    syncRoute();
    return open;
  }
  function toggleStatsPanel(show) {
    if (!showPanel("stats-panel", show)) return false;
    if (S.P) flushState();
    whenStartedLoaded(() => { if (!$("stats-panel").classList.contains("hidden")) renderStats(); }, true);
    return true;
  }

  // What the letter just typed earned, each announced by a toast linking to
  // the stats. Nothing records what was announced: an achievement is this
  // solve's when the clue that reached it carries this save's own stamp, so
  // everything earned before (on this device, another one, or before toasts
  // existed) stays quiet, and a sync merge, which types nothing, never toasts.
  // The save is written first so the solve is in it. A paper end-check passes
  // `any`: the ledger left the whole puzzle out until then, so all of it is
  // this check's, whatever its letters' stamps say.
  const STREAK_STEPS = [3, 7, 14, 30, 50, 100, 200, 365, 500, 1000];
  export function noteMilestone(any) {
    clearTimeout(S.saveTimer);
    writeState();
    const id = S.P.id, stamp = (store.get(stateKey(), null) || {}).updated;
    whenStartedLoaded(() => {
      if (!S.P || S.P.id !== id) return;
      achievementsReached(Date.now(), id, (at) => any || at === stamp).forEach(toastAchievement);
    });
  }
  function achievementsReached(now, id, mine) {
    const st = solverStats(now);
    const got = st.milestones.filter((m) => m.id === id && mine(m.at)).map((m) => m.label);
    if (st.rank > rankOf(st.clues.filter((c) => !(c.id === id && mine(c.at)))).rank) got.push(`Rank: ${RANKS[st.rank].name}`);
    const k = st.streak.current;
    if (st.finished[id] && mine(st.finished[id].at) && STREAK_STEPS.includes(k) && puzzleStreak(now, id).current < k) {
      got.push(`${k}-day streak`);
    }
    return got;
  }
  export function drawScoreExtras() {
    const k = puzzleStreak(Date.now()).current;
    setHTML($("streak"), k ? `<strong>${k}</strong>-day streak` : "");
  }

  // A toast per achievement, stacked in #toasts: the whole toast opens the
  // stats panel, the ✕ only closes it, and either way it goes by itself after
  // TOAST_MS. Each one sets off a small burst where it lands.
  const TOAST_MS = 6000;
  function toastAchievement(label) {
    const box = $("toasts");
    if (!box) return;
    const el = document.createElement("div");
    el.className = "toast";
    el.setAttribute("role", "status");
    el.innerHTML = `<a class="toast-link" href="#stats"><span aria-hidden="true">🏆</span> `
      + `<strong>${esc(label)}</strong> <span class="toast-go">— see your stats</span></a>`
      + `<button class="toast-x ghost small" aria-label="Dismiss">✕</button>`;
    const drop = () => { clearTimeout(timer); if (el.remove) el.remove(); };
    el.onclick = (ev) => {
      if (ev && ev.preventDefault) ev.preventDefault();
      const close = ev && ev.target && ev.target.classList && ev.target.classList.contains("toast-x");
      if (!close && toggleStats(true)) beacon("stats");
      drop();
    };
    const timer = setTimeout(drop, TOAST_MS);
    box.appendChild(el);
    fireworksAt(el, 2, 36);
  }
