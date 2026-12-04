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
PREVIEW_FRAMES_16=[20,50,161,290,354,385,449,514,578,652,654,662,712,840,920,952]
def frame(t): return 1+round(t*FPS)
CUTS=[1,frame(3.96),frame(8.58),frame(12.38),frame(15),frame(19.74),frame(25.58),frame(27.34),frame(34.02),frame(36.50),TOTAL_FRAMES+1]
DEMO=frame(6.50); HIC1=frame(11.86); HIC2=frame(14.54); MEGA=frame(27.00)

def shot_at(f):
    return max(i for i in range(10) if CUTS[i] <= f)

def cam(loc,target,lens=35,dof=False,roll=0):
    # Tracking lives on the camera rig; the camera's local Z supplies Dutch roll.
    aim=empty('Camera target',target);rig=empty('Camera tracking rig',loc)
    con=rig.constraints.new('TRACK_TO');con.target=aim;con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y'
    d=bpy.data.cameras.new('Shot camera');o=bpy.data.objects.new('Shot camera',d);bpy.context.collection.objects.link(o);o.parent=rig;o.rotation_euler.z=math.radians(roll);d.lens=lens
    if dof:kit.set_dof(o,(Vector(target)-Vector(loc)).length,2.8)
    return o

def facing(r,target):
    dx=target[0]-r['root'].location.x;dy=target[1]-r['root'].location.y
    r['root'].rotation_euler.z=math.atan2(-dx,dy)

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
    for f,sc,z in ((t-3,1,.44),(t,3.2,.56),(t+5,1.6,.52),(t+12,1,.44)):
        k(pivot,'scale',f,(1,1,sc));k(pivot,'location',f,(0,0,z))
    face(r,'grin',t-2);face(r,'shout',t);face(r,'grin',t+12)
    # Head-local prop follows the character rather than floating in world space.
    ring=torus('Cyan shockwave',(.12,.55,.80),.35,.035,mat.glow('Electric cyan',(.02,.75,1),3),parent=r['head'])
    text=pop_text('HIC!',(0,0,0));text.parent=r['head'];text.location=(.42 if mega else .55,.58,.95);text.rotation_euler=(math.pi/2,0,math.pi)
    for o in (ring,text):
        k(o,'hide_render',1,True);k(o,'hide_render',t-1,True);k(o,'hide_render',t,False);k(o,'hide_render',t+10,True)
        for f,scale in ((t,(.15,)*3),(t+5,(2,)*3 if mega else (1.25,)*3),(t+10,(2.5,)*3 if mega else (1.6,)*3)):k(o,'scale',f,scale)

def tape(r):
    return box('Silver duct tape',(.26,.03,.09),(0,.265,.16),mat.metal('Duct tape',(.67,.70,.73)),r['head'],.008)

def mood_world(mood):
    world=kit.set_mood(mood)
    if mood=='sunset':
        nodes=world.node_tree.nodes;links=world.node_tree.links
        tex=next(n for n in nodes if n.bl_idname=='ShaderNodeTexCoord')
        sep=next(n for n in nodes if n.bl_idname=='ShaderNodeSeparateXYZ')
        mapper=next(n for n in nodes if n.bl_idname=='ShaderNodeMapRange')
        ramp=next(n for n in nodes if n.bl_idname=='ShaderNodeValToRGB')
        # World coordinates use the incoming direction: flip it so higher sky
        # maps to larger ramp factors, instead of the previous constant horizon.
        flip=nodes.new('ShaderNodeMath');flip.operation='MULTIPLY';flip.inputs[1].default_value=-1
        links.new(tex.outputs['Normal'],sep.inputs[0]);links.new(sep.outputs['Z'],flip.inputs[0]);links.new(flip.outputs[0],mapper.inputs['Value'])
        mapper.inputs['From Min'].default_value=0;mapper.inputs['From Max'].default_value=1
        cr=ramp.color_ramp
        while len(cr.elements)>2:cr.elements.remove(cr.elements[-1])
        cr.elements[0].position=0;cr.elements[0].color=(1,.52,.16,1)
        cr.elements[1].position=.55;cr.elements[1].color=(.14,.06,.34,1)
        mid=cr.elements.new(.22);mid.color=(.82,.24,.44,1)
    return world

