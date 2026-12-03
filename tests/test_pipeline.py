import ast, contextlib, hashlib, io, json, os, subprocess, sys, tempfile, time, types, unittest
from pathlib import Path
from unittest import mock
from PIL import Image
import kaggle_submit, kaggle_runner

class FakeDevice:
 def __init__(self,kind,id=None):self.type=kind;self.id=id or kind;self.use=True
class FakePreferences:
 def __init__(self,available):self.available=available;self.compute_device_type=None;self.devices=[]
 def get_devices(self):
  self.devices=[FakeDevice('CPU')]+([FakeDevice(self.compute_device_type,'GPU-1'),FakeDevice(self.compute_device_type,'GPU-2')] if self.compute_device_type in self.available else [])

def choose(available):
 tree=ast.parse(Path('blender_studio.py').read_text())
 func=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='choose_device')
 prefs=FakePreferences(available)
 bpy=types.SimpleNamespace(context=types.SimpleNamespace(preferences=types.SimpleNamespace(addons={'cycles':types.SimpleNamespace(preferences=prefs)})))
 env={'bpy':bpy};exec(compile(ast.Module(body=[func],type_ignores=[]),'choose_device','exec'),env)
 return env['choose_device'],prefs

class TestDeviceSelection(unittest.TestCase):
 def test_optix_and_disable_cpu(self):
  fn,p=choose({'OPTIX','CUDA'});self.assertEqual(fn('auto'),'OPTIX');self.assertFalse(p.devices[0].use);self.assertTrue(p.devices[1].use);self.assertFalse(p.devices[2].use)
 def test_cuda_when_no_optix(self):
  fn,p=choose({'CUDA'});self.assertEqual(fn('gpu'),'CUDA');self.assertFalse(p.devices[0].use)
 def test_cpu_or_no_gpu(self):
  fn,p=choose(set());self.assertIsNone(fn('auto'));self.assertIsNone(fn('cpu'))

class TestRenderSettings(unittest.TestCase):
 def test_gpu_cpu_modes(self):
  tree=ast.parse(Path('blender_studio.py').read_text());assignments=[]
  for node in tree.body:
   if isinstance(node,ast.Assign) and len(node.targets)==1 and isinstance(node.targets[0],ast.Attribute):
    name=ast.unparse(node.targets[0])
    if name.startswith('s.cycles.') or name=='s.render.use_persistent_data':assignments.append(node)
  code=compile(ast.Module(body=assignments,type_ignores=[]),'render-settings','exec')
  for backend,mode,samples,threshold,bounces,glossy in [('OPTIX','full',12,.04,2,1),('CUDA','preview',6,.04,2,1),(None,'full',4,.05,2,1),(None,'preview',3,.08,2,1)]:
   scene=types.SimpleNamespace(cycles=types.SimpleNamespace(),render=types.SimpleNamespace())
   exec(code,{'s':scene,'backend':backend,'mode':mode})
   self.assertEqual((scene.cycles.samples,scene.cycles.adaptive_threshold,scene.cycles.max_bounces,scene.cycles.diffuse_bounces,scene.cycles.glossy_bounces),(samples,threshold,bounces,1,glossy))
   self.assertTrue(scene.cycles.use_denoising);self.assertEqual(scene.cycles.denoiser,'OPENIMAGEDENOISE');self.assertEqual(scene.cycles.denoising_input_passes,'RGB_ALBEDO');self.assertFalse(scene.render.use_persistent_data);self.assertFalse(scene.cycles.use_spatial_splits);self.assertEqual(scene.cycles.debug_bvh_type,'STATIC_BVH')

