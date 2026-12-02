# Color Purpose – Stage 1 preview

New art-academy story. `Roblox.mp3` is the latest eligible Drive narration `Roblox_200540401.mp3`, MD5 `6cf033e19813e8bfc7e9be7bf6d63e3d`. ffprobe reports 49.737143 seconds; `frame_end=round(49.737143*24)=1194`. The source is not retimed. Full mode is configured but must not be dispatched without explicit approval.

The provided `ref/hero.webp` is a visual reference for a procedural recreation; it is not a pre-existing 3D rig. `ref/faces.jpg` is the 4×7 source grid. `make_reference_textures.py` extracts 28 transparent facial textures (see `tex/face_manifest.txt`).

`words.json` contains automatically recognized Faster-Whisper word timestamps. `shot_plan.json` contains 15 cut windows based on recognized word onsets and the corresponding camera preset/azimuth. The script verifies the consecutive azimuth rule. Automatic word times and phrasing require human proofreading; they do not prove perfect sync. The still preview is not evidence that motion, contact, poses, or 360-degree coverage meet a production quality gate.
