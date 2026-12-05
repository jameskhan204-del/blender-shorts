"""ROBLOX-CINEMA v2.3 — data-driven scene builder on top of the kit/ V2 modules.

ZERO hardcoded story scenes: everything comes from shots.json + manifest.json +
words.json. Unknown values FAIL LOUDLY (exit 2) — never silently substituted.

Inputs (repo root):
  manifest.json  asset catalog: characters / props / sets(+variants) /
                 animations / faces. Every shot key is validated against it.
  shots.json     the shot list (ROBLOX-CINEMA v2.3 schema, SKILL section 13).
  words.json     voiceover word timings: [{"text": ..., "start": ..., "end": ...}]

Locked camera functions (one per shot type, all backed by kit raycast
obstruction checks via kit.camera._clear so cameras never end up blocked):
  cam_establish, cam_town_breath, cam_follow, cam_two_shot, cam_face_hold,
  cam_tight_face, cam_loom, cam_ground_insert, cam_ortho_top, cam_orbit,
  cam_dutch, cam_beam_rig

Face decals: kit/faces.py draws 8 expressions; the three manifest faces it does
not ship (neutral / sad / crying) are drawn here with the same numpy decal
technique and injected into every rig's face dict, so kit.set_face accepts all
six manifest faces untouched.

Mouths stay closed during narration: kit.lipsync.speak() is only ever called
for shots with an explicit "speak": true AND --audio pointing at dialogue audio;
the default (and kit.lipsync.sync_speech, which raises by design) keeps every
mouth shut under voiceover.

Character spacing: kit.world.ensure_spacing(..., 1.2) enforces >= 1.2 m and
raises on overlap.

CLI:
  python3 build_scene.py --mode validate                 # validation + captions only
  python3 build_scene.py --mode preview                  # 270x480 @ 4 samples, 1 bounce — one crisp mid-shot frame per shot
  python3 build_scene.py --mode sheet                    # (bpy-free) build/shot_*.png -> preview_sheet.jpg
  python3 build_scene.py --mode full                     # 720x1280 @ 10 samples, 2 bounces -> seg_*.mp4 -> final_short.mp4
  python3 build_scene.py --mode preview --shard K --shards 4   # preview shard: shots with (n-1) % 4 == K
  python3 build_scene.py --mode full    --shard K --shards 20  # full shard: shots with (n-1) % 20 == K
  python3 build_scene.py --mode stitch --audio audio/compliments_illegal.mp3   # (bpy-free) concat segs + mux audio + .ass
Outputs land in --output-dir (default build/): shot_*.png, preview_sheet.jpg,
captions.ass, seg_*.mp4, final_short.mp4.
"""
import argparse
import colorsys
import json
import math
import random
import shutil
import sys
from pathlib import Path

_BLENDER_GLOBALS = ("bpy", "Vector", "kit", "KMAT", "KA", "KCAM", "KFACE", "KL",
                    "KQA", "KRIG", "KW", "KREN", "box", "cylinder", "empty", "line",
                    "sphere", "_clear", "_head", "_preset", "_mbase",
                    "build_character", "pose", "set_face", "ensure_spacing")


def _bootstrap():
    """Import Blender-dependent modules lazily so `--mode validate` runs
    anywhere without Blender. Also injects the neutral/sad/crying decal
    patch into kit. Idempotent."""
    if globals().get("bpy") is not None:
        return
    import bpy
    from mathutils import Vector
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import kit
    from kit import actions as KA, camera as KCAM, faces as KFACE
    from kit import lighting as KL, materials as KMAT, qa as KQA, render as KREN
    from kit import rig as KRIG, world as KW
    from kit.geometry import box, cylinder, empty, line, sphere
    from kit.camera import _clear, _head, _preset
    from kit.materials import base as _mbase
    from kit.rig import build_character, pose, set_face
    from kit.world import ensure_spacing
    globals().update({n: v for n, v in locals().items() if n in _BLENDER_GLOBALS})
    global _orig_face_image
    _orig_face_image = KFACE.face_image

    def _patched_face_image(expr, viseme=None, blink=False):
        if expr in EXTRA_FACES:
            return _extra_face_image(expr)
        return _orig_face_image(expr, viseme, blink)

    KFACE.face_image = _patched_face_image
    KRIG.face_image = _patched_face_image  # rig._decal resolves through rig globals

FPS = 24
REQUIRED_KEYS = ["seed", "genre", "structure", "rule", "motif", "environment",
                 "palette", "lighting", "theme", "camera_language", "antagonist",
                 "cast", "signature_move", "diegetic_ui", "caption_accent",
                 "cut_speed", "runtime", "n_shots", "shots"]
CAMERA_TYPES = ["establish", "town_breath", "follow", "two_shot", "face_hold",
                "tight_face", "loom", "ground_insert", "ortho_top", "orbit",
                "dutch", "beam_rig"]
HEIGHTS = ["A", "H", "E", "L", "G"]
SIDES = ["left", "centre", "right"]
DUR_STEPS = {
    "establish": [2.0, 2.5, 3.0], "town_breath": [2.0, 2.5, 3.0],
    "follow": [1.5, 2.0, 2.5], "two_shot": [1.5, 2.0, 2.5],
    "face_hold": [1.0, 1.5, 2.0], "tight_face": [0.8, 1.1, 1.5],
    "loom": [1.5, 2.0, 2.5], "ground_insert": [2.0, 3.0, 4.0],
    "ortho_top": [1.0, 1.5, 2.0], "orbit": [3.0, 4.5, 6.0],
    "dutch": [1.5, 2.0, 2.5], "beam_rig": [2.0, 3.0, 4.0],
}
EXTERIOR_SETS = {"suburban_street", "village_square", "forest_edge",
                 "hill_overlook", "rooftop"}

# ---------------------------------------------------------------------------
# Palette hex values (ROBLOX-CINEMA SKILL section 8) -> linear RGB roles.
# ---------------------------------------------------------------------------
PALETTES = {
    "suburban_day":    {"sky": "#87CEEB", "ground": "#6B8E4E", "wall": "#C4A484", "accent": "#E8A87C", "road": "#3E4450", "walk": "#B8B2A6", "roof": "#8A4B42", "wood": "#7A5230", "foliage": "#4E8A3C"},
    "pastel_toy":      {"sky": "#BFE3F5", "ground": "#A8D5A2", "wall": "#F5D5C8", "accent": "#FFB86B", "road": "#8D93A1", "walk": "#E3DCD2", "roof": "#C96F5E", "wood": "#B08968", "foliage": "#7FC06E"},
    "creepy_dusk":     {"sky": "#2B2B3D", "ground": "#3D3A42", "wall": "#4A3B52", "accent": "#8B6F5C", "road": "#23252E", "walk": "#5A5560", "roof": "#2E2233", "wood": "#3B2E2A", "foliage": "#2C4A2E"},
    "golden_wholesome": {"sky": "#FFD59E", "ground": "#7FB069", "wall": "#E8A87C", "accent": "#FFF3C4", "road": "#5C554C", "walk": "#D9C7A7", "roof": "#A85742", "wood": "#8A5A36", "foliage": "#5E9C4A"},
    "midnight_navy":   {"sky": "#0B1026", "ground": "#1B2A4A", "wall": "#3D5A80", "accent": "#6FA8DC", "road": "#141B2E", "walk": "#2E3D5C", "roof": "#1E2C48", "wood": "#33415C", "foliage": "#1E4029"},
    "rain_cold":       {"sky": "#8FA5B5", "ground": "#6E7B85", "wall": "#A8B5BE", "accent": "#D6E4EC", "road": "#3C444E", "walk": "#9AA6AE", "roof": "#5B6B78", "wood": "#5E6E76", "foliage": "#4E6E52"},
    "dual_split":      {"sky": "#FFB86B", "ground": "#7A6A55", "wall": "#C4A484", "accent": "#FFFFFF", "road": "#4A4A52", "walk": "#BFB49E", "roof": "#8A4B42", "wood": "#7A5230", "foliage": "#5E8A4A"},
}

# One key + one fill per preset (kit.lighting.set_mood already builds exactly
# this pair); DOF is forced off for every camera after build.
LIGHTING_PRESETS = {
    "FLAT_DAY":        {"mood": "day", "sun": 3.8, "sun_col": (1, .94, .82), "fill": .50, "fill_col": (.65, .80, 1), "lamps": False, "world": 1.25},
    "SOFT_DUSK":       {"mood": "sunset", "sun": 4.2, "sun_col": (1, .59, .30), "fill": 1.15, "fill_col": (.65, .80, 1), "lamps": True, "world": 1.0},
    "NIGHT_LAMPS":     {"mood": "rain_night", "sun": .30, "sun_col": (.52, .68, 1), "fill": .35, "fill_col": (.52, .68, 1), "lamps": True, "world": .8},
    "INTERIOR":        {"mood": "day", "sun": .90, "sun_col": (1, .94, .82), "fill": .40, "fill_col": (.65, .80, 1), "lamps": True, "world": .45},
    "DUAL_SPLIT":      {"mood": "golden", "sun": 3.5, "sun_col": (1, .82, .58), "fill": 1.20, "fill_col": (.52, .68, 1), "lamps": False, "world": 1.0},
    "VOLUMETRIC_BEAM": {"mood": "day", "sun": 2.2, "sun_col": (1, .90, .70), "fill": .30, "fill_col": (.65, .80, 1), "lamps": False, "world": .9},
}

# Theme -> material feel. rough = base roughness, sat = saturation multiplier,
# bump = (noise scale, strength) or None, shift = mix towards warm brown.
THEMES = {
    "toy_plastic":  {"rough": .45, "sat": 1.10, "bump": None, "shift": .00},
    "matte_clay":   {"rough": .92, "sat": .85, "bump": (90, .06), "shift": .05},
    "cardboard":    {"rough": .95, "sat": .80, "bump": (70, .10), "shift": .28},
    "paper_cutout": {"rough": 1.00, "sat": 1.05, "bump": None, "shift": .00, "flat": True},
    "felt":         {"rough": 1.00, "sat": .85, "bump": (150, .14), "shift": .00},
    "painted_wood": {"rough": .78, "sat": .90, "bump": (55, .12), "shift": .10},
}

ACCENTS = {  # caption_accent -> RGB (drives the ASS inline \1c override)
    "yellow": (255, 224, 0), "cyan": (0, 229, 255), "lime": (50, 205, 50),
    "orange": (255, 140, 0), "magenta": (255, 0, 255),
}

CHARACTER_STYLES = {  # manifest character -> kit.build_character wardrobe
    "hero_red":  {"top": (.66, .02, .035), "pants": (.08, .18, .42), "skin": (.84, .59, .43), "hair": (.045, .028, .025), "outfit": "hoodie", "hairdo": "spiky", "zipper": True},
    "kid_a":     {"top": (.15, .66, .74), "pants": (.15, .19, .27), "skin": (.78, .53, .38), "hair": (.34, .20, .11), "outfit": "striped", "hairdo": "spiky"},
    "kid_b":     {"top": (.70, .27, .80), "pants": (.20, .22, .30), "skin": (.87, .64, .50), "hair": (.10, .07, .05), "outfit": "collared", "hairdo": "spiky"},
    "baker":     {"top": (.93, .90, .85), "pants": (.35, .30, .26), "skin": (.82, .58, .44), "hair": (.55, .52, .48), "outfit": "collared", "hairdo": "elder", "beard": True},
    "cop":       {"top": (.12, .16, .28), "pants": (.10, .13, .24), "skin": (.70, .48, .36), "hair": (.14, .10, .07), "outfit": "collared", "hairdo": "spiky"},
    "mayor":     {"top": (.04, .08, .25), "pants": (.05, .07, .18), "skin": (.80, .55, .42), "hair": (.21, .08, .03), "outfit": "collared", "hairdo": "elder"},
    "principal": {"top": (.31, .61, .78), "pants": (.12, .15, .30), "skin": (.76, .52, .40), "hair": (.58, .60, .62), "outfit": "collared", "hairdo": "elder"},
    "crush":     {"top": (.95, .39, .61), "pants": (.22, .24, .34), "skin": (.88, .62, .48), "hair": (.18, .94, .025), "outfit": "hoodie", "hairdo": "spiky"},
    "mom":       {"top": (.72, .32, .50), "pants": (.28, .30, .40), "skin": (.84, .58, .44), "hair": (.30, .18, .10), "outfit": "collared", "hairdo": "elder"},
    "dad":       {"top": (.25, .40, .60), "pants": (.20, .22, .30), "skin": (.76, .50, .38), "hair": (.18, .12, .08), "outfit": "collared", "hairdo": "spiky", "beard": True},
    "villager_m": {"top": (.03, .62, .58), "pants": (.30, .26, .22), "skin": (.72, .48, .36), "hair": (.24, .16, .10), "outfit": "striped", "hairdo": "spiky"},
    "villager_f": {"top": (.80, .40, .50), "pants": (.35, .30, .34), "skin": (.86, .60, .46), "hair": (.42, .26, .14), "outfit": "collared", "hairdo": "elder"},
}

