"""Portable, Blender-free XY scene plan and conservative geometric checks.

The registry describes a representative moment in each shot, not every frame.
It does not replace Blender ray casting, motion review or a horizon render.
"""
from dataclasses import dataclass, field
from pathlib import Path
import importlib.util, math, sys

@dataclass
class SceneLayout:
    name: str
    bounds: tuple = (-40, 45, -35, 35)
    roads: list = field(default_factory=list)       # (name,x,y,width,height)
    rivers: list = field(default_factory=list)
    buildings: list = field(default_factory=list)   # (name,x,y,width,height,color)
    trees: list = field(default_factory=list)       # (name,x,y,radius)
    characters: list = field(default_factory=list)  # (shot,name,x,y,facing_degrees,color)
    cameras: list = field(default_factory=list)     # (shot,x,y,target_x,target_y,horizontal_fov_degrees)
    horizon_radius: float = 0                      # modeled continuous perimeter


def _inside_polygon(p, poly):
    sign=None
    for a,b in zip(poly,poly[1:]+poly[:1]):
        cross=(b[0]-a[0])*(p[1]-a[1])-(b[1]-a[1])*(p[0]-a[0])
        if abs(cross)<1e-9: continue
        s=cross>0
        if sign is not None and s!=sign:return False
        sign=s
    return True

def _segments_cross(a,b,c,d):
    def orient(p,q,r):return (q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0])
    if max(a[0],b[0])<min(c[0],d[0]) or max(c[0],d[0])<min(a[0],b[0]) or max(a[1],b[1])<min(c[1],d[1]) or max(c[1],d[1])<min(a[1],b[1]):return False
    return orient(a,b,c)*orient(a,b,d)<=0 and orient(c,d,a)*orient(c,d,b)<=0

def _overlap(poly,shape):
    return (any(_inside_polygon(p,poly) for p in shape) or any(_inside_polygon(p,shape) for p in poly) or any(_segments_cross(a,b,c,d) for a,b in zip(poly,poly[1:]+poly[:1]) for c,d in zip(shape,shape[1:]+shape[:1])))

def cone(c):
    _,x,y,tx,ty,fov=c;dx=tx-x;dy=ty-y;d=math.hypot(dx,dy)
    if not d or not 0<fov<179:raise ValueError('Invalid camera cone '+str(c))
    w=d*math.tan(math.radians(fov/2));nx=-dy/d;ny=dx/d
    return [(x,y),(tx+nx*w,ty+ny*w),(tx-nx*w,ty-ny*w)]

def check_layout(layout,emit=True):
    """Check same-shot character positions and 2D footprints against FOV triangles.

    Horizon is an explicit declared radius; sky/hills and camera heights are not
    modelled, and time-varying movement must be validated separately.
    """
    errors=[]
    for i,a in enumerate(layout.characters):
        for b in layout.characters[i+1:]:
            if a[0]==b[0] and math.hypot(a[2]-b[2],a[3]-b[3])<1.1:
                errors.append(f'S{a[0]} overlap: {a[1]} and {b[1]}')
    for camera in layout.cameras:
        shot,x,y,tx,ty,fov=camera;tri=cone(camera)
        for name,bx,by,w,h,_ in layout.buildings:
            rect=[(bx-w/2,by-h/2),(bx+w/2,by-h/2),(bx+w/2,by+h/2),(bx-w/2,by+h/2)]
            if _overlap(tri,rect):errors.append(f'S{shot} cone blocked by building {name}')
        for name,bx,by,r in layout.trees:
            # circumscribed octagon is conservative
            poly=[(bx+r/math.cos(math.pi/8)*math.cos(math.tau*i/8),by+r/math.cos(math.pi/8)*math.sin(math.tau*i/8)) for i in range(8)]
            if _overlap(tri,poly):errors.append(f'S{shot} cone blocked by tree {name}')
        dx,dy=tx-x,ty-y;d=math.hypot(dx,dy);ux,uy=dx/d,dy/d
        background=any((bx-tx)*ux+(by-ty)*uy>0 and abs((bx-tx)*uy-(by-ty)*ux)<max(w,h)/2+d*math.tan(math.radians(fov/2)) for _,bx,by,w,h,_ in layout.buildings)
        if not background and (layout.horizon_radius<=0 or math.hypot(tx,ty)>=layout.horizon_radius):errors.append(f'S{shot} points at void: no declared background')
    if emit:
        print('\n'.join(errors) if errors else 'ALL PASS')
        print(f'Checked {len(layout.cameras)} shot samples, {len(layout.characters)} character positions; XY only, no motion or height validation.')
    return errors

