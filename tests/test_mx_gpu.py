import copy,importlib.util,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from media_tools import FF
spec=importlib.util.spec_from_file_location('mx_gpu',Path(__file__).resolve().parents[1]/'Konwerter_Wideo.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class MXGPU(unittest.TestCase):
 def setUp(self):
  self.old={k:getattr(m,k) for k in m.SETTINGS_KEYS};m.__dict__.update(copy.deepcopy(m.DEFAULTS));m._VIDEO_BACKEND2618=None
 def tearDown(self):m.__dict__.update(self.old);m._VIDEO_BACKEND2618=None
 def backend(self,kind='nvenc',depth=10):
  m.VIDEO_CODEC='libx265';m.TARGET_SIZE_MB=0
  return dict(kind=kind,codec='hevc_'+kind,gpu=True,depth=depth,preset='p5' if kind=='nvenc' else 'slow',device='/dev/dri/renderD129',reason='',label=kind)
 def test_auto_linux_nvidia_before_intel(self):
  b=self.backend();m.VIDEO_ENCODER=m.ENCODER_AUTO
  with patch.object(m,'gpu_probe2619',return_value=(True,'',b)) as nv,patch.object(m,'_resolve_qsv2618',side_effect=AssertionError('QSV should not run')):
   self.assertEqual(m.resolve_encoder2618(str(FF),{})['kind'],'nvenc');self.assertEqual(nv.call_args.args[1],'nvenc')
 def test_auto_windows_preserves_qsv(self):
  b=self.backend('qsv');m.VIDEO_ENCODER=m.ENCODER_AUTO
  with patch.object(m.os,'name','nt'),patch.object(m,'_resolve_qsv2618',return_value=b),patch.object(m,'gpu_probe2619',side_effect=AssertionError('NVENC should not run')):
   self.assertEqual(m.resolve_encoder2618(str(FF),{})['kind'],'qsv')
 def test_manual_unavailable_does_not_change_to_cpu(self):
  m.VIDEO_ENCODER=m.ENCODER_NVENC
  with patch.object(m,'gpu_probe2619',return_value=(False,'driver missing',{})):
   with self.assertRaisesRegex(ValueError,'driver missing'):m.resolve_encoder2618(str(FF),{})
 def test_auto_progresses_to_vaapi(self):
  b=self.backend('vaapi');m.VIDEO_ENCODER=m.ENCODER_AUTO
  with patch.object(m,'vaapi_devices2619',return_value=[Path('/dev/dri/renderD129')]),patch.object(m,'gpu_probe2619',side_effect=[(False,'NVENC failure',{}),(True,'',b)]):
   self.assertEqual(m.resolve_encoder2618(str(FF),{})['kind'],'vaapi')
 def test_excluded_not_retried(self):
  m.VIDEO_ENCODER=m.ENCODER_AUTO
  with patch.object(m,'gpu_probe2619',side_effect=AssertionError('excluded')),patch.object(m,'_resolve_qsv2618',return_value=m.cpu_backend2618(8,'QSV failure')):
   self.assertFalse(m.resolve_encoder2618(str(FF),{},excluded={'nvenc','vaapi'})['gpu'])
 def test_main10_hvc1_pascal_memory(self):
  b=self.backend();m.OUTPUT_FORMAT='mp4';a=m.hardware_options2619(b)
  for v in ('main10','p010le','hvc1','-cq'):self.assertIn(v,a)
  self.assertEqual(a[a.index('-surfaces')+1],'8');self.assertEqual(a[a.index('-bf')+1],'0');self.assertNotIn('-crf',a)
 def test_vaapi_keeps_cpu_filters(self):
  b=self.backend('vaapi');base=['ffmpeg','-i','source','-vf','crop=100:100,scale=80:80']
  a=m.accelerated_base2619(base,b,{})
  self.assertEqual(a[a.index('-vf')+1],'crop=100:100,scale=80:80,format=p010le,hwupload');self.assertEqual(base[-1],'crop=100:100,scale=80:80')
 def test_vaapi_upload_after_edit(self):
  with tempfile.TemporaryDirectory() as d:
   graph=Path(d)/'cuts.txt';graph.write_text('[0:v]select=1[tsvideo]\n');b=self.backend('vaapi')
   a=m.accelerated_base2619(['ffmpeg','-i','src','-map','[tsvideo]','-filter_complex_script',str(graph)],b,{'timeline':True})
   self.assertIn('[gpuvideo]',a);self.assertIn('[tsvideo]format=p010le,hwupload[gpuvideo]',Path(a[-1]).read_text());self.assertNotIn('gpuvideo',graph.read_text())
 def test_cuda_translation_depth_and_metadata(self):
  a=m.gpu_simple_filter2619('scale=960:-2:flags=lanczos,setdar=16/9','nvenc',10)
  self.assertIn('scale_cuda=w=960:h=-2',a);self.assertIn('interp_algo=lanczos:format=p010le',a);self.assertTrue(a.endswith('setdar=16/9'))
 def test_unknown_filter_never_dropped(self):
  for c in ('crop=100:100','lut3d=test.cube','scale=960:-2,unsharp=5:5:1','scale=iw/2:ih/2'):self.assertIsNone(m.gpu_simple_filter2619(c,'nvenc',10))
 def test_real_source_probe_enables_cuda_frames(self):
  b=self.backend();m._VIDEO_BACKEND2618=b
  with patch.object(m,'gpu_run_probe2619',return_value=(True,'')) as probe:m.prepare_gpu_pipeline2619(str(FF),Path('film.mp4'),{},{},'scale=960:-2:flags=lanczos')
  self.assertTrue(b['hardware_frames']);self.assertIn('NVDEC',b['pipeline']);cmd=probe.call_args.args[0];self.assertIn('film.mp4',cmd);self.assertNotIn('-pix_fmt',cmd)
 def test_decode_failure_keeps_encoder(self):
  b=self.backend();m._VIDEO_BACKEND2618=b
  with patch.object(m,'gpu_run_probe2619',side_effect=[(False,'NVDEC failed'),(False,'decode failed')]):m.prepare_gpu_pipeline2619(str(FF),Path('film.mp4'),{},{},'scale=960:-2:flags=lanczos')
  self.assertTrue(b['gpu']);self.assertEqual(b['input_options'],[]);self.assertIsNone(b['filter_override'])
 def test_cpu_decode_keeps_gpu_encode(self):
  b=self.backend();m._VIDEO_BACKEND2618=b;m.VIDEO_HW_DECODE='CPU'
  with patch.object(m,'gpu_run_probe2619',side_effect=AssertionError('must not probe')):m.prepare_gpu_pipeline2619(str(FF),Path('film.mp4'),{},{},'crop=100:100')
  self.assertTrue(b['gpu']);self.assertEqual(b['input_options'],[])
 def test_old_profile_migrates(self):
  p=m.profile_settings({'VIDEO_ENCODER':'Auto (Intel QSV / CPU)'})
  self.assertEqual(p['VIDEO_ENCODER'],m.ENCODER_AUTO);self.assertEqual(p['GPU_MEMORY'],'Oszczędny (2 GB)')
 def test_cached_encoder_does_not_keep_previous_movie_failure(self):
  m._GPU_PROBES2619.clear();self.backend();m.VIDEO_ENCODER=m.ENCODER_NVENC
  with patch.object(m,'gpu_run_probe2619',return_value=(True,'')) as probe:
   _,_,first=m.gpu_probe2619(str(FF),'nvenc',10)
   first['force_cpu_decode']=True;first['reason']='movie-specific error'
   _,_,second=m.gpu_probe2619(str(FF),'nvenc',10)
  self.assertNotIn('force_cpu_decode',second);self.assertNotIn('reason',second);self.assertEqual(probe.call_count,1)
 def test_qsv_explicitly_selects_main10_source_decoder(self):
  b=self.backend('qsv');b['codec']='hevc_qsv';b['preset']='slow';m._VIDEO_BACKEND2618=b
  with patch.object(m,'gpu_run_probe2619',return_value=(True,'')) as probe:
   m.prepare_gpu_pipeline2619(str(FF),Path('film.mp4'),{'codec_name':'hevc'},{},'scale=960:-2:flags=lanczos')
  args=probe.call_args.args[0];self.assertTrue(b['hardware_frames']);self.assertIn('-c:v:0',args)
  self.assertEqual(args[args.index('-c:v:0')+1],'hevc_qsv')
 def test_cancel_not_gpu_failure(self):
  with patch.object(m,'check_cancel',side_effect=m.ConversionCancelled):
   with self.assertRaises(m.ConversionCancelled):m.gpu_run_probe2619(['ffmpeg'])
if __name__=='__main__':unittest.main()
