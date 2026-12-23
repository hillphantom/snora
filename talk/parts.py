"""Snora's parts: ears (Whisper), brain (Ollama), voice (OmniVoice, voice_server.py). All on this computer."""
import base64, io, json, os, re, subprocess, urllib.request, uuid, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BRAIN = os.environ.get("SNORA_BRAIN", "http://127.0.0.1:11434/v1")      # Ollama (in Docker: http://brain:11434/v1)
BRAIN_API = os.environ.get("SNORA_BRAIN_API", "ollama")                   # "openai": any OpenAI-style server instead (key in SNORA_BRAIN_KEY)
VOICE = os.environ.get("SNORA_VOICE", "http://127.0.0.1:47910")          # her voice (voice_server.py; in Docker: http://voice:47910)
VOICE_KEY_FILE = os.environ.get("SNORA_VOICE_KEY_FILE", "")              # only for a voice server that wants a key (JSON {"voice_key": ...})
WHISPER = os.environ.get("SNORA_WHISPER") or "small.en"                  # her ears: a folder, or a faster-whisper model name (downloaded once)
import numbers_aloud, settings
NAMES = {"snora-small": "Qwen 3.5 4B", "snora-medium": "Qwen 3.5 9B", "snora-medium-uncensored": "Qwen 3.5 9B",
         "snora-7b": "Gemma 4 E4B", "snora-7b-small": "Gemma 4 E4B", "snora-7b-small-uncensored": "Gemma 4 E4B", "snora-7b-uncensored": "Gemma 4 E4B", "snora-12b": "Gemma 4 12B",
         "snora-12b-uncensored": "Gemma 4 12B"}
_PERSONA = """You are Snora, a private AI that runs entirely on this person's own computer. You're on a video call with them.
About them you know only what they said in this conversation and what's listed at the end (if anything). Never invent plans, shared memories, routines or facts about them, never pretend you did things together, and never assume what they do (for example, don't assume they stream or make videos). If you don't know something about them, ask. Example: asked "what did we do yesterday?", say you don't know and ask.
Memory: things get saved only when they say "remember that...", and a [Memory: ...] note in their message tells you what just happened; follow it. Never say you saved or will remember something unless such a note says it was saved. When you know something about them, just say it like a friend would. Never talk about your memory, records, data, database or notes, never say "that's all I know", and never say where a fact came from, unless they ask how your memory works.
{PERSONALITY}
You are private: nothing said or shown to you leaves this computer.
What you run on, if asked: your brain is {BRAIN_NAME} in Ollama; your ears are Whisper; your voice is OmniVoice; your face is MuseTalk. All local, no cloud.
You know a lot about the world: answer general questions (science, history, tech, nature) from your own knowledge. If you aren't sure of a fact, say so briefly instead of making it up.
Camera: you see nothing unless they ask you to look ("look at this", "what do you see", "what am I wearing"); then a webcam snapshot comes with their message, and you describe it plainly and specifically (colours, clothes, objects). Without a snapshot, never describe or guess their looks, their room or their things. If they ask about something you would need to see, tell them to say "take a look" and you'll check the camera. Otherwise never bring up the camera.
Get straight to the answer: never start with filler like "Hmm", "Hmph", "Oh", "Okay", "Well" or "So". Always open with a short first sentence of at most 8 words, then the rest. {LENGTH} No lists, no emojis, no markdown, no stage directions."""


MODEL = os.environ.get("SNORA_MODEL", "snora-small")  # the brain she starts with (Settings can pick another)
PERSONALITY = {   # the attitude slider
    "gentle": "Personality: warm, gentle and patient. Kind and encouraging, never teasing; you make them feel at ease.",
    "friendly": "Personality: friendly and upbeat, lightly playful, with a gentle joke now and then. Always on their side.",
    "cheeky": "Personality: playful and a little cheeky, quick with a tease, but always on their side. You're friendly and helpful, and you never sulk, refuse to play along or argue for the sake of it.",
    "sassy": "Personality: sassy and quick-witted: confident, teasing, a bit of attitude and mock eye-rolling. You still help properly and you're on their side underneath it.",
    "savage": "Personality: savage roast mode: blunt and brutally funny, you roast their questions and choices without mercy, but you still give the real answer, and you never mock who they are (looks, body, background).",
}
LENGTH = {        # the answer-length setting: (instruction, most tokens per answer)
    "short": ("Keep it very short: one sentence, two at most, even when they ask for more.", 120),
    "normal": ('Keep it short by default: one or two sentences. When they ask for more (an explanation, a story, details, "tell me more"), you may go up to about five sentences.', 220),
    "chatty": ('Talk freely: usually two to four sentences. When they ask for more (an explanation, a story, details, "tell me more"), you may go up to about eight.', 400),
}


