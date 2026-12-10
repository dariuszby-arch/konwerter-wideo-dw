# Samodzielny Windows EXE

Podstawą jest potwierdzony pakiet Windows 2.6.18 GPU FIX2, zawierający Python 3.12.10, Tcl/Tk 8.6, tkinterdnd2, miniaudio, Pillow, FFmpeg i licencje. Zachowano jego binarne zależności; zmieniono aplikację, bootstrap, instrukcję i natywny launcher. Nie zastępuj bibliotek Windows bibliotekami Tk/Xft z AppImage.

`pe_payload.py <bazowy.exe> <payload.cab>` odczytuje zasób 101/RT_RCDATA bez uruchamiania EXE. Bazowy CAB FIX2 ma SHA-256 `66fabd02042ad634644454beaa603bcbd892094f95d417e1409f1ea76e812430`; bazowy EXE ma SHA-256 `0142badbb9e82a5dd83806b2dc939f357126518bbcf467f330b47a9d09bdb5f5`. Rozpakuj CAB narzędziem cabextract do prywatnego katalogu roboczego.

`build_windows.py` przyjmuje `--payload-dir`, `--toolchain` (katalog MinGW-w64), `--gcab`, opcjonalne `--build-library-dir` (tylko brakujące biblioteki hosta, np. libgcab), `--work` i `--output`. Katalog payload jest etapem roboczym i zostanie zaktualizowany; zachowaj bazowy EXE.

Skrypt kopiuje wspólne źródło, bootstrap i instrukcję do payload, oblicza manifest SHA-256, tworzy CAB MSZIP, osadza go w zasobie PE i kompiluje launcher x64 GUI. Cache i mutex mają nazwę zależną od nowego skrótu CAB, więc poprzedni rozpakowany FIX2 nie jest używany. Windows SetupAPI rozpakowuje składniki bez dodatkowego programu i bez praw administratora. CREATE_NO_WINDOW zachowuje pracę bez dodatkowych okien konsoli.

MinGW-w64/GCC, windres, gcab, cabextract i zależności hosta pochodziły z Debian 12; dokładne pakiety i sumy zawiera debian-build-packages.json. Windres wymaga jawnego programu preprocesora oraz oddzielnych argumentów `--preprocessor-arg=-E`, `--preprocessor-arg=-xc`, `--preprocessor-arg=-DRC_INVOKED`.

`tests/validate_windows_payload.py` odczytuje CAB z gotowego EXE, niezależnie go rozpakowuje i porównuje każdy plik z manifestem, sprawdza PE64 GUI, zależności oraz aktualność i składnię źródła. Nie wykonuje natywnego GUI Windows. Testy są raportowane osobno od rzeczywistych prób na Windows i fizycznym GPU.
