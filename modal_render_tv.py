"""Render TV — live-streaming Blender render monitor on Modal.

App: blender-shorts-tv
- modal.Dict "render-tv-state": live render state (status, scene, mode,
  current_frame, total_frames, latest_jpg 360x640 JPEG bytes, updated_at, error)
- modal.Volume "render-tv-vol" mounted at /outputs: preview_sheet.jpg, final.mp4
- L4 GPU worker renders the repo's scene scripts (Cycles on CUDA, denoised)
- ASGI web app: mobile-first dark "Render TV" page with 2s auto-refresh

Blender version matches .github/workflows/blender.yml (4.2.3).
"""
import modal

app = modal.App("blender-shorts-tv")

tv_state = modal.Dict.from_name("render-tv-state", create_if_missing=True)
tv_vol = modal.Volume.from_name("render-tv-vol", create_if_missing=True)

REPO_URL = "https://github.com/jameskhan204-del/blender-shorts.git"
BLENDER_VERSION = "4.2.3"  # same as .github/workflows/blender.yml fallback install
# GPU selection: "T4" is the GPU the repo's own modal_render.py uses. NOTE: this
# Modal account currently has no payment method on file and Modal rejects every
# GPU type without one ("Please add a payment method to use L4/T4 GPU
# functions."). Once a payment method is added at modal.com/settings/billing,
# leave RENDER_GPU="T4". For CPU-only workspaces set RENDER_GPU=None — the
# driver auto-detects CUDA and adapts samples/bounces either way.
RENDER_GPU = "T4"

render_image = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install(
        "ffmpeg", "git", "curl", "ca-certificates",
        "libegl1", "libgl1", "libglx-mesa0", "libgles2",
        "libx11-xcb1", "libxfixes3", "libxi6", "libxrender1",
        "libxxf86vm1", "libxkbcommon0", "libsm6", "libice6",
        "fonts-dejavu-core",
    )
    .pip_install("pillow", "numpy")
    .run_commands(
        "curl -fsSL --retry 3 "
        "https://download.blender.org/release/Blender4.2/"
        f"blender-{BLENDER_VERSION}-linux-x64.tar.xz -o /tmp/bl.tar.xz",
        "tar -xf /tmp/bl.tar.xz -C /opt && rm /tmp/bl.tar.xz",
    )
    .env({"BLENDER_BIN": f"/opt/blender-{BLENDER_VERSION}-linux-x64/blender"})
)

web_image = modal.Image.debian_slim(python_version="3.11").pip_install("fastapi", "pillow")

