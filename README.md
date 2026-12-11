# Konwerter Wideo DW — 2.6.23 GPU AV FIX1

Graficzny konwerter wideo dla Windows i Linuksa: FFmpeg, Intel Quick Sync, H.264/H.265, HEVC 8/10-bit, wybór ścieżek audio, SRT/ASS i teletekst, normalizacja dźwięku oraz montaż.

**Wersja testowa Windows i MX Linux, priorytet: synchronizacja GPU 2PASS.** Zachowuje wspólny zegar obrazu i audio do końcowego zapisu, zamiast zerować je niezależnie. Usuwa odtworzoną zmianę początku A/V około 0,39 s w TS. Dla przeplotu odróżnia tempo pól od tempa klatek, a kontrola GPU porównuje rzeczywiste timestampy pakietów, także na końcu MKV. Testy sygnałów audio oraz wszystkich klatek przeszły z FFmpeg 5.1.9 i dołączonym FFmpeg. Nie przetestowano fizycznego GPU ani natywnego Windows; wynik użytkownika wymaga potwierdzenia. Jakość obrazu pozostaje otwartym zgłoszeniem.

Zachowano ciągły odczyt FIX1, analizę całego filmu i podział bitrate, 10-bit, fonty Tk/Xft oraz zmiany finalizacji FIX2. Szczegóły: [synchronizacja AV FIX1](docs/GPU_AV_FIX1_2623.md), [wcześniejsza finalizacja](docs/GPU_2PASS_FIX2_2622.md), [naprawa odczytu](docs/GPU_2PASS_FIX1_2621.md). Kod jest w gałęzi `fix/gpu-av-clock-2.6.23`. Brak potwierdzonego rozwiązania jakości ani zatrzymania na dyskach użytkownika; dalsze priorytety: najpierw A/V, potem jakość i postęp.

## Zasada kolejnych wydań

Każda nowa wersja Konwertera Wideo DW jest przygotowywana równocześnie dla **MX Linux x86_64 (AppImage)** i **Windows x64 (jeden samodzielny EXE)**, z tym samym numerem wersji. Jest to stałe wymaganie użytkownika z 10 grudnia 2026. Wspólne źródła mają zachować poprawki audio, MKV i głębi koloru na obu systemach; akceleracja jest dobierana do platformy. Ograniczenia testów sprzętowych podaje się oddzielnie dla każdej paczki.

## Uruchomienie ze źródeł

Wersja testowana: Python 3.12. Zainstaluj pakiety, a następnie uruchom program:

```bash
python -m pip install -r requirements.txt
python Konwerter_Wideo.py
```

Potrzebne są tkinter oraz FFmpeg i FFprobe. Na Debianie/MX Linux tkinter dostarcza pakiet `python3-tk`. Narzędzia FFmpeg mogą leżeć obok pliku Python, w podkatalogu `bin` lub w PATH; można też wskazać je w programie. Teletekst wymaga FFmpeg z dekoderem libzvbi. Sterownik Intel jest potrzebny do QSV; Auto w MX Linux sprawdza kolejno NVIDIA, VAAPI, QSV i CPU; na Windows preferuje QSV. Ręczny wybór GPU zgłasza przyczynę niedostępności.

Gotowe wersje EXE i AppImage zawierają Python, FFmpeg, FFprobe i biblioteki. Nie są przechowywane jako duże pliki w historii Git. Ich nazwy i sumy kontrolne znajdują się w [SHA256SUMS.txt](checksums/SHA256SUMS.txt). Ten zapis repozytorium obejmuje źródła, dokumentację, testy i materiały odniesienia do pakowania.

## Najważniejsze zmiany FIX2

- Ochrona bufora normalizatora AC3/E-AC3 przy zmianach metadanych miksowania: bez utraty początku dźwięku.
- Sprawdzenie rzeczywistego trybu jakości QSV. Gdy starszy FFmpeg pomija ICQ, program testuje jawne CQP i odpowiednio opisuje użyty tryb.
- **Dźwięk → Napraw audio w gotowym MKV…**: ponowne przetworzenie audio z oryginału, kopiowanie już zakodowanego obrazu i napisów, osobny wynik.
- Samodzielny EXE Windows x64 i AppImage Linux x86_64 oraz zachowana obsługa SRT/teletekstu.

