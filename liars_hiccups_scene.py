"""Liars Hiccups — 10-shot storyboard and workflow render entry point.

Whisper word boundaries and exact decoded duration are recorded in
liars_hiccups_timing.json. Frame 1 corresponds to audio time zero.
"""
import argparse, math, os, sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
import kit
from kit.geometry import box, cylinder, sphere, empty, line
from kit import materials as mat

FPS=24
TOTAL_FRAMES=962
PREVIEW_FRAMES_16=[1+round(i*(TOTAL_FRAMES-1)/15) for i in range(16)]
def frame(t): return 1+round(t*FPS)
CUTS=[1,frame(3.96),frame(8.58),frame(12.38),frame(15),frame(19.74),frame(25.58),frame(27.34),frame(34.02),frame(36.50),TOTAL_FRAMES+1]
DEMO=frame(6.50); HIC1=frame(11.86); HIC2=frame(14.54); MEGA=frame(27.00)

def shot_at(f):
    return max(i for i in range(10) if CUTS[i] <= f)

def cam(loc,target,lens=35,dof=False):
    d=bpy.data.cameras.new('Shot camera');o=bpy.data.objects.new('Shot camera',d);bpy.context.collection.objects.link(o);o.location=loc;o.rotation_euler=(Vector(target)-o.location).to_track_quat('-Z','Y').to_euler();d.lens=lens
    if dof:kit.set_dof(o,(Vector(target)-o.location).length,2.8)
    return o

def k(o,prop,f,value):
    setattr(o,prop,value);o.keyframe_insert(data_path=prop,frame=max(1,f))

def face(r,expr,f):kit.set_face(r,expr,max(1,f))

def hero(loc=(0,0,0)):
    r=kit.build_character('Red Hoodie',(.66,.02,.035),(.08,.18,.42),(.84,.59,.43),(.045,.028,.025),zipper=True);r['root'].location=loc
    # Parent existing spikes to one head-local pivot without changing their rest pose.
    head=r['head'];pivot=empty('Hic hair pivot',(0,0,.44),head)
    for o in list(head.children):
        if o.name.startswith('Hair spike'):
            o.parent=pivot;o.location.z-=.44
    r['hair_pivot']=pivot;return r

def make_npc(name,loc,col,outfit='collared',hair='short'):
    r=kit.build_character(name,col,(.15,.19,.27),(.78,.53,.38),(.34,.2,.11) if hair!='elder' else (.58,.60,.62),outfit=outfit,hair=hair);r['root'].location=loc;return r

def pop_text(text,loc,size=.45):
    bpy.ops.object.text_add(location=loc,rotation=(math.pi/2,0,math.pi));o=bpy.context.object;o.data.body=text;o.data.align_x='CENTER';o.data.align_y='CENTER';o.data.size=size;o.data.extrude=.025;o.data.bevel_depth=.008;o.data.materials.append(mat.glow('Comic letters',(1,.85,.15),1.5));return o

def torus(name,loc,major=.45,minor=.07,material=None,rot=(math.pi/2,0,0),parent=None):
    bpy.ops.mesh.primitive_torus_add(major_segments=32,minor_segments=10,location=loc,rotation=rot,major_radius=major,minor_radius=minor);o=bpy.context.object;o.name=name;o.parent=parent
    if material:o.data.materials.append(material)
    return o

def burst(r,t,mega=False):
    pivot=r['hair_pivot']
    for f,sc,z in ((t-3,1,.44),(t,2.4,.56),(t+5,1.6,.52),(t+12,1,.44)):
        k(pivot,'scale',f,(1,1,sc));k(pivot,'location',f,(0,0,z))
    face(r,'grin',t-2);face(r,'shout',t);face(r,'grin',t+12)
    # Head-local prop follows the character rather than floating in world space.
    ring=torus('Cyan shockwave',(0,.55,.25),.35,.035,mat.glow('Electric cyan',(.02,.75,1),3),parent=r['head'])
    text=pop_text('HIC!',(0,0,0));text.parent=r['head'];text.location=(.45,.58,.40);text.rotation_euler=(math.pi/2,0,math.pi)
    for o in (ring,text):
        k(o,'hide_render',1,True);k(o,'hide_render',t-1,True);k(o,'hide_render',t,False);k(o,'hide_render',t+10,True)
        for f,scale in ((t,(.15,)*3),(t+5,(2,)*3 if mega else (1.25,)*3),(t+10,(2.5,)*3 if mega else (1.6,)*3)):k(o,'scale',f,scale)

