# Konwerter Wideo DW 2.6.19 — MX Linux i Windows

Wersja z 10 grudnia 2026 oparta na zachowanej bazie 2.6.18 GPU FIX2.


## Stałe wymaganie — oba systemy

Każda nowa wersja Konwertera Wideo DW ma być przygotowywana równocześnie dla **MX Linux x86_64 (AppImage)** oraz **Windows x64 (jeden samodzielny EXE)**, z tym samym numerem wersji. Jest to stałe wymaganie użytkownika z 10 grudnia 2026; nie trzeba ponownie prosić o drugą platformę.

## Windows x64

EXE zawiera Python 3.12.10, Tcl/Tk 8.6, FFmpeg i FFprobe. Uruchom dwuklikiem. Pierwsze uruchomienie samoczynnie rozpakowuje składniki do prywatnego katalogu użytkownika; instalacja Pythona i uprawnienia administratora nie są wymagane. Zachowano Segoe UI z Windows FIX2.

Wybór enkodera: Auto, Intel QSV, NVIDIA NVENC lub CPU. Auto w Windows preferuje QSV dla Intel Iris Xe, następnie NVENC i CPU. Dekodowanie Auto sprawdza tor na konkretnym filmie. Dla źródła HEVC obsługiwanego przez QSV jawnie wybierany jest dekoder hevc_qsv, a zgodne skalowanie może pozostać na GPU. Dla NVIDIA możliwy jest tor NVDEC → scale_cuda → NVENC.

## Uruchomienie na MX Linux

Nadaj pobranemu AppImage uprawnienie do wykonywania (Właściwości → Uprawnienia) i otwórz dwuklikiem. Nie wymaga instalacji Pythona ani FFmpeg. Jeżeli system nie obsługuje montowania AppImage przez FUSE, uruchom plik z opcją `--appimage-extract-and-run`.

W zakładce **Konwersja**:

- **Enkoder CPU / GPU**: Auto, NVIDIA NVENC, VAAPI, Intel QSV lub CPU.
- **Sprawdź karty i dostępne enkodery GPU**: nazwy kart, sterowniki, pamięć NVIDIA, próby H.264 i HEVC 8/10-bit, zapis raportu JSON.
- **Dekodowanie obrazu → Auto**: test konkretnego filmu; sprzętowe dekodowanie i skalowanie, gdy działają.
- **Pamięć GPU → Oszczędny (2 GB)**: domyślny tryb dla GTX 1050 Mobile 2 GB.
- **Głębia koloru → Jak źródło / 10-bit (HEVC)**: zachowanie głębi HEVC; hvc1 w MP4/MOV przy tagu Auto.

Na Linuksie Auto próbuje NVIDIA → VAAPI → QSV → CPU. Na Windows zachowano pierwszeństwo QSV, potem NVENC → CPU. Dostępność jest sprawdzana rzeczywistym kodowaniem, z rozróżnieniem głębi i trybu jakości. W komputerze z kilkoma render node VAAPI preferowany jest Intel, a następnie sprawdzane są pozostałe urządzenia.

Przy prostym skalowaniu i zgodnym źródle NVIDIA może wykonać NVDEC → scale_cuda → NVENC, bez przesyłania klatek do RAM. Lanczos pozostaje Lanczosem w CUDA. VAAPI używa trybu HQ skalera sterownika. Nieznane filtry nie są usuwane: pozostają na CPU, a obraz nadal koduje sprzętowy enkoder. Montaż i ochrona audio z FIX2 pozostają aktywne. Szczegóły ścieżki pojawiają się w dzienniku i statusie.

Po błędzie dekodowania lub filtra GPU program najpierw ponawia z dekodowaniem CPU i tym samym enkoderem GPU. Dopiero gdy zawiedzie sam enkoder, Auto próbuje następnego. Jawny wybór GPU zgłasza błąd, gdy dany enkoder nie działa. Zatrzymanie nie uruchamia awaryjnej konwersji.

## Czcionki

Zachowano rodzinę i rozmiary interfejsu 2.6.17: DejaVu Sans 10 pkt, tekst pomocniczy 9 pkt, dotychczasowe nagłówki. W AppImage wymieniono Tk 9.0.4 na kompilację z Xft/fontconfig, bez zmiany wersji Tcl/Python. Dołączono DejaVu Sans i wariant bold. Biblioteka została zbudowana przeciw bibliotekom Debian 12 i nie ma zależności od katalogu stanowiska budowania. Samo ustawienie nazwy fontu w Pythonie nie rozwiązywało regresji.

## Ograniczenia testu

Środowisko testowe nie ma fizycznej GTX 1050, Intel HD 630 ani Iris Xe. Nie potwierdzono wydajności ani natywnego kodowania na tych kartach. Testy poleceń, wyboru i ponawiania używają kontrolowanych wyników prób. Rzeczywiste próby sprzętu wykona aplikacja na komputerze użytkownika. Małe bufory ograniczają zużycie VRAM, ale nie gwarantują zmieszczenia każdego materiału 4K w 2 GB.

Jakość: CPU CRF, NVIDIA CQ/VBR, VAAPI CQP/VBR, QSV dotychczasowe ICQ/CQP/VBR. Sprzętowy rozmiar docelowy nadal używa jednego przebiegu i jest przybliżony; CPU zachowuje dwa przebiegi. Zbudowano samodzielny EXE Windows x64; jego natywnego startu nie testowano.

Dokumentacja implementacji: [NVIDIA FFmpeg](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/ffmpeg-with-nvidia-gpu/index.html), [filtry FFmpeg](https://ffmpeg.org/ffmpeg-filters.html), [Tk 9.0.4](https://github.com/tcltk/tk/tree/core-9-0-4).


## Wyniki weryfikacji wspólnego wydania

- 28/28 testów kodu, w tym wybór QSV na Windows, NVENC przed Intelem na Linuksie, Main10/hvc1 i zachowanie filtrów.
- Dodano jawny wybór dekodera QSV oraz izolację wyników prób enkodera: błąd jednego filmu nie wyłącza dekodowania GPU dla kolejnych pozycji.
- Początkowa kompilacja AppDir tej wersji zaliczyła 95/95 kontroli programu, GUI, TkDnD, fontów, montażu i napisów. Późniejsze zmiany dotyczą wyboru dekodera GPU, cache prób oraz przygotowania Windows.
- Odświeżony gotowy AppImage ponownie przeszedł rzeczywistą konwersję z czystym PATH: HEVC Main10, hvc1, audio, polskie napisy i ścieżki ze znakami narodowymi.
- Zachowano wcześniejsze testy AC3 i niezmienności obrazu podczas naprawy MKV.
- Gotowy EXE: PE64 GUI, zasób CAB Windows SetupAPI, niezależne rozpakowanie i porównanie sum wszystkich **1808 plików**, dokładna zgodność źródła z testowanym kodem i poprawna składnia Pythona. Launcher zależy wyłącznie od systemowych DLL Windows.

**Natywnego uruchomienia gotowego EXE na Windows ani sprzętowego kodowania na fizycznych kartach NVIDIA/Intel nie testowano w środowisku budowania.** Kontrola struktury EXE nie jest potwierdzeniem działania GUI na Windows. Paczki oznaczono TEST; rzeczywiste próby GPU wykona aplikacja na komputerze użytkownika.

## Pliki i sumy kontrolne

- Konwerter_Wideo_2_6_19_GPU_FONT1_Windows_x64_TEST.exe: 214936576 B; SHA-256 `5b97b8d11518068d9183276aec52d69402952bb91ef41bcdaf69b4c89619d2a7`.
- Konwerter_Wideo_2_6_19_MX_GPU_FONT1_x86_64_TEST.AppImage: 307706360 B; SHA-256 `fc2ef40942fa2fe0a6826012d90384b5ad0de828bac99dd67b33880241e72b0c`.
