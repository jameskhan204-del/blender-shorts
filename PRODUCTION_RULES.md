# Master Production Rules (Locked for Every Render)

1. **REUSE THE ENGINE, REBUILD THE WORLD:** Always keep our proven `anim_engine.py`, `asset_loader.py`, `.glb` kit, textured ground/road/cobblestone shaders, and cached 20-runner `-t 4 || -t 2` render settings. Never leave an empty flat white floor. For every new Short, build a brand-new town layout, a distinct story-driven color palette + sky lighting (daylight, golden sunset, moody dusk, etc.), fresh cast outfits, and 1–2 custom hero landmarks.

2. **AUDIO-DIRECTED STORYTELLING (NO SOLO MUGSHOTS):** Every spoken beat gets a literal visual gag, prop, or insert (signs, notes, vehicles, particles)—never a lone character staring blankly at the lens for 4 seconds. Use 2-character staging (facing each other, OTS, side profiles, low-angle scale shots, tight prop inserts) and reserve face close-ups for dialogue lines and sharp emotional reactions.

3. **EXACT EMOTION & SPEED SYNC:** Match character faces, body speed, and camera pacing strictly to the audio blueprint—fast 6–10 frame snaps for comedy hits/shocks, deliberate motion for walking/climbing, and zero wrong emotions (never smiling during panic, anger, or getting fined). Lip-sync runs ONLY on quoted character dialogue.

4. **ENFORCE IN CODE, NOT PROMISES:** Every shot isolates its props in per-shot collections so nothing leaks into later scenes. Before pushing to GitHub, run a fast no-render headless check verifying: (a) every scripted hero prop exists and enters camera view on its assigned frames, (b) every shot passes motion and `>= 2.0m` character-spacing assertions, and (c) Blender raycasts confirm zero blocked or black camera angles.

5. **LOCKED RENDER SPEED:** Use cached Modal T4 GPUs as the primary backend: `mode=preview` renders an 18-panel sheet at 8 samples across 1–4 T4 GPUs; `mode=full` renders at `720x1280`, `24 fps`, 24 denoised Cycles samples across 8 parallel T4 GPUs. If Modal fails or CPU is explicitly forced, automatically fall back to the existing cached 20-runner GitHub CPU workflow at 4 denoised Cycles samples with in-job `-t 4 || -t 2` retry; successful chunks stay intact.
