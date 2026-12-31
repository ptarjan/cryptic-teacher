// The steps a clue's ladder has, each with what it says.
import { S } from "./state.js";
import { STEP_LABELS, TIPS } from "./ids.js";
import { esc, escClue, LIST_SEP, preambleReportHTML } from "./text.js";
import {
  ANAGRAM_PART, blockLetters, blockShows, buildingBlocks, CHARADE_MOVED, LOSES_LETTERS, maskAnswer, movedCharade, partAnagram,
  senseBlocks, splitNames, straightLadder
} from "./blocks.js";
import { annOf, cpToIdx, entryKey } from "./entry.js";
import { PICKABLE } from "./pieces.js";
import { clueText } from "./marks.js";
import { enteredHTML, lostParts, wordplaySteps } from "./walkthrough.js";
import { builtLetters, formulaOf } from "./formula.js";
import { at } from "./open.js";
import {
  DEVICE_RULES, familyOf, familyRuleHTML, INDICATOR_OPS, indicatorKey, indicatorOps, indicatorRulesHTML, bareNumber, isShown,
  learnHref, rungBase, TYPES
} from "./steps.js";

  // Where the definition sits, and so where the wordplay starts, as the end of a sentence. A bare full stop when
  // the definition has no span in the clue (a blog underline that is not a literal substring).
  function defPlace(clue, def) {
    const c = String(clue || "");
    const i = def && def.text && def.at >= 0 ? cpToIdx(c, def.at) : -1;
    if (i < 0 || c.slice(i, i + def.text.length) !== def.text) return ".";
    // A side with no letters in it ("?" after a definition that ends the clue) must not make the seam mid-clue.
    const trim = (s) => {
      const t = s.trim().replace(/^[,;:.—–-]+|[,;:—–-]+$/g, "").trim();
      return /[a-z0-9]/i.test(t) ? t : "";
    };
    const before = trim(c.slice(0, i));
    const after = trim(c.slice(i + def.text.length).replace(/\s*\([^)]*\)\s*$/, ""));
    if (!before && !after) return " — which is the whole clue, and that is what makes this one unusual.";
    // The clue is on screen just above, so the wordplay is named by where it sits, never quoted.
    if (!before) return ", so the clue opens with it and the rest is wordplay.";
    if (!after) return ", right at the end, so everything before it is wordplay.";
    return ", sitting mid-clue, with wordplay either side of it.";
  }

  // The ladder as this clue's solver sees it. Once a double definition's definition step has named both halves,
  // the clue-type step has nothing to add, so it is dropped unless it is already open or being asked.
  export function ladderFor(e) {
    const ann = annOf(e);
    const steps = ladderSteps(ann, clueText(e));
    if (!ann || !(ann.type || []).includes("double_definition") || (ann.definitions || []).length < 2) return steps;
    if (!isShown(e, "definition") || isShown(e, "type")) return steps;
    if (S.guessing && S.guessing.key === entryKey(e) && S.guessing.rung === "type") return steps;
    return steps.filter((s) => s.key !== "type");
  }

  // A light whose whole clue is "See 10", clued by the words of the clue at 10 that name it (tools/see_clue.py).
  // `ann` carries only that clue's printed text, `seeAt` (code-point spans of this light's number in it) and this
  // light's own answer, never the other clue's. The rungs reuse the definition and walkthrough keys, so the labels
  // stay one per key.
  function seeClueSteps(ann, LABELS) {
    const raw = String(ann.seeClueText || "");
    const text = CTQuotes.curl(raw).length === raw.length ? CTQuotes.curl(raw) : raw;
    const spans = (ann.seeAt || []).map(([a, b]) => [cpToIdx(raw, a), cpToIdx(raw, b)]).sort((x, y) => x[0] - y[0]);
    const where = esc(String(ann.seeClue || "").replace("-across", "A").replace("-down", "D"));
    // The source's words with each span replaced by `fill(span text)`.
    const through = (fill) => {
      let out = "", at = 0;
      spans.forEach(([s, e]) => { out += esc(text.slice(at, s)) + fill(esc(text.slice(s, e))); at = e; });
      return out + esc(text.slice(at));
    };
    const steps = [{
      key: "definition",
      label: LABELS.definition,
      html: `<p>This light has no clue of its own. The clue at ${where} names it:
        “${through((t) => `<mark class="def">${t}</mark>`)}”. The number stands for this answer;
        the other words tell you what to look for.</p>`
    }];
    if (ann.answer && spans.length) steps.push({
      key: "walkthrough",
      label: LABELS.walkthrough,
      html: `<p>Put the answer where the number is:
        “${through(() => `<span class="gives">${esc(ann.answer)}</span>`)}”.
        Solving ${where} as well will confirm it.</p>`
    });
    return steps;
  }

  // What the steps of one clue's ladder share: the clue's facts, and `steps`, the rungs built so far.
  // A later step reads and marks the earlier ones there, so the steps are built in ladderSteps' order.
  function ladderContext(ann, printed) {
    const clue = ann.clueReads ? ann.clueReads.text : printed;
    const t = ann.type || [];
    const isDD = t.includes("double_definition");
    const isCD = t.includes("cryptic_definition");
    const isLit = t.includes("and_lit");
    const isPic = t.includes("rebus");
    const inds = ann.indicators || [];
    const defs = ann.definitions || [];
    const blocks = buildingBlocks(ann);
    // A preamble that swaps wordplay between clues: the wordplay's words (and their `at`) are the source clue's.
    const wclue = ann.wordplayClue != null ? ann.wordplayClue : clue;
    // Both name one entry: the whole clue is printed at that number.
    const wholeAt = ann.wordplaySource && ann.wordplaySource === ann.definitionSource
      ? ann.wordplaySource.replace("-across", "A").replace("-down", "D") : "";
    const wholeNote = (cls) => `<p class="${cls}">The clue for this answer is printed at ${esc(wholeAt)}: “${escClue(ann.wordplayClue || "")}” (one of the clues the preamble says are wrongly numbered).</p>`;
    // The clue is solved from other words than are printed (`reads`): say how they come of the print, and what they are.
    const readsNote = (cls) => `<p class="${cls}">${ann.clueReads.tailAt
      ? `The second part of this clue is printed at ${esc(ann.clueReads.tailAt.replace("-across", "A").replace("-down", "D"))}. Put together, the clue is`
      : `This clue is printed in code. ${typeof S.P.clueCode === "object" ? "With each letter changed back" : `With the code word ${esc(S.P.clueCode || "")}`} it reads`}: “${escClue(ann.clueReads.text)}”</p>`;
    const srcNote = ann.clueReads ? readsNote("wp-source") : wholeAt ? wholeNote("wp-source") : ann.wordplaySource
      ? `<p class="wp-source">The wordplay for this answer is printed in the clue of ${esc(ann.wordplaySource.replace("-across", "A").replace("-down", "D"))}: “${escClue(ann.wordplayClue || "")}” (the preamble swaps wordplay between clues).</p>`
      : "";
    // The mirror: the definition is printed in another entry's clue, and this clue's own words are the wordplay.
    const defNote = ann.clueReads ? readsNote("def-source") : wholeAt ? wholeNote("def-source") : ann.definitionSource
      ? `<p class="def-source">The definition for this answer is printed in the clue of ${esc(ann.definitionSource.replace("-across", "A").replace("-down", "D"))}: “${escClue(ann.definitionClue || "")}” (the preamble puts a definition in another clue).</p>`
      : "";
    return { ann, clue, t, isDD, isCD, isLit, isPic, inds, defs, blocks, wclue, wholeAt, srcNote, defNote,
             mechanics: mechanismHTML(ann, t), steps: [] };
  }

  // The exact mechanism, held back until every spotting rung is behind the solver. Double and cryptic definitions
  // are not exempt: they share one family, whose blurb never says which of the two this clue is.
  //
  // Names only: what each type is would be the same paragraph on every clue of it, so each name links to its
  // section of the lesson, and a type with no section is named without a link.
  // Empty for a blog's blocks that come without a type.
  function mechanismHTML(ann, t) {
    const typeName = (k) => {
      const name = `<strong>${esc(maskAnswer(TYPES[k] ? TYPES[k].label : k, ann.answer))}</strong>`;
      return DEVICE_RULES[k] ? `<a class="learn-link" href="${learnHref(DEVICE_RULES[k].learn)}">${name}</a>` : name;
    };
    return !t.length ? "" : `<p class="mechanism">Mechanism: ${t.map(typeName).join(" + ")}.</p>`;
  }

  // A sum whose clue is only a number: nothing is put into it, so the family's own blurb does not fit.
  const BARE_SUM = "The clue is a number and nothing else. This puzzle's preamble says how an answer and that number are tied: work back from the number to the answer.";

  // A bare number's one piece is the clue itself: there is nothing to hand over apart from the Solution, which
  // says what the number is.
  const wholeNumber = (clue, blocks) => bareNumber(clue) && blocks.length === 1;

  // What kind of clue it is.
  function typeStep({ ann, clue, t, steps }) {
    // Only the dominant family: a headline names one mechanism. The rung's quiz (familyAsk) accepts the others.
    //
    // The anagram blurb says to check that the shuffled letters add up to the number in brackets, which is false
    // when the anagram is only a piece of the answer, so then the rung says the count comes up short.
    // Letters the answer loses are the news, whatever builds the rest.
    const lost = lostParts(ann).length > 0;
    const family = t.length && familyOf(lost ? ["deletion"] : t);
    if (t.length) steps.push({
      key: "type",
      label: STEP_LABELS.type,
      html: [family].map((f) => `<p><strong>${esc(maskAnswer(f.label, ann.answer))}</strong>. ` +
        `${esc(maskAnswer(f.name === "anagram" && partAnagram(ann) ? ANAGRAM_PART
          : f.name === "sum" && bareNumber(clue) ? BARE_SUM
          : f.name === "charade" && movedCharade(ann) ? CHARADE_MOVED : lost ? LOSES_LETTERS : f.blurb,
          ann.answer))}</p>`).join(""),
      rule: familyRuleHTML(family, clue, ann)
    });
  }

  // What the definition rung says, or null for a clue that has no such rung.
  function definitionHTML(ctx) {
    if (!ctx.ann.clueReads) return definitionWords(ctx);
    const html = definitionWords(ctx);
    return html === null ? null : ctx.defNote + html;
  }
  function definitionWords({ ann, clue, t, isDD, isCD, isLit, isPic, defs, wholeAt, defNote }) {
    // For a double definition the news is where the clue splits, not that there are two: the family rung says that.
    if (ann.definitionSource && defs.length) {
      // The words are another clue's: tell where and which, rather than light this clue.
      return defNote + (wholeAt
          ? `<p>${defs.length > 1 ? "The definitions are" : "The definition is"} ${defs.map((d) => `<mark class="def">${escClue(d.text)}</mark>`).join(" and ")}, in that clue. The words printed at this number clue another answer.</p>`
          : `<p>The definition is <mark class="def">${escClue(defs[0].text)}</mark>, in that clue; ${ann.wordplaySource
            ? "the words printed at this number belong to two other answers" : "the words of this clue are the wordplay"}.</p>`);
    } else if (ann.definedByPreamble) {
      // Nothing in the clue to point at, so the rung tells rather than asks. A puzzle that prints no preamble names
      // the clue that states its theme (`themeClue`).
      const theme = !S.P.preamble && !S.P.preambleReport &&
        S.P.entries.find((x) => `${x.number}-${x.direction}` === S.P.themeClue);
      // A light whose clue gives no words to work has no wordplay either (preamble_grants.pointed_at).
      if (theme && !ann.wordplay && !ann.fromBlog && !(ann.blocks || []).length) {
        const at = esc(S.P.themeClue.replace("-across", "A").replace("-down", "D"));
        // A theme clue that prints only its length states the theme by its answer, which is not given away here; on
        // that light itself the answer is this one.
        const letters = (s) => String(s || "").replace(/[^a-z]/gi, "").toUpperCase();
        const own = letters(theme.solution) && letters(theme.solution) === letters(ann.answer);
        return `<p>This light has no clue of its own: the puzzle's theme says what goes here, ${
          !/^\s*(\([^()]*\))?\s*$/.test(theme.clue.text || "") ? `stated in the clue of ${at}: <q>${escClue(theme.clue.text)}</q>`
            : own ? "and this answer states it." : `and the answer at ${at} states it.`}</p>`;
      }
      if (!ann.wordplay && !ann.fromBlog && !theme) {
        return `<p>This light has no clue of its own: ${S.P.preambleReport
          ? `the puzzle's special instructions say what goes here. ${preambleReportHTML(S.P.preambleReport)}`
          : `the puzzle's preamble says what goes here: <q>${esc(S.P.preamble || "")}</q>`}</p>`;
      }
      if (S.P.preambleReport) {
        return `<p>No words in this clue define the answer: the puzzle's special instructions do.
          ${preambleReportHTML(S.P.preambleReport)}</p>`;
      }
      return theme
          ? `<p>No words in this clue define the answer: the puzzle's theme does, stated in the clue of ${
            esc(S.P.themeClue.replace("-across", "A").replace("-down", "D"))}: <q>${escClue(theme.clue.text)}</q></p>`
          : `<p>No words in this clue define the answer: the puzzle's preamble
          does: <q>${esc(S.P.preamble || "")}</q></p>`;
    } else if (!defs.length && bareNumber(clue)) {
      // A bare number has no words to be a definition, so there is no rung to say so.
      return null;
    } else if (ann.wordplayOnly && !defs.length) {
      // An old-style clue that is wordplay from end to end: nothing to underline, so the rung tells.
      return `<p>No words in this clue define the answer: every word of it is wordplay,
          and the wordplay alone gives the answer.</p>`;
    } else if (!defs.length && t.includes("sum")) {
      return `<p>No words in this clue define the answer: the whole of it is worked out, as the puzzle's preamble says.</p>`;
    } else if (!defs.length && isPic) {
      // A rebus defines nothing. The rung says so without naming the family, which is the type rung's to sell.
      return `<p>No words in this clue define the answer: every character in it is wordplay,
          and none of it is an instruction to follow.</p>`;
    } else if (!defs.length) {
      // A blog fact with a type and no clean underline: no definition rung.
      return null;
    } else if (isDD && defs.length >= 2) {
      // The split names the first two senses; a third is a building block (senseBlock), except on a ladder with no
      // blocks rung, where the split names them all (splitNames).
      const senses = senseBlocks(ann).map((b) =>
        `<li>“${escClue(b.clueFragment)}” <span class="muted">— ${esc(b.note)}</span></li>`).join("");
      const named = defs.slice(0, splitNames(ann)).map((d, i) =>
        `<mark class="${i ? "def2" : "def"}">${escClue(d.text)}</mark>`);
      const count = ["two", "three", "four", "five"][named.length - 2] || String(named.length);
      return `<p>It splits between ${named.slice(0, -1).join(", ")} and ${named[named.length - 1]}
          — ${count} unrelated meanings of the same answer.</p>` +
          (senses ? `<ul>${senses}</ul>` : "");
    } else if (isLit && !ann.fromBlog) {
      return `<p>Read <mark class="def">${escClue(defs[0].text)}</mark> straight through as a
          description of the answer, then read the very same words again as wordplay.</p>`;
    } else if (isCD && !ann.fromBlog) {
      return `<p>There's no separate wordplay here: <mark class="def">${escClue(defs[0].text)}</mark>
          is a whole-clue description of the answer.</p>`;
    } else {
      // `answerIsThis`: "this" stands for the answer, and the clue says what it turns into (tools/this_clue.py).
      if (lostParts(ann).length) {
        // "this" stands for the answer, or other words of the clue do ("the girl's head off").
        const standsFor = /\b(this|these)(\s+is)?\s+$/i.test(String(clue || "").slice(0, cpToIdx(String(clue || ""), defs[0].at)))
          ? `“This” stands for the answer here, and <mark class="def">${escClue(defs[0].text)}</mark> defines it.`
          : `<mark class="def">${escClue(defs[0].text)}</mark> defines the answer here.`;
        return `<p>${standsFor} The rest of the clue says what is left once the answer loses some letters:
          find that, then put them back.</p>`;
      }
      return ann.answerIsThis
        ? `<p>“This” stands for the answer here, and <mark class="def">${escClue(defs[0].text)}</mark> defines it. The rest
          of the clue says what the answer turns into: find that other word, then undo what was done to get back.</p>`
        : `<p>The definition is <mark class="def">${escClue(defs[0].text)}</mark>${defPlace(clue, defs[0])}</p>`;
    }
  }

  // Where the definition is, and which words only join.
  function definitionStep(ctx) {
    const { ann, steps } = ctx, html = definitionHTML(ctx);
    if (html !== null) steps.push({ key: "definition", label: STEP_LABELS.definition, html });

    // Link words hang off the definition rung: they are about the clue, and a solver can act on them without the
    // answer. A definition's `note` compares it with the answer, so it waits for the walkthrough rung.
    const defStep = steps[steps.length - 1];
    if ((ann.linkWords || []).length && defStep) {
      const lw = ann.linkWords.map((w) => `<mark class="link">${escClue(w)}</mark>`).join(LIST_SEP);
      defStep.html += `<p class="muted">${lw} ${ann.linkWords.length > 1 ? "are link words" : "is a link word"}:
        no letters.</p>`;
    }
  }

  // Indicators only exist for some clue types: no rung that says "none". Each indicator is a unit of its own
  // (indicatorKey): one step, one hint, opened free by a right Lock in on its own words.
  function indicatorSteps({ ann, clue, t, inds, srcNote, steps }) {
    if (!inds.length) return;
    // A blog credits its indicators to a mechanism only when it names a single type, so pairing them with
    // operations would guess.
    const ops = ann.fromBlog ? [] : indicatorOps(t, ann.blocks || []);
    // What each indicator does, from its `for` alone. Its `note` names the word it acts on or what that word means,
    // which is the pieces' hint, so only the Solution's step-by-step may show it (wordplaySteps decides when).
    // The type-derived sentences below are said only when an indicator has no operation of its own.
    const said = (i) => {
      const op = INDICATOR_OPS.find(([o]) => o === i.for);
      if (i.for === "deletion" && lostParts(ann).length) return "tells you which letters the answer loses";
      return op ? `tells you to ${op[1]}`
        : i.for === "charade" ? "tells you how the pieces join, and in which order" : "";
    };
    const unitsOf = inds.length > 1 ? inds.map((i) => [i]) : [inds];
    unitsOf.forEach((list, unit) => {
      const marks = list.map((i) => `<mark class="ind">${escClue(i.text)}</mark>`).join(LIST_SEP);
      const written = list.filter(said);
      const noteList = `<ul class="ind-notes">${written.map((i) =>
        `<li><mark class="ind">${escClue(i.text)}</mark> — ${esc(said(i))}</li>`).join("")}</ul>`;
      let html;
      if (written.length === list.length) {
        html = noteList;
      } else if (ops.length === 1) {
        html = `<p>${marks} — ${list.length > 1 ? "they tell" : "it tells"} you to
            ${ops[0][1]}.</p>`;
      } else if (ops.length > 1 && unitsOf.length === 1) {
        const HOWMANY = ["no", "one", "two", "three", "four", "five", "six"];
        html = `<p>${marks} — this clue does ${HOWMANY[ops.length] || ops.length} things, and
            the indicators are what tell them apart:</p><ul>${ops.map(([, op]) => `<li>${op}</li>`).join("")}</ul>
            <p class="muted">Your job here is to work out which word asks for which.</p>`;
      } else {
        // One indicator of several: listing every operation would give away the other indicators' hint.
        html = `<p>${marks} — ${list.length > 1 ? "these tell" : "this tells"} you
            what to do with the rest of the wordplay.</p>`;
      }
      // Where only some indicators can be explained, the explained ones are listed under the generic wording.
      if (written.length && written.length !== list.length) html += noteList;
      steps.push({
        key: indicatorKey(unit),
        label: STEP_LABELS.indicators,
        // The words are the source clue's, so say where to find them.
        html: srcNote + html,
        // The rule that outlives this clue, behind a chip (withRuleChip).
        rule: indicatorRulesHTML({ ...ann, indicators: list }, clue, ops)
      });
    });
  }

  // The parts the answer is built from, handed over one at a time.
  function piecesStep({ ann, clue, isDD, isCD, blocks, srcNote, mechanics, steps }) {
    const shows = (b) => blockShows(ann, b);
    if (!blocks.some(shows) || wholeNumber(clue, blocks)) return;
    // A linked abbreviation is a convention the glossary explains; unlinked letters were worked out from the clue.
    // Without that a solver cannot tell "think harder" from "look this up once".
    const glossaryHref = (b) => {
      const letters = (b.gives || "").toUpperCase();
      const meanings = typeof ABBREVIATIONS === "undefined" ? null : ABBREVIATIONS[letters];
      if (!meanings || !b.clueFragment) return null;
      // Whole words only: "one" must not fire inside "money". The meanings are data, so they are escaped.
      const frag = b.clueFragment.toLowerCase();
      const word = meanings.find((m) =>
        new RegExp(`\\b${m.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(frag));
      // The same id as tools/build_abbreviations.py writes on that word's cell; tools/smoke/static_checks.js
      // compares the two.
      return word
        ? at("abbreviations/#abbr-"
          + word.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""))
        : null;
    };
    const pieces = blocks.map((b) => {
      let s = "<li>";
      if (b.clueFragment) s += `“${escClue(b.clueFragment)}”`;
      // A redacted word: `gives` is the word the black block hides.
      if (/^\$+$/.test(b.clueFragment || "") && b.gives) s += ` <span class="muted">the redacted word</span> <strong>${esc(b.redacted || b.gives)}</strong>`;
      // A homophone's mechanism is the word said aloud, so the sounded form comes ahead of the letters it turns into
      // (“Cockney mob” → HORDE → OARED). The validator refuses a sound clue that has none.
      if (b.soundsLike) s += ` → <span class="gives">${esc(b.soundsLike)}</span> <span class="muted">said aloud</span>`;
      const letters = blockLetters(ann, b);
      if (letters) {
        const href = glossaryHref(b);
        const gives = `<span class="gives">${esc(letters)}</span>`;
        s += " → " + (href
          ? `<a class="gloss" href="${href}" title="A standard crossword abbreviation — tap to see the list">${gives}</a>`
          : gives);
      }
      if (b.note) s += ` <span class="muted">— ${esc(b.note)}</span>`;
      return s + "</li>";
    });
    // `pieces` is handed over one at a time, and only the panel knows how many are out (panelview.js paceOf).
    // `html` stays the whole rung for whatever else reads a step: the static pages, the Python port.
    steps.push({
      key: "blocks",
      label: STEP_LABELS.blocks,
      lead: srcNote + mechanics,
      // Shown even where the lead is not: the pieces quote words from there.
      source: srcNote,
      // The type rung names only the family "Double or cryptic definition"; this line says which.
      leadAlways: isDD || isCD,
      pieces,
      html: srcNote + mechanics + `<ul>${pieces.join("")}</ul>`
    });
    // The type rung carries the formula as a picture, the blocks rung as taps. It is data, not html: which chips
    // are taken is the panel's to know (formulaHTML).
    const typed = steps.find((s) => s.key === "type");
    if (blocks.length <= PICKABLE) {
      const formula = formulaOf(ann, blocks);
      if (typed) typed.formula = formula;
      steps.find((s) => s.key === "blocks").formula = formula;
    }
  }

  // The Solution: the derivation step by step, and why the answer fits the definition.
  function solutionStep({ ann, clue, isLit, wclue, blocks, srcNote, mechanics, steps }) {
    // Why the definition means the answer: no rung above says it. It goes last, just before the answer.
    const prose = { ...(ann.explanation || {}) };
    // The word the clue solves to. Where the grid holds it altered, only enteredHTML's line shows that form.
    const word = builtLetters(ann);
    // The line prints "definition → ANSWER:" itself, so a fit that opens with its own echo of that
    // (tools/annotate_prompt.md forbids it) loses the prefix.
    if (prose.definitionFit) {
      const ans = [word, ann.answer].map((a) => String(a || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|");
      prose.definitionFit = prose.definitionFit.replace(
        new RegExp(`^[^:]{0,160}?\\s*(?:->|→|=>)\\s*(?:${ans})\\s*:\\s*`, "i"), "");
    }
    // An &lit's definition is the whole clue, so its straight reading is the surface reading: printed once, under
    // "What it seems to say" (the surface, else the fit), and the fit line only names the answer.
    const andLit = isLit && !ann.definedByPreamble;
    if (andLit && !prose.surface && prose.definitionFit) prose.surface = prose.definitionFit;
    const fit = andLit
      ? `<p class="def-fit"><b class="wt-part">Why that's the answer</b>The whole clue is the definition too:
        read straight, it describes <span class="gives">${esc(word)}</span>.</p>`
      : prose.definitionFit && ann.definedByPreamble
      ? `<p class="def-fit"><b class="wt-part">Why that's the answer</b>the ${S.P.preamble ? "preamble" : S.P.preambleReport ? "special instructions" : "theme"} →<span class="gives">${esc(word)}</span>: ${esc(prose.definitionFit)}</p>`
      // No definition (wordplay from end to end, a rebus, a bare number): nothing to draw the arrow from.
      : prose.definitionFit && !(ann.definitions || []).length
      ? `<p class="def-fit"><b class="wt-part">Why that's the answer</b><span class="gives">${esc(word)}</span>: ${esc(prose.definitionFit)}</p>`
      : prose.definitionFit
      ? `<p class="def-fit"><b class="wt-part">Why that's the answer</b>${(ann.definitions || []).map((d, k) =>
          `<mark class="${k ? "def2" : "def"}">${escClue(d.text)}</mark>`).join(" and ")
        } → <span class="gives">${esc(word)}</span>: ${esc(prose.definitionFit)}</p>`
      : "";
    // Why the definition may differ from the answer in number or part of speech: a footnote to the fit.
    const note = (ann.definitions || []).filter((d) => d.note)
      .map((d) => `<p class="def-note">${esc(d.note)}</p>`).join("");
    // What the clue pretends to say and what it does are labelled apart. Which is present is a fact of the
    // annotation (`explanation.surface`), never guessed from the prose. A clue with no surface apart from its
    // mechanism shows "The trick" alone.
    const joke = prose.surface
      ? `<p><b class="wt-part">What it seems to say</b>${esc(prose.surface)}</p>` : "";
    // A blog-derived ladder stops at what the blogger marked; the panel links to the rest (blogCreditHTML).
    const wp = ann.fromBlog || straightLadder(ann) ? { lines: [], assembly: [], liberties: [] }
      : wordplaySteps(ann.wordplay, word, wclue, ann.linkWords, lostParts(ann));
    const libHTML = wp.liberties.map((l) => `<p class="liberty">${esc(l)}</p>`).join("");
    const olHTML = (ls) => ls.length ? `<div class="wp-steps"><b class="wt-part">Step by step</b><ol>${ls.join("")}</ol></div>` : "";
    // A clue that builds the answer a second way (`alsoWordplay`): the rungs above show only the first route.
    const alsoSteps = ann.fromBlog || straightLadder(ann) ? []
      : (ann.alsoWordplay || []).map((t) => wordplaySteps(t, word, wclue, ann.linkWords)).filter((w) => w.lines.length);
    const alsoHTML = alsoSteps.length
      ? `<div class="wp-steps"><b class="wt-part">The clue builds it a second way</b>${alsoSteps.map((w) => `<ol>${w.lines.join("")}</ol>`).join("")}</div>` : "";
    const wpHTML = olHTML(wp.lines) + libHTML + alsoHTML;
    const hasBlocks = steps.some((s) => s.key === "blocks");
    // The walkthrough sentence is the same derivation in prose, so it shows only where the tree gives no numbered
    // steps. Decided on wp.lines, not on the part shown, so the version after the Pieces step agrees.
    const trick = prose.walkthrough && !wp.lines.length
      ? `<p><b class="wt-part">The trick</b>${esc(prose.walkthrough)}</p>` : "";
    // A mark's label with what it means, as a tooltip and as the text a tap opens; the label alone when the index
    // has no words for it.
    const mark = (label, tip) => (tip ? `<summary title="${esc(tip)}">${label}</summary>${esc(tip)}` : `<summary>${label}</summary>`);
    // The "Nice clue" mark (ann.nice, set at build by tools/nice_clue.py). Only here, on the rung that gives the
    // answer: earlier it would hint that the definition is a pun. A <details>, so a tap shows what a hover does.
    const nice = ann.nice
      ? `<details class="nice-clue">${mark("Nice clue", TIPS.nice)} <a href="${at("enjoyment/#nice-clue")}" target="_blank" rel="noopener">How this is decided</a></details>` : "";
    // "Solvers' pick" (ann.pick, set at build from tools/data/solver_picks.json): commenters on the blogs, or
    // Cracking the Cryptic, singled the clue out. Shown only here for the same reason.
    const pick = ann.pick
      ? `<details class="nice-clue pick-clue">${mark("Solvers' pick", TIPS.pick)} <a href="${at("enjoyment/#solvers-pick")}" target="_blank" rel="noopener">How this is decided</a></details>` : "";
    const marks = nice || pick ? `<div class="clue-marks">${nice}${pick}</div>` : "";
    const whole = wholeNumber(clue, blocks) && blocks[0].note
      ? `<p><b class="wt-part">What the number is</b>${esc(blocks[0].note.charAt(0).toUpperCase() + blocks[0].note.slice(1))}</p>` : "";
    const wtBody = (wpPart, mech) => mech + whole + joke + wpPart + trick + fit + note +
      (fit ? "" : `<p>Answer: <span class="gives">${esc(word)}</span></p>`) + enteredHTML(ann) + marks;
    if (!ann.fromBlog) steps.push({
      key: "walkthrough",
      label: STEP_LABELS.walkthrough,
      // Where this clue is printed comes first: the words below are quoted from it.
      html: srcNote + wtBody(wpHTML, hasBlocks ? "" : mechanics),
      source: srcNote,
      // The same rung when the building blocks are open above it: only how the pieces join (panelview.js paceOf).
      afterBlocks: hasBlocks ? wtBody(olHTML(wp.assembly) + libHTML + alsoHTML, "") : null
    });
  }

  // A clue the checker has flagged (ann.redo, from tools/data/shape_reannotate.json at build) has a known-bad
  // step-by-step: the building blocks go and the walkthrough says so. The other rungs are untouched.
  function withoutRefuted(steps) {
    const wt = steps.find((s) => s.key === "walkthrough");
    const kept = steps.filter((s) => s.key !== "blocks" && s.key !== "walkthrough");
    // The formula hands its pieces to the blocks rung, which is gone.
    kept.forEach((s) => { delete s.formula; });
    if (wt) kept.push({ key: "walkthrough", label: wt.label,
      html: `<p class="redo-note"><b class="wt-part">Being rewritten</b>This hint is being rewritten. The step-by-step for this clue was flagged by our checker, so we are not showing it until it is fixed.</p>` });
    return kept;
  }

  // The rungs this clue has. Each rung: {key, label, html}.
  export function ladderSteps(ann, clue) {
    if (!ann) return [];
    // A label is a function of the rung's key and nothing else, because the unbought rungs' names are always on
    // screen: a type-specific name would give away the kind of clue, and a plural the indicator count. The smoke
    // test checks one label per key. Type-specific wording belongs in the body.
    //
    // The labels are the index's words.steps (tools/data/site_words.json). Its order is the ladder's, and the only
    // copy of it: the sort below and the README's numbering take it from there.
    // A label this index lacks (one older than the app) is the rung's key.
    const named = (rungs) => {
      rungs.forEach((s) => { s.label = s.label || rungBase(s.key); });
      return rungs;
    };
    if (ann.seeClue) return named(seeClueSteps(ann, STEP_LABELS));
    const ctx = ladderContext(ann, clue);
    typeStep(ctx);
    definitionStep(ctx);
    indicatorSteps(ctx);
    piecesStep(ctx);
    // Not a cryptic: definition and walkthrough only. A clue with indicators keeps its ladder (straightLadder).
    if (straightLadder(ann)) ctx.steps = ctx.steps.filter((s) => s.key === "definition");
    solutionStep(ctx);
    // Ordered by how much each rung gives away, cheapest first: the indicator leaves the definition to find, and
    // the definition often gives the answer with checkers in the grid. The kind of clue comes after both: before
    // them it is a guess, and after them it is already spent (spentBy).
    //
    // A sort, not reordered pushes: the walkthrough's html asks whether a blocks rung exists, so every rung is
    // built before any is placed.
    const RUNG_ORDER = Object.keys(STEP_LABELS);
    const steps = ann.redo ? withoutRefuted(ctx.steps) : ctx.steps;
    steps.sort((a, b) => RUNG_ORDER.indexOf(rungBase(a.key)) - RUNG_ORDER.indexOf(rungBase(b.key)));
    return named(steps);
  }
