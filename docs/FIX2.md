# Dlaczego znikał początek dźwięku

W diagnozowanym nagraniu polska ścieżka AC3 5.1 zaczynała się przy 0,000 s. Przy 1,664 s zmieniały się metadane miksowania, a FFmpeg zgłaszał `Reconfiguring filter graph because downmix medatata changed`. Reset tracił bufor normalizatora; pierwsza klatka za filtrem miała PTS 1,664 s. Początek AAC w wyniku był taki sam. To wyjaśniało prawidłowe późniejsze dialogi mimo brakującego początku dźwięku.

FIX2 przekazuje wejściowe `-reinit_filter:<indeks> 0` dla wybranych, filtrowanych ścieżek AC3/E-AC3. Kopiowanie audio, inne kodeki i obraz zachowują poprzednią politykę. Rzeczywista zmiana formatu audio w środku ścieżki pozostaje ograniczeniem ochrony: filtry mogą wtedy zgłosić błąd zamiast automatycznej reinicjalizacji.

Kontrola AV zachowuje limit 0,50 s. Wcześniejsza weryfikacja samych nagłówków i pakietów nie usuwała utraty próbek; nie rozwiązywano problemu przez zwiększenie dopuszczalnego rozjazdu.

## Naprawa już ukończonego MKV

Wybierz **Dźwięk → Napraw audio w gotowym MKV…**, następnie pełny oryginał, gotowy MKV, nową nazwę i właściwą ścieżkę audio. Program ponownie przetworzy dźwięk z ochroną bufora, kopiując pozostałe strumienie. Nie należy ręcznie przyspieszać całego audio o czas brakującego początku.

Narzędzie obsługuje pełny film bez wycięć, z początkiem obrazu przy 00:00 i jedną ścieżką audio w gotowym MKV. Zapisuje osobny plik AAC/MKV; bitrate, kanały i filtry bierze z bieżących ustawień Dźwięk. Sprawdza początek i długość obrazu, zachowanie ścieżek oraz synchronizację.

## Rzeczywista jakość QSV

W wykorzystywanej starszej kompilacji rozwojowej FFmpeg z 6 października 2026 `global_quality=25` było pomijane, a koder uruchamiał domyślny CQP z QPP=26. FIX2 odczytuje tryb z krótkiej próby QSV. Po wykryciu takiego zachowania testuje jawne CQP przez `-q:v`; po powodzeniu zachowuje GPU i opisuje CQP. Gdy próba zawiedzie, Auto przechodzi na CPU, a wymuszone QSV zgłasza błąd.

Dokumentacja: [reinicjalizacja filtrów FFmpeg](https://ffmpeg.org/ffmpeg.html#Advanced-Video-options), [tryby QSV](https://ffmpeg.org/ffmpeg-codecs.html#QSV-Encoders).
