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
  // The ladder is built per clue: a rung only exists if it has something to say. See docs/APP.md.
  export const FILL_LABEL = "Reveal answer";

  // The clue types and their families, from tools/data/clue_types.json by way of the index. An annotation's
  // `type` is an array of type names. The type rung names only the family; the precise type is held back until the
  // building-blocks rung. The families are in precedence order: the rung names the first one a compound type uses.
  //
  // A family's `n` is how many annotated clues it is a correct answer for (grading accepts every family a compound
  // type uses). It orders the chips, not the families. The index sums it from the rows (clue_types.with_counts)
  // and the smoke test recounts it.
  export const TYPES = Object.fromEntries(INDEX.clueTypes.types.map((t) => [t.name, t]));
  const FAMILIES = INDEX.clueTypes.families;

  // The chips the type rung offers, commonest first: precedence order would open with some of the rarest families.
  //
  // A family that names a `picker` (rebus, sum, reverse clue) has no chip of its own: the chip `picker` names answers
  // it, while the hint and the walkthrough still name the real type. Declared, not measured from `n`, which moves
  // as puzzles are annotated. See docs/APP.md.
  const PICKED = FAMILIES.filter((f) => !f.picker);
  export const FAMILY_CHIPS = PICKED.slice().sort((a, b) => b.n - a.n).map((f) => f.label);
  export function pickerOf(f) {
    return f.picker ? FAMILIES.find((g) => g.name === f.picker) : f;
  }

  // Every family a compound type uses, dominant one first. The ladder names one, but each is a right answer.
  export function familiesOf(types) {
    const used = new Set((types || []).map((t) => TYPES[t].family));
    return FAMILIES.filter((f) => used.has(f.name));
  }
  // Every type belongs to a family, so any non-empty type has one.
  export function familyOf(types) {
    return familiesOf(types)[0];
  }

  // What an indicator instructs in this clue, in plain words rather than the device's name. How to recognise the
  // device next time is DEVICE_RULES', below.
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
  // A clue's operations in the order its type applies them. A letter selection's row is keyed by what its blocks
  // `select`, falling back to the general letter_selection row.
  export function indicatorOps(types, blocks) {
    const row = (k) => INDICATOR_OPS.find(([o]) => o === k);
    const selects = [...new Set(blocks.map((b) => b.select).filter((v) => row(v)))];
    return types.flatMap((k) => k !== "letter_selection" ? [k] : selects.length ? selects : [k])
      .map(row).filter(Boolean);
  }

  // The reusable rule for each device: what its indicator words usually mean and others that do the same job.
  // Keyed by clue type, the value an indicator's `for` holds. `learn` is the id of the device's section in
  // tools/tutorial.html, which /learn/ renders (the smoke test checks every one exists).
  //
  // Fixed text, so it is masked and filtered for each clue: `also` drops any word printed in this clue (on the
  // type rung it would point at the indicator) and the line goes through maskAnswer.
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
    sum: { learn: "sum", means: "the clue is arithmetic: put a number for each word that stands for one, and work it out",
      also: ["twice", "less", "times", "squared"] },
    composite_anagram: { learn: "composite-anagram", means: "the letters beside it are the answer plus some extra letters, shuffled together: take the extras out, then rearrange what is left",
      also: ["broken", "wild", "mixed", "novel", "drunk", "poorly", "off", "about"] },
    reverse_clue: { learn: "reverse-clue", means: "the clue is what the answer's wordplay would produce, so run the wordplay forwards from the answer's pieces",
      also: ["a question mark at the end", "a clue that reads like an instruction but names the result"] }
  };
  // The type rung names only the family, so its rule is the family's, without saying which member this clue is.
  // `learn` is where the family's sections start in the lesson.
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
    sum: { learn: "sum",
      spot: "suspect one when the preamble says how answers are numbers and the clue reads as arithmetic",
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
  // A device's section of the lesson. Resolved against the front door (addressUrl): a bare "learn/#x" would resolve
  // against the address bar, /puzzles/<id>/, and 404.
  export function learnHref(section) { return esc(addressUrl("learn/") + "#" + section); }
  function ruleHTML(text, also, learn, clue, ann) {
    const more = ruleAlso(also, clue, ann);
    return `<span class="device-rule">${esc(maskAnswer(
      text + (more.length ? `; also: ${more.join(", ")}` : "") + ".", ann.answer))}
      <a class="learn-link" href="${learnHref(learn)}">More in the lesson</a></span>`;
  }
  // A rung's general rule sits behind a small chip at the end of its last line. `rulesOpen` holds
  // "<entry key>|<rung key>" for each rule opened by a tap on #hint-body.
  export const rulesOpen = new Set();
  // Before a clue is solved only one step's note shows: the one picked on the step track (the tabs), else the
  // current step (the last clue step opened). tabPick holds the pick; its key carries the current step, so a
  // pick lapses when the next step opens. Never saved.
  export const tabPick = new Map();
  function currentStep(e) {
    const r = shownRungs(e).filter((k) => k !== ANSWER_RUNG);
    return r.length ? r[r.length - 1] : "";
  }
  export const tabKeyOf = (e) => entryKey(e) + "|" + currentStep(e);
  // What is pending on the clue (a question, or the wheel). A pick is only good while this is unchanged, so asking
  // a question or opening the wheel brings that panel back to the front.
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
  // The indicator rung's rules, one line per device, naming this clue's words for it. The device is the
  // indicator's own `for`; without one, the clue's single operation, if it has exactly one.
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

  // Not a teaching rung, but it shares the ladder's bookkeeping so that it counts against the score like one.
  export const ANSWER_RUNG = "answer";
  // Which rungs are up for this clue. A save that holds the legacy high-water integer is migrated here, not in
  // restoreState(): turning it into rung keys needs the annotation, and at restore time the model isn't built yet.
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
  // Whether Pieces is open with a piece still to give. The ladder has to hold the step: a clue flagged since the
  // solver opened it (ladderSteps' ann.redo) has none, and its save still says "blocks" is shown.
  export const piecesOpen = (e) => !groupSolved(e) && isShown(e, "blocks") && piecesToSell(e) > 0
    && ladderFor(e).some((s) => s.key === "blocks");

  // Inside a tier the order is the solver's; across tiers it is not, because a later rung contains the earlier
  // ones' answers. So: spot in any order, then assemble, then be told.
  const RUNG_TIER = { type: 0, definition: 0, indicators: 0, blocks: 1, walkthrough: 2 };
  // Each indicator is a unit of its own, so a clue with several has one step per indicator: "indicators",
  // "indicators2", and so on, each shown, earned and charged by its own key. The tiers, the labels and the
  // questions are written for the base name.
  export const rungBase = (key) => String(key).replace(/\d+$/, "");
  // A step's number on screen is its kind's place in the ladder, so every indicator unit has the same one:
  // numbering each apart would leave a gap that says how many indicators are still hidden.
  export function stepNumber(steps, key) {
    const kinds = [];
    steps.forEach((s) => { if (kinds.indexOf(rungBase(s.key)) < 0) kinds.push(rungBase(s.key)); });
    return kinds.indexOf(rungBase(key)) + 1;
  }
  export const indicatorKey = (i) => (i ? "indicators" + (i + 1) : "indicators");
  export const indicatorKeys = (ann) => ((ann && ann.indicators) || []).map((_, i) => indicatorKey(i));
  export const indicatorUnit = (key) => (key === "indicators" ? 0 : +String(key).slice(10) - 1);
  // The rungs that answer "which words": tier 0 but for the type rung, which names none.
  export const SPOTTING = Object.keys(RUNG_TIER).filter((k) => k !== "type" && !RUNG_TIER[k]);
  // A rung unlocks once every rung of an earlier tier that this clue has is up. One it lacks must not be a lock.
  export function rungAvailable(e, steps, key) {
    // Solved: nothing left to protect, so the whole ladder opens, free (hintsCharged).
    if (groupSolved(e)) return true;
    const tier = RUNG_TIER[rungBase(key)] || 0;
    return steps.every((s) => (RUNG_TIER[rungBase(s.key)] || 0) >= tier ||
                              isShown(e, s.key) || spentBy(e, steps, s.key));
  }

  // Whether the clue-type rung has nothing left to say: once every spotting rung is up, by any route, the
  // definition and the indicators together tell the kind of clue. Read off this clue's ladder, so a clue with no
  // indicators rung is not held to one.
  function spentBy(e, steps, key) {
    if (key !== "type") return false;
    const spotting = steps.filter((s) => SPOTTING.indexOf(rungBase(s.key)) >= 0);
    return spotting.length > 0 && spotting.every((s) => isShown(e, s.key));
  }

  // A clue that is only a number ("36000", Listener 4023) has no words: nothing in it to point at, and no kind on
  // offer describes it. Its steps are told, never asked.
  export const bareNumber = (text) => /\d/.test(text) && !/\p{L}/u.test(text);
  // The Clue type step's answer printed by another step: Pieces and the walkthrough name the mechanism, so asking
  // it then would be a quiz on a printed answer.
  export const typePrinted = (e) => ["blocks", "walkthrough"].some((k) => isShown(e, k));
  // Nothing on screen is charged twice: the family is also given by the indicators and by the spotting steps taken
  // together (spentBy). One predicate for the label, the payment, Reveal answer's plan and what is put in front
  // unasked.
  //
  // Those spotting steps only imply the family, so a solver who taps the Clue type tab is still asked (guessAsk
  // reads typePrinted, not this): a free question, where a wrong try and "Just tell me" cost nothing.
  export const typeOnScreen = (e) => typePrinted(e)
    || shownRungs(e).some((k) => rungBase(k) === "indicators")
    || spentBy(e, ladderFor(e), "type");

  export function showHint(e, rung) {
    if (isShown(e, rung)) return;
    // The pieces count starts at 0 as the rung opens, so the save records it.
    if (rung === "blocks" && blocksAt[entryKey(e)] === undefined) blocksAt[entryKey(e)] = 0;
    shownRungs(e).push(rung);
    // Counted by the rung's name, not a depth: the ladder is built per clue, so a depth would mean nothing.
    beacon("hint-" + rungBase(rung));
    // Taking a rung settles whatever newcomer's line is up: they all ask for that.
    nuxRungTaken(e);
    saveState();
  }

  // The formula, drawn twice. Under the type rung (interactive false) it is a picture, every chip blank. In the
  // Pieces step (interactive true) a blank chip is a button that makes its piece the current one (what pointing in
  // the clue and "Show me" act on), and a chip whose piece is out is filled with its letters (f.fills). The piece
  // list under it says why: the clue words and the note.
  export function formulaHTML(e, f, interactive) {
    const t = interactive && !groupSolved(e) ? helpTarget(e) : null;
    const cur = t && t.rung === "blocks" ? t.step : -1;
    const chip = (i) => {
      const label = esc(f.chips[i]);
      if (!interactive) return `<span class="formula-chip">${label}</span>`;
      // A solved clue lists every piece (paced), so its chips are all filled too.
      if (groupSolved(e) || pieceOut(e, i)) return `<span class="formula-chip got">${esc(f.fills[i])}</span>`;
      // The piece held back for the Solution: never filled, never a button.
      if (i === lastPiece(e)) return `<span class="formula-chip last"${TIPS.lastPiece ? ` title="${esc(TIPS.lastPiece)}"` : ""}>${label}</span>`;
      return `<button type="button" class="formula-chip${i === cur ? " cur" : ""}" data-piece="${i}">${label}</button>`;
    };
    // A word told once its chips are out (formulaOf's `when`). Blank on the type rung's picture.
    const told = (p) => interactive && (groupSolved(e) || p.needs.every((i) => pieceOut(e, i)));
    const word = (w) => `<span class="formula-word">${esc(w)}</span>`;
    return `<div class="formula"><span class="formula-lead">${esc(f.lead)}</span> ${
      f.parts.map((p) => (typeof p === "string" ? word(p) : typeof p === "number" ? chip(p) : (told(p) ? p.show : p.hide) ? word(told(p) ? p.show : p.hide) : ""))
        .filter(Boolean).join(" ")}${
      f.after ? ` <span class="formula-word">${esc(f.after)}</span>` : ""}</div>`;
  }
