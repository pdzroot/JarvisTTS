#!/usr/bin/env python3
"""
Jarvis Natural Fluent Human Girl TTS Engine
Smooth continuous speech with zero robotic pauses and natural conversational pace.
"""

import sys
import os
import json
import asyncio
import subprocess
import shutil
import re
from pathlib import Path

CONFIG_PATH = Path(__file__).parent / "voices_config.json"
DEFAULT_OUTPUT = Path(__file__).parent / "output.mp3"

VOICE_MAP = {
    "hindi": "hi-IN-SwaraNeural",
    "hi": "hi-IN-SwaraNeural",
    "nepali": "ne-NP-HemkalaNeural",
    "ne": "ne-NP-HemkalaNeural",
    "np": "ne-NP-HemkalaNeural",
    "english": "en-IN-NeerjaExpressiveNeural",
    "en": "en-IN-NeerjaExpressiveNeural",
    "bengali": "bn-IN-TanishaaNeural",
    "bn": "bn-IN-TanishaaNeural",
    "tamil": "ta-IN-PallaviNeural",
    "ta": "ta-IN-PallaviNeural",
    "telugu": "te-IN-ShrutiNeural",
    "te": "te-IN-ShrutiNeural",
    "marathi": "mr-IN-AarohiNeural",
    "mr": "mr-IN-AarohiNeural",
    "gujarati": "gu-IN-DhwaniNeural",
    "gu": "gu-IN-DhwaniNeural",
    "kannada": "kn-IN-SapnaNeural",
    "kn": "kn-IN-SapnaNeural",
    "malayalam": "ml-IN-SobhanaNeural",
    "ml": "ml-IN-SobhanaNeural",
    "urdu": "ur-IN-GulNeural",
    "ur": "ur-IN-GulNeural",
}

MALE_VOICE_MAP = {
    "hindi": "hi-IN-MadhurNeural",
    "hi": "hi-IN-MadhurNeural",
    "nepali": "ne-NP-SagarNeural",
    "ne": "ne-NP-SagarNeural",
    "np": "ne-NP-SagarNeural",
    "english": "en-IN-PrabhatNeural",
    "en": "en-IN-PrabhatNeural",
    "bengali": "bn-IN-BashkarNeural",
    "bn": "bn-IN-BashkarNeural",
    "tamil": "ta-IN-ValluvarNeural",
    "ta": "ta-IN-ValluvarNeural",
    "telugu": "te-IN-MohanNeural",
    "te": "te-IN-MohanNeural",
    "marathi": "mr-IN-ManoharNeural",
    "mr": "mr-IN-ManoharNeural",
    "gujarati": "gu-IN-NiranjanNeural",
    "gu": "gu-IN-NiranjanNeural",
    "kannada": "kn-IN-GaganNeural",
    "kn": "kn-IN-GaganNeural",
    "malayalam": "ml-IN-MidhunNeural",
    "ml": "ml-IN-MidhunNeural",
    "urdu": "ur-IN-SalmanNeural",
    "ur": "ur-IN-SalmanNeural",
}

SCRIPT_VOICE_PATTERNS = (
    (r"[\u0980-\u09FF]", "bn-IN-TanishaaNeural"),
    (r"[\u0B80-\u0BFF]", "ta-IN-PallaviNeural"),
    (r"[\u0C00-\u0C7F]", "te-IN-ShrutiNeural"),
    (r"[\u0A80-\u0AFF]", "gu-IN-DhwaniNeural"),
    (r"[\u0C80-\u0CFF]", "kn-IN-SapnaNeural"),
    (r"[\u0D00-\u0D7F]", "ml-IN-SobhanaNeural"),
    (r"[\u0600-\u06FF]", "ur-IN-GulNeural"),
)

NEPALI_MARKERS = ("नेपाल", "नेपाली", "हजुर", "गर्छु", "सक्छु", "लागेको", "धेरै", "मलाई", "कस्तो", "सञ्चै")
NEPALI_CHA_RE = re.compile(r"(?:^|\s)छ(?:$|\s|[।?!,])")

