"""Snora's window as a web page (SNORA_WEB=1): no extra libraries, only Python's own web server.
  GET  /            the page (web/index.html)
  GET  /video       her face, as a stream of JPEG pictures (MJPEG)
  GET  /events      messages to the page (Server-Sent Events): load / play / stop a sentence, button states, "snap"
  GET  /audio/<id>  a sentence's sound, fetched ahead so it starts the instant her lips do
  POST /cmd         buttons: "mute 1", "stop", "interrupt 0" ...
  POST /mic         the browser's microphone, 16 kHz mono float32, passed straight to the talk loop (TCP port 47801)
  POST /snap        a webcam picture, only when the talk loop asked for one ("take a look")
  GET  /settings    the settings page; GET/POST /api/settings, POST /api/memory, GET /api/export, POST /api/brain/(pull|remove)
Everything only on this computer (127.0.0.1) unless SNORA_WEB_HOST says otherwise (Docker)."""
import json, os, queue, re, socket, subprocess, sys, threading, time, urllib.request
import memory, settings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.environ.get("SNORA_WEB_HOST", "127.0.0.1")
PORT = int(os.environ.get("SNORA_WEB_PORT", "47820"))
MIC_PORT = 47801
TESTED = {"snora-small", "snora-7b-small", "snora-7b-small-uncensored", "snora-medium", "snora-medium-uncensored", "snora-7b", "snora-7b-uncensored", "snora-12b", "snora-12b-uncensored",   # brains tried with Snora live (2026-12); the rest show "untested"
          "qwen3.5:4b", "qwen3.5:9b", "huihui_ai/qwen3.5-abliterated:9b"}  # (the same brains without her settings)
# Snora's own brains: listed in Settings even before they're downloaded. "Download" fetches the brain from ollama.com
# or huggingface.co and sets it up with her settings (= the matching .Modelfile). est4k / per_token: graphics memory in GB, from this PC.
CATALOG = [
    {"name": "snora-small", "from": "qwen3.5:4b", "label": "Qwen 3.5 4B · for 12 GB cards, a smaller download", "params": 4.2, "gb": 3.1,
     "est4k": 3.5, "per_token": 4.07e-5, "ctx": 4096, "uncensored": False},
    {"name": "snora-7b-small", "from": "hf.co/unsloth/gemma-4-E4B-it-GGUF:Q3_K_M", "label": "Gemma 4 E4B, packed smaller (7B size) · her brain for 12 GB cards", "params": 7.5, "gb": 4.7,
     "est4k": 3.8, "per_token": 4.6e-5, "ctx": 4096, "uncensored": False, "penalty": 0},
    {"name": "snora-7b-small-uncensored", "from": "hf.co/HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive:Q3_K_M", "label": "Gemma 4 E4B uncensored, packed smaller (7B size) · for 12 GB cards", "params": 7.5, "gb": 5.4,
     "est4k": 3.9, "per_token": 4.6e-5, "ctx": 4096, "uncensored": True, "penalty": 0},
    {"name": "snora-7b", "from": "hf.co/unsloth/gemma-4-E4B-it-GGUF:Q4_K_M", "label": "Gemma 4 E4B (7B size) · for 16 GB cards and up", "params": 7.5, "gb": 5.6,
     "est4k": 6.0, "per_token": 2.0e-5, "ctx": 8192, "uncensored": False, "penalty": 0},
    {"name": "snora-7b-uncensored", "from": "hf.co/HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive:Q4_K_M", "label": "Gemma 4 E4B uncensored (7B size) · for 16 GB cards and up", "params": 7.5, "gb": 5.9,
     "est4k": 6.3, "per_token": 2.0e-5, "ctx": 8192, "uncensored": True, "penalty": 0},
    {"name": "snora-medium", "from": "qwen3.5:9b", "label": "Qwen 3.5 9B · tight on 16 GB, fine on 24 GB", "params": 9.0, "gb": 6.1,
     "est4k": 6.8, "per_token": 4.07e-5, "ctx": 8192, "uncensored": False},
    {"name": "snora-medium-uncensored", "from": "huihui_ai/qwen3.5-abliterated:9b", "label": "Qwen 3.5 9B uncensored · tight on 16 GB, fine on 24 GB", "params": 9.7, "gb": 6.1,
     "est4k": 6.9, "per_token": 1.55e-4, "ctx": 8192, "uncensored": True},
    {"name": "snora-12b", "from": "gemma4:12b", "label": "Gemma 4 12B · for 24 GB cards and up", "params": 11.9, "gb": 7.5,
     "est4k": 8.7, "per_token": 2.0e-5, "ctx": 8192, "uncensored": False, "penalty": 0},
    {"name": "snora-12b-uncensored", "from": "hf.co/HauhauCS/Gemma4-12B-QAT-Uncensored-HauhauCS-Balanced:Q4_K_M", "label": "Gemma 4 12B uncensored · for 24 GB cards and up", "params": 11.9, "gb": 7.0,
     "est4k": 8.6, "per_token": 2.0e-5, "ctx": 8192, "uncensored": True, "penalty": 0},
]


