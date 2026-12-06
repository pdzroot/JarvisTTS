"""
Text normalization, language auto-detection, and input sanitization
for 100% self-hosted Jarvis TTS (Indus Pocket TTS + Piper).
"""

import re

CONTROL_CHARS_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
EMOJI_RE = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F\u200D]+")
MARKDOWN_RE = re.compile(r"[*_`~#>]+")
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

# Unambiguous everyday Romanised Hindi (Hinglish) -> Devanagari mapping
# Avoids English words like "do", "me", "to", "no", "so", "or", "hi", "the", "hello", "miss"
HINGLISH_TO_DEVANAGARI = {
    "aaj": "आज",
    "aana": "आना",
    "aap": "आप",
    "aapka": "आपका",
    "aapke": "आपके",
    "aapki": "आपकी",
    "aapko": "आपको",
    "aapse": "आपसे",
    "aaram": "आराम",
    "aaya": "आया",
    "aayi": "आयी",
    "aaye": "आये",
    "abhi": "अभी",
    "accha": "अच्छा",
    "acche": "अच्छे",
    "acchi": "अच्छी",
    "achha": "अच्छा",
    "achhe": "अच्छे",
    "achhi": "अच्छी",
    "agar": "अगर",
    "akela": "अकेला",
    "alvida": "अलविदा",
    "andar": "अंदर",
    "apna": "अपना",
    "apne": "अपने",
    "apni": "अपनी",
    "arey": "अरे",
    "aur": "और",
    "awaz": "आवाज़",
    "awaaz": "आवाज़",
    "baad": "बाद",
    "baare": "बारे",
    "baat": "बात",
    "baatein": "बातें",
    "babu": "बाबू",
    "badhai": "बधाई",
    "bahar": "बाहर",
    "bahut": "बहुत",
    "baje": "बजे",
    "bana": "बना",
    "banaya": "बनाया",
    "bata": "बता",
    "bataiye": "बताइए",
    "batao": "बताओ",
    "batayo": "बताओ",
    "behen": "बहन",
    "bhai": "भाई",
    "bharat": "भारत",
    "bhasha": "भाषा",
    "bhashayein": "भाषाएँ",
    "bhejo": "भेजो",
    "bhi": "भी",
    "bhool": "भूल",
    "bhookh": "भूख",
    "bilkul": "बिल्कुल",
    "bina": "बिना",
    "bohot": "बहुत",
    "bol": "बोल",
    "bola": "बोला",
    "bole": "बोले",
    "boli": "बोली",
    "bolna": "बोलना",
    "bolo": "बोलो",
    "bolta": "बोलता",
    "bolti": "बोलती",
    "bura": "बुरा",
    "buri": "बुरी",
    "chahie": "चाहिए",
    "chahiye": "चाहिए",
    "chahta": "चाहता",
    "chahti": "चाहती",
    "chai": "चाय",
    "chal": "चल",
    "chala": "चला",
    "chale": "चले",
    "chaliye": "चलिए",
    "chalo": "चलो",
    "chalte": "चलते",
    "chalti": "चलती",
    "chinta": "चिंता",
    "chhodo": "छोड़ो",
    "chhoti": "छोटी",
    "dackho": "देखो",
    "dard": "दर्द",
    "dekh": "देख",
    "dekha": "देखा",
    "dekhiye": "देखिए",
    "dekho": "देखो",
    "dena": "देना",
    "der": "देर",
    "dhanyawad": "धन्यवाद",
    "dhanyavaad": "धन्यवाद",
    "dhyan": "ध्यान",
    "dikhao": "दिखाओ",
    "dil": "दिल",
    "din": "दिन",
    "diya": "दिया",
    "diye": "दिए",
    "diyi": "दी",
    "door": "दूर",
    "dost": "दोस्त",
    "dukh": "दुख",
    "duniya": "दुनिया",
    "ekdam": "एकदम",
    "galat": "गलत",
    "gaya": "गया",
    "gaye": "गए",
    "gayi": "गयी",
    "ghar": "घर",
    "gussa": "गुस्सा",
    "haan": "हाँ",
    "haanji": "हाँ जी",
    "haal": "हाल",
    "hai": "है",
    "hain": "हैं",
    "hamesha": "हमेशा",
    "haye": "हाय",
    "hello": "हेलो",
    "ho": "हो",
    "hoga": "होगा",
    "hogi": "होगी",
    "hona": "होना",
    "hoon": "हूँ",
    "hota": "होता",
    "hote": "होते",
    "hoti": "होती",
    "hua": "हुआ",
    "hui": "हुई",
    "hum": "हम",
    "humara": "हमारा",
    "humari": "हमारी",
    "huye": "हुए",
    "intezar": "इंतज़ार",
    "ishq": "इश्क़",
    "iska": "इसका",
    "iske": "इसके",
    "iski": "इसकी",
    "isliye": "इसलिए",
    "itna": "इतना",
    "itni": "इतनी",
    "ja": "जा",
    "jaana": "जाना",
    "jaan": "जान",
    "jaanu": "जानू",
    "jaao": "जाओ",
    "jab": "जब",
    "jahan": "जहाँ",
    "jaldi": "जल्दी",
    "jao": "जाओ",
    "jaroori": "ज़रूरी",
    "jhooth": "झूठ",
    "ji": "जी",
    "jiska": "जिसका",
    "jitna": "जितना",
    "jitni": "जितनी",
    "jyada": "ज़्यादा",
    "kaam": "काम",
    "kab": "कब",
    "kahan": "कहाँ",
    "kaho": "कहो",
    "kaisa": "कैसा",
    "kaise": "कैसे",
    "kaisi": "कैसी",
    "kal": "कल",
    "kam": "कम",
    "kar": "कर",
    "kara": "करा",
    "kardo": "कर दो",
    "karega": "करेगा",
    "karegi": "करेगी",
    "karenge": "करेंगे",
    "kariye": "करिए",
    "karna": "करना",
    "karo": "करो",
    "karta": "करता",
    "karte": "करते",
    "karti": "करती",
    "kaun": "कौन",
    "khana": "खाना",
    "khaya": "खाया",
    "khayal": "ख्याल",
    "khao": "खाओ",
    "khud": "ख़ुद",
    "khush": "ख़ुश",
    "khushi": "ख़ुशी",
    "kijiye": "कीजिए",
    "kisi": "किसी",
    "kiska": "किसका",
    "kisko": "किसको",
    "kitna": "कितना",
    "kitne": "कितने",
    "kitni": "कितनी",
    "kiya": "किया",
    "kiye": "किए",
    "koi": "कोई",
    "kohi": "कोई",
    "kripaya": "कृपया",
    "kuch": "कुछ",
    "kuchh": "कुछ",
    "kya": "क्या",
    "kyon": "क्यों",
    "kyun": "क्यों",
    "kyunki": "क्योंकि",
    "ladki": "लड़की",
    "laga": "लगा",
    "lage": "लगे",
    "lagega": "लगेगा",
    "lagi": "लगी",
    "lagta": "लगता",
    "lagti": "लगती",
    "lekin": "लेकिन",
    "lena": "लेना",
    "liya": "लिया",
    "liye": "लिए",
    "liyi": "ली",
    "lijiye": "लीजिए",
    "likho": "लिखो",
    "maaf": "माफ़",
    "madad": "मदद",
    "magar": "मगर",
    "main": "मैं",
    "maine": "मैंने",
    "maloom": "मालूम",
    "mann": "मन",
    "mat": "मत",
    "mausam": "मौसम",
    "mazza": "मज़ा",
    "mein": "में",
    "mera": "मेरा",
    "mere": "मेरे",
    "meri": "मेरी",
    "milna": "मिलना",
    "milte": "मिलते",
    "mujhe": "मुझे",
    "mujhse": "मुझसे",
    "na": "ना",
    "naam": "नाम",
    "nahi": "नहीं",
    "nahin": "नहीं",
    "namaskar": "नमस्कार",
    "namaste": "नमस्ते",
    "naraz": "नाराज़",
    "neeche": "नीचे",
    "neend": "नींद",
    "paani": "पानी",
    "paas": "पास",
    "padega": "पड़ेगा",
    "padhe": "पढ़े",
    "padho": "पढ़ो",
    "pagal": "पागल",
    "paisa": "पैसा",
    "paise": "पैसे",
    "pareshan": "परेशान",
    "parso": "परसों",
    "pasand": "पसंद",
    "pata": "पता",
    "peete": "पीते",
    "pehle": "पहले",
    "phir": "फिर",
    "poora": "पूरा",
    "poori": "पूरी",
    "pranam": "प्रणाम",
    "pucho": "पूछो",
    "pyaar": "प्यार",
    "pyar": "प्यार",
    "pyara": "प्यारा",
    "pyari": "प्यारी",
    "raat": "रात",
    "raha": "रहा",
    "rahe": "रहे",
    "rahi": "रही",
    "rehna": "रहना",
    "rehta": "रहता",
    "rehti": "रहती",
    "rakh": "रख",
    "rakha": "रखा",
    "rakho": "रखो",
    "rakhna": "रखना",
    "rakhunga": "रखूंगा",
    "rakhungi": "रखूंगी",
    "rona": "रोना",
    "ruko": "रुको",
    "saath": "साथ",
    "sab": "सब",
    "sabhi": "सभी",
    "sach": "सच",
    "sachhi": "सच्ची",
    "sahi": "सही",
    "sakta": "सकता",
    "sakte": "सकते",
    "sakti": "सकती",
    "samay": "समय",
    "samjha": "समझा",
    "samjho": "समझो",
    "sapna": "सपना",
    "sath": "साथ",
    "shaam": "शाम",
    "shayad": "शायद",
    "shukriya": "शुक्रिया",
    "socho": "सोचो",
    "sona": "सोना",
    "subah": "सुबह",
    "suhana": "सुहाना",
    "sun": "सुन",
    "suna": "सुना",
    "suno": "सुनो",
    "sunna": "सुनना",
    "sunta": "सुनता",
    "sunti": "सुनती",
    "tak": "तक",
    "takleef": "तकलीफ़",
    "tarah": "तरह",
    "taraf": "तरफ़",
    "tera": "तेरा",
    "tere": "तेरे",
    "teri": "तेरी",
    "thak": "थक",
    "theek": "ठीक",
    "thik": "ठीक",
    "thoda": "थोड़ा",
    "thodi": "थोड़ी",
    "toh": "तो",
    "tum": "तुम",
    "tumhara": "तुम्हारा",
    "tumhari": "तुम्हारी",
    "tumhe": "तुम्हें",
    "udaas": "उदास",
    "udas": "उदास",
    "unka": "उनका",
    "unke": "उनके",
    "unki": "उनकी",
    "upar": "ऊपर",
    "uska": "उसका",
    "uske": "उसके",
    "uski": "उसकी",
    "wahan": "वहाँ",
    "wapas": "वापस",
    "waqt": "वक़्त",
    "warna": "वरना",
    "woh": "वो",
    "yaad": "याद",
    "yahan": "यहाँ",
    "yeh": "यह",
    "zaroor": "ज़रूर",
    "zaroori": "ज़रूरी",
    "zindagi": "ज़िंदगी",
    "zyada": "ज़्यादा",
}

