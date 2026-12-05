"""Sahab (سحاب) - modern portable GUI around yt-dlp (pywebview + HTML UI)."""
import ctypes
import json
import urllib.parse
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid

import webview

FROZEN = getattr(sys, "frozen", False)
BASE = os.path.dirname(sys.executable if FROZEN else os.path.abspath(__file__))
RES = getattr(sys, "_MEIPASS", BASE)
UI = os.path.join(RES, "ui", "index.html")
BIN = os.environ.get("YTDL_BIN") or os.path.join(BASE, "bin")   # YTDL_BIN: test hook
DRY = bool(os.environ.get("YTDL_DRYRUN"))                          # test hook: never shut the PC down
NOWIN = 0x08000000

FINAL = ("done", "error", "cancelled")
RUNNING = ("fetching", "downloading", "merging", "processing")
PROG = ("download:@@P|%(progress.status)s|%(progress.downloaded_bytes)s|"
        "%(progress.total_bytes)s|%(progress.total_bytes_estimate)s|"
        "%(progress.speed)s|%(progress.eta)s|%(info.format_id)s")

OPT_DEFAULTS = {"kind": "video", "tracks": "aren", "quality": "1080", "subs": False,
                "plall": False, "range": "", "rev": False, "arch": True, "sb": [],
                "clipFrom": "", "clipTo": "", "tpl": "title", "rate": "0", "retry": "10",
                "cookies": "none", "folder": ""}
DEFAULTS = {**OPT_DEFAULTS, "lang": "auto", "theme": "system", "after": ["toast"],
            "tray": False, "confirm": True, "parallel": 2, "history": []}

TPL = {"title": "%(title,id)s", "chan": "%(channel,uploader|unknown)s - %(title,id)s",
       "date": "%(upload_date|0000)s - %(title,id)s"}
MB_MIN = {2160: 100, 1440: 55, 1080: 25, 720: 13, 480: 7, 360: 4}   # rough h264 MB per minute
TRACKS_N = {"aren": 2, "ar": 1, "orig": 1, "all": 4}

TXT = {
    "ar": {"open": "فتح النافذة", "pause": "إيقاف مؤقت للكل", "exit": "خروج",
           "done": "اكتمل التنزيل", "all_done": "انتهت كل التنزيلات",
           "off": "سيُغلق الجهاز خلال دقيقة"},
    "en": {"open": "Open window", "pause": "Pause all", "exit": "Exit",
           "done": "Download finished", "all_done": "All downloads finished",
           "off": "The PC will shut down in one minute"},
}


# ---------------------------------------------------------------- helpers
def default_folder():
    if os.path.isdir(r"D:\Dpwnloaded"):
        return r"D:\Dpwnloaded\Sahab"
    return os.path.join(os.path.expanduser("~"), "Downloads", "Sahab")


def tool(name):
    p = os.path.join(BIN, name + ".exe")
    return p if os.path.isfile(p) else shutil.which(name)


def settings_path():
    p = os.path.join(BASE, "settings.json")
    try:
        with open(p, "a"):
            pass
        return p
    except OSError:
        d = os.path.join(os.environ.get("APPDATA", BASE), "Sahab")
        os.makedirs(d, exist_ok=True)
        return os.path.join(d, "settings.json")


def system_lang():
    try:
        return "ar" if (ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF) == 0x01 else "en"
    except Exception:
        return "en"


def system_dark():
    try:
        import winreg
        k = winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                           r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize")
        return winreg.QueryValueEx(k, "AppsUseLightTheme")[0] == 0
    except Exception:
        return True


def clipboard_text():
    u, k = ctypes.windll.user32, ctypes.windll.kernel32
    u.GetClipboardData.restype = ctypes.c_void_p
    k.GlobalLock.restype = ctypes.c_void_p
    k.GlobalLock.argtypes = [ctypes.c_void_p]
    k.GlobalUnlock.argtypes = [ctypes.c_void_p]
    if not u.OpenClipboard(0):
        return ""
    try:
        h = u.GetClipboardData(13)  # CF_UNICODETEXT
        if not h:
            return ""
        p = k.GlobalLock(h)
        try:
            return ctypes.wstring_at(p)
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def num(x):
    try:
        return float(x)
    except Exception:
        return 0.0


def parse_t(s):
    """'1:30' / '0:01:30' / '90' -> seconds, or None."""
    s = (s or "").strip()
    if not s:
        return None
    try:
        p = [float(x) for x in s.split(":")]
    except ValueError:
        return None
    if len(p) > 3:
        return None
    r = 0.0
    for x in p:
        r = r * 60 + x
    return r


def clip_len(o):
    a, b = parse_t(o.get("clipFrom")), parse_t(o.get("clipTo"))
    return (b - a) if a is not None and b is not None and b > a else 0


def hms(sec):
    sec = int(sec)
    return f"{sec // 3600}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def parse_range(s, n):
    """'1-5, 8, 10-12' -> sorted item numbers within 1..n ('' -> all)."""
    s = (s or "").strip()
    if not s:
        return list(range(1, n + 1))
    out = set()
    for p in s.split(","):
        p = p.strip()
        m = re.fullmatch(r"(\d+)\s*[-:]\s*(\d+)", p)
        if m:
            out.update(range(int(m.group(1)), min(int(m.group(2)), n) + 1))
        elif p.isdigit() and 0 < int(p) <= n:
            out.add(int(p))
    return sorted(i for i in out if i > 0)


