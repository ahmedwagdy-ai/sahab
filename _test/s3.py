import ctypes
def wait_for(expr, timeout=40, step=0.4):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = ev(expr)
        if v: return v
        time.sleep(step)
    return None
u = ctypes.windll.user32
def hwnd():
    return u.FindWindowW(None, "YouTube Downloader")
def close_window():
    u.PostMessageW(hwnd(), 0x10, 0, 0)   # WM_CLOSE
OUT = "C:\\\\Users\\\\Hassan\\\\Desktop\\\\ytdl-app\\\\_test\\\\run\\\\out3"
ev(f"cfg.folder='{OUT}';cfg.lang='en';cfg.confirm=false;cfg.plall=false;cfg.tray=false;cfg.after=['toast','sound','off'];applyAll();api.save_cfg(cfg)")

# A) close with a running download and tray OFF -> confirm dialog, window stays
ev("document.querySelector('#url').value='https://www.youtube.com/watch?v=one';document.querySelector('#go').click()")
wait_for("[...jobs.values()].some(j=>j.status==='downloading')", 30)
close_window(); time.sleep(1.5)
print("A) ask-close shown:", ev("document.querySelector('#q2').classList.contains('show')"), "| window alive:", bool(hwnd()), "| text:", ev("document.querySelector('#q2t').textContent")[:60])
ev("document.querySelector('#q2n').click()")

# B) shutdown banner after the batch finishes (dry-run: no real shutdown)
print("B) done:", wait_for("[...jobs.values()].every(j=>j.status==='done')", 60))
print("B) shutdown banner:", wait_for("document.querySelector('#sd').classList.contains('show')", 15), "|", ev("document.querySelector('#sdt').textContent"))
ev("document.querySelector('#sdx').click()")
print("B) banner hidden after cancel:", not ev("document.querySelector('#sd').classList.contains('show')"))
print("B) real shutdown command issued:", subprocess.run('tasklist | findstr /i shutdown', shell=True, capture_output=True, text=True).stdout.strip() or "no (dry-run)")

# C) tray ON: closing hides the window, downloads keep running
ev("cfg.tray=true;cfg.after=['toast'];applyAll();api.save_cfg(cfg)")
time.sleep(1.0)
ev("document.querySelector('#url').value='https://www.youtube.com/watch?v=two';document.querySelector('#go').click()")
wait_for("[...jobs.values()].some(j=>j.url.endsWith('two')&&j.status==='downloading')", 30)
close_window(); time.sleep(1.5)
vis = u.IsWindowVisible(hwnd())
print("C) window visible after close:", bool(vis), "| process alive:", proc.poll() is None)
print("C) still downloading in background:", wait_for("[...jobs.values()].some(j=>j.url.endsWith('two')&&j.status==='done')", 60))
ev("api.show_window()"); time.sleep(1)
print("C) restored via show_window:", bool(u.IsWindowVisible(hwnd())))

# D) tray menu 'exit' path = force_close -> process ends
try:
    ev("api.force_close()")
except Exception:
    pass
t0 = time.time()
while proc.poll() is None and time.time() - t0 < 15: time.sleep(0.5)
print("D) exited:", proc.poll() is not None, "code:", proc.poll())
print("procs left:", subprocess.run('tasklist | findstr /i "yt-dlp YouTubeDown"', shell=True, capture_output=True, text=True).stdout.strip() or "none")
