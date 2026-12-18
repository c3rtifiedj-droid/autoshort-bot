# Local AI Video Backends (Experimental)

This documents the planned local-GPU generation path for the Roblox Shorts project. It does not use paid video APIs or send generation jobs to a third-party video service. A compatible Windows PC must be online and registered as a GitHub self-hosted runner for hardware checks and, after a tested renderer is implemented, local generation.

## Selected models (Wan excluded)

The experimental shortlist is:

1. **FramePack** — official project states RTX 30/40/50 series and at least 6 GB VRAM. It downloads more than 30 GB of model data. The 6 GB GPU figure is a minimum, not a guarantee of smooth operation. The official project notes that it is desktop software and does not provide a hosted generation service.
   - Official repository: https://github.com/lllyasviel/FramePack
2. **CogVideoX-2B** — open weights and scriptable Diffusers inference. The model card reports low-memory configurations from about 4 GB VRAM (and about 3.6 GB with INT8/TorchAO), but those figures rely on memory-saving options and are not a guarantee on every GPU. The official model card notes that its memory tests were not performed on the user's exact hardware.
   - Model card: https://huggingface.co/zai-org/CogVideoX-2b
   - Diffusers guide: https://huggingface.co/docs/diffusers/main/training/cogvideox
3. **Helios-Distilled** — official inference supports text-to-video and image-to-video, but the documented Diffusers group-offloading example is for a 14B Helios model and reports approximately 6 GB VRAM. That is the full capacity of this RTX 3050, with only about 5.6 GB free at the earlier check, so there is no safe VRAM margin. CPU group-offloading would also add substantial system-memory pressure; the official docs do not establish that this 16 GB PC can run it. **Not selected for this PC's first test.**
   - Official repository: https://github.com/PKU-YuanGroup/Helios
   - Diffusers memory example: https://huggingface.co/docs/diffusers/api/pipelines/helios

## Known hardware

- NVIDIA GeForce RTX 3050
- 6 GB dedicated VRAM (about 5.6 GB free at the time of the check)
- 15.6 GB system RAM
- About 6.0–6.4 GB system RAM available after closing background apps (latest Windows check; this fluctuates)
- 93.4 GB free on the 512 GB NVMe SSD
- Windows page file: 11.5 GB allocated; about 436 MB in use at the time of the check

This hardware is at the minimum VRAM threshold for FramePack and Helios group offloading. The latest check showed about 6.0–6.4 GB available system RAM, but this remains a limited headroom for loading/offloading large models. FramePack requires at least 6 GB GPU memory and downloads more than 30 GB of model files; the 6 GB figure is a minimum, not proof of compatibility. Helios group offloading reports about 6 GB VRAM for a 14B model, leaving no practical VRAM margin on this 6 GB RTX 3050. Do not install either one as the first test. CogVideoX-2B Diffusers INT8 is the leading candidate for a cautious test: its model card lists starting VRAM around 3.6 GB with TorchAO INT8 and 4 GB for Diffusers FP16, but explicitly warns its memory measurements were not tested on this user's class of device. Its listed generation format is 6 seconds at 8 FPS and 720x480. The first test must remain isolated, short, and low-risk; verify exact disk footprint and dependency compatibility before downloading. Run only one backend at a time. If a model runs out of memory or becomes unstable, mark it unavailable rather than silently switching to a paid service.

## Automation design

- GitHub Actions remains the orchestration layer.
- The current diagnostic workflow targets a Windows self-hosted runner with labels `self-hosted`, `Windows`, and `X64`. It does not yet perform video generation. Standard GitHub-hosted runners do not provide the required local NVIDIA GPU.
- The runner is opt-in and should only be used for this repository's trusted workflows. Do not run untrusted pull-request code on a personal self-hosted runner.
- The hardware-check workflow only reports hardware and CUDA availability. It does not download models, generate videos, publish, or access YouTube credentials. The runner workflow must remain manual-only and must never run untrusted pull-request code.
- FFmpeg remains responsible for stitching, audio, captions, and final vertical encoding.
- Publishing remains disabled. Keep `POSTING_PAUSED=true`.

## Current implementation status

- The canonical prompt composer is now called by the story planner. Each generated plan must include a premise and a character bible; the bot adapts its existing shot fields into one shared-style prompt per scene and stores them as `scene_prompts`.
- These prompts are currently prepared data only. The production renderer does not consume them, and no local text-to-video inference adapter is connected.
- No selected model has completed a real generation test on the RTX 3050. None is an active backend or automatic fallback.
- The current production workflow still renders with Blender. Do not describe this branch as AI-video production-ready until that path is replaced and a sample passes the gates below.

## Acceptance gates before a model becomes active

1. Hardware diagnostic detects the RTX 3050 and reports CUDA availability.
2. Model installs in an isolated environment without changing the bot's existing dependencies.
3. A short sample completes without out-of-memory errors.
4. Output is a playable video with expected dimensions, duration, and non-empty frames.
5. A visual review confirms useful character consistency, motion, and scene composition.
6. Only after those checks should the model be added to automatic fallback order.

No model is considered production-ready just because its package installs or its inference script exits successfully.
