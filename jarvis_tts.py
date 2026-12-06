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

NEPALI_MARKERS = ("नेपाल", "नेपाली", "हजुर", "गर्छु", "सक्छु", "लागेको", "धेरै", "मलाई", "कस्तो", "सञ्चै", "तपाईं", "तपाईँ", "छैन", "गर्नुहोस्")
NEPALI_CHA_RE = re.compile(r"(?:^|\s)छ(?:$|\s|[।?!,])")
DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]+")

# Unambiguous everyday Romanised Hindi (Hinglish) -> Devanagari mapping
# Avoids colliding with common English words like "do", "me", "to", "no", "so", "or", "hi", "the", "main"
HINGLISH_TO_DEVANAGARI = {
    "aaj": "आज", "aana": "आना", "aap": "आप", "aapka": "आपका", "aapke": "आपके",
    "aapki": "आपकी", "aapko": "आपको", "aapse": "आपसे", "aaram": "आराम", "aaya": "आया",
    "aayi": "आयी", "aaye": "आये", "abhi": "अभी", "accha": "अच्छा", "acche": "अच्छे",
    "acchi": "अच्छी", "achha": "अच्छा", "achhe": "अच्छे", "achhi": "अच्छी", "agar": "अगर",
    "akela": "अकेला", "alvida": "अलविदा", "andar": "अंदर", "apna": "अपना", "apne": "अपने",
    "apni": "अपनी", "arey": "अरे", "aur": "और", "awaz": "आवाज़", "awaaz": "आवाज़",
    "baad": "बाद", "baare": "बारे", "baat": "बात", "baatein": "बातें", "babu": "बाबू",
    "badhai": "बधाई", "badhiya": "बढ़िया", "bahar": "बाहर", "bahut": "बहुत", "baje": "बजे",
    "bana": "बना", "banaya": "बनाया", "bata": "बता", "bataiye": "बताइए", "batao": "बताओ",
    "batayo": "बताओ", "behen": "बहन", "bhai": "भाई", "bharat": "भारत", "bhasha": "भाषा",
    "bhashayein": "भाषाएँ", "bhejo": "भेजो", "bhi": "भी", "bhool": "भूल", "bhookh": "भूख",
    "bilkul": "बिल्कुल", "bina": "बिना", "bohot": "बहुत", "bol": "बोल", "bola": "बोला",
    "bole": "बोले", "boli": "बोली", "bolna": "बोलना", "bolo": "बोलो", "bolta": "बोलता",
    "bolti": "बोलती", "bura": "बुरा", "buri": "बुरी", "chahie": "चाहिए", "chahiye": "चाहिए",
    "chahta": "चाहता", "chahti": "चाहती", "chai": "चाय", "chal": "चल", "chala": "चला",
    "chale": "चले", "chaliye": "चलिए", "chalo": "चलो", "chalte": "चलते", "chalti": "चलती",
    "chinta": "चिंता", "chhodo": "छोड़ो", "chhoti": "छोटी", "dackho": "देखो", "dard": "दर्द",
    "dekh": "देख", "dekha": "देखा", "dekhiye": "देखिए", "dekho": "देखो", "dena": "देना",
    "der": "देर", "dhanyawad": "धन्यवाद", "dhanyavaad": "धन्यवाद", "dhyan": "ध्यान",
    "dikhao": "दिखाओ", "dil": "दिल", "din": "दिन", "diya": "दिया", "diye": "दिए",
    "diyi": "दी", "door": "दूर", "dost": "दोस्त", "dukh": "दुख", "duniya": "दुनिया",
    "ekdam": "एकदम", "galat": "ग़लत", "gaya": "गया", "gaye": "गए", "gayi": "गयी",
    "ghar": "घर", "gussa": "गुस्सा", "haan": "हाँ", "haanji": "हाँ जी", "haal": "हाल",
    "hai": "है", "hain": "हैं", "hamesha": "हमेशा", "haye": "हाय", "hello": "हेलो",
    "ho": "हो", "hoga": "होगा", "hogi": "होगी", "hona": "होना", "hoon": "हूँ",
    "hun": "हूँ", "hota": "होता", "hote": "होते", "hoti": "होती", "hua": "हुआ",
    "hui": "हुई", "hum": "हम", "humara": "हमारा", "humari": "हमारी", "huye": "हुए",
    "intezar": "इंतज़ार", "ishq": "इश्क़", "iska": "इसका", "iske": "इसके", "iski": "इसकी",
    "isliye": "इसलिए", "itna": "इतना", "itni": "इतनी", "ja": "जा", "jaana": "जाना",
    "jaan": "जान", "jaanu": "जानू", "jaao": "जाओ", "jab": "जब", "jahan": "जहाँ",
    "jaldi": "जल्दी", "jama": "जमा", "jao": "जाओ", "jaroori": "ज़रूरी", "jhooth": "झूठ", "ji": "जी",
    "jiska": "जिसका", "jitna": "जितना", "jitni": "जितनी", "jyada": "ज़्यादा", "kaam": "काम",
    "kab": "कब", "kabhi": "कभी", "kahan": "कहाँ", "kaho": "कहो", "kaisa": "कैसा",
    "kaise": "कैसे", "kaisi": "कैसी", "kal": "कल", "kam": "कम", "kar": "कर",
    "kara": "करा", "kardo": "कर दो", "karega": "करेगा", "karegi": "करेगी", "karenge": "करेंगे",
    "kariye": "करिए", "karna": "करना", "karo": "करो", "karta": "करता", "karte": "करते",
    "karti": "करती", "karunga": "करूँगा", "karungi": "करूँगी", "kaun": "कौन", "khana": "खाना",
    "khaya": "खाया", "khayal": "ख्याल", "khao": "खाओ", "khud": "ख़ुद", "khush": "ख़ुश",
    "khushi": "ख़ुशी", "kijiye": "कीजिए", "kisi": "किसी", "kiska": "किसका", "kisko": "किसको",
    "kitna": "कितना", "kitne": "कितने", "kitni": "कितनी", "kiya": "किया", "kiye": "किए",
    "koi": "कोई", "kohi": "कोई", "kripaya": "कृपया", "kuch": "कुछ", "kuchh": "कुछ",
    "kya": "क्या", "kyon": "क्यों", "kyun": "क्यूँ", "kyunki": "क्यूँकि", "ladki": "लड़की",
    "laga": "लगा", "lage": "लगे", "lagega": "लगेगा", "lagi": "लगी", "lagta": "लगता",
    "lagti": "लगती", "lekin": "लेकिन", "lena": "लेना", "liya": "लिया", "liye": "लिए",
    "liyi": "ली", "lijiye": "लीजिए", "likho": "लिखो", "maaf": "माफ़", "madad": "मदद",
    "magar": "मगर", "maine": "मैंने", "maloom": "मालूम", "mann": "मन", "mat": "मत",
    "matlab": "मतलब", "mausam": "मौसम", "mazza": "मज़ा", "mein": "में", "mera": "मेरा",
    "mere": "मेरे", "meri": "मेरी", "milna": "मिलना", "milte": "मिलते", "mujhe": "मुझे",
    "mujhse": "मुझसे", "na": "ना", "naam": "नाम", "nahi": "नहीं", "nahin": "नहीं",
    "namaskar": "नमस्कार", "namaste": "नमस्ते", "naraz": "नाराज़", "neeche": "नीचे",
    "neend": "नींद", "paani": "पानी", "paas": "पास", "padega": "पड़ेगा", "padhe": "पढ़े",
    "padho": "पढ़ो", "pagal": "पागल", "paisa": "पैसा", "paise": "पैसे", "pareshan": "परेशान",
    "parso": "परसों", "pasand": "पसंद", "pata": "पता", "peete": "पीते", "pehle": "पहले",
    "phir": "फिर", "poora": "पूरा", "poori": "पूरी", "pranam": "प्रणाम", "pucho": "पूछो",
    "pyaar": "प्यार", "pyar": "प्यार", "pyara": "प्यारा", "pyari": "प्यारी", "raat": "रात",
    "raha": "रहा", "rahe": "रहे", "rahi": "रही", "rehna": "रहना", "rehta": "रहता",
    "rehti": "रहती", "rakh": "रख", "rakha": "रखा", "rakho": "रखो", "rakhna": "रखना",
    "rakhunga": "रखूंगा", "rakhungi": "रखूंगी", "rona": "रोना", "ruko": "रुको", "saath": "साथ",
    "sab": "सब", "sabhi": "सभी", "sach": "सच", "sachhi": "सच्ची", "sahi": "सही",
    "sakta": "सकता", "sakte": "सकते", "sakti": "सकती", "samay": "समय", "samjha": "समझा",
    "samjho": "समझो", "sapna": "सपना", "sath": "साथ", "se": "से", "shaam": "शाम",
    "shayad": "शायद", "shukriya": "शुक्रिया", "sirf": "सिर्फ़", "socho": "सोचो",
    "sona": "सोना", "subah": "सुबह", "suhana": "सुहाना", "sun": "सुन", "suna": "सुना",
    "suno": "सुनो", "sunna": "सुनना", "sunta": "सुनता", "sunti": "सुनती", "tak": "तक",
    "takleef": "तकलीफ़", "tarah": "तरह", "taraf": "तरफ़", "tera": "तेरा", "tere": "तेरे",
    "teri": "तेरी", "thak": "थक", "theek": "ठीक", "thik": "ठीक", "thoda": "थोड़ा",
    "thodi": "थोड़ी", "toh": "तो", "tum": "तुम", "tumhara": "तुम्हारा", "tumhari": "तुम्हारी",
    "tumhe": "तुम्हें", "udaas": "उदास", "udas": "उदास", "unka": "उनका", "unke": "उनके",
    "unki": "उनकी", "upar": "ऊपर", "uska": "उसका", "uske": "उसके", "uski": "उसकी",
    "wahan": "वहाँ", "wapas": "वापस", "waqt": "वक़्त", "warna": "वरना", "woh": "वो",
    "yaad": "याद", "yahan": "यहाँ", "yeh": "यह", "zaroor": "ज़रूर", "zaroori": "ज़रूरी",
    "zindagi": "ज़िंदगी", "zyada": "ज़्यादा",
}

