// What a module of web/app/ may not do, read off its syntax tree. tools/web_build.js refuses to build an app that
// breaks one: the modules ship joined into one function (tools/app_src.js), where a missing import or a name used
// twice would work, or fail, in ways the source does not show.
//
//   - Exports are named and stand on the declaration; an import keeps the name it was exported under.
//   - No two top-level names of the app are alike, and no name is used, imported or exported without need.
//   - An imported name is never assigned.
//   - Code that runs while the app loads reads a `const`, `let` or `class` only below its declaration, and one of
//     another module only when that module does not import its way back (imports may circle otherwise).
"use strict";
const path = require("path");
const acorn = require("./vendor/acorn.js");

const isFunction = (n) => /Function/.test(n.type);
// What these are handed runs later, not while the app loads.
const LATER = /^(addEventListener|setTimeout|setInterval|requestAnimationFrame|when|then)$/;

function children(node) {
  const out = [];
  for (const key of Object.keys(node)) {
    for (const v of Array.isArray(node[key]) ? node[key] : [node[key]]) if (v && typeof v.type === "string") out.push(v);
  }
  return out;
}

// The names a pattern binds.
function bound(p) {
  if (!p) return [];
  if (p.type === "Identifier") return [p.name];
  if (p.type === "ObjectPattern") return p.properties.flatMap((x) => bound(x.value || x.argument));
  if (p.type === "ArrayPattern") return p.elements.flatMap(bound);
  return bound(p.left || p.argument);
}

function declared(n) {
  if (n.type === "VariableDeclaration") return n.declarations.flatMap((d) => bound(d.id));
  return (n.type === "FunctionDeclaration" || n.type === "ClassDeclaration") ? [n.id.name] : [];
}

// Every `var` under `node`, functions apart.
const vars = (node) => (isFunction(node) ? [] : (node.type === "VariableDeclaration" && node.kind === "var" ? declared(node) : [])
  .concat(children(node).flatMap(vars)));

/* The names a top-level statement takes from outside itself: name -> { now, run, write }. `now`: read when the
   statement runs, not inside a function it only defines. `run`: called then, or handed to a call. With `running`, the
   statement is a function (or a name for one) and the question is asked of a call to it. */
function uses(statement, running) {
  const found = new Map();
  function name(id, scopes, now, how) {
    if (scopes.some((s) => s.has(id))) return;
    const u = found.get(id) || { now: false, run: false, write: false };
    if (now) u.now = true;
    if (now && how === "run") u.run = true;
    if (how === "write") u.write = true;
    found.set(id, u);
  }
  function pattern(p, scopes, now, how) {
    if (!p) return;
    if (p.type === "Identifier") { if (how) name(p.name, scopes, now, how); return; }
    if (p.type === "ObjectPattern") {
      p.properties.forEach((x) => {
        if (x.computed) walk(x.key, scopes, now);
        pattern(x.value || x.argument, scopes, now, how);
      });
    } else if (p.type === "ArrayPattern") p.elements.forEach((x) => pattern(x, scopes, now, how));
    else if (p.type === "RestElement") pattern(p.argument, scopes, now, how);
    else if (p.type === "AssignmentPattern") { pattern(p.left, scopes, now, how); walk(p.right, scopes, now); }
    else walk(p, scopes, now);
  }
  function block(list, scopes, now, names = []) {
    const inner = [new Set(names.concat(list.flatMap(declared)))].concat(scopes);
    list.forEach((n) => walk(n, inner, now));
  }
  function func(n, scopes, now) {
    const own = [...(n.type === "FunctionExpression" && n.id ? [n.id.name] : []), ...n.params.flatMap(bound),
                 ...(n.body.type === "BlockStatement" ? n.body.body.flatMap(vars) : [])];
    if (n.type !== "ArrowFunctionExpression") own.push("arguments");
    const inner = [new Set(own)].concat(scopes);
    n.params.forEach((p) => pattern(p, inner, now));
    if (n.body.type === "BlockStatement") block(n.body.body, inner, now);
    else walk(n.body, inner, now, "run");
  }
  // `how` is "run" where the value of the expression is called or handed to a call.
  function walk(n, scopes, now, how) {
    if (!n) return;
    if (isFunction(n)) { func(n, scopes, now && how === "run"); return; }
    switch (n.type) {
      case "Identifier": name(n.name, scopes, now, how); return;
      case "MemberExpression":
        walk(n.object, scopes, now);
        if (n.computed) walk(n.property, scopes, now);
        return;
      case "Property": case "PropertyDefinition": case "MethodDefinition":
        if (n.computed) walk(n.key, scopes, now);
        walk(n.value, scopes, now);
        return;
      case "CallExpression": case "NewExpression": {
        const c = n.callee, later = LATER.test(c.name || (c.property && c.property.name) || "");
        walk(c, scopes, now, "run");
        n.arguments.forEach((a) => walk(a, scopes, now, later ? "" : "run"));
        return;
      }
      case "AssignmentExpression":
        if (n.left.type === "Identifier" && n.operator !== "=") name(n.left.name, scopes, now);
        pattern(n.left, scopes, now, "write");
        walk(n.right, scopes, now);
        return;
      case "UpdateExpression":
        if (n.argument.type === "Identifier") name(n.argument.name, scopes, now, "write");
        else walk(n.argument, scopes, now);
        return;
      case "VariableDeclaration":
        n.declarations.forEach((d) => { pattern(d.id, scopes, now); walk(d.init, scopes, now); });
        return;
      case "ClassDeclaration": case "ClassExpression":
        walk(n.superClass, scopes, now);
        walk(n.body, n.id ? [new Set([n.id.name])].concat(scopes) : scopes, now);
        return;
      case "BlockStatement": block(n.body, scopes, now); return;
      case "SwitchStatement":
        walk(n.discriminant, scopes, now);
        block(n.cases.flatMap((c) => (c.test ? [c.test] : []).concat(c.consequent)), scopes, now);
        return;
      case "ForStatement": case "ForInStatement": case "ForOfStatement": {
        const head = n.init || n.left;
        const inner = head && head.type === "VariableDeclaration" ? [new Set(declared(head))].concat(scopes) : scopes;
        if (n.left && n.left.type !== "VariableDeclaration") pattern(n.left, scopes, now, "write");
        children(n).forEach((c) => { if (c !== n.left || c.type === "VariableDeclaration") walk(c, inner, now); });
        return;
      }
      case "CatchClause": block(n.body.body, scopes, now, bound(n.param)); return;
      case "LabeledStatement": walk(n.body, scopes, now); return;
      case "BreakStatement": case "ContinueStatement": return;
      default: children(n).forEach((c) => walk(c, scopes, now, /^(Conditional|Logical|Sequence|Spread|Chain|Paren)/.test(n.type) ? how : ""));
    }
  }
  const outer = [new Set(vars(statement).filter(() => statement.type !== "VariableDeclaration"))];
  if (isFunction(statement)) func(statement, outer, !!running);
  else if (running) walk(statement.declarations && statement.declarations[0].init, outer, true, "run");
  else walk(statement, outer, true);
  declared(statement).forEach((d) => { if (found.has(d) && !found.get(d).write && !found.get(d).now) found.delete(d); });
  return found;
}

