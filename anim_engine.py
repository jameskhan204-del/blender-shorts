"""Reusable R6 animation primitives. No sets, props, costumes or story content.

Character faces point toward local -Y, Z is up. Use fresh materials supplied by
caller; animation functions key independent pivot transforms over frame ranges.
Face schedules are composited so blinking and dialogue never overwrite emotions.
"""
import bpy, bmesh, math, random, subprocess, array
from mathutils import Vector

EXPRESSIONS=('neutral','happy','smug','shock','panic','angry','crying','blink_closed','talk_open','talk_mid')

def material(name,color):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color[:3], color[3] if len(color)>3 else 1);m.use_nodes=True
    m.node_tree.nodes['Principled BSDF'].inputs['Base Color'].default_value=m.diffuse_color
    return m

def empty(name,parent=None,loc=(0,0,0)):
    o=bpy.data.objects.new(name,None);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;return o

def block(name,parent,loc,dimensions,mat,bevel=.035):
    mesh=bpy.data.meshes.new(name+'_mesh');bm=bmesh.new();bmesh.ops.create_cube(bm,size=1)
    for v in bm.verts:
        v.co.x*=dimensions[0];v.co.y*=dimensions[1];v.co.z*=dimensions[2]
    if bevel:
        bmesh.ops.bevel(bm,geom=list(bm.edges),offset=min(bevel,min(dimensions)*.49),segments=1,affect='EDGES')
    bm.to_mesh(mesh);bm.free();o=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(o);o.parent=parent;o.location=loc;mesh.materials.append(mat);return o

def _face_images():
    """Flush Roblox facial marks. Coordinates are metres on the head plane."""
    import numpy as np
    if bpy.data.images.get('R6Face_neutral'):return {n:bpy.data.images['R6Face_'+n] for n in EXPRESSIONS}
    n=512;y,x=np.mgrid[0:n,0:n];x=(x-n/2)/n*.66;y=(y-n/2)/n*.57
    def ellipse(cx,cy,rx,ry):return ((x-cx)/rx)**2+((y-cy)/ry)**2<=1
    imgs={}
    for name in EXPRESSIONS:
        rgba=np.zeros((n,n,4),dtype=np.float32);black=np.zeros((n,n),dtype=bool);shine=np.zeros_like(black)
        for cx in (-.135,.135):
            if name=='blink_closed':black|=(abs(y-.065)<.010)&(abs(x-cx)<.052)
            else:black|=ellipse(cx,.065,.040,.065);shine|=ellipse(cx-.010,.090,.009,.012)
            tilt=(-.5 if cx<0 else .5) if name=='angry' else 0
            high=.178 if name in ('shock','panic') else .151
            if name=='smug' and cx>0:high+=.025
            black|=(abs(y-(high+tilt*(x-cx)))<.012)&(abs(x-cx)<.062)
        if name in ('talk_open','shock','panic'):black|=ellipse(0,-.145,.105,.050)&(y<-.110)
        elif name=='talk_mid':black|=ellipse(0,-.145,.10,.022)
        elif name in ('angry','crying'):black|=(abs(y-(-.16-.65*x*x))<.011)&(abs(x)<.12)
        elif name in ('happy','smug'):black|=(abs(y-(-.165+.65*x*x))<.011)&(abs(x)<.14)
        else:black|=(abs(y+.155)<.010)&(abs(x)<.10)
        rgba[black]=[.012,.009,.015,1];rgba[shine]=[1,1,1,1]
        image=bpy.data.images.new('R6Face_'+name,width=n,height=n,alpha=True);image.pixels.foreach_set(rgba.ravel());image.pack();imgs[name]=image
    return imgs

def build_r6_character(name, location=(0,0,0), skin=(.91,.65,.45,1), torso_color=(.08,.4,.65,1), limb_color=(.15,.18,.28,1), hair_color=(.06,.035,.025,1), detail_color=(.82,.82,.72,1)):
    root=empty(name+'_Root',loc=location);bounce=empty(name+'_Root_Bounce',root);torso=empty(name+'_Torso_Pivot',bounce,(0,0,1.48))
    skinmat=material(name+'_skin',skin);shirt=material(name+'_torso',torso_color);limb=material(name+'_limb',limb_color)
    block(name+'_Torso',torso,(0,0,0),(1, .5, 1),shirt)
    hp=empty(name+'_Head_Pivot',torso,(0,0,.5))
    mesh=bpy.data.meshes.new(name+'_Head_mesh');bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=32,radius1=.38,radius2=.38,depth=.65);bmesh.ops.bevel(bm,geom=list(bm.edges),offset=.06,segments=1,affect='EDGES');bm.to_mesh(mesh);bm.free();head=bpy.data.objects.new(name+'_Head',mesh);bpy.context.collection.objects.link(head);head.parent=hp;head.location=(0,0,.325);head.data.materials.append(skinmat)
    hair=material(name+'_hair',hair_color); detail=material(name+'_clothing_detail',detail_color)
    block(name+'_HairTop',hp,(0,.015,.66),(.82,.79,.20),hair,.05)
    block(name+'_HairBack',hp,(0,.30,.42),(.76,.18,.54),hair,.04)
    for side in (-1,1):
        block(name+'_HairSide',hp,(side*.33,.04,.49),(.15,.54,.31),hair,.04)
        block(name+'_Collar',torso,(side*.21,-.264,.40),(.27,.035,.15),detail,.01)
        block(name+'_Cord',torso,(side*.10,-.268,.20),(.025,.025,.35),detail,.005)
    block(name+'_Zip',torso,(0,-.268,-.12),(.028,.025,.48),detail,.005)
    # Plane is tangent to the front of cylinder with a 15mm gap, and follows head pivot.
    mesh=bpy.data.meshes.new(name+'_Face_mesh');mesh.from_pydata([(-.5,-.5,0),(.5,-.5,0),(.5,.5,0),(-.5,.5,0)],[],[(0,1,2,3)]);mesh.uv_layers.new(name='UVMap');uv=mesh.uv_layers.active.data
    for loop,coords in zip(uv,[(0,0),(1,0),(1,1),(0,1)]):loop.uv=coords
    face=bpy.data.objects.new(name+'_Face',mesh);bpy.context.collection.objects.link(face);face.parent=hp;face.location=(0,-.395,.35);face.rotation_euler=(math.pi/2,0,0);face.scale=(.66,.57,1)
    images=_face_images(); faces={}
    for exp,image in images.items():
        m=bpy.data.materials.new(name+'_Face_'+exp);m.use_nodes=True;p=m.node_tree.nodes.get('Principled BSDF');tex=m.node_tree.nodes.new('ShaderNodeTexImage');tex.image=image;m.node_tree.links.new(tex.outputs['Color'],p.inputs['Base Color']);m.node_tree.links.new(tex.outputs['Alpha'],p.inputs['Alpha']);m.surface_render_method='DITHERED';faces[exp]=m
    # The face owns all materials; constant material-index switching avoids stacked planes.
    for m in faces.values():face.data.materials.append(m)
    joints={'root':root,'bounce':bounce,'torso':torso,'head':hp,'face':face,'expressions':faces,'emotion_keys':[(1,'neutral')], 'dialogue':[], 'blink':set()}
    for side,sgn in [('L',-1),('R',1)]:
        arm=empty(name+'_Arm_'+side,torso,(sgn*.74,0,.43));block(name+'_UpperArm_'+side,arm,(0,0,-.25),(.48,.48,.5),shirt)
        elbow=empty(name+'_Elbow_'+side,arm,(0,0,-.5));block(name+'_LowerArm_'+side,elbow,(0,0,-.25),(.48,.48,.5),skinmat)
        leg=empty(name+'_Leg_'+side,bounce,(sgn*.25,0,.98));block(name+'_UpperLeg_'+side,leg,(0,0,-.245),(.48,.48,.49),limb)
        knee=empty(name+'_Knee_'+side,leg,(0,0,-.49));block(name+'_LowerLeg_'+side,knee,(0,0,-.245),(.48,.48,.49),limb)
        block(name+'_Sole_'+side,knee,(0,-.035,-.455),(.49,.57,.08),detail,.012)
        block(name+'_PantsSeam_'+side,knee,(sgn*.15,-.247,-.24),(.025,.015,.35),detail,.005)
        for joint in (arm,elbow):
            lim=joint.constraints.new('LIMIT_ROTATION');lim.use_limit_x=True;lim.min_x=-1.4;lim.max_x=1.4;lim.use_limit_y=True;lim.min_y=-3.05;lim.max_y=3.05;lim.use_limit_z=True;lim.min_z=-.8;lim.max_z=.8;lim.owner_space='LOCAL'
        joints.update({'arm_'+side:arm,'elbow_'+side:elbow,'leg_'+side:leg,'knee_'+side:knee})
    return joints

