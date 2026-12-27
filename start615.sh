#!/usr/bin/env bash
# The server uses its own existing binding. No installation and no automatic inference.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
py="${PYTHON615:-$PWD/.venv/bin/python}"
voice="${VOICE615:-$PWD/v6/models/speech}"
port="${PORT:-3615}"
if [[ ! "$port" =~ ^[1-9][0-9]{0,4}$ ]] || (( port > 65535 )); then echo '无效的 PORT 端口。' >&2; exit 1; fi
if [[ ! -x "$py" ]]; then echo '请先按 README 准备 Python 3.12 虚拟环境。' >&2; exit 1; fi
if [[ "${1:-}" == --open ]]; then
  shift
  (for i in {1..35}; do
     if curl -q -fsS --noproxy 127.0.0.1 "http://127.0.0.1:$port/v6-api/status" 2>/dev/null | grep -q '"externalInference":true'; then
       xdg-open "http://127.0.0.1:$port/" >/dev/null 2>&1 || true
       break
     fi
     sleep .4
   done) &
fi
echo "CONTRA 中国好客户 · http://127.0.0.1:$port/"
exec "$py" -IB run615.py --speech-folder "$voice" "$@"
