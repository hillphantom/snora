"""Snora's talk loop: ears -> brain -> voice (-> face). In Docker the face program starts it.
  (nothing)        pick a microphone once, then just talk. With her face: say "hold on" (or hang on / wait / stop)
                   while she talks and she stops and waits (INTERRUPT button on her window turns that on/off;
                   STOP cuts her off). Anything else you say over her is ignored.
  --mic            pick the microphone again
  --cam "NAME"     which webcam. Default: "Streamer X", or "OBS Virtual Camera" when OBS is using Streamer X.
                   One snapshot each time you finish talking; nothing is saved
  --nocam          no webcam
  --wav FILE       test: use a recording as your side of one exchange, no microphone
  --image FILE     test: send this picture with it
  --mute           don't play sound, only save it
  MUTE button      a small "Snora mic" window with a big button; click it to mute / unmute
  M key            mute / unmute: while muted she ignores everything the mic hears (press M in this window)
  --face           show her face: start face_server.py first
Conversation text stays in memory and is gone when you close her."""
import argparse, io, json, os, queue, re, subprocess, sys, tempfile, threading, time
import numpy as np
import memory, parts, onboarding, settings

ap = argparse.ArgumentParser(); ap.add_argument("--mic", action="store_true"); ap.add_argument("--cam"); ap.add_argument("--nocam", action="store_true"); ap.add_argument("--wav")
ap.add_argument("--image"); ap.add_argument("--mute", action="store_true"); ap.add_argument("--face", action="store_true"); ap.add_argument("--steps", type=int, default=int(os.environ.get("SNORA_VOICE_STEPS") or 16))   # her voice: 16 steps (speed first; 24 says words like "Docker" more cleanly, ~0.4 s slower a sentence)
ap.add_argument("--web", action="store_true")   # her window is the web page: mic and camera come from the browser
a = ap.parse_args()
SR, CHUNK = 16000, 1600                       # 100 ms at a time
MAX_TALK = 25.0                                # longest she'll listen before answering anyway
END_PAUSE = 0.7                               # quiet time that means "they're done"
CFG = os.path.join(parts.HERE, "mic.json")    # this PC's choice, kept out of git


def mics():
    e = subprocess.run(["ffmpeg", "-hide_banner", "-f", "dshow", "-list_devices", "true", "-i", "dummy"], capture_output=True).stderr.decode("utf-8", "replace")
    return re.findall(r'"([^"]+)" \(audio\)', e)


def pick_mic():
    names = mics()
    if not a.mic and os.path.exists(CFG) and (n := json.load(open(CFG, encoding="utf-8"))["mic"]) in names:
        return n
    for i, n in enumerate(names, 1):
        print(f"  {i}. {n}")
    n = names[int(input("Which microphone? Number: ")) - 1]
    json.dump({"mic": n}, open(CFG, "w", encoding="utf-8"), ensure_ascii=False)
    return n


def listen(q, pre=None):
    """Wait for them to speak and then stop. Returns their words as audio. pre = what they already said over her."""
    from faster_whisper.vad import get_vad_model
    vad, recent, speech, quiet = get_vad_model(), [], [], 0.0
    if pre: recent, speech = list(pre[-5:]), list(pre)
    while True:
        check_keys()
        c = q.get()
        if c is None:                                  # (checked before mute: a muted loop used to miss it and stay running forever)
            raise SystemExit("The microphone stopped. Try --mic to pick another.")
        if MUTED[0] and not a.wav:                     # (a --wav test ignores the mute button)
            recent, speech, quiet = [], [], 0.0
            continue
        recent = (recent + [c])[-5:]
        w = np.concatenate(recent); w = np.pad(w, (0, -len(w) % 512))
        p = float(np.max(np.asarray(vad(w)).ravel()[-4:]))
        if speech:
            speech.append(c); quiet = 0 if p > 0.4 else quiet + 0.1
            if len(speech) * 0.1 >= MAX_TALK:           # never wait forever (constant noise or another voice nearby)
                print(f"  (you've been talking {MAX_TALK:.0f} s - answering now)", flush=True)
                return np.concatenate(speech)
            if quiet >= END_PAUSE:
                if len(speech) * 0.1 - quiet > 0.4:
                    return np.concatenate(speech)
                speech, quiet = [], 0.0
        elif p > 0.6:
            speech = list(recent); print("  (hearing you...)", flush=True)


