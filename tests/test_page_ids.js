/* Every id the app asks the page for by name is in index.html or made by the app (tools/page_ids.js).

     node tests/test_page_ids.js */
"use strict";
const fs = require("fs");
const path = require("path");
const { plain: check, fails } = require("./_check.js");
const { missing, read } = require("../tools/page_ids.js");

const ROOT = path.join(__dirname, ".."), APP = path.join(ROOT, "web/app");
const page = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const app = Object.fromEntries(fs.readdirSync(APP).filter((f) => f.endsWith(".js"))
  .map((f) => [`web/app/${f}`, fs.readFileSync(path.join(APP, f), "utf8")]));

const none = missing(page, app);
check(none.length === 0, `every id the app asks for by name is there: ${none.join("; ") || "all are"}`);
const asked = Object.values(app).flatMap((code) => read(code).asked);
check(asked.length > 200, `the lookups are found at all: ${asked.length}`);

// The page as it was on 29 Dec 2026, when no puzzle opened: the section had no id.
const then = page.replace('<section id="clues-across-section" ', "<section ");
check(then !== page, "index.html has the section whose id was missing");
const said = missing(then, app);
check(said.length > 0 && said.every((line) => /^web\/app\/clues\.js:\d+ asks for #clues-across-section,/.test(line)),
  `and without its id that is said, and nothing else: ${said}`);

const of = (code, html = "") => missing(html, { "a.js": code }).map((line) => line.match(/#(\S+),/)[1]).join();
check(of('$("x"); document.getElementById(`y`);') === "x,y", "both ways to ask are read");
check(of('$("x"); $("y"); $("z");', '<p id="x"></p><!-- <p id="y"></p> --><script>"<p id=\\"z\\">"; \'<p id="z">\'</script>') === "y,z",
  "an id in a comment or a script of the page is not on it");
check(of('$("x"); $("y"); el.innerHTML = `<p id="x">${n}</p>`; el.id = "y";') === "", "what the app makes is there");
check(of('$("x-" + n); $(`y-${n}`); $(id);') === "", "an id put together as the app runs is not judged");
check(of('["x", "y"].forEach((id) => { $(id).hidden = true; }); ["z"].forEach((s) => say(s));') === "x,y", "a list of names looked up is");
process.exit(fails.length ? 1 : 0);
