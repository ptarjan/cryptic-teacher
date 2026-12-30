// What the page prints beside its grid (`figures`): code squares, whose empty squares the solver may fill in, jigsaw
// pieces, drawn as printed, and the one undivided box under the grid, joined to it, with room to write in.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc } from "./text.js";
import { saveState } from "./progress.js";

  // A code's empty square is saved among the puzzle's letters. Its key ends as an off-grid answer's does: every copy of
  // the app, an older one too, takes such a key for no square of the grid (fitsGrid in entry.js).
  const squareId = (f, x, y) => `figure${f + 1}.${x}.${y}-offgrid`;
  export const figureKeys = () => ((S.P && S.P.figures) || []).flatMap((fig, f) => (fig.kind === "piece" ? []
    : fig.rows.flatMap((row, y) => row.map((text, x) => (text ? "" : squareId(f, x, y))).filter(Boolean))));

  const SQUARE_MAX = 3;  // I/J share a Playfair square; no code holds more
  const tidy = (s) => String(s || "").toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, SQUARE_MAX);

  function squareHTML(fig, f, text, x, y) {
    if (text === "-") return "<span></span>";
    if (text || fig.kind !== "code") return `<span class="fig-square">${esc(text)}</span>`;
    return `<input class="fig-square" data-square="${squareId(f, x, y)}" maxlength="${SQUARE_MAX}" autocomplete="off" ` +
      `autocapitalize="characters" spellcheck="false" aria-label="Row ${y + 1}, column ${x + 1}">`;
  }

  function figureHTML(fig, f) {
    const { top, right, bottom, left } = fig.edges || {};
    const edge = (text) => `<span class="fig-edge">${esc(text || "")}</span>`;
    const across = (labels) => (labels ? (left ? edge("") : "") + labels.map(edge).join("") + (right ? edge("") : "") : "");
    const rows = fig.rows.map((row, y) => (left ? edge(left[y]) : "")
      + row.map((text, x) => squareHTML(fig, f, text, x, y)).join("") + (right ? edge(right[y]) : ""));
    const wide = fig.rows[0].length + (left ? 1 : 0) + (right ? 1 : 0);
    return `<figure class="fig ${fig.kind}"><div class="fig-squares" style="--wide:${wide}">` +
      across(top) + rows.join("") + across(bottom) + `</div>` +
      (fig.name ? `<figcaption>${esc(fig.name)}</figcaption>` : "") + `</figure>`;
  }

  // The box under the grid. It shows no count of squares, as the page prints none: each empty item is room for any number
  // of characters, and `at` puts the printed letter where it stands on the paper.
  const BOX_MAX = 30;
  const tidyBox = (s) => String(s || "").toUpperCase().replace(/[\s!]/g, "").slice(0, BOX_MAX);
  function boxHTML(fig, f) {
    const row = fig.rows[0], before = fig.at && !row[0] ? ` style="flex: 0 0 calc(${100 * fig.at / S.P.dimensions.cols}% - var(--cellsize) * .6)"` : "";
    return `<div class="grid-box" role="group" aria-label="${esc(fig.name || "Box under the grid")}">` + row.map((text, x) => (text
      ? `<span class="box-print">${esc(text)}</span>`
      : `<input class="box-room${x ? "" : " first"}" data-square="${squareId(f, x, 0)}" maxlength="${BOX_MAX}" autocomplete="off" ` +
        `autocapitalize="characters" spellcheck="false" aria-label="${row.length < 2 ? "Your answer" : x
          ? `After the printed ${esc(row[x - 1])}` : `Before the printed ${esc(row[1])}`}"${x ? "" : before}>`)).join("") + `</div>`;
  }

  const boxes = () => ["grid", "figures"].filter($).flatMap((id) => [...$(id).querySelectorAll("input[data-square]")]);

  export function renderFigures() {
    const section = $("figures-section"), figures = S.P.figures || [];
    const drawn = (under) => figures.map((fig, f) => ((fig.kind === "box") !== under ? "" : under ? boxHTML(fig, f) : figureHTML(fig, f))).join("");
    const under = drawn(true);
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
    boxes().forEach((box) => box.addEventListener("input", () => {
      const v = (box.classList.contains("box-room") ? tidyBox : tidy)(box.value);
      if (box.value !== v) box.value = v;
      S.figureLetters[box.getAttribute("data-square")] = v;
      saveState();
    }));
    refreshFigures();
  }

  export function refreshFigures() {
    if (!S.P.figures) return;
    boxes().forEach((box) => {
      const v = S.figureLetters[box.getAttribute("data-square")] || "";
      if (box.value !== v) box.value = v;
    });
  }