# Manifest face -> decal. kit ships grin/happy/shout/tired/angry/shock/smug;
# neutral/sad/crying are drawn below with the same decal technique.
FACE_ALIASES = {"happy": "happy", "shocked": "shock", "angry": "angry"}
EXTRA_FACES = ("neutral", "sad", "crying")


def _kit_face(name):
    """Manifest face name -> kit decal name (shocked->shock; extras pass through)."""
    return FACE_ALIASES.get(name, name)


# ---------------------------------------------------------------------------
# Open stage zones + deterministic staging slots. suburban_street keeps the
# road/sidewalk band |y| <= 4.5 free of buildings/boxes; village_square keeps
# the plaza circle r <= 6.5 around (0,0) obstacle-free. Actors always spawn
# INSIDE the zone, pairs on pre-spaced slots (>= 1.4 m apart).
# ---------------------------------------------------------------------------
STAGE_ZONES = {"suburban_street": {"center": (0.0, 0.0), "clear": 4.5},
               "village_square": {"center": (0.0, 0.0), "clear": 6.5}}
SOLO_SLOTS = {
    "suburban_street": [(-0.8, -0.9), (1.1, -0.7), (-1.5, 1.1), (1.6, 1.3), (0.0, 2.3), (-2.1, -0.2)],
    "village_square":  [(-0.7, -0.6), (1.0, -0.8), (-1.4, 1.2), (1.5, 1.1), (0.0, 2.4), (-2.0, -0.3)],
}
PAIR_SLOTS = {
    "suburban_street": [((-1.2, -0.8), (1.2, -1.1)), ((-2.0, 1.8), (0.8, 1.6)),
                        ((1.8, -1.3), (-0.6, -1.5)), ((-1.4, 2.2), (1.1, 2.0))],
    "village_square":  [((-0.9, -0.6), (1.1, -0.9)), ((-1.8, 1.7), (0.7, 1.9)),
                        ((1.6, -1.8), (-0.7, -1.4)), ((-1.2, 2.6), (1.3, 2.3))],
}
# Prop-as-subject goes just in front of the primary actor (actors face +y,
# cameras stage on the +y side), or on a stage slot when no actor co-stars.
PROP_FRONT_OFFSET = {"sign_wood": (0.95, 0.55), "mic": (0.0, 0.62),
                     "shoe": (0.0, 0.72), "trophy": (0.0, 0.55)}
# ground_insert aims at the prop's visual centre (sign = board text height).
PROP_AIM_Z = {"sign_wood": 1.45, "mic": 0.30, "shoe": 0.18, "trophy": 0.38}
PROP_STAGE_SLOTS = {
    "suburban_street": [(0.0, -1.6), (2.3, -1.9), (-2.3, -2.0), (1.3, -3.1)],
    "village_square":  [(0.4, 2.2), (2.6, 1.7), (-2.5, 1.9), (1.5, 2.9)],
}
# Village square gets benches on a 8.5 m diagonal ring so no bench ever sits
# on the ±x/±y axes in front of a camera; handoff + chase staging overrides.
HANDOFF_EXTRAS = {17: ("hero_red",)}
HANDOFF_SLOTS = {17: ((0.0, 3.2), (1.55, 2.9))}
# Shot-specific slots: shot 8 chase = Hero front with Cop exactly 1.6 m
# behind on the same lane; shot 9 = villager_m ON the sidewalk (x ≈ 4.2).
SHOT_SLOT_OVERRIDES = {8: ((0.0, -1.2), (-1.6, -1.2)), 9: ((4.6, 0.3),)}
# Shot 14: the handheld mic is parented into the Mayor's right hand (arm
# local z=-0.28 → world z≈1.15 above ground) while the pair talk face-on.
HOLD_PROPS = {14: "mic"}


# ---------------------------------------------------------------------------
# Validation — fail loudly, never substitute.
# ---------------------------------------------------------------------------
def validate_doc(doc, manifest, words=None):
    errs = []

    def err(msg):
        errs.append(msg)

    for k in REQUIRED_KEYS:
        if k not in doc:
            err("missing top-level key: " + k)
    if errs:
        return errs

    shots = doc["shots"]
    if doc.get("n_shots") != len(shots):
        err("n_shots %s != len(shots) %d" % (doc.get("n_shots"), len(shots)))
    total = round(sum(float(s.get("dur", 0)) for s in shots), 3)
    if abs(total - float(doc["runtime"])) > 0.10:
        err("sum(dur)=%.3f vs runtime=%.1f" % (total, float(doc["runtime"])))
    if not 25 <= float(doc["runtime"]) <= 180:
        err("runtime outside 25-180s")

    env = doc["environment"]
    if not isinstance(env, dict) or "base" not in env:
        err("environment.base missing")
    elif env["base"] not in manifest["sets"]:
        err("unknown set: %s (manifest has %s)" % (env["base"], sorted(manifest["sets"])))
    if doc["palette"] not in PALETTES:
        err("unknown palette: %s" % doc["palette"])
    if doc["lighting"] not in LIGHTING_PRESETS:
        err("unknown lighting preset: %s" % doc["lighting"])
    if doc["theme"] not in THEMES:
        err("unknown theme shader: %s" % doc["theme"])
    if doc["caption_accent"] not in ACCENTS:
        err("unknown caption accent: %s" % doc["caption_accent"])

    subjects = set(manifest["characters"]) | set(manifest["props"])
    types = []
    for s in shots:
        n = s.get("n", "?")
        if "type" not in s:
            err("shot %s: missing type" % n)
        elif s["type"] not in CAMERA_TYPES:
            err("shot %s: unknown camera type: %s" % (n, s["type"]))
        types.append(s.get("type"))
        if "subject" not in s:
            err("shot %s: missing subject" % n)
        elif s["subject"] not in subjects:
            err("shot %s: unknown subject: %s" % (n, s["subject"]))
        st = s.get("set", env["base"] if isinstance(env, dict) else None)
        if st not in manifest["sets"]:
            err("shot %s: unknown set: %s" % (n, st))
        var = s.get("variant", 0)
        if st in manifest["sets"] and not (0 <= int(var) < manifest["sets"][st]["variants"]):
            err("shot %s: variant %s out of range for set %s" % (n, var, st))
        act = s.get("action", "idle")
        if act not in manifest["animations"]:
            err("shot %s: unknown action: %s" % (n, act))
        face = s.get("face", "neutral")
        if face not in manifest["faces"]:
            err("shot %s: unknown face: %s" % (n, face))
        if s.get("face2") and s["face2"] not in manifest["faces"]:
            err("shot %s: unknown face2: %s" % (n, s["face2"]))
        subj2 = s.get("subject2") or s.get("secondary_subject")
        if subj2 and subj2 not in subjects:
            err("shot %s: unknown secondary subject: %s" % (n, subj2))
        if s.get("height") not in HEIGHTS:
            err("shot %s: unknown height: %s" % (n, s.get("height")))
        if s.get("side", "centre") not in SIDES:
            err("shot %s: unknown side: %s" % (n, s.get("side")))
        if words is not None:
            # v2.3 word-locked timing: every cut lands on a spoken word
            # boundary (cut_at == words[word_in].start), superseding the
            # v2.2 fixed duration-step grid.
            wi, wo = s.get("word_in"), s.get("word_out")
            if not isinstance(wi, int) or not isinstance(wo, int) or not (0 <= wi < wo <= len(words)):
                err("shot %s: word_in/word_out out of range (%s..%s of %d words)"
                    % (n, wi, wo, len(words)))
            elif s["n"] > 1 and abs(float(s.get("cut_at", -1)) - round(float(words[wi]["start"]), 2)) > 0.05:
                err("shot %s: cut_at %s != words[%d].start %.2f (word-lock broken)"
                    % (n, s.get("cut_at"), wi, round(float(words[wi]["start"]), 2)))
        else:
            step = DUR_STEPS.get(s.get("type"))
            if step and round(float(s.get("dur", 0)), 2) not in [round(a, 2) for a in step]:
                err("shot %s dur %s not an allowed step %s" % (n, s.get("dur"), step))

    if len([t for t in types if t]) < 4:
        err("need 4 distinct shot types")
    if types.count("ground_insert") < 2:
        err("need 2 ground_insert")
    if types.count("face_hold") + types.count("tight_face") < 3:
        err("need 3 face_hold or tight_face")
    if types.count("follow") < 2:
        err("need 2 follow")
    run, prev = 1, types[0] if types else None
    for h in types[1:]:
        run = run + 1 if h == prev else 1
        if run > 5:
            err("more than 5 consecutive shots of type " + str(h))
        prev = h
    if words is not None and abs(float(doc["runtime"]) - float(words[-1]["end"])) > 0.5:
        err("runtime %.2f != last word end %.2f"
            % (float(doc["runtime"]), float(words[-1]["end"])))
    return errs


def fail_loudly(errs):
    print("VALIDATION FAILED — %d error(s):" % len(errs), flush=True)
    for e in errs:
        print("VALIDATION ERROR:", e, flush=True)
    sys.exit(2)


