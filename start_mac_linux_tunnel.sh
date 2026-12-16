#!/usr/bin/env bash
# Put Magetech School Reports online for free with a Cloudflare quick tunnel.
# The public link is https://<random>.trycloudflare.com and it changes every time you start this.
cd "$(dirname "$0")" || exit 1
command -v python3 >/dev/null || { echo "Python 3 is not installed. Install it from https://www.python.org/downloads/"; exit 1; }
if ! command -v cloudflared >/dev/null; then
  echo "cloudflared is not installed. Install it first:"
  echo "  Mac:    brew install cloudflared"
  echo "  Ubuntu: sudo snap install cloudflared"
  echo "  Other:  https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/"
  exit 1
fi
[ -d .venv ] || python3 -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate
echo "Getting ready - the first time can take a minute..."
python -m pip install -q -e ".[web]" || { echo "Could not prepare the app. Check the internet connection, then try again."; exit 1; }
echo
echo "  1. The school report app starts on this computer at http://127.0.0.1:8765"
echo "  2. On THIS computer open http://127.0.0.1:8765 and create your access password"
echo "     BEFORE you share the public link."
echo "  3. The public link appears below, like https://something.trycloudflare.com"
echo "     Keep this window open. The link is free, needs no account, and changes each restart."
echo
magetech-report web --port 8765 --strict-port --no-browser &
APP_PID=$!
sleep 8
cloudflared tunnel --url http://127.0.0.1:8765
kill "$APP_PID" 2>/dev/null
