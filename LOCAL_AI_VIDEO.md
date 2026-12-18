# Local AI Video Backends (Experimental)

This documents the planned local-GPU generation path for the Roblox Shorts project. It does not use paid video APIs or send generation jobs to a third-party video service. A compatible Windows PC must be online and registered as a GitHub self-hosted runner for hardware checks and, after a tested renderer is implemented, local generation.

## Selected models (Wan excluded)

The project is now testing **CogVideoX-2B as the sole candidate**. FramePack and Helios are not being installed as backups. This is a candidate selection, not a compatibility claim.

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

This hardware is at the minimum VRAM threshold for FramePack and Helios group offloading. The latest check showed about 6.0–6.4 GB available system RAM. The project now applies a conservative 8 GB available-RAM and 40 GB free-disk gate before installing any model; these are project safety thresholds, not official CogVideoX minimums. The current machine does not yet pass the RAM gate. CogVideoX-2B Diffusers is the only candidate under consideration. The current model card reports starting VRAM around 3.6 GB with TorchAO INT8 and 4 GB for Diffusers FP16, but explicitly says its memory tests were not performed on the user's exact hardware class. Another model-card revision documented a higher INT8 figure (7.8 GB), so the lower number must be treated as a best-case starting estimate, not a guarantee. INT8 also reduces inference speed. CogVideoX outputs 6-second clips at 8 FPS and 720x480; a 10–15 second finished short would likely need multiple generated clips plus editing. The project must measure real runtime and memory use on this PC before promising three finished videos per day. No model download or generation should start until the preflight passes. If the model runs out of memory or becomes unstable, mark it unavailable rather than silently switching to a paid service.

## Vertical framing constraint

CogVideoX-2B's official reference CLI sets its text-to-video output to 720 pixels wide by 480 pixels high and resets unsupported custom T2V dimensions to that default. The model card also says CogVideoX-2B does not support other resolutions. The existing Shorts pipeline converts footage to 1080x1920, so a simple center crop from 720x480 keeps only a 270-pixel-wide strip (37.5% of the generated frame width) and discards the rest. This is a significant composition risk, not a minor encoding detail.

- Keep the important character, face, and story prop inside the central 270-pixel crop-safe area when writing each test beat.
- Avoid relying on two characters standing far apart in the first sample. If two characters are used, stage them one behind the other or close together and verify both survive the vertical crop.
- The preview must be inspected after the actual FFmpeg vertical conversion, not only as the raw model output. Reject the backend if the crop removes the action or makes the story unreadable.
- Do not claim native portrait generation for CogVideoX-2B. The official reference CLI's dimensions and model-card limitation must be treated as the current constraint until a real tested alternative is established.

