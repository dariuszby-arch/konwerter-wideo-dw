"""Whole-movie planner and real FFmpeg orchestration without claiming a GPU test.

The software substitute is confined to tests; shipped code uses actual hardware
encoders. The integration checks the decoded pictures, not command strings alone.
"""
import copy,hashlib,importlib.util,json,subprocess,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from media_tools import FF,FP

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('two_pass',ROOT/'Konwerter_Wideo.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class TwoPass(unittest.TestCase):
    def setUp(self):
        self.old={k:getattr(m,k) for k in m.SETTINGS_KEYS}
        self.callback=m._emit_callback;self.duration=m._CURRENT_DURATION
        m.__dict__.update(copy.deepcopy(m.DEFAULTS));m._CANCEL_PATH=None
        m.TARGET_SIZE_MB=1;m.THREADS=2;m.PRESET='fast';m.FIRST_PASS_PRESET='veryfast'
    def tearDown(self):
        m.__dict__.update(self.old);m._VIDEO_BACKEND2618=None
        m._emit_callback=self.callback;m._CURRENT_DURATION=self.duration;m._GPU_PROGRESS2620=None;m._CANCEL_PATH=None
    def backend(self,kind):
        b=dict(kind=kind,codec='hevc_'+kind,gpu=True,depth=10,
               preset='p4' if kind=='nvenc' else 'fast',hardware_frames=False,
               label=kind,reason='',device='/dev/dri/renderD128')
        m._VIDEO_BACKEND2618=b;return b
    def test_analysis_is_constant_qp_not_vbr(self):
        for kind in ('qsv','nvenc','vaapi'):
            self.backend(kind);m.VIDEO_CODEC='libx265'
            args=m.gpu_analysis_options2620(500,[])
            self.assertNotIn('-b:v',args);self.assertNotIn('-passlogfile',args)
            self.assertIn('24',args)
            self.assertEqual(args[args.index('-c:v')+1],'hevc_'+kind)
    def test_complexity_allocation_conserves_budget_and_changes_distribution(self):
        parts=[dict(duration=10,bytes=x) for x in (1000,10000,100000)]
        allocated=m.gpu_allocate2620(parts,1000)
        self.assertLess(allocated[0]['bitrate'],allocated[1]['bitrate'])
        self.assertLess(allocated[1]['bitrate'],allocated[2]['bitrate'])
        self.assertAlmostEqual(sum(x['bitrate']*x['duration'] for x in allocated),30000,delta=30)
        self.assertTrue(all(350<=x['bitrate']<=3000 for x in allocated))
    def test_frame_partition_covers_every_frame_once(self):
        packets=[dict(pts=i*.04,duration=.04,size=100+i) for i in range(622)]
        parts=m.gpu_parts2620(packets,300)
        self.assertEqual([x['first_frame'] for x in parts],[0,250,500])
        self.assertEqual(parts[-1]['end_frame'],622)
        self.assertAlmostEqual(sum(x['duration'] for x in parts),24.88)
        self.assertEqual(sum(x['end_frame']-x['first_frame'] for x in parts),622)
    def test_progress_does_not_restart_at_each_part(self):
        events=[];m._emit_callback=events.append
        m._GPU_PROGRESS2620=dict(start=10,length=10,duration=25,started=m.time.monotonic())
        m.engine_event('progress',seconds=2,duration=25,fraction=.54,wall_seconds=1)
        self.assertEqual(events[-1]['seconds'],12);self.assertAlmostEqual(events[-1]['fraction'],.716)
    def test_cancel_is_not_an_encoder_error(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'cancel';path.touch();m._CANCEL_PATH=str(path)
            with self.assertRaises(m.ConversionCancelled):m.run_gpu_two_pass2620(str(FF),str(FP),[],[],{},'',100,path,Path(d),path,{},None)
    def test_real_picture_and_audio_pipeline(self):
        self.check_picture_and_audio_pipeline(False)
    def test_continuous_decode_preserves_time_dependent_filter_and_every_picture(self):
        self.check_picture_and_audio_pipeline(True)
    def test_delogo_lanczos_enable_preserves_all_frames_across_parts(self):
        self.check_picture_and_audio_pipeline(True,"delogo=x=10:y=10:w=20:h=20:enable='between(t,5,16)',scale=80:48:flags=lanczos")
    def test_crop_before_scale_uses_one_reader_and_preserves_every_picture(self):
        self.check_picture_and_audio_pipeline(True,'crop=128:80:16:8,scale=80:48:flags=lanczos',hybrid_crop=True)
    def test_crop_after_scale_keeps_resized_coordinates(self):
        self.check_picture_and_audio_pipeline(True,'scale=80:48:flags=lanczos,crop=64:40:8:4',hybrid_crop=True)
    def test_crop_and_delogo_keep_order_and_enable_across_parts(self):
        self.check_picture_and_audio_pipeline(True,"delogo=x=10:y=10:w=20:h=20:enable='between(t,5,16)',crop=128:80:16:8,scale=80:48:flags=lanczos",hybrid_crop=True)
    def check_picture_and_audio_pipeline(self,continuous,effect=None,hybrid_crop=False):
        with tempfile.TemporaryDirectory(prefix='GPU dwa przebiegi ą ') as d:
            w=Path(d);source=w/'oryginał.mkv';output=w/'wynik.mp4'
            subprocess.run([str(FF),'-v','error','-y','-f','lavfi','-i','testsrc2=s=160x96:r=25',
                '-f','lavfi','-i','sine=frequency=880:sample_rate=48000','-t','21.2',
                '-c:v','libx264','-preset','ultrafast','-crf','0','-c:a','pcm_s16le',str(source)],check=True)
            original_hash=hashlib.sha256(source.read_bytes()).hexdigest()
            m._CURRENT_DURATION=21.2;m.VIDEO_CODEC='libx264';m.VIDEO_FILTER='';m.NORMALIZE=0
            m.OUTPUT_FORMAT='mp4';m.MOVFLAGS='+faststart';m.AUDIO_CHANNELS=1
            plan=m.resolve_media_plan(str(FP),source,{k:getattr(m,k) for k in m.SETTINGS_KEYS})
            b=self.backend('nvenc');b.update(depth=8,input_options=[],filter_override=None if continuous else 'scale=160:96',hardware_frames=False)
            base=[str(FF),'-v','error','-y','-i',str(source),'-map','0:v:0']
            effect=effect or "eq=brightness='0.02*sin(t)':eval=frame"
            if hybrid_crop:b.update(hybrid_crop=True,filter_override=effect)
            if continuous:base+=['-vf',effect]
            events=[];m._emit_callback=events.append
            # Lossless software substitution proves the source-picture selection
            # and joins independently of lossy encoder quality or GPU hardware.
            def options(*args,**kwargs):
                return ['-c:v','libx264','-preset','ultrafast','-qp','0','-threads','2','-filter_threads','2','-fps_mode:v','passthrough']
            with patch.object(m,'video_options',side_effect=options),patch.object(m,'gpu_analysis_options2620',side_effect=options):
                m.run_gpu_two_pass2620(str(FF),str(FP),base,['-fps_mode:v','cfr'],plan,'',500,output,w,w/'log.txt',{'avg_frame_rate':'25/1','start_time':'0.000000'})
            self.assertTrue(any(x['type']=='gpu_two_pass_complete' and x['frames']==530 for x in events))
            self.assertEqual([(x['number'],x['total']) for x in events if x['type']=='pass'],[(1,2),(2,2)])
            def decoded(path,filters=''):
                command=[str(FF),'-v','error','-i',str(path),'-map','0:v:0']
                if filters:command+=['-vf',filters]
                return subprocess.check_output(command+['-f','rawvideo','-pix_fmt','yuv420p','-'])
            reference_filter=(effect+',format=nv12') if continuous else ''
            self.assertEqual(hashlib.sha256(decoded(source,reference_filter)).hexdigest(),hashlib.sha256(decoded(output)).hexdigest())
            self.assertEqual(original_hash,hashlib.sha256(source.read_bytes()).hexdigest())
            m.verify_media_output(str(FP),output,plan)
            stats=json.loads((w/'gpu-two-pass.json').read_text());self.assertEqual(len(stats['parts']),3)
            final_commands=[x['argv'] for x in events if x['type']=='command']
            self.assertEqual(final_commands[-1][final_commands[-1].index('-c:v')+1],'copy')
            self.assertFalse((w/'gpu-analysis.mkv').exists())
            if continuous:
                decoded_events=[e for e in events if e['type']=='gpu_stream_decode_complete']
                self.assertEqual(len(decoded_events),1);self.assertEqual(decoded_events[0]['frames'],530)
                decoders=[e for e in events if e['type']=='command' and e.get('role')=='second_pass_decoder']
                self.assertEqual(len(decoders),1)
                chunk_commands=[c for c in final_commands if 'pipe:0' in c]
                self.assertEqual(len(chunk_commands),3)
                self.assertTrue(all(str(source) not in c for c in chunk_commands))
            else:self.assertTrue(all(str(source) in c for c in final_commands))
    def test_decoder_early_end_does_not_create_missing_frames(self):
        import io
        with tempfile.TemporaryDirectory() as d:
            w=Path(d)
            cmd=[str(FF),'-v','error','-f','lavfi','-i','testsrc2=s=64x64:r=25','-frames:v','1',
                 '-pix_fmt','nv12','-f','rawvideo','-']
            decoder=m.GPUFrameStream2621(cmd,w,w/'log',64*64*3//2)
            try:
                with self.assertRaisesRegex(ValueError,'ostatnią klatką'):decoder.feed(2,io.BytesIO())
            finally:decoder.close()
            self.assertIsNotNone(decoder.proc.poll())


if __name__=='__main__':unittest.main(verbosity=2)
