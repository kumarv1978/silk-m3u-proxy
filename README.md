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
