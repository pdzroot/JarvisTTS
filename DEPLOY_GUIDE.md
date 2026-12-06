# 🚀 Render + Cloudflare Free Hosting Guide (Zero Sleep Setup)

Is guide ko follow karke aap apna Jarvis TTS **100% Free** me **Render + Cloudflare** par live kar sakte hain. Cloudflare har 10 minute me Render ko active rakhega taaki server kabhi sleep mode me na jaye!

---

## 📁 Required Files (Sab Ready Hain)
- [app.py](file:///storage/emulated/0/AntiGen/JarvisTTS/app.py) — FastAPI TTS server (Render par chalega)
- [jarvis_tts.py](file:///storage/emulated/0/AntiGen/JarvisTTS/jarvis_tts.py) — Neural TTS engine (Hindi, Nepali, Indian languages)
- [requirements.txt](file:///storage/emulated/0/AntiGen/JarvisTTS/requirements.txt) — Python libraries list
- [render.yaml](file:///storage/emulated/0/AntiGen/JarvisTTS/render.yaml) — Render auto-deploy config
- [worker.js](file:///storage/emulated/0/AntiGen/JarvisTTS/cloudflare/worker.js) — Cloudflare Worker (Cache + Security + Keep-Alive Cron)
- [wrangler.toml](file:///storage/emulated/0/AntiGen/JarvisTTS/cloudflare/wrangler.toml) — Cloudflare CLI config

---

## Step 1: Render.com Par Backend Deploy Karein (Free)

1. Apne `JarvisTTS` folder ko **GitHub** par ek repository me upload (push) kar dein.
   *(Note: `samples/` folder aur `output.mp3` upload karne ki zaroorat nahi hai.)*
2. **https://render.com** par jaakar **Sign Up / Log In** karein (GitHub se login kar lein, koi credit card nahi mangega).
3. Dashboard me **New +** ➔ **Web Service** par click karein aur apni GitHub repo select karein.
4. Yeh settings check karein:
   - **Runtime:** `Python 3`
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn app:app --host 0.0.0.0 --port $PORT`
   - **Instance Type:** **Free** ($0/month)
5. **Environment Variables** section me (optional par recommended):
   - Key: `API_KEY` | Value: `koi-secret-password` (jaise `jarvis_secret_123`)
6. **Deploy Web Service** par click karein.
7. 2–3 minute me aapko ek Render URL mil jayega, jaise:
   `https://jarvis-tts-api.onrender.com`
8. Browser me `https://jarvis-tts-api.onrender.com/health` khol kar check karein — `{"status":"ok"}` dikhna chahiye!

> **Important Tip:** Render ke Free workspace me **sirf 1 free service** hi rakhein. Ek service ko poore mahine (744 ghante) chalane ke liye Render ke **750 free hours/month** kaafi hote hain!

---

## Step 2: Cloudflare Worker Setup Karein (Cache + Zero Sleep)

1. **https://dash.cloudflare.com** par jaakar Free account banayein / login karein.
2. Left menu me **Workers & Pages** ➔ **Create** ➔ **Create Worker** par click karein.
3. Worker ka naam rakhein (jaise `jarvis-tts`) aur **Deploy** dabain.
4. Ab **Edit Code** par click karein, purana code hata kar [worker.js](file:///storage/emulated/0/AntiGen/JarvisTTS/cloudflare/worker.js) ka poora code paste karein aur **Deploy** kar dein.
5. Ab Worker ki **Settings** ➔ **Variables and Secrets** me jaakar yeh add karein:
   - `RENDER_URL` = `https://jarvis-tts-api.onrender.com` *(Step 1 wala aapka Render URL, bina aakhiri `/` ke)*
   - `APP_API_KEY` = `my_app_secret_99` *(Optional: jo key aapka app bhejega)*
   - `BACKEND_API_KEY` = `jarvis_secret_123` *(Wahi `API_KEY` jo aapne Render me daali thi)*
6. **Render ko Sleep se Bachane ke liye Cron Trigger Lagayein:**
   - Worker ke **Settings** ➔ **Triggers** ➔ **Cron Triggers** ➔ **Add Cron Trigger** par click karein.
   - Custom cron expression daalein:
     ```text
     */10 * * * *
     ```
   - Save kar dein! Ab Cloudflare har 10 minute me Render ke `/health` ko ping karega, aur Render **kabhi sleep nahi hoga**.

---

## Step 3: Apne App Me Kaise Use Karein?

Ab aapko ek permanent fast Cloudflare URL mil gaya hai:
`https://jarvis-tts.<aapka-subdomain>.workers.dev`

### 1. Browser Me Test Karein:
```text
https://jarvis-tts.<aapka-subdomain>.workers.dev/audio?text=Hello+Babu+kaise+ho&voice=auto&key=my_app_secret_99
```

### 2. Android (Kotlin / Java MediaPlayer):
```kotlin
val text = URLEncoder.encode("हेलो बाबू, मैं तैयार हूँ!", "UTF-8")
val url = "https://jarvis-tts.<aapka-subdomain>.workers.dev/audio?text=$text&voice=auto&key=my_app_secret_99"

val mediaPlayer = MediaPlayer()
mediaPlayer.setDataSource(url)
mediaPlayer.prepareAsync()
mediaPlayer.setOnPreparedListener { it.start() }
```

### 3. Flutter (`just_audio` / `audioplayers`):
```dart
final encoded = Uri.encodeComponent("हेलो बाबू, मैं तैयार हूँ!");
final url = "https://jarvis-tts.<aapka-subdomain>.workers.dev/audio?text=$encoded&voice=auto";

await audioPlayer.play(
  UrlSource(url),
);
```
*(Header me `x-api-key` bhejna ho toh `http.get` se bytes download karke play karein, ya URL me `?key=...` pass karein.)*

### 4. Python / Bot / Desktop App:
```python
import requests

resp = requests.get(
    "https://jarvis-tts.<aapka-subdomain>.workers.dev/audio",
    params={"text": "नमस्ते सर, आज का दिन शुभ हो!", "voice": "hindi", "emotion": "happy"},
    headers={"x-api-key": "my_app_secret_99"},
    timeout=20,
)
with open("reply.mp3", "wb") as f:
    f.write(resp.content)
```

---

## 🎭 Available Parameters (`/audio` ya `/speak`)
- **`text`**: Jo bolna hai (max 2000 characters)
- **`voice`**: `auto` (default), `hindi`, `nepali`, `english`, `bengali`, `tamil`, `telugu`, `marathi`, `gujarati`, `kannada`, `malayalam`, `urdu`
- **`emotion`**: `normal`, `happy`, `sad`, `romantic`, `playful`
