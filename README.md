# YTMusic 🎵

Play any YouTube video as background audio on your iPhone — screen off, no ads, lock screen controls. Built with `yt-dlp` + Flask, designed to run 24/7 on a Raspberry Pi.

---

## How it works

```
iPhone Safari → paste YouTube URL → Flask server → yt-dlp downloads audio →
served as MP3 → copy URL → KMPlayer / VLC → lock screen playback
```

- **No ads** — yt-dlp extracts audio directly, bypassing the YouTube player
- **No re-downloads** — files live on the server, stream as many times as you want
- **Remote access** — works anywhere via Tailscale, not just home WiFi
- **Lock screen controls** — iOS treats it as a proper audio stream

---

## Requirements

- Raspberry Pi 3B+ (or any always-on Linux machine / Mac)
- Python 3.9+
- [`yt-dlp`](https://github.com/yt-dlp/yt-dlp)
- `ffmpeg`
- `node` (required by yt-dlp for JS challenge solving)
- [Tailscale](https://tailscale.com) (free, for remote access)
- iPhone with [KMPlayer](https://apps.apple.com/app/kmplayer/id936086763) or [VLC](https://apps.apple.com/app/vlc/id650377962)

---

## Setup

### 1. Clone the repo

```bash
git clone https://github.com/YOUR_USERNAME/ytmusic.git
cd ytmusic
```

### 2. Install system dependencies

**Raspberry Pi (Debian/Ubuntu):**
```bash
sudo apt update && sudo apt install -y python3 python3-venv ffmpeg nodejs

# Install yt-dlp (apt version is outdated — use official binary)
sudo curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp \
  -o /usr/local/bin/yt-dlp
sudo chmod a+rx /usr/local/bin/yt-dlp
```

**Mac (Apple Silicon):**
```bash
# Add Homebrew to PATH first (M1/M2/M3)
echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> ~/.zprofile
eval "$(/opt/homebrew/bin/brew shellenv)"

brew install yt-dlp ffmpeg node
```

### 3. Set up Python environment

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Run the server

```bash
source venv/bin/activate
python app.py
```

```
🎵 YTMusic Server
   Music folder : /home/pi/youtube-music
   Local        : http://localhost:8765
   Remote       : http://<tailscale-ip>:8765
```

---

## Auto-start on boot (Raspberry Pi)

```bash
# Copy the service file
sudo cp ytmusic.service /etc/systemd/system/ytmusic.service

# Edit it to match your username and paths if needed
sudo nano /etc/systemd/system/ytmusic.service

# Enable and start
sudo systemctl enable ytmusic
sudo systemctl start ytmusic

# Check it's running
sudo systemctl status ytmusic
```

---

## Auto-start on boot (Mac)

Create `~/Library/LaunchAgents/com.ytmusic.server.plist`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
  "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.ytmusic.server</string>
    <key>ProgramArguments</key>
    <array>
        <string>/Users/YOUR_USERNAME/ytmusic/venv/bin/python</string>
        <string>/Users/YOUR_USERNAME/ytmusic/app.py</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/tmp/ytmusic.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/ytmusic.err</string>
</dict>
</plist>
```

```bash
launchctl load ~/Library/LaunchAgents/com.ytmusic.server.plist
```

---

## Remote access via Tailscale

1. Install Tailscale on your Pi: `curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up`
2. Install Tailscale on your iPhone
3. Sign into the same Tailscale account on both
4. Find your Pi's Tailscale IP at [login.tailscale.com/admin/machines](https://login.tailscale.com/admin/machines)
5. Access the server at `http://<tailscale-ip>:8765` from anywhere

To share with family: in the Tailscale admin panel, find your Pi → `...` → **Share** → enter their email.

---

## Usage

1. Open `http://<your-ip>:8765` in Safari on iPhone
2. Paste a YouTube URL → tap **Get**
3. Wait ~20–40 seconds for download + conversion
4. Tap **COPY URL** next to the track
5. Open KMPlayer → Remote URL → paste → play
6. Lock your screen — audio keeps playing ✅

**Tip:** Add the web UI to your Home Screen (Share → Add to Home Screen) for an app-like experience.

---

## Troubleshooting

| Problem | Fix |
|---|---|
| `yt-dlp not found` | Check install path: `which yt-dlp` |
| Downloads fail / 403 | Update yt-dlp: `sudo curl -L https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp -o /usr/local/bin/yt-dlp` |
| JS runtime error | Ensure Node.js is installed: `node --version` |
| 404 on stream URL | Filenames use `--restrict-filenames` (ASCII only). Re-download if old files have unicode names |
| Can't reach server remotely | Check Tailscale is connected on both devices |
| Server not starting on boot | Check logs: `sudo journalctl -u ytmusic -n 50` (Pi) or `tail /tmp/ytmusic.err` (Mac) |

---

## Project structure

```
ytmusic/
├── app.py              # Flask server + web UI
├── requirements.txt    # Python dependencies (flask)
├── ytmusic.service     # systemd service file for Raspberry Pi
├── .gitignore
└── README.md
```

Downloaded audio is saved to `~/youtube-music/` (not committed to git).

---

## Notes

- This tool is for **personal use only**
- Downloading YouTube audio may be against YouTube's Terms of Service in some regions
- No data is sent anywhere — everything runs on your own hardware
