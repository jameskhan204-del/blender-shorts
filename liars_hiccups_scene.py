"""Liars Hiccups — 11-shot storyboard and workflow render entry point.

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
from liars_hiccups_scene_layout import make_layout

SCENE_LAYOUT=make_layout()

def layout_xy(shot,name):
    return next((x,y) for i,n,x,y,_,_ in SCENE_LAYOUT.characters if i==shot and n==name)

FPS=24
TOTAL_FRAMES=962
PREVIEW_FRAMES_16=[20,50,161,290,354,385,449,514,578,650,654,712,751,840,894,942]
def frame(t): return 1+round(t*FPS)
CUTS=[1,frame(3.96),frame(8.58),frame(12.38),frame(15),frame(19.74),frame(25.58),frame(27.34),frame(30.50),frame(33.0),frame(36.2),TOTAL_FRAMES+1]
DEMO=frame(6.50); HIC1=frame(11.86); HIC2=frame(14.54); MEGA=frame(27.00)
SHOT_RIGS=[]

def shot_at(f):
    return max(i for i in range(len(CUTS)-1) if CUTS[i] <= f)

def cam(loc,target,lens=35,dof=False,roll=0):
    # Tracking lives on the camera rig; the camera's local Z supplies Dutch roll.
    aim=empty('Camera target',target);rig=empty('Camera tracking rig',loc)
    con=rig.constraints.new('TRACK_TO');con.target=aim;con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y'
    d=bpy.data.cameras.new('Shot camera');o=bpy.data.objects.new('Shot camera',d);bpy.context.collection.objects.link(o);o.parent=rig;o.rotation_euler.z=math.radians(roll);d.lens=lens
    if dof:kit.set_dof(o,(Vector(target)-Vector(loc)).length,2.8)
    return o

def camera_path(c,points,targets,lens=35,sensor=48,dof=False):
    """Replace a preset's path with a deliberately staged smooth shot path."""
    aim=next(con.target for con in c.constraints if con.type=='TRACK_TO')
    c.animation_data_clear();aim.animation_data_clear();c.data.lens=lens;c.data.sensor_width=sensor
    for f,pos in points:k(c,'location',f,pos)
    for f,pos in targets:k(aim,'location',f,pos)
    for obj in (c,aim):
        for curve in obj.animation_data.action.fcurves:
            for key in curve.keyframe_points:key.interpolation='LINEAR'
    if dof:kit.set_dof(c,(Vector(points[0][1])-Vector(targets[0][1])).length,2.8)
    return c

def add_raised_arm_swing(rig,amount):
    # Offset the run cycle, retaining its alternating swing and grounded stride.
    for j,arm in enumerate(rig['arms']):
        if arm.animation_data and arm.animation_data.action:
            for curve in arm.animation_data.action.fcurves:
                if curve.data_path=='rotation_euler' and curve.array_index in (0,2):
                    delta=amount if curve.array_index==0 else (-.24 if j==0 else .24)
                    for point in curve.keyframe_points:
                        point.co.y+=delta;point.handle_left.y+=delta;point.handle_right.y+=delta

def on_bridge(rig):
    rig['ground_z']=.55
    return rig

def facing(r,target):
    dx=target[0]-r['root'].location.x;dy=target[1]-r['root'].location.y
    r['root'].rotation_euler.z=math.atan2(-dx,dy)

def k(o,prop,f,value):
    setattr(o,prop,value);o.keyframe_insert(data_path=prop,frame=max(1,f))

def face(r,expr,f):kit.set_face(r,expr,max(1,f))

def hero(loc=(0,0,0)):
    r=kit.build_character('Red Hoodie',(.66,.02,.035),(.08,.18,.42),(.84,.59,.43),(.045,.028,.025),zipper=True);r['root'].location=loc;SHOT_RIGS.append(r)
    # Parent existing spikes to one head-local pivot without changing their rest pose.
    head=r['head'];pivot=empty('Hic hair pivot',(0,0,.44),head)
    for o in list(head.children):
        if o.name.startswith('Hair spike'):
            o.parent=pivot;o.location.z-=.44
    r['hair_pivot']=pivot;return r

