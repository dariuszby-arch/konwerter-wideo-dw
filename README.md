# Konwerter Wideo DW — 2.6.19 MX GPU FONT1

Graficzny konwerter wideo dla Windows i Linuksa: FFmpeg, Intel Quick Sync, H.264/H.265, HEVC 8/10-bit, wybór ścieżek audio, SRT/ASS i teletekst, normalizacja dźwięku oraz montaż.

**Wersja testowa dla MX Linux z 10 grudnia 2026.** Dodano NVIDIA NVENC/NVDEC, VAAPI, sprzętowe skalowanie, diagnostykę kart i tryb dla 2 GB VRAM. Naprawiono Tk/Xft w AppImage, przywracając DejaVu Sans. Zachowano poprawki audio i MKV z FIX2. Szczegóły uruchomienia, testów i ograniczeń: [MX GPU FONT1](docs/MX_GPU_FONT1.md).

Potwierdzona baza FIX2 pozostaje w historii w commicie `ce21a4b`. Nowa wersja jest rozwijana w osobnej gałęzi.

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

## Rozmiar, jakość i szybkość

| Ustawienie | CPU x264/x265 | Intel QSV |
| --- | --- | --- |
| Docelowy rozmiar | Dwa przebiegi | Jeden przebieg VBR, rozmiar przybliżony |
| Stała jakość | CRF | ICQ lub sprawdzone CQP |
| Szybkość wyniku | Preset kodowania | Preset QSV; w potwierdzanej konfiguracji `slow` |

Pole jakości można zmieniać po wybraniu **Stała jakość (CRF / ICQ)**. W trybie docelowego rozmiaru oraz podczas kodowania jest nieaktywne. Pole szybkości analizy pierwszego przebiegu dotyczy dwóch przebiegów CPU.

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