class TestStatusHandling(unittest.TestCase):
 def test_status_formats(self):
  for text,expected in [('foo has status "KernelWorkerStatus.ERROR"','ERROR'),('foo has status "KernelWorkerStatus.CANCEL_ACKNOWLEDGED"','CANCELACKNOWLEDGED'),('foo has status "cancelAcknowledged"','CANCELACKNOWLEDGED'),('{"status":"cancelAcknowledged"}','CANCELACKNOWLEDGED'),('foo has status "KernelWorkerStatus.QUEUED"','QUEUED')]:
   self.assertEqual(kaggle_submit.parse_status(text),expected)
 def test_terminal_states_do_not_sleep(self):
  env={'GITHUB_SHA':'a'*40,'RENDER_MODE':'full','GITHUB_RUN_ID':'1','GITHUB_RUN_ATTEMPT':'1','KAGGLE_USERNAME':'test'}
  for status in ['KernelWorkerStatus.ERROR','KernelWorkerStatus.CANCEL_ACKNOWLEDGED','cancelAcknowledged']:
   responses=[types.SimpleNamespace(returncode=0,stdout='',stderr=''),types.SimpleNamespace(returncode=0,stdout='has status "'+status+'"',stderr='')]
   with self.subTest(status=status),mock.patch.dict(os.environ,env),mock.patch.object(kaggle_submit,'command',side_effect=responses),mock.patch.object(kaggle_submit,'show_failure_log'),mock.patch.object(kaggle_submit.time,'sleep') as sleep:
    self.assertFalse(kaggle_submit.submit());sleep.assert_not_called()
 def test_queued_cutoff_starts_cpu_fallback(self):
  env={'GITHUB_SHA':'a'*40,'RENDER_MODE':'full','GITHUB_RUN_ID':'1','GITHUB_RUN_ATTEMPT':'1','KAGGLE_USERNAME':'test'}
  clock=[0]
  def tick():clock[0]+=20;return clock[0]
  def fake(args,timeout=60):
   return types.SimpleNamespace(returncode=0,stdout=('KernelWorkerStatus.QUEUED' if args[2]=='status' else ''),stderr='')
  with mock.patch.dict(os.environ,env),mock.patch.object(kaggle_submit,'command',side_effect=fake),mock.patch.object(kaggle_submit.time,'monotonic',side_effect=tick),mock.patch.object(kaggle_submit.time,'sleep'):
   self.assertFalse(kaggle_submit.submit())
  self.assertGreaterEqual(clock[0],180)
 def test_failure_sets_output_and_triggers_fallback(self):
  with tempfile.TemporaryDirectory(dir='.tools') as folder:
   path=Path(folder)/'github-output'
   with mock.patch.dict(os.environ,{'GITHUB_OUTPUT':str(path)}),mock.patch.object(kaggle_submit,'submit',return_value=False):self.assertEqual(kaggle_submit.main(),0)
   self.assertEqual(path.read_text(),'verified=false\n')

class TestRunner(unittest.TestCase):
 def test_progress_at_100_frames(self):
  buf=io.StringIO()
  with contextlib.redirect_stdout(buf):kaggle_runner.run_blender([sys.executable,'-u','-c',"print(\"Saved: '/tmp/frames/frame_0100.png'\"); print(\"Saved: '/tmp/frames/frame_0200.png'\")"])
  self.assertIn('BLENDER_PROGRESS: completed frame 100',buf.getvalue());self.assertIn('BLENDER_PROGRESS: completed frame 200',buf.getvalue())
 def test_fatal_error_stops_process_without_waiting(self):
  start=time.monotonic()
  with self.assertRaisesRegex(RuntimeError,'fatal error'):
   kaggle_runner.run_blender([sys.executable,'-u','-c',"import time; print('Error: synthetic failure',flush=True); time.sleep(30)"])
  self.assertLess(time.monotonic()-start,5)
 def test_silent_process_watchdog(self):
  start=time.monotonic()
  with self.assertRaisesRegex(RuntimeError,'produced no output'):
   kaggle_runner.run_blender([sys.executable,'-u','-c','import time; time.sleep(30)'],stall_seconds=1)
  self.assertLess(time.monotonic()-start,5)
 def test_nonzero_exit_propagates(self):
  with self.assertRaises(subprocess.CalledProcessError):kaggle_runner.run_blender([sys.executable,'-c','raise SystemExit(9)'])
 def test_missing_libraries_are_installed_and_rechecked(self):
  with mock.patch.object(kaggle_runner,'missing_libraries',side_effect=[['libxi6','libgl1'],[]]),mock.patch.object(kaggle_runner.shutil,'which',return_value='/usr/bin/apt-get'),mock.patch.object(kaggle_runner.os,'geteuid',return_value=0),mock.patch.object(kaggle_runner,'run') as run:
   kaggle_runner.ensure_headless_libraries();self.assertEqual(run.call_count,2);self.assertIn('libxi6',run.call_args.args);self.assertIn('libgl1',run.call_args.args)
 def test_fail_if_install_unavailable(self):
  with mock.patch.object(kaggle_runner,'missing_libraries',return_value=['libxi6']),mock.patch.object(kaggle_runner.shutil,'which',return_value=None),self.assertRaisesRegex(RuntimeError,'apt-get'):
   kaggle_runner.ensure_headless_libraries()

