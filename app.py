#!/usr/bin/env python3
"""
YTMusic Server - Download YouTube audio and stream to iPhone podcast app
Run: python3 app.py
"""

import os
import re
import json
import threading
import subprocess
from pathlib import Path
from flask import Flask, request, jsonify, send_from_directory, Response

app = Flask(__name__)

MUSIC_DIR = Path.home() / "youtube-music"
MUSIC_DIR.mkdir(exist_ok=True)

# In-memory job store: { job_id: { status, progress, title, filename, error } }
jobs = {}
job_lock = threading.Lock()

# ── HTML UI ────────────────────────────────────────────────────────────────────

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover"/>
<title>YT Music</title>
<link rel="preconnect" href="https://fonts.googleapis.com"/>
<link href="https://fonts.googleapis.com/css2?family=Space+Mono:wght@400;700&family=Syne:wght@400;700;800&display=swap" rel="stylesheet"/>
<style>
  :root {
    --bg: #0a0a0a;
    --surface: #141414;
    --border: #242424;
    --accent: #c8f135;
    --accent2: #f13567;
    --text: #f0f0f0;
    --muted: #666;
    --radius: 12px;
  }
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
  html, body { height: 100%; background: var(--bg); color: var(--text); font-family: 'Syne', sans-serif; }

  body {
    min-height: 100dvh;
    padding: env(safe-area-inset-top, 16px) 16px env(safe-area-inset-bottom, 24px);
    display: flex;
    flex-direction: column;
    gap: 20px;
    max-width: 480px;
    margin: 0 auto;
  }

  header {
    padding-top: 20px;
    display: flex;
    align-items: baseline;
    gap: 10px;
  }
  header h1 {
    font-size: 1.7rem;
    font-weight: 800;
    letter-spacing: -0.03em;
    line-height: 1;
  }
  header h1 span { color: var(--accent); }
  header small {
    font-family: 'Space Mono', monospace;
    font-size: 0.6rem;
    color: var(--muted);
    letter-spacing: 0.1em;
  }

  .card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 16px;
  }

  .card-label {
    font-family: 'Space Mono', monospace;
    font-size: 0.6rem;
    letter-spacing: 0.15em;
    color: var(--muted);
    text-transform: uppercase;
    margin-bottom: 10px;
  }

  .input-row {
    display: flex;
    gap: 8px;
    align-items: stretch;
  }

  input[type="url"] {
    flex: 1;
    background: var(--bg);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 12px 14px;
    color: var(--text);
    font-family: 'Space Mono', monospace;
    font-size: 0.75rem;
    outline: none;
    transition: border-color 0.2s;
    min-width: 0;
  }
  input[type="url"]:focus { border-color: var(--accent); }
  input[type="url"]::placeholder { color: var(--muted); }

  button.dl-btn {
    background: var(--accent);
    color: #0a0a0a;
    border: none;
    border-radius: 8px;
    padding: 12px 18px;
    font-family: 'Syne', sans-serif;
    font-weight: 700;
    font-size: 0.85rem;
    cursor: pointer;
    white-space: nowrap;
    transition: opacity 0.15s, transform 0.1s;
    flex-shrink: 0;
  }
  button.dl-btn:active { opacity: 0.8; transform: scale(0.97); }
  button.dl-btn:disabled { opacity: 0.4; cursor: not-allowed; }

  /* Jobs list */
  #jobs-section { display: flex; flex-direction: column; gap: 10px; }

  .job {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px 16px;
    display: flex;
    flex-direction: column;
    gap: 8px;
    animation: slideIn 0.25s ease;
  }
  @keyframes slideIn {
    from { opacity: 0; transform: translateY(-8px); }
    to   { opacity: 1; transform: translateY(0); }
  }

  .job-title {
    font-weight: 700;
    font-size: 0.9rem;
    line-height: 1.3;
    word-break: break-word;
  }
  .job-title.placeholder { color: var(--muted); font-style: italic; font-weight: 400; }

  .progress-wrap {
    height: 3px;
    background: var(--border);
    border-radius: 99px;
    overflow: hidden;
  }
  .progress-bar {
    height: 100%;
    background: var(--accent);
    border-radius: 99px;
    transition: width 0.3s ease;
    width: 0%;
  }
  .progress-bar.indeterminate {
    width: 40%;
    animation: slide 1.2s ease-in-out infinite;
  }
  @keyframes slide {
    0%   { transform: translateX(-100%); }
    100% { transform: translateX(350%); }
  }
  .progress-bar.error { background: var(--accent2); width: 100%; }
  .progress-bar.done  { background: var(--accent); width: 100%; }

  .job-status {
    font-family: 'Space Mono', monospace;
    font-size: 0.6rem;
    color: var(--muted);
    letter-spacing: 0.05em;
  }
  .job-status.done  { color: var(--accent); }
  .job-status.error { color: var(--accent2); }

  .copy-btn {
    align-self: flex-start;
    background: transparent;
    border: 1px solid var(--accent);
    color: var(--accent);
    border-radius: 6px;
    padding: 7px 14px;
    font-family: 'Space Mono', monospace;
    font-size: 0.65rem;
    letter-spacing: 0.08em;
    cursor: pointer;
    transition: background 0.15s, color 0.15s, transform 0.1s;
  }
  .copy-btn:active { transform: scale(0.96); }
  .copy-btn.copied { background: var(--accent); color: #0a0a0a; }

  /* Track library */
  #library { display: flex; flex-direction: column; gap: 1px; }
  .track {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: var(--radius);
    padding: 14px 16px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
    animation: slideIn 0.2s ease;
  }
  .track-name {
    font-size: 0.82rem;
    font-weight: 600;
    flex: 1;
    min-width: 0;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .track .copy-btn { flex-shrink: 0; }

  .empty {
    font-family: 'Space Mono', monospace;
    font-size: 0.65rem;
    color: var(--muted);
    text-align: center;
    padding: 20px 0;
    letter-spacing: 0.08em;
  }

  footer {
    margin-top: auto;
    font-family: 'Space Mono', monospace;
    font-size: 0.55rem;
    color: var(--muted);
    text-align: center;
    letter-spacing: 0.08em;
    padding-bottom: 8px;
  }
</style>
</head>
<body>

<header>
  <h1>YT<span>Music</span></h1>
  <small>POCKET STREAMER</small>
</header>

<!-- Submit -->
<div class="card">
  <div class="card-label">YouTube URL</div>
  <div class="input-row">
    <input type="url" id="url-input" placeholder="https://youtube.com/watch?v=..." autocomplete="off" autocorrect="off" spellcheck="false"/>
    <button class="dl-btn" id="dl-btn" onclick="submitDownload()">Get</button>
  </div>
</div>

<!-- Active jobs -->
<div id="jobs-section"></div>

<!-- Library -->
<div class="card">
  <div class="card-label">Library — tap to copy stream URL</div>
  <div id="library"><div class="empty">NO TRACKS YET</div></div>
</div>

<footer>serving on :8765 · tailscale for remote access</footer>

<script>
const BASE = window.location.origin;
let pollers = {};

async function submitDownload() {
  const input = document.getElementById('url-input');
  const btn   = document.getElementById('dl-btn');
  const url   = input.value.trim();
  if (!url) return;

  btn.disabled = true;
  input.value  = '';

  try {
    const res  = await fetch('/api/download', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ url })
    });
    const data = await res.json();
    if (data.job_id) addJobCard(data.job_id);
    else alert(data.error || 'Failed to start download');
  } catch(e) {
    alert('Server error: ' + e.message);
  } finally {
    btn.disabled = false;
  }
}

