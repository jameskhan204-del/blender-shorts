"""Reusable procedural Cycles materials. Coordinates are object local unless noted."""
import bpy

def base(name, col, rough=.8, metallic=0):
    m=bpy.data.materials.new(name); m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF'); p.inputs['Base Color'].default_value=(*col[:3],1); p.inputs['Roughness'].default_value=rough; p.inputs['Metallic'].default_value=metallic
    return m,p

def noise_bump(m,p,scale,strength,distance=.025):
    n=m.node_tree.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value=scale
    b=m.node_tree.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value=strength; b.inputs['Distance'].default_value=distance
    m.node_tree.links.new(n.outputs['Fac'],b.inputs['Height']); m.node_tree.links.new(b.outputs['Normal'],p.inputs['Normal']); return n

def fabric(name,col,rough=.88,bump=.10):
    m,p=base(name,col,rough); noise_bump(m,p,180,bump,.012); return m

def brick(name,brick_col,mortar_col,scale=6.0):
    m,p=base(name,brick_col); n=m.node_tree.nodes.new('ShaderNodeTexBrick'); n.inputs['Color1'].default_value=(*brick_col,1); n.inputs['Color2'].default_value=(*(v*.78 for v in brick_col),1); n.inputs['Mortar'].default_value=(*mortar_col,1); n.inputs['Scale'].default_value=scale; n.inputs['Mortar Size'].default_value=.025; n.inputs['Mortar Smooth'].default_value=.02
    t=m.node_tree.nodes.new('ShaderNodeTexCoord'); sep=m.node_tree.nodes.new('ShaderNodeSeparateXYZ'); comb=m.node_tree.nodes.new('ShaderNodeCombineXYZ'); l=m.node_tree.links; l.new(t.outputs['Generated'],sep.inputs[0]); l.new(sep.outputs['X'],comb.inputs['X']); l.new(sep.outputs['Z'],comb.inputs['Y']); l.new(comb.outputs[0],n.inputs['Vector']); l.new(n.outputs['Color'],p.inputs['Base Color']); b=m.node_tree.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value=.24; b.inputs['Distance'].default_value=.03; l.new(n.outputs['Fac'],b.inputs['Height']); l.new(b.outputs['Normal'],p.inputs['Normal']); return m

def wave_material(name,c1,c2,scale=14,direction='Z',diagonal=False):
    m,p=base(name,c1); nodes=m.node_tree.nodes; l=m.node_tree.links
    w=nodes.new('ShaderNodeTexWave'); w.wave_type='BANDS'; w.bands_direction=direction; w.inputs['Scale'].default_value=scale; w.wave_profile='SIN'
    if diagonal:
        w.bands_direction='DIAGONAL'; w.wave_profile='SAW'
    ramp=nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.interpolation='CONSTANT' if diagonal else 'LINEAR'; ramp.color_ramp.elements[0].color=(*c1,1); ramp.color_ramp.elements[1].color=(*c2,1)
    if diagonal: ramp.color_ramp.elements[1].position=.5
    l.new(w.outputs['Color'],ramp.inputs[0]); l.new(ramp.outputs[0],p.inputs['Base Color']); b=nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value=.12; b.inputs['Distance'].default_value=.015; l.new(w.outputs['Color'],b.inputs['Height']); l.new(b.outputs[0],p.inputs['Normal']); return m

def siding(name,col,scale=14.0): return wave_material(name,col,tuple(x*.8 for x in col),scale)
def striped_cloth(col1,col2): return wave_material('Striped cloth',col1,col2,8)
def hazard_stripes(name): return wave_material(name,(.025,.025,.025),(1,.72,.015),5,'X',True)
def sidewalk_tiles(name):
    m,p=base(name,(.78,.77,.75)); n=m.node_tree.nodes.new('ShaderNodeTexBrick'); n.offset=0; n.inputs['Scale'].default_value=7; n.inputs['Mortar Size'].default_value=.025; n.inputs['Brick Width'].default_value=.5; n.inputs['Row Height'].default_value=.5; n.inputs['Color1'].default_value=(.78,.77,.75,1); n.inputs['Color2'].default_value=(.75,.74,.72,1); n.inputs['Mortar'].default_value=(.46,.45,.43,1); l=m.node_tree.links; l.new(n.outputs['Color'],p.inputs['Base Color']); b=m.node_tree.nodes.new('ShaderNodeBump'); b.inputs['Strength'].default_value=.15; b.inputs['Distance'].default_value=.015; l.new(n.outputs['Fac'],b.inputs['Height']); l.new(b.outputs[0],p.inputs['Normal']); return m

def asphalt(name,wet=False):
    m,p=base(name,(.18,.19,.21),.22 if wet else .85); noise_bump(m,p,220,.18,.02); return m

def grass(name):
    m,p=base(name,(.11,.58,.14)); n=noise_bump(m,p,65,.18,.03); ramp=m.node_tree.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color=(.05,.32,.08,1); ramp.color_ramp.elements[1].color=(.32,.77,.12,1); m.node_tree.links.new(n.outputs['Fac'],ramp.inputs[0]); m.node_tree.links.new(ramp.outputs[0],p.inputs['Base Color']); return m

def wood(name,col=(.31,.15,.07)):
    m,p=base(name,col); noise_bump(m,p,55,.12); return m

def metal(name,col=(.5,.52,.55)): return base(name,col,.3,.75)[0]
def glow(name,col=(1,.65,.3),strength=2):
    m,p=base(name,col,.3); p.inputs['Emission Color'].default_value=(*col,1); p.inputs['Emission Strength'].default_value=strength; return m

def window_glass(lit=True): return glow('Warm windows',(1,.68,.28),1.3) if lit else base('Window glass',(.05,.15,.24),.16,.2)[0]
