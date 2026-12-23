"""Fake yt-dlp for offline end-to-end tests: logs argv, emulates -J / -j / --version / progress."""
import json, os, re, sys, time

sys.stdout.reconfigure(encoding="utf-8")

argv = sys.argv[1:]
LOG = os.environ.get("FAKE_LOG", "")
if LOG:
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(argv, ensure_ascii=False) + "\n")

def val(flag):
    return argv[argv.index(flag) + 1] if flag in argv else None

url = argv[-1] if argv else ""
# 2.3: `--load-info-json -` = saved metadata on stdin; the link comes from the metadata itself (`_fake_url`)
SAVED = json.loads(sys.stdin.buffer.read().decode("utf-8")) if val("--load-info-json") == "-" else None
if SAVED is not None:
    url = SAVED.get("_fake_url", "")
def hook(name, default=""):
    """URL hooks: ...&name=value"""
    m = re.search(rf"[?&]{name}=([^&]*)", url)
    return m.group(1).replace("+", " ") if m else default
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
    if SAVED is not None and "--progress" in argv and "deadlink" in url:   # expired media links
        print("ERROR: unable to download video data: HTTP Error 403: Forbidden", flush=True); sys.exit(1)
    if SAVED is not None and "-j" in argv and "oldjson" in url:
        print("ERROR: [youtube] abc: Requested format is not available", flush=True); sys.exit(1)
CAROUSEL = "carousel" in url and "instagram" in url
if CAROUSEL and "-J" in argv:
    ents = [{"id": f"c{i}", "ie_key": "Instagram", "_type": "url", "url": f"{url}?img_index={i}",
             "title": f"Post item {i}", "duration": 15 * i} for i in range(1, 4)]
    print(json.dumps({"_type": "playlist", "extractor_key": "Instagram", "id": "carousel", "title": os.environ.get("FAKE_TITLE", "Post"),
                      "uploader": os.environ.get("FAKE_CHAN", "insta.user"), "entries": ents})); sys.exit(0)

fmts = [
 {"format_id": "134", "vcodec": "avc1", "acodec": "none", "width": 640, "height": 360, "filesize": 15_000_000, "ext": "mp4"},
 {"format_id": "136", "vcodec": "avc1", "acodec": "none", "width": 1280, "height": 720, "filesize": 40_000_000, "ext": "mp4"},
 {"format_id": "137", "vcodec": "avc1", "acodec": "none", "width": 1920, "height": 1080, "filesize": 90_000_000, "ext": "mp4"},
 {"format_id": "401", "vcodec": "av01", "acodec": "none", "width": 3840, "height": 2160, "filesize": 300_000_000, "ext": "mp4"},
 {"format_id": "140-0", "vcodec": "none", "acodec": "mp4a", "language": "ar", "filesize": 10_000_000, "ext": "m4a"},
 {"format_id": "140-1", "vcodec": "none", "acodec": "mp4a", "language": "en", "filesize": 10_000_000, "ext": "m4a"},
]
COMBINED = "nomerge" in url                      # a site with one ready-made file (Facebook reel "hd")
if COMBINED:
    fmts = [{"format_id": "hd", "ext": "mp4"}]
FM = {f["format_id"]: f for f in fmts}
m = re.search(r"res:(\d+)", val("-S") or "")
Q = int(m.group(1)) if m else 1080
if COMBINED:
    fid_seq = ["hd"]
elif "-x" in argv or (val("-f") or "").startswith("ba"):
    fid_seq = ["140-0"]
else:
    fid_seq = ["134" if Q < 720 else "136" if Q < 1080 else "137"]
    if "+" in (val("-f") or "+"):
        fid_seq += ["140-0", "140-1"]
EXT = "mp4" if len(fid_seq) > 1 else FM[fid_seq[0]]["ext"]
TITLE = hook("title") or (SAVED or {}).get("title") or os.environ.get("FAKE_TITLE", "Fake Video")
VID, CHAN = hook("id", "abc"), os.environ.get("FAKE_CHAN", "Fake Channel")

def fields(tpl, info, clean=lambda x: x):
    """yt-dlp output template: %(a,b|default).NNs and %(a)02d; the rest is literal text (%% -> %)."""
    def one(m):
        if not m.group(1):
            return "%"
        names, _, dflt = m.group(1).partition("|")
        v = next((info[k] for k in names.split(",") if info.get(k) not in (None, "")), dflt or "NA")
        return clean(("%" + m.group(2)) % v)
    return re.sub(r"%(?:%|\(([^)]*)\)([.\d]*[sd]))", one, tpl)

def expand(tpl, ext, **kw):
    info = {"title": TITLE, "id": VID, "channel": CHAN, "ext": ext, **kw}
    for i, x in enumerate(argv):                          # --parse-metadata FROM:REGEX
        if x == "--parse-metadata":
            src, _, rx = argv[i + 1].partition(":")
            m = re.search(rx, fields(src, info))
            info.update(m.groupdict() if m else {})
    return fields(tpl, info, lambda v: re.sub(r'[\/:*?"<>|]', "_", v))

