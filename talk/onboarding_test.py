"""Typed test of her first meeting (setup), with her real brain. Run with SNORA_DATA = a throwaway folder (wiped first)."""
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
shutil.rmtree(os.environ["SNORA_DATA"], ignore_errors=True)
import memory, onboarding, parts, settings

SAID = sys.argv[1:] or ["Hello?", "Uh, it's Sam.", "Cheeky, and keep it short.", "I have a cat called Miso and I work nights.",
                        "What do you remember about me?"]
history, key = [], parts.brain_key()
for heard in SAID:
    note = onboarding.handle(heard) if onboarding.active() else ""
    if not note: note = memory.handle(heard)
    said_ = heard + (" " + note if note else "")
    msgs = [{"role": "system", "content": parts.persona() + memory.block(heard)}, *history[-12:], {"role": "user", "content": said_}]
    answer = " ".join(parts.think(msgs, key))
    history += [{"role": "user", "content": heard}, {"role": "assistant", "content": answer}]
    print(f"You:   {heard}\n" + (f"       {note}\n" if note else "") + f"Snora: {answer}\n", flush=True)
print("saved:", memory.profile(), memory.facts(), settings.load(), sep="\n  ")
