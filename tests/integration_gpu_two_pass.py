"""Exercise real worker/planner/mux with a software encoder substitute.
This verifies orchestration, not QSV/NVENC/VAAPI hardware or their picture quality.
"""
import copy,hashlib,importlib.util,json,subprocess,tempfile
from pathlib import Path
from unittest.mock import patch
from media_tools import FF,FP
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('converter_two_pass',ROOT/'Konwerter_Wideo.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
report={'physical_GPU_tested':False,'software_encoder_substitution':True,'checks':[]}
(ROOT/'reports/gpu-two-pass-integration.json').unlink(missing_ok=True)
work=ROOT/'tests/work/gpu-two-pass';work.mkdir(parents=True,exist_ok=True)
source=work/'źródło 21s.mkv';srt=work/'dialog.srt'
srt.write_text('1\n00:00:00,500 --> 00:00:01,500\nŻółć — przed cięciem\n\n2\n00:00:13,000 --> 00:00:14,000\nGłos po cięciu\n',encoding='utf-8')
subprocess.run([str(FF),'-v','error','-y','-f','lavfi','-i','testsrc2=s=160x96:r=25',
 '-f','lavfi','-i','sine=frequency=880:sample_rate=48000','-i',str(srt),'-map','0:v','-map','1:a','-map','2:s',
 '-t','21.2','-c:v','libx264','-preset','ultrafast','-c:a','pcm_s16le','-c:s','srt',str(source)],check=True)
source_hash=hashlib.sha256(source.read_bytes()).hexdigest()
base_settings=dict(m.DEFAULTS,FFMPEG_PATH=str(FF),FFPROBE_PATH=str(FP),OVERWRITE=1,VIDEO_ENCODER=m.ENCODER_NVENC,
 VIDEO_CODEC='libx265',VIDEO_DEPTH='10-bit (HEVC)',VIDEO_FILTER='scale=160:-2',TARGET_SIZE_MB=.5,
 PRESET='fast',FIRST_PASS_PRESET='fast',THREADS=2,NORMALIZE=0,AUDIO_MIX_FILTER='',AUDIO_CHANNELS=1,
 TRACKS_JSON=json.dumps(dict(audio_mode='all',subtitles_mode='all_text',audio_copy=False)))
original_options=m.video_options
def backend(*args,**kwargs):
 return dict(kind='nvenc',codec='hevc_nvenc',gpu=True,depth=10,preset='p4',label='TEST software substitute',reason='',input_options=[],hardware_frames=False,filter_override=None)
def pipeline(*args,**kwargs):pass
def software_options(number,bitrate,sync,two_pass=True):
 if not m._VIDEO_BACKEND2618['gpu']:return original_options(number,bitrate,sync,two_pass)
 return ['-c:v','libx265','-preset','fast','-threads','2','-filter_threads','2','-x265-params','pools=2:frame-threads=2',
         '-pix_fmt','yuv420p10le','-profile:v','main10','-b:v',f'{bitrate}k',*sync]
def analysis_options(bitrate,sync):
 args=m.remove_options2620(software_options(1,bitrate,sync,False),{'-b:v'})
 args[args.index('-x265-params')+1]+=':qp=24'
 return args
for name,override,entry,frames in [
 ('main10_mp4',{},dict(path=str(source)),530),
 ('edit_main10_mkv',dict(OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='',VIDEO_ENCODER=m.ENCODER_AUTO),
  dict(path=str(source),ts_repair=m.normalise_ts_repair(dict(enabled=True,kind='edit26',mode='cut',source=m.ts_signature(source),
       cuts=[dict(start=2.,end=2.4,enabled=True),dict(start=11.,end=12.,enabled=True)]))),495),
 ('sample',dict(TEST_MODE=1,TEST_START='3',TEST_DURATION='11'),dict(path=str(source)),275),
]:
 folder=work/name;folder.mkdir(exist_ok=True)
 settings=dict(base_settings,OUTPUT_DIR=str(folder/'out'),TEMP_DIR=str(folder),**override)
 job=folder/'job.json';job.write_text(json.dumps(dict(settings=settings,entries=[dict(entry,enabled=True)],cancel_path=str(folder/'cancel'))))
 with patch.object(m,'resolve_encoder2618',side_effect=backend),patch.object(m,'prepare_gpu_pipeline2619',side_effect=pipeline),\
      patch.object(m,'video_options',side_effect=software_options),patch.object(m,'gpu_analysis_options2620',side_effect=analysis_options):
  code=m.worker_main(job,event_file=True)
 events=[json.loads(line) for line in (folder/'zdarzenia.jsonl').read_text().splitlines()]
 assert code==0,(name,events[-15:])
 if name=='edit_main10_mkv':
  assert not any(e['type']=='gpu_two_pass_complete' for e in events)
  assert any(e['type']=='encoder' and not e['gpu'] and 'VFR' in e['reason'] for e in events)
  result={'frames':495,'parts':0}
 else:result=next(e for e in events if e['type']=='gpu_two_pass_complete')
 assert result['frames']==frames,(name,result)
 assert [(e['number'],e['total']) for e in events if e['type']=='pass']==[(1,2),(2,2)]
 output=Path(next(e['output'] for e in events if e['type']=='item_end' and e['status']=='done'))
 data=json.loads(subprocess.check_output([str(FP),'-v','error','-show_streams','-of','json',str(output)],text=True))
 video=next(s for s in data['streams'] if s['codec_type']=='video')
 actual_packets=m.gpu_packet_stats2620(str(FP),output);assert len(actual_packets)==frames
 assert video['pix_fmt']=='yuv420p10le' and video['profile']=='Main 10',video
 if settings['OUTPUT_FORMAT']=='mp4':assert video['codec_tag_string']=='hvc1'
 assert {s['codec_type'] for s in data['streams']}=={'video','audio','subtitle'}
 subtext=subprocess.check_output([str(FF),'-v','error','-i',str(output),'-map','0:s:0','-c:s','srt','-f','srt','-'],text=True)
 assert 'Głos po cięciu' in subtext if name!='sample' else True
 assert hashlib.sha256(source.read_bytes()).hexdigest()==source_hash
 assert not list(folder.glob('detektywi.*')),'Private analysis/segment workspace not cleaned'
 report['checks'].append(dict(name=name,frames=frames,parts=result['parts'],Main10=True,audio=True,subtitles=True,
  output_MB=output.stat().st_size/1e6,selected_full_movie_target_MB=.5,sample=name=='sample',
  CPU_two_pass_for_exact_edit=name=='edit_main10_mkv',original_unchanged=True,temporary_files_cleaned=True))
# A manual GPU failure must preserve a completed result, and Auto must restart
# the complete movie as CPU two-pass rather than a silent one-pass hardware job.
folder=work/'main10_mp4';job=folder/'job.json'
prior=next((folder/'out').glob('*.mp4'));prior_hash=hashlib.sha256(prior.read_bytes()).hexdigest()
with patch.object(m,'resolve_encoder2618',side_effect=backend),patch.object(m,'prepare_gpu_pipeline2619',side_effect=pipeline),\
     patch.object(m,'run_gpu_two_pass2620',side_effect=ValueError('TEST: driver rejected CQP analysis')):
 code=m.worker_main(job,event_file=True)
assert code!=0 and hashlib.sha256(prior.read_bytes()).hexdigest()==prior_hash
report['checks'].append(dict(name='manual_GPU_failure_preserves_existing_output',ok=True))
folder=work/'auto_failure';folder.mkdir(exist_ok=True)
settings=dict(base_settings,VIDEO_ENCODER=m.ENCODER_AUTO,OUTPUT_DIR=str(folder/'out'),TEMP_DIR=str(folder))
job=folder/'job.json';job.write_text(json.dumps(dict(settings=settings,entries=[dict(path=str(source),enabled=True)],cancel_path=str(folder/'cancel'))))
def failover(*args,**kwargs):
 return m.cpu_backend2618(10,'TEST: driver rejected GPU analysis') if kwargs.get('excluded') else backend()
with patch.object(m,'resolve_encoder2618',side_effect=failover),patch.object(m,'prepare_gpu_pipeline2619',side_effect=pipeline),\
     patch.object(m,'run_gpu_two_pass2620',side_effect=ValueError('TEST: driver rejected CQP analysis')):
 code=m.worker_main(job,event_file=True)
events=[json.loads(line) for line in (folder/'zdarzenia.jsonl').read_text().splitlines()]
assert code==0,events[-15:]
assert [(e['number'],e['total']) for e in events if e['type']=='pass']==[(1,2),(2,2)]
assert any(e['type']=='encoder' and not e['gpu'] for e in events)
report['checks'].append(dict(name='auto_GPU_failure_restarts_complete_CPU_two_pass',ok=True))
(ROOT/'reports/gpu-two-pass-integration.json').write_text(json.dumps(report,indent=2))
print(json.dumps(report,indent=2))