# ---------------------------------------------------------------------------
# Driver that runs INSIDE Blender: imports the scene module from the cloned
# repo and renders either the 16 key preview frames or the full frame range.
# ---------------------------------------------------------------------------
DRIVER = r'''
import argparse, importlib, sys
from pathlib import Path
import bpy

p = argparse.ArgumentParser()
p.add_argument("--mode", choices=["preview", "full"], required=True)
p.add_argument("--scene", required=True)
p.add_argument("--frames-dir", required=True)
a = p.parse_args(sys.argv[sys.argv.index("--") + 1:])

frames_dir = Path(a.frames_dir)
frames_dir.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(Path(__file__).resolve().parent))
mod = importlib.import_module(a.scene + "_scene")

def enable_gpu(sc):
    global TV_GPU
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "CUDA"
        prefs.get_devices()
        usable = [d for d in prefs.devices if d.type in ("CUDA", "OPTIX")]
        if usable:
            for d in usable:
                d.use = True
            sc.render.engine = "CYCLES"
            sc.cycles.device = "GPU"
            sc.cycles.use_denoising = True
            TV_GPU = True
            print("TV_DEVICES", [(d.name, d.type, d.use) for d in usable], flush=True)
            return
    except Exception as e:
        print("TV_GPU_WARN", e, flush=True)
    TV_GPU = False
    print("TV_CPU_FALLBACK", flush=True)

TV_GPU = False

if a.mode == "preview":
    keys = getattr(mod, "PREVIEW_FRAMES_16", None)
    assert keys, "scene module lacks PREVIEW_FRAMES_16"
    cache = {}
    for i, f in enumerate(keys):
        shot = mod.shot_at(f)
        if shot not in cache:
            cache[shot] = mod.build_scene(shot)
            print("TV_BUILT_SHOT", shot, flush=True)
        sc = cache[shot]
        enable_gpu(sc)
        if TV_GPU:
            sc.cycles.samples = 8
        else:
            sc.cycles.samples = 6
            sc.cycles.max_bounces = 2
        sc.render.resolution_x = 480
        sc.render.resolution_y = 854
        sc.render.resolution_percentage = 100
        sc.render.image_settings.file_format = "PNG"
        sc.frame_set(f)
        sc.render.filepath = str(frames_dir / ("shot_%02d.png" % i))
        bpy.ops.render.render(write_still=True)
        print("TV_FRAME_DONE", i + 1, "of", len(keys), flush=True)
else:
    total = int(getattr(mod, "TOTAL_FRAMES", 0))
    print("TV_TOTAL", total, flush=True)
    sc = mod.build_scene()
    enable_gpu(sc)
    if TV_GPU:
        sc.cycles.samples = 16
    else:
        sc.cycles.samples = 4
        sc.cycles.max_bounces = 1
    sc.render.resolution_x = 720
    sc.render.resolution_y = 1280
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    build_dir = Path.cwd() / "build"
    build_dir.mkdir(exist_ok=True)
    for f in range(1, total + 1):
        sc.frame_set(f)
        sc.render.filepath = str(build_dir / ("frame_%04d.png" % f))
        bpy.ops.render.render(write_still=True)
        if f % 10 == 0 or f == total:
            print("TV_FRAME_DONE", f, "of", total, flush=True)
print("TV_DRIVER_OK", flush=True)
'''


def _san(text: str, secret: str) -> str:
    return text.replace(secret, "***") if secret else text


V23_FULL_DRIVER = r'''
import argparse, json, os, sys
from pathlib import Path
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_scene as bs

ns = argparse.Namespace(mode="full", chunk=1,
                        samples=int(os.environ.get("TV_SAMPLES", "6")),
                        audio="audio/compliments_illegal.mp3", skip_render=True,
                        output_dir="build", shots="shots.json",
                        manifest="manifest.json", words="words.json")
doc = json.loads(Path(ns.shots).read_text())
manifest = json.loads(Path(ns.manifest).read_text())
words = json.loads(Path(ns.words).read_text())
if isinstance(words, dict):
    words = words["words"]
errs = bs.validate_doc(doc, manifest)
assert not errs, "shots.json failed validation: %s" % errs
build_dir = Path("build"); build_dir.mkdir(exist_ok=True)
bs.write_captions(words, doc["caption_accent"], build_dir / "captions.ass")
print("TV_CAPTIONS_OK", flush=True)
scene, total, bounds = bs.build_everything(doc, manifest, words, ns)
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGB"
scene.render.resolution_x = 720
scene.render.resolution_y = 1280
print("TV_TOTAL", total, flush=True)
for f in range(1, total + 1):
    scene.frame_set(f)
    scene.render.filepath = str(build_dir / ("frame_%04d.png" % f))
    bpy.ops.render.render(write_still=True)
    if f % 10 == 0 or f == total:
        print("TV_FRAME_DONE", f, "of", total, flush=True)
print("TV_DRIVER_OK", flush=True)
'''


