#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"
mkdir -p data

if [[ ! -x ./venv/bin/python ]]; then
  echo "[$(date '+%Y-%m-%d %H:%M:%S')] Missing virtual environment. Run ./install.sh first." >> data/scheduled_log.txt
  exit 1
fi

export PYTHONUTF8=1
export PYTHONIOENCODING=utf-8
export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:/usr/local/bin:/opt/homebrew/bin:$PATH"

echo "[$(date '+%Y-%m-%d %H:%M:%S')] Starting scheduled run..." >> data/scheduled_log.txt
set +e
./venv/bin/python main.py --auto "$@" >> data/scheduled_log.txt 2>&1
exit_code=$?
set -e
echo "[$(date '+%Y-%m-%d %H:%M:%S')] Finished (exit code: $exit_code)." >> data/scheduled_log.txt
exit "$exit_code"