def ground_and_town():
    grass=kit.grass('Town grass');asphalt=kit.asphalt('Street asphalt');tiles=kit.sidewalk_tiles('Concrete paving')
    white=mat.base('White paint',(.95,.96,.92))[0];yellow=mat.base('Road gold',(1,.76,.04))[0]
    # Ground is a solid platform whose top is exactly z=0, continuous beneath every zone.
    box('Continuous 140m ground',(140,140,.20),(0,0,-.10),grass,bevel=0)
    box('East-west asphalt',(80,7,.04),(4,0,.02),asphalt,bevel=0)
    for x in range(-32,39,4):box('Road dash',(2,.13,.014),(x,0,.048),yellow,bevel=0)
    for sign in (-1,1):
        box('Raised curb',(80,.18,.20),(4,sign*3.5,.1),white,bevel=.02)
        box('Sidewalk',(80,1.6,.12),(4,sign*4.38,.06),tiles,bevel=.015)
    for x in (-15,-14.4,-13.8,-13.2,-12.6,-12):box('Crosswalk stripe',(.32,5,.015),(x,0,.05),white,bevel=0)
    # Bakery alley and courtyard connect onto the same sidewalks.
    box('Bakery alley tiles',(14,8,.06),(-25,-1.6,.03),tiles,bevel=0)
    kit.add_brick_building((-25,-7,0),0,10,4,6,'BAKERY')
    dumpster=mat.base('Dumpster green',(.04,.30,.13))[0]
    box('Dumpster',(1.6,.9,1.1),(-29,-2.5,.55),dumpster);box('Dumpster lid',(1.7,1,.12),(-29,-2.5,1.14),dumpster)
    for j in range(3):box('Wooden crate',(.72,.72,.72),(-21.5+j*.65,-2.6,.36+j*.2),mat.wood('Crate wood'),bevel=.02)
    kit.add_streetlamp((-29,-1,0),True)
    box('School courtyard tiles',(14,8,.06),(-10,-1.6,.03),tiles,bevel=0)
    kit.add_brick_building((-10,-7,0),0,10,4,6,'SCHOOL')
    for x in (-15,-5):kit.add_tree((x,-8.5,0),.85,int(abs(x)*5))
    kit.add_picket_fence((-15,3.2,0),(-11,3.2,0))
    for x,y,col,roof,rz in ((1,-8.5,(.14,.55,.68),(.18,.28,.45),0),(10,-8.5,(.93,.52,.22),(.39,.18,.24),0),(2,8.5,(.76,.36,.43),(.19,.28,.38),math.pi),(11,8.5,(.42,.67,.27),(.4,.20,.14),math.pi)):
        kit.add_house((x,y,0),rz,col,roof,2)
    for j,(x,y) in enumerate(((-1,-7.8),(13,-7.8),(-1,7.8),(14,7.8))):kit.add_tree((x,y,0),.7,20+j)
    kit.add_power_lines([(-2,-5.6),(11,-5.6),(20,-5.6)])
    kit.add_picket_fence((-.5,4.9,0),(4,4.9,0))
    # River crosses the x-directed road. Shallow opaque ground below the glossy water
    # avoids seeing sky beneath it while making blue channel/foam visible.
    water=mat.base('River turquoise',(.03,.50,.65),.16,.1)[0]
    for y in (-12.75,12.75):box('Blue river channel',(12,19.5,.06),(28,y,.065),water,bevel=0)
    for x in (21.8,34.2):box('White foam bank',(.3,45,.04),(x,0,.1),white,bevel=.01)
    for j in range(16):
        x=22.4+(j*1.37)%11.0;y=(-1 if j%2 else 1)*(3.5+(j*3.73)%8)
        box('River sparkle',(.45,.04,.008),(x,y,.102),white,bevel=.005)
    box('Bridge road deck',(8,6,.04),(28,0,.02),asphalt,bevel=.01)
    for x in (24,28,32):box('Bridge road stripe',(2,.12,.015),(x,0,.045),yellow,bevel=0)

