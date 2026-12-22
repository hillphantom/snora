"""Snora's memory: what to call the person, and the facts they asked her to remember.
Kept in two small files in her data folder (SNORA_DATA, default ..\\data), only on this computer:
  profile.json  {"name": ..., "memory": "off|light|standard|big|unlimited"}
  memory.json   [{"text", "date", "by", "uses", "pinned"}, ...]
Things they say to her:
  "remember (that) ..." / "don't forget ..."   saves it
  "forget that"                               forgets the last thing saved
  "forget (about) ..."                        forgets the closest matching thing
  "forget everything"                         asks first, then wipes it all
  "call me ..." / "my name is ..."            what she calls them
  "what do you remember about me?"            she goes through the list
handle(heard) runs the command and returns a note for her brain; block(heard) is what goes in her instructions."""
import datetime, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.environ.get("SNORA_DATA") or os.path.join(HERE, "..", "data")
# memory slider: (how many facts she keeps, how many go into her instructions at once)
LEVELS = {"off": (0, 0), "light": (25, 25), "standard": (100, 20), "big": (500, 40), "unlimited": (None, 40)}
def default(): return os.environ.get("SNORA_MEMORY") or (   # (read each time: on a first start her brain is picked later)
    "standard" if os.environ.get("SNORA_MODEL", "").startswith(("snora-small", "snora-7b-small")) else "big")

STOP = set("""a an and are as at be been but by can could did do does for from had has have he her him his how i i'm
if in is it it's its just like me my of on or our really she so that the their them then there they this to too
us very was we were what when where which who why will with would you your yeah okay oh um uh""".split())


def _path(name): return os.path.join(DATA, name)


def _load(name, empty):
    try:
        with open(_path(name), encoding="utf-8") as f: return json.load(f)
    except (OSError, ValueError): return empty