HINGLISH_WORD_RE = re.compile(
    r"\b(" + "|".join(re.escape(k) for k in sorted(HINGLISH_TO_DEVANAGARI.keys(), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


def sanitize_text(text: str) -> str:
    cleaned = CONTROL_CHARS_RE.sub("", text or "")
    cleaned = EMOJI_RE.sub(" ", cleaned)
    cleaned = MARKDOWN_RE.sub("", cleaned)
    cleaned = re.sub(r"[\r\n]+", ". ", cleaned)
    cleaned = re.sub(r"[!]{2,}", "!", cleaned)
    cleaned = re.sub(r"[?]{2,}", "?", cleaned)
    cleaned = re.sub(r"\.{2,}", ".", cleaned)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    if not cleaned:
        raise ValueError("Text khali nahi hona chahiye.")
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
    if words.intersection(HINGLISH_TO_DEVANAGARI.keys()):
        return "hindi"
    return "english"


# Remove nukta only on Perso-Arabic loan consonants (keeps ड़/ढ़ intact for words like लड़की/पढ़ना)
NUKTA_REPLACEMENTS = (
    ("क़", "क"),
    ("ख़", "ख"),
    ("ग़", "ग"),
    ("ज़", "ज"),
    ("फ़", "फ"),
)

DEVANAGARI_LOANWORDS = {
    "हेलो": "hello",
    "हैलो": "hello",
    "सर्वर": "server",
    "सिस्टम": "system",
    "ऑनलाइन": "online",
    "पेमेंट": "payment",
    "सक्सेसफुल": "successful",
    "जार्विस": "Jarvis",
    "जीनियस": "Genius",
    "व्हाट्सएप": "WhatsApp",
    "मैसेज": "message",
    "अलार्म": "alarm",
    "टाइमर": "timer",
    "बैटरी": "battery",
    "इंटरनेट": "internet",
    "वाईफाई": "WiFi",
    "मोबाइल": "mobile",
    "फोन": "phone",
    "फ़ोन": "phone",
}

_ONES = (
    "zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine",
    "ten", "eleven", "twelve", "thirteen", "fourteen", "fifteen", "sixteen",
    "seventeen", "eighteen", "nineteen",
)
_TENS = ("", "", "twenty", "thirty", "forty", "fifty", "sixty", "seventy", "eighty", "ninety")


def _int_to_english(n: int) -> str:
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


def normalize_numbers_to_english(text: str) -> str:
    """Speak all numbers, ₹/Rs amounts, times, percentages, and OTP/IDs in English words."""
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
    result = re.sub(
        r"(?<![A-Za-z0-9.])([\d,]+(?:\.\d+)?)\s*%",
        lambda m: f"{_number_str_to_english(m.group(1))} percent",
        result,
    )
    id_re = re.compile(
        r"(?<![\u0900-\u097FA-Za-z0-9_])(otp|pin|id|code|no\.?|number|order|account|phone|mobile|खाता|ओटीपी|पिन|कोड|नंबर|ऑर्डर|फ़ोन|फोन|मोबाइल)\s*[:#-]?\s*(\d[\d-]{1,})",
        re.IGNORECASE,
    )
    result = id_re.sub(
        lambda m: f"{m.group(1)} {_digits_to_english(m.group(2))}",
        result,
    )

    def _num_repl(m):
        raw = m.group(0)
        plain = raw.replace(",", "")
        if "." not in plain and (len(plain) >= 5 or (len(plain) > 1 and plain.startswith("0"))):
            return _digits_to_english(plain)
        return _number_str_to_english(raw)

    return re.sub(
        r"(?<![A-Za-z0-9:./-])\d{1,3}(?:,\d{2,3})+(?:\.\d+)?(?![A-Za-z0-9:/-])|(?<![A-Za-z0-9:./-])\d+(?:\.\d+)?(?![A-Za-z0-9:/-])",
        _num_repl,
        result,
    )


def normalize_hinglish_for_hindi(text: str, for_inaya: bool = False) -> str:
    """Convert Romanised Hinglish words into Devanagari and speak numbers in English."""
    result = normalize_numbers_to_english(text)
    result = HINGLISH_WORD_RE.sub(
        lambda m: HINGLISH_TO_DEVANAGARI[m.group(0).lower()],
        result,
    )
    if for_inaya:
        for dev_word, eng_word in DEVANAGARI_LOANWORDS.items():
            result = result.replace(dev_word, eng_word)
        for src, dst in NUKTA_REPLACEMENTS:
            result = result.replace(src, dst)
    return result


def parse_speed_multiplier(rate: str = None, emotion: str = "normal") -> float:
    """Convert percentage rate string (e.g. '+10%') or emotion into speed multiplier."""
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
