# Sleep Exchange – reference-based Stage 1

Preview uses the original `Roblox_173848523.mp3`, MD5 `cecb7416ba41c3485d74b78c3b10a057`, measured by ffprobe as 47.255510 seconds. Frame count is `round(47.255510 * 24) = 1134`. The full workflow, if explicitly approved and run later, stream-copies this MP3; no retiming or trimming is applied. Run `render.yml` with `preview`, and await approval before `full`.

`references/hero.webp` and `references/faces.jpg` are the supplied source images. `make_reference_textures.py` extracts the 28 face drawings into transparent 512×512 textures, with their grid positions in `tex/face_manifest.txt`. The HERO_RIG is an interpreted procedural 3D recreation of the hero image, not an imported original rig. Expression images are switched at scheduled beats. Captions are approximate word-aligned transcription and need proofreading.

The specified time windows are followed even where they conflict with spoken narration. In particular, the narration says refund around 35.16–36.88 seconds and Mom waking around 39.8–41.7 seconds, before the requested 36.6–39.0 and 42.2–44.6 second visual windows. The still sheet alone cannot verify animation, physical contact, or audio sync. Treat this as a preview requiring creative review, not a completed quality gate.
