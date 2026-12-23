"""Offline unit tests for the Sahab 2.2.0 backend (no network, no real downloads).

Uses the fake yt-dlp (_test/fake/*.exe) through YTDL_BIN, a temp data dir through SAHAB_DATA_DIR,
a throw-away HKCU key through SAHAB_PROTO_KEY and file:/// JSON through SAHAB_UPDATE_URL.
Run:  .venv/Scripts/python.exe _test/unit_v22.py
"""
import ctypes
import json
import os
import shutil
import socket
import sys
import tempfile
import threading
import time
import urllib.parse
import uuid

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TMP = tempfile.mkdtemp(prefix="sahab_u22_")
BIN = os.path.join(TMP, "bin")
os.makedirs(BIN)
for n in ("yt-dlp", "ffmpeg", "ffprobe"):
    shutil.copy(os.path.join(ROOT, "_test", "fake", n + ".exe"), os.path.join(BIN, n + ".exe"))
FLOG = os.path.join(TMP, "fake_argv.log")
os.environ.update(YTDL_BIN=BIN, YTDL_DRYRUN="1", FAKE_FAST="1", FAKE_LOG=FLOG, FAKE_TITLE_LOCK="1")
for k in ("SAHAB_REGISTER", "SAHAB_PROTO_KEY", "SAHAB_UPDATE_URL"):
    os.environ.pop(k, None)
sys.path.insert(0, ROOT)
import app  # noqa: E402

PASS, FAIL = [], []


def check(name, cond, extra=""):
    (PASS if cond else FAIL).append(name)
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else f"   -> {extra}"))


def section(t):
    print(f"\n== {t}")


def new_api(name, settings=None, history=None):
    d = os.path.join(TMP, name)
    os.makedirs(d, exist_ok=True)
    if settings is not None:
        json.dump(settings, open(os.path.join(d, "settings.json"), "w", encoding="utf-8"))
    if history is not None:
        json.dump(history, open(os.path.join(d, "history.json"), "w", encoding="utf-8"))
    os.environ["SAHAB_DATA_DIR"] = d
    a = app.Api()
    a._calls = []
    a._js = lambda fn, payload, _a=a: _a._calls.append((fn, json.loads(json.dumps(payload))))
    return a


def wait_final(a, jid, t=60):
    end = time.time() + t
    while time.time() < end:
        if a._jobs[jid]["status"] in app.FINAL:
            return a._jobs[jid]
        time.sleep(0.1)
    return a._jobs[jid]


def flog():
    try:
        return [json.loads(l) for l in open(FLOG, encoding="utf-8")]
    except OSError:
        return []


def flog_reset():
    try:
        os.remove(FLOG)
    except OSError:
        pass


# ------------------------------------------------------------------ 1. version / config / init
section("version, config keys, init payload")
check("APP_VERSION is 2.3.0", app.APP_VERSION == "2.3.0")
for k, v in (("first_run", True), ("upd_check", True), ("last_check", 0), ("skip_ver", "")):
    check(f"DEFAULTS[{k}] = {v!r}", app.DEFAULTS.get(k) == v)
fresh = new_api("fresh")
check("fresh install -> first_run True", fresh._cfg["first_run"] is True)
old_job = {"id": "old1", "url": "https://www.youtube.com/watch?v=abc", "o": dict(app.OPT_DEFAULTS), "pl": False,
           "status": "done", "title": "Old Video", "site": "yt", "site_name": "YouTube", "path": "", "ts": 1700000000,
           "folder": TMP, "size": 5}
old_err = {**old_job, "id": "old2", "status": "error", "error": "Video unavailable. This video is private",
           "url": "https://www.instagram.com/reel/X/", "site": "ig", "site_name": "Instagram", "ts": 1700000100}
old_can = {**old_job, "id": "old3", "status": "cancelled"}
upg = new_api("upgrader", settings={"lang": "ar", "folder": TMP, "history": [old_job, old_err, old_can]})
check("upgrader (settings without first_run) -> first_run False", upg._cfg["first_run"] is False)
check("old jobs get the 2.2 fields", all(k in upg._jobs["old1"] for k in app.JOB_NEW))
ini = upg.init()
check("init() app_version", ini.get("app_version") == "2.3.0")
check("init() data_dir", ini.get("data_dir") == os.path.join(TMP, "upgrader"))
check("init() external is a list", ini.get("external") == [])
check("init() cfg carries new keys", all(k in ini["cfg"] for k in ("first_run", "upd_check", "last_check", "skip_ver")))
kept = new_api("kept", settings={"first_run": True, "folder": TMP})
check("settings with first_run True keep it", kept._cfg["first_run"] is True)