def tape(r):
    return box('Silver duct tape',(.38,.035,.085),(0,.265,.16),mat.metal('Duct tape',(.67,.70,.73)),r['head'],.008)

def scenery(kind='town'):
    kit.add_street(22,7)
    if kind in ('town','bridge'):
        kit.add_house((-6,-5,0),0,(.25,.65,.68),(.22,.30,.48),2)
        kit.add_house((6,-7,0),0,(.90,.48,.23),(.35,.17,.28),2)
        kit.add_tree((-5,2,0),.75,8);kit.add_tree((5,1,0),.8,12)
        kit.add_picket_fence((-5.1,-1,0),(-3.7,-1,0));kit.add_power_lines([(-4.7,-8),(-4.7,7)])

def school(sign='SCHOOL'):
    kit.add_brick_building((0,-4,0),0,8,3,5,sign)
    kit.add_tree((-4,0,0),.7,5);kit.add_tree((4,0,0),.7,7)

def crush(loc):
    r=make_npc('Crush',loc,(.95,.39,.61),'hoodie'); head=r['head']; neon=mat.fabric('Neon green hair',(.18,.94,.025))
    for o in list(head.children):
        if o.name.startswith('Hair cap'):o.hide_render=True
    for x,z,angle in ((-.16,.54,-.4),(-.04,.60,.3),(.09,.50,-.4),(.20,.57,.5)):
        box('Lopsided hair',(.13,.35,.25),(x,-.01,z),neon,head,.02,(0,angle,0))
    return r

def principal(loc):
    r=make_npc('Principal',loc,(.31,.61,.78),'collared','elder');head=r['head'];dark=mat.metal('Glasses',(.03,.03,.04))
    for x in (-.085,.085):torus('Glasses',(x,.248,.27),.065,.009,dark,parent=head)
    line('Bridge glasses',(-.025,.25,.27),(.025,.25,.27),.008,dark,head)
    box('Tie',(.075,.03,.32),(0,.225,.4),mat.fabric('Principal tie',(.12,.15,.3)),r['pelvis'])
    clip=box('Clipboard',(.32,.06,.43),(.10,.24,-.42),mat.wood('Clipboard wood'),r['arms'][1],.02)
    box('Clipboard paper',(.25,.01,.35),(0,.04,0),mat.fabric('Paper',(.94,.94,.9)),clip,.005)
    return r,clip

def mayor(loc):
    r=make_npc('Mayor',loc,(.04,.08,.25),'collared','short');head=r['head']
    for o in list(head.children):
        if o.name.startswith('Hair cap'):o.hide_render=True
    toupee=empty('Detachable toupee',(0,0,.45),head)
    box('Brown toupee',(.44,.38,.16),(0,0,.07),mat.fabric('Toupee brown',(.21,.08,.03)),toupee,.03)
    gold=mat.metal('Mayor gold',(1,.60,.04));torus('Gold chain',(0,.24,.54),.20,.025,gold,parent=r['pelvis']);cylinder('Medallion',.115,.05,(0,.27,.34),gold,r['pelvis'],(math.pi/2,0,0))
    return r,toupee

def bridge(blast):
    brown=mat.wood('Cardboard',(.53,.32,.14));silver=mat.metal('Crossing tape',(.68,.68,.65));pan=mat.fabric('Bridge gray',(.47,.52,.57));red=mat.fabric('Ceremonial ribbon',(.85,.02,.035))
    for x in (-2,2):
        for z in (.6,1.65,2.7):
            box('Cardboard box',(1.2,.6,1),(x,-2,z),brown)
            for angle in (-.75,.75):box('Cross tape',(.10,.06,1.2),(x,-1.66,z),silver,rot=(0,angle,0))
    box('Bridge span',(5.3,.75,.5),(0,-2,3.45),brown)
    panels=[]
    for s in (-1,1):
        o=box('Peeling facade',(1.35,.12,3.3),(s*2,-1.57,1.72),pan);panels.append(o)
        k(o,'location',blast-1,(s*2,-1.57,1.72));k(o,'rotation_euler',blast-1,(0,0,0));k(o,'location',blast+15,(s*4,-1,0.3));k(o,'rotation_euler',blast+15,(.4,s*.9,s*.5))
    o=box('Ribbon',(3,.05,.12),(0,-1.48,1.05),red);return panels

