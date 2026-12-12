"""One GUI EXE; native Windows SetupAPI extracts its embedded CAB on first run."""
import argparse,hashlib,json,os,shutil,subprocess
from pathlib import Path
p=argparse.ArgumentParser(__doc__)
p.add_argument('--payload-dir',type=Path,required=True,help='Writable stage recovered from FIX2; Python/Tk/FFmpeg are preserved.')
p.add_argument('--toolchain',type=Path,required=True,help='Directory containing x86_64-w64-mingw32 tools')
p.add_argument('--gcab',type=Path,required=True)
p.add_argument('--build-library-dir',type=Path)
p.add_argument('--work',type=Path,required=True)
p.add_argument('--output',type=Path,required=True)
a=p.parse_args();here=Path(__file__).resolve().parent;repo=here.parents[1]
stage=a.payload_dir.resolve();build=a.work.resolve();build.mkdir(parents=True,exist_ok=True)
out=a.output.resolve();out.parent.mkdir(parents=True,exist_ok=True);assert not out.exists()
for filename in ('runtime/python.exe','runtime/python312.dll','runtime/python312.zip','runtime/DLLs/_tkinter.pyd','engines/8/ffmpeg.exe','engines/8/ffprobe.exe','engines/5/ffmpeg.exe','engines/5/ffprobe.exe'):
 assert (stage/filename).is_file(),filename
shutil.copy2(repo/'Konwerter_Wideo.py',stage/'Konwerter_Wideo_2_6_18_GPU.py')
shutil.copy2(here/'bootstrap.py',stage/'bootstrap.py')
(stage/'INSTRUKCJA_GPU_PL.md').write_text('''# Konwerter Wideo DW 2.6.25 — Windows x64

Samodzielny EXE zawiera Python, Tcl/Tk, FFmpeg i FFprobe. Uruchom dwuklikiem; pierwsze uruchomienie rozpakowuje składniki do prywatnego katalogu użytkownika. Nie wymaga instalacji Pythona ani praw administratora.

Konwersja → Enkoder CPU / GPU: Auto, Intel Quick Sync, NVIDIA NVENC lub CPU. Auto w Windows preferuje Intel QSV, następnie NVENC i CPU. Przycisk Sprawdź karty i dostępne enkodery GPU uruchamia testy H.264 / HEVC 8/10-bit i pozwala zapisać raport.

Dekodowanie Auto sprawdza konkretny film. Obsługiwane proste skalowanie może pozostać na GPU; inne filtry i montaż zachowują CPU przy sprzętowym kodowaniu. Dziennik wskazuje używaną ścieżkę i powód ponowienia. Pamięć GPU: Oszczędny (2 GB) ogranicza bufory NVENC, wyłącza lookahead i klatki B. To nie jest gwarancja zmieszczenia każdego materiału 4K w 2 GB.

Zachowano poprawki początku AC3/E-AC3, naprawę MKV bez ponownego kodowania obrazu oraz HEVC Main10 i tag hvc1 w MP4/MOV. Jakość GPU CQ/ICQ/CQP nie jest równoważna CRF CPU. Tryb docelowego rozmiaru: dwa pełne etapy GPU — analiza CQP całego filmu, następnie kodowanie oryginału z bitrate dobranym do złożoności fragmentów. Połączenie obrazu bez rekompresji; dźwięk jest przetwarzany ciągle. Jest to mechanizm aplikacji, odmienny od natywnego 2-pass x264/x265 oraz multipass klatki NVENC. Wymaga miejsca na pliki tymczasowe. Rozmiar jest przybliżony. GPU 2PASS obsługuje CFR. Dokładny montaż / VFR: Auto wybiera dwa przebiegi CPU, a ręczny GPU zgłasza ograniczenie. CPU zachowuje natywne dwa przebiegi. Poprawka 2.6.21: drugi przebieg bez bezpiecznego seek używa jednego ciągłego dekodowania i filtrowania zamiast ponownego odczytu wcześniejszych klatek. Potok NV12/P010 zachowuje 10-bit, SAR i dostępne metadane. Dziennik pokazuje czasy fragmentów. FIX2 2.6.22 poprawia FPS i postęp finalizacji, rozróżnia zapis MP4 i kontrolę, nie wymienia nieobecnych napisów i nie ponawia kodowania w Auto po błędzie łączenia. Po 300 s bez przyrostu pakietów lub danych zapis zatrzymuje się z błędem bez publikacji niekompletnego wyniku. Nowy tryb GPU jest testowy i wymaga próby na fizycznej karcie.

AV FIX1 2.6.23 zachowuje wspólny zegar źródła dla obu przebiegów i końcowego audio, a końcowe przesunięcie PTS wykonuje wspólnie w muxerze. Sprawdzono rzeczywiste sygnały audio w testach przeplotu TS z FFmpeg 5.1.9 i dołączonym FFmpeg przy programowym zastępstwie enkodera. Materiał użytkownika i fizyczne GPU wymagają próby. Jakość obrazu pozostaje otwartym zgłoszeniem.

CROP AV 2.6.25: Crop CPU i skalowanie CUDA są rozpoznawane również bez DeLogo. Zachowana jest kolejność przycinania i skali, opcje Crop i P010 dla 10-bit. Drugi etap zachowuje jeden ciągły odczyt.

DeLogo / silniki: zakładka Programy pozwala wybrać Auto / FFmpeg 5 / FFmpeg 8 / Własne ścieżki. Obie wersje są dołączone; Auto porównuje dostępne ścieżki NVIDIA na krótkiej próbce źródła. Ręczne ścieżki systemowe są zachowane w Auto. DeLogo jest wykonywane przed skalowaniem; CUDA zachowuje Lanczos. Filtry mają osobny limit wątków (domyślnie 2). DeLogo FFmpeg obsługuje 8-bit; wynik 10-bit z DeLogo wymaga jawnego wyboru 8-bit albo wyłączenia filtra. Dla kompletnego pliku z rozbieżnością timestampów A/V używany jest status Do sprawdzenia A/V i zachowany wynik DO_SPRAWDZENIA. Pozostałe błędy są nadal błędami.

Każde kolejne wydanie: Windows x64 EXE oraz MX Linux x86_64 AppImage z tym samym numerem wersji. Natywnego startu tej paczki ani fizycznej karty graficznej nie sprawdzono w środowisku budowania.
''',encoding='utf-8')
files=sorted(p for p in stage.rglob('*') if p.is_file() and '__pycache__' not in p.parts)
manifest={}
for path in files:
 rel=path.relative_to(stage).as_posix();assert rel.isascii() and len(rel)<180 and '..' not in Path(rel).parts,rel
 manifest[rel]=hashlib.sha256(path.read_bytes()).hexdigest()
