# The Pawnshop of Borrowed Time

Procedural Blender short. Four fresh sets are built from an empty scene at X = 0, 90, 180 and 270 metres. Original source: `Roblox_132627498.mp3` on Drive, stored byte-for-byte as `Roblox.mp3` (MD5 `2bb752426f726dc8040c6d8e54b9b889`). The source is 56.058776 seconds; as requested by the owner the timeline is extended to 1,346 frames at 24 fps (56.0833 s) so the entire audio fits.

`story_config.json` contains 18 preview sample frames and automatically transcribed, approximate word timings. The user should review speech and caption sync. Captions are outlined single white/cyan words centered at 82% height, burned during composition.

GitHub Actions workflow `Blender Studio Render` has separate `preview` and `full` modes. Preview renders 18 stills at native 720x1280 with Cycles CPU, 6 adaptive samples (threshold 0.05), OpenImageDenoise RGB+albedo, persistent data, AgX High Contrast. Camera location and orientation use linear dolly motion within shots and constant holds at cut boundaries. Full uses 16 independent chunks covering 1–1346 exactly once; the longest has 85 frames. Dispatch **full only after explicit user approval**. Timing estimates are based on preview measurements and exclude startup and encoding.

Local scene check: `blender -b --python-exit-code 1 -P blender_studio.py -- preview`. The `RENDER_TEST_FRAMES`, `RENDER_SCALE`, and `RENDER_OUTPUT` environment variables are for local validation only; omit them for the native preview.
