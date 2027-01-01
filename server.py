import threading
LOGIN_LOCK = threading.Lock()
import shutil, subprocess, time
FF_PROC, FF_OUT, FF_KEY, FF_SEEN, FF_SEQ, FF_LOCK = None, "_ff_out", "", 0.0, 0, threading.Lock()

def stop_ff():
    global FF_PROC, FF_KEY
    FF_KEY = ""
    if FF_PROC:
        try:
            FF_PROC.kill()
            FF_PROC.wait(timeout=3)
        except Exception:
            pass
        FF_PROC = None
    shutil.rmtree(FF_OUT, True)

def touch_ff():
    global FF_SEEN
    FF_SEEN = time.time()

def _ff_watchdog():
    while True:
        time.sleep(2)
        if FF_PROC and FF_PROC.poll() is None and FF_SEEN and (time.time() - FF_SEEN > 10):
            stop_ff()

threading.Thread(target=_ff_watchdog, daemon=True).start()

def start_ff(src_url, key=""):
    global FF_PROC, FF_KEY, FF_SEQ
    touch_ff()
    if FF_PROC and FF_PROC.poll() is None and key and key == FF_KEY:
        cur_dir = f"{FF_OUT}/s{FF_SEQ}"
    elif not src_url:
        return None
    else:
        stop_ff()
        FF_SEQ += 1
        FF_KEY = key
        cur_dir = f"{FF_OUT}/s{FF_SEQ}"
        os.makedirs(cur_dir, exist_ok=True)
        FF_PROC = subprocess.Popen([
                "ffmpeg", "-y", "-analyzeduration", "1000000", "-probesize", "1000000",
                "-i", src_url,
                "-c:v", "libx264", "-preset", "ultrafast", "-tune", "zerolatency", "-pix_fmt", "yuv420p", "-vf", "scale=-2:720", "-r", "25", "-threads", "0",
                "-c:a", "aac", "-ac", "2", "-b:a", "128k",
                "-f", "hls", "-hls_time", "2", "-hls_list_size", "6",
                "-hls_flags", "delete_segments",
                f"{cur_dir}/live.m3u8"
            ])
    for _ in range(80):
        if os.path.exists(f"{cur_dir}/live.m3u8") and os.path.exists(f"{cur_dir}/live0.ts"):
            touch_ff()
            return f"{cur_dir}/live.m3u8"
        time.sleep(0.25)

import os
import re
import http.server
import urllib.request
import urllib.parse
import json
import http.cookiejar

COOKIE_JAR = http.cookiejar.CookieJar()
URL_OPENER = urllib.request.build_opener(
    urllib.request.HTTPCookieProcessor(COOKIE_JAR))

M3U_URL = "https://8088y.dpdns.org/testing.m3u"

PORTAL = os.environ.get("PORTAL", "").strip()
MAC = os.environ.get("MAC", "").strip()
SN = os.environ.get("SN", "").strip()
ID1 = os.environ.get("ID1", "").strip()
ID2 = os.environ.get("ID2", "").strip()

TOKEN = ""


def stalker_req(params, auth=True):
    global TOKEN
    if auth and not TOKEN:
        with LOGIN_LOCK:
            if not TOKEN:
                stalker_login()
    base = PORTAL.rstrip("/")
    api = base[:-2] + \
        "/server/load.php" if base.endswith("/c") else base + \
                                            "/server/load.php"
    url = f"{api}?{urllib.parse.urlencode(params)}"
    hdrs = {
        "User-Agent": "Mozilla/5.0 (QtEmbedded; U; Linux; C) MAG200 stbapp ver: 2 rev: 250 Safari/533.3",
        "X-User-Agent": "Model: MAG250; Link: WiFi",
        "Referer": base + "/",
        "Cookie": f"mac={urllib.parse.quote(MAC)}; stb_lang=en; timezone=Asia%2FKolkata"
    }
    if auth and TOKEN:
        hdrs["Authorization"] = f"Bearer {TOKEN}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=hdrs), timeout=25) as r:
        raw = r.read().decode("utf-8", errors="replace").strip()
        if auth and "Authorization failed" in raw:
            TOKEN = ""
            stalker_login()
            hdrs["Authorization"] = f"Bearer {TOKEN}"
            with urllib.request.urlopen(urllib.request.Request(url, headers=hdrs), timeout=25) as r2:
                raw = r2.read().decode("utf-8", errors="replace").strip()
    return json.loads(raw).get("js", {}) if raw and raw.startswith("{") else {}

import hashlib

