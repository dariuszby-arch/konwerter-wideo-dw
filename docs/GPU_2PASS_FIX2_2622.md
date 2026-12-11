# GPU 2PASS FIX2 — 2.6.22

## Zgłoszenie i granice diagnozy

MX Linux, MP4 około 44 minut, enkoder ustawiony na Auto, cel 500 MB. Pierwszy przebieg wskazywał 44×, drugi 11×, FPS stale 0. Po drugim przebiegu etap „Łączenie obrazu bez rekompresji; dźwięk i napisy” nie kończył się; użytkownik przerwał zadanie. Materiał nie zawierał napisów.

Dostarczony później dziennik potwierdza NVIDIA H.264 NVENC, preset p5, bufory 8, lookahead 0, B-frames 0; NVDEC/CUDA skaluje do szerokości 1280, CFR 25. Są 259 fragmenty, ostatni kończy się przy 2581,960 s. Końcowe fragmenty 10 s zajmują około 0,94–0,95 s — wskazanie około 10,5× jest rzeczywiste. Ścieżka drugiego przebiegu korzystała z bezpośredniego seek, a nie ciągłego potoku FIX1. Program uruchamiał `/usr/bin/ffmpeg`. Końcowa komenda kopiuje wideo do MKV na zewnętrznym DAS, ponownie czyta audio MP4 z innego dysku, stosuje aresample + dynaudnorm + alimiter i koduje AAC 96 kb/s. `-sn` wyłącza napisy. W tej próbie nie ma MP4 faststart. Nie wiadomo jeszcze, w którym miejscu proces faktycznie się zatrzymał ani jak długo pozostawał bez postępu.

W syntetycznej próbie MP4 44 min, 96×64, 25 FPS, 66 000 klatek, AAC, bez napisów, 264 fragmenty, z programowym zastępstwem GPU, 2.6.21 zakończył łączenie. Nie odtworzono zatrzymania użytkownika. Jednocześnie potwierdzono 266 zdarzeń FPS=0.00 oraz przenoszenie zegara kodowania do łączenia. Wynik nie dowodzi szybkości ani sprawności fizycznych GPU.

## Zmiany

- FPS: rzeczywista liczba przetworzonych klatek podzielona przez czas pracy. W drugim przebiegu licznik klatek obejmuje ukończone fragmenty; nie resetuje się co 10 sekund. Dla analizy i drugiego przebiegu tempo korzysta z klatek i ustalonego CFR.
- Łączenie ma osobny zegar i zakres postępu 95–99%. Kopiowanie pakietów nie jest kodowaniem klatek, więc nie pokazuje fikcyjnego FPS enkodera. Widać czas etapu i przyrost pliku nawet między komunikatami FFmpeg.
- Napisy są wymieniane w nazwie etapu wyłącznie, gdy zostały wybrane. Liczby ścieżek audio i napisów są zapisywane do dziennika.
- Rozdzielono etapy łączenia, przenoszenia indeksu MP4 faststart oraz kontroli liczby klatek i długości. Zachowano faststart i kontrolę kompletności.
- Podczas łączenia obraz jest kopiowany z gotowych fragmentów; w prostym torze wyłączono dekodowanie obrazu oryginału na wejściu. Oryginał nadal dostarcza wybrane audio/napisy oraz metadane. Nie dodano `-shortest` ani obcinania dłuższego audio.
- Błąd łączenia, zapisu lub końcowej kontroli nie jest już traktowany jako awaria dekodera GPU. Auto nie powtarza wtedy kodowania całego filmu na kolejnych urządzeniach. Ponowienie po rzeczywistym błędzie GPU podczas kodowania pozostaje.
- Zabezpieczenie dotyczy 300 sekund **bez zmiany** liczników pakietów/czasu oraz rozmiaru/czasu modyfikacji pliku; nie całkowitego czasu łączenia. Przy rzeczywistym braku postępu proces jest zatrzymywany i wynik nie jest publikowany. Nie zastępuje to ustalenia przyczyny zawieszenia na komputerze użytkownika. Anulowanie działa także podczas oczekiwania na brakujący postęp.

