import { puzzleDate } from "./text.js";

  // ---------- the catalogue, not the puzzles ----------
  // index.html loads it before this file. Without it the app stops here rather than drawing itself empty.
  if (!window.CRYPTIC_INDEX || !window.CRYPTIC_INDEX.clueTypes) {
    throw new Error("app.js: the index must be composed first (window.CRYPTIC_INDEX.clueTypes is missing); " +
                    "index.html's boot builds it from puzzles/idx/head-live.json");
  }
  export const INDEX = window.CRYPTIC_INDEX;
  // The hint steps' labels in ladder order (`steps`) and the tooltips' sentences (`tips`), from
  // tools/data/site_words.json, with what a badge says when tapped (`badges`). An index older than the app may lack
  // any of them: nothing may count on one.
  export const STEP_LABELS = (INDEX.words || {}).steps || {};
  export const TIPS = (INDEX.words || {}).tips || {};
  export const BADGE_WORDS = (INDEX.words || {}).badges || {};
  window.CRYPTIC_PUZZLES = window.CRYPTIC_PUZZLES || {};

  // ---------- ids ----------
  // A puzzle's id is its series and its number ("cryptic-30089"), because every paper numbers from its own 1. A
  // bare number has to keep working: it is in links already shared, in saved progress, and in the sync envelope of
  // a phone that has not reloaded.
  // ---------- books ----------
  // Every scanned printed book is in the one series `book`. Which book a puzzle came out of is in its number,
  // book_index * 1000 + position: book-3018 is the eighteenth puzzle of the book registered as index 3.
  //
  // tools/data/books.json is the registry, and the index carries the browser's half of it. Do not copy the table
  // here.
  //
  // The index in a number is NOT the volume the book prints on itself: two publishers' volume 2 are different
  // books. The index is this repo's and permanent; a reader is shown the volume, which comes off the row.
  const BOOKS = INDEX.books || {};
  // tools/series.py's BOOK_SERIES. Only a row of this series is read as a book: everyman-3018 is no book's number.
  const BOOK_SERIES = "book";

  // The registry row for a puzzle, or null if it is not out of a book the index describes: the number then prints
  // raw and no legacy id is built.
  function bookOf(series, number) {
    if (series !== BOOK_SERIES) return null;
    const n = Number(number), position = n % 1000;
    const row = BOOKS[String(Math.floor(n / 1000))];
    return row && position ? { row, position } : null;
  }

  // The series whose stored number is the print date (tools/series.py numberIsDate), each with its row name
  // ("Canberra Times", series.py date_numbered()). The number is shown as the day it names, and the picker row's
  // title slot names the paper.
  export const DATE_NUMBERED = INDEX.dateNumbered || {};
  export const isDateNumbered = (p) => Object.hasOwn(DATE_NUMBERED, p.series) && !!p.date;

  // The puzzles whose printed number another puzzle holds, each with that number (tools/series.py printedTwice).
  const PRINTED_TWICE = INDEX.printedTwice || {};

  // What a solver reads instead of the stored number. Must agree character for character with display_number() in
  // tools/series.py, which writes the archive pages (tests/test_date_numbers.py).
  export function displayNumber(p) {
    const b = bookOf(p.series, p.number);
    if (b) return b.row.volume == null ? `${b.row.shelf} No ${b.position}`
                                        : `${b.row.shelf} ${b.row.volume} No ${b.position}`;
    if (isDateNumbered(p)) return puzzleDate(p).shortWords;
    return `No ${Number(PRINTED_TWICE[`${p.series}-${p.number}`] || p.number).toLocaleString("en-GB")}`;
  }

  // Every id this puzzle has had. Mirrors legacy_ids() in tools/series.py. A book answers to "penguin-5018" and
  // "penguin5-18"; a renumbered series (formerIds) to its former ids; a series that was once date-numbered (Metro,
  // dateIdsUntil) to <series>-YYYYMMDD.
  const DATE_IDS_UNTIL = INDEX.dateIdsUntil || {};
  const FORMER_IDS = INDEX.formerIds || {};
  function legacyIds(p) {
    const until = DATE_IDS_UNTIL[p.series];
    if (until && p.date && p.date <= until) return [`${p.series}-${p.date.replace(/-/g, "")}`];
    const former = FORMER_IDS[p.series];
    if (former) {
      const n = Number(p.number);
      return former.filter((r) => (r.from !== undefined ? n >= r.from && n <= r.to : n <= r.upTo))
        .map((r) => `${r.prefix}-${n - (r.less || 0)}`);
    }
    const b = bookOf(p.series, p.number);
    if (!b || b.row.volume == null) return [];
    return [`${b.row.was}-${b.row.volume * 1000 + b.position}`,
            `${b.row.was}${b.row.volume}-${b.position}`];
  }

  // While INDEX.partial, only the newest rows are here. fastOpen (boot.js) draws the puzzle the page names from
  // its own file while the shards fill in.
  export const IS_ID = {}, BY_NUMBER = {}, BY_ID = {}, ALIAS = {};
  export const REPRINTS_OF = {};
  export function buildTables() {
  // Run again whenever rows arrive (loadShards), so the tables that depend on the order of the list, or that push,
  // start empty. BY_ID and IS_ID only ever gain ids.
  [BY_NUMBER, ALIAS, REPRINTS_OF].forEach((t) => { Object.keys(t).forEach((k) => { delete t[k]; }); });
  INDEX.puzzles.forEach((p) => {
    IS_ID[p.id] = 1;
    BY_ID[p.id] = p;
    // First wins, and the list is newest-first, so an ambiguous number resolves to the newest puzzle.
    if (!(String(p.number) in BY_NUMBER)) BY_NUMBER[String(p.number)] = p.id;
    // Saves, shared links and sync envelopes hold the id a puzzle had when they were written, so old ids must
    // resolve.
    legacyIds(p).forEach((was) => { ALIAS[was] = p.id; });
  });
  // Opened only by ?p=<id>: resolvable here, in INDEX.puzzles nowhere.
  (INDEX.unlisted || []).forEach((p) => { IS_ID[p.id] = 1; BY_ID[p.id] = p; });
  // A reprint is the original under another paper's number and date, so its id opens the original, and progress
  // saved under it moves there. REPRINTS_OF holds each original's reprints, newest first.
  (INDEX.reprints || []).forEach((r) => {
    if (!BY_ID[r.reprintOf]) return;
    ALIAS[r.id] = r.reprintOf;
    (REPRINTS_OF[r.reprintOf] = REPRINTS_OF[r.reprintOf] || []).push(r);
  });
  }
  buildTables();
  // Whether /puzzles/<id>/ exists: build_seo_pages.py writes one for every
  // listed puzzle with answers.
  export const hasPage = (p) => !!(p && p.hasSolutions && !p.unlisted);
  export const canonicalId = (id) => {
    const s = String(id == null ? "" : id);
    return IS_ID[s] ? s : (ALIAS[s] || BY_NUMBER[s] || s);
  };
