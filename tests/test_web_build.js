// What tools/web_build.js ships is the source without its comments, and it starts:
//
//   1. app.js has the source's tokens, in order, with a line break wherever the
//      source had one between two of them (semicolon insertion reads those).
//   2. app.js boots and draws what the joined source draws.
//   3. A page cached from before app.js loads the seven retired names in order
//      and starts too.
//   4. The deploy's index.html has no comments and the same inline code.
//   5. app.js needs nothing newer than ES2018.
//   6. A module that breaks a rule of tools/app_rules.js is refused.
//   7. Each stylesheet is its sources but for comments and whitespace, and
//      site.js and the other scripts have their sources' tokens.
//
//     node tests/test_web_build.js
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const acorn = require("../tools/vendor/acorn.js");
const app = require("../tools/app_src.js");
const { RETIRED, SCRIPTS, SITE_JS, outputs, stripHtml } = require("../tools/web_build.js");
const css = require("../tools/css_src.js");
const { faults } = require("../tools/app_rules.js");
const { boot } = require("../tools/fake_dom.js");

const ROOT = path.join(__dirname, "..");
const { plain: check, fails } = require("./_check.js");

// Each token's text, marked when a line break comes before it.
function tokens(code) {
  const list = [];
  acorn.parse(code, { ecmaVersion: "latest", onToken: list });
  list.pop();   // the end of the file: a break before it is no part of the code
  let end = 0;
  return list.map((t) => {
    const broken = end && /[\n\r\u2028\u2029]/.test(code.slice(end, t.start)) ? "\n" : "";
    end = t.end;
    return broken + code.slice(t.start, t.end);
  });
}
const same = (a, b) => a.length === b.length && a.every((t, i) => t === b[i]);

const source = app.read(ROOT);
const built = outputs(ROOT);
check(same(tokens(source), tokens(built["app.js"])), "app.js has the source's tokens and line breaks");
const comments = (code) => {
  const list = [];
  acorn.parse(code, { ecmaVersion: "latest", onComment: list });
  return list.length;
};
check(comments(source) > 0 && comments(built["app.js"]) === 0, "and none of its comments: " + comments(built["app.js"]) + " left");

const dir = fs.mkdtempSync(path.join(os.tmpdir(), "ct-web-build-"));
function drawn(name, code) {
  const file = path.join(dir, name);
  fs.writeFileSync(file, code);
  const d = boot({ storage: { "ct:nux": "9" }, appPath: file });
  const out = JSON.stringify([Object.keys(d.registry).sort(),
    ...["hint-body", "clue-list", "grid"].map((id) => d.registry[id] && d.registry[id].innerHTML)]);
  d.stop();
  return out;
}
const want = drawn("source.js", source);
check(drawn("app.js", built["app.js"]) === want, "app.js boots to the page the source boots to");
check(RETIRED.length === 7 && drawn("retired.js", RETIRED.map((n) => built[n]).join("\n")) === want,
  "so do the seven retired names, loaded in an old page's order");
fs.rmSync(dir, { recursive: true });

const html = fs.readFileSync(path.join(ROOT, "index.html"), "utf8");
const small = stripHtml(html);
// Code only: a script with a type (ld+json) is data, and acorn cannot read it.
// A comment is matched too, so that a script inside one is passed over.
const scripts = (page) => [...page.matchAll(/<!--[\s\S]*?-->|<script(?![^>]*\b(?:src|type)=)[^>]*>([\s\S]*?)<\/script>/g)]
  .map((m) => m[1] || "").filter((body) => body.trim());
const before = scripts(html), after = scripts(small);
check(before.length > 0 && before.length === after.length && before.every((body, i) => same(tokens(body), tokens(after[i]))),
  "the published page's inline scripts keep their tokens: " + before.length);
check(!small.includes("<!--") && !small.includes("/*") && small.length < html.length,
  "and it has no comments: " + small.length + " of " + html.length);