MUTED = [False]
INTERRUPT = [True]                                # the face window's INTERRUPT button sets this
CUT = threading.Event()                           # set when they talk over her or press STOP


HOLD = re.compile(r"\b(hold on|hang on|wait|stop|pause)\b", re.I)   # what they say to cut her off
JUST_HOLD = re.compile(r"\W*((hold on|hang on|wait|stop|pause|snora|snore|nora|hey|okay|ok|no|a sec(ond)?|a minute|a moment)\W*)+", re.I)


def barge_in(q, done, got, said):
    """While she talks: listen for "hold on" (or hang on / wait / stop / pause) and cut her off. Anything else is
    ignored, including her own voice coming back through the speakers (unless the word isn't in what she's saying).
    Every 0.3 s while there's voice, Whisper the last 1.5 s. got[0] = his words, handed to listen()."""
    from faster_whisper.vad import get_vad_model
    vad, recent, voice, tick = get_vad_model(), [], 0, 0
    while not done.is_set() and not CUT.is_set():
        try: c = q.get(timeout=0.1)
        except queue.Empty: continue
        if c is None: q.put(None); return
        recent = (recent + [c])[-15:]
        if MUTED[0] or not INTERRUPT[0]: voice = 0; continue
        w = np.concatenate(recent[-5:]); w = np.pad(w, (0, -len(w) % 512))
        voice = 15 if float(np.max(np.asarray(vad(w)).ravel()[-4:])) > 0.6 else max(voice - 1, 0)
        tick += 1
        if not voice or tick % 3: continue
        BARGE_RUNS[0] += 1
        heard = parts.hear(EARS, np.concatenate(recent))
        m = HOLD.search(heard)
        if m and not re.search(r"\b" + m.group(1) + r"\b", " ".join(said), re.I):    # "wait" in her own sentence = echo
            got[0] = list(recent); print(f"  (you said \"{heard}\" - stopping)", flush=True); CUT.set(); return


BARGE_RUNS = [0]                               # how often the "hold on" listener ran Whisper (for the log)


def save_heard(pcm):
    """Prints the mic's level, and keeps the last 10 things heard (out\\heard\\, only on this PC) for troubleshooting,
    unless that's switched off (Settings > Camera and mic)."""
    import wave
    level = f"heard {len(pcm) / SR:.1f}s, level peak {np.max(np.abs(pcm)):.2f} rms {np.sqrt(np.mean(pcm ** 2)):.3f}"
    if not settings.load()["recordings"]: print(f"  [{level}]", flush=True); return
    d = os.path.join(parts.HERE, "out", "heard"); os.makedirs(d, exist_ok=True)
    f = os.path.join(d, time.strftime("%H%M%S") + ".wav")
    with wave.open(f, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(pcm, -1, 1) * 32767).astype(np.int16).tobytes())
    for old in sorted((os.path.join(d, x) for x in os.listdir(d)), key=os.path.getmtime)[:-10]: os.unlink(old)   # (by age: the names start over at midnight)
    print(f"  [{level}, saved {os.path.basename(f)}]", flush=True)


def toggle_mute():
    MUTED[0] = not MUTED[0]
    print("\n  *** MUTED: Snora isn't listening. ***\n" if MUTED[0] else "\n  *** Listening again. ***\n", flush=True)


def check_keys():
    """M toggles mute. Only works when this window has focus."""
    try: import msvcrt
    except ImportError: return                     # not Windows (Docker): the web page has the mute button
    while msvcrt.kbhit():
        if msvcrt.getwch() in "mM":
            toggle_mute()