def build_shot(i):
    """Return camera and world for a shot. All shot objects remain independent."""
    mood=('day','day','day','day','golden','sunset','sunset','sunset','sunset','golden')[i]
    world=kit.set_mood(mood)
    if i==0:
        school('BAKERY');r=hero((0,0,0));donut=torus('Glowing blue donut',(.42,.45,1.65),.24,.09,mat.glow('Glowing icing',(.02,.58,1),4))
        k(donut,'hide_render',1,False);k(donut,'location',frame(.5),(.42,.45,1.65));k(donut,'location',frame(1.1),(.08,.31,1.75));k(donut,'hide_render',frame(1.38),True)
        kit.pose(r,frame(.5),arms=((.1,0,0),(1.0,0,-.4)));c=cam((1.5,5.2,2.15),(0,-.5,1.7),38,True)
    elif i==1:
        school('BAKERY');r=hero();burst(r,DEMO);c=cam((.65,3.5,1.95),(0,0,1.65),40,True)
    elif i==2:
        school();r=hero((-.65,0,0));other=crush((.65,0,0));face(other,'happy',CUTS[i]);burst(r,HIC1);face(other,'angry',HIC1+2)
        c=cam((0,5.2,2.0),(0,-.55,1.65),33)
    elif i==3:
        school();r=hero((-.65,0,0));p,clip=principal((.65,0,0));burst(r,HIC2);face(p,'shout',HIC2)
        k(clip,'rotation_euler',HIC2-1,(0,0,0));k(clip,'rotation_euler',HIC2+5,(-1.0,0,.4));kit.pose(p,HIC2,arms=((.3,0,0),(1.2,0,-.4)))
        c=cam((0,5.3,2.0),(0,-.4,1.65),33)
    elif i==4:
        scenery();r=hero((0,0,0));tape(r);r['head'].rotation_euler.x=.3
        for j,(x,col,outfit) in enumerate([(-1.3,(.15,.66,.74),'striped'),(1.2,(.7,.27,.8),'collared'),(2.2,(.88,.58,.12),'striped')]):
            n=make_npc('Laughing kid '+str(j),(x,-.35,0),col,outfit);face(n,'happy',CUTS[i]);kit.pose(n,CUTS[i],arms=((1.0,0,-.4),(.2,0,0)))
        kit.walk_cycle(r,CUTS[i],CUTS[i+1]-1);k(r['root'],'location',CUTS[i],(0,-.8,0));k(r['root'],'location',CUTS[i+1]-1,(0,.7,0));c=cam((-.5,6,2.7),(0,-2,1.6),29)
    elif i==5:
        scenery('bridge');bridge(MEGA);r,t=mayor((0,0,0));kit.pose(r,CUTS[i],arms=((1.1,0,-.5),(1.1,0,.5)))
        for j,x in enumerate((-1.4,1.4)):
            n=make_npc('Cheering kid '+str(j),(x,-.3,0),(.12,.6,.62) if j else (.73,.32,.62),'striped');face(n,'happy',CUTS[i]);kit.pose(n,CUTS[i],arms=((2.4,0,-.3),(2.4,0,.3)))
        c=cam((0,6,1.15),(0,-1.8,1.9),27)
    elif i==6:
        scenery('bridge');bridge(MEGA);r=hero();strip=tape(r);k(strip,'hide_render',CUTS[i],False);k(strip,'hide_render',frame(25.94),True);burst(r,MEGA,True);c=cam((.55,3.8,1.8),(0,0,1.68),38,True)
    elif i==7:
        scenery('bridge');bridge(CUTS[i]+4);r,t=mayor((0,0,0));face(r,'shout',CUTS[i]);kit.pose(r,CUTS[i],arms=((2.3,0,-.4),(2.3,0,.4)))
        k(t,'location',CUTS[i],(0,0,.45));k(t,'location',CUTS[i]+18,(0,0,3.3));k(t,'rotation_euler',CUTS[i],(0,0,0));k(t,'rotation_euler',CUTS[i]+18,(0,1.4,.8));c=cam((0,6,1.4),(0,-1.7,2.0),27)
        base=c.location.copy()
        for j,dx in enumerate((0,.12,-.12,.1,0)):k(c,'location',CUTS[i]+j*2,(base.x+dx,base.y,base.z))
    elif i==8:
        scenery();r,t=mayor((0,0,0));t.hide_render=True;face(r,'shout',CUTS[i]);kit.run_cycle(r,CUTS[i],CUTS[i+1]-1);k(r['root'],'location',CUTS[i],(0,-1.2,0));k(r['root'],'location',CUTS[i+1]-1,(0,2.2,0))
        for j,x in enumerate((-1.4,1.3,2.2,-2.2)):
            n=make_npc('Angry crowd '+str(j),(x,-2.5,0),(.7,.18+j*.08,.22+j*.10),'striped' if j%2 else 'collared');face(n,'angry',CUTS[i]);kit.run_cycle(n,CUTS[i],CUTS[i+1]-1)
            k(n['root'],'location',CUTS[i],(x,-2.5,0));k(n['root'],'location',CUTS[i+1]-1,(x,.7,0))
        c=cam((0,8,3.1),(0,-1,1.5),29)
    else:
        scenery();r=hero();cup=cylinder('Water cup',.13,.31,(.22,.31,1.43),mat.window_glass(False));water=cylinder('Blue water',.115,.03,(.22,.31,1.59),mat.glow('Water blue',(.12,.55,.83),.4))
        for o in (cup,water):k(o,'location',frame(36.8),tuple(o.location));k(o,'location',frame(37.2),(o.location.x-.18,o.location.y,o.location.z+.21))
        face(r,'grin',CUTS[i]);c=cam((.5,3.6,1.85),(0,0,1.67),42,True)
    return c,world

