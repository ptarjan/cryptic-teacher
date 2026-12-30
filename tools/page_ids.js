// The ids the app asks the page for by name that nothing puts there: not index.html, and not the app's own markup.
//
// In the browser `$("such-an-id")` is then null and the line that uses it throws. The tests' fake pages make up any
// element that is asked for, so none of them can see it: on 29 Dec 2026 no puzzle opened for 40 minutes.
// tests/test_page_ids.js asks.
"use strict";
const acorn = require("./vendor/acorn.js");
const { stripHtml } = require("./web_build.js");
const { dropElements } = require("./strip_html.js");

const ATTRIBUTE = /\bid="([^"$]+)"/g;
const text = (n) => (n && n.type === "Literal" && typeof n.value === "string" ? n.value
  : n && n.type === "TemplateLiteral" && !n.expressions.length ? n.quasis[0].value.cooked : null);
const isLookup = (n) => n.type === "CallExpression" && (n.callee.type === "Identifier" ? n.callee.name === "$"
  : n.callee.type === "MemberExpression" && n.callee.property.name === "getElementById");

function walk(node, visit) {
  visit(node);
  for (const v of Object.values(node).flat()) if (v && typeof v.type === "string") walk(v, visit);
}

/* What one module asks for, as [id, line], and the ids it makes. A list of names gone through with a function that
   looks each up (`["a", "b"].forEach((id) => $(id)...)`) asks for all of them. */
function read(code) {
  const asked = [], made = new Set();
  walk(acorn.parse(code, { ecmaVersion: "latest", sourceType: "module", locations: true }), (n) => {
    if (isLookup(n) && text(n.arguments[0]) !== null) asked.push([text(n.arguments[0]), n.loc.start.line]);
    if (n.type === "CallExpression" && n.callee.type === "MemberExpression" && n.callee.object.type === "ArrayExpression") {
      const each = n.arguments[0], name = each && each.params && each.params[0] && each.params[0].name;
      let looked = false;
      if (name) walk(each.body, (m) => { looked = looked || (isLookup(m) && m.arguments[0].name === name); });
      if (looked) n.callee.object.elements.forEach((e) => { if (text(e) !== null) asked.push([text(e), e.loc.start.line]); });
    }
    const markup = n.type === "TemplateElement" ? n.value.cooked : text(n);
    if (markup) for (const m of markup.matchAll(ATTRIBUTE)) made.add(m[1]);
    if (n.type === "AssignmentExpression" && n.left.type === "MemberExpression" && n.left.property.name === "id"
        && text(n.right)) made.add(text(n.right));
  });
  return { asked, made };
}

/* `page`: index.html's text. `modules`: { file: code } of web/app/. A line for each id asked for and never there. */
function missing(page, modules) {
  const markup = dropElements(stripHtml(page), "script", "style");
  const there = new Set([...markup.matchAll(ATTRIBUTE)].map((m) => m[1]));
  const found = Object.entries(modules).map(([file, code]) => [file, read(code)]);
  found.forEach(([, { made }]) => made.forEach((id) => there.add(id)));
  return found.flatMap(([file, { asked }]) => asked.filter(([id]) => !there.has(id))
    .map(([id, line]) => `${file}:${line} asks for #${id}, which neither index.html nor the app has`));
}

module.exports = { missing, read };