def brain_for_card(gb, have=()):
    """Her normal brain for a card. 12 GB: the 7B packed smaller, 16 GB: the 7B (the 9B is a tight fit there), 24 GB and
    up: the 12B. Unless the 4B (12 GB) or the 9B is already here from an earlier version: an update never swaps her brain or downloads another one by itself."""
    if gb < 15.5: return "snora-small" if "snora-small" in have and "snora-7b-small" not in have else "snora-7b-small"
    pick = "snora-12b" if gb >= 23.5 else "snora-7b"
    return "snora-medium" if "snora-medium" in have and pick not in have else pick


class Web:
    def __init__(self, on_cmd, on_snap, log=print):
        self.on_cmd, self.on_snap, self.log = on_cmd, on_snap, log
        self.jpeg, self.seq, self.cv = b"", 0, threading.Condition()
        self.clients, self.audio, self.state = [], {}, {}
        self.want_snap = False
        try:                                           # the mic picked for the old window: the page picks the same one first
            with open(os.path.join(HERE, "mic.json"), encoding="utf-8") as f: self.state["mic_hint"] = json.load(f)["mic"]
        except (OSError, ValueError, KeyError): pass
        self.mic, self.mic_lock = None, threading.Lock()
        threading.Thread(target=self._serve, daemon=True).start()
        threading.Thread(target=self._mic_server, daemon=True).start()

    # --- called by the face program ---------------------------------------------------------------
    def frame(self, img):
        import cv2
        ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 85])
        if ok:
            with self.cv: self.jpeg, self.seq = buf.tobytes(), self.seq + 1; self.cv.notify_all()

    def send(self, **msg):
        data = ("data: " + json.dumps(msg) + "\n\n").encode()
        for q in list(self.clients): q.put(data)

    def load(self, path):
        """A sentence is drawn: let the page fetch and decode its sound now."""
        aid = os.path.basename(path)
        try:
            with open(path, "rb") as f: self.audio[aid] = f.read()
        except OSError: return
        while len(self.audio) > 30: self.audio.pop(next(iter(self.audio)))
        self.send(t="load", id=aid)

    def play(self, path): self.send(t="play", id=os.path.basename(path))
    def stop_audio(self): self.send(t="stop")
    def set_state(self, **kw): self.state.update(kw); self.send(t="state", **self.state)
    def ask_snap(self):
        """Returns False when no page is open (then there's no camera to ask)."""
        if not self.clients: return False
        self.want_snap = True                                          # one picture, from the page opened last (two open pages each took one,
        self.clients[-1].put(b'data: {"t": "snap"}\n\n'); return True   # and the second was never deleted)

    # --- settings ---------------------------------------------------------------------------------
    def card(self):
        """This PC's graphics card: name and memory in GB (once)."""
        if getattr(self, "_card", None): return self._card
        c = {"name": "no graphics card found", "gb": 0.0}
        try:
            g = sys.modules.get("gpu")                     # the face program has already picked the card
            if g and g.card(): c = {"name": g.card()["name"], "gb": g.card()["gb"]}
            else:
                out = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                                     capture_output=True, text=True, timeout=10).stdout.splitlines()[0].split(",")
                c = {"name": out[0].strip(), "gb": round(float(out[1]) / 1024, 1)}
        except Exception: pass
        self._card = c; return c

    def _ollama(self, path, body=None, method=None, timeout=20):
        base = os.environ.get("SNORA_BRAIN", "http://127.0.0.1:11434/v1").rsplit("/v1", 1)[0]
        r = urllib.request.Request(base + path, json.dumps(body).encode() if body is not None else None,
                                   {"Content-Type": "application/json"}, method=method)
        return urllib.request.urlopen(r, timeout=timeout)

    def _show(self, name, digest):
        """A brain's details (cached): can it see pictures, its size, and its window's cost per token."""
        self._shows = getattr(self, "_shows", {})
        if (name, digest) not in self._shows:
            d = json.load(self._ollama("/api/show", {"model": name}))
            mi, arch = d.get("model_info", {}), d.get("model_info", {}).get("general.architecture", "")
            g = lambda k, dflt=0: mi.get(f"{arch}.{k}", dflt)
            layers = g("block_count", 32)
            if isinstance(g("attention.recurrent_layers", None), list):       # Qwen 3.5: only every 4th layer keeps a window
                layers = sum(1 for x in g("attention.recurrent_layers") if not x)
            kv = g("attention.head_count_kv", 8); slides = g("attention.sliding_window_pattern", None)
            if isinstance(slides, list):                                       # Gemma 4: most layers keep only a short window, the last ones share
                full = [i for i, x in enumerate(slides) if not x and i < layers - g("attention.shared_kv_layers")]
                layers, kv = len(full), max((kv[i] for i in full), default=1) if isinstance(kv, list) else kv
            kv = max(kv) if isinstance(kv, list) else kv
            hd = g("attention.key_length", 0) + g("attention.value_length", 0) or 2 * g("embedding_length", 4096) // max(1, g("attention.head_count", 32))
            self._shows[(name, digest)] = {"vision": "vision" in (d.get("capabilities") or []),
                                           "per_token": layers * kv * hd * 2 * 1.3,      # fp16 window + ~30% working space
                                           "params": mi.get("general.parameter_count", 0)}
        return self._shows[(name, digest)]

    def info(self):
        """Everything the settings page shows."""
        st, card = settings.load(), self.card()
        one_card = os.environ.get("SNORA_GPU_LOCK") == "1"
        budget = card["gb"] - (7.6 if one_card else 1.6)   # left for her brain: face (with its peaks) + voice + desktop + browser
        brains, loaded, err = [], {}, ""
        try:
            for m in json.load(self._ollama("/api/ps")).get("models", []): loaded[m["name"]] = m
            current = st["brain"] or os.environ.get("SNORA_MODEL", "")
            for m in json.load(self._ollama("/api/tags")).get("models", []):
                try: sh = self._show(m["name"], m.get("digest"))
                except Exception: continue
                if not sh["params"]: continue                                  # (not a chat brain, e.g. embeddings)
                now = loaded.get(m["name"])
                if now and now.get("size", 0) < 0.4 * m["size"]: now = None    # Ollama says 1.3 GB for a 7.5 GB Gemma 12B (really about 9)
                base = now["size_vram"] / 2**30 if now else m["size"] / 2**30 * 1.12
                at = now.get("context_length", 4096) if now else 4096
                est = {c: round(base + (c - at) * sh["per_token"] / 2**30, 1) for c in settings.CTX_STOPS}
                mine = next((c for c in CATALOG if c["name"] == m["name"].split(":")[0]), None)
                if mine and (not now or now["size_vram"] < 0.7 * m["size"]):   # hers: measured, where Ollama has no number or one that's far too low
                    est = {c: round(mine["est4k"] + (c - 4096) * mine["per_token"], 1) for c in settings.CTX_STOPS}
                unc, big = settings.uncensored(m["name"]), sh["params"] >= 8e9
                why = "Too big for this card" if est[4096] > budget else ""
                brains.append({"name": m["name"], "installed": True, "label": next((c["label"] for c in CATALOG if c["name"] == m["name"].split(":")[0]), ""), "tested": m["name"].split(":")[0] in TESTED or m["name"] in TESTED, "gb": round(m["size"] / 2**30, 1), "params": round(sh["params"] / 1e9, 1),
                               "vision": sh["vision"], "uncensored": unc, "big": big, "est": est, "blocked": why,
                               "current": m["name"].split(":")[0] == current.split(":")[0] or m["name"] == current,
                               "loaded": m["name"] in loaded, "ctx_now": loaded.get(m["name"], {}).get("context_length")})
            have = {b["name"].split(":")[0] for b in brains}
            for c in CATALOG:                                                  # hers, not downloaded yet
                if c["name"] in have: continue
                est = {k: round(c["est4k"] + (k - 4096) * c["per_token"], 1) for k in settings.CTX_STOPS}
                why = "Too big for this card" if est[4096] > budget else ""
                brains.append({"name": c["name"], "label": c["label"], "tested": True, "installed": False, "gb": c["gb"],
                               "params": c["params"], "vision": True, "uncensored": c["uncensored"], "big": c["params"] >= 8,
                               "est": est, "blocked": why, "current": False, "loaded": False, "ctx_now": None})
        except Exception as e: err = f"Can't reach her brain (Ollama): {e}"
        return {"settings": st, "card": card, "face_auto": settings.face_for_card(card["gb"]), "budget": round(budget, 1), "one_card": one_card, "brains": brains, "error": err,
                "memory": {"level": memory.level(), "levels": list(memory.LEVELS), "keep": {k: v[0] for k, v in memory.LEVELS.items()},
                           "name": memory.profile().get("name"), "facts": memory.facts()},
                "ctx_stops": settings.CTX_STOPS, "pulls": getattr(self, "pulls", {}), "reloading": getattr(self, "reloading", "")}

    def change(self, kw):
        """Save settings; a new brain or window reloads her brain in the background (10-30 s)."""
        old = settings.load(); new = settings.save(**kw)
        cur = lambda s: s["brain"] or os.environ.get("SNORA_MODEL", "")
        if (cur(old), old["ctx"]) != (cur(new), new["ctx"]):
            threading.Thread(target=self._reload, args=(cur(old), cur(new), new["ctx"]), daemon=True).start()
        return new

    def _reload(self, old, new, ctx):
        self.reloading = f"Loading {new}..."; self.set_state(status="Reloading her brain...")
        t = time.time()
        try:
            if old and old != new: self._ollama("/api/generate", {"model": old, "keep_alive": 0}).read()   # free the card first
            self._ollama("/api/generate", {"model": new, "keep_alive": "30m", **({"options": {"num_ctx": ctx}} if ctx else {})}, timeout=300).read()
            self.log(f"brain now {new}, window {ctx or 'default'} ({time.time() - t:.0f}s)")
            self.set_state(status=""); self.reloading = ""
        except Exception as e:
            self.reloading = f"Couldn't load {new}: {e}"; self.set_state(status="Her brain didn't load: see settings")

    def _pull(self, name):
        self.pulls = getattr(self, "pulls", {}); self.pulls[name] = {"status": "starting", "pct": 0}
        c = next((c for c in CATALOG if c["name"] == name), None)      # one of hers: get the brain it's made from
        try:
            had = {m["name"] for m in json.load(self._ollama("/api/tags")).get("models", [])}
            for line in self._ollama("/api/pull", {"model": c["from"] if c else name, "stream": True}, timeout=3600):
                d = json.loads(line)
                if d.get("error"): raise RuntimeError(d["error"])
                pct = round(100 * d["completed"] / d["total"]) if d.get("total") and d.get("completed") else self.pulls[name]["pct"]
                self.pulls[name] = {"status": d.get("status", ""), "pct": pct}
            if c:                                                      # then set it up with her settings
                self.pulls[name] = {"status": "setting up", "pct": 100}
                for line in self._ollama("/api/create", {"model": name, "from": c["from"], "stream": True,
                                                         "parameters": {"num_ctx": c["ctx"], **({"presence_penalty": c.get("penalty", 1.5)} if c.get("penalty", 1.5) else {})}}, timeout=600):
                    if json.loads(line).get("error"): raise RuntimeError(json.loads(line)["error"])
                if c["from"] not in had:                               # hers shares its files; left there, "Remove" wouldn't free the disk
                    self._ollama("/api/delete", {"model": c["from"]}, method="DELETE").read()
            self.pulls[name] = {"status": "done", "pct": 100}
        except Exception as e:
            self.pulls[name] = {"status": f"failed: {getattr(e, 'reason', e)}", "pct": 0}

    def first_brain(self):
        """First start (Docker): no brain picked yet, so pick hers for this card and download it if it isn't here.
        Returns the brain's name; the talk loop starts once it's ready. A brain picked in Settings, or SNORA_MODEL
        (set by hand), wins. Uncensored brains are never downloaded unasked."""
        name, have, err = settings.load()["brain"] or os.environ.get("SNORA_MODEL"), set(), None
        for _ in range(1 if name else 30):             # (Ollama may still be starting: what's already here decides the pick)
            try: have, err = {m["name"].split(":")[0] for m in json.load(self._ollama("/api/tags")).get("models", [])}, None; break
            except Exception as e: err = e; time.sleep(0 if name else 1)
        if not name:
            name = brain_for_card(self.card()["gb"], have)
            self.log(f"her brain for a {self.card()['gb']} GB card: {name}")
        if err: self.log(f"can't reach her brain (Ollama) yet: {err}"); return name
        if name.split(":")[0] in have or not any(c["name"] == name for c in CATALOG): return name
        self.log(f"downloading her brain ({name}): a few GB, only this once")
        th = threading.Thread(target=self._pull, args=(name,), daemon=True); th.start()
        while th.is_alive():
            p = getattr(self, "pulls", {}).get(name, {})
            self.set_state(status=f"First start: downloading her brain ({p.get('pct', 0)}%)" if p.get("status") != "setting up" else "First start: setting up her brain")
            time.sleep(1)
        p = self.pulls.get(name, {})
        self.set_state(status="" if p.get("status") == "done" else f"Her brain didn't download: {p.get('status')}")
        self.log(f"her brain: {p.get('status')}")
        return name

    def api(self, path, body):
        """POST /api/...: returns the answer as a dict."""
        d = json.loads(body or b"{}")
        if path == "/api/settings": self.change(d)
        elif path == "/api/memory":
            op = d.get("op")
            if op == "add" and d.get("text", "").strip(): memory.remember(d["text"].strip())
            elif op == "delete": memory.delete(int(d["index"]))
            elif op == "edit": memory.edit(int(d["index"]), d.get("text", ""))
            elif op == "name": memory.set_profile(name=(d.get("name") or "").strip() or None)
            elif op == "level" and d.get("level") in memory.LEVELS: memory.set_profile(memory=d["level"])
            elif op == "wipe": memory.wipe()
            elif op == "setup":                                # Settings > General: "Run setup again"
                import onboarding; onboarding.reset()
        elif path == "/api/brain/pull" and d.get("model"):
            threading.Thread(target=self._pull, args=(d["model"].strip(),), daemon=True).start()
        elif path == "/api/brain/remove" and d.get("model"):
            if d["model"] == (settings.load()["brain"] or os.environ.get("SNORA_MODEL", "")).split(":")[0] or \
               d["model"].split(":")[0] == (settings.load()["brain"] or os.environ.get("SNORA_MODEL", "")).split(":")[0]:
                return {"error": "That's the brain she's using now. Switch to another one first."}
            try: self._ollama("/api/delete", {"model": d["model"]}, method="DELETE").read()
            except Exception as e: return {"error": f"Couldn't remove it: {e}"}
        return self.info()

    # --- web server -------------------------------------------------------------------------------
    def _serve(self):
        web = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a): pass

            def _ok(self, ctype, body=b"", extra=()):
                self.send_response(200); self.send_header("Content-Type", ctype)
                self.send_header("Cache-Control", "no-store")
                for k, v in extra: self.send_header(k, v)
                if body is not None: self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                if body: self.wfile.write(body)

            def do_GET(self):
                p = self.path.split("?")[0]
                if p in ("/", "/settings"):
                    with open(os.path.join(HERE, "web", "index.html" if p == "/" else "settings.html"), "rb") as f: self._ok("text/html; charset=utf-8", f.read())
                elif p == "/api/settings":
                    self._ok("application/json", json.dumps(web.info()).encode())
                elif p == "/api/export":                   # everything she keeps about them, as one file
                    data = {"profile": memory.profile(), "memories": memory.facts(), "settings": settings.load()}
                    self._ok("application/json", json.dumps(data, indent=1, ensure_ascii=False).encode(),
                             [("Content-Disposition", 'attachment; filename="snora-my-data.json"')])
                elif p == "/video":
                    self.send_response(200)
                    self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                    self.send_header("Cache-Control", "no-store"); self.end_headers()
                    seen = -1
                    try:
                        while True:
                            with web.cv:
                                web.cv.wait_for(lambda: web.seq != seen, timeout=2)
                                seen, jpg = web.seq, web.jpeg
                            if jpg:
                                self.wfile.write(b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(jpg) + jpg + b"\r\n")
                    except OSError: pass
                elif p == "/events":
                    self.send_response(200); self.send_header("Content-Type", "text/event-stream")
                    self.send_header("Cache-Control", "no-store"); self.end_headers()
                    q = queue.Queue(); web.clients.append(q)
                    q.put(("data: " + json.dumps(dict(t="state", **web.state)) + "\n\n").encode())
                    try:
                        while True:
                            try: d = q.get(timeout=15)
                            except queue.Empty: d = b": ping\n\n"          # keeps the connection open
                            self.wfile.write(d); self.wfile.flush()
                    except OSError: pass
                    finally: web.clients.remove(q)
                elif p.startswith("/audio/") and (d := web.audio.get(p[7:])):
                    self._ok("audio/wav", d)
                else:
                    self.send_error(404)

            def do_POST(self):
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                if self.path.startswith("/api/"):
                    try: ans = web.api(self.path, body)
                    except Exception as e: ans = {"error": str(e)}
                    return self._ok("application/json", json.dumps(ans).encode())
                if self.path == "/mic":
                    with web.mic_lock:
                        if web.mic:
                            try: web.mic.sendall(body)
                            except OSError: web.mic = None
                elif self.path == "/cmd":
                    c = body.decode("utf-8", "replace").strip()
                    if c.startswith("sound "): web.log("browser " + re.sub(r"[^\w .,()-]", "", c)[:160])
                    else: web.on_cmd(c)
                elif self.path == "/snap" and web.want_snap:         # (a picture nobody asked for is never saved)
                    web.want_snap = False
                    f = os.path.join(HERE, "out", "face", f"snap-{time.time():.3f}.jpg")
                    os.makedirs(os.path.dirname(f), exist_ok=True)
                    with open(f, "wb") as o: o.write(body)
                    web.on_snap(f if body else "")
                self._ok("text/plain", b"ok")

        srv = ThreadingHTTPServer((HOST, PORT), H); srv.daemon_threads = True
        self.log(f"her window: http://127.0.0.1:{PORT}")
        srv.serve_forever()

    def _mic_server(self):
        """The talk loop connects here to get the browser's microphone."""
        s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.bind((HOST, MIC_PORT)); s.listen(1)
        while True:
            c, _ = s.accept(); c.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            with self.mic_lock:
                if self.mic:
                    try: self.mic.close()
                    except OSError: pass
                self.mic = c
            self.log("talk loop is listening to the browser mic")
