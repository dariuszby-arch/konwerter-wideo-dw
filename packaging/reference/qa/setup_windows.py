import concurrent.futures,hashlib,json,lzma,subprocess,zipfile
from pathlib import Path
r=Path('<build-workspace>');work=r/'converter-work/tools';work.mkdir(exist_ok=True)
names={'wine64','libwine','fonts-wine','libz-mingw-w64'};packages={}
for block in lzma.open(r/'tooling/bookworm-packages.xz','rt').read().split('\n\n'):
    fields=dict(line.split(': ',1) for line in block.splitlines() if ': ' in line and not line.startswith(' '))
    if fields.get('Package') in names:packages[fields['Package']]=fields
def fetch(url,p):
    subprocess.run(['curl','-fsSL','--retry','2','--max-time','180',url,'-o',str(p)],check=True)
def get(item):
    name,p=item;dest=work/Path(p['Filename']).name
    if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest()!=p['SHA256']:fetch('https://deb.debian.org/debian/'+p['Filename'],dest)
    assert hashlib.sha256(dest.read_bytes()).hexdigest()==p['SHA256']
    return dest
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    for p in pool.map(get,packages.items()):
        subprocess.run(['dpkg-deb','-x',str(p),str(work/'wine')],check=True)
        print(p.name,flush=True)
installer=work/'python-3.11.9-amd64.exe'
if not installer.exists():fetch('https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe',installer)
assert hashlib.md5(installer.read_bytes()).hexdigest()=='e8dcd502e34932eebcaf1be056d5cbcd'
archive=work/'ffmpeg-release-essentials.zip';checksum=work/'ffmpeg-release-essentials.zip.sha256'
if not archive.exists():fetch('https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip',archive)
fetch('https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip.sha256',checksum)
assert hashlib.sha256(archive.read_bytes()).hexdigest()==checksum.read_text().split()[0]
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    z.extractall(work/'ffmpeg-windows')
(work/'provenance.json').write_text(json.dumps({'wine':{n:{k:p[k] for k in ['Version','SHA256','Filename']} for n,p in packages.items()},'python_installer_sha256':hashlib.sha256(installer.read_bytes()).hexdigest(),'ffmpeg_archive_sha256':hashlib.sha256(archive.read_bytes()).hexdigest()},indent=2))
print('Windows build inputs ready',flush=True)