def bridge(blast):
    brown=mat.wood('Corrugated cardboard',(.53,.32,.14));silver=mat.metal('X tape',(.68,.68,.65));pan=mat.base('Bridge panel gray',(.48,.55,.59))[0];red=mat.fabric('Ceremonial red',(.88,.02,.035))
    # Low rails and detachable panels remain below 0.45m, clear of characters.
    for side in (-1,1):
        line('Low bridge rail',(24,side*2.8,.40),(32,side*2.8,.40),.035,pan)
        for x in (24.5,26,27.5,29,30.5,32):
            box('Cardboard box',(1.3,.32,.30),(x,side*2.67,.205),brown,bevel=.015)
            for angle in (-.75,.75):box('Cardboard X tape',(.045,.035,.33),(x,side*2.86,.205),silver,rot=(0,angle,0))
            o=box('Detachable gray facade',(1.35,.08,.30),(x,side*2.94,.205),pan,bevel=.01)
            k(o,'location',blast-1,(x,side*2.94,.205));k(o,'rotation_euler',blast-1,(0,0,0))
            k(o,'location',blast+16,(x+(x-28)*.5,side*4.5,.14));k(o,'rotation_euler',blast+16,(side*.8,.6,.4))
    box('Bridge ceremonial ribbon',(.10,5.2,.12),(24.5,0,1.05),red,bevel=.01)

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

