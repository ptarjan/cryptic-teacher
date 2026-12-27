// The steps a clue's ladder has, each with what it says.
import { S } from "./state.js";
import { STEP_LABELS, TIPS } from "./ids.js";
import { esc, escClue, LIST_SEP, preambleReportHTML } from "./text.js";
import {
  ANAGRAM_PART, blockLetters, blockShows, buildingBlocks, CHARADE_MOVED, maskAnswer, movedCharade, partAnagram,
  senseBlocks, splitNames, straightLadder
} from "./blocks.js";
import { annOf, cpToIdx, entryKey } from "./entry.js";
import { PICKABLE } from "./pieces.js";
import { clueText } from "./marks.js";
import { enteredHTML, wordplaySteps } from "./walkthrough.js";
import { builtLetters, formulaOf } from "./formula.js";
import { at } from "./open.js";
import {
  DEVICE_RULES, familyOf, familyRuleHTML, INDICATOR_OPS, indicatorKey, indicatorOps, indicatorRulesHTML, isShown,
  learnHref, rungBase, TYPES
} from "./steps.js";

  // Where the definition sits, and therefore where the wordplay starts. A fair
  // cryptic splits into exactly two parts and finding that seam is most of the
  // battle, so the seam is what this rung should hand over. It is computable
  // from the clue text, which means every clue gets its own sentence instead of
  // one generic sentence about definitions living at one end. Falls back to a bare full stop when the definition has no span in
  // the clue (a blog underline that is not a literal substring) rather than guessing.
  //
  // A link word touching the definition is the seam itself, not wordplay, so it
  // is dropped from the quoted side: "Inventive musician's remote control sound"
  // quotes "remote control sound", never "'s remote control sound".
  function defPlace(clue, def, links) {
    const c = String(clue || "");
    const i = def && def.text && def.at >= 0 ? cpToIdx(c, def.at) : -1;
    if (i < 0 || c.slice(i, i + def.text.length) !== def.text) return ".";
    // A side with no letters in it ("?" or "!" after a definition that ends the
    // clue) is punctuation, not wordplay, so it must not make the seam mid-clue.
    const trim = (s) => {
      const t = s.trim().replace(/^[,;:.—–-]+|[,;:—–-]+$/g, "").trim();
      return /[a-z0-9]/i.test(t) ? t : "";
    };
    const apos = (s) => s.replace(/[‘’]/g, "'").toLowerCase();
    const lws = (links || []).map((w) => apos(String(w || "").trim())).filter(Boolean);
    const unlink = (s, atStart) => {
      for (const w of lws) {
        const k = apos(s);
        // Whole words only: the next character past the link word must not be
        // a letter, so "for" never eats the front of "forest".
        if (atStart && k.startsWith(w) && !/[a-z0-9]/i.test(k.charAt(w.length)) && trim(s.slice(w.length)))
          return trim(s.slice(w.length));
        if (!atStart && k.endsWith(w) && !/[a-z0-9]/i.test(k.charAt(k.length - w.length - 1)) && trim(s.slice(0, -w.length)))
          return trim(s.slice(0, -w.length));
      }
      return s;
    };
    const before = unlink(trim(c.slice(0, i)), false);
    const after = unlink(trim(c.slice(i + def.text.length).replace(/\s*\([^)]*\)\s*$/, "")), true);
    if (!before && !after) return " — which is the whole clue, and that is what makes this one unusual.";
    // The clue is on screen just above, so the wordplay is named by where it
    // sits, never quoted back.
    if (!before) return ", so the clue opens with it and the rest is wordplay.";
    if (!after) return ", right at the end, so everything before it is wordplay.";
    return ", sitting mid-clue, with wordplay either side of it.";
  }


  // The ladder as this clue's solver sees it. A double definition whose
  // definition step is open has already named both halves, which is all the
  // clue-type step could say (its family is "Definitions only"), so the step
  // is dropped rather than left as a tab that adds nothing. One already open,
  // or being asked, stays.
  export function ladderFor(e) {
    const ann = annOf(e);
    const steps = ladderSteps(ann, clueText(e));
    if (!ann || !(ann.type || []).includes("double_definition") || (ann.definitions || []).length < 2) return steps;
    if (!isShown(e, "definition") || isShown(e, "type")) return steps;
    if (S.guessing && S.guessing.key === entryKey(e) && S.guessing.rung === "type") return steps;
    return steps.filter((s) => s.key !== "type");
  }

  // A light whose whole clue is "See 10", clued by the words of the clue at 10 that name it
  // (tools/see_clue.py). `ann` carries only that clue's printed text, `seeAt` (code-point spans of
  // this light's number in it) and this light's own answer: never the other clue's answer. The
  // rungs reuse the definition and walkthrough keys, so the labels stay one per key.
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
  function ladderContext(ann, clue) {
    const t = ann.type || [];
    const isDD = t.includes("double_definition");
    const isCD = t.includes("cryptic_definition");
    const isLit = t.includes("and_lit");
    const isPic = t.includes("rebus");
    const inds = ann.indicators || [];
    const defs = ann.definitions || [];
    const blocks = buildingBlocks(ann);
    // A preamble that swaps wordplay between clues: the wordplay's words (and their `at`) are the
    // source clue's, whose own definition belongs to another answer.
    const wclue = ann.wordplayClue != null ? ann.wordplayClue : clue;
    // Both name one entry: the whole clue is printed at that number, by a preamble that says clues are wrongly numbered.
    const wholeAt = ann.wordplaySource && ann.wordplaySource === ann.definitionSource
      ? ann.wordplaySource.replace("-across", "A").replace("-down", "D") : "";
    const wholeNote = (cls) => `<p class="${cls}">The clue for this answer is printed at ${esc(wholeAt)}: “${escClue(ann.wordplayClue || "")}” (one of the clues the preamble says are wrongly numbered).</p>`;
    const srcNote = wholeAt ? wholeNote("wp-source") : ann.wordplaySource
      ? `<p class="wp-source">The wordplay for this answer is printed in the clue of ${esc(ann.wordplaySource.replace("-across", "A").replace("-down", "D"))}: “${escClue(ann.wordplayClue || "")}” (the preamble swaps wordplay between clues).</p>`
      : "";
    // The mirror: the definition is printed in another entry's clue (the preamble puts it there), this clue's own
    // words being the wordplay.
    const defNote = wholeAt ? wholeNote("def-source") : ann.definitionSource
      ? `<p class="def-source">The definition for this answer is printed in the clue of ${esc(ann.definitionSource.replace("-across", "A").replace("-down", "D"))}: “${escClue(ann.definitionClue || "")}” (the preamble puts a definition in another clue).</p>`
      : "";
    return { ann, clue, t, isDD, isCD, isLit, isPic, inds, defs, blocks, wclue, wholeAt, srcNote, defNote,
             mechanics: mechanismHTML(ann, t), steps: [] };
  }

  // The exact mechanism, held back until every spotting rung is behind the
  // solver — the indicators, the definition and the family, in whatever order
  // the ladder is currently in.
  //
  // Double and cryptic definitions are not exempt from this line. Their
  // family is "Definitions only", whose blurb offers BOTH arms — "either two
  // plain definitions sit side by side, or one sly one describes the answer
  // the long way round" — and never says which arm this clue is, so the family
  // label has not named the type. The name is the missing word.
  //
  // One line of names and nothing else. What each type IS is the same
  // paragraph on every clue of that type, so printed here it would be the
  // tallest thing on the step and the one a returning solver has read most
  // often; each name links to its section of the lesson instead, one tap away
  // for whoever wants it (DEVICE_RULES' `learn`, which the smoke test proves
  // exists). A type with no lesson section is named without a link.
  // A blog's blocks can come without a type it named or spelled out, and a
  // mechanism line with no mechanism in it says nothing.
  function mechanismHTML(ann, t) {
    const typeName = (k) => {
      const name = `<strong>${esc(maskAnswer(TYPES[k] ? TYPES[k].label : k, ann.answer))}</strong>`;
      return DEVICE_RULES[k] ? `<a class="learn-link" href="${learnHref(DEVICE_RULES[k].learn)}">${name}</a>` : name;
    };
    return !t.length ? "" : `<p class="mechanism">Mechanism: ${t.map(typeName).join(" + ")}.</p>`;
  }

  // What kind of clue it is.
  function typeStep({ ann, clue, t, steps }) {
    // Only the dominant family: a headline names one mechanism. The others a
    // compound type is made of still grade right on this rung's quiz
    // (familyAsk), so a solver who names any of them is not marked wrong.
    //
    // The anagram blurb says to check the shuffled letters "add up to the number
    // in brackets", which is false whenever the anagram is only a piece of the
    // answer (CHOMPED: MP inside an anagram of COD HE), and a solver who believes
    // it goes hunting for the missing letters to throw in. So when no anagram the annotation builds
    // is as long as the answer, the rung says the count comes up short instead.
    if (t.length) steps.push({
      key: "type",
      label: STEP_LABELS.type,
      html: [familyOf(t)].map((f) => `<p><strong>${esc(maskAnswer(f.label, ann.answer))}</strong>. ` +
        `${esc(maskAnswer(f.name === "anagram" && partAnagram(ann) ? ANAGRAM_PART
          : f.name === "charade" && movedCharade(ann) ? CHARADE_MOVED : f.blurb, ann.answer))}</p>`).join(""),
      rule: familyRuleHTML(familyOf(t), clue, ann)
    });
  }

  // What the definition rung says, or null for a clue that has no such rung.
  function definitionHTML({ ann, clue, isDD, isCD, isLit, isPic, defs, wholeAt, defNote }) {
    // Where the definition lives. For a double definition the news is not "there
    // are two" — the family rung says that, and says it later — it is WHERE the
    // clue splits, and which sense each half is read in.
    if (ann.definitionSource && defs.length) {
      // The words are another clue's: tell where, and which words, rather than light this clue.
      return defNote + (wholeAt
          ? `<p>${defs.length > 1 ? "The definitions are" : "The definition is"} ${defs.map((d) => `<mark class="def">${escClue(d.text)}</mark>`).join(" and ")}, in that clue. The words printed at this number clue another answer.</p>`
          : `<p>The definition is <mark class="def">${escClue(defs[0].text)}</mark>, in that clue; the words of
          this clue are the wordplay.</p>`);
    } else if (ann.definedByPreamble) {
      // Nothing in the clue to point at, so the rung tells rather than asks. A puzzle that
      // prints no preamble names the clue that states its theme (`themeClue`).
      const theme = !S.P.preamble && !S.P.preambleReport &&
        S.P.entries.find((x) => `${x.number}-${x.direction}` === S.P.themeClue);
      if (S.P.preambleReport) {
        return `<p>No words in this clue define the answer: the puzzle's special instructions do.
          ${preambleReportHTML(S.P.preambleReport)}</p>`;
      }
      return theme
          ? `<p>No words in this clue define the answer: the puzzle's theme does, stated in the clue of ${
            esc(S.P.themeClue.replace("-across", "A").replace("-down", "D"))}: <q>${escClue(theme.clue.text)}</q></p>`
          : `<p>No words in this clue define the answer: the puzzle's preamble
          does: <q>${esc(S.P.preamble || "")}</q></p>`;
    } else if (ann.wordplayOnly && !defs.length) {
      // An old-style clue that is wordplay from end to end: nothing to underline,
      // so the rung tells rather than asks, and the ladder moves on to the parts.
      return `<p>No words in this clue define the answer: every word of it is wordplay,
          and the wordplay alone gives the answer.</p>`;
    } else if (!defs.length && isPic) {
      // A rebus defines nothing. The rung says so without naming the
      // family, which is the type rung's to sell.
      return `<p>No words in this clue define the answer: every character in it is wordplay,
          and none of it is an instruction to follow.</p>`;
    } else if (!defs.length) {
      // A blog fact with a type and no clean underline: no definition rung.
      return null;
    } else if (isDD && defs.length >= 2) {
      // Three senses or more: the split names the first two, and the rest are
      // building blocks the split did not mention (senseBlock), except on a
      // ladder with no blocks rung, where it names them all (splitNames).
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
      // Say WHERE the definition sits and WHERE the wordplay therefore starts:
      // the split point is the actual solving move, and it is computable from the
      // clue text we already have.
      return `<p>The definition is <mark class="def">${escClue(defs[0].text)}</mark>${defPlace(clue, defs[0], ann.linkWords)}</p>`;
    }
  }

  // Where the definition is, and which words only join.
  function definitionStep(ctx) {
    const { ann, steps } = ctx, html = definitionHTML(ctx);
    if (html !== null) steps.push({ key: "definition", label: STEP_LABELS.definition, html });

    // `linkWords` names the connective words that carry no wordplay at all,
    // which is the commonest reason a beginner keeps hunting for a mechanism
    // that was never there. It hangs off the definition rung because it is about
    // the CLUE, and a solver can act on it without knowing the answer.
    //
    // A definition's `note` does not hang here: it explains why the definition
    // does not agree with the ANSWER ("payment" for PEANUTS, singular for a
    // plural), so it is written about the answer, and a note comparing the answer
    // to the definition is not an early hint, whatever words it uses. It renders
    // beside definitionFit on the walkthrough rung, where the answer is already
    // on the table.
    const defStep = steps[steps.length - 1];
    if ((ann.linkWords || []).length && defStep) {
      const lw = ann.linkWords.map((w) => `<mark class="link">${escClue(w)}</mark>`).join(LIST_SEP);
      defStep.html += `<p class="muted">${lw} ${ann.linkWords.length > 1 ? "are link words" : "is a link word"}:
        no letters.</p>`;
    }
  }

  // Indicators only exist for some clue types — no rung that says "none".
  // Each indicator is a unit of its own (indicatorKey): one step, one hint,
  // opened free by a right Lock in on its own words.
  function indicatorSteps({ ann, clue, t, inds, srcNote, steps }) {
    if (!inds.length) return;
    // A blog marks its indicators and credits them to a mechanism only when
    // it names a single type, so pairing its words with operations would guess.
    const ops = ann.fromBlog ? [] : indicatorOps(t, ann.blocks || []);
    // The rung says what each indicator DOES, from its `for` (the operation it
    // asks for) and nothing the model wrote. An indicator's own `note` explains
    // why these words signal it by naming the word it acts on or what that word
    // means, and one hint buys one unit: that is the pieces' to give. Only
    // the Solution's step-by-step may show it (wordplaySteps decides when). The
    // type-derived sentences below are the same on every clue of a type, so they
    // are said only when an indicator has no operation of its own.
    const said = (i) => {
      const op = INDICATOR_OPS.find(([o]) => o === i.for);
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
        // A compound type has more than one operation and usually more than one
        // indicator. The list is counted off the ops rather than written into
        // the sentence, so the number always matches what is printed.
        const HOWMANY = ["no", "one", "two", "three", "four", "five", "six"];
        html = `<p>${marks} — this clue does ${HOWMANY[ops.length] || ops.length} things, and
            the indicators are what tell them apart:</p><ul>${ops.map(([, op]) => `<li>${op}</li>`).join("")}</ul>
            <p class="muted">Your job here is to work out which word asks for which.</p>`;
      } else {
        // One indicator of several: the list of every operation would be the
        // other indicators' hint, so it says only what this one is for.
        html = `<p>${marks} — ${list.length > 1 ? "these tell" : "this tells"} you
            what to do with the rest of the wordplay.</p>`;
      }
      // Where only some indicators can be explained, the generic wording carries
      // the rest and the explained ones are listed under it.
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
  function piecesStep({ ann, isDD, isCD, blocks, srcNote, mechanics, steps }) {
    // On a cryptic definition the rung is named for the only honest job it has:
    // splitting a clue that does not split into letters into the two ideas the
    // setter fused together. What each block may show is blockLetters'.
    const shows = (b) => blockShows(ann, b);
    if (!blocks.some(shows)) return;
    // Which pieces were conventions rather than deductions.
    //
    // Charade is our commonest clue type, and the hard part is never spotting
    // that it IS one — it is knowing that "sailor" is AB because the
    // convention says so. No amount of staring derives that, so a rung that
    // hands over the letters without saying which were knowledge leaves the
    // solver unable to tell "think harder" from "look this up once, own it
    // forever".
    //
    // The letters themselves carry that, and nothing else does: a linked AB
    // is one the glossary can explain, an unlinked one was worked out here.
    // A sentence underneath repeating the same pairs would be a second reading
    // of something already on the screen, so the abbreviation itself is linked.
    const glossaryHref = (b) => {
      const letters = (b.gives || "").toUpperCase();
      const meanings = typeof ABBREVIATIONS === "undefined" ? null : ABBREVIATIONS[letters];
      if (!meanings || !b.clueFragment) return null;
      // Whole words only: "one" must not fire inside "money", nor "me" inside
      // "some". The meanings are data, so they get escaped before they are a
      // pattern.
      const frag = b.clueFragment.toLowerCase();
      const word = meanings.find((m) =>
        new RegExp(`\\b${m.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}\\b`).test(frag));
      // Kept in step with the id tools/build_abbreviations.py writes onto
      // that word's cell on /abbreviations/; tools/smoke_test.js fails if the
      // two ever disagree.
      return word
        ? at("abbreviations/#abbr-"
          + word.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""))
        : null;
    };
    const pieces = blocks.map((b) => {
      let s = "<li>";
      if (b.clueFragment) s += `“${escClue(b.clueFragment)}”`;
      // A block on a redacted word: its `gives` is the word the black block hides.
      if (/^\$+$/.test(b.clueFragment || "") && b.gives) s += ` <span class="muted">the redacted word</span> <strong>${esc(b.redacted || b.gives)}</strong>`;
      // A homophone's whole mechanism is the word you say aloud: “Cockney mob”
      // → OARED needs HORDE and the dropped aitch shown. So the sounded form
      // gets its own arrow, ahead of the letters it turns into, and the
      // validator refuses a sound clue that has none.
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
    // The rung is paced: `pieces` is handed over one at a time, and only the
    // panel knows how many are out yet (panelview.js paceOf). `html`
    // stays the whole rung so that anything reading a step's content — the
    // static pages, the Python port — sees the rung entire.
    //
    // The ring waits for the last piece. It is a workbench for the assembly,
    // and offering it while pieces are still in the box invites the solver to
    // shuffle letters they have not been given yet.
    steps.push({
      key: "blocks",
      label: STEP_LABELS.blocks,
      lead: srcNote + mechanics,
      // Said even where the lead is not: the pieces quote words from there.
      source: srcNote,
      // The type rung of a double/cryptic definition names only the family
      // ("Double or cryptic definition"), so this line is the one naming which.
      leadAlways: isDD || isCD,
      pieces,
      html: srcNote + mechanics + `<ul>${pieces.join("")}</ul>`
    });
    // The type rung carries the formula whenever the blocks rung it hands
    // pieces to exists. It is data, not html: which chips are taken is the
    // panel's to know (formulaHTML). The label and the family line are as
    // they were, so nothing about the rung's name depends on the clue.
    // The blocks rung carries the same data and is where the chips are taps.
    const typed = steps.find((s) => s.key === "type");
    if (blocks.length <= PICKABLE) {
      const formula = formulaOf(ann, blocks);
      if (typed) typed.formula = formula;
      steps.find((s) => s.key === "blocks").formula = formula;
    }
  }

  // The Solution: the derivation step by step, and why the answer fits the definition.
  function solutionStep({ ann, isLit, wclue, srcNote, mechanics, steps }) {
    // The half of the clue that isn't mechanical.
    //
    // The blocks spell the answer OUT of the wordplay and the definition rung
    // points at the words, but neither joins the two ends:
    // why do those words mean this answer? That link is
    // where the actual vocabulary of cryptics lives — a definition by synonym,
    // by example, by a sense of the word nobody uses outside crosswords — and
    // it is exactly what a solver is missing when they have the right letters
    // and no confidence in them. It goes LAST, immediately before the answer,
    // because it is the step that turns a spelling into a solve.
    const prose = { ...(ann.explanation || {}) };
    // What the walkthrough builds and names: the word the clue solves to. Where the grid holds it
    // altered (alteration), only enteredHTML's line shows the entered form.
    const word = builtLetters(ann);
    // The line prints "definition → ANSWER:" itself, so a fit that opens with its
    // own "definition -> ANSWER:" echo (a model slip; tools/annotate_prompt.md
    // forbids it) loses that prefix instead of showing it twice.
    if (prose.definitionFit) {
      const ans = [word, ann.answer].map((a) => String(a || "").replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|");
      prose.definitionFit = prose.definitionFit.replace(
        new RegExp(`^[^:]{0,160}?\\s*(?:->|→|=>)\\s*(?:${ans})\\s*:\\s*`, "i"), "");
    }
    // An &lit's definition is the whole clue, so its straight reading is the
    // surface reading: one sentence, printed once under "What it seems to say"
    // (the surface when the annotation has one, else the fit, which is the same
    // reading), and the fit line becomes a single sentence naming the answer.
    // Printing the clue again as a highlighted definition would be its third
    // appearance on the screen.
    const andLit = isLit && !ann.definedByPreamble;
    if (andLit && !prose.surface && prose.definitionFit) prose.surface = prose.definitionFit;
    const fit = andLit
      ? `<p class="def-fit"><b class="wt-part">Why that's the answer</b>The whole clue is the definition too:
        read straight, it describes <span class="gives">${esc(word)}</span>.</p>`
      : prose.definitionFit && ann.definedByPreamble
      ? `<p class="def-fit"><b class="wt-part">Why that's the answer</b>the ${S.P.preamble ? "preamble" : S.P.preambleReport ? "special instructions" : "theme"} →<span class="gives">${esc(word)}</span>: ${esc(prose.definitionFit)}</p>`
      : prose.definitionFit
      ? `<p class="def-fit"><b class="wt-part">Why that's the answer</b>${(ann.definitions || []).map((d, k) =>
          `<mark class="${k ? "def2" : "def"}">${escClue(d.text)}</mark>`).join(" and ")
        } → <span class="gives">${esc(word)}</span>: ${esc(prose.definitionFit)}</p>`
      : "";
    // Why the definition may fairly disagree with the answer in number or part of
    // speech — a footnote to the fit, so it sits with it rather than two rungs above.
    const note = (ann.definitions || []).filter((d) => d.note)
      .map((d) => `<p class="def-note">${esc(d.note)}</p>`).join("");
    // Two labelled parts, each shown only when it is actually there. What the
    // clue PRETENDS to say and what it is DOING are different things, and one
    // label over both would be wrong whichever word it used: "The trick" over a
    // sentence about the surface reads as a mislabel, and "The surface" over a
    // convention ("Rivers are the crossword's favourite three-letter filler")
    // would be a lie. Which is present is a fact about the annotation, not a
    // guess about its prose — no phrase list can tell a surface sentence from a
    // mechanical one — so `explanation.surface` is its own field and the labels follow it.
    // Clues with no surface apart from their mechanism (double definitions,
    // cryptic definitions, idioms) have none and show "The trick" alone.
    const joke = prose.surface
      ? `<p><b class="wt-part">What it seems to say</b>${esc(prose.surface)}</p>` : "";
    // A blog-derived ladder stops at what the blogger marked; the rest of the
    // explanation is theirs, and the panel links to it (blogCreditHTML).
    const wp = ann.fromBlog || straightLadder(ann) ? { lines: [], assembly: [], liberties: [] }
      : wordplaySteps(ann.wordplay, word, wclue, ann.linkWords);
    const libHTML = wp.liberties.map((l) => `<p class="liberty">${esc(l)}</p>`).join("");
    const olHTML = (ls) => ls.length ? `<div class="wp-steps"><b class="wt-part">Step by step</b><ol>${ls.join("")}</ol></div>` : "";
    // A clue that builds the answer a second way (`alsoWordplay`): every rung above shows the first
    // route; the walkthrough adds the others' steps under their own heading.
    const alsoSteps = ann.fromBlog || straightLadder(ann) ? []
      : (ann.alsoWordplay || []).map((t) => wordplaySteps(t, word, wclue, ann.linkWords)).filter((w) => w.lines.length);
    const alsoHTML = alsoSteps.length
      ? `<div class="wp-steps"><b class="wt-part">The clue builds it a second way</b>${alsoSteps.map((w) => `<ol>${w.lines.join("")}</ol>`).join("")}</div>` : "";
    const wpHTML = olHTML(wp.lines) + libHTML + alsoHTML;
    const hasBlocks = steps.some((s) => s.key === "blocks");
    // The model's walkthrough sentence is the same derivation in prose. Where
    // the tree gives numbered steps, they have said it, so the sentence is
    // dropped rather than shown as a second telling under "Why"; it is the
    // explanation only where there are no steps (a cryptic definition, a rebus,
    // a clue with no tree), as "The trick". Decided on wp.lines, not on the
    // part shown, so the version after the Pieces step agrees with the other.
    const trick = prose.walkthrough && !wp.lines.length
      ? `<p><b class="wt-part">The trick</b>${esc(prose.walkthrough)}</p>` : "";
    // A mark's label with what it means, as a tooltip and as the text a tap opens; the label alone
    // when this index has no words for it.
    const mark = (label, tip) => (tip ? `<summary title="${esc(tip)}">${label}</summary>${esc(tip)}` : `<summary>${label}</summary>`);
    // The "Nice clue" mark (ann.nice, set at build by tools/nice_clue.py). It lives in the
    // walkthrough and nowhere earlier: that rung gives the answer, and the mark would hint
    // that the definition is a pun. A <details> so a tap shows what it means, as a hover does.
    const nice = ann.nice
      ? `<details class="nice-clue">${mark("Nice clue", TIPS.nice)} <a href="${at("enjoyment/#nice-clue")}" target="_blank" rel="noopener">How this is decided</a></details>` : "";
    // "Solvers' pick" (ann.pick, set at build from tools/data/solver_picks.json): two or more
    // commenters on the blogs, or Cracking the Cryptic, singled the clue out. Shown the same way and in the same place, and
    // for the same reason; a clue with both marks shows them side by side in one row.
    const pick = ann.pick
      ? `<details class="nice-clue pick-clue">${mark("Solvers' pick", TIPS.pick)} <a href="${at("enjoyment/#solvers-pick")}" target="_blank" rel="noopener">How this is decided</a></details>` : "";
    const marks = nice || pick ? `<div class="clue-marks">${nice}${pick}</div>` : "";
    const wtBody = (wpPart, mech) => mech + joke + wpPart + trick + fit + note +
      // The fit line above already names the answer; print it once.
      (fit ? "" : `<p>Answer: <span class="gives">${esc(word)}</span></p>`) + enteredHTML(ann) + marks;
    if (!ann.fromBlog) steps.push({
      key: "walkthrough",
      label: STEP_LABELS.walkthrough,
      // Where this clue is printed comes first: it is what the words below are quoted from.
      html: srcNote + wtBody(wpHTML, hasBlocks ? "" : mechanics),
      source: srcNote,
      // The same rung when the building blocks are open above it: the pieces
      // are not listed a second time, only how they join (panelview.js paceOf).
      afterBlocks: hasBlocks ? wtBody(olHTML(wp.assembly) + libHTML + alsoHTML, "") : null
    });
  }

  // A clue the checker has flagged (ann.redo, from tools/data/shape_reannotate.json
  // at build) has a known-bad step-by-step: the building blocks go and the
  // walkthrough says so instead. The definition, indicators, type, letter
  // reveal and wheel are untouched.
  function withoutRefuted(steps) {
    const wt = steps.find((s) => s.key === "walkthrough");
    const kept = steps.filter((s) => s.key !== "blocks" && s.key !== "walkthrough");
    // The formula hands its pieces to the blocks rung, which is gone.
    kept.forEach((s) => { delete s.formula; });
    if (wt) kept.push({ key: "walkthrough", label: wt.label,
      html: `<p class="redo-note"><b class="wt-part">Being rewritten</b>This hint is being rewritten. The step-by-step for this clue was flagged by our checker, so we are not showing it until it is fixed.</p>` });
    return kept;
  }

  // Build the rungs this particular clue deserves. Each rung: {key, label, html}.
  export function ladderSteps(ann, clue) {
    if (!ann) return [];
    // Every rung is NAMED for the question it asks, never for the answer it is
    // about to give, because the unbought rungs' names are on screen the whole
    // time — that is how you choose which to buy. A name that carries its type
    // ("How can the whole clue be the definition?" on an &lit, "Where does the
    // clue split?", "What each half means") announces, on the button for a hint
    // nobody has paid for, what kind of clue it is, which on a semi-&lit hidden
    // word is the entire solve; an indicator label that varies between
    // singular and plural hands over the count.
    //
    // So a label is a function of the rung's key and nothing else, and the
    // smoke test holds the corpus to exactly that: one label per key, across
    // every annotated clue there is. Type-specific wording belongs in the body,
    // which is what you are paying for.
    //
    // The labels are the index's words.steps (tools/data/site_words.json), written in ladder
    // order, and that order is the only copy of it: the sort below and the README's numbering
    // both take it from there.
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
    // A puzzle that is not a cryptic: the definition and the walkthrough
    // (straightLadder). Dropping the rung that sells a clue's indicator would
    // leave a paid-for hint off the screen, so a clue with one keeps its ladder.
    if (straightLadder(ann)) ctx.steps = ctx.steps.filter((s) => s.key === "definition");
    solutionStep(ctx);
    // Ordered by how much each rung gives away, cheapest first — not by the
    // order the rungs are built in, and not by the order people solve in.
    // The indicator is the cheap one: it names the mechanism and leaves the
    // definition to find, which is most of the skill. Naming the definition
    // hands that half over, and with checkers in the grid it often hands over
    // the answer with it, so it goes second. The kind of clue is not asked
    // before either of them: from a cold read that is a guess between seven
    // families, and it usually arrives already spent (see spentBy), which is
    // the honest outcome — a solver who has named the indicator and the
    // definition has worked the family out and should not be sold it.
    //
    // A sort, not a reordered set of pushes: the walkthrough's html asks whether
    // a blocks rung exists, so every rung has to be built before any is placed.
    // The order itself is STEP_LABELS' own, not a second list beside it — a literal
    // array here would be a copy that can drift from the live ladder.
    const RUNG_ORDER = Object.keys(STEP_LABELS);
    const steps = ann.redo ? withoutRefuted(ctx.steps) : ctx.steps;
    steps.sort((a, b) => RUNG_ORDER.indexOf(rungBase(a.key)) - RUNG_ORDER.indexOf(rungBase(b.key)));
    return named(steps);
  }