class TestVerification(unittest.TestCase):
 def test_current_manifest_required(self):
  Path('.tools').mkdir(exist_ok=True)
  with tempfile.TemporaryDirectory(dir='.tools') as temp:
   folder=Path(temp);out=folder/'preview_sheet.jpg';Image.new('RGB',(900,3690)).save(out,'JPEG')
   sha='a'*40;run='1231';m={'sha':sha,'run_id':run,'mode':'preview','file':out.name,'sha256':hashlib.sha256(out.read_bytes()).hexdigest()}
   (folder/'render_manifest.json').write_text(json.dumps(m))
   self.assertTrue(kaggle_submit.valid_output(folder,'preview',sha,run))
   self.assertFalse(kaggle_submit.valid_output(folder,'preview',sha,'1232'))
   out.write_bytes(out.read_bytes()+b'x');self.assertFalse(kaggle_submit.valid_output(folder,'preview',sha,run))
 def test_success_requires_matching_kernel_output(self):
  env={'GITHUB_SHA':'a'*40,'RENDER_MODE':'preview','GITHUB_RUN_ID':'42','GITHUB_RUN_ATTEMPT':'2','KAGGLE_USERNAME':'test'}
  def fake_command(args,timeout=60):
   if args[2]=='push':
    folder=Path(args[args.index('-p')+1]);meta=json.loads((folder/'kernel-metadata.json').read_text())
    self.assertEqual(meta['machine_shape'],'NvidiaTeslaT4');self.assertEqual(meta['is_private'],'true');self.assertIn('--accelerator',args)
    self.assertIn(env['GITHUB_SHA'],(folder/'bootstrap.py').read_text())
    return types.SimpleNamespace(returncode=0,stdout='',stderr='')
   if args[2]=='status':return types.SimpleNamespace(returncode=0,stdout='KernelWorkerStatus.COMPLETE',stderr='')
   out=Path(args[args.index('-p')+1]);image=out/'preview_sheet.jpg';Image.new('RGB',(900,3690)).save(image,'JPEG')
   manifest={'sha':env['GITHUB_SHA'],'mode':'preview','run_id':'422','file':image.name,'sha256':hashlib.sha256(image.read_bytes()).hexdigest()}
   (out/'render_manifest.json').write_text(json.dumps(manifest))
   return types.SimpleNamespace(returncode=0,stdout='',stderr='')
  with tempfile.TemporaryDirectory(dir='.tools') as folder:
   previous=os.getcwd()
   try:
    os.chdir(folder)
    with mock.patch.dict(os.environ,env),mock.patch.object(kaggle_submit,'command',side_effect=fake_command):self.assertTrue(kaggle_submit.submit())
   finally:os.chdir(previous)
 def test_failed_push_falls_back(self):
  env={'GITHUB_SHA':'a'*40,'RENDER_MODE':'preview','GITHUB_RUN_ID':'1','GITHUB_RUN_ATTEMPT':'1','KAGGLE_USERNAME':'test'}
  with mock.patch.dict(os.environ,env),mock.patch.object(kaggle_submit,'command',return_value=types.SimpleNamespace(returncode=1,stdout='',stderr='')):
   self.assertFalse(kaggle_submit.submit())

if __name__=='__main__':unittest.main()
