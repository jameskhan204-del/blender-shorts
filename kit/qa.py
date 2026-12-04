"""Conservative sampled QA; reports limitations rather than certifying all frames."""
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
from .camera import _clear,_head

def validate_scene(scene,cam,rigs,check_frames):
    old=scene.frame_current;warnings=[] if rigs else ['no character rigs: prop framing/occlusion needs separate review'];last={};moving={r['root'].name:False for r in rigs};cam_moving=False;previous_cam=None
    for f in check_frames:
        scene.frame_set(f);bpy.context.view_layer.update();cp=cam.matrix_world.translation.copy()
        if previous_cam is not None and (cp-previous_cam).length>1e-5:cam_moving=True
        previous_cam=cp
        for r in rigs:
            root=r['root'];head=_head(r);name=root.name
            if not _clear(scene,cp,head,r):warnings.append(f'frame {f}: {name} occluded')
            uv=world_to_camera_view(scene,cam,head)
            if uv.z<=0 or not (.03<=uv.x<=.97 and .25<=uv.y<=.97):warnings.append(f'frame {f}: {name} head outside safe zone ({uv.x:.2f},{uv.y:.2f})')
            pos=root.matrix_world.translation.copy();pel=r['pelvis'].matrix_world.translation.copy()
            ground=r.get('ground_z',0.0)
            if abs(pos.z-ground)>.05 and not r.get('jumping',False):warnings.append(f'frame {f}: {name} root z={pos.z:.3f}, ground={ground:.3f}')
            for leg in r['legs']:
                sole=next((o for o in leg.children if o.name.startswith('Sole')),None)
                if sole:
                    bottom=min((sole.matrix_world @ Vector(corner)).z for corner in sole.bound_box)
                    if bottom < ground-.05 or (bottom > ground+.05 and not (r.get('_travel') or r.get('jumping'))):warnings.append(f'frame {f}: {name} foot z={bottom:.3f}, ground={ground:.3f}')
            state=(pos,pel,tuple(r['arms'][0].rotation_euler),tuple(r['head'].rotation_euler))
            if name in last and (state[0]-last[name][0]).length+(state[1]-last[name][1]).length+sum(abs(a-b) for a,b in zip(state[2],last[name][2]))>1e-5:moving[name]=True
            last[name]=state
    if len(check_frames)>1 and not cam_moving:warnings.append('camera has no sampled movement')
    for n,m in moving.items():
        if len(check_frames)>1 and not m:warnings.append(f'{n} has no sampled movement')
    status='WARN' if warnings else 'PASS'
    print(f'QA {status}: {len(check_frames)} frames, {len(rigs)} rigs, {len(warnings)} warnings',flush=True)
    for warning in warnings:print('QA WARN:',warning,flush=True)
    scene.frame_set(old);return {'status':status,'frames':list(check_frames),'warnings':warnings,'camera_moving':cam_moving,'rigs_moving':moving}
