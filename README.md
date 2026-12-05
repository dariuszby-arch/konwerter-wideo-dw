# Konwerter Wideo DW — 2.6.18 GPU FIX2

Graficzny konwerter wideo dla Windows i Linuksa: FFmpeg, Intel Quick Sync, H.264/H.265, HEVC 8/10-bit, wybór ścieżek audio, SRT/ASS i teletekst, normalizacja dźwięku oraz montaż.

**Zachowana baza FIX2 z 5 grudnia 2026. Użytkownik potwierdził poprawny dźwięk.** Źródło aplikacji odpowiada dokładnie przekazanemu i sprawdzonemu plikowi FIX2. Kolejne zmiany powinny otrzymywać osobne oznaczenia.

## Uruchomienie ze źródeł

Wersja testowana: Python 3.12. Zainstaluj pakiety, a następnie uruchom program:

```bash
python -m pip install -r requirements.txt
python Konwerter_Wideo.py
```

Potrzebne są tkinter oraz FFmpeg i FFprobe. Na Debianie/MX Linux tkinter dostarcza pakiet `python3-tk`. Narzędzia FFmpeg mogą leżeć obok pliku Python, w podkatalogu `bin` lub w PATH; można też wskazać je w programie. Teletekst wymaga FFmpeg z dekoderem libzvbi. Sterownik Intel jest potrzebny do QSV; w trybie Auto program wraca na CPU, gdy QSV nie działa.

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

[Raport testów](docs/TESTY.md) zawiera zakres wykonanych kontroli. Pełny test samodzielnego AppDir Linux zaliczył 95 kontroli; sprawdzono również gotowy AppImage, ochronę audio, naprawę MKV, identyczność pakietów obrazu i zachowanie SRT. Sam kod aplikacji pozostał niezmieniony przy przygotowaniu tego repozytorium.

EXE Windows był kompilowany i sprawdzony pod względem struktury oraz zawartości. Natywnego startu EXE i nowych parametrów na fizycznym Intel GPU nie testowano w środowisku budowania. Potwierdzenie użytkownika dotyczy dźwięku; forma ostatniego uruchomienia nie została jednoznacznie wskazana.

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
python tests/reproduce_downmix.py
python tests/integration_fix2.py
```

Dwa ostatnie polecenia wymagają FFmpeg/FFprobe obsługujących użyte filtry i kodery (w bazowych testach: FFmpeg 9.1). Można ustawić zmienne `FFMPEG` i `FFPROBE`. Próbki syntetyczne są generowane w `tests/work`. Pełny test programu z GUI: `python Konwerter_Wideo.py --self-test raport.json`.

Szczegóły: [naprawa audio](docs/FIX2.md), [zachowana baza](docs/BAZA_FIX2.md), [pakowanie](packaging/reference/README.md).
