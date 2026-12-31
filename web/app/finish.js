// The finished picture (`finish`): what the solver ends by shading or drawing, laid over the grid with its caption, from
// a button under the grid. Where the solver ends by writing words under the grid (`under`) they come there and the grid
// stays as it is. It gives the theme away: until the grid is complete and right nothing of it is on the page.
import { S } from "./state.js";
import { boardLines, boardOf } from "./board.js";
import { $ } from "./dom.js";
import { saveState } from "./progress.js";
import { linesHtml, makeRoom, signHtml } from "./grid.js";
import { PICTURE } from "./figures.js";
import { esc } from "./text.js";

  // The colour each sign of `cells` stands for: the class .fin-<name> of web/app.css, which has its paint.
  const COLOURS = { s: "shade", x: "black", r: "red", o: "orange", y: "yellow", g: "green", b: "blue", p: "purple", k: "pink", n: "brown" };

  let box = null;     // { all, button, caption, said }, on the page only while there is a picture to ask for
  let laidOn = null;  // the first square's element when the picture was laid: a grid drawn again has others

  const squares = () => S.cells.flat().filter((c) => c && c.el);
  const pictureShown = () => S.figureLetters[PICTURE] === "1";

  // A sign with nothing in it is an outline.
  const bare = ({ text, stroke, circle }) => !text && !stroke && !circle;

  // Only what is on the page changes. The letters, notes and marks of the solver stay as they are, under it.
  function lay({ cells = [], bars = [], signs = [], letters = [], lines }) {
    const grid = $("grid"), board = boardOf(S.P), at = (list, c) => list.find((m) => m.x === c.x && m.y === c.y);
    grid.classList.add("finished");
    grid.setAttribute("aria-label", "Crossword grid, showing the finished picture");
    squares().forEach((c) => {
      const colour = COLOURS[(cells[c.y] || "")[c.x]], bar = (bars[c.y] || "")[c.x], sign = at(signs, c), now = at(letters, c);
      if (colour) c.el.classList.add("fin-paint", "fin-" + colour);
      if (bar === "r" || bar === "+") c.el.classList.add("fin-r");
      if (bar === "b" || bar === "+") c.el.classList.add("fin-b");
      if (now) {
        c.el.classList.add("fin-changed");
        c.el.insertAdjacentHTML("beforeend", `<span class="fin-part fin-letter">${esc(now.letter)}</span>`);
      }
      if (sign) c.el.insertAdjacentHTML("beforeend", `<span class="fin-part fin-sign">${signHtml({ ...sign, circle: sign.circle && !board })}</span>`);
      if (sign && !board && bare(sign)) c.el.classList.add("fin-outline");
    });
    // On a board a circle and an outline follow their square's shape, as printed ones do.
    if (board && signs.some((m) => m.circle || bare(m))) {
      grid.insertAdjacentHTML("beforeend", boardLines({ ...board, outer: 0, tiled: false, bars: [], names: [], fills: [] },
        { dimensions: S.P.dimensions, marked: signs }, (x, y) => signs.some((m) => m.x === x && m.y === y && bare(m))));
      grid.lastElementChild.classList.add("fin-part");
    }
    if (lines) {
      makeRoom({ ...S.P, drawn: (S.P.drawn || []).concat(lines) });
      grid.insertAdjacentHTML("beforeend", linesHtml(S.P, lines, "drawn fin-part"));
    }
  }

  function lift() {
    const grid = $("grid");
    grid.classList.remove("finished");
    grid.setAttribute("aria-label", "Crossword grid");
    grid.querySelectorAll(".fin-part").forEach((el) => el.remove());
    squares().forEach((c) => [...c.el.classList].forEach((name) => { if (name.startsWith("fin-")) c.el.classList.remove(name); }));
    makeRoom(S.P);
  }

  function build() {
    const all = document.createElement("div"), part = (tag, cls) => {
      const el = document.createElement(tag);
      el.className = cls;
      all.appendChild(el);
      return el;
    };
    all.id = "finish-box";
    // The button stands first, so that it does not move under the finger when the caption comes.
    box = { all, button: part("button", "tool"), caption: part("p", "finish-caption"), said: part("p", "sr-only") };
    box.button.type = "button";
    box.said.setAttribute("role", "status");
    box.button.onclick = () => {
      S.figureLetters[PICTURE] = pictureShown() ? "" : "1";
      refreshFinish(true);
      box.said.textContent = S.P.finish.under ? (pictureShown() ? "The words under the grid are shown." : "The words under the grid are hidden.")
        : pictureShown() ? "The finished picture is shown." : "The plain grid is shown.";
      saveState();
    };
    $("grid-wrap").appendChild(all);
  }

  // `complete`: the grid is full and right, and not on paper (checkComplete in celebrate.js).
  export function refreshFinish(complete) {
    const finish = complete && S.P.finish;
    const shown = !!finish && pictureShown(), square = squares()[0], on = square && square.el;
    if (laidOn && (!shown || laidOn !== on)) { lift(); laidOn = null; }
    let lost = 0;
    if (shown && !laidOn && !finish.under) {
      const high = () => $("grid").getBoundingClientRect().height, plain = high();
      lay(finish); laidOn = on;
      lost = Math.max(0, plain - high());
    }
    if (!finish) {
      if (box) box.all.remove();
      box = null;
      return;
    }
    if (!box) build();
    box.all.classList.toggle("on", shown);
    if (lost || !shown) box.all.style.setProperty("--fin-gap", lost + "px");
    box.button.textContent = finish.under ? (shown ? "Hide the words under the grid" : "Show the words under the grid")
      : shown ? "Show the plain grid" : "Show the finished picture";
    box.caption.textContent = shown ? [finish.caption, ...(finish.under || [])].join("\n") : "";
  }
