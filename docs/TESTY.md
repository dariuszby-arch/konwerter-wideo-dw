# Testy bazy FIX2 — 5 grudnia 2026

Wyniki zapisano w katalogu `reports`. Są zapisem wykonanych testów, nie deklaracją działania CI na GitHub.

- Samodzielny AppDir Linux: 95 kontroli w jednym uruchomieniu, obejmujących GUI, import, profile, procesy, CRF/dwa przebiegi CPU, MP4/MKV, SRT/ASS, teletekst z polskimi znakami, VFR, montaż, audio, zakresy i cache.
- Gotowy AppImage: rzeczywisty proces konwersji przez wewnętrzny FFmpeg, HEVC Main 10, audio, polskie SRT, ścieżki ze spacjami i polskimi literami.
- Zmienna metadana AC3 odtworzona syntetycznie: przed poprawką pierwszy impuls znika, audio zaczyna się przy 1,728 s; po poprawce początek wynosi 0,000 s i impuls zostaje zachowany.
- Rzeczywista konwersja przez silnik FIX2 zachowuje początek audio; opcja ochrony jest przekazywana przed właściwym wejściem FFmpeg.
- Naprawa gotowego MKV: identyczne pakiety obrazu (dane SHA-256, PTS i duration), niezmienione oryginały, ochrona istniejącego wyniku i początek audio przy 0,000 s.
- Polskie napisy SRT zachowują treść i czasy. Nowy dialog naprawy sprawdzono również przez rzeczywisty interfejs Tk.
- Pięć nowych testów jednostkowych sprawdza wybór ochrony AC3 oraz potwierdzanie ICQ, zgodność CQP i błędy jakości QSV. Odpowiedzi trybu QSV są kontrolowanymi danymi testowymi, a nie pomiarem fizycznej karty.
- Zestaw GPU: 6 testów jednostkowych i 5 scenariuszy, w tym rzeczywisty powrót na CPU w HEVC 8/10-bit oraz obsługa błędu QSV po inicjalizacji.
- EXE: kompilacja x64 GUI z `-Wall -Wextra -Werror`, zasób PE/CAB oraz 1808 plików payloadu rozpakowanych kontrolnie i porównanych SHA-256.

Nie wykonano natywnego startu Windows EXE ani nowych parametrów na fizycznym Intel GPU w środowisku budowania. Użytkownik potwierdził poprawność dźwięku na swoim komputerze. Nie określił jednoznacznie formy ostatniego uruchomienia.

Testy w tym repozytorium dostosowano do ścieżek względnych i zmiennych FFMPEG/FFPROBE; nie zmienia to aplikacji ani oryginalnych wyników 95 kontroli.

Przy przygotowaniu repozytorium ponownie zaliczono 11 testów jednostkowych oraz skrypty odtworzenia resetu AC3 i integracji FIX2 (naprawa audio, identyczność pakietów obrazu, ochrona oryginałów i rzeczywisty proces konwersji). Źródło aplikacji zachowało ten sam SHA-256.