// Every tag outside a comment; a script or style element counts as its opening tag.
const tags = (page) => [...page.matchAll(/<!--[\s\S]*?-->|<(script|style)\b([^>]*)>[\s\S]*?<\/\1>|<[^>]+>/g)]
  .filter((m) => !m[0].startsWith("<!--")).map((m) => (m[1] ? `<${m[1]}${m[2]}>` : m[0]));
check(same(tags(html), tags(small)), "and the same tags");

let old = "";
try { acorn.parse(built["app.js"], { ecmaVersion: 2018 }); } catch (e) { old = e.message; }
check(!old, "app.js parses as ES2018 " + old);

// Two modules, a before b, and the one fault each pair has.
const wrong = (a, b) => faults([{ file: "m/a.js", text: a }, { file: "m/b.js", text: b }]).join("; ");
const RULES = [
  ["", "export const x = 1;\nexport function f() { return g; }", 'import { f, x } from "./a.js";\nconst g2 = () => f(x);'],
  ["", 'import { g } from "./b.js";\nexport const f = () => g();', 'import { f } from "./a.js";\nexport function g() { return f; }'],
  ["exports other than", "const x = 1;\nexport { x };", ""],
  ["exports other than", "export default 1;", ""],
  ["renames x to y", "export const x = 1;", 'import { x as y } from "./a.js";\ny();'],
  ["other than by name", "export const x = 1;", 'import * as a from "./a.js";\na.x();'],
  ["declares x, as m/a.js does", "const x = 1;", "const x = 2;"],
  ["without importing it", "export const x = 1;", "const f = () => x;"],
  ["does not export", "const x = 1;", 'import { x } from "./a.js";\nconst f = () => x;'],
  ["does not list", 'import { x } from "./c.js";\nx();', ""],
  ["does not use it", "export const x = 1;", 'import { x } from "./a.js";'],
  ["nothing imports", "export const x = 1;", ""],
  ["assigns x, an import", "export let x = 1;", 'import { x } from "./a.js";\nconst f = () => { x = 2; };'],
  ["before m/b.js has set it", 'import { x } from "./b.js";\nconst y = x + 1;', "export const x = 1;"],
  ["before m/b.js has set it", 'import { f } from "./b.js";\nf();', "const x = 1;\nexport function f() { return x; }"],
  ["imports its way back", 'import { f } from "./b.js";\nexport const x = () => f;', 'import { x } from "./a.js";\nexport function f() {}\nconst y = [x];'],
];
for (const [want, a, b] of RULES) {
  const got = wrong(a, b);
  check(want ? got.includes(want) : !got.replace(/[^;]*(exports g|exports f), which nothing imports/g, ""), (want || "sound modules pass") + ": " + got);
}
const [first, ...rest] = app.modules(ROOT);
check(!faults([first, ...rest]).length && faults([...rest, first]).some((f) => f.includes("before web/app/state.js has set it")),
  "the app's own modules keep the rules, and not in another order");

// Strings, comments and runs of whitespace, read in one pass, so a "/*" in a string is the string's.
const plainCss = (text) => text.replace(/("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(?:\/\*[\s\S]*?\*\/|\s)+/g,
  (m, string) => string || " ").trim();
for (const [name, files] of [...Object.entries(css.SHEETS), ["style.css", css.ALL]]) {
  const src = css.read(ROOT, files);
  check(plainCss(built[name]) === plainCss(src), name + " is " + files.join(" + ") + " but for comments and whitespace");
  check(src.includes("/*") && !built[name].includes("/*"), "and none of their comments");
}
const web = (name) => fs.readFileSync(path.join(ROOT, "web", name), "utf8");
for (const name of SCRIPTS) check(same(tokens(web(name)), tokens(built[name])), name + " has its source's tokens and line breaks");
check(same(tokens(SITE_JS.map(web).join("\n")), tokens(built["site.js"])), "site.js is " + SITE_JS.join(", ") + " in that order");

process.exit(fails.length ? 1 : 0);
