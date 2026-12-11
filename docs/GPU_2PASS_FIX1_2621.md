# GPU 2PASS FIX1 — 2.6.21, Windows i MX Linux

## Problem i poprawka

Użytkownik zgłosił ten sam objaw na dwóch filmach w MX Linux: szybki pierwszy przebieg i początek drugiego, a po połowie drugiego spadek poniżej 1×. W 2.6.20 ścieżka bez bezpiecznego seek ponownie dekodowała i filtrowała wcześniejsze klatki przed każdym następnym fragmentem. Koszt narastał wraz z pozycją w filmie. Nie znamy jeszcze faktycznego enkodera ani parametrów obu prób użytkownika; wada kodu jest potwierdzona, ale jej udział w całym zgłoszonym spadku trzeba potwierdzić na jego komputerze.

Wersja 2.6.21 w tym wariancie uruchamia **jeden ciągły dekoder i tor filtrów dla całego drugiego przebiegu**. Kolejne zadania enkodera GPU pobierają z potoku dokładnie swoją liczbę klatek. Nie ma ponownego odczytu wcześniejszych fragmentów ani surowego pliku pośredniego na dysku. Bezpieczna ścieżka bezpośredniego seek dla prostego toru GPU pozostaje dostępna.

Potok NV12/P010 przenosi wartości 8/10-bit. Na klatkach przywracane są SAR i dostępne metadane kolorów, ponieważ rawvideo nie zawiera tych informacji. Pierwszy przebieg analizy i podział bitrate pozostają bez zmian. Film wynikowy nadal powstaje z oryginału, a nie ze stratnego zapisu analizy.

Po błędzie lub anulowaniu zatrzymywane są procesy kodowania i odczytu. Przedwczesny koniec i niezerowy kod zakończenia dekodera nie pozwalają opublikować niekompletnego wyniku. Bufor transmisji Pythona ma najwyżej 1 MiB na operację; FFmpeg i sterowniki mają własne dodatkowe bufory. Nie jest to pomiar VRAM ani gwarancja zmieszczenia każdego materiału w 2 GB. Zachowano dotychczasowe ograniczenia buforów NVENC.

## Postęp i diagnostyka

Prędkość przebiegu 2/2 w GUI uwzględnia średnią z całego drugiego przebiegu, bez restartowania pomiaru dla każdego fragmentu. Dziennik zawiera:

- `Drugi przebieg: jeden ciągły odczyt i filtrowanie źródła` — aktywna poprawiona ścieżka;
- `gpu_second_pass_io`, `mode=continuous`, `source_reads=1` — zdarzenie techniczne;
- `GPU 2PASS fragment ...` — liczba klatek, czas materiału, czas pracy i szybkość fragmentu;
- `gpu_stream_decode_complete` — potwierdzenie kompletnej liczby klatek odczytu.

Audio jest przetwarzane ciągle przy końcowym łączeniu. Odczyt źródła do audio jest osobnym, pojedynczym zadaniem i nie oznacza powrotu do powtarzania dekodowania wideo.

## Sprawdzenia

40 testów kodu obejmuje ciągły odczyt i pełną zgodność pikseli po filtrze zależnym od czasu, trzy powtórzenia anulowania podczas transmisji, awarię enkodera, przedwczesny koniec i niezerowe zakończenie dekodera oraz dokładne zachowanie dolnych bitów P010, SAR i kolorów. Testy bez sprzętu stosują jawne programowe zastępstwo enkodera. Nie potwierdzają działania fizycznego QSV/NVENC/VAAPI.

`reports/gpu-stream-benchmark.json` zapisuje kontrolne porównanie 2.6.20 i 2.6.21: syntetyczny film 90 s, 2250 klatek, ten sam filtr i programowy enkoder. Liczba zadań dekodowania wideo w drugim przebiegu zmieniła się z 9 na 1. Wszystkie zdekodowane piksele obu wyników są identyczne. Czasy w tym raporcie są pomiarem w środowisku roboczym, a nie prognozą szybkości karty użytkownika. Nie gwarantujemy >1× na każdym materiale.

Pozostałe raporty `gpu-stream-*` opisują integrację, kompletny AppDir, rzeczywisty AppImage i kontrolę zawartości EXE. Kontrola PE/CAB nie jest natywnym uruchomieniem Windows. Nowy tryb wymaga próby na fizycznych kartach użytkownika.

## Użycie i zachowane ograniczenia

W obu systemach zachowano samodzielny plik z Pythonem, FFmpeg i FFprobe. Ustaw ten sam docelowy rozmiar, kodek, preset i głębię co w poprzedniej próbie. W MX pozostaw tryb **Oszczędny (2 GB)** dla GTX 1050. Sprawdź `Faktyczny enkoder`, tryb odczytu oraz czasy fragmentów przed i po połowie drugiego przebiegu. Zachowaj porównywalny dziennik obu prób.

GPU 2PASS wciąż obsługuje CFR. Dokładny montaż/VFR używa dwóch przebiegów CPU w Auto, a ręczny GPU zgłasza ograniczenie. Tryb stałej jakości pozostaje bez zmian. Poprawka nie jest natywnym globalnym 2-pass kodeka sprzętowego i nie jest wyłącznie NVENC multipass klatki.
