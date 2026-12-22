"""Typed test of Snora's memory with the real brain, no voice or face: two conversations, with a restart between.
Run with SNORA_BRAIN, SNORA_MODEL and SNORA_DATA set (SNORA_DATA: a throwaway folder; it is wiped first)."""
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
shutil.rmtree(os.environ["SNORA_DATA"], ignore_errors=True)
import memory, parts

FIRST = ["Hi! Call me Sam.", "Remember that I have a dog named Rufus.", "Okay, remember I hate mushrooms.",
         "I'm thinking about making pizza tonight.", "Remember my birthday is May 3rd.", "Forget that.",
         "What do you remember about me?"]
SECOND = ["Hey, what's my name?", "What should I put on my pizza?", "What's my dog called?",
          "Do you know when my birthday is?", "What do you remember about me?", "Forget everything.", "Yes.",
          "What do you remember about me?"]

key = parts.brain_key()
for n, turns in enumerate([FIRST, SECOND], 1):
    print(f"===== conversation {n} ({parts.MODEL}) =====", flush=True)
    history = []
    for heard in turns:
        note = memory.handle(heard)
        said_ = heard + (" " + note if note else "")
        msgs = [{"role": "system", "content": parts.PERSONA + memory.block(heard)}, *history[-12:], {"role": "user", "content": said_}]
        answer = " ".join(parts.think(msgs, key))
        print(f"You:   {heard}\n" + (f"       {note}\n" if note else "") + f"Snora: {answer}\n", flush=True)
        history += [{"role": "user", "content": heard}, {"role": "assistant", "content": answer}]
print("saved at the end:", memory.profile(), memory.facts())
