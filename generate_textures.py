from PIL import Image,ImageDraw,ImageFont
import os,math,random
random.seed(8);os.makedirs('tex',exist_ok=True)
try: font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',62)
except: font=ImageFont.load_default()
for name in ['happy_wide','worried_glossy','zombie_tired','smug_grin','shock_open','sleeping_zzz']:
 im=Image.new('RGBA',(512,512),(0,0,0,0));d=ImageDraw.Draw(im);ink=(48,28,26,255)
 if name=='sleeping_zzz':
  for x in [150,330]:d.arc((x-48,188,x+48,230),0,180,fill=ink,width=12)
 else:
  for x in [150,330]:
   d.ellipse((x-33,170,x+33,244),fill=ink);d.ellipse((x-12,177,x+9,199),fill='white')
  if name in ('worried_glossy','zombie_tired'):
   for x in [150,330]:d.line((x-42,149,x+42,162),fill=ink,width=9)
   if name=='zombie_tired':
    for x in [150,330]:d.line((x-40,210,x+40,210),fill=(170,116,105),width=11)
 if name=='happy_wide':d.arc((170,240,342,380),5,175,fill=ink,width=13)
 elif name=='smug_grin':d.arc((175,260,345,350),0,150,fill=ink,width=12)
 elif name=='shock_open':d.ellipse((220,275,292,360),fill=ink)
 elif name=='sleeping_zzz':d.arc((214,282,298,318),180,350,fill=ink,width=10)
 else:d.arc((210,300,302,350),185,355,fill=ink,width=10)
 im.save('tex/'+name+'.png')
for name,bg in [('hoodie',(19,133,147)),('jeans',(51,91,150)),('cardigan',(143,176,148)),('suit',(50,55,69)),('coveralls',(44,108,166))]:
 im=Image.new('RGB',(512,512),bg);d=ImageDraw.Draw(im)
 for i in range(3500):
  x=random.randrange(512);y=random.randrange(512);v=random.randrange(-10,11);c=tuple(max(0,min(255,z+v)) for z in bg);d.point((x,y),fill=c)
 if name=='hoodie':
  d.line((150,0,200,90,256,105,312,90,362,0), fill=(195,237,226),width=8);d.line((200,90,208,210), fill='white',width=5);d.line((312,90,304,210), fill='white',width=5);d.rounded_rectangle((110,330,402,455),20,outline=(174,221,214),width=7);d.text((188,236),'LEO',font=font,fill=(220,255,247))
 if name=='jeans':
  for x in [25,485]:
   for y in range(0,512,22):d.line((x,y,x,y+12),fill=(226,203,147),width=4)
 if name=='cardigan':
  d.line((256,0,256,512),fill=(219,235,213),width=8)
  for y in range(90,450,70):d.ellipse((244,y,268,y+24),fill=(239,240,217))
 if name=='suit':
  d.polygon([(0,0),(95,0),(512,420),(512,512),(430,512)],fill=(27,55,102));d.polygon([(205,0),(307,0),(256,170)],fill=(235,239,241));d.polygon([(240,20),(272,20),(278,115),(256,145),(234,115)],fill=(175,43,55))
 if name=='coveralls':d.rectangle((80,180,432,460),outline=(179,219,232),width=7);d.text((175,255),'SLEEP',font=font,fill=(231,240,238))
 im.save('tex/'+name+'.png')
