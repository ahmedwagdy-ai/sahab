"""Sahab 2.2 offline E2E on the REAL built onedir exe (fake yt-dlp, no network).

usage: s12.py [app_dir] [--shots DIR] [--phase main|awake]
  app_dir defaults to %LOCALAPPDATA%/Temp/sahab_build/app/Sahab (the onedir build).
Checks: boot w/o JS errors, first-run sheet, update banner + Later, err_code cards + Details,
impersonation retry, login retry, carousel dialog, scheduling (+change time, start now, auto start),
history page (chips, search, remove), downloads search + chips, empty tiles, keyboard, drop,
single instance + sahab:// protocol, throw-away HKCU protocol key.
"""
import base64, json, os, shutil, subprocess, sys, time, urllib.request, winreg
import websocket

ROOT = r"C:/Users/Hassan/Desktop/ytdl-app"
TMP = os.environ["LOCALAPPDATA"].replace("\\", "/") + "/Temp"
APP = TMP + "/sahab_build/app/Sahab"
SHOTS = TMP + "/sahab_v22/real_shots"
PHASE = "main"
a = sys.argv[1:]
while a:
    x = a.pop(0)
    if x == "--shots": SHOTS = a.pop(0)
    elif x == "--phase": PHASE = a.pop(0)
    else: APP = x
RUN = TMP + "/sahab_v22/run12"
DATA = RUN + "/data"
OUT = RUN + "/out"
PORT = 9333
# a covered window stops painting and Page.captureScreenshot then hangs: keep the test window rendering
NO_OCCLUDE = " --disable-features=CalculateNativeWinOcclusion --disable-backgrounding-occluded-windows --disable-renderer-backgrounding"
PROTO_KEY = r"Software\Classes\sahab_e2e_s12"
os.makedirs(SHOTS, exist_ok=True)


def kill():
    """Stop only processes of the test runs (exe path or WebView2 profile inside these folders), never the user's own Sahab."""
    subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                    "$d=@('%s','%s'); Get-CimInstance Win32_Process -Filter \"Name='Sahab.exe' or Name='yt-dlp.exe' or Name='msedgewebview2.exe'\" | "
                    "Where-Object { $p=($_.ExecutablePath+' '+$_.CommandLine).Replace('/','\\').ToLower(); $k=$false; "
                    "foreach($x in $d){ if($p.Contains($x.ToLower())){$k=$true} }; $k } | "
                    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
                    % ((TMP + "/sahab_v22").replace("/", "\\"), (ROOT + "/_test/run_").replace("/", "\\"))])


def prep():
    for _ in range(10):                      # WebView2 can hold its profile for a moment after the kill
        kill(); time.sleep(1)
        shutil.rmtree(RUN, ignore_errors=True)
        if not os.path.exists(RUN): break
    shutil.copytree(APP, RUN, ignore=shutil.ignore_patterns("bin", "unins*", "settings.json", "history.json", "ipc.port", "archive.txt"))
    os.makedirs(RUN + "/bin"); os.makedirs(DATA); os.makedirs(OUT)
    for n in ("yt-dlp", "ffmpeg", "ffprobe"):
        shutil.copy(ROOT + f"/_test/fake/{n}.exe", RUN + f"/bin/{n}.exe")
    upd = RUN + "/upd.json"
    json.dump({"tag_name": "v9.9.9", "html_url": "https://github.com/ahmedwagdy-ai/sahab/releases/tag/v9.9.9",
               "body": "Test release notes"}, open(upd, "w"))
    return "file:///" + upd


def env_for(upd_url, fast=True):
    e = dict(os.environ, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=f"--remote-debugging-port={PORT}" + NO_OCCLUDE,
             WEBVIEW2_USER_DATA_FOLDER=RUN + "/wv", FAKE_LOG=RUN + "/argv.log", YTDL_DRYRUN="1",
             SAHAB_DATA_DIR=DATA.replace("/", "\\"), SAHAB_UPDATE_URL=upd_url, SAHAB_PROTO_KEY=PROTO_KEY)
    if fast: e["FAKE_FAST"] = "1"
    else: e.pop("FAKE_FAST", None)
    return e