def items_arg(order):
    """Order list -> --playlist-items value (ascending runs become a:b)."""
    parts, i = [], 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and order[j + 1] == order[j] + 1:
            j += 1
        parts.append(f"{order[i]}:{order[j]}" if j > i else str(order[i]))
        i = j + 1
    return ",".join(parts)


def want_pl(u, o):
    """Pure playlist links always; watch?v=..&list=.. links only when the user asked for the whole list."""
    return is_pl_url(u) or bool(o.get("plall") and re.search(r"[?&]list=", u))


def is_pl_url(u):
    return bool(re.search(r"youtube\.com/playlist\?", u) or
                (re.search(r"[?&]list=", u) and not re.search(r"[?&]v=|youtu\.be/", u)))


SITES = [  # (key, display name, host regex)
    ("yt", "YouTube", r"(^|\.)(youtube\.com|youtu\.be|youtube-nocookie\.com)$"),
    ("ig", "Instagram", r"(^|\.)(instagram\.com|instagr\.am)$"),
    ("fb", "Facebook", r"(^|\.)(facebook\.com|fb\.watch|fb\.com)$"),
    ("tt", "TikTok", r"(^|\.)tiktok\.com$"),
    ("x", "X", r"(^|\.)(twitter\.com|x\.com|t\.co)$"),
    ("rd", "Reddit", r"(^|\.)(reddit\.com|redd\.it)$"),
    ("vm", "Vimeo", r"(^|\.)vimeo\.com$"),
    ("tw", "Twitch", r"(^|\.)twitch\.tv$"),
    ("sc", "SoundCloud", r"(^|\.)soundcloud\.com$"),
    ("pn", "Pinterest", r"(^|\.)(pinterest\.[a-z.]+|pin\.it)$"),
    ("sn", "Snapchat", r"(^|\.)snapchat\.com$"),
]


def site_of(url):
    """(key, name) for a link; unknown hosts become ('web', host)."""
    try:
        host = (urllib.parse.urlparse(url).hostname or "").lower()
    except ValueError:
        host = ""
    for key, name, rx in SITES:
        if re.search(rx, host):
            return key, name
    return "web", re.sub(r"^(www|m)\.", "", host) or "web"


LOGIN_RX = re.compile(r"log ?in|sign ?in|cookies|private|not a bot|registered users|authenticat|"
                      r"rate-limit|age.?restrict|members?[- ]only|checkpoint", re.I)


def needs_login(err, o):
    return bool(err) and (o or {}).get("cookies", "none") == "none" and bool(LOGIN_RX.search(err))


def ent_thumb(e, info):
    if not e:
        return ""
    t = e.get("thumbnail") or ((e.get("thumbnails") or [{}])[-1].get("url") if e.get("thumbnails") else "")
    if t:
        return t
    if (e.get("ie_key") or info.get("extractor_key") or "").lower() == "youtube" and e.get("id"):
        return f"https://i.ytimg.com/vi/{e['id']}/hqdefault.jpg"
    return ""


# ---------------------------------------------------------------- formats / args
def formats(o):
    """(sort, format) for the chosen kind + audio tracks."""
    sort = f"vcodec:h264,res:{o.get('quality', '1080')},acodec:m4a,fps"
    kind, tr = o.get("kind", "video"), o.get("tracks", "aren")
    if kind == "mute":
        return sort, "bv/bv*"
    if kind == "audio":
        return sort, ("ba[language^=ar]/ba/b" if tr in ("ar", "aren") else "ba/b")
    ar, en = "ba[language^=ar]", "ba[language^=en]"
    if tr == "aren":
        return sort, f"bv+{ar}+{en}/bv+{ar}/bv+{en}/bv*+ba/b"
    if tr == "ar":
        return sort, f"bv+{ar}/bv+ba/bv*+ba/b"
    if tr == "all":
        return sort, "bv+mergeall[vcodec=none][format_id~='^140'][format_id!*=drc]/bv+ba/bv*+ba/b"
    return sort, "bv+ba/bv*+ba/b"


def cookie_args(o):
    c = o.get("cookies", "none")
    return ["--cookies-from-browser", c] if c in ("edge", "chrome", "firefox") else []


