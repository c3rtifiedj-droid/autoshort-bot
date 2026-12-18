# Local AI Video Backends (Experimental)

This documents the planned local-GPU generation path for the Roblox Shorts project. It does not use paid video APIs or send generation jobs to a third-party video service. A compatible Windows PC must be online and registered as a GitHub self-hosted runner for hardware checks and, after a tested renderer is implemented, local generation.

## Previously screened candidates (Wan excluded)

The project has screened several possible paths, but **no local video model is currently approved**. CogVideoX-2B was the first candidate tested and is ruled out by the official tokenizer measurement. FramePack and Helios-Distilled remain unapproved for the automation/hardware reasons documented below. Wan remains excluded. Do not install or download any model until a candidate passes prompt, automation, license, and hardware checks.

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

The latest check showed about 6.0–6.4 GB available system RAM; the project requires 8 GB available RAM and 40 GB free disk before any model setup. The machine does not yet pass the RAM gate. CogVideoX-2B is now explicitly ruled out: its official tokenizer measures the unchanged fixed master prompt at 597 tokens, exceeding its 226-token limit by 371 tokens before story-specific content. Do not truncate or rewrite the prompt to fit. Other researched paths are also blocked: official AnimateDiff guidance reports about 13 GB VRAM; Stable Video Diffusion is image-to-video and its model card says it cannot be controlled through text; FreeVideo's MiniMax H3 implementation documents an 8 GB VRAM minimum, above this GPU's 6 GB; and MiniMax H3's current open-weight license excludes US downloads. These are independent blockers, not reasons to try an unverified install. No model download or generation should start until a candidate passes the prompt, license, RAM, disk, and VRAM checks. If no candidate passes, keep AI generation disabled rather than silently switching to a paid service.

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
- Keep the test to one location and one or two visually distinct characters. Use one shared character bible and the exact same fixed master-prompt prefix for all three beat prompts. The microstory prompt composer rejects location changes between beats and appends explicit central-crop-safe framing guidance to each beat.
- Do not assume a model's clip duration, resolution, or number of required inference calls. Record those limits from the selected model's official documentation before designing its adapter. The first test must remain small and bounded (three story beats maximum).
- Narrate each beat for approximately 3–5 seconds, then trim the corresponding generated footage to that beat's narration duration. The assembled target is 9–15 seconds; never discard or rewrite any part of the canonical master prompt to satisfy a model limit.
- Validate that every clip has playable video, useful non-empty frames, and consistent character appearance. Inspect the final 9:16 crop to confirm the central action and characters remain visible. Review the assembled story for understandable cause-and-effect and a clear payoff, not just technical success.
- Keep this test in an isolated preview path. It must not call upload_to_youtube, safe_runner publishing reservations, or any Shorts upload function.
- Record per-clip generation time, total wall-clock time, peak dedicated VRAM, peak system RAM, output duration, and any retries/OOM errors. Only repeated successful runs can support a daily-throughput estimate.

## Workflow and GPU-runner boundary

The current scheduled workflow runs on `ubuntu-24.04` GitHub-hosted compute and explicitly selects `RENDER_ENGINE=blender3d`. It does not run on the owner's RTX 3050 and cannot use that GPU. The scheduled workflow remains paused for publishing, but it can still spend hosted runner time rendering a Blender preview. Do not switch this workflow to a self-hosted runner or activate AI inference until the local diagnostic, isolated model install, and preview acceptance test have passed.

The hardware-check workflow is manual-only and targets the trusted Windows self-hosted runner. It is not available from the repository's normal Actions UI until its workflow definition reaches the default branch. Do not merge this draft PR merely to expose the diagnostic. For the first hardware check, use a read-only local PowerShell diagnostic or a separately reviewed trusted workflow path; never dispatch unreviewed pull-request code onto the personal runner.

## Automation design

