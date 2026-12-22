"""Typed test of how she talks about what she knows (name, saved facts). SNORA_DATA = a throwaway folder (reset first)."""
import os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
shutil.rmtree(os.environ["SNORA_DATA"], ignore_errors=True)
import memory, parts, settings
memory.set_profile(name="Sam", onboarding="done"); memory.remember("I have two cats named Miso and Tofu")
settings.save(attitude="sassy", length="chatty")
SAID = ["Hey, do you remember my cats' names?", "It does. Do you remember my name?", "What do you remember about me?",
        "I'm trying to refine you so you don't repeat yourself.", "Who am I?", "Tell me a quick fact about cats."]
history, key = [], parts.brain_key()
for heard in SAID:
    note = memory.handle(heard)
    msgs = [{"role": "system", "content": parts.persona() + memory.block(heard)}, *history[-12:], {"role": "user", "content": heard + (" " + note if note else "")}]
    answer = " ".join(parts.think(msgs, key))
    history += [{"role": "user", "content": heard}, {"role": "assistant", "content": answer}]
    print(f"You:   {heard}\n" + (f"       {note}\n" if note else "") + f"Snora: {answer}\n", flush=True)
