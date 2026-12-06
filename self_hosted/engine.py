"""
100% Self-Hosted Open-Source Multilingual TTS Engine
- Hindi & English: Kokoro-82M (hexgrad/Kokoro-82M) - natural, expressive neural voice
- Nepali & Regional Indian Languages: Piper ONNX (rhasspy/piper-voices)
Zero external TTS API calls (no Microsoft / Google / ElevenLabs dependency).
"""

import os

# Ensure Hugging Face Hub / Kokoro caches write to writable /tmp inside Gradio Spaces
os.environ.setdefault("HF_HOME", "/tmp/hf_cache")
os.makedirs(os.environ["HF_HOME"], exist_ok=True)

import asyncio
import io
import logging
import threading
import wave
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import soundfile as sf
from huggingface_hub import hf_hub_download

from text_utils import (
    detect_language,
    normalize_hinglish_for_hindi,
    parse_speed_multiplier,
    sanitize_text,
)

logger = logging.getLogger("self_hosted_tts")

MODELS_DIR = Path(os.getenv("MODELS_DIR", "/tmp/jarvis_models"))
KOKORO_REPO = os.getenv("KOKORO_REPO", "hexgrad/Kokoro-82M")
PIPER_REPO = os.getenv("PIPER_REPO", "rhasspy/piper-voices")

LANG_ALIASES = {
    "hi": "hindi",
    "hindi": "hindi",
    "ne": "nepali",
    "np": "nepali",
    "nepali": "nepali",
    "en": "english",
    "english": "english",
    "english_indian": "english",
    "en_uk": "english_uk",
    "british": "english_uk",
    "bn": "bengali",
    "bengali": "bengali",
    "ta": "tamil",
    "tamil": "tamil",
    "te": "telugu",
    "telugu": "telugu",
    "mr": "marathi",
    "marathi": "marathi",
    "gu": "gujarati",
    "gujarati": "gujarati",
    "kn": "kannada",
    "kannada": "kannada",
    "ml": "malayalam",
    "malayalam": "malayalam",
    "ur": "urdu",
    "urdu": "urdu",
}

KOKORO_VOICES: Dict[str, Tuple[str, Dict[str, str]]] = {
    "hindi": ("h", {"female": "hf_alpha", "male": "hm_omega"}),
    "english": ("a", {"female": "af_heart", "male": "am_adam"}),
    "english_uk": ("b", {"female": "bf_emma", "male": "bm_george"}),
}

PIPER_VOICES: Dict[str, Dict[str, str]] = {
    "nepali": {
        "female": "ne/ne_NP/google/medium/ne_NP-google-medium.onnx",
        "male": "ne/ne_NP/chitwan/medium/ne_NP-chitwan-medium.onnx",
    },
    "bengali": {
        "female": "bn/bn_BD/google/medium/bn_BD-google-medium.onnx",
        "male": "bn/bn_BD/google/medium/bn_BD-google-medium.onnx",
    },
    "tamil": {
        "female": "ta/ta_IN/google/medium/ta_IN-google-medium.onnx",
        "male": "ta/ta_IN/google/medium/ta_IN-google-medium.onnx",
    },
    "telugu": {
        "female": "te/te_IN/maya/medium/te_IN-maya-medium.onnx",
        "male": "te/te_IN/venkatesh/medium/te_IN-venkatesh-medium.onnx",
    },
    "marathi": {
        "female": "mr/mr_IN/google/medium/mr_IN-google-medium.onnx",
        "male": "mr/mr_IN/google/medium/mr_IN-google-medium.onnx",
    },
    "gujarati": {
        "female": "gu/gu_IN/google/medium/gu_IN-google-medium.onnx",
        "male": "gu/gu_IN/google/medium/gu_IN-google-medium.onnx",
    },
    "kannada": {
        "female": "kn/kn_IN/google/medium/kn_IN-google-medium.onnx",
        "male": "kn/kn_IN/google/medium/kn_IN-google-medium.onnx",
    },
    "malayalam": {
        "female": "ml/ml_IN/meera/medium/ml_IN-meera-medium.onnx",
        "male": "ml/ml_IN/arjun/medium/ml_IN-arjun-medium.onnx",
    },
    "urdu": {
        "female": "ur/ur_PK/aegis_female/medium/ur_PK-aegis_female-medium.onnx",
        "male": "ur/ur_PK/fasih/medium/ur_PK-fasih-medium.onnx",
    },
    "hindi_piper": {
        "female": "hi/hi_IN/priyamvada/medium/hi_IN-priyamvada-medium.onnx",
        "male": "hi/hi_IN/rohan/medium/hi_IN-rohan-medium.onnx",
    },
    "english_piper": {
        "female": "en/en_US/amy/medium/en_US-amy-medium.onnx",
        "male": "en/en_GB/alan/medium/en_GB-alan-medium.onnx",
    },
    "english_uk_piper": {
        "female": "en/en_GB/cori/medium/en_GB-cori-medium.onnx",
        "male": "en/en_GB/alan/medium/en_GB-alan-medium.onnx",
    },
}