def mute_button():
    """Small always-on-top window with one big button."""
    import tkinter as tk
    root = tk.Tk(); root.title("Snora mic"); root.attributes("-topmost", True); root.geometry("260x130")
    b = tk.Button(root, font=("Segoe UI", 22, "bold"), relief="flat")
    def show():
        b.config(text="MUTED\n(click to listen)" if MUTED[0] else "LISTENING\n(click to mute)",
                 bg="#c62828" if MUTED[0] else "#2e7d32", fg="white", activebackground="#555")
        root.after(200, show)
    b.config(command=toggle_mute); b.pack(fill="both", expand=True); show()
    root.protocol("WM_DELETE_WINDOW", lambda: None)     # closing it by accident would lose the button
    root.mainloop()


def mic_stream(name):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-f", "dshow", "-audio_buffer_size", "50", "-i", "audio=" + name, "-ar", str(SR), "-ac", "1", "-f", "s16le", "-"],
                         stdout=subprocess.PIPE, stdin=subprocess.DEVNULL)
    q = queue.Queue()
    def pump():
        while len(b := p.stdout.read(CHUNK * 2)) == CHUNK * 2:
            q.put(np.frombuffer(b, np.int16).astype(np.float32) / 32768)
        q.put(None)
    threading.Thread(target=pump, daemon=True).start()
    return p, q


def web_mic():
    """The browser's microphone, passed on by her face program (16 kHz float32, 100 ms pieces)."""
    import socket
    s = socket.create_connection((os.environ.get("SNORA_FACE_HOST", "127.0.0.1"), 47801))
    q, f = queue.Queue(), s.makefile("rb")
    def pump():
        while len(b := f.read(CHUNK * 4)) == CHUNK * 4:
            q.put(np.frombuffer(b, np.float32).copy())
        q.put(None)
    threading.Thread(target=pump, daemon=True).start()
    return s, q


SNAPS = queue.Queue()


def snapshot():
    if a.image: return a.image
    if a.nocam or a.wav: return None
    if a.web:                                      # the web page takes the picture (camera on just for that)
        if not FACE: return None
        while not SNAPS.empty():                   # one that came too late last time: throw it away
            old = SNAPS.get_nowait()
            if old and os.path.exists(old): os.unlink(old)
        FACE.sendall(b"snap\n")
        try: f = SNAPS.get(timeout=20)
        except queue.Empty: f = ""
        if not f: print("  (couldn't get a camera picture)"); return None
        return f
    f = os.path.join(tempfile.gettempdir(), "snora-look.jpg")
    for cam in ([a.cam] if a.cam else ["Streamer X", "OBS Virtual Camera"]):
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "dshow", "-i", "video=" + cam, "-frames:v", "1", "-vf", "scale=960:-2", f], capture_output=True, timeout=10)
        if r.returncode == 0:
            return f
    print("  (couldn't open the webcam)")
    return None


def play(data):
    if a.mute: return time.sleep(0)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f: f.write(data)
    subprocess.run(["ffplay", "-v", "quiet", "-nodisp", "-autoexit", f.name]); os.unlink(f.name)


def snap_async():
    """Start the webcam snapshot now (while Whisper is still working); .result() gives the file."""
    from concurrent.futures import ThreadPoolExecutor
    return ThreadPoolExecutor(1).submit(snapshot)


YES = re.compile(r"^\W*(yes|yeah|yep|yup|sure|ok(ay)?|go ahead|do it|please|turn it on|go for it|look)\b", re.I)
OFFER = re.compile(r"camera|look", re.I)


def recall(hist):
    """Her memory of the chat. What she saw on camera is kept word for word for two more turns, then shrunk,
    so she doesn't keep repeating it (she kept repeating what she had seen)."""
    out, n = [], len(hist)
    for i, m in enumerate(hist):
        c = m["content"]
        if m.get("saw") and i < n - 4: c = "(I described what I saw on his webcam then.)"
        if m["role"] == "user" and i and hist[i - 1].get("cut") and isinstance(c, str):
            c = "[He talked over you, so you stopped mid-answer.] " + c
        out.append({"role": m["role"], "content": c})
    return out


