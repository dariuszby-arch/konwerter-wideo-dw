"""Actual delivered runtime: size mode, explicit two-pass CPU fallback, no GPU."""
import importlib.util,json,os,subprocess,sys,tempfile
from pathlib import Path
from media_tools import FF,FP
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('converter',ROOT/'Konwerter_Wideo.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
app,report,baseline=map(lambda x:Path(x).resolve(),sys.argv[1:])
with tempfile.TemporaryDirectory(prefix='Konwerter 2PASS ą ') as d:
 w=Path(d);source=w/'film.mkv';srt=w/'napisy.srt'
 srt.write_text('1\n00:00:00,200 --> 00:00:01,000\nŻółć — test dwóch przebiegów\n',encoding='utf-8')
 subprocess.run([str(FF),'-v','error','-y','-f','lavfi','-i','testsrc2=s=160x96:r=25','-f','lavfi','-i',
  'sine=frequency=440:sample_rate=48000','-i',str(srt),'-map','0:v','-map','1:a','-map','2:s','-t','1.2',
  '-c:v','libx264','-preset','ultrafast','-c:a','pcm_s16le','-c:s','srt','-color_primaries','bt709',
  '-color_trc','bt709','-colorspace','bt709','-color_range','tv',str(source)],check=True)
 settings=dict(m.DEFAULTS,OUTPUT_DIR=str(w/'out'),TEMP_DIR=str(w/'temp'),TARGET_SIZE_MB=.1,
  VIDEO_CODEC='libx265',VIDEO_DEPTH='10-bit (HEVC)',VIDEO_FILTER='scale=160:-2',PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',
  THREADS=2,OVERWRITE=1,NORMALIZE=0,AUDIO_MIX_FILTER='',FFMPEG_PATH='',FFPROBE_PATH='',OUTPUT_FORMAT='mp4',
  OUTPUT_EXTENSION='mp4',MOVFLAGS='+faststart',TRACKS_JSON=json.dumps(dict(audio_mode='all',subtitles_mode='all_text',audio_copy=False)))
 job=w/'job.json';job.write_text(json.dumps(dict(settings=settings,entries=[dict(path=str(source),enabled=True)],cancel_path=str(w/'cancel'))))
 env=dict(os.environ,APPIMAGE_EXTRACT_AND_RUN='1',PATH='/usr/bin:/bin',XDG_CONFIG_HOME=str(w/'config'))
 result=subprocess.run([str(app),'--worker',str(job)],env=env,capture_output=True,text=True,timeout=180)
 assert result.returncode==0,result.stdout+result.stderr
 events=[json.loads(line) for line in result.stdout.splitlines()]
 assert [(e['number'],e['total']) for e in events if e['type']=='pass']==[(1,2),(2,2)]
 assert not any(e.get('fallback') for e in events if e['type']=='pass')
 assert all(not e['gpu'] for e in events if e['type']=='encoder')
 output=Path(next(e['output'] for e in events if e['type']=='item_end' and e['status']=='done'))
 info=json.loads(subprocess.check_output([str(FP),'-v','error','-show_streams','-of','json',str(output)],text=True))
 video=next(x for x in info['streams'] if x['codec_type']=='video')
 assert video['profile']=='Main 10' and video['pix_fmt']=='yuv420p10le' and video['codec_tag_string']=='hvc1'
 assert video['color_space']=='bt709'
 assert {x['codec_type'] for x in info['streams']}=={'audio','video','subtitle'}
 assert len(m.gpu_packet_stats2620(str(FP),output))==30
 text=subprocess.check_output([str(FF),'-v','error','-i',str(output),'-map','0:s:0','-c:s','srt','-f','srt','-'],text=True)
 assert 'Żółć — test dwóch przebiegów' in text
 commands=[e['argv'] for e in events if e['type']=='command']
 assert all('appimage_extracted' in c[0] or '/tmp/' in c[0] for c in commands)
 old_settings=dict(settings,OUTPUT_DIR=str(w/'baseline-out'))
 job.write_text(json.dumps(dict(settings=old_settings,entries=[dict(path=str(source),enabled=True)],cancel_path=str(w/'cancel'))))
 previous=subprocess.run([str(baseline),'--worker',str(job)],env=env,capture_output=True,text=True,timeout=180)
 assert previous.returncode==0,previous.stdout+previous.stderr
 old_events=[json.loads(line) for line in previous.stdout.splitlines()]
 old_output=next(e['output'] for e in old_events if e['type']=='item_end' and e['status']=='done')
 old_info=json.loads(subprocess.check_output([str(FP),'-v','error','-show_streams','-of','json',old_output],text=True))
 old_video=next(x for x in old_info['streams'] if x['codec_type']=='video')
 color_keys=('color_space','color_primaries','color_transfer','color_range')
 assert {k:video.get(k) for k in color_keys}=={k:old_video.get(k) for k in color_keys}
 result=dict(ok=True,actual_AppImage=True,two_complete_passes=True,CPU_fallback=True,physical_GPU_tested=False,
  frames=30,Main10_hvc1=True,BT709_matrix=True,colour_metadata_matches_2619=True,
  colour_metadata={k:video.get(k) for k in color_keys},audio=True,Polish_SRT=True,clean_PATH=True,GUI_executed=False)
 report.write_text(json.dumps(result,indent=2));print(json.dumps(result))