(build/'payload-files.json').write_text(json.dumps(manifest,indent=2))
env=os.environ.copy()
if a.build_library_dir:env['LD_LIBRARY_PATH']=str(a.build_library_dir.resolve())
cab=build/'payload.cab'
subprocess.run([str(a.gcab.resolve()),'-c','-z',str(cab),*manifest],cwd=stage,env=env,check=True)
digest=hashlib.sha256(cab.read_bytes()).hexdigest()
(build/'payload_config.h').write_text(f'#define PAYLOAD_ID "{digest}"\n#define PAYLOAD_DIRECTORY L"KW2625CR_{digest[:12]}"\n#define PAYLOAD_MUTEX L"KW2625CR_{digest[:12]}"\n#define PAYLOAD_FILE_COUNT {len(files)}\n')
shutil.copy2(here/'onefile_launcher.c',build/'onefile_launcher.c')
(build/'app.manifest').write_text('''<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<assembly xmlns="urn:schemas-microsoft-com:asm.v1" manifestVersion="1.0">
<assemblyIdentity version="2.6.25.0" processorArchitecture="amd64" name="DW.KonwerterWideo.GPU" type="win32"/>
<trustInfo xmlns="urn:schemas-microsoft-com:asm.v3"><security><requestedPrivileges><requestedExecutionLevel level="asInvoker" uiAccess="false"/></requestedPrivileges></security></trustInfo>
<compatibility xmlns="urn:schemas-microsoft-com:compatibility.v1"><application><supportedOS Id="{8e0f7a12-bfb3-4fe8-b9a5-48fd50a15a9a}"/></application></compatibility>
<application xmlns="urn:schemas-microsoft-com:asm.v3"><windowsSettings><longPathAware xmlns="http://schemas.microsoft.com/SMI/2016/WindowsSettings">true</longPathAware></windowsSettings></application>
</assembly>''')
(build/'payload.rc').write_text(f'''
101 RCDATA "{cab.as_posix()}"
1 24 "{(build/'app.manifest').as_posix()}"
1 VERSIONINFO
FILEVERSION 2,6,25,0
PRODUCTVERSION 2,6,25,0
FILEOS 0x00040004
FILETYPE 1
BEGIN
 BLOCK "StringFileInfo" BEGIN BLOCK "041504b0" BEGIN
 VALUE "FileDescription", "Konwerter Wideo 2.6.25 GPU 2PASS - samodzielny EXE\\0"
 VALUE "ProductName", "Konwerter Wideo DW\\0"
 VALUE "ProductVersion", "2.6.25 GPU 2PASS\\0"
 END END
 BLOCK "VarFileInfo" BEGIN VALUE "Translation", 0x0415, 1200 END
END
''')
cc=a.toolchain.resolve()/'x86_64-w64-mingw32-gcc-posix';windres=cc.with_name('x86_64-w64-mingw32-windres')
subprocess.run([str(windres),'--preprocessor='+str(cc),'--preprocessor-arg=-E','--preprocessor-arg=-xc','--preprocessor-arg=-DRC_INVOKED',str(build/'payload.rc'),'-O','coff','-o',str(build/'payload.o')],check=True)
subprocess.run([str(cc),'-Os','-s','-static','-municode','-mwindows','-Wall','-Wextra','-Werror',str(build/'onefile_launcher.c'),str(build/'payload.o'),'-lshell32','-lsetupapi','-o',str(out)],check=True)
report=dict(file=out.name,size=out.stat().st_size,sha256=hashlib.sha256(out.read_bytes()).hexdigest(),CAB_SHA256=digest,payload_files=len(manifest),native_windows_executed=False)
(build/'build.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