def reply(heard, history, t_done, pic_job=None):
    """Think, speak each sentence as soon as it is ready. Returns the answer and the seconds until she started talking."""
    if not parts.wants_look(heard):                         # picture only when asked to look ("look at this", "what do you see")
        pic = None                                      # (a picture costs ~2 s and makes her comment on his looks)
        if pic_job and not a.image:                     # throw the unused snapshot away once it's taken
            pic_job.add_done_callback(lambda j: j.result() and os.path.exists(j.result()) and os.unlink(j.result()))
    else: pic = pic_job.result() if pic_job else snapshot()
    note = onboarding.handle(heard) if onboarding.active() else ""   # first meeting: name, attitude, about them, tips
    if not note: note = memory.handle(heard)          # "remember that...", "call me...", "forget that"...
    if note: print("  " + note, flush=True)
    said_ = heard + (" " + note if note else "")
    user = {"role": "user", "content": [{"type": "text", "text": said_}, parts.picture(pic)] if pic else said_}
    known = memory.block(heard)
    system = parts.persona() + known                   # attitude, answer length and brain from settings
    if pic and not a.image: os.unlink(pic)
    blind = None                                       # a question she needs eyes for, but no picture: a fixed answer, so no brain makes up clothes
    if not pic and (not note or note.startswith("[Memory: what you know about them")):   # (that note comes with any "what's my ...?")
        told = [m["content"] for m in history[-12:] if m["role"] == "user"] + [m["content"] for m in history[-4:] if m.get("saw")]   # what they said, and what she just saw
        blind = parts.cant_see(heard, parts.wants_look(heard), " ".join([known, note, *told]))
    lines, sound, t = [], queue.Queue(), {}
    CUT.clear(); done_talking, got = threading.Event(), [None]
    base, base_drawn = STARTED[0], DRAWN[0]
    def speak(s):
        t.setdefault("thought", time.time() - t_done); lines.append(s); print("Snora:", s, flush=True)
        wait_till = time.time() + 15                   # (never forever, in case a sentence failed to render)
        behind = lambda: DRAWN[0] - base_drawn < len(lines) - 1 if VOICE_AFTER_FACE else STARTED[0] - base < len(lines) - (1 if len(lines) == 2 else 2)
        while ONE_CARD and FACE and len(lines) > 1 and behind() and not CUT.is_set() and time.time() < wait_till:
            time.sleep(0.02)                           # one card: piece 2 waits till she starts piece 1 (its face goes first), later ones stay 2 ahead
        tv = time.time(); d = say_retry(s, len(lines) == 1)
        print(f"  [voice {len(lines)}: {tv - t_done:.1f}s -> {time.time() - t_done:.1f}s]", flush=True)
        if not CUT.is_set(): sound.put(d)
    def work():
        pend = None
        try:
            for s in ([blind] if blind else parts.think([{"role": "system", "content": system}, *recall(history[-12:]), user], BK)):
                if CUT.is_set(): break
                if ONE_CARD and FACE and not lines and pend is None and len(s.split()) < 12:
                    pend = s; continue                 # one card: her short opener alone ends before the next is ready, so say it with the next
                if pend: s, pend = pend + " " + s, None
                speak(s)
                if CUT.is_set(): break
            if pend and not CUT.is_set(): speak(pend)
        except Exception as e:
            print("  (problem:", repr(e)[:160] + ")")
        sound.put(None)
    threading.Thread(target=work, daemon=True).start()
    if FACE and MIC_Q is not None:
        threading.Thread(target=barge_in, args=(MIC_Q, done_talking, got, lines), daemon=True).start()
    def next_sound():
        while not CUT.is_set():
            try: return sound.get(timeout=0.05)
            except queue.Empty: pass
    n, started = 0, 0
    while (d := next_sound()) is not None:
        n += 1
        if FACE:                                   # the face window plays it, lip-synced
            f = os.path.join(parts.HERE, "out", "face", f"{time.time():.3f}-{n}.wav"); open(f, "wb").write(d)
            print(f"  [sentence {n} voiced +{time.time() - t_done:.1f}s]", flush=True)
            FACE.sendall((f + "\n").encode()); continue
        t.setdefault("spoke", time.time() - t_done)
        if a.mute: os.makedirs(os.path.join(parts.HERE, "out"), exist_ok=True); open(os.path.join(parts.HERE, "out", f"reply-{n}.wav"), "wb").write(d)
        play(d)
    done = 0
    while FACE and done < n and not CUT.is_set():  # face says "start ..." when she starts talking, "done ..." per sentence
        try: ev = FACE_EVENTS.get(timeout=0.05)
        except queue.Empty: continue
        if ev is None: print("  (her face closed)"); break
        when, line = ev
        if line.startswith("start"): t.setdefault("spoke", when - t_done); started += 1
        if line.startswith("done"): done += 1
    done_talking.set()
    said = " ".join(lines)
    if CUT.is_set() and FACE:                      # cut off: stop her face and sound, forget the rest of the answer
        FACE.sendall(b"STOP\n")
        end = time.time() + 3
        while time.time() < end:                   # everything the face says before "stopped" is about the old answer
            try: ev = FACE_EVENTS.get(timeout=0.1)
            except queue.Empty: continue
            if ev is None: break
            if ev[1].startswith("start"): started += 1
            if ev[1].startswith("stopped"): break
        said = " ".join(lines[:started]) + "—"        # she reads notes like "(cut off)" aloud, so just a dash
        print(f"  [stopped after {started} of {len(lines)} sentences]", flush=True)
    history += [{"role": "user", "content": heard}, {"role": "assistant", "content": said, "saw": bool(pic), "cut": CUT.is_set()}]
    print(f"  [thought {t.get('thought', 0):.1f}s, started talking {t.get('spoke', 0):.1f}s after you stopped; hold-on listener ran Whisper {BARGE_RUNS[0]} times]\n", flush=True); BARGE_RUNS[0] = 0
    return got[0] if CUT.is_set() else None


