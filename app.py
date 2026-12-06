#!/usr/bin/env python3
"""
Jarvis TTS Production API Server (Hardened FastAPI for Render.com)
- In-memory async MP3 generation & streaming (zero temp files on disk)
- Constant-time API_KEY verification, per-IP rate limiting, strict input sanitization
- Safe error handling (no internal stack/exception leakage)
- Private no-store Cache-Control by default so user speech is never cached publicly
"""

import hmac
import logging
import os
import time
from collections import defaultdict, deque
from typing import Optional

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from jarvis_tts import JarvisTTS, VOICE_MAP

logger = logging.getLogger("jarvis_tts_api")
logging.basicConfig(level=logging.INFO)

API_KEY = os.getenv("API_KEY", "").strip()
ENABLE_DOCS = os.getenv("ENABLE_DOCS", "false").lower() == "true"
ALLOW_PUBLIC_CACHE = os.getenv("ALLOW_PUBLIC_CACHE", "false").lower() == "true"
RATE_LIMIT_PER_MIN = int(os.getenv("RATE_LIMIT_PER_MIN", "40"))
MAX_TRACKED_IPS = 2000

raw_origins = os.getenv("ALLOWED_ORIGINS", "*").strip()
ALLOWED_ORIGINS = [o.strip() for o in raw_origins.split(",") if o.strip()] or ["*"]

# Natural speed modulation without pitch shift so voice never sounds metallic/robotic
EMOTION_RATE_MAP = {
    "normal": "+14%",
    "happy": "+16%",
    "playful": "+15%",
    "romantic": "+7%",
    "sad": "+2%",
}

tts_engine = JarvisTTS(voice="hindi", rate="+10%")
_rate_buckets: dict[str, deque[float]] = defaultdict(deque)

app = FastAPI(
    title="Jarvis Multilingual TTS API",
    version="2.1.0",
    description="Hardened neural TTS backend for Render + Cloudflare Worker",
    docs_url="/docs" if ENABLE_DOCS else None,
    redoc_url="/redoc" if ENABLE_DOCS else None,
    openapi_url="/openapi.json" if ENABLE_DOCS else None,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Content-Type", "x-api-key", "Authorization"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    voice: str = Field(default="auto", max_length=64)
    lang: Optional[str] = Field(default=None, max_length=64)
    emotion: str = Field(default="normal", max_length=32)
    rate: Optional[str] = Field(default=None, max_length=16)
    gender: str = Field(default="female", max_length=16)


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

    # Keep memory bounded on 512MB free instances
    if len(_rate_buckets) > MAX_TRACKED_IPS:
        stale_keys = [ip for ip, q in _rate_buckets.items() if not q or q[-1] < window_start]
        for ip in stale_keys:
            _rate_buckets.pop(ip, None)
        if len(_rate_buckets) > MAX_TRACKED_IPS:
            _rate_buckets.clear()

    bucket = _rate_buckets[client_ip]
    while bucket and bucket[0] < window_start:
        bucket.popleft()
    if len(bucket) >= RATE_LIMIT_PER_MIN:
        raise HTTPException(status_code=429, detail="Too many requests. Please slow down.")
    bucket.append(now)


def resolve_rate(emotion: str, custom_rate: Optional[str]) -> str:
    if custom_rate:
        return custom_rate.strip()
    return EMOTION_RATE_MAP.get((emotion or "normal").lower(), "+10%")


async def synthesize_response(
    text: str,
    voice: str,
    emotion: str,
    rate: Optional[str],
    gender: str = "female",
    private_no_store: bool = True,
) -> Response:
    if not text or not text.strip():
        raise HTTPException(status_code=400, detail="Text parameter cannot be empty")
    if len(text) > 2000:
        raise HTTPException(status_code=400, detail="Text too long (max 2000 characters)")

    speech_rate = resolve_rate(emotion, rate)
    try:
        audio_bytes = await tts_engine.generate_audio_bytes_async(
            text=text,
            voice=voice,
            rate=speech_rate,
            pitch="+0Hz",
            gender=gender,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("TTS synthesis failed")
        raise HTTPException(status_code=502, detail="TTS generation temporarily unavailable")

    cache_header = "public, max-age=86400" if (ALLOW_PUBLIC_CACHE and not private_no_store) else "no-store, private"
    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'inline; filename="jarvis_speech.mp3"',
            "Cache-Control": cache_header,
        },
    )


async def synthesize_streaming_response(
    text: str,
    voice: str,
    emotion: str,
    rate: Optional[str],
    gender: str = "female",
) -> StreamingResponse:
    if not text or not text.strip():
        raise HTTPException(status_code=400, detail="Text parameter cannot be empty")
    if len(text) > 2000:
        raise HTTPException(status_code=400, detail="Text too long (max 2000 characters)")

    speech_rate = resolve_rate(emotion, rate)
    chunk_iter = tts_engine.stream_audio_chunks_async(
        text=text,
        voice=voice,
        rate=speech_rate,
        pitch="+0Hz",
        gender=gender,
    )
    try:
        first_chunk = await chunk_iter.__anext__()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception:
        logger.exception("TTS streaming failed")
        raise HTTPException(status_code=502, detail="TTS streaming temporarily unavailable")

    async def audio_generator():
        yield first_chunk
        async for chunk in chunk_iter:
            yield chunk

    return StreamingResponse(
        audio_generator(),
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'inline; filename="jarvis_speech.mp3"',
            "Cache-Control": "no-store, private",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/")
async def root():
    return {
        "status": "online",
        "service": "Jarvis Multilingual TTS API",
        "supported_voices": sorted(set(VOICE_MAP.keys())),
        "supported_genders": ["female", "male"],
        "supported_emotions": list(EMOTION_RATE_MAP.keys()),
    }


@app.get("/health")
async def health():
    """Lightweight endpoint for Render healthcheck & Cloudflare Cron keep-alive."""
    return {"status": "ok"}


@app.get("/audio")
@app.get("/speak")
async def audio_get(
    request: Request,
    text: str = Query(..., min_length=1, max_length=2000),
    voice: str = Query(default="auto", max_length=64),
    lang: Optional[str] = Query(default=None, max_length=64),
    emotion: str = Query(default="normal", max_length=32),
    rate: Optional[str] = Query(default=None, max_length=16),
    gender: str = Query(default="female", max_length=16),
    key: Optional[str] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
):
    verify_api_key(x_api_key, key, authorization)
    enforce_rate_limit(request)
    selected_voice = lang or voice
    return await synthesize_response(
        text,
        selected_voice,
        emotion,
        rate,
        gender=gender,
        private_no_store=not ALLOW_PUBLIC_CACHE,
    )


@app.post("/audio")
@app.post("/speak")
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
    return await synthesize_response(
        payload.text,
        selected_voice,
        payload.emotion,
        payload.rate,
        gender=payload.gender,
        private_no_store=True,
    )


@app.post("/audio/stream")
async def audio_stream_post(
    request: Request,
    payload: TTSRequest,
    key: Optional[str] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
    authorization: Optional[str] = Header(default=None),
):
    verify_api_key(x_api_key, key, authorization)
    enforce_rate_limit(request)
    selected_voice = payload.lang or payload.voice
    return await synthesize_streaming_response(
        payload.text,
        selected_voice,
        payload.emotion,
        payload.rate,
        gender=payload.gender,
    )
