"""Assemble exactly 18 caption-timed Blinktown preview frames."""
from PIL import Image, ImageDraw, ImageFont
import json, re
from pathlib import Path
T=json.load(open('blinktown_timing.json')); words=json.load(open('blinktown_words.json'))['words']
assert len(T['preview_times'])==18
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',16)
sheet=Image.new('RGB',(900,3420),(26,19,26));draw=ImageDraw.Draw(sheet)
for i,time in enumerate(T['preview_times']):
 path=Path('build')/f'shot_{i:02d}.png';assert path.is_file() and path.stat().st_size
 im=Image.open(path).convert('RGB').resize((286,508));x=i%3*300+7;y=i//3*570+5;sheet.paste(im,(x,y))
 idx=next((j for j,w in enumerate(words) if w['start']<=time<w['end']),None)
 if idx is not None:
  text=re.sub(r'^[^\w$]+|[^\w]+$','',words[idx]['word']).upper();bounds=draw.textbbox((0,0),text,font=font,stroke_width=2);draw.text((x+(286-(bounds[2]-bounds[0]))/2,y+int(508*.82)-10),text,font=font,fill='white' if idx%2==0 else (34,228,255),stroke_width=2,stroke_fill='black')
 draw.text((x+7,y+525),f'{i+1:02d}  {time:05.2f}s',font=small,fill='white')
sheet.save('build/preview_sheet.jpg',quality=92)