print("Waking Snora up...", flush=True)
EARS, VK, BK, history = parts.load_ears(), parts.voice_key(), parts.brain_key(), []
FIRST_STEPS = int(os.environ.get("SNORA_VOICE_STEPS_FIRST") or 0)   # fewer steps for the sentence they're waiting for (0 = same as the rest)
def say_retry(s, first=False):
    """Her voice, with one retry (a voice server sometimes drops a connection)."""
    steps = first and FIRST_STEPS or a.steps
    try:
        return parts.say(s, VK, steps)
    except Exception as e:
        print("  (voice hiccup, trying again:", repr(e)[:80] + ")", flush=True)
        return parts.say(s, VK, steps)


def keep_awake():
    """Ollama unloads her brain after 5 quiet minutes and a voice server may unload its voice; the first answer after
    a break then took 20-45 s or failed. Poke both every 4 minutes so they stay loaded."""
    import urllib.request
    while True:
        time.sleep(240)
        if BK == "local":
            try:
                body = json.dumps({"model": parts.brain(), "keep_alive": "30m", "options": parts.ollama_options()}).encode()   # same window, or Ollama reloads
                urllib.request.urlopen(urllib.request.Request(parts.ollama_base() + "/api/generate", data=body), timeout=120).read()
            except Exception as e: print("  (brain keep-awake failed:", repr(e)[:80] + ")", flush=True)
        try: parts.say("Hi.", VK, 4)
        except Exception as e: print("  (voice keep-awake failed:", repr(e)[:80] + ")", flush=True)


threading.Thread(target=keep_awake, daemon=True).start()
if BK == "local":                                   # load the brain now, not on their first question
    t = time.time(); list(parts.think([{"role": "user", "content": "Say ok."}], BK)); print(f"brain ready ({time.time() - t:.0f}s)", flush=True)
