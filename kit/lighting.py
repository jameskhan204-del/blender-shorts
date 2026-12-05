"""Cycles settings and procedural art-directed skies."""
import bpy,math

def setup_render(samples=16):
 # TURBO CPU profile: stylized flat-color Roblox look — minimal light transport.
 s=bpy.context.scene;s.render.engine='CYCLES';s.cycles.device='CPU';s.cycles.samples=samples
 s.cycles.use_adaptive_sampling=True;s.cycles.adaptive_threshold=0.05
 s.cycles.use_denoising=True;s.cycles.denoiser='OPENIMAGEDENOISE'
 s.cycles.max_bounces=2;s.cycles.diffuse_bounces=1;s.cycles.glossy_bounces=1
 s.cycles.transmission_bounces=0;s.cycles.volume_bounces=0;s.cycles.transparent_max_bounces=2
 s.render.use_persistent_data=True  # never rebuild scene geometry between frames
 s.render.resolution_x=720;s.render.resolution_y=1280;s.render.resolution_percentage=100;s.render.fps=24;s.view_settings.view_transform='AgX';s.view_settings.exposure=0
 for name in ('AgX - Punchy','AgX - High Contrast'):
  try:s.view_settings.look=name;break
  except TypeError:pass
 return s

def set_mood(mood):
 settings={'day':((.1,.38,.90),(.42,.80,1),1.25,3.8,(1,.94,.82),50),'sunset':((.20,.08,.46),(.98,.48,.27),1,4.2,(1,.59,.30),14),'golden':((.18,.56,.96),(1,.76,.48),1.1,3.4,(1,.82,.58),28),'rain_night':((.025,.045,.22),(.16,.24,.46),.8,1.6,(.52,.68,1),30)}
 top,horizon,strength,energy,color,elev=settings[mood];w=bpy.data.worlds.new('Sky '+mood);bpy.context.scene.world=w;w.use_nodes=True;n=w.node_tree.nodes;n.clear();l=w.node_tree.links
 out=n.new('ShaderNodeOutputWorld'); bg=n.new('ShaderNodeBackground');bg.inputs['Strength'].default_value=strength; tex=n.new('ShaderNodeTexCoord');sep=n.new('ShaderNodeSeparateXYZ');mapper=n.new('ShaderNodeMapRange');mapper.inputs['From Min'].default_value=-.1;mapper.inputs['From Max'].default_value=.8; mapper.clamp=True
 ramp=n.new('ShaderNodeValToRGB');ramp.color_ramp.elements[0].color=(*horizon,1);ramp.color_ramp.elements[1].color=(*top,1);l.new(tex.outputs['Normal'],sep.inputs[0]);l.new(sep.outputs['Z'],mapper.inputs['Value']);l.new(mapper.outputs[0],ramp.inputs[0]);l.new(ramp.outputs[0],bg.inputs['Color']);l.new(bg.outputs[0],out.inputs[0])
 if mood=='golden':
  # Incoming world normals point opposite the viewing direction.
  flip=n.new('ShaderNodeMath');flip.operation='MULTIPLY';flip.inputs[1].default_value=-1;l.new(sep.outputs['Z'],flip.inputs[0]);l.new(flip.outputs[0],mapper.inputs['Value']);mapper.inputs['From Min'].default_value=0;mapper.inputs['From Max'].default_value=.65
 if mood=='sunset':
  mid=ramp.color_ramp.elements.new(.42);mid.color=(.88,.31,.48,1)
 if mood=='day':
  noise=n.new('ShaderNodeTexNoise');noise.inputs['Scale'].default_value=4;noise.inputs['Detail'].default_value=4;l.new(tex.outputs['Normal'],noise.inputs['Vector']);cloud=n.new('ShaderNodeValToRGB');cloud.color_ramp.elements[0].position=.57;cloud.color_ramp.elements[1].position=.72;l.new(noise.outputs['Fac'],cloud.inputs[0]);mix=n.new('ShaderNodeMixRGB');mix.blend_type='MIX';mix.inputs[2].default_value=(1,1,1,1);l.new(cloud.outputs[0],mix.inputs[0]);l.new(ramp.outputs[0],mix.inputs[1]);l.new(mix.outputs[0],bg.inputs['Color'])
 sun=bpy.data.lights.new('Sun '+mood,'SUN');sun.energy=energy;sun.color=color;sun.angle=math.radians(8);o=bpy.data.objects.new('Sun '+mood,sun);bpy.context.collection.objects.link(o);o.rotation_euler=(math.radians(90-elev),0,math.radians(-35))
 fill=bpy.data.lights.new('Sky fill','SUN');fill.energy=1.15 if mood=='sunset' else .5;fill.color=(.65,.80,1);fill.angle=math.radians(35);o=bpy.data.objects.new('Sky fill',fill);bpy.context.collection.objects.link(o);o.rotation_euler=(math.radians(50),0,math.radians(130))
 return w

def set_dof(cam,focus_dist,fstop=2.8):cam.data.dof.use_dof=True;cam.data.dof.focus_distance=focus_dist;cam.data.dof.aperture_fstop=fstop

def add_rim_light(target,energy=220,size=3):
 from mathutils import Vector
 p=target['root'].location if isinstance(target,dict) else Vector(target)
 light=bpy.data.lights.new('Character rim','AREA');light.energy=energy;light.color=(.65,.78,1);light.shape='DISK';light.size=size
 obj=bpy.data.objects.new('Character rim',light);bpy.context.collection.objects.link(obj);obj.location=p+Vector((1.5,2.5,3.5));obj.rotation_euler=(p+Vector((0,0,1.2))-obj.location).to_track_quat('-Z','Y').to_euler();return obj

def cinema_compositor(scene):
 scene.use_nodes=True;n=scene.node_tree.nodes;n.clear();l=scene.node_tree.links
 render=n.new('CompositorNodeRLayers');glare=n.new('CompositorNodeGlare');glare.glare_type='FOG_GLOW';glare.threshold=1.2;glare.mix=-.65;l.new(render.outputs['Image'],glare.inputs['Image'])
 ellipse=n.new('CompositorNodeEllipseMask');ellipse.width=.82;ellipse.height=.92
 blur=n.new('CompositorNodeBlur');blur.filter_type='GAUSS';blur.size_x=180;blur.size_y=180;l.new(ellipse.outputs['Mask'],blur.inputs['Image'])
 mix=n.new('CompositorNodeMixRGB');mix.blend_type='MULTIPLY';mix.inputs[0].default_value=.12;l.new(glare.outputs['Image'],mix.inputs[1]);l.new(blur.outputs['Image'],mix.inputs[2])
 output=n.new('CompositorNodeComposite');l.new(mix.outputs['Image'],output.inputs['Image']);return scene
