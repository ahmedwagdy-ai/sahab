<div align="center">

<img src="docs/logo.png" width="112" alt="Sahab logo">

# Sahab &nbsp;·&nbsp; سحاب

**A modern Windows downloader for videos from YouTube, Instagram, Facebook, TikTok, X and 1,700+ more sites — built on `yt-dlp`.**
Paste or drop any link · Send links from your browser · Schedule downloads · Arabic & English UI · Pick your audio tracks

<br>

![License](https://img.shields.io/badge/license-MIT-0b0d12?style=for-the-badge&logoColor=FFC21A) ![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-0b0d12?style=for-the-badge&logo=windows&logoColor=FFC21A) ![Python](https://img.shields.io/badge/python-3.12-0b0d12?style=for-the-badge&logo=python&logoColor=FFC21A) ![Engine](https://img.shields.io/badge/engine-yt--dlp-0b0d12?style=for-the-badge&logoColor=FFC21A) ![UI](https://img.shields.io/badge/UI-AR%20%7C%20EN-0b0d12?style=for-the-badge&logoColor=FFC21A)

<br>

<img src="docs/main-dark.png" width="860" alt="Sahab main window">

</div>

<br>

## 🆕 What's new in 2.3

- **Compact options bar** — type, quality, audio language, subtitles and save folder sit in one row of small menus instead of large button groups. The confirm dialog uses the same controls.
- **Clearer wording** — the Arabic and English texts were rewritten in a consistent, formal style. *No audio* is now an entry of the audio-language menu.
- **Another quality is a new file** — downloading the same video again in 720p, or without sound, no longer collides with the first file; it is saved beside it as `… (720p)` or `… (no audio)`.
- **Pause button is back** — the pause button of a running download was invisible (only `Space` worked).
- **Long names** — a long save folder, playlist title or video title no longer sends a file to the wrong folder or gives several videos the same name; only the titles are shortened.
- **Link read once** — after the confirm dialog, the download reuses the information already read (for up to 30 minutes) instead of reading the link a second time.
- **Fixes** — correct file path and size for sites that offer one ready-made file, real total size for playlists and multi-item posts, no duplicated audio track, better size estimates (hidden when the size is unknown), and numbered items with previews, where available, in Instagram multi-item posts.

<details>
<summary><b>What came with 2.2</b></summary>

- **Browser extension** — right-click any page, link or video → *Download with Sahab*. The link opens straight in the app ([details](#-browser-extension)).
- **Drag & drop** — drop a link (or text containing links) anywhere on the window.
- **Scheduling** — start a download later (e.g. 02:00 tomorrow); change the time or start it now from its card.
- **History** — every finished or failed download, searchable, filterable by site, with *Open*, *Show in folder* and *Download again*.
- **Clear error messages** — "not available in your country", "removed", "too many requests", "no connection"… with the raw `yt-dlp` text under *Details*.
- **Smarter retries** — when a site blocks the request, Sahab retries once with browser impersonation (`--impersonate chrome`) before giving up.
- **Instagram multi-item posts** — pick which photos/videos of a carousel post to download.
- **Taskbar progress & keep-awake** — progress on the taskbar button; Windows won't sleep while a download is running.
- **Keyboard shortcuts**, a **welcome screen** on first run, **search + site filters** for the downloads list, and an **update notice** when a new Sahab release is out (checks GitHub at most once a day; can be turned off).
- Single window: opening a second Sahab (or a `sahab://` link) hands the link to the one already running.

</details>

<br>

## ✨ Why Sahab

`yt-dlp` is the best downloader there is — and one of the hardest to use. Sahab keeps its power and removes the command line.

|   |   |
|---|---|
| 🌐 **Any site, one box** | Paste a link from YouTube, Instagram, Facebook, TikTok, X, Reddit, Vimeo and more. Sahab recognises the site and shows its badge. Audio languages and subtitles depend on what the site provides. |
| 🔐 **Login when a site asks** | If a site needs you signed in, Sahab says so and offers *Use Firefox / Edge / Chrome* to read your saved browser session — it never sees your password. |
| 🎧 **Audio tracks, done right** | Arabic + English, Arabic only, original only, or all languages. If a track doesn't exist, it falls back — no duplicates, no failed downloads. |
| 📋 **Playlists you control** | Tick the exact videos you want, set a range like `1-5, 8, 10-12`, reverse the order, and skip previous downloads. |
| ✅ **Confirm before you start** | A single dialog for format, tracks, subtitles and the video list, with a live **estimated size**. |
| ⏸ **Pause & resume** | Per download. Closing the app asks before it cancels anything. |
| ⏰ **Schedule** | Start a download at a set time today or tomorrow — handy for night-time data plans. |
| 🕘 **History** | Search everything you have downloaded, filter by site, re-open or re-download. |
| ✂️ **Clips & clean-up** | Download only a time range, and remove sponsor / intro / outro segments with SponsorBlock. Chapters are embedded automatically. |
| 🔁 **Built for bad connections** | Retry on disconnect (3 / 10 / forever), speed limit, and a "skip already downloaded" archive. |
| 🔔 **Hands-off** | Windows notification, sound, open folder, or shut the PC down when the queue ends. Minimize to the tray and keep going. |
| 🌗 **Light & dark** | A glass UI with a warm charcoal / amber palette. Follows your system language (Arabic is fully right-to-left). |

<br>

## 📸 Screens

<table>
<tr>
<td width="50%"><img src="docs/playlist-dialog.png" alt="Playlist confirmation"><br><sub><b>Playlist confirmation</b> — choose videos, format and tracks in one place.</sub></td>
<td width="50%"><img src="docs/downloads.png" alt="Downloads"><br><sub><b>Downloads</b> — live progress, scheduled jobs, clear error messages.</sub></td>
</tr>
<tr>
<td width="50%"><img src="docs/history.png" alt="History"><br><sub><b>History</b> — search and filter everything you downloaded.</sub></td>
<td width="50%"></td>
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

1. Download **`Sahab-Setup-2.3.0.exe`** from the [Releases](../../releases) page.
2. Run it and click **Next → Next → Install**.
3. Open **Sahab** from the Start menu or desktop.

- Installs for the current user — **no admin rights needed** (you can choose "all users").
- `yt-dlp`, `ffmpeg`, `ffprobe` and `deno` are **bundled**; nothing else to download.
- Needs **Microsoft Edge WebView2**, which ships with Windows 11 and most Windows 10 PCs. The installer warns you if it's missing.
- The installer isn't code-signed yet, so Windows SmartScreen may warn on first run: **More info → Run anyway**.

**Portable instead?** Download **`Sahab-Portable-2.3.0-win64.zip`**, unzip it anywhere and run `Sahab.exe`. Keep the folder together (`Sahab.exe`, `_internal`, `bin`, `extension`); settings and history are saved beside the exe.

| | Setup | Portable |
|---|---|---|
| Start menu / desktop shortcut, uninstaller | ✅ | — |
| Runs from any folder or USB stick | — | ✅ |
| `sahab://` links for the browser extension | registered by the installer | registered the first time `Sahab.exe` runs |
| Settings & history | beside the app (or `%APPDATA%\Sahab`) | beside `Sahab.exe` |

### Keeping `yt-dlp` fresh

Sites change their pages often (Instagram and Facebook especially). If downloads start failing, press **Update yt-dlp** in the sidebar. It refuses to run while downloads are active, so it can't break a running job.

<br>

## 🧩 Browser extension

Send the page you're on (or any link / video you right-click) to Sahab without copy-paste. Works in **Chrome** and **Edge**; Firefox can load it temporarily.

1. In Sahab open **Settings → Browser extension → Open extension folder** (it's the `extension` folder next to `Sahab.exe`).
2. In the browser go to `chrome://extensions` or `edge://extensions` and turn on **Developer mode**.
3. Click **Load unpacked** and pick that `extension` folder. Optionally pin the Sahab icon.
4. Right-click a page, link or video → **Download with Sahab** (or click the toolbar icon). The first time, the browser asks *Open Sahab?* — tick **Always allow**.

The extension has no servers, no remote code and stores nothing; it only passes the link to the Sahab app on your PC through the `sahab://` link type. Don't move or delete the folder afterwards — the browser loads the extension from it. More in [`extension/README.md`](extension/README.md).

<br>

## ⌨️ Keyboard shortcuts

Press **?** in the app to see this list.

| Keys | Action |
|---|---|
| `Ctrl` + `V` | Paste a copied link into the link box (outside text fields) |
| `Ctrl` + `L` / `F6` | Jump to the link box |
| `Ctrl` + `F` | Search downloads (or history) |
| `Ctrl` + `,` | Open settings |
| `Esc` | Close the open dialog or panel |
| `?` | Show the shortcuts |
| `Space` | Pause / resume the focused download |
| `Delete` | Remove a finished download, or cancel a running one (asks first) |
| `Enter` | Open the downloaded file |
| `R` | Retry a failed download |
| `↑` / `↓` | Move between downloads (`Tab` to reach the list) |

<br>

## ⏰ Scheduling

Turn on **Schedule** at the bottom of the confirm dialog, pick a time and *Today* / *Tomorrow*. A scheduled card shows its start time with **Start now**, **Change time** and **Cancel**. Scheduled downloads survive a restart; if the time passed while Sahab was closed, they start as soon as it opens.

> **The PC must be awake and Sahab must be open (or minimised to the tray) at the scheduled time.** Sahab keeps Windows from sleeping *while* a download runs, but it can't wake a sleeping PC.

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

# 5. build everything: UI -> app folder -> portable folder + zip -> installer
#    (output in %LOCALAPPDATA%\Temp\sahab_build; steps can be run alone: ui | app | portable | setup)
.venv\Scripts\python.exe installer\make_assets.py
.venv\Scripts\python.exe build.py all
```

`build.py setup` expects Inno Setup's `ISCC.exe` in `installer\tools\iscc\`.

<br>

## 🧱 How it's put together

```
app.py                 Python backend (pywebview): builds yt-dlp commands, queue,
                       pause/resume, scheduling, history, tray, taskbar progress,
                       single instance + sahab:// links, settings, updaters
build.py               One-command build: UI, app folder, portable zip, installer
extension/             Browser extension (Chrome/Edge, MV3) that sends links to the app
ui/index.html          The interface (generated — don't edit by hand)
ui/mock.js             Fake backend so the UI runs in a plain browser: index.html?mock
_test/ui_tpl.html      UI source: markup, strings (AR/EN) and logic
_test/theme_win.css    The visual theme
_test/gen_ui.py        Merges template + theme into ui/index.html
_test/                 End-to-end tests that drive the real .exe against a fake yt-dlp
installer/             Inno Setup script (AR/EN wizard) + icon and banner generator
design/                Design explorations: options, identity, full-app preview
```

**Testing without the internet.** `_test/fake_ytdlp.py` imitates `yt-dlp`'s output, so every flow — playlists, pause/resume, errors, scheduling, history, drag & drop, `sahab://` links, the update button, tray, taskbar progress — is exercised against the *real* built `.exe` without downloading a byte (`_test/s11.py`–`s19_buttons.py`; `s19` clicks every button with a real mouse event). `_test/unit.py`, `unit_v22.py` and `unit_v23.py` test `app.py` directly, without the built app.

<br>

## 🎛 What each option does

The `yt-dlp` flag behind each option:

| Option | `yt-dlp` |
|---|---|
| Whole playlist / single video | `--yes-playlist` / `--no-playlist` |
| Video range | `--playlist-items` |
| Reverse playlist order | `--playlist-reverse` |
| Skip previous downloads | `--download-archive` |
| Chapters (automatic) | `--embed-chapters` |
| Remove non-essential segments (SponsorBlock) | `--sponsorblock-remove` |
| Download part of the video | `--download-sections` |
| Sign in with a browser | `--cookies-from-browser` |
| Retry on disconnect | `--retries` `--fragment-retries` |
| Speed limit | `--limit-rate` |
| File name format | `-o` |
| All available languages | `--audio-multistreams` |
| Automatic retry when a site blocks the request | `--impersonate chrome` |

<br>

## ⚠️ Notes

- Sahab is a front-end for `yt-dlp`. **Only download content you have the right to download**, and respect the platform's terms and your local law.
- Public videos usually download without signing in. Instagram, Facebook and some others sometimes ask for a login (private posts, age limits, rate limits); that is a site decision, not something Sahab can bypass.
- Account-wide downloads (a whole Instagram profile, TikTok tags) are marked *broken* upstream in `yt-dlp` at the moment; single posts and reels are the reliable path.
- Signing in with a browser's cookies can fail while Chrome or Edge is open — Firefox is the most reliable.
- Scheduled downloads need the PC awake and Sahab open or in the tray at the chosen time.
- The update notice only checks the GitHub releases page (a few KB, at most once a day) and never downloads anything by itself; turn it off in Settings.
- Estimated sizes are an approximation (marked with `≈`) when the site doesn't report exact sizes.

<br>

## 📄 License

Sahab's own code is released under the [MIT License](LICENSE).
The bundled tools keep their own licenses: [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense), [ffmpeg](https://ffmpeg.org/) (GPL build), [deno](https://deno.com/) (MIT).

<br>

<div align="center">

**Sahab · سحاب** — made with `yt-dlp`, `pywebview` and a lot of polish.

</div>