## Rozmiar, jakość i szybkość — GPU 2PASS od 2.6.20

Nowa wersja testowa Windows/MX wprowadza analizę **całego filmu**, przed kodowaniem GPU do docelowego rozmiaru. `NVENC multipass` jest mechanizmem pojedynczej klatki i nie realizuje analizy całego filmu. QSV/NVENC/VAAPI nie dostają statystyk x264/x265.

| Ustawienie | CPU x264/x265 | GPU QSV / NVENC / VAAPI |
| --- | --- | --- |
| Docelowy rozmiar | Natywne dwa przebiegi kodeka | Analiza CQP całego filmu, podział budżetu, kodowanie oryginału fragmentami |
| Stała jakość | CRF | Dotychczasowe CQ / ICQ / CQP |
| Pierwszy etap GPU | — | Tymczasowy obraz CQP 24; statystyki pakietów, czasów i złożoności |
| Drugi etap GPU | — | Zróżnicowany bitrate fragmentów na podstawie analizy; łączenie bez rekompresji |

Nowa ścieżka GPU 2PASS obsługuje **CFR**. Dokładny montaż oraz VFR zachowują natywne dwa przebiegi CPU w trybie Auto, z jawnym komunikatem. Ręczny GPU zgłasza ograniczenie zamiast zmieniać rytm klatek.

Dźwięk i napisy są przetwarzane na wspólnej osi czasu, bez osobnego kodowania audio każdego fragmentu. Budżet uwzględnia wszystkie wybrane ścieżki oraz rezerwę kontenera. Rozmiar nadal jest przybliżony; kontrola długości, klatek, ścieżek i synchronizacji poprzedza zapis. GUI pokazuje przebiegi 1/2 i 2/2. Każdy enkoder pracuje kolejno, bez równoległych sesji fragmentów. Zachowano tryb 2 GB VRAM.

**Nowy tryb jest testowy.** Weryfikacja bez sprzętu potwierdza planowanie i kompletność obrazu, nie jakość konkretnego GPU. Nie jest to natywne globalne 2-pass kodeka sprzętowego ani gwarancja jakości x265. Potrzebne jest miejsce na analizę CQP i zakodowane fragmenty. Filtry CFR zależne od czasu zachowują pełny kontekst w jednym ciągłym dekodowaniu, bez powtarzania wcześniejszych klatek. Ręczny GPU zgłasza błąd; Auto może ponowić zadanie innym GPU lub CPU z podaniem przyczyny. Szczegóły: [GPU 2PASS](docs/GPU_2PASS_2620.md).

## Testy i ograniczenia

[Raport testów](docs/TESTY.md) zawiera zakres wykonanych kontroli. Pełny test samodzielnego AppDir Linux zaliczył 95 kontroli; sprawdzono również gotowy AppImage, ochronę audio, naprawę MKV, identyczność pakietów obrazu i zachowanie SRT. Nowa wersja zaliczyła 26 testów jednostkowych, 95 kontroli AppDir i próby gotowego AppImage; raporty `reports/mx-*.json` dokumentują zakres testów. Raport FIX2 opisuje wcześniejszą bazę.

EXE Windows był kompilowany i sprawdzony pod względem struktury oraz zawartości. Natywnego startu EXE i nowych parametrów na fizycznym Intel GPU nie testowano w środowisku budowania. Potwierdzenie użytkownika dotyczy dźwięku; forma ostatniego uruchomienia nie została jednoznacznie wskazana.

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
python tests/reproduce_downmix.py
python tests/integration_fix2.py
```

Dwa ostatnie polecenia wymagają FFmpeg/FFprobe obsługujących użyte filtry i kodery (w bazowych testach: FFmpeg 9.1). Można ustawić zmienne `FFMPEG` i `FFPROBE`. Próbki syntetyczne są generowane w `tests/work`. Pełny test programu z GUI: `python Konwerter_Wideo.py --self-test raport.json`.

Szczegóły: [naprawa audio](docs/FIX2.md), [zachowana baza](docs/BAZA_FIX2.md), [pakowanie](packaging/reference/README.md).
