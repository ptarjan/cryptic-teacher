// What the page prints beside its grid (`figures`): code squares, whose empty squares the solver may fill in, and jigsaw
// pieces, drawn as printed.
import { S } from "./state.js";
import { $ } from "./dom.js";
import { esc } from "./text.js";
import { saveState } from "./progress.js";

  // A code's empty square is saved among the puzzle's letters. Its key ends as an off-grid answer's does: every copy of
  // the app, an older one too, takes such a key for no square of the grid (fitsGrid in entry.js).
  const squareId = (f, x, y) => `figure${f + 1}.${x}.${y}-offgrid`;
  export const figureKeys = () => ((S.P && S.P.figures) || []).flatMap((fig, f) => (fig.kind !== "code" ? []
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

  const boxes = () => [...$("figures").querySelectorAll("input.fig-square")];

  export function renderFigures() {
    const section = $("figures-section");
    if (!section) return;  // a page cached from before there were any
    const figures = S.P.figures || [];
    section.classList.toggle("hidden", !figures.length);
    $("figures").innerHTML = figures.map(figureHTML).join("");
    boxes().forEach((box) => box.addEventListener("input", () => {
      const v = tidy(box.value);
      if (box.value !== v) box.value = v;
      S.figureLetters[box.getAttribute("data-square")] = v;
      saveState();
    }));
    refreshFigures();
  }

  export function refreshFigures() {
    if (!S.P.figures || !$("figures")) return;
    boxes().forEach((box) => {
      const v = S.figureLetters[box.getAttribute("data-square")] || "";
      if (box.value !== v) box.value = v;
    });
  }
