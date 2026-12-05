import os,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent.parent
runtime_source=ROOT/'deliverables/FilmCraft_DW3_GPU1_MX23_x86_64_TEST.AppImage'
offset=int(subprocess.check_output([str(runtime_source),'--appimage-offset']))
squash=HERE/'build/linux.squashfs'
subprocess.run([str(ROOT/'tooling/sysroot/usr/bin/mksquashfs'),str(HERE/'KonwerterWideo.AppDir'),str(squash),'-noappend','-comp','zstd','-Xcompression-level','19','-b','1048576','-processors','2','-no-progress','-no-xattrs'],env=dict(os.environ,LD_LIBRARY_PATH=str(ROOT/'tooling/runtime-libs')),check=True)
out=HERE.parent/'dist/Konwerter_Wideo_2_6_18_GPU_FIX2_MX23_x86_64_TEST.AppImage'
with out.open('wb') as dst,runtime_source.open('rb') as src,squash.open('rb') as payload:
    dst.write(src.read(offset))
    while chunk:=payload.read(1048576):dst.write(chunk)
out.chmod(0o755)
print(out,out.stat().st_size,flush=True)
