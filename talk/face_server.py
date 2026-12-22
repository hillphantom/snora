"""Snora's face: her web window (SNORA_WEB=1, used in Docker), or a desktop window called "Snora".
She idles (calm sway + blinks) and lip-syncs each sentence the talk loop sends her, with the sound.
MuseTalk stays loaded the whole time. In Docker this starts with `docker compose up`.

Talk loop -> this program: local TCP 127.0.0.1:47800, one WAV path per line. It answers "done <path>" per
sentence after playing it. Sentences are rendered while the previous one plays.
"STOP" from the talk loop cuts her off mid-sentence (the person interrupted her): she answers "stopped" and drops
every sentence sent before it. Her window: MIC, VOL, STOP (S key) and INTERRUPT on/off (I key).
Outside Docker: run it with MuseTalk's Python, from MuseTalk's own folder."""
import glob, os, pickle, queue, socket, subprocess, sys, threading, time
try: import winsound                                # Windows window: plays her sound itself
except ImportError: winsound = None                 # Docker/Linux: the web page plays it
import cv2, numpy as np, torch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gpu                                          # NVIDIA or Intel card (and the Intel softmax fix)

sys.path.insert(0, os.getcwd())
from transformers import WhisperModel
from musetalk.utils.audio_processor import AudioProcessor
from musetalk.utils.blending import get_image_blending
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gpulock import gpu_turn
read_imgs = lambda paths: [cv2.imread(p) for p in paths]   # (MuseTalk's own loads two unused face models onto the GPU)
from musetalk.utils.utils import load_all_model

AVATAR = os.environ.get("SNORA_AVATAR", "snora_talk_v4")      # dev only: an avatar MuseTalk prepared in its results folder
FACE = os.environ.get("SNORA_FACE") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "face", "snora")
# her face pack (ships with Snora, ~30 MB): talk.mp4 (the loop under her speech, lip-synced), idle.mp4 (calm loop while
# she listens), masks.npz / coords.pkl / mask_coords.pkl / latents.pt (MuseTalk's prep of talk.mp4). The talk loop plays
# forwards then backwards, so the pack holds only the forward half.
IDLE_LOOP = os.environ.get("SNORA_IDLE_LOOP", "")   # dev only: a folder of PNGs instead of idle.mp4
FPS, BATCH, PORT, SHOW_H = 25, int(os.environ.get("SNORA_BATCH", "8")), 47800, int(os.environ.get("SNORA_FACE_H", "720"))
FIRST = min(BATCH, int(os.environ.get("SNORA_FIRST_BATCH", "4")))   # a smaller first batch: her lips start sooner
RATE = {}                                           # frames drawn per second, per face quality step, measured as she talks
RATE_GUESS = float(os.environ.get("SNORA_RENDER_FPS", "16"))   # before the first measurement (the RTX 3060's speed)
STEP = int(os.environ.get("SNORA_FACE_STEP") or ("2" if os.environ.get("SNORA_FACE_HALF") == "1" else "1"))
# one card: draw only every STEP-th mouth image (STEP=3: 8 a second) and blend smoothly between them; STEP times less GPU work
import settings
CARD_GB = gpu.card_gb()


def face_step():
    """Face quality from Settings (read before every sentence, so a change counts from her next answer);
    not set there: SNORA_FACE_STEP if given, else picked from the card."""
    q = settings.load()["face"]
    if q: return settings.FACE_STEP[q]
    if os.environ.get("SNORA_FACE_STEP"): return STEP
    return settings.FACE_STEP[settings.face_for_card(CARD_GB)]
A = f"./results/v15/avatars/{AVATAR}"
dev = gpu.DEVICE


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


