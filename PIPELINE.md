# Moving animation pipeline

The `animatic` dispatch selects `scene=proof` (default) or `scene=sunnybrook` and runs 20 forced-CPU Blender jobs at 2 Cycles samples, OIDN, 360×640. Sunnybrook renders alternate timeline frames directly. The 10-second proof additionally renders all 240 original timeline frames so `proof_test.mp4` has genuine 24 fps motion; the separate `animatic.mp4` selects every other frame and is 12 fps. The proof includes the first ten seconds of `Roblox.mp3`; its character mouth uses RMS-driven animation only during frames 70–110, not phoneme recognition. Full mode continues to render Sunnybrook at 720×1280, 24 fps and 4 samples.

Assets are individually sourced Kenney CC0 GLBs; see `assets/README.md`. `load_glb` fails on missing/invalid/meshless assets and grounds imported mesh bounds. `isolate_shot_collections` must be called after all shot-local objects are added; it keys object render visibility and uses a frame handler for the collection switch because Blender 4.2 does not support keyframing Collection.hide_render. `assert_motion_alive` checks explicitly declared movement commands using five evaluated samples each; it is not a mesh collision detector or proof of visual storytelling, and undeclared movement is not checked. The proof asserts its registered motions and isolation before render. Sunnybrook remains a legacy scene and does not yet register commands with this motion checker.

No runtime guarantee is possible on shared runners. Use Actions timestamps for actual elapsed time. A moving draft is not a substitute for reviewing final lighting, occlusion, or lip sync.

### Silent proof v2

`proof_scene.py --mode animatic` evaluates the 240-frame timeline at frames
1, 3, …, 239 and writes 120 PNGs (360×640, 12 fps); full mode uses 240
frames at 720×1280, 24 fps. Both use four Blender threads and denoised
Cycles (two animatic samples, four full samples). The workflow's extracted
Blender cache uses `actions/cache@v4` and is shared by its 20 CPU jobs.
On a cold cache, simultaneous jobs can each miss; only one may populate the
shared cache. Hosted-runner queue and cache times are not guaranteed.

Set the workflow's `skip_audio` input to true for an output containing no
audio stream and no captions. For the proof animatic this writes
`proof_test_v2.mp4`. Default false preserves the audio-enabled behavior.
`set_camera_preset` uses rig-facing-relative positions with locked cameras and
TRACK_TO targets. Clearance checks sample five frames per shot against imported
building/car mesh bounding boxes; they do not establish per-pixel visibility,
all-frame clearance, mesh collision, grounding, or visual quality. The motion
checker also samples, rather than proving every frame. The silent proof uses
expressions rather than narration-derived lip sync.
