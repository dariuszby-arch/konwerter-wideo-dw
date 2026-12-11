# GPU AV FIX1 — 2.6.23, test Windows i MX Linux

## Potwierdzony przypadek użytkownika

Priorytet użytkownika: naprawić duże przesunięcie dźwięku od samego początku. Jakość obrazu i postęp mają być sprawdzane później. Jednoprzejściowa próbka „Detektywów” (MP4, od 10:00 przez 30 s, NVDEC/CUDA → H.264 NVENC CQ 24, AAC) ma według użytkownika poprawny dźwięk. Nie należy zmieniać tej ścieżki bez nowej przyczyny.

Drugi materiał: `/media/darek/HDD_10_TB/Filmy/Inne/Familiada.ts`, H.264 1920×1080, `field_order=tt`, `avg_frame_rate=25/1`, `r_frame_rate=50/1`. Audio MP2 ma indeks 0, wideo indeks 1, teletekst indeks 2. Początek formatu 6684,712533 s, audio 6684,752533 s, obrazu 6685,152533 s. Audio zaczyna się 0,400 s przed obrazem. To relacja źródłowa do zachowania, nie wartość do wyzerowania osobno. Nagłówek daje około 172 s długości. FFprobe zgłasza brak PPS i błędy dekodowania początkowych klatek; ich skutki na rzeczywistym NVDEC nie zostały jeszcze sprawdzone.

Próby jednoprzejściowe „Familiady” nie rozpoczęły kodowania: ustawiony zakres próbki wypadał za końcem filmu. Nowy komunikat zawiera konkretny początek próbki i odczytaną długość. Dla próby od początku należy ustawić 00:00:00, np. 30 s długości.

## Odtworzony błąd i rozwiązanie

Przy oddzielnym przetwarzaniu samego wideo oraz audio FFmpeg 5 może inaczej znormalizować początek wejścia zależnie od aktywnych ścieżek. Dodatkowo `fps=start_time=0` wymuszało zero obrazu. W teście TS z dużym początkiem i przeplotem źródłowa różnica A/V około −0,410 s zmieniała się na około −0,021 s: zmiana +0,389 s była akceptowana przez poprzedni limit 0,5 s.

Nowa ścieżka GPU 2PASS zachowuje absolutne PTS źródła przez analizę, odczyt i końcowe audio (`-copyts`). Kolejne fragmenty obrazu mają lokalne PTS, a podczas łączenia przywracany jest ich początek z analizy. Dopiero muxer przesuwa **wszystkie** ścieżki o wspólny początek (`-output_ts_offset`). Nie używa ujemnego wejściowego `-itsoffset` do niezależnego zerowania TS, ponieważ w próbie z FFmpeg 5 taki wariant nadal gubił różnicę początku. Filtr FPS nie wymusza już startu 0.

W próbkach limit długości jest opcją wejściową, aby przy absolutnych PTS nie obciąć próbki 3–14 s do zakresu 3–11 s. Dla źródła z niezerowym początkiem TS nie przewija się wejścia: dekodowany jest ograniczony prefiks, a obraz i kodowane audio są przycinane do tego samego absolutnego zakresu. Usuwa to odtworzone zatrzymanie po seek w TS. Próbka takiego źródła z kopiowaniem audio wymaga CPU 2PASS albo kodowania audio; Auto może przejść na CPU. Przygotowane zewnętrzne SRT są umieszczane na tym samym zegarze przed końcowym przesunięciem. Istniejące ścieżki montażu z własną osią czasu pozostają osobne.

Dla znanego przeplotu wybór FPS używa średniego tempa klatek: przypadek 50/25 nie traktuje 50 pól/s jako 50 pełnych klatek/s. Ta zmiana **nie dodaje automatycznego rozplatania** i nie jest deklaracją poprawy jakości.

Kontrola GPU używa początków i końców faktycznych pakietów zamiast szacunków długości nagłówka TS lub brakującego `stream.duration` MKV. Wyniki jednego odczytu są współdzielone dla wybranych ścieżek. Limit zmiany jest zaostrzony do dwóch klatek (minimum 0,05 s), nie więcej niż ustawiona tolerancja użytkownika. Samodzielne zerowanie obrazu powodujące około 0,41 s zmiany jest odrzucane w teście. To kontrola timestampów; nie zastępuje odsłuchu ani oceny zgodności ust z mową w uszkodzonym źródle.

## Testy i granice wyniku

53 testy kodu z dołączonym FFmpeg i 5 scenariuszy integracyjnych przeszły. Osobno przeszły próby TS z FFmpeg 5.1.9 z Debian 12. Fixture zawiera rzeczywisty przeplot, duży ułamkowy początek PTS, audio jako ścieżkę 0 i wideo jako ścieżkę 1. Sprawdzono zarówno audio wcześniejsze o około 0,4 s, jak i późniejsze o około 0,7 s.

Nie ograniczono sprawdzenia do metadanych: porównano piksele wszystkich 530 klatek oraz położenie trzech rzeczywistych sygnałów dźwiękowych na początku, w środku i pod koniec, po podziale na trzy fragmenty. Normalizacja audio była włączona. Maksymalny zmierzony błąd sygnałów wyniósł poniżej 0,01 s w obu wersjach FFmpeg. Raporty: `reports/gpu-ts-clock-ffmpeg5.json` i `reports/gpu-ts-clock-bundled.json`.

Dodatkowo próbka od 3 s przez 17 s została porównana z niezależnym jednoprzejściowym zapisem tego samego zakresu. Wszystkie 425 klatek są identyczne; różnica położenia dwóch sygnałów audio wynosi najwyżej 0,018 s z FFmpeg 5 i 0,017 s z dołączonym FFmpeg. Nie jest to pomiar na fizycznym NVENC.

Enkoder sprzętowy został w testach zastąpiony programowym. Nie używano fizycznego GTX 1050, dysków użytkownika ani jego uszkodzonego początku TS. Nie przetestowano natywnego Windows. To potwierdzone usunięcie odtworzonego błędu zegara, a nie potwierdzenie całego przypadku na jego komputerze. Jakość kompresji i zatrzymanie finalizacji pozostają do weryfikacji. Nie zmieniono wag bitrate, profilu pamięci ani jednoetapowego CQ/CRF.

## Próba użytkownika

Najpierw krótka próbka „Familiady” od 00:00:00, np. 30 s, przy docelowym rozmiarze większym od zera, żeby sprawdzić GPU 2PASS. Cel MB nadal oznacza cały film. W dzienniku muszą być etapy 1/2 i 2/2; cel 0 MB oznacza jednoprzebiegową kontrolę CQ. Dla pełnego filmu zostaje ścisła kontrola A/V; test z próbką wymaga dodatkowo odsłuchu.

Po potwierdzeniu początku sprawdzić pełną, krótką „Familiadę” (około 172 s) i zsynchronizowanie końca. Zachować oryginał, dotychczasowy wynik i dziennik; nowy wynik zapisać osobno. Jeśli dźwięk pozostaje przesunięty, potrzebne będą aktualne polecenia, wyniki kontroli pakietów i próbka źródła/rezultatu.
