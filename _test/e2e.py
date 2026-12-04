"""Drive the real exe over CDP. usage: e2e.py <scenario.py>   (scenario gets ev(), wait(), argv())."""
import json, os, shutil, subprocess, sys, time, urllib.request
import websocket

ROOT = r"C:/Users/Hassan/Desktop/ytdl-app"
RUN = ROOT + "/_test/run"
PORT = 9333

def setup():
    shutil.rmtree(RUN, ignore_errors=True)
    os.makedirs(RUN + "/bin")
    shutil.copy(ROOT + "/dist/YouTubeDownloader.exe", RUN)
    for n in ("yt-dlp", "ffmpeg", "ffprobe"):
        shutil.copy(ROOT + f"/_test/fake/{n}.exe", RUN + f"/bin/{n}.exe")

def launch(extra_env=None):
    env = dict(os.environ, WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS=f"--remote-debugging-port={PORT}",
               WEBVIEW2_USER_DATA_FOLDER=RUN + "/wv", FAKE_LOG=RUN + "/argv.log", YTDL_DRYRUN="1")
    env.update(extra_env or {})
    return subprocess.Popen([RUN + "/YouTubeDownloader.exe"], env=env, cwd=RUN)

class Page:
    def __init__(self):
        for _ in range(60):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                tab = next(t for t in tabs if t.get("type") == "page")
                break
            except Exception:
                time.sleep(0.5)
        else:
            raise RuntimeError("no CDP page")
        self.ws = websocket.create_connection(tab["webSocketDebuggerUrl"], timeout=30, suppress_origin=True)
        self.i = 0
    def ev(self, expr):
        self.i += 1
        self.ws.send(json.dumps({"id": self.i, "method": "Runtime.evaluate",
                                 "params": {"expression": expr, "awaitPromise": True, "returnByValue": True}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == self.i:
                if "exceptionDetails" in r.get("result", {}):
                    return "JSERR " + json.dumps(r["result"]["exceptionDetails"].get("exception", {}).get("description", ""))
                return r["result"]["result"].get("value")
    def shot(self, path):
        import base64
        self.i += 1
        self.ws.send(json.dumps({"id": self.i, "method": "Page.captureScreenshot", "params": {"format": "png"}}))
        while True:
            r = json.loads(self.ws.recv())
            if r.get("id") == self.i:
                open(path, "wb").write(base64.b64decode(r["result"]["data"])); return

def argv_log():
    p = RUN + "/argv.log"
    return [json.loads(l) for l in open(p, encoding="utf-8")] if os.path.exists(p) else []

if __name__ == "__main__":
    setup()
    proc = launch()
    try:
        pg = Page()
        g = dict(subprocess=subprocess, ev=pg.ev, shot=pg.shot, argv=argv_log, time=time, json=json, RUN=RUN, proc=proc, os=os)
        time.sleep(3)
        exec(open(sys.argv[1], encoding="utf-8").read(), g)
    finally:
        subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                        "Get-Process YouTubeDownloader,yt-dlp -ErrorAction SilentlyContinue | Stop-Process -Force"])
