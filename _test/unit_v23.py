"""Offline tests for the fixes that came out of the first real-network test of Sahab 2.2.0.

No network: jobs run through the fake yt-dlp (_test/fake), format chains through the real yt-dlp
(dist/bin, simulation of saved metadata only, dead proxy; skipped when it is not there).
Run:  .venv/Scripts/python.exe _test/unit_v23.py        SAHAB_APP_ROOT=<dir> tests another app.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import traceback
from concurrent.futures import ThreadPoolExecutor

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="sahab_u23_")
BIN = os.path.join(TMP, "bin")
os.makedirs(BIN)
for _n in ("yt-dlp", "ffmpeg", "ffprobe"):
    shutil.copy(os.path.join(ROOT, "_test", "fake", _n + ".exe"), os.path.join(BIN, _n + ".exe"))
FLOG = os.path.join(TMP, "fake_argv.log")
os.environ.update(YTDL_BIN=BIN, YTDL_DRYRUN="1", FAKE_FAST="1", FAKE_LOG=FLOG, FAKE_TITLE_LOCK="1",
                  SAHAB_PROTO_KEY=r"Software\Classes\sahab-test-v23", SAHAB_DATA_DIR=os.path.join(TMP, "d0"))
os.environ.pop("SAHAB_REGISTER", None)
sys.path.insert(0, os.environ.get("SAHAB_APP_ROOT") or ROOT)
import app  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"   -> {str(extra)[:700]}"))


def section(title):
    """Decorator: run a block now; an exception is one failure, not the end of the run."""
    def deco(fn):
        print(f"\n== {title}")
        try:
            fn()
        except Exception:
            check(f"{title}: no exception", False, traceback.format_exc()[-600:])
        os.environ["FAKE_FAST"] = "1"
        return fn
    return deco


def new_api(name, **cfg):
    d = os.path.join(TMP, name)
    os.makedirs(d, exist_ok=True)
    if cfg.pop("fresh", True):
        json.dump({"folder": os.path.join(d, "dl"), "first_run": False, "parallel": 4, "after": [], **cfg},
                  open(os.path.join(d, "settings.json"), "w", encoding="utf-8"))
    os.environ["SAHAB_DATA_DIR"] = d
    a = app.Api()
    a._js = lambda fn, payload: json.dumps(payload)
    a.dl = os.path.join(d, "dl")
    return a


def until(fn, t=60):
    end = time.time() + t
    while time.time() < end:
        if fn():
            return True
        time.sleep(0.03)
    return False


def wait(a, jid):
    until(lambda: a._jobs[jid]["status"] in app.FINAL and not a._rt[jid].get("started"))
    return a._jobs[jid]


def run(a, url, o=None, **kw):
    return wait(a, a.add([url], o or {}, **kw)[0])


def dialog(a, url, o=None, po=None, **kw):
    """The confirm-window path: probe with the options of that moment, then add with the final ones."""
    r = a.probe(url, po or {})
    return run(a, url, o, pid=r["pid"], **kw)


def calls(clear=True):
    try:
        r = [json.loads(x) for x in open(FLOG, encoding="utf-8")]
    except OSError:
        r = []
    if clear and os.path.exists(FLOG):
        os.remove(FLOG)
    return r


def online(cs):
    """Calls that would read the link from the site."""
    return [c for c in cs if "--load-info-json" not in c and "--version" not in c]


def ls(d):
    return sorted(os.path.relpath(os.path.join(p, f), d) for p, _, fs in os.walk(d) for f in fs)


def name(j):
    return os.path.basename(j["path"])


YT = "https://www.youtube.com/watch?v=abc"


# ------------------------------------------------------------------ 1. path + size
@section("1. final path and size when nothing is merged")
def _():
    a = new_api("p1")
    j = run(a, "https://www.facebook.com/reel/nomerge1")
    p = os.path.join(a.dl, "Fake Video.mp4")
    check("ready-made file (Facebook reel): path is the real file", j["path"] == p, j["path"])
    check("…and size is its real size", os.path.isfile(p) and j["size"] == os.path.getsize(p) > 0, j["size"])
    a = new_api("p2")
    j = run(a, YT, {"kind": "mute"})
    check("video without sound: path + size", os.path.isfile(j["path"]) and j["size"] == os.path.getsize(j["path"]), j)
    a = new_api("p3")
    j = run(a, YT, {"kind": "audio"})
    check("mp3: path + size of the mp3, not the m4a", name(j) == "Fake Video.mp3" and j["size"] == 777, (j["path"], j["size"]))
    a = new_api("p4")
    j = run(a, YT, {"subs": True})
    check("merged video with subtitles", name(j) == "Fake Video.mp4" and j["size"] == os.path.getsize(j["path"]), j["path"])
    check("history gets the same path and size", a._hist[-1]["path"] == j["path"] and a._hist[-1]["size"] == j["size"])
    a = new_api("p5", tpl="chan")
    j = run(a, YT + "&title=50%25+off+$5+a.b", {"tpl": "chan"})
    check("template + special characters in the title", os.path.isfile(j["path"]) and name(j).startswith("Fake Channel - 50%"),
          j["path"])


class FakeProc:
    def __init__(self, lines):
        self.stdout = [(x + "\r\n").encode("utf-8") for x in lines]

    def wait(self):
        return 0

    def poll(self):
        return 0


def replay(a, lines, o=None, path=""):
    """Feed real yt-dlp log lines to _dl_once()."""
    a._pump = lambda: None
    jid = a.add([YT], o or {})[0]
    j, rt = a._jobs[jid], a._rt[jid]
    rt["path"] = path
    a._popen = lambda *x, **k: FakeProc(lines)
    a._dl_once(j, rt)
    return j


@section("1b. log parsing (lines of the live test, without the after_move line)")
def _():
    a = new_api("log")
    d = os.path.join(TMP, "log", "dl")
    os.makedirs(d)
    f = os.path.join(d, "Me at the zoo.mp4")
    open(f, "wb").write(b"z" * 639)
    wrong = "Me at the zoo [jNQXAC9IVRw].mp4"
    j = replay(a, ["[info] jNQXAC9IVRw: Downloading 1 format(s): 133", f"[info] Writing video thumbnail 37 to: {d}\\Me at the zoo.webp",
                   f"[download] Destination: {f}", f'[Metadata] Adding metadata to "{f}"'], path=wrong)
    check("'Destination:' replaces a wrong first guess", j["path"] == f and j["size"] == 639, (j["path"], j["size"]))
    j = replay(a, ["[info] jNQXAC9IVRw: Downloading 1 format(s): 133", f"[download] {f} has already been downloaded"], path=wrong)
    check("'has already been downloaded' too", j["path"] == f and j["size"] == 639, (j["path"], j["size"]))
    j = replay(a, ["[info] x: Downloading 1 format(s): dash-83v+dash-12a", f"[download] Destination: {d}\\Me at the zoo.en.vtt",
                   f"[download] Destination: {d}\\Me at the zoo.fdash-83v.mp4", f'[Merger] Merging formats into "{f}"',
                   f"[download] Destination: {d}\\Me at the zoo.fdash-12a.m4a", f"[download] Destination: {d}\\Me at the zoo.ar.vtt"])
    check(".fNNN parts and subtitles never win", j["path"] == f, j["path"])
    j = replay(a, [f"[download] Destination: {d}\\other.mp4", "@@F|" + f, f'[EmbedThumbnail] mutagen: Adding thumbnail to "{f}"'])
    check("yt-dlp's after_move path is the authority", j["path"] == f, j["path"])


# ------------------------------------------------------------------ 2. format chains
FIX = {   # formats of the REAL links of the live test (no media links, no cookies)
 "yt": ("Youtube", 19, [
  {"format_id": "233", "ext": "mp4", "vcodec": "none", "quality": -1, "source_preference": 0, "protocol": "m3u8_native", "format_note": "Default, low"},
  {"format_id": "234", "ext": "mp4", "vcodec": "none", "quality": -1, "source_preference": 1, "protocol": "m3u8_native", "format_note": "Default, high"},
  {"format_id": "139-drc", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.5", "tbr": 49.127, "filesize": 117495, "filesize_approx": 117493, "quality": 1.5, "source_preference": -1, "format_note": "low, DRC"},
  {"format_id": "249-drc", "ext": "webm", "vcodec": "none", "acodec": "opus", "tbr": 50.012, "filesize": 118912, "filesize_approx": 118909, "quality": 1.5, "source_preference": -1, "format_note": "low, DRC"},
  {"format_id": "250-drc", "ext": "webm", "vcodec": "none", "acodec": "opus", "tbr": 63.755, "filesize": 151586, "filesize_approx": 151585, "quality": 1.5, "source_preference": -1, "format_note": "low, DRC"},
  {"format_id": "139", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.5", "tbr": 49.14, "filesize": 117526, "filesize_approx": 117524, "quality": 2.0, "source_preference": -1, "format_note": "low"},
  {"format_id": "249", "ext": "webm", "vcodec": "none", "acodec": "opus", "tbr": 47.356, "filesize": 112596, "filesize_approx": 112594, "quality": 2.0, "source_preference": -1, "format_note": "low"},
  {"format_id": "250", "ext": "webm", "vcodec": "none", "acodec": "opus", "tbr": 60.478, "filesize": 143795, "filesize_approx": 143794, "quality": 2.0, "source_preference": -1, "format_note": "low"},
  {"format_id": "140-drc", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "tbr": 129.757, "filesize": 309197, "filesize_approx": 309194, "quality": 2.5, "source_preference": -1, "format_note": "medium, DRC"},
  {"format_id": "251-drc", "ext": "webm", "vcodec": "none", "acodec": "opus", "tbr": 107.429, "filesize": 255427, "filesize_approx": 255425, "quality": 2.5, "source_preference": -1, "format_note": "medium, DRC"},
  {"format_id": "140", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "tbr": 129.796, "filesize": 309288, "filesize_approx": 309287, "quality": 3.0, "source_preference": -1, "format_note": "medium"},
  {"format_id": "251", "ext": "webm", "vcodec": "none", "acodec": "opus", "tbr": 106.064, "filesize": 252182, "filesize_approx": 252180, "quality": 3.0, "source_preference": -1, "format_note": "medium"},
  {"format_id": "269", "ext": "mp4", "vcodec": "avc1.4D400B", "acodec": "none", "width": 192, "height": 144, "tbr": 139.566, "quality": 0, "source_preference": -1, "protocol": "m3u8_native", "fps": 15.0},
  {"format_id": "160", "ext": "mp4", "vcodec": "avc1.4D400B", "acodec": "none", "width": 192, "height": 144, "tbr": 82.513, "filesize": 195278, "filesize_approx": 195277, "quality": 0.0, "source_preference": -1, "format_note": "144p", "fps": 15},
  {"format_id": "602", "ext": "mp4", "vcodec": "vp09.00.10.08", "acodec": "none", "width": 192, "height": 144, "tbr": 75.112, "quality": 0, "source_preference": -1, "protocol": "m3u8_native", "fps": 15.0},
  {"format_id": "603", "ext": "mp4", "vcodec": "vp09.00.11.08.01.05.01.06.00", "acodec": "none", "width": 192, "height": 144, "tbr": 137.995, "quality": 0, "source_preference": -1, "protocol": "m3u8_native", "fps": 15.0},
  {"format_id": "278", "ext": "webm", "vcodec": "vp9", "acodec": "none", "width": 192, "height": 144, "tbr": 78.293, "filesize": 185292, "filesize_approx": 185290, "quality": 0.0, "source_preference": -1, "format_note": "144p", "fps": 15},
  {"format_id": "229", "ext": "mp4", "vcodec": "avc1.4D400C", "acodec": "none", "width": 320, "height": 240, "tbr": 245.113, "quality": 5, "source_preference": -1, "protocol": "m3u8_native", "fps": 15.0},
  {"format_id": "230", "ext": "mp4", "vcodec": "avc1.4D400C", "acodec": "none", "width": 320, "height": 240, "tbr": 294.965, "quality": 5, "source_preference": -1, "protocol": "m3u8_native", "fps": 15.0},
  {"format_id": "134", "ext": "mp4", "vcodec": "avc1.4D400C", "acodec": "none", "width": 320, "height": 240, "tbr": 136.218, "filesize": 322379, "filesize_approx": 322376, "quality": 5.0, "source_preference": -1, "format_note": "240p", "fps": 15},
  {"format_id": "133", "ext": "mp4", "vcodec": "avc1.4D400C", "acodec": "none", "width": 320, "height": 240, "tbr": 182.995, "filesize": 433081, "filesize_approx": 433080, "quality": 5.0, "source_preference": -1, "format_note": "240p", "fps": 15},
  {"format_id": "18", "ext": "mp4", "vcodec": "avc1.42001E", "acodec": "mp4a.40.2", "width": 320, "height": 240, "tbr": 266.531, "filesize_approx": 635110, "quality": 5.0, "source_preference": -1, "format_note": "240p", "fps": 15},
  {"format_id": "604", "ext": "mp4", "vcodec": "vp09.00.20.08.01.05.01.06.00", "acodec": "none", "width": 320, "height": 240, "tbr": 198.586, "quality": 5, "source_preference": -1, "protocol": "m3u8_native", "fps": 15.0},
  {"format_id": "242", "ext": "webm", "vcodec": "vp9", "acodec": "none", "width": 320, "height": 240, "tbr": 123.838, "filesize": 293080, "filesize_approx": 293078, "quality": 5.0, "source_preference": -1, "format_note": "240p", "fps": 15},
  {"format_id": "395", "ext": "mp4", "vcodec": "av01.0.00M.08.0.110.05.01.06.0", "acodec": "none", "width": 320, "height": 240, "tbr": 94.556, "filesize": 223779, "filesize_approx": 223778, "quality": 5.0, "source_preference": -1, "format_note": "240p", "fps": 15}]),
 "fb2": ("Facebook", 44.181, [
  {"format_id": "1406037693452367a", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.29", "tbr": 49.237, "format_note": "DASH audio"},
  {"format_id": "sd", "ext": "mp4", "quality": -3},
  {"format_id": "hd", "ext": "mp4", "quality": -2},
  {"format_id": "1740195447241844v", "ext": "mp4", "vcodec": "vp09.00.21.08.01.02.02.02.00", "acodec": "none", "width": 360, "height": 360, "tbr": 348.76, "format_note": "DASH video"},
  {"format_id": "1740195463908509v", "ext": "mp4", "vcodec": "vp09.00.30.08.01.02.02.02.00", "acodec": "none", "width": 540, "height": 540, "tbr": 823.768, "format_note": "DASH video"},
  {"format_id": "1740195453908510v", "ext": "mp4", "vcodec": "vp09.00.30.08.01.02.02.02.00", "acodec": "none", "width": 720, "height": 720, "tbr": 1358.794, "format_note": "DASH video"},
  {"format_id": "1740195457241843v", "ext": "mp4", "vcodec": "vp09.00.40.08.01.02.02.02.00", "acodec": "none", "width": 1080, "height": 1080, "tbr": 1872.083, "format_note": "DASH video"}]),
 "fb3": ("Facebook", 9.579, [
  {"format_id": "sd", "ext": "mp4", "quality": -3},
  {"format_id": "hd", "ext": "mp4", "quality": -2},
  {"format_id": "1479597486947947v", "ext": "mp4", "vcodec": "av01.0.01M.08.0.110.01.01.01.0", "acodec": "none", "width": 360, "height": 636, "tbr": 83.213, "format_note": "DASH video"},
  {"format_id": "1479597473614615v", "ext": "mp4", "vcodec": "av01.0.04M.08.0.110.01.01.01.0", "acodec": "none", "width": 480, "height": 848, "tbr": 133.679, "format_note": "DASH video"},
  {"format_id": "1479597476947948v", "ext": "mp4", "vcodec": "av01.0.04M.08.0.110.01.01.01.0", "acodec": "none", "width": 480, "height": 848, "tbr": 194.132, "format_note": "DASH video"},
  {"format_id": "1479597480281281v", "ext": "mp4", "vcodec": "av01.0.04M.08.0.110.01.01.01.0", "acodec": "none", "width": 480, "height": 848, "tbr": 305.967, "format_note": "DASH video"},
  {"format_id": "1479597483614614v", "ext": "mp4", "vcodec": "av01.0.04M.08.0.110.01.01.01.0", "acodec": "none", "width": 480, "height": 848, "tbr": 500.856, "format_note": "DASH video"}]),
 "fb4": ("Facebook", 4524.001, [
  {"format_id": "1532020904200365a", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.5", "tbr": 49.193, "format_note": "DASH audio"},
  {"format_id": "sd", "ext": "mp4", "quality": -3},
  {"format_id": "hd", "ext": "mp4", "quality": -2},
  {"format_id": "1173498305404568v", "ext": "mp4", "vcodec": "vp09.00.21.08.01.01.01.01.00", "acodec": "none", "width": 640, "height": 360, "tbr": 1007.951, "format_note": "DASH video"},
  {"format_id": "1173498308737901v", "ext": "mp4", "vcodec": "vp09.00.30.08.01.01.01.01.00", "acodec": "none", "width": 960, "height": 540, "tbr": 2984.506, "format_note": "DASH video"},
  {"format_id": "1173498298737902v", "ext": "mp4", "vcodec": "vp09.00.31.08.01.01.01.01.00", "acodec": "none", "width": 1280, "height": 720, "tbr": 5728.868, "format_note": "DASH video"},
  {"format_id": "1173498312071234v", "ext": "mp4", "vcodec": "vp09.00.40.08.01.01.01.01.00", "acodec": "none", "width": 1920, "height": 1080, "tbr": 7868.488, "format_note": "DASH video"}]),
 "ig1": ("Instagram", None, [
  {"format_id": "dash-1254645688899587a", "ext": "m4a", "vcodec": "none", "acodec": "mp4a.40.2", "tbr": 131.525, "format_note": "DASH audio"},
  {"format_id": "1", "ext": "mp4"},
  {"format_id": "2", "ext": "mp4"},
  {"format_id": "3", "ext": "mp4"},
  {"format_id": "dash-1713210415886091v", "ext": "mp4", "vcodec": "avc1.4d401f", "acodec": "none", "width": 240, "height": 426, "tbr": 122.687, "format_note": "DASH video"},
  {"format_id": "dash-1561138118163125v", "ext": "mp4", "vcodec": "avc1.4d401f", "acodec": "none", "width": 240, "height": 426, "tbr": 232.283, "format_note": "DASH video"},
  {"format_id": "dash-8338913039537558v", "ext": "mp4", "vcodec": "avc1.4d401f", "acodec": "none", "width": 322, "height": 572, "tbr": 447.549, "format_note": "DASH video"},
  {"format_id": "dash-1226595825432467v", "ext": "mp4", "vcodec": "avc1.4d401f", "acodec": "none", "width": 504, "height": 896, "tbr": 953.808, "format_note": "DASH video"},
  {"format_id": "dash-331826349953647v", "ext": "mp4", "vcodec": "avc1.4d401f", "acodec": "none", "width": 720, "height": 1280, "tbr": 1795.641, "format_note": "DASH video"}]),
 "tt1": ("TikTok", 27, [
  {"format_id": "audio", "ext": "m4a", "vcodec": "none", "acodec": "aac"},
  {"format_id": "download", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "format_note": "watermarked"},
  {"format_id": "h264_540p_293346-0", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "width": 576, "height": 1024, "tbr": 293, "filesize": 1007170, "quality": 1},
  {"format_id": "h264_540p_293346-1", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "width": 576, "height": 1024, "tbr": 293, "filesize": 1007170, "quality": 1},
  {"format_id": "h264_540p_422061-0", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "width": 576, "height": 1024, "tbr": 422, "filesize": 1449097, "quality": 1},
  {"format_id": "h264_540p_422061-1", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "width": 576, "height": 1024, "tbr": 422, "filesize": 1449097, "quality": 1},
  {"format_id": "h264_540p_800567-0", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "width": 576, "height": 1024, "tbr": 800, "filesize": 2748647, "quality": 1},
  {"format_id": "h264_540p_800567-1", "ext": "mp4", "vcodec": "h264", "acodec": "aac", "width": 576, "height": 1024, "tbr": 800, "filesize": 2748647, "quality": 1}]),
 "igcar": ("Instagram", None, [
  {"format_id": "0", "ext": "mp4", "acodec": "none"},
  {"format_id": "1", "ext": "mp4", "acodec": "none"},
  {"format_id": "2", "ext": "mp4", "acodec": "none"},
  {"format_id": "dash-975165557122390v", "ext": "mp4", "vcodec": "avc1.4d401e", "acodec": "none", "width": 640, "height": 640, "tbr": 79.426, "format_note": "DASH video"}]),
}


def F(i, v, ac, w=None, h=None, size=None, ext="mp4", **k):
    d = {"format_id": i, "ext": ext, "width": w, "height": h, "filesize": size and int(size), **k}
    return {**d, **({"vcodec": v} if v else {}), **({"acodec": ac} if ac else {})}


def A(i, lang=None, size=9e6, ac="mp4a.40.2", ext="m4a"):
    return F(i, "none", ac, size=size, ext=ext, language=lang)


def V(i, w, h, size, vc="avc1.640028", ext="mp4"):
    return F(i, vc, "none", w, h, size, ext)


_YTV = [V("160", 256, 144, 3e6), V("134", 640, 360, 12e6), V("136", 1280, 720, 50e6), V("137", 1920, 1080, 120e6),
        V("243", 640, 360, 11e6, "vp9", "webm"), V("248", 1920, 1080, 90e6, "vp9", "webm"), V("313", 3840, 2160, 600e6, "vp9", "webm")]
_18 = F("18", "avc1.42001E", "mp4a.40.2", 640, 360, 30e6)
SYN = {
    "dubs": [A("140-0", "fr"), A("140-1", "ar"), A("140-2", "en-US"), A("251-1", "ar", 8e6, "opus", "webm"),
             {**_18, "language": "en"}] + _YTV,
    "ar_only": [A("140-2", "fr"), A("140-1", "ar"), {**_18, "language": "ar"}] + _YTV,
    "untagged": [A("251", None, 8e6, "opus", "webm"), A("140"), _18] + _YTV,
    "combined": [F("c360", "avc1", "mp4a", 640, 360, 20e6), F("c720", "avc1", "mp4a", 1280, 720, 60e6),
                 F("c1080", "avc1", "mp4a", 1920, 1080, 120e6)],
    "portrait": [A("a"), V("v480", 480, 848, 10e6), V("v720", 720, 1280, 30e6), V("v1080", 1080, 1920, 70e6)],
    "portrait_comb": [F("p360", "h264", "aac", 360, 640, 9e6), F("p1080", "h264", "aac", 1080, 1920, 60e6)],
    "over": [A("a"), V("v720", 1280, 720, 30e6), V("v1080", 1920, 1080, 70e6)],
    "over_comb": [F("c720", "avc1", "mp4a", 1280, 720, 60e6), F("c1080", "avc1", "mp4a", 1920, 1080, 120e6)],
    "h264_high": [A("a"), V("n360", 640, 360, 9e6, "vp9", "webm"), V("n720", 1280, 720, 30e6, "vp9", "webm"),
                  V("h1080", 1920, 1080, 70e6)],
    "silent": [V("s360", 640, 360, 9e6), V("s720", 1280, 720, 30e6)],
    "audio_only": [A("a1", None, 5e6), A("a2", None, 9e6)],
}


def info_of(n):
    ie, dur, fs = FIX[n] if n in FIX else ("Generic", 600, SYN[n])
    # YouTube brings its own sort order in the metadata (https before m3u8)
    yt = {"_format_sort_fields": ["quality", "res", "fps", "hdr:12", "source", "vcodec", "channels", "acodec", "lang", "proto"]}
    return {**(yt if ie == "Youtube" else {}), "_type": "video", "id": "x1", "title": "T", "extractor": ie.lower(), "extractor_key": ie, "duration": dur,
            "formats": [{"url": "http://127.0.0.1:9/" + f["format_id"], "protocol": "https", **f} for f in fs]}


MODES = [("video", "aren"), ("video", "ar"), ("video", "orig"), ("video", "all"), ("mute", "aren"), ("audio", "aren")]
REAL = os.path.join(ROOT, "dist", "bin", "yt-dlp.exe")


def opts(kind, tr, q):
    return {**app.OPT_DEFAULTS, "kind": kind, "tracks": tr, "quality": q}


def real_pick(n, q, modes):
    """{mode: format ids} chosen by the real yt-dlp; ',' = several selections in one run."""
    sort = app.formats(opts("video", "aren", q))[0]
    sel = ",".join(app.formats(opts(k, t, q))[1] for k, t in modes)
    r = subprocess.run([REAL, "--ignore-config", "--proxy", "http://127.0.0.1:9", "--no-warnings", "-s", "--print", "%(format_id)s",
                        "-S", sort, "-f", sel, "--audio-multistreams", "--merge-output-format", "mp4", "--load-info-json", "-"],
                       input=json.dumps(info_of(n)).encode(), capture_output=True)
    ids = r.stdout.decode("utf-8", "replace").split()
    return dict(zip(modes, ids)) if len(ids) == len(modes) else {"err": (ids, r.stderr.decode("utf-8", "replace"))}


@section("2. format chains against the real yt-dlp (saved metadata, no network)")
def _():
    if not os.path.isfile(REAL):
        print("SKIP dist/bin/yt-dlp.exe is missing")
        return
    jobs = [(n, q) for n in (*SYN, *FIX) for q in ("360", "720", "1080")]
    with ThreadPoolExecutor(8) as ex:
        res = dict(zip(jobs, ex.map(lambda x: real_pick(*x, [m for m in MODES if x[0] != "audio_only" or m[0] != "mute"]), jobs)))
    P = lambda n, q, k="video", t="aren": res[(n, q)].get((k, t))  # noqa: E731
    want = [
        ("YouTube dubs aren 1080", P("dubs", "1080"), "137+140-1+140-2"), ("YouTube dubs aren 360", P("dubs", "360"), "134+140-1+140-2"),
        ("YouTube dubs ar", P("dubs", "1080", t="ar"), "137+140-1"),
        ("YouTube dubs mp3 -> Arabic", P("dubs", "1080", "audio"), "140-1"),
        ("Arabic only, aren", P("ar_only", "720"), "136+140-1"),
        ("one untagged track, aren: no double audio", P("untagged", "360"), "134+140"),
        ("combined site respects 360", P("combined", "360"), "c360"), ("combined site respects 720", P("combined", "720"), "c720"),
        ("portrait 720 = smaller side", P("portrait", "720"), "v720+a"), ("portrait 1080", P("portrait", "1080"), "v1080+a"),
        ("portrait combined 720 -> 360 file", P("portrait_comb", "720"), "p360"),
        ("nothing under 360: smallest one above", P("over", "360"), "v720+a"),
        ("nothing under 360, combined", P("over_comb", "360"), "c720"),
        ("limit wins over the h264 wish", P("h264_high", "360"), "n360+a"), ("…without sound", P("h264_high", "720", "mute"), "n720"),
        ("site without any sound", P("silent", "360"), "s360"), ("audio site asked for video", P("audio_only", "360"), "a2"),
        ("REAL YouTube aren: 133+140, not 18+140", P("yt", "360"), "133+140"),
        ("REAL Facebook 360: 1.5 MB DASH, not 'hd'", P("fb2", "360"), "1740195447241844v+1406037693452367a"),
        ("REAL Facebook 720", P("fb2", "720"), "1740195453908510v+1406037693452367a"),
        ("REAL Facebook reel 360 -> sd", P("fb3", "360"), "sd"), ("REAL Facebook reel 1080 -> hd", P("fb3", "1080"), "hd"),
        ("REAL Instagram 360", P("ig1", "360"), "dash-8338913039537558v+dash-1254645688899587a"),
        ("REAL TikTok: the file already has sound", P("tt1", "720"), "h264_540p_800567-1"),
        ("REAL TikTok 360: smallest clean file, not the watermarked one", P("tt1", "360"), "h264_540p_800567-1"),
        ("REAL TikTok 360 without sound: same", P("tt1", "360", "mute"), "h264_540p_800567-1"),
        ("REAL Instagram carousel item", P("igcar", "720"), "dash-975165557122390v"),
    ]
    for t, got, exp in want:
        check(f"{t}: {exp[:40]}", got == exp, got)
    check("every site/quality/track choice finds something", not [k for k, v in res.items() if "err" in v],
          [(k, v) for k, v in res.items() if "err" in v][:3])
    twice, over, diff = [], [], []
    for (n, q), r in res.items():
        fm = {f["format_id"]: f for f in info_of(n)["formats"]}
        for (k, t), ids in r.items():
            if k == "err":
                continue
            fs = [fm[i] for i in ids.split("+")]
            snd = [f for f in fs if f.get("acodec") != "none"]
            if len(snd) > 1 and (len({f.get("language") for f in snd}) < len(snd) or any(f.get("vcodec") != "none" for f in snd)):
                twice.append((n, q, k, t, ids))
            s = max(app.side(f) for f in fs)
            if k != "audio" and s > int(q) and any(0 < app.side(f) <= int(q) for f in fm.values()
                                                   if (f.get("vcodec") == "none") is False):
                over.append((n, q, k, t, ids))
            est = {f["format_id"] for f in app.est_formats(info_of(n), opts(k, t, q))}
            if est != set(ids.split("+")):
                diff.append((n, q, k, t, ids, sorted(est)))
    check("no file ever gets the same sound twice", not twice, twice[:4])
    check("the quality limit holds whenever the site has something under it", not over, over[:4])
    # known: Facebook's sd/hd have no size, resolution or codec, and "orig" of a dubbed video is a tie in the test data
    diff = [d for d in diff if d[0] not in ("fb3", "igcar") and not (d[0] in ("dubs", "ar_only") and d[3] == "orig")]
    check("the size estimate looks at the formats yt-dlp really takes", not diff, (len(diff), diff[:5]))


# ------------------------------------------------------------------ 3. another version of the same video
@section("3. another quality/type is a new file beside the old one")
def _():
    a = new_api("ver")
    j1 = run(a, YT, {"quality": "1080"})
    check("first download keeps the plain name", name(j1) == "Fake Video.mp4", j1["path"])
    j2 = run(a, YT, {"quality": "720"})
    check("720p goes to '… (720p)'", j2["status"] == "done" and name(j2) == "Fake Video (720p).mp4", j2["path"])
    check("…both files are there, each with its own size", ls(a.dl) == ["Fake Video (720p).mp4", "Fake Video.mp4"]
          and (j1["size"], j2["size"]) == (3160, 2440), (ls(a.dl), j1["size"], j2["size"]))
    j3 = run(a, YT, {"kind": "mute"})
    check("without sound -> '(no audio)'", name(j3) == "Fake Video (no audio).mp4", j3["path"])
    j4 = run(a, YT, {"kind": "audio"})
    check("mp3 needs no suffix and the mp4 survives", name(j4) == "Fake Video.mp3" and os.path.isfile(j1["path"]), ls(a.dl))
    n = ls(a.dl)
    for q, want in (("1080", j1), ("720", j2), ("720", j2), ("1080", j1)):
        j = run(a, YT, {"quality": q})
        check(f"the same {q}p again: same file, no copy", j["status"] == "done" and j["path"] == want["path"]
              and j["size"] == want["size"] and ls(a.dl) == n, (j["path"], ls(a.dl)))
    j = run(a, YT, {"quality": "720", "clipFrom": "0:10", "clipTo": "0:20"})
    check("a clip of it -> '(clip)'", name(j) == "Fake Video (clip).mp4", j["path"])
    j = run(a, YT + "&id=zzz")
    check("another video with the same title -> ' (2)'", name(j) == "Fake Video (2).mp4", j["path"])
    os.remove(j1["path"])
    j = run(a, YT, {"quality": "1080"})
    check("deleted file: downloaded again under the plain name", j["path"] == j1["path"] and os.path.isfile(j1["path"]), j["path"])
    b = new_api("ver", fresh=False)
    j = run(b, YT, {"quality": "720"})
    check("still recognised after a restart", j["path"] == j2["path"], j["path"])
    b.clear_finished()
    j = run(b, YT, {"quality": "720"})
    check("…and with the cards cleared (history.json)", j["path"] == j2["path"], j["path"])
    a = new_api("ver2")
    os.makedirs(a.dl)
    open(os.path.join(a.dl, "Fake Video.mp4"), "wb").write(b"mine")
    js = [run(a, YT, {"quality": "720"}) for _ in range(3)]
    check("a file from outside Sahab is not claimed; repeats do not pile up",
          {name(j) for j in js} == {"Fake Video (720p).mp4"} and len(ls(a.dl)) == 2, ls(a.dl))
    a = new_api("ver3")
    fb = "https://www.facebook.com/reel/nomerge2"
    v = run(a, fb)
    m = run(a, fb, {"kind": "audio"})
    check("mp3 made from a ready-made mp4 does not eat the old mp4", os.path.isfile(v["path"]) and name(m) == "Fake Video (audio).mp3",
          (ls(a.dl), m["path"]))


@section("3b. pause/resume, parallel jobs, lists")
def _():
    a = new_api("pause")
    run(a, YT, {"quality": "1080"})
    os.environ["FAKE_FAST"] = ""
    jid = a.add([YT], {"quality": "720"})[0]
    until(lambda: a._jobs[jid]["pct"] > 5)
    a.pause(jid)
    until(lambda: a._jobs[jid]["status"] == "paused" and not a._rt[jid].get("started"))
    left = ls(a.dl)
    check("paused part carries the new name", any(f.startswith("Fake Video (720p).f") for f in left), left)
    os.environ["FAKE_FAST"] = "1"
    other = run(a, YT, {"quality": "480"})
    calls()
    a.resume(jid)
    j = wait(a, jid)
    c = calls()
    check("resume ends in the same name", j["status"] == "done" and name(j) == "Fake Video (720p).mp4", j["path"])
    check("resume uses the saved metadata (no new reading)", len(c) == 2 and not online(c), c)
    check("a job started in between got its own name", name(other) == "Fake Video (360p).mp4", other["path"])
    a = new_api("par")
    ids = [a.add([YT], {"quality": q})[0] for q in ("1080", "720")]
    js = [wait(a, i) for i in ids]
    check("two versions at the same time never share a file", len({j["path"] for j in js}) == 2 == len(ls(a.dl))
          and all(j["size"] == os.path.getsize(j["path"]) for j in js), ls(a.dl))
    a = new_api("list")
    pl = "https://www.youtube.com/playlist?list=PLfake"
    j1 = run(a, pl, {"arch": False})
    check("playlist: plain names", ls(a.dl) == [os.path.join("Fake Series", f"0{i} - Episode.mp4") for i in range(1, 7)], ls(a.dl))
    check("playlist: size = all files", j1["size"] == 1024 * 21, j1["size"])
    j2 = run(a, pl, {"arch": False, "quality": "720"})
    check("playlist at 720p: new files beside the old ones", len(ls(a.dl)) == 12 and
          os.path.join("Fake Series", "03 - Episode (720p).mp4") in ls(a.dl) and j2["status"] == "done", ls(a.dl))
    run(a, pl, {"arch": False, "quality": "720"})
    run(a, pl, {"arch": False})
    check("playlist again, same choices: no copies", len(ls(a.dl)) == 12, ls(a.dl))
    a = new_api("list2")
    calls()
    run(a, pl, {"arch": False, "range": "1-3"})
    c = calls()[-1]
    check("items 1-3 of a list: only those are asked for", c[c.index("--playlist-items") + 1] == "1:3" if "--playlist-items" in c
          else False, ls(a.dl))
    run(a, pl, {"arch": False, "range": "4-6", "quality": "720"})
    check("other items of the list at 720p: nothing in the way, no suffix", not [f for f in ls(a.dl) if "(" in f], ls(a.dl))


# ------------------------------------------------------------------ 4. one reading of the link
@section("4. the dialog's metadata is reused")
def _():
    a = new_api("info")
    calls()
    j = dialog(a, YT, {"quality": "720", "tracks": "ar", "subs": True}, po={})
    c = calls()
    check("dialog + job read the link ONCE", j["status"] == "done" and len(online(c)) == 1 and len(c) == 3, [x[-2:] for x in c])
    dl = c[-1]
    check("the final options decide (720, not the dialog's 1080)", j["size"] == 2440 and "res:720" in dl[dl.index("-S") + 1], j["size"])
    check("embedding, chapters and subtitles still asked for",
          all(x in dl for x in ("--embed-thumbnail", "--embed-chapters", "--embed-subs", "--write-subs")), dl)
    calls()
    j = run(a, YT + "&id=q")
    check("no dialog: read once, download from the saved data", len(online(calls())) == 1 and j["status"] == "done")
    r = a.probe(YT, {})
    for i in range(7):
        a.probe(f"{YT}&id=e{i}", {})
    check("(the first probe was evicted)", r["pid"] not in a._probes)
    r = a.probe(YT + "&id=keep", {})
    a._pump, pump = (lambda: None), a._pump
    jid = a.add([YT + "&id=keep"], {}, pid=r["pid"])[0]
    for i in range(7):
        a.probe(f"{YT}&id=f{i}", {})
    calls()
    a._pump = pump
    a._pump()
    check("a queued job keeps its data after eviction", wait(a, jid)["status"] == "done" and not online(calls()))
    u = "https://www.youtube.com/watch?v=deadlink"
    calls()
    j = dialog(a, u)
    c = calls()
    check("dead media links: ONE return to the link, then done", j["status"] == "done" and [x[-1] for x in c][-2:] == ["-", u]
          and len(online(c)) == 2, [x[-1] for x in c])
    j = dialog(a, "https://www.youtube.com/watch?v=oldjson")
    check("saved data refused while choosing: link read again", j["status"] == "done" and len(online(calls())) == 2, j["error"])

    def reads(url, o=None, po=None, tweak=None, **kw):
        r = a.probe(url, po or {})
        if tweak:
            tweak(a._probe_meta[r["pid"]], a._probes[r["pid"]])
        calls()
        jj = run(a, url, o, pid=r["pid"], **kw)
        return len(online(calls())) if jj["status"] == "done" else jj["error"]
    check("data older than 30 minutes is not used", reads(YT + "&id=t1", tweak=lambda m, i: m.update(ts=time.time() - 1801)) == 1)
    check("other cookies than in the dialog: read again", reads(YT + "&id=t2", {"cookies": "firefox"}) == 1)
    check("live streams are read again", reads(YT + "&id=t3", tweak=lambda m, i: i.update(is_live=True)) >= 1)
    tk = "https://www.tiktok.com/@a/video/1"
    check("subtitles chosen after the dialog on a site that lists them on request: read again", reads(tk, {"subs": True}) == 1)
    check("…not when the dialog already asked for them", reads(tk + "?b", {"subs": True}, {"subs": True}) == 0)
    r = a.probe(YT, {})
    jid = a.add([YT], {}, pid=r["pid"], at=time.time() + 3600)[0]
    check("scheduled job does not keep links", "info" not in a._rt[jid])
    r = a.probe(YT, {})
    jid = a.add([YT + "&id=other"], {}, pid=r["pid"])[0]
    check("data of another link is not used", wait(a, jid)["stem"] and "info" not in a._rt[jid]
          and a._jobs[jid]["sig"][0].endswith(":other"), a._jobs[jid]["sig"])
    calls()
    j = dialog(a, "https://www.facebook.com/watch?v=imp9")
    c = calls()
    check("--impersonate: kept for the saved-data download", j["status"] == "done" and j["imp"] and "--impersonate" in c[-1]
          and "--load-info-json" in c[-1], c[-1])
    r = a.probe("https://www.youtube.com/playlist?list=PLfake", {})
    calls()
    j = run(a, "https://www.youtube.com/playlist?list=PLfake", {}, pid=r["pid"], sel=[1, 2])
    c = calls()
    check("playlist: link itself + archive file, as before", j["status"] == "done" and len(c) == 1 and c[0][-1].endswith("PLfake")
          and "--download-archive" in c[0], c)


@section("4b. nothing private on disk")
def _():
    a = new_api("priv")
    r = a.probe(YT, {})
    a._probes[r["pid"]].update(cookies="SECRETCOOKIE", http_headers={"Cookie": "SECRETCOOKIE"})
    a._probes[r["pid"]]["formats"][0]["cookies"] = "SECRETCOOKIE"
    before = set(os.listdir(tempfile.gettempdir()))
    j = run(a, YT, {}, pid=r["pid"])
    hit = [f for f in ls(os.path.join(TMP, "priv")) if b"SECRETCOOKIE" in open(os.path.join(TMP, "priv", f), "rb").read()]
    check("cookies/headers are not in settings, history or the folder", j["status"] == "done" and not hit, hit)
    check("nor in the command line", "SECRETCOOKIE" not in json.dumps(calls()))
    new = [f for f in set(os.listdir(tempfile.gettempdir())) - before if f.endswith((".json", ".info"))]
    check("no temporary info file is left (it goes through stdin)", not new, new)
    check("the finished job drops it from memory", "info" not in a._rt[j["id"]])


# ------------------------------------------------------------------ 5. errors
HELP = (". Check if this post is accessible in your browser without being logged-in. If it is not, then use --cookies-from-browser or "
        "--cookies for the authentication. See  https://github.com/yt-dlp/yt-dlp/wiki/FAQ#how-do-i-pass-cookies-to-yt-dlp  for how to "
        "manually pass cookies. Otherwise, if the post is accessible in browser without being logged-in, please report this issue on  "
        "https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template.")


@section("5. error codes (texts of the live test)")
def _():
    for code, login, t in (
            ("removed", False, "aaaaaaaaaaa: This video is unavailable"), ("removed", False, "This video is not available"),
            ("removed", False, "Video unavailable. This content isn't available."),
            ("rate", False, "This content isn't available, try again later. The current session has been rate-limited by YouTube"),
            ("geo", False, "7000000000000000001: Your IP address is blocked from accessing this post"),
            ("unsupported", False, "3676516585958356: No video found" + HELP),
            ("unsupported", False, "AAAAAAAAAAA: Instagram sent an empty media response" + HELP),
            ("login", True, "You need to log in to access this content. Use --cookies-from-browser or --cookies for the authentication"),
            ("login", True, "Instagram API is not granting access. Use --cookies-from-browser or --cookies for the authentication"),
            ("login", True, "Sign in to confirm you’re not a bot. Use --cookies-from-browser or --cookies for the authentication"),
            ("login", True, "This video is only available for registered users. Use --cookies-from-browser"),
            ("private", True, "Video unavailable. This video is private"), ("geo", False, "The uploader has not made this video available in your country"),
            ("age", True, "Sign in to confirm your age. This video may be inappropriate for some users"),
            ("unsupported", False, "Requested format is not available")):
        got = app.err_code(t, {"cookies": "none"}), app.needs_login(t, {"cookies": "none"})
        ok = got[0] == code and (got[1] == login or code == "rate")
        check(f"{code:11} {'login ' if login else '      '}{t[:60]}", ok, got)
    src = open(os.path.join(ROOT, "ui", "index.html"), encoding="utf-8").read()
    known = set(re.search(r"const EC=\[(.*?)\]", src).group(1).replace("'", "").split(","))
    check("no error code without a text in the UI", {c for c, _ in app.ERR_PAT} <= known, known)


# ------------------------------------------------------------------ 6. estimates
@section("6. size estimates")
def _():
    MB = 1048576

    def est(n, q="1080", kind="video", tr="aren", **k):
        return app.est_single({**info_of(n), **k}, opts(kind, tr, q))
    check("TikTok (file with sound): its real size, not 12 MB", est("tt1") == 2748647, est("tt1"))
    check("combined site 720", est("combined", "720") == 60e6, est("combined", "720"))
    check("portrait 720 uses the 720x1280 file", est("portrait", "720") == 39e6, est("portrait", "720"))
    check("portrait 1080", est("portrait") == 79e6, est("portrait"))
    check("dubs: video + both tracks", est("dubs") == 138e6, est("dubs"))
    check("Facebook 360", 2.0 * MB < est("fb2", "360") < 2.2 * MB, est("fb2", "360"))
    check("Facebook reel (sizes unknown) -> 0", est("fb3") == 0, est("fb3"))
    check("Instagram (no duration, no sizes) -> 0", est("ig1") == 0, est("ig1"))
    check("no formats at all -> 0, not a guess", app.est_single({"duration": 600}, opts("video", "aren", "1080")) == 0)
    check("mp3 still estimated from the duration", 15 * MB < est("dubs", kind="audio") < 16 * MB)
    o = {**opts("video", "aren", "1080"), "clipFrom": "0", "clipTo": "60"}
    check("clip = its share of the file", abs(app.est_single(info_of("dubs"), o) - 13.8e6) < 1, app.est_single(info_of("dubs"), o))


# ------------------------------------------------------------------ 7. carousel
@section("7. carousel size")
def _():
    a = new_api("car")
    u = "https://www.instagram.com/p/carousel1/"
    j = dialog(a, u, sel=[1, 3])
    real = sum(os.path.getsize(os.path.join(a.dl, f)) for f in ls(a.dl))
    check("size = total of the downloaded files", j["status"] == "done" and j["is_dir"] and j["size"] == real > 0, (j["size"], real))
    check("history shows it too", a._hist[-1]["size"] == real)


# ------------------------------------------------------------------ 8. long names
LONG_PL = "Complete course of structural engineering for beginners, from zero to professional level, all lessons in one list"
FAM = "👨\u200d👩\u200d👧"
LONGS = ["x" * 130, "A very long English title " * 12, "شرح كامل لتصميم المنشآت الخرسانية " * 8, "😀" * 150, "a" + "😀" * 150, FAM * 40, "كلمة 🤩 " * 40,
         "a" * 78 + ". b" * 60]
ORDINARY = ["My clip", "Me at the zoo", "What? A: b/c \"q\" | d", "100% real $HOME {x}", "Dr. No. 5. ", "..hidden", "-dash", "نشرة أخبار اليوم",
            "Tag 1 Friend reverse 🤩😱 @skyandtami ...", "One dot.", "Two dots..", "Odd one.", "🤩.", "...", "a.b.c", "Fnatic vs. EG - Group A - Opening Match - ESL One"]


def real_names(args, titles, lst=None, chan="Chan"):
    """File names the real yt-dlp builds from these arguments, one per title (offline, simulation only)."""
    es = [{"_type": "video", "id": f"v{i}", "title": t, "channel": chan, "upload_date": "20261120", "ext": "mp4", "url": "http://127.0.0.1:9/x.mp4",
           "extractor": "generic", "extractor_key": "Generic"} for i, t in enumerate(titles, 1)]
    d = {"_type": "playlist", "id": "PL1", "title": lst or "L", "extractor": "generic", "extractor_key": "Generic",
         "webpage_url": "http://127.0.0.1:9/p", "entries": es}
    r = subprocess.run([REAL, "--ignore-config", "--proxy", "http://127.0.0.1:9", "--no-warnings", "--encoding", "utf-8", *args, "--yes-playlist",
                        "--no-clean-info-json", "-s", "--print", "filename", "--load-info-json", "-"], input=json.dumps(d).encode(), capture_output=True)
    out = r.stdout.decode("utf-8", "replace").replace("\r", "").strip("\n").split("\n")
    return out if len(out) == len(titles) else [r.stderr.decode("utf-8", "replace")[-300:]] * len(titles)


@section("8. long folders, list names and titles (names built by the real yt-dlp)")
def _():
    if not os.path.isfile(REAL):
        print("SKIP dist/bin/yt-dlp.exe is missing")
        return
    F = r"D:\Dpwnloaded\Sahab"
    F122 = ("D:\\Work\\" + "\\".join(f"folder name {i:02d}" for i in range(9)))[:121] + "e"
    old = {"title": "%(title,id)s", "chan": "%(channel,uploader|unknown)s - %(title,id)s", "date": "%(upload_date|0000)s - %(title,id)s"}
    jobs = {}
    for k, tpl in old.items():
        jobs["new", k] = (app.out_args({"tpl": k}, F), ORDINARY)
        jobs["old", k] = (["-o", F + "\\" + tpl + ".%(ext)s", "--trim-filenames", "120"], ORDINARY)
        jobs["newpl", k] = (app.out_args({"tpl": k}, F, True), ORDINARY, "My list: part 1?")
        jobs["oldpl", k] = (["-o", F + "\\%(playlist_title,playlist_id|playlist)s\\%(playlist_index)02d - " + tpl + ".%(ext)s", "--trim-filenames", "120"],
                            ORDINARY, "My list: part 1?")
        for f in (F, F122, F122 + "\\" + "b" * 23):
            for pl in (LONG_PL, "قائمة تشغيل طويلة جدًا 🤩 " * 9, None):
                jobs["long", k, f, pl] = (app.out_args({"tpl": k}, f, bool(pl), " (no audio 12)" if pl else ""), LONGS, pl, "قناة طويلة الاسم " * 8)
    pc = r"D:\50% off\%(title)s %d"
    jobs["pc"] = (app.out_args({}, pc), ["100% real"])
    jobs["pcpl"] = (app.out_args({}, pc, True), ["100% real"], "9% list")
    lits = [F + "\\" + x for x in ("100% real %(title)s (720p)", "a %% b", "x" * 119, "كلمة 🤩 (2)")]
    for i, s in enumerate(lits):
        jobs["lit", i] = (["-o", app.lit_out(s)], ["other"])
    with ThreadPoolExecutor(6) as ex:
        res = dict(zip(jobs, ex.map(lambda a: real_names(*a), jobs.values())))
    for k in old:
        check(f"ordinary titles keep the 2.2 names ({k})", res["new", k] == res["old", k] and all(x.startswith(F + "\\") for x in res["new", k]),
              [x for x in zip(res["new", k], res["old", k]) if x[0] != x[1]])
        check(f"…and in lists ({k})", res["newpl", k] == res["oldpl", k], [x for x in zip(res["newpl", k], res["oldpl", k]) if x[0] != x[1]])
    c = "A company page with a really long name that nobody ever shortened, Cairo"
    r = real_names(app.out_args({"tpl": "chan"}, F), ["Short"], chan=c)
    check("a long channel name stays whole when the name fits", len(c) > 60 and r == [F + "\\" + c + " - Short.mp4"], r)
    r = real_names(app.out_args({}, F), ["."])
    check("a title that is only a dot still gives a name (2.2: just '.mp4')", r == [F + "\\..mp4"], r)
    edge = ["t" * 91, "t" * 90 + ".", "t" * 91 + "."]        # the longest names 2.2 did not cut in this folder
    r = [real_names(x, edge, "L") for x in (app.out_args({}, F, True), ["-o", F + "\\%(playlist_title,playlist_id|playlist)s\\%(playlist_index)02d - "
                                                                        + old["title"] + ".%(ext)s", "--trim-filenames", "120"])]
    check("the longest titles 2.2 left alone are left alone now", r[0] == r[1] and "t" * 91 in r[0][0], r)
    r = real_names(app.out_args({}, F, True), ["A", "B", "C"], LONG_PL)
    check("113-character list name: every video has its own file, number first", len(LONG_PL) == 113 and
          [x.split("\\")[-1] for x in r] == ["01 - A.mp4", "02 - B.mp4", "03 - C.mp4"] and len({x.rsplit("\\", 1)[0] for x in r}) == 1, (len(LONG_PL), r))
    r = real_names(app.out_args({}, F122), ["My clip"])
    check("122-character folder: the file is in it", len(F122) == 122 and r == [F122 + "\\My clip.mp4"], r)
    ids = [f["format_id"] for x in FIX.values() for f in x[2]]
    work = max([len(f".f{i}.webm.part-Frag1234") for i in ids] + [len(x) for x in (".ar-orig.vtt.part", ".temp.mp4", ".webp", ".jpg")])
    check("the reserve covers the longest working name seen on real sites", work <= app.WORK_EXT, work)
    bad = {}
    for key, names in res.items():
        if key[0] != "long":
            continue
        _, k, f, pl = key
        for i, (n, t) in enumerate(zip(names, LONGS), 1):
            rel = n[len(f) + 1:].split("\\")
            end = " (no audio 12).mp4" if pl else ".mp4"
            stem = rel[-1][:-len(end)]
            body = stem[len(f"{i:02d} - "):] if pl else stem
            for what, ok in (("folder", n.startswith(f + "\\") and len(rel) == (2 if pl else 1)), ("end", rel[-1].endswith(end)),
                             ("number", not pl or stem.startswith(f"{i:02d} - ")),
                             ("limit", app.len16(n) - len(".mp4") + (0 if pl else len(app.SFX_MAX)) + app.WORK_EXT <= 259), ("whole characters", "\ufffd" not in n),
                             ("tail", body and body[-1] not in " .\u200d" and rel[0][-1] not in " .\u200d"),
                             ("text", body.startswith({"title": t[:8], "chan": "قناة طويلة", "date": "20261120 - " + t[:5]}[k])),
                             ("title is in it", k != "chan" or " - " + t[:3] in body)):
                if not ok:
                    bad.setdefault(what, []).append((k, len(f), bool(pl), i, app.len16(n), n[-60:]))
    n = sum(len(v) for k, v in res.items() if k[0] == "long")
    for what in ("folder", "number", "end", "limit", "whole characters", "tail", "text", "title is in it"):
        check(f"{n} long names (3 formats, short and long folders): {what}", what not in bad, bad.get(what, [])[:3])
    check("% in the folder and title stays text", res["pc"] == [pc + "\\100% real.mp4"] and res["pcpl"] == [pc + "\\9% list\\01 - 100% real.mp4"],
          (res["pc"], res["pcpl"]))
    check("a fixed output name is taken literally", [res["lit", i][0] for i in range(4)] == [s + ".mp4" for s in lits], [res["lit", i] for i in range(4)])


@section("8b. long names through whole jobs")
def _():
    long_dir = lambda a: os.path.join(a.dl, "f" * max(1, 121 - len(a.dl)))  # noqa: E731
    a = new_api("long1")
    d = long_dir(a)
    a = new_api("long1", folder=d)
    a.dl = d
    u = YT + "&title=" + "Long+title+" * 20
    js = [run(a, u, {"quality": q}) for q in ("1080", "720", "720", "1080")]
    check("122-character folder, long title: saved inside it", len(d) == 122 and all(j["status"] == "done" and os.path.dirname(j["path"]) == d for j in js),
          (len(d), js[0]["path"], js[0]["error"]))
    check("the version suffix survives, repeats do not pile up", js[1]["path"].endswith(" (720p).mp4") and js[2]["path"] == js[1]["path"]
          and js[3]["path"] == js[0]["path"] and len(ls(d)) == 2, ls(d))
    calls()
    run(a, u + "&id=n2")
    c = [x for x in calls() if "-j" in x][0]
    want = app.out_args({}, d)
    i = c.index("-o")
    check("reading and downloading share one name builder", c[i:i + len(want)] == want == app.build_args(app.OPT_DEFAULTS, d, False)[:len(want)]
          and "--trim-filenames" not in c, c)
    a = new_api("long2")
    pl = "https://www.youtube.com/playlist?list=PLfake&ep=" + "Long+episode+" * 14 + "&pl=" + LONG_PL.replace(" ", "+")
    j = run(a, pl, {"arch": False})
    f = ls(a.dl)
    check("list with a 113-character name: six files, not one", j["status"] == "done" and len(f) == 6
          and [os.path.basename(x)[:5] for x in f] == [f"0{i} - " for i in range(1, 7)], f)
    run(a, pl, {"arch": False, "quality": "720"})
    check("…and six more at 720p", len(ls(a.dl)) == 12 and sum(x.endswith(" (720p).mp4") for x in ls(a.dl)) == 6, ls(a.dl))


print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
if FAIL:
    print("FAILED:", *FAIL, sep="\n  ")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if FAIL else 0)
