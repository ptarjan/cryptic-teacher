"""Throwaway: never to land. Each break of the app, and the test that must go red for it."""
import concurrent.futures, os, pathlib, shutil, subprocess, sys, tempfile
T = {k: f"tests/test_{v}.js" for k, v in dict(cur="cursor_needs_keyboard", key="keyboard_scroll", sha="shared_lights",
     joy="joy_badge", pap="paper_mode", pro="progress_file").items()}
A = "web/app/"
B = [("none", None, None, None, t) for t in T] + [
 ("cursor always drawn", A+"grid.js", "    return keyboardUp();", "    return true;", "cur"),
 ("no-touch screen asked for a keyboard", A+"grid.js", "    if (!softKeyboardPossible()) return true;\n", "", "cur"),
 ("resize does not redraw the cursor", A+"select.js", '    window.visualViewport.addEventListener("resize", syncCursor);\n', "", "cur"),
 ("cursor's square not lit when it is away", A+"grid.js", "!(showCur && c.x === S.cur.x", "!(c.x === S.cur.x", "cur"),
 ("nudge drops keyboard", A+"typing.js", "SCROLL_BLUR_PX = 120", "SCROLL_BLUR_PX = 60", "key"),
 ("scroll measured by ticks", A+"typing.js", "    if (Math.abs(y - scrollBlurBaseline) >= SCROLL_BLUR_PX)", "    const was = scrollBlurBaseline; scrollBlurBaseline = y;\n    if (Math.abs(y - was) >= SCROLL_BLUR_PX)", "key"),
 ("real scroll keeps keyboard", A+"typing.js", "SCROLL_BLUR_PX = 120", "SCROLL_BLUR_PX = 5000", "key"),
 ("blur with no keyboard up", A+"typing.js", "if (!softKeyboardPossible() || !keyboardUp()) return;\n    const el", "if (!softKeyboardPossible()) return;\n    const el", "key"),
 ("blur with no touch screen", A+"typing.js", "if (!softKeyboardPossible() || !keyboardUp()) return;\n    const el", "if (!keyboardUp()) return;\n    const el", "key"),
 ("own scroll not known", A+"typing.js", "    if (ownScroll) return;\n", "", "key"),
 ("own scroll never ends", A+"typing.js", "    ownScroll = false;\n    if", "    if", "key"),
 ("motion the wrong way round", A+"typing.js", 'still ? "auto" : "smooth"', 'still ? "smooth" : "auto"', "key"),
 ("scrollend not heard", A+"typing.js", '"onscrollend" in window)', 'false)', "key"),
 ("scrollend asked for where there is none", A+"typing.js", '"onscrollend" in window)', 'true)', "key"),
 ("shared square not kept", A+"select.js", "    if (keep && ids.indexOf(keep) >= 0) return keep;\n", "", "sha"),
 ("start of an answer not taken", A+"select.js", "ids.find(startsHere) || ids[0]", "ids[0]", "sha"),
 ("later answer taken", A+"select.js", "ids.find(startsHere) || ids[0]", "ids.find(startsHere) || ids[1]", "sha"),
 ("square lists one answer", A+"model.js", "if (c[e.direction] && c[e.direction] !== entryId(e)) {", "if (false) {", "sha"),
 ("clue list pick not kept", A+"select.js", "    sharedKeep = e.vid ? e.base : entryId(e);\n", "", "sha"),
 ("badge pages swapped", A+"picker.js", '"enjoyment/" : DIFFICULTY_PAGE', 'DIFFICULTY_PAGE : "enjoyment/"', "joy"),
 ("joy badge not heard", A+"picker.js", '".badge.diff, .badge.joy"', '".badge.diff"', "joy"),
 ("diff badge not heard", A+"picker.js", '".badge.diff, .badge.joy"', '".badge.joy"', "joy"),
 ("clear word in the toolbar", "index.html", '<div class="toolbar">', '<div class="toolbar"><button id="clear-entry"></button>', "pap"),
 ("Is it right? out of the toolbar", "index.html", '<div class="toolbar">', '<div class="toolbar"></div><div>', "pap"),
 ("reset puzzle out of the menu", "index.html", '<button id="reset-puzzle"', '</div><div><button id="reset-puzzle"', "pap"),
 ("a second switch on the list", "index.html", '<div id="picker-panel" class="panel hidden" role="dialog" aria-label="Choose a puzzle">', '<div id="picker-panel" class="panel hidden"><input id="paper-toggle">', "pap"),
 ("restore overwrites", A+"sync.js", "CTMerge.mergePuzzle(mine, env.puzzles[raw])", "env.puzzles[raw]", "pro"),
 ("setting in a file refused", A+"sync.js", "      if (SYNC_RESERVED[raw]) continue; // a setting, not a save: never restored\n", "", "pro"),
 ("setting not in the app's list", A+"count.js", ', "offline-batch": 1', "", "pro"),
 ("bad ids taken", A+"sync.js", "!PROGRESS_ID.test(raw) || ", "", "pro"),
 ("version not asked", A+"sync.js", "f.v !== 1 || ", "", "pro"),
 ("own code replaced", A+"sync.js", 'if (got.code && !store.get("ct:sync", null))', "if (got.code)", "pro"),
 ("code not in the file", A+"sync.js", 'sync: store.get("ct:sync", null) || null, progress', "sync: null, progress", "pro"),
 ("no pull after joining", A+"sync.js", "      syncPull().then(() => syncNote(msg", "      Promise.resolve().then(() => syncNote(msg", "pro"),
 ("empty file made", A+"sync.js", '    if (!count) { syncNote("There is no progress in this browser to save yet."); return; }\n', "", "pro"),
 ("file name without its date", A+"sync.js", '"cryptic-teacher-progress-" + d', '"cryptic-teacher-progress" + d', "pro"),
 ("count wrong", A+"sync.js", '"Restored " + plural(changed.length)', '"Restored " + plural(total + 1)', "pro"),
 ("script stops early", T["key"], "  let m = move(false, false);", "  await new Promise(() => {});\n  let m = move(false, false);", "key"),
]
B = [b for b in B if b[4] == "key"]   # the others are proved: run 51982077243
HERE = pathlib.Path(__file__).resolve().parent.parent
IDS = ['/puzzles/cryptic/2026/cryptic-30066.json', '/puzzles/genius/2025/genius-267.json', '/puzzles/cryptic/2026/cryptic-30191.json', '/puzzles/cryptic/2026/cryptic-30192.json', '/puzzles/cryptic/2026/cryptic-30193.json', '/puzzles/cryptic/2026/cryptic-30194.json', '/puzzles/cryptic/2026/cryptic-30195.json', '/puzzles/cryptic/2026/cryptic-30196.json', '/puzzles/cryptic/2026/cryptic-30197.json', '/puzzles/cryptic/2026/cryptic-30198.json', '/puzzles/cryptic/2026/cryptic-30199.json']
tmp = pathlib.Path(tempfile.mkdtemp())
os.chdir(tmp)
root = tmp / "tree"
shutil.copytree(HERE, root, symlinks=True, ignore=lambda d, names: [n for n in names if n in (".git", "node_modules") or (pathlib.Path(d) == HERE and n == "puzzles")])
for i in IDS:
    (root / i[1:]).parent.mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / i[1:], root / i[1:])
