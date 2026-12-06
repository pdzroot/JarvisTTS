---
title: Genius TTS
emoji: 🎙️
colorFrom: pink
colorTo: indigo
sdk: gradio
app_file: app.py
pinned: false
---

# 🎙️ Genius 100% Self-Hosted Multilingual TTS (Free Gradio Space)

Is engine me **Microsoft (`edge-tts`) ya koi external company use nahi hoti** — poora neural AI TTS aapke apne server par chalta hai:

- **Hindi, Hinglish & Indian English (Female - Inaya):** **Indus-Labs/indus-pocket-tts** (`kyutai/pocket-tts` INT8 CPU, 51 ms latency)
- **Nepali + 8 Indian Languages & Male Voices:** **Piper ONNX** (`rhasspy/piper-voices`)
- **Custom API Endpoints:** `/health`, `GET/POST /audio`, `POST /audio/stream`, `/api-info` + Gradio Web UI at `/`

---

## 🚀 Hugging Face Free Gradio Space Par Kaise Upload Karein

1. **Create Space:**
   - **Space name:** `Genius-TTS`
   - **Select the Space SDK:** **Gradio** ➔ **Blank**
   - **Space hardware:** **CPU Basic (Free tier)** ya **ZeroGPU (Free)**
   - **Visibility:** **Public**
2. **Files Upload Karein:**
   Space ke **Files** tab me `self_hosted/` folder ki **sabhi 6 files** upload kar dein:
   - `app.py`
   - `engine.py`
   - `text_utils.py`
   - `requirements.txt`
   - `packages.txt`
   - `README.md`
3. **Security Lock (`API_KEY`):**
   Space ke **Settings ➔ Variables and secrets ➔ New secret** me `API_KEY` add karein.
4. **Cloudflare Worker Connect Karein:**
   Space **Running** hone par apna `.hf.space` URL Cloudflare Worker (`geniustts`) ke `RENDER_URL` variable me daal dein!
