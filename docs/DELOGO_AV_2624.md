# Konwerter Wideo DW 2.6.24 — DeLogo i stan kontroli A/V

Podstawa: gałąź `fix/av-review-status-2.6.24`, commit `9976dc87c7dd8f35f1c52e385845ee019402734a`; zachowuje poprawkę wspólnego zegara 2.6.23. Zakres wynika z zapisanych ustaleń 12 grudnia 2026 (`DW_wnioski_i_plan_WORK_2026-12-12.md`) oraz stanu prac 11 grudnia.

## DeLogo

W poprzedniej ścieżce DeLogo powodowało także przeniesienie skalowania Lanczos na CPU. Dla obsługiwanego łańcucha nowe przetwarzanie zachowuje kolejność: dekoder CPU lub NVDEC → DeLogo CPU w rozmiarze wejścia → upload → skalowanie CUDA z tym samym algorytmem → NVENC. Filtry crop i warunki enable pozostają przed skalowaniem. Nie ma zmiany Lanczos na bilinear. Nieobsługiwane łańcuchy pozostają w istniejącej ścieżce CPU z zachowaniem filtrów.

Program wykonuje krótkie rzeczywiste próby CPU decode i NVDEC na filmie, w pełnej rozdzielczości, z tym samym filtrem i QP24. Wybiera szybszy działający wariant. Próbki mają do 75 klatek, limit 20 s i możliwość anulowania; liczba klatek nie ogranicza właściwego eksportu. To przybliżony wybór z krótkiej próby, nie gwarancja szybkości całego filmu. Przy awarii hybrydy działa jawny fallback na dotychczasowe filtry CPU. Drugi etap z DeLogo zachowuje jeden ciągły odczyt, także dla enable zależnego od czasu; nie przewija ponownie prefiksów dla każdego fragmentu.

Osobne pole „Wątki filtrów” ma domyślnie 2; 0 oznacza Auto FFmpeg. Nie jest powiązane z limitem wątków kodera. Takie ustawienie jest przekazywane w analizie, kodowaniu i ciągłym odczycie.

**Ograniczenie precyzji:** standardowy filtr DeLogo FFmpeg 5/8 obsługuje formaty planar 8-bit. Program nie podpisuje obróbki przez ten filtr jako zachowującej 10-bit: przy docelowej głębi 10-bit zgłasza ograniczenie, zanim rozpocznie konwersję. Można jawnie wybrać 8-bit lub wyłączyć DeLogo. Inne ścieżki nadal zachowują HEVC Main10/P010 i hvc1. Nie implementowano własnego filtra CUDA ani redukcji precyzji w ukryciu.

## Dwa silniki w jednym pliku programu

Zakładka Programy: Auto / FFmpeg 5 / FFmpeg 8 / Własne ścieżki. Pakiety zawierają oba lokalne silniki i odpowiadające FFprobe. Nie wymagają pobierania w czasie pracy. Weryfikowane są wersje oraz SHA-256 plików według osadzonego manifestu. Ręczne, działające ścieżki systemowe są zachowane w Auto; wybranie FFmpeg 5 lub 8 przełącza na dołączoną parę. Aby Auto porównywało obie dołączone wersje, pola nie mogą wskazywać działającej zewnętrznej pary.

Auto porównuje dostępne ścieżki NVIDIA na krótkiej próbce źródła, zamiast zakładać przewagę nowej wersji. Dla innych enkoderów lub braku porównywalnych prób wybiera dostępny FFmpeg 8, z wyraźnym komunikatem o braku pomiaru porównawczego. Właściwe dwa etapy, łączenie i kontrola jednego filmu używają tej samej wybranej pary. Dziennik wskazuje pełne ścieżki, dekoder, filtry, enkoder, wątki i wyniki prób.

| Pakiet | Rodzina 5 | Rodzina 8 |
|---|---|---|
| MX Linux | Debian 5.1.9-0+deb12u1, prywatne zależności z działającej paczki | n8.1.4-18-g22b33bc196-20261211, FFmpeg-Builds GPL Linux64 |
| Windows x64 | Gyan 5.1.2 full build | FFmpeg-Builds n8.1 GPL Win64 z 11.12.2026 |

Windows 5.1.2 nie jest tożsamy z przetestowanym na MX FFmpeg 5.1.9. Nie wykonano natywnego uruchomienia Windows ani pomiarów jego GPU. Na obu platformach odczyt teletekstu używa prywatnego FFmpeg 5, ponieważ dołączone FFmpeg 8 nie zawiera libzvbi. Zachowano wspólne przesunięcie timestampów napisów. Nie zmienia to silnika obu etapów obrazu ani końcowego audio.

## Kontrola A/V

