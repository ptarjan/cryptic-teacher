# Puzzle file format

`puzzles/<series>/<year>/<series>-<n>.json` holds one puzzle as plain JSON. It
is the committed source that every tool reads and writes. `<year>` is the
year of the puzzle's `date`, the calendar day the paper printed it, written
`YYYY-MM-DD`. A book puzzle holds its book's `year`, an integer, instead of a `date` and is
filed under that year. A puzzle with neither goes in `undated`. `tools/puzzle_paths.py` owns that
rule, and `python3 tools/puzzle_paths.py <id>` prints where a puzzle is.
Generated and not committed, `puzzles/<series>-<n>.js` stays flat, so no URL
depends on the year folder. It puts the puzzle in
`window.CRYPTIC_PUZZLES["<series>-<n>"]`: the browser's fields only, with each
entry packed into an array that the script itself unpacks
(`shims.write_shim`). That script is how the page loads a puzzle from
`file://`.

Shape (see "The wordplay tree" below):

```jsonc
{
  "id": "cryptic-30066", "number": 30066,
  "setter": "Tramp", "date": "2026-07-23", "dimensions": {"rows": 15, "cols": 15},
  "source": {"url": "https://www.theguardian.com/crosswords/cryptic/30066"},
  "entries": [
    {
      "number": 16, "direction": "across",
      "position": {"x": 0, "y": 8}, "length": 10,
      "clue": {"text": "Destroying climate, sun reaches highest point", "enumeration": "10"},
      "solution": "CULMINATES",
      "annotation": {
        "definitions": [{"text": "reaches highest point", "at": 24}],
        "wordplay": {"op": "anagram",
          "indicators": [{"text": "Destroying", "note": "destroying a thing breaks it apart, so its letters are rearranged"}],
          "parts": [{"words": "climate, sun", "note": "anagram fodder"}]},
        "explanation": {
          "surface": "…the picture the clue pretends to paint…",
          "walkthrough": "…1-2 sentences on what the blocks cannot show…",
          "definitionFit": "…why the answer means the definition…"
        }
      }
    }
  ]
}
```

`number` is the paper's, except where the paper prints none (`numberIsDate` in `tools/series.py`): it is then the print date, `canberra-900527` the Canberra Times of 27 May 1990. A date's second puzzle of the series adds 50 to the day of the month (`series.SECOND_OF_DAY`): `canberra-900577` is the second of that day, with the same `date`, sorting next to the first; its `name` tells the two apart. Where the paper printed one number over two puzzles, one keeps it and the other adds 100000: `independent-102527` is the "No 2527" of 23 November 1994, `independent-2527` that of the 24th. Its row in `printedTwice` (`tools/series.py`) holds the printed number, which every page shows, and the number it follows in order. There is no other form, and no letter suffix.

`setterNote` is the setter's thanks or apologies printed in brackets after the name ("(with acknowledgements to the shade of W.
McNaught)", Listener 3148), as printed; `setter` is the name alone. A typist writes the whole byline on the note's `setter:` line,
bracket and all, and the filer parts them once two notes have the bracket alike.

A barred grid (the Mephisto, the Listener) also has `bars`, a string per row with a character per cell:
`r` for a bar on the cell's right, `b` for one below it, `+` for both, `.` for neither. A blocked grid
has no `bars`, and its black squares are the cells that no entry covers. `bars` holds the bars the page prints
and no others: a run the page leaves unnumbered is listed in `unnumberedRuns`
(`{x, y, direction}` of its first cell, and `length` when it is over two cells), which the numbering check takes for no
entry (`reconstruct_grid.grid_of`). A run of two is no light (the 1930s Listeners). A run of three or more is a light
the setter left unclued: it is in `unclued` as well, whole or as a straight stretch of a light that bends (the ring
round Azed 2000), and never starts where an entry does (there it has that number, and
is an entry). `puzzle_integrity.unnumbered_fault` refuses a listed run that is not whole there, is an entry's, breaks
either rule for a long one, or is on a grid with neither bars nor black squares (a blocked grid with such a run lists it
too, and has no `bars`).
A quotation that the preamble puts round the outside of a `hex` board (Listener 3050) is one `unclued` light, the whole edge clockwise from the
left end of the top row; its solution is written from there, wherever the quotation begins. `ring_lights.outside_faults` refuses a file without it.
Where such a page has two lists of clues and its preamble says each numbered answer, rearranged with one letter changed, answers a lettered clue that is entered round that number
(Listener 2877, `ring_lights.LETTERED_ANSWERS`), the numbered lines are `notEntered`, each lettered line is `among` every light, and a light whose hexagon prints no number is `unnumbered`.
A clueless light that turns a corner (Listener 1712) is one `unclued` light, its `cells` from end to end, and each straight run of it is in
`unnumberedRuns`. The settled line of `--grids` names it in `"bent"`, by the squares it starts, turns and ends at, rows and columns from 0:
`"bent": [[[1, 0], [0, 0], [0, 3]]]` (`settled_grid.bent_lights`).

A puzzle whose lights do not all run plainly across or down (`puzzle_integrity.check_paths`):

- `lightPaths`: `line` (a light runs from square to neighbouring square: backwards, up, diagonal, bent, or off one edge and on at the opposite one; an across light from the right edge to the left edge one or two rows down, where the preamble says some "solutions are continued into a second line" (Times 2,180); on the layers of a cube, `solid`, from one to the next) or `listed` (the paper lists each light's squares). Without it no entry has `cells`, `label` or `route`. A `board` goes with `line`; a `round` one also with `listed`, for a page that names every mesh of a circular grid and lists the ones each answer fills (Listener 1780): its lights follow no ring or radius; and a `tiles` one, with `squareNames`, whose page names each space in words and prints no name in it (Listener 1610).
- entry `cells`: the light's squares `{x, y}` in the order its `solution` is written; `position` is the first, `length` their number. `direction` stays `across` or `down` (right to left is `across`, upward is `down`; where lights have no direction all are `across`, numbered 1, 2, 3 in the paper's clue order). A `listed` light has its `cells` even where they are a plain run. Where the squares' names stand only along the edges (`noNumbers` with `edgeLabels`), its `label` gives them, by the end squares of straight runs (`a1-d1`, `a8-d8+e8-h8`, Listener 1306) or one by one (`HrCqJmQd`, a row's capital and a column's small letter, Listener 1841), and it has no `route`; or its clue is named otherwise and `route` lists them as printed (`H12 C7 A6`, Listener 1682; `b7, d10, c3`, from the brackets a clue ends in, a name's case the page's own, and no `label`, Listener 3596). A clue that names its own squares this way is a light, never a `looseClues` line. A list headed by rows, whose clues are named by the columns alone (`a`, `b`, `c` under "1-6", Listener 2533), is a `clueGroups` heading, its lights labelled by their end squares too (`a1-a6`); and words the preamble sends on foot "from a3 to a10" are one `unclued` light, its squares in the order the footprints of `drawn` go (`tools/run_lights.py`).
- `squareNames`: on a `listed` `board`, the names the page's words give its squares and print in none of them ("cells in the successive branches ... are numbered outwards", Listener 1610), rows and columns as `squareLabels`, which is then blank; each `route` is names of it parted by commas, "7, 4-2L, 8-3R" (`puzzle_integrity.square_names_fault`).
- `cardHands`: `{"North": [3, 3, 2, 5], "West": ..., "East": ..., "South": ...}`, the diagram is four hands at bridge (Listener 1262): a square to each card and a light to each suit a hand holds, spades first, crossing nowhere. North's suits are rows 0 to 3, West's and East's 4 to 7 side by side, South's 8 to 11 (`tiles.hands_fault`). A clue named by a hand and suit printed beside the squares has that as its `label`, "N. ♠".
- `squareLabels`: the squares' names as the paper gives them, `rows` lists of `cols` strings, `""` for none. Also used without `lightPaths` for a barred grid that prints numbers in squares where no light starts (a diagonal named by them): then every printed number is listed, 1, 2, 3 ... in reading order, and each entry takes the number of its first square. Numbers may stand out of that order only on lights whose clues are all `missing` (Mephisto 2155).
  A plain grid, barred or blocked, may print a letter in a light's first square where others print a number, at every light or at some
  (`tools/lettered.py`; Listener 1472): `squareLabels` has each where it is printed, "a", or "aa" once the alphabet runs out, and "A a" in a square that prints
  one of each because capitals name the across lights and small letters the down ones (so too where one letter stands capital in one square and small in another, Listener 2421). Past "Z" the paper may go on with a figure under the letter
  ("A₁", Listener 1010), a line under it ("a̲", a combining low line, 2181) or Greek; a Greek letter beside a Latin one is for the way that one is not. Each such light's entry has the letter as its `label`, the same one
  at both where one letter starts a light each way, and its `number` is ours and never shown: after the last printed one, the lettered squares in reading
  order. A run of two squares with no letter is in `unnumberedRuns`. A light whose letter only other clues use is `{"missing": true}`, or `{"lines": []}` where
  the page has `looseClues`: sums of the letters tied to no light (`noAnswer`, Listener 3957), or clues under letters that "do not appear in the diagram"
  (`notEntered`, with their `label`, Listener 1825). The app shows the letter in the square and at the clue. A reader types the letters in `<id>.numbers` where they are
  printed ("a 0 3", a line for each of two in one square) and a clue by its letter, `A [a] the clue` or `D [a] the clue`, two readers alike and a sum's signs too; in a
  label file `a-across`, a tab and the clue, or `A` and `a` alone on a page of capitals and small letters. Bare numbers for clues, "(13)", are the clues (`source_rows.figure_list`).
  - A page may name each light by the letter in its first square and its length, "Xn ... denotes an n-digit number reading across starting in the cell labelled X, and xn
    ... downwards" (Listener 4114), with no bar where one ends: it is `lightPaths` `line`, `squareLabels` has the letters, "A c" in a square with one each way, and every entry
    its name as `label`, "B2", "B3", "u4", a `number` of ours and no `cells`. Lights of one letter then lie along each other (`lettered.measured`). An entry is filed for each name
    that a clue has or uses; squares in none of them are an `unclued` light.
  - A number printed with a half, "3½" (Listener 2478), is such a name too: `squareLabels` has it in its square and each light that starts there has it as its `label`,
  - A preamble that gives each light's place "by the reference letter of its first and last digits respectively" (Listener 1328; `tools/end_letters.py`) makes each clue line a light
    from the one square to the other along a row, a column or a diagonal: `squareLabels` has the letters, `label` the light's own name from the clue list, and its clue opens with the two letters as printed, "d — c F (6, 1)".
- `coordinateNames`: `true` where the page names each light's first square by its row's letter (A, B, ... with no I) and its column's number, `G6`, and prints those names for numbers (tag `lettered`'s numbering group; Listener 3542). Each entry's `label` is its first square's name and `squareLabels` has each name in its square; the numbers are ours, in reading order (`tools/lettered.py`). A light another clue names and no line clues is `{"missing": true}`.
- Where the preamble says "U is 'up', B 'back'" (Listener 1914) the clues printed "1B" and "1U" are for lights that run back (`across`) and up (`down`) from
  that number's square to the first bar, the edge or the next printed number, whose square they share. Each has its `cells` in that order, its number, and the
  printed name as `label`; `squareLabels` has the numbers. The puzzle is `sharedLights`. The grid's other runs are `unnumbered`, with `looseClues`. Two readers type the grid, the numbers and
  those words of the preamble alike; `tools/back_lights.py` works the lights out and holds the count and lengths the preamble gives.
- `numberedAlone`: the lights whose numbers alone the page prints, each the number the grid's runs give it, where its preamble says only those clues are in their places (Listeners 1521, 1563). `squareLabels` holds just those numbers, and the other lights are `unnumbered`.
- `idleNumbers`: numbers the page prints in squares where no light starts, with no clue (Mephisto 1815 prints 22 and 23 so), each `{number, x, y}`. Two readers of different models typed each there; the numbers are in `squareLabels`, and no entry has one.
- `halvedLights`: with `looseClues`, unclued lights each of which two clue lines fill but for the square between them (Listeners 1521, 1563, whose eleven-letter border lights are two blocks' five-letter words and a letter). The count of lines against lights reads each as two.
    beside a `number` of ours after the last whole one, which nobody is shown. Every other light keeps its printed number and has no `label`. The lists go in the printed order,
    3, 3½, 4 (`lettered.place`, `placeOf` in the app), and the light is called "3½ across", "3½A". `group` lists it by our number, `"11-across"`, and the light it runs on in says
    "See 3½" as printed, which is a pointer (`groups.pointer_target` gives 3.5). A reader types `3½ 0 3` in `<id>.numbers`, and in `<id>.txt` `A [3½] the clue (5)`; a link as printed,
    `A [3½] (3½, 7) the clue (9)` with `A 7 See 3½`, or with no bracket where the head prints none. Two readers type the grid and the numbers alike. A light of three squares or more must
    have a number, and one with a number and no clue holds the page unless its half is named in another clue or the preamble.
- One bracketed figure that is the whole of one clue among worded ones, and not its light's count ("(18)" on eight squares, Nation
  523), is that clue's `text`, with no key of its own: its `tools/data/printed_letters.json` row says it was seen printed so
  (`source_rows.figure_clue`), and without the row it is a count whose words were lost. `file_typed_pages.py` writes the row where a
  reader and a closer look (`--looks`) typed the line alike.
- `repeatedLetters`: `["d"]`, the letters that `squareLabels` has in more squares than one, as the paper prints them where two lights are one number (Listener 995). Their lights go the same way and have one length and one solution (`lettered.repeat_faults`), or, where the preamble makes each clue an across clue and a down clue side by side (Listener 4260), are one each way, of one length, and the letter's one line has both for its `lights`.
- `numbersInside`: `true` where the page prints some numbers past the first square of their lights, as its preamble says ("jumbled, starting in the numbered cell"). Beside `lightPaths` `line` it is only for a board of `tiles`, each light's name in one of its cells. `squareLabels` has every number where it is printed, each entry's number is in one of its squares, and `position` is still the light's first square (`puzzle_integrity.numbers_inside`).
- `numberedParts`: the parts of a grid that is several diagrams, each printing names of its own for its lights (Listener 4075, either side of a central bar; `tools/grid_parts.py` has the rules and the checks): a `{name, x, y, cols, rows}` rectangle each, no square in two, every light in them. The other squares are black, or white paper (`blank`), where `squareLabels` holds what the page prints beside its diagrams: a heading over one, the name of each row and column. Two diagrams that touch have a bar between them, but where a light runs through both. `number` is the whole grid's sequence, `squareLabels` has the printed names, and every entry has a `label`: printed number, A or D, and its part's name, without the name where the light runs through two ("7A left", "1A").
  - A part prints the numbers 1, 2, 3 ... in reading order, unless its `prints` says `"names"`: numbers of another order (1 to 5 along the top and again down the side), or letters, a capital for an across light and a small one for a down light. A square with both is `"A a"`, and the lights are "A 1" and "a 1" of the part "1". A ring printed round its centre square marks that letter and is no bar (Listener 1717): `grid_parts.boxed` refuses it. `"nothing"` is a part with no name in any square: its lights are "C: row 2" and "C: column 4" ("C: row 2 no 2", the second of that row), or have the names printed beside every row, or above every column.
  - `openBars: true` (with `prints` `"nothing"`) is a part whose bars the solver finds. Its entries are its whole rows and columns, which hold the letters and name no line. A line answered there has its `solution`, which reads along one of them, and no light names it: a fill gives it as `"3-offgrid"`.
  - Clues are lines of a `looseClues` puzzle, `label` the printed name and `heading` its list, wherever several lights have the name: one line with `answers: 2` (or 6) where the line clues each of them, a line for each piece of "a : b : c", or the lines the page prints for each. The page says which lights a line may be for, by their name, and no key repeats that (`grid_parts.choices`); which it is, or whose each answer is, no unsolved file says. A shared line has no `answers` where the page says that some like-named lights go unclued and not which. In a solved puzzle a line is held to lights of its name. A clue whose name one light alone has stays on it.
  - `clued: "in order"` is a part whose lists, one across and one down, each under a heading that names it and the way ("I: Across"), clue some of its rows and columns in the order they stand in, and do not say which have none (Listener 3172, `grid_parts.ordered_lists`): the lines have no `label`, the third of four clues for six rows may be for the third, fourth or fifth, the app says so, and a solved list goes to lights in that order. A light left with no line is unclued. Typed "clues in order". Where the preamble says each part has a keyword, clued apart (Listener 2949), the first lines, one under each part's name and all under a heading that names no part, are `notEntered` (`grid_parts.keyword_lines`).
  - A page that prints a list for each part, under a heading that names it, has each clue on its own light, and the lists in `clueGroups` (`{"heading": "GRID A: ACROSS", "lights": [...]}`, `grid_parts.list_faults`): the app sets the last part's lists as its second column. A light the page's key says is reversed keeps the page's R in its `label` ("7AR left"), and its answer an `alteration`. A light whose first square prints no number is `unnumbered`, with no clue, and its label is its row or column ("left: row 3"). A list whose heading names no part, of lines under letters that no square prints, is `offGrid` lines that are `notEntered` (`grid_parts.outside`; Listener 1872's words A to Z). One whose heading names a part of printed numbers and a way, and whose lines have a letter each and no number (Sunday Telegraph 410's "ACROSS (A)", A to M), is `offGrid` lines too, one for each light of that part and way, with the counts of their lengths; those lights have no clue of their own and stand under the same heading in `clueGroups`, and a solved line is held to a light of its length there (`grid_parts.unplaced_lists`).
  - `"some"` is a part that prints a number in a few squares alone (Listener 1892): its lights are called as those of a part that prints `"nothing"`.
  - `"letters"` is a part where the page has already entered a letter of the answers in some squares (Listeners 1487, 1508, 1613): each is one capital in `squareLabels`, its lights
    are called as those of a part that prints `"nothing"`, and a solution with another letter in such a square is refused.
  - Under "clues lettered", a line printed as a count and no words ("9A (5)", ftcryptic 6208) is a light the page prints no clue for:
    its clue is `missing` with the `enumeration`, which must equal the light's length, or the page is held.
  - Under "clues in turn" the list names no diagram and the preamble says whose clue comes first (cryptic 21246, "clues to the left
    diagram precede those to the right diagram"): a number's two lines are each their own light's clue, and a single line with two counts is shared (`answers: 2`).
  - Typed as `<id>.parts` beside the page's `<id>.grid` and `<id>.numbers`, by two readers alike (`tools/parted_pages.py` says how each line is written).
  - Two puzzles side by side may print one line for a clue of each, "(9:9)" the counts either side of its colon (ftcryptic 9566): a shared line, `answers: 2`, as above. The one clue that "spans both grids" is no such line but the clue of its light in the first part, its `group` the like-named lights of every part. Typed "spans 1 across" beside "clues shared".
  An `offGrid` line with `halved: true` (Listener 2641) is for the two lights of its name, one in each part: its one answer is split into equal halves, either half in either, and its count is the whole answer's.
  An `offGrid` line with `bothWays: true` (Listeners 1068, 1119, 1171, 1224) is a word of a word square: its one answer goes in a light across and the same in one down, and the preamble counts the word squares. Where the page has a line for a whole square instead (Listener 1004) the line is `noAnswer`.
  An `offGrid` line with `dealt: true` (Listener 2657, 2420) is for the like-named light of every diagram: its one answer's letters are dealt among them by a rule the solver finds, equal numbers to each, each light keeping their order, and its count is the whole answer's.
- `annex`: a second grid the page prints beside its numbered one, empty, with no number and no clue, for words the solver works out (Listener 2283's "annex words";
  `tools/annex.py` has the rules and the checks): `{name, x, y, cols, rows}`, its rectangle and the page's name for it. A diagram that prints a number, or has a clue to any of
  its lights, is one of the `numberedParts`; one that only the solver's pen is for, no word of it checked, is a `diagram` in `figures` with `fill`.
  - Its rows, top to bottom, are `unclued` lights with a `note`, "Annex words, row 3"; a fill gives them as `"3-unclued"`, and a wrong or missing letter is told as in any unclued light.
    Its columns are no lights. A row may be shorter than the rest. Nothing else is in it, and a line of white paper (`blank`) stands between the two grids.
  - The numbered grid is what it would be with no annex: `reconstruct_grid.grid_of` leaves the annex out, so no number, count, crossing or share of checked squares changes. It goes with
    none of `annex.NOT_WITH` (a `board`, `openGrid`, `numberedParts`, `edgeLabels` and the like), and with `drawn` where no shape reaches it.
  - A page with several (Listener 2592: a row above the diagram and one beneath) has a list of them, each with its own name, and none shares a square with another.
    In `<id>.annex` the next one begins at its own `name:` line, after the rows of the one before; `beside: above 1` is one over the grid, from that column.
  - Typed as `<id>.annex`, two readers alike: `name: Annex words` where the page heads it (else it is "Annex"), `beside: right 0` (`right` or `left` of the numbered grid, and the row of that, from 0,
    that its first row is level with; or `below`, and the column; negative where it starts
    above or left of the grid's first, as a row that runs out beyond both sides does: `beside: below -2`), then its rows, `.` a square, `#` none and a capital the letter printed in that square
    (Listener 2162's "line starting 'Q'"), which is one of the puzzle's `printed` letters. `<id>.grid`, `<id>.numbers` and `<id>.txt` are of the numbered grid alone.
    The filer judges the page without it, by whatever route its clues take, and lays it on last.
- `barsLeftOut`: `{"added": [[row, column, "r"|"b"]], "notAdopted": [...]}` (the second where there are any), from 0: bars the printed diagram leaves out, which its
  printed solution shows (Listener 3100). `bars` has the added ones; the diagram as printed is `bars` without them. `notAdopted` records
  the other sides where the solution's print differs from `bars`; none of them is filed. Told to the filer as `--told`'s "barsLeftOut"
  with a "solution" proof (`file_typed_pages.solution_proven`), which takes all of: the printed numbers fit with the added bars and not
  without them, two readings of the solution agree on a letter in every square, and both show every added bar.
  For a puzzle filed before its solution (Listener 3055), a row of `tools/data/solution_bars_added.tsv` gives the bar, and
  `hand_answers.adopt_bars` takes it only off the page the row cites and where the clue counts the light it makes.
- `solid`: the parts are a cube (`tools/cube.py` has the rules and the checks). It is not for an `openGrid`, whose way `block` says it.
  - `"layers"`: the parts, all of one size, are its layers in order, and one numbering runs on over them, 1, 2, 3 ... along the rows of the
    first, then of the next (Listeners 1177, 1302, 1663, 2713). A number stands where a light starts across, down or through, which may be a
    through light alone. With `lightPaths: "line"` and `squareLabels`. Across and down lights are as in any grid. A through light goes from its
    square to the like square of each next layer: it has its `cells`, the `label` `"2 Through"`, the `direction` `"down"` and a `number` of
    ours after the last printed one, in the order of its list. `clueGroups` has the three lists. A run of two squares, or a longer one, that the page neither
    numbers nor clues is no entry; a light whose number is printed and has no clue is one, its clue `missing`.
  - `throughBars`: on layers, the thick sides that stop a through light, a string a row: `t` for a square with one between it and the like square
    of the next layer, `.` for any other. The app draws a thick stroke in the square's lower right corner.
    A square shut in on all its sides, thick ones too, is an `unclued` light of one square (Listener 2713's three middle ones), a row
    each of `listener_boxed_eye.tsv`.
  - `"net"`: the parts are the cube's six faces laid out flat, which fold along each side where one lies next to another, with or without white paper
    between them, at every join or at some (Listeners 1480, 1796, 1835, 1892, 2455). Nothing else changes: each face prints its own numbers, and the clue lines say no more of their
    lights than the page does. An answer that a face enters upwards or to the left is its light's, filed as any other, and a solved one has the `alteration` op `reversal`.
  - `edgesMatch: true`: on a net, the squares either side of each edge of the folded cube hold the same, as the preamble says. Which squares those are
    is worked out from how the parts lie and never typed; one that meets a black square has no partner. A fill or a solved puzzle in which two differ is
    refused, and what the app's user types in one goes into the other. Such a square counts as checked. `edgesMatch: "bars"` is a page where the squares either side of a
    bar inside a face do too (Listener 1405: "The link between word and word and between face and face is by duplication of letters in adjoining squares").
    On a `tiles` `board` typed by its points that is the net of another solid, it is the list of the pairs of cells `[[x, y], [x, y]]` that meet once it is folded
    (Listener 1757's dodecahedron), which the filer works out (`cube.solid_meetings`), or that stand either side of a thick line
    where the preamble says their letters are the same (Listener 1655's honeycomb, `seam`).
  - Layers' lights may list their own squares too (Listeners 1637, 1746: `lightPaths` `"listed"`, `cube.list_faults`): each layer has the same letters at
    its edges, so `squareLabels` names a square once in each layer, every part `prints` `nothing`, and `clueGroups` has a list headed with each
    part's name, whose lights lie wholly in it. Typed in `listener_names_eye.tsv`, the layers one above the other, `down` a piece a layer: its heading, its
    first and last clue and its rows, `Shelf 1 = A-D: f g h j k; Shelf 2 = E-G: f g h j k`; and in `<id>.parts`, as any layers.
  - A net's lights may list their own squares (`lightPaths`): rings of a `startHidden` page, each round a square of its own (Listener 1405), or squares named by the
    letters along the edges (Listener 1740, `listed` with `edgeLabels`). The parts then say how the net folds and nothing of the lights' names. An `unclued` light through
    every square, "moving a square at a time", is held to squares that share a side on the cube, over its folded edges as well. Faces the page heads alike, "?", are named
    apart, "? 1", "? 2". Clues under "Face I" to "Face VI" where the page does not say which face that is are `looseClues` lines, each list's first with its `heading`.
  - Black circles in a face (Listener 2455) are its black squares: `#` in `<id>.grid`, and three pairs of rows of `listener_shape_eye.tsv`: `blank`, whole, with `o` on
    the white paper and `s` at each of them; `drawn`, a `{"circle": [2.5, 1.5, 0.42], "fill": "black"}` each; and `digits`, `true`, where the letters become figures.
  - Typed in `<id>.parts`: `solid layers`, `shut 2 0` for a thick side (the row and column in `<id>.grid`, from 0, of the square in front of it), `unclued 9 Down, 2 Through`
    for lights whose number has no clue, and `idle 14` for how many runs of three squares or more the page gives neither a number nor a clue; or `solid net` and
    `edges match` (`edges and bars match`). Layers may be a `looseClues` page (Listeners 1012, 1081: twelve numbered clues, and a list of the rest with no numbers): each
    light with no clue of its own has `"lines": []`, under the number the page prints. The through clues are lines `T 2 the clue (5)` of `<id>.txt`, last, in the page's order, under `# THROUGH`. A closer look (`--looks`) names one by our number, `D 47 the clue (5)`.
- `inserts`: `true` on an Alphabetical Inserts page (Listeners 1172, 1232, 1330, 1525): each across light holds one `printed` letter of the alphabet, and the lists clue only the
  words of three and four letters between those letters, without saying where each goes. `tools/inserts.py` works the lights out of the letters, the `marked` squares, the bars and the
  preamble, and `puzzle_integrity` holds the puzzle to them: the across lights are `unclued`, A to Z; the short words are `unnumbered` entries; the lists are `offGrid`, under their titles.
  Readers type the down clues in `<id>.txt`, with a clue number that prints more than a number before the words, `D 42 (42U) the clue (6)`, and the lists in `<id>.loose`,
  `- [13 (R)] the clue`. The letters go in `tools/data/listener_shape_eye.tsv` as `printed`, the marks in `tools/data/listener_marks_eye.tsv`.
- `columnWords`: `{"2": 3, "3": 3, "10": 3}`, on a page whose narrative clues the across lights and whose numbered clues are for words lying somewhere down the columns, in the
  columns' order (Listener 1192): the columns the preamble gives a number of words, counted from 1. No whole column is a light, and the grid prints no number (`noNumbers`,
  `lightPaths` `line`). `tools/column_words.py` works the across lights out of the bars, one square between two bars among them; the narrative is the first line of `offGrid`,
  `noAnswer`, and each numbered clue a line under its printed `label`, which no light names. `puzzle_integrity` holds the counts to the squares, and a solved puzzle's words to its columns.
  Readers type all the clues in `<id>.loose`: `= the narrative`, then `- [8 rev.] the clue (5)`, `- [10 and 2] the clue (3,4)` and `= [2] See 10.`; `<id>.txt` is empty.
- `numberedLists`: `[{"name": "England 1st innings", "way": "back", "lines": [12, 1]}, ...]`, on a page that numbers each list of its clues from 1 (Listeners 3140, 3216): a
  list's lights run its `way` (`across`, `back` for right to left, `down`, `up`) in its rows or columns, counted from 1 and in the order the numbers go; a line in a list each way
  has two lights, one from each end. Each entry's `label` is its number and list, `3 England 1st innings`, `squareLabels` holds every number printed, `2 5` for two in a square, and
  `clueGroups` has the lists in turn. A list whose numbers go by no line has them as `numbers`, one for each light in that order. A list whose numbers go on from the
  one before has the first of them as `from` (Listener 3248: across 1 to 16, then `"from": 17` for the downs), and there each `label` is the number alone. `tools/numbered_lists.py` works all of it out of the lists and bars, and `puzzle_integrity` holds the puzzle to it. Its head says what a reader types.
- entry `uncrossed`: `true` on a light whose squares are barred off, or shut in by black squares, from every other light: one with no printed clue, its letters got from elsewhere (Listener 3874, an anagram of ten corrected misprints), or one clued as any other, whose clue alone gives it. `apply_solution.check_geometry` refuses a light that crosses nothing and is not marked, and the mark on one that is crossed. It is never typed: the filer sets it from the typed grid on a clued light (`file_typed_pages.wall_off`) and, on a page that names its lights by letters and prints loose lines, on a light whose letter a line or the preamble uses (`lettered_pages.lettered_puzzle`).
- entry `unnumbered`: `true` on a light the page prints no numbered clue for, where its loose answers go where they fit (Listeners 4245, 3848). It needs `squareLabels`, and its clue is `lines`: one of the `looseClues` lines, or none. Its `number` is ours, even where a clued light starts in the same square: after the last printed one, the across lights in reading order and then the down ones. These lights, with any whose number is printed but has no clue (Listener 3732), are as many, and as long, as the clue lines and the unclued lights the preamble counts (`unclued_counts.loose_misfit`, asked by `puzzle_integrity.no_number_faults`); a line's count is no light's where the preamble says it is of the word clued and another is entered (Listener 1727). Where its preamble puts unclued entries round the perimeter and counts the others (Listener 3612), the four sides are the `unnumbered` lights and the lines are for the numbered ones. On a `board` there are only never more of them than clue lines, as its rings have lines too. One light keeps a name and no clue of its own without being `unnumbered`: a light whose two numbers a loose line prints in place of the words it leaves out ("And 50-38, 4-2 a place in the story", Listener 1180) has `label` "50-38" and `clue` `lines`.
  A page that counts its unlettered lights of two squares (Listener 1982, "There are eight unclued lights of 2 digits") has each `unnumbered`, that many exactly.
  A page that names its lights by letters (`tools/lettered.py`) may print neither a letter nor a number for a light of three squares or more: it is `unnumbered`, its `number` ours after the last lettered one, across first, and it has no clue, `{"missing": true}`, or `{"lines": []}` where the page prints none at all (`noClueList`) or loose lines (Listeners 1321, 1707). The settled line names it, `"unnumbered": [[3, 1, "across"]]`, beside its letters, `"numbers": [["A", 0, 0], ["a", 0, 0], ["b", 0, 1]]`; any other such light is refused. One that crosses nothing is `uncrossed` as well. A page with no clue has an empty `<id>.txt`.
  A light of a plain grid may be `unnumbered` with a clue of its own, one alone: the clue's printed number is one more than the last the diagram prints, and its light, the only one after that number in reading order with no number, that way and that length, prints none (Listener 257's 49). `number` is then the clue's, which the app shows at the clue and not in the square (`puzzle_integrity.past_last_fault`). A reader types the clue under its number, and the settled line names the light in `"unnumbered"` (`settled_grid.past_last`).
  `columnsOnly: true` (Listeners 1679, 1776): the diagram's lights are its columns alone. `edgeLabels`.top has the names at their heads, each entry is `down`, `label`led with its column's name, on a `noNumbers` page, and
  nothing rules the rows into lights: `bars` are the lines the page draws (1776's pentominoes), across the columns or not (`puzzle_integrity.columns_fault`). Relations between the lights printed for clues are `looseClues` lines with `noAnswer`.
  A page that letters its rows outside the grid for the across clues and numbers only some squares (Listener 2572) has `edgeLabels` and `squareLabels` as printed, each across entry `label`led with its row's letter, and `clueGroups` for the printed order. A lettered light whose first square prints no number is `unnumbered`, with its clue: its `number` is ours, after the last printed, in reading order (`puzzle_integrity.margin_named_faults`). `file_typed_pages.py --lists` files one from each reader's `.grid`, `.numbers` and `.edges` (`margin_of`), two readers alike, with closer looks at single clues as `listener-<n>.<name>.look`.
- A diagram may leave a number out where a run of two that it does not number stands (Listener 222 prints 18 and then 20): `squareLabels` has the numbers as printed and `unnumberedRuns` that run, which starts between the squares of the two numbers either side (`reconstruct_grid.in_order`). The settled line names it, and every other such run, in `"unnumbered"`; a number missing with no named run there is a misread.
- `startHidden`: `true` where each number is printed in a square of its own and the answer goes round it, through the squares about it (eight, or six on a `hex` or `triangle` board), clockwise or anticlockwise from a square the solver finds (Azed 2664, "Eightsome Reels"). An unsolved light's `cells` go clockwise from the top left; a solved one's go in its answer's order, which `apply_solution` works out from the whole fill (`ring_lights.turn`); `hand_answers.py --grids` takes the answers themselves in `--lines`, as a printed solution shows no starts, and holds each to the letters printed (Listener 4204). The app shows every light clockwise from the top left, solved or not, so the order never gives the start away. An object in place of `true` says what the page does otherwise (`ring_lights.py`): `squares` `"compass"` for the four squares above, below and beside the number, or `"printed"` for the squares the number itself is printed in (Listener 1223), or `"light"` where the lights go round squares of their own, about no printed number (four pentagons that make a hexagon,
  Listener 1251): each closes on itself, side to side or corner to corner, or goes round the thick line its number stands beside, Listener 2565, and one in a single row or column of the grid is no ring, its start told; `centre` where the number's own square takes a letter, the answer's `"first"` (Listener 2244), its first or last (`"end"`, Listener 2929) or `"any"` one; `centreIs` `"label"`, where the preamble puts the letter that labels each clue in the middle square of its light (Listener 3642); `centreIn`, beside `centre`, how many of the answers take the number's own square where the preamble counts them and the page does not say which ("8 are of seven letters and the rest six", Listener 3691): every unsolved light is the squares round its number, a solved one that takes it has one more in its `cells` and `length`, a whole fill has just that many, and the app lets a letter be typed in any numbered square; `way` `"clockwise"` where the page rules out the other way (and beside it `anticlockwise`, the lights whose printed arrows go that way, Listener 1757, and `told`, those whose start the page draws by a thicker radius, Listener 1280, each read one way from its first cell; `told` without `way` is the lights with a printed start and arrow, their cells listed as the arrow goes, Listener 3050, where the preamble says the starting cell and direction are indicated), `open`, on a board of hexagons, every light that a thick side keeps from closing on itself, read from either end, its cells clockwise from one end to the other while it is unsolved, or `"steps"` where the answer goes from square to square across and down through the whole block (Listener 1550), `jumbled` the lights, every even-numbered one, whose letters go in no order where the preamble says so and the rest go round their numbers (Listener 3628), or `"any"` where its letters go in no order, as in the crosses of Listener 1329, whose `beside` `"alphabet"` is what places them: each letter is next in the alphabet to every one over a thick line from it, and of two that could change places the earlier is nearer the middle of the grid, and without `beside` the crossings alone place them, with the `unclued` lights the preamble gives (the perimeter and the numbered squares of Listener 3487); `pair` `true` where two answers of four letters share the eight squares, one clockwise and one anticlockwise, and `solution` is the two run together as entered (TAPE and CORD as TAPEDROC, Listener 3201); `numbersSpell` the preamble's own words for what the letters in the numbered squares make in some order (Listener 1550), and `sidesSpell` for "the six extreme-most letters on each side" or "the letters in the peripheral hexagons", the open squares of the four outer lines (Listeners 2049, 1628); `centres` `"different"` where the letter in the central square is different in each case (Listener 3230); `equalWays` `true` where the preamble has the answers go clockwise or anticlockwise, "an equal number each way" (Listener 2807). A fill is held to both, and the typed-page filer reads both from the preamble. Two ways of reading an answer that put the same letters in the same squares are one. Where a fill still fits more than one way and the preamble says what the perimeter or the numbered squares read, that is an `unclued` light, answered in the fill (`"1-unclued"`); so is a whole grid whose rows read on as one text (Listener 1223), which the app then leaves unshaded. Where the preamble says the letters in the numbered squares form a word square, the `unclued` light over them is filed with the page (`ring_lights.word_square`, Listener 1628). Every light's unsolved `cells` still go clockwise, the number's own square last. A page whose words go about boxes barred on all four sides, no number printed, is `squares` `"light"` with a `centre` and `noNumbers` (Listener 3642). With `looseClues` the lights carry no clue and `offGrid` holds the lines. `words` 2, with `squares` `"light"` alone, is two answers end to end round each face of a football, each either way (Listener 3617, `tools/football.py`); such a puzzle stays unsolved until a check reads two words in one light.
  `way` `"path"` (beside `squares` `"light"`, Listener 3033): every light but the `told` follows the one closed path the page draws an
  example of, which crosses itself. `cells` go along it, unsolved from the topmost (of those the leftmost), and the app shows them so. The
  preamble must say that clues follow the path in the example and that the start is to be found; the `told` are just the lights in one row
  or column; and lights of one length must be one path, moved.
- `lightsCrossBars`: `true` on a page with bars whose preamble says each numbered answer begins in its square and runs as its name says (`A` across, `B` back, `D` down, `U` up), for as many squares as its count, some of them on through a bar (Listener 1688, whose bars part the words of a chain round the grid). Only with `lightPaths` `line`; each entry's `label` has the way, and `offGrid` the clues of the chain, whose squares are an `unclued` light: the preamble must say the chain closes on itself, the bars must leave one closed corridor, and the words' counts less the letters they share must fill it (`bar_paths.chain_light`). `tools/bar_paths.py` holds the preamble's words and the check that a light does cross a bar. To file one, both readers type the grid, or a third look settles it, and their counts must lay the same lights (`file_typed_pages.counted_alike`).
  Also on a page of word squares whose corners lie on each other (Listeners 1068, 1224), where the outline of one cuts the words of another. The preamble counts the squares of each size and says which overlap; `squareLabels` has the number at the left end of each word, and each word is two entries of that number, its row and the column that reads the same. `sharedLights` is `true`, as two words run through a shared corner, and the clues are `offGrid` lines, `bothWays`, with the count their heading gives. `tools/word_squares.py` lays them and refuses a page whose numbers, headings, count of squares or thick bars disagree.
- `chessGame`: `true` where each clue is a man's that moves in a chess game the preamble prints ("Each clue is associated with a piece or pawn that
  moves at least once in the game", Listener 3486), its answer entered along the squares the man stands on in turn. The lights are `listed`, one a man,
  with its squares as `route`; the clues are `looseClues` under White and Black, each `among` its side's lights; a square no man that moves stands on is `blank`. `tools/chess_game.py` plays the game and
  refuses a move no man or two men could make, a check printed wrongly (the last move may leave its check out), and lights that are not the men's squares.
- `sharedLights`: `true` where two lights of one direction have squares in common and neither lies inside the other. On a page whose clues each fill half a column ("Each clue applies to its apposite half-column in the frame", Listener 1711) the halves share their middle line: each entry is `down`, `label`led with the number `edgeLabels` has at its end of the column, and the lines the preamble tells of are `unclued`. `tools/half_columns.py` lays them and refuses a page whose edge numbers, clue numbers or printed counts do not fit its squares.
- `oneSquareLights`: `true` where the page numbers and clues lights of a single square (Listener 1269). `squareLabels` has every printed number, and each such light is shut on both sides along its direction (`puzzle_integrity.lone_faults`). Each count is its light's, or the page's `listener_counts_altered.tsv` row says how they differ. A linked clue's count is of all its lights, each of which has a line of its own (Listener 1594). On a `listed` page it is a light whose list is one square (Listener 1652's "(GQ)"). Where the page prints no number, the preamble has to say how many answers are "replaced by a single-letter grid entry" (Listener 3655): those lights are every square shut on all four sides, filed as across ones with no line named, and each takes a number of ours in reading order.
  A lettered page may have them too: the square prints a letter that has a clue, typed `A [j] the clue (1)`, or that a clue or the preamble uses (Listener 1642).
- A lettered light with no clue whose letter nothing on the page uses is `{"missing": true}` only where a row of `tools/data/listener_unclued_eye.tsv` names it, `jA` or `jD`, with the letters its clue would stand between in the printed list, `-` for none.
- `solutionNote`: `{page, text}`, what the paper printed of the puzzle's counts with its solution on a later page (`page`, that puzzle's id), where its own preamble, if it has one, does not say it. Where the paper printed the solved grid and no word, `text` is that grid's rows of letters, which must have the puzzle's shape and its answers. Filed only where a `listener_counts_altered.tsv` row quotes it, and never shown to a solver.
- entry `label`: the light's name as printed by the clue, on every entry or on none; for `lightPaths` and `numberedParts` puzzles. A `lightPaths` `line` puzzle may name a few of its lights alone: one by the capital letter its first square prints in place of a number, which `squareLabels` has there ("A", Listener 4223), and one by the two printed numbers it runs between ("1-47", Listener 557). Such a light's `number` is ours, after the last printed one; a reader types it so, the name in square brackets (`A 48 [1-47] ...` under `# DIAGONALS`), and the letter in `<id>.numbers` (`A 5 8`). In any other puzzle, only on the entries whose clue prints more than its number, and it says that number ("22B", "B22", "6U", "36B, 51B", "3-7", "12 back", "**4U"), or, on a grid with `edgeLabels`, it names the light's first square by them ("B3", "B3-B7"), or, on one with letters in `squareLabels`, it is its first square's, or the whole row or column the light fills ("A"; Listener 4023, whose page names its rows and columns along the edges and clues each: file it `noNumbers`): `puzzle_integrity.own_label`. An `NB` (across) or `NU` (down) in such a label is a light entered backwards: the puzzle is filed as `lightPaths` `line`, that light's `cells` running from its far end back to its number, and every entry labelled. Otherwise a label says nothing of the way the answer is entered. A `clueLabels` row of `tools/data/listener_shape_eye.tsv`, `{"22-across": "22B"}`, files them. A label of two numbers ("37-5") on a `line` light names the squares it starts and ends at.
  Two linked answers may end in one light. Its clue names both leaders ("See 8D and 43A."), or, where it names one alone ("See 3A."), each leader's `label` is its link as printed, "3A-3D" and "61U-3U" (Listener 946): the filer sets both from the typed labels, and a link that is not printed is refused (`puzzle_io.links_printed`).
  A typed clue line keeps a label as the page prints it. "R", "B." or "U." against the number opens the clue's words ("A 15B. Six-toed" is read "A 15 B. Six-toed"). A link dashed after the line's number and stopped, "A 36-39.", "A 13A-57U.", is read in brackets, "(13A-57U)", hyphens and letters kept: it links the lights where they are those the numbers can name and the printed count is their cells, and with a "B" or "U" in it stays in the words. A label whose letters cannot be placed stays refused: the line's own of the other list, or a "B" among the downs ("D 4B-3B.", Listener 1113). `file_held_copies.apart`.
  A clue the page heads with a number alone is typed "? 20 ... (8)". It is laid on 20's one light with no typed line where both readers type the same such lines and the count fits on the agreed grid (`typed_forms.numbered_only`); else the page is held. Words set between a pair of asterisks are read as italics, and in a count ("(8, *two words*)") the asterisks are dropped.
  On a page that prints no count of letters at all (Listeners 471, 248) the labels are the proof: `(29, 46, 17)` and `(8, 17)` typed at 29 and 8 both take 17, whose own line is a "See" at either or is not there, and `(35, 29)` or `(35) and (29)` takes a 29 that has a clue, and may head a link, of its own (`selfClued`). A label opens on its own light's number and names lights of the grid, or the page is held. `See (29)` is a pointer, and no count.
- entry `block`: the lights whose clues the page prints as one block of its list, a line for each beside their numbers and one count at the end
  (Listener 2823): `["1-across", "5-across"]` on the first. Each light has its own `clue`, line and count; the app shows the lines together and the counts
  as one, "(3,8)". Typed `A 1/5 first line // second line (3,8)`, three lights as `A 1/5/9`: as many numbers, lines and parts of the count, each part its
  light's squares (`typed_forms.unblocked`, `puzzle_integrity.block_faults`). A light whose answer is two words, with two parts of its own, is refused.
- entry `route`: `listed` only, the paper's list of squares as printed (or, where a solve shows that two lists have a square of each exchanged, as
  `tools/data/listed_route_wrong.json` puts them right, held by `tools/listed_routes.py` to what the preamble says the finished diagram reads: Listener 2688). Where the paper places a light by a row or
  a column and the squares along it ("a 10, 1, 3", "2 j-l"), `route` names each square in full, `a10-a1-a3`, as it does names printed with nothing between ("FeAdMj": `Fe-Ad-Mj`), and the entry has
  no `label`. How such a page names its squares is a row of `tools/data/listener_names_eye.tsv`: a column named `+a` there has its name after the row's
  (`4S1W`, `fk`: Listeners 1680, 1182), and an entry of such a page keeps the letter its clue is printed under as its `label`. The list may head the clue or end it,
  with commas or in brackets (`file_typed_pages.names_listed`).

A `line` light may pass over the central column where the preamble says it is ignored (`COLUMN_IGNORED`).
`tools/file_typed_pages.py` files `line` puzzles from two readers' typed bars and numbers (`line_puzzle`) in three cases.
Where the preamble joins the opposite edges and gives every light one length, each light runs over the edge to the next
bar. Where it says sloping clues are entered in the given directions, a reader types each on an across line with its
label (`A 5 (5SE) Jerks making one ... (6)`), and it runs as many squares that way as its count. Where it counts the
lights entered backwards and the page marks their numbers (`6U.`, `21R.`), a reader types the mark the same way on the
clue's own list (`D 6 (6U) A dimwit ... (5)`), and the light's `cells` run from its far end back to its number.

`cells` holds only what the paper tells the solver: where the solver must find that a word goes in backwards, the entry is plain, with an `alteration` op `reversal`.
A light whose own `label` says the way it runs ("9 UP" down, "33B" across; "12.R" with its key "R=reversed") may also stand as a plain run: its answer then takes the one step the
preamble states and a `reversal`, which the label states (Listener 2017: DROSSY less DRO, up the light; `entry_marks.labelled_back`). An "R" ("12R") says so where the preamble gives its key, or where it marks three lights or more of each direction and no label has another letter (Listener 2264; `entry_marks.plain_rs`).

An `alteration` step `replacement` puts a whole other word in the clue's word's place (Genius 105's other partner of a pairing, 212's switched word); `check_alterations` accepts it only where the preamble, printed or reported (`preambleReport`), says so (`puzzle_integrity.replaces_word`: known wording, or a `replacedWord` grant). A linked answer with an altered light is counted light by light: the altered one by its `alteration.from`, the rest by their cells. An `alteration` step `numeral` writes each Roman numeral in the word as its value, in figures, and O as 0 (Listener 1313: SMILING as S10001501NG): a run of IVXLCDM may be cut into any consecutive well-formed numerals. It stands only on an entry the puzzle's `preambleGrants` gives `numeralsAsFigures` (`puzzle_integrity.states_numerals`); the preamble's wording alone grants nothing. `apply_solution` files `digits: true` itself when the preamble says figures are entered or states a 6x6 Playfair square (`source_rows.digits_stated`) and the fill holds a digit.

An answer may be entered, rearranged into another word, at the light of another such clue (Listener 3864, "Witness
Protection": each answer takes a new identity and a new address). The step that rearranges it has `at`, the entry it goes
to, and a `replacement` ends the steps, as this light takes another clue's: 1 across is `{"from": "SHAM", "steps": [{"op":
"anagram", "gives": "MASH", "at": "10-down"}, {"op": "replacement"}]}` over CORNUTOS. The word must be what stands at that
light, and the lights that give up their answers are the ones that take them, one each (`puzzle_integrity.moved_faults`).
It needs the `replacedWord` grant. A fill gives only `answer` and `from`, and `tools/apply_solution.py` finds where each
goes; where one answer fits none of the lights, or two, no `at` is written. The walkthrough tells the solver where the
answer goes and whose stands here. Its tag is `altered`.

An answer that loses one letter and has the rest rearranged, where the preamble states both (Listener 3830), needs only its
`from`: `apply_solution.removed_and_jumbled` files the two steps. Any other answer altered twice (Listener 3848: RIMU, anagrammed, then a letter fitted into the corner of a square) states the words
between in its fill, in order: `{"answer": "M/U/DI/R", "from": "RIMU", "via": ["MUIR"]}`, filed as `steps` whose `gives` are
those words. Each step must be one the preamble states: in its words for that op (`apply_solution.STEP_WORDS`), a misprint
being one letter changed, or, for a letter in the corner of a square, by the `fullSquares` grant and the answer's own cut.
The walkthrough shows each step and its word. `--check-only` runs every check of the write, the write gate's too.

An answer that overruns its light and goes on aslant (Listener 3860: "overrun — the remainder bending at 45 degrees") may be
entered from either end of it: TITANIA goes in from the right, so 7 across reads ATIT. The preamble says no word is reversed, but
the grid shows it: the answer's next letter has to stand aslant of the light's first square (`apply_solution.overrun`). Its fill
needs only `answer`, as the light reads, and `from`, and gets two steps, a `deletion` and a `reversal`. With no such letter there it is refused.

A page may mark at each clue how its answer goes in (Listeners 314 and 374; `tools/entry_marks.py`): stars that the preamble explains
("* Last letter omitted ** Last two letters omitted"), "rev.", the light's number with B or U after it for one entered backwards ("(14B)",
"(3U)"), "(middle letter missing)", and marks for the lights the clue goes on to ("(48-53B*, 31U)"). They are read from the clue as printed, with
nothing filed. A fill gives each such light its `answer` as entered and the whole one as `from`; what the marks do not make of `from`, letter for letter, is
refused, and an answer both cut and reversed gets its two steps with no `via`. The packet lists the marks.

A preamble may have the letters of crossing answers give way to a number where they conflict (Listener 4028, a golf scorecard: "Solvers must
enter single digits in a region of 36 cells, using A=1, B=2 ...; where letters from crossing answers conflict, enter the difference";
`tools/clash_numbers.py`). It counts the squares of one digit, a block of rows and columns, those of two ("which exceeds the letter-value or
difference by a multiple of 26"), and those that take one outline shape, `○`, whose name, HOLE or BALL, the two answers that cross there share. An
entry's `solution` is what its squares hold, "7/5/4/7/9/64", and its `alteration` one `letterValue` step from the answer (`from`: HUDSON), under
the `lettersAsDigits` grant; the squares of two digits are `fullSquares`, by a grant with their `count`, and the fill files `digits` and `symbols`. Every
square is worked out from the two whole answers that cross there, the counts are met, and a number of two digits is the sum of the digits
in line with it, which is what says how many times 26 is added. The app has a key for the shape. What the preamble has the solver change once the
grid is full is not filed.

`cipher`: `{"key": "ENDOPLASMIC", "words": "..."}` where the preamble has some answers entered in cipher, two letters for each of
theirs: its row and column in a square of a key-word and the rest of the alphabet (Listener 3258; `tools/cipher_square.py`). `words` are the
preamble's own; a person files it with the solve, which finds `key`. Each answer in cipher has an `alteration` of one step, `encipher`,
worked out letter by letter; it is every light of two squares to a letter of its clue's count, and no other. A page that has the answers to its
starred clues entered in a code it does not describe files `{"pairs": {"A": "TH", "N": "IS", ...}, "words": "..."}` (Listener 3240): only the clues
with a star, as many as the preamble says, are in code, and each pair is one an answer uses.

`noteNames`: `{"words": "...", "flat": {"x": 1, "y": 6}}` where the answers are made of the names of notes and go in as the notes (the Listener
book's "Symphony in C", book-31020; `tools/note_entry.py`): the letters A to G, the German H for B, and the sol-fa names with DO for C, so TEA BAG
goes in as BABAG. `words` are the preamble's own. FLAT after a note takes no square and flattens it: `flat` is the square of the one accidental,
which holds the plain letter. An answer that is not its own notes has an `alteration` of one step, `noteName`, worked out name by name.

`numberBases`: `{"values": {"A": 10, ...}, "across": [9, 5, ...], "down": [5, 8, ...], "words": "..."}` where each letter is a whole number and
each row and column has a number base (Listener 3329, book-31017; `tools/base_entry.py`): an answer is worth the product of its letters, two words
added and a hyphen a minus sign, and goes in as that number in the base of its line, X for ten and Y for eleven, so SEN in base 5 is 41. `across`
are the bases of the rows from the top, `down` of the columns from the left, `words` the preamble's own. It goes with `digits`, and each entry has
an `alteration` of one step, `inBase`; a clue's count is of the letters of the answer, not of its squares.

`inMorse`: `{"words": "..."}` where the answers go in as Morse, a dot or a dash to a square and nothing between two letters (Listener 941;
`tools/morse_entry.py`), so YAWS takes twelve squares, `-.--.-.--...`. `words` are the preamble's own. It goes with `symbols`, a dot held as `.` and
a dash as `-`, and each entry has an `alteration` of one step, `morse`, whose `from` is the word. An entry's `length` counts squares, not letters.

`turnedAlphabet`: `{"words": "...", "signs": "utopian", "letters": "ABC...", "turns": ["AV", "DE"]}` where the squares take the signs of another alphabet
and some lights are entered upside-down as wholes (Listener 2979; `tools/turned_entry.py`): read from the other end, with each sign turned into another letter's,
so LYNX goes in as UPYL. `turns` are the pairs that change places; any other letter stays itself. A square holds the letter its sign is with the page
upright, so two lights cross as in any grid; one of a pair may be no letter of `letters` (V is a turned A). `words` are the preamble's own. Each light
entered so has an `alteration` of one step, `turnedOver`, whose `from` is the word. The app draws the signs of the set `signs` names (`web/app/turned.js`).
`shown`, `unnamed` and `after` say which signs the preamble prints with their letters, which with a question mark, and the words they stand after.

`lettersAsNumbers`: `{"in": "roman", "words": "..."}` where the preamble has every letter of every answer entered as its
number in the alphabet, over as many squares as the number takes. `in` is `roman` (Listener 1833: GARNET as
VIIIXVIIIXIVVXX) or the base, 2 to 10 (Listener 2404, base 3: BANG as 2111221); `words` are the preamble's own. Each
solved entry then ends on a `letterValue` step, checked letter by letter against that numbering, with no grant needed; a
base also needs `digits: true`. The hints name the numbering. A letter given one arbitrary digit is the `lettersAsDigits`
grant, not this. Two codes give a letter another digit in another square, and need `digits: true` too: `in: "place"` adds the letter's number in the
alphabet and its place in the answer, and the digits of the sum until one is left (Listener 2536, titled "25 Ac., 57 Dn.": GNASH as 87454), and
`in: "oneToSix"` takes a number from one to six whose name has the letter (Listener 2455: TOWER as 24233). There the letters of
every answer that meets at a square, over the edges of the folded page too (`edgesMatch`), leave one number that fits, or the file is refused.

A page may put the symbol of a chemical element in each square and say each of the 92 is there (Listener 1635; `tools/element_symbols.py`): the
fill cuts its answers with slashes ("A/NE/CD/O/TE/S"), and its `fullSquares` are filed once every square holds a symbol, all crossings agree and none
of the 92 is missing. So too where the solver makes a die of the grid and the preamble says some clues have no "conventional grid entry"
(Listener 3734): six squares hold ONE to SIX, each once.

A themed puzzle whose preamble says squares hold printed keyboard symbols files `symbols: true`, the same
waiver for the characters of `source_rows.SYMBOL_NAMES` (not any character). `apply_solution` sets it itself
when the preamble's words say so (`source_rows.SYMBOLS_STATED`) and the fill holds a symbol; an entry whose
answer differs takes an `alteration` with the `symbol` step (REHASHED to RE#ED), checked against the words each
symbol stands for. A puzzle with no preamble files it too when every symbol stands in a square two crossing answers both
give it (Listener 532: ROMEO&JULIET across TOMCOBLEY&ALL); `apply_solution` sets it from the fill. The fill of a held page whose words say it
gives each such answer as entered, with its word as `from` ("ST&&DELIVER" from "STAND AND DELIVER": book-9005).

`sharedSigns: true` beside it says a sign's name is split between the two answers that cross in its square (Listener 3556:
RASTER as R*R across FRISKY as F*Y, ASTE and RISK). No preamble states that, so it rests on two things (`tools/shared_signs.py`):
the preamble leaves it to the solver how answers are entered ("Solvers must deduce where and how to enter them"), and the
solve proves it. Every such square is crossed, its two parts joined are exactly one name of the sign, no sign comes
twice, there are at least four, and every other letter goes in plainly. `apply_solution` sets it from a fill that gives each such
answer as entered and its word as `from`. The walkthrough says which letters the sign stands for, and the app has a key for each
sign no keyboard has.

`unannouncedSigns: {"sign", "note", "readers"}` beside `symbols` is the mark of a puzzle whose squares hold a sign for a whole word though its
preamble does not announce it: only the printed solution shows it (Listener 2849: LIONHEART as `♌HEART`; `tools/unannounced_signs.py`). It is put on
by hand, `note` being the printed solution's own words (with its list of the signed answers, so each word is the print's and not worked out), and without it such a square stays refused. `hand_answers --grids` files the page when three
readings or more are alike in every square, two of them have the note, and each reader's `multi` names the sign; it counts them in `readers`. Every light
through a sign is a listed word, its `alteration.from`, with one name of the sign read there by one `symbol` step. The sign may read LEO one way and LION the
other. Where one light alone meets the square, only one name may make a listed word. The app gives every sign no keyboard has a key, without singling
one out, and says what the sign was once the grid is finished.

A page may put a dot where an across and a down entry clash and count them (Listener 4071: "Five dots must appear in the completed grid.
Four of these result from clashing across and down entries"; `tools/clash_dots.py`). Those words file `symbols`. The dot stands for a run of letters in each of the
two answers, so an entry is `TZI.` with an `alteration` from TZIGANY by one `symbol` step, and its row holds the dot too. The solved page must hold just as
many dots, and its dotted lines must be one across and one down for each clash, every other letter plain. Where the preamble says the clues' counts are of cells
("Numbers in brackets give the numbers of cells used for the grid entries", `source_rows.CELLS_COUNTED`) a line of an `openGrid` is held to its count as entered,
whatever answer it is altered from. Where it says so many clues give "length in brackets for the grid entry, which is the defined answer with one or two letters
skipped" (Listener 4230, `source_rows.SKIPPED_COUNTED`), the count of an altered line is its entry's, which must be its `from` less one or two letters, the
rest in order, and no more lines than it says are altered.

Where it says a second number after the length names one letter of the answer (`8;5`, Listener 4243), the count stays as printed and only the first number is the length (`source_rows.length_alone`). Where the preamble says the printed counts are deliberately not the lights' (TLS 1626's "Apparent mistakes in the puzzle are hints", "some enumerations are wrong"), each count is filed as printed and no length check holds it to the grid (`source_rows.counts_waived`). Where only the clues in italics count other words ("Two are shown in the italicised clues as anagrams together with the number of letters in each", Listener 1594), a clue wholly in `italics` is filed with its counts as printed and every other count is still held to its light (`source_rows.counts_others`); a typist puts such a clue between underscores. Where a preamble tells the change in words of its own, `data/listener_counts_altered.tsv` gives a row of those words, how long a light may be for its count (`-1`, `*2/3`, `middle` of three, `fewer` for one square up to the count, `common` for the counts of two words whose light takes letters they have in common, one square up to the shorter word, `any`) and how many lights differ, all taken from the preamble (or, on a page without one, from the `solutionNote`, quoted after its page's id in brackets) and never from the differences measured, and filing checks every light against it (`source_rows.misaltered`). On the filed puzzle only a count the row's rule explains may differ from its light (`source_rows.count_waived`); any other is still refused. A count misprinted on such a page takes a `printed_count_wrong` row and one in `data/listener_misprint_solutions.tsv`: the answer, and the entry the printed solution has in the light (`file_typed_pages.rows_solved`). Where the rule leaves a light's length open, or a light it changes has no count, nothing printed shows where the light ends, so two separate readings of the bars must be the same (`file_typed_pages.altered_counts`); without such words a mismatch is a misread and is refused. A square boxed in on all four sides, in no light, is let stand where the preamble speaks of isolated cells or `tools/data/listener_boxed_eye.tsv` lists it as seen on the printed grid; a Listener's must be listed, two that adjoin a row each.
Where two or more clues each name a light ("Following 9", "This 9") and each counts its own squares and that light's together (canberra-830329, whose 9-across is the STOCK every themed light leaves out), the counts are filed as printed and waived for those lights (`source_rows.cited_word_lights`, worked out, no key); a solved entry's `alteration` then says what the grid leaves out.

A puzzle whose grid holds digits files `digits: true`: a themed one whose preamble explains them, or one with
no preamble whose answers are spelt with figures (127HOURS). Solutions may then hold 0-9 beside A-Z, every
comparison of an answer or entry keeps them (`source_rows.held_letters`; the wordplay itself stays A-Z), and
the app takes digit keys. It needs a solution with a digit; a preamble alone never waives the letters-only rule,
so an OCR l/1 slip is still refused (`source_rows.digits_waived`, `puzzle_integrity.check_digits`). A fill sets the flag by itself where two
answers that cross both give each figure, an unclued light being one of the two only where the figure stands for a number word of the
clued answer's `from` (Listener 4248: an unclued 4468 across 4FLUSH, 4BYTWO, 6AINE and UNDERW8; `apply_solution.crossed_characters`). A
numerical (`numeric: true`, every answer a number) is a different thing: it is never queued for hints
(`prereset_plan.backlog`, `clue_bag.pickable_ids`, `annotate_check.shape_due` and `hintless_overdue` all drop it), as wordplay reads answers as A-Z only. It is never annotated either, even where its clues are all loose lines (`puzzle_io.puzzle_is_annotated`), so its page says "answers only", or "no answers yet"; once solved the progress page counts it finished (`puzzle_io.hints_complete`) and says how many are shown so. A Listener whose answers are all numbers, whose clues are sums (`source_rows.number_clues`), or whose preamble plainly says every entry is a number (`source_rows.numbers_stated`, which reads "Numbers written thus: 4A.56A are to be read as one number" so too, Listener 937), is refused without the flag (`puzzle_integrity.check_numeric`); `puzzle_write.prepared` sets it from the clues or the preamble whichever reader files the puzzle. A numerical that neither shows gets it from its fill, when every light takes bare figures and every crossing agrees (`apply_solution.figures_throughout`, Listeners 1023, 2499); before that it needs it set by hand. `highFigures` beside it, "A-F", "X" or "A-Z" (the letters of the clues entered among the digits, Listener 3529), says the squares also hold figures above nine, in the preamble's own words ("a digit being any of 0-9 or A-F", Listener 4321; "figures comprise two each of 1, 8 and X", Listener 1547): `puzzle_write.prepared` sets it from them, and `puzzle_integrity.check_high_figures` refuses it without them. Where the clues of a numerical lead to "words of the indicated length" (Listener 2987), its counts are those words' and no light's (`source_rows.words_counted`): the length check passes them over and the site prints "(clued words: 7)".

A quotation quiz (`quotations: true`) has for every clue a quotation with the answer left out, to be named and not worked
out (Listeners 1396, Virgil, and 1672, Aeschylus). No clue has a definition or wordplay, so the puzzle is complete without
hints: no hint queue takes it (`puzzle_io.takes_no_hints`), no check waits for hints on it, and the progress page counts it
done (`puzzle_io.hints_complete`), while its page still says "answers only". It is a person's to set. `puzzle_integrity.check_quotations`
refuses it beside `numeric`, on a puzzle with an annotation, and where a clue shows no gap: a dash, or the numbers of its
light's squares (`route`), or, in one clue of ten at most, dots between two of its words (Listener 1308).

A puzzle whose clues are sums on answers that are words or squares files `sums`, a person's to set, `words` the preamble's own that say so
(`tools/letter_sums.py`). `{"in": "letters"}`: a word is a number in the scale of 26, A=1 to Y=25 and Z=0 (Listeners 240, 287, 408: "Twice a
mediæval weapon"). `{"in": "squares"}`: a clue is the product of the numbers in its light's squares, A ten and B eleven (Listener 4023, "4356"
for BB922). `{"in": "product"}`: a clue is the product of the values of its answer's letters, A=1 to Z=26 (Listener 861, "345,600" for
HEPATIC). `{"in": "total"}`: a clue is those values added up (Listener 1207, "24" for CAT), which that page prints at the
ends of its rows and columns with no list of clues, each total the clue of its light; Listeners 1068, 1119 and 1171 list them as clues, "66." for UPON. On Listener 1317 the clues name no light (`looseClues`): the filer sets
`sums` itself, and `letter_sums.loose_faults` proves each filed answer, and their order where "the lights have been clued in alphabetical order".
Listener 1236 prints each total in letters ("= KF"), as in "a problem in multiplication (the letters represent numbers)" in its preamble. Solved, it has
`"key": "?DHBEGCAFK"`, the letters that stand for 0 to 9 and `?` for a figure with none, which a fill works out (`letter_sums.found_key`);
`coded_faults` proves each total and the multiplication by it, and refuses a key on the unsolved page. Its hints have the op `sum`, `{"op": "sum", "reading": "5 * (? + 14) = AQDSP", "parts": [{"words": ...}]}`, written `sum([the clue's words],
"5 * (? + 14) = AQDSP")`: `?` is the answer, `5D` another light's, a word in capitals its number. The check works the equation out exactly. It
has to be true of this answer and of none within 60 of it; each number and light in it is one the clue names, and each word is printed there or named in the note. In
`squares` the left side is the light's squares in order and the right the clue, in `product` the values of the answer's letters in order and the clue without its commas, and in both a `cryptic` hint is refused. Type `sum`; no definition where
the sum is the whole clue. `search_sums.py ID 8-down "? = 2 * @" --pattern "..R.."` searches the lexicon for such a clue's answers, `@` a word
and `n` a whole number, and the solver's packet names it. A `numeric` puzzle has no `sums`, as it takes no hints.
Two more kinds have clues that settle their answers with nothing else, so `letter_sums.page_faults` proves every filed answer, hint or none.
`{"in": "order"}`: a clue numbers the letters of its answer in the order of the alphabet, equal ones from left to right (Listener 660,
"4-1-8-6-3-2-7-5" for NAPOLEON). `{"in": "code", "key": "SOLVERMATCHDBUNK"}`: a clue is a sum in base 16 whose digits are letters, as its
answer's are, and `key`, filed with the answers, is the sixteen letters that stand for 0 to F (Listener 2878, "ON + US" for AB). A hint of either is the clue, "=" and
the answer: `sum([ON + US], "ON + US = AB")`. Such a puzzle is not `numeric`: its squares hold letters.

A preamble may have every answer encoded by a code "deduced from the puzzle's heading" (Listener 2401: CROSSWORD 2401 SQUARE BY SABRE is 26
characters, one for each letter from A). `tools/heading_code.py` works it out from the number, the title and the setter, a fill then sets `digits` by itself,
and each clued answer, given with its `from`, is held to the code letter by letter, in the fill and in the file.
A page that says each letter or cell is "encoded to a digit" (Listeners 2536, 4299: `source_rows.DIGITS_STATED`) lets a fill set `digits`: each
`answer` is its digits and `from` the word. Where the title is "a key to match these groups to the digits 0 to 9" its ten letters are held to
0 to 9 in order as well (`heading_code.title_digits`: GODLY MIX-UP, G is 0).

Where figures stand for the number words in an answer (Listener 2502: SEVENTEENHUNDER as 17HUNDER), the alteration is a
`symbol` step: in a puzzle with `digits: true` it writes a number word as its figures too (SQUARED and CUBED as 2 and 3),
and is checked word against figure. A 1 may also stand for the letter I and a 0 for the letter O (Listener 3507: OX as 0X,
IO as 10). Two answers run together with such a word across the join are one `from`, both answers
joined (Listener 3727: MARKETSQUAREDEFRAUD as MARKET2EFRAUD). `figuresAsLetters: true` beside it says 1 is also I and 0 is O (PAVONE is entered PAV1, crossing MIEN): each
answer is filed as its crossings spell it, and the app takes either character there and says so under the preamble. A person
files it before the fill; a solved puzzle no answer of which needs it is refused (`puzzle_integrity.check_figures_as_letters`).
Where the preamble has a sharp or flat sign added before one letter of each answer (`source_rows.ACCIDENTALS_STATED`,
Listener 2672: REAPPAREL as REAP#OAREL, HAYDN as HAY♭EN), the `symbol` step is that and nothing else: one sign, before the letter
it turns back into the answer's. A sharp is held as `#`, and the app gives a key for each sign.
Where every square takes one value of several characters, the puzzle has `squaresHold` beside `numeric` (`tools/square_values.py`): `"card"`, a playing card, its rank
and its suit, C, D, H or S ("Solvers should insert the rank and suit of each card", Listeners 2052, 2374, 2813), or `"two digits"`, a number (Listener 2341), or `"00 to 99"`, one
that may be of a single digit and then has a 0 before it, "07" (Listener 3671), or `"0 to 11"`, a digit of the duodecimal scale, ten and eleven a square each, only by the preamble's words "10 and 11 are to be reckoned as digits in the duodecimal scale", from which `puzzle_write.prepared` sets it and `numeric` (Listener 1580), or `"1 to 22"`, one entered as it is, of one digit or two (Listener 3652), or `"1 to 20"`, which may stand on an `ownNames` page (Listener 1537), or `"1 to 36"` (Listener 1219), or `"1 to 70"`, `"1 to 99"` or `"1 to 100"` (Listeners 1905, 2444, 2084), or `"terms in x"`, a term of an algebraic
expression with its sign, the power straight after the x: `"13"`, `"-2X"`, `"8X4"` for 8x to the fourth (Listener 822), or `"halves"`, a whole number below a thousand or one with a half, `"106½"`, `"47"`, `"½"` (Listener 2023). A fill always cuts these
last nine with strokes. Its clues are sums, or, where the preamble says each rank is represented by a different letter (`square_values.ranks_as_letters`, Listeners 3014, 3075), words whose letters
stand for the ranks of a light's cards, so it is never queued for hints. A solved light has its values run together in `solution` and a square at a time in `split`, `"10H/AS/KC"`, also where the light is one square,
and lights that cross give the whole value alike; a fill gives the strokes, or none. The app takes the rank and the suit in either order, by keys of its
own under the grid, and a check asks for both; a half has a key too, and may be typed ".5". Nothing works the sums out but those of `"halves"`.
- Each card is a cell of a `tiles` board, typed as the part of it that shows: rectangles by their corners, or, where cards lie over one another, by the lines the page
  draws (`curves`), a corner that is covered having none. Cards lie apart, so a light is any list of them, over a gap or by every other card, and none need share a side.
  Two clues to one light, to its ranks and to its suits, are its `clue` and its `alsoClued`. Cards in no light, as those left in the pack, are `unclued`, with a `note`.
- On any `board` a light whose letter or number stands beside the cells, by an arrow perhaps, has it as its `label`, and the letter is `drawn` there as `words`: `squareLabels`
  has only what is printed in a cell.
- A page with no lights that names each of its squares and gives sums of them (Listener 2341, a cube of 27 lettered cells and a table to fill) is a `tiles` board of the table's
  boxes: an entry of one square for each, its letter the `label` and in `squareLabels`, `looseClues` with every sum a `noAnswer` line, and the picture of the cube a
  `sketch` in `figures`, its cells' letters as `words`. The app shows the sums as the list, and does not list the squares. Its row of `listener_boards_eye.tsv` says
  `"boxes": {"names": [...], "figures": [...]}`, the letters in reading order (`tiled_pages.boxes`); the page's table of places is its `preambleTable`.
- A row of a `tiles` board says `"ways": ["down"]` where its lights all go one way (Listeners 1204, 1453, 1560, 1719: radial lights alone), so that the rounds of cells owe no number. Its
  counts are the lights' lengths, or as the page's row of `listener_counts_altered.tsv` has it, or as `printed_count_wrong.json` mends one.

A puzzle that enters some answers as the dictionary's pronunciation of them (Listener 3429: MISHIT as MIS'HIT, WHEUGH as HU)
files `respelt`: `{"words": "FOR six-letter solutions, entries ...", "length": 6}`, `words` the preamble's own and `length` the
letters of the answers it covers, where it says so. A person files it before the fill, where the preamble says entries are as a
dictionary shows them. Squares may then hold a stress mark, as an apostrophe, and a hyphen, each in a square of its own. An accent
over a letter is not held (GRĀN is GRAN), and a schwa is held as E: the page says so under the preamble. Each such entry has an
`alteration` whose one step is `respelling`, which a fill's `from` gives and no other puzzle may have; no code checks the
sound, only the count of letters and the crossings. A stress mark stands in no other entry, and `respelt` never
beside `numeric`, `digits`, `symbols`, `lettersAsNumbers` or `alphabet` (`puzzle_integrity.check_respelt`). The hints build the word
itself, not its pronunciation.
Where the letters of one sound share a square (Listener 2333: COUGH as K/O/F, SOUND as S/OW/N/D), that square is in `fullSquares`
under a `preambleGrants` row that quotes the preamble, beside `respelt`. The page speaks of stress marks unless every light is
solved and none holds one.
A printed solution of such a page is typed as it is drawn, accents, schwas and joined letters (œ, two letters of one square) and all,
and `hand_answers.py --grids` reads it so (`as_said`, Listener 2300).
A puzzle whose answers put every space, apostrophe, hyphen and exclamation mark in a square of its own (Listener 2858,
"All-Inclusive": JUDGES' RULES in thirteen) files `punctuationSquares`: `{"seen": "The Listener, 7 August 1986, p38, the printed
solution"}`, `seen` where the print shows it, the preamble or the printed solution. A person files it; no run or fill can. A
space is held as `_` (JUDGES'_RULES), since a fill or a file that trims a string would lose a blank one, and the app draws it as
the visible space; typing a space there writes it, and Enter still turns the cursor. The mark counts in its clue's number and
in the crossing like a letter, the hints build the letters alone, and the key never stands beside `numeric`, `digits`,
`symbols`, `lettersAsNumbers`, `alphabet` or `respelt` (`puzzle_integrity.check_punctuation_squares`). The page says nothing
of it under the preamble, where the setter did not.
`digits` and `symbols` too may be filed by hand on an unsolved puzzle, where the preamble's words are not ones the filer knows.
Listener 4184 says nothing of figures and has `digits` by hand: with NINEPINS as 9PINS and three more so, 1992 stands down a column
and, with ELECTION, MAJOR and KINNOCK, each in a straight line, makes the 24 cells its preamble asks solvers to highlight.

A puzzle whose answers are written in another alphabet files `alphabet`: `"greek"` for Listener 508. Its solutions hold
that alphabet's capitals only, without accents (`az_letters.ALPHABETS`), and every comparison of an answer drops the
accents first (`source_rows.held_letters`). The app takes the letters from a keyboard set to that alphabet, or each from
the Latin key in its place (`ALPHABETS` in `web/app/text.js`: A is Α, W and S are Σ). `puzzle_write.prepared` files it on a
Listener whose title is the language and nothing more ("Greek", "A Greek Crossword", "Greek. Sophocles": `source_rows.alphabet_titled`), or has its name among other words over a preamble that prints two words or more in its letters ("Greek Word-Ladder", Listener 664), or one of whose clues is an anagram of a Greek word with
as many letters as the light has squares, and more in ours (Listener 274, titled "Latin": `alphabet_clued`), or every clue, of eight or more, is in Greek letters alone (Listener 1672, lines of Aeschylus with a gap), unless its
preamble has the answers in our letters or one is filed so, and `check_alphabet` refuses such a page without it. Any other a person files before the
fill, where the page settles it. Its hints are written and checked as any other's: the letters a piece gives are that alphabet's capitals
(`[grizzled]ΠΟΛΙΟΣ`), and any text with no A-Z letter that is written in them is read so (`az_letters.letters`, `ownLetters` in
the app); the run's copy says which alphabet it is. It never stands beside `numeric`, `digits`, `symbols` or `lettersAsNumbers` (`puzzle_integrity.check_alphabet`).

A puzzle some of whose answers are entered in translation, across others in English (Listener 3126), files
`alphabet: {"some": "russian", "words": "Russian Revolution"}`, `words` the title's or the preamble's own that say so. Which answers they are is the
solver's to find. A Russian capital that looks like a Latin one is held as that letter (В is B, Н is H, С is C), so a square where the two
languages cross holds the one shape both print; the rest (`az_letters.MIXED`) are held as they are, Й apart from И, and Ё as Е. The
app has a key under the grid for each letter an English keyboard lacks, and takes a Russian keyboard too. A translated entry has an
`alteration` with the step `translation`, from the English answer, which no other puzzle may have; code checks no meaning, only the
light's length and its crossings. A letter of that alphabet stands in no other entry (`puzzle_integrity.check_alphabet`). Its hints
build the English word.

Curly brackets that the page prints, as round a formula, are typed as printed, and the clue's `asPrinted` keeps each word of it
that holds one (`{(d`, `1)/2}²`). A reader's own mark for what cannot be read always has a question mark in it, `{?}` or `{word?}`; a
bracket without its pair, and a pair that only one reader typed, are unread too (`file_typed_pages.unread`). A brace that `asPrinted`
does not keep is a blog's markup and refused.

A clue with letters that the print itself destroyed, in any alphabet, holds a `▯` for each lost letter, and its `damaged`
lists the damaged places in the text's order (`tools/damaged_print.py`):

```json
"clue": {"text": "Every d▯g has his d▯▯", "damaged": [{"lost": 1}, {"lost": 2, "restored": "ay", "from": "the proverb the clue quotes"}]}
```

`restored` is stored only with `from`, where it comes from, and never in `text`: the app says beside the clue that the print is damaged
and what was restored, "not printed". Where nothing is restored, each word keeps at least one printed letter and one place lost at most two:
a clue that lost more is held. A restored place may be of any length, a whole word too; words lost in a row are a place each, with the spaces
kept in the text (`the ▯▯▯ ▯▯▯▯▯ dog`), and the reader types a `{?}` for each. Restored letters are letters only: a lost apostrophe or
hyphen stays in the text between two places, and a lost figure cannot be restored. A reader types `{?}`, which alone holds the page; two agreeing `damagedClues` rows of `tools/data/listener_shape_eye.tsv`,
`{"12-across": [{"lost": 1}]}`, an item for each `{?}` of that clue in order, with `restored` and `from` where known, say the print is at fault
and file it. A hint is written as for any clue. It quotes the marks: a word given whole, as if printed, is refused unless the
sentence says its letter is restored (`hint_faults`).

A count the print has lost in part or whole (a blot over "(12)") is `damagedCount`, the bracket as printed with a `▯` for each
lost place (`▯2`, `5,▯`). `enumeration` then holds the count the light gives it, with `countFrom` `"grid"`, and the app and pages show
`damagedCount` only. A reader types `#` for each lost digit, or `{?}`; the filer records it only where one part is lost, what was
read fits the light, and no reader read the count whole (`file_typed_pages.rebuilt_counts`).

A preamble may have lost a short word in print too (Listener 2380): a `▯` standing alone in `preamble` is that word, of unknown length. The app,
the page and the print view say "[a word unreadable in print]" there, and nothing guesses it. Each reader types `{?}` for it; every
note must have the same words with it between the same two, two words lost at most, or the preamble is held as unread
(`damaged_print.preambles_agreed`, `preamble_faults`).

Where a hidden phrase of 13 letters stands over the other 13, each entered as the letter above it (Listener 3224), an answer so
changed has a `substitution` step, and a light that is then simplified by i² = j² = k² = ijk = -1 a `symbol` step more; its square
is a `fullSquares` one that `holds` "-1". `tools/paired_letters.py` holds a solved page to one table of 13 pairs, one simplified
light in each set of `clueGroups`, and the clue of each other light to the number its set was turned to (`clueElsewhere`).

Where the preamble has a count of the answers stirred before entry ("Six-letter radials ... but eight of these must be stirred
before entry", Listener 3689), each of those has one `anagram` step. `tools/stirred_lights.py` holds a solved page to the count, and
to the radials where they are what is counted; `hand_answers.py` takes such an answer as `ANSWER>ENTRY`.

Lights may be numbers to the base another light names ("UNCLUED lights are all square. They, and the answers to the starred
clues, are to be entered in _1ac_ fashion", 1 across being HEXADECIMAL, Listener 3213). `tools/based_lights.py` reads the words:
each such light is a number to that base, an unclued one a square where the page says so, and nothing else holds a figure but the
1 or 0 a word crosses, which it writes for its I or O by a `symbol` step. The fill files `digits`.

A square that takes more than one letter is listed in `fullSquares`, whoever made it so: `{"x": 4, "y": 2, "holds": "AJ"}`,
`holds` every letter it takes, in the order the preamble gives. In any other square crossing answers agree, as always; in a
listed one each light's letters are among `holds`, every letter of `holds` is some light's, and two answers clash or one is
cut there (`tools/full_squares.py`, asked by `apply_solution.check_fill` and `puzzle_integrity`).

- Clashes the preamble counts and numbers by how far apart their two letters stand (Listener 3808's dots) are proved by those
  numbers, 1 to the count, each once.
- The setter meant it ("Where letters clash, enter both"): `preambleGrants` holds a `fullSquares` item quoting the words, whose
  `count`, if the preamble says how many squares there are, the list matches. Where the preamble leaves it to the message its clues
  spell, the words are that message's (`messages`, Listener 3404: "FOURTEEN SQUARES MUST BE FILLED"). `[]` is a puzzle not solved yet whose preamble says
  so; a write adds it once the preamble is read. A page that prints an answer in halves (`full_squares.halves`) proves which
  squares they are where every crossing agrees and the count matches. A page that counts the answers holding a group of letters which takes one
  square (Listener 1599, "A Thorny Problem": "27 'haves' and 31 'have-nots'", TH as a thorn) proves them by that count, and code reads
  its words (`preamble_grants.HAVES`). Where the preamble leaves the halving to the solver
  (Listener 3354), a person files `halves: true` on the item: the two letters then stand in either order, and no count is
  needed. An answer of such a page is altered by one step, `halving`, checked pair by pair (Listener 1047: BASEBALL goes in as `"B/A/SL/EL"`,
  BALL over BASE), which no other puzzle may have. The player must fill the square with all its letters. Squares where answers clash and which the finished grid leaves
  blank ("20 squares where crossing words clash ... should be left blank in the final grid", Listener 3569) are the same: both letters
  are what the solver finds there. Code reads those words and their count (`preamble_grants.blank_clashes`), whatever the reader says.
  Where the page counts empty shapes and not squares ("spaces for five rocks of equal size but different shapes", Listener 4255),
  code files `shapes: 5` on the grant (`preamble_grants.SHAPED_EMPTY`), and the empty squares, listed or filled, must make that many
  groups joined side to side, all one size, no two one shape however turned, with no square of several letters
  (`full_squares.shapes_unproved`).
  So too where the page says only that its entry method affects squares, all of them checked (Listener 3994, `preamble_grants.shown_by_entry`):
  a fill then proves them if every crossing agrees and its answers can be cut in no other way (`full_squares._shown_unproved`).
- The preamble says how two answers share a square's letters (`tools/paired_squares.py`): "letters clued once belong to the upper triangle
  of each square and those clued twice to the lower" (Listeners 2112, 2208), one answer has both letters and the other one of them; "two
  consecutive letters must occupy the same square ... their order is flexible" (Listener 2353), both have the same two, in any order.
  The crossings must leave each answer, of the length its clue counts, one way to be cut. `holds` has the letters as the longer part puts
  them, or the across answer, and not in the order of a finished grid that makes words of them. A halved page (`halves`) may state its
  own count, its full squares' letters, "either order" and how many answers are reversed first (Listener 2320): the code reads and checks all four.
- A page may enter the points of the compass as arrows, North at the top for the lights across and at the right for those down (Listener 1114;
  `tools/arrow_squares.py` reads the words). One arrow is then another letter in each direction: across N, E, S, W are down W, N, E, S, and a pair, NE say, may
  take one arrow. Each crossed arrow is a full square that `holds` the across letters and the down ones. A fill gives each answer in its own light's letters, cut where a
  pair shares a square ("A/SW/E/L/L"), and files the squares by itself: every crossing is one arrow or one letter, and the answers can be cut in no
  other way. A filed page is held to the same.
- The page prints the square with its letters already in it (Independent 6,809: "One square in the grid is already filled", with OF in
  it): `printed` has the same letters, `{"x": 7, "y": 7, "letter": "OF"}` beside `{"x": 7, "y": 7, "holds": "OF"}`, and the print is
  the proof, with no words of the preamble needed (`full_squares.prefilled`). A light through it takes a letter more for each letter
  past the first, and its clue's count is held to that (`full_squares.room`). Two readers each type the square as they see it, row and
  column from 1, in `<id>.printed` beside the clues: `row 8, column 8: OF`. The player is given the letters.
- The paper slipped, its own two answers disagreeing: the square has `slip`, a source's sentence (`words`) that names both
  lights or both answers, and the `url` it is on. Both answers must be a source's (`solutions.printed`, `graded`, `hand`, or a
  published or write-up origin), never a model's, and are one letter each there. The player may enter either letter.
- The solver keeps one of the two letters ("Clashes in the grid must be resolved", Listener 4266): the square is no full one,
  as it ends with one letter. The answer that loses its letter there has an `alteration`, a `substitution`, from the word
  clued to what is left in its light, and the crossings agree. A fill says so with `answer` and `from`; which letters are
  kept has to be known first. Its tag is `altered`.
- The solver finds one way to enter every square ("a consistent method of entry for each square in the grid, whether or not there is an
  apparent conflict", Listener 3623): each square ends with one letter, so none is full and the grant is refused. The method is each letter's
  place in the alphabet squared, less the 26s (BERKELEY goes in as DYLQYNYA), and the letters of G and S, E and U are then one. A solve gives
  the plain answers; they prove it when six or more crossings clash and each such pair's places add to 26 (`tools/entry_method.py`), and the
  fill files each entry as it goes in, its answer as `alteration.from`. A file is held to that at every write.
- Two-part answers trade their second parts (Araucaria's book-9045: GOLFCLUB and FANTAIL go in as GOLFBALL and FANCLUB): the entry is
  the answer's first part with another's second, its `alteration` a deletion and an insertion. The starred clues are the altered ones, and
  the parts cut off are together the parts put on (`entry_method.trade_faults`), or the file is refused.
- An answer that puts several letters in one square has `split`, `"DO/U/B/LE"`: a part a square, together its `solution`;
  `length` counts the squares. An `unclued` light is cut the same way. The clue's count may be of the letters or of the
  squares ("numbers after clues refer to the length of the diagram entry", Listener 3531's (5) over H/E/CACTUS/O/R).
- A square the setter leaves empty is listed as `{"x": 6, "y": 6, "empty": true}`, and an answer that jumps it has an empty part there
  (`"ANAEST//HETIST"`). The player is right when nothing is typed in it.
  A light every square of which is so listed (Listener 3674's 15, 16, 23 and 24 across) has no `solution`, and none is missing:
  `puzzle_io.puzzle_is_solved`, and in the app `leftBare` (entry.js), which calls it right when nothing is in it.

- A page may say of its blank squares only that "additions (not substantially changing anything) occur in all solutions" (Listener 3871, a
  preamble with no E in it). Code reads those words as the grant (`tools/left_blank.py`), and a complete fill, each answer with its strokes and its
  `from`, files the squares: one letter is subtracted wherever it stands, every light is altered, each `from` has the letters its clue counts,
  and the crossings leave one way to space the answers, or the two of the "solitary ambiguity", settled by the fewer strokes.

`tools/hand_answers.py --squares` files them, with the answers that need them, and reads a slip's page itself. A complete
fill also files the squares the setter meant, when `preambleGrants` has the item and the fill proves them
(`full_squares.worked_out`): it makes exactly the `count` the preamble gives, with none of
other letters where nearly all are of one pair (3569's M against R); or, with no count, six or more clashes, in several answers, all
stand the same steps apart in the alphabet; or the preamble gives each light one clash for each letter of its clue that no
answer uses, and every light has just that many (Listener 3305, which has the solver draw a symbol there: `holds` is the two
letters it stands for, across then down); or the preamble lets any square hold two letters and does not say how many do
("Every square in the completed grid contains either one or two letters", Listener 3781: `full_squares.ONE_OR_TWO`), and each
full square is accounted for by its own lights, a letter from each of the two that cross there or two from one that nothing
crosses there, with every answer as long as its clue's printed count, six such squares or more, and more crossings that agree
than clash; or both answers put the same several letters in the square; or the
preamble says some answers are one letter too long for their lights (Listener 3830, `full_squares.TOO_LONG`), each clue's count
says whether its answer is, and no other way to cut them has every crossing agree; or it has one square that gives a solution
with one letter, the other and both (Listener 3105, `THREE_WAYS`), and the light there is three words so and cut nowhere else: that
light needs no definition, and which words they are is the hint's to show; or the page prints which way each square is split
(`marked`), and its preamble says that one split across takes one letter of its across answer and two of its down answer, and one split
upright the other way about (Listener 2840, `USED_TWICE`): each answer has just those, and the one letter is of the two; or
the preamble has the two letters of a clash name its square's column and row (Listener 4263, `coordinates: true` on the grant, which code
sets from `preamble_grants.COORDINATES`): the one across and the one down light with no clue and no crossing have the 26 letters of the alphabet
between them, every clash is its column's letter and its row's, and the clashes show which letter is whose; or
it lets some squares hold two letters and prints the phrase that the unchecked letters of its unclued lights make (Listener 3505,
`UNCHECKED_PHRASE`): they make it, no square clashes, and no answer can be cut another way with as few full squares. Any other
clash is refused, as is a square that takes different runs from its two answers (LACK across, B down), or a cut one no other answer crosses
(Listener 4305): a person lists those, and
then the same fill passes, a cut answer given with its strokes. A writer's fresh copy of the same grid keeps both keys (`full_squares.carry`); a hint run may not change the list.

A puzzle whose printed grid is itself lopsided (not half-turn symmetric), confirmed from the page
or from a blog post's picture of the grid that its answers fill (`tools/post_pictures.py`), files
`asymmetric: true`: `tools/grid_halfturn.py` does not hold it, `tools/failed_inputs.py` releases a record held on
that rule at once, and the grid solver may take its one unique grid with no symmetry (`tools/times_grids.py`; a
clues-only record may say it too). A rewrite of the same grid keeps it (`grid_halfturn.carry`); it is refused on a
half-turn symmetric grid (`puzzle_integrity.check_asymmetric`).
A lopsided grid whose numbers are its own and whose every light is as long as its printed count is not held either,
with no flag (`grid_halfturn.pinned`; a count with `countFrom: "grid"` proves nothing).

A page of a diagram and a preamble with no clue at all (Listeners 1489, 1572) files `noClueList: true`: each entry's clue is `"lines": []`,
as a light no clue is printed for, there is no `offGrid`, and the preamble says what every light holds. A ring read from no told start is
`unclued`, its `solution` clockwise from its first cell. The app shows the preamble in the clue list's place, over the lights' names
(`puzzle_integrity.no_list_faults`). `numeric` where it is digits. A one-ring page is filed from two rows `{"rings": [10], "noClueList": true, "starts": {"A": 1, "B": 5}}` of `listener_boards_eye.tsv`
(the squares a letter is printed in, clockwise from the top from 1; the light begins at the first) and each reader's `{"clues": {}, "preamble": "..."}`.
A page whose lights are lists of squares and nothing more (Listener 1709's ten writers) is filed the same way, `lightPaths: "listed"`.

A puzzle whose page lists clues tied to no one light files `looseClues: true` (Listener 3115's two groups of clues with
no number; Listener 2523's sums): the clue list and the lights are then two lists, and which light a line belongs to is
for the solver to find. The lines are the puzzle's `offGrid` items, in print order; a light with no clue at its own
number has `"clue": {"lines": [1]}`, the lines it answers counting `offGrid` from 1, and nothing beside it.
`"lines": []` is a light whose line is not known, or that has none; it is never `missing`, which says the paper lost a
clue and sets off a search for it.
Where no line goes in the grid at all (Listener 3367's journeys of a knight, under the title DAYS), a light with no clue is no
entry but an `unclued` one, though another light prints a number in its first square.

```json
"looseClues": true,
"entries": [{"number": 6, "direction": "down", "position": {"x": 8, "y": 0}, "length": 5, "clue": {"lines": [1]}}],
"offGrid": [
  {"heading": "Fives", "label": "a", "clue": {"text": "Works set to music", "enumeration": "5"}, "solution": "OPERA"},
  {"noAnswer": true, "clue": {"text": "And so the last of them goes home"}}
]
```

An item may then also hold `heading` (the title printed above it and the lines after it), `label` (its name as printed)
and `noAnswer: true` (a sum, a line of verse: no answer of its own, so no `solution`; only in a `numeric` puzzle or on a
line with no enumeration; `hand_answers.py` marks an open numerical's "QZ = UV − 6" so where the printed grid makes it true, Listeners 1212, 1402), and it may print no enumeration. A line's `solution` is the letters of the lights that name
it, an altered light's being its `alteration.from`; the file does not say which of two lights comes first. In a solved
puzzle a light names every line that has an answer. `puzzle_integrity.check_loose` holds the file to this, refuses the
keys without the flag, and refuses the flag where every light has its own clue, unless the lines are a list the page
prints under a title (the first line's `heading`) and repeat none of those clues (Listener 2636's code-words, which no
light names), or each line's `label` is a letter `marked` prints in squares, the line cluing what those squares hold (Listener 509); the grid is checked as any other's. The
page shows a light's line only once the light is right. Sums and statements are not worked out, so a
numerical's answers come from a printed solution, or from a solve whose crossings all agree: `apply_solution.py ID --fill F --model M` files it
with no definitions, and that is all it gets, as the queues pass it over and it takes no hints (`prereset_plan.row_hold`). A wrong
digit in a square that no other light crosses is not seen there, so the solver works the clues out by program first
(Listener 3407: 27 statements true of the numbers 1 to 45, read in base 9, and of their 41 lights). A fill (`tools/apply_solution.py`) names a light's line as `"line": 3`; `tools/file_typed_pages.py`
files such a page from the readers' `<id>.loose`. Clues that match the lights one to one, with no number at all, are a
jigsaw's (`cluesUnplaced`): `tools/file_typed_pages.py` takes them so where the preamble sends the answers wherever they
will go and no line has a label or title (`unlabelled_jigsaw`, independent-7811).

Where the preamble says that answers go "some into one space and some into two" (`unclued_counts.ONE_OR_TWO`, ftcryptic-6655), each
line prints its count, and the lights with no clue are those counts, each whole in one light or split over two.

A ladder whose preamble says each rung has letters "in common with the next" (`unclued_counts.RUNG_LADDER`, Listeners 529,
551) is a `looseClues` page whose lines are its rungs in order, their text as printed. A line that starts with a light's
name ("1d.", "26A.") places its word there; one that says no more is `noAnswer`, and one that names no light is a rung the
diagram does not hold, `notEntered`. `ladder_misfit` and `loose_faults` hold the names to the lights one for one, each of the
rung's length, and to the numbers of rungs placed and clued where the preamble gives them. A run of two squares between two
rungs is no light (`unnumberedRuns`).

The same ladder may give its length first ("In a six-letter word ladder each rung has five of its letters in common with the next", Listener 2212, which writes a light "12 ac."), or look back ("each 'rung' having five letters in common with its predecessor", Listener 252). There a line "23D or 25d." gives its one word to two lights, and the lines under the heading "NOTES" each cite a rung by its number: they are `noAnswer` and no rungs. Or it is a numbered series (Listener 885, `unclued_counts.RUNG_SERIES`): the even-numbered lines are `notEntered`, every odd-numbered line starts with its light (a number alone where only one light is printed at it), and the first and last lines name one light.

Where the preamble says some answers are not for entry (Listener 1146's word ladder, whose verbal clues are bridges between
the words entered), each such line has `notEntered: true`: it is solved, typed and explained like any line, and no light
names it. The key is refused where the printed preamble does not say so. Where the preamble says those answers, split in twos, give the
places of the others (Listener 2361), each pair of letters is a column and a row by `edgeLabels`, the lines printed after the
answer must start in the squares it names, and those starts are not counted as the solver's choice (`open_grid.split_starts`).
Where some clues "are redundant, save that their solutions accord with the theme" and the solver finds which (Listener 3403), no line of the unsolved
page has the key. A fill gives those answers with no `path`, which marks them, and `tools/stowaways.py` holds them to the preamble: as many as the
theme word's letters, whose second letters spell it, and of the other clues as many altered as not. So too where the preamble gives the clues to
the shorter of two words and enters the longer unclued (Listener 3454), or enters a synonym and an antonym of each word clued
(Listener 1583): every line is `notEntered`, and the unclued lights
stay entries with `"clue": {"lines": []}`. A preamble may say it only by its lights: it
speaks of unclued entries and counts none, every line has the key, and the lines' own counts are not all lengths of
those lights (Listener 4050's ingredients). A line of that page that prints only where its
answer goes ("404. 3") is a `noAnswer` line its light names: the light has no clue, so none is owed.

Where the page prints some clues with no number among its numbered ones, each under a pair of them (Listener 1589), the
numbered clues stay on their lights and each unnumbered one is an item whose `after: "4-across"` is the clue it stands
under: the app lists it there. A reader types it `- <4-across> the clue (5)` in the page's `.loose` file.

Where every light's clue is its `lines`, no line stands under a `heading` of Across or Down and none opens with a light's
name ("1D: ..."), the page names no light across or down, and the clue card says "8", not "8A", unless 8 starts a light
each way (`shownName` in `web/app/entry.js`; Listeners 2360, 2978).

A light whose `clue.lines` name two or more lines that no other light names may hold their answers joined in that
order, before any alteration (Listener 3509): each line's `solution` is its own part.

Where the page says a line's answer goes in one of a few lights and leaves which to the solver, the item has
`"among": ["1-down", "2-down"]` (Listener 4221, two clues for each two radii side by side). As many lines name those lights as
there are of them, and a solved light names one of its own (`puzzle_integrity.among_faults`). On an `isometric` board alone lines share some
lights and not others (Listener 1789, each clue for one of two sides of a solid), as many answers in all as lights. A line may name one light alone: where the lines are labelled as the page labels its rows or columns outside the grid (`edgeLabels`), each is for the one light
of its row (Listener 3203, `file_typed_pages.lines_by_edge`; there the number in brackets is how many answers run together in the row, so it stays in `clue.text`). With `answers: 4` one goes in each of four, in no told order. The app has a button at the line
for each light, and at a light shows the clues it may answer, but not which.

Where the page gives the radii of a round grid no clue and spreads each clued word over them, a letter to each of the radii
listed after its clue ("(11, 8, 19, 4, 11)", Listener 1536), the item has `"spread": ["11-down", "8-down", ...]`, one id
for each letter. Each light is listed as often as it has squares, and in a solved puzzle the lines' letters are the
lights' (`puzzle_integrity.spread_faults`). The radii cross nothing, and a light the lines give a letter for each
square counts as checked (`groups.crossing_nothing`). The reading of the grid says `"spread": true`.
A round page cut into named sectors, each with its squares lettered alike, may clue a sector's lights in one paragraph under the letters
each fills ("A: bpfmek chqaldn goij", (6;7;4), Listener 2746). Each run of letters is then a `listed` light whose `route` has the sector before every letter ("Ab Ap Af"),
as `squareLabels` has, `board.sectors` names the sectors, and each paragraph is a line with that many `answers`, which its lights name. Its seen row has
`"sectors": ["C", "B", ...]`, `"coded": ["abcd", "efgh", ...]` (one sector's letters, ring by ring from the outermost in), and may have `headings` and `hub`, the word in the middle.

A round page may clue its radii in groups, one paragraph to each, and leave some of each group unclued ("groups of three radial entries
contain ... one unclued member of a set reading inwards and the jumbled answers to two clues", Listener 3995). Each paragraph is a line with the
group `among`, its `answers`, and `"spare": 1`, how many of those lights it has no clue for. The preamble must count both parts
(`unclued_counts.groups_said`), and every radius be of one such group. The words round its rings, a paragraph to a ring, lie in `open`
chains, one to each run of squares, each in the way the preamble says that ring reads ("Rings 3 and 5 read clockwise, rings 2 and 4
anticlockwise"); a ring's line has no `answers`, as the page does not say how many, until the puzzle is solved:
then `answers` counts its words and `solution` holds them joined in the clue's order, each read along one of those chains (`open_grid.parts_along`). The places with no square are `blank`, and a radius
starts at the first square its segment has. Its seen row has `"paragraphs": true`, `rings`, `black` (those places), `headings` and `centre`.

Where a round number puzzle prints its clues for the squares two lights share, and none for a light ("A3 k", Listener
4010), each is a `noAnswer` line labelled as printed. The reading of the grid says `"crossings": true`, and each line's
two lights must cross. The radii's numbers are printed outside the rim: each radius has its number as its `label`, and the numbers
are `drawn` words there, not `squareLabels`.

Two more keys of a `looseClues` puzzle say what its page does. An item's `answers: 3` is how many answers the one line
is clue to, each in a light of its own (Nation 3460's to-do list, which prints no enumeration; an Azed "Right and
Left", every clue of which is two run together and prints both counts, "6,6"): a solved line is named by that many
lights. Where it prints one count and each of its lights is that long, the count is each light's (Listener 4198).
Where the preamble says "Numbers in brackets refer to the length of the entry at the across number" (Listener 3746: `groups.across_counted`, no key),
a line's `label` is the number of an across light that names it, the count is that light's squares, and nothing is counted of the line's own answers.
Where the clue lines are the cards of a hand of bridge and the preamble alters an answer by its card ("if a card is a discard ... one letter must be
discarded", "the winning card in each trick must have one letter doubled", a winning trump both; Listener 3185: `bridge_tricks.stated`, no key; or "to each answer the letter S,H,D or C must be added", with A, K, Q or J for an honour: Listener 3376, whose 52 lines must then be a whole pack, led and followed as bridge is, and fill the grid as the table), a
line's count is of its answer as clued, its `alteration`'s `from`. A solved hand has one doubled letter in each trick of four lines, which a `heading`
starts, and its discarded letters are those of the phrase the preamble prints. A trump that does both goes by a `twoSteps` grant, `["deletion", "insertion"]`.
Where the preamble says each clue is two, one answer "to be entered at the across number given and the other as an intersecting down"
(Listener 3746), each line has `answers: 2` and its across number as its `label`, that across light names it, each down has `"lines": []`
until it is solved, and then names a line whose across light it crosses (`paired_pages.crossing_faults`). The printed count is the across light's. A Right and Left is two diagrams side by side (`numberedParts`), a line's two lights being those of its `label`
in each; the file never says which answer goes left until it is solved (`tools/andlit_azed.py`, `right_and_left`).
Where the page has each row and column headed by a different letter, those of its first row and first column (Listener 2028), and each lettered
clue gives all the lights of the row or column its letter heads, the puzzle has `"headLetters": {"x": 0, "y": 0}`, the head column and head row:
their lights have the numbered clues, every other light is `unnumbered`, and the lines are `label` "K" with `answers: 3`
(`tools/head_letters.py`). The numbered clues may be typed in the `<id>.loose` too, each `[1]` under its number (Listener 2162), without a count where the page prints none by any clue and its numbered lights fill the head row and column (Listener 2236). Which line of the grid a clue is for is said by no file before it is solved: the app lights it once
the solver has its letter at the head of one, right or wrong, and says at a light what its head letter's clue is.
A line whose whole clue leads to each of its answers ("Every clue yields two answers, each given by the whole of its
length", Listener 3510) has `alsoAnswers` beside `answers`, one object for each answer after the first:
`{"label": "1", "answers": 2, "clue": {…}, "solution": "COATCOAX", "annotation": {…}, "alsoAnswers": [{"annotation": {…}}]}`,
and `[{}]` before it is hinted. The answers are all of the printed count's length, `solution` is them end to end in the
order of the hints, and the ids are "1-offgrid" and "1-offgrid/2" (`1~2-offgrid` in the app). A line that is a pair of clues, each with two
solutions ("each pair of clues yields four answers", Listener 2534), has `answers: 4` and three of `alsoAnswers`, each answer given by
the whole of its own clue of the pair: "1-offgrid", "1-offgrid/2", "/3" and "/4". A clue that is two clues run together, one answer to each,
keeps one `annotation` for the whole of its `solution`, and no `alsoAnswers`.
Where the line's own printed label says which lights its answers go in ("11 and 70, 43R", Listener 1429's DOUBLE LIGHTS), the item has
`lights`, a list of lights for each of its `answers`: `"answers": 2, "lights": [["11-across"], ["70-across", "43-down"]]`, the second in two
pieces. Its `solution` is their letters in that order. A light with no clue of its own names the line in `clue.lines` as ever, and one the
page clues as well keeps its clue (33 across there, also the tail of 31 across). Nothing is for the solver to find, so the app shows the
line at its lights from the start and lists them in no other place (`puzzle_integrity.named_faults`). What the line prints in its bracket,
"(French, Latin 4)", is its `text`: the count is of no light. "67-66" is a light that begins at 67 and goes on through 66, `cells`
bending; its `label` is that. `R` after a number, where the page's own key says "R = reversed.", turns the light (`cells` from its far end
back to the number). Typed `- [11 and 70, 43R] (German, French 4)` in `<id>.loose` under `# DOUBLE LIGHTS`, single lights as
`A 20 [20R] the clue (6)` and `A 19 [19R., 64 down R] (19, 64D) the clue (5)` in `<id>.txt`, with `<id>.numbers`, all by two readers alike
(`file_typed_pages.named_puzzle`). Where only some lines name their lights, by number and way ("2dn", "12ac 35dn:"), and the rest leave
theirs to be found (Listener 3496's couplets and sonnet), those some have `lights` and the others none, all in the printed order
(`name_lines`); verses whose blanks are the unclued lights are `noAnswer` lines, each blank typed "_____" and counted as one light
(`unclued_counts.blanks_said`). Two clues run together under two numbers with a count for each, "1,33 ... (7;7)" (Listener 3608), are
such a line too, `"label": "1,33", "answers": 2, "lights": [["1-across"], ["33-across"]]`: typed `- [1,33] the two clues (7;7)` in
`<id>.loose`, under `# ACROSS` and `# DOWN` where the page heads them so (which is how a number that starts a light each way is told),
with `<id>.numbers`, and an empty `<id>.txt` if every clue is one of a pair. Each count must be its light's. Where the preamble leaves which answer
goes in which light to the solver, the line has the two as its `among` in place of `lights`, as Listener 2592's below, and each count
must be one of theirs.
Such a line may head one answer halved between two lights, `"label": "3-13", "lights": [["3-across", "13-across"]]`
(Listener 1287); a light that another line names too is listed in the `shared` of each line that names it.
A `rounds` row of `tools/data/listener_boards_eye.tsv`, `{"Line 1": [1, 2, 3], ...}`, is a `crossed` board whose words go in the four
cells round each numbered square (Listeners 1132, 1316): each clue heading, and the squares its clues are for, in no order.
A `triangles` row of `tools/data/listener_boards_eye.tsv` is a `tiles` board typed by corners for a triangle cut into triangles, a light
round each (`tiled_pages.triangle_board`): `side`, `letters` on a side (1 or 2), `less` (triangles left out), `clued` (`own`, `heads` or
`any`), `at` (where a triangle's number is printed, `corner` or `middle`), `groups` (parted by thicker lines), `words` (`[text, x, row]`
in sides) and `heads` (`{clue name: heading}`). A letter mirrored across a side is one cell, the side drawn over it and broken there.
A `dodecahedron` row, `{"shape": "tiles", "dodecahedron": {"ways": {"1": "clockwise", ...}}}`, is the net of twelve pentagons (Listeners 1757, 1903): a light of
five round each, a cell along each side, the way its arrow goes; the lettered clues go `among` the twelve, and a numbered one has its pentagon's five cells and the
middle one as its `cells`, `jumbled` ("contains all the (mixed) letters of a five-letter word ... plus one extra letter").
On any board typed by corners or `curves`, clockwise is read from where the cells lie on the page.
Where the preamble says a clue under two numbers leads to a word entered at neither ("At the first of the two numbers a synonym, at the second
an antonym, of the word must be entered", Listener 1583, `groups.word_pairs`), its count is of no light, and several lines may name one. "47B-46,
45D" is `"answers": 2, "lights": [["47-across", "46-down"], ["45-down"]], "backwards": ["47-across"]`: a hyphen joins two whole lights, and
`backwards` lists those this line reads from their far end, as its label marks them (B across, U down), while another line may read the same
light forwards. A number with no letter is of its list's way, or of the other where its list has no such light. Typed as the page has it, `- [47B-46, 45D] the clue (6)`,
in `<id>.loose` under `# ACROSS` and `# DOWN`, the other clues in `<id>.txt`, with `<id>.numbers` and `<id>.grid`, all by two readers alike.
Two clues run together for two lights of a numbered grid, in either order and with ordinary clues about them (Listener 2592), are a line
with `answers: 2` and those two lights as its `among`: `{"label": "4/5", "after": "3-down", "clue": {"text": "...", "enumeration": "2,6"},
"answers": 2, "among": ["4-down", "5-down"]}`. The two lights have `"lines": []`: no unsolved file says which answer is whose. Typed
`- [4/5] the two clues (2, 6)` in `<id>.loose` under `# ACROSS` or `# DOWN`, with `<id>.numbers`; the two lights are of that list, and
the two parts of the count are their squares in some order. The other clues are lines of `<id>.txt`, as ever.
Where every numbered clue is two, for two lights a half-turn apart in either order (Listener 3197, `tools/paired_pages.py`), each is such a
line: `{"label": "1, 42", "clue": {"text": "...", "enumeration": "4;4"}, "answers": 2, "among": ["1-across", "42-across"]}`, typed
`A 1 (1, 42) the two clues (4;4)` in `<id>.txt`. Its lettered clues, in `<id>.loose`, are for squares that make no light.
Where the clues are in three groups and the preamble has the solver "discover to which side of the grid" the answers of two of them go
(Listener 3577, `paired_pages.sides_puzzle`), every clue is typed in `<id>.loose` under its printed heading ("ACROSS — GROUP B"). A double clue
is a line with `answers: 2` and its label's two lights, which mirror each other left and right, as its `among`; of a pair printed under one
label each clue is a line with both lights as its `among`, the second with no `label`; a clue that leads to two answers is its one light's
line, with `answers: 2`. The light the title names ("5d") has no clue: `{"missing": true}`.
Where the preamble says every line is several clues, one for each light its label names in turn (Listener 1036, 2144, 2610;
`unclued_counts.several`), the line has those `lights`: `{"label": "12 1", "clue": {"text": "...", "enumeration": "7; 8"}, "answers": 2,
"lights": [["12-across"], ["1-down"]]}`; where it says the order of the clues need not be the lights' (Listener 1063), they are its
`among`. A light the preamble says is unclued has the clue `{"missing": true}`, and so has one round the edge where it says what fills
the perimeter's squares and counts them (Listener 2456, which prints no number in some). Typed `- [12 1] the clues (7; 8)` in `<id>.loose`.
A line may name lights in its words (`unclued_counts.named_within`), and has them in `lights` after its label's own: the page cuts names
and letters out of a poem and prints their lights in the gaps, `"D51dTIN7dRTO"` (Listener 468), its label the names a line begins with.
Where squares are named by the numbers printed in them (`tools/numbered_squares.py`), which `squareLabels` has wherever they stand, a line's
`cells` are the squares of its numbers in their order, which need be no straight run. So it is with "[1-11]" and a diagonal "[4-25]" by the
numbers at their ends, beside the word squares' own words, `bothWays` (Listeners 916, 997); with "[4-7-10-2-1]" in one word square
(Listeners 1064, 1236); and with numbers that open a clue, "92 18 154 ... Assassinated by Italian Fascists. (9)" (Listener 1007), where a light
that has no clue has `"lines": []`.
A line's `cells` are the squares its answer fills where they are no light of the grid (`tools/line_squares.py`; on a `cuboid` page `tools/cuboid.py`): `[{"x": 0, "y": 2}, ...]`,
one straight run. The page prints the line's `label` in the first of them; with `jumbled: true`, where the preamble says so, in the
middle one, and the letters go in an order the solver finds (3197's A to N, printed in the row that no clue is for: `marked`, off two
readings). No light names such a line; the app lights its squares
and types along them. On a page of the nets of cubes (Listeners 2419, 2524) they are the cube's top, where the label is printed, and the four
about it, `jumbled`, with `"unseen": 1`: a letter of the answer is on the face the page leaves out, so it has one more than its squares.
A part of `numberedParts` with `prints: "squares"` has a letter in some squares, which its clue lines go by and its lights do not
(Listener 3179's diagram I: "b)" under Across, "(3)", is the three squares from b). Its rows and columns are entries with `"lines": []`.
So is each word square of a page with one clue for all its letters (Listener 1004): a part of one letter, whose line is `noAnswer`.
A page's `.parts` needs no "clues" line for it where the `.loose` heads a list for each diagram ("# CLUES I", "# Across", ... "# CLUES II"). Two readers' labels
that differ only by the bracket or full stop printed after them ("b)" and "b", "1." and "1") are one label, filed without it.
An entry's `chain: true` is one light through many squares (`cells`, with `lightPaths: "line"`) that holds the answers
of two or more lines end to end, where the page says the words run on from one marked square to another (Genius No 251):
its `clue.lines` are in the order the words run, no other light names them, and its letters are the lines' solutions
joined. No key says where one word ends. A fill gives a chain's lines their answers itself (`"3-offgrid"`).
`chain: "open"` is one whose page leaves the squares of each word to the solver: they share letters, take every other
square, or start anywhere along it (Listener 1403). On a round `board` a whole ring may be one, as its plain run with no `cells`
(Listener 3256: twelve clued words end to end round the second circle, their start for the solver to find). It names no line, and in a solved puzzle each line that no light names
reads along its letters.
A round board whose clues each name their own squares (`lightPaths: "listed"`) needs no chain for its worded rings: where one list is headed by the circles
its answers go round ("CIRCLES 4/6"), and the preamble counts the circles outwards and says their contents never overlap (Listener 2746), each of those
rings is an `unclued` light and its lines name none. The lines' answers, each used once, must stand end to end clockwise round those rings, from
any square of each, and fill them (`ring_lights.worded`).

A row of one figure says what is drawn and `figure_pages.py` lays the spaces and lights: `wheels` `{"rows": [[how far in, [numbers]], ...]}`, overlapping wheels of four
quarters round a numbered centre (Listener 2439); `stars`, the same rows, six points round each number (2553); `clock` `{"rings", "lines"}`, rings cut by
three lines, each with a double clue that names no ring (1376); `lattice` `{"lines", "shaded"}`, numbered rings and the spaces between them (2766); `blocks`
`{"blocks": [[x, y, way, thick radius], ...], "first"}`, seven-sided blocks and the triangle numbered 1 (1280); `pyramid` `{"base", "sectors", "tiers"}`, the numbered
base and the four faces unfolded round it (1602); `patches` `{"thick", "thin", "lists", "starred"}`, the straight lines round the regions and those that cut them
into spaces, how many clues stand under each heading, and the clues marked `*` (1794); `football` `[[1, 2, 9, 13, 14], ...]`, the hexagons round each of
a ball's twelve pentagons, clockwise from the lowest number, the pentagons in order (3617, "two entries running round each shape"). Its net is ours: face n is row n, a cell at each
side and each corner, the pentagons after the twenty numbered hexagons; every light is `unnumbered`, the printed numbers standing inside the hexagons; `edgesMatch` lists the two cells of each side and the three of each corner, the one board where a cell is in
two pairs, and is checked against the ball itself (`tools/football.py`); a solved light is its two lines' answers end to end, each either way, a hexagon's short of a letter of one of them wherever it occurs; `startHidden` has `"words": 2`, so the lines that share its lights have two answers for each. `globe`
`{"left": {...}, "right": {...}}`, a globe as two round maps (1444): of each its `rings`, the cells of each from the rim in, its thick lines (`bars` before a cell
clockwise, `inner` its side to the pole, `outer` on the rim, the same on both maps), its `marks`, `hub` and `shaded` by ring and cell, and its `turn`, how many sixths
of a cell past the top cell 1 begins. Two paragraphs hide the anagrams of the lights from pole to pole, so those are `unnumbered` and share two `offGrid` lines. Lights the page does not number take ours after its last, in reading order, and an `offGrid` clue line names its light
in `among`. A light labelled by the two printed numbers at its ends (`"2-14"`) may run aslant. `hexagram` `{"rings", "numbers", "star"}`, a hexagon of six wedges cut in
rings (Listeners 1214, 1272, 1426): each number's wedge, ring from the outside and cell clockwise, and where the asterisk stands. A clue is named by the numbers its word passes (`"25-37-47"`); the word goes from one to the next the shortest way, round their ring where both stand in one. Where two such ways are left the light has both (`otherCells`); the page is held where more are, or where the count is not that many cells;
`wall` `{"courses"}`, a brick wall
(Listener 1676): the bricks of each course from the top, `["its number" or "", how wide]`. A clue's word fills its long brick and those that touch it in no given order; `dial` `{"starts", "pile", "below"}`, the cards of a game of
clock patience (Listeners 1667, 1744, 1823): the ring from the outside and the hour of each lettered cell, the words beside the cards in the middle, and whether XIII stands under them.
The word-chain that goes round to the centre is the `unclued` rings.

`brain` `{"column": 12, "branches": 5, "letters": "ABC..."}`, a hexagon of round cells named from its middle column, which count up from Input at the foot to Output at the top, on a
drawn circuit (Listener 1610): cell 4-2L is the second of the branch going up and left from cell 4, and each clue is headed by the cells its answer fills. `hands` is the `cardHands` of a deal (1262).
A count with words in it, "(6, hyphen)" or "(2 abbrevs., 2, 2)", stays at the end of the clue's own.
`cardiagram` `{"size": [across, down], "strip": ["10D", ...]}`, a pack laid out in rows and numbered row by row, each card a light of one letter with its own clue, and under it
a row of boxes, the card the page prints over each in `strip` (Listener 2146). The boxes are `unclued`. Where every light is one square and each square prints its own number or letter, no light is
part of a longer run, and `oneSquareLights` needs no bars between them.

`lettered`, lettered cells that each hold a different number up to what the preamble says (`squaresHold` `"1 to 70"`, ...), and whose clues are relations of the letters, each a
`noAnswer` line. Either `{"circles": {"A": [x, y, radius], ...}, "joins": [["A", "c", "b", "J"], ...], "thick": [...]}`, whole circles joined by strokes, each `joins` the letters along one
straight line and `thick` those drawn heavy (Listeners 1905, 2084), a small circle about one square wide; or `{"rings", "parts", "cells": {"A": [ring in from 0, part clockwise from 1]}, "paths":
[{"style", "through": ["hub", "X", ...]}], "apart"}`, rings cut in equal parts round a black hub, the first part's middle at the top, with curves drawn through the middles of cells,
`dashed`, `dotted`, `dash-dot` or of `crosses`, and `apart` the letters that have no cell (Listener 2444). An underlined letter is its letter and U+0332, a name of its own.
`flower`, 24 petals of 8, 5, 7, 5, 7 and 5 squares round a centre, black wedges between them (Listener 1042): petal n is column n, read outwards, its number at its end, and
the last row is the 24 squares between petals in the second ring. Lights `A`, `B` and `C` go round three rings, each letter in the square that prints it, which is not the light's start.

`masonry` `{"rows": [[2, 2, ...], [1, 2, ..., -4, 2, ..., 1], ...], "level": [[4, 15], ...]}`, a brick wall with a hole (Listener 3733): the bricks of each row in
halves of one, a gap with a minus sign, and the printed bars, each below a row on the half brick counted from the left. Its clues go by `openGrid`'s way `masonry`.

`hexagons` `{"columns": [5, 7, ...], "tops": [7, 4, ...], "grey": [[1, 1], ...], "examples": [["X", ["SW", "7623"], ["NW", "3128"]], ...]}`, a board of hexagons in
upright columns (Listener 3529): how many in each, how far down each begins in halves of a hexagon, the grey ones by column and place from the top, and the page's worked
examples, each the letter in its grey cell and the digits of each arm outwards, which become `figures` of kind `sketch`. Each of its rows is a line of hexagons down to the right; its clues go by `openGrid`'s way `arms`.

`grids` `{"side": 6, "rows": [["1", "2", ...], ["5", ...]]}`, square grids in rows of three, with the numbers beside each row of grids (Listener 3605). The clues are `looseClues` under the page's own
titles: each of the three under "Row 1" is `among` that row of the three grids, and each of those under "Grid 1" `among` the columns of that grid, with `spare`, on every one of them, how many
columns no clue is for, as the preamble says (`unclued_counts.grids_said`). The rows with no number are `unclued`, across all three grids.

`cards` `{"card": [wide, high], "rows": [[x, y, step along, step down, how many, (wide, high)], ...], "names": {"A": ["W", "1.1", "1.2"], ...}}`, a table of playing cards, each card of a
run and each later run lying over those before it, a card named by its run and place, and each letter by the side of its first card it stands on (`""` where the page
prints it elsewhere) with the cards of its line (Listeners 2052, 2773, 3049). It may have `letters` `[[text, side, card], ...]`, `words` `[[text, x, y, size], ...]`, `arrows` and `lines` the page draws,
`shaded` cards that lie face down, `stock`, the run no clue is for, and `thick` and `dashed` lines, each a list of points. `arrows` may list
the letters that have one (Listener 2651's diagonals). Cards side by side, each `[1, 1]` and a step of 1 apart, are a plain square of cards (Listeners 2095, 2651, 4242). There a light may be named by
the letter of its row and those of the two columns it starts and ends in, or the other way round, each printed once beside the board (`label` `"Aa-Af"`, `"bA-bD"`, Listener 2095):
its `cells` are those squares in that order, and it may lie along the row's own light (`tiles.span_fault`). Each square is what shows of a card (`squaresHold: "card"`) and the clues are sums of ranks and suits; a page's second list is `alsoClued`, and a sum of several lines
under no letter is `offGrid`.

`carousel` `{"sectors": 10, "rings": 5, "from": 270, "rim": "ABCDEFGHIJ", "starts": {"a": [1, 1], ...}, "long": 5}`, a pack dealt round: the sectors clockwise from the line `from`
degrees past the top, a letter outside each for the cards from there to the middle, and a letter in the first card, `[sector, ring]`, of each light of `long` cards round (Listener 3075). `arrows` are
the sectors an arrow stands before. With `spiral` the rings are the turns of one path in to the middle and a light round may run on into the next turn, and `top` prints "Top" where the path begins
(Listener 3014). A clue typed with an asterisk beside its letter has it before its words.

`loops` `{"size": [12, 12], "numbers": {"1": [1, 1], ...}, "letters": {"a": [1, 0], ...}}`, lights along a Möbius path (Listener 3033): `numbers` the crossing
of the grid's lines each circled number is printed on, `letters` the square each letter is printed in. Each number's light follows the path of the page's example round its
crossing, or takes only the four squares about it where the path would leave the grid (`startHidden` `way` `"path"`), and each letter's runs plainly the way its clue list says.

`magic` `{"squares": [{"below": "β", "at": [0, 0], "across": ["D", "E", null, ...], "down": ["d", "e", ...], "arrows": ["D3", "D4"]}, ...]}`, a pack dealt into
magic squares (Listener 3187): the big one first and the smaller ones side by side in the rows of the grid under it, `at` where each one's top left corner stands. `across` are the
letters beside the rows, null for one the page leaves out (the clues name it), `down` those over the columns and `arrows` the diagonals, from the top left and from the bottom left. Every clue
is an `offGrid` line that names its `lights` by their letters, a line of the big square or two of the small ones, `"label": "A + D¹"`; the diagonals are `across` lights. A line of the big square that
no clue is for is the one the preamble names, and has `"lines": []`.

`openGrid` is for a page that prints where an answer starts, or less, and leaves the way it runs to the solver (Listener
2055's lines run left, right, up or down and on at the opposite edge), so that no light can be filed. It goes with
`lightPaths: "line"`, `squareLabels` and `looseClues`: the entries are the runs of open squares along the rows, which hold
the letters and have `"clue": {"lines": []}`, and every clue is an `offGrid` line that no entry names. `{"way":
"cardinal"}` (left, right, up or down, on at the opposite edge), `{"way": "straight"}` (the same in any of eight directions, Listener 3363) or `{"way": "touching"}` (from square to touching square; through the sides
that have no bar, where the page prints `bars`: Listener 2448, a maze) is what the page says of
a line's squares after its number, and a solved line is held to it. `{"way": "stairs"}` is right one square and down
one in turn, right first, not past an edge, and `{"way": "diagonal"}` along any diagonal, as a bishop moves, not past an edge
(Listener 2951). `"stops": true` beside `cardinal` or `straight` is a page whose lines end at an edge (Listener 3273: as rooks and bishops
move). `{"ownNames": true}`, with no `way`, is a page that says none and whose list names its clues otherwise than the
diagram does (Listener 2015, under the chess pieces that move; 3086, whose list has the numbers of a round twice): what the diagram prints is `marked`,
`squareLabels` are empty and a solved line states its `path`. Where the squares print nothing, its names are those along the edges (`edgeLabels`),
and the page turns or mirrors each entry after the clue names its first square (Listeners 2097, 2232: "E7"), so the line has no `starts`. `"lightRefs": true` beside it is a barred diagram that prints its numbers, where each line's label names lights in the order they are entered, A and D the light across and down from a number, B (back) and U (up) that light entered backwards (Listener 782: "14A, 32U, 3D"): every line then runs through the squares its label prints and no others. A line with no label may print them as its whole clue, "[6a-12d]" (Listener 943); there "See 6a", beside a light that line 6a's answer runs through, and "Same as 44a" have no answer of their own (`noAnswer`). 
Its preamble may instead displace every light to
the next line at a bar (Listener 1981: each `path` is whole runs between bars), or have every light circle (Listener 2154): there an across line has `answers: 2`, its
`solution` the two end to end and its `path` the row twice, and a jumbled down line's `solution` is its letters as entered, `alteration` `from` the answer, which
`solutions.workedOut` marks (`tools/page_rules.py`). Or it may cycle every answer, its first letters moved to its end (Listener 3313): a `path` runs the way
its list is headed, North and West back to the number, and a label "11 & 12" is a light in two parts, one run after the other. Or the diagram folds to a cube, each list headed by its face (Listener 2305): a `path` crosses its
face, the parallel lights of a face all one way, and squares that come together on the cube hold one letter. A square of an open grid may print two numbers, `"2 26"` (4269) or `"6/7"` (3009), each a line's start; on an `ownNames` page that is the `text` of the square's mark. `{"way": "heading"}` is a page of ordinary lights that prints their numbers and no bars (Listener 4062): a line runs right
from its number in the Across list and down in the Down one, or whichever of the two the solve finds where the list has no such headings
(Listener 3841, whose two clues at 22 go one each way), past no edge and through no bar the page does print, and where it stops is the
solver's to find. Its clue's count is of what it enters (digits, in 4062), not of squares: `cardinal`, `straight` and `heading`
lines are read square by square, so under a `fullSquares` grant a square may hold several letters, which some line must run through
to show, or none. A clue that runs the answers of one row together keeps its count as printed, "4;4" (Listener 3768), and its
`solution` is those letters end to end; the numbers of the later ones have no clue. A line under another title, or
with a name that is no number (4059's lettered clues), or under Diagonal (Listener 3534, whose number may head a row and its
diagonals: a reader's keys are `10`, `10-diagonal`, `13-diagonal-2`), starts and goes where the solve finds, so it states its `path`, and those
paths are held to their crossings as below. `"unprinted": true` beside `cardinal` or `heading` is a diagram that prints a few of the
numbers and leaves the rest to the list (Listeners 4323, 4024): they go along the rows in turn, each after the one before, and a
solved line reads from such a square (`open_grid.in_order`). Where the page gives each line's start, way and squares there is
nothing open, and its lights are filed as entries, as any grid's. The app lights a `heading` line's squares where its count tells
them, and types down a column as well as along a row. `true` says none: its letters are filed from the printed solution, or
from a solve that proves the way, every line reading from its number by exactly one of `straight`, `stairs` and `diagonal` (the last where every line is one) and
the lines crossing as much as once each, which `apply_solution.py` then writes (never `touching`, which bends
wherever the solve's own letters suit it), or from a solve that gives each line's `path` ("0,0 1,1 2,2": column and row, from
0, of the square of each letter), which stays on the line in the file. Where the preamble says a word may be too long ("the ball is out (the word is too long)", Listener
3520), a line's `path` may have fewer squares than its answer has letters: the letters past the edge are filed as the line's `out`, which
the apply reads off the two, and the line has to go straight to the edge it leaves by (`open_grid.out_faults`). Where the preamble counts
A line whose label prints the square of every letter, a column and then the rows in turn by `edgeLabels` ("B 7.6.9.1.8", Listener 2459),
leaves the fill nothing to choose: its `path` must be those squares, and it costs the proof nothing (`open_grid.printed_path`).
So does one on a page where "the positions of subsequent letters are derived by the addition or subtraction of the appropriate increments"
(Listener 1929): its label is the first square, "9,6R", column and row from 1, `edgeLabels` has each one's increment in brackets, "8(4)", and the
`heading` over its list, Addition or Subtraction, says which way they go, on past an edge to the other side. Its `path` must be those squares, and its
answer stands reversed (`alteration`) where the label has R and there alone (`open_grid.stepped_faults`). Two lines from one square are "6,5R" and "6,5-2".
Where the preamble says "an endless chain of links overlapping by two or three letters" and the page's `bars` leave each square open to just two
others, so that they draw one closed track through the grid (the same puzzle, `open_grid.barred_track`), the other lines are the links: each `path`
goes along the track, all one way, from the square its label names if it has one, and shares with the next as many squares as the preamble says
(`open_grid.track_faults`). `hand_answers.py --lines` works the paths out from the printed solution (`open_grid.track_lines`). The bars lay every
step, so the proof pays only for the one way round and for each start that no label names.
Where the preamble says the letters of the alphabet "have been divided into three categories", each entered in its own diagram, and that their
order is otherwise kept (Listener 2657), a line fills the light of its number in every diagram, as many letters to each. Its `path` must be
those squares, each letter in the diagram of its category. The proof pays for the category of each letter the preamble does not tell, and
counts a crossing for only as much as the letters of its diagram make it worth (`open_grid.sorted_faults`).

unclued entries on such a page ("Four long unclued entries", Listener 3398), a solve gives each with its path ("1-unclued") and they are filed as
`uncluedPaths`, apart from `unclued`, which the page places and the app shows. They cross the lines as any line does, but as no clue proves
their words, each costs the proof the choice of its letters (`open_grid.guess_bits`): one of the word list for a listed word in it, one of 26 for
any other letter, so that only real words earn anything. `{"way": "path"}` is the same where the page says a line
starts at its number, and `{"way": "points"}` (Listener 1992) where the answer's own N, E, S and W are its directions and
are not entered, and the clue counts the squares its line occupies: one it comes back to counts once there, and twice in the page's
"used at least twice". `{"way": "chess"}` (Listener 1242) is a board of numbered squares whose lines are named by a chess piece and
the numbers of their first and last squares, "K. 1-26" or "R. 2-13": the line goes from numbered square to numbered square by
that piece's moves, king or rook, and the lines use every square exactly twice. `{"way": "sixways"}` (Listener 3527) is a `hex` `board` whose
lines each run straight from their number in any of its six directions, never past an edge: the entries are its rows. Its `"partSquares":
"Two or more consecutive letters in the solutions to starred clues must temporarily be clumped into a single cell"` has each line whose clue
starts with * take two letters or more of just one full square, and no other line run through any. The submitted diagram has one letter in each
of those squares, and the eight unclued entries give it: they are filed as `uncluedPaths`, straight lines like the rest, which agree where they meet
and between them run through every full square (`open_grid.clump_faults`, `submitted`). `{"way": "strips"}` (Listener 3341) is a `board` of
triangles whose lines each run from their number along one of the three strips through it, either way: the entries are the
level strips, top to bottom, each with its `cells`. Where such a page has several diagrams made of the same pieces, each numbered on
its own (Listener 3095), `diagrams` lists them, `[{"heading": "Diagram A", "rows": 12}, ...]`: one above the other in the grid, each
with the title of its list of clues and the count of its strips, and a line's number is the one in its own diagram.
`pieces`, `{"heading": "Pieces", "words": ...}`, is the list whose answers are each the letters of one piece, jumbled, with the preamble's words
for it; those lines read nowhere, and each solved diagram holds just their letters (`open_grid.diagram_faults`). Five pages have a rule of their own (`open_grid.layings`): `quadrangle` (1124), `reflect` (3584), `snooker`
(2856: a corner square, or the middle one of a long side, holds the letter its shot lays there and then the two in the pocket), `split` (2568, whose clues print the difference of the two parts) and `block` (4168, a
solid whose layers are the grid's `numberedParts`, all of one size and in order: an answer goes through the layers as well as along them). The lines of all
these must prove their own paths (`open_grid.unproved`): the letters that two lines share, each worth log2 15 bits, outweigh by
20 bits the choices made in laying the lines, and every line shares one. Where the preamble says that answers contain the way they are
entered (Listener 3286), a line whose whole answer (`alteration.from`) has one part OVER, ABOVE, ON, UNDER or BELOW the other, and which lies
just so, is held to the choice of that word and not to its bends (`tools/entry_instructions.py`). A square no line runs through is left empty
(`fullSquares`), which needs no grant. `{"way": "cited"}` is a page, its diagram numbered or not, whose every clue prints the square of each letter of
its answer, in order, before or after its words, and says so (`open_grid.CITES_SAID`; Listeners 1495, 1522, 1539, 1653):
two letters, the names of the column and row along the edges (`edgeLabels`; "Gb" where the rows have small ones, Listener 1586), or four figures, two of the column and two
of the row, from 0. Nothing is chosen, so there is no path to prove: `apply_solution.py` writes each line's `path` from
its clue, and a letter must stand where its reference says (`open_grid.cited_faults`). A reference that names no square
is a misprint (1522's "CF"): the fill's `path` gives that one square, which keeps the half that does name one. The
squares no clue names hold what the preamble has the solver insert, and are empty where it has them blacked in. `"northing": true`
says that figures count the rows from the foot of the grid, as a map's do (Listener 1539, whose solution says so).
`"sheets": {"U": "0,0,3,4,73", "Q": "3,0,10,4,03"}` says that the grid is sheets of a map (Listener 1621, "U83, V97"): for each
sheet letter its first column and row in the grid, its columns and rows, and the figures east and north of its top left square, which
rise by one to the right and up the page. Every square is in one sheet and named by the clues just once, no reference is a misprint, and the
lines between the sheets are `drawn`, not `bars` (`open_grid.sheet_faults`). In `tools/data/listener_open_eye.tsv` it is
`cited sheets=U:0,0,3,4,73;Q:3,0,10,4,03`.
`"firstLast": true` says that each clue names the squares of its answer's first and last figures alone, row and then column,
and the answer is the straight run between them (Listener 1049's "17,15"). `"labelled": true` says that each line's `label` is the
printed numbers of its two squares ("1, 2"), where a form of the name clued goes that the preamble says the puzzle explains (Listener
2100, `tools/index_marks.py`): a solved line has the name, which the count is of, as `alteration.from`, with one step, `indexMark`. A capital
the diagram prints (`marked`) is a letter of the grid. `{"way": "plain"}` is a page
whose diagram prints no number, and whose answers run across or down for the solver to place
(an Azed "Carte Blanche", tag `blank-grid`): `squareLabels` is all empty, each line is under an Across or a Down `heading`,
and a solved line reads along a row or down a column; with `"wraps": true` one that goes over the right or the bottom edge goes on at
the start of the same row or column (Listener 4131, a torus; `either` takes it too), and typing goes on there. `{"way": "plain", "built": true}`
is a page that prints no grid at all and has the solver build one (Listener 3713, "Solvers will need to construct the grid, which is composed of
squares touching along common sides"). Its squares are a sheet to build on, with as many rows and columns as the longer of its two lists has lines, and any
other size is refused: the size, outline and bars of the grid are the answer's, and are never filed before it. It has no
`bars`, black square or printed mark, and `barsToAdd` only where the preamble asks for bars (3713's are "not required"). A solved fill leaves the rest of the sheet empty, its squares touch in one piece with none empty inside, and a down
answer goes on over the built grid's own edge, with no `wraps` (`tools/built_grid.py`).
What 3713's answers build is no flat grid but a strip of 3 rows by 54 squares given a half turn and joined end to end. The page does not say so, so nothing filed before the solve
does: the unsolved page is the blank sheet, and `strip` or a line's `path` on it is refused. `tools/apply_solution.py` works the shape out from the answers alone (`built_grid.strip`) and
writes it with them: `"strip": {"long": 27, "deep": 3, "halfTurn": true}`, the squares along one side of the strip and its rows, and each line's `path`. It lies on
the sheet cut open, at the top left: the rows of the front, then under them those of the back, so that an across line goes off the right end of a row of the front on to
the same row of the back, and a down line over the edge to the other side in its own column. The check works `strip` and every `path` out again and refuses any other, answers
that do not fill exactly one such strip, and, where the preamble says the unclued lines are fully checked, a square of theirs that no down line crosses.
In `tools/data/listener_open_eye.tsv` it is `plain built`. `{"way": "either", "inwards": true}`
is a page whose answers each begin at an edge and read away from it, leftwards from the right edge and upwards from the bottom one, each from an end
of its own (Listener 3185, a bridge table with a hand at each side). Any bars and black squares the page does print are filed as in any
grid (Listener 3624, which leaves out twenty-two of its bars), and no solved line runs over one. The list's own names, "3" or "K", stay
on the lines as `label` and say nothing of where they start; a number or letter the diagram prints that is no clue's is `marked` text
(Listener 4003). `"drift": {"words": "Below the line, answers reading across may drift gently up and down", "after": 7}` (Listener 3418, `plain`)
says that under the line printed below the first seven rows, an answer across goes at each letter into the same row or the next one up or down. No answer
across goes over the line, and the answers down run through it. Once all are solved, some answer runs through every square, and where the preamble says so
the answers start in the order of their clues and the arrangement is its own mirror image; the unclued answer it has shaded is filed with
its squares as `uncluedPaths` (`open_grid.drift_faults`). `"barred": true`, on a `plain` or `either` page, says that the page prints every bar, so that each run of two squares or
more between them is a light, and only which clue goes where is left to the solver (`tools/barred_lights.py`). The clues' counts have to be
the runs' lengths, each list for its own way. A count the paper printed wrong is held to them as its row of `source_rows.PRINTED_COUNT_WRONG`
reads it ("listener-773/3-offgrid"). Where the preamble has the solver ignore some clues for filling the grid, and does not say which, `"ignored": 1` is its count
(Listener 4137, and 3969's "two answers will be left over", 3130's five "definitionless clues" that "do not lead to across or down lights"): a solved list has just so many answers that do not read in the grid. `"partSquares":
"Dots should be placed in squares which are required to contain more than one letter"` (Listener 3451, `cardinal`, whose clues count squares)
has each line take some of the letters of a full square, in a row, and leave the rest: HOLY WAR and RAWHEAD meet at HOLYHEAD. Each line then reads
over just as many squares as its clue counts, and each letter of a full square is one that some line takes (`open_grid.part_faults`). Where the clues count letters, the
words have to say that the full squares hold a list, and a `fullSquares` grant goes with them: all its members, each in one square
(`open_grid.LISTED_SQUARES`, `member_faults`). Listener 3638 (`cardinal`) has "squares need to accommodate several letters, comprising all members (no duplicates) of
a famous list"; 3634 (`either`) has "drawing the various bodies, the relative positions of which can be confirmed with compasses", where a line
across and a line down make each name between them and the bodies stand further from the Sun in their order (`split_faults`). Listener 3588
(`cardinal`) has "Where solutions clash, a settlement must be reached": ten places by the San Andreas Fault, each made by the lines through its
square, every letter taken by one of them (SACRAL and PIMENTO make SACRAMENTO; `SHARED_OUT`). Its `"offset": {"words": "Any solution crossing the
line must be translated thematically", "after": 4, "right": 1}` is the fault: a line that goes right out of the fourth column goes on a row lower, one that
goes left into it a row higher, over the one bar the page prints down every row there (`offset_page_faults`). `"twoFills":
true` (`either`, Listener 1486: "There are two solutions; the 'design' is the same for each solution") is of a grid filled twice: each square that is not
black holds two letters, the first solution's and then the second's, and each line has `answers: 2` and one of `alsoAnswers`, its `solution` the two end to
end. The preamble has to say four things (`open_grid.TWO_FILLS`), and a solved grid is held to them: blacks symmetrical about the centre, and the lights
they leave, those across and then those down, are the clues' answers in their order, in both fills (`two_fill_faults`). `hand_answers --grids` reads the blacks off the printed solution, and each clue's two answers by them. `"starred":
{"heading": "Thematic clues: Set 1", "mark": "*", "words": "Asterisks indicate the starting points for the Set 1 answers"}` beside `heading`
(Listener 4059) has each line of that list, which have no number, start at a square of its own that prints that mark (`marked`), so its proof pays for which mark and
not for any square; and where the preamble has its "sets with different methods of entry", the paths of each list are priced apart
(`open_grid.starred_faults`, `laid_faults`). `"overlaps": true` beside `heading` is a page
whose own numbers and counts lay two lines of one list over one square (Listener 3955; 4062, whose squares each hold a number of up to two digits), refused where they do not.
`{"way": "strides"}` is a line that goes on along its row or its column by as many squares at a time as its number, each row and
column a loop (Listener 3800); a page that leaves the way to the solver says `true`, and a complete fill proves it.
Where only some lights of two letters are clued, `spareTwos` is the preamble's words that say so, or true
where the page is silent and only its bars and counts show it (Listener 773; its row has no words): a list may have fewer clues of two letters than the grid has runs, and app and packet say that any such
light may have no clue. Which runs those are is not marked, unsolved or solved: they are the ones no line reads in. With `wraps` as well
(Listener 1334) a light goes on over an edge unless a bar stands there, `r` in the last column of `bars` or `b` in the last row; the app
draws that bar at both ends of the row or column, and an edge with none as thin as any line. A row or column with no bar at all has no
first square and is refused. The clues of such a page may be one running text (`runningClues`, all its lines `noAnswer`) that cites the lights by
numbers the diagram does not print: "23 (4)", "18A (2)", or "68A (=57)" for a light with the answer of 57. The numbers go in reading
order from a corner the solver finds: along its row and on over the edge, then the row beneath, the top row coming after the last. The cites
have to fit one such numbering and no other, no light of three squares or more may go uncited, and as the public file is what a reader's
browser gets, neither the numbers nor that corner is in it. Where the diagram does print the numbers (Listener 1790) they are `marked`, and each cite has to fit the light
that starts there; a light that starts at no number, or goes uncited, is one the preamble says is "not clued". The text is all of the page's (Listener 1334 has no preamble: `.note.txt` has the title and setter alone).
Rows of `listener_open_eye.tsv`: `plain barred spare-twos`, the preamble's words beside it, or `either wraps barred`, with no words where the preamble does
not speak of it. The `.grid` of a page that is `barred` and `wraps` has a line more above it and a column more before it, for the bars on
its top edge (`b`, else `.`) and its left (`r`, else `.`): both ends of every row and column have to agree. `"morse": true` beside `plain` is a page whose diagram is a cross at each corner of its squares and nothing else
(`unruled: "crosses"`), and whose list opens with a clue for each line of crosses, under neither heading and named by a letter
(Listener 1569): the upright lines left to right, the edges too, and then the level ones. Such a line's `solution` is a word that goes in
no square: in Morse, with no gap, it is one dot or dash for each space between two crosses, and a dash is a bar. The bars are not filed,
as they are the solver's to find. In a solved puzzle the runs of three squares or more between them are the numbered answers, in the
order of their lists (`open_grid.morse_faults`). The app draws a word's dots and dashes once it fills its line. The row of
`listener_open_eye.tsv` says `plain morse`; the letters by the crosses are `drawn` words. `{"way": "either"}` is the
same diagram with a list that has neither heading (Listener 3482), each line reading along a row or down a column; where its
clues tell the square an answer starts in by number, `squareLabels` numbers every square in reading order. Where the list is in
titled groups, each numbered from 1 up (Listener 1768), those numbers are the list's own and the diagram prints none.
Where it says "the answers are clued in ... successive pairs" and each clue has definitions "of each word in the pair" (Listener 3575:
`unclued_counts.SUCCESSIVE_PAIRS`), each line has `answers: 2` and no count.
Where the preamble says that every clue is "two clues side by side to two intersecting lights" (Listener 2778: `open_grid.crossed_pairs`,
no key), a line's `solution` is its two answers end to end as the clue has them, cut by the two counts it prints, one annotation does for
both, and one of them reads across and the other down through a square they share.
Where the preamble says "the answers are clued in numerically successive pairs" (Listener 3575: `open_grid.successive_pairs`, an `either` page that prints no
count and no number), a line's `solution` is its two answers, that of the lower number first: some cut leaves two words that each read across or down, every
answer of the list begins later in reading order than the one before, and in a diagram of "180-degree symmetry" the lights are the same turned.
`{"way": "string"}` joins the end of each row to the start of the next, and each column the same way (Listener 3042), but for a
top row and a left column that `bars` cut off along their whole length (3683), whose squares are typed as the grid's, `#` where
they would meet; where the preamble grants `fullSquares`, a square may take two letters that lines read both ways: a line
reads anywhere along either string, and `squareLabels` holds the numbers printed at the string's two ends, which are no
clue's. `{"way": "cyclic"}` (Listener 1774, 1931, 2069): each row and each column is a ring of three words, clued under the letter
that `edgeLabels` has at its edge ("B2", or one line "B" for all three, whose `solution` is the words run together), in the
order of the clues or, where the label says "R", in reverse. `{"way": "dial"}` (Listener 1556): the rows are the discs of a lock on a round
`board` with an `arrow`, and a line's `label` is the turns that set it, a disc each from the outer one ("2L 2R 1L 2L 1R", R clockwise),
on from the line before; a solved line reads inwards under the arrow, past the squares left empty. `{"way": "edge", "order": "any"}`
is a page whose clues each name a row or a column, with one line or several to each: a line's `label`, under a heading of Across, Rows, Down
or Columns where a name could be either, is the one `edgeLabels` has at its end (Listener 4252), or what its first square prints
(`squareLabels`, whence it runs to the next bar: Listeners 2604, 4177; a first square that names both its row and
its column has the two with a space between, "1 A", 3586), or, on a page that prints neither, its count (Listener 3852).
A row or column the preamble calls unclued ("except column 20, which is unclued") needs no clue. Where the preamble tells of unclued
lines and does not name them ("The unclued columns", "the unclued across entry", Listener 3832), `"unclued": {"across": ["6"], "down": ["b", "d", "n"]}`
does: exactly the lines with no clue, and as many as the preamble says, one, several or its number (`open_grid.unclued_faults`). Two clues of one name are two lines of the same `label`; a clue to several answers is one line, whose `solution` is their letters as
the grid has them. `order` is always there: `printed` where the answers stand in the order of their clues, `any` where the page does
not say, `first` where only the first clue is of the row it names and each other one of a row the solver finds. `"wraps": true` is
lines that go on over the edge, `"runsOn": true` a page whose clues stand under the row or column their answers begin in, one that does
not fit going on at the start of the next (Listener 4175; with `wraps`, from the last to the first too), `"plain": "across"` a page
whose across list names no row, each answer reading along any of them, beside a down list that names its columns (Listener 3738),
`"whole": true` one whose names, printed in the first squares, are of whole rows or columns, past any printed bar, and `"across": [0, 0, 9, 9]`, `"down": [10, 0, 9, 9]` the part of the grid (first column and row, columns,
rows) each list is read in, for a page of two diagrams (Listener 3045), filed as one grid with black squares between them. In a
solved puzzle the answers of one name read in their line and share no square (`open_grid.edge_faults`), and where the preamble says each of its
clues yields a line of entries (Listener 3160) a line's answer is its whole row or column (`open_grid.whole_lines`); the app lights the whole line.
`"barsCounted": true` is a page where the solver adds bars to those printed (`barsToAdd` beside `bars`) and each label says how many its row or
column has in all, and whether it is entered in reverse, "b [6] (rev)"; the counts of a line's parts fill it, and so does its `solution` (Listener 3372).
`"crosses": true` beside it is a first list that names no line, a clue for each two diagonal strokes `drawn` across each other, whose `solution` is the word along
the longer and then the one along the shorter (`open_grid.cross_faults`). Their words in `listener_open_eye.tsv` are `bars-counted` and `crosses`.
`"rowClash": {"words": ..., "reads": ...}` is a page each of whose rows has one square where its across and its down answers put
different letters, both written there (Listener 4019), beside a `fullSquares` grant: `words` is the preamble's for it and `reads` what those
letters say along the rows. A solved one has one such square a row, the same turned half round, and every row and column is its answers
end to end, one letter of each clash read across and the other down (`open_grid.row_clash_faults`).
`"clashes": {"words": ...}` is a page whose preamble counts such squares after the blank ones (Listener 4252), whose `fullSquares` grant
counts both kinds together. A solved one has so many, and in each an across answer reads the one letter and a down answer the other
(`open_grid.clash_faults`).
`"fault": {"words": ..., "column": 7, "pairs": ["L", "TV", ...], "spells": ...}` is an `either` page whose clues are of another grid, a
row deeper, which breaks along one column (from 0), the part left of it going up a row (Listener 4122). `words` is the preamble's for it,
`pairs` the letters of that column in each row before the break and `spells` the phrase whose last word is their first letters and one
letter more. It is written with the solution. The sums of the new pairs are the column's letters, and in the grid before the break every
answer reads in one place, in the order of the clues, with no letter left over and the same turned half round (`open_grid.fault_faults`).
`{"way": "sum"}` (Listener 1371) is a pack of cards, a suit a row (`edgeLabels` `left` names them) and a card a square, "10" too: a
line's `label` cites squares, "2S-D" (column 2, rows S to D) or "S1-5", whose cards add up to the letters of its word (A=1, Z=26). With `runningClues` (Listener 1948) the text itself names
the squares, no line has a `label`, and a solved page has the word of each name as `"words": {"2S-D": "HELD"}` beside `way`, which a fill gives as `"2S-D-word": "HELD"`. A page with no number that has some answer run otherwise, or enters answers by a rule the solver finds (Listener
3633), is `"openGrid": true` with `squareLabels` all empty (tag `blank-grid` too; one that prints numbers is `winding`); lines with no
`label` may stand beside its numbered ones (the eight three-letter words of Listener 3398), and a list may keep numbers the diagram
does not print (the Athwart clues of 3902, or a whole list beside a diagram with none, Listeners 3515 and 4162: each reader types it as `.loose` lines, `- [1] clue (5)`); a line's `path` then starts where the solve says, and that choice counts
against the proof. Where the preamble counts squares with "a conflict between lights" (Listener 3534: 13, each the name of a Greek letter), a
`fullSquares` grant with that `count`, each such square holds just the different letters its lines put there, two at least, and a line reads
through it by its own one; the choice of the squares counts against the proof, and only lines with the same letter there agree
(`open_grid.conflicts`). Where that page lists its clues "in what would be the
numerical order of lights" (Listener 3298), each line has to start no earlier along the rows than the one above it, and the starts count
as one choice of squares in order (`open_grid.in_turn`). One answer may be marked whole in one square ("the treasure at 55. All of the treasure should
be marked with one X", 3298): a person files a `markedSquare` grant of those words, and the line's `path` is that square alone. It has to be the
number the words give, counted over the squares where the lines start, and the letter the crossing answers put there is its first
(`open_grid.marked_faults`); the sign itself is not filed. A line's `solution` is always the letters as they go in the
grid, so an answer the page has reversed, cut or coded is given that way. Where the preamble alters answers before entry (Listener
3341 bars the letters of THAT: WHIRLIGIG goes in as WIRLIGIG), the line keeps the answer its clue leads to in an `alteration`, as an entry
does, and the printed count is that answer's: a line of another length than its count must have one, of just that many letters
(`puzzle_integrity.line_miscount`). Where the page's row in `listener_counts_altered.tsv` says how many answers it changes, no more lines
have an `alteration`, and where a `noDefinition` grant has a `count`, a fill gives every other line's definition (Listener 4278: eight clues of
wordplay only, whose French answers are translated before entry). A fill gives `from`, and `via` for two steps; the box in the list takes either word. A line
of any other puzzle has none, as its light has it. Where the preamble keeps only some letters ("every letter other than AEIOU must be
deleted", Listener 3587: WRATH goes in as A), each line has to enter just those of its answer, and as so few letters read almost
anywhere, the lines of a `plain` or `either` page with no printed bar have to cut every row and every column into whole entries, each
line used once, by bars of half-turn symmetry where the preamble says the solver's bars have it (`tools/kept_letters.py`). The rule may
name the letters that go ("without the letters N, E, S and W", Listener 2817, in a report `beside` the preamble): an answer that has no
other letter enters nothing and is given whole, and where it says some squares are part of one entry only, those may stand alone between
bars one way. It needs its row in
`listener_counts_altered.tsv`, and its bars are not filed. It may also name the vowels as what goes ("From the word clued the vowels
are deleted", or with the list, Y among them: Listeners 2117, 1533). Where the preamble has squares left
empty (a `fullSquares` grant, Listener 3500), a fill gives a row with nothing between two strokes for each (`"AB//CD"`; a row
all empty is its strokes alone, `"///"` over four, and a row of one square `"/"` or `""`, `full_squares.left_bare`, Listener 3674) and a
line reads past them; the grant's `count`, where the page says how many ("includes 22 blank squares", 3595), has to be met. Code reads the plain
wordings itself, whatever the reader says (`preamble_grants.empty_squares`: "some spaces are left blank", "three cells will remain empty"), and a page
that has some "on each disc" (1556) has one in every row. The page may
leave the number to the message its clues spell (3624: GRID HAS SEVEN BLANKS): a person files the message in `messages`, `kind` "clue", and a
grant that quotes it. Its letters must be first letters of the clue lines, in order, and where the preamble says it is read off the clues left
normal, a solved puzzle's lines with no `alteration` have to begin with just those (`hidden_messages.quoted_line_problems`); one of `kind` "extra" with a `direction`
has a letter for every clue of that list (3813, a 15-puzzle whose tiles slide: MOVE THE D AND SLIDE THE TILES). `{"way": "value"}` is a page that enters each line's answers as one letter in the square of its number
(Listener 3473: the values of the longer answer's halves multiplied and divided by the shorter's, `open_grid.value_letter`):
the line's `solution` is the answer of eight letters and then the one of four, which the box in the list says, and a solved
line works out to its square's letter. Bars that are the solver's to find are not filed. The page shows no
list of the rows. `tools/file_typed_pages.py` takes this route only for a page of `tools/data/listener_open_eye.tsv`, whose row quotes
the preamble's words for it, or, with no row, for one whose preamble and headings say its across clues go by row (`row_way`: Listeners 2780 and 3466). The row's `way` is the word above, and for `edge` the order, `wraps` and the parts after it: `edge first wraps`, `edge printed runs-on`, `edge any plain=across whole`,
`edge any across=0,0,9,9 down=10,0,9,9`, `edge any unclued-across=6 unclued-down=b,d,n`, or for `cardinal`, `straight` and `heading` what stands beside it: `straight stops`,
`cardinal stops unprinted`, `heading unprinted`, `plain wraps` (`open_grid.typed_way`). Such a page is typed by two readers as `listener-<n>.<reader>.json` and
`.grid`, a `.numbers` for what squares print ("4 0 7": the number or letter, its row and column from 0), and a `.loose` where its
list has headings of its own; for `plain`, `either`, `sum` and `own-names` the `.numbers` become `marked` text. There a square may
print signs that name no clue ("†", "162½", "31-24"), and more than one thing, a line each (`typed_forms.signs_of`).

`"uncluedChoices": true` beside `heading` is a page whose unclued entries read two ways through squares of two letters
(Listener 3841: a country with one choice of letter, its capital with the other): `uncluedPaths` lists both readings of
each path, the preamble counts them and says what each choice gives, and the two take a square's letters between them
(`open_grid.choice_faults`). `"aslant": 3` beside `heading` is how many of its numbered lines run diagonally, each stating
its `path` from its number (`open_grid.aslant_run`). A line whose answer goes in as another word there (3841's coded
entries) takes `alteration` with the one step `replacement`, the preamble granting `replacedWord`; `hand_answers.py` files
it as `<id> 16offgrid ANSWER>ENTRY`. `"pairs": true` beside `heading` is a page that prints two clues at some numbers, whose two
answers make one entry (Listener 4317: "Six pairs of answers must have certain letters removed to form the word for entry").
Both lines have the number as `label`, each keeps its own answer as `solution`, and the first has the word in the grid as
`entered`: the two answers end to end, less every one of some letters, the same letters for every pair (`open_grid.pair_faults`).
`"moved": true` is that page's "Six down answers must be relocated": each of the six states its `path`, straight down from a
square that is not its number's (`open_grid.moved_run`), and no other line has one. The preamble counts both. The words for the
row of `listener_open_eye.tsv` are `heading pairs moved`.

A page that prints no number may name a line's first square, and its last, by the names along its edges ("B7", "B7-F9",
Listeners 3693, 3700): the line's `label` is that name, `edgeLabels` has the edges' names, and `starts` and `ends` are the
squares, `{"x": 1, "y": 3}`, which the app lights when the clue is chosen (`open_grid.named_faults`). A solved line begins and
ends there, on the ways of `open_grid.NAMED`. Two lines may start at one square. Typed with `"labels": {"unnumbered-1":
"B7-F9"}` in each reader's `listener-<n>.<reader>.json`, or as `- [B7-F9] the clue (4)` in its `.loose`; a `.grid` of dots; two
`edgeLabels` rows of `tools/data/listener_shape_eye.tsv`; and a row of `listener_open_eye.tsv`. The filer works the squares out.

`{"way": "knights"}` (Listener 4140): the page marks one square with dashes (`drawn`). Each line runs across or down from its number,
as its list says and past no bar, as far as its first square in there, and goes on by knight's moves; one that never comes there ends
at a bar or the edge. Each solved line states its `path`, and only the knight's moves count as the fill's choice, which the crossings
must outweigh.

`{"way": "feet", "elided": "CATO"}` (Listener 3320): the clues are the parts of numbered hexameters, "1 (a)", "(b)", "2 (a)". Each line's
answers, run together, are cut in six feet, a letter a syllable: dactyls of three letters fill the rows in order, four to a row of
twelve, and spondees of two fill the columns, each column from the top. So every square is in one of each. The fifth foot is a dactyl, the
sixth a spondee, and a word ends after the first letter of the third or fourth. `elided` is the word the preamble names whose letters the
lines lose. The counts have to come to twice the squares and those letters, and a solved page has to scan so throughout, each printed number
(`marked`) where its line's first dactyl or spondee begins (`tools/hexameters.py`).

`{"way": "games"}` (Listener 2906; `tools/tennis_points.py`): each clue is a game and each letter of its answer a point, won by A or by B. A's
points, in the order of the clues, fill the squares row by row, and B's fill the same squares column by column. The clues are numbered from 1,
their counts come to twice the squares, and in a solved page each answer is cut, letter by letter, between the next squares of the two.

`{"way": "coordinates"}` (Listener 2086): the clues whose numbers the diagram prints are its edges, and the preamble says that letter
positions can be ascertained from them for the columns and rows. An edge's answer that reads down gives a letter to each row, one that
reads across a letter to each column, and a square has those of the edges nearest to it. Every other clue's `label` is two such
letters, and its answer starts at a square they name, in either order, and reads right or down. The preamble also names squares by these letters,
row first: groups that each spell a word of one text or its title, and words that start at one square each. A solved page records them as
`words` beside `way`, `{"1": "THIMBLES", ... "SL": "WALRUS"}`, the groups by their place in the preamble, which a fill gives as `"1-word": "THIMBLES"`
and `"SL-word": "WALRUS"`. They have to be of one of the texts in `label_squares.TEXTS`. Each line costs the layings its label leaves, no
fewer, and a group's letter counts as a crossing only where a line runs through every square its pair could name; the
lines have to be proved without the groups and again with them (`label_squares.laid_lines`).

`{"way": "joined"}` (Listener 832): the page prints no bar (`barsToAdd`) and only a few of the numbers (`marked`), and a clue's `label` is, as
printed, the lights its answer is cut into: "33-38A-24A", or "37U-33A-34A" for one that starts backwards. B is an across light reversed
and U a down one, as the preamble has to say, and a first number with no letter is of the list it is in. The count has a part for each light. A solved page has
the solver's bars as `solvedBars` beside `way`, in the form of `bars`; the lights between them, numbered as usual, have the printed numbers, are each
named by a clue, and hold the parts of every answer (`barred_lights.joined_faults`).

`{"way": "spans"}` (Sunday Times Mephisto 1896): the page prints a blank diagram, with no bar and no number, and "The bars for this
week's Mephisto ... are to be inserted by solvers" (`barred_lights.BARS_TO_INSERT`, without which no page is one; `barsToAdd`, a row of
the shapes list). A clue's `label` names the light or lights its answer is entered in, in order, each of the list the clue is in unless
it says otherwise: "1 and 3", "24 and 47 down". One count covers them all, and where the page prints none (1896's 49 down) the line has
`"noCount": true` and no `enumeration`, as `tools/data/uncounted_clues.json` records. A light may be one square long only where a label
of more than one light names it. Each entry is a whole row of the diagram. A solved page has the solver's bars as `solvedBars` beside
`way`, in the form of `bars`, which a fill gives as `"solvedBars"`; it is refused where a run of two squares or more between them is no
light a label names, a named light is not there, a square is in no named light, or a label's lights, numbered in reading order, do not
hold its count and its answer (`barred_lights.spans_faults`). The grant is the page's row of the open list, which quotes the preamble:
the preamble says only that the bars are the solver's, and nothing of the split answers, so a person has to have seen the page.

`{"way": "bends"}` (Listener 1430): "every light changes direction once and only once", "Numbers in the diagram indicate where lights start and
finish", and "The last letter of each light is the initial letter of the next one"; the preamble has to say all three, and at which number the first clue
begins. The list is in no order, so a line's `label` says nothing of its start, and each solved line states its `path`: two straight runs, from a
number to a number. The lines make one chain from the first, every number is an end of one and every letter on one; the proof pays for the chain's
order and for each line's choice of bent ways from where the one before ends (`open_grid.bend_faults`).
`{"way": "maze"}` (Listener 2717): the bars are a maze's walls, and "All lights are entered sideways and down through the maze, never up. All lights,
except the way out, finish at a dead-end"; the preamble has to say both. Each solved line states its `path`: from its number's square, left, right
or down, through no bar and over no square twice, to a square with nowhere new to go on to; one line, the way out, may stop short of that, at the
bottom right square. The bars leave so few such walks that the proof pays only for which of them a line took (`open_grid.maze_faults`). Where the
paper misprints a line's count, its row of `tools/data/printed_count_wrong.json` is `<id>/<k>-offgrid`.
`{"way": "boustrophedon"}` (Listener 4021): "Clues to the maze are given in order, starting at 1 down, and entries continue in boustrophedon
style, later switching to across", which the preamble has to say. Each solved line's `path` is a stretch of one track (down and up the columns from
the left, then along the rows from where they end, first leftwards) that begins after the line before it ends. The proof pays only for the squares
skipped between lines (`open_grid.boustrophedon_faults`).
`{"way": "superimposed"}` (Listener 1857, 2148): two puzzles "superimposed on the other so that every square in the diagram contains a
letter", where "the first of each pair of clues leads to the light which begins in the first square of the line or column" and "diagonal clues,
indicated by the co-ordinates of the squares in which they (respectively) start and finish". `edgeLabels` letter the rows (left) and columns (top).
Each solved line states its `path`: the two lines of a letter go forward and share its squares between them; a label "ej-an" runs from row e,
column j to row a, column n. The proof pays only for how each pair shares (`open_grid.superimposed_faults`).
`{"way": "elbow"}` (Listener 2213): "Each answer is split between two lights, a horizontal (numbered) and a vertical. Half the answers
begin horizontally, left to right, and end vertically downwards; the rest begin vertically upwards and end horizontally, right to left", which
the preamble has to say, on a barred diagram. Each solved line states its `path`; each down light serves one line and half go each way
(`open_grid.elbow_faults`).
`{"way": "snakes"}` (Listener 2313): the preamble speaks of snake-words and ladder-words. Each list (begun by a heading) goes
along a snakes-and-ladders board from square 1, bottom left, rows alternately right and left, each line on the squares after
the one before. A line clued "Ladder-word" starts on the last square of the one before and goes straight up; a "Snake-word"
starts there and goes a row down at each step, one column to either side. Each line states its `path`.

`{"way": "golf"}` (Listener 4211): the greens are circles and the tees of 1 and 10 are numbered (`marked`). A line with a
number is a hole, from beside the green before, straight or with one right-angle turn to a green, no two sharing a square;
a line with a letter goes straight down that column. The preamble's count of squares on no hole must hold. Each line
states its `path`.

`{"way": "chain"}` (Listener 1403): the preamble has a chain begin at one numbered square, proceed clockwise and culminate
at another, which is one spiral over the grid. The lines with a number are the chain's lights, in an order the page does not
give, and fill it one after another. A line named by two squares (`3-2`) runs straight from the first to the second. The
numbers are `marked`, and each line states its `path`.

`{"way": "chequers"}` (Listeners 1101 and 1133): a line named by pairs of printed numbers (`2-8, 11-10`) runs straight from the first of
each pair to the second, and the figures after its clue are its squares and the sum of its letters (A = 1). The lines A, B, C ... have
their sum alone; they go along the clockwise spiral from A, each in alternate squares from the first blank one, reversed where the label
has `(R)`. The numbers are `marked`, and each line states its `path` (`open_grid.chequers_faults`).

`{"way": "aslant"}` (Listener 1222): each line is named by the two printed numbers its light starts and ends at (`29-27`), and the light
runs aslant between them, straight or with one change of direction. A line may name several (`19-12, 3-42`), its answer filling them one
after another; `28-41 and 28-41` goes over the same light twice. The numbers are `marked`, and each line states its `path`
(`open_grid.aslant_faults`).

`{"way": "courses"}` (Listener 2960): the preamble has two golf courses, a clue being two clues run together, one to each, and each
hole beginning beside the end of the one before. The barred diagram prints each line's number in two squares (`marked`), and a solved
line's `path` is two whole lights, one from each (`open_grid.courses_faults`).

`{"way": "interlock"}` (Listener 2834): the lights form a chain, alternately across and down, each interlocking with the next and the
last with the first, and each clue is two, for an across light and the down one that crosses it. The barred diagram prints no number, and
has as many lights each way as there are clues. A solved line's `path` is its two whole lights (`open_grid.interlock_faults`).

`{"way": "pipes"}` (Listener 3009): three pipes run from inlets in the top edge to outlets in the bottom one, twice through every
square, and each letter of the alphabet stands for one of three ways they run there. The clues are in three lists, a pipe's each. Each
solved line states its `path`, and the proof pays only for which way each letter stands for (`open_grid.pipes_faults`).

`{"way": "turns"}` (Listener 2836): each list is headed by a point of the compass, which its answers set off towards, and an N, E, S or
W in an answer, or an NE, NW, SE or SW, which takes one square, turns the letters after it. Each solved line states its `path`, the
square of such a pair twice, and the squares that hold pairs are `fullSquares` (`open_grid.turns_faults`).

`{"handed": true}` (Listener 3633), with no `way`: the preamble leaves the rule of entry to the solver, so the key is written only with
the printed solution. An answer sets off across or down, and turns left after each L and right after each R. The lines are those set
off across along the rows, then those set off down. Each solved line states its `path`, and together they cover every square. The
side past each end is crossed by no line, and where the preamble says the bars are symmetrical, the uncrossed sides are
(`tools/handed_turns.py`; the filer lays the lines out on the bars printed on the solution, `handed_turns.lay`).

`{"way": "either", "arrowed": "BEING A STAR HAS MADE ..."}` (Listener 3647): the clues are in sets, one for each row and column, and a
set's answers begin at its arrows (`drawn` lines with `arrow`), in clue order. Each answer loses one letter wherever it stands, so a
solved line's `solution` is the letters that go in and its `alteration.from` the answer, which the clue counts. The key is the whole
quotation, in capitals, and is written only with the printed solution: the squares under the page's dashed outline begin it and the
letters lost, in clue order, end it. A star square is a full square holding `STAR`, which an answer takes whole, or two share as
`ST` and `AR`; the star that the page prints itself (`marked`) is listed as `empty` (`tools/arrowed_starts.py`).

`{"way": "series"}` (Listener 3062): the preamble gives two starting pairs of series that add the previous two digits, and
overlapping pairs of their digits name squares, read (x, y) and (y, x). The lines, in clue order, use up one of the four chains
after another. The squares on no chain are as many as the preamble says. Each line states its `path`.

`{"way": "bricks"}` (Listener 3417): the preamble has bricks of four squares fall in clue order, each named by the letter
its answer loses, and row clues in order from the bottom. Each brick's line states its `path`, left to right and top to
bottom, and keeps its word as `alteration.from`. The brick rests on the floor or on an earlier one, and the bricks fill the grid.

`{"way": "bishops"}` (Listener 873): two bishops answer each clue, one going diagonally down on squares of his own colour and
the other up, from the two squares that print its number, to the side the list's heading names, as far as a pawn (no square of
the entries) or the edge. Each line has `answers: 2` and one of `alsoAnswers`, its `solution` the two end to end, the one going
down first. The page places every move, so no line states a `path`.

`{"way": "isosceles"}` (Listener 1777): "Each clue contains definitions of three words which are to represent the base and two sides
of an isosceles triangle", which stands "on its base or inverted", with the clue's number at the apex. The diagram prints a few of
the numbers, and the page does not say where the other triangles go or which way up any stands, so nothing unsolved states it. Each
line has `answers: 3`, and its `solution` is the base and then the left and the right side, each side read from the apex. Solved, every line
reads round such a triangle and the triangles use every square (`open_grid.isosceles_faults`).

`{"way": "chessmen"}` (Listeners 2015, 2039): the preamble stands a back row of chessmen on the top row of an elongated board, and
each word is a move, starting on the last letter of the one before, to a square of its kind in the bottom row. The lines for the
top and bottom rows come first, and the rest stand under the headings KR, KKt, KB, K, Q, QB, QKt and QR. Each line states
its `path`, which lies as its piece moves, and the lines fill the grid. The `marked` numbers of the King's journey are a walk of
his from the top row to the bottom one, and his `path` follows them.

`{"way": "tours"}` (Listeners 2407, 2428, 2512, 2579, 2868; `knight_tours`): two knights each make a closed tour of the grid, and the answers of one
list, one after another, are the letters of one tour. The numbers are `marked`, each knight's his own ("1" and "1̲", "1-" and "-1", "1·" and "·1"),
and each line states its `path` from its number. Each tour has to visit every square once, go back to its start by one more move, be
the same turned half round, and make the moves the page has `drawn`. Where the preamble says the diagram is an opened-out cube its
sides fold, and the turn is the cube's, about the middles of each two opposite sides. A figure that is no clue's is the date the
preamble says the knights miss, and its square stays empty. A page that says nothing of a half-turn is not held to one (2579), and where
the two tours are said to be identical one has to be the other turned or turned over. The fill pays for the ways the knights could have gone between the numbers. Moves the page draws are
the knights' own, unless the preamble says they belong to a third closed tour and of how many squares (2868's quotation): then one such tour has to make them all.
For a printed solution `hand_answers.py --lines` takes the answers and works the `path`s out (`knight_tours.lay`), and refuses answers that go round in no way or several.

A queen and her dog in a garden (Listener 2488; `garden_walk`) need no `way`: `{"ownNames": true}`, and the preamble's words about the dog who
examines each of its trees switch the form on. The trees are the one mark printed more than once, each in the middle of its own nine squares. They hold
no letter (`fullSquares`, `empty`, written when the solution is filed; a typed solution has `#` there). The lines stand under the headings Queen ("1:") and
Dog (":1"), and each solved line states its `path`. A list's answers, one after another, are the letters of one closed walk from 1:1 over every square
but the trees: the queen's by steps across or down, the same in a mirror; the dog's by knight's moves, all eight squares round one tree before the next,
the same turned half round, with each answer from its printed number. `hand_answers.py --lines` works the `path`s out (`garden_walk.lay`), and refuses
answers that go round in no way or several.

`{"way": "chessboard"}` (Listeners 1533, 2117, 2140; `chess_lights`): one line for each of the 32 men, under headings that name White
and Black and labels that name the man ("QKtP", "Q.R.P"). Each line states its `path` of four squares, from the man's own square (White
at the bottom) by three of its moves on an otherwise empty board, and each square is used by two lines. The fill pays for the legal
moves each man had, and the words have to fill the board in one way only. The line the preamble enters in reverse is held to that,
and where it says the letters go in the order a later word of the clue first has them, they do, from the answer in `alteration`.

`{"way": "doublemoves"}` (Listener 687; `chess_lights.double_lines`): the board is set without pawns and each of the 16 pieces makes two
lights, each a double move from its own square, under headings that name White and Black. A line's label is the piece and the square
reached, counted from that side (`5. QB to QB3. (via Kt2)`), and its light is every square started on, passed over or landed on, as many as
the clue's count and none of them on the side's first rank after the first. Each line states its `path` (`open_grid.doublemoves_faults`).

`{"way": "rounds"}` (Listener 3086): each row and column of the diagram is three holes of golf in order, and each hole is
clued four times, once a round. Each line states its `path`. Each row or column holds three lines end to end, for holes 1
to 3, 4 to 6 and so on, and each three takes four of the rows and columns.

`{"way": "walk"}` (Listener 2614): a path from each corner, one alone of them to the X of the central square, across or down from square to touching square, retracing where it
likes. The preamble has to say that, that it stands still twice, and that each square but the central one is covered exactly twice. Every number is
printed, and each solved line states its `path`; code joins the lines of each path into one walk, counts the two stand-stills and the visits, and has
the letters that agree at second visits pay for every walk from one number to the next (`open_grid.walk_faults`).
`{"apart": "Grid B"}` (Listener 4230): "Only Grid A is shown", and "Grid B must be constructed from its clues (normal and in the usual order)"; the preamble
has to say both. The lines of the lists headed "Grid B Across" and "Grid B Down" are `notEntered`, and no others are. Solved, those answers have to build
one square grid and no second, each list in the order of its lights, every square in one (`open_grid.built_grids`). How the two grids are joined in
the final solution is no part of the file.

`{"way": "batches"}` (Listener 1219): a magic square whose clues come in batches, one to a row ("Row A"). Each clue leads to a number of its row that the page
does not print, and only the sums say which square it goes in. The preamble says all of it, so `tools/batched_rows.py` gives the puzzle the way, `numeric` and
`squaresHold` as it is written, and holds its answers to the sums, the printed numbers and the batches.

A magic square of whole numbers and halves (Listener 2023) is an `ownNames` page whose preamble says "magic square" and gives "a biliteral indication to each square", with a
letter over each column and beside each row (`edgeLabels`): DL is column D, row L. Where it also prints a half in a square, `tools/square_sums.py` gives it `numeric` and
`squaresHold` `"halves"`. Its clue lines end in a sum on those names, "—— AL − BJ", or relate them, "AJ + DP = FL + FM". Once it is solved each sum is worked out on the squares
on every check: a line whose sum is one number has it as its `solution`, `notEntered`, which here needs no words of the preamble, and `solutions.workedOut` says `sum`; an equation,
which has to be true, and a line that gives several numbers are `noAnswer`. Rows, columns and the two diagonals have to add up alike, and the printed numbers stand where they are.

`{"way": "rows"}` (Listener 1604): each answer fills a whole row of a square with no black, in an order the list does not give. The preamble has to say that
one of the names reads down a column of each of three groups, and that each clue has "an anagram of the full name beginning at the beginning of a word or
ending at the end of one". Each solved line states its `path`, a row; its letters are held to its clue; and its order has to be the only one that reads an
answer down a column of each group (`open_grid.row_faults`).

`{"way": "cuboid"}` (Listener 4176): the layers of a cuboid, drawn side by side with `Layer 1 (front)` to `Layer 4 (back)` as `drawn` words over them, the numbers `marked` and
`squareLabels` empty. The preamble says how each line lies, so its numbers fix its squares, and each line lists them as `cells`, before the solve too: a line under Width goes from its
number straight across its layer; one named by two numbers, with `(5+4)` or `(4+5)` after its clue, goes up or down its layer from the number of the part of five, and through the layers from
that of the part of four, front to back or back to front. `cuboid.lines` is the one place that works them out. The site lights a line's `cells` across the layers and types along them, and the check
refuses any others, and a `path`. Solved, a Width line's `alteration.from` is its whole answer, entered without one letter wherever it occurs; the letters left out, in clue
order, are as many words as the preamble says; and the words round the edges are the one `uncluedPaths`, which goes from square to touching square along the edges of the cuboid, reads in
no other way there, and passes through every square that is in no line (`tools/cuboid.py`).
`{"way": "cube"}` (Listeners 2165 and 2316): the net of a cube, its numbers `marked` and `squareLabels` empty. A numbered line is a diagonal across a face from its
number, or to it under a label such as `16R`; the lettered line after them has its letters, in any order, in the face's other squares. Each
solved line states its `path`. Letters along borders that meet when the cube folds have to be the same, and a lettered line's order has to make more
listed words of the face's unclued lights than any other, or as many in the one face that
has the name the preamble excepts (`open_grid.cube_faults`). Where the preamble completes the faces with letters "heartlessly or heartily
provided by the eight-letter solutions" (Listener 2316), a lettered line's `alteration.from` has eight letters and the line is the middle four or the rest.
`{"way": "folds"}` (Listener 3124): the net of a cube whose lights run straight or aslant over its edges (`open_grid.fold_run`), as on the next face laid
flat beside, and at a corner of the cube straight on in the net as printed, where a face touches corner to corner. Each clue of the lists Horizontal, Vertical and Diagonal names its first square by `edgeLabels` (`starts`), and the solver finds the
direction. The "(2,7)" after a clue counts colours, so it stays in the clue's words and is no `enumeration`; the preamble gives the number of lights
of each length. The six clues of the colours stand last, with no label. Each solved light states its `path` (`open_grid.fold_faults`).
`{"way": "kings"}` (Listener 3279): each clue names its squares by `edgeLabels`. One under Across or Down names the square where its light starts
(`starts`), and the light is the run from there to the next of the printed `bars`. Any other names the two ends of a path (`starts`, `ends`), which goes by
a king's moves, over bars too. The printed runs with no clue are read by the paths alone. Each solved line states its `path` (`open_grid.king_faults`).
`{"way": "spiral"}` (Listener 3902): the clues are in two lists, `Along` with no numbers and `Athwart` with them, and the preamble says
that the Along entries fill the whole grid. Those, end to end in the order of their clues, are one spiral over all its squares, which
code checks. An Athwart answer goes straight in from the edge across the coils, one of two numbers ("1, 9") twice, and the numbers go
round the edge as the spiral does (`open_grid.strips_athwart`). Each solved line states its `path`; the fill's choice is the spiral,
which strips have a number, and where an answer of two is cut. An Along answer that nothing crosses is one the preamble says is unclued
(a `noDefinition` grant).

Four more ways. `{"way": "mines"}` (Listener 3700): each line goes straight on by king's moves and turns only before a square
the solve leaves empty, a mine; it ends at the grid's edge or before a mine; every other square is used twice or more, and
each mine is met twice or more. Each solved line states its `path`. `{"way": "compass"}` (4217): the points of the compass
in an answer (N, NE, E ... NW) are not entered, each being the way to the letters after it, straight on until the next; from
its number an answer that gives no point yet goes any way; the clue counts the whole answer (under `points` it counts the squares).
Each states its `path`, the squares of the letters that are entered. `{"way": "pieces"}` (4297): a line with a number reads along
its row from there, and every other line goes into the shapes the page prints (`figures` of kind `piece`, typed in
`listener-<n>.<reader>.figures`, the clues in `.loose` under their titles), turned but not turned over, a word of twice the letters into two that share a side. They
fall in the order of the clues and fill the grid (`open_grid.piece_faults`); each of these lines states its `path`.
`{"way": "armorial"}` (3415, a shield): a line goes right, down, down aslant either way, or as a chevron, up aslant to the right as far as
some square and from there down aslant, never past an edge; under a `fullSquares` grant a square may hold several of its letters, as a
row's strokes say. `{"way": "jigsaw"}` (3438): the page prints jigsaw pieces beside its grid (`figures` of kind `piece`, drawn as they
lie; `"faceDown": true` where each is to be turned over), as many squares as the grid. `edgeLabels` at the left names the rows, and the two
lines with a row's name fill it, either first. Each line with no `label` is the letters of one piece, turned any way, and its `path` gives
their squares in the order of the letters. One of these may have no `path`: its piece is the wrong one, and fits what the others leave
(`open_grid.jigsaw_faults`).
`{"way": "pentominoes"}` (3685): the page prints a piece of five squares (`figures` of kind `piece`) for each clue, `name` the clue's
`label`. An answer's five digits stand in its piece in any order, so its line's `path` gives their squares in the order of the digits.
Pieces are turned, never turned over, and fill the grid once; one whose number the grid prints lies where its `bars` shut it in. What
the preamble says of the filled grid proves it: the same in both mirrors, and so many different digits (`open_grid.pentomino_faults`).
Where it says that each letter of the clues is a digit to the power of five, some such powers must make every sum come to its answer.
A printed solution's outlines (`hand_answers.py --bars` with `--lines`) are the solver's work, so they need not be the puzzle's `bars`: they stand
where they hold all of those and cut the grid into just the printed pieces, and each answer goes into the one outline that is its piece and has
its digits (`open_grid.outlines`, `lay_pentominoes`). `"unread": ["row 2 column 4 below", ...]` beside the file's `bars` names the sides a blot
covers, and they are settled only where one reading of them alone passes.
`{"way": "arms"}` (3529): a board of hexagons (`tiles`), some grey (`marked`, shaded). A clue, labelled by a letter, is the side of a triangle
opposite a grey cell, which takes the letter; its answer is the other two sides, each outwards from there in a straight line of white
cells to the next grey cell or the edge, the second clockwise of the first, by 60 degrees from a grey cell on the edge and 120 elsewhere.
Its `path` is the squares of the digits. The triangle, the crossings and the preamble's turn of 120 degrees prove the fill
(`open_grid.arms_faults`), but for turning it. It is `numeric` with `highFigures` "A-Z".
On a board of squares (no `board`, Listener 4256) the clue is a box a x b x c with longest diagonal d: "(4,2,2), ABTE (15461)", the digits of a, b and c
and then d in base 24 (A to W for 1 to 23, Z for 0) and in base 10, all kept in the clue's text. Each grey cell (`marked`, shaded) has its clue's letter as
`printed`, and the answer is a and then b in those letters, b a quarter turn clockwise of a (`open_grid.box_arms_faults`). It is not `numeric`.
`{"way": "masonry"}` (3733): a brick wall (`tiles`) with a letter to a brick. Lines under Across and Down are labelled by the letter of their row or column, in
the order they go in it. A row's answer is a run of its bricks; a column's goes down a brick a row, through either of the two bricks that have a
half in it, past no printed bar (`board.bars`). The crossings, and the preamble's symmetry away from the hole, prove where each stands (`open_grid.masonry_faults`).
`{"way": "own"}` is a page with two kinds of line, each under its heading: a line's own `way` is `up`, straight up or up at 45
degrees, or `down`, from square to touching square but never upwards, none twice. Its row of `listener_open_eye.tsv` has for the way
`up=FIRST HEADING; down=SECOND HEADING`, and the clues are typed in `.loose` under those headings. Where the list does not say which
of the two a line is (Listener 1205, snakes and ladders) the row says `own`, no line has a `way`, and a solved one is held to either.
`{"way": "centred"}` (3368, "to be inserted in some configuration in the 3 x 3 matrix centred on the letter"): the answer of a line
named by a letter is the nine letters of the 3 x 3 block centred on the square that prints it, in any order. A numbered line goes from its number, from
square to touching square, none twice and never over a lettered square, to a square touching the next number, or on to that number where no
line has it. A line labelled with two of the diagram's lights ("1A/40D", Listener 3177: "split into two halves ... Either half may come
first") has half its answer in each; every light between the bars is then half of one answer (`barred_lights.halves_faults`).
A fill needs no `path`: a block's letters are held to its squares as a set, and a numbered line to some way there
(`open_grid.centred_faults`). The order of each block's letters and the ways a numbered line could have gone are the choices that the shared
letters must outweigh, as above. An anagram of a block's answer fits as well as the answer, so only the clue tells the two apart.

`tools/place_lines.py` tells a solver which ways the lines can still run, from the printed numbers, the counts and the answers
so far, on a page whose way has a finite list of layings (`open_grid.LAID`), or whose lines bend (`touching`, `own`): it lists such a
line's paths, through no printed bar, once there are few enough (`open_grid.BENT_MOST`), and finds the grid that holds them all when every
line is solved. The packet names the tool, draws the printed bars in the grid, and says that a light is traced from its number.

A fill may give such a page as traced paths alone (`open_grid.TRACED`): every line's `path` and no row. `apply_solution.py` holds each path to
the page's rule and works the rows out (`open_grid.rows_traced`); two paths with different letters in one square, or a square no line runs
through on a page that leaves none empty, are refused. The puzzle file keeps a `path` only where its way states one, as above.

An entry has no stored id. Its id is `"<number>-<direction>"` ("16-across"),
derived where it is needed (`groups.entry_id`, `entryId` in `app.js`); `group`
and annotation files name entries by it. A puzzle file that stores an entry
`id` fails the schema, so the write refuses it.


## Design principles

- **The file stores facts and a checked parse, nothing derivable.** A field
  that can be computed from other fields is computed when the file is read,
  not stored. An annotation's `type`, display `answer`, `linkWords`,
  indicator `for`, `blocks` and `assembly` all follow from its wordplay tree
  and the entry's solution, separators and clue; `annotation.view()` derives
  them in one place, and a puzzle's `name` comes from `series.display_name()`.
- **The model writes a model-friendly form, and a program translates it.**
  The annotator writes each clue's wordplay as a one-line expression close to
  a solving blog's parse line (`ins<in>([burn]STING, [tree]PINE) +<under>
  [fish]LING`). `tools/wordplay.py` parses it, works out the letters at every
  step, refuses a parse that does not give the answer (naming the step that
  broke), and turns it into the stored tree.
- **Lessons become checks, not prompt text.** The validator refuses a
  derivable field rather than a prompt asking the model to keep it consistent,
  so a mistake that has been fixed once cannot be written again.
- **Why.** Stored copies of the same fact drifted apart: answers spaced
  against their enumeration, a `type` list disagreeing with the blocks, link
  words that overlap a block, and containers and deletions that no check could
  reach, because only their final pieces were stored. A tree checks every
  step, and a derived field cannot disagree with its source.

### The wordplay tree

An annotation filed before trees were checked may hold an `"unchecked": true`
node where its step could not be rebuilt as an op: its `gives` is taken as
filed, and the expression cannot write one. The tree, in brief:

- An indicator is `{text, at?, pick?, note?}`. `pick` (integer >= 1) is the copy of a repeated
  indicator the annotator chose, written `<in#1>` or `<in#2>` in the expression (`wordplay.render`
  writes it back, `#1` too); it exists only where the clue prints the words more than once. A
  repeated indicator with no `pick` has an `at` that `wordplay.locate` guessed (the first free
  copy). `annotation.from_model` refuses a bare one that `tools/indicator_doubt.py` flags, and
  the detector `indicator_copy` queues stored ones; either `#1` or `#2` clears it.
- `annotation.view()` derives `markAt` ({indicators: [at], linkWords: [at]}, parallel to the derived
  `indicators` and `linkWords`; never stored, refused like them): where the page lights each one.
  The app (`placedFragments`) and `validate_link.place_fragments` read it and search only a word
  with no offset, so a word the clue prints twice (a link `of` beside one inside the wordplay) is lit
  on the copy that does the work.
  A blog hint's `markAt` ({indicators: [at]}) is made for the browser's file by `shims.with_blog_marks`.
- A node is an op `{op, indicators?, parts, spelt?, reading?, n?}` or a leaf
  `{words, at?, gives?, note?}`. A leaf without `gives` is its own letters.
  `gives` on a checked op is refused, because the evaluator works it out.
- **An absent key means empty** (`puzzle_schema.prune` runs on every write), so
  no file stores `[]` or `""`. `pal()` over the answer alone has no `parts`,
  and every reader goes through `wordplay.parts_of`. An unchecked leaf without
  `gives` gives no letters (a block that was only a note).
- **An anagram's parts are its fodder**, one pool of letters: one part, or
  several in clue order, verbatim leaves and, for a compound anagram, any
  other piece (an abbreviation, a synonym, a selection). The expression
  writes them `ana<Dreadfully>([slay] + [a] + [cut])`, and `parse` stores
  slay, a and cut as the anagram's own parts (sundaytel-2671 1A, CASUALTY).
  Nothing under an anagram is joined in sequence, so a charade directly under
  one is refused: `parse` cannot write one, and `validate_annotations.py`
  counts them (`wordplay.anagramCharade` in `tools/annotation_backlog.json`)
  so a puzzle keeps only those `tools/flatten_anagram_fodder.py` left as
  filed (a join with an indicator of its own, or one under an unchecked step).
  Fodder is only what moves: a piece the answer already starts or ends with
  stands outside as a charade sibling (`G + ana<troubled>(FIRE)` = GRIEF, not
  `ana<troubled>(G + FIRE)`); `tools/fix_shape_suspects.py --rule anaCharade`
  pulls those out mechanically. The same field counts such a piece at any depth
  of the tree: an anagram whose first or last fodder part is an abbreviation or
  synonym leaf and whose tree still gives the answer with that part set beside
  the anagram (`I + N + ana<unusual>(RIP SIGN)`, not `ana<unusual>(N + RIP SIGN)`).
  view() reads the fodder's letters off the parts in clue order (the tiles the
  ring deals), and the blocks follow the parts.
- **Shape rules.** A tree that parses and evaluates can still say something the
  clue does not. `validate_annotations.py` counts these per clue, each under its
  own `tools/annotation_backlog.json` field, so a puzzle keeps the ones it has
  and a new annotation adds none: `wordplay.charadeInCharade` (an indicator-less
  charade directly in a charade: join the pieces in one), `wordplay.noIndicator`
  (an anagram, container, deletion, reversal, homophone, hidden word or letter
  selection with no indicator), `wordplay.cdefRepeat` (a cryptic definition is
  one `cd([clue words])`, not several leaves), `wordplay.arity` (a stored op with
  a part count its op cannot take, or a charade of fewer than two),
  `wordplay.spanOverlap` (two leaves or indicators sharing clue words),
  `wordplay.inDefinition` (wordplay words inside the definition of a clue that is
  not `andLit`), `wordplay.leafFold` (a leaf with no note whose `gives` is a
  stretch of its own words: write the selection, deletion or hidden word as an
  op), `wordplay.repeatedSelection` (the same first/last/middle pick on each
  word of a phrase: one op over one multi-word leaf), `wordplay.singleLeaf`
  (wordplay that is one leaf), `wordplay.bareInCharade` (a charade piece with no
  clue words, unless the clue has a `hiddenLetter` or the leaf carries
  `"device": true`) and `wordplay.anagramOfContainer` (`ana(ins(..))`: the anagram
  goes inside, `ins(outer, ana(x))`) and `wordplay.preReversedLeaf` (a leaf under a
  reversal that gives its word already backwards: the leaf gives the word forwards
  and the reversal sits on the piece it turns). Four more count what the checked rules skip,
  in an `unchecked` step (the `tools/shape_suspects.py` detectors measured precise):
  `wordplay.arityIns` (a container not of two parts), `wordplay.arityOther` (a
  deletion of 3+, substitution not of 3, homophone of 3+, or a reversal, hidden
  word, cycling or letter selection not of 1), `wordplay.delSingle` (a deletion
  with one part: what it removes is not stated) and `wordplay.indInLeaf` (an
  indicator word also inside a longer leaf). `tools/tidy_wordplay_shapes.py` joined the
  charades in charades whose `view()` is unchanged and recorded the rest.
  Eleven more, each one function in `validate_annotations.py` and one message:
  `wordplay.scrambledLeaf` (leaf gives its clue words' letters out of order),
  `wordplay.indFolded` (indicator words folded into a leaf),
  `wordplay.fakeParts` (substitution padded with wordless parts that are not in the clue),
  `wordplay.paddingLeaf` (unchecked clue-word leaf with no letters given),
  `wordplay.nestedContainer` (container whose holder is itself a container),
  `wordplay.anagramSynonym` (synonym scrambled inside an anagram),
  `wordplay.misplacedIndicator` (indicator filed on an op it does not signal),
  `wordplay.bareInitial` (leaf gives the first letter of its words with no selection),
  `wordplay.deletionScope` (deletion whose removed letters are not where its indicator says),
  `wordplay.wrongRole` (indicator filed on an op of another type),
  `wordplay.deletionInside` (deletion over a charade that takes letters from one piece, or a whole piece the charade added),
  `wordplay.containerInside` (container over a charade whose piece goes in inside one piece of it),
  `wordplay.anaApart` (content words stand between an anagram's indicator and its fodder),
  `wordplay.anaIndInFodder` (the anagram's indicator overlaps a leaf of its own fodder) and
  `wordplay.linkVocab` (the word filed as the link between definition and wordplay is not real link vocabulary: no equals sign such as is/gives/makes/for/from/'s; the model redoes it).
  `wordplay.metaDraft` (the walkthrough, surface or fit narrates an earlier draft: "The draft took 'x' as the definition").
  `wordplay.metaCoincidence` (a leaf or indicator note explains away a coincidental hidden run; repairs.r_meta_coincidence drops that clause).
  Five more, one function and one message each: `wordplay.unindicatedBare` (op with no
  indicator of its own, or one indicator shared by several ops), `wordplay.sharedIndicator`
  (indicator words claimed twice), `wordplay.halfLeaf` (leaf giving half of its word with no op
  carrying the half), `wordplay.deletionScattered` (one "half" deletion over several words) and
  `wordplay.reversePhrase` (reverse reading over a whole phrase of the clue).
  One more, `wordplay.midWordLeaf` (a leaf giving a stretch of several clue words that starts or
  ends inside a word: the cut is folded into the leaf with no op).
  `wordplay.tradedIndicator` (two ops each carry the other's indicator word, or a hidden word carries a reversal's word).
  wordplay.charadeOrder (warning only; a charade joins its pieces in another order than the clue gives them, with no word to say so),
  `wordplay.reversalSplit` (a reversal's indicator stands between the pieces it reverses),
  `wordplay.reversedCharadeOrder` (a reversal over a charade whose pieces sit in the clue in another order than it lists them: reverse only the piece the indicator sits by) and
  wordplay.cutInLeaf (warning only; a leaf opens with a cut word such as short, half or first and gives fewer letters than its other words).
  `wordplay.movedLetter` (a deletion whose letter a sibling leaf gives again: use the move op).
  Round 25 (wrong scope / nesting, from the 33 r23 false negatives): `wordplay.anaSelectEdge` (an anagram holds a first/last-letter pick at the edge of its fodder that the answer shows outside the scramble),
  `wordplay.delWide` (a deletion lists two or more pieces before its indicator, so it cuts one piece, not the group),
  `wordplay.delStraddle` (a deletion over a charade removes letters from across two of its pieces),
  `wordplay.swappedPair` (a parent op and its child carry each other's indicator words),
  `wordplay.indLeafOverlap` (a two-word indicator takes a word a leaf also gives),
  `wordplay.anaDoubleInd` (an anagram with two separate indicators),
  `wordplay.linkInLeaf` (a leaf opens or closes with a link word and gives what its other words alone give) and
  `wordplay.anaStandIn` (an anagram held by a container scrambles an abbreviation or synonym beside the clue's own words).
  `wordplay.selectWordInLeaf` (a first/last/outer op's leaf opens with the op's own indicator words), `wordplay.halvedAsDeletion` (half, 50 per cent or bottom half written as a plain deletion) and `wordplay.splitSharedIndicator` (two neighbouring same-kind ops share one indicator, only one carrying it).
  `wordplay.truncInLeaf` (a leaf holds mostly, almost or nearly and gives the word one letter short), `wordplay.cutNoteLeaf` (a leaf gives a non-word its note says is a real word with letters cut) and `wordplay.ownIndInLeaf` (an op's own indicator words also sit inside its leaf).
  Round 31 (from the 45 r30 false negatives; r30 is a tuning set): `wordplay.selectorAsCut` (a deletion removes a leaf made of a first/last-letter word such as leader or City's first). Widened: `wordplay.truncInLeaf` (also shortened, contracted, and briefly when the note says a word was cut), `wordplay.cutNoteLeaf` (also a note saying "with X missing" or "lifted out"), `wordplay.ownIndInLeaf` (a deletion whose cut leaf is exactly the indicator's words), `wordplay.movedLetter` (a sibling first/last pick, or a leaf cut from a longer word whose letter a sibling gives, unless the deletion word is a plain truncation) and `wordplay.deletionInside` (a doubled letter at the end of a piece). `wordplay.midWordLeaf` narrowed to leaves holding a cut word.
  Round 33 (from the r32 false negatives; r32 is a tuning set): `wordplay.anaLoneEdge` (an anagram scrambles a single letter that the answer shows at its start or end), `wordplay.anaLiteralEdge` (an anagram holds a clue word as written at the edge of its fodder, and the answer shows it unscrambled at that edge) and `wordplay.delWrapsCharade` (a deletion wraps a charade though its indicator stands between the charade's pieces). Widened: `wordplay.truncInLeaf` (also skimmed, trimmed, docked, beheaded, and a note saying a letter was removed) and `wordplay.movedLetter` (a sibling nth pick).
  Doubled apostrophe (from a solver's "Double quote" report on genius-58 4d): `wordplay.doubledApostrophe` (a leaf's words or an indicator's text hold two apostrophes between letters, Guardian''s for Guardian's; mended mechanically, clue text and annotation together, by `tools/fix_shape_suspects.py --doubled-apostrophes`).
  Round 37 (from the r36 false negatives; r36 is a tuning set): no new field. Widened: `wordplay.cutNoteLeaf` (also a two-or-more-word leaf giving a real word its note says is a longer word cut, as POPE without the P giving OPE; 0 of 40 fine), `wordplay.beheadInLeaf` (also dismissing, removing, ditching, discarding, dumping, and foremost, leading, opening, ending, finish, tip, start, beginning; 2 of 14 fine), `wordplay.repeatInLeaf` (also a doubled pair of letters, a stutter word giving a doubled string, and a leaf of two, twice or repeated beside a leaf giving the same letters; 0 of 40 fine) and `wordplay.halvedAsDeletion` (any percentage, as 60% of; 0 of 40 fine). Tried and dropped: a rule for "short" written as a plain deletion (the judge called 39 of 40 wrong, but the schema has no truncation op to write instead, del<mostly>(LOW, W) is canonical, and topless, curtailed and head off were 36 of 40 fine), a half-in-note path for `halfInLeaf` (9 of 38 fine after one narrowing) and a word-in-own-indicator deletion rule (36 of 40 fine).
  Round 43 (from the r42 false negatives; r42 is a tuning set): `wordplay.delAsMove` (a deletion whose indicator is a movement word and whose cut letters are no clue word, as del<relocating>(LONDON, N); 1 of 20 fine, 24 hits). Widened: `wordplay.repeatInLeaf` (also a leaf of more than once, repeated or doubled up giving the letters of the run of pieces beside it; 0 of 40 fine), `wordplay.halfInLeaf` (also "half of X" giving a non-word shorter than X, not first or second half; 1 of 18 fine) and `wordplay.halvedAsDeletion` (also semi; 1 of 27 fine). Narrowed: `wordplay.reversalSplit` (not a reversal of a single pick or substitution; 2 of 4 fine hits, no error lost). Tried and dropped: a composite op with two indicators of different kinds (37 of 40 fine, composite is the anagram-with-deletion form), a container with two container indicators (8 hits, mixed), a letter-selection word as a charade's indicator (1864 hits, positional charade words), unclaimed container-indicator phrases in a tree with no container (23 of 40 fine), "half of X" giving a real word (26 of 51 fine: half of a score, weekend or duo) and `wordplay.anaLoneEdge` (all 6 fine hits are the clue word a mid-fodder, the same shape as its errors).
  Round 41 (from the r40 false negatives; r40 is a tuning set): `wordplay.nestedSameOp` (an op directly inside an op of its own kind with only one of the two carrying an indicator; 0 of 40 fine), `wordplay.middleSiblingLeaf` (a middle op beside a leaf giving the middle letters of its own word; 1 of 40 fine), `wordplay.delOnePiece` (a deletion wraps a charade though the cut lies inside one plain piece; 0 of 40 fine) and `wordplay.anaIsMove` (an anagram of one word with a movement word in its indicator, whose answer holds the word with one letter moved; 0 of 25 fine). Widened: `wordplay.splitSharedIndicator` (also three or more same-kind ops with one indicator among them; 0 of 40 fine) and `wordplay.repeatInLeaf` (also doubly, encored, and a leaf of twice giving what the op beside it gives; 0 of 40 fine). Tried and dropped: the unfiltered anagram-is-move form (8 of 40 fine; every fine hit had a plain anagram indicator).
  Round 39 (from the r38 false negatives; r38 is a tuning set): `wordplay.splitWordLeaves` (one word split into two leaves over the same clue words around an insert; 1 of 40 fine), `wordplay.moveNoteLeaf` (a leaf gives a non-word its note says has a letter moved; 5 of 40 fine), `wordplay.firstSiblingLeaves` (a first-letters op over one word beside two bare initial leaves of the next words; 0 of 36 fine), `wordplay.hiddenIndAbove` (a hidden op without an indicator under an op whose indicator opens with having, holding, within; 1 hit), `wordplay.deletionNoCut` (a one-leaf deletion with no cut piece whose leaf is a word one letter short; 0 of 14 fine) and `wordplay.initialsInLeaf` (a leaf holds primarily or initially and gives the initials of its other words; 0 of 13 fine). Widened: `wordplay.repeatInLeaf` (also doubling, repeating, duplicated; 0 of 14 fine). Tried and dropped: an abbreviation folded mid-anagram (13 of 40 fine) and a one-leaf deletion with any leaf (7 of 40 fine, 21 of 40 with non-word leaves).
  Round 35 (from the r34 false negatives; r34 is a tuning set): `wordplay.repeatInLeaf` (a leaf holds twice, double or again and gives a doubled string), `wordplay.halfInLeaf` (a leaf holds half and gives half of another of its words), `wordplay.selectIndEndsLeaf` (a first/last/outer op's letter-less leaf ends with the op's own indicator) and `wordplay.beheadInLeaf` (a leaf holds a losing-head or without-its-tail phrase and gives the letters left).
  selectPhraseInLeaf (a leaf opens with a selection phrase such as borders of and gives fewer letters than its other words) is a warning only: 65% of its judged hits were fine.
  `nonWordOperand` (a deletion, substitution or homophone acting on a leaf that is no word) is a warning only: 75% of its judged hits were fine.
  Round 21 made wordplay.unindicatedBare, wordplay.bareInitial, wordplay.indFolded and wordplay.inDefinition
  warnings only; 12-03 re-measure (30 hits each, by hand): unindicatedBare, inDefinition, deletionInside and bareInitial (70-90% real faults) are counted and queued again (tools/queue_debt.py); indFolded, charadeOrder, cutInLeaf, nonWordOperand, selectPhraseInLeaf, deletionScope, bareInCharade (10-40%) stay `shape_queue.WARN_ONLY`; and, since style-profile step 4 (docs/STYLE_PROFILES.md 4.5), Azed and Genius are exempt from nine named shape rules only (band `azed-genius-shape`, read by `shape_queue.exempt(pid, rule)`), plus `noIndicator` while the puzzle prints a preamble. Before it no
  wordplay shape rule queues or counts for Azed or Genius puzzles (band `azed-genius-shape` in `tools/data/style_profiles.json`, read by `shape_queue.exempt`). Also round 21: `wordplay.anagramSynonym` counts a two-letter stand-in (ER for Brenda, EG for say) scrambled in an anagram, not only three letters and up.
  Round 15 narrowed four of them (a bare op is signed by a neighbour's apostrophe, a replace word or its
  own "second"; initials after a "primarily" pick; a reverse reading that anagrams clue words; a leaf
  cut or doubled by its own words is no synonym).
  Three more: `wordplay.deletionScopeAnswer` (deletion over a charade whose indicator names an
  end, but the letters that make the answer are not at it), `wordplay.doubleIndicator` (one op
  carrying two indicators, or two ops stacked on one: one indicator per op) and `wordplay.poolGap`
  (anagram fodder with another op's words between its pieces).
  `wordplay.trimAsSelection` is a first/last/middle pick of 2+ letters from a synonym rather than
  the clue's own words: write it as a deletion.
  Two more ratchets (`tools/lesson_checks.py`) have no rewrite: `wordplay.ddMissesWordplay`
  (two definitions and no wordplay, in a clue that hides the answer across words or holds
  its letters in a run of whole words: parse it) and `spelling.unsaid` (an answer with an
  apostrophe or accent and no `spelling`; the known ones are in
  `tools/data/lexicons/spellings.json`, which `tools/build_spellings.py` extends; one whose
  letters are also a plain word, 'SNAILS or WE'RE, is asked for only where the prose writes it).
  A run's own `annotate_check` reports every one as an error, and so does CI
  (the grace window that once let a finding with no allowance through is gone).
- **A rebus** (a picture of letters: `HIJKLMNO` for WATER, `P?` for APPLE CORE)
  is `{"op": "rebus", "reading": "H to O", "parts": [{"words": "HIJKLMNO"}]}`,
  written `rebus([HIJKLMNO], "H to O")`: the clue words are the picture and
  `reading` says what it shows, the phrase that means the answer. It is the
  whole wordplay and gives no letters of its own, so `evaluate` checks the
  reading instead: it names some of the picture's capitals or figures, each
  shown in the picture in that order (`IOU` in `IO2U?`), and is not the answer
  itself. A picture of the whole clue needs no `definitions`; its type is
  `rebus` (family "Rebus"), its block is the picture with
  the reading as its note, and validate_annotations refuses a note that names
  the answer there as on any block.
- **A composite anagram** (the fodder holds the answer plus letters the clue names:
  "thirsted" is DERTH and ITS) is `{"op": "composite", "indicators": [...], "parts":
  [fodder, taken out]}`, written `comp<Sadly>([thirsted], [it's])`, never an
  `anagram` over a `deletion`, which reads the steps in the wrong order. `evaluate`
  checks that the fodder's sorted letters are the answer's plus the taken-out
  letters'; its indicator's `for` and the clue type are `composite_anagram` (family
  Anagram), its blocks (the fodder, the letters taken out) add up to more than
  the answer, which that type is let off, and there is no ring: the fodder is
  longer than the answer.
- **A move** (letters taken from one place in the fodder and put back at another) is `{"op": "move", "parts": [fodder, moved]}`, written `move<dropping>([England]ALBION, [ball]O)` for ALBINO, type `move` (family Change): one step, never the fodder plus the letter with a deletion of its old copy.
- **A reverse clue** (the clue words are what the answer's own wordplay would
  produce: "What makes pets" for OUT + STEP, out anagramming STEP) is
  `{"op": "reverse", "reading": "OUT + STEP", "parts": [{"words": "What makes pets"}]}`,
  written `reverse([What makes pets], "OUT + STEP")`. The clue words are the
  wordplay-like stretch and the leaf's note says how the pieces make them; the
  reading is the answer in two or more pieces, capitals joined by spaces or `+`,
  and `evaluate` checks that they spell the answer; the reading is the walkthrough's to
  say, so the block carries only the leaf's note. It gives no letters of its own
  and is the whole wordplay, but the definition stays a `definitions` entry. Type
  `reverse_clue`, family "Reverse clue".
- **A clue that runs from its answer** ("Taking dollar this waitress is stingy": "this" stands for the answer NIPPY, which taking
  S is SNIPPY, stingy) has `"answerIsThis": true` beside one definition, the word or words straight after "this" or "these". Its
  `wordplay` goes from the other word back to the answer, as it is solved: `del<Taking>([stingy]SNIPPY, [dollar]S)`, or `comp`
  (letters taken in and shuffled), `ana` or `rev`, or `middle` where the other word has the answer at its heart ("Brer Rabbit creator takes
  this lesson to heart": `middle<to heart>([Brer Rabbit creator]UNCLEREMUS)`, LERE). The key is a claim, and `tools/this_clue.py` proves it or the check refuses the
  hint: undoing the op on the answer gives the other word, which is a lexicon word that its own words of the clue mean, or is
  printed in the clue letter for letter ("About-faces could make this neat without first three?", ABOUTFACES less ABC is
  FEATOUS); every letter comes from clue words; and only linking words are left over. A solve's fill gives the
  same expression as `"answerIsThis": "del<Taking>(...)"`, and only then may its definition stand in the middle of the clue. A
  definition after "this" with no such proof is refused as any other is. The page says what "this" stands for.
- **An answer that loses letters** ("If beheaded this room would measure very little": CELL less C is ELL) has the same key.
  Its `wordplay` is a `charade` or `container` in which the lost letters are bare pieces, with no words: `C +<If beheaded>
  [measure very little]ELL`, `ins<were heartless>([discovery]FIND, E)`. A letter the clue names keeps its words
  (`ins<Short of>([top-hole]RIPPING, [50]L)`). The indicators on the top node say which letters go, and `tools/this_clue.py`
  checks them against what is bare: the answer is the letters lost plus a word that other words of the clue give. The
  definition follows "this" or "these", or touches the indicator ("Cut short the talk ...", "... a dainty start").
- **A phrase reading** (the answer cut into other words says what the clue words say: "Only
  females" for NO MEN, NOMEN; "outskirts of Coventry" for C AND Y, CANDY) is
  `{"op": "phrase", "reading": "NO MEN", "parts": [{"words": "Only females"}]}`, written
  `phrase([Only females], "NO MEN")`, type `reverse_clue`. Two or more clue words; the reading is the
  answer in capital words (each a lexicon word or one or two letters, not all single letters) whose
  letters spell it; it is the whole wordplay and the definition stays a `definitions` entry. The
  validator refuses a cut equal to the enumeration's (GREAT DANE for GREAT DANE) and clue words that
  are the definition (`validate_shape_ops.phrase_recut`).
- **A double definition** has two `definitions` and no `wordplay` (or a
  partless palindrome when the answer reads both ways). A definition's
  `meaning` is the note on its block, on the blocks rung. Its `note` belongs to
  the definitions rung, which comes later, so view() never promotes it to the
  block: it may say what a block may not.
- **An Azed competition light** (the preamble asks entrants for a clue to "replace the
  definition asterisked"; the clue prints `*` and a bare definition) has the printed
  words as its one definition, never the `*` (refused in Azed; in a themed puzzle elsewhere
  the `*` may stand for the undefined theme), and a `cryptic` wordplay on those words whose note says they are the
  competition entry (azed-2213 16d).
- **A Guardian preamble that stars clues** (served with no `*`) takes the stars from the
  puzzle's PDF at filing (`tools/guardian_stars.py`). Where that fails the puzzle is filed
  with the preamble held back and `awaitsPreamble`, and `--refresh-unsolved` asks again.
- **A setter's slip** (`tools/data/setter_error.json`: printed fodder that
  cannot give the answer) is one unchecked anagram over the fodder leaves as
  printed, `gives` the letters it should give. view() lists it in
  `assembly.anagrams`, and the validator holds it to the row. A block may not
  respell its words to hide the slip.
- **Spacing**: the display answer is the solution spaced by the light's
  separators or enumeration. `spelling` holds what that cannot give (an
  apostrophe, an accent, or a hyphen in a series whose enumeration counts
  letters only, Azed and the Listener, when the light has no separators). A
  separator at the light's own end means the answer runs on into another
  light, and it is no gap inside this one.

Which whole-clue tree shapes the corpus holds, how common each is, and which
of them make sense as a cryptic mechanism (and which are redundant, mislabelled
or unverified) is in [CLUE_SHAPES.md](CLUE_SHAPES.md). `tools/clue_shapes.py`
generates the numbers and examples from the puzzle files; the judgements live
in `tools/data/clue_shape_verdicts.json`, which a regeneration keeps and which
the generated page's top section says is missing for any new common shape.

The schema refuses every derived field, each with the reason:

- top-level `name` and `series` (the file stores `prize`, `title` or `label`
  where `display_name()` needs one; `puzzle_write.write_puzzle_file` turns a
  fetcher's `name` into them, `series.name_facts`);
- annotation `type`, `answer`, `indicators`, `linkWords`, `blocks` and
  `assembly`;
- an indicator's `for` (it signals the op it sits on), `gives` on a checked op
  (the evaluator works it out), and `select` or `soundsLike` on a checked leaf;
- a `spelling` equal to the solution spaced by its enumeration.

The tree is `$defs/wordplayNode` in `tools/data/puzzle.schema.json`.
`validate_annotations.py` checks a file through `annotation.view_puzzle()`:
a tree that does not give the answer is an error, and every other check reads
the fields `view()` derives. An `unchecked` node warns, and the ratchet
(`wordplay.unchecked` in `tools/annotation_backlog.json`) lets a puzzle keep
only the ones it already has, so a new annotation can add none. The site's
build reads `view_puzzle()` too (`shims.browser_puzzle`), so app.js
sees the derived fields. `tests/test_puzzle_format.py`,
`tests/test_shim_format.py` and `tools/smoke_test.js` hold this.

The browser's annotation also carries `nice: true` on a clue that earns the "Nice clue" mark, which
the build computes (`shims.browser_annotation` asks `nice_clue.is_nice`) from the
`features` it then drops (`features.answerInScene` is retired: not asked, not required, accepted and dropped on any write, `annotation.RETIRED_FLAGS`): never stored in a puzzle file, and never a model call. The rule lives only
in `tools/nice_clue.py`: either tight wordplay (`cost` at most 0.5: the filler, picked letters,
abbreviations and pieces the clue's words do not earn), a `joke` set and `aptDefinition` true, or an
`andLit` whose definition takes in all its wordplay; but never a clue that picks letters out of words, nor a cryptic or double definition in a
puzzle more than half made of them (`nice_clue.mostly_definitions`). The page draws it at the
end of the walkthrough rung only, where the answer is already out. `tests/test_nice_clue.py` holds
it to approved clues and near-misses; NEGLIGENT, approved under the earlier rule, no longer earns it
(its definition is not marked apt).

It also carries `pick: true` on a clue that earns the "Solvers' pick" mark: two or more different
commenters of its puzzle's thread on Times for the Times or fifteensquared named it as a favourite or
clue of the day, or Cracking the Cryptic praised it on film. The build reads it from `tools/data/solver_picks.json` (`{blog: {series: {number:
["12-across", ...]}}}`: clue ids only, never a commenter's name), which `tools/enjoyment_gather.py`
writes from the cached comments with the finders in `tools/solver_pick.py`; it is never stored in a
puzzle file. A "see" clue or a withheld one carries none. The page draws it beside Nice clue, at the end
of the walkthrough rung only, in one row when a clue has both. `tests/test_solver_pick.py` and
`tests/test_nice_clue.js` hold it.

An index row (`puzzles/index.json`) of an unrated Guardian cryptic or Toughie puzzle carries
`setterFans: [loved or liked, rated]` when its named setter has at least 10 rated puzzles within 12
years either side and 60% or more were loved or liked (`enjoyment.setter_fans`, set by
`index_build.mark_setter_fans`). It is a forecast from the setter, never a rating: the picker and the
puzzle page draw a dashed "setter usually liked" pill, and a row with a `joy` never has it.

The row of a hinted puzzle that gets no difficulty band carries `unrated`, a key of
`puzzle_style.UNRATED` (the index's own `unrated`): `plain` definitions, `numbers`, or one `running`
text. The lists and the puzzle page say it where the band would be.

**What the annotate run writes** (`tools/annotate_prompt.md`'s Schema) is a
shape of its own, the model's, which is never stored: per clue `def` (the
definition's clue words, or a list of two for a double definition), `wp` (the
expression; none for a double definition), `notes` keyed by the words of any
span as written (`#2` for a repeat), and `explanation`, `features`, `andLit`,
`hiddenLetter`, `alteration`, `wordplaySource` as stored; `answer` only to correct a `(MODEL)`
answer or to spell one with an apostrophe or accent (stored as `spelling`).
A clue is written as one array of those values without their key names, which
`tools/annotate_rows.py` opens into the object before anything else reads it.
Both wit flags are answered on every clue (`joke` is `"none"` for no joke, stored as
no key; `annotate_check.unflagged` asks for one left out).
`annotation.from_model()` translates it to the stored annotation, evaluating the
tree, and raises a message naming the step that broke; `annotation.to_model()`
renders a stored annotation back (the prompt's worked examples, generated by
`tools/build_annotate_prompt.py`, and the run's `existingAnnotations`).
`apply_annotations.normalize` writes each clue as its tree; a clue carrying a
derived key (`type`, `blocks`, ...) is refused by `from_model`, which names the
key and asks for `def`, `wp` and `notes`.
`tests/test_annotate_model_shape.py` holds all of this.

`alsoWordplay` (stored, optional, with `wordplay`): a list of one or two further located wordplay
trees, for a clue that builds the answer a second way from other clue words ("Grenade exploding and
terribly angered, let's fight!": two anagrams, one definition). The model writes `wp` as a list of
expressions; `wordplay` stays the first route and every site rung shows it, the walkthrough adds
"The clue builds it a second way". Each route is checked as a whole wordplay
(`validate_shape_ops.also_route_errors`): it gives the answer; it is no cryptic, rebus, reverse or
bare leaf; its leaves are clue words as written, table abbreviations or lexicon words; it shares no
clue place with the definition or another route, bar the one indicator two anagram routes may share
when only and, or or too stand between their fodders; every shape rule runs on it
(`annotation.routes`), and the words no route and no definition covers are still judged by linkVocab.
A preamble may make each clue three clues: one to the answer plus a letter, one to the answer less a letter and one
to the answer, the last a definition or an anagram (Listener 2284, "Three in One"). The longer and shorter words are
then routes, `del([Rock]BASALT, T)` and `ins([high ...]BAAL, S)` or `S + [Make believe stuff]CRAM`, and the third
clue is the `def`, or, when it is an anagram, the first route beside `definedByPreamble`. Only for a clue
`preambleGrants` gives a one-letter `letterStep` may a further route hold that bare letter, and the word beside it be in
no table; only with `noDefinition` too may the routes stand without a definition, and be four. Note the added letter
as the preamble's (`"notes": {"S": "the one letter the preamble says is missing from the shorter word"}`): a bare letter so noted is never
given its neighbour's clue words. A clue the third clue interrupts is a route for each half, the note saying it reads on.
`tests/test_also_wordplay.py` holds it.

The rules below are written against the derived fields (`type`, `answer`,
`indicators` with `for`, `blocks`, `assembly`, `linkWords`). They are never
stored: they are read off `annotation.view()`, which derives them from the
tree.


## Annotation rules

`tools/validate_annotations.py` enforces these:

- Each definition's and each indicator's `text` must appear **verbatim** in
  the clue text. Guardian clues use `’` and `–`.
- `definitions` holds one object per definition, two for a double definition,
  in clue order: `text`, `at` (its offset in the clue, in Unicode code points)
  and an optional `note`. Writers give `text` and `tools/definitions.py` fills
  `at`; where the text occurs twice it takes the whole-word occurrence clear
  of the other definition, at the clue's start or end, and refuses to guess
  past that. A stored clue's text changes only through
  `definitions.set_clue_text`, which places every `at` again (and moves italics)
  or refuses naming the clue; to correct a typo run
  `tools/fix_clue_text.py <puzzle> <clue-id> <text> <evidence>`, which also
  files the `source_clue_wrong` row. An OCR'd clue's row may change more than 3
  letters only with evidence read off the page (`Scan reads: `, `Page readings: `,
  `Page text: `) or `Web page: <url> prints: <words>`, which code writes after
  fetching the page (`tools/web_clue_proof.py`): the page holds the whole clue (or
  the words the change touches, with a word of ours beside them) for the same
  answer, and our copy reads as a damaged copy of it. A light another clue runs on
  into, with no line of its own in any typing, holds a pointer the filer wrote:
  its row opens `Supplied: ` and may print a bare "See N" alone. The row is rechecked
  offline from its own words.
- `indicators` holds one object per indicator phrase: `text`, `for` (the one
  type from the annotation's own `type` that the words signal) and `note` (why
  they signal it in this clue). New annotations need `for` and `note`; older
  puzzles may lack them up to their allowance in
  `tools/annotation_backlog.json`.
- The letters of `answer` must equal the grid solution. For linked clues, that
  is the whole group.
- An annotation has three layers. `blocks` are the wordplay as the app shows
  it, one per clue fragment. `assembly` restates the answer for a program to
  check, and may cut it differently from the blocks. `explanation` is the
  prose the last hint rung prints: `walkthrough` (always), `surface` (the
  picture the clue pretends to paint) and `definitionFit` (why the answer
  means the definition). New annotations need `definitionFit`, and `surface`
  on a clue of four or more words that is not a pure double or cryptic
  definition; `tools/annotation_backlog.json` lists older puzzles' allowance
  under each key's dotted path (`explanation.surface`, `explanation.definitionFit`,
  `indicators.note`). Two more keys count the same way: `blocks.note` (a block
  with no `note` saying what its fragment does) and `indicators.for` (an indicator
  with no `for` naming the op type it signals).
- Letter mechanics must be machine-checkable, through `assembly`:
  - `pieces` must concatenate to the answer.
  - Each of `anagrams` is `{fodder, gives}` with `fodder` a rearrangement of
    `gives`; when the whole answer is an anagram, one item's `gives` is the
    answer. The view adds `blocks`, the indexes of the blocks the tree puts
    under that anagram (its fodder's pieces), so the app knows which pieces
    the Letters wheel's fodder proves without matching letters.
  - Each of `reversals` is `{from, to}` with `to` equal to `from` backwards.
  - A hidden answer must appear inside the clue's letters.
- Linked answers (one answer over several lights, "See 21"): the leader, the
  light that prints the clue, carries `group`, the answer's entry ids in
  word order, and the one annotation, whose `answer` is the whole answer.
  Where two of its lights cross, the print may count the square they share
  once: times-3491's "19 and 20 An embarrassing dependent (11)" over 12
  squares light by light. The count is kept as printed
  (`groups.shared_squares`).
  The leader is the light the answer starts on, and so first in its group,
  unless the paper printed the clue on a later light: cryptic-21673 clues
  VESTED INTEREST at 26-across and prints nothing at 25-across, so 26-across
  holds `["25-across", "26-across"]`. A light before such a leader prints no
  clue of its own, or is named in the leader's `selfClued` (cryptic-23821's
  23-down RIGHT, clued as RIGHT NOTE, also starts 22-across's RIGHT AS RAIN);
  `group_repair.GROUP_ORDER` pins the order so a re-fetch keeps it. The other
  lights carry neither a group nor an annotation, so a light's leader is the
  entry whose `group` names it. An answer that reads one light twice names it
  twice in `group` (cryptic-22490's SEVEN BRIDES FOR SEVEN BROTHERS is
  `["20-down", "4-down", "20-down", "4-across"]`, SEVEN entered once): the
  group's letters must equal the answer's, so a light is repeated only where
  the answer repeats its word, and its wordplay builds every letter (a plain
  anagram of all 27), never a deletion that drops the second SEVEN. A light whose clue continues two answers
  ("See 19, 22"; or nation-729's "See 25 across, or 14 down", where both leaders name it) is in both leaders' groups. A
  pointer the paper misprinted stays as printed: nation-720's 9-across reads "See 9 down", is in 29-down's group as 29's
  own label says, and has its row in `tools/data/paper_error_notes.json`. A light the page prints nothing for, neither words nor "See 14", is
  `{"missing": true}` in its leader's group: Listener 650 heads one clue "14 and 15." and has no line for 15. No pointer is
  written for it, and the app's list says whose answer it is part of. It may be in two groups, as the leaders' own heads name it
  (Listener 3796's 4-down, in the chains from 1-across and from 19-down); a light whose line names one leader may not. Two clues headed
  "3, 7" and "12, 7" over a "See 3 and 12" at 7 down (Listener 2852) are typed so: `A 3 (3, 7) the clue (3,5)`, `A 12 (12, 7) the clue (4,5)`,
  `D 7 See 3 and 12.`
  `tools/file_typed_pages.py --told` files both: `"groups"`, and `"silent"`, the lights someone looked for on the whole
  page and saw no line for. A filing that lost the link is mended by
  `tools/link_see_pointers.py` on one of six proofs: the leader's count cuts the lights (`count`), the
  answers join into a phrase the corpus holds (`phrase`) or a split word (`word`), or (`uncounted`) the one
  "See N" pointer at a clue that prints no count in a puzzle that counts nearly every clue, with both lights'
  answers known and not two whole held phrases, or (`head`) the leader's clue opens "With 66 across",
  "and 20" or "& 19" naming exactly its pointers in order, with no answer needed and a count written only where each
  light prints its own, or (`label`) its words open on the print's label for exactly its pointers ("10, 19 down", "25d",
  "viewers (8) and 24", the end of the clue before run in ahead), which is cut and filed as a `source_clue_wrong` row
  (every write and `annotate_check` apply these two; `--labels` sweeps the archive). Never linked: a clue that prints a count of its own light or
  names the pointer's number (`seeClue`), save under that head, and two pointers at one clue with no phrase to order them.

  A light that heads more than one printed clue (a shared head: the FT's "28 and 7", "28 and 11", "28, 29
  and 23 across" are three clues under head 28; or one clue whose label gives two answers, "15, 5 (or 26), 20",
  FT 8,641, filed once for each) keeps the first clue as its own `clue`, `group` and
  annotation. Each further clue is an item of its `alsoLeads`, `{clue, group, annotation}` (with its own `selfClued`
  for the lights of its group that print clues of their own; `annotationWithheld`
  in place of `annotation` when the run withheld it, as on a light), in print order,
  and the item's `group` starts on the light (a shared head prints its own number first). The item's clue
  has words of its own and is not a pointer. The annotate run keys the item by the clue id
  `<light>/<k+2>` ("28-across/2" is `alsoLeads[0]`), and the app lists it as the virtual lead
  `28-across~2` straight after the light's row. The other lights of those answers (11A, 20A, 23A, 29A)
  keep "See 28" as printed and carry no group or annotation. Never file the extra clue on the pointer
  light: the paper printed it under the head, and a re-file could move it. A page may
  print such a clue at its tail's number instead, labelled "head/tail" (Beelzebub 800's "30/1" at 1-across);
  the typed-page filer moves it to the head (`slash_heads`) and files it as above. A bare "See N" at a light that
  no group lists, when N's own group is already full, is a lost second clue (`POINTER_UNHELD`).
  Two clues printed on one number are this shape too: Listener 2136's "16-29" and "16R-57". The first is 16-across's own
  clue, the second its `alsoLeads` item, with `"label": "16R-57"`: what the page prints at that clue's number, where it
  says more than the clue's lights (here that 16 is read backwards). The app shows it in place of the light's own name. (`alsoClued` is for two answers that go into one light together.)

  A light may head one linked answer and end another: the second leader names it in `selfClued` ("58-22" over a 22 down that heads
  "22D-53U"), or it may end two ("See 3 and 12", above). Where one answer reads a light the other way than another does (Listener 439's
  13 down, SA, starts "(13-37)" and ends "(52-13U)", ULNAS), the answer that reads it against the way it is stored has
  `"backwards": ["13-down"]` beside its `group`, on the entry or the `alsoLeads` item. Every reader of a linked answer's letters
  takes its lights through `groups.read_in`. It rests on the print: the clue's name, its `label` or the bracket its words open on,
  marks that light B, U or R (`puzzle_integrity.backwards_faults`). `tools/file_typed_pages.py` sets it from the typed names
  (`read_back`); a light every clue marks is turned round in the grid instead.

  Clue lines (`offGrid`) link the same way (Listener 2652: "10. Invention for keeping one's hair on?...", UPRIGHT STICK,
  and "32. See 10"): the line that prints the clue holds `"group": ["32-offgrid", "42-offgrid"]`, ids by place in `offGrid`, in word
  order; the pointer line holds no hint. Each line keeps its own `solution` and `alteration` (each half entered reversed);
  `groups.line_entry` reads the leader as the whole answer. Every write links a "See N" line to the one line it can mean
  (`groups.pointed_lines`; a number printed under both lists with no direction said is left unlinked).

  A light may print a plain clue for itself and also start a linked answer (Listener 1418's "25. Site of
  mineral spring (3)" and "25-1-52. Shaped like a spade..."). Its `clue`, `annotation` and `solution` are those
  of any unlinked light, it has no `group`, and the linked clue is an item of its `alsoLeads`, under the rules
  above. A light with `alsoLeads` and no `group` prints a clue with words of its own (or one `unsourced`); where
  only the linked clue is printed, that is the light's own `clue` and `group`. The light counts as an answer of
  its own, so another answer that runs through it names it in `selfClued`, and a "See 25" at a light its plain
  clue names is a `seeClue`. `groups.clues_of` lists every clue a light holds and `groups.holders` the linked
  ones. In the app, picking the linked clue off the list takes its whole run of lights: they light up, and the
  letter strip, typing, Clear word and Reveal answer go through all of them.

  ```jsonc
  {"number": 28, "direction": "across", "clue": {"text": "Drink these on first arriving (3,3)", …},
   "group": ["28-across", "7-across"], "annotation": {…},
   "alsoLeads": [{"clue": {"text": "Stars get a breather when working (3,5,4)", …},
                  "group": ["28-across", "11-across"], "annotation": {…}}]},
  {"number": 11, "direction": "across", "clue": {"text": "See 28"}, "solution": "…"}
  ```

  ```jsonc
  {"number": 25, "direction": "across", "clue": {"text": "Site of mineral spring", "enumeration": "3"},
   "solution": "SPA", "annotation": {…},
   "alsoLeads": [{"clue": {"text": "Shaped like a spade…", …},
                  "group": ["25-across", "1-across", "52-down"], "annotation": {…}}]}
  ```

  ```jsonc
  {"number": 21, "direction": "across",
   "clue": {"text": "‘Army-stopper’ inventor exploded, making a big noise (4,9,6)",
            "separators": [{"at": 4, "mark": ","}]},
   "group": ["21-across", "25-across"], "solution": "VERY",
   "annotation": {"answer": "VERY IMPORTANT PERSON", …}},
  {"number": 25, "direction": "across", "clue": {"text": "See 21", "separators": [{"at": 9, "mark": ","}]},
   "solution": "IMPORTANTPERSON"}
  ```
- `overlap` (entry level) is the number of squares a light's two answers share, where one clue leads to both: Azed
  2196's 1 across is OVERSHOT and HOTCHPOT, `"solution": "OVERSHOTCHPOT"`, `"overlap": 3`, under the printed count
  `8,8`. The checker wants exactly two counts there, each longer than the overlap, filling the light together. A light
  without the key is held to its count as ever. On a `looseClues` page the light names, alone, a line of two `answers`, and that
  line's count is read: Listener 3577's 10 across, `"lines": [1]` and `"overlap": 2`, is ENLACE and CEMENTITE, `6,9` in 13 squares.
- `otherCells` (entry level) is the second way a light may run, its squares in order as `cells` is the first, where the preamble
  says numbers "will suffice to show the running of the words" and two ways of the printed count pass the numbers that name the word
  (Listeners 1339, 1380). Unsolved, `cells` is the earlier in reading order, which claims nothing. A fill is laid whichever way the
  other letters allow, the `unclued` lights' among them, `cells` is then that way, and a fill that fits both is refused
  (`two_routes.turn`). The clue list tells the solver that the word runs either way.
- `alsoClued` (entry level) lists the further clues the paper prints for one light under its one number, where the preamble
  has two answers go into it together. Listener 3507 jumbles two answers in one light and prints the second clue indented
  under the first, with no number: `clue` is the first, `"alsoClued": [{"text": "Wives found in Glasgow bars"}]` the rest.
  The preamble must say so, and such a light takes no `group`, `alsoLeads`, `overlap` or `chain`. Each clue has a hint of
  its own: the light's `annotation` is the first clue's, and an item has its `annotation` (or `annotationWithheld`) beside
  its `text`. The light's `solution` is what its squares hold, so every one of these annotations says its clue's answer in
  `spelling` (a run writes it as `answer`); each is made of the light's letters, and together they use them all
  (`puzzle_integrity.also_clued_faults`). A run keys the second clue "5-across/2", as for `alsoLeads`, and the
  app and the static page list it as `5-across~2` under the first. Two answers that one clue leads to are an `overlap`, or a
  clue line's `alsoAnswers`. `joinLoses` (beside it) is 2 where the preamble discards two or more letters from the end of the first
  answer with two or more from the start of the second (Listener 3628): the printed counts are of the whole answers, and the
  `solution` is what is left of the two run together. Two linked answers that start on one light are `alsoLeads`. `groups.further` is the one list
  of a light's clues after its own, and `groups.line_clues` of the answers off the grid.
- `preamble` (puzzle level) is the paper's note above the clues: a themed
  puzzle's special instructions ("Seven solutions, not defined, are linked"),
  or an erratum. The Guardian fetcher takes it from the page's `instructions`,
  the Independent's from `<metadata><description>`. A puzzle filed from a
  blog carries the write-up's account of the instructions, set by hand. A
  Financial Times puzzle filed from its fifteensquared write-up has none until
  the FT's own PDF is read (`ft_pdf_puzzles.py preambles`: the PDF's JOTTER PAD
  note, verbatim, its URL appended to `solutions.check`); the PDFs exist to 2018.
- `steps` (puzzle level) is the numbered list a page's clues are the steps of (Listener 188, "each step is suggested by its predecessor"):
  `{"list": ["Court.", "**12 Back.", ...], "marks": {"**": "Two letters transposed"}, "notes": [{"steps": [20, 21], "text": "Trout fishers may see a connection!"}], "ditto": ["9-across"]}`.
  The page prints a table that sends each light to a step, and each clue is `Step 25`. `list` is the steps in order from 1, as printed; `marks` is what the footnote says of the marks
  before some of them; `notes` is the page's own notes; `ditto` is the lights whose row has a ditto mark for "Step". `step_lists.faults` holds the step of each light to name that
  light ("9-11 Across", "40 Back-39 Across"), so a misprinted reference shows. The app and the static page show the list under the preamble. Two agreeing rows of
  `tools/data/listener_shape_eye.tsv` file it; `<id>.txt` has the clues, `A 9 Step 25`. A page that prints the steps and no table
  (Listeners 338, 403) has `"table": false`: each light's clue is then ours, the steps that name it by number and letter ("37A", "2U", B for Back),
  `Steps 3 and 4`. `"numbers": {"89": 1, "85": 95}` is the number the page prints at a step where that is not its place: the first step printed again
  at the end, or a misprint.
- `magicSquare` (puzzle level) is the square of three a numerical's preamble has the solver fill with the digits 1 to 9 as a
  magic square, in a second diagram (Listener 1876, `tools/magic_square.py`): `{"named": "PQRSTUVW"}`, the letters the preamble
  gives its three rows, three columns and two diagonals, in no told order; and, once the lights are answered, `"rows": ["618", "753", "294"]`.
  The empty square itself is the page's one `diagram` in `figures` with `fill`, `[["", "", ""]] * 3`; the filer writes the key from
  the preamble and takes the square from two readers' `.figures` ("# diagram [to fill]"). A fill gives `"magicSquare": "618/753/294"` beside
  the lights. Refused: a digit twice, sums unlike, rows before the lights are answered or none after, and, where the preamble says each clue's
  left-hand side M/N is an integer of digits all different, a square whose eight lines cannot be shared out to make that so,
  as in one that is turned or mirrored.
- `preambleTable` (puzzle level) is a table the paper prints inside the `preamble`, which is typed without it and runs on:
  `{"after": "on four and on five bells:", "rows": [["1 2 3 4", "1 2 3 4 5"], ["2 1 4 3", "2 1 4 3 5"]]}`. `after` is the words it
  stands under, found once in the preamble; a row is its cells left to right, `""` for a place left empty
  (Listener 1114), and may be shorter or longer than another.
  `"boxed": true` where the page rules a box round every cell: an example Playfair square, printed filled in (Listener 3622).
  It is an example, never for the solver to fill; a square he fills is a `code` in `figures`. The preamble does not hold the cells
  as words too (`puzzle_integrity.table_run`): the filer takes them out of a typed preamble that ran them in, line by line or
  block by block.
  A page with more than one (Listener 1926) has a list of such objects in the order they stand; two under the same words stand one
  below the other. Typed as the JSON of one table is, `[{...}, {...}]`, in both rows of `listener_shape_eye.tsv`.
  Words the preamble or a cell prints in italics are kept as typed, `_A_`, and shown so (`groups.PREAMBLE_ITALIC`, Listener 1940); an
  underscore against a word that is no pair is refused (`preamble_italic_faults`), but single letters the page joins by printed
  ones, `X_Y_Z`, stand (`groups.PRINTED_UNDERSCORES`, Listener 4088).
  What the blogs quote of a missing one is listed by `tools/find_preambles.py`; one read by hand is a row of
  `tools/data/preambles.json` (`tools/file_preambles.py`). A row's `preambleGrants` are the least its file may hold: a later
  reading adds to the file alone (`preamble_rows.read_further`), and to take a grant back the file is edited too.
  Where the paper miscounts its own unclued lights, `tools/data/unclued_count_wrong.json`
  (`tools/unclued_miscount.py`) takes a row only if the printed solution, quoted with its page, answers
  exactly the lights with no clue, that many; the preamble stays as printed and `paperErrorNote` tells the miscount.
  A preamble that gives no count has a row too, where every answer of the printed solution is accounted for:
  its unclued lights, and on a page of `looseClues` one light for each line (`loose`).
- `preambleGrants` (puzzle level) is what the preamble lets clues leave out, one item per statement:
  `grants` (`noDefinition`, `letterStep`, `buildsEntry` (each such light's `alteration` carries `builds`: `entered`, or `beforeReversal` where the last step only turns the altered form about: Listener 2892), `partnerClue` (the clue's text also holds the clue run
  together with it, filed by the entry or clue line (`offGrid`) whose `wordplaySource` is this one, a light or a line ("1-offgrid"), or by the other answers of the same clue line (`alsoAnswers`): those words, and the stretch between them and
  this clue's last filed word, are no link words; where the preamble says each clue is two clues side by side and no entry
  files the other, the longer stretch outside this clue's own words is the partner's; where it says each clue's second line clues the next answer (Listener 1430), what stands from the second line's capital on is the partner's, filed or not; and its own definition may end mid-text; `read_preamble.py --again` adds it), `clueElsewhere` (the clue is wrongly numbered: see `definitionSource`), `clueReads` (the clue is in code or in two places: see `clue.reads`), `numeralsAsFigures` (the entry may take a `numeral` alteration step), `replacedWord` (the entry may be another whole word than the answer clued, a `replacement` step), `replacedPart` (part of the answer gives way to other letters, a `deletion` then an `insertion`), `regular` (each clue's letters, taken at one step from the first, spell its light, with nothing in the clue to say so: Listener 1644, every fifth letter; a person files it, naming every such clue by id, and `preamble_grants.regular_faults` refuses it unless every solved light of them is spelled at one shared step and no other light is), `lettersAsDigits` (every letter is entered as its digit, a `letterValue` step; one letter is one digit throughout the puzzle, unless the preamble says each letter's numerical position in the alphabet is entered: then A=1 to Z=26), `fullSquares` (squares of the grid take several letters: an item of its own, no `clues`, `count` the squares), `definitionAnywhere` (a fill's definition may sit in the middle of the clue: `definitions.definition_anywhere`), `removedWord` (the clue holds a word to take out before it is read, the annotation's `removedWord`: filed by a person where the preamble hides that it does, Listener 3366), `spareLetters` (the clue prints letters to strike out before it is read, a `hiddenLetter` of kind `spare`: filed by a person where the preamble leaves that to the solver, Listener 4268, and by code where it says so of every clue, 4189: `preamble_grants.SPARE_STATED`), `markedSquare` (one line's whole answer is marked in one square of an `openGrid`, at the number `words` give: an item of its own, filed by a person, Listener 3298), `definitionSwapped` (the clues hold one another's definitions, in pairs of one length: see `definitionSource`; filed by a person, Listener 3886), or the name of an op that needs no indicator: `anagram`, `hidden`, `reversal`, `first`, `last`, `homophone`, `deletion`, `container`, `substitution`; a preamble whose hidden word is swapped for its synonym signs `hidden` and `substitution`, times-1945; one whose clues also indicate the word removed signs `buildsEntry` and `deletion`, Listener 3207:
  the `wp` builds the entry and the removed word side by side and takes the word out, `del([vehicle]CAR + [favourite]PET, PET)` for CAR made from CARPET),
  `words` (the preamble's phrase that says so, verbatim), and the clues it covers: `clues` (entry ids,
  `across`, `down`; absent, any clue) and `count` (the most it can cover, when the preamble gives a number and
  not which). A clue line no light holds is named by its own id (`7-offgrid`), by that of a light that names it, or, on an
  `openGrid` page, by the list it is printed in: 4243's "Six across entries" are six lines under Across. `letters` on a `letterStep` says which letters, when not one. Clues a preamble lists by the labels of two diagrams (Guardian 20740: "clues (which are partial) ... 16ac(A), 17(B)") are named by code, from the entries' `label`s (`preamble_grants.listed_partial`). `[]`: read, grants nothing; absent:
  not read yet, strict. Words the code has since learnt to read by itself (`preamble_grants.with_squares_read`) are added to a stored
  reading that holds none of their kind whenever the file is written, and a file without them is refused (`preamble_grants.behind`).
  `tools/read_preamble.py` reads a new preamble or `preambleReport` before its puzzle is
  hinted, and no hint run starts on it, at home or in the cloud, until it has; a person may
  file or correct one. An annotator may not (`check_hand_filed_unchanged`). `tools/preamble_grants.py` reads it.
  On a puzzle with a `themeClue` and no preamble a person files them, in the puzzle's row of
  `tools/data/preambles.json`, and they are held tighter: `words` quotes the theme clue, `clues` names every
  clue covered by its id (never `across`, `down` or no `clues` at all), and only `noDefinition`
  is granted.
  `twoSteps`, an item of its own that a person files, is for answers altered twice before entry where only a message the clues spell
  names the steps (Listener 3519: SWINGS ENTERED AS ANAGRAMS ROUNDABOUTS BACK TO FRONT): `words` quotes that message, `chains` gives the
  steps of each way (`[["deletion", "anagram"], ["insertion", "reversal"]]`) and `count` the answers so altered, exactly. A fill gives
  the word between as `via`. `words` may quote the preamble, where it states the two steps in words no single step is read from
  (Listener 2801: "must be reduced in a logical way to fit a radial of four spaces"). A chain takes a third step only as a final
  `reversal`, where the preamble has entries run the other way (Listener 3007: "the other ten vice versa"). It is refused unless one word of each clue gives its letter of the messages (`hidden_messages.quoted_word_problems`),
  just `count` answers go by a chain, and the letters lost by some are those gained by others (`preamble_grants.two_step_faults`). The answers counted are those of every clue line, off the grid or in it (Listener 3086). Where a chain both loses and gains (`deletion` and `insertion`), each answer's letters are replaced within it and no balance across answers is asked (Listener 3017).
  `words` may instead quote the rule of entry from the puzzle's `solutionNote`, where the paper printed it only with the solution (Listener
  3769: "entered using only their odd letters and their final letter", so ONYCHIA loses letters to OYHA and gains its A again). Then every
  answer of the puzzle, altered once or twice, has to be the odd letters and the last one of its `from` (`preamble_grants.odd_then_last_faults`).
  `otherAnswer` (`"PQ"`), on an item granting `deletion`, `substitution` or both, is for clues that each lead to two answers, one of
  which has one of these letters where the other, the one entered, has another letter or none (canberra-840213: PARTISAN beside BARTISAN,
  REPLIES beside RELIES, round a light answered MIND YOUR PS AND QS). A person files it, its `clues` named by id. It is refused unless
  every covered clue prints two counts (`pairedCount`) and each hint has a `wordplay` or `alsoWordplay` that makes the answer from the other one
  by that single letter, with no indicator (`preamble_grants.other_answer_faults`); such a route's other answer need be in no word list.
- `"device": true` on an indicator-less op: stamped by code (never the annotator) where `preambleGrants` signs
  the op for that clue, or, under a `letterStep`, on a deletion taking only bare letters or a container holding
  them (`validate_shape_ops.letter_step_ops`, `letter_step_allowed`), in `wordplay` and each `alsoWordplay` route. `check_device_ops` refuses it anywhere else.
- `"device": true` (on a wordplay leaf with no clue words) says its letters come
  from a puzzle-level device that `preamble` or `themeClue` declares, not from a
  clue word: a Genius edge letter, the shared letters of an Azed collision, a
  missing Pope the theme clue names. Such a bare leaf in a charade is exempt
  from `wordplay.bareInCharade`. A clue with a `hiddenLetter` needs no marker:
  its bare letter is exempt as a whole. The marker is a claim about the
  preamble, so set it only after reading the preamble; the expression cannot
  write it, so it is added to the stored tree.
- `wordplaySource` (an entry field, `"<number>-<direction>"`) is for a puzzle whose
  preamble swaps wordplay between clues (genius-81, azed-2189): this entry's definition
  is in its own clue, its wordplay in the named entry's clue, whose clue words and
  `at` offsets the `wordplay` tree quotes; the words of that clue defining its own entry
  are left to that entry. The puzzle's `wordplaySwap.within` (`initial`, `length`, `any`)
  names the group each wordplay is found in. `puzzle_integrity` flag SWAPPED holds the
  sources to a permutation within that group. The preamble may be a `preambleReport` (genius-61).
  So too where each clue holds a one-word definition of the light at its own number but belongs as a whole to another
  (`definitions.misplaced_definitions`: Azed 1940, the across clues of Listener 3293). That is no `clueElsewhere`:
  `tools/read_preamble.py` drops that one grant from a reading and files the rest. A solve gives the light's own definition,
  from the clue at its own number, and not the longer word's.
- `definitionSource` (an entry field, `"<number>-<direction>"`) is the mirror, for a puzzle whose preamble
  puts a clue's definition in another clue while the wordplay stays at the entry's own number (Listener 2310:
  "the definition belongs to another word of the same length elsewhere in the diagram"): this entry's wordplay is
  in its own clue, its definition in the named entry's clue, whose clue words and `at` offsets the
  `definitions` quote; the words of this clue that define another entry are left to that entry (they are no
  link words). Strict by default: valid only where the preamble says a definition belongs to another word
  (`definitions.definition_elsewhere`), beside `wordplaySource` only as in the next item, and a definition takes no indicator of its
  own there. Every reader of those offsets takes the clue from `annotation.definition_clue` (`definitions.held_clues`
  yields it); the own clue's text can change without them, and an edit of the source clue places them again on write.
  The puzzle's `definitionSwap.within` (`initial`, `length`, `any`) names the group; `puzzle_integrity`
  flag SWAPPED holds the sources to a permutation within it. `tools/apply_solution.py` lets such a puzzle's fill
  state a definition printed in another clue of the same length. Where the preamble says a clue's definition and its wordplay
  are both misplaced and relate to two other entries (Listener 3105, `definitions.both_elsewhere`), an entry has both
  `definitionSource` and `wordplaySource`, naming two different clues, of any length.
  Where each definition has moved on by one ("The definition in 29 of the clues has fallen down to the next clue in that set (with 1
  following 34)", Listener 3816, `definitions.FALLEN`), the set is the 29, whose answers go in with one letter misprinted: a definition
  passes over the other clues, and the last goes round to the first. The page's order is `clueGroups`', and `definitions.fallen_faults` holds
  every `definitionSource` to the next clue of the set, the misprints to the count, and a hint of the set to a source; no `definitionSwap` is needed.
  Where the preamble only hints at it ("The clue number, its associated length, wordplay, and grid entry relate to each other throughout",
  which leaves the definition out: Listener 3886), a person files a `definitionSwapped` grant of its words, and the rule is tighter: every
  clue it covers defines the answer of another of the same length, and that one defines its own, so the clues go in pairs. A fill gives
  each light the definition as the other clue prints it, at an end of that clue; one in the light's own clue, of another length or
  in a ring of three is refused (`apply_solution.check_definitions`, `definitions.swap_pairs`), and so are such sources in the file. A light with
  no clue, or whose clue is "See preamble", is in no pair. The definitions of clueless lights that stand in the clues as extra words are
  each that clue's `removedWord`, which may be several words ("Wise old men").
  A solve's fill may name it too, beside the entry's definition (`"removedWord": "extracting"`), where the preamble says clues hold such a word:
  the definition is then judged in the clue less that word, which the clue must print whole and once.
- `clue.reads` is for a clue that is not solved from the words printed at its number: `{"text": "Measures heat", "tailAt":
  "11-across"}`. The clue's `text` stays as printed, `reads.text` is the clue as it is solved, and the hints quote that. It is
  used in three ways, and each is proved from the print (`tools/clue_reads.py`). In code (Listener 1503): the puzzle's
  `clueCode` is the code word, and `reads.text` put into the code gives the printed letters exactly (a note "(anag.)" that the
  page prints in clear after a coded clue ends both); where one rule changes each
  letter for another (Listener 3622) it is the letter, or group of letters (Listener 756), each is printed as, `{"A": "X", "B": "CH"}`, and two clues or more read by it. Where the page uses
  several ciphers (Listener 3302), `clueCode` is a list of such maps: each clue with `reads` is printed by exactly one of them, each prints two clues or more and
  no two letters alike, and where the preamble says "Each cipher has been used on the same number of clues" they do, the clues in clear
  counted as another where it says one cipher leaves every letter unchanged. In two places (Listener
  779): the second part is printed at the end of the clue at `tailAt`, in the same list, each part is used once, and nothing
  printed is left over; a cut may fall inside a word ("Medes" and "Roley" are Medley and Roes). Rotated (Listener
  4243, "has had its words cyclically rotated", which the grant's `words` say): the printed words begun at another of them, with no `clueCode`
  or `tailAt`; only this way may a loose clue line (`offGrid`) read otherwise. Torn (Listener 1741, "bring part of each clue into juxtaposition with part of another",
  which the grant's `words` say): the light's `lines` names two loose lines, and `reads` is a start or end of one, then a start or end of the
  other, each part counted the light's length by its line's number for it (the first number a start, the second an end); each line is
  its start, one light's, and its end, another's. Valid only where
  `preambleGrants` gives the clue `clueReads`. The app lists the clue as printed, and each hint that quotes it shows
  what it reads as and how. A fill gives `"reads"` beside the answer, and `"clueCode"` beside the entries;
  `tools/apply_solution.py` works out `tailAt`. Its tag is `coded-clues`.
- `wordplaySource` and `definitionSource` naming the same entry: this entry's whole clue is printed at that entry's
  number, in a puzzle whose preamble says clues are wrongly numbered (Listener 1470, 1591, 1694: "All clues to words of six and
  seven letters are wrongly numbered"). Each `clue` stays stored where it was printed. Valid only where `preambleGrants`
  gives both entries `clueElsewhere`, with that clue's own letter count, and each printed clue is one answer's
  (`preamble_grants.clue_source_problems`, held by the validator and by `puzzle_integrity` flag SWAPPED); no
  `wordplaySwap` or `definitionSwap` goes with it. A reader takes such an entry through `annotation.as_read` (or the
  puzzle through `puzzle_as_read`), which hands it the clue it is solved from. `tools/apply_solution.py` lets a fill state a
  definition found at an end of any covered clue of that letter count, no two answers taking one clue; the count of an entry
  altered before it goes in is that of the answer it was made from (Listener 2386, 2227). Where the preamble says the misplaced clues print
  the wrong length as well (Listener 4078: "at the wrong number, and with the wrong entry length"), the count has to differ from the answer's
  instead (`preamble_grants.lengths_wrong`); without such words it has to be the answer's.
  Where the printed solution lists which clue each such light answers (Listener 2644: "Other lights were clued as follows: 1 7D; 7 4D"),
  `hand_answers.py --grids --sources` files both fields with the answers, so each clue has its own answer and not the one entered at its number.
- `"definedByPreamble": true` replaces `definitions` on an answer the preamble
  (or the theme clue) defines and the clue does not. It is valid only where `preambleGrants` gives
  the clue `noDefinition`, and never beside `definitions`. One kind of clue needs no grant: one that gives no words to
  work (`preamble_grants.pointed_at`, the one test of it). It is a clue whose whole text only points at the preamble
  ("See preamble", "See introduction (two words)"), or says only that it is unclued ("Unclued", in the grid or on a line off it), in a puzzle that holds one; or, in a puzzle with a preamble or a
  `themeClue`, one that prints its length alone ("(four words)"), or is "See N" at the light that is the `themeClue` or
  prints its length alone. The paper prints nothing else for that light, so its annotation may also leave out `wordplay`
  (no `type`, no `blocks`), and `explanation.definitionFit`, then required, says what the preamble or the theme clue's
  answer says of the light; an `alteration` on the entry says what the grid leaves out. A run's note that withholds such
  a clue for having no clue is refused (`validate_annotations.withheld_pointers`).
- `"wordplayOnly": true` replaces `definitions` on a clue with no defining word
  at all (old Times clues: "Charles X" = CHAS + TEN). The validator accepts it
  only with no `definitions` and when the wordplay's leaves and indicators
  account for every word of the clue (no link words, no unused words).
  Which papers and years may use it, and which only on a bare labelled anagram ("Attunes (anag.)" = TETANUS):
  `docs/STYLE_PROFILES.md` 4.3. `tools/label_anagram_hints.py` writes the hint of a withheld one of those.
- `"seeClue": "<number>-<direction>"` (`"10-across"`) is the whole annotation of a light
  whose clue is a bare "See N" and whose answer is clued by the words of another clue
  that names it ("He practises multiple 15"). It is stamped by `tools/see_clue.py`, never
  by the annotator, and nothing else is stored beside it. The validator re-derives the
  source (one clued light at N whose clue writes this light's number, neither of them in a
  linked answer) and refuses a stamp that no longer holds; the page shows the source's
  printed words with the number marked, never its answer.
- `themeClue` (puzzle level) is the id of the entry whose clue states the
  theme, `"30-across"`, on a themed puzzle that puts its gimmick in a clue
  and prints no preamble (nation-3337's 30-across: five Across answers start
  with a fish their wordplay omits). Someone sets it by hand at filing or
  review, after reading the puzzle. The annotator sees it and may not set,
  change or drop it: apply_annotations refuses the key and
  `check_hand_filed_unchanged` refuses a file whose value differs from HEAD's.
  It counts as a preamble in three rules only. A block with no `clueFragment`,
  letters the theme supplies, is allowed, and that clue is their source. A clue that gives no words to work is
  `definedByPreamble` with no wordplay (see that key). And `preambleGrants` may quote it, so the clues they name
  may be `definedByPreamble`; the `themeClue` alone leaves every clue with words needing its definition. Such a puzzle never
  takes `awaitsPreamble`: a run refused for a missing grant is parked on its inputs,
  which filing the grant changes.
  `puzzle_integrity.check_theme_clue` requires an entry of the puzzle with
  clue text. A light that prints its length alone is one where its answer states the theme (listener-3609's 2-down). A clues-only record may carry it under the id its printed
  number will take, and `clues_only.promote` copies it onto the grid puzzle.
  Filing it changes the puzzle's failed-inputs hash, so a withdrawn annotate
  run is due again.
- A barred book's clues-only record keeps each clue's printed `number`, on every clue, and its true size:
  `clues_only._barred_book_build` works its one grid out from the numbers, the counts and the letters entered.
  A list without them has no builder. `clues_only.WHOLE_BARRED` names a list whose page proves no clue is lost.
  `unnumbered: true` says the page also draws one light with neither number nor clue: the fill gives its answer as
  `"unnumbered"`, and the puzzle filed holds it in `unclued` and `unnumberedRuns` (book-31013's ONLDBROWN).
  Where the page's own `bars` are on the record, its `unnumberedRuns` says where each light with neither stands, any number
  of them, the numbering leaves them out, and the fill's `"unnumbered"` is a list of their answers in that order
  (ten of book-31003's twelve ten-letter words; the two that start in a numbered square have that number, so they are on the list). A numbered light the setter left unclued is on the list as "See preamble".
- `group` on a clues-only light names a linked answer's lights as its printed number does ("2, 31"), where each other
  light has a clue of its own. The grid puzzle's leader then has that `group` and `selfClued` (`clues_only._own_tails`).
- `clues.diagonal` on a blocked book's clues-only record is the list the page heads DIAGONAL (book-9033), each light with its
  printed `number`. The grid puzzle has it as a `lightPaths` `line` light with its `cells`, under the direction its number
  has free, and `clueGroups` has the three lists (`clues_only._with_diagonals`).
- `numberedLists` on a clues-only record is a book page of one barred grid with no black square that numbers its across list
  and its down list each from 1, the down lights in no order of their own (book-9037, whose down 7 goes with across 7). The
  across answers fill the rows in turn, the down answers have one way into the columns, and that gives the bars; the puzzle
  filed has each list's `numbers` where they do not go by its lines (`clues_only._lists_build`, `numbered_lists.fitted`).
- `grid` (clues-only records only) is the blank diagram a jigsaw's paper printed,
  rows of `.` and `#`; `bars` on such a record is a barred diagram's, as on a grid
  puzzle (an Azed Jigsaw). A printed count the grid's light lengths prove misprinted
  (`clues_only.misprinted_counts`) stays as printed: the answer is placed by the lights left
  over, and `source_rows.jigsaw_misprints` excuses that light's count.
  `clues_only.fit_jigsaw` places the solved answers on it and
  refuses them unless they fill it one way; an answer no one light takes is cut between two lights
  or more (`jigsaw_fit.fit_grid`'s `deep`). On a grid that reads the same across and down
  swapped, a fill and its mirror count as one: the alphabetically earlier across answers are
  filed and the puzzle carries `mirrorFill`, since which way the paper printed it was not
  read. A clue of a lettered jigsaw keeps its
  label, `(A) `, which is no part of its definition or wordplay.
- `paperErrorNote` (puzzle level) is our words for something the paper got wrong: a
  bar misprinted, another puzzle's grid, a count its preamble miscounts. The solver
  and the static page show it under the preamble, marked as ours, and a hint or solve
  run is told it is a fact about the puzzle, not an instruction of the paper's. It is
  not a preamble: it grants nothing, ends no `awaitsPreamble`, and the `preamble`
  stays as printed. `write_puzzle_file` sets it from `tools/paper_notes.py` (a row of
  `tools/data/paper_error_notes.json`, `{"<id>": "<note>"}`, or the sentence a row of
  `unclued_count_wrong.json` makes), so a filer passes nothing: add the row before
  filing.
- `preambleReport` (puzzle level) is the special instructions of a puzzle whose
  printed wording we do not hold, in our own words: `{"from": "blog", "text", "url"}`
  (as a solver's blog describes them; the page credits and links the post) or
  `{"from": "answers", "text"}` (worked out from the clues, answers and grid). The
  page and the hint run are both told it is not the printed wording. It is filed by
  hand (a row of `tools/data/preambles.json`), stands where `preamble` does (it ends
  `awaitsPreamble`, is read for `preambleGrants`, whose `words` quote its `text`),
  and a `preamble` filed later replaces it. Where the paper's `preamble` is held and leaves a rule for the solver to find, a report
  with `"beside": true` stays with it and says that rule (Listener 2817: every N, E, S and W goes, as its theme POINTLESSNESS
  says); code and the hint run read it after the preamble, and the page does not show it above the clues. A quotation of the printed instructions
  is a `preamble`, not a report.
- Hidden-letter devices (`tools/hidden_messages.py`). An annotation's
  `hiddenLetter` is the letter its clue gives to a device the preamble
  describes: `{"kind": "extra" | "omitted" | "misprint" | "clue" | "added" | "spare", "letter"}`
  (`added`: a letter the preamble has the solver add to the printed clue, Azed 2250; no
  block or clue word shows it, so only the message checks it),
  plus `printed` and `at` for a misprint (the wrong letter the clue prints and
  its code-point offset in `clue.text`; `letter` is the correct one) and `at`
  for a letter read off the clue. An `extra` `letter` may be several letters when the
  preamble's surplus is a whole name (ETA, a Greek letter): the blocks then hold
  exactly those letters beyond the answer's, and a message reads the name whole. A `spare` `letter` is one or more letters the clue
  prints together at `at` that the preamble has the solver strike out before reading it ("each contain a pair of redundant
  letters", Listener 3218: "I ride and run" is read "I de and run"). The hint quotes the clue as printed, a leaf that holds the
  run gives its letters without it (`ride` gives DE), and the validator judges the definition and wordplay on the text left
  (`hidden_messages.leftover`). It needs a preamble that says so and a message of kind `spare`, which the runs of the
  clues hinted so far must fit in order; where the preamble has only "the first letter removed from each clue" read (Listener 4189), the
  message has `initial: true` and takes the first letter of each run. An extra letter is in the blocks and not the
  answer; an omitted one is in the answer and not the blocks, or supplied by a
  block with no `clueFragment`. The puzzle's `messages` lists each phrase the
  letters spell: `{"text": "SUM TO FINAL", "kind": "omitted", "direction":
  "across", "order": "clues", "placement": "belowGrid"}`. `order` is `clues`
  (across by number, then down) or `unordered`; `from` ("25-down") is the clue the first letter comes from, where the letters
  are read round from a later clue than the first (Listener 3404); `direction` is absent when both
  directions spell it; `printed: true` reads a misprint's wrong letters;
  `nth` (kind `alteration`) reads the first (1) or second (2) of each answer's two misprints (Listener 3571);
  `each: true` (kind `alteration`) reads every letter of an answer changed in more than one square, where the preamble says that letters clash (Listener 4181);
  `last: true` (kind `clue`) reads the last letter of the word that the `hiddenLetter` begins (Listener 3519), and `fourth: true` its fourth (Listener 3911);
  `placement` is absent when the preamble only asks that it be read. `kind` is a list
  when the phrase reads clues of different devices (`["added", "spare", "misprint"]`, Listener 4180: a letter left out
  of the clue, one too many, one for another); each misprint then gives both its letters, either first. A message
  of `kind` `alteration` (`unordered`, or `clues`) reads the letters a preamble moves
  between entries: the one letter each `alteration` drops (once, or wherever it occurs in the answer), gains or substitutes in
  (same length: the letter entered, or with `correct: true` the one it replaced: answers
  entered with a misprint whose correct letters spell the phrase, Listener 2794; with `both: true` both of them, either
  first, where the preamble says that the pairs of letters are read, Listener 3681) against its
  solution, and a square altered in both its answers gives one letter, or one for each answer where only so are there as many as `text` has
  (Listener 3816); no clue carries a `hiddenLetter`. The
  validator checks every letter against its clue and, once every clue a message
  reads is annotated, that they spell `text`. A preamble that names such a
  device on an annotated puzzle with no `messages` is counted by the ratchet
  under `messages`, unless no phrase can be read off its clues (`hidden_messages.names_no_message`: several
  letters a clue, or a granted letter step, and no word that they spell; or letters interpolated into answers
  before entry and only marked in the grid, Listener 3820).
- `clue` is the clue as printed, in one object:
  - `text`: the printed words, without the enumeration ("Moscow politician
    revolting in style", "See 21"). Offsets into it (`italics`, a definition's
    `at`) count Unicode code points.
  - `enumeration`: the printed letter counts without the brackets, "4,9,6",
    "2-3", "1'5", "6 and 5"; absent when the clue prints none (about 9,500,
    mostly "See 21" continuations). One mark stands between two counts, with
    one exception: a dash printed directly after a comma is kept, "6,-3" for
    nation-274's "6,—3", and the comma is its word break. Any other doubled
    mark ("6--3", "6-,3", "6,,3") is refused. `text + " (" + enumeration + ")"` is the
    printed line. It is stored rather than rebuilt from `separators`: a linked
    answer's leader prints the whole group's count, and some prints say what
    separators cannot. A count the paper itself printed wrong stays as
    printed ("0,11" over RHODE ISLAND); `source_rows.PRINTED_COUNT_WRONG`
    names it with the count the answer reads by (a row's printed count of
    none: the paper printed none, and none is filed), every write lays the
    `separators` out from that one, and `puzzle_integrity` holds the file to
    the row.
  - `pairedCount: true` with no `enumeration`: the brackets close the clue's `text` as printed, for they are no length
    of its one answer: both answers' counts, a digit total (Listener 3652), or how often its letter is used
    (Listener 1308, `tools/letter_uses.py`: a letter used 4 times has 4 clues marked "(4)",
    and where each word gives one letter to one square, the words and the squares have to pair off by those numbers),
  - `separators`: the marks inside this light's answer, in order, as
    `{"at", "mark"}`. `at` counts this light's answer letters before the mark,
    not clue characters. Each light of a linked answer carries the marks inside
    it, and a mark at `length` falls between it and the group's next light:
    (4,9,6) above gives VERY `at` 4 and IMPORTANTPERSON `at` 9. The mark is
    `","` for a word break or `"-"` for a hyphen, rarely `"'"`, `"."`, `"/"`,
    `":"`, `";"` or `"and"`.
  - `italics`: spans of `text` printed in italics, `{"at", "length"}`.
  - `bold: true`: the page prints the whole clue in bold type, which the preamble may give a meaning to (Listener 1504's
    sixteen are "hints rather than definitions"). The app and the page show it bold, and the solver's packet says so.
  - `countNote`: a note of the editor's that the page prints in square brackets after the clue's count, brackets and all
    (Listener 1103's "It is twice ——. (5) [Shortest spelling.]": `"countNote": "[Shortest spelling.]"`). It is no word of
    the clue (`tools/count_notes.py`); the app and the page show it after the count, and the solver's packet tells it. A
    bracket on a clue that prints no count, or before the count, is the clue's own words.
  - `breaks`: where the lines of a clue set as verse end, offsets into `text`: `[16, 42]` is one line end at the space at
    16 and, in a text 42 long, one after the whole clue and its count. The same offset twice is an empty line after it.
  - `printedRepeat: true`: the words this clue shares with another light's are
    printed on both, so the pair is not taken for one clue read onto two
    lights: two readings and a look at the page, or a typed list where each
    has a line of its own (`file_typed_pages.printed_repeats`).
  - `printedReference: true`: the numbers and brackets inside this typed clue
    are its own words ("Tenant of No. 10"), not a neighbour's line run in.
  - `typeMark`: the mark the page prints at the clue's number to say what type
    of clue it is, where the preamble names several (Azed 2064's "DLM 11", a
    definition and letter mixture: `"typeMark": "DLM"`). Every clue with words
    has one or none has, a `looseClues` line included (`- [11/30] <RL> the clue (5, 5)`
    in `<id>.loose`), and the preamble names each. The app shows it before the clue's words.
  - `missing: true`: the paper printed no words (no `text`; an `enumeration`
    may still be there), with an optional `missingNote`. A blank clue is kept as
    printed, never filled in: it can be the setter's joke (cryptic-30098
    12-across is `{"missing": true, …}` because the answer is NOONDAY and the
    clue number is 12).
  - `unsourced: true`, beside `missing`: the paper printed a clue here and no
    copy we hold has its words. The entry has no `solution` either; nothing is
    guessed. It is set by hand only (`_unsourced` in
    `tools/data/blog_answers.json`), and a wordless light nobody marked is
    refused. The site says we do not have the clue, the puzzle counts as not
    fully answered, and it is hinted round the light. Typing the words in later
    drops the mark.
  - `unprinted: true`, beside `missing`: a person has looked at the page and it
    prints no clue for this light (Listener 381's 30 and 40 across and 21 down,
    which other clues use). On a scanned puzzle a plain `missing` may be a clue
    the OCR lost, so a hint run is asked to find it; a light marked `unprinted`
    is never asked for. It takes no `text`, `redacted` or `unsourced`, and
    typing words in drops the mark.
- **An absent key means empty.** An un-annotated entry has no `annotation` key
  at all. The app then badges the puzzle `hints via <blog>` and builds a short
  ladder from what a solving blog's write-up marks on that clue
  (`tools/data/blog_facts/`), or, where no blog marked anything, badges it
  `answers only` and shows no ladder.
  `clue.separators` works the same way: it is present only when the paper
  marks a break inside the answer, and so does every other key: no value in a
  puzzle file is `null`, `""`, `[]` or `{}` (but `preambleGrants: []` and a loose light's `lines: []`), and a flag is
  written only when true. Every entry has a `clue`; a blank one is `{"missing": true}`. A
  puzzle whose paper names no setter
  (the Times, the Telegraph, Metro) has no `setter` key.
- **The shape is a schema.** `tools/data/puzzle.schema.json` (JSON Schema
  2020-12) lists every key, its type and the closed lists it draws from.
  Every write prunes empty values and refuses what breaks the schema, the
  validator reports it, and CI checks every puzzle with
  `python3 tools/puzzle_schema.py`. A new key also needs a line in `KEY_TAGS`
  (`tools/puzzle_tags.py`): the feature tag the search and /showcase/ name it
  by, or why it has none.
- **The entries are the grid, plus two optional keys.** A square is white when
  an entry covers it or an `unclued` light lists it. An unclued light, such as a
  shaded quotation running round a ring, lists its `cells` in reading order with
  its `solution` (and optionally an `enumeration` and a `note`); the app shows it
  shaded (not on a `board`) and lists it under Unclued. Item k is `"k-unclued"` in a fill, which gives its letters when the solver has
  worked them out (`apply_solution.check_unclued` holds them to the crossings). A light of one square is a square the page
  boxes in on all four sides, in no entry (`tools/data/listener_boxed_eye.tsv`); a
  light none of whose squares is in an entry is drawn unshaded, and shaded only
  where `marked` says so. `printed` holds the letters the setter
  printed in the grid as `{x, y, letter}` (a figure in a puzzle with `digits`: the two powers Listener 3727 prints in the
  row its preamble has the solver complete); the app fills them in and locks them. A `letter` of several
  letters is a square printed with them all, which `fullSquares` lists with the same.
  Both must agree with the crossing entries' solutions
  (`tools/puzzle_integrity.py` `check_extra_cells`).
- `marked` lists the squares `{x, y}` the paper marks, each once; the app
  and its print view draw them. With none of the keys below the square is printed
  outlined or heavily ruled: `{"x": 0, "y": 0}`. `text` is what is
  printed inside it, one to five characters (an asterisk, a letter naming the square, "162½"; never four letters running), or up to three short things with a
  space between ("1 1̲", the numbers of two lists, Listener 2407):
  `{"x": 1, "y": 0, "text": "*"}`. It is never an answer letter; answers come only
  from entries, and a letter the setter gives the solver is `printed`.
  A square with `text` may be in no light, where bars or the grid's edge shut it in on
  all four sides (`shut_in`): it is drawn white and nothing is typed in it.
  A square of `blank`'s `s` area may be listed to say it is printed shaded
  (`shaded` alone, `blank_shaded`).
  So may a `shaded` square that a light goes round, on a page whose lights print no number of theirs (`startHidden` `squares` `"light"`, Listener 1405):
  it is drawn shaded and nothing is typed in it. Where the preamble has the words go "clockwise round the shaded squares", each light's
  middle is a shaded square and no other square is one (`ring_lights.shaded_faults`).
  `shaded: true` is a square printed shaded: `{"x": 2, "y": 0, "shaded": true}`.
  `"shaded": "unsure"` is one that may be shaded, where our picture of the page is too poor to say (Listener 3499): the app
  stripes it and says so. A reader types it `12 shaded?` in `tools/data/listener_marks_eye.tsv`, and a square one reader is
  unsure of and the other has shaded or plain is unsure.
  `stroke` is a line printed across a square, written as the
  character it looks like: `{"x": 3, "y": 3, "stroke": "\\"}` runs top left to
  bottom right, `"/"` bottom left to top right, `"|"` upright through the middle and `"-"` level through it. `circle: true` is a circle printed in
  the square: `{"x": 4, "y": 0, "circle": true}`. `split: true` beside a `stroke` is a square the page prints parted in two halves that
  take a letter each (Listeners 2584, 2840): the app shows two letters typed there one in each half, the first in the half on the left or the upper one, and
  where the `fullSquares` grant is read a complete fill files as `fullSquares` those where its answers differ, and is refused if they differ anywhere else. It is typed
  `12 stroke / split` (`12 stroke | split`, `13 stroke - split`) in `tools/data/listener_marks_eye.tsv`. Squares the page only speaks of, and prints whole, are `fullSquares` alone.
  `dots` is a small solid dot printed in a corner of the square, about one of its lights: `"across"` at the top right, `"down"` at the bottom left, or
  `["across", "down"]`, both (Listener 1917; the preamble says what they mean). `{"x": 2, "y": 0, "dots": ["across"]}` is typed `3 dot across` in that file, and
  `3 dot down` and `3 dot across down` the others. The square is in a light that way, and prints no `text`, whose corner is the same. A square may have more than one of
  these keys, and is then not outlined. All of these are white squares. A black
  square with something printed in it (an arrow in a corner) says so with
  `black: true`, always has a `text` and is never `shaded`, stroked, circled or dotted:
  `{"x": 0, "y": 0, "text": "↘", "black": true}`. Headings that name zones
  of the grid have no key: they go in the `preamble` as printed.
- `clueGroups` is the page's own headings over its clues, where they are not a
  plain Across and Down, in the page's order: `[{"heading": "THEMATIC ACROSS",
  "lights": ["11-across", "13-across"]}, ...]`. Every light is in one group, once
  (`tools/puzzle_integrity.py` `check_clue_groups`). The clue list, the print view and
  Tab follow that order; groups of down lights alone at the end stand in the
  second column. A label printed across both clue columns is a group with `"across": true`, first where it stands above them and
  last where it stands below: `{"heading": "Anag. 21", "across": true}`, with `lights` for any clues printed under it. A label that
  belongs to one clue, and so stands by its number ("Anag. 21" for the clue of light 21), is that entry's `label` instead.
  A footnote to the clues ("** Two words. *** Three words.") ends the `preamble`, and the stars it explains are in the clues' labels
  (`"21.**"`, `"**21"`). `foot` is a line the page prints under a group's last clue, for that group ("Coded words (2) TATH...", Listener
  3206). A first group with no `heading` holds the clues printed before any; alone, it is a page with no headings
  whose clues stand in another order than by number, or in one numbered list with no Across or Down (Listener 3816). A later group
  with none says `"gap": true`: the page sets its clues apart from the ones before by a space alone (Listener 3224's sets of
  four). A reader types `# [gap]` for the space. `"renumbered": true` is a later group whose clues count from 1 again: every
  light's printed number is then its `label`, `number` being its place on the page (Listener 1852). The filer writes it from two agreeing rows of
  `tools/data/listener_headings_eye.tsv` whose text is `HEADING: 11, 13; HEADING:
  1, 9, 26d` (`a` or `d` where a number starts both, unless the heading says
  ACROSS or DOWN); headings with no clue numbers go in the `preamble`. A text that starts with `[` is the groups as JSON,
  `[{"heading": ..., "lights": "1, 2, 3", "foot": ...}]`, for a heading or a foot with a colon or a semicolon in it (Listener 1652).
- `quotedLights`: `true` where the clues are quotations with words left out (Listener 705; `tools/quoted_lights.py`): a `looseClues`
  page whose every line is `noAnswer`, under the letters of the down lights that hold its poet's name ("F.-R."), and whose text has the
  numbers of the across lights that are its missing words ("Such 28s and objects"). Each light's clue is the `lines` that name it, and a
  square where a light starts each way prints both names, "A 1" (`squareLabels`; tools/lettered.py NUMBERED).
- `runningClues`: `true` where the page prints its clues one after another as one text, a story or a poem, not as a
  list. Each clue is its light's own, as ever; their order is `clueGroups`', or by number where there is none. A text
  that does not say where one clue ends and the next begins is a `looseClues` puzzle whose lines are all `noAnswer`, a
  line a paragraph, and every light `"lines": []` (Listeners 1196, 1114). A light at no printed number is `unnumbered`
  there, and a printed number no light starts at is one of the `oneSquareLights`, cited bare or with its way ("34D", Listener 276). A light the text only ever cites "B",
  "U" or "rev" is entered that way, its squares in `cells` (`tools/story_clues.py`, Listeners 761, 1286). The app sets the clues so, each still a tap of its own.
- `dotted` is a dotted line the paper prints to divide the grid's areas, in the
  form of `bars` (a string per row; `r`, `b`, `+`, `.`). It is drawn and nothing
  else: it parts no lights, and nothing that finds or numbers lights reads it. An
  edge that is a bar is in `bars` alone, and a dotted edge lies between two white
  squares (`tools/puzzle_integrity.py` `dotted_faults`).
- `dashedBars` is which bars of `bars` the paper prints dashed where the rest are solid (Listener 1713), in the same form. They
  bound lights as any bar does and stay in `bars`; the key says how they are drawn, for a preamble that speaks of them
  (`dashed_faults`). Typed as the JSON rows in `listener_shape_eye.tsv`, two readers alike. A dashed or dotted line that parts no lights is `dotted`
  or `drawn`, and bars the solver may add are `barsToAdd`.
- `unruled` is the lines of a grid of squares that the paper leaves out, where it rules only round blocks of squares
  (Listeners 1800, 1953), in the form of `bars`: `r` for no line on the square's right, `b` for none below, `+` for
  neither. Two white squares lie either side, and the line is no bar or dotted one. `"unruled": "crosses"` is a grid
  with no line inside its frame, only a small cross where four squares meet (Listener 1569). Like `dotted` it is drawn
  and nothing else (`tools/puzzle_integrity.py` `unruled_faults`), and two agreeing rows of `listener_shape_eye.tsv` file it.
- `blank` is an area in no light that the paper prints white: a string per row, `o` for a cell of an area with no squares
  in it, `s` for a square of one printed as ordinary squares with their thin lines (Listener 397's middle five by five, shut off by
  a thick bar), `.` for any other. The grid holds those cells black, so no light or letter is in them and no check asks for their
  clues; they are drawn white, with lines between the `s` squares alone, and the area's edge drawn (`blank_faults`).
  An `s` square the page prints shaded, as a chessboard's dark squares are whether a man reaches them or not (Listener 3486),
  is also in `marked` with `shaded` (`true` or `unsure`) and nothing else, and the app draws it as any shaded square. No
  other mark lies on an `s` square, and none at all on an `o` cell.
  Readers type them `#` in `<id>.grid`, with no bar against them, and two rows of
  `tools/data/listener_shape_eye.tsv` give the area. Where the preamble has the solver put letters there, they are `unclued` instead.
  The bars make runs of holes inside a grid (Listener 4038): laying `blank` takes its squares out of `unclued` and
  `unnumberedRuns` (`file_typed_pages.off_blank`).
- `board` is the shape of a grid that is no rectangle of squares. Rows, columns, entries, `bars` and answers stay as in
  any puzzle; only the drawing and the arrow keys follow the shape (`web/app/board.js`). It goes with `lightPaths: line`
  and `squareLabels`, which hold the printed numbers (`puzzle_integrity.board_faults`). `tools/file_typed_pages.py --boards` files a typed page
  with a round grid, or one of hexagons or triangles. On a `hex` board whose numbered squares are boxes barred off from
  every square beside them (Listener 2917), those take no letter: a light holds the squares its words fill, passing over any
  barred off from both its neighbours on the line, and is named by the numbers in the boxes beyond its ends. Two agreeing readings of the grid, its bars, black squares and marked squares, go in
  `tools/data/listener_boards_eye.tsv`.
  - `{"shape": "diamond"}`: the grid stood on its first corner (Listener 3290). Across lights run down to the right,
    down lights down to the left, and the numbers run 1, 2, 3 ... line by line down the page.
  - `{"shape": "round", "rings": [48, 24], "sectors": ["Goat", ...]}`: row 0 is the outer ring, column 0 the first
    segment clockwise from the top, a radial light runs down (Listeners 3256, 3267). `rings`, the squares of each ring,
    is there where inner rings have fewer: a square several columns wide is held at its first column, and a radial
    light through it lists its `cells`. `"centre": {"deep": 1, "fill": "black"}` is what the paper has inside the innermost
    ring: its radius in rings (0: the innermost squares meet at a point, Listener 1241) and `fill`, `black`, `grey` or `hatched`,
    absent where it is white. Without `centre` the app leaves as much room as the letters need. `"sides": 12` prints each ring line
    straight from spoke to spoke, the first spoke at the top (Listener 3460); every count of `rings` is a multiple of it. A square of
    a ring that is in no light is black. `sectors` is the names printed round the rim. `"arrow": true` prints an arrow outside
    the rim over the first segment, which then stands in the middle at the top (Listener 1556). A ring no clue names is in `unclued`, and one that holds several clued words is an open `chain`.
    `"spiral": true` is a page whose rings are one spiral, as the groove of a record (Listeners 2892, 3055): the last square of each ring
    runs on into the first of the ring inside it, the rows end to end are one line of squares from the outside in, and a light that
    goes on over the top lists its `cells`. Its seen row has `numbers` and `bars` as any barred round grid, a bar before segment 1 being the end of
    the ring outside it, and no `black`, `turned`, `sides`, `wraps` or `sectors`. In the numbered grid of any round page a black square ends the light
    round its ring as a bar does (Listener 3018). A clue typed `13e` is clue 13: the letter is that of the light that says how its word goes in (Listener 3055).
    Where the lines of the rings do not meet, `"turned": [0, 1, 0, 2]` is how many columns past the top each ring's first line
    stands: with `rings` [16, 8] and `turned` [0, 1] the inner squares are held at 1, 3 ... 15, that at 15 running over the top.
    Where a line cuts some squares of a ring in two, `"halved": [[12, 2], [26, 2]]` names them, [column, ring] of where each whole square
    begins, and each half is a square held at its own first column: a ring of 15 with two cut has 17 (Listener 3689). Its seen row has
    `"cut": {"2": [13, 27]}`, the segments from 1 as in its `bars` (`ring_lights.halved_faults`).
    A ring may be cut finer than the one outside it (Listener 3656's [26, 26, 13, 13, 26, 26]): of two neighbours one count is a
    whole share of the other. A light round a ring runs clockwise, or anticlockwise from end to end where the page says so
    (Listener 3672), its `cells` in the order it reads. A radius may have the `label` its clue prints, `"3R"`, `"3*"` or `"3R*"`,
    the grid having the number alone (Listener 1037), and rings named by letters or roman numerals have those as `label` beside
    plain numbered radii (Listener 2670). Where the radii of a segment are clued together, they are `unnumbered` and the clues
    loose lines labelled with the segment; a radius more than the lines answer is one the preamble counts as unclued (Listener 3731).
    `"wraps": true` is a page whose radii run on from the innermost ring to the outermost ("the five spaces must be considered
    continuous", Listener 1125): such a light has its `cells`, and the words clued one after another round a ring have their
    place in it as `label` ("1a", "A i"), the letter printed where the first begins being a `marked` square's `text`.
    `"numberRing": true` is one more ring printed outside row 0, whose squares take the number of the clue answered under each
    (Listener 4218). It is no row of the grid: every light is an `unnumbered` radius for the solver to find the line of, the
    lines are labelled 1, 2, 3 ..., and the app has a box at each square of the ring, filled once its light is right
    (`puzzle_integrity.number_ring_faults`). `drawn` points are [columns clockwise from the top, rings in from row 0's outer
    edge], so a dot on the hub at the top of six rings is `[0, 6]`; the `numberRing` is from -1 to 0. A page of radii alone needs
    no share of checked squares: its circles check it.
    Where an unbarred ring holds words each clued by the sector it begins in (Listener 2692, "answers beginning in the
    indicated sectors"), the seen row's `openRings` names the ring's heading (`{"1": "RING 2"}`, rings in from 0) and each
    reader types its clues as `ring<n>-<sector>`, `n` as the page numbers the rings: the ring is an open `chain`, and the
    clues loose lines (`looseClues`) labelled by their sectors, so two rings may clue a word from one sector.
    Where a ring's words, bar to bar, are clued with no number under a heading of their own (Listener 3954, "ROTARY"), the
    seen row names the ring in `looseRings`: the words are `unnumbered` lights and the clues loose lines (`looseClues`).
    `inserted` 26 beside it is a page whose clues 1 to 26 are for those words in no order, each clue a word one letter short of its light
    (Listeners 1268 and 1732, whose `dots` stand where the letters go in): loose lines that keep their numbers, the radii in `lights`.
    An answer the solver may have to enter outwards or anticlockwise (Listeners 4126, 4188, 4218, 4221) needs no `openGrid`: its
    light is filed as any other, inwards or clockwise, which says nothing of the answer, and a solved one entered the other way
    has the `alteration` op `reversal`. A whole ring in `unclued` has its `solution` clockwise, whichever way it reads.
  - `{"shape": "hex"}`: six-sided squares (Listener 2379). Each row stands half a square further right than the one
    above, so (x, y) is beside (x, y-1), (x+1, y-1), (x+1, y), (x, y+1), (x-1, y+1) and (x-1, y). Squares of the
    rectangle that are not on the paper are `o` in `blank`; any other square in no light is black, or holds the
    number of a `startHidden` light. `"columns": true` stands the squares in upright columns: (x, y+1) is straight below
    and (x+1, y) half a square lower to the right.
    `"third": "Up"` is a page with a third list of lights beside Across and Down, each going from (x, y) to (x+1, y-1) (book-9034, where
    16 starts a light each way). Such a light has its `cells`, the `label` `"9 Up"`, the `direction` `"down"` and a `number` of ours
    after the last printed one, in the order of its list, as a cube's through light has; `clueGroups` has the three lists. Every run
    of two squares or more, each way, is a light (`tools/third_way.py`). A book's clues-only record of one has the same `board`, its
    `grid` (`o` for a square not on the paper), its third list as `clues.up` and the printed `number` of every clue; its fill has an
    `"up"` list too.
  - `{"shape": "triangle"}`: the same net, `columns` too, for a grid of triangles (Listener 2295). A square with (x-y)
    divisible by 3 is a corner where six triangles meet: a circle where it has a number, else `blank`. Every other
    square is the triangle between the three corners beside it.
  - `{"shape": "octagon"}`: octagons and small squares by turns along each row and column (Listener 4217), the top left one an
    octagon, or with `"squareFirst": true` a small square. An octagon touches the eight about it, a small square only the four
    octagons at its sides, so no line leaves it aslant. No bars. Filed with `--lists` from two `board` rows of
    `tools/data/listener_shape_eye.tsv`, `.grid` and `.numbers` typed as for squares.
  - `"bars": [[x, y, u, v], ...]` on either, and on `tiles`, is the thick lines, each the side two squares share.
  - On `tiles`, an `unclued` light goes from side to side, but for every numbered square in order (Listener 1353) and for the page's `shaded` areas
    where the preamble has them "read downwards, taking them in clockwise order round the grid" (Listener 2766, `tiles.shaded_round`),
    and for one whole side of the board where the preamble speaks of its "perimeter lines" (Listener 3186, `tiles.side_line`).
  - `{"shape": "tiles"}`: cells of any other shape (`web/app/tiles.js`; `tools/tiles.py` checks them). Each stands at a place
    (x, y) of the rows and columns; a place the board has no cell for holds nothing, and its cells that are not on the paper
    are `o` in `blank`. A cell in no light with a `squareLabels` number holds that number alone, one with none is black, and a
    white empty one is an `unclued` light of one square. Two cells one after the other in a light share a side, whole or in
    part, and so do the two of a bar: a brick's bar over half its edge is `[x, y, u, v]` with the brick it touches there.
    Where the preamble says the page is a solid laid flat ("constructed on the surface of an icosahedron, flattened in the diagram",
    Listener 2443), a light may also go on over a side of the solid that the page prints in two places.
    The puzzle's own `bars` are not used. `net` names the tiling:
    - `crossed`: numbers in squares at every odd row and column, and lines from their corners that cross at 45 degrees midway between
      four of them. The six-sided cells between are at (odd, even) and (even, odd), nothing at (even, even), and rows and
      columns are odd in number (Listeners 1365, 1620). `numberSide` is the side of a number's square where it is not 1, half the
      way from one to the next; `"rim": "black"` fills the small triangles at the frame, which are else white.
    - `bricks`: `offsets`, a number a row, is how far along its first cell begins: `[0.5, 0, 0.5, ...]`. With `width`, the frame's,
      the rows are cut there: a row of offset -0.5 has half a cell at either end.
    - `web`: a figure of `sides`, one level at the top, cut in as many wedges from its corners. Row 0 is the outer ring, column 0 the first
      cell of the top side, and x runs clockwise; a ring's side has as many cells as there are rings from it to the middle, so there are
      `sides` times the rows of columns. A light that runs inwards lists its `cells`.
    - `skew`: a grid of squares under a frame that leans. `"lean": [0.09, 0.08]`: a row falls 0.09 of a square to one column, a column
      moves 0.08 to the right to one row; below 0 for the other way.
    - `pentagon`: flat hexagons in slanting rows, each cut in four pentagons by upright ones, the figure standing on a point. A hexagon is two columns
      by two rows: its top (0, 0), right (1, 0), left (0, 1) and bottom (1, 1). Across runs down to the right, down down to the left.
    - `halves`: squares cut in two, where lights run from half to half (one whose square keeps its lights whole and takes two letters is
      `marked`, with a `stroke` and `split`), two columns to a square: the half on the left, or the upper one, and then the other. `cut` is
      `["/"]` where absent, from bottom left to top right; `["down", "across"]` is two ways by turns, as on a chessboard, the
      top left square's first.
    - `diamonds`: squares with a diamond joining the middles of their sides, three columns by three rows to a square: the diamond is the
      middle one, the four triangles left over the corners, and the other places are empty.
    - `isometric`: a solid of cubes seen from above its south-west corner. `heights` is how high each pile stands, a row of piles from
      the north, each from the west; none is higher than one to its north or east, which it would hide. Its rows are three grids one under the other
      with an empty row between: the south side from the west, top row first; the west side from the north; the plan, north at the top. A light or a
      bar goes on over a step of the solid, where its two cells share no side.
    - `shield`: `straight` rows of squares, an odd number to a row, over columns that bend to the middle line. `tips` is how many rows below
      the squares each line between two columns meets it, the edge first: `[11, 9, 8, 6, 4, 3, 1]` for 13 columns. The cell on the
      middle line stands in the middle column, and a column that has bent into it goes on there; a light up the middle line goes from point to point of its cells. `split` is how many of the first
      rows under the squares have that cell cut in two by the middle line, a half to the column on either side (Listener 1690).
    - `dome`: half a circle over a grid of squares: `layers` rings, of as many radii as `sectors` has names, printed at their outer ends from the left;
      then a row of `spaces` in the middle, each at its first column and numbered 1, 2, 3 ...; then the squares, the dome over their middle. `radius` is the dome's
      and its middle's, in those squares, and `heights` how high each of their rows is where they are not all 1. A radius runs inwards, its `label` its space and its letter ("1a").
    - `circles`: digits in circles joined by lines. Row 0 is the one in the middle, row k the k circles to each of `sides` sides about it, clockwise from
      the top. `corners` names its corners clockwise from the top; the light labelled with one runs out to it from the middle. `"joins": "edges"`: from
      layer to layer only those are joined; absent, each circle is to the nearest of the next layer (Listeners 1572, 1697).
    - `globe`: a globe drawn as two round maps that meet at their rims, where the preamble says so (Listener 1444). Row 0 is the pole of the left
      map, one cell in column 0, then its rings from the pole out, the right map's from its rim in, and its pole; `hemispheres` is how many rings
      each has. A column goes on from map to map, so x runs anticlockwise on the left one and clockwise on the right, and a ring closes on itself.
      `turn` is how many degrees past the top the first line of each is. A bar between the two rims is drawn on both.
    - With no `net` the cells are typed: `points`, a list of [x, y], and `cells`, each
      `{"at": [x, y], "corners": [0, 1, 4, 3], "repeat": [{"times": 5, "at": [2, 0], "by": [1.5, 0]}, ...]}`: its place, its corners clockwise by
      their place in `points` from 0, and, for a cell that recurs, how often in all, with the step along the rows and columns
      and on the page from each to the next, in one direction or two.
      In place of `by`, `"turn": 30, "about": [0, 0]` turns each so many degrees clockwise from the last about a place.
    - `curves` in place of `points` is a page whose cells are the pieces that circles and straight lines cut it in where they cross (Listener 1376's
      twelve overlapping ring-bands, 2439's circles that make lenses; `tools/curves.py`): each a `{"circle": [x, y, radius]}` or a line
      `{"points": [[x, y], ...]}` of two points or more, with a `repeat` of its own. A cell is `{"at": [x, y], "in": [u, v]}`, any point well inside it. Type the lines
      as the page draws them, whole circles where it draws whole ones, in squares: a cell is about one across. A line ends on another, to
      0.02 of a square. Only the cells typed are drawn, so a circle may stand where the page has none to close the lens of its neighbour, and what no cell has for a side
      (a ring outside them all, a dot) is `drawn`. A cell where two bands cross is one cell, in the `cells` of both lights, whichever row and column it has.
      A round board through part of a turn, or one with a square grid in its middle, is typed so too, and not as a `round` one (Listener 1356: three rings of 25 of
      the 40 sectors that would go all the way round, about a black disc with a square of 5x5 in it): the ring lines as whole circles, one spoke `repeat`ed by a `turn`, the
      lines of the square, those of its sides ending where the disc cuts its corners off, the disc `drawn` `black` and `behind`; a row for each ring, then the square's
      rows. Where a light has a letter more than the squares the page gives it, as it goes in the square for the solver to place, its `cells` are those the page gives,
      and its answer has an `alteration`: a fill gives `answer` as entered and the whole word as `from`.
      The rows and columns of such cells need not say which is beside which: a light that goes round (`startHidden`, `squares` `"light"`) is ordered by where its cells lie.
      `"seam": [19.2, 19.2]` is such a board whose edges meet (Listener 1655, a honeycomb bent round both ways): how wide and how deep it is, in the units of
      `points`. A light that goes round its cells may go on over an edge, and `edgesMatch` lists the cells either side of each thick line, which hold the
      same. A grid whose two sides print a cell twice is typed with the cell once.
    - Two agreeing rows of `listener_boards_eye.tsv` hold the `board` as it is here; its lights are typed as those of a grid of squares.
      A page on one of the last five nets, or whose row has `headings`, `numbers` or `lights`, is filed from `--boards` in place of that
      (`tools/tiled_pages.py`): `<reader>/listener-<n>.json` has the `clues` and the `preamble`, a second and third list's names ending in `-2` and `-3`, and the row has beside
      the `board` its `size` (`[columns, rows]`), `headings` over the lists, and for a numbered grid `numbers` (`{"12": [x, y]}`), with `unclued` (a
      light's name, or its cells) and `lights` (`{"12-down": [[x, y], ...]}`) for one that does not run to the next bar. The lights of `pentagon`, `diamonds`, `isometric` and `circles` are the figure's own.
      Three rows give no `board`, for `tools/reel_boards.py` works it out, every light going round its number: `"pinwheels": [3, 5, 5, 5, 3]` (Listener 2376),
      the octagons in each row; `"halved": [7, 7]` with `headings` (Listener 2830), its numbered squares across and down, a light of 7, 8 or 9 letters for one
      at a corner, at a side or inside, each heading saying how long its words are; `"honeycomb": [12, 12]` (Listener 1655), the columns and rows of squares
      that are halved. `"embedded": true` beside a `net` of `crossed` also takes a preamble whose words go "in clockwise or anti-clockwise fashion" (Listener 3186).
      A row may have the `preamble`, where the two typings of the page differ: the words two readers wrote alike.
- `drawn` is the artwork the paper prints over the grid, behind it or beside it, decoration only: a list of shapes, drawn in its order, in
  squares from the grid's top left corner, x to the right and y down, fractions allowed, below 0 to the left or above. No shape runs more than ten squares
  outside the grid. The checks are `faults` in `tools/drawn_art.py`; the app draws it with `web/app/art.js`, in its own ink and paper, dark schemes too, and in print.
  - A plain line is `{"points": [[x, y], ...]}`, with `"dashed": true` or not, and `"arrow": true` for an arrowhead at its last point (Listener 1463's
    word chains). One point alone is a dot, neither dashed nor an arrow (Listener 1531). `{"points": [[12.5, 0], [13.5, 0], [13.5, 12], [12.5, 12], [12.5, 0]]}`
    and a line `[[12.5, y], [13.5, y]]` under each row is a column of 12 boxes to the right of a 12-square grid.
  - Any other shape is one of: `points` with `"closed": true`; `path`, a line with curves as SVG writes it, of the letters M L C Q A and Z and plain numbers alone;
    `circle` `[x, y, r]`; `ellipse` `[x, y, rx, ry]`, a fifth number turning it clockwise; `{"words": "MOTTO", "at": [x, y], "size": 0.5}`, the middle of
    the words and the height of a capital, `turn` them if they slope (level words in a gap between rows of squares, or above or below them all, are
    moved off the squares their letters would run over, and made smaller where the gap is too low: Listener 4176's "Layer 3"); `{"sign": "Goat", "at": [x, y], "size": 2}`, one of the app's own twelve outlines of the zodiac
    (`web/app/signs.js`; the names are in the schema); or `shapes`, a group in units of its own, put `at` a place, `turn`ed and `size`d as one.
  - `fill: "tint"` is a pale shape printed on the squares themselves, under the letters (Listener 4038's sixteen discs): the one fill that may lie over
    the squares of lights. The app draws it see-through, in the shade of a `shaded` square, and leaves the whole shape off `blank` cells, which are printed white.
  - `fill` is `black`, `paper`, `grey`, `stipple`, `brick`, `tint` or `hatch`, whose lines rise to the right by `angle` degrees (45 unless said). `width` is `thin`,
    `bar` or a number of squares; `"line": false` is a fill with no edge. A path left open is filled as if closed, and its open side has no edge.
  - `layer` is `behind` for a shape seen only where there is no square, as a black surround, and `both` for one whose fill is behind and whose edge lies in
    front, where the outline cuts corners off the squares (Listener 1850). Without it a shape lies over the squares. A letter and a number stand over all of it
    but on a `board`. Once a shape is behind, the grid has no frame of its own round its corners: nothing hides the drawing at `blank` cells, or in a grid with `bars` at black ones that
    join on to the edge. Other black squares stay black: a page with no `bars` says which cells are paper in `blank`.
  - `"mirror": {"x": 5.5}` is the shape and its image across that x (or `y`, or both), so half an outline whose ends lie on the mirror is the whole of it.
    `"repeat": {"times": 4, "step": [2, 0]}` is four in all, each so far from the last; `{"times": 12, "turn": 30, "about": [x, y]}` turns them about a place. A mirror is applied after the repeat.
  - A letter is never hidden: a fill, words or a sign over a square of a light is refused (a square printed shaded is `marked`), and so is a line there heavier than a bar.
  - Squares hanging outside a barred grid's rectangle (Listener 3300's five, two of them half a square out of line) are each a closed shape of four corners,
    `{"points": [[5.5, 14], [6.5, 14], [6.5, 15], [5.5, 15]], "closed": true}`, and are no row of the typed grid: its `.grid` stops at the last row of the rectangle, and no light runs into them.
  - The page's squares are not always square (2322's are wider than tall, 3564's taller). Measure x in columns and y in rows. A `circle` is round on the screen
    whatever comes of that, its radius in columns; do not type an ellipse for one.
  - On a `board` the measure is the board's own unit, a ring's depth or a square's side, from its centre. Only a plain line or dot on a `round` board keeps the columns and rings said there, and on a `tiles` one its net's own units. Beside `curves` every shape is in the units, and from the origin, of those. Cells typed by their `points` are no such case: what is drawn on them, but for a plain line, is measured from the centre of the board.
  - The art takes its room from the squares, on a phone a quarter of their size at most; what is then too wide is reached by a sideways scroll, the grid showing first (Listener 3564's loose piece of shell).
    On a side that has `edgeLabels` too, begin it a square out: the names take the first half square. Boxes the solver is to write in are a `code` in `figures`, one square a row.
- `frameBars`: `{"right": [5, 11]}`, the rows (from 1) whose last square has a bar on the grid's own right-hand frame, which `bars` cannot say. Only for a page
  whose across lights run on from row to row (`tools/jumping_lights.py`, Listener 2266: "Down lights appear in jumping-cracker form"): all its `unclued`
  lights are one walk through the grid in reading order, the last square before the first, cut at every bar, as many as the preamble counts. Its `down` lights
  have `cells`, in the rows their `label` lists in order ("i 3, 15, 12, 4, 9, 1 (6)", i being the column's name in `edgeLabels`); a column's three lists
  name every row once. A couplet is two `offGrid` lines: the first, `"answers": 3`, names the three lights of its column (`lights`), and the second is `noAnswer`.
  Or only for a page whose clues are underlined in a `passage`.
- `passage`: the passage a page prints under its preamble, a line an item (`text`), where "portions of the passage have been underlined" and are the
  clues, "in diagram order" (`tools/passage_lights.py`, Listener 1485). `underlined` has the spans of a line that are underlined (`at`, `length`); one that reaches
  the line's end goes on in one that opens the next. Portion 1 is the clue of light 1 and so on, and the page prints no clue list. The lights are one walk through the grid in reading order, cut at a
  black square, at every bar and at `frameBars`; one that runs on into the next row has `cells` (`lightPaths` `"line"`), and `squareLabels` has the numbers.
  A portion has as many signs as its light has squares. One the paper underlines otherwise is filed as printed, where the `paperErrorNote` names its light
  and quotes it ("for 9, “5);”,"). Readers type it in `listener-<n>.<reader>.passage`, each portion in `<u>` marks, two of them alike.
- `edgeLabels` is what the paper prints along the grid's edges, decoration only: for
  each side with anything on it (`top`, `right`, `bottom`, `left`) its `labels`, one
  for each column or row (three characters at most, or a Roman numeral of four, "VIII", or a musical key, "G♯ mi", which the site sets on two lines) and `""` for none, and its `caption`, printed outside them:
  `{"top": {"labels": ["1", "2", ...], "caption": "NORTH"}, "left": {"labels": ["A", ...]}}`.
  A clue that names squares by them keeps the name as its entry's `label` (`edge_faults`).
  Where the grid has holes at its edge (`blank`) and the page prints each label on the first square of its column or row, past the
  holes, the side has `atSquares`: `true` (`puzzle_integrity.label_depths`, Listener 1537).
  A side the page divides in equal parts, each with its name ("Section A" beside the upper rows, "Section B" beside the lower), has
  `captions`, top to bottom or left to right, in place of `caption`; the ticks between the parts are `drawn`.
- `clue.coded` is letters the page prints before the clue's number after as many blanks and an equals sign, ". . = MN 1.": the
  code of the letters its answer loses. The app puts a box on the blanks (saved with the grid; nothing checks it). Only where the
  preamble speaks of a code (`puzzle_integrity.coded_faults`).
- entry `printedNumber` is the number the page misprints at a clue, `number` being the light it is for (Listener 3091 prints 13 twice,
  the second for 14 across). The clue list shows it with a note of the light. The filer writes its `clue_number_wrong` row.
  A clue starred under a misprinted number also has a `label` of the mark and its own number (`"*42"`, `printedNumber` 43),
  and is shown as printed (`*43`). No other label stands beside `printedNumber`.
- `figures` is what the paper prints beside its grid, in its order. `{"kind": "code", "name": "CODE SQUARE", "rows":
  [["P", "L", ""], ...], "edges": {"top": ["1", "2", "3"]}}` is a code or Playfair square: `""` is an empty square, which
  the solver may write in (saved with the grid; nothing checks it), any other string what is printed there, and `edges`
  the names along its sides. `{"kind": "piece", "name": "4", "rows": [["", ""], ["-", "7"]]}` is a jigsaw piece laid out as
  printed: `"-"` is no square, `""` an empty one, `"7"` one with a number in it, and `name` a number or letter printed by the
  piece. The app draws them beside the grid (`tools/puzzle_integrity.py` `figure_faults`). `{"kind": "box", "rows": [["", "W", ""]],
  "at": 2.1}` is the one undivided box printed under the grid, joined to it and as wide (Listener 3930): `""` is room for the
  solver to write any number of characters in, the other string the letter or word the page prints there (`"ROCK:"`). As many lines to
  write on either side of it, three at most, are as many rooms: `["", "", "by", "", ""]`, typed `. . by . .` (Listener 4031). A heading the
  page prints in it, over blank room, is its `name` (`{"kind": "box", "name": "True Title", "rows": [[""]]}`, Listener 3969), typed `# box True Title` with
  a line `.` under it. Two or three labels, each with room after it in an equal part of the box, are
  `["Title:", "", "Setter:", ""]`, typed `Title: . Setter: .` (Listener 4003), and a label, room and a count printed at the
  right end `["WRITER:", "", "(2,7)"]` (Listener 4093). Words side by side in a typed box are one print (`Theme word: .`, Listener 4181). A page that prints no divisions has no
  count and no letter places, and none is stored; `at` is only where the middle of the print stands on the paper, in squares of
  the grid from the box's left end, so that the app draws it there. A frame of separate squares is a `code`.
  `{"kind": "lines", "name": "Complete key-words", "rows": [["A", ""], ["B", ""]]}` is a box of its own with lines to write on, a row a
  line: what is printed at its start (`""` for nothing), then `""`, the line, of no set length (Listener 3206), then what is
  printed at its end, where anything is: `[["TITLE:", "", "BACK"]]` (Listener 3563).
  `{"kind": "stave", "clef": "treble", "notes": ["A3", "G#4", "Eb4"]}` is a line of music in notes of one length (Listener
  4267), each with the sharp (`#`), flat (`b`) or natural (`n`) printed before it and its octave (middle C is `C4`).
  `{"kind": "diagram", "name": "EXAMPLE", "rows": [["C", "A", "#"], ["", "", "-"]], "numbers": [["1", "", ""], ["", "", ""]], "bars":
  [".r.", "..."], "circled": [[1, 0]], "shaded": [[0, 1]]}` is a small grid the page prints: `"#"` a black square, `"-"` none, `numbers` the
  small ones in the corners, `bars` as the grid's (one on the shape's outline may be the absent square's beside it), `circled` and `shaded` squares by column and row from 0, and `edges` as a code's. With
  `fill: true` its empty squares are the solver's to write in (Listener 2999's second diagram); without, it is an example (Listener 1615).
  A number may have its way printed with it (`"13d"`). A row of boxes under the grid is a `code` of one row, of any length, and a plain line to write on is `lines` with one row `["", ""]` (Listener 3319).
  Figures are printed under the grid, over the clues.
  A second diagram that the page's own numbered clues fill is no figure: both are one grid of `numberedParts`.
  `{"kind": "sketch", "size": [4, 3], "lines": [{"points": [[0, 0], [4, 3]], "dashed": true, "arrow": true}], "circles": [[2, 1.5, 0.5]],
  "words": [{"at": [2, 1.5], "text": "A"}]}` is a small drawing that is no grid of squares, its places `[x, y]` from the top left in the units
  of `size`, a circle's last figure its radius. A line that ends where it begins may have `"shaded": true`, its inside printed grey (Listener 3529's examples).
  A figure printed inside the preamble (Listeners 1635, 2899) has `after`, the words of the preamble it stands after, found there once: a
  `diagram`, `sketch`, `piece` or `stave` that takes no writing (`placed_faults`). A table of words there is `preambleTable`.
- `finish` is the picture the solver ends with, by shading, colouring or drawing, off the printed solution. **It is an answer**: the app has
  a button for it under the grid only once the grid is complete and right (`web/app/finish.js`; not on paper), says nothing of it before, and
  the browser's file leaves it out while any answer is missing (`shims.browser_puzzle`). `caption` (always) says what it is, with any words
  the preamble has written under the grid, a line each. With it, one or more of: `cells`, a string per row as `blank`, a sign per square
  (`.` none, `s` shaded, `x` black, `r` red, `o` orange, `y` yellow, `g` green, `b` blue, `p` purple, `k` pink, `n` brown); `bars`, only
  those added, in the form of the puzzle's own; `lines`, what `drawn` takes; `signs`, `{x, y}` with `text`, `stroke` or `circle` as in
  `marked`, an outline with none; `letters`, `[{"x": 2, "y": 3, "letter": "Z"}]`, for letters that are others at the end than the answers
  the entries hold, shown in the picture alone. Nothing the starting grid prints is in it. A `board` takes all but
  `bars` (`puzzle_integrity.finish_faults`). Where all the solver does at the end is write words under the grid, and the preamble says so, it is
  `{"caption": "The sum of the entries, written the thematic way", "under": ["ELIGIBLE"]}` (Listener 3997): `under` has a string a line and stands
  in place of a picture, never with one, and the button then shows the words and leaves the grid as it is. It is typed as `<id>.finish`, two readers alike, and filed by
  `python3 tools/finished.py file FOLDER --file`, whose notes say how (`--worked` where no page prints it and each reader worked it out from the solved grid); `python3 tools/finished.py missing` lists the puzzles without one.
- How a reader types these for `tools/file_typed_pages.py`, two readers alike (`tools/typed_forms.py`). In `<id>.txt`: a name with
  the number, `A 3 [3-7] the clue (5)`; a light named by its square, with no number, `A [B3] the clue (5)`; a heading over the clues
  after it, `# DIAGONALS`; `# Anag. 21 [both columns]` for a label across both columns, last where no clue is under it; `#> Coded word QRST` after a group's last clue for the line printed under it;
  `A 1 [. . = MN] the clue (5)` for letters in code before the number; `A 14 [printed 13] the clue (5)` for a misprinted number, after the
  light's own; `## running text` or `## verse` at the top, the clues then in the page's order, with ` / ` where a line of
  verse ends and ` //` where an empty line follows; `_words_` in italics. A clue under a heading of diagonals also has its number
  and compass direction, `A 5 (5SE) the clue (6)`. A running text whose clues are not told apart is one `= ` line
  of `<id>.loose` under `## running text`, with an empty `<id>.txt`; its cites stay as printed, one count after two lights too ("34U, 44U(4)"). In `<id>.figures`: `# code CODE SQUARE`, `# piece 4` or `# lines KEY WORDS` (a line `A .` for each of its), then its rows, squares
  apart by spaces, `.` an empty one and `-` none, a code's side names as `top: 1 2 3`; or `# box`, its line `. W .` and `at: 2.1`; or `# stave treble`, then its notes;
  or `# diagram NAME` (`# diagram [to fill] NAME`), rows as a code's with `4:R` for a number and `(R)` for a circle, then `bars: .r.` a row and
  `shaded: 0,1`; or `# sketch NAME`, then `size: 4 3`, `line: 0,0 4,3 dashed arrow`, `circle: 2,1.5 0.5` and `word: 2,1.5 A`; and `after: as shown here:`
  under any of them that is printed inside the preamble. There too, `# art` has the shapes of `drawn`, each a line of JSON, or the second reader's `same`. An `<id>.figures` alone, with `--replace`,
  puts its figures and its art on a puzzle already filed. In `<id>.loose`, a list of clues with no numbers under its title (Listener 3591's misprinted
  definitions, 3519's Set A and Set B): `# Set A`, then a line `- the clue (5)` for each, the numbered clues, if any, in `<id>.txt`.
- `barsToAdd`: `true` where the page leaves bars of its grid for the solver to add and its preamble says so (`added_bars_faults`), if only by what he need not send in ("Bars and numbers are not required", Listener 4311) or by the pattern he must ("The grid pattern ... must be shown", 4144). `bars`
  holds the printed ones and no others. The app has a "draw bars" key: a tap near a side of a square puts a bar there or takes it off,
  saved with the grid and checked by nothing. It says nothing of where the lights are: a page whose lights end at an unprinted bar is an `openGrid` too
  (Listener 3624), and one with every light's bars, to which others are added at the end, a plain puzzle.
- `mazeWalls`: all the walls of a maze whose first ones the puzzle prints as `bars`, in the same rows, where the preamble has the solver
  complete it (Listener 3596). It is written with the printed solution, never on an unsolved page, and the walls must leave every square
  but the `blank` ones on one path with two ends, and keep each wall of `bars` (`tools/maze_walls.py`).
  Its preamble also has two names "completed symbolically at H6H7", where the solution prints hearts. The squares hold the letter that
  the answers crossing there have (`tools/named_signs.py`, for the filer alone).
- `noPreamble`: `true` where the paper printed no preamble at all, and `preamble` is absent (Listener 3094, "Top Row"). It lets such a page have `barsToAdd`, on the
  ground of its printed solution's bars. We write no preamble in its place; `paperErrorNote` says what the page does print.
- `blocksToAdd`: `true` where the page has the solver black out squares of its grid and its preamble speaks of them (`added_blocks_faults`,
  Listener 856). A daily's carte blanche (ftcryptic-8340: numbered clues, a diagram with no block or number) is an `openGrid` of way `plain`
  with it, each line's number its `label` (`file_typed_pages.daily_open`). The app has a "draw blocks" key: a tap blacks out a square or makes it white again, saved with the grid and checked
  by nothing. In an `openGrid` they are the squares a solve leaves empty (`fullSquares`, which then needs no grant), and no solved
  line runs over one. Where the preamble has the "unused" squares blacked out (Listener 4278), a solved `plain` or `either` page holds no
  letter that no line reads through (`open_grid.unread_letters`), and where its diagram "appears the same when rotated through 180
  degrees" (Listener 3502) each empty square faces an empty one (`open_grid.unpaired`). The writer sets the key itself on a `plain` or
  `either` page whose preamble says it outright, "Blocks as well as bars are used", "blacken all unfilled cells"
  (`source_rows.blocks_stated`), and such a page without it is refused. A page may have `barsToAdd` too (Listener 4145).
  A `plain` page with no bars whose clues are numbered, or "clued in numerical order", is filed from its printed solution by `hand_answers.py --grids`
  (`tools/added_blocks.py`, Listeners 2997 and 3710): the blocks printed there are its `fullSquares`, and its lines are answered by the runs between them.
  Where the blocks are a fleet of ships and a clue leads "either to the light or to the name of the ship" (`tools/fleet.py`, Listener 1919), an
  `either` page is filed so too. A solved one has the ships its preamble counts, none touching, and one clue for each ship and each light, its label a
  square of it. A clue that leads to a ship is `notEntered`, never before the page is solved, and its name is in `solutions.workedOut`.
- `noNumbers`: `true` where the paper prints no entry numbers in the grid. The entries keep
  their `number`, which the clue list, links and keyboard use; the squares show none. Never
  with `squareLabels`, which are printed. With `lightPaths` `line` it stands in for them: such a page's lights
  are numbered 1, 2, 3 by their first squares in reading order (Listener 4246, whose open rows run off the right edge
  and on at the left; an edge the page does close has its `r` in the last column of `bars`). A ring of its own squares
  (`startHidden` `squares` `"light"`, Listener 3642) counts by where it stands unsolved, its top left, and keeps that
  number when its solved `cells` start elsewhere (`ring_lights.stands`).
- `barsToAdd`, `blocksToAdd` and `digits` (typed `true`), `blank`, `board` (an `octagon` one), `dashedBars`, `drawn`, `edgeLabels`, `finish`, `noNumbers`, `numeric` (typed `true`, where neither clues nor preamble show it: Listener 1200), `preambleTable`, `printed` and `steps` are filed from two agreeing rows of
  `tools/data/listener_shape_eye.tsv` (page, attribute, its value as JSON, who looked). `drawn` that is all plain lines through whole and half squares goes by that rule. Any other art
  is typed once: the first row holds the shapes, and the next reader lays our drawing of them beside the page
  (`python3 tools/draw_art.py listener-1850 ~/1850.svg`, or `--value FILE` for one not typed yet; the file is never in the repository) and types `"same"`, or the
  shapes put right, which want a `"same"` after them (`drawn_art.agreed`). So are five that go on clues:
  `clueLabels` (`{"14-across": "14R"}`, the entries' `label`; one that runs on, `"23-30-22"` or `"14, 44U"`, links lights that print only
  "See 23" in a `group` (so does `"6 the 35"`, a word of the answer printed between two lights, on a page with no counts: Listener 333), and takes the place of the bracket or run of numbers the typed clue opens on where that names the same
  lights in the same order; a clue whose number is printed plain needs no row, `file_typed_pages.without_copy`), `italicClues` (`["5-across"]`, each clue's `italics`
  over its whole text; `{"5-across": "was"}`, over those words, or over each of a list of them, a word named once for each time the clue has it), `boldClues` (the same list, each clue's `bold`), `damagedClues` (below) and `alsoClued` (`{"31-down": [{"text": "Wives found in Glasgow bars"}]}`).
  One more, `fullSquares` (`{"why": "counts", "lights": ["22-down", "42-across"]}`), says that the page's counts are of whole words
  and names every light whose count is over its squares, where no words of the page say that squares take several letters (Listener
  1678). `file_typed_pages.lay_counted` holds the page unless its counts say just those lights, two or more, and none falls short,
  and files `"preambleGrants": [{"grants": ["fullSquares"], "why": "counts", "lights": {"22-down": 10, ...}}]`, which rests on the counts in
  place of `words` (`preamble_grants.counted_problems`). `preambleUnread` on it says the preamble is still to be read. A complete fill,
  its long answers cut at their squares, files the squares where every crossing agrees and no other cut does with as few
  (`full_squares._counted_unproved`).
  A book's jigsaw solved with such answers ("B/A/L/D/E/R/DASH") has the grant filed from its counts (`clues_only._counted_over`).

## Provenance: where the puzzle, its grid and its answers each came from

Every puzzle has a `source` block and a `solutions` block. `source` records how
the file got here — which paper, which page, which channel the bytes were
actually read through. `solutions` records, most importantly, **whose answers
these are**.

```jsonc
"source": {
  "publisher": "Observer",          // from tools/series.py, by the id's series
  "url": "https://www.theguardian.com/crosswords/everyman/3716",
  "acquiredBy": "tools/fetch_wayback.py",   // the command that actually ran
  "acquiredOn": "2026-09-17",       // when the file first appeared in git
  "retrievedFrom": "wayback",       // publisher | wayback | blog | book | authored
  "gridOrigin": "published"         // published | reconstructed | authored | unknown
},
"solutions": {
  "origin": "published"             // published | writeup | model | authored | unsolved
},
"annotatedBy": ["claude-opus-5"]    // who wrote the hints: exact model ids, or human | published | unknown
```

**The clues, the grid and the answers can each come from a different place.**
That is why these are separate blocks. Two examples:

- A Cyclops puzzle comes from Private Eye's own `.puz` download. Private Eye
  blanks the solution grid, so the answers come from a fifteensquared write-up:
  `retrievedFrom: publisher`, `solutions.origin: writeup`.
- A scanned-book puzzle has three origins. The clues come from a book scan, the
  grid is reconstructed here from those clues, and the answers are solved here
  by a model.

`articleUnread: true` (Canberra Times only) says the Trove article's text was not cached when the puzzle was filed: its
article id and print date are the `--editions` row's, the words and grid two blind typings', and none of it was checked
against the article's text (`tools/file_typed_pages.py`).

`readNote` says how a character the print leaves in doubt was read, such as a small letter in a circle that the typings give
as "[symbol]" (`tools/data/typed_marks.tsv`), or a blotted count that its light and the paper's printed solution settle.

A scan's grid rebuilt from its clues is `reconstructed` until somebody compares it with the printed grid, square by
square; once they match it is the printed grid, and `gridOrigin` is set to `published`.

**Read `solutions.origin` before trusting a grid:**

| Value | Meaning |
|-------|---------|
| `published` | The setter's own answer key. Ground truth. |
| `writeup` | A human solver's published answers, not the setter's. |
| `model` | We solved it from the clues. Self-consistent and crossing-checked, but still a guess. |
| `authored` | We wrote the puzzle. |
| `unsolved` | The grid is empty. This is a known fact, not missing data. |

A grid we guessed must never look the same as one the paper answered. This
field keeps them apart.

Other fields:

- `annotationWithheld` (on an entry, a further clue or a clue line of `offGrid`) is `{why, clue, answer?, recheck?}`: the run's reason, the clue text and the answer it was withheld against. `recheck` (tools/recheck_withheld.py) is a short reason the clue is due again though nothing changed (the page scan is now shown; a write that files or changes the puzzle's `preamble` sets it on the standing notes, puzzle_write.recheck_for_preamble); withheld_stands is False while it is there, and a run that withholds the clue again writes a fresh record without it. The note stands (puzzle_io.withheld_stands) only while both still match the entry; one with no `answer` stands on the clue text alone. A light sent back (`solutions.reopened`) that a bag of clues did not answer carries one, with `recheck`: its puzzle joins no bag then and is solved by itself, which drops it (`tools/reopen_answers.py --alone`).
- `solutions.partial` lists the lights left blank in the file: a blog write-up that omitted them, or a
  model solve (`tools/apply_solution.py`, `partial_plan`) whose only refusals were one or two mid-clue
  definitions. A blank light is filed once its hint proves the clue's whole answer, every light it fills together
  (two answers of one clue, a linked answer); until then the hint is checked against the filled ones.
  The other answers are filed; a model's blank light is also `annotationWithheld`, and the
  index row's `modelPartial` has the solve queue offer the blank lights once more (the packet shows the
  filed answers as the crossing pattern; a retry that changes one is refused; the solve ledger stops a
  second try on the same inputs), a puzzle hinted whole included, behind every puzzle with no hints. Not a
  light still withheld, nor one in `solutions.setAside`. A retry that fills them drops `partial`, the withheld
  record and any hint written round the blank light, which alone is then due.
  A person files a solve with a light nobody could solve in the same way: the fill gives it `{"unsolved": "why"}` in place of an
  answer (`apply_solution.unsolved_lights`, Listener 3367's 29-down), and the reason is its `annotationWithheld`. The limits
  are the same, one or two lights, and a run may not.
- `solutions.leftOut` lists the lights a blog's write-up gave no answer for and a model's solve filled, on a
  puzzle read off that blog. Its `origin` is then `model`; every answer outside the list stays credited to the
  blog (`graded`), the paper (`printed`) or a person's reading (`hand`), or the write is refused. A blank light
  the blog's file does not list in `partial` is still a parser miss, and no model fills it.
- `solutions.setAside` ({entry id: word}) marks a light whose answer a scan read wrong, where the solve
  could not prove what was printed: a fill's `answerTypo` changed more letters than a misprint does while
  a crossing it files contradicts the word (`tools/apply_solution.py`, `answer_typos`; at most
  `MAX_SET_ASIDE` lights a fill). Neither word is filed. The rest is, the light is listed in `partial`
  and withheld, and it is answered only by a hint whose wordplay spells it (`file_proven`) or by a reread
  of the scan, which is asked for (`annotate_check.misread`). The word named is never put back there.
- `solutions.graded` ({entry id: the copy's origin}) marks lights a later copy checked on a model's solve,
  or, on a write-up's file, the lights read from that write-up where the file also holds others
  (`tools/hand_answers.py --blog-post`, `tools/apply_blog_answers.py`). A model's solve that finishes a
  write-up's partial key lists the write-up's answers here, keeps the post in `url`, and never lists them in
  `printed`, which holds only what the paper's own solution gave (`provenance.writeup_answers`). A
  write-up's misprint corrected by a solve is the write-up's too (`apply_solution.credit_typos`). What a
  page says counts the two apart: an origin in `provenance.WRITEUP_KINDS` alone is a write-up's word, any
  other origin the paper's (`provenance.answer_sources`).
- `solutions.refuted` ({entry id: the copy's origin}) marks a graded light where no copy listed answers
  the grid's word or its letters reordered (the crossings refuted it, `cross_validate.mark_graded`; a "See ..."
  pointer read is no answer): it counts as ours on a page.
- `solutions.hand` ({entry id: ISO date}) marks lights a person read off the paper's printed solution
  grid (`tools/hand_answers.py`). An `offGrid` line's id (`3-offgrid`) marks the word printed beside the grid for a clue answered in no light
  (Listener 1583); its clue must print a count, the one thing that holds it. No reread, repair or merge changes or drops them. It is no solution
  detail (not in `provenance.SOLUTION_DETAIL`), so any origin carries it, and `provenance.derive` keeps
  it on every write. A whole solution grid that two or more readers typed alike off a later page
  (`tools/hand_answers.py --grids`) carries no such mark: its origin is `published`, as for a scan's own reading.
  A puzzle that alters answers before entry prints its entries there; their plain answers go in with `--altered`, as each
  light's `alteration`. An answer whose jumbled letters make the entry typed is one more reading of it. An entry whose plain
  answer nobody has worked out is filed with no `alteration` and an `annotationWithheld` that says so (Listener 3507's 23 down).
- `solutions.namedByLetters` ({agreed, solved, lights}) says the printed solution was known for this puzzle's by its
  letters, the number over it being too blurred to read: `solved` of the puzzle's `lights` had answers made from the
  clues alone, and `agreed` of them read letter for letter the same (`tools/hand_answers.py`, `named_by_letters`).
- `solutions.figures` ([{x, y, read}]) lists the square whose figure 1 the printed solution shows as an `I`, of a puzzle whose preamble
  has squares hold 1, 2, 3 ... in turn (Listener 3160). Every other number was read, and only one `I` comes before the 2. No more than
  that one square is ever read so (`tools/squares_in_turn.py`).
- `solutions.placed` ({words}) quotes the note beside a printed solution that says grid I, a magic square of numbers, gives the place of each
  answer in grid II, a whole word a square (Listener 3179). By those words an `offGrid` clue with no `cells` has the word that stands in
  grid II where grid I holds the clue's number, and one with `cells` in grid I the letters the preamble gives their numbers. The sums of
  the magic square and each such answer are worked out again on every check (`tools/numbered_places.py`).
- `solutions.visits` ({rows}) holds the numbers a printed solution gives the shaded squares, row by row, where the preamble has them
  "numbered in the (clue) order they are visited" as a magic square (Listener 3257). Each lettered `offGrid` clue has the letters met from
  the square that shows its letter to the next clue's. The sums of rows and columns and each answer are worked out again on every check
  (`tools/numbered_visits.py`).
- `solutions.clumps` ({listed, misprint}) holds the list printed beside the solution of a page whose starred answers clump letters in one square
  (Listener 3527): `listed` is `[["B", ["2 (TUSS)LE", "9 BL(OCK)"]], ...]`, under the letter the submitted diagram has in a square the answers
  that meet there, the letters each puts there in brackets. The printed grid must be the diagram our solve submits, square for square, and the list
  name each starred answer and each full square once, or the solution is refused. `misprint` is the one listed answer with a letter too many,
  named with `--lines {"<number>": {"misprint": "16 SU(CKL)"}}`: its letters in brackets are in no full square, and are once that letter is out
  (`tools/clumped_print.py`).
- `solutions.notes` ([paragraph]) holds what the paper prints beside the solution of a `published` answer key about the puzzle, the setter's
  notes or the editor's report, word for word and misprints with it: where a quotation is from, how a clue works, a slip owned up to
  (Listeners 885, 967, 2033). The names of prizewinners and the standing rules are left out. An equals sign with a 2 over it, equal both as
  sums and as sums of squares, is written `=²`. An answer named there is also filed as the line's `solution`, with its `hand` mark.
- `solutions.workedOut` ({line id: who}) lists the `offGrid` lines of a `published` answer key whose answer the print does not show, as no
  light, no square of an `openGrid` or `columnWords` page and no number of the solution gives it: each was worked out, by the model named from its clue (Listener 529's rungs that are not entered) or as the `sum` its
  clue gives on the printed lights (Listener 1825's X, Y and Z, `tools/lettered_sums.py`; Listener 2023's lines, `tools/square_sums.py`; the X that ends Listener 3303's triads, `tools/root_triads.py`; worked out again on every check). Of a line
  entered altered it is the word altered `from`; the letters entered are the print's (Listener 2140). On a page that
  sorts its letters into diagrams it is every line: the print shows each diagram's letters, and how an answer mixes them is the model's (Listener 2657). So is every line of a
  `pentominoes` page: a piece shows its digits in no order, and the number is the `sum` its clue gives on the printed letter values (Listener 3685). `tools/hand_answers.py --grids`
  writes it over a model's solve, from `provenance.unprinted_lines`, and `provenance.check` refuses a key with such a line unmarked. `unknown` is a model whose name
  was not kept (Listeners 2140, 2361, 3367).
- `solutions.disputed` is the one square of the printed solution whose letter its readers cannot agree on (Listeners 1981, 2232 and 2242):
  `x` and `y`, `readings` (each `by` a reader, `of` the `square` alone or the whole `grid`, its `letter`, `?` for none, and any
  `alternative` it named), the `letter` used, the `light` whose own clue needs it, the `annotation` that proves that answer, `by` whom it was
  worked out, and `why`. It is no letter read in print, and every light and clue line through it is in `solutions.workedOut`.
  `tools/hand_answers.py --grids --disputed` writes it only where a reader gave the letter, another gave a different one, every other square is
  settled, and no other letter a reader gave makes a word of that light; `provenance.check` asks the same of the file each time (`tools/disputed_square.py`).
- A puzzle whose preamble has clashes "resolved symbolically within the squares" prints a sign in each such square (Listener 3300's crossed
  swords, for battles). Its `fullSquares` item `holds` the word the sign stands for, and the two answers' `split` parts there, put one
  after the other, spell it (IVRY: MAR/RY across, MISL/IV/E down). No two squares hold the same word (`tools/clash_symbols.py`).
- `solutions.proved` ({squares, lights}) lists the squares a torn or blurred print of the solution leaves unread
  (`x`, `y`, `letter`) and the sums that prove them, by entry id: `is` the sum, `also` a second one its clue gives, `phrase`
  the stock phrase that says its words, `why` how the clue says it. Only for a puzzle
  whose answers are numbers written in letters; no reader read these letters (`tools/proved_squares.py`). Or for the squares a print covers
  because two answers clash there, as many as the preamble's `fullSquares` grant counts (Listener 4294): `letter` is the across letter and
  the down one, and `is` the letters entered at each light through such a square.
- `solutions.corrected` ([{entry, was, now, date}]) lists a model's own answers replaced later by ones
  worked out from the clue: by an annotate run's `answer` (`apply_annotations.model_corrections`), or by
  `tools/hand_answers.py --model` (a clue that was blank when the grid was solved, read since). The new
  answer is still the model's, never `printed` or `hand`.
- `solutions.looked` ({entry id: {answer, sure, flag, now?}}) records the blind second look
  (`tools/second_look.py`) a cold-solved puzzle's cryptic and double-definition lights get once
  after validation: `answer` and `sure` (0-100) are a second solver's, given the clue and crossing
  letters but never our answer; `flag` is true when it differed or was 70 sure or less. A flagged light
  is reopened once (`solutions.reopened`); `now` is its answer after that re-solve. It is solution
  detail (`provenance.SOLUTION_DETAIL`), carried across a re-solve, and never on a light the paper printed.
- `solutions.previousOrigin` appears when the answers in the file replaced
  answers of a different origin. Example: a grid was cold-solved, then the
  paper published the same answers.
- `annotatedBy` is on every puzzle with hints and says who wrote them: exact
  model ids such as `claude-opus-5`, never an alias like `opus`, because an alias
  points at a different model from one month to the next. One entry per run, in
  the order they ran; a run that was cut off and resumed by the same model
  counts once. `tools/apply_annotations.py` writes it from the running
  session's transcript. Hints no model wrote say `human` or `published`.
- `solutions` also carries the detail behind a non-published `origin`: `blog`
  and `url` for a write-up, `model` for a model solve, and `date` and `check`
  for both — which write-up, which model, whether an official key can ever
  exist. The validator rejects a file where the two disagree.
  `tools/provenance.solution_detail(puzzle)` reads these keys back out.
- `source.url` is the page to cite; `solutions.url` is the write-up the
  answers came from. They coincide on a puzzle read off its blog write-up.

Every allowed value is listed in `tools/provenance.py` and nowhere else.
`tools/puzzle_integrity.py` validates against those same dicts.
`tests/test_provenance.py` proves it: it deletes a value and checks that the
corpus is then rejected. Every puzzle gets the blocks because
`write_puzzle_file` stamps them on every write.
