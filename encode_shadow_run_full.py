"""Assemble all 964 approved Shadow Run frames and verify the 24fps MP4."""
import argparse
import json
import subprocess
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument('--skip-audio', action='store_true')
a = p.parse_args()
folder = Path('build')
frames = sorted(p.name for p in folder.glob('frame_*.png'))
assert frames == [f'frame_{i:04d}.png' for i in range(1, 965)], 'Incomplete or duplicated frame sequence'
audio = Path('audio/shadow_run.mp3')  # verified byte-identical to Drive Roblox_112851679.mp3
captions = Path('captions.ass')
assert audio.is_file() and captions.is_file(), 'Missing narration or captions'
cmd = ['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-framerate', '24',
       '-start_number', '1', '-i', str(folder / 'frame_%04d.png')]
if not a.skip_audio:
    cmd += ['-i', str(audio), '-vf', 'ass=captions.ass', '-map', '0:v:0', '-map', '1:a:0',
            '-af', 'apad', '-shortest', '-c:a', 'aac', '-b:a', '192k']
cmd += ['-frames:v', '964', '-c:v', 'libx264', '-preset', 'medium', '-crf', '18',
        '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(folder / 'final_short.mp4')]
subprocess.run(cmd, check=True)
out = json.loads(subprocess.check_output(['ffprobe', '-v', 'error', '-count_frames',
    '-show_entries', 'stream=codec_type,width,height,avg_frame_rate,nb_read_frames,duration',
    '-of', 'json', str(folder / 'final_short.mp4')]))['streams']
video = next(s for s in out if s['codec_type'] == 'video')
assert (video['width'], video['height'], video['avg_frame_rate'], int(video['nb_read_frames'])) == (720, 1280, '24/1', 964), video
if not a.skip_audio:
    aud = next(s for s in out if s['codec_type'] == 'audio')
    assert abs(float(aud['duration']) - float(video['duration'])) <= .30, (video, aud)
print('Validated:', out)