# Safe Hinglish-to-Devanagari words (avoid colliding with common English words like "the" or "main")
WORD_FLOW_FIXES = {
    r"\bhello\b": "हेलो",
    r"\bbabu\b": "बाबू",
    r"\bjaanu\b": "जानू",
    r"\bkahan\s+the\b": "कहाँ थे",
    r"\bkahan\b": "कहाँ",
    r"\baap\b": "आप",
    r"\bitni\b": "इतनी",
    r"\bder\b": "देर",
    r"\bse\b": "से",
    r"\bmaine\b": "मैंने",
    r"\baapko\b": "आपको",
    r"\bbohot\b": "बहुत",
    r"\bbahut\b": "बहुत",
    r"\bmiss\b": "मिस",
    r"\bkiya\b": "किया",
    r"\bchaliye\b": "चलिए",
    r"\bbataiye\b": "बताइए",
    r"\bbatao\b": "बताओ",
    r"\bkhana\b": "खाना",
    r"\bkhaya\b": "खाया",
    r"\bnahi\b": "नहीं",
    r"\bnahin\b": "नहीं",
    r"\bbharat\b": "भारत",
    r"\bnamaste\b": "नमस्ते",
    r"\bshukriya\b": "शुक्रिया",
    r"\bkya\b": "क्या",
    r"\bkaise\b": "कैसे",
    r"\bkaisa\b": "कैसा",
    r"\bkaisi\b": "कैसी",
    r"\btheek\b": "ठीक",
    r"\bthik\b": "ठीक",
    r"\bachha\b": "अच्छा",
    r"\baccha\b": "अच्छा",
    r"\bbadhiya\b": "बढ़िया",
    r"\bhaan\b": "हाँ",
    r"\bhaanji\b": "हाँ जी",
    r"\bbolo\b": "बोलो",
    r"\bsuno\b": "सुनो",
    r"\bdekho\b": "देखो",
    r"\bchalo\b": "चलो",
    r"\bsocho\b": "सोचो",
    r"\bmera\b": "मेरा",
    r"\bmeri\b": "मेरी",
    r"\btera\b": "तेरा",
    r"\bteri\b": "तेरी",
    r"\bhum\b": "हम",
    r"\btum\b": "तुम",
    r"\btumhe\b": "तुम्हें",
    r"\babhi\b": "अभी",
    r"\bjaldi\b": "जल्दी",
    r"\bkaam\b": "काम",
    r"\bkuch\b": "कुछ",
    r"\bsab\b": "सब",
    r"\bhoon\b": "हूँ",
    r"\bhun\b": "हूँ",
    r"\bhai\b": "है",
    r"\bhain\b": "हैं",
    r"\braha\b": "रहा",
    r"\brahi\b": "रही",
    r"\brahe\b": "रहे",
    r"\bkaro\b": "करो",
    r"\bkarna\b": "करना",
    r"\bkarunga\b": "करूँगा",
    r"\bkarungi\b": "करूँगी",
    r"\bsamjha\b": "समझा",
    r"\bsamjho\b": "समझो",
    r"\bthoda\b": "थोड़ा",
    r"\bzyada\b": "ज़्यादा",
    r"\bbilkul\b": "बिल्कुल",
    r"\bzaroor\b": "ज़रूर",
    r"\bmadad\b": "मदद",
    r"\bmatlab\b": "मतलब",
    r"\bdost\b": "दोस्त",
    r"\bbhai\b": "भाई",
    r"\byaar\b": "यार",
    r"\bghar\b": "घर",
    r"\bpaani\b": "पानी",
    r"\bkhush\b": "खुश",
    r"\bpata\b": "पता",
    r"\bkyun\b": "क्यूँ",
    r"\bkyunki\b": "क्यूँकि",
    r"\blekin\b": "लेकिन",
    r"\bphir\b": "फिर",
    r"\bmagar\b": "मगर",
    r"\byahan\b": "यहाँ",
    r"\bwahan\b": "वहाँ",
    r"\bkabhi\b": "कभी",
    r"\bhamesha\b": "हमेशा",
    r"\bsirf\b": "सिर्फ़",
    r"\bbaat\b": "बात",
    r"\bwaqt\b": "वक़्त",
    r"\bsubah\b": "सुबह",
    r"\bshaam\b": "शाम",
    r"\bsahi\b": "सही",
    r"\bgalat\b": "ग़लत",
    r"\bkaun\b": "कौन",
    r"\bkitna\b": "कितना",
    r"\bpyar\b": "प्यार",
    r"\bpyaar\b": "प्यार",
    r"\bmausam\b": "मौसम",
    r"\baaj\b": "आज",
    r"\bkal\b": "कल",
}

