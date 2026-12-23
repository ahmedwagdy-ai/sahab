"""Sahab 2.2 polish checks on the REAL onedir exe (fake yt-dlp, offline).

usage: s17_polish.py [app_dir]
- resizes the real window to 900 and to its minimum (app.py min_size) with SetWindowPos and checks the search field;
- emulates a narrower viewport (700 / 600 CSS px, CDP Emulation on the real WebView2) for the collapsed search icon:
  click / Ctrl+F expands it over the title, Esc collapses it, for downloads + history, AR dark + EN light;
- history chip counts follow the search text + status filter (and the downloads chips follow the search).
Screenshots -> %TEMP%/sahab_v22/real_shots/polish_*.png
"""
import ctypes, ctypes.wintypes as W, json, os, subprocess, sys, time
sys.argv = [sys.argv[0]] + sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s12  # noqa: E402  (reuses prep/env/CDP helpers; app dir from argv[1])
from s12 import check, wait_for, res  # noqa: E402

u32 = ctypes.windll.user32


def hwnd_of(pid):
    found = []
    @ctypes.WINFUNCTYPE(W.BOOL, W.HWND, W.LPARAM)
    def cb(h, _):
        p = W.DWORD(); u32.GetWindowThreadProcessId(h, ctypes.byref(p))
        if p.value == pid and u32.IsWindowVisible(h) and u32.GetWindowTextLengthW(h) > 0:
            found.append(h)
        return True
    u32.EnumWindows(cb, 0)
    return found[0] if found else None


def resize(h, w, hh):
    u32.ShowWindow(h, 9)  # restore
    u32.SetWindowPos(h, -1, 40, 40, w, hh, 0x0040)  # HWND_TOPMOST|SHOWWINDOW: an occluded WebView2 stops painting -> screenshots hang
    u32.SetForegroundWindow(h)
    time.sleep(1.0)


