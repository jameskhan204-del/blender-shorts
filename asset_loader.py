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
