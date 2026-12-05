"""One PE file with a complete CAB payload, extracted by the native SetupAPI."""
import hashlib,json,os,shutil,subprocess
from pathlib import Path
HERE=Path(__file__).resolve().parent
WORK=HERE.parent
ROOT=WORK.parent
BUILD=HERE/'build'
BUILD.mkdir(exist_ok=True)
stage=BUILD/'windows-payload'
if not stage.exists():shutil.copytree(WORK/'dist/Konwerter_Wideo_2_6_18_GPU_Windows_x64_TEST',stage)
for path in list(stage.glob('*.exe'))+list(stage.glob('*.cmd')):path.unlink()
for name in ['Konwerter_Wideo_2_6_18_GPU.py','bootstrap.py']:shutil.copy2(HERE/'src'/name,stage/name)
files=sorted(p for p in stage.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
for path in files:
    rel=path.relative_to(stage).as_posix()
    assert rel.isascii() and len(rel)<180,rel
manifest={p.relative_to(stage).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
(BUILD/'windows-payload-files.json').write_text(json.dumps(manifest,indent=2))
cab=BUILD/'payload.cab'
env=dict(os.environ,LD_LIBRARY_PATH=str(WORK/'tools/cross/usr/lib/x86_64-linux-gnu'))
subprocess.run([str(WORK/'tools/cross/usr/bin/gcab'),'-c','-z',str(cab),*manifest],cwd=stage,env=env,check=True)
digest=hashlib.sha256(cab.read_bytes()).hexdigest()
(HERE/'src/payload_config.h').write_text(f'#define PAYLOAD_ID "{digest}"\n#define PAYLOAD_DIRECTORY L"KW2618F2_{digest[:12]}"\n#define PAYLOAD_MUTEX L"KW2618F2_{digest[:12]}"\n#define PAYLOAD_FILE_COUNT {len(files)}\n')
(BUILD/'app.manifest').write_text('''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
<assemblyIdentity version="2.6.18.2" processorArchitecture="amd64" name="DW.KonwerterWideo.GPU" type="win32"/>
<trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo>
<compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application><supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/></application></compatibility>
<application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings><longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware></windowsSettings></application>
</assembly>''')
(BUILD/'payload.rc').write_text(f'''
101 RCDATA "{cab}"
1 24 "{BUILD/'app.manifest'}"
1 VERSIONINFO
FILEVERSION 2,6,18,2
PRODUCTVERSION 2,6,18,2
FILEOS 0x00040004
FILETYPE 1
BEGIN
 BLOCK "StringFileInfo" BEGIN BLOCK "041504b0" BEGIN
 VALUE "FileDescription", "Konwerter Wideo 2.6.18 GPU FIX2 - samodzielny EXE\\0"
 VALUE "ProductName", "Konwerter Wideo GPU\\0"
 VALUE "ProductVersion", "2.6.18 GPU FIX2\\0"
 END END
 BLOCK "VarFileInfo" BEGIN VALUE "Translation", 0x0415, 1200 END
END
''')
cross=ROOT/'tooling/sysroot/usr/bin'
subprocess.run([str(cross/'x86_64-w64-mingw32-windres'),str(BUILD/'payload.rc'),'-O','coff','-o',str(BUILD/'payload.o')],check=True)
out=WORK/'dist/Konwerter_Wideo_2_6_18_GPU_FIX2_Windows_x64_TEST.exe'
subprocess.run([str(cross/'x86_64-w64-mingw32-gcc-posix'),'-Os','-s','-static','-municode','-mwindows','-Wall','-Wextra','-Werror',str(HERE/'src/onefile_launcher.c'),str(BUILD/'payload.o'),'-lshell32','-lsetupapi','-o',str(out)],check=True)
print('One-file EXE',out,out.stat().st_size,'CAB SHA256',digest,'files',len(files),flush=True)
