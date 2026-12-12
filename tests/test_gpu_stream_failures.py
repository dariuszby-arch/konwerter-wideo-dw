"""Real process/pipe lifetime tests; no physical GPU is claimed here."""
import copy,hashlib,importlib.util,io,json,sys,tempfile,threading,unittest
from pathlib import Path
from unittest.mock import patch
from media_tools import FF,FP
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('stream_failures',ROOT/'Konwerter_Wideo.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class StreamFailures(unittest.TestCase):
    def setUp(self):
        self.settings={k:getattr(m,k) for k in m.SETTINGS_KEYS}
        self.callback=m._emit_callback;m.__dict__.update(copy.deepcopy(m.DEFAULTS));m._CANCEL_PATH=None
        self.tmp=tempfile.TemporaryDirectory(prefix='Potok ą ');self.w=Path(self.tmp.name)
    def tearDown(self):
        m.__dict__.update(self.settings);m._CANCEL_PATH=None;m._VIDEO_BACKEND2618=None
        m._GPU_PROGRESS2620=None;m._emit_callback=self.callback;self.tmp.cleanup()
    def decoder(self,command=None):
        return m.GPUFrameStream2621(command or [str(FF),'-v','error','-f','lavfi','-i','testsrc2=s=64x64:r=25',
            '-pix_fmt','nv12','-threads:v','1','-f','rawvideo','-'],self.w,self.w/'decoder.log',6144)
    def encoder(self,codec='libx264'):
        return [str(FF),'-v','error','-nostdin','-f','rawvideo','-pixel_format','nv12','-video_size','64x64',
            '-framerate','25','-i','pipe:0','-c:v',codec,'-threads','1','-f','null','-']
    def assert_closed(self,decoder):
        self.assertIsNotNone(decoder.proc.poll());self.assertFalse(decoder.reader.is_alive())
        self.assertFalse(decoder.watcher.is_alive())
    def test_cancel_during_binary_transfer_stops_both_jobs(self):
        for repeat in range(3):
            cancel=self.w/f'cancel-{repeat}';m._CANCEL_PATH=str(cancel);decoder=self.decoder()
            started=[]
            def event(e):
                if e['type']=='command':started.append(e)
            m._emit_callback=event
            def feed(target):
                decoder.feed(20,target);cancel.touch();decoder.feed(100000,target)
            try:
                with self.assertRaises(m.ConversionCancelled):
                    m.run_ffmpeg(self.encoder(),self.w/'encoder.log',self.w,frame_input=feed)
            finally:decoder.close()
            self.assert_closed(decoder);self.assertEqual(len(started),1)
    def test_encoder_failure_breaks_pipe_without_hanging_decoder(self):
        decoder=self.decoder()
        try:
            with self.assertRaises((ValueError,OSError)):
                m.run_ffmpeg(self.encoder('TEST_missing_encoder'),self.w/'encoder.log',self.w,
                    frame_input=lambda target:decoder.feed(100000,target))
        finally:decoder.close()
        self.assert_closed(decoder)
    def test_decoder_nonzero_exit_after_last_complete_frame_is_rejected(self):
        command=[sys.executable,'-c',"import sys;sys.stdout.buffer.write(bytes(6144));sys.stdout.buffer.flush();sys.exit(7)"]
        decoder=self.decoder(command)
        try:
            decoder.feed(1,io.BytesIO())
            with self.assertRaisesRegex(ValueError,'ciągłego odczytu'):decoder.finish(1)
        finally:decoder.close()
        self.assert_closed(decoder)
    def test_p010_preserves_low_bits_sar_and_colour_across_parts(self):
        self.check_p010()
    def test_p010_crop_preserves_low_bits_sar_colour_and_frames(self):
        self.check_p010('crop=w=80:h=48:x=8:y=8:keep_aspect=0:exact=0')
    def check_p010(self,crop=''):
        source=self.w/'source.mkv';output=self.w/'output.mkv'
        m.preview_command([str(FF),'-v','error','-y','-f','lavfi','-i',
            "nullsrc=s=96x64:r=25,format=yuv420p10le,geq=lum='mod(X+Y+N,1024)':cb=512:cr=512",
            '-t','12','-vf','setsar=4/3,setparams=range=limited:color_primaries=bt709:color_trc=bt709:colorspace=bt709','-c:v','ffv1','-color_range','tv','-colorspace','bt709',
            '-color_primaries','bt709','-color_trc','bt709',str(source)])
        m.TARGET_SIZE_MB=1;m._CURRENT_DURATION=12;m.VIDEO_CODEC='libx265';m.THREADS=2
        m.OUTPUT_FORMAT='matroska';m.MOVFLAGS='';m.TRACKS_JSON=json.dumps(dict(audio_mode='none',subtitles_mode='none'))
        m._VIDEO_BACKEND2618=dict(kind='nvenc',codec='hevc_nvenc',gpu=True,depth=10,preset='p4',
            label='Software test substitute',reason='',hardware_frames=False,input_options=[],filter_override=None)
        plan=m.resolve_media_plan(str(FP),source,{k:getattr(m,k) for k in m.SETTINGS_KEYS})
        base=[str(FF),'-v','error','-y','-i',str(source),'-map','0:v:0']
        if crop:
            base+=['-vf',crop]
            m._VIDEO_BACKEND2618.update(filter_override=crop,hybrid_crop=True)
        def lossless(*args,**kwargs):
            # The software H.264 High 4:4:4 lossless test codec accepts 10-bit
            # input and generic colour flags. This does not claim GPU H.264 10-bit.
            # HEVC Main10 itself is covered by the worker integration scenarios.
            return ['-c:v','libx264','-preset','ultrafast','-threads','2','-filter_threads','2',
                '-qp','0','-pix_fmt','yuv420p10le',
                '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv']
        events=[];m._emit_callback=events.append
        with patch.object(m,'video_options',side_effect=lossless),patch.object(m,'gpu_analysis_options2620',side_effect=lossless):
            m.run_gpu_two_pass2620(str(FF),str(FP),base,[],plan,'',500,output,self.w,self.w/'job.log',{'avg_frame_rate':'25/1'})
        def pixels(path,filters=''):
            import subprocess
            command=[str(FF),'-v','error','-i',str(path),'-map','0:v']
            if filters:command+=['-vf',filters]
            return subprocess.check_output(command+['-pix_fmt','yuv420p10le','-f','rawvideo','-'])
        before=pixels(source,crop);after=pixels(output)
        self.assertEqual(hashlib.sha256(before).digest(),hashlib.sha256(after).digest())
        self.assertTrue(any(int.from_bytes(before[i:i+2],'little')%4 for i in range(0,96*64*2,2)))
        info=m.gpu_stream_info2621(str(FP),output)
        self.assertEqual(info['sample_aspect_ratio'],'4:3')
        for key in ('color_space','color_primaries','color_transfer'):self.assertEqual(info[key],'bt709')
        self.assertEqual(info['color_range'],'tv')
        self.assertEqual(next(e['frames'] for e in events if e['type']=='gpu_stream_decode_complete'),300)


if __name__=='__main__':unittest.main(verbosity=2)
