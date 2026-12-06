"""
Text normalization, language auto-detection, and input sanitization
for 100% self-hosted Jarvis TTS (Kokoro-82M + Piper).
"""

import re

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
VALID_RATE_RE = re.compile(r"^([+-]?\d{1,2})%$")

SCRIPT_PATTERNS = (
    (re.compile(r"[\u0980-\u09FF]"), "bengali"),
    (re.compile(r"[\u0B80-\u0BFF]"), "tamil"),
    (re.compile(r"[\u0C00-\u0C7F]"), "telugu"),
    (re.compile(r"[\u0A80-\u0AFF]"), "gujarati"),
    (re.compile(r"[\u0C80-\u0CFF]"), "kannada"),
    (re.compile(r"[\u0D00-\u0D7F]"), "malayalam"),
    (re.compile(r"[\u0600-\u06FF]"), "urdu"),
)

DEVANAGARI_RE = re.compile(r"[\u0900-\u097F]")

NEPALI_MARKERS = (
    "नेपाल",
    "नेपाली",
    "हजुर",
    "गर्छु",
    "सक्छु",
    "लागेको",
    "धेरै",
    "मलाई",
    "तपाईं",
    "तपाईँ",
    "कस्तो",
    "सञ्चै",
    "राम्रोसँग",
    "हुनुहुन्छ",
    "छैन",
    "गर्नुहोस्",
)
NEPALI_CHA_RE = re.compile(r"(?:^|\s)छ(?:$|\s|[।?!,])")

HINGLISH_WORDS = {
    "aap", "aapka", "aapko", "abhi", "accha", "achha", "babu", "bataiye",
    "bharat", "bhasha", "bolo", "bolti", "bohot", "chaliye", "chinta", "der",
    "dhanyawad", "haan", "haanji", "hai", "hain", "hoon", "hum", "itni",
    "jaanu", "jaldi", "kaam", "kahan", "kaisa", "kaise", "kaisi", "karo",
    "khana", "khaya", "kiya", "kuch", "kya", "main", "maine", "mera", "meri",
    "nahi", "namaste", "pyaar", "pyar", "sab", "shukriya", "suno", "theek",
    "thik", "tum",
}

WORD_FLOW_FIXES = {
    r"\bhello\b": "हेलो",
    r"\bbabu\b": "बाबू",
    r"\bjaanu\b": "जानू",
    r"\bkahan\b": "कहाँ",
    r"\baap\b": "आप",
    r"\baapka\b": "आपका",
    r"\baapko\b": "आपको",
    r"\bitni\b": "इतनी",
    r"\bder\b": "देर",
    r"\bmaine\b": "मैंने",
    r"\bbohot\b": "बहुत",
    r"\bmiss\b": "मिस",
    r"\bkiya\b": "किया",
    r"\bchaliye\b": "चलिए",
    r"\bbataiye\b": "बताइए",
    r"\bkhana\b": "खाना",
    r"\bkhaya\b": "खाया",
    r"\bnahi\b": "नहीं",
    r"\bbharat\b": "भारत",
    r"\bnamaste\b": "नमस्ते",
    r"\bshukriya\b": "शुक्रिया",
    r"\bdhanyawad\b": "धन्यवाद",
    r"\bkya\b": "क्या",
    r"\bkaise\b": "कैसे",
    r"\bkaisa\b": "कैसा",
    r"\bkaisi\b": "कैसी",
    r"\btheek\b": "ठीक",
    r"\bthik\b": "ठीक",
    r"\bachha\b": "अच्छा",
    r"\baccha\b": "अच्छा",
    r"\bhaan\b": "हाँ",
    r"\bhaanji\b": "हाँ जी",
    r"\bbolo\b": "बोलो",
    r"\bsuno\b": "सुनो",
    r"\bmera\b": "मेरा",
    r"\bmeri\b": "मेरी",
    r"\bhum\b": "हम",
    r"\btum\b": "तुम",
    r"\babhi\b": "अभी",
    r"\bjaldi\b": "जल्दी",
    r"\bkaam\b": "काम",
    r"\bkuch\b": "कुछ",
    r"\bsab\b": "सब",
    r"\bmain\b": "मैं",
    r"\bhoon\b": "हूँ",
    r"\bhai\b": "है",
    r"\bhain\b": "हैं",
    r"\bpyar\b": "प्यार",
    r"\bpyaar\b": "प्यार",
}


def sanitize_text(text: str) -> str:
    cleaned = CONTROL_CHARS_RE.sub("", text or "").strip()
    if not cleaned:
        raise ValueError("Text khali nahi hona chahiye.")
    cleaned = re.sub(r"[!]{2,}", "!", cleaned)
    cleaned = re.sub(r"[?]{2,}", "?", cleaned)
    cleaned = re.sub(r"\.{2,}", " ", cleaned)
    return cleaned


def detect_language(text: str) -> str:
    """Auto-detect Hindi, Nepali, Indian regional scripts, or English."""
    if any(marker in text for marker in NEPALI_MARKERS) or NEPALI_CHA_RE.search(text):
        return "nepali"
    for pattern, lang in SCRIPT_PATTERNS:
        if pattern.search(text):
            return lang
    if DEVANAGARI_RE.search(text):
        return "hindi"

    words = set(re.findall(r"\b[a-z]+\b", text.lower()))
    if words.intersection(HINGLISH_WORDS):
        return "hindi"
    return "english"


def normalize_hinglish_for_hindi(text: str) -> str:
    """Convert common Hinglish words into Devanagari for cleaner Hindi pronunciation."""
    result = text
    for pattern, replacement in WORD_FLOW_FIXES.items():
        result = re.sub(pattern, replacement, result, flags=re.IGNORECASE)
    return result


def parse_speed_multiplier(rate: str = None, emotion: str = "normal") -> float:
    """Convert percentage rate string (e.g. '+10%') or emotion into Kokoro/Piper speed."""
    emotion_speeds = {
        "normal": 1.05,
        "happy": 1.10,
        "playful": 1.08,
        "romantic": 0.96,
        "sad": 0.92,
    }
    if not rate:
        return emotion_speeds.get((emotion or "normal").lower(), 1.05)

    match = VALID_RATE_RE.match(rate.strip())
    if not match:
        raise ValueError("Invalid rate format. Use e.g. '+10%' or '-5%'.")
    pct = max(-40, min(50, int(match.group(1))))
    return round(max(0.6, min(1.5, 1.0 + (pct / 100.0))), 2)
