# Materiały odniesienia do pakowania FIX2

To archiwum skryptów stanowiska, na którym powstały dostarczone EXE i AppImage. Same binaria zależności i narzędzi nie są umieszczone w Git. Skrypty wymagają przygotowanego payloadu Windows oraz katalogów tools/tooling, runtime AppImage i bibliotek. Część ścieżek dotyczy układu stanowiska budowania i wymaga dostosowania przed użyciem na innym komputerze. Nie jest to gotowy instalator ani automatyczny build ze świeżego klonu.

`onefile/build_windows.py` tworzy MSZIP CAB z całym Pythonem, Tcl/Tk, bibliotekami, FFmpeg i FFprobe, osadza go w zasobie PE oraz kompiluje natywny launcher MinGW. `onefile/src/onefile_launcher.c` automatycznie rozpakowuje składniki przez systemowe SetupAPI do prywatnego katalogu użytkownika i uruchamia wbudowanego Pythona. Bootstrap używa wewnętrznej nazwy Konwerter_Wideo_2_6_18_GPU.py; przed odtwarzaniem pakietu należy skopiować pod tę nazwę niezmieniony główny plik źródłowy z repozytorium.

`onefile/build_linux.py` tworzy AppDir z samodzielnym Pythonem, FFmpeg 9.1 i bibliotekami. Do teletekstu dołączony jest pomocniczy FFmpeg 5.1.9/libzvbi z pakietów Debian 12. `onefile/build_appimage.py` tworzy squashfs z kompresją zstd i dodaje runtime AppImage. Tryb extract-and-run został sprawdzony.

Wersje: Python Windows 3.12.10, Python Linux 3.12.16 (python-build-standalone 20261201), tkinterdnd2 0.7.0, miniaudio 1.73, Pillow 13.0.0, FFmpeg 9.1; dokładne pakiety Debian i SHA-256 są w debian-versions.json.

Źródła zależności: [Python Windows](https://www.python.org/downloads/release/python-31210/), [Python Linux](https://github.com/astral-sh/python-build-standalone/releases/tag/20261201), [Gyan FFmpeg full](https://www.gyan.dev/ffmpeg/builds/), [FFmpeg Linux](https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases), [źródła FFmpeg 9.1](https://ffmpeg.org/releases/ffmpeg-9.1.tar.xz), [Debian](https://deb.debian.org/debian/).

Licencje zewnętrznych składników znajdują się wewnątrz gotowych aplikacji; zależności zachowują swoje własne licencje.
