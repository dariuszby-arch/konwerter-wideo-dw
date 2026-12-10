import concurrent.futures,hashlib,lzma,subprocess
from pathlib import Path
import sys
root=Path(sys.argv[1]).resolve();root.mkdir(parents=True,exist_ok=True)
index=root/'Packages.xz'
if not index.exists():subprocess.run(['curl','-fsSL','--max-time','90','https://deb.debian.org/debian/dists/bookworm/main/binary-amd64/Packages.xz','-o',str(index)],check=True)
pkgs={}
for block in lzma.open(index,'rt').read().split('\n\n'):
 d=dict(x.split(': ',1) for x in block.splitlines() if ': ' in x and not x.startswith(' '))
 if 'Package' in d:pkgs[d['Package']]=d
# Build against MX23's Debian12 ABI; tools run privately, without system install.
seeds='libc6-dev linux-libc-dev libxft-dev libx11-dev libxext-dev libxss-dev libxrender-dev libfontconfig-dev libfreetype-dev zlib1g-dev xvfb squashfs-tools'.split()
seen=set();todo=list(seeds)
while todo:
 n=todo.pop()
 if n in seen:continue
 if n not in pkgs:continue
 seen.add(n)
 for dep in (pkgs[n].get('Depends','')+','+pkgs[n].get('Pre-Depends','')).split(','):
  import re
  choices=[re.split(r'[\s(:]',x.strip())[0] for x in dep.split('|') if x.strip()]
  found=next((x for x in choices if x in pkgs),None)
  if found:todo.append(found)
def fetch(n):
 p=pkgs[n];dest=root/Path(p['Filename']).name
 if not dest.exists():subprocess.run(['curl','-fsSL','--retry','2','--max-time','90','https://deb.debian.org/debian/'+p['Filename'],'-o',str(dest)],check=True)
 assert hashlib.sha256(dest.read_bytes()).hexdigest()==p['SHA256'],n
 return dest
with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
 paths=list(pool.map(fetch,sorted(seen)))
for p in paths:subprocess.run(['dpkg-deb','-x',str(p),str(root/'sysroot')],check=True)
print('Dependencies ready:',len(seen),flush=True)

# Make absolute symlinks resolve inside the private sysroot.
import os
for path in (root/'sysroot').rglob('*'):
 if path.is_symlink() and os.readlink(path).startswith('/'):
  target=root/'sysroot'/os.readlink(path).lstrip('/')
  if target.exists():path.unlink();path.symlink_to(os.path.relpath(target,path.parent))
