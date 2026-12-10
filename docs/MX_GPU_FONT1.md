# Konwerter Wideo DW 2.6.19 MX GPU FONT1

Wersja z 10 grudnia 2026 oparta na zachowanej bazie 2.6.18 GPU FIX2.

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

Jakość: CPU CRF, NVIDIA CQ/VBR, VAAPI CQP/VBR, QSV dotychczasowe ICQ/CQP/VBR. Sprzętowy rozmiar docelowy nadal używa jednego przebiegu i jest przybliżony; CPU zachowuje dwa przebiegi. Natywnego EXE Windows tej wersji nie budowano.

Dokumentacja implementacji: [NVIDIA FFmpeg](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.0/ffmpeg-with-nvidia-gpu/index.html), [filtry FFmpeg](https://ffmpeg.org/ffmpeg-filters.html), [Tk 9.0.4](https://github.com/tcltk/tk/tree/core-9-0-4).