def assert_no_character_overlap(chars,min_dist=1.35):
    for i,a in enumerate(chars):
        for b in chars[i+1:]:
            if (a['root'].matrix_world.translation-b['root'].matrix_world.translation).length < min_dist:raise ValueError('Characters too close: '+a['root'].name+' / '+b['root'].name)

def key(obj,frame,loc=None,rot=None,scale=None,easing='BEZIER'):
    for prop,val in [('location',loc),('rotation_euler',rot),('scale',scale)]:
        if val is not None:setattr(obj,prop,val);obj.keyframe_insert(data_path=prop,frame=frame)
    if obj.animation_data and obj.animation_data.action:
        for fc in obj.animation_data.action.fcurves:
            for p in fc.keyframe_points:
                if abs(p.co.x-frame)<.001:p.interpolation=easing;p.easing='EASE_OUT'

def _compose_face(c):
    if c.get('engine_version')==2:
        for patch in c['face_patches'].values():patch.animation_data_clear()
        aliases={'happy':'happy_open','shock':'shock_o','panic':'scared','crying':'sad_tired','blink_closed':'eyes_closed','talk_mid':'talk_open'}
        last=None
        for f in range(1,bpy.context.scene.frame_end+1):
            emotion='neutral'
            for start,expr in sorted(c['emotion_keys']):
                if start<=f:emotion=expr
            talking=next((w for w in c['dialogue'] if w[0]<=f<=w[1]),None)
            if talking:emotion=talking[2].get(f,'neutral')
            if f in c['blink'] and emotion not in ('panic','angry','blink_closed','shock'):emotion='eyes_closed'
            emotion=aliases.get(emotion,emotion)
            if emotion!=last:set_face(c,emotion,f);last=emotion
        return
    face=c['face'];face.data.animation_data_clear();end=bpy.context.scene.frame_end;last=None
    for f in range(1,end+1):
        emotion='neutral'
        for start,expr in sorted(c['emotion_keys']):
            if start<=f:emotion=expr
        talking=next((w for w in c['dialogue'] if w[0]<=f<=w[1]),None)
        if talking:emotion=talking[2].get(f,'neutral')
        if f in c['blink'] and emotion not in ('panic','angry','blink_closed','shock'):emotion='blink_closed'
        index=EXPRESSIONS.index(emotion)
        if index!=last:
            face.data.polygons[0].material_index=index;face.data.polygons[0].keyframe_insert('material_index',frame=f);last=index
    if face.data.animation_data and face.data.animation_data.action:
        for fc in face.data.animation_data.action.fcurves:
            for p in fc.keyframe_points:p.interpolation='CONSTANT'

def set_expression(c,frame,expression):
    valid=globals().get('V2_FACE_NAMES',())+EXPRESSIONS if c.get('engine_version')==2 else EXPRESSIONS
    if expression not in valid:raise ValueError(expression)
    c['emotion_keys']=[e for e in c['emotion_keys'] if e[0]!=frame]+[(frame,expression)];_compose_face(c)

def apply_auto_blink(c,start=1,end=None,seed=0):
    rng=random.Random(seed);f=start+rng.randint(55,75);end=end or bpy.context.scene.frame_end
    while f<=end:c['blink'].update((f,f+1));f+=rng.randint(55,75)
    _compose_face(c)

