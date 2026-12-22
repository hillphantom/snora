"""Checks her two code guards without a brain: no filler openers, and no made-up looks without a camera picture.
  python guards_test.py [folder with brain test results: replays every saved answer through her sentence splitter]"""
import glob, json, os, sys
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
