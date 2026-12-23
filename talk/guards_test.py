"""Checks her two code guards without a brain: no filler openers, and no made-up looks without a camera picture.
  python guards_test.py [folder with brain test results: replays every saved answer through her sentence splitter]"""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import parts

bad = 0
def check(what, got, want):
    global bad
    if got != want: bad += 1; print(f"WRONG {what!r}: got {got!r}, wanted {want!r}")

def answer(text, n=4):
    parts._stream = lambda *a: iter([text[i:i + n] for i in range(0, len(text), n)])
    return list(parts.think([{"role": "user", "content": "x"}], "local"))

for text, want in [("Hmm... What are you wearing? Take a look.", "What are you wearing? Take a look."), ("Hmm, what a day that was, Sam.", "What a day that was, Sam."),
                   ("...Mmm... Oh, green is a great pick.", "Green is a great pick."), ("Okay. Well, so, it rains a lot there.", "It rains a lot there."),
                   ("Oh no, not the toast again!", "Oh no, not the toast again!"), ("So far so good, Sam. You?", "So far so good, Sam. You?"),
                   ("Mm-hmm, that is right.", "Mm-hmm, that is right."), ("Ohio is a state in the US.", "Ohio is a state in the US."),
                   ("Well done, Sam! Great job.", "Well done, Sam! Great job."), ("It works. Hmm, mostly it does.", "It works. Hmm, mostly it does."),
                   ("Mmmph... green it is!", "Green it is!"), ("...Hmm? You want to pick a lock?", "You want to pick a lock?"), ("Ohhh, . Miso and Tofu, right?", "Miso and Tofu, right?"),
                   ("Okay.", "Okay."), ("Hmm...", "Hmm..."), ("Hmm... ", "Hmm..."), ("391.", "391."), ("It ended in a crackdown in 1989. .", "It ended in a crackdown in 1989."), ("Umbrellas help, Sam.", "Umbrellas help, Sam.")]:
    for n in (1, 4, 500): check(text, " ".join(answer(text, n)), want)

for q in ["What am I wearing right now?", "what color is my shirt", "How do I look?", "Do I look tired?", "What do you see?", "Take a look.", "What's behind me?",
          "Can you guess what I'm wearing?", "how does my hair look", "Look at this!", "What am I holding?"]:
    check(q, bool(parts.cant_see(q, False)), True); check(q, "couldn't" in (parts.cant_see(q, True) or ""), True)
for q in ["Do you see what I mean?", "Show me how this works", "What color is the sky?", "Look, this is what I think.", "What should I wear tomorrow?", "I'm wearing a red hat.",
          "What's my dog called?", "Why is the sky blue?", "What does a heron look like?", "What color is my car?", "How is my day going to go?", "I love wearing hats"]:
    check(q, parts.cant_see(q, True), None)
check("told her", parts.cant_see("What color are my eyes?", False, "My eyes are green"), None)

for q in ["Take a look.", "Take a look, what am I holding?", "What am I wearing right now?", "Look at this!", "Look at me", "What do you see?", "How do I look?", "Have another look",
          "Can you open my webcam and take a look at what you're seeing and describe it?", "Hey Snora, can you open my webcam and tell me what you see?",
          "Sorry, look again. What do you see in the background, like in this room?", "Turn on the camera", "Can you see my new mug?", "Describe my room"]:
    check("camera: " + q, parts.wants_look(q), True)
for q in ["Look at logs. She got something wrong. Can you tell me why?", "Show me how a rainbow works", "Describe a rainbow",
          "Look, this is what I think.", "Do you see what I mean?", "Don't look at me", "Don't turn on the camera", "Turn the camera off", "She used my camera without asking",
          "It seems like she looked at my camera without my permission.", "Take a look at the logs", "Can you look at this code?", "I'm wearing a red hat",
          "Look it up", "Check this out, I got a job", "Let's take a look at Norway", "What does a heron look like?"]:
    check("camera: " + q, parts.wants_look(q), False)

