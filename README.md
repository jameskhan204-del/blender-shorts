# Color Purpose – Stage 1 preview

New art-academy story. `Roblox.mp3` is the latest eligible Drive narration `Roblox_200540401.mp3`, MD5 `6cf033e19813e8bfc7e9be7bf6d63e3d`. ffprobe reports 49.737143 seconds; `frame_end=round(49.737143*24)=1194`. The source is not retimed. Full mode is configured but must not be dispatched without explicit approval.

The provided `ref/hero.webp` is a visual reference for a procedural recreation; it is not a pre-existing 3D rig. `ref/faces.jpg` is the 4×7 source grid. `make_reference_textures.py` extracts 28 transparent facial textures (see `tex/face_manifest.txt`).

`words.json` contains automatically recognized Faster-Whisper word timestamps. `shot_plan.json` records the cut windows based on recognized word onsets and the corresponding camera preset/azimuth. The script verifies the consecutive azimuth rule. Automatic word times and phrasing require human proofreading; they do not prove perfect sync. The still preview is not evidence that motion, contact, poses, or 360-degree coverage meet a production quality gate.

## GPU orchestration (manual dispatch only)

`.github/workflows/blender.yml` has manual `mode` and `force_cpu` inputs. A private Kaggle script kernel is pinned to the workflow commit and requests the `NvidiaTeslaT4` accelerator with internet enabled. A verified output for this exact commit and run is required before the CPU matrix is skipped. On missing GPU, authentication/quota/error/timeout, or invalid output, the 16-runner CPU matrix is used; `force_cpu` skips Kaggle. The Kaggle run has a 900-second limit, and the workflow polls for at most 15 minutes. Account eligibility, GPU quota, network access and live GPU behavior must be checked on a future approved run. A timeout may leave a queued remote session until its Kaggle-side limit takes effect.

Blender supports `--mode preview|full`, `--device auto|gpu|cpu`, `--chunk 1..16`, `--output-dir`, and `--validate-only`. GPU mode attempts OPTIX then CUDA, and Kaggle requires an actual GPU. GPU preview uses six samples; GPU full uses 12. CPU preview uses three samples at 360x640 and CPU full uses six samples at 720x1280. Both use OIDN RGB_ALBEDO denoising. The GPU encoder and CPU fallback use `encode_short.py`, which reads the source narration unchanged and unmoved, mixes quiet procedural foley with it, and encodes the resulting audio to AAC; thus the final mixed audio stream is not bit-identical to the original MP3. Neither source audio nor captions are modified. Automatic word alignment remains approximate.

GPU runtime is not guaranteed: the previous Kaggle job timed out while awaiting a result, and the kernel was later still queued. No T4 benchmark has yet established a 4–6 minute full-render time.
