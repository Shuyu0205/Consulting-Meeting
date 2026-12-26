"""Local Mandarin dictation, with no transcript cache or third-party API.

The route accepts short PCM clips from a foreground microphone session.
Inference uses the local SenseVoiceSmall INT8 model. See THIRD_PARTY.md.
"""
from __future__ import annotations

import asyncio
import functools
import hashlib
import importlib.util
from pathlib import Path
import re
import threading

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse

ROOT = Path(__file__).resolve().parents[1]
import numpy as np

MODEL = ROOT / "models" / "speech"
RATE = 16_000
MAX_BYTES = 20 * RATE * 2
WEIGHTS = {
    "model.int8.onnx": "c71f0ce00bec95b07744e116345e33d8cbbe08cef896382cf907bf4b51a2cd51",
    "tokens.txt": "f449eb28dc567533d7fa59be34e2abca8784f771850c78a47fb731a31429a1dc",
}
router = APIRouter()
_ADMISSION = threading.BoundedSemaphore(2)
_INFERENCE = threading.Lock()
_HEADERS = {"Cache-Control": "private, no-store"}


def available() -> bool:
    return all((MODEL / f).is_file() for f in WEIGHTS) and importlib.util.find_spec("onnxruntime") is not None


@functools.lru_cache(maxsize=1)
def _filters():
    def mel(hz):
        return 1127 * np.log1p(hz / 700)

    bins = mel(np.fft.rfftfreq(512, 1 / RATE))
    points = np.linspace(mel(20), mel(8000), 82)[:, None]
    rising = (bins - points[:-2]) / (points[1:-1] - points[:-2])
    falling = (points[2:] - bins) / (points[2:] - points[1:-1])
    return np.maximum(0, np.minimum(rising, falling)).astype(np.float32)


def _fbank(samples):
    """Kaldi-style 80 mel bins, 25 ms frames with a 10 ms shift, no dithering."""
    frames = np.lib.stride_tricks.sliding_window_view(samples, 400)[::160].astype(np.float32)
    frames -= frames.mean(axis=-1, keepdims=True)
    frames[:, 1:] -= np.float32(0.97) * frames[:, :-1]
    frames[:, 0] *= np.float32(0.03)
    frames *= np.hamming(400).astype(np.float32)
    spectrum = np.fft.rfft(frames, n=512)
    power = spectrum.real ** 2 + spectrum.imag ** 2
    mel = np.einsum("tf,mf->tm", power, _filters(), optimize=False)
    return np.log(np.maximum(mel, np.finfo(np.float32).eps))


class _Recognizer:
    def __init__(self):
        import onnxruntime as ort

        for name, expected in WEIGHTS.items():
            with (MODEL / name).open("rb") as source:
                if hashlib.file_digest(source, "sha256").hexdigest() != expected:
                    raise ValueError("Damaged speech asset")
        options = ort.SessionOptions()
        options.intra_op_num_threads = options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        options.add_session_config_entry("session.inter_op.allow_spinning", "0")
        self.session = ort.InferenceSession(
            str(MODEL / "model.int8.onnx"), options, providers=["CPUExecutionProvider"]
        )
        meta = self.session.get_modelmeta().custom_metadata_map
        self.mean = np.fromstring(meta["neg_mean"], dtype=np.float32, sep=",")
        self.scale = np.fromstring(meta["inv_stddev"], dtype=np.float32, sep=",")
        self.language = np.asarray([int(meta["lang_zh"])], dtype=np.int32)
        self.normalize = np.asarray([int(meta["with_itn"])], dtype=np.int32)
        self.vocabulary = [""] * int(meta["vocab_size"])
        for line in (MODEL / "tokens.txt").read_text(encoding="utf-8").splitlines():
            token, idx = line.rsplit(" ", 1)
            if int(idx) > 2 and not token.startswith("<"):
                self.vocabulary[int(idx)] = token.replace("▁", " ")

    def transcribe(self, samples: np.ndarray) -> tuple[str, list[str]]:
        features = _fbank(samples)
        # Pack 7 neighboring frames at a stride of 6, replicating the edges.
        indices = np.arange(0, len(features), 6)[:, None] + np.arange(-3, 4)
        stacked = features[indices.clip(0, len(features) - 1)].reshape(-1, 560)
        encoded = (stacked + self.mean) * self.scale
        logits, = self.session.run(None, {
            "x": encoded[None, :, :],
            "x_length": np.array([len(encoded)], dtype=np.int32),
            "language": self.language,
            "text_norm": self.normalize,
        })
        # Drop four model control slots. No emotion detection or speaker profile.
        return _decode(logits[0, 4:], self.vocabulary)