def build_args(o, folder, pl, order=None, archive=None):
    sort, fmt = formats(o)
    kind = o.get("kind", "video")
    a = ["-S", sort, "-f", fmt, "--no-mtime", "--embed-metadata", "--embed-thumbnail",
         "--embed-chapters", "--newline", "--no-colors", "--encoding", "utf-8",
         "--trim-filenames", "120"]
    if kind == "audio":
        a += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
    else:
        a += ["--merge-output-format", "mp4", "--audio-multistreams"]
        if o.get("subs"):
            a += ["--write-subs", "--sub-langs", "ar.*,en.*", "--embed-subs",
                  "--compat-options", "no-keep-subs"]
    if o.get("sb"):
        a += ["--sponsorblock-remove", ",".join(o["sb"])]
    if not pl and clip_len(o):
        a += ["--download-sections", f"*{hms(parse_t(o['clipFrom']))}-{hms(parse_t(o['clipTo']))}"]
    if str(o.get("rate", "0")) not in ("", "0"):
        a += ["--limit-rate", f"{o['rate']}M"]
    r = "infinite" if o.get("retry") == "inf" else str(int(o.get("retry") or 10))
    a += ["--retries", r, "--fragment-retries", r]
    a += cookie_args(o)
    tpl = TPL.get(o.get("tpl"), TPL["title"])
    if pl:
        out = os.path.join(folder, "%(playlist_title,playlist_id|playlist)s", "%(playlist_index)02d - " + tpl + ".%(ext)s")
        a = ["-o", out, "--yes-playlist", "--ignore-errors"] + a
        if order:
            asc = sorted(order)
            if asc != list(range(1, len(asc) + 1)):
                a += ["--playlist-items", items_arg(asc)]
            if o.get("rev") and len(asc) > 1:
                a += ["--playlist-reverse"]
        if o.get("arch") and archive:
            a += ["--download-archive", archive]
    else:
        out = os.path.join(folder, tpl + ".%(ext)s")
        a = ["-o", out, "--no-playlist"] + a
    return a


# ---------------------------------------------------------------- size estimates
def est_heur(dur, o):
    m = max(dur, 0) / 60
    kind = o.get("kind", "video")
    if kind == "audio":
        mb = 1.7 * m
    else:
        mb = MB_MIN.get(int(o.get("quality", 1080)), 25) * m
        if kind == "video":
            mb += TRACKS_N.get(o.get("tracks", "aren"), 2) * 1.0 * m
    if o.get("sb"):
        mb *= 0.97
    return mb * 1048576


def fsize(f, dur):
    s = num(f.get("filesize") or f.get("filesize_approx"))
    if not s and f.get("tbr") and dur:
        s = num(f["tbr"]) * 1000 / 8 * dur
    return s


def est_single(info, o):
    """Estimate from the real format list; falls back to a bitrate heuristic."""
    dur = num(info.get("duration"))
    fr = info.get("formats") or []
    kind, tr = o.get("kind", "video"), o.get("tracks", "aren")
    q = int(o.get("quality", 1080))
    vids = [f for f in fr if f.get("vcodec") not in (None, "none") and f.get("acodec") in (None, "none")]
    auds = [f for f in fr if f.get("acodec") not in (None, "none") and f.get("vcodec") in (None, "none")]
    if not dur or (kind != "audio" and not vids) or (kind != "mute" and not auds):
        return est_heur(clip_len(o) or dur, o)
    total = 0.0
    if kind != "audio":
        ok = [f for f in vids if (f.get("height") or 0) <= q] or vids
        h264 = [f for f in ok if str(f.get("vcodec", "")).startswith("avc")]
        pool = h264 or ok
        best = max(pool, key=lambda f: ((f.get("height") or 0), fsize(f, dur)))
        total += fsize(best, dur)
    if kind != "mute":
        def best_of(pred):
            c = [f for f in auds if pred(str(f.get("language") or ""))]
            return max(c, key=lambda f: fsize(f, dur)) if c else None
        if kind == "audio" or tr in ("orig",):
            b = best_of(lambda l: True)
            total += fsize(b, dur) if b else 0
        elif tr == "all":
            c = [f for f in auds if str(f.get("format_id", "")).startswith("140")]
            total += sum(fsize(f, dur) for f in c) if c else fsize(best_of(lambda l: True) or {}, dur)
        elif tr == "ar":
            b = best_of(lambda l: l.startswith("ar")) or best_of(lambda l: True)
            total += fsize(b, dur) if b else 0
        else:  # aren
            ar, en = best_of(lambda l: l.startswith("ar")), best_of(lambda l: l.startswith("en"))
            got = [b for b in (ar, en) if b]
            if not got:
                got = [best_of(lambda l: True)]
            total += sum(fsize(b, dur) for b in got if b)
        if kind == "audio" and total:
            total = max(total, dur * 220000 / 8)   # re-encoded to MP3 V0 (~220 kbps)
    if clip_len(o) and dur:
        total *= clip_len(o) / dur
    return total * (0.97 if o.get("sb") else 1)


