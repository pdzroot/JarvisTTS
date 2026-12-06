#!/usr/bin/env python3
"""
Jarvis 100% Self-Hosted TTS Server (Gradio + FastAPI for Hugging Face Free Tier)
- Powered purely by Kokoro-82M + Piper ONNX (Zero Microsoft / External APIs)
- Works on Hugging Face Free Gradio Spaces (no Paid Docker required)
- Keeps exact API routes: /health, GET/POST /audio, /speak, POST /audio/stream
"""

import os

# Disable Gradio's internal Node.js SSR server BEFORE importing gradio so port 7860 doesn't conflict with uvicorn
os.environ["GRADIO_SSR_MODE"] = "False"

# Import spaces BEFORE torch/engine so ZeroGPU hardware initializes cleanly
try:
    import spaces
except ImportError:
    class _NoOpSpaces:
        @staticmethod
        def GPU(fn=None, **_kwargs):
            return fn if fn is not None else (lambda f: f)

    spaces = _NoOpSpaces()

import asyncio
import hmac
import logging
import tempfile
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from typing import Optional

import gradio as gr
from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from engine import PIPER_VOICES, SelfHostedTTSEngine

logger = logging.getLogger("self_hosted_app")
logging.basicConfig(level=logging.INFO)

API_KEY = os.getenv("API_KEY", "").strip()
ENABLE_DOCS = os.getenv("ENABLE_DOCS", "false").lower() == "true"
PRELOAD_MODELS = os.getenv("PRELOAD_MODELS", "false").lower() == "true"
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "40"))
MAX_TRACKED_IPS = 2000

raw_origins = os.getenv("ALLOWED_ORIGINS", "*").strip()
ALLOWED_ORIGINS = [o.strip() for o in raw_origins.split(",") if o.strip()] or ["*"]

engine = SelfHostedTTSEngine()
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)
API_PREFIXES = ("/audio", "/speak", "/health", "/api-info")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if PRELOAD_MODELS:
        asyncio.create_task(asyncio.to_thread(engine.warmup))
    yield


fastapi_app = FastAPI(
    title="Jarvis 100% Self-Hosted TTS API",
    version="3.1.0",
    description="Zero-third-party neural TTS powered by Kokoro-82M + Piper ONNX",
    docs_url="/docs" if ENABLE_DOCS else None,
    redoc_url="/redoc" if ENABLE_DOCS else None,
    openapi_url="/openapi.json" if ENABLE_DOCS else None,
    lifespan=lifespan,
)

fastapi_app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "x-api-key", "Authorization"],
)


@fastapi_app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    # Keep Gradio UI embeddable inside Hugging Face Space iframe, lock down API routes
    if request.url.path.startswith(API_PREFIXES):
        response.headers["X-Frame-Options"] = "DENY"
    return response


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    voice: str = Field(default="auto", max_length=64)
    lang: Optional[str] = Field(default=None, max_length=64)
    emotion: str = Field(default="normal", max_length=32)
    rate: Optional[str] = Field(default=None, max_length=16)
    gender: str = Field(default="female", max_length=16)
    format: str = Field(default="mp3", max_length=8)


def _extract_bearer(authorization: Optional[str]) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return ""


def verify_api_key(
    x_api_key: Optional[str],
    key: Optional[str],
    authorization: Optional[str] = None,
) -> None:
    if not API_KEY:
        return
    provided = (x_api_key or _extract_bearer(authorization) or key or "").strip()
    if not provided or not hmac.compare_digest(provided, API_KEY):
        raise HTTPException(status_code=401, detail="Unauthorized")


def enforce_rate_limit(request: Request) -> None:
    if RATE_LIMIT_PER_MIN <= 0:
        return
    client_ip = (
        request.headers.get("cf-connecting-ip")
        or (request.headers.get("x-forwarded-for") or "").split(",")[0].strip()
        or (request.client.host if request.client else "unknown")
    )
    now = time.monotonic()
    window_start = now - 60.0

    if len(_rate_buckets) > MAX_TRACKED_IPS:
        stale = [ip for ip, q in _rate_buckets.items() if not q or q[-1] < window_start]
        for ip in stale:
            _rate_buckets.pop(ip, None)
        if len(_rate_buckets) > MAX_TRACKED_IPS:
            _rate_buckets.clear()

    bucket = _rate_buckets[client_ip]
    while bucket and bucket[0] < window_start:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_PER_MIN:
        raise HTTPException(status_code=429, detail="Too many requests. Please slow down.")
    bucket.append(now)


async def _synthesize(
    text: str,
    voice: str,
    emotion: str,
    rate: Optional[str],
    gender: str,
    output_format: str,
) -> Response:
    fmt = "wav" if (output_format or "mp3").strip().lower() == "wav" else "mp3"
    media_type = "audio/wav" if fmt == "wav" else "audio/mpeg"

    try:
        audio_bytes = await engine.generate_audio_bytes_async(
            text=text,
            voice=voice,
            emotion=emotion,
            rate=rate,
            gender=gender,
            output_format=fmt,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("Self-hosted TTS synthesis failed")
        raise HTTPException(status_code=500, detail="TTS synthesis temporarily unavailable")

    return Response(
        content=audio_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f'inline; filename="jarvis_speech.{fmt}"',
            "Cache-Control": "no-store, private",
        },
    )