- GitHub Actions remains the orchestration layer.
- The current diagnostic workflow targets a Windows self-hosted runner with labels `self-hosted`, `Windows`, and `X64`. It does not yet perform video generation. Standard GitHub-hosted runners do not provide the required local NVIDIA GPU.
- The runner is opt-in and should only be used for this repository's trusted workflows. Do not run untrusted pull-request code on a personal self-hosted runner.
- The hardware-check workflow only reports hardware and CUDA availability. Its headroom label means only that the read-only diagnostic had enough RAM/disk headroom; it does not approve a model, installation, or generation. It does not download models, generate videos, publish, or access YouTube credentials. The runner workflow must remain manual-only and must never run untrusted pull-request code.
- `scripts/check_local_ai_hardware.py` reports available system RAM and a conservative read-only hardware-headroom status. It requires at least 8 GB available RAM, 40 GB free disk, and NVIDIA driver tools to report `READ_ONLY_DIAGNOSTIC_READY`; this is a project safety threshold, not a vendor requirement, and does not approve any model setup.
- FFmpeg remains responsible for stitching, audio, captions, and final vertical encoding.
- Publishing remains disabled: the scheduled publisher workflow now hard-codes `POSTING_PAUSED="true"` instead of allowing a repository variable to turn uploads back on, and the Shorts workflow hard-codes both `SKIP_UPLOAD="1"` and `POSTING_PAUSED="true"`. Keep these locks in place during development.

## Current implementation status

- The canonical prompt composer is now called by the story planner. Each generated plan must include a premise and a character bible; the bot adapts its existing shot fields into one shared-style prompt per scene and stores them as `scene_prompts`.
- These prompts are currently prepared data only. The production renderer does not consume them, and no local text-to-video inference adapter is connected.
- CogVideoX-2B is not an active backend: it is blocked by the fixed-prompt token limit and has not completed a real generation test on the RTX 3050. FramePack and Helios-Distilled are also not approved. No local inference adapter is connected, and no daily three-generation reliability claim is made.
- The current production workflow still renders with Blender. Do not describe this branch as AI-video production-ready until that path is replaced and a sample passes the gates below.

## Acceptance gates before a model becomes active

1. Hardware diagnostic detects the RTX 3050 and reports CUDA availability.
2. Model installs in an isolated environment without changing the bot's existing dependencies.
3. A short sample completes without out-of-memory errors.
4. Output is a playable video with expected dimensions, duration, and non-empty frames.
5. A visual review confirms useful character consistency, motion, and scene composition after the 9:16 crop; the crop must not remove important characters or story action.
6. Only after those checks should the model be added to automatic fallback order.

No model is considered production-ready just because its package installs or its inference script exits successfully.

## Prompt-length compatibility result

The unchanged canonical fixed master prompt was measured with CogVideoX-2B's official T5 tokenizer in GitHub Actions. It is **597 tokens**, versus the model's **226-token limit**. That is 371 tokens over the limit before any episode or scene details are added. The official tokenizer also emitted its maximum-sequence-length warning. CogVideoX-2B is therefore incompatible with the required exact prompt. It is blocked; no inference adapter or model download should be added for it.

Do not silently truncate, summarize, split, or rewrite the canonical master prompt to make a model accept it. A future candidate must demonstrate that it accepts the entire unchanged master prompt plus story-specific instructions without losing content. If no candidate supports that, the AI backend remains blocked.

### Tokenizer preflight implementation

- `scripts/cogvideox_prompt_preflight.py` measures a prompt with a caller-supplied tokenizer, with special tokens enabled and truncation explicitly disabled.
- The default CogVideoX-2B limit is 226 tokens. Prompts over the limit raise an error before inference; the helper never clips or rewrites text.
- `scripts/measure_cogvideox_master_prompt.py` loads only the official tokenizer assets, not video model weights, and reports the canonical prompt token count.
- The GitHub Actions tokenizer check completed successfully and measured 597 tokens. The check reports model incompatibility without failing unrelated repository tests.
- Unit tests verify the fail-closed boundary behavior. The official tokenizer measurement is recorded above.

### Final-video metadata validator

- `scripts/validate_short_video.py` validates FFprobe-style metadata without importing FFmpeg bindings or installing dependencies.
- It rejects missing video or audio streams, invalid dimensions, landscape output, non-finite durations, and durations outside the 9–15 second acceptance target.
- The helper is metadata-only: the eventual preview pipeline must still decode/sample frames and visually inspect the actual 9:16 crop to catch black frames, missing action, or clipped characters.
- Unit tests cover valid portrait output with audio, missing streams, invalid dimensions, landscape output, non-finite/out-of-range duration, and the exception helper. These tests do not claim that any AI-generated clip has passed visual acceptance.

## Alternative backend screening (December 2026)

The following options were screened against the fixed prompt, 6 GB RTX 3050, 16 GB system RAM, free-only automation requirement, and US location. None is approved:

