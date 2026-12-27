# Old against new, for the split of style.css. LAB_JOB 0: every page of the old tree, digested. 1: of the new
# tree, digested, and the dropped and reordered rules checked against every element of every page. 2: computed
# styles of the app and one page of each kind, both trees, in a browser.
set -Eeuo pipefail
trap 'echo "FAILED at line $LINENO: $BASH_COMMAND"' ERR
BRANCH=claude/cloud-worker-vnbyfd
W=$RUNNER_TEMP/w; mkdir -p "$W"; cd "$W"
git clone -q --filter=blob:none --no-checkout "https://x-access-token:$TOKEN@github.com/ptarjan/cryptic-teacher" repo
cd repo
NEW=b4e2cee64a5a771442872ef113ae828d2629ae38
OLD=6ba13bc49d94608ac049260d4f05acab23e86208
echo "OLD=$OLD NEW=$NEW"

tree() { git worktree add -q --detach "$W/$1" "$2"; }
index() { (cd "$W/$1" && python3 tools/build_abbreviations.py >/dev/null && CT_ALLOW_PLAIN_REINDEX=1 python3 tools/fetch_puzzle.py --reindex >"$W/$1.reindex" 2>&1) || { tail -30 "$W/$1.reindex"; return 1; }; }
build() { local t=$1; shift; (cd "$W/$t" && CT_ALLOW_PLAIN_REINDEX=1 python3 tools/build_seo_pages.py "$@" >"$W/$t.pages" 2>&1) || { tail -40 "$W/$t.pages"; return 1; }; tail -5 "$W/$t.pages"; }

cat > "$W/digest.py" <<'PY'
import collections, hashlib, os, re, sys
from multiprocessing import get_context
Pool = get_context("fork").Pool
root = sys.argv[1]
CUT = re.compile(r'<link rel="stylesheet" href="[^"]*(?:style|site)\.css[^"]*">\n?|<script src="[^"]*(?:reader|analytics|appnav|site)\.js[^"]*"></script>\n?')
LANDING = re.compile(r'landing\.js\?v=[0-9a-f]+')
CSS = re.compile(r'<link rel="stylesheet" href="[^"]*(?:style|site)\.css')
TAG = re.compile(r'<([a-zA-Z][\w-]*)((?:\s+[\w:-]+(?:="[^"]*")?)*)\s*/?>')
OG = re.compile(r'property="og:image" content="([^"]*)"')

def kind(rel):
    p = rel.split('/')
    if p[0] != 'puzzles': return p[0] if len(p) > 1 else 'root'
    if len(p) == 2: return 'puzzles-hub'
    if p[1] == 'series': return 'series'
    return 'redirect' if p[1].isdigit() else 'puzzle'

def one(rel):
    t = open(os.path.join(root, rel), encoding='utf-8').read()
    norm = LANDING.sub('landing.js', CUT.sub('', t))
    sigs = set()
    for m in TAG.finditer(t):
        c = re.search(r'\sclass="([^"]*)"', m.group(2)); i = re.search(r'\sid="([^"]*)"', m.group(2))
        sigs.add((m.group(1).lower(), tuple(sorted(c.group(1).split())) if c else (),
                  i.group(1) if i and not re.match(r'\d+-(across|down)', i.group(1)) else ''))
    return (rel, hashlib.sha256(norm.encode()).hexdigest(), bool(CSS.search(t)), OG.findall(t), sigs)

files = []
for d, dirs, names in os.walk(root):
    rel = os.path.relpath(d, root)
    if rel == '.': dirs[:] = [x for x in dirs if x in ('puzzles', 'learn', 'abbreviations', 'indicators', 'difficulty', 'enjoyment', 'setters', 'progress', 'showcase')]
    files += [os.path.normpath(os.path.join(rel, n)) for n in names if n.endswith('.html') and rel != '.']
files.sort()
with Pool(4) as pool:
    rows = pool.map(one, files, chunksize=50)