ALLOWED_VOICE_ID_RE = re.compile(r"^[a-z]{2,3}-[A-Z]{2}-[A-Za-z0-9]+Neural$")
VALID_RATE_RE = re.compile(r"^([+-]?\d{1,2})%$")
VALID_PITCH_RE = re.compile(r"^([+-]?\d{1,2})Hz$")
CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def sanitize_rate(rate: str, default: str = "+10%") -> str:
    """Validate and clamp TTS rate percentage to safe [-50%, +50%] bounds."""
    if not rate:
        return default
    match = VALID_RATE_RE.match(rate.strip())
    if not match:
        raise ValueError("Invalid rate format. Use e.g. '+10%' or '-5%'.")
    val = max(-50, min(50, int(match.group(1))))
    return f"{val:+d}%"


def sanitize_pitch(pitch: str, default: str = "+0Hz") -> str:
    """Validate and clamp TTS pitch to safe [-20Hz, +20Hz] bounds."""
    if not pitch:
        return default
    match = VALID_PITCH_RE.match(pitch.strip())
    if not match:
        raise ValueError("Invalid pitch format. Use e.g. '+0Hz'.")
    val = max(-20, min(20, int(match.group(1))))
    return f"{val:+d}Hz"


def clean_speech_flow(text: str, convert_hinglish: bool = True) -> str:
    """Extra pauses aur stuttering ko remove karke natural sentence flow banata hai."""
    result = CONTROL_CHARS_RE.sub("", text)
    result = re.sub(r'[!]{2,}', '!', result)
    result = re.sub(r'[?]{2,}', '?', result)
    result = re.sub(r'[\.]{2,}', ', ', result)
    result = re.sub(r'[*_`#~|]+', ' ', result)

    if convert_hinglish:
        for pattern, replacement in WORD_FLOW_FIXES.items():
            result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)

    return re.sub(r'\s+', ' ', result).strip()

