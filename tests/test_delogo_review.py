"""Real encode/worker results and UI state for 2.6.24; GPU probes are mocked."""
import copy,importlib.util,json,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from media_tools import FF,FP
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('delogo_review',ROOT/'Konwerter_Wideo.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class ReviewFlow(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.tmp=tempfile.TemporaryDirectory();cls.w=Path(cls.tmp.name);cls.source=cls.w/'source.mp4'
  subprocess.run([str(FF),'-v','error','-y','-f','lavfi','-i','testsrc2=s=160x96:r=25','-f','lavfi','-i','sine=sample_rate=48000',
   '-t','1','-c:v','libx264','-preset','ultrafast','-threads','2','-c:a','aac',str(cls.source)],check=True)
 @classmethod
 def tearDownClass(cls):cls.tmp.cleanup()
 def setUp(self):
  self.old={k:getattr(m,k) for k in m.SETTINGS_KEYS};m.__dict__.update(copy.deepcopy(m.DEFAULTS));m._CANCEL_PATH=None
  self.case=tempfile.TemporaryDirectory(dir=self.w);self.folder=Path(self.case.name)
 def tearDown(self):m.__dict__.update(self.old);m._VIDEO_BACKEND2618=None;m._CANCEL_PATH=None;self.case.cleanup()
 def execute(self,entries=None):
  settings=dict(m.DEFAULTS,FFMPEG_ENGINE='Własne ścieżki',VIDEO_ENCODER=m.ENCODER_CPU,FFMPEG_PATH=str(FF),FFPROBE_PATH=str(FP),
   TARGET_SIZE_MB=0,OUTPUT_DIR=str(self.folder/'out'),TEMP_DIR=str(self.folder),PRESET='ultrafast',VIDEO_FILTER='',
   NORMALIZE=0,AUDIO_MIX_FILTER='',THREADS=2,OVERWRITE=1)
  job=self.folder/'job.json';job.write_text(json.dumps(dict(settings=settings,entries=entries or [dict(path=str(self.source),enabled=True)],cancel_path=str(self.folder/'cancel'))))
  code=m.worker_main(job,event_file=True)
  events=[json.loads(line) for line in (self.folder/'zdarzenia.jsonl').read_text().splitlines()]
  return code,events
 def test_completed_review_keeps_media_and_separate_counts(self):
  with patch.object(m,'verify_av_sync',side_effect=m.AVTimingReview2624('Różnica znaczników A/V')):
   code,events=self.execute()
  self.assertEqual(code,3);end=next(e for e in events if e['type']=='item_end')
  self.assertEqual(end['status'],'review');p=Path(end['output']);self.assertTrue(p.is_file());self.assertTrue(p.name.startswith('DO_SPRAWDZENIA_'))
  self.assertGreater(m.probe_duration(str(FP),p,'0:v:0','video'),.9)
  summary=next(e for e in events if e['type']=='summary');self.assertEqual((summary['converted'],summary['reviewed'],summary['failed']),(0,1,0))
  self.assertNotIn('error',[e.get('level') for e in events if 'Różnica znaczników' in e.get('text','')])
 def test_review_does_not_hide_missing_audio(self):
  with patch.object(m,'verify_av_sync',side_effect=m.AVTimingReview2624('A/V')),patch.object(m,'verify_media_output',side_effect=ValueError('Brak ścieżki audio')):
   code,events=self.execute()
  self.assertEqual(code,1);self.assertEqual(next(e for e in events if e['type']=='item_end')['status'],'error')
 def test_short_output_is_error_before_av_review(self):
  original=m.probe_duration
  def duration(ff,path,*args):return .1 if Path(path).name.startswith('.detektywi.') else original(ff,path,*args)
  with patch.object(m,'probe_duration',side_effect=duration),patch.object(m,'verify_av_sync') as av:
   code,events=self.execute()
  self.assertEqual(code,1);av.assert_not_called();self.assertIn('NIEKOMPLETNY',next(e for e in events if e['type']=='item_end')['message'])
 def test_encoder_failure_is_error(self):
  with patch.object(m,'run_ffmpeg',side_effect=ValueError('FFmpeg failed')):code,events=self.execute()
  self.assertEqual(code,1);end=next(e for e in events if e['type']=='item_end');self.assertEqual((end['status'],end['output']),('error',''))
 def test_storage_failure_is_error_even_with_retained_temp(self):
  with patch.object(m,'verify_av_sync',side_effect=m.AVTimingReview2624('A/V')),patch.object(m,'publish_subtitle',side_effect=OSError('read only')):
   code,events=self.execute()
  self.assertEqual(code,1);end=next(e for e in events if e['type']=='item_end');self.assertEqual(end['status'],'error');self.assertTrue(Path(end['output']).is_file())
 def test_no_candidate_is_error(self):
  with patch.object(m,'verify_av_sync',side_effect=m.AVTimingReview2624('A/V')),patch.object(m,'preserve_encoded_candidate263',return_value=None):code,events=self.execute()
  self.assertEqual(code,1);self.assertEqual(next(e for e in events if e['type']=='item_end')['status'],'error')
 def test_mixed_queue_preserves_three_distinct_results(self):
  entries=[]
  for name in ('good','review','bad'):
   p=self.folder/(name+'.mp4');p.write_bytes(self.source.read_bytes());entries.append(dict(path=str(p),enabled=True))
  original=m.verify_av_sync
  def av(ff,source,*args,**kwargs):
   if Path(source).stem=='review':raise m.AVTimingReview2624('A/V')
   if Path(source).stem=='bad':raise ValueError('Brak danych kontroli')
   return original(ff,source,*args,**kwargs)
  with patch.object(m,'verify_av_sync',side_effect=av):code,events=self.execute(entries)
  self.assertEqual(code,1);self.assertEqual([e['status'] for e in events if e['type']=='item_end'],['done','review','error'])
  summary=next(e for e in events if e['type']=='summary');self.assertEqual((summary['converted'],summary['reviewed'],summary['failed']),(1,1,1))
 def test_cancel_during_verification_is_cancelled(self):
  def cancel(*args,**kwargs):(self.folder/'cancel').touch();raise m.AVTimingReview2624('A/V')
  with patch.object(m,'verify_av_sync',side_effect=cancel):code,events=self.execute()
  self.assertEqual(code,130);self.assertTrue(any(e['type']=='cancelled' for e in events));self.assertFalse(any(e['type']=='item_end' for e in events))
 def test_invalid_worker_is_fatal_2(self):
  job=self.folder/'bad.json';job.write_text('{}');self.assertEqual(m.worker_main(job,event_file=True),2)
 def test_queue_roundtrip_label_and_open_review(self):
  entry=dict(id='test',path=str(self.source),filter='',enabled=True,status='review',output=str(self.source),message='A/V')
  app=m.ConverterApp.__new__(m.ConverterApp);app.entries=[entry];app.progress_rows={};app._duration_entry_keys={};app._queue_duration=lambda *a:'1 s'
  app._selected_entries=lambda:[entry]
  payload=app._queue_payload();f=self.folder/'queue.json';f.write_text(json.dumps(payload));restored=app._read_queue(f)
  self.assertEqual(restored[0],entry);self.assertEqual(app._tree_values(entry)[2],'100% · Do sprawdzenia A/V')
  with patch.object(m,'open_path') as open_path:app.open_result()
  open_path.assert_called_once_with(str(self.source))

class DelogoRouting(unittest.TestCase):
 def test_preserves_logo_before_lanczos_and_quoted_enable(self):
  chain="delogo=x=10:y=10:w=20:h=20:enable='between(t,1,2)',scale=1280:-2:flags=lanczos,setsar=1"
  result=m.delogo_cuda_filter2624(chain,8)
  self.assertTrue(result.startswith(chain.split(',scale=')[0]+',format=nv12,hwupload_cuda,'));self.assertIn('interp_algo=lanczos',result)
 def test_unsupported_orders_and_depth_are_never_translated(self):
  for chain,depth in [('scale=1280:-2,delogo=x=1:y=1:w=10:h=10',8),('delogo=x=1:y=1:w=10:h=10,scale=1280:-2,eq=contrast=1.2',8),('delogo=x=1:y=1:w=10:h=10,scale=1280:-2',10)]:
   self.assertIsNone(m.delogo_cuda_filter2624(chain,depth))
 def test_cpu_decode_can_keep_cuda_scaling_and_uses_measured_route(self):
  old=m.VIDEO_HW_DECODE;m.VIDEO_HW_DECODE='CPU';m._DELOGO_PIPELINES2624.clear()
  try:
   with tempfile.NamedTemporaryFile() as source,patch.object(m,'benchmark_filter2624',return_value=(400,'')):
    b=dict(gpu=True,kind='nvenc',codec='h264_nvenc',depth=8,preset='p5',reason='')
    m._VIDEO_BACKEND2618=b;m.prepare_gpu_pipeline2619('ffmpeg',Path(source.name),{},dict(timeline=None),'delogo=x=1:y=1:w=10:h=10,scale=1280:-2:flags=lanczos')
    self.assertTrue(b['hybrid_delogo']);self.assertEqual(b['input_options'],['-hwaccel','none']);self.assertIn('scale_cuda',b['filter_override'])
  finally:m.VIDEO_HW_DECODE=old;m._VIDEO_BACKEND2618=None
 def test_failed_probe_retains_original_cpu_filters(self):
  m._DELOGO_PIPELINES2624.clear()
  with tempfile.NamedTemporaryFile() as source,patch.object(m,'benchmark_filter2624',return_value=(0,'unsupported')):
   b=dict(depth=8,codec='h264_nvenc',reason='');self.assertFalse(m.prepare_delogo_pipeline2624('ffmpeg',Path(source.name),{},'delogo=x=1:y=1:w=10:h=10,scale=1280:-2',b));self.assertNotIn('filter_override',b)


class EngineSelection(unittest.TestCase):
 def test_auto_compares_engines_and_restores_backend(self):
  old=m.FFMPEG_ENGINE;before=m._VIDEO_BACKEND2618
  m.FFMPEG_ENGINE='Auto'
  def pair(major,required=True):return dict(ffmpeg='engine'+major,ffprobe='probe'+major)
  def prepare(ff,*args):m._VIDEO_BACKEND2618.update(filter_override='scale_cuda=1280:-2',input_options=[],probe_fps=500 if ff=='engine5' else 400)
  try:
   with patch.object(m,'engine_pair2624',side_effect=pair),patch.object(m,'video_metadata',return_value={}),\
        patch.object(m,'resolve_encoder2618',side_effect=lambda *a:dict(kind='nvenc',gpu=True,depth=8)),\
        patch.object(m,'prepare_gpu_pipeline2619',side_effect=prepare):
    self.assertEqual(m.select_engine2624(Path('test.mp4'),'scale=1280:-2',dict(ffmpeg='initial',ffprobe='initial')),('engine5','probe5'))
   self.assertIs(m._VIDEO_BACKEND2618,before)
  finally:m.FFMPEG_ENGINE=old
 def test_manual_version_never_switches_after_probe(self):
  old=m.FFMPEG_ENGINE;m.FFMPEG_ENGINE='FFmpeg 5'
  try:
   with patch.object(m,'engine_pair2624',return_value=dict(ffmpeg='ff5',ffprobe='fp5')) as pair:
    self.assertEqual(m.select_engine2624(Path('test'),'delogo',{}),('ff5','fp5'));pair.assert_called_once_with('5')
  finally:m.FFMPEG_ENGINE=old
 def test_manifest_corruption_is_detected_before_execution(self):
  import hashlib
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);(root/'engines').mkdir();p=root/'ffmpeg';p.write_text('broken')
   (root/'engines/manifest.json').write_text(json.dumps({'8':dict(ffmpeg='ffmpeg',ffprobe='ffprobe',sha256={'ffmpeg':'0'*64})}))
   with patch.object(m,'BUNDLE_DIR',root):
    with self.assertRaisesRegex(ValueError,'Niezgodna suma'):m.engine_pair2624('8')

class TeletextPair(unittest.TestCase):
 def test_bundled_ff8_routes_teletext_to_verified_5_and_keeps_source_clock(self):
  with tempfile.TemporaryDirectory() as t:
   root=Path(t);(root/'engines').mkdir();(root/'engines/manifest.json').write_text('{}')
   with patch.object(m,'BUNDLE_DIR',root),patch.object(m,'engine_pair2624',return_value=dict(ffmpeg=str(root/'ff5'),ffprobe=str(root/'fp5'))) as pair:
    command=m.teletext_extract_command(str(root/'ff8'),'source',dict(index=2,language='pol',source_start_time=6684.712533),'out.srt')
    self.assertEqual(command[0],str(root/'ff5'));self.assertNotIn('-itsoffset',command)
    self.assertEqual(command[command.index('-output_ts_offset')+1],'-6684.712533');pair.assert_called_once_with('5',required=False)
 def test_external_tools_remain_selected(self):
  with patch.object(m,'engine_pair2624') as pair:
   self.assertEqual(m.teletext_tool2624('/custom/ffmpeg'),('/custom/ffmpeg',False));pair.assert_not_called()

if __name__=='__main__':unittest.main(verbosity=2)
