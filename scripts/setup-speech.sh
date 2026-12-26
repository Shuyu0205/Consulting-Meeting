#!/usr/bin/env bash
# Explicit provisioning only. The meeting application itself never downloads models.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../v6"
mkdir -p models/speech
cd models/speech
converted='https://huggingface.co/csukuangfj/sherpa-onnx-sense-voice-zh-en-ja-ko-yue-2024-07-17/resolve/2365baeacb507f821a0c8120fcee3d484dba7a07'
upstream='https://huggingface.co/FunAudioLLM/SenseVoiceSmall/resolve/3a2c3f2061d13149951b81310803041396fd224f'
staging="$(mktemp -d .speech.XXXXXXXX)"
trap 'rm -rf -- "$staging"' EXIT

install_speech_asset() {
  local base=$1 file=$2 digest=$3
  if [[ -f "$file" ]] && printf '%s  %s\n' "$digest" "$file" | sha256sum -c - >/dev/null 2>&1; then
    printf '%s already verified\n' "$file"
    return
  fi
  curl --proto '=https' --proto-redir '=https' --fail --location --show-error --silent \
    --retry 3 --connect-timeout 15 --max-time 600 "$base/$file" -o "$staging/$file"
  printf '%s  %s\n' "$digest" "$staging/$file" | sha256sum -c -
  mv "$staging/$file" "$file"
}
install_speech_asset "$upstream" MODEL_LICENSE.md 43e61671aac902b3b60ca4f86f66c0e2b682f1326140ff3a7a7f602b184d8f91
install_speech_asset "$converted" tokens.txt f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc
install_speech_asset "$converted" model.int8.onnx c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51
printf '%s\n' 'SenseVoiceSmall by FunAudioLLM / FunASR, Alibaba Group. See THIRD_PARTY.md and v6/models/speech/MODEL_LICENSE.md.'