def build_scene(only_shot=None):
    bpy.ops.wm.read_factory_settings(use_empty=True);sc=kit.setup_render();sc.frame_start=1;sc.frame_end=TOTAL_FRAMES
    worlds={};cams={}
    for i in ([only_shot] if only_shot is not None else range(10)):
        before=set(bpy.data.objects); c,w=build_shot(i);objects=set(bpy.data.objects)-before;worlds[i]=w;cams[i]=c
        if only_shot is None:
            # Preserve keyed expression/prop visibility within this shot while
            # preventing faces, hair caps and effects leaking into other shots.
            sc.frame_set(CUTS[i])
            original={o:o.hide_render for o in objects if o.type!='CAMERA'}
            for o,value in original.items():
                if i>0:k(o,'hide_render',1,True)
                k(o,'hide_render',CUTS[i],value)
                if CUTS[i+1]<=TOTAL_FRAMES:k(o,'hide_render',CUTS[i+1],True)
            marker=sc.timeline_markers.new('Shot %02d'%i,frame=CUTS[i]);marker.camera=c
    if only_shot is not None:sc.camera=cams[only_shot];sc.world=worlds[only_shot]
    else:
        sc.camera=cams[0];sc.world=worlds[0]
        def switch_world(scene,*_):scene.world=worlds[shot_at(scene.frame_current)]
        bpy.app.handlers.frame_change_pre.append(switch_world)
    return sc

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preview','full'],default='preview');p.add_argument('--chunk',type=int,required=True);p.add_argument('--output-dir',default='build');a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []);assert 1<=a.chunk<=20
    output=Path(a.output_dir).resolve();output.mkdir(parents=True,exist_ok=True)
    if a.mode=='preview':
        if a.chunk<=16:
            i=a.chunk-1;f=PREVIEW_FRAMES_16[i];sc=build_scene(shot_at(f));sc.render.resolution_x=360;sc.render.resolution_y=640;sc.cycles.samples=int(os.getenv('PREVIEW_SAMPLES','6'));sc.cycles.max_bounces=int(os.getenv('PREVIEW_MAX_BOUNCES','2'));sc.render.image_settings.file_format='PNG';sc.frame_set(f);sc.render.filepath=str(output/f'shot_{i:02d}.png');bpy.ops.render.render(write_still=True)
        (output/f'demo_chunk_{a.chunk:02d}.txt').write_text('ok')
    else:
        sc=build_scene();sc.render.image_settings.file_format='PNG';sc.cycles.samples=int(os.getenv('FULL_CPU_SAMPLES','4'));sc.cycles.max_bounces=int(os.getenv('FULL_CPU_MAX_BOUNCES','1'))
        start=1+(a.chunk-1)*TOTAL_FRAMES//20;end=1+a.chunk*TOTAL_FRAMES//20
        for f in range(start,end):sc.frame_set(f);sc.render.filepath=str(output/f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