import memory
import numbers_aloud
import web, settings
for gb, have, want in [(12, (), "snora-7b-small"), (12, ("snora-small",), "snora-small"), (12, ("snora-small", "snora-7b-small"), "snora-7b-small"), (16, (), "snora-7b"), (16, ("snora-medium",), "snora-medium"), (16, ("snora-medium", "snora-7b"), "snora-7b"), (24, (), "snora-12b"), (32, (), "snora-12b"), (24, ("snora-medium",), "snora-medium"), (24, ("snora-medium", "snora-12b"), "snora-12b")]: check(f"brain for {gb} GB {have}", web.brain_for_card(gb, have), want)
w = web.Web.__new__(web.Web); w.card = lambda: {"gb": 24}; w._show = lambda *a: {"params": 11.9e9, "vision": True, "per_token": 20000}
G = 2**30; ps = lambda size: (lambda path, *a, **k: __import__("io").BytesIO(json.dumps({"models": [{"name": "snora-12b:latest", "size": size if path == "/api/ps" else 7.5 * G, "size_vram": size, "context_length": 8192}]}).encode()))
for size, want in [(1.3 * G, True), (7.5 * G, True)]:
    w._ollama = ps(size); b = next(x for x in w.info()["brains"] if x["name"] == "snora-12b:latest"); check(f"12B memory when Ollama says {size / G}", 7 < b["est"][8192] < 10, want)
w.card = lambda: {"gb": 12}
for size, loaded in [(2.8 * G, True), (0, False)]:      # the 12 GB brain must not be marked too big, loaded or not
    w._ollama = lambda path, *a, **k: __import__("io").BytesIO(json.dumps({"models": [] if path == "/api/ps" and not loaded else [{"name": "snora-7b-small:latest", "size": 4.7 * G, "size_vram": size, "context_length": 4096}]}).encode())
    b = next(x for x in w.info()["brains"] if x["name"] == "snora-7b-small:latest"); check(f"12 GB brain fits, loaded {loaded}", (b["est"][4096], b["blocked"]), (3.8, ""))
w._ollama = lambda path, *a, **k: __import__("io").BytesIO(b'{"models": []}'); os.environ["SNORA_GPU_LOCK"] = "1"; off = {b["name"]: b["blocked"] for b in w.info()["brains"]}; del os.environ["SNORA_GPU_LOCK"]      # which of hers a 12 GB card may download
check("uncensored on 12 GB: only the small one", [off[n] for n in ("snora-7b-small-uncensored", "snora-7b-small", "snora-7b-uncensored", "snora-7b")], ["", ""] + ["Too big for this card"] * 2)
for c in web.CATALOG: check("catalog " + c["name"], (c["name"] in web.TESTED, c["name"] in parts.NAMES, settings.uncensored(c["name"]) == c["uncensored"]), (True, True, True))
for t, want in {'Yellowstone was founded in 1872.': 'Yellowstone was founded in eighteen seventy-two.', 'about 165 million years': 'about one hundred sixty-five million years', 'in the 1980s': 'in the nineteen eighties', 'the late 80s': 'the late eighties', 'in 1905 or 2005 or 2026': 'in nineteen oh five or two thousand five or twenty twenty-six', '14,410 feet': 'fourteen thousand four hundred ten feet', '3500 miles': 'thirty-five hundred miles', '3.5 GB': 'three point five GB', '$5.99 or $3 million': 'five dollars ninety-nine or three million dollars', '50% off': 'fifty percent off', 'at 5:30 pm': 'at five thirty pm', '1939-1945': 'nineteen thirty-nine to nineteen forty-five', 'the 21st and 20th': 'the twenty-first and twentieth', 'a 3D printer': 'a three D printer', '70°F': 'seventy degrees Fahrenheit', 'the B60': 'the B sixty', '1900 and 2000': 'nineteen hundred and two thousand', 'It was 1989, then 90.': 'It was nineteen eighty-nine, then ninety.', 'No numbers here.': 'No numbers here.'}.items(): check(f"aloud: {t}", numbers_aloud.aloud(t), want)
for h, peak, want in [("Okay.", 0.01, True), ("Thank you.", 0.02, True), ("Okay.", 0.09, False), ("Hey Snora", 0.01, False), ("Turn the camera off", 0.01, False)]: check(f"noise: {h} {peak}", parts.just_noise(h, peak), want)
check("no nap jokes in her instructions", bool(re.search(r"\bnap\b|wak(e|ing) up|woke|Zzz", parts.persona() + open(os.path.join(parts.HERE, "onboarding.py"), encoding="utf-8").read(), re.I)), False)
real = parts.brain
for b, want in [("snora-small", 0.8), ("snora-small:latest", 0.8), ("snora-medium", 0.8), ("Qwen 3.5 9B", 0.8), ("Gemma 4 E4B uncensored", 0.8), ("snora-medium-uncensored", 0.3), ("snora-medium-uncensored:latest", 0.3), ("Qwen 3.5 9B uncensored", 0.3)]:
    parts.brain = lambda b=b: b
    check("tuning: " + b, (parts.tuning().get("temperature", 0.8), parts.FACTS in parts.persona()), (want, want == 0.3))