## Weryfikacja

Testy `test_gpu_finalize.py` obejmują krótkie kodowanie, skumulowane klatki/FPS, niezależny zegar łączenia, rzeczywiste zatrzymanie nieaktywnego procesu, anulowanie, MP4 bez audio/napisów, MP4 z audio bez napisów, zachowanie metadanych i A/V oraz brak ponawiania Auto po błędzie finalizacji. Pozostałe testy zachowują kontrolę P010, filtrów zależnych od czasu, liczby klatek i awarii potoku. Raporty są w `reports/gpu-finalize-*`.

Testowy materiał 44 min zakończył oba przebiegi i łączenie; zawiera dokładnie 66 000 klatek i jedno audio bez napisów. Programowe zastępstwo enkodera, mała rozdzielczość i brak fizycznego GPU oznaczają, że czasu próby nie wolno traktować jako prognozy dla filmu użytkownika.

Sprawdzono też FFmpeg 5.1.9-0+deb12u1 z Debian 12 i schemat końcowej komendy użytkownika: 264 fragmenty, MP4 → MKV, ta sama normalizacja i AAC 96 kb/s, brak napisów. Zarówno stary, jak i zmieniony wariant zakończyły zapis z 66 000 klatek. Ponownie nie odtworzono zatrzymania; wynik nie dowodzi naprawienia przypadku użytkownika. Próba nie używała jego dysków, pliku ani fragmentów wytworzonych przez fizyczny NVENC.

## Nowe zgłoszenie jakości — nadal otwarte

Użytkownik ocenił obraz po kompresji jako bardzo zły. Cel 500 MB dla 2581,960 s, rezerwa 1% i jedno audio 96 kb/s oznaczają około 1438 kb/s średniego budżetu wideo. Końcowe logowane przydziały to około 500–950 kb/s, zgodne z dolnym ograniczeniem algorytmu 35% średniej, ale nie są dowodem dobrej jakości. Nie wiemy jeszcze, czy chodzi o utratę szczegółów/bloki, czy uszkodzenia obrazu przy łączeniu. Brak próbki i porównania z CPU 2PASS przy tym samym budżecie.

2.6.22 poprawia liczniki, finalizację i obsługę błędów; nie zmienia wag przydziału bitrate ani ustawień jakości NVENC. Nie wolno przedstawiać jej jako potwierdzonej poprawy jakości. Następna praca: porównać ten sam 30–60 s fragment ruchu (oryginał, GPU i natywny CPU 2PASS z równoważnym bitrate), sprawdzić klatki na granicach fragmentów, rzeczywisty bitrate oraz wsparcie/proby B-frames H.264, AQ i lookahead na GTX 1050 przy zachowaniu limitu VRAM. Dobór parametrów wymaga testu urządzenia; nie przenosić automatycznie B-frames H.264 do HEVC na Pascalu. Nie zmieniać bez porównania jakości progów 35–300% ani nie obiecywać przewagi tego mechanizmu nad pełnym 2PASS kodeka.

Jeżeli ustawienia zawierają ręczny `/usr/bin/ffmpeg`, ma on pierwszeństwo przed dołączonym narzędziem. Aby użyć wersji z AppImage, wyczyścić pola FFmpeg i FFprobe w „Programy”, następnie nacisnąć „Wykryj automatycznie” i „Sprawdź programy”. Nie nadpisano ręcznych preferencji użytkownika.

Do potwierdzenia na MX: odtworzyć tę samą próbę, zapisać „Faktyczny enkoder”, ostatnie polecenie FFmpeg, etap końcowy, ostatni czas materiału, przyrost MB i pełny dziennik. Nadal potrzebna jest próba na fizycznym GPU oraz natywnym Windows. Obie paczki zawierają własny FFmpeg, FFprobe, Python i Tk; zachowano czcionki.
