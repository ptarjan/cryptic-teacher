// What the page prints beside its grid (`figures`): code squares, whose empty squares the solver may fill in, jigsaw
// pieces, small diagrams and sketches, drawn as printed, staves of music, boxes of lines to write on, and the one undivided box under the grid, joined to it, with room
// to write in. One printed inside the preamble (`after`) goes there (preambleHTML in text.js). The blanks a page prints before a clue (`clue.coded`) are kept here too.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { boardOf, placeSquare } from "./board.js";
import { isEntrySolved } from "./check.js";
import { entryId } from "./entry.js";
import { esc } from "./text.js";
import { signFigures } from "./turned.js";
import { saveState } from "./progress.js";
import { refreshGrid } from "./grid.js";

  // A code's empty square is saved among the puzzle's letters. Its key ends as an off-grid answer's does: every copy of
  // the app, an older one too, takes such a key for no square of the grid (fitsGrid in entry.js).
  const squareId = (f, x, y) => `figure${f + 1}.${x}.${y}-offgrid`;
  const codedId = (e) => `coded${entryId(e)}-offgrid`;
  // The bars the solver draws on a page that leaves some to be added (`barsToAdd`), one string of "x,yr" (right of that
  // square) and "x,yb" (below it).
  const OWN_BARS = "bars-offgrid";
  // "1" while the finished picture is shown (finish.js), so that a reload brings it back.
  export const PICTURE = "picture-offgrid";
  export const ownBars = () => new Set((S.figureLetters[OWN_BARS] || "").split(" ").filter(Boolean));
  // The squares the solver blacks out on a page that asks it (`blocksToAdd`), "x,y" each.
  const OWN_BLOCKS = "blocks-offgrid";
  export const ownBlocks = () => new Set((S.figureLetters[OWN_BLOCKS] || "").split(" ").filter(Boolean));
  // A tap on square c blacks it out, or makes it white again. A letter typed there stays, for the second tap.
  export function toggleOwnBlock(c) {
    const blocks = ownBlocks(), at = `${c.x},${c.y}`;
    if (!blocks.delete(at)) blocks.add(at);
    S.figureLetters[OWN_BLOCKS] = [...blocks].sort().join(" ");
    refreshGrid();
    saveState();
  }
  // A tap at (left, top) of the page on square c: the bar on the side nearest to it goes on, or comes off. None goes on the grid's
  // edge, beside a black square or where the page prints one.
  export function toggleOwnBar(c, left, top) {
    const box = c.el.getBoundingClientRect(), u = (left - box.left) / box.width, v = (top - box.top) / box.height;
    const [, dx, dy, way] = [[u, 1, 0, "r"], [1 - u, 0, 0, "r"], [v, 0, 1, "b"], [1 - v, 0, 0, "b"]].sort((a, b) => a[0] - b[0])[0];
    const x = c.x - dx, y = c.y - dy, white = (i, j) => !!(S.cells[j] && S.cells[j][i]);
    const printed = ((S.P.bars || [])[y] || "")[x];
    if (!white(x, y) || !white(x + (way === "r"), y + (way === "b")) || printed === way || printed === "+") return;
    const bars = ownBars(), at = `${x},${y}${way}`;
    if (!bars.delete(at)) bars.add(at);
    S.figureLetters[OWN_BARS] = [...bars].sort().join(" ");
    refreshGrid();
    saveState();
  }
  const MORSE = ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --..".split(" ");
  // The dots and dashes of a page that clues its lines of crosses (openGrid `morse`, tools/open_grid.py lattice), one between
  // each two crosses, as two paths in squares: [dots, dashes]. A line has them once its box holds a word that fills it.
  export function elementPaths() {
    const { cols, rows } = S.P.dimensions, out = ["", ""];
    S.entries.filter((e) => e.offGrid && e.number <= cols + rows + 2).forEach((e) => {
      const signs = [...(e.typed || "")].map((ch) => MORSE[ch.charCodeAt(0) - 65] || "").join("");
      const upright = e.number <= cols + 1, at = upright ? e.number - 1 : e.number - cols - 2;
      if (signs.length !== (upright ? rows : cols)) return;
      [...signs].forEach((sign, i) => {
        const [from, by] = sign === "." ? [0.5, 0] : [0.22, 0.56];
        out[+(sign === "-")] += upright ? `M${at} ${i + from}v${by}` : `M${i + from} ${at}h${by}`;
      });
    });
    return out;
  }
  // The ring round the board that takes the numbers of the clues (`numberRing`), a box at each square of row 0.
  const ringId = (x) => `ring.${x}-offgrid`;
  const ringColumns = (puz) => (puz && puz.board && puz.board.numberRing ? Array.from({ length: puz.dimensions.cols }, (_, x) => x) : []);
  function renderNumberRing() {
    const board = boardOf(S.P);
    ringColumns(S.P).forEach((x) => {
      const div = document.createElement("div");
      div.className = "cell ring-number";
      placeSquare(board, div, x, -1);
      div.innerHTML = `<input data-square="${ringId(x)}" maxlength="2" inputmode="numeric" autocomplete="off" ` +
        `aria-label="Number of the clue answered below, square ${x + 1} of the outer ring">`;
      // As for the box under the grid (renderFigures).
      div.addEventListener("mousedown", (ev) => ev.stopPropagation());
      $("grid").insertBefore(div, $("grid").querySelector(".board-lines"));
    });
  }
  // The number that stands over the light from square x once that light is right: until then the page tells no one.
  const ringNumber = (x) => {
    const light = S.entries.find((e) => !e.offGrid && e.position.x === x && e.position.y === 0);
    const line = light && isEntrySolved(light) && S.P.offGrid[(light.clue.lines || [])[0] - 1];
    return (line && line.label) || "";
  };
  const writable = (fig) => !!fig.fill || ["code", "box", "lines"].includes(fig.kind);
  export const figureKeys = () => ((S.P && S.P.figures) || []).flatMap((fig, f) => (!writable(fig) ? []
    : fig.rows.flatMap((row, y) => row.map((text, x) => (text || (fig.kind === "lines" && !x) ? "" : squareId(f, x, y))).filter(Boolean))))
    .concat(S.P && S.P.finish ? [PICTURE] : [], S.P && S.P.barsToAdd ? [OWN_BARS] : [], S.P && S.P.blocksToAdd ? [OWN_BLOCKS] : [], ringColumns(S.P).map(ringId), ((S.P && S.P.entries) || []).filter((e) => e.clue && e.clue.coded).map(codedId));

  const SQUARE_MAX = 3;  // I/J share a Playfair square; no code holds more
  const LINE_MAX = 60;
  const tidy = (s, max) => String(s || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, max);
  // A line takes words, with their spaces and marks but "!", which a save reads as a revealed letter's.
  const tidyLine = (s) => String(s || "").toUpperCase().replace(/!/g, "").slice(0, LINE_MAX);

  // The blanks printed before a clue's number and the letters in code they equal: what the solver works out goes on them.
  export const codedHTML = (e) => (e.clue && e.clue.coded && !e.vid ? `<label class="coded"><input data-square="${codedId(e)}" ` +
    `maxlength="${e.clue.coded.length}" size="${e.clue.coded.length}" autocomplete="off" autocapitalize="characters" spellcheck="false" ` +
    `aria-label="The letters that ${esc(e.clue.coded)} stands for">=${esc(e.clue.coded)}</label>` : "");

  function squareHTML(fig, f, text, x, y) {
    if (text === "-") return "<span></span>";
    if (text || fig.kind !== "code") return `<span class="fig-square">${esc(text)}</span>`;
    return `<input class="fig-square" data-square="${squareId(f, x, y)}" maxlength="${SQUARE_MAX}" autocomplete="off" ` +
      `autocapitalize="characters" spellcheck="false" aria-label="Row ${y + 1}, column ${x + 1}">`;
  }

  const SIGNS = { "#": ["\u266f", " sharp"], b: ["\u266d", " flat"], n: ["\u266e", " natural"] };
  // Lines 8 apart, so a step of the scale is 4: the bottom line, y 48, is E4, and middle C and below have short lines.
  function staveHTML(fig) {
    const step = 30, start = 46, end = start + step * fig.notes.length;
    const line = (x1, x2, y) => `<path d="M${x1} ${y}H${x2}"/>`;
    const notes = fig.notes.map((note, i) => {
      const [, letter, sign, octave] = note.match(/^([A-G])([#bn]?)(\d)$/);
      const up = "CDEFGAB".indexOf(letter) + 7 * octave - 30, x = start + step * i + 17, y = 48 - 4 * up;
      const ledgers = [];
      for (let k = -2; k >= up; k -= 2) ledgers.push(line(x - 9, x + 9, 48 - 4 * k));
      for (let k = 10; k <= up; k += 2) ledgers.push(line(x - 9, x + 9, 48 - 4 * k));
      return ledgers.join("") + (sign ? `<text x="${x - 14}" y="${y + 5}">${SIGNS[sign][0]}</text>` : "")
        + `<ellipse cx="${x}" cy="${y}" rx="5.4" ry="3.4"/>`;
    });
    const said = fig.notes.map((n) => n[0] + (SIGNS[n[1]] ? SIGNS[n[1]][1] : "")).join(", ");
    return `<figure class="fig stave"><svg viewBox="0 0 ${end + 8} 80" role="img" aria-label="Music in the ${fig.clef} clef: ${said}">`
      + [16, 24, 32, 40, 48].map((y) => line(2, end + 4, y)).join("")
      + `<path class="clef" d="M20 40c-5 0-5-7 1-7 8 0 9 14-1 15-9 0-13-10-7-17 6-7 13-11 11-20-1-6-6-3-7 4l6 42c1 7-8 8-9 3"/>`
      + `<path class="end" d="M${end + 4} 16V48"/>` + notes.join("") + `</svg></figure>`;
  }

  const label = (fig, what) => ` role="img" aria-label="${esc(fig.name || what)}"`;
  const caption = (fig) => (fig.name ? `<figcaption>${esc(fig.name)}</figcaption>` : "");

  // A small drawing: lines, circles and words in a box of its own units. Its letters are a twelfth of its longer side.
  function sketchHTML(fig) {
    const [wide, high] = fig.size, em = Math.max(wide, high) / 12;
    const path = (points) => `M${points.map(([x, y]) => `${+x.toFixed(3)} ${+y.toFixed(3)}`).join("L")}`;
    const head = (points) => {
      const [[x0, y0], [x, y]] = points.slice(-2), back = Math.atan2(y0 - y, x0 - x);
      const barb = (a) => [x + 0.7 * em * Math.cos(a), y + 0.7 * em * Math.sin(a)];
      return `<path d="${path([barb(back - 0.5), [x, y], barb(back + 0.5)])}"/>`;
    };
    return `<figure class="fig sketch"><svg viewBox="${-em / 2} ${-em / 2} ${wide + em} ${high + em}"${label(fig, "A small drawing")}>`
      + (fig.lines || []).map((l) => `<path${l.dashed ? ' class="dashed"' : l.shaded ? ' class="shaded"' : ""} d="${path(l.points)}"/>` + (l.arrow ? head(l.points) : "")).join("")
      + (fig.circles || []).map(([x, y, r]) => `<circle cx="${+x}" cy="${+y}" r="${+r}"/>`).join("")
      + (fig.words || []).map((w) => `<text x="${+w.at[0]}" y="${+w.at[1]}" font-size="${+em.toFixed(3)}">${esc(w.text)}</text>`).join("")
      + `</svg>${caption(fig)}</figure>`;
  }

  // A square of a `diagram`: its number, its bars, a circle, and what is printed in it or room to write.
  function diagramSquare(fig, f, text, x, y) {
    const has = (list) => (list || []).some(([a, b]) => a === x && b === y), bar = (fig.bars && fig.bars[y][x]) || ".";
    const thick = [/[r+]/.test(bar) && "thick-r", /[b+]/.test(bar) && "thick-b"];
    // Where there is no square there may still be a thick line, on the outline of the one next to it.
    if (text === "-") return `<span class="${["fig-gap", ...thick].filter(Boolean).join(" ")}"></span>`;
    const number = fig.numbers && fig.numbers[y][x];
    const cls = ["fig-square", text === "#" && "black", has(fig.shaded) && "shaded", ...thick].filter(Boolean);
    return `<span class="${cls.join(" ")}">` + (number ? `<small>${esc(number)}</small>` : "") + (has(fig.circled) ? "<i></i>" : "")
      + (text === "#" ? "" : text || !fig.fill ? esc(text) : `<input data-square="${squareId(f, x, y)}" maxlength="${SQUARE_MAX}" autocomplete="off" `
        + `autocapitalize="characters" spellcheck="false" aria-label="${esc([fig.name, number, `row ${y + 1}, column ${x + 1}`].filter(Boolean).join(", "))}">`)
      + "</span>";
  }

  const writingLinesHTML = (fig, f) => `<figure class="fig lines">` + (fig.name ? `<figcaption>${esc(fig.name)}</figcaption>` : "")
    + fig.rows.map(([text, , end], y) => `<label>${text ? `<b>${esc(text)}</b>` : ""}<input data-square="${squareId(f, 1, y)}" data-line="1" `
      + `maxlength="${LINE_MAX}" autocomplete="off" autocapitalize="characters" spellcheck="false" `
      + `aria-label="${esc([fig.name, [text, end].filter(Boolean).join(" ... ") || `line ${y + 1}`].filter(Boolean).join(", "))}">${end ? `<b>${esc(end)}</b>` : ""}</label>`).join("") + `</figure>`;

  function figureHTML(fig, f) {
    if (fig.kind === "stave") return staveHTML(fig);
    if (fig.kind === "lines") return writingLinesHTML(fig, f);
    if (fig.kind === "sketch") return sketchHTML(fig);
    const square = fig.kind === "diagram" ? diagramSquare : squareHTML;
    const { top, right, bottom, left } = fig.edges || {};
    const edge = (text) => `<span class="fig-edge">${esc(text || "")}</span>`;
    const across = (labels) => (labels ? (left ? edge("") : "") + labels.map(edge).join("") + (right ? edge("") : "") : "");
    const rows = fig.rows.map((row, y) => (left ? edge(left[y]) : "")
      + row.map((text, x) => square(fig, f, text, x, y)).join("") + (right ? edge(right[y]) : ""));
    const wide = fig.rows[0].length + (left ? 1 : 0) + (right ? 1 : 0);
    return `<figure class="fig ${fig.kind}"><div class="fig-squares" style="--wide:${wide}">` +
      across(top) + rows.join("") + across(bottom) + `</div>` +
      (fig.name ? `<figcaption>${esc(fig.name)}</figcaption>` : "") + `</figure>`;
  }

  // Room in box `f`, the `x`th thing of its row; `before` is the style of room that starts it.
  const boxRoom = (f, x, named, before = "") => `<input class="box-room${x ? "" : " first"}" data-square="${squareId(f, x, 0)}" ` +
    `maxlength="${BOX_MAX}" autocomplete="off" autocapitalize="characters" spellcheck="false" aria-label="${esc(named)}"${x ? "" : before}>`;

  // The box under the grid. It shows no count of squares, as the page prints none: each empty item is room for any number
  // of characters (two side by side are two lines the page prints), and `at` puts the printed letter or word where it
  // stands on the paper.
  const BOX_MAX = 30;
  const tidyBox = (s) => String(s || "").toUpperCase().replace(/[\s!]/g, "").slice(0, BOX_MAX);
  function boxHTML(fig, f) {
    const row = fig.rows[0], at = row.findIndex(Boolean);
    if (row.filter(Boolean).length > 1) {  // labels, each with its room in an equal part of the box
      return `<div class="grid-box labelled" role="group" aria-label="Box under the grid">` + row.map((text, x) => (text
        ? row.length === 3 && x === 2 ? `<span class="box-print">${esc(text)}</span>`  // "WRITER: ____ (2,7)": the count printed at the end
          : `<label class="box-part"><span class="box-label">${esc(text)}</span>` : boxRoom(f, x, row[x - 1].replace(/:$/, "")) + "</label>")).join("") + `</div>`;
    }
    const wide = Math.max(1.2, 0.6 * (row[at] || "").length + 0.3); // of the print, in squares
    const before = fig.at && at === 1 ? ` style="flex: 0 0 calc(${100 * fig.at / S.P.dimensions.cols}% - var(--cellsize) * ${wide / 2})"` : "";
    const named = (x) => {
      if (row.length < 2) return "Your answer";
      const first = x < at ? 0 : at + 1, rooms = (x < at ? at : row.length) - first;
      return `${x < at ? "Before" : "After"} the printed ${row[at]}` + (rooms > 1 ? `, line ${x - first + 1}` : "");
    };
    return `<div class="grid-box${fig.name ? " headed" : ""}" role="group" aria-label="${esc(fig.name || "Box under the grid")}">` +
      (fig.name ? `<span class="box-head">${esc(fig.name)}</span>` : "") + row.map((text, x) => (text
      ? `<span class="box-print"${wide > 1.2 ? ` style="flex-basis: calc(var(--cellsize) * ${wide})"` : ""}>${esc(text)}</span>`
      : boxRoom(f, x, named(x), before))).join("") + `</div>`;
  }

  // The figures the page prints inside its preamble, those after the same words in one row: [{ after, html }].
  export function preambleFigures() {
    const rows = new Map();
    (S.P.figures || []).forEach((fig, f) => { if (fig.after) rows.set(fig.after, (rows.get(fig.after) || "") + figureHTML(fig, f)); });
    return [...rows].map(([after, html]) => ({ after, html: `<div class="fig-row">${html}</div>` })).concat(signFigures());
  }

  const boxesIn = (el) => [...el.querySelectorAll("input[data-square]")];
  // The clue rows with blanks of their own, by the entries that have them.
  const codedRows = () => S.entries.filter((e) => e.clue && e.clue.coded && !e.vid).map((e) => $("clue-" + entryId(e))).filter(Boolean);
  const boxes = () => ["grid", "figures"].filter($).flatMap((id) => boxesIn($(id))).concat(codedRows().flatMap(boxesIn));
  // Save what is typed in each of `el`'s boxes.
  export const listenTo = (el) => boxesIn(el).forEach((box) => {
    // A tap on the box, or its label, writes there and picks no clue.
    (box.closest("label") || box).addEventListener("click", (ev) => ev.stopPropagation());
    box.addEventListener("input", () => {
      const v = box.classList.contains("box-room") ? tidyBox(box.value) : box.getAttribute("data-line") ? tidyLine(box.value) : tidy(box.value, Number(box.getAttribute("maxlength")) || SQUARE_MAX);
      if (box.value !== v) box.value = v;
      S.figureLetters[box.getAttribute("data-square")] = v;
      saveState();
    });
  });

  export function renderFigures() {
    const section = $("figures-section"), figures = S.P.figures || [];
    const drawn = (under) => figures.map((fig, f) => (fig.after || (fig.kind === "box") !== under ? "" : under ? boxHTML(fig, f) : figureHTML(fig, f))).join("");
    const under = drawn(true);
    renderNumberRing();
    if (under) {
      $("grid").insertAdjacentHTML("beforeend", under);
      // The grid keeps the keyboard on its own squares (keepKbd in keys.js), which would stop this box taking it.
      $("grid").querySelectorAll(".grid-box").forEach((box) => box.addEventListener("mousedown", (ev) => ev.stopPropagation()));
    }
    if (section) {  // a page cached from before there were any has none
      const beside = drawn(false);
      section.classList.toggle("hidden", !beside);
      $("figures").innerHTML = beside;
    }
    ["grid", "figures"].filter($).forEach((id) => listenTo($(id)));
    refreshFigures();
  }

  export function refreshFigures() {
    boxes().forEach((box) => {
      const v = S.figureLetters[box.getAttribute("data-square")] || "";
      if (box.value !== v) box.value = v;
    });
    ringColumns(S.P).forEach((x) => {
      const said = ringNumber(x), box = $("grid").querySelector(`[data-square="${ringId(x)}"]`);
      if (!box) return;
      if (said) box.value = said;
      box.readOnly = !!said;
    });
  }