def draw(layout,path='previews/minimap.png'):
    from PIL import Image,ImageDraw,ImageFont
    image=Image.new('RGB',(1400,1400),'#e9efe6');d=ImageDraw.Draw(image,'RGBA');xmin,xmax,ymin,ymax=layout.bounds
    margin=85;scale=min((1400-2*margin)/(xmax-xmin),(1400-2*margin)/(ymax-ymin));ox=(1400-(xmax-xmin)*scale)/2;oy=(1400-(ymax-ymin)*scale)/2
    def xy(x,y):return (ox+(x-xmin)*scale,1400-oy-(y-ymin)*scale)
    def rectangle(x,y,w,h):return [xy(x-w/2,y+h/2),xy(x+w/2,y-h/2)]
    try:font=ImageFont.truetype('DejaVuSans.ttf',15);small=ImageFont.truetype('DejaVuSans.ttf',12)
    except OSError:font=small=ImageFont.load_default()
    for x in range(math.ceil(xmin/5)*5,int(xmax)+1,5):d.line([xy(x,ymin),xy(x,ymax)],fill=(161,181,158,90),width=1);d.text((xy(x,ymin)[0]+2,1350),str(x),fill='#425744',font=small)
    for y in range(math.ceil(ymin/5)*5,int(ymax)+1,5):d.line([xy(xmin,y),xy(xmax,y)],fill=(161,181,158,90),width=1);d.text((24,xy(xmin,y)[1]-6),str(y),fill='#425744',font=small)
    for _,x,y,w,h in layout.rivers:d.rectangle(rectangle(x,y,w,h),fill='#5bbce2',outline='#267d9c',width=3)
    for _,x,y,w,h in layout.roads:d.rectangle(rectangle(x,y,w,h),fill='#4f565a',outline='#353b3c',width=2)
    for camera in layout.cameras:
        tri=cone(camera);d.polygon([xy(*p) for p in tri],fill=(255,215,55,45),outline=(225,158,0,180),width=2);d.text(xy(camera[1],camera[2]),'S'+str(camera[0]),fill='#624600',font=font,stroke_width=1,stroke_fill='#fff2b5')
    for name,x,y,w,h,color in layout.buildings:
        if not (xmin-3<x<xmax+3 and ymin-3<y<ymax+3):continue
        d.rectangle(rectangle(x,y,w,h),fill=color,outline='#253440',width=3);px,py=xy(x,y);d.text((px,py),name,anchor='mm',fill='#ffffff',font=small,stroke_width=1,stroke_fill='#192b36')
    for _,x,y,r in layout.trees:
        if not (xmin-3<x<xmax+3 and ymin-3<y<ymax+3):continue
        px,py=xy(x,y);a=r*scale;d.ellipse((px-a,py-a,px+a,py+a),fill='#4caa59',outline='#2e6538',width=2)
    for shot,name,x,y,angle,color in layout.characters:
        px,py=xy(x,y);dx=math.cos(math.radians(angle));dy=-math.sin(math.radians(angle));d.ellipse((px-5,py-5,px+5,py+5),fill=color,outline='#18252b',width=2);d.line((px,py,px+dx*18,py+dy*18),fill=color,width=3);d.text((px+7,py-10),f'{name} S{shot}',fill='#25313b',font=small,stroke_width=1,stroke_fill='#e9efe6')
    # Overview inset shows the entire 160m channel and perimeter beyond the
    # close-up map, without letting distant houses shrink the action area.
    inset=(1090,90,1320,320);d.rounded_rectangle(inset,8,fill=(237,246,235,245),outline=(64,84,72,255),width=2)
    def overview(x,y):return (1205+x*1.1,205-y*1.1)
    for _,x,y,w,h in layout.rivers:d.rectangle([overview(x-w/2,y+h/2),overview(x+w/2,y-h/2)],fill='#69bde0')
    for _,x,y,w,h in layout.roads:d.rectangle([overview(x-w/2,y+h/2),overview(x+w/2,y-h/2)],fill='#566164')
    for _,x,y,w,h,color in layout.buildings:
        px,py=overview(x,y);d.rectangle((px-3,py-3,px+3,py+3),fill=color,outline='#293d36')
    d.text((1100,98),'HORIZON OVERVIEW',fill='#314940',font=small)
    d.text((35,20),layout.name+'  |  XY BLUEPRINT  |  5 m grid',fill='#23383b',font=font);d.text((35,1370),'Representative shot positions; not a motion or 3D occlusion test.',fill='#425744',font=small)
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True);image.save(path);return path

def main():
    if len(sys.argv)!=2:raise SystemExit('Usage: python3 -m kit.minimap SCENE.py')
    scene=Path(sys.argv[1]);module=scene.with_name(scene.stem+'_layout.py')
    if not module.is_file():raise SystemExit('Scene needs a Blender-free companion '+str(module))
    spec=importlib.util.spec_from_file_location('_scene_layout',module);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);layout=m.make_layout();path=draw(layout);print('Wrote',path)
    if check_layout(layout):raise SystemExit(1)
if __name__=='__main__':main()
