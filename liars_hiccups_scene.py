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
    for f,sc,z in ((t-3,1,.44),(t,2.8,.56),(t+5,1.6,.52),(t+12,1,.44)):
        k(pivot,'scale',f,(1,1,sc));k(pivot,'location',f,(0,0,z))
    face(r,'grin',t-2);face(r,'shout',t);face(r,'grin',t+12)
    # Head-local prop follows the character rather than floating in world space.
    ring=torus('Cyan shockwave',(0,.55,.25),.35,.035,mat.glow('Electric cyan',(.02,.75,1),3),parent=r['head'])
    text=pop_text('HIC!',(0,0,0));text.parent=r['head'];text.location=(.45,.58,.40);text.rotation_euler=(math.pi/2,0,math.pi)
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
    for x in (-15,-5):kit.add_tree((x,-1.7,0),.85,int(abs(x)*5))
    kit.add_picket_fence((-15,3.2,0),(-11,3.2,0))
    for x,y,col,roof,rz in ((1,-7,(.14,.55,.68),(.18,.28,.45),0),(10,-7,(.93,.52,.22),(.39,.18,.24),0),(2,7,(.76,.36,.43),(.19,.28,.38),math.pi),(11,7,(.42,.67,.27),(.4,.20,.14),math.pi)):
        kit.add_house((x,y,0),rz,col,roof,2)
    for j,(x,y) in enumerate(((-1,-4.7),(13,-4.7),(-1,4.7),(14,4.7))):kit.add_tree((x,y,0),.7,20+j)
    kit.add_power_lines([(-2,-5.6),(11,-5.6),(20,-5.6)])
    kit.add_picket_fence((-.5,4.9,0),(4,4.9,0))
    # River crosses the x-directed road. Shallow opaque ground below the glossy water
    # avoids seeing sky beneath it while making blue channel/foam visible.
    water=mat.base('River turquoise',(.03,.50,.65),.16,.1)[0]
    box('Blue river channel 10m',(10,45,.06),(28,0,.065),water,bevel=0)
    for x in (22.8,33.2):box('White foam bank',(.3,45,.04),(x,0,.1),white,bevel=.01)
    for j in range(16):
        x=23.4+(j*1.37)%9.0;y=-10+(j*3.73)%20
        box('River sparkle',(.45,.04,.008),(x,y,.102),white,bevel=.005)
    box('Bridge road deck',(11,6,.24),(28,0,.20),asphalt,bevel=.02)
    for x in (24,28,32):box('Bridge road stripe',(2,.12,.015),(x,0,.33),yellow,bevel=0)

