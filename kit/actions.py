"""Reusable animation primitives for the block rig. No physics solver required."""
import math
import bpy
from mathutils import Vector
from .rig import set_face

def _key(o,path,f,value,interp='BEZIER'):
    setattr(o,path,value);o.keyframe_insert(data_path=path,frame=f)
    if o.animation_data and o.animation_data.action:
        for c in o.animation_data.action.fcurves:
            for k in c.keyframe_points:
                if abs(k.co.x-f)<.01:k.interpolation=interp

def look_at(rig,target_pos,f0,f1):
    root=rig['root'];bpy.context.view_layer.update();target=Vector(target_pos);local=root.matrix_world.inverted()@target
    tgt=rig['look_tgt'];world=tgt.matrix_world.translation.copy();tgt.parent=None;tgt.location=world
    _key(tgt,'location',max(1,f0-3),world);_key(tgt,'location',f0,target)
    delta=target-root.matrix_world.translation;yaw=math.atan2(-delta.x,delta.y)
    _key(root,'rotation_euler',f0,root.rotation_euler.copy());_key(root,'rotation_euler',f1,(0,0,yaw))

def live_idle(rigs,f0,f1):
    for j,r in enumerate(rigs):
        pelvis=r['pelvis'];base=pelvis.location.copy();period=65+j*7
        for f in range(f0,f1+period//4,period//4):
            f=min(f,f1);phase=math.tau*(f-f0)/period+j*.8
            _key(pelvis,'location',f,(base.x+.012*math.sin(phase),base.y,base.z+.014*math.sin(phase)))
            if f==f1:break

def _travel(rig,f0,f1,p0,p1,stride,run):
    a,b=Vector(p0),Vector(p1);delta=b-a;dist=delta.length
    if f1<=f0:raise ValueError('f1 must follow f0')
    root=rig['root'];rig['_travel']=True;yaw=math.atan2(-delta.x,delta.y) if dist>1e-8 else root.rotation_euler.z
    _key(root,'rotation_euler',f0,(0,0,yaw),'LINEAR');_key(root,'location',f0,a,'LINEAR');_key(root,'location',f1,b,'LINEAR')
    cycles=dist/stride if dist else 0
    for f in range(f0,f1+1):
        phase=(f-f0)/(f1-f0)*cycles
        for j,leg in enumerate(rig['legs']):
            u=(phase+j*.5)%1
            local_y=stride*(.25-u) if u<.5 else stride*(-.25+(u-.5))
            lift=(.17 if run else .09)*math.sin(math.pi*(u-.5)*2) if u>=.5 else 0
            _key(leg,'location',f,((-1 if j==0 else 1)*.19,local_y,.75+lift),'LINEAR')
        if (f-f0)%3==0 or f==f1:
            swing=(.65 if run else .42)*math.sin(2*math.pi*phase)
            for j,arm in enumerate(rig['arms']):_key(arm,'rotation_euler',f,((1 if j==0 else -1)*swing,0,0))
    return {'distance':dist,'stride_length':stride,'cycles':cycles,'note':'linear grounded stance for straight paths'}

def walk_to(rig,f0,f1,p0,p1):return _travel(rig,f0,f1,p0,p1,.72,False)
def run_to(rig,f0,f1,p0,p1):return _travel(rig,f0,f1,p0,p1,1.2,True)

def talk_gestures(rig,f0,f1):
    for n,f in enumerate(range(f0,f1,32)):
        arm=rig['arms'][n%2];_key(arm,'rotation_euler',f,(.08,0,0));_key(arm,'rotation_euler',min(f+5,f1),(-.15,0,0));_key(arm,'rotation_euler',min(f+12,f1),(.65,0,.18))
        for fc in arm.animation_data.action.fcurves:
            for k in fc.keyframe_points:
                if abs(k.co.x-min(f+12,f1))<.01:k.interpolation='BACK';k.easing='EASE_OUT'
        _key(arm,'rotation_euler',min(f+24,f1),(.08,0,0))

def react(rig,f,emotion,jump=.12):
    set_face(rig,emotion,max(1,f));pelvis=rig['pelvis'];base=pelvis.location.copy()
    for df,z in ((-3,0),(0,0),(4,jump),(9,0)):_key(pelvis,'location',max(1,f+df),(base.x,base.y,base.z+z))

def hold_prop(rig,obj,hand):
    arm=rig['arms'][0 if hand in (0,'left') else 1];obj.parent=arm;obj.location=(0,.10,-.53);return obj

def throw_arc(obj,f0,f1,p0,p1,apex_z,spin):
    a,b=Vector(p0),Vector(p1);obj.parent=None
    for f in range(f0,f1+1):
        t=(f-f0)/max(1,f1-f0);pos=a.lerp(b,t);pos.z+=4*t*(1-t)*(apex_z-(a.z+b.z)/2)
        _key(obj,'location',f,pos,'LINEAR');_key(obj,'rotation_euler',f,(spin*t,spin*.7*t,spin*.4*t),'LINEAR')

def squash_stretch(obj,f,sx,sy,sz):
    base=obj.scale.copy()
    for df,v in ((-2,base),(0,Vector((sx,sy,sz))),(5,base)):_key(obj,'scale',max(1,f+df),v)
