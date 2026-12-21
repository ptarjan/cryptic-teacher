// Every generated page unfurls as itself: og:title, og:description, og:url,
// og:type, twitter:card, and an og:image that is an absolute, stamped,
// 1200x630 URL with alt text. A page that is not a puzzle must not borrow the
// site card (og.png, a clue from somebody else's crossword): it gets its own
// from tools/page_card.py, and its entry in og/page/cards.json must match the
// URL the page links, or make_og.sh --pages would draw a different picture.
//
// Reads the pages tools/build_seo_pages.py wrote; the cards themselves are not
// drawn in CI, so a PNG is size-checked only when it is on disk.
const fs = require("fs");
const path = require("path");
const { Worker, isMainThread, parentPort, workerData } = require("worker_threads");

const ROOT = path.resolve(__dirname, "..");
const BASE = "https://cryptic.paultarjan.com/";
const fails = [];

function pages(dir) {
  const out = [];
  for (const ent of fs.readdirSync(dir, { withFileTypes: true })) {
    const p = path.join(dir, ent.name);
    if (ent.isDirectory()) out.push(...pages(p));
    else if (ent.name === "index.html") out.push(p);
  }
  return out;
}

// One buffer for every page (a fresh zero-filled 16 KB per page, over ~134k pages, was most of this script's time).
const BUF = Buffer.allocUnsafe(16384);
function head(file) {
  const fd = fs.openSync(file, "r");
  const n = fs.readSync(fd, BUF, 0, BUF.length, 0);
  fs.closeSync(fd);
  // The social tags come before the page's JSON-LD, which can run long.
  const end = BUF.subarray(0, n).indexOf("</head>");
  return BUF.toString("utf8", 0, end < 0 ? n : end);
}

const unescape = (s) => s.replace(/&quot;/g, '"').replace(/&#x27;/g, "'")
  .replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&amp;/g, "&");

// A page's meta tags by key, the first of each (read once per page, not once per key).
const META = /<meta (?:property|name)="([^"]*)" content="([^"]*)"/g;
function metas(h) {
  const found = new Map();
  for (const m of h.matchAll(META)) if (!found.has(m[1])) found.set(m[1], unescape(m[2]));
  return found;
}

function pngSize(file) {
  const b = fs.readFileSync(file);
  return [b.readUInt32BE(16), b.readUInt32BE(20)];
}

/* The pages are read by as many threads as there are cores, each its own share of the one list
   (105,000 pages took one thread 30 s); share() counts what it read, and main() holds the shares'
   sum to the list, so no page can fall between two. */
const list = () => [path.join(ROOT, "index.html"), ...["puzzles", "learn", "abbreviations", "indicators", "difficulty"]
  .flatMap((d) => pages(path.join(ROOT, d)))];

let cards = {};
const spec = path.join(ROOT, "og/page/cards.json");
if (fs.existsSync(spec)) cards = JSON.parse(fs.readFileSync(spec, "utf8"));
else if (isMainThread) fails.push("og/page/cards.json is missing: build_seo_pages.py writes it");

// A bounded build (build_seo_pages.py --render-limit, the push's) leaves the pages
// it did not re-render as the last build wrote them, and lists their ids here:
// they are checked against the rules of the code that wrote them, which is the
// nightly's job, where every page is rendered (nightly-smoke.yml).
const carriedFile = path.join(ROOT, ".pages-carried.txt");
const carried = new Set(fs.existsSync(carriedFile) ? fs.readFileSync(carriedFile, "utf8").split("\n").filter(Boolean) : []);
let checked = 0, seen = 0;
function share(files) { for (const file of files) {
  seen++;
  const rel = path.relative(ROOT, file);
  const own_id = /^puzzles\/([^/]+)\/index\.html$/.exec(rel);
  if (own_id && carried.has(own_id[1])) continue;
  const h = head(file);
  const canonical = (h.match(/<link rel="canonical" href="([^"]*)"/) || [])[1];
  const own = BASE + (path.dirname(rel) === "." ? "" : path.dirname(rel) + "/");
  // A moved or retired address names another page as canonical and carries no
  // social tags: a share of it should show the card of the page it points at.
  if (canonical !== own) continue;
  checked++;
  const tags = metas(h);
  const meta = (key) => (tags.has(key) ? tags.get(key) : null);
  const bad =(why) => fails.push(`${rel}: ${why}`);
  for (const key of ["og:title", "og:description", "og:type", "og:url", "og:image",
    "og:image:alt"]) {
    if (!meta(key) || !meta(key).trim()) bad(`no ${key}`);
  }
  if (meta("og:url") !== canonical) bad(`og:url ${meta("og:url")} is not the canonical ${canonical}`);
  if (meta("twitter:card") !== "summary_large_image") bad("twitter:card is not summary_large_image");
  if (meta("og:image:width") !== "1200" || meta("og:image:height") !== "630")
    bad("og:image:width/height is not 1200x630");
  const image = meta("og:image") || "";
  // The tracked index.html is unstamped; pages.yml stamps its own checkout.
  const stamp = rel === "index.html" ? "(?:\\?v=([0-9a-f]{8}))?" : "\\?v=([0-9a-f]{8})";
  const m = image.match(new RegExp(`^https://cryptic\\.paultarjan\\.com/([^?]+)${stamp}$`));
  if (!m) { bad(`og:image ${image} is not an absolute${rel === "index.html" ? "" : " stamped"} URL on this site`); continue; }
  const [, img, v] = m;
  const puzzlePage = /^puzzles\/(?!series\/)[^/]+\/index\.html$/.test(rel);
  if (!puzzlePage && rel !== "index.html") {
    const slug = img.match(/^og\/page\/(.+)\.png$/);
    if (!slug) bad(`og:image is ${img}, not this page's own card`);
    else if (!cards[slug[1]] || cards[slug[1]].v !== v || cards[slug[1]].url !== canonical)
      bad(`og/page/cards.json does not hold ${img}?v=${v} for ${canonical}`);
    else if (cards[slug[1]].title !== meta("og:title")) bad("the card's title is not og:title");
  }
  const png = path.join(ROOT, img);
  if (fs.existsSync(png)) {
    const [w, hgt] = pngSize(png);
    if (w !== 1200 || hgt !== 630) bad(`${img} is ${w}x${hgt}, not 1200x630`);
  }
} }

async function main() {
  const files = list(), n = Math.max(1, require("os").cpus().length);
  const parts = await Promise.all(Array.from({ length: n }, (_, i) => new Promise((resolve, reject) => {
    const w = new Worker(__filename, { workerData: files.filter((_, k) => k % n === i) });
    w.once("message", resolve);
    w.once("error", reject);
    w.once("exit", (code) => reject(new Error(`a thread ended with ${code} and no answer`)));   // too late to matter after an answer
  })));
  for (const p of parts) { fails.push(...p.fails); checked += p.checked; seen += p.seen; }
  if (seen !== files.length) fails.push(`${seen} pages read of the ${files.length} there are`);
  if (checked < 100) fails.push(`only ${checked} pages checked: were the pages built?`);
  if (fails.length) {
    console.log(`FAIL: ${fails.length} social-card problem(s)`);
    for (const f of fails.slice(0, 40)) console.log("  " + f);
    process.exit(1);
  }
  console.log(`social cards: ${checked} pages ok` + (carried.size ? ` (${carried.size} carried from the last build, checked by the nightly)` : ""));
}
if (isMainThread) main().catch((err) => { console.log(`FAIL: ${err.stack}`); process.exit(1); });
else { share(workerData); parentPort.postMessage({ fails, checked, seen }); }
