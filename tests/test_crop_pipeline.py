"""Crop routing regressions; command probes are substituted, no physical GPU."""
import copy,importlib.util,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('crop_pipeline',ROOT/'Konwerter_Wideo.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class CropRouting(unittest.TestCase):
 def setUp(self):
  self.old={k:getattr(m,k) for k in m.SETTINGS_KEYS};m.__dict__.update(copy.deepcopy(m.DEFAULTS));m._CANCEL_PATH=None;m._DELOGO_PIPELINES2624.clear()
 def tearDown(self):m.__dict__.update(self.old);m._VIDEO_BACKEND2618=None;m._CANCEL_PATH=None
 def test_crop_only_unlocks_cuda_lanczos(self):
  chain='crop=1436:1080:242:0,scale=960:-2:flags=lanczos'
  self.assertIsNone(m.delogo_cuda_filter2624(chain,8))
  translated=m.crop_cuda_filter2625(chain,8)
  self.assertEqual(translated,'crop=1436:1080:242:0,format=nv12,hwupload_cuda,scale_cuda=w=960:h=-2:interp_algo=lanczos:format=nv12')
 def test_users_named_crop_options_remain_exact(self):
  crop='crop=w=1748:h=1080:x=26:y=0:keep_aspect=0:exact=0'
  for depth,fmt in ((8,'nv12'),(10,'p010le')):
   translated=m.crop_cuda_filter2625(crop+',scale=960:-2:flags=lanczos',depth)
   self.assertEqual(translated,crop+',format='+fmt+',hwupload_cuda,scale_cuda=w=960:h=-2:interp_algo=lanczos:format='+fmt)
 def test_crop_10bit_preserves_p010(self):
  for chain in ('crop=128:80:16:8,scale=80:48:flags=lanczos','scale=80:48:flags=lanczos,crop=64:40:8:4'):
   translated=m.crop_cuda_filter2625(chain,10)
   self.assertIsNotNone(translated);self.assertIn('format=p010le',translated);self.assertNotIn('nv12',translated)
 def test_crop_after_scale_keeps_order_and_downloads_before_crop(self):
  translated=m.crop_cuda_filter2625('scale=80:48:flags=lanczos,crop=64:40:8:4,setsar=1',8)
  self.assertLess(translated.index('scale_cuda'),translated.index('crop='))
  self.assertIn('hwdownload,format=nv12,crop=64:40:8:4,setsar=1,format=nv12,hwupload_cuda',translated)
 def test_expressions_exact_and_multiple_crops_remain_literal(self):
  chain="crop=iw-32:ih-16:16:8:exact=1,crop=100:60:x='if(lt(t,10),0,2)':y=0,scale=80:-2:flags=lanczos"
  translated=m.crop_cuda_filter2625(chain,8)
  self.assertTrue(translated.startswith(chain.rsplit(',scale=',1)[0]+',format=nv12,'))
 def test_unsupported_filters_and_two_scales_stay_in_existing_fallback(self):
  for chain in ('crop=128:80:0:0,scale=80:48:flags=lanczos,eq=contrast=1.2','crop=128:80:0:0,scale=80:48,scale=64:40','crop=128:80:0:0','scale=80:48:flags=lanczos'):
   self.assertIsNone(m.crop_cuda_filter2625(chain,8))
 def test_delogo_10bit_restriction_remains(self):
  self.assertIsNone(m.crop_cuda_filter2625('crop=128:80:0:0,delogo=x=10:y=10:w=20:h=20,scale=80:48',10))
 def test_cpu_decode_can_keep_crop_and_cuda_and_sets_context_flag(self):
  m.VIDEO_HW_DECODE='CPU'
  with tempfile.NamedTemporaryFile() as source,patch.object(m,'benchmark_filter2624',return_value=(400,'')):
   b=dict(gpu=True,kind='nvenc',codec='hevc_nvenc',depth=10,preset='p5',reason='')
   m._VIDEO_BACKEND2618=b
   m.prepare_gpu_pipeline2619('ffmpeg',Path(source.name),{},dict(timeline=None),'crop=128:80:0:0,scale=80:48:flags=lanczos')
   self.assertTrue(b['hybrid_crop']);self.assertFalse(b['hybrid_delogo']);self.assertTrue(b['hardware_frames'])
   self.assertEqual(b['input_options'],['-hwaccel','none']);self.assertIn('p010le',b['filter_override'])
 def test_probe_cache_separates_8_and_10_bit(self):
  m.VIDEO_HW_DECODE='CPU'
  with tempfile.NamedTemporaryFile() as source,patch.object(m,'benchmark_filter2624',return_value=(400,'')) as probe:
   for depth in (8,10):
    b=dict(gpu=True,kind='nvenc',codec='hevc_nvenc',depth=depth,preset='p5',reason='')
    self.assertTrue(m.prepare_delogo_pipeline2624('ffmpeg',Path(source.name),{},'crop=128:80:0:0,scale=80:48',b))
   self.assertEqual(probe.call_count,2)
 def test_failed_crop_probe_keeps_original_filters(self):
  with tempfile.NamedTemporaryFile() as source,patch.object(m,'benchmark_filter2624',return_value=(0,'unsupported')):
   b=dict(depth=8,codec='h264_nvenc',reason='')
   self.assertFalse(m.prepare_delogo_pipeline2624('ffmpeg',Path(source.name),{},'crop=128:80:0:0,scale=80:48:flags=lanczos',b))
   self.assertNotIn('filter_override',b);self.assertIn('Zachowuję filtry CPU',b['reason'])
 def test_existing_delogo_translation_is_preserved(self):
  chain="delogo=x=10:y=10:w=20:h=20:enable='between(t,1,2)',scale=80:48:flags=lanczos"
  expected=m.delogo_cuda_filter2624(chain,8)
  with tempfile.NamedTemporaryFile() as source,patch.object(m,'benchmark_filter2624',return_value=(400,'')):
   b=dict(depth=8,codec='h264_nvenc',reason='')
   self.assertTrue(m.prepare_delogo_pipeline2624('ffmpeg',Path(source.name),{},chain,b));self.assertEqual(b['filter_override'],expected)

if __name__=='__main__':unittest.main(verbosity=2)