env = {k: v for k, v in os.environ.items() if not k.startswith("CT_")}
subprocess.run([sys.executable, "tools/build_abbreviations.py"], cwd=root, check=True, env=env, stdout=subprocess.DEVNULL)
r = subprocess.run([sys.executable, "tools/fetch_puzzle.py", "--reindex"], cwd=root, env=env, capture_output=True, text=True)
print("reindex exit", r.returncode, (r.stdout + r.stderr)[-300:])
def one(n):
    name, file, old, new, t = B[n]
    at = pathlib.Path(f"c{n}").resolve()
    subprocess.run(["cp", "-a", "--reflink=auto", str(root), str(at)], check=True)
    if file:
        s = (at/file).read_text()
        if s.count(old) != 1: return f"?? {name}: the text stands {s.count(old)} times in {file}", False
        (at/file).write_text(s.replace(old, new))
    r = subprocess.run(["node", T[t]], cwd=at, env=env, capture_output=True, text=True, timeout=240)
    out = r.stdout.splitlines()
    ok, bad = [l for l in out if l.startswith("ok ")], [l for l in out if l.startswith("FAIL")]
    shutil.rmtree(at)
    good = (r.returncode == 0 and not bad and ok) if not file else r.returncode != 0
    lines = [f"{'as wanted' if good else 'WRONG'} | {name} | {T[t]} | exit {r.returncode} | {len(ok)} ok, {len(bad)} FAIL"]
    lines += ["      " + l[:190] for l in bad[:4]]
    if not file and bad or r.returncode and not bad: lines += ["      " + l[:190] for l in r.stderr.splitlines()[:8]]
    return "\n".join(lines), good
with concurrent.futures.ThreadPoolExecutor(4) as ex: res = list(ex.map(one, range(len(B))))
print("\n".join(r for r, _ in res)); print(sum(bool(g) for _, g in res), "of", len(res), "as wanted")
sys.exit(1)   # red on purpose: the log of a script that passes is not shown
