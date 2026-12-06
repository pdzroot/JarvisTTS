#!/usr/bin/env python3
"""
Generate separate sample audio files for all supported languages (India + Nepal).
"""

import os
import asyncio
from pathlib import Path
from jarvis_tts import JarvisTTS

SAMPLES_DIR = Path(__file__).parent / "samples"
SAMPLES_DIR.mkdir(parents=True, exist_ok=True)

LANG_TESTS = [
    ("nepali", "नमस्ते सर! म नेपालको भाषा नेपाली पनि एकदम राम्रोसँग बोल्न सक्छु। मलाई हजुरलाई मद्दत गर्न पाउँदा धेरै खुसी लागेको छ।", "nepali.mp3"),
    ("hindi", "नमस्ते सर! मैं भारत की भाषा हिन्दी एकदम साफ़, शुद्ध और मीठी आवाज़ में बोलती हूँ।", "hindi.mp3"),
    ("english_indian", "Hello Sir! I speak fluent and crystal clear Indian English. I am always ready to help you.", "english.mp3"),
    ("bengali", "নমস্কার স্যার! আমি বাংলা ভাষা খুব সুন্দর ভাবে বলতে পারি। আমি আপনাকে সাহায্য করতে প্রস্তুত।", "bengali.mp3"),
    ("tamil", "வணக்கம் ஐயா! நான் தமிழ் மொழியில் மிகத் தெளிவாக பேச முடியும். உங்களுக்கு உதவ நான் தயாராக உள்ளேன்.", "tamil.mp3"),
    ("telugu", "నమస్కారం సార్! నేను తెలుగు భాషను చాలా చక్కగా మరియు స్పష్టంగా మాట్లాడగలను.", "telugu.mp3"),
    ("marathi", "नमस्कार सर! मी मराठी भाषा अतिशय गोड आणि स्पष्टपणे बोलते. मी तुम्हाला मदत करायला तयार आहे.", "marathi.mp3"),
    ("gujarati", "નમસ્તે સર! હું ગુજરાતી ભાષા ખૂબ જ સરસ અને મીઠા અવાજમાં બોલી શકું છું.", "gujarati.mp3"),
    ("kannada", "ನಮಸ್ಕಾರ ಸರ್! ನಾನು ಕನ್ನಡ ಭಾಷೆಯನ್ನು ಬಹಳ ಸುಂದರವಾಗಿ ಮತ್ತು ಸ್ಪಷ್ಟವಾಗಿ ಮಾತನಾಡಬಲ್ಲೆ.", "kannada.mp3"),
    ("malayalam", "നമസ്കാരം സർ! എനിക്ക് മലയാളം വളരെ വ്യക്തമായും മനോഹരമായും സംസാരിക്കാൻ കഴിയും.", "malayalam.mp3"),
    ("urdu", "السلام علیکم سر! میں اردو زبان بہت شیریں اور خوبصورت انداز میں بول سکتی ہوں۔", "urdu.mp3")
]

async def generate_all():
    tts = JarvisTTS()
    print("Generating audio for all 11 languages...\n")
    
    for lang, text, filename in LANG_TESTS:
        out_path = str(SAMPLES_DIR / filename)
        print(f"[*] Processing {lang.upper()} -> {filename}")
        await tts.generate_audio_async(text, output_path=out_path, lang=lang)
        print(f"    ✓ Done: {out_path}")

    print("\nAll language audio files generated successfully in:", SAMPLES_DIR)

if __name__ == "__main__":
    asyncio.run(generate_all())
