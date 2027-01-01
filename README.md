# Silk M3U Proxy & Stalker Portal Web Player

A zero-dependency Python HTTP proxy and web player built specifically for **Amazon Silk (Fire TV Stick)**, **Desktop browsers**, and **Android**. Supports Stalker/MAG portals (Live TV & VOD), M3U/M3U8 playlists, ClearKey DRM, automatic HEVC/AC-3 FFmpeg transcoding, and full Fire TV remote D-Pad/media key navigation.

---

## Table of Contents
1. [Key Features](#1-key-features)
2. [Project Structure](#2-project-structure)
3. [Prerequisites (Python & FFmpeg)](#3-prerequisites-python--ffmpeg)
4. [Installation & Quick Start](#4-installation--quick-start)
5. [Environment Variables](#5-environment-variables)
6. [Accessing from PC, Phone & Fire TV Stick](#6-accessing-from-pc-phone--fire-tv-stick)
7. [Fire TV Remote & Keyboard Controls](#7-fire-tv-remote--keyboard-controls)
8. [How Automatic HEVC / AC-3 Transcoding Works](#8-how-automatic-hevc--ac-3-transcoding-works)
9. [HTTP API Endpoints](#9-http-api-endpoints)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Key Features

- **Zero Python Dependencies:** Built entirely with Python's standard library (`http.server`, `urllib`, `json`, `subprocess`, `threading`, `hashlib`, `shutil`). No `pip install` required.
- **Stalker / MAG Portal & M3U Support:** Automatically performs STB handshake (`handshake` + `get_profile`), resolves `create_link` stream tokens, fetches Live TV groups, and loads paginated VOD libraries.
- **ClearKey DRM & Custom Headers:** Parses `#EXTHTTP`, `#EXTVLCOPT`, `license_key=`, and pipe-delimited headers (`|User-Agent=...&Referer=...`), forwarding CORS headers cleanly to Shaka Player and HLS.js.
- **Automatic HEVC / E-AC-3 Transcoding:** Detects `HEVC` / `H265` channels (and falls back automatically on browser codec errors `3004`, `3006`, `3014`, `3016`), transcoding them on the fly via FFmpeg into smooth 720p 25fps 8-bit SDR H.264 + stereo AAC HLS segments.
- **Automatic Process & Disk Cleanup:** Kills FFmpeg and deletes temporary `_ff_out` segments immediately when switching to a normal channel, closing the browser tab (`beforeunload`), or idling for 10 seconds.
- **Fire TV Stick & Silk Browser UI:** Compact scrollable sidebar, D-Pad focus switching between channel list and video player, remote media key bindings, and a one-click **Hard Refresh App** button.

---

## 2. Project Structure

Only **two files** are needed to run the entire application:

```text
silk-m3u-proxy/
├── server.py     # Multi-threaded HTTP proxy, Stalker API client, FFmpeg manager, and Web UI
└── start.bat     # Windows launcher script (cleans stale processes, sets env vars, runs server.py)

---

## 3. Prerequisites (Python & FFmpeg)

### Windows 10 / 11
Open **Command Prompt** (`cmd`) or **PowerShell** and run:

    winget install -e --id Python.Python.3.12 --scope machine
    winget install -e --id Gyan.FFmpeg

> **Important:** Close and reopen your terminal window after installation so Windows loads the updated `PATH` variables. Verify with `python --version` and `ffmpeg -version`.

### Android (Termux)

    pkg update && pkg upgrade -y && pkg install -y python ffmpeg

### macOS (Homebrew)

    brew install python ffmpeg

### Debian / Ubuntu Linux

    sudo apt update && sudo apt install -y python3 ffmpeg

---

## 4. Installation & Quick Start

1. Download `server.py` into a folder on your host machine (e.g., `C:\silk-player`).
2. Create `start.bat` in the same folder with your portal credentials:

    @echo off
    taskkill /F /IM python.exe >nul 2>&1
    taskkill /F /IM ffmpeg.exe >nul 2>&1
    set PORT=8088
    set PORTAL=http://your-portal-url/c
    set MAC=00:1A:79:XX:XX:XX
    set SN=YOUR_SERIAL_NUMBER
    set ID1=YOUR_DEVICE_ID1
    set ID2=YOUR_DEVICE_ID2
    python server.py

3. Double-click `start.bat` (or run `start.bat` in Command Prompt). You will see:

    Player running on port 8088

### Running on Linux / Termux / macOS

    export PORT=8088
    export PORTAL="http://your-portal-url/c"
    export MAC="00:1A:79:XX:XX:XX"
    export SN="YOUR_SERIAL_NUMBER"
    export ID1="YOUR_DEVICE_ID1"
    export ID2="YOUR_DEVICE_ID2"
    python3 server.py

---

## 5. Environment Variables

| Variable | Required | Default | Description |
| :--- | :--- | :--- | :--- |
| `PORT` | No | `8080` (`8088` in `start.bat`) | Local TCP port the HTTP server listens on (`0.0.0.0`) |
| `PORTAL` | For Stalker | `""` | Stalker/MAG portal URL (e.g., `http://example.com`). Leave blank to use `M3U_URL` only |
| `MAC` | For Stalker | `""` | Registered MAG device MAC address (`00:1A:79:...`) |
| `SN` | Optional | `""` | Device serial number (used to compute SHA-1 `prehash` during handshake) |
| `ID1` | Optional | `""` | Primary device ID sent in `get_profile` |
| `ID2` | Optional | `""` | Secondary device ID sent in `get_profile` |

---

## 6. Accessing from PC, Phone & Fire TV Stick

1. **Same PC:** Open `http://localhost:8088` in Chrome, Edge, or Firefox.
2. **Fire TV Stick (Amazon Silk) or Android Phone:**
   - Ensure your host PC and Fire TV Stick / phone are connected to the **same Wi-Fi network**.
   - On Windows, set your Wi-Fi network profile to **Private** (`Settings -> Network & Internet -> Wi-Fi -> Private network`) so Windows Firewall allows incoming connections on port `8088`.
   - Find your host PC's local IP address by running `ipconfig` in Command Prompt (look for **IPv4 Address**, e.g., `192.168.1.50`).
   - Open `http://192.168.1.50:8088` in **Amazon Silk** on your Fire TV Stick or Chrome on your phone.
   - Whenever you update `server.py`, click **Hard Refresh App** in the top-left sidebar to force Amazon Silk to bypass cached HTML/JS.

---

## 7. Fire TV Remote & Keyboard Controls

| Fire TV Remote Button | PC Keyboard Key | Action |
| :--- | :--- | :--- |
| **D-Pad Up / Down** | **Up / Down Arrows** | Navigate channel list (or adjust volume when list is not focused) |
| **Select (Center)** | **Enter** | Play selected channel (or toggle video on/off when player is focused) |
| **D-Pad Right** | **Right Arrow** | Move focus from channel list to video player |
| **D-Pad Left** | **Left Arrow** | Return focus from video player to active channel in list |
| **Channel + / Fast Forward** | **N** | Next channel |
| **Channel - / Rewind** | **P** | Previous channel |
| **Page Up / Page Down** | **Page Up / Page Down** | Scroll channel list one page up or down |
| **Play / Pause** | **V** (`Shift+V` cycles quality) | Toggle video stream on / off (audio-only mode) |
| **Menu (`☰`)** | **M** | Mute / unmute audio |
| **Volume + / Volume -** | **+ / -** | Increase / decrease volume by 5% |

---

## 8. How Automatic HEVC / AC-3 Transcoding Works

- **Trigger:** Any channel matching `/hevc|h265/i` in its title—or any stream triggering Shaka Player media/codec errors `3004`, `3006`, `3014`, or `3016`—automatically appends `&ff=1`.
- **Pipeline:** `start_ff()` spawns FFmpeg with a 1 MB fast probe (`-analyzeduration 1000000 -probesize 1000000`), transcoding video to `720p` 25fps 8-bit SDR H.264 (`libx264 -preset ultrafast -tune zerolatency -pix_fmt yuv420p`) and audio to stereo AAC (`128 kbps`), writing 2-second rolling HLS segments into isolated session folders (`_ff_out/s1/`, `_ff_out/s2/`, ...).
- **Concurrency & Cleanup:** `FF_LOCK` prevents duplicate `create_link` token resets during parallel browser `HEAD`/`GET` requests. `stop_ff()` and a background watchdog terminate FFmpeg and remove `_ff_out/` on channel switch, tab close, or 10 seconds of inactivity.

---

## 9. HTTP API Endpoints

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/` | `GET` | Serves the web player UI (when no `url` query parameter is passed) |
| `/?url=<encoded_url>` | `GET`, `HEAD` | CORS-enabled stream & HLS playlist/segment proxy |
| `/stalker.m3u` | `GET` | Generates an `#EXTM3U` playlist of all valid Live TV channels grouped by genre |
| `/stalker_vod_cats` | `GET` | Returns JSON list of VOD categories (`id`, `title`) |
| `/stalker_vod.m3u?cat=<id>` | `GET` | Generates an `#EXTM3U` playlist of VOD items for the given category ID |
| `/stalker_play.m3u8?cmd=<cmd>` | `GET`, `HEAD` | Resolves a fresh portal token and proxies (or transcodes via `&ff=1`) the stream |
| `/ff_stop` | `GET`, `POST` | Immediately stops any running FFmpeg transcode and deletes `_ff_out/` |

---

## 10. Troubleshooting

- **Channel or VOD dropdowns appear empty on startup:** Ensure `PORTAL` and `MAC` are set accurately in `start.bat` and no stale `python.exe` process is holding port `8088` (`start.bat` runs `taskkill` automatically on launch).
- **Fire TV Stick cannot reach `http://192.168.x.x:8088`:** Confirm both devices are on the same Wi-Fi subnet and Windows Firewall allows Python on Private networks.
- **Changes to `server.py` do not appear in Amazon Silk:** Click **Hard Refresh App** in the top-left sidebar (or press `Ctrl+Shift+R` on desktop) to bypass browser cache.
