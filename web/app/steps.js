// Which steps are open, which may be asked for, and the words on them.
import { S } from "./state.js";
import { esc } from "./text.js";
import { beacon } from "./count.js";
import { blocksAt, hintLevels, hintsShown } from "./hints.js";
import { maskAnswer } from "./blocks.js";
import { annOf, entryKey } from "./entry.js";
import { lastPiece, pieceOut, piecesToSell } from "./pieces.js";
import { clueText } from "./marks.js";
import { INDEX, TIPS } from "./ids.js";
import { saveState } from "./progress.js";
import { nuxRungTaken } from "./newcomer.js";
import { groupSolved } from "./check.js";
import { ladderFor, ladderSteps } from "./ladder.js";
import { helpTarget } from "./help.js";
import { addressUrl } from "./open.js";

  // ---------- hint ladder ----------
  // The ladder is BUILT PER CLUE, not fixed: a rung only exists if it has
  // something to say. A double definition has no indicators, so it gets no
  // "spot the indicator" rung, and
  // its rungs are worded for two definitions rather than one. See docs/APP.md.
  export const FILL_LABEL = "Reveal answer";

  // The clue types and their families, from tools/data/clue_types.json by way
  // of the list. An annotation's `type` is an array of type names.
  //
  // The type rung must not hand the mechanism over. It names the FAMILY — the
  // shape of the job — and the precise (honest, compound) type is held back
  // until the building-blocks rung. The families are in precedence order: the
  // first one a compound type uses is the one the rung names. See docs/APP.md.
  //
  // A family's `n` is how many annotated clues in puzzles/ it is a correct
  // answer for — grading accepts every family a compound type uses, so that is
  // the count a solver's odds actually run on. It orders the chips, not the
  // families; the index sums it from the rows (clue_types.with_counts) and the
  // smoke test recounts the corpus and fails if a share has drifted.
  export const TYPES = Object.fromEntries(INDEX.clueTypes.types.map((t) => [t.name, t]));
  const FAMILIES = INDEX.clueTypes.families;

  // The chips the type rung offers, commonest first. The families are in
  // precedence order, so that order cannot also be the order a solver reads: read
  // as one it would open with "Definitions only" and "&lit", which are among the
  // rarest families, in front of every solver on every clue.
  //
  // A family that names a `picker` -- rebus, reverse clue -- has no chip of its
  // own: a clue of that family is answered by the chip `picker` names, while the
  // hint, the walkthrough and the explanation still name the real type. It is
  // declared, not measured from `n`: the chips are the vocabulary the site
  // teaches, and a share of the corpus moves as puzzles are annotated. See
  // docs/APP.md.
  const PICKED = FAMILIES.filter((f) => !f.picker);
  export const FAMILY_CHIPS = PICKED.slice().sort((a, b) => b.n - a.n).map((f) => f.label);
  export function pickerOf(f) {
    return f.picker ? FAMILIES.find((g) => g.name === f.picker) : f;
  }

  // Every family a compound type actually uses, dominant one first. A clue can be
  // more than one thing at once, and on a type like "charade with
  // alternate letters" both answers are the truth. The ladder still NAMES one,
  // because a headline has to pick, but marking the others wrong teaches the
  // solver that a clue has exactly one mechanism, which is the opposite of what
  // this rung is for.

  export function familiesOf(types) {
    const used = new Set((types || []).map((t) => TYPES[t].family));
    return FAMILIES.filter((f) => used.has(f.name));
  }
  // Every type belongs to a family, so any non-empty type has one.
  export function familyOf(types) {
    return familiesOf(types)[0];
  }

  // What an indicator actually INSTRUCTS in this clue. How to recognise the
  // device next time is DEVICE_RULES', below. A line like "these tell you what to do with the rest" is true of
  // every indicator in every clue ever written — content-free, and a rung the
  // solver spends a hint on. The operation is derivable from the type we
  // already store, so this costs nothing and cannot drift from the annotation.
  //
  // Plain language, not the jargon: "rearrange the letters it points at" rather
  // than "anagram indicator". The precise mechanism is still held back for the
  // building-blocks rung (see `mechanics`), and naming the job is the teaching
  // content — naming the term would only be the label.
  export const INDICATOR_OPS = [
    ["anagram", "rearrange the letters it points at"],
    ["composite_anagram", "rearrange the letters it points at, once the extra letters the clue names are taken out of them"],
    ["container", "put one piece inside another"],
    ["reversal", "write a piece backwards"],
    ["deletion", "drop letters from a word"],
    ["hidden_word", "find a run of letters already sitting in the clue"],
    ["homophone", "take how a word sounds, not how it is spelled"],
    ["spoonerism", "swap the opening sounds of two words"],
    ["alternate", "take every other letter"],
    ["regular", "count through the letters at a fixed step and keep the ones you land on"],
    ["first", "take the opening letter of the words it points at"],
    ["last", "take the final letter of the words it points at"],
    ["middle", "take just the middle of a word"],
    ["outer", "keep only the outside letters of a word"],
    ["cycling", "move letters from one end to the other, keeping their order"],
    ["move", "take a letter out of a word and put it back somewhere else in that word"],
    ["substitution", "swap one letter or chunk for another"],
    ["palindrome", "check that the answer reads the same in both directions"],
    ["letter_selection", "keep only some of the letters of the words it points at"]
  ];
  // A clue's operations in the order its type applies them. The rows are keyed
  // by type name, except that a letter selection is keyed by what its blocks
  // `select`, falling back to the general letter_selection row.
  export function indicatorOps(types, blocks) {
    const row = (k) => INDICATOR_OPS.find(([o]) => o === k);
    const selects = [...new Set(blocks.map((b) => b.select).filter((v) => row(v)))];
    return types.flatMap((k) => k !== "letter_selection" ? [k] : selects.length ? selects : [k])
      .map(row).filter(Boolean);
  }

  // The reusable rule for each device: what its indicator words usually mean
  // and other words that do the same job, so a hint about one clue leaves the
  // solver something to bring to the next. Keyed by clue type, the value an
  // indicator's `for` holds; `learn` is the id of that device's section in
  // tools/tutorial.html, which /learn/ renders (tools/smoke_test.js checks
  // every one exists). The indicator rung shows the rule beside the
  // indicators, and the finish recap links each device it counts to its section.
  //
  // Fixed text written once for every clue, so it is masked and filtered like
  // the family blurbs: `also` drops any word printed in this clue (on the type
  // rung that would point at the indicator, which is another rung's work) and
  // the line goes through maskAnswer.
  export const DEVICE_RULES = {
    anagram: { learn: "anagram", means: "shuffle the letters of the words beside it",
      also: ["broken", "wild", "mixed", "novel", "drunk", "poorly", "off", "about"] },
    charade: { learn: "charade", means: "put two pieces side by side in the order it says",
      also: ["after", "before", "with", "by", "next to", "following", "on (in a down clue)"] },
    container: { learn: "container", means: "put one piece inside another",
      also: ["in", "about", "around", "holding", "eating", "embracing", "outside", "swallowing"] },
    reversal: { learn: "reversal", means: "read a piece backwards",
      also: ["back", "returned", "recalled", "over", "around", "up (in a down clue)", "rising (in a down clue)"] },
    deletion: { learn: "deletion", means: "drop letters from a word",
      also: ["headless (the first)", "endless (the last)", "heartless (the middle)", "nearly (the last)", "short", "without"] },
    substitution: { learn: "substitution", means: "swap one letter or piece for another",
      also: ["for", "replacing", "instead of", "in place of", "changing"] },
    palindrome: { learn: "palindrome", means: "the answer reads the same both ways",
      also: ["either way", "both ways", "back and forth", "from either end"] },
    cycling: { learn: "cycling", means: "move a letter from one end of a word to the other",
      also: ["cycling", "rotated", "circulating", "going round", "first to last"] },
    move: { learn: "move", means: "take a letter out of a word and put it back somewhere else in that word",
      also: ["dropping", "moving", "shifted", "going down (in a down clue)", "going up (in a down clue)", "to the right"] },
    hidden_word: { learn: "hidden-word", means: "the letters are already written inside the clue, across the word breaks",
      also: ["in", "some", "part of", "held by", "within", "a bit of", "partly"] },
    letter_selection: { learn: "letter-selection", means: "keep only some letters: the first, last, middle or every other one",
      also: ["initially", "leaders", "finally", "ends", "heart of", "oddly", "regularly", "edges"] },
    homophone: { learn: "homophone", means: "take how a word sounds, not how it is spelled",
      also: ["we hear", "reportedly", "on the radio", "said", "aloud", "announced", "they say"] },
    spoonerism: { learn: "spoonerism", means: "swap the opening sounds of two words",
      also: ["Spooner", "Spooner's", "the Reverend says"] },
    double_definition: { learn: "double-definition", means: "two meanings of one word sit side by side",
      also: ["and", "or", "for", "is", "with"] },
    cryptic_definition: { learn: "cryptic-definition", means: "a word is used in an odd sense",
      also: ["a question mark at the end"] },
    and_lit: { learn: "and-lit", means: "the whole clue is both the wordplay and the definition",
      also: ["an exclamation mark at the end"] },
    rebus: { learn: "rebus", means: "describe the picture the letters make, and the description is the answer",
      also: ["a clue with no lower-case letters", "a question mark at the end"] },
    composite_anagram: { learn: "composite-anagram", means: "the letters beside it are the answer plus some extra letters, shuffled together: take the extras out, then rearrange what is left",
      also: ["broken", "wild", "mixed", "novel", "drunk", "poorly", "off", "about"] },
    reverse_clue: { learn: "reverse-clue", means: "the clue is what the answer's wordplay would produce, so run the wordplay forwards from the answer's pieces",
      also: ["a question mark at the end", "a clue that reads like an instruction but names the result"] }
  };
  // The type rung names only the family, so its rule is the family's: how to
  // spot one next time, without saying which member this clue is. `learn` is
  // where the family's sections start in the lesson.
  const FAMILY_RULES = {
    definition: { learn: "double-definition",
      spot: "suspect one when the clue is short and no word reads as an instruction; a question mark often flags the playful kind",
      also: [] },
    and_lit: { learn: "and-lit",
      spot: "suspect one when the whole clue is wordplay and yet still describes a single thing; an exclamation mark often flags it",
      also: [] },
    rebus: { learn: "rebus",
      spot: "suspect one when the clue has no ordinary words: only capitals, figures and symbols",
      also: [] },
    reverse: { learn: "reverse-clue",
      spot: "suspect one when the clue reads like a piece of wordplay yet the definition leaves nothing else to build: try splitting the answer so its halves, put through the operation the clue describes, give the clue's words",
      also: [] },
    anagram: { learn: "anagram",
      spot: "look for a word suggesting mess or change beside a run of letters to shuffle",
      also: ["broken", "wild", "mixed", "novel", "drunk"] },
    homophone: { learn: "homophone",
      spot: "listen for a word about hearing or speaking, and say the piece beside it aloud",
      also: ["we hear", "reportedly", "on the radio", "said"] },
    charade: { learn: "charade",
      spot: "split the wordplay into short words you can swap for synonyms or abbreviations, and join them left to right",
      also: ["with", "after", "before", "by"] },
    change: { learn: "container",
      spot: "look for a word that says put inside, turn back or cut short, and apply it to the piece next to it",
      also: ["in", "eating", "returned", "up (in a down clue)", "endless", "headless"] },
    selection: { learn: "hidden-word",
      spot: "look for a word saying the letters are already there: hidden in the words beside it, or their first, last or alternate letters",
      also: ["some", "part of", "held by", "initially", "finally", "oddly"] }
  };
  // The INDICATOR_OPS rows that are kinds of letter selection, not types.
  const SELECT_OPS = ["alternate", "regular", "first", "last", "middle", "outer"];
  // The words of `also` this clue does not print and that are not the answer.
  function ruleAlso(also, clue, ann) {
    const said = new Set((String(clue || "") + " " + String(ann.answer || ""))
      .toLowerCase().match(/[a-z']+/g) || []);
    return also.filter((w) => !(w.replace(/\s*\(.*\)$/, "").toLowerCase()
      .match(/[a-z']+/g) || []).every((x) => said.has(x)));
  }
  // A device's section of the lesson. Resolved against the front door like
  // every URL the app builds (addressUrl): a bare "learn/#x" in the hint panel
  // resolves against the address bar, which says /puzzles/<id>/ once a puzzle
  // is chosen, and 404s at /puzzles/<id>/learn/.
  export function learnHref(section) { return esc(addressUrl("learn/") + "#" + section); }
  function ruleHTML(text, also, learn, clue, ann) {
    const more = ruleAlso(also, clue, ann);
    return `<span class="device-rule">${esc(maskAnswer(
      text + (more.length ? `; also: ${more.join(", ")}` : "") + ".", ann.answer))}
      <a class="learn-link" href="${learnHref(learn)}">More in the lesson</a></span>`;
  }
  // A rung's general rule sits behind a small chip at the end of its last line,
  // so the rung is no taller until the solver asks for it. `rulesOpen` holds
  // "<entry key>|<rung key>" for each rule opened by a tap on #hint-body.
  export const rulesOpen = new Set();
  // Quiet notes: before a clue is solved only one step's note shows, the one
  // picked on the step track (the tabs). Without a pick it is the current step
  // (the last clue step opened). tabPick holds the pick; its key carries the
  // current step, so a pick lapses when the next step opens. Session only,
  // never saved.
  export const tabPick = new Map();
  function currentStep(e) {
    const r = shownRungs(e).filter((k) => k !== ANSWER_RUNG);
    return r.length ? r[r.length - 1] : "";
  }
  export const tabKeyOf = (e) => entryKey(e) + "|" + currentStep(e);
  // What is pending on the clue (a question, or the wheel): a pick is only
  // good while this is unchanged, so asking a question or opening the wheel
  // brings that panel back to the front.
  export const pendingSig = () => (S.guessing ? S.guessing.rung + ":" + (S.guessing.step || 0) : "") + "|" + (S.wheelOn || "");
  export function pickedStep(e) {
    const p = tabPick.get(tabKeyOf(e));
    return p && p.sig === pendingSig() && shownRungs(e).includes(p.note) ? p.note : "";
  }
  export function selectedStep(e) {
    return pickedStep(e) || currentStep(e);
  }
  export function withRuleChip(html, rule, rung, open) {
    if (!rule) return html;
    const chip = `<button type="button" class="rule-chip" data-rule="${rung}" aria-expanded="${open}"
      aria-label="${open ? "Hide" : "Show"} the general rule">rule</button>${open ? rule : ""}`;
    const end = html.match(/<\/(p|li)>(\s*<\/ul>)?\s*$/);
    return end ? `${html.slice(0, end.index)} ${chip}${html.slice(end.index)}` : `${html}<p>${chip}</p>`;
  }
  // The indicator rung's rules: one line per device, naming this clue's words
  // for it. The device is the indicator's own `for`; without one, the clue's
  // single operation, when it has exactly one.
  export function indicatorRulesHTML(ann, clue, ops) {
    const one = ops.length === 1 ? ops[0][0] : "";
    const fallback = SELECT_OPS.includes(one) ? "letter_selection" : one;
    const byKind = new Map();
    for (const i of ann.indicators || []) {
      const kind = DEVICE_RULES[i.for] ? i.for : DEVICE_RULES[fallback] ? fallback : "";
      if (!kind) continue;
      if (!byKind.has(kind)) byKind.set(kind, []);
      byKind.get(kind).push(i.text);
    }
    return [...byKind].map(([kind, words]) => {
      const r = DEVICE_RULES[kind];
      const who = words.map((w) => `“${w}”`).join(" and ");
      return ruleHTML(`${who} usually ${words.length > 1 ? "mean" : "means"}: ${r.means}`,
        r.also, r.learn, clue, ann);
    }).join("");
  }
  export function familyRuleHTML(family, clue, ann) {
    const r = FAMILY_RULES[family.name];
    return r ? ruleHTML(`Next time, ${r.spot}`, r.also, r.learn, clue, ann) : "";
  }

  // The whole answer isn't a teaching rung — it's the end of the road — but it
  // shares the ladder's bookkeeping so it counts against the score like one.
  export const ANSWER_RUNG = "answer";
  // Which rungs are up for this clue. A save that holds the legacy high-water
  // integer is migrated lazily here rather than in restoreState(): converting "level 3" into
  // rung keys needs ladderSteps(), which needs the annotation, and at restore
  // time the model isn't built yet. Reading is the first moment both exist.
  export function shownRungs(e) {
    const key = entryKey(e);
    if (!hintsShown[key]) {
      const old = hintLevels[key] || 0;
      hintsShown[key] = old > 0
        ? ladderSteps(annOf(e), clueText(e)).slice(0, old).map((s) => s.key).concat(
            old > ladderSteps(annOf(e), clueText(e)).length ? [ANSWER_RUNG] : [])
        : [];
    }
    return hintsShown[key];
  }
  export const isShown = (e, rung) => shownRungs(e).indexOf(rung) >= 0;
  // Whether Pieces is open with a piece still to give. The ladder has to hold the
  // step: a clue flagged since the solver opened it (ladderSteps' ann.redo) has
  // none, and its save still says "blocks" is shown.
  export const piecesOpen = (e) => !groupSolved(e) && isShown(e, "blocks") && piecesToSell(e) > 0
    && ladderFor(e).some((s) => s.key === "blocks");

  // Tiers, not a chain, and not a free-for-all either. Inside a tier the order
  // is the solver's business; across tiers it can't be, because a later rung
  // contains the earlier ones' answers — the building blocks name the
  // definition and the indicators on the way to spelling out the wordplay, and
  // the walkthrough hands over everything. Unrestricted choice
  // would put "skip to the walkthrough" one click from cold,
  // which isn't a ladder at all. So: pick freely among the things the clue
  // asks you to SPOT, then assemble, then be told.
  const RUNG_TIER = { type: 0, definition: 0, indicators: 0, blocks: 1, walkthrough: 2 };
  // Each indicator is a unit of its own (Hint costs: one hint, one unit), so a
  // clue with several has one step per indicator: "indicators" for the first,
  // "indicators2" for the second, and so on. Every step is a rung like any
  // other (shown, earned, missed, bought and charged by its own key); the base
  // name is what the tiers, the labels and the questions are written for.
  export const rungBase = (key) => String(key).replace(/\d+$/, "");
  // A step's number on screen is its KIND's place in the ladder, so every
  // indicator unit reads "1 · Spot the indicator words": numbering each unit
  // apart would show a gap where a hidden indicator waits, and say how many
  // there are.
  export function stepNumber(steps, key) {
    const kinds = [];
    steps.forEach((s) => { if (kinds.indexOf(rungBase(s.key)) < 0) kinds.push(rungBase(s.key)); });
    return kinds.indexOf(rungBase(key)) + 1;
  }
  export const indicatorKey = (i) => (i ? "indicators" + (i + 1) : "indicators");
  export const indicatorKeys = (ann) => ((ann && ann.indicators) || []).map((_, i) => indicatorKey(i));
  export const indicatorUnit = (key) => (key === "indicators" ? 0 : +String(key).slice(10) - 1);
  // The rungs that answer "which words", derived rather than listed again: the
  // tier-0 rungs apart from the one that names no words at all. Two things read
  // it — the type-rung skip, and the greying-out of words a rung has settled —
  // and both must mean the same thing by it.
  export const SPOTTING = Object.keys(RUNG_TIER).filter((k) => k !== "type" && !RUNG_TIER[k]);
  // A rung unlocks once every rung of an earlier tier THIS CLUE HAS is up.
  // Per-clue is the whole point: lots of clues have no indicators rung and no
  // blocks rung, and a rung that doesn't exist must never be a lock nobody can
  // open.
  export function rungAvailable(e, steps, key) {
    // Solved: nothing left to protect, so the whole ladder opens. The tiers exist so the walkthrough can't be taken before the
    // clue has been fought with; once the answer is in the grid the lock stands
    // between a solver and the explanation of a clue they already got, which is
    // the one thing this site is for. Reading it afterwards is free — see
    // hintsCharged.
    if (groupSolved(e)) return true;
    const tier = RUNG_TIER[rungBase(key)] || 0;
    return steps.every((s) => (RUNG_TIER[rungBase(s.key)] || 0) >= tier ||
                              isShown(e, s.key) || spentBy(e, steps, s.key));
  }

  // A rung nobody should have to buy twice. Knowing where the definition is and
  // which words are the indicator IS knowing what kind of clue this is — an
  // anagram indicator sitting next to a definition is an anagram — so once both
  // spotting rungs are up, "what kind of clue is this?" has nothing left to say,
  // and charging for it to reach the assembly rung is a turnstile.
  //
  // Up by any route: guessed right, guessed nearly, or asked for outright. The
  // rung is spent because its CONTENT is already on the screen, which is a fact
  // about the panel and not about how well the solver did. And read off the
  // ladder rather than a fixed list of names, so a clue with no indicators rung
  // cannot open the gate on the strength of a rung it never had.
  function spentBy(e, steps, key) {
    if (key !== "type") return false;
    const spotting = steps.filter((s) => SPOTTING.indexOf(rungBase(s.key)) >= 0);
    return spotting.length > 0 && spotting.every((s) => isShown(e, s.key));
  }

  // The Clue type step's answer printed by another step: the Pieces step names
  // the mechanism ("Mechanism: anagram") and its formula applies it, so once
  // Pieces is up the kind of clue is on the screen. Asking it then is a quiz on
  // a printed answer, putting it in front as the next step is a detour, and
  // charging for it sells what was given.
  export const typePrinted = (e) => ["blocks", "walkthrough"].some((k) => isShown(e, k));
  // Rule 4: nothing on screen is charged twice. The family is also named by
  // the indicators (an anagram indicator IS an anagram), by the walkthrough, and
  // by the spotting steps taken together (spentBy). One predicate for the label,
  // the payment, Reveal answer's plan and what is put in front unasked.
  //
  // Those spotting steps only imply the family, they never name it, so a solver
  // who taps the Clue type tab is still asked (guessAsk reads typePrinted, not
  // this): a free question, where a wrong try and "Just tell me" cost nothing.
  // A report on metro-10137 (2026-12-18): the tab "just gave the answer".
  export const typeOnScreen = (e) => typePrinted(e)
    || shownRungs(e).some((k) => rungBase(k) === "indicators")
    || spentBy(e, ladderFor(e), "type");

  export function showHint(e, rung) {
    if (isShown(e, rung)) return;
    // The pieces count starts at 0 as the rung opens, so the save records it.
    if (rung === "blocks" && blocksAt[entryKey(e)] === undefined) blocksAt[entryKey(e)] = 0;
    shownRungs(e).push(rung);
    // WHICH kind of help was reached for, named for the rung. Each rung teaches
    // a different thing — where the definition sits, what the indicators do, how
    // the blocks assemble — so "which one do solvers ask for" says which lesson
    // to write, which is the only question a teaching site can act on. A depth
    // would answer nothing: the ladder is built per clue, and no number on that
    // scale appears anywhere a solver can see.
    beacon("hint-" + rungBase(rung));
    // Asked for and got: whatever line is up, the solver has just worked the
    // ladder, which is what all of them are asking for.
    nuxRungTaken(e);
    saveState();
  }

  // The formula, drawn twice. Under the type rung (interactive false) it is a
  // picture: every chip blank, role + letter count, no buttons. In the Pieces
  // step (interactive true) it is the question: a chip still blank is a button
  // that makes its piece the current one (the one the pointing in the clue and
  // "Show me" act on), and a chip whose piece is out (by the count or by a tap
  // here) is filled in with the piece's letters (f.fills). The rung's piece list
  // stays under it because it says WHY (the clue words and the note each piece
  // comes from); the chip repeats only the letters, as the picture of the sum.
  export function formulaHTML(e, f, interactive) {
    const t = interactive && !groupSolved(e) ? helpTarget(e) : null;
    const cur = t && t.rung === "blocks" ? t.step : -1;
    const chip = (i) => {
      const label = esc(f.chips[i]);
      // The type rung: a picture, every chip blank (role + letter count).
      if (!interactive) return `<span class="formula-chip">${label}</span>`;
      // A solved clue lists every piece (paced), so its chips are all filled too.
      if (groupSolved(e) || pieceOut(e, i)) return `<span class="formula-chip got">${esc(f.fills[i])}</span>`;
      // The piece held back for the Solution: never filled, never a button.
      if (i === lastPiece(e)) return `<span class="formula-chip last"${TIPS.lastPiece ? ` title="${esc(TIPS.lastPiece)}"` : ""}>${label}</span>`;
      return `<button type="button" class="formula-chip${i === cur ? " cur" : ""}" data-piece="${i}">${label}</button>`;
    };
    // A word told once its chips are out (formulaOf's `when`): the letters a
    // step supplies, drops or makes. Blank on the type rung's picture.
    const told = (p) => interactive && (groupSolved(e) || p.needs.every((i) => pieceOut(e, i)));
    const word = (w) => `<span class="formula-word">${esc(w)}</span>`;
    return `<div class="formula"><span class="formula-lead">${esc(f.lead)}</span> ${
      f.parts.map((p) => (typeof p === "string" ? word(p) : typeof p === "number" ? chip(p) : (told(p) ? p.show : p.hide) ? word(told(p) ? p.show : p.hide) : ""))
        .filter(Boolean).join(" ")}${
      f.after ? ` <span class="formula-word">${esc(f.after)}</span>` : ""}</div>`;
  }
