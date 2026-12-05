<div align="center">

<img src="docs/logo.png" width="112" alt="Sahab logo">

# Sahab &nbsp;·&nbsp; سحاب

**A modern Windows downloader for videos from YouTube, Instagram, Facebook, TikTok, X and 1,700+ more sites — built on `yt-dlp`.**
Paste any link · Arabic & English UI · Pick your audio tracks · Confirm playlists before they start

<br>

![License](https://img.shields.io/badge/license-MIT-0b0d12?style=for-the-badge&logoColor=FFC21A) ![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-0b0d12?style=for-the-badge&logo=windows&logoColor=FFC21A) ![Python](https://img.shields.io/badge/python-3.12-0b0d12?style=for-the-badge&logo=python&logoColor=FFC21A) ![Engine](https://img.shields.io/badge/engine-yt--dlp-0b0d12?style=for-the-badge&logoColor=FFC21A) ![UI](https://img.shields.io/badge/UI-AR%20%7C%20EN-0b0d12?style=for-the-badge&logoColor=FFC21A)

<br>

<img src="docs/main-dark.png" width="860" alt="Sahab main window">

</div>

<br>

## ✨ Why Sahab

`yt-dlp` is the best downloader there is — and one of the hardest to use. Sahab keeps its power and removes the command line.

|   |   |
|---|---|
| 🌐 **Any site, one box** | Paste a link from YouTube, Instagram, Facebook, TikTok, X, Reddit, Vimeo and more. Sahab recognises the site, shows its badge, and hides options the site can't honour. |
| 🔐 **Login when a site asks** | If a site needs you signed in, Sahab says so and offers *Use Firefox / Edge / Chrome* to read your saved browser session — it never sees your password. |
| 🎧 **Audio tracks, done right** | Arabic + English, Arabic only, original only, or all languages. If a track doesn't exist, it falls back — no duplicates, no failed downloads. |
| 📋 **Playlists you control** | Tick the exact videos you want, set a range like `1-5, 8, 10-12`, start from newest, and skip what you already have. |
| ✅ **Confirm before you start** | A single dialog for format, tracks, subtitles and the video list, with a live **estimated size**. |
| ⏸ **Pause & resume** | Per download. Closing the app asks before it cancels anything. |
| ✂️ **Clips & clean-up** | Download only a time range, and remove sponsor / intro / outro segments with SponsorBlock. Chapters are embedded automatically. |
| 🔁 **Built for bad connections** | Retry on disconnect (3 / 10 / forever), speed limit, and a "skip already downloaded" archive. |
| 🔔 **Hands-off** | Windows notification, sound, open folder, or shut the PC down when the queue ends. Minimize to the tray and keep going. |
| 🌗 **Light & dark** | A glass UI with a warm charcoal / amber palette. Follows your system language (Arabic is fully right-to-left). |

<br>

## 📸 Screens

<table>
<tr>
<td width="50%"><img src="docs/playlist-dialog.png" alt="Playlist confirmation"><br><sub><b>Playlist confirmation</b> — choose videos, format and tracks in one place.</sub></td>
<td width="50%"><img src="docs/downloads.png" alt="Downloads"><br><sub><b>Downloads</b> — live progress, speed, ETA and size estimate.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/main-arabic.png" alt="Arabic UI"><br><sub><b>Arabic (RTL)</b> — a real right-to-left layout, not a mirror hack.</sub></td>
<td width="50%"><img src="docs/main-light.png" alt="Light theme"><br><sub><b>Light theme</b> — same design, warm peach glass.</sub></td>
</tr>
</table>

<details>
<summary><b>Settings panel</b></summary>
<br>
<img src="docs/settings.png" width="520" alt="Settings">
</details>

<br>

## 📥 Install

1. Download **`Sahab-Setup-2.1.0.exe`** from the [Releases](../../releases) page.
2. Run it and click **Next → Next → Install**.
3. Open **Sahab** from the Start menu or desktop.

- Installs for the current user — **no admin rights needed** (you can choose "all users").
- `yt-dlp`, `ffmpeg`, `ffprobe` and `deno` are **bundled**; nothing else to download.
- Needs **Microsoft Edge WebView2**, which ships with Windows 11 and most Windows 10 PCs. The installer warns you if it's missing.
- The installer isn't code-signed yet, so Windows SmartScreen may warn on first run: **More info → Run anyway**.

### Keeping `yt-dlp` fresh

Sites change their pages often (Instagram and Facebook especially). If downloads start failing, press **Update yt-dlp** in the sidebar. It refuses to run while downloads are active, so it can't break a running job.

<br>

## 🛠 Build from source

Requirements: Windows, Python 3.12, [Inno Setup 6+](https://jrsoftware.org/isinfo.php) (only for the installer).

```powershell
# 1. environment
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe pywebview pillow pystray websocket-client pyinstaller

# 2. put the tools next to the app (not in the repo)
#    dist\bin\  ->  yt-dlp.exe  ffmpeg.exe  ffprobe.exe  deno.exe

# 3. generate the UI (template + theme -> ui\index.html)
.venv\Scripts\python.exe _test\gen_ui.py

# 4. run it
.venv\Scripts\python.exe app.py

# 5. build the app folder
.venv\Scripts\python.exe -m PyInstaller --noconfirm --onedir --windowed --name Sahab `
  --distpath dist_od --icon installer\icon.ico --add-data "ui\index.html;ui" `
  --collect-all webview --hidden-import pystray._win32 --exclude-module tkinter app.py

# 6. build the installer
.venv\Scripts\python.exe installer\make_assets.py
ISCC.exe installer\setup.iss
```

<br>

## 🧱 How it's put together

```
app.py                 Python backend (pywebview): builds yt-dlp commands, queue,
                       pause/resume, tray icon, settings, yt-dlp updater
ui/index.html          The interface (generated — don't edit by hand)
ui/mock.js             Fake backend so the UI runs in a plain browser: index.html?mock
_test/ui_tpl.html      UI source: markup, strings (AR/EN) and logic
_test/theme_win.css    The visual theme
_test/gen_ui.py        Merges template + theme into ui/index.html
_test/                 End-to-end tests that drive the real .exe against a fake yt-dlp
installer/             Inno Setup script (AR/EN wizard) + icon and banner generator
design/                Design explorations: options, identity, full-app preview
```

**Testing without the internet.** `_test/fake_ytdlp.py` imitates `yt-dlp`'s output, so every flow — playlists, pause/resume, errors, the update button, tray, shutdown banner — is exercised against the *real* built `.exe` without downloading a byte.

<br>

## 🎛 What each option does

Every option in the UI shows the real `yt-dlp` flag it uses.

| Option | `yt-dlp` |
|---|---|
| Whole playlist / single video | `--yes-playlist` / `--no-playlist` |
| Video range | `--playlist-items` |
| Newest first | `--playlist-reverse` |
| Skip already downloaded | `--download-archive` |
| Chapters (automatic) | `--embed-chapters` |
| Remove sponsor segments | `--sponsorblock-remove` |
| Download a clip | `--download-sections` |
| Browser sign-in | `--cookies-from-browser` |
| Retry on disconnect | `--retries` `--fragment-retries` |
| Speed limit | `--limit-rate` |
| File name template | `-o` |
| All audio languages | `--audio-multistreams` |

<br>

## ⚠️ Notes

- Sahab is a front-end for `yt-dlp`. **Only download content you have the right to download**, and respect the platform's terms and your local law.
- Public videos usually download without signing in. Instagram, Facebook and some others sometimes ask for a login (private posts, age limits, rate limits); that is a site decision, not something Sahab can bypass.
- Account-wide downloads (a whole Instagram profile, TikTok tags) are marked *broken* upstream in `yt-dlp` at the moment; single posts and reels are the reliable path.
- Signing in with a browser's cookies can fail while Chrome or Edge is open — Firefox is the most reliable.
- Estimated sizes are an approximation (marked with `≈`) when the site doesn't report exact sizes.

<br>

## 📄 License

Sahab's own code is released under the [MIT License](LICENSE).
The bundled tools keep their own licenses: [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense), [ffmpeg](https://ffmpeg.org/) (GPL build), [deno](https://deno.com/) (MIT).

<br>

<div align="center">

**Sahab · سحاب** — made with `yt-dlp`, `pywebview` and a lot of polish.

</div>
