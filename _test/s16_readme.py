"""README screenshots from the REAL exe (offline, fake yt-dlp, sample titles).
Writes every docs/*.png except logo.png. usage: s16_readme.py [app_dir]"""
import base64, json, os, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s12
if len(sys.argv) > 1: s12.APP = sys.argv[1]
OUT = s12.ROOT + "/docs/"
s12.prep()
json.dump({"tag_name": "v2.3.0"}, open(s12.RUN + "/same.json", "w"))          # no update banner in README shots
env = s12.env_for("file:///" + s12.RUN + "/same.json", fast=False)
env.update(FAKE_TITLE="Building a Home Lab - Full Walkthrough", FAKE_CHAN="Tech Notes", FAKE_PL="Python Crash Course", FAKE_EP="Lesson")
p = subprocess.Popen([s12.RUN + "/Sahab.exe"], env=env, cwd=s12.RUN)
try:
    pg = s12.CDP(); ev = pg.ev
    s12.wait_for(ev, "typeof APPV!=='undefined'&&APPV.length>0", 40); time.sleep(1)
    pg.call("Emulation.setDeviceMetricsOverride", width=1920, height=992, deviceScaleFactor=1, mobile=False)
    def SHOT(name):
        ev("{document.querySelector('#ver').textContent='yt-dlp 2026.11.23';document.querySelectorAll('.toast').forEach(t=>t.remove())}"); time.sleep(.3)
        r = pg.call("Page.captureScreenshot", format="png")
        open(OUT + name, "wb").write(base64.b64decode(r["result"]["data"])); print("wrote", OUT + name)
    ev("{if(SH)closeSheet();cfg.lang='en';cfg.theme='dark';cfg.confirm=false;cfg.folder='D:\\\\Downloads\\\\Sahab';saveCfg();applyAll()}")
    time.sleep(.5)
    def add(u, at=None):   # files go to the scratch folder; D:\Downloads\Sahab is only what the window shows
        ev("api.add([%s],{...cleanO(cfg),folder:%s},null,null,%s)" % (json.dumps(u), json.dumps(s12.OUT.replace("/", "\\")), "null" if at is None else str(int(at))))
        time.sleep(.4)
    def name(part, title, chan):   # sample titles for jobs the fake never fetched (scheduled / failed at fetch)
        ev("{const j=[...jobs.values()].find(j=>j.url.includes(%s));if(j){j.title=%s;j.channel=%s;upsert(j)}}" % (json.dumps(part), json.dumps(title), json.dumps(chan)))
    add("https://www.youtube.com/watch?v=geo1")
    add("https://www.instagram.com/reel/C8xYz12/")
    add("https://www.facebook.com/watch?v=123456")
    add("https://www.tiktok.com/@dance.crew/video/777")
    s12.wait_for(ev, "[...jobs.values()].filter(j=>j.status==='done').length>=3", 60)
    add("https://www.youtube.com/watch?v=night", time.time() + 6 * 3600)
    add("https://www.youtube.com/playlist?list=PLfake")
    s12.wait_for(ev, "[...jobs.values()].some(j=>j.pl&&j.status==='downloading'&&j.idx>=2)", 60)
    name("geo1", "Live Concert - Full Show (2026)", "Cairo Opera House")
    name("night", "Night Sky Timelapse 4K", "Desert Skies")
    time.sleep(.5)
    ev("{const u=document.querySelector('#url');u.value='https://www.facebook.com/watch?v=1';u.dispatchEvent(new Event('input'));document.querySelector('#scroll').scrollTop=0}")
    time.sleep(.6)
    SHOT("main-dark.png")
    ev("{const u=document.querySelector('#url');u.value='';u.dispatchEvent(new Event('input'));const s=document.querySelector('#scroll');s.scrollTop=document.querySelector('#lhrow').offsetTop-20}")
    time.sleep(.6)
    SHOT("downloads.png")
    s12.wait_for(ev, "[...jobs.values()].every(j=>['done','error','scheduled'].includes(j.status))", 120, 0.5)
    ev("document.querySelector('.nav[data-f=history]').click()"); time.sleep(1.2)
    ev("{document.querySelectorAll('#hlist .hrow .ttl').forEach(e=>{if(e.textContent.includes('geo1'))e.textContent='Live Concert - Full Show (2026)'})}")
    SHOT("history.png")
    # the smaller shots of the table: Arabic, light theme, playlist dialog, settings
    pg.call("Emulation.setDeviceMetricsOverride", width=1358, height=954, deviceScaleFactor=1, mobile=False)
    def look(lang, theme):
        ev("{cfg.lang='%s';cfg.theme='%s';filter='all';applyAll();document.querySelector('#scroll').scrollTop=0}" % (lang, theme)); time.sleep(.6)
    look("ar", "dark"); SHOT("main-arabic.png")
    look("en", "light"); SHOT("main-light.png")
    look("en", "dark")
    ev("openSettings()"); time.sleep(.7); SHOT("settings.png")
    ev("{document.querySelector('#panel').classList.remove('show');hideScrim()}"); time.sleep(.4)
    ev("{cfg.confirm=true;const u=document.querySelector('#url');u.value='https://www.youtube.com/playlist?list=PLfake2';u.dispatchEvent(new Event('input'));document.querySelector('#go').click()}")
    s12.wait_for(ev, "document.querySelectorAll('#dlg .pi').length>0", 25); time.sleep(1)
    SHOT("playlist-dialog.png")
finally:
    s12.kill(); s12.reg_del_tree(s12.PROTO_KEY)
