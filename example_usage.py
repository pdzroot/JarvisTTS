#!/usr/bin/env python3
"""
Example: All-India Languages TTS Demos
"""

from jarvis_tts import JarvisTTS

def run_demos():
    tts = JarvisTTS()

    demos = [
        ("Hindi", "नमस्ते सर! मैं आपकी क्या सहायता कर सकती हूँ?", "hindi"),
        ("Bengali", "নমস্কার স্যার! আমি আপনাকে কিভাবে সাহায্য করতে পারি?", "bengali"),
        ("Tamil", "வணக்கம் ஐயா! நான் உங்களுக்கு எப்படி உதவ முடியும்?", "tamil"),
        ("Telugu", "నమస్కారం సార్! నేను మీకు ఎలా సహాయం చేయగలను?", "telugu"),
        ("Gujarati", "નમસ્તે સર! હું તમારી શું મદદ કરી શકું?", "gujarati"),
        ("Marathi", "नमस्कार सर! मी तुम्हाला कशी मदत करू शकते?", "marathi"),
        ("Urdu", "السلام علیکم سر! میں آپ کی کیا مدد کر سکتی ہوں؟", "urdu"),
        ("Indian English", "Hello Sir! How may I assist you today?", "english_indian")
    ]

    for lang_name, text, lang_code in demos:
        print(f"[*] Testing {lang_name} ({lang_code}): {text}")
        output = tts.speak(text, lang=lang_code)
        print(f"    Saved: {output}\n")

if __name__ == "__main__":
    run_demos()
