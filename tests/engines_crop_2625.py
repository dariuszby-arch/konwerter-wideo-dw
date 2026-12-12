"""Exercise both bundled Linux pairs with actual files and two-pass CPU with the user's Crop."""
import importlib.util,json,subprocess,tempfile,sys
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('engine_test',repo/'Konwerter_Wideo.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
appdir=Path(sys.argv[1]).resolve();report=Path(sys.argv[2])
checks=[]
with tempfile.TemporaryDirectory() as tmp:
 w=Path(tmp);source=w/'logo_source.mp4'
 subprocess.run([str(appdir/'engines/8/ffmpeg'),'-v','error','-y','-f','lavfi','-i','testsrc2=s=1920x1080:r=25','-f','lavfi','-i','sine=sample_rate=48000',
  '-t','1.2','-map','0:v','-map','1:a','-c:v','libx264','-preset','ultrafast','-threads','2','-c:a','aac',str(source)],check=True)
 for major in ('5','8'):
  folder=w/major;folder.mkdir()
  settings=dict(m.DEFAULTS,FFMPEG_ENGINE='FFmpeg '+major,VIDEO_ENCODER=m.ENCODER_CPU,FFMPEG_PATH='',FFPROBE_PATH='',
   OUTPUT_DIR=str(folder/'out'),TEMP_DIR=str(folder),TARGET_SIZE_MB=.5,VIDEO_FILTER='scale=960:-2:flags=lanczos',
   PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',THREADS=2,FILTER_THREADS=2,NORMALIZE=0,AUDIO_MIX_FILTER='')
  job=folder/'job.json';job.write_text(json.dumps(dict(settings=settings,entries=[dict(path=str(source),filter='crop=w=1748:h=1080:x=26:y=0:keep_aspect=0:exact=0',enabled=True)],cancel_path=str(folder/'cancel'))))
  p=subprocess.run([str(appdir/'AppRun'),'--worker',str(job)],capture_output=True,text=True,timeout=90)
  assert p.returncode==0,p.stdout+p.stderr
  events=[json.loads(line) for line in p.stdout.splitlines()]
  passes=[(e['number'],e['total']) for e in events if e['type']=='pass'];assert passes==[(1,2),(2,2)],passes
  commands=[e['argv'] for e in events if e['type']=='command'];assert len(commands)==2
  assert all('/engines/'+major+'/ffmpeg' in c[0] for c in commands)
  assert all('crop=w=1748:h=1080:x=26:y=0:keep_aspect=0:exact=0' in c[c.index('-vf')+1] and ':flags=lanczos' in c[c.index('-vf')+1] for c in commands)
  output=Path(next(e['output'] for e in events if e['type']=='item_end' and e['status']=='done'));assert output.is_file()
  info=json.loads(subprocess.check_output([str(appdir/'engines'/major/'ffprobe'),'-v','error','-show_streams','-of','json',str(output)],text=True))
  video=next(s for s in info['streams'] if s['codec_type']=='video');assert video['width']==960 and video['height']==594 and int(video['nb_frames'])==30,video
  assert any(s['codec_type']=='audio' for s in info['streams'])
  checks.append(dict(engine=major,actual_worker=True,two_passes=True,identical_engine_for_passes=True,user_crop_and_lanczos=True,frames=30,audio=True))
report.write_text(json.dumps(dict(ok=True,checks=checks,physical_GPU_tested=False),indent=2));print(report.read_text())
