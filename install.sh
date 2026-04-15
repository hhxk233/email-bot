#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

echo
echo "========================================"
echo " Email Digest Bot - Linux/macOS Setup"
echo "========================================"
echo

if [[ ! -d venv ]]; then
  echo "[1/3] Creating Python virtual environment..."
  python3 -m venv venv
  echo "[OK] Virtual environment created"
else
  echo "[1/3] Reusing existing virtual environment"
fi

echo
echo "[2/3] Installing dependencies..."
./venv/bin/python -m pip install --upgrade pip
./venv/bin/python -m pip install -r requirements.txt
echo "[OK] Dependencies installed"

echo
echo "[3/3] Creating config file..."
if [[ ! -f config.json ]]; then
  cp config_example.json config.json
  echo "[OK] config.json created from template. Please edit it with your info."
else
  echo "[SKIP] config.json already exists"
fi

echo
echo "========================================"
echo " Setup Complete!"
echo "========================================"
echo
echo "Next steps:"
echo "1. Download Gmail OAuth2 credentials.json into this folder"
echo "2. Edit config.json with your email credentials and notification email"
echo "3. Run ./run.sh for an interactive digest"
