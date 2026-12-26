// What tools/web_build.js ships is the source without its comments, and it starts:
//
//   1. app.js has the source's tokens, in order, with a line break wherever the
//      source had one between two of them (semicolon insertion reads those).
//   2. app.js boots and draws what the joined source draws.
//   3. A page cached from before app.js loads the seven retired names in order
//      and starts too.
//   4. The deploy's index.html has no comments and the same inline code.
//
//     node tests/test_web_build.js
"use strict";
const fs = require("fs");
const os = require("os");
const path = require("path");
const acorn = require("../tools/vendor/acorn.js");
const app = require("../tools/app_src.js");
const { RETIRED, outputs, stripHtml } = require("../tools/web_build.js");
const { boot } = require("../tools/fake_dom.js");

const ROOT = path.join(__dirname, "..");
let failures = 0;
const check = (ok, msg) => { console.log((ok ? "ok   " : "FAIL ") + msg); if (!ok) failures++; };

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
check(built["app.js"].length < source.length * 0.7, "and its comments are gone: " + built["app.js"].length + " of " + source.length);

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
const scripts = (page) => [...page.replace(/<!--[\s\S]*?-->/g, "").matchAll(/<script(?![^>]*\b(?:src|type)=)[^>]*>([\s\S]*?)<\/script>/g)]
  .map((m) => m[1]).filter((body) => body.trim());
const before = scripts(html), after = scripts(small);
check(before.length > 0 && before.length === after.length && before.every((body, i) => same(tokens(body), tokens(after[i]))),
  "the published page's inline scripts keep their tokens: " + before.length);
check(!small.includes("<!--") && !small.includes("/*") && small.length < html.length,
  "and it has no comments: " + small.length + " of " + html.length);
const tags = (page) => page.replace(/<!--[\s\S]*?-->/g, "").replace(/<(script|style)\b([^>]*)>[\s\S]*?<\/\1>/g, "<$1$2>")
  .match(/<[^>]+>/g);
check(same(tags(html), tags(small)), "and the same tags");

process.exit(failures ? 1 : 0);