/* Everything wrong with `modules` ([{ file, text }], in the order they are joined), a line each. */
function faults(modules) {
  const out = [];
  const owner = new Map();       // top-level name -> { file, at, hoisted, exported, uses }
  const parsed = modules.map(({ file, text }) => {
    const say = (what) => out.push(`${file}: ${what}`);
    const mod = { file, say, imports: new Map(), statements: [] };
    for (const node of acorn.parse(text, { ecmaVersion: "latest", sourceType: "module" }).body) {
      if (node.type === "ImportDeclaration") {
        const from = path.posix.join(path.posix.dirname(file), node.source.value);
        if (!node.specifiers.length) say(`imports nothing from ${from}`);
        for (const s of node.specifiers) {
          if (s.type !== "ImportSpecifier") say(`imports ${s.local.name} from ${from} other than by name`);
          else if (s.imported.name !== s.local.name) say(`renames ${s.imported.name} to ${s.local.name}`);
          mod.imports.set(s.local.name, from);
        }
        continue;
      }
      if (/^Export/.test(node.type) && !(node.type === "ExportNamedDeclaration" && node.declaration)) {
        say("exports other than by the word before a declaration");
        continue;
      }
      const code = node.declaration || node, used = uses(code);
      mod.statements.push({ at: owner.size, used });
      for (const name of declared(code)) {
        if (owner.has(name)) say(`declares ${name}, as ${owner.get(name).file} does`);
        else owner.set(name, { file, hoisted: code.type === "FunctionDeclaration", at: owner.size, exported: code !== node, code });
      }
    }
    return mod;
  });

  const files = new Map(parsed.map((m) => [m.file, m]));
  const wanted = new Set();
  for (const { file, say, imports, statements } of parsed) {
    const free = new Map();
    for (const { used } of statements) for (const [name, u] of used) free.set(name, (free.get(name) || false) || u.write);
    for (const [name, from] of imports) {
      const o = owner.get(name);
      if (!files.has(from)) say(`imports from ${from}, which tools/app_src.js does not list`);
      else if (!o || o.file !== from || !o.exported) say(`imports ${name}, which ${from} does not export`);
      if (!free.has(name)) say(`imports ${name} and does not use it`);
      if (free.get(name)) say(`assigns ${name}, an import`);
      wanted.add(name);
    }
    for (const name of free.keys()) {
      if (owner.has(name) && owner.get(name).file !== file && !imports.has(name)) say(`uses ${name} of ${owner.get(name).file} without importing it`);
    }
  }
  for (const [name, o] of owner) {
    if (o.exported && !declared(o.code).some((d) => wanted.has(d))) out.push(`${o.file}: exports ${name}, which nothing imports`);
  }

  // The modules each one imports, however far.
  const reach = new Map(parsed.map((m) => [m.file, new Set()]));
  for (const [file, seen] of reach) {
    const queue = [file];
    while (queue.length) {
      const m = files.get(queue.pop());
      for (const from of m ? m.imports.values() : []) if (!seen.has(from)) { seen.add(from); queue.push(from); }
    }
  }
  for (const { file, say, statements } of parsed) {
    for (const { at, used } of statements) {
      // Names read when this statement runs, through the functions it runs.
      const queue = [...used].filter(([, u]) => u.now).map(([name, u]) => [name, u.run]), seen = new Set();
      while (queue.length) {
        const [name, run] = queue.pop(), o = owner.get(name);
        if (!o || seen.has(name + run)) continue;
        seen.add(name + run);
        if (!o.hoisted && o.at >= at) say(`reads ${name} while loading, before ${o.file} has set it`);
        if (!o.hoisted && o.file !== file && reach.get(o.file).has(file)) say(`reads ${name} while loading, and ${o.file} imports its way back`);
        if (run) for (const [next, u] of uses(o.code, true)) if (u.now) queue.push([next, u.run]);
      }
    }
  }
  return [...new Set(out)];
}

module.exports = { faults, uses, declared };
