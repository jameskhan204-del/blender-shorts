from PIL import Image,ImageDraw,ImageFilter
import os, math
os.makedirs('tex',exist_ok=True)
im=Image.open('ref/faces.jpg').convert('RGB')
names=['neutral_smile','happy_blush','smug_relaxed','cool_shades','nervous_sweat','terrified_scream','furious_vein','crying_waterfall','annoyed_deadpan','surprised_gasp','evil_scheming','worried_frown','playful_tongue','tired_wavy','sleepy_deadpan','cocky_grin','gritting_angry','dizzy_spiral','skeptical_frown','glowing_green_evil','furious_snarl','anxious_sweat','shock_open','bawling_panicked','peaceful_sleeping','smug_sleepy','angry_grit','frustrated_scrunch']
for i,name in enumerate(names):
 col=i%7;row=i//7;cx=133+col*132;cy=96+row*132
 crop=im.crop((cx-53,cy-53,cx+53,cy+53)); alpha=Image.new('L',crop.size); pix=crop.load();a=alpha.load()
 for y in range(106):
  for x in range(106):
   r,g,b=pix[x,y];dark=max(0,min(1,(190-(r+g+b)/3)/65));blue=max(0,min(1,((b-r)-8)/25));green=max(0,min(1,((g-r)-15)/35));pink=max(0,min(1,((r-g)-38)/25));a[x,y]=int(255*max(dark,blue,green,pink))
 crop.putalpha(alpha);crop.resize((1024,1024),Image.Resampling.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.4,percent=125,threshold=3)).save('tex/'+name+'.png')
# Front-facing costume artwork, not repeated across arbitrary cube faces.
im=Image.new('RGB',(512,512),(12,13,17));d=ImageDraw.Draw(im)
d.polygon([(170,0),(342,0),(315,512),(195,512)],fill=(235,234,226));d.polygon([(165,0),(255,72),(211,143),(148,27)],fill=(247,247,238));d.polygon([(347,0),(257,72),(300,143),(363,27)],fill=(247,247,238));d.polygon([(239,75),(276,75),(266,112),(281,360),(256,402),(231,360),(247,112)],fill=(15,16,20));d.line([(149,0),(181,145),(183,512)],fill=(246,246,240),width=7);d.line([(363,0),(331,145),(329,512)],fill=(246,246,240),width=7)
for y in range(190,470,50):d.ellipse((346,y,354,y+8),fill=(220,222,218))
im.save('tex/hero_jacket.png')
im=Image.new('RGB',(512,512),(27,28,31));d=ImageDraw.Draw(im)
for x in range(15,500,22):
 for y in range(15,500,29):d.line((x,y,x+5,y+8),fill=(40,41,43),width=1)
for x in (100,180,327,407):
 for y in range(180,390,26):d.ellipse((x,y,x+16,y+25),outline=(188,191,192),width=4)
for x in (145,355):d.line((x,165,x,265),fill=(210,215,213),width=7);d.line((x-25,195,x+25,195),fill=(210,215,213),width=7)
for y in [75,90,118,420]:d.line((50,y,145,y-8),fill=(82,84,85),width=5)
im.save('tex/hero_denim.png')
for name,bg in [('mom_cardigan',(114,146,112)),('boss_suit',(47,48,53)),('mayor_suit',(25,40,73)),('worker_suit',(42,91,138)),('guard_suit',(24,40,72))]:
 im=Image.new('RGB',(512,512),bg);d=ImageDraw.Draw(im)
 if name=='mom_cardigan':
  d.polygon([(170,0),(342,0),(308,512),(204,512)],fill=(222,212,183));d.line([(168,0),(205,512)],fill=(179,198,167),width=8);d.line([(344,0),(307,512)],fill=(179,198,167),width=8)
  for y in range(120,460,60):d.ellipse((319,y,332,y+13),fill=(223,225,196))
 elif name in ['boss_suit','mayor_suit']:
  d.polygon([(180,0),(332,0),(290,290),(222,290)],fill=(225,226,220));d.polygon([(240,30),(273,30),(278,180),(256,217),(234,180)],fill=(193,154,45))
  if name=='mayor_suit':d.polygon([(25,0),(130,0),(495,512),(390,512)],fill=(189,144,44));d.ellipse((302,300,352,350),fill=(240,209,98))
 else:d.rectangle((55,150,457,470),outline=(130,165,188),width=7)
 im.save('tex/'+name+'.png')
open('tex/face_manifest.txt','w').write('\n'.join(f'{i//7+1},{i%7+1} {x}' for i,x in enumerate(names))+'\n')
print('Extracted',len(names),'reference faces')
