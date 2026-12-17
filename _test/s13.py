"""Taskbar progress + keep-awake on the REAL exe (fake yt-dlp with progress sleeps, offline).
Reads the SAHAB_TB_LOG debug log written by the Taskbar thread. usage: s13.py [app_dir]"""
import json, os, re, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s12
APP = sys.argv[1] if len(sys.argv) > 1 else s12.APP
s12.APP = APP
upd = s12.prep()
TB = s12.RUN + "/tb.log"
env = s12.env_for(upd, fast=False)
env["SAHAB_TB_LOG"] = TB
res = {}
def check(n, ok, info=""):
    res[n] = bool(ok); print(("PASS " if ok else "FAIL ") + n, info)
def tb():
    try: return open(TB, encoding="utf-8").read().splitlines()
    except OSError: return []
def es_state():
    import ctypes
    out = ctypes.c_ulong(0)
    ctypes.windll.powrprof.CallNtPowerInformation(16, None, 0, ctypes.byref(out), 4)
    return out.value
try:
    p = subprocess.Popen([s12.RUN + "/Sahab.exe"], env=env, cwd=s12.RUN)
    pg = s12.CDP(); ev = pg.ev
    s12.wait_for(ev, "typeof APPV!=='undefined'&&APPV.length>0", 40); time.sleep(1)
    ev("{if(SH)closeSheet();cfg.confirm=false;cfg.folder=%s;saveCfg();applyAll()}" % json.dumps(s12.OUT.replace('/', '\\')))
    time.sleep(1)
    l0 = tb(); print("  idle log:", l0)
    check("taskbar-com-ok", any("com ok=True init_hr=0" in l for l in l0), l0[:1])
    # a 6-item playlist with progress sleeps (~25 s)
    ev("api.add(['https://www.youtube.com/playlist?list=PLtb'],cleanO(cfg),null,null,null)")
    s12.wait_for(ev, "[...jobs.values()].some(j=>j.status==='downloading'&&j.pct>5)", 30)
    time.sleep(2)
    mid = tb(); st_mid = es_state()
    print("  during:", mid[-4:], "system ES=0x%x" % st_mid)
    s12.wait_for(ev, "[...jobs.values()].every(j=>j.status==='done')", 90, 0.5)
    time.sleep(2)
    end = tb(); st_end = es_state()
    print("  after:", end[-3:], "system ES=0x%x" % st_end)
    states = [int(m.group(1)) for l in end for m in [re.search(r"state=(\d+) value=(\d+) hr=(-?\d+)", l)] if m]
    hrs = [int(m.group(3)) for l in end for m in [re.search(r"state=(\d+) value=(\d+) hr=(-?\d+)", l)] if m]
    vals = [int(m.group(2)) for l in end for m in [re.search(r"state=(\d+) value=(\d+) hr=(-?\d+)", l)] if m and m.group(1) == "2"]
    check("taskbar-states-no-exc", states and not any("EXC" in l for l in end) and all(h == 0 for h in hrs), f"{len(states)} updates, states seen={sorted(set(states))}")
    check("taskbar-normal-progress", 2 in states and len(vals) >= 3 and max(vals) > min(vals), f"values {vals[:3]}..{vals[-3:]}")
    check("taskbar-indeterminate-then-none", 1 in states and states[-1] == 0, f"last={states[-1] if states else None}")
    aw = [l for l in end if "awake=" in l]
    check("keep-awake-on-then-off", len(aw) >= 2 and "awake=1" in aw[0] and "awake=0" in aw[-1] and "es_ret=0x0 " not in aw[0]+" ", aw)
    # rate: <= 4/s
    ts = [float(l.split()[0]) for l in end if "state=" in l]
    rate = max((sum(1 for t in ts if a <= t < a + 1) for a in ts), default=0)
    check("taskbar-throttle<=4/s", rate <= 4, f"max {rate}/s")
    # error -> red state
    ev("api.add(['https://www.youtube.com/watch?v=geo99'],cleanO(cfg),null,null,null)")
    s12.wait_for(ev, "[...jobs.values()].some(j=>j.err_code==='geo')", 30); time.sleep(1.5)
    e2 = tb(); print("  error:", e2[-3:])
    check("taskbar-error-state", any("state=4" in l for l in e2[len(end):]), "")
    time.sleep(5)
    e3 = tb()
    check("taskbar-error-clears", e3[-1].split(" ", 1)[1].startswith("state=0") or "state=0" in " ".join(e3[len(e2):]), e3[-1])
    print(json.dumps(res)); print("TOTAL %d/%d PASS" % (sum(res.values()), len(res)))
finally:
    s12.kill(); s12.reg_del_tree(s12.PROTO_KEY)
sys.exit(0 if all(res.values()) else 1)