if "playlist" in url and ("-J" in argv):
    ents = [{"id": f"id{i}", "ie_key": IEK, "title": os.environ.get("FAKE_EP", "Episode") + f" {i:02d}", "duration": 600 + i * 30} for i in range(1, 7)]
    print(json.dumps({"_type": "playlist", "extractor_key": IEK, "title": os.environ.get("FAKE_PL", "Fake Series"), "uploader": os.environ.get("FAKE_CHAN", "Fake Channel"), "entries": ents})); sys.exit(0)
if "-J" in argv:
    print(json.dumps({"id": VID, "title": TITLE, "uploader": os.environ.get("FAKE_CHAN", "Fake Channel"), "duration": 600,
                      "thumbnail": "", "chapters": [{}, {}, {}], "formats": fmts, "extractor_key": IEK, "webpage_url": url, "_fake_url": url})); sys.exit(0)
if "-j" in argv:
    rf = [FM[i] for i in fid_seq]
    d = {"id": VID, "title": TITLE, "uploader": CHAN, "duration": 600, "thumbnail": "", "chapters": [{}, {}, {}],
         "formats": fmts, "extractor_key": IEK, "webpage_url": url, "_fake_url": url,
         "_filename": expand(val("-o"), EXT) if val("-o") else "Fake Video.mp4"}
    print(json.dumps({**d, "requested_formats": rf} if len(rf) > 1 else {**d, **rf[0]})); sys.exit(0)

# ---- download
out = val("-o") or "x.%(ext)s"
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
AFTER = "@@F|" in (val("--print") or "")

def progress(fid):
    for pct in range(0, 101, 10):
        tot = 10_000_000
        print(f"@@P|downloading|{tot * pct // 100}|{tot}|NA|2000000|{(100 - pct) / 10:.0f}|{fid}", flush=True)
        time.sleep(float(hook("slow") or (0 if os.environ.get("FAKE_FAST") else 0.12)))
    print(f"@@P|finished|{tot}|{tot}|NA|2000000|0|{fid}", flush=True)

def write(p, n):
    with open(p, "wb") as f:
        f.write(b"x" * n)

for k in range(n):
    if pl:
        print(f"[download] Downloading item {k + 1} of {n}", flush=True)
        fp = expand(out, EXT, title=hook("ep", "Episode"), playlist_title=hook("pl", "Fake Series"), playlist_index=items[k])
    else:
        fp = expand(out, EXT)
    stem, final = os.path.splitext(fp)[0], fp
    if "-x" in argv:
        final = stem + ".mp3"
    os.makedirs(os.path.dirname(fp), exist_ok=True)
    print(f"[info] {VID}: Downloading 1 format(s): {'+'.join(fid_seq)}", flush=True)
    if "--write-subs" in argv:
        write(stem + ".en.vtt", 10)
        print(f"[download] Destination: {stem}.en.vtt", flush=True)
    print(f"[info] Writing video thumbnail 0 to: {stem}.jpg", flush=True)
    have = next((p for p in (final, fp) if os.path.isfile(p)), "")
    if have:                                              # real yt-dlp: an existing file is never downloaded again
        for fid in fid_seq:
            print(f"@@P|finished|10|10|NA|NA|0|{fid}", flush=True)
        print(f"[download] {have} has already been downloaded", flush=True)
    elif len(fid_seq) > 1:
        parts = [f"{stem}.f{f}.{FM[f]['ext']}" for f in fid_seq]
        for f, p in zip(fid_seq, parts):
            print(f"[download] Destination: {p}", flush=True)
            write(p + ".part", 100)
            progress(f)
            os.replace(p + ".part", p)
        write(fp, 1024 * (k + 1) if pl else 1000 + 2 * Q)
        print(f'[Merger] Merging formats into "{fp}"', flush=True)
        for p in parts:
            os.remove(p)
            print(f"Deleting original file {p} (pass -k to keep)", flush=True)
    else:
        print(f"[download] Destination: {fp}", flush=True)
        write(fp + ".part", 100)
        progress(fid_seq[0])
        os.replace(fp + ".part", fp)
        write(fp, 1024 * (k + 1) if pl else 1000 + 2 * Q)
    if final != fp and have != final:
        print(f"[ExtractAudio] Destination: {final}", flush=True)
        write(final, 777)
        os.remove(fp)
        print(f"Deleting original file {fp} (pass -k to keep)", flush=True)
    if os.path.isfile(stem + ".en.vtt"):
        os.remove(stem + ".en.vtt")
    print(f'[Metadata] Adding metadata to "{final}"', flush=True)
    print(f'[EmbedThumbnail] mutagen: Adding thumbnail to "{final}"', flush=True)
    if AFTER:
        print("@@F|" + final, flush=True)
sys.exit(0)
