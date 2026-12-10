# Odtworzenie poprawki fontów i AppImage

Bazowy AppImage FIX2 jest niezmieniony. Rozpakuj jego kopię przez `--appimage-extract`. Do źródła aplikacji w AppDir skopiuj aktualny `Konwerter_Wideo.py`, zachowując wewnętrzną nazwę oczekiwaną przez bootstrap (`Konwerter_Wideo_2_6_18_GPU.py`).

`prepare_debian_sysroot.py <katalog>` pobiera prywatne zależności Debian 12 oraz narzędzia Xvfb/mksquashfs, bez instalowania pakietów do systemu. Weryfikuje sumy SHA-256 z indeksu Debiana. Plik `debian-build-packages.json` zawiera dokładne wersje i sumy użyte przy tej kompilacji.

Tk: źródła https://github.com/tcltk/tk, tag `core-9-0-4`, commit `584f8fcf62c320d7c341e77171188cb4d79c3725`.
Tcl do uzyskania konfiguracji i stubów: https://github.com/tcltk/tcl, tag `core-9-0-4`, commit `b68a376288c31fda7ec6b0ff8c41d33e39be095f`.

Oba projekty kompilowano przez `gcc --sysroot=<sysroot>`, z `-B<sysroot>/usr/lib/x86_64-linux-gnu`, `-L` dla katalogów `usr/lib/x86_64-linux-gnu` i `lib/x86_64-linux-gnu` tego sysroot oraz `-Wl,-rpath-link,<sysroot>/lib/x86_64-linux-gnu`. Samo `--sysroot` może pozwolić narzędziom hosta wybrać nowszy libm — sprawdź wersje GLIBC w gotowej bibliotece.

Tk configure: `--prefix=/usr/python --with-tcl=<build-tcl>/compile --enable-xft --with-x --x-includes=<sysroot>/usr/include --x-libraries=<sysroot>/usr/lib/x86_64-linux-gnu`, ze zmiennymi `PKG_CONFIG_SYSROOT_DIR=<sysroot>` i `PKG_CONFIG_LIBDIR` wskazującymi prywatne katalogi pkgconfig. Wynik konfiguracji musi potwierdzić **XftFontOpen in -lXft: yes**.

Przy ostatecznym linkowaniu Tk użyj `make LD_SEARCH_FLAGS=`. Wymień w AppDir `usr/python/lib/libtcl9tk9.0.so` i katalog skryptów `tk9.0` z instalacji Tk. Oryginalny Tcl 9.0.4 z FIX2 pozostaje. W tej kompilacji nowy Tk wymaga co najwyżej GLIBC 2.35 i używa bibliotek Xft/fontconfig z istniejącego AppDir. Nie zawiera rpath do stanowiska budowania.

Dołączono DejaVuSans.ttf i DejaVuSans-Bold.ttf z fonts-dejavu-core, a konfiguracja fontconfig dołącza systemowe `/etc/fonts/fonts.conf`, prywatny katalog fontów oraz włącza antialias. AppRun wskazuje ten plik przez FONTCONFIG_FILE. Licencje Tk i fontów są w AppDir/Licencje/Tk_Xft.

`build_appimage.py` przyjmuje `--appdir`, `--runtime-source`, `--mksquashfs` i `--output`. Zachowuje typ-2 runtime poprzedniego AppImage i tworzy squashfs z zstd poziom 19. Gdy prywatny mksquashfs nie znajduje liblzo2, wskaż LD_LIBRARY_PATH na osobny katalog zawierający tylko tę brakującą bibliotekę; nie dodawaj całego sysroot z innym libc do środowiska Pythona hosta.

Weryfikacja obejmuje start GUI, TkDnD, rzeczywistą rodzinę fontu i różnicę szerokości `i`/`W`, 95 kontroli `--self-test`, próby GPU bez sprzętu, HEVC Main10 i polskie SRT. Fizycznego GPU nie ma w środowisku testowym.
