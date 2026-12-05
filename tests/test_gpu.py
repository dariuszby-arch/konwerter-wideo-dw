import copy,importlib.util,json,subprocess,sys,unittest
from pathlib import Path
from unittest.mock import patch
r=Path(__file__).resolve().parent.parent;script=r/'Konwerter_Wideo.py'
from media_tools import FF,FP
spec=importlib.util.spec_from_file_location('converter',script);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)


class EncoderTests(unittest.TestCase):
    def setUp(self):
        self.settings=copy.deepcopy(m.DEFAULTS);self.old={k:getattr(m,k) for k in m.SETTINGS_KEYS}
        m._VIDEO_BACKEND2618=None
    def tearDown(self):
        m.__dict__.update(self.old);m._VIDEO_BACKEND2618=None
    def set(self,**kwargs):
        self.settings.update(kwargs);m.__dict__.update(self.settings)
    def test_auto_fallback_and_explicit_failure(self):
        self.set(VIDEO_ENCODER=m.ENCODER_AUTO)
        with patch.object(m,'qsv_probe2618',return_value=(False,'driver unavailable')):
            backend=m.resolve_encoder2618(str(FF),{})
            self.assertFalse(backend['gpu']);self.assertIn('driver unavailable',backend['reason'])
            self.set(VIDEO_ENCODER=m.ENCODER_QSV)
            with self.assertRaisesRegex(ValueError,'driver unavailable'):m.resolve_encoder2618(str(FF),{})
    def test_main10_and_gpu_ratecontrol(self):
        for codec in ['libx264','libx265']:
            for size in [0,200]:
                self.set(VIDEO_ENCODER=m.ENCODER_QSV,VIDEO_CODEC=codec,TARGET_SIZE_MB=size,PRESET='ultrafast')
                with patch.object(m,'qsv_probe2618',return_value=(True,'')) as probe:
                    b=m.resolve_encoder2618(str(FF),{'pix_fmt':'yuv420p10le'})
                self.assertEqual(b['codec'],'h264_qsv' if codec=='libx264' else 'hevc_qsv')
                self.assertEqual(b['depth'],8 if codec=='libx264' else 10)
                self.assertEqual(b['preset'],'veryfast');m._VIDEO_BACKEND2618=b
                args=m.video_options(2,500,['-fps_mode:v','cfr'],False)
                for forbidden in ['-crf','-pass','-passlogfile','-x264-params','-x265-params']:
                    self.assertNotIn(forbidden,args)
                self.assertIn('-b:v' if size else '-global_quality:v',args)
                if codec=='libx265':self.assertIn('main10',args);self.assertIn('p010le',args)
    def test_cpu_keeps_two_pass(self):
        for codec in ['libx264','libx265']:
            self.set(VIDEO_ENCODER=m.ENCODER_CPU,VIDEO_CODEC=codec,TARGET_SIZE_MB=100)
            m._VIDEO_BACKEND2618=m.cpu_backend2618(8)
            args=m.video_options(1,500,[],True)
            self.assertIn('-pass' if codec=='libx264' else '-x265-params',args)
            self.assertIn('_2pass_',m.output_suffix(self.settings))
    def test_lossless_auto_stays_cpu(self):
        self.set(TARGET_SIZE_MB=0,CRF=0)
        with patch.object(m,'qsv_probe2618',side_effect=AssertionError('must not probe')):
            self.assertFalse(m.resolve_encoder2618(str(FF),{})['gpu'])
    def test_legacy_profiles_gain_defaults(self):
        profile=m.profile_settings({'VIDEO_CODEC':'libx265','TARGET_SIZE_MB':200})
        self.assertEqual(profile['VIDEO_ENCODER'],m.ENCODER_AUTO)
        self.assertEqual(profile['VIDEO_DEPTH'],m.DEPTH_SOURCE)
        self.assertIn('_Auto_GPU_CPU_',m.output_suffix(dict(m.DEFAULTS,**profile)))
    def test_reject_h264_ten_bit(self):
        self.set(VIDEO_CODEC='libx264',VIDEO_DEPTH='10-bit (HEVC)')
        with self.assertRaisesRegex(ValueError,'10-bit'):m.validate()


if __name__=='__main__':unittest.main(verbosity=2)