def bridge(blast):
    brown=mat.wood('Corrugated cardboard',(.53,.32,.14));silver=mat.metal('X tape',(.68,.68,.65));pan=mat.base('Bridge panel gray',(.48,.55,.59))[0];red=mat.fabric('Ceremonial red',(.88,.02,.035))
    # Shallow parabolic arch beams on both sides span the 10m water channel.
    for side in (-1,1):
        last=None
        for j in range(17):
            x=23+j*10/16;z=.42+1.5*(1-((x-28)/5)**2);p=(x,side*2.8,z)
            if last:line('Arched bridge beam',last,p,.13,pan)
            last=p
        for x in (24,26,28,30,32):
            z=.45+1.4*(1-((x-28)/5)**2)
            box('Cardboard box',(1.4,.35,.65),(x,side*2.65,z),brown,bevel=.015)
            for angle in (-.75,.75):box('Cardboard X tape',(.085,.035,.8),(x,side*2.87,z),silver,rot=(0,angle,0))
            o=box('Detachable gray facade',(1.45,.10,.72),(x,side*2.99,z),pan,bevel=.015)
            k(o,'location',blast-1,(x,side*2.99,z));k(o,'rotation_euler',blast-1,(0,0,0))
            k(o,'location',blast+16,(x+(x-28)*.5,side*4.5,.22));k(o,'rotation_euler',blast+16,(side*.8,.6,.4))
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
        c=cam((-28.0,1.7,1.0),(-25,-2,1.55),35,True)
    elif i==1:
        r=hero((-25,-2,0));facing(r,(-22,2));burst(r,DEMO)
        c=cam((-22.4,1.0,1.45),(-25,-2,1.70),42,True,8)
    elif i==2:
        r=hero((-10.9,-1,0));other=crush((-9.35,.3,0));facing(r,(-9.35,.3));facing(other,(-10.9,-1));face(other,'happy',CUTS[i]);burst(r,HIC1);face(other,'angry',HIC1+2)
        c=cam((-8.75,.95,1.85),(-10.8,-1,1.70),33,False)
    elif i==3:
        r=hero((-10.9,-.8,0));p,clip=principal((-9.2,.4,0));facing(r,(-9.2,.4));facing(p,(-10.9,-.8));burst(r,HIC2);face(p,'shout',HIC2)
        k(clip,'rotation_euler',HIC2-1,(0,0,0));k(clip,'rotation_euler',HIC2+5,(-1.0,0,.4));kit.pose(p,HIC2,arms=((.3,0,0),(1.2,0,-.4)))
        c=cam((-11.8,-1.55,1.1),(-9.2,.4,1.6),32)
    elif i==4:
        r=hero((4,-.5,0));facing(r,(0,2));tape(r);r['head'].rotation_euler.x=.2
        for j,(x,col,outfit) in enumerate([(3,(.15,.66,.74),'striped'),(5,(.7,.27,.8),'collared'),(7,(.88,.58,.12),'striped')]):
            n=make_npc('Laughing kid '+str(j),(x,3.8,0),col,outfit);facing(n,(4,-.5));face(n,'happy',CUTS[i]);kit.pose(n,CUTS[i],arms=((1.0,0,-.4),(.2,0,0)))
        kit.walk_cycle(r,CUTS[i],CUTS[i+1]-1);k(r['root'],'location',CUTS[i],(4,-.5,0));k(r['root'],'location',CUTS[i+1]-1,(2,0,0))
        c=cam((-2,5.4,2.3),(5,0,1.45),28);k(c.parent,'location',CUTS[i],(-2,5.4,2.3));k(c.parent,'location',CUTS[i+1]-1,(-3,5.4,2.3))
    elif i==5:
        r,t=mayor((26,0,.32));facing(r,(22,7));kit.pose(r,CUTS[i],arms=((1.1,0,-.5),(1.1,0,.5)))
        for j,loc in enumerate(((26.3,1.5,.32),(27.4,-1.3,.32))):
            n=make_npc('Cheering kid '+str(j),loc,(.12,.6,.62) if j else (.73,.32,.62),'striped');facing(n,(26,0));face(n,'happy',CUTS[i]);kit.pose(n,CUTS[i],arms=((2.4,0,-.3),(2.4,0,.3)))
        c=cam((21.5,10,.75),(28,0,3.1),28)
    elif i==6:
        r=hero((26,.5,.32));facing(r,(22,5));strip=tape(r);k(strip,'hide_render',CUTS[i],False);k(strip,'hide_render',frame(25.94),True)
        in_hand=box('Ripped silver tape',(.26,.03,.09),(0,.12,-.52),mat.metal('Ripped tape',(.67,.70,.73)),r['arms'][1],.008)
        k(in_hand,'hide_render',CUTS[i],True);k(in_hand,'hide_render',frame(25.94),False);kit.pose(r,frame(25.94),arms=((.1,0,0),(2.25,0,.3)))
        burst(r,MEGA,True);c=cam((23.1,3.9,1.35),(26,.5,1.9),38,True)
    elif i==7:
        r,t=mayor((26,0,.32));facing(r,(22,7));face(r,'shout',CUTS[i]);kit.pose(r,CUTS[i],arms=((2.3,0,-.4),(2.3,0,.4)))
        k(t,'location',CUTS[i],(0,0,.45));k(t,'location',CUTS[i]+18,(0,0,4.6));k(t,'rotation_euler',CUTS[i],(0,0,0));k(t,'rotation_euler',CUTS[i]+18,(0,1.4,.8));c=cam((21.5,10,1.1),(28,0,2.5),28)
        base=c.parent.location.copy()
        for j,dx in enumerate((0,.12,-.12,.1,0)):k(c.parent,'location',CUTS[i]+j*2,(base.x+dx,base.y,base.z))
    elif i==8:
        r,t=mayor((6,0,0));t.hide_render=True;face(r,'shout',CUTS[i]);facing(r,(0,0));kit.run_cycle(r,CUTS[i],CUTS[i+1]-1)
        k(r['root'],'location',CUTS[i],(6,0,0));k(r['root'],'location',CUTS[i+1]-1,(2,0,0))
        for j,(x,y) in enumerate(((9,-.8),(10,.8),(11,1.9),(11,-1.8))):
            n=make_npc('Angry crowd '+str(j),(x,y,0),(.7,.18+j*.08,.22+j*.10),'striped' if j%2 else 'collared');facing(n,(2,y));face(n,'angry',CUTS[i]);kit.run_cycle(n,CUTS[i],CUTS[i+1]-1)
            k(n['root'],'location',CUTS[i],(x,y,0));k(n['root'],'location',CUTS[i+1]-1,(x-4,y,0))
        c=cam((-1,7,4.5),(7,0,1.0),29)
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
