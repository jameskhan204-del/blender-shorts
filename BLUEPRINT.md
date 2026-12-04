# V2 Cinema kit blueprint

The `kit/` package provides reusable Blender 4.2 / Cycles components for portrait animation. Build your own scene and call the APIs below explicitly; the kit does **not** infer a story or automatically apply acting/camera/SFX to arbitrary scripts.

## Requirements
Blender 4.2 with its bundled NumPy, `ffmpeg` on PATH for audio decoding and mixing, and a writable output directory. `kit/captions.py` consumes a separately prepared JSON word-timing file. The estimates in `liars_hiccups_timing.json` come from Whisper and are not guaranteed to be phoneme-accurate. Originals are preserved in `audio/liars_hiccups.mp3`.

## Character and performance
- `build_character(...)` returns `root`, `pelvis`, `head`, `arms`, `legs`, `faces`, and `look_tgt`. A DAMPED_TRACK constraint aims the head; `look_at(rig, position, f0, f1)` leads the body turn by three frames.
- `face_image(emotion, viseme=None, blink=False)` generates packed 512×512 RGBA decals. Emotions: `grin`, `happy`, `shout`, `angry`, `tired`, `shock`, `smug`, `blink`; mouths: `m_closed`, `m_small_o`, `m_wide_ah`, `m_teeth_ee`.
- `sync_speech(rig, path, start_s, end_s, fps=24)` decodes audio with ffmpeg and keys mouths from a per-frame RMS envelope. **Energy is not phoneme recognition**; a loud /m/ and a loud vowel cannot be distinguished. Inspect speech against audio and, for phonetic lip sync, supply a phoneme aligner. `auto_blink(rig, f0, f1, seed)` keys seeded three-frame blinks.
- `live_idle(rigs,f0,f1)` layers a smooth pelvis sway/breathing on top of other channels. `walk_to` / `run_to` couple the gait to distance and linearly countertranslate a planted sole along straight paths. The planted-foot test checks adjacent frames; turns, collision, terrain, changing object scale, and arbitrary interacting actions are **not** an IK or contact solver.
- `talk_gestures`, `react`, `hold_prop`, `throw_arc`, and `squash_stretch` provide basic acting/physics beats. The caller must assign beats, avoid channel/keyframe collisions, and position props.

## Cameras, lighting, and environment
- `cam_two_shot(a,b,f0,f1)`, `cam_ots(speaker,listener,f0,f1)`, `cam_low_angle(target,f0,f1)`, `cam_closeup_punch(target,f0,f1,punch_f=None)`, and `cam_chase(runner,chasers,f0,f1)` derive locations from subjects, search candidate offsets using evaluated-scene ray casts, and add a gentle dolly and drift. Two-person side selection is deterministic for the supplied subject order; keep that order for consistent dialogue axis. `shake(cam,f_hit,dur=10,amp=.08)` keys a decaying impact.
- These are **sampled heuristics**, not a proof of an unobstructed entire animation: the search checks start/middle/end, can fail in enclosed sets, and does not treat every prop or text graphic as a framing target. Run QA at extra frames and inspect the actual sequence, especially during cuts and large motion. Framing and UI safety are checked at the head, not every point of an animated body or title.
- `add_rim_light(target,energy,size)` supplies a soft area backlight; `cinema_compositor(scene)` adds fog glow and a mild ellipse vignette. `add_ambient_life(trees,clouds,f0,f1)` keys sway/drift on supplied object roots. Caller must gather trees/clouds and lights, and avoid keying the same channels twice.

## Sound and captions
- `SFXTrack().bed('day_town').bed('sunset_wind',20).add(6.5,'boing')` supplies deterministic noise ambience at -26 dBFS RMS and `whoosh`, `pop`, `boing`, `thud`, `step` cues. `.render(duration,wav)` produces mono PCM; `.mix_voice(voice,wav,out)` uses ffmpeg `amix` with a limiter. Manual listening and loudness checks remain necessary.
- `kit/captions.py:generate(timing_json,out)` generates three-word context captions with per-word cyan highlighting and a small pop, using existing word times. ASS events sit above the bottom 25% UI zone. Each word's spelling and timing should be reviewed; this is not a transcript generator.
- This scene's committed `audio/liars_hiccups_mixed.mp3` and `captions_liars_hiccups.ass` are used by `encode_liars_hiccups_full.py`. `captions.ass` is a matching compatibility copy. The original narration remains unchanged.

## Validation and workflow
- `validate_scene(scene,cam,rigs,check_frames)` prints PASS/WARN for sampled head-ray occlusions and safe-zone positions, root and foot ground checks, and camera/rig movement. Walking feet are permitted to lift in swing; it cannot validate untested frames, whole silhouettes, prop closeups, or perceptual acting. A shot without rigs is warned as requiring a separate prop check. Treat warnings as review items, not as a guarantee.
- `liars_hiccups_scene.py` builds 11 cut-timed scenes, adds the performance layers, relative cameras, SFX-synced cues, and a cardboard cutaway. Preview frames are rendered by GitHub Actions only. The full encoder uses 962 frames at 24 fps.
- Syntax check: `python3 -m py_compile kit/*.py liars_hiccups_scene.py`.
- Construction-only regression test (no render): `blender -b --python-exit-code 1 -P tests/test_cinema_engine.py`, with ffmpeg on PATH. Inspect the Actions preview sheet and a motion/audio review before approving a full render.
