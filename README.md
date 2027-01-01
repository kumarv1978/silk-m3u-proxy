# Silk M3U & Stalker Player

A zero-dependency Python web player and proxy designed for Fire TV Stick (Amazon Silk), desktop browsers, and mobile devices.

## Table of Contents
1. [Features](#1-features)
2. [Files](#2-files)
3. [Prerequisites](#3-prerequisites)
4. [Quick Start](#4-quick-start)
5. [Configuration](#5-configuration)
6. [Network Access](#6-network-access)
7. [Remote & Keyboard Controls](#7-remote--keyboard-controls)
8. [HEVC & Audio Transcoding](#8-hevc--audio-transcoding)
9. [Proxy Endpoints](#9-proxy-endpoints)
10. [Troubleshooting](#10-troubleshooting)

---

## 1. Features
- **Standard Library Only:** Runs on built-in Python modules with zero external packages.
- **Portal & Playlist Support:** Handles Stalker/MAG Live TV, VOD categories, and M3U playlists with ClearKey DRM.
- **Live FFmpeg Transcoding:** Converts HEVC and E-AC-3 streams to 720p 25fps H.264 + stereo AAC and cleans up temporary files automatically.
- **Fire TV Ready:** Compact sidebar layout, D-Pad navigation, media key shortcuts, and a one-click cache refresh button.

## 2. Files
- `server.py` — HTTP proxy, Stalker client, FFmpeg worker, and player interface.
- `start.bat` — Windows startup script that clears old processes, sets credentials, and launches the server.

## 3. Prerequisites
- **Windows 10/11:** `winget install -e --id Python.Python.3.12 --scope machine` and `winget install -e --id Gyan.FFmpeg` (reopen terminal afterward).
- **Android (Termux):** `pkg update && pkg upgrade -y && pkg install -y python ffmpeg`
- **macOS / Linux:** `brew install python ffmpeg` or `sudo apt install -y python3 ffmpeg`

## 4. Quick Start
Create `start.bat` beside `server.py` with your portal details and double-click it:

    @echo off
    taskkill /F /IM python.exe >nul 2>&1
    taskkill /F /IM ffmpeg.exe >nul 2>&1
    set PORT=8088
    set PORTAL=http://your-portal-url/c
    set MAC=00:1A:79:XX:XX:XX
    set SN=YOUR_SERIAL
    set ID1=YOUR_ID1
    set ID2=YOUR_ID2
    python server.py

## 5. Configuration
- `PORT` — Listening port (default `8080`, set to `8088` in `start.bat`).
- `PORTAL` — Stalker portal base URL (leave empty to use the fallback M3U URL).
- `MAC`, `SN`, `ID1`, `ID2` — Device credentials used during portal authentication.

## 6. Network Access
- **Local PC:** Open `http://localhost:8088`.
- **Fire TV Stick / Phone:** Connect to the same Wi-Fi network, set Windows Wi-Fi to **Private**, find your IPv4 address via `ipconfig`, and open `http://<IPV4>:8088` in Amazon Silk. Click **Hard Refresh App** after updating `server.py`.

## 7. Remote & Keyboard Controls
- **Up / Down Arrows:** Scroll channels (or adjust volume when the list is unfocused).
- **Enter / Select:** Play channel (or toggle video visibility when the player is focused).
- **Right / Left Arrows:** Switch focus between the channel list and video player.
- **Channel +/- (`N` / `P`):** Next or previous channel.
- **Page Up / Page Down:** Jump one page up or down in the channel list.
- **Play/Pause (`V`) & Menu (`M`):** Toggle video track on/off (`Shift+V` cycles resolution) or mute audio.
- **Volume +/- (`+` / `-`):** Adjust volume in 5% steps.

## 8. HEVC & Audio Transcoding
Channels matching `HEVC` or `H265` (or triggering codec errors `3004`, `3006`, `3014`, `3016`) automatically launch FFmpeg with a 1 MB probe into isolated `_ff_out/s*` folders. Stopping playback, switching to a standard channel, closing the tab, or idling for 10 seconds terminates FFmpeg and deletes `_ff_out`.

## 9. Proxy Endpoints
- `/` — Serves the web player UI.
- `/?url=<encoded>` — Proxies streams and rewrites HLS manifests with CORS headers.
- `/stalker.m3u`, `/stalker_vod_cats`, `/stalker_vod.m3u?cat=<id>` — Generates Live TV and VOD playlists.
- `/stalker_play.m3u8?cmd=<cmd>` — Resolves portal stream links (and transcodes when `&ff=1` is present).
- `/ff_stop` — Stops FFmpeg and clears temporary segments.

## 10. Troubleshooting
- **Empty Dropdowns:** Verify `PORTAL` and `MAC` in `start.bat` and ensure no old `python.exe` process is holding port `8088`.
- **Connection Refused on Fire TV:** Confirm both devices share the same subnet and Windows Firewall allows Python on Private networks.
- **Stale UI in Silk:** Use the **Hard Refresh App** button in the sidebar to bypass browser cache.
