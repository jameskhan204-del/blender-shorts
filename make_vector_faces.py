from PIL import Image, ImageDraw
from pathlib import Path
import math
names=[x.split(' ',1)[1] for x in Path('tex/face_manifest.txt').read_text().splitlines()]
for name in names:
 im=Image.new('RGBA',(1024,1024),(0,0,0,0)); d=ImageDraw.Draw(im); ink=(16,11,11,255); white=(255,255,251,255)
 worry=any(x in name for x in ('worr','anxious','nervous','terrified','crying','bawling','surprised','shock'))
 angry=any(x in name for x in ('angry','furious','frustrated','grit','evil','skeptical'))
 happy=any(x in name for x in ('happy','smile','smug','cocky','playful'))
 for cx in (318,706):
  d.ellipse((cx-120,280,cx+120,530),fill=white,outline=ink,width=25)
  d.ellipse((cx-49,344,cx+49,465),fill=ink);d.ellipse((cx-35,351,cx-3,386),fill=white);d.ellipse((cx+5,402,cx+20,418),fill=white)
  if worry: points=[(cx-125,235),(cx+112,195)] if cx<500 else [(cx-112,195),(cx+125,235)]
  elif angry: points=[(cx-120,195),(cx+120,245)] if cx<500 else [(cx-120,245),(cx+120,195)]
  else: points=[(cx-110,222),(cx,196),(cx+110,222)]
  d.line(points,fill=ink,width=30,joint='curve')
 if worry:
  d.ellipse((420,630,604,818),fill=ink);d.ellipse((465,744,557,804),fill=(221,72,75,255))
 elif happy:
  d.arc((350,500,674,820),0,180,fill=ink,width=32)
 else:d.arc((364,650,660,825),180,355,fill=ink,width=28)
 if 'cry' in name or 'bawl' in name:
  for cx in (318,706):d.polygon([(cx-30,505),(cx+30,505),(cx+53,773),(cx-26,803)],fill=(40,180,245,220))
 if 'sweat' in name or 'nervous' in name:d.ellipse((835,265,905,355),fill=(71,187,239,230),outline=ink,width=10)
 im.save('tex/'+name+'.png')
print('Generated',len(names),'bold vector faces')
