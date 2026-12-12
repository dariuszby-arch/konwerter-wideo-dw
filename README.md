# Konwerter Wideo DW — 2.6.24 GPU DELOGO AV

DeLogo zachowuje skalowanie Lanczos na CUDA w obsługiwanej hybrydzie CPU/GPU. Program porównuje działające warianty na krótkiej próbce filmu. Osobny limit wątków filtrów: domyślnie 2.

Jeden EXE Windows x64 i jeden AppImage MX zawierają FFmpeg 5 i 8, z wyborem Auto / 5 / 8 / Własne ścieżki. Zachowano oba etapy przy zadanym rozmiarze oraz poprawki wspólnego zegara A/V. Kompletne wyniki wymagające oceny timestampów mają osobny status „Do sprawdzenia A/V”.

[Opis zmian, wersje silników, ograniczenia i próba użytkownika](docs/DELOGO_AV_2624.md). DeLogo FFmpeg obsługuje 8-bit; próba wyjścia 10-bit z tym filtrem jest jawnie zatrzymywana. Pozostałe ścieżki Main10 pozostają dostępne. Wydanie testowe: nie wykonano fizycznego testu GPU ani natywnego uruchomienia Windows.

Baza synchronizacji: [2.6.23](docs/GPU_AV_FIX1_2623.md). Wcześniejsze poprawki: [ciągły odczyt](docs/GPU_2PASS_FIX1_2621.md), [finalizacja](docs/GPU_2PASS_FIX2_2622.md), [czcionki MX i GPU](docs/MX_GPU_FONT1.md).