HINGLISH_WORD_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in sorted(HINGLISH_TO_DEVANAGARI.keys(), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)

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


_ONES = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen", "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def _int_to_english(n: int) -> str:
    """Convert non-negative integer to natural English words."""
    if n < 0:
        return f"minus {_int_to_english(-n)}"
    if n < 20:
        return _ONES[n]
    if n < 100:
        rem = n % 10
        return _TENS[n // 10] if rem == 0 else f"{_TENS[n // 10]} {_ONES[rem]}"
    if n < 1000:
        rem = n % 100
        head = f"{_ONES[n // 100]} hundred"
        return head if rem == 0 else f"{head} {_int_to_english(rem)}"
    for scale, name in ((1_000_000_000, "billion"), (1_000_000, "million"), (1_000, "thousand")):
        if n >= scale:
            rem = n % scale
            head = f"{_int_to_english(n // scale)} {name}"
            return head if rem == 0 else f"{head} {_int_to_english(rem)}"
    return str(n)


def _digits_to_english(digits: str) -> str:
    return " ".join(_ONES[int(ch)] for ch in digits if ch.isdigit())


def _number_str_to_english(num_str: str) -> str:
    clean = num_str.replace(",", "")
    if "." in clean:
        whole, frac = clean.split(".", 1)
        whole_words = _int_to_english(int(whole)) if whole else "zero"
        return f"{whole_words} point {_digits_to_english(frac)}" if frac else whole_words
    if len(clean) > 1 and clean.startswith("0"):
        return _digits_to_english(clean)
    val = int(clean)
    if val >= 100_000_000_000:
        return _digits_to_english(clean)
    return _int_to_english(val)


def _normalize_indian_numbers_and_ids(text: str) -> str:
    """Speak all numbers, ₹/Rs amounts, times, percentages, and OTP/IDs in clear English."""
    # 1. Time (e.g. 10:30 -> ten thirty, 03:05 -> three oh five)
    def _time_repl(m):
        hour, minute = int(m.group(1)), int(m.group(2))
        if hour > 24 or minute > 59:
            return m.group(0)
        h_word = _int_to_english(hour)
        if minute == 0:
            return f"{h_word} o'clock"
        if minute < 10:
            return f"{h_word} oh {_ONES[minute]}"
        return f"{h_word} {_int_to_english(minute)}"

    result = re.sub(r"\b(\d{1,2}):(\d{2})\b", _time_repl, text)

    # 2. Currency: ₹2,800 / Rs. 2,800 / 2800 रुपये -> two thousand eight hundred rupees; $100 -> one hundred dollars
    result = re.sub(
        r"(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d+)?)(?:\s*(?:रुपये|रुपए|रुपया|रु\.?|rupees?))?",
        lambda m: f"{_number_str_to_english(m.group(1))} rupees",
        result,
        flags=re.IGNORECASE,
    )
    result = re.sub(
        r"(?<![A-Za-z0-9.])([\d,]+(?:\.\d+)?)\s*(?:रुपये|रुपए|रुपया|rupees?)(?![\u0900-\u097FA-Za-z0-9_])",
        lambda m: f"{_number_str_to_english(m.group(1))} rupees",
        result,
        flags=re.IGNORECASE,
    )
    result = re.sub(
        r"\$\s*([\d,]+(?:\.\d+)?)",
        lambda m: f"{_number_str_to_english(m.group(1))} dollars",
        result,
    )

    # 3. Percentages: 50% -> fifty percent
    result = re.sub(
        r"(?<![A-Za-z0-9.])([\d,]+(?:\.\d+)?)\s*%",
        lambda m: f"{_number_str_to_english(m.group(1))} percent",
        result,
    )

    # 4. OTP / PIN / ID / Order / Phone numbers -> English digit by digit (e.g. OTP 4821 -> OTP four eight two one)
    id_re = re.compile(
        r"(?<![\u0900-\u097FA-Za-z0-9_])(otp|pin|id|code|no\.?|number|order|account|phone|mobile|खाता|ओटीपी|पिन|कोड|नंबर|ऑर्डर|फ़ोन|फोन|मोबाइल)\s*[:#-]?\s*(\d[\d-]{1,})",
        re.IGNORECASE,
    )
    result = id_re.sub(
        lambda m: f"{m.group(1)} {_digits_to_english(m.group(2))}",
        result,
    )

    # 5. Any remaining standalone numbers (5+ digits digit-by-digit, otherwise cardinal English words)
    def _num_repl(m):
        raw = m.group(0)
        plain = raw.replace(",", "")
        if "." not in plain and (len(plain) >= 5 or (len(plain) > 1 and plain.startswith("0"))):
            return _digits_to_english(plain)
        return _number_str_to_english(raw)

    result = re.sub(
        r"(?<![A-Za-z0-9:./-])\d{1,3}(?:,\d{2,3})+(?:\.\d+)?(?![A-Za-z0-9:/-])|(?<![A-Za-z0-9:./-])\d+(?:\.\d+)?(?![A-Za-z0-9:/-])",
        _num_repl,
        result,
    )
    return result


def clean_speech_flow(text: str, convert_hinglish: bool = True) -> str:
    """Extra pauses, emojis, markdown aur stuttering ko remove karke natural Hindi girl flow banata hai."""
    result = CONTROL_CHARS_RE.sub("", text)
    result = EMOJI_RE.sub(" ", result)
    result = _normalize_indian_numbers_and_ids(result)
    result = re.sub(r'[!]{2,}', '!', result)
    result = re.sub(r'[?]{2,}', '?', result)
    result = re.sub(r'[\.]{2,}', ', ', result)
    result = re.sub(r'[*_`#~|]+', ' ', result)
    result = re.sub(r'[\r\n]+', '. ', result)

    if convert_hinglish:
        result = re.sub(r"\bkahan\s+the\b", "कहाँ थे", result, flags=re.IGNORECASE)
        result = HINGLISH_WORD_RE.sub(
            lambda m: HINGLISH_TO_DEVANAGARI[m.group(0).lower()],
            result,
        )

    return re.sub(r'\s+', ' ', result).strip()

class JarvisTTS:
    def __init__(self, voice="hindi", rate="+5%"):
        self.voice = "hindi"
        self.rate = rate  # +5% natural Inaya-style Hindi girl conversational pace

    def resolve_voice(self, voice: str = None, text: str = None, gender: str = "female") -> str:
        """Render fixed to Hindi Girl Voice only (hi-IN-SwaraNeural)."""
        return VOICE_MAP["hindi"]

    def _build_communicate(self, text: str, voice: str = None, rate: str = None, pitch: str = "+0Hz", gender: str = "female"):
        try:
            import edge_tts
        except ImportError:
            raise ImportError("edge-tts library install nahi hai. Run: pip install edge-tts")

        voice_name = self.resolve_voice(voice, text or "", gender=gender)
        speech_rate = sanitize_rate(rate, default=self.rate)
        speech_pitch = sanitize_pitch(pitch, default="+0Hz")
        processed_text = clean_speech_flow(
            text or "",
            convert_hinglish=voice_name.startswith("hi-IN-"),
        )
        if not processed_text:
            raise ValueError("Text khali nahi hona chahiye.")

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
