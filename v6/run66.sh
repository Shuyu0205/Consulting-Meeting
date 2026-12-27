#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
exec python3 -B -m uvicorn v6.app:app --host "${HOST:-127.0.0.1}" --port "${PORT:-3000}" --no-access-log
