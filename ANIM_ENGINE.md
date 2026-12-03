# Reusable R6 animation engine

`anim_engine.py` provides an articulated, uncostumed R6 body and animation primitives; it does not create environments, props or story-specific cast. The caller supplies colors, places characters and creates every set and prop. Blender 4.2 and NumPy (bundled with Blender) are required. Character faces point toward local -Y; Z is up. The 1024-pixel procedural face masks are packed in memory, and render flush just in front of the cylindrical face.

```python
from anim_engine import *
c = build_r6_character('Actor', location=(0, 0, 0), skin=(.75,.34,.12,1), torso_color=(.08,.4,.65,1), limb_color=(.15,.18,.28,1))
assert_no_character_overlap([c], min_dist=1.35)
apply_auto_blink(c, start=1, end=192)
apply_lip_sync(c, [(65,102)], audio_path=None)  # only this actor speaks here
anim_walk_cycle(c, 1, 60)
anim_talk_gestures(c, [(65,102)])
anim_shock_jump(c, 110)
anim_panic_headgrab(c, 123, 155)
anim_celebrate_bounce(c, 157, 192)
```

`apply_lip_sync` accepts an MP3 path when FFmpeg is on PATH and uses its decoded frame-aligned amplitude; otherwise it creates a rhythmic approximation. It does not infer speakers or spoken words. Facial expressions are set with `set_expression(character, frame, expression)`. Talk shapes are restricted to explicit windows and blinks are suppressed for panic, shock, anger and already-closed eyes. `anim_idle_breathe`, `anim_point_accuse`, `anim_lean_inspect`, and `camera_engine` are also available. These functions insert keyframes into pivot channels; callers should schedule conflicting motions deliberately. Distance guards check character roots at the current scene frame, not mesh or prop collisions.

The manual workflow defaults to 20 CPU chunks at four Blender threads and supports `motion_test`, which renders the separate original test scene without audio. It sets the requested BVH and denoise options, but a smoke test or these settings cannot guarantee immunity from all Blender or driver crashes. Measure runtime on the actual runner.