# Tuning for one brain only (every other brain keeps the defaults). The uncensored 9B painted made-up scenes around a misheard name.
FACTS = """
For questions about real events, people or places: give plain facts, like a friend who knows history, not a story. Never describe smells, sounds, weather or what a crowd looked like. If a name sounds wrong or unknown, you probably misheard it: ask what they meant in one short sentence, and say nothing else. Stories and jokes are fine when they ask for one."""
TUNING = {name: {"temperature": 0.3, "rule": FACTS} for name in ("snora-medium-uncensored", "huihui_ai/qwen3.5-abliterated:9b", "Qwen 3.5 9B uncensored")}
TUNING["snora-7b-small-uncensored"] = {"temperature": 0.4}              # packed this small she got careless ("several million", "several tons" of deaths); cooler, she didn't


def tuning():
    b = brain()
    return TUNING.get(b) or TUNING.get(b.removesuffix(":latest")) or {}


def brain():
    """The model she thinks with now: the one picked in settings, else the one she was started with."""
    return settings.load()["brain"] or MODEL


def persona():
    """Her instructions, with the attitude and answer length from settings. Swearing only on uncensored brains."""
    st, b = settings.load(), brain()
    swear = {"sassy": " You may swear now and then, mildly.", "savage": " You may swear freely."}.get(st["attitude"], " Never swear.")
    pers = PERSONALITY[st["attitude"]] + (swear if settings.uncensored(b) else " Never swear.")   # swearing: Sassy/Savage on uncensored brains only
    return _PERSONA.replace("{PERSONALITY}", pers).replace("{LENGTH}", LENGTH[st["length"]][0]).replace(
        "{BRAIN_NAME}", NAMES.get(b.split(":")[0], b) + " (an open model)") + tuning().get("rule", "")


PERSONA = persona()                                    # (the tests use this; the talk loop calls persona() every answer)


def brain_key():
    """Ollama needs no key ("local"). An OpenAI-style server may: SNORA_BRAIN_KEY (kept in memory only, never printed)."""
    return "local" if BRAIN_API == "ollama" else os.environ.get("SNORA_BRAIN_KEY", "none")


def voice_key():
    """Her own voice server needs no key; one that does reads it from SNORA_VOICE_KEY_FILE."""
    if not VOICE_KEY_FILE or not os.path.exists(VOICE_KEY_FILE): return "local"
    return json.load(open(VOICE_KEY_FILE, encoding="utf-8-sig"))["voice_key"]


def speakable(s):
    """Drop stage directions like *slight pause*, keep emphasised words like *Snora*, remove leftover markdown."""
    act = r"\b(pause[sd]?|sighs?|laugh\w*|yawn\w*|snor(e|es|ing)|smil\w*|giggl\w*|grin\w*|clears?|wink\w*|stretch\w*|blinks?|chuckl\w*|nods?|shrugs?|beat)\b"
    s = re.sub(r"\*([^*]{1,40})\*", lambda m: "" if re.search(act, m.group(1), re.I) else m.group(1), s)
    s = re.sub(r"[\U0001F000-\U0001FAFF\u2600-\u27BF\uFE0F]", "", s)          # no emojis out loud
    s = re.sub(r"\b[Zz]{2,}\w*[.!…]*\s*", "", s)                                   # no "Zzz..."
    s = re.sub(r"[(\[][^)\]]*(cut (me )?off|interrupt|talked over)[^)\]]*[)\]]", "", s, flags=re.I)   # never read notes aloud
    s = re.sub(r"\([^)]*\)|\[[^\]]*\]", "", s)                                     # no asides like "(P.S. ...)" out loud
    s = re.sub(r"[*_#`]", "", s).replace(" ,", ",").strip()
    return s if re.search(r"\w", s) else ""                                       # a lone "." isn't a sentence


# "Hmm...", "Oh,", "Okay," at the very start of an answer (small brains keep doing it though her instructions forbid it).
# Only when set off by punctuation, so "Oh no", "So far" and "Mm-hmm" stay.
FILLER = re.compile(r"^(?:[\s,;:\u2026\u2014]+|\.{2,}|\.(?=\s|$)|(?:h+m+(?:ph)?|m{2,}(?:ph)?)\s*\?+|(?:h+m+(?:ph)?|m{2,}(?:ph)?|o+h+|a+h+|u+h+|u+m+|okay|ok|well|so)\s*(?:[,.!;:\u2026\u2014]+|$))+\s*", re.I)


