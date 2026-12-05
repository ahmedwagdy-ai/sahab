"""Smoke-test the onefile portable Sahab.exe offline (fake yt-dlp): boots, brand, tools found, settings land beside exe, one fake download."""
import os, shutil, subprocess, sys, time
sys.path.insert(0, r"C:/Users/Hassan/Desktop/ytdl-app/_test")
import e2e
R = e2e.ROOT
RUN = R + "/_test/run_port"; e2e.RUN = RUN
shutil.rmtree(RUN, ignore_errors=True)
os.makedirs(RUN + "/bin")
shutil.copy(R + "/dist_one/Sahab.exe", RUN)
for n in ("yt-dlp", "ffmpeg", "ffprobe"):
    shutil.copy(R + f"/_test/fake/{n}.exe", RUN + f"/bin/{n}.exe")
def kill():
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", "Get-Process Sahab,yt-dlp,msedgewebview2 -ErrorAction SilentlyContinue | Stop-Process -Force"])
kill(); time.sleep(1)
env = dict(os.environ, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--remote-debugging-port=9333", WEBVIEW2_USER_DATA_FOLDER=RUN + "/wv", YTDL_DRYRUN="1")
t0 = time.time()
p = subprocess.Popen([RUN + "/Sahab.exe"], env=env, cwd=RUN)
try:
    pg = e2e.Page(); ev = pg.ev
    for _ in range(40):
        if ev("typeof jobs!=='undefined'&&document.querySelector('#ver').textContent.length>6"): break
        time.sleep(.5)
    print(f"boot {time.time()-t0:.1f}s | brand:", ev("document.querySelector('.brand b').textContent"), "| title:", ev("document.title"),
          "| ver:", ev("document.querySelector('#ver').textContent"), "| tools warn:", ev("document.querySelector('#warn').classList.contains('show')"))
    ev("cfg.confirm=false;cfg.folder='" + (RUN + "/out").replace('/', '\\\\') + "';applyAll()")
    ev("document.querySelector('#url').value='https://www.instagram.com/reel/C8x/';document.querySelector('#url').dispatchEvent(new Event('input'));document.querySelector('#go').click()")
    for _ in range(60):
        if ev("[...jobs.values()].some(j=>j.status==='done'||j.status==='completed')"): break
        time.sleep(.5)
    print("job statuses:", ev("[...jobs.values()].map(j=>j.status).join(',')"))
    time.sleep(1)
    print("beside exe:", sorted(f for f in os.listdir(RUN) if f != 'wv'))
finally:
    kill()
