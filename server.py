import os
import re
import http.server
import urllib.request
import urllib.parse

M3U_URL = "https://8088y.dpdns.org/testing.m3u"

HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Silk M3U ClearKey & HLS Player</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/shaka-player/4.11.2/shaka-player.compiled.js"></script>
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
</style>
</head>
<body>
<div id="sidebar">
  <div id="controls">
    <input type="text" id="m3u-url" placeholder="M3U Playlist URL...">
    <button onclick="loadFromUrl()">Reload M3U URL</button>
    <input type="file" id="m3u-file" accept=".m3u,.m3u8" onchange="loadFromFile(event)">
    <input type="text" id="search" placeholder="Filter channels..." oninput="filterChannels()">
<select id="group-filter" onchange="filterChannels()"><option value="">All Groups</option></select>
<select id="video-select" onchange="changeVideo()"><option value="none" selected>No Video</option><option value="auto">Video: Auto</option></select>
<select id="audio-select" onchange="changeAudio()"><option value="auto">Audio: Auto</option><option value="none">No Audio</option></select>
<div id="kbd-help" style="font-size:11px;color:#bbb;background:#181818;padding:6px 8px;border-radius:4px;line-height:1.5;margin-top:4px;border:1px solid #333;">
  <b style="color:#fff;">Shortcuts:</b>
  <b>N / P</b> Next/Prev Ch &bull;
  <b>V</b> Video On/Off &bull;
  <b>+ / -</b> Vol &bull;
  <b>M</b> Mute &bull;
  <b>&larr; / &rarr;</b> Seek 10s
</div>
  </div>
  <div id="channel-list"></div>
</div>
<div id="player-wrap">
  <div id="status">Initializing player...</div>
  <video id="video" controls autoplay></video>
</div>
<script>
const M3U_URL = "__M3U_URL__";
const PROXY_URL = window.location.origin + "/?url=";
let player, channels = [], activeQueryString = "";

