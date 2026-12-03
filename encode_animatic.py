"""Assemble sampled moving animatic; proof additionally uses genuine 24 fps frames."""
import argparse, json, subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--scene',choices=['proof','sunnybrook'],required=True);p.add_argument('--frames',default='build');a=p.parse_args()
folder=Path(a.frames);frames=sorted(folder.glob('frame_*.png'))
expected=240 if a.scene=='proof' else (json.loads(Path('sunny_timing.json').read_text())['frame_end']+1)//2
assert [x.name for x in frames]==[f'frame_{i:04d}.png' for i in range(1,expected+1)],'Missing or extra animation frames'
assert all(x.stat().st_size>0 for x in frames),'Empty animation frame'
source_fps=24 if a.scene=='proof' else 12
base=['ffmpeg','-v','error','-y','-framerate',str(source_fps),'-start_number','1','-i',str(folder/'frame_%04d.png'),'-i','Roblox.mp3','-map','0:v:0','-map','1:a:0','-t',str(expected/source_fps)]
codec=['-c:v','libx264','-preset','veryfast','-crf','23','-pix_fmt','yuv420p','-c:a','aac','-b:a','128k','-movflags','+faststart']
if a.scene=='proof':
 subprocess.run(base+codec+[str(folder/'proof_test.mp4')],check=True)
 subprocess.run(base+['-vf',"select=not(mod(n\\,2)),setpts=N/(12*TB)",'-r','12','-fps_mode','cfr']+codec+[str(folder/'animatic.mp4')],check=True)
else:subprocess.run(base+codec+[str(folder/'animatic.mp4')],check=True)
def validate(path,frames,fps):
 info=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_name,codec_type,width,height,avg_frame_rate,nb_read_frames','-of','json',str(path)]))['streams'];v=next(x for x in info if x['codec_type']=='video')
 assert (v['codec_name'],v['width'],v['height'],v['avg_frame_rate'],int(v['nb_read_frames']))==('h264',360,640,f'{fps}/1',frames),v
 assert any(x['codec_type']=='audio' for x in info);print('VERIFIED',path,frames,fps,flush=True)
validate(folder/'animatic.mp4',expected//2 if a.scene=='proof' else expected,12)
if a.scene=='proof':validate(folder/'proof_test.mp4',240,24)
