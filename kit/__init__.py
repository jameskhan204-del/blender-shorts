"""Lazy toolkit exports: pure-Python modules work without Blender."""
from importlib import import_module

_EXPORTS = {'fabric': 'materials', 'brick': 'materials', 'siding': 'materials', 'sidewalk_tiles': 'materials', 'asphalt': 'materials', 'grass': 'materials', 'hazard_stripes': 'materials', 'wood': 'materials', 'metal': 'materials', 'glow': 'materials', 'window_glass': 'materials', 'striped_cloth': 'materials', 'face_image': 'faces', 'build_character': 'rig', 'set_face': 'rig', 'pose': 'rig', 'walk_cycle': 'rig', 'run_cycle': 'rig', 'add_street': 'world', 'add_house': 'world', 'add_brick_building': 'world', 'add_tree': 'world', 'add_power_lines': 'world', 'add_bench': 'world', 'add_streetlamp': 'world', 'add_picket_fence': 'world', 'add_hazard_gate': 'world', 'setup_render': 'lighting', 'set_mood': 'lighting', 'set_dof': 'lighting', 'speak': 'lipsync', 'hiccup': 'lipsync', 'sync_speech': 'lipsync', 'auto_blink': 'lipsync', 'look_at': 'actions', 'live_idle': 'actions', 'walk_to': 'actions', 'run_to': 'actions', 'talk_gestures': 'actions', 'react': 'actions', 'hold_prop': 'actions', 'throw_arc': 'actions', 'squash_stretch': 'actions', 'cam_two_shot': 'camera', 'cam_ots': 'camera', 'cam_low_angle': 'camera', 'cam_closeup_punch': 'camera', 'cam_chase': 'camera', 'shake': 'camera', 'add_rim_light': 'lighting', 'cinema_compositor': 'lighting', 'build_full_town_horizon': 'world', 'ensure_spacing': 'world', 'add_ambient_life': 'world', 'validate_scene': 'qa'}

def __getattr__(name):
    module = _EXPORTS.get(name)
    if module is None: raise AttributeError(name)
    value = getattr(import_module("." + module, __name__), name)
    globals()[name] = value
    return value
