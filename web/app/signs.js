// The twelve signs of the zodiac as simple outlines of our own, for pages that print a picture of each (`{"sign": "Goat"}`
// in `drawn`): shapes as `drawn` has them, each sign in a box one square wide and high about 0,0, its top upwards.
// Each has the name English pages print. tools/data/puzzle.schema.json lists the names (tests/test_drawn_art.py).
  const stroke = (path, more) => ({ path, width: "thin", ...more });
  const skin = (path) => stroke(path, { fill: "paper" });
  const eye = (x, y, r = 0.022) => ({ circle: [x, y, r], fill: "black", line: false });

  export const ZODIAC = {
    Ram: [
      skin("M-.17 -.2 Q0 -.3 .17 -.2 L.15 .14 Q.1 .38 0 .4 Q-.1 .38 -.15 .14 Z"),
      stroke("M.1 -.22 C.3 -.48 .5 -.22 .43 .02 C.36 .22 .16 .12 .24 -.04 C.28 -.12 .37 -.08 .34 0", { mirror: { x: 0 }, width: "bar" }),
      { circle: [0.08, -0.05, 0.022], fill: "black", line: false, mirror: { x: 0 } },
      stroke("M-.05 .27 Q0 .33 .05 .27 M0 .3 L0 .36"),
    ],
    Bull: [
      skin("M-.2 -.12 Q0 -.24 .2 -.12 L.16 .16 Q.17 .4 0 .42 Q-.17 .4 -.16 .16 Z"),
      { path: "M.14 -.16 C.34 -.14 .42 -.26 .37 -.47 C.54 -.22 .42 -.01 .19 -.05 Z", fill: "black", width: "thin", mirror: { x: 0 } },
      stroke("M.2 -.02 Q.36 .02 .38 .12 Q.26 .15 .18 .06", { mirror: { x: 0 } }),
      { circle: [0.09, 0.03, 0.022], fill: "black", line: false, mirror: { x: 0 } },
      { circle: [0.06, 0.29, 0.018], fill: "black", line: false, mirror: { x: 0 } },
      stroke("M-.05 .33 A.05 .06 0 0 0 .05 .33"),
    ],
    Twins: [
      { circle: [0.19, -0.33, 0.1], fill: "paper", width: "thin", mirror: { x: 0 } },
      stroke("M.09 -.2 Q.19 -.25 .3 -.2 L.33 .1 L.28 .1 L.27 .46 L.2 .46 L.19 .16 L.18 .46 L.1 .46 L.09 .1 Z", { fill: "paper", mirror: { x: 0 } }),
      stroke("M-.09 -.12 Q0 -.04 .09 -.12 M-.09 -.04 Q0 .04 .09 -.04"),
    ],
    Crab: [
      { ellipse: [0, 0.08, 0.24, 0.17], fill: "paper", width: "thin" },
      stroke("M.17 -.03 Q.3 -.1 .28 -.22", { mirror: { x: 0 } }),
      stroke("M.28 -.2 C.14 -.28 .16 -.46 .32 -.46 L.28 -.34 L.42 -.4 C.46 -.28 .38 -.18 .28 -.2 Z", { fill: "black", mirror: { x: 0 } }),
      stroke("M.22 .02 L.4 -.04 L.47 .06 M.24 .1 L.42 .11 L.47 .23 M.2 .18 L.35 .26 L.37 .38 M.13 .23 L.22 .34 L.2 .44", { mirror: { x: 0 } }),
      stroke("M.07 -.08 L.08 -.16", { mirror: { x: 0 } }),
      { circle: [0.08, -0.17, 0.022], fill: "black", line: false, mirror: { x: 0 } },
    ],
    Lion: [
      { path: "M0 -.46 L.08 -.36 L.2 -.43 L.23 -.3 L.37 -.29 L.34 -.15 L.46 -.06 L.37 .04 L.43 .17 L.3 .21 L.29 .35 L.15 .33 L.08 .45 L0 .36",
        fill: "hatch", angle: 45, width: "thin", mirror: { x: 0 } },
      { ellipse: [0, 0, 0.23, 0.26], fill: "paper", width: "thin" },
      { circle: [0.09, -0.07, 0.025], fill: "black", line: false, mirror: { x: 0 } },
      { path: "M-.05 .04 L.05 .04 L0 .1 Z", fill: "black", width: "thin" },
      stroke("M0 .1 L0 .14 Q.05 .2 .1 .15 M0 .14 Q-.05 .2 -.1 .15"),
      stroke("M.08 .09 L.2 .06 M.08 .12 L.2 .13", { mirror: { x: 0 } }),
    ],
    Virgin: [
      stroke("M-.14 -.3 C-.17 -.5 .13 -.5 .11 -.3 C.12 -.2 .15 -.14 .17 -.08 L-.18 -.08 C-.16 -.14 -.14 -.2 -.14 -.3 Z", { fill: "black" }),
      { ellipse: [-0.01, -0.29, 0.075, 0.095], fill: "paper", width: "thin" },
      skin("M-.1 -.14 Q-.01 -.1 .08 -.14 L.12 .06 L.24 .46 L-.26 .46 L-.13 .06 Z"),
      stroke("M.08 -.12 L.22 .06 L.34 -.04 M-.1 -.12 L-.2 .1 L-.08 .16 M-.13 .06 L.12 .06"),
      stroke("M.3 .16 L.38 -.34 M.38 -.34 L.38 -.44 M.375 -.3 L.44 -.38 M.375 -.3 L.32 -.38 M.365 -.22 L.43 -.3 M.365 -.22 L.31 -.3 M.355 -.14 L.42 -.22 M.355 -.14 L.3 -.22"),
    ],
    Scales: [
      stroke("M0 -.4 L0 .36 M-.36 -.3 L.36 -.3", { width: "bar" }),
      { path: "M-.16 .42 Q0 .3 .16 .42 Z", fill: "black", width: "thin" },
      eye(0, -0.42, 0.04),
      stroke("M.36 -.3 L.24 .08 M.36 -.3 L.48 .08", { mirror: { x: 0 } }),
      { path: "M.22 .08 L.5 .08 Q.36 .24 .22 .08 Z", fill: "black", width: "thin", mirror: { x: 0 } },
    ],
    Scorpion: [
      { ellipse: [-0.06, 0.16, 0.11, 0.17], fill: "black", width: "thin" },
      stroke("M.02 .28 C.2 .42 .38 .3 .36 .08 C.34 -.1 .22 -.16 .14 -.24", { width: "bar" }),
      { path: "M.17 -.18 L.02 -.32 L.2 -.29 Z", fill: "black", width: "thin" },
      stroke("M-.12 .02 Q-.3 -.06 -.26 -.2 M0 .02 Q.06 -.04 .02 -.12"),
      stroke("M-.26 -.18 C-.4 -.22 -.4 -.4 -.26 -.42 L-.28 -.32 L-.18 -.36 C-.14 -.26 -.18 -.2 -.26 -.18 Z", { fill: "black" }),
      stroke("M-.15 .08 L-.34 .02 L-.42 .1 M-.17 .15 L-.36 .14 L-.44 .24 M-.16 .22 L-.33 .26 L-.38 .38 M-.13 .28 L-.24 .36 L-.24 .46 M.04 .1 L.16 .04 L.22 .12 M.05 .18 L.17 .16 L.22 .24"),
    ],
    Archer: [
      stroke("M-.28 -.36 C.12 -.42 .42 -.12 .36 .28", { width: "bar" }),
      stroke("M-.28 -.36 L-.12 .12 L.36 .28"),
      stroke("M-.4 .4 L.36 -.36", { width: "bar" }),
      { path: "M.46 -.46 L.4 -.24 L.24 -.4 Z", fill: "black", width: "thin" },
      stroke("M-.4 .4 L-.46 .3 M-.4 .4 L-.3 .46 M-.34 .34 L-.4 .24 M-.34 .34 L-.24 .4"),
    ],
    Goat: [
      skin("M-.14 -.14 Q0 -.24 .14 -.14 L.1 .18 Q.06 .3 0 .3 Q-.06 .3 -.1 .18 Z"),
      { path: "M.03 -.18 C.06 -.34 .16 -.44 .34 -.47 C.24 -.36 .18 -.26 .13 -.14 Z", fill: "black", width: "thin", mirror: { x: 0 } },
      stroke("M.14 -.1 Q.3 -.12 .36 -.02 Q.24 .04 .13 -.02", { mirror: { x: 0 } }),
      { circle: [0.065, 0, 0.02], fill: "black", line: false, mirror: { x: 0 } },
      stroke("M-.04 .21 L0 .24 L.04 .21"),
      { path: "M-.06 .28 L0 .48 L.06 .28 Q0 .32 -.06 .28 Z", fill: "black", width: "thin" },
    ],
    "Water-bearer": [
      { at: [0.14, -0.2], turn: -110, size: 0.95, shapes: [
        stroke("M.09 -.2 C.36 -.3 .4 0 .2 .06"),
        skin("M-.11 -.3 L.11 -.3 L.07 -.18 C.28 -.1 .24 .2 .1 .28 L-.1 .28 C-.24 .2 -.28 -.1 -.07 -.18 Z"),
        stroke("M-.18 -.02 L.18 -.02 M-.19 .05 L.19 .05"),
      ] },
      stroke("M-.19 -.16 C-.34 -.12 -.34 .02 -.34 .14 M-.15 -.08 C-.26 -.06 -.26 .04 -.26 .12 M-.12 0 C-.18 .02 -.18 .06 -.18 .14"),
      stroke("M-.46 .2 L-.31 .12 L-.15 .2 L0 .12 L.15 .2 L.31 .12 L.46 .2", { width: "bar", repeat: { times: 2, step: [0, 0.17] } }),
    ],
    Fishes: [
      { path: "M-.4 -.2 Q-.12 -.46 .2 -.22 L.38 -.36 L.38 -.04 L.2 -.18 Q-.12 .04 -.4 -.2 Z", fill: "paper", width: "thin", repeat: { times: 2, turn: 180, about: [0, 0] } },
      { circle: [-0.26, -0.22, 0.022], fill: "black", line: false, repeat: { times: 2, turn: 180, about: [0, 0] } },
      stroke("M-.15 -.31 Q-.08 -.2 -.15 -.09 M-.02 -.28 Q.03 -.2 -.02 -.12", { repeat: { times: 2, turn: 180, about: [0, 0] } }),
      stroke("M-.4 -.2 C-.5 .1 .5 -.1 .4 .2"),
    ],
  };