FACE = None
FACE_EVENTS = queue.Queue()
MIC_Q = None
STARTED = [0]                                     # sentences her face has started saying (counted as they start)
DRAWN = [0]                                       # sentences her face has finished drawing
VOICE_AFTER_FACE = os.environ.get("SNORA_VOICE_AFTER_FACE", "1") == "1"   # make the next voice only once this sentence is fully drawn (slow voice steps froze her mouth)
ONE_CARD = os.environ.get("SNORA_GPU_LOCK") == "1"   # everything on one GPU: voice only one sentence ahead


def face_reader(f):
    """Messages from the face window: its mute button, and start/done per sentence."""
    for line in f:
        if line.startswith("mute "):
            m = line.strip().endswith("1")
            if m != MUTED[0]: toggle_mute()
        elif line.startswith("interrupt "):
            INTERRUPT[0] = line.strip().endswith("1")
        elif line.startswith("snap"):                    # the web page's camera picture
            SNAPS.put(line[5:].strip())
        elif line.strip() == "stop":                     # STOP button on her window
            print("  (STOP pressed)", flush=True); CUT.set()
        elif line.startswith("drawn"): DRAWN[0] += 1
        else:
            if line.startswith("start"): STARTED[0] += 1
            FACE_EVENTS.put((time.time(), line))          # when it happened, not when the loop got round to it
    FACE_EVENTS.put(None)


if a.face:
    import socket
    os.makedirs(os.path.join(parts.HERE, "out", "face"), exist_ok=True)
    try:
        FACE = socket.create_connection(("127.0.0.1", 47800), timeout=600)
        FACE.settimeout(None)                         # wait for her face as long as it takes (a 10-minute quiet spell broke it)
        threading.Thread(target=face_reader, args=(FACE.makefile(),), daemon=True).start()
    except OSError:
        raise SystemExit("Her face isn't running. Start face_server.py first and wait for 'ready'.")
if a.wav:
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", a.wav, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"], capture_output=True).stdout
    audio = np.concatenate([np.frombuffer(raw, np.float32), np.zeros(SR * 2, np.float32)]); q = queue.Queue()
    for i in range(0, len(audio) - CHUNK, CHUNK): q.put(audio[i:i + CHUNK])
    q.put(None); pcm = listen(q); t0 = time.time() - END_PAUSE
    heard = parts.hear(EARS, pcm); print("You:", heard, flush=True); reply(heard, history, t0); sys.exit()
proc, q = web_mic() if a.web else mic_stream(pick_mic()); MIC_Q = q
if not FACE:                                       # with her face, the mute button is on her window
    threading.Thread(target=mute_button, daemon=True).start()
print("She's listening. Just talk. Mute: the MIC button on her window (or press M here). Ctrl+C to stop.\n", flush=True)
try:
    pre, pre_cut = None, False
    while True:
        pcm = listen(q, pre); pre_cut, pre = pre is not None, None; t0 = time.time() - END_PAUSE
        pic_job = None if a.web else snap_async()   # camera and Whisper at the same time (web page: only when asked to look)
        t_ears = time.time(); heard = parts.hear(EARS, pcm); save_heard(pcm)
        print(f"  [ears took {time.time() - t_ears:.1f}s]", flush=True)
        if not heard: continue
        if parts.just_noise(heard, float(np.max(np.abs(pcm)))): print(f"  (almost silent, and Whisper made \"{heard}\" of it: ignored)", flush=True); continue
        if pre_cut and JUST_HOLD.fullmatch(heard):    # just "hold on": she stays quiet and waits for the rest
            print(f"You: {heard}\n  (she's waiting for you)", flush=True); pre_cut = False; continue
        print("You:", heard, flush=True); pre = reply(heard, history, t0, pic_job)
        if pre is None:                             # not cut off by his voice: forget what the mic caught of hers
            while not q.empty(): q.get_nowait()
except KeyboardInterrupt:
    print("Snora's asleep.")
finally:
    proc.close() if a.web else proc.kill()
