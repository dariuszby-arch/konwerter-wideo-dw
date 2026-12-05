import concurrent.futures,hashlib,json,lzma,subprocess,zipfile
from pathlib import Path
r=Path('<build-workspace>');t=r/'converter-work/tools';names={'p7zip','p7zip-full','msitools','libmsi0','libgcab-1.0-0','libgsf-1-114','libgsf-1-common'};packages={}
for block in lzma.open(r/'tooling/bookworm-packages.xz','rt').read().split('\n\n'):
    p=dict(line.split(': ',1) for line in block.splitlines() if ': ' in line and not line.startswith(' '))
    if p.get('Package') in names:packages[p['Package']]=p
assert set(packages)==names,names-set(packages)
def get(item):
    n,p=item;dest=t/Path(p['Filename']).name
    if not dest.exists():subprocess.run(['curl','-fsSL','--retry','2','--max-time','120','https://deb.debian.org/debian/'+p['Filename'],'-o',str(dest)],check=True)
    assert hashlib.sha256(dest.read_bytes()).hexdigest()==p['SHA256']
    return dest
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for p in pool.map(get,packages.items()):subprocess.run(['dpkg-deb','-x',str(p),str(t/'cross')],check=True)
for filename in ['python-3.12.10-amd64.exe','python-3.12.10-embed-amd64.zip']:
    dest=t/filename
    if not dest.exists():subprocess.run(['curl','-fsSL','--retry','2','--max-time','120','https://www.python.org/ftp/python/3.12.10/'+filename,'-o',str(dest)],check=True)
subprocess.run([str(r/'converter-work/venv/bin/pip'),'download','--dest',str(t/'windows-wheels'),'--platform','win_amd64','--python-version','312','--implementation','cp','--abi','cp312','--only-binary=:all:','Pillow','miniaudio','tkinterdnd2==0.4.3'],check=True)
subprocess.run([str(t/'cross/usr/lib/p7zip/7z'),'x','-y','-o'+str(t/'python-installer'),str(t/'python-3.12.10-amd64.exe')],check=True,stdout=subprocess.DEVNULL)
print('Portable Windows inputs ready',flush=True)