References: [official CogVideoX-2B model card](https://huggingface.co/zai-org/CogVideoX-2b) and [official CogVideo inference CLI](https://github.com/zai-org/CogVideo/blob/main/inference/cli_demo.py).

## Scene-count and clip-duration constraint

The current story planner requests 48 short shots per episode. CogVideoX-2B's documented output is a 6-second clip, so a naive one-generation-per-shot design would require up to 48 separate generations and produce far more footage than a short needs. The existing story prompt also asks for 12–18 spoken words per shot at roughly 3–4 seconds each, so the current 48-shot episode is approximately 144–192 seconds of material—not a 10–15 second acceptance sample. The short acceptance test therefore needs its own bounded 2–3-beat sample plan; do not pass the full production scene list into the test renderer. Do not connect the model by simply generating one full 6-second clip for every scene. The inference adapter must first define a small, bounded set of story beats for the target duration, preserve the canonical prompt and character continuity across those beats, and trim/assemble clips against the actual narration timing. The first acceptance test should be a deliberately small 10–15 second sample, not a full 48-shot episode. Measure generation time and peak VRAM/RAM before deciding whether three finished shorts per day are practical.

### First sample specification

- Generate a **separate three-beat micro-story**, not a shortened render of the 48-shot episode: (1) visual hook/problem, (2) one action that changes the situation, and (3) payoff/reveal.
- Keep the test to one location and one or two visually distinct characters. Use one shared character bible and the exact same fixed master-prompt prefix for all three beat prompts. The microstory prompt composer now rejects location changes between beats and appends explicit central-crop-safe framing guidance to each beat.
- Generate one documented six-second CogVideoX clip per beat (three inference calls maximum for the first test). Time each call separately.
- Narrate each beat for approximately 3–5 seconds, then trim the corresponding generated clip to that beat's narration duration. The assembled target is 9–15 seconds; do not assume the full six seconds from every generated clip must be retained.
- Validate that all three clips have playable video, useful non-empty frames, and consistent character appearance. Inspect the final 9:16 crop to confirm the central action and characters remain visible. Review the assembled story for understandable cause-and-effect and a clear payoff, not just technical success.
- Keep this test in an isolated preview path. It must not call upload_to_youtube, safe_runner publishing reservations, or any Shorts upload function.
- Record per-clip generation time, total wall-clock time, peak dedicated VRAM, peak system RAM, output duration, and any retries/OOM errors. Only repeated successful runs can support a daily-throughput estimate.

## Workflow and GPU-runner boundary

The current scheduled workflow runs on `ubuntu-24.04` GitHub-hosted compute and explicitly selects `RENDER_ENGINE=blender3d`. It does not run on the owner's RTX 3050 and cannot use that GPU. The scheduled workflow remains paused for publishing, but it can still spend hosted runner time rendering a Blender preview. Do not switch this workflow to a self-hosted runner or activate AI inference until the local diagnostic, isolated model install, and preview acceptance test have passed.

The hardware-check workflow is manual-only and targets the trusted Windows self-hosted runner. It is not available from the repository's normal Actions UI until its workflow definition reaches the default branch. Do not merge this draft PR merely to expose the diagnostic. For the first hardware check, use a read-only local PowerShell diagnostic or a separately reviewed trusted workflow path; never dispatch unreviewed pull-request code onto the personal runner.

## Automation design

- GitHub Actions remains the orchestration layer.
- The current diagnostic workflow targets a Windows self-hosted runner with labels `self-hosted`, `Windows`, and `X64`. It does not yet perform video generation. Standard GitHub-hosted runners do not provide the required local NVIDIA GPU.
- The runner is opt-in and should only be used for this repository's trusted workflows. Do not run untrusted pull-request code on a personal self-hosted runner.
- The hardware-check workflow only reports hardware and CUDA availability. It does not download models, generate videos, publish, or access YouTube credentials. The runner workflow must remain manual-only and must never run untrusted pull-request code.
- `scripts/check_local_ai_hardware.py` now reports available system RAM and a conservative CogVideoX preflight. It requires at least 8 GB available RAM and 40 GB free disk before model setup; this is a project safety gate, not a vendor requirement.
- FFmpeg remains responsible for stitching, audio, captions, and final vertical encoding.
- Publishing remains disabled: the scheduled publisher workflow now hard-codes `POSTING_PAUSED="true"` instead of allowing a repository variable to turn uploads back on, and the Shorts workflow hard-codes both `SKIP_UPLOAD="1"` and `POSTING_PAUSED="true"`. Keep these locks in place during development.

## Current implementation status

- The canonical prompt composer is now called by the story planner. Each generated plan must include a premise and a character bible; the bot adapts its existing shot fields into one shared-style prompt per scene and stores them as `scene_prompts`.
- These prompts are currently prepared data only. The production renderer does not consume them, and no local text-to-video inference adapter is connected.
- CogVideoX-2B is the sole candidate, but it has not completed a real generation test on the RTX 3050 and is not an active backend. No daily three-generation reliability claim is made until repeated local tests pass.
- The current production workflow still renders with Blender. Do not describe this branch as AI-video production-ready until that path is replaced and a sample passes the gates below.

## Acceptance gates before a model becomes active

1. Hardware diagnostic detects the RTX 3050 and reports CUDA availability.
2. Model installs in an isolated environment without changing the bot's existing dependencies.
3. A short sample completes without out-of-memory errors.
4. Output is a playable video with expected dimensions, duration, and non-empty frames.
5. A visual review confirms useful character consistency, motion, and scene composition after the 9:16 crop; the crop must not remove important characters or story action.
6. Only after those checks should the model be added to automatic fallback order.

No model is considered production-ready just because its package installs or its inference script exits successfully.

## Prompt-length compatibility blocker

The canonical fixed master prompt currently contains roughly 599 whitespace-separated words before any story-specific fields are appended. The official CogVideoX-2B model card lists a 226-token prompt limit. The exact token count must be measured with the model's own tokenizer, but the fixed prefix alone is clearly at high risk of exceeding that limit; if the model truncates input, later story actions and continuity instructions may be lost. This conflicts with the requirement to pass the complete, unchanged master prompt to every backend.

Do not silently truncate, summarize, or rewrite the canonical master prompt for CogVideoX. Before implementing or running inference, add a tokenizer-based preflight that measures the complete prompt and fails closed when it exceeds the supported limit. If it does, keep CogVideoX blocked unless a documented, tested approach can preserve the exact shared prompt and all story-specific instructions without truncation. Do not change the master prompt just to make this model fit.


### Tokenizer preflight implementation

- `scripts/cogvideox_prompt_preflight.py` now measures a prompt with a caller-supplied tokenizer, with special tokens enabled and truncation explicitly disabled.
- The default CogVideoX-2B limit is 226 tokens. Prompts over the limit raise an error before inference; the helper never clips or rewrites text.
- The helper does not install packages, download tokenizer/model files, or activate a backend. A future adapter must load the exact tokenizer for the selected model revision and run this check on the complete composed prompt before any GPU work.
- Unit tests use a fake tokenizer to verify the boundary and fail-closed behavior. They validate the guard logic, not the actual CogVideoX tokenizer count. The exact canonical prompt token count remains unmeasured until the official tokenizer is available locally.

### Final-video metadata validator

- `scripts/validate_short_video.py` validates FFprobe-style metadata without importing FFmpeg bindings or installing dependencies.
- It rejects missing video or audio streams, invalid dimensions, landscape output, non-finite durations, and durations outside the 9–15 second acceptance target.
- The helper is metadata-only: the eventual preview pipeline must still decode/sample frames and visually inspect the actual 9:16 crop to catch black frames, missing action, or clipped characters.
- Unit tests cover valid portrait output with audio, missing streams, invalid dimensions, landscape output, non-finite/out-of-range duration, and the exception helper. These tests do not claim that any AI-generated clip has passed visual acceptance.