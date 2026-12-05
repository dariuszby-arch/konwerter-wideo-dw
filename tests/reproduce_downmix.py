"""Reproduce AC-3 downmix metadata changes inside a buffered normalization window."""
import array,hashlib,json,math,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
from media_tools import FF,FP
QA=HERE/'work/downmix';QA.mkdir(parents=True,exist_ok=True)
def run(args):
    z=subprocess.run([str(FF),'-hide_banner','-nostdin','-v','info','-y',*map(str,args)],capture_output=True,timeout=60)
    if z.returncode:raise RuntimeError(z.stderr.decode(errors='replace'))
    return z
def probe(path):
    return json.loads(subprocess.check_output([str(FP),'-v','error','-show_streams','-of','json',str(path)]))
if __name__=='__main__':
    # Six channels, distinct pulses before and after the metadata change.
    expression='0.1*sin(2*PI*440*t)+if(between(t,0.45,0.55)+between(t,2.95,3.05)+between(t,5.45,5.55),0.6*sin(2*PI*990*t),0)'
    run(['-f','lavfi','-i',"aevalsrc='"+('|'.join([expression]*6))+"':s=48000:d=8:channel_layout=5.1(side)",
         '-c:a','pcm_s16le',QA/'reference.wav'])
    for name,start,frames,mix in [('first',0,52,'0.5946035575'),('second',1.664,198,'0.7071067812')]:
        run(['-ss',str(start),'-i',QA/'reference.wav','-frames:a',str(frames),'-c:a','ac3','-b:a','384k','-center_mixlev',mix,QA/(name+'.ac3')])
    (QA/'changing.ac3').write_bytes((QA/'first.ac3').read_bytes()+(QA/'second.ac3').read_bytes())
    run(['-f','lavfi','-i','testsrc2=size=320x180:rate=24000/1001','-i',QA/'changing.ac3','-map','0:v','-map','1:a','-t','8',
         '-c:v','libx264','-preset','ultrafast','-c:a','copy',QA/'source.mkv'])
    filt='aresample=ochl=stereo:clev=0.5:slev=0.707:lfe_mix_level=0.5:rematrix_maxval=1,dynaudnorm=f=150:g=15,alimiter=limit=0.95:attack=5:release=50:level=false:latency=true'
    data={}
    for name,options in [('before',[]),('fixed',['-reinit_filter:a','0'])]:
        dest=QA/(name+'.mkv')
        z=run([*options,'-i',QA/'source.mkv','-map','0:v','-map','0:a','-c:v','copy','-af',filt,'-ac','2','-c:a','aac',dest])
        (QA/(name+'.log')).write_bytes(z.stderr)
        audio=next(s for s in probe(dest)['streams'] if s['codec_type']=='audio')
        decoded=run(['-i',dest,'-map','0:a','-af','aresample=8000:async=1:first_pts=0','-ac','1','-c:a','pcm_s16le','-f','s16le','-']).stdout
        samples=array.array('h');samples.frombytes(decoded)
        def pulse(t):
            low,high=round((t-.18)*8000),min(len(samples),round((t+.18)*8000))
            energy=[float(s)*s for s in samples[low:high]]
            return (sum(energy)/len(energy))**.5 if energy else 0
        data[name]={'start_time':float(audio['start_time']),'downmix_reinitialisations':z.stderr.decode().count('downmix medatata changed'),
                    'pulse_rms':{str(t):pulse(t) for t in [.5,3,5.5]}}
    assert data['before']['downmix_reinitialisations']>0,data
    assert data['before']['start_time']>1.5,data
    assert abs(data['fixed']['start_time'])<.05,data
    assert data['fixed']['pulse_rms']['0.5']>500,data
    assert data['before']['pulse_rms']['0.5']<100,data
    assert data['fixed']['downmix_reinitialisations']==0,data
    frames=json.loads(subprocess.check_output([str(FP),'-v','error','-select_streams','a:0','-show_frames','-show_entries','frame=pts_time:frame_side_data','-of','json',str(QA/'source.mkv')]))['frames']
    first=frames[0].get('side_data_list');change=next(frame for frame in frames if frame.get('side_data_list')!=first)
    (QA/'summary.json').write_text(json.dumps({'ok':True,'metadata_change_at_seconds':float(change['pts_time']),'results':data},indent=2))
    print(json.dumps(data,indent=2))
