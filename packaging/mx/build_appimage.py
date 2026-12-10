"""Package a prepared AppDir with an existing type-2 AppImage runtime."""
import argparse,hashlib,subprocess,tempfile
from pathlib import Path
p=argparse.ArgumentParser(__doc__)
p.add_argument('--appdir',type=Path,required=True)
p.add_argument('--runtime-source',type=Path,required=True)
p.add_argument('--mksquashfs',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args()
assert (a.appdir/'AppRun').is_file()
assert not a.output.exists(),'Keep the previous binary intact; choose a fresh output.'
a.output.parent.mkdir(parents=True,exist_ok=True)
offset=int(subprocess.check_output([str(a.runtime_source.resolve()),'--appimage-offset']))
with tempfile.TemporaryDirectory(prefix='konwerter-package.') as work:
 squash=Path(work)/'payload.squashfs'
 subprocess.run([str(a.mksquashfs.resolve()),str(a.appdir.resolve()),str(squash),'-noappend','-comp','zstd',
                 '-Xcompression-level','19','-b','1048576','-processors','2','-no-progress','-no-xattrs'],check=True)
 with a.output.open('xb') as dst,a.runtime_source.open('rb') as src,squash.open('rb') as payload:
  dst.write(src.read(offset))
  while chunk:=payload.read(1048576):dst.write(chunk)
a.output.chmod(0o755)
print(a.output.resolve(),a.output.stat().st_size,hashlib.sha256(a.output.read_bytes()).hexdigest())
