---
title: Jarvis Self-Hosted TTS
emoji: 🎙️
colorFrom: pink
colorTo: indigo
sdk: docker
app_port: 7860
pinned: false
---

# 🎙️ Jarvis 100% Self-Hosted Multilingual TTS (Zero Third-Party API)

Is engine me **Microsoft (`edge-tts`) ya koi external company use nahi hoti** — poora neural AI TTS aapke apne server par chalta hai:

- **Hindi & English:** **Kokoro-82M** (`hexgrad/Kokoro-82M`) — expressive human girl (`hf_alpha`, `af_heart`) & male (`hm_omega`, `am_adam`) voices.
- **Nepali + 8 Indian Languages:** **Piper ONNX** (`rhasspy/piper-voices`) — Nepali, Bengali, Tamil, Telugu, Marathi, Gujarati, Kannada, Malayalam, Urdu.
- **Same API Contract:** `/health`, `GET /audio`, `POST /audio`, `POST /audio/stream` (`audio/mpeg` MP3 output).

---

## 🚀 Hugging Face Spaces Par Free Deploy Kaise Karein (16 GB RAM Free)

1. **https://huggingface.co/new-space** par jayein (free account).
2. Space details bhar dein:
   - **Space name:** `jarvis-self-hosted-tts`
   - **SDK:** **Docker** (Blank)
   - **Space Hardware:** **CPU basic · 2 vCPU · 16 GB RAM (FREE)**
   - **Visibility:** Public ya Private (dono free hain; Public Space Cloudflare URL ke liye easiest hai)
3. Space ke **Files** tab me is `self_hosted/` folder ki **sabhi 6 files** upload kar dein:
   - `Dockerfile`
   - `requirements.txt`
   - `app.py`
   - `engine.py`
   - `text_utils.py`
   - `README.md`
4. *(Recommended Security)* Space ke **Settings ➔ Variables and secrets** me jakar **New secret** add karein:
   - `API_KEY` = `apna-secret-password`
5. Build 3–5 minute me complete hokar **Running** dikhayega!
   Aapko direct Space URL milega:
   `https://<aapka-hf-username>-jarvis-self-hosted-tts.hf.space`

---

## ⚡ Apne Cloudflare Worker (`geniustts.hexpiyush.workers.dev`) Se Connect Karein

Aapke mobile app me **koi code change nahi karna padega**:
1. Cloudflare Dashboard ➔ **`geniustts`** Worker ➔ **Settings ➔ Variables and Secrets**:
   - `RENDER_URL` ko edit karke apna naya Hugging Face Space URL daal dein:
     `https://<aapka-hf-username>-jarvis-self-hosted-tts.hf.space`
   - Agar Hugging Face me `API_KEY` lagaya hai, toh Cloudflare me `BACKEND_API_KEY` bhi wahi set karein.
2. **Save & Deploy** kar dein!

Ab aapka app `https://geniustts.hexpiyush.workers.dev/audio` par call karega, aur peeche **100% aapka apna Kokoro-82M + Piper model** awaz generate karega — zero Microsoft dependency!