def make_npc(name,loc,col,outfit='collared',hair='short'):
    r=kit.build_character(name,col,(.15,.19,.27),(.78,.53,.38),(.34,.2,.11) if hair!='elder' else (.58,.60,.62),outfit=outfit,hair=hair);r['root'].location=loc;SHOT_RIGS.append(r);return r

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
    face(r,'grin',t-2);kit.hiccup(r,(t-1)/FPS,(t+11)/FPS,FPS);face(r,'grin',t+12)
    # Head-local prop follows the character rather than floating in world space.
    ring=torus('Cyan shockwave',(.12,.55,.80),.35,.035,mat.glow('Electric cyan',(.02,.75,1),3),parent=r['head'])
    text=pop_text('HIC!',(0,0,0));text.name='HIC text';text.parent=r['head'];text.location=(.42 if mega else .55,.58,.95);text.rotation_euler=(math.pi/2,0,math.pi)
    for o in (ring,text):
        k(o,'hide_render',1,True);k(o,'hide_render',t-1,True);k(o,'hide_render',t,False);k(o,'hide_render',t+10,True)
        for f,scale in ((t,(.15,)*3),(t+5,(1.2,)*3 if mega else (1.05,)*3),(t+10,(1.4,)*3 if mega else (1.25,)*3)):k(o,'scale',f,scale)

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
    box('Continuous 200m ground',(200,200,.20),(0,0,-.10),grass,bevel=0)
    kit.build_full_town_horizon()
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
    water,water_shader=mat.base('River turquoise',(.03,.50,.65),.16,.1);water_shader.inputs['Emission Color'].default_value=(.015,.25,.32,1);water_shader.inputs['Emission Strength'].default_value=.22
    # Continuous water channel is supplied by build_full_town_horizon().
    for x in (19.8,36.2):box('White foam bank',(.3,45,.04),(x,0,.1),white,bevel=.01)
    for j in range(16):
        x=20.4+(j*1.37)%15.0;y=(-1 if j%2 else 1)*(3.5+(j*3.73)%8)
        box('River sparkle',(.45,.04,.008),(x,y,.102),white,bevel=.005)
    box('Bridge road deck',(8,6,.14),(28,0,.48),asphalt,bevel=.01)
    for x,angle in ((22,-math.atan(.55/4)),(34,math.atan(.55/4))):box('Bridge approach ramp',(4.04,6,.12),(x,0,.275),asphalt,bevel=.01,rot=(0,angle,0))
    for x in (25,28,31):box('Bridge road stripe',(1.8,.12,.015),(x,0,.56),yellow,bevel=0)