def build_shot(i):
    """Animated performance per shot; common town geometry is shared."""
    mood=('day','day','day','day','golden','sunset','sunset','sunset','sunset','golden')[i]
    world=mood_world(mood)
    if i==0:
        r=hero((-25,-2.0,0));facing(r,(-23,1))
        arm=r['arms'][1];donut=torus('Hand-sized glowing cyan donut',(0,.10,-.54),.11,.04,mat.glow('Cyan donut',(.015,.72,1),5),parent=arm)
        kit.pose(r,1,arms=((.1,0,0),(2.25,0,.18)));kit.pose(r,frame(1.1),arms=((.1,0,0),(2.48,0,.30)))
        k(donut,'hide_render',1,False);k(donut,'hide_render',frame(1.38),True)
        c=cam((-28.75,2.63,1.0),(-25,-3.2,2.1),35,True)
    elif i==1:
        r=hero((-25,-2,0));facing(r,(-22,2));burst(r,DEMO)
        c=cam((-22.4,1.0,1.45),(-25,-2,1.70),42,True,8)
    elif i==2:
        r=hero((-9.2,1.2,0));other=crush((-10.8,1.2,0));facing(r,(-10.8,.75));facing(other,(-9.2,.75));face(other,'happy',CUTS[i]);burst(r,HIC1);face(other,'angry',HIC1+2)
        c=cam((-10.0,-2.4,1.45),(-10.0,1.2,1.25),35);c.data.sensor_width=48
    elif i==3:
        r=hero((-9.5,1.2,0));p,clip=principal((-7.8,1.2,0));facing(r,(-7.8,.75));facing(p,(-9.5,.75));burst(r,HIC2);face(p,'shout',HIC2)
        k(clip,'rotation_euler',HIC2-1,(0,0,0));k(clip,'rotation_euler',HIC2+5,(-1.0,0,.4));kit.pose(p,HIC2,arms=((.3,0,0),(1.2,0,-.4)))
        c=cam((-8.6,-2.4,1.35),(-8.5,1.2,1.35),35);c.data.sensor_width=50
    elif i==4:
        r=hero((2.0,2.6,0));facing(r,(7.5,-1.2));tape(r);r['head'].rotation_euler.x=.2
        for j,(x,col,outfit) in enumerate([(2.8,(.15,.66,.74),'striped'),(4.5,(.7,.27,.8),'collared'),(6.2,(.88,.58,.12),'striped')]):
            n=make_npc('Laughing kid '+str(j),(x,4.2,0),col,outfit);facing(n,(4,2.6));face(n,'happy',CUTS[i]);kit.pose(n,CUTS[i],arms=((1.0,0,-.4),(.2,0,0)))
        kit.walk_cycle(r,CUTS[i],CUTS[i+1]-1);k(r['root'],'location',CUTS[i],(2,2.6,0));k(r['root'],'location',CUTS[i+1]-1,(6.5,2.6,0))
        c=cam((7.5,-1.2,1.45),(4.4,3.0,1.25),18)
    elif i==5:
        r,t=mayor((25.5,.2,0));facing(r,(22.2,-2.6));kit.pose(r,CUTS[i],arms=((1.1,0,-.5),(1.1,0,.5)))
        for j,loc in enumerate(((27.0,1.6,0),(28.0,1.4,0))):
            n=make_npc('Cheering kid '+str(j),loc,(.12,.6,.62) if j else (.73,.32,.62),'striped');facing(n,(26,0));face(n,'happy',CUTS[i]);kit.pose(n,CUTS[i],arms=((2.4,0,-.3),(2.4,0,.3)))
        c=cam((22.2,-2.6,1.25),(25.8,.4,1.55),30)
    elif i==6:
        r=hero((24.2,-.5,0));facing(r,(26.2,-2.5));strip=tape(r);k(strip,'hide_render',CUTS[i],False);k(strip,'hide_render',frame(25.94),True)
        in_hand=box('Ripped silver tape',(.26,.03,.09),(0,.12,-.52),mat.metal('Ripped tape',(.67,.70,.73)),r['arms'][1],.008)
        k(in_hand,'hide_render',CUTS[i],True);k(in_hand,'hide_render',frame(25.94),False);kit.pose(r,frame(25.94),arms=((.1,0,0),(2.25,0,.3)))
        burst(r,MEGA,True);c=cam((26.2,-2.5,1.40),(24.2,-.5,1.35),35,True);c.data.sensor_width=56
    elif i==7:
        r,t=mayor((26.5,.3,0));facing(r,(22,-3.2));face(r,'shout',CUTS[i]);kit.pose(r,CUTS[i],arms=((2.3,0,-.4),(2.3,0,.4)))
        k(t,'location',CUTS[i],(0,0,.45));k(t,'location',CUTS[i]+18,(0,0,1.65));k(t,'rotation_euler',CUTS[i],(0,0,0));k(t,'rotation_euler',CUTS[i]+18,(0,1.4,.8));c=cam((22.0,-3.2,1.55),(26.8,.2,1.45),30)
        base=c.parent.location.copy()
        for j,dx in enumerate((0,.12,-.12,.1,0)):k(c.parent,'location',CUTS[i]+j*2,(base.x+dx,base.y,base.z))
    elif i==8:
        r,t=mayor((11,0,0));t.hide_render=True
        for hair_piece in t.children:hair_piece.hide_render=True
        face(r,'shout',CUTS[i]);facing(r,(4,0));kit.run_cycle(r,CUTS[i],CUTS[i+1]-1)
        k(r['root'],'location',CUTS[i],(11,0,0));k(r['root'],'location',CUTS[i+1]-1,(9,0,0))
        for j,(x,y) in enumerate(((13,.8),(13.8,.4),(14.6,0),(15.5,-.5))):
            n=make_npc('Angry crowd '+str(j),(x,y,0),(.7,.18+j*.08,.22+j*.10),'striped' if j%2 else 'collared');facing(n,(4,y));face(n,'angry',CUTS[i]);kit.run_cycle(n,CUTS[i],CUTS[i+1]-1)
            k(n['root'],'location',CUTS[i],(x,y,0));k(n['root'],'location',CUTS[i+1]-1,(x-2,y,0))
        c=cam((5.5,-2.2,2.6),(11.5,0,1.1),32)
    else:
        r=hero((5,-1,0));facing(r,(2,5));face(r,'grin',CUTS[i]);arm=r['arms'][1]
        glass,bsdf=mat.base('Translucent blue cup',(.08,.56,.82),.16)
        bsdf.inputs['Transmission Weight'].default_value=.85
        cup=cylinder('Small tilted water cup',.08,.18,(0,.11,-.56),glass,arm,(.25,0,.1))
        kit.pose(r,CUTS[i],arms=((.2,0,0),(2.4,0,.25)));kit.pose(r,frame(37.34),arms=((.2,0,0),(1.0,0,.25)))
        c=cam((1.7,3.0,1.55),(5,-1,1.65),42,True)
    return c,world

def build_scene(only_shot=None):
    bpy.ops.wm.read_factory_settings(use_empty=True);sc=kit.setup_render();sc.frame_start=1;sc.frame_end=TOTAL_FRAMES
    ground_and_town();bridge(CUTS[7]+4)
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
