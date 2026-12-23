"""Sahab 2.3 button sweep on the REAL onedir exe (fake yt-dlp, offline).

usage: s19_buttons.py [app_dir] [--shots DIR]
Every button of every screen and job state must have a size, must not be covered, and a REAL mouse click (CDP
Input.dispatchMouseEvent in its middle, never element.click()) must do its job. Reason: `element.click()` also works on
an invisible button, which is how the hidden pause button of 2.0 - 2.2 passed every earlier test.
Calls that would open a program, a folder or the browser are recorded instead of executed.
"""
import json, os, sys, time
argv0 = sys.argv[1:]
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s12, s18_options as s18  # noqa: E402  (app dir and --shots are parsed in s12)
from s12 import check, wait_for, res, jread  # noqa: E402
s12.PROTO_KEY = r"Software\Classes\sahab_e2e_s19"
click, mouse, key = s18.click, s18.mouse, s18.key
SEEN = set()

STUB = """(()=>{window._c=[];window._clip='';const no={open_path:true,history_open:true,open_url:true,open_extension_dir:true,shutdown_cancel:true};
 for(const k of ['add','pause','resume','cancel','retry','retry_with','remove','start_now','reschedule','open_path','get_log','clear_finished','history_open','history_remove',
  'history_clear','open_url','open_extension_dir','check_app_update','update_ytdlp','shutdown_cancel','probe']){const f=api[k];
  api[k]=async(...a)=>{window._c.push([k,...a]);if(k in no)return no[k];if(String(a[0]).startsWith('zz'))return k==='get_log'?'log text':true;return f(...a)}}
 api.clipboard=async()=>window._clip;return true})()"""

LIST = """(()=>{const out=[];for(const e of document.querySelectorAll(%s)){if(%s&&!e.closest(%s))continue;
 e.scrollIntoView({block:'nearest',inline:'nearest'});const b=e.getBoundingClientRect(),x=b.left+b.width/2,y=b.top+b.height/2,h=document.elementFromPoint(x,y),c=getComputedStyle(e);
 out.push({n:e.id||e.dataset.a||e.dataset.h||e.dataset.v||e.dataset.f||e.dataset.k||e.dataset.lg||e.className,w:Math.round(b.width),h:Math.round(b.height),
  ok:b.width>=16&&b.height>=16&&c.visibility==='visible'&&+c.opacity>.2&&!!h&&(e.contains(h)||h.contains(e))&&x>0&&y>0&&x<innerWidth&&y<innerHeight})}return out})()"""


