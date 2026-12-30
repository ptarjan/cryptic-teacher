  // ---------- shared state ----------
  // Every variable that more than one file writes. An imported variable cannot be assigned; a property of an
  // imported object can.
  export const S = {
    savedCache: null,      // savedProgress()'s result, until a ct: key is written
    P: null,               // current puzzle object
    meta: null,            // its index entry
    cells: [],             // rows x cols of {x,y,sol,num,across,down,el,letter,wrong,revealed} | null
    entries: [],           // puzzle entries in tab order (across by number, then down), then the off-grid clues
    byId: {},
    unclued: [],           // per P.unclued light, its cells in reading order
    leaderOf: {},          // continuation id -> its linked group's leader id (buildLeaderOf)
    holders: new Map(),    // entry -> the entry whose clue it is (holderOf)
    legs: {},              // entryKey -> the entries of that clue, one or a linked group (buildModel)
    cur: { x: 0, y: 0, dir: "across" },
    leadPick: null,        // a virtual lead's id picked off the list (expandEntries)
    jigsaw: false,
    gridNumbers: true,     // false where the paper printed the grid unnumbered
    figureLetters: {},     // what the solver wrote in the page's code squares, by figureKeys (figures.js)
    pick: null,            // the clue chosen off a jigsaw's list, or an off-grid clue
    linkedClueSpent: false,
    barring: false,        // a tap on the grid draws a bar or takes it off (toggleOwnBar in figures.js)
    blocking: false,       // a tap on the grid blacks out a square or makes it white (toggleOwnBlock in figures.js)
    adding: false,         // the next letter joins the one in its square (addLetter in typing.js)
    typedAt: null,         // { x, y, cur }: the last square typed in, and where the cursor went from it
    timing: {},            // the solve clock, saved with the progress
    saveTimer: null,
    touchAnchor: null,     // touchstart position, to distinguish taps from scrolls
    clueTouchAt: 0,        // when a clue in the list was last touched
    wheelOn: null,         // the entryKey whose wheel is open, or null
    guessing: null,        // { key, rung, step, picked: [], chose? (the family chip a wrong try left chosen) }
    lastGuess: null,       // { key, rung, tokens, known, mk: <verdict> }
    hintFocus: null,       // the block of the hint panel the last tap made
    drag: null,            // { base: [...picked], from, moved, ask }
    swallowClick: false,
    helpOn: null,          // { key, rung, step }: a chosen step with no question
    tallyDrawn: false,
    eventsSent: new Set(), // the names counted for the open puzzle (beacon)
    report: null,          // the bad-hint report being written: { key, phase: "open" | "sent" | "failed", msg }
    wasComplete: null,     // whether the grid was finished at the last look; null = not measured yet on this puzzle
    arrivedAt: null,       // the entryKey the hint panel last moved to (arriveAt)
  };
