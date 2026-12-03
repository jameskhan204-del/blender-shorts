import json,unittest,re
from pathlib import Path
from PIL import Image
class StoryValidation(unittest.TestCase):
 def test_timeline(self):
  p=json.loads(Path('shot_plan.json').read_text()); self.assertEqual(len(p),22);self.assertEqual(p[0]['start_frame'],1);self.assertEqual(p[-1]['end_frame'],992)
  for a,b in zip(p,p[1:]):
   self.assertEqual(a['end_frame']+1,b['start_frame'])
 def test_whisper_cues_and_captions(self):
  w=json.loads(Path('words.json').read_text());self.assertTrue(any(x['text']=='bridges?' for x in w));self.assertTrue(any(x['text']=='Floor' for x in w));lines=[x for x in Path('captions.ass').read_text().splitlines() if x.startswith('Dialogue:')];self.assertEqual(len(lines),len(w));self.assertTrue(all(r'\c&H' in x for x in lines));self.assertIn('MarginV',Path('captions.ass').read_text())
 def test_reference_textures(self):
  names=[x.split(' ',1)[1] for x in Path('tex/face_manifest.txt').read_text().splitlines()];self.assertEqual(len(names),28)
  for n in names:
   with Image.open('tex/'+n+'.png') as im:self.assertEqual(im.size,(1024,1024))
if __name__=='__main__':unittest.main()
