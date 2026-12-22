# Snora's face (MuseTalk lip sync) + her ears (faster-whisper on the CPU) + the talk loop + her web window.
# Same base as the voice image, so the big PyTorch layers are shared. Versions pinned to the ones tested on Windows.
FROM pytorch/pytorch:2.8.0-cuda12.8-cudnn9-runtime
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir diffusers==0.30.2 transformers==4.39.2 accelerate==0.28.0 huggingface-hub==0.30.2 \
    einops==0.8.1 librosa==0.11.0 soundfile==0.12.1 omegaconf opencv-python-headless==4.9.0.80 "numpy<2" \
    faster-whisper==1.2.1
# MuseTalk's code (MIT), pinned to the version Snora was tested with. Its models download on first start (face_server.py).
ADD https://github.com/TMElyralab/MuseTalk/archive/69963839c0cdb66f63a6530c98a329dc3015138b.tar.gz /tmp/musetalk.tar.gz
RUN mkdir /musetalk && tar -xzf /tmp/musetalk.tar.gz -C /musetalk --strip-components=1 && rm /tmp/musetalk.tar.gz
WORKDIR /musetalk
CMD ["python", "/app/face_server.py"]
