# Konwerter Wideo DW 2.6.20 GPU 2PASS — Windows i MX Linux

## Działanie

Wybierz **Docelowy rozmiar (MB)** i enkoder **Auto**, Intel Quick Sync lub NVIDIA NVENC. Na Linuksie dostępny jest także VAAPI. Dla materiału CFR program wykonuje:

1. **Przebieg 1/2:** analiza całego eksportowanego filmu na wybranym GPU, ze stałym QP 24. Dotyczy również wybranego zakresu próbki i filtrów. Program zapisuje statystyki czasu, liczby klatek i wielkości pakietów obrazu.
2. Przed rozpoczęciem kodowania wynikowego dzieli budżet między fragmenty około 10 s. Waga złożoności pochodzi z danych pierwszego przebiegu; bardziej złożone fragmenty otrzymują większy bitrate. Zastosowano ograniczony rozkład wag, bez zmiany całkowitego budżetu obrazu poza zaokrągleniem do kb/s.
3. **Przebieg 2/2:** kodowanie każdego fragmentu **z oryginału**, z wyliczonym bitrate. Pierwszy zapis obrazu służy wyłącznie analizie i jest usuwany przed drugim etapem. Nie ma stratnego przekodowania obrazu z analizy.
4. Połączenie zakodowanych fragmentów przez kopiowanie obrazu, bez kolejnej rekompresji. Dźwięk jest przetwarzany ciągle, z zachowaniem wyboru ścieżek, normalizacji i napisów.

Są to dwa pełne etapy zarządzane przez aplikację. Drugi może składać się z kilku kolejnych procesów FFmpeg. Nie jest to natywne globalne 2-pass kodeka sprzętowego. NVENC `multipass` dotyczy analizy klatki; dodanie `-pass 1/2` do NVENC/QSV/VAAPI nie zapewniłoby wykorzystania statystyk całego filmu. Źródła techniczne: [NVIDIA, multipass](https://docs.nvidia.com/video-technologies/video-codec-sdk/13.1/ffmpeg-with-nvidia-gpu/index.html), [FFmpeg, kodeki i sterowanie bitrate](https://ffmpeg.org/ffmpeg-codecs.html).

## Zachowane ustawienia i zabezpieczenia

- Budżet MB uwzględnia wybrane ścieżki audio, znany narzut napisów i rezerwę kontenera. Tryb próbki nadal odnosi wybrany rozmiar do całego filmu.
- Kontrola liczby klatek każdego fragmentu, kompletności po połączeniu, długości, audio, napisów i synchronizacji poprzedza zapis pod docelową nazwą. Nie ucina się końca filmu, aby dopasować rozmiar.
- Ręcznie wybrany GPU zgłasza błąd. Auto może ponowić cały film na innym GPU lub w dwóch przebiegach CPU. Przy wyborze GPU/Auto nie zapisuje się po nieudanej analizie awaryjnego wyniku jednoprzebiegowego. Zachowano starszą jawną ścieżkę awaryjną ABR dla ręcznie wybranego CPU.
- Kolejne sesje GPU nie działają równocześnie; zachowano ustawienie **Oszczędny (2 GB)** dla GTX 1050. Rzeczywisty szczyt VRAM nowego trybu nie został zmierzony.
- HEVC 10-bit, MP4/MOV `hvc1`, dotychczasowe ustawienia kolorów, audio/MKV, kolejka i profile pozostają dostępne. CRF/CQ/ICQ/CQP nie są równoważne.
- W trybie stałej jakości pozostaje dotychczasowe kodowanie jednoprzebiegowe. Zmiana dotyczy docelowego rozmiaru.
- Windows EXE i MX AppImage zawierają własny Python, FFmpeg i FFprobe; start bez dodatkowego BAT/SH. Cache Windows zależy od nowej zawartości pakietu. Zachowano biblioteki Tk/Xft i fonty DejaVu Sans poprzedniego AppImage.

## Zakres wersji testowej

**GPU 2PASS obsługuje CFR.** Dokładny montaż i VFR wymagają zachowania nieregularnych znaczników czasu. Dla nich Auto wybiera natywne dwa przebiegi CPU i podaje przyczynę; ręczny GPU zgłasza ograniczenie. Nie konwertuje się dokładnego montażu na CFR bez zgody użytkownika.

Potrzebne jest miejsce na tymczasowy zapis CQP i zakodowane fragmenty. Dla filtrów zależnych od czasu kolejne fragmenty zachowują pełny kontekst dekodowania, co może wydłużyć pracę. Prosta sprawdzona ścieżka sprzętowego skalowania źródła CFR o początku czasu zero może korzystać z bezpośredniego seek.

Nie obiecuje się jakości natywnego x265 2-pass ani określonego przyspieszenia. Do potwierdzenia na komputerze użytkownika: jakość przy tym samym rozmiarze i parametrach oraz czas i pamięć GPU. Testy z programowym zastępstwem enkodera potwierdzają działanie sterowania, a nie możliwości konkretnej karty.

## Test porównawczy użytkownika

1. Zachowaj starszy program i wynik. W obu wersjach użyj tego samego filmu, kodeka, rozdzielczości, głębi koloru, presetu, rozmiaru MB, audio i filtrów.
2. W nowej wersji sprawdź komunikaty faktycznego GPU oraz **Przebieg 1/2** i **Przebieg 2/2**. Dziennik ma potwierdzić zakończenie analizy i wykorzystanie jej danych.
3. Porównaj szczegółowe/ruchome sceny przy odtwarzaniu w skali 100%, rzeczywiste rozmiary i synchronizację. Zachowaj dziennik i ustawienia obu prób.
4. Windows: Intel Iris Xe/QSV. MX Linux: GTX 1050/NVENC, osobno Intel HD 630/VAAPI lub QSV, jeśli próba sterownika potwierdzi dostępność. Nie wnioskuj o jakości innej karty z testu jednego GPU.

Wyniki kontroli tej kompilacji są zapisane w `reports/gpu-two-pass-*.json` i w instrukcji dołączonej do wydania.
