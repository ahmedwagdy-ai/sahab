"""Sahab one-command build.

    python build.py all | ui | app | portable | setup   (several steps may be given)

ui       -> _test/gen_ui.py  (regenerates ui/index.html)
app      -> PyInstaller ONEDIR into %LOCALAPPDATA%\\Temp\\sahab_build\\app, copied to dist_od/Sahab
            (installer/setup.iss reads ..\\dist_od\\Sahab); verifies the bundled ui/index.html
portable -> %LOCALAPPDATA%\\Temp\\sahab_build\\Sahab-Portable (onedir app + bin + extension + README.txt)
            and Sahab-Portable-<ver>-win64.zip
setup    -> ISCC installer/setup.iss  /O%LOCALAPPDATA%\\Temp\\sahab_build

All PyInstaller paths are absolute (relative --add-data/--icon break when --specpath is elsewhere) and
old dist/work dirs are wiped + --clean is used, otherwise a rebuild can silently ship the previous UI.
Output stays under %LOCALAPPDATA%\\Temp: ISCC writing to the Desktop fails with EndUpdateResource (110).
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time
import zipfile

ROOT = os.path.dirname(os.path.abspath(__file__))
PY = os.path.join(ROOT, ".venv", "Scripts", "python.exe")
if not os.path.exists(PY):
    PY = sys.executable
TEMP = os.path.join(os.environ["LOCALAPPDATA"], "Temp") if os.environ.get("LOCALAPPDATA") \
    else os.environ.get("TEMP", ROOT)
OUT = os.path.join(TEMP, "sahab_build")
APP_DIST = os.path.join(OUT, "app")          # PyInstaller --distpath
APP_WORK = os.path.join(OUT, "work")         # --workpath + --specpath
DIST_OD = os.path.join(ROOT, "dist_od", "Sahab")
BIN = os.path.join(ROOT, "dist", "bin")
EXT = os.path.join(ROOT, "extension")
UI = os.path.join(ROOT, "ui", "index.html")
ISS = os.path.join(ROOT, "installer", "setup.iss")
ISCC = os.path.join(ROOT, "installer", "tools", "iscc", "ISCC.exe")

EXT_SKIP_FILES = {"make_icons.py"}           # dev-only, not shipped
EXT_SKIP_EXT = (".zip", ".pyc")
EXT_SKIP_DIRS = {"__pycache__"}
ZIP_SKIP = {"settings.json", "history.json", "archive.txt", "ipc.port"}

PORTABLE_README = """Sahab {ver} - Portable (64-bit Windows)
=========================================

Run Sahab.exe. Keep the whole folder together:
  Sahab.exe + _internal\\   the app (onedir build: starts fast)
  bin\\                     yt-dlp, ffmpeg/ffprobe (+ DLLs), deno
  extension\\               browser extension (Chrome/Edge: Developer mode -> Load unpacked -> this folder)
                           see extension\\README.md
Settings (settings.json, history.json, archive.txt) are saved beside Sahab.exe.
The first run registers the sahab:// link type for the current user, so the
browser extension can hand links to the app ("Open Sahab?" -> Always allow).
Needs Microsoft Edge WebView2 Runtime (built into Windows 11 and most Windows 10).
ffmpeg is a GPL build; each bundled tool keeps its own license.

سحاب {ver} - النسخة المحمولة (ويندوز 64 بت)
------------------------------------------
شغّل Sahab.exe، واحتفظ بمحتويات المجلد كاملة في مكان واحد:
  Sahab.exe و _internal\\   البرنامج نفسه (يبدأ بسرعة)
  bin\\                     أدوات yt-dlp و ffmpeg و ffprobe و deno
  extension\\               إضافة المتصفح: وضع المطوّر ثم «تحميل إضافة غير مضغوطة» (Load unpacked) واختر هذا المجلد
                           (التفاصيل في extension\\README.md)
