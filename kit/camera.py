"""Relative 9:16 camera presets with sampled occlusion search and bounded drift.

Sampling cannot guarantee clearance between samples or solve an enclosed set;
validate_scene reports residual occlusions rather than silently claiming success.
"""
import math
import bpy
from mathutils import Vector


def _root(obj):
    while obj and obj.parent:obj=obj.parent
    return obj

def _head(r):return r['head'].matrix_world @ Vector((0,0,.23))

def _clear(scene,start,end,rig):
    direction=end-start;length=direction.length
    if length<1e-6:return True
    deps=bpy.context.evaluated_depsgraph_get();origin=start.copy();v=direction.normalized();remain=length
    for _ in range(40):
        hit,p,n,idx,obj,m=scene.ray_cast(deps,origin,v,distance=remain)
        if not hit:return True
        if _root(obj)==rig['root']:return True
        if obj.hide_render or obj.type!='MESH':
            advance=(p-origin).length+.01;origin+=v*advance;remain-=advance
            if remain<=0:return True
            continue
        return False
    return False

def _snapshot(rigs,f):
    scene=bpy.context.scene;scene.frame_set(f);bpy.context.view_layer.update();return [_head(r) for r in rigs]

def _preset(rigs,f0,f1,style,lens,offset=None):
    scene=bpy.context.scene;old=scene.frame_current
    pts=_snapshot(rigs,f0);center=sum(pts,Vector())/len(pts);center.z-=.48
    if len(rigs)>1:
        axis=pts[1]-pts[0];axis.z=0;axis.normalize();side=Vector((axis.y,-axis.x,0))
    else:
        side=rigs[0]['root'].matrix_world.to_quaternion()@Vector((0,1,0));side.z=0;side.normalize()
    if side.length<.1:side=Vector((0,1,0))
    span=max(((p-center).length for p in pts),default=.4);distance=max(3.8,(span+.45)*lens/20)
    if style=='close':distance=3.8
    if style=='low':distance=max(4.0,distance)
    if style=='chase':distance=max(7.5,distance)
    base=center+side*distance
    base.z=center.z+(.05 if style=='low' else .25 if style!='chase' else 1.05)
    if offset:base+=Vector(offset)
    # Try raised/side-stepped alternatives. Keep the dialogue side unchanged.
    candidates=[base]+[base+Vector((dx,dy,dz)) for dz in (0,.5,1,1.8) for dx,dy in ((.6,0),(-.6,0),(0,.6),(0,-.6),(1.2,0),(-1.2,0),(0,1.2),(0,-1.2))]
    checkpoints=[]
    for f in (f0,(f0+f1)//2,f1):
        these=_snapshot(rigs,f);middle=sum(these,Vector())/len(these);middle.z-=.48
        checkpoints.append((f,these,middle-center))
    chosen=base;best=-1;max_score=len(rigs)*len(checkpoints)
    for cand in candidates:
        clear=0
        for f,targets,shift in checkpoints:
            scene.frame_set(f);bpy.context.view_layer.update();position=cand+shift
            clear+=sum(_clear(scene,position,p,r) for r,p in zip(rigs,targets))
        if clear>best:chosen,best=cand,clear
        if clear==max_score:break
    scene.frame_set(f0);bpy.context.view_layer.update()
    d=bpy.data.cameras.new('Cinema '+style);d.lens=lens;d.sensor_width=48;camera=bpy.data.objects.new('Cinema '+style,d);bpy.context.collection.objects.link(camera)
    aim=bpy.data.objects.new('Camera aim '+style,None);bpy.context.collection.objects.link(aim);aim.location=center
    con=camera.constraints.new('TRACK_TO');con.target=aim;con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y'
    camera.location=chosen;camera.keyframe_insert(data_path='location',frame=f0)
    aim.keyframe_insert(data_path='location',frame=f0)
    end_pts=_snapshot(rigs,f1);endcenter=sum(end_pts,Vector())/len(end_pts);endcenter.z-=.48
    shift=endcenter-center;camera.location=chosen+shift-side*.08+Vector((.015,0,0));camera.keyframe_insert(data_path='location',frame=f1)
    aim.location=endcenter;aim.keyframe_insert(data_path='location',frame=f1)
    mid=(f0+f1)//2;camera.location=chosen+shift*.5+Vector((-.015,.01,0));camera.keyframe_insert(data_path='location',frame=mid)
    if best<max_score:print('WARN camera search residual occlusion',style,best,'/',max_score,flush=True)
    scene.frame_set(old);return camera

def cam_two_shot(a,b,f0,f1):return _preset([a,b],f0,f1,'two-shot',35)
def cam_ots(speaker,listener,f0,f1):
    scene=bpy.context.scene;old=scene.frame_current;camera=None;aim=None
    for f in (f0,f1):
        sp,lp=_snapshot([speaker,listener],f);axis=lp-sp;axis.z=0
        if axis.length<.01:raise ValueError('OTS subjects must be spatially separated')
        axis.normalize();side=Vector((axis.y,-axis.x,0));target=lp+Vector((0,0,-.18))
        choices=[sp-axis*1.2+side*d+Vector((0,0,.12)) for d in (.65,.85,1.1,1.4)]
        position=next((p for p in choices if _clear(scene,p,lp,listener)),choices[-1])
        if camera is None:
            data=bpy.data.cameras.new('Cinema ots');data.lens=35;data.sensor_width=48
            camera=bpy.data.objects.new('Cinema ots',data);bpy.context.collection.objects.link(camera)
            aim=bpy.data.objects.new('Camera aim ots',None);bpy.context.collection.objects.link(aim)
            con=camera.constraints.new('TRACK_TO');con.target=aim;con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y'
        camera.location=position+Vector((.015 if f==f1 else -.015,0,0));camera.keyframe_insert(data_path='location',frame=f)
        aim.location=target;aim.keyframe_insert(data_path='location',frame=f)
    scene.frame_set(old);return camera
def cam_low_angle(target,f0,f1):return _preset([target],f0,f1,'low',30)
def cam_closeup_punch(target,f0,f1,punch_f=None):
    cam=_preset([target],f0,f1,'close',35)
    if punch_f is not None:shake(cam,punch_f)
    return cam

def cam_chase(runner,chasers,f0,f1):return _preset([runner]+list(chasers),f0,f1,'chase',32)
def shake(cam,f_hit,dur=10,amp=.08):
    scene=bpy.context.scene;old=scene.frame_current
    for i in range(dur+1):
        f=f_hit+i;scene.frame_set(f);p=cam.location.copy();a=amp*(1-i/dur);p.x+=a*math.sin(i*2.3);p.z+=a*math.cos(i*1.7);cam.location=p;cam.keyframe_insert(data_path='location',frame=f)
    scene.frame_set(old)
