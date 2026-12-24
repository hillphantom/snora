<div align="center">

# Snora

**A private AI you can talk to face to face. She runs entirely on your own computer.**

![Licence: MIT](https://img.shields.io/badge/licence-MIT-green)
![Status: beta](https://img.shields.io/badge/status-extreme%20beta-orange)
![Runs on: NVIDIA, 12 GB or more](https://img.shields.io/badge/runs%20on-NVIDIA%2C%2012%20GB%2B-76b900)
![Cloud: none](https://img.shields.io/badge/cloud-none-blue)

<img src="docs/images/snora-talking.gif" alt="Snora talking" width="440">

*Snora answering a question on an RTX 3060. No sound in this clip. Her face is AI-made: she isn't a real person.*

[Which card?](#is-your-graphics-card-big-enough) · [Install](#install-and-start) · [What gets installed](#what-gets-installed) · [Her brains, tested](MODELS.md) · [Problems?](#problems)

</div>

---

Snora is a talking avatar. You speak, she listens, thinks, and answers out loud with a lip-synced face, like a video call. Her brain, ears, voice and face all run on your own computer. Nothing you say or show her leaves it: no cloud, no account, no subscription.

- **Talks with you:** just speak. To cut in while she's talking, say **"Hold on"** and she stops.
- **Sees when you ask:** say "take a look" and she takes one picture with your webcam. The camera is off the rest of the time.
- **Remembers what you tell her to**, and forgets it when you say so.
- **Has an attitude you choose**, from gentle to savage.
- **Lets you swap her brain:** several AI models to pick from, [tested and compared](MODELS.md).

> ### ⚠️ Extreme beta
> This is an early release, and I'm still improving it. Snora is a one-man project, and I have a full-time job, so please be patient with fixes and updates. Expect rough edges and the odd strange answer. If something breaks, please [let me know](../../issues/new/choose).

## What she looks like

| Her window | Her settings |
|:---:|:---:|
| <img src="docs/images/snora-window.jpg" alt="Snora's window in the browser, with mute, volume, stop and settings buttons" width="420"> | <img src="docs/images/settings-snora.jpg" alt="Settings: attitude, answer length, face quality and conversation window" width="420"> |
| **What she remembers** | **Her brains** |
| <img src="docs/images/settings-memory.jpg" alt="Memory settings, with sample facts about a made-up user called Sam" width="420"> | <img src="docs/images/settings-models.jpg" alt="Model settings: the brain in use, and others to download" width="420"> |

## How she works

<img src="docs/images/how-she-works.svg" alt="You talk. Her ears turn it into text, her brain thinks of an answer, her voice speaks it, and her face moves along. She sees one webcam picture, only if you ask." width="1000">

Every step runs on your computer.

## Is your graphics card big enough?

Snora needs an **NVIDIA graphics card**. How well she runs depends on its memory (VRAM):

| Your card | What you get |
|---|---|
| **Under 12 GB** | Not supported. |
| **12 GB** (e.g. RTX 3060 12 GB) | **Works, but it's the bare minimum.** See the warning below. |
| **16 GB** (recommended) | Starts with a 7B-size brain, the safe fit. A 9B is an optional download, but it's tight on 16 GB. |
| **24 GB and up** | Starts with a 12B brain. An uncensored 12B, the best in my tests, is an optional download. |

**Which brain is good at what, and where is it weak?** See [what I found testing them](MODELS.md).

### 12 GB: please read this

12 GB is pushing it. Her face and voice take most of the card, so on 12 GB she runs on a 7B-size brain that's **packed smaller to fit**. In my own chat on an RTX 3060 she usually started talking 3 to 5 seconds after I stopped. But:

- there's **very little room to spare**: another program using the graphics card can make her slow or stutter;
- she **keeps less of the conversation and fewer memories in mind** than on a bigger card;
- her first answer after a start is slow, and so are answers about a camera picture.

**For the real experience, 16 GB or more is recommended.**

Already using Snora with the smaller Qwen 4B? She keeps it. To switch, download the Gemma 4 E4B "packed smaller" in Settings > Models.

To give her every bit of room on 12 GB:

- **Turn off the NVIDIA overlay:** NVIDIA app > Settings > Overlay > off. It holds about 1.3 GB of graphics memory.
- **Close other GPU-heavy programs:** games, other AI tools, video editors.
- Keep her browser tab to one window; the browser uses some graphics memory too.

> **16 GB and 32 GB cards haven't been tested yet, but should work.** I built and tested Snora on a 12 GB card. Bigger cards get a bigger brain automatically. I don't have a 16 GB card to test on: I believe the 9B fits, but to be safe, use the 7B. The regular 7B and the 12B brains have only had their full test on a 24 GB Intel card, not yet on NVIDIA with her face and voice. If you get Snora running (or it doesn't run), on any card, please [send a test report](../../issues/new/choose). It helps a lot.

## What you need

- An **NVIDIA graphics card** with **12 GB or more** (see above) and an up-to-date NVIDIA driver.
- **Docker:**
  - **Windows:** [Docker Desktop](https://www.docker.com/products/docker-desktop/) with WSL 2 (the default). This is the setup I tested. Restart your PC after installing it. If Docker won't start, see [Problems](#problems).
  - **Linux:** Docker with the [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html). It should work but hasn't been tested yet.
- **32 GB of RAM recommended.** On my 32 GB PC, Snora used about 13 GB. I haven't tested less, and 16 GB is probably not enough.
- **About 50 GB of free disk space:** the programs, plus her models, which download once.
- **A microphone.** A webcam is optional; she only uses it when you ask her to look.
- **Fast internet, for the first start only.** It downloads about 20 to 25 GB, because all her AI models run on your own computer. After that she works offline.

## Install and start

1. Get Snora: [download the ZIP](../../archive/refs/heads/main.zip) and unpack it, or:
   ```
   git clone https://github.com/hillphantom/snora.git
   ```
2. Open a terminal in the `snora/docker` folder and start her:
   ```
   docker compose up -d
   ```
3. **Wait for the first start, and please be patient: this is a big download** (see [how big, and how long](#how-big-is-the-download-and-how-long-does-it-take)). Leave it running until it's done. **Her page won't open until she's nearly ready**, so an empty page doesn't mean something is wrong. To watch her progress, once the command above has finished:
   ```
   docker compose logs -f face
   ```
   She's ready when it says **"She's listening."**
4. Open **http://127.0.0.1:47820** in your browser (Chrome or Edge recommended), click **Wake Snora**, and allow the microphone.
5. Say hello.

Later starts take a minute or two on my PC while she loads.

### How big is the download, and how long does it take?

Snora doesn't use anyone's cloud, so everything that makes her work has to be downloaded to your computer once: **about 20 to 25 GB**. Most of that is AI models and the programs that run them.

**Fast internet helps a lot.** My own first start took **20 minutes**, from the start command to "She's listening", on a 12 GB card with fast internet:

| Step | Time in my test |
|---|---|
| Download and set up the programs | 12 minutes |
| Download her voice and face models | 5 minutes |
| Download her brain, then get ready to talk | 3 minutes |

That was with the smaller Qwen 4B brain. Today's starting brains are 2 to 4 GB bigger, so expect a bit longer.

On slower internet, expect roughly this **for the download alone**, with setting up on top. These are calculated, not tested:

| Your internet | Download time |
|---|---|
| 100 Mbps | about 30 minutes |
| 50 Mbps | about an hour |
| 25 Mbps | about 2 hours |

You only do this once. After that she works offline, and nothing big is downloaded again unless you add another brain or update her.

> **Be patient with her first answer, too.** Each time Snora starts, her first reply or two are slower while she warms up. The same goes for the first answer after you switch her brain or change her conversation window in Settings. Once she's warmed up, she answers much faster.

## What gets installed

You install **Docker**. Everything else goes inside Docker, kept apart from the rest of your computer. Snora doesn't install any other programs on Windows or Linux itself.

| Part | What it is | What it does | Download |
|---|---|---|---|
| **Programs** | [Ollama](https://ollama.com), and [PyTorch](https://pytorch.org) with NVIDIA's CUDA | Run her AI models on your graphics card | about 8 to 9 GB |
| **Brain** | [Gemma 4](https://huggingface.co/unsloth/gemma-4-E4B-it-GGUF) by Google (other brains are optional) | Thinks of her answers, and looks at pictures when you ask | about 5 to 8 GB, depending on your card |
| **Face** | [MuseTalk](https://huggingface.co/TMElyralab/MuseTalk) and its helper models | Moves her lips to her voice | about 3.7 GB |
| **Voice** | [OmniVoice](https://huggingface.co/k2-fsa/OmniVoice) | Speaks her answers | about 3 GB |
| **Ears** | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (Whisper small.en, English) | Turns what you say into text | about 0.5 GB |
| **Snora herself** | The code in this repo | Ties it all together, and gives you her window | about 30 MB |

The downloads come from Docker Hub, Hugging Face, GitHub, Ollama and the usual Python and Linux package sites. Once unpacked, it all takes about 40 to 50 GB of disk space.

**Where your things are kept:** her memories and settings are in Docker, on your own computer. The last 10 things she heard are in `talk/out/heard`, and you can turn that off in Settings.

## Stop, update or remove her

Run these in the `snora/docker` folder:

| To... | Run |
|---|---|
| **Stop her** (keeps everything) | `docker compose stop` |
| **Start her again** | `docker compose up -d` |
| **Update her**, if you used `git clone` | `git pull`, then `docker compose up -d --build --force-recreate` |
| **Remove her completely**, with her models **and her memories of you** | `docker compose down --volumes --rmi all` |

The last one can't be undone. It leaves Docker itself installed; uninstall that like any other program if you don't need it.

## Meeting her

The first time you talk, she says hi and asks you a few quick questions: what to call you, how you like her (gentle to savage, short or chatty), and anything she should know about you. Say **"skip"** to skip it. You can run it again later from Settings.

## Talking with her

- **Just talk.** She answers out loud.
- **To interrupt her, say "Hold on".** She stops mid-sentence and waits for you. "Hang on", "wait", "stop" and "pause" work too. Just talking over her doesn't stop her: she listens for those words. You can also press STOP in her window, or `S`.
- **"Take a look"**: she takes one picture with your webcam and tells you what she sees. The camera is off the rest of the time.
- **Memory:** she only remembers what you tell her to:
  - "Remember that..." / "Call me..."
  - "Forget that" / "Forget everything"
  - "What do you remember about me?"
  
  Everything she remembers stays on your computer. You can view, edit, export or wipe it in Settings.

**Keys in her window:** `M` mute the mic · `S` stop her talking · `I` interruptions on/off · `F` full screen · `,` Settings

## Settings

Click the gear (or press `,`):

- **Snora:** attitude (gentle, friendly, cheeky, sassy, savage), answer length, face quality, and how much of the conversation she keeps in mind (with a recommended setting for your card).
- **Memory:** what she knows about you. Edit, add or delete anything.
- **Models:** her brains. Switch between them, download others, or remove ones you don't use. Brains I've tested with Snora are marked.
- **Camera and mic:** pick your devices, and choose whether she keeps the last 10 things she heard as sound files (`talk/out/heard`). That's for troubleshooting the mic, it's on by default, and the files never leave your computer.
- **Privacy:** export or forget everything.
- **General:** your card, the first-meeting setup, and uncensored brains (behind an 18+ confirmation).

## What's next

Snora is a work in progress. Coming up:

- **Your own avatar:** use your own face or character, or make a new one.
- **An installer for Intel cards.**
- **Testing more brains:** I'll keep trying other models as Snora gets refined, and add the ones that work well.
- **Smoother, higher-quality face** on bigger cards.
- **Automatic memory** (off by default) for the bigger brains.
- Clearer progress in her window during the first start.

## Problems?

- **Docker Desktop won't start (Windows):**
  - **Virtualization is off.** Docker needs it switched on in your PC's BIOS/UEFI settings (called *Intel VT-x* / *Intel Virtualization Technology*, or *AMD-V* / *SVM Mode*). It's on by default on most PCs. Check in Task Manager > Performance > CPU: it should say *Virtualization: Enabled*. If not, turn it on in the BIOS (your motherboard's manual says where).
  - **WSL is missing or out of date** (Docker says so). Open PowerShell **as administrator**, run `wsl --install` (or `wsl --update` if it's already there), then restart your PC.
- **She's slow or stutters on 12 GB:** turn off the NVIDIA overlay and close other GPU programs (see above).
- **She doesn't hear you:** check the mic in Settings > Camera and mic, and that the MIC button isn't muted.
- **The page won't open:** she's probably still installing or starting. The first time, that can take a while. Check `docker compose logs -f face`.
- **Anything else:** [open an issue](../../issues/new/choose). Please say which graphics card you have.

**Got it working?** Please tell me too, with a [test report](../../issues/new/choose): which card, and whether the download and the Docker containers ran. Reports of it working are just as useful as problems.

## Credits and licences

Snora's own code is under the [MIT licence](LICENSE).

She's built on these projects, each under its own licence. **Please check them before any commercial use:**

| Part | Project | Licence |
|---|---|---|
| Face | [MuseTalk](https://github.com/TMElyralab/MuseTalk) by Tencent Music Entertainment | Code MIT. Its authors ask you to check commercial use of the model weights |
| Voice | [OmniVoice](https://huggingface.co/k2-fsa/OmniVoice) by k2-fsa | Apache-2.0 |
| Ears | [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with OpenAI's Whisper models | MIT |
| Brain | [Ollama](https://ollama.com), running Gemma 4 and Qwen 3.5 models | Ollama is MIT. Each model has its own: see [where they come from](MODELS.md#where-they-come-from) |
| Her idle movement | Made with [LivePortrait](https://github.com/KwaiVGI/LivePortrait), which uses [InsightFace](https://github.com/deepinsight/insightface) models | InsightFace's models are for non-commercial research use |