# ---------------------------------------------------------------- tray icon
def make_icon(size=64):
    """Sahab brand mark: progress ring + download arrow on a black rounded tile (4x supersampled)."""
    from PIL import Image, ImageDraw
    K = 4
    S = size * K
    k = S / 64.0
    im = Image.new("RGBA", (S, S))
    px = im.load()
    for y in range(S):
        for x in range(S):
            t = (x + y) / (2.0 * S)
            c = int(17 + (75 - 17) * t), int(24 + (85 - 24) * t), int(39 + (99 - 39) * t)
            sh = max(0.0, 0.2 * (1 - (y / S) / 0.55))       # soft top highlight
            px[x, y] = tuple(int(v + (255 - v) * sh) for v in c) + (255,)
    mask = Image.new("L", (S, S), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, S - 1, S - 1], radius=int(15 * k), fill=255)
    im.putalpha(mask)
    ov = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    w = max(2, int(5 * k))
    R = 19 * k + w / 2.0                                          # PIL draws the stroke inward -> outer radius
    box = [32 * k - R, 32 * k - R, 32 * k + R, 32 * k + R]
    d.ellipse(box, outline=(255, 255, 255, 77), width=w)
    d.arc(box, -90, 162, fill="white", width=w)                  # 70% of the ring, clockwise from top
    for ang in (-90, 162):                                        # round caps
        import math
        cx = 32 * k + 19 * k * math.cos(math.radians(ang))
        cy = 32 * k + 19 * k * math.sin(math.radians(ang))
        d.ellipse([cx - w / 2, cy - w / 2, cx + w / 2, cy + w / 2], fill="white")
    wa = max(2, int(4.5 * k))
    d.line([(32 * k, 23 * k), (32 * k, 38 * k)], fill="white", width=wa)
    d.line([(26 * k, 32.5 * k), (32 * k, 38.5 * k), (38 * k, 32.5 * k)], fill="white", width=wa, joint="curve")
    for pt in ((32, 23), (26, 32.5), (38, 32.5)):
        d.ellipse([pt[0] * k - wa / 2, pt[1] * k - wa / 2, pt[0] * k + wa / 2, pt[1] * k + wa / 2], fill="white")
    im = Image.alpha_composite(im, ov)
    return im.resize((size, size), Image.LANCZOS)


