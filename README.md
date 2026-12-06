# 🚀 Jarvis TTS Integration Guide (Apne App Me Kaise Add Karein)

Is TTS ko aap apne kisi bhi app me 2 aasan tarikon se add kar sakte hain:

---

## 📌 Method 1: Python App / Script Me (Direct Import)

Agar aapka Jarvis app Python me bana hai, toh sirf 2 lines ka code add karna hai:

```python
import sys
sys.path.append("/storage/emulated/0/AntiGen/JarvisTTS")

from jarvis_tts import JarvisTTS

tts = JarvisTTS()

# 1. Direct bolna:
tts.speak("हेलो बाबू, मैंने आपका काम पूरा कर दिया है!")

# 2. Audio file generate karke path lena:
audio_file = tts.generate_audio("नमस्ते सर, आपका स्वागत है।")
print("Audio saved to:", audio_file)
```

---

## 📌 Method 2: Android App / Flutter / React Native / Web Me (Local API Server)

Agar aapka app Android (Kotlin, Java, Flutter, React Native) ya kisi aur language me hai, toh humne aapke liye ek **Local API Server** [api_server.py](file:///storage/emulated/0/AntiGen/JarvisTTS/api_server.py) bana diya hai.

### 1. Server Start Karein:
```bash
python3 /storage/emulated/0/AntiGen/JarvisTTS/api_server.py
```

### 2. Apne App Se Call Karein:
Aapka app bas is URL par HTTP GET request bhejega aur audio direct play ho jayegi:
```text
http://localhost:8080/audio?text=Hello+Babu
```

- **Flutter / Dart:**
  ```dart
  final url = "http://localhost:8080/audio?text=" + Uri.encodeComponent("हेलो बाबू");
  await audioPlayer.play(UrlSource(url));
  ```
- **JavaScript / React / Web:**
  ```javascript
  const audio = new Audio("http://localhost:8080/audio?text=" + encodeURIComponent("हेलो बाबू"));
  audio.play();
  ```
- **Android (Kotlin/Java):**
  MediaPlayer me URL pass karke direct play kar sakte hain:
  `mediaPlayer.setDataSource("http://localhost:8080/audio?text=Hello");`
