def wait_for(expr, timeout=40, step=0.5):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = ev(expr)
        if v: return v
        time.sleep(step)
    return None

print("boot:", ev("document.querySelector('#h1').textContent+' | ver='+document.querySelector('#ver').textContent+' | warn='+document.querySelector('#warn').classList.contains('show')"))
ev("cfg.folder='C:\\\\Users\\\\Hassan\\\\Desktop\\\\ytdl-app\\\\_test\\\\run\\\\out';cfg.lang='en';cfg.confirm=false;applyAll();api.save_cfg(cfg)")

# 1) single video, quick add (no confirm), 720p, tracks ar, SponsorBlock + rate + template
ev("cfg.quality='720';cfg.tracks='ar';cfg.sb=['sponsor','intro'];cfg.rate='3';cfg.tpl='chan';cfg.cookies='firefox';cfg.subs=true;applyAll()")
ev("document.querySelector('#url').value='https://www.youtube.com/watch?v=abc';document.querySelector('#go').click()")
print("done1:", wait_for("[...jobs.values()].some(j=>j.status==='done')"))
print("job1:", ev("JSON.stringify([...jobs.values()].map(j=>({s:j.status,t:j.title,est:j.est,ch:j.chapters,path:j.path,size:j.size,err:j.error})))"))
a = argv()
print("calls:", len(a))
dl = [x for x in a if "--progress" in x][-1]
print("DOWNLOAD ARGV:", " ".join(dl))