# ------------------------------------------------------------------ 2. err_code
section("err_code classifier")
TABLE = [
    ("geo", "The uploader has not made this video available in your country"),
    ("geo", "This video is not available from your location due to geo restriction"),
    ("age", "Sign in to confirm your age. This video may be inappropriate for some users."),
    ("rate", "HTTP Error 429: Too Many Requests"),
    ("rate", "Rate-limit reached or login required"),
    ("network", "Unable to download webpage: <urlopen error [Errno 11001] getaddrinfo failed>"),
    ("network", "Read timed out."),
    ("disk", "[Errno 28] No space left on device"),
    ("disk", "[Errno 13] Permission denied: 'D:\\x.mp4'"),
    ("ffmpeg", "Postprocessing: ffprobe and ffmpeg not found"),
    ("unsupported", "Unsupported URL: https://example.com/x"),
    ("unsupported", "Requested format is not available"),
    ("removed", "Video unavailable. This video has been removed by the uploader"),
    ("removed", "HTTP Error 404: Not Found"),
    ("private", "Video unavailable. This video is private"),
    ("login", "Instagram API is not granting access. Use --cookies-from-browser or --cookies for the authentication"),
    ("unknown", "Something odd happened"),
]
for code, line in TABLE:
    got = app.err_code(line, {"cookies": "none"})
    check(f"err_code {code}: {line[:48]}", got == code, got)
check("err_code('') -> ''", app.err_code("") == "")
check("login text with cookies set -> unknown",
      app.err_code("Use --cookies-from-browser for the authentication", {"cookies": "edge"}) == "unknown")

# ------------------------------------------------------------------ 3. argv / protocol parsing
section("argv / sahab:// parsing")
U = "https://www.youtube.com/watch?v=abc&t=5"
Q = urllib.parse.quote(U, safe="")
cases = [
    ([f"sahab://add?url={Q}"], [U]),
    ([f"sahab:add?url={Q}"], [U]),
    ([f"sahab://add/?url={Q}"], [U]),
    ([f"sahab://{Q}"], [U]),
    (["sahab://https:/x.com/a/status/1"], ["https://x.com/a/status/1"]),
    (["https://www.tiktok.com/@a/video/1"], ["https://www.tiktok.com/@a/video/1"]),
    (["http://example.org/clip/9"], ["http://example.org/clip/9"]),
    ([f'"sahab://add?url={Q}"'], [U]),
    ([U, f"sahab://add?url={Q}"], [U]),
    (["sahab://add?url=javascript%3Aalert(1)"], []),
    (["sahab://add?url=file%3A%2F%2F%2FC%3A%2Fwindows"], []),
    (["file:///C:/x"], []),
    (["ftp://host/x"], []),
    (["notaurl", "", "sahab://"], []),
    (["SAHAB://ADD?url=" + Q], [U]),
]
for args, want in cases:
    got = app.ext_urls(args)
    check(f"ext_urls {args[0][:40]!r}", got == want, got)
check("cli_args drops --flags", app.cli_args(["--debug", U]) == [U])

# ------------------------------------------------------------------ 4. history store
section("history store")
hp = os.path.join(TMP, "upgrader", "history.json")
check("history.json seeded on first 2.2 start", os.path.isfile(hp))
h = upg.history()
check("seed = finished done/error jobs only (2)", h["total"] == 2 and {i["id"] for i in h["items"]} == {"old1", "old2"},
      h)
check("seed keeps original ts", {i["ts"] for i in h["items"]} == {1700000000, 1700000100})
check("newest first", [i["id"] for i in h["items"]] == ["old2", "old1"])
need = {"id", "url", "title", "site", "site_name", "channel", "path", "is_dir", "size", "kind", "status", "error",
        "err_code", "ts", "thumb", "exists"}
check("item has every contract field", need <= set(h["items"][0]), need - set(h["items"][0]))
f1 = os.path.join(TMP, "real.mp4")
open(f1, "wb").write(b"x")
upg._hist_add({"id": "n1", "url": "https://www.tiktok.com/@a/video/1", "o": {"kind": "audio"}, "status": "done",
               "title": "Dance clip", "site": "tt", "site_name": "TikTok", "channel": "crew", "path": f1, "size": 1})
upg._hist_add({"id": "n2", "url": "https://www.youtube.com/watch?v=q", "o": {}, "status": "error", "title": "Broken",
               "site": "yt", "site_name": "YouTube", "error": "HTTP Error 429", "err_code": "rate"})
upg._hist_add({"id": "n3", "url": "https://x", "status": "cancelled"})
h = upg.history()
check("done/error added, cancelled ignored", h["total"] == 4)
check("site chips with counts", {(s["k"], s["c"]) for s in h["sites"]} == {("yt", 2), ("ig", 1), ("tt", 1)}, h["sites"])
check("filter site=tt", [i["id"] for i in upg.history(site="tt")["items"]] == ["n1"])
check("filter status=done", {i["id"] for i in upg.history(status="done")["items"]} == {"n1", "old1"})
check("filter status=failed", {i["id"] for i in upg.history(status="failed")["items"]} == {"n2", "old2"})
check("filter q (title)", [i["id"] for i in upg.history(q="dance")["items"]] == ["n1"])
check("filter q (channel)", [i["id"] for i in upg.history(q="CREW")["items"]] == ["n1"])
check("filter q (url)", [i["id"] for i in upg.history(q="instagram.com/reel")["items"]] == ["old2"])
check("filters combine", upg.history(q="broken", site="tt")["items"] == [])
cc = lambda r: {s["k"]: s["c"] for s in r["sites"]}
check("chip counts follow search text", cc(upg.history(q="dance")) == {"tt": 1}, upg.history(q="dance")["sites"])
check("chip counts follow status (done)", cc(upg.history(status="done")) == {"yt": 1, "tt": 1},
      upg.history(status="done")["sites"])
