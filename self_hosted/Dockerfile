FROM python:3.11-slim

# System dependencies for Kokoro (espeak-ng), soundfile, and MP3 encoding (ffmpeg)
RUN apt-get update && apt-get install -y --no-install-recommends \
    espeak-ng \
    libsndfile1 \
    ffmpeg \
    && rm -rf /var/lib/apt/lists/*

# Non-root user (required/recommended on Hugging Face Spaces, UID 1000)
RUN useradd -m -u 1000 user
WORKDIR /app

# Install CPU-only PyTorch first to keep image lightweight and fast
RUN pip install --no-cache-dir torch --index-url https://download.pytorch.org/whl/cpu

COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY . /app
RUN mkdir -p /app/models/hf_cache && chown -R user:user /app

USER user
ENV HOME=/home/user \
    PATH=/home/user/.local/bin:$PATH \
    MODELS_DIR=/app/models \
    HF_HOME=/app/models/hf_cache \
    PYTHONUNBUFFERED=1

EXPOSE 7860

CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "7860"]