def main():
    upd = s12.prep(); s12.reg_del_tree(s12.PROTO_KEY)
    json.dump({"folder": s18.OUT, "lang": "ar", "theme": "dark", "confirm": False, "parallel": 1, "first_run": False, "upd_check": False, "after": []},
              open(s18.SET, "w", encoding="utf-8"))
    env = s12.env_for
    s12.env_for = lambda u, fast=True: env(u, False)
    check("boot", s18.start(upd))
    pg, ev = s18.pg, s18.ev
    size = lambda w, h: (pg.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False), time.sleep(.4))
    size(1280, 860)
    check("recorders in place", ev(STUB) is True)

    def sweep(name, root, sel="button", least=1):
        """all buttons inside root: size, not covered, inside the window"""
        r = ev(LIST % (json.dumps(f"{root} {sel}"), "false", "''"))
        bad = [x for x in r if not x["ok"]] if isinstance(r, list) else r
        SEEN.update((name, x["n"]) for x in r)
        check(f"visible: {name} ({len(r)} buttons)", len(r) >= least and not bad, bad)

    def calls(): return [c for c in ev("window._c.splice(0)") or []]

    def does(name, sel, cond=None, api=None, scroll=True, t=6):
        """real click -> JS condition true and/or backend call made"""
        ev("window._c.length=0"); hit = click(sel, scroll); got = []
        end = time.time() + t
        while time.time() < end:
            got += calls()
            a = not api or any(c[0] == api for c in got)
            c = not cond or ev(cond) is True
            if a and c: break
            time.sleep(.1)
        check(f"click: {name}", hit and a and c, "" if hit and a and c else (hit, got, cond and ev(cond)))
        return got

    def add(url):
        ev("{const u=document.querySelector('#url');u.value=%s;u.dispatchEvent(new Event('input'))}" % json.dumps(url)); time.sleep(.1)
        return click("#go")

    J = lambda u: "[...jobs.values()].find(j=>j.url.includes('%s'))" % u  # noqa: E731
    B = lambda u, a: "#j-%s [data-a=%s]" % (ev(J(u) + ".id"), a)  # noqa: E731
    st = lambda u, s, t=40: bool(wait_for(ev, f"({J(u)}||{{}}).status==='{s}'", t, .1))  # noqa: E731

    # ---------- 1. real jobs, real clicks, real backend
    U = "https://www.youtube.com/watch?v="
    check("click: Download starts a job", add(U + "r1&id=r1&slow=1") and st("v=r1", "downloading"))
    wait_for(ev, J("v=r1") + ".pct>8", 20, .1)
    sweep("downloading", "#j-" + ev(J("v=r1") + ".id") + " .acts", least=3)
    ev("document.querySelectorAll('.toast').forEach(t=>t.remove())")
    pg.shot("running_pause_ar_dark.png")
    p0 = ev(J("v=r1") + ".pct")
    does("pause a running download", B("v=r1", "pause"), J("v=r1") + ".status==='paused'", "pause", t=15)
    time.sleep(1.5); p1 = ev(J("v=r1") + ".pct"); time.sleep(1.5)
    check("…it really stands still", st("v=r1", "paused", 1) and ev(J("v=r1") + ".pct") == p1, (p0, p1))
    pg.shot("paused_ar_dark.png")
    does("resume it", B("v=r1", "resume"), "['queued','fetching','downloading'].includes(" + J("v=r1") + ".status)", "resume", t=15)
    check("…it downloads again", st("v=r1", "downloading"))
    add(U + "q1&id=q1&slow=1")
    check("a second one waits (1 at a time)", st("v=q1", "queued", 10))
    does("cancel a waiting one", B("v=q1", "cancel"), J("v=q1") + ".status==='cancelled'", "cancel", t=15)
    does("open its log", B("v=r1", "log"), "document.querySelector('.job.logopen .logbox').textContent.length>5", "get_log")
    does("close its log", B("v=r1", "log"), "!document.querySelector('.job.logopen')")
    does("cancel a running one", B("v=r1", "cancel"), J("v=r1") + ".status==='cancelled'", "cancel", t=15)
    does("retry a cancelled one", B("v=r1", "retry"), "['queued','fetching','downloading'].includes(" + J("v=r1") + ".status)", "retry", t=15)
    does("cancel again", B("v=r1", "cancel"), J("v=r1") + ".status==='cancelled'", "cancel", t=15)
    does("remove it", B("v=r1", "remove"), "!" + J("v=r1"), "remove")
    ev("api.add([%s],cleanO(cfg),null,null,Math.floor(Date.now()/1000)+7200)" % json.dumps(U + "s1&id=s1"))
    check("scheduled job is there", st("v=s1", "scheduled", 10))
    does("change its time", B("v=s1", "resch"), "!!document.querySelector('.rsch')")
    sweep("change-time row", ".rsch", least=4)
    does("…tomorrow", ".rsch [data-a=rs_day][data-d='1']", "document.querySelector(\".rsch [data-d='1']\").classList.contains('on')")
    does("…back", ".rsch [data-a=rs_x]", "!document.querySelector('.rsch')")
    click(B("v=s1", "resch")); click(".rsch [data-a=rs_day][data-d='1']")
    does("…save", ".rsch [data-a=rs_go]", "!document.querySelector('.rsch')", "reschedule")
    does("start now", B("v=s1", "start_now"), J("v=s1") + ".status!=='scheduled'", "start_now")
    check("…it finishes", st("v=s1", "done", 60))
    does("play a finished file", B("v=s1", "open"), None, "open_path")
    does("show it in its folder", B("v=s1", "reveal"), None, "open_path")
    add("https://www.instagram.com/p/login7/"); check("login error", st("login7", "error"))
    jid = ev(J("login7") + ".id"); sweep("login card", f"#j-{jid}", least=6)
    does("error details", f"#j-{jid} .dtl", f"document.querySelector('#j-{jid} .raw').getClientRects().length>0")
    does("retry with Firefox", f"#j-{jid} [data-lg=firefox]", J("login7") + ".status==='done'", "retry_with", t=40)

    # ---------- 2. every state x language/theme/width, on copies (their calls are only recorded)
    WANT = {"fetching": ["cancel", "log"], "downloading": ["pause", "cancel", "log"], "merging": ["pause", "cancel", "log"], "processing": ["cancel", "log"],
            "paused": ["resume", "cancel", "log"], "queued": ["cancel", "log"], "scheduled": ["start_now", "resch", "cancel", "log"],
            "done": ["open", "reveal", "log", "remove"], "error": ["retry", "log", "remove"], "cancelled": ["retry", "log", "remove"]}
    CALL = {"open": "open_path", "reveal": "open_path", "log": "get_log"}
    base = J("v=s1")
    for w, h, lang, theme in ((1280, 860, "ar", "dark"), (1280, 860, "en", "light"), (880, 620, "ar", "light"), (740, 620, "en", "dark")):
        size(w, h); ev("{cfg.lang='%s';cfg.theme='%s';filter='all';applyAll()}" % (lang, theme)); time.sleep(.3)
        bad, n = [], 0
        for s, acts in WANT.items():
            for pl in (False, True):
                ev("upsert({...%s,id:'zz1',ts:9e9,status:'%s',pct:40,speed:2e6,eta:30,est:5e7,at:Date.now()/1000+7200,pl:%s,total:%d,idx:2,error:'%s',err_code:'%s',login:false})"
                   % (base, s, str(pl).lower(), 6 if pl else 0, "ERROR: x" if s == "error" else "", "geo" if s == "error" else ""))
                got = ev("[...document.querySelectorAll('#j-zz1 .acts [data-a]')].map(e=>e.dataset.a)")
                if got != acts: bad.append((s, "buttons", got))
                vis = ev(LIST % (json.dumps("#j-zz1 button"), "false", "''"))
                bad += [(s, x) for x in vis if not x["ok"]]; n += len(vis)
                for a in acts if not pl else []:
                    ev("window._c.length=0"); hit = click(f"#j-zz1 [data-a={a}]"); time.sleep(.05)
                    c = [x[0] for x in calls()]
                    if a == "resch": ok = ev("!!document.querySelector('#j-zz1 .rsch')"); ev("{RS.delete('zz1');upsert(jobs.get('zz1'))}")
                    else: ok = CALL.get(a, a) in c
                    if a == "log": ev("document.querySelector('#j-zz1').classList.remove('logopen')")
                    if not (hit and ok): bad.append((s, a, hit, c))
        ev("window.onRemove('zz1')")
        check(f"10 job states: every button visible and works {w} {lang} {theme} ({n} buttons)", not bad and n > 50, bad[:6])
    size(1280, 860); ev("{cfg.lang='ar';cfg.theme='dark';applyAll()}"); time.sleep(.3)

    # ---------- 3. shell
    sweep("side bar", ".side"); sweep("title bar", ".top"); sweep("add card", "#add", "button:not(#adv button)"); sweep("site chips", "#fchips", least=2)
    for f in ("active", "done", "failed", "history", "all"):
        does(f"page {f}", f".nav[data-f={f}]", f"filter==='{f}'")
    does("site chip", "#fchips .fchip[data-k=ig]", "Q.site==='ig'"); does("all sites", "#fchips .fchip[data-k='']", "Q.site===''")
    does("theme", "#thq", "document.documentElement.dataset.theme==='light'"); does("theme back", "#thq", "document.documentElement.dataset.theme==='dark'")
    does("language", "#lq", "lang==='en'"); does("language back", "#lq", "lang==='ar'")
    does("shortcuts", "#kq", "SH==='keys'"); sweep("shortcuts sheet", "#sheet"); does("close shortcuts", "#sheet [data-close]", "!SH")
    ev("window._clip='https://www.youtube.com/watch?v=clip1'")
    does("paste", "#paste", "document.querySelector('#url').value.endsWith('clip1')"); ev("{document.querySelector('#url').value='';autoGrow()}")
    does("advanced options", "#advT", "document.querySelector('#adv').classList.contains('show')"); sweep("advanced options", "#adv", least=5)
    does("advanced options close", "#advT", "!document.querySelector('#adv').classList.contains('show')")
    does("update yt-dlp (side bar)", "#updS", None, "update_ytdlp", t=15); wait_for(ev, "!updBusy", 20)
    ev("{seenClip='';checkClip()}"); wait_for(ev, "document.querySelector('#clip').classList.contains('show')", 5)
    sweep("copied-link bar", "#clip", least=2); does("dismiss the copied link", "#clip-x", "!document.querySelector('#clip').classList.contains('show')")
    ev("{seenClip='';window._clip='https://www.youtube.com/watch?v=clip2&id=clip2';checkClip()}"); wait_for(ev, "document.querySelector('#clip').classList.contains('show')", 5)
    does("download the copied link", "#clip-add", "!!" + J("clip2"), "add"); ev("window._clip=''")
    ev("window.onShutdown(60)"); time.sleep(.2); sweep("shutdown bar", "#sd")
    does("cancel shutdown", "#sdx", "!document.querySelector('#sd').classList.contains('show')", "shutdown_cancel")
    ev("window.onAppUpdate({newer:true,latest:'9.9.9',url:'https://github.com/x'})"); time.sleep(.2); sweep("update bar", "#updb", least=2)
    does("update: download", "#upDl", None, "open_url"); does("update: later", "#upLt", "!document.querySelector('#updb').classList.contains('show')")
    ev("ask('q','yes',()=>{window._yes=1})"); time.sleep(.3); sweep("question box", "#q2", least=2)
    does("question: back", "#q2n", "!document.querySelector('#q2').classList.contains('show')&&!window._yes")
    ev("ask('q','yes',()=>{window._yes=1})"); time.sleep(.3); does("question: yes", "#q2y", "window._yes===1")
    w0 = ev("document.querySelector('#warn').getClientRects().length"); ev("{const w=document.querySelector('#warn');w.textContent='x';w.classList.add('show')}")
    w1 = ev("(()=>{const w=document.querySelector('#warn'),c=getComputedStyle(w);return [c.display,c.padding,c.borderRadius,c.marginBottom]})()")
    ev("document.querySelector('#warn').classList.remove('show')")
    check("missing-tools bar: hidden, shown on demand with its old look", w0 == 0 and w1 == ["block", "12px 14px", "16px", "14px"], (w0, w1))

    # ---------- 4. settings
    does("settings", "#openS", "document.querySelector('#panel').classList.contains('show')"); time.sleep(.5)
    sweep("settings", "#panel", least=18)
    for k in ev("[...document.querySelectorAll('#pbody .fld.c-tog')].map(e=>e.dataset.k)"):
        v = ev(f"cfg['{k}']"); s = f"#pbody .fld[data-k={k}] .tog"
        does(f"switch {k}", s, f"cfg['{k}']==={str(not v).lower()}"); click(s)
    for v in ev("D.after.ch.map(x=>x[0])"):
        s = f"#pbody .fld[data-k=after] .chip[data-v={v}]"; does(f"action {v}", s, f"cfg.after.includes('{v}')"); click(s)
    does("check for updates", "#chkNow", None, "check_app_update", t=15); wait_for(ev, "!chkBusy", 15)
    does("update yt-dlp", "#upd", None, "update_ytdlp", t=15); wait_for(ev, "!updBusy", 20)
    m = ev("(()=>{const a=[...document.querySelectorAll('.toast')].map(e=>e.getBoundingClientRect()),p=document.querySelector('#panel').getBoundingClientRect();return [a.length,a.some(r=>r.right>p.left&&r.left<p.right)]})()")
    check("messages do not cover the settings", m and m[0] > 0 and m[1] is False, m)
    does("extension folder", "#extO", None, "open_extension_dir")
    does("close settings", "#closeS", "!document.querySelector('#panel').classList.contains('show')"); time.sleep(.5)

    # ---------- 5. confirm dialog
    ev("{cfg.confirm=true;saveCfg();applyAll()}"); time.sleep(.2)
    open_ = lambda u: (ev("openDlg(%s)" % json.dumps(u)), wait_for(ev, "!!document.querySelector('#dc')", 25), time.sleep(.5))  # noqa: E731
    open_(U + "d1&id=d1"); sweep("dialog, one video", "#dlg", least=8)
    does("schedule", "#schT", "SCH.on"); sweep("dialog, schedule", "#dsch", least=3)
    does("schedule: tomorrow", "#schD [data-d='1']", "SCH.day===1"); does("schedule: today", "#schD [data-d='0']", "SCH.day===0")
    does("schedule off", "#schT", "!SCH.on"); does("dialog X", "#dx", "!dlgOpen()")
    open_(U + "d1&id=d1"); does("dialog cancel", "#dc", "!dlgOpen()")
    open_(U + "d2&id=d2"); does("dialog start", "#dgo", "!dlgOpen()&&!!" + J("v=d2"), "add")
    open_("https://www.youtube.com/playlist?list=PLb"); sweep("dialog, playlist", "#dlg", least=12)
    does("select none", "#sn", "DL.sel.size===0"); does("select all", "#sa", "DL.sel.size===6"); does("one row", "#plist .pi", "DL.sel.size===5")
    does("invert", "#si", "DL.sel.size===1"); click("#dc")
    open_(U + "login9"); sweep("dialog, error", "#dlg", least=5)
    does("error dialog: retry", "#dr", None, "probe"); wait_for(ev, "!!document.querySelector('#dr')", 20); time.sleep(.3)
    does("error dialog: Firefox", "#dlg [data-lg=firefox]", "cfg.cookies==='firefox'", "probe"); time.sleep(1); wait_for(ev, "!!document.querySelector('#dc')", 20); time.sleep(.3)
    click("#dc"); ev("{cfg.cookies='none';cfg.confirm=false;saveCfg();applyAll()}")
    check("downloads finished", wait_for(ev, "[...jobs.values()].every(j=>!ACTIVE.includes(j.status))", 90))

    # ---------- 6. history
    click(".nav[data-f=history]"); wait_for(ev, "document.querySelectorAll('.hrow').length>1", 10); time.sleep(.3)
    os.makedirs(s18.OUT, exist_ok=True)
    sweep("history", "#hist", least=8)
    for s in ("done", "error", ""):
        does(f"history filter '{s}'", f"#hseg [data-s='{s}']", f"H.status==='{s}'")
    time.sleep(.4)
    does("history site chip", "#hchips .fchip[data-k=ig]", "H.site==='ig'"); does("history all sites", "#hchips .fchip[data-k='']", "H.site===''"); time.sleep(.4)
    does("history open", ".hrow:not(.miss) [data-h=open]", None, "history_open"); does("history folder", ".hrow:not(.miss) [data-h=reveal]", None, "history_open")
    n = ev("H.items.length"); does("history remove", ".hrow [data-h=del]", f"H.items.length==={n - 1}", "history_remove")
    does("history download again", ".hrow [data-h=again]", None, "add")
    wait_for(ev, "[...jobs.values()].every(j=>!ACTIVE.includes(j.status))", 60); time.sleep(.8)
    f = ev("H.items.filter(i=>i.exists).map(i=>i.path)[0]"); os.remove(f); ev("loadHist()"); time.sleep(.6)
    sweep("history, missing file", ".hrow.miss", least=4)
    does("clear history asks", "#hclear", "document.querySelector('#q2').classList.contains('show')"); time.sleep(.2)
    does("…yes", "#q2y", "H.total===0", "history_clear")

    # ---------- 7. empty page + welcome
    click(".nav[data-f=all]"); does("clear finished", "#clear", "jobs.size===0", "clear_finished"); time.sleep(.3)
    sweep("site tiles", "#tiles", least=8); does("site tile", "#tiles .tile", None, "open_url")
    ev("openSheet('welcome')"); time.sleep(.3); sweep("welcome", "#sheet", least=4)
    does("welcome: extension", "#sheet [data-ext]", None, "open_extension_dir"); does("welcome: start", "#wgo", "!SH")
    check("no JS errors", not pg.js_errors(), pg.js_errors())
    print("  distinct buttons checked:", len(SEEN))


if __name__ == "__main__":
    try:
        main()
        bad = [k for k, v in res.items() if not v]
        print("TOTAL %d/%d PASS" % (sum(res.values()), len(res)), "| failed:", bad)
    finally:
        s12.kill(); s12.reg_del_tree(s12.PROTO_KEY)
    sys.exit(0 if res and all(res.values()) else 1)