check("chip counts follow status (failed)", cc(upg.history(status="failed")) == {"yt": 1, "ig": 1},
      upg.history(status="failed")["sites"])
check("chip counts follow q + status together", cc(upg.history(q="broken", status="failed")) == {"yt": 1})
check("chip counts ignore the site filter itself (other chips stay)",
      cc(upg.history(site="tt")) == cc(upg.history()) == {"yt": 2, "ig": 1, "tt": 1})
check("site filter + status: items narrowed, chips keep other sites",
      [i["id"] for i in upg.history(site="yt", status="done")["items"]] == ["old1"]
      and cc(upg.history(site="yt", status="done")) == {"yt": 1, "tt": 1})
r0 = upg.history(q="dance", site="yt")
check("selected site with no match stays as a 0 chip", r0["items"] == [] and cc(r0) == {"tt": 1, "yt": 0}
      and next(s["n"] for s in r0["sites"] if s["k"] == "yt") == "YouTube", r0["sites"])
check("no match at all -> no chips, total unchanged", upg.history(q="zzz-none")["sites"] == []
      and upg.history(q="zzz-none")["total"] == 4)
check("chips sorted by filtered count", [s["k"] for s in upg.history(status="done")["sites"]][0] in ("yt", "tt")
      and [s["c"] for s in upg.history()["sites"]] == sorted([s["c"] for s in upg.history()["sites"]], reverse=True))
check("chip count == items shown when that chip is picked",
      all(len(upg.history(q="o", status="done", site=s["k"])["items"]) == s["c"]
          for s in upg.history(q="o", status="done")["sites"]))
it = {i["id"]: i for i in upg.history()["items"]}
check("exists True for a real file", it["n1"]["exists"] is True)
check("exists False for a missing/empty path", it["old1"]["exists"] is False and it["n2"]["exists"] is False)
check("kind copied from options", it["n1"]["kind"] == "audio")
upg._hist_add({"id": "n2", "url": "https://www.youtube.com/watch?v=q", "o": {}, "status": "done", "title": "Fixed",
               "site": "yt", "site_name": "YouTube"})
check("retried job replaces its entry", upg.history()["total"] == 4 and upg._hist_get("n2")["status"] == "done")
check("history_remove existing -> True", upg.history_remove("n1") is True)
check("history_remove missing -> False", upg.history_remove("nope") is False)
check("history_open missing id -> False", upg.history_open("nope") is False)
check("history_open entry without file -> False", upg.history_open("old1") is False)
re_read = new_api("upgrader")
check("history persisted across Api()", re_read.history()["total"] == 3, re_read.history()["total"])
upg._jobs["old1"]["status"] = "done"
upg.remove("old1")
check("removing a queue card keeps its history", upg._hist_get("old1") is not None)
for i in range(app.HIST_MAX + 5):
    upg._hist.append({"id": f"cap{i}", "status": "done", "site": "web", "ts": i})
upg._hist_add({"id": "last", "status": "done", "url": "https://a.b/c"})
check("history capped at 2000", len(upg._hist) == app.HIST_MAX and upg._hist[-1]["id"] == "last")
check("history.json capped on disk", len(json.load(open(hp, encoding="utf-8"))) == app.HIST_MAX)
check("history_clear -> True and empty", upg.history_clear() is True and upg.history()["total"] == 0)
check("history.json empty after clear", json.load(open(hp, encoding="utf-8")) == [])

# ------------------------------------------------------------------ 5. scheduling
section("scheduling")
sc = new_api("sched", settings={"folder": os.path.join(TMP, "out"), "first_run": False})
sc._pump = lambda: None                       # keep jobs from starting; only the state machine is tested here
now = int(time.time())
j_fut = sc.add(["https://www.youtube.com/watch?v=one"], {}, at=now + 3600)[0]
j_past = sc.add(["https://www.youtube.com/watch?v=two"], {}, at=now - 10)[0]
j_none = sc.add(["https://www.youtube.com/watch?v=three"], {})[0]
check("future at -> scheduled", sc._jobs[j_fut]["status"] == "scheduled" and sc._jobs[j_fut]["at"] == now + 3600)
check("past at -> queued, at 0", sc._jobs[j_past]["status"] == "queued" and sc._jobs[j_past]["at"] == 0)
check("no at -> queued", sc._jobs[j_none]["status"] == "queued")
check("onJob pushed for the scheduled job", any(c[0] == "onJob" and c[1]["id"] == j_fut and c[1]["status"] == "scheduled"
                                               for c in sc._calls))