@fastapi_app.get("/api-info")
async def api_info():
    supported = sorted(
        set(["hindi", "english", "english_uk"] + [k for k in PIPER_VOICES.keys() if not k.endswith("_piper")])
    )
    return {
        "status": "online",
        "engine": "100% Self-Hosted (Indus Pocket TTS + Piper ONNX)",
        "external_tts_api": "none",
        "supported_languages": supported,
        "supported_genders": ["female", "male"],
        "supported_emotions": ["normal", "happy", "playful", "romantic", "sad"],
    }


@fastapi_app.get("/health")
async def health():
    return {"status": "ok", "engine": "self-hosted"}


@fastapi_app.get("/audio")
@fastapi_app.get("/speak")
async def audio_get(
    request: Request,
    text: str = Query(..., min_length=1, max_length=2000),
    voice: str = Query(default="auto", max_length=64),
    lang: Optional[str] = Query(default=None, max_length=64),
    emotion: str = Query(default="normal", max_length=32),
    rate: Optional[str] = Query(default=None, max_length=16),
    gender: str = Query(default="female", max_length=16),
    format: str = Query(default="mp3", max_length=8),
    key: Optional[str] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
):
    verify_api_key(x_api_key, key, authorization)
    enforce_rate_limit(request)
    selected_voice = lang or voice
    return await _synthesize(text, selected_voice, emotion, rate, gender, format)


@fastapi_app.post("/audio")
@fastapi_app.post("/speak")
async def audio_post(
    request: Request,
    payload: TTSRequest,
    key: Optional[str] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
):
    verify_api_key(x_api_key, key, authorization)
    enforce_rate_limit(request)
    selected_voice = payload.lang or payload.voice
    return await _synthesize(
        payload.text,
        selected_voice,
        payload.emotion,
        payload.rate,
        payload.gender,
        payload.format,
    )


@fastapi_app.post("/audio/stream")
async def audio_stream_post(
    request: Request,
    payload: TTSRequest,
    key: Optional[str] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
):
    """Stream generated MP3 in chunks for compatibility with /audio/stream clients."""
    verify_api_key(x_api_key, key, authorization)
    enforce_rate_limit(request)
    selected_voice = payload.lang or payload.voice
    res = await _synthesize(
        payload.text,
        selected_voice,
        payload.emotion,
        payload.rate,
        payload.gender,
        payload.format,
    )
    data = res.body

    async def chunk_gen():
        step = 16384
        for i in range(0, len(data), step):
            yield data[i : i + step]

    return StreamingResponse(
        chunk_gen(),
        media_type=res.media_type,
        headers={
            "Content-Disposition": res.headers["Content-Disposition"],
            "Cache-Control": "no-store, private",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------- GRADIO TEST UI (Mounted at "/") ----------------
@spaces.GPU(duration=60)
def ui_generate_tts(text: str, voice: str, emotion: str, gender: str, api_key_input: str):
    if API_KEY:
        provided = (api_key_input or "").strip()
        if not provided or not hmac.compare_digest(provided, API_KEY):
            raise gr.Error("Invalid API Key! Enter your Space API_KEY to test.")
    if not text or not text.strip():
        raise gr.Error("Please enter some text first.")

    wav_bytes = engine.synthesize_wav_sync(
        text=text,
        voice=voice,
        emotion=emotion,
        gender=gender,
    )
    with tempfile.NamedTemporaryFile(dir="/tmp", suffix=".wav", delete=False) as tmp:
        tmp.write(wav_bytes)
        return tmp.name


with gr.Blocks(title="Genius 100% Self-Hosted TTS") as demo:
    gr.Markdown(
        "# 🎙️ Genius 100% Self-Hosted TTS (Inaya Hinglish + Piper)\n"
        "Powered by **Indus-Labs/indus-pocket-tts** (Hindi, Hinglish & Indian English) + **Piper ONNX** (Nepali & Regional Indian Languages). "
        "Zero external TTS APIs."
    )
    with gr.Row():
        text_box = gr.Textbox(
            label="Text to Speak",
            value="हेलो बाबू, अब यह आवाज़ पूरी तरह हमारे अपने सर्वर से आ रही है!",
            lines=3,
        )
    with gr.Row():
        voice_dd = gr.Dropdown(
            label="Language / Voice",
            choices=["auto", "hindi", "hindi_piper", "nepali", "english", "bengali", "tamil", "telugu", "marathi", "gujarati", "kannada", "malayalam", "urdu"],
            value="auto",
        )
        emotion_dd = gr.Dropdown(
            label="Emotion",
            choices=["normal", "happy", "playful", "romantic", "sad"],
            value="normal",
        )
        gender_dd = gr.Dropdown(
            label="Gender",
            choices=["female", "male"],
            value="female",
        )
    api_key_box = gr.Textbox(
        label="API Key (Required only if API_KEY secret is set)",
        type="password",
        placeholder="Leave blank if no API_KEY secret set",
    )
    speak_btn = gr.Button("Generate Voice", variant="primary")
    audio_out = gr.Audio(label="Generated Speech", type="filepath")

    speak_btn.click(
        fn=ui_generate_tts,
        inputs=[text_box, voice_dd, emotion_dd, gender_dd, api_key_box],
        outputs=audio_out,
    )

app = gr.mount_gradio_app(fastapi_app, demo, path="/")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "7860")))
