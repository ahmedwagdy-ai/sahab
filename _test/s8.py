"""README screenshots from the REAL Sahab exe + fake yt-dlp (sample titles, no internet)."""
import os, shutil, subprocess, sys, time
sys.path.insert(0, r"C:/Users/Hassan/Desktop/ytdl-app/_test")
import e2e
R = e2e.ROOT
RUN = R + "/_test/run_shot"; e2e.RUN = RUN
shutil.rmtree(RUN, ignore_errors=True)
shutil.copytree(R + "/dist_od/Sahab", RUN)
os.makedirs(RUN + "/bin")
for n in ("yt-dlp", "ffmpeg", "ffprobe"):
    shutil.copy(R + f"/_test/fake/{n}.exe", RUN + f"/bin/{n}.exe")
OUT = R + "/docs/"
os.makedirs(OUT, exist_ok=True)
def kill():
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", "Get-Process Sahab,yt-dlp,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"])
kill(); time.sleep(1)
env = dict(os.environ, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--remote-debugging-port=9333", WEBVIEW2_USER_DATA_FOLDER=RUN + "/wv",
           FAKE_LOG=RUN + "/argv.log", YTDL_DRYRUN="1", FAKE_TITLE="Building a Home Lab — Full Walkthrough", FAKE_CHAN="Tech Notes",
           FAKE_PL="Python Crash Course", FAKE_EP="Lesson")
p = subprocess.Popen([RUN + "/Sahab.exe"], env=env, cwd=RUN)
try:
    pg = e2e.Page(); ev = pg.ev
    def SHOT(path):
        ev("document.querySelector('#ver').textContent='yt-dlp 2026.11.23'"); pg.shot(path)
    time.sleep(2.5); ev("document.querySelector('#ver').textContent='yt-dlp 2026.11.23'")
    def wait_for(expr, t=40):
        t0 = time.time()
        while time.time() - t0 < t:
            v = ev(expr)
            if v: return v
            time.sleep(.4)
    out = "D:\\\\Downloads\\\\Sahab"
    ev(f"cfg.lang='en';cfg.theme='dark';cfg.confirm=false;cfg.folder='{out}';applyAll()")
    ev("document.querySelector('#scroll').scrollTop=0")
    SHOT(OUT + "empty.png") if False else None
    for u in ("https://www.youtube.com/watch?v=aaa", "https://www.youtube.com/playlist?list=PLfake"):
        ev(f"document.querySelector('#url').value='{u}';document.querySelector('#url').dispatchEvent(new Event('input'));document.querySelector('#go').click()")
        time.sleep(2)
    wait_for("[...jobs.values()].some(j=>j.status==='downloading'&&j.pct>30)")
    time.sleep(.5)
    ev("document.querySelector('#scroll').scrollTop=0"); SHOT(OUT + "main-dark.png")
    # playlist confirm dialog
    ev("cfg.confirm=true;applyAll()")
    ev("document.querySelector('#url').value='https://www.youtube.com/playlist?list=PLfake';document.querySelector('#url').dispatchEvent(new Event('input'));document.querySelector('#go').click()")
    wait_for("document.querySelectorAll('.pi').length"); time.sleep(.6)
    ev("document.querySelector('#dlg .db').scrollTop=250"); SHOT(OUT + "playlist-dialog.png")
    ev("document.querySelector('#dlg .cancel, #dlg .dh .x, #dx')&&document.querySelector('#dlg .cancel, #dlg .dh .x, #dx').click()")
    time.sleep(.5)
    ev("cfg.confirm=false;cfg.theme='light';applyAll()"); time.sleep(.4)
    ev("document.querySelector('#scroll').scrollTop=0"); SHOT(OUT + "main-light.png")
    ev("cfg.lang='ar';cfg.theme='dark';applyAll()"); time.sleep(.4)
    ev("document.querySelector('#scroll').scrollTop=0"); SHOT(OUT + "main-arabic.png")
    ev("document.querySelector('#openS').click()"); time.sleep(.7); SHOT(OUT + "settings.png")
    print(sorted(os.listdir(OUT)))
finally:
    kill()
