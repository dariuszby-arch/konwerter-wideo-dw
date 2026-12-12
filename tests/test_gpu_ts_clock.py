"""Interlaced TS clocks with real audio markers; software GPU substitute only."""
import array,copy,hashlib,importlib.util,json,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from media_tools import FF,FP
ROOT=Path(__file__).resolve().parents[1]
TS_RESULTS=[]
spec=importlib.util.spec_from_file_location('ts_clock',ROOT/'Konwerter_Wideo.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class TSClock(unittest.TestCase):
 def setUp(self):
  self.old={k:getattr(m,k) for k in m.SETTINGS_KEYS};m.__dict__.update(copy.deepcopy(m.DEFAULTS));m._CANCEL_PATH=None
  self.tmp=tempfile.TemporaryDirectory();self.w=Path(self.tmp.name)
 def tearDown(self):
  m.__dict__.update(self.old);m._VIDEO_BACKEND2618=None;m._GPU_PROGRESS2620=None;m._CANCEL_PATH=None;self.tmp.cleanup()
 def test_field_rate_is_not_picture_rate(self):
  with patch.object(m,'packet_fps',return_value=50):
   self.assertEqual(m.select_video_fps(str(FP),Path('unused'),dict(field_order='tt',r_frame_rate='50/1',avg_frame_rate='25/1')),25)
 def test_audio_before_interlaced_video_preserves_real_pulses(self):self.pipeline(.4,0)
 def test_audio_after_interlaced_video_preserves_real_pulses(self):self.pipeline(0,.7)
 def test_sample_after_seek_matches_single_pass_reference(self):self.pipeline(.4,0,3)
 def pipeline(self,video_delay,audio_delay,sample_start=None):
  source=self.w/'source.ts'
  expression="0.5*sin(2*PI*1000*t)*(between(t,2,2.1)+between(t,10.5,10.6)+between(t,19,19.1))"
  subprocess.run([str(FF),'-v','error','-y','-f','lavfi','-i','testsrc2=s=160x96:r=50:d=21.2',
   '-f','lavfi','-i',f"aevalsrc='{expression}':s=48000:d=21.2",'-map','1:a:0','-map','0:v:0',
   '-vf',f'tinterlace=interleave_top,setpts=PTS+{video_delay}/TB','-af',f'asetpts=PTS+{audio_delay}/TB',
   '-c:v','libx264','-preset','ultrafast','-threads','2','-x264-params','tff=1','-flags','+ilme+ildct',
   '-c:a','mp2','-b:a','192k','-ac','2','-output_ts_offset','6684.312533','-f','mpegts',str(source)],check=True)
  settings=dict(m.DEFAULTS,FFMPEG_PATH=str(FF),FFPROBE_PATH=str(FP),OUTPUT_DIR=str(self.w/'out'),TEMP_DIR=str(self.w),
   VIDEO_ENCODER=m.ENCODER_AUTO,VIDEO_FILTER='scale=160:-2',TARGET_SIZE_MB=1,NORMALIZE=1,THREADS=2,
   OVERWRITE=1,OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='',TRACKS_JSON=json.dumps(dict(audio_mode='all',subtitles_mode='none')))
  if sample_start is not None:settings.update(TEST_MODE=1,TEST_START=str(sample_start),TEST_DURATION='17')
  job=self.w/'job.json';job.write_text(json.dumps(dict(settings=settings,entries=[dict(path=str(source),enabled=True)],cancel_path=str(self.w/'cancel'))))
  def backend(*args,**kwargs):return dict(kind='nvenc',codec='h264_nvenc',label='TEST software substitute',gpu=True,depth=8,preset='p5',input_options=[],filter_override=None,hardware_frames=False,reason='')
  def options(*args,**kwargs):return ['-c:v','libx264','-preset','ultrafast','-threads','2','-filter_threads','2','-qp','0','-fps_mode:v','passthrough']
  with patch.object(m,'resolve_encoder2618',side_effect=backend),patch.object(m,'prepare_gpu_pipeline2619'),\
       patch.object(m,'video_options',side_effect=options),patch.object(m,'gpu_analysis_options2620',side_effect=options):
   code=m.worker_main(job,event_file=True)
  events=[json.loads(line) for line in (self.w/'zdarzenia.jsonl').read_text().splitlines()]
  self.assertEqual(code,0,'\n'.join(e.get('text',e.get('message','')) for e in events[-30:]))
  output=Path(next(e['output'] for e in events if e['type']=='item_end' and e['status']=='done'))
  frames=530 if sample_start is None else 425
  self.assertEqual(next(e['frames'] for e in events if e['type']=='gpu_two_pass_complete'),frames)
  if sample_start is None:self.assertTrue(any(e['type']=='log' and 'Kontrola synchronizacji AV (końca)' in e['text'] for e in events))
  reference=source
  if sample_start is not None:
   reference=self.w/'single-pass-reference.mkv'
   subprocess.run([str(FF),'-v','error','-y','-i',str(source),'-ss',str(sample_start),'-t','17',
    '-map','0:v:0','-map','0:a:0','-c:v','libx264','-preset','ultrafast','-threads','2','-qp','0',
    '-fps_mode:v','passthrough','-c:a','pcm_s16le',str(reference)],check=True,timeout=30)
  def pictures(path):
   return subprocess.check_output([str(FF),'-v','error','-i',str(path),'-map','0:v:0','-fps_mode','passthrough','-pix_fmt','yuv420p','-f','rawvideo','-'])
  self.assertEqual(hashlib.sha256(pictures(reference)).digest(),hashlib.sha256(pictures(output)).digest())
  def markers(path):
   raw=subprocess.check_output([str(FF),'-v','error','-i',str(path),'-map','0:a:0','-ac','1','-ar','48000','-f','f32le','-'])
   samples=array.array('f');samples.frombytes(raw);points=[];on=False
   for i in range(0,len(samples),240):
    loud=max((abs(x) for x in samples[i:i+240]),default=0)>.02
    if loud and not on:points.append(i/48000)
    on=loud
   self.assertEqual(len(points),3 if sample_start is None else 2,points)
   raw=subprocess.check_output([str(FP),'-v','error','-select_streams','a:0','-read_intervals','%+#16',
    '-show_frames','-show_entries','frame=best_effort_timestamp_time','-of','json',str(path)],text=True)
   audio_start=float(json.loads(raw)['frames'][0]['best_effort_timestamp_time'])
   video_start=m.packet_start_time(str(FP),path,'0:v:0')
   return [p+audio_start-video_start for p in points]
  before,after=markers(reference),markers(output)
  for a,b in zip(before,after):self.assertAlmostEqual(a,b,delta=.04)
  TS_RESULTS.append(dict(video_delay=video_delay,audio_delay=audio_delay,sample_start=sample_start,source_markers_relative_video=before,
   output_markers_relative_video=after,max_marker_error=max(abs(a-b) for a,b in zip(before,after)),frames=frames,
   all_video_pixels_identical=True,normalization_enabled=True))
  if video_delay and sample_start is None:
   # Deliberately reproduce independent video zeroing; validation must reject
   # the old ~0.4 s shift rather than accepting the former 0.5 s allowance.
   bad=self.w/'bad.mkv'
   subprocess.run([str(FF),'-v','error','-y','-i',str(output),'-map','0:v','-map','0:a','-c','copy',
    '-bsf:v','setts=pts=PTS-STARTPTS:dts=DTS-STARTDTS','-avoid_negative_ts','disabled',str(bad)],check=True)
   with self.assertRaisesRegex(m.AVTimingReview2624,'Różnica znaczników A/V'):
    m.verify_av_sync(str(FP),source,bad,'0:a:0',tolerance=.08)

if __name__=='__main__':unittest.main(verbosity=2)
