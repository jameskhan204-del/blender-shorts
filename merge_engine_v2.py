"""Merge a scene_script preview/draft; draft scene writes draft_meta.json."""
import argparse,json,subprocess,os
from pathlib import Path
from PIL import Image,ImageOps,ImageDraw
p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preview','draft'],required=True);p.add_argument('--skip-audio',action='store_true');a=p.parse_args();folder=Path('build')
if a.mode=='preview':
    shots=sorted(folder.glob('shot_*.png'))
    if not shots:raise SystemExit('No preview shots')
    expected=int(os.environ.get('EXPECT_PREVIEW_SHOTS','0'))
    if expected and len(shots)!=expected:raise SystemExit(f'Expected {expected} preview shots, found {len(shots)}')
    thumbw,thumbh=int(os.environ.get('PREVIEW_THUMB_WIDTH','270')),int(os.environ.get('PREVIEW_THUMB_HEIGHT','480'));cols=4;rows=(len(shots)+cols-1)//cols
    sheet=Image.new('RGB',(cols*thumbw,rows*(thumbh+32)),'#101821');draw=ImageDraw.Draw(sheet)
    for i,path in enumerate(shots):
        image=ImageOps.fit(Image.open(path).convert('RGB'),(thumbw,thumbh));x=(i%cols)*thumbw;y=(i//cols)*(thumbh+32);sheet.paste(image,(x,y));draw.text((x+8,y+thumbh+8),path.stem,fill='white')
    sheet.save(folder/'preview_sheet.jpg',quality=92)
else:
    m=json.loads((folder/'draft_meta.json').read_text());n=int(m['frames']);fps=int(m['fps']);assert fps==12
    assert sorted(p.name for p in folder.glob('draft_*.png'))==[f'draft_{i:04d}.png' for i in range(n)],'missing or duplicate draft frames'
    cmd=['ffmpeg','-v','error','-y','-framerate',str(fps),'-start_number','0','-i',str(folder/'draft_%04d.png')]
    audio=Path(m.get('audio','Roblox.mp3'));captions=Path(m.get('captions','captions.ass'))
    if not a.skip_audio and audio.is_file():cmd+=['-i',str(audio)]
    if not a.skip_audio and captions.is_file():cmd+=['-vf','ass='+str(captions)]
    cmd+=['-frames:v',str(n),'-c:v','libx264','-preset','ultrafast','-crf','25','-pix_fmt','yuv420p']
    if not a.skip_audio and audio.is_file():cmd+=['-c:a','aac','-shortest']
    cmd+=['-movflags','+faststart',str(folder/'motion_draft.mp4')];subprocess.run(cmd,check=True)
    out=json.loads(subprocess.check_output(['ffprobe','-v','error','-count_frames','-select_streams','v:0','-show_entries','stream=width,height,avg_frame_rate,nb_read_frames','-of','json',str(folder/'motion_draft.mp4')]))['streams'][0]
    assert (out['width'],out['height'],out['avg_frame_rate'],int(out['nb_read_frames']))==(int(m['width']),int(m['height']),'12/1',n),out