by = collections.defaultdict(hashlib.sha256); n = collections.Counter(); linked = collections.Counter(); og = hashlib.sha256(); sigs = set()
for rel, h, css, ogs, s in rows:
    k = kind(rel); by[k].update(f'{rel} {h}\n'.encode()); n[k] += 1; linked[k] += css
    og.update(f'{rel} {ogs}\n'.encode()); sigs |= s
print('PAGES', len(rows), 'link a stylesheet', sum(linked.values()))
for k in sorted(by): print('DIGEST', k, n[k], 'styled', linked[k], by[k].hexdigest()[:16])
print('OGIMAGES', og.hexdigest()[:16])
import pickle
pickle.dump(sigs, open(sys.argv[2], 'wb'))
PY

cat > "$W/rules.py" <<'PY'
# The new tree's dropped and reordered rules, against every element the content pages hold.
import pickle, re, subprocess, sys
new, sigs = sys.argv[1], pickle.load(open(sys.argv[2], 'rb'))
old_css = subprocess.run(['git', '-C', new, 'show', sys.argv[3] + ':style.css'], capture_output=True, text=True, check=True).stdout
strip = lambda s: re.sub(r'("(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\')|/\*.*?\*/', lambda m: m.group(1) or ' ', s, flags=re.S)

def rules(text, ctx=()):
    text = strip(text); i = 0
    while True:
        j = text.find('{', i)
        if j < 0: return
        d = 1; k = j + 1
        while d:
            d += {'{': 1, '}': -1}.get(text[k], 0); k += 1
        head = ' '.join(text[i:j].split()); body = text[j + 1:k - 1]; i = k
        if head.startswith('@keyframes'): continue
        if head.startswith('@') and not head.startswith('@view'):
            yield from rules(body, ctx + (head,)); continue
        d = 0; cur = ''
        for c in head + ',':
            d += (c in '([') - (c in ')]')
            if c == ',' and not d:
                yield (ctx, cur.strip(), ' '.join(body.split())); cur = ''
            else: cur += c

# What the content pages' scripts add.
SCRIPT = {'standalone', 'kbd-up', 'tabbar', 'app-back', 's-landed', 's-find', 's-find-said'}
classes = {c for _, cs, _ in sigs for c in cs} | SCRIPT
ids = {i for _, _, i in sigs if i}
tags = {t for t, _, _ in sigs} | {'nav', 'a', 'svg', 'path', 'rect', 'circle', 'span', 'label', 'input', 'p'}
js = ''.join(open(f'{new}/web/{n}.js').read() for n in ('landing', 'appnav'))
added = set(re.findall(r'(?:className = "|classList\.(?:add|toggle)\(")([\w -]+)"', js))
assert {c for a in added for c in a.split()} <= SCRIPT, added

def could_match(sel):
    if ':not(.static-page)' in sel: return False   # every content page's body has it
    s = re.sub(r':(?:not|is|has|where)\((?:[^()]|\([^()]*\))*\)', '', sel)
    attr = re.findall(r'\[id\^="([^"]+)"\]', s)
    if attr and not any(i.startswith(attr[0]) for i in ids): return False
    s = re.sub(r'\[[^\]]*\]|::?[\w-]+(?:\([^)]*\))?', '', s)
    return (set(re.findall(r'\.([a-zA-Z_][\w-]*)', s)) <= classes and set(re.findall(r'#([\w-]+)', s)) <= ids
            and set(re.findall(r'(?:^|[\s>+~])([a-z][\w-]*)', s)) <= tags)

old = list(rules(old_css))
sheet = lambda *names: list(rules('\n'.join(open(f'{new}/web/{n}.css').read() for n in names)))
site, app = sheet('shared', 'site'), sheet('shared', 'app')
dropped = [r for r in old if r not in set(site)]
bad = [r for r in dropped if could_match(r[1])]
print('RULES old', len(old), 'site', len(site), 'app', len(app), 'dropped from site.css', len(dropped),
      'of them could match a content page', len(bad))