async def wav_bytes_to_mp3(wav_bytes: bytes) -> bytes:
    """Convert raw WAV bytes to MP3 in memory using ffmpeg (no temp files)."""
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "wav",
        "-i",
        "pipe:0",
        "-codec:a",
        "libmp3lame",
        "-b:a",
        "128k",
        "-f",
        "mp3",
        "pipe:1",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await proc.communicate(input=wav_bytes)
    if proc.returncode != 0 or not stdout:
        err_msg = stderr.decode("utf-8", errors="ignore").strip()
        raise RuntimeError(f"ffmpeg MP3 conversion failed: {err_msg}")
    return stdout


class SelfHostedTTSEngine:
    def __init__(self):
        MODELS_DIR.mkdir(parents=True, exist_ok=True)
        self._kokoro_pipelines: Dict[str, object] = {}
        self._piper_voices: Dict[str, object] = {}
        self._kokoro_lock = threading.Lock()
        self._piper_lock = threading.Lock()

    def _get_kokoro_pipeline(self, lang_code: str):
        with self._kokoro_lock:
            if lang_code not in self._kokoro_pipelines:
                from kokoro import KPipeline

                logger.info("Loading Kokoro-82M pipeline for lang_code=%s", lang_code)
                self._kokoro_pipelines[lang_code] = KPipeline(
                    lang_code=lang_code,
                    repo_id=KOKORO_REPO,
                    device="cpu",
                )
            return self._kokoro_pipelines[lang_code]

    def _get_piper_voice(self, model_rel_path: str):
        with self._piper_lock:
            if model_rel_path not in self._piper_voices:
                from piper import PiperVoice

                logger.info("Loading Piper ONNX model: %s", model_rel_path)
                onnx_path = hf_hub_download(
                    repo_id=PIPER_REPO,
                    filename=model_rel_path,
                    local_dir=str(MODELS_DIR),
                )
                json_path = hf_hub_download(
                    repo_id=PIPER_REPO,
                    filename=f"{model_rel_path}.json",
                    local_dir=str(MODELS_DIR),
                )
                self._piper_voices[model_rel_path] = PiperVoice.load(
                    onnx_path,
                    config_path=json_path,
                )
            return self._piper_voices[model_rel_path]

    def warmup(self) -> None:
        """Preload primary Hindi & English Kokoro pipelines in background."""
        for code in ("h", "a"):
            try:
                self._get_kokoro_pipeline(code)
            except Exception:
                logger.exception("Warmup failed for Kokoro lang_code=%s", code)

    def _synthesize_kokoro_wav(self, text: str, lang_code: str, voice_id: str, speed: float) -> bytes:
        pipeline = self._get_kokoro_pipeline(lang_code)
        audio_chunks = []
        for _, _, chunk in pipeline(text, voice=voice_id, speed=speed):
            if chunk is not None and len(chunk) > 0:
                audio_chunks.append(np.asarray(chunk, dtype=np.float32))

        if not audio_chunks:
            raise RuntimeError("Kokoro returned empty audio.")

        full_audio = np.concatenate(audio_chunks)
        buf = io.BytesIO()
        sf.write(buf, full_audio, 24000, format="WAV", subtype="PCM_16")
        return buf.getvalue()

    def _synthesize_piper_wav(self, text: str, model_rel_path: str, speed: float) -> bytes:
        voice = self._get_piper_voice(model_rel_path)
        length_scale = round(max(0.6, min(1.5, 1.0 / speed)), 2)
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav_file:
            try:
                from piper import SynthesisConfig

                syn_cfg = SynthesisConfig(length_scale=length_scale)
                voice.synthesize_wav(text, wav_file, syn_config=syn_cfg)
            except (ImportError, TypeError):
                voice.synthesize_wav(text, wav_file, length_scale=length_scale)
        return buf.getvalue()

    def _resolve_target(self, text: str, voice: Optional[str], gender: str) -> Tuple[str, str, str]:
        normalized_gender = "male" if (gender or "").strip().lower() == "male" else "female"
        requested = (voice or "auto").strip().lower()

        if requested == "auto":
            lang = detect_language(text)
        else:
            lang = LANG_ALIASES.get(requested, "hindi")

        return lang, normalized_gender, requested

    def synthesize_wav_sync(
        self,
        text: str,
        voice: Optional[str] = "auto",
        emotion: str = "normal",
        rate: Optional[str] = None,
        gender: str = "female",
    ) -> bytes:
        cleaned = sanitize_text(text)
        speed = parse_speed_multiplier(rate=rate, emotion=emotion)
        lang, normalized_gender, requested = self._resolve_target(cleaned, voice, gender)

        # Allow explicit Kokoro voice IDs like 'hf_beta' or 'af_bella'
        if requested.startswith(("hf_", "hm_", "af_", "am_", "bf_", "bm_")):
            prefix = requested[0]
            lang_code = "h" if prefix == "h" else ("b" if prefix == "b" else "a")
            spoken_text = normalize_hinglish_for_hindi(cleaned) if lang_code == "h" else cleaned
            return self._synthesize_kokoro_wav(spoken_text, lang_code, requested, speed)

        if lang in KOKORO_VOICES:
            lang_code, voice_map = KOKORO_VOICES[lang]
            voice_id = voice_map[normalized_gender]
            spoken_text = normalize_hinglish_for_hindi(cleaned) if lang == "hindi" else cleaned
            try:
                return self._synthesize_kokoro_wav(spoken_text, lang_code, voice_id, speed)
            except Exception:
                logger.exception("Kokoro failed for lang=%s; falling back to Piper", lang)
                fallback_key = f"{lang}_piper"
                piper_map = PIPER_VOICES.get(fallback_key, PIPER_VOICES["hindi_piper"])
                return self._synthesize_piper_wav(spoken_text, piper_map[normalized_gender], speed)

        piper_map = PIPER_VOICES.get(lang, PIPER_VOICES["hindi_piper"])
        model_rel_path = piper_map[normalized_gender]
        return self._synthesize_piper_wav(cleaned, model_rel_path, speed)

    async def generate_audio_bytes_async(
        self,
        text: str,
        voice: Optional[str] = "auto",
        emotion: str = "normal",
        rate: Optional[str] = None,
        gender: str = "female",
        output_format: str = "mp3",
    ) -> bytes:
        wav_bytes = await asyncio.to_thread(
            self.synthesize_wav_sync,
            text,
            voice,
            emotion,
            rate,
            gender,
        )
        if (output_format or "mp3").lower() == "wav":
            return wav_bytes
        return await wav_bytes_to_mp3(wav_bytes)
