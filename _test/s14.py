"""Silent install of Sahab-Setup-<ver>.exe into a temp dir, checks, smoke of the INSTALLED exe, silent uninstall.
Safety: refuses if a real install exists in %LOCALAPPDATA%\\Programs\\Sahab or an HKCU sahab key already exists
(the installer would overwrite it and the uninstall would delete it).  usage: s14.py <setup.exe>"""
import json, os, shutil, subprocess, sys, time, winreg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import s12
SETUP = sys.argv[1]
TMP = s12.TMP
DIR = TMP + "/sahab_v22/inst_test"
LA = os.environ["LOCALAPPDATA"]
res = {}
def check(n, ok, info=""):
    res[n] = bool(ok); print(("PASS " if ok else "FAIL ") + n, info)
def ps(cmd):
    return subprocess.run(["powershell.exe", "-NoProfile", "-Command", cmd], capture_output=True, text=True)
def key_exists(p):
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CURRENT_USER, p)); return True
    except OSError: return False
def uninstall_keys():
    r = ps("Get-ChildItem 'HKCU:\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall' | ForEach-Object { $_.PSChildName + '|' + $_.GetValue('DisplayName') + '|' + $_.GetValue('InstallLocation') }")
    return [l for l in r.stdout.splitlines() if "Sahab" in l]

real = os.path.join(LA, "Programs", "Sahab")
pre_key = key_exists(r"Software\Classes\sahab")
pre_unins = uninstall_keys()
print("pre: real install dir exists:", os.path.exists(real), "| HKCU sahab key:", pre_key, "| uninstall entries:", pre_unins)
if os.path.exists(real) or pre_key or pre_unins:
    sys.exit("refusing: a real Sahab install / sahab key exists - handle manually")
s12.kill(); time.sleep(1)
shutil.rmtree(DIR, ignore_errors=True)
win = DIR.replace("/", "\\")
desk = os.path.join(os.environ["USERPROFILE"], "Desktop", "Sahab.lnk")
desk_pre = os.path.exists(desk)
t0 = time.time()
r = ps(f"$p=Start-Process -FilePath '{SETUP}' -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/LANG=arabic','/TASKS=','/DIR=\"{win}\"' -PassThru -Wait; $p.ExitCode")
print("  install rc:", r.stdout.strip(), r.stderr.strip()[:300], "%.0fs" % (time.time() - t0))
check("install-rc0", r.stdout.strip().endswith("0"))
check("installed-exe", os.path.isfile(DIR + "/Sahab.exe") and os.path.isdir(DIR + "/_internal"))
check("installed-extension", os.path.isfile(DIR + "/extension/manifest.json") and not os.path.exists(DIR + "/extension/make_icons.py"),
      sorted(os.listdir(DIR + "/extension")) if os.path.isdir(DIR + "/extension") else "missing")
check("installed-bin", all(os.path.isfile(DIR + "/bin/" + n) for n in ("yt-dlp.exe", "ffmpeg.exe", "ffprobe.exe", "deno.exe", "avcodec-63.dll")),
      sorted(os.listdir(DIR + "/bin")) if os.path.isdir(DIR + "/bin") else "missing")
check("installed-ui-marker", "محاكاة المتصفح" in open(DIR + "/_internal/ui/index.html", encoding="utf-8").read())
cmd = s12.reg_get(r"Software\Classes\sahab\shell\open\command")
want = '"%s\\Sahab.exe" "%%1"' % win
check("registry-protocol", cmd == want and s12.reg_get(r"Software\Classes\sahab", "URL Protocol") == "", cmd)
check("uninstall-entry", any(win.lower() in l.lower() for l in uninstall_keys()), uninstall_keys())
# real ffmpeg in the installed bin starts (shared DLL build) - local, no network
fr = subprocess.run([DIR + "/bin/ffmpeg.exe", "-hide_banner", "-version"], capture_output=True, text=True)
check("installed-ffmpeg-runs", fr.returncode == 0 and "ffmpeg version" in fr.stdout, fr.stdout.splitlines()[0] if fr.stdout else fr.stderr[:200])
# smoke: copy the installed app without bin to a run dir with fakes (s12 prep), boot + one download, no first-run on upgrade
s12.APP = DIR
upd = s12.prep()
t0 = time.time()
p = subprocess.Popen([s12.RUN + "/Sahab.exe"], env=s12.env_for(upd), cwd=s12.RUN)
try:
    pg = s12.CDP(); ev = pg.ev
    ok = s12.wait_for(ev, "typeof APPV!=='undefined'&&APPV==='2.3.0'&&document.querySelector('#ver').textContent.length>6", 40)
    boot = time.time() - t0
    check("installed-boot", ok, "%.1fs" % boot)
    ev("{if(SH)closeSheet();cfg.confirm=false;cfg.folder=%s;saveCfg();applyAll()}" % json.dumps(s12.OUT.replace('/', '\\')))
    ev("{const u=document.querySelector('#url');u.value='https://www.tiktok.com/@a/video/5';u.dispatchEvent(new Event('input'));document.querySelector('#go').click()}")
    ok = s12.wait_for(ev, "[...jobs.values()].some(j=>j.status==='done')", 40)
    check("installed-fake-download", ok and os.path.exists(s12.OUT + "/Weekly Dance Challenge.mp4"), ev("[...jobs.values()].map(j=>j.status)"))
    check("installed-no-js-errors", not pg.js_errors(), pg.js_errors())
finally:
    s12.kill(); s12.reg_del_tree(s12.PROTO_KEY)
time.sleep(1)
# launching the INSTALLED exe once (it re-registers the same values -> 'same'); just run+kill to see it doesn't break the key
t0 = time.time()
r = ps(f"$p=Start-Process -FilePath '{win}\\unins000.exe' -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART' -PassThru -Wait; $p.ExitCode")
for _ in range(30):
    if not os.path.exists(DIR + "/Sahab.exe"): break
    time.sleep(1)
time.sleep(2)
print("  uninstall rc:", r.stdout.strip(), "%.0fs" % (time.time() - t0), "| left:", os.listdir(DIR) if os.path.exists(DIR) else "dir gone")
check("uninstall-key-gone", not key_exists(r"Software\Classes\sahab"))
check("uninstall-entry-gone", not uninstall_keys())
left = os.listdir(DIR) if os.path.exists(DIR) else []
check("uninstall-folder-gone", not left, left)
check("desktop-shortcut-untouched", os.path.exists(desk) == desk_pre)
shutil.rmtree(DIR, ignore_errors=True)
print(json.dumps(res)); print("TOTAL %d/%d PASS" % (sum(res.values()), len(res)))
sys.exit(0 if all(res.values()) else 1)
