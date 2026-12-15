#!/bin/bash
# Rebuilds demo/Kumbh-Twin-Demo.html – the offline UI/UX demo in one HTML file (no server needed to open it).
# The portal must be running on http://127.0.0.1:8000 (KDT_URL to change); the recording is taken from it.
set -e
cd "$(dirname "$0")/.."
(cd frontend && ./node_modules/.bin/vite build --mode demo)
node tools/record_demo.js /tmp/kdt_demo_record.json
backend/.venv/bin/python tools/pack_demo.py /tmp/kdt_demo_record.json demo/Kumbh-Twin-Demo.html
