"""Snora's settings, kept in settings.json in her data folder (SNORA_DATA, next to her memories), only on this computer.
The settings page writes it; the talk loop reads it before every answer, so a change counts from her next answer.
  attitude  gentle | friendly | cheeky | sassy | savage
  length    short | normal | chatty
  brain     the Ollama model she thinks with ("" = the one she was started with, SNORA_MODEL)
  ctx       her conversation window in tokens (0 = the brain's own default)
  face      face quality: light | full | best ("" = picked from the card: Light under 16 GB, Full under 24 GB, Best above)
  adult     the person confirmed they're 18 or older (needed for uncensored brains; never on cards under 16 GB)
  auto_memory  saves what they clearly say about themselves without being told (9B and bigger brains only; off by default; not built yet)
  recordings   keeps the last 10 things she heard as sound files (talk/out/heard) to troubleshoot the mic; on by default
The memory slider lives in profile.json (see memory.py)."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("SNORA_DATA") or os.path.join(HERE, "..", "data")
PATH = os.path.join(DATA, "settings.json")
DEFAULTS = {"attitude": "cheeky", "length": "normal", "brain": "", "ctx": 0, "face": "", "adult": False, "auto_memory": False, "recordings": True}
ATTITUDES = ["gentle", "friendly", "cheeky", "sassy", "savage"]
LENGTHS = ["short", "normal", "chatty"]
FACES = ["light", "full", "best"]
FACE_STEP = {"light": 3, "full": 1, "best": 1}     # draw every Nth mouth picture (the rest are blended)
CTX_STOPS = [4096, 8192, 16384, 32768, 65536, 131072]
UNCENSORED = ("unfiltered", "abliterated", "uncensored")


def load():
    try:
        with open(PATH, encoding="utf-8") as f: s = json.load(f)
    except (OSError, ValueError): s = {}
    return {**DEFAULTS, **{k: v for k, v in s.items() if k in DEFAULTS}}


def save(**kw):
    s = load()
    for k, v in kw.items():
        if k not in DEFAULTS: continue
        if k == "attitude" and v not in ATTITUDES: continue
        if k == "length" and v not in LENGTHS: continue
        if k == "face" and v not in FACES + [""]: continue
        if k == "ctx": v = int(v) if int(v) in CTX_STOPS else 0
        if k in ("adult", "auto_memory", "recordings"): v = bool(v)
        s[k] = v
    os.makedirs(DATA, exist_ok=True)
    tmp = PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(s, f, indent=1)
    os.replace(tmp, PATH)                          # never a half-written file
    return s


def face_for_card(gb):
    return "light" if gb < 15.5 else "full" if gb < 23.5 else "best"


def uncensored(model): return any(w in (model or "").lower() for w in UNCENSORED)
