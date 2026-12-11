"""Final mux/progress regressions. Real processes, software encoder substitute."""
import copy,importlib.util,json,os,sys,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from media_tools import FF,FP
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('finalize',ROOT/'Konwerter_Wideo.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Finalize(unittest.TestCase):
 def setUp(self):
  self.old={k:getattr(m,k) for k in m.SETTINGS_KEYS};m.__dict__.update(copy.deepcopy(m.DEFAULTS))
  self.cb=m._emit_callback;self.duration=m._CURRENT_DURATION;self.events=[];m._emit_callback=self.events.append
  self.tmp=tempfile.TemporaryDirectory();self.w=Path(self.tmp.name);m._CANCEL_PATH=None
 def tearDown(self):
  m.__dict__.update(self.old);m._emit_callback=self.cb;m._CURRENT_DURATION=self.duration
  m._GPU_PROGRESS2620=None;m._VIDEO_BACKEND2618=None;m._CANCEL_PATH=None;self.tmp.cleanup()
 def test_short_encoder_job_has_measured_nonzero_fps(self):
  m.engine_event('progress',frame='25',fps='0.00',speed='44x',wall_seconds=.5)
  self.assertEqual(self.events[-1]['fps'],'50.0')
 def test_second_pass_uses_all_frames_and_wall_time(self):
  m._GPU_PROGRESS2620=dict(phase='encode',start=10,length=10,duration=25,started=90,first_frame=250,frames=250,rate=25)
  with patch.object(m.time,'monotonic',return_value=100):
   m.engine_event('progress',frame='50',seconds=1.96,fps='0.00',speed='44x',wall_seconds=.2)
  p=self.events[-1];self.assertEqual(p['fps'],'30.0');self.assertEqual(p['speed'],'1.200x')
  self.assertEqual(p['seconds'],12);self.assertAlmostEqual(p['fraction'],.716)
 def test_mux_uses_its_own_clock_and_does_not_claim_encoder_fps(self):
  m._GPU_PROGRESS2620=dict(phase='mux',start=0,length=25,duration=25,started=96)
  with patch.object(m.time,'monotonic',return_value=100):
   m.engine_event('progress',frame='200',seconds=8,fps='0.00',speed='11x',wall_seconds=4)
  p=self.events[-1];self.assertEqual(p['fps'],'—');self.assertEqual(p['speed'],'2.000x')
  self.assertAlmostEqual(p['fraction'],.9628)
 @unittest.skipIf(os.name=='nt','POSIX executable process fixture')
 def test_stalled_mux_is_stopped_and_never_reported_complete(self):
  script=self.w/'stalled'
  script.write_text('#!'+sys.executable+'\nimport time\ntime.sleep(30)\n');script.chmod(0o755)
  m._GPU_PROGRESS2620=dict(phase='mux',output=str(self.w/'not-produced.mp4'))
  start=time.monotonic()
  with patch.object(m,'GPU_MUX_STALL_SECONDS2622',.2):
   with self.assertRaisesRegex(ValueError,'Łączenie zatrzymało'):
    m.run_ffmpeg([str(script)],self.w/'log',self.w)
  self.assertLess(time.monotonic()-start,6)
  self.assertTrue(any(e['type']=='finalizing' for e in self.events))
 @unittest.skipIf(os.name=='nt','POSIX executable process fixture')
 def test_mux_can_be_cancelled_while_no_output_arrives(self):
  import threading
  script=self.w/'stalled';script.write_text('#!'+sys.executable+'\nimport time\ntime.sleep(30)\n');script.chmod(0o755)
  cancel=self.w/'cancel';m._CANCEL_PATH=str(cancel)
  m._GPU_PROGRESS2620=dict(phase='mux',output=str(self.w/'not-produced.mp4'))
  timer=threading.Timer(.3,cancel.touch);timer.start()
  try:
   with self.assertRaises(m.ConversionCancelled):m.run_ffmpeg([str(script)],self.w/'log',self.w)
  finally:timer.join()
 def test_video_only_mp4_mux_disables_source_decode_and_omits_subtitle_label(self):
  self.pipeline(False)
 def test_mp4_audio_without_subtitles_finishes_and_reports_faststart(self):
  self.pipeline(True)
 def test_mkv_audio_without_subtitles_finishes(self):
  self.pipeline(True,'matroska')
 def test_auto_does_not_repeat_encoding_after_finalization_failure(self):
  import subprocess
  source=self.w/'source.mp4'
  subprocess.run([str(FF),'-v','error','-y','-f','lavfi','-i','testsrc2=s=96x64:r=25','-t','1',
   '-c:v','libx264','-preset','ultrafast','-threads','2',str(source)],check=True)
  settings=dict(m.DEFAULTS,FFMPEG_PATH=str(FF),FFPROBE_PATH=str(FP),OUTPUT_DIR=str(self.w/'out'),
   TEMP_DIR=str(self.w),TARGET_SIZE_MB=1,VIDEO_ENCODER=m.ENCODER_AUTO,VIDEO_FILTER='',NORMALIZE=0,
   AUDIO_MIX_FILTER='',THREADS=2,OVERWRITE=1)
  job=self.w/'job.json';job.write_text(json.dumps(dict(settings=settings,entries=[dict(path=str(source),enabled=True)],cancel_path=str(self.w/'cancel'))))
  backend=dict(kind='nvenc',codec='h264_nvenc',label='TEST substitute',gpu=True,depth=8,preset='p4',
   input_options=['-hwaccel','cuda'],filter_override=None,hardware_frames=False,reason='')
  with patch.object(m,'resolve_encoder2618',return_value=backend) as resolve,\
       patch.object(m,'prepare_gpu_pipeline2619'),\
       patch.object(m,'run_gpu_two_pass2620',side_effect=m.GPUFinalizationError2622('TEST stalled finalization')) as encode:
   self.assertEqual(m.worker_main(job,event_file=True),1)
  self.assertEqual(resolve.call_count,1);self.assertEqual(encode.call_count,1)
  events=[json.loads(line) for line in (self.w/'zdarzenia.jsonl').read_text().splitlines()]
  self.assertTrue(any(e['type']=='item_end' and e['status']=='error' for e in events))
  self.assertFalse(any(e['type']=='pass' for e in events))
 def pipeline(self,audio,container='mp4'):
  import subprocess
  source=self.w/'source.mp4';output=self.w/('output.mp4' if container=='mp4' else 'output.mkv')
  args=[str(FF),'-v','error','-y','-f','lavfi','-i','testsrc2=s=96x64:r=25']
  if audio:args+=['-f','lavfi','-i','sine=sample_rate=48000']
  args+=['-t','11.2','-c:v','libx264','-preset','ultrafast','-threads','2']
  if audio:args+=['-c:a','aac']
  subprocess.run(args+['-metadata','title=Original title',str(source)],check=True)
  m._CURRENT_DURATION=11.2;m.TARGET_SIZE_MB=1;m.THREADS=2;m.VIDEO_FILTER='';m.NORMALIZE=1
  m.OUTPUT_FORMAT=container;m.MOVFLAGS='+faststart' if container=='mp4' else ''
  m._VIDEO_BACKEND2618=dict(kind='nvenc',codec='h264_nvenc',gpu=True,depth=8,preset='p4',input_options=[],filter_override=None,hardware_frames=False)
  plan=m.resolve_media_plan(str(FP),source,{k:getattr(m,k) for k in m.SETTINGS_KEYS})
  base=[str(FF),'-v','warning','-y','-i',str(source),'-map','0:v:0']
  def opt(*args,**kwargs):return ['-c:v','libx264','-preset','ultrafast','-qp','0','-threads','2','-filter_threads','2']
  with patch.object(m,'video_options',side_effect=opt),patch.object(m,'gpu_analysis_options2620',side_effect=opt):
   m.run_gpu_two_pass2620(str(FF),str(FP),base,[],plan,m.AUDIO_MIX_FILTER+','+m.AUDIO_NORMALIZE_FILTER,200,output,self.w,self.w/'log',{'avg_frame_rate':'25/1'})
  self.assertEqual(len(m.gpu_packet_stats2620(str(FP),output)),280)
  m.verify_media_output(str(FP),output,plan)
  if audio:m.verify_av_sync(str(FP),source,output,'0:a:0')
  stages=[e['text'] for e in self.events if e['type']=='stage']
  self.assertTrue(any('Łączenie obrazu' in x for x in stages))
  self.assertFalse(any('napisy' in x for x in stages))
  if container=='mp4':self.assertIn('Zapis MP4: przenoszenie indeksu faststart',stages)
  else:self.assertFalse(any('faststart' in s for s in stages))
  self.assertIn('Kontrola połączenia: liczba klatek i długość obrazu',stages)
  mux=next(e['argv'] for e in self.events if e['type']=='command' and 'concat' in e['argv'])
  self.assertEqual(mux[mux.index('-c:v')+1],'copy')
  self.assertIn('-vn',mux[:mux.index('-i')])
  info=json.loads(subprocess.check_output([str(FP),'-v','error','-show_format','-of','json',str(output)],text=True))
  self.assertEqual({k.lower():v for k,v in info['format']['tags'].items()}['title'],'Original title')
  progress=[e for e in self.events if e['type']=='progress']
  self.assertTrue(all(e['fps'] not in ('0','0.00') for e in progress))
  self.assertTrue(any(e['phase']=='mux' and .95<=e['fraction']<=.99 for e in progress))

if __name__=='__main__':unittest.main(verbosity=2)
