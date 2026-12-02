"""Validate, mux unchanged voice recording and burn 720x1280 captions."""
import argparse,json,subprocess,shutil
from pathlib import Path
R=Path(__file__).resolve().parent;C=json.loads((R/'story_config.json').read_text());B=R/'build';B.mkdir(exist_ok=True)
p=argparse.ArgumentParser();p.add_argument('--validate-only',action='store_true');p.add_argument('--test-still');a=p.parse_args();audio=R/'Roblox.mp3'
if not audio.is_file() or not (R/'captions.ass').is_file():raise SystemExit('Missing audio or captions.ass')
duration=float(json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(audio)]))['format']['duration'])
if abs(duration-C['audio']['source_duration_seconds'])>.08:raise SystemExit('Incorrect narration duration')
assert C['frame_count']==1121 and C['fps']==24
print(f'Validated source {duration:.6f}s, 1121 frames at 24fps, {len(C["words"])} approximate word captions',flush=True)
if a.validate_only:raise SystemExit(0)
shutil.copyfile(R/'captions.ass',B/'captions.ass')
inputs=['-loop','1','-framerate','24','-i',a.test_still] if a.test_still else ['-framerate','24','-start_number','1','-i',str(B/'animation/frame_%04d.png')]
out=B/('composition_test.mp4' if a.test_still else 'final_short.mp4')
subprocess.run(['ffmpeg','-hide_banner','-y',*inputs,'-i',str(audio),'-vf','hqdn3d=1.5:1.5:3:3,scale=720:1280:flags=lanczos,ass=filename=build/captions.ass','-map','0:v:0','-map','1:a:0','-frames:v','1121','-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-c:a','copy','-movflags','+faststart',str(out)],cwd=R,check=True)
print('VIDEO_COMPLETE',out,flush=True)