REMOTE = os.environ.get("SNORA_FACE_REMOTE", "")   # "host:port" = another machine does the AI part (dev setups only)
if REMOTE: log("face AI runs on", REMOTE)
else: log("loading MuseTalk ...")
# MuseTalk's models (~3.7 GB, free): downloaded once on first start into ./models (a Docker volume)
MODELS = [("TMElyralab/MuseTalk", "musetalkV15/musetalk.json", ""), ("TMElyralab/MuseTalk", "musetalkV15/unet.pth", ""),
          ("stabilityai/sd-vae-ft-mse", "config.json", "sd-vae"), ("stabilityai/sd-vae-ft-mse", "diffusion_pytorch_model.bin", "sd-vae"),
          ("openai/whisper-tiny", "config.json", "whisper"), ("openai/whisper-tiny", "preprocessor_config.json", "whisper"),
          ("openai/whisper-tiny", "pytorch_model.bin", "whisper")]
if not REMOTE and any(not os.path.exists(os.path.join("models", sub, f)) for _, f, sub in MODELS):
    from huggingface_hub import hf_hub_download
    log("first start: downloading her face models (about 3.7 GB, only this once) ...")
    for repo, f, sub in MODELS:
        if os.path.exists(os.path.join("models", sub, f)): continue
        log("  ", repo, f)
        hf_hub_download(repo, f, local_dir=os.path.join("models", sub))
    log("face models: done")
if not REMOTE:
  vae, unet, pe = load_all_model(unet_model_path="models/musetalkV15/unet.pth", vae_type="sd-vae",
                               unet_config="models/musetalkV15/musetalk.json", device=dev)
  pe, vae.vae, unet.model = pe.half().to(dev), vae.vae.half().to(dev), unet.model.half().to(dev)
  ts = torch.tensor([0], device=dev)
  ap = AudioProcessor(feature_extractor_path="./models/whisper")
  whisper = WhisperModel.from_pretrained("./models/whisper").to(device=dev, dtype=unet.model.dtype).eval()
  whisper.requires_grad_(False)

srt = lambda p: sorted(glob.glob(p), key=lambda x: int(os.path.splitext(os.path.basename(x))[0]))


def video(path):
    cap, out = cv2.VideoCapture(path), []
    while True:
        ok, f = cap.read()
        if not ok: return out
        out.append(f)


def there_and_back(xs): xs = list(xs); return xs + xs[::-1]
if os.path.isfile(os.path.join(FACE, "talk.mp4")):
    log("loading face", FACE)
    frames = there_and_back(video(os.path.join(FACE, "talk.mp4")))
    pack = np.load(os.path.join(FACE, "masks.npz"))
    masks = there_and_back(cv2.cvtColor(pack[k], cv2.COLOR_GRAY2BGR) for k in sorted(pack.files))
    coords = there_and_back(pickle.load(open(os.path.join(FACE, "coords.pkl"), "rb")))
    mcoords = there_and_back(pickle.load(open(os.path.join(FACE, "mask_coords.pkl"), "rb")))
    if not REMOTE: latents = there_and_back(torch.load(os.path.join(FACE, "latents.pt"), map_location="cpu"))
else:                                               # dev: an avatar prepared by MuseTalk itself
    log("loading face", AVATAR)
    frames = read_imgs(srt(f"{A}/full_imgs/*.png"))
    masks = read_imgs(srt(f"{A}/mask/*.png"))
    coords = pickle.load(open(f"{A}/coords.pkl", "rb"))
    mcoords = pickle.load(open(f"{A}/mask_coords.pkl", "rb"))
    if not REMOTE: latents = torch.load(f"{A}/latents.pt", map_location="cpu")
