# Blender Shorts — Cafeteria

A cinematic Cycles CPU cafeteria short with three animated armature-rigged characters (Purple Rival, Chef Hero, and Boss), a glowing Golden Noodle bowl, saturated surfaces, and warm/cool lighting. No external assets or add-ons required.

## Preview

Run **Actions → Blender Studio Render → Run workflow**, leaving `render_mode` at `preview`. Download **Blender-Output-preview** for the six-frame contact sheet.

```sh
blender -b -P blender_studio.py -- preview
montage build/shot_*.png -tile 3x2 -geometry 360x640+8+8 -background '#111111' build/preview_sheet.jpg
```

Preview frames: `24, 72, 120, 168, 216, 264`. Portrait resolution: 720 × 1280, 24 fps. Full mode additionally renders a 12-second silent MP4 and can take substantially longer on a CPU runner. The workflow always creates the preview first.

Blender 4.2.3 Linux x64 is downloaded directly from download.blender.org and cached at `/tmp/blender` with `actions/cache@v4`. ImageMagick, Xvfb, FFmpeg, and required Linux rendering libraries are installed through apt. Rendering uses Cycles CPU, 12 samples, and OpenImageDenoise. AgX High Contrast grading uses exposure -0.35. Six TRACK_TO-constrained perspective cameras are bound to timeline markers for real cuts in both preview and full mode; Hero and Boss reaction cameras use 55 mm lenses.

## Camera cuts

| Frame | Shot |
|---|---|
| 24 | Wide cafeteria establishing |
| 72 | Low-angle purple Rival flex |
| 120 | 55 mm Hero smirk close-up |
| 168 | Glowing Golden Noodle bowl with Hero behind |
| 216 | 55 mm shocked Boss reaction |
| 264 | Angled Hero finale |
