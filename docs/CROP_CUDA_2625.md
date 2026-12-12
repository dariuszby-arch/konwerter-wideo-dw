# Konwerter Wideo DW 2.6.25 — Crop i skalowanie CUDA

Baza: 2.6.24, commit `1efec3375eef57bd848c954c224625e0f7465ea3`.

Użytkownik potwierdził poprawne działanie DeLogo w 2.6.24 i zgłosił spowolnienie po dodaniu Crop. Zapis jego filtra:

```text
crop=w=1748:h=1080:x=26:y=0:keep_aspect=0:exact=0
```

## Przyczyna potwierdzona w kodzie

Dotychczasowy translator prostej ścieżki GPU nie obsługiwał Crop. Hybryda z 2.6.24 rozpoznawała Crop tylko wtedy, gdy przed skalowaniem znajdowało się również DeLogo. Sam Crop wyłączał oba translatory, więc kosztowne skalowanie Lanczos pozostawało na CPU. Ten mechanizm może wyjaśnić spowolnienie; jego udział w konkretnej próbie użytkownika wymaga pomiaru na jego komputerze.

## Poprawka

Dla rozpoznanych łańcuchów z Crop program zachowuje przycinanie CPU i przenosi skalowanie na CUDA, przy NVENC. Zachowane są dokładny tekst Crop, wyrażenia, `keep_aspect`, `exact`, SAR, kolejność oraz algorytm skalowania. Dla filtra użytkownika i domyślnego `scale=960:-2:flags=lanczos` tor to CPU/NVDEC → Crop CPU → upload → Lanczos CUDA → NVENC.

Crop przed i po skalowaniu ma różne współrzędne. Gdy Crop znajduje się po skali, program zachowuje tę kolejność przez pobranie przeskalowanych klatek do RAM, przycięcie i ponowny upload. Dodatkowe transfery są w tym wariancie konieczne; ich koszt wymaga próby na GPU. Dla nierozpoznanych filtrów i wielokrotnej skali pozostaje dotychczasowy fallback, bez usuwania efektów ani zmiany jakości.

Crop działa w torze 8-bit/NV12 oraz 10-bit/P010. DeLogo nadal ma jawne ograniczenie 8-bit; nie obchodzimy go przez cichą redukcję precyzji. Dotychczasowa translacja samego DeLogo jest wybierana przed nową, aby zachować jej działające polecenie.

Tak jak w 2.6.24 dostępne są FFmpeg 5 i 8, wybór na podstawie prób oraz fallback. Cache pomiarów oddziela głębię 8 i 10 bitów. W drugim etapie GPU łańcuch Crop korzysta z jednego ciągłego czytnika, aby nie resetować wyrażeń i nie wracać do wielokrotnego dekodowania prefiksów. Audio, zegar A/V, przydział bitrate i dwa etapy analizy/kodowania pozostają z 2.6.24. Bez zmian czcionek, Tk i zależności pakietów.

## Próba użytkownika

1. Zachować działającą 2.6.24 jako bazę porównania.
2. W 2.6.25 ustawić dokładnie ten sam film, kodek, preset, silnik FFmpeg i filtr Crop. Zachować Lanczos.
3. W logu ma pojawić się `Crop CPU → Skalowanie CUDA → NVENC`. W drugim etapie powinien działać jeden ciągły czytnik.
4. Porównać prędkość i rzeczywisty czas całego zapisu, osobno obu etapów. Obejrzeć kadr i odsłuchać początek, środek, koniec.
5. Powtórzyć bez Crop oraz z dotychczasowym DeLogo, porównując identyczne ustawienia. Gdy hybryda nie przejdzie próby, log pokaże przyczynę i zachowany fallback CPU.

Nie ma fizycznego GPU w środowisku budowania. Testy z enkoderem programowym potwierdzają sterowanie, klatki i precyzję, a nie FPS CUDA/NVENC na GTX 1050. Natywnego Windows nie uruchomiono.

## Weryfikacja wydania

- 88/88 testów kodu z dołączonym FFmpeg 8. Oddzielnie 5/5 prób ciągłego przesyłania, awarii i P010 z FFmpeg 5.
- Rzeczywisty worker FFmpeg 5 oraz 8: dokładny filtr użytkownika, źródło 1920×1080, Lanczos do szerokości 960, wynik 960×594, 30/30 klatek, audio i dwa przebiegi CPU. To test geometrii i integracji, nie pomiar NVENC.
- Trzy próby GPU 2PASS z enkoderem zastąpionym programowym: Crop przed skalą, Crop po skali oraz DeLogo + Crop + skala; wszystkie 530 klatek każdego wyniku są identyczne z niezależnym przetworzeniem z tym samym formatem. Jeden ciągły czytnik drugiego etapu.
- Crop P010: wszystkie 300 klatek, młodsze bity 10-bit, SAR i metadane kolorów zachowane przy podziale na fragmenty.
- 95/95 kontroli AppDir (GUI, TkDnD, audio, montaż, napisy i teletekst). Bez zmian bibliotek i czcionek.
- Gotowy AppImage: HEVC Main10/hvc1, audio, polskie SRT; osadzone źródło zgodne z testowanym.
- Windows EXE: PE64 GUI, 1814 plików payloadu, sumy SHA-256, manifesty obu silników i zgodność źródła. Nie wykonano natywnego startu Windows.

Raporty maszynowe są w `reports/*2625.json`. Optymalizacja dotyczy ścieżki NVIDIA CUDA/NVENC; nie dodano nowej ścieżki Crop dla QSV/VAAPI. Rzeczywiste przyspieszenie na komputerze użytkownika nie zostało jeszcze zmierzone.
