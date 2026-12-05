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


if __name__=='__main__':unittest.main(verbosity=2)
