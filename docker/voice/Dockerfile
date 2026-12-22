# Snora's voice: OmniVoice (Apache-2.0) on the GPU, answering /generate (text in, WAV out).
# Versions pinned to the ones tested on Windows (newer transformers wants extra downloads at start).
FROM pytorch/pytorch:2.8.0-cuda12.8-cudnn9-runtime
RUN pip install --no-cache-dir omnivoice==0.2.1 transformers==5.20.2 accelerate==1.15.0 && pip uninstall -y kernels || true
WORKDIR /app
CMD ["python", "/app/voice_server.py"]
