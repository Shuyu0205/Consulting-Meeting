#!/usr/bin/env bash
# Preserve the original launcher and port while serving the current product.
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
exec "${PYTHON615:-python3}" -IB -m uvicorn --app-dir . run615:application --factory --host "${HOST:-127.0.0.1}" --port "${PORT:-3000}" --no-access-log --log-level warning
