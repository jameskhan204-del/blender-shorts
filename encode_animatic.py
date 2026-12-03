"""Assemble sampled 12fps moving animatics, optionally with no audio."""
import argparse, json, subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--scene',choices=['proof','sunnybrook'],required=True);p.add_argument('--frames',default='build');p.add_argument('--skip-audio',action='store_true');a=p.parse_args()
folder=Path(a.frames);frames=sorted(folder.glob('frame_*.png'))
expected=120 if a.scene=='proof' else (json.loads(Path('sunny_timing.json').read_text())['frame_end']+1)//2
assert [x.name for x in frames]==[f'frame_{i:04d}.png' for i in range(1,expected+1)],'Missing or extra animation frames'
assert all(x.stat().st_size>0 for x in frames),'Empty animation frame'
base=['ffmpeg','-v','error','-y','-framerate','12','-start_number','1','-i',str(folder/'frame_%04d.png')]
if not a.skip_audio:base+=['-i','Roblox.mp3','-map','0:v:0','-map','1:a:0','-c:a','aac','-b:a','128k']
else:base+=['-map','0:v:0','-an']
out=folder/('proof_test_v2.mp4' if a.scene=='proof' and a.skip_audio else 'animatic.mp4')
subprocess.run(base+['-t',str(expected/12),'-c:v','libx264','-preset','veryfast','-crf','23','-pix_fmt','yuv420p','-movflags','+faststart',str(out)],check=True)
info=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_name,codec_type,width,height,avg_frame_rate,nb_read_frames','-of','json',str(out)]))['streams'];v=next(x for x in info if x['codec_type']=='video')
assert (v['codec_name'],v['width'],v['height'],v['avg_frame_rate'],int(v['nb_read_frames']))==('h264',360,640,'12/1',expected),v
assert any(x['codec_type']=='audio' for x in info) != a.skip_audio,info
assert not any(x['codec_type']=='subtitle' for x in info),info
print('VERIFIED',out,expected,12,'silent' if a.skip_audio else 'audio',flush=True)
