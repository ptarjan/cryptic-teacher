import json,os,pathlib,subprocess,sys,concurrent.futures as cf
B,K,S,N,P,PK,R,F,W=[f"web/app/{x}.js" for x in ("boot","keys","syncpanel","notify","menu","picker","reset","formula","wheel")]
L=[("unbroken",B,"",""),
("1 sync button",S,'if (showPanel("sync-panel")) {','if (false) {'),
("1 scan",S,'scanned.length === 8','scanned.length === 9'),
("1 sync stop",S,'      store.del("ct:sync");\n',''),
("1 sync start",S,'      store.set("ct:sync", newSyncCode());\n',''),
("1 notify list",N,'if (box.checked) on.add','if (!box.checked) on.add'),
("1 notify after",N,'      store.set(NOTIFY_AFTER_KEY, value);\n',''),
("1 hidden tab",B,'pauseTiming(); pageLeaving(); return;','return;'),
("1 blur",B,'    window.addEventListener("blur", pauseTiming);\n',''),
("1 menu closes",P,'if (t && t.tagName === "BUTTON") toggleMenu','if (false) toggleMenu'),
("1 clear word",P,'{ c.letter = ""; c.wrong','{ c.wrong'),
("1 grid keys",K,'    bindTyping();\n',''),
("1 ring keys",K,'    bindRingKeys();\n',''),
("1 rung taps",K,'    bindRungTaps();\n',''),
("1 focus",K,'    bindFocus();\n',''),
("1 strip",K,'    bindStrip();\n',''),
("1 touchstart",K,'S.clueTouchAt = Date.now();',''),
("1 not loaded",B,'sayNotLoaded(want); return;','return;'),
("1 after paint",B,'\n    afterFirstPaint();',''),
("1 clue row",B,'    bindClueRow();\n',''),
("1 reset clock",R,'      S.timing = {};\n',''),
("1 reset wheels",R,'      forgetWheels();\n',''),
("1 enter in search",PK,'if (btn && btn.onclick) btn.onclick();',''),
("1 picker menus",PK,'    PICKER_MENUS.forEach((id) => $(id).addEventListener("change", keepMenus));\n',''),
("1 picker address",PK,'    window.addEventListener("popstate", applyRoute);\n',''),
("2 role",F,'return "selection";','return "synonym";'),
("2 cut words",F,'if (last) return','if (!last) return'),
("2 container order",F,'term(kids[1]).concat("inside", term(kids[0]))','term(kids[0]).concat("inside", term(kids[1]))'),
("2 flat",F,'["made from"].concat(join(all, "and"))','["made from"].concat(join(all, "+"))'),
("2 fills",F,'map((b, i) => fillOf[i] || ','map((b, i) => '),
("2 yields",F,'!top && !node.unchecked && op !== "charade"','false && op !== "charade"'),
("2 needs",F,'t.needs = chips;','t.needs = [];'),
("2 leaf used",F,'w.used.add(i); ',''),
("2 line rows",W,'need * PITCH > MAXW','need * PITCH > 200'),
("2 pins",W,'ring.order = applyRingPins(ring.order, ring.pins);',''),
("2 re-deal",W,'if (bad.indexOf(spelled) >= 0) {','if (false) {'),
("2 word cuts",W,'=== n) ? lens : [n]','=== n) ? [n] : [n]'),
("2 fixed tile",W,'Object.values(ring.pins).includes(idx)','false'),
("2 line or ring",W,'Object.keys(ring.pins).length ? lineHTML','false ? lineHTML')]
k,n=map(int,sys.argv[1].split("/"))
miss={"unbroken","1 scan","1 clear word","1 touchstart","1 not loaded","1 clue row","1 reset clock","1 enter in search","2 container order","2 flat","2 line rows","2 needs","2 re-deal"}
L=[x for x in L if x[0] in miss]; assert len(L)==13
tests=["tests/test_"+x+".js" for x in ("boot_wiring","formula_fill","anagram_line")]
env={**os.environ,"CT_OWED":"0","CT_SMOKE_PART":"app"}
def run(t):
    try: r=subprocess.run(["node",t],env=env,capture_output=True,text=True,timeout=240)
    except subprocess.TimeoutExpired: return t,"timeout",[]
    return t,r.returncode,[l for l in (r.stdout+r.stderr).split("\n") if "FAIL" in l or "Error" in l][:9]
base=set()
for i,(name,f,a,b) in enumerate(L):
    if i and i%n!=k: continue
    p=pathlib.Path(f); s=p.read_text()
    if i:
        assert s.count(a)==1,(name,s.count(a)); p.write_text(s.replace(a,b))
    w=subprocess.run(["node","tools/web_build.js"],capture_output=True,text=True)
    with cf.ThreadPoolExecutor(4) as x: res=[r for r in x.map(run,tests) if r[1]]
    p.write_text(s)
    if not i: base={r[0] for r in res}; print("BASE",len(tests),"tests; red unbroken:",res,flush=True); continue
    new=[r for r in res if r[0] not in base]
    print("BREAK",name,"|","web_build refuses it |" if w.returncode else "","RED" if new else "MISSED",[(t.split("/")[-1],l[:1]) for t,_,l in new][:4],len(new),flush=True)
