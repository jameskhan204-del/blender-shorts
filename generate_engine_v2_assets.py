"""Generate Engine V2 artwork with system Python + Pillow, not Blender Python."""
from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
import math
N=2048;S=N/1024
faces=['neutral','happy_open','smug','angry','shock_o','scared','sad_tired','eyes_closed','talk_open','laugh']
black=(17,17,23,255);white=(255,255,255,255);tongue=(244,91,131,255)
def point(p):return tuple(round(v*S) for v in p)
def ell(d,b,fill):d.ellipse(tuple(round(v*S) for v in b),fill=fill)
def line(d,pts,color=black,w=18):d.line([point(p) for p in pts],fill=color,width=round(w*S),joint='curve')
def curve(d,p0,p1,p2,color=black,w=18):
 pts=[]
 for i in range(41):
  t=i/40;pts.append(((1-t)**2*p0[0]+2*(1-t)*t*p1[0]+t*t*p2[0],(1-t)**2*p0[1]+2*(1-t)*t*p1[1]+t*t*p2[1]))
 line(d,pts,color,w)
def face(name):
 im=Image.new('RGBA',(N,N));d=ImageDraw.Draw(im)
 if name in ('happy_open','laugh'):
  for cx in (240,784):ell(d,(cx-65,552,cx+65,595),(238,109,135,85))
 for cx in (350,674):
  if name=='eyes_closed' or name=='laugh':curve(d,(cx-58,420),(cx,445),(cx+58,420),w=22)
  else:
   ey=399 if name in ('shock_o','scared') else 414
   ell(d,(cx-48,ey-82,cx+48,ey+82),black);ell(d,(cx-24,ey-56,cx-2,ey-34),white)
  if name=='angry':
   pts=[(cx-65,300 if cx<512 else 335),(cx+65,335 if cx<512 else 300)]
  elif name in ('shock_o','scared'):pts=[(cx-60,278),(cx+60,278)]
  elif name=='smug' and cx>512:pts=[(cx-63,285),(cx+63,292)]
  elif name=='sad_tired':pts=[(cx-60,298 if cx<512 else 320),(cx+60,320 if cx<512 else 298)]
  else:pts=[(cx-62,312),(cx+62,312)]
  line(d,pts,w=19)
 if name in ('happy_open','talk_open','laugh','shock_o'):
  if name=='shock_o':ell(d,(435,610,589,770),black);ell(d,(465,626,559,645),white);ell(d,(472,721,551,754),tongue)
  else:
   d.polygon([point(p) for p in [(345,622),(679,622),(656,708),(600,757),(512,777),(424,757),(368,708)]],fill=black)
   d.rounded_rectangle(tuple(round(v*S) for v in (365,633,659,661)),radius=10*S,fill=white);ell(d,(451,722,573,765),tongue)
 elif name in ('angry','sad_tired','scared'):curve(d,(376,715),(512,630),(648,715),w=22)
 elif name in ('happy_open','smug','neutral','eyes_closed'):
  curve(d,(365,635),(512,750),(659,635),w=22 if name!='neutral' else 16)
 return im.resize((1024,1024),Image.Resampling.LANCZOS)
Path('assets/faces').mkdir(parents=True,exist_ok=True)
for n in faces:face(n).save('assets/faces/'+n+'.png',optimize=True)
Path('assets/popups').mkdir(parents=True,exist_ok=True)
font=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',int(445*S))
for name,text,color in [('q_marks','???',(51,162,247,255)),('exclaim','!?',(255,207,47,255)),('alert','!',(255,77,65,255))]:
 im=Image.new('RGBA',(N,N));d=ImageDraw.Draw(im);bbox=d.textbbox((0,0),text,font=font,stroke_width=int(14*S));x=(N-(bbox[2]-bbox[0]))//2-bbox[0];y=(N-(bbox[3]-bbox[1]))//2-bbox[1];d.text((x,y),text,font=font,fill=color,stroke_width=int(14*S),stroke_fill=black);im.resize((1024,1024),Image.Resampling.LANCZOS).save('assets/popups/'+name+'.png',optimize=True)
im=Image.new('RGBA',(N,N));d=ImageDraw.Draw(im);d.rounded_rectangle((150,300,1870,1510),radius=300,fill=white,outline=black,width=45);d.polygon([(630,1470),(500,1790),(955,1500)],fill=white);d.line([(630,1470),(500,1790),(955,1500)],fill=black,width=45,joint='curve');im.resize((1024,1024),Image.Resampling.LANCZOS).save('assets/popups/speech_bubble.png',optimize=True)
