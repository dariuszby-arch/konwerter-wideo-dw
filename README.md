# Konwerter Wideo DW — 2.6.25 GPU CROP AV

Poprawka spowolnienia po dodaniu samego Crop: rozpoznana hybryda zachowuje przycinanie CPU i skalowanie Lanczos CUDA przy NVENC. Obsługuje Crop przed i po skalowaniu, opcje nazwane oraz 8/10 bitów bez zmiany współrzędnych. Zachowano działającą ścieżkę DeLogo, oba etapy GPU, wybór FFmpeg 5/8 oraz kontrolę A/V.

[Opis poprawki Crop i próba użytkownika](docs/CROP_CUDA_2625.md). Wydanie testowe: poprawę wydajności trzeba zmierzyć na fizycznym GPU. Natywnego Windows nie testowano.

Baza: [DeLogo i status A/V 2.6.24](docs/DELOGO_AV_2624.md), [wspólny zegar 2.6.23](docs/GPU_AV_FIX1_2623.md). Standardowy DeLogo FFmpeg nadal obsługuje tylko 8-bit; Crop może zachować P010/10-bit.
