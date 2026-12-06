"""
100% Self-Hosted Open-Source Multilingual TTS Engine
- Hindi, Hinglish & Indian English (Female - Inaya): Indus-Labs/indus-pocket-tts (INT8 CPU, 24kHz)
- Nepali, Regional Indian Languages & Male Voices: Piper ONNX (rhasspy/piper-voices)
Zero external TTS API calls (no Microsoft / Google / ElevenLabs dependency).
"""

import os

# Ensure Hugging Face Hub caches write to writable /tmp inside Gradio Spaces
os.environ.setdefault("HF_HOME", "/tmp/hf_cache")
os.makedirs(os.environ["HF_HOME"], exist_ok=True)

import asyncio
import io
import logging
import re
import sys
import threading
import wave
from pathlib import Path
from typing import Dict, Optional, Tuple

import numpy as np
import soundfile as sf
from huggingface_hub import hf_hub_download, snapshot_download

from text_utils import (
    detect_language,
    normalize_hinglish_for_hindi,
    parse_speed_multiplier,
    sanitize_text,
)

logger = logging.getLogger("self_hosted_tts")

MODELS_DIR = Path(os.getenv("MODELS_DIR", "/tmp/jarvis_models"))
INDUS_REPO = os.getenv("INDUS_REPO", "Indus-Labs/indus-pocket-tts")
PIPER_REPO = os.getenv("PIPER_REPO", "rhasspy/piper-voices")
INDUS_SAMPLE_RATE = 24000
INDUS_MAX_TOKENS = 80

_ID_WORDS = r"(?:नंबर|नम्बर|नं\.?|संख्या|क्रमांक|आईडी|ओटीपी|पिन|कोड|खाता|अकाउंट|number|no\.?|id|otp|pin|code|account|a/c|ref)"
_AMOUNT_BEFORE = r"(?:₹|rs\.?|inr|रु\.?)\s*$"
_AMOUNT_AFTER = r"^\s*(?:रुपये|रुपए|रुपया|रु\.?|rupees?|rs\.?|/-)"
_EN_DIGITS = "zero one two three four five six seven eight nine".split()