function initApp() {
  shaka.polyfill.installAll();
  player = new shaka.Player(document.getElementById('video'));
  player.addEventListener('error', e => setStatus(`Playback Error (${e.detail.code}): ${e.detail.message}`));
  player.getNetworkingEngine().registerRequestFilter((type, request) => {
    request.uris = request.uris.map(uri => {
      if (uri.startsWith(PROXY_URL) || uri.startsWith('data:') || uri.startsWith('blob:')) return uri;

      // Bypass Render proxy for /jtvp/ manifests & segments so the browser uses your Indian IP directly
      if (uri.includes('/jtvp/') || uri.includes('jiotv')) {
        try {
          const u = new URL(uri);
          if (!u.search && activeQueryString) u.search = activeQueryString;
          return u.href;
        } catch {
          return uri;
        }
      }

      // Route all other channels (/sxt/, etc.) through Render proxy
      try {
        const u = new URL(uri);
        if (!u.search && activeQueryString) u.search = activeQueryString;
        return PROXY_URL + encodeURIComponent(u.href);
      } catch {
        return PROXY_URL + encodeURIComponent(uri);
      }
    });
  });
  const videoEl = document.getElementById('video');
videoEl.volume = 0.2;
videoEl.style.visibility = 'hidden';

document.getElementById('channel-list').addEventListener('keydown', e => {
  if (e.key === 'ArrowDown') { e.preventDefault(); e.target.nextElementSibling?.focus(); }
  if (e.key === 'ArrowUp') { e.preventDefault(); e.target.previousElementSibling?.focus(); }
});

function stepChannel(delta) {
  const items = [...document.querySelectorAll('#channel-list .channel')];
  if (!items.length) return;
  const activeIdx = items.findIndex(el => el.classList.contains('active'));
  const nextIdx = activeIdx === -1 ? 0 : (activeIdx + delta + items.length) % items.length;
  items[nextIdx].click();
  items[nextIdx].scrollIntoView({ block: 'nearest' });
}

document.addEventListener('keydown', e => {
  const tag = document.activeElement.tagName;
  const inList = document.activeElement.classList.contains('channel');
  if (['INPUT', 'SELECT', 'TEXTAREA'].includes(tag)) return;

  if (e.key === 'n' || e.key === 'N' || e.key === 'PageDown') {
    e.preventDefault();
    stepChannel(1);
  } else if (e.key === 'p' || e.key === 'P' || e.key === 'PageUp') {
    e.preventDefault();
    stepChannel(-1);
  } else if (e.key === 'v' || e.key === 'V') {
    const vSel = document.getElementById('video-select');
    if (e.shiftKey && vSel.options.length > 1) {
      vSel.selectedIndex = (vSel.selectedIndex + 1) % vSel.options.length;
    } else {
      vSel.value = vSel.value === 'none' ? 'auto' : 'none';
    }
    changeVideo();
    setStatus('Video: ' + vSel.options[vSel.selectedIndex].text);
  } else if (e.key === 'm' || e.key === 'M') {
    const aSel = document.getElementById('audio-select');
    aSel.value = aSel.value === 'none' ? 'auto' : 'none';
    changeAudio();
    setStatus('Audio: ' + aSel.options[aSel.selectedIndex].text);
  } else if (e.key === '+' || e.key === '=' || (!inList && e.key === 'ArrowUp')) {
    e.preventDefault();
    videoEl.volume = Math.min(1, +(videoEl.volume + 0.05).toFixed(2));
    setStatus(`Volume: ${Math.round(videoEl.volume * 100)}%`);
  } else if (e.key === '-' || e.key === '_' || (!inList && e.key === 'ArrowDown')) {
    e.preventDefault();
    videoEl.volume = Math.max(0, +(videoEl.volume - 0.05).toFixed(2));
    setStatus(`Volume: ${Math.round(videoEl.volume * 100)}%`);
  } else if (e.key === 'ArrowRight') {
    videoEl.currentTime += 10;
  } else if (e.key === 'ArrowLeft') {
    videoEl.currentTime = Math.max(0, videoEl.currentTime - 10);
  }
});

player.addEventListener('trackschanged', () => {
  const vSel = document.getElementById('video-select');
  const prevV = vSel.value || 'none';
  vSel.innerHTML = '<option value="none">No Video</option><option value="auto">Video: Auto</option>';
  player.getVariantTracks().filter(t => t.height).forEach(t => vSel.add(new Option(`${t.height}p (${Math.round(t.bandwidth/1000)} kbps)`, t.id)));
  vSel.value = [...vSel.options].some(o => o.value === prevV) ? prevV : 'none';
  changeVideo();

  const aSel = document.getElementById('audio-select');
  const prevA = aSel.value || 'auto';
  aSel.innerHTML = '<option value="auto">Audio: Auto</option><option value="none">No Audio</option>';
  player.getAudioLanguages().forEach(l => aSel.add(new Option(`Audio: ${l}`, l)));
  aSel.value = [...aSel.options].some(o => o.value === prevA) ? prevA : 'auto';
});
document.getElementById('m3u-url').value = M3U_URL;
  if (M3U_URL) loadFromUrl();
}
function setStatus(msg) { document.getElementById('status').textContent = msg; }
async function loadFromUrl() {
  const url = document.getElementById('m3u-url').value.trim();
  if (!url) return;
  setStatus('Fetching M3U playlist...');
  try {
    const res = await fetch(PROXY_URL + encodeURIComponent(url));
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    parseM3U(await res.text());
  } catch (err) { setStatus('Failed to fetch M3U: ' + err.message); }
}
function loadFromFile(event) {
  const file = event.target.files[0];
  if (!file) return;
  const reader = new FileReader();
  reader.onload = e => parseM3U(e.target.result);
  reader.readAsText(file);
}
function parseM3U(text) {
  channels = []; const groups = new Set();
  const lines = text.split(/\\r?\\n/);
  let current = { name: '', clearKeys: {}, licenseUrl: '' };
  for (let line of lines) {
    line = line.trim();
    if (!line) continue;
    if (line.startsWith('#EXTINF:')) {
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
      current.url = line.split('|')[0].trim();
      channels.push(current);
      current = { name: '', clearKeys: {}, licenseUrl: '' };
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
async function playChannel(ch, el) {
  document.querySelectorAll('.channel').forEach(c => c.classList.remove('active'));
  el.classList.add('active');
  setStatus('Loading: ' + ch.name);
  try { activeQueryString = new URL(ch.url).search; } catch { activeQueryString = ""; }
  player.resetConfiguration();
  try {
    const clearKeys = await resolveClearKeys(ch);
    if (Object.keys(clearKeys).length > 0) player.configure({ drm: { clearKeys } });
    await player.load(ch.url);
    setStatus('Playing: ' + ch.name);
  } catch (e) { setStatus(`Failed (${ch.name}): ${e.message || 'Error ' + e.code}`); }
}
function waitForShaka() {
  if (typeof shaka !== 'undefined') initApp();
  else setTimeout(waitForShaka, 100);
}
waitForShaka();
</script>
</body>
</html>""".replace("__M3U_URL__", M3U_URL)

class ProxyHandler(http.server.BaseHTTPRequestHandler):
    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, HEAD, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.end_headers()

    def do_HEAD(self):
        self.do_GET()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        target = params.get("url", [None])[0]

        if not target:
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))
            return

        req = urllib.request.Request(
            target,
            headers={
                "User-Agent": "OTT Navigator/1.6.7.4 (Linux;Android 11)",
                "Accept": "*/*"
            }
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = resp.read()
                ctype = resp.headers.get("Content-Type", "application/octet-stream")
                final_url = resp.geturl()
                base_dir = final_url.rsplit("/", 1)[0] + "/"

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
                            rewritten.append(urllib.parse.urljoin(final_url, s))
                    body = "\n".join(rewritten).encode("utf-8")

                if ".mpd" in final_url or "dash+xml" in ctype:
                    text = body.decode("utf-8", errors="replace")
                    if "<BaseURL>" not in text:
                        idx = text.find(">", text.find("<MPD"))
                        if idx != -1:
                            text = text[:idx+1] + f"\n  <BaseURL>{base_dir}</BaseURL>" + text[idx+1:]
                    body = text.encode("utf-8")

                self.send_response(resp.status)
                self.send_header("Content-Type", ctype)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)
        except BrokenPipeError:
            pass
        except urllib.error.HTTPError as e:
            try:
                self.send_response(e.code)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(e.read())
            except BrokenPipeError:
                pass
        except Exception as e:
            try:
                self.send_response(502)
                self.end_headers()
                self.wfile.write(str(e).encode("utf-8"))
            except BrokenPipeError:
                pass

port = int(os.environ.get("PORT", 8080))
print(f"Player running on port {port}")
http.server.ThreadingHTTPServer(("0.0.0.0", port), ProxyHandler).serve_forever()
