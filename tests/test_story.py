import json,unittest,re
from pathlib import Path
from PIL import Image
class StoryValidation(unittest.TestCase):
 def test_timeline(self):
  p=json.loads(Path('shot_plan.json').read_text()); self.assertEqual(len(p),13);self.assertEqual(p[0]['start_frame'],1);self.assertEqual(p[-1]['end_frame'],992)
  for a,b in zip(p,p[1:]):
   self.assertEqual(a['end_frame']+1,b['start_frame']);d=abs((a['azimuth_deg']-b['azimuth_deg']+180)%360-180);self.assertGreaterEqual(d,45)
 def test_whisper_cues_and_captions(self):
  w=json.loads(Path('words.json').read_text());shrinks=[x['start'] for x in w if x['word']=='Shrink!'];self.assertEqual(shrinks,[28.57,31.21]);lines=[x for x in Path('captions.ass').read_text().splitlines() if x.startswith('Dialogue:')];self.assertEqual(len(lines),len(w));self.assertTrue(all(r'\pos(360,1050)' in x for x in lines))
 def test_reference_textures(self):
  names=[x.split(' ',1)[1] for x in Path('tex/face_manifest.txt').read_text().splitlines()];self.assertEqual(len(names),28)
  for n in names:self.assertEqual(Image.open('tex/'+n+'.png').size,(1024,1024))
if __name__=='__main__':unittest.main()