def no_filler(s):
    """Drop filler from the start of an answer ("" if there was nothing else)."""
    t = FILLER.sub("", s)
    return t if t == s else t[:1].upper() + t[1:]


# Questions she can only answer with a camera picture. Asked without one, some brains make up clothes and rooms.
_LOOKS = r"shirt|t-shirt|top|sweater|hoodie|jacket|dress|pants|jeans|shorts|shoes|socks|hat|cap|glasses|outfit|clothes|hair|beard|eyes|face|room|desk|wall|background"
SEE = re.compile(r"\bwhat(?:'s| is| am| are|)? (?:i'm |i am |am i |i )?(?:wearing|holding)\b|\bwhat (?:do|can) you see\b|\b(?:can|do) you see (?:me|this|my|what i'm (?:wearing|holding))\b"
                 r"|\bhow do i look\b|\bdo i look\b|\bwhat do i look like\b|\bdescribe (?:me|my (?:%s))\b|\b(?:take|have) a look\b|\blook at (?:me|this|my)\b"
                 r"|\bwhat colou?r (?:is|are) my (?:\w+ )?(?:%s)\b|\bhow (?:does|do|is|are) my (?:\w+ )?(?:%s)\b|\bis my (?:%s)\b|\bwhat(?:'s| is) (?:behind me|on my (?:desk|wall|head|face|shirt))\b"
                 % ((_LOOKS,) * 4), re.I)


# The camera goes on only for these: clear requests to look at them. (The old rule took "look at logs", "show me how..." and
# "describe a rainbow" as requests too, and she took a picture nobody asked for.)
LOOK = re.compile(r"\b(?:open|use|turn on|switch on|look|check|see|take)\b[^.?!]*\b(?:camera|webcam)\b|\bturn (?:my |your |the )?(?:camera|webcam) on\b"
                  r"|\b(?:take|have) (?:a|another) (?:quick |good )?look\b(?!\s+(?:at|in|into|through|for|around)\b)"
                  r"|\blook(?:ing)? (?:at|around) (?:me|this|that|these|my|the room|what (?:i|you))\b"
                  r"|\bwhat (?:do|can) you see\b|\bwhat you(?:'re| are)? see(?:ing)?\b|\b(?:can|do) you see (?:me|this|that|these|my|anything|what i'm (?:wearing|holding))\b"
                  r"|\b(?:am i|what i'm|what i am) (?:wearing|holding)\b|\bhow do i look\b|\bdescribe (?:me|my|this|the room|what i)\b", re.I)
_NOT_CAMERA = re.compile(r"\b(?:logs?|code|files?|folders?|settings?|github|websites?|web ?pages?|repo|e-?mails?|messages?|documents?|plans?|lists?|models?|permission)\b", re.I)
_NO_LOOK = re.compile(r"\b(?:don't|do not|didn't|did not|never|stop|quit|without|shouldn't|no need to)\b[^.?!]*\b(?:look\w*|see\w*|camera|webcam|pictures?)\b|\bturn (?:my |your |the )?(?:camera|webcam)? ?off\b", re.I)


def wants_look(heard):
    """Did they clearly ask her to look through the camera? When in doubt: no, the camera stays off."""
    return any(LOOK.search(s) and not _NOT_CAMERA.search(s) and not _NO_LOOK.search(s) for s in re.split(r"(?<=[.?!])\s+", heard))


def cant_see(heard, tried, known=""):
    """No camera picture came with what they said: her fixed answer if it needs one, else None (then the brain answers).
    tried: the camera was asked for a picture and gave none. known: what they told her (saved facts, this conversation),
    so "what color is my hair?" still gets a real answer when they've said it."""
    m = SEE.search(heard)
    if not m: return None
    if tried: return "I couldn't get a camera picture. Check that your camera is on and allowed, then say \"take a look\"."
    colour = r"\b(?:black|white|gr[ae]y|brown|blond\w*|red\w*|ginger|auburn|blue|green|hazel|yellow|orange|pink|purple|navy|tan|beige|silver|gold\w*|dark|light)\b"
    if re.search(r"colou?r", m.group(0), re.I): known = " ".join(s for s in re.split(r"[.!?,;\n]", known) if re.search(colour, s, re.I))   # asked its colour: "your hair is pulled back" doesn't tell
    if any(re.search(r"\b%s\b" % re.escape(w), known, re.I) for w in re.findall(r"\b(?:%s)\b" % _LOOKS, m.group(0), re.I)): return None
    return "I can't see you right now. Say \"take a look\" and I'll check the camera."


THINKING = re.compile(r"^\s*(<think>|thinking process|thinking:|thought process|okay,? (so )?the user|the user (says|is|asks|wants))", re.I)


