# Blender Shorts — Cafeteria

A bright, self-contained EEVEE cafeteria scene with three animated armature-rigged characters (Maya, Leo, and Zara), food counter, tables, benches, and soft area lighting. No external assets or add-ons required.

## Preview

Run **Actions → Blender Studio Render → Run workflow**, leaving `render_mode` at `preview`. Download **Blender-Output-preview** for the six-frame contact sheet.

```sh
blender -b -P blender_studio.py -- preview
montage build/shot_*.png -tile 3x2 -geometry 360x640+8+8 -background '#111111' build/preview_sheet.jpg
```

Preview frames: `24, 72, 120, 168, 216, 264`. Portrait resolution: 720 × 1280, 24 fps. Full mode additionally renders a 12-second silent MP4 and can take substantially longer on a CPU runner. The workflow always creates the preview first.

Blender 4.2.3 Linux x64 is downloaded directly from download.blender.org and cached at `/tmp/blender` with `actions/cache@v4`. ImageMagick, Xvfb, FFmpeg, and required Linux rendering libraries are installed through apt. The workflow uses Mesa software rendering on the hosted runner.
