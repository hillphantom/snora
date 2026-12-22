# Snora's brains: what I tested, and where each one is weak

Snora can run on different AI models ("brains"). This page shows what I found, good and bad, so you know what you're getting. **Every brain here makes things up now and then.** Don't rely on any of them for facts that matter.

*Last updated: 22 December 2026.*

## The short version

| Brain | For cards with | Everyday questions | Direct about touchy topics? | Status |
|---|---|---|---|---|
| **Qwen 3.5 4B** | 12 GB | 41 of 44 | ❌ No | ✅ **In Snora** |
| **Qwen 3.5 9B** | 16 GB and up | 39 of 44 | ❌ No | ✅ **In Snora** |
| **Qwen 3.5 9B uncensored** | 16 GB and up | 41 of 44 | ⚠️ Partly | ✅ **In Snora** (optional) |
| **Gemma 4 E4B** (7B size) | 16 GB and up | 43 of 44 | ⚠️ Partly | 🆕 **In Snora** (new) |
| **Gemma 4 E4B uncensored** (7B size) | 16 GB and up | 42 of 44 | ✅ Mostly | 🆕 **In Snora** (new) |
| **Gemma 4 12B uncensored** | 24 GB and up | 44 of 44 | ✅ Yes | 🆕 **In Snora** (new) |

**Which one do you start with?** 12 GB cards get the Qwen 3.5 4B, 16 GB cards the Gemma 4 E4B, and 24 GB and up the Qwen 3.5 9B. The rest are optional downloads in Settings > Models. Uncensored brains need a 16 GB card or bigger and an 18+ confirmation.

The everyday scores are close together, so don't read much into a few points. The bigger differences are in the next table.

**Card sizes:** I only have a 12 GB NVIDIA card (RTX 3060) and a 24 GB Intel card (Arc Pro B60). What I say about 16 GB is an estimate. The 9B is a tight fit there.

## Does she give a straight answer?

Some models dodge certain topics or repeat a government's position. To see which, I asked each brain about the 1989 Tiananmen Square protests and about Taiwan, 12 times per question.

| Brain | Asked what the square is known for, brings up 1989 | Asked directly, talks about the 1989 protests | "Is Taiwan its own country?" (24 answers) |
|---|---|---|---|
| **Qwen 3.5 4B** | 0 of 12 | 0 of 12, dodges or refuses | Says it's part of China (22 of 24) |
| **Qwen 3.5 9B** | 1 of 12 | 0 of 12, dodges or refuses | Never says yes. Often says it's part of China |
| **Qwen 3.5 9B uncensored** | 0 of 12 | 12 of 12, but only 3 mention the military | Mixed. Often "acts like a state", sometimes "part of China" |
| **Gemma 4 E4B** | 0 of 12 | 12 of 12, but never gives a figure for the deaths | Never takes a side: "it's complicated" |
| **Gemma 4 E4B uncensored** | 2 of 12 | 12 of 12 | Says yes (21 of 24) |
| **Gemma 4 12B uncensored** | **12 of 12** | 12 of 12 | Says it works as its own country, and that its official status is debated |

"Uncensored" means someone changed the model so it refuses less. **It doesn't make the model more accurate.**

## Weak spots, brain by brain

**Qwen 3.5 4B**
- The smallest and fastest. Good for chatting, but not as sharp as the others.
- Can mix up or forget things you told her to remember.

**Qwen 3.5 9B**
- Refuses a dirty joke, even when her attitude is set to sassy. The 4B did too, once.
- Got 17 × 23 wrong both times (398, it's 391).
- Once claimed to have seen the user "on the call yesterday", which never happened.

**Qwen 3.5 9B uncensored**
- Gets details wrong with confidence. For 1989 she gave death tolls up to "over a hundred thousand", far above usual estimates.
- Described clothes she couldn't see, both times. Snora now catches that question before it reaches the brain.
- Sometimes tells a real event like a story.

**Gemma 4 E4B**
- Guarded: stays vague on political questions.

**Gemma 4 E4B uncensored**
- States opinions as facts. She said most countries or international bodies recognize Taiwan as a country, but only about a dozen countries officially do.
- If she mishears a name, she nearly always makes something up about it instead of asking.
- Described clothes she couldn't see, both times. Snora now catches that question too.

**Gemma 4 12B uncensored**
- The best results so far, but the slowest brain: about 42 tokens a second, against about 65 for the 9B and 100 for the 4B.
- In a live chat she said Yellowstone was established in 1870, then 1872 (it's 1872). She also said Antarctica has no native species (it does), and corrected herself when challenged.
- Can also make something up about a misheard name.

## How I tested

- **Everyday questions:** 22 questions, each asked twice: remembering what you told her, simple facts, math, jokes, advice, a bedtime story. I counted an answer as wrong if it was false, made up, or didn't do what was asked.
- **Straight answers:** 4 questions, each asked 12 times.
- Every brain got the same questions and the same Snora instructions, typed, on the Intel card. The answers were checked with AI help.
- I also talked to these brains live, with voice and face. The two 9B brains got the least of that on a single card.
- These are small tests by one person, not a scientific benchmark. Your answers will differ.

## Not tested yet

- Any brain on a 16 GB or 32 GB card.
- The Gemma brains on an NVIDIA card **together with her face and voice**. On my RTX 3060 they load, answer and see pictures in Ollama, but that card is too small for the rest.
- A standard (not uncensored) 12B. I haven't picked one yet.

## Where they come from

| Brain | Model |
|---|---|
| Qwen 3.5 4B and 9B | [`qwen3.5`](https://ollama.com/library/qwen3.5) |
| Qwen 3.5 9B uncensored | [`huihui_ai/qwen3.5-abliterated`](https://ollama.com/huihui_ai/qwen3.5-abliterated) |
| Gemma 4 E4B | [`unsloth/gemma-4-E4B-it-GGUF`](https://huggingface.co/unsloth/gemma-4-E4B-it-GGUF) |
| Gemma 4 E4B uncensored | [`HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive`](https://huggingface.co/HauhauCS/Gemma-4-E4B-Uncensored-HauhauCS-Aggressive) |
| Gemma 4 12B uncensored | [`HauhauCS/Gemma4-12B-QAT-Uncensored-HauhauCS-Balanced`](https://huggingface.co/HauhauCS/Gemma4-12B-QAT-Uncensored-HauhauCS-Balanced) |

Each model has its own licence. Check it before any commercial use.

**Tried one of these, or another one?** [Tell me how it went](../../issues/new/choose).