تُحفظ الإعدادات وسجل التنزيلات بجوار Sahab.exe.
يسجّل التشغيل الأول نوع الروابط sahab:// للمستخدم الحالي، لتتمكن الإضافة من إرسال الروابط إلى البرنامج.
يحتاج البرنامج إلى Microsoft Edge WebView2 Runtime (موجود في ويندوز 11 ومعظم أجهزة ويندوز 10).
"""


def log(*a):
    print("[build]", *a, flush=True)


def human(n):
    for u in ("B", "KB", "MB", "GB"):
        if n < 1024 or u == "GB":
            return ("%.1f %s" % (n, u)) if u != "B" else "%d B" % n
        n /= 1024.0


def dir_size(p):
    t = 0
    for dp, _, fs in os.walk(p):
        for f in fs:
            try:
                t += os.path.getsize(os.path.join(dp, f))
            except OSError:
                pass
    return t


def rmtree(p):
    if not os.path.exists(p):
        return
    for i in range(5):
        try:
            shutil.rmtree(p)
            return
        except OSError as e:
            if i == 4:
                sys.exit("[build] cannot delete %s (%s) - is Sahab.exe still running?" % (p, e))
            time.sleep(1.5)


def run(cmd, **kw):
    log("$", " ".join('"%s"' % c if " " in c else c for c in cmd))
    r = subprocess.run(cmd, cwd=ROOT, **kw)
    if r.returncode:
        sys.exit("[build] FAILED (%d): %s" % (r.returncode, cmd[0]))


def version():
    with open(ISS, encoding="utf-8-sig") as f:
        m = re.search(r'#define\s+AppVer\s+"([^"]+)"', f.read())
    if not m:
        sys.exit("[build] AppVer not found in installer/setup.iss")
    return m.group(1)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------ steps
def step_ui():
    run([PY, os.path.join(ROOT, "_test", "gen_ui.py")])
    log("ui ->", UI, human(os.path.getsize(UI)))


def step_app():
    built = os.path.join(APP_DIST, "Sahab")
    rmtree(APP_DIST)
    rmtree(APP_WORK)
    os.makedirs(OUT, exist_ok=True)
    run([PY, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir", "--windowed",
         "--name", "Sahab",
         "--distpath", APP_DIST, "--workpath", APP_WORK, "--specpath", APP_WORK,
         "--icon", os.path.join(ROOT, "installer", "icon.ico"),
         "--add-data", UI + os.pathsep + "ui",
         "--hidden-import", "pystray._win32",
         "--collect-all", "webview",
         "--exclude-module", "tkinter",
         os.path.join(ROOT, "app.py")])
    # the bundled UI must be the CURRENT ui/index.html (byte-identical) and carry a marker string
    bundled = os.path.join(built, "_internal", "ui", "index.html")
    if not os.path.exists(bundled):
        sys.exit("[build] bundled UI missing: " + bundled)
    if sha(bundled) != sha(UI):
        sys.exit("[build] bundled ui/index.html differs from ui/index.html (stale build)")
    src = open(UI, encoding="utf-8").read()
    marker = os.environ.get("SAHAB_UI_MARKER")       # e.g. a new 2.2 string; must be in ui/index.html
    if marker and marker not in src:
        sys.exit("[build] SAHAB_UI_MARKER %r is not in ui/index.html - run `build.py ui`?" % marker)
    for pat in (r"<title>([^<]{3,60})</title>", r'id="([A-Za-z][\w-]{3,30})"'):
        if marker:
            break
        mm = re.findall(pat, src)
        if mm:
            marker = mm[-1]
    if marker and marker not in open(bundled, encoding="utf-8").read():
        sys.exit("[build] marker %r not found in bundled UI" % marker)
    log("bundled UI verified (sha256 match, marker %r)" % marker)
    # setup.iss reads ..\dist_od\Sahab
    rmtree(DIST_OD)
    shutil.copytree(built, DIST_OD)
    exe = os.path.join(DIST_OD, "Sahab.exe")
    log("app ->", built, human(dir_size(built)))
    log("app copied ->", DIST_OD, "(Sahab.exe %s)" % human(os.path.getsize(exe)))


def _copy_extension(dst):
    def ignore(d, names):
        return [n for n in names if n in EXT_SKIP_FILES or n in EXT_SKIP_DIRS or n.endswith(EXT_SKIP_EXT)]
    shutil.copytree(EXT, dst, ignore=ignore)


def step_portable():
    ver = version()
    src = DIST_OD if os.path.exists(os.path.join(DIST_OD, "Sahab.exe")) else os.path.join(APP_DIST, "Sahab")
    if not os.path.exists(os.path.join(src, "Sahab.exe")):
        sys.exit("[build] no onedir app found - run `build.py app` first")
    port = os.path.join(OUT, "Sahab-Portable")
    rmtree(port)
    shutil.copytree(src, port)
    shutil.copytree(BIN, os.path.join(port, "bin"),
                    ignore=lambda d, n: [x for x in n if x.endswith((".old", ".new", ".part"))])
    _copy_extension(os.path.join(port, "extension"))
    with open(os.path.join(port, "README.txt"), "w", encoding="utf-8-sig", newline="\r\n") as f:
        f.write(PORTABLE_README.format(ver=ver))
    zpath = os.path.join(OUT, "Sahab-Portable-%s-win64.zip" % ver)
    if os.path.exists(zpath):
        os.remove(zpath)
    n = 0
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for dp, dns, fs in os.walk(port):
            dns.sort()
            for fn in sorted(fs):
                if fn.lower() in ZIP_SKIP:
                    continue
                full = os.path.join(dp, fn)
                z.write(full, os.path.join("Sahab-Portable", os.path.relpath(full, port)))
                n += 1
    log("portable ->", port, human(dir_size(port)))
    log("zip      ->", zpath, human(os.path.getsize(zpath)), "(%d files)" % n)


def step_setup():
    ver = version()
    if not os.path.exists(ISCC):
        sys.exit("[build] ISCC not found: " + ISCC)
    if not os.path.exists(os.path.join(DIST_OD, "Sahab.exe")):
        sys.exit("[build] dist_od/Sahab missing - run `build.py app` first")
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, "Sahab-Setup-%s.exe" % ver)
    if os.path.exists(out):
        os.remove(out)
    t = time.time()
    run([ISCC, "/Q", "/O" + OUT, ISS])
    log("setup ->", out, human(os.path.getsize(out)), "(%.0f s)" % (time.time() - t))


STEPS = {"ui": step_ui, "app": step_app, "portable": step_portable, "setup": step_setup}
ORDER = ["ui", "app", "portable", "setup"]


def main(argv):
    if not argv or any(a not in STEPS and a != "all" for a in argv):
        print(__doc__)
        return 2
    todo = ORDER if "all" in argv else [s for s in ORDER if s in argv]
    log("Sahab", version(), "| steps:", ", ".join(todo), "| out:", OUT)
    for s in todo:
        t = time.time()
        log("== %s ==" % s)
        STEPS[s]()
        log("== %s done in %.0f s ==" % (s, time.time() - t))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
