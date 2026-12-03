"""Assemble exactly 18 rendered preview frames; use the same Whisper words."""
from PIL import Image,ImageDraw,ImageFont
import json,re
T=json.load(open('pricetown_timing.json'));words=json.load(open('pricetown_words.json'))['words']
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',20);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',16)
sheet=Image.new('RGB',(900,6*570),(14,21,34));d=ImageDraw.Draw(sheet)
for i,t in enumerate(T['preview_times']):
 im=Image.open(f'build/shot_{i:02d}.png').convert('RGB').resize((286,508));x=i%3*300+7;y=i//3*570+5;sheet.paste(im,(x,y));wi=next((k for k,w in enumerate(words) if w['start']<=t<w['end']),None)
 if wi is not None:
  active=re.sub(r'^[^\w$]+|[^\w]+$','',words[wi]['word']).upper();bb=d.textbbox((0,0),active,font=font,stroke_width=2);d.text((x+(286-(bb[2]-bb[0]))/2,y+int(508*.82)-10),active,font=font,fill=('white' if wi%2==0 else (34,228,255)),stroke_width=2,stroke_fill='black')
 d.text((x+7,y+525),f'{i+1:02d}  {t:05.2f}s',font=small,fill='white')
sheet.save('build/preview_sheet.jpg',quality=92)