def bridge(blast):
    brown=mat.wood('Corrugated cardboard',(.53,.32,.14));silver=mat.metal('X tape',(.68,.68,.65));pan=mat.base('Bridge panel gray',(.48,.55,.59))[0];red=mat.fabric('Ceremonial red',(.88,.02,.035))
    # Cardboard stacks support an elevated road; the facade falls away at the reveal.
    for side in (-1,1):
        line('Low bridge rail',(24,side*2.8,.95),(32,side*2.8,.95),.035,pan)
        for x in (24.5,26,27.5,29,30.5,32):
            for z in (.17,.37):
                box('Cardboard box',(1.3,.55,.20),(x,side*2.65,z),brown,bevel=.015)
                for angle in (-.75,.75):box('Cardboard X tape',(.035,.025,.22),(x,side*2.94,z),silver,rot=(0,angle,0))
            o=box('Detachable gray facade',(1.35,.08,.40),(x,side*3.0,.27),pan,bevel=.01)
            k(o,'location',blast-1,(x,side*3.0,.27));k(o,'rotation_euler',blast-1,(0,0,0))
            k(o,'location',blast+12,(x+(x-28)*.35,side*4.7,.16));k(o,'rotation_euler',blast+12,(side*.8,.6,.4))
    for side in (-1,1):
        ribbon=box('Ceremonial ribbon half',(.04,2.6,.12),(24.5,side*1.3,1.60),red,bevel=.005)
        k(ribbon,'location',MEGA-1,(24.5,side*1.3,1.60));k(ribbon,'location',MEGA+12,(24.5,side*2.3,.62));k(ribbon,'rotation_euler',MEGA-1,(0,0,0));k(ribbon,'rotation_euler',MEGA+12,(side*.55,0,side*.8))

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
    """Eleven time-aligned shots. The camera always derives from its subjects."""
    SHOT_RIGS.clear();f0,f1=CUTS[i],CUTS[i+1]-1
    mood=('day','day','day','day','golden','sunset','sunset','sunset','sunset','sunset','sunset')[i]
    world=mood_world(mood);speaker=None
    if i==0:
        r=hero((-25,-2,0));facing(r,(-23,1));speaker=r
        donut=torus('Hand-sized glowing cyan donut',(0,.10,-.54),.11,.04,mat.glow('Cyan donut',(.015,.72,1),5),parent=r['arms'][1])
        kit.pose(r,f0,arms=((.1,0,0),(2.25,0,.18)));kit.pose(r,frame(1.1),arms=((.1,0,0),(2.48,0,.30)))
        k(donut,'hide_render',f0,False);k(donut,'hide_render',frame(1.38),True)
        c=kit.cam_low_angle(r,f0,f1);c.data.sensor_width=54
    elif i==1:
        r=hero((-25,-2,0));facing(r,(-22,2));speaker=r;burst(r,DEMO)
        c=kit.cam_closeup_punch(r,f0,f1,DEMO);c.rotation_euler.z=math.radians(8)
    elif i==2:
        r=hero((-9.2,1.2,0));other=crush((-10.8,1.2,0));speaker=r
        facing(r,(-10.8,2.05));facing(other,(-9.2,2.05));face(other,'happy',f0);burst(r,HIC1);kit.react(other,HIC1+2,'angry',.04)
        kit.pose(other,f0,arms=((1.2,0,-.25),(.25,0,.15)))
        c=kit.cam_two_shot(r,other,f0,f1);c.data.sensor_width=60
    elif i==3:
        r=hero((-9.5,1.2,0));other,clip=principal((-7.8,1.2,0));speaker=r
        facing(r,(-7.8,2.1));facing(other,(-9.5,2.1));burst(r,HIC2);kit.react(other,HIC2,'shout',.04)
        kit.pose(other,f0,arms=((.35,0,0),(1.15,0,.22)));kit.pose(other,HIC2+5,arms=((-0.35,0,-.3),(.5,0,.35)))
        k(clip,'rotation_euler',HIC2-1,(0,0,0));k(clip,'rotation_euler',HIC2+5,(-1.0,0,.4))
        c=kit.cam_two_shot(other,r,f0,f1);c.data.sensor_width=60
    elif i==4:
        r=hero((2,2.6,0));speaker=r;tape(r);r['head'].rotation_euler.x=.16;crowd=[]
        for j,(name,col,outfit) in enumerate([('Kid A',(.15,.66,.74),'striped'),('Kid B',(.7,.27,.8),'collared'),('Kid C',(.88,.58,.12),'striped')]):
            x,y=layout_xy(5,name)
            n=make_npc('Laughing kid '+str(j),(x,y,0),col,outfit);facing(n,(4,2.6));face(n,'happy',f0);kit.talk_gestures(n,f0,f1);crowd.append(n)
        kit.ensure_spacing([layout_xy(5,n) for n in ('Kid A','Kid B','Kid C')],1.2)
        kit.walk_to(r,f0,f1,(2,2.6,0),(6.5,2.6,0));c=kit.cam_chase(r,[],f0,f1)
        pts=[];aim=[]
        for f,x in ((f0,2.0),((f0+f1)//2,4.25),(f1,6.5)):
            pts.append((f,(x+2.8,-.65,3.1)));aim.append((f,(x+.20,2.6,1.42)))
        camera_path(c,pts,aim,lens=38,sensor=72)
    elif i==5:
        r,t=mayor((25.5,.2,.55));on_bridge(r);facing(r,(22.2,-2.6));kit.talk_gestures(r,f0,f1)
        for j,loc in enumerate(((25.0,1.8,.55),(27.3,-.4,.55))):
            n=make_npc('Cheering kid '+str(j),loc,(.12,.6,.62) if j else (.73,.32,.62),'striped');on_bridge(n);facing(n,(26,0));face(n,'happy',f0);kit.talk_gestures(n,f0,f1)
        c=kit.cam_low_angle(r,f0,f1)
        # 30 degree orbit between the two designated ceremony thumbnails.
        center=Vector((25.5,.2,1.8));vector=Vector((-2.8,-4.8,0));pts=[];targets=[]
        for f,deg in ((f0,-15),(514,-15),(525,-10),(536,-5),(546,0),(557,5),(568,10),(578,15),(f1,15)):
            angle=math.radians(deg);x=vector.x*math.cos(angle)-vector.y*math.sin(angle);y=vector.x*math.sin(angle)+vector.y*math.cos(angle)
            pts.append((f,(center.x+x,center.y+y,3.1)));targets.append((f,tuple(center)))
        camera_path(c,pts,targets,lens=30,sensor=48)
    elif i==6:
        r=hero((24.2,-.5,.55));on_bridge(r);facing(r,(26.2,-2.5));speaker=r;strip=tape(r)
        k(strip,'hide_render',f0,False);k(strip,'hide_render',frame(25.94),True)
        held=box('Ripped silver tape',(.26,.03,.09),(0,.12,-.52),mat.metal('Ripped tape',(.67,.70,.73)),r['arms'][1],.008)
        k(held,'hide_render',f0,True);k(held,'hide_render',frame(25.94),False);kit.pose(r,frame(25.94),arms=((.1,0,0),(2.25,0,.3)))
        burst(r,MEGA,True);c=kit.cam_closeup_punch(r,f0,f1,MEGA)
    elif i==7:
        r,t=mayor((26.5,.3,.55));on_bridge(r);facing(r,(22,-3.2));face(r,'shout',f0);kit.talk_gestures(r,f0,f1)
        bpy.context.view_layer.update();p=t.matrix_world.translation.copy();end=p+Vector((.1,0,1.1))
        kit.throw_arc(t,frame(28.65),frame(29.85),p,end,3.6,8)
        k(t,'hide_render',frame(29.85),False);k(t,'hide_render',frame(30.45),True)
        c=kit.cam_low_angle(r,f0,f1);kit.shake(c,frame(28.65),10,.08)
    elif i==8:
        # Angled wide cutaway: actual deck, two rows of boxes and falling facade.
        root=empty('Reveal camera subject',(28,0,0));root.rotation_euler.z=math.pi;head=empty('Reveal focus',(0,0,.9),root)
        c=kit.cam_closeup_punch({'root':root,'head':head},f0,f1)
        camera_path(c,[(f0,(17.0,-15.0,1.10)),(f1,(17.5,-14.6,1.10))],[(f0,(28,0,.32)),(f1,(28,0,.32))],lens=22,sensor=64)
    elif i==9:
        r,t=mayor((14,0,0));t.hide_render=True
        for hair_piece in t.children:hair_piece.hide_render=True
        face(r,'shout',f0);kit.run_to(r,f0,f1,(14,0,0),(4,0,0));add_raised_arm_swing(r,1.4);crowd=[]
        # Plan samples are at the middle of the chase; shift to the start.
        mid_mayor_x=layout_xy(10,'Mayor')[0]; shift=14-mid_mayor_x
        chase_positions=[(layout_xy(10,n)[0]+shift,layout_xy(10,n)[1]) for n in ('Crowd A','Crowd B','Crowd C','Crowd D')]
        for j,(x,y) in enumerate(chase_positions):
            n=make_npc('Angry crowd '+str(j),(x,y,0),(.7,.18+j*.08,.22+j*.10),'striped' if j%2 else 'collared','elder' if j==2 else 'spiky' if j==3 else 'short')
            face(n,'angry',f0);kit.run_to(n,f0,f1,(x,y,0),(x-10,y,0));add_raised_arm_swing(n,1.0);crowd.append(n)
        kit.ensure_spacing([(14,0)]+chase_positions,1.2)
        c=kit.cam_chase(r,crowd,f0,f1);pts=[];targets=[]
        for f,x in ((f0,14.0),((f0+f1)//2,9.0),(f1,4.0)):
            pts.append((f,(x+.4,-6.2,2.35)));targets.append((f,(x+1.6,.2,1.30)))
        camera_path(c,pts,targets,lens=32,sensor=72)
    else:
        r=hero((5,-1,0));facing(r,(2,5));speaker=r;face(r,'smug',f0)
        glass,bsdf=mat.base('Translucent blue cup',(.08,.56,.82),.16);bsdf.inputs['Transmission Weight'].default_value=.85
        cup=cylinder('Small tilted water cup',.08,.18,(0,.11,-.56),glass,r['arms'][1],(.25,0,.1));kit.hold_prop(r,cup,'right')
        kit.pose(r,f0,arms=((.2,0,0),(1.0,0,.22)))
        kit.pose(r,frame(37.20),arms=((.2,0,0),(2.25,0,1.4)))
        kit.pose(r,frame(38.0),arms=((.2,0,0),(2.15,0,1.4)))
        kit.pose(r,frame(39.05),arms=((.2,0,0),(1.1,0,.18)))
        for f,z in ((f0,1.53),(frame(37.2),2.35),(frame(38.0),2.35),(frame(39.0),1.53),(frame(39.2),1.35),(frame(39.5),1.53)):
            k(r['look_tgt'],'location',f,(0,5,z))
        c=kit.cam_closeup_punch(r,f0,f1)
        camera_path(c,[(f0,(3.45,1.7,1.90)),(f1,(3.55,1.6,1.90))],[(f0,(5,-1,1.20)),(f1,(5,-1,1.20))],lens=42,sensor=48,dof=True)
    # Layers apply to every character; speech comes from the original narration.
    kit.live_idle(SHOT_RIGS,f0,f1)
    if speaker is not None:
        # Narrator VO is not character dialogue: no mouth keys.
        if i in (1,2,3):kit.talk_gestures(speaker,f0,f1)
    for j,rig in enumerate(SHOT_RIGS):kit.auto_blink(rig,f0,f1,seed=100*i+j)
    if i==10:
        # Explicit viseme and expression windows supersede RMS mouth keys during the sip and final smile.
        for f in range(frame(39.05),f1+1):face(r,'smug',f)
    if i in (1,2,3,6):
        for obj in r['head'].children:
            if obj.name.startswith(('Cyan shockwave','HIC text')):
                track=obj.constraints.new('TRACK_TO');track.target=c;track.track_axis='TRACK_Z';track.up_axis='UP_Y'
    if SHOT_RIGS:kit.add_rim_light(SHOT_RIGS[0],100,3)
    return c,world,list(SHOT_RIGS)

def build_scene(only_shot=None):
    bpy.ops.wm.read_factory_settings(use_empty=True);sc=kit.setup_render();kit.cinema_compositor(sc);sc.frame_start=1;sc.frame_end=TOTAL_FRAMES
    ground_and_town();bridge(CUTS[8])
    kit.add_ambient_life([o for o in sc.objects if o.type=='EMPTY' and o.name.startswith('Tree')],[],1,TOTAL_FRAMES)
    worlds={};cams={}
    for i in ([only_shot] if only_shot is not None else range(11)):
        sc.frame_set(CUTS[i]);before=set(bpy.data.objects); c,w,rigs=build_shot(i);objects=set(bpy.data.objects)-before;worlds[i]=w;cams[i]=c
        kit.validate_scene(sc,c,rigs,[CUTS[i],(CUTS[i]+CUTS[i+1]-1)//2,CUTS[i+1]-1])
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
    p=argparse.ArgumentParser();p.add_argument('--mode',choices=['preview','playblast','full'],default='preview');p.add_argument('--chunk',type=int,required=True);p.add_argument('--output-dir',default='build');a=p.parse_args(sys.argv[sys.argv.index('--')+1:] if '--' in sys.argv else []);assert 1<=a.chunk<=20
    output=Path(a.output_dir).resolve();output.mkdir(parents=True,exist_ok=True)
    if a.mode=='preview':
        if a.chunk<=16:
            i=a.chunk-1;f=PREVIEW_FRAMES_16[i];sc=build_scene(shot_at(f));sc.render.resolution_x=360;sc.render.resolution_y=640;sc.cycles.samples=int(os.getenv('PREVIEW_SAMPLES','6'));sc.cycles.max_bounces=int(os.getenv('PREVIEW_MAX_BOUNCES','2'));sc.render.image_settings.file_format='PNG';sc.frame_set(f);sc.render.filepath=str(output/f'shot_{i:02d}.png');bpy.ops.render.render(write_still=True)
        (output/f'demo_chunk_{a.chunk:02d}.txt').write_text('ok')
    else:
        sc=build_scene();sc.render.image_settings.file_format='PNG';sc.cycles.samples=int(os.getenv('FULL_CPU_SAMPLES','4'));sc.cycles.max_bounces=int(os.getenv('FULL_CPU_MAX_BOUNCES','1'))
        if a.mode=='playblast':
            sc.render.resolution_x=360;sc.render.resolution_y=640;sc.cycles.samples=2;sc.cycles.use_denoising=False;sc.cycles.max_bounces=1;sc.cycles.diffuse_bounces=1;sc.cycles.glossy_bounces=0
        start=1+(a.chunk-1)*TOTAL_FRAMES//20;end=1+a.chunk*TOTAL_FRAMES//20
        for f in range(start,end):sc.frame_set(f);sc.render.filepath=str(output/f'frame_{f:04d}.png');bpy.ops.render.render(write_still=True)
