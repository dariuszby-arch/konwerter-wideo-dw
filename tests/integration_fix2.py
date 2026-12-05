import array,hashlib,importlib.util,json,subprocess,sys,unittest
from pathlib import Path
from unittest.mock import patch
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
APP=WORK/'Konwerter_Wideo.py'
spec=importlib.util.spec_from_file_location('c',APP);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
from media_tools import FF,FP
QA=HERE/'work/downmix'

class Options(unittest.TestCase):
    def setUp(self):self.old={k:getattr(m,k) for k in m.SETTINGS_KEYS};m.__dict__.update(dict(m.DEFAULTS,TARGET_SIZE_MB=0,CRF=25));m._VIDEO_BACKEND2618=None
    def tearDown(self):m.__dict__.update(self.old);m._VIDEO_BACKEND2618=None
    def test_selected_ac3_only(self):
        plan={'audio_copy':False,'audio':[{'index':1,'codec_name':'ac3'},{'index':2,'codec_name':'aac'}]}
        self.assertEqual(m.stable_audio_input_options(plan,'dynaudnorm'),['-reinit_filter:1','0'])
        self.assertEqual(m.stable_audio_input_options(dict(plan,audio_copy=True),'dynaudnorm'),[])
        self.assertEqual(m.stable_audio_input_options(plan,''),[])
    def test_old_ffmpeg_explicit_cqp(self):
        with patch.object(m,'qsv_probe2618',side_effect=[(True,'Using the constant quantization parameter (CQP) by default.'),
                (True,'Using the constant quantization parameter (CQP) ratecontrol method\nQPI: 20; QPP: 25; QPB: 32')]) as probe:
            backend=m.resolve_encoder2618(str(FF),{})
        self.assertTrue(backend['gpu']);self.assertEqual(backend['quality_mode'],'CQP')
        self.assertEqual(probe.call_args_list[1].kwargs,{'quality_mode':'CQP'})
        m._VIDEO_BACKEND2618=backend
        args=m.video_options(2,0,[],False);self.assertEqual(args[args.index('-q:v')+1],str(m.CRF));self.assertNotIn('-global_quality:v',args)
    def test_confirmed_icq(self):
        with patch.object(m,'qsv_probe2618',return_value=(True,'RateControlMethod: ICQ; ICQQuality: 26')):
            self.assertEqual(m.resolve_encoder2618(str(FF),{})['quality_mode'],'ICQ')
    def test_cqp_failure_does_not_claim_quality(self):
        with patch.object(m,'qsv_probe2618',side_effect=[(True,'CQP by default'),(True,'CQP by default')]):
            self.assertFalse(m.resolve_encoder2618(str(FF),{})['gpu'])
    def test_explicit_qsv_error(self):
        m.VIDEO_ENCODER=m.ENCODER_QSV
        with patch.object(m,'qsv_probe2618',side_effect=[(True,'CQP by default'),(False,'GPU rejected quality')]):
            with self.assertRaisesRegex(ValueError,'jakości'):m.resolve_encoder2618(str(FF),{})

def packets(path):
    return json.loads(subprocess.check_output([str(FP),'-v','error','-select_streams','v:0','-show_packets','-show_data_hash','sha256',
        '-show_entries','packet=pts_time,duration_time,data_hash','-of','json',str(path)]))['packets']

if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Options));assert result.wasSuccessful()
    source=QA/'source.mkv';candidate=QA/'before.mkv';fixed=QA/'repaired.mkv';fixed.unlink(missing_ok=True)
    before={str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in (source,candidate)}
    filt=m.DEFAULTS['AUDIO_MIX_FILTER']+','+m.DEFAULTS['AUDIO_NORMALIZE_FILTER']
    m.repair_finished_audio(str(FF),str(FP),source,candidate,fixed,1,filt)
    assert packets(candidate)==packets(fixed),'Video packets changed'
    audio=m.stream_timing(str(FP),fixed,'0:a:0');assert abs(audio['start'])<.05,audio
    assert all(hashlib.sha256(Path(p).read_bytes()).hexdigest()==sha for p,sha in before.items())
    try:m.repair_finished_audio(str(FF),str(FP),source,candidate,fixed,1,filt)
    except ValueError as exc:assert 'już istnieje' in str(exc)
    else:raise AssertionError('Existing file overwritten')
    job=QA/'worker-job.json';settings=dict(m.DEFAULTS,FFMPEG_PATH=str(FF),FFPROBE_PATH=str(FP),OUTPUT_DIR=str(QA/'worker-out'),
        TEMP_DIR=str(QA/'temp'),TARGET_SIZE_MB=0,PRESET='ultrafast',THREADS=2,OVERWRITE=1,OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='',
        TRACKS_JSON=json.dumps({'audio_mode':'all','subtitles_mode':'all_text','audio_copy':False}))
    job.write_text(json.dumps({'settings':settings,'entries':[{'path':str(source),'enabled':True}],'cancel_path':str(QA/'cancel')}))
    z=subprocess.run([sys.executable,str(APP),'--worker',str(job)],capture_output=True,text=True,timeout=60)
    (QA/'worker-events.jsonl').write_text(z.stdout);assert z.returncode==0,z.stdout+z.stderr
    events=[json.loads(line) for line in z.stdout.splitlines()]
    output=next(e['output'] for e in events if e['type']=='item_end' and e['status']=='done')
    audio=m.stream_timing(str(FP),output,'0:a:0');assert abs(audio['start'])<.05,audio
    command=next(e['argv'] for e in events if e['type']=='command');assert command.index('-reinit_filter:1')<command.index('-i'),command
    report={'ok':True,'unit_tests':result.testsRun,'repaired_video_packets_unchanged':True,'originals_unchanged':True,
        'overwrite_prevented':True,'real_worker_ac3_preserves_start':True,'repair_audio_start':audio['start'],'physical_QSV_tested':False}
    (HERE/'work/fix2-tests.json').write_text(json.dumps(report,indent=2));print(report)
