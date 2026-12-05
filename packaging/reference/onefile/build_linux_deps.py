import concurrent.futures,hashlib,json,lzma,re,subprocess
from pathlib import Path
r=Path(__file__).resolve().parents[2];w=r/'converter-work';t=w/'tools';book=r/'tooling/bookworm-packages.xz'
allp={}
for block in lzma.open(book,'rt').read().split('\n\n'):
    d=dict(x.split(': ',1) for x in block.splitlines() if ': ' in x and not x.startswith(' '))
    if 'Package' in d:allp[d['Package']]=d
skip={'libc6','libgcc-s1','gcc-12-base','debconf','debconf-2.0','fontconfig-config','ucf','fonts-dejavu-core','fonts-liberation','ttf-bitstream-vera','libc-bin'}
ui=set('libx11-6 libxext6 libxrender1 libxft2 libfontconfig1 libfreetype6 libxss1 libxcb1 libxau6 libxdmcp6 libasound2 libxkbcommon0'.split())
def closure(seeds):
    found=set();todo=list(seeds)
    while todo:
        n=todo.pop()
        if n in found or n in skip:continue
        if n not in allp:raise ValueError('Missing package '+n)
        found.add(n)
        for dep in (allp[n].get('Depends','')+','+allp[n].get('Pre-Depends','')).split(','):
            choices=[re.split(r'[\s(:]',x.strip())[0] for x in dep.split('|') if x.strip()]
            if choices:
                available=next((x for x in choices if x in skip or x in allp),None)
                if available:todo.append(available)
                else:raise ValueError('Missing alternatives '+str(choices))
    return found
uideps=closure(ui);needed=closure({'ffmpeg'})|uideps
cache=t/'debian-media';cache.mkdir(exist_ok=True)
def fetch(n):
    p=allp[n];dest=cache/Path(p['Filename']).name
    if not dest.exists() or hashlib.sha256(dest.read_bytes()).hexdigest()!=p['SHA256']:
        subprocess.run(['curl','-fsSL','--retry','2','--max-time','90','https://deb.debian.org/debian/'+p['Filename'],'-o',str(dest)],check=True)
    assert hashlib.sha256(dest.read_bytes()).hexdigest()==p['SHA256'],n
    target=cache/n;target.mkdir(exist_ok=True)
    subprocess.run(['dpkg-deb','-x',str(dest),str(target)],check=True)
    return n
with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
    for n in pool.map(fetch,sorted(needed)):print(n,flush=True)
(cache/'manifest.json').write_text(json.dumps({'UI':sorted(uideps),'all':{n:{k:allp[n][k] for k in ['Version','SHA256','Filename']} for n in sorted(needed)}},indent=2))
print('Debian media dependencies ready',len(needed),flush=True)
