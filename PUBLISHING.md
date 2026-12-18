# Publishing safeguards

The scheduled story publisher is configured for **9:00 AM, 12:00 PM, and 9:00 PM**
in `America/New_York`. GitHub Actions applies the timezone's daylight-saving rules.

## Hard safeguards

- Maximum of **three successful story uploads per Eastern calendar day**. The code clamps
  the configured maximum to three; it cannot be raised through a workflow variable.
- A single Actions concurrency group prevents overlapping publisher runs.
- A persistent ledger records successful uploads and exact video hashes.
- The ledger is pushed to the default branch **before** an upload starts. If an upload's
  result is uncertain, its reservation remains pending and later runs stop rather than
  risking a duplicate.
- The video must pass FFprobe checks for video and audio streams, minimum resolution,
  duration, and non-trivial file size. The thumbnail must exist and be non-trivial.
- Duplicate normalized titles and identical video files are rejected.
- The scheduled workflow hard-codes `POSTING_PAUSED="true"`; changing a repository variable cannot resume uploads. Publishing stays locked until the workflow is deliberately changed and reviewed.
- API credentials stay in GitHub Actions Secrets, never in source files.
- The automatic clipper call is disabled in the story workflow. The separate
  `clip_video.yml` workflow remains available and is not counted as one of the
  three daily story uploads.

## Actions secrets

- `GEMINI_API_KEY` is required by the scheduled preview job to generate its story plan.
- YouTube credentials (`YT_CLIENT_ID`, `YT_CLIENT_SECRET`, and `YT_REFRESH_TOKEN`) are intentionally not passed to the hard-paused scheduled job. Do not expose them to that workflow unless publishing is explicitly approved and the workflow is deliberately redesigned and reviewed.
- `CF_ACCOUNT_ID`, `CF_API_TOKEN`, and `HF_TOKEN` are not used by the current Blender 3D path and are not passed to the scheduled job.

No secret is needed for the emergency pause. Publishing is currently hard-paused in `.github/workflows/main.yml`. Do not add or change a repository variable to resume it; any future publishing change must be deliberate, reviewed, and explicitly approved.

## Interrupted upload recovery

If a run stops after reserving an upload, the next run deliberately refuses to publish.
First inspect YouTube Studio and search for the pending title:

1. If the video exists, copy its YouTube video ID and run
   `python publish_guard.py --confirm-published VIDEO_ID`.
2. If it definitely does not exist, run
   `python publish_guard.py --confirm-not-published`.
3. Commit and push the updated `state/publish_ledger.json` before resuming.

Never clear a pending reservation without checking YouTube Studio. This is the duplicate
prevention mechanism for the case where a network failure happens after YouTube accepted
an upload.

## Current renderer status

The production path in `bot.py` now defaults to the procedural Blender 3D renderer. The
legacy 2D renderer remains available only when explicitly selected with `RENDER_ENGINE=2d`.
The production workflow installs Blender and sets the 3D environment explicitly. The
Blender preview workflow is separate from publishing and does not upload to YouTube.

The renderer now has pivot-based block-character movement, role-specific visual identities,
variable facing and camera angles, story-plan validation, configurable neural narration,
and low-volume background music mixing. It remains procedural 3D animation; hosted
AI text-to-video providers are not yet integrated into the production pipeline.

## Reliability note

GitHub documents that scheduled workflows run from the default branch and that public
repositories can have scheduled workflows automatically disabled after 60 days without
repository activity. Check the Actions tab periodically. GitHub also notes scheduled runs
can be delayed during periods of high load.
