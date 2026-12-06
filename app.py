#!/usr/bin/env python3
"""
Jarvis TTS Production API Server (FastAPI for Render.com)
- In-memory async MP3 generation (zero temp files on ephemeral disk)
- Supports GET & POST /audio, /speak, and /health for Cloudflare keep-alive
- Optional API_KEY protection via environment variable
"""

import os
from typing import Optional
from fastapi import FastAPI, HTTPException, Header, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import Response, StreamingResponse
from pydantic import BaseModel, Field

from jarvis_tts import JarvisTTS, VOICE_MAP

API_KEY = os.getenv("API_KEY", "").strip()

# Natural speed modulation without pitch shift so voice never sounds metallic/robotic
EMOTION_RATE_MAP = {
    "normal": "+10%",
    "happy": "+14%",
    "playful": "+13%",
    "romantic": "+5%",
    "sad": "+0%",
}

tts_engine = JarvisTTS(voice="hindi", rate="+10%")

app = FastAPI(
    title="Jarvis Multilingual TTS API",
    version="2.0.0",
    description="High-speed neural TTS backend designed for Render + Cloudflare Worker",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


class TTSRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    voice: str = Field(default="auto")
    lang: Optional[str] = Field(default=None)
    emotion: str = Field(default="normal")
    rate: Optional[str] = Field(default=None)
    gender: str = Field(default="female")


def verify_api_key(x_api_key: Optional[str], key: Optional[str]) -> None:
    if not API_KEY:
        return
    provided = (x_api_key or key or "").strip()
    if provided != API_KEY:
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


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
    private_no_store: bool = False,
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
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TTS generation failed: {exc}") from exc

    return Response(
        content=audio_bytes,
        media_type="audio/mpeg",
        headers={
            "Content-Disposition": 'inline; filename="jarvis_speech.mp3"',
            "Cache-Control": "no-store, private" if private_no_store else "public, max-age=86400",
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
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"TTS stream failed: {exc}") from exc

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
        "endpoints": {
            "health": "GET /health",
            "audio_get": "GET /audio?text=Namaste&voice=auto&emotion=normal",
            "audio_post": "POST /audio (JSON: {text, voice, emotion, rate, gender})",
            "audio_stream": "POST /audio/stream (Streaming MP3 chunks for low-latency live voice)",
        },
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
    text: str = Query(..., min_length=1, max_length=2000),
    voice: str = Query(default="auto"),
    lang: Optional[str] = Query(default=None),
    emotion: str = Query(default="normal"),
    rate: Optional[str] = Query(default=None),
    gender: str = Query(default="female"),
    key: Optional[str] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
):
    verify_api_key(x_api_key, key)
    selected_voice = lang or voice
    return await synthesize_response(text, selected_voice, emotion, rate, gender=gender)


@app.post("/audio")
@app.post("/speak")
async def audio_post(
    payload: TTSRequest,
    key: Optional[str] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
):
    verify_api_key(x_api_key, key)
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
    payload: TTSRequest,
    key: Optional[str] = Query(default=None),
    x_api_key: Optional[str] = Header(default=None),
):
    verify_api_key(x_api_key, key)
    selected_voice = payload.lang or payload.voice
    return await synthesize_streaming_response(
        payload.text,
        selected_voice,
        payload.emotion,
        payload.rate,
        gender=payload.gender,
    )
