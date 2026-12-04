"""Offline test of the Update button in the real onedir exe, using the fake yt-dlp."""
import os, shutil, subprocess, sys, time
sys.path.insert(0, r"C:/Users/Hassan/Desktop/ytdl-app/_test")
import e2e
R = e2e.ROOT
RUN = R + "/_test/run_upd"; e2e.RUN = RUN
shutil.rmtree(RUN, ignore_errors=True)
shutil.copytree(R + "/dist_od/YouTubeDownloader", RUN)
os.makedirs(RUN + "/bin")
for n in ("yt-dlp", "ffmpeg", "ffprobe"):
    shutil.copy(R + f"/_test/fake/{n}.exe", RUN + f"/bin/{n}.exe")

def kill():
    subprocess.run(["powershell.exe", "-NoProfile", "-Command", "Get-Process YouTubeDownloader,yt-dlp -ErrorAction SilentlyContinue | Stop-Process -Force"])

def run(mode, busy=False):
    kill(); time.sleep(1)
    p = e2e.launch({"FAKE_UPD": mode})
    try:
        pg = e2e.Page(); time.sleep(2.5)
        if busy:
            pg.ev("api.add_job ? 1 : 0")
        v0 = pg.ev("document.querySelector('#ver').textContent")
        pg.ev("document.querySelector('#updS').click()")
        time.sleep(0.4)
        mid = pg.ev("document.querySelector('#updT').textContent")
        for _ in range(40):
            time.sleep(0.5)
            if pg.ev("document.querySelector('#updT').textContent") != mid: break
        time.sleep(0.5)
        toast = pg.ev("(document.querySelector('.toast')||{}).innerText")
        v1 = pg.ev("document.querySelector('#ver').textContent")
        print(f"[{mode}] {v0} -> {v1} | during='{mid}' | toast={toast!r}")
        return pg
    finally:
        pass

try:
    run("uptodate"); run("new"); run("fail"); run("perm")
finally:
    kill()
