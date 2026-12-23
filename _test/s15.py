"""Portable onedir smoke: clean copy of sahab_build/Sahab-Portable with fakes in bin, NO SAHAB_DATA_DIR
(settings must land beside Sahab.exe), boot time x3, one fake download. usage: s15.py [portable_dir]"""
import json, os, shutil, subprocess, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s12
SRC = sys.argv[1] if len(sys.argv) > 1 else s12.TMP + "/sahab_build/Sahab-Portable"
RUN = s12.TMP + "/sahab_v22/run_port"
res = {}
def check(n, ok, info=""):
    res[n] = bool(ok); print(("PASS " if ok else "FAIL ") + n, info)
s12.kill(); time.sleep(1)
shutil.rmtree(RUN, ignore_errors=True)
shutil.copytree(SRC, RUN, ignore=shutil.ignore_patterns("settings.json", "history.json", "ipc.port", "archive.txt"))
check("portable-layout", all(os.path.exists(RUN + "/" + p) for p in ("Sahab.exe", "_internal", "bin/yt-dlp.exe", "bin/ffmpeg.exe", "bin/avcodec-63.dll", "bin/deno.exe", "extension/manifest.json", "README.txt")))
check("portable-clean", not any(os.path.exists(RUN + "/" + f) for f in ("settings.json", "history.json", "ipc.port", "archive.txt")) and
      not any(os.path.exists(SRC + "/" + f) for f in ("settings.json", "history.json", "ipc.port")))
for n in ("yt-dlp", "ffmpeg", "ffprobe"):
    shutil.copy(s12.ROOT + f"/_test/fake/{n}.exe", RUN + f"/bin/{n}.exe")
json.dump({"tag_name": "v2.3.0"}, open(RUN + "/upd.json", "w"))
env = dict(os.environ, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS="--remote-debugging-port=9333", WEBVIEW2_USER_DATA_FOLDER=RUN + "/wv",
           YTDL_DRYRUN="1", FAKE_FAST="1", SAHAB_UPDATE_URL="file:///" + RUN + "/upd.json", SAHAB_PROTO_KEY=s12.PROTO_KEY)
boots = []
try:
    for i in range(3):
        t0 = time.time()
        p = subprocess.Popen([RUN + "/Sahab.exe"], env=env, cwd=RUN)
        pg = s12.CDP(); ev = pg.ev
        ok = s12.wait_for(ev, "typeof APPV!=='undefined'&&APPV==='2.3.0'&&document.querySelector('#ver').textContent.length>6", 40, 0.1)
        boots.append(round(time.time() - t0, 1))
        if i < 2:
            s12.kill(); time.sleep(1.5); continue
        ev("{if(SH)closeSheet();cfg.confirm=false;saveCfg();applyAll()}")
        out = RUN + "/out"
        ev("{cfg.folder=%s;saveCfg()}" % json.dumps(out.replace('/', '\\')))
        ev("{const u=document.querySelector('#url');u.value='https://www.facebook.com/watch?v=9';u.dispatchEvent(new Event('input'));document.querySelector('#go').click()}")
        ok = s12.wait_for(ev, "[...jobs.values()].some(j=>j.status==='done')", 40)
        check("portable-fake-download", ok and os.path.exists(out + "/Mango Kunafa Recipe.mp4"))
        time.sleep(1.5)
        beside = sorted(f for f in os.listdir(RUN) if f not in ("wv",))
        check("portable-settings-beside-exe", "settings.json" in beside and "history.json" in beside, beside)
        check("portable-no-js-errors", not pg.js_errors(), pg.js_errors())
    print("  boot times (s, window+UI ready incl. WebView2 start):", boots, "(1st = cold)")
    check("portable-boot", boots and min(boots) < 10, boots)
finally:
    s12.kill(); s12.reg_del_tree(s12.PROTO_KEY)
print(json.dumps(res)); print("TOTAL %d/%d PASS" % (sum(res.values()), len(res)))
sys.exit(0 if all(res.values()) else 1)
