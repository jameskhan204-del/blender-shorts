"""Validate source audio and burn one-word SRT captions into the final Short.

Uses only Python's standard library plus ffmpeg/ffprobe; no Whisper runtime or
network needed once word timestamps are authored in story_config.json/SRT.
"""
import argparse
import json
import re
import html
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parent
CONFIG=json.loads((ROOT/'story_config.json').read_text())
BUILD=ROOT/'build'

def run(args):
    subprocess.run(args,check=True)

def validate():
    audio=ROOT/CONFIG['audio']['file']
    if not audio.is_file():raise SystemExit(f'Missing voiceover: {audio.name}')
    if not (ROOT/CONFIG['captions']['file']).is_file():raise SystemExit('Missing captions.srt')
    result=subprocess.check_output(['ffprobe','-v','error','-show_entries','format=duration','-of','json',str(audio)])
    duration=float(json.loads(result)['format']['duration'])
    expected=CONFIG['audio']['source_duration_seconds']
    if abs(duration-expected)>0.08:
        raise SystemExit(f'Audio duration {duration:.3f}s does not match story config {expected:.3f}s. Realign the new audio first.')
    assert CONFIG['frame_count']>0 and CONFIG['fps']>0
    for i,beat in enumerate(CONFIG['audio']['beats']):
        assert beat['end']>beat['start'] and beat['source_end']>beat['source_start']
        if i:assert abs(beat['start']-CONFIG['audio']['beats'][i-1]['end'])<0.001
    words=CONFIG['words']
    for w in words:assert 0<=w['start']<w['end']<=CONFIG['duration_seconds']
    print(f'Audio validated: {duration:.6f}s; output {CONFIG["frame_count"]}/24s; {len(words)} word captions.',flush=True)
    return audio

def retime(audio):
    BUILD.mkdir(exist_ok=True)
    filters=[]
    for i,b in enumerate(CONFIG['audio']['beats']):
        speed=(b['source_end']-b['source_start'])/(b['end']-b['start'])
        # Current beat rates are within FFmpeg's atempo 0.5..2 range.
        filters.append(f'[0:a]atrim=start={b["source_start"]}:end={b["source_end"]},asetpts=PTS-STARTPTS,atempo={speed:.9f},apad,atrim=duration={b["end"]-b["start"]:.9f}[a{i}]')
    filters.append(''.join(f'[a{i}]' for i in range(len(CONFIG['audio']['beats'])))+f'concat=n={len(CONFIG["audio"]["beats"])}:v=0:a=1[out]')
    run(['ffmpeg','-hide_banner','-y','-i',str(audio),'-filter_complex',';'.join(filters),'-map','[out]','-ar','48000','-ac','1',str(BUILD/'voiceover_synced.wav')])

parser=argparse.ArgumentParser()
parser.add_argument('--validate-only',action='store_true')
parser.add_argument('--audio-only',action='store_true')
parser.add_argument('--test-still',help='Test composition with a still image instead of all animation frames')
args=parser.parse_args()
audio=validate()
if args.validate_only:raise SystemExit(0)
retime(audio)
if args.audio_only:raise SystemExit(0)
style=CONFIG['captions']
# SRT has no reference resolution. Convert its one-word entries into ASS with an
# explicit 720x1280 canvas, preventing giant or off-center subtitles on Shorts.
header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 720
PlayResY: 1280
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Word,{style['font']},{style['font_size']},&H00FFFFFF,&H0033DDFF,&H00101018,&H80000000,-1,0,0,0,100,100,0,0,1,{style['outline']},1,8,20,20,{style['margin_v']},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
def ass_time(stamp):
    h,m,rest=stamp.replace(',', '.').split(':')
    return f'{int(h)}:{m}:{float(rest):05.2f}'
entries=[]
for block in re.split(r'\n\s*\n',(ROOT/style['file']).read_text().strip()):
    lines=block.splitlines()
    timing=next(line for line in lines if ' --> ' in line)
    start,end=timing.split(' --> ')
    text=' '.join(lines[lines.index(timing)+1:])
    highlighted=bool(re.search(r'<font\s+color=',text,re.I))
    text=html.unescape(re.sub(r'<[^>]+>','',text)).replace('{','').replace('}','').replace('\\','')
    color='&H0033DDFF&' if highlighted else '&H00FFFFFF&'
    tags='{'+r'\an8\pos(360,300)\c'+color+'}'
    entries.append(f'Dialogue: 0,{ass_time(start)},{ass_time(end)},Word,,0,0,0,,{tags}{text}')
(BUILD/'captions.ass').write_text(header+'\n'.join(entries)+'\n')
vf='scale=720:1280:flags=lanczos,ass=filename=build/captions.ass'
inputs=['-loop','1','-framerate','24','-i',args.test_still] if args.test_still else ['-framerate','24','-start_number','1','-i',str(BUILD/'animation/frame_%04d.png')]
output=BUILD/('composition_test.mp4' if args.test_still else 'final_short.mp4')
command=['ffmpeg','-hide_banner','-y',*inputs,'-i',str(BUILD/'voiceover_synced.wav'),'-vf',vf,
 '-map','0:v:0','-map','1:a:0','-frames:v',str(CONFIG['frame_count']),'-t',str(CONFIG['frame_count']/CONFIG['fps']),
 '-c:v','libx264','-preset','medium','-crf','20','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k','-movflags','+faststart',str(output)]
subprocess.run(command,cwd=ROOT,check=True)
print('VIDEO_COMPLETE',output,flush=True)
