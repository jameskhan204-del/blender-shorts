import ast, hashlib, json, os, tempfile, types, unittest
from pathlib import Path
from unittest import mock
from PIL import Image
import kaggle_submit

class FakeDevice:
 def __init__(self,kind):self.type=kind;self.use=True
class FakePreferences:
 def __init__(self,available):self.available=available;self.compute_device_type=None;self.devices=[]
 def get_devices(self):
  self.devices=[FakeDevice('CPU')]+([FakeDevice(self.compute_device_type)] if self.compute_device_type in self.available else [])

def choose(available):
 tree=ast.parse(Path('blender_studio.py').read_text())
 func=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='choose_device')
 prefs=FakePreferences(available)
 bpy=types.SimpleNamespace(context=types.SimpleNamespace(preferences=types.SimpleNamespace(addons={'cycles':types.SimpleNamespace(preferences=prefs)})))
 env={'bpy':bpy};exec(compile(ast.Module(body=[func],type_ignores=[]),'choose_device','exec'),env)
 return env['choose_device'],prefs

class TestDeviceSelection(unittest.TestCase):
 def test_optix_and_disable_cpu(self):
  fn,p=choose({'OPTIX','CUDA'});self.assertEqual(fn('auto'),'OPTIX');self.assertFalse(p.devices[0].use);self.assertTrue(p.devices[1].use)
 def test_cuda_when_no_optix(self):
  fn,p=choose({'CUDA'});self.assertEqual(fn('gpu'),'CUDA');self.assertFalse(p.devices[0].use)
 def test_cpu_or_no_gpu(self):
  fn,p=choose(set());self.assertIsNone(fn('auto'));self.assertIsNone(fn('cpu'))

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