Rozbieżność timestampów początku lub końca nadal jest wykrywana przy tych samych tolerancjach; nie zmieniono zegara ani ustawień audio. Gdy plik ukończono, przeszedł pozostałe kontrole, a jedynym problemem jest taki pomiar, wynik otrzymuje stan „100% · Do sprawdzenia A/V”, kolor ostrzeżenia i oddzielny licznik. Plik `DO_SPRAWDZENIA_...` pozostaje dostępny do odtworzenia. Nie oznacza to potwierdzenia synchronizacji treści.

Brak ścieżki, skrócony obraz, awaria FFmpeg, problem zapisu i brak kandydata pozostają błędami. W mieszanej kolejce błąd ma pierwszeństwo. Kody worker: 0 — sukces; 1 — błędy plików; 2 — błąd fatalny; 3 — kompletne wyniki wymagające oceny; 130 — anulowanie. Status, ścieżka i komunikat są zapisywane z kolejką.

## Sprawdzenie na komputerze użytkownika

1. Zachować poprzednią działającą paczkę. Uruchomić 2.6.24 i ten sam film APO Summicron.
2. W Programach wybrać FFmpeg 8, w Konwersji NVIDIA NVENC, wyjście 8-bit, filtr DeLogo i dotychczasowy Lanczos. Zachować preset, rozmiar i ustawienia audio; filtry: 2 wątki.
3. W logu sprawdzić `DeLogo CPU → Lanczos CUDA → NVENC` oraz drugi etap z jednym ciągłym odczytem. Osobno porównać Auto i FFmpeg 5 oraz próbę bez DeLogo.
4. Zmierzyć rzeczywisty zapis do pliku, oba etapy, czas, FPS, rozmiar i użycie VRAM. Obejrzeć obszar DeLogo oraz resztę obrazu. Odsłuchać początek, środek i koniec.
5. Powtórzyć krótki pełny TS „Familiada”. Status A/V nie może sam przestawić dźwięku. Gdy wynik ma stan do sprawdzenia, ocenić treść, nie sam timestamp.

Wcześniejszy wynik użytkownika ok. 16,4×/410 FPS dotyczył 120 s z wyjściem null na GTX 1050. Nie jest pomiarem nowego programu. Brak sprzętowego testu GPU w środowisku budowania uniemożliwia deklarację poprawy FPS, jakości NVENC oraz szczytowej VRAM na karcie 2 GiB.

GPU 2PASS pozostaje dwoma etapami aplikacji: analizą całego filmu i kodowaniem oryginalnego obrazu z bitrate dobieranym dla fragmentów. Nie jest to globalny natywny 2-pass kodeka NVENC. Nie zmieniono algorytmu podziału bitrate ani korekty budżetu; wcześniejsze przekroczenie celu 500 MB pozostaje odrębnym zadaniem.

## Wyniki weryfikacji tego wydania

- 73/73 testy kodu z dołączonym FFmpeg 8.1.4, w tym dokładne porównanie pikseli DeLogo i testy przekierowania teletekstu. Przeszła także osobna grupa 9/9 testów GPU 2PASS z enkoderem zastępczym.
- Nowa próba: wszystkie 530 klatek z DeLogo `enable=between(t,5,16)` oraz Lanczos są identyczne z niezależnym przetworzeniem z tym samym formatem NV12. Trzy fragmenty, jeden proces filtrowania w drugim etapie. To test sterowania i filtrowania CPU z zastępstwem GPU, nie pomiar CUDA/NVENC.
- 4/4 testy osi czasu TS z FFmpeg 5.1.9; rzeczywiste sygnały dźwiękowe oraz zgodność klatek.
- 95/95 kontroli przenośnego AppDir: GUI, TkDnD, audio, montaż, napisy, teletekst i pozostałe funkcje.
- 5/5 scenariuszy integracyjnych ze sprzętowym enkoderem zastąpionym programowym.
- Rzeczywisty worker obu dołączonych silników MX: dwa przebiegi CPU z DeLogo i Lanczos, po 50 klatek, audio i zachowanie tej samej wersji między przebiegami.
- Rzeczywisty AppImage: HEVC Main10/hvc1, audio, polskie SRT i zgodność osadzonego źródła. Rzeczywiste okno Tk: pomarańczowy status review, 100%, osobne podsumowanie i zapis/odczyt kolejki.
- EXE: PE64 GUI, weryfikacja 1814 plików CAB, manifestów obu silników, składni i identyczności głównego źródła. Natywnego Windows nie uruchomiono.

Raporty maszynowe są w `reports/*2624.json`. Pierwsza próba dodatkowego testu pikseli porównywała inne formaty wyjściowe skalowania (planarny YUV420P vs NV12); referencję dopasowano do rzeczywistego toru NV12, nie zmieniając kodu programu ani tolerancji porównania. Wszystkie piksele są porównywane dokładnie. Poprawiono też ścieżki narzędzi testowych na bezwzględne, ponieważ FFmpeg jest uruchamiany w osobnym katalogu roboczym.
