"""Sahab 2.3 option toolbar on the REAL onedir exe (fake yt-dlp, offline).

usage: s18_options.py [app_dir] [--shots DIR]
Real mouse / keyboard events (CDP Input) on every control of the toolbar, the confirm dialog, the advanced options and
the settings; what reaches yt-dlp is read from FAKE_LOG. Also: hiding rules, "no audio" round trip, 2.2 settings.json,
persistence after a restart, menus inside the window at 1280 / 1100 / 880, AR/EN, dark/light.
"""
import json, os, subprocess, sys, time
argv0 = sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s12  # noqa: E402  (app dir and --shots are parsed there)
from s12 import check, wait_for, res, jread  # noqa: E402
if "--shots" not in argv0:
    s12.SHOTS = s12.TMP + "/sahab_v23/build/shots"; os.makedirs(s12.SHOTS, exist_ok=True)
sys.path.insert(0, s12.ROOT)
import app  # noqa: E402  (expected format strings)
s12.PROTO_KEY = r"Software\Classes\sahab_e2e_s18"
OUT = s12.OUT.replace("/", "\\")
SET = s12.DATA + "/settings.json"
pg = ev = None
N = [0]


def start(upd):
    global pg, ev
    p = subprocess.Popen([s12.RUN + "/Sahab.exe"], env=s12.env_for(upd), cwd=s12.RUN)
    pg = s12.CDP(); ev = pg.ev
    ok = wait_for(ev, "typeof jobs!=='undefined'&&APPV.length>0&&!!document.querySelector('#quick .dd')", 40)
    time.sleep(1)
    return ok


def mouse(x, y):
    for t in ("mouseMoved", "mousePressed", "mouseReleased"):
        pg.call("Input.dispatchMouseEvent", type=t, x=x, y=y, button="none" if t == "mouseMoved" else "left", clickCount=0 if t == "mouseMoved" else 1)
    time.sleep(.18)


def click(sel, scroll=True):
    """A real click in the middle of the element; False when it is missing or covered by something else."""
    r = ev("(()=>{const e=document.querySelector(%s);if(!e||!e.getClientRects().length)return null;%s"
           "const b=e.getBoundingClientRect(),x=b.left+b.width/2,y=b.top+b.height/2,h=document.elementFromPoint(x,y);return {x,y,hit:!!h&&(e.contains(h)||h.contains(e))}})()"
           % (json.dumps(sel), "e.scrollIntoView({block:'nearest'});" if scroll else ""))
    if not isinstance(r, dict) or not r["hit"]:
        print("   click missed:", sel, r); return False
    mouse(r["x"], r["y"]); return True


VK = {"ArrowDown": 40, "ArrowUp": 38, "ArrowLeft": 37, "ArrowRight": 39, "Escape": 27, "Enter": 13, " ": 32, "Home": 36, "End": 35, "Tab": 9}
def key(k):
    kw = dict(key=k, code="Space" if k == " " else k, windowsVirtualKeyCode=VK[k])
    if k in ("Enter", " "): kw["text"] = "\r" if k == "Enter" else " "
    pg.call("Input.dispatchKeyEvent", type="keyDown", **kw)
    pg.call("Input.dispatchKeyEvent", type="keyUp", **{x: y for x, y in kw.items() if x != "text"})
    time.sleep(.15)


def F(k, box="#quick"): return f"{box} .fld[data-k={k}]"
def pop(): return ev("!!document.querySelector('.pop')")
def label(k, box="#quick"): return ev("(document.querySelector(%s)||{}).textContent" % json.dumps(F(k, box) + " .dd .v"))
def items(): return ev("[...document.querySelectorAll('.pop .it')].map(e=>e.dataset.v)")


def pick(k, v, box="#quick"):
    """open the menu, click the entry, menu closes"""
    ok = click(F(k, box) + " .dd") and pop()
    ok = ok and click(f".pop .it[data-v='{v}']") and not pop()
    return bool(ok)


