from PIL import Image,ImageDraw,ImageFont
import json,os,re
w=json.load(open('words.json'));ts=json.load(open('build/preview_times.json'))
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',21);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',16)
sheet=Image.new('RGB',(900,6*615),(13,20,35));d=ImageDraw.Draw(sheet)
for i,t in enumerate(ts):
 im=Image.open(f'build/shot_{i:02d}.png').convert('RGB').resize((286,508));x=(i%3)*300+7;y=(i//3)*615+5;sheet.paste(im,(x,y));
 word_index=next((j for j,a in enumerate(w) if a['start']<=t<a['end']),None)
 active=w[word_index]['text'] if word_index is not None else None
 if not active:active='[silence]'
 active=re.sub(r'[^\w\u2019\'-]','',active).upper();
 if active != 'SILENCE':
  box=d.textbbox((0,0),active,font=font,stroke_width=2); tw=box[2]-box[0]; d.text((x+(286-tw)/2,y+int(508*.82)-10),active,font=font,fill=('white' if word_index%2==0 else (34,228,255)),stroke_width=2,stroke_fill='black')
 d.text((x+8,y+523),f'{i+1:02d}  {t:05.2f}s',font=font,fill='white');d.text((x+8,y+555),'CAPTION: '+active,font=small,fill=(34,228,255));d.text((x+8,y+580),'Approximate speech alignment',font=small,fill=(157,174,188))
sheet.save('build/preview_sheet.jpg',quality=90)
