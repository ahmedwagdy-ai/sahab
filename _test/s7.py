"""Shoot the REAL Sahab exe (onedir) with the fake yt-dlp, in both themes/languages. No internet."""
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
def kill():
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", "Get-Process Sahab,yt-dlp -ErrorAction SilentlyContinue | Stop-Process -Force"])
OUT = R + "/_ref/"
kill(); time.sleep(1)
p = subprocess.Popen([RUN + "/Sahab.exe"], env=dict(os.environ, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--remote-debugging-port=9333",
     WEBVIEW2_USER_DATA_FOLDER=RUN + "/wv", FAKE_LOG=RUN + "/argv.log", YTDL_DRYRUN="1"), cwd=RUN)
try:
    pg = e2e.Page(); ev = pg.ev; time.sleep(2.5)
    def wait_for(expr, t=30):
        t0 = time.time()
        while time.time() - t0 < t:
            v = ev(expr)
            if v: return v
            time.sleep(.4)
    ev("cfg.lang='ar';cfg.theme='dark';cfg.confirm=false;cfg.folder='" + (R + "/_test/run_shot/out").replace('/', '\\\\') + "';applyAll()")
    for u in ("https://www.youtube.com/watch?v=aaa", "https://www.youtube.com/watch?v=bbb", "https://www.youtube.com/playlist?list=PLfake"):
        ev(f"document.querySelector('#url').value='{u}';document.querySelector('#url').dispatchEvent(new Event('input'));document.querySelector('#go').click()")
        time.sleep(1.8)
    wait_for("[...jobs.values()].some(j=>j.status==='downloading'&&j.pct>20)")
    time.sleep(1.5)
    ev("document.querySelector('#advT').click()"); time.sleep(.3)
    ev("document.querySelector('#scroll').scrollTop=0"); pg.shot(OUT + "r_dark_top.png")
    ev("document.querySelector('#scroll').scrollTop=999"); pg.shot(OUT + "r_dark_jobs.png")
    ev("cfg.theme='light';cfg.lang='en';applyAll()"); time.sleep(.5)
    ev("document.querySelector('#scroll').scrollTop=999"); pg.shot(OUT + "r_light_jobs.png")
    ev("document.querySelector('#scroll').scrollTop=0"); pg.shot(OUT + "r_light_top.png")
    ev("document.querySelector('#openS').click()"); time.sleep(.6); pg.shot(OUT + "r_light_settings.png")
    print("jobs:", ev("jobs.size"))
finally:
    kill()