LANG_ALIASES = {
    "hi": "hindi",
    "hindi": "hindi",
    "hinglish": "hindi",
    "inaya": "inaya",
    "hindi_piper": "hindi_piper",
    "priyamvada": "hindi_piper",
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
        self._indus_dir = MODELS_DIR / "indus-pocket-tts"
        self._indus_model = None
        self._indus_voice = None
        self._hi_normalizer = None
        self._en_normalizer = None
        self._piper_voices: Dict[str, object] = {}
        self._indus_load_lock = threading.Lock()
        self._indus_infer_lock = threading.Lock()
        self._piper_lock = threading.Lock()

    def _ensure_indus_loaded(self):
        with self._indus_load_lock:
            if self._indus_model is not None and self._indus_voice is not None:
                return

            logger.info("Downloading/loading Indus-Labs/indus-pocket-tts...")
            snapshot_download(
                repo_id=INDUS_REPO,
                local_dir=str(self._indus_dir),
                ignore_patterns=["samples/*", "*.mp3"],
            )

            indus_str = str(self._indus_dir)
            if indus_str not in sys.path:
                sys.path.insert(0, indus_str)

            cfg_src = self._indus_dir / "config.yaml"
            cfg_resolved = self._indus_dir / "config_resolved.yaml"
            cfg_text = cfg_src.read_text(encoding="utf-8").replace("hf://__REPO__", indus_str)
            cfg_resolved.write_text(cfg_text, encoding="utf-8")

            import torch
            from pocket_tts.models.tts_model import TTSModel
            from normalizer.base_normalizer import create_normalizer

            torch.set_num_threads(int(os.getenv("OMP_NUM_THREADS", "2")))
            # Full precision (FP32) gives clearer Hindi vowels than INT8 while using ~1.2 GiB RAM
            use_int8 = os.getenv("INDUS_INT8", "false").lower() == "true"

            model = TTSModel.load_model(config=str(cfg_resolved), quantize=use_int8)
            model.has_voice_cloning = False
            voice_state = model.get_state_for_audio_prompt(
                str(self._indus_dir / "voices" / "inaya.safetensors")
            )

            self._hi_normalizer = create_normalizer("hi-IN")
            self._en_normalizer = create_normalizer("en-IN")
            self._indus_model = model
            self._indus_voice = voice_state
            logger.info("Indus Pocket TTS (Inaya) loaded successfully (int8=%s)", use_int8)

    def _spell_identifiers(self, text: str, lang: str) -> str:
        from normalizer.hi_normalizer import say_hindi_digits

        def repl(m):
            before, digits, after = text[: m.start()], m.group(0), text[m.end() :]
            if re.search(_AMOUNT_BEFORE, before, re.I) or re.search(_AMOUNT_AFTER, after, re.I):
                return digits
            after_id_word = re.search(_ID_WORDS + r"\s*[:#-]?\s*$", before, re.I)
            if after_id_word or len(digits) >= 5:
                if lang == "english":
                    return " ".join(_EN_DIGITS[int(d)] for d in digits)
                return say_hindi_digits(digits)
            return digits

        return re.sub(r"(?<![\d,.])\d{3,}(?![\d,.])", repl, text)

    def _normalize_for_indus(self, text: str, lang: str) -> str:
        if lang == "english":
            spelled = self._spell_identifiers(text, "english")
            return self._en_normalizer.normalize(spelled)

        # Convert common romanised Hinglish words to Devanagari while preserving English words
        hinglish_ready = normalize_hinglish_for_hindi(text, for_inaya=True)
        spelled = self._spell_identifiers(hinglish_ready, "hindi")
        return self._hi_normalizer.normalize(spelled)

    def _synthesize_indus_wav(self, text: str, lang: str) -> bytes:
        self._ensure_indus_loaded()
        spoken_text = self._normalize_for_indus(text, lang)

        audio_chunks = []
        with self._indus_infer_lock:
            for chunk in self._indus_model.generate_audio_stream(
                model_state=self._indus_voice,
                text_to_generate=spoken_text,
                max_tokens=INDUS_MAX_TOKENS,
            ):
                if chunk is not None:
                    arr = chunk.detach().cpu().numpy().astype(np.float32)
                    if arr.size > 0:
                        audio_chunks.append(arr)

        if not audio_chunks:
            raise RuntimeError("Indus Pocket TTS returned empty audio.")

        full_audio = np.concatenate(audio_chunks)
        buf = io.BytesIO()
        sf.write(buf, full_audio, INDUS_SAMPLE_RATE, format="WAV", subtype="PCM_16")
        return buf.getvalue()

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

    def warmup(self) -> None:
        """Preload Indus Pocket TTS (Inaya) in background if enabled."""
        try:
            self._ensure_indus_loaded()
        except Exception:
            logger.exception("Warmup failed for Indus Pocket TTS")

    def _resolve_target(self, text: str, voice: Optional[str], gender: str) -> Tuple[str, str]:
        normalized_gender = "male" if (gender or "").strip().lower() == "male" else "female"
        requested = (voice or "auto").strip().lower()

        if requested == "auto":
            lang = detect_language(text)
        else:
            lang = LANG_ALIASES.get(requested, "hindi")

        return lang, normalized_gender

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
        lang, normalized_gender = self._resolve_target(cleaned, voice, gender)
        default_engine = os.getenv("DEFAULT_HINDI_ENGINE", "piper").strip().lower()

        # Explicit 'inaya' preset OR optional env override
        if lang == "inaya" or (
            default_engine == "inaya"
            and lang in ("hindi", "english")
            and normalized_gender == "female"
        ):
            target_lang = detect_language(cleaned) if lang == "inaya" else lang
            if target_lang not in ("hindi", "english"):
                target_lang = "hindi"
            try:
                return self._synthesize_indus_wav(cleaned, target_lang)
            except Exception:
                logger.exception("Indus Pocket TTS failed for lang=%s; falling back to Piper", target_lang)
                piper_map = PIPER_VOICES.get(f"{target_lang}_piper", PIPER_VOICES["hindi_piper"])
                fallback_text = normalize_hinglish_for_hindi(cleaned) if target_lang == "hindi" else cleaned
                return self._synthesize_piper_wav(fallback_text, piper_map["female"], speed)

        # Primary accurate engine for Hindi, English & regional languages: Piper ONNX
        if lang in ("hindi", "english", "english_uk"):
            piper_map = PIPER_VOICES[f"{lang}_piper"]
            spoken_text = normalize_hinglish_for_hindi(cleaned) if lang == "hindi" else cleaned
            return self._synthesize_piper_wav(spoken_text, piper_map[normalized_gender], speed)

        piper_map = PIPER_VOICES.get(lang, PIPER_VOICES["hindi_piper"])
        spoken_text = normalize_hinglish_for_hindi(cleaned) if lang == "hindi_piper" else cleaned
        return self._synthesize_piper_wav(spoken_text, piper_map[normalized_gender], speed)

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