def _save(name, data):
    os.makedirs(DATA, exist_ok=True)
    tmp = _path(name + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f: json.dump(data, f, indent=1, ensure_ascii=False)
    os.replace(tmp, _path(name))                       # never a half-written file


def profile(): return _load("profile.json", {})
def facts(): return _load("memory.json", [])
def level(): return profile().get("memory") or default()


def set_profile(**kw):
    p = profile(); p.update(kw); _save("profile.json", p)


def _words(s):
    return {w.rstrip("s") if len(w) > 4 else w for w in (x.strip("'") for x in re.findall(r"[a-z0-9']+", s.lower())) if w not in STOP and len(w) > 2}


def _clean(s):
    s = re.sub(r"^\s*(?:that|this|about|:|,)\s*", "", s.strip(), flags=re.I)
    return s.strip(" .!?,").strip()


# words that say nothing about a person: a "fact" made only of these is a no, a "later" or a filler, and is never saved
# ("Oh no, not right now" got saved once, and she then claimed they didn't want to talk about things)
EMPTY = STOP | set("""no nope nah not now right later maybe another time today tonight moment second sec minute thanks thank ok okay fine good great
all nothing none anything something really actually think guess know idea skip pass stop wait hold rather prefer don't dont want wanna need say tell talk
let let's lets go move next continue ready yes yep yup sure well hmm hm ah uh um er please sorry never mind nevermind bye hey hi hello snora i'll i'd that's thats
can't won't didn't isn't there's here some more else other thing things yet still already much enough done cool alright whatever ask question get back""".split())


def says_nothing(text):
    return not [w for w in re.findall(r"[a-z0-9']+", text.lower().replace("\u2019", "'")) if w not in EMPTY]


def remember(text, by="you"):
    keep = LEVELS[level()][0]
    if keep == 0: return "off"
    if says_nothing(text): return "empty"
    fs = facts()
    for f in fs:                                       # said it before: freshen it up instead of saving it twice
        if f["text"].lower() == text.lower():
            f["date"] = str(datetime.date.today()); _save("memory.json", fs); return "saved"
    if keep is not None and len(fs) >= keep:           # full: drop the least-used thing she picked up herself
        loose = [f for f in fs if not f.get("pinned")]
        if not loose: return "full"
        fs.remove(min(loose, key=lambda f: (f.get("uses", 0), f["date"])))
    fs.append({"text": text, "date": str(datetime.date.today()), "by": by, "uses": 0, "pinned": by == "you"})
    _save("memory.json", fs)
    return "saved"


def forget(text=None):
    """Forget the last thing (text=None) or the closest match. Returns what was forgotten, or None."""
    fs = facts()
    if not fs: return None
    if text is None: gone = fs[-1]
    else:
        want = _words(text)
        score = [(len(want & _words(f["text"])), i) for i, f in enumerate(fs)]
        best, i = max(score)
        if not best: return None
        gone = fs[i]
    fs.remove(gone); _save("memory.json", fs)
    return gone["text"]


def delete(i):
    """The settings page's delete button (by position in the list)."""
    fs = facts()
    if 0 <= i < len(fs): gone = fs.pop(i); _save("memory.json", fs); return gone["text"]


def edit(i, text):
    """The settings page's edit: new wording for one saved thing (empty = forget it)."""
    fs, text = facts(), text.strip()
    if not 0 <= i < len(fs): return
    if not text: return delete(i)
    fs[i]["text"] = text; fs[i]["date"] = str(datetime.date.today()); _save("memory.json", fs)


def wipe():
    _save("memory.json", []); set_profile(name=None)


# --- what they say -------------------------------------------------------------------------------
LEAD = r"^\s*(?:(?:hey|okay|ok|so|and|oh|alright|snora)[,.]?\s+)*(?:please\s+|can you\s+|could you\s+|i want you to\s+)?"
REMEMBER = re.compile(LEAD + r"(?:remember|don't forget|do not forget|note)(?:\s+that)?[:,]?\s+(?!when\b|what\b|how\b|if\b|the time\b)(.{3,})", re.I)
FORGET_ALL = re.compile(r"\b(?:forget everything|wipe (?:your|all your) memor(?:y|ies)|delete (?:all )?your memor(?:y|ies)|erase (?:your )?memor(?:y|ies))\b", re.I)
FORGET_LAST = re.compile(LEAD + r"forget (?:that|it|what i just said|the last thing)\W*$", re.I)
FORGET = re.compile(LEAD + r"forget (?:that |about |the )?(.{3,})", re.I)
NAME = re.compile(r"(?:^|[.!?,]\s*|\b(?:just|please|you can|you should)\s+)call me\s+([A-Za-z][\w'-]*)|\bmy name(?:'s| is)\s+([A-Za-z][\w'-]*)", re.I)
ASK_NAME = re.compile(r"\b(?:what(?:'s| is) my name|do you (?:know|remember) my name|who am i)\b", re.I)
ASK_SELF = re.compile(r"\b(?:what(?:'s| is| are| was| were)|who(?:'s| is| are)|where(?:'s| is| do| did)|when(?:'s| is| do| did)|which|how many|how old|do you (?:know|remember))\b[^.?!]*\b(?:my|mine|do i|did i|have i|am i)\b", re.I)
ASK_ME = re.compile(r"\b(?:my|me|i)\b.*\?|^\W*(?:do|did|what|who|which|how many|remember)\b.*\b(?:my|me|i)\b", re.I)
RECALL = re.compile(r"what (?:do|did) you (?:remember|know) about me|what have you (?:saved|remembered)|what(?:'s| is) in your memory|what do you remember", re.I)
YES = re.compile(r"^\W*(?:yes|yeah|yep|yup|sure|do it|go ahead|confirm(?:ed)?|i'm sure|i am sure)\b", re.I)
NOT_A_NAME = {"later", "back", "when", "if", "tomorrow", "tonight", "now", "again", "sometime", "up", "out", "that", "it"}

_pending = [None]                                       # "wipe" while waiting for a yes to "forget everything"


def handle(heard):
    """Run any memory command in what they said. Returns a note for her brain, or ''."""
    pending, _pending[0] = _pending[0], None
    if pending == "wipe":
        if YES.search(heard):
            wipe(); return "[Memory: you just wiped every saved memory, as they asked. Confirm it in a few words.]"
        return "[Memory: they didn't confirm, so nothing was wiped. Don't mention it unless they ask.]"
    off = level() == "off"
    if FORGET_ALL.search(heard):
        n = len(facts()) + bool(profile().get("name"))
        if off or not n: return "[Memory: there's nothing saved to forget. Say so briefly.]"
        _pending[0] = "wipe"
        return f"[Memory: they want you to forget everything you saved about them ({n} {'thing' if n == 1 else 'things'}). Ask them to say yes to confirm. Nothing is wiped yet.]"
    if FORGET_LAST.search(heard):
        gone = forget()
        return f'[Memory: you just forgot "{gone}". Confirm it in a few words.]' if gone else "[Memory: there's nothing saved to forget. Say so briefly.]"
    if (m := FORGET.search(heard)) and not REMEMBER.search(heard):
        gone = forget(m.group(1))
        return (f'[Memory: you just forgot "{gone}". Confirm it in a few words.]' if gone
                else "[Memory: nothing saved matches that, so nothing was forgotten. Say so briefly.]")
    notes = []
    if (m := NAME.search(heard)) and (name := (m.group(1) or m.group(2))).lower() not in NOT_A_NAME:
        name = name[0].upper() + name[1:]
        if off: notes.append(f"[Memory is off in settings, so you'll call them {name} only in this conversation.]")
        else: set_profile(name=name); notes.append(f"[Memory: from now on you call them {name}. Saved.]")
    if (m := REMEMBER.search(heard)):
        text = _clean(m.group(1))
        r = remember(text) if text else "empty"
        notes.append({"saved": f'[Memory: you just saved "{text}". Confirm it in a few words, without repeating it all back.]',
                      "off": "[Memory is off in settings, so you can't save anything. Tell them they can turn it on in settings.]",
                      "full": "[Memory: your memory is full, so that wasn't saved. Tell them to turn memory up in settings or ask you to forget something.]",
                      "empty": ""}[r])
    if ASK_NAME.search(heard) and not off:
        n = profile().get("name")
        notes.append(f"[Memory: their name is {n}. Just say it, naturally.]" if n else "[Memory: you don't know their name yet. Ask what to call them.]")
    if not off and not notes and ASK_ME.search(heard) and not RECALL.search(heard):   # "do you remember my dogs' names?"
        want = _words(heard) - {"remember", "know", "name", "names"}
        fs = [f for f in facts() if not says_nothing(f["text"])]
        hits = [f["text"] for f in fs if want & _words(f["text"])] or []
        if not hits and fs and len(fs) <= 5 and ASK_SELF.search(heard):      # asks about themselves in other words ("my dogs' names?"): show them all, but don't push them
            notes.append("[Memory: what you know about them: " + "; ".join(f'"{f["text"]}"' for f in fs)
                         + ". If none of these answers it, you don't know: say so, and don't bring these up.]")
        if hits: notes.append("[Memory: what you know about them: " + "; ".join(f'"{h}"' for h in hits[:5])
                              + ". If it answers their question, answer from it, naturally.]")
    if RECALL.search(heard):
        fs, p = facts(), profile()
        if off: notes.append("[Memory is off in settings, so you remember nothing between conversations. Say so.]")
        elif not fs and not p.get("name"): notes.append("[Memory: nothing is saved about them yet. Say so, and that they can say 'remember that...'.]")
        else: notes.append("[Memory: they want to know what you remember. Tell them everything listed below, warmly, in a few short sentences.]")
    return " ".join(n for n in notes if n)


def block(heard):
    """The part of her instructions about them: their name and the saved things that matter right now."""
    lvl = level()
    if lvl == "off": return ""
    p, fs = profile(), facts()
    keep, show = LEVELS[lvl]
    if RECALL.search(heard): pick = fs[-40:]            # going through the list: as much as fits
    elif len(fs) <= show: pick = fs
    else:                                               # too many to list: what they asked her to remember most recently
        want = _words(heard)                            # and the ones that match what they just said
        match = sorted(((len(want & _words(f["text"])), i) for i, f in enumerate(fs)), reverse=True)
        chosen = {i for s, i in match[:show // 2] if s}
        for i in sorted(range(len(fs)), key=lambda i: (fs[i].get("pinned", False), fs[i].get("uses", 0), i), reverse=True):
            if len(chosen) >= show: break
            chosen.add(i)
        pick = [fs[i] for i in sorted(chosen)]
        for i in chosen: fs[i]["uses"] = fs[i].get("uses", 0) + 1
        _save("memory.json", fs)
    lines = [f"{f['text']} ({f['date']})" for f in pick if not says_nothing(f["text"])]   # (a "no" saved by an older version is ignored)
    if not p.get("name") and not lines: return ""
    who = f"You're talking with {p['name']} (that's their name; you know it, so call them {p['name']}). " if p.get("name") else ""
    return ("\n\n" + who + ("What you know about them, in their own words ('I' there means them; true; use it only when it fits, don't recite it):\n"
            + "\n".join("- " + l for l in lines) if lines else "").rstrip())
