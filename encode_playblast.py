"""Merge contiguous PNG shards into a phone-friendly H.264 playblast."""
import argparse,json,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--audio',default='');p.add_argument('--skip-audio',action='store_true');a=p.parse_args()
folder=Path('build');frames=sorted(folder.glob('frame_*.png'))
assert frames and [f.name for f in frames]==[f'frame_{i:04d}.png' for i in range(1,len(frames)+1)],'incomplete frames'
cmd=['ffmpeg','-v','error','-y','-framerate','24','-start_number','1','-i',str(folder/'frame_%04d.png')]
if not a.skip_audio:
    voice=Path(a.audio)
    assert a.audio and voice.is_file(), 'playblast requires explicit clean voiceover path'
    cmd+=['-i',str(voice),'-map','0:v:0','-map','1:a:0','-af','apad','-shortest','-c:a','aac','-b:a','128k']
cmd+=['-frames:v',str(len(frames)),'-c:v','libx264','-preset','veryfast','-crf','23','-pix_fmt','yuv420p','-movflags','+faststart',str(folder/'playblast.mp4')]
subprocess.run(cmd,check=True)
streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-show_entries','stream=codec_type,width,height,avg_frame_rate,nb_read_frames,duration','-of','json',str(folder/'playblast.mp4')]))['streams'];v=next(x for x in streams if x['codec_type']=='video')
assert (v['width'],v['height'],v['avg_frame_rate'],int(v['nb_read_frames']))==(360,640,'24/1',len(frames)),v
if not a.skip_audio:
    audio=next(x for x in streams if x['codec_type']=='audio');assert abs(float(audio['duration'])-float(v['duration']))<.3
print('Playblast validated:',streams)