function addJobCard(jobId) {
  const section = document.getElementById('jobs-section');
  const div = document.createElement('div');
  div.className = 'job';
  div.id = 'job-' + jobId;
  div.innerHTML = `
    <div class="job-title placeholder" id="jt-${jobId}">Fetching info…</div>
    <div class="progress-wrap"><div class="progress-bar indeterminate" id="jp-${jobId}"></div></div>
    <div class="job-status" id="js-${jobId}">starting</div>
  `;
  section.prepend(div);
  pollJob(jobId);
}

function pollJob(jobId) {
  pollers[jobId] = setInterval(async () => {
    try {
      const res  = await fetch('/api/status/' + jobId);
      const data = await res.json();
      updateJob(jobId, data);
      if (data.status === 'done' || data.status === 'error') {
        clearInterval(pollers[jobId]);
        if (data.status === 'done') {
          setTimeout(() => {
            document.getElementById('job-' + jobId)?.remove();
            loadLibrary();
          }, 2500);
        }
      }
    } catch(e) {}
  }, 800);
}

function updateJob(jobId, data) {
  const titleEl  = document.getElementById('jt-' + jobId);
  const barEl    = document.getElementById('jp-' + jobId);
  const statusEl = document.getElementById('js-' + jobId);
  if (!titleEl) return;

  if (data.title) {
    titleEl.textContent = data.title;
    titleEl.classList.remove('placeholder');
  }

  statusEl.textContent = data.progress || data.status;

  if (data.status === 'done') {
    barEl.className = 'progress-bar done';
    statusEl.className = 'job-status done';
    statusEl.textContent = '✓ ready in library';
  } else if (data.status === 'error') {
    barEl.className = 'progress-bar error';
    statusEl.className = 'job-status error';
    statusEl.textContent = '✗ ' + (data.error || 'error');
  } else {
    barEl.className = 'progress-bar indeterminate';
  }
}

