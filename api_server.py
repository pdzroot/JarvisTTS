#!/usr/bin/env python3
"""
Jarvis TTS Local HTTP API Server
Kisi bhi app (Android, Flutter, Python, Web, React Native) se TTS ko call karne ke liye lightweight REST API.
"""

import sys
import os
import json
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from jarvis_tts import JarvisTTS

tts = JarvisTTS()
HOST = "0.0.0.0"
PORT = 8080

class TTSHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)

        if parsed.path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            info = {
                "status": "online",
                "service": "Jarvis TTS API",
                "endpoints": {
                    "/speak": "GET /speak?text=Hello&voice=hindi (plays audio or returns audio)",
                    "/audio": "GET /audio?text=Hello (returns .mp3 audio file)"
                }
            }
            self.wfile.write(json.dumps(info, ensure_ascii=False).encode("utf-8"))
            return

        if parsed.path in ["/speak", "/audio"]:
            text = params.get("text", [""])[0]
            voice = params.get("voice", ["hindi"])[0]

            if not text:
                self.send_response(400)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(b'{"error": "Missing ?text= parameter"}')
                return

            try:
                # Audio generate karein
                audio_path = tts.generate_audio(text, voice=voice)
                
                # Agar /audio endpoint ho toh direct .mp3 file return karein
                self.send_response(200)
                self.send_header("Content-Type", "audio/mpeg")
                self.send_header("Content-Disposition", 'inline; filename="speech.mp3"')
                with open(audio_path, "rb") as f:
                    audio_data = f.read()
                self.send_header("Content-Length", str(len(audio_data)))
                self.end_headers()
                self.wfile.write(audio_data)

            except Exception as e:
                self.send_response(500)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(f'{{"error": "{str(e)}"}}\''.encode("utf-8"))
            return

        self.send_response(404)
        self.end_headers()

def run_server():
    server = HTTPServer((HOST, PORT), TTSHandler)
    print("=" * 60)
    print(f"🚀 JARVIS TTS API SERVER RUNNING ON: http://localhost:{PORT}")
    print("Endpoints:")
    print(f"  - Test in Browser: http://localhost:{PORT}/speak?text=Namaste+Sir")
    print(f"  - Direct Audio:    http://localhost:{PORT}/audio?text=Hello+Babu")
    print("=" * 60)
    server.serve_forever()

if __name__ == "__main__":
    run_server()