N = len(frames)
h0, w0 = frames[0].shape[:2]
SIZE = (int(w0 * SHOW_H / h0) // 2 * 2, SHOW_H)
idle = [cv2.resize(f, SIZE, interpolation=cv2.INTER_AREA) for f in frames]
log(f"{N} frames, shown at {SIZE[0]}x{SIZE[1]}")
calm_src = (read_imgs(srt(os.path.join(IDLE_LOOP, "*.png"))) if IDLE_LOOP and os.path.isdir(IDLE_LOOP)
            else video(os.path.join(FACE, "idle.mp4")) if os.path.isfile(os.path.join(FACE, "idle.mp4")) else [])
if calm_src:                                        # separate calm loop while she listens (shown only, never lip-synced)
    calm = [cv2.resize(f, SIZE, interpolation=cv2.INTER_AREA) for f in calm_src]
    log(f"listening loop: {len(calm)} frames")
else:
    calm = idle
FADE, LINGER = 8, 1.2                              # cross-fade frames; seconds she stays in her talking loop after a sentence
st = {"ic": 0, "talking": False, "linger": 0.0, "fade": 0, "from": None}

clock = {"cursor": 0, "free_from": 0}            # where the head is now / first frame not yet promised to a sentence
lock = threading.Lock()
jobs, ready = queue.Queue(), queue.Queue()
ui = {"muted": False, "vol": 0.8, "conn": None, "drag": False,  # controls bar at the bottom of her window
      "interrupt": os.environ.get("SNORA_INTERRUPT", "1") == "1",   # she stops when the person talks over her
      "gen": 0, "stop": False}                    # gen: bumped by each STOP; older sentences are dropped
BAR = 46
MUTE_BOX = (12, 8, 132, BAR - 8)                  # x1, y1, x2, y2 inside the bar
SL_X1, SL_X2 = 200, 380                            # volume slider
STOP_BOX = (458, 8, 548, BAR - 8)
INT_BOX = (562, 8, 800, BAR - 8)


def set_muted(m):
    ui["muted"] = m
    if WEB: WEB.set_state(muted=m)
    if ui["conn"]: send(ui["conn"], "mute 1" if m else "mute 0")


def set_interrupt(on):
    ui["interrupt"] = on; log("interrupt", "on" if on else "off")
    if WEB: WEB.set_state(interrupt=on)
    if ui["conn"]: send(ui["conn"], "interrupt 1" if on else "interrupt 0")


def stop_button():
    """STOP: the talk loop also has to drop the rest of her answer, so ask it; it sends STOP back."""
    log("STOP pressed")
    if ui["conn"]: send(ui["conn"], "stop")
    else: request_stop()


def request_stop():
    ui["gen"] += 1; ui["stop"] = True


def draw_ui(img, k=1.0):
    """Controls bar, drawn at the window's real size (k = how much bigger than 720p) so it stays sharp."""
    S = lambda v: int(round(v * k))
    img = img.copy(); h, w = img.shape[:2]; y0 = h - S(BAR)
    img[y0:] = (img[y0:] * 0.35).astype(np.uint8)                       # darker strip
    x1, y1, x2, y2 = MUTE_BOX
    col = (40, 40, 200) if ui["muted"] else (60, 150, 60)
    cv2.rectangle(img, (S(x1), y0 + S(y1)), (S(x2), y0 + S(y2)), col, -1, cv2.LINE_AA)
    cv2.putText(img, "MUTED" if ui["muted"] else "MIC ON", (S(x1 + 14), y0 + S(y2 - 9)), cv2.FONT_HERSHEY_SIMPLEX, 0.62 * k, (255, 255, 255), max(1, S(2)), cv2.LINE_AA)
    cv2.putText(img, "VOL", (S(SL_X1 - 48), y0 + S(BAR // 2 + 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.55 * k, (230, 230, 230), max(1, S(1)), cv2.LINE_AA)
    yc, xk = y0 + S(BAR // 2), S(SL_X1 + ui["vol"] * (SL_X2 - SL_X1))
    cv2.line(img, (S(SL_X1), yc), (S(SL_X2), yc), (120, 120, 120), max(1, S(4)), cv2.LINE_AA)
    cv2.line(img, (S(SL_X1), yc), (xk, yc), (240, 240, 240), max(1, S(4)), cv2.LINE_AA)
    cv2.circle(img, (xk, yc), S(9), (255, 255, 255), -1, cv2.LINE_AA)
    cv2.putText(img, f"{int(ui['vol'] * 100)}%", (S(SL_X2 + 14), yc + S(6)), cv2.FONT_HERSHEY_SIMPLEX, 0.5 * k, (230, 230, 230), max(1, S(1)), cv2.LINE_AA)
    for (x1, y1, x2, y2), col, text in ((STOP_BOX, (40, 40, 170), "STOP"),
                                        (INT_BOX, (150, 100, 30) if ui["interrupt"] else (90, 90, 90),
                                         "INTERRUPT: ON" if ui["interrupt"] else "INTERRUPT: OFF")):
        cv2.rectangle(img, (S(x1), y0 + S(y1)), (S(x2), y0 + S(y2)), col, -1, cv2.LINE_AA)
        cv2.putText(img, text, (S(x1 + 14), y0 + S(y2 - 9)), cv2.FONT_HERSHEY_SIMPLEX, 0.62 * k, (255, 255, 255), max(1, S(2)), cv2.LINE_AA)
    return img


def on_mouse(ev, x, y, flags, _):
    k = ui.get("k", 1.0)                                 # window pixels -> her 720p layout (see fit())
    x, y = (x - ui.get("ox", 0)) / k, (y - ui.get("oy", 0)) / k
    y0 = SIZE[1] - BAR
    def slide():
        ui["vol"] = min(max((x - SL_X1) / (SL_X2 - SL_X1), 0.0), 1.0)
    if ev == cv2.EVENT_LBUTTONDOWN and y >= y0:
        x1, y1, x2, y2 = MUTE_BOX
        if x1 <= x <= x2: set_muted(not ui["muted"]); log("muted" if ui["muted"] else "unmuted")
        elif SL_X1 - 12 <= x <= SL_X2 + 12: ui["drag"] = True; slide()
        elif STOP_BOX[0] <= x <= STOP_BOX[2]: stop_button()
        elif INT_BOX[0] <= x <= INT_BOX[2]: set_interrupt(not ui["interrupt"])
    elif ev == cv2.EVENT_MOUSEMOVE and ui["drag"]: slide()
    elif ev == cv2.EVENT_LBUTTONUP: ui["drag"] = False


_remote = {"sock": None}


def render_remote(path, conn, t, pcm, gen):
    """Send the sentence to the remote face machine, get 256x256 mouth-area images back, blend them here."""
    import json, struct
    if _remote["sock"] is None:
        h, p = REMOTE.split(":"); sk = socket.create_connection((h, int(p)), timeout=60)
        sk.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1); _remote["sock"], _remote["f"] = sk, sk.makefile("rb")
    sk, f = _remote["sock"], _remote["f"]
    wav = open(pcm, "rb").read()
    with lock:
        start = max(clock["cursor"] + 12, clock["free_from"])
    sk.sendall((json.dumps({"start": start, "bytes": len(wav)}) + "\n").encode() + wav)
    n = json.loads(f.readline())["n"]
    log(f"got {os.path.basename(path)}: {time.time() - t:.1f}s to send it and hear back")
    with lock: clock["free_from"] = max(clock["free_from"], start + n)
    item = dict(path=path, conn=conn, pcm=pcm, n=n, start=start, out=[], t0=time.time(), finished=False, gen=gen)
    loud = path + ".vol.wav"                                                # what you hear, at the slider's volume
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", pcm, "-af", f"volume={ui['vol']:.2f}", "-c:a", "pcm_s16le", loud], check=True)
    os.replace(loud, pcm)
    ready.put(item)                                   # (frames still have to be read even if STOP drops it)
    for k in range(n):
        ln = struct.unpack("!I", f.read(4))[0]
        face = cv2.imdecode(np.frombuffer(f.read(ln), np.uint8), cv2.IMREAD_COLOR)
        i = (start + k) % N; x1, y1, x2, y2 = coords[i]
        full = get_image_blending(frames[i].copy(), cv2.resize(face, (x2 - x1, y2 - y1)), coords[i], masks[i], mcoords[i])
        item["out"].append(cv2.resize(full, SIZE, interpolation=cv2.INTER_AREA))
    item["finished"] = True
    log(f"rendered {n} frames ({n / FPS:.1f}s of speech) in {time.time() - t:.1f}s remotely")


@torch.no_grad()
def render(path, conn, gen=0):
    """WAV -> display frames, handed to the player at once and filled in as they're made."""
    t = time.time()
    pcm = path + ".play.wav"                          # plain 16-bit WAV that Windows can play
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", path, "-ac", "1", "-ar", "24000", "-c:a", "pcm_s16le", pcm], check=True)
    if WEB and conn and not REMOTE: WEB.load(pcm)    # the page fetches her sound now, well before her lips start (web volume is 1.0)
    if REMOTE: return render_remote(path, conn, t, pcm, gen)
    feats, ln = ap.get_audio_feature(pcm, weight_dtype=unet.model.dtype)    # lip sync from the full-volume copy
    loud = path + ".vol.wav"                                                # what you hear, at the slider's volume
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", pcm, "-af", f"volume={ui['vol']:.2f}", "-c:a", "pcm_s16le", loud], check=True)
    os.replace(loud, pcm)
    chunks = ap.get_whisper_chunk(feats, dev, unet.model.dtype, whisper, ln, fps=FPS,
                                  audio_padding_length_left=2, audio_padding_length_right=2)
    n = len(chunks)
    with lock:
        step = face_step()
        r = RATE.get(step, RATE_GUESS * step)           # this card's measured drawing speed
        lead = max(FIRST * step / r, (n / r - n / FPS) * 1.3) + 0.3   # start once the first batch is drawn, or later if drawing is slower than she talks
        start = max(clock["cursor"] + int(lead * FPS) + 2, clock["free_from"])
        clock["free_from"] = start + n
    item = dict(path=path, conn=conn, pcm=pcm, n=n, start=start, out=[], t0=time.time(), finished=False, gen=gen, step=step)
    ready.put(item)
    tm, todo = {"gpu": 0.0}, queue.Queue()

    prev = [None]
    def blender():                                    # CPU side runs while the GPU does the next batch
        while (job := todo.get()) is not None:
            for i, face in job:
                x1, y1, x2, y2 = coords[i]
                face = cv2.resize(face.astype(np.uint8), (x2 - x1, y2 - y1))
                full = cv2.resize(get_image_blending(frames[i].copy(), face, coords[i], masks[i], mcoords[i]), SIZE, interpolation=cv2.INTER_AREA)
                if prev[0] is None: item["out"].append(full)                  # first frame as is
                else:                                                         # in-between frames: fade from the last one
                    for j in range(1, step + 1):
                        if len(item["out"]) < n: item["out"].append(full if j == step else cv2.addWeighted(prev[0], 1 - j / step, full, j / step, 0))
                prev[0] = full
        while len(item["out"]) < n: item["out"].append(prev[0])               # the last few frames
    bt = threading.Thread(target=blender); bt.start()
    todo_frames = list(range(0, n, step))
    for b0 in [0] + list(range(FIRST, len(todo_frames), BATCH)):
        tg = time.time()
        sel = todo_frames[b0:b0 + (FIRST if b0 == 0 else BATCH)]
        if not sel: break
        idx = [(start + i) % N for i in sel]
        with gpu_turn():                          # one card: let the voice go first between batches
            lat = torch.cat([latents[i] for i in idx]).to(device=dev, dtype=unet.model.dtype)
            aud = pe(chunks[sel].to(dev))
            recon = vae.decode_latents(unet.model(lat, ts, encoder_hidden_states=aud).sample.to(dtype=vae.vae.dtype))
        tm["gpu"] += time.time() - tg
        todo.put(list(zip(idx, recon)))
    todo.put(None); bt.join()
    item["finished"] = True
    if conn: send(conn, "drawn " + path)              # (the talk loop may be holding the next voice for this)
    if n >= 24:                                       # learn this card's speed (a little careful: the slower of new and old counts more)
        got_r = n / max(time.time() - item["t0"], 1e-3); old = RATE.get(step, got_r)
        RATE[step] = min(old, got_r) * 0.6 + max(old, got_r) * 0.4
    del chunks, feats
    gpu.empty_cache()                                 # give the memory back (the brain and voice share this card)
    log(f"rendered {n} frames ({n / FPS:.1f}s of speech) in {time.time() - t:.1f}s [face {'full' if step == 1 else 'light'}, gpu {tm['gpu']:.1f}s, "
        f"peak {gpu.peak_gb():.1f} GB]"); gpu.reset_peak()


def renderer():
    while True:
        path, conn, gen = jobs.get()
        if gen != ui["gen"]: continue                 # sent before a STOP: drop it
        try:
            render(path, conn, gen)
        except Exception as e:
            log("render failed:", repr(e)[:200])
            if gen == ui["gen"]: send(conn, "drawn " + path); send(conn, "done " + path)
            if REMOTE:                                # reconnect to the remote face next time
                try: _remote["sock"].close()
                except Exception: pass
                _remote["sock"] = None


def can_start(it):
    """Start once the rest will be ready in time at the speed we're rendering now."""
    got, n = len(it["out"]), it["n"]
    if it["finished"] or got >= n: return True
    if REMOTE: return got >= min(n, 6)               # the remote face sends 6 frames first, then draws faster than she talks
    if got < FIRST: return False
    rate = got / max(time.time() - it["t0"], 1e-3)
    if it.get("step") in RATE: rate = max(rate, RATE[it["step"]] * 0.85)   # early on, the speed so far undersells this card
    return (n - got) / rate <= (n / FPS) * 0.85


def send(conn, msg):
    try: conn.sendall((msg + "\n").encode())
    except OSError: pass


def server():
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("127.0.0.1", PORT)); s.listen(1)
    while True:
        conn, _ = s.accept(); log("talk loop connected")
        ui["conn"] = conn; set_muted(ui["muted"]); set_interrupt(ui["interrupt"])   # tell it the current state
        buf = b""
        try:
            while (d := conn.recv(4096)):
                buf += d
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    line = line.decode().strip()
                    if line == "STOP": request_stop()
                    elif line == "snap":              # "take a look": the web page takes a webcam picture
                        if not (WEB and WEB.ask_snap()): send(conn, "snap ")
                    elif line: jobs.put((line, conn, ui["gen"]))
        except OSError:
            pass                                      # talk window closed: wait for the next one
        ui["conn"] = None; log("talk loop disconnected")


WEB = None
if os.environ.get("SNORA_WEB") == "1":             # her window is a web page (needed for Docker), not an OpenCV window
    from web import Web
    def web_cmd(c):
        if c.startswith("mute "): set_muted(c.endswith("1")); log("muted" if ui["muted"] else "unmuted")
        elif c == "stop": stop_button()
        elif c.startswith("interrupt "): set_interrupt(c.endswith("1"))
    WEB = Web(web_cmd, lambda path: ui["conn"] and send(ui["conn"], "snap " + path), log)
    ui["vol"] = 1.0                                 # the page has its own volume slider
    WEB.set_state(muted=ui["muted"], interrupt=ui["interrupt"])
    WEB.frame(calm[0])

# warm-up: the very first render is always slow, so do one with silence before anyone talks
_w = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "warmup.wav")
os.makedirs(os.path.dirname(_w), exist_ok=True)       # (a fresh download has no out folder)
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", "2", _w], check=True)
if not REMOTE: render(_w, None); ready.get(); gpu.empty_cache(); log("warmed up")
threading.Thread(target=renderer, daemon=True).start()
threading.Thread(target=server, daemon=True).start()
if WEB:
    log("ready: her window is a web page. Open http://127.0.0.1:47820 and click Wake Snora.")
    if os.environ.get("SNORA_WEB_OPEN", "1") == "1":
        import webbrowser; webbrowser.open("http://127.0.0.1:47820")
else:
  cv2.namedWindow("Snora", cv2.WINDOW_NORMAL | cv2.WINDOW_FREERATIO | cv2.WINDOW_GUI_NORMAL)   # drag the corners to resize
  cv2.resizeWindow("Snora", SIZE[0], SIZE[1])
  cv2.setMouseCallback("Snora", on_mouse)
  log(f"ready: window 'Snora', listening on 127.0.0.1:{PORT}. Drag her corners to resize, F = full screen, S = stop her, I = interrupt on/off, Q = quit.")
TALK = VOICE = None
if os.environ.get("SNORA_LOCAL_VOICE") == "1":     # one card: her voice (OmniVoice) on this GPU too, loaded after the face warm-up
    log("loading her voice on this card ...")
    VOICE = subprocess.Popen([os.environ.get("SNORA_VOICE_PY") or sys.executable,
                              os.path.join(os.path.dirname(os.path.abspath(__file__)), "voice_server.py")],
                             env=dict(os.environ, PYTHONUTF8="1"),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    for line in VOICE.stdout:
        if "[voice]" in line: print(line.rstrip(), flush=True)
        if "ready on" in line: break
    else: log("her voice didn't start")
    threading.Thread(target=lambda: [print(l.rstrip(), flush=True) for l in VOICE.stdout if "[voice]" in l], daemon=True).start()
if os.environ.get("SNORA_TALK") == "1":            # start the talk loop too, in this same console
    if WEB and os.environ.get("SNORA_BRAIN_API", "ollama") == "ollama":
        os.environ["SNORA_MODEL"] = WEB.first_brain()  # first start: her brain for this card, downloaded if needed
    env = dict(os.environ, PYTHONUTF8="1")
    TALK = subprocess.Popen([os.environ.get("SNORA_TALK_PY") or sys.executable,
                             os.path.join(os.path.dirname(os.path.abspath(__file__)), "snora_talk.py"), "--face", *(["--web"] if WEB else [])], env=env)
def fit(img):
    """Draw her at the window's real size: keep her proportions (black borders, no stretching) and draw
    the controls at that size so they stay sharp."""
    h, w = img.shape[:2]
    try: _, _, W, H = cv2.getWindowImageRect("Snora")
    except cv2.error: W = H = 0
    if W <= 0 or H <= 0: W, H = w, h
    k = min(W / w, H / h)
    fw, fh = max(1, int(round(w * k))), max(1, int(round(h * k)))
    face = img if (fw, fh) == (w, h) else cv2.resize(img, (fw, fh), interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    face = draw_ui(face, k)
    ox, oy = (W - fw) // 2, (H - fh) // 2
    if (fw, fh) != (W, H):
        face = cv2.copyMakeBorder(face, oy, H - fh - oy, ox, W - fw - ox, cv2.BORDER_CONSTANT, value=(0, 0, 0))
    ui["ox"], ui["oy"], ui["k"] = ox, oy, k
    return face


playing, waiting, t_next = None, None, time.time()
last = calm[0]
while True:
    now = time.time()
    if ui["stop"]:                                    # cut her off: silence, drop what's queued, back to listening
        ui["stop"] = False
        if WEB: WEB.stop_audio()
        else: winsound.PlaySound(None, 0)
        for it in [playing, waiting]:
            if it:
                try: os.unlink(it["pcm"])
                except OSError: pass
        if playing or waiting: log("stopped her mid-answer")
        playing = waiting = None
        with lock: clock["free_from"] = clock["cursor"]
        if st["talking"]: st["talking"], st["fade"], st["from"] = False, FADE, last
        if ui["conn"]: send(ui["conn"], "stopped")
    if playing is None and waiting is None and not ready.empty():
        waiting = ready.get()
        if waiting.get("gen", 0) != ui["gen"]:        # rendered for an answer that was stopped
            try: os.unlink(waiting["pcm"])
            except OSError: pass
            waiting = None
        elif WEB and os.path.basename(waiting["pcm"]) not in WEB.audio: WEB.load(waiting["pcm"])   # (if not sent already)
    if waiting and can_start(waiting):
        it = waiting; waiting = None
        with lock: clock["cursor"] = it["start"]
        if WEB: WEB.play(it["pcm"])
        else: winsound.PlaySound(it["pcm"], winsound.SND_FILENAME | winsound.SND_ASYNC)
        send(it["conn"], "start " + it["path"]); it["t_play"] = time.time(); playing = it
        log(f"playing {os.path.basename(it['path'])}: {time.time() - it['t0']:.1f}s after it was ready, {len(it['out'])}/{it['n']} frames drawn")
        if not st["talking"]:                         # listening loop -> talking loop: cross-fade
            st["talking"], st["fade"], st["from"] = True, FADE, last
    if playing:
        i = int((now - playing["t_play"]) * FPS)
        if i >= playing["n"]:
            log(f"finished {os.path.basename(playing['path'])}: mouth stood still {playing.get('held', 0) / FPS:.1f}s waiting for pictures")
            send(playing["conn"], "done " + playing["path"])
            with lock: clock["cursor"] = (playing["start"] + playing["n"]) % N
            try: os.unlink(playing["pcm"])
            except OSError: pass
            playing = None
            st["linger"] = now + LINGER
            img = idle[clock["cursor"]]
        else:
            out = playing["out"]
            if i >= len(out): playing["held"] = playing.get("held", 0) + 1     # her mouth ran out of drawn pictures (logged below)
            img = out[min(i, len(out) - 1)]          # if rendering falls behind, hold the last frame
    else:
        with lock:
            clock["cursor"] = (clock["cursor"] + 1) % N
            clock["free_from"] = max(clock["free_from"], clock["cursor"])
        if st["talking"] and now >= st["linger"] and waiting is None and ready.empty():
            st["talking"], st["fade"], st["from"] = False, FADE, last     # talking loop -> listening loop
        if st["talking"]:
            img = idle[clock["cursor"]]
        else:
            st["ic"] = (st["ic"] + 1) % len(calm); img = calm[st["ic"]]
    if st["fade"] > 0 and st["from"] is not None:
        k = st["fade"] / (FADE + 1); img = cv2.addWeighted(st["from"], k, img, 1 - k, 0); st["fade"] -= 1
    last = img
    t_next += 1 / FPS
    if WEB:
        WEB.frame(img)
        time.sleep(max(0.001, t_next - time.time()))
        if time.time() - t_next > 0.5: t_next = time.time()
        if TALK and TALK.poll() is not None: log("talk loop stopped"); break
        continue
    cv2.imshow("Snora", fit(img))
    key = cv2.waitKey(max(1, int((t_next - time.time()) * 1000))) & 0xFF
    if key in (ord("f"), ord("F")):                 # F: full screen on/off
        full = cv2.getWindowProperty("Snora", cv2.WND_PROP_FULLSCREEN) == cv2.WINDOW_FULLSCREEN
        cv2.setWindowProperty("Snora", cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_NORMAL if full else cv2.WINDOW_FULLSCREEN)
    if key in (ord("s"), ord("S")): stop_button()
    if key in (ord("i"), ord("I")): set_interrupt(not ui["interrupt"])
    if key in (ord("q"), ord("Q")):
        break
    if time.time() - t_next > 0.5: t_next = time.time()     # fell behind: don't race to catch up
    if cv2.getWindowProperty("Snora", cv2.WND_PROP_VISIBLE) < 1: break
    if TALK and TALK.poll() is not None: log("talk loop stopped"); break
if TALK and TALK.poll() is None: TALK.terminate()
if VOICE and VOICE.poll() is None: VOICE.terminate()
log("face closed")