check("scheduled job persisted in settings.json",
      any(x["id"] == j_fut and x["status"] == "scheduled"
          for x in json.load(open(os.path.join(TMP, "sched", "settings.json"), encoding="utf-8"))["history"]))
check("ticker: nothing due -> 0", sc._tick() == 0 and sc._jobs[j_fut]["status"] == "scheduled")
sc._jobs[j_fut]["at"] = now - 1
check("ticker moves a due job", sc._tick() == 1 and sc._jobs[j_fut]["status"] == "queued")
j2 = sc.add(["https://www.youtube.com/watch?v=four"], {}, at=now + 7200)[0]
check("start_now on scheduled -> True/queued", sc.start_now(j2) is True and sc._jobs[j2]["status"] == "queued")
check("start_now on queued -> False", sc.start_now(j2) is False)
j3 = sc.add(["https://www.youtube.com/watch?v=five"], {}, at=now + 600)[0]
check("reschedule to later", sc.reschedule(j3, now + 9000) is True and sc._jobs[j3]["at"] == now + 9000
      and sc._jobs[j3]["status"] == "scheduled")
check("reschedule to the past -> queued", sc.reschedule(j3, now - 5) is True and sc._jobs[j3]["status"] == "queued")
check("reschedule a queued (not started) job back to scheduled",
      sc.reschedule(j3, now + 500) is True and sc._jobs[j3]["status"] == "scheduled")
check("reschedule unknown -> False", sc.reschedule("zzz", now + 5) is False)
j4 = sc.add(["https://www.youtube.com/watch?v=six"], {}, at=now + 600)[0]
sc.cancel(j4)
check("cancel works on scheduled", sc._jobs[j4]["status"] == "cancelled")
j5 = sc.add(["https://www.youtube.com/watch?v=seven"], {}, at=now + 600)[0]
j6 = sc.add(["https://www.youtube.com/watch?v=eight"], {}, at=now + 900)[0]
sc._cleanup()                                  # app closing: scheduled jobs survive, queued ones get cancelled
check("_cleanup keeps scheduled jobs", sc._jobs[j5]["status"] == "scheduled")
check("_cleanup cancels queued jobs", sc._jobs[j_none]["status"] == "cancelled")
sc2 = new_api("sched")
check("scheduled jobs restored by new Api()", sc2._jobs.get(j5, {}).get("status") == "scheduled"
      and sc2._jobs[j5]["at"] == now + 600)
s_path = os.path.join(TMP, "sched", "settings.json")
d = json.load(open(s_path, encoding="utf-8"))
for x in d["history"]:
    if x["id"] == j6:
        x["at"] = now - 60                     # time passed while the app was closed
json.dump(d, open(s_path, "w", encoding="utf-8"))
sc3 = new_api("sched")
sc3._pump = lambda: None
check("job due while closed starts at launch (first tick)", sc3._tick() == 1 and sc3._jobs[j6]["status"] == "queued")
check("not-yet-due job stays scheduled", sc3._jobs[j5]["status"] == "scheduled")
sc3._jobs[j5]["at"] = time.time() + 1
sc3._start_ticker(every=0.3)
time.sleep(2.0)
check("ticker thread moves the job when due", sc3._jobs[j5]["status"] == "queued")
sc3._quit = True

# ------------------------------------------------------------------ 6. app update check
section("check_app_update")
up = new_api("upd", settings={"folder": TMP, "first_run": False})


def upd_json(name, d):
    p = os.path.join(TMP, name)
    json.dump(d, open(p, "w", encoding="utf-8"))
    return "file:///" + p.replace("\\", "/")


os.environ["SAHAB_UPDATE_URL"] = upd_json("newer.json", {"tag_name": "v2.4.0", "html_url":
                                                         "https://github.com/ahmedwagdy-ai/sahab/releases/tag/v2.4.0",
                                                         "body": "notes here"})
r = up.check_app_update(True)
check("newer release", r.get("newer") is True and r.get("latest") == "2.4.0" and r.get("current") == "2.3.0", r)
check("url + notes", r.get("url", "").startswith("https://github.com/") and r.get("notes") == "notes here")
check("last_check written", up._cfg["last_check"] >= now and
      json.load(open(os.path.join(TMP, "upd", "settings.json"), encoding="utf-8"))["last_check"] >= now)
