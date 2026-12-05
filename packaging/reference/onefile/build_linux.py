"""Reproducible AppDir assembly. Dependencies are verified by build_linux_deps.py."""
import hashlib,json,os,re,shutil,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
APP=HERE/'KonwerterWideo.AppDir'
APP.mkdir(exist_ok=True)
def copy(src,dst):
    dst.parent.mkdir(parents=True,exist_ok=True)
    shutil.copy2(src,dst)
def libraries(packages,target):
    target.mkdir(parents=True,exist_ok=True)
    for package in packages:
        root=WORK/'tools/debian-media'/package
        for src in root.rglob('*.so*'):
            if not src.is_file():continue
            data=subprocess.run(['readelf','-d',str(src)],capture_output=True,text=True)
            match=re.search(r'\(SONAME\).*\[(.*?)\]',data.stdout)
            if match:
                copy(src.resolve(),target/match[1])
                if src.name!=match[1]:
                    alias=target/src.name
                    if not alias.exists():alias.symlink_to(match[1])
        copyright=root/'usr/share/doc'/package/'copyright'
        if copyright.exists():copy(copyright,APP/'Licencje/Debian'/package/'copyright')
manifest=json.loads((WORK/'tools/debian-media/manifest.json').read_text())
libraries(manifest['UI'],APP/'usr/ui-libs')
libraries(manifest['all'],APP/'usr/teletext/lib')
for name in ['ffmpeg','ffprobe']:
    copy(WORK/'tools/debian-media/ffmpeg/usr/bin'/name,APP/'usr/teletext'/name)
    copy(WORK/'tools/ffmpeg-linux/ffmpeg-n9.1-latest-linux64-gpl-9.1/bin'/name,APP/'usr/tools'/name)
    (APP/'usr/teletext'/name).chmod(0o755)
python=APP/'usr/python'
if not python.exists():shutil.copytree(WORK/'tools/python-linux/python',python,symlinks=True)
for name in ['Konwerter_Wideo_2_6_18_GPU.py']:
    copy(HERE/'src'/name,APP/name)
(APP/'bin').mkdir(exist_ok=True)
(APP/'bin/ffmpeg').write_text('''#!/bin/sh
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
legacy=0
for arg do
    case "$arg" in -txt_*|decoder=libzvbi_teletextdec|libzvbi_teletextdec) legacy=1;; esac
done
if [ "$legacy" = 1 ]; then
    exec "$ROOT/usr/python/bin/python3" "$ROOT/ffmpeg_teletext.py" "$@"
fi
exec "$ROOT/usr/tools/ffmpeg" "$@"
''')
(APP/'ffmpeg_teletext.py').write_text('''import os,sys
from pathlib import Path
root=Path(__file__).resolve().parent
args=sys.argv[1:]
# FFmpeg 5.1 can rebase subtitle-only input when -itsoffset makes the
# input start exactly zero. Apply the same shift in the output muxer.
if '-itsoffset' in args:
    position=args.index('-itsoffset')
    offset=args[position+1]
    del args[position:position+2]
    args[-1:-1]=['-output_ts_offset',offset]
os.environ['LD_LIBRARY_PATH']=str(root/'usr/teletext/lib')
binary=str(root/'usr/teletext/ffmpeg')
os.execv(binary,[binary,*args])
''')
(APP/'bin/ffprobe').write_text('''#!/bin/sh
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
exec "$ROOT/usr/tools/ffprobe" "$@"
''')
(APP/'AppRun').write_text('''#!/bin/sh
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
export KONWERTER_APPDIR="$ROOT"
export PYTHONNOUSERSITE=1
unset PYTHONHOME PYTHONPATH
export LD_LIBRARY_PATH="$ROOT/usr/ui-libs${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
exec "$ROOT/usr/python/bin/python3" "$ROOT/bootstrap_linux.py" "$@"
''')
(APP/'bootstrap_linux.py').write_text('''import os,runpy,sys
from pathlib import Path
root=Path(__file__).resolve().parent
sys.frozen=True
sys._MEIPASS=str(root)
sys.executable=str(root/'AppRun')
sys.argv[0]=sys.executable
runpy.run_path(str(root/'Konwerter_Wideo_2_6_18_GPU.py'),run_name='__main__')
''')
for name in ['AppRun','bin/ffmpeg','bin/ffprobe']:(APP/name).chmod(0o755)
(APP/'konwerter-wideo.desktop').write_text('''[Desktop Entry]
Type=Application
Name=Konwerter Wideo 2.6.18 GPU FIX2
Exec=AppRun
Icon=konwerter-wideo
Categories=AudioVideo;Video;
Terminal=false
''')
(APP/'konwerter-wideo.svg').write_text('''<svg xmlns="http://www.w3.org/2000/svg" width="256" height="256" viewBox="0 0 256 256"><rect width="256" height="256" rx="48" fill="#172f52"/><path d="M94 61L199 128L94 195Z" fill="#44d7b6"/><path d="M40 69H67V187H40Z" fill="#fff"/></svg>''')
copy(APP/'konwerter-wideo.svg',APP/'.DirIcon')
copy(WORK/'tools/debian-media/manifest.json',APP/'Licencje/debian-versions.json')
lic=WORK/'tools/ffmpeg-linux/ffmpeg-n9.1-latest-linux64-gpl-9.1'
for name in ['LICENSE.txt','LICENSE','README.txt']:
    if (lic/name).exists():copy(lic/name,APP/'Licencje/FFmpeg9'/name)
print('AppDir ready',APP,flush=True)