def main():
    upd = s12.prep()
    s12.reg_del_tree(s12.PROTO_KEY)
    os.makedirs(s12.DATA, exist_ok=True)
    json.dump({"first_run": False, "lang": "ar", "theme": "dark", "confirm": False, "upd_check": False,
               "folder": s12.OUT.replace("/", "\\")}, open(s12.DATA + "/settings.json", "w"))
    p = subprocess.Popen([s12.RUN + "/Sahab.exe"], env=s12.env_for(upd), cwd=s12.RUN)
    pg = s12.CDP(); ev = pg.ev
    check("boot", wait_for(ev, "typeof jobs!=='undefined'&&APPV.length>0", 40))
    time.sleep(1)
    ev("{cfg.lang='ar';cfg.theme='dark';cfg.confirm=false;cfg.first_run=false;saveCfg();if(SH)closeSheet();applyAll()}")
    urls = ["https://www.youtube.com/watch?v=a1", "https://www.youtube.com/watch?v=a2", "https://www.instagram.com/reel/C3/",
            "https://www.facebook.com/watch?v=f4", "https://www.tiktok.com/@a/video/5", "https://x.com/a/status/6",
            "https://www.youtube.com/watch?v=removed77"]
    for u in urls:
        ev("{const u=document.querySelector('#url');u.value=%s;u.dispatchEvent(new Event('input'));document.querySelector('#go').click()}" % json.dumps(u))
        time.sleep(.6)
    ok = wait_for(ev, "[...jobs.values()].filter(j=>j.status==='done'||j.status==='error').length>=%d" % len(urls), 90)
    check("jobs-finished", ok, ev("[...jobs.values()].map(j=>j.status).join()"))
    ev("{document.querySelector('#url').value='';document.querySelector('#scroll').scrollTop=0}")

    # ---- real window sizes
    h = hwnd_of(p.pid)
    st = ("(()=>{const s=document.querySelector('.search'),r=s.getBoundingClientRect(),h=document.querySelector('#h1');"
          "return {iw:innerWidth,w:Math.round(r.width),open:document.querySelector('.top').classList.contains('qopen'),"
          "focus:document.activeElement===document.querySelector('#q'),h1:h.offsetParent?Math.round(h.getBoundingClientRect().width):0,"
          "op:getComputedStyle(document.querySelector('#q')).opacity,has:s.classList.contains('has'),q:document.querySelector('#q').value}})()")
    dpi = u32.GetDpiForWindow(h) / 96 if h else 1
    for w in (900, 760, 400):
        resize(h, int(w * dpi), int(660 * dpi)); s = ev(st)
        check(f"real-window-{w} (clamped by min_size): search field usable (iw={s['iw']})", s["w"] > 150 and s["op"] == "1" and s["h1"] > 0, s)
    s12.pg = pg
    pg.shot("polish_real_minwidth_ar_dark.png")
    resize(h, int(1180 * dpi), int(760 * dpi))

    def emu(w, hh=640):
        pg.call("Emulation.setDeviceMetricsOverride", width=w, height=hh, deviceScaleFactor=1, mobile=False); time.sleep(.6)

    def key(k, code, mods=0):
        vk = 27 if k == "Escape" else ord(k.upper())
        pg.call("Input.dispatchKeyEvent", type="rawKeyDown", key=k, code=code, modifiers=mods, windowsVirtualKeyCode=vk)
        pg.call("Input.dispatchKeyEvent", type="keyUp", key=k, code=code, modifiers=mods, windowsVirtualKeyCode=vk)
        time.sleep(.35)

    for lang, theme in (("ar", "dark"), ("en", "light")):
        ev("{cfg.lang='%s';cfg.theme='%s';saveCfg();filter='all';applyAll();document.querySelector('#scroll').scrollTop=0}" % (lang, theme))
        for w in (700, 600):
            emu(w); ev("document.activeElement&&document.activeElement.blur()")
            s = ev(st)
            check(f"{lang}-{w}: collapsed icon", s["w"] <= 40 and not s["open"] and s["h1"] > 0, s)
            pg.shot(f"polish_{lang}_{theme}_{w}_collapsed.png")
            ev("document.querySelector('.search').click()"); time.sleep(.4)
            ev("{const q=document.querySelector('#q');q.value='Kunafa';q.dispatchEvent(new Event('input'))}"); time.sleep(.4)
            s = ev(st)
            check(f"{lang}-{w}: click expands over title", s["open"] and s["focus"] and s["w"] > 250 and s["h1"] == 0, s)
            pg.shot(f"polish_{lang}_{theme}_{w}_expanded.png")
            key("Escape", "Escape"); s = ev(st)
            check(f"{lang}-{w}: Esc clears + collapses", not s["open"] and s["q"] == "" and s["w"] <= 40, s)
            ev("document.activeElement&&document.activeElement.blur()")
            key("f", "KeyF", 2); s = ev(st)
            check(f"{lang}-{w}: Ctrl+F expands", s["open"] and s["focus"], s)
            key("Escape", "Escape"); check(f"{lang}-{w}: Esc collapses (empty)", not ev(st)["open"])
        # history at narrow width
        emu(600)
        ev("document.querySelector('.nav[data-f=history]').click()")
        wait_for(ev, "document.querySelectorAll('#hlist .hrow').length>0", 10); time.sleep(.4)
        ev("document.querySelector('.search').click()"); time.sleep(.3)
        ev("{const q=document.querySelector('#q');q.value='youtube';q.dispatchEvent(new Event('input'))}"); time.sleep(1.0)
        s = ev(st)
        check(f"{lang}-600: history search expanded", s["open"] and s["focus"] and s["w"] > 250, s)
        pg.shot(f"polish_{lang}_{theme}_600_history_expanded.png")
        key("Escape", "Escape"); time.sleep(.6)
        check(f"{lang}-600: history Esc collapses", not ev(st)["open"])
        pg.call("Emulation.clearDeviceMetricsOverride"); time.sleep(.5)

    # ---- history chip counts follow search + status (full window)
    chips = "Object.fromEntries([...document.querySelectorAll('#hchips .fchip')].map(b=>[b.dataset.k||'ALL',+b.querySelector('i').textContent]))"
    rows = "document.querySelectorAll('#hlist .hrow').length"
    for lang, theme in (("ar", "dark"), ("en", "light")):
        ev("{cfg.lang='%s';cfg.theme='%s';saveCfg();filter='history';H.q='';H.site='';H.status='';applyAll()}" % (lang, theme)); time.sleep(1)
        c0, r0 = ev(chips), ev(rows)
        check(f"{lang}: history chips initial ALL == rows", c0.get("ALL") == r0 and len(c0) >= 5, (c0, r0))
        ev("{const q=document.querySelector('#q');q.focus();q.value='youtube';q.dispatchEvent(new Event('input'))}"); time.sleep(1)
        c1, r1 = ev(chips), ev(rows)
        check(f"{lang}: search narrows chip counts", c1.get("ALL") == r1 and r1 < r0 and set(c1) == {"ALL", "yt"}, (c1, r1))
        ev("document.querySelector('#hseg button[data-s=done]').click()"); time.sleep(1)
        c2, r2 = ev(chips), ev(rows)
        check(f"{lang}: status filter narrows chip counts", c2.get("ALL") == r2 and r2 < r1, (c2, r2))
        ev("document.querySelector('#hseg button[data-s=\"\"]').click()"); time.sleep(.6)
        ev("{const q=document.querySelector('#q');q.value='o';q.dispatchEvent(new Event('input'))}"); time.sleep(1)
        ca = ev(chips)
        k = [x for x in ca if x != "ALL"][0]
        ev(f"document.querySelector('#hchips .fchip[data-k={k}]').click()"); time.sleep(1)
        cb, rb = ev(chips), ev(rows)
        check(f"{lang}: picked chip keeps other chips with q counts", cb == ca and rb == ca[k], (ca, cb, rb))
        ev("document.querySelector('#hchips .fchip[data-k=\"\"]').click()"); time.sleep(.6)
        ev("{const q=document.querySelector('#q');q.value='youtube';q.dispatchEvent(new Event('input'));q.blur()}"); time.sleep(1)
        pg.shot(f"polish_history_search_chips_{lang}_{theme}.png")
        ev("{const q=document.querySelector('#q');q.value='';q.dispatchEvent(new Event('input'))}"); time.sleep(.6)
    # downloads chips follow the search
    ev("{filter='all';applyAll()}"); time.sleep(.5)
    d0 = ev(chips.replace("#hchips", "#fchips"))
    ev("{const q=document.querySelector('#q');q.value='youtube';q.dispatchEvent(new Event('input'))}"); time.sleep(.5)
    d1 = ev(chips.replace("#hchips", "#fchips"))
    vis = ev("[...document.querySelectorAll('#jobs .job')].filter(e=>e.style.display!=='none').length")
    check("downloads chips follow search", d1.get("ALL") == vis and d1 != d0 and vis > 0, (d0, d1, vis))
    ev("{const q=document.querySelector('#q');q.value='';q.dispatchEvent(new Event('input'))}"); time.sleep(.4)

    # ---- save-path field at narrow width: a long folder must ellipsize inside its card (add card + settings panel)
    longp = s12.OUT.replace("/", "\\") + "\\a\\very\\long\\folder\\name\\for\\the\\narrow\\window\\check"
    fit = ("(()=>{const o=[];document.querySelectorAll('%s [data-folder]').forEach(b=>{if(!b.offsetParent)return;"
           "const c=b.closest('.fld').parentElement.getBoundingClientRect(),r=b.getBoundingClientRect();"
           "o.push([Math.round(c.left),Math.round(c.right),Math.round(r.left),Math.round(r.right),innerWidth])});return o})()")
    okf = lambda a: all(x[2] >= x[0] - 1 and x[3] <= x[1] + 1 and x[3] <= x[4] for x in a)
    for lang, theme in (("ar", "dark"), ("en", "light")):
        ev("{cfg.lang='%s';cfg.theme='%s';cfg.folder=%s;saveCfg();filter='all';applyAll()}" % (lang, theme, json.dumps(longp)))
        for w in (866, 700):
            emu(w, 700)
            ev("document.querySelector('#add [data-folder]')&&document.querySelector('#add [data-folder]').scrollIntoView({block:'center'})"); time.sleep(.3)
            a = ev(fit % "#add")
            check(f"{lang}-{w}: save path fits add card", bool(a) and okf(a), a)
            if w == 700:
                pg.shot(f"polish_savepath_add_{lang}_{theme}_{w}.png")
            ev("openSettings()"); time.sleep(.6)
            ev("document.querySelector('#panel [data-folder]')&&document.querySelector('#panel [data-folder]').scrollIntoView({block:'center'})"); time.sleep(.3)
            b = ev(fit % "#panel")
            check(f"{lang}-{w}: save path fits settings panel", okf(b), b)
            if w == 700:
                pg.shot(f"polish_savepath_settings_{lang}_{theme}_{w}.png")
            ev("{document.querySelector('#panel').classList.remove('show');hideScrim()}"); time.sleep(.4)
        pg.call("Emulation.clearDeviceMetricsOverride"); time.sleep(.4)
    errs = pg.js_errors()
    check("no-js-errors", not errs, errs)


if __name__ == "__main__":
    try:
        main()
        print("TOTAL %d/%d PASS" % (sum(res.values()), len(res)))
    finally:
        s12.kill()
        s12.reg_del_tree(s12.PROTO_KEY)
    sys.exit(0 if res and all(res.values()) else 1)
