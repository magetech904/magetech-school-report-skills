#!/usr/bin/env bash
# Run this file to start Magetech School Reports on Mac or Linux:  ./start_mac_linux.sh
cd "$(dirname "$0")"
command -v python3 >/dev/null || { echo "Python 3 is not installed. Install it from https://www.python.org/downloads/"; exit 1; }
[ -d .venv ] || python3 -m venv .venv
source .venv/bin/activate
echo "Getting ready (the first time can take a minute)..."
python -m pip install -q -e ".[web]"
magetech-report web
