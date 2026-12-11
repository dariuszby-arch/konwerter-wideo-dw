"""Compare prefix replay with continuous decoding, using software substitutes.

Timing is diagnostic only; this does not measure a hardware video encoder.
Decoded pixel hashes and source decode-job counts are the regression checks.
"""
import contextlib,hashlib,importlib.util,io,json,subprocess,time
from pathlib import Path
from unittest.mock import patch
from media_tools import FF,FP
ROOT=Path(__file__).resolve().parents[1];work=ROOT/'tests/work/stream-benchmark';work.mkdir(parents=True,exist_ok=True)
old_source=work/'baseline.py'
old_source.write_bytes(subprocess.check_output(['git','show','cea730e8edb7eaf1ce20fea869dd4132a44cce75:Konwerter_Wideo.py'],cwd=ROOT))
source=work/'film.mkv'
subprocess.run([str(FF),'-v','error','-y','-f','lavfi','-i','testsrc2=s=320x180:r=25','-t','90',
 '-c:v','libx264','-preset','ultrafast','-qp','0',str(source)],check=True)
report={'physical_GPU_tested':False,'software_encoder_substitution':True,'duration_seconds':90,'frames':2250,'runs':[]}
for name,path in [('2.6.20',old_source),('2.6.21',ROOT/'Konwerter_Wideo.py')]:
 spec=importlib.util.spec_from_file_location('benchmark_'+name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
 m.__dict__.update(dict(m.DEFAULTS,TARGET_SIZE_MB=1,VIDEO_CODEC='libx264',VIDEO_FPS_MODE='cfr',THREADS=2,
   OUTPUT_FORMAT='matroska',MOVFLAGS='',TRACKS_JSON=json.dumps(dict(audio_mode='none',subtitles_mode='none'))))
 m._CURRENT_DURATION=90
 m._VIDEO_BACKEND2618=dict(kind='nvenc',codec='h264_nvenc',gpu=True,depth=8,preset='p4',label='TEST software substitute',reason='',input_options=[],hardware_frames=False,filter_override=None)
 plan=m.resolve_media_plan(str(FP),source,{k:getattr(m,k) for k in m.SETTINGS_KEYS})
 run=work/name;run.mkdir(exist_ok=True);output=run/'result.mkv'
 base=[str(FF),'-v','error','-y','-i',str(source),'-map','0:v:0','-vf','hqdn3d=4:3:6:4.5']
 events=[];clock={}
 def event(e):
  events.append(e)
  if e['type']=='pass' and e['number']==2:clock['start']=time.monotonic()
  if e['type']=='gpu_two_pass_complete':clock['end']=time.monotonic()
 m._emit_callback=event
 def options(*args,**kwargs):
  return ['-c:v','libx264','-preset','ultrafast','-qp','0','-threads','2','-filter_threads','2','-fps_mode:v','passthrough']
 with patch.object(m,'video_options',side_effect=options),patch.object(m,'gpu_analysis_options2620',side_effect=options),contextlib.redirect_stdout(io.StringIO()):
  m.run_gpu_two_pass2620(str(FF),str(FP),base,[],plan,'',1000,output,run,run/'log.txt',{'avg_frame_rate':'25/1','start_time':'0.000000'})
 commands=[e['argv'] for e in events if e['type']=='command']
 reads=[c for c in commands if str(source) in c and c[c.index('-c:v')+1]!='copy']
 # Exclude the full-movie analysis job; all other source video jobs are pass 2.
 source_jobs=len(reads)-1
 digest=subprocess.check_output([str(FF),'-v','error','-i',str(output),'-map','0:v:0','-pix_fmt','yuv420p',
  '-c:v','rawvideo','-f','hash','-hash','sha256','-'],text=True).strip()
 report['runs'].append(dict(version=name,second_pass_seconds=round(clock['end']-clock['start'],3),source_video_decode_jobs=source_jobs,decoded_pixel_hash=digest))
assert report['runs'][0]['decoded_pixel_hash']==report['runs'][1]['decoded_pixel_hash']
assert [x['source_video_decode_jobs'] for x in report['runs']]==[9,1]
report['all_pixels_identical']=True
(ROOT/'reports/gpu-stream-benchmark.json').write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