async function loadLibrary() {
  const res    = await fetch('/api/tracks');
  const tracks = await res.json();
  const lib    = document.getElementById('library');

  if (!tracks.length) {
    lib.innerHTML = '<div class="empty">NO TRACKS YET</div>';
    return;
  }

  lib.innerHTML = '';
  tracks.forEach(t => {
    const streamUrl = BASE + '/stream/' + t.filename.split('/').map(encodeURIComponent).join('/');
    const div = document.createElement('div');
    div.className = 'track';
    div.innerHTML = `
      <div class="track-name" title="${t.title}">${t.title}</div>
      <button class="copy-btn" onclick="copyUrl(this, '${streamUrl}')">COPY URL</button>
    `;
    lib.appendChild(div);
  });
}

async function copyUrl(btn, url) {
  try {
    await navigator.clipboard.writeText(url);
  } catch(e) {
    // iOS fallback
    const ta = document.createElement('textarea');
    ta.value = url;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.focus(); ta.select();
    document.execCommand('copy');
    document.body.removeChild(ta);
  }
  btn.textContent = 'COPIED!';
  btn.classList.add('copied');
  setTimeout(() => { btn.textContent = 'COPY URL'; btn.classList.remove('copied'); }, 2000);
}

// Allow Enter key to submit
document.getElementById('url-input').addEventListener('keydown', e => {
  if (e.key === 'Enter') submitDownload();
});

