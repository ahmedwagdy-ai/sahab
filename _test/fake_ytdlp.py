"""Fake yt-dlp for offline end-to-end tests: logs argv, emulates -J / -j / --version / progress."""
import json, os, re, sys, time

argv = sys.argv[1:]
LOG = os.environ.get("FAKE_LOG", "")
if LOG:
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(argv, ensure_ascii=False) + "\n")

def val(flag):
    return argv[argv.index(flag) + 1] if flag in argv else None

url = argv[-1] if argv else ""
if "--version" in argv:
    vf = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "ver.txt")
    print(open(vf).read().strip() if os.path.exists(vf) else "9999.01.01"); sys.exit(0)
if "-U" in argv:
    m = os.environ.get("FAKE_UPD", "uptodate")
    if m == "fail":
        print("ERROR: Unable to obtain version info (<urlopen error [Errno 11001] getaddrinfo failed>)"); sys.exit(1)
    if m == "perm":
        print("ERROR: [Errno 13] Permission denied: yt-dlp.exe"); sys.exit(1)
    if m == "new":
        open(os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "ver.txt"), "w").write("9999.02.02")
    print("fake: " + m); sys.exit(0)
if "login" in url and ("-J" in argv or "-j" in argv or "--progress" in argv) and "--cookies-from-browser" not in argv:
    print("ERROR: [Instagram] x: Instagram API is not granting access. Use --cookies-from-browser or --cookies for the authentication"); sys.exit(1)
TITLES = {"instagram": ("Weekend in Siwa - Reels", "siwa.diaries"), "facebook": ("Mango Kunafa Recipe", "Chef Hana"),
          "tiktok": ("Weekly Dance Challenge", "dance.crew")}
for _k, (_t, _c) in TITLES.items():
    if _k in url and not os.environ.get("FAKE_TITLE_LOCK"):
        os.environ["FAKE_TITLE"], os.environ["FAKE_CHAN"] = _t, _c
IEK = "TikTok" if "tiktok" in url else "Instagram" if "instagram" in url else "Facebook" if "facebook" in url else "Youtube"
if "bad" in url and ("-J" in argv or "-j" in argv):
    print("ERROR: [youtube] bad: Video unavailable. This video is private"); sys.exit(1)
# ---- 2.2 error hooks (fetch -J/-j and download)
STEP = "-J" in argv or "-j" in argv or "--progress" in argv
HOOKS = [("geo", "ERROR: [youtube] x: The uploader has not made this video available in your country"),
         ("removed", "ERROR: [youtube] x: Video unavailable. This video has been removed by the uploader"),
         ("ratelimit", "ERROR: [instagram] x: HTTP Error 429: Too Many Requests"),
         ("netfail", "ERROR: Unable to download webpage: <urlopen error [Errno 11001] getaddrinfo failed>")]
if STEP:
    for _k, _msg in HOOKS:
        if _k in url:
            print(_msg, flush=True); sys.exit(1)
    if "imp" in url and "--impersonate" not in argv:
        print("ERROR: [facebook] x: HTTP Error 403: Forbidden", flush=True); sys.exit(1)
    if "dl403" in url and "--progress" in argv and "--impersonate" not in argv:   # fetch ok, download refused
        print("ERROR: [download] Got HTTP Error 403: Forbidden", flush=True); sys.exit(1)
CAROUSEL = "carousel" in url and "instagram" in url
if CAROUSEL and "-J" in argv:
    ents = [{"id": f"c{i}", "ie_key": "Instagram", "_type": "url", "url": f"{url}?img_index={i}",
             "title": f"Post item {i}", "duration": 15 * i} for i in range(1, 4)]
    print(json.dumps({"_type": "playlist", "extractor_key": "Instagram", "id": "carousel", "title": os.environ.get("FAKE_TITLE", "Post"),
                      "uploader": os.environ.get("FAKE_CHAN", "insta.user"), "entries": ents})); sys.exit(0)

fmts = [
 {"format_id": "137", "vcodec": "avc1", "acodec": "none", "height": 1080, "filesize": 90_000_000},
 {"format_id": "401", "vcodec": "av01", "acodec": "none", "height": 2160, "filesize": 300_000_000},
 {"format_id": "140-0", "vcodec": "none", "acodec": "mp4a", "language": "ar", "filesize": 10_000_000},
 {"format_id": "140-1", "vcodec": "none", "acodec": "mp4a", "language": "en", "filesize": 10_000_000},
]
if "playlist" in url and ("-J" in argv):
    ents = [{"id": f"id{i}", "ie_key": IEK, "title": os.environ.get("FAKE_EP", "Episode") + f" {i:02d}", "duration": 600 + i * 30} for i in range(1, 7)]
    print(json.dumps({"_type": "playlist", "extractor_key": IEK, "title": os.environ.get("FAKE_PL", "Fake Series"), "uploader": os.environ.get("FAKE_CHAN", "Fake Channel"), "entries": ents})); sys.exit(0)
if "-J" in argv:
    print(json.dumps({"id": "abc", "title": os.environ.get("FAKE_TITLE", "Fake Video"), "uploader": os.environ.get("FAKE_CHAN", "Fake Channel"), "duration": 600,
                      "thumbnail": "", "chapters": [{}, {}, {}], "formats": fmts})); sys.exit(0)
if "-j" in argv:
    rf = [fmts[0], fmts[2], fmts[3]]
    print(json.dumps({"id": "abc", "title": os.environ.get("FAKE_TITLE", "Fake Video"), "uploader": os.environ.get("FAKE_CHAN", "Fake Channel"), "duration": 600,
                      "thumbnail": "", "chapters": [{}, {}, {}], "requested_formats": rf, "_filename": "Fake Video.mp4"})); sys.exit(0)

# ---- download
out = val("-o") or "x.%(ext)s"
folder = os.path.dirname(out.split("%(")[0]) or "."
pl = "--yes-playlist" in argv
items = [1, 2, 3] if CAROUSEL else [1, 2, 3, 4, 5, 6]
if "--playlist-items" in argv:
    items = []
    for part in val("--playlist-items").split(","):
        if ":" in part:
            a, b = part.split(":"); items += list(range(int(a), int(b) + 1))
        else:
            items.append(int(part))
if "--playlist-reverse" in argv:
    items.reverse()
n = len(items) if pl else 1
fid_seq = ["137", "140-0", "140-1"]
for k in range(n):
    if pl:
        print(f"[download] Downloading item {k + 1} of {n}", flush=True)
    for fid in fid_seq:
        for pct in range(0, 101, 10):
            tot = 10_000_000
            print(f"@@P|downloading|{tot * pct // 100}|{tot}|NA|2000000|{(100 - pct) / 10:.0f}|{fid}", flush=True)
            time.sleep(0 if os.environ.get("FAKE_FAST") else 0.12)
        print(f"@@P|finished|{tot}|{tot}|NA|2000000|0|{fid}", flush=True)
    d = os.path.join(folder, "Fake Series") if pl else folder
    os.makedirs(d, exist_ok=True)
    fp = os.path.join(d, f"{items[k]:02d} - Episode.mp4" if pl else "Fake Video.mp4")
    open(fp, "wb").write(b"x" * 1024)
    print(f'[Merger] Merging formats into "{fp}"', flush=True)
    print("[Metadata] Adding metadata to file", flush=True)
sys.exit(0)