# ---------------------------------------------------------------- API
class Api:
    def __init__(self):
        self._w = None
        self._tray = None
        self._quit = False
        self._batch_done = False
        self._lock = threading.RLock()
        self._spath = settings_path()
        self._archive = os.path.join(os.path.dirname(self._spath), "archive.txt")
        try:
            with open(self._spath, encoding="utf-8") as f:
                self._cfg = {**DEFAULTS, **json.load(f)}
        except Exception:
            self._cfg = dict(DEFAULTS)
        if not self._cfg.get("folder"):
            self._cfg["folder"] = default_folder()
        self._jobs, self._rt, self._probes = {}, {}, {}
        self._cfg["history"] = [h for h in self._cfg.get("history", []) if "o" in h]  # drop pre-v2 entries
        for h in self._cfg.get("history", []):
            self._jobs[h["id"]] = h
            self._rt[h["id"]] = {"log": [], "cancel": False, "proc": None, "last": 0}
        self._order = [h["id"] for h in self._cfg.get("history", [])]

    # ---- persistence / push
    def _save(self):
        hist = [self._jobs[i] for i in self._order
                if i in self._jobs and self._jobs[i]["status"] in FINAL][-100:]
        self._cfg["history"] = hist
        try:
            with open(self._spath, "w", encoding="utf-8") as f:
                json.dump(self._cfg, f, ensure_ascii=False, indent=1)
        except Exception:
            pass

    def _js(self, fn, payload):
        if self._w:
            try:
                self._w.evaluate_js(f"window.{fn}({json.dumps(payload)})")
            except Exception:
                pass

    def _push(self, j, force=False):
        rt = self._rt[j["id"]]
        now = time.time()
        if not force and now - rt["last"] < 0.25:
            return
        rt["last"] = now
        self._js("onJob", j)

    def _toast(self, msg, kind="info"):
        self._js("onToast", {"msg": msg, "kind": kind})

    def _lang(self):
        l = self._cfg.get("lang", "auto")
        return system_lang() if l == "auto" else l

    def _tx(self, k):
        return TXT[self._lang()][k]

    def _notify(self, title, msg):
        try:
            if self._tray:
                self._tray.notify(msg[:200], title)
        except Exception:
            pass

    # ---- exposed to JS
    def init(self):
        return {"cfg": {k: v for k, v in self._cfg.items() if k != "history"},
                "sysLang": system_lang(),
                "jobs": [self._jobs[i] for i in self._order if i in self._jobs],
                "version": self.version(),
                "tools": bool(tool("yt-dlp") and tool("ffmpeg"))}

    def version(self):
        y = tool("yt-dlp")
        if not y:
            return ""
        try:
            return subprocess.run([y, "--version"], capture_output=True, text=True,
                                  creationflags=NOWIN, timeout=20).stdout.strip()
        except Exception:
            return ""

    def save_cfg(self, cfg):
        with self._lock:
            for k in DEFAULTS:
                if k != "history" and k in cfg:
                    self._cfg[k] = cfg[k]
            self._save()
        self._tray_refresh()
        self._pump()
        return True

    def clipboard(self):
        try:
            return clipboard_text()
        except Exception:
            return ""

    def pick_folder(self, start=""):
        try:
            kind = webview.FileDialog.FOLDER
        except Exception:
            kind = webview.FOLDER_DIALOG
        r = self._w.create_file_dialog(kind, directory=start or "")
        return os.path.normpath(r[0]) if r else None

    def _opts(self, o):
        r = {**OPT_DEFAULTS, **{k: o[k] for k in OPT_DEFAULTS if k in (o or {})}}
        r["sb"] = list(r.get("sb") or [])
        r["folder"] = r.get("folder") or self._cfg["folder"]
        return r

    # ---- reading links
    def _info(self, url, o, rt=None):
        y = tool("yt-dlp")
        if not y:
            raise RuntimeError("yt-dlp not found")
        pl = want_pl(url, o)
        cmd = [y, "--no-warnings", "--encoding", "utf-8", "-J", "--flat-playlist",
               "--yes-playlist" if pl else "--no-playlist"] + cookie_args(o) + [url]
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, creationflags=NOWIN)
        if rt is not None:
            rt["proc"] = p
        out, _ = p.communicate(timeout=180)
        text = out.decode("utf-8", "replace")
        if rt is not None and rt["cancel"]:
            return None
        start = text.find("{")
        if p.returncode != 0 or start < 0:
            errs = [l for l in text.splitlines() if l.startswith("ERROR")]
            raise RuntimeError(re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", errs[-1]) if errs
                               else "Could not read the link")
        return json.loads(text[start:])

    def probe(self, url, o):
        """Metadata for the confirm dialog (no download)."""
        o = self._opts(o)
        try:
            info = self._info(url, o)
        except Exception as e:
            return {"error": str(e), "login": needs_login(str(e), o)}
        pid = uuid.uuid4().hex[:8]
        self._probes[pid] = info
        for k in list(self._probes)[:-6]:
            self._probes.pop(k, None)
        arch = self._archived()
        if info.get("_type") == "playlist":
            ents = [e for e in info.get("entries") or [] if e]
            items = [{"n": i + 1, "id": e.get("id"), "title": e.get("title") or "",
                      "dur": int(num(e.get("duration"))),
                      "archived": f"{(e.get('ie_key') or info.get('extractor_key') or 'youtube').lower()} {e.get('id')}" in arch}
                     for i, e in enumerate(ents)]
            return {"pid": pid, "pl": True, "title": info.get("title") or url,
                    "channel": info.get("uploader") or info.get("channel") or "",
                    "thumb": ent_thumb(ents[0] if ents else None, info),
                    "items": items, "count": len(items)}
        return {"pid": pid, "pl": False, "title": info.get("title") or url,
                "channel": info.get("uploader") or info.get("channel") or "",
                "thumb": info.get("thumbnail") or "", "duration": int(num(info.get("duration"))),
                "chapters": len(info.get("chapters") or []), "live": bool(info.get("is_live"))}

    def estimate(self, pid, o, sel=None):
        o = self._opts(o)
        info = self._probes.get(pid)
        if not info:
            return {"total": 0, "items": {}}
        if info.get("_type") == "playlist":
            ents = [e for e in info.get("entries") or [] if e]
            items = {i + 1: est_heur(num(e.get("duration")), o) for i, e in enumerate(ents)}
            chosen = sel if sel is not None else list(items)
            return {"total": sum(items.get(n, 0) for n in chosen),
                    "items": {str(k): v for k, v in items.items()}}
        return {"total": est_single(info, o), "items": {}}

    def _archived(self):
        try:
            with open(self._archive, encoding="utf-8") as f:
                return {l.strip() for l in f}
        except OSError:
            return set()

    # ---- queue
    def add(self, urls, o, pid=None, sel=None):
        ids = []
        o = self._opts(o)
        with self._lock:
            for u in urls:
                jid = uuid.uuid4().hex[:10]
                pl = want_pl(u, o) or (self._probes.get(pid) or {}).get("_type") == "playlist"
                sk, sn = site_of(u)
                j = {"id": jid, "url": u, "o": dict(o), "pl": pl, "sel": sel if pl else None,
                     "site": sk, "site_name": sn, "login": False,
                     "folder": o["folder"], "status": "queued", "title": "", "thumb": "",
                     "channel": "", "duration": 0, "pct": 0, "speed": 0, "eta": 0, "idx": 0,
                     "total": 0, "item": "", "path": "", "is_dir": False, "size": 0, "est": 0,
                     "chapters": 0, "error": "", "failed": 0, "ts": int(time.time())}
                self._jobs[jid] = j
                self._order.append(jid)
                self._rt[jid] = {"log": [], "cancel": False, "pause": False, "proc": None,
                                 "last": 0, "pid": pid}
                ids.append(jid)
                self._push(j, True)
        self._pump()
        return ids

    def cancel(self, jid):
        j, rt = self._jobs.get(jid), self._rt.get(jid)
        if not j or j["status"] in FINAL:
            return
        rt["cancel"] = True
        if j["status"] in ("queued", "paused"):
            j["status"] = "cancelled"
            rt["started"] = False
            self._push(j, True)
            self._save()
        else:
            self._kill(rt)

    def pause(self, jid):
        j, rt = self._jobs.get(jid), self._rt.get(jid)
        if not j or j["status"] not in RUNNING:
            return
        rt["pause"] = True
        self._kill(rt)

    def resume(self, jid):
        j, rt = self._jobs.get(jid), self._rt.get(jid)
        if not j or j["status"] != "paused":
            return
        rt.update(pause=False, cancel=False, proc=None, started=False)
        j["status"] = "queued"
        self._push(j, True)
        self._pump()

    def pause_all(self):
        for i in list(self._order):
            self.pause(i)

    def retry(self, jid):
        j, rt = self._jobs.get(jid), self._rt.get(jid)
        if not j or j["status"] not in ("error", "cancelled"):
            return
        rt.update(cancel=False, pause=False, log=[], proc=None, started=False)
        j.update(status="queued", pct=0, speed=0, eta=0, error="", idx=0, failed=0, login=False)
        self._push(j, True)
        self._pump()

    def retry_with(self, jid, browser):
        """Retry a job that asked for a login, reading the session from the chosen browser."""
        j = self._jobs.get(jid)
        if j and browser in ("edge", "chrome", "firefox"):
            j["o"]["cookies"] = browser
            self.retry(jid)

    def remove(self, jid):
        j = self._jobs.get(jid)
        if not j or j["status"] not in FINAL:
            return
        self._jobs.pop(jid, None)
        self._rt.pop(jid, None)
        if jid in self._order:
            self._order.remove(jid)
        self._save()
        self._js("onRemove", jid)

    def clear_finished(self):
        for jid in [i for i in self._order if self._jobs[i]["status"] in FINAL]:
            self.remove(jid)

    def get_log(self, jid):
        rt = self._rt.get(jid)
        return "\n".join(rt["log"]) if rt else ""

    def open_path(self, jid, reveal=False):
        j = self._jobs.get(jid)
        if not j:
            return
        p = j.get("path") or j["folder"]
        try:
            if reveal and os.path.isfile(p):
                subprocess.Popen(["explorer", "/select,", os.path.normpath(p)])
            elif os.path.exists(p):
                os.startfile(p)
            else:
                os.makedirs(j["folder"], exist_ok=True)
                os.startfile(j["folder"])
        except Exception as e:
            self._toast(str(e), "error")

    def open_folder(self, path):
        try:
            os.makedirs(path, exist_ok=True)
            os.startfile(path)
        except Exception as e:
            self._toast(str(e), "error")

    def update_ytdlp(self):
        """Self-update bin/yt-dlp.exe -> {ok, code, out, version, old, changed}.
        code: busy | missing | readonly | uptodate | updated | error (UI maps it to a message)."""
        y = tool("yt-dlp")
        old = self.version()
        if not y:
            return {"ok": False, "code": "missing", "out": "", "version": "", "old": "", "changed": False}
        with self._lock:
            busy = any(j.get("status") in ("downloading", "fetching", "processing", "queued")
                       for j in self._jobs.values())
        if busy:  # Windows locks the running exe; a half-written tool would break the active job
            return {"ok": False, "code": "busy", "out": "", "version": old, "old": old, "changed": False}
        try:
            r = subprocess.run([y, "-U"], capture_output=True, text=True, encoding="utf-8",
                               errors="replace", creationflags=NOWIN, timeout=180)
            out = (r.stdout + r.stderr).strip()
            new = self.version()
            low = out.lower()
            if r.returncode != 0:
                code = "readonly" if ("permission" in low or "access is denied" in low) else "error"
            else:
                code = "updated" if new != old else "uptodate"
            return {"ok": r.returncode == 0, "code": code, "out": out[-300:], "version": new,
                    "old": old, "changed": new != old}
        except Exception as e:
            return {"ok": False, "code": "error", "out": str(e), "version": old, "old": old, "changed": False}

    # ---- power / window
    def shutdown_cancel(self):
        if not DRY:
            subprocess.run(["shutdown", "/a"], creationflags=NOWIN,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True

    def _shutdown_pc(self):
        if not DRY:
            subprocess.run(["shutdown", "/s", "/t", "60", "/c", self._tx("off")],
                           creationflags=NOWIN, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._js("onShutdown", 60)

    def force_close(self):
        self._cleanup()
        self._quit = True
        try:
            self._w.destroy()
        except Exception:
            pass

    def show_window(self):
        try:
            self._w.show()
            self._w.restore()
        except Exception:
            pass

    def _cleanup(self):
        for rt in self._rt.values():
            rt["cancel"] = True
            self._kill(rt)
        for j in self._jobs.values():
            if j["status"] not in FINAL:
                j["status"] = "cancelled"
        self._save()
        try:
            if self._tray:
                self._tray.stop()
        except Exception:
            pass

    def _tray_refresh(self):
        try:
            if self._tray:
                self._tray.update_menu()
        except Exception:
            pass

    # ---- scheduling
    def _pump(self):
        with self._lock:
            limit = max(1, int(self._cfg.get("parallel", 2)))
            active = sum(1 for i in self._order if self._jobs[i]["status"] in RUNNING)
            for i in self._order:
                if active >= limit:
                    break
                j = self._jobs[i]
                if j["status"] == "queued" and not self._rt[i].get("started"):
                    self._rt[i]["started"] = True
                    j["status"] = "fetching"
                    self._push(j, True)
                    active += 1
                    threading.Thread(target=self._run, args=(i,), daemon=True).start()

    def _kill(self, rt):
        p = rt.get("proc")
        if p and p.poll() is None:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], creationflags=NOWIN,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def _popen(self, rt, cmd):
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, creationflags=NOWIN)
        rt["proc"] = p
        return p

    def _log(self, rt, line):
        rt["log"].append(line)
        if len(rt["log"]) > 400:
            del rt["log"][:100]

    # ---- worker
    def _run(self, jid):
        j, rt = self._jobs[jid], self._rt[jid]
        try:
            self._fetch(j, rt)
            if not rt["cancel"] and not rt["pause"]:
                self._download(j, rt)
        except Exception as e:
            j["status"], j["error"] = "error", str(e)
            j["login"] = needs_login(str(e), j["o"])
        if rt["pause"] and not rt["cancel"]:
            j["status"], j["error"] = "paused", ""
        elif rt["cancel"]:
            j["status"], j["error"] = "cancelled", ""
        j["speed"] = j["eta"] = 0
        rt["started"] = False
        rt["proc"] = None
        self._push(j, True)
        self._save()
        if j["status"] == "done":
            self._after_job(j)
        self._pump()
        self._maybe_drain()

    def _fetch(self, j, rt):
        o = j["o"]
        if j["pl"]:
            info = self._probes.get(rt.get("pid")) or self._info(j["url"], o, rt)
            if info is None or rt["cancel"]:
                return
            ents = [e for e in info.get("entries") or [] if e]
            n = len(ents)
            if not n:
                raise RuntimeError("Playlist is empty or private")
            sel = j["sel"] if j["sel"] is not None else parse_range(o.get("range"), n)
            sel = [i for i in sel if 1 <= i <= n]
            order = sorted(sel)
            if o.get("rev"):
                order.reverse()
            rt["order"] = order
            rt["entries"] = [e.get("title") or "" for e in ents]
            j["total"] = len(order)
            j["title"] = info.get("title") or j["url"]
            j["channel"] = info.get("uploader") or info.get("channel") or ""
            if ents:
                j["thumb"] = ent_thumb(ents[0], info)
            j["est"] = sum(est_heur(num(ents[i - 1].get("duration")), o) for i in order)
            rt["exp"] = {}
            self._push(j, True)
            return
        sort, fmt = formats(o)
        y = tool("yt-dlp")
        cmd = [y, "--no-warnings", "--encoding", "utf-8", "-j", "--no-playlist", "-S", sort,
               "-f", fmt] + cookie_args(o) + [j["url"]]
        p = self._popen(rt, cmd)
        out, _ = p.communicate(timeout=180)
        text = out.decode("utf-8", "replace")
        if rt["cancel"] or rt["pause"]:
            return
        start = text.find("{")
        if p.returncode != 0 or start < 0:
            errs = [l for l in text.splitlines() if l.startswith("ERROR")]
            raise RuntimeError(re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", errs[-1]) if errs
                               else "Could not read the link")
        info = json.loads(text[start:])
        j["title"] = info.get("title") or j["url"]
        j["channel"] = info.get("uploader") or info.get("channel") or ""
        j["thumb"] = info.get("thumbnail") or ""
        j["duration"] = int(num(info.get("duration")))
        j["chapters"] = len(info.get("chapters") or [])
        rt["path"] = info.get("_filename") or ""
        rf = info.get("requested_formats") or [info]
        dur = num(info.get("duration"))
        sizes = [fsize(f, dur) for f in rf]
        if all(sizes):
            tot = sum(sizes)
            rt["exp"] = {str(f.get("format_id")): s / tot for f, s in zip(rf, sizes)}
            j["est"] = tot * ((clip_len(o) / dur) if clip_len(o) and dur else 1) * (0.97 if o.get("sb") else 1)
        else:
            rt["exp"] = {str(f.get("format_id")): 1 / len(rf) for f in rf}
            j["est"] = est_single(info, o)
        self._push(j, True)

    def _download(self, j, rt):
        y, ff = tool("yt-dlp"), os.path.dirname(tool("ffmpeg"))
        os.makedirs(j["folder"], exist_ok=True)
        cmd = [y, "--ffmpeg-location", ff] + build_args(
            j["o"], j["folder"], j["pl"], rt.get("order"), self._archive) \
            + ["--progress", "--progress-template", PROG, "--progress-delta", "0.3", j["url"]]
        j["status"] = "downloading"
        self._push(j, True)
        p = self._popen(rt, cmd)
        streams, exp, items_done, last_err = {}, rt.get("exp") or {}, 0, ""
        order = rt.get("order") or []
        for raw in p.stdout:
            line = raw.decode("utf-8", "replace").rstrip()
            if not line:
                continue
            if line.startswith("@@P|"):
                parts = (line.split("|") + [""] * 8)[:8]
                _, st, dl, tb, te, sp, eta, fid = parts
                total = num(tb) or num(te)
                frac = 1.0 if st == "finished" else (min(num(dl) / total, 0.999) if total else 0.0)
                if exp and fid not in exp:
                    continue
                streams[fid] = frac
                if exp:
                    f = sum(w * streams.get(k, 0) for k, w in exp.items())
                else:
                    f = sum(streams.values()) / max(len(streams), 2)
                if j["pl"] and j["total"]:
                    j["pct"] = round(100 * ((max(j["idx"], 1) - 1) + f) / j["total"], 1)
                else:
                    j["pct"] = round(100 * f, 1)
                j["speed"], j["eta"] = num(sp), num(eta)
                j["status"] = "downloading"
                self._push(j)
                continue
            self._log(rt, line)
            m = re.search(r"Downloading item (\d+) of (\d+)", line)
            if m:
                j["idx"], j["total"] = int(m.group(1)), int(m.group(2))
                streams.clear()
                ents = rt.get("entries") or []
                n = order[j["idx"] - 1] if 0 < j["idx"] <= len(order) else 0
                j["item"] = ents[n - 1] if 0 < n <= len(ents) else ""
                j["status"] = "downloading"
                self._push(j, True)
            elif line.startswith("[Merger]"):
                j["status"], j["speed"], j["eta"] = "merging", 0, 0
                mm = re.search(r'Merging formats into "(.+)"', line)
                if mm:
                    rt["path"] = mm.group(1)
                self._push(j, True)
            elif re.match(r"\[(EmbedSubtitle|Metadata|EmbedThumbnail|ThumbnailsConvertor|FixupM3u8|"
                          r"VideoConvertor|ExtractAudio|SponsorBlock|ModifyChapters|"
                          r"FFmpegConcat|Fixup\w*)\]", line):
                j["status"], j["speed"], j["eta"] = "processing", 0, 0
                if line.startswith("[Metadata]") and "Adding metadata" in line:
                    items_done += 1
                mm = re.search(r'Destination: (.+\.mp3)$', line)
                if mm:
                    rt["path"] = mm.group(1)
                self._push(j)
            elif line.startswith("[download] Destination:") and not rt.get("path"):
                rt["path"] = line.split("Destination:", 1)[1].strip()
            elif line.startswith("ERROR"):
                last_err = re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", line)
                j["failed"] += 1 if j["pl"] else 0
        rc = p.wait()
        if rt["cancel"] or rt["pause"]:
            return
        path = rt.get("path") or ""
        if j["pl"]:
            j["is_dir"] = True
            j["path"] = os.path.dirname(path) if path else j["folder"]
            ok = items_done > 0 or rc == 0
        else:
            j["path"] = path
            ok = rc == 0
            if ok and os.path.isfile(path):
                j["size"] = os.path.getsize(path)
        if ok:
            j["status"], j["pct"], j["error"] = "done", 100, ""
        else:
            j["status"], j["error"] = "error", last_err or f"yt-dlp exit code {rc}"
            j["login"] = needs_login(j["error"], j["o"])

    # ---- after-download actions
    def _after_job(self, j):
        after = self._cfg.get("after") or []
        self._batch_done = True
        self._toast(j["title"] or j["url"], "success")
        if "toast" in after:
            self._notify(self._tx("done"), j["title"] or j["url"])
        if "sound" in after:
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except Exception:
                pass

    def _maybe_drain(self):
        with self._lock:
            busy = any(self._jobs[i]["status"] in ("queued",) + RUNNING for i in self._order)
            if busy or not self._batch_done:
                return
            self._batch_done = False
            last = next((self._jobs[i] for i in reversed(self._order)
                         if self._jobs[i]["status"] == "done"), None)
        after = self._cfg.get("after") or []
        if "open" in after and last:
            p = last.get("path") or last["folder"]
            try:
                if os.path.isfile(p):
                    subprocess.Popen(["explorer", "/select,", os.path.normpath(p)])
                else:
                    os.startfile(p if os.path.isdir(p) else last["folder"])
            except Exception:
                pass
        if "off" in after:
            self._shutdown_pc()
        elif "toast" in after:
            self._notify(self._tx("all_done"), "")


