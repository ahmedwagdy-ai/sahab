"""Offline E2E for multi-site support (fake yt-dlp, no network)."""
import os, shutil, subprocess, sys, time, json
sys.path.insert(0, r"C:/Users/Hassan/Desktop/ytdl-app/_test")
import e2e
R = e2e.ROOT
RUN = R + "/_test/run_sites"; e2e.RUN = RUN
SRC = os.environ.get("SAHAB_SRC") or os.environ["LOCALAPPDATA"].replace("\\", "/") + "/Temp/sahab_inst"   # 2.2: app dir override
shutil.rmtree(RUN, ignore_errors=True)
shutil.copytree(SRC, RUN, ignore=shutil.ignore_patterns("bin","unins*","settings.json","history.json","ipc.port","archive.txt"))
os.makedirs(RUN + "/bin")
for n in ("yt-dlp", "ffmpeg", "ffprobe"):
    shutil.copy(R + f"/_test/fake/{n}.exe", RUN + f"/bin/{n}.exe")
def kill():
    sys.argv, a = sys.argv[:1], sys.argv
    import s12                       # path-scoped kill: only the test runs' own processes
    sys.argv = a; s12.kill()
kill(); time.sleep(1)
env = dict(os.environ, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--remote-debugging-port=9333", WEBVIEW2_USER_DATA_FOLDER=RUN + "/wv",
           FAKE_LOG=RUN + "/argv.log", FAKE_TITLE="Sample reel", FAKE_CHAN="sample.account",
           # 2.2: stay offline (no GitHub update check) and never touch the real HKCU sahab:// key
           SAHAB_UPDATE_URL="file:///" + RUN + "/no_update.json", SAHAB_PROTO_KEY=r"Software\Classes\sahab_e2e_s11", YTDL_DRYRUN="1")
p = subprocess.Popen([RUN + "/Sahab.exe"], env=env, cwd=RUN)
res = {}
def check(name, ok, info=""):
    res[name] = bool(ok); print(("PASS " if ok else "FAIL ") + name, info)
try:
    pg = e2e.Page(); ev = pg.ev; time.sleep(2.5)
    ev("if(typeof SH!=='undefined'&&SH)closeSheet()")   # 2.2: fresh settings show the first-run sheet
    def wait_for(expr, t=40):
        t0 = time.time()
        while time.time() - t0 < t:
            v = ev(expr)
            if v: return v
            time.sleep(.4)
    def add(url):
        ev(f"document.querySelector('#url').value={json.dumps(url)};document.querySelector('#url').dispatchEvent(new Event('input'));")
    ev("cfg.confirm=false;cfg.lang='ar';applyAll()")
    # 1 detect chip
    add("https://www.facebook.com/watch?v=123")
    check("detect-chip-fb", ev("document.querySelector('#detect').classList.contains('show')&&document.querySelector('#detect').textContent.includes('Facebook')"))
    add("https://example.org/clip/9")
    check("detect-chip-unknown", ev("document.querySelector('#detect').textContent.includes('example.org')"))
    add("")
    check("detect-chip-clears", ev("!document.querySelector('#detect').classList.contains('show')"))
    check("sites-row", ev("document.querySelectorAll('#sites .site-pill').length")>=6)
    check("ph-ar-generic", "أي رابط" in ev("document.querySelector('#url').placeholder"), ev("document.querySelector('#url').placeholder"))
    # 2 single downloads from several sites
    for u in ("https://www.instagram.com/reel/C8x/", "https://www.facebook.com/watch?v=123", "https://www.tiktok.com/@a/video/1", "https://example.org/clip/9"):
        add(u); ev("document.querySelector('#go').click()"); time.sleep(.5)
    ok = wait_for("[...jobs.values()].filter(j=>j.status==='done').length===4", 60)
    check("4-sites-done", ok, ev("[...jobs.values()].map(j=>j.site+':'+j.status).join(',')"))
    check("job-site-fields", ev("[...jobs.values()].map(j=>j.site).sort().join(',')") == "fb,ig,tt,web", ev("[...jobs.values()].map(j=>j.site+'/'+j.site_name).join(',')"))
    check("card-site-pills", ev("document.querySelectorAll('.job .site-pill').length")==4)
    # 3 argv sanity (template fallbacks)
    log = open(RUN + "/argv.log", encoding="utf-8").read()
    check("tpl-fallback", "%(title,id)s" in log)
    # 4 login-required flow
    add("https://www.instagram.com/p/login1/"); ev("document.querySelector('#go').click()")
    ok = wait_for("[...jobs.values()].some(j=>j.status==='error'&&j.login)", 20)
    check("login-flag", ok)
    check("login-box-shown", ev("document.querySelectorAll('.job .login').length")==1)
    ev("document.querySelector('#scroll').scrollTop=document.querySelector('.job .login').getBoundingClientRect().top-200+document.querySelector('#scroll').scrollTop")
    time.sleep(.4); pg.shot(R + "/_ref/s11_login.png")
    ev("document.querySelector('.job .login button[data-lg=firefox]').click()")
    ok = wait_for("[...jobs.values()].some(j=>j.url.includes('login1')&&j.status==='done')", 30)
    log = open(RUN + "/argv.log", encoding="utf-8").read()
    check("retry-with-firefox", ok and '"--cookies-from-browser", "firefox"' in log)
    # 5 non-YouTube playlist: confirm dialog + archive key
    ev("cfg.confirm=true;applyAll()")
    add("https://www.tiktok.com/@a/playlist/x"); ev("document.querySelector('#go').click()")
    wait_for("document.querySelectorAll('.pi').length", 20)
    check("tt-playlist-dialog", ev("document.querySelectorAll('.pi').length")==6, ev("document.querySelectorAll('.pi').length"))
    pg.shot(R + "/_ref/s11_dialog.png")
    ev("document.querySelector('#dx').click()")
    # 6 login error inside the dialog
    add("https://www.instagram.com/p/login2/"); ev("document.querySelector('#go').click()")
    wait_for("document.querySelectorAll('#dlg .login').length", 20)
    check("dialog-login-box", ev("document.querySelectorAll('#dlg .login').length")==1)
    pg.shot(R + "/_ref/s11_dlglogin.png")
    # 7 clipboard bar (simulate via checkClip stub)
    ev("(document.querySelector('#dx')||document.querySelector('#dc')).click();cfg.confirm=false;");time.sleep(.5)
    ev("api.clipboard=async()=>'https://www.instagram.com/reel/ZZZ999/ look';seenClip='';checkClip()")
    time.sleep(1.2)
    check("clip-bar-any-site", ev("document.querySelector('#clip').classList.contains('show')&&document.querySelector('#clip-u').textContent.includes('instagram.com')"))
    # shots
    ev("document.querySelector('#clip-x').click();cfg.lang='en';cfg.theme='dark';applyAll();document.querySelector('#scroll').scrollTop=0")
    add("https://www.facebook.com/watch?v=777"); time.sleep(.4)
    pg.shot(R + "/_ref/s11_main.png")
    print(json.dumps(res))
    sys.exit(0 if all(res.values()) else 1)
finally:
    kill()
    subprocess.run(["reg", "delete", r"HKCU\Software\Classes\sahab_e2e_s11", "/f"], capture_output=True)