@app.function(
    image=render_image,
    gpu=RENDER_GPU,
    timeout=1800,
    volumes={"/outputs": tv_vol},
    secrets=[modal.Secret.from_name("gh-token")],
)
def render(scene: str = "liars_hiccups", mode: str = "preview") -> dict:
    import io
    import json as _json
    import os
    import shutil
    import subprocess
    import threading
    import time
    from pathlib import Path

    from PIL import Image

    t0 = time.time()

    def now() -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())

    def set_state(**kw) -> None:
        for k, v in kw.items():
            tv_state[k] = v
        tv_state["updated_at"] = now()

    secret = os.environ.get("GH_TOKEN", "")
    set_state(status="cloning", scene=scene, mode=mode, current_frame=0,
              total_frames=0, latest_jpg=b"", error="")
    print(f"RENDER-TV start scene={scene} mode={mode}", flush=True)

    work = Path("/tmp/work")
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    repo = work / "repo"
    clone = subprocess.run(
        ["git", "clone", "--depth", "1", REPO_URL, str(repo)],
        capture_output=True, text=True,
    )
    if clone.returncode != 0:
        set_state(status="error", error=_san(clone.stderr[-800:], secret))
        return {"ok": False, "stage": "clone"}
    print("RENDER-TV cloned main @", subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "--short", "HEAD"],
        capture_output=True, text=True).stdout.strip(), flush=True)

    bl = os.environ["BLENDER_BIN"]
    # v2.3 data-driven pipeline when the director has landed shots.json;
    # otherwise fall back to the legacy per-scene module driver.
    v23 = (repo / "build_scene.py").exists() and (repo / "shots.json").exists()

    if v23:
        doc = _json.loads((repo / "shots.json").read_text())
        n_shots = len(doc.get("shots", []))
        total = n_shots if mode == "preview" else int(round(float(doc.get("runtime", 0)) * 24))
        watch_dir = repo / "build"
        watch_dir.mkdir(exist_ok=True)
        set_state(status="rendering", scene="v2.3:" + str(doc.get("seed", "shots")),
                  mode=mode, current_frame=0, total_frames=total)
    else:
        total = 16 if mode == "preview" else 962
        watch_dir = work / "tvframes"
        watch_dir.mkdir(exist_ok=True)
        (repo / "tv_driver.py").write_text(DRIVER)
        set_state(status="rendering", current_frame=0, total_frames=total)

    pushed = {"n": 0, "files": set()}

    def push_new() -> None:
        for f in sorted(watch_dir.glob("*.png")):
            if f.name in pushed["files"] or f.stat().st_size == 0:
                continue
            pushed["files"].add(f.name)
            pushed["n"] += 1
            try:
                img = Image.open(f).convert("RGB")
                img = img.resize((360, 640), Image.LANCZOS)
                buf = io.BytesIO()
                img.save(buf, "JPEG", quality=88)
                tv_state["latest_jpg"] = buf.getvalue()
            except Exception as e:  # noqa: BLE001
                print("WATCHER_JPEG_WARN", e, flush=True)
            tv_state["current_frame"] = pushed["n"]
            tv_state["updated_at"] = now()
            print("RENDER-TV pushed frame", pushed["n"], f.name, flush=True)

    stop = threading.Event()

    def watch() -> None:
        while not stop.is_set():
            push_new()
            time.sleep(0.7)
        push_new()

    th = threading.Thread(target=watch, daemon=True)
    th.start()

    def run_cmd(cmd) -> tuple:
        proc = subprocess.run(cmd, cwd=str(repo), capture_output=True, text=True)
        tail = _san((proc.stdout[-1500:] + proc.stderr[-1500:]), secret)
        print(tail, flush=True)
        return proc.returncode, tail

    try:
        if v23 and mode == "preview":
            audio_arg = (["--audio", "audio/compliments_illegal.mp3"]
                         if (repo / "audio" / "compliments_illegal.mp3").exists() else [])
            rc, tail = run_cmd(
                [bl, "-b", "-noaudio", "--python-exit-code", "1", "-t", "4", "-P", str(repo / "build_scene.py"),
                 "--", "--mode", "preview", "--chunk", "1", "--output-dir", "build",
                 "--samples", os.environ.get("TV_SAMPLES", "6")] + audio_arg)
            if rc != 0:
                set_state(status="error", error=tail[-1200:])
                return {"ok": False, "stage": "build_scene preview", "rc": rc}
        elif v23 and mode == "full":
            (repo / "tv_full_driver.py").write_text(V23_FULL_DRIVER)
            rc, tail = run_cmd(
                [bl, "-b", "-noaudio", "--python-exit-code", "1", "-t", "4", "-P", str(repo / "tv_full_driver.py")])
            if rc != 0:
                set_state(status="error", error=tail[-1200:])
                return {"ok": False, "stage": "build_scene full render", "rc": rc}
        else:
            rc, tail = run_cmd(
                [bl, "-b", "-noaudio", "--python-exit-code", "1", "-t", "4", "-P", str(repo / "tv_driver.py"),
                 "--", "--mode", mode, "--scene", scene, "--frames-dir", str(watch_dir)])
            if rc != 0:
                set_state(status="error", error=tail[-1200:])
                return {"ok": False, "stage": "blender", "rc": rc}
            for line in tail.splitlines():
                if line.startswith("TV_TOTAL"):
                    try:
                        tv_state["total_frames"] = int(line.split()[1])
                    except (IndexError, ValueError):
                        pass
    finally:
        stop.set()
        th.join(timeout=10)

    if v23 and mode == "preview":
        shots = sorted(watch_dir.glob("shot_*.png"))
        if not shots:
            set_state(status="error", error="no preview frames rendered")
            return {"ok": False, "stage": "sheet"}
        first = Image.open(shots[0]).convert("RGB")
        cell_w, cell_h = first.size
        cols = 4
        rows = (len(shots) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (8, 10, 14))
        for i, f in enumerate(shots):
            img = Image.open(f).convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
            sheet.paste(img, ((i % cols) * cell_w, (i // cols) * cell_h))
        sheet.save("/outputs/preview_sheet.jpg", "JPEG", quality=88)
        tv_vol.commit()
        set_state(status="done")
        return {"ok": True, "mode": mode, "pipeline": "v2.3 build_scene",
                "frames": pushed["n"], "sheet": "/outputs/preview_sheet.jpg",
                "seconds": round(time.time() - t0)}

    if v23 and mode == "full":
        audio = repo / "audio" / "compliments_illegal.mp3"
        enc = ["ffmpeg", "-y", "-framerate", "24", "-start_number", "1",
               "-i", "build/frame_%04d.png"]
        if audio.exists():
            enc += ["-i", "audio/compliments_illegal.mp3", "-vf", "ass=build/captions.ass",
                    "-map", "0:v:0", "-map", "1:a:0", "-af", "apad", "-shortest",
                    "-c:a", "aac", "-b:a", "192k"]
        enc += ["-c:v", "libx264", "-preset", "medium", "-crf", "18",
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", "/outputs/final.mp4"]
        proc = subprocess.run(enc, cwd=str(repo), capture_output=True, text=True)
        tail = _san((proc.stdout[-800:] + proc.stderr[-800:]), secret)
        print(tail, flush=True)
        if proc.returncode != 0:
            set_state(status="error", error=tail)
            return {"ok": False, "stage": "encode", "rc": proc.returncode}
        tv_vol.commit()
        set_state(status="done")
        return {"ok": True, "mode": mode, "pipeline": "v2.3 build_scene",
                "frames": pushed["n"], "video": "/outputs/final.mp4",
                "seconds": round(time.time() - t0)}

    # legacy finalize: 16-frame contact sheet or the Liars Hiccups encoder
    if mode == "preview":
        shots = sorted(watch_dir.glob("shot_*.png"))
        if not shots:
            set_state(status="error", error="no preview frames rendered")
            return {"ok": False, "stage": "sheet"}
        cell_w, cell_h = 480, 854
        cols = 4
        rows = (len(shots) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (8, 10, 14))
        for i, f in enumerate(shots):
            img = Image.open(f).convert("RGB").resize((cell_w, cell_h), Image.LANCZOS)
            sheet.paste(img, ((i % cols) * cell_w, (i // cols) * cell_h))
        sheet.save("/outputs/preview_sheet.jpg", "JPEG", quality=88)
        tv_vol.commit()
        set_state(status="done")
        return {"ok": True, "mode": mode, "pipeline": "legacy scene module",
                "frames": pushed["n"], "sheet": "/outputs/preview_sheet.jpg",
                "seconds": round(time.time() - t0)}

    enc = subprocess.run(["python3", "encode_liars_hiccups_full.py"],
                         cwd=str(repo), capture_output=True, text=True)
    if enc.returncode != 0:
        set_state(status="error", error=_san((enc.stdout[-600:] + enc.stderr[-600:]), secret))
        return {"ok": False, "stage": "encode"}
    shutil.copyfile(repo / "build" / "final_short.mp4", "/outputs/final.mp4")
    tv_vol.commit()
    set_state(status="done")
    return {"ok": True, "mode": mode, "pipeline": "legacy scene module",
            "frames": pushed["n"], "video": "/outputs/final.mp4",
            "seconds": round(time.time() - t0)}


HTML = """<!doctype html><html><head><meta name=viewport content="width=device-width,initial-scale=1">
<title>Render TV — blender-shorts</title><style>
:root{color-scheme:dark}
body{margin:0;background:#0b0e14;color:#e8ecf4;font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif;display:flex;justify-content:center;padding:16px}
main{width:100%;max-width:430px}
h1{font-size:18px;margin:0 0 4px}
.sub{color:#8b94a7;font-size:12px;margin-bottom:14px}
.card{background:#12161f;border:1px solid #1f2633;border-radius:14px;padding:14px;margin-bottom:14px}
.frame{position:relative;border-radius:10px;overflow:hidden;background:#000;aspect-ratio:9/16}
.frame img{width:100%;height:100%;object-fit:contain;display:block}
.badge{position:absolute;top:8px;left:8px;padding:3px 10px;border-radius:999px;font-size:11px;font-weight:700;letter-spacing:.4px}
.row{display:flex;justify-content:space-between;font-size:13px;margin:6px 0;color:#aab3c5}
.bar{height:10px;background:#1c2330;border-radius:999px;overflow:hidden;margin:8px 0 2px}
.bar>div{height:100%;width:0%;background:linear-gradient(90deg,#22d3ee,#34d399);transition:width .6s}
a.btn,button{display:block;width:100%;text-align:center;padding:10px;border-radius:10px;border:1px solid #2a3446;background:#182135;color:#e8ecf4;text-decoration:none;font-size:14px;margin-top:8px}
a.btn.ready{background:#123b2f;border-color:#1d6f52;font-weight:700}
button{background:#132a44;border-color:#24518a;font-weight:700}
.err{color:#f87171;font-size:12px;white-space:pre-wrap;margin-top:8px}
</style></head><body><main>
<h1>&#128250; Render TV</h1><div class=sub>blender-shorts-tv &middot; live Blender renders on Modal GPU</div>
<div class=card>
 <div class=frame><img id=live src="/frame.jpg"><div id=badge class=badge>LOADING</div></div>
 <div class=row><span id=scene>&mdash;</span><span id=clock></span></div>
 <div class=bar><div id=fill></div></div>
 <div class=row><span id=count>0 / 0 frames</span><span id=pct>0%</span></div>
</div>
<div class=card>
 <button onclick=start()>&#9654; Start preview render</button>
 <a id=dlprev class=btn href="/preview.jpg" download>&#128444; preview_sheet.jpg</a>
 <a id=dlvid class=btn href="/video.mp4" download>&#11015; final.mp4</a>
 <div id=err class=err></div>
</div>
<script>
const B=id=>document.getElementById(id);
const STATES={idle:["IDLE","#2a3446"],cloning:["CLONING","#8a6d1d"],rendering:["RENDERING","#155e75"],done:["DONE","#14532d"],error:["ERROR","#7f1d1d"]};
let last=null;
async function tick(){
 try{
  const s=await (await fetch("/status",{cache:"no-store"})).json();
  const pair=STATES[s.status]||[s.status,"#333"];
  const b=B("badge");b.textContent=pair[0];b.style.background=pair[1];
  B("scene").textContent=(s.scene||"-")+" - "+(s.mode||"-");
  B("count").textContent=(s.current_frame||0)+" / "+(s.total_frames||0)+" frames";
  const t=s.total_frames||0,c=s.current_frame||0,p=t?Math.round(c/t*100):0;
  B("fill").style.width=p+"%";B("pct").textContent=p+"%";
  B("clock").textContent=s.updated_at?s.updated_at.slice(11,19):"";
  B("err").textContent=s.error||"";
  B("dlprev").className="btn"+(s.has_preview?" ready":"");
  B("dlvid").className="btn"+(s.has_video?" ready":"");
  if(s.status==="rendering"||s.status==="cloning"||last!==s.status){
    B("live").src="/frame.jpg?t="+Date.now();
  }
  last=s.status;
 }catch(e){}
}
async function start(){
 try{
  const r=await fetch("/render?scene=liars_hiccups&mode=preview",{method:"POST"});
  if(!r.ok)B("err").textContent="start failed: "+r.status;
 }catch(e){B("err").textContent=String(e);}
 tick();
}
setInterval(tick,2000);tick();
</script></main></body></html>"""


@app.function(image=web_image, scaledown_window=60, volumes={"/outputs": tv_vol})
@modal.asgi_app()
def web():
    import io
    from pathlib import Path

    from fastapi import FastAPI, Response
    from fastapi.responses import FileResponse, HTMLResponse
    from PIL import Image, ImageDraw

    webapp = FastAPI()

    def placeholder() -> bytes:
        img = Image.new("RGB", (360, 640), (12, 14, 18))
        d = ImageDraw.Draw(img)
        d.rounded_rectangle((30, 270, 330, 370), radius=12, outline=(45, 54, 72), width=2)
        d.text((108, 308), "RENDER TV  IDLE", fill=(96, 108, 130))
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=90)
        return buf.getvalue()

    @webapp.get("/")
    def index():
        return HTMLResponse(HTML)

    @webapp.get("/status")
    def status():
        d = {k: tv_state.get(k) for k in (
            "status", "scene", "mode", "current_frame",
            "total_frames", "updated_at", "error")}
        tv_vol.reload()
        d["has_preview"] = Path("/outputs/preview_sheet.jpg").exists()
        d["has_video"] = Path("/outputs/final.mp4").exists()
        d["has_live"] = bool(tv_state.get("latest_jpg"))
        return d

    @webapp.get("/frame.jpg")
    def frame():
        b = tv_state.get("latest_jpg")
        return Response(b if b else placeholder(), media_type="image/jpeg")

    @webapp.get("/preview.jpg")
    def preview():
        tv_vol.reload()
        p = Path("/outputs/preview_sheet.jpg")
        if not p.exists():
            return Response(placeholder(), media_type="image/jpeg")
        return FileResponse(p, media_type="image/jpeg", filename="preview_sheet.jpg")

    @webapp.get("/video.mp4")
    def video():
        tv_vol.reload()
        p = Path("/outputs/final.mp4")
        if not p.exists():
            return Response("not ready", status_code=404)
        return FileResponse(p, media_type="video/mp4", filename="final.mp4")

    @webapp.post("/render")
    def start_render(scene: str = "liars_hiccups", mode: str = "preview"):
        if tv_state.get("status") in ("cloning", "rendering"):
            return Response("a render is already running", status_code=409)
        call = render.spawn(scene, mode)
        return {"spawned": True}

    return webapp
