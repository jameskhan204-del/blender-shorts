"""R6-inspired block rig; forward is local +Y, pivots are animatable empties."""
import bpy, math
from . import materials as M
from .geometry import box,cylinder,sphere,empty,line
from .faces import face_image,EXPRESSIONS

def _decal(parent,expr,viseme=None,blink=False):
    verts=[]; faces=[]; uv=[]; n=24
    for z in (0.03,.44):
        for i in range(n+1):
            a=math.radians(-42+84*i/n); verts.append((.243*math.sin(a),.243*math.cos(a),z))
    for i in range(n):faces.append((i,i+1,n+2+i,n+1+i))
    mesh=bpy.data.meshes.new('Face curved mesh'); mesh.from_pydata(verts,[],faces); mesh.update(); layer=mesh.uv_layers.new(name='UVMap')
    for poly in mesh.polygons:
        for li in poly.loop_indices:
            v=mesh.loops[li].vertex_index; layer.data[li].uv=((v%(n+1))/n, v//(n+1))
    o=bpy.data.objects.new('Face '+expr+('-'+viseme if viseme else '')+('-blink' if blink else ''),mesh); bpy.context.collection.objects.link(o); o.parent=parent; o.visible_shadow=False
    m=bpy.data.materials.new('Decal '+expr);m.use_nodes=True; nodes=m.node_tree.nodes; nodes.clear(); l=m.node_tree.links
    out=nodes.new('ShaderNodeOutputMaterial'); mix=nodes.new('ShaderNodeMixShader'); transparent=nodes.new('ShaderNodeBsdfTransparent'); p=nodes.new('ShaderNodeBsdfPrincipled'); p.inputs['Roughness'].default_value=.48
    tex=nodes.new('ShaderNodeTexImage'); tex.image=face_image(expr,viseme,blink); tex.interpolation='Linear'; l.new(tex.outputs['Color'],p.inputs['Base Color']); l.new(tex.outputs['Alpha'],mix.inputs[0]); l.new(transparent.outputs[0],mix.inputs[1]); l.new(p.outputs[0],mix.inputs[2]); l.new(mix.outputs[0],out.inputs['Surface']); o.data.materials.append(m); return o

def set_face(rig,expr,frame):
    if expr not in rig['faces']:raise ValueError(expr)
    for name,o in rig['faces'].items():
        for prop in ('hide_render','hide_viewport'):
            setattr(o,prop,name!=expr); o.keyframe_insert(data_path=prop,frame=frame)
        if o.animation_data and o.animation_data.action:
            for fc in o.animation_data.action.fcurves:
                for k in fc.keyframe_points:k.interpolation='CONSTANT'

def build_character(name,top_col,pants_col,skin_col,hair_col,outfit='hoodie',hair='spiky',zipper=False,beard=False,scale=1.0):
    root=empty(name); root.scale=(scale,)*3; pelvis=empty(name+' pelvis',(0,0,.75),root)
    shirt=M.striped_cloth(top_col,(.92,.91,.83)) if outfit=='striped' else M.fabric(name+' top',top_col)
    pants=M.fabric(name+' denim',pants_col); skin=M.base(name+' skin',skin_col,.65)[0]; hairmat=M.fabric(name+' hair',hair_col,.8,.08); white=M.fabric(name+' white',(.96,.96,.95)); silver=M.metal(name+' silver'); seam=M.fabric(name+' seam',tuple(min(1,c*1.5) for c in pants_col))
    box('Torso',(.72,.38,.76),(0,0,.38),shirt,pelvis,.03)
    arms=[]; legs=[]
    for s in (-1,1):
        arm=empty('Arm',(s*.54,0,.68),pelvis); arms.append(arm); box('Sleeve',(.32,.34,.51),(0,0,-.17),shirt,arm,.03); box('Cuff',(.33,.35,.09),(0,0,-.40),shirt,arm,.025); box('Hand',(.29,.30,.22),(0,0,-.53),skin,arm,.03)
        leg=empty('Leg',(s*.19,0,.75),root); legs.append(leg); box('Denim',(.35,.36,.70),(0,0,-.34),pants,leg,.03); box('Sneaker',(.36,.43,.15),(0,.035,-.66),white,leg,.03); box('Sole',(.37,.44,.04),(0,.035,-.735),white,leg,.015)
        line('Denim seam',(s*.13,.185,.58),(s*.13,.185,.45),.008,seam,root)
    head=empty('Head',(0,0,.78),pelvis); cylinder('Head',.24,.46,(0,0,.23),skin,head)
    for s in (-1,1):sphere('Ear',.045,(s*.24,0,.24),skin,head)
    faces={e:_decal(head,e) for e in EXPRESSIONS}; rig={'root':root,'pelvis':pelvis,'head':head,'arms':arms,'legs':legs,'faces':faces}
    look_tgt=empty(name+' look target',(0,5,1.53),root);rig['look_tgt']=look_tgt
    track=head.constraints.new('DAMPED_TRACK');track.name='Head aim';track.target=look_tgt;track.track_axis='TRACK_Y'
    set_face(rig,'grin',1)
    if outfit=='hoodie':
        cylinder('Hood collar',.29,.12,(0,0,.76),shirt,pelvis)
        box('Kangaroo pocket',(.50,.045,.24),(0,.207,.25),shirt,pelvis,.025)
        box('Waist rib',(.73,.39,.10),(0,0,.07),shirt,pelvis,.02)
        for s in (-1,1):
            line('Drawstring',(s*.09,.208,.70),(s*.105,.208,.40),.009,white,pelvis); cylinder('Tip',.012,.055,(s*.105,.208,.39),silver,pelvis)
        if zipper:box('Zip',(.025,.026,.70),(0,.221,.39),white,pelvis,.005)
    if outfit=='collared':
        for s in (-1,1):box('Collar',(.20,.08,.13),(s*.13,.211,.68),white,pelvis,.012,(0,s*.35,0))
        box('Placket',(.07,.025,.53),(0,.208,.40),shirt,pelvis,.008)
        for z in (.25,.38,.51,.62):sphere('Button',.015,(0,.23,z),white,pelvis)
        box('Chest pocket',(.19,.03,.15),(-.20,.21,.47),shirt,pelvis,.01)
    sphere('Hair cap',.25,(0,-.015,.44),hairmat,head,(1,1,.48))
    if hair=='spiky':
        for i in range(8):
            a=i*math.tau/8; x=.15*math.cos(a);y=.15*math.sin(a)
            bpy.ops.mesh.primitive_cone_add(vertices=8,radius1=.10,radius2=.005,depth=.28,location=(x,y,.53)); o=bpy.context.object;o.name='Hair spike';o.rotation_euler=(.25*math.sin(a),-.25*math.cos(a),0);o.parent=head;o.data.materials.append(hairmat)
    elif hair=='elder':
        for x in (-.15,0,.15):box('Gray hair slab',(.18,.42,.11),(x,-.02,.48),hairmat,head,.03)
    if beard:box('Beard',(.36,.15,.15),(0,.16,.10),hairmat,head,.025)
    return rig

def pose(rig,frame,loc=None,yaw=None,arms=None,legs=None):
    if loc is not None:rig['root'].location=loc;rig['root'].keyframe_insert(data_path='location',frame=frame)
    if yaw is not None:rig['root'].rotation_euler.z=yaw;rig['root'].keyframe_insert(data_path='rotation_euler',frame=frame)
    for key,vals in (('arms',arms),('legs',legs)):
        if vals:
            for o,val in zip(rig[key],vals):o.rotation_euler=val;o.keyframe_insert(data_path='rotation_euler',frame=frame)

def walk_cycle(rig,start,end,period=16,amplitude=.5):
    for f in range(start,end+1,period//4):
        a=amplitude*math.sin(math.tau*(f-start)/period);pose(rig,f,arms=((a,0,0),(-a,0,0)),legs=((-a,0,0),(a,0,0)))
def run_cycle(rig,start,end,period=8):walk_cycle(rig,start,end,period,1.0)