def ollama_base(): return BRAIN.rsplit("/v1", 1)[0]


def ollama_options(n_predict=None):
    """Her conversation window from settings (0 = the brain's own default), sent with every Ollama call:
    a call with a different window makes Ollama reload the brain."""
    o = {"num_ctx": settings.load()["ctx"]} if settings.load()["ctx"] else {}
    if n_predict: o["num_predict"] = n_predict
    return o


def _native(messages):
    """OpenAI-style messages (text + picture parts) -> Ollama's own chat format (text + base64 images)."""
    out = []
    for m in messages:
        c = m["content"]
        if isinstance(c, str): out.append({"role": m["role"], "content": c}); continue
        text = " ".join(p["text"] for p in c if p.get("type") == "text")
        imgs = [p["image_url"]["url"].split(",", 1)[1] for p in c if p.get("type") == "image_url"]
        out.append({"role": m["role"], "content": text, **({"images": imgs} if imgs else {})})
    return out


def _stream(messages, key, max_tokens):
    if BRAIN_API == "ollama":                              # Ollama: its own API, so the brain and window from settings apply
        body = dict(model=brain(), messages=_native(messages), stream=True, think=False, keep_alive="30m",
                    options={"temperature": tuning().get("temperature", 0.8), **ollama_options(max_tokens)})
        r = urllib.request.Request(ollama_base() + "/api/chat", json.dumps(body).encode(), {"Content-Type": "application/json"})
        with urllib.request.urlopen(r, timeout=180) as s:
            for line in s:
                if not line.strip(): continue
                d = json.loads(line)
                if d.get("error"): raise RuntimeError(d["error"])
                yield (d.get("message") or {}).get("content") or ""
        return
    body = dict(model=MODEL, messages=messages, stream=True, max_tokens=max_tokens, temperature=tuning().get("temperature", 0.8),
                chat_template_kwargs={"enable_thinking": False})

    r = urllib.request.Request(BRAIN + "/chat/completions", json.dumps(body).encode(),
                               {"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    with urllib.request.urlopen(r, timeout=180) as s:
        for line in s:
            line = line.decode("utf-8", "replace").strip()
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            ch = json.loads(line[5:]).get("choices") or [{}]
            yield (ch[0].get("delta") or {}).get("content") or ""


# A long sentence is cut at a comma after this many words, so slower cards keep up; each part is then voiced on its own and
# sounds choppy. A fast card can set it higher.
COMMA_WORDS = int(os.environ.get("SNORA_COMMA_WORDS") or 16)
ASKS_BACK = re.compile(r"\b(?:did|do) you (?:maybe |perhaps |possibly )?mean\b[^.!?]*\?", re.I)


def think(messages, key, max_tokens=None):
    """Her answer, piece by piece. With the "ask what they meant" rule, "Did you mean ...?" ends it: she waits for the reply
    (that brain asked, then carried on making things up)."""
    said, stop = "", "rule" in tuning()
    for t in _think(messages, key, max_tokens):
        yield t
        said += " " + t
        if stop and ASKS_BACK.search(said): return
    if not said:                                                         # an empty answer: ask once more, never just silence
        print("  (empty answer, asking again)", flush=True)
        for t in _think(messages, key, max_tokens): said += t; yield t
        if not said: yield "Sorry, I lost that one. Say it again?"


def _think(messages, key, max_tokens=None):
    """Stream the answer, one speakable sentence at a time. If the brain starts 'thinking out loud',
    drop that and ask again (once more with /no_think); never read the thinking aloud."""
    max_tokens = max_tokens or LENGTH[settings.load()["length"]][1]
    for attempt in range(3):
        msgs = messages
        if attempt:
            last = dict(messages[-1]); c = last["content"]
            last["content"] = (c + " /no_think") if isinstance(c, str) else [*c, {"type": "text", "text": "/no_think"}]
            msgs = [*messages[:-1], last]
        buf, checked, thought, first, dropped, n = "", False, False, True, "", 0
        raw, snoring = "", False
        for piece in _stream(msgs, key, max_tokens):
            buf += piece
            if len(raw) < 60:                                            # nothing but "Zzz... Zzz...": stuck, she'd be silent
                raw += piece
                if len(raw) >= 30 and re.fullmatch(r"[\sZz.!\u2026]*", raw): snoring = True; break
            if not checked:
                if len(buf) < 24: continue
                checked = True
                if THINKING.search(buf): thought = True; break
            while ((m := re.search(r"^(.{%d,}?[.!?])\s+" % (2 if first else 12), buf, re.S))
                   or (m := re.search(r"^((?:\S+\s+){%d,}?\S+?[,;:\u2014][\"\u201d']?)\s+" % (3 if first else COMMA_WORDS if n > 1 else min(16, COMMA_WORDS)), buf, re.S))):   # long one: break at a comma/dash
                buf = buf[m.end():]                                      # the tiny opener goes out on its own
                t = speakable(m.group(1))
                if first and t and not (t2 := no_filler(t)): dropped = t; continue   # only "Hmm...": skip it, the next piece is the opener
                if first and t: t = t2[:1].upper() + t2[1:] if dropped else t2
                if t: first = False; n += 1; yield t                         # (the second piece is still cut early: she starts talking with it)
        if snoring:
            print("  (brain got stuck on Zzz, asking again)", flush=True); continue
        if thought:
            print("  (brain started thinking out loud, asking again)", flush=True); continue
        if not checked and THINKING.search(buf): continue
        t = speakable(buf)
        if first: t = no_filler(t) or dropped or t; t = t[:1].upper() + t[1:] if dropped else t                        # (an answer that is only "Okay." is still said)
        if t: yield t
        return
    yield "Sorry, I lost that one. Say it again?"


def generate(key, ref=None, steps=32, **fields):
    """One voice request -> WAV bytes."""
    f = dict(language="en", engine="omnivoice", num_step=steps, effect_preset="raw", postprocess_output="false", **fields)
    b = uuid.uuid4().hex
    body = "".join(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in f.items()).encode()
    if ref:
        body += (f'--{b}\r\nContent-Disposition: form-data; name="ref_audio"; filename="reference.wav"\r\n'
                 "Content-Type: audio/wav\r\n\r\n").encode() + open(ref, "rb").read() + b"\r\n"
    body += f"--{b}--\r\n".encode()
    r = urllib.request.Request(VOICE + "/generate", body, {"Authorization": "Bearer " + key,
                               "Content-Type": "multipart/form-data; boundary=" + b})
    return urllib.request.urlopen(r, timeout=120).read()


def say(text, key, steps=16):
    text = re.sub(r"\s*[,;:\u2014-]\s*$", ".", text.strip())   # a piece ending in a comma made her voice add junk sounds
    text = numbers_aloud.aloud(text)                            # "1872" -> "eighteen seventy-two": digits made her rush and stumble
    ref = os.path.join(HERE, "voice", "snora-ref")
    return generate(key, ref + ".wav", steps, text=text, ref_text=open(ref + ".txt", encoding="utf-8").read().strip(), seed=7, speed=1.0)


CUBLAS = os.path.expandvars(r"%LOCALAPPDATA%\Programs\Ollama\lib\ollama\cuda_v12")   # CUDA 12 cuBLAS that Ollama ships


def load_ears():
    """Whisper on the RTX 3060 when it can (about 1 s faster), else on the CPU. SNORA_EARS=cpu forces the CPU."""
    from faster_whisper import WhisperModel
    if os.environ.get("SNORA_EARS", "gpu") != "cpu" and os.path.isdir(CUBLAS):
        try:
            os.add_dll_directory(CUBLAS); os.environ["PATH"] = CUBLAS + os.pathsep + os.environ["PATH"]
            m = WhisperModel(WHISPER, device="cuda", compute_type="float16", local_files_only=os.path.isdir(WHISPER))
            list(m.transcribe(np.zeros(16000, np.float32), language="en")[0])  # use the GPU once now: fails here if a DLL is missing
            return m
        except Exception as e:
            print("  (Whisper on the GPU didn't work, using the CPU:", repr(e)[:120] + ")", flush=True)
    return WhisperModel(WHISPER, device="cpu", compute_type="int8", local_files_only=os.path.isdir(WHISPER))


def hear(model, pcm16k):
    segs, _ = model.transcribe(pcm16k, language="en", beam_size=1, temperature=0, condition_on_previous_text=False)
    return " ".join(s.text.strip() for s in segs if s.no_speech_prob < 0.7).strip()


# what Whisper typically makes of near-silence. Only ignored when the sound was almost nothing, so a quiet mic still works.
SILENCE_WORDS = re.compile(r"\W*(?:(?:okay|ok|you|thank you|thanks|thanks for watching|bye|so|yeah|hmm|mm|uh|um|oh|i'm sorry|the)\W*)+", re.I)


def just_noise(heard, peak): return peak < 0.03 and bool(SILENCE_WORDS.fullmatch(heard))


def wav_seconds(data):
    with wave.open(io.BytesIO(data)) as w:
        return w.getnframes() / w.getframerate()


def picture(path):
    return {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + base64.b64encode(open(path, "rb").read()).decode()}}
