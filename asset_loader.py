"""Import and ground real GLB assets, preserving their hierarchy/materials."""
import os
import math
import bpy
from mathutils import Vector


def load_glb(filepath, location=(0, 0, 0), rotation_z=0.0, target_height=None,
             surface_z=0.0, name=None):
    path = os.path.abspath(filepath)
    if not os.path.isfile(path) or os.path.getsize(path) < 20:
        raise FileNotFoundError('Missing/empty GLB: ' + path)
    with open(path, 'rb') as f:
        if f.read(4) != b'glTF':
            raise ValueError('Not a GLB: ' + path)
    before = set(bpy.data.objects)
    result = bpy.ops.import_scene.gltf(filepath=path)
    if 'FINISHED' not in result:
        raise RuntimeError('GLB import failed: ' + path)
    imported = list(set(bpy.data.objects) - before)
    meshes = [o for o in imported if o.type == 'MESH' and len(o.data.vertices) and len(o.data.polygons)]
    if not meshes:
        raise ValueError('No mesh geometry in GLB: ' + path)
    root = bpy.data.objects.new(name or os.path.basename(path), None)
    bpy.context.collection.objects.link(root)
    for o in imported:
        if o.parent not in imported:
            world = o.matrix_world.copy()
            o.parent = root
            o.matrix_world = world
    bpy.context.view_layer.update()
    def points():
        # Evaluated mesh vertices, not an axis-aligned bound-box approximation.
        depsgraph = bpy.context.evaluated_depsgraph_get()
        pts = []
        for original in meshes:
            evaluated = original.evaluated_get(depsgraph)
            mesh = evaluated.to_mesh()
            try: pts.extend(evaluated.matrix_world @ v.co for v in mesh.vertices)
            finally: evaluated.to_mesh_clear()
        if not pts: raise ValueError('GLB contains no evaluated vertices: ' + path)
        return pts
    pts = points(); height = max(p.z for p in pts) - min(p.z for p in pts)
    if height <= 1e-8:
        raise ValueError('Asset has zero height: ' + path)
    if target_height is not None:
        if target_height <= 0: raise ValueError('target_height must be positive')
        root.scale = (target_height / height,) * 3
    root.rotation_euler.z = rotation_z
    root.location = (location[0], location[1], 0)
    bpy.context.view_layer.update()
    root.location.z += surface_z - min(p.z for p in points())
    bpy.context.view_layer.update()
    final_min = min(p.z for p in points())
    if abs(final_min - surface_z) > 1e-4:
        raise RuntimeError('Asset grounding failed: ' + path)
    for o in meshes:
        for poly in o.data.polygons: poly.use_smooth = True
        split = o.modifiers.new('Angle-preserving smooth shading', 'EDGE_SPLIT')
        split.use_edge_angle = True; split.split_angle = math.radians(35)
        for material in o.data.materials:
            if material and not material.use_nodes: material.use_nodes = True
    root['asset_source'] = os.path.basename(path)
    root['asset_meshes'] = len(meshes)
    return root


def tint_glb_building(root_obj, wall_color, trim_color=None):
    """Recolor only light neutral texels on an imported building's atlas.

    Dark roofs/trim and blue glass are preserved. Duplicate material and image
    datablocks first: tinting one instance must never recolor other assets.
    Colors may be #RRGGBB strings or sRGB triples.
    """
    import numpy as np
    def rgb(value):
        if isinstance(value,str):
            value=value.lstrip('#')
            if len(value)!=6:raise ValueError('Expected #RRGGBB color')
            return tuple(int(value[i:i+2],16)/255 for i in (0,2,4))
        return tuple(value[:3])
    tint=rgb(wall_color);edited=0
    for obj in root_obj.children_recursive:
        if obj.type!='MESH':continue
        for i,source in enumerate(obj.data.materials):
            if not source or not source.use_nodes:continue
            cloned=source.copy();obj.data.materials[i]=cloned
            for node in cloned.node_tree.nodes:
                if node.type!='TEX_IMAGE' or not node.image:continue
                image=node.image.copy();node.image=image
                pixels=np.empty(image.size[0]*image.size[1]*4,dtype=np.float32);image.pixels.foreach_get(pixels);rgba=pixels.reshape(-1,4);c=rgba[:,:3]
                mask=(c.min(axis=1)>.70)&((c.max(axis=1)-c.min(axis=1))<.12)
                light=np.clip(c.mean(axis=1)[mask],.75,1.0);c[mask]=light[:,None]*np.asarray(tint)[None,:]
                if trim_color is not None:
                    trim=rgb(trim_color);m=(c.min(axis=1)>.38)&(c.max(axis=1)<.62)&((c.max(axis=1)-c.min(axis=1))<.05)
                    c[m]=np.asarray(trim)[None,:]
                image.pixels.foreach_set(pixels);image.update();image.pack();edited+=1
    if not edited:raise ValueError('No textured building material to tint: '+root_obj.name)
    root_obj['tinted_wall_color']=str(wall_color)
    return root_obj
