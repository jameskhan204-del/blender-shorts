"""Create pop/highlight ASS from the existing Whisper word estimates."""
import json
from pathlib import Path

def _time(seconds):
    cs=max(0,round(seconds*100));return f'{cs//360000}:{cs//6000%60:02d}:{cs//100%60:02d}.{cs%100:02d}'

def generate(timing_json,out):
    words=json.loads(Path(timing_json).read_text())['words']
    header='''[Script Info]\nTitle: Liars Hiccups word highlight (estimated Whisper timing)\nScriptType: v4.00+\nPlayResX: 720\nPlayResY: 1280\nWrapStyle: 2\nScaledBorderAndShadow: yes\n\n[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\nStyle: Default,DejaVu Sans,59,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,-1,0,0,0,100,100,0,0,1,4,1,2,60,60,345,1\n\n[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n'''
    lines=[]
    for i,w in enumerate(words):
        start=float(w['start']);end=max(start+.01,float(w['end']))
        # Context pairs are fixed per block; the active word pops in cyan.
        chunk=words[(i//3)*3:(i//3)*3+3];parts=[]
        for j,q in enumerate(chunk):
            text=q['word'].strip().upper().replace('\\','').replace('{','').replace('}','')
            parts.append(('{\\1c&HFFFF00&\\fscx110\\fscy110\\t(0,120,\\fscx100\\fscy100)}'+text+'{\\r}') if (i//3)*3+j==i else text)
        lines.append(f'Dialogue: 0,{_time(start)},{_time(end)},Default,,0,0,0,,'+ ' '.join(parts))
    Path(out).write_text(header+'\n'.join(lines)+'\n');return len(lines)