def resolve_vod_target(cmd_val):
    print("VOD STEP 1 CMD:", repr(cmd_val))
    res = stalker_req({"type": "vod", "action": "create_link", "cmd": cmd_val, "series": "", "forced_storage": "0", "disable_ad": "0", "JsHttpRequest": "1-xml"})
    url = res.get("cmd", "") if isinstance(res, dict) else ""
    if not url and "/media/" in cmd_val:
        mid = re.sub(r"\D", "", cmd_val)
        sub = stalker_req({"type": "vod", "action": "get_ordered_list", "movie_id": mid, "p": "1", "JsHttpRequest": "1-xml"})
        print("VOD STEP 2 SUB:", str(sub)[:400])
        files = sub.get("data", []) if isinstance(sub, dict) else []
        if files and isinstance(files[0], dict):
            direct_u = (files[0].get("url") or "").strip()
            if direct_u:
                fcmd = f"/media/file_{files[0].get('id')}.mpg"
                r_cl = stalker_req({"type": "vod", "action": "create_link", "cmd": fcmd, "series": "", "forced_storage": "0", "disable_ad": "0", "JsHttpRequest": "1-xml"})
                if isinstance(r_cl, dict) and r_cl.get("cmd"):
                    direct_u = r_cl["cmd"].split(" ", 1)[-1].strip()
                url = direct_u
            else:
                fcmd = files[0].get("cmd") or f"/media/file_{files[0].get('id')}.mpg"
                res = stalker_req({"type": "vod", "action": "create_link", "cmd": fcmd, "series": "", "forced_storage": "0", "disable_ad": "0", "JsHttpRequest": "1-xml"})
                url = res.get("cmd", "") if isinstance(res, dict) else ""
    print("VOD LINK RAW:", repr(url))
    return url.split(" ", 1)[1].strip() if " " in url else url.strip()

