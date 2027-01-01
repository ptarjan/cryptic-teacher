// Text, letters and dates as the app writes them.
import { S } from "./state.js";
import { asKeyed, hasOwnKeys, keyClass } from "./values.js";

  // `unannouncedSigns`: what the sign in some squares was, which the preamble does not say, so only the finished grid does.
  export function signHTML() {
    const mark = S.P.unannouncedSigns;
    return mark ? `<p class="small-note">The preamble does not say that some squares take a sign, ${esc(mark.sign)}. The printed solution does: “${esc(mark.note)}”</p>` : "";
  }

  export const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  // `preambleReport` as the page shows it: our words for special instructions whose printed wording we do not
  // hold, never presented as that wording.
  export const preambleReportHTML = (r) => (r.from === "blog"
    ? `<b>Special instructions as <a href="${esc(r.url)}" target="_blank" rel="noopener">a solver's blog</a> describes them</b>`
    : "<b>Special instructions as we worked them out from the answers</b>") +
    ` (not the printed wording): ${esc(r.text)}`;
  // `preamble` as the page shows it, with what the paper prints inside it, the table (`preambleTable`) and any small
  // `figures` ([{ after, html }], figures.js), each after the words it stands under.
  // Words in italics are kept as typed, "_A_" (tools/groups.py PREAMBLE_ITALIC).
  const italic = (s) => esc(s).replace(/(^|\W)_(?=[^\s_])([^_]*[^\s_])_(?!\w)/g, "$1<i>$2</i>");
  const tableClass = ({ boxed, rows }) => {
    const said = [boxed && "boxed", Math.max(...rows.map((row) => row.length)) > 6 && "wide"].filter(Boolean).join(" ");
    return said && ` class="${said}"`;
  };
  export function preambleHTML({ preamble = "", preambleTable: tables = [] }, figures = []) {
    const inside = [].concat(tables).map((table) => ({ after: table.after, html: `<table${tableClass(table)}>` + table.rows.map((row) =>
      `<tr>${row.map((cell) => `<td>${italic(cell)}</td>`).join("")}</tr>`).join("") + "</table>" })).concat(figures)
      .map(({ after, html }) => ({ end: preamble.indexOf(after) + after.length, html })).sort((a, b) => a.end - b.end);
    let from = 0;
    // A wide gap between dashes to write on parts the words (Listener 3342's "Title:"), so the page keeps it.
    // A \u25af is a word the print has lost (tools/damaged_print.py), said so and never guessed.
    const text = (to) => { const s = preamble.slice(from, to); return italic(from ? s.trimStart() : s).replace(/\u25af/g, '<span class="clue-damaged">[a word unreadable in print]</span>').replace(/(?<=[\u2013_-]) {2,}(?=[\u2013_-])/g, "\u00a0 "); };
    return inside.map(({ end, html }) => { const said = text(end) + html; from = end; return said; }).join("") + text();
  }
  // `steps` as the page shows it, under the preamble: the numbered list its clues are the steps of, the footnote to
  // the marks in it and the page's notes on its steps (tools/step_lists.py). `numbers` is the odd number printed at a
  // step; the step after it goes back to its own.
  const stepValue = (numbers, n) => numbers[n] ? ` value="${numbers[n]}"` : numbers[n - 1] ? ` value="${n}"` : "";
  export const stepsHTML = ({ list, marks = {}, notes = [], numbers = {} }) =>
    `<ol class="steps">${list.map((step, i) => `<li${stepValue(numbers, i + 1)}>${italic(step)}</li>`).join("")}</ol>` +
    Object.entries(marks).map(([mark, said]) => `<div>${esc(mark)} ${italic(said)}</div>`).join("") +
    notes.map(({ steps, text }) => `<div>${steps.join(", ")}. ${italic(text)}</div>`).join("");
  // `passage` as the page shows it, under the preamble: its lines, the portions that are the clues underlined (tools/passage_lights.py).
  export const passageHTML = (lines) => `<div class="passage">${lines.map(({ text, underlined = [] }) => {
    const signs = Array.from(text);    // the spans count code points
    let out = "", done = 0;
    for (const { at, length } of underlined) {
      out += `${esc(signs.slice(done, at).join(""))}<u>${esc(signs.slice(at, at + length).join(""))}</u>`;
      done = at + length;
    }
    return `<div>${out}${esc(signs.slice(done).join(""))}</div>`;
  }).join("")}</div>`;
  // `paperErrorNote` as the page shows it: our words for what the paper got wrong, never read as the paper's.
  export const paperErrorNoteHTML = (note) => `<b>Our note on a mistake in the paper</b> (not the paper's words): ${esc(note)}`;
  // Words of a clue, as shown: stored straight, curled for the page (quotes.js). A redacted word is a run of "$",
  // one a letter (tools/genius_puzzles.py REDACTION), drawn as the black block.
  export const escClue = (s) => esc(CTQuotes.curl(s)).replace(/\$+/g,
    (run) => `<span class="redacted" role="img" aria-label="redacted word, ${run.length} letters">${run}</span>`);
  // The letters typed on the anagram wheel: the open puzzle's own, as in its squares, where it has an `alphabet`.
  export const letterOf = (s) => (ownAlphabet() ? squareChars(s) : (s || "").toUpperCase().replace(/[^A-Z]/g, ""));
  // What a square of the open puzzle takes: A-Z; only 0-9 in a numerical puzzle (`numeric: true`); both where the
  // puzzle files `digits: true`. Anything else is refused, so a stray key is never a wrong
  // square.
  const isNumeric = () => !!(S.P && S.P.numeric);
  // The figures above nine a numerical's squares hold too (`highFigures`): "A-F", "X" or "A-Z", else "".
  export const highFigures = () => (isNumeric() && ["A-F", "X", "A-Z"].includes(S.P.highFigures) ? S.P.highFigures : "");
  export const hasDigits = () => !!(S.P && S.P.digits === true);
  // `symbols: true`, the same for printed keyboard symbols ("RE#ED"): the characters of SYMBOL_NAMES in
  // tools/source_rows.py.
  export const hasSymbols = () => !!(S.P && S.P.symbols === true);
  const SYMBOL_CLASS = "#\\/£€$:;@,.?~^&+%*=\u266d\u00b6\u00b8\u2021\u00f7\u25cb\u264c\\-";
  // `respelt`: answers go in as the dictionary says them, so a square may hold the stress mark (an apostrophe) or a hyphen:
  // RESPELT_MARKS in tools/source_rows.py. An accent typed over a letter goes, and a schwa is E.
  export const hasMarks = () => !!(S.P && S.P.respelt);
  const MARK_CLASS = "'\\-";
  // `punctuationSquares`: a space, an apostrophe, a hyphen or "!" of an answer takes a square: PUNCTUATION_MARKS in
  // tools/source_rows.py. The space is held as "_" and drawn as the visible space.
  const hasPunctuation = () => !!(S.P && S.P.punctuationSquares);
  const PUNCTUATION_CLASS = "_'!\\-";
  const asPunctuated = (s) => (s || "").replace(/\s/g, "_").replace(/[\u2018\u2019\u2032\u00b4]/g, "'")
    .replace(/[\u2010\u2011\u2013\u2014\u2212]/g, "-").normalize("NFD").replace(/\p{M}/gu, "");
  export const squareSign = (letter) => (hasPunctuation() && letter === "_" ? "\u2423" : letter);
  const asSaid = (s) => (s || "").replace(/[\u2018\u2019\u02c8\u2032\u00b4]/g, "'").replace(/[\u2010\u2011\u2013\u2014\u2212]/g, "-")
    .replace(/[\u0259\u018f]/g, "E").normalize("NFD").replace(/\p{M}/gu, "");
  // `alphabet`: the letters of a puzzle answered in another alphabet, as source_rows.ALPHABETS has them. `keys` is
  // the letter each Latin key gives, by the standard Greek keyboard's places, for a solver without one; a key
  // with no letter there gives none.
  const ALPHABETS = {
    greek: { letters: "\u0391-\u03a1\u03a3-\u03a9",
      keys: { A: "\u0391", B: "\u0392", G: "\u0393", D: "\u0394", E: "\u0395", Z: "\u0396", H: "\u0397",
        U: "\u0398", I: "\u0399", K: "\u039a", L: "\u039b", M: "\u039c", N: "\u039d", J: "\u039e",
        O: "\u039f", P: "\u03a0", R: "\u03a1", S: "\u03a3", W: "\u03a3", T: "\u03a4", Y: "\u03a5",
        F: "\u03a6", X: "\u03a7", C: "\u03a8", V: "\u03a9" } },
  };
  const ownAlphabet = () => ALPHABETS[S.P && S.P.alphabet];
  // `alphabet: { some: "russian" }`: some answers are in that alphabet and the rest in A-Z (az_letters.MIXED). A letter that
  // looks like a Latin one is that letter, whichever keyboard types it; each of the others has a key under the grid.
  const MIXED = { russian: { letters: "\u0411\u0413\u0414\u0416\u0417\u0418\u0419\u041b\u041f\u0424\u0426\u0427\u0428\u0429\u042a\u042b\u042c\u042d\u042e\u042f",
    latin: ["\u0410\u0412\u0415\u0401\u041a\u041c\u041d\u041e\u0420\u0421\u0422\u0423\u0425", "ABEEKMHOPCTYX"] } };
  const mixed = () => MIXED[((S.P && S.P.alphabet) || {}).some];
  // `sharedSigns`: the signs of SYMBOL_CLASS that no keyboard has, a key each.
  export const hasSharedSigns = () => !!(S.P && S.P.sharedSigns);
  // A page whose clashing letters give way to their difference (STATED in tools/clash_numbers.py), and a shape in a square or two.
  export const hasClashNumbers = () => !!(S.P && S.P.digits) && /\bletters\b[^.;]*\bcrossing\b[^.;]*\bconflict\w*\b[^.;]*\bdifference\b/i.test(S.P.preamble || "");
  // `unannouncedSigns`: the preamble says nothing of signs, so every one no keyboard has is a key, and none is singled out.
  export const alphabetKeys = () => (mixed() ? [...mixed().letters] : hasSharedSigns() ? [..."\u00b6\u00b8\u2021\u00f7"]
    : S.P && S.P.unannouncedSigns ? [..."\u00b6\u00b8\u2021\u00f7\u25cb\u264c"] : hasClashNumbers() && hasSymbols() ? ["\u25cb"] : []);
  const asPrinted = (s) => [...(s || "").normalize("NFC").toUpperCase()]
    .map((c) => mixed().latin[1][mixed().latin[0].indexOf(c)] || c).join("");
  // The letters of a text written in another alphabet's capitals, "" for any other: a hint's pieces and answer in such a
  // puzzle. tools/az_letters.py letters() has the same rule, so a symbol in an English clue ("3\u03c0") is no letter.
  export function ownLetters(s) {
    const t = String(s || "").normalize("NFD");
    const own = Object.values(ALPHABETS).find((a) => new RegExp(`[${a.letters}]`).test(t));
    return own ? t.toUpperCase().replace(new RegExp(`[^${own.letters}]`, "g"), "") : "";
  }
  // A typed or pasted text as the open puzzle's letters: unchanged but in one with an `alphabet`, where accents go
  // and a Latin letter becomes its key's.
  const inAlphabet = (s) => (hasOwnKeys() ? asKeyed(s) : hasMarks() ? asSaid(s) : hasPunctuation() ? asPunctuated(s) : mixed() ? asPrinted(s) : !ownAlphabet() ? s || "" : (s || "").normalize("NFD").replace(/\p{M}/gu, "").toUpperCase()
    .replace(/[A-Z]/g, (c) => ownAlphabet().keys[c] || ""));
  const squareClass = () => (hasOwnKeys() ? keyClass() : isNumeric() ? "0-9" + highFigures() : ownAlphabet() ? ownAlphabet().letters
    : "A-Z" + (hasDigits() ? "0-9" : "") + (hasSymbols() ? SYMBOL_CLASS : "") + (hasMarks() ? MARK_CLASS : "") + (hasPunctuation() ? PUNCTUATION_CLASS : "") + alphabetKeys().join(""));
  export const squareKey = (k) => new RegExp(`^[${squareClass()}]$`, "i").test(inAlphabet(k));
  // Whether the page prints flat signs, which no keyboard has: the solver is given a key for the flat, and one for the
  // sharp, held as "#".
  export const hasFlats = () => hasSymbols() && (S.P.preamble || "").includes("\u266d");
  // A phone's smart punctuation may turn the hyphen typed into a dash.
  export const squareChars = (s) => (hasSymbols() ? (s || "").replace(/[\u2013\u2014\u2212]/g, "-").replace(/\u266f/g, "#") : inAlphabet(s))
    .toUpperCase().replace(new RegExp(`[^${squareClass()}]`, "g"), "");
  // The date and its weekday, which on a cryptic is a difficulty cue. The weekday is computed, never stored.
  // `date` is "YYYY-MM-DD", which new Date() reads as UTC midnight: use getUTCDay, or a solver west of Greenwich
  // gets the day before.
  //
  // A book puzzle holds its book's `year` and no `date`, so it has no weekday and iso is the year alone.
  //
  // `words` is the day as the archive pages print it, "3 October 2026"; `shortWords` is the row's "3 Oct 2026"
  // (tools/series.py display_number); `iso` is there for search.
  export const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
  export const MONTHS = ["January", "February", "March", "April", "May", "June", "July",
    "August", "September", "October", "November", "December"];
  // A calendar day in words, the one way the app prints one.
  function dayWords(y, m, d, short) {
    return `${d} ${short ? MONTHS[m].slice(0, 3) : MONTHS[m]} ${y}`;
  }
  // Between the items of every list the app prints (tools/build_abbreviations.py LIST_SEP).
  export const LIST_SEP = " · ";
  export function localDay(t) { return dayWords(t.getFullYear(), t.getMonth(), t.getDate(), true); }
  export function puzzleDate(p) {
    if (p.year !== undefined) {
      const y = String(p.year);
      return { iso: y, day: "", short: "", words: y, shortWords: y };
    }
    if (!p.date) return { iso: "", day: "", short: "", words: "", shortWords: "" };
    const t = new Date(p.date);
    const day = WEEKDAYS[t.getUTCDay()] || "";
    const [y, m, d] = [t.getUTCFullYear(), t.getUTCMonth(), t.getUTCDate()];
    return { iso: p.date, day, short: day.slice(0, 3),
             words: dayWords(y, m, d, false), shortWords: dayWords(y, m, d, true) };
  }