def apply_lip_sync(c,dialogue_windows,audio_path=None,frame_rms=None):
    samples=None
    if audio_path:
        raw=subprocess.check_output(['ffmpeg','-v','error','-i',audio_path,'-ac','1','-ar','24000','-f','s16le','-']);samples=array.array('h');samples.frombytes(raw)
    c['dialogue']=[];fps=bpy.context.scene.render.fps/bpy.context.scene.render.fps_base
    for a,b in dialogue_windows:
        if a<1 or b<a:raise ValueError('invalid dialogue window')
        seq={}
        for f in range(a,b+1):
            if samples is not None or frame_rms is not None:
                if frame_rms is not None:
                    if str(f) not in frame_rms: raise ValueError('Missing audio RMS for frame '+str(f))
                    amp=frame_rms[str(f)]
                else:
                    x=samples[int((f-1)*24000/fps):int(f*24000/fps)];amp=(sum(v*v for v in x)/max(1,len(x)))**.5/32768
                shape='talk_open' if amp>.08 else 'talk_mid' if amp>.015 else 'neutral'
            else:shape=('talk_open','talk_mid','neutral','talk_mid')[(f-a)//3%4]
            seq[f]=shape
        c['dialogue'].append((a,b,seq))
    _compose_face(c)

def anim_idle_breathe(c,start,end):
    for f in range(start,end+1,8):
        t=(f-start)/8;key(c['torso'],f,rot=(.025*math.sin(t),.025*math.sin(t*.7),.035*math.sin(t*.5)));key(c['head'],f,rot=(.015*math.sin(t*.8),.02*math.cos(t*.7),.015*math.sin(t*.5)));key(c['bounce'],f,loc=(0,0,.015*(1+math.sin(t))))

def aim_character_at(c,target,frame=None):
    root=c['root'];origin=root.location; dx=target[0]-origin.x;dy=target[1]-origin.y
    if math.hypot(dx,dy)<1e-8:return
    angle=math.atan2(dx,-dy)
    if frame is None:root.rotation_euler.z=angle
    else:
        root.rotation_euler.z=angle;root.keyframe_insert(data_path='rotation_euler',index=2,frame=frame)

def anim_walk_cycle(c,start,end,steps=24,move_to=None):
    if move_to is not None:
        origin=tuple(c['root'].location);aim_character_at(c,move_to,start);key(c['root'],start,loc=origin);key(c['root'],end,loc=move_to)
    else:
        # Infer an already-keyed horizontal movement vector when present.
        root=c['root'];action=root.animation_data.action if root.animation_data else None
        if action:
            curves={fc.array_index:fc for fc in action.fcurves if fc.data_path=='location'}
            pos=[curves[i].evaluate(start) if i in curves else root.location[i] for i in range(3)]
            dest=[curves[i].evaluate(end) if i in curves else root.location[i] for i in range(3)]
            if math.hypot(dest[0]-pos[0],dest[1]-pos[1])>1e-8:
                root.rotation_euler.z=math.atan2(dest[0]-pos[0],-(dest[1]-pos[1]));root.keyframe_insert(data_path='rotation_euler',index=2,frame=start)
    for f in range(start,end+1,steps//4):
        t=(f-start)*2*math.pi/steps;key(c['torso'],f,rot=(math.radians(6),0,math.radians(8)*math.sin(t)));key(c['bounce'],f,loc=(0,0,.045*(1-math.cos(2*t))))
        for side,sign in [('L',1),('R',-1)]:
            key(c['leg_'+side],f,rot=(sign*.55*math.sin(t),0,0));key(c['arm_'+side],f,rot=(-sign*.5*math.sin(t),0,0));key(c['knee_'+side],f,rot=(max(0,-sign*math.sin(t))*.65,0,0));key(c['elbow_'+side],f,rot=(-.2,0,0))
    for n in ('arm_L','arm_R','leg_L','leg_R','knee_L','knee_R','elbow_L','elbow_R'):key(c[n],end,rot=(0,0,0))
    key(c['torso'],end,rot=(0,0,0));key(c['bounce'],end,loc=(0,0,0))

def anim_talk_gestures(c,windows):
    for a,b in windows:
        for f in range(a,b+1,6):
            v=math.sin((f-a)*.28);key(c['arm_R'],f,rot=(-.5+.22*v,0,-.32));key(c['elbow_R'],f,rot=(-.85+.2*v,0,0));key(c['head'],f,rot=(.1*v,0,.06*v))
        for n in ('arm_R','elbow_R','head'):key(c[n],b+1,rot=(0,0,0))

def anim_shock_jump(c,start):
    """Crouch, spring, arch and land with a visible squash."""
    for f,z in [(start,0),(start+3,-.06),(start+7,.28),(start+10,.42),(start+16,0),(start+18,-.03),(start+21,0)]:
        key(c['bounce'],f,loc=(0,0,z),easing='BEZIER')
    for f,angle in [(start,0),(start+3,math.radians(10)),(start+10,math.radians(-12)),(start+18,math.radians(8)),(start+21,0)]:key(c['torso'],f,rot=(angle,0,0))
    for side,sgn in [('L',-1),('R',1)]:
        key(c['arm_'+side],start,rot=(0,0,0),easing='BACK');key(c['arm_'+side],start+7,rot=(0,-sgn*2.2,0));key(c['elbow_'+side],start+7,rot=(-.35,0,0))
        key(c['knee_'+side],start+3,rot=(.3,0,0));key(c['knee_'+side],start+10,rot=(0,0,0));key(c['knee_'+side],start+18,rot=(.25,0,0));key(c['knee_'+side],start+21,rot=(0,0,0))
    set_expression(c,start,'shock')

def anim_panic_headgrab(c,start,end):
    for side,sgn in [('L',-1),('R',1)]:key(c['arm_'+side],start,rot=(0,-sgn*2.65,0));key(c['elbow_'+side],start,rot=(0,-sgn*1.45,0))
    for side,sgn in [('L',-1),('R',1)]:key(c['arm_'+side],end,rot=(0,-sgn*2.65,0));key(c['elbow_'+side],end,rot=(0,-sgn*1.45,0))
    for f in range(start,end+1,3):key(c['head'],f,rot=(0,.07*math.sin(f*2),.08*math.sin(f*2)))
    set_expression(c,start,'panic')

def anim_point_accuse(c,start,end):
    if end<start+9:raise ValueError('Point needs 8-frame anticipation')
    key(c['torso'],start,rot=(0,0,0),easing='BACK');key(c['torso'],start+8,rot=(math.radians(12),0,math.radians(-18)))
    key(c['torso'],end-8,rot=(math.radians(12),0,math.radians(-18)));key(c['torso'],end,rot=(0,0,0))
    key(c['arm_R'],start,rot=(0,0,0),easing='BACK');key(c['arm_R'],start+8,rot=(-1.25,0,-.2));key(c['arm_R'],end-8,rot=(-1.25,0,-.2));key(c['arm_R'],end,rot=(0,0,0))
    key(c['elbow_R'],start,rot=(0,0,0));key(c['elbow_R'],start+8,rot=(-.1,0,0));key(c['elbow_R'],end,rot=(0,0,0))

def anim_lean_inspect(c,start,end):
    key(c['torso'],start,rot=(.3,0,.12));key(c['head'],start,rot=(-.18,0,-.12));key(c['torso'],end,rot=(0,0,0));key(c['head'],end,rot=(0,0,0))

def anim_celebrate_bounce(c,start,end):
    set_expression(c,start,'happy')
    for side,sgn in [('L',-1),('R',1)]:key(c['arm_'+side],start,rot=(0,-sgn*2.35,0),easing='BACK');key(c['elbow_'+side],start,rot=(0,0,0))
    for f in range(start,end+1,5):key(c['bounce'],f,loc=(0,0,.13 if ((f-start)//5)%2 else 0))

def camera_engine(cam,shots,drift=.018):
    """shots: [(frame, location, target, lens), ...], ease-out plus micro drift."""
    for f,loc,target,lens in shots:
        cam.location=loc;cam.rotation_euler=(Vector(target)-Vector(loc)).to_track_quat('-Z','Y').to_euler();key(cam,f,loc=loc,rot=cam.rotation_euler,easing='BEZIER');cam.data.lens=lens;cam.data.keyframe_insert('lens',frame=f)
    for fc in cam.animation_data.action.fcurves:
        for p in fc.keyframe_points:p.handle_left_type='AUTO_CLAMPED';p.handle_right_type='AUTO_CLAMPED'
    for axis in (0,2):
        fc=next(fc for fc in cam.animation_data.action.fcurves if fc.data_path=='location' and fc.array_index==axis);mod=fc.modifiers.new('NOISE');mod.strength=drift;mod.scale=21;mod.phase=axis*19

# Shot-local visibility. Collection.hide_render itself is not animatable in
# Blender 4.2; a frame handler applies the collection-level switch, and each
# member also receives constant visibility keys so non-handler rendering is safe.
def isolate_shot_collections(scene, shots):
    """shots is [(collection, first_frame, last_frame), ...]."""
    ranges=[]
    for coll,first,last in shots:
        if first<1 or last<first: raise ValueError('Invalid shot range')
        coll['shot_first']=int(first);coll['shot_last']=int(last);ranges.append(coll)
        for obj in list(coll.all_objects):
            if obj.get('v2_face_patch'):
                # Preserve expression switches inside the shot, combine with shot hiding.
                fc=next((f for f in obj.animation_data.action.fcurves if f.data_path=='hide_render'),None) if obj.animation_data and obj.animation_data.action else None
                at_first=bool(round(fc.evaluate(first))) if fc else obj.hide_render
                at_last=bool(round(fc.evaluate(last))) if fc else obj.hide_render
                schedule=((1,True),(max(1,first-1),True),(first,at_first),(last,at_last),(last+1,True)) if first>1 else ((first,at_first),(last,at_last),(last+1,True))
            else:schedule=((1,first>1),(max(1,first-1),first>1),(first,False),(last,False),(last+1,True))
            for frame, hidden in schedule:
                for prop in ('hide_render','hide_viewport'):
                    setattr(obj,prop,hidden);obj.keyframe_insert(data_path=prop,frame=frame)
            for fc in obj.animation_data.action.fcurves:
                if fc.data_path in ('hide_render','hide_viewport'):
                    for kp in fc.keyframe_points:kp.interpolation='CONSTANT'
    def switch(scene, depsgraph=None):
        for coll in ranges:coll.hide_render=not (coll['shot_first']<=scene.frame_current<=coll['shot_last'])
    switch(scene)
    bpy.app.handlers.frame_change_pre.append(switch)
    return switch


def smooth_by_angle(obj, angle=math.radians(35)):
    if obj.type!='MESH': return
    for face in obj.data.polygons:face.use_smooth=True
    mod=obj.modifiers.new('Smooth curved surfaces, preserve sharp angles','EDGE_SPLIT')
    mod.use_edge_angle=True;mod.split_angle=angle


def attach_to_hand(character, prop, offset=(0,0,0)):
    """Attach under a named hand socket on the right elbow pivot."""
    socket=character.get('hand_R_socket')
    if socket is None:
        socket=empty(character['root'].name+'_Hand_R_Socket',character['elbow_R'],(0,0,-.5))
        character['hand_R_socket']=socket
    prop.parent=socket;prop.matrix_parent_inverse.identity();prop.location=offset
    return socket


def anim_throw_arc(prop, first, last, target, peak_z, spin=2*math.pi, character=None):
    """Key an exact 3D quadratic trajectory at each frame in world space.

    Parent may continue to move: compensate using its evaluated inverse so the
    release is seamless. peak_z is the world Z at the midpoint of the arc.
    """
    if last<=first:raise ValueError('throw duration must be positive')
    scene=bpy.context.scene;original=scene.frame_current
    if character is not None:
        # Six frames back, six forward to release.
        key(character['torso'],first-12,rot=(0,0,0));key(character['torso'],first-6,rot=(math.radians(-14),0,math.radians(25)),easing='BACK');key(character['torso'],first,rot=(math.radians(18),0,math.radians(-25)))
        key(character['bounce'],first-12,loc=(0,0,0));key(character['bounce'],first-6,loc=(0,0,-.045));key(character['bounce'],first,loc=(0,0,0))
        for side in ('L','R'):
            key(character['knee_'+side],first-12,rot=(0,0,0));key(character['knee_'+side],first-6,rot=(.28,0,0));key(character['knee_'+side],first,rot=(0,0,0))
        key(character['arm_R'],first-12,rot=(.7,0,.2));key(character['arm_R'],first-6,rot=(.9,0,.25),easing='BACK');key(character['arm_R'],first,rot=(-1.3,0,-.2))
        key(character['elbow_R'],first-12,rot=(-1,0,0));key(character['elbow_R'],first-6,rot=(-1.0,0,0));key(character['elbow_R'],first,rot=(-.12,0,0))
    scene.frame_set(first);bpy.context.view_layer.update();start=prop.matrix_world.translation.copy();target=Vector(target)
    if peak_z<=max(start.z,target.z):raise ValueError('peak_z must exceed endpoints')
    for f in range(first,last+1):
        scene.frame_set(f);bpy.context.view_layer.update();t=(f-first)/(last-first)
        pos=start.lerp(target,t);pos.z+=4*(peak_z-(start.z+target.z)/2)*t*(1-t)
        if prop.parent:
            pos=prop.parent.matrix_world.inverted() @ pos
        prop.location=pos;prop.rotation_euler=(spin*t,spin*t*.5,spin*t)
        prop.keyframe_insert(data_path='location',frame=f);prop.keyframe_insert(data_path='rotation_euler',frame=f)
    for fc in prop.animation_data.action.fcurves:
        if fc.data_path in ('location','rotation_euler'):
            for kp in fc.keyframe_points:kp.interpolation='LINEAR'
    scene.frame_set(original)


def assert_motion_alive(scene, commands, max_seconds=1.0):
    """Check evaluated world transforms for every declared commanded movement.

    Each command: (label, object, start, end, kind), where kind is translation,
    rotation, or either.  Sample five evaluated frames per interval, including the middle, so a
    returning gesture is detected if its sampled pose changes. Fails on budget overrun or missing motion.
    """
    import time
    if not commands: raise AssertionError('No commanded motions registered')
    start_time=time.perf_counter();original=scene.frame_current;measure={}
    frames=sorted(set(a+(b-a)*k//4 for _,_,a,b,_ in commands for k in range(5)))
    for f in frames:
        scene.frame_set(f);bpy.context.view_layer.update();deps=bpy.context.evaluated_depsgraph_get()
        for idx,(_,obj,a,b,kind) in enumerate(commands):
            if a<=f<=b:
                matrix=obj.evaluated_get(deps).matrix_world;loc=matrix.translation.copy();rot=matrix.to_quaternion()
                measure.setdefault(idx,[]).append((loc,rot))
    for i,(label,obj,a,b,kind) in enumerate(commands):
        values=measure.get(i,[])
        if len(values)<2:raise AssertionError(label+': insufficient evaluated samples')
        p0,q0=values[0];trans=max((p-p0).length for p,q in values);angle=max(min(q0.rotation_difference(q).angle,2*math.pi-q0.rotation_difference(q).angle) for p,q in values)
        if kind=='translation':ok=trans>=.15
        elif kind=='rotation':ok=angle>=math.radians(15)
        elif kind=='either':ok=trans>=.15 or angle>=math.radians(15)
        else:raise ValueError('unknown motion kind '+kind)
        if not ok:raise AssertionError('%s frozen: %.3fm %.1fdeg'%(label,trans,math.degrees(angle)))
        print('MOTION OK',label,'%.3fm %.1fdeg'%(trans,math.degrees(angle)),flush=True)
    scene.frame_set(original);elapsed=time.perf_counter()-start_time
    print('MOTION CHECK evaluated %d frames in %.3fs'%(len(frames),elapsed),flush=True)
    if elapsed>max_seconds:raise TimeoutError('Motion check exceeded %.2fs budget: %.3fs'%(max_seconds,elapsed))
    return elapsed


def _camera_segment_hits_box(start, end, obj):
    """Segment vs evaluated object's oriented bounding box, including interior."""
    inv=obj.matrix_world.inverted_safe();a=inv@start;b=inv@end;d=b-a
    corners=[Vector(v) for v in obj.bound_box]
    lo=[min(v[i] for v in corners) for i in range(3)];hi=[max(v[i] for v in corners) for i in range(3)]
    t0,t1=0.0,1.0
    for i in range(3):
        if abs(d[i])<1e-8:
            if a[i]<lo[i] or a[i]>hi[i]:return False
        else:
            u=(lo[i]-a[i])/d[i];v=(hi[i]-a[i])/d[i]
            t0=max(t0,min(u,v));t1=min(t1,max(u,v))
            if t0>t1:return False
    return t1>=0 and t0<=1


def validate_camera_clearance(camera, target, frame_start, frame_end, obstacles, samples=5):
    """Check evaluated camera/target and all specified mesh OBBs at sample frames."""
    scene=bpy.context.scene;original=scene.frame_current
    for f in sorted(set(frame_start+(frame_end-frame_start)*i//(samples-1) for i in range(samples))):
        scene.frame_set(f);bpy.context.view_layer.update();dg=bpy.context.evaluated_depsgraph_get()
        cam=camera.evaluated_get(dg);tar=target.evaluated_get(dg);origin=cam.matrix_world.translation;dest=tar.matrix_world.translation
        if origin.z<.55:raise ValueError('Camera below 0.55m: %s frame %d'%(camera.name,f))
        for obj in obstacles:
            if obj.type=='MESH' and _camera_segment_hits_box(origin,dest,obj.evaluated_get(dg)):
                raise ValueError('Camera blocked: %s frame %d by %s'%(camera.name,f,obj.name))
    scene.frame_set(original)
    print('CAMERA CLEAR',camera.name,'frames',frame_start,frame_end,'sampled',samples,flush=True)


def set_camera_preset(preset, target_rig, frame_start, frame_end, punch_in=0.0, obstacles=None, prop_target=None):
    """Deterministic rig-relative camera, locked by TRACK_TO, with clearance checks.

    target_rig is a build_r6_character dictionary. Placement uses the root world position/facing at the cut, then stays locked;
    user-provided obstacles are mesh objects.
    """
    config={
      'CLOSE_FACE':(45,2.3,0,2.15,'head'),
      'MED_3_4':(35,3.2,35,1.25,'chest'),
      'OTS_LEFT':(35,3.1,165,1.8,'head'),
      'LOW_HERO':(28,3.4,0,.85,'head'),
      'WIDE_ESTAB':(28,7.5,35,1.9,'chest')}
    if preset not in config:raise ValueError('Unknown camera preset '+str(preset))
    lens,distance,angle,height,which=config[preset]
    if not (0<=punch_in<distance-.5):raise ValueError('Invalid punch_in')
    root=target_rig['root'];scene=bpy.context.scene;scene.frame_set(frame_start);bpy.context.view_layer.update();position=root.matrix_world.translation.copy();rotation=root.matrix_world.to_quaternion()
    keyname='head_target' if which=='head' else 'chest_target'
    if keyname not in target_rig:
        target_rig[keyname]=empty(root.name+('_Head_Target' if which=='head' else '_Chest_Target'),target_rig['head' if which=='head' else 'torso'],(0,0,.34 if which=='head' else 0))
    target=prop_target if preset=='OTS_LEFT' and prop_target is not None else target_rig[keyname];data=bpy.data.cameras.new(preset);cam=bpy.data.objects.new(preset,data);bpy.context.scene.collection.objects.link(cam);data.lens=lens
    rad=math.radians(angle)
    def offset(dist):
        horizontal=rotation @ Vector((-dist*math.sin(rad),-dist*math.cos(rad),0));return (position.x+horizontal.x,position.y+horizontal.y,height)
    key(cam,frame_start,loc=offset(distance));key(cam,frame_end,loc=offset(distance-punch_in))
    con=cam.constraints.new('TRACK_TO');con.target=target;con.track_axis='TRACK_NEGATIVE_Z';con.up_axis='UP_Y'
    marker=bpy.context.scene.timeline_markers.new(preset,frame=frame_start);marker.camera=cam
    validate_camera_clearance(cam,target,frame_start,frame_end,obstacles or [])
    return cam


def setup_roblox_daylight(scene):
    """Set deterministic sky gradient and punchy compositor; lights stay caller-owned."""
    world=bpy.data.worlds.new('Roblox daylight gradient');world.use_nodes=True;scene.world=world
    nodes=world.node_tree.nodes;links=world.node_tree.links;bg=nodes.get('Background');bg.inputs['Strength'].default_value=.8
    tex=nodes.new('ShaderNodeTexCoord');sep=nodes.new('ShaderNodeSeparateXYZ');r=nodes.new('ShaderNodeValToRGB')
    def srgb(hexvalue):
        return tuple((c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4) for c in (int(hexvalue[i:i+2],16)/255 for i in (0,2,4)))+(1,)
    r.color_ramp.elements[0].position=.0;r.color_ramp.elements[0].color=srgb('2E8BFF');r.color_ramp.elements[1].position=.55;r.color_ramp.elements[1].color=srgb('CBEAFF')
    links.new(tex.outputs['Normal'],sep.inputs[0]);links.new(sep.outputs['Z'],r.inputs[0]);links.new(r.outputs[0],bg.inputs['Color'])
    scene.use_nodes=True;nodes=scene.node_tree.nodes;nodes.clear();layers=nodes.new('CompositorNodeRLayers');sat=nodes.new('CompositorNodeHueSat');sat.inputs['Saturation'].default_value=1.15
    bc=nodes.new('CompositorNodeBrightContrast');bc.inputs['Bright'].default_value=.015;bc.inputs['Contrast'].default_value=.04;out=nodes.new('CompositorNodeComposite');links=scene.node_tree.links;links.new(layers.outputs['Image'],sat.inputs['Image']);links.new(sat.outputs['Image'],bc.inputs['Image']);links.new(bc.outputs['Image'],out.inputs['Image'])

# Engine V2.  No set geometry or town templates are imposed here.
from pathlib import Path
V2_FACE_NAMES=('neutral','happy_open','smug','angry','shock_o','scared','sad_tired','eyes_closed','talk_open','laugh')
_legacy_build_r6_character=build_r6_character

def _v2_mesh(name,verts,faces,parent,ma=None):
    mesh=bpy.data.meshes.new(name+'_mesh');mesh.from_pydata(verts,[],faces);mesh.update()
    ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob);ob.parent=parent
    if ma:mesh.materials.append(ma)
    return ob

def _v2_matte(name,rgba,roughness=.84):
    m=material(name,rgba);p=m.node_tree.nodes['Principled BSDF'];p.inputs['Roughness'].default_value=roughness;p.inputs['Specular IOR Level'].default_value=.2;p.inputs['Emission Strength'].default_value=0
    return m

def _v2_head(name,parent,ma):
    mesh=bpy.data.meshes.new(name+'_mesh');bm=bmesh.new();bmesh.ops.create_cone(bm,cap_ends=True,segments=32,radius1=.23,radius2=.23,depth=.42)
    ring=[e for e in bm.edges if abs(e.verts[0].co.z-e.verts[1].co.z)<1e-5]
    bmesh.ops.bevel(bm,geom=ring,offset=.06,segments=3,affect='EDGES')
    bm.to_mesh(mesh);bm.free();mesh.update()
    for p in mesh.polygons:p.use_smooth=abs(p.normal.z)<.999
    ob=bpy.data.objects.new(name,mesh);bpy.context.collection.objects.link(ob);ob.parent=parent;ob.location.z=.21;mesh.materials.append(ma);return ob

def _v2_patch(name,parent,png):
    path=Path(png).resolve()
    if not path.is_file():raise FileNotFoundError('Missing face texture: '+str(path))
    segments=24;verts=[]
    for i in range(segments+1):
        angle=math.radians(-57+114*i/segments)
        for z in (.035,.395):verts.append((.234*math.sin(angle),-.234*math.cos(angle),z))
    faces=[(2*i,2*i+2,2*i+3,2*i+1) for i in range(segments)]
    obj=_v2_mesh(name,verts,faces,parent);uv=obj.data.uv_layers.new(name='UVMap')
    for poly in obj.data.polygons:
        for li in poly.loop_indices:
            vi=obj.data.loops[li].vertex_index;uv.data[li].uv=(vi//2/segments,vi%2)
        poly.use_smooth=True
    m=bpy.data.materials.new(name+'_mat');m.use_nodes=True;n=m.node_tree.nodes;l=m.node_tree.links;p=n.get('Principled BSDF');tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(path),check_existing=True);tex.extension='CLIP';l.new(tex.outputs['Color'],p.inputs['Base Color']);l.new(tex.outputs['Alpha'],p.inputs['Alpha']);p.inputs['Roughness'].default_value=.55;p.inputs['Specular IOR Level'].default_value=.15;m.surface_render_method='DITHERED';obj.data.materials.append(m);obj.visible_shadow=False;obj['v2_face_patch']=True
    return obj

def build_r6_character(name, location=(0,0,0), skin=(.91,.65,.45,1), torso_color=(.08,.4,.65,1), limb_color=(.15,.18,.28,1), hair_color=(.06,.035,.025,1), detail_color=(.82,.82,.72,1), version=1):
    """Build a compact articulated R6 rig. version=1 retains the legacy rig."""
    if version==1:return _legacy_build_r6_character(name,location,skin,torso_color,limb_color,hair_color,detail_color)
    root=empty(name+'_Root',loc=location);bounce=empty(name+'_Root_Bounce',root);torso=empty(name+'_Torso_Pivot',bounce,(0,0,1.03));hp=empty(name+'_Head_Pivot',torso,(0,0,.36))
    sk=_v2_matte(name+'_skin',skin);shirt=_v2_matte(name+'_torso',torso_color);limb=_v2_matte(name+'_limb',limb_color);hair=_v2_matte(name+'_hair',hair_color,.9);detail=_v2_matte(name+'_detail',detail_color)
    block(name+'_Torso',torso,(0,0,0),(.74,.38,.72),shirt,.015);headmesh=_v2_head(name+'_Head',hp,sk)
    # Nested, smoothly contoured, matte hair cap, not a flat brick.
    rings=[(.0,.225),(.04,.246),(.10,.25),(.15,.215),(.19,.12)]
    verts=[]
    for z,r in rings:
        for i in range(32):
            a=math.tau*i/32;verts.append((r*math.cos(a),r*math.sin(a),.36+z))
    fs=[]
    for j in range(len(rings)-1):
        for i in range(32):fs.append((j*32+i,j*32+(i+1)%32,(j+1)*32+(i+1)%32,(j+1)*32+i))
    fs.append(tuple((len(rings)-1)*32+i for i in range(32)));cap=_v2_mesh(name+'_HairCap',verts,fs,hp,hair)
    for p in cap.data.polygons:p.use_smooth=True
    rig={'root':root,'bounce':bounce,'torso':torso,'head':hp,'head_mesh':headmesh,'face_patches':{},'emotion_keys':[(1,'neutral')],'dialogue':[],'blink':set(),'engine_version':2}
    for exp in V2_FACE_NAMES:
        patch=_v2_patch(name+'_Face_'+exp,hp,Path('assets/faces')/(exp+'.png'));rig['face_patches'][exp]=patch
    rig['face']=rig['face_patches']['neutral']
    for side,sign in [('L',-1),('R',1)]:
        arm=empty(name+'_Arm_'+side,torso,(sign*.53,0,.30));block(name+'_UpperArm_'+side,arm,(0,0,-.18),(.30,.36,.36),shirt,.015)
        elbow=empty(name+'_Elbow_'+side,arm,(0,0,-.36));block(name+'_LowerArm_'+side,elbow,(0,0,-.18),(.30,.36,.36),sk,.015)
        leg=empty(name+'_Leg_'+side,bounce,(sign*.19,0,.67));block(name+'_UpperLeg_'+side,leg,(0,0,-.167),(.34,.36,.334),limb,.015)
        knee=empty(name+'_Knee_'+side,leg,(0,0,-.334));block(name+'_LowerLeg_'+side,knee,(0,0,-.167),(.34,.36,.334),limb,.015);block(name+'_Sole_'+side,knee,(0,-.02,-.32),(.35,.39,.05),detail,.015)
        rig.update({'arm_'+side:arm,'elbow_'+side:elbow,'leg_'+side:leg,'knee_'+side:knee})
    set_face(rig,'neutral',1);return rig

def set_face(rig,expr_name,frame):
    if expr_name not in V2_FACE_NAMES:raise ValueError('Unknown V2 face: '+str(expr_name))
    for name,obj in rig['face_patches'].items():
        hidden=(name!=expr_name)
        for prop in ('hide_render','hide_viewport'):
            setattr(obj,prop,hidden);obj.keyframe_insert(data_path=prop,frame=int(frame))
        for fc in obj.animation_data.action.fcurves:
            if fc.data_path in ('hide_render','hide_viewport'):
                for kp in fc.keyframe_points:kp.interpolation='CONSTANT'

def _v2_key(obj,frame,loc=None,rot=None,scale=None,easing='QUAD'):
    key(obj,frame,loc=loc,rot=rot,scale=scale,easing=easing)

def apply_alive_idle(rig,start_f,end_f):
    for f in range(start_f,end_f+1,8):
        q=(f-start_f)*math.tau/48;_v2_key(rig['bounce'],f,loc=(0,0,.012*(1+math.sin(q))));_v2_key(rig['torso'],f,rot=(.02*math.sin(q),0,.035*math.sin(q*.7)));_v2_key(rig['head'],f,rot=(.012*math.sin(q),0,.07*math.sin(q*.6)))
        for side,sign in [('L',-1),('R',1)]:_v2_key(rig['arm_'+side],f,rot=(.035*math.sin(q),-sign*math.radians(10),sign*.025*math.sin(q)))

def _v2_move(rig,start_pos,end_pos,start_f,end_f,step,lean,amplitude,bounce):
    start=Vector(start_pos);end=Vector(end_pos);delta=end-start;heading=math.atan2(delta.x,-delta.y) if delta.xy.length>1e-5 else rig['root'].rotation_euler.z
    _v2_key(rig['root'],start_f,loc=start,rot=(0,0,heading));_v2_key(rig['root'],end_f,loc=end,rot=(0,0,heading))
    for f in range(start_f,end_f+1,max(1,step//4)):
        q=math.tau*(f-start_f)/step;_v2_key(rig['bounce'],f,loc=(0,0,bounce*(1-math.cos(2*q))));_v2_key(rig['torso'],f,rot=(lean,0,.07*math.sin(q)))
        for side,sign in [('L',-1),('R',1)]:
            _v2_key(rig['leg_'+side],f,rot=(sign*amplitude*math.sin(q),0,0));_v2_key(rig['arm_'+side],f,rot=(-sign*amplitude*math.sin(q),-sign*.17,0));_v2_key(rig['knee_'+side],f,rot=(max(0,sign*math.sin(q))*.5,0,0));_v2_key(rig['elbow_'+side],f,rot=(-.35,0,0))

def anim_walk_bouncy(rig,start_pos,end_pos,start_f,end_f):_v2_move(rig,start_pos,end_pos,start_f,end_f,20,math.radians(5),.55,.04)
def anim_sprint_lean(rig,start_pos,end_pos,start_f,end_f):_v2_move(rig,start_pos,end_pos,start_f,end_f,10,math.radians(22),1.0,.075)
def anim_stomp_heavy(rig,start_pos,end_pos,start_f,end_f):_v2_move(rig,start_pos,end_pos,start_f,end_f,30,math.radians(8),.38,.065)

def anim_point_dramatic(rig,target_vec,start_f,end_f):
    dx,dy=target_vec[0],target_vec[1];yaw=math.atan2(dx,-dy)
    _v2_key(rig['root'],start_f,rot=(0,0,yaw));_v2_key(rig['torso'],start_f,rot=(0,0,0));_v2_key(rig['torso'],start_f+6,rot=(.16,0,-.18),easing='BACK');_v2_key(rig['arm_R'],start_f,rot=(0,-.17,0));_v2_key(rig['arm_R'],min(end_f,start_f+6),rot=(-1.42,-.1,0),easing='BACK');_v2_key(rig['elbow_R'],min(end_f,start_f+6),rot=(0,0,0));_v2_key(rig['arm_R'],end_f,rot=(-1.42,-.1,0))

def anim_shock_recoil(rig,start_f,end_f):
    origin=rig['root'].location.copy()
    for f,dy,z,lean in [(start_f,0,0,0),(start_f+4,.16,.10,-.25),(start_f+8,.28,.04,-.32),(end_f,.28,0,-.18)]:
        _v2_key(rig['root'],f,loc=origin+Vector((0,dy,0)),easing='BACK' if f==start_f+4 else 'QUAD');_v2_key(rig['bounce'],f,loc=(0,0,z));_v2_key(rig['torso'],f,rot=(lean,0,0))
    for side,sign in [('L',-1),('R',1)]:_v2_key(rig['arm_'+side],start_f+5,rot=(-1.25,sign*.25,0),easing='BACK');_v2_key(rig['elbow_'+side],start_f+5,rot=(-1.1,0,0))

def anim_shout_lean(rig,start_f,end_f):
    for f in range(start_f,end_f+1,6):
        phase=(f-start_f)//6;_v2_key(rig['torso'],f,rot=(.28,0,.08 if phase%2 else -.08));_v2_key(rig['head'],f,rot=(.1 if phase%2 else -.08,0,0))
        for side,sign in [('L',-1),('R',1)]:_v2_key(rig['arm_'+side],f,rot=(-.8 if phase%2 else -1.1,-sign*.25,0));_v2_key(rig['elbow_'+side],f,rot=(-.8,0,0))

def anim_cheer_jump(rig,start_f,end_f):
    for f,z in [(start_f,0),(start_f+4,-.12),(start_f+10,.4),(start_f+16,.25),(end_f,0)]:_v2_key(rig['bounce'],f,loc=(0,0,z),easing='BACK' if f==start_f+10 else 'QUAD')
    for side,sign in [('L',-1),('R',1)]:_v2_key(rig['arm_'+side],start_f+10,rot=(-2.2,sign*.25,0),easing='BACK')

def anim_slump_sad(rig,start_f,end_f):
    for f,k in ((start_f,0),(min(end_f,start_f+8),1),(end_f,1)):
        _v2_key(rig['torso'],f,rot=(.24*k,0,0));_v2_key(rig['head'],f,rot=(.3*k,0,0))
        for side,sign in [('L',-1),('R',1)]:_v2_key(rig['arm_'+side],f,rot=(.2*k,-sign*.16,0))

def spawn_comic_popup(name,png_path,world_pos,start_f,end_f,scale=.65):
    path=Path(png_path).resolve()
    if not path.is_file():raise FileNotFoundError(str(path))
    camera=bpy.context.scene.camera
    if camera is None:raise ValueError('Set active camera before spawning a popup')
    ob=_v2_mesh(name,[(-.5,0,-.5),(.5,0,-.5),(.5,0,.5),(-.5,0,.5)],[(0,1,2,3)],None);ob.location=world_pos;uv=ob.data.uv_layers.new(name='UVMap')
    for loop,coord in zip(uv.data,[(0,0),(1,0),(1,1),(0,1)]):loop.uv=coord
    mat=bpy.data.materials.new(name+'_unlit');mat.use_nodes=True;n=mat.node_tree.nodes;n.clear();l=mat.node_tree.links;out=n.new('ShaderNodeOutputMaterial');tex=n.new('ShaderNodeTexImage');tex.image=bpy.data.images.load(str(path),check_existing=True);em=n.new('ShaderNodeEmission');em.inputs['Strength'].default_value=1;transparent=n.new('ShaderNodeBsdfTransparent');mix=n.new('ShaderNodeMixShader');l.new(tex.outputs['Color'],em.inputs['Color']);l.new(tex.outputs['Alpha'],mix.inputs[0]);l.new(transparent.outputs[0],mix.inputs[1]);l.new(em.outputs[0],mix.inputs[2]);l.new(mix.outputs[0],out.inputs['Surface']);mat.surface_render_method='DITHERED';ob.data.materials.append(mat);ob.visible_shadow=False
    con=ob.constraints.new('TRACK_TO');con.target=camera;con.track_axis='TRACK_NEGATIVE_Y';con.up_axis='UP_Z'
    def follow_active_camera(scene,depsgraph=None):
        if ob.name in bpy.data.objects and scene.camera:con.target=scene.camera
    bpy.app.handlers.frame_change_pre.append(follow_active_camera)
    for f,k in [(start_f,0),(start_f+3,1.15),(start_f+6,1),(end_f,1)]:_v2_key(ob,f,scale=(scale*k,)*3,easing='BACK' if f==start_f+3 else 'QUAD')
    for f,hidden in [(1,start_f>1),(max(1,start_f-1),start_f>1),(start_f,False),(end_f,False),(end_f+1,True)]:
        for prop in ('hide_render','hide_viewport'):setattr(ob,prop,hidden);ob.keyframe_insert(prop,frame=f)
    for fc in ob.animation_data.action.fcurves:
        if fc.data_path in ('hide_render','hide_viewport'):
            for kp in fc.keyframe_points:kp.interpolation='CONSTANT'
    return ob

def apply_natural_lighting(preset='sunny_day'):
    settings={'sunny_day':((.65,.8,1),4.0,(1,.93,.81)), 'golden_hour':((.95,.64,.4),3.2,(1,.65,.35)), 'twilight':((.18,.22,.48),2.0,(.55,.65,1)), 'indoor_dramatic':((.16,.18,.24),1.2,(1,.85,.65))}
    if preset not in settings:raise ValueError('Unknown lighting preset '+preset)
    sky,power,sun_color=settings[preset];s=bpy.context.scene
    world=bpy.data.worlds.new('Natural '+preset);world.use_nodes=True;world.node_tree.nodes['Background'].inputs['Color'].default_value=(*sky,1);world.node_tree.nodes['Background'].inputs['Strength'].default_value=.55;s.world=world
    light=bpy.data.lights.new('Natural sunlight','SUN');light.energy=power;light.color=sun_color;light.angle=math.radians(1.5);ob=bpy.data.objects.new('Natural sunlight',light);bpy.context.collection.objects.link(ob);ob.rotation_euler=(math.radians(28),math.radians(-35),math.radians(-25));s.view_settings.view_transform='AgX';s.view_settings.look='AgX - High Contrast'
    ground=_v2_matte('Natural matte ground preset',(.32,.34,.32,1),.9);ground['ground_preset']=True
    return {'sun':ob,'world':world,'ground_material':ground}