class JarvisTTS:
    def __init__(self, voice="hindi", rate="+10%"):
        self.voice = voice
        self.rate = rate  # +10% natural human casual speaking speed

    def resolve_voice(self, voice: str = None, text: str = None, gender: str = "female") -> str:
        """Resolve a language key, alias, 'auto', or allowlisted Edge voice ID."""
        selected = (voice or self.voice or "hindi").strip()
        lowered = selected.lower()
        voice_table = MALE_VOICE_MAP if (gender or "").strip().lower() == "male" else VOICE_MAP

        if lowered == "auto" and text:
            if any(marker in text for marker in NEPALI_MARKERS) or NEPALI_CHA_RE.search(text):
                return voice_table["nepali"]
            for pattern, voice_id in SCRIPT_VOICE_PATTERNS:
                if re.search(pattern, text):
                    lang_key = next((k for k, v in VOICE_MAP.items() if v == voice_id), "hindi")
                    return voice_table.get(lang_key, voice_id)
            return voice_table["hindi"]

        if lowered in voice_table:
            return voice_table[lowered]
        if ALLOWED_VOICE_ID_RE.match(selected):
            return selected
        return voice_table["hindi"]

    def _build_communicate(self, text: str, voice: str = None, rate: str = None, pitch: str = "+0Hz", gender: str = "female"):
        try:
            import edge_tts
        except ImportError:
            raise ImportError("edge-tts library install nahi hai. Run: pip install edge-tts")

        sanitized_text = CONTROL_CHARS_RE.sub("", text or "").strip()
        if not sanitized_text:
            raise ValueError("Text khali nahi hona chahiye.")

        voice_name = self.resolve_voice(voice, sanitized_text, gender=gender)
        speech_rate = sanitize_rate(rate, default=self.rate)
        speech_pitch = sanitize_pitch(pitch, default="+0Hz")
        processed_text = clean_speech_flow(
            sanitized_text,
            convert_hinglish=voice_name.startswith("hi-IN-")
        ) if voice_name.startswith(("hi-IN-", "en-IN-")) else sanitized_text

        # rate=+10% aur pitch=+0Hz dene se robotic pauses aur distortion khatam hota hai
        return edge_tts.Communicate(
            text=processed_text,
            voice=voice_name,
            rate=speech_rate,
            pitch=speech_pitch,
        )

    async def stream_audio_chunks_async(self, text: str, voice: str = None, rate: str = None, pitch: str = "+0Hz", gender: str = "female"):
        """Yield raw MP3 chunks live as edge-tts produces them (~0.4-0.8s TTFB), with 1 automatic clean retry."""
        last_exc = None
        for attempt in range(2):
            communicate = self._build_communicate(text, voice=voice, rate=rate, pitch=pitch, gender=gender)
            emitted = False
            try:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        data = chunk["data"]
                        if data:
                            emitted = True
                            yield data
                if emitted:
                    return
                last_exc = RuntimeError("TTS engine se koi audio receive nahi hui.")
            except Exception as exc:
                last_exc = exc
                if emitted or attempt == 1:
                    raise
            await asyncio.sleep(0.15)
        raise last_exc or RuntimeError("TTS engine failed.")

    async def generate_audio_bytes_async(self, text: str, voice: str = None, rate: str = None, pitch: str = "+0Hz", gender: str = "female") -> bytes:
        """Generate MP3 audio directly in memory for low-latency API streaming."""
        chunks = []
        async for chunk in self.stream_audio_chunks_async(text, voice=voice, rate=rate, pitch=pitch, gender=gender):
            chunks.append(chunk)
        return b"".join(chunks)

    async def generate_audio_async(self, text: str, output_path: str = None, voice: str = None, rate: str = None) -> str:
        output_file = output_path or str(DEFAULT_OUTPUT)
        communicate = self._build_communicate(text, voice=voice, rate=rate)
        await communicate.save(output_file)
        return output_file

    def generate_audio(self, text: str, output_path: str = None, voice: str = None, rate: str = None) -> str:
        return asyncio.run(self.generate_audio_async(text, output_path, voice, rate))

    def play_audio(self, audio_file: str) -> bool:
        players = ["mpv", "termux-media-player", "ffplay", "aplay"]
        for player in players:
            if shutil.which(player):
                try:
                    if player == "termux-media-player":
                        subprocess.run([player, "play", audio_file], check=True)
                    else:
                        subprocess.run([player, "--no-video", "--really-quiet", audio_file], check=True)
                    return True
                except Exception as e:
                    print(f"Error playing with {player}: {e}")
                    
        print(f"[!] Audio file save ho gayi hai: {audio_file}")
        return False

    def speak(self, text: str, voice: str = None, rate: str = None, play: bool = True) -> str:
        audio_file = self.generate_audio(text, voice=voice, rate=rate)
        if play:
            self.play_audio(audio_file)
        return audio_file


def main():
    tts = JarvisTTS()
    text = "हेलो बाबू, कहाँ थे आप इतनी देर से? मैंने आपको बहुत मिस किया, आपने खाना खाया या नहीं?"
    output_file = tts.speak(text)
    print(f"[✓] Fluent speech audio saved to: {output_file}")

if __name__ == "__main__":
    main()
