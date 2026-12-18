# Local AI Video Backends (Experimental)

This documents the planned local-GPU generation path for the Roblox Shorts project. It does not use paid video APIs or send generation jobs to a third-party video service. A compatible Windows PC must be online and registered as a GitHub self-hosted runner for hardware checks and, after a tested renderer is implemented, local generation.

## Selected models (Wan excluded)

The experimental shortlist is:

1. **FramePack** — official project states RTX 30/40/50 series and at least 6 GB VRAM. It downloads more than 30 GB of model data. The 6 GB GPU figure is a minimum, not a guarantee of smooth operation. The official project notes that it is desktop software and does not provide a hosted generation service.
   - Official repository: https://github.com/lllyasviel/FramePack
2. **CogVideoX-2B** — open weights and scriptable Diffusers inference. The model card reports low-memory configurations from about 4 GB VRAM (and about 3.6 GB with INT8/TorchAO), but those figures rely on memory-saving options and are not a guarantee on every GPU. The official model card notes that its memory tests were not performed on the user's exact hardware.
   - Model card: https://huggingface.co/zai-org/CogVideoX-2b
   - Diffusers guide: https://huggingface.co/docs/diffusers/main/training/cogvideox
3. **Helios-Distilled** — official inference supports text-to-video and image-to-video. Its group-offloading example reports approximately 6 GB VRAM. This is an advanced 14B model and will be treated as experimental on an RTX 3050; generation speed and system-memory use must be measured before it is selected as a fallback.
   - Official repository: https://github.com/PKU-YuanGroup/Helios
   - Official low-VRAM example: https://github.com/PKU-YuanGroup/Helios-Page

## Known hardware

- NVIDIA GeForce RTX 3050
- 6 GB dedicated VRAM (about 5.6 GB free at the time of the check)
- 15.6 GB system RAM
- About 2.5 GB system RAM available after a restart and with the user's usual apps closed
- 93.4 GB free on the 512 GB NVMe SSD
- Windows page file: 11.5 GB allocated; about 436 MB in use at the time of the check

This hardware is at the minimum VRAM threshold for FramePack and Helios group offloading. Although 15.6 GB RAM is installed, only about 2.5 GB was available during the check, so system memory is a significant constraint for model loading and CPU offloading. Do not start a model download or generation until memory headroom has been rechecked and a safe installation plan is confirmed. Run models one at a time; do not load multiple backends concurrently. The first test should be a very short, low-resolution clip. If a model runs out of memory or becomes unstable, mark it unavailable rather than silently switching to a paid service.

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