def kind(v, box="#quick"): return click(F("kind", box) + f" [data-kd={v}]")
def shown(k, box="#quick"): return ev("(()=>{const e=document.querySelector(%s);return !!e&&e.getClientRects().length>0})()" % json.dumps(F(k, box)))
def cfg(k): return ev("cfg[%s]" % json.dumps(k))
def log(): return [json.loads(l) for l in s12.argv_text().splitlines() if l.strip()]
def val(a, f): return a[a.index(f) + 1] if f in a else None


def download(url=None, dialog=False):
    """press Download, wait until the job is done -> argv of the real download"""
    N[0] += 1; u = url or f"https://www.youtube.com/watch?v=opt&id=o{N[0]}"
    n0 = len(log())
    ev("{const u=document.querySelector('#url');u.value=%s;u.dispatchEvent(new Event('input'))}" % json.dumps(u))
    click("#go")
    if dialog: return u, n0
    return finish(u, n0)


def finish(u, n0):
    ok = wait_for(ev, "[...jobs.values()].some(j=>j.url===%s&&j.status==='done')" % json.dumps(u), 40, .15)
    if not ok: print("   job:", ev("[...jobs.values()].filter(j=>j.url===%s).map(j=>j.status+' '+j.error)" % json.dumps(u)))
    dl = [a for a in log()[n0:] if "--progress" in a or any("@@P|" in x for x in a)]
    return dl[-1] if ok and dl else []


def fmt(**o): return app.select_args({**app.OPT_DEFAULTS, **o})
def has_fmt(a, **o):
    w = fmt(**o); s = json.dumps(a)
    return bool(a) and all(json.dumps(x) in s for x in w)


def fits():
    return ev("(()=>{const p=document.querySelector('.pop');if(!p)return null;const r=p.getBoundingClientRect(),x=[...p.querySelectorAll('.it')];"
              "const cut=x.filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>e.dataset.v);x[0].scrollIntoView({block:'nearest'});const a=x[0].getBoundingClientRect();x[x.length-1].scrollIntoView({block:'nearest'});const z=x[x.length-1].getBoundingClientRect();"
              "return {ok:r.left>=0&&r.top>=0&&r.right<=innerWidth+.5&&r.bottom<=innerHeight+.5&&a.top>=r.top-1&&z.bottom<=r.bottom+1&&!cut.length,r:[r.left,r.top,r.right,r.bottom].map(Math.round),w:innerWidth,h:innerHeight,cut}})()")