// Load library on start
loadLibrary();
</script>
</body>
</html>"""


# ── Routes ─────────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    return Response(HTML, mimetype="text/html")


@app.route("/api/download", methods=["POST"])
def api_download():
    data = request.get_json(silent=True) or {}
    url  = (data.get("url") or "").strip()
    if not url:
        return jsonify({"error": "No URL provided"}), 400

    import uuid
    job_id = uuid.uuid4().hex[:8]
    with job_lock:
        jobs[job_id] = {"status": "starting", "progress": "starting", "title": None, "filename": None, "error": None}

    t = threading.Thread(target=download_worker, args=(job_id, url), daemon=True)
    t.start()
    return jsonify({"job_id": job_id})


@app.route("/api/status/<job_id>")
def api_status(job_id):
    with job_lock:
        job = jobs.get(job_id)
    if not job:
        return jsonify({"error": "Not found"}), 404
    return jsonify(job)


@app.route("/api/tracks")
def api_tracks():
    tracks = []
    for f in sorted(MUSIC_DIR.glob("*.mp3"), key=lambda x: x.stat().st_mtime, reverse=True):
        tracks.append({"filename": f.name, "title": f.stem})
    return jsonify(tracks)


@app.route("/stream/<path:filename>")
def stream_file(filename):
    import urllib.parse
    # Decode percent-encoded characters (e.g. %20 -> space, %EF%BD%9C -> ｜)
    filename = urllib.parse.unquote(filename)
    filename = os.path.basename(filename)
    filepath = MUSIC_DIR / filename
    # 1. Exact match after decoding
    if filepath.exists():
        return send_from_directory(MUSIC_DIR, filename)
    # 2. Normalize: strip all non-alphanumeric for loose comparison
    def normalize(s):
        return re.sub(r"[^\w]", "", s).lower()
    norm_req = normalize(filename)
    matches = sorted(MUSIC_DIR.glob("*.mp3"), key=lambda x: x.stat().st_mtime, reverse=True)
    for m in matches:
        if normalize(m.stem) == norm_req:
            return send_from_directory(MUSIC_DIR, m.name)
    # 3. Partial match — first word of request matches first word of file
    for m in matches:
        req_words = filename.lower().split()[:3]
        file_words = m.stem.lower().split()[:3]
        if req_words and req_words[0] in m.stem.lower():
            return send_from_directory(MUSIC_DIR, m.name)
    # 4. Most recently downloaded as last resort
    if matches:
        return send_from_directory(MUSIC_DIR, matches[0].name)
    return jsonify({"error": f"File not found: {filename}"}), 404


@app.route("/api/files")
def api_files():
    """Debug — returns exact filenames on disk so you can verify URLs"""
    files = [f.name for f in sorted(MUSIC_DIR.glob("*.mp3"), key=lambda x: x.stat().st_mtime, reverse=True)]
    return jsonify(files)


# ── Download worker ─────────────────────────────────────────────────────────────

def set_job(job_id, **kwargs):
    with job_lock:
        jobs[job_id].update(kwargs)


def download_worker(job_id, url):
    set_job(job_id, status="fetching", progress="fetching metadata…")

    cmd = [
        "yt-dlp",
        "-x", "--audio-format", "mp3", "--audio-quality", "0",
        "--no-playlist",
        "--newline",
        "--js-runtimes", "node",             # required on Pi — uses Node.js for JS challenges
        "--print", "before_dl:%(title)s",   # print title before download starts
        "--restrict-filenames",              # ASCII-only filenames, no unicode/spaces
        "-o", str(MUSIC_DIR / "%(title)s.%(ext)s"),
        url
    ]

    try:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True
        )

        title_captured = False
        for line in proc.stdout:
            line = line.strip()
            if not line:
                continue

            # First line from --print is the title
            if not title_captured:
                set_job(job_id, title=line, status="downloading", progress="downloading…")
                title_captured = True
                continue

            # Parse yt-dlp progress lines
            if "[download]" in line:
                m = re.search(r"(\d+\.\d+)%", line)
                if m:
                    pct = float(m.group(1))
                    set_job(job_id, progress=f"downloading… {pct:.0f}%")
            elif "[ExtractAudio]" in line or "Converting" in line.lower():
                set_job(job_id, status="converting", progress="converting to mp3…")

        proc.wait()

        if proc.returncode == 0:
            # Find the newest mp3
            mp3s = sorted(MUSIC_DIR.glob("*.mp3"), key=lambda x: x.stat().st_mtime, reverse=True)
            filename = mp3s[0].name if mp3s else None
            title    = Path(filename).stem if filename else jobs[job_id].get("title") or "Track"
            set_job(job_id, status="done", progress="done", title=title, filename=filename)
        else:
            set_job(job_id, status="error", error="yt-dlp failed — check URL")

    except FileNotFoundError:
        set_job(job_id, status="error", error="yt-dlp not found — run: brew install yt-dlp ffmpeg")
    except Exception as e:
        set_job(job_id, status="error", error=str(e))


# ── Entry ───────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    print(f"\n🎵 YTMusic Server")
    print(f"   Music folder : {MUSIC_DIR}")
    print(f"   Local        : http://localhost:8765")
    print(f"   Remote       : http://<tailscale-ip>:8765\n")
    app.run(host="0.0.0.0", port=8765, debug=False)
