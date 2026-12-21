---
name: video-editing-current
description: Edit existing video footage, cut and join clips with FFmpeg, reframe a screen recording, sync captions or prepare a short demo. Use when timing, audio continuity and output verification matter.
license: MIT
metadata:
  source: affaan-m/ECC
  source-commit: c05b2d6614f62f6db0047669aa4eefb223d478f9
  revision-status: experimental-unbenchmarked
---

# Edit existing footage

Establish the target audience, length, delivery format and what must remain
visible or audible. If the user only needs a cut list, return that list.
For a render, keep originals read-only, use a fresh working directory and
reserve a new destination. Keep recordings, transcripts and metadata local
unless sharing them is authorized.

## Inspect before choosing cuts

Use a media probe or the editor's clip inspector. Identify the intended
picture and audio tracks, time bases, start offsets, rotation, pixel aspect,
frame cadence, color information, channel layout and captions. Check both
ends of a long recording for drift. A transcript can locate a sentence.
Listen to the boundary before approving a cut.

Build an ordered list of source, inclusive start, exclusive end, intended
tracks and reason for each selection. Include the time unit. Retain pauses
that carry meaning. Check that removing an interruption preserves the
speaker's qualifiers. For a demo, keep the setup, action and visible result.

## Assemble on one timeline

- For exact cuts, decode and trim. Stream copying can miss a boundary
  between keyframes. Use it only when the resulting boundaries are acceptable.
- Use presentation times for variable-rate footage. Align the streams to
  the same source clock before trimming. Reset each segment for joining
  without losing real offsets. If audio starts late, retain the gap.
- Match geometry, color, cadence and audio format before joining unlike
  clips. Choose explicitly whether missing audio needs silence. Preserve
  the edit list order even when filenames sort differently.
- Review framing at the widest and tightest shots. Prefer padding or a
  deliberate pan to clipping controls or captions. Retime subtitles after
  cuts and check line breaks at delivery size.
- Preview a difficult join first. Use proxies for speed only if they map
  back to the original timeline. Render from the originals.

See [a lossless FFmpeg exercise](references/cuts.md) for a checked example
with synchronized, constant-rate inputs.

## Verify the deliverable

Decode the result. Inspect the first and last frame, both sides of each
join and the audio around them. Check for clipped words, clicks, gaps,
drift and unintended tracks. Reconcile duration against the kept intervals
and any transitions. Check metadata, captions and screen content for private
details before delivery. Report the output and any checks still needed.
