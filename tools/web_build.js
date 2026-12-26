#!/usr/bin/env node
// Builds the app the site ships: web/app/ joined in order (tools/app_src.js) into one classic script with the
// comments removed, written to app.js at the root (git-ignored; tools/stamp_assets.py runs this).
//
//     node tools/web_build.js                  # app.js and the retired names, at the root
//     node tools/web_build.js --html FILE      # remove the comments from a page, in place (the deploy)
//
// The retired names are what a page cached from before app.js still asks for: it loads the seven in this order,
// so the last holds the whole app and the other six are empty.
"use strict";
const fs = require("fs");
const path = require("path");
const acorn = require("./vendor/acorn.js");
const app = require("./app_src.js");
const { faults } = require("./app_rules.js");

const ROOT = path.join(__dirname, "..");
const RETIRED = ["app-core.js", "app-view.js", "app-play.js", "app-teach.js", "app-paint.js", "app-picker.js",
                 "app-boot.js"];

/* `code` without its comments and indentation. Only what lies between two tokens is rewritten, so strings and
   templates are untouched; a gap that held a line break keeps one, so semicolon insertion reads it as before. */
function strip(code) {
  const tokens = [];
  acorn.parse(code, { ecmaVersion: "latest", allowHashBang: true, onToken: tokens });
  let out = "", end = 0;
  for (const t of tokens) {
    const gap = code.slice(end, t.start);
    if (out && gap) out += /[\n\r\u2028\u2029]/.test(gap) ? "\n" : " ";
    out += code.slice(t.start, t.end);
    end = t.end;
  }
  return out + "\n";
}

/* An inline script or style element without its comments; data and empty scripts stay as they are. */
function stripElement([all, open, tag, attrs, body, close]) {
  if (tag === "style") {
    return open + body.replace(/("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\/\*[\s\S]*?\*\//g,
      (m, string) => string || " ") + close;
  }
  const type = (attrs.match(/\btype="([^"]*)"/) || [])[1];
  if (!body.trim() || (type && type !== "text/javascript")) return all;
  return open + strip(body) + close;
}

/* A page without its HTML comments, or the comments of its inline scripts and styles. It walks from one comment or
   element to the next, so what looks like a comment inside an element is that element's own. */
function stripHtml(html) {
  let out = "", end = 0;
  for (const m of html.matchAll(/<!--[\s\S]*?-->|(<(script|style)\b([^>]*)>)([\s\S]*?)(<\/\2>)/g)) {
    out += html.slice(end, m.index) + (m[1] ? stripElement(m) : "");
    end = m.index + m[0].length;
  }
  return out + html.slice(end);
}

/* {file name: contents} of everything the build writes. Throws on a module that breaks a rule (tools/app_rules.js). */
function outputs(root) {
  const wrong = faults(app.modules(root));
  if (wrong.length) throw new Error("web/app/ breaks a module rule:\n  " + wrong.join("\n  "));
  const built = strip(app.read(root));
  const out = { "app.js": built };
  for (const name of RETIRED) out[name] = name === RETIRED[RETIRED.length - 1] ? built : "";
  return out;
}

if (require.main === module) {
  const [flag, file] = process.argv.slice(2);
  if (flag === "--html" && file) {
    fs.writeFileSync(file, stripHtml(fs.readFileSync(file, "utf8")));
  } else if (!flag) {
    // Renamed into place: a reader never sees half a file.
    for (const [name, text] of Object.entries(outputs(ROOT))) {
      const part = path.join(ROOT, `.${name}.${process.pid}.part`);
      fs.writeFileSync(part, text);
      fs.renameSync(part, path.join(ROOT, name));
    }
  } else {
    console.error("usage: node tools/web_build.js [--html FILE]");
    process.exit(2);
  }
}

module.exports = { RETIRED, outputs, strip, stripHtml };
