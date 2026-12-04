"""Packed 512px expression/viseme decals; energy-driven visemes are approximations."""
import bpy
import numpy as np

EXPRESSIONS=('grin','happy','shout','tired','angry','shock','smug','blink')
VISEMES=('m_closed','m_small_o','m_wide_ah','m_teeth_ee')

def face_image(expr, viseme=None, blink=False):
    if expr not in EXPRESSIONS or (viseme is not None and viseme not in VISEMES):
        raise ValueError((expr,viseme))
    blink=blink or expr=='blink'; mood='grin' if expr=='blink' else expr
    key='kit-face-'+expr+('-'+viseme if viseme else '')+('-blink' if blink and expr!='blink' else '')
    if key in bpy.data.images:return bpy.data.images[key]
    n=512; yy,xx=np.mgrid[0:n,0:n]; x=(xx+.5)/n; y=(yy+.5)/n
    rgba=np.zeros((n,n,4),np.float32)
    def paint(mask,color):rgba[mask]=color
    def ell(cx,cy,rx,ry):return ((x-cx)/rx)**2+((y-cy)/ry)**2<=1
    def seg(x1,y1,x2,y2,r):
        t=np.clip(((x-x1)*(x2-x1)+(y-y1)*(y2-y1))/max(1e-9,(x2-x1)**2+(y2-y1)**2),0,1)
        return (x-(x1+t*(x2-x1)))**2+(y-(y1+t*(y2-y1)))**2<r*r
    dark=(.035,.022,.028,1); white=(1,1,1,1)
    for cx in (.34,.66):
        if blink:paint(seg(cx-.065,.63,cx+.065,.63,.012),dark)
        elif mood=='happy':paint(seg(cx-.06,.60,cx,.67,.012)|seg(cx,.67,cx+.06,.60,.012),dark)
        elif mood=='shout':paint(seg(cx-.06,.68,cx+.06,.59,.012)|seg(cx+.06,.68,cx-.06,.59,.012),dark)
        else:
            paint(ell(cx,.63,.055,.10 if mood=='shock' else .092),dark);paint(ell(cx-.017,.67,.016,.019),white)
            if mood in ('tired','smug'):
                paint((abs(x-cx)<.068)&(y>.65)&(y<.74),(0,0,0,0));paint(seg(cx-.06,.65,cx+.06,.65,.01),dark)
        if mood!='happy':
            a,b=((.79,.73) if cx<.5 else (.73,.79)) if mood=='angry' else (.78,.78)
            paint(seg(cx-.065,a,cx+.065,b,.01),dark)
    mouth=viseme or ('m_teeth_ee' if mood in ('grin','happy','smug') else 'm_wide_ah' if mood in ('shout','shock') else 'm_closed')
    if mouth=='m_closed':paint(seg(.43,.35,.57,.35,.010),dark)
    elif mouth=='m_small_o':paint(ell(.5,.35,.052,.067),dark)
    elif mouth=='m_wide_ah':paint(ell(.5,.35,.13,.12),dark);paint(ell(.5,.32,.085,.045),(.95,.32,.36,1))
    else:
        outer=(abs(x-.5)<.19)&(abs(y-.36)<.075);inner=(abs(x-.5)<.178)&(abs(y-.36)<.058);paint(outer,dark);paint(inner,white)
        for v in (.39,.445,.5,.555,.61):paint((abs(x-v)<.004)&inner,dark)
    img=bpy.data.images.new(key,width=n,height=n,alpha=True);img.pixels.foreach_set(rgba.ravel());img.update();img.pack();return img
