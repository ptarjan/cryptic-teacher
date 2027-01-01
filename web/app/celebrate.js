// The finished grid: the recap and the burst.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc, LIST_SEP, signHTML } from "./text.js";
import { beacon } from "./count.js";
import { annOf, entryId, entryKey } from "./entry.js";
import { voteRowHTML, voteTarget, wireVotes } from "./votes.js";
import { uncluedSolved } from "./model.js";
import { scrollToHintPanel } from "./select.js";
import { gridDone } from "./check.js";
import { DEVICE_RULES, learnHref, TYPES } from "./steps.js";
import { clueLetters, hintTotal } from "./ledger.js";
import { cleanSolve, hintsCharged } from "./score.js";
import { finishFireworks } from "./fireworks.js";
import { offlineAuto } from "./offline.js";
import { refreshFinish } from "./finish.js";

  // Fires on the TRANSITION only, in the session that earned it: reopening a finished puzzle sets off nothing.
  export function checkComplete() {
    const complete = S.entries.length > 0 && gridDone() && uncluedSolved();
    const earned = S.wasComplete === false && complete;
    S.wasComplete = complete;
    if (earned) {
      beacon("done");
      // A solved grid changes which puzzles come next: top the saved batch up.
      S.savedCache = null;
      // Idle, so it does not compete with the celebration.
      const topUp = () => offlineAuto(true);
      if (window.requestIdleCallback) requestIdleCallback(topUp, { timeout: 10000 });
      else setTimeout(topUp, 2000);
    }
    refreshFinish(complete);
    celebrate(complete, earned);
  }
  // The finish box is two children, built once and never replaced: the burst and the scoreline. The vote tally
  // arriving from /v redraws the scoreline, and would delete a burst mid-flight if they shared one innerHTML
  // string.
  let celebrateEls = null;
  export function celebrateParts() {
    const box = $("celebrate");
    if (!box) return null;
    if (!celebrateEls || celebrateEls.box !== box) {
      const burst = document.createElement("div");
      burst.className = "fireworks";
      const line = document.createElement("div");
      line.className = "scoreline";
      box.appendChild(burst);
      box.appendChild(line);
      celebrateEls = { box, burst, line };
    }
    return celebrateEls;
  }

  // `earned` is only the fireworks. The sentence shows whenever the grid is full, including on a finished puzzle
  // reopened later. Written once per completion (S.tallyDrawn), or the minutes would tick over as you sat there.

  // "Your hints by clue type": the hints in the tally line, grouped by the device of the clue they were spent on,
  // each linked to its lesson section. Computed from the saved ladder ledger, so it is there on a reopened puzzle
  // and on every synced device. A clue counts once, under its most specific device (a charade that also has a
  // container counts as the container). A clue with no annotation or no known device is left out.
  function recapCounts() {
    const used = {}, seen = {};
    S.entries.forEach((e) => {
      const key = entryKey(e);
      if (seen[key]) return;
      seen[key] = true;
      const ann = annOf(e);
      // A letter revealed in a crossing square helped both its clues, so it counts under each.
      const hints = hintsCharged(e) + clueLetters(e);
      if (!ann || !(hints > 0)) return;
      const ts = (ann.type || []).filter((t) => DEVICE_RULES[t]);
      const t = ts.find((x) => x !== "charade") || ts[0];
      if (!t) return;
      used[t] = used[t] || { hints: 0, clues: 0 };
      used[t].hints += hints;
      used[t].clues++;
    });
    return Object.entries(used).sort((a, b) => b[1].hints - a[1].hints || b[1].clues - a[1].clues || a[0].localeCompare(b[0]));
  }
  function recapHTML() {
    const used = recapCounts();
    if (!used.length) return "";
    const n = (k, w) => `${k} ${w}${k === 1 ? "" : "s"}`;
    return `<div class="recap"><p class="recap-head">Your hints by clue type</p><ul>${used.map(([t, u]) =>
      `<li><a class="learn-link" href="${learnHref(DEVICE_RULES[t].learn)}">${esc(TYPES[t].label)}</a>` +
      ` <span class="muted">${n(u.hints, "hint")} · ${n(u.clues, "clue")}</span></li>`).join("")}</ul></div>`;
  }

  export function celebrate(complete, earned) {
    const parts = celebrateParts();
    if (!parts) return;
    const box = parts.box;
    box.classList.toggle("hidden", !complete);
    if (!complete) {
      S.tallyDrawn = false;
      if (burstInFlight(parts.burst)) burstState(parts.burst, "");
      return;
    }
    if (S.tallyDrawn && !earned) return;
    S.tallyDrawn = true;
    const total = S.entries.filter((e) => !S.leaderOf[entryId(e)]).length;
    const counted = {};
    let noHints = 0, helped = 0;
    S.entries.forEach((e) => {
      const key = entryKey(e);
      if (counted[key]) return;
      counted[key] = true;
      if (cleanSolve(hintsCharged(e), clueLetters(e))) noHints++;
      else helped++;
    });
    const levels = hintTotal();
    const mins = Math.round((S.timing.solvedMs || S.timing.activeMs || 0) / 60000);
    const bits = [`<strong>${total}</strong> clues`];
    if (noHints) bits.push(`<strong>${noHints}</strong> with no hint at all`);
    if (helped) bits.push(`<strong>${helped}</strong> with hints (${levels} hint${levels === 1 ? "" : "s"})`);
    else bits.push("not one hint used");
    if (mins) bits.push(`<strong>${mins}</strong> minute${mins === 1 ? "" : "s"} at it`);
    parts.line.innerHTML = `<p class="shout">Finished — you completed the whole grid.</p>`
      + `<p class="tally">${bits.join(LIST_SEP)}</p>`
      + signHTML()
      + recapHTML()
      + voteRowHTML(voteTarget(null), "How was the puzzle?", "Enjoyed it", "Not really");
    wireVotes(parts.line, () => celebrate(true, false));
    // The box may be off the top of the screen (a phone scrolled to the grid) or already in view (a tablet). The
    // placement scrolls only when it has to, and fireBurst() waits for the box to be seen, not for a scroll that
    // may never happen. Only on the transition: reopening a finished puzzle must not move the page.
    if (earned) { fireBurst(parts.burst, noHints === Object.keys(counted).length); scrollToHintPanel("celebrate", "celebrate"); }
  }

  // Where the burst is, as a class on the element: waiting to be seen, burning, burned, or thrown away unseen. The
  // last two look the same on screen, so the class is what tells them apart. The stylesheet gates the animation on
  // "hold".
  //
  // Only "hold" and "lit" have anything in the air, so every other state empties the shells out of the page.
  const BURST_STATES = ["hold", "lit", "spent", "missed"];
  const burstInFlight = (burst) =>
    burst.classList.contains("hold") || burst.classList.contains("lit");
  // One observer at a time, and only while a burst is waiting to be seen ("hold"). The .fireworks node is reused
  // by every finish in the session, so an observer left behind would fire on a later burst. Every other state
  // disconnects it, including the empty one that opening another puzzle sets.
  let burstWatch = null;
  function stopWatchingBurst() {
    if (burstWatch) { burstWatch.disconnect(); burstWatch = null; }
  }
  export function burstState(burst, state) {
    BURST_STATES.forEach((c) => burst.classList.remove(c));
    if (state) burst.classList.add(state);
    if (state !== "hold") stopWatchingBurst();
    if (state !== "hold" && state !== "lit") burst.innerHTML = "";
  }

  // The shells are written held, or they would burn while the page was still scrolling to the box. The stylesheet
  // gives a spark its animation only once the hold comes off. Not an animation paused at birth: that still has a
  // start time, and WebKit need not rewind it.
  //
  // A sliver of the box counts as seen (threshold 0.01): the on-screen keyboard is up when the last letter goes
  // in, and a box visibly on screen might never reach a large fraction.
  //
  // A burst never seen is thrown away after FIREWORK_ABANDON_MS and marked "missed", not burned off screen.
  const FIREWORK_ABANDON_MS = 60000;
  // Ten shells, one after another, spread across the box. Fixed, not random, so a test can count them.
  const SHELLS = [
    { x: 14, y: 30 }, { x: 50, y: 62 }, { x: 84, y: 26 }, { x: 32, y: 48 },
    { x: 68, y: 40 }, { x: 22, y: 70 }, { x: 58, y: 22 }, { x: 88, y: 64 },
    { x: 40, y: 32 }, { x: 74, y: 56 },
  ].map((sh, n) => ({ ...sh, delay: n * 0.32 }));
  // The last shell's delay, its 1.5s burn, and a beat; then the shells come out of the page.
  const BURST_MS = Math.ceil((Math.max(...SHELLS.map((sh) => sh.delay)) + 1.5) * 1000) + 300;
  // Every timer this arms names the burst it belongs to. The node is reused, so an abandon timer left over from
  // the last burst would otherwise mark this one as missed.
  let burstRun = 0;
  function fireBurst(burst, clean) {
    const run = ++burstRun;
    const mine = () => run === burstRun;
    stopWatchingBurst();
    // The last letter leaves the phone's keyboard up over the show: drop it.
    const typing = document.activeElement;
    if (typing && typing !== document.body && typeof typing.blur === "function") typing.blur();
    burstState(burst, "hold");
    burst.innerHTML = shellsHTML();
    const go = () => {
      if (!mine() || !burst.classList.contains("hold")) return;
      burstState(burst, "lit");
      finishFireworks(clean);
      setTimeout(() => {
        if (mine() && burst.classList.contains("lit")) burstState(burst, "spent");
      }, BURST_MS);
    };
    if (typeof IntersectionObserver !== "function") return go();
    burstWatch = new IntersectionObserver((rows) => {
      if (rows.some((r) => r.isIntersecting)) go();
    }, { threshold: 0.01 });
    burstWatch.observe(burst);
    setTimeout(() => {
      if (mine() && burst.classList.contains("hold")) burstState(burst, "missed");
    }, FIREWORK_ABANDON_MS);
  }

  // Each spark carries the vector it flies along as custom properties, and one keyframe in web/app.css flies them
  // all. The angles are computed here so the spread is even. prefers-reduced-motion hides the burst (web/app.css).
  function shellsHTML(sparks = 14) {
    const shells = SHELLS.map((sh) => {
      const bits = Array.from({ length: sparks }, (_, i) => {
        const a = (i / sparks) * Math.PI * 2;
        const r = 46 + (i % 3) * 14;
        return `<span class="spark" style="--dx:${(Math.cos(a) * r).toFixed(1)}px;` +
          `--dy:${(Math.sin(a) * r).toFixed(1)}px;` +
          `animation-delay:${sh.delay.toFixed(2)}s"></span>`;
      }).join("");
      return `<span class="shell" style="left:${sh.x}%;top:${sh.y}%">${bits}</span>`;
    }).join("");
    return shells;
  }
