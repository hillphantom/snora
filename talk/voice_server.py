"""Snora's voice: OmniVoice on the local GPU, answering a simple /generate request (text in, WAV out)
(multipart form: text, ref_audio, ref_text, num_step, seed, speed), so Snora only needs SNORA_VOICE=http://127.0.0.1:47910.
Only listens on 127.0.0.1 unless SNORA_VOICE_HOST says otherwise (Docker)."""
import hashlib, io, os, sys, tempfile, time, wave
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gpulock import gpu_turn
import gpu                                     # NVIDIA or Intel card (and the Intel softmax fix, needed before OmniVoice runs)
from omnivoice import OmniVoice

PORT = int(os.environ.get("SNORA_VOICE_PORT", "47910"))
HOST = os.environ.get("SNORA_VOICE_HOST", "127.0.0.1")   # 0.0.0.0 inside Docker (the port is still only open on 127.0.0.1)
DEVICE = os.environ.get("SNORA_VOICE_DEVICE") or str(gpu.DEVICE)


def log(*a):
    print(time.strftime("%H:%M:%S"), "[voice]", *a, flush=True)


t = time.time()
model = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map=DEVICE, dtype=torch.float16)
log(f"OmniVoice loaded on {DEVICE} in {time.time() - t:.0f}s")
prompts, lock = {}, threading.Lock()          # one voice prompt per reference clip, made once


def wav_bytes(audio, sr=24000):
    pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(pcm.tobytes())
    return b.getvalue()


def speak(f):
    ref, ref_text = f.get("ref_audio"), (f.get("ref_text") or b"").decode("utf-8").strip()
    kw = {}
    if ref:
        k = hashlib.sha1(ref + ref_text.encode()).hexdigest()
        if k not in prompts:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf: tf.write(ref)
            with gpu_turn(first=True): prompts[k] = model.create_voice_clone_prompt(ref_audio=tf.name, ref_text=ref_text or None)
            os.unlink(tf.name)
        kw["voice_clone_prompt"] = prompts[k]
    if f.get("num_step"): kw["num_step"] = int(f["num_step"])
    if f.get("speed"): kw["speed"] = float(f["speed"])
    if f.get("seed"): torch.manual_seed(int(f["seed"]))
    if f.get("postprocess_output") == b"false": kw["postprocess_output"] = False
    with gpu_turn(first=True):                   # one card: the face waits while she says this line
        out = wav_bytes(model.generate(text=f["text"].decode("utf-8"), **kw)[0])
        gpu.empty_cache()                        # hand the working memory back: brain and face share this card
    return out


class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass

    def do_POST(self):
        if self.path.rstrip("/") != "/generate": self.send_error(404); return
        body = self.rfile.read(int(self.headers["Content-Length"]))
        msg = BytesParser(policy=HTTP).parsebytes(b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body)
        f = {p.get_param("name", header="content-disposition"): p.get_payload(decode=True) for p in msg.iter_parts()}
        t = time.time()
        try:
            with lock: data = speak(f)               # one line at a time on the GPU
        except Exception as e:
            log("failed:", repr(e)[:200]); self.send_error(500, repr(e)[:200]); return
        log(f"{len(data) / 48000:.1f}s of speech in {time.time() - t:.2f}s: {f['text'].decode('utf-8')[:60]}")
        self.send_response(200); self.send_header("Content-Type", "audio/wav"); self.send_header("Content-Length", str(len(data)))
        self.end_headers(); self.wfile.write(data)


if __name__ == "__main__":
    srv = ThreadingHTTPServer((HOST, PORT), H)
    log(f"ready on http://127.0.0.1:{PORT}")
    srv.serve_forever()