for r in bad: print('  SITE-DROP', r[1])
appsrc = open(f'{new}/index.html').read() + ''.join(open(p).read() for p in __import__('glob').glob(f'{new}/web/app/*.js'))
words = {w for m in re.finditer(r'''(?:class(?:Name)?\s*[=:]\s*|classList\.\w+\()\\?["'`]([^"'`<>]*)''', appsrc) for w in m.group(1).split()}
words |= set(re.findall(r'''id=\\?["']([\w-]+)''', appsrc))
for r in old:
    if r in set(app): continue
    t = set(re.findall(r'[.#]([a-zA-Z_][\w-]*)', re.sub(r'\[[^\]]*\]|:not\([^)]*\)', '', r[1])))
    if t and t <= words: print('  APP-DROP may match', r[1])
print('RULES dropped from app.css', len([r for r in old if r not in set(app)]))

# Pairs whose order changed, at equal specificity with a property in common: does one element take both?
def spec(s):
    s = re.sub(r':(?:not|is|has)\(([^()]*)\)', lambda m: ' ' + m.group(1).split(',')[0], s)
    a = len(re.findall(r'#[\w-]+', s)); s = re.sub(r'#[\w-]+', '', s)
    b = len(re.findall(r'\.[\w-]+|\[[^\]]*\]|(?<!:):(?!:)[\w-]+', s))
    s = re.sub(r'\.[\w-]+|\[[^\]]*\]|::?[\w-]+(\([^)]*\))?', '', s)
    return (a, b, len(re.findall(r'(?:^|[\s>+~])[a-z][\w-]*', s)))
SHORT = {'font': ['line-height'], 'inset': ['top', 'left', 'right', 'bottom'], 'gap': ['column-gap', 'row-gap']}
def props(b):
    p = {d.split(':', 1)[0].strip() for d in b.split(';') if ':' in d}
    return p | {y for x in p for y in SHORT.get(x, ())}
def overlap(a, b): return any(x == y or x.startswith(y + '-') or y.startswith(x + '-') for x in a for y in b)
def last(s):
    s = re.split(r'[\s>+~]+', re.sub(r'\([^()]*\)', '', s).strip())[-1]
    pe = tuple(re.findall(r'::[\w-]+', s)); s = re.sub(r'::?[\w-]+|\[[^\]]*\]', '', s)
    tag = re.match(r'[a-z][\w-]*', s)
    return (tag and tag.group(0), set(re.findall(r'\.([\w-]+)', s)), set(re.findall(r'#([\w-]+)', s)), pe)
def takes(sig, k):
    t, cs, i = sig
    return (not k[0] or k[0] == t) and k[1] <= set(cs) and all(x == i for x in k[2])
pos = {}
for n, r in enumerate(site): pos.setdefault(r, n)
kept = [r for r in old if r in pos]
extra = [(t, cs + (s,), i) for t, cs, i in sigs for s in SCRIPT]
every = list(sigs) + extra
swapped = hits = 0
for x, a in enumerate(kept):
    for b in kept[x + 1:]:
        if pos[a] < pos[b] or spec(a[1]) != spec(b[1]) or not overlap(props(a[2]), props(b[2])): continue
        ka, kb = last(a[1]), last(b[1])
        if ka[3] != kb[3]: continue
        swapped += 1
        both = [s for s in every if takes(s, ka) and takes(s, kb)]
        # An ancestor neither page has makes a rule idle.
        if both and could_match(a[1]) and could_match(b[1]):
            hits += 1; print('  ORDER', a[1], '<->', b[1], both[:2])
print('ORDER reordered pairs', swapped, 'taken by one content element', hits)
PY

case $LAB_JOB in
0|1)
  if [ "$LAB_JOB" = 0 ]; then t=old; tree $t "$OLD"; else t=new; tree $t "$NEW"; fi
  index $t; echo "indexed at $(date +%T)"
  build $t; echo "built at $(date +%T)"
  python3 "$W/digest.py" "$W/$t" "$W/$t.sigs"
  [ "$t" = old ] || python3 "$W/rules.py" "$W/new" "$W/new.sigs" "$OLD"
  ;;