def stalker_login():
    global TOKEN
    prehash = hashlib.sha1(SN.encode()).hexdigest() if SN else ""
    res = stalker_req({"type": "stb", "action": "handshake", "token": "", "prehash": prehash, "JsHttpRequest": "1-xml"}, auth=False)
    TOKEN = res.get("token", "") if isinstance(res, dict) else ""
    stalker_req({
        "type": "stb", "action": "get_profile", "hd": "1", "sn": SN,
        "device_id": ID1, "device_id2": ID2, "auth_second_step": "1", "JsHttpRequest": "1-xml"
    })


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Silk M3U ClearKey & HLS Player</title>
<script src="https://cdn.jsdelivr.net/npm/mux.js@latest/dist/mux.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/shaka-player/4.11.2/shaka-player.compiled.js"></script>
<script src="https://cdn.jsdelivr.net/npm/mpegts.js@latest/dist/mpegts.min.js"></script>
<script src="https://cdn.jsdelivr.net/npm/hls.js@latest/dist/hls.min.js"></script>
<style>
  body { margin: 0; font-family: sans-serif; background: #111; color: #fff; display: flex; height: 100vh; overflow: hidden; }
  #sidebar { width: 340px; background: #1a1a1a; display: flex; flex-direction: column; border-right: 1px solid #333; }
  #controls { padding: 12px; background: #222; border-bottom: 1px solid #333; }
  input, select, button { width: 100%; box-sizing: border-box; padding: 8px; margin-bottom: 6px; background: #333; color: #fff; border: 1px solid #444; border-radius: 4px; font-size: 14px; }
  button { background: #0078d4; border: none; font-weight: bold; cursor: pointer; }
  button:focus, input:focus, .channel:focus { outline: 3px solid #ff9900; background: #2c2c2c; }
  #channel-list { flex: 1; overflow-y: auto; }
  .channel { padding: 12px; border-bottom: 1px solid #282828; cursor: pointer; font-size: 15px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .channel:hover { background: #2a2a2a; }
  .active { background: #005a9e !important; font-weight: bold; }
  #player-wrap { flex: 1; display: flex; flex-direction: column; background: #000; position: relative; }
  video { width: 100%; height: 100%; }
  #status { position: absolute; top: 10px; left: 10px; background: rgba(0,0,0,0.8); padding: 8px 12px; border-radius: 4px; font-size: 13px; pointer-events: none; z-index: 10; }
#controls{padding:6px;max-height:38vh;overflow-y:auto}#controls input,#controls select,#controls button{padding:4px 6px;margin-bottom:4px;font-size:12px}#kbd-help{display:none}.channel{padding:10px 8px;font-size:15px}</style>
</head>
<body>
<div id="sidebar">
  <div id="controls">
    <input type="text" id="m3u-url" placeholder="M3U Playlist URL...">
    <button onclick="loadFromUrl()">Reload M3U URL</button>
<button onclick="location.replace(location.pathname + '?r=' + Date.now())" style="background:#444;">Hard Refresh App</button>
    <input type="file" id="m3u-file" accept=".m3u,.m3u8" onchange="loadFromFile(event)">
    <input type="text" id="search" placeholder="Filter channels..." oninput="filterChannels()">
<select id="group-filter" onchange="filterChannels()"><option value="">All Groups</option></select>
<select id="vod-filter" onchange="loadVod(this.value)"><option value="">Media Library (VOD)</option></select>
<select id="video-select" onchange="changeVideo()"><option value="auto" selected>Video: Auto</option><option value="none">No Video</option></select>
<select id="audio-select" onchange="changeAudio()"><option value="auto">Audio: Auto</option><option value="none">No Audio</option></select>
<label><input type="checkbox" id="direct-mode" style="width:auto"> Direct Play</label>
<div id="kbd-help" style="font-size:11px;color:#bbb;background:#181818;padding:6px 8px;border-radius:4px;line-height:1.5;margin-top:4px;border:1px solid #333;">
  <b style="color:#ff9900;">Fire TV Remote:</b>
  <b>Ch+/-</b> Next/Prev Ch &bull;
  <b>Vol+/-</b> Vol +- &bull;
  <b>Play/Pause</b> Video On/Off &bull;
  <b>Page up/down</b> Scroll up/down &bull;
  <b>D-Pad</b> Navigate &bull;
  <b>D-Pad Right</b> Player Focus<br>
  <b style="color:#fff;">Keyboard:</b>
  <b>N / P</b> Ch &bull;
  <b>V</b> Video &bull;
  <b>M</b> Mute &bull;
  <b>+ / -</b> Vol
</div>
  </div>
  <div id="channel-list"></div>
</div>
<div id="player-wrap">
  <div id="status">Initializing player...</div>
  <video id="video" controls autoplay tabindex="0"></video>
</div>
<script>
const M3U_URL = "__M3U_URL__";
const PROXY_URL = window.location.origin + "/?url=";
let player, channels = [], activeQueryString = "", activeHeaders = "";

function initApp() {
  shaka.polyfill.installAll();
  player = new shaka.Player(document.getElementById('video'));
  player.addEventListener('error', async e => {
  const code = e.detail && e.detail.code;
  if ([3004, 3006, 3014, 3016].includes(code) && window.Hls && Hls.isSupported() && currentChUrl) {
    if (!currentChUrl.includes('ff=1')) {
    setStatus('Retrying via FFmpeg audio/fMP4 remux...');
    const ffUrl = currentChUrl.startsWith('/') ? currentChUrl + (currentChUrl.includes('?') ? '&ff=1' : '?ff=1') : PROXY_URL + encodeURIComponent(currentChUrl) + '&ff=1';
    currentChUrl = ffUrl;
    await player.load(ffUrl);
    return;
  }
  setStatus('Switching to HLS.js decoder...');
    try {
      await player.unload();
      if (hlsPlayer) { try { hlsPlayer.destroy(); } catch {} }
      const vid = document.getElementById('video');
      hlsPlayer = new Hls({ enableWorker: true, lowLatencyMode: false });
      hlsPlayer.loadSource(currentChUrl);
      hlsPlayer.attachMedia(vid);
      hlsPlayer.on(Hls.Events.MANIFEST_PARSED, () => { setStatus('Playing (HLS.js)'); vid.play().catch(() => {}); });
      hlsPlayer.on(Hls.Events.ERROR, (_, d) => { if (d.fatal) setStatus('HLS.js Error: ' + d.details); });
      return;
    } catch {}
  }
  setStatus(`Playback Error (${code}): ${e.detail.message}`);
});
  player.getNetworkingEngine().registerRequestFilter((type, request) => {
    request.uris = request.uris.map(uri => {
      if (uri.startsWith('/') || uri.startsWith(window.location.origin) || uri.startsWith('data:') || uri.startsWith('blob:')) return uri;

      // Bypass Render proxy for /jtvp/ manifests & segments so the browser uses your Indian IP directly
      if (document.getElementById('direct-mode')?.checked) {
        try {
          const u = new URL(uri);
          if (u.search) activeQueryString = u.search;
          else if (activeQueryString) u.search = activeQueryString;
          return u.href;
        } catch {
          return uri;
        }
      }

      // Route all other channels (/sxt/, etc.) through Render proxy
      try {
        const u = new URL(uri);
        if (u.search) activeQueryString = u.search;
        else if (activeQueryString) u.search = activeQueryString;
        return PROXY_URL + encodeURIComponent(u.href) + activeHeaders;
      } catch {
        return PROXY_URL + encodeURIComponent(uri) + activeHeaders;
      }
    });
  });
  const videoEl = document.getElementById('video');
videoEl.volume = 0.2;

function pageChannels(step) {
  const list = document.getElementById('channel-list');
  list.scrollBy({ top: step * list.clientHeight * 0.85, behavior: 'smooth' });
  const items = [...list.querySelectorAll('.channel')];
  const next = items.find(el => el.offsetTop >= list.scrollTop) || items.at(-1);
  if (next) next.focus({ preventScroll: true });
}

function stepChannel(delta) {
  const items = [...document.querySelectorAll('#channel-list .channel')];
  if (!items.length) return;
  const activeIdx = items.findIndex(el => el.classList.contains('active'));
  const nextIdx = activeIdx === -1 ? 0 : (activeIdx + delta + items.length) % items.length;
  items[nextIdx].click();
  items[nextIdx].scrollIntoView({ block: 'nearest' });
}

function toggleVideoMode(cycleRes = false) {
  const vSel = document.getElementById('video-select');
  if (cycleRes && vSel.options.length > 1) {
    vSel.selectedIndex = (vSel.selectedIndex + 1) % vSel.options.length;
  } else {
    vSel.value = vSel.value === 'none' ? 'auto' : 'none';
  }
  changeVideo();
  setStatus('Video: ' + vSel.options[vSel.selectedIndex].text);
}

function toggleAudioMode() {
  const aSel = document.getElementById('audio-select');
  aSel.value = aSel.value === 'none' ? 'auto' : 'none';
  changeAudio();
  setStatus('Audio: ' + aSel.options[aSel.selectedIndex].text);
}

document.addEventListener('keydown', e => {
  const active = document.activeElement;
  const tag = active ? active.tagName : '';
  const inList = active && active.classList.contains('channel');
  const onVideo = active && active.id === 'video';
  if (['INPUT', 'SELECT', 'TEXTAREA'].includes(tag)) return;
  if (e.ctrlKey || e.metaKey || e.altKey) return;
const k = e.key;
  const kc = e.keyCode || e.which;

  // Fire TV Remote Media Keys (work anywhere, even when a dropdown or channel is focused)
  if (k === 'ChannelUp' || k === 'MediaFastForward' || k === 'MediaTrackNext' || kc === 166 || kc === 228 || kc === 87) {
    e.preventDefault();
    stepChannel(1);
    return;
  }
  if (k === 'ChannelDown' || k === 'MediaRewind' || k === 'MediaTrackPrevious' || kc === 167 || kc === 227 || kc === 88) {
    e.preventDefault();
    stepChannel(-1);
    return;
  }
  if (k === 'AudioVolumeMute' || kc === 173 || k === 'm' || k === 'M') {
    e.preventDefault();
    toggleAudioMode();
    return;
  }
  if (k === 'AudioVolumeUp' || kc === 175 || k === '+' || k === '=') {
    e.preventDefault();
    videoEl.volume = Math.min(1, +(videoEl.volume + 0.05).toFixed(2));
    return;
  }
  if (k === 'AudioVolumeDown' || kc === 174 || k === '-' || k === '_') {
    e.preventDefault();
    videoEl.volume = Math.max(0, +(videoEl.volume - 0.05).toFixed(2));
    return;
  }
  if (k === 'MediaPlayPause' || kc === 179) {
    e.preventDefault();
    toggleVideoMode(false);
    return;
  }
  if (k === 'ContextMenu' || kc === 82) {
    e.preventDefault();
    toggleAudioMode();
    return;
  }


  // D-Pad Right from sidebar moves focus to video player; D-Pad Left on video returns to active channel
  if (k === 'ArrowRight' && !onVideo) {
    e.preventDefault();
    videoEl.focus();
    setStatus('Player focused (Left: Back to list, Enter: Video On/Off)');
    return;
  }
  if (k === 'ArrowLeft' && onVideo) {
    e.preventDefault();
    const target = document.querySelector('#channel-list .active') || document.querySelector('#channel-list .channel');
    if (target) target.focus();
    return;
  }
  if ((k === 'Enter' || k === ' ') && onVideo) {
    e.preventDefault();
    toggleVideoMode(false);
    return;
  }

  // Standard Keyboard Shortcuts
  if (k === 'n' || k === 'N' ) {
    e.preventDefault();
    stepChannel(1);
  } else if (k === 'p' || k === 'P' ) {
    e.preventDefault();
    stepChannel(-1);
  } else if (k === 'PageDown' || kc === 34) {
    e.preventDefault();
    pageChannels(1);
  } else if (k === 'PageUp' || kc === 33) {
    e.preventDefault();
    pageChannels(-1);
  } else if (k === 'v' || k === 'V') {
    toggleVideoMode(e.shiftKey);
  } else if (k === 'm' || k === 'M') {
    toggleAudioMode();
  } else if (k === '+' || k === '=' || (!inList && !onVideo && k === 'ArrowUp')) {
    e.preventDefault();
    videoEl.volume = Math.min(1, +(videoEl.volume + 0.05).toFixed(2));
    setStatus(`Volume: ${Math.round(videoEl.volume * 100)}%`);
  } else if (k === '-' || k === '_' || (!inList && !onVideo && k === 'ArrowDown')) {
    e.preventDefault();
    videoEl.volume = Math.max(0, +(videoEl.volume - 0.05).toFixed(2));
    setStatus(`Volume: ${Math.round(videoEl.volume * 100)}%`);
  } else if (k === 'ArrowRight' && onVideo) {
    videoEl.currentTime += 10;
  }
});

player.addEventListener('trackschanged', () => {
  const vSel = document.getElementById('video-select');
  const prevV = vSel.value || 'auto';
  vSel.innerHTML = '<option value="auto">Video: Auto</option><option value="none">No Video</option>';
  player.getVariantTracks().filter(t => t.height).forEach(t => vSel.add(new Option(`${t.height}p (${Math.round(t.bandwidth/1000)} kbps)`, t.id)));
  vSel.value = [...vSel.options].some(o => o.value === prevV) ? prevV : 'auto';
  changeVideo();

  const aSel = document.getElementById('audio-select');
  const prevA = aSel.value || 'auto';
  aSel.innerHTML = '<option value="auto">Audio: Auto</option><option value="none">No Audio</option>';
  player.getAudioLanguages().forEach(l => aSel.add(new Option(`Audio: ${l}`, l)));
  aSel.value = [...aSel.options].some(o => o.value === prevA) ? prevA : 'auto';
});
document.getElementById('m3u-url').value = M3U_URL;
  window.loadVod = async function(cat) {
    const box = document.getElementById('m3u-url');
    box.value = cat ? '/stalker_vod.m3u?cat=' + encodeURIComponent(cat) : '/stalker.m3u';
    await loadFromUrl();
  };
  if (M3U_URL.startsWith('/stalker')) {
  setStatus('Loading VOD & Live TV...');
    fetch('/stalker_vod_cats').then(r => r.json()).catch(() => []).then(cats =>
      Promise.all([
        Promise.resolve(cats),
        fetch('/stalker_vod.m3u?cat=105').then(r => r.text()).catch(() => ''),
        fetch('/stalker.m3u').then(r => r.text()).catch(() => '')
      ])
    ).then(([cats, vTxt, lTxt]) => {
      const vSel = document.getElementById('vod-filter');
      vSel.innerHTML = '<option value="">Live TV Channels</option>';
      cats.forEach(c => vSel.add(new Option(c.title, c.id)));
      vSel.value = '105';
      parseM3U(vTxt + String.fromCharCode(10) + lTxt);
      document.getElementById('group-filter').value = 'VOD';
      filterChannels();
    });
  } else if (M3U_URL) {
    loadFromUrl();
  }
}

function setStatus(msg) { document.getElementById('status').textContent = msg; }
async function loadFromUrl() {
  const url = document.getElementById('m3u-url').value.trim();
  if (!url) return;
  const vs = document.getElementById('vod-filter');
  if (vs) { if (!url.startsWith('/stalker')) { vs.value = ''; vs.style.display = 'none'; } else { vs.style.display = ''; } }
  setStatus('Fetching M3U playlist...');
  try {
    const fetchTarget = url.startsWith('/') ? url : PROXY_URL + encodeURIComponent(url);
    const res = await fetch(fetchTarget);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    parseM3U(await res.text());
  } catch (err) { setStatus('Failed to fetch M3U: ' + err.message); }
}
function loadFromFile(event) {
  const file = event.target.files[0];
  if (!file) return;
  const vs = document.getElementById('vod-filter');
  if (vs) { vs.value = ''; vs.style.display = 'none'; }
  const reader = new FileReader();
  reader.onload = e => parseM3U(e.target.result);
  reader.readAsText(file);
}
function parseM3U(text) {
  channels = []; const groups = new Set();
  const lines = text.split(/\\r?\\n/);
  let current = { name: '', clearKeys: {}, licenseUrl: '', headers: {} };
  for (let line of lines) {
    line = line.trim();
    if (!line) continue;
    if (line.startsWith('#EXTHTTP:')) {
      try { Object.assign(current.headers, JSON.parse(line.slice(9).trim())); } catch {}
    } else if (line.startsWith('#EXTVLCOPT:')) {
      const kv = line.slice(11), eq = kv.indexOf('=');
      if (eq !== -1) {
        const k = kv.slice(0, eq).trim().toLowerCase(), v = kv.slice(eq + 1).trim();
        if (k === 'http-user-agent') current.headers['User-Agent'] = v;
        else if (k.startsWith('http-refer')) current.headers['Referer'] = v;
        else if (k === 'http-origin') current.headers['Origin'] = v;
        else if (k === 'http-cookie') current.headers['Cookie'] = v;
      }
    } else if (line.startsWith('#EXTINF:')) {
      const commaIdx = line.indexOf(',');
      current.name = commaIdx !== -1 ? line.slice(commaIdx + 1).trim() : 'Unknown Channel';
const gm = line.match(/group-title="([^"]*)"/i);
current.group = gm && gm[1].trim() ? gm[1].trim() : 'Uncategorized';
groups.add(current.group);
    } else if (line.includes('license_key=')) {
      const val = line.split('license_key=')[1].trim();
      if (val.startsWith('http') || val.startsWith('data:')) current.licenseUrl = val;
      else if (val.includes(':')) {
        const [kid, key] = val.split(':');
        current.clearKeys[kid.trim().replace(/-/g, '')] = key.trim().replace(/-/g, '');
      }
    } else if (!line.startsWith('#')) {
      const pts = line.split('|'); current.url = pts[0].trim(); if (pts[1]) pts[1].split('&').forEach(p => { const i = p.indexOf('='); if (i !== -1) current.headers[p.slice(0, i).trim()] = decodeURIComponent(p.slice(i + 1).trim()); });
      channels.push(current);
      current = { name: '', clearKeys: {}, licenseUrl: '', headers: {} };
    }
  }
  const gSel = document.getElementById('group-filter');
gSel.innerHTML = '<option value="">All Groups</option>';
[...groups].sort().forEach(g => gSel.add(new Option(g, g)));
filterChannels();
  setStatus(`Loaded ${channels.length} channels. Select a channel to play.`);
}
function renderChannels(list) {
  const container = document.getElementById('channel-list');
  container.innerHTML = '';
  list.forEach((ch, idx) => {
    const div = document.createElement('div');
    div.className = 'channel';
    div.tabIndex = 0;
    div.textContent = `${idx + 1}. ${ch.name}`;
    div.onclick = () => playChannel(ch, div);
    div.onkeydown = e => { if (e.key === 'Enter') playChannel(ch, div); };
    container.appendChild(div);
  });
}
function filterChannels() {
  const q = document.getElementById('search').value.toLowerCase();
  const g = document.getElementById('group-filter').value;
  renderChannels(channels.filter(c => (!g || c.group === g) && c.name.toLowerCase().includes(q)));
}
function changeVideo() {
  const v = document.getElementById('video-select').value;
  document.getElementById('video').style.visibility = v === 'none' ? 'hidden' : 'visible';
  player.configure({ abr: { enabled: v === 'auto' } });
  const list = player.getVariantTracks();
  if (v === 'none') {
    const low = list.find(t => !t.height) || list.sort((a, b) => a.bandwidth - b.bandwidth)[0];
    if (low) player.selectVariantTrack(low, true);
  } else if (v !== 'auto') {
    const m = list.find(t => String(t.id) === v);
    if (m) player.selectVariantTrack(m, true);
  }
}
function changeAudio() {
  const a = document.getElementById('audio-select').value;
  document.getElementById('video').muted = (a === 'none');
  if (a !== 'none' && a !== 'auto') player.selectAudioLanguage(a);
}
function base64UrlToHex(b64url) {
  const b64 = b64url.replace(/-/g, '+').replace(/_/g, '/');
  const pad = b64.length % 4 ? '='.repeat(4 - (b64.length % 4)) : '';
  const bin = atob(b64 + pad);
  let hex = '';
  for (let i = 0; i < bin.length; i++) hex += bin.charCodeAt(i).toString(16).padStart(2, '0');
  return hex;
}
async function resolveClearKeys(ch) {
  const keys = { ...ch.clearKeys };
  if (!ch.licenseUrl) return keys;
  const fetchUrl = ch.licenseUrl.startsWith('data:') ? ch.licenseUrl : PROXY_URL + encodeURIComponent(ch.licenseUrl);
  const res = await fetch(fetchUrl);
  if (!res.ok) throw new Error(`License HTTP ${res.status}`);
  const data = await res.json();
  if (Array.isArray(data.keys)) {
    for (const item of data.keys) {
      if (item.kid && item.k) keys[base64UrlToHex(item.kid)] = base64UrlToHex(item.k);
    }
  } else {
    for (const [k, v] of Object.entries(data)) {
      if (typeof v === 'string') keys[k.replace(/-/g, '')] = v.replace(/-/g, '');
    }
  }
  return keys;
}
let tsPlayer = null, hlsPlayer = null;
async function playChannel(ch, el) {
  if (tsPlayer) { try { tsPlayer.destroy(); } catch {} tsPlayer = null; }
  if (hlsPlayer) { try { hlsPlayer.destroy(); } catch {} hlsPlayer = null; }
  
  document.querySelectorAll('.channel').forEach(c => c.classList.remove('active'));
  el.classList.add('active');
  setStatus('Loading: ' + ch.name);
  try { activeQueryString = new URL(ch.url, window.location.origin).search; } catch { activeQueryString = ""; }
  activeHeaders = Object.keys(ch.headers || {}).length ? '&headers=' + encodeURIComponent(JSON.stringify(ch.headers)) : '';
  player.resetConfiguration();
  try {
    const clearKeys = await resolveClearKeys(ch);
    if (Object.keys(clearKeys).length > 0) player.configure({ drm: { clearKeys } });
    try {
  const isHevc = /hevc|h265/i.test(ch.name);
  const playUrl = isHevc ? (ch.url.startsWith('/') ? ch.url + (ch.url.includes('?') ? '&ff=1' : '?ff=1') : PROXY_URL + encodeURIComponent(ch.url) + '&ff=1') : ch.url;
  currentChUrl = playUrl;
  if (isHevc) { await player.unload(); setStatus('Transcoding HEVC/AC-3 via FFmpeg: ' + ch.name); } else { fetch('/ff_stop').catch(() => {}); }
  await player.load(playUrl);
} catch (shakaErr) {
  if (false && window.mpegts && mpegts.getFeatureList().mseLivePlayback) {
    await player.unload();
    const vid = document.getElementById('video'); vid.removeAttribute('src'); vid.load();
    vid.muted = false;
    tsPlayer = mpegts.createPlayer({ type: 'mpegts', isLive: true, url: ch.url });
    tsPlayer.on(mpegts.Events.ERROR, (errType, errDetail) => setStatus(`Stream Error: ${errType} (${errDetail})`));
    tsPlayer.attachMediaElement(vid);
    tsPlayer.load();
    try { await tsPlayer.play(); } catch (pe) { if (pe.name !== 'AbortError') throw pe; }
  } else if (document.getElementById('video').canPlayType('application/vnd.apple.mpegurl')) {
  await player.unload();
  const vid = document.getElementById('video');
  vid.src = ch.url;
  await vid.play();
} else if (window.Hls && Hls.isSupported()) {
      await player.unload();
      const vid = document.getElementById('video');
      hlsPlayer = new Hls({ enableWorker: true, lowLatencyMode: false });
      hlsPlayer.loadSource(ch.url);
      hlsPlayer.attachMedia(vid);
      await new Promise((res, rej) => {
        hlsPlayer.on(Hls.Events.MANIFEST_PARSED, () => { setStatus('Playing (HLS.js): ' + ch.name); vid.play().then(res).catch(rej); });
        hlsPlayer.on(Hls.Events.ERROR, (_, d) => { if (d.fatal) rej(new Error(d.details)); });
      });
    } else {
      await player.unload();
      const vid = document.getElementById('video');
      vid.src = ch.url;
      await vid.play();
    }
}

    setStatus('Playing: ' + ch.name);
  } catch (e) { setStatus(`Failed (${ch.name}): ${e.message || 'Error ' + e.code}`); }
}
function waitForShaka() {
  if (typeof shaka !== 'undefined') initApp();
  else setTimeout(waitForShaka, 100);
}
window.addEventListener('beforeunload', () => navigator.sendBeacon('/ff_stop'));
waitForShaka();
</script>
</body>
</html>""".replace("__M3U_URL__", "/stalker_vod.m3u?cat=105" if PORTAL else M3U_URL)


class ProxyHandler(http.server.BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        if "body" in locals(): self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.send_header("Access-Control-Allow-Methods",
                         "GET, HEAD, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers()

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        self.do_GET()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        target = params.get("url", [None])[0]
        extra_hdrs = params.get("headers", [None])[0]
        if parsed.path == "/ff_stop":
            stop_ff()
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            return

        if parsed.path.startswith("/_ff_out/"):
            touch_ff()
            fp = parsed.path.lstrip("/")
            if os.path.isfile(fp):
                data = open(fp, "rb").read()
                self.send_response(200)
                self.send_header("Content-Type", "application/x-mpegurl" if fp.endswith(".m3u8") else "video/mp4")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                if self.command != "HEAD": self.wfile.write(data)
                return

        if parsed.path == "/stalker.m3u" and PORTAL:
            raw_g = stalker_req({"type": "itv", "action": "get_genres", "JsHttpRequest": "1-xml"}); gmap = {str(g.get("id")): g.get("title", "General") for g in (raw_g if isinstance(raw_g, list) else raw_g.get("data", [])) if isinstance(g, dict)}
            chans = stalker_req({"type": "itv", "action": "get_all_channels", "JsHttpRequest": "1-xml"}).get("data", [])
            out_m3u = ("#EXTM3U\n" + "\n".join(f'#EXTINF:-1 group-title="{gmap.get(str(c.get("tv_genre_id")), "General")}",{c.get("name")}\n/stalker_play.m3u8?cmd={urllib.parse.quote(c.get("cmd", ""), safe="")}' for c in chans if (c.get("cmd") or "").strip())).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-mpegurl")
            self.send_header("Content-Length", str(len(out_m3u)))
            self.end_headers()
            self.wfile.write(out_m3u)
            return

        if parsed.path == "/stalker_vod_cats" and PORTAL:
            raw_v = stalker_req({"type": "vod", "action": "get_categories", "JsHttpRequest": "1-xml"})
            v_list = raw_v if isinstance(raw_v, list) else raw_v.get("data", [])
            data = json.dumps([{"id": str(x.get("id")), "title": x.get("title", "VOD")} for x in v_list if isinstance(x, dict)]).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)
            return

        if parsed.path == "/stalker_vod.m3u" and PORTAL:
            cat = params.get("cat", ["*"])[0]
            items = []
            pg = 1
            while True:
                res = stalker_req({"type": "vod", "action": "get_ordered_list", "category": cat, "genre": "*", "sortby": "added", "p": str(pg), "JsHttpRequest": "1-xml"})
                if not isinstance(res, dict):
                    break
                batch = res.get("data", [])
                if not batch:
                    break
                items.extend(batch)
                total = int(res.get("total_items", 0) or 0)
                if total and len(items) >= total:
                    break
                pg += 1
                if pg >= (20 if cat == "*" else 200):
                    break
            m3u = ["#EXTM3U"] + [f'#EXTINF:-1 group-title="VOD",{x.get("name")}\n/stalker_play.m3u8?kind=vod&cmd={urllib.parse.quote(x.get("cmd") or ("/media/file_" + str(x.get("id")) + ".mpg"), safe="")}' for x in items]
            out_m3u = "\n".join(m3u).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-mpegurl")
            self.send_header("Content-Length", str(len(out_m3u)))
            self.end_headers()
            self.wfile.write(out_m3u)
            return

        if parsed.path.startswith("/stalker_play") and PORTAL:
          with (FF_LOCK if params.get("ff", ["0"])[0] == "1" else threading.Lock()):
            if params.get("ff", ["0"])[0] == "1":
                m3u_p = start_ff("", key=params.get("cmd", [""])[0])
                if not m3u_p and FF_PROC and FF_PROC.poll() is None and FF_KEY == params.get("cmd", [""])[0]:
                    m3u_p = f"{FF_OUT}/s{FF_SEQ}/live.m3u8"
                if m3u_p and os.path.isfile(m3u_p):
                    txt = open(m3u_p, "r", encoding="utf-8").read()
                    base_p = "/" + os.path.dirname(m3u_p) + "/"
                    body = ("\n".join(base_p + ln.strip() if ln.strip() and not ln.strip().startswith("#") else ln.replace('URI="init.mp4"', f'URI="{base_p}init.mp4"').replace('URI="init.mp4"', f'URI="{base_p}init.mp4"') for ln in txt.splitlines())).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/x-mpegurl")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    if self.command != "HEAD":
                        self.wfile.write(body)
                    return
            cmd_val = params.get("cmd", [""])[0]
            if params.get("kind", ["itv"])[0] == "vod":
                target = resolve_vod_target(cmd_val)
            else:
                q = {"type": "itv", "action": "create_link", "cmd": cmd_val, "series": "", "forced_storage": "0", "disable_ad": "0", "JsHttpRequest": "1-xml"}
                res = stalker_req(q) or (stalker_login() or stalker_req(q))
                cu = res.get("cmd", "") if isinstance(res, dict) else ""
                target = cu.split(" ", 1)[1].strip() if " " in cu else cu.strip()

        if not target:
            if parsed.path == "/":
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                self.wfile.write(HTML_PAGE.encode("utf-8"))
                return
            self.send_response(404)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            self.wfile.write(b"Empty stream URL from portal")
            return

        is_stalker = self.path.startswith("/stalker_play")
        if False:
            self.send_response(302)
            self.send_header("Location", target)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            return
        req_hdrs = {"User-Agent": "OTT Navigator/1.6.7.4 (Linux;Android 11)", "Accept": "*/*"}
        if is_stalker:
            req_hdrs.update({"User-Agent": "Mozilla/5.0 (QtEmbedded; U; Linux; C) MAG200 stbapp ver: 2 rev: 250 Safari/533.3", "X-User-Agent": "Model: MAG250; Link: WiFi", "Referer": PORTAL.rstrip("/") + "/", "Cookie": f"mac={urllib.parse.quote(MAC)}; stb_lang=en; timezone=Asia%2FKolkata"})
        print("STREAM TARGET:", repr(target))
        if params.get("ff", ["0"])[0] == "1" and target:
            m3u_path = start_ff(target, key=params.get("cmd", [target])[0])
            if m3u_path and os.path.isfile(m3u_path):
                txt = open(m3u_path, "r", encoding="utf-8").read()
                base_p = "/" + os.path.dirname(m3u_path) + "/"
                txt = "\n".join(base_p + ln.strip() if ln.strip() and not ln.strip().startswith("#") else ln.replace('URI="init.mp4"', f'URI="{base_p}init.mp4"').replace('URI="init.mp4"', f'URI="{base_p}init.mp4"') for ln in txt.splitlines())
                body = txt.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/x-mpegurl")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
                return


        req = urllib.request.Request(target, headers=req_hdrs)

        if extra_hdrs:
            try:
                for hk, hv in json.loads(extra_hdrs).items():
                    req.add_header(hk, hv)
            except Exception:
                pass
        try:
            try:
                resp = urllib.request.urlopen(req, timeout=30)
            except urllib.error.HTTPError as he:
                if he.code == 403 and is_stalker:
                    resp = None
                    for alt_ua in ("Lavf/58.76.100", "VLC/3.0.18 LibVLC/3.0.18", "Mozilla/5.0"):
                        try:
                            alt_req = urllib.request.Request(target, headers={"User-Agent": alt_ua, "Accept": "*/*"})
                            resp = urllib.request.urlopen(alt_req, timeout=30)
                            req_hdrs = {"User-Agent": alt_ua, "Accept": "*/*"}
                            break
                        except Exception:
                            pass
                    if resp is None:
                        raise
                else:
                    raise
            with resp:
                ctype = resp.headers.get("Content-Type", "application/octet-stream")
                final_url = resp.geturl()
                if not (".m3u8" in final_url or ".mpd" in final_url or "mpegurl" in ctype.lower() or "dash+xml" in ctype.lower()):
                    self.send_response(resp.status)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Access-Control-Allow-Origin", "*")
                    if resp.headers.get("Content-Length"):
                        self.send_header("Content-Length", resp.headers.get("Content-Length"))
                    self.end_headers()
                    if self.command != "HEAD":
                        while True:
                            chunk = resp.read(65536)
                            if not chunk:
                                break
                            self.wfile.write(chunk)
                    return
                body = resp.read()
                ctype = resp.headers.get("Content-Type", "application/octet-stream")
                final_url = resp.geturl()
                base_dir = final_url.rsplit("/", 1)[0] + "/"
                host = self.headers.get("Host", "localhost:8080")
                if ".m3u8" in final_url or "mpegurl" in ctype.lower():
                    text = body.decode("utf-8", errors="replace")
                    rewritten = []
                    for line in text.splitlines():
                        s = line.strip()
                        if not s:
                            rewritten.append(line)
                        elif s.startswith("#"):
                            rewritten.append(re.sub(
                                r'URI="([^"]+)"',
                                lambda m: f'URI="{urllib.parse.urljoin(final_url, m.group(1))}"',
                                line
                            ))
                        else:
                            abs_u = urllib.parse.urljoin(final_url, s)
                            if False:
                                sub_req = urllib.request.Request(abs_u, headers=req_hdrs)
                                with urllib.request.urlopen(sub_req, timeout=30) as sub_r:
                                    sub_url = sub_r.geturl()
                                    sub_txt = sub_r.read().decode("utf-8", errors="replace")
                                sub_lines = []
                                for sl in sub_txt.splitlines():
                                    ss = sl.strip()
                                    if not ss or ss.startswith("#"):
                                        sub_lines.append(re.sub(r'URI="([^"]+)"', lambda m: f'URI="/?url={urllib.parse.quote(urllib.parse.urljoin(sub_url, m.group(1)), safe="")}"', sl))
                                    else:
                                        seg_u = urllib.parse.urljoin(sub_url, ss)
                                        sub_lines.append(f"/?url={urllib.parse.quote(seg_u, safe='')}")
                                body = "\n".join(sub_lines).encode("utf-8")
                                rewritten = None
                                break
                            rewritten.append(f"/?url={urllib.parse.quote(abs_u, safe='')}")
                    if rewritten is not None:
                        body = "\n".join(rewritten).encode("utf-8")
                self.send_response(resp.status)
                self.send_header("Content-Type", ctype)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Connection", "close")
                self.end_headers()
                if self.command != "HEAD":
                    self.wfile.write(body)
        except Exception as e:
            import traceback; traceback.print_exc()
            err = str(e).encode("utf-8")
            self.send_response(502)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Content-Length", str(len(err)))
            self.send_header("Connection", "close")
            self.end_headers()
            self.wfile.write(err)

port = int(os.environ.get("PORT", 8080))
print(f"Player running on port {port}")
http.server.ThreadingHTTPServer(
    ("0.0.0.0", port), ProxyHandler).serve_forever()