def _decode(logits: np.ndarray, vocabulary: list[str]) -> tuple[str, list[str]]:
    """CTC collapse plus a review cue, never a score for a consulting response."""
    symbols = logits.argmax(axis=-1)
    steps = np.flatnonzero(np.r_[True, symbols[1:] != symbols[:-1]])
    tokens = [(i, vocabulary[symbols[i]]) for i in steps if vocabulary[symbols[i]]]
    words = [(i, j) for j, (i, word) in enumerate(tokens) if re.search(r"[\u3400-\u9fffA-Za-z0-9]", word)]
    if not words:
        return "", []
    rows = np.array([i for i, _ in words])
    scores = 1 / np.exp(logits[rows] - logits[rows, symbols[rows]][:, None]).sum(axis=-1)
    # A forced language can hallucinate a low-confidence word plus very confident
    # punctuation on ambient noise. Punctuation alone cannot support a transcript.
    if scores.max() < 0.35:
        return "", []
    decoded = "".join(word for _, word in tokens).strip()
    if scores.min() >= 0.80:
        return decoded, []
    _, j = words[int(scores.argmin())]
    stops = r"[。，：？、！,.!?]"
    before = re.split(stops, "".join(w for _, w in tokens[:j]))[-1]
    after = re.split(stops, "".join(w for _, w in tokens[j:]))[0]
    # Keep short clauses intact, especially values and their units.
    fragment = (before + after).strip()
    if len(fragment) > 12:
        start = max(0, min(len(before) - 5, len(fragment) - 12))
        fragment = fragment[start:start + 12]
    return decoded, [fragment] if fragment else []


@functools.lru_cache(maxsize=1)
def _recognizer():
    return _Recognizer()


def recognize(pcm: bytes | bytearray) -> str:
    return _inspect_pcm(pcm)[0]


def _inspect_pcm(pcm: bytes | bytearray) -> tuple[str, list[str]]:
    if len(pcm) % 2 or len(pcm) > MAX_BYTES:
        raise ValueError("Invalid PCM length")
    if len(pcm) < RATE // 2:  # Less than 250 ms of signed 16-bit samples.
        return "", []
    samples = np.frombuffer(pcm, dtype="<i2")
    # Silence, DC offsets and isolated knocks must not become invented answers.
    blocks = samples[: len(samples) // 320 * 320].reshape(-1, 320)
    rms = blocks.std(axis=1)
    signal = rms[rms >= 55]
    if len(signal) < 6:
        return "", []
    if len(signal) >= 35 and np.percentile(signal, 90) < 1.3 * np.percentile(signal, 10):
        return "", []  # Nearly stationary tones or steady broadband noise.
    with _INFERENCE:
        return _recognizer().transcribe(samples)


def _authorize(request: Request):
    if request.headers.get("x-contra") != "4" or request.headers.get("sec-fetch-site") == "cross-site":
        raise HTTPException(403, "请从本次 CONTRA 会谈中启动语音。", headers=_HEADERS)


def _preload():
    # No audio, device access or network. The first few spoken words overlap
    # local model initialization instead of waiting for it after a pause.
    if not _INFERENCE.acquire(blocking=False):
        return
    try:
        _recognizer()
    except Exception:
        # Loading is optional here. POST returns a recoverable error on failure.
        pass
    finally:
        _INFERENCE.release()


@router.get("/v6-api/speech")
def speech_status(request: Request, background_tasks: BackgroundTasks):
    _authorize(request)
    ready = available()
    if ready and request.headers.get("x-contra-prepare") == "1" and not _recognizer.cache_info().currsize:
        background_tasks.add_task(_preload)
    return JSONResponse({
        "available": ready,
        "language": "zh-CN",
        "sampleRate": RATE,
        "maxSeconds": MAX_BYTES // (2 * RATE),
        "model": "SenseVoiceSmall",
        "license": "/v6-api/speech/license",
    }, headers=_HEADERS)


@router.get("/v6-api/speech/license")
def speech_license():
    files = (ROOT.parent / "THIRD_PARTY.md", MODEL / "MODEL_LICENSE.md")
    return PlainTextResponse("\n\n".join(x.read_text(encoding="utf-8") for x in files if x.is_file()), headers=_HEADERS)


def _job(audio: bytearray):
    try:
        return _inspect_pcm(audio)
    finally:
        audio[:] = b"\x00" * len(audio)
        _ADMISSION.release()


@router.post("/v6-api/speech")
async def speech(request: Request):
    _authorize(request)
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/octet-stream":
        raise HTTPException(415, "请使用会谈内置的麦克风。", headers=_HEADERS)
    if not available():
        raise HTTPException(503, "语音模型未安装，请用键盘输入。", headers=_HEADERS)
    content_length = request.headers.get("content-length")
    if content_length is not None and (not content_length.isdecimal() or len(content_length) > 9):
        raise HTTPException(400, "音频长度无效。", headers=_HEADERS)
    if content_length is not None and int(content_length) > MAX_BYTES:
        raise HTTPException(413, "单个语音片段过长。", headers=_HEADERS)
    audio = bytearray()
    async for block in request.stream():
        if len(audio) + len(block) > MAX_BYTES:
            raise HTTPException(413, "单个语音片段过长。", headers=_HEADERS)
        audio.extend(block)
    if not audio or len(audio) % 2:
        raise HTTPException(400, "音频片段不完整。", headers=_HEADERS)
    if not _ADMISSION.acquire(blocking=False):
        raise HTTPException(429, "本工作区正在转写，请稍后再试或用键盘输入。", headers=_HEADERS)
    try:
        # An aborted fetch must not release the CPU slot before inference exits.
        transcript, review = await asyncio.shield(asyncio.to_thread(_job, audio))
    except Exception:
        raise HTTPException(503, "本工作区语音转写不可用，请用键盘输入。", headers=_HEADERS) from None
    return JSONResponse({"text": transcript, "review": review}, headers=_HEADERS)