2)
  tree old "$OLD"; tree new "$NEW"
  index old; echo "indexed at $(date +%T)"
  cd "$W"
  # Same puzzles in both trees: the second takes the first's generated data.
  (cd old && git ls-files -o -i --exclude-standard -z puzzles abbreviations.js idx.js | tar --null -T - -cf -) | (cd new && tar -xf -)
  echo "copied at $(date +%T)"
  build old --reuse-first --render-limit 300; build new --reuse-first --render-limit 300; echo "built at $(date +%T)"
  cd "$W"
  (cd new && node tools/web_build.js)
  # The old app is built from its own tree.
  (cd old && node tools/web_build.js)
  mkdir -p "$W/pw"; (cd "$W/pw" && npm i --silent playwright-core@1.56.1 >/dev/null)
  cat > "$W/pw/styles.js" <<'JS'
const { chromium } = require("playwright-core");
const fs = require("fs"), path = require("path"), http = require("http"), zlib = require("zlib");
const W = process.env.W;
const TYPES = { ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".webmanifest": "application/manifest+json", ".gz": "application/gzip" };
function serve(dir) {
  const s = http.createServer((req, res) => {
    let rel = decodeURIComponent(req.url.split(/[?#]/)[0]);
    if (rel.endsWith("/")) rel += "index.html";
    let p = path.join(dir, rel), body = null;
    if (fs.existsSync(p) && fs.statSync(p).isFile()) body = fs.readFileSync(p);
    else if (p.endsWith(".js.gz") && fs.existsSync(p.slice(0, -3))) body = zlib.gzipSync(fs.readFileSync(p.slice(0, -3)));
    if (body === null) { res.writeHead(404); return res.end(); }
    if (p.endsWith(".html")) body = Buffer.from(body.toString().split("https://cryptic.paultarjan.com").join(""));
    res.writeHead(200, { "content-type": TYPES[path.extname(p)] || "application/octet-stream" });
    res.end(body);
  });
  return new Promise((ok) => s.listen(0, "127.0.0.1", () => ok("http://127.0.0.1:" + s.address().port)));
}
const snapshot = () => {
  const big = document.getElementsByTagName("*").length > 8000;
  const hash = (t) => { let a = 0x811c9dc5, b = 0x01000193; for (let i = 0; i < t.length; i++) { const c = t.charCodeAt(i); a = Math.imul(a ^ c, 16777619); b = Math.imul(b ^ c, 1540483477); } return (a >>> 0).toString(36) + "." + (b >>> 0).toString(36); };
  document.getAnimations().forEach((a) => { try { a.finish(); } catch (e) { a.cancel(); } });
  const out = [];
  const skip = /^(SCRIPT|LINK|STYLE|META|TITLE|HEAD)$/;
  const walk = (el, at) => {
    if (skip.test(el.tagName)) return;
    for (const pseudo of [null, "::before", "::after", "::marker"]) {
      const c = getComputedStyle(el, pseudo);
      if (pseudo && pseudo !== "::marker" && (c.content === "none" || c.content === "normal")) continue;
      if (pseudo === "::marker" && el.tagName !== "LI" && el.tagName !== "SUMMARY") continue;
      const v = [];
      for (let i = 0; i < c.length; i++) v.push(c[i] + ":" + c.getPropertyValue(c[i]));
      const t = v.sort().join(";").replace(/127\.0\.0\.1:\d+/g, "HOST");
      out.push([at + (pseudo || ""), big ? hash(t) : t]);
    }
    let n = 0;
    for (const kid of el.children) if (!skip.test(kid.tagName)) walk(kid, at + ">" + kid.tagName.toLowerCase() + "." + [...kid.classList].join(".") + "[" + n++ + "]");
  };
  walk(document.documentElement, "html");
  return out;
};
const click = (sel) => (page) => page.evaluate((s) => { const e = document.querySelector(s); if (e) e.click(); return !!e; }, sel);
const appStates = [
  ["first visit", []],
  ["clue open", [click(".clue-list li")]],
  ["hint steps", [click(".clue-list li"), click("#hint-next button"), click("#hint-next button"), click("#hint-track button"), click("#hint-next button"), click("#hint-escape button")]],
  ["typed and checked", [click(".clue-list li"), async (p) => p.keyboard.type("abc"), click("#btn-check-word"), click(".menu-btn")]],
  ["picker", [click("#btn-picker")]],
  ["stats", [click("#btn-stats")]],
  ["notify", [click("#btn-notify")]],
  ["sync", [click("#btn-sync")]],
];
(async () => {
  const sites = { old: await serve(W + "/old"), new: await serve(W + "/new") };
  const find = (dir, pick) => { const d = W + "/new/" + dir; const all = fs.readdirSync(d).sort(); return all.filter((n) => fs.existsSync(d + "/" + n + "/index.html") && (!pick || pick(n, fs.readFileSync(d + "/" + n + "/index.html", "utf8")))); };
  const built = find("puzzles", (n, t) => !/^\d+$/.test(n) && n !== "series" && t.includes("s-list"));
  const which = find("puzzles", (n, t) => /^\d+$/.test(n) && t.includes("which paper"));
  const series = fs.readdirSync(W + "/new/puzzles/series").sort()[0];
  const year = find("puzzles/series/" + series)[0];
  const pid = built.find((n) => n.startsWith("cryptic-")) || built[0];
  const content = ["puzzles/" + pid + "/", "puzzles/" + pid + "/#1-across", "puzzles/" + pid + "/?google", "puzzles/", "puzzles/series/" + series + "/", "puzzles/series/" + series + "/" + year + "/",
    "learn/", "abbreviations/", "indicators/", "difficulty/", "difficulty/" + find("difficulty")[0] + "/", "enjoyment/", "enjoyment/" + find("enjoyment")[0] + "/",
    "setters/", "setters/" + find("setters")[0] + "/", "progress/", "showcase/", "showcase/" + find("showcase")[0] + "/"];
  if (which[0]) content.push("puzzles/" + which[0] + "/");
  console.log("content pages:", content.join(" "));
  const browser = await chromium.launch({ channel: "chrome", args: ["--no-sandbox"] });
  let compared = 0, elements = 0, differing = 0;
  const one = async (site, url, steps, o) => {
    const ctx = await browser.newContext({ viewport: o.vp, colorScheme: o.scheme, hasTouch: o.touch, isMobile: o.touch, serviceWorkers: "block" });
    await ctx.route((u) => u.hostname !== "127.0.0.1", (r) => r.abort());
    await ctx.addInitScript(() => {
      let s = 1; Math.random = () => (s = (s * 16807) % 2147483647) / 2147483647;
      const at = Date.parse("2026-12-26T12:00:00Z"), D = Date;
      globalThis.Date = class extends D { constructor(...a) { a.length ? super(...a) : super(at); } static now() { return at; } };
    });
    if (o.returning) await ctx.addInitScript(() => localStorage.setItem("ct:nux", "9"));
    const page = await ctx.newPage();
    if (o.standalone) await ctx.addInitScript(() => Object.defineProperty(Navigator.prototype, "standalone", { get: () => true, configurable: true }));
    const google = url.endsWith("?google");
    const from = url.endsWith("?from");
    if (from) { await page.goto(sites[site] + "/puzzles/"); url = url.replace("?from", ""); }
    await page.goto(sites[site] + "/" + url.replace("?google", ""), google ? { referer: "https://www.google.com/" } : from ? { referer: sites[site] + "/puzzles/" } : {});
    await page.waitForLoadState("networkidle");
    const did = [];
    for (const s of steps) { did.push(await s(page)); await page.waitForTimeout(250); }
    await page.mouse.move(0, 0);
    await page.waitForTimeout(1500);
    // A page that navigates under the reading (a reload, a refresh) is read once it has settled.
    let snap;
    for (let k = 0; ; k++) {
      try {
        await page.waitForLoadState("load"); await page.waitForLoadState("networkidle");
        snap = await page.evaluate(snapshot);
        break;
      } catch (e) {
        if (k === 4 || !/context was destroyed|navigat/i.test(e.message)) throw e;
        console.log("NAVIGATED", site, url, "->", page.url().replace(sites[site], ""));
        await page.waitForTimeout(1500);
      }
    }
    const seen = await page.evaluate(() => [document.documentElement.className, !!document.querySelector(".clue-list li"), !!document.querySelector(".tabbar"), !!document.querySelector(".s-find"), !!document.querySelector(".app-back"), document.getElementsByTagName("*").length]);
    await ctx.close();
    return { snap, seen, did };
  };
  const views = [["phone", { width: 390, height: 844 }, true], ["desktop", { width: 1440, height: 900 }, false]];
  const jobs = [];
  for (const scheme of ["light", "dark"]) {
    const o = { vp: views[0][1], touch: true, scheme, standalone: true }, tag = "phone " + scheme + " installed ";
    for (const [name, steps] of appStates) jobs.push([tag + "app: " + name, "?p=" + pid, steps, { ...o, returning: name !== "first visit" }]);
    for (const url of ["puzzles/" + pid + "/", "puzzles/" + pid + "/?from", "puzzles/", "learn/"]) jobs.push([tag + url, url, [], o]);
    for (const [vn, vp, touch] of views) jobs.push([vn + " " + scheme + " browser indicators/", "indicators/", [], { vp, touch, scheme, standalone: false }]);
  }
  let next = 0;
  await Promise.all([0, 1, 2].map(async () => {
    while (next < jobs.length) {
      const [name, url, steps, o] = jobs[next++];
      let a, b, diff;
      try {
      for (let attempt = 0; attempt < 2; attempt++) {
        a = await one("old", url, steps, o); b = await one("new", url, steps, o);
        const n = Math.max(a.snap.length, b.snap.length);
        diff = [];
        for (let i = 0; i < n; i++) if (!a.snap[i] || !b.snap[i] || a.snap[i][0] !== b.snap[i][0] || a.snap[i][1] !== b.snap[i][1]) diff.push(i);
        if (!diff.length) break;
      }
      } catch (e) { differing++; console.log("ERROR", name, e.message.split("\n")[0]); continue; }
      compared++; elements += a.snap.length;
      if (diff.length) {
        differing++;
        console.log("DIFF", name, diff.length, "of", a.snap.length, b.snap.length);
        for (const i of diff.slice(0, 3)) {
          const x = (a.snap[i] || ["", ""]), y = (b.snap[i] || ["", ""]);
          const ys = new Set(y[1].split(";")), xs = new Set(x[1].split(";"));
          console.log("   ", x[0].slice(-90), "|", y[0].slice(-90), "| old", x[1].split(";").filter((p) => !ys.has(p)).slice(0, 5).join(";"), "| new", y[1].split(";").filter((p) => !xs.has(p)).slice(0, 5).join(";"));
        }
      }
      if (/installed|indicators/.test(name)) console.log("seen", name, JSON.stringify(a.seen), JSON.stringify(a.did), a.snap.length);
    }
  }));
  console.log("STYLES compared", compared, "states,", elements, "element styles,", differing, "differ");
  await browser.close();
  process.exit(0);
})().catch((e) => { console.log(e); process.exit(1); });
JS
  W="$W" node "$W/pw/styles.js"
  for f in old/style.css old/reader.js old/analytics.js old/appnav.js old/app.js new/app.css new/site.css new/site.js new/app.js new/landing.js old/landing.js; do
    echo "SIZE $f raw $(stat -c %s $f) gz $(gzip -9c $f | wc -c)"
  done
  ;;
esac