check("not forced within 24h -> skipped", up.check_app_update(False) == {"skipped": True})
up.save_cfg({"last_check": 0})
check("save_cfg cannot reset last_check", up._cfg["last_check"] >= now)
os.environ["SAHAB_UPDATE_URL"] = upd_json("same.json", {"tag_name": "v2.3.0", "html_url": "https://github.com/x"})
r = up.check_app_update(True)
check("same version -> newer False", r.get("newer") is False and r.get("latest") == "2.3.0", r)
os.environ["SAHAB_UPDATE_URL"] = upd_json("older.json", {"tag_name": "2.1.9"})
check("older version -> newer False", up.check_app_update(True).get("newer") is False)
os.environ["SAHAB_UPDATE_URL"] = upd_json("badurl.json", {"tag_name": "v9.0", "html_url": "javascript:alert(1)"})
check("non-https url replaced by the releases page", up.check_app_update(True).get("url") == app.GH_RELEASES)
os.environ["SAHAB_UPDATE_URL"] = "file:///" + os.path.join(TMP, "missing.json").replace("\\", "/")
r = up.check_app_update(True)
check("unreachable source -> {error}", set(r) == {"error"} and r["error"], r)
os.environ["SAHAB_UPDATE_URL"] = upd_json("garbage.json", ["not", "a", "dict"])
check("bad JSON shape -> {error}", "error" in up.check_app_update(True))
up._cfg["upd_check"] = False
up._cfg["last_check"] = 0
check("upd_check off -> skipped (not forced)", up.check_app_update(False) == {"skipped": True})
os.environ["SAHAB_UPDATE_URL"] = upd_json("newer.json", {"tag_name": "v2.4.0", "html_url": "https://github.com/a"})
check("upd_check off but forced -> checks", up.check_app_update(True).get("newer") is True)
up._cfg.update(upd_check=True, last_check=0, skip_ver="")
up._calls.clear()
up._bg_update_check()
check("background check pushes onAppUpdate", [c[1]["latest"] for c in up._calls if c[0] == "onAppUpdate"] == ["2.4.0"])
up._cfg.update(last_check=0, skip_ver="2.4.0")
up._calls.clear()
up._bg_update_check()
check("skip_ver suppresses onAppUpdate", not [c for c in up._calls if c[0] == "onAppUpdate"])
up._cfg.update(last_check=int(time.time()), skip_ver="")
up._calls.clear()
check("background check throttled (24h)", up._bg_update_check() == {"skipped": True} and not up._calls)
os.environ.pop("SAHAB_UPDATE_URL", None)

# ------------------------------------------------------------------ 7. open_url / extension dir
section("open_url / open_extension_dir")
opened = []
_sf = os.startfile
os.startfile = lambda p, *a: opened.append(p)
try:
    check("open_url https -> True", fresh.open_url("https://github.com/ahmedwagdy-ai/sahab") is True)
    check("open_url http -> False", fresh.open_url("http://example.com") is False)
    check("open_url javascript -> False", fresh.open_url("javascript:alert(1)") is False)
    check("open_url file -> False", fresh.open_url("file:///C:/Windows") is False)
    check("only the https link was opened", opened == ["https://github.com/ahmedwagdy-ai/sahab"], opened)
    _base = app.BASE
    app.BASE = os.path.join(TMP, "fakebase")
    os.makedirs(app.BASE, exist_ok=True)
    check("open_extension_dir missing -> False", fresh.open_extension_dir() is False)
    os.makedirs(os.path.join(app.BASE, "extension"))
    check("open_extension_dir present -> True", fresh.open_extension_dir() is True
          and opened[-1] == os.path.join(app.BASE, "extension"))
    app.BASE = _base
finally:
    os.startfile = _sf

# ------------------------------------------------------------------ 8. fake-yt-dlp driven jobs
section("jobs through the fake yt-dlp (impersonation, err_code, history)")
jb = new_api("jobs", settings={"folder": os.path.join(TMP, "dl"), "first_run": False, "parallel": 4})
OUT = {"folder": os.path.join(TMP, "dl")}


def run(url, o=None, **kw):
    jid = jb.add([url], {**OUT, **(o or {})}, **kw)[0]
    return wait_final(jb, jid), jid


flog_reset()
j, jid = run("https://www.youtube.com/watch?v=abc")
check("plain YouTube job done", j["status"] == "done" and j["imp"] is False and j["err_code"] == "", j["error"])
check("done job written to history with existing file",
      (jb._hist_get(jid) or {}).get("status") == "done" and jb.history()["items"][0]["exists"] is True)
check("no --impersonate on a plain job", not any("--impersonate" in a for a in flog()))

flog_reset()
j, jid = run("https://www.facebook.com/watch?v=imp1")
calls = flog()
fetch = [a for a in calls if "-j" in a]
dl = [a for a in calls if "--progress" in a]
check("403 on fetch -> retried with impersonation -> done", j["status"] == "done" and j["imp"] is True, j)
check("fetch ran twice, 2nd with --impersonate chrome", len(fetch) == 2 and "--impersonate" not in fetch[0]
      and fetch[1][fetch[1].index("--impersonate") + 1] == "chrome", fetch)
check("download kept --impersonate chrome", len(dl) == 1 and "--impersonate" in dl[0], dl)
check("log line '[sahab] retrying with --impersonate chrome'",
      "[sahab] retrying with --impersonate chrome" in jb.get_log(jid))

