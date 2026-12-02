from PIL import Image,ImageDraw,ImageFont
import json,os,re
w=json.load(open('words.json'));ts=json.load(open('build/preview_times.json'))
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',21);small=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',16)
sheet=Image.new('RGB',(900,6*615),(13,20,35));d=ImageDraw.Draw(sheet)
for i,t in enumerate(ts):
 im=Image.open(f'build/shot_{i:02d}.png').convert('RGB').resize((286,508));x=(i%3)*300+7;y=(i//3)*615+5;sheet.paste(im,(x,y));
 active=next((a['text'] for a in w if a['start']<=t<a['end']),None)
 if not active:active=min(w,key=lambda a:abs((a['start']+a['end'])/2-t))['text']
 active=re.sub(r'[^\w\u2019\'-]','',active).upper();d.text((x+8,y+523),f'{i+1:02d}  {t:05.2f}s',font=font,fill='white');d.text((x+8,y+555),'CAPTION: '+active,font=small,fill=(34,228,255));d.text((x+8,y+580),'Approximate speech alignment',font=small,fill=(157,174,188))
sheet.save('build/preview_sheet.jpg',quality=90)