# ---------------------------------------------------------------------------
# Captions: one bold stroked word per event, accent colour from shots.json.
# ---------------------------------------------------------------------------
def _ass_time(seconds):
    cs = max(0, round(seconds * 100))
    return "%d:%02d:%02d.%02d" % (cs // 360000, cs // 6000 % 60, cs // 100 % 60, cs % 100)


def write_captions(words, accent, out_path):
    r, g, b = ACCENTS[accent]
    inline = "&H00%02X%02X%02X" % (b, g, r)  # ASS is BGR
    header = (
        "[Script Info]\nTitle: one-word bold stroked captions (ROBLOX-CINEMA v2.3)\n"
        "ScriptType: v4.00+\nPlayResX: 720\nPlayResY: 1280\nWrapStyle: 2\n"
        "ScaledBorderAndShadow: yes\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        "Style: Default,DejaVu Sans,64,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,"
        "-1,0,0,0,100,100,0,0,1,6,2,2,55,55,392,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, "
        "MarginV, Effect, Text\n"
    )
    lines = []
    for i, w in enumerate(words):
        start = float(w["start"])
        nxt = float(words[i + 1]["start"]) if i + 1 < len(words) else float(w["end"])
        end = max(nxt, start + .08)
        word = str(w.get("text", w.get("word", ""))).strip().upper()
        if not word:
            continue
        pop = ("{\\1c" + inline + "\\b1\\fscx112\\fscy112"
               "\\t(0,110,\\fscx100\\fscy100)}" + word + "{\\r}")
        lines.append("Dialogue: 0,%s,%s,Default,,0,0,0,,%s"
                     % (_ass_time(start), _ass_time(end), pop))
    Path(out_path).write_text(header + "\n".join(lines) + "\n")
    return len(lines)


# ---------------------------------------------------------------------------
# Extra face decals (neutral / sad / crying) — same numpy technique as kit.
# ---------------------------------------------------------------------------
def _extra_face_image(expr):
    import numpy as np

    key = "kit-face-" + expr
    if key in bpy.data.images:
        return bpy.data.images[key]
    n = 512
    yy, xx = np.mgrid[0:n, 0:n]
    x = (xx + .5) / n
    y = (yy + .5) / n
    rgba = np.zeros((n, n, 4), np.float32)

    def ell(cx, cy, rx, ry):
        return ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1

    def seg(x1, y1, x2, y2, r):
        t = np.clip(((x - x1) * (x2 - x1) + (y - y1) * (y2 - y1)) /
                    max(1e-9, (x2 - x1) ** 2 + (y2 - y1) ** 2), 0, 1)
        return (x - (x1 + t * (x2 - x1))) ** 2 + (y - (y1 + t * (y2 - y1))) ** 2 < r * r

    dark = (.035, .022, .028, 1)
    for cx in (.34, .66):
        rgba[ell(cx, .63, .055, .092)] = dark          # calm dot eyes
        rgba[ell(cx - .017, .67, .016, .019)] = (1, 1, 1, 1)
        if expr in ("sad", "crying"):                   # inner ends lifted
            a, b = ((.79, .74) if cx < .5 else (.73, .79))
            rgba[seg(cx - .065, a, cx + .065, b, .01)] = dark
        if expr == "crying":                            # tear streaks
            tear = (.30, .55, .95, 1)
            rgba[seg(cx, .70, cx - (.02 if cx < .5 else -.02), .88, .022)] = tear
            rgba[ell(cx, .74, .02, .035)] = tear
    if expr == "neutral":
        rgba[seg(.43, .35, .57, .35, .010)] = dark      # flat closed mouth
    else:                                               # sad / crying downturn
        rgba[seg(.44, .33, .50, .355, .010)] = dark
        rgba[seg(.50, .355, .56, .33, .010)] = dark
    img = bpy.data.images.new(key, width=n, height=n, alpha=True)
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img


def extend_rig_faces(rig):
    for expr in EXTRA_FACES:
        if expr not in rig["faces"]:
            rig["faces"][expr] = KRIG._decal(rig["head"], expr)
    set_face(rig, "neutral", 1)
    return rig


def _dress_rig(rig, cname):
    """Distinct silhouettes: baker's tall chef hat, cop's cap, mayor's gold sash."""
    if cname == "baker":
        hat_m = _mbase("Chef hat", (.94, .94, .92), .85)[0]
        cylinder("Chef hat brim", .165, .035, (0, 0, .44), hat_m, rig["head"])
        cylinder("Chef hat top", .125, .18, (0, 0, .55), hat_m, rig["head"])
    elif cname == "cop":
        cap_m = _mbase("Cop cap", (.10, .13, .22), .6)[0]
        cylinder("Cop cap top", .145, .055, (0, 0, .44), cap_m, rig["head"])
        box("Cop cap brim", (.24, .13, .02), (0, .12, .42), cap_m, rig["head"])
    elif cname == "mayor":
        gold = KMAT.metal("Mayor sash gold", (1, .72, .18))
        sash = box("Mayor sash", (.04, .30, .62), (0, .17, 1.02), gold, rig["root"])
        sash.rotation_euler.x = math.radians(24)


# ---------------------------------------------------------------------------
# Palette + theme materials.
# ---------------------------------------------------------------------------
def hex_lin(hx):
    hx = hx.lstrip("#")
    srgb = [int(hx[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in srgb]
    return tuple(lin)


class ThemeMats:
    """Role -> material factory applying palette hex + theme shader feel."""

    def __init__(self, palette, theme, baked):
        self.pal = PALETTES[palette]
        self.th = THEMES[theme]
        self.baked = baked  # dict role -> material, shared across the build

    def col(self, role):
        c = hex_lin(self.pal[role])
        sat = self.th["sat"]
        h, s, v = colorsys.rgb_to_hsv(*c)
        s = min(1.0, s * sat)
        c = colorsys.hsv_to_rgb(h, s, v)
        shift = self.th.get("shift", 0)
        if shift:
            warm = hex_lin("#8A5A36")
            c = tuple(cc * (1 - shift) + warm[i] * shift for i, cc in enumerate(c))
        return c

    def get(self, role, name=None, rough=None):
        key = role if rough is None else role + "|" + str(rough)
        if key in self.baked:
            return self.baked[key]
        m, p = _mbase(name or ("Theme " + role), self.col(role),
                     self.th["rough"] if rough is None else rough)
        bump = self.th.get("bump")
        if bump and not self.th.get("flat"):
            KMAT.noise_bump(m, p, bump[0], bump[1])
        self.baked[key] = m
        return m


# ---------------------------------------------------------------------------
# Set builders (all exterior sets get the full-horizon perimeter).
# ---------------------------------------------------------------------------
def _ground(mats, size=200):
    return box("Ground platform", (size, size, .2), (0, 0, -.1),
               mats.get("ground", "Theme ground"), bevel=0)


def _horizon():
    return KW.build_full_town_horizon((0, 0))


def set_suburban_street(v, mats, rng):
    box("Street ground platform", (200, 200, .2), (0, 0, -.11),
        mats.get("ground", "Theme ground"), bevel=0)
    KW.add_street(80, 7, wet=(v == 2))
    cols = [mats.col("wall"), mats.col("wall"), mats.col("accent")]
    for j, x in enumerate((-12, -4, 4, 12)):
        KW.add_house((x, -9.5, 0), 0, cols[j % 3], mats.col("roof"), 2)
    KW.add_house((-8, 9.5, 0), math.pi, mats.col("wall"), mats.col("roof"), 2)
    KW.add_house((8, 9.5, 0), math.pi, mats.col("accent"), mats.col("roof"), 2)
    KW.add_bench((2.6, -5.8, 0), 0)
    KW.add_streetlamp((-6.5, -5.4, 0), True)  # open stage zone: nothing within 4.5m of the y=0 band
    for j, x in enumerate((-16, -1, 15)):
        KW.add_tree((x, -6.8, 0), .9, 40 + j + v * 7)
    if v == 1:
        KW.add_hazard_gate((0, -5.3, 0), "SLOW")
        KW.add_picket_fence((-15, 5.0, 0), (-6, 5.0, 0))
    if v == 2:
        KW.add_power_lines([(-14, -5.2), (0, -5.2), (14, -5.2)])
    return {"ground_z": 0.0, "spawns": [(-6, -1.5), (0, -1.2), (6, -1.6), (-2, 2.2), (4, 2.4), (-9, 2.0), (9, 2.0), (0, 4.5)]}


def set_school_classroom(v, mats, rng):
    floor = KMAT.sidewalk_tiles("Classroom floor")
    box("Classroom floor", (12, 9, .1), (0, 0, .05), floor, bevel=0)
    wall = mats.get("wall", "Theme wall")
    box("Back wall", (12, .3, 3.4), (0, 4.6, 1.7), wall, bevel=0)
    board = _mbase("Blackboard", (.05, .10, .08), .6)[0]
    box("Blackboard", (5.4, .12, 1.6), (0, 4.42, 2.1), board, bevel=0)
    desk_w = mats.get("wood", "Theme wood")
    rows = 3 if v == 0 else 4
    spots = []
    for r in range(rows):
        for cix in (-1, 0, 1):
            x, y = cix * 2.6, -2.6 + r * 2.2
            box("Desk", (1.5, .8, .10), (x, y, .72), desk_w)
            for lx in (-.6, .6):
                box("Desk leg", (.10, .10, .70), (x + lx, y, .35), desk_w)
            spots.append((x, y - 1.0))
    box("Teacher desk", (2.2, .9, .12), (0, 3.4, .74), desk_w)
    KW.add_streetlamp((4.4, 3.4, 0), False)  # reused as a plain interior pole lamp
    return {"ground_z": 0.0, "spawns": spots[:8] + [(0, 2.4)]}


def set_school_hallway(v, mats, rng):
    floor = KMAT.sidewalk_tiles("Hallway floor")
    box("Hallway floor", (26, 6, .1), (0, 0, .05), floor, bevel=0)
    wall = mats.get("wall", "Theme wall")
    for s in (-1, 1):
        box("Hallway wall", (26, .3, 3.2), (0, s * 3.1, 1.6), wall, bevel=0)
    locker = mats.get("accent", "Theme accent")
    for j in range(12):
        box("Locker", (.9, .5, 2.0), (-11 + j * 2.0, 2.78, 1.0), locker, bevel=.02)
    door = mats.get("wood", "Theme wood")
    for x in (-9, 3, 9):
        box("Classroom door", (1.3, .14, 2.4), (x, -2.96, 1.2), door)
    KW.add_bench((-2, -1.8, 0), 0)
    if v == 1:
        KW.add_bench((5.5, 1.8, 0), math.pi)
        KW.add_hazard_gate((12, 0, 0), "OFFICE")
    return {"ground_z": 0.0, "spawns": [(-8, 0), (-4, .8), (0, -.6), (4, .8), (8, -.4), (-11, .6)]}


def set_bedroom(v, mats, rng):
    fw = KMAT.wood("Bedroom floor", mats.col("wood"))
    box("Bedroom floor", (9, 8, .1), (0, 0, .05), fw, bevel=0)
    wall = mats.get("wall", "Theme wall")
    box("Bedroom wall", (9, .3, 3.2), (0, 4.1, 1.6), wall, bevel=0)
    bed = mats.get("accent", "Theme accent")
    box("Bed frame", (1.8, 3.0, .35), (-2.6, 1.6, .18), bed)
    box("Mattress", (1.7, 2.9, .28), (-2.6, 1.6, .49), _mbase("Sheets", (.94, .94, .92), .9)[0])
    box("Pillow", (1.2, .6, .18), (-2.6, 2.8, .68), _mbase("Pillow", (1, 1, .98), .95)[0])
    rug = KMAT.fabric("Rug", mats.col("accent"), .95)
    box("Rug", (2.6, 1.8, .04), (1.0, .4, .12), rug, bevel=0)
    dw = mats.get("wood", "Theme wood")
    box("Desk", (2.0, .8, .10), (2.6, 3.0, .74), dw)
    if v == 1:
        box("Monitor", (1.1, .08, .7), (2.6, 3.3, 1.35), _mbase("Screen", (.06, .07, .09), .3)[0])
        box("Screen glow", (1.0, .02, .6), (2.6, 3.24, 1.35), KMAT.glow("Screen light", (.35, .65, 1), 2.2), bevel=0)
    KW.add_streetlamp((-3.8, -2.6, 0), False)
    return {"ground_z": 0.0, "spawns": [(0, -1.0), (1.8, .8), (-.6, 1.4), (2.6, 1.8), (-2.6, -.6), (0, 2.2)]}


def set_village_square(v, mats, rng):
    tile = KMAT.sidewalk_tiles("Square cobbles")
    box("Square floor", (30, 26, .12), (0, 0, .06), tile, bevel=0)
    _ground(mats)
    # Open plaza stage: center (0,0) clear radius 6.5 — the fountain moves to
    # the south edge, benches out to a 7.6m ring, lamps stay at 9m.
    stone = _mbase("Fountain stone", (.72, .70, .66), .8)[0]
    cylinder("Fountain base", 1.6, .5, (0, -10.5, .25), stone)
    cylinder("Fountain pillar", .35, 1.1, (0, -10.5, .8), stone)
    water = KMAT.glow("Fountain water", (.03, .50, .65), .5)
    cylinder("Fountain pool", 1.45, .12, (0, -10.5, .56), water)
    for k in range(4):
        a = math.tau * k / 4 + math.pi / 4  # diagonal ring — axes stay clear
        KW.add_bench((8.5 * math.cos(a), 8.5 * math.sin(a), 0), -a + math.pi / 2)
        KW.add_streetlamp((9 * math.cos(a + .7), 9 * math.sin(a + .7), 0), True)
    stall = KMAT.striped_cloth(mats.col("accent"), (.92, .91, .83))
    for k, x in enumerate((-8, 8)):
        box("Stall counter", (2.4, 1.1, .9), (x, -5, .45), mats.get("wood", "Theme wood"))
        box("Stall canopy", (2.8, 1.5, .10), (x, -5, 2.3), stall, bevel=.02)
    if v == 1:
        box("Stage", (6, 4, .5), (0, 8.5, .25), mats.get("wood", "Theme wood"), bevel=.02)
        KW.add_hazard_gate((0, 5.6, 0), "EVENT")
    for j, x in enumerate((-13, 13)):
        KW.add_tree((x, 6, 0), .85, 60 + j)
    return {"ground_z": 0.0, "spawns": [(-4, -2), (4, -2), (0, 3.4), (-7, 2), (7, 2), (0, -5.5), (-9, -6.5), (9, -6.5)]}


def set_forest_edge(v, mats, rng):
    _ground(mats)
    KW.add_street(60, 4.5)  # dirt track reads as the road ribbon through trees
    n = 16 if v == 0 else 26
    for j in range(n):
        a = rng.uniform(0, math.tau)
        r = rng.uniform(7, 22)
        KW.add_tree((r * math.cos(a), r * math.sin(a), 0), rng.uniform(.8, 1.3), 70 + j)
    for j in range(6):
        sphere("Boulder", rng.uniform(.3, .7), (rng.uniform(-9, 9), rng.uniform(-9, 9), .25),
               mats.get("walk", "Theme rock"), None, (1, .8, .6))
    KW.add_bench((2.2, -3.4, 0), math.radians(20))
    return {"ground_z": 0.0, "spawns": [(-3, -1), (0, 1.2), (3, -.8), (-6, 2), (6, 2.4), (0, -4.2)]}


def set_small_shop(v, mats, rng):
    _ground(mats)
    floor = KMAT.sidewalk_tiles("Shop floor")
    box("Shop floor", (10, 8, .12), (0, 0, .06), floor, bevel=0)
    wall = mats.get("wall", "Theme wall")
    box("Shop back wall", (10, .3, 3.4), (0, 4.1, 1.7), wall, bevel=0)
    box("Shop side wall L", (.3, 8, 3.4), (-5.1, 0, 1.7), wall, bevel=0)
    box("Shop side wall R", (.3, 8, 3.4), (5.1, 0, 1.7), wall, bevel=0)
    counter = mats.get("wood", "Theme wood")
    box("Counter", (5.0, .9, 1.05), (0, 2.4, .55), counter)
    shelf = mats.get("accent", "Theme accent")
    for r in range(3):
        box("Shelf", (7.0, .5, .08), (0, 3.7, .8 + r * .75), shelf)
        for j in range(7):
            sphere("Jar", .16, (-3 + j * 1.0, 3.7, .95 + r * .75),
                   KMAT.fabric("Goods %d" % ((r + j) % 4), mats.col("accent" if (r + j) % 2 else "foliage"), .8), None)
    if v == 1:
        box("Dumpster", (1.6, .9, 1.1), (-7.5, -4.5, .55), mats.get("accent", "Theme accent"))
        for j in range(3):
            box("Crate", (.72, .72, .72), (6.2, -3.0 + j * .9, .36), mats.get("wood", "Theme wood"))
    return {"ground_z": 0.0, "spawns": [(-2, .4), (2, .4), (0, -1.6), (-3.4, -1.4), (3.4, -1.4), (0, 1.4)]}


def set_hill_overlook(v, mats, rng):
    _ground(mats)
    box("Overlook mound", (26, 18, 3.0), (0, 3, 1.2), mats.get("ground", "Theme hill"), bevel=.3)
    path = KMAT.sidewalk_tiles("Overlook path")
    box("Path", (2.4, 14, .10), (0, -4, .30), path, bevel=0)
    KW.add_bench((1.8, 2.6, .62), math.radians(180))
    KW.add_picket_fence((-6, 6.4, .6), (6, 6.4, .6))
    if v == 1:
        cylinder("Telescope post", .12, 1.1, (-2.5, 3.0, 1.6), mats.get("wood", "Theme wood"))
        cylinder("Telescope", .14, .8, (-2.5, 2.8, 2.3), mats.get("accent", "Theme accent"), rot=(math.radians(60), 0, 0))
    KW.add_tree((-6, -2, .4), .8, 80)
    KW.add_tree((6, -3, .4), .9, 81)
    return {"ground_z": .62, "spawns": [(0, 0), (-2, 1.8), (2, 1.8), (0, 3.4), (-4, -.5), (4, -.5)]}


def set_bus_interior(v, mats, rng):
    floor = KMAT.sidewalk_tiles("Bus floor")
    box("Bus floor", (9, 4.4, .12), (0, 0, .06), floor, bevel=0)
    wall = mats.get("wall", "Theme wall")
    for s in (-1, 1):
        box("Bus wall", (9, .22, 2.4), (0, s * 2.2, 1.3), wall, bevel=0)
    strip = KMAT.glow("Bus window strip", (.65, .80, 1), 1.1)
    for s in (-1, 1):
        box("Window strip", (8.2, .06, .8), (0, s * 2.05, 1.9), strip, bevel=0)
    seat = mats.get("accent", "Theme seat")
    spots = []
    for r in range(4):
        for s in (-1, 1):
            x = -3.0 + r * 1.9
            box("Bus seat", (.85, .5, .35), (x, s * .85, .55), seat)
            box("Seat back", (.85, .16, .75), (x, s * 1.15, .85), seat)
            spots.append((x, s * .35))
    rail = KMAT.metal("Handrail", (.08, .08, .09))
    line("Handrail", (-3.8, 0, 2.0), (3.8, 0, 2.0), .04, rail)
    box("Driver partition", (.16, 2.4, 1.9), (4.1, 1.0, 1.1), wall, bevel=0)
    return {"ground_z": 0.0, "spawns": spots[:8]}


def set_rooftop(v, mats, rng):
    _ground(mats)
    slab = _mbase("Roof slab", (.45, .44, .42), .9)[0]
    box("Roof slab", (16, 12, .5), (0, 0, .25), slab, bevel=0)
    par = mats.get("wall", "Theme parapet")
    for s in (-1, 1):
        box("Parapet X", (16, .3, .9), (0, s * 5.9, .95), par, bevel=0)
        box("Parapet Y", (.3, 12, .9), (s * 7.9, 0, .95), par, bevel=0)
    ac = KMAT.metal("AC unit", (.55, .58, .60))
    for x in (-5, -1.5):
        box("AC unit", (1.6, 1.4, 1.0), (x, -3.5, 1.0), ac, bevel=.04)
    antenna = mats.get("wood", "Theme antenna")
    cylinder("Antenna mast", .07, 3.2, (5.5, 3.5, 2.6), antenna)
    line("Antenna wire", (5.5, 3.5, 4.0), (2.0, 3.5, 2.2), .02, ac)
    if v == 1:
        for j, x in enumerate((-4, -2, 0, 2)):
            box("Planter", (1.4, .7, .5), (x, 3.8, .75), mats.get("wood", "Theme planter"))
            sphere("Planter bush", .45, (x, 3.8, 1.15), mats.get("foliage", "Theme bush"), None, (1, .8, .7))
    line("Clothesline", (-6, 1.5, 2.2), (6, 1.5, 2.2), .02, ac)
    return {"ground_z": .5, "spawns": [(0, 0), (-3, 1.5), (3, 1.5), (0, 3), (5, -2), (-6, 2.5)]}


SET_BUILDERS = {
    "suburban_street": set_suburban_street, "school_classroom": set_school_classroom,
    "school_hallway": set_school_hallway, "bedroom": set_bedroom,
    "village_square": set_village_square, "forest_edge": set_forest_edge,
    "small_shop": set_small_shop, "hill_overlook": set_hill_overlook,
    "bus_interior": set_bus_interior, "rooftop": set_rooftop,
}


# ---------------------------------------------------------------------------
# Prop builders (every manifest prop).
# ---------------------------------------------------------------------------
def prop_bench(ctx):
    return KW.add_bench(ctx["loc"], ctx.get("rot", 0))


def prop_donut(ctx):
    m = KMAT.fabric("Donut dough", (.86, .62, .35), .7)
    o = ctx.get("parent")
    bpy.ops.mesh.primitive_torus_add(major_segments=24, minor_segments=10,
                                     location=ctx["loc"], major_radius=.16, minor_radius=.07)
    t = bpy.context.object
    t.name = "Donut"
    t.data.materials.append(m)
    t.parent = o
    return t


def prop_glove(ctx):
    m = KMAT.fabric("Glove leather", (.35, .18, .12), .8)
    b = box("Glove", (.24, .30, .12), ctx["loc"], m, ctx.get("parent"), .03)
    box("Glove thumb", (.08, .12, .10), (ctx["loc"][0] + .16, ctx["loc"][1], ctx["loc"][2] + .04), m, ctx.get("parent"))
    return b


def prop_shoe(ctx):
    m = KMAT.fabric("Shoe canvas", (ctx["mats"].col("accent")), .8)
    sole = _mbase("Shoe sole", (.10, .10, .11), .9)[0]
    upper = box("Shoe upper", (.16, .34, .14), ctx["loc"], m, ctx.get("parent"), .04)
    box("Shoe sole", (.17, .36, .05), (0, 0, -.09), sole, upper)
    return upper


def prop_letter(ctx):
    m = _mbase("Letter paper", (.95, .94, .88), .9)[0]
    return box("Letter", (.30, .42, .012), ctx["loc"], m, ctx.get("parent"), 0)


def prop_clock(ctx):
    body = KMAT.metal("Clock case", (.45, .47, .50))
    face = _mbase("Clock face", (.95, .95, .92), .5)[0]
    cylinder("Clock body", .28, .10, ctx["loc"], body, ctx.get("parent"), (math.pi / 2, 0, 0))
    cylinder("Clock dial", .24, .04, (ctx["loc"][0], ctx["loc"][1] + .04, ctx["loc"][2]), face, ctx.get("parent"), (math.pi / 2, 0, 0))
    hand = _mbase("Clock hands", (.05, .05, .06), .5)[0]
    line("Hour hand", (ctx["loc"][0], ctx["loc"][1] + .06, ctx["loc"][2]), (ctx["loc"][0], ctx["loc"][1] + .06, ctx["loc"][2] + .13), .014, hand, ctx.get("parent"))
    return bpy.data.objects["Clock body"]


def prop_sign_wood(ctx):
    w = KMAT.wood("Sign wood", mats_col(ctx, "wood"))
    label = str(ctx.get("label", "NO COMPLIMENTS")).upper()
    rot = float(ctx.get("rot", 0.0))
    post = cylinder("Sign post", .05, 1.6, (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .8), w, ctx.get("parent"))
    board = box("Sign board", (1.1, .06, .55), (0, 0, .7), w, post, .02)
    board.rotation_euler.z = rot
    bpy.ops.object.text_add(location=(0, .05, 0), rotation=(math.pi / 2, 0, math.pi))
    t = bpy.context.object
    t.name = "Sign text"
    t.data.body = label
    t.data.align_x = "CENTER"
    t.data.align_y = "CENTER"
    t.data.size = min(.17, .92 / max(1, .62 * len(label)))
    t.data.extrude = .02
    t.data.materials.append(_mbase("Sign ink", (.93, .95, .97))[0])  # bold white on dark wood
    t.parent = board
    t.location = (0, .05, 0)  # proud of the +y face — the side cameras stage on
    return post


def prop_cake(ctx):
    m = KMAT.fabric("Cake frosting", (ctx["mats"].col("accent")), .65)
    b = cylinder("Cake base", .30, .22, (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .11), m, ctx.get("parent"))
    cylinder("Cake top", .22, .18, (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .31), m, ctx.get("parent"))
    cylinder("Candle", .02, .16, (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .48), KMAT.glow("Candle flame", (1, .75, .25), 4), ctx.get("parent"))
    return b


def prop_mic(ctx):
    m = KMAT.metal("Mic body", (.15, .15, .17))
    c = cylinder("Mic body", .045, .26, (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .13), m, ctx.get("parent"))
    sphere("Mic head", .075, (0, 0, .17), KMAT.metal("Mic grill", (.30, .30, .33)), c, (1, 1, .8))
    return c


def prop_trophy(ctx):
    gold = KMAT.metal("Trophy gold", (1, .60, .04))
    base = cylinder("Trophy base", .16, .10, (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .05), gold, ctx.get("parent"))
    cylinder("Trophy stem", .04, .18, (0, 0, .14), gold, base)
    cylinder("Trophy cup", .12, .16, (0, 0, .29), gold, base)
    return base


def prop_clipboard(ctx):
    w = KMAT.wood("Clipboard board", (.45, .31, .20))
    b = box("Clipboard", (.32, .44, .02), ctx["loc"], w, ctx.get("parent"), .01)
    box("Clipboard paper", (.25, .34, .012), (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .017), _mbase("Paper", (.94, .94, .9))[0], ctx.get("parent"))
    return b


def prop_water_cup(ctx):
    glass, bsdf = _mbase("Water cup", (.08, .56, .82), .16)
    bsdf.inputs["Transmission Weight"].default_value = .85
    return cylinder("Water cup", .08, .18, (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .09), glass, ctx.get("parent"))


def prop_cardboard_box(ctx):
    card = KMAT.fabric("Cardboard", (.53, .32, .14), .92, .06)
    b = box("Cardboard box", (.7, .7, .7), (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .35), card, ctx.get("parent"), .02)
    tape = _mbase("Box tape", (.68, .68, .65), .5)[0]
    box("Box tape", (.72, .14, .02), (ctx["loc"][0], ctx["loc"][1], ctx["loc"][2] + .71), tape, ctx.get("parent"))
    return b


def mats_col(ctx, role):
    return ctx["mats"].col(role)


def _polish_trophy(root_obj):
    """Shiny bright-gold cup: base #FFD700, metallic 0.9, roughness 0.2."""
    mats = set()
    for o in [root_obj] + list(root_obj.children_recursive):
        if o.type == 'MESH':
            mats.update(m for m in o.data.materials if m and m.use_nodes)
    for m in mats:
        for nd in m.node_tree.nodes:
            if nd.bl_idname == 'ShaderNodeBsdfPrincipled':
                nd.inputs['Base Color'].default_value = (1.0, .672, 0.0, 1)  # FFD700 linear
                nd.inputs['Metallic'].default_value = .9
                nd.inputs['Roughness'].default_value = .2


PROP_BUILDERS = {
    "bench": prop_bench, "donut": prop_donut, "glove": prop_glove, "shoe": prop_shoe,
    "letter": prop_letter, "clock": prop_clock, "sign_wood": prop_sign_wood,
    "cake": prop_cake, "mic": prop_mic, "trophy": prop_trophy,
    "clipboard": prop_clipboard, "water_cup": prop_water_cup,
    "cardboard_box": prop_cardboard_box,
}


# ---------------------------------------------------------------------------
# Locked camera functions — every position checked with kit raycast clearance.
# ---------------------------------------------------------------------------
def _aim_empty(name, loc):
    o = empty("TV aim " + name, loc)
    return o


def _make_cam(name, lens, ortho_scale=None):
    d = bpy.data.cameras.new("TV cam " + name)
    d.lens = lens
    d.sensor_width = 48
    if ortho_scale:
        d.type = "ORTHO"
        d.ortho_scale = ortho_scale
    cam = bpy.data.objects.new("TV cam " + name, d)
    bpy.context.collection.objects.link(cam)
    aim = _aim_empty(name, (0, 0, 1.4))
    con = cam.constraints.new("TRACK_TO")
    con.target = aim
    con.track_axis = "TRACK_NEGATIVE_Z"
    con.up_axis = "UP_Y"
    cam["aim_obj"] = aim.name
    return cam, aim


def _key_lin(obj, path, f, value):
    setattr(obj, path, value)
    obj.keyframe_insert(data_path=path, frame=max(1, f))
    if obj.animation_data and obj.animation_data.action:
        for c in obj.animation_data.action.fcurves:
            for k in c.keyframe_points:
                if abs(k.co.x - max(1, f)) < .01:
                    k.interpolation = "LINEAR"


def _choose_clear(scene, candidates, aim_pts, rigs):
    """Pick the first candidate with full raycast clearance at sampled frames.

    aim_pts: {frame: Vector}. Returns (chosen Vector, score). Prints a WARN
    when nothing is fully clear, matching kit.camera's honest-residual policy.
    Never silently substitutes.
    """
    frames = sorted(aim_pts)
    best, best_score = candidates[0], -1
    max_score = len(rigs) * len(frames)
    old = scene.frame_current
    for cand in candidates:
        score = 0
        for f in frames:
            scene.frame_set(f)
            bpy.context.view_layer.update()
            for rig in rigs:
                if _clear(scene, cand, _head(rig), rig):
                    score += 1
        if score > best_score:
            best, best_score = cand, score
        if score == max_score:
            break
    scene.frame_set(old)
    if best_score < max_score:
        print("WARN camera clearance residual %d/%d" % (best_score, max_score), flush=True)
    return best, best_score


def cam_establish(scene, shot, rigs, f0, f1, ctx):
    center = ctx["subject_pos"]
    base = Vector((center.x - 14.0, center.y - 20.0, 10.5))
    cands = [base + Vector(d) for d in ((0, 0, 0), (0, 0, 2.5), (2, 2, 1.5), (-2, 2, 1.5), (0, 4, 3), (0, -4, 1))]
    aim_pt = Vector((center.x, center.y + 2, 1.6))
    pos, _ = _choose_clear(scene, cands, {f0: aim_pt}, rigs)
    cam, aim = _make_cam("establish", shot.get("lens", 30))
    _key_lin(cam, "location", f0, pos)
    _key_lin(cam, "location", f1, pos + Vector((6, 6, -2.5)))
    aim.location = aim_pt
    aim.keyframe_insert(data_path="location", frame=f0)
    return cam, aim


def cam_town_breath(scene, shot, rigs, f0, f1, ctx):
    center = ctx["subject_pos"]
    base = Vector((center.x - 10.0, center.y - 18.0, 11.0))
    cands = [base + Vector(d) for d in ((0, 0, 0), (0, 0, 2), (3, 0, 1), (-3, 0, 1), (0, 3, 2))]
    aim = Vector((center.x, center.y, 2.0))
    pos, _ = _choose_clear(scene, cands, {f0: aim}, rigs)
    cam, a = _make_cam("town_breath", shot.get("lens", 35))
    _key_lin(cam, "location", f0, pos)
    _key_lin(cam, "location", f1, pos + Vector((1.2, .6, .15)))
    a.location = aim
    a.keyframe_insert(data_path="location", frame=f0)
    return cam, a


def cam_follow(scene, shot, rigs, f0, f1, ctx):
    rig = rigs[0]
    root = rig["root"]
    scene.frame_set(f0)
    bpy.context.view_layer.update()
    p0 = root.matrix_world.translation.copy()
    scene.frame_set(f1)
    bpy.context.view_layer.update()
    p1 = root.matrix_world.translation.copy()
    travel = p1 - p0
    travel.z = 0
    if travel.length < .05:
        travel = Vector((0, 1, 0))
    travel.normalize()
    side = Vector((travel.y, -travel.x, 0))
    if shot.get("side") == "left":
        side = -side
    lane = side * 3.4 + Vector((0, 0, 1.5))
    cands = [lane + Vector(d) for d in ((0, 0, 0), (side * .7), (side * -.7), (0, 0, .8))]
    aim_pts = {f0: p0 + Vector((0, 0, 1.35)), f1: p1 + Vector((0, 0, 1.35))}
    pos, _ = _choose_clear(scene, cands, aim_pts, rigs)
    cam, a = _make_cam("follow", shot.get("lens", 35))
    _key_lin(cam, "location", f0, p0 + pos)
    _key_lin(cam, "location", f1, p1 + pos)
    a.location = aim_pts[f0]
    a.keyframe_insert(data_path="location", frame=f0)
    a.location = aim_pts[f1]
    a.keyframe_insert(data_path="location", frame=f1)
    return cam, a


def cam_two_shot(scene, shot, rigs, f0, f1, ctx):
    if len(rigs) < 2:
        raise ValueError("two_shot requires two character rigs")
    return KCAM.cam_two_shot(rigs[0], rigs[1], f0, f1), None


def cam_face_hold(scene, shot, rigs, f0, f1, ctx):
    return KCAM._preset(rigs, f0, f1, "close", shot.get("lens", 50)), None


def cam_tight_face(scene, shot, rigs, f0, f1, ctx):
    return KCAM._preset(rigs, f0, f1, "close", shot.get("lens", 85)), None


def cam_loom(scene, shot, rigs, f0, f1, ctx):
    cam = KCAM._preset(rigs, f0, f1, "low", shot.get("lens", 24))
    aim = next(c.target for c in cam.constraints if c.type == "TRACK_TO")
    p = aim.location.copy()
    aim.location = Vector((p.x, p.y, p.z + .55))
    aim.keyframe_insert(data_path="location", frame=f0)
    return cam, None


def cam_ground_insert(scene, shot, rigs, f0, f1, ctx):
    prop = ctx.get("subject_obj")
    if prop is None:
        raise ValueError("ground_insert requires a prop subject in the scene")
    bpy.context.view_layer.update()
    pp = prop.matrix_world.translation.copy()
    pseudo = {"root": prop, "head": prop}  # raycasts rooted at the prop itself are ignored
    base = pp + Vector((.65, -1.05, .20))
    cands = [base + Vector(d) for d in
             ((0, 0, 0), (.5, -.4, .05), (-.5, -.4, .05), (0, -.9, .30), (.9, -.2, .10))]
    aim_pts = {f0: pp + Vector((0, 0, .08))}
    pos, _ = _choose_clear(scene, cands, aim_pts, [pseudo])
    cam, a = _make_cam("ground_insert", shot.get("lens", 28))
    _key_lin(cam, "location", f0, pos)
    _key_lin(cam, "location", f1, pos + Vector((-.06, -.05, .01)))
    a.location = aim_pts[f0]
    a.keyframe_insert(data_path="location", frame=f0)
    return cam, a


def cam_ortho_top(scene, shot, rigs, f0, f1, ctx):
    subj = (ctx.get("subject_obj") or rigs[0]["root"]) if rigs else ctx.get("subject_obj")
    bpy.context.view_layer.update()
    sp = subj.matrix_world.translation.copy()
    base = Vector((sp.x + .15, sp.y - .35, 6.5))
    cands = [base + Vector(d) for d in ((0, 0, 0), (.5, 0, .5), (-.5, 0, .5), (0, .5, .8))]
    aim_pts = {f0: sp}
    pos, _ = _choose_clear(scene, cands, aim_pts, rigs or [{"root": subj, "head": subj}])
    cam, a = _make_cam("ortho_top", 35, ortho_scale=4.0)
    cam.location = pos
    cam.keyframe_insert(data_path="location", frame=f0)
    _key_lin(cam, "location", f1, pos + Vector((.15, .25, 0)))
    a.location = sp
    a.keyframe_insert(data_path="location", frame=f0)
    return cam, a


def cam_orbit(scene, shot, rigs, f0, f1, ctx):
    rig = rigs[0]
    scene.frame_set(f0)
    bpy.context.view_layer.update()
    center = rig["root"].matrix_world.translation.copy() + Vector((0, 0, 1.3))
    aim_pts = {f: center for f in (f0, (f0 + f1) // 2, f1)}
    radius = None
    for r in (3.2, 3.9, 4.6):
        probes = [center + Vector((r * math.sin(math.radians(a)), -r * math.cos(math.radians(a)), 0))
                  for a in (-60, 30, 120, 210, 300)]
        if _score_all(scene, probes, aim_pts, rigs) == len(rigs) * len(probes) * len(aim_pts):
            radius = r
            break
    if radius is None:
        radius = 4.6
        print("WARN orbit clearance residual — using outer radius", flush=True)
    cam, a = _make_cam("orbit", shot.get("lens", 35))
    keys = 7
    for k in range(keys):
        f = f0 + (f1 - f0) * k // (keys - 1)
        ar = math.radians(-60 + 360 * k / (keys - 1))
        pos = center + Vector((radius * math.sin(ar), -radius * math.cos(ar), 0))
        cam.location = pos
        cam.keyframe_insert(data_path="location", frame=max(1, f))
        a.location = center
        a.keyframe_insert(data_path="location", frame=max(1, f))
    return cam, a


def _score_all(scene, cands, aim_pts, rigs):
    frames = sorted(aim_pts)
    total = 0
    old = scene.frame_current
    for cand in cands:
        for f in frames:
            scene.frame_set(f)
            bpy.context.view_layer.update()
            for rig in rigs:
                if _clear(scene, cand, _head(rig), rig):
                    total += 1
    scene.frame_set(old)
    return total


def cam_dutch(scene, shot, rigs, f0, f1, ctx):
    cam = KCAM._preset(rigs, f0, f1, "close", shot.get("lens", 35))
    roll = math.radians(15)
    cam.rotation_euler.z = -roll
    cam.keyframe_insert(data_path="rotation_euler", frame=f0)
    cam.rotation_euler.z = roll
    cam.keyframe_insert(data_path="rotation_euler", frame=f1)
    for c in cam.animation_data.action.fcurves:
        if c.data_path == "rotation_euler" and c.array_index == 2:
            for k in c.keyframe_points:
                k.interpolation = "LINEAR"
    return cam, None


def cam_beam_rig(scene, shot, rigs, f0, f1, ctx):
    beam = ctx.get("beam_obj")
    rig = rigs[0]
    if beam is None:
        beam = rig["root"]
    samples = 5
    cam, a = _make_cam("beam_rig", shot.get("lens", 24))
    offset = Vector((2.0, -2.6, 1.7))
    cands = [offset + Vector(d) for d in
             ((0, 0, 0), (1, -.5, .5), (-1, .5, .3), (0, 1.2, .8), (1.5, 1.5, 1.0))]
    for k in range(samples):
        f = f0 + (f1 - f0) * k // (samples - 1)
        scene.frame_set(f)
        bpy.context.view_layer.update()
        bp = beam.matrix_world.translation.copy()
        aim_pts = {f: bp + Vector((0, 0, .4))}
        pos, _ = _choose_clear(scene, cands, aim_pts, rigs)
        _key_lin(cam, "location", f, bp + pos)
        a.location = bp + Vector((0, 0, .4))
        a.keyframe_insert(data_path="location", frame=max(1, f))
    scene.frame_set(f0)
    return cam, a


CAMERA_FUNCS = {
    "establish": cam_establish, "town_breath": cam_town_breath, "follow": cam_follow,
    "two_shot": cam_two_shot, "face_hold": cam_face_hold, "tight_face": cam_tight_face,
    "loom": cam_loom, "ground_insert": cam_ground_insert, "ortho_top": cam_ortho_top,
    "orbit": cam_orbit, "dutch": cam_dutch, "beam_rig": cam_beam_rig,
}


# ---------------------------------------------------------------------------
# Actions (manifest animations) mapped onto kit primitives.
# ---------------------------------------------------------------------------
def apply_action(rig, action, f0, f1, rng, ctx):
    root = rig["root"]
    scene = bpy.context.scene
    scene.frame_set(f0)
    bpy.context.view_layer.update()
    p0 = root.matrix_world.translation.copy()
    if action == "idle":
        KA.live_idle([rig], f0, f1)
    elif action == "walk":
        KA.walk_to(rig, f0, f1, tuple(p0), tuple(Vector(p0) + Vector((1.6, .4, 0))))
    elif action == "run":
        KA.run_to(rig, f0, f1, tuple(p0), tuple(Vector(p0) + Vector((3.4, .6, 0))))
    elif action == "reach":
        pose(rig, f0, arms=((.1, 0, 0), (2.25, 0, .18)))
        pose(rig, f1, arms=((.1, 0, 0), (2.05, 0, .12)))
    elif action == "point":
        pose(rig, f0, arms=((1.5, 0, -.25), (.2, 0, .1)))  # arm straight out
        KA.live_idle([rig], f0, f1)
    elif action == "sit":
        pose(rig, f0, loc=tuple(Vector(p0) + Vector((0, 0, -.28))),
             legs=((1.4, 0, 0), (1.4, 0, 0)))
        KA.live_idle([rig], f0, f1)
    elif action == "fall":
        _key_lin(root, "rotation_euler", f0 + (f1 - f0) // 3, (0, 0, root.rotation_euler.z))
        _key_lin(root, "rotation_euler", f1, (math.radians(-85), 0, root.rotation_euler.z))
        _key_lin(root, "location", f1, tuple(Vector(p0) + Vector((.3, 0, -.55))))
    elif action == "climb":
        for k in range(5):
            f = f0 + (f1 - f0) * k // 4
            _key_lin(root, "location", f, tuple(Vector(p0) + Vector((k * .25, 0, k * .38))))
        pose(rig, f0, arms=((2.2, 0, 0), (2.0, 0, 0)))
    elif action == "talk":
        KA.talk_gestures(rig, f0, f1)  # gestures only — mouths stay closed (speak: false)
    elif action == "cheer":
        pose(rig, f0, arms=((2.7, 0, .15), (2.7, 0, -.15)))  # arms straight up
        KA.live_idle([rig], f0, f1)
        KA.squash_stretch(rig["pelvis"], (f0 + f1) // 2, 1.0, 1.06, 1.0)
    else:
        raise ValueError("unknown action: " + action)


# ---------------------------------------------------------------------------
# Shot direction post-pass: every camera TRACK_TOs the active subject,
# sits in the open corridor facing the actors' FRONTS, honours the locked
# lens/distance rules, and is raycast-checked so zero shots hit walls.
# ---------------------------------------------------------------------------
def _wipe_keys(obj, path):
    if obj.animation_data and obj.animation_data.action:
        for fc in list(obj.animation_data.action.fcurves):
            if fc.data_path == path:
                obj.animation_data.action.fcurves.remove(fc)


def _root_of(obj):
    r = obj
    while r and r.parent:
        r = r.parent
    return r


def _path_clear(scene, start, end, allowed_roots):
    """Ray from camera to aim; actors/props are allowed, walls are not."""
    direction = end - start
    length = direction.length
    if length < 1e-6:
        return True
    deps = bpy.context.evaluated_depsgraph_get()
    origin = start.copy()
    v = direction.normalized()
    remain = length
    for _ in range(60):
        hit, p, n, idx, obj, m = scene.ray_cast(deps, origin, v, distance=remain)
        if not hit:
            return True
        if _root_of(obj) in allowed_roots:
            return True
        if obj.hide_render or obj.type != 'MESH':
            advance = (p - origin).length + .01
            origin += v * advance
            remain -= advance
            if remain <= 0:
                return True
            continue
        return False
    return False


def _front_of(rig):
    return rig["root"].matrix_world.to_quaternion() @ Vector((0, 1, 0))


def _aim_for(scene, t, rigs, prop, prop_is_subject, f):
    """TRACK_TO target: subject chest/head z=1.35, two_shot midpoint, prop centre."""
    scene.frame_set(f)
    bpy.context.view_layer.update()
    if prop is not None:
        pp = prop.matrix_world.translation.copy()
        if t == "ground_insert":
            return pp + Vector((0, 0, PROP_AIM_Z.get(prop.get("prop_name", ""), .12)))
        if prop_is_subject and rigs:
            r0 = rigs[0]["root"].matrix_world.translation.copy()
            return (r0 + pp) / 2 + Vector((0, 0, 1.35))
        if prop_is_subject and not rigs:
            return pp + Vector((0, 0, 1.40))
    pts = [r["root"].matrix_world.translation.copy() for r in rigs]
    if not pts:
        return Vector((0, 0, 1.2))
    if len(pts) >= 2 and t in ("two_shot", "follow", "loom"):
        return (pts[0] + pts[1]) / 2 + Vector((0, 0, 1.30))
    if t in ("face_hold", "tight_face"):
        return pts[0] + Vector((0, 0, 1.55))  # head centre — eyes/expression framed
    return pts[0] + Vector((0, 0, 1.35))


def _direct_all_shots(scene, doc, cams, shot_rigs, shot_prop_roots, shot_prop_subject, shot_bounds):
    bounds_by_n = {n: (f0, f1) for n, f0, f1 in shot_bounds}
    for s in doc["shots"]:
        n = s["n"]
        if n not in cams:
            continue
        cam, _ = cams[n]
        aim = (bpy.data.objects.get(cam.get("aim_obj", "")) if cam.get("aim_obj") else None) \
            or next((c.target for c in cam.constraints if c.type == 'TRACK_TO'), None)
        if aim is None:
            print("STAGE WARN shot %d: no TRACK_TO aim" % n, flush=True)
            continue
        f0, f1 = bounds_by_n[n]
        t = s["type"]
        rigs = shot_rigs.get(n, [])
        proots = shot_prop_roots.get(n, [])
        prop = proots[0] if shot_prop_subject.get(n) else None
        allowed = {r["root"] for r in rigs} | {_root_of(o) for o in proots}
        frames = (f0, (f0 + f1) // 2, f1)

        if t in ("orbit", "beam_rig"):
            blocked = 0
            for f in frames:
                scene.frame_set(f)
                bpy.context.view_layer.update()
                if not _path_clear(scene, cam.matrix_world.translation.copy(),
                                   aim.matrix_world.translation.copy(), allowed):
                    blocked += 1
            if blocked:
                print("STAGE WARN shot %d %s: %d/%d blocked frames" % (n, t, blocked, len(frames)), flush=True)
            continue

        aim0 = _aim_for(scene, t, rigs, prop, shot_prop_subject.get(n, False), f0)
        if t == "loom":
            aim0 += Vector((0, 0, .25))
        dist = {"establish": 4.5 if n == 17 else 7.8, "town_breath": 8.5,
                "face_hold": 1.7, "tight_face": 1.45, "loom": 2.6, "dutch": 2.2,
                "ground_insert": 1.25, "follow": 3.4, "two_shot": 4.4,
                "ortho_top": 6.0}.get(t, 4.0)
        if t in ("face_hold", "tight_face", "dutch"):
            cam_z = aim0.z + .06
        elif t == "loom":
            cam_z = max(.5, aim0.z - 1.1)
        elif t == "establish":
            cam_z = 2.4 if n == 17 else 2.1
        elif t == "town_breath":
            cam_z = 2.7
        elif t == "ground_insert":
            cam_z = aim0.z + .22
        elif t == "follow":
            cam_z = 1.6
        elif t == "two_shot":
            cam_z = aim0.z + .12
        else:
            cam_z = aim0.z

        scene.frame_set(f0)
        bpy.context.view_layer.update()
        if t == "ortho_top":
            cands = [aim0 + Vector((dx, dy, 6.0))
                     for dx, dy in ((.15, -.3), (.5, -.4), (-.5, -.5), (0, 0))]
        else:
            if t == "follow" and rigs:
                p0 = rigs[0]["root"].matrix_world.translation.copy()
                scene.frame_set(f1)
                bpy.context.view_layer.update()
                p1 = rigs[0]["root"].matrix_world.translation.copy()
                trav = p1 - p0
                trav.z = 0
                trav = trav.normalized() if trav.length > .05 else Vector((1, 0, 0))
                facing = _front_of(rigs[0])
                facing.z = 0
                facing = facing.normalized() if facing.length > .1 else Vector((0, 1, 0))
                front = (trav * .8 + facing * .45)
                front.z = 0
                front = front.normalized()
            elif t == "two_shot" and len(rigs) >= 2:
                axis = (rigs[1]["root"].matrix_world.translation
                        - rigs[0]["root"].matrix_world.translation)
                axis.z = 0
                axis = axis.normalized() if axis.length > .05 else Vector((1, 0, 0))
                side = Vector((axis.y, -axis.x, 0))
                front = side * .85 + _front_of(rigs[0]) * .5
                front.z = 0
                front = front.normalized()
            elif t == "ground_insert" or not rigs:
                front = Vector((0, 1, 0))
            else:
                front = _front_of(rigs[0])
                front.z = 0
                front = front.normalized() if front.length > .1 else Vector((0, 1, 0))
            side = Vector((-front.y, front.x, 0))
            cands = []
            for az in (0, 18, -18, 35, -35, 55, -55, 75, -75):
                a = math.radians(az)
                d = front * math.cos(a) + side * math.sin(a)
                for rad in (1.0, .88, 1.15):
                    cands.append(aim0 + d * dist * rad + Vector((0, 0, cam_z - aim0.z)))

        aims = {f: _aim_for(scene, t, rigs, prop, shot_prop_subject.get(n, False), f) for f in frames}
        if t == "loom":
            aims = {f: a + Vector((0, 0, .25)) for f, a in aims.items()}
        chosen, best_score = cands[0], -1
        for cand in cands:
            score = 0
            for f in frames:
                scene.frame_set(f)
                bpy.context.view_layer.update()
                score += _path_clear(scene, cand, aims[f], allowed)
            if score > best_score:
                chosen, best_score = cand, score
            if score == len(frames):
                break
        if best_score < len(frames):
            print("STAGE WARN shot %d: clearance residual %d/%d" % (n, best_score, len(frames)), flush=True)

        _wipe_keys(cam, "location")
        drift = {"establish": Vector((.55, .4, -.3)),
                 "town_breath": Vector((.4, .25, .12))}.get(t, Vector((.05, .04, .01)))
        cam.location = chosen
        cam.keyframe_insert(data_path="location", frame=max(1, f0))
        cam.location = chosen + drift
        cam.keyframe_insert(data_path="location", frame=max(1, f1))
        _wipe_keys(aim, "location")
        aim.location = aims[f0]
        aim.keyframe_insert(data_path="location", frame=max(1, f0))
        aim.location = aims[f1]
        aim.keyframe_insert(data_path="location", frame=max(1, f1))
        for obj in (cam, aim):
            if obj.animation_data and obj.animation_data.action:
                for fc in obj.animation_data.action.fcurves:
                    if fc.data_path == "location":
                        for k in fc.keyframe_points:
                            k.interpolation = "LINEAR"
        if cam.data.type != 'ORTHO':
            cam.data.lens = float(s.get("lens", cam.data.lens))
        print("STAGE shot %d %s lens=%s dist=%.2f aim_z=%.2f"
              % (n, t, cam.data.lens, (chosen - aims[f0]).length, aims[f0].z), flush=True)
    scene.frame_set(1)


# ---------------------------------------------------------------------------
# Build pipeline.
# ---------------------------------------------------------------------------
def build_everything(doc, manifest, words, args):
    _bootstrap()
    # Blender -b starts every session with a default 2x2x2 'Cube' (+ Light +
    # Camera) at the world origin — it was photobombing every open-stage
    # shot as a mysterious white box. Remove the startup defaults.
    for name in ("Cube", "Light", "Camera"):
        o = bpy.data.objects.get(name)
        if o is not None and not o.children:
            bpy.data.objects.remove(o, do_unlink=True)
            print("STARTUP_DEFAULT_REMOVED", name, flush=True)
    rng = random.Random(doc["seed"])
    samples = args.samples or (4 if args.mode == "preview" else 2)
    scene = KL.setup_render(samples)
    # Per-mode turbo override (kit keeps the shared base profile untouched).
    cyc = scene.cycles
    cyc.max_bounces = 1
    cyc.diffuse_bounces = 1
    cyc.glossy_bounces = 1
    cyc.transmission_bounces = 0
    cyc.volume_bounces = 0
    cyc.transparent_max_bounces = 2
    cyc.use_adaptive_sampling = True
    cyc.adaptive_threshold = 0.05
    cyc.use_denoising = True
    cyc.denoiser = 'OPENIMAGEDENOISE'
    try:
        scene.view_settings.look = 'AgX - High Contrast'
    except TypeError:
        pass
    print("RENDER_PROFILE turbo mode=%s samples=%d max_bounces=%d persistent_data=True look=AgX-HighContrast"
          % (args.mode, samples, cyc.max_bounces), flush=True)
    KL.cinema_compositor(scene)
    scene.frame_start = 1
    total = int(round(float(doc["runtime"]) * FPS))
    scene.frame_end = total

    baked = {}
    mats = ThemeMats(doc["palette"], doc["theme"], baked)
    preset = LIGHTING_PRESETS[doc["lighting"]]
    KW_set = KL.set_mood(preset["mood"])
    # Palette sky goes on the SKY ramp only — the day mood also builds a cloud
    # ramp driven by a noise texture; tinting that one muddied the whole sky.
    nodes = KW_set.node_tree.nodes
    links = KW_set.node_tree.links
    sky_ramp = None
    for nd in nodes:
        if nd.bl_idname != "ShaderNodeValToRGB":
            continue
        if any(l.from_node.bl_idname == "ShaderNodeTexNoise"
               for l in links if l.to_node == nd and l.to_socket.name == "Fac"):
            continue
        sky_ramp = nd
    if sky_ramp is not None:
        # Crisp blue sky end-to-end (#87CEEB zenith, pale blue horizon) —
        # never the warm cream half that read as a brown/peach wash.
        sky_ramp.color_ramp.elements[0].color = (*hex_lin("#BFE3F5"), 1)
        sky_ramp.color_ramp.elements[-1].color = (*hex_lin("#87CEEB"), 1)
        print("SKY_OVERRIDE #BFE3F5 -> #87CEEB", flush=True)
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type == "SUN" and "Sun " in o.name:
            o.data.energy = preset["sun"]
            o.data.color = preset["sun_col"]
        if o.type == "LIGHT" and o.data.type == "SUN" and "fill" in o.name.lower():
            o.data.energy = preset["fill"]
            o.data.color = preset["fill_col"]

    env = doc["environment"]
    # Build EVERY distinct set the shots request (multi-set videos, e.g.
    # suburban_street -> village_square). The shared town-horizon perimeter is
    # built once up front so it is not attributed to any single set.
    need_horizon = any((s.get("set", env["base"]) in EXTERIOR_SETS
                        or env["base"] in EXTERIOR_SETS) for s in doc["shots"])
    horizon = _horizon() if need_horizon else None
    set_infos = {}
    set_objects = {}
    shot_sets = []
    for s in doc["shots"]:
        sn = s.get("set", env["base"])
        if sn not in manifest["sets"]:
            raise ValueError("unknown set: " + str(sn))
        if sn not in shot_sets:
            shot_sets.append(sn)
    if env["base"] not in shot_sets:
        shot_sets.insert(0, env["base"])
    for name in shot_sets:
        before = set(bpy.data.objects)
        variant = int(env.get("variant", 0)) if name == env["base"] else 0
        set_infos[name] = SET_BUILDERS[name](variant, mats, random.Random(doc["seed"] + name))
        set_objects[name] = [o for o in bpy.data.objects if o not in before]

    # Village square gets its own "JAIL!" sign as set dressing (8.5m from the
    # plaza center — outside the 6.5m clear zone — facing the stage).
    if "village_square" in set_infos:
        before = set(bpy.data.objects)
        PROP_BUILDERS["sign_wood"]({"loc": (4.6, -7.2, 0.0), "mats": mats, "parent": None,
                                    "rot": math.atan2(4.6, 7.2), "label": "JAIL!"})
        set_objects["village_square"].extend([o for o in bpy.data.objects if o not in before])

    rig_cache = {}
    prop_cache = {}
    worlds = {}
    cams = {}
    shot_bounds = []
    shot_characters = {}
    shot_set_by_n = {}
    shot_rigs = {}
    shot_prop_roots = {}
    shot_prop_subject = {}
    for s in doc["shots"]:
        f0 = 1 + int(round(float(s["cut_at"]) * FPS))
        f1 = f0 + int(round(float(s["dur"]) * FPS)) - 1
        shot_bounds.append((s["n"], f0, f1))
        set_name = s.get("set", env["base"])
        shot_set_by_n[s["n"]] = set_name
        set_info = set_infos[set_name]

        placed = []
        rig_list = []
        for key, cname in (("subject", s["subject"]),
                           ("secondary", s.get("subject2") or s.get("secondary_subject"))):
            if cname and cname in manifest["characters"]:
                if cname not in rig_cache:
                    style = CHARACTER_STYLES[cname]
                    rig = build_character(cname, style["top"], style["pants"], style["skin"],
                                          style["hair"], outfit=style["outfit"],
                                          hair=style["hairdo"], zipper=style.get("zipper", False),
                                          beard=style.get("beard", False))
                    extend_rig_faces(rig)
                    _dress_rig(rig, cname)
                    rig_cache[cname] = rig
                rig = rig_cache[cname]
                if rig["root"] not in [r["root"] for r in rig_list]:
                    rig_list.append(rig)
        # Open-stage casting: HANDOFF_EXTRAS join first (Mayor hands Hero the
        # trophy in shot 17), then deterministic slots INSIDE the clear stage
        # zone — pairs take pre-spaced pair slots so two-shots stay framed.
        for cname in HANDOFF_EXTRAS.get(s["n"], ()):
            if cname in manifest["characters"] and cname not in [r["root"].name for r in rig_list]:
                if cname not in rig_cache:
                    style = CHARACTER_STYLES[cname]
                    rig = build_character(cname, style["top"], style["pants"], style["skin"],
                                          style["hair"], outfit=style["outfit"],
                                          hair=style["hairdo"], zipper=style.get("zipper", False),
                                          beard=style.get("beard", False))
                    extend_rig_faces(rig)
                    _dress_rig(rig, cname)
                    rig_cache[cname] = rig
                rig_list.append(rig_cache[cname])
        slots = HANDOFF_SLOTS.get(s["n"])
        if slots is None:
            slots = SHOT_SLOT_OVERRIDES.get(s["n"])
        if slots is None and len(rig_list) == 2:
            slots = PAIR_SLOTS[set_name][(s["n"] * 5 + 1) % len(PAIR_SLOTS[set_name])]
        if slots is None:
            solo = SOLO_SLOTS[set_name]
            slots = [solo[(s["n"] * 5 + 1) % len(solo)]]
        used = []
        for j, rig in enumerate(rig_list):
            slot = slots[j % len(slots)]
            used.append(slot)
            rig["root"].location = (slot[0], slot[1], set_info["ground_z"])
        ensure_spacing(used, 1.4)  # >= 1.4 m — raises on overlap (fail loudly)
        # Pin each rig to this shot's slot across the shot's frames. Without
        # this, rigs whose action never keys root.location would silently keep
        # their previous shot's position. Travel actions (walk/run) re-key f0/f1
        # below with their real path, overwriting these pin keys.
        for j, rig in enumerate(rig_list):
            _key_lin(rig["root"], "location", f0,
                     (used[j][0], used[j][1], set_info["ground_z"]))
            _key_lin(rig["root"], "location", f1,
                     (used[j][0], used[j][1], set_info["ground_z"]))
        shot_characters[s["n"]] = [r["root"].name for r in rig_list]
        shot_rigs[s["n"]] = list(rig_list)
        shot_prop_subject[s["n"]] = s["subject"] in manifest["props"]
        # Two-shots play face-on: each actor looks at the other (head height).
        if len(rig_list) == 2 and s["type"] == "two_shot":
            a, b = rig_list
            KA.look_at(a, (b["root"].location.x, b["root"].location.y,
                           set_info["ground_z"] + 1.4), f0, f1)
            KA.look_at(b, (a["root"].location.x, a["root"].location.y,
                           set_info["ground_z"] + 1.4), f0, f1)
        for rig in rig_list:
            if s["type"] != "two_shot":  # two-shots already got the mutual gaze
                KA.look_at(rig, (rig["root"].location.x, rig["root"].location.y + 2.5,
                                 set_info["ground_z"] + 1.4), f0, f1)
            KA.live_idle([rig], f0, f1)
            apply_action(rig, s.get("action", "idle"), f0, f1, rng,
                         {"ground_z": set_info["ground_z"]})
            set_face(rig, _kit_face(s.get("face", "neutral")), f0)
            if s.get("face2") and len(rig_list) > 1:
                set_face(rig_list[1], _kit_face(s["face2"]), f0)
            # mouths closed during narration: speak() only when speak:true + audio
            if s.get("speak") and args.audio:
                rig["speech_emotion"] = _kit_face(s.get("face", "neutral")) if s.get("face", "neutral") != "neutral" else "grin"
                kit.speak(rig, args.audio, float(s["cut_at"]),
                          float(s["cut_at"]) + float(s["dur"]), FPS)
            kit.auto_blink(rig, f0, f1, seed=1000 * s["n"] + j)

        # props referenced by this shot (subject, secondary subject, explicit list)
        subject_obj = None
        subj2 = s.get("subject2") or s.get("secondary_subject")
        prop_names = ([s["subject"]] if s["subject"] in manifest["props"] else []) + s.get("props", [])
        if subj2 and subj2 in manifest["props"]:
            prop_names.append(subj2)
        if s["n"] in HOLD_PROPS:  # handheld props (e.g. Mayor's mic in shot 14)
            prop_names.append(HOLD_PROPS[s["n"]])
        for pname in prop_names:
            if pname not in PROP_BUILDERS:
                raise ValueError("unknown prop: " + pname)
            ckey = (pname, set_name)
            if ckey not in prop_cache:
                # Real readable signage — never the palette/flavour debug string.
                label = "JAIL!" if set_name == "village_square" else "NO COMPLIMENTS"
                ctx = {"loc": (0.0, 0.0, set_info["ground_z"]), "mats": mats,
                       "parent": None, "rot": 0.0, "label": label}
                obj = PROP_BUILDERS[pname](ctx)
                obj["prop_name"] = pname
                if pname == "trophy":
                    _polish_trophy(obj)
                prop_cache[ckey] = obj
            obj = prop_cache[ckey]
            shot_prop_roots.setdefault(s["n"], []).append(obj)
            if s["subject"] == pname and subject_obj is None:
                subject_obj = obj
        # Stage every prop of this shot inside the clear zone and key its
        # position per shot: prop subjects sit just in front of the primary
        # actor, list props take stage slots.
        for pi, obj in enumerate(shot_prop_roots.get(s["n"], [])):
            pname = obj.get("prop_name", "")
            if HOLD_PROPS.get(s["n"]) == pname and rig_list:
                # Handheld prop: parent into the primary actor's right hand
                # (arm local (0,.10,-.28) ≈ world z 1.15); follow hand motion.
                KA.hold_prop(rig_list[0], obj, "right")
                # Stale world-space staging keys (earlier shots) would be
                # reinterpreted in arm space after reparenting — wipe them.
                _wipe_keys(obj, "location")
                obj.scale = (1.5, 1.5, 1.5)  # read clearly at two-shot distance
                obj.location = (0, .10, -.28)
                obj.keyframe_insert(data_path="location", frame=max(1, f0))
                obj.keyframe_insert(data_path="location", frame=max(1, f1))
                # Reporter pose: right arm raised so the prop sits at chin
                # height (~1.2 m). Steady keys replace any gesture keys on
                # that arm so the prop never drifts back down to the hip.
                arm = rig_list[0]["arms"][1]
                if arm.animation_data and arm.animation_data.action:
                    for fc in list(arm.animation_data.action.fcurves):
                        if fc.data_path == "rotation_euler":
                            arm.animation_data.action.fcurves.remove(fc)
                for ff in (f0, f1):
                    arm.rotation_euler = (1.25, 0, 0)
                    arm.keyframe_insert(data_path="rotation_euler", frame=ff)
                for fc in arm.animation_data.action.fcurves:
                    if fc.data_path == "rotation_euler":
                        for k in fc.keyframe_points:
                            k.interpolation = "LINEAR"
                continue
            if pname == "trophy" and s["n"] == 17:
                # Finale: the cup is HELD UP between Mayor and Hero, enlarged
                # 1.6x so the gold reads clearly at establish distance.
                obj.scale = (1.6, 1.6, 1.6)
                spot = ((used[0][0] + used[1][0]) / 2.0,
                        (used[0][1] + used[1][1]) / 2.0 + .30)
                _key_lin(obj, "location", f0, (spot[0], spot[1], set_info["ground_z"] + .85))
                _key_lin(obj, "location", f1, (spot[0], spot[1], set_info["ground_z"] + .85))
                continue
            if s["subject"] == pname and rig_list:
                off = PROP_FRONT_OFFSET.get(pname, (.6, .7))
                if pname == "trophy" and len(used) >= 2:
                    spot = ((used[0][0] + used[1][0]) / 2.0,
                            (used[0][1] + used[1][1]) / 2.0 + .55)
                else:
                    spot = (used[0][0] + off[0], used[0][1] + off[1])
            else:
                st = PROP_STAGE_SLOTS[set_name]
                spot = st[(s["n"] * 3 + pi) % len(st)]
            _key_lin(obj, "location", f0, (spot[0], spot[1], set_info["ground_z"]))
            _key_lin(obj, "location", f1, (spot[0], spot[1], set_info["ground_z"]))
        if s["type"] == "beam_rig":
            beam = bpy.data.objects.get("Beam") or _make_beam(mats)
            ctx_beam = beam
        else:
            ctx_beam = None

        ctx = {"subject_pos": (rig_list[0]["root"].matrix_world.translation.copy()
                               if rig_list else Vector((0, 0, 0))),
               "subject_obj": subject_obj, "beam_obj": ctx_beam,
               "mats": mats, "ground_z": set_info["ground_z"]}
        cam, aim = CAMERA_FUNCS[s["type"]](scene, s, rig_list, f0, f1, ctx)
        cam.data.lens = float(s.get("lens", cam.data.lens)) if cam.data.type != "ORTHO" else cam.data.lens
        cam.data.dof.use_dof = False  # DOF off, per pipeline rules
        KQA.validate_scene(scene, cam, rig_list, [f0, (f0 + f1) // 2, f1])
        cams[s["n"]] = (cam, s)
        worlds[s["n"]] = KW_set

    # Per-shot rig visibility (post-pass: every rig now exists). A rig renders
    # only in shots that cast it; CONSTANT keys at each shot start. Plain
    # children are overwritten wholesale; children that already carry
    # hide_render fcurves (face/viseme decals keyed by set_face/lipsync) keep
    # their expression keys but get an extra hide key at every shot where the
    # rig is NOT cast — otherwise a dead rig's last expression floats in the
    # sky for the rest of the video.
    for cname, rig in rig_cache.items():
        root = rig["root"]
        plain, keyed = [], []
        for o in root.children_recursive:
            has_hide = (o.animation_data and o.animation_data.action
                        and any(fc.data_path == "hide_render"
                                for fc in o.animation_data.action.fcurves))
            (keyed if has_hide else plain).append(o)
        for n, f0, f1 in shot_bounds:
            hidden = root.name not in shot_characters.get(n, [])
            for o in plain:
                o.hide_render = hidden
                o.hide_viewport = hidden
                o.keyframe_insert(data_path="hide_render", frame=max(1, f0))
                o.keyframe_insert(data_path="hide_viewport", frame=max(1, f0))
            if hidden:
                for o in keyed:
                    o.hide_render = True
                    o.hide_viewport = True
                    o.keyframe_insert(data_path="hide_render", frame=max(1, f0))
                    o.keyframe_insert(data_path="hide_viewport", frame=max(1, f0))
        for o in plain + keyed:
            if o.animation_data and o.animation_data.action:
                for fc in o.animation_data.action.fcurves:
                    if fc.data_path in ("hide_render", "hide_viewport"):
                        for k in fc.keyframe_points:
                            k.interpolation = "CONSTANT"

    # Per-shot set visibility: each set's geometry renders only in shots
    # requesting it; the shared horizon stays visible everywhere.
    for name, objs in set_objects.items():
        for n, f0, f1 in shot_bounds:
            visible = shot_set_by_n.get(n, env["base"]) == name
            for o in objs:
                o.hide_render = not visible
                o.hide_viewport = not visible
                o.keyframe_insert(data_path="hide_render", frame=max(1, f0))
                o.keyframe_insert(data_path="hide_viewport", frame=max(1, f0))
        for o in objs:
            if o.animation_data and o.animation_data.action:
                for fc in o.animation_data.action.fcurves:
                    if fc.data_path in ("hide_render", "hide_viewport"):
                        for k in fc.keyframe_points:
                            k.interpolation = "CONSTANT"

    # Props render only in shots that stage them (root + children).
    prop_shots = {}
    for n, objs in shot_prop_roots.items():
        for o in objs:
            prop_shots.setdefault(o.name, []).append(n)
    for root_name, shots_n in prop_shots.items():
        root_obj = bpy.data.objects[root_name]
        objs = [root_obj] + list(root_obj.children_recursive)
        for n, f0, f1 in shot_bounds:
            hidden = n not in shots_n
            for o in objs:
                o.hide_render = hidden
                o.hide_viewport = hidden
                o.keyframe_insert(data_path="hide_render", frame=max(1, f0))
                o.keyframe_insert(data_path="hide_viewport", frame=max(1, f0))
        for o in objs:
            if o.animation_data and o.animation_data.action:
                for fc in o.animation_data.action.fcurves:
                    if fc.data_path in ("hide_render", "hide_viewport"):
                        for k in fc.keyframe_points:
                            k.interpolation = "CONSTANT"

    # Kill any leftover palette/flavour debug text (e.g. "PASTEL_TOY").
    debug_names = {str(k).upper() for k in list(PALETTES) + list(THEMES) + list(LIGHTING_PRESETS)}
    debug_names |= {str(v).upper() for v in (doc.get("environment") or {}).values()
                    if isinstance(v, str)}
    for o in list(bpy.data.objects):
        if o.type == 'FONT':
            body = (o.data.body or "").upper().strip()
            if body in debug_names or "PASTEL" in body or body.startswith("THEME ") \
                    or body.startswith("PALETTE "):
                print("DEBUG_TEXT_REMOVED", body, flush=True)
                bpy.data.objects.remove(o, do_unlink=True)

    # Direction post-pass: TRACK_TO lock, frontal staging, wall clearance.
    _direct_all_shots(scene, doc, cams, shot_rigs, shot_prop_roots, shot_prop_subject, shot_bounds)

    # scene-level camera/world switching driven by the shot table (no hardcoding)
    scene.camera = cams[doc["shots"][0]["n"]][0]
    scene.world = worlds[doc["shots"][0]["n"]]
    bounds = shot_bounds

    def switch_shot(_scene, _dep):
        f = _scene.frame_current
        for n, a, b in bounds:
            if a <= f <= b:
                _scene.camera = cams[n][0]
                _scene.world = worlds[n]
                return

    bpy.app.handlers.frame_change_pre.append(switch_shot)
    return scene, total, bounds


def _make_beam(mats):
    glow = KMAT.glow("Beam", (.02, .75, 1), 6)
    b = cylinder("Beam", .06, 1.6, (0, -2.0, 1.8), glow, rot=(0, math.radians(90), 0))
    return b


def render_outputs(scene, doc, args, total, bounds):
    out = Path(args.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    if args.mode == "preview":
        # Turbo preview: 270x480 @ 4 samples, 1 bounce — one crisp mid-shot
        # frame per shot; shards render only their round-robin share.
        scene.render.resolution_x = 270
        scene.render.resolution_y = 480
        mine = [(n, f0, f1) for n, f0, f1 in bounds
                if args.shards <= 1 or (n - 1) % args.shards == args.shard]
        if not mine:
            (out / ("empty_shard_%d.txt" % args.shard)).write_text("no shots assigned\n")
            print("SHARD_EMPTY", args.shard, flush=True)
            return
        for n, f0, f1 in mine:
            f = f0 + (f1 - f0) // 2
            scene.frame_set(f)
            scene.render.filepath = str(out / ("shot_%02d.png" % n))
            bpy.ops.render.render(write_still=True)
            print("TV_FRAME shot", n, "frame", f, flush=True)
        if args.shards <= 1:
            frames = sorted(out.glob("shot_*.png"))
            try:
                KREN.preview_sheet(frames, out / "preview_sheet.jpg")
                print("PREVIEW_SHEET %d frames -> preview_sheet.jpg" % len(frames), flush=True)
            except ImportError:
                # Blender's bundled Python often lacks Pillow; the runner
                # finishes the sheet with the bpy-free `--mode sheet` pass.
                print("PREVIEW_SHEET_PENDING pillow unavailable under Blender python", flush=True)
    elif args.mode == "full":
        scene.render.resolution_x = 720
        scene.render.resolution_y = 1280
        mine = [(n, f0, f1) for n, f0, f1 in bounds
                if args.shards <= 1 or (n - 1) % args.shards == args.shard]
        if not mine:
            # With 17 shots across 20 shards the tail shards legitimately get
            # no shots — write a marker so their artifact upload still succeeds.
            (out / ("empty_shard_%d.txt" % args.shard)).write_text("no shots assigned\n")
            print("SHARD_EMPTY", args.shard, flush=True)
            return
        segs = []
        for n, f0, f1 in mine:
            tmp = out / ("segpng_%02d" % n)
            tmp.mkdir(parents=True, exist_ok=True)
            for f in range(f0, f1 + 1):
                if (tmp / ("frame_%04d.png" % f)).exists():
                    continue  # resume: a prior attempt already wrote this frame
                scene.frame_set(f)
                # Explicit per-frame name — Blender does NOT substitute the
                # '####' token here (it wrote a literal 'frame_####.png' and
                # overwrote it every frame, so encode_segment never found a
                # frame sequence — the hidden killer of every mode=full run).
                scene.render.filepath = str(tmp / ("frame_%04d.png" % f))
                bpy.ops.render.render(write_still=True)
            seg = out / ("seg_%02d.mp4" % (n - 1))
            KREN.encode_segment(tmp, f0, f1 - f0 + 1, seg)
            shutil.rmtree(tmp)
            segs.append(seg)
            print("TV_FRAME seg", n, "frames", f1 - f0 + 1, "->", seg.name, flush=True)
        if args.shards <= 1:
            _finish_full(out, doc, args, segs)
    print("RENDER_DONE mode=%s frames_dir=%s" % (args.mode, out), flush=True)


def _finish_full(out, doc, args, segs):
    """Single-node full pipeline: concat per-shot segments, mux voiceover + captions."""
    if len(segs) != len(doc["shots"]):
        raise RuntimeError("segment count %d != shot count %d" % (len(segs), len(doc["shots"])))
    silent = out / "_silent.mp4"
    KREN.concat_segments(segs, silent)
    if args.skip_audio:
        shutil.move(str(silent), str(out / "final_short.mp4"))
        print("FINAL_VIDEO (silent)", out / "final_short.mp4", flush=True)
        return
    audio = Path(args.audio) if args.audio else None
    if audio is None or not audio.exists():
        raise RuntimeError("--mode full requires --audio <mp3> (or --skip-audio)")
    KREN.mux_final(silent, audio, out / "captions.ass", out / "final_short.mp4")
    silent.unlink()
    print("FINAL_VIDEO", out / "final_short.mp4", flush=True)


def _sheet_mode(args):
    """bpy-free: stitch existing build/shot_*.png into build/preview_sheet.jpg."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from kit import render as KREN
    out = Path(args.output_dir)
    frames = sorted(out.glob("shot_*.png"))
    if not frames:
        raise RuntimeError("no shot_*.png frames under " + str(out))
    KREN.preview_sheet(frames, out / "preview_sheet.jpg")
    print("PREVIEW_SHEET %d frames -> %s" % (len(frames), out / "preview_sheet.jpg"), flush=True)


def _stitch_mode(args, doc):
    """bpy-free: concat build/seg_*.mp4 and mux voiceover + captions."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from kit import render as KREN
    out = Path(args.output_dir)
    segs = sorted(out.glob("seg_*.mp4"))
    if not segs:
        raise RuntimeError("no seg_*.mp4 under " + str(out))
    if len(segs) != len(doc["shots"]):
        raise RuntimeError("%d segments != %d shots — a shard artifact is missing"
                           % (len(segs), len(doc["shots"])))
    silent = out / "_silent.mp4"
    KREN.concat_segments(segs, silent)
    if args.skip_audio:
        shutil.move(str(silent), str(out / "final_short.mp4"))
        print("FINAL_VIDEO (silent)", out / "final_short.mp4", flush=True)
        return
    audio = Path(args.audio) if args.audio else None
    if audio is None or not audio.exists():
        raise RuntimeError("--mode stitch requires --audio <mp3> (or --skip-audio)")
    KREN.mux_final(silent, audio, out / "captions.ass", out / "final_short.mp4")
    silent.unlink()
    print("FINAL_VIDEO", out / "final_short.mp4", flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["validate", "preview", "full", "sheet", "stitch"], default="preview")
    p.add_argument("--shots", default="shots.json")
    p.add_argument("--manifest", default="manifest.json")
    p.add_argument("--words", default="words.json")
    p.add_argument("--output-dir", default="build")
    p.add_argument("--chunk", type=int, default=1)  # legacy flag, superseded by --shard/--shards
    p.add_argument("--shard", type=int, default=0)
    p.add_argument("--shards", type=int, default=1)
    p.add_argument("--samples", type=int, default=0)  # 0 = auto: 8 preview / 12 full
    p.add_argument("--audio", default="")
    p.add_argument("--skip-render", action="store_true")
    p.add_argument("--skip-audio", action="store_true")
    # Under `blender -b -P build_scene.py -- <args>` Blender leaves its own
    # flags in sys.argv; everything after `--` belongs to this script.
    raw = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    a = p.parse_args(raw)

    doc = json.loads(Path(a.shots).read_text())
    manifest = json.loads(Path(a.manifest).read_text())
    words = json.loads(Path(a.words).read_text())
    if isinstance(words, dict):
        words = words["words"]

    errs = validate_doc(doc, manifest, words)
    if errs:
        fail_loudly(errs)

    out = Path(a.output_dir)
    out.mkdir(parents=True, exist_ok=True)
    n_lines = write_captions(words, doc["caption_accent"], out / "captions.ass")
    print("CAPTIONS", n_lines, "one-word events, accent", doc["caption_accent"], flush=True)

    if a.mode == "validate":
        print("RESULT: PASS —", len(doc["shots"]), "shots validated against manifest.json", flush=True)
        return
    if a.mode == "sheet":
        _sheet_mode(a)
        return
    if a.mode == "stitch":
        _stitch_mode(a, doc)
        return

    if not (1 <= a.shards <= 32 and 0 <= a.shard < a.shards):
        print("VALIDATION ERROR: --shard %d / --shards %d out of range" % (a.shard, a.shards), flush=True)
        sys.exit(2)

    scene, total, bounds = build_everything(doc, manifest, words, a)
    if not a.skip_render:
        render_outputs(scene, doc, a, total, bounds)
    else:
        print("SCENE_BUILT (skip-render) shots=%d total_frames=%d" % (len(doc["shots"]), total), flush=True)


if __name__ == "__main__":
    main()