class CDP:
    def __init__(self, timeout=60):
        t0 = time.time()
        while True:
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json", timeout=2))
                tab = next(t for t in tabs if t.get("type") == "page")
                break
            except Exception:
                if time.time() - t0 > timeout: raise RuntimeError("no CDP page")
                time.sleep(0.3)
        self.ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=60, suppress_origin=True)
        self.i = 0; self.events = []
        self.call("Runtime.enable")          # replays exceptions thrown before we attached

    def call(self, method, **params):
        self.i += 1; my = self.i
        self.ws.send(json.dumps({"id": my, "method": method, "params": params}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == my: return r
            if "method" in r: self.events.append(r)

    def ev(self, expr):
        r = self.call("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        res = r.get("result", {})
        if "exceptionDetails" in res:
            return "JSERR " + json.dumps(res["exceptionDetails"].get("exception", {}).get("description", ""))
        return res.get("result", {}).get("value")

    def shot(self, name):
        r = self.call("Page.captureScreenshot", format="png")
        p = SHOTS + "/" + name
        open(p, "wb").write(base64.b64decode(r["result"]["data"])); print("  shot", p)

    def js_errors(self):
        self.call("Runtime.evaluate", expression="1")
        out = []
        for e in self.events:
            if e["method"] == "Runtime.exceptionThrown":
                d = e["params"]["exceptionDetails"]
                out.append((d.get("exception") or {}).get("description") or d.get("text"))
            elif e["method"] == "Runtime.consoleAPICalled" and e["params"].get("type") == "error":
                out.append("console.error: " + " ".join(str(x.get("value", x.get("description", ""))) for x in e["params"]["args"]))
        return out


res = {}
def check(name, ok, info=""):
    res[name] = bool(ok); print(("PASS " if ok else "FAIL ") + name, ("" if ok and not info else info))


def wait_for(ev, expr, t=40, step=0.3):
    t0 = time.time()
    while time.time() - t0 < t:
        v = ev(expr)
        if v and not (isinstance(v, str) and v.startswith("JSERR")): return v
        time.sleep(step)
    return None


def jread(p, default=None):
    try: return json.load(open(p, encoding="utf-8"))
    except Exception: return default


def hist_items():
    h = jread(DATA + "/history.json", [])
    return h.get("items", []) if isinstance(h, dict) else h


def argv_text():
    try: return open(RUN + "/argv.log", encoding="utf-8").read()
    except OSError: return ""


def reg_get(path, name=""):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k: return winreg.QueryValueEx(k, name)[0]
    except OSError: return None


def reg_del_tree(path):
    subprocess.run(["reg", "delete", "HKCU\\" + path, "/f"], capture_output=True)


def main_phase():
    upd = prep()
    reg_del_tree(PROTO_KEY)
    t0 = time.time()
    p = subprocess.Popen([RUN + "/Sahab.exe"], env=env_for(upd), cwd=RUN)
    pg = CDP(); ev = pg.ev
    booted = wait_for(ev, "typeof jobs!=='undefined'&&typeof APPV!=='undefined'&&APPV.length>0&&document.querySelector('#ver').textContent.length>6", 40)
    boot_s = time.time() - t0
    check("boot", booted, f"{boot_s:.1f}s")
    print("  boot time %.1fs, app_version=%s" % (boot_s, ev("APPV")))
    time.sleep(1.5)
    errs = pg.js_errors()
    check("boot-no-js-errors", not errs, errs)
    # ---------- first run
    check("first-run-sheet", ev("SH==='welcome'&&document.querySelector('#sheet').classList.contains('show')"))
    check("empty-tiles", ev("document.querySelector('#empty').classList.contains('tiles')&&getComputedStyle(document.querySelector('#empty')).display!=='none'&&document.querySelectorAll('#tiles .tile').length>=6"),
          ev("document.querySelectorAll('#tiles .tile').length"))
    ev("{cfg.lang='ar';cfg.theme='dark';applyAll();drawSheet()}"); time.sleep(.5)
    pg.shot("first_run_ar_dark.png")
    out_win = OUT.replace("/", "\\")
    ev("{cfg.folder=%s;}" % json.dumps(out_win))
    ev("document.querySelector('#wgo').click()"); time.sleep(1.2)
    s = jread(DATA + "/settings.json", {})
    check("first-run-saved", s.get("first_run") is False and ev("!document.querySelector('#sheet').classList.contains('show')"), {k: s.get(k) for k in ("first_run", "folder")})
    # empty state screenshot after closing sheet
    pg.shot("empty_tiles_ar_dark.png")
    # ---------- update banner
    ok = wait_for(ev, "document.querySelector('#updb').classList.contains('show')&&document.querySelector('#updb').textContent.includes('9.9.9')", 20)
    check("update-banner-9.9.9", ok, ev("document.querySelector('#updb').textContent"))
    pg.shot("update_banner_ar_dark.png")
    ev("document.querySelector('#upLt').click()"); time.sleep(1.0)
    s = jread(DATA + "/settings.json", {})
    check("update-later-skip_ver", s.get("skip_ver") == "9.9.9" and not ev("document.querySelector('#updb').classList.contains('show')"), s.get("skip_ver"))
    # ---------- keyboard
    ev("{document.activeElement&&document.activeElement.blur();document.body.focus()}")
    ev("document.dispatchEvent(new KeyboardEvent('keydown',{key:'?',code:'Slash',shiftKey:true,bubbles:true}))"); time.sleep(.4)
    check("kbd-?-opens-sheet", ev("SH==='keys'&&document.querySelector('#sheet').classList.contains('show')"))
    pg.shot("shortcuts_ar_dark.png")
    ev("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true}))"); time.sleep(.3)
    check("kbd-esc-closes", ev("!SH&&!document.querySelector('#sheet').classList.contains('show')"))
    ev("{document.activeElement&&document.activeElement.blur()}")
    ev("document.dispatchEvent(new KeyboardEvent('keydown',{key:'l',code:'KeyL',ctrlKey:true,bubbles:true}))"); time.sleep(.2)
    check("kbd-ctrl-l-focus", ev("document.activeElement&&document.activeElement.id==='url'"))
    # ---------- drop
    href0 = ev("location.href")
    r = ev("""(()=>{const dt=new DataTransfer();dt.setData('text/uri-list','https://www.tiktok.com/@drop/video/7');
      document.querySelector('#url').value='';
      const e=new DragEvent('drop',{dataTransfer:dt,bubbles:true,cancelable:true});document.querySelector('#scroll').dispatchEvent(e);
      return {prevented:e.defaultPrevented,box:document.querySelector('#url').value}})()""")
    time.sleep(.5)
    check("drop-url-in-box", r and "tiktok.com/@drop/video/7" in r["box"] and r["prevented"], r)
    check("drop-no-navigation", ev("location.href") == href0 and ev("typeof jobs!=='undefined'"), href0)
    ev("{const dt=new DataTransfer();dt.setData('text/uri-list','https://x.com/a/status/1');document.dispatchEvent(new DragEvent('dragenter',{dataTransfer:dt,bubbles:true,cancelable:true}))}")
    time.sleep(.3)
    check("drop-overlay", ev("document.querySelector('#drop').classList.contains('show')"))
    pg.shot("drop_overlay_ar_dark.png")
    ev("document.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',bubbles:true}))")
    # ---------- downloads: errors / impersonate / login
    def add(url):
        ev("{const u=document.querySelector('#url');u.value=%s;u.dispatchEvent(new Event('input'));document.querySelector('#go').click()}" % json.dumps(url))
        time.sleep(.5)
    ev("{cfg.confirm=false;saveCfg();applyAll()}")
    errs_u = {"geo": "https://www.youtube.com/watch?v=geo11", "removed": "https://www.youtube.com/watch?v=removed22",
              "rate": "https://www.instagram.com/reel/ratelimit33/", "network": "https://www.youtube.com/watch?v=netfail44"}
    for u in errs_u.values(): add(u)
    for u in ("https://www.facebook.com/watch?v=imp55", "https://www.tiktok.com/@a/video/66", "https://www.youtube.com/watch?v=ok77"):
        add(u)
    ok = wait_for(ev, "[...jobs.values()].filter(j=>j.status==='done'||j.status==='error').length>=7", 60)
    print("  jobs:", ev("[...jobs.values()].map(j=>j.url.split('/').pop()+':'+j.status+':'+(j.err_code||'')+(j.imp?':imp':'')).join(' | ')"))
    for code, u in errs_u.items():
        jj = ev("(()=>{const j=[...jobs.values()].find(j=>j.url===%s);if(!j)return null;const el=document.getElementById('j-'+j.id);"
                "return {s:j.status,c:j.err_code,f:el&&el.querySelector('.errw .ef')?el.querySelector('.errw .ef').textContent:'',ft:t('ec_%s')}})()" % (json.dumps(u), code))
        check(f"err-{code}", jj and jj["s"] == "error" and jj["c"] == code and jj["f"] and jj["f"] == jj["ft"], jj)
    d = ev("""(()=>{const j=[...jobs.values()].find(j=>j.err_code==='geo');const el=document.getElementById('j-'+j.id);
      const w=el.querySelector('.errw'),pre=w.querySelector('pre.raw');const before=getComputedStyle(pre).display;
      w.querySelector('.dtl').click();const after=getComputedStyle(pre).display;
      return {before,after,open:w.classList.contains('open'),raw:pre.textContent}})()""")
    check("err-details-raw", d and d["open"] and d["after"] != "none" and "available in your country" in d["raw"], d)
    imp = ev("(()=>{const j=[...jobs.values()].find(j=>j.url.includes('imp55'));return j&&{s:j.status,imp:j.imp,tag:!!document.querySelector('#j-'+j.id+' .tag.imp')}})()")
    lg = [json.loads(l) for l in argv_text().splitlines() if l.strip()]
    imp_args = [x for x in lg if "imp55" in x[-1] and "--impersonate" in x]
    check("impersonate-done", imp and imp["s"] == "done" and imp["imp"] and imp_args, {"job": imp, "argv_with_imp": len(imp_args)})
    check("impersonate-kept-for-download", any("--progress" in x for x in imp_args) or any(("-o" in x) for x in imp_args), len(imp_args))
    # scroll errors into view + screenshot
    ev("document.querySelector('#scroll').scrollTop=0"); time.sleep(.3)
    pg.shot("error_cards_ar_dark.png")
    # login flow
    add("https://www.instagram.com/p/login1/")
    ok = wait_for(ev, "[...jobs.values()].some(j=>j.url.includes('login1')&&j.status==='error'&&j.login)", 30)
    check("login-flag", ok)
    check("login-box", ev("!!document.querySelector('.job .login button[data-lg=firefox]')"))
    ev("document.querySelector('.job .login button[data-lg=firefox]').click()")
    ok = wait_for(ev, "[...jobs.values()].some(j=>j.url.includes('login1')&&j.status==='done')", 40)
    check("login-retry-firefox", ok and '"--cookies-from-browser", "firefox"' in argv_text())
    # ---------- carousel dialog
    ev("{cfg.confirm=true;saveCfg();applyAll()}")
    ev("{const u=document.querySelector('#url');u.value='https://www.instagram.com/p/carousel9/';u.dispatchEvent(new Event('input'));document.querySelector('#go').click()}")
    wait_for(ev, "document.querySelectorAll('#dlg .pi').length>0", 25)
    c = ev("({n:document.querySelectorAll('#dlg .pi').length,badge:(document.querySelector('#dlg .tag.car')||{}).textContent||''})")
    check("carousel-dialog-3", c and c["n"] == 3 and "3" in c["badge"] and ("متعدد" in c["badge"] or "Multi" in c["badge"]), c)
    pg.shot("carousel_dialog_ar_dark.png")
    ev("document.querySelector('#dx').click()"); time.sleep(.4)
    # ---------- scheduling via the dialog (~2 min ahead, minute granularity)
    ev("{const u=document.querySelector('#url');u.value='https://www.youtube.com/watch?v=sched1';u.dispatchEvent(new Event('input'));document.querySelector('#go').click()}")
    wait_for(ev, "dlgOpen()&&document.querySelector('#dgo')&&!document.querySelector('#dsch')===false", 25)
    wait_for(ev, "!!document.querySelector('#schT')", 15)
    time.sleep(1.0)
    ev("document.querySelector('#schT').click()"); time.sleep(.3)
    ev("""{const d=new Date(Date.now()+120e3);const tm=pad(d.getHours())+':'+pad(d.getMinutes());const i=document.querySelector('#schTm');
      i.value=tm;i.dispatchEvent(new Event('input',{bubbles:true}));const tomorrow=d.getDate()!==new Date().getDate();
      document.querySelector('#schD button[data-d="'+(tomorrow?1:0)+'"]').click()}""")
    time.sleep(.4)
    sd = ev("({go:document.querySelector('#dgo').textContent,sum:(document.querySelector('#dsch .schs')||{}).textContent,dis:document.querySelector('#dgo').classList.contains('dis'),at:schAt()})")
    print("  schedule dialog:", sd)
    pg.shot("schedule_dialog_ar_dark.png")
    ev("document.querySelector('#dgo').click()")
    ok = wait_for(ev, "[...jobs.values()].some(j=>j.url.includes('sched1')&&j.status==='scheduled'&&j.at>Date.now()/1000)", 25)
    sj = ev("(()=>{const j=[...jobs.values()].find(j=>j.url.includes('sched1'));const el=j&&document.getElementById('j-'+j.id);return j&&{id:j.id,s:j.status,at:j.at,badge:el.querySelector('.badge').textContent,start:!!el.querySelector('[data-a=start_now]'),resch:!!el.querySelector('[data-a=resch]')}})()")
    check("schedule-card", ok and sj and sj["start"] and sj["resch"] and ("مجدول" in sj["badge"] or "Scheduled" in sj["badge"]), sj)
    # change time: open inline picker, +6 min, save
    jid = sj["id"] if sj else ""
    ev("document.querySelector('#j-%s [data-a=resch]').click()" % jid); time.sleep(.3)
    has_picker = ev("!!document.querySelector('#j-%s .rsch input[type=time]')" % jid)
    ev("""{const el=document.getElementById('j-%s');const d=new Date(Date.now()+6*60e3);const tm=pad(d.getHours())+':'+pad(d.getMinutes());
      const i=el.querySelector('.rsch input[type=time]');i.value=tm;i.dispatchEvent(new Event('input',{bubbles:true}));
      const tomorrow=d.getDate()!==new Date().getDate();el.querySelector('.rsch [data-a=rs_day][data-d="'+(tomorrow?1:0)+'"]').click()}""" % jid)
    time.sleep(.3)
    ev("document.querySelector('#j-%s').scrollIntoView({block:'center'})" % jid); time.sleep(.3)
    pg.shot("schedule_change_time_ar_dark.png")
    want = ev("(()=>{const d=new Date(Date.now()+6*60e3);d.setSeconds(0,0);return Math.floor(d/1000)})()")
    ev("document.querySelector('#j-%s .rsch [data-a=rs_go]').click()" % jid)
    ok = wait_for(ev, "(()=>{const j=jobs.get(%s);return j&&j.status==='scheduled'&&Math.abs(j.at-%d)<61&&!document.querySelector('#j-%s .rsch')})()" % (json.dumps(jid), want, jid), 10)
    sjs = jread(DATA + "/settings.json", {})
    persisted = [j for j in (sjs.get("jobs") or []) if isinstance(j, dict) and j.get("id") == jid]
    check("schedule-change-time", has_picker and ok, {"picker": has_picker, "at": ev("jobs.get(%s).at" % json.dumps(jid)), "want": want,
                                                       "persisted_at": persisted[0].get("at") if persisted else "n/a"})
    ev("document.querySelector('#j-%s [data-a=start_now]').click()" % jid)
    ok = wait_for(ev, "jobs.get(%s).status==='done'" % json.dumps(jid), 40)
    check("schedule-start-now", ok, ev("jobs.get(%s).status" % json.dumps(jid)))
    # auto start: ~20 s ahead through the API
    ev("{cfg.confirm=false;saveCfg()}")
    ev("api.add(['https://www.facebook.com/watch?v=auto20'],cleanO(cfg),null,null,Math.floor(Date.now()/1000)+20)")
    ok1 = wait_for(ev, "[...jobs.values()].some(j=>j.url.includes('auto20')&&j.status==='scheduled')", 10)
    t1 = time.time()
    ok2 = wait_for(ev, "[...jobs.values()].some(j=>j.url.includes('auto20')&&j.status!=='scheduled')", 45, 0.5)
    dt = time.time() - t1
    ok3 = wait_for(ev, "[...jobs.values()].some(j=>j.url.includes('auto20')&&j.status==='done')", 40)
    check("schedule-auto-start-20s", ok1 and ok2 and ok3 and 12 <= dt <= 30, f"started after {dt:.1f}s")
    # ---------- main screen shots
    ev("{const u=document.querySelector('#url');u.value='';u.dispatchEvent(new Event('input'));document.querySelector('#scroll').scrollTop=0}")
    time.sleep(.5)
    pg.shot("main_ar_dark_mixed.png")
    # ---------- downloads search + chips
    ev("{filter='all';applyAll()}"); time.sleep(.3)
    ch = ev("({show:document.querySelector('#fchips').classList.contains('show'),n:document.querySelectorAll('#fchips .fchip').length})")
    ev("document.querySelector('#fchips .fchip[data-k=fb]').click()"); time.sleep(.3)
    vis = ev("[...document.querySelectorAll('#jobs .job')].filter(e=>e.style.display!=='none').map(e=>jobs.get(e.id.slice(2)).site)")
    check("downloads-site-chips", ch and ch["show"] and ch["n"] >= 3 and vis and set(vis) == {"fb"}, {"chips": ch, "visible": vis})
    ev("document.querySelector('#fchips .fchip[data-k=\"\"]').click()")
    ev("{const q=document.querySelector('#q');q.value='Kunafa';q.dispatchEvent(new Event('input'))}"); time.sleep(.4)
    vis = ev("[...document.querySelectorAll('#jobs .job')].filter(e=>e.style.display!=='none').map(e=>jobs.get(e.id.slice(2)).title)")
    check("downloads-search", vis and all("Kunafa" in v for v in vis), vis)
    pg.shot("downloads_search_ar_dark.png")
    ev("{const q=document.querySelector('#q');q.value='';q.dispatchEvent(new Event('input'))}")
    # ---------- history
    time.sleep(1)
    hi = hist_items()
    ev("document.querySelector('.nav[data-f=history]').click()")
    wait_for(ev, "document.querySelectorAll('#hlist .hrow').length>0", 10); time.sleep(.5)
    n_rows = ev("document.querySelectorAll('#hlist .hrow').length")
    hchips = ev("[...document.querySelectorAll('#hchips .fchip')].map(b=>b.dataset.k)")
    check("history-lists", n_rows == len(hi) and n_rows >= 8 and len(hchips) >= 4, {"rows": n_rows, "file": len(hi), "chips": hchips})
    pg.shot("history_ar_dark.png")
    ev("{const q=document.querySelector('#q');q.value='Mango';q.dispatchEvent(new Event('input'))}"); time.sleep(1.0)
    hs = ev("[...document.querySelectorAll('#hlist .hrow .ttl')].map(e=>e.textContent)")
    check("history-search", hs and all("Mango" in x for x in hs) and len(hs) < n_rows, hs)
    ev("{const q=document.querySelector('#q');q.value='';q.dispatchEvent(new Event('input'))}"); time.sleep(.8)
    ev("document.querySelector('#hchips .fchip[data-k=tt]')&&document.querySelector('#hchips .fchip[data-k=tt]').click()"); time.sleep(.8)
    hc = ev("[...document.querySelectorAll('#hlist .hrow')].length")
    check("history-site-chip", hc and hc < n_rows, hc)
    ev("document.querySelector('#hchips .fchip[data-k=\"\"]').click()"); time.sleep(.8)
    rid = ev("document.querySelector('#hlist .hrow').dataset.id")
    ev("document.querySelector('#hlist .hrow [data-h=del]').click()"); time.sleep(1.0)
    hi2 = hist_items()
    check("history-remove", len(hi2) == len(hi) - 1 and all(str(x.get("id")) != rid for x in hi2)
          and ev("document.querySelectorAll('#hlist .hrow').length") == len(hi) - 1, {"before": len(hi), "after": len(hi2)})
    # ---------- light EN
    ev("{cfg.lang='en';cfg.theme='light';applyAll()}"); time.sleep(.6)
    pg.shot("history_en_light.png")
    ev("{filter='all';applyAll();document.querySelector('#scroll').scrollTop=0}"); time.sleep(.6)
    pg.shot("main_en_light.png")
    ev("{const j=[...jobs.values()].find(j=>j.err_code==='geo');document.getElementById('j-'+j.id).scrollIntoView({block:'start'})}"); time.sleep(.4)
    pg.shot("error_cards_en_light.png")
    ev("{cfg.lang='ar';cfg.theme='dark';applyAll();document.querySelector('#scroll').scrollTop=0}"); time.sleep(.4)
    # ---------- single instance + protocol
    ev("{cfg.confirm=true;saveCfg()}"); time.sleep(.5)
    ts = time.time()
    p2 = subprocess.Popen([RUN + "/Sahab.exe", "sahab://add?url=https%3A%2F%2Fwww.tiktok.com%2F%40a%2Fvideo%2F42"], env=env_for(upd), cwd=RUN)
    try:
        rc = p2.wait(20)
    except subprocess.TimeoutExpired:
        rc = None; p2.kill()
    t2 = time.time() - ts
    check("second-instance-exits", rc == 0 and t2 < 10, f"rc={rc} in {t2:.1f}s")
    ok = wait_for(ev, "document.querySelector('#url').value.includes('tiktok.com/@a/video/42')&&dlgOpen()", 15)
    check("protocol-received", ok and p.poll() is None, ev("({box:document.querySelector('#url').value,dlg:dlgOpen()})"))
    wait_for(ev, "document.querySelector('#dgo')&&document.querySelector('#dlg .ttl,#dlg h2')", 10); time.sleep(1)
    pg.shot("protocol_dialog_ar_dark.png")
    ev("document.querySelector('#dx')&&document.querySelector('#dx').click()")
    # ---------- protocol registration (throw-away key)
    cmd = reg_get(PROTO_KEY + r"\shell\open\command")
    check("protocol-registered", cmd and RUN.replace("/", "\\").lower() in cmd.lower() and cmd.endswith('"%1"') and reg_get(PROTO_KEY, "URL Protocol") == "", cmd)
    # ---------- final JS errors
    errs = pg.js_errors()
    check("no-js-errors-whole-run", not errs, errs)
    return p


if __name__ == "__main__":
    try:
        if PHASE == "main":
            main_phase()
        print(json.dumps(res))
        print("TOTAL %d/%d PASS" % (sum(res.values()), len(res)))
    finally:
        kill()
        reg_del_tree(PROTO_KEY)
    sys.exit(0 if res and all(res.values()) else 1)