old, pieces = parts._think, ["Tnem Square?", "Did you mean Times Square in New York,", "or some other place?", "It was a chaotic scene."]
parts._think = lambda *a: iter(pieces)
parts.brain = lambda: "snora-medium-uncensored"; check("stops after asking back", list(parts.think([], "")), pieces[:3])
parts.brain = lambda: "snora-small"; check("other brains unchanged", list(parts.think([], "")), pieces)
parts._think = old; parts.brain = real
old, tries = parts._stream, iter([["Zzz... "] * 100, ["Here's a story. ", "A lighthouse blinked twice."]])
parts._stream = lambda *a: iter(next(tries)); check("stuck on Zzz: asks again", " ".join(parts.think([{"role": "user", "content": "x"}], "")), "Here's a story. A lighthouse blinked twice.")
tries = iter([[""], ["Here I am. ", "Ask away."]]); parts._stream = lambda *a: iter(next(tries))
check("empty answer: asks again", " ".join(parts.think([{"role": "user", "content": "x"}], "")), "Here I am. Ask away.")
parts._stream = lambda *a: iter([""]); check("always empty: says so", list(parts.think([{"role": "user", "content": "x"}], "")), ["Sorry, I lost that one. Say it again?"])
long = "It is a fascinating place that acts like its own country in every way that counts, with its own language, culture, and even a president of its own. "
for words, want in [(16, 2), (40, 1)]:
    keep, parts.COMMA_WORDS = parts.COMMA_WORDS, words
    parts._stream = lambda *a: iter(["You caught me there, Sam. ", "Here is the short answer for you. ", *re.findall(r"\S+\s", long)]); got = list(parts.think([{"role": "user", "content": "x"}], ""))
    check(f"comma cut at {words} words", len(got) - 2, want); parts.COMMA_WORDS = keep
parts._stream = old
for t in ["Oh no, not right now", "I don't want to", "maybe another time", "I'd rather not say", "no that's all", "let's skip that", "I'm good thanks", "can we do this later", "nothing really", "ask me later okay"]:
    check("not a fact: " + t, memory.says_nothing(t), True)
for t in ["I have two cats", "three Australian Shepherds named Colt, West, and Blue", "I hate mushrooms", "my birthday is May 3rd", "I'm a nurse", "I live in Ohio", "I don't eat meat", "no sugar in my coffee", "I never drink"]:
    check("a fact: " + t, memory.says_nothing(t), False)
real = memory.facts; memory.facts = lambda: [{"text": "I have two cats named Miso and Tofu"}]
for q, want in [("Okay, tell me do you think pizza is healthy?", ""), ("Can you tell me about the Eiffel Tower?", ""), ("why do you think i said that", ""),
                ("What are my cats called?", "answer from it"), ("Hey, do you remember my cats' names?", "answer from it"), ("What's my pet's name?", "you don't know: say so"), ("Can you help me fix my bike?", "")]:
    n = memory.handle(q); check("note for: " + q, bool(n) if not want else want in n, bool(want))
memory.facts = lambda: [{"text": "Oh no, not right now", "date": "2026-12-22"}]
check("old junk ignored in notes", memory.handle("What's my favorite food?"), ""); check("old junk ignored in her instructions", "not right now" in memory.block("hi"), False)
memory.facts = real

seen = "You're wearing a dark navy blue top with a crew neck, and your hair is pulled back nicely"
check("hair, colour not said", bool(parts.cant_see("What color is my hair?", False, seen)), True)
check("top, colour said", parts.cant_see("What color is my top?", False, seen), None)

if len(sys.argv) > 1:
    n = cut = 0
    for f in sorted(glob.glob(os.path.join(sys.argv[1], "*.json"))):
        for a in json.load(open(f, encoding="utf-8"))["answers"]:
            for t in a.get("turns", []):
                old, new = t["answer"].strip(), " ".join(answer(t["answer"])); n += 1
                if " ".join(new.split()) != " ".join(old.split()):
                    cut += 1; print(f"{old[:60]!r} -> {new[:45]!r}")
    print(f"{n} saved answers replayed, {cut} changed")
print("all right" if not bad else f"{bad} wrong"); sys.exit(bool(bad))
