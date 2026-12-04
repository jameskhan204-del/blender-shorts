"""Vector face atlas generated with NumPy only, packed in the .blend."""
import bpy
import numpy as np

EXPRESSIONS=('grin','happy','shout','tired','angry')

def face_image(expr):
    if expr not in EXPRESSIONS: raise ValueError(expr)
    key='kit-face-'+expr
    if key in bpy.data.images: return bpy.data.images[key]
    n=1024; yy,xx=np.mgrid[0:n,0:n]; x=(xx+.5)/n; y=(yy+.5)/n
    rgba=np.zeros((n,n,4),np.float32)
    def paint(mask,color): rgba[mask]=color
    def ellipse(cx,cy,rx,ry): return ((x-cx)/rx)**2+((y-cy)/ry)**2<=1
    def segment(x1,y1,x2,y2,r):
        t=np.clip(((x-x1)*(x2-x1)+(y-y1)*(y2-y1))/((x2-x1)**2+(y2-y1)**2),0,1)
        return (x-(x1+t*(x2-x1)))**2+(y-(y1+t*(y2-y1)))**2 < r*r
    dark=(.035,.022,.028,1); white=(1,1,1,1)
    if expr in ('grin','angry','tired'):
        for cx in (.34,.66):
            paint(ellipse(cx,.63,.055,.092),dark)
            paint(ellipse(cx-.017,.67,.017,.020),white)
            if expr=='tired':
                paint((x>cx-.065)&(x<cx+.065)&(y>.64)&(y<.73),(0,0,0,0)); paint(segment(cx-.055,.64,cx+.055,.64,.009),dark); paint(segment(cx-.045,.515,cx+.045,.515,.005),(.22,.12,.1,.7))
    elif expr=='happy':
        for cx in (.34,.66):
            paint(segment(cx-.06,.60,cx,.67,.012)|segment(cx,.67,cx+.06,.60,.012),dark)
    else:
        paint(segment(.26,.69,.39,.63,.014)|segment(.39,.63,.26,.57,.014)|segment(.74,.69,.61,.63,.014)|segment(.61,.63,.74,.57,.014),dark)
    if expr in ('grin','happy'):
        outer=(abs(x-.5)<.19)&(abs(y-.36)<.075); inner=(abs(x-.5)<.178)&(abs(y-.36)<.058); paint(outer,dark); paint(inner,white)
        for v in (.39,.445,.5,.555,.61): paint((abs(x-v)<.004)&inner,dark)
    elif expr=='shout': paint(ellipse(.5,.34,.13,.12),dark); paint(ellipse(.5,.33,.108,.09),(.95,.32,.36,1))
    else: paint(segment(.43,.34,.5,.37,.009)|segment(.5,.37,.57,.34,.009),dark)
    if expr in ('grin','angry'):
        for cx in (.34,.66):
            if expr=='angry': a,b=(.78,.73) if cx<.5 else (.73,.78)
            else: a,b=.77,.77
            paint(segment(cx-.065,a,cx+.065,b,.010),dark)
    small=rgba.reshape(512,2,512,2,4).mean(axis=(1,3))
    img=bpy.data.images.new(key,width=512,height=512,alpha=True); img.pixels.foreach_set(small.ravel()); img.update(); img.pack(); return img
