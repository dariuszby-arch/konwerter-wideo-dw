import hashlib,json,shutil,subprocess,zipfile
from pathlib import Path
r=Path('<build-workspace>');work=r/'converter-work';t=work/'tools';app=work/'dist/Konwerter_Wideo_2_6_18_GPU_Windows_x64_TEST'
app.mkdir(exist_ok=True);runtime=app/'runtime';runtime.mkdir(exist_ok=True)
with zipfile.ZipFile(t/'python-3.12.10-embed-amd64.zip') as z:z.extractall(runtime)
shutil.copytree(t/'python-tk',runtime,dirs_exist_ok=True)
site=runtime/'Lib/site-packages';site.mkdir(exist_ok=True)
for wheel in (t/'windows-wheels').glob('*.whl'):
    if wheel.name.startswith('tkinterdnd2-0.4.3'):continue
    with zipfile.ZipFile(wheel) as z:z.extractall(site)
(runtime/'python312._pth').write_text('python312.zip\n.\nDLLs\nLib\nLib/site-packages\n..\nimport site\n')
shutil.copyfile(work/'src/Konwerter_Wideo_2_6_18_GPU.py',app/'Konwerter_Wideo_2_6_18_GPU.py')
shutil.copyfile(work/'src/windows_bootstrap.py',app/'bootstrap.py')
bin_dir=app/'bin';bin_dir.mkdir(exist_ok=True)
ffroot=next((t/'ffmpeg-windows-full').iterdir())
for name in ['ffmpeg.exe','ffprobe.exe']:shutil.copyfile(ffroot/'bin'/name,bin_dir/name)
licenses=app/'Licencje';licenses.mkdir(exist_ok=True)
for name in ['LICENSE','README.txt']:shutil.copyfile(ffroot/name,licenses/('FFmpeg_'+name))
(licenses/'Pochodzenie_FFmpeg.txt').write_text('FFmpeg 9.1, Gyan release full; oddzielne programy ffmpeg.exe i ffprobe.exe.\nhttps://www.gyan.dev/ffmpeg/builds/\nhttps://ffmpeg.org/releases/ffmpeg-9.1.tar.xz\nKompilacja, konfiguracja i licencja: FFmpeg_README.txt / FFmpeg_LICENSE.\n',encoding='utf-8')
compiler=r/'tooling/sysroot/usr/bin/x86_64-w64-mingw32-gcc-posix'
subprocess.run([str(compiler),'-Os','-s','-static','-municode','-mwindows','-Wall','-Wextra','-Werror',str(work/'src/windows_launcher.c'),'-lshell32','-o',str(app/'Konwerter_Wideo_2_6_18_GPU.exe')],check=True)
print('Windows portable assembled',app,flush=True)
