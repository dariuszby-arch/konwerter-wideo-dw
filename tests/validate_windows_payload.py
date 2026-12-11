"""Validate the actual PE resource and every extracted Windows payload file."""
import hashlib,importlib.util,json,os,subprocess,sys,tempfile
from pathlib import Path
repo=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('pe_payload',repo/'packaging/windows/pe_payload.py');pe=importlib.util.module_from_spec(spec);spec.loader.exec_module(pe)
exe,manifest_path,cabextract,libdir,report_path=map(Path,sys.argv[1:])
manifest=json.loads(manifest_path.read_text());cab,report=pe.read_pe(exe)
assert report['PE64'] and report['GUI']
with tempfile.TemporaryDirectory(prefix='kw-windows-verify-') as tmp:
 w=Path(tmp);(w/'payload.cab').write_bytes(cab);target=w/'extracted'
 subprocess.run([str(cabextract.resolve()),'-q','-d',str(target),str(w/'payload.cab')],env=dict(os.environ,LD_LIBRARY_PATH=str(libdir.resolve())),check=True)
 actual={p.relative_to(target).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in target.rglob('*') if p.is_file()}
 assert actual==manifest,'CAB file list or hash mismatch'
 source=target/'Konwerter_Wideo_2_6_18_GPU.py';assert source.read_bytes()==(repo/'Konwerter_Wideo.py').read_bytes()
 for name in ('Konwerter_Wideo_2_6_18_GPU.py','bootstrap.py'):compile((target/name).read_text(),name,'exec')
 for name in ('runtime/python.exe','runtime/python312.dll','runtime/DLLs/_tkinter.pyd','runtime/DLLs/tcl86t.dll','runtime/DLLs/tk86t.dll','bin/ffmpeg.exe','bin/ffprobe.exe'):
  assert (target/name).read_bytes()[:2]==b'MZ',name
 assert '2.6.21' in (target/'INSTRUKCJA_GPU_PL.md').read_text()
 report.update(ok=True,payload_files_verified=len(actual),current_source_exact=True,source_compiles=True,bundled_python_Tk_FFmpeg=True,native_windows_executed=False,physical_GPU_tested=False)
 report_path.write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
