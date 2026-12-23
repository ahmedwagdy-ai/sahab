"""Sahab (سحاب) - modern portable GUI around yt-dlp (pywebview + HTML UI)."""
import ctypes
import json
import urllib.parse
import urllib.request
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import uuid

import webview

APP_VERSION = "2.3.0"
TITLE = "Sahab - سحاب"
GH_LATEST = "https://api.github.com/repos/ahmedwagdy-ai/sahab/releases/latest"
GH_RELEASES = "https://github.com/ahmedwagdy-ai/sahab/releases/latest"
MUTEX = "Local\\SahabSingleInstance"
HIST_MAX = 2000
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
            "tray": False, "confirm": True, "parallel": 2, "history": [],
            "first_run": True, "upd_check": True, "last_check": 0, "skip_ver": ""}
JOB_NEW = {"err_code": "", "imp": False, "at": 0, "carousel": False,   # 2.2 job fields (old jobs get them)
           "stem": "", "sig": None}      # output path without extension / which version of the video it is
INFO_TTL = 30 * 60                       # saved media links are reused for at most 30 minutes

TPL = {"title": "%(title,id)s", "chan": "%(channel,uploader|unknown)s - %(title,id)s",
       "date": "%(upload_date|0000)s - %(title,id)s"}
MB_MIN = {2160: 100, 1440: 55, 1080: 25, 720: 13, 480: 7, 360: 4}   # rough h264 MB per minute
TRACKS_N = {"aren": 2, "ar": 1, "orig": 1, "all": 4}

