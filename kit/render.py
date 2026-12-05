"""Turbo render pipeline helpers (pure Python — no Blender import needed).

Cycles speed profile lives in kit.lighting.setup_render; this module holds the
ffmpeg side of the turbo pipeline plus the Pillow contact-sheet stitcher:

  encode_segment()  shot PNG sequence -> per-shot mp4 segment (-preset veryfast)
  concat_segments() per-shot segments -> single silent mp4 (-c copy)
  mux_final()       silent + voiceover + .ass captions -> final_short.mp4
  preview_sheet()   shot_*.png frames  -> preview_sheet.jpg contact sheet

build_scene.py imports these lazily: they work identically under Blender's
Python and the plain runner python3 (ffmpeg required; Pillow only for
preview_sheet — callers fall back to the runner python3 --mode sheet pass).
"""
import shutil
import subprocess
from pathlib import Path

FPS = 24


def _ffmpeg():
    exe = shutil.which("ffmpeg")
    if not exe:
        raise RuntimeError("ffmpeg not found on PATH — apt install ffmpeg")
    return exe


def _run(cmd, ctx):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError("%s failed rc=%d\n%s"
                           % (ctx, proc.returncode, (proc.stderr or proc.stdout)[-2000:]))


def encode_segment(png_dir, start_frame, n_frames, out_mp4):
    """Encode frame_%04d.png (numbered from start_frame) -> one mp4 segment."""
    cmd = [_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
           "-framerate", str(FPS), "-start_number", str(int(start_frame)),
           "-i", str(Path(png_dir) / "frame_%04d.png"),
           "-frames:v", str(int(n_frames)),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-video_track_timescale", "24000",
           "-movflags", "+faststart", str(out_mp4)]
    _run(cmd, "segment encode %s" % Path(out_mp4).name)


def concat_segments(segments, out_silent):
    """Losslessly concatenate per-shot segments (identical codec settings)."""
    segments = [Path(s) for s in segments]
    missing = [str(s) for s in segments if not s.exists()]
    if missing:
        raise RuntimeError("missing segments: " + ", ".join(missing))
    lst = Path(out_silent).with_suffix(".txt")
    lst.write_text("".join("file '%s'\n" % s.resolve() for s in segments))
    try:
        _run([_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
              "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy",
              str(out_silent)], "concat %d segments" % len(segments))
    finally:
        lst.unlink(missing_ok=True)


def mux_final(silent_mp4, audio, ass_captions, out_final):
    """Mux voiceover and burn .ass captions into the final video (veryfast)."""
    cmd = [_ffmpeg(), "-hide_banner", "-loglevel", "error", "-y",
           "-i", str(silent_mp4), "-i", str(audio),
           "-vf", "ass=" + str(ass_captions),
           "-map", "0:v:0", "-map", "1:a:0", "-af", "apad", "-shortest",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
           "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
           "-movflags", "+faststart", str(out_final)]
    _run(cmd, "final mux")


def preview_sheet(frame_paths, out_jpg, cols=4):
    """Stitch ordered frames into the dark-gutter contact sheet."""
    from PIL import Image
    frames = [Path(p) for p in frame_paths]
    if not frames:
        raise RuntimeError("no frames to stitch")
    ims = [Image.open(p).convert("RGB") for p in frames]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * w, rows * h), (8, 10, 14))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * w, (i // cols) * h))
    sheet.save(out_jpg, "JPEG", quality=88)
    return out_jpg
