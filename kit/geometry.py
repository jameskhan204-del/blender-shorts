import bpy, math
from mathutils import Vector

def empty(name,loc=(0,0,0),parent=None):
 o=bpy.data.objects.new(name,None); bpy.context.collection.objects.link(o); o.location=loc; o.parent=parent; return o

def box(name,dim,loc=(0,0,0),mat=None,parent=None,bevel=.025,rot=(0,0,0)):
 bpy.ops.mesh.primitive_cube_add(size=1,location=loc,rotation=rot); o=bpy.context.object; o.name=name; o.scale=dim; bpy.ops.object.transform_apply(location=False,rotation=False,scale=True)
 if bevel: mod=o.modifiers.new('Rounded edges','BEVEL'); mod.width=bevel; mod.segments=3; o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 if mat:o.data.materials.append(mat)
 o.parent=parent; return o

def cylinder(name,r,depth,loc,mat=None,parent=None,rot=(0,0,0)):
 bpy.ops.mesh.primitive_cylinder_add(vertices=24,radius=r,depth=depth,location=loc,rotation=rot); o=bpy.context.object; o.name=name
 for p in o.data.polygons:p.use_smooth=True
 mod=o.modifiers.new('Soft edges','BEVEL'); mod.width=min(.03,r*.2); mod.segments=3; o.modifiers.new('Weighted normals','WEIGHTED_NORMAL')
 if mat:o.data.materials.append(mat)
 o.parent=parent; return o

def sphere(name,r,loc,mat=None,parent=None,scale=(1,1,1)):
 bpy.ops.mesh.primitive_uv_sphere_add(segments=16,ring_count=8,radius=r,location=loc); o=bpy.context.object; o.name=name; o.scale=scale
 for p in o.data.polygons:p.use_smooth=True
 if mat:o.data.materials.append(mat)
 o.parent=parent; return o

def line(name,a,b,r,mat=None,parent=None):
 mid=(Vector(a)+Vector(b))/2; vec=Vector(b)-Vector(a); o=cylinder(name,r,vec.length,mid,mat,parent); o.rotation_euler=vec.to_track_quat('Z','Y').to_euler(); return o
