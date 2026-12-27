// Text, letters and dates as the app writes them.
import { S } from "./state.js";

  export const esc = (s) => String(s).replace(/[&<>"']/g, (c) =>
    ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  // `preambleReport` as the page shows it: our words for special instructions whose printed wording we do not
  // hold, never presented as that wording. A blog's description is credited and linked.
  export const preambleReportHTML = (r) => (r.from === "blog"
    ? `<b>Special instructions as <a href="${esc(r.url)}" target="_blank" rel="noopener">a solver's blog</a> describes them</b>`
    : "<b>Special instructions as we worked them out from the answers</b>") +
    ` (not the printed wording): ${esc(r.text)}`;
  // Words of a clue, as shown: stored straight, curled for the page (quotes.js).
  // A redacted word is a run of "$", one a letter (tools/genius_puzzles.py REDACTION): drawn as the black block.
  export const escClue = (s) => esc(CTQuotes.curl(s)).replace(/\$+/g,
    (run) => `<span class="redacted" role="img" aria-label="redacted word, ${run.length} letters">${run}</span>`);
  export const letterOf = (s) => (s || "").toUpperCase().replace(/[^A-Z]/g, "");
  // What a square of the open puzzle takes: A-Z; 0-9 only in a numerical puzzle
  // (`numeric: true`, Listener No 111: every light is a number); both where the
  // setter's preamble explains digits (`digits: true`, a themed puzzle with a
  // "1" or a numeral in the grid). Anything else is refused, so a stray key is
  // never a wrong square.
  const isNumeric = () => !!(S.P && S.P.numeric);
  export const hasDigits = () => !!(S.P && S.P.digits === true && S.P.preamble);
  // `symbols: true`, the same waiver for printed keyboard symbols (Genius 185's
  // RE#ED): the characters of fetch_puzzle.SYMBOL_NAMES, typed from the
  // keyboard's own symbol pages.
  export const hasSymbols = () => !!(S.P && S.P.symbols === true && S.P.preamble);
  const SYMBOL_CLASS = "#\\/£€$:;@,.?~^&+%*=\\-";
  const squareClass = () => (isNumeric() ? "0-9"
    : "A-Z" + (hasDigits() ? "0-9" : "") + (hasSymbols() ? SYMBOL_CLASS : ""));
  export const squareKey = (k) => new RegExp(`^[${squareClass()}]$`, "i").test(k);
  // A phone's smart punctuation may turn the hyphen typed into a dash.
  export const squareChars = (s) => (hasSymbols() ? (s || "").replace(/[\u2013\u2014\u2212]/g, "-") : s || "")
    .toUpperCase().replace(new RegExp(`[^${squareClass()}]`, "g"), "");
  // The date and the day it fell on. A weekday is not decoration on a cryptic:
  // the Guardian's week has a shape — Monday gentle, Friday and Saturday's prize
  // hard — so "what day is this from" is a difficulty cue people read before
  // they start. Always COMPUTED from the date, never
  // stored: a saved weekday is a second copy of the date, and second copies
  // disagree. `date` is a calendar day, "YYYY-MM-DD", which new Date() reads as
  // UTC midnight: getUTCDay, or a solver west of Greenwich gets the day before.
  //
  // A book puzzle holds its book's `year` and no `date`: the imprint prints no
  // day, so there is no weekday to show and iso is the year alone.
  //
  // `words` is the day as the archive pages print it, "3 October 2026", and
  // `shortWords` the row's "3 Oct 2026" (tools/series.py display_number);
  // `iso` stays for search, since that is what a solver might paste.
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
