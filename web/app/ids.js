import { puzzleDate } from "./text.js";

  // ---------- the catalogue, not the puzzles ----------
  // index.html loads it before this file. Without it there is no catalogue and
  // no clue types, so the app stops here rather than drawing itself empty.
  if (!window.CRYPTIC_INDEX || !window.CRYPTIC_INDEX.clueTypes) {
    throw new Error("app.js: the index must be composed first (window.CRYPTIC_INDEX.clueTypes is missing); " +
                    "index.html's boot builds it from puzzles/idx/head-live.json");
  }
  export const INDEX = window.CRYPTIC_INDEX;
  // The hint steps' labels in ladder order (`steps`) and the tooltips' sentences (`tips`), from
  // tools/data/site_words.json. An index older than the app may lack either: nothing may count on one.
  export const STEP_LABELS = (INDEX.words || {}).steps || {};
  export const TIPS = (INDEX.words || {}).tips || {};
  window.CRYPTIC_PUZZLES = window.CRYPTIC_PUZZLES || {};

  // ---------- ids ----------
  // A puzzle's id is its series and its number ("cryptic-30089"), because every
  // paper numbers from its own 1 and the ranges only look far apart until a new
  // paper arrives in one of them. A bare number would be one namespace for
  // every paper, and the second paper to reach a number would share the first
  // one's puzzle file.
  //
  // Numbers stay numbers everywhere a person reads one. This is a key, and the
  // bare form has to keep working forever: it is in every link already shared,
  // in every browser's saved progress, and in the envelope a phone that has not
  // reloaded is still uploading.
  // ---------- books ----------
  // THE WHOLE SHELF IS ONE SERIES. Every scanned printed book here is `book`,
  // one chip and one colour however many books arrive, and WHICH book a
  // puzzle came out of lives in its number: book_index * 1000 + position, so
  // book-3018 is the eighteenth puzzle of the book registered as index 3.
  //
  // THE SHELF IS NOT SPELLED HERE. tools/data/books.json is the registry —
  // one row per physical book — and tools/fetch_puzzle.py --reindex copies the
  // browser's half of it into puzzles/index.json, which is what this reads. A
  // second copy of that table here, hand-mirrored from tools/series.py, is how
  // a shelf comes to be spelled two ways — one of them on the page a reader is
  // looking at.
  //
  // The index a number carries is NOT the volume the book prints on itself:
  // two publishers' volume 2 are different books, so the index is this repo's
  // and permanent, and the volume comes off the row. A reader is shown the
  // volume, because that is what is on the cover they might go and find.
  const BOOKS = INDEX.books || {};
  // tools/series.py's BOOK_SERIES. A feed's number is its publisher's and
  // holds no book, so a row is only read as a book when its series says so —
  // everyman-3018 would otherwise print as "Penguin book 5 No 18".
  const BOOK_SERIES = "book";

  // The registry row for a puzzle, or null if it is not out of a book. Null
  // for a book the index does not describe too, which is the right failure for
  // an index with no books table: the number prints raw and no
  // legacy id is built, rather than a made-up book being named.
  function bookOf(series, number) {
    if (series !== BOOK_SERIES) return null;
    const n = Number(number), position = n % 1000;
    const row = BOOKS[String(Math.floor(n / 1000))];
    return row && position ? { row, position } : null;
  }

  // The series whose stored number is the print date (tools/series.py
  // numberIsDate), each with its row name ("Canberra Times", series.py
  // date_numbered()): the number is shown as the day it names, and the picker
  // row's title slot names the paper. The kind alone ("Cryptic") made every
  // such row look like the same unnamed puzzle.
  export const DATE_NUMBERED = INDEX.dateNumbered || {};
  export const isDateNumbered = (p) => Object.hasOwn(DATE_NUMBERED, p.series) && !!p.date;

  // What a solver reads instead of the stored number: display_number() in
  // tools/series.py, which writes the same row on the archive pages, so the two
  // must agree character for character (tests/test_date_numbers.py). "No 3,018"
  // names a puzzle no book prints, and with one chip for the whole shelf a bare
  // "No 18" would name thirty different puzzles.
  export function displayNumber(p) {
    const b = bookOf(p.series, p.number);
    if (b) return b.row.volume == null ? `${b.row.shelf} No ${b.position}`
                                        : `${b.row.shelf} ${b.row.volume} No ${b.position}`;
    if (isDateNumbered(p)) return puzzleDate(p).shortWords;
    return `No ${Number(p.number).toLocaleString("en-GB")}`;
  }

  // Every id this puzzle has ever had, from the days when a book was its own
  // series: "penguin-5018" while each BOOK was a key, "penguin5-18" before
  // that while each VOLUME was one. Mirrors legacy_ids() in tools/series.py.
  // A rule rather than a list, so a book acquired later keeps working without
  // anyone remembering to add it. A series renumbered (Nation: formerIds) answers to its former ids. A series that was date-numbered (Metro
  // until 2026-10-11, index dateIdsUntil) also answers to <series>-YYYYMMDD.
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

  // INDEX.partial: only the newest rows are here. The page draws the puzzle it
  // names from the puzzle's own file (fastOpen, below) while the shards fill in.
  export const IS_ID = {}, BY_NUMBER = {}, BY_ID = {}, ALIAS = {};
  export const REPRINTS_OF = {};
  export function buildTables() {
  // Run again whenever rows arrive (loadShards), so the tables that depend on
  // the order of the list, or that push, start empty: BY_ID and IS_ID only ever
  // gain an id, and a row is replaced by its own id.
  [BY_NUMBER, ALIAS, REPRINTS_OF].forEach((t) => { Object.keys(t).forEach((k) => { delete t[k]; }); });
  INDEX.puzzles.forEach((p) => {
    IS_ID[p.id] = 1;
    BY_ID[p.id] = p;
    // First wins, and the list is newest-first, so an ambiguous number resolves
    // to the puzzle a stale link is overwhelmingly more likely to have meant.
    if (!(String(p.number) in BY_NUMBER)) BY_NUMBER[String(p.number)] = p.id;
    // Saved progress, shared links and one browser's sync envelope all hold the
    // id a puzzle had when they were written. An id that stopped resolving
    // would orphan a grid somebody is halfway through.
    legacyIds(p).forEach((was) => { ALIAS[was] = p.id; });
  });
  // Opened only by ?p=<id>: resolvable here, in INDEX.puzzles nowhere.
  (INDEX.unlisted || []).forEach((p) => { IS_ID[p.id] = 1; BY_ID[p.id] = p; });
  // A reprint is the original under another paper's number and date, so its id
  // opens the original, and progress saved under it moves there. REPRINTS_OF
  // holds each original's reprints, newest first, for the line saying so.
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
