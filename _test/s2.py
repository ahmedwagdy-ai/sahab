def wait_for(expr, timeout=60, step=0.4):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = ev(expr)
        if v: return v
        time.sleep(step)
    return None
OUT = "C:\\\\Users\\\\Hassan\\\\Desktop\\\\ytdl-app\\\\_test\\\\run\\\\out2"
ev(f"cfg.folder='{OUT}';cfg.lang='ar';cfg.confirm=true;cfg.arch=true;cfg.tracks='aren';cfg.quality='1080';cfg.subs=false;cfg.sb=[];cfg.rate='0';cfg.cookies='none';cfg.tpl='title';applyAll()")
# --- playlist through the confirm dialog
ev("document.querySelector('#url').value='https://www.youtube.com/playlist?list=PLfake';document.querySelector('#url').dispatchEvent(new Event('input'));document.querySelector('#go').click()")
print("dlg open:", wait_for("document.querySelectorAll('.pi').length"), "items")
print("plall auto:", ev("cfg.plall"), "| hint:", ev("document.querySelector('#plhint').classList.contains('show')"))
ev("""(()=>{const i=document.querySelector('#dlg input[data-i=range]');i.value='2-5';i.dispatchEvent(new Event('input',{bubbles:true}))})()""")
ev("document.querySelector('#dlg [data-k=rev] .tog').click()")
time.sleep(0.8)
print("sel:", ev("document.querySelector('#selc').textContent"), "|", ev("document.querySelector('#sum').textContent"))
pg_shot = RUN + "/dlg.png"; shot(pg_shot)
ev("document.querySelector('#dgo').click()")
print("running:", wait_for("[...jobs.values()].some(j=>j.status==='downloading'&&j.idx>=1)"))
print("item label:", ev("[...jobs.values()][0].item+' '+[...jobs.values()][0].idx+'/'+[...jobs.values()][0].total"))
# pause then resume
ev("document.querySelector('.job [data-a=pause]').click()")
print("paused:", wait_for("[...jobs.values()][0].status==='paused'", 15))
n_before = len(argv())
time.sleep(1.0)
ev("document.querySelector('.job [data-a=resume]').click()")
print("resumed->done:", wait_for("[...jobs.values()][0].status==='done'", 90))
print("pct:", ev("[...jobs.values()][0].pct"), "err:", ev("[...jobs.values()][0].error"), "is_dir:", ev("[...jobs.values()][0].is_dir"), "path:", ev("[...jobs.values()][0].path"))
dls = [x for x in argv() if "--progress" in x]
print("download calls:", len(dls))
for d in dls:
    print("  ", " ".join(d[d.index("--yes-playlist"):][:1] + [x for x in d if x in ("--playlist-reverse","--download-archive")] + [d[d.index("--playlist-items")+1] if "--playlist-items" in d else "(no items)"]))
print("archive arg:", [d[d.index("--download-archive")+1] for d in dls][:1])
# --- error path
ev("cfg.confirm=false;applyAll()")
ev("document.querySelector('#url').value='https://www.youtube.com/watch?v=bad';document.querySelector('#go').click()")
print("err job:", wait_for("[...jobs.values()].some(j=>j.status==='error')", 20), ev("[...jobs.values()].find(j=>j.status==='error').error"))
# --- cancel a running one
ev("document.querySelector('#url').value='https://www.youtube.com/watch?v=slow1';document.querySelector('#go').click()")
wait_for("[...jobs.values()].some(j=>j.url.endsWith('slow1')&&j.status==='downloading')", 30)
ev("document.querySelector('.job [data-a=cancel]').click()")
print("cancel:", wait_for("[...jobs.values()].some(j=>j.url.endsWith('slow1')&&j.status==='cancelled')", 15))
print("procs left:", subprocess.run('tasklist | findstr /i "yt-dlp"', shell=True, capture_output=True, text=True).stdout.strip() or "none")
print("errs:", ev("JSON.stringify(window.__e||[])"))
