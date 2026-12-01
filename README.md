# The One Dollar Royal Dish — Rooftop Short

Config-driven Blender 4.2.3 rooftop kitchen short with an armature-rigged young chef, billionaire critic, and two laughing guests. Cycles **CPU**, **8 samples**, **OpenImageDenoise**, AgX High Contrast, exposure **-0.35**, persistent data, 540x960 render then 720x1280 upscale. No GPU rendering or external scene assets.

## Approval-first workflow

1. Dispatch **Blender Studio Render** with `render_mode: preview`.
2. Download **Blender-Output-preview**, inspect `preview_sheet.jpg`, and approve it.
3. Only after approval, dispatch a **separate** workflow with `render_mode: full`.
4. Download **Blender-Output-full/final_short.mp4**.

There is no automatic transition from preview to full. Full mode renders **595 frames at 24fps** (24.791667s) across a 4-way GitHub Actions matrix (chunks 1-153, 154-306, 307-459, 460-595), then merges, upscales to 720x1280 with Lanczos, burns bold upper-third white/yellow one-word captions, and mixes the supplied voiceover.

## Files and customization

- `Roblox.mp3`: the original, unchanged Drive download (capital R), measured at **25.417063s**.
- `story_config.json`: set colors, extra primitive props, actors/costumes, 15 camera cuts and push-ins, expressions, poses, object paths, directed speakers, word timestamps, and six audio beat mappings.
- `blender_studio.py`: deterministic frame evaluator. Both preview and full use exactly the same camera/animation logic; all cameras use TRACK_TO constraints.
- `captions.srt`: 63 one-word entries, derived from faster-whisper base.en timestamps, retimed within each user-directed story beat. Word-level ASR timings are approximate, not phoneme forced alignment. Highlighted words use SRT font tags.
- `compose_video.py`: standard-library helper to validate audio, pitch-preservingly retime the six spoken sections, convert SRT into resolution-safe ASS subtitles, and encode H.264/AAC MP4 with FFmpeg. The original MP3 is never overwritten.

To change the story, edit the config and SRT together and replace the audio. Update source duration, audio beat source ranges, target ranges, words/speaker IDs, frame count, preview frames, and cut frame ranges. Built-in poses: `idle`, `laugh`, `push`, `sniff`, `bite`, `beg`, `present`. Expressions: `neutral`, `smug`, `angry`, `shock`. Extra prop primitives: `box` and `sphere`. New settings or prop types require extending the builder; this is not an unrestricted text-to-scene model. Audio-duration mismatches fail validation instead of silently producing unsynced captions.

## Story beats

| Time | Action |
|---|---|
| 0–4s | Rooftop establishing/push-in, cheap wooden bowl, smug laughing critic |
| 4–7s | Angry critic shoves bowl across marble counter |
| 7–10s | Golden noodles and steam; critic sniffs |
| 10–14s | Tiny bite, then eyebrows/mouth switch to shock at exactly 12s |
| 14–20s | Lost royal dish, calm chef; explicit mid-beat cut at 17s |
| 20–24.792s | Golden fork drop, critic begs, chef smirks |

The bowl starts at +0.28m X. Chopsticks lie low across the bowl, away from face silhouettes. The falling fork lands in the foreground, with +0.3m lateral clearance built into its directed path.

## Local commands

```sh
python3 compose_video.py --validate-only
blender -b --python-exit-code 1 -P blender_studio.py -- preview
montage build/shot_*.png -tile 3x2 -geometry 360x640+8+8 -background '#111111' build/preview_sheet.jpg
# Only after preview approval:
blender -b --python-exit-code 1 -P blender_studio.py -- full
python3 compose_video.py
```

## Timing and live progress

Preview renders 18 key frames and builds `build/preview_sheet.jpg` as a 3x6 storyboard contact sheet with timestamp + spoken caption word on each panel. It also produces `build/timing.json` with measured mean seconds per frame and an estimated 595-frame render time. A six-frame average is only an estimate; later shots, runner load, setup, and encoding can change the total. The job allows up to six hours, the hosted-runner limit.

Full rendering prints `Frame X / 595 (% complete) | ETA ...` after each completed frame and writes `build/progress.json`. With GitHub Actions credentials it updates a **Live frame progress** Check Run after every frame, linked to the workflow run. This supports exact completed-frame queries even when GitHub does not expose downloadable in-progress job logs. ETA is estimated from the measured mean, not guaranteed. Progress checks can lag while a frame is rendering or a network request is pending. A completed frame check means rendering finished; encoding/upload completion is tracked by the workflow itself.

Blender is downloaded from the official release CDN and cached at `/tmp/blender`. Snap is never used.
