"""Her first meeting with someone (about a minute, by voice, skippable with "skip"):
  1. she wakes up (nap joke), says who she is, asks what to call them
  2. how they like her: gentle / friendly / cheeky / sassy / savage, short or chatty  -> sets Settings
  3. anything they want her to know about them                                     -> saved as a memory
  4. tips: change anything by telling her or in Settings; "take a look" for the camera
The step is kept in profile.json ("onboarding": 0-3, "done"), so a restart carries on where it was.
handle(heard) returns a note for her brain (like memory.handle), or "" once setup is done."""
import re
import memory, settings

SKIP = re.compile(r"\b(skip|skip it|skip (?:the )?setup|not now|later|no thanks)\b", re.I)
NO = re.compile(r"^\W*(?:(?:oh|um+|uh+|well|so|hmm+|ah)\W+)*(?:no|nope|nah|not really|not (?:right )?now|nothing|i'm good|im good|no thanks|not today|maybe later|later|pass|skip)\b", re.I)
FILLER = re.compile(r"^\W*(?:(?:uh+|um+|er+|oh|well|so|hi|hey|hello|okay|ok|yeah|sure|alright)\b[\s,.!]*)+", re.I)
NAME_ONLY = re.compile(r"^\W*(?:(?:it's|its|i'm|im|i am|just|call me|you can call me|my name is|my name's)\s+)?([A-Za-z][\w'-]*)\W*(?:please)?\W*$", re.I)
ATTITUDE = [("savage", r"savage|brutal|roast|mean|harsh"), ("sassy", r"sassy|sass|attitude|snarky"),
            ("cheeky", r"cheeky|playful|tease|teasing|funny"), ("friendly", r"friendly|nice|upbeat|normal"),
            ("gentle", r"gentle|kind|soft|calm|sweet")]
LENGTH = [("short", r"short|brief|quick|to the point|few words"), ("chatty", r"chatty|long|talk more|detail|chat a lot|talkative"),
          ("normal", r"normal|medium|in between|either")]


def step():
    p = memory.profile()
    if "onboarding" not in p and p.get("name"): return "done"     # (someone she already knew before setup existed)
    return p.get("onboarding", 0)


def set_step(s): memory.set_profile(onboarding=s)


def reset(): memory.set_profile(onboarding=0)


def active(): return step() != "done"


def _pick(table, heard):
    for value, pat in table:
        if re.search(r"\b(?:" + pat + r")\b", heard, re.I): return value
    return None


def handle(heard):
    s = step()
    if s == "done": return ""
    if s and SKIP.search(heard):
        set_step("done")
        return "[Setup: they skipped the rest of setup. Say that's fine in a few words, and that they can change things any time in Settings.]"
    if s == 0:
        set_step(1)
        return ("[Setup, first meeting: you just woke up for the very first time. In two short sentences: a quick nap joke, "
                "that you're Snora and everything they say stays on their own computer. Then ask what you should call them. Nothing else.]")
    if s in (1, "1b"):
        m = memory.NAME.search(heard) or NAME_ONLY.search(FILLER.sub("", heard))
        name = m and next((g for g in m.groups() if g), None)
        if not name or name.lower() in memory.NOT_A_NAME | {"yes", "no", "hi", "hello", "hey", "okay", "ok", "sure"}:
            if s == 1:
                set_step("1b")
                return "[Setup: you didn't catch their name. Ask once more what you should call them, in a few words.]"
            set_step(2)                                        # second miss: carry on without a name
            return ("[Setup: you still didn't catch a name, so carry on without one (they can say 'call me ...' any time). "
                    "Then ask exactly this, word for word: 'How do you like me: gentle, friendly, cheeky, sassy or savage? And short answers, or chatty?']")
        name = name[0].upper() + name[1:]
        memory.set_profile(name=name); set_step(2)
        return (f"[Setup: their name is {name} (saved). Say hi to {name} in a few words, then ask exactly this, word for word: "
                "'How do you like me: gentle, friendly, cheeky, sassy or savage? And short answers, or chatty?']")
    if s == 2:
        att, ln = _pick(ATTITUDE, heard), _pick(LENGTH, heard)
        st = settings.load()
        settings.save(attitude=att or st["attitude"], length=ln or st["length"])
        set_step(3)
        st = settings.load()
        return (f"[Setup: you're now set to {st['attitude']} with {st['length']} answers (saved{'' if att or ln else ', they did not pick so you kept these'}). "
                "Answer from now on in that style. Confirm it in a few words, then ask exactly this, word for word: 'Anything you'd like me to know about you?']")
    if s == 3 and re.match(r"^\W*(?:yes|yeah|yep|sure|ok|okay|i do|there is)\W*$", heard, re.I):
        set_step("3b")                                     # just "yes": ask what it is
        return "[Setup: they said yes. Ask them to go ahead and tell you, in a few words.]"
    if s in (3, "3b"):
        set_step("done")
        tips = ("then tell them in two short sentences that they can change anything by telling you or in Settings, "
                "and to say 'take a look' whenever they want you to see something. Setup is finished.")
        if NO.search(heard) or len(heard.split()) < 3 or memory.says_nothing(heard):
            return "[Setup: they have nothing to add, so nothing was saved. Say that's fine in a few words, " + tips + "]"
        text = memory._clean(re.sub(r"^\W*(?:yes|yeah|sure|well|um|so)[,.]?\s+", "", heard, flags=re.I))
        r = memory.remember(text)
        saved = f'you saved "{text}"' if r == "saved" else "memory is off, so nothing was saved"
        return f"[Setup: {saved}. Confirm in a few words without repeating it all, " + tips + "]"
    return ""
