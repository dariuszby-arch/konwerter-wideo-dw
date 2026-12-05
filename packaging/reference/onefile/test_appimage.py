import importlib.util,json,os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('c',HERE/'src/Konwerter_Wideo_2_6_18_GPU.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
w=HERE/'qa/AppImage test ą';w.mkdir(exist_ok=True)
ff=HERE/'KonwerterWideo.AppDir/usr/tools/ffmpeg'
fp=ff.with_name('ffprobe')
srt=w/'napisy.srt';srt.write_text('1\n00:00:00,200 --> 00:00:01,000\nŻółć — test samodzielny\n',encoding='utf-8')
source=w/'Film źródłowy.mkv'
subprocess.run([str(ff),'-v','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=25','-f','lavfi','-i','sine=frequency=440:sample_rate=48000',
    '-i',str(srt),'-map','0:v','-map','1:a','-map','2:s','-t','1.2','-c:v','libx264','-preset','ultrafast','-c:a','aac','-c:s','srt','-metadata:s:a:0','language=pol','-metadata:s:s:0','language=pol',str(source)],check=True)
settings=dict(m.DEFAULTS,OUTPUT_DIR=str(w/'wyniki'),TEMP_DIR=str(w/'temp'),TARGET_SIZE_MB=0,VIDEO_CODEC='libx265',VIDEO_DEPTH='10-bit (HEVC)',
    PRESET='ultrafast',THREADS=2,OVERWRITE=1,FFMPEG_PATH='',FFPROBE_PATH='',OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='',
    TRACKS_JSON=json.dumps(dict(audio_mode='all',subtitles_mode='all_text',audio_copy=False)))
config=w/'job.json';config.write_text(json.dumps(dict(settings=settings,entries=[dict(path=str(source),enabled=True)],cancel_path=str(w/'cancel'))))
app=HERE.parent/'dist/Konwerter_Wideo_2_6_18_GPU_FIX2_MX23_x86_64_TEST.AppImage'
env=dict(os.environ,APPIMAGE_EXTRACT_AND_RUN='1',PATH='/usr/bin:/bin',XDG_CONFIG_HOME=str(w/'config'))
z=subprocess.run([str(app),'--worker',str(config)],env=env,capture_output=True,text=True,timeout=120)
(w/'events.jsonl').write_text(z.stdout);(w/'stderr.log').write_text(z.stderr)
assert z.returncode==0,z.stdout+z.stderr
events=[json.loads(line) for line in z.stdout.splitlines()]
output=Path(next(e['output'] for e in events if e['type']=='item_end' and e['status']=='done'))
streams=json.loads(subprocess.check_output([str(fp),'-v','error','-show_streams','-of','json',str(output)],text=True))['streams']
assert streams[0]['profile']=='Main 10' and streams[0]['pix_fmt']=='yuv420p10le'
assert {s['codec_type'] for s in streams}=={'video','audio','subtitle'}
subtitles=subprocess.check_output([str(ff),'-v','error','-i',str(output),'-map','0:s:0','-c:s','srt','-f','srt','-'],text=True)
assert 'Żółć — test samodzielny' in subtitles
commands=[e for e in events if e['type']=='command']
assert commands and all('appimage_extracted' in e['argv'][0] or '/tmp/' in e['argv'][0] for e in commands),commands
report=dict(ok=True,actual_AppImage=True,clean_PATH=True,HEVC_Main10=True,audio=True,Polish_SRT=True,unicode_paths=True,
    bundled_FFmpeg_commands=len(commands),physical_QSV_tested=False)
(HERE/'qa/appimage-smoke.json').write_text(json.dumps(report,indent=2));print(report)