def main():
    upd = s12.prep(); s12.reg_del_tree(s12.PROTO_KEY)
    # ---------- a settings.json as 2.2.0 wrote it, "video without sound"
    old = {"kind": "mute", "tracks": "ar", "quality": "720", "subs": True, "plall": False, "range": "", "rev": False, "arch": True, "sb": ["sponsor"],
           "clipFrom": "", "clipTo": "", "tpl": "chan", "rate": "3", "retry": "inf", "cookies": "firefox", "folder": OUT, "lang": "ar", "theme": "dark",
           "after": ["toast", "sound"], "tray": False, "confirm": False, "parallel": 3, "history": [], "first_run": False, "upd_check": False,
           "last_check": 0, "skip_ver": "", "jobs": []}
    json.dump(old, open(SET, "w", encoding="utf-8"))
    check("boot with a 2.2 settings.json", start(upd))
    pg.call("Emulation.setDeviceMetricsOverride", width=1280, height=860, deviceScaleFactor=1, mobile=False); time.sleep(.5)
    s = ev("({kd:document.querySelector('#quick [data-kd].on').dataset.kd,k:cfg.kind,t:cfg.tracks,s:cfg.subs,q:cfg.quality,p:cfg.parallel})")
    check("2.2 mute loads: Video + 'no audio', the rest intact", s == {"kd": "video", "k": "mute", "t": "ar", "s": True, "q": "720", "p": 3}
          and label("tracks") == "بدون صوت" and label("quality") == "720p" and label("subs") == "العربية والإنجليزية", (s, label("tracks")))
    a = download()
    check("2.2 mute -> argv", has_fmt(a, kind="mute", quality="720") and val(a, "--sponsorblock-remove") == "sponsor" and val(a, "--limit-rate") == "3M"
          and val(a, "--retries") == "infinite" and val(a, "--cookies-from-browser") == "firefox" and "\\Fake Channel - Fake Video" in (val(a, "-o") or ""), a)  # name already resolved from the saved info
    # ---------- layout: one row, measured height; default values, then the "no audio" + subtitles pair of the old settings (not saved)
    for vals, js in (("defaults", "{kind:'video',tracks:'aren',quality:'1080',subs:false,folder:'D:/Dpwnloaded/Sahab'}"),
                     ("no audio + subtitles", "{kind:'mute',tracks:'ar',quality:'720',subs:true,folder:'D:/Dpwnloaded/Sahab'}")):
      for w in (1280, 1100, 1000, 880):
        pg.call("Emulation.setDeviceMetricsOverride", width=w, height=860 if w > 900 else 620, deviceScaleFactor=1, mobile=False)
        for lang in ("ar", "en"):
            ev("{Object.assign(cfg,%s);cfg.lang='%s';applyAll()}" % (js, lang)); time.sleep(.35)
            m = ev("(()=>{const q=document.querySelector('#quick'),o=q.querySelector('.obar'),c=[...o.children].filter(e=>e.getClientRects().length).map(e=>e.getBoundingClientRect()),b=o.getBoundingClientRect();"
                   "return {quick:Math.round(q.getBoundingClientRect().height),bar:Math.round(b.height),rows:new Set(c.map(r=>Math.round(r.bottom))).size,over:c.some(r=>r.left<b.left-1||r.right>b.right+1)}})()")
            if vals == "defaults" or w != 1000: check(f"toolbar one row {w} {lang}, {vals}", m["rows"] == 1 and not m["over"] and m["bar"] < 80, m)
            else: print("  info", w, lang, vals, m)
    ev("{Object.assign(cfg,%s);applyAll()}" % json.dumps({k: old[k] for k in ("kind", "tracks", "quality", "subs", "folder")})); time.sleep(.3)
    # ---------- menus inside the window, every size / language / theme
    for w, h in ((1280, 860), (1100, 760), (880, 620)):
        pg.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
        for lang, theme in (("ar", "dark"), ("ar", "light"), ("en", "light"), ("en", "dark")):
            ev("{cfg.lang='%s';cfg.theme='%s';applyAll();document.querySelector('#scroll').scrollTop=0}" % (lang, theme)); time.sleep(.3)
            bad = []
            for k in ("quality", "tracks", "subs"):
                click(F(k) + " .dd", scroll=False); f = fits()
                if not f or not f["ok"]: bad.append((k, f))
                if (w, lang, theme) in ((1280, "ar", "dark"), (880, "ar", "dark"), (1280, "en", "light")): pg.shot(f"menu_{k}_{w}_{lang}_{theme}.png")
                key("Escape")
            check(f"menus not clipped {w} {lang} {theme}", not bad, bad)
    pg.call("Emulation.setDeviceMetricsOverride", width=1280, height=860, deviceScaleFactor=1, mobile=False)
    ev("{cfg.lang='ar';cfg.theme='dark';applyAll()}"); time.sleep(.4)
    # neutral start
    ev("{Object.assign(cfg,{sb:[],rate:'0',retry:'10',cookies:'none',tpl:'title',subs:false,quality:'1080'});saveCfg();applyAll()}"); time.sleep(.4)
    # ---------- mute round trip
    check("menu order: 'no audio' is the last entry", click(F("tracks") + " .dd") and items() == ["aren", "ar", "orig", "all", "mute"], items()); key("Escape")
    kind("audio")
    check("no audio -> Audio: only Arabic / original, quality + subtitles hidden", not shown("quality") and not shown("subs") and cfg("kind") == "audio"
          and click(F("tracks") + " .dd") and items() == ["ar", "orig"], items()); key("Escape")
    pg.shot("main_audio_ar_dark.png")
    kind("video")
    check("back to Video keeps 'no audio'", cfg("kind") == "mute" and label("tracks") == "بدون صوت" and shown("quality") and shown("subs"), cfg("kind"))
    check("leaving 'no audio' via a language", pick("tracks", "orig") and cfg("kind") == "video" and cfg("tracks") == "orig")
    pick("tracks", "all"); pick("tracks", "mute")
    check("'no audio' does not overwrite the saved language", cfg("kind") == "mute" and cfg("tracks") == "all", (cfg("kind"), cfg("tracks")))
    kind("audio"); check("Audio shows a valid language for 'all'", label("tracks") == "اللغة الأصلية", label("tracks"))
    ev("lastVid.cfg='video'"); kind("video")
    check("the earlier audio language is restored", cfg("kind") == "video" and cfg("tracks") == "all" and label("tracks") == "جميع اللغات المتاحة", label("tracks"))
    # ---------- every toolbar value -> argv
    for q in ("2160", "1440", "1080", "720", "480", "360"):
        ok = pick("quality", q); a = download()
        check(f"quality {q} -> argv", ok and label("quality") == q + "p" and "res:" + q in str(val(a, "-S")) and has_fmt(a, quality=q, tracks="all"), val(a, "-S"))
    pick("quality", "1080")
    seen = set()
    for tr in ("aren", "ar", "orig", "all"):
        ok = pick("tracks", tr); a = download(); seen.add(val(a, "-f"))
        sem = {"aren": lambda f: "language^=ar" in f and "language^=en" in f, "ar": lambda f: "language^=ar" in f, "orig": lambda f: "language^=ar" not in f, "all": lambda f: "mergeall" in f or "--audio-multistreams" in a}[tr]
        check(f"tracks {tr} -> argv", ok and has_fmt(a, tracks=tr) and sem(val(a, "-f") or "") and "-x" not in a, val(a, "-f"))
    check("the four languages give different requests", len(seen) == 4, len(seen))
    ok = pick("tracks", "mute"); a = download()
    check("no audio -> argv", ok and has_fmt(a, kind="mute") and "ba" not in (val(a, "-f") or "").split("/")[0], val(a, "-f"))
    pick("tracks", "aren")
    ok = pick("subs", "1"); a = download(); s1 = cfg("subs")
    ok2 = pick("subs", "0"); b = download()
    check("subtitles on / off -> argv (stored as true/false)", ok and ok2 and s1 is True and cfg("subs") is False and "--embed-subs" in a and "--write-subs" in a
          and "--embed-subs" not in b and "--write-subs" not in b, (s1, cfg("subs")))
    kind("audio")
    for tr in ("orig", "ar"):
        ok = pick("tracks", tr); a = download()
        check(f"audio {tr} -> argv", ok and "-x" in a and val(a, "--audio-format") == "mp3" and has_fmt(a, kind="audio", tracks=tr) and "--embed-subs" not in a, val(a, "-f"))
    kind("video"); pick("tracks", "aren")
    # folder: the native picker cannot be driven here, so pick_folder is answered by the test; the choice must reach -o
    new = OUT + "\\other folder"; os.makedirs(new.replace("\\", "/"), exist_ok=True)
    check("the button calls the native folder picker (exists in the backend)", ev("typeof window.pywebview.api.pick_folder==='function'"))
    ev("{window._pf=api.pick_folder;window._arg=null;api.pick_folder=async x=>{window._arg=x;return %s}}" % json.dumps(new))
    click(F("folder") + " [data-folder]"); time.sleep(.3)
    lab = ev("document.querySelector('#quick [data-folder] .v').textContent"); tip = ev("document.querySelector('#quick [data-folder]').title"); a = download()
    check("save folder -> argv, short name on the button, full path in the tooltip", ev("window._arg") == OUT and lab == "other folder" and new in tip and (val(a, "-o") or "").startswith(new), (lab, tip, val(a, "-o")))
    ev("{api.pick_folder=async()=>null}"); click(F("folder") + " [data-folder]"); time.sleep(.3)
    check("cancelled picker keeps the folder", cfg("folder") == new)
    ev("{api.pick_folder=window._pf;cfg.folder=%s;saveCfg();applyAll()}" % json.dumps(OUT))
    # ---------- advanced options
    click("#advT"); time.sleep(.3)
    check("'advanced options' opens", ev("document.querySelector('#adv').classList.contains('show')&&document.querySelector('#advT').getAttribute('aria-expanded')==='true'"))
    ev("document.querySelector('#scroll').scrollTop=0"); pg.shot("advanced_open_ar_dark.png")
    adv = ev("[...document.querySelectorAll('#adv .fld')].map(e=>e.dataset.k)"); print("  advanced:", adv)
    box = {k: ("#adv" if k in adv else "#pbody") for k in ("tpl", "rate", "retry", "cookies", "arch", "plall", "sb", "clip")}
    def around(k, fn):
        """settings-panel options need the panel open"""
        pan = box[k] == "#pbody"
        if pan: click("#openS"); time.sleep(.6)
        r = fn(box[k])
        if pan: click("#closeS"); time.sleep(.5)
        return r
    for k, vs, test in (("tpl", ("chan", "date", "title"), lambda a, v: app.TPL[v].split("%(title")[0] in s12.json.dumps(a) if v != "title" else True),
                        ("rate", ("1", "3", "10", "0"), lambda a, v: val(a, "--limit-rate") == (None if v == "0" else v + "M")),
                        ("retry", ("3", "inf", "10"), lambda a, v: val(a, "--retries") == val(a, "--fragment-retries") == ("infinite" if v == "inf" else v)),
                        ("cookies", ("edge", "chrome", "firefox", "none"), lambda a, v: val(a, "--cookies-from-browser") == (None if v == "none" else v))):
        for v in vs:
            ok = around(k, lambda b: pick(k, v, b)); a = download()
            if k == "tpl":
                o = val(a, "-o") or ""; good = {"title": "Fake Channel" not in o and "0000" not in o, "chan": "Fake Channel - " in o or "%(channel" in o, "date": "0000 - " in o or "%(upload_date" in o}[v]
            else: good = test(a, v)
            check(f"{k} {v} -> argv", ok and a and good and cfg(k) == v, (ok, cfg(k), val(a, "-o") if k == "tpl" else ""))
    def sb(b):
        return all(click(F("sb", b) + f" .chip[data-v={x}]") for x in ("sponsor", "selfpromo", "intro", "outro", "interaction"))
    ok = around("sb", sb); a = download()
    check("segments: all five -> argv", ok and set((val(a, "--sponsorblock-remove") or "").split(",")) == {"sponsor", "selfpromo", "intro", "outro", "interaction"}, val(a, "--sponsorblock-remove"))
    around("sb", sb); a = download(); check("segments off again -> no argument", "--sponsorblock-remove" not in a)
    def typ(name, v): ev("{const i=document.querySelector('#adv input[data-i=%s]');i.focus();i.value=%s;i.dispatchEvent(new Event('input',{bubbles:true}));i.blur()}" % (name, json.dumps(v)))
    typ("clipFrom", "1:00"); typ("clipTo", "2:30"); a = download()
    check("part of the video -> argv", "00:01:00-" in str(val(a, "--download-sections")).replace("*1:00", "*00:01:00").replace("*0:01:00", "*00:01:00"), val(a, "--download-sections"))
    typ("clipFrom", ""); typ("clipTo", "")
    PL = "https://www.youtube.com/playlist?list=PLopt"
    ev("cfg.plall=false;applyAll()"); time.sleep(.2)
    check("range / reverse are off for a single video", ev("[...document.querySelectorAll('#adv .fld[data-k=range],#adv .fld[data-k=rev]')].every(e=>e.inert&&e.classList.contains('dim'))"))
    click(F("plall", "#adv") + " .tog"); check("whole playlist switch", cfg("plall") is True and not ev("document.querySelector('#adv .fld[data-k=rev]').inert"))
    typ("range", "2-4"); click(F("rev", "#adv") + " .tog")
    a = download(PL + "1")
    check("range + reverse + skip previous -> argv", "--yes-playlist" in a and val(a, "--playlist-items") == "2:4" and "--playlist-reverse" in a and val(a, "--download-archive"), a[:6])
    click(F("rev", "#adv") + " .tog"); typ("range", ""); ok = around("arch", lambda b: click(F("arch", b) + " .tog")); a = download(PL + "2")
    check("reverse off, skip previous off -> argv", ok and a and "--playlist-reverse" not in a and "--download-archive" not in a, a[:6])
    around("arch", lambda b: click(F("arch", b) + " .tog")); ev("{cfg.plall=false;saveCfg();applyAll()}")
    click("#advT")
    check("'advanced options' closes", not ev("document.querySelector('#adv').classList.contains('show')"))
    # ---------- keyboard only
    ev("document.querySelector('#quick .fld[data-k=quality] .dd').focus()")
    key("ArrowDown"); f0 = ev("document.activeElement.dataset.v")
    key("ArrowDown"); f1 = ev("document.activeElement.dataset.v"); key("End"); f2 = ev("document.activeElement.dataset.v"); key("ArrowDown"); f3 = ev("document.activeElement.dataset.v")
    key("Home"); key("ArrowDown"); key("Enter")
    foc = ev("document.activeElement.matches('#quick .fld[data-k=quality] .dd')")
    check("keyboard: arrows, Home/End, wrap, Enter, focus returns", (f0, f1, f2, f3) == ("1080", "720", "360", "2160") and cfg("quality") == "1440" and foc and not pop(), (f0, f1, f2, f3, cfg("quality"), foc))
    key("Enter"); o1 = pop(); key("Escape"); check("Enter opens, Esc closes without a change", o1 and not pop() and cfg("quality") == "1440" and ev("document.activeElement.matches('#quick .dd')"))
    key(" "); key("Home"); key(" "); check("Space opens and selects", cfg("quality") == "2160" and not pop(), cfg("quality"))
    key("ArrowDown"); key("Tab"); check("Tab closes the menu", not pop())
    ev("document.querySelector('#quick [data-kd].on').focus()"); key("ArrowLeft"); k1 = cfg("kind"); fk = ev("document.activeElement.dataset.kd"); key("ArrowRight")
    check("type switch with the arrows keeps the focus", k1 == "audio" and fk == "audio" and cfg("kind") == "video" and ev("document.activeElement.dataset.kd") == "video", (k1, fk, cfg("kind")))
    click(F("quality") + " .dd"); click(F("subs") + " .dd"); check("only one menu at a time", ev("document.querySelectorAll('.pop').length") == 1 and items() == ["0", "1"])
    mouse(640, 24); check("a press outside closes it", not pop())
    pick("quality", "1080")
    # ---------- confirm dialog
    ev("{cfg.confirm=true;saveCfg();applyAll()}"); time.sleep(.3); before = json.dumps(ev("({k:cfg.kind,q:cfg.quality,t:cfg.tracks})"))
    u, n0 = download(dialog=True); wait_for(ev, "!!document.querySelector('#dlg .obar')", 20); time.sleep(.8)
    order = ev("[...document.querySelectorAll('#dlg .obar .fld')].map(e=>e.dataset.k)")
    check("dialog has the same controls", order[:4] == ["kind", "quality", "tracks", "subs"] and "folder" in order, order)
    pg.shot("dialog_ar_dark.png")
    ok = pick("quality", "480", "#dlg") and pick("tracks", "mute", "#dlg")
    click(F("tracks", "#dlg") + " .dd"); f = fits(); pg.shot("dialog_menu_ar_dark.png")
    mouse(6, 430); time.sleep(.3)
    check("menu inside the dialog fits; a press on the backdrop closes only the menu", f and f["ok"] and not pop() and ev("dlgOpen()"), f)
    click(F("quality", "#dlg") + " .dd"); key("Escape"); check("Esc closes the menu first, not the dialog", not pop() and ev("dlgOpen()"))
    kind("audio", "#dlg"); hid = not shown("quality", "#dlg") and not shown("subs", "#dlg"); kind("video", "#dlg")
    check("dialog: Audio hides quality/subtitles, 'no audio' survives", hid and ev("draft.kind") == "mute" and shown("quality", "#dlg"))
    est = ev("({h:document.querySelector('#estTag').hidden,t:document.querySelector('#estTag').textContent})"); check("size chip shown when known", not est["h"] and "≈" in est["t"], est)
    click("#dgo"); a = finish(u, n0)
    check("dialog choices -> argv, settings unchanged", ok and has_fmt(a, kind="mute", quality="480") and json.dumps(ev("({k:cfg.kind,q:cfg.quality,t:cfg.tracks})")) == before, val(a, "-f"))
    u, n0 = download("https://www.facebook.com/watch?v=nomerge1", dialog=True); wait_for(ev, "!!document.querySelector('#dlg .obar')", 20); time.sleep(.9)
    est = ev("({h:document.querySelector('#estTag').hidden,v:document.querySelector('#estTag').getClientRects().length,t:document.querySelector('#dlg').textContent.includes('≈')})")
    check("unknown size: no size chip at all", est == {"h": True, "v": 0, "t": False}, est); key("Escape"); time.sleep(.4)
    check("Esc closes the dialog", not ev("dlgOpen()"))
    u, n0 = download("https://www.instagram.com/p/carousel5/", dialog=True); wait_for(ev, "document.querySelectorAll('#dlg .pi').length>0", 20); time.sleep(.6)
    c = ev("({rows:[...document.querySelectorAll('#dlg .pi .t')].map(e=>e.textContent),tag:document.querySelector('#dlg .tag.car').textContent,thumbs:document.querySelectorAll('#dlg .pi .pt').length})")
    check("carousel: numbered items, '3 عناصر'", all(f"العنصر {i}" in c["rows"][i - 1] for i in (1, 2, 3)) and "3 عناصر" in c["tag"] and c["thumbs"] == 3, c)
    pg.shot("dialog_carousel_ar_dark.png"); key("Escape"); time.sleep(.4)
    u, n0 = download(PL + "3", dialog=True); wait_for(ev, "document.querySelectorAll('#dlg .pi').length>0", 20); time.sleep(.8); pg.shot("dialog_playlist_ar_dark.png")
    check("playlist: '6 فيديوهات'", "6 فيديوهات" in ev("document.querySelector('#dlg').textContent")); key("Escape"); time.sleep(.4)
    # number agreement
    n = ev("[0,1,2,3,10,11,99,100,103,111].map(x=>L.ar.n_item(x))")
    check("Arabic number agreement", n == ["0 عنصر", "عنصر واحد", "عنصران", "3 عناصر", "10 عناصر", "11 عنصرًا", "99 عنصرًا", "100 عنصر", "103 عناصر", "111 عنصرًا"], n)
    # ---------- settings panel: dropdowns, theme and language keep the panel open
    click("#openS"); time.sleep(.6); pg.shot("settings_ar_dark.png")
    ok = pick("parallel", "4", "#pbody"); check("simultaneous downloads stays a number", ok and cfg("parallel") == 4, cfg("parallel"))
    ok = pick("theme", "light", "#pbody"); t1 = ev("document.documentElement.dataset.theme"); ok2 = pick("lang", "en", "#pbody"); time.sleep(.3)
    check("appearance + language from the menus, panel stays open", ok and ok2 and t1 == "light" and ev("document.documentElement.dir") == "ltr" and ev("document.querySelector('#panel').classList.contains('show')"))
    ev("document.querySelector('#panel').scrollTop=0"); time.sleep(.3); pg.shot("settings_en_light.png")
    bad = []
    pg.call("Emulation.setDeviceMetricsOverride", width=880, height=620, deviceScaleFactor=1, mobile=False); time.sleep(.4)
    for k in ev("[...document.querySelectorAll('#pbody .fld.c-dd')].map(e=>e.dataset.k)"):
        ev("document.querySelector(%s).scrollIntoView({block:'center'})" % json.dumps(F(k, "#pbody") + " .dd")); time.sleep(.2)
        click(F(k, "#pbody") + " .dd", scroll=False); f = fits()
        if not f or not f["ok"]: bad.append((k, f))
        key("Escape")
    check("settings menus not clipped at 880x620", not bad, bad)
    check("Esc on a menu keeps the panel open", ev("document.querySelector('#panel').classList.contains('show')"))
    click("#closeS"); time.sleep(.5)
    # ---------- main screens
    ev("{const u=document.querySelector('#url');u.value='';u.dispatchEvent(new Event('input'))}")
    for w, h, lang, theme in ((1280, 860, "ar", "dark"), (1280, 860, "ar", "light"), (1280, 860, "en", "light"), (880, 620, "ar", "dark"), (880, 620, "en", "light"), (1100, 760, "ar", "dark")):
        pg.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
        ev("{cfg.lang='%s';cfg.theme='%s';applyAll();document.querySelector('#scroll').scrollTop=0;document.querySelectorAll('.toast').forEach(t=>t.remove())}" % (lang, theme)); time.sleep(.6)
        pg.shot(f"main_{w}_{lang}_{theme}.png")
    check("no JS errors", not pg.js_errors(), pg.js_errors())
    # ---------- restart
    pg.call("Emulation.clearDeviceMetricsOverride")
    pick("quality", "480"); pick("tracks", "orig"); pick("tracks", "mute"); pick("subs", "1"); time.sleep(1)
    sj = jread(SET, {}); check("settings.json keeps the 2.2 keys and value types", (sj.get("kind"), sj.get("tracks"), sj.get("quality"), sj.get("subs"), sj.get("parallel")) == ("mute", "orig", "480", True, 4)
                               and set(old) - {"jobs"} <= set(sj), {k: sj.get(k) for k in ("kind", "tracks", "quality", "subs", "parallel")})
    s12.kill(); time.sleep(2)
    start(upd); ev("{cfg.lang='ar';applyAll()}"); time.sleep(.3)
    check("choices survive a restart", (label("quality"), label("tracks"), label("subs")) == ("480p", "بدون صوت", "العربية والإنجليزية"), (label("quality"), label("tracks"), label("subs")))
    kind("audio"); kind("video"); check("…and 'no audio' still survives the type switch", cfg("kind") == "mute")
    pick("tracks", "aren"); a = download() if not cfg("confirm") else None
    if a is None:
        u, n0 = download(dialog=True); wait_for(ev, "!!document.querySelector('#dlg .obar')", 20); time.sleep(.5); click("#dgo"); a = finish(u, n0)
    check("restarted app -> argv", has_fmt(a, quality="480", tracks="aren") and "--embed-subs" in a, val(a, "-f"))
    check("no JS errors after the restart", not pg.js_errors(), pg.js_errors())


if __name__ == "__main__":
    try:
        main()
        bad = [k for k, v in res.items() if not v]
        print("TOTAL %d/%d PASS" % (sum(res.values()), len(res)), "| failed:", bad)
    finally:
        s12.kill(); s12.reg_del_tree(s12.PROTO_KEY)
    sys.exit(0 if res and all(res.values()) else 1)