# ---------------------------------------------------------------- main
def main():
    api = Api()
    cfg = api._cfg
    dark = cfg["theme"] == "dark" or (cfg["theme"] == "system" and system_dark())
    w = webview.create_window("Sahab - سحاب", UI, js_api=api, width=1100, height=800,
                              min_size=(880, 620), background_color="#0b0d12" if dark else "#f3f4f9")
    api._w = w

    def closing():
        if api._quit:
            return True
        if api._cfg.get("tray") and api._tray:
            w.hide()
            return False
        n = sum(1 for j in api._jobs.values() if j["status"] not in FINAL)
        if n:
            threading.Thread(target=api._js, args=("askClose", n), daemon=True).start()
            return False
        api._cleanup()
        return True
    w.events.closing += closing

    def start_tray():
        try:
            import pystray

            def item(key, fn, **kw):
                return pystray.MenuItem(lambda _i: api._tx(key), fn, **kw)
            menu = pystray.Menu(
                item("open", lambda *_: api.show_window(), default=True),
                item("pause", lambda *_: api.pause_all()),
                item("exit", lambda *_: api.force_close()))
            api._tray = pystray.Icon("sahab", make_icon(), "Sahab - سحاب", menu)
            api._tray.run_detached()
        except Exception:
            api._tray = None
    w.events.shown += lambda: threading.Thread(target=start_tray, daemon=True).start()
    webview.start(debug="--debug" in sys.argv)
    api._cleanup()


if __name__ == "__main__":
    main()
