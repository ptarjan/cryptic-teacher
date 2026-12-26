import ctypes, os, struct, sys, select
from pathlib import Path
sys.path.insert(0, "tools")
import run_scripts
libc = ctypes.CDLL(None, use_errno=True)
fd = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
wd = {}
for d in [Path("puzzles"), *Path("puzzles").glob("*"), *Path("puzzles").glob("*/*")]:
    if d.is_dir():
        wd[libc.inotify_add_watch(fd, os.fsencode(d.resolve()), 0x20)] = str(d)
def opened():
    dirs, files = set(), set()
    while select.select([fd], [], [], 0)[0]:
        data = os.read(fd, 1 << 16); at = 0
        while at < len(data):
            w, mask, _, size = struct.unpack_from("iIII", data, at)
            name = data[at+16:at+16+size].rstrip(b"\0").decode(); at += 16 + size
            if mask & 0x4000: dirs.add("OVERFLOW")
            elif name: files.add(wd[w] + "/" + name) if not mask & 0x40000000 else None
            else: dirs.add(wd[w])
    return dirs, files
for item in sys.stdin.read().split("\n"):
    if item:
        opened()
        _, status, secs, cpu, out = run_scripts.run(item)
        dirs, files = opened()
        deep = {d: 1 for d in dirs if d.count("/") == 2}
        print(f"LAB {item.replace(' ', '#')} exit={status} years={len(deep)} dirs={len(dirs)} files={len(files)} over={'OVERFLOW' in dirs}", flush=True)