- **AnimateDiff:** the official project README says inference usually requires about 13 GB VRAM. This exceeds the available 6 GB. Do not select it for this PC.
- **Stable Video Diffusion:** the official model card describes image-to-video generation and explicitly says it cannot be controlled through text. It cannot directly consume the required story prompt as a text-to-video backend.
- **FreeVideo / MiniMax H3:** FreeVideo's project documentation says its low-memory path requires at least 8 GB VRAM and 16 GB RAM. The RTX 3050 has only 6 GB VRAM. Separately, MiniMax's current open-weight license excludes the United States from direct weight downloads. Do not attempt to download the local weights from the US.
- **Hosted MiniMax H3 / H3 Max:** fal's H3 Max browser tool advertises five free generations per day (five seconds each without an account); signing in adds five more daily Sandbox generations up to 15 seconds. However, its API is metered: published H3 Max rates are $0.05/second at 480p and $0.08/second at 768p. The free browser-tool allowance is not a free API allowance, so it does not meet this project's fully automated, no-cost requirement. Do not add an API integration or billing credentials.

Sources: [AnimateDiff official repository](https://github.com/guoyww/AnimateDiff), [Stable Video Diffusion model card](https://huggingface.co/stabilityai/stable-video-diffusion-img2vid-xt), [FreeVideo project](https://github.com/FlashML-org/FreeVideo), [MiniMax H3 deployment and license notes](https://design.minimax.io/h3).

**Decision:** No currently verified local AI video backend meets all requirements on this PC. Keep the AI backend inactive. Continue improving the prompt composer, validation, and isolated preview plumbing; do not install weights, pay for APIs, change the canonical prompt, or enable publishing as a workaround.

## Better non-AI renderer option: Roblox Studio capture

Blender is still selected because it is the only renderer currently wired into the unattended scheduled pipeline. It creates generic procedural block avatars and keyword-selected sets; it does not create actual Roblox Studio scenes or use an AI video model.

The strongest non-AI alternative to investigate is **Roblox Studio for scene construction and animation, with FFmpeg for final editing**. This better matches the target look because Studio uses Roblox rigs, parts, materials, and its own animation system. Roblox documents both a command-line `RunScript` task for executing Luau against a place and an Animation Editor for rig animation:
- [Roblox Studio command-line interface](https://create.roblox.com/docs/studio/cli)
- [Roblox Animation Editor](https://create.roblox.com/docs/animation/editor)

There is an important automation gap: Roblox's documented CLI supports opening places and running scripts, but does not document a headless MP4/video-render command. A Studio-to-video pipeline would therefore need a reliable desktop capture stage (for example, a locally installed screen recorder), then FFmpeg for trimming, narration, captions, and vertical output. This has not yet been tested on the Windows runner, so it is **a candidate to prototype, not a replacement already proven to work**. It may require Studio to remain open in an interactive Windows session, which is less reliable than a headless scheduled job.

### Recommendation

1. Do not keep searching for a full AI video model as the only route; the fixed prompt, 6 GB VRAM, available RAM, and free automation requirements currently conflict.
2. Keep the Blender path as a safe fallback while prototyping a Roblox Studio + desktop-capture preview on the Windows machine. Do not enable publishing or change the scheduled workflow yet.
3. Compare one identical three-beat story in both renderers. Judge character identity, acting, camera movement, scene coherence, crop, render time, and whether the capture can run unattended.
4. Switch only if the Studio prototype produces a valid 9:16 MP4 repeatedly and can run without manual intervention. If it cannot, improve the Blender rig and sets rather than replacing a working renderer with an unverified one.

A 2.5D still-image slideshow is not selected as the main replacement: it would be easier to render, but would risk the exact slideshow-like result the fixed master prompt rejects, and the project does not yet have a verified free image-generation API with dependable quotas and character continuity.


## Separate code-renderer experiment (December 2026)

A separate non-AI, code-based renderer is now being smoke-tested without changing production:

- Candidate: [yuzhang-zhong/roblox-style-video](https://github.com/yuzhang-zhong/roblox-style-video), pinned to tag `v1.15.0` and its MIT license.
- It renders blocky Roblox-inspired 3D scenes locally with Node.js 18+ and FFmpeg; no Roblox Studio, Blender, video-generation API key, or npm dependency install is required for its default renderer.
- The isolated workflow `.github/workflows/roblox-style-renderer-smoke.yml` first passed a bundled draft sample, then was upgraded to test the renderer's acting-rich subway sample at standard cinematic quality. It stores the result as a short-lived Actions artifact and is triggered by pushes to this feature branch or manually.
- This is a renderer smoke test only. It does not use our Gemini story planner, Edge TTS voiceovers, or 48-scene production plan. It does not alter the scheduled workflow, replace Blender, publish, or access YouTube credentials.
- The external project is a rendering engine/agent skill, not an AI video generator. Its README documents a local 3D animatic renderer and separately optional paid external video services. We are using only the free local renderer.
- The current production prompt and 48-scene story schema have not yet been adapted to its episode format. That integration is a later step only if the sample render passes and its visual quality is acceptable.
- First CI attempt rendered all 360 draft frames but exited with Node code 13 during FFmpeg finalization, so no artifact was produced. The smoke workflow now applies a narrowly scoped CI patch that removes FFmpeg's redundant output-duration cap (the renderer already supplies an exact, frame-count-bounded input) and disables optional GIF/publish-kit extras. This is a diagnostic workaround, not a change to the upstream renderer or production pipeline; the rerun must still complete and produce a playable MP4 before the candidate can pass.

The first smoke test must pass before any integration work. A successful sample render alone does not prove the existing story pipeline can be converted, that three daily production runs fit the free runner budget/time, or that the output meets the desired cinematic quality.


## Visual reference and animation-quality gate (December 2026)

The two user-provided reference videos have been inspected locally:

- The first is a creator-process explainer. Its visible formula emphasizes an impossible/strong premise, fast narration, and a new visual beat roughly every second. Treat this as guidance for storytelling/editing rhythm, not as the desired final animation style.
- The second is the visual target: stylized Roblox character drama with consistent cast designs, expressive face close-ups, readable character names/captions, warm detailed interiors, varied shot sizes, and purposeful scene changes. The target is an original story and original cast, not a recreation of the reference plot or characters.

The first renderer smoke artifact was technically valid (15 seconds, 720x1280, 24 fps), but its contact sheet showed limited acting and mostly static staging. It is a technical pass only, **not** a visual-quality pass.

The second isolated benchmark used the upstream `examples/subway-acting-versus-baseline/acting_rich_spec.json` at `standard` quality and `cinematic` style. Run #6 on commit `f181ddb48c7096d10e672c54dcca979d39c10ae8` completed and uploaded artifact `roblox-style-renderer-acting-rich-standard` (15 seconds, H.264/AAC, 1080x1920, 24 fps). This confirms the higher-resolution render path and audio stream work. The output does **not** meet the user's desired style: review of the actual MP4 shows repeated medium/full two-shots, mostly locked-off framing, limited pose variation, and modest visible acting. However, the benchmark spec itself explicitly asks for “two stiff Motor6D strides,” a “zero-telegraph 90-degree sit,” and locked-off cameras in later shots. It is therefore a valid rejection of this exact sample as a final style, but **not a fair test of the renderer's ability to produce natural, fluid acting**. Frame-to-frame pixel change confirms the video is not a frozen still, but cannot establish smooth or convincing animation. The next isolated benchmark must deliberately specify natural eased walking, turns, anticipation, gestures, reactions, follow-through, and moving camera coverage, then inspect the resulting MP4 at normal speed. No production adapter or renderer switch is authorized by this result. Judge actual output, not feature claims in the upstream README.

Acceptance review must inspect the actual MP4 and include:
- continuous motion at normal playback speed (not just attractive still frames);
- smooth eased body and camera movement without pose snapping, foot sliding, or unwanted jitter;
- clear anticipation, readable gestures, reactions, and follow-through;
- facial expression and gaze changes that match the story beat;
- consistent character appearance and clean staging without clipping or occlusion;
- purposeful close-ups, wide shots, and camera moves;
- readable captions and a coherent story with a hook, escalation, and payoff.

Do not claim "professional animation" based only on 24 fps metadata or a successful render. If the acting-rich sample still looks stiff, compare its motion at normal speed and inspect the renderer's animation curves/acting settings before integrating it. Keep production on Blender, keep the canonical story prompt unchanged, and keep publishing paused until a separate end-to-end story adapter and quality test pass.