flog_reset()
j, jid = run("https://www.youtube.com/watch?v=dl403")
dl = [a for a in flog() if "--progress" in a]
check("403 on download -> download retried with impersonation -> done",
      j["status"] == "done" and j["imp"] is True and len(dl) == 3 and "--impersonate" in dl[2]
      and not any("--impersonate" in a for a in dl[:2]) and "--load-info-json" in dl[0]   # saved data, link, link+imp
      and dl[1][-1] == dl[2][-1] == j["url"], (j["status"], j["error"], dl))

for url, code, imp in (("https://www.youtube.com/watch?v=geo1", "geo", False),
                       ("https://www.youtube.com/watch?v=removed1", "removed", False),
                       ("https://www.instagram.com/reel/ratelimit1/", "rate", True),
                       ("https://www.youtube.com/watch?v=netfail1", "network", False),
                       ("https://www.youtube.com/watch?v=bad", "private", False),
                       ("https://www.instagram.com/reel/login1/", "login", True)):
    flog_reset()
    j, jid = run(url)
    n_fetch = len([a for a in flog() if "-j" in a])
    check(f"{url.split('/')[-2] if url.endswith('/') else url.rsplit('=', 1)[-1]}: error err_code={code} imp={imp}",
          j["status"] == "error" and j["err_code"] == code and j["imp"] is imp and n_fetch == (2 if imp else 1),
          (j["status"], j["err_code"], j["imp"], n_fetch, j["error"]))
    check(f"  history has the failure ({code})", (jb._hist_get(jid) or {}).get("err_code") == code)
check("login job keeps login=True", j["login"] is True)
check("error pushes taskbar error window", jb._err_until > 0)

r = jb.probe("https://www.youtube.com/watch?v=geo2", {})
check("probe error -> {error, err_code, login}", set(r) == {"error", "err_code", "login"} and r["err_code"] == "geo", r)
r = jb.probe("https://www.instagram.com/reel/login2/", {})
check("probe login error -> err_code login + login True", r.get("err_code") == "login" and r.get("login") is True, r)
r = jb.probe("https://www.facebook.com/watch?v=imp2", {})
check("probe retried with impersonation", "error" not in r and r.get("imp") is True, r)
jid = jb.add(["https://www.facebook.com/watch?v=imp2"], OUT, pid=r["pid"])[0]
check("job from an impersonated probe starts with imp=True", jb._jobs[jid]["imp"] is True)
flog_reset()
j = wait_final(jb, jid)
fetch = [a for a in flog() if "-j" in a]
check("…and fetches once, already impersonated", j["status"] == "done" and len(fetch) == 1 and "--impersonate" in fetch[0],
      fetch)

# retry_with (2.1) still works on top
j, jid = run("https://www.instagram.com/reel/login3/")
flog_reset()
jb.retry_with(jid, "firefox")
j = wait_final(jb, jid)
check("2.1 retry_with(firefox) fixes a login job", j["status"] == "done" and j["err_code"] == "" and
      any("--cookies-from-browser" in a for a in flog()), j["error"])

# ------------------------------------------------------------------ 9. Instagram carousel
section("Instagram carousel")
flog_reset()
r = jb.probe("https://www.instagram.com/p/carousel1/", {})
pj = [a for a in flog() if "-J" in a]
check("IG /p/ probed with --yes-playlist", pj and "--yes-playlist" in pj[0], pj)
check("carousel probe -> pl + carousel + 3 items", r.get("pl") is True and r.get("carousel") is True and r.get("count") == 3,
      r)
check("carousel item titles", [i["title"] for i in r.get("items", [])] == ["Post item 1", "Post item 2", "Post item 3"])
jid = jb.add(["https://www.instagram.com/p/carousel1/"], OUT, pid=r["pid"], sel=[1, 2, 3])[0]
check("carousel job flagged", jb._jobs[jid]["carousel"] is True and jb._jobs[jid]["pl"] is True)
j = wait_final(jb, jid)
check("carousel job done as a list", j["status"] == "done" and j["is_dir"] is True and j["total"] == 3, j["error"])
r = jb.probe("https://www.instagram.com/reel/C8x/", {})
check("IG reel probe stays single", r.get("pl") is False and "carousel" not in r, r)
r = jb.probe("https://www.youtube.com/playlist?list=PLfake", {})
check("YouTube playlist probe: pl True, carousel False", r.get("pl") is True and r.get("carousel") is False)
flog_reset()
jid = jb.add(["https://www.instagram.com/p/single1/"], OUT)[0]
check("quick-add IG post queued as possible list", jb._jobs[jid]["pl"] is True)
j = wait_final(jb, jid)
check("IG post that is one video falls back to single path", j["status"] == "done" and j["pl"] is False
      and j["is_dir"] is False and j["carousel"] is False, (j["status"], j["error"], j["pl"]))
dl = [a for a in flog() if "--progress" in a]
check("fallback download used --no-playlist", dl and "--no-playlist" in dl[-1], dl)
check("ig_post() shapes", app.ig_post("https://www.instagram.com/p/AbC/") and app.ig_post("https://instagram.com/user/p/AbC")
      and not app.ig_post("https://www.instagram.com/reel/AbC/") and not app.ig_post("https://www.youtube.com/p/x"))

# ------------------------------------------------------------------ 10. sahab:// registration
section("protocol registration (HKCU test key)")
import winreg  # noqa: E402

TKEY = r"Software\Classes\sahab-test-" + uuid.uuid4().hex[:6]


def del_tree(root, path):
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_ALL_ACCESS) as k:
            while True:
                try:
                    sub = winreg.EnumKey(k, 0)
                except OSError:
                    break
                del_tree(root, path + "\\" + sub)
        winreg.DeleteKey(root, path)
    except OSError:
        pass


def rv(path, name=""):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as k:
        return winreg.QueryValueEx(k, name)[0]


os.environ["SAHAB_PROTO_KEY"] = TKEY
try:
    check("not frozen, no SAHAB_REGISTER -> off", app.register_protocol_hkcu() == "off")
    check("Api.register_protocol() False when off", fresh.register_protocol() is False)
    os.environ["SAHAB_REGISTER"] = "1"
    check("first registration -> written", app.register_protocol_hkcu() == "written")
    cmd, icon = app.proto_command()
    check("(Default) = URL:Sahab Protocol", rv(TKEY) == "URL:Sahab Protocol")
    check("URL Protocol = ''", rv(TKEY, "URL Protocol") == "")
    check("DefaultIcon", rv(TKEY + r"\DefaultIcon") == icon)
    check("shell\\open\\command ends with \"%1\"", rv(TKEY + r"\shell\open\command") == cmd and cmd.endswith('"%1"'))
    check("second registration -> same (skipped)", app.register_protocol_hkcu() == "same")
    check("Api.register_protocol() True", fresh.register_protocol() is True)
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, TKEY + r"\shell\open\command", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, "", 0, winreg.REG_SZ, "stale")
    check("changed command -> rewritten", app.register_protocol_hkcu() == "written" and rv(TKEY + r"\shell\open\command") == cmd)
finally:
    del_tree(winreg.HKEY_CURRENT_USER, TKEY)
    os.environ.pop("SAHAB_REGISTER", None)
    os.environ.pop("SAHAB_PROTO_KEY", None)
try:
    winreg.OpenKey(winreg.HKEY_CURRENT_USER, TKEY).Close()
    gone = False
except OSError:
    gone = True
check("test key deleted", gone)
check("real key path default", app.proto_key() == r"Software\Classes\sahab")

# ------------------------------------------------------------------ 11. single instance + IPC
section("single instance / IPC")
mname = "Local\\SahabUnitTest-" + uuid.uuid4().hex[:6]
check("first_instance() first call -> True", app.first_instance(mname) is True)
check("first_instance() again (mutex exists) -> False", app.first_instance(mname) is False)
ip = new_api("ipc", settings={"folder": TMP, "first_run": False})
shown = []


class W:
    def show(self):
        shown.append(1)

    def restore(self):
        pass

    def evaluate_js(self, s):
        pass


port = ip._ipc_listen()
pf = app.ipc_file(ip._dir)
check("ipc.port written in the data dir", os.path.isfile(pf) and open(pf).read().split()[0] == str(port))
ok = app.ipc_send([f"sahab://add?url={Q}", "--debug"], ip._dir)
time.sleep(0.3)
check("before the UI is ready: send acknowledged", ok is True)
check("…links wait in init().external", ip.init()["external"] == [U], ip._external)
check("…and are drained after init()", ip.init()["external"] == [])
ip._w = W()
ip._calls.clear()
ok = app.ipc_send(["https://www.tiktok.com/@a/video/1", "file:///C:/x"], ip._dir)
end = time.time() + 3
while time.time() < end and not ip._calls:
    time.sleep(0.05)
check("second-instance message acknowledged", ok is True)
check("onExternal payload", ip._calls == [("onExternal", {"urls": ["https://www.tiktok.com/@a/video/1"]})], ip._calls)
check("window shown on message", len(shown) >= 1)
ip._calls.clear()
with socket.create_connection(("127.0.0.1", port), timeout=3) as s:
    s.sendall(json.dumps({"argv": [U], "token": "wrong"}).encode())
    s.shutdown(socket.SHUT_WR)
    ans = s.recv(16)
time.sleep(0.2)
check("wrong token rejected", ans == b"no" and not ip._calls)
check("message without links -> no callback", app.ipc_send(["--debug"], ip._dir) is True and not ip._calls)
ip._external_in([U])
check("_external_in when ready -> onExternal directly", ip._calls[-1:] == [("onExternal", {"urls": [U]})])
ip._ipc_close()
check("ipc.port removed on close", not os.path.exists(pf))
check("send with no listener -> False (start normally)", app.ipc_send([U], ip._dir) is False)

# ------------------------------------------------------------------ 12. taskbar + keep-awake
section("taskbar progress / keep-awake")
tb0 = app.Taskbar("Sahab no such window " + uuid.uuid4().hex)
tb0.set(app.TBPF_NORMAL, 40, False)
time.sleep(0.8)
check("no HWND -> silent no-op", tb0.applied is None and tb0._t.is_alive())
tb0.stop()
title = "SahabTB-" + uuid.uuid4().hex[:6]
u32 = ctypes.WinDLL("user32")
u32.CreateWindowExW.restype = ctypes.c_void_p
u32.CreateWindowExW.argtypes = [ctypes.c_uint, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_int,
                                ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p,
                                ctypes.c_void_p, ctypes.c_void_p]
u32.DestroyWindow.argtypes = [ctypes.c_void_p]
hwnd = u32.CreateWindowExW(0, "STATIC", title, 0x00CF0000, 0, 0, 200, 100, None, None, None, None)  # hidden
check("hidden test window created", bool(hwnd))
tb = app.Taskbar(title)
time.sleep(0.5)
check("ITaskbarList3 created (HrInit ok)", tb.ok is True and tb.last_hr == 0, (tb.ok, tb.last_hr))
for st, val, aw in ((app.TBPF_INDETERMINATE, 0, True), (app.TBPF_NORMAL, 37, True), (app.TBPF_PAUSED, 50, False),
                    (app.TBPF_ERROR, 100, False), (app.TBPF_NOPROGRESS, 0, False)):
    tb.set(st, val, aw)
    time.sleep(0.6)
    check(f"state {st} value {val} applied (hr={tb.last_hr})", tb.applied == (hwnd, st, val) and tb.last_hr == 0,
          (tb.applied, tb.last_hr))
    check(f"  keep-awake {aw}", tb.awake is aw)
t0 = time.time()
for v in range(50):
    tb.set(app.TBPF_NORMAL, v, True)
check("set() never blocks (50 calls)", time.time() - t0 < 0.2)
time.sleep(0.6)
check("throttled: only the latest value lands", tb.applied == (hwnd, app.TBPF_NORMAL, 49))
tb.stop()
time.sleep(0.6)
check("stop() clears keep-awake and ends the thread", tb.awake is False and not tb._t.is_alive())
u32.DestroyWindow(hwnd)

st = new_api("tbstate", settings={"folder": TMP, "first_run": False})
mk = lambda i, s, p=0: {"id": i, "status": s, "pct": p}  # noqa: E731
st._jobs = {}
check("idle -> NOPROGRESS", st._tb_state() == (app.TBPF_NOPROGRESS, 0, False))
st._jobs = {"a": mk("a", "queued"), "b": mk("b", "fetching")}
check("queued/fetching -> INDETERMINATE + awake", st._tb_state() == (app.TBPF_INDETERMINATE, 0, True))
st._jobs = {"a": mk("a", "downloading", 40), "b": mk("b", "merging", 60), "c": mk("c", "done", 100)}
check("running -> NORMAL mean pct + awake", st._tb_state() == (app.TBPF_NORMAL, 50, True))
st._jobs = {"a": mk("a", "paused", 30), "c": mk("c", "done", 100)}
check("only paused -> PAUSED, not awake", st._tb_state() == (app.TBPF_PAUSED, 30, False))
st._jobs = {"s": mk("s", "scheduled")}
check("only scheduled -> NOPROGRESS", st._tb_state()[0] == app.TBPF_NOPROGRESS)
st._err_until = time.time() + 4
check("after a failure -> ERROR", st._tb_state()[0] == app.TBPF_ERROR)
st._tb = None
st._tb_update()
check("_tb_update without taskbar is a no-op", True)

# ------------------------------------------------------------------ 13. 2.1 behaviour still there
section("2.1 regression")
check("site_of yt/ig/fb/tt/x/web", [app.site_of(u)[0] for u in (
    "https://youtu.be/x", "https://www.instagram.com/reel/x", "https://fb.watch/x", "https://www.tiktok.com/@a/video/1",
    "https://x.com/a/status/1", "https://example.org/v")] == ["yt", "ig", "fb", "tt", "x", "web"])
check("needs_login", app.needs_login("Use --cookies-from-browser", {"cookies": "none"})
      and not app.needs_login("Use --cookies-from-browser", {"cookies": "edge"}))
check("want_pl playlist url", app.want_pl("https://www.youtube.com/playlist?list=PL1", {}))
check("formats aren", "+ba[language^=ar]+ba[language^=en]/" in app.formats({"tracks": "aren"})[1])
a = app.build_args({**app.OPT_DEFAULTS}, "C:\\o", True, [3, 4], "C:\\a.txt")
check("build_args playlist items + archive", "--playlist-items" in a and "--download-archive" in a)
flog_reset()
j, jid = run("https://www.youtube.com/playlist?list=PLfake")
check("YouTube playlist job done (6 items)", j["status"] == "done" and j["total"] == 6 and j["carousel"] is False,
      j["error"])

# ------------------------------------------------------------------ summary
print(f"\n{len(PASS)} passed, {len(FAIL)} failed")
if FAIL:
    print("FAILED:", *FAIL, sep="\n  ")
shutil.rmtree(TMP, ignore_errors=True)
sys.exit(1 if FAIL else 0)