TXT = {
    "ar": {"open": "فتح النافذة", "pause": "إيقاف كل التنزيلات مؤقتًا", "exit": "خروج",
           "done": "اكتمل التنزيل", "all_done": "انتهت كل التنزيلات",
           "off": "سيُوقف تشغيل الجهاز خلال دقيقة واحدة"},
    "en": {"open": "Open window", "pause": "Pause all downloads", "exit": "Exit",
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
    dd = os.environ.get("SAHAB_DATA_DIR")       # test hook: put settings/history/ipc in another dir
    if dd:
        os.makedirs(dd, exist_ok=True)
        return os.path.join(dd, "settings.json")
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


# yt-dlp adds this generic advice to "nothing found" errors; it does not mean that a login is required
HELP_RX = re.compile(r"\s*Check if this post is accessible in your browser without being logged.?in.*", re.I | re.S)


def needs_login(err, o):
    return bool(err) and (o or {}).get("cookies", "none") == "none" and bool(LOGIN_RX.search(HELP_RX.sub("", err)))


ERR_PAT = [  # (code, regex) - first match wins, see SPEC "err_code classification"
    ("geo", r"not (made this video )?available in your country|geo.?restrict|blocked in your country|not available from your location|"
            r"IP address is blocked"),
    ("age", r"age.?restrict|confirm your age|sign in to confirm your age|inappropriate for some users"),
    ("rate", r"rate.?limit|too many requests|HTTP Error 429|isn.?t available, try again later"),
    ("network", r"getaddrinfo|timed? ?out|connection (reset|refused|aborted)|network is unreachable|"
                r"Unable to download (webpage|API)|SSL|WinError 100(5|6)\d|11001"),
    ("disk", r"No space left|Errno 28|disk full|Permission denied|Errno 13"),
    ("ffmpeg", r"ffmpeg|ffprobe|Postprocessing"),
    ("unsupported", r"Unsupported URL|No video formats found|Requested format is not available|no suitable|"
                    r"No video found|empty media response"),
    ("removed", r"has been removed|no longer available|does not exist|deleted|HTTP Error 404|Video unavailable(?!.*private)|"
                r"(video|post|content|page|media) (is (currently )?(unavailable|not available)|isn.?t available)"
                r"(?!.*(private|log ?in|sign ?in|cookies))"),
    ("private", r"private"),
]
ERR_RX = [(c, re.compile(r, re.I)) for c, r in ERR_PAT]


def err_code(err, o=None):
    """Classify a yt-dlp error line -> private|removed|geo|age|rate|network|unsupported|ffmpeg|disk|login|unknown."""
    if not err:
        return ""
    err = HELP_RX.sub("", err)
    for code, rx in ERR_RX:
        if rx.search(err):
            return code
    return "login" if needs_login(err, o or {"cookies": "none"}) else "unknown"


IMP_RX = re.compile(r"403|Forbidden|impersonat|blocked|login|cookies|rate", re.I)
IMP_ARGS = ["--impersonate", "chrome"]
IMP_NA_RX = re.compile(r"impersonat\w*.{0,40}(not available|unavailable|unsupported|no such)", re.I)


DEST_RX = re.compile(r"\[download\] (?:Destination: (.+)|(.+) has already been downloaded.*)$")
SIDE_RX = re.compile(r"\.(vtt|srt|ass|ssa|ttml|lrc|json3|srv\d|jpe?g|png|webp|image|json|description)$", re.I)


def imp_result(first, second):
    """Error to report after the impersonation retry failed: keep the first one when this
    yt-dlp build simply cannot impersonate (missing curl_cffi)."""
    return first if IMP_NA_RX.search(second or "") else second


def want_imp(err, site):
    """Should a failed fetch/download be retried once with --impersonate chrome?"""
    return bool(IMP_RX.search(err or "")) or site in ("ig", "fb", "tt", "x")


def ig_post(url):
    """Instagram /p/<id> posts may be carousels (several media) -> probe them as lists."""
    return site_of(url)[0] == "ig" and bool(re.search(r"instagram\.com/(?:[^/?#]+/)?p/[^/?#]+", url or "", re.I)
                                            or re.search(r"instagr\.am/p/", url or "", re.I))


def ext_urls(args):
    """argv / sahab:// links -> list of http(s) URLs (anything else is dropped)."""
    out = []
    for a in args or []:
        a = str(a or "").strip().strip('"').strip()
        if not a:
            continue
        u = a
        m = re.match(r"(?i)^sahab:(?://)?(.*)$", a)
        if m:
            rest = m.group(1)
            mm = re.match(r"(?i)^add/?\?(.*)$", rest)
            if mm:
                q = urllib.parse.parse_qs(mm.group(1))
                u = (q.get("url") or [""])[0]
            else:
                u = urllib.parse.unquote(rest)
                if re.match(r"(?i)^https?:/(?!/)", u):      # some shells collapse '//' -> '/'
                    u = re.sub(r"(?i)^(https?):/", r"\1://", u)
        u = u.strip()
        try:
            pu = urllib.parse.urlparse(u)
        except ValueError:
            continue
        if pu.scheme.lower() in ("http", "https") and pu.netloc and u not in out:
            out.append(u)
    return out


def ver_tuple(v):
    return tuple(int(x) for x in re.findall(r"\d+", str(v or ""))[:4]) or (0,)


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
    """(sort, format) for the chosen kind + audio tracks. `quality` limits the SMALLER side of the picture
    (portrait clips). Order: wanted dubs, one audio track, a file that already has sound, and only then
    formats above the limit - so a file never gets a second copy of the same audio track."""
    q = int(o.get("quality") or 1080)
    sort = f"vcodec:h264,res:{q},acodec:m4a,fps"
    kind, tr = o.get("kind", "video"), o.get("tracks", "aren")

    def lim(k):
        return f"({k}[aspect_ratio>=?1][height<={q}]/{k}[aspect_ratio<1][width<={q}])"
    if kind == "mute":
        return sort, f"{lim('bv')}/bv/{lim('bv*')}/bv*[height>0]/bv*"
    if kind == "audio":
        return sort, ("ba[language^=ar]/ba/b" if tr in ("ar", "aren") else "ba/b")
    ar, en = "ba[language^=ar]", "ba[language^=en]"
    dubs = {"aren": [f"{ar}+{en}", ar, en], "ar": [ar],
            "all": ["mergeall[vcodec=none][format_id~='^140'][format_id!*=drc]"]}.get(tr, [])
    f = [f"{v}+{d}" for d in dubs for v in (lim("bv"), "bv")] + [f"{lim('bv')}+ba", lim("b")]
    if q <= 480:
        f.append("b[format_id=sd][height<=?1]")       # Facebook sd/hd files carry no resolution
    # b[height>0]: a file of unknown size is TikTok's watermarked "download" one - only when nothing else is there
    return sort, "/".join(f + ["bv+ba", "b[height>0]", "b", "bv*+ba"])


def sub_args(o):
    return ["--write-subs", "--sub-langs", "ar.*,en.*"] if o.get("subs") and o.get("kind") != "audio" else []


def select_args(o):
    """The arguments that decide WHICH formats/subtitles are taken (the same for reading and downloading)."""
    sort, fmt = formats(o)
    a = ["-S", sort, "-f", fmt]
    if o.get("kind") != "audio":
        a += ["--merge-output-format", "mp4", "--audio-multistreams"]
    return a + sub_args(o)


def cookie_args(o):
    c = o.get("cookies", "none")
    return ["--cookies-from-browser", c] if c in ("edge", "chrome", "firefox") else []


# File-name lengths, in UTF-16 units as Windows counts them (an emoji is 2). yt-dlp's own --trim-filenames cuts the
# whole path, so a long folder or list title used to push the title, the number or the end of the folder out.
PATH_MAX = 259
WORK_EXT = 43           # the longest working name: ".fdash-8338913039537558v.webm.part-Frag1234"
SFX_MAX = " (no audio 12)"


def len16(s):
    return len(s.encode("utf-16-le", "surrogatepass")) // 2


def cut_args(field, src, n, whole=False):
    """yt-dlp arguments: field = src, cut to n UTF-16 units. A text that fits stays as it is, minus one dot at its end
    (as --trim-filenames did, so earlier files keep their names); a cut one never ends in the middle of an emoji, or
    in a space or dot (Windows drops those). whole: set the field only when nothing has to be cut."""
    hi = r"\U00010000-\U0010ffff"
    u = f"(?:[{hi}]|[^{hi}]{{2}}|[^{hi}](?![^{hi}]))"
    fit = rf"{u}{{0,{n // 2 - 1}}}[^{hi}]?(?=\.\Z)|{u}{{1,{n // 2}}}(?<!\.)\Z"
    cut = rf"|{u}{{1,{n // 2}}}(?<![\s.\u200d])"
    return ["--parse-metadata", src + ":" + f"^(?P<{field}>{fit}{'' if whole else cut})"]


def out_args(o, folder, pl=False, sfx=""):
    """-o with every variable part limited by itself: folder, number, suffix and extension always survive.
    The one place where names are built, for reading a link (single videos) and for downloading (lists)."""
    room, lst = PATH_MAX - WORK_EXT - len16(sfx if pl else SFX_MAX) - len16(folder) - 1, 0
    if pl:
        room -= len("\\0001 - ")
        lst = min(110, max(16, room // 2))
    n = min(120, max(16, room - lst))
    k = o.get("tpl") if o.get("tpl") in TPL else "title"
    a = []
    if k == "chan":                                     # both do not fit: a long channel name leaves room for the title
        a += cut_args("sahab_chan", "%(channel,uploader|unknown)s", min(60, n * 6 // 10))
        a += cut_args("sahab_name", TPL[k].replace("%(channel,", "%(sahab_chan,channel,"), n)
    a += cut_args("sahab_name", TPL[k], n, whole=k == "chan")
    out = os.path.join(folder.replace("%", "%%"), "")
    if pl:
        a += cut_args("sahab_list", "%(playlist_title,playlist_id|playlist)s", lst)
        out += os.path.join(f"%(sahab_list,playlist_title,playlist_id|playlist).{lst}s", "%(playlist_index)02d - ")
    return ["-o", f"{out}%(sahab_name,title,id).{n}s{sfx}.%(ext)s"] + a


def lit_out(stem):
    """Known output path (no extension) -> -o template that yt-dlp must not expand again."""
    return stem.replace("%", "%%") + ".%(ext)s"


def build_args(o, folder, pl, order=None, archive=None, stem="", sfx=""):
    """stem: exact output path without extension (single jobs); sfx: file-name suffix (lists)."""
    kind = o.get("kind", "video")
    a = select_args(o) + ["--no-mtime", "--embed-metadata", "--embed-thumbnail",
                          "--embed-chapters", "--newline", "--no-colors", "--encoding", "utf-8"]
    if kind == "audio":
        a += ["-x", "--audio-format", "mp3", "--audio-quality", "0"]
    elif o.get("subs"):
        a += ["--embed-subs", "--compat-options", "no-keep-subs"]
    if o.get("sb"):
        a += ["--sponsorblock-remove", ",".join(o["sb"])]
    if not pl and clip_len(o):
        a += ["--download-sections", f"*{hms(parse_t(o['clipFrom']))}-{hms(parse_t(o['clipTo']))}"]
    if str(o.get("rate", "0")) not in ("", "0"):
        a += ["--limit-rate", f"{o['rate']}M"]
    r = "infinite" if o.get("retry") == "inf" else str(int(o.get("retry") or 10))
    a += ["--retries", r, "--fragment-retries", r]
    a += cookie_args(o)
    if pl:
        a = out_args(o, folder, True, sfx) + ["--yes-playlist", "--ignore-errors"] + a
        if order:
            asc = sorted(order)
            a += ["--playlist-items", items_arg(asc)]      # always: "the first 3" must not become the whole list
            if o.get("rev") and len(asc) > 1:
                a += ["--playlist-reverse"]
        if o.get("arch") and archive:
            a += ["--download-archive", archive]
    else:
        a = (["-o", lit_out(stem)] if stem else out_args(o, folder)) + ["--no-playlist"] + a
    return a


# ---------------------------------------------------------------- versions of the same video
def ver_sig(info, o, fids="", sfx=""):
    """[video, chosen options, formats really taken, list suffix] - tells two versions of one video apart."""
    kind = o.get("kind", "video")
    cut = [f"{parse_t(o.get('clipFrom'))}-{parse_t(o.get('clipTo'))}" if clip_len(o) else "",
           ",".join(sorted(o.get("sb") or [])), "subs" if sub_args(o) else ""]
    opts = [kind, "" if kind == "audio" else str(o.get("quality")), "" if kind == "mute" else str(o.get("tracks"))]
    vid = f"{(info.get('extractor_key') or info.get('ie_key') or '').lower()}:{info.get('id')}"
    return [vid, "|".join(opts + cut), "|".join([kind, fids] + cut) if fids else "", sfx]


def same_ver(a, b):
    return bool(a and b) and a[0] == b[0] and (a[1] == b[1] or bool(a[2]) and a[2] == b[2])


def side(f):
    """Quality number of a format: the smaller side (yt-dlp's `res`), 0 when unknown."""
    w, h = int(num(f.get("width"))), int(num(f.get("height")))
    return min(w, h) if w and h else (h or w)


def ver_tag(o, info=None):
    """Text for the file-name suffix: 'no audio' | 'audio' | 'clip' | '720p' | '' (unknown)."""
    kind = o.get("kind", "video")
    if kind != "video":
        return "no audio" if kind == "mute" else "audio"
    if clip_len(o):
        return "clip"
    if info is None:
        return f"{o.get('quality')}p"
    s = max([side(f) for f in info.get("requested_formats") or [info]], default=0)
    return f"{s}p" if s else ""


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


VRANK = [(r"h264|avc", 9), (r"vp0?8", 8), (r"mp4v|h263", 7), (r"theora", 6), (r"h265|hevc|hev1|hvc1|bytevc1", 4),
         (r"vp0?9", 3), (r"av0?1", 2)]             # yt-dlp's `vcodec:h264` order (unknown codec = 5)


def est_formats(info, o):
    """The formats that formats(o) would take, picked in Python (for the dialog estimate)."""
    q, kind, tr = int(o.get("quality") or 1080), o.get("kind", "video"), o.get("tracks", "aren")
    dur = num(info.get("duration"))
    fr = info.get("formats") or ([info] if info.get("url") else [])

    def has(f, k):
        return f.get(k) != "none"                   # missing codec = unknown: yt-dlp counts it as present
    bv = [f for f in fr if has(f, "vcodec") and not has(f, "acodec")]
    ba = [f for f in fr if has(f, "acodec") and not has(f, "vcodec")]
    b = [f for f in fr if has(f, "acodec") and has(f, "vcodec")]
    if not b and not (bv and ba):
        b = bv or ba                                # only one sort of formats: yt-dlp's `b` takes it
    known = [f for f in b if num(f.get("height")) > 0]

    def vkey(f):
        c, s = str(f.get("vcodec") or ""), side(f)
        rank = next((r for rx, r in VRANK if re.match(rx, c, re.I)), 5)
        return (rank, (2, s) if 0 < s <= q else (1, -s) if s else (0, 0),
                num(f.get("filesize") or f.get("filesize_approx")), num(f.get("tbr")), fr.index(f))

    def akey(f):
        return (bool(re.match("mp4a|aac", str(f.get("acodec") or ""))), num(f.get("language_preference")),
                num(f.get("quality")), fsize(f, dur), fr.index(f))      # equal: the later one is better

    def lim(p):
        return [f for f in p if 0 < side(f) <= q]

    def lang(k):
        c = [f for f in ba if str(f.get("language") or "").startswith(k)]
        return [max(c, key=akey)] if c else []
    if kind == "audio":
        p = (lang("ar") if tr in ("ar", "aren") else []) or ba
        return [max(p, key=akey)] if p else [max(b, key=vkey)] if b else []
    if kind == "mute":
        p = lim(bv) or bv or [f for f in lim(b) or known or b if has(f, "vcodec")]
        return [max(p, key=vkey)] if p else []
    dub = lang("ar") + lang("en") if tr == "aren" else lang("ar") if tr == "ar" else \
        [f for f in ba if tr == "all" and re.match("140(?!.*drc)", str(f.get("format_id")))]
    if dub and bv:
        return [max(lim(bv) or bv, key=vkey)] + dub
    one = [max(ba, key=akey)] if ba else []
    if one and lim(bv):
        return [max(lim(bv), key=vkey)] + one
    sd = [f for f in b if q <= 480 and f.get("format_id") == "sd" and not side(f)]
    if lim(b) or sd:
        return [max(lim(b) or sd, key=vkey)]
    if one and bv:
        return [max(bv, key=vkey)] + one
    return [max(known or b, key=vkey)] if b else []


def est_single(info, o):
    """Size from the real format list, 0 when the site gives nothing to calculate it from."""
    dur = num(info.get("duration"))
    got = est_formats(info, o)
    sizes = [fsize(f, dur) for f in got]
    if o.get("kind") == "audio" and got and dur:       # re-encoded to MP3 V0 (~220 kbps)
        total = max(sizes[0] if got[0].get("vcodec") == "none" else 0, dur * 220000 / 8)
    elif all(sizes) and got and not (o.get("kind") == "audio" and got[0].get("vcodec") != "none"):
        total = sum(sizes)
    else:
        return 0
    if clip_len(o) and dur:
        total *= min(clip_len(o) / dur, 1)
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


# ---------------------------------------------------------------- taskbar progress + keep-awake
TBPF_NOPROGRESS, TBPF_INDETERMINATE, TBPF_NORMAL, TBPF_ERROR, TBPF_PAUSED = 0, 1, 2, 4, 8
ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
CLSID_TaskbarList = "{56FDF344-FD6D-11d0-958A-006097C9A090}"
IID_ITaskbarList3 = "{ea1afb91-9e28-4b86-90e9-9e9f8a5eefaf}"   # ShObjIdl_core.h (...5eefaf)


class _GUID(ctypes.Structure):
    _fields_ = [("a", ctypes.c_ulong), ("b", ctypes.c_ushort), ("c", ctypes.c_ushort), ("d", ctypes.c_ubyte * 8)]


class Taskbar:
    """ITaskbarList3 progress through raw ctypes COM on its own thread (+ keep-awake while busy).
    set() only stores the wanted state; the thread applies the latest one at most 4 times a second.
    Every failure (no COM, no window yet, not Windows) is a silent no-op."""

    def __init__(self, title=TITLE):
        self.title = title
        self.ok = False            # COM object created
        self.hwnd = 0
        self.applied = None        # last (state, value) sent to the shell
        self.awake = False
        self.last_hr = None
        self._want = (TBPF_NOPROGRESS, 0, False)
        self._ev = threading.Event()
        self._stop = False
        self._fn = {}
        self._t = threading.Thread(target=self._loop, name="sahab-taskbar", daemon=True)
        self._t.start()

    def set(self, state, value=0, awake=False):
        self._want = (int(state), max(0, min(100, int(value or 0))), bool(awake))
        self._ev.set()

    def stop(self):
        self._stop = True
        self.set(TBPF_NOPROGRESS, 0, False)

    def _com(self):
        try:
            ole32 = ctypes.windll.ole32
            ole32.CoInitialize(None)
            clsid, iid = _GUID(), _GUID()
            ole32.CLSIDFromString(ctypes.c_wchar_p(CLSID_TaskbarList), ctypes.byref(clsid))
            ole32.CLSIDFromString(ctypes.c_wchar_p(IID_ITaskbarList3), ctypes.byref(iid))
            p = ctypes.c_void_p()
            hr = ole32.CoCreateInstance(ctypes.byref(clsid), None, 1, ctypes.byref(iid), ctypes.byref(p))
            if hr != 0 or not p.value:
                return
            vt = ctypes.cast(p, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
            HWND = ctypes.c_void_p

            def meth(i, *argt):
                return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argt)(vt[i])
            self._p = p
            self._fn = {"init": meth(3), "value": meth(9, HWND, ctypes.c_ulonglong, ctypes.c_ulonglong),
                        "state": meth(10, HWND, ctypes.c_int)}
            self.last_hr = self._fn["init"](p)
            self.ok = True
        except Exception:
            self.ok = False

    def _find(self):
        try:
            u = getattr(self, "_u32", None)
            if u is None:                               # private handle: don't touch windll.user32 restypes
                u = self._u32 = ctypes.WinDLL("user32")
                u.FindWindowW.restype = ctypes.c_void_p
                u.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
                u.IsWindow.argtypes = [ctypes.c_void_p]
            if self.hwnd and u.IsWindow(self.hwnd):
                return self.hwnd
            self.hwnd = u.FindWindowW(None, self.title) or 0
        except Exception:
            self.hwnd = 0
        return self.hwnd

    def _awake(self, on):
        if on == self.awake:
            return
        try:
            self.es_ret = ctypes.windll.kernel32.SetThreadExecutionState(
                ctypes.c_uint((ES_CONTINUOUS | ES_SYSTEM_REQUIRED) if on else ES_CONTINUOUS))
            self.awake = on
        except Exception:
            pass

    def _dbg(self, msg):
        p = os.environ.get("SAHAB_TB_LOG")            # test hook: the windowed exe has no stderr
        if p:
            try:
                with open(p, "a", encoding="utf-8") as f:
                    f.write("%.2f %s\n" % (time.time(), msg))
            except Exception:
                pass

    def apply(self):
        """Send the wanted state now (called on the taskbar thread)."""
        state, value, awake = self._want
        was = self.awake
        self._awake(awake)
        if self.awake != was:
            self._dbg("awake=%d es_ret=0x%x" % (self.awake, (getattr(self, "es_ret", 0) or 0) & 0xFFFFFFFF))
        if not self.ok:
            return
        h = self._find()
        if not h or self.applied == (h, state, value):
            return
        try:
            hr = self._fn["state"](self._p, ctypes.c_void_p(h), state)
            if state in (TBPF_NORMAL, TBPF_PAUSED, TBPF_ERROR):
                hr = self._fn["value"](self._p, ctypes.c_void_p(h), value, 100) or hr
            self.last_hr = hr
            self.applied = (h, state, value)
            self._dbg("state=%d value=%d hr=%d" % (state, value, hr or 0))
        except Exception as e:
            self._dbg("EXC %r" % e)

    def _loop(self):
        self._com()
        self._dbg("com ok=%s init_hr=%s" % (self.ok, self.last_hr))
        while True:
            self._ev.wait()
            self._ev.clear()
            self.apply()
            if self._stop:
                self._awake(False)
                return
            time.sleep(0.25)                 # <= 4 updates per second


# ---------------------------------------------------------------- single instance + sahab:// protocol
_MUTEX_H = None


def first_instance(name=MUTEX):
    """True when this is the only running Sahab (named mutex). Non-Windows -> True."""
    global _MUTEX_H
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.restype = ctypes.c_void_p
        _MUTEX_H = k.CreateMutexW(None, False, ctypes.c_wchar_p(name))
        return ctypes.get_last_error() != 183          # ERROR_ALREADY_EXISTS
    except Exception:
        return True


def ipc_file(data_dir):
    return os.path.join(data_dir, "ipc.port")


def ipc_send(argv, data_dir, timeout=3):
    """Hand argv to the running instance -> True when it acknowledged."""
    try:
        with open(ipc_file(data_dir), encoding="utf-8") as f:
            port, token = (f.read().split() + [""])[:2]
        with socket.create_connection(("127.0.0.1", int(port)), timeout=timeout) as s:
            s.sendall(json.dumps({"argv": list(argv), "token": token}).encode("utf-8"))
            s.shutdown(socket.SHUT_WR)
            return s.recv(16).startswith(b"ok")
    except Exception:
        return False


def proto_key():
    return os.environ.get("SAHAB_PROTO_KEY") or r"Software\Classes\sahab"   # env: test hook


def proto_command():
    if FROZEN:
        return f'"{sys.executable}" "%1"', f'"{sys.executable}",0'
    return f'"{sys.executable}" "{os.path.abspath(__file__)}" "%1"', f'"{sys.executable}",0'


def register_protocol_hkcu():
    """Write HKCU\\Software\\Classes\\sahab -> 'written' | 'same' | 'off' (not frozen) | 'error'."""
    if not (FROZEN or os.environ.get("SAHAB_REGISTER") == "1"):
        return "off"
    try:
        import winreg
        root = proto_key()
        cmd, icon = proto_command()
        want = [(root, "", "URL:Sahab Protocol"), (root, "URL Protocol", ""),
                (root + r"\DefaultIcon", "", icon), (root + r"\shell\open\command", "", cmd)]

        def cur(path, name):
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
                    return winreg.QueryValueEx(k, name)[0]
            except OSError:
                return None
        if all(cur(p, n) == v for p, n, v in want):
            return "same"
        for p, n, v in want:
            with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, p, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, n, 0, winreg.REG_SZ, v)
        return "written"
    except Exception:
        return "error"


# ---------------------------------------------------------------- API
class Api:
    def __init__(self):
        self._w = None
        self._tray = None
        self._tb = None                 # Taskbar (created by main)
        self._quit = False
        self._batch_done = False
        self._ready = False             # init() was called by the UI
        self._external = []             # links from argv / protocol / second instance (until the UI reads them)
        self._err_until = 0             # taskbar red flash after a failure
        self._ticker = None
        self._ipc = None
        self._lock = threading.RLock()
        self._spath = settings_path()
        self._dir = os.path.dirname(self._spath)
        self._archive = os.path.join(self._dir, "archive.txt")
        self._hpath = os.path.join(self._dir, "history.json")
        raw = None
        try:
            with open(self._spath, encoding="utf-8") as f:
                raw = json.load(f)
            self._cfg = {**DEFAULTS, **raw}
        except Exception:
            self._cfg = dict(DEFAULTS)
        if isinstance(raw, dict) and raw and "first_run" not in raw:
            self._cfg["first_run"] = False          # upgrader from <= 2.1: no welcome screen
        if not self._cfg.get("folder"):
            self._cfg["folder"] = default_folder()
        self._jobs, self._rt, self._probes, self._probe_meta = {}, {}, {}, {}
        self._cfg["history"] = [h for h in self._cfg.get("history", []) if "o" in h]  # drop pre-v2 entries
        for h in self._cfg.get("history", []):
            for k, v in JOB_NEW.items():
                h.setdefault(k, v)
            self._jobs[h["id"]] = h
            self._rt[h["id"]] = {"log": [], "cancel": False, "pause": False, "proc": None, "last": 0}
        self._order = [h["id"] for h in self._cfg.get("history", [])]
        self._hist = self._hist_load()

    # ---- history store (history.json, separate from the queue)
    def _hist_load(self):
        try:
            with open(self._hpath, encoding="utf-8") as f:
                h = json.load(f)
            return [x for x in h if isinstance(x, dict) and x.get("id")] if isinstance(h, list) else []
        except FileNotFoundError:
            pass
        except Exception:
            return []
        # first 2.2 start: seed from the finished jobs kept in settings.json
        self._hist = []
        for j in self._cfg.get("history", []):
            if j.get("status") in ("done", "error"):
                self._hist.append(self._hist_entry(j, j.get("ts")))
        self._hist_save()
        return self._hist

    def _hist_save(self):
        try:
            tmp = self._hpath + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self._hist[-HIST_MAX:], f, ensure_ascii=False, indent=0)
            os.replace(tmp, self._hpath)
        except Exception:
            pass

    @staticmethod
    def _hist_entry(j, ts=None):
        return {"id": j["id"], "url": j.get("url", ""), "title": j.get("title") or "",
                "site": j.get("site") or site_of(j.get("url", ""))[0],
                "site_name": j.get("site_name") or site_of(j.get("url", ""))[1],
                "channel": j.get("channel") or "", "path": j.get("path") or "", "is_dir": bool(j.get("is_dir")),
                "size": j.get("size") or 0, "kind": (j.get("o") or {}).get("kind", "video"),
                "status": j.get("status"), "error": j.get("error") or "", "err_code": j.get("err_code") or "",
                "ts": int(ts or time.time()), "thumb": j.get("thumb") or "", "sig": j.get("sig")}

    def _hist_add(self, j):
        if j.get("status") not in ("done", "error"):
            return
        with self._lock:
            self._hist = [h for h in self._hist if h["id"] != j["id"]]   # a retried job replaces its entry
            self._hist.append(self._hist_entry(j))
            del self._hist[:-HIST_MAX]
            self._hist_save()

    # ---- persistence / push
    def _save(self):
        with self._lock:
            self._save_locked()

    def _save_locked(self):
        fin = set([i for i in self._order if i in self._jobs and self._jobs[i]["status"] in FINAL][-100:])
        hist = [self._jobs[i] for i in self._order
                if i in self._jobs and (i in fin or self._jobs[i]["status"] == "scheduled")]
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
        self._tb_update()
        rt = self._rt[j["id"]]
        now = time.time()
        if not force and now - rt["last"] < 0.25:
            return
        rt["last"] = now
        self._js("onJob", j)

    def _tb_state(self):
        """(state, value, keep_awake) for the taskbar button from the current jobs."""
        js = list(self._jobs.values())
        run = [j for j in js if j["status"] in RUNNING]
        busy = bool(run) or any(j["status"] == "queued" for j in js)
        if time.time() < self._err_until:
            return TBPF_ERROR, 100, busy
        act = [j for j in run if j["status"] != "fetching"]
        if act:
            return TBPF_NORMAL, sum(num(j.get("pct")) for j in run) / len(run), True
        if busy:
            return TBPF_INDETERMINATE, 0, True
        paused = [j for j in js if j["status"] == "paused"]
        if paused:
            return TBPF_PAUSED, sum(num(j.get("pct")) for j in paused) / len(paused), False
        return TBPF_NOPROGRESS, 0, False

    def _tb_update(self):
        if self._tb:
            try:
                self._tb.set(*self._tb_state())
            except Exception:
                pass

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
        self._ready = True
        ext, self._external = self._external, []
        return {"cfg": {k: v for k, v in self._cfg.items() if k != "history"},
                "sysLang": system_lang(),
                "jobs": [self._jobs[i] for i in self._order if i in self._jobs],
                "version": self.version(),
                "tools": bool(tool("yt-dlp") and tool("ffmpeg")),
                "app_version": APP_VERSION,
                "external": ext,
                "data_dir": self._dir}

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
                if k not in ("history", "last_check") and k in cfg:   # last_check is backend-managed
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
    def _json_cmd(self, cmd, rt=None, info=None):
        """Run a yt-dlp -J/-j command -> parsed JSON; None when cancelled/paused; RuntimeError(yt-dlp error).
        info: saved metadata for `--load-info-json -` (through stdin: it may carry cookies, so it never
        touches the disk)."""
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL if info is None else subprocess.PIPE, creationflags=NOWIN)
        if rt is not None:
            rt["proc"] = p
        out, _ = p.communicate(None if info is None else json.dumps(info).encode("ascii"), timeout=180)
        text = out.decode("utf-8", "replace")
        if rt is not None and (rt["cancel"] or rt.get("pause")):
            return None
        start = text.find("{")
        if p.returncode != 0 or start < 0:
            errs = [l for l in text.splitlines() if l.startswith("ERROR")]
            raise RuntimeError(re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", errs[-1]) if errs
                               else "Could not read the link")
        return json.loads(text[start:])

    def _json_imp(self, mk, url, rt=None, imp=False, j=None):
        """mk(imp) -> command. One automatic retry with --impersonate chrome. Returns (info, imp_used);
        j (optional job) gets imp=True as soon as the retry is attempted."""
        try:
            return self._json_cmd(mk(imp), rt), imp
        except RuntimeError as e:
            if imp or (rt is not None and (rt["cancel"] or rt.get("pause"))) or not want_imp(str(e), site_of(url)[0]):
                raise
            if rt is not None:
                self._log(rt, "[sahab] retrying with --impersonate chrome")
            if j is not None:
                j["imp"] = True
            try:
                return self._json_cmd(mk(True), rt), True
            except RuntimeError as e2:
                raise RuntimeError(imp_result(str(e), str(e2))) from None

    def _info(self, url, o, rt=None, imp=False, j=None):
        """-J --flat-playlist (lists, IG posts that may be carousels) -> (info, imp_used)."""
        y = tool("yt-dlp")
        if not y:
            raise RuntimeError("yt-dlp not found")
        pl = want_pl(url, o) or ig_post(url)

        def mk(im):
            return [y, "--no-warnings", "--encoding", "utf-8", "-J", "--flat-playlist",
                    "--yes-playlist" if pl else "--no-playlist"] + sub_args(o) + cookie_args(o) \
                + (IMP_ARGS if im else []) + [url]
        return self._json_imp(mk, url, rt, imp, j)

    @staticmethod
    def _meta(o):
        """When and how metadata was read (decides whether its media links may be reused)."""
        return {"ts": time.time(), "cookies": o.get("cookies", "none"), "subs": bool(sub_args(o))}

    @staticmethod
    def _info_ok(j, rt):
        """May this single job use its saved metadata instead of reading the link again?"""
        i, m, o = rt.get("info"), rt.get("meta") or {}, j["o"]
        if not i or j["pl"] or i.get("_type", "video") != "video" or not (i.get("formats") or i.get("url")):
            return False
        if not 0 <= time.time() - m.get("ts", 0) < INFO_TTL or m.get("cookies") != o.get("cookies", "none"):
            return False
        if i.get("is_live") or i.get("live_status") in ("is_live", "is_upcoming", "post_live"):
            return False                                # live links/fragments change all the time
        if any(not isinstance(f.get("fragments") or [], list) for f in i.get("formats") or []):
            return False                                # fragments were a generator: not in the JSON
        # most sites list subtitles only when asked for them; YouTube always does
        return bool(not sub_args(o) or m.get("subs") or i.get("subtitles") or i.get("extractor_key") == "Youtube")

    def probe(self, url, o):
        """Metadata for the confirm dialog (no download)."""
        o = self._opts(o)
        try:
            info, imp = self._info(url, o)
        except Exception as e:
            return {"error": str(e), "err_code": err_code(str(e), o), "login": needs_login(str(e), o)}
        pid = uuid.uuid4().hex[:8]
        self._probes[pid] = info
        self._probe_meta[pid] = {**self._meta(o), "imp": imp, "url": url}
        for k in list(self._probes)[:-6]:
            self._probes.pop(k, None)
            self._probe_meta.pop(k, None)
        arch = self._archived()
        if info.get("_type") == "playlist":
            ents = [e for e in info.get("entries") or [] if e]
            items = [{"n": i + 1, "id": e.get("id"), "title": e.get("title") or "",
                      "dur": int(num(e.get("duration"))),
                      "archived": f"{(e.get('ie_key') or info.get('extractor_key') or 'youtube').lower()} {e.get('id')}" in arch}
                     for i, e in enumerate(ents)]
            car = ig_post(url)
            if car:                                          # tell the items of a post apart in the dialog
                for it, e in zip(items, ents):
                    it["thumb"] = ent_thumb(e, {})
            return {"pid": pid, "pl": True, "title": info.get("title") or url,
                    "channel": info.get("uploader") or info.get("channel") or "",
                    "thumb": ent_thumb(ents[0] if ents else None, info),
                    "items": items, "count": len(items), "carousel": car, "imp": imp}
        return {"pid": pid, "pl": False, "title": info.get("title") or url,
                "channel": info.get("uploader") or info.get("channel") or "",
                "thumb": info.get("thumbnail") or "", "duration": int(num(info.get("duration"))),
                "chapters": len(info.get("chapters") or []), "live": bool(info.get("is_live")), "imp": imp}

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
    def add(self, urls, o, pid=None, sel=None, at=None):
        ids = []
        o = self._opts(o)
        now = time.time()
        at = int(num(at)) if at else 0
        sched = at > now
        pinfo = self._probes.get(pid) or {}
        pmeta = self._probe_meta.get(pid) or {}
        with self._lock:
            for u in urls:
                jid = uuid.uuid4().hex[:10]
                plp = pinfo.get("_type") == "playlist"
                pl = want_pl(u, o) or plp or (not pinfo and ig_post(u))
                sk, sn = site_of(u)
                j = {"id": jid, "url": u, "o": dict(o), "pl": pl, "sel": sel if pl else None,
                     "site": sk, "site_name": sn, "login": False,
                     "folder": o["folder"], "status": "scheduled" if sched else "queued", "title": "", "thumb": "",
                     "channel": "", "duration": 0, "pct": 0, "speed": 0, "eta": 0, "idx": 0,
                     "total": 0, "item": "", "path": "", "is_dir": False, "size": 0, "est": 0,
                     "chapters": 0, "error": "", "failed": 0, "ts": int(now),
                     "err_code": "", "imp": bool(pmeta.get("imp")), "at": at if sched else 0,
                     "carousel": bool(plp and ig_post(u)), "stem": "", "sig": None}
                self._jobs[jid] = j
                self._order.append(jid)
                self._rt[jid] = {"log": [], "cancel": False, "pause": False, "proc": None,
                                 "last": 0}
                if pinfo and u == pmeta.get("url") and (plp or not sched):   # a scheduled video needs fresh links
                    self._rt[jid].update(info=pinfo, meta=pmeta)
                ids.append(jid)
                self._push(j, True)
            if sched:
                self._save()
        self._pump()
        return ids

    def cancel(self, jid):
        j, rt = self._jobs.get(jid), self._rt.get(jid)
        if not j or j["status"] in FINAL:
            return
        rt["cancel"] = True
        if j["status"] in ("queued", "paused", "scheduled"):
            j["status"] = "cancelled"
            rt["started"] = False
            self._push(j, True)
            self._save()
        else:
            self._kill(rt)

    def start_now(self, jid):
        """Start a scheduled job immediately."""
        with self._lock:
            j = self._jobs.get(jid)
            if not j or j["status"] != "scheduled":
                return False
            j["status"], j["at"] = "queued", 0
            self._rt[jid].update(cancel=False, pause=False, started=False)
            self._push(j, True)
            self._save()
        self._pump()
        return True

    def reschedule(self, jid, at):
        """Move a scheduled (or not yet started queued) job to another time; a past time starts it now."""
        with self._lock:
            j, rt = self._jobs.get(jid), self._rt.get(jid)
            if not j or not (j["status"] == "scheduled" or (j["status"] == "queued" and not rt.get("started"))):
                return False
            at = int(num(at))
            if at > time.time():
                j["status"], j["at"] = "scheduled", at
            else:
                j["status"], j["at"] = "queued", 0
            self._push(j, True)
            self._save()
        self._pump()
        return True

    def _tick(self):
        """Move due scheduled jobs to the queue (ticker thread, every 2 s; also once at start)."""
        now, due = time.time(), []
        with self._lock:
            for i in self._order:
                j = self._jobs.get(i)
                if j and j["status"] == "scheduled" and num(j.get("at")) <= now:
                    j["status"], j["at"] = "queued", 0
                    self._rt[i].update(cancel=False, pause=False, started=False)
                    due.append(j)
            for j in due:
                self._push(j, True)
            if due:
                self._save()
        if due:
            self._pump()
        self._tb_update()
        return len(due)

    def _start_ticker(self, every=2.0):
        def loop():
            while not self._quit:
                try:
                    self._tick()
                except Exception:
                    pass
                time.sleep(every)
        self._tick()
        self._ticker = threading.Thread(target=loop, name="sahab-ticker", daemon=True)
        self._ticker.start()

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
        if j["status"] == "error" and not j["pl"]:
            rt.pop("info", None)                        # read the link again: its links may be the problem
        j.update(status="queued", pct=0, speed=0, eta=0, error="", idx=0, failed=0, login=False, err_code="", at=0)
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

    # ---- history page
    def history(self, q="", site="", status=""):
        q, site, status = (q or "").strip().lower(), (site or "").strip(), (status or "").strip()
        st = {"done": ("done",), "failed": ("error",), "error": ("error",)}.get(status)
        with self._lock:
            allh = list(reversed(self._hist))
        # chip counts follow the search text + status filter, but NOT the site filter itself,
        # so the other site chips stay visible with the number of rows they would show
        sites, items = {}, []
        for h in allh:
            k = h.get("site") or "web"
            if st and h.get("status") not in st:
                continue
            if q and q not in " ".join(str(h.get(f) or "") for f in ("title", "url", "channel", "site_name")).lower():
                continue
            s = sites.setdefault(k, {"k": k, "n": h.get("site_name") or k, "c": 0})
            s["c"] += 1
            if site and k != site:
                continue
            p = h.get("path") or ""
            items.append({**h, "exists": bool(p) and os.path.exists(p)})
        if site and site not in sites:  # keep the selected chip visible (count 0) so it can be cleared
            n = next((h.get("site_name") for h in allh if (h.get("site") or "web") == site and h.get("site_name")), site)
            sites[site] = {"k": site, "n": n, "c": 0}
        return {"items": items, "sites": sorted(sites.values(), key=lambda s: -s["c"]), "total": len(allh)}

    def _hist_get(self, hid):
        with self._lock:
            return next((h for h in self._hist if h["id"] == hid), None)

    def history_open(self, hid, reveal=False):
        h = self._hist_get(hid)
        if not h:
            return False
        p = h.get("path") or ""
        try:
            if reveal and os.path.isfile(p):
                subprocess.Popen(["explorer", "/select,", os.path.normpath(p)])
            elif p and os.path.exists(p):
                os.startfile(p if not reveal or os.path.isdir(p) else os.path.dirname(p))
            elif reveal and p and os.path.isdir(os.path.dirname(p)):
                os.startfile(os.path.dirname(p))
            else:
                return False
            return True
        except Exception as e:
            self._toast(str(e), "error")
            return False

    def history_remove(self, hid):
        with self._lock:
            n = len(self._hist)
            self._hist = [h for h in self._hist if h["id"] != hid]
            if len(self._hist) == n:
                return False
            self._hist_save()
        return True

    def history_clear(self):
        with self._lock:
            self._hist = []
            self._hist_save()
        return True

    # ---- links / extension / protocol / app update
    def open_url(self, url):
        """Open an https link in the default browser (anything else is refused)."""
        try:
            if urllib.parse.urlparse(str(url or "")).scheme.lower() != "https":
                return False
            try:
                os.startfile(url)
            except Exception:
                import webbrowser
                webbrowser.open(url)
            return True
        except Exception:
            return False

    def open_extension_dir(self):
        d = os.path.join(BASE, "extension")
        if not os.path.isdir(d):
            return False
        try:
            os.startfile(d)
            return True
        except Exception:
            return False

    def register_protocol(self):
        return register_protocol_hkcu() in ("written", "same")

    def check_app_update(self, force=False):
        """Newest Sahab release on GitHub -> {current, latest, newer, url, notes} | {skipped} | {error}."""
        now = int(time.time())
        if not force and (not self._cfg.get("upd_check", True) or now - int(num(self._cfg.get("last_check"))) < 86400):
            return {"skipped": True}
        src = os.environ.get("SAHAB_UPDATE_URL") or GH_LATEST
        try:
            req = urllib.request.Request(src, headers={"User-Agent": f"Sahab/{APP_VERSION}",
                                                       "Accept": "application/vnd.github+json"})
            with urllib.request.urlopen(req, timeout=6) as r:
                d = json.loads(r.read(1_000_000).decode("utf-8", "replace"))
        except Exception as e:
            return {"error": str(e) or e.__class__.__name__}
        finally:
            with self._lock:
                self._cfg["last_check"] = now
                self._save()
        if not isinstance(d, dict):
            return {"error": "bad response"}
        latest = str(d.get("tag_name") or d.get("latest") or d.get("name") or "").strip().lstrip("vV")
        if not latest:
            return {"error": "no version in response"}
        url = d.get("html_url") or d.get("url") or GH_RELEASES
        if not str(url).startswith("https://"):
            url = GH_RELEASES
        return {"current": APP_VERSION, "latest": latest, "newer": ver_tuple(latest) > ver_tuple(APP_VERSION),
                "url": url, "notes": str(d.get("body") or d.get("notes") or "")[:4000]}

    def _bg_update_check(self):
        """Startup check (respects upd_check + the 24 h throttle) -> onAppUpdate when newer and not skipped."""
        r = self.check_app_update(False)
        if r.get("newer") and r.get("latest") != str(self._cfg.get("skip_ver") or ""):
            self._js("onAppUpdate", r)
        return r

    def _external_in(self, argv):
        """Links from argv / protocol / second instance -> onExternal (or init().external before the UI is up)."""
        urls = ext_urls(argv)
        if not urls:
            return []
        if self._ready and self._w:
            self._js("onExternal", {"urls": urls})
        else:
            self._external += [u for u in urls if u not in self._external]
        return urls

    def _ipc_listen(self):
        """First instance: listen on 127.0.0.1:<free port>, write <data_dir>/ipc.port. Returns the port."""
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.bind(("127.0.0.1", 0))
        srv.listen(5)
        port = srv.getsockname()[1]
        token = uuid.uuid4().hex
        try:
            with open(ipc_file(self._dir), "w", encoding="utf-8") as f:
                f.write(f"{port} {token}")
        except Exception:
            pass
        self._ipc = srv
        self._ipc_port = port

        def serve():
            while not self._quit:
                try:
                    c, _ = srv.accept()
                except Exception:
                    return
                try:
                    c.settimeout(5)
                    buf = b""
                    while len(buf) < 65536:
                        b = c.recv(4096)
                        if not b:
                            break
                        buf += b
                    msg = json.loads(buf.decode("utf-8", "replace") or "{}")
                    if msg.get("token") != token:
                        c.sendall(b"no")
                        continue
                    c.sendall(b"ok")
                    self.show_window()
                    self._external_in(msg.get("argv") or [])
                except Exception:
                    pass
                finally:
                    try:
                        c.close()
                    except Exception:
                        pass
        threading.Thread(target=serve, name="sahab-ipc", daemon=True).start()
        return port

    def _ipc_close(self):
        port = getattr(self, "_ipc_port", None)
        try:
            if self._ipc:
                self._ipc.close()
        except Exception:
            pass
        try:
            with open(ipc_file(self._dir), encoding="utf-8") as f:
                mine = bool(port) and f.read().split()[0] == str(port)
        except Exception:
            mine = False
        if mine:
            try:
                os.remove(ipc_file(self._dir))
            except Exception:
                pass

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
        self._quit = True
        for jid, rt in self._rt.items():
            if self._jobs.get(jid, {}).get("status") == "scheduled":
                continue                                    # scheduled jobs survive the restart
            rt["cancel"] = True
            self._kill(rt)
        for j in self._jobs.values():
            if j["status"] not in FINAL and j["status"] != "scheduled":
                j["status"] = "cancelled"
        self._save()
        try:
            if self._tb:
                self._tb.stop()
        except Exception:
            pass
        self._ipc_close()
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

    def _popen(self, rt, cmd, info=None):
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL if info is None else subprocess.PIPE, creationflags=NOWIN)
        rt["proc"] = p
        if info is not None:
            def feed():
                try:
                    with p.stdin as f:
                        f.write(json.dumps(info).encode("ascii"))
                except (OSError, ValueError):
                    pass                                # killed (pause/cancel) before it read everything
            threading.Thread(target=feed, daemon=True).start()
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
        if rt["pause"] and not rt["cancel"]:
            j["status"], j["error"] = "paused", ""
        elif rt["cancel"]:
            j["status"], j["error"] = "cancelled", ""
        if j["status"] == "error":
            j["login"] = needs_login(j["error"], j["o"])
            j["err_code"] = err_code(j["error"], j["o"])
            self._err_until = time.time() + 4
            t = threading.Timer(4.2, self._tb_update)
            t.daemon = True
            t.start()
        else:
            j["err_code"] = ""
        j["speed"] = j["eta"] = 0
        rt["started"] = False
        rt["proc"] = None
        if j["status"] in FINAL:
            rt.pop("final", None)
            if j["status"] == "done":
                rt.pop("info", None)
        self._push(j, True)
        self._save()
        self._hist_add(j)
        if j["status"] == "done":
            self._after_job(j)
        self._pump()
        self._maybe_drain()

    def _fetch(self, j, rt):
        o = j["o"]
        if j["pl"]:
            info = rt.get("info")
            if info is None:
                meta = self._meta(o)
                info, j["imp"] = self._info(j["url"], o, rt, j.get("imp", False), j)
                rt.update(info=info, meta=meta)
            if info is None or rt["cancel"] or rt["pause"]:
                return
            if info.get("_type") == "playlist":
                ents = [e for e in info.get("entries") or [] if e]
                n = len(ents)
                if not n:
                    raise RuntimeError("Playlist is empty or private")
                j["carousel"] = ig_post(j["url"])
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
                self._list_name(j, info, order)
                self._push(j, True)
                return
            # queued as a list (IG post) but yt-dlp returned one video -> single-video path
            j["pl"], j["sel"], j["carousel"], j["total"] = False, None, False, 0
            rt.pop("order", None)
            rt.pop("entries", None)
        y = tool("yt-dlp")
        if not y:
            raise RuntimeError("yt-dlp not found")
        # same -o/-f as the download, so `_filename` and the formats are the ones it will really use
        base = [y, "--no-warnings", "--encoding", "utf-8", "-j", "--no-playlist"] + out_args(o, j["folder"]) + select_args(o)
        info = None
        if self._info_ok(j, rt):
            try:                                        # choose from the metadata that was already read
                # without webpage_url yt-dlp cannot go online by itself when the saved data does not fit
                info = self._json_cmd(base + cookie_args(o) + (IMP_ARGS if j.get("imp") else [])
                                      + ["--load-info-json", "-"], rt,
                                      {k: v for k, v in rt["info"].items() if k != "webpage_url"})
            except RuntimeError as e:
                self._log(rt, f"[sahab] saved link data not usable ({e}), reading the link again")
            if rt["cancel"] or rt["pause"]:
                return
        if info is None:
            rt.pop("info", None)

            def mk(im):
                return base + cookie_args(o) + (IMP_ARGS if im else []) + [j["url"]]
            meta = self._meta(o)
            info, j["imp"] = self._json_imp(mk, j["url"], rt, j.get("imp", False), j)
            if info is None or rt["cancel"] or rt["pause"]:
                return
            rt.update(info=info, meta=meta)
        j["title"] = info.get("title") or j["url"]
        j["channel"] = info.get("uploader") or info.get("channel") or ""
        j["thumb"] = info.get("thumbnail") or ""
        j["duration"] = int(num(info.get("duration")))
        j["chapters"] = len(info.get("chapters") or [])
        self._pick_name(j, rt, info)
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

    # ---- output names: another version of a video goes beside the old file, never over/instead of it
    def _versions(self, j):
        """(sig, path, url, is_dir, status|'busy') of every known output except this job's own."""
        for x in list(self._jobs.values()):
            if x is not j and x.get("sig"):
                busy = x["status"] not in FINAL
                p = (self._rt.get(x["id"]) or {}).get("final") if busy else x.get("path")
                yield x["sig"], p or "", x["url"], x["pl"], "busy" if busy else x["status"]
        for h in list(self._hist):
            if h["id"] != j["id"]:
                yield h.get("sig"), h.get("path") or "", h.get("url"), bool(h.get("is_dir")), h.get("status")

    def _list_name(self, j, info, order):
        """Lists: the new files get a suffix when files of another version of the same list are in their way."""
        with self._lock:
            if j.get("sig"):
                return                                  # resumed / retried: keep the names
            sig, o, key = ver_sig(info, j["o"]), j["o"], os.path.normcase
            audio, ents = o.get("kind") == "audio", [e for e in info.get("entries") or [] if e]
            done = self._archived() if o.get("arch") else set()
            nums = {f"{i:02d}" for i in order if f"{(ents[i - 1].get('ie_key') or info.get('extractor_key') or '').lower()}"
                    f" {ents[i - 1].get('id')}" not in done}    # archived items are skipped by yt-dlp anyway

            def in_way(s, d, st):
                # mp3 beside mp4 is no clash, except where the mp3 may be made from (and replace) the video file
                if (s[1].split("|")[0] == "audio") != audio and not (audio and not sig[0].startswith("youtube")):
                    return False
                if st == "busy":
                    return True
                try:
                    return any(f.split(" - ")[0] in nums and not SIDE_RX.search(f) for f in os.listdir(d))
                except OSError:
                    return False
            old = [(v[0], v[1], v[4]) for v in self._versions(j) if v[0] and v[0][0] == sig[0] and v[3]
                   and (v[4] == "busy" or v[1] and
                        key(os.path.dirname(v[1])) == key(os.path.normpath(j["folder"])))]
            mine = next((v[0] for v in old if same_ver(v[0], sig)), None)
            if mine:
                sig[3] = mine[3]
            elif any(in_way(*v) for v in old):
                tag, used, n = ver_tag(o), {v[0][3] for v in old}, 1
                sig[3] = f" ({tag})"
                while sig[3] in used:
                    n += 1
                    sig[3] = f" ({tag} {n})"
            j["sig"] = sig

    def _pick_name(self, j, rt, info):
        """Single videos: fix the output path (j['stem'], no extension) once, so pause/resume and retries keep it."""
        name = info.get("_filename") or info.get("filename") or ""
        if not name:
            return
        base, ext = os.path.splitext(name)
        # yt-dlp expands $VARS inside -o; a title that contains a real one must stay text
        base = re.sub(r"\$(?=\{?(\w+))", lambda m: "\uff04" if m.group(1) in os.environ else "$", base)
        fin = ".mp3" if j["o"].get("kind") == "audio" else ext
        fids = "+".join(str(f.get("format_id")) for f in info.get("requested_formats") or [info])
        sig, key = ver_sig(info, j["o"], fids), os.path.normcase
        with self._lock:
            known, busy, parts = {}, set(), set()
            for s, p, u, is_dir, st in self._versions(j):
                if is_dir:
                    continue
                if st == "busy":
                    busy.add(key(p))
                elif p and (st == "done" or s):
                    known.setdefault(key(p), (s, u))
            for x in list(self._jobs.values()):         # unfinished files that belong to this very version
                if x.get("stem") and same_ver(x.get("sig"), sig):
                    parts.add(key(x["stem"]))

            def mine(p):
                return same_ver((known.get(key(p)) or (None,))[0], sig)

            def free(stem):
                p = stem + fin
                if key(p) in busy:
                    return False
                if os.path.isfile(p):
                    return mine(p)
                if fin != ext and os.path.isfile(stem + ext):
                    return False                        # yt-dlp would turn that older file into the mp3 and delete it
                return key(stem) in parts or not os.path.isfile(stem + ext + ".part")
            old = j.get("stem")
            if old and key(old + fin) not in busy and (key(old + fin) not in known or mine(old + fin)):
                stem = old                              # resume / retry
            else:
                stem = next((os.path.splitext(p)[0] for p in known
                             if p.startswith(key(base)) and p.endswith(key(fin)) and os.sep not in p[len(base):]
                             and mine(p) and p not in busy and os.path.isfile(p)), "")
                if stem:                                # downloaded before in this version: same file again
                    stem = base + stem[len(base):]
                elif free(base):
                    stem = base
                else:
                    s, u = known.get(key(base + fin)) or (None, j["url"])
                    other = s[0] != sig[0] if s else u != j["url"]      # another video that has the same title
                    tag = "" if other else ver_tag(j["o"], info)
                    names = [f" ({tag})"] if tag else []
                    names += [f" ({tag} {n})" if tag else f" ({n})" for n in range(2, 1000)]
                    stem = next((base + x for x in names if free(base + x)), base)
            j["stem"], j["sig"] = stem, sig
            rt["final"] = rt["path"] = stem + fin

    def _download(self, j, rt):
        saved = self._info_ok(j, rt)
        err = self._dl_once(j, rt, rt["info"] if saved else None)
        if err and saved:
            rt.pop("info", None)
        # yt-dlp may already have gone back to the link by itself (rt["reread"]): once is enough
        if err and saved and not rt["reread"] and not rt["cancel"] and not rt["pause"] \
                and err_code(err) not in ("disk", "ffmpeg"):
            self._log(rt, "[sahab] saved media links failed, reading the link again")
            j["pct"] = 0
            err = self._dl_once(j, rt)
        if err is None or rt["cancel"] or rt["pause"]:
            return
        if not j.get("imp") and want_imp(err, j.get("site") or site_of(j["url"])[0]):
            self._log(rt, "[sahab] retrying with --impersonate chrome")
            j["imp"] = True
            j["pct"], j["idx"], j["failed"] = 0, 0, 0
            err2 = self._dl_once(j, rt)
            if err2 is None or rt["cancel"] or rt["pause"]:
                return
            err = imp_result(err, err2)
        j["status"], j["error"] = "error", err
        j["login"] = needs_login(err, j["o"])

    def _dl_once(self, j, rt, info=None):
        """One yt-dlp download run -> None when it worked (job marked done), else the error text.
        info: saved metadata to download from (instead of reading the link again)."""
        y, ff = tool("yt-dlp"), os.path.dirname(tool("ffmpeg") or "")
        os.makedirs(j["folder"], exist_ok=True)
        cmd = [y, "--ffmpeg-location", ff] + build_args(
            j["o"], j["folder"], j["pl"], rt.get("order"), self._archive,
            "" if j["pl"] else j.get("stem"), (j.get("sig") or [""] * 4)[3] if j["pl"] else "") \
            + (IMP_ARGS if j.get("imp") else []) \
            + ["--progress", "--progress-template", PROG, "--progress-delta", "0.3",
               "--no-quiet", "--print", "after_move:@@F|%(filepath)s"] \
            + ([j["url"]] if info is None else ["--load-info-json", "-"])
        j["status"], rt["reread"] = "downloading", False
        self._push(j, True)
        p = self._popen(rt, cmd, info)
        streams, exp, items_done, last_err = {}, rt.get("exp") or {}, 0, ""
        order = rt.get("order") or []
        files, fids = rt.setdefault("files", {}), []        # every output file (kept over pause/resume)

        def note(f):
            """A path from the log; per-format parts, subtitles and pictures are not the result."""
            if not SIDE_RX.search(f) and not any(re.search(rf"\.f{re.escape(i)}\.\w+$", f) for i in fids):
                rt["path"] = f
                files[f] = 1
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
            if line.startswith("@@F|"):                 # yt-dlp's own final path: the authority
                rt["path"] = line[4:]
                files[rt["path"]] = 1
                continue
            self._log(rt, line)
            if "The info failed to download" in line:
                rt["reread"] = True
            m = re.search(r"Downloading \d+ format\(s\): (.+)$", line)
            if m:
                fids = re.split(r"[+,]\s*", m.group(1).strip())
                if exp and set(fids) != set(exp):        # the link was read again and gave other formats
                    exp = {i: 1 / len(fids) for i in fids}
                continue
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
                    note(mm.group(1))
                self._push(j, True)
            elif re.match(r"\[(EmbedSubtitle|Metadata|EmbedThumbnail|ThumbnailsConvertor|FixupM3u8|"
                          r"VideoConvertor|ExtractAudio|SponsorBlock|ModifyChapters|"
                          r"FFmpegConcat|Fixup\w*)\]", line):
                j["status"], j["speed"], j["eta"] = "processing", 0, 0
                if line.startswith("[Metadata]") and "Adding metadata" in line:
                    items_done += 1
                mm = re.search(r'Destination: (.+\.mp3)$', line)
                if mm:
                    note(mm.group(1))
                self._push(j)
            elif DEST_RX.match(line):
                note(next(g for g in DEST_RX.match(line).groups() if g).strip())
            elif line.startswith("ERROR"):
                last_err = re.sub(r"^ERROR:\s*(\[[^\]]+\]\s*)?", "", line)
                j["failed"] += 1 if j["pl"] else 0
        rc = p.wait()
        if rt["cancel"] or rt["pause"]:
            return None
        path = rt.get("path") or ""
        if j["pl"]:
            j["is_dir"] = True
            j["path"] = os.path.dirname(path) if path else j["folder"]
            ok = items_done > 0 or rc == 0
            if ok:
                j["size"] = sum(os.path.getsize(f) for f in files if os.path.isfile(f))
        else:
            if not os.path.isfile(path) and os.path.isfile(rt.get("final") or ""):
                path = rt["final"]
            j["path"] = path
            ok = rc == 0
            if ok and os.path.isfile(path):
                j["size"] = os.path.getsize(path)
        if ok:
            j["status"], j["pct"], j["error"] = "done", 100, ""
            return None
        return last_err or f"yt-dlp exit code {rc}"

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
def cli_args(argv=None):
    """Command-line arguments that may carry links (pywebview / our own flags removed)."""
    return [a for a in (sys.argv[1:] if argv is None else argv) if not a.startswith("--")]


def main():
    args = cli_args()
    data_dir = os.path.dirname(settings_path())
    if not first_instance():
        if ipc_send(args, data_dir):
            sys.exit(0)                     # the running Sahab took the links
    api = Api()
    api._external_in(args)
    if FROZEN or os.environ.get("SAHAB_REGISTER") == "1":
        threading.Thread(target=register_protocol_hkcu, daemon=True).start()
    try:
        api._ipc_listen()
    except Exception:
        pass
    cfg = api._cfg
    dark = cfg["theme"] == "dark" or (cfg["theme"] == "system" and system_dark())
    w = webview.create_window(TITLE, UI, js_api=api, width=1100, height=800,
                              min_size=(880, 620), background_color="#0b0d12" if dark else "#f3f4f9")
    api._w = w
    api._tb = Taskbar(TITLE)
    api._start_ticker()

    def closing():
        if api._quit:
            return True
        if api._cfg.get("tray") and api._tray:
            w.hide()
            return False
        n = sum(1 for j in api._jobs.values() if j["status"] not in FINAL and j["status"] != "scheduled")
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
            api._tray = pystray.Icon("sahab", make_icon(), TITLE, menu)
            api._tray.run_detached()
        except Exception:
            api._tray = None

    def upd_check():
        for _ in range(60):                 # wait for the UI to call init() (max ~30 s)
            if api._ready or api._quit:
                break
            time.sleep(0.5)
        time.sleep(3)
        if not api._quit:
            try:
                api._bg_update_check()
            except Exception:
                pass

    def shown():
        threading.Thread(target=start_tray, daemon=True).start()
        threading.Thread(target=upd_check, daemon=True).start()
        api._tb_update()
    w.events.shown += shown
    webview.start(debug="--debug" in sys.argv)
    api._cleanup()


if __name__ == "__main__":
    main()
