// The finished grid: the recap and the burst.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc, LIST_SEP } from "./text.js";
import { beacon } from "./count.js";
import { annOf, entryId, entryKey } from "./entry.js";
import { voteRowHTML, voteTarget, wireVotes } from "./votes.js";
import { uncluedSolved } from "./model.js";
import { scrollToHintPanel } from "./select.js";
import { isEntrySolved } from "./check.js";
import { DEVICE_RULES, learnHref, TYPES } from "./steps.js";
import { clueLetters, hintTotal } from "./ledger.js";
import { cleanSolve, hintsCharged } from "./score.js";
import { finishFireworks } from "./fireworks.js";
import { offlineAuto } from "./offline.js";

  // Finishing a puzzle is celebrated, not just a scorebar number going from 27 to 28.
  // Two rules keep it from becoming noise: it fires on the TRANSITION only, in
  // the session that earned it — reopening a finished puzzle is not an
  // achievement and must not set off fireworks at you — and the fireworks are
  // not the point, the scoreline is. Somebody who solved 28 clues, 9 of them cold, in
  // 41 minutes is owed those three numbers in one sentence.
  export function checkComplete() {
    const complete = S.entries.length > 0 && S.entries.every(isEntrySolved) && uncluedSolved();
    const earned = S.wasComplete === false && complete;
    S.wasComplete = complete;
    if (earned) {
      beacon("done");
      // A solved grid changes which puzzles come next: top the saved batch up.
      S.savedCache = null;
      // Idle, not a guess at how long the celebration takes.
      const topUp = () => offlineAuto(true);
      if (window.requestIdleCallback) requestIdleCallback(topUp, { timeout: 10000 });
      else setTimeout(topUp, 2000);
    }
    celebrate(complete, earned);
  }
  // The finish box is two children, built once and never replaced: the burst and
  // the scoreline. Only the scoreline is ever redrawn: the vote tally arriving
  // from /v redraws it whenever it arrives, and would delete a burst mid-flight
  // if they shared one innerHTML string.
  // A function whose job is a sentence must not be able to reach the fireworks,
  // and the way to guarantee that is for them not to be in what it writes.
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

  // `earned` is only the fireworks. The sentence shows whenever the grid is full,
  // including on a finished puzzle reopened next week — it is a fact about the
  // puzzle, not an event, and there is nothing to dismiss. Written once per
  // completion rather than on every render:
  // the minutes figure would otherwise tick over as you sat there and the
  // sentence would rewrite itself under you (S.tallyDrawn).

  // "Your hints by clue type": the hints in the tally line, grouped by the
  // device of the clue they were spent on, each linked to its lesson section,
  // so the finish names what to go and read. Derived from the saved ladder
  // ledger (hintsShown, hintsEarned, lettersRevealed, … in ct:<id>), so it is there on
  // a reopened finished puzzle and on every synced device without storing
  // anything new. A clue counts once, under its most specific device (a charade
  // that also has a container counts as the container), so the clues add up to
  // the tally's clues-with-help figure.
  function recapCounts() {
    const used = {}, seen = {};
    S.entries.forEach((e) => {
      const key = entryKey(e);
      if (seen[key]) return;
      seen[key] = true;
      const ann = annOf(e);
      // A letter revealed in a crossing square helped both its clues, so it
      // counts under each.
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
      // A grid that stops being full takes whatever is still in the air with it.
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
      + recapHTML()
      + voteRowHTML(voteTarget(null), "How was the puzzle?", "Enjoyed it", "Not really");
    wireVotes(parts.line, () => celebrate(true, false));
    // The box sits between the title and the grid, so where it is at the moment
    // the last letter goes in depends on where the page is: on a phone or a
    // narrow window the solver has scrolled down to the grid with the keyboard
    // up, and the box is off the TOP of the band; on a tablet the whole page
    // fits and the box is already on screen, so there is no travel at all.
    // Both are handled here, and neither is assumed: the placement scrolls only
    // when the box is outside the band, and fireBurst() waits for the box to be
    // seen rather than for a scroll that may never happen.
    // Only on the transition. Reopening a finished puzzle must not yank the page
    // around, for the same reason it does not throw fireworks.
    if (earned) { fireBurst(parts.burst, noHints === Object.keys(counted).length); scrollToHintPanel("celebrate", "celebrate"); }
  }

  // Where the burst is, in one word, on the element itself. Four outcomes would
  // otherwise leave pixel-identical nothing — never lit, burned while the box was
  // off screen, burned where someone was looking, thrown away unseen — so open
  // the box in an inspector and the class says which of the four happened.
  // "hold" is also what the stylesheet gates the animation on.
  //
  // Only "hold" and "lit" have anything in the air, so every other state empties
  // the shells out of the page rather than leaving them frozen at opacity 0 for
  // the next reader of the DOM to puzzle over.
  const BURST_STATES = ["hold", "lit", "spent", "missed"];
  const burstInFlight = (burst) =>
    burst.classList.contains("hold") || burst.classList.contains("lit");
  // One observer at a time, and only while a burst is actually waiting to be
  // seen. The .fireworks node is built once and reused by every finish in the
  // session, so an observer left watching it is still there when the next burst
  // arrives: finish enough puzzles without the box ever coming on screen and the
  // node collects one per finish, each firing on a burst that is not its own.
  // "hold" is the only state that is waiting for anything, so every other state
  // takes the watcher down with it — including the empty one, which is how
  // opening another puzzle stops watching for a burst that no longer exists.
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

  // A firework nobody was looking at is not a firework. Sparks that started the
  // instant the markup was written would burn while the page was still
  // travelling to the box, and the scroll can eat most of the show.
  //
  // So the shells are written held, and the stylesheet gives a spark its
  // animation only once the hold comes off — not an animation paused at birth,
  // because a paused animation still has a start time and WebKit is under no
  // obligation to rewind it for us. No hold, no animation; hold off, a fresh
  // 0%. That is the only arrangement in which a burst held for a minute still
  // burns from the beginning when it is finally let go.
  //
  // Two things decide whether anyone ever sees them:
  //
  // How much of the box counts as seen: a sliver (the observer's threshold is
  // 0.01). A large fraction is a lot to ask at the one moment the on-screen
  // keyboard is up — the last letter of the puzzle has just been typed — and the
  // box could sit visibly on the screen and never trip the observer.
  //
  // What happens when it is never seen. A firework either goes off where
  // someone is looking or it does not go off: the observer keeps waiting, and
  // the long stop throws the shells away rather than burning them into an empty
  // screen, marked "missed" so the throwing-away is on the record.
  const FIREWORK_ABANDON_MS = 60000;
  // Ten shells, one after another, at spots spread across the box so it fills
  // rather than one patch flashing ten times. Fixed, not random, so the show is
  // the same every time and a test can count it.
  const SHELLS = [
    { x: 14, y: 30 }, { x: 50, y: 62 }, { x: 84, y: 26 }, { x: 32, y: 48 },
    { x: 68, y: 40 }, { x: 22, y: 70 }, { x: 58, y: 22 }, { x: 88, y: 64 },
    { x: 40, y: 32 }, { x: 74, y: 56 },
  ].map((sh, n) => ({ ...sh, delay: n * 0.32 }));
  // The last shell's delay, its 1.5s burn, and a beat. After this there is
  // nothing left to look at, so the shells come out of the page.
  const BURST_MS = Math.ceil((Math.max(...SHELLS.map((sh) => sh.delay)) + 1.5) * 1000) + 300;
  // Every timer this arms names the burst it belongs to. The node is reused —
  // clear a solved grid and solve it again and the same div holds the new
  // shells — so a minute-long abandon timer left over from the last burst would
  // otherwise land on this one and mark a burst that is happily in the air as
  // one nobody ever saw.
  let burstRun = 0;
  function fireBurst(burst, clean) {
    const run = ++burstRun;
    const mine = () => run === burstRun;
    // The last burst's watcher, if it is somehow still waiting: a burst that is
    // replaced was never seen, and nothing is owed to it.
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

  // Bursts that go off once, staggered across the box. Each spark carries the
  // vector it flies along as custom properties and one keyframe in web/app.css
  // flies all of them: the angles are computed here so the spread is even,
  // which is the difference between a firework and a handful of dots.
  // prefers-reduced-motion turns the whole thing off and leaves the sentence.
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
