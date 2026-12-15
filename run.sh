#!/usr/bin/env bash
# Local one-command start (no Docker): creates the Python venv, builds the web portal once and starts
# the twin on http://localhost:8000.   Usage: ./run.sh [--dev]   (--dev also starts Vite with hot reload on :5173)
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if [ ! -x backend/.venv/bin/python ]; then
  echo "▶ creating Python environment"
  $PY -m venv backend/.venv
  backend/.venv/bin/pip install -q --upgrade pip
fi
backend/.venv/bin/pip install -q -r backend/requirements.txt
if [ ! -d frontend/node_modules ] && { [ "${1:-}" = "--dev" ] || [ ! -f frontend/dist/index.html ]; }; then
  echo "▶ installing web dependencies"
  (cd frontend && npm install --no-audit --no-fund)
fi
if [ "${1:-}" = "--dev" ]; then
  (cd frontend && npx vite --host) &
  trap 'kill 0' EXIT
  cd backend && exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
fi
if [ ! -f frontend/dist/index.html ]; then
  echo "▶ building web portal"
  (cd frontend && npm run build)
fi
echo "▶ starting Kumbh Digital Twin on http://localhost:8000  (first start seeds the synthetic twin and trains the forecast model ≈10 s)"
cd backend && exec .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
