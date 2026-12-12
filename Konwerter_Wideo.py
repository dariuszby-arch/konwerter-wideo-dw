#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Konwerter Wideo DW 2.6.25 DELOGO AV — interfejs Windows / Linux, Python 3.9+.
Oparty na dostarczonym nnxx2przebieg_detektywi_540p_filmy.py.
Uruchom: python Konwerter_Wideo_2_6_18_GPU.py. Przeciąganie plików: tkinterdnd2==0.7.0.
"""
import json
import math
from fractions import Fraction
from statistics import median
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import webbrowser

# POCZĄTEK USTAWIEŃ

# Pliki i katalogi. Ścieżki względne są liczone od bieżącego katalogu.
INPUT_FILE="filmy_la_promesa.txt"
OUTPUT_DIR="."
ERROR_LOG_NAME="bledy.txt"  # nazwa pliku błędów w katalogu wynikowym
TEMP_DIR=tempfile.gettempdir()            # katalog na dziennik FFmpeg i statystyki obu przebiegów
OUTPUT_SUFFIX="_540p_{codec}_SYNC_POPRAWIONY"  # Osobna nazwa: nie nadpisuj poprzednich plików
OVERWRITE=0               # 0 = pomijaj istniejące wyniki; 1 = zastępuj je

# Docelowy rozmiar całego filmu razem z dźwiękiem. MB = 1 000 000 bajtów.
TARGET_SIZE_MB=200          # 0 = dotychczasowy CRF; np. 700 = dwa przebiegi do ok. 700 MB
SIZE_RESERVE_PERCENT=1    # 0–20: część rozmiaru zarezerwowana na kontener i odchylenia
SIZE_TOLERANCE_PERCENT=5  # ostrzeżenie, gdy wynik odbiega od celu o więcej niż ten %
# Rozmiar jest przybliżony; po kodowaniu skrypt pokazuje rzeczywisty rozmiar
# i odchylenie od celu. Nie ucina filmu, by zmieścić go w zadanym rozmiarze.
# W TEST_MODE cel nadal dotyczy całego filmu. Próbka używa wyliczonego bitrate
# i ma proporcjonalnie mniejszy docelowy rozmiar, aby umożliwić ocenę jakości.

# Test pojedynczego fragmentu. TEST_MODE=0 oznacza zwykłe kodowanie całej listy.
TEST_MODE=0
TEST_FILE=""              # "" = pierwszy poprawny film; albo ścieżka filmu z listy
TEST_START="00:10:00"      # początek: HH:MM:SS lub liczba sekund, także z ułamkiem
TEST_DURATION="00:00:30"   # długość próbki: HH:MM:SS lub liczba sekund
# Próbka ma własną nazwę z _test_, presetem, początkiem i długością fragmentu.
# Do ponownego zapisu tej samej próbki ustaw OVERWRITE=1.

# Kodowanie i obraz.
VIDEO_ENCODER="Auto (NVIDIA / Intel / CPU)"
VIDEO_HW_DECODE="Auto (GPU, gdy możliwe)"
GPU_MEMORY="Oszczędny (2 GB)"
VIDEO_DEPTH="Jak źródło (HEVC 8/10-bit)"
VIDEO_CODEC="libx264"  # libx265 = H.265/HEVC; libx264 = H.264/AVC
PRESET="slow"  # fast = szybciej; medium = kompromis; slow = lepsza kompresja
FIRST_PASS_PRESET="fast" # preset analizy (pierwszego przebiegu); PRESET dotyczy wyniku
CRF=26           # 0–51; używany tylko gdy TARGET_SIZE_MB=0; niższy = wyższa jakość
# Takie samo CRF w x264 i x265 nie gwarantuje tej samej jakości ani rozmiaru.
THREADS=0        # 0 = automatycznie; np. 4 = limit wątków
FILTER_THREADS=2  # Oddzielnie od wątków dekodera/kodera; 0 = FFmpeg Auto.
FFMPEG_ENGINE='Auto'
X265_PARAMS="psy-rd=1.0:log-level=warning" # dodatkowe parametry tylko dla libx265
X264_PARAMS=""                           # dodatkowe parametry tylko dla libx264; "" = domyślne
VIDEO_STREAM="0:v:0"                     # pierwsza ścieżka obrazu
VIDEO_TAG="auto"                         # auto: hvc1 dla HEVC, avc1 dla H.264 w MP4/MOV
# Dla innych kontenerów auto pozostawia wybór FFmpeg. "" = bez wymuszania znacznika.
VIDEO_FPS_MODE="cfr"                     # cfr = stały FPS; vfr = zmienny; passthrough = zachowaj znaczniki czasu
# Oba przebiegi używają tego samego trybu, niezależnie od kontenera.
# Nie używaj auto: analiza do null i zapis do MP4 mogą dostać różne klatki.
# cfr zachowuje FPS ustalony przez FFmpeg z wejścia/filtrów; nie wymusza 26 FPS.
VIDEO_FILTER="scale=960:-2:flags=lanczos" # "" = bez wspólnego filtra obrazu
# WAŻNE: nie ustawiaj 1 dla materiałów z dźwiękiem!
# Dawna korekta setpts=N/(FPS*TB) zerowała oś czasu samego OBRAZU,
# zachowując inną oś czasu AUDIO; w uszkodzonych TS powodowało to desynchronizację.
# Domyślnie zachowujemy oryginalne PTS obu ścieżek, także dla .ts/.mts/.m2ts.
# Tryb 1 dopuszczamy WYŁĄCZNIE dla materiałów BEZ audio.
NORMALIZE_TS_TIMESTAMPS=0
SOURCE_FPS=""  # "" = auto; wymuś np. "25", jeśli TS ma błędne FPS w metadanych
# Maksymalna dopuszczalna ZMIANA przesunięcia audio względem wideo [sekundy].
# Kontrola początku i końca, nie analiza zgodności ust z mową.
AV_SYNC_TOLERANCE_SECONDS=0.50
# W TS generuj brakujące PTS na podstawie DTS, nie zastępując poprawnych PTS.
GENERATE_MISSING_TS_PTS=1
# Włącz poprawkę metadanych barw TYLKO gdy wejście podaje błędny/nieznany
# transfer, a pozostałe metadane wskazują na BT.709 (SDR). Nie zmienia HDR.
REPAIR_INVALID_COLOR_TRC=1
#VIDEO_FILTER="scale=960:540:flags=lanczos,setdar=16/9"


# W powyższym filtrze: 960 = szerokość, -2 = wysokość dobrana do proporcji
# i podzielna przez 2, lanczos = metoda skalowania. Dla 16:9 otrzymasz 960×540.
# Filtry -vf z listy (np. crop/delogo) są wykonywane przed VIDEO_FILTER.

# Dźwięk. Kanały i miks ustawiaj zgodnie ze sobą (domyślnie stereo).
AUDIO_STREAM="0:a:0?" # pierwsza ścieżka audio; ? pozwala na film bez audio
TRACKS_JSON=""       # wybór audio / napisów zapisany przez okno Dźwięk i napisy
EXTERNAL_SUBTITLES_JSON=""  # lokalne SRT przypisane do konkretnego filmu
TS_REPAIR_JSON=""           # kontrola i wycięcia TS przypisane wyłącznie do filmu
AUDIO_CODEC="aac"
AUDIO_BITRATE="96k"
AUDIO_CHANNELS=2
NORMALIZE=1          # 1 = wyrównuj głośność; 0 = wyłącz (miks zostaje)
AUDIO_MIX_FILTER="aresample=ochl=stereo:clev=0.5:slev=0.707:lfe_mix_level=0.5:rematrix_maxval=1"
# Nazwa ochl zostanie automatycznie dopasowana do wersji FFmpeg (także ocl).
# clev = udział kanału centralnego; slev = udział surround; lfe_mix_level = LFE.
# Automatyczny miks obsługuje mono, stereo, 5.1 oraz kanały boczne 5.1(side).
AUDIO_NORMALIZE_FILTER="dynaudnorm=f=150:g=15,alimiter=limit=0.95:attack=5:release=50:level=false:latency=true"
# f = długość ramki w ms, g = okno wygładzania, limit = próg ograniczenia;
# attack/release = czasy limitera w ms. "" wyłącza dany łańcuch filtrów.

# Kontener i komunikaty. Format i rozszerzenie zmieniaj razem.
OUTPUT_FORMAT="mp4"
OUTPUT_EXTENSION="mp4"       # bez kropki
MOVFLAGS="+faststart"         # opcje kontenera MP4; "" = bez tych opcji
FFMPEG_LOGLEVEL="warning"
SHOW_PROGRESS=1              # 1 = pokazuj postęp FFmpeg; 0 = ukryj


# KONIEC USTAWIEŃ


def require(ok, message):
    if not ok:
        raise ValueError(message)


def seconds(value):
    value = str(value)
    require(re.fullmatch(r'(\d+(\.\d+)?|\d{2,}:[0-5]\d:[0-5]\d(\.\d+)?)', value),
            'Czas: użyj HH:MM:SS lub nieujemnej liczby sekund.')
    parts = value.split(':')
    return float(value) if len(parts) == 1 else sum(float(x)*m for x, m in zip(parts, (3600, 60, 1)))


def parse_line(text):
    """Parser danych: nie uruchamia powłoki, nie zmienia backslash w ścieżkach."""
    text = text.strip()
    options = ''
    if text.startswith(('"', "'")):
        end = text.find(text[0], 1)
        require(end >= 0, 'Brakuje zamykającego cudzysłowu ścieżki.')
        name, rest = text[1:end], text[end+1:]
        require(not rest or rest[0].isspace(), 'Po ścieżce wymagana jest spacja.')
        options = rest.strip()
    else:
        match = re.fullmatch(r'(.*)\s+-vf(?:\s+(.*))?', text)
        name = match[1].strip() if match else text
        options = '-vf ' + (match[2] or '') if match else ''
    require(name, 'Pusta ścieżka.')
    vf = ''
    if options:
        match = re.fullmatch(r'-vf\s+(.+)', options)
        require(match, 'Po ścieżce dozwolone jest tylko -vf i filtr.')
        vf = match[1].strip()
        if vf.startswith(('"', "'")):
            require(len(vf) > 1 and vf[-1] == vf[0], 'Brakuje cudzysłowu filtra.')
            vf = vf[1:-1].strip()
        require(vf, 'Pusty filtr -vf.')
    return Path(name).absolute(), vf


def executable(name):
    root = Path(__file__).resolve().parent
    for folder in (root, root/'bin'):
        candidate = folder/(name + ('.exe' if os.name == 'nt' else ''))
        if candidate.is_file():
            return str(candidate)
    found = shutil.which(name)
    require(found, f'Brak {name}. Umieść {name}.exe obok skryptu, w bin lub w PATH.')
    return found


def capture(command):
    result = subprocess.run(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            encoding='utf-8', errors='replace')
    require(result.returncode == 0, result.stderr.strip() or 'Błąd uruchomienia programu.')
    return result.stdout


def run_ffmpeg(command, log, cwd):
    # Lista argumentów + shell=False chroni nazwy zawierające spacje, &, %, nawiasy.
    with open(log, 'a', encoding='utf-8') as stream:
        proc = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, encoding='utf-8', errors='replace')
        try:
            for line in proc.stdout:
                print(line, end='', flush=True)
                stream.write(line)
            require(proc.wait() == 0, f'FFmpeg zakończył się kodem {proc.returncode}.')
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            proc.stdout.close()


def compatible_audio_filter(ffmpeg, audio_filter):
    """Dopasuj tylko nazwę układu kanałów; zachowaj wszystkie wartości miksu."""
    pattern = r'(\baresample=)([^,;\[\]]*)'
    layout_pattern = r'(^|:)(ochl|out_chlayout|ocl|out_channel_layout)='
    if not any(re.search(layout_pattern, match[2])
               for match in re.finditer(pattern, audio_filter)):
        return audio_filter
    help_text = capture([ffmpeg, '-hide_banner', '-h', 'filter=aresample'])
    options = set(re.findall(r'^\s*-?([a-zA-Z0-9_]+)\s+<', help_text, re.MULTILINE))
    supported = next((name for name in ('ochl', 'out_chlayout', 'ocl', 'out_channel_layout')
                      if name in options), None)
    require(supported, 'FFmpeg nie udostępnia obsługiwanej opcji układu kanałów aresample. Zaktualizuj FFmpeg.')
    def replace_filter(match):
        return match[1] + re.sub(layout_pattern,
                                lambda item: item[1] + supported + '=', match[2])
    result = re.sub(pattern, replace_filter, audio_filter)
    if result != audio_filter:
        print(f'Zgodność FFmpeg: układ kanałów aresample ustawiony przez {supported}.')
    return result


def check_audio_filter(ffmpeg, audio_filter):
    """Krótki test składni i wykonania filtrów przed analizą całego filmu."""
    if not audio_filter:
        return
    try:
        capture([ffmpeg, '-hide_banner', '-nostdin', '-v', 'error',
                 '-f', 'lavfi', '-i', 'anullsrc=r=48000:cl=stereo',
                 '-t', '0.2', '-af', audio_filter, '-ac', str(AUDIO_CHANNELS),
                 '-f', 'null', os.devnull])
    except ValueError as exc:
        raise ValueError('Test filtrów dźwięku nie powiódł się; analiza obrazu nie została rozpoczęta.\n'
                         'Sprawdź filtry lub zaktualizuj ffmpeg.exe i ffprobe.exe.\n' + str(exc)) from exc


def compatible_limiter(ffmpeg, audio_filter):
    """Starszy alimiter nie ma kompensacji latency; zachowaj limiter i miks."""
    pattern = r'\balimiter=([^,;\[\]]*)'
    if not any(re.search(r'(^|:)latency=', match[1])
               for match in re.finditer(pattern, audio_filter)):
        return audio_filter
    help_text = capture([ffmpeg, '-hide_banner', '-h', 'filter=alimiter'])
    if re.search(r'^\s*-?latency\s+<', help_text, re.MULTILINE):
        return audio_filter
    def replace_filter(match):
        options = match[1].split(':')
        latency = [item.split('=', 1)[1].strip().lower() for item in options
                   if item.startswith('latency=')]
        require(all(value in ('true', 'false', '1', '0', 'yes', 'no', 'on', 'off')
                    for value in latency), 'Nieprawidłowa wartość latency w alimiter.')
        attack = next((item.split('=', 1)[1] for item in options
                       if item.startswith('attack=')), '5')
        if any(value in ('true', '1', 'yes', 'on') for value in latency):
            print('Zgodność FFmpeg: alimiter bez opcji latency; '
                  f'brak kompensacji opóźnienia limitera (attack={attack} ms).')
        remaining = [item for item in options if not item.startswith('latency=')]
        return 'alimiter' + ('=' + ':'.join(remaining) if remaining else '')
    return re.sub(pattern, replace_filter, audio_filter)


def probe_duration(ffprobe, path, selector, kind):
    data = json.loads(capture([ffprobe, '-v', 'error', '-select_streams',
        selector.removeprefix('0:').rstrip('?'), '-show_entries',
        'stream=codec_type,duration:stream_tags=DURATION:format=duration', '-of', 'json', str(path)]))
    streams = data.get('streams', [])
    if not streams and selector.endswith('?'):
        return 0.0
    require(len(streams) == 1 and streams[0].get('codec_type') == kind,
            f'Nie znaleziono pojedynczej ścieżki {selector} typu {kind}.')
    item = streams[0]
    for value in (item.get('duration'), item.get('tags', {}).get('DURATION'), data.get('format', {}).get('duration')):
        try:
            duration = seconds(value)
            if math.isfinite(duration) and duration > 0:
                return duration
        except (ValueError, TypeError):
            pass
    raise ValueError(f'Nieznany czas trwania ścieżki {selector}.')


def stream_timing(ffprobe, path, selector):
    """Odczytaj start i długość konkretnej ścieżki (nie format.duration).

    Zwraca None, jeśli strumień nie istnieje lub danych nie da się rzetelnie odczytać.
    Brak danych końca oznacza, że można porównać tylko początek.
    """
    raw = capture([ffprobe, '-v', 'error', '-select_streams',
                   selector.removeprefix('0:').rstrip('?'), '-show_entries',
                   'stream=index,codec_type,start_time,duration:stream_tags=DURATION', '-of', 'json', str(path)])
    streams = json.loads(raw).get('streams', [])
    if len(streams) != 1:
        return None
    item = streams[0]
    def parse_float(value):
        try:
            result = float(value)
            return result if math.isfinite(result) else None
        except (ValueError, TypeError):
            return None
    start = parse_float(item.get('start_time'))
    duration = parse_float(item.get('duration'))
    if duration is not None and duration <= 0:
        duration = None
    # Matroska's DURATION tag is an absolute end timestamp, not a length.
    end=parse_float(item.get('tags',{}).get('DURATION'))
    if end is None:
        try:end=seconds(item.get('tags',{}).get('DURATION'))
        except (ValueError,TypeError):end=None
    if duration is None and start is not None and end is not None and end>start:
        duration=end-start
    return {'index':item.get('index'),'start': start, 'duration': duration,
            'end': start + duration if start is not None and duration is not None else None}


_PACKET_TIMING_CACHE2623={}


def packet_timing_bounds2623(ffprobe,path):
    """One compact packet scan per file; TS duration estimates are insufficient."""
    stat=Path(path).stat();key=(str(ffprobe),str(Path(path).resolve()),stat.st_size,stat.st_mtime_ns)
    if key in _PACKET_TIMING_CACHE2623:return _PACKET_TIMING_CACHE2623[key]
    raw=capture([ffprobe,'-v','error','-show_packets','-show_entries',
        'packet=stream_index,pts_time,duration_time','-of','compact=p=0',str(path)])
    bounds={}
    for line in raw.splitlines():
        values=dict(x.split('=',1) for x in line.split('|') if '=' in x)
        try:index=int(values['stream_index']);pts=float(values['pts_time']);length=float(values.get('duration_time') or 0)
        except (KeyError,ValueError,TypeError):continue
        if not math.isfinite(pts) or not math.isfinite(length) or length<0:continue
        b=bounds.setdefault(index,dict(start=pts,end=pts+length))
        b['start']=min(b['start'],pts);b['end']=max(b['end'],pts+length)
    if len(_PACKET_TIMING_CACHE2623)>=16:_PACKET_TIMING_CACHE2623.clear()
    _PACKET_TIMING_CACHE2623[key]=bounds
    return bounds


def packet_start_time(ffprobe,path,selector):
    """Presentation time from packets; independent of Matroska stream start metadata."""
    raw=capture([ffprobe,'-v','error','-analyzeduration','20000000','-probesize','67108864',
        '-select_streams',selector.removeprefix('0:').rstrip('?'),'-read_intervals','%+#256',
        '-show_packets','-show_entries','packet=pts_time','-of','json',str(path)])
    stamps=[]
    for packet in json.loads(raw).get('packets',[]):
        try:value=float(packet['pts_time'])
        except (KeyError,ValueError,TypeError):continue
        if math.isfinite(value):stamps.append(value)
    require(stamps,'Brak znaczników PTS pakietów do dodatkowej kontroli synchronizacji.')
    return min(stamps)


def stable_audio_input_options(plan,audio_filter):
    """AC-3 downmix side data must not reset a buffered normalization chain.

    Only selected, filtered AC-3/E-AC-3 streams are affected. Copying, other
    audio codecs and video keep their existing reinitialization policy.
    """
    if plan.get('audio_copy') or not audio_filter:return []
    args=[]
    for track in plan.get('audio',[]):
        if track.get('codec_name') in ('ac3','eac3'):
            args += [f"-reinit_filter:{track['index']}",'0']
    return args


def verify_av_sync(ffprobe, source, result,source_audio=None,result_audio='0:a:0',tolerance=None):
    """Porównaj przesunięcie A/V w pliku źródłowym i zakodowanym.

    Test wykrywa zmianę początkowego przesunięcia lub końcowego rozjazdu;
    nie udowadnia synchronizacji wewnątrz uszkodzonego nagrania.
    """
    strict=tolerance is not None
    tolerance=AV_SYNC_TOLERANCE_SECONDS if tolerance is None else min(AV_SYNC_TOLERANCE_SECONDS,tolerance)
    source_v = stream_timing(ffprobe, source, VIDEO_STREAM)
    source_a = stream_timing(ffprobe, source,source_audio or AUDIO_STREAM)
    result_v = stream_timing(ffprobe, result, '0:v:0')
    result_a = stream_timing(ffprobe, result,result_audio)
    if not all((source_v, source_a, result_v, result_a)):
        print('OSTRZEŻENIE: brak pełnych danych AV dla kontroli synchronizacji.')
        return
    if strict:
        # Header-derived TS duration may omit complete final audio packets.
        # Matroska often has no stream.duration at all. Compare actual packets.
        source_bounds=packet_timing_bounds2623(ffprobe,source)
        result_bounds=packet_timing_bounds2623(ffprobe,result)
        for timing,bounds in ((source_v,source_bounds),(source_a,source_bounds),(result_v,result_bounds),(result_a,result_bounds)):
            measured=bounds.get(timing.get('index'))
            require(measured is not None,'Brak znaczników pakietów do ścisłej kontroli A/V.')
            timing.update(measured)
    checked = 0;differences=[]
    for name, key in (('początku', 'start'), ('końca', 'end')):
        sv, sa = source_v[key], source_a[key]
        rv, ra = result_v[key], result_a[key]
        if None in (sv, sa, rv, ra):
            print(f'Kontrola AV ({name}): brak wiarygodnych timestampów; pomijam ten pomiar.')
            continue
        src_offset = sa - sv
        dst_offset = ra - rv
        delta = dst_offset - src_offset
        print(f'Kontrola synchronizacji AV ({name}): źródło {src_offset:+.3f} s '
              f'| wynik {dst_offset:+.3f} s | zmiana {delta:+.3f} s')
        if key=='start' and abs(delta)>tolerance:
            print(f'Diagnostyka AV: starty metadanych: źródło V={sv:.6f}, A={sa:.6f}; wynik V={rv:.6f}, A={ra:.6f}.')
            # A header estimate can disagree with the actual first presentation
            # timestamps. Confirm it before rejecting an otherwise complete file.
            psv=packet_start_time(ffprobe,source,VIDEO_STREAM)
            psa=packet_start_time(ffprobe,source,source_audio or AUDIO_STREAM)
            prv=packet_start_time(ffprobe,result,'0:v:0')
            pra=packet_start_time(ffprobe,result,result_audio)
            packet_delta=(pra-prv)-(psa-psv)
            print(f'Diagnostyka AV: pierwsze PTS: źródło V={psv:.6f}, A={psa:.6f}; wynik V={prv:.6f}, A={pra:.6f}.')
            print(f'Kontrola pakietów AV: zmiana {packet_delta:+.3f} s (limit {tolerance:.2f} s).')
            delta=packet_delta
            if abs(delta)<=tolerance:
                print('Rozbieżność metadanych początku: pakiety zachowują przesunięcie AV źródła.')
        checked += 1
        if abs(delta)>tolerance:
            differences.append(f'Różnica znaczników A/V przy {name}: zmiana {delta:+.3f} s (limit {tolerance:.2f} s).')
    if differences:
        raise AVTimingReview2624(' '.join(differences)+' Wymagany odsłuch; same timestampy nie potwierdzają rozjazdu treści. Szczegóły PTS są w dzienniku.')
    if not checked:
        print('OSTRZEŻENIE: nie można potwierdzić synchronizacji na podstawie metadanych.')


def packet_fps(ffprobe, source):
    """FPS zmierzony z DTS pierwszych pakietów TS, odporny na błędne r_frame_rate.
    Mediana usuwa wpływ uszkodzonych pojedynczych timestampów i przerw w TS.
    """
    try:
        raw = capture([ffprobe, '-v', 'error', '-read_intervals', '%+#400',
                       '-select_streams', VIDEO_STREAM.removeprefix('0:').rstrip('?'),
                       '-show_packets', '-show_entries', 'packet=dts_time,duration_time',
                       '-of', 'json', str(source)])
        packets = json.loads(raw).get('packets', [])
        stamps = []
        for packet in packets:
            try:
                t = float(packet['dts_time'])
                if math.isfinite(t):
                    stamps.append(t)
            except (KeyError, TypeError, ValueError):
                continue
        differences = [b-a for a, b in zip(stamps, stamps[1:]) if 1/240 <= b-a <= 1]
        if len(differences) >= 12:
            value = 1/median(differences)
            if 1 <= value <= 240:
                return value
    except (ValueError, OSError, ZeroDivisionError):
        pass
    return None


def parse_fps(text):
    try:
        fps = Fraction(str(text))
        return fps if 1 <= fps <= 240 else None
    except (TypeError, ValueError, ZeroDivisionError):
        return None


def select_video_fps(ffprobe, source, info):
    """W TS r_frame_rate bywa wielokrotnością faktycznego FPS (np. 100/25)."""
    if SOURCE_FPS:
        forced = parse_fps(SOURCE_FPS)
        require(forced is not None, 'SOURCE_FPS musi wynosić 1–240 (np. "25").')
        print(f'FPS ręcznie ustawiony: {forced}.')
        return forced
    average = parse_fps(info.get('avg_frame_rate'))
    nominal = parse_fps(info.get('r_frame_rate'))
    if info.get('field_order') in ('tt','bb','tb','bt') and average is not None:
        # A coded interlaced picture contains two fields. Packet/field rate is
        # not decoded picture rate (e.g. 1080i50 has 25 coded pictures/s).
        print(f'Przeplot {info["field_order"]}: {average} klatek/s (deklarowane r_frame_rate={nominal}).')
        return average
    measured = packet_fps(ffprobe, source)
    if measured:
        for candidate in (average, nominal):
            if candidate is not None and abs(float(candidate)/measured-1) <= 0.025:
                if nominal is not None and abs(float(nominal)/float(candidate)-1) > 0.05:
                    print(f'Uwaga: r_frame_rate={nominal}, ale pomiar DTS wskazuje {candidate} FPS.')
                return candidate
        # Wybieramy typowe wartości telewizyjne; nie stosujemy fałszywego r_frame_rate.
        standards = [Fraction(24000,1001), Fraction(24), Fraction(25),
                     Fraction(30000,1001), Fraction(30), Fraction(50),
                     Fraction(60000,1001), Fraction(60), Fraction(100), Fraction(120)]
        nearest = min(standards, key=lambda x: abs(float(x)-measured))
        chosen = nearest if abs(float(nearest)/measured-1) < 0.025 else Fraction(measured).limit_denominator(1001)
        print(f'FPS z rzeczywistych znaczników DTS: {chosen} (avg={average}, r={nominal}).')
        return chosen
    if average is not None and nominal is not None and abs(float(average)/float(nominal)-1) > 0.05:
        print(f'Uwaga: rozbieżne FPS w pliku TS: avg={average}, r={nominal}; używam avg.')
    result = average or nominal
    require(result is not None, 'Nie można ustalić FPS filmu. Ustaw SOURCE_FPS, np. "25".')
    return result


def video_metadata(ffprobe, source):
    """FPS i metadane kolorów wideo; ułamki zachowują 25 i 30000/1001."""
    selector = VIDEO_STREAM.removeprefix('0:').rstrip('?')
    raw = capture([ffprobe, '-v', 'error', '-select_streams', selector,
                   '-show_entries', 'stream=codec_name,field_order,r_frame_rate,avg_frame_rate,start_time,color_transfer,color_primaries,color_space,width,height,pix_fmt,bits_per_raw_sample',
                   '-of', 'json', str(source)])
    streams = json.loads(raw).get('streams', [])
    require(len(streams) == 1, f'Nie udało się odczytać parametrów obrazu: {source}')
    info = streams[0]
    return info


def audio_stream_exists(ffprobe, source):
    """Wyszukaj wybraną ścieżkę audio, także gdy jest opcjonalna."""
    selector = AUDIO_STREAM.removeprefix('0:').rstrip('?')
    raw = capture([ffprobe, '-v', 'error', '-select_streams', selector,
                   '-show_entries', 'stream=index,codec_type', '-of', 'json', str(source)])
    return any(item.get('codec_type') == 'audio'
               for item in json.loads(raw).get('streams', []))


def video_repair_filters(info):
    """Błędny transfer 'reserved' powoduje awarię swscaler; nie dotykamy poprawnego HDR."""
    if not REPAIR_INVALID_COLOR_TRC:
        return []
    trc = (info.get('color_transfer') or '').lower()
    space = (info.get('color_space') or '').lower()
    prim = (info.get('color_primaries') or '').lower()
    height = info.get('height') or 0
    bad = trc in ('', 'unknown', 'reserved', 'unspecified', 'reserved0', 'reserved1')
    likely_bt709 = (space == 'bt709' or prim == 'bt709' or
                    (trc in ('reserved', 'reserved0', 'reserved1') and height >= 720))
    if bad and likely_bt709:
        print(f'Naprawa kolorów: transfer {trc or "brak"} -> BT.709 (tylko metadane).')
        return ['setparams=color_trc=bt709']
    return []


def budget(ffprobe, source, audio_rate):
    vd = probe_duration(ffprobe, source, VIDEO_STREAM, 'video')
    ad = probe_duration(ffprobe, source, AUDIO_STREAM, 'audio')
    fraction = 1 - SIZE_RESERVE_PERCENT/100
    bitrate = math.floor((TARGET_SIZE_MB*1_000_000*8*fraction-audio_rate*ad)/vd/1000)
    require(1 <= bitrate <= 2147483647, 'Rozmiar jest za mały na dźwięk i obraz lub bitrate jest nieprawidłowy.')
    expected, duration = TARGET_SIZE_MB, vd
    if TEST_MODE:
        start, limit = seconds(TEST_START), seconds(TEST_DURATION)
        duration = max(0, min(vd-start, limit))
        require(duration > 0, 'TEST_START wypada poza końcem obrazu.')
        expected = (bitrate*1000*duration+audio_rate*max(0, min(ad-start, limit)))/8/fraction/1_000_000
    return bitrate, expected, duration


def video_options(pass_number, bitrate, sync, two_pass=True):
    size_mode = TARGET_SIZE_MB > 0
    preset = FIRST_PASS_PRESET if size_mode and pass_number == 1 else PRESET
    args = ['-c:v', VIDEO_CODEC, '-preset', preset, '-threads', str(THREADS),
            '-filter_threads', str(FILTER_THREADS), *sync]
    args += ['-b:v', f'{bitrate}k'] if size_mode else ['-crf', str(CRF)]
    if VIDEO_CODEC == 'libx265':
        params = X265_PARAMS
        if THREADS:
            params = ':'.join(filter(None, [params, f'pools={THREADS}']))
        if size_mode and two_pass and pass_number == 1:
            bf, wp, sc, ctu, cu = 4, 1, 40, 64, 8
            if PRESET == 'ultrafast':
                bf, wp, sc, ctu, cu = 3, 0, 0, 32, 16
            elif PRESET == 'superfast':
                bf, wp, ctu = 3, 0, 32
            elif PRESET in ('slower', 'veryslow', 'placebo'):
                bf = 8
            params = ':'.join(filter(None, [f'bframes={bf}:weightp={wp}:scenecut={sc}:ctu={ctu}:min-cu-size={cu}', params]))
        if size_mode and two_pass:
            # Własny katalog roboczy per film: brak litery dysku i backslash
            # w x265-params, dzięki temu Windows nie psuje pola stats.
            params = ':'.join(filter(None, [params, f'pass={pass_number}:stats=video.log']))
        if params:
            args += ['-x265-params', params]
    else:
        if size_mode and two_pass and pass_number == 1:
            bf, wp, mb, sc = 3, 2, 1, 40
            if PRESET == 'ultrafast':
                bf, wp, mb, sc = 0, 0, 0, 0
            elif PRESET == 'superfast':
                wp, mb = 1, 0
            elif PRESET in ('veryfast', 'faster', 'fast'):
                wp = 1
            elif PRESET == 'veryslow':
                bf = 8
            elif PRESET == 'placebo':
                bf = 16
            args += ['-bf', str(bf), '-weightp', str(wp), '-mbtree', str(mb), '-sc_threshold', str(sc)]
        if X264_PARAMS:
            args += ['-x264-params', X264_PARAMS]
        if size_mode and two_pass:
            args += ['-pass', str(pass_number), '-passlogfile', 'video']
    tag = VIDEO_TAG
    if tag == 'auto':
        tag = ('hvc1' if VIDEO_CODEC == 'libx265' else 'avc1') if OUTPUT_FORMAT in ('mp4', 'mov') else ''
    if tag:
        args += ['-tag:v', tag]
    return args


def frames_from_progress(path):
    data = dict(line.split('=', 1) for line in path.read_text().splitlines() if '=' in line)
    require(data.get('progress') == 'end' and data.get('frame', '').strip().isdigit(),
            'Nie można potwierdzić zakończenia przebiegu/liczby klatek.')
    frames = int(data['frame'])
    require(frames > 0, 'Przebieg nie zawiera klatek obrazu.')
    return frames


def validate():
    tracks=normalise_track_spec(TRACKS_JSON)
    normalise_ts_repair(TS_REPAIR_JSON)
    external=normalise_external_subtitles(EXTERNAL_SUBTITLES_JSON)
    require(not any(t['enabled'] for t in external) or OUTPUT_FORMAT in ('matroska','mp4','mov'),
            'Zewnętrzne pliki SRT wymagają wyniku MP4, MOV albo MKV.')
    require(VIDEO_CODEC in ('libx264', 'libx265'), 'VIDEO_CODEC: libx264 lub libx265.')
    require(VIDEO_ENCODER in ENCODERS2619,'Nieznany enkoder CPU/GPU.')
    require(VIDEO_HW_DECODE in ('Auto (GPU, gdy możliwe)','CPU'),'Nieznany tryb dekodowania.')
    require(GPU_MEMORY in ('Oszczędny (2 GB)','Standardowy'),'Nieznany tryb pamięci GPU.')
    require(VIDEO_DEPTH in (DEPTH_SOURCE,'8-bit','10-bit (HEVC)'),'Nieznana głębia koloru.')
    require(VIDEO_CODEC=='libx265' or VIDEO_DEPTH!='10-bit (HEVC)','10-bit wymaga kodeka H.265 / libx265.')
    require(isinstance(CRF, int) and 0 <= CRF <= 51, 'CRF: 0–51.')
    require(VIDEO_FPS_MODE in ('cfr', 'vfr', 'passthrough'), 'Nieprawidłowy VIDEO_FPS_MODE.')
    for name, value in [('TARGET_SIZE_MB', TARGET_SIZE_MB), ('SIZE_RESERVE_PERCENT', SIZE_RESERVE_PERCENT),
                        ('SIZE_TOLERANCE_PERCENT', SIZE_TOLERANCE_PERCENT)]:
        require(isinstance(value, (int, float)) and math.isfinite(value) and value >= 0, f'{name}: liczba nieujemna.')
    require(SIZE_RESERVE_PERCENT <= 20, 'Rezerwa: 0–20%.')
    presets = 'ultrafast superfast veryfast faster fast medium slow slower veryslow placebo'.split()
    require(PRESET in presets and FIRST_PASS_PRESET in presets, 'Nieznany preset.')
    for value in (OVERWRITE, TEST_MODE, NORMALIZE, SHOW_PROGRESS, NORMALIZE_TS_TIMESTAMPS,
                  REPAIR_INVALID_COLOR_TRC, GENERATE_MISSING_TS_PTS):
        require(value in (0, 1), 'Przełączniki: 0 lub 1.')
    if SOURCE_FPS:
        require(parse_fps(SOURCE_FPS) is not None, 'SOURCE_FPS musi wynosić 1–240.')
    require(isinstance(AV_SYNC_TOLERANCE_SECONDS, (int, float)) and
            math.isfinite(AV_SYNC_TOLERANCE_SECONDS) and
            0 < AV_SYNC_TOLERANCE_SECONDS <= 5,
            'AV_SYNC_TOLERANCE_SECONDS musi wynosić > 0 i <= 5 sekund.')
    require(isinstance(THREADS, int) and 0 <= THREADS <= 256, 'THREADS: 0–256.')
    require(isinstance(FILTER_THREADS,int) and 0<=FILTER_THREADS<=256,'Wątki filtrów: 0–256.')
    require(FFMPEG_ENGINE in ('Auto','FFmpeg 5','FFmpeg 8','Własne ścieżki'),'Nieznany wybór FFmpeg.')
    require(isinstance(AUDIO_CHANNELS, int) and 1 <= AUDIO_CHANNELS <= 64, 'AUDIO_CHANNELS: 1–64.')
    require(AUDIO_CODEC and OUTPUT_FORMAT and VIDEO_STREAM and AUDIO_STREAM, 'Puste ustawienie kodeka, formatu lub ścieżki.')
    require(re.fullmatch('[a-zA-Z0-9]+', OUTPUT_EXTENSION), 'Rozszerzenie: bez kropki.')
    for name in (OUTPUT_SUFFIX, ERROR_LOG_NAME):
        require(name and name not in ('.', '..') and not re.search(r'[<>:"/\\|?*\x00-\x1f]', name), 'Nieprawidłowa nazwa/dopisek pliku Windows.')
    if TEST_MODE:
        seconds(TEST_START)
        require(seconds(TEST_DURATION) > 0, 'TEST_DURATION musi być dodatni.')
    if TARGET_SIZE_MB:
        require(re.fullmatch(r'0:(v:\d+|\d+)', VIDEO_STREAM), 'Wymagana pojedyncza ścieżka obrazu.')
        if tracks['audio_mode']=='legacy':
            require(re.fullmatch(r'0:(a:\d+|\d+)\??', AUDIO_STREAM), 'Wybierz dźwięk w oknie „Dźwięk i napisy” albo podaj pojedynczą ścieżkę dźwięku.')
        selected = X264_PARAMS if VIDEO_CODEC == 'libx264' else X265_PARAMS
        require(not re.search(r'(^|:)(crf|qp|bitrate|pass|stats|lossless|no-lossless)=', selected), 'Usuń parametry sterowania bitrate/statystykami z parametrów kodera.')
        match = re.fullmatch(r'(\d+(?:\.\d+)?)([kKmM]?)', AUDIO_BITRATE)
        require(match, 'AUDIO_BITRATE: np. 96k, 96000 lub 0.128M.')
        rate = float(match[1])*{'': 1, 'k': 1000, 'm': 1000000}[match[2].lower()]
        require(rate > 0, 'Bitrate audio musi być dodatni.')
        return round(rate)
    return 0


def same_file(a, b):
    return a.resolve() == b.resolve() or (a.exists() and b.exists() and os.path.samefile(a, b))


def video_sync_options(help_text):
    # Nowe FFmpeg drukuje np. -fps_mode[:<stream_spec>], starsze samą nazwę.
    # Nie wymagaj dosłownej spacji po opcji i nie szukaj jej tylko w opisie.
    def has_option(name):
        return re.search(r'^\s*-' + re.escape(name) + r'(?=[\s\[:]|$)',
                         help_text, re.MULTILINE) is not None
    if has_option('fps_mode'):
        return ['-fps_mode:v', VIDEO_FPS_MODE]
    if has_option('vsync'):
        return ['-vsync', VIDEO_FPS_MODE]
    raise ValueError('Nie wykryto fps_mode ani vsync w pomocy FFmpeg. Sprawdź używany ffmpeg.exe.')


def engine_main(argv):
    global _VIDEO_BACKEND2618, _TOOL_PATHS
    if argv and argv[0] in ('--help', '-h'):
        print(__doc__)
        return 0
    require(len(argv) <= 2, 'Podaj najwyżej listę i katalog wynikowy.')
    session_settings={key:globals()[key] for key in SETTINGS_KEYS}
    list_path = Path(argv[0] if argv else INPUT_FILE).absolute()
    out_dir = Path(argv[1] if len(argv) > 1 else OUTPUT_DIR).absolute()
    lines = list_path.read_text(encoding='utf-8-sig').splitlines()
    ffmpeg = executable('ffmpeg')
    ffprobe = executable('ffprobe')  # Kontrola AV zawsze wymaga ffprobe.
    session_tools={'ffmpeg':ffmpeg,'ffprobe':ffprobe}
    encoders = capture([ffmpeg, '-hide_banner', '-encoders'])
    help_text = capture([ffmpeg, '-hide_banner', '-h', 'full'])
    audio_cache={}
    out_dir.mkdir(parents=True, exist_ok=True)
    Path(TEMP_DIR).mkdir(parents=True, exist_ok=True)
    error_log = out_dir/ERROR_LOG_NAME
    require(not error_log.is_symlink() and not same_file(error_log, list_path), 'Dziennik koliduje z listą lub jest dowiązaniem.')
    # Sprawdzenie przed wyzerowaniem dziennika, także gdy wskazuje na film z listy.
    for line in lines:
        if line.strip() and not line.lstrip().startswith('#'):
            try:
                source, _ = parse_line(line)
            except ValueError:
                continue
            require(not same_file(error_log, source), 'Dziennik błędów koliduje z plikiem wejściowym.')
    error_log.write_text('', encoding='utf-8')
    selected = False
    test_input = Path(TEST_FILE).absolute() if TEST_MODE and TEST_FILE else None
    if test_input:
        require(test_input.is_file(), f'Brak TEST_FILE: {test_input}')
    converted = skipped = failed = reviewed = total = 0
    outputs = {}
    print(f'Wideo: {VIDEO_CODEC} | cel: {TARGET_SIZE_MB} MB (0 = CRF {CRF}) | analiza: {FIRST_PASS_PRESET} | wynik: {PRESET}')
    for number, line in enumerate(lines, 1):
        if TEST_MODE and selected:
            break
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        total += 1
        check_cancel()
        engine_event('item_start', index=number-1, path=line)
        temp_output = None
        conversion_complete=False
        work = None
        try:
            globals().update(session_settings)
            globals().update(globals().get('_ENTRY_SETTINGS',{}).get(number-1,{}))
            audio_rate=validate()
            sync=video_sync_options(help_text)
            print(f'Parametry filmu: {VIDEO_CODEC}, {TARGET_SIZE_MB} MB / CRF {CRF}, analiza {FIRST_PASS_PRESET}, wynik {PRESET}.')
            print(f'Synchronizacja obrazu: {sync[0]} {sync[1]} (ta sama w obu przebiegach).')
            source, vf = parse_line(line)
            if test_input and not same_file(source, test_input):
                continue
            require(source.is_file(), f'Brak filmu: {source}')
            ffmpeg,ffprobe=select_engine2624(source,','.join(filter(None,[vf,VIDEO_FILTER])),session_tools)
            encoders=capture([ffmpeg,'-hide_banner','-encoders'])
            help_text=capture([ffmpeg,'-hide_banner','-h','full'])
            sync=video_sync_options(help_text)
            _TOOL_PATHS={'ffmpeg':ffmpeg,'ffprobe':ffprobe}
            if TEST_MODE:
                selected = True
            info=video_metadata(ffprobe,source)
            _VIDEO_BACKEND2618=resolve_encoder2618(ffmpeg,info)
            if _VIDEO_BACKEND2618['depth']==10 and any(parse_video_filter(p)['kind']=='delogo' for p in split_filter_chain(','.join(filter(None,[vf,VIDEO_FILTER])))):
                raise ValueError('DeLogo w FFmpeg 5/8 obsługuje 8-bit. Aby uniknąć cichej utraty precyzji, wybierz jawnie wyjście 8-bit albo wyłącz DeLogo dla materiału 10-bit.')
            require(re.search(r'\s'+re.escape(_VIDEO_BACKEND2618['codec'])+r'\s',encoders),'FFmpeg nie obsługuje '+_VIDEO_BACKEND2618['codec'])
            announce_encoder2618()
            suffix=output_suffix({key:globals()[key] for key in SETTINGS_KEYS})
            output = out_dir/(source.stem+suffix+'.'+OUTPUT_EXTENSION)
            key = os.path.normcase(str(output))
            require(key not in outputs or same_file(outputs[key], source), f'Kolizja nazw wyników: {output}')
            outputs[key] = source
            require(not same_file(source, output) and not same_file(list_path, output), 'Wynik koliduje z wejściem/listą.')
            require(not same_file(error_log, output), 'Wynik koliduje z dziennikiem.')
            if output.exists() or output.is_symlink():
                if not OVERWRITE:
                    print(f'Pomijam istniejący wynik: {output}')
                    skipped += 1
                    engine_event('item_end', status='skipped', output=str(output))
                    continue
                require(output.is_file() and not output.is_symlink(), 'Wynik nie jest zwykłym plikiem.')
            engine_event('stage', text='Analiza źródła', status='analysis')
            global _CURRENT_DURATION
            _CURRENT_DURATION = probe_duration(ffprobe, source, VIDEO_STREAM, 'video')
            source_duration=_CURRENT_DURATION
            if TEST_MODE:
                _CURRENT_DURATION = max(0, min(_CURRENT_DURATION-seconds(TEST_START), seconds(TEST_DURATION)))
                require(_CURRENT_DURATION > 0,
                        f'Początek próbki {TEST_START} ({seconds(TEST_START):.3f} s) wypada za końcem filmu '
                        f'({source_duration:.3f} s). Ustaw wcześniejszy początek próbki.')
            engine_event('source_info',duration=_CURRENT_DURATION,passes=2 if TARGET_SIZE_MB else 1,
                         codec=VIDEO_CODEC,preset=PRESET)
            is_ts = source.suffix.lower() in ('.ts', '.mts', '.m2ts')
            repair_filters = video_repair_filters(info) if is_ts else []
            plan=resolve_media_plan(ffprobe,source,{key:globals()[key] for key in SETTINGS_KEYS})
            audio_present=bool(plan['audio'])
            audio_filter=''
            if audio_present and not plan['audio_copy']:
                require(re.search(r'\s'+re.escape(AUDIO_CODEC)+r'\s',encoders),f'FFmpeg nie obsługuje {AUDIO_CODEC}.')
                audio_key=(AUDIO_MIX_FILTER,AUDIO_NORMALIZE_FILTER,NORMALIZE,AUDIO_CHANNELS)
                if audio_key not in audio_cache:
                    audio_filter=','.join(filter(None,[AUDIO_MIX_FILTER,AUDIO_NORMALIZE_FILTER if NORMALIZE else '']))
                    audio_filter=compatible_limiter(ffmpeg,compatible_audio_filter(ffmpeg,audio_filter))
                    check_audio_filter(ffmpeg,audio_filter)
                    audio_cache[audio_key]=audio_filter
                audio_filter=audio_cache[audio_key]
            print('Wybrane audio: '+(', '.join(language_label(t['language'])+' #'+str(t['position']+1) for t in plan['audio']) or 'brak'))
            print('Wybrane napisy: '+(', '.join(language_label(t['language'])+' '+(Path(t['external']['path']).name+' (zewnętrzny SRT)' if 'external' in t else '#'+str(t['position']+1)) for t in plan['subtitles']) or 'brak'))
            if plan['audio_copy']:print('Dźwięk jest kopiowany bez zmiany kodeka, kanałów i głośności.')
            if plan['subtitles'] and TARGET_SIZE_MB:print('Cel MB uwzględnia wybrane audio; nieznany narzut napisów może zwiększyć rozmiar wyniku.')
            if not audio_present:
                print('Film bez ścieżki audio: pomijam filtry i kodowanie dźwięku.')
            if is_ts and NORMALIZE_TS_TIMESTAMPS:
                require(not audio_present,
                        'NORMALIZE_TS_TIMESTAMPS=1 odbudowuje czas tylko obrazu '
                        'i mogłoby rozsynchronizować dźwięk! Ustaw =0.')
            # Dla TS z błędnym r_frame_rate wymuszamy rzeczywiste FPS wyłącznie
            # na WYJŚCIU CFR; NIE przeliczamy PTS obrazu na podstawie liczby klatek.
            rate = None
            if is_ts and (NORMALIZE_TS_TIMESTAMPS or VIDEO_FPS_MODE == 'cfr'):
                fps = select_video_fps(ffprobe, source, info)
                rate = f'{fps.numerator}/{fps.denominator}'
            if is_ts and NORMALIZE_TS_TIMESTAMPS:
                repair_filters += ['settb=AVTB', f'setpts=N/(({rate})*TB)']
                print(f'Film BEZ AUDIO: odbudowa PTS obrazu z klatek {rate} FPS.')
            elif is_ts:
                print('Synchronizacja TS: zachowuję oryginalną wspólną oś czasu PTS obrazu i audio.')
                if rate:
                    print(f'CFR TS: wymuszam poprawne {rate} FPS, bez zmieniania czasu PTS klatek.')
            work = Path(tempfile.mkdtemp(prefix='detektywi.', dir=TEMP_DIR)).absolute()
            log = work/'ffmpeg.log'
            prepare_teletext_subtitles(ffmpeg,source,plan,work)
            prepare_ts_plan(ffmpeg,source,plan,work,{key:globals()[key] for key in SETTINGS_KEYS},source_duration)
            if TARGET_SIZE_MB and _VIDEO_BACKEND2618['gpu'] and VIDEO_FPS_MODE!='cfr':
                reason='Dokładny montaż / VFR wymaga zachowania nieregularnych czasów klatek. GPU 2PASS 2.6.20 obsługuje CFR. Wybierz CPU (2 przebiegi) albo CFR dla materiału bez dokładnego montażu.'
                require(VIDEO_ENCODER==ENCODER_AUTO,reason)
                _VIDEO_BACKEND2618=cpu_backend2618(_VIDEO_BACKEND2618['depth'],reason+' Auto wybiera dwa przebiegi CPU.')
            if plan.get('timeline'):
                _CURRENT_DURATION=plan['timeline']['duration']
                engine_event('source_info',duration=_CURRENT_DURATION,passes=2 if TARGET_SIZE_MB else 1,codec=VIDEO_CODEC,preset=PRESET)
            bitrate, expected = 0, 0
            if TARGET_SIZE_MB:
                bitrate, expected, duration = media_budget(ffprobe, source, plan, audio_rate)
                print(f'Obraz: {bitrate} kb/s | czas: {duration:.3f} s | cel wyniku: {expected:.3f} MB')
            fd, temp_name = tempfile.mkstemp(prefix='.detektywi.', suffix='.'+OUTPUT_EXTENSION, dir=out_dir)
            os.close(fd)
            temp_output = Path(temp_name)
            base = [ffmpeg, '-hide_banner', '-nostdin', '-loglevel', FFMPEG_LOGLEVEL, '-y', '-stats' if SHOW_PROGRESS else '-nostats']
            if TEST_MODE and not plan.get('timeline'):
                base += ['-ss', str(TEST_START)]
            if plan.get('ts_repair',{}).get('enabled') and (plan['ts_repair'].get('kind')!='edit26' or plan['ts_repair'].get('automatic')):
                base+=['-fflags','+genpts+discardcorrupt','-err_detect','ignore_err']
            elif is_ts and GENERATE_MISSING_TS_PTS:
                base += ['-fflags', '+genpts']
            if plan.get('timeline') or plan.get('ts_repair',{}).get('enabled'):
                offset=float(plan['format'].get('start_time') or 0)
                if plan.get('timeline',{}).get('kind')=='edit26':offset=max(0,offset)
                if TEST_MODE and not plan.get('timeline'):offset+=seconds(TEST_START)
                base+=['-copyts','-itsoffset',format(-offset,'.6f')]
            if plan.get('timeline',{}).get('working_range'):
                low,high=plan['timeline']['working_range'];seek=max(0,low-3.)
                if seek>0:base+=['-ss',f'{seek:.7f}']
                base+=['-t',f'{high-seek+2.:.7f}']
            protected_audio=stable_audio_input_options(plan,audio_filter)
            if protected_audio:
                base+=protected_audio
                print('AC3/E-AC3: zachowuję stan filtrów audio przy zmianie metadanych miksowania; bez kasowania bufora normalizacji.')
            base += ['-i', str(source)]
            base += external_subtitle_inputs(plan,work,seconds(TEST_START) if TEST_MODE else 0,_CURRENT_DURATION)
            base += ['-map','[tsvideo]' if plan.get('timeline') else VIDEO_STREAM]
            if plan.get('timeline'):base+=['-t',format(_CURRENT_DURATION,'.6f')]
            elif TEST_MODE:base += ['-t', str(TEST_DURATION)]
            combined = ','.join(filter(None, [*repair_filters, vf, VIDEO_FILTER]))
            if plan.get('timeline'):
                graph=work/'ts_filtry.txt';graph.write_text(ts_filter_graph(plan,combined,audio_filter,rate or '25',VIDEO_STREAM),encoding='utf-8')
                graph_option='-filter_complex_script' if re.search(r'^\s*-filter_complex_script(?=[\s\[]|$)',help_text,re.M) else '-/filter_complex'
                base+=[graph_option,str(graph),'-filter_complex_threads',str(FILTER_THREADS)]
            elif combined:
                base += ['-vf', combined]
            print(f'\nPrzetwarzam: {source}\nFiltry: {combined}')
            prepare_gpu_pipeline2619(ffmpeg,source,info,plan,combined)
            announce_encoder2618()
            def build_command(pass_number, two_pass=True):
                command = accelerated_base2619(base,_VIDEO_BACKEND2618,plan) + video_options(pass_number, bitrate, sync, two_pass=two_pass)
                if plan.get('timeline',{}).get('kind')=='edit26':command+=['-enc_time_base:v','1:1000000']
                if is_ts and rate and (NORMALIZE_TS_TIMESTAMPS or VIDEO_FPS_MODE == 'cfr'):
                    command += ['-r:v', rate]
                if TARGET_SIZE_MB and two_pass:
                    progress_path = work/f'progress-{pass_number}.log'
                    command += ['-progress', str(progress_path)]
                # Nigdy nie stosuj -frames:v: może uciąć film przed końcem.
                command += media_output_options(plan,audio_filter,{key:globals()[key] for key in SETTINGS_KEYS},
                                                include_subtitles=not(pass_number==1 and two_pass))
                if pass_number == 1 and two_pass:
                    command += ['-sn', '-dn', '-f', 'null', os.devnull]
                else:
                    if MOVFLAGS:
                        command += ['-movflags', MOVFLAGS]
                    if plan.get('timeline',{}).get('kind')=='edit26':command+=['-avoid_negative_ts','disabled']
                    command += ['-f', OUTPUT_FORMAT, str(temp_output)]
                return command

            fallback_one_pass = False
            gpu_done=False
            failed_gpu=set()
            while _VIDEO_BACKEND2618['gpu']:
                try:
                    if TARGET_SIZE_MB:
                        run_gpu_two_pass2620(ffmpeg,ffprobe,base,sync,plan,audio_filter,bitrate,
                                             temp_output,work,log,info,rate)
                    else:
                        engine_event('pass',number=1,total=1,fallback=False)
                        run_ffmpeg(build_command(2,two_pass=False),log,work)
                    gpu_done=True
                    break
                except GPUFinalizationError2622:
                    # The GPU already encoded the complete movie. Switching
                    # devices cannot repair a mux/storage/verification failure.
                    raise
                except (ValueError,OSError) as exc:
                    previous=_VIDEO_BACKEND2618
                    temp_output.unlink(missing_ok=True)
                    if previous.get('input_options') and not previous.get('force_cpu_decode'):
                        # Keep a working encoder if only decoding/VRAM or a GPU filter failed.
                        print('Uwaga: ścieżka dekodowania / filtrów GPU nie powiodła się. Ponawiam z dekodowaniem CPU i tym samym enkoderem GPU: '+str(exc))
                        previous['force_cpu_decode']=True
                        prepare_gpu_pipeline2619(ffmpeg,source,info,plan,combined)
                        announce_encoder2618()
                        continue
                    if VIDEO_ENCODER!=ENCODER_AUTO:raise
                    failed_gpu.add(previous.get('kind','qsv'))
                    print('Uwaga: kodowanie '+previous['label']+' nie powiodło się. Auto sprawdza kolejny enkoder: '+str(exc))
                    _VIDEO_BACKEND2618=resolve_encoder2618(ffmpeg,info,excluded=failed_gpu)
                    _VIDEO_BACKEND2618['reason']='Ponowienie po błędzie '+previous['label']+'. '+_VIDEO_BACKEND2618.get('reason','')
                    prepare_gpu_pipeline2619(ffmpeg,source,info,plan,combined)
                    announce_encoder2618()
            if not gpu_done:
                if TARGET_SIZE_MB:
                    first_frames = None
                    try:
                        for pass_number in (1, 2):
                            print(f'Przebieg {pass_number}/2')
                            engine_event('pass', number=pass_number, total=2, fallback=False)
                            run_ffmpeg(build_command(pass_number), log, work)
                            frames = frames_from_progress(work/f'progress-{pass_number}.log')
                            print(f'Przebieg {pass_number}: {frames} klatek ({VIDEO_FPS_MODE}).')
                            if pass_number == 1:
                                first_frames = frames
                            else:
                                require(frames == first_frames,
                                        f'Niezgodna liczba klatek: {first_frames} / {frames}.')
                    except (ValueError, OSError) as pass_error:
                        if VIDEO_ENCODER!=ENCODER_CPU:
                            raise ValueError('Nie udało się wykonać pełnych dwóch przebiegów. Nie zapisuję wyniku jednoprzebiegowego w trybie GPU / Auto. '+str(pass_error)) from pass_error
                        # Uszkodzone TS mogą podać inną liczbę klatek przy kolejnym
                        # dekodowaniu. Nie obcinamy wyniku: ponawiamy jako ABR, 1 przebieg.
                        print(f'Uwaga: kodowanie 2-przebiegowe nie powiodło się: {pass_error}')
                        print('Awaryjnie koduję CAŁY film w jednym przebiegu z wyliczonym bitrate.')
                        fallback_one_pass = True
                        temp_output.unlink(missing_ok=True)
                        engine_event('pass', number=1, total=1, fallback=True)
                        run_ffmpeg(build_command(2, two_pass=False), log, work)
                else:
                    engine_event('pass', number=1, total=1, fallback=False)
                    run_ffmpeg(build_command(2, two_pass=False), log, work)

            conversion_complete=True
            av_review_messages=[]
            if fallback_one_pass:
                # Nie podpisuj wyniku ABR jako "2pass". Użyj odrębnej nazwy,
                # bez nadpisywania wcześniejszych plików przy OVERWRITE=0.
                fallback_suffix = suffix.replace('_2pass_', '_ABR_1pass_')
                fallback_output = out_dir/(source.stem + fallback_suffix + '.' + OUTPUT_EXTENSION)
                require(not same_file(source, fallback_output) and
                        not same_file(error_log, fallback_output) and
                        not same_file(list_path, fallback_output),
                        'Kolizja nazwy wyniku awaryjnego.')
                require(OVERWRITE or not fallback_output.exists(),
                        f'Istnieje już wynik awaryjny: {fallback_output}')
                output = fallback_output
                print('Zapis awaryjny zostanie oznaczony w nazwie jako ABR_1pass.')
            engine_event('stage', text='Kontrola wyniku', status='verify')
            if TEST_MODE:
                packets = capture([ffprobe, '-v', 'error', '-select_streams', 'v:0', '-count_packets',
                                   '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', str(temp_output)]).strip()
                require(packets.isdigit() and int(packets) > 0, 'Próbka nie zawiera obrazu. Sprawdź TEST_START.')
            require(temp_output.stat().st_size > 0, 'Pusty wynik.')
            # Weryfikacja kompletnosci PRZED przeniesieniem MP4 na docelowa nazwe.
            # MP4 moze miec pelne audio, ale tylko 11 minut obrazu: mierz VIDEO.
            if ffprobe:
                source_video_duration = (plan['timeline']['duration'] if plan.get('timeline') else duration if TARGET_SIZE_MB else
                                         probe_duration(ffprobe, source, VIDEO_STREAM, 'video'))
                if TEST_MODE and not TARGET_SIZE_MB and not plan.get('timeline'):
                    source_video_duration = max(0, min(source_video_duration-seconds(TEST_START), seconds(TEST_DURATION)))
                result_video_duration = probe_duration(ffprobe, temp_output, '0:v:0', 'video')
                # Poprzednie 5% oznaczało np. 2 min brakującego obrazu na 40 min filmu.
                allowed_gap = max(0.5, min(2.0, source_video_duration*0.002))
                print(f'Kontrola długości obrazu: źródło {source_video_duration:.2f} s '
                      f'| wynik {result_video_duration:.2f} s')
                require(result_video_duration + allowed_gap >= source_video_duration,
                        f'WYNIK NIEKOMPLETNY! Film ma {result_video_duration/60:.1f} min '
                        f'zamiast około {source_video_duration/60:.1f} min. '
                        'Nie zapisuję skróconego MP4. Sprawdź plik TS, jego FPS i błędy dekodowania.')
                if plan.get('timeline'):
                    verify_ts_result(ffprobe,temp_output,plan['timeline'],len(plan['audio']))
                elif audio_present and not TEST_MODE:
                    for position,track in enumerate(plan['audio']):
                        tolerance=max(.05,2/float(parse_fps(rate or info.get('avg_frame_rate')) or 25)) if gpu_done else None
                        try:verify_av_sync(ffprobe,source,temp_output,f"0:{track['index']}",f'0:a:{position}',tolerance=tolerance)
                        except AVTimingReview2624 as exc:av_review_messages.append(str(exc))
                elif audio_present and TEST_MODE:
                    print('Tryb TEST_MODE: pełna kontrola startu/końca AV dotyczy tylko całego filmu.')
            if TARGET_SIZE_MB:
                actual = temp_output.stat().st_size/1_000_000
                delta = 100*(actual/expected-1)
                print(f'Rozmiar: {actual:.3f} MB | cel: {expected:.3f} MB | różnica: {delta:+.1f}%')
                if abs(delta) > SIZE_TOLERANCE_PERCENT:
                    print('Ostrzeżenie: przekroczono tolerancję rozmiaru; rozmiar jest przybliżony.')
            verify_media_output(ffprobe,temp_output,plan)
            check_cancel()
            if av_review_messages:raise AVTimingReview2624(' '.join(av_review_messages))
            if OVERWRITE:
                os.replace(temp_output, output)
            elif os.name == 'nt':
                os.rename(temp_output, output)  # Windows: błąd, gdy cel pojawił się w międzyczasie.
            else:
                os.link(temp_output, output)  # Testy poza Windows: również bez nadpisywania.
                temp_output.unlink()
            if plan.get('timeline',{}).get('kind')=='edit26':
                report=dict(version=APP_VERSION,source=ts_signature(source),output=str(output),cuts=plan['timeline']['cuts'],
                    duration=plan['timeline']['duration'],analysis=plan['timeline'].get('analysis',{}),
                    verification=plan['timeline'].get('verification',{}),subtitles=plan.get('subtitle_report',[]),
                    working_range=plan['timeline'].get('working_range'),frame_selection=dict(expected_frames=len(plan['timeline']['expected_pts']),source_ranges=plan['timeline'].get('source_frame_ranges',[])))
                try:atomic_json(str(output)+'.montaz.json',report)
                except OSError as exc:print('Nie zapisano dodatkowego raportu: '+str(exc))
            converted += 1
            print(f'Zapisano: {output}')
            engine_event('item_end', status='done', output=str(output), size_mb=output.stat().st_size/1_000_000)
        except (ValueError, OSError) as exc:
            review_output=None
            if conversion_complete and temp_output is not None:
                try:review_output=preserve_encoded_candidate263(temp_output,source,strict=isinstance(exc,AVTimingReview2624))
                except OSError as save_error:
                    exc=OSError(str(exc)+' Nie udało się zachować pliku: '+str(save_error))
                    if temp_output.is_file():
                        review_output=temp_output
                if review_output is not None and (not review_output.is_file() or review_output.stat().st_size<=0):
                    review_output=None
                if review_output is not None:
                    temp_output=None
                    print('Zachowano ukończony plik do sprawdzenia: '+str(review_output))
            detail=str(exc)+((' Ukończony plik do sprawdzenia: '+str(review_output)) if review_output is not None else '')
            needs_review=isinstance(exc,AVTimingReview2624) and review_output is not None
            if needs_review:reviewed+=1
            else:failed+=1
            engine_event('item_end', status='review' if needs_review else 'error', message=detail,
                         output=str(review_output) if review_output is not None else '',verification='needs_review' if needs_review else 'failed')
            message = f'[Wiersz {number}] {detail}'
            print(message, file=sys.stdout if needs_review else sys.stderr)
            with error_log.open('a', encoding='utf-8') as stream:
                stream.write(message+'\n')
                if work and (work/'ffmpeg.log').exists():
                    stream.write((work/'ffmpeg.log').read_text(encoding='utf-8')+'\n')
        finally:
            if temp_output:
                temp_output.unlink(missing_ok=True)
            if work:
                shutil.rmtree(work, ignore_errors=True)
    if not total or (TEST_MODE and not selected):
        failed += 1
        message = 'Lista jest pusta lub nie znaleziono filmu do testu.'
        print(message)
        with error_log.open('a', encoding='utf-8') as stream:
            stream.write(message+'\n')
    engine_event('summary', converted=converted, skipped=skipped, failed=failed,reviewed=reviewed)
    print(f'\nGotowe: {converted} | Do sprawdzenia A/V: {reviewed} | Pominięte: {skipped} | Błędy: {failed}')
    if failed:
        print(f'Szczegóły: {error_log}')
        return 1
    if reviewed:
        print(f'Kontrola wymaga oceny: {error_log}')
        return 3  # Completed files awaiting review; distinct from success/error.
    error_log.unlink(missing_ok=True)
    return 0


# ── Integracja silnika z interfejsem. Konwersja pracuje w osobnym procesie. ──
import copy
import datetime
import io
import queue
import stat
import threading
import time
import traceback
import uuid

APP_VERSION = '2.6.25 GPU CROP AV' if os.name=='nt' else '2.6.25 MX GPU CROP AV'
# Zasoby EXE / AppImage mogą być rozpakowane w katalogu tymczasowym. Gotowe filmy
# i ustawienia nie mogą być tam zapisywane.
BUNDLE_DIR = Path(getattr(sys,'_MEIPASS',Path(__file__).resolve().parent))
APP_DIR = Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent


def default_output_directory():
    return Path.home()/'Videos'/'KonwerterWideo'/'wyniki' if getattr(sys,'frozen',False) else APP_DIR/'wyniki'


SETTINGS_KEYS = (
    'OUTPUT_DIR ERROR_LOG_NAME TEMP_DIR OUTPUT_SUFFIX OVERWRITE TARGET_SIZE_MB '
    'SIZE_RESERVE_PERCENT SIZE_TOLERANCE_PERCENT TEST_MODE TEST_FILE TEST_START TEST_DURATION '
    'FFMPEG_ENGINE FILTER_THREADS VIDEO_ENCODER VIDEO_HW_DECODE GPU_MEMORY VIDEO_DEPTH VIDEO_CODEC PRESET FIRST_PASS_PRESET CRF THREADS X265_PARAMS X264_PARAMS VIDEO_STREAM '
    'VIDEO_TAG VIDEO_FPS_MODE VIDEO_FILTER NORMALIZE_TS_TIMESTAMPS SOURCE_FPS '
    'AV_SYNC_TOLERANCE_SECONDS GENERATE_MISSING_TS_PTS REPAIR_INVALID_COLOR_TRC '
    'AUDIO_STREAM TRACKS_JSON EXTERNAL_SUBTITLES_JSON TS_REPAIR_JSON AUDIO_CODEC AUDIO_BITRATE AUDIO_CHANNELS NORMALIZE AUDIO_MIX_FILTER '
    'AUDIO_NORMALIZE_FILTER OUTPUT_FORMAT OUTPUT_EXTENSION MOVFLAGS FFMPEG_LOGLEVEL SHOW_PROGRESS'
).split()
DEFAULTS = {key: copy.deepcopy(globals()[key]) for key in SETTINGS_KEYS}
DEFAULTS.update(OUTPUT_DIR=str(default_output_directory()), FFMPEG_PATH='', FFPROBE_PATH='',FORCE_DAR_16_9=0)
# Profile przenoszą parametry kodowania, bez lokalnych ścieżek, zgody na
# nadpisywanie wyników i wyboru próbki. Każdy film zachowuje własną kopię profilu.
PROFILE_KEYS = tuple(k for k in DEFAULTS if k not in {
    'OUTPUT_DIR','ERROR_LOG_NAME','TEMP_DIR','OVERWRITE','TEST_MODE','TEST_FILE',
    'TEST_START','TEST_DURATION','FFMPEG_PATH','FFPROBE_PATH','FFMPEG_LOGLEVEL','SHOW_PROGRESS',
    'EXTERNAL_SUBTITLES_JSON','TS_REPAIR_JSON'})
_ENTRY_SETTINGS = {}
CURRENT_EVENT = {'index': -1}
_CURRENT_DURATION = 0.0
_PASS_NUMBER = _PASS_TOTAL = 1
_CANCEL_PATH = None
_TOOL_PATHS = {}
_TOOL_DIRS = []
_emit_callback = None


class ConversionCancelled(BaseException):
    """Osobny wyjątek: zatrzymanie nie może uruchomić awaryjnego kodowania ABR."""


class GPUFinalizationError2622(ValueError):
    """A mux/storage/verification failure is not a GPU driver failure."""


class AVTimingReview2624(ValueError):
    """Timestamp differences require review; they do not prove content desync."""


def engine_event(kind, **data):
    global _PASS_NUMBER, _PASS_TOTAL
    if kind == 'item_start':
        CURRENT_EVENT['index'] = data['index']
    if kind == 'pass':
        _PASS_NUMBER, _PASS_TOTAL = data['number'], data['total']
    context=globals().get('_GPU_PROGRESS2620')
    if kind=='progress':
        # FFmpeg reports FPS=0 for jobs shorter than its measurement interval.
        # Derive a measured average from completed pictures and real wall time.
        try:frames=max(0,int(data.get('frame',0)))
        except (ValueError,TypeError):frames=0
        wall=max(.001,float(data.get('wall_seconds',0)))
        if frames:data['fps']=f'{frames/wall:.1f}'
        elif str(data.get('fps','')) in ('0','0.00','N/A'):data['fps']='—'
        if context:
            phase=context.get('phase','encode')
            elapsed=min(context['length'],max(0,data.get('seconds',0)))
            if phase!='mux' and context.get('rate') and frames:
                elapsed=min(context['length'],frames/context['rate'])
            data['seconds']=context['start']+elapsed
            data['duration']=context['duration']
            data['wall_seconds']=wall=max(.001,time.monotonic()-context['started'])
            data['instant_speed']=data.get('speed','—')
            data['phase']=phase
            if phase=='mux':
                data['fps']='—'  # Packets are copied, not encoded pictures.
                data['fraction']=min(.99,.95+.04*elapsed/max(.001,context['duration']))
            else:
                data['frame']=frames=context.get('first_frame',0)+min(frames,context.get('frames',frames))
                data['fps']=f'{frames/wall:.1f}' if frames else '—'
                data['fraction']=min(.95,(0 if phase=='analysis' else .5)+
                    (.5 if phase=='analysis' else .45)*data['seconds']/context['duration'])
            data['speed']=f"{data['seconds']/wall:.3f}x" if data['seconds'] else '—'
    event = {'type': kind, 'index': CURRENT_EVENT['index'], **data}
    if _emit_callback:
        _emit_callback(event)


def check_cancel():
    if _CANCEL_PATH and Path(_CANCEL_PATH).exists():
        raise ConversionCancelled()


def process_options():
    return {'creationflags': subprocess.CREATE_NO_WINDOW} if os.name == 'nt' else {}


def worker_command(config_path,event_file=True):
    if getattr(sys,'frozen',False):
        command=[sys.executable,'--worker',str(config_path)]
    else:
        python=sys.executable
        if os.name=='nt' and Path(python).name.lower()=='pythonw.exe':
            python=str(Path(python).with_name('python.exe'))
        command=[python,str(Path(__file__).resolve()),'--worker',str(config_path)]
    return command+(['--events'] if event_file else [])


def read_worker_journal(path,proc):
    """Pełne wiersze JSON; działa również w EXE bez sys.stdout/sys.stderr."""
    with Path(path).open('r',encoding='utf-8') as stream:
        while True:
            offset=stream.tell()
            line=stream.readline()
            if line.endswith('\n'):
                yield line
            elif proc.poll() is not None:
                if line:yield line
                break
            else:
                stream.seek(offset)
                time.sleep(.03)


def stop_process(proc):
    if proc.poll() is not None:return
    try:
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
    except OSError:
        # Cancellation and the input feeder may observe the same exit at once.
        if proc.poll() is None:raise


# Zastępują funkcje konsolowe: ścieżki ręczne, bin, katalog filmu i PATH.
def tool_filename(name):
    return name + ('.exe' if os.name == 'nt' else '')


def tool_file_available(path):
    try:
        return path.is_file() and (os.name == 'nt' or os.access(path,os.X_OK))
    except OSError:
        return False


def executable(name):
    explicit = _TOOL_PATHS.get(name, '')
    if FFMPEG_ENGINE in ('FFmpeg 5','FFmpeg 8'):
        return engine_pair2624(FFMPEG_ENGINE[-1])[name]
    if FFMPEG_ENGINE=='Auto' and (not explicit or not tool_file_available(Path(explicit)) or bundled_path2624(explicit)):
        for major in ('8','5'):
            pair=engine_pair2624(major,required=False)
            if pair:return pair[name]
    filename = tool_filename(name)
    if explicit:
        candidate = Path(explicit).expanduser().absolute()
        if tool_file_available(candidate):
            return str(candidate)
    # Katalog pliku .py (lub spakowanej aplikacji), a nie katalog interpretera.
    roots = [BUNDLE_DIR,APP_DIR] if getattr(sys,'frozen',False) else [APP_DIR,BUNDLE_DIR]
    roots += [Path.cwd()] + [Path(p) for p in _TOOL_DIRS]
    for folder in dict.fromkeys(roots):
        for directory in (folder, folder/'bin'):
            candidate = directory/filename
            if tool_file_available(candidate):
                return str(candidate.absolute())
    found = shutil.which(name)
    require(found, f'Brak {filename}. Wskaż program w zakładce „Programy”, '
            'umieść go obok aplikacji / filmu, w bin albo dodaj do PATH.')
    return str(Path(found).absolute())


def validate_tool_programs(paths):
    """Test obu narzędzi przed kodowaniem; GUI wywołuje go poza wątkiem Tk."""
    lines=[]
    errors=[]
    for name in ('ffmpeg','ffprobe'):
        check_cancel()
        path=paths.get(name,'')
        if not path:
            errors.append(f'Brak ścieżki do {tool_filename(name)}.')
            continue
        try:
            result=subprocess.run([path,'-version'],capture_output=True,text=True,encoding='utf-8',
                                  errors='replace',timeout=10,**process_options())
            require(result.returncode==0,result.stderr.strip() or f'Kod zakończenia: {result.returncode}.')
            version=next((line.strip() for line in result.stdout.splitlines()
                          if re.match(r'^\s*'+re.escape(name)+r'\s+version(?:\s|$)',line,re.I)),'')
            require(version,f'Ten plik nie zgłasza się jako {name}. Wskaż właściwy program.')
            lines.append(f'{path}\n{version}')
        except subprocess.TimeoutExpired:
            errors.append(f'{name}: {path}\nProgram nie odpowiedział na -version w ciągu 10 sekund.')
        except (OSError,ValueError) as exc:
            errors.append(f'{name}: {path}\n{exc}')
    check_cancel()
    require(not errors,'Nie można rozpocząć konwersji. Oba narzędzia muszą być sprawne.\n\n'+
            '\n\n'.join(errors)+'\n\nSprawdź zakładkę „Programy” lub umieść FFmpeg i FFprobe obok aplikacji / w bin.')
    return lines


def capture(command):
    check_cancel()
    proc = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            encoding='utf-8', errors='replace', **process_options())
    try:
        while True:
            check_cancel()
            try:
                stdout, stderr = proc.communicate(timeout=0.2)
                break
            except subprocess.TimeoutExpired:
                continue
        require(proc.returncode == 0, stderr.strip() or 'Błąd uruchomienia programu.')
        return stdout
    finally:
        stop_process(proc)


def run_ffmpeg(command, log, cwd, frame_input=None):
    """Progress plus optional bounded binary input; never buffer a whole part."""
    check_cancel()
    command = list(command)
    progress_file = None
    if '-progress' in command:
        position = command.index('-progress')
        progress_file = Path(command[position+1])
        command[position+1] = 'pipe:1'
    else:
        command[1:1] = ['-progress', 'pipe:1']
    command = ['-nostats' if arg == '-stats' else arg for arg in command]
    engine_event('command', argv=command, cwd=str(cwd))
    progress_keys = {'frame','fps','stream_0_0_q','bitrate','total_size','out_time_us',
                     'out_time_ms','out_time','dup_frames','drop_frames','speed','progress'}
    progress = {}
    pass_started = time.monotonic()
    watchdog_done = threading.Event()
    mux_context=globals().get('_GPU_PROGRESS2620')
    mux_context=mux_context if mux_context and mux_context.get('phase')=='mux' else None
    last_activity=[pass_started];last_progress=[None];control_errors=[]
    proc = subprocess.Popen(command, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            stdin=subprocess.PIPE if frame_input else None,
                            encoding='utf-8', errors='replace', bufsize=1, **process_options())
    input_errors=[];feeder=None
    if frame_input:
        def feed():
            try:frame_input(proc.stdin.buffer)
            except BaseException as exc:
                input_errors.append(exc);stop_process(proc)
            finally:
                try:proc.stdin.close()
                except (OSError,ValueError):pass
        feeder=threading.Thread(target=feed,daemon=True);feeder.start()
    def watch_cancel():
        last_stat=None;next_notice=0
        while not watchdog_done.wait(0.15):
            if _CANCEL_PATH and Path(_CANCEL_PATH).exists():
                stop_process(proc)
                return
            now=time.monotonic()
            if mux_context and now>=next_notice:
                next_notice=now+2
                try:
                    stat=Path(mux_context['output']).stat();current=(stat.st_size,stat.st_mtime_ns)
                except OSError:current=(0,0)
                if current!=last_stat:last_stat=current;last_activity[0]=now
                quiet=now-last_activity[0]
                engine_event('finalizing',wall_seconds=now-pass_started,bytes=current[0],quiet_seconds=quiet)
                if quiet>=GPU_MUX_STALL_SECONDS2622:
                    control_errors.append(ValueError('Łączenie zatrzymało się: przez '+str(GPU_MUX_STALL_SECONDS2622)+
                        ' s nie przybyło pakietów ani danych pliku. Przerwano proces; nie publikuję niekompletnego wyniku. Zachowaj dziennik.'))
                    stop_process(proc);return
    watcher = threading.Thread(target=watch_cancel, daemon=True)
    watcher.start()
    stats_stream = progress_file.open('w', encoding='utf-8') if progress_file else None
    try:
        with open(log, 'a', encoding='utf-8') as stream:
            for line in proc.stdout:
                key, sep, value = line.rstrip().partition('=')
                if sep and (key in progress_keys or re.fullmatch(r'stream_\d+_\d+_q', key)):
                    progress[key] = value
                    if stats_stream:
                        stats_stream.write(line)
                    if key == 'progress':
                        marker=tuple(progress.get(k) for k in ('out_time_us','frame','total_size'))
                        if marker!=last_progress[0]:last_progress[0]=marker;last_activity[0]=time.monotonic()
                        try:
                            elapsed = max(0, float(progress.get('out_time_us', progress.get('out_time_ms', 0)))/1_000_000)
                        except ValueError:
                            elapsed = 0
                        ratio = min(1, elapsed/_CURRENT_DURATION) if _CURRENT_DURATION else 0
                        fraction = ((_PASS_NUMBER-1)+ratio)/_PASS_TOTAL
                        engine_event('progress', fraction=min(0.99, fraction), seconds=elapsed,
                                     fps=progress.get('fps','—'), speed=progress.get('speed','—'),
                                     frame=progress.get('frame','0'), duration=_CURRENT_DURATION,
                                     number=_PASS_NUMBER,total=_PASS_TOTAL,
                                     wall_seconds=time.monotonic()-pass_started)
                        if stats_stream:
                            stats_stream.flush()
                else:
                    if mux_context and 'Starting second pass: moving the moov atom' in line:
                        engine_event('stage',text='Zapis MP4: przenoszenie indeksu faststart',status='encoding',phase='mux')
                    stream.write(line)
                    print(line.rstrip(), flush=True)
            check_cancel()
            if control_errors:raise control_errors[0]
            if feeder:
                feeder.join(timeout=4)
                require(not feeder.is_alive(),'Nie zakończono przekazywania klatek do enkodera.')
                if input_errors:raise input_errors[0]
            require(proc.wait() == 0, f'FFmpeg zakończył się kodem {proc.returncode}. Szczegóły w dzienniku.')
    finally:
        watchdog_done.set()
        stop_process(proc)
        watcher.join(timeout=4)
        if feeder:feeder.join(timeout=.5)
        proc.stdout.close()
        if stats_stream:
            stats_stream.close()


def serialise_entry(entry):
    path = str(Path(entry['path']).expanduser().absolute())
    vf = entry.get('filter', '').strip()
    require('"' not in path and '\n' not in path and '\r' not in path,
            'Nazwa pliku zawiera cudzysłów lub znak nowej linii; zmień nazwę.')
    require('\n' not in vf and '\r' not in vf, 'Filtr musi znajdować się w jednym wierszu.')
    return '"'+path+'"' + (' -vf '+vf if vf else '')


def import_text_list(path, base_mode='list'):
    """W GUI domyślnie ścieżki względne odnoszą się do katalogu wczytanej listy."""
    path = Path(path).absolute()
    entries, errors = [], []
    for number, line in enumerate(path.read_text(encoding='utf-8-sig').splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        try:
            source, vf = parse_line(line)
            # parse_line zachowuje backslashe, a nie interpretuje ich jak shlex.
            if base_mode == 'list':
                # Ponownie odczytaj nazwę, aby rozpoznać ścieżkę względną bez zmiany cwd.
                text = line.strip()
                if text[0] in ('"', "'"):
                    raw_name = text[1:text.find(text[0],1)]
                else:
                    match = re.fullmatch(r'(.*)\s+-vf(?:\s+(.*))?', text)
                    raw_name = match[1].strip() if match else text
                if not Path(raw_name).is_absolute():
                    source = (path.parent/raw_name).absolute()
            entries.append({'id':uuid.uuid4().hex, 'path':str(source), 'filter':vf, 'enabled':True})
        except ValueError as exc:
            errors.append(f'Wiersz {number}: {exc}')
    return entries, errors


# ── Lista filtrów: zachowuje cytowanie i nieznane opcje FFmpeg. ──
def split_filter_parts(text, separator=','):
    """Podział bez niszczenia przecinków w cudzysłowach, wyrażeniach i escape."""
    text=str(text).strip()
    if not text:
        return []
    parts=[]
    start=0
    quote=None
    escaped=False
    brackets=[]
    pairs={')':'(',']':'[','}':'{'}
    for pos,char in enumerate(text):
        if escaped:
            escaped=False
            continue
        if char=='\\':
            escaped=True
            continue
        if quote:
            if char==quote:
                quote=None
            continue
        if char in ("'",'"'):
            quote=char
        elif char in '([{':
            brackets.append(char)
        elif char in ')]}':
            if brackets and brackets[-1]==pairs[char]:
                brackets.pop()
        elif char==separator and not brackets:
            parts.append(text[start:pos].strip())
            start=pos+1
    # Nie interpretuj niepełnego cytowania jako kilku niezależnych filtrów.
    if quote or brackets or escaped:
        return [text]
    parts.append(text[start:].strip())
    return parts


def split_filter_chain(text):
    text=str(text).strip()
    if not text:
        return []
    # Graf z połączeniami/średnikiem jest zachowywany jako jeden filtr ręczny.
    if len(split_filter_parts(text,';'))>1:
        return [text]
    parts=split_filter_parts(text,',')
    return parts if all(parts) else [text]


def parse_video_filter(raw):
    raw=str(raw).strip()
    match=re.fullmatch(r'(crop|delogo)(@[A-Za-z0-9_]+)?(?:=(.*))?',raw,re.DOTALL)
    if not match or '[' in raw or ']' in raw or len(split_filter_parts(raw,';'))>1:
        name=raw.split('=',1)[0].strip() or 'inny'
        return {'kind':'other','name':name,'raw':raw,'params':{},'extras':[]}
    kind,instance,body=match.groups()
    order=['w','h','x','y','keep_aspect','exact'] if kind=='crop' else ['x','y','w','h','show']
    params=({'w':'iw','h':'ih','x':'(in_w-out_w)/2','y':'(in_h-out_h)/2',
             'keep_aspect':'0','exact':'0'} if kind=='crop' else
            {'x':'-1','y':'-1','w':'-1','h':'-1','show':'0'})
    aliases={'out_w':'w','out_h':'h'} if kind=='crop' else {}
    extras=[]
    positional=0
    named_seen=False
    for token in split_filter_parts(body or '',':'):
        named=re.fullmatch(r'([A-Za-z_][A-Za-z0-9_]*)=(.*)',token,re.DOTALL)
        if named:
            named_seen=True
            key,value=named.groups()
            key=aliases.get(key,key)
            if key in params:
                params[key]=value
            else:
                extras.append(token)
        else:
            if named_seen or positional>=len(order) or not token:
                return {'kind':'other','name':kind+(instance or ''),'raw':raw,'params':{},'extras':[]}
            params[order[positional]]=token
            positional+=1
    # Niestandardowa wartość bool pozostaje dostępna do edycji ręcznej.
    flags=['keep_aspect','exact'] if kind=='crop' else ['show']
    truth={'1','true','yes','on'}
    false={'0','false','no','off'}
    if any(str(params[key]).lower() not in truth|false for key in flags):
        return {'kind':'other','name':kind+(instance or ''),'raw':raw,'params':{},'extras':[]}
    return {'kind':kind,'name':kind+(instance or ''),'raw':raw,'params':params,'extras':extras}


def filter_expression(value):
    value=str(value).strip()
    require(value and '\n' not in value and '\r' not in value,'Wpisz wartość w jednym wierszu.')
    if value.startswith("'") and value.endswith("'") and len(value)>=2:
        return value
    escaped=False
    special=False
    for char in value:
        if escaped:
            escaped=False
        elif char=='\\':
            escaped=True
        elif char in ',:;':
            special=True
    if special:
        require("'" not in value,'Wyrażenie z apostrofem wpisz przez „Edytuj ręcznie”.')
        value="'"+value+"'"
    return value


def build_video_filter(kind,params,extras='',name=None):
    require(kind in ('crop','delogo'),'Nieznany rodzaj filtra.')
    fields=['w','h','x','y'] if kind=='crop' else ['x','y','w','h']
    result=[]
    for key in fields:
        value=str(params.get(key,'')).strip()
        if re.fullmatch(r'-?\d+',value):
            require(int(value)>0 if key in ('w','h') else int(value)>=0,
                    f'{key}: wymiar musi być dodatni, pozycja nieujemna.')
        result.append(key+'='+filter_expression(value))
    for key in (['keep_aspect','exact'] if kind=='crop' else ['show']):
        value=str(params.get(key,'0')).lower()
        require(value in ('0','1','true','false','yes','no','on','off'),f'Nieprawidłowa opcja {key}.')
        result.append(key+'='+('1' if value in ('1','true','yes','on') else '0'))
    if isinstance(extras,list):
        extras=':'.join(extras)
    extras=str(extras).strip().strip(':')
    require('\n' not in extras and '\r' not in extras,'Opcje filtra wpisz w jednym wierszu.')
    if extras:
        result.append(extras)
    return (name or kind)+'='+':'.join(result)


def join_video_filters(items):
    return ','.join(item['raw'].strip() if isinstance(item,dict) else str(item).strip() for item in items)


def effective_video_filter(settings):
    raw=str(settings.get('VIDEO_FILTER',DEFAULTS['VIDEO_FILTER'])).strip()
    force=settings.get('FORCE_DAR_16_9',0)
    require(force in (0,1),'Wymuszenie proporcji 16:9: dozwolone 0 lub 1.')
    if not force:
        return raw
    parts=split_filter_chain(raw)
    if parts and parts[-1].strip()=='setdar=16/9':
        return raw
    return ','.join(filter(None,[raw,'setdar=16/9']))


# Wybór ścieżek jest przenośny: profil rozpoznaje język i kolejność w danym
# języku, a nie przypadkowy globalny numer strumienia w jednym kontenerze.
TEXT_SUBTITLE_CODECS={
    'subrip','srt','ass','ssa','webvtt','mov_text','text','subviewer','subviewer1',
    'microdvd','mpl2','jacosub','sami','realtext','pjs','vplayer','stl','ttml'}
LANGUAGE_NAMES={'pol':'Polski','eng':'Angielski','deu':'Niemiecki','fra':'Francuski',
    'spa':'Hiszpański','ita':'Włoski','por':'Portugalski','ces':'Czeski','slk':'Słowacki',
    'ukr':'Ukraiński','rus':'Rosyjski','jpn':'Japoński','kor':'Koreański','zho':'Chiński',
    'und':'Nieokreślony','mul':'Wiele języków'}


def canonical_language(value):
    value=str(value or 'und').strip().lower()
    # Deskryptor DVB może podawać język dla każdej strony, np. pol,pol.
    # Reguła wyboru i metadane kontenera potrzebują jednego poprawnego kodu.
    if ',' in value:
        languages=list(dict.fromkeys(canonical_language(part) for part in value.split(',') if part.strip()))
        languages=[code for code in languages if code!='und']
        return languages[0] if len(languages)==1 else 'mul' if languages else 'und'
    aliases={'pl':'pol','en':'eng','de':'deu','ger':'deu','fr':'fra','fre':'fra',
        'es':'spa','it':'ita','pt':'por','cs':'ces','cze':'ces','sk':'slk','slo':'slk',
        'uk':'ukr','ru':'rus','ja':'jpn','ko':'kor','zh':'zho','chi':'zho'}
    if '-' in value and value.split('-',1)[0] in aliases:value=value.split('-',1)[0]
    return aliases.get(value,value) or 'und'


def language_label(value):
    code=canonical_language(value)
    return LANGUAGE_NAMES.get(code,code.upper())+' ('+code+')'


# Zewnętrzne SRT są lokalnymi wejściami jednego filmu, poza profilami.
SRT_ENCODINGS={'Auto (UTF-8 / Windows-1250)':'auto','UTF-8':'utf-8',
    'Windows-1250 (polski)':'cp1250','Windows-1252':'cp1252',
    'ISO-8859-2 (polski)':'iso8859-2','UTF-16':'utf-16'}


TELETEXT_DEFAULTS={'page':'777','charset':'auto','polish_fix':True,'remove_info':True}
TELETEXT_CHARSETS={'Automatycznie według języka':'auto','Polski / TVP':'pol','Z sygnału (bez podpowiedzi)':'signal'}
SRT_EXTRACT_CODECS=TEXT_SUBTITLE_CODECS|{'dvb_teletext'}


def normalise_teletext_options(value=None):
    value={} if value is None else value
    require(isinstance(value,dict),'Nieprawidłowe ustawienia teletekstu.')
    result=dict(TELETEXT_DEFAULTS);result.update({k:v for k,v in value.items() if k in result})
    page=result['page'];require(isinstance(page,str),'Strona teletekstu musi być tekstem.')
    page=page.strip().lower()
    require(page in ('subtitle','*') or re.fullmatch(r'[1-8][0-9]{2}',page),
            'Strona teletekstu: numer 100–899 (TVP: 777), subtitle albo *.')
    result['page']=page
    require(result['charset'] in TELETEXT_CHARSETS.values(),'Nieprawidłowa tablica znaków teletekstu.')
    for key in ('polish_fix','remove_info'):require(isinstance(result[key],bool),'Nieprawidłowy przełącznik teletekstu.')
    return result


def teletext_region(options,language):
    options=normalise_teletext_options(options)
    # Tak samo jak w dekoderze libzvbi VLC: polski używa grupy G0 numer 8.
    return 8 if options['charset']=='pol' or options['charset']=='auto' and canonical_language(language)=='pol' else -1


def fix_polish_teletext(text):
    table={'¼':'ż','¾':'ł','‖':'ś','↑':'ć','—':'ę','@':'ą','#':'ó','$':'ń',
           '←':'Ż','→':'Ł','½':'Ś','÷':'ź','Ƶ':'Ż','ƶ':'ż'}
    # E-maile i adresy internetowe zachowują swoje @, # i inne symbole.
    protected=re.compile(r'https?://\S+|[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}',re.UNICODE)
    parts=[];position=0;count=0
    def repair(part):
        nonlocal count
        output=[]
        for i,char in enumerate(part):
            before=part[i-1] if i else '';after=part[i+1] if i+1<len(part) else ''
            in_word=before.isalpha() or after.isalpha() or before in table or after in table
            if char in table and (in_word or char in ('Ƶ','ƶ')) and not before.isdigit() and not after.isdigit():
                output.append(table[char]);count+=1
            else:output.append(char)
        return ''.join(output)
    for match in protected.finditer(text):
        parts.extend((repair(text[position:match.start()]),match.group()));position=match.end()
    parts.append(repair(text[position:]))
    return ''.join(parts),count


def clean_teletext_srt(text,options=None,language='pol'):
    options=normalise_teletext_options(options)
    stats={'cues':0,'corrected_cues':0,'corrected_characters':0,'removed_info':0,'removed_empty':0}
    text=text.lstrip('\ufeff').replace('\r\n','\n').replace('\r','\n')
    pattern=re.compile(r'^\s*\d+\s*\n(?P<timing>\d{2,}:[0-5]\d:[0-5]\d,\d{3}\s+-->\s+\d{2,}:[0-5]\d:[0-5]\d,\d{3})[^\n]*\n(?P<body>.*)$',re.S)
    cues=[]
    for block in re.split(r'\n[ \t]*\n',text.strip()):
        if not block.strip():continue
        match=pattern.fullmatch(block)
        require(match is not None,'FFmpeg zwrócił nieprawidłowy zapis SRT z teletekstu.')
        body=match['body'].strip();timing=match['timing']
        if not body:stats['removed_empty']+=1;continue
        if options['polish_fix'] and (canonical_language(language)=='pol' or options['charset']=='pol'):
            body,count=fix_polish_teletext(body)
            if count:stats['corrected_cues']+=1;stats['corrected_characters']+=count
        if options['remove_info'] and re.match(r'^STRONA\s+777\b',body,re.I) and \
                'INFORMACJA O AUDYCJACH' in body.upper() and 'NAPISY DLA NIESŁYSZĄCYCH' in body.upper():
            stats['removed_info']+=1;continue
        a,b=timing.split('-->')
        if seconds(b.strip().replace(',','.'))<=seconds(a.strip().replace(',','.')):
            stats['removed_empty']+=1;continue
        cues.append((timing,body))
    require(cues,'Wybrana strona teletekstu nie zawiera napisów do zapisania. Sprawdź numer strony (TVP: 777) i obecność napisów w nagraniu.')
    result='\n\n'.join(f'{i}\n{timing}\n{body}' for i,(timing,body) in enumerate(cues,1))+'\n'
    parse_srt_cues(result);stats['cues']=len(cues)
    return result,stats


def teletext_tool2624(ffmpeg):
    # The supplied FF8 builds omit libzvbi. Only subtitle extraction uses FF5;
    # the chosen video/audio engine remains pinned for both encoding stages.
    if (BUNDLE_DIR/'engines/manifest.json').is_file() and Path(ffmpeg).resolve().is_relative_to(BUNDLE_DIR.resolve()):
        pair=engine_pair2624('5',required=False)
        if pair:return pair['ffmpeg'],True
    return ffmpeg,False


def teletext_extract_command(ffmpeg,source,track,target,options=None):
    ffmpeg,legacy=teletext_tool2624(ffmpeg)
    options=normalise_teletext_options(options)
    args=[ffmpeg,'-hide_banner','-nostdin','-loglevel','warning','-y','-fflags','+genpts',
          '-fix_sub_duration','-txt_format','text','-txt_page',options['page']]
    # Sam wybór napisów w TS może przesunąć pierwszy dialog do 00:00.
    # Zachowaj PTS i odejmij początek całego nagrania, zamiast początku ścieżki.
    if 'source_start_time' in track:
        args+=['-copyts']
        if not legacy:args+=['-itsoffset',format(-track['source_start_time'],'.6f')]
    region=teletext_region(options,track['language'])
    if region>=0:args+=['-txt_default_region',str(region)]
    args+=['-i',str(source),'-map',f"0:{track['index']}",'-vn','-an','-dn','-c:s','srt','-f','srt']
    if legacy and 'source_start_time' in track:args+=['-output_ts_offset',format(-track['source_start_time'],'.6f')]
    return args+[str(target)]


def check_teletext_decoder(ffmpeg,cancel=None):
    ffmpeg,_=teletext_tool2624(ffmpeg)
    out,err=preview_command([ffmpeg,'-hide_banner','-h','decoder=libzvbi_teletextdec'],cancel,timeout=15)
    help_text=out.decode('utf-8',errors='replace')+err
    require('txt_page' in help_text and 'txt_format' in help_text,
            'Ten FFmpeg nie ma dekodera teletekstu libzvbi. Wskaż kompilację FFmpeg z obsługą libzvbi.')


def extract_teletext_srt(ffmpeg,source,track,temporary,options=None,cancel=None,command_notice=None):
    options=normalise_teletext_options(options);temporary=Path(temporary)
    raw=temporary.with_name(temporary.name+'.raw.srt')
    try:
        command=teletext_extract_command(ffmpeg,source,track,raw,options)
        if command_notice:command_notice(command)
        preview_command(command,cancel,timeout=None)
        require(raw.is_file() and raw.stat().st_size>0,
                f"Nie odczytano napisów ze strony {options['page']}. Sprawdź numer strony i czy ścieżka teletekstu zawiera napisy.")
        text,stats=clean_teletext_srt(raw.read_text(encoding='utf-8-sig'),options,track['language'])
        temporary.write_bytes(text.encode('utf-8'))
        return text,stats
    finally:raw.unlink(missing_ok=True)


class EngineSubtitleCancellation:
    def is_set(self):
        check_cancel()
        return False


def prepare_teletext_subtitles(ffmpeg,source,plan,work):
    tracks=[t for t in plan['subtitles'] if t.get('codec_name')=='dvb_teletext']
    if not tracks:return
    cancel=EngineSubtitleCancellation();check_teletext_decoder(ffmpeg,cancel)
    for track in tracks:
        options=track['teletext'];engine_event('stage',text='Teletekst → SRT • strona '+options['page'],status='analysis')
        path=Path(work)/f"teletekst_{track['index']}.srt"
        text,stats=extract_teletext_srt(ffmpeg,source,track,path,options,cancel,
            lambda argv:engine_event('command',argv=argv,cwd=str(work)))
        track['teletext_text']=text
        print(f"Teletekst: {language_label(track['language'])}, strona {options['page']}, {stats['cues']} wpisów; "
              f"poprawiono {stats['corrected_characters']} znaków, pominięto {stats['removed_info']} plansz informacyjnych.")


# Kontrola TS: dane dotyczą wyłącznie konkretnego filmu, poza profilami.
TS_MODES={'Zachowaj czas nagrania':'preserve','Wytnij zaznaczone fragmenty':'cut'}


def ts_signature(path):
    path=Path(path).expanduser().absolute();info=path.stat()
    return {'path':str(path),'size':info.st_size,'mtime_ns':info.st_mtime_ns}


def normalise_ts_repair(value=None):
    if value in ('',None):value={}
    if isinstance(value,str):
        try:value=json.loads(value)
        except ValueError as exc:raise ValueError('Nieprawidłowy zapis kontroli TS.') from exc
    require(isinstance(value,dict),'Nieprawidłowe ustawienia kontroli TS.')
    result={'enabled':value.get('enabled',False),'mode':value.get('mode','preserve'),'cuts':[]}
    require(type(result['enabled']) is bool and result['mode'] in ('preserve','cut'),'Nieprawidłowy tryb kontroli TS.')
    cuts=value.get('cuts',[]);require(isinstance(cuts,list) and len(cuts)<=200,'Kontrola TS: maksymalnie 200 przedziałów.')
    for item in cuts:
        require(isinstance(item,dict),'Nieprawidłowy przedział TS.')
        a,b=item.get('start'),item.get('end')
        require(type(a) in (int,float) and type(b) in (int,float) and math.isfinite(a) and math.isfinite(b)
                and 0<=a<b<=3600000,'Nieprawidłowe czasy wycięcia TS.')
        selected=item.get('enabled',False);require(type(selected) is bool,'Nieprawidłowe zaznaczenie przedziału TS.')
        result['cuts'].append({'id':str(item.get('id') or uuid.uuid4().hex),'start':round(a,6),'end':round(b,6),
            'enabled':selected,'reason':str(item.get('reason','Ręczny przedział'))[:400],
            'confidence':str(item.get('confidence','ręczny'))[:50]})
    signature=value.get('source')
    if signature is not None:
        require(isinstance(signature,dict) and isinstance(signature.get('path'),str)
                and type(signature.get('size')) is int and type(signature.get('mtime_ns')) is int,'Nieprawidłowy podpis źródła TS.')
        result['source']={k:signature[k] for k in ('path','size','mtime_ns')}
    scan=value.get('scan')
    if isinstance(scan,dict):
        # Ograniczony raport: bez milionów klatek i bez nieograniczonego dziennika.
        result['scan']={k:copy.deepcopy(scan[k]) for k in ('duration','frames','audio_frames','corrupt_packets',
            'decode_errors','messages','notes','completed','returncode','video_stream') if k in scan}
        result['scan']['messages']=[str(v)[:600] for v in result['scan'].get('messages',[])[:100]]
        result['scan']['notes']=[str(v)[:600] for v in result['scan'].get('notes',[])[:30]]
    return result


def ts_active_cuts(repair,duration=None):
    repair=normalise_ts_repair(repair)
    if not repair['enabled'] or repair['mode']!='cut':return []
    spans=sorted((max(0,c['start']),min(c['end'],duration) if duration is not None else c['end'])
                 for c in repair['cuts'] if c['enabled'])
    merged=[]
    for a,b in spans:
        if b<=a:continue
        if merged and a<=merged[-1][1]+.000001:merged[-1]=(merged[-1][0],max(b,merged[-1][1]))
        else:merged.append((a,b))
    return merged


def ts_keep_ranges(cuts,start,end):
    kept=[];cursor=start
    for a,b in cuts:
        if b<=start or a>=end:continue
        a=max(start,a);b=min(end,b)
        if a>cursor:kept.append((cursor,a))
        cursor=max(cursor,b)
    if cursor<end:kept.append((cursor,end))
    return kept


def ts_mapped_time(value,cuts):
    return value-sum(max(0,min(value,b)-a) for a,b in cuts if value>a)


def ts_cut_id(cuts):
    return uuid.uuid5(uuid.NAMESPACE_URL,json.dumps(cuts,separators=(',',':'))).hex[:8]


def validate_ts_source(source,repair):
    repair=normalise_ts_repair(repair)
    if not repair['enabled']:return repair
    require(Path(source).suffix.lower() in ('.ts','.mts','.m2ts'),'Kontrola TS jest przypisana do pliku innego niż TS / MTS / M2TS.')
    require(repair.get('source')==ts_signature(source),'Plik TS zmienił się lub wycięcia pochodzą z innego filmu. Otwórz „Kontrola TS” i sprawdź je ponownie.')
    return repair


def ts_timeline(source,repair,duration,start=0,limit=None):
    repair=validate_ts_source(source,repair);cuts=ts_active_cuts(repair,duration)
    if not cuts:return None
    require(not any('cofają się' in note for note in repair.get('scan',{}).get('notes',[])),
            'Skan wykazał cofanie znaczników czasu. Wycinanie nie ma wiarygodnej osi czasu; wybierz zachowanie czasu i sprawdź nagranie.')
    end=min(duration,start+limit) if limit is not None else duration
    kept=ts_keep_ranges(cuts,start,end);full=ts_keep_ranges(cuts,0,duration)
    require(kept,'Zaznaczone wycięcia usuwają cały film lub całą próbkę. Zmień przedziały w „Kontrola TS”.')
    return {'cuts':cuts,'kept':kept,'start':start,'end':end,'duration':sum(b-a for a,b in kept),
            'full_duration':sum(b-a for a,b in full),'source_duration':duration}


def srt_timestamp(value):
    ms=max(0,round(value*1000))
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02},{ms%1000:03}'


def plain_subtitle_text(body):
    from html.parser import HTMLParser
    class Plain(HTMLParser):
        def __init__(self):super().__init__(convert_charrefs=True);self.parts=[];self.hidden=0
        def handle_starttag(self,tag,attrs):
            if tag in ('style','script'):self.hidden+=1
            elif tag in ('br','p','div') and not self.hidden:self.parts.append('\n')
        def handle_endtag(self,tag):
            if tag in ('style','script'):self.hidden=max(0,self.hidden-1)
            elif tag in ('p','div') and not self.hidden:self.parts.append('\n')
        def handle_data(self,data):
            if not self.hidden:self.parts.append(data)
    parser=Plain();parser.feed(body);parser.close()
    body=''.join(parser.parts)
    body=re.sub(r'\{(?:\\[^{}]*|[yYfFsS]:[^{}]*)\}','',body)
    return '\n'.join(line.rstrip() for line in body.replace('\xa0',' ').splitlines()).strip()


def remap_srt(text,cuts=None,start=0,duration=None,plain=False):
    cuts=cuts or [];end=start+duration if duration is not None else float('inf');offset=ts_mapped_time(start,cuts)
    result=[];stats={'removed':0,'changed':0,'split':0,'empty':0,'review':[]}
    for number,(a,b,body) in enumerate(parse_srt_cues(text),1):
        if plain:body=plain_subtitle_text(body)
        if not body:stats['empty']+=1;continue
        pieces=ts_keep_ranges(cuts,max(a,start),min(b,end)) if b>start and a<end else []
        if not pieces:stats['removed']+=1;continue
        affected=bool(cuts and (len(pieces)>1 or pieces[0][0]>max(a,start)+.00001 or pieces[-1][1]<min(b,end)-.00001))
        if affected:
            stats['changed']+=1
            if len(pieces)>1:stats['split']+=1
            stats['review'].append(f'Napis {number}, {srt_timestamp(a)}–{srt_timestamp(b)}: przecina wycięcie; sprawdź treść wypowiedzi.')
        for first,last in pieces:
            first=max(0,ts_mapped_time(first,cuts)-offset);last=max(0,ts_mapped_time(last,cuts)-offset)
            if round(last*1000)>round(first*1000):result.append((first,last,body))
    output='\n\n'.join(f'{i}\n{srt_timestamp(a)} --> {srt_timestamp(b)}\n{body}' for i,(a,b,body) in enumerate(result,1))
    return output+'\n' if output else '',stats


def read_track_srt(ffmpeg,source,track,target,cancel=None,teletext=None):
    if track['codec_name']=='dvb_teletext':
        check_teletext_decoder(ffmpeg,cancel)
        return extract_teletext_srt(ffmpeg,source,track,target,teletext,cancel)[0]
    codec='copy' if track['codec_name'] in ('subrip','srt') else 'srt'
    command=[ffmpeg,'-hide_banner','-nostdin','-v','error','-y','-copyts',
        '-itsoffset',format(-track.get('source_start_time',0),'.6f'),'-i',str(source),
        '-map',f"0:{track['index']}",'-vn','-an','-dn','-c:s',codec,'-f','srt',str(target)]
    preview_command(command,cancel,timeout=None)
    require(Path(target).stat().st_size>0,'Ścieżka nie zawiera napisów do zapisania.')
    return Path(target).read_text(encoding='utf-8-sig')


def check_ts_filters(ffmpeg,cancel=None):
    raw,err=preview_command([ffmpeg,'-hide_banner','-h','filter=asegment'],cancel,timeout=15)
    require('timestamps' in raw.decode('utf-8',errors='replace')+err,
            'Wycinanie TS wymaga FFmpeg z filtrem asegment (FFmpeg 5.1 lub nowszy). Wskaż pełną, aktualną kompilację FFmpeg.')


def prepare_ts_plan(ffmpeg,source,plan,work,settings,source_duration):
    repair=validate_ts_source(source,settings.get('TS_REPAIR_JSON',''))
    timeline=ts_timeline(source,repair,source_duration,seconds(settings['TEST_START']) if settings['TEST_MODE'] else 0,
                         seconds(settings['TEST_DURATION']) if settings['TEST_MODE'] else None)
    plan['ts_repair']=repair
    if not timeline:return
    check_ts_filters(ffmpeg,EngineSubtitleCancellation())
    require(not settings['NORMALIZE_TS_TIMESTAMPS'],'Wycinanie TS wymaga oryginalnej osi czasu. Wyłącz „Odbuduj PTS obrazu TS”.')
    require(settings['VIDEO_FPS_MODE']=='cfr','Wycinanie TS wymaga trybu CFR. Ustaw CFR w parametrach obrazu.')
    plan['timeline']=timeline
    if plan.get('ts_audio_reencode'):print('Wycinanie TS: ponownie koduję audio według ustawień, aby dokładnie wyciąć te same przedziały.')
    plan['audio_copy']=False
    for track in plan['subtitles']:
        require('external' in track or track.get('codec_name') in SRT_EXTRACT_CODECS,
            'Wycinanie TS wymaga napisów tekstowych. Odznacz napisy obrazkowe DVB / PGS lub użyj trybu zachowania czasu.')
        if 'external' in track or 'teletext_text' in track:continue
        track['prepared_text']=read_track_srt(ffmpeg,source,track,Path(work)/f"ts_napisy_{track['index']}.srt",EngineSubtitleCancellation())
        track['output_codec']='copy' if settings['OUTPUT_FORMAT']=='matroska' else subtitle_output_codec(dict(track,codec_name='subrip'),settings['OUTPUT_FORMAT'])
    print(f"Kontrola TS: {len(timeline['cuts'])} wycięć; pełny wynik {timeline['full_duration']:.3f} s; obecny fragment {timeline['duration']:.3f} s.")


def ts_filter_graph(plan,video_filter,audio_filter,rate,video_stream):
    timeline=plan['timeline'];cuts=timeline['cuts'];start,end=timeline['start'],timeline['end']
    require(not re.search(r'(?:^|[,;])\s*(?:setpts|settb|trim|reverse|loop|concat)(?:@[^=,;]+)?=',video_filter),
            'Wycinanie TS nie może łączyć się z filtrami zmieniającymi czas obrazu (np. setpts / trim / reverse). Usuń je lub wybierz zachowanie czasu.')
    require(not re.search(r'(?:^|[,;])\s*(?:atempo|asetpts|asettb|atrim|areverse|aloop|asetrate|concat)(?:@[^=,;]+)?=',audio_filter),
            'Wycinanie TS nie może łączyć się z filtrami zmieniającymi czas audio (np. atempo). Usuń je lub wybierz zachowanie czasu.')
    origin=ts_mapped_time(start,cuts)
    # Górny koniec każdego wycięcia należy już do zachowanego materiału.
    terms='+'.join(f'gte(t,{a:.6f})*lt(t,{b:.6f})' for a,b in cuts)
    removed='+'.join(f'min(max(PTS*TB-{a:.6f},0),{b-a:.6f})' for a,b in cuts)
    parts=[f'[{video_stream}]'+(video_filter+',' if video_filter else '')+
        f"select='gte(t,{start:.6f})*lt(t,{end:.6f})*not({terms})',setpts='PTS-({removed}+{origin:.6f})/TB',fps=fps={rate}:start_time=0[tsvideo]"]
    intervals=[];cursor=start
    for a,b in cuts:
        if b<=start or a>=end:continue
        a=max(a,start);b=min(b,end)
        if a>cursor:intervals.append((cursor,a,True))
        intervals.append((a,b,False));cursor=b
    if cursor<end:intervals.append((cursor,end,True))
    boundaries=[b-start for a,b,keep in intervals[:-1]]
    for n,track in enumerate(plan['audio']):
        # Wyrównaj zegar dopiero po ograniczeniu zakresu i przesunięciu do zera.
        # Normalizacja po concat nie wprowadza opóźnień do granic asegment.
        base=f"[0:{track['index']}]"
        base+=f'atrim=start={start:.6f}:end={end:.6f},asetpts=PTS-{start:.6f}/TB,aresample=async=1:first_pts=0'
        if boundaries:
            points='|'.join(f'{t:.6f}' for t in boundaries)
            parts.append(base+f",asegment=timestamps='{points}'"+''.join(f'[tsa{n}_{j}]' for j in range(len(intervals))))
        else:parts.append(base+f'[tsa{n}_0]')
        inputs=[]
        for j,(a,b,keep) in enumerate(intervals):
            if not keep:parts.append(f'[tsa{n}_{j}]anullsink');continue
            label=f'tsk{n}_{j}';inputs.append('['+label+']')
            parts.append(f'[tsa{n}_{j}]asetpts=PTS-{a-start:.6f}/TB,apad=whole_dur={b-a:.6f},atrim=duration={b-a:.6f}[{label}]')
        label=f'tsaudio{n}'
        parts.append(''.join(inputs)+(f'concat=n={len(inputs)}:v=0:a=1' if len(inputs)>1 else 'anull')+(','+audio_filter if audio_filter else '')+f'[{label}]')
        track['input_map']='['+label+']'
    return ';\n'.join(parts)+'\n'


def verify_ts_result(ffprobe,path,timeline,audio_count):
    video=stream_timing(ffprobe,path,'0:v:0');require(video is not None,'Brak obrazu po wycięciach TS.')
    for index in range(audio_count):
        audio=stream_timing(ffprobe,path,f'0:a:{index}')
        require(audio is not None,'Brak wybranego audio po wycięciach TS.')
        for field in ('start','end'):
            if video[field] is not None and audio[field] is not None:
                require(abs(video[field]-audio[field])<=AV_SYNC_TOLERANCE_SECONDS,
                        'Obraz i dźwięk po wycięciach TS mają różne granice czasu. Wynik nie został opublikowany.')
    print('Kontrola TS: długość wyniku i wspólne granice obrazu / audio po wycięciach są poprawne.')


def scan_ts(ffprobe,source,video_stream='0:v:0',cancel=None,notify=None):
    signature=ts_signature(source);info=media_tracks(ffprobe,source,cancel)
    videos=[v for v in info['streams'] if v.get('codec_type')=='video']
    match=re.fullmatch(r'0:v:(\d+)',video_stream)
    selected=videos[int(match[1])] if match and int(match[1])<len(videos) else next((v for v in videos if video_stream=='0:'+str(v['index'])),None)
    require(selected is not None,'Nie znaleziono wybranej ścieżki obrazu do kontroli TS.')
    origin=float(info['format'].get('start_time') or 0);duration=float(info['format'].get('duration') or 0)
    require(math.isfinite(duration) and duration>0 and math.isfinite(origin),'Brak wiarygodnego czasu TS do skanowania.')
    fps=parse_fps(selected.get('avg_frame_rate')) or parse_fps(selected.get('r_frame_rate')) or Fraction(25)
    step=1/float(fps);report={'duration':duration,'frames':0,'audio_frames':0,'corrupt_packets':0,'decode_errors':0,
        'messages':[],'notes':[],'completed':False,'returncode':None,'video_stream':video_stream}
    records=[];events=queue.Queue(maxsize=256);reader_stop=threading.Event();last_stamp=0;last_video=None;pending_video_error=None;last_notice=0
    command=[ffprobe,'-v','warning','-fflags','+genpts','-show_frames','-show_packets','-show_entries',
        'packet=stream_index,pts_time,dts_time,duration_time,flags:frame=media_type,stream_index,key_frame,best_effort_timestamp_time,pts_time,duration_time,pkt_duration_time,decode_error_flags',
        '-of','compact=p=1:nk=0',str(source)]
    proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**process_options())
    def read_pipe(pipe,kind):
        try:
            for line in iter(pipe.readline,b''):
                while not reader_stop.is_set():
                    try:events.put((kind,line.decode('utf-8',errors='replace').strip()),timeout=.1);break
                    except queue.Full:continue
                if reader_stop.is_set():break
        finally:
            while not reader_stop.is_set():
                try:events.put((kind,None),timeout=.1);break
                except queue.Full:continue
    threads=[threading.Thread(target=read_pipe,args=(proc.stdout,'out'),daemon=True),threading.Thread(target=read_pipe,args=(proc.stderr,'err'),daemon=True)]
    for thread in threads:thread.start()
    finished=0
    def issue(a,b,reason,confidence):
        a=max(0,min(duration,a));b=max(a,min(duration,b))
        if b-a<.0001:return
        if len(records)<10000:records.append({'start':a,'end':b,'reason':reason,'confidence':confidence,'enabled':False,'id':uuid.uuid4().hex})
    try:
        while finished<2:
            if cancel is not None and cancel.is_set():raise InterruptedError('Przerwano kontrolę TS; nie zapisano częściowego skanu.')
            try:kind,line=events.get(timeout=.15)
            except queue.Empty:continue
            if line is None:finished+=1;continue
            if kind=='err':
                if not line:continue
                report['decode_errors']+=1
                if len(report['messages'])<100:report['messages'].append(line[:600])
                if re.search(r'error|corrupt|invalid|conceal|missing|continuity',line,re.I):
                    issue(last_stamp,min(duration,last_stamp+max(step,.2)),'Komunikat dekodera — położenie przybliżone','niska')
                continue
            fields=line.split('|');record=fields[0];data=dict(field.split('=',1) for field in fields[1:] if '=' in field)
            def number(key):
                try:
                    value=float(data[key]);return value if math.isfinite(value) else None
                except (KeyError,ValueError):return None
            stamp=number('best_effort_timestamp_time') if record=='frame' else number('pts_time')
            if stamp is None:stamp=number('pts_time') if record=='frame' else number('dts_time')
            if stamp is None:continue
            stamp-=origin
            if 0<=stamp<=duration:last_stamp=stamp
            length=number('duration_time') or number('pkt_duration_time') or step
            length=max(.001,min(length,1))
            if record=='packet' and 'C' in data.get('flags',''):
                report['corrupt_packets']+=1;issue(stamp,stamp+length,'Pakiet oznaczony jako uszkodzony','wysoka')
                if str(data.get('stream_index'))==str(selected['index']):pending_video_error=stamp if pending_video_error is None else min(pending_video_error,stamp)
            if record=='frame':
                if data.get('media_type')=='audio':report['audio_frames']+=1
                if str(data.get('stream_index'))==str(selected['index']) and data.get('media_type')=='video':
                    report['frames']+=1
                    if data.get('key_frame')=='1' and pending_video_error is not None and stamp>pending_video_error:
                        issue(pending_video_error,stamp,'Możliwe skutki błędu obrazu do następnej klatki kluczowej','średnia');pending_video_error=None
                    if last_video is not None:
                        gap=stamp-last_video-step
                        if gap>max(.5,6*step):issue(last_video+step,stamp,'Przerwa w znacznikach czasu obrazu — sprawdź podgląd','średnia')
                        elif stamp<last_video-max(.5,6*step):
                            note='Znaczniki czasu cofają się; automatyczne położenie błędów może być niepewne.'
                            if note not in report['notes']:report['notes'].append(note)
                    last_video=stamp
                try:flags=int(str(data.get('decode_error_flags','0')),0)
                except ValueError:flags=0
                if flags:
                    issue(stamp,stamp+length,'Klatka z błędem dekodowania','wysoka')
                    if str(data.get('stream_index'))==str(selected['index']):pending_video_error=stamp if pending_video_error is None else min(pending_video_error,stamp)
            now=time.monotonic()
            if notify and now-last_notice>.25:
                notify({'seconds':max(0,min(duration,last_stamp)),'duration':duration,'frames':report['frames'],
                        'errors':report['decode_errors']+report['corrupt_packets']});last_notice=now
        code=proc.wait();require(report['frames']>0,'Kontrola TS nie zdekodowała obrazu. '+(' '.join(report['messages'][-3:])))
        report['returncode']=code;report['completed']=code==0
        if code:report['notes'].append('Skan zakończył się błędem narzędzia; część filmu mogła nie zostać sprawdzona.')
        require(ts_signature(source)==signature,'Źródłowy TS zmienił się podczas kontroli. Powtórz skan.')
        if pending_video_error is not None:issue(pending_video_error,duration,'Błąd obrazu bez późniejszej klatki kluczowej','średnia')
        records.sort(key=lambda c:c['start']);merged=[]
        for item in records:
            if merged and item['start']<=merged[-1]['end']+.15:
                merged[-1]['end']=max(merged[-1]['end'],item['end'])
                if item['reason'] not in merged[-1]['reason']:merged[-1]['reason']=(merged[-1]['reason']+'; '+item['reason'])[:400]
                if merged[-1]['confidence']!=item['confidence']:merged[-1]['confidence']='mieszana'
            else:merged.append(item)
        if len(merged)>200:report['notes'].append('Raport ma więcej niż 200 obszarów: na liście pokazano pierwsze 200. Materiał jest silnie uszkodzony.')
        if len(records)>=10000:report['notes'].append('Osiągnięto limit lokalizacji błędów. Raport liczbowy obejmuje cały odczyt; lista przedziałów może nie obejmować wszystkich uszkodzeń.')
        report['notes'].append('Skan wykrywa sygnały błędów; nie ocenia wszystkich artefaktów obrazu. Komunikaty dekodera mają przybliżoną lokalizację. Wycięcia wymagają zaznaczenia po sprawdzeniu.')
        return {'source':signature,'scan':report,'cuts':merged[:200]}
    finally:
        reader_stop.set();stop_process(proc)
        for thread in threads:thread.join(timeout=1)
        proc.stdout.close();proc.stderr.close()


def normalise_external_subtitles(value):
    if value in ('',None):return []
    if isinstance(value,str):
        try:value=json.loads(value)
        except (ValueError,TypeError) as exc:raise ValueError('Nieprawidłowy zapis zewnętrznych SRT.') from exc
    require(isinstance(value,list) and len(value)<=128,'Nieprawidłowa lista zewnętrznych SRT (maksymalnie 128).')
    result=[];ids=set();paths=set()
    for item in value:
        require(isinstance(item,dict),'Nieprawidłowy plik SRT.')
        raw=item.get('path');require(isinstance(raw,str) and raw.strip() and '\x00' not in raw,'Pusta lub nieprawidłowa ścieżka SRT.')
        path=Path(raw).expanduser().absolute();require(path.suffix.lower()=='.srt','Zewnętrzne napisy muszą mieć rozszerzenie .srt.')
        identity=item.get('id') or uuid.uuid4().hex
        require(isinstance(identity,str) and re.fullmatch(r'[A-Za-z0-9_-]{1,64}',identity),'Nieprawidłowy identyfikator SRT.')
        key=os.path.normcase(str(path));require(identity not in ids and key not in paths,'Ten sam plik SRT został dodany więcej niż raz.')
        ids.add(identity);paths.add(key)
        language=canonical_language(item.get('language'))
        require(re.fullmatch(r'[a-z0-9_-]{1,20}',language),'Nieprawidłowy język pliku SRT.')
        title=item.get('title',re.sub(r'[\r\n]+',' ',path.stem))
        require(isinstance(title,str) and len(title)<=512 and not any(c in title for c in '\x00\r\n'),'Nieprawidłowa nazwa ścieżki SRT.')
        encoding=item.get('encoding','auto');require(encoding in SRT_ENCODINGS.values(),'Nieobsługiwane kodowanie pliku SRT.')
        enabled=item.get('enabled',True);default=item.get('default',False)
        require(isinstance(enabled,bool) and isinstance(default,bool),'Nieprawidłowy wybór pliku SRT.')
        result.append(dict(id=identity,path=str(path),language=language,title=title,encoding=encoding,enabled=enabled,default=default))
    require(sum(t['enabled'] and t['default'] for t in result)<=1,'Wybierz najwyżej jeden domyślny zewnętrzny SRT.')
    return result


def external_srt_item(path):
    path=Path(path).expanduser().absolute();language='und'
    for part in reversed(re.split(r'[\W_]+',path.stem)):
        candidate=canonical_language(part)
        if candidate in LANGUAGE_NAMES and candidate!='und':language=candidate;break
    return normalise_external_subtitles([dict(path=str(path),language=language)])[0]


def read_external_srt(item):
    path=Path(item['path']);require(path.is_file(),f'Brak zewnętrznego pliku SRT: {path}')
    raw=path.read_bytes();encoding=item['encoding']
    if encoding=='auto':
        if raw.startswith((b'\xff\xfe',b'\xfe\xff')):encoding='utf-16'
        else:
            try:raw.decode('utf-8-sig');encoding='utf-8-sig'
            except UnicodeDecodeError:encoding='cp1250'
    elif encoding=='utf-8':encoding='utf-8-sig'
    try:text=raw.decode(encoding)
    except UnicodeError as exc:raise ValueError(f'Nie odczytano SRT „{path.name}”. Zmień kodowanie w „Edytuj SRT…”.') from exc
    text=text.lstrip('\ufeff').replace('\r\n','\n').replace('\r','\n')
    require('\x00' not in text,f'Nieprawidłowy tekst w SRT „{path.name}”. Sprawdź kodowanie.')
    cues=parse_srt_cues(text,path.name)
    return text.rstrip()+'\n',max(cue[1] for cue in cues),encoding


def parse_srt_cues(text,name='SRT'):
    stamp=r'(\d+):([0-5]\d):([0-5]\d)[,.](\d{3})'
    timing=re.compile(r'^\s*(?:\d+\s*\n)?'+stamp+r'\s*-->\s*'+stamp+r'[^\n]*\n(.+)$',re.S)
    blocks=re.split(r'\n[ \t]*\n',text.strip());cues=[]
    for number,block in enumerate(blocks,1):
        match=timing.fullmatch(block)
        require(match is not None,f'Nieprawidłowy fragment {number} w SRT „{name}”. Sprawdź czasy i treść napisów.')
        values=[int(v) for v in match.groups()[:8]]
        start=values[0]*3600+values[1]*60+values[2]+values[3]/1000
        stop=values[4]*3600+values[5]*60+values[6]+values[7]/1000
        require(stop>start and match.group(9).strip(),f'Nieprawidłowy czas lub pusty napis {number} w „{name}”.')
        cues.append((start,stop,match.group(9).rstrip()))
    return cues


def srt_input_text(text,start,duration):
    cues=[];stop=start+duration
    for first,last,body in parse_srt_cues(text):
        first=max(first,start);last=min(last,stop)
        if last>first:cues.append((first-start,last-start,body))
    def timestamp(value):
        milliseconds=max(0,round(value*1000))
        return f'{milliseconds//3600000:02}:{milliseconds//60000%60:02}:{milliseconds//1000%60:02},{milliseconds%1000:03}'
    text='\n\n'.join(f'{i}\n{timestamp(first)} --> {timestamp(last)}\n{body}' for i,(first,last,body) in enumerate(cues,1))
    return text+'\n' if text else ''


def external_subtitle_tracks(items,start_position=0,read_text=False):
    tracks=[]
    for position,item in enumerate(items,start_position):
        track=dict(index='external:'+item['id'],kind='subtitle',position=position,language=item['language'],
            language_number=0,codec_name='subrip',title=item['title'],disposition={},external=item)
        if read_text:
            text,duration,encoding=read_external_srt(item)
            track.update(external_text=text,duration=str(duration),bit_rate=str(int(len(text.encode('utf-8'))*8/max(1,duration))),
                         detected_encoding=encoding)
        tracks.append(track)
    return tracks


def external_subtitle_inputs(plan,work,start,duration):
    args=[];input_number=0;retained=[]
    for track in plan['subtitles']:
        if 'external' in track:
            full_text=track['external_text'];identity=track['external']['id']
        elif 'teletext_text' in track:
            full_text=track['teletext_text'];identity='teletekst_'+str(track['index'])
        elif 'prepared_text' in track:
            full_text=track['prepared_text'];identity='wewnetrzne_'+str(track['index'])
        else:retained.append(track);continue
        if plan.get('timeline'):
            timeline=plan['timeline']
            repair=plan.get('ts_repair',{})
            unsafe=repair.get('analysis',{}).get('subtitle_damage',{}).get(str(track['index']),[]) if repair.get('automatic') and 'external' not in track else []
            if unsafe:
                full_text,local_stats=repair_srt_local(full_text,unsafe);plan.setdefault('subtitle_report',[]).append(dict(language=track['language'],local=local_stats))
            text,stats=remap_srt(full_text,timeline['cuts'],timeline['start'],timeline['end']-timeline['start'])
            plan.setdefault('subtitle_report',[]).append(dict(language=track['language'],stats=stats))
            if stats['changed'] or stats['removed']:print(f"Napisy po wycięciach: usunięto {stats['removed']}, do sprawdzenia {stats['changed']} przecinających wycięcia.")
        else:text=srt_input_text(full_text,start,duration)
        if not text.strip():
            track['empty_in_range']=True
            title=Path(track['external']['path']).name if 'external' in track else track.get('title') or '#'+str(track['position']+1)
            print('Zachowuję wybraną ścieżkę napisów: '+language_label(track['language'])+' '+title+
                  ' — brak wpisów w wybranym zakresie; zapisuję pustą ścieżkę bez dodawania tekstu.')
        input_number+=1;track['input_map']=f'{input_number}:s:0';retained.append(track)
        path=Path(work)/('napisy_'+identity+'.srt')
        with path.open('w',encoding='utf-8',newline='\n') as stream:stream.write(text)
        args+=['-f','srt','-i',str(path)]
    plan['subtitles']=retained
    return args


def normalise_track_spec(value):
    if value in ('',None):
        return {'audio_mode':'legacy','audio':[],'subtitles_mode':'none','subtitles':[],
                'audio_copy':False,'audio_default':None,'subtitle_default':None,'teletext':normalise_teletext_options()}
    if isinstance(value,str):
        try:value=json.loads(value)
        except (ValueError,TypeError) as exc:raise ValueError('Nieprawidłowy zapis wyboru ścieżek.') from exc
    require(isinstance(value,dict),'Nieprawidłowy wybór ścieżek.')
    result={'audio_mode':value.get('audio_mode','legacy'),'subtitles_mode':value.get('subtitles_mode','none')}
    require(result['audio_mode'] in ('legacy','selected','all','none'),'Nieprawidłowy tryb wyboru dźwięku.')
    require(result['subtitles_mode'] in ('none','selected','all_text','all'),'Nieprawidłowy tryb wyboru napisów.')
    require(isinstance(value.get('audio_copy',False),bool),'Nieprawidłowy tryb kopiowania dźwięku.')
    result['audio_copy']=value.get('audio_copy',False)
    def rule(raw):
        require(isinstance(raw,dict),'Nieprawidłowa reguła ścieżki.')
        mode=raw.get('match','language');require(mode in ('language','position'),'Nieprawidłowy sposób dopasowania ścieżki.')
        lang=canonical_language(raw.get('language'))
        require(re.fullmatch(r'[a-z0-9_-]{1,20}',lang),'Nieprawidłowy język ścieżki.')
        number=raw.get('number',0);position=raw.get('position',0)
        require(type(number) is int and 0<=number<10000 and type(position) is int and 0<=position<10000,'Nieprawidłowy numer ścieżki.')
        result={'match':mode,'language':lang,'number':number,'position':position}
        if raw.get('language_group_version')==2:result['language_group_version']=2
        return result
    for kind in ('audio','subtitles'):
        raw=value.get(kind,[]);require(isinstance(raw,list) and len(raw)<=128,'Nieprawidłowa lista ścieżek.')
        result[kind]=[rule(item) for item in raw]
        if result[kind+'_mode']=='selected':require(result[kind],f'Nie wybrano ścieżek: {kind}.')
    for key in ('audio_default','subtitle_default'):
        result[key]=None if value.get(key) is None else rule(value[key])
    result['teletext']=normalise_teletext_options(value.get('teletext'))
    return result


def encode_track_spec(value):
    return json.dumps(normalise_track_spec(value),ensure_ascii=False,separators=(',',':'))


def describe_track_spec(value):
    spec=normalise_track_spec(value)
    def rules(items):
        return ', '.join(language_label(r['language'])+f" #{r['number']+1}" if r['match']=='language' else f"pozycja {r['position']+1}" for r in items)
    audio={'legacy':'wybór z ustawień zaawansowanych','all':'wszystkie','none':'bez dźwięku','selected':rules(spec['audio'])}[spec['audio_mode']]
    subs={'none':'bez napisów','all':'wszystkie','all_text':'wszystkie tekstowe','selected':rules(spec['subtitles'])}[spec['subtitles_mode']]
    return 'Audio: '+audio+(' (kopiowanie)' if spec['audio_copy'] else '')+'\nNapisy: '+subs+' • teletekst: strona '+spec['teletext']['page']


def media_tracks(ffprobe,path,cancel=None):
    raw,_=preview_command([ffprobe,'-v','error','-show_streams','-show_format','-of','json',str(path)],cancel,timeout=35)
    data=json.loads(raw);counts={};legacy_counts={};orders={'audio':0,'subtitle':0};result=[]
    try:source_start=float(data.get('format',{}).get('start_time',0))
    except (ValueError,TypeError):source_start=0.0
    if not math.isfinite(source_start):source_start=0.0
    source_start=max(0.,source_start)  # ujemny pre-roll AAC / Opus nie przesuwa napisów ani prezentacji
    for raw in data.get('streams',[]):
        kind=raw.get('codec_type')
        if kind not in orders:continue
        tags=raw.get('tags',{});lang=canonical_language(tags.get('language',tags.get('LANGUAGE','und')))
        key=(kind,lang);number=counts.get(key,0);counts[key]=number+1
        original_language=str(tags.get('language',tags.get('LANGUAGE','und')) or 'und').strip().lower()
        legacy_language=original_language if ',' in original_language else lang
        legacy_key=(kind,legacy_language);legacy_number=legacy_counts.get(legacy_key,0);legacy_counts[legacy_key]=legacy_number+1
        index=raw.get('index');require(type(index) is int and index>=0,'Nieprawidłowe metadane numeru ścieżki.')
        title=str(tags.get('title') or tags.get('TITLE') or tags.get('handler_name') or '')
        if title in ('SoundHandler','SubtitleHandler','VideoHandler'):title=''
        track=copy.deepcopy(raw)
        track['legacy_language']=legacy_language;track['legacy_language_number']=legacy_number
        track['source_language']=str(tags.get('language',tags.get('LANGUAGE','und')))
        track['languages']=list(dict.fromkeys(canonical_language(part) for part in track['source_language'].split(',') if part.strip())) or ['und']
        track.update(index=index,kind=kind,language=lang,codec_name=str(raw.get('codec_name') or 'unknown'),title=title,
                     position=orders[kind],language_number=number,source_start_time=source_start)
        orders[kind]+=1;result.append(track)
    return {'tracks':result,'format':data.get('format',{}),'streams':data.get('streams',[])}


def track_rule(track,by_language=True):
    return {'match':'language' if by_language else 'position','language':track['language'],
            'number':track['language_number'],'position':track['position'],'language_group_version':2}


def resolve_track_rules(rules,tracks,kind):
    pool=[t for t in tracks if t['kind']==kind];chosen=[]
    for rule in rules:
        matches=[t for t in pool if (t['position']==rule['position'] if rule['match']=='position'
                  else t['language']==rule['language'] and t['language_number']==rule['number'])]
        if rule['match']=='language' and rule.get('language_group_version',1)<2:
            # Zachowaj sens dawnych profili: pol #1 mógł wskazywać DVB,
            # gdy wcześniejszy teletekst miał osobną grupę pol,pol.
            legacy=[t for t in pool if t.get('legacy_language',t['language'])==rule['language']
                    and t.get('legacy_language_number',t['language_number'])==rule['number']]
            if legacy:matches=legacy
        require(len(matches)==1,f"Brak ścieżki {'audio' if kind=='audio' else 'napisów'}: {language_label(rule['language'])}, pozycja {rule['number']+1 if rule['match']=='language' else rule['position']+1}. Otwórz „Dźwięk i napisy” dla tego filmu.")
        if matches[0]['index'] not in {t['index'] for t in chosen}:chosen.append(matches[0])
    return chosen


def legacy_audio_tracks(selector,tracks):
    pool=[t for t in tracks if t['kind']=='audio'];optional=selector.endswith('?');selector=selector.rstrip('?')
    if selector in ('0:a','0:a:all'):return pool
    match=re.fullmatch(r'0:a:(\d+)',selector)
    if match:chosen=[t for t in pool if t['position']==int(match[1])]
    else:
        match=re.fullmatch(r'0:(\d+)',selector)
        require(match,'Wybierz ścieżki dźwięku w oknie „Dźwięk i napisy” albo wpisz 0:a:0?.')
        chosen=[t for t in pool if t['index']==int(match[1])]
    require(chosen or optional,'Nie znaleziono wybranej ścieżki dźwięku.')
    return chosen


def subtitle_output_codec(track,output_format):
    codec=track.get('codec_name','')
    if codec=='dvb_teletext':
        require(output_format in ('matroska','mp4','mov','webm'),'Teletekst wymaga kontenera MKV, MP4 / MOV lub WebM.')
        return 'copy' if output_format=='matroska' else 'webvtt' if output_format=='webm' else 'mov_text'
    if output_format=='matroska':
        require(codec in TEXT_SUBTITLE_CODECS|{'hdmv_pgs_subtitle','dvd_subtitle','dvb_subtitle'},'Ten format napisów nie jest obsługiwany w MKV: '+codec)
        return 'copy'
    require(codec in TEXT_SUBTITLE_CODECS,'Napisy obrazkowe nie mogą być zapisane jako tekst w tym kontenerze. Wybierz MKV, odznacz tę ścieżkę albo użyj OCR poza programem.')
    if output_format in ('mp4','mov'):return 'mov_text'
    if output_format=='webm':return 'webvtt'
    raise ValueError('Wybrany kontener nie obsługuje napisów. Wybierz MP4 / MKV albo odznacz napisy.')


def stream_seconds(track,format_info):
    tags=track.get('tags',{})
    for value in (track.get('duration'),tags.get('DURATION'),tags.get('DURATION-eng'),format_info.get('duration')):
        try:
            duration=seconds(value)
            if math.isfinite(duration) and duration>0:return duration
        except (ValueError,TypeError):pass
    return 0.0


def known_stream_bitrate(track):
    tags=track.get('tags',{})
    for value in (track.get('bit_rate'),tags.get('BPS'),tags.get('BPS-eng')):
        try:
            value=float(value)
            if math.isfinite(value) and value>0:return int(value)
        except (ValueError,TypeError):pass
    if str(track.get('codec_name','')).startswith('pcm_'):
        try:
            bits=int(track.get('bits_per_sample') or track.get('bits_per_raw_sample') or 0)
            rate=int(track['sample_rate'])*int(track['channels'])*bits
            if rate>0:return rate
        except (KeyError,ValueError,TypeError):pass
    return 0


def resolve_media_plan(ffprobe,path,settings,cancel=None,probed=None):
    info=probed or media_tracks(ffprobe,path,cancel);tracks=info['tracks']
    spec=normalise_track_spec(settings.get('TRACKS_JSON',''))
    audio_copy=spec['audio_copy'] and not bool(ts_active_cuts(settings.get('TS_REPAIR_JSON',''))) and not (normalise_ts_repair(settings.get('TS_REPAIR_JSON','')).get('kind')=='edit26' and normalise_ts_repair(settings.get('TS_REPAIR_JSON',''))['enabled'])
    audio=([t for t in tracks if t['kind']=='audio'] if spec['audio_mode']=='all' else [] if spec['audio_mode']=='none'
           else legacy_audio_tracks(settings['AUDIO_STREAM'],tracks) if spec['audio_mode']=='legacy'
           else resolve_track_rules(spec['audio'],tracks,'audio'))
    subs=([t for t in tracks if t['kind']=='subtitle' and (spec['subtitles_mode']=='all' or t.get('codec_name') in SRT_EXTRACT_CODECS)]
          if spec['subtitles_mode'] in ('all','all_text') else [] if spec['subtitles_mode']=='none'
          else resolve_track_rules(spec['subtitles'],tracks,'subtitle'))
    def default_for(key,chosen,kind):
        if spec[key] is None:
            return (next((t['index'] for t in chosen if t.get('disposition',{}).get('default')),chosen[0]['index'] if chosen else None)
                    if kind=='audio' else None)
        resolved=resolve_track_rules([spec[key]],tracks,kind)[0]
        require(resolved['index'] in {t['index'] for t in chosen},'Ścieżka domyślna nie znajduje się wśród wybranych ścieżek.')
        return resolved['index']
    for track in subs:
        if track.get('codec_name')=='dvb_teletext':track['teletext']=spec['teletext']
    subtitle_default=default_for('subtitle_default',subs,'subtitle')
    external=normalise_external_subtitles(settings.get('EXTERNAL_SUBTITLES_JSON',''))
    active=[item for item in external if item['enabled']]
    require(not active or settings['OUTPUT_FORMAT'] in ('matroska','mp4','mov'),'Zewnętrzne SRT wymagają wyniku MP4, MOV albo MKV.')
    additions=external_subtitle_tracks(active,len([t for t in tracks if t['kind']=='subtitle']),read_text=True)
    for input_index,track in enumerate(additions,1):
        track['input_map']=f'{input_index}:s:0'
        if track['external']['default']:subtitle_default=track['index']
    subs=list(subs)+additions
    for track in subs:track['output_codec']=subtitle_output_codec(track,settings['OUTPUT_FORMAT'])
    if audio_copy and settings['OUTPUT_FORMAT'] in ('mp4','mov','webm'):
        allowed={'opus','vorbis'} if settings['OUTPUT_FORMAT']=='webm' else {'aac','mp3','ac3','eac3','alac'}
        require(all(t.get('codec_name') in allowed for t in audio),
                'Wybrane audio nie może być kopiowane do tego kontenera w tym trybie. Wybierz MKV albo odznacz kopiowanie audio i użyj kodeka AAC.')
    if settings['TARGET_SIZE_MB'] and audio_copy:
        for track in audio:
            require(known_stream_bitrate(track)>0,'Nieznany bitrate kopiowanego audio. Przy docelowym rozmiarze wybierz kodowanie dźwięku albo tryb CRF.')
    return {'audio':audio,'subtitles':subs,'audio_copy':audio_copy,'ts_audio_reencode':spec['audio_copy'] and not audio_copy,'format':info['format'],
            'audio_default':default_for('audio_default',audio,'audio'),
            'subtitle_default':subtitle_default}


def stream_disposition(track,is_default=False):
    flags=['default'] if is_default else []
    flags += [name for name in ('forced','hearing_impaired','visual_impaired','comment','original') if track.get('disposition',{}).get(name)]
    return '+'.join(flags) or '0'


def media_output_options(plan,audio_filter,settings,include_subtitles=True):
    args=[]
    for track in plan['audio']:args+=['-map',track.get('input_map',f"0:{track['index']}")]
    if not plan['audio']:args+=['-an']
    elif plan['audio_copy']:args+=['-c:a','copy']
    else:
        if audio_filter and not plan.get('timeline'):args+=['-af',audio_filter]
        args+=['-ac',str(settings['AUDIO_CHANNELS']),'-c:a',settings['AUDIO_CODEC'],'-b:a',settings['AUDIO_BITRATE']]
    for position,track in enumerate(plan['audio']):
        args += [f'-metadata:s:a:{position}','language='+track['language'],
                 f'-metadata:s:a:{position}','title='+('' if settings['OUTPUT_FORMAT'] in ('mp4','mov') else track['title']),
                 f'-disposition:a:{position}',stream_disposition(track,track['index']==plan['audio_default'])]
        if settings['OUTPUT_FORMAT'] in ('mp4','mov') and track['title']:
            args += [f'-metadata:s:a:{position}','handler_name='+track['title']]
    if include_subtitles:
        for position,track in enumerate(plan['subtitles']):
            args+=['-map',track.get('input_map',f"0:{track['index']}"),f'-c:s:{position}',track['output_codec'],
                   f'-metadata:s:s:{position}','language='+track['language'],
                   f'-metadata:s:s:{position}','title='+('' if settings['OUTPUT_FORMAT'] in ('mp4','mov') else track['title']),
                   f'-disposition:s:{position}',stream_disposition(track,track['index']==plan['subtitle_default'])]
            if settings['OUTPUT_FORMAT'] in ('mp4','mov') and track['title']:
                args += [f'-metadata:s:s:{position}','handler_name='+track['title']]
    if not include_subtitles or not plan['subtitles']:args+=['-sn']
    return args


def media_budget(ffprobe,source,plan,audio_rate):
    vd=plan['timeline']['full_duration'] if plan.get('timeline') else probe_duration(ffprobe,source,VIDEO_STREAM,'video')
    fraction=1-SIZE_RESERVE_PERCENT/100
    audio_bits=0;sample_audio_bits=0
    if plan.get('timeline'):start,limit=0,plan['timeline']['duration']
    else:start,limit=(seconds(TEST_START),seconds(TEST_DURATION)) if TEST_MODE else (0,vd)
    duration=max(0,min(vd-start,limit));require(duration>0,'Początek próbki wypada za końcem filmu.')
    for track in plan['audio']:
        ad=vd if plan.get('timeline') else stream_seconds(track,plan['format']) or vd
        rate=known_stream_bitrate(track) if plan['audio_copy'] else audio_rate
        audio_bits+=rate*ad;sample_audio_bits+=rate*max(0,min(ad-start,limit))
    subtitle_bits=0
    for track in plan['subtitles']:
        # Znane metadane napisów uwzględniamy w budżecie. Pozostały narzut
        # pokrywa rezerwa; rozmiar docelowy pozostaje przybliżony.
        subtitle_bits+=known_stream_bitrate(track)*stream_seconds(track,plan['format'])
    bitrate=math.floor((TARGET_SIZE_MB*1_000_000*8*fraction-audio_bits-subtitle_bits)/vd/1000)
    require(1<=bitrate<=2147483647,'Rozmiar docelowy jest za mały na wybrane ścieżki dźwięku, napisy i obraz. Zwiększ MB albo zmniejsz liczbę ścieżek / bitrate audio.')
    expected=TARGET_SIZE_MB if not TEST_MODE else (bitrate*1000*duration+sample_audio_bits+subtitle_bits*duration/vd)/8/fraction/1_000_000
    return bitrate,expected,duration


def verify_media_output(ffprobe,path,plan):
    info=media_tracks(ffprobe,path)
    for kind,key in (('audio','audio'),('subtitle','subtitles')):
        output=[t for t in info['tracks'] if t['kind']==kind]
        require(len(output)==len(plan[key]),f'Wynik nie zachował wybranej liczby ścieżek: {kind}.')
        for track,expected in zip(output,plan[key]):
            if OUTPUT_FORMAT in ('mp4','mov','matroska','webm'):
                require(track['language']==expected['language'],'Wynik ma inny język ścieżki niż wybrany.')
    print(f"Kontrola ścieżek: {len(plan['audio'])} audio, {len(plan['subtitles'])} napisów.")


def validate_settings_values(settings):
    if settings.get('VIDEO_ENCODER')=='Auto (Intel QSV / CPU)':settings['VIDEO_ENCODER']=ENCODER_AUTO
    old={key:globals()[key] for key in SETTINGS_KEYS}
    try:
        globals().update({key:settings[key] for key in SETTINGS_KEYS})
        validate()
        effective_video_filter(settings)
    finally:
        globals().update(old)
    pairs={'mp4':'mp4','matroska':'mkv','mov':'mov','webm':'webm','avi':'avi'}
    if settings['OUTPUT_FORMAT'] in pairs:
        require(settings['OUTPUT_EXTENSION']==pairs[settings['OUTPUT_FORMAT']],
                f"Dla {settings['OUTPUT_FORMAT']} ustaw rozszerzenie {pairs[settings['OUTPUT_FORMAT']]}.")
    require(settings['OUTPUT_FORMAT'] in ('mp4','mov') or not settings['MOVFLAGS'],
            'Dla kontenera innego niż MP4/MOV wyczyść MOVFLAGS.')
    return settings


def profile_settings(raw,base=None):
    require(isinstance(raw,dict),'Parametry profilu muszą być obiektem JSON.')
    result={k:copy.deepcopy((base or DEFAULTS).get(k,DEFAULTS[k])) for k in PROFILE_KEYS}
    for key,value in raw.items():
        if key=='VIDEO_ENCODER' and value=='Auto (Intel QSV / CPU)':value=ENCODER_AUTO
        if key not in PROFILE_KEYS:continue
        default=DEFAULTS[key]
        if isinstance(default,(int,float)):
            require(isinstance(value,(int,float)) and math.isfinite(value),f'{key}: nieprawidłowa liczba w profilu.')
            if isinstance(default,int) and key not in ('TARGET_SIZE_MB','SIZE_RESERVE_PERCENT','SIZE_TOLERANCE_PERCENT'):
                require(int(value)==value,f'{key}: wymagana liczba całkowita.')
                value=int(value)
        else:
            require(isinstance(value,str) and '\x00' not in value,f'{key}: nieprawidłowy tekst w profilu.')
        result[key]=value
    full=copy.deepcopy(DEFAULTS);full.update(result)
    validate_settings_values(full)
    return result


def entry_settings(base,entry):
    result=copy.deepcopy(base)
    if entry.get('settings'):
        result.update(profile_settings(entry['settings'],base))
    if 'tracks' in entry:
        result['TRACKS_JSON']=encode_track_spec(entry['tracks'])
    repair=normalise_ts_repair(entry.get('ts_repair'))
    result['TS_REPAIR_JSON']=json.dumps(repair,ensure_ascii=False,separators=(',',':')) if repair['enabled'] else ''
    external=normalise_external_subtitles(entry.get('external_subtitles',[]))
    result['EXTERNAL_SUBTITLES_JSON']=json.dumps(external,ensure_ascii=False,separators=(',',':')) if external else ''
    if any(item['enabled'] for item in external) and result['OUTPUT_FORMAT'] not in ('mp4','mov','matroska'):
        result.update(OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='')
    return result


def external_subtitle_id2610(settings):
    active=[item for item in normalise_external_subtitles(settings.get('EXTERNAL_SUBTITLES_JSON','')) if item['enabled']]
    if not active:return ''
    files=[]
    for item in active:
        path=Path(item['path'])
        files.append(dict(path=str(path),language=item['language'],title=item['title'],encoding=item['encoding'],
                          default=item['default'],sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    # Kolejność, wybór i treść napisów wpływają na wynik. Sam identyfikator
    # pozycji w kolejce jest przypadkowy, więc nie powinien zmieniać nazwy.
    data=dict(version=2,tracks=normalise_track_spec(settings.get('TRACKS_JSON','')),files=files)
    return hashlib.sha256(json.dumps(data,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode('utf-8')).hexdigest()[:12]


def output_suffix(settings):
    suffix=settings['OUTPUT_SUFFIX'].replace('{codec}','h264' if settings['VIDEO_CODEC']=='libx264' else 'hevc')
    suffix+=f"_2pass_{settings['TARGET_SIZE_MB']}MB" if settings['TARGET_SIZE_MB'] else f"_crf{settings['CRF']}"
    if settings['TEST_MODE']:
        suffix+=f"_test_{settings['PRESET']}_od{str(settings['TEST_START']).replace(':','-')}_przez{str(settings['TEST_DURATION']).replace(':','-')}"
    repair=normalise_ts_repair(settings.get('TS_REPAIR_JSON',''))
    if repair['enabled']:
        cuts=ts_active_cuts(repair)
        if repair.get('kind')=='edit26':suffix+='_montaz_'+ts_cut_id(cuts) if cuts else '_naprawa'
        else:suffix+='_TS_cut_'+ts_cut_id(cuts) if cuts else '_TS_czas'
    if repair['enabled'] and repair.get('range'):suffix+='_zakres_'+ts_cut_id(repair['range'])
    if repair['enabled']:suffix+='_av17'  # nowy tor audio nie używa wcześniejszego wyniku montażu
    external_id=external_subtitle_id2610(settings)
    if external_id:suffix+='_srt_'+external_id
    else:
        spec=normalise_track_spec(settings.get('TRACKS_JSON',''))
        if spec['subtitles_mode']!='none' or spec['audio_mode']!='legacy':
            # Zaznaczony teletekst / inna strona nie może użyć starszej
            # próbki bez tych napisów przy wyłączonym nadpisywaniu.
            identity=hashlib.sha256(json.dumps(dict(version=1,tracks=spec),sort_keys=True,separators=(',',':')).encode('utf-8')).hexdigest()[:12]
            suffix+='_sciezki_'+identity
    return suffix


def normalise_profile(data,name=None):
    require(isinstance(data,dict),'Nieprawidłowy profil JSON.')
    raw=data.get('settings',data)
    require(isinstance(raw,dict) and any(k in raw for k in PROFILE_KEYS),'Brak parametrów kodowania w profilu.')
    title=str(name if name is not None else data.get('name','Nowy profil')).strip()
    require(title and len(title)<=100 and '\n' not in title,'Nazwa profilu: od 1 do 100 znaków w jednym wierszu.')
    vf=data.get('filter')
    require(vf is None or isinstance(vf,str),'Nieprawidłowe filtry filmu w profilu.')
    if vf is not None:
        require('\n' not in vf and '\r' not in vf,'Filtry profilu muszą być w jednym wierszu.')
        split_filter_chain(vf)
    return {'id':str(data.get('id') or uuid.uuid4().hex),'name':title,
            'description':str(data.get('description',''))[:2000],
            'settings':profile_settings(raw),'filter':vf}


def read_profiles(path):
    path=Path(path)
    if not path.exists():return []
    data=json.loads(path.read_text(encoding='utf-8-sig'))
    require(isinstance(data,dict) and isinstance(data.get('profiles'),list),'Nieprawidłowa biblioteka profili.')
    profiles=[normalise_profile(p) for p in data['profiles']]
    require(len({p['id'] for p in profiles})==len(profiles),'Powtórzone identyfikatory profili.')
    require(len({p['name'].casefold() for p in profiles})==len(profiles),'Powtórzone nazwy profili.')
    return profiles


def write_profiles(path,profiles):
    validated=[normalise_profile(p) for p in profiles]
    require(len({p['name'].casefold() for p in validated})==len(validated),'Ta nazwa profilu już istnieje.')
    require(len({p['id'] for p in validated})==len(validated),'Powtórzony identyfikator profilu.')
    atomic_json(path,{'app':'Konwerter Wideo','version':APP_VERSION,'profiles':validated})


def safe_subtitle_component(value):
    value=re.sub(r'[<>:"/\\|?*\x00-\x1f]','_',str(value)).strip(' .')
    value=value.encode('utf-8')[:180].decode('utf-8',errors='ignore').rstrip(' .')
    if value.split('.')[0].upper() in {'CON','PRN','AUX','NUL'}|{f'{prefix}{n}' for prefix in ('COM','LPT') for n in range(1,10)}:value='_'+value
    return value or 'film'


def subtitle_export_path(source,track,destination,teletext=None):
    return Path(destination)/(safe_subtitle_component(Path(source).stem)+'.'+
        safe_subtitle_component(track['language'])+f".napisy{track['position']+1:02}"+
        ('.strona'+safe_subtitle_component(normalise_teletext_options(teletext)['page'].replace('*','wszystkie'))
         if track.get('codec_name')=='dvb_teletext' else '')+'.srt')


def external_subtitle_export_path(source,item,destination):
    identity=hashlib.sha256((str(Path(source).resolve())+'\0'+str(Path(item['path']).resolve())).encode('utf-8')).hexdigest()[:12]
    return Path(destination)/(safe_subtitle_component(Path(item['path']).stem)+'.eksport_'+identity+'.srt')


def publish_subtitle(temporary,target,overwrite=False):
    temporary,target=Path(temporary),Path(target)
    if overwrite:
        require(not target.is_symlink(),'Nie zastępuję dowiązania pliku SRT.')
        os.replace(temporary,target)
        return
    try:
        os.link(temporary,target)
    except FileExistsError:raise
    except OSError as exc:
        # NTFS / exFAT mogą nie udostępniać hardlink. O_EXCL nadal chroni
        # istniejące pliki, bez sprawdzania i późniejszego nadpisywania.
        import errno
        if exc.errno not in (errno.EPERM,errno.EACCES,errno.ENOTSUP,errno.EOPNOTSUPP,errno.EXDEV):raise
        fd=os.open(target,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o666)
        try:
            with os.fdopen(fd,'wb') as output,temporary.open('rb') as source:
                shutil.copyfileobj(source,output)
                output.flush();os.fsync(output.fileno())
        except BaseException:
            target.unlink(missing_ok=True);raise


def export_subtitles_srt(ffmpeg,ffprobe,source,indexes,destination,overwrite=False,cancel=None,notify=None,expected_source=None,teletext_options=None,repair=None,plain_text=True,external_subtitles=None):
    source=Path(source).expanduser().absolute();destination=Path(destination).expanduser().absolute()
    require(source.is_file(),'Brak filmu źródłowego.')
    if expected_source is not None:
        info=source.stat();require((info.st_size,info.st_mtime_ns)==tuple(expected_source),'Plik filmu zmienił się po odczycie ścieżek. Otwórz okno ponownie.')
    teletext_options=normalise_teletext_options(teletext_options)
    repair=validate_ts_source(source,repair);cuts=ts_active_cuts(repair)
    span=repair.get('range') if repair['enabled'] else None
    require(type(plain_text) is bool,'Nieprawidłowa opcja czyszczenia SRT.')
    external=normalise_external_subtitles(external_subtitles)
    external_selected=[item for item in external if item['enabled']]
    selected=list(dict.fromkeys(indexes))
    require(selected or external_selected,'Zaznacz ścieżki napisów lub zewnętrzne pliki SRT do eksportu.')
    info=media_tracks(ffprobe,source,cancel) if selected else {'tracks':[]}
    tracks={t['index']:t for t in info['tracks'] if t['kind']=='subtitle'}
    require(all(type(i) is int and i in tracks for i in selected),'Zaznacz istniejące ścieżki napisów.')
    require(external_selected or any(tracks[i].get('codec_name') in SRT_EXTRACT_CODECS for i in selected),
            'Wybrane napisy są obrazkowe lub nieobsługiwane. Zapis SRT wymaga napisów tekstowych; PGS / VobSub wymagają OCR poza programem.')
    if any(tracks[i].get('codec_name')=='dvb_teletext' for i in selected):check_teletext_decoder(ffmpeg,cancel)
    destination.mkdir(parents=True,exist_ok=True)
    # Chronimy także odznaczone źródłowe SRT, niezależnie od opcji zastępowania.
    protected=[source]+[Path(item['path']) for item in external]
    ordered=[tracks[index] for index in selected]+external_subtitle_tracks(external_selected)
    result={'written':[],'skipped':[],'errors':[],'cancelled':False,'review':[]}
    for number,track in enumerate(ordered,1):
        if cancel is not None and cancel.is_set():result['cancelled']=True;break
        item=track.get('external');temporary=None
        target=external_subtitle_export_path(source,item,destination) if item else subtitle_export_path(source,track,destination,teletext_options)
        if cuts:target=target.with_name(target.stem+('.montaz_' if item else '.TS_cut_')+ts_cut_id(cuts)+'.srt')
        if span:target=target.with_name(target.stem+'.zakres_'+ts_cut_id(span)+'.srt')
        if notify:notify(number,len(ordered),str(target))
        if track.get('codec_name') not in SRT_EXTRACT_CODECS:
            result['skipped'].append(f"{language_label(track['language'])}, napisy {track['position']+1}: obrazkowe / wymagają OCR.")
            continue
        try:
            require(not any(same_file(original,target) for original in protected),'Plik wynikowy SRT koliduje z oryginałem filmu lub napisów. Wybierz inny folder eksportu.')
            if target.exists() or target.is_symlink():
                if not overwrite:
                    result['skipped'].append('Istnieje: '+str(target));continue
                require(target.is_file() and not target.is_symlink(),'Plik docelowy nie jest zwykłym plikiem SRT.')
            fd,name=tempfile.mkstemp(prefix='konwerter-srt-',suffix='.srt',dir=destination)
            os.close(fd);temporary=Path(name)
            text=read_external_srt(item)[0] if item else read_track_srt(ffmpeg,source,track,temporary,cancel,teletext_options)
            if repair.get('automatic') and not item:
                unsafe=repair.get('analysis',{}).get('subtitle_damage',{}).get(str(track['index']),[])
                if unsafe:
                    text,local_stats=repair_srt_local(text,unsafe);result['review'] += [target.name+': '+note for note in local_stats['review']]
            text,stats=remap_srt(text,cuts,start=span[0] if span else 0,duration=span[1]-span[0] if span else None,plain=plain_text)
            require(text.strip(),'Po wycięciach lub usunięciu formatowania nie pozostały napisy; nie zapisano pustego SRT.')
            result['review'] += [target.name+': '+note for note in stats['review']]
            temporary.write_bytes(text.encode('utf-8'))
            require(temporary.stat().st_size>0,'Ta ścieżka nie zawiera zdarzeń napisów; nie zapisano pustego pliku SRT.')
            text=temporary.read_text(encoding='utf-8-sig')
            require(re.search(r'\d{2,}:[0-5]\d:[0-5]\d,\d{3}\s+-->\s+\d{2,}:[0-5]\d:[0-5]\d,\d{3}',text),
                    'Nie uzyskano prawidłowych znaczników czasu SRT.')
            if cancel is not None and cancel.is_set():raise InterruptedError('Przerwano eksport SRT.')
            publish_subtitle(temporary,target,overwrite)
            result['written'].append(str(target))
        except InterruptedError:
            result['cancelled']=True;break
        except FileExistsError:result['skipped'].append('Plik pojawił się podczas eksportu; zachowano go: '+str(target))
        except (OSError,ValueError,UnicodeError) as exc:result['errors'].append(f'{target.name}: {exc}')
        finally:
            if temporary:temporary.unlink(missing_ok=True)
    return result


def format_remaining(value):
    if value is None or not math.isfinite(value) or value<0:return '—'
    total=int(math.ceil(value))
    return f'{total//3600:02}:{total//60%60:02}:{total%60:02}'


def estimate_progress(event):
    duration=max(0,float(event.get('duration',0)))
    position=max(0,float(event.get('seconds',0)))
    wall=max(0,float(event.get('wall_seconds',0)))
    try:speed=float(str(event.get('speed','')).rstrip('x'))
    except (ValueError,TypeError):speed=0
    if not math.isfinite(speed) or speed<=0:
        speed=position/wall if wall>0 and position>0 else 0
    number,total=max(1,int(event.get('number',1))),max(1,int(event.get('total',1)))
    remaining=(max(0,duration-position)+duration*max(0,total-number))/speed if speed>0 and duration>0 else None
    return {'fraction':max(0,min(.99,float(event.get('fraction',0)))),
            'number':number,'total':total,'speed':speed,'remaining':remaining,'duration':duration}


def preflight(entries, settings):
    require(entries, 'Dodaj co najmniej jeden aktywny plik do kolejki.')
    out = Path(settings['OUTPUT_DIR']).expanduser().absolute()
    require(str(settings['OUTPUT_DIR']).strip(), 'Wybierz folder wynikowy.')
    log = out/settings['ERROR_LOG_NAME']
    protected = [Path(__file__).resolve()]
    for name, key in [('ffmpeg','FFMPEG_PATH'),('ffprobe','FFPROBE_PATH')]:
        explicit=settings.get(key,'')
        if explicit:
            protected.append(Path(explicit).expanduser().absolute())
        else:
            try:
                protected.append(Path(executable(name)))
            except ValueError:
                pass
    for entry in entries:
        for item in normalise_external_subtitles(entry.get('external_subtitles',[])):
            protected.append(Path(item['path']))
            if item['enabled']:read_external_srt(item)
    require(not any(same_file(log,p) for p in protected),'Dziennik koliduje z aplikacją, narzędziem lub źródłowym SRT.')
    seen = {}
    sources = [Path(e['path']).absolute() for e in entries]
    for entry, source in zip(entries, sources):
        require(source.is_file(), f'Brak pliku: {source}')
        serialise_entry(entry)
        require(not same_file(log, source), 'Dziennik błędów koliduje z filmem źródłowym.')
        # Każdy identyczny stem kończyłby się identyczną nazwą wyniku.
        key = os.path.normcase(source.stem)
        require(key not in seen, f'Powtarza się nazwa filmu „{source.stem}”. '
                'Zmień nazwę jednego pliku lub przetwórz je osobno.')
        seen[key] = source
    for entry,source in zip(entries,sources):
        current=entry_settings(settings,entry)
        validate_settings_values(current)
        validate_ts_source(source,current.get('TS_REPAIR_JSON',''))
        suffix=output_suffix(current)
        variants={suffix,suffix.replace('_2pass_','_ABR_1pass_')}
        for ending in variants:
            target = out/(source.stem+ending+'.'+current['OUTPUT_EXTENSION'])
            require(not any(same_file(target, src) for src in sources+protected), 'Wynik koliduje z wejściem, aplikacją lub programem FFmpeg/ffprobe.')
            require(not same_file(target, log), 'Wynik koliduje z dziennikiem.')
            if target.exists() and settings['OVERWRITE']:
                require(target.is_file() and not target.is_symlink(), 'Wynik nie jest zwykłym plikiem.')
    return out


class EventWriter(io.TextIOBase):
    def __init__(self, level='info'):
        self.pending = ''
        self.level = level
    def write(self, value):
        self.pending += value
        while '\n' in self.pending:
            line, self.pending = self.pending.split('\n',1)
            if line:
                engine_event('log', text=line, level=self.level)
        return len(value)
    def flush(self):
        if self.pending:
            engine_event('log', text=self.pending, level=self.level)
            self.pending = ''


def worker_main(config_path,event_file=False):
    global _emit_callback, _CANCEL_PATH, _TOOL_PATHS, _TOOL_DIRS, _ENTRY_SETTINGS
    raw_out,raw_err = sys.stdout,sys.stderr
    old_callback=_emit_callback
    sink=None
    if event_file:
        sink=Path(config_path).with_name('zdarzenia.jsonl').open('w',encoding='utf-8',buffering=1)
    output=sink if sink is not None else raw_out
    if output is None:
        sink=open(os.devnull,'w',encoding='utf-8')
        output=sink
    send_lock=threading.Lock()
    def send(event):
        with send_lock:
            output.write(json.dumps(event, ensure_ascii=True)+'\n')
            output.flush()
    _emit_callback = send
    sys.stdout, sys.stderr = EventWriter(), EventWriter('error')
    try:
        config = json.loads(Path(config_path).read_text(encoding='utf-8'))
        settings = copy.deepcopy(DEFAULTS);settings.update(config['settings'])
        if settings.get('VIDEO_ENCODER')=='Auto (Intel QSV / CPU)':settings['VIDEO_ENCODER']=ENCODER_AUTO
        entries=config['entries']
        _ENTRY_SETTINGS={}
        for index,entry in enumerate(entries):
            current=entry_settings(settings,entry)
            current['VIDEO_FILTER']=effective_video_filter(current)
            _ENTRY_SETTINGS[index]={key:current[key] for key in SETTINGS_KEYS}
        settings['VIDEO_FILTER']=effective_video_filter(settings)
        for key in SETTINGS_KEYS:
            globals()[key] = settings.get(key, DEFAULTS[key])
        _CANCEL_PATH = config['cancel_path']
        _TOOL_PATHS = {name:settings.get(key,'') for name,key in [('ffmpeg','FFMPEG_PATH'),('ffprobe','FFPROBE_PATH')]}
        _TOOL_DIRS = [str(Path(e['path']).parent) for e in config['entries']]
        _TOOL_DIRS += [str(Path(p).parent) for p in _TOOL_PATHS.values() if p]
        # Używaj tych samych pełnych ścieżek przez całe zadanie. Żaden film
        # nie jest kodowany przed sprawdzeniem FFmpeg ORAZ FFprobe.
        paths={}
        missing=[]
        for name,key in (('ffmpeg','FFMPEG_PATH'),('ffprobe','FFPROBE_PATH')):
            try:
                paths[name]=executable(name)
                settings[key]=paths[name]
            except (OSError,ValueError) as exc:
                missing.append(str(exc))
        require(not missing,'Nie można rozpocząć konwersji:\n'+'\n'.join(missing))
        _TOOL_PATHS=dict(paths)
        validate_tool_programs(paths)
        # Lista robocza zawsze zawiera ścieżki bezwzględne.
        list_path = Path(config_path).with_name('kolejka.txt')
        list_path.write_text('\n'.join(serialise_entry(e) for e in config['entries'])+'\n', encoding='utf-8')
        preflight(config['entries'], settings)
        code = engine_main([str(list_path), str(Path(settings['OUTPUT_DIR']).expanduser().absolute())])
        engine_event('finished', code=code)
        return code
    except ConversionCancelled:
        engine_event('cancelled')
        return 130
    except Exception as exc:
        engine_event('fatal', message=str(exc), details=traceback.format_exc())
        return 2
    finally:
        sys.stdout.flush()
        sys.stderr.flush()
        sys.stdout, sys.stderr = raw_out,raw_err
        _emit_callback=old_callback
        if sink is not None:sink.close()


# ── Interfejs tkinter / ttk oraz natywne przeciąganie plików TkDnD. ──
BG = '#0b101c'
PANEL = '#121c2e'
FIELD = '#0e1728'
BORDER = '#283850'
FG = '#e8eef9'
MUTED = '#91a2bd'
ACCENT = '#5ee0c8'
BLUE = '#93a6ff'
ORANGE = '#eabc78'
RED = '#ff91ac'
GREEN = '#76debd'
# Motywy interfejsu są oddzielone od ustawień FFmpeg.
THEME_FIELDS = (
    ('BG','Tło okna'),('PANEL','Tło paneli'),('FIELD','Pola edycji'),
    ('FG','Tekst główny'),('MUTED','Opisy i tekst pomocniczy'),('BORDER','Ramki i obramowania'),
    ('ACCENT','Kolor przewodni / przycisk Start'),('BLUE','Drugi kolor / postęp kolejki'),
    ('GREEN','Status: gotowe'),('ORANGE','Status: ostrzeżenie'),('RED','Status: błąd'),
)
DARK_PALETTE = {key: globals()[key] for key,_ in THEME_FIELDS}
LIGHT_PALETTE = dict(zip(DARK_PALETTE, (
    '#edf2f8','#ffffff','#f4f7fc','#17263c','#52657d','#cbd6e5',
    '#087f8c','#5b5fd6','#187850','#9c5b06','#bd3154',
)))
THEME_NAMES = {'dark':'Ciemny','light':'Jasny','custom':'Własny'}


def color_rgb(value):
    return tuple(int(value[i:i+2],16) for i in (1,3,5))


def color_hex(values):
    return '#'+''.join(f'{max(0,min(255,round(v))):02x}' for v in values)


def mix_color(first,second,weight):
    return color_hex(a+(b-a)*weight for a,b in zip(color_rgb(first),color_rgb(second)))


def color_luminance(value):
    channels=[v/255 for v in color_rgb(value)]
    channels=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in channels]
    return sum(a*b for a,b in zip(channels,(.2126,.7152,.0722)))


def ink_on(value):
    # Zawsze dobierz czytelny kolor napisów i ikon na przycisku Start.
    return '#ffffff' if color_luminance(value)<.179 else '#101828'


def normalize_palette(raw):
    raw=raw if isinstance(raw,dict) else {}
    return {key:(raw[key].lower() if isinstance(raw.get(key),str) and
                 re.fullmatch(r'#[0-9a-fA-F]{6}',raw[key]) else value)
            for key,value in DARK_PALETTE.items()}


def appearance_data(raw):
    raw=raw if isinstance(raw,dict) else {}
    mode=raw.get('mode')
    return {'mode':mode if isinstance(mode,str) and mode in THEME_NAMES else 'dark',
            'colors':normalize_palette(raw.get('colors'))}


def palette_colors(base):
    colors=dict(base)
    if base==DARK_PALETTE:
        # Zachowaj dokładnie kolory wcześniejszej wersji w trybie ciemnym.
        colors.update({
            'SHADOW_FAR':'#060b13','SHADOW_MID':'#080e19','SHADOW_NEAR':'#0d1421',
            'TOOLTIP':'#23324a','POPUP_SELECTED':'#435b89','FIELD_LABEL':'#c2cee2',
            'HOVER':'#344463','DISABLED_FG':'#66758e','PRIMARY_INK':'#072e2a',
            'PRIMARY_HOVER':'#86ead9','PRIMARY_DISABLED':'#2e4a48','PRIMARY_DISABLED_FG':'#90aaa6',
            'DANGER_BG':'#4f2b3b','DANGER_FG':'#ffb6c0','DANGER_HOVER':'#71364a',
            'DISABLED_BG':'#1c2433','CHECK_INK':'#09261f','RADIO_EDGE':'#a5b4ce',
            'MODE_DISABLED':'#223b39','MODE_HOVER':'#28514d','MODE_SELECTED':'#1d3d3c',
            'FIELD_HOVER':'#2c3950','TAB_HOVER':'#26334a','SELECT_BG':'#28445b',
            'SELECT_FG':'#f2f7ff','TREE_BG':'#111c2e','TREE_ALT':'#162237',
            'HEADING_BG':'#1c2b43','HEADING_FG':'#9fb1ce','ENTRY_BORDER':'#2a3b57',
            'FOCUS_BORDER':'#5bbaad','SCROLL_DISABLED':'#1c2b40','SCROLL_PRESSED':'#617b9c',
            'SCROLL_HOVER':'#435b7c','SCROLL_ARROW_DISABLED':'#415169','OFF_FG':'#687b98',
            'LOG_BG':'#0d121b','CHECK_EDGE':'#7184a4',
        })
    else:
        p,f,b,a,m=(base[k] for k in ('PANEL','FG','BG','ACCENT','MUTED'))
        blend=lambda target,w:mix_color(p,target,w)
        colors.update({
            'SHADOW_FAR':mix_color(b,'#000000',.08),'SHADOW_MID':mix_color(b,'#000000',.05),
            'SHADOW_NEAR':mix_color(b,'#000000',.02),'TOOLTIP':blend(f,.08),
            'POPUP_SELECTED':blend(a,.23),'FIELD_LABEL':f,'HOVER':blend(a,.12),
            'DISABLED_FG':blend(m,.7),'PRIMARY_INK':ink_on(a),'PRIMARY_HOVER':mix_color(a,'#ffffff',.16),
            'PRIMARY_DISABLED':blend(a,.18),'PRIMARY_DISABLED_FG':m,
            'DANGER_BG':blend(base['RED'],.11),'DANGER_FG':base['RED'],'DANGER_HOVER':blend(base['RED'],.2),
            'DISABLED_BG':mix_color(base['FIELD'],b,.45),'CHECK_INK':ink_on(a),'RADIO_EDGE':m,
            'MODE_DISABLED':blend(a,.12),'MODE_HOVER':blend(a,.23),'MODE_SELECTED':blend(a,.15),
            'FIELD_HOVER':blend(a,.1),'TAB_HOVER':blend(a,.1),'SELECT_BG':blend(a,.21),
            'SELECT_FG':f,'TREE_BG':p,'TREE_ALT':blend(f,.035),'HEADING_BG':blend(f,.055),
            'HEADING_FG':m,'ENTRY_BORDER':base['BORDER'],'FOCUS_BORDER':a,
            'SCROLL_DISABLED':blend(f,.09),'SCROLL_PRESSED':blend(m,.6),'SCROLL_HOVER':blend(m,.35),
            'SCROLL_ARROW_DISABLED':blend(m,.5),'OFF_FG':blend(m,.8),'LOG_BG':base['FIELD'],
            'CHECK_EDGE':base['BORDER'],
        })
    colors['PREVIEW_BG']='#06090f'
    colors['PREVIEW_EDGE']='#10141e'
    colors['DELOGO_EDGE']='#ffba69' if base==DARK_PALETTE else base['ORANGE']
    return colors


UI_COLORS=palette_colors(DARK_PALETTE)


def use_palette(base):
    global UI_COLORS
    UI_COLORS=palette_colors(base)
    globals().update(base)


def themed(widget,**roles):
    """Zapisz znaczenie koloru, aby kolejne zmiany nie zależały od starego RGB."""
    bindings=getattr(widget,'_ui_colors',{})
    bindings.update(roles)
    widget._ui_colors=bindings
    widget.configure(**{option:UI_COLORS[role] for option,role in roles.items()})
    return widget


def themed_tag(widget,tag,**roles):
    tags=getattr(widget,'_ui_tags',{})
    tags.setdefault(tag,{}).update(roles)
    widget._ui_tags=tags
    widget.tag_configure(tag,**{option:UI_COLORS[role] for option,role in roles.items()})


def decode_ui_png(encoded):
    """Odczyt własnych, osadzonych PNG RGBA8. Wyłącznie biblioteka standardowa."""
    import base64,struct,zlib
    raw=base64.b64decode(encoded)
    pos=8;parts=[]
    while pos<len(raw):
        size=struct.unpack('>I',raw[pos:pos+4])[0]
        kind=raw[pos+4:pos+8];data=raw[pos+8:pos+8+size];pos+=size+12
        if kind==b'IHDR':
            width,height,depth,mode,_,_,interlace=struct.unpack('>IIBBBBB',data)
            if (depth,mode,interlace)!=(8,6,0):raise ValueError('Nieobsługiwany zasób interfejsu.')
        elif kind==b'IDAT':parts.append(data)
    stream=zlib.decompress(b''.join(parts));stride=width*4
    previous=bytearray(stride);pixels=bytearray();pos=0
    for _ in range(height):
        kind=stream[pos];row=bytearray(stream[pos+1:pos+1+stride]);pos+=stride+1
        for x in range(stride):
            a=row[x-4] if x>=4 else 0;b=previous[x];c=previous[x-4] if x>=4 else 0
            if kind==1:predict=a
            elif kind==2:predict=b
            elif kind==3:predict=(a+b)//2
            elif kind==4:
                p=a+b-c;da,db,dc=abs(p-a),abs(p-b),abs(p-c)
                predict=a if da<=db and da<=dc else b if db<=dc else c
            elif kind==0:continue
            else:raise ValueError('Nieprawidłowy filtr PNG interfejsu.')
            row[x]=(row[x]+predict)&255
        pixels.extend(row);previous=row
    return width,height,bytes(pixels)


def encode_ui_png(width,height,pixels):
    import struct,zlib
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    stride=width*4
    rows=b''.join(b'\0'+pixels[y*stride:(y+1)*stride] for y in range(height))
    return (b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',width,height,8,6,0,0,0))+
            chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))


UI_SURFACES = {
    'button':('#21304a','#19253b','#324361'),
    'button_hover':('#2d4261','#233551','#526b91'),
    'button_pressed':('#152239','#182a43','#6092bb'),
    'button_disabled':('#151e2e','#121b2a','#202b40'),
    'button_focus':('#243750','#1c2c44','#5edfc8'),
    'primary':('#83efda','#4fcbb6','#96f6e5'),
    'primary_hover':('#a0f8e5','#65dbc6','#b2ffef'),
    'primary_pressed':('#4cb8aa','#3c9e94','#83e4d0'),
    'primary_disabled':('#28413e','#213734','#38544f'),
    'danger':('#442435','#341d2b','#673348'),
    'danger_hover':('#663248','#482337','#a5526f'),
    'nav':('#19263d','#142036','#2a3955'),
    'nav_hover':('#263952','#1c2f49','#4c678a'),
    'nav_selected':('#23483f','#1a3936','#4a9f8f'),
    'nav_focus':('#263e50','#1b3046','#7cace2'),
}


def surface_palette(name,colors):
    p,a,f,b=(colors[k] for k in ('PANEL','ACCENT','FG','BORDER'))
    if name.startswith('primary'):
        if name.endswith('disabled'):a=mix_color(p,a,.22)
        elif name.endswith('pressed'):a=mix_color(a,'#000000',.12)
        elif name.endswith('hover'):a=mix_color(a,'#ffffff',.15)
        return mix_color(a,'#ffffff',.14),a,mix_color(a,'#ffffff',.27)
    if name=='nav_selected':
        return mix_color(p,a,.2),mix_color(p,a,.12),mix_color(p,a,.7)
    target=colors['RED'] if name.startswith('danger') else a
    weight=.16 if name.endswith(('hover','focus')) else .08 if name.startswith('danger') else .03
    if name.endswith('pressed'):weight=.24
    if name.endswith('disabled'):weight=0
    base=mix_color(p,target,weight)
    border=mix_color(p,target,.55) if name.endswith(('hover','focus','pressed')) else b
    return mix_color(base,f,.025),mix_color(base,colors['BG'],.16),border


def render_ui_asset(name,source,colors):
    width,height,raw=source
    if name.startswith('icon_'):
        role={'light':'FG','muted':'MUTED','accent':'ACCENT','ink':'PRIMARY_INK'}[name.rsplit('_',1)[1]]
        target=color_rgb(colors[role]);transform=lambda rgb:target
    elif name in UI_SURFACES:
        oldtop,oldbottom,oldedge=map(color_rgb,UI_SURFACES[name])
        top,bottom,edge=map(color_rgb,surface_palette(name,colors))
        direction=tuple(b-a for a,b in zip(oldtop,oldbottom))
        length=sum(v*v for v in direction)
        def transform(rgb):
            if max(rgb)<30:return rgb  # Przezroczysty cień zachowuje swoją alfę.
            ratio=max(0,min(1,sum((v-a)*d for v,a,d in zip(rgb,oldtop,direction))/length))
            distance=sum((v-(a+d*ratio))**2 for v,a,d in zip(rgb,oldtop,direction))
            if sum((v-a)**2 for v,a in zip(rgb,oldedge))<distance:return edge
            return tuple(round(a+(b-a)*ratio) for a,b in zip(top,bottom))
    elif name.startswith('checkbox_'):
        checked=name.endswith('_on')
        anchors=(('#60dfc7',colors['ACCENT']),('#80efdb',mix_color(colors['ACCENT'],'#ffffff',.2)),
                 ('#0b3430',colors['PRIMARY_INK'])) if checked else (
                 ('#0d1729',colors['FIELD']),('#526580',colors['RADIO_EDGE']))
        pairs=[(color_rgb(a),color_rgb(b)) for a,b in anchors]
        transform=lambda rgb:min(pairs,key=lambda pair:sum((a-b)**2 for a,b in zip(rgb,pair[0])))[1]
    elif name in ('track','progress','queue_progress'):
        target=color_rgb(colors['SCROLL_DISABLED' if name=='track' else 'ACCENT' if name=='progress' else 'BLUE'])
        transform=lambda rgb:target
    else:
        return encode_ui_png(width,height,raw)
    result=bytearray(raw);cache={}
    for pos in range(0,len(result),4):
        if result[pos+3]:
            rgb=tuple(raw[pos:pos+3])
            if rgb not in cache:cache[rgb]=bytes(transform(rgb))
            result[pos:pos+3]=cache[rgb]
    return encode_ui_png(width,height,result)


PRESETS = 'ultrafast superfast veryfast faster fast medium slow slower veryslow placebo'.split()
VIDEO_EXTENSIONS = {'.mp4','.mkv','.avi','.mov','.ts','.mts','.m2ts','.wmv','.webm','.m4v','.mpg','.mpeg','.vob','.flv','.3gp'}
STATUS_LABELS = {'waiting':'Oczekuje','analysis':'Analiza','encoding':'Kodowanie',
                 'verify':'Weryfikacja','done':'Gotowe','skipped':'Pominięty',
                 'review':'Do sprawdzenia A/V','error':'Błąd','cancelled':'Przerwano'}


def user_config_path():
    if os.name == 'nt':
        root = Path(os.environ.get('APPDATA', str(Path.home())))
    else:
        root = Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config')))
    return root/'KonwerterWideo'/'ustawienia.json'


def atomic_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.konwerter-', dir=path.parent)
    try:
        with os.fdopen(fd,'w',encoding='utf-8') as stream:
            json.dump(data,stream,ensure_ascii=False,indent=2)
        os.replace(temporary,path)
    finally:
        Path(temporary).unlink(missing_ok=True)


# Instrukcja jest częścią programu — pozostaje dostępna również w EXE / AppImage.
# Pełny dokument HTML UTF-8, skompresowany zlib i zakodowany Base64.
_HELP_HTML_ZLIB_BASE64 = (
    'eNrNvVmTG9eZKPjOX3FcHF9W2QAKay0okj1cJEuWKLJZlOiWr0M3gUxUZWFJdC4FAWxGOBTWeOZxpm/cCY3v3Mf7PqGIWRyOeWiR'
    'f0S/5H7b2TITVUXZ9EyrzQKQmSfP+c63b+fuzx4/ffTin559oM7z+ez+rbv4R82Cxdm9neVsR4VBHjTz82ge3dsJg3S6g7dEQXj/'
    'llJ351EeqPF5kGZRfm/n8xcfNo927IVFgA9dxtFqmaT5jhonizxawI2rOMzP74XRZTyOmvSloeJFnMfBrJmNg1l0r1MZZpzMkhSu'
    '4kycoXBKahafneeVJ8IoG6fxMo+ThfPAs3QTXaSbdQb3xYssT4vp+CJQySh7+01xFqtPksUqSvMoDdTLOIySoZoms+hiGqhJPJv/'
    '8P2qgR/ydK0+/HC+jM4acB2fyC6ChlqmP3w/msYNlQa45LWK8WqeJrNALZNlGqwWyds/jWO1Wi/iKQzW4lnncT6L7n9cM51/sRPi'
    '+dzd55vxsSxf8yel9n+hHgVvv4HR3/xRhZsYPsMok8ksXkRDNYo2ahSPZnGSR1OY1HgzBqjAx2UyimGpi/X4XG3UxwCjdBHlRUv9'
    'Yp+GHaZJkqtX9FmpCaylOQnm8Ww95JsbqoibWbDImlmUxpOGagbL5SxqZgDfaN5QD+H90yfB+JS+fwjPN9TOaXSWROrzj3ca6kEK'
    'e95QdoQT91XZegGYl8XZUC1guvpasxmMx7CZQ3X74HB0OJmULzTTs9FQddq9Rueo1+gOBpUbuvDsoBNG4371Ej991Gl0u91G5/jA'
    '3hECVUQpPDqZjA4PndemQRgXWXN2NlTd7vLryoV5CNMZ1FzI5nCh417IzoMwWQ1VW3UOll+rfh/+gQkFu+0G/tfqHO45N48BtWaj'
    'AOZE93R6x43OAS77qNHq6jtf079I17+tUPPvzOa6BDZUeNG+ZwQLu90eddqdwHl5kU6CMdx7u9PpBN2jyhWCcmfQ7fT61Ws9vDbq'
    'Bj1nWzNAcFrM7fYYnuvZK3n0NW53FEx6k7H/czNLJngtGI/CsGuvzYs8ArDfPmofDwLnJaMkDSMDsKN2o9s+bHT7CNrOYK98X3OU'
    'InPRt/f7iBF8e/fIufs8SoFVILUFafMMdxdwabfT7YbAIm53DnvHgyPV/jl8POpO+keqf4if271RHza63f65++JgscAJVgbrtHEw'
    'nojFbZh3e7DHP1ukbbTaB3vOoOMkjGgb6b6DRqff6MJNAxebJsm4AFK7fTgajzRRbcEd5rjbkIeulrBn0p8cultnsWdC/1ePPZOD'
    'yXHdtR4jQ9cb0WBPNIYrQQV7OuPuuN+tx57+0SA8PKhiz8HBYXh8uAV7Bt0GQLzTvRHu9A8bcFOjc3gIqDO4MeqE4yiaTAh1ou6k'
    'PRmr/hF8DgeTgyj8KajThzn0AIU7XcCRQ405yDgO4cqgA78OBrWowxAfVRGm0x2Mg04Ne+4cHoxGB/XsuQsYDJQH9FDLndtHh9HB'
    'aCt3Bqgf4PM1zDno98edg1qOegTMdNDWHLV/0DiCQWDpBAgX4X+hXqlR8jXg1CZewNL1hiZfnzgkATcxB26OovPgMk7g9dkcJOb5'
    'ib6wDMIQRmjmyXKoeigb5PlREq7h+XmQnsULmNyJGgXj6VmaFAvAu8sg3UXC2Tth0tK/IMrCbywd400kYoU2HBCJ0a3TOjxROUj1'
    'LEblZ+iMrAD1sgYNSR/NbIo8TxaohS0LkPf0giF8A9yMc/8muDou0gzntExiVAL09QAv8WxLTw4JU5qXcQZKSAS3JUXOmkkPNiNL'
    'ZnEoC6QbYYVyQxNUGNAth6pvITccZtEsGuPScJccqNGu8jgW0/Yard6efrYVj+kpUjoBUsc4rIEbfQvjbDkL1rgGmsFoloynAPJZ'
    '9LWoIQrUtGQKkwc4pPCWR7hm/WtTD906OkFNceY/1MQxxwEgA83Z+/kiQUyQ3y9B54tBF24GwE3h53kchrPIW0crmztLOfCWcmDh'
    'xffOzuy93b57b9eBbSubxkuczBTuXiaCQMEItggY4glicRN4Djwwi4BvIkGdbJrxIgTgwO/tE8H3YQdQnejtxNkgd2v2ThhVLKYL'
    'jbFmBKPVzYoRCeZG9OStEhRPIPVohlRp9vAsjQGW+C+Qzhx+yyPgZ7NivgC+1T0C2gHALubB16Beqc4kBUSB75aS2u3LczsLFjAu'
    'ZGD74vF0TYBpn8hj/JT9EsK3BPZzMktWzfUwKPKkChUZ3IKBny6RB1/cM2DuITNDvFVdhIXRB5sucM2ve8wVlgFirVnWCH4LHaAh'
    'pp8Q1jVjAFo2xO0CKj8DrMVtNS9H6OE2qe4h/ErSFDTqJA0INIz17juaQnz6RbQ58AnkufcixtI+LkiASJ9F9FqQbCV34OUOfCvC'
    'sG+FYc3TneO9mmtdfbW7V8FU5MAuvDWCkwBh4dNWeo88Zb59tFcCEZquDoiY+Vh230FI09cVQ+bwuA2kmAPYmrCvY9yWZquPM3JF'
    'QgeU1dKLsmJ01Xs6pTWRPrTHm0xINEnS+bBYLqN0HGRReQ6d1kFpokfAHFjYkSwcuNQNqN+M1tEoTVZIXIJeIK9BOshD8A2+d/Wg'
    'dpKVFx9pXKybZnlGNUv0ZrUILssIi2TQL88e70PxV0sENyasEl51HFrDL7x+d8pGg91zwdIrgf5g0C5hQ29w4ugHrc4gUxGCp7qm'
    '356D3IkWv3Og4BG2vXN4jjzOqACuvuIQ4zaqIwWsOmgrADl/GZVGNQR2/bidnkeH8QK0CVI62sofS78bXttcFPPSGwU3HCAbVIQb'
    '4gD+wkOg8oyHeTAqZsBv4HtWxs4WIg4KGGZx3U4tHulFb5lLecb0YBYtSWUlFtnWmISUtk2ECF2R8GirrituQYouUde1+mkPR0F+'
    '70j4ozqe7L5D7J8Kvzyo0wrYdNmrzoE/ocsR3npDMXXk84nedl40SkCnnQ8PtrDwymyWohw7WOCT1sFgG4VqRlYddDpy5a+nd1pk'
    'Ie2UhmONUJZrtoM36CftyKDKVqtE7Dr/Sup9ax7EKNjtZC2atNV4FsyXu4jrDdW/XDXUIeDanjp0jCEaANTIBTEQUMf0mtt4rxUB'
    'pDrpZwC5WRsT2B/irl+HHRcFaGyTdVP8wUOkTIB1lK+iaMGc2FUqx2kxH2U3VY7a9UKzjmto8T2oiO9WZ1CdAPxt1rJCB7+MIkym'
    '0U0nfey8zBh4VyLR3jYEr+q07K3ZM2pcp17IveumlabvKAx9eoGjdqH7tFP2obZRQ7xqVw7arnw0ioRqdfpZQxYgRjT+Yj+erM5h'
    '5rSXEQjKVRosS9A1YtKqJ/QJTZN/2m0COPZqiM9957CWokt72CIfHGncja3eO3MzenvL2rkr5q8fwb5uGyezXC9NXBMqjWDpgNjG'
    'RBqyyvGTOBlZIhU8xFdam0n4EVBZo99ChjQgoPtKXq3FaExFtBTB6kFCRSTsarEueN7r9nw8FHKgL3seJIajCHCAqZqRe2fnpGp4'
    'szXYPEYOQ0Z4Fy0/bSkdtR1Tib7c2FbqHFSEQfvnPgnhf9ZpVqe7dQd7Db6vg2DdfiO+TZxGzegSLmS+NokQAWgv17UIYhwNwiOy'
    'aDbRvECPYM2IEhJepy5o7EATrVPlU8fH72SB3kw37ezVKh0lUexpLiAvbm6D9SxvP+9YZY7coLBXh1Xzqcn2k50BEwuqf0As3QFS'
    'Sx+pxVd62keVWXrkvrQvR81Li/fBcftGBk3VnD3yUSYPziryDv9pIgMeEhc2AtoxQolbVAcCYCzeDYEOHQQ69BHoBtjS3atFthIC'
    'HWDApn/EJs31MOvUaBreUi/jrAhm1xDaT5TM+kX8DtjtRUg0KWbPgetF6vTelbJ8BeKoBlbHjW6vgX79w07JDYPhWdUrKwTd3l6D'
    'TUMgCyIOuorRNf2/FoxkiS5NchAMu70wOtsrrxZNlTIyIpIgFteAUMMBJ9bVRr6JN5B1UgKLN632sZ1AiLH6eunLkD+0cuKwwuKI'
    '8VtA3j7oH46Pj9zBh5M4zfLm+Dyehb7r/XYUHXePu3Az3bfIz/mu3e7eK++2o1F0MCnf1PNvOmyH/VFHWwYw+6bP0a/VwT2nSf/d'
    'wHng+CHo3ePzaDw1uEvYqtlQLebeHnTDwWhcwUk3NtutkDzOskqI1YkMg0kuXhamuDs//ud/veMSvmWpt486k4MwPNnix+9pL75n'
    'iOGbEG/situAFy7SlNbVOW43up2BxMQr6oTnWDCjt7LzJM3NO/qDnyPq2MvzCB6evxKshavuAHlMPlJh5LQEMgzLhlTPQgJ4yCAM'
    'HDAhh63R1V0j9xEYUcksyBrzZJHQXf46JkmSi71qJAoZIDfB08MyVJZpcpZGGYoxCjV1NMyRv9Wrxl6o5Mpt6RztbXlbSdZ5zMLu'
    'O+HA1S8te9mPycl++6A7GkzGDSSKcDQpzwJeaaWCw5y6Ve5UEom3B+PwcNw/uS6WIPvf6fU6vaDsEzIBMkzRCgsdUhRNpctuwp4r'
    '3NGLoUi737rJpHdkeZDmzJAOr3PKXGU4l2B+uG3S/E3bX4RApFgzaHsOaHuHV9vg2wB5pT5roiN1Cm2zu1c/aQx9kkuvHNDY4nzi'
    'jetvg4GjZPLOtW/oK9+mWmaA0ONz0iHr5Dk9+84uJiecQSG7kppaevckjmY3js11fCu0f+T7RvTbgLU4Luh++wb46aNLr87GNihb'
    'FzWyvhTfedLNahcs6QKrOD+PrTuqeaUT3IWXzmJwJukGPo2XXGchEKlUkc6Rf65ncwsTqc5gOCQ6Ok9mYSUwUg428cNjmGte9TBv'
    '8ylqkum2r/I7ZZwr0RwHaajDOY1WQGED4P7R7NoYjzNArb1Q8qygsdhroa2IzGav5Grvtv92DJEvmuzLkq6PZm634vvD3CtJznFN'
    'QS+kJwtGTZ52rkr7x8utXL+0XC/Gk0fL5igIz6IaLo1uKM2lBzdhyVt9B4IXx+12bej4yojVza3Wfm0g/K8IvPf3tl7jlLTy/kzj'
    '8dTRwDhGfFX4t+IhOdwS9ynp01ucG+dd169RdpogjjS67DRBt5i/OUe9msD9QdXT0aus2sscY/X3sF2DvXTfsgSd3naHS/3zQ9CA'
    'rcnn43a7/hmW643WAvRj8yUrRsQ/9HeH/1hFYIvg13zuaMsLMUNRXscf3cHxl9oIKuolFUYjyY579ZbAzqMgGwM2B+oR3LfTKOKm'
    'MQ4cM8E16Q/eVbz6wbjW0XE0L3H3dB7MbEIR6Q7BYr06j1LDszmieLMg3lVOowMbyEOd6vBdA4yMKFrXqGieh1doErg9V0k1NCDH'
    'RZ7VseejqmKlfZ8UxEbRUBnp3Vx+x++6r8dlJ3Pbj7pekdtxFYhM3gJif9nF60TrD0w+Hs+K+EY5+/IKwtDxeX9RnJPD/7Sv1qsP'
    'B9cxHlxCaxWkCw70OxP1VD9O9C2tnP5tzoJRNLsuranMzMtC4SoBUs9FfK7ohm+9JflzvGpJkyjIC7DPmyj6KwlItbGpNFrCQ7vd'
    'hhek2rPJRRozDmmrDPILW64P3tPN1yd6VBSB/jV0XX77ee8dotWOODu8Js+jW2dLVqSup6HZGelc4SvNDrm9nBbSGjgT3Yb32+xO'
    'DuA3s+ifi2gxZuFVUMwMUCICg1IuwAAgmqkIjPVIY+yVNruSv+YG/ctvm8XOC+PFOI3mZMXql97Y8eE5+bsSh78SLWrcEtfgXWnz'
    'bwTog8EVax9WA7ICi119194NtOjrVPey7t913Mrdnh+l6tSKzZ+aD9e9MvMBTQbjoosXsU270k6xvpGfpQDd1bpbrbrb9XJPZnA9'
    's/mfLKE6DsV3OjZueY0o0aMRMsvjB276mpF/NY8Mh/DEtGKyV71Zy9jLNvcCLq4OeFSv+LxLfPAGGZRHXlILK47lCOBVvMxVmo30'
    '3WZol0z+Hpr8aPB3rcHPyemSWnhDrXGb1lFjsLsqHE99S47gVb461zQ6rAzoFYv0HRLt925gnlsav9b2uNKjegM86W6LJHe6lUXx'
    'BpPparHFi9K495UE2xVMtpynXTvazaxJinT9rXSf9lbdh1+De3aV9lESa8dVleOd0+HeTZnqlILlynOBO4vYrrA4SirRjvO8iWIZ'
    'hnXAYY9SqoS1Y6/MKv4b5F/2q8bb9UmV/nKatTUtevtqprUtUwL3ENe7RQ2sTfffMtbtRYL6WzHzTFZ6oprV62BIGGTn0c0Sq91I'
    'VW+gVfeSP3LwUzC2Zg03UI/d242Px7fNHBQ7qlUiaoZyfFoDMXO3+OQRGzzDmHG3d7Xl7fvm/3uMRQdq18lK7gwog/mVU3T2qp4z'
    'dTEIozy29JrSb17dKMMQmddrP4tGYuLdNmDy661TPO5XZ+gB/rWuZntl3PnA4/J4rEUcRdQN2+mLK/2kKlmP6inK+Ke+5qGcAjgJ'
    'YledO6+5NumVtWOMDH3tlJC9qo9qvnZKqF75CPHaFj298nIAXnvFRw1TS9EwyfmvXEp9bao0XlUA0a/NKHjt1HWYdZkXY/46DlYC'
    '1mvKh9e3G7/CAB+7OfIgCmzHkINDjSGcR/9Kp3h08S2cdl5auySWvyonXlw5KZiLG5S090sCWukdnC74yo/3vrbJea9cmUTU4caA'
    '3auImK9LoZxX2jB97YRiXm3R72o0Kd/kee15oT2wtF/7PpyGo9NsB9RrnU6NWRklwPAVPVdXJ2i/9iJ0r3x+z+hfAkPpFlmLiXaX'
    'rx8618kaflW2ogQFSiBz8fyV7woYGNpj0vB9dC69lsBQS+LdKqYv02gSpRkIDcCNKGzOE4lZ4te9V+oXjV+IqQ8fdFJVuZofsfVn'
    '8Rx7+YCp78Sxm2EhIr+dOTcEi3geXHFdmVkuA4oB0vQf9E+M3/ZgPgfgzOcl6bNM44Xtw1My1TzG7r1N7sf0/caW/i/bqwNe+V09'
    'uKkHdfPAlh0ntoWH/7XZhR+OJsFkfOL267gdhZP+JDiRbhy3O4fdg97RiduF43av3z8+aJ/o7hu3B4OD8VH3xHTdwGYY/Wh8Um6w'
    'cTsYjA7Ghyem88TtzmAwOg5PvI4T3U7juNPoDOx9ONX20UE0GJ+UGkwcNTqdduMY3y19JW4fHfaxwF36dWzpsIEtMvqTCfztTQ4n'
    'YLyZnhy3o2hyQDDR/TR0mxLToQIx3OyZ6UBhr9VtrQQDPfLJSw6v/pGXOQW75YykE6SOuuN+2/kdNNjRNM6bhHnsf28GIarvw+hr'
    'kAQnWy+YuV2rezRE9jRc5tPQJolRvj0WYKfoS0lkg7aK7JUVdFauvKrmao7D8Dg6cAWUdX5TKQNlom2XbFUZcZ1wE6ZTJ/bOOw5P'
    '63Ucu5UcKUY4ypYxtWyRjSw2a2QjR4LaJYvSk2YkRbYxlVEaBWBvLnALh8FlApBBXlayMpwkZhfcQr81mYR+xOH4SuE66NcK8N6R'
    'ow9uFf69ikWELzvvuuKEHvbk9yvJ2XytPf5WnJES4jDkV1dDqAJ/fhmhvLeBTryQfyDkkkYtVT2U8QiNHT/hmriOSzReNs/Sj5VX'
    'cMvVWgACB6QbGo+Dp9A6Fto2gjUNdu7uS+u6u/vcS/AubvL9uzK3+3fPu/dfUk891W0dtDpt9ePv/6PaRKvFm+/ydANs8vT5C7VS'
    'T571VayefPIFjNO9f3d5/0vnluUsnsZ04ybYLILxBtnrSiXTRRypx2//vIrffIfN8BbBMs7WKnvzrQqTt9+8+Xa8AWDAZ7Vao7oR'
    'nSX4ooZ68vQLNStG+L6Weom/7eNP+OCGxljhcxfBlJ7Evnoz+C7D59E0y5NVpObJ5Vco805w/p98oZbJJgHT6wJGgbm21Jd4/wZH'
    '+OH7FAT/Zj2Os2kczfWVGN42h0VctNRnPPZqVICMwJfHHpDmydu/LAJexps/qjTYRKBYrLLlD9/jzFYw8pvvxqBewMwyHoChoJJR'
    'oYBzbIILbFJ4d3+JwP0s2KwCbl1YqI3zpvVcoBjAhwR+Wc+Li0hNk7d/GMPz0zffqa+yNP9KJTAFBei2yNeTeBrkSYrrnUVv/7JW'
    'oPYmoYAc2xFin0S4EE0bCmRLsIIvf4D15WlEHRRxd2FshtnjBKQ07CruzmYeB7Bo3Pd8lcBcFKxttFjzxBvYHBH2HXsgRvNCUSJ0'
    'MFf49DKZx4BxmwAHg7/wwwq4p1rBrW//BHdcZBtEBmwEWVBPxRwnSitHMKnTPEjhFn5T7O7sJhifE4A1LJ9OF4n6YJohaRQXMNAM'
    'sAbnjH0fERywCYRUhUzfeRF8UOE6mxYt9QzWh3DH6ePT8JRuRxnLPFdr+AW3I4N1b8d/nti+pkBqL3l5pjDI1WSD/d5OnhbRDrvD'
    '7+20d6Twmj4SPd/bqZYalFLXd9TX89kiu7dznufL4f7+arVqrXqtJD3b74J6tQ/v3OGOlnez9XyUzABd7u3ETVzLjsJeog+Tr+GN'
    'GFfow//v3L+bwpQV/NbbUWv6VybYObIzxM8p3bMP0A/ycwWjPjlUvcvO0ZOO/O2po/P+vNmnP512037Dp/Z5PnWTY+1ly/TGcTqe'
    'RWoMP3c6O2q85r/pvZ1DdzLzLkZKmv3mtS8rFjd4U1fe1KU39b1ld7qqe9mdY0rwZfdJv3XcU/jPDDTFjsJ/5p1Oq9dV8q/+9Ql8'
    '7p53550D1T6X5zrHrfYhPdikWzqHrYMDddDq9e2P16xnniTbFmRm3G23+qCktAYPjtUxF5qqo9ZA9VoHin/pUKBJ7vrymleS6nrd'
    'O2HkL3rnne7lAXzsHH3UDwBs/G4wErqXzYH9QcEP550D9wcA8cB9QnXPm11vG2DUPo5/+NHB5knnCIHbal8HLRK+10x9PoCx1EAN'
    'PgWcOrxmwHgxSd4ZnzrtMkIBKjX7c8DfG6xhQgnR18G/pw5LAB7MEIqHJSh32j6YPxr4G/XF4XXokIFuChzzugn11eF5pz3vM/ar'
    'ziHQAn5hYLjAOmBgHRKsuqWrRwJJ5+pV+50my+sxFaBg0bONYDnv9IFeD86d3wVc1/EXVNyuQ7AjRSh22MR/vriW3kC9WF7DvAfE'
    'vAeWefcd5t1n5n0drLLgMroOVp1j1e1UUKRCyp0ZkM8ltrV1UevLivQAALe/6MPHbucS5EWnfXl0zSRBzQdrM5hdA48uwaNv4NF1'
    'xC3il4GH2RPkhH3VA4HVmx8CWg6ug9Y5VipcCy9Ydjc7QjHY7HS+GMyaR81e8wiXPgbmooBtdegfDzbzY0QP/O96eTZGA/OdOdBx'
    'mQEdXg5mPXUdimDG1HVLPkKy6T0hhsx/j/BvD34G3gZ/mVHjh6MbcLt5UmTRjbC/W4v9uPO424dVGX4drmEnhWvefERvPrJv7jl4'
    '1qvBsycg/o8cgmkjAX3kfYeZHZe4Ue9asRak+fUSAdW0c9DUDkXeDFT/iwMUd+3L5nWCLkjTZFVcx0znKMtAoWh2QPcDTUYd8L+l'
    'we+ionr/Fn4KsMFRBhqtaVIJEEyjyb2d22CrZOOd+9RyPnz7Z9TOTcv5+O5+QCOF8aUewfjLtApMtrkZn51mO6yTUxopACVaFM6g'
    '8qA7LfKYmyktE7BuwRb1Ryn1mCdrG+988y3eqsdEiGK5qDswBeQAfmgryO8UF56BGn8XEF+/VzR4giJADv6FkUoD368ZHj39O/cr'
    'PfC33Z4Vo526Pvr6Ce+1sgP0kaIQDkROwSbStqYLAGe33MghTDFNsJ2+msLf4u4+3HfFU/C2HUJL883eTHsnUAvBrl2hcbdjUISa'
    'QO34a5c+cTv32x1ZIVnE9KQ2lJ3F+u+Q4w22DtnVQz5lWAZyIEK8dUQ+H2HrgD094Id8jgIayuHZ7M234RVzlCMWtg7a14N+zr4C'
    'NOCNJbx1XLD+R1csfaAH/SQh/wpCk0942DoiJQptHfBAD4iegvxaQAKloi8luNg64KEe8Eu+dU2zvGJAQOutgx3ZwRD7Y3I+rdJg'
    'fOWY4kHZvt/HZr/pwAwY98MPEfCVIc9Tj0iyaOmTxVbaQ2TPp+hcQ2smnQfji6hEgiVswiM5ohq2lc3LbEvUJM248DgOPs8D/XzI'
    'HbYCBugvjW/2EjLCzCsevv3mzXchEgZCdhGPN4jO3nu81d3dB2CbLw6UdA7DFgbmNlb8CdNE3xPAHR2M2TTYoKMvKDO+5f2X2sUW'
    'sz8yyjYKHVwr9EhmUyCnHF1ad6ej8P6jPJ3d3cdP6pf8y1P5ii7JHOCJzkrU4RA4Wx45tY9cRBfsREN/Hjm4blXAB2BFZCJZjufH'
    'YCdDgQJ+ZjYtgrwGxDbktAXIHOHiYYzw3YbWnHYhlARoPS0w9x7QOfBEXtUpd3+/TiaapoGggyRh+ua78WYRTwn8SC7w2YxboRZX'
    'LeG8D2/WcIfkKmj5S98EXBgwbupf8vUystddIfuSve0gZ9cjoKdsAdoqnW5zb+fLOfl750m+XpVeLJ5JF1VN/7oK9RYLg7DXDWJb'
    '2JVHIRfV1mEQ4HbVtLSd+y/MksqqDiMdg+PGEOVg6/UQfQx6T3FhFcI33xmIyiVykXMggSIVzx5/eC18y/Bg/5nR5RhZefh9HPCm'
    'Sy5zC/5qv0v9tWFXabKVckznuDKWuvRgBMYNeB1Zig7Xny9nUb5Yo0yMVkkItFO7yvOOo37eHaX3rQYKl/x7gTlmeBDVNGmocQJU'
    'sAH9HgyxKNzEEXDHRGn9r7CHT0Xhesy+/TylHzg4QjdZ13+M4YllHAHBAw/kOYSbSGscLi/cAksMKO/UIvtNoMduSgO+Y1KLSQut'
    'wuwdhjXOEzPyS0qKRGXl03hRfP1Xju/ZKOqjVvegDxj90QdfPKpH6TLTvIqLOmkBO3UcfOt2eOmf1S2p3olkAyuL9c9hghrpfnzT'
    'n8qrqMg8aclV0vhsk6qd+3XSyHR3uuIytnZCM2bY7w6NPvreJ6S43dT182oPB0fDbufvNi8qTb5+Wt1hpz/sDd5pWpxxUDcz3RtK'
    'qyG+7VxzPzqM7//4n/7P7e+/jlI4DSBKXebvTNhNY9kqAWwHpBu5IzxdtpZwy4KEEtjv/zqYAhflAwSBR28c58s/YFoD3VTh85QO'
    'AIpONA9ytQJ8WxToLJhFq4hFcqbHBI1VrdbZppjGoO9SFHkRg9p8wcFezAWAAc5++D5drOcKtqrAiDfZu6s1WdGcar8+cbUAo3qj'
    'zFhgXB3uDuFiQnp4MBtJuBm/ab0A3jgDdfGjF08+Re0bExo4iIyh76WkSkQcKtdHB0bzsmy5Tsi7Vp3NAvO3mWum/bsm7L4Ge8/8'
    'RF13KgrA1bqMxG5rtbu73EiIHDXuG0QB02Ffp8vPvZ1T2DnYxJWDFw21WLYURnIaCu2VX542SKa0Wq0damk+Zu0ChkwmExEOY7Yz'
    'YdZnBVvDNVr43X2CjPdTUuQ4aR9YlLW7465EfmHlEUwEtE5mcQ7spNNRWcQeSh7rms3DQW3uz45C0xpekwd5kd2IFEtboCntM7AY'
    'NyDsow2sO1HLICsuAOMwE4LoiNUJvhdo7JRcM6CCkk3JmRpIWWicwcfzAHSgoIG5E+jWmMKXUP34+/9CitSPv//fG/iFvTsBfGWS'
    'gJ/YaQG/SILEFgBctUnyq90Sm4DFW+K4+awyP4vC0dq51iQ9/go9wc92q9fdzL0mec5xGtaIjPt1L+C2O+TXXp8luXjGYEeiFM8d'
    'pX2hZ8+7/vL0EirOSTTWxU1QUCpXeSpLgxXoTB/Hb749o+ftmaxEfjhUTA4C9eI3L1oGPdSXnAGGKTmgPkfMgqMQeCIMZ2YRq2JZ'
    '0AmqF5i3RQMBu0MsSjBfR0+xpR7PAu+V8DYY+wIUceaQdHuGB76GG3I+KC0CkiXxY8Csz1cb4NffgSlxgR5QHm5NqHgRvf3TDFk/'
    '2QTFBXLuMYAWETmLNsmiaFAaGDFljixQAlRLvf3fKGsK5IYeHReL0+PMrvkaRqZUqZgT4pJQFlKwY6WhAn3AbfNyomoymNBvO1/z'
    'lQUNSh4WghilfBXGzFCPC4RtkK859YtT8pAiFQo1DDpFiR0JE7AWAL48OkEAPUomABskxnEyCQgA9LqQbj5Li+Wb70BGJeF4E2SO'
    '8RNa9ALwbehfizIAzBxWM5olUycj6wY6Sz21YeLiTg2+Io7jvl6AwbYAMWkUCIbBSuIY/FuDFrc29/COWPQlZrQab9aoHywt2QEY'
    'bHKaeVrQFjbdjFA1+Eqr0d10Sgqh/h1+vtpB91Im5737RtoopqyWfcemT8rO/c8CG4mSIZ8lgu/GLDZpfGmywbtxn1cKeI1C5Fjn'
    '7BZXMYgOxJUCbO0VkyUKmXmRoTsEADlllS4MZtkG8TENxvBnAZKCMfrNt62babcmje6d5IAOxVSlgFx5fzKg+xNlwNMUqWqDLkpK'
    'nHz7B5/3lyb+ZZACYIknRgamehc5ifdvTokv+UXjSOcBo3oGfBMzNTeIXWDFwCTKCI5cnx3K5/Ek5x9bhsY+WQVhSrr8lMoBYDnA'
    'scShCSzL0m4YjdchsHCg8c0aUGuxpvUqEgeRKviwbrUiNoU+bgROcR3BetnplVWXAMQp60Bk57371+nDJc/NgykQj459kfBET1YP'
    'FS4GzpK90wQyXIEkUCtk6TbxGpU2edyxYzQwEXLsCYsjD3Z6w1gEh/JFBIGgz3fbGPhfBYay+w9eteDD1UFJyAoJswkgZLqnIK1h'
    'ahjQMwtg0+xCT1fGEIRvMYI9jlD5FxjS4G7GuqgsJy60jGS0bzKxOoXSNAcx+i2nQl8FoPofz3vGvrctYDAIj4gekGRGgSs8lGYB'
    'gKgS3rNkGmww8xjlL8wORQPIb3SHMhhckViot38GZQquJitQc+zCVopDeoCAd7F06v5HHw2fPBment7dp68tsD0l6BewcLc8PxAp'
    'sKxKDNZHEoHbD9+PI/agbvGP/r2oj5KhDN6dcgILQPzH3/9XDWiA7AsAvS/aNFTHkvb9XojCj/+5k/uPzuSe0W6yScCaC34uQDZ8'
    'k7B2jC7rWUxqNii0vkR+R1y9uSLxMnj7l0UkYs5kCXiQk+C+wUu8LBTs4GOQ5ny7z/tLNIGFDSsUMUm4SDJtFmDmPuAccEkySo3N'
    'VML+96plSHpGVcngC+9Px+j9VB1jxGa5SkZAtIWvYPiT5pQSipLkSeqklmiF+z1oGPXsUldEOCVdbZmf4kjsehvbrBGP3nPqx//0'
    'f/u8P7EKKqrAKyxjWcIPVMQk8W/19psAjbPxeWCiR2g9MRGuQIMGlWbDXBAoGK1SZwJfBlgjVFwo7S+xb0fZDMIqRivkgiXaB+gN'
    '1CrTs2SRrECQ8ahYcBSZsqZC2ck2sN4Ga1KyDQrMsZpjxc3YtcSNuR/MrEHFlinKGV4qwIASt9788WrzZ4uY+4BRR4NoyyY5oCk9'
    '4MGGjrpaplGO0zMbYO5lV6ssLllGIL9RQXoizlo2ZIFPAquaRfYploPoUBQZiNkQ9CGMZgkKT/oiZMAjYNHX229A+yaXgJ7+b/b/'
    'yZmsWq1BY0jJB5AHU5gEqXQcYHzzR96gaIbj4aaTqgKfRUP5/05oYo681dVAMU88/YzdTRewvmmymMRnRVpcCEiTESBbPUyBgYvy'
    'Rr5u3BKyIZHAEErvRcLqUgSzms9F11S8r/6CatHCQ4ETNQeeNYkpKQAQr4QGZsffVewyl+KQAZEzm9/ozAaZtmYLPCMnq9HXS2iO'
    'vMlhSZIcxmtoXk70LrwD5f4qDSYxRryN3YCz4C0uttDx03z1w/fpxmV1z7TI4Po5qjwV9yGPpeZrdA+4hA4UM0KX2AjuWgNJTGdB'
    'PhWGVRCYuQRznmBCD3A0SuwKaleXzPzEG9Oeso5mZjHrMop9YPjauKGmOSwKQD4+HyMfSUbRBdAxUnBcx9w/S1ZrWZu7KJgdDF/7'
    'TuOFxZEYHKhMk4COI4bGAvAqY+4D+AHiA6RTTtaffpRlgZ7ICutJvwUbyjNqIrKHzhLkSUYvC1KsbI23WFqWQLdNXztjvV2fgoKo'
    'okk0zas7ay1b3F3S5Raij+C6N4GuoAXpOUIHLNwqpaJ5Glwxk0+uELXVHWkomQsYVjVcHSiKFR9Xwn8WINktSZflvB+fHsNZgF4J'
    'U9haO9m7+8nsr9C9XfsZjAIipog4tDj0hOIK4xK3m+1V34pr2tl29lqTIkPmrvYrLVhHN9yGNpbDoDpQihCMaSoXrXeyhB9YNoeD'
    'TVMxwoAGU3Z1BJlWHcgBxbtClcGMeOjxwOcu8NY1G3dsK2Fy3oVzncaM3NtWsI/EWUE1eooYiDQl/HcBdhWZ3EtAUXQ0pMEZchzC'
    'hF+Fa83JgGIZlBKW5AcRgddiQzNqw5xDMN/mlAycsKBHaiSMB6yCV2EpfLzAYDQqdcsgROMPGQqOjKfcTmAzKTQAIBpbaUXI1pBX'
    '0K/RXNemr+e6TvpLEHFoNcHqppJoisvT0QjNtkBnIj07ytYm1L1MMP6CZqZkPsJUydOE7LKGVBC2OpSeJiNyOguRnFCQA7tvEAmZ'
    'R5dcfo0zkphJqKmIQkQIF0AHsNTjBUWYeHenM1SJSSk34HBC8ESLAG64Jnb8zSntlGJOb//s5NQTiT2gDQ5IFFBxvti6DTLOOfqA'
    'E2+pR3E0x9STcbRYN3T3AoyaBhkAHcNOCKNFxAiRYjRtnpxhJGIJgwAHB4AvpE0A+/ow6QDZ9Rif16qC1doXwYWo/Wuz/4jioCqK'
    'xaeQcsRBSI5EXCQTGq4imra0TbjFc6XhHV2n1n9YLKhuxGHH+LC2e9baDaPZzxTQgvFRYmCCBhdRSLvIOx9w5Q/N2Lj+tAwiZ7C1'
    '/tcU2GN1Y0KBtjAZAw2sIp+Vi1uZvcrWFEIXG9D+Hx2tHhFwFI3N5PxHOHrnPrDARHoTy6tVUYqZTVKlrslbVJM6B69ui/D2my2+'
    '3pW5k9ef4CYDNMoekm0i9aZ+UlewAMKRmWPl5vbxS2zUKOFsmTohVrG+NEs13k7Y9hW9EmhvfG7VLfUUOz1EbLkDlFbBLLCqBZCV'
    'L7gN60Aj31KH63PfIsuL2Tu4lq53KAVFGCdN5hQ1biX3svbTXOVP2upAerB/qoOK17mMQKNlbWOlJCjcbQ18x1HdtKpdYVZMyhjY'
    'pIYkjgdJ/t3uJ0Lx5VAy+wspEFWrhVdeXmI2LfVrmEqgeSQ7RdB1IjLR0o20TpmCjSVjUm2MbSAi/ICFMD5g2Q9IAMfR/5x6wKBk'
    'TELh4oEZFHMHbPOTp6Nkil42yiB7891mPW2w5z5HKbJZoemHOkWitT+xfrYx7UeJqIqz6O2ftdJtZkziBaf7D8zJwWq6j8SpAT7l'
    '+Bxpy2szYxZg3KpmfC52UqTNJFEq3vwRFhOafBHhVUxKrvHAImqIYHoRLWhiOo/oSxu+IR6GAESPCbIkGEyX0AWcViTj1poCfsef'
    'kmECKzECwUS+L0wmBEV+cHBS3m+iRLBL4sf//K8enel8LKEIbaZRHyTLWEnST6mtMwU2YePB6gPZRx4T0N1Tdi7Op5dueMviKnVq'
    '0qkgRqDa18mWUzsm7MD0EAwFVDtsqyVA7JAjqONN4cX2Q6kQM52ZAKGw6qTg3aJ9vyCv/WkwN3oY4dkoSTmaIRBeL5zKwpbLCpDg'
    'TVyYX2OWh4ZWIr2TWpQFqPYVRZYdwcdBadxYDqt6AVXk7RqrbQw1dtBNc4AE0Y0uaDR2L4gGCJBLRoE0eYpst6WW+jTmMiHDWIJp'
    'XgB8SfKMNyMkQ9OlSVMWp0FZbvAwDaZO/yx9WwGmJivLc8oiNb+fqJF9wmt25D9g3nAl75DkG9MADF1Nf4KlAjaWO3kJ+7AeXbfv'
    'WFe8P2xsMDrgii4s2laTzBLb9MvpALWyb6aOZW4mbg6aQkOdhShuzBtItUXvNwfSwjiYJWeOpcC5X/Q23caryIrFm+9QlbeygLx+'
    '1ODJ5IYFjvKtOTVz6IYXpY514y0Kk4leQ2b1iTKZVJJstVbZJi8oOkGdztAqxDKWBTUL49Q4yR6Obbg2sbCFm+BtHmQ1F3YAugjC'
    'YEapbNysC9PRvmT81Oar115MrWhlWmAUSNkJUOZZQKbYOK529+JgNHX38meDnAGXhOZJxJ27CLmkG5cD1DDBxmDokUO5C3+CcC0I'
    'K2LqpbTh2i72azUEH63LxkhM9jEgFKgsIJAQwafxDLZb8hutqHlG+wFQFKGKK82CuVVzFCYqxhlY5PBap9EbDcXvpghnnbCljD9H'
    'us45f7BekEvvNt2tj3eW0r2IW1tB8beSk0VawDbNXSHpEm65x+DVAmlbe8BKE0AHjWzjwESquzEDihQl0xsQ5+x1B1zo7oBlKQtL'
    'kgozTo6e015ikmlsTG1xOkUisK1GYPVTFj3u6s+4HZ3VVCXSBaawQT32jTKTcLQ+0fasZMfAiymgn5EERBeaZDAgxXz+4sPmUYP+'
    'dA4A+R4+fcLaotR3NTtdPElhpci/rBNj1xrhKaPUvAMYx3JMZKjLwsWYQkib2WqGpnkLOYc+z4q3f+CNZ8ciq75aBhP2J6Fx6xNC'
    'iYMa8wapKR8T+o21LXhZnbYltqDwPXTS4kpDx6ngSp4S1hID2pByxFPXudLYt3ERnFGSNgbUp4uAGCj6Wmr0VtBRyvoq6SSU0SAd'
    'Ko3mwFYFym4mbuIBgSOFHWlIjCJbJfHc8IFT/DmYY/ovkZk2lhq6jeUYjHnyLpEPyDY+JPcnjMKikpsm4jtmoL/M/FaSusMm63sy'
    'Nd1NEbUEzkXZrt59WHXWlFaGgoMc0aY7ZybrpZxd7hG6YoSn3CbM9N1E4nFE8+ulEf04G/s8bHqlL6n27xbcrYGCJTg+u9GBfVNw'
    'X3NU0LII8OTu05DXKEbuno2WCYvgAkMLf6bE4g1fhOHYH8eqdUb4tQS6YtWbYz+O1F7rKDHldK9ZWMKD4hO2+vCVulyJlo2+9hzz'
    'HIBYUc31b6lyJkvrZPUbUdsgB55wJr5k9o8mHybLIJPrzN5QA0MkDbGxKBPiHLj6w2hjxwr0DsmYuraLABlG06ChRjFAIUej3Lpx'
    'HB3ZCceAOW6maFUMGofyW6hn6Tye6mkS2+RDYikvFwXcwwJLHXI1jmaFevLQeoGtnqhnbLk2zf1E1yIg0elJk+IH74J9Rh+xOLWF'
    '/QayaATfo+cfyuYu76M00+5SXRRNyGo648aMQ8Sx7TSsTYHdfvdJzFoip4dZ3NrGusgtHV8Hj0mMSUx3sh8/0U1l1IPTU6lAyXIA'
    'CHppSR6Tx36ZBtmGzDOOGiFPS0CjY817M46TxZQlgRAqckfSWEC1Mb5AITL2lI8wiKhZc1I2XGEz5wkzU51nRkLzhMQ6uWUel2QX'
    '8WVxGOpQs2N5rnRXY3i3F6I3m/OSebnURggbXpM+7XqthBNj0p4wY8t8rapmWuTyarXAoDXTaxYBS2ymH1hgREl4QmEB6Qs2hGdR'
    'YUXp03O5r9BWJgaFfKNMbUDEwbYFaoRLDwkjhJww1is5n3ZGGx1vAQSjVtgFgpRFO2gg61Ucogm81vfbHMsr+VYCSi+Aecg9fJ2W'
    '1BUu5iizT0v3+sqsRmEWHL5+JmpwUh2gZXsNA8G5erUlP0HRqppAMaINtWkmBhM6AlJ9glqJ9XMEWqvVXZeR6ZOwA0z51SmA94tk'
    'dIoFr+SA0OROiSjBGUnQp4+eIzIHWn+N5pJdEVBwzlRniZ35cZajkMKAOzdQ9uucrJ2IiQdpmY8WLPYSAy9J72ZVD+Thd7gy4B5c'
    '9uTJfi31I0foa4L6tVRw4SjaV6kuCtRVeb6Y7ib6uTNbEtaIRjDfBxLrR6fLWpLGcV/Q68l+KYSM1YDXGifE1EUG/PZPYHbD+Mjg'
    'pdmKRG6NQ2PBtW9uVNlwRlmOKEFOb+h3qWnRrbvqqlrk2vvLOe3/1NrGADEPQ3lGrpULW0pzr2889l4qWnTSkuwYsng3YKlnVnYO'
    'COcg1WHowwxPMt25Tw0vdLcuqn+pucc2w/ACkqRrcScfqwloxm6DjRzKBDSXJJ2iVOSm7wTNwV4hlUYQXXCcpBCxLTJUrss9vCZq'
    '/hgLvgKTHug0XHpmAgAG2sawRm8SVcWTf8963FC0FRYbsniGnZZcpvkhk7IxYih5gsToXJpjIbli9yBKJmFUBCo9EbOMCvBFYJnG'
    'AeikEOH1XvPHpWlelZz5wvuj5cFPpOXTzRqz+nNUbsxRAj41+1Ovaff3Xui4JtvgmalAd5MMQsowEVvP3K6TDAKs0bJql6Ms+Gcd'
    'iPYmZckoSB0s5Twc8Y6Ry3fOJccX/38rinmmy0Gd3ZG0WCNHSZHNLTvptFt4CmORByUYYVCVJLWkZMqjuoeAtFeyJajIePSgbT+/'
    '/G+dC8w9cc2yH0UzNN1Ka37J1Shk4xJvDfAmdpO7lSehhYXsarliyHeYoplOZ1KsxO/gOhveKVv4b8Z3uLVmle3Q7++P6xz8RK7z'
    'nMOFnOMqZ4r4TMeb+OdIeYGbwfje2E6NA93rR+onHejcQi5PpQNV9IPCeJzkGq5t5wKvhKNYWIH/KI5GfmLmTQQ2llotpDflFsH9'
    '+QqMBjIGUPEwtEEbJoTtKrbXMNqVtsglY8cdtMH5bVh3t9DFEeg5pOpd3WxAalpuBNj3SSq2cWyVXMy190cyhz+9oYi20KhWgxut'
    'YhX+2qecyhq89rdeJXXwnoiorkrrSz2tUmKbORFJIun+FCWoJgWpom669c3q12g3OpaqnC9kEsqs91n7sh1mvghyEOgBe+yo8lBe'
    'mK/nHKIUbOey5r9WlX5GesSSar5ArfUUCkGLl+L58oxvacyCVoesZ2Xp0ZjxiBnG3mePHtuvUnLgQVaHCmgu5Ox6hxzvxxK8xvSV'
    'AD0n71CtZ57dl63y8EG30hI3DbWK2ThRcTxDi5HeaThDzZCohREqa9gPidvg6nLmlWJvDcKcQ8sBx2Ev6po9/u34DPaTruMx8Pv7'
    '4y9HfwV/QcePsAnH3IvL/MWZvzg4G/aQN+JPfnPsv1tdKZ/CxunX5Hd1LBpWCbkeiHxrDRNUaGiDu8H2f0NlaBXpRA/ODDbKMI9N'
    '+Xds4bL7Cd0hkravU5RzyXyzbmL0CuhiUOuT5BEpMrOiHyRIHLslEVSHtDEFNEjfZnXkxHw8C9zgF3sq7dF76PqjgBcVe6BqYozn'
    '9QkZzZLOxU+ypS3PuaaQtqGXXL1hUjUEE3QdhkxcgBWbhMBNOYpKno2xG0g1bmgfODqwETkeV5IEWM7hOgIQ3Oh4Xdv46Zfc7KEc'
    'LQUFTsfx0MVB7WMDNzDH5bjsS1gB7EezGNi5JB7pegjT0Alj5BTuKXvJnYCsGW7j5HNpRhU7ztdYl8KuNbDdSK4OpWwJ5XLBoNv5'
    'S/tZKclT4qkYg96c4SG5C9QTQ0vB8I9GB1HxWupjOqpS/fr06WfKpFVEthZWIh06p7jT+ponvoVUnyXkHuOgq79fplmC6V6lfWaC'
    'ITb9Dl6LJxObBmBCgYtiHtH5kKhan8EPeEBtonax12D3h/91D2AAGz7mpCh6h1Eu1hiawmjGMsgiJ9HPpqThk8UCrmHgxHcDcKLa'
    'ZqEJh4PUdntpGoCOSAIoA3/8n/5HyfllJAH84lLaodgDa7OIBruxGc4NKVBCVCUOw9GkjQ4CyHtsfyjK7mJNh6c/LaTei+Jtpk8F'
    'll5QG/QNakqw7E67/XNT4AMghN2l/DEtO/1yb2FoL37zoqTlCeWyUWTT9Feo10m1FYWKbSc7Qie/2pFJA9dJ9QhrKi8oXNJvcbM5'
    'nYXhZtkwLZ04tBgIMGM/FdGv09WpTRc25SKgdDCD8cJTJOuNixEo5oqU8t56i+lO/hbiN+0p9t5cUXTEmG2OZMEotdCO5d4TfibV'
    'ToIdWqkvbYGjTqgLrqXVOWu+Ev1+GrtQ43TvYAet2XBYq9zpqL60RsewazoQ+Za3ib6yYCsNoslS6CcTzyQXwgfvXqnuBGasxUQV'
    'ZDYdMOawtXHT6Nkgg7Nc0UlP0ikgwsJAZ3c2CVX4v4f6bY5eqfXF06X3p4Qf/0Ql/CUFehemacC64on3Jl4+NIYysnXX933d9f09'
    'qN9/D3YiJ2GWu9kbTR4PwUAFnf1q3BthMkGAtKKvo3Lzj8mEIORe0gifYHGOQUk3ncBmoPEgo3ihH0bJi3om+vLOTOes98KAqo39'
    '9cYSIJ6w/PH6bi8CKnvfWD8Io4ob8rRX5MAhK62xPXMwI+2IMhYzGDiax9G78xfbctV2saUsMZ60k+efSdm+rkfe7ptkGij5C9+B'
    'jWxt2FziKc7h7yZcz2cj1Ubr6VINS/FOi6EhnWOFHAbC127co7109tJNi/9eGv0toBPZRLUuKgF8bzlysFOky4sl94pyKSpVf7f8'
    'DpPm/HU9KFYsZ9N0vcyx+EFntkirACyQjiMqTqdMEt18DMWcqevgCBzHuHVVwrDcWt09Ogj7NtYxqOpNMSD6zjs2guSjAL48w5iS'
    '17uPSoLW1HmEGrRqMT4qjFpvz/24hiH/tdMzzTnltJbEawJl2of9PabyJZ9CbxQOys1dSJ0OJUjuc/Pj3Qf7X+zZPuZ/Vzg9Z5eQ'
    'H78pnEK7radDXXXQyQ1DN0/t2WaGbmIF0NBeYoeKs/VifA5TpIRWukmRuRaYVix6SWAkoQ639uqq0Xl6BjMKFpT/thEsHmNCI3mc'
    'UHXD1AswHW15R5FtgHVIQqPTsad0nEFVdbuWycrJcDWl0nTh78dgS4dg3Iy9nq7zIqAm6usLrtOJSpXV3irkNLuG+OGdOo3KAXdX'
    'MlnnWIAl8EzmkCpc/fA9lwNoVjN0tHfKvMFWGLrpBU2BclJ/+B4LGU1QM5JmHJgmEeUJFpbqFz54+FzKwLnHCftbHPR6EUxj3fwk'
    'mkr/FGlAtbYVaFz5Umbh/sKMTFgzFTqLIR8I9dLE1CDE3pUfxSd1DSVMTgeDbC6it3/GejUiF7elpeTfY9dASRqgyBH6Y7eqG848'
    'rb6DvryVTkBwpqoVzcAJxmhXoHSWoWhXbRmwTYN3c7+/DHQhC4ViMXhlkq8bJvtaZ+CXetHVEikfgGNUfDkO59YW04evN/kw3ev1'
    'eu8cqfLpuv/2f6ntR9T6R0nqLhsBHvaDh6iXj/G9/5ItacyHw55f36kf/4f/uXRUJM+97uxDzajo+DrqQjzN0B8DhCjFKxv14nSo'
    'zDUY/X+R/OUu5bmW+6dVqhkdW0PHDGwPA6fg0ElXlz52l6Ov+L1f59bSWZU6d70oz+zH3/9XhzR1SlDAh+IE6sUXz9y8oMPDQz8V'
    '6C8R5QKFwWoc6FQ8TOi7kFN1dPgCj5YkD6zJ+DUzCkagE1HngqnPjiidIHB9RrpKfJnMMuzdmdOz0pTLKaxyumgzcOAB06YQgyI0'
    'QOyWTWO0w7ZaMKn1Zfg9owfBkAbAOJDARGpdDMAe87UuWuLqOiqwSNFBKetE42x9xkxW3MzMlkoMi5e45jNxeDH/9v/S5r39xvSt'
    'lN//wr//xSzVRI5B8JhTMnj75Z2cY+3o1lJkSIUqqEhgz2JmFpRPnkptqdSomNZRYI1SrdlyFiyw75gOz64vFhQKOn3x/OlnDxTg'
    'D9deoE7H3c0fU6E2Mkd93IBXB+6co/E4waruswVcWpP1yA4/nl2OFiPDASxpkqWaCnYZFQ1aROyLZXrbM+6AX5j7OfSEpHIWAD8O'
    '9lrqV6s42IRTpyEUJ4rTntnU9BdfqNhpgmGIIER1/0wKuFwv+yjAmnQVIulUSOMplwSgdBj6HXmolQFoYPpOv5KBSyR1ks6airBr'
    'hQeGAzYrE7W0FakUK3Fd5TQaOibf/j+S0F+Xzo8oEzv1BbZImdVRykzgHmkUWkKtZl5ZdqVxBukZw1LsYFMpqNTJh1IcrId7ohtr'
    '7HP/AuvuqO8BoiyP5Fpiia1Nsw1u6jgh2pYyEFiaw4mRDdi42pzrpp64R4klunretETC48TQvmnIOS+8+LhcWd1yT+o28qUQytRR'
    '+ogjJ/MIO9CtJB4BVzEtjXtC22gik5otfaypknTqncgJudZtRzcKNDcgltTBwVk82lyOYiOEwmjscEjbTMGKqzKhajTkOpd4aM8k'
    'RuSikCRXj1I180JyT58+eu70VwBlbUpdpOjEaQspbucnUo3uxP4JgSXdJTW0jHQFVGyrY/HEI+y1wCXe4vAyGpKnFOgkrCZFb0Dm'
    'm+OvYxEAwFdOjTawtd0R4tsFH1Rk4Eu9C4nD1w7qC3JzxsI0wG5s3LAO32yP2ZA0adYvY42EeJJeYG05TqgHXpNT0tCIjBOqvoxs'
    'CJbnm2KUHZEqjkzd64vElJmulSRTsYDR5WU4Qe3641GCN3888btMeMkGdaJBo+kz3XMxKpc1JaY1BhYyzosFn7IkWBxIsHRO58ia'
    'qCsnUplexlSdLb30VIbzXviGMrZkKdzeYiBUkb8gEEHtjybBNPd62XEbAV0RqlsQFtKXVlhlzMcuJKMZ+lt13htOQ0jYIEgILO5x'
    '4mCB2xibFxbJ8SnGpRq7jAgwXHpTAFsG2cANiZmXcxuKte6dgvA16WYOvm1g486wySqDqHC7rlPYHHNHVsEZdznQG3EiSWMaE/yz'
    'FW3U1JESpiqdYvXa3zB0I2MwosW3JEw3xTgQbK5oA9Z7oeRgAw4/LvL1ouAIrkX5SCq6p9wYzyjnGGCmkvgT9ejD5yLni01BmB9T'
    'G3AUE2CPY6sP8VnyZmtFyLZSs5jOKQSWJpl/ZYHUl1dA83Kdo0xz82qEo6+rUtTS1pbOH5sVnv5H1qIjIynZ3T12xeCWc9SZrmWn'
    '/ijEEhoeeZhsF11mLlLVbWiEndIC40eIxcjgWmbbhYV62mrFgdid9LMdXdD7GW0B2mgR49MnamnzfCLTDOBCF/QnKivmBuMxL0hG'
    'tzWOiZyUthAK0cShW7iwokav5zRNUsS4DDogGU/CW0pvuVWBFJuwlMeu/GMQg1pEma5aAHUsiJSGMRkq7oHW6NFKor7zuBtUK206'
    'Csw1Hoy9UmYqWKDaRhTyiLkNhcYJBphod569OCUuRP6os6RSur4rCT/Ukcmer8bbKwcm2MYBe8T/0sAqO/OCspZIITbltQwywEAu'
    'vdk4Ss+JftAWxD7+4uE+1ssKn5cT4EznOdOQiqiTCsowOQ9b7u5zA3jaC92VWmupupyUCdVQN1O/mFZS8EGnuuqkFae79hhj3Zxq'
    'hCsiZkU5R1mUL/OsAbscY8Eu3QKgeZRMXIa7kbSgWFxV+ow+Ej94Jl/BgRK9h6Ynh4tIxhmrnqEeU9MsgNJ4NG+HHZe04kBSvRA0'
    'Tg8p6ssgrBsFxSM22uQ0GCqjMY0xYEIGl9ye2Yx8n1JSrpOgs3EUapui05BkRE2KL40Y0tnGogc7lfi6IGdDvi9Rir1UHjeBhxZr'
    'uinrjE7cyti2H8a1bk8bTEKOYeiS50D2J5LWWbA50oXXXQjag4lJeKfustEUNDV0/1A+IwowSV7WT9Exw25ltT2nkfFuseZaf3MA'
    'LLv4aVvnyRgTqBcxdmlgZz1jDKGPRAg2fBaPn3SD+SoYUYYpSCV/976UySMfXpfdKfaESSmYqtN6qy4q4xJDVdeU4XOCldC900bM'
    'VXuZ6rV9rNOvCtKsJV7y4tRqXzVkEDv1slQYUJKJ9fa206bAi6EUukbpwil28SpcWtyRXKvfjmOWA6QnJr2xssWBo/XqroeITHqK'
    '3JqJbWFhfnQy9T6277Ag42zUREQbOojRkIa3Jilp/NMizdacecyqtaaFhjUhQKBcyOhuuirb0KKvat2AVd611U3JK2LOCmD3nGPf'
    'auwQB4TaffHFsyH6kdBxY/x/2qmGJp+VQLjVF+wuJdCxP85pOUDeS3s+6Ntv4EHLBxumNfrKnmXgnquLooGbX2GEjLrA2W7C89iO'
    'NI9d24trL6TvA/miuWdVggrlD9+PE7ebjXHh8Vkg2J9GmvVg3pf/uDDat98ULTGUPaaOTSZC3ZFPcxodbvEbQzBGO/aTy/5PLO8B'
    'tEShb5DTZgzDgJ+Tmh8mjpRx9CXLCMdk1lHHwwvbY48PxCYLxWmMqAs8rjLCOa+8KRnN4p7XDY65T+WQGjZhY2nJQkcJALIMZks2'
    'zwJbzyxAnfrLVs/9E76uYit93SpA3bQaTUAnZTjj2mpzzBZVpuvjzeIFkFQm6fatWy+Jx1jPsy6p5RkXdYk7n/ChAZU7yMQh3cPi'
    'CLuU251hpz1st3/8/b/CxwF+bN3StOkealSwgxfZBUcrgJ3xT5jka41Xyhh2Gh2U2fvHvMgLE+DStkkplgYg51sdl6s8Ic3uYxL4'
    'GWKY643AfitsP09nBZDiChkBaLD6LAtUcqmTDbk68Ak+OCsQ1UrsReP1aN2CBZpZ29b/0kRIfKDWG01CIWmp56yYXAQZyNtkiso8'
    '9SenufMBEtbl+9Ji3tw5/iIG1Kejdr2dY55KP0qmv+OyA0UEXvM03H+cSF2z6W5nRzi5RS5enYcCoPwomUf7HyxCtxde1R+oc4vn'
    'Bvlr+kPeeqrfU6OYnNjd07QvNaGcx6vT+9/+YcyZPHZjiVaAitMImS2q7NheSxJRMV/YQPMB+7IWjiNZPKmuX5X1CK8fROQY8/Ng'
    'yYUAxZA7wrKSyNN3LMnGrZU+84Gj88hryZog98CC/UausSlBDtt/Dhi1YdNUM2LVHlZiuSuR4oNuIpIFoA+hxypYvvnu1pIPlzKi'
    'xxgu1ChWuIGKHcWTDYHagHK5Ce8+t8HUuga7ka1u5zuUnW6kazkzHQ1ybQJEVvsSy+I7x8+vJ8qcG08tuCW9FsuxNaYxv80jcc0T'
    'tjY3rIpL/bW0VmL2SryLaqmcbnpWlHiSZCXdNIt8ctTsHnR6LExIhvSGStLYAMc/+M0HsEqbjtrlWhWKq2HxofAU3cVQ0Ju6j7J+'
    '4migbNCQ58P2LbNJIDqXl5s1rVgDoyjeBKgI5ItQjdhn1LH74wUAA1AlsDoxhSq89qWx386U+LjxNOPe4vSceQrrsCyQKzmCqwDK'
    'W7BGWPYdWPaHvu3GGf6S/yJlZ9QpBp/WJ18TOso9CSZNIBzJS4+mAp4Wykyq4JPgnWNHNCqINRdo60WTh3K8IQvmQuTLbN3SOqNu'
    'SqV92oJa5owe3UhWmAu+GwbR4lR3pMTjdUuslQLH+nQX4ZQsuDjvAWCBZ0LpUzj044Y+H4sU0UyGOVJ5r1znObLJVZTr6PCSSsiN'
    'q5bZzzyeobJYLMI1WixOM0Lkc7KptuUvy1H0UW+IVXP9V9S69Rll02yiUWAPQ+Rey1IrMCbViJ3TKLaNq14ZGUxNe6r3Ug93CjrT'
    '2eHUbsCrV9DqlW61hKklBmxUSUk+FQ4NSYRJuoyz8DLH8RrttyH76LZzQxObO1jriH+DW7Vr5c70k6cDz7BwM3R0Gnuskeka6SQ5'
    'tW6Z8mmhjgutSYist10NsZM/6mtTbK36YFHMKj0x/RjLVJJANZmtr6JjY6AhJQ8cSh4MPQ+LFsEbHQpXlEEi1KtLRa9PhjG5ME6w'
    '9YUN7b3kVo9AwpX8FokJa/MRXt8wScNv/6yeftK45Vn4zsmsvq1vmmW7R22Xi8ilQNKeDmDkplFstNxERLGpdNp5plkHOfc5E0M3'
    'bCT/JK/CGK3WzLbucofIHGesV4vm+E/AzKDG2bJRIz4kwpAyGQ5w+/5pMXoeL6XRtjTkLnftNk07ubEo2/iLwI0wlYPgvjJmwPW5'
    'uKwTHY5lBY8FHpdoirJuzsYzKTvAwRrwP+x+GXFOOenSj794iLqxibzYHB+2bVNQW8Ips8RbgU4u8A494uO4qDxQFBI5VQ2UfTrs'
    'RU/CU6JKgSYsUEzoNiQQxw3PqZfmVL4yKhHCCBE5/hHrOyQth3xHoFxgI0rK9N0gA0J/gbsSjW+sU+eu5+4WbQuHEjiji87MkZYQ'
    'SlvBCz4b5Azbqst+zPD8MtMR2+WJVkVYub3YrXW5ltCpPbRhpZs6gzXB2pt/hADyOjlPQcr+iAVIA9Ey69qfBzGlCppkvrvZOI2X'
    'Oef17U6KBfO23T31SvL+7mCGIsA7Hud3TuS3cbKAV6ZJkqt7mAtakOzVHz6YRfjHvzk/hx8fFnkOozvPnEX69ofrj8PdO3Rbc0T3'
    '3dmrGeJTTHu+fgTKji4PsExjuOvaOdBtW+aQRaBfnV/1NN/RjBfLIi8/PU4KPNj5Bo/TneXHF8lzMAtmeXbVAIukmfJd1bnT5uLT'
    'v221zHa1/rkAC/gUSGkMHOLBbLZ75/ZZgfng5oH7+tmGQgyC7y3828RMndRebTkZ63f2fleafHD5abyY3uDtLRoF7lcBjSLDGOTM'
    'ovwFbvIubbXFVEUY2QqDPIBbWnQV3kZ/T8w9FotayJwfER3m+j517949dScM0ukd9Q/qzgtMvUTPxfqOGspXDJ/C99KIjFYtePGD'
    'HIgFsCfavWMT9e80trx4zxknXatXapaMg9kpHhN5FuFwH+fRfPfOVOcCN2OTAtykEfXIeyfqtRoHOWDnbpSmSQqAUfu/0M2owHTI'
    'F9iYHwuzh/v76hf76rW8Wv+lCZjpCNIEl1EI0PGmdXaDaTkLiydqV8ZB6M7is/P8jvqXf1HOjwTyPbu3dMmMUbsyjtibPADtpUXB'
    'C9aTu0B3h4Iw/OASAI8hN2TAu3fGYJ9PAYzA9O7dtzOoQyYPOWQdQz15M1uHz1z7OjatW/TILg4hY8AOPcO+4pE46GLSWoduewlO'
    '3o3I6R/rzPgl5qyKkyg5S+j40FaZgnSb92j3MpgVPglFeZEuFP3eypNPcdujT8H4Sx8BIIA5AmW37PN3PvvwMfyQRstZMI5293/7'
    '74t2r91u4p+Dye/2zxrqjnv97Tf0k8OaX5cnh6HOKD0V3rO7V0HJPJlGxMXsNJhrtmTWaTwHULYyEMX57v6/z365v9fiUXcfJsks'
    'ChYOcoIGoS7jLB7NkFm07QWwodSuxzlVMjFM1J2WntgccTTCmfEUW9El8LZd+oJ77c6XGabLCFrxYjwrQFfjB/acOSrDYc/jEM/o'
    'uad+Ji+ruykDazVqhTEAIFjDvXpegLOErgtQwu64DyKByk17Ghi//KW943UdUGbAzREimrHXQSQPUuAVrrjy2P0ujoHcxOGZWKlw'
    'x188To9H2qO3Wijwr+UFI5WW1vjawSGSwSXmbzAAnu0goDoATeRmCLD/8N+9kuuv+df4P/jMzQjmPSujK7ugX/EPMjnciRG2KL1T'
    'JgXB5irrYKWiUSIRAysD5OqT02gNbGaBbCfCK8R7XnmL4AutcZ7OPonWyJ75ByyNgx/21L/7d/ILDEasQTOFPQb55A7e8jO+J8Mz'
    '6nAc+1Mwy2kcF02AzX0ijue5mMfBAthpiOEKy/pSyQLk87fh2wmfdip2AJdOab03ajkvYH5Whwi4ZrMeXsE+r+C3dz7+7NnnL+40'
    '7rz44DcvHjz/4MGd31nqtFAG8F9Gony18uDsswDVEbtgDUr7i8DyGqDwlWVKfx9HkwDwabfEDghDJjCVzL1y5eo+yMbBMqIl1q+B'
    'buOh/Qm57BUw+Y7HPMr8umaeo1mR1k3ztfkN8OCBbr2VhNh+PspnZM6CnhFQ7sKIUkjnCmZa6B3GVd75GOlZeN/TURalwHXvKFBT'
    'WbZWBUgiN6EIiVaq7nmghgWwJOSHHqEYTR6wNAblgLi93KplDH5d42P0oRVn9gWLM6Ii+r2Wd/3M8K4KB/yZfWcLQHOWwyaVsVs5'
    'E2tlYCbu7gaNEa0haI2A82Ht56NZDDN4DvMBKl6qphptueRNgdfN+II4cPuO+qXztt+2f6dXFIceetxUYlgzBYUDK53bxANhKs/l'
    'xBuCnqDqN+R9sIizsxkq4nQrcD89+J7/GGmo+hIPUqPJj4s0BfDcQQUG9CLElzulgaJZFvHzaTRPLqNtQ3iPWap93VCvUO/kU+mH'
    'd5qHP1ft5deqedimD6Tsg3l3nszCYfu1M4rWS4AnpB8E43OtYuDWa3xvyQd9ba+khL3eYyK9u6+9Ap6zk+IIm+4Buzlt3D+QM+Kx'
    'w8rKnIJpvJs2cM9dzTz3c6XZmD9I67h8Uqx0wcSYAZ5CpqrTWNJBIyYtTzzZ0rGMpkDB4VKXNHEfN2zdF89nxcHGBZ/zVW5+3TBH'
    'm3JkoSHBP+rCGet+YuhUr3RS8xqQyfnHP/7+vyQjilfOuVlgS53qjmr6tErKnqDUEDkkQTdkxCxfPhhPjvuTk5YwL7gYUT1dHKRr'
    'TNGpaePN5yT8GZ1vAFxypOUp5QGPKYU3GFPCTXkdTmT7LAjX7AR8Ji0puE0rJ42u1sLUzbnmIAqX2p8pQYGW+hUddqbjSPUhDhH3'
    'tFYOg3JEXKflmjwSClZhtbj1DYacErxwku7RWYcObU5ZJqSCx2ZUyKA7SnJMxM2gnVcPAOWSCDeBJb4q59McWQHLiCi2ydkaDD2S'
    'h9j0F+u1niVlujhy6OKlOUIiJwrBTLq1FH7QMWScBoqJUbg4fxWZKVTgaOYSS0dSqkiUoCA6ajV+4fPaCYowISgRvNHhivOntH5J'
    'gWkpbhnOkNXreqbzMaRvHbbiSahOHptmwU+b9QpbeJkBDdrFUpDHKfSymVyY4eIXnlmg5wA3VACuczVNDHclAWzuAOn44uF7Ce4H'
    'JX5EMajtiQq6Z69kU9jufk6FupOVodPNQtkvpkw6MI8raDD8icel2wmf6AxcKvyUuOi2M1+RUEzmSAK8jZ3JY+oDKpElavwxSr5e'
    '65DkTz876qXtw8z9294pUzA3JOOmfCAWjwo5f9qLxJeSQUzYeyi5natSNSXHuBvmjEQ+uA/TAmNVk8liD0qU5m0SWgYWTSnmb//M'
    'hQo6E7Euz49Hi8ypWjrlR4cAzHFjnOftoGUdvqxtubWNalFKo47Wc18WzrbQh5nHfDhvSx75yhzJ6mXfOO2n8GYW/V9pofTU5Wr6'
    'eEY5IIq60FIknY+dc8+NCqj8IbbZnJEuKpUknWpdpk3vjvRBdrqln5PHawCJEKzHDwt0aRyDjsviQp9vim1d3c61peaW0yobwUwx'
    'wArMFSsxiUENk+AE+mBFZZT06D496uT7WwmMDcE4cRLev6/7IsJnyx5xYiwvRBERFPriw+d0FGiC5a5uHZF5uYYwhjeppClyTyPA'
    'POckDVpGsZpjDwRJWQ6T6RDRZBahdW6SN4F/v/0Tp4g1uEgv4OuUgPfj7//1ccLuSWR+gU0v2ejTiuaonxFmIjhW1LGdD5ilk5MC'
    'm8LiZKQ4t1IPiwBeFKIgoxoEnpkIQKMzhUlZnOm2BIDlT2IYCuwpTJSKqVOzPr/Xqd0kPXIud2IBjklCARhHU8yCgA+eQ5qmrFlh'
    'IIfSJfqMUYz0jzHNTpIvScLy9FvqBR2MLV+dLEV7apRpZ+eVhJoszArWfupvQRI6WmiYcNDUPSL44SyR0nW/CCITdhMZPZSrJ57S'
    'QZcUy8R6E8womruKrnfz46SleEIV7XbJFbOg5zdMKFgwjFuI7j9LFqKy6EMDJPupMMKM2YuJupZmRWUpteWdI1q0G7um2CsKKErb'
    'B/F0YlIYAn3eI2ZOSeWMTmNhZcCtTfSKPlDoSB8T1FL9xGpb53xNirWkSug0CYdHCIvwmcOXUnxnaiGVra8cY+FxYlqbF5zA/sA2'
    'YmauZC66StpD56rWMLklLUsVOpKW0rJtjWRh7QfvGAlMfaBa4I9h0U8RMXUBGG75g/2HDXT9bbBSgbmlybG6oKQZwf4LA4BTdEdK'
    '+g0+NiUiARUWUABrHCmpC1eB7YSZ/9Kc5QoKeWpMZHrVbkzDISqHquO4VMWQ29MlON1JSYdlgAYyK2rAQSV1ptw6kDIsPPv0W8Pm'
    'nFP7Wuoj2N0kBZr3acG0C+bSTZscKiae6bVv0+TCAGuHkSlGhPak8BVUM2MPr9pHZIeds1mreKvmZCPJaXHa99rtj+uxQtsKqHPZ'
    'eio1jWeYiEIwZ3I1eoLODNTs3+14KJl6rCpZ7JIacykcoVN1UIl0srY5NY1aCevDQmmKWOWMvI3a3sekjSF567rIOCjlq0idGGg5'
    'zGk2Xg0KZSLREudrm7ktU5WMVhLRAdbeTOnAPtP7JnAYjT7RDXkHModdPpZbTmcWIthwK2jjDhFF4iyxTcj2qLyIFOzQJkpKGroV'
    'sSxJ5HTsC8qMA6YG8JijPoBN+IWFcHmy9r+vQT+YTuUQU1vML2mb3tnympxoez9hfSY24nWtC1/piEIHovoA3fsvmd8GVgHRrV9f'
    'RFwpZ5LrTfL/VfXXNsuI69D4BEnPICwbiNb+MJTf0oeuiTNHezw2rtdlaRNzbcW2MU78BgPCiRulQms2J9Ds8Y9631emwjo2HeXY'
    'dBpHmDbFBdXIj9mQkbT+bbXfpnAalstnL7PgxdeSRS61wiY76rNyWbLFp0IzasC9p4+e2618IPhqennonaTOGPVtOnh/GNPx4jOs'
    'F32M/zhtDHSjA92dgxxUpj+GTjLGnkusEtEJw6ZNhnfEMOasStIch9vxhAhUNy+AUSzGxAGEKyV0mKeZhOjqusEHVZBh2yMqYeae'
    '6Yijo5QOZpQuAHxcp1RHxIHrYaJOOCW+wil93KtENEW0arJNXkjzDQIeEeunBR24xtbVLHJ1nVkxJf3GHi0umdecaThPKFRU6IOz'
    'LOOXLgw0LV1Ay23Z8SZ4IBjz5LgK1xY/U+0OtWmOpqjASGk/LVRgSDDXyfeS8sduQOkEiZl2gOD/9n902u22mmfSuMbOfJomLKZg'
    'f7M4CE1N8Irp94RSnClFGb0kIO24HED08oZWUPi1XP6Ej4JqEICNhMuDucs+L9yqV9S+Ys1/dTt69YQ7jnJ6dkidKakLgukxatsX'
    'UNH/FPtM84b6XU2LLD+x1gOe1bVauBSXhMh5x+eFVygL4rUYcbtF8p5RWaExs8wR05rsuGEXci1yDHCfffZ8myKstXGCS5kxlRoY'
    'AR5oqsXU+WTqHsNDh4hwmRh3RRKHQ+siS0xbcQ4O52vseob+oaphL/UOxiticyI3UksWCFqIDlGqzC4X3AkRYZeJ0LrdbWdz9yAo'
    'mbjp2UgtG/fRcxR91f3qwLSik1TgQtcR4kFIdJeS4iV2RaN9b/quk3/B9OASdSlBT/sn2M7WlbHoQuWqIdO5Sbwybt2bbcdem9WO'
    'm9k96HCc56X1a3TY0WEbZXjGnJXlga78eWlL+MgZYDv01BVtOi17CBiiL5Prl6H7q18NnzwZnp625vO5afpnGwK228NOd9hrt4AF'
    'lJvc47XesD1oDcw10A3LOe7sNbUNTMR7YeeF+uoHlD+ivCIONOapv7xvptjy7qVtPQTgo+pVPnMG+NISLRQ5OlYfCELrpNdpOtOW'
    'CBnMYBRHZ0FKFOl0/nYqVrhW0u6JPpIGj4c3h+GwGq/9u9SvWFukDb+5UlxXEYDnDPzBqZ6rsUodD4x4P5FNWxvVFUvCEmJbJoyd'
    'osThoItecTp6LRq443PaMl2VSyUFAM4LsPJybV7FAvs332LZq3PQUCygTKPgjMkkVKwiSiRF8hHAMDOaka7PTImvql9HmI4kTbTU'
    'qJgkacG9t7KYK39kqNj1kuI5rpGufImpxIrsZVRM3nxLXixD2jqOSW+1x0G6UY+zxLQbe5Zgp7YN201OZzfuGmpru1mZkma+awkb'
    'SitGJAGsg5QzuNC2Ta7R8JFoM2BImFjP3ogTERxOorq2d6oa/RZuBDbHeL25CLoH3QpH6hJHsjaM5U2gSsyCuWZET9ZsgCInf/tn'
    'lYAdjJhIVjlie9DwOj6R68E6GFbo8Eykk2Cw0gIMm1VaqJtgIfW35HiucUuQIazf4DpNqPcqlyDHVZL14meOVWQDZ0BL1P7JYNqF'
    '6aP1acz4jfFwmiIKTWRDjuzW9XBy+CZjnu57aaOf4rz1n6EuHRfAB3n6qCiuF47xEKpO+RisZ7pxjm3stjYemcDpve77TsU/Xj0/'
    'e2gfNj1xDSi2RBOB65uzrzvWsYWdWwXQdD46+pGQusEIClfIDRnV5CdUfolAkVUv2UmLB9dpN0CJfa3J0dRyggFLYzIYP74Oq5V3'
    'Ww/qWGcmXGrWxP4tJjMdwmB0Kvu22LWFvFLkiXFdobNjfUEaugZr7L2WYwP2zD1YNpMZPu1039t9ACbox3tucxWsPVsETlQDZz7W'
    'ZLpuORJY7T6Ex5/e6HEWGICKPA7ans9sc7/fojP6cbInDlq+h8rGnOYsyM2Nh0q7paTpyDO3EVlBgSVTSMoRUFYYHoCW8FAftsr6'
    '7HxtdAFgLiAFf/h+iqeupUnIgQQdonCkdmQ4mZF3Dj2/tGcQalc7h1Zqmi/oPToFtOPID+OSrh+3JcZYlc4aEqtqX7HmXbiqt26c'
    'zm5zo/6OE68hpXfmLCfdSGwr4aCkew6l0zptEZtqMquFb5EF4hroHvQqoqBH9Mk6y1QHbp3a53LLf2I3lQJ1044f10x95dZz40oD'
    'dpsWZ7EZwlTioy1YpkmOC2GP+bd/UaiQYx4rH+XJteTCDoBpUs83HCOV6rlNkExTUFRmho414rG629nvtZVTiOz2BSRebQ7Bdrs6'
    'gNZKRwoSf6PoMKbHoCULGBlz9RvyctwfX0Fjlo8oiK6ecFODhG5Minxt53xItBehEnfq1kAVHjKvZ868TMf6xPNxobxzY5xm2QVt'
    'P9vSrPtgQvFIN/+ybJa9GBvx+3CKaTLDlDJKesHuuOZ8aTnx2jjw6VgE55jHhnNkgWUplAsUmjpE6rLwrRDZ46dfnT57/uDl4y8/'
    '+OzjB19R1y6hMRHNTmVvLM1/1EMq/pSGZ6VYuy2LNo21C9uSno+nMtXlBeb8gNI8i1exPmRPF0fKrjA/Is0zcKZvTv0GzdRslS5K'
    '/7p70Nf9jGNQ1/J7GCwEhRbDOqBZAPXm58itU07Fy7R1lkk3Ry2G4XMRStRdTHPAb2UO7ihAyR6vQ+5hYNPLlDntbekeWmuoQEOF'
    '6rdE3UVoydnGhUE2eILO4iSCRzmAFlps2rA47SfEHMGIdZRFAGOmzAxG9gSk8QLh5MVBwWkZz9b5OQCGPE4MO0BPNC3DRdjVAGK3'
    '9dqxXYjX8nZiRITPIysudJs88R05/JrGhFnmWGw61AcB8MubMP8YUzJxkJlyJnDvXrt12GqzHoJem3v3Oq3DjjGdn4lXFTt+7KsH'
    'y+XHQKhIfBIzZ4ZjzgXmXk+kkehuIVc2yAhG3YPOgVNQf0D0raOnD2BT9OeHQm0AHet38AvqK0mibjdeeVa4iDh7jKFnNDZbBi9T'
    'cDrsIl8tX3/oGMN8tLYV+W7qp/j2AS0oHu0Z2uZdficpzBP5S1VrkUao2OFEEzPZIMafASZt3egPTa8k0NywnRzpYHtOJoeNzmu4'
    'eMkA7tHdvieFFCPU5kp+FA62STtmXDfqB9y9VrspbhhzJqG/Je5s1u1q3l6fI1/hEls6cbUu8dcxg+AWLDBlp8+X2v14b3/36V7D'
    '1bM+3n+K9oM5r4/VBHiQvBeAD3KOKHlFdTcX9fzBk/3Tf/w0zj1//CrjDnnEbCi98UrCQVoF2jl0aOeQoETsg/oBY3TTnJbjN8er'
    'UYl0tHRj6tfYZ8xRCjZ+zDFluZftoWNtdLZ0B73yKz4L4EvyuNhJkLq4WpNvmbVSmJZzyJNp3nTiTgI1slk8j7Gk2mmeReSl821Q'
    'fTH9CZyQpRwGoD0jc4qwY9cH6dvCmUUo7dlBYDvKtk3D4RXKK1YSYWTsHsED8akQuv9TZM4J1yfDr6mRrVFNdXoyJ+xSN0Jm0l8F'
    'l51Dox+Umxc4ykmm+0GA0WMtWa02xUlJoBody2hRvronXeylFSf3TmPwup1oErmP9YWAOnAgI8Q6YHIMNnTWro56otuNsloaJsQl'
    'rTL4Jde0INMtuwwpb5MGhnRKzP0EBT6LH4fqGPc0kW2TSrp7Iu46EdWR+tWzz4dUPDRT/1jE46k6BYPeiiB7ROcnJoCvPa0fLNhV'
    '+OjZ58AdaSA8FBp4CQ93+gX8DBeBq5RfoHbh9j1ukIOP76LytQ//DPYchNaN2xOTWuH5QrIIO9The1r8YtMySLaVkB71InzHibqg'
    'Xv/SCwTer/VyS3Xk9sLxjHKIZ5rN4hHphpqXf9SCbw35eUBsCX8aAEdwl0gxb2535ebsJ+ocHv/qn7NL2PDz6HKMH1s8gkT6bP5G'
    'pw3KB2cmfGjcMJHAXbobgdWtbWBWGJwem3ohj8U7qpXFIUHdavvhyrG+GgQcOf/J2Fk67UJ98fA5Jj2uuSGcJPcswfKTY0PR6yuH'
    'K9JA2orWxzCwGx5JRdwSwimdNO6XVPAfc5MV0gWdGX386B9PVB5Q5r7TSpeb0QD3QEn36PmHSOVaz0VU5Db7SzTjcsrD1d2o7akb'
    'DSepxuUbfJ5EMsK1vf0L7gtAr9KWBE9Svn8LSCefz+7f+m9iq7Ae'
)


def help_document_path(directory=None):
    """Zapisz wbudowaną instrukcję poza katalogiem aplikacji i zwróć jej ścieżkę."""
    import base64
    import zlib
    content = zlib.decompress(base64.b64decode(_HELP_HTML_ZLIB_BASE64))
    gpu_help = """<section><h2>GPU w MX Linux — 2.6.19</h2>
<p>W zakładce Konwersja wybierz Enkoder CPU / GPU. Auto w Linuksie próbuje kolejno
NVIDIA NVENC, VAAPI, Intel Quick Sync i CPU. W Windows pierwszeństwo ma Intel Quick Sync.
Przycisk Sprawdź karty i dostępne enkodery GPU uruchamia próby H.264 i HEVC 8/10-bit
oraz pozwala zapisać raport z informacją o sterownikach.</p>
<p>Dekodowanie Auto sprawdza również konkretny film. Proste skalowanie może działać
w całości na GPU. Inne filtry i montaż zachowują swoje działanie na CPU; obraz nadal
koduje wybrany enkoder GPU. Dziennik podaje faktyczną ścieżkę i przyczynę ponowienia.
Ręcznie wybrany enkoder GPU zgłasza błąd zamiast samoczynnie przejść na kodowanie CPU.</p>
<p>Dla GTX 1050 z 2 GB VRAM pozostaw Pamięć GPU: Oszczędny (2 GB). HEVC zachowuje
wybraną głębię 10 bitów; MP4/MOV z automatycznym tagiem otrzymują hvc1.
Tryb docelowego rozmiaru używa dwóch pełnych etapów: analizy GPU CQP całego filmu,
a następnie kodowania z oryginału z bitrate dobranym do złożoności fragmentów.
Nie jest to natywne kodowanie 2-pass x264/x265 ani multipass pojedynczej klatki NVENC.
Fragmenty obrazu CFR są łączone bez rekompresji; dźwięk jest przetwarzany ciągle.
Dokładny montaż / VFR: Auto wybiera dwa przebiegi CPU; ręczny GPU zgłasza ograniczenie.
Wersja 2.6.20: nowy tryb GPU wymaga sprawdzenia na fizycznej karcie. Rozmiar jest przybliżony. Skale jakości
CRF, CQ, ICQ i CQP nie są równoważne.</p></section>"""
    content=content.replace(b'</body>',gpu_help.encode('utf-8')+b'</body>')
    folder = Path(directory) if directory is not None else user_config_path().parent/'pomoc'
    folder.mkdir(parents=True, exist_ok=True)
    path = folder/'Instrukcja_Konwerter_Wideo.html'
    if path.is_file() and path.read_bytes() == content:
        return path.resolve()
    fd, temporary = tempfile.mkstemp(prefix='.instrukcja-', suffix='.html', dir=folder)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(content)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)
    return path.resolve()


def external_program_environment():
    """Biblioteki systemowe dla przeglądarki / menedżera plików poza AppImage."""
    environment=os.environ.copy()
    if getattr(sys,'frozen',False) and sys.platform.startswith('linux'):
        original=environment.pop('LD_LIBRARY_PATH_ORIG',None)
        if original is None:
            environment.pop('LD_LIBRARY_PATH',None)
        else:
            environment['LD_LIBRARY_PATH']=original
    return environment


def open_html_help(path):
    if getattr(sys,'frozen',False) and sys.platform.startswith('linux'):
        subprocess.Popen(['xdg-open',Path(path).resolve().as_uri()],
                         env=external_program_environment(),stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL,start_new_session=True)
        return True
    return webbrowser.open(Path(path).resolve().as_uri(),new=2)


def open_path(path):
    if os.name == 'nt':
        os.startfile(str(path))
    elif sys.platform == 'darwin':
        subprocess.Popen(['open',str(path)])
    else:
        subprocess.Popen(['xdg-open',str(path)],env=external_program_environment(),
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)



def enable_file_drop(root):
    """Załaduj natywny TkDnD; moduł i biblioteki dołączają skrypty budujące."""
    from tkinterdnd2 import TkinterDnD
    return str(TkinterDnD.require(root))


def video_drop_entries(data, interpreter,containers=False):
    """Lista Tcl zachowuje spacje, klamry i znaki narodowe w nazwach plików."""
    from urllib.parse import unquote, urlsplit
    from socket import gethostname
    hostname=gethostname().casefold()
    local_hosts={'localhost','127.0.0.1','[::1]',hostname,hostname.split('.')[0]}
    entries=[]
    rejected=[]
    for value in interpreter.splitlist(data):
        raw=str(value)
        try:
            if raw.lower().startswith('file:'):
                uri=urlsplit(raw)
                require(not uri.query and not uri.fragment,'Nieprawidłowy adres pliku.')
                name=unquote(uri.path)
                if uri.netloc and unquote(uri.netloc).casefold() not in local_hosts:
                    require(os.name=='nt','Plik znajduje się na innym komputerze.')
                    name='//'+unquote(uri.netloc)+name
                elif os.name=='nt' and re.match(r'^/[A-Za-z]:/',name):
                    name=name[1:]
                path=Path(name).expanduser().absolute()
            else:
                require(not re.match(r'^[a-zA-Z][a-zA-Z0-9+.-]*://',raw),
                        'Przeciągnij lokalny plik wideo, a nie adres internetowy.')
                path=Path(raw).expanduser().absolute()
            if containers and (path.is_dir() or (path.suffix.lower()=='.txt' and path.is_file())):
                entries.append({'path':str(path),'kind':'folder' if path.is_dir() else 'list'})
                continue
            require(not path.is_dir(),'Folder dodaj przyciskiem „+ Folder”.')
            require(path.suffix.lower() in VIDEO_EXTENSIONS,'To nie jest obsługiwany plik wideo.')
            require(path.is_file(),'Plik nie istnieje lub jest niedostępny.')
            entries.append({'path':str(path)})
        except (OSError,ValueError) as exc:
            rejected.append((raw,str(exc)))
    return entries,rejected


def launch_gui():
    global tk, ttk, filedialog, messagebox
    try:
        import tkinter as tk
        from tkinter import ttk, filedialog, messagebox
    except ImportError:
        print('Brak tkinter. Linux/MX: sudo apt install python3-tk. Windows: doinstaluj Tcl/Tk w instalatorze Pythona.')
        return 2
    root = tk.Tk()
    app = ConverterApp(root)
    root.mainloop()
    return 0


# Zasoby graficzne są osadzone: aplikacja nadal nie wymaga Pillow ani plików ikon.
UI_ASSETS = {
    "icon_film_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADI0lEQVR42p1US2hcVRj+/nPOfczceYUgFBtTim2maXFlF25UZu2jYEgXrhRcKAhSdNNVcOHKXSOCixQXLmqDhCLUjRiKoJugtR0zqRKcmVolljZm7tw793HO+V00Q0OcaasfHDiL73+c7/z/R9gDZiYAw2MxGgIAA2AiYjwMzCzwH/GgGDW8EJG9eLHpPv38kZfyTM9p1m+7xaoG7uwyJpHFO8oRziIxVnpbf18monhcYhpWvdHpNwol7zPlOAeYgbDX590nY09xUa0GSFMLITgaxMmZmalgadjY/sSSiEyrG64VCl437idfS0cuwvDrLEUKADDGAiAWbMD0EUArnu9uJUl69vh02R/ZMQCs/95/sVYpLG9vRz+4rnPLavNC/YlSMCqg1Q27ruN0kizdqtWCV3phemp2Kvhy1A9DGCuNNiyEOEpMzzCQNjfvTt+4FZ3/afPuUwCw+hv7V//kgIgMCVGXQp40mpkIYqzGRGTX270fSYkvBkn8eblY+UWlg4lEqmulslftR9mZ2anS+d2O22z5A0i+DiuuHD9U9kbOJBHZVid6uTZRPAbLc6ViZdEYHQ0cIQHqZEn2qhTyjfVu+HGz2XSJ4Lie+yZBvF+tFZyNTu/UuGEHwZDWFgA9TkAdgBZUIQJk1NMtYmwLoiO3T5ywzNBCioMAjmptASXxSFIYqy94yv9VDOJa5jpr5bL3WByZpZmDhXcBYKMbtu0jSKHuS+HXd3aSOd/xn9W5jtPShFFZdCnq67X6VPHC6iqr8swfLlso13PfyvPsTqV6T4pjhyqXRm+eBGe5gbV2kiFcEPTtuK0bhw+/NyQ2GqQB6NbNMBNCTDLI08aykK59oBStbviz7znfRlF62XHVCoFPcm4TeC6MTQ0BpKxrNPQ3YHwqJbWNxdLsdInGJZYAeONm9FoQeJ+AlBICyNIcvM+7iADPd6BzhlKEMOx/eO37r84C8zh9msy/Ng9gAoivbv41UwnKjUyb5wybc5KVBfJdqgNDWkjId0jKK0qI75484F1/qAUuLCz8H9ukse42wl8JAJaXRwfMz9+n73e0vfgHFh2Sp8mm9tEAAAAASUVORK5CYII=",
    "icon_film_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADOklEQVR42rWUTYhcRRDH/1Xd782b2TVrEkWJxBxcI2xu4jEIQeLFL1QmBz8yiRcPBt2IB0N2fPuSKILoDK4IBqIZzSGZQdYg5CRCEDyFGFxW1wQ0BoJu0IisM/M+uro8rAF3nfHj4B+ahu6q6uJH9R9YIaU4Vq6220ZVadCqttsmjpWhSvg3iuOY8R/1dzkrXq1W43DTnZsfEHGPosj3uHWRw9U/LtcB9mpqKSjNENHsUt47dTh5uje0cBwrA9NYCse3WRMcY2tvVlXkaU+VSFd1wVF5BM4VIFC3yIu9a9yFI8A0koT8ithqtW06nR0yebB1JghLl1yRfQLiGS+62xBnACDkPRERqYoq3oLqrA2DRVcU+5r1WjQUxfOvHLs/DMudtLd0lk1wWVXua0ztHBmUMHmodcmw+V6cW4wqo4+kae+h5tTOj1fHWQDwXowXUSK+nUg3qtfs2bh1qw15WqVoNF56aq4WvxfdMGqMTyEgvoOYN3rvFVAeyjhJyE8eOPoFGf5Q+t0TQeW68y4r1lJgvgzDaMzl2d43pp58d7nj9y+qystMmFOl0836rtJwFAc+eDCslE9k/e4CG7MoIlsjg02pp4+Mta+q+P1e5NyYfDv5a3Dbd8zmR/XyUymqbE/T7sPNqdrJwSjYk/cCJWxQ4HoALs8sUSBG+v2vTVj6hQjjADwUjplvcd6t9V6GzjjHsXJzqnYyT/sLRDSTZv3txtix38pBoao3lkbXnPXAQqNeuzdJEgeCFkVaJ/jH8qxfDOp2FYrK8azf/YbYXFGVrVkR3RTadNqwOfP6/sePx3Fsf8CGsGLL5w3zFa/+51JUuecfUKh6ESjpeiKEUHVddN3b9d0vXAtMksQBcJOHWjkZXq+FlMSLGqz8GH+dioOteWODz1yRn2LDsyT2LkGRlsIQzuciholFRT0+VfVHDZmLXv2RZr020IyoWm2biYl5XQrGd9kwfIdAFkyQohgIztoQXgRsDNKs99rlc9E+AOh0dsggEyIA+kx8eHO5PLLNOblbBW9qQB7X6gcAFcps9DkQn4ahzxsvPjH3v9gmMNyTaXXxr7ZsWT7rDMmoLm8T81Vd7Wh/1u//DriRwZ/tZwAAAABJRU5ErkJggg==",
    "icon_film_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADVklEQVR42pVUTWicVRQ99773ffO1k8wkKVVRmjSJbaFugwwxiIPUjVpRmS7EqboXtOCmiEyzEAQXgnHjolIzRdoGiUXpSgyxkBioVQzWWGgnrQpNrGmTzN/3vZ/rohaaMVPtgfc275x73zvcd4A7IUIlES6IKBEhtCwRoYKIKokwRAj/ByUpMe4RJZG2mg1dC6dOhZ0jg8+axL4Ysnu9uZUtVv457OlBdO26Np08BsbkytLyma+G9tfbFr7ddfHKTF5F6eMc6gdEBGatKgLIBjIRh9lO+DgBmGumXj800Jc7CgCjRH4DtyCiJohcsfLduSCKrpp67WvSesw7eY0UxwAAZ70HSDM5D3wET5MqCpdc3Dxc7h+O2lpRXJx7JpXtmIhXVs+rlP7DW//0+M5cejNBsTJ7lXVwxZtkKezKvBDfWHvu+ODwl608DQDworx1AsW7RGgHBHHx0tle1uERYxsffDb4xPwrlanIRd0KcdMRYw8x7xDrhDRzW49HifzLl2Z+YEWfm1p8MpVJXxSruz2aP4Ud6WzSqB8q9+Y+ufW62UUY9y5Het4bN10eeCzV1oqDl2f3h12Zk/HNtQUO9JI4NyKa+sjIF6T1e4C87Y35sVn//c0t6d4KaX3NO3M9zHTuS25Wny8P5E63FmYAEBB5a0FEDxKwRwBrSRFIlKk3fgHJDWJ+ePmR7R4QS4oeIsEusQ5Qm48bl0S4PJA7nazXFkAyVmuafUqprG3CQGh71JM9D8HC+M7cU9OUt0IkrtZ4hzS9ZKpVU+779203WtGdORGvrv/KipfF+pGOrR33VxvVI8R87tPeR0+Upqb097vXw+7kvous1bJY+1eQ6XwyWd3cCg0AXol4YwGRbQBCENla/U873p9/6zZxNJ+3AOzBymxCird5IynvnIhif9epKFZmf9ZhcDapN8+oMJgUT0OAayIVAg3rPBGRVo588o04OqYDLDrnj5b7hzcNIyqIqL2AXF6cezVIb/mYiDQxw8Zxy4cGiAAVpeCNA2uFpLr+fmPut8MAMHHggNsshAiAFC98u1t1pfPemMe9kw+1Vt4YAwAIggDWOibGG4r0NIhmjvUOzf93BJbuPTbvlsnUmq8XAAImgIk2isKtbS8grYl2J/4GmBqzQFdHynAAAAAASUVORK5CYII=",
    "icon_film_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACyklEQVR42rWUMYicRRTHf2/m229PFA4NB6LEa4znruxVlmpIERs1QcM2VloKggZsRAQbQbEQPBuRiIWFYZHzEFKJsAjaaAz7kdvTxpwgeqCmuTv9vp15f4tbQ3K5jbHwDzPMzP//3jzevHlwLQwI9Ptxur5+7HFhur8pBP47Ztpce2u3W95S2BMZP9Uke57bmsQfU+4OYLssykIrUbb6Z3n5HN/+snsjxwGg3escI8SPCHYnCLIL0P4ILUYkB9gh63RdrZ+Zcn61sJg6z8CbSF+T0udYWHH8WbAawGQuySyErJzeRbZKZMtgBXh/ZirK5Qcet2gDpXzeLPyM/LG6Gt96kEG53PkJC5vmvmVFfMqzTjaji5/t1xUAyCMKMjgi02GDeq7bvccLvSb525Pq+4rFxTnm5yOaZGBJZocRIni4UY693et8Z/CJp/qsteZ+qK11e6lmZCHO4/l0PRp/sBdx95LE62p5FScM62qjPTsVve4JK8JZUt5QsC1zPVROtFi37FNCfAP5K8gvNDm8WEZ+tGC/yv23UMTjnvKTTTVem1GHMiSAuxBLmCW5G2bRvB4bXMbCvSwsOKYkuBvsiATE2QUemmq8RvYNgxVL9XFgfjulCdICsX0e00YzWn+U4TCBSa5XveVPk9OkuXB9tP88npe97gmKsKSUT6loP2zSLnNz2dCau76ZjMYfc/RowfZ2SbNbhBCeUwq/WxFaZa9z8qBU7FWFmZCQcciwEiOxs5Pqzc2XriiHwwQkep1GcMiktiRhwf+tKi7KwpekdM6KuOoTPWgh/AVAzBnJrIhZWV/I+BBxKcjO1NW6Hey4348MBmovd57BwnuYFRjgmvEqAaTpf/W36tH6y1MmH9SEDFC5fP99ZuGYpEcc3iEEZzJVtAD3EOAFMxu6x68mVVX9X23TbpYI9PvTswEM9rH9KxMMBtrf0a7G33y6WnePtQn+AAAAAElFTkSuQmCC",
    "icon_folder_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACHUlEQVR42rVUTWtTQRQ9d2Ze0770I1ERLGIWhVJtN9KNutKd+AO686dIf4m6tyvdFDe+lUjBR0H6ESMhbWpX6Ve+85LMHBeNWMh7sVV64XIZZjhz5t4zB7imEAAgKUn7IuKu5eYRl/49fuxHi/vHvS/ffzZLu+V6OX/Q2Cuf9AvbpcYLACgUCqkgoCH/ZHBe9eoqVRymAQCq/kIq5T9qNduvoFREB9LJ/ITvvS0WT+bn5m5Ur0rWAIAjs51215IqI459AGg1m9FMZup2Lept5A/qnwEoAOf9dhAq2ExmMlutR68XZsfXY4EBwPOMFomei6jfY3NnZ/VPIuKDWB4aOeHSaTys1d0mgHhgrU2lWm3yQW566bJPLRZPZo4q0ZHqSxi3rwCAznoiglLpNENSkdSDOpTvtrbGSKreeOqZ0lpHPe4k9hgAAaDXs05EHEkRESbIz4mI2y03ltqtTmsnXD9MZHxVaQ/KYwh2VlZWLDksOXNxkUoZHQSBCcNQgiCIYfwUYRgKSeYPGotCfLxA0A3rGCAJl8tlTi9DOQho7t03d7pduzFSxxTxJqfSenuv+lIb1QE0YO3waX0uNGdrd31/eqzrWt8AYG0NjAW21m65fr/seeaNc05IK4hziMH38P0J1qrt93bMzw+8xMW6GwB8+HroP1meNZUjUJ8eJxqPzd7kwi2IiNQGMhEkKOj/HGyUH/8LuAgAJDAF8At5/Cw6Fg21NAAAAABJRU5ErkJggg==",
    "icon_folder_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACPElEQVR42rWUPWgUURSFz30zOzuzCeSnECPWKZw0YqF2prOzENJowCpWwaSKgvoYYmEjaCUu/qaNjSCKEPwpLFKIIO5iKYJarBg3bnZmd2busUjAaHYTE8xtXvHuOe++7717gd0MkkJSAArWVpJirTW7euhOdC4ATF29HxYkuJ2n7b0KdQSihWKxncTJlIg8mZy8URwc/J4Dx/4QV8MaD1QqjKJI/zYWAJi+MncyCHofxs3GJYi0SLLge8PM9MSy/Bwunz9b31HFAhlI01ZOoB/UDADSpNXyg549PYm/OD079xqgAUQBgEIRIveD3oF2Et+5dvH0047GAOA4rpOl7eOQVaQENW42notICcJDIADhb/Yi6hX9g62k+RZAZ2OF1JJ4hdcvnxn516vOzNzqW3Hr30i+6YoCmhVEBOfsvf5+fFwOw1AqlQo3wZf98IJRTxwnz9Jqd8bGECQUrkZRpCRlbGyso7G1LzSKRnV6dm4kbSfNr9XHnzvlbbsBwrDGVcY4CkF1fn4+t5am6+MBQOYbx1rrlstlsdZuqPglgIWFJbHWsg6GQjxb2zEAdIOxUVJBvXnh1NJWFb8CYK11HccdYp4tbvqPKSh4xZIzNftg3IgkcADkG5NVRAzJuur+wPO9OG68A4BqtcbO3418n2v+yRhzl6rCXKTL4ICCWvB8JsnKo740+EBSRNC5pQFgYsKWhsLDbjP5wqRZ7Dp4/FKLpX0jEo0fWV7nwf86wTaLdYYUchvCVVpdFb8AEr8WAjiurr8AAAAASUVORK5CYII=",
    "icon_folder_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACQklEQVR42rVUQUtUURg937tv5jlvNB2QKCjSApEZiUKIauO0CFq01Z32C4L+QOj8BreVkNBmVrUwoujlQmzAQZAaIjCnQFoo2TjqzJt5954WbxaabyolP7ibe7/vfOeee88HnGiQQlKwb5GUSdI60abHKbMBYOJrIaM6nEe67p+hMUosMbbrNpo7uw9mRebuf55zVtYTOps9WFxClumpKeZyORMJLDSDtuNc17XaQ4j40CBhBlQ8PjO6+npg+tLtCgDMH5UxwZSu+9pAeoQmoLIQVGu+03PqdKLZWZgoLy4AYgE0Yb4ISO2kulON6s7jp+evvYwEBgCJ2Ur2eAciAAEIjP+z8haWuAIMgwRaagsIiJhY0r3arFSXAUQDW2JtNCvbnL14c+hfrzq6utStNn5swqDYVgpDxCCCe2vLPX19V7ZLgKRD3oei9DFvpzOjwWq5cEtUhzKmUWoLLCAJIGj6JidiQApEIoEn6ZmciJkoLw4Fe7W9evH7elTekQ2QQbbVUG4QKOXHxnSUkewDXnBcNeJ59k6xKJ2eF8n4TbEokyTXyu8zsOTVPoIm4h+DJMyzC5e3/sZ4HsCI59n9A11ndSMohLvvojXWRCzelVTjXxbGoew6AEDrQ8milBAgA33Odt24DqorAFDKbzD68ZT1wWj9TezYExgTDiQ5PCJoDAAxsWSCjUr1eT2R/ERS5DcZwg/RirtLL9z+4UF7d1PT36q0HTxOKmCyd1CmpXcbLRuGjvmPE+xPIccGD6Viu+Nfo7IQrhMYWX4AAAAASUVORK5CYII=",
    "icon_folder_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAB1UlEQVR42rWUz2pTQRTGf9/MvYkNgbRCg6GWQimFJlURV66COxcFF659B1/AN1FfICK4UdwIWbhooQimtF25EFyI0hIJtU3uzHGRgNXclETswHCYOXN+880fPrikpr9iXj5e9uazF6W3NhrCPSXaNWQeU5RzfQvhcX/v4DVra0WWlsJYdbVqtFqWdyoBFG42HipxL2yQPQHOEIZz6zIelJKf68e7n7qzKk4AzFhQjEEwD2QAFuIZSVI9GVzZLtyov0fmMA2VyQQEOb9gITzrdw7e5IKHi+XB7oMDA4loWfYOqSTZHQyGiWEARSX+tpl9APLBIn4jyM46h5tTn3V1tVJ0+i6z3by0G8lNAVhZmR/N+VEc7/V6AXCFUvEeyCtjfzJYMgDSNI5eeHJfXBxGuU1iODltNL5coHiG1m7bSMtdxD6tVsjjJH+M5uY8zWZCryfKZcsF93pia8t42WoYvAWg2XS02zEPbJhFOp3jqVSXywlONZltX/yPIZX3Pm1sPJLT6aTFZiZJxtHX6yRpIQz08fz1jCtW3DPzn53jOSCU7w+SwCzivBHCqyxyOMmofgNqtRLLywndrhHCZOPx3q5WKjra2flxjmH/1cGmtcR/gU9U+gvs0bQW6ejZLgAAAABJRU5ErkJggg==",
    "icon_file_plus_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACZ0lEQVR42r1UO0xUURScufftvv2AWcQIGD6hQQlqTDD2xlaNnXYWmhgsTDQx0cIstBZWRis7Y0GksTQhdMZYagiYCMKCRikQ2P/ue3csWDYI8sRCT3k+c+fMOfcA/8gIAJJIUtOL+aFMW8vA+nqehKUFEAKwAI1nj6x98Z8ODyMAAJKKAvYAYHQUBCBDPI9ZnDIwgeRs2EhyhDo7UsaF5SEydWNqSp6kMAr8F8YzS4U5Q/OKpVLWP9xuVz8vKJ1udWGqpYsK3nZ0pjMr30vPjnanr0uyANxe4N7Oh5zC2uDAoY3tzvdz+aSfsP7K1+JVL+49mP9WeULypiQ2yO0CNzsdAq0kSoqNj4/bKclLJ6yfSiWTsOZCtVbLdXX4I7PLhRfTQCybzXI/UswTmjjW03pXkkcy2EqcyRUeJVP+2UqpWjbGpEMXnqgrbD/Zl/mxVR8lRdMWFuBlJXd5OX+JTvXB3pY7zUfm1y/CMxOJahDuVW/2CvT3szJGOoK3YezDplSSoTWJqNpI4I+54pm5VfUS+AShNr+qvpnF4mmS7nfDitwKAhTgNofoJuNES31z6C5OLNSoPIADNCaUHPcNLEBsdBEgPEegFdAtAIMARiSuAYCcsyC0b+Dtdrw38w4AZpbyDwAE3W2c/JtbsUtjB1ISczklJXkI9ZjW3JfkvcnlklGfIpqxVGnsZLnhebktGgDAh7nVsheLmT8foSYDV0ynUvdmlwtXIHkA1bgJIBlCogDn+/GDtWq9sGENGx1EMzay17yYPa+SYgAIiuDWYAUDI8EpkfBcEIavh3vaNkYBjm2u4P+xnxiRKEJt8iK6AAAAAElFTkSuQmCC",
    "icon_file_plus_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACkklEQVR42r1UTUiUURQ9571vftScdMxFbYIWQbVp1T7aVrRJXKkROFggzkwLA+XNpxMYLiYoiizCJmmhtWoXiPuoFoG7CHMREYnTOOOMft/3bgtnSsGfDOos73333PvOO+8C/wgEABEhSRkYmTwVaWo+Xi2XqBRZPyQkNXlkpa38YKK31xcAJGU3YgcAmMmwVj+llTpNBR+ABgTYKJemg3GF73IKZCJjjANIAOxMrgAAmYwAgAVi1dLKncBTbRGt26xn476vWsTy5EphqdDY3NKbyj577LquPz09o+o33nHiX7oQFMj6XberuDnef+tRAxGNFIvL3Y7Ww+mx5/c7OjquQYQgifq9diKu6a0hwocT75zW1k92fr6dy3oxEtLRBlmrXPA9bzHefrgvmc23xDIzPTDGd113b2KSAlK+mDlJJDqCWngxOfo0FwpHznreeqWw9O0DRDrXot71sZvucv3xdyX+jQXHGGML+tglKnq5oa5UPZMambxolXpZrtrgjzTeDNe9UgWAgWw+CeAQgFcAYIxRJa2jEFF72m07JLOTZ8JO49d1r/JRgFh6fOposBa0u0Pdb1PZvOz1Qba6AiQgduMROQuNA/AJQKyDyEIgqysAYqQEtOAubttKLBBhzdv05ZwimyHoB3HCEn1anEKtqRZC/kqKnNvzBgAGRvPDBP3xG5dn97MrtvMxIcJkaiYai7V7P+TzPaHjGTPnFGPvQ7lUqmpHp0gl+5uYQBWk5IBKLfRiU9pHOg24TyoiWu2tcW0JQVB2wtHBZDbfKRCHoAigaw0DgRAWVodDcev5pcaGVe60LxwAMABcAKRcVY5zHt56CFSEWG6pohKqQEI6bNcC7/XtwUTRGEOSFv8LPwFBHx10+qxXqAAAAABJRU5ErkJggg==",
    "icon_file_plus_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACkklEQVR42r2US2xMYRzFz/m+e+d2OtUI6pl4RyLdSAhhQyMSC8RmpIm0BCEsJKxYyO1sbWyEREJQj0TZWEpkIqT1qI3ERrQdQ7wFfUzbmXu/YzNtinbUgv/ynPx/38l37/mAfzQEAEgEqeZX9+sTtdOXDX/7TsOyB0Ag6Xtzg7k4ew4rIwEgqUpgDwDQ0kIAkrwrtGYFyUiSHQUTSs2cYQqvP9RjPg9syGY9SDEqwH9K3NTT0UWa23FRYe3Malvo+aIolXRBtZlTitzD1Ky6qYWPn89fXrBmX1qybYCbCO79cgolV7y6bG3vWL2xqyMZeDYovPu0i4F3Yve7p2cukocgsRzuN7j5VZBkIXG/Ov30jRt2fTbr+VV+4KWSSVludcPFfM3s2Qd35R5dS+O5jzDkeIl/A5MUSM1Bn9p27IjvNTRErfNW5Yu9/ae8IFhKY5J9+TfPJNfo57+mkMm4cvKJr2Ls5HLwQoWuO7d5u5xKrYvXHh3xdnY/2GZob3HYjyfaNxMZlxY1DGWYcYSOGGtOjuihZCxMVaXdiombu56sVhXfoxS9FFztnrdPF5QKUV2G7GzqbtefCvITWCQpOgCQie4mEqmaUikCRMeEn0Ox2Aeg1vpe7KKYkwZTkiADAJHTRh92ioDDJJdL9qAhvwFA7CILTKZ548z1JeseA0BzT8cJkNGFuvq7o2Y8Wi1M+uOJIiSm8+3JUFkPjqdFHA+V9dL59iQkOoD868QOQyDVBgyWlZtj3AgA+OL+oHyYSj9GGdwyUsuBRKr6WFPuYSMBT4CAkceIMQBSciZITIuHS/1F28fxyjEKDgFkAMBqr0n4Wzgw5MuCcGOXBBgKjrJB4BjFd9oWbuoNETLDjMP/mh914SIHCoVzIwAAAABJRU5ErkJggg==",
    "icon_file_plus_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACO0lEQVR42r2UvWtUURDFfzP3vbcJxiCJNjY2IuzLlxKQdFvYqtgE0lkISiwErWzyN2gh2liKjVrZCSm2W4JBjFELQ0hSCYLEaLL73t53x2KzsrLZfBQ6zYU7w5mZM3MG/pFJx2vxRHlEnDuH9wJO/kSZCaKn87j0hMVF3/7dDzjqBFbjGeh5UA/mOtKbxE6T5s5IDreoVCKq1WI/cO3Mbsgg3j/M+vLhzNxw9mN7KNvJT5gVqeX5psbxzWQsfUq16pme1o6Oe1bchheEnIWVrc7veHS032soFc38uqibSybSx/mLF7d3gWWvyrUrlZkDhMnJGHBUKlFRCiWc9ityhRA2NElmS+Pl56Rp3Ktq3WOeBhgDAwYUVKu+sfhpg8IeoO6siPRbli+BzODcMSDsBR71HOvaWgSEZHzkGtDMlj7ea7uSsfSqCK+o14vDcdxp6+uNFjXhrggngdftLs2sT0T0MOvW7ZhIL0YRX0NmK8Bg34XyGd90p/zy8lsRsYMEEnUJxkIAcGbzVrgB0QAQDF1zGn56GCSEAqdyFGBDVAEK8ZecRMfB7mBSBpkNFjZbZKg7rPK6zL//suCBZLw8J2I+e/dh/ii3Yg9gay391FQfpVKT798eGdakUonIspharWFmchDP3cAiDcCo1eoAObxsOT4D+Namhzo4PfQREmwb0fvJeDqDEbU43z1GJsVuXBCVIcx+EYL0Ut5fFavKjaB6WbyPEWSXlg5BimEYaJBQvGF1daudjP9lvwH0xOIqVBYvPQAAAABJRU5ErkJggg==",
    "icon_upload_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAB+0lEQVR42sVSwWoTURQ9980kVBpd1o0uFDddKdiN6KKuXOsHiK7aD+hCdNEW3KjgD6jduJEBN/2BEVwaaJE2L8HUMplWUsxCZyZtMknecdGZJIbERCJ44MF7l3sP551zgTFwHFoOaeFfgqQadp8K+Xw+AwDaC55oL1zvr01NWtj/eWOv2uRRRBa86D4A5MnMVN/fKgc3v3w7aZarjVrpsF7b/96irkQPU9/H8diDpCJiiofHt87lMh+DqPWo04wvKrGuxY345dzc7PuvR8fty+flbdo7VqnrujZA0X6w1CS5V60/A4CiH25oP9oBgNJB9KBFUh8Ey72ZCS3QXv16uVpfTmtFP9zQlXDbcRwrCXNJez8WJt6UwX0lmU0Uv9GVcDupdRU6pDWJ112sksp1XTslSRWnCl3XtVcnUGqnIRT84J4YtudFNtdIAEiHmwC6IX1YXDTrIqZUqd81Cp35C7Obw4JUAOT0Iisi1vN+2xOVVyA4mxbXkn6KWRHyxSjFXWIIPhM8cUl7F7B3AYukLZBPYvAuscYGkCFpQ7ADSH38HhNZEvFtkfZAz+Nhg9oLYsjo8HrEBsjlZq5qL3wlClbPClgAIIJO+ktCtc/MZO80GnHtT8TmlMC8JnhJlFqAGKER+X3P+1/GKFE+wKf4byCpHNIiqf7mjOL7Ba70WjfbJUe6AAAAAElFTkSuQmCC",
    "icon_upload_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACOElEQVR42r1UTWsTURQ9900+RKsMQn6A4Mos3CgiuqgrdwWVyUaMdJNUEJLUgNgWX14S1FasuGyq0knwgwz0L6SgC8EuRIy41q6KLVaxajJ9t4t8ksZ0oOJZDYd7D++cd94Au8CyyoZllQ38S0gpRb/vPSEWm/MDQCJrTyazRdXN7V1U2afTd5/zxOwiJ7LFKADE5ryJi372C4V4/bqaP2P4jSUGr/3a/LkWCPrtVK44WojH614yF72iSik9fu/Z2aGhw69Z69tuvf4SzJ9qbu3SgUPm0xvTL644TmRLShaehKWUPqUUp3ILcdMMvarXfs88nIpOk6D9IJiPJq8ubv74NmqaoWIyb48pRVpK6fNyYg2ABWN5Y3312oNbl282TiXAYNeyysbsVHRhfXVlDMBy146HvpY72UlZDgBAKld8kszb71qu2vPlwf1uDzpOZAtOu68CCGkAYGYCdVw1xbWKRLYGZtwqfiJrXxzPlkaUUrrbIhH9AbjbslZK6VS+dCFxpzTyt8cjwuEMAQAJSrPQMw06g3B4mAEAjKNgOtjhG/MMnSbN91v8jiiq1aWmUX4PxikpKz7AEdUqIGWFNujzWxDedPiQkLJC33nlA4hP7poxgIAGakqdc3tmJvotJrN2jUCGF2EEg/uOJ3L2PBEMYmpEQbqxzKJ5WSwAcn3+wHnXrX0dIDysAUAwPQbjiACdYDABzS70PDAGQGAtBH3REHn8b1D3f+JjOEzHqhZ7X8+gWc8d2AZ4c/kktzegXAAAAABJRU5ErkJggg==",
    "icon_upload_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACNUlEQVR42r1UTWsTURQ9980kJa2ulC5EkYIru1CwIEXBceWuoDBdiDMJglpBdwVFF9MBNyr0D/jV6kYm+BecoOKkOIJIUwUxk6ApLtzUKqZp5l0XmWmnkqQpFc/q8bj3vHvvOfcBm0B3HEV3HAX/EhazaHfeFi76fgoAjM/eTTPw7OTd9kk/vRrN1Xy+sPSBz5WL5lbIqV37NpE8+/HFsdRA5jkJWuamhEindoX1+vnHQ6OPdMdR8uPjYTdidSOpJWwiadT84339mZeNHz+vy9VwH0gclvX6dP/g7mfZxbfN2T1HnsQFbC6U66oAyCwXL13hRc599W8DgFEpPjQCbx4AstW53FX+xtnq64lETlusK60VJAAmBf5yrXZ5Zu/ItdgJRGjqjqPM7j86sxSUJ+Sq9BM5PfiV1/1qsZMGALPiPTAr3rto/msV6tzd32uBsRgWW6JQ0AQACQAMIgLHYfKE66qaVpA2dRdPWGwJADAC74xZ9sZssqWWaJHAK/EjANAitaUZzJ02q95Yp+URw5iiaI6TELjTup7CMLRWmYwDYOyME+J4QE5C4m7HikuRlxl4D+C3xa4KlNQ8SorFrkqENwx6arGrLqCkllBIWeyqJGgeRL968DGlmcOGTSebf8XcaJdoBF4DIKWnBUkN7DhkBN49ECkEjkehRMOOxCLBjKaa6TsV1le+dyOO1A/vgzFERCMAEzNtXHdO9EYsSYgvYL6F/w1Kfj4LyNNB6LwVgk7/xR+KiQfcwTItCQAAAABJRU5ErkJggg==",
    "icon_upload_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAB50lEQVR42sWTv2sUQRTHP2/mshMEQcRLZyGIZPdu94JRRBS2tBMUrg2kUvsUokUQbLSwFlQQLUUL/4MjjaCCnl5Mb5ccqd1jd57F7Z2Xy8VLOMEvDMyP7/u+mfe+A9NhaWL5xzAHzGfA8vIcQBCH910cPhjdm1m0Ul+87Bo1dedjnUtqK7OJr68bgPnauSuuUctcUusGSdR1S3V1jWgVgGZzas1lQk39fBJdxdoNnxd3ET2NsoToE1MJ3pIXK7/andcD7vTmpGkFUNeIbuGCDS2Kx71vm4+AY4Kc6LW33mmRr+KCVy4JbwO+jJmIPwetlgfUev+pyLI7WfvHU8CgAJoDNvu6+dLVI2fwn0dijujXKAr6roheuDj8su8ifa49jE8L3lAAhjStUK2Wt9HRPgyeb0pu8TdhAxAktZtBHF0H/N4nSoaKHyuZDxqLN0r+xM9TGThD0DVETwLvAVhY0NI3ZxU9Pu4kUVkDTg35+4TTVGi1UNW2wCXStMLOjqHTgTQV2d3+iOiH4X61agDR3e3vYrg43RUQAD1arXyUkMG9/mxrb2Qc9lC1hxFGjG0ESfgMxYKUpSiDVYpybYAcsdfwvnuwcNko481zLGfEcwFBxtwwzNNPglfhp6IP+Z8wpenNEcdE/AbefqbrjoEVygAAAABJRU5ErkJggg==",
    "icon_download_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACBUlEQVR42s2UP2gUQRTGvzez3h8uqKVCTDi0SFCwMKKNtY2N1ooQEMTWws4r1MLOxkI0RdotJf1VphL8Q7zd20TizV4IgoRkd9Vjs5nPYrN4Qu4uh4U+GBjevPm9N9/MPGCEuS6161LjvzeSCgD8TvzIN1Gj33cYGxYoAEDhZYrcHLewkWARWQMR/zW4Qapmk06fq9wf12zSaYwhyUEalwDAD+MFz8TvAaDJPxIONaf/skTEep3tOUBdEJEXruvqvFhbrGetMLkjNns3O338bbFnaIYgCMoktdeN7u6S9MzOPAB4Jl70w2QFAD58jq6kJH0T3XNJHQRBeSwZVr/+uLWVkq1ucq31ZfuZZ+LllonPbWzvcm3z55PDMKQ4TiuMbohlNjN1dElErGeSecdxFki7avdsyTmiTwD2+ZmTtfskxevG10V0NjtZe32gJGT+Xf0wXvZN4gNAQJYBoN1Nbm/G5FZKtrvfnxaSAYBv4jd+mLQHfRyneK8QfCR5ifnN0xhWpyZl8VNn57RWTnXmVO3B+jorWkNIOu2NZAWUiyNfBYgSiVREsv6As9PHHhbzel16xdzrRClkcHP6DbbAxETlvNeJX4qCBsD8mNAiAKD2AAsAilBZtVK62uul34aBbQ6wrwjWRak5iBXaHLcP389TuKxVokKAj/9tm3RJTVKNMwbxfgH36kS9jBD9TwAAAABJRU5ErkJggg==",
    "icon_download_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACQElEQVR42s1UTWhTQRD+Zt9LXqwtSMSCIohCLz5QhFAKRbHg38VLy+sppVVQTyGJEWqx7WabUEENGk+iUn29KOnBmzepPXr0J4LorVcJan+J7+14aJqmaExyEecyy8zOt7vffDtAA3OcguE4BQP/vUkpBQAksm4mkZ2VtbFmrO5G27YJAEhTD5ijrV6sLnCxuIcAAIQvIF5qFdisQ0H1QGa2QCRq8iYArZTSLQFXCrSUdhAAiIgZXH2hUspriYqaZkWSmadXlBos18pMSimUUl4y415KZN1Io2ZWE6VSOOAUCgaASLhz/4N41r04NzfoM9gkkKmU0gk1czzcue8hAd2OUzBKpXCgHjD9KZiafjbU1t4+u7L8/Tz7/imAuoXA5YDV9v6ntz6dux690YgKQ0opFhYWOD7l9vf2DXSdOXHk883J2NtjvecWDRLPQbSbwbuEMK9q7d3PjUVHwUxx41B/z+mBrjevXnzaxNhGhW2nN/Qq6BoLfUsppWP5l1Z+fHjG9/0RK7Szq6MjfEBrnc+NRVOxfN4CEZNAijTf3oBJ/85xsfi6Qge/A2NNynkzXFrmZK6w497EsLu6+iOzvPTtzt3xoVEpn4RMb6+Qct4kFh8IWGlGbkENlJXq2yan/MTI5JYUL6xvrhNTbplARlM6tqzQ0XjGfUQEg5i40l6j4n1oAGABkGcGgmc9r/z1L8AnNQAIpsdgHBSgCIOpqpjNlvCWI7AWghY1RPafT0eq/VkfbZsOFx1uvjyNejPjFzJF40G4iartAAAAAElFTkSuQmCC",
    "icon_download_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACO0lEQVR42s2UQWgTURCG/3lv0zQ1aBVFKNUaixcreDDpFkFqQFAEeyhsL7qpKNWTpwoeCq6L4kFB8CYqQpJbehR63RRCtge9aCvYpolWEMXSi0Rjmt3xkCau0jQJgjinefNmfn6G7z2gSWiplNRSKYn/PgxmAQD6cvZ2LD9neGutRMPGAYAAgAQNgfhCu8YaCi8gTQAAQg6Er38tbLAhhi1LqZ0Z5Pf2DVuWYrDRdCXKnwWTTBcw3ZM831E1zFy/TKfFbDRamW3Hcc2FnsuEY/nsVZOOlL2YGczCjEYret6e0HOZsHdmS+G1JdWnMUvhE+EdoYOP9MLcpemxMYcZCgOKSeSef5s50R068BhSDmqckmtLqq+RMG1WHP/4Ug/s7E4UP6+eg+OcIkmDrpBXOoNdr9e/fb8b741MNV1FfQUFezSWt0cMNkS851iy+OnLZSHFc/IpZwHqkUK8WC+WHsR7I1NgJr1gj8be2yON+BYDuFXllXAdAvdMMt1rizP+ZGjomeu6F/3bg4e69u7uY8d5GN8XnjyzOOMHERMwCRf3G1KxsLEOBl4RoBpsKcAe1laygeR+NR5bzvaTIgOJPvXGeMHq3CX9pLKlvFuheWZEWsCNOpidsknRirch0X/8Zi2Ph6KlWq4X7DJAsiWOfduCR/WC/QREss4vQ4IIADsbBgQzKkrAf9op/VjdStitzjtPwQgRURhgYqZfxPDvABGxS0J8APOdf/47kvdlvcE0HYbG7QiYRO5m9Z+WKNvtESpyGgAAAABJRU5ErkJggg==",
    "icon_download_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAB6ElEQVR42s2Uv4sTQRTHP29ms5v0V1gIQVi55C5Zm3BcI9sIVhYK6RTkQP0DIlgIWpxYqI2FIP440D9B/AfyJyTx9gptgt2dnYhms5lnkTXJHQm5OwT9wsC8efM+Mzy+M7BcNh//vwxAEFW2i9Haw9m1YxfPVbMpAIrZdKrXT3WrudrfF8bkL6Ly/W+ADXHsTUMNEJ3uG+fMacCOdjvj4CDPiR7a325ngDsJ2ACUaquNoLZ2hyRJj9jMAFlQr9wq1VYby1o5TYRhgWbTOmMaUgpeBlF1CxgBHogHOK9evSjF4isn3gZNLGFYWASWeYvFaP0GBfveDdMrgrmksKG429YWeupGjwed5P6yVkh+a+dH69dQzdJe8hFwQVTdQsxbVD+r4ouRM8CLQWe3BYgfVa6iJkt7yYc/jKOtkPEJeldEnwCOMAwG3b0d5/Qm1p43vldG9fmgs9siDANABWkJPF3c4zgePwTVLspP4tjD95XNs6VhL3nnsmxb0+zZoJvco1wusrJiiGNPlU8YfiwCz/gVH0hzO0007O09mAT9/i/6/fG8Xk1RtccBI8Ze8KPqaxQ78a/kxSqjPDZAhtjLOPdtMbjddgDGmTdYzomjgSCghx0z+04Up8JXRR/942+yic2dcpIxV78BZ+eoPl8IA0wAAAAASUVORK5CYII=",
    "icon_save_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACvElEQVR42r2TvW9cRRTFz7nvzfoZr+WNWWMnJCjC0ZIvpEgUQBOEREcfARUNEgIJiX8kQopoaELFP0CVAtxQpAkFH7GdyLKTtYMTg70f763fvvdmDo0dOWTtCKRwqpk70m/unHMH+I+SxKPOY0lcW8NY4bIPjJELvuoHYAbUAwCMEMnDE4hkpmkXu2K7/et3JEtJRjKMBJPU7bX0vZPHJ65vbKTBuZpNTdbQ2ckgSR4BAAEEOJfwxWaMyl/44saNPy6TzA6DGwDEEZPNzV2PLG/40n/Y2UlLKj8Z5cNGrSyPTcA3o3zYKIb5t5sPBr8YkJ9949jNhYXf6iTDKFts3zIA0blzM/0gZRLi3e2y02o1e/Pz091Tp6Z2Wq1mD4CCD/nPPyWXBWD+9TMLKyvbU3tPGgl+HIgZHMmqqjaK/TpJ7d2ew1i/coV++dbOW164UNVqn4+yIj64Ianf2+nuibkJB5y9s9juCyAIUYJ/YXz81cFg8IMkkswW76XrNEyPDG9/4b3Xw4eqd7v4cevR4Evn3ImyLACIIQBmkKSiUrhOUpK4vJ7VJFVHggGg2/3LWq3mEMBXz5phklpqpwIxcp4Nz0lPdJy5yADg9mr37clG/f00HTgFmBkgIEzW677f690E8P2/Ajf2Q4zsqgLeBLhiphgCaPRFWc7C7LO7dzELYAjpECP+AT6g8TQbfHP+lclPDxaX19OPDbzW6yE8q+MnPDYj94IxIGhEaJWAKEnAx79N0FEdk0TV761nZEOL7bQ3Npa8tni//5GRsQ8AKR/H7p2yrNKLF1kAwFI7LQlFh4OpfG6u7jZx+s5Suy/n3OmZmRoca+9i778KQAWg0xnD0v30HojypdmJ+Udb2Z+jwASA1VUlVZJ/YrSXi6KA0fJKvjI95SVFxJFFiZlR0vZgq/v1pUvHM/xf+huhxWEko1eMhwAAAABJRU5ErkJggg==",
    "icon_save_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACwUlEQVR42r1UPWhUWRT+zrnvvUxmJzGJf+wq4k8haCuojSLYaeuyLohbWEhEkyhi5+TpCIJExGBjY2YUC1Na2Li7rdW6WAoK60oENRmTNy95895997MYo4lmVAQ9zYF7Lt/5zne+e4FvDVI+V/YASrk81hH55jeK+oCL6LhSRCbonIgq5zNE+9RoGj2Nbl8XycrlsoZh6JYCFgA4ea66v9S74m40PenUGA06OpHMNgCQ89dIwvMDKZa60Zip//Ny8sWuWyOn43bgCgAOLDRm6rnnpz1w+cEkbmSAW2sz7Qm8zl5khRW51R6bpWPRm6lHAiQ/r1r34EB/uRSGoeMSsngAIKoEYC6dORKdqtRigJ7W9c3oyKEYAAiKQDh4rkqCybOHHbs2bOO/G9Zv+fvMxTt7h4eHIwD8hPGihQh9QGwUzaUf9BK2siYQlsbHf80nXj7bQee2NrPmsaWk8BYrLrTh2Fx3b58P4PFgpdqakSIgc78j2Jhlc38CkFsjp+PBSvU5RPrauGKebM7+8p2S63nxV6NhhozxfrG5BYTihBAICaaWuNFSh4ILNwMV2s8Cg4BBU0cHBpoArnzRwyKUSo0klvSz4juFt7iLVQAYCKs7C8XivrQ567t3zRVwQVDMsyR+cBm4+/XACwYSxWWS20k8UYj3rp7nebbaifYfv3pv9SjQbNnwKxi/Zy7amSZz16+cPXx04flApfaHCkabhf/dlxgv0jgtBNL6XKjy/jkv2JmIJWDqExMy/wmJKNsyVhFxhH2d+DFEyEptxvjB5qEL1d9B8QAHUnMjsts5NsbDMEUYApVqRsK0Baa4pKt7ub92eurx0Pka1Xjri13LYIy3Z6H4zlkkszGGKrX/AGQ/dfVuiqP667bAk013H6yfMMassdbC2TyJ6q8sAfeRFCIQT4CCGCOzjekpreMafmS8BZudWw9cD8ScAAAAAElFTkSuQmCC",
    "icon_save_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACvklEQVR42r2Ty2uTQRTFz51vpk1j0Fgfpb7wARUfoAvBVqTiSlG3igqprkQUBP8C6T8ggrgpoqLUhV26EeproTaiiIqIWGpSH62pxSZp8/y+meMiURuM9QF6NwMzw49zzz0X+NsiZaZnDVIOJe82QoX3Q8HYwE0KuUApGSFEBOTXE1DN0mDKDSOPrvaI+KdI1S3i6oEFAGJD9/dEli6+nvsw6pQxykRmoZTOACSnf/ZCjRKa34z8x7EnIy9fdfbv6Mr9DK4AQDwvlP84ZnXRRun8A6V02kfJLbG+RAvOzDUe51tforZUvpQfST0HpLhk44b43jvXIt0irp4tFTBIAN6FNVsnhcyB0K4QTve2tWf7Vm3KnF+6ZaK3rT1LgM65Yn4g0QkAkbVtd44MPZ5zqtr5D+CagShtIAjCQVD+5pegaokrChDp27fPvn/6rB3kuqIKjtezQtc6LnSJgUK4daHJ4dPrrsQAAYCV2VnTFF4Z5Au3QEq/SC725sF7KjTXT8VXsdbyWOpFxMu8vZ1OeSc9Yxa5chmsOiUAnWMZKrgIEYIUDD9sELpgRjAAZDJTqrdtVwnAmV9mWIRIxglI3Twr/KOqUaxNQQFAbPBeh4nO3h1MFQzhKslRyulI2AaZqfhl4PofgYFodRPUaZCbAQ5BRFe6p3WlcgsVju0cHGy5AZQEEP4euBoO5TX5uXzPlRUdR6ffHxoeOAzI2WXZrPuV4hqPfeUJSCGoSMcfZ4YAhDcRCsn3basvutImRCAM/EmVgwiRiGd1Y2h1LPHwoChqZwEoZ0WbbfT9qb716yvLk4z7AL2ZwMVIa4vBaOp1LBmnZ/TypoXz4GmzffpnZwOU0ll0JePDBPymlgWrCmNj4z8FK+Zv5lPjJ0TrxfQD2MAWJ9+NBkpY4yUhIqSGUiGltRQ/ff7sJrLn8D/rC0I3YDJHrq4NAAAAAElFTkSuQmCC",
    "icon_save_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACVElEQVR42r2TTYsUVxSGn/d2VXeLQ6ZjDEIUDImgtulsXCTZGLILxB+gWWUpBgT/iAjiJptk5SZLN1nkYyvCZDFCB6UTGAiBIebD1rG7btW9rwtbpjt2O0kgOVB1qVOH57z11jnw70N7vRRHj3Y6L+0/B5RZehjwq0a/YAvJz07ZB9QiTlv7brCxUQMByCu7tk+dOKtu5yYxZkIICgGnBODFakllgev6+8q/nWFze2cVPDy9hy51naqYe9npvJumrib1kaobe1U5fblqOFh1Y8/OXzjWmzbTTjh4i35/bQbVcrBkoMXduw+VvINUMB7/ye3RmI2fHjAc/sHt0Rhj7Gk8PjwD0Cn1HadPr68GL1ijErthezvO5WeWaIpY40tSle+/C5zqxsefLrOi+MuzCZrQbpftwcl7IO82dFIrvOGcvwHE5vYOg1d+dvCBZT+vWID2+2txEr9tEy5Lem2W1ZxdUUmfz75AhrasZi8wxBgYjaoIV//GDPvp5aXzHPiPYlFxXQeA4q0T77WK4iNyLvGzyckZtZKzb8U7w5v/DNzrwdYWIegK8I7tH0GzGiXBIeAiHx47xFej6kVrXawwcJ9T+ize+eHCfL4z6H8i+Rq/rue9FC96nLNmKsLcqO02tBtMi8lEu2qfr9tVbAvckNIOYJsx4nh30P8YzayQUzbvYz9iOJwtj2vs1mqwNKUsy3as7zHoW0GvqyhA+mDexWDjJtF+++QWUIeyfDM3zf2V4Pjg0ded9f2XJB3GGbKnOcZmyaoKqZDo4qAc0+9RxXX+z3gCv/IPOxz2NEcAAAAASUVORK5CYII=",
    "icon_undo_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAB/0lEQVR42tVUv2tTURg93715+dVodFEQkSLi4ODq36C4OMRB0MlJqAhuXTK56OAgiEUnccog2k0Q3uKkTxDBJI0tJn3GNDRJY1/yMHk/jkMSiSWJtYrghQuX++Pc7zvnfB8wYZAUkoL/YFBIqmyWiqT6a7CWRQMASp87T4t2Z3lIi957nANODQBYqXav17tkYd25RFKZJiPZ7B9G/7HaXai2fa7YnXOTzk2Tkd2KKiTVu3J7fzo5dzWR0He22u5CJNl73O+pA8qLegCQTM5h/pDURo9ypL4oEswEBoCi7dw4eTR1t1DpuErDi8fiad/3RzRBa4WQYVFEPWi2ek/OnEo3dx1xKhq7lT6YuNaod26qqH6N0NsXhMozIhASBOWsETMuKyWpwA/uHT8cXwQQiginWmy0Wttw79ut/qa11jo26ebSkmVUmr1MudELC5XO4oj3ma4wTTMCAKsb7iO7+a2fX9++YJIRy6KRI7Vpmj+E+1BxHpa+uA2S+pdiDi2nAWC15r4o2s7znT4eguui7ZyuOWS+/PX8rrw+3iOmVV4ul9MAkK9svy/YzrNpwD/xMy6EiIQTPlYiErx6u3kkFjdOeH3/9m/3jHFRR6AkpfBpa77a9uqlavflIIPJNKhpLhzMHbsi1CquAXkT+LgCAJkM+E/7pOylYQ0znVUc+A79nTEUwngIsgAAAABJRU5ErkJggg==",
    "icon_undo_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACQklEQVR42s1Uz0tUURT+zr33DeNkphAIghSlG7du2ubOVkW81yISFzJCYTpaIFHcd1FHIaEfUqQFqZnUHSGhlv0BUbtAkIIWbiyiTM0Zmed7p0VOlEyj6MYDd3E5557znfOd7wLFjTbP/rOtqEhrJsAHABhjot0mFn9fkslRZQxFq7H6mRV1bBYAXNfKPSBmSo6OqbH29iCVnrpcFj9wJ5dbOV+R//Rss3i0F/ToHnjS0Ts8w6n0xKlifq21YuYdkUpas/iB8QqnLN7mOLGb67nVjo1AThKiSuGIAAASiQTS3WcXC49ca2XG88JtR5Hqn+g6XF176+vnhSwgAuU4h6Iw/O1lgAQBzPOC6EF2+fvUvaGObztGLGPOQDxRfnFtZblHCrwNiQ8SUyAEURQxg6hZKXWBIMojDkcWjjvXrOtGRMSlhMAA0DM0fV8J5ebWlhrvmvaFrcGNyaTTVNd0GoznQX79+u0brWmttTLGbBQdBTOT7/vSGLNxZXD6kZSqJZ/PnqsIjrxcrPlAS1VVUcPcHPm+HxIRd5qJh1LJMyfqY9We60YogloBwGY7obVWep7X1jP4tBYQrcacfOG6VmYyf4hSrrXsfMyOOPGytjfzP5tB9Mpalp5HpchkKqyT1loUiygIpqtv/H2qb3IWAKxlWVJ5AHGBjGKC0FqLTMYLL10dqVHKqYOIZnajSNqalJmpUz8+2juc+ZLqn3pdSvLifzMpbMo/1YjYUSQBvMsH6y0A0NAwx9jfxkzWWrndn/ELtYXwuUDsEfkAAAAASUVORK5CYII=",
    "icon_undo_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACOklEQVR42s1UO2hUURA9c+/bbIyuWYsoKEpAQdjCJumzKSwUmxRPbd7bkMQUQkSwS/NIYaOFhSAmWqmFbED8VH5gX4q462aDkqgIwu7mIyEJ+QiawH7esVgT4vJM4qfIwC0uM/fMmZkzF/AzQkAIdqLpqrs4pIoCEnWjMtQ3xP+SpTuTCQBAbCL9yM6lngKAybj+GyxV6Smlm5nAQHNzMTb15lJNONRGyEOHVHNugziOo/6JcWxypKdrYZxWLnnaz9+SSBggtzVUcUiVz7t7JVjfZeyqvV5YXO4pl9U9pYthT3tFANhd14CB/ZGZtUcm43pQzpY3BQYAK5e6vK/x6I3F7OcVpaWog8F6r1SquEmI1oDHT1C4Xf669OB+5OTCthnDqLsaDIcvrs7NX4Gh0+IhRI9FGiICUqhOqWDAEqX3sFi6+f1QtncQpgcRbsoaANq/jN7qmB+bt96/POIX2NTfH+iceWt2zL7z7Nzr3vW+/w6UpERdVw+1tpbapzN3VbDGLn1bPTfRuPLs+GhIlpqy3pzbIG40WhYRWtnhO8oItK0czh/YijVAiklqAGifzjy3cqkn1TpuSSQMk9T2VPLEheWPtPLDZyox3ELrpPCnnBzSV7tmvJLIyibH7HzyMQDEfYB/7Y/Iukj7RLzqYIdUfSLl86MvDurammNeoXANAAb/YFdk41AroI4CKbFcsrFzYXzWnky/2liB/0r7fZyVg+qKqAIaIiMFFmwAiJgfiJ1ta+rZ4s/4ARgvAkLCrE5kAAAAAElFTkSuQmCC",
    "icon_undo_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABvklEQVR42s2Uv2obQRDGv9k97cpOnKR2EVIE5Fvd7UncA2xtk0bFlUmVKuAQcOfelYsUBhNIqpDCoBDidIE8gY0aV3qDYGJ3xrF1vp0UJ4Qi6x/ChQeWhWVm9mO+3y4wPqi/7l/QDKX+bq5J0woAaGu+6Tj80T+Vi7QSA6VpWkGnkysbvqVAtjzoAICAczSUt1hoazZ1M2IVhRtjE5wL5jW1VJMkjxTdvBYkdjkvNq+Xe5+rF+qJ8D4HADwALjvd34OqDBJtFDPNU3H9nVhS7/nv1SVAOQQ9BjNAhMEO7jLRh95V8QXd7vn8ijnfEYF843vFlhA48swrBORgJhAxgHUm8ZIID8G8d12rb6Pd9gB4JnIqMfu6Ef2pGvN0EjWqEWe6EflqHG4PzX2K8n6CSswn3aj3VLTWgnMB0rSCDBLOBWAuR2fDj9qasz6KNHssWSbLQvNT2/DwFsfOBcgyWYkiW23GrOzai9LMTM4zcxphfDRkiWZ4oq35PqnxaDEPmeEnPKhiqVZbBcRzT/x1kT+ExjQlndSe6WZ0qqz5NWB6ypPGFOX/n98EkpiOpSxeAQDak3G7R19tadZUzP4B/y95rLJAd94AAAAASUVORK5CYII=",
    "icon_restore_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACg0lEQVR42r1UTWgTURCeebubv6ZGPSjUUoqIaA9evXlXevHQi0UvKoLQInjrJSdB7KGHglj0JJ4WFXsUhL14slFEmiapLflZ07SkSWOS3TbZzX4empU0bqIVceDBe/PmzZuZ75sh8hAADIDdswpImgZZBaRoNCo67/65ABCHMWcAIhqFACAAcDqdDiT1+utUzniY2jAvZYsY+hNPB36NxUhmZmfytvEypdcXmRkln08Qk60ElHHHdl7tNcx4tmjpq/ndWU3T5CggiHqUpl1ThYgolTemtwwgkatdAyBUVZVcu1wOwWS+ei6RMyf1soN4pnqTiEjTIPcN/2vemMpXbKT0+hWvmnaCFs9V59YKu99UFZIXmAxAfM5UjkRCA7eCQWl2p2JOyaHG82ZDHBWWzyIiCoUGaPQEF9xHy4CPMsbxU8MDhc1Cffr8yOD8L46JiJJ67d7Z4fBcIls3hURWwB+I2LbtRkqSJMiBk2QWT0rlxouLY5ESEVFCN+6ghaWx0fCnnhGHff4HkWPBu9tb9fvCJ30gxxpsOcJSZGKAQODLil+5LgSHW3Zr/vTJwAwzt/pSzN2tb5qP9XKzGFsvj3hZLizElGypMZHdbiCh12cASOrysq8f2VnTNJmIaG3TfKaX9poruepVDZBjMSj7nafJLkjxbO3p6oa5DXgD50U5iYhorWC+Teq1xbb+J93azqWkXrtQqAErme/j3Tb0uxnRq2VdXq9kq18Seu1NL8cHiM3M6Ng7Xlxm5tb7j8Uhf0A5YzXtR4cdMdzdpm6DJNI7o/mKtbWaN97tZ+Bdhh4TirG/urTMkERAIuKllk03iIgmJgj0P4X/Yg5zO1OnE5Nu+QGxYZHpC/ZIIQAAAABJRU5ErkJggg==",
    "icon_restore_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAC4klEQVR42s1UTWhUVxT+zv2JM2MajYgBQSxoKYzLbIo73SkIlfJeQWnSSpiBisZJlPoX3rvExIqWpA2KiS2d2DHIHdFCS1cFyU4quBBGJIqLIKal1P9JhvfmveMiiT/DJOJC6IG7uJxzz/nOd893JOobzR0AgGOtdNJpuWrVbnKcNI2Pj+O9med5YjE/1d49jwnwAfgwPrjdzy9pVmIMEBNS0R9CiLsnv9nx4G2F30icyQzrkZFs2NVXuBzHsR7saduW8YZTjTqZF1Knq1HQIkgoqfXzOIwuNgYThwDExhgGwHUSM2WGR9RINhvm+gt7k4ml38/MPN3ZFNy7eOvWBioW3QgAct/ZJFXKaxHLVp1IFIJKuWOg56ufPO+qMmZTdUH4XX2/7Dl46hLn+ke3LsDpyw739eYHuvsv3HccK5mZUIdT8Rj5Jp1MdGjdcLIy82xPNZTnCfFyoUUIAKlUCv1dn029KmIbykvLK5KJlVPPnjzcO9jTPlSX49yx0X0rW9YM/Pv35DQgQqX1sjiKZr0MkCCA+bYgOjvN1cLpw+3/AUBnbz5LFF8fPLrrxoKIZYPuS6Qavy4/fdItBf6KiD8gplAIojhmBtEWpdQXBNEYczQ0uU4fLrqz3C8mBAaA7m/HziihnJnyo9YfTHayNrg1k9Gb12/+FAwbBpUjGz9OnSiVStIYE9SlgpnJ931pjKnuPz72o5SqLQimP28K1/42tXqCHjU3x+lSiXzfj4iIO83oOank9k8+amhxHScGEdcmVgBAs47IWitd1+3oPn5hDSC+NGbTFcexcn7cACjHWtZ3pod0Itlx7fbzLSD63VqWrkvRInphmh+dhSTrOFbOjdvNXO/5XwHAWpa1cTWPiefQwxgT15vlYtGNdh8YWq2UXg8RX3rXHUO1cvc8TzAzdXo/f3jwVPGf3LHCn6938BbErzip1f78X2hFEsD1IKy0AUA6XWL8v42ZrK2/H163F2igM/hWohkwAAAAAElFTkSuQmCC",
    "icon_restore_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACvElEQVR42s1UTWgTURCeeW83aaK1VayKogQU1B689CB4aXvwoPbiYVG0m8SmrSC0CN562eTgxR56KIhV8WDVw1bBIgj+QOIhTdqkWvqjopJdm2hJY//EppCfHQ8hNS3bqODBgXd4b4aZb+Z93wCYGQECARavEqm83u8XJFK5oiis1PfPTSFi5fzrK6NChOD1Ani94AMglx6wGmh7AAgfEMWngs3+6U7N4a+/K7ymans0KvgQDb3l1ENNDw8CIlktlQwRc4IoNoGRfZRLf5+6kByLu+KR7nq/X1BIYSYAizMlbKeoCADgig93ti29I1kbOqcQMUlV+eqsp4dsLi14qFkfPu9JjVOzPuQBAFD8fqEsfNd0pKN1boJkLXTSdKZEq8iaY8EedyKSkFSVU8l76UyZrge2oLWqVbBVdGfmFzvyeXaX8Wy1wY0sAMAmew3c3FE784slkxa7vrzNtmv7zHLyW2e/42iv6efJWvjyVsf+nvnYxzTjmOVWa5WRyxXcRICcAxj0HhjcyC8t3OuvPT4HAOCMhS/mmRG57zj2ekPEINivWqurL63Mpq6AwEfQgEoyKEsCIgIREjvBrKKMjG+mbK53eU9d1wBi/o8o5/4yer0lNZ6SJ1/sMwus6+sTPTNvpJbkGDm1cJdExKVJ1bJhUiLChkCAv2pszLkT0dvManHmfqyc+exIPzk4WokLdTFjNlCDgYaGPCKSHAveYoJ4Or1X3zkAkgGItDFuIpSIOACAOxF9JmvhwaKciyEFWRN3xkNH2hbfkqwHmwoxxMvLhQiL1NlIskVey7HQuFMPPQYAUE0SryU24iohfYiGGZd9iPmzo8938wrLASOTuQYAMPAXOwbXy1QhhQERurSQwzM3kXROj7ws7aDsrlizOAsH1ndETOSAGMlQxgkAUCtNEfzfVmSPyX4otZ8t7Ev1vnsUTwAAAABJRU5ErkJggg==",
    "icon_restore_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACP0lEQVR42s1Uv2sUQRT+3szuzJ3RKBIbEWIh3N3c3m7OBbHbWkmhxTaKNgqCkCDYaW0hKVIERNBKxMKLYBpB8C8waEDNcYiNPzAI2klyt3s7zyLrJeptQoqAHwwDb9+Pb+d970kMB+VnHTEkDkUSJz4S2pvsuwSx1UfakinAGB/XenTkEYjfE+MZOaUPa0tLX3dWNQwdAFb7Zl43agsAGGNjAoQ+ICYt6Int95bVRP2zbpgZRJGT56Bi5mHoAoDya9Ol4w12G+ZcHiQHXiePlJXnVd3AnNcTHmu/dgkA8gLF0L6Z0k2PlVc7XfB3A2baM7PaN18Qx3IYYwIgEASjivqXBYkZTrOp3p7kQemnOiCsTQEAI8Dqq87KIMoYBeBgqeyucC+d7r1rzw1tnmrUr4mymuW17ipAKQTtBzNAhMEN7jDR3aSbPUSn8wMAdGCuWGsX07ed18WMOb0lHHnVJtl1IfDSMu8jIAUzgYgBnGISF4iwF8xzvUr9BlqtDNsMAgOACswdIhFTYsNuu/3pH+8wdFWWnCHwY8qym92qdxvLyxLtdlJcIO+sCsx9PVFPlFc9iyhyEIYuYkhEkQNmypVzT/vme66YbSeR8g5D+ea59msLuX1DblHkII6l63l+qdlg5Vcn10c+ltsn32BQNLJyXZq1N9o3T4sS/x3Mv98bgC3QclauVA4D4pglnt/pgqEhbycAkA4qR3XT+6Z882Kw+XawoTYz/9PedyQxLUqZXQQAtIb6/V+gov2wGb8APVev7Gql12EAAAAASUVORK5CYII=",
    "icon_up_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABcklEQVR42tVUsU4CQRScx4GNWhm1srOkMNKoX+EXGK38BRMrOyv+QBLbTfwLTSwuRAPxjoDicUBAMQHuTjwIjAWQEEO4E2ycarN5b3bezO4CAVCKmiI1/CVIRqatF4Ku6zEAMKz2uWE5F5N7iyiNAsBTsbX/XPNZd8knyz0aknM+cp3Dxsxr6yBf7fiF2lcjV/EaxfcejZJ7Mjo4kDz6Q6mISO+x2NpbX1u5a7b9s77f3YqIttP96iY3NpdvcuXPgYhcj2oZZnzRdcbMindoffj9l3onCQCm7aRM28sAQK7cOa65ZKHWOSUZDQxUKaUNg2om2iTzVe9yfBNM20kZJedhXJOzvVOXpGF5icnemchmuZR/c3cnvTZt58ooOQ+ToeYr7m42y6XQHsfj0gWQJikApvk3GHmbDhIZmWbLrFBEhKHGD7rLP6wI/frCFMo8wsIQ+wAGf0nM0fjbEKz+ljgaRCyUe4C3+DdQippSv//ovwEA4e4CcG7BVQAAAABJRU5ErkJggg==",
    "icon_up_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAB1ElEQVR42tWUy0tbQRTGvzP35vpogrZ2VShI6U7QIl2YUqzgsiAUegMFG6QL040mFQsSY8ebBly0xCyN0GoidHFFXbsoNiBtV+Imf4C7iohItT6SO6cbK4FEb3xs+q1mzpz5cYZzvgFcZJq2Zpq2huuUlFJUWl9J/f1pDwCE45nRSDxrlcauUOmKDgBhK+MfnvjC0eQih+PZ4EXgVFZpOu2ZDoUKA/LzI0+NsUJEv5WjoHv0puJx4dXkWHDmX07VYAYTgXggMdPhrW/4cfhnb0QpdVeQeKAEJ33emwt7+7t9qejLDDMTEfFZ4NNuMzOF7kzrT/yBHsOoW3aKxVQy2vvO3/3sOZG4l4oFBx8+frpRW3djtqOz59f3r9vrXV3NyOVyFeECAEzb1oiIazdrWn0Nt5ecQvHDx5EXQ1KyAAQYyjFNW0vGemcPD/ZfextvTe1oG22WZSnTrmIUpbSNt4m59tImvXmf/RRJZNZPRk4HgEhirl1K2ziPpZduLCtwDGCNmWl8/FulJyqAKRWjNbciRSWnndcUgLgaJ5aB5+cDjtulanJcbcrMdBmTuYKJ6AhgdVGwftZBS8sWn7jmPkC+awPn83kGABb8E6BV/De67Ef/F5uMtJW01NLjAAAAAElFTkSuQmCC",
    "icon_up_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABq0lEQVR42tVUTStEYRR+znvvDG75KN9Jk7IjNKkxVn6CzbXBuJSPtZWywFKKrZQMdlf4CQjdWdyRxUgRJsVGyiSai3uPBZMpY+742HhW78c5T897znlewAWqrkuqrkv4S0wwi0zrX2HIND0A0HtmjIcujKn0s98olQGg93QvqF2ZPJg45p7zSOg75PRJKZueBWp97jndaZfylS0SdM8vDoTXU2onkwMrdcGlVEzuxMwEIu4+2W1TKkoNK3E/xrZdCxItAM8qleXrjze32qovsJyK/YpYpJMORaNy32WkM6+4aP/5ITm34gtMQwiFCMWrdcGN5M1tf35JUVi7jg5PYFvK1lCRGikQsVXy0qRUV23aljUTrvGPfiSyreq6tOwLhK27xIhSUTYfvyxoniJychpFNRbzalemP1VrAAjFjcVQ3Dh8a+qWDABa3PSrsZg3G5ecvllrbHwCcMDMNIntDPXrcMBMYaIDN5Eik9MoS1NAxLk8/xPxWleX7ZaUS4yrTRlEPzGZcHcQWwCc7xLLX100oIPfJdcDKPwz4iOAAYAdjhCJPfwb/PSjfwVqdbkTNFYCQAAAAABJRU5ErkJggg==",
    "icon_up_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABeklEQVR42tWTvU4CQRSFz/ztGoKxkOALmAgLCwnbqA2vYGNjYWKlrbZUlsbC1saEyoZEX8FCxUYkSySURgtiY2yMYWHmWkABBGFBGk81P3e+3Mw5F5gsgW0IzFn8l/Uf5HkKACw3WbDd5HH/2ezK5yUAyHRiw86myM65pDKp3WngYmSn5XJnIbW2yaS8AeGTjPnmnO/IldirfvIf4XkKzaaZBszQbGrpJta5su5JmwIYvYEgAXPIlbqUseWXTtWvAGBhzWHwPGllk1tCyDvS5iyo1U8ARBjYUuA3rijo7EGJop1N7yOfF+MM7V5040SR4CvDpXUNQ6ct//kIAAcBAGkAolWrF0nrA6bkeeTjPQvAhIui41jKTeQGU+Fc2G6y2quQAKDcRA6OY41DyYFdvR60ge7/RaM0ot4AYO1aozLNAPQbSmPe0Mg0hQDrEDHVs4CHG2SzzJicXMJaIJj5geNx6qV7lUCL8wOXStTlmgfG+C3+k0SYeA3rB8BdctxXBfFHAAAAAElFTkSuQmCC",
    "icon_down_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABeElEQVR42s1UPU/CUBQ9t33gQNyV2REXJx3Zjb/AxMSFH+Aug4MxLi6ODK79Ezg5YWJMbamgYinq4hctEOXjOCgJUUNbZPCMNzfnnXPveRcIgWFQNwzq+PcgqQFA+dbfKbvN/GgtCsY1CgBQuEyR9bjCQolFpArCnybxEDMR+2ITc5IdaT/jZejhETT0SRMhJBUAlOt+wXb9sz+lwjSZrDSCJRHhxcVPN8fHn7VKI1gyTSZDiYfW9Nn24nw6derUW7lMRt5HLZPUslnpmdeva3Pp1Kk+216MNBaSGklVfejkHgLy0gs2AcB2/SO7HpgAcH7TXnEf3/pXd53dYrGoIo+GpACA4wUbz13S8oJVq/ZyYLv+ieX6mbvXHqv3nf3R3rGf4Bt5QkS6thtsKqUK5KAy6A+SKqHPAYPDhfnUFkklgj4g8aJYKjExVH7vk0/vpOO19r4eVr8Jik1u1ZrbjtfaBYCvucrULhwA5PPUpno+DYM6Gf/QfwBbatq2f9P3YgAAAABJRU5ErkJggg==",
    "icon_down_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABoUlEQVR42s2UvS9DURjGn/dcLRWigsW/UBYSYTOYJGzXQnVoUmNvB0MFJ0cvQtTHpomI65puE0v/AIuRSUzMFonGRxtttcfQNqnS6sXgGU+e95fzvu9zDvCNVNVSVNVS8O/FOWcAoOlGRNOPeeVZI6pp9Hg8BABUoGFIOWP3YjXB19c9BAAg3ILk85+By5JSNgPE/hxMRPInO2JfxauRCNoGx+NTeUBSvaKixwaYc8up6eYAQBK4Z7X8mm4OcG45vwWrVrG1pJLud3d2X4ZWzTkhprKVLXPOmRDiLbhyMNnh7rpMKun+ytpPu/n4IEZZynnnd7hc+5l0yr+96D3UIoZBRIM7i7N9QWGMNLe6zvO57GZb5mYJQEEIUagLLkWLiEhqa6avvc19lHp5nJD5/BhAQ4wh4GhpvcplM1vR8PR82dvQjIlIBmIxx+6C13h6evATkCDGxiXJXpBykcu+bkfD0/OcnzURkf0MBgIxBwBoEcMXjp7Kpb2EDOnmRnFkZ03Vnf4IHowYyyH9ZL20h99Bq384uz9bQ1JVS6kVqXp6B4/xnCudxm9XAAAAAElFTkSuQmCC",
    "icon_down_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABrUlEQVR42s2UvS9DYRTGn/PeXqT1MYlEhZixVBSTSkwStnsXbkka5R8wctMYhIjZJBrbNfoD2qEplWtSlvq6FsJCqpq02mNomhC0vY3BM7457y/vec7zHqCKFMOQFMOQ8O+lMwsA0K7ia/7rY/3zWS36tbAPIAAgQSMgnrX7sF/B54gSAIBwCUL6z8BlMaixljrbYAJzPTMSP8WrlgjaBh+oagHMVOnSgaoWbIGVZLJh/tb0gIhx/vTdpmhUAMDMbdyjJJMNVcHl1pwtrwPOrvZTv3W8GOpXc59b1plFaHz8fSYVm27rcp86W14HKtlCXz9EVFj3rQHZ5dzJv6QDe93eXe3mKAxgcL93tF9LxUblttZYMZfbvEmlV3w+XzFEVKwILmWLCUSsWYk5V0f7XubhaQqFwgRJ5C0KKdjU7DrLZ9+2wu6h5XJtbcMj4iCb8n7PcDhz/xgQkjgk2TEJUKckhJnPZLfD7qFlnSMOENnPYNA0ZQDQrMTcwvMFL2Uv2W8lNkqWRRzfOq0Lfh1f9d+drAPAWCTiqBZFWxsOAHRdF3+6PhXDkBS2v+g/ABneplH5hqY7AAAAAElFTkSuQmCC",
    "icon_down_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABZklEQVR42s1UMUvDQBh9d5fkQiepSH+C8eyl2IDolMVVt2xCwUGdRVc7OKjg5OToKDj4SypGIZNLcWtHodA2yefQCkUjSUoHH9xwx/ce933v8QH5ENPz/8EBQLrOhe2q9uxbYXImgoABAIFvpUT7c/0qE70ew0T5nRH7LCts5JeQBCs+AhSfGaO5DcqIV5EIlhZOALAcXlJOWCnL1E4TAKHf53/Vm9ppQikrXziYtFYRqRbS7siGOkIUjX60zAHEll7dE1J2KiLVs9xs4UckAPigWgtpHB8zIe6ku3YwbdkAmAEgNerONhPmE43jq0G1FqLd5lPub8sz7mRr1YJl3Kfj0S4D3yFgk5AeCmG+UZrcDMPo7Lu2uLueZ8Yvr89ipfrBmHgAsAzCEuf8BES3wzA6he8b6HbniKHnmROTVEtuaLI9l6SrrgEAvm8USE2+uFVX57KxfrkY0ew48kWvT4EgKL3ovwAcbV3xJ2ZxYgAAAABJRU5ErkJggg==",
    "icon_toggle_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACYElEQVR42t2Uz09TQRDHZ3bfa0t/WCsoFmIkomDEBIVEE29euKiJiWk8GG8ePXrv0YPxL/DmydATiR406iPBAIkJGkKsiBYotAmFCm1f+2j73n498GpiaRWPOslcdnc+O7PznSX65218HBKA9geXRMQHAgJgAOJvkgDQFr5vY3GtfFn3yjHHRshx7F/OCKExM9lS0ttT3R2vGnBmxj6weyvPzKx5o6ePPtE9vjuVspVxlKoxwGACERMDgphNYoa/w3ceyp7e2S7dHh7oyrhw1QyWzOwsrpnP/AH9Vtlyrp7t9b9rVV5yvTDo93aEzJK9GTgk3yilrErONzo0RHYzmIiIvmbLo9kiMLeUv+KWJ9w3Z7dR9Gm1+CidV8gWgGS69NT4sH14Obdrf06b91olIYiIHIduFIvlzMiZzmkXBGZGIpEQzOwsrpsX/IHgA8uyUCiY9Z7e4N3eY/qlilVLgBFrC1ZQPqVQbzS70YxYbC8GtghoGpNSygaRoxRR3UaEiSpE7G0LFqDXoVCgbya53cfMCoBuGIY2OUm8sLDgsc3U+1LRfH48GtSj0aAvt2HN5VJbE16f5yaIXrbToojHIZayldl0vpqa/1bqbqfN1IY1tp5HbGpqNbKcq06sbFXz86s7kVZ6bgwFPn7J9xzpDL5QSpyr1eqGUspylQ4iJlIgYioQEese7ZquCdr5vnt9eCA8C0A0q+LnwsXBrszJrocjUHRf17WqlDLMxGEmjjBRhAVHBHO/1OQJyfx4c6XcPzwQno23gB54PH8TIw48+4YBzTAMDYBs58beR8T0X9kP1zp14I7llREAAAAASUVORK5CYII=",
    "icon_toggle_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACk0lEQVR42tVUTUhUURg9371v3ozpNFlpUBAFhaQtAqMIilq5yVbyRkJsVYltTDSMQt57NgmSuEhQrEVphTBvFRVBWW3EjdHOaBERhIIIjuPPODPvvfu1GIsYR7Gl3/Ly/ZxzOecA260o/8Ew4rKysow2G/paNcdONKoA8JaOmKYp/gcVM9OWEbd1j5wmEahRyg8rX4EoN6wASAiCFJ5g8bH3zuV3f5YT0TrkxMxkWRYtLu4Myn37H0upNbjZ9DSzyoJBTH/pCgItA8QBXT/OzBPp1GJ9v3192jRNsm1b/btYi0Yd4Ti2fzM28kRKWeems+f6OhvHC9Fr6XpWoQdl2M8szUk9/CFYVPLWMOPVwJSX3yscJ+q3db2oLgoV16eWE+f7OhvGTZMFwAQwGfG4BICW2PCDYEj/JqU+6bF+bzY1c5JAxw7IzJV8tAAgAECRurSaWZnut5smjHhc2jYxQGzEHeFEo35L7PmJoB5sd7NZzqyuuJHS3Y2l2t5Trpt1SLBRiJ0AABIIQbELAJWGwfkyIkIxCQkwewz4DAZDlUJxioFgocUaACilxoKhoo6mjsFDNtHPoaHPgZmZV4ypMhhmXI9kMZnkldfhyJ5aAIHlxcSXBe/Hy7JQxYDver0baJcFYGFJPzqhaXp52kueeXj32myh5vbu0RpN0yLJ+e9jxbsOPyXC2WU1f2TgdvNCvuQ0wIJtWdx6f7iOEXijy5JfrbGRT2C1Cggw5VzADPheJun5WdoROTgoBGF1JXVx0L6RKE83i3Xft2YhQu6iuNUzepWZa5WvwswKzGs9BBBIkhAuCXq/lFgaeNTTlDRNUxRSxZbsuVFtFgFUIC9kLmiqCgaMAWBqqows64JfyMrbt34DsbEseoEy6zMAAAAASUVORK5CYII=",
    "icon_toggle_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACh0lEQVR42tWUwUtUURTGv3Pfm5mnM4MYKOlsjMRoLAgcCsFQF9lCgyBGF6IiRX9B++fQsn2bCCMQylkFRVSWLkQlrTYiFlRaTiGD1ozjjKPv3a9FVjiNZku/5eWc757D+Z0DHDRJ4UN0eNgIRytkr6Q5JBmXTg2A//6CFJtU/1MVSdl3xf2fZ85oQ7WJ6wa1o0Ho3zFiGiKiHApe3A1Fnv4qCCL825gUGwMyN3ne5z9i3TK8nm4nk01Q600KRbidJKJIZkSEZmnJCWhO5NPfuobqWhM2bYlJTO8wjnLYiEun27swdc8M+C8xn28dDEXGi7XX/eHlMZ9lBDc2NpJWqf+51jq3vuptCNfXOzGRHcYqLp1u3+JUg7cs2LWeXG0eDEXGbVKBFJASJQ0A6Hk/ccMX8M0ry5o2RV1f+foxIiLHSwLp3kJTAFAAoDUv5FNrifvHmyeipBEDCBFG43EVF3H7lsZPeQKl15xcjvlUessfOtxTdqjqtJPLxUmJFutumwJa0HoLAMLbpj/Z245ylF9MA9R0SLjUBF2WC5AVwLe7scaINxio6XrzuCYmoq9yxtM8OmqGxyokOjvrzWaWprfSmYf+qkpPoLrSyi4nX6vF+QfK8l0E5ElR3GxSYWAAC5fbJwzLVylr2cbbRxuXiwX3JmbaPB5vWe7tpxFfbegOFJryy5naoZNN36UAObFpqxgG2PtustosL32kXYaZ3xwldQ4AKKAAoAZEkCIghtfTrkwP8ql0x1Dd2SmbVIUDlALIVf+XV1c02EFHB6F1wRKJIaZsiWE+W0+s3IxHzqVs2qqQ4X2v527a6wRI4b1oHhszAKCyJck/WOxUGGMSQ4tbbJUPrn4A92UwjcVEhHkAAAAASUVORK5CYII=",
    "icon_toggle_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACBUlEQVR42tWUMWtUQRDHf7N77zZqjiBICkmRQjny9DzhRBGEh00aIwhypBCt/Ah+A0t7GxtL4SpBCzUqATmEgKCXhNiku8KzSTTmkntvdyxyF8PxEq6wycA2szO/3f/uzMBxM8nxWZJEjsyanFQajQDoqIeY/3Cx/I3CpZlrBWRWoQSAHoxRQUyG8GH368rbAwzNA++tqSnnzkw8Q8w99b6N0htKMgJbgGLNRZSmCTLfbbXa/bgwDLaAd5X4BdbclRBu7nxb/ZQnr1gpl20hKin+Zwj2vaDd3VRrrK5mw2AD+KhSqUnBzvs0TfpQs6+kXrcArhI/ERutBWRJM3nc2/h9BZhxVh4MQwdgDNntkPl2tvK92VeggFKvGxoNf7IaX8aaR4SgZFkqxei+Gx+/qiE0VLSep870H2QMSAc/NPwZATmFCKhmgN/zhdMg24A7HKwsiDXTrlyeBgK1WkSSFOh0hDgu7qS6ROZfUYwiKUZjmqZf0q3tl2LkDvDmyNp11bipIpNRJtf/LC//yAt21QuzKmai5zcXnCk9R7ix6805Wq2NYZUDsJ6onj8bcK9BY1X9KNA98DSgoKKbKCLG3ELAez+XtdY+9xkhr0EG9WpcNX4IzKlSQhVE/jWIqkUkxZh3vV/bT1lf38yDjtyeR5gZFSYkid0fNIdZpyMsLvpRh9DxsL9odsm+/2fZPAAAAABJRU5ErkJggg==",
    "icon_trash_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAC3ElEQVR42rVUz2tcVRg933fvezOdH3ZCmjbYIEpAIbhouyp0E8S1FKWlK3HhP2CgWxl0r278B1y46Ea66bar0oUFwcI0k6INk0mpsTHpvDdv3pt37z0uZhJLmU7c9Ky+j+/wce7hOxd4QxAAICnTWtoAv9gbnjVx5fIwHVkJMuEoWW80/ThP760uN55P+QRAEeGriy0ATAfHwxu9wc23F+1GlmgKhSUpoLhqjPowldsicvV/Ke70Xyw2a2+dL/IsKkX3UfpvVXHBw36mAlUZq8/pNTLfBGBNfPlJiKKFqo18Xub9tZXT+zMVK+3nrQV893QXQHCsVKoiKhgXRTf4QA+BxkZsFEFFUZb6J0PA0tkYu323AeD7mYqfHLAF5y7mo/wnEfzqPX60FhJcyNRqzXlAGTIK66rGk/gYwM04iq4O8tG9C++2Xszy+RiPdtJfur3hnaP+j37+/qx6s59+vbmTPpnnsQLAgweMSBoBNAibJM3D7cGV1lKl29lOL209Hay1lirdzZ3kI5KGAS0ScusWDUl97eIkAUXEA0gAVkTEw5a9g4MxjWpj/M+od3hYEpDJDKxDMLx+XXy7PUcx1idNCOGhQFYBQEpXkhAQdC6QhJAI0/P8EMQmAKyv4/WKj0HEDAwAYFR1Eg3AWpWjekJDCZH4RI+PYIBnarS6tcXKcDQek3TOQ+p/Z46kM8aEKXURCM9OXLw+TV2gPI7iuGHOoFqz1eWV5Yq1EQu3urxy/lxsQ4CfxJ/vgNJ92ca5igVS9c5xlMK4yOzu7RcbIc061ufP9w6Lr8ah+E1ECDIXhFPzFNv/bAOsifqkZ+STcx+813r0SqJ+AIC7d2mNZvXguH3i4vb0ZkJe/KXNWLUS3e/0kgMRRCDc9DlWIKXIKD69UKvv7w0ev2zjzEgffZ3tNuTGl8mnzUb9YpJkqlAJEgQAVJQhBNYbNWTDovP7/VM/X7uGMDfKbwL/AlfPcbOo6CdRAAAAAElFTkSuQmCC",
    "icon_trash_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADA0lEQVR42rWUT2hcVRTGv+/eN//eTJLWkGpoEKTQQsaF4qbLgllLqXSW7S4bcTEBN4KdxIRuRFsXxaUmCwUHFDddV7C4cOE/JjUW/1A6UDElk5k382bevHs/F5OWJE0TNz2bcy/38LuH737nAs8oOEpirQaul+ucbTTULZZPUP7scNAPjDEEAO+9cvnQpd3+7RL+2CyXy2w0LmppCQKop4D3RnXlsw/HJqYWOtubEcAAEgWkYWmiGEftb669d+n8/+r4raurk4UgPCmXZFIkD21ql0W+QuPfhLwhApO6gTPMvi9o1oJvOKbHaUOXaHD/xruXH+4HBwCQFy8Vw+JHne0+jIxMJiBp4NLhhgQJgrU5GmNBEs6lf1IBxsfGEW1vLgC4diA4Dcc+7XXbP3nv1wD84N3ghveGBuwJCAGBQs+jX/Q+cAaaE/FOFLXOp4m7LYnkkzrv0nb16+ry2s1H+4WrX5w+aF1dXr1SXVn760iN5+fnM1tzc37m9/grgc81T+fPnbzTPVs6Nvld1Nl8zTLTL5QmGlG79XrzTP7bmY34AxEXmj8XTtVnG8LSkt8PNgAwPT2teqXiAHQo5eqVijNG9+JeR7LZUpzk7vV7kSxNbqeuCKFbr1fc0zo2o3QOI6/yV5KnAMDkSkMApJcKUV8AKDg/cj1eJvkbANQeMw4EP9JFWS95AIiVPj6L4/Zev4tDwGcP09jsrccDQ5N/++ObuVxPiaRU3nGqW0wFpSB3tNQkxAdHgtfL/+5Yxd81NiiFcZRP4V6YOD4VBNYM2mfszPixyYAGDgBJvChwY7eMB/p41y15LyeXtXYo2+xFrQWzlaynobXdTqvag/0RgCT0IRYO6zgAgNlGQwBgjL3vAflu/PwnVy7f2TdR1wGgVqsFbZqi4P8GgFu4dXTHCYb/ZJE3tPb76sraloQMqHTnAQISwzaZLYSlYtxt3QWAE+WyDvk2AUlcXFzktn3pQrYQvjoc9M1oUD1HXCNKymbyGCTxevOXwuf1Ly96HDbKzyL+A7yccon2/OdUAAAAAElFTkSuQmCC",
    "icon_trash_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADDklEQVR42rWUz49TVRzFz7nvvfb1tRnE4oDMiGgTF4MLzSxgY2iiG10YgpnuSuIf4MJJ3GrVpfHHhjUJJG6aaNy4cAMmIoOQaGKoAnEodRCYTpmBdtr3+t67x0Vnokw6AxvO6n6Tez/5fk/O9wJPSAQASPwIYAPgDGpqNt+adAq5I8l635W1BAAaI6cQpPFa93yp9MNKAzXOAPoYEEiNB2/RicWFz/NTe+d7/9ztgXAhkWDiF3fnw3tr350+ePjYY3VcXbpYzAS5qSTse4jUseCnJF6Ry3cMHWPixAxtkrrG/UTSjCXfdmF3M+enSRwvnZk+3NkKdgGAqU5kJnZ9EXcHACQ36xHGwEbDq7KxUgCu45GeC0OCcbJoLZAvFrF+6/Y8gC/Hgyeyp6L2vd9g7WkRl+wwPGlJSurTeAGQwCrpY2DzcJjSpm+A5oP+7fYx2sF5SBzn83/eNi98W20ufL9ZV5cuvjT23Fz4sNpcuPFIj2cvX/ZenF20wc0D30h4enCwVQ7+mj7i75/8qbe8PAuYsDC550q0vPL6+vOtH/2bz31G4fjg0t+l+tycQNqtYAMAhW5XdVZSCV0B2ToraejHrWh1TY5xCsPeoBWt3ZeVydZZSSHlAazXK5UUtdrYjg0AlMujwkq/EygBgB/7MQQaSdlkKEiUIzsa07wM6k8AOFoum23BmxKQkUaPIxObzZRH7n2CD0U+ppjZyeOHwMbgDh3jv3ftWpaDeCgpsUwZtJ9JICWOzIaXKlrgziPBDbQ1sgLXnYxXiPY88B03s68w9axrmY3S0sR0fv8+N1GajqKFAyKv/t/GHTsm5Nsk1WrPd6xnb4XtzvyDXthwUrPSb3fet4x/BSkIIaHcTh27ADCDK6NwO+6SBPlpd++ZF177Y8tGfQUAR8+edWFMHlITAM7h3PZgbCTGC8O7CgIjOheqiz+vgsYDlGzM44KIaZjJPrUr3++0rwPAJA5p+28TgCTWajXeePfN414+eDXu9o0cEFajO4aiIDfIIe4PGuEvra/rc3N2x1V+EvoXgiR73NsQMsoAAAAASUVORK5CYII=",
    "icon_trash_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACjklEQVR42rWUTYtURxSGn3Oq7of2GL9wFBICIaLDNd1G3QhZCOIPEKW3+Q8ZyDaL7POxyVpwkc1dBDfuXYiLLJRRJzMIKmJAGT8W4zjd91bVyeJOTybSmV554FLnUsVTh/e8p+AjhexYheFQqGvbW1XzIdPzpOR3nDFUY2Z6e2Np6dXkLDD5poL/E0X/1E+S+0Vrm3cgHdws4H2PGG+Ml5Yvz6rYA+xbWDg82uM/JUim2ry2ZPM07QMTu0qKivdKTJEQfxSsKgYnvkimB3EulqP4fH1l5fVU8LjQb51zP1tswZyJiiAgSVdRNRIgTpBOMUweq4B4z7iwReCXqeCG7FrRhnsG18X4E0u/ASIpvTfVvQCS0nvLsh4pxWR2SeH71I4vNxS3tyS1/9WlGFR/FIPq5uQ/HyycmJaXg+qHvF892U1jBeDcuYzh0IGpme1jOHTl6VPfaJavZv2Fs/nXVaVZvloMqosMh86wA52LcNuMqeC5OaOuI7COUFDXkcAzC9EcMtc0XW5mBXUdDXqCbVATd694YlSR+8CXAGrWbmvnvQEiomnL0V+hsgLAhQs6E4yRgyQAi/HfvRA+9HsL5LM1nkyL8QKs5PjxYtOswSwAwsaRgFlAu0sFOWzGi9ng+VudVVJ8JKJz7N9fZqUekyL3QRgXh9Y+kyL3pBQ7Lp+Drc6cvO1wrgTsk2zTSZP9vdk0i2GclkNZurxpv2vM3QXMjBEie2aD687cifRccTZal6PNw/t/7ZyoBn7dapbnzVrPsKfdzq3ZFRcaXrbmVJzdyfvVWyADwlZnPUjL27VcMt9zbfOoBZifPnHyQS55v7oiqmdIUZHuYdhurWF4RSLLo5MPf6cm7TrKHyP+ARN4GWHAn0fFAAAAAElFTkSuQmCC",
    "icon_convert_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAC7klEQVR42r1Uz28TRxh934w3ttd27KTUyg8ZqNSoqZRDVKkHKqE2x1aKVKnqrYDggOCKRA9coiAurThwqJA4Vz3lxqFwAkH5Byqa2okJceyIoIRgsj/ieL2zj4OzTajsqBc6l9mdffP2zfveN8D7HCSFpK6s+5ef1d2p/TUNAJW68215bWf28NrSuje91PAvklQkpRfnPx9qNVhKqdsd8MIcqWq1mtWFyI8i+iYAVKtIAEBkom9yeftOpfIqIyLsRa4AQER48iO0QW4KZHdeJNrQugsW+ZOgDwBBAJIURig7O15g21ainwsKAFZWXueX6v6DD46li+mMfaVSd2+cKpX29o1KxriBgaqICEWgSegTJwrNvsQiwiBpj+QLma9ebjhXTWgeQHBGRBi7FYMnJiZMec0fs1LWWdu2daXh/rC8vJzsqzgJIAwBpfjUhFGDRM+CiEgIhfmMnZpttVprxWL21yg1NnMg4l/Fc/Y6Tc/zGoVC/r6dTV5SSh4dQKJ3fiJgsdn07k+Wsie3t1ttrVSur+Lpj3ObovmZ57Yc1/F/eTGeOf9wdTU1N0dFIowj2Z3RGhxMf1muu79/WEwnISro6/EcqSbHB1+FxmyR9GdEQgCYn5cIgpIoacex0go/dTpmMV/Ifr21uftzK9x73C/LcYPI0rr/vNLwbqL7rip179aGS643yb9rzt1yeSsHAE9XnO/KdbdzeH9PK+IsR2T3sPvFoPCc77V/cx3venYwNxsl9TBJlbKTGoD6q/5muG/nHdXpIBAZsxbBLBpjYgFR/DywF4a9EgEAiSOIRUQeDw3b19oB4Dhe2Wjl/Nf7J/FulCQASAC4V61ax4OJ75t6965AikNW9vTIH+h2Y8QAgDmKWJEUEeHqKlOWlfhEIBoACqmUmpqSwJgo3QmNPToqfu3z7sUk5Kf5QtYyhuyrOI7RwgI601+ElzX5BABOlUoBSVluuLciMtwvUjcJGvfcnd3tycljfiwM/9d4C1uLmY9hhKtpAAAAAElFTkSuQmCC",
    "icon_convert_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADD0lEQVR42rVUz4sUVxD+6vXP6Z7skDksGliSW8iPg3jLIRAPOSgsBIK5bDIxIRglJDprVkkwvHnuLqgxmzWHgBAYbBFkDjkkkHgSYv4CkdGTsLIBwcRZnNmeme7trsqhV9F1RrxYlwePel99X331CnjOQa1Wy5qdjw4eWYzeBIC9rZYFAIdORO8dXoimH7tbaO44shDt11oriNAoQCUiBBG049iBop+Z5VOttXq9HTsAoAhHITgDANv+vmMDAAntcUvhuX4wFYJIZAS4KviSNPZ9kghwVyB9Ywx3ux0CAAKugRADQLW6XUSEiHBzMIhTi0v2uBYoANh/8lylvnj+SliuTLpuMHt4PlpYWpodAgCTeIAoAOh07hARiTAsErFOfjOzNhaYiKSSBtv8Uvmd9W5njiW/QsBHRCSFmOIsGHfyL/QvLynbrdmuZ9UXL3z45dmz3ljGACCcQxFd5zxblTGGGGMy13WM53nT2UZ6OyxXLtjdiV2PFn8UmDiXtSQZrnql8mXXKx1QRH89LCj0WBFhTA7i9cs/Hq+90l+/nxBZL4wiYYsIiOju7JmLO5Ph4BazRJVsqq510wdW0h5LxgooTCMhkoHrh+/W58//EU686PXu30vH9hhaq6WvZ/5jyf9V4NiYXdnKygqMMcyKphSpZFMukUWn8jxve6Vwd7+3djqx7KujWkcP9AqA+mJ0C0K/Ln9Xm9NaqGtHS35QPsTMSIfx77abzXx/7LPeV6b5vrKsS8vHa07xvFAz0rwtUyBAAyD6OE0HF5NkcMLxgmlOUdVaK2XbFgBV163qQ3LjpmJrNBoNEREg59sgboswAB/GGH6QkyHJChIjzHvyijeBQeTgqh9OfJtlG0iH8U3PdrrPuny2AqdEIsUv+8mpVrfvXe/3fmNgUvnq7Z0vO8NCpqQsyJ8GXCwhItG66VuW/aqIsgDAtjNlzAcpi5REOPhhrha3NxeT5HitFISOHyTy1C8NgG68EW4gzw4qQhMA/nlrKi2MoWWA5gApcgCwyv9MB/HnQX81xoiJeK7xP2nCdfvJ+XN1AAAAAElFTkSuQmCC",
    "icon_convert_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADHUlEQVR42rWUTWhcVRTHf+e+efNmXr4moR38wCSCooWgRRQTVDQLQYWAIAHBfGAXxa4EoS7cvIy4UURciKA7bRQx4KJCUxAaU0NoghuRUlFiJomgptaQTCaZee/de1zkwxJnwE3P5sK55/7P//7P/164paEqw6re2PLCmVOri30Aw/qlBzC+fOX5kaX5ob2c7ufmTo6vLJ6ONDKoSiPIw42wXPbFkw8TZ09FUWTC8nEfQEVfN568C1D5ZToDoJjn/PaWj9Z+eroFEW0EbgAQ0U96e+vAujjdKZVKbuf3YL9YfgCqAG1xt6Iq1nIt3tyKa2F7ppkIBuD00vcdoysLl3LHuoqZtpbXxsrzb00NDNT22BEc1FWyq4KIeqIeivd5zwMbzYFFNA3cbUFH+1PVP/4865L0EsgoIgog7K0Au/fm7Ysrc3dILjuWCfPeWHlx5JmfLwRNGQNomiLwo7N2TZWGA5mVwdR3mZIftgyltdpKvth17phfGDwg8Z/hxbVkI96urgWdnRezLeErGJk9bMiRwYgr1jc2L37a099bu/F3PWNoa8p48p7H1vNZ/6Gksr2VVCofrHbvvjw+M5OLosiIuvTAkgCiZjfb3vrkaHn+Qlg8HlhM3FRjNDIf3/nwXy61152T6qwMpmWgVCo5xNwlYuoHtlLM2y5NrwYdHc9W16+/Y0kuN7Kb3MxmbPXKklP5arKn/2yEyq/lhfdyhfZXnbXEle2vN2v2pfMnHq+MLM29ICbzxbm7+/3D80d0Nv+2EMWBqCqCwgSIjifV6mf1yvabfms41BpIV6RqTJDzQM3w6nxX85fXJCaYUFCscyuqelWtIweURBzWApCtmbSRIwAyzYERMJfznYU3bD0m2apcSz239X+/n8wRxWNRFGBhetpv6+4eNrJ5HtGiy4dPJN89WANwLo0FsTS2+02fkIiOL8/kjO/fh4gH0FYomKm+vtg5m1frwsnbT1bXH/nW37fSiaDQ4Qc21eaM9220MzWVhI+GZ5wxcwAM/BajKlJefN85m6IqRUj2Luamk63qjd77v6k2csQtjX8AYwp5wurioh8AAAAASUVORK5CYII=",
    "icon_convert_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACoklEQVR42r2UT2hUVxSHv3Pve/NiaglKEq1SRkrKOEOMf4ouulF3WlDcZGerdmW3BRUEEV2puMhCBNeShTtxUXVTGOlCsglOMKlZlA5xY2IRAmny7tx7j4uZTKI4oxu9m/e497zv/N45v3vgMy3begqjozZL9KzZ0r8SX72eb51pYbh8wm7d8n14tTC7ute7u7LHDA4cD/MLk53ABhAAJiZSkNsG+ytgKBZTADGcF403ARgaSgB81J9I7B1Kpa8AbTPeAwMo9Xquyjzo/0DkmyAAqvIMZAmAQqEJUZ0heEehkHRS3Dz44bu+gsvumzQZ1Bh/z0Z2kj/9+1IrZ9YW4JwAihgLWKam3nQrhRZculWS5FD0jXNE/VORn1u/CIi2o7dvDxv2lraJ4ReM2HS4fJKhoawTuCVMEcyUis59qGYAVKs+BHMFY49p1LrJ0rtZb+Hwmoj3muek8UZDmMOaR2LsWUGqayH6ThKBQfX+katN76Dhc1W+7qy49s+8y8M+QljU4G/lmwbOcLDYAxgUv8YEVV0Waw9mI5U/SNMM1HWsMWCYnX2tsCDKEtWq518AIsK3CPmqrVTkOqrPsfYojcYNR/Kku91AUEzLKUL9tMtGKmOSJEew9kC2q/yAH0sbG7WZSVV/jRB8Xpu+0MkZZt37ehcoXAHVUwQ/Hn24irXHepbNZsBo026GSmVzp0abLtd9NVEdw3O03fjYjnDOf8gR3cGXLwvCExJ70Rh7D40zKz5Z/NQh9A5YBIe0FIyPp7mXUQ3hMTFO5qT7mdq5CCABh2r4GLh5TYvFHkRKiDYnXv+KYXraoWxAtZdabYniRNr8SsokSYq12m1WNB1RrzfoK/8W0b8AePrSAYLEMVXr2zFAIjwMPvzHixdLbWFfar0F1MIZ3vUaDJYAAAAASUVORK5CYII=",
    "icon_crop_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACRElEQVR42r1Uu24TQRQ9d2a9xI6D80AKiknoQEERpIGKNhUdEjVpeIgGIT5gESVCAokGaGio8gdU9gcsQkgofkASZ9cRMo8mu+vEj5lDkRhZxAmJIrjS6MzVzBzdOfcB/GsjqQCgUo/nK2Fym6QiKZUgyZfWk6ndO3JYPgUAnkdVA1ySGgbXRnKZVx++RhPFYlFT7GMIXxQKBadWwwmSGoAcOfLqerRQDqNWzy+H0cVKGF86Ko/0vp8edheSuLMKmquA3Fe0i4TaEiVNABRIBlrDWNMy+cy7OZH27nsOInZ2BJErjnaegK0OII6IiIV60y+XpbXoWjN5Opv6FsQPADwnqUWku6/G56eGX6/UwnG93TqlKIskrUJrRm+3xlLt9qja2s65nc440tmJH9+bq6Jk2vM8BcA5dEKX1zavl4LI+P5GZtB5KYxXymH89FBVAQC+76dIilLiAMDYWDpFUnpl10MBNMGkUo/nfzbNs0qQ5A8kjqKIIsJeMoyxv/0/EEopWtPVxthxy4OSN8C0VrKrn5BED8v1xIrlyOzZ0fcAbv5Viv4SFEE3CD4mIkIRsf0IgBS2AKDRYHY/4j0RE2prcjLjApc/l8KIe5qMnAbkXimMbpghM1WtJw/PnRl+ObBB+vZcW+NQx23e0drJdzpt7G1fuUWwSoviyVzGbm42316YGfl07GFVCuLlykby6NDl1m8F0mHf8n2mfJ+pRoNZ13VnYZgj6QRBkPY8quOOVVlaoq7Wk7tfgmhuZyp6Cv/bfgHnlkgVXZCrIQAAAABJRU5ErkJggg==",
    "icon_crop_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACf0lEQVR42r1UO09UQRg9Z+7dB6/dZTUmLsGQUK5RtLCyseAPmICNQRof0QLWxcRE9HLhbmNCJFYuMYHdWGFhYmcssLCwocREDBQWJEYTHiu73L33zmfBgigPIT5OMd9MZubkfOeb+YB/DcuyFAD0ORMdWad4zbJEAWDGmWy5ZT1N1Y7xoHz8QdoWTqcbvHdz7t1IXb3zbX35WLL6aWnVbM8DSMT8+UtAm5lON3jd3d0agBxK+e1csbPfKbqb64Hc5KnMcPH0YR3gZvrRSENn1V1fEMF5QPpE2GsoVAiWtdYihqo3AAQibtyLvrLt7mrt/q7KzY3BOEcaDyHiATBJEsSEBkCIgiIgorUgaIwnQsurSxkAY5Y1bdj2BX83YgUAo4M94ytfPyd9Xx0l2SuAJvSJwGNz2IwmfI/xshlNmuHqkXJpZUGBrbVim4BwTyu2IztcuBgoPi97laZx+3r51/2+kcI8wRdj93sG9vNYbU7y+XxIRBhATABAXXNIRGiJqM0IEZI0QKz1ORMd98ZePso4ky37Ei8uLgpJUUoJAEQqrpCUIUBIig0ISAEAUkQ0Da2DZNUL71283eDWRQgRDgGEbPBBBMgVNUSaHj/onQFw5bdWbJlOEoD/oTK7BlJsUoMU1KIIhKS78bGmGvci3qlYpNIUS4TPrrR/POMUZJeH2irCm/0jhS63TqWyzrPs6ODlJ3sS27YdAECjF7wulVb6DcNs8QMfoJBbyWmI8Cooc4C80VprUL/9K82q3ym+z+QKQwf60js73fRPFqVSc5wBcNxrjqyVvJLvB2Nxv/XO6uqXUCw269q2rf9ELLumpoysU7iRzRVPbm+1/xXfAaYaGrIa6Yd4AAAAAElFTkSuQmCC",
    "icon_crop_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACbUlEQVR42r1UTWtTQRQ9d957bQ3ptxZpaRvBjVBUELQLwXbRnSuhuMlHEfygGxU37l4DrkTQpQoixV37C4qLKJS+pKRbF9bmq0ixUQTbJua9vDlukqI2/RL1bM5cZuZw7z0zF/jXsGkrAIhl58/G8os3bFKBlGhhoe9afr4XAEDKQfUEAGzbVrmpiaYSQl4gl7xvdbQ98ItfejIf/a+DJ1qeAdKRz5avhkIwS6ERb1ZEA+ChMg+vOGPRnFOpx9EV53Q4kzxz2A5IvXwj2D7mb21mfI2LIrhNyoRAl5VSJU1SRAIwDGjNSmUgMDcrQ27tfsPMTQCAMs8r03joEZ4ITBERgC8BAQElIiCpUa36weM9lhSKdwE8sZkw4jJabSSsAGB6cPj52mqmS3tylOQESS0uB7QnnWXf7PBdtH/XVpcV9LtLxc8ZIfpt21ZAyDywoZEPzpVI1vEvp9OBhvtZZyWcSz7aT0fVF+fSaQukaEUTAI50wgIpqD27OouIocitWDZ19ubm8uNoYaFvT+HgxgYhQlUzo8mvEiIE8DuDShE+Da39LpN6D/MawDVMqfVPQGKbc0ktQOv0yeElALF9W1GHBkQE1fXCxhZECBH9CwMkWAGAyU+J4G7COzK2DLPc3NPdNIDicjTr7CiTkH4BJiPZ5HjFau2N5FP3Xg1eeLqr8NvRUR8AqI+9Lq8X7xiW1addF6x9ou0fJbhO8r0Ab6B9TZH5vzKsormFd5F8amq/cw3Nu8SEOfJTvLbUKgBg9rc0l6qVU9pz220mzG+rzVbbi7lKPB7Xf54qKeMzM0Ysn7oVLiwO1aci/jd+AArDJj3q8cQIAAAAAElFTkSuQmCC",
    "icon_crop_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACJElEQVR42r2UP28TQRDFf7N3Z+Mo4GDARaLQIeKzfU4UiQrpqnwEREkaEKIBRENJQUUDJdDwAfIJEA2WKNJQQJCJQHKbAokI6WJ7z84OhS9/TOKEIGCa2T3NvHvz3mjhP4QBmGiE8/l6eCu7S6HRmCksXJ7OauR3wWQXNI5zlMv9U+ufHqrvP7bqlSkWN3Pfv71QmOqXLlwHfMrlPisrDtAT0fZqc0v5qGJ37kGtFgXVauOk4wtA0AjnBW8JdW1BrwJ3HW5Z1HRR1wFRRCaGHWLTgb6m1Uqz/kOZ+5m4V8TwRAeuj4gPiMG8QgAxJqt1qG6L7wc5Te+n8Iw49mg2B2MNsx9aL3sDSrbQP+9wy4Cz3f5F20nP2qQ3ZTtp0Sa9kk3dOTcYtAWZzXr9cYb6u6e1tU0AqVYTPIUk2WRjo3OgIwrJxnc0m70jVwyAxcUAEBU3/FmhEGRszEhWPGArCMP5/EL0tNC4NHM048lJBVREhmYYo/uM2csCTlE85yFayuqOAP41nJOMqYzsvOIMnLZr6++BG8dLsUNJVUAHtNtbu1ruz4ICwz0Pw8lxwAcYizFdAi+Xq1e+ghwYU1RnQe7k6pVr4plposoD+/Hz8/HAzeY2QPojeZM7M3FPRGb2VB2Bvgn6RUTegjiHvvsrL1W+Hrby9cqj4+oONy+OR78nyZB1t5vHSAWlSBz7WBuwumoz/f84BPDyUeV2EM3Vxpn/z+MnUyDAbZ5w3aYAAAAASUVORK5CYII=",
    "icon_volume_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACgklEQVR42sVUTWsTURS9900mTpOmaaVSa2mtIpj4gRsFQReNuFdcBPFj418QQRcygoouBFduulYK/UJsXehCXYgLBTd+JO0kxExa06qtpslMppnMHBdNNE2jpi70woPHvPvOnHvfuYfofwUABiCpqirqvw8PQ/pbUNHMj/+UwrVJQJUN+MMn846WKQ4QEaVSUACImJ47F58pXG6WwKoSX75Z6E3OWa8cAHE9f702L64bB5Jzy4inlkKNWHuqm6eA5zMRmNkhIieeyR9pC3jHzSImklkrCBKCiGj6ozlZsuzBUJ//QVwvjELim8x8vB5YVMvo1guDh3KkxTIFTZs1E4rifViynFs7upWzTrksAZArFfnb2pWRmJ7fK0viPBMfTej5PWuAK4tIYq9dKm0kYEyW5fumZUX6N/uuqYBg5h893Nnjj9i2O8pEj7dvacmAaR5CCv+yFQAs0yppu/oCF2vbE2Eun8wUIARQfYO3aWPI6+FTmrYQoBav67hsN2JMRERMxM287sgICY+HhQvXdRyAqLHaxE/GJCuKt2sqY5xIL5Sjr6eXNkWYy/VDEI2yIwlxkImNkNFpVRQpNwLGylZ6pGyQfUQYskvlux0dyvt42jgWjbJDgHDdisxmjMlWv/cSXPe01k8tTNwF2LNrgCvyonCf7142kdvmbfV3fcnrnU7ZvRps94wlstYFZmGwILd6YfGreSa8NTjhmMYVAO/C/cEX6xrNWCY/kJxbni8CmNKNG7VnWjq/O5FdRnzWPPzbHjMzKoZTXZ5wb+BZsfht32KuNO7AfUJElMLKSLsS77cd+3aox/e8Cb9YHc2417pBq6GqqgAg1DopVu30n/v4dywadtRqOe77AAAAAElFTkSuQmCC",
    "icon_volume_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAC0klEQVR42sVUTWxMURg9373v1ZiJaAUlYsGuKWFBYiMyYichkcxbtDq6ZdFO2/hrO7mt6SChrd+Nhf6NNN5DhFqw0C7Egh0hpBbiL2g1RlSr8+79LGbKYCoNC9/ufvfLybnfuecA/7Eo4rpSKSXym8xMkYgr/wrxV7CCxUyF2lY+s+lRAHBdVzqOowHQvqP9Z3TG99rjVUNKdQWA51Mf5cpqKcSyDqKEUixaW8mgAFg+BYpEPOF5jt7ddHZ5MFR8pWTR0nUf3r083Nm8q2l6quFw33oiec9Mfi3raKl+CiLORxE/nj1oRVxXAsSe5+hYonfz/JLShwCejL1/PQyQAID6ZGqgVnVva2+suq+1f4ktefRXUAAQSrEAgLT96tzKF2I4lugZrk+mntlFRTd0Zup4e2NlFRsjmWFn92RCc0JBr+5QarW2uIGJt9Qke1f9BgwMidxOirTOLABwWUh51c9MhI8drGhTSgkQfX9ZZ1M0rE3mEgtz6+T+6EtivLNYls0oHkNPZqb08Ml49YHp3qbBQas1HPZjbT1MlBWVmak2cb5fSruipuXUPGkVGzI6U4BxTkUC5Z9nKsfxhAUpmNkEgqHsbuWfvhsL27at0oZkzw4pA9ZE+vPg6XB4JGuCie9jnufo+rV9G8A8ni7Wk8H3NpDb/0+My8tHGABI4KYl7aBh6tfGTwXmhx7H2lLbPc/RAMT0J61L9g4UBYIHAVTOeROcS0SlGcbr34BzJkBHY/TC2OjYChOaVzr1dXShMX4iEJh7ueHIhb1gGheAyYpMNPnl084TzdHrlm1amPnR6Xj07sziMRMRpfPuTtUm+h7YUlwsWbhk8ccPb68BQEdT1VYAiB3qLhfSqmPf3/hHSxMRg5k4KySUGpKt8fDQHtW1xhr/dFYTbmeNlLV0muQ6o/3OzviuOzlSPOsQmlV6zRBCs0o4pVgUjE33L2PzX+obS7w6dRpLg3UAAAAASUVORK5CYII=",
    "icon_volume_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACtElEQVR42sVUy0uUURT/nTvfNzM+RiNCwcoHbXrSQss0yqwWQYsi0EAdx/oDgoigFvEVFbQIgqCNK18h+amEGlSLbJGvUQiK3Fh9ozMiKeSjzNH57j0tnKnxhdaiLhy43Hv43d/5nXN/wH9bzFTCTQ7DMMTSY6aSpibHX2EavBRsrYfXS6H4pBLmGBu6MPb2kS/YfwwAfFan22AWXqvrojfQd2ORAIuNlR4t8fz759t9oYH+SzzO3kDP3fi0qhH/garRAfZZXTtXY63FNkXcqaWZE2wSSROQFYHe466U5Fb7R7h9KhhIJZAAgMqQv0POLVTXZB5s81o9zQRxD0RnlwOLWBmZwwnVKSd2D1VavUO+oP+j7nY9k+H5+7Xb8rwspQOADgCQnOTa5DHLPnXvg1O/AuBkxYh/7wrgaAAEp4pENjPQQpr+VM3NF9dk5N4x2BAgEgoKAFCXlV8s5+1mh4Ne1mfkBgF80Zh3rSkFFIfl3NxQfU7htXh5blGxXWmdYoA41oPI5+5GTXOUlQ/1eaCTYsWR1RgvEiYQM63b3RLTFKQJwYqVS9q8Vp4WN2y65namey3/OS3JrX2fmuo06ejE8k9glpZK30j/IUVyVpt1h223DcWkr2A8CPAiY/FCOF2JRKpRLSw0JKd4Br3DvWfM0lLJgIhKjMrhvg49OfE6S1U+m2InMCGdhT26AtgkkgBQm5n/eCYwlkOprnQ7NL5FReRtl8fT4gv5rxIwS0KoaGUUnpyuaNhR2C6cfBPgDw3Zh7vXloKZTKLpuLuHPqvnHen6E0/21rSZ4WAbANRl5p+OMt8jHI7LUkaOrKbx72YRMZgpFkXcqdXmFLzmyLf94a+TrUryq8UvbbkNZsFAnrTlg/qsgje8Ab9YOgEbca8/Bf3lcIYhDGax3DZjdvrPbfwnwbpF5COVUNIAAAAASUVORK5CYII=",
    "icon_volume_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACRUlEQVR42sVUPWsUURQ9983Mm4nGRiRbSRADm5nZmYlgxELYRKwVhG38aPwLImghCiqxEKxsrJUUk4hgLLRQA2KTyo0ziWw6sYiCoJA4s7PzrsWy2SGb6CYEvOV7h/POue/eA/zHItRqGgDRew5tt6Sir4f7AHRBbZUAQDJwHplBeQIAMDxsARBmxb5i+c7NHQjYsA7LPXrY9J0F68QxNnznXhGku+64GbgsK5XRrVR3X6pWdaCmAWCEYW76zmk2BhYBLHPSbAhmAQCm78xJr3y2FUULYDVDQt0HwFsRCwCQP749lmNLDenZDenbKyB6ScwP0np8maE0AAbaDPtJM0LDK3vUoqtgPmP4o5Ve4mq1o1qS4oMEzBKJ57nKJ5OP0V0AAkwbzpr1eBKKZ4jE6ySOvzCwSizszcR6obUJWDXSxaXr3fZAxzxabaHUsUuc59OkiwsYGTkAQEFw9rdxInAfv1uDgBACDAVN4+1gBcUwIKgkffc8k9Izyt5ifuU7atCwXECFyMmjkwCvYXAwQXMdUGT0Kh4aYgBgxisI2kdQ04LpiclmLD37HELkRWem78xBFzcYdBHazwEiKgmVf+0lDsMcALJP8dP01+8jKclSut48xEx3SNdnpWdfI+I1EFSnZZTll5r16IWZGLcZiJLo84cdrabpuhMycFat8TE2PHuqeGcEtmsGLlu+c+pfWcCFtSZUq3oaRe/0DAFnrWeC+U17UtorrSk6DlYPk3r8vp+82FzaXoTQ9gl3q7uhexWbu64/KRnH14rVQNIAAAAASUVORK5CYII=",
    "icon_sample_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACpklEQVR42p1UQWtUVxg959775r1MGrUkgiIpsQlBi1SRCkK7mYVZCIXSVjdSKF0L/oSAO3fixq2bboybbgquRtqdi5KFxmSMMSHE2koyjclk3pv37j0uzNjOkElHv82F736c73yH831EV0gi+giS6qcOkijJoM+QxOnp3vWui4FevdJQvb7ek7X/eFiHR0CSrwEIAHffzonaoz9dx5D1rTuQvs7zApKsMYYKIahTghBFDsbwjyINVyZGk2dv0wzdjA1JP7+6fSNKoqm0mf9Ig9zI5N6rYYBDtJbwPsACgGEzbYVyOb5e0P8M4HwvrQwAPFndfjK3vHm7nZ//s3n82V+N73tJ8nhp84f51a28WpXb6/+d+IRSY01crVadJMvUnxwZKc8svUx/r601p9p1s7MalORc5MoAs16Nzb/MaQCoUqkUJH2AmvU6vI1KXzln7i++zO7VXrz+7MwZNkgWACD0doXp7VOQhN1pNPIsaymJS99ZU3r4/O/0ztzy9lFJxa4j3g+4o0YKWdZCMhAPkvi8ZN1HAoL0gcAhwDvn7IFDQ5bko6yZfTN2ODk7MZo8hWFMIvQBLAGGkowkEwLd8DCstWatuZNdW5lbO/fpkeSXWk2xJGt3Rf5/YLKk4HdIBpKhlHC9vpHemN9cGZ84mtyqVI6nADA5yYyk90XYAhTtt9Lc7bAQJaWLs4vrpxIbFXkottMte3M8Hj228CKNXYDPkMEwNmmaBRfbK74Iaw8eIEgy3ZvXPjxaWPlnrDQw+Ktz7kSrlb+1hLUIIUDSfxcK1hqQ2mg1i28nPxn47e5dmMuX6TuA2yYGqenpqvvp6pend/KcAMAip1zUqWMODB4sc2FxqXbhi/FNSdz3hPZ7h/c6B3vuQTf4zEwf3r4EXALCfkzfADmiUxdJmfK9AAAAAElFTkSuQmCC",
    "icon_sample_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACrUlEQVR42pVUv09TURg9372vfaWlODM4GCdCIolOJhqc1JhgjKSEH8HgH0AQgQQZeH0Bf1RCBNkYBKlg0mp0MtHZOLooxEDY1EUkoQXa13fv/RwMpFBaypnu8H3nfr/OIRwCMxOqABExqgOT4zgCVaNyfEl1Q4n30fxutmzVoXCUw6EguX03MkUcJdUTMxMBcJ6/im7viHkQtWitAGYphCDDbA7lGCklSIivWvtdz0burDsOk+vSgTiRTkOAiDMZTggSV7VSPTDURcStxuhrMKZDMHcKoF0A7SDq0r7fAXCUNRaZjx61tby838YV5XvJqdGeRQAYGFs4g4B1YXK4M3VUYm98rkZa4kU8Hpeu66oS4qJ3niFtx3GslcZGNj9yDdHIqfTgk6XPyuixqZHuTwAwMLEQqd0+7WUCP8NsjFduF8XEgoh57/d+dz6X281qIeQlC/g48GjpLViPTg51rwBA/8MkAIhqiA8ekxBERNL3PJ/Blh0Kt2of1wcTr98oXz2AYQWistdz7N0yWABslCrACgYjxDgXMKIWMIYqiKkiMbPRUkoZqqmVBPqu/PytieGO8xOjXWtMZDNgjh0Fg1mQ2FfTFowVjtTJnezWL79QeLrhebMv3bv53ulp+3J9vfqymsNRwighJqIgG7Pruq4BgIHHi39z29mE9/uPMzPTt7/9mb4+bwbAvbG5LEEEyko6lWLZ1ka6fzz5TkrZVMjv3rQglZaafS23gqFgmH1lSwv6f2uW8Ao7xrYjU2x0Q52/fhYA9goqEkicwUxiPHmfiD6EItFvWikEiBC0BZgZCASKl4lwTRQANhXjtuu6HIulRDkTIgDc3OxYF1sam/L5HAGA0ZqElCVzDNm1tLmxtjqbGN4qZ0In9uFinMA2mWKxdFWenErFTCWz/wdCZEWaNLqO8wAAAABJRU5ErkJggg==",
    "icon_sample_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACtklEQVR42o1UTUxUVxg95947Pw5MA5GYGOLChSQtTTWkJpqYEDbEmNSY2nEDKHTdxMSdqyfdsWviolsWdNNx043R1UgbCiZoTdQSsdRhgaZpKWCFmTfvvXtcAIqFB3zLe+93vu879zuH+H9IxH6C1L7eQWIgGew3JAZBkPp+W3df/z1TDJdWUrvOtcZqajvEm+x4vQVD24E3Ru9bvF/MNDKjEL7wUQRIFsZQXn5rHklvMg605mHUqPeNHTk9FwAcJv1WYPcjYC6Ria1OjjDP3qheHzREBNkISbRKmBZZRyTysOvYvh56WzjwLb35AcCpHUfb5HWgOjXTPzfx/eZ5f3Xq6NDLh1+lUTLw58TA5epU1F2puJ3ut5Jfp7W57krFlSRL6eN8W2t58OWDXy4vTPe+K/joUVOgirPWFgCEaYXfAwuGkMZ7euIymRBJLVxaSYxzZyx5d3Bh+tZQdeqTsRMnVofZE/uNnDRgl3bhSYK00epqRNBlis0XE+Hs0KvfbjXC5DrViD0N9+44XQkGgk/CEO5AvknQZxkbNUv0u4lpV2B5JcY5m20pWpBP4nrtwujhrq7RI6efE8oRH65YCrBEkIFkAgXGeLn8wRZrrFmIavWrevb65Gj7yZ/Ozs7mSpKFsQCkPTmmmPXya5uLfmX+/GJ9cXnk1Zu/gjsd5979/p2OjhAArsz9+p8MM6nAnRuyltEzm82d6/9j4lNrEcdJ7Y37J/rucLGtfeDFZA4ZkyAETN4av7Lmmcv2IY4Xxu/d84FktinvKW4IEjX/8zUydzv7UfNj34iQIcFCE+AFq3XJIb8+vWstAsS/8P5LDA/r985Os7MJCQSh7iBwx765eDxcqxEAfBzTOLeNx3yhwOX5mdny55dWNr5Gu7jgPn14BzvY2zYllsrlvXe7BJRR8rt1+hagFznOphjydwAAAABJRU5ErkJggg==",
    "icon_sample_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACMUlEQVR42p2UwWsTQRTGf29mmrWppV69KRZtknajFUREyK14UUTNSQT/EgVv9eRN8NSLpyDeRI/VWw9SNKagsdCDF0GhtbbNZmeeB5M2Ndm09oOFZfftb97OfO8T+iUcTnrIOgQwHF5D6/u7u3JunO8+u2trlYkJYWlpo4ehg8B/IZOXxqP85gLIdTSAiO28C/s3QAMiYOQ9id5tNRpfB9U5qlVDreZzo5vziMwFr/eBtpjQlpTfQeQEBhGVAKAGkUAQ1UdYfQ5czvo5AxDFhZXcTPFp92EUnz09er54J+ujY6XCvWim2KZScZnQjnZAIyoVR7VqNdiC2pFarlx6F5VLc7tVcTxGpeJUJA+0shZ2+xcRZXExBZByaVvT1IvIVVTfROXiCxUeJMsfGgBMFxnmimx7qQoiFu/bqCpibouyFJVLC/mLUycxmg7z/MG+FTGoBlRBzBhCnHo5jkhAjgpW9YhYnLNAXfE3W8ufZpPllS94jdB/rJixxwq6N00iTpyzoZ1+w+vjZH3zGWtrO1ybjBi/kLJSHzrWveAcylbX6CH4H6bNfLLVekizuXf6r5staCLTxV8KI9kjXa1aajUfxcWXKlJW9TckuBRpq/N23Vub1xAirPcABGcwaRDsE1UtJB8bZzqsMChINIrjU0j6CjFTqHYPjt37fv0UL7d26vW3HYYfFELdIHH52Zlykqj0WK6f7FTSje3PrK6uZ4XQUXL4/+zaA7cHXlXsQY38ASjp3mWn1JeOAAAAAElFTkSuQmCC",
    "icon_settings_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADDElEQVR42q1UTW8bVRQ9d2ZiO4orPiSgVEKKVAEBllUFCzblJ7BiUfEDKpUPiR2gtFKRkBACIUHZIlYMC8QCZTkb6KYJoNSpZyaejjMzHicxobLnwx/jmcPCdmSC4nTBXb133z1H59537wXmjKScPNcfdF/caXSfP+39NFPmLyLCOYBCUkRTv1VLynfr61QAyHzsIxMbpDYlV5vN5pKIkKBNcPnmTSm2ANUgtalibRExSApJcV1WTD9qW0H84eztD/fh41YQ/2oGcWNvL7kw89eb0XXLT0LXZWWGP8mriQjX16ncuIHM9OXrarV0y/STlMD5Sln7IMtyBSzGcm65ZXrRjzmV35ZXtM8GaXb77l1kq6sQESlOVa7rugoAph+9PyBpBUm3sT94b6veuXCn5j1p+tFVO0zsnKQVxF9Ms1UWlkInVZJlw6BW97qf7h0NDuvT1C2395LTGV0GAMOg5nb6m2aQ/MIJpjTFyln11txOxp296F0AaATpV2GPDHuk0043AMqfVvfVvwbkzu7RK4u4xDkcvFCM8c04z5sKsKZqymsFs2eB0lPVanknitI3i7xorKyUttM0e3vtuer3u61+S1HVzigbbmrq0qqi4drFpyv2v9qtIAuAZVWRSxCcz/O8QDwaFuN8RQQYxX1z39ms50UxFPAJAMiLfCSQZwTKJQjKE44F5vzNx/yH5D03egsAnPZgwzsq2Gj3M3c/tesdnrtn9y8eJGTN6b1+Zh/rOtVNcskwqFl+/IN7kJq6ThUAnP3h1QcHo+u6XisBgB1GP++G6bZLVgzD0HjW55ETovtu71pB0mqlvzsHo2NVtWbvZTtMfyJJ04tuzWMWqp6ojd7xjwYDuz38vO4nG4cpaQVp2/TjZjsirSCp2WH/E/dwmJle/DFJdbpDTh/pO563bAVxazdMvzyueZhctlvpth2kHb/DN2YpW0H8kelH7UUj/Z8+nk0UyRIA3Pe6t+teb2vmN4xJjHHGEtJOrM0xSRGRgmSu67qqQF2DYDir55UrxzFjPKr9n4v+H8jTWCs5dQy7AAAAAElFTkSuQmCC",
    "icon_settings_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADkElEQVR42rVUTUxcVRT+zrvvzQ8UKFoFtPGPiDpjUhNi46J1o4vGpclMUoXSxo3BUJihkVCENw8600YCjMTaGqUNDKh5b2GamOjChI0mLmwXTabahqQlEVrT2CplmHl/97hgUEHGdONZnXvu+bn3O+d8wCZh+kvjdb17OPfM0eFzT//TttV3O1E2H4kBEADE45bCzKQo8qxQ1Gld15VUKkVbfO8vsa7PqwDYNE0RiRQ0ImIwrjFz2DAMefPmI6Lss+FbUYiZiYig6+eDK5q4TuAPx9/rSANAt35+p9DUr5jQqKri5dG+N5YBoGdkuouA/lpPPmUYR2xmBtHmH9B6dV25Eo3S7qul/kAoPOI5xaRkbhRa4Jj0fYWl9LRAUPUc25JSfq8FQ6OuY59ZuhxORiJ5NgxDbguFYRgSFjAxeOiE7RSTdQ80jhPR277v9dp26dEV125wXacdRC/sanos6zvO6exgR3elpOuJmSkWM0Xjvh2qrusqJDfcu3fntlDV5yaOt2dVodXtDNY0Twy0z9Y4C5E/fvv1oiS0xExTAFE1ZpoC/O8Joa3NW6u65bq23ZMdOvxBIjM7GQqGuxiA65S+Get/87XOwam99Q/u+qGwcvf57NDhfMXmJTOftxD8j3zJNxTwsyTESwGpNTmwH9JCVXm7uPY6pLughaovO3bpUHawI5dM55aIlNu+9H4UivoEQ+kcP37w2iYoGK4EEFQIrUxoZCnlqmPbrodqAiCl/LnWX/yJpbSJqB4AWLIDogaFqBXgYDlHZSj6Tpl1EPR7sbh6cHLoyBe9J+e+FkI94HmeR6RcV5RCa8lRH66prltYLdzZPzn41ncVoQAzxeKWUv/qXaVpeZlXtOY5IdQ9i81q1IrH/WMnP2sDUL946erHlmU4ifTsBSJ+ssb29gI3vCvRKFuxmARV2ETTNAUAHDXOdaY/medEOncpeWpu38Z9lz4V6c3Mfpn+dJ57RmZOAECsHLP9i8vkkkqlxIrW3KkFgu/7rnvaZz9SVV17oLi2eouZ7XB4x+N2qZAn4gsktHc91xleaglnIvntZ1llZiIAidpaDUX0+Z57dmygrRcAejO5FwmYAlGTlN4rYwNt8wTiRHqmSKB3IvnCqGEYdpkWKpPS3wTDiq6bAQBIDM+c6R6Zvrix+rqu3x8JbTVsVI/F1vHbvaf0LYDgLy2h/bAAy4r75bj/pE38X0T/J1QTxp5bRhXdAAAAAElFTkSuQmCC",
    "icon_settings_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADhElEQVR42q1UTUxcVRT+zr1v/mnBphSagAzWVkUTTQgFY3FcVpcmr9ZQBkyammAMlhiTJsbH+LfQpGmMWhfaOKUL82ZhNCbdmLymQik41ESlWgrMMEBbMxpwmGH+3rvHBWCkdqQLv839OT8593z3fMA/wUy377tmhx/onR7dW8leCWLTiYg3AnTEBJhJCu0TpSFqGIYwANrke7eJQ2xpIGKdWfqTtS4QMbOaYsAXiUTUTUzIEFsaABjrayXQRoU9yaRH0W8JwfRhtLn9HQDoSVg1LPzfEHO9JNeTZ5pabwBA9+yll0mKE6Ty90WDTxXv9AICAMMwxNXBQfLNXT7hqqp6q5zLDQBUL92uV1XZFsxsa36vZmdXYw6rEXcg8L5TKJzOj6UGWnSdI0Tq3xWvQzdNGTt0yAknLh/fHmw8uZJayECQUcyWTMfJFnxV1c9AyDdqGoN7l+cSp84G248bzOJOSdd6zEy6acp6/TEtZFkaQ9Wtpn9PS5QfijbuP+XyyurAjl17zgYfPzc3k2tZubU4AcI+nVlexaSmm6bc6ofAsCzthZs/cHh6pB8AeufHPzi6NMlHlya5dyF+HgAduXax/cXcdT58/buH/5O87oWxfcTiY9gqCYEHhZQdJMRulEq1snrbZGkl+6xddqa92wI/llfz4aFgx1A4Nb5IUqS5VI4LTQs6pPqGGtqnNrXCrTRFYA8ktRKjXjm2KmVLRXacABGB8/lfF1PFX5RSRQG+BwBYqZIgqoOgVgZ53EqrTB4AHJuJVzvVnuXicub5c/c/8UXvwvfnhdt90CmVbSEoQa58q72EXZ76ndOFdLpzaE/ncOUBWSfvGMdd11IrOTubM7WAb1A3Tfl5Q9vTbNvdIBoYG/76kTO1B1bI6zlZ+jPzkxAN8ZBlaTpvQZ7OLAGga2akr5/T3JMau9K9GD+wYe+autgSnh//sp//4HDy0ttrMaasPHnrgmJcuCCTzf4+6fe+5xSLH7GjWrw7ag4WljK3wKroqdneVMpkJgH6Srjcr9nFwpuFpo53WwYHORKJqIojrc+Pen1KTJMmY9GGtlcAoPfGlTbl2J+R4t0uv+e5T3c+aoGIw6mx11nxS4LrmqPBYHFLUTL+FhgWBv/sBoAjs6Onw4nRiY37kLXmE9pShG4HM60pnCkRA3z77/0WYE++ab4T0BEjcjZ8cNf4H4X+L9z9y4moJH1+AAAAAElFTkSuQmCC",
    "icon_settings_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADH0lEQVR42pVUTWhcVRT+zr137p1pg00kM4m1MDFqxvcm817SwdZF5YEL6UpQmIWgrkuhFFrqRiEoxYWUEpT0Z1maQmEWEjdZloHiRrvotDMpIaAuYsUIbW0t8968d08XkxnyN4N+m/PO3+W87/wA20E7v3WpUNAzzpv9/P2gdui8mcAABAALElfIwgA4tiVmq9wTYpsWBAoAo1KRCIIUAAZjFYwMAIsy5GYMenIACAAhn09rz3mYLjlf9Dy+P6xLzm3tOWuZ2cLBrtl47ildcv9APp/u5e+A7FX+/hOb+jtrWMnzMjv6jxrPfqiIlwjIE+MlJnVO5UaLMjd6kIS4QIxryeraMuYA1HbT0qXCAhW07q2c59ieEWl9EcAJBs4KmbwaJjRGcfIpgBmRSc+DeSG81zyNuTnGV7D9OCZUIPH0qUIQKCIe46i9IWTiRHcb80mkDihNr7furyyGI1mXw+gOgClUKhLVqtr8axrMdhAoMzPNuuScBgDtO9+Z2RKb2RJrv7gMgDKOczR92OOU4xQHNk573hQQXwLjN4DfIqJ3QhG9oqGzRLLB7fZHTLwmZKpONvmsVV+5rj13nQgbbO0vEGICrE5G9frqNipIxhbEhojKIIyD2eIZQtmm/Z1pTR60Xx5fATi0wEjHxhGDxghUBsiQjC0GbBpGypMHntt9j20Uf9xuPLip/eIyER2HtTGIfh1qxeVnSuXIyDXE8butevP24BkGBMplgaEh1o82bhCRH041iqgiSfnTnwi2I2GMq2g2I+MVl0D8Wjj87xFgIkatxp2p2j5yYtOQYHLSolaLialGRhfMqvtz2nOPte/eXwzrze818Ibx3B8ooz+wjB9R+72FXK6Tu8d6U08GgdSP/jpJQn4LThbYwhWp1HEbt/8EUyiUzHOSNAAsgehzYv66VWh+gyq6Ffeh49ChjC6568Z357uOzEzxbeO5deO5G8Zz3+sWkvaLX2rPeThopbHHEepQ5Lq6czbdy2baudOz/48j1I8eCUBqz7llPOcnVDr6f7nFe91j2tKITqfZnmApLKpItjzIO2J34QVW4CMCUqSUogAAAABJRU5ErkJggg==",
    "icon_tools_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACVUlEQVR42sWUvU9TURjG33Nvi72hBRUbBAKRmAhDE0fQSRM3HdTJwRh10EQHRyUOhYlER6KLJn7URUf/ATZtYo0Yqbe0tJWWe3srSu39bG/b8zjQRkS+FBLf5AxneH/neU+e5yX6XwVAACAkFH14TrWuNe+secRwOCz8EzgWi3mJiD5n9eeqDsjyUoCa4J2oFYmI4gvGKaXMkcibxWRSD7ag85r9QM4bJ9brFTaBsvFxQmrR7hdF9tStuu8IJCrK+xJjDHOLVuRwt3RDIOHkX4Hj8bh3YoLxOm/cBOBYtnu5PeDr6hsauZBU7CeiKJzOLlU1vkH/uuDZ2dm2UCjkyjnz6oGg/zZjrE9sD+Qts3IpGJQixOicbtSGHNstMqBzW2AAnlAo5H7MlkclyfvYNNwpAqvBMc8M9/sjBU0/tpxbHPB4qaujUzoKQnpLMAAPY6w+kymPdAcDb2v1xt3vy/pDv1/q2NPmfZb5Wp1KLqjxfX29Z/fv9cm8zqe0xrdHAP4QyNaDHgwGoo7tjhVLzsuBnvZMpYpJt9qQfT7PJAfv4ZwqnNeuH+kNvNjUVtOAh4hoJlMe0QwgXbTHojOFwYLeQFqz7q8Wouq187H08sAqO7INk0VE9ClVPq4ZfBW0jrTm3GtNMz298vhaj28WApbMW6PKD9fJFit3oonSoLoG2grErxhj6xi/yUFKKbY5r9mvP8ilQ2q5jvnCyvgAPEQ7iK6cM6+kCo6l6vhN6Yb/t93tRUSU+GJcTOatW0RErwBxR0tmLZyIKAwIu713xZbtdqN+Av66jLDfHg0mAAAAAElFTkSuQmCC",
    "icon_tools_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAClklEQVR42rWUz08TQRTH39ulS39aaI0GEePBYMLFI+rBSOJNLxzaGBVBLyQarCWKUmO2IyAHIBrRgw3yq0RhSPQ/EC8mJHptOIEJmCCICCxtd2d3ZzwgCRT50QS/pzm898l3Zt77Avwn4W4FqqpKAACaUl6Owj7nNSd7SDwuABFClEoVqZQghPDcvoLdwLOzR+REot6MPOmPuTzemoyj7B0grgohABHt7fqknaAhSuVEot682zJwweX21hjZ9LxuoRMAABHFvfa3ryItfefzAgshsCKVEo0tvWUSYL9tmV9AoBxg078BQDS2DiaDh4/eQpSr8gLH46MOQgjnIN/mILJ6NlOnOF3BFeXE5Whbsg9l+eLi3PcfeT2FqlKFkDCLtA7c9Pj8DwCx1OkOzhh65rrXV5REwGrG9ZOMGXMI4N8TWFXHCggJswa177TiKOxherYbAUzGli49f1ybXF1ZOjPHfh0TIAWdbu8pIcTkruO2Bq2yIuRNpcdXPJ7VMzFTS3/wBAITtmmagPB6cXEm5veXVCuFrgHOefd8JtN0HOoYIcj/Cc6FMsto1pe1EW8gOGVZrN1ibMKhFLYLIUqE4DrnvP7Zo5qhHRdkI9TtKx5nuh5bTi8MHwyUTplM7+xqvnp/vb654311elX7+oLUTlNK5XA4zAFAbAGrqpAIQd6g9p71+os+M6bHDG1h2BconTJNo6Pz4ZUmVR0rAPgEhBBr44yPhsP2Do4FRluHKhWna8y2TKJr2ogvENwEJaTK/usKKaVSaps13gSOdlEX6uwnIHy0De2O68Chb+vXz4HmH0LRp4M3EKSXiuJ0W4x1dMa2OM1f6+kVbeu/1tiWjAAAhEJU3kvy7Rmee94XhSiV135/f/QHHvZVqqVvxvIAAAAASUVORK5CYII=",
    "icon_tools_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACkUlEQVR42rWUO0xTYRTHz3cfta2CQEFBpKIxmhASB4mgg0hiXHBQk0tM7BOLJproZJQ4XO5Eom5EByVBrIvt7OCgjUAoViAOlAZIKUgu5WFoKqUt93UcEK2JtNTHWc+X3znfOef/B/hPQXI94JGnAABmZs4dAYo9XW1+3S1ABwIAcOClajqCKAiClnfla8PDLACAJTzwwhULYmtooAAACCBmbYrKluTQQz+tq5Ots4Nn9cVFVim+uoS0pgcEAELQLo48tkf8Z/IDI5KajiA6pgJVgNRzVZI/AiI9Lb6NAQG0z35wF+87dAMpaMoLzAW9rCAImqrTbgJCSvq66mALdpkOHG6+bJsL9ABNNcejkQXQ8hgFN+bReWtbJGtkqNVgKrlLCFTuKKbmpMSazVhmchOAi8lk6qiSTC0iIbu3BebRx3hrW6Qrk/0NjEHfLScSXUCIrCSY8+7qBncqunxSEb+YjRpt0hUVHgNNC+cE8+hjBNKkWCb66o17S/2qrNxPL8WfsDsNhUTH9jrnR7ti4kKQrii5wJQWhjRN66LI+jMekdryjnlERiBEsUz01RvKy4aU5Hq7vLj4Sm/eP61KUqeSXg+xBn2npmkVqGKaQvV6T9WJlzlE4GMAACwTffVt8RA6xNF27tObg67YODrFkYeZjVyNjV+yhvvNG+eI9JYi2/yGZer9qbZ4CB3Rn1DH/MiDzcKNvo3imTeeXVqIxB4ZanCtjKWc0dF7v4P+UBki4RBpnuepnF7BfR40GIFZBkK9SydWbxWU74nIyfSj3srjd74vUwUA/CMnskX8TvtcYM21EkSHmNHpNkwqy+I2ZmwL+y222cBtAADO46FzmUxe8Eyb/GfBIdKN+Ovm/ya+AfL2R7Zx9mUrAAAAAElFTkSuQmCC",
    "icon_tools_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACHUlEQVR42sWUu2tUQRTGv3Nn5s5dQVOEFIIGLczufeeSItFmFey0EGHBQkUtFLSw1OAfEIjloo2Cj9hIOlurVAqSQsHdRoVgIzYaMO7ufcyxcLMmkE12Q8CvOwzzm++cOecA/1EWAMsOgooOvevdmAAQajXRjXehqSkFADqsPHeSkFEu7++Bd3DTX7WawPJypkP3NKS6ZPLiO0qF0z1lO/YeaL98clgwYXGRHd8/zKCnMPwOBIGRTz8AsB15C5bj3DSWdWo4sOcpAIaFuQVwi8lcIWGNqp/uBTvynxDhjGl3vvW7LvtAbTQaqYrcayTVHeR5q9MqvirNl4WyFzjLVhWlx7JCvSaikcEcV6sSjUZaCiszliUem6Kog5EpW5zNPjQX8rRzvPM7HU9zZxRCxAA+7wyuViWWlnIZudMs1Rs25h6K7CFJ64BFeGZHfj1P+aOzT54jiSYz1zura4+2MkhbQaWQb1HwLCN9SUJ/YWPmiE3TWNYcMQ6CuU3EN9rvmy+279VqVQJAKXKndRKyHQWzemLiqE5C1nFwf6MRO/HPO5433mvHbfrZAgDpl084Scj25F+ok4SsJ4P53sPdx//1OMROs0UyrMzoJGg5UXBXR+tQb35DNtQr3cBjPHOopGPvl469VzouH9mU/mbo8FKxd1VH3pru73TX2wsqdi/aoXt7Q/1or1bjYItpQK3/LKNWExgbE1hZKfYC/AerRrO0dinHHgAAAABJRU5ErkJggg==",
    "icon_info_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACv0lEQVR42p2Uu2sUURTGv3NnEhXfbxDEQlQQEYKmEBSTwsLCUtE/wkL/gQEbW7G1sbAaFVQkksaJjUZQE2Oyz+xuZiareRmzO5vdnU32fhabCcOSNeqp7uOc3zmc+90DdDCSBknTtmmQVCRNx3FMkoL/MZKyWTBJtRnHjG8sy1IiogEg+6PW12Wo641Gs1eD3V2mMQbdfHX8yPZnIqJJrvv+0SzLUgDgfCoemJoPB2YqZLq4nE75lSdJL3icnq5+ml4i83O1ieHxhdN/VbllWYqkGnOX9no/w4K/2MhnpxsX2v0SudJJdyF8W/wVNsZyi2c3hUeXKT8Y9BZD1xkp7InOk15wO+FXHto2jch/aj4czM/WXc/jto5vQrYCMl758uwy+Tm5dB4AnEJhKwBMuOVLCS+4BQDj4+PdADAwnNmVn63rhBvcXWOYG4FNAEj6waOUX0kDgN2SmgBAxg2upIvVSzHFmK2EJTvpBSOd2mEC0AAgUD2E/rAGFAAKQFMbuAetDwA4AUCG1hJki1WnqfVVx6EpIqvt4PVMGuwGsBK7a/WNMkoyiAeJACJcgcDo9G4qggv0hBA9IkIAjDVrS7yAvhaaq032CsTr70dzo1aooaH19bOdu3ec+zyxeExEmlPrn0fCqF0A1NOnIEjp6jJuEXwJCOOJ23RMZds0st+rycJ8/V1cMUk/+Jj0g0nHoRlVNvm9+jA/V6+NTgaHSIplddByFPA1XzpVXGo03IXwzZdM+SAAJLzy5ZRbvggAA5nMlsJ8+KC0Sn7Lla5FCtqIKXG4iOjRzK+effu3P9dajtZr4QtNvBbhilKq3zTN64bJ7spyePPMsd2vbJvGjRvS/JvJpgDAtt9vy83U7+Rmw+G0v1xJTVfq2Znat/xceP/DWHC45UPjX8emat+3/6x/hrbNZDMOiBJEU3Az+w2lxNPrDHde6AAAAABJRU5ErkJggg==",
    "icon_info_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADIElEQVR42pVUTWhcVRT+zrlvJi+GaVE7O6sgGsJQkLRmIRRMN4I7Qe5TqdW4qLRKFpP+LKx435W2sdBIUxUU/EtUKO9FqKUgXWV2WShSCxml3RRJBROIiTE/M/PePS5ep00nzdSe5b3nfvec853vI2wSOopUabpI1eqclEpagAoDFVhrUwCC+w0RIRGhdjnGGL4XDrU+sNY6ADg0/E0/kafTtNFHQnlW6oq49MLIsX0TrbltgZuJbw6d3ra1+Mi415F/fm1l+SrgfgIoAWhHvsPflaZJdWlxQX82fLDaDpzWtzbrd28tqNwvBJI0qe89/c7eqfXJQyfHuj32P2Wldq/8+/fTZ+3+K8YIW0tuE+Dssnx8/JKX93tmb9x4amy0vGCM4UXv8beJ6MmZX/1yHAcpABw5de6SE9fjcl7Ph0N6DQCI6A5CWetIWUuufGLs2c6uwnMry/Mvjo2WF143X/nWWgfHl53QVBwHqTYmDwB/zvymSbCdVlYPEpGEYUW1VsylUjGbs8Orq8tLVz+xB37WOlJfhwM1AGBPfGLMAEAUhg1jJr3vPrL/JI36hID2ZTD9G0bBtw6JegFMAUKlUpHiOGYAcA7vQ9yXABCG4U2yhVjxJCBPGGO8u82Y1+1vHoJGc/Wnp7NOGLgM0FIrNU6oIYDabN04U1SGJSS9IJJqde42EUQdgLQKQkhcHxH9Ya1Njdlwf7tiIjfh+1273jr28WMZ+9e9DAI1oNlqP9/8lEh5rwDyQybvykZga/ckxhie6e4636iv/v5A4eFxALD2jbUoipSD7ASwxRjjARUXx0F66OS3o8yc4waNAEJAZfMZx0GQJkntBU/lnjl6Kvpx8MQXxSAIUmI5yiID1tpkfv6h3OEPzp3pKjw4WKutBiP2tVkdxXdV3wZJD777eW9nYcv3Dm57Wq+fF8hFYjTgaA8rpZlVvl5fe3n0vYELWkeqKZp7mFCmQK3LnY/u7DtARC+lSbIDEE+xukZMF2uLy2fODu//qx3o/7JEYwwbM+nd4dU6Uvdlm+tMmUxYUdXqnDSryj7sZ6Di2tllM/4DLid9XW2oJGAAAAAASUVORK5CYII=",
    "icon_info_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADIElEQVR42p2U32uTVxjHv885J02WycrKeqVhOnS2KpOqxQllSaD4Y7ALGW+mq6H+uFF25V9w+u6+4O52tWFFkDcVbBE3L8abuWHRinbalBGxLa1QtbYWXdvkTd7zeJGkS21Txefq/XHO5zx8z/P9AjXKYkdqZmU5jtTMQrOroq6rwEx4r2Kmt23WzOJtGLVsg9bCJjIA0Dk5GBNKWb7ntQKoE0reJ8P9v0Zae20io5mX1q5WVEUVsG1z9E7/J8H1kZ5AOHTIm3uVZWMGAS6SFDvUh+HdvueNzE+9sFK72kfWglOlU3QBDyfa60Ph+rsAuJBf7LiwYe9A9eLko1ufq3XBn4VSbYXp2T09TV/drwWnimY2kekcv3VdhkNNM5nRnX3xw3OatRgdO/ADEW1ZHJw8m0okfAA48WToOhu/ab6Yb0pF9uVKJOJqsLDYkTaRSU7cjgYb6vcvzMx+2xc/PNc55oZsso1hMQTQQCqR8K3h4ToAmLr7wCIgEvLpDIhYIy3f7Fhsg1XS2feP5Wbnspea43csduT5jbE8AAQUh4TAYwBIbd9e0Oyq379Ovizm8r1gJEuY2AopBIDyR2oBeADMtA2N5JT+wTB+NAa/AIAGKF0eSZLSJcLmqOuq1TQWVfNbx0yFymsG6fLE0BCIXy2/GQIIBYBkrXETS3BBGQAtIOIRTC9dBAPB6gZilTZ8vxWEiT/jcX81wwik0+UH7g3Wr9v9feaPT1OU8MfHN6ry2OT/lystRlLTDDCJQOAomPtKZ2Ml2I7Hi9BaLNyevOL9t/BvsOHjHgA4v2lTzmKWzLyLGR9FXVcBMZNKJPzjjwd/ElIGjG+6wUx2V5ep4X0tAKBj9O+tp2aGvZPP/vnNyt5oBIDk6M1o8tFAGwAczF4Lnpi6d+6MN8bHsn99UwmrNS1dMcmRTLol3NhwmY0fKS7mroD5KkgWIDguVcAiJeu8+cUjFz/b1285jqyYpnZWVMG/dLo/aG6LnWbQd8bzdoCgSKqHJOhq7vmLc5e+aH+6FvSdIrGSxcuy2nHke2eyZldVAzRrodlVWmvxLojXUImA76kBUCcAAAAASUVORK5CYII=",
    "icon_info_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACeElEQVR42p2Uz2sTURDHP/NeupuCtILWU0uKhLZJNj9KLXgorF4ED54kqKh3Pfg3FP0LSk+ePHi1gpaC9CQ5FVGk1BhpzaErXryJVtom2R0P2daQNjV0YA9vdt533sz3O2PpZeWyZWTEEgQCCL5vGR83BIFySpP4O8lMPyDdFyIAt5i7omhZlFlQB5ENFZYb67Wl7tj/AbcDJybOu4MDzzHmOq1wC9H3Ci1BPKyZIdKaNvfLjVq9dhK4dJY2nM8P71r9CKqmJXf3qtW1zmCnMDVhTOKpwlzUalxqVrc2mMfwuPfLDYCTz666JS8glTp74He97CMnn1mkjD1MUPJWnWIu4PLoYC9ODGCBKOl5vgzYa2GreZMg+EkqlQQiEV1XZI0XhGSzDkBjZ68sMObsDD0EFN+3R4F9XwAiE92jGW61qpsfAEsQ7AOoatKi3wGo1Zr4foJ6/ReRLonofQAqlegocOwUdFpV12LNyqGkjHkSCc+6OBFE3gJpfD9xHIGdenQw0jw8xZWosi4qv4+wojRBbG/SfN/EAJ9FdRpQKpWO6VIXtHsgVIlmEf1GpRIeNzD/HGKWSCRmkplMCgjZ3k7EP/ZBorgKEycVEXMH5HVMnjlJbtYtZL+4xVylc1+4+cw7p5Cpx71sy7KYWXSLuV0KFy/Efe8BPH+g48lJt+Q1nFLuzZlSegQg6U35yUJ2DoB02nWL3kJypqhOYfJGOzm2r5EeyGSmxTUvRRlDo1eishJCU4SrgpQRHI1atxufNpfjGQj7X0Kjo4POuaEHgtwiijxEEghfQVYSoSz8qVZ/nATa70o0cX87djX29Du5DWaPSWD6AfgLhu7aSTgMJAIAAAAASUVORK5CYII=",
    "icon_help_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADHUlEQVR42p1UPWxbVRg9333Pfk5SlJKQFJBCCCqiVSLUQCshBtQuDCCEQKKCFgYWWAkDW3G2rhUbbExIj58GECwB2SyBIZZK4sZOHMeNnZj8mvjn2X7P9j0MtivLuA3lm+6V7j3fzznnA+4RJA2Spm3TIKlImqFQyCQp+D9BUo77TFIdh2N2XoLBoBIRDQCJTOWiEVCv1936eYKW6TMTIjL31Kj1tYhoknff3jeCwaACgMXFwiMbu+5POyUyvuXk49vOfCxd/DGeceY3DxpM7VXikdXC2eMqV23Q2dlZLESPhkaetCICmcrlSlnTMCyhnLMs3wWfTxKHh/lzotTaY6espaVk7tl25b2ApZ1ZRHQ848wHLDVWKLjvnhwaCNc8XvM8bwVK/H5TPurv8z2+u1u68vBw/6da4zmj4j8zNoYqAIgI/8U+AMRSxYsHVTKaODody5S+Su6Uve4q1rZKc/FMaemDzxd9d/ZdrmwWP25hmL1GIS0arx4elBNTT59cF+HNcrX2JklJpRhozj436A+YEwD/+uLD8zXH8b4TwXstHN1LFbo5EzWttV4gKSJit0c0MSHV5Tv5FwdPWDchWKVW75OUxHb514bWL4dCNEWk3pO8Zkr6Iai1AK1olH4AjKWLV0aG+n9paH75xHDgpbPjA1kRQGt6EBj3U4VqVqxvCzHdIqE+OYmGiFAEM/mCF5sY7fuEpIqSfkBI8IJA0pcuodFLGSocvnv+5qHBE89HbufGRaQRiURUM7N6o1bjq7ZNIxyGmgTqIMXnM94h+D0g7Oy8yxxUtk0jkS3HUvvV3zoVE02VHk2kK6dDHcyvZ8ufbexVK7fWi6MkJRi8h1Harfy5kX9m+8jz0jnv57VsYQQAVrOlV1Y2izMAEEqlAql990a+Ti4n868BgN2Sa0+DdJrk1trf00PDA99qLWPVijunoUMKyhWRF0yf+ZZh0l9y3Lenxgd/sG0aly9L479sNgUAtr3Ql9ypziR33T/iW05+NeM4iZ3K8saee/33peKp5hsaD7o2Vfe921kPDNq1k81OgHaC9hY8Lv4BDnbWxJRILSkAAAAASUVORK5CYII=",
    "icon_help_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADYklEQVR42pVUXWhcRRg938zdu7tJNjWtwRd/8EHF9SmNBfUpLUVQEa1y19iqVXDrDwSJlcaqOBnWqGijSSlKQjXE9KG9q220pU8N2QfxQSiC0K2l4kMR1BYakmyy2Xtn5vNhTUmbH9vvcThz5szMOYewygRhKLNnWqlcvsTZbMBASQAlaK0tAMaNDjMTM9NaGKWU+D8eunaD1toBwO7CWAd87wlnzP1gTgrhnRfE45/u3VG8Frsm8SJwlxq6uTmVGU0kU4/W5iszTPiZHRaIkEokklsdu3Nzlcq2Lz/In12LnJZebQa33uQ1ZH5hdjBx7EkpNzh2s0JIC6Kjtcr0UDqzviA9+cj8zFT7fp3/VSkWWtMy8v/eqhdaa4dE6ggzV011/mk/mV4HEnsd83PW2jw5vqep5ZbDC7Ozyll7ItnQdLy7P0z39oJX+hMvCEKpNdk3CiMdjU3NWy9PXbzL9/yCNcbvf2f750uwx9/sGxuXKX904shE+5bclojmq68R0WdKTXoAzFWKs9lWqksXO+bmps9/ofO/Q4hjsak+BWZSaiQFALt6htZ5MnEnAX+dPj0cx9HCUQY9X6fpWPYU3pVFojZY/ARmGiAKAUDZC0JrvdBV+PqhBr/xGBPOeYnoJYCJ6NAE2D2slPK0JrMC8RX/+kQUg4CuwZPJ9ZcrrHUu7u4b3Z5KZw7GUXRgX0/nnjr6ZWKMRQDkanYT9UQBAM4wcRtA/PePFVO+D/WEOequVStn973duUcpFkqFPgAmdpuI6ILW2irFYhVXAETu21Sqsf31dw/cUSzmbMupKQEAxtA2EdnHgiCUQK8AAgOASHrPAvx9Pd6l5cRabzZKKfHn3Y3jcVT9rSGz4RsAGB5+JQ7DUCZhjE3Kpmy2lbTWRmtyuz88NCiESIiY+gEmoORWVVzM5awxtSc9mXiw55PwZFffV625XM5a6W9kg8e13mx2qpHUWx8fHmjMtHTVatVcv37hYhAWV0zfskh3vXewLZ1p/s7B3WajaBzEk2CqAXhASBkIIf0oWugcfP/FH4IglMVizl5HCdXjGQTd6ds3bnqViJ6xNr4XDE8K+QcJOlGbnhvY/1H+n7VIr6sS606Y9K7q6iCUN1SbS0qZVG9JlsuXeFFV/cAOAZTcWnW5OP8C2JOhKcVN6x4AAAAASUVORK5CYII=",
    "icon_help_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADXElEQVR42p2UX2gcVRTGv3Pvndlt0pimdqVVglQEW6tC/gitiM1CqRgRqTCxTTaJoVD1QbA+9E0ng8+FCr4YhGpQ1Im2sUhfSpmtf9KaNARCtrVN6cZGbYxp1XSTnezM3OPDJmVbs2npgQuXy70/Pu75vgOUKYtdaTMry3WlzSxs9tR2z1NgJtxTMdOdHtvM4k4YdcsD2xYOkQaAzsmhJqnky2EQNEJzjExjnIj7P9nQ2OcQaZv55t3likqoAo6j95w9ti6+4aFPVWVF88K/s7MABqG1D0FxFY/v0FpfyM/M7PrqyZ3nV4LTklJ0A+cyz6+pSlSMaK0R5ReUMNX9HOkbQqkIwJH56/98VPnAuveloV4oTF9r6N303Gg5OC39mUOkO379+YSImbVRbi5lVt+X1kHwbuiH51iSKZV826hY9WDuj+nWykTNe1rr+lwhv6mvdptfJBH/r/sA0JY93fT63DinxrxHOybOfNH5+3DhdhUdVwb7OybOjDbs22d0TY1we/b0O0Vhnrr9rngcFgGAANryM9fHP3sieQlER7XvvwJm6sx6cQCwzp6oljFjIzNfHe7pCYK5+SMgtBcxTXo5VyweUh20HgAz9RK5RSW2cDY6fmr8p2fM6qqjIFwwRNQFZlKTQyd1FO3c7nnKIQrL243ZZKIAAN7i47GpTI4dWEF7trk1XlP1cej7Hx5eX39gqTd6YqAACFnObmJxAYIyAOpAxFPIhdhiRSBigt6/MHvj/OH19QeKCRwzATAzngbhyqlkMlouMALp9OKGv45Vr25ozZx8uI9aoprhYQEAkaJdFOFFy3VlOp0WwJYQYBKGsQfM3wLgm+JKwU4yGcK2xfzgZH8hN/9LbG1NLwD0NDYGFrNUIYWRjFZPJxJ0KpkMHSL92m9DHwgpDR3pg2Amp7tbl8m+LQCg7fKPj+29NlbY+9fo8a6L3ycAoD071JzKDuwHgE7Pi3ddHTn0ZiHLqYs/vFRq17KRXgrJ7ky6riKx9hvWUW2Y9/sBeIJoQRO2SmVYpKRZmMvv/vyRbccs15V9LS3RyrOiBL7VPbhq87NNbzDoVR0Em8GsSKnLJOg7f+bvQ18+tePPlaB3NRKLTuBbkmW5rrznmWyzp0oBNtvCZk/Zti3uBvEfFqioim4Kip0AAAAASUVORK5CYII=",
    "icon_help_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACuElEQVR42p2Uz4tTVxTHP+e+5N2XIiNUp4gosUOYMTeZl8QoiAufiy6KpYiFQWvbRXddqgt3tv+C9D9wVai/RhERbNFsShHEQTOZjiNCiiguFYqTl/fe6WIiDjOTMXjgcuFy7uece+73HI9hNjPjMT7u0e0KIESRx549hm5X+UiTwdrMzCiQtRcyAFurHEH0mKa6XwSLmCUVnY3nOpfW+n4IvOI4ObndFvIXMeYoafpG4b6oLqtIIMZ8geqiJvHxeH5pYTO4Wb2POfepX/AfKFQ1SV4gYgXqGDmAsJT1e3WQJ5K3j/LVyRDI+GXjssjqbP3Q3REju9NEvvdyek9Vz4tKR8FHOG2M2ZkuJ6eMNT+rsi8uvN7L38+XB4x1n+oB2ErlSLAvVOtcyU6732zo4rWONnSzNnSPaJIP6lX1Q3cWgCjKrS9FFAmAevqd9pOlXqfzNFO9pmn2DSAUiwEAExNbEflclZc8oK9pelXQHwBotbL14MGhoA1V/QuQfnvh93j+n5uA0O0uB5WpQ3as8ASR114u/XGlhOZPlNIg22wzPfoY6QPwZcninA9oMO1OqZ//A+Rib659+O3DxRcD/xjEGy70KDIAqsyLagNQbj9N6HRSQFX0DGm20JtrnwPMu4BKdgDRf2m10o0a5v2BmMvkcs2gXC4CKc2mATCaO+4lfMUMHlFk6HQSQETMtyDXAX2X3DA9ezZ0C7ZWaa2eF584t8M2XGn1z/u18q+2VnlLOPHZQLJDwAOR+9NTU7ZejW2jcmtLvTQO4NfLR/3pvWcAKBYDW6teCJo19cOpr1eC443U0vlyuSHWXBFlN5rNonoXkZ4iBwWZQfA1S07GjxdvDHogHX0I7dpV8LeN/STICVTLqOYw8gzkZi6VC/+12682g446Es26zhry/NFm8grM2yCAGQXwP8Fp+vn9IqjeAAAAAElFTkSuQmCC",
    "icon_filter_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACMklEQVR42r1UTU8TURQ9970ZpvZDkUQTXchKCS6Mexfu1JgYXbhx59rfYFI2xrjzB7h1wexdEBc1cWFCRkK0UIRCtdDCtEIttJ2ZdjrHhcUgWKAavclL3uK+c89995wLAEiTiqQmafzBEfzPEABYKDXvnUzGHtbqXkGBIyLo9n0RARQopaVhaNML2+HzsQuJ0v40g6QslZohKXfjMQuBH7xjFKUg8ltwUaKEbEVdXh05O2RVXLwEcAAYJDUAfFjcur5aC/zc6vb9o9qcWfx6ebUWNOcL24/2YhyIDGkAwHxx50GlReaKjZsAkM1yiD8GqxyHJkmZydcvftlsB0trzWeHgu5hbgDAp7XW4+Jml9O56hgA2Lat0+m0IilTs+uJvOtvFFx/8ich4mhVOI5jAsBSufWiuBXU3+eq53tFxbZtXaj6s/l1z9kteGypkRTHoQkAK673atn1ZxynFLdtWy+WvMmVir+cyWSTJFU6TTWQ/mzb1gDgzDfOlbfJhc+ta9msm9xokNnCt1t7v+2wOFB1bm6OABCPA82dIBIFHYYRG412N2ZY7V77HBh4n30kElGWZSgR0VEUahHhcTrvCxwEvtJaS6fpbY2Pn9kREfAYTH+x9P4BAsDHYn34hGmtmaZ+2/L8p6ZhTrET3rk0mnpNUksfZ/ZlLCKcmJiQK6PDNb/duQElpxKJ5JvTIzGrMwDjQ6W3e8+X/dsrbvAkl6umSMpfr8qenf/dviWpMwMu9e8xBXRFasLvygAAAABJRU5ErkJggg==",
    "icon_filter_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACY0lEQVR42r2UTUiUURSG33Pv/DnjTwYuEtoFwcyihHYF2iaiTS76hIjIhUyQqemEUgzc+ZBRmVloG6NBSYVR/Fq3aGW7Ni1aNG5bRZHg4DjO7/fd0yKNwZ/xB+pd3/ucc9973kMAoJQSoVCIMpk2willxrocEDH+lwgARuJL3R5voLdU3P4G0HkQnPqXWAAyL6QsaqcyMx3t/b7/jAtgAqVtgO+63V7YdvUTMzcdCmcARAJAAayv+gPnvMXcVhrAATAMw5IAMGDOd44lrNKz+MK94545oOaDo0lrZ9BcfFLLOGCFUmsu07xpD40v3A80tizv7ORuv4o++qCU5QEyNgD8aG+XqXDYHhx/e8nr83+17erM9MuHY4ZlyXc9PUdbp9SaCwCG40vR0cQqD0VnL+91o5QSYKZIJBmITKZ/Pp9cWd2dJtdec3UVDr9xA8DIRHpuNLG61a/m2gGAmckwDPl8auVLJJ7+XPN8qjsVNb9D4XDKlUo9rkYml98T0YVcMXcju95avthRWRZCXCsUN6+0YaMAAKZp6qPAYl8dzmZbNQA4jtPncnk6/J5AR1vwV4PP5+8pV8v9s+bTPNAl6kEPAQPBYOZviirlomZty4Z8M1dKRUdCVsBM66GNY5Mm6gaBQIAUQjQLEEmtbXnS+IqjzXcEkaCKXdpMJru3AYIQ8sQ74QA4FosxACpJd0GzLjT6mxPD5mKn1k5ZaKIzg4mIlVL0+sWDrK5WbwFocft8H/2NTV4tmE+1hA4XE/DHz+GJ9B0p6DpRYSo51pev2Rxnk1JKMDP9s91qWJbcjfyJi/wG4g337LAOpLUAAAAASUVORK5CYII=",
    "icon_filter_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACaklEQVR42r1US2sTURT+zr2TRxvSp7oQfGxEzcpSELRK60ZBBF2YYmkTQyxZ6F8QZrJTV65FuihYcLp1oyANxWptp9KqUSmaqKE+2mKpTVJnMjPHRbXU1qQPwW93L+d+5zvnnu8QAKiqKl5pGoWQIqANm0EScEDE+F8gAOjKDp/z1dXEzLn5LBEaQORUfMQsIEReepVFp2Te7N19dGp1jMLMFP0wYsN1z3qqfHBM6wmYgyCsJWcARAJERXbdQ776et/i7MwdAGuIEWZdAkBkcrD10uzzH9H3w+fXK7NzcjAUn31RiLwburzEwfKvgSoPKAAQzQ53JL6/4Uhm6BQAhF/qXpVZqMwiYRgeMFNHOrUv/nXcjOZGrq8UVhbL5B+fXo1PT3DnxMP9ABDWdQlVFWCmrvH7gdjU2JfYp2d3AaCVBxTw0j9VRMIwPAAQzY3cjk9PzF94/WDnUm+ZwrouY5/Hxi/mRo3lhMxlScXKw63mZjthGJ7eXYe72bEf+Wsb750xjOpwf7+oPrK3D4xg8W22TWUWoXSaK82v+HOOiOcyGRcALDPfrVT5mxq3WU0Iba/y1gTb7ULhSv+J9nwKKZFMJt1K1YvVF6F0+peKAEoLRZcFS59tcSlfdBS/1wIz7cDMuk4TFY1AICIhvL6AAEHaLsuN2rcssTQtQVISF0rfeg4eWwARCLzhnbCGWNM0BjPZfqfoOm5RqQveiGQet7JtmwyiLRMTEUPTqG/P8bmSaZ1kQq0nEEj5G+p9m1FcXgEz/e5nLDd6mqVokfOL13oOtOQBAghbX5Uqs+AKJvhnhFmXKg8o2ESSn+v4GPZemjMDAAAAAElFTkSuQmCC",
    "icon_filter_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAB9klEQVR42r2UPWtUQRSGnzP37p01EgQhAe1lN7N3d6/eUmGtFG20cAs7Cyt/gz9ArfwBtgr2FpYuCDYGjIHAYiEpIpJCCYlJbnJnjsWGuNHsRxR8u5k58573fAoDGLpdYX1dOCl6PQ8o/wsCkLQXbouJ7uH9Z1U5C+pHWisgGGBLJNoxFE93lj6t/W4aA4KaUuCWigH0najMgvpDoiOkYlC2gUwqkS3LynNg7TgdEUA1rXdslu4mTXdnUpiJc85mjR+2WX8AQLcbHW/Z6cQA1aa7ay811bYa1wFwLgEMYMjzCiDJwsIFm6WFbbnHA1Ki8TIOyJNm46HNUk2atdpQRAYQWq3Ttu2+2qzxcujPFJ00UEXSds9s1tg4dbF2fijDkW27D7bl3g85HElqjpwWF0vyvLK3tHKfwNsQ4lfk+QxgbMu9UJgtSq4e/NNx/Ssjiuln8vo5HypfJIQru/u6ZG20ifc3io8rr+l0Ynq9clzw5pi7Xyp8CIQQEceKDx7YA4T5+YmTZiaMj6gJhqIwCBEhRNOO70hiLb0BJPb6jX5/c+BIpt4Jo1IhSahuo7q9HydPqmnaQbVAVf6ZeGN5+bt4uSaqZzTmjcSxPYlimfCmAEmW3hTlcrG7/4h+f+uPIv8FzHSTNWIBjYEeLpm5uYjV1alV/gQoOaduQjFvWQAAAABJRU5ErkJggg==",
    "icon_clone_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACwElEQVR42s1Uz2tcZRQ95743v6dEUJEmFRNQqaEFpXHfsXv/BolCQbeiC8GZbNzZRQW7dCkM7lzUlZmNKJgubYZgS8bURqSpzu+XvPfd4yKT5kedBHceeJvvu9+99517zgUmqNdlkiJJ1mw2I0l24ovwfwDrdVmjAd1/OH7RctEXWRZeyrIAgNwPkReLBdvLwnevni9+AiCQ1JmJJUUkw3qnf7tcLlweJbu3CcQA/CBIgCqVyrvDbn/5tYWZryTFJLNTM0syAGhvDX652+ndnBa3/lt3++5mrz6ZQ6HZPJ3z+EiB1IznJMWbm4h3dhCuXEF2+NsWGdElGQCEs6iIj7BCQE4yk8SFBaZr9x7PdB6lb46TRBDyLl1uPxhfy+cQOzR4+YXyD5O2CBznPf63aq0W1P699xwRr5J2iYwgOaI4WjZiOU0d1WoZ61uDWxcvVD4AQBLHEtthv3oyrFqNmWV8o1QsXep2H70eUp8F8DiE9LN0L8yGTLODwfgjyK+3WohI+snm7AgVJeiQu+DIkiTx8jO5zcX56jZBpzhanK9uL85Xt919B2ByGscHev22Ui192N4avA3ABOTdg/kwf3/j4cgjs2fTxH+UZI1GA0bmHOK0xEbCJfHrC9WPd5O9dwqF+KbDbxj4jZkB4K1CMX9jNE6vXZw/9/2dO4hWVlZ8X96nGGTaxa+d4ZJy9nNZxcrcHEcAsLamXL+PCEA298roveD++R/3qjO12tNmsaNFVlcVSypIijPX85J8468/n8QsLTGt1ZjUasxCmvbAY++n6Riq1ZhJEsnQ7vT6lUrFzgd/f31r+Ld7sNgil4fIzbJSMf9WMt5NJ+biyf3xlI5JhonNf9p4MPyyUMp/ujvegxnN4SBNESgz6ztwfdKMneScZ1lTUtxqHT+7ehVgo+HYH+J/x8GCmoZmszl1Ef0DtXJ8BD0FZbcAAAAASUVORK5CYII=",
    "icon_clone_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAC40lEQVR42sVUPWiUSxQ9d76fGPOSQNTCxafVa7I+UFRsLDamFOx2K/cpItkuxPAwhYmz4x8WGqOCsulWEWVXbGwERQUVi4hWSaWiPshW5iUakt39Zu612HWNmjVYeWCYgZm598655wyhDq21isfjNDk5KVNTceruTgqWIB4vUiqVcvjdIK21MsbI0Jn8nw7hJXFuk2MHAlH9DPtBoJjt3T8qG45mswlHRLJSYDU1lSUAUrHIEdE2ZjdBwEsAz+vjRWSrE57fcuR//12aiETrh/5Kgf3ubggAkNBGWynfPn/sQP9yBweO5/coqI3JQsGbKS16yWRBisXmnDcyCyQiovZaNW/9UqzqxjN9Fqg9m4g8Zpor1hq4YhMbgeucsjE9Npd7TiazPeobQmfHmps7OIqEmUNS+Hvw1LVeiPIVyfzZo/ueNq4D3/Culss2PX1HBvX1tW3tq58o0D0A94moUyk6CKL7AN/1W1Y9GTiZvwwR0lroh+YtWfOXhTHGInRbgzDcvFCe38KCmAAzzvFpZokxEKuUF49AkNHZrGcMcfPAhFair9yJZWttxG1h+9ux4XSJAAbUwthwujQ2nC4x+AOAclOO43HUn0F3grDl38Mnru4FoAQSgllVuPzm8Klr7ClvjYh9prUoIItZUgGEqamOUyliANQRvRqytnLA94OLAhkF4RaIQIIrQRiMOq72jo3886AUG/eMMUwiPzVJ04wDJ/PblfIm5isdbeNm7wIA9OVywfrpaQ+AnQv+OkTgcx3R605jjG0qt7q9vZmunV7XTKubde/WiRL28b7Rh/FMJgIQAUD/8fxHRcuratmKk4WCV0ylXP+J/K7VrW2Py4sLQyDMAqIAYiXsCch6frjb2mhPp33dZUzWfTHST6nQWisgoeb8/y4EQbA/iqoNBdU+IJIgaPlkq5XB0ZH0Da1FfS85WsmaNYs/ApBAbQaQSMD09PBS7f8SapU3RzJZ8JrtfQa3bUjbqcsulwAAAABJRU5ErkJggg==",
    "icon_clone_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAC/ElEQVR42sVUPWxbVRT+zrnP8XNMiUQJQwrBKVsoCBRXKlNsuoHE5khIuEEIFYmhQ4XageG9t7BRCSqByMZPhGQjFpZIrbAjlTZRnLJF6tDmGQnCQJsWu7Hjd+85DGnSNo0bxMKZru459xyd7+cS7kUQBLwShjQO6Eq1SuOlkuKBWAGoSuTwfwcFQcBRGGr5j+XnDJvz6uzzmlgoiLYqVLx0mp21c2PP3v04QsGBSPdrzCthSCBSbCZfMfOEJHYJRL8SaYNIGwRctd3NJc/3z1yP/TKINNCat19jbxxQACDCqG1v/PjtC6+d2qvwnRuX3wR4tKQVcwsdU6pUtDo11RfzBycnMHog0JoXx/DSNw+4mYkJu702ERkAd6o05QDsS+JOYwURARJR0Z7UBs2M5ZNS48LQE39ePSrdRAUyoKIvTceLxyllPIW2vz509JdtrnBv8x2M95p2rd7St3+vPZ0ZfvISsbkAxkUCDRnD78HQRbFuzvMzl8rxwhdQpUCVHiHvvj4g28f5YtEa67/qZfwjvfW/XrHSHVHFLefkE+t4xGl3xN5tn4HqB5P1uomIpG9jUmSg9w3A4qzt9mRweCiezU2uEUGIeGM2l1+bzU2uiXM3AXT7YvziFj5Q6E+pbPajE/HCWwqwQgdIHHfu4MaJ3xaFjXfQJsmVQJURhlhlk4KA+up4ikigSodzc2el13uXfe9zqJ4jxQ/EDCJ8mUqnz8lG5/h3uWM/ry0vmyiKhHaR9Yjz+iXKzcU8My+lmbIzh/IbAHCy0Uhda7UMAJs7PPi+inzajLtD88WifZyOabJWMy8XOuYpZNxqLMNKJOvr7R0eZvL5BEACAKPXL/8Nw/xvDKLzxaJ9Rit6nt5w5eaV1kB2kEXkw+nmwm0RYWYWJ2qIYD0//brt9pKtl0q7/489oQg0YKDAq83MZ8YfmHadTQDEAKCkSmD1sn7Ltjunvxk79n2gyrslR/tZM1D16vX6Q3eFQgFRSIII8p/+1ECVH5cvVSqmX+4fUS1g1IKcALkAAAAASUVORK5CYII=",
    "icon_clone_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACb0lEQVR42sWUMWgUQRSGvzezd5eQk2A0TcQIIkqWbFBO6wUtrbcWoiIoWFjEwt7OQiyClaXFgRYWpgtbiIJsITHxKrGLJCQmXrzLZXfnWeQul+Bdks4fhl2Y2W923v+/ga4MUWQBA3Se3bE79/8l7T/SAd8/qwV5geo5VEEQABSHEYMy1zo5+oQ4zgE9Cuy14c5ZfYlIgOp7BA8Vt7fKoWLNTGljtdaCV4ShRxxnR4EVQIRxzd2bnYVvD3stLAYTNxEZJ4os9bolQqmSHwbuKEU5QRh6gMfWVk6SZN1ji0Vlk2o1h/7AXmBBxBHHGZWKkCQplfPDpXzoGnmmCkXQoBRM3ECMJ8LW9pfFD/u80n7grsplLVcunk4zbx7RSaTjJNOImUYVFUMx8Gd3FpYe9AKbfe9ds+I4S1vmCmImbdq6bAtuTNF1B0+tl4/ZHTemuc4I3CMM7YFve4AHUenWTjVD1ZWa+Y9GUlsGcaLaaCS15Uattizq1oDtfjU2RFE7r/JOPLlbnJr4WQz8FYx9i6pplEvfi1P+qoicEpGP3W6UQrsEfcyrVh0grYWlxwOB/1WtOYNTp8oFEbmNMosxf0j1U2txaZ5KpUCSpMjhTdJ3x8HJS1ed9T6PeANDy0nSAKBSKVAuWyArra3cQeRZa2R0uFezHIxbGFoGBy3NZp6vr4wKuKzc7PqQJCmQAkjg/9aDHvUFK3GcEUXK3Fxupvy6GmM2N7L7pcDfQNUg4hC1qGRquI7b3aRX3KSvqWFoir9Wn4vILZwDxHTiAijW1l3uHqULS6/bhrpj1XhPuy3+r+LY9crvcWWOmO97+f8FWoUGaMlvpXUAAAAASUVORK5CYII=",
    "icon_code_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACZ0lEQVR42qVUPW8TQRSc+0hkoTQgKCJhKUUAQfgRcUGQQhokWkoKClAESCAa/wdKOgQFSk+F0DUUATkxYMf3mZy9e45iJ4exb893Suw8CrMJQo4Vh1e+3Z19M7M7wCnLINKJSMH/VJ5IzROpQ9fyw/vjlgIABaIJOxDPajU6PwDPjwdORAoRqabfmimzX7MSoOSGWafeJYd37q06e5eJSB1LFiLSAcCpx99MFn2WfScQSxaPCiYXH72dpAoAhmGM1PyIUqFQmFAUpWcF0RNNV28CeCj1PCQsEMAzk7ivaUrGrSdvc7lcb21tTR/tuGHoALDhtxcbMVGFizvyMgCwWLRu8XgZAL5vta9V9w7I4uLF4CzpJ9FXAaC4Ec7xVp/soPv0T38CABijCxYXobPduSGpV2rRrWZCVGGduwCwskLaUMMq1ea030xr3k76Sk4qWXg8XTRZxKWmkoXNxYPNRpLYfuf6MK1VADjYVzUouNTv9125MD8/DwDoUe+2AhRzuVwPgBpFEQFAerBv67qeOVS1c4qi0LCJNQD44YWLu12iSrW9BADlMk0CgMmidZvFjwDA8P0MAKx77Su8dUgWF8//xhhi3sAAi0fLQYuo6IZzAGDV6aLFRejWornjvY2prUa669TjNyNBj5/bwCxvu/vab6ZhtSmmnXqyYPIoIGOQEyU3zLIwXfV2ki+nectHJsrJNxvdLZN13ps18dIM4g9yj8nEJ383/WmUG1Pyl47zpZWi35qpBOlVmwvf5vFjSdllyezXUpg9UxhJakSk2UH8zvRbM/8Gz5nj8ySKo+J03Au0s073G0G8wKn+//PMAAAAAElFTkSuQmCC",
    "icon_code_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADCklEQVR42q1UTWhcVRg9371vMmMytSgWjFTJRsGm4kbQRcVGUUEEEX27FNTFexg0TqbFxjb2vi+ZtIskDrQLeW8xZDJpF282RVCQLjQLwUWLaMmiNpaCmooh0OrYZPJ+PhczCYUkkFbP7nLvPff7vnvOAXYIY76xACH8FxhjlDFGbbeH/wEEAI5/MVMYmzkyfOrsAzslt+5ciAh5nkc30fOYgrbuxy/XmFnyf/70MFTHxGqaXv/QBN8Dvy+KCBGR7IjY877VzBwXS7XzImmDP+UDAACtn06T5BIRudlcfpI/4Z723QTAluQbLTmOn2Hui4tjtaLSaj9Ev7/esqT0ChF+1R3JIZDKFU/O1pg5dhzf2q5i1Z6ZFQRuNDhaeS3XlZ+Kk7U3yif6L9+48YgGAEF6AFBzkx+/+0e01nhBa6u/MFYdDgI3MsZY2yhAFAAMjAS9RydCGRqfPdz6MD8DAEMmfLBQmlk+PF7bJ9KS2yBXXj5ePi9Dpek3AcC2Q72pYs+DFEp+d2d+11dxFJ0pH++fchw/c2VxsTW77MpzJHL74trCz0QEx/Ezp817F243bjlaZ899NFp9sl63003EREASkSZgj0h6dX3jIA62lJLgVQA/zDHHYRiq7u7Wg2ksV5RSOQvSCWxWh7LtujrDzm/NlZW37+vcdXpwtPp6ELgRsKQAgIieF4ULAPDl/D8ZZo4HRyqP5/Kdc1HUHJ468c6lrUax7iYLAIZK1cLRiboMjAS9AFCcPPtQoTSzXBid7l0/aw+Y/JFT55aK47NVALDDrUk3vO/4fiZw3ah4shZoZb0VxfF+S/BUDKnsjh/tYe5LimOVvVa2q57EEU0d63/WGGMx85Za3tBx4LqxMcb67NghR0RuEZJyjOQZEH5k7otbxtTTIvLESvPmS22FpNsZ5E4Niud5CTPT36vNF7uyqgMpfQ2gvNHywqrb+Gu5+fn4B409WFLMnO7I0kQk7Qy4boeh3nu1+V26Fn8BAPvm54WZF9qhQkyU3lNs3m2c3hXsMNSQewv3fwF3dWU0azuGiQAAAABJRU5ErkJggg==",
    "icon_code_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAC50lEQVR42q1UzW8MYRx+fjOz21YILQ4SSuIr1MehGx8H6Q7xEVyEic/dLY0VN8HBbTp/gEg46UHaKIf24oKIyO5QOmWXEEUpM10fkWwqqlhd874/BwZNu9Lgd3oz7/s+v/d5fs88wBjL5JQGZsK/lGmaimmaSqk9/IciAEhyJhT3nKO7+m5UjhV8ODVmMtFInrehWviszW698sKyLLn9mT2jvKwix1IaYqDgzFkSfWMBDCIuBTysswmoFlmSFeUCadRsWZYEgHCofKkUMgvGgdCUCR0WkaxLp9U/af4TOJnJhCwiP+Z2HVY1bZGQfDCgTMTriPglgWKkKOWJ3J2ztq77yWxW+6MedamUBgCx3o6N+wcec8JzNgXNACDuOXcTfc4hANj9uGP+vrf3OOZ2Hvv97ig2YgUAdnRfq2nIP+BErutIMDAAaMg9rIq7Tv9ez1kYUN/zvHNtcrCH4+6tLQBgtLWpI6RoBHj3I3taRVXlJTFUPNVSvfx4MnM61JMeZAAQorCCWX5+4V5+GrBonb3yaqH/XVItKzsfczsXtBuGHAFMAKBJFURThS+eff9ci2j0+0pArCeie7Zu+W2A0jP4o+GQ7CFVLVcUGjeaOxQD7cq5eforf+DTtorJk07GvJubmyKRr4+688HgVjEpVwHgopcO2bru7+xNz62ommD7XwrHWmauyBo8Uorhw3OdQw35B7yj+1oNACRfZ6bEXKc/3tdVE5w1Um3j699k84nc7RYAKAVKv9utKRL5Wp+73UTh0NbiF7FIJX8xS5zJeYVZdjQq6nuvT1cmVrbLYpGap0eW16VSmh3VBQhc0sdNtbW+mUppzdXLkizkgMrFE5CIEOG+res+iFiq4WaWYt6n94NrmJmi0bQcDRQAfnmQiC1mAQYVnhRXh8NqGBquKIwTAeXQy/CBj/kPQ+2L9Y+NpqkEf+aYin941WBW431Oa8LtnDUieP42Pk0uHZn/JTYNZvVvX/cNP5xu/gJBidQAAAAASUVORK5CYII=",
    "icon_code_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACYUlEQVR42qVUS2sUQRD+qnumewkBJSaGID4uuvPamU3mIogEBCMYL4J79GrwFuIlf0IEvXlSFM+eFAkeBjxocFWyOj7xYk5ZIuIr7Ga2y8POho1mSdYUNPTz66r6qj5gpzY5aQEg7NJEPnqdbWuyxz7no+1hHNtqZO9ca//YW6ysrOXg3A8wARA6Kh629o0Ot+r1bwC4MDR0AAIPJfi5Gt3zPVv5+mMnIXfnUQIwYHEfkm8BMABgJCKAqyDMGNJPAJj8Lm0PHMc2kiRToTcHEoGBubxxzmYKoC9WhosgFFTo3UGSZIhjayeMQwXuWT1RYhU40xufAdAl74WKnFkAUKViUZcDVoE33/22p9e26/q6HLAKvSvdoPC8IR26q6rseZ3QdeCcLkyErCLnfK8iEAB4wHHGhJIPmPlGcym9iji2MTjIAKCUOM6g381X6YfOh43X7xZ4PbtEkPeU77sdLv7xlm1bAjxCzB//vkAtc4aYXwLIUKkIVKvcLh9+T0QFFmJgq9ITAMRarbbMLXOBLOu6Cv1zqFbXUa93iD0JogUAwOKiDSBTZfcopEwMm/n1Wq3aux865JWcWT0esO26fjvsY8MqdFftKF+3cz6oIr+uS95tAEClZ5N1lRsAFfo3deSvDsTOmI78KVVylzs6UfD9g7ocPFWh/2w7/aBN80lIJMgKkfeZgUUyvMREJxpL6XQ7IvcxSTHeaPIhpOmv/L3ZCtjapA8JWgCI0TrFTIpJPAL4WjvkiqRPb2aoiQbS9GfOj+lH2aiTOx26d3VUPLJF+9NuZLNfOe3DKhX5v979AYz1wV/bC2M0AAAAAElFTkSuQmCC",
    "icon_log_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACG0lEQVR42tVUTWsTQBB9b3Zr0m9LLQgaakHQQxERvAmmP0O8K968qMeklx4FP36BveUPCF5axIt323jSpEK9afNhmqS7+zwYq2kTUzwIzrKXnZ03M292H9CzQkEmyUmyUqnkJNmI7SQZ/rWxUJAVi9CH3f2cjblnIcTFECIAcnCI5JxTJnOq1t7vPLqUm3wryUimPmBJjmQsVxsvJ6ayy9+a7VfmzEMpQQDYWz9hE0jhIDuevbLfbp+9nJu6ACCR1JH8P3gqf2pubVVrz0/a6vbHvVvlnXpnY0N+kP/w0IhIc2l758vNpXNzT3Y+N9chlqdnsg/2avsVgl5QmJsdX2o0D9YQZZFRwxL7X5XDIKQkHwkkRYhOXZBzEOdBGMQkQjGha0AiwBMAKwA4vbw48wbAtd/uXB0U+L5avycwjAQm6SHsvavWb1w8P/20sttcd8btyenxh/VaqyLBkwgzsxNLjXprDXBfoehHAh+zBCYqAphPiQs0WEpIAJTkg0kcTsT/ToXAZPQwCSbRCZCEMylpgexRISEAcopeoE4EHKL8cm729ZH2Xw0KLFcat+GU/gTMXr2tyYns9XK1fsc7NxaACACMsX9EdCbFkMlm8t1uJ/Tmw6Nf2gMQIBpb92l84b1/HGM81AdZvzISktHJe2u0O7i7ssLQkwX13zumXfKbm5sA8kOfUj4PsFhMWF1NI0Xlb0S7VCq5Yb7v6pRPWfX9elEAAAAASUVORK5CYII=",
    "icon_log_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACP0lEQVR42t1UzUtUcRQ9577fOE4YFiq46cNVMBMRQbsg/SOeEEEfmyIIsqCEFj0firRJsP6A/NjpqlXgRok2/QEzbd0ERYGJ4qjz3j0tFL8na9Ois733Hu49955LbCNJEqtUKqxWq6rVKiyXY6EphlCrVFiuxkpTOv4lmCSJpWmqwZeTZ3K0vFGen8s9B0EeVSBKRlMoFJY3ss3B8ee3PiWJ7GDnjGNFs7PMB0Ym3xdaWi82NupzZlGQuwsASYqiweBwUKSERii0XMoaG91fLpTOz8Sxk9wnXSiXIQCgeHazXn83ntx5+CejPhqeuEFwolytkv39h/YRdkdEbpH543TyentX9/jyj6/TAD4XT7Q9Xa+vLm7nZq2ltp71+tqoQSag6YJ3iCkZSKchJ+Ek5MAmoNMAOkiYBAchAZs56KTzeGJaJtepsRe3PwK4sifn8tFSTD0gmB1LLHmA8eeT4clr7Z3dr5e+f5s2U62ldPLZxtrqoqBAMCuW2nrW6yujNCxJCscSH4RRdCGHvENUF0ET5KAkWCbHwUP4X6QQIAJGyCQYiMhlktQpqIvAlhRwuLsiYyDs+HMzUp7n4VVy98OB8eeOKhwYfnsTUNMHFGq1WW51rLVQLF0dGJm4ZwwFV55vSUQCu/WRmeXuWQjF3ixrZDv2wiFLxwJAwAYMmDKGMZcTAgGA2A7v7AIyRjKLVgzZ/TRNsyQZsjTd78JDzpmfV1hYGPr9o+jtRdrX59g7SjMkSWJ/+3PjeCZqFvsFQos0dPsdpFgAAAAASUVORK5CYII=",
    "icon_log_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACOUlEQVR42r1Uv0+TURQ9574PqBIqBElcLL+2xhhj4oAxsfwRHYxWN42Jg4s6fu3CaCL+A4Y60cnJhKkaBR1c66KINnEwMRYaKJTve8eB39hSTQxnfO/d+849995DbCMMQ6vk80wDqpRKTGezwhGooMQ0siqQHscJhmFohXxeue8fzjq6p/LRsKIIEtkygBLMKejpXm6uNh49H5t4H0p2mDmzkiuRcW5x4WVX74lz0WpjjmaBIA8PwEBh7xPKE8SmSyTOx431M42R6sgssp7kAemCNLBzkNpcXXtRHLt8729Kvfnp7TU4e/ajPERO8o9+BLtMjDEEn1ucv5pMpZ6sVKtFAB97TiUfbNTqSyACCFH3QN/o5kp9iqJ5+LYN3k0syQB6CDFAD0AwNUEMgBrcEgWegOjVFOBJsGNiwiLA98+MT7wBcHHfmwstpfiycBdi1JkxfACwlvu8cCU5kpquf/talHOVRLLv4UZteUlCQCLq7j81uvGzNkWHX/IKOiY+DIGE4ljSoIQhACbBQ5IZI8Uk2H6HjlmK4dR0vfqfpCAgQAaaATJPcyZJ0un9UsgLJkmegY7QYh9jCj4OiuMTrw+VP9cq8NbS/HWovQEFFWzNIok113vy0o3Fd7ddgC4vxvDYHt09eNLM+8gSiUy03oy2l4Bos9Kkw32CMy6wxz6OSewM/8EdMEAwJzpXp3Dn1eRkFEpW2LOGFlEAQikol8tH+kQmk0EhT48COntxKNm/em52dta1u/sNKlQqFzYfQw4AAAAASUVORK5CYII=",
    "icon_log_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABy0lEQVR42tWUP2sUURTFf+fObLKlEgUb/6TSTP4ggp0Qv0QKsVcECxv1G6QU1C8gpkxlJaRbsbGVkG1Tp1ERRGdn7rHZTTbrLlksBA8MA2/uPfe9M+8cOEGwtVUAAYzes5+T2n8LDae6W1WX3dFr7KvYIDSjx4Ct+JbO583n/qchR04SF0C7sL7ynog10ntAiZzHNZYmegYKbdi+VF9fvcbubg4HHqMcLUhccZvv6v3+43mO2q2qexR6w9GRJklHxKONtMjZXbux6e7iS9eDHdL96JRPc9AcIpXYjTrlMpnbbesI2bMGl2PKhaREarGSxBK14byCJUwQJMZAjUiwziaWGyfnfu33PwK3xmpuTmtcXF15RKiZY8cqFXztblR33Fl45brekXSgiGfZtofgEtREWSy7abZT8SXI8mziPy+VIFsrliRfxArktDERDenZF/K/l8K2QxDIgVygtIkLp6XwUKgssTyPFCZV/tw/+DBx/L2pBlmr7lunbTxJrKEUP1To9uJ69YCgg92OWXjMRwpaGhfcJWnGaqZaWi3Fk4J8S/CCtEDT/7lthFHxPcmH9HrNKMgmQ+g0NjfLuXKx18vJRJuFvwntYtaH34CR6K3c1CSNAAAAAElFTkSuQmCC",
    "icon_play_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABIUlEQVR42u2TTUrDcBDF3+SfptEutLsupUvBja4FQfACXsGtNxCaK3gBDxDcdC+4F8GN+BGspfhVLViIrck/MXluLFSh1oS40recGX4zzLwB/jVNJIWk+tUGrltAA5IGAJzdDZZbT8HWKO66VKNcXrACAK8z2HiOyOtHfXhx+7I+nicp0zgTJ0hSxr6PRJmlNatkHVx19b537y+KSCIizA0WgYhAvQ6HsdYR7bK1qQzrqNUN984fgoWP40pm8KcaMtU6gj1TrojIkvGWzAGA4zgTweZ3xDRFYpqmmq3Y0GF8qgO9U6/ZzfGTZN+xwKhWoZQybsIw3D7ueSv1mt0kKY1Gw8htt8uOv9ruBbsn7f78V8cU+SQKP7BYJiCLBP5NvQOoZJLuGZ4smAAAAABJRU5ErkJggg==",
    "icon_play_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABQklEQVR42u2TsUoDQRCG/9lJQkwQGx/A2mCjL5B3kL3GIAi2omAsgpKLEIxFULQVtBCCLFjkAXwBawlYii9gIcld9vbG4oiFYryD2PmVs/DPt7szwD+/I2SM4T/MF9J6Bg1831cAsNe+XT3o3G1P6lobnpylIfe1MKhUKDHFYrFcuqqf9jZi59pnh94DABhj2PN0DJBkCp5AsbPBaOiU4iqA6v5J7x7imp7nDdIY/3g1UYqIiG0Y2shayeXz60T8WO/0rnc7N0siQhChzMGfDSAKkDiKxsgVCmWAVpTlBQDwWy3K/BTJQMSOmTlfKCKy46fIBkfdRq0PAOfNzaRvdmNRc6V5JlKvdhzuvATPa91GrS8ilGY6vhkva51YKBWOhu+XNgj9i+OtNwDQxjARuWmmmdDJBtLMlk4bwzLl5/9JxQewRH2bO8S/rQAAAABJRU5ErkJggg==",
    "icon_play_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABN0lEQVR42u2TsUoDQRCG/9ldSWIgUbCLhb3YKMFKyDvIVRbZwtY3EC+FL2AtaGxPLPIAYqciURtJJ4lIJJWFeCSX29ux0MQgqHcYu3zlzPLPzM4/wIRfYSaHWf5vAc/7ewGXXQEAunW+rDs3m4O443lykIuD+hpoYJEAwJKYm87n9vXT9QZbs3s0v3oKAA6zPAYsiDiR8BBrwv7LaySUKrFBSbfrJxSanUOiRpyOvx3NEhGIZOj7YRT0WaZS66zUlW7XD8rNiwUwE5gpsfAnJMCwURBAZdJZCLEUMeUBAJUKJf8KAGw5EkrJqWwGphfcmV53u1oo1kafJO6YIhLp2ZwUUj6abrDlP9+vVAvFGpjJdeO7Y8Ru/G63h8s13bndKzfPZoaWY2+8B/NxgTRGQU/+tPkJsXgDhz17SZ7a3xYAAAAASUVORK5CYII=",
    "icon_play_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABBUlEQVR42u2SMU7DQBBF3+zGdkFBwwHogI1MLE6AxBGQb8AxkNJTUoLEBUxDj0RPZwklB+ACtLG9OxRZgaWgyIlAFPDL1ej9v/MH/jVAQlnanzWAbzCYYgCS/PAkK8YXH+/L9GYoZnVwVgqAMXZPrL1NC/eU5UdnVJUHQjSQzcGfarXzXjCnGPOYTdx9WjgXDXR7sKogYvG+RVURcy7Kc3o8vssmB/sxtWyTOFYnBtWAKojZQchDN9rtFfulRmuhqh4Ri7UQwoviL5t6/tCf2BysaiRJbOjaVwn+atFyw2ze9FYQ1mVaBTun8Y8L7brrhmRKXb8tTw5LxaDyhmngif0i8E/qHcD9UifCVQz0AAAAAElFTkSuQmCC",
    "icon_stop_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABJ0lEQVR42t1UwU7CQBScabdFQeRu/AAPxsSDf8LvePA/jL+y/QFvJlxJREviBUuxQro7HgQDpUnFcDBM8i67+yYzsy8POAhICiWZurJWBgD/Qst9iGNFKUnqaZj1e93O5WxW+J83AXQUxyzmn+OL8+49AA8AJNVoHwAGw6z/VkjpVBrnm/X6LmVeGjxP79Z76mCq6mnCa+fgJ5N8DiHa9MfSqxNBummKwmydeM2/jSMiuXVPImTAook4aMq9PrbavkbivaCOWL+ZyZ0zDsgIgANRrsZv/fOWWUU7EzvvRu02wsXiJAwrw+QcTO8UmGYcAUCSJGwkJukk8RF4eBnlZ8et1tVHvvCiVnEpjmOkY5eWKm8lEYD7H0vIWmuWi2irrJVZqj0wfAFazLV5VQ5yTQAAAABJRU5ErkJggg==",
    "icon_stop_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABWElEQVR42t2Uv04CQRDGv+/uFgKniY2NPoAJGBML3wR4BVseQANnYm1PLKiPl+AlzsKaRKMxNoa/t/tZgEbgAhJJjH7VZnZnduY3swv8NTHLWI1jv5TsM9uliyiKLABt5bIfBZFEkqpftSsmXzhOx0MnkgBASb7J006Gj72j4m2nVnUz98zMg49FHMc+SVu/blfCcK/jrEVgducOyzmEO/s4vH85ANiI49iv1Wp2ZeBkxpTyTp2cG/TfRiDMQoEpBAOnMwDorEARLBqcNILggTAE5/Y1heeDHKxj7C1BnzFdLXkbB96WljOW1s6ntH6GlxiLngFgAaaSCFJfm6cpLrNB4O4sG9szubzvbOqT8wU554JCIcR40O8BwFOS8DsPhJJw3moFxefCRS4wJ5N04qTPRsk3OUj2QcPc5U1UfRUAgvr9T6jRaAR35XJmJqUkYdRs2nn2/0HvVKaKZbRu3p0AAAAASUVORK5CYII=",
    "icon_stop_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABUUlEQVR42tWUTUoDQRCFv5ruGeMPIom6EFy4DSK4EHHl5A66zdJTKF5ETzCHcFwIbjyCkIWguAkENcxkusuFCSRmMBH/sJZV3a/ee1Xd8N9CypKHqqYOAulYLU3hstFwgH5Ls6+BqAoi2ry9OjCLC5v+ueu1f0ZBw0okxUv+0N3YPUvAg4CUM7fD8hMR12xdH1SWq4kvCuxSNNJanWe+VsW3rtfY2Ds9VDUJ4j4ErpP2mcm2OuezdicDwlF9WqAaorozyQo7ntIMCIBQ5H1dQDAEQXcScFBi+sThidfg08DfFWWMp9lP/bzHQgg4hGKwfkO1AkDk3VCnAVa4s3OzJsx7JjCjgnzhbLS0SN55ugN4TFOZ5oEIqhzd3NiXWu84rMxsuSz3OhhUgJooQp2/t9o7OV/fa7/dEv37T2j/4sKuxnEJk4THdEUu49j9OtMfj1coin2ciTFP0QAAAABJRU5ErkJggg==",
    "icon_stop_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABEElEQVR42tWUUU7DMAyGPzvJjrAHbsBEkdDE8y6x3QbERbjBTrEjIKRygUlDfeEN1K6NeaCTtipQOoYEfooc+4v9JzH8N5Okd7FwFIV8mrVaNYCd5rAfQgSwUTaZm8qFmMW9GFNVMYvP5UN+D8SdPwX2B+0vl80om8w1uGU63BAXCNn52fbx6W6X8zW41dSEK4xodV0CoRNf4ySoyHWfFD6hTQkoEBA53DcDwSG89YH1qMuzZF4v+CSmyXr4Rs1DNTYIGA1QYyYdSN3qHIaDI2uCOnAO6cht5sV74rZa77+kvg/ysZ5Ofaheb9TpJU2MiGjbiiFgsKlqbsnzlwHS/fYQms0843G6kqKQY4fQ37Z37/xgAQaRG1kAAAAASUVORK5CYII=",
    "icon_clock_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAC50lEQVR42p1Uz2sUZxh+3plvF9MImthaKEiUSqU2CEEP9VLtpbeeJNKD/gEeeuhfMDdLL4UKPYrHwkQRPAhCYRAxWlg1jUlm3c3+msmmm43dzc7sZncm2Xk8JBOGNTHqc3u/eb/n/d7neecF9gBJnaQyTeokNZLKsixFUvAxICn7XSap7cejkoFhGJqIRACQ/697MaVrk0HY/xZgWin9BaL+vS+/GL4tIhHJndx3wjAMDQCsTPXT8mpwv9Ymc9XOK9tt/7ngeH+8cjvPltbIYr07/3Tu9en3erlhGBpJbbayNuL8H5TcRljM18LzADDveN/ll9bPA8BCofVVud6zqs0gnC00zuxLHn/Muv4DpxFUrBfNw7Hetuv/Y7v+YpKgvBo8KK70Ko7Dob080UjqIhLlHO/CyOjBH1ZXupe+nxhZy1T5iYhQIM8FmrdVh+mtl1cmARxrs31NRAhA3808AYC+yJVmo5M7+/XhjEnqZ4Fwu580I0Yiwrk5gmRKRLyFSuu2iHYVwO8A3jJRiw8F2gTBJyRlcrvYlhxQ6QP6EcuiGh+XUEQ2SIrSlQXgpGVR7TYdO7pFYBrARhxPTU2RpKCPW+mUGh77ZmPJaWz+nC13T4gAJDchb0uQNE4BgO16f2UdPxP/dbF5APB4xj+aW+5er/kRbaf9NwAslL2bWbedBSi7ToZl7RBfqrbIZ/ONsWRBI3HJLjWP28XWKZBSqHU92/V/S+buMsfUTJN6fnndLq32Hia7sSyqTIapUql0ID5fXF6/Uaz3ujOL/lGSYhh7zHLcyr/F1qnqWhg6jfD+85z32WDe9LQzVKr3brQ2yZeF1o8AYG7LNghJkotINJNrToweGb4TRXIsCIK70SYfQWeoQT+nUmpSV0y3O8FP42OH7pkm9cuXpf8+m00DANOcHirUer8UVoKn2aVOK+u2O/la92WxHvz6ZNb/fCuH+oeuTW0wHjTng0kHdrJKEsQF4i24H94ACrzx1DUlg2MAAAAASUVORK5CYII=",
    "icon_clock_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADS0lEQVR42pVUXWgcVRT+zr2z406XxNY0aMVG+pKuiyhpKxQRmr4IfRFBZhU0agVDU4m6jSKY1rvXqqHFtCZVcGlRsrVQZyPaIkJB6EAfFCytIF2lqIi0hWah5sfdpDs79/gw2bo2ycaex8M33z3zne98hCXK9TyZutBOxWKJUymXAV8APrTWIQDGrRYzEzNTM4xSSizHQzd/oLU2ADAwdLSbyHJNGGxmJltKeZ5NeHJ4sGf8ZmxT4jqwd9f7q29vvydv3WZvm6uULzKH3wJUI9AjdtzZEIa14szUpJsb6is2IxeNv9Y3dGzVyrs6fhBSJoO52YcP7u5Zz8DnLK3jB/c8uzEIKusJNLHqjvYfX1aHH9BaG6VYLDmxUiy0JpN5J3/KsuPJicuXHxwbyUwCoFf35r8nQltr8FtnfbrX9x0/ZdgkTcxKHtjlzgEAEf1nocJ1Pak1mcy7Y1ucRMujlfK1J8ZGMpO9KrcCABNwjoFpnc2yUp4NAFcu/ewSYy1VZvuIiLNZXy6QIpVqj3Q2eGa2PHPxI73jrOt6cg06q/MYG8wG8xPlcmdjxw7p6VpQHWdQTwTpXqCzdaNJ1AXgO4AplfLpX63YkrFYm1LK0jo9/xgTy6OnyfC2qE+1RZc3718bjKBu/WKxxABTCPOpkLFE2Uleem2/1z+wN78OIAhwjQG5lN1EdFEAgAtM3AUiLhZLXCikQwAY2bPdn/67dL8JzScxaY2G4MMAmA1vJqI/tdbhYs640SAy4/F4YuPOwQ/vLRTSoVLKAoiVUuJjvXPiwODTb1amp9Yxi5cAkJQxF+AT0Xn7C4gtrbfWlFKi2Jn4quPX2V9WtLTlAWzRWteUOm0BPnpzObnmii213v4HAAy899koCRET12k4Mk52seVFVUinw1fePvK44zg/vbHf+6YSzDynB7eWGrBBJjPsWHfevc9JtPb/de3qY4f0CxOuF5c6rcNlT7p/95Eup6X1CwOz1gTVLw3zGQJXAbFJSOkKIe1qde6pkbeeP+m6nqzvYpkQii7QdTNOx4aHdhDRk2EtuA+AJYX8nQR9fX2q/MHo0ItXm5H+r0hUSolI64asdj15S7HZEMqksr5stF30YLcAfNMsLuv1DypakAnm3M3KAAAAAElFTkSuQmCC",
    "icon_clock_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADPUlEQVR42p2Ub29URRTGnzMzu9utYBVsItG6VDFroSG2BS2EZLsJ0WhiiDG3IHblXyQS4xfwzXQ/AAnpS0loSiCpd2sIjTGSaO5KTSuwVsS2IQ2htCKVVmhpU9je3Znji3ZrG7Yt4byamcz8Zuac5zzAMuGwKzWzclxXamah2VMxz1NgJjxVMNNqhzWzWA2jlhzQWiSJLAAc+OtKg1DKMb5fD+agCKjfyXJna8X2jiSR1cwLe4sFLaIKJJP240znC6GXKk4HSkve8x9MD7K1PzLbPAm5K7CmtNb4/sDM6ISTqt09sBJcFF6qm4H9w13PhyMbrwgl38hOT+1se+WtKKz5BpDtpyNv1/mTD6NENPZs5MWrn16/uLXw8lVzduDWpQuHx/4Y3uOde66Q78RQz6XEUM8NzXoBcOifqxcO3vlt2BnpDi9XE+GwK5NENjFyORZaV/bOw3v3Pzof/3DyaCZTCiImol4haCqJZna4LwgAo71/OgRUlBg6BiLWSMvHwJvhzN1mTFP2/uRge1U847ArN9RN+/MyCVpjLYgY/cBRzgR+eD8xlc/OdoCRmNvTYIvleH6RagDuATNtRjn9rz4oVRJaH/M8laqu9r+mbTkwE0nyiLAp5nmqWAHFIv0GmSlXmA6kxhnMZPNoFYHAM5XRstuH7177sunWr5UgAjHyAMnl6iYW4IL6AdSAiAcwzqnGRgMAZ1/fkZ79e7SarTklQ6qFmE8CYJPnehBGfo7HTTFlCKTT8wPuCJWtqdvf/1MkRY0mxp4CEWvW4syb7461vbz9q6mJB5WWzRcAkywJOiA+D4CX/HxJg2gtnC1bKFy/sU8G1FjrhtrYnAw9lU4D0bVraXb9tGyrjGcB4ODtyy0k1We5mUeRM6/tHEdzMyGZtEV0PKfRT27+Ej1yr88/Mn7te2fwYvljxtTdHT50p7flmD/ETYNdHxTMasWWLrTnvv50TWn5um/Zmgoz659jY7oIwmeJbVIFHFIy6M882nf21R2djuvKQi2W94pF8Hr3eLhqV8PnDNprc7kqMCtS6iYJ+i7778SJ9q27764EfSJLLHjxkpS4rnxqT9bsqcUAzVpo9pTWWjwJ4j/FsZUn67uQGAAAAABJRU5ErkJggg==",
    "icon_clock_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACnElEQVR42p2US2sTYRSGn/PN5Ju2Fi/ULoSWKkhi2jRpjIsiwrgSXLiSoAtdCor4B9z4F6RbQcGVQkUUEQRBgwsRrfYaaSmFETfWLkSqbSaZOS4yrcVeDD0wDPNx5pk5l/d12C7KZYfubocgEEDwfYfDhw1BoOwyJLl2CtMK5N8XYgCvMHBa0bIowygWwycVnobj1dF/c/8Hbiam0we99tR9jDlLI5pT0Zei0kA4hWOOE2tV67VyWJ2v7gQ3G+/7BgcP2A77XoVjUteTtalqxigPReMHtclqSaNGRkQWxbaNp3LpPBBza+e2GAA72P/CG8oF9PXtX6vIG8y+s/ns/Ma+2qHcC1sYCBjuad9uJgZwgLgtl/Ml5ZyJGvXzBMEPSoc6AFXko6j8BJT+fgsQLq+WBXrt8t5rgOL7zmaw7wtAbOJL1KO5xvTsB8ChMx2u/SBoDDTXrFRKMT//k1hHRfQyAJVKvBmcHApaVNW3yc5uLM0VMV34vku1GjI2VgcEkVfAUXzf3WqAGxtvMVJff6pUFBCJ5Z467LE/vn/1irkbXj59BADVBoiz/dB83zTzmBHVIqAJNAKozcy8dqOVnKB3QUYU904zPR5G9AuVSrSVYP4eiBnFdUtt2WwfECUlKmB+TS4s1iY+3+R3eASNrgMi4pRBniTDM9sJxADi5funEVmsTcz4AAkclpeFpSWHIFgFsIXsiGCu1HSlj8mF7wlnC6HcWtvjTMYbyoVeceB559DR7k15wz3ttjAw0lYqqM1nzjXNCqclSaey2aJ45pEovcT6GOENQqjKCUHKCFbjxsVwavZpooGodRPq6Wm3XXuvCnIB1SyqLkYWQJ65kdz+NT39bSdoq5Zo1nu97tU4u/fkJszZ4gOmFcAf4Zv4qmzRuBMAAAAASUVORK5CYII=",
    "icon_check_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABR0lEQVR42uWTy07CUBCG55zCixh4D+ML+BQm6tr9eR04JiYuXHfpprCwqbaUS1tSjYBaWmipSn4X0IgGrFwWJs5ykvOdb2byE/21khKKlFB2ChUCfOemwMxSt6N9s5sczHtsK6iqokBEVG8Oy95TOjG7oxdN04pbgVVVLRAR1eyg5PTTTj8BrO7oiIgYkLMaAGzZ7xm0bvTKTj/tPL8Beis8mb/h6+yRrYS+AnoryKCFPEvlzouu7If4AgDPzLND1eyg5Ay+QjVNK+bZcQCK6UWX7wAa/rgixKxHRHS9YGp0wuNfQRf3CoBZ/riSAmjeJ1Uiohs32HMHa4y/Ci4A3vDH1RTArRudW35sDKdrjL80TQAXQnApoVh+LFMAvRjQW+HpxtDPqAqeRbb9ODkz2uHhYtq2jSz7ftxNOOwHuEJEYIxN6V/UB9LDJbOPhXhqAAAAAElFTkSuQmCC",
    "icon_check_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABzklEQVR42tWUTWsTURSG3zMfzHSSWIk1GN0EaUD9FdY/oAvnFsSVwoRGYorUjUTOXApFN4J2EZNSpCJUZiALu5FKydIfILgoils1DUnd2GRGrgtpKdU2ViLoWd/78Lwv9x7gXxvXDXTXDfShQplZG7ppEPywLPOT89OzTy8AgFKK9p4zDmlqCCHim5Vq3nKcl1HU++p5tQyA+I/BzGxIKeMiL4xbTmrVtCwr6m+V6vVCnM16BEAdcF0RAPoVFAAKlWr+9v3nH+4+WlFlf3Hq8H3v6uwn6MMVVdqBNvdNbCilSIShdmp964VGei/VX7/sAwpKURiGmhAiLvLCeMJJrdp2ItftfC7O+9ernlczpZyI9gPrgK+1Mm/pSDtyj2VOXur2zDOv1xqNVqulCSG+FSrVfCo5+soeSeQ2uxtT8/61x55XM+v1QnRQaNr9VG7NPVtOj52Y7LQ/BQ/uXJ2c5sXTppNcs21nx5S5aUg5EQ9q0yAitd0p999d6bSJjqYzojy7pBHp50acZK7T/vhb8fdUAUBKMKABwPs32YY1unk2PZZ1iXD8S3fjxjZ0UPyBX5WZtZl7yzMluXQRANxgODuB/uZeIOamMSzT/2O+A6tBwZMMLQByAAAAAElFTkSuQmCC",
    "icon_check_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABqUlEQVR42tWUuUsDQRjF3+zOEhQ0iiBYBIwYC21TijG2FlYrJCbxKOJFOvvBv0K0VtAVBAtFbMYjSMRFLLTwzOLikdKDBEzgs4jBWxJJoQPTzfx475v3BvhrSzcMVTcMtaxQIYRSfqVEKgD0nW53DtiJLgAgIvbxHC8F6pOSLzKWCxxteBzO6rVsOpOJmmY9gNyvwT4p+abfnwsdymatrmadV1Y4sul0bMbrzTXkFdP3t4kYvrDlk5IDQOBo3TOYOkiOZM4pdBIfBQBBVMK838BfoRueodtPUP4Dg5hOpEasxEq/vbckSCj0olynfJxCh7J5MHWQHM6cU+hkaxQAoqap/RwdIkUnQw0nE8sxSlHkcndeCKEUXj+w/2o/fBYfyUOnteJsv+zI5e58jG6o395bAIDg8XbTUKoE++9SwRgVZup2rQYtu5tVuVy94YsdhXHe6qh1Nj5YV2OzLe1TUdPUJhnLFgcGAMao0KZ0mxUkIuZ0u/WnxzvcW/b4XEvHVNSc1ma83uxvu6oUKjtwvT8RPo335NtWjj/hQ45Ly2kRcEGSl0fpf1nPF9Xi3RVzxdkAAAAASUVORK5CYII=",
    "icon_check_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABJElEQVR42uWUQU7DMBBFv5PG43MgKvCkdpJGZRvEBViVGyBB1+w5BkegIITEgmN0w4Zlj8CW0IVZxEEpAkJokJAYybJkS8/zv2cG+IMR+tVrBP3nOZ2GAEDxzj5ZPvCnYjNoUQwAQGo9pHT0LA0/Ic+jzcAeSszbMo2XamwdGT720FZrxIevNzKVabxUeeLI6lMAwHk3v8XnUOso9lB/9xUkJMP3ZPnWy6oyrz+qlt/MtPK2tXRCsvpO7WWOEp4DCGromvyRPvkutOmrkAnP1SRzZPkKAMgMt7rKf+/l206WLwXJI1eWNwBYRJLd6mVWPjxeIM8jLBarn3STt4Wv1SRzNLaOzO6si/y2Vg1kGp9Jow+rbutnJojfnAsCRTGoK+N/xCtswEMamAuY3gAAAABJRU5ErkJggg==",
    "icon_chevron_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABLklEQVR42tWUTU7CUBSFz33gz9AVOHbAGkzHbqqrcECMGygDxo5KiHFEojEmSEIptCZIKGigadoaexyUkvoz0D4mngV8Ofd79z7gh5AUkoJ/E5JKt7n6AqwBwOApbA+n0ZWIEICqAlffy1KYZZeHB+rUmUZNEXnvdDo1beeFhrvhuuEv08SZRU0AsG3WteG9Xm8vhy8a/jLZwknqN7dt1gu4t4jfRrP4ojSRLtyuA8C9uzrxFmnQ98Pzsq6/PN6nGIaRAcDj9HWSZVwL5BgAWi2NxpaVr559+3I0CRLXC5LuA7lPUlX2TOZ+N1DHncfXpplr0YFKAfWCdAvdXKGqBDVNKtOkGvjh2fMqHY3nSdey8hWrDC2fdN9ft8fz+KY0vtrpJ6Tl9De+dwrUhX4AIZDq92ZaPxAAAAAASUVORK5CYII=",
    "icon_chevron_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABh0lEQVR42tWUv0tCURTHv+e9Z/QTnBoMGmoJ62/Iiob+Ad/q1hQpmK33PRw0G1wKkoooSPI+olGa0iUokCajNSoiiAajodJ7Giwysl/q0oE73MPlc8/9nu89QP2g1/VPQgihAQAzE8ANVa7Vbvx+qQNAyTW4F45t7xMRS+lojcjyAez1FhnMpBSt64ZrNBxLp0zTrAgh9EYr/yTDrFgbmV+Uj+F4OvWaN5qGT0+nXLXwuVgVLqXUm3aLEAfGGzySyDzPxdOrNS9qWhYDAGbExlAkkbkNRbeWq3nW/tS8z2EpALgp3Z2D+R6EfgA4HXZ+rPjLA36/1B3HrARF0t3W5Tkh4KLjgSaBYtm2LAYRfwc2vpLAts1yIJh0t3V6ClDq6ih7NpHP22Uw00/QumBmJiIqB4JJd2+fpwBW18fZlbF8LlcRFjSbSP2mP1TPwyV9YKq9u2fp+enp8rywO+44UglhkW3bqiEXvH3pUHRzL7Kwc+jz+YzaC1swhN7tVB1ELY/WQ5se9C+nA56DUQGWQQAAAABJRU5ErkJggg==",
    "icon_chevron_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABYklEQVR42tWUvU4CQRSFz93Fn8JEtLQwlsb4DC52dBRmOgLLmvga476DFsT4AmxBbTXEiD8JBGiIiUowIlE0NhqVKHstcJOFaMCFxtNNJvebM+feGeAnMQgMwr+RZNYAgJkJzIGca/6F4IwOALX6WdZsFA6IiAWgBYH3gFcgGMxEzPv61OSa2SymHaKOkcvpQZ37YpAaAMQv86ubD5W22SymAcBQKjQyfKtQmACAeFX1wAXz6M4NpUIe3GpVPlLN4p6vseOBJ8/zy1ar8pion+76p2bo5vUrEom4APD6dHsNl5/BWASAquMMdBz6bUNkMrpN1EmWVFhfmC8BfPO2NLMhmTUbcINFwN0IYqVs2GqVr1J35SNDyq6JoM3j78KY6oMykzeKw6jndCm7hTUzGp2em935fG83Xg4v1h0hXIltsskOFoH3pBO1k2zqvnzsXX+YKfjTJzRSpgMCHzN0DB/9F9hNsTNJr2gPAAAAAElFTkSuQmCC",
    "icon_chevron_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABHklEQVR42tWUsUrDUBSGv9Pamw4RozibTdo0JoE+QKQ4Obj1EXyOPoWD+BSOjn2AaoWaXaTo4CAISlKT69AsSiSNpoM/nOnCd39+/nOgWJLP/1GjbudNAMPrXirPuQJgOGzWAW8Aog6cEyNw35XXOwcgDDfqgtPyOq4RuHG98H6/VQivJZalwxzeWyjfuQBgNGrUBlfufscI3GflOWffWlNaq2KNxxlA8vJ2r9GvotnLIyl1LCXVS/Ftqy3mTQYPSaKPiKIPQOdT0fEyghTftpSYE43Mk63dAVGUrAL9ybEAGtu21LY5EeQxns4OgTR/y6qs7tcFcbvH7Z3NazTzeDoLq0KLwAJkInKqM/2U3N4NfgNd9cO1nE9ZB/BP0E8HLFGOyXWhIwAAAABJRU5ErkJggg==",
    "icon_dot_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABHElEQVR42u2TPU7DQBCFZ8asiZEQJRKiRoKC41ByDyREjgFnwLegoHJvYzCWnJifRCksO5FjvPsoCFJAimJHLvOqLWZn5n0zQ7RVUwFgANx1Umv53WmBOI57/hj7bf/JCuvieZ4K32Y3xjkKVD0PXz/L2yjCwcZofu0/DYvrTAMv7yXCdIZMA0GSu4sYWZeH/3fLzEhT7BVm+qxs+7CqKhBBmMUIi3yBT8+OeyEAYWbTGAUR0WA62SGiXWPMojsWYwyziOiqdoiIXNfljVAEw+Iu04Cf5NpP8npSAsGgeLz/2Q5pPTwiMgDE0fXVeFS6tq2MspWVF/WDBevygll3sm7RqDyJPubny3Po4uL+OOr31yNoU0CaMN1qpb4BB9K8S7gaP2YAAAAASUVORK5CYII=",
    "icon_dot_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABT0lEQVR42u1TsUqCYRQ9536S6Z+GQxRBBA1RS8/gS9gQhNQQzlFYLV//EtXQ0hQUbQW/DdIbGEEvUA21JxFBOZn6f7fBSRFTcqsz3XvhnnvO5V7gH71DCVUOlDITBKYlHuSArD0f3jwoJvrt66SA1lqWy5PGm45vGzGrqholpWhotvbzmQoAkNRuxNLBvvi+77ypWD6RTPmqOq3qJuIjyVytXj0lqbu7YF+KVZUkde3kOu69fTwbExlvhHUFKAQcRQQI5492sk/Wqvg+Xc+KASD68hmBIqqqACAEBOoopNQajAHA42OBPa+CpGaCwBz7yxUSV15i1DSduNBLpEwYhnevc8P31lopFBbDbsSmvfAQBM2BQ2O31drXjIjMiZiIc40bB7dyllt6T6fTLJVK+qtzW9+7nN04vFj44ZL6+zhrbcuq2vNfwVorAyX8e/gG16l73MsjXcMAAAAASUVORK5CYII=",
    "icon_dot_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABR0lEQVR42u1TPUtCYRR+znnzK2gIUtuCAqFFiIb6I7pVYBD9g3J6829IW7R4G/oHQUsEuUVBDUEUBdJiSVfvve/T4BBiiKajz3SWc87zcQ4wxdAgBaRMdGaBNL91zUx0wc7TRbLUuJ8bta+fASEWlLd61bQza2UxWgKQAPQ87rvD6vJ6s9spHDRY++SjphUR52fyB6lsugJyiZFbTKXn9781OIYI7V+EBjImBSLce72Z9YPw0cRj2agTEIBCxImousCtnqxsPFhSKyJuaMYA0GqFMwASdA4gFYDCOREVZcgUANx5ngxvhQgLrJnT3GaT4FkyvWDYVRKlMgvGhcFVO/d8a0n1isVoJI9rKDhLq5GEZb/x4Zl4zGksZjqfX5dOue1JMQKOxj+3rZfr3O57Pd+Tw7gfZ2l7FFlrdWIPYkm13QCn+B9+AO5TjFU83nuqAAAAAElFTkSuQmCC",
    "icon_dot_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAABE0lEQVR42u2SvUoDURCFv5m9m1XR1p9qwcLEIAHZZ9kH0CpvoFbB9/ARLHwBC0WwsgmSQoNvYJEUCWSzOxYuEjSu2bidHrhwGeaeOWfugX+UgOSnQsSx9+le4YAwXKFe31jG5nzrUeTVkvEZyDEQIFxN3PiUh5dh3mdFxDrHvgJZbTo6Ud8/FyEUbFudawdJcAEYnY6UVSyAEUVrQTJ6RnQLM8sFZIAabn/S7T7N1BZUDDAYOJBgpkcBQUQtTVcL1vgtsRHHHv3+0LBLce49FWapOOdh2X3SbD7m79IiYu9LpdcD0PXNnbtplu4CDVQdZrd4HKXXN68fK/sNaq3Gnn940PohSaWjqAv9yZLQqgn/GN4AaTlHj6kLT2YAAAAASUVORK5CYII=",
    "icon_sun_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACrElEQVR42o1UO0wUYRD+Zh93p2BjsBBCoyJWFlbGxNLe0ppYGkwslIcJxBgTYzSxszZUxFBIQSzMJhZKIrG6u73bQw723wVUEO/2Rw7v8Vlwaw48OKbaf3bmm9c3A7QISTn47QaVwcxiaeCw/4eJ1foQEZIUESEAA0BdWH1pJM0uANcBCADGtkcBG60Ph7Ri8H/BIJYAZw9mStI6EpikkJRikane8LfvhXpERJjJZEySJsF5gUw5Dq1CoWCLCPN+dMcLt1eKRaZi/7boExM0SJqu0mOlGukqPXZYJllVHi1VSVfp59OkSdJoZ7dvGCLCvNKjBNWl/lNThXDnthgyBDAlIm8+zK29uHaj56ZpmBcv9J581DKP/6VZiknSTKfTiVi/uLbzei0ic4GeySk95W9Wd5Z/VD7FZS8s0I79OjEkDmS6gR5aj8hCqK/E+i/e6pnit51y1o9ekTQ7Ai0FpcF8sD2ntuqzORU9BoCcH33OrEQzAOB5XrJYZAoAMsv6vutrDQCuiibVVn02H2zPLQWlwf9YUbcTdQJdlmn0Eag3CZ0CGQGAbQ/E9BJDpCxCG4CAUrMso49AV91O1I/bivHljd0/Cwthz77q1iuFnNJvHcexjgMk09N7tPE8Lxnri98r82qrupFV5VF3ORr2f9Yy/ubuWtr/dXqvRUySNJq+0pFu2ZXyA0tEZf1g9vKFc08b5C2ykbDtxLvN7+V7Xd32VTHk/GB/95Mj6dZKOVdFw3sLEk0eZusGerxUI/NKj5E0JybaL0gMKh99/0Q+0KEXRs8AIJ1OJxzHsVwVTbp++SFJ0/OYBAAv1CP5YHu140q3BLFaglnNDN+7Kvra1BsxiNPhCB08m7W4byT3ziNZJWS1zWmtHRv4wDAaAECx7zYqu43YpM3dbit/AR8hAkJtkHSbAAAAAElFTkSuQmCC",
    "icon_sun_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADPElEQVR42rVUTWwbVRD+5u2ud0saR9kUBES9tJBIybGXqhKHSr1wQ0Vr9WJCEYJDSV1bbZooP+vnOg0VamyTU5EgxC5B8iJxQELigDhSCQnBwYamFAncUkDUJE4T27G9w2GdHxfH4sKc3uzOzzcz3wzQIkw7L/beoVhm8Hzsg+f3fnvctp2orSoxAALAgYAjADQEcYpJ7QLwQjQaJQC8x3ZfEXsV2/5K9YAxWdZucgKeebySpu3+gZuGZNuLxrqv8GtkNjNORJzL5ZRsNqsAuAWmm7Ztq8WiqRERh+Ppt0pa4RfbXjQAUGuLmvV42W2RHx6m/tvVy/5ec7b0d3EyOR282g5JOJ6e6O7pu1paezh/f8AYG8rlWErptg28OwzicDw9AXILiclXb0bimdeJlNdAriGIPvnzx5V5c+DoS0LQwPWJYGzbpx0AAjNZjiMsALkcFCkDWwAQmfsorfuMYLmy8Skxb2o+42Vm97t3xs6cABG/ceOGdqq313UAOJblgloT/Ks3VjarHF4pj+hPdL9f3tw4lpwKfgsAoxOpJ3X/U3frja3lEwMHzgUCgUan4VEolhlUBJKarte3KpXvE9OvTIWvpL9h5kJyZuT06GhKN00/SXm2ckEujkGImeT0yMHwlaWozzhwrFatqg0XF1IzwdstrBAqNwDuEkLpZ0YTBRtgdx0ATNNPOzRTRAkEzauU6kJR+gHu8mLsO7yWVowrmm6v/XHv2ffmL/61/e/i3PKdRr32g7/+82kpZb1jK8BMVsARQ0MWF4vvagsLoSoAXHr741tCUZ6rlCvXIRobutb1JgCztonhhAwUR1Of62bxxVo+75CT7Tg8jzqh2IeXhUKFtdXfP+vrO3zNZZxhl32KqnyxUXoU0QztOEEc9XjeiW7N/jmOI75eqZzr7jFT66sPZWJ6JNrOIRJfmjzYcyheWi1O3h/Ur+27IMxMBCA87xgoV34CaDkxFbxk21kfkHNL6pEpgOr3Bo25px88UBdCoWpkNjMO8PnurcYRKc9WmRlEHY7S7mFhsm1b9VZ46ctwfOnu9ur/5yO0V5HyZN1zJM7nh7mZo8ag33ZK9JCRlCc7sgL/16H/B6/CiSiWXctRAAAAAElFTkSuQmCC",
    "icon_sun_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADK0lEQVR42o1UW2hUVxRd+557J/OyYMDWV3WiJkrtRyHSxvRDBv/6JZYjfpg7IRQl+KRgjVZ6TT9a+mGp9Fsl4wu8gh9CfYAM+uHMpCEoNYoZzZk4PsDUqNE8JjNzth/pVSdmpu6vc9l7r7PPWvsu4N1gpunntoHu5a13k/WV8pXCKPsiYq9BwjUAoEilQ1rQEQBwACqr/VBghxMmiJiZSUJ6CCYR5k2f1OGEWR2YmcBMMaX86n7gfiyX7iAidvv6hGQWIKRAdHxNImEOZ85bIGI7m9qmBoODMZXwe/0zojuOY0hmYavUvvZJxbZK7as0ia1Se9vziu1s6qDk08JhNmaqKxeDiO3B1F4w5+KR1cftbPo7EqINgJ8MnFGX/vk9snbFOhhWQ9fCVT97PTMDM9OUUBLoc4X7+YZJAGh90BM3w8GW/IuRs9AYs0KBb5n19aMff9EMIt7c02M9a2zUgAsXUk+/4D1uJLPwZ9Mx/+yPDo89f954ItLcCwCy9+qc0LzwvdJE/uREpGmrS1SqJh61PeheXizpP6xQsFh49epGPNK8f5NK/k2sc8eWfL1+e/9fNSNWgLrqohObBq79YBD9FK9bHW5R6QO+WYHGwuiYaQpj15GFX94p2wrSogSmEBnmAs1TUxggPxgvAWDECpCnARFGQLAAEBGKZJoLwBQiLUqVxSujorvDDNY4E7ln80+tiv7r5Vof9mR0oXh7UI2vvxKNFqtSAWaSrmt8JiWnM+etCw3f5AGg9VFvSvisZYWXowc186gvHNwCQi2Nj648vKh5eHt/f01tfX3hluuSK6uJ563bQHIPk5F78fDxudqln/6GEm9k1j7Dsi7mnw5/L8LBJgItjS9u+qXaur0Blcwilk3uaJ9U3KKSByqVxlT6R+8nkszCcRyjIhUAIHNJf0CLu0Q42bX4q93y5k3fk6EhvSji30+M4nhd069zMxnzz4aGfCyX7mDNO0h/sqQrEsn/rym9MRZm8s62Sl62VfLeVJ4N/mATeic6KVr0eLuFIW+CAkCP3rrllLV2UvWtMN8z+v+e5EJqADBZ7NS6pAGgE+Ay367y/Ncc8JYMiz6B+gAAAABJRU5ErkJggg==",
    "icon_sun_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACzElEQVR42o2Uz2tcVRTHP+fd9+57NiLYdNrUKRTi2ObO9M5YZ1MEaf8G5YEbNyK4UKoIVk2K7UrpotCCiGsXbooIutFFF6FdCF00dsgEcQRLNraNA6k09L28+24XmaTJJOP43bz749zzzjnfc76KnZDhtbb2uHphcr/7e6W/1/0ohEN7P3jggQBwUFwVxwTw2rY7tn33RLBjd/p0uOU8TQdxSeiFw7si3bAdCTUwFI4eTbRf/ys6VImKew9uAhFnzhD+8+Al8Sw407hJFIX0+0Xcqr+v1ta+d8/s+5rVVfdfZQlIUYk1s0m75bU1s6MMdbP+WdJu+diay4DiwlDW2yLeqFcXivsrN4LKZO4Dlst7K3di23hHTVW+CqcOvqcOH5x08b5bQRJPUbpO3lmaA2B+71rLoJ4bf11cVHS7OYBu1b8NAvWWL9wPHr8mSr0BfiFbWHwV8LTbEdPTJQDXrpXjyIQ0VXHTvJ2ctD6yM69snb9cq8StxkNtzTekqWIMRFt7HIorolRRluVv63e652NbvwV+OessvU6tFlOtCvPzj7U15wQ+zzpLz0bWXAyUanvnQgg/zDud33eQJqFziEwgVPHeDc4T7/kXgOr6JuMinocIESACBUIVkQkJnWMsUpS2Zi5uNXKOHTuwsyMaf8TW/Diuh5+StzEonlototfLAOJW41dEar4sL4N/JKLeRdif5WWDbrdPrRbT660P3u8ib3j2vbYznwQEy49z95NOoktC+SagkeAXydxHLuKUeF7MO0tfDI34iMjTVOmmOTto/osjB8SauaTd8ok1s6SoXbIwVAo4ciTRzz/XE/gu63Q/pl7XVCpl3L9/3kORz5z4ktu3Q3q9LGnWPy3hbL76aJq7d7PxovSUFNlca2uu66b5c5to/S8RGpXF1rhra36OrbkxpIYyzkm4h9PNlMqByQdeFeVQun4ccU8AqVvxOvS7eNcAAAAASUVORK5CYII=",
    "icon_moon_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACw0lEQVR42p2Uz0/TYBjHn7cdrkCAKEZj4ohODwSUGNGDMR7wyB0SvfsfGBMT47x4MiaejAcjiTEm9oCGA4kxphwwUbMsCPvBgK5bt25stGOwrj/XPh6gMghsw+f6vO/n/fb7fPsAHFGISBCRhv8scgSUJoQ4AADLkjHY2+Uf2lKrFE3TaNl1m/H7g/WK9WFwsFdGREIIwYMM32FKCSHO/Hyi59zl4NOu7hMPDb0OBCjdth0qcL7XX6sBlHV9DhGVXXHYVD7LsjQAQFSo3hdK5kaxhpgQ1ZcLa4Uzf9Kb10XFXMlX7MgiXx4BAAiFQlRLTzw/l1Lbj2qImCqa3z1ALof9qaKppDeMT++/LnTvQLEtKIWIZCmnBaSKbfFFbbqxn8hU367m9fzel7U5VO9gXKx+kSqW/XtVCew+Rkf58kCqZGJcrN5DRBIOhzvagnoWJLPq+LaDuMhXHgMAcILAAAAkcuqTpKRlGyJI2uFSXuRc1x2XZVO+Gux7gYhUj6I4OzAoEoCTfLncd5wc7w3AxYhh2vQcABBC3NHRUQcAgPjob0wn060pOEwIwVgs1nEsf5fztZtreaOezFSCjQPFEFKJrMoLJX1+aopj9vWaWeM1RLFyajmr2tH05l1EpDiO83kXk+t6MCPrEVEx01FBvda2H/+Uieo6X9BfeUPdryhEpUvGG6FkOqsFLRbPVH8KJWshLlavNM2xl4zsplVLl4zXXi+ESLG7jwAA8JJ2hy9aH7ccxLWCHk8U9Ave/abwyIo8JMqmKMrmj7C0ffrguUS+diNfMZPZsvFudnbF32jnkduN4zjf2NhYfWZG6hq51f/ZReq2ZdlFcF0aCEGaolxfBz0A6D6/eLbzWcPSwpZrk2VZenJy0gEASErqA8bvv6RpBgIAOcEwxDC16eFA3y+WZemJiQn3MCi0WPKk1d/arP4C7kXoWMWk3vsAAAAASUVORK5CYII=",
    "icon_moon_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADP0lEQVR42p1UTUxcVRg93333vXkDaSljiEFTkuJGmUU3Ji7U6M6kG93MJEVDbQ2gi7ZAi/hDet8FaYo0RIrpgigVA7Z509SViUk33bhwY2urxI1oSkMl0igyM6/zfu7ngp9IOwh6lvfenHu+7zvnA7YCM/m+b+F/QlY7zPm+VSBK8kDSMzTzpHScljAoCRKCjTGRLZ1mU+HpUf3qEpgJRLw9MTMViJIjvcO76jN7TzlO6mQUhQCJgI0RdZmGVFQJUDYr1wDcU55HGniIWGxSmvMtEPGxgcnWTKZpLpVyTwZBabQY/PEo4vi5lFtzOwyC66W/ivvH+g/fUEqR1tpUq3qD2Pd9q1DIJ8f0hbczjzw2AzI3i8v39n/U33ZiT6o2ka571bC5fue3X54/p1+/qZQSW5FuQCklwEw9g5N73zl7OTxx+uKVf953DUx90nN6emFTZTsZ3mw2SyAyPPjZOIOpXAqOK6XEbDZLjT8Gj0vHeSOKKq3MTJ2dE3JiIh9ta4v137sHpg6c+vgrPupNvgsAh9QFFwC6Bz/v7xmanl+dKxMA2ondREtLAwGAAQ6UV5aXMrxvRCklUnfDZM0miwDq+874dfQffLwxPAv4Lo4jCwC01qaxsSMBACPNVWk7teWgmAURK6XsHRHPzv7OAEBS3LIsa/eyO9e0euUBzLTn/q+3o0ow56bTH75wSLla61ApJQAQMxNW2/MQiJmJiLhb+Rk49xfZ4KW6+OdrAITneQkB6DrzxT5HyMsgylTC0itj/YdvbKeY1tOmPI+WZfOCtOxLZ99r7fJ938rlcoYArEVW9A5fPM9Au0mSn0wSr0jbccMkfu3c+20/VO2x8jzSWhuycMSy7fbe4Uvn8/l8QkSsPI9yOd9iZh7pO/gmxfGLguj73fUNzxjDDomkuNaaKorXQqK1NkfVpy3pml1fE/F8VPrz5VHdubQpLB9MPZ1O186YhL8pzy+8NT5+vAIwAZsXET2QQKm1jjs6VE1d81NfgvnZOIkWGWwRiInICCmbCBga6TvorXubqmw3qhaYQiGfAED30HS7bcknojhkZiZbOhSG0ZUx1fbt6ruceVDpv4OZeAsbre/r7Sj+BsArhVzxuJuNAAAAAElFTkSuQmCC",
    "icon_moon_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADPklEQVR42p1UTWhcVRg9373v+V6STtVUkTRtMB0XJS1qaapoA00WUikibl7AmumkE4M/G10UoSDemYUbBTdCQRGjEqrOSBUXRRGZZ00bEps2oWmIP03aSZ2SplOKyWSm7+d+LmJKf8ZJ9Ftd7r2c+33nnnOAfytmcpgl/mdRpU2HWWaIQgCI/3lys2FZLf5CUZAUHPieb1j2Jm9+vv/zzR1XwEwg4tsxjEqdZojCZwe+iayLbnxL1tQcCEtlgFHSfiDWbmi0/OIifK/sglFQSFIKuANY3NJpOi1BxLFzJ/bWR5umjNraA961a+/5xdIDYXC9zYysyfnzxdPe1cIjh5vbRlVSUYpSuiony3x2/THwxqs6x/H8yI/7Jo89DACxi0PruvOnConZ0S+f+v6zOgBQSokViVasBJip++Lwxp7CuNedHzly83lsevCj+Mxw/pbJVigDACYyWwidpPX0ifdlDahUWHhNMYsJgOypgUbDsnrCxdJeZqaXRkaMD1tb/RW7XaYgNj245xX/PHf9/vNBAIhnszYA7Ds/+Gb8wvDM8seCmVYjN9FyQ3K8pzRXuBJ9qO1dxUpYkUgIAAzMgnCvc+7k3f9FxwJwl1ZanArLnnRdFylK6Ybt20MAEIwfpG3VWV5xC4jYOXvWXBXwRGaOAUCa4ow0zbWN6+uabtb0g598l/OLi1PmPZF3dvUpO7N1q6eYBZiJq1BDy87pyY3X+7o4q4NgdzT6pOu6rnDb20MCsD/3SzNs6yshqL608Ndzh5vbRldnaWZSySRNde/OC9P84tMNO153mGUa0ATgH8uK/ZdGDzF0LwfhpA78eWnX2IG/2NXftHO8ovMUQKlUSktQwrDt3sSl04cyRCERsUKSHE5LMHNfw6MvQ+t2kmJsTeP6xzkM7pKhWFDMorpJALzw27GWxOWxXOLy2PHnJ7P33X4vdmGotefq+K8vzp35+OmjR60bMqyWbruyWeOnjo7gmW8/qL3/sR1fQ/PO0PdnwZAMsJBSC8NoAvB2X8O25BImE1VItztectJpmensXIrMmaFeYVrRsFxmZk3SsikoXz/Sv+mJISedlhnH0ZUiE9VCvprDHF45K/4GZfGIdUe8KccAAAAASUVORK5CYII=",
    "icon_moon_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAACmklEQVR42p2VO2hUURCGvzl3771LRDQYFUETUYjm7suwioXIWmgjwW4bK1EEOwtFEMRHYSGCIIKVYKMgBLQTIVUKUYuom6cPDAZBCUa0iJp7d+8Zi93VTUyyqwOnOTPnn5l/HgeWFqFYdPhPkUVvi0WH/v4YwEunt+NqQEUNIopqGSNbvET5zuzQm5kahrYCXDXctm2ln3TPY+Q01oLVn4AR3/U1tlgb95ZL4yUuIFzCNgN2gNjNBIfFyHVxTAflyrWEhFci9TYak7iHYdaWoyPl0TfDgIG/Qakp/qQPsZfpOeP47l1g2EZhLhyZOGUiLzbGGUD0RRh/3tsMdKEDSaZSm/wd6cjPpu43Kr1McMvLpj4uyKwpIBSrvKqjNwCRmJOAoVh0kkHQKUaOqeopQMjnXSBupTOcavV7DiZ35tRLB2cB6OpKVqNNnfOywYeGmkgroIZCoW54UKPKTLRm7VXA0NERV5F0WpR28vlV/9LHv4snhudg69xZ+vpigDCKB3DMisTcbApQgsBtdUAcIE6kUrscR5+g5e5w5O1kzakC4mWDt2L4FH79vp+pqbkGXV10sYgtQEX1HaCIu7lGUT0bFXUOgGnzV6985eaCHbU32nAWpUIBYXz8m6JfEA4BlnXrfj8IR0Ymw5ejO1X1kUGG/GzPmJcJnvq59Es3uz29HMcCWCxHEXPcy6Vv1naFNtCl0fDYCbF2n4opGd/djVrPiM7OG7QFwBYw0ejEQ43sLoQ+P5d+THd3R01Xd0JFnZ9iJE/F3g5/RL1h6fX75kuoUEgwOFhhw4Y2b337A1HZo6rTaDViBCsinRYul0tjF+ctrRa2m1OfLD8THEdkK2qrlIhIjN6vDE88q9nZpYq3XBsuPWEtfAC/ALBaAPHJWjACAAAAAElFTkSuQmCC",
    "icon_palette_light": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADJUlEQVR42p1US28bZRS998vMuMROQkwUqj5Cu6G0FAkISMAGugAR5QdUKhUbKrUL2hUSiy5m20UFK1aVWLDDqkDilUUlLIFAIFmq6rp2bMdxPPbYcWPHj3l47HmcLrAhpHZEucu5R2eOzrnfIRozAKbogInFDt4TEfH+D/E4pHPn2Lu32Tl1eGH2pd2OQUQEZUohWRI7S4vKL3t+HjAzxhFLe1QyETEzeznduCDLypem3WcGD0AUdj0Xc9GIKD4c3Hfs3hVm/v0gxWJEysxg5qDU6N8Ih5WvCHSltds94QErju9FZdeNVqutd5jZe/bI7G+bNedWstSeV1WIoajH/GQAQtMQ1Vv97/R2v5apWq8REWU16+NmH7hfaR4nIspX7DdTW+0P8lXnk4c2sF4xbw85xMSgHpS635cavVosXo+MdgXdXsrp9gVd16cBcKZs3slo5g4RUXKrs9pwgFTRfHlieInC7tzC7HSr23U/VBRuhiPy17ZhnD61tKDvBd8ttp4OsfuU3dAay8vLfr7WqwWu/8MLz818NNbjSOjQ+7IisxQK1gRxyw/wjeQKU1VVkUgk5BH4lZPz7TMnFmuGsQwiQuAHn0kh6fxGzVgcm2CmbKylS2ZybAj/tk0kADmXy4WIiJKFzmph2xnkK/bxx8CFAuZy1Z6V1a2rRER53Xw1Vf/H50mP4m62cbS449Qzmvn5JBVyVrfuZcrGrUxp50gPwHrZuDjcSXsD/jXZnt9qeNc2ar1vS03X26z3sqkUlHFXIZjZhY9PZ2Yil8CHouVq7yIC5+fh3gcgmNnPls3Vo4dD6cD3r4MoYMGXbdt/++xZHhARxvpGRJSrWOm0ZsRGtx0DpgAIACKjGTe0ptPdrFtX99fAxFz+vuNiZ2XbBNY16/X9mAeaUU2XzJsjPICpeBySqqpiUtASM/sqIF5kXstWzNvTEeXPje3ej97A/yL5x093zrzx3snpkBTuD7xgKEIws/vf2g1g/NVA2Kg6K0Lia4EfvAugFQR4RpE5NxgE558/Fk4Oiyqg/zu5snWs1PQu5yv2W+Pq9Yln5OG4snoSnkdeY/SpYiKFfwAAAABJRU5ErkJggg==",
    "icon_palette_muted": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADqUlEQVR42pVUW2hcVRTd53Hn3pmkmQxFJbEUfESxoRrFgF9Cf6QQEaHeUapOUiytj2oSI3mZ8d4TkzCSmkypiSSEpk0q2BlQsC9FoSCigu1P0yAEEaQmKdo2cTq5d2buPWf7oVN1ksZ2wfk5e7POYp+1NsAaMFMpBuvANNevAwCQ0gvLOsOF2OY3907cHyqPbHXda0CQImMMGLDf3+t67uvi4+moqQAIrkuMiMS2gQhBVGv/0Z2csUMKFVHSLwBAGQLB8vIwzeWdGVXwXh6Kx769GcUEABAAoD3xcYJy/pbvebv9a5kvlGbcQ0BdcIMFLMvzOm6UDetG6GF3JTuhEWzXc3N/2LaNhPxXOS8qzVSkIzqSwwCkPpdbeSzZ03i2tW9qX8WGyoNO5vLm8c69F5sHjhQ8131fSr/KCJYN5pxsJCHEMwA2LQorgkajaSoEUcpxjigp6zM/z9QkexrPAgAEOH6Wy2aez/reFUAk1Ce9wFlyqPuF/U5m+clQecWOZmuyTgii1hxFR2IsrEh4KZ9fiRGqXzH0wLFC3nlguKdp/t/NzdZkJdF40LnNuVy1sCAzes0iSv9EMt70UikxBQDwPGM7ZYyEOD9NAZeUUp8EeChrWRbds2dMKzYfELuWkz0vLlYt3Ie2bSMoNcSZ9mzb4NTtpcQcAEARaMq5zsyBeONVAPj+71OE+seKFl2srmZXc+cpIdv8fWLyAqM8gDlNX0XckUiFPVl4HAh2AgC29E0/UvD0uVERzZaGQoioLD60t/vDO4O6ccjzvJFkPHZx1SiWIksOIv6ESj34mjVRHdl4xzk9kH+6GJbrYUhH5Sudo5H2wWNvtA0c/TRcufEXBFye940Oy0K65ue1vju1PWAET7tZdyvX2UP5vHtmROxeAERi2TYRQqiWvukGjfEJBKAK1Tdc005lsysnR8WuS4hIVvnYspCKOPn8zf7pH6mm3hnqjkURkfxWW8G2ACCADS399yb0QOBV6cu393ft/KDEs6tIAQB4be1fqqUv20IbKk61DUzXE0J+AAB53Wa9h2P5nDuejDcdNM0UM02A2dlZAgBKCKFuGGnLsqgQQrX2TaW1gLFDSu+k8uXIr+ePf7lpyxN3sWD5OV96Y/M1Rlfkq7vp+Pij3v9tNwoAIIRARCTDPTFTqkIDEMopoyc21z11iQSMOUBc9CV8lI6aqqrquISbALlR4fXE9KYg1Rp8VZgZ6ox9V7oLbhlmKsXWWvSISG6F50+vXbmms/7gPAAAAABJRU5ErkJggg==",
    "icon_palette_accent": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAADk0lEQVR42qVUS2xUVRj+/nMfM9N2qKWKgo1tIcSQiFABoWpsujCBwIKETEko7fSBxo2sfO1urysW+NiwkjQtYKJTowkRG2OTSaX2YacGaAGLltIWWzIOdGY6M/TOvff8Luo0ZlqrxG95zpfv/I/zfcAqCHBIwRoIhNa+BwDKP6gJh9Xe2lqn/nbfs76S0u3ZRAIEZug6FKh/tG/a8cPS46x0ARJEvLYwMxkAmUSyYXromKJp7ZCSZNbOAigEiH0bSkU2mRq1rcybFype7v/3ihkEAgNAc/TKKUVR35ZZ+4Q1n/xOeMQWIZyxjPSz183uVNf5Pvas81dZ8cRZy868u7W9J2G2tXF+5YKZyQBT6/TY+pbY2EVF1YJWKr2vfWNVh1LgOVKw8anL5BT6u7bsTkBTsnY6/eHig/g7mr/ohAr9U9M0pbHKSEUdIEwiaTnJTjjOnsTV61vPl++NAAC76kUrlqjXC8R9MBOBPxBC+aSjbPfpdDR2yPf4+iPB8b6dJpFcdRSBiUhxUaE6n02mGhVNv6/5vV/YmdS2c8+89PvfycHJ8GMOCd8vscLYoV273Dt3h+fYdb85V1HduqJiAPCq9n6hqyQKtG6CnJeO/Mpr6ynDMMQbkYiWI3dW1sY/q6iZK1pY4DaA2XY/Eqp69PjcjxvyhdW/lteUTSyMnq/Y9wBEgwAGlxmmudymwSzmMKJ4fo0KInLqx3vHyKPrqqt5VggHJiLFQshXpeT3QcRNd/pfSPusW11P1qbyTWESuQAkADSO9zytFPvb3Yx1pnNz9cyKUZRsRgbMv4Hl8y03+zYVlZeP+B56Dy9VGFaXzVBX5x67drmkOXrlZNNM5Gu15IkpZo4/zPjfM5jFqssLTvbvV/3+biue3K7onh1WejH8+bZXZpdM00YmmTI4M3hQKPpZBguWsk94vd/Ke7FLnc/V3mNmonwH5l4LTg3daJgcCC2ZkCnAIcVgFgazaJgaPNUavZpsmRt5a0UM8Mo/jFybANA4OXDg9fhNbpr+aU8+p2Gif/b47f7TABDikBJgVmrCYdUwDPFPlla7iFyDDWFSdXfD1NCXeoF3KDgzfMl17DPW8N3vPVVllarPW+halgwwKz0YEV1ENgD0/pesYDCIiJtnfz7AjJNg+RpLOQ/mUtK0W85i9uiFyr3XckH1yLGZQ/3MYJlX8xx0HXu0o+zFAQCM/4MAh5RVg56ZHkXnT+XUtSaG8VsuAAAAAElFTkSuQmCC",
    "icon_palette_ink": "iVBORw0KGgoAAAANSUhEUgAAABYAAAASCAYAAABfJS4tAAAC8UlEQVR42pWUQWxURRjHf9/M2zdbW8Vq9KBexJB23+57++pq4o2TCYSLCWlIPKiJHLzACTWcSDlxUDh5IBCjR22iCQGJ8WBQo142sl26tmKaeChoFAoGlr59b2Y8tFsoXWn5J5NJ5vtmvn/+8/0/GITJSc2DsVkc2XCyc2fAhQtFGI+NocMYa0HEAyit/l7+pf3dWvHpaQf4zR4WjhwRpqZcOY5e90o+BgTveiDDgCcIFNa2pSjeWZ6d/3ErjKVf2aTVYyCH8G6/ztzXLlQvLMvtSwTal7Mw9YE+gdYTvihO95x+j3b75urddczVClPksSh6wqS1M6DetEX+StbqfGKN2ksp+J5i5FGaCzeLEj0p/Ic+t+8qrfcb7CnADZI0ABRT2Cz2n+J5KcvtDjrztwAk5wxSXKc8dA0QZdVRL6S9mdmnwtr4ryoMz5bqUZq3OhcHS9FobDM2W3KFfUMCrgn6s8xnFVqXF9dl1+uPP5JlQ93h4X9oNm1Yj67iONtrd96+/2EFUMq7uxCRvPDntfVLeL4gsLcARaNRWstutW505+auMjLS1/S4KPYNJ8nTg6RAPG9hizZzc9fvwM+srBU0m24dkUZDs7iogALrLqFUaK01G9pidPv2bSaJbpskOgBQisdfJIpGNjPFUH3Hsyat/mWSyolB7aaWRke7wO8eEibGntHlcrNc8q+tmeWuEy1xPBqmtYMmqX7pxPyB50ZWyPt9STd8nkmiXaLUeeuKWIuqy7L99s78/JXVuAAurI/vEfRp8Ar4AZGvdM+f63Y6f97rgw0faJKoY+Lo83sK6tWYMkn1mElr/5qkdmBAzwoPGjhhXNldnoh9kFZfvj8ljKMrJq58sJY/OalXZVKbWVoBziSVaZTei3fn8HyUzXS+MVH0PCVp4v3JbKx6mIUFRbOZb3W69XcfxpXdKHVQvH8VWAKeROQ3V/T25bOXZ/qaP/zY7LdTHD/nlN9jxbeLi7M//d943Dr6Gj4EiUH4D5J/H7tWERo7AAAAAElFTkSuQmCC",
    "button": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAEQUlEQVR42u2Yz2tcVRTHP+fe++ZlpklmSJPGVmMRg8UURChCN5KNreLCXXciUrpQd24FCRE3/gfq1pXtRleCimVQQWxL/UGL0FBb7Y+YpEkmP+bHe+/e4yJv2klqdTNJpuAZLm+Gecz9zPmec+55R9hiJ06csGfOnPHtz0ePvz0EK3TdyoOMcaN2d6+pKcP0tALaeZtsfq+A6HMvnjqMmtdC8M+HkI2jiiLSLTZBFRGMsbPGuh+DyqcXvvzoq41vpwxMh62A7aseOXZqOgT/TpamrtWsk6UJ0j22u6aqWOsoxEXiYgljzOm1pfm3fjv32Z1OSOmQNRw5dvJjVXNqaeG2+iz1ImK2ha4TMxDEIJWhR6yL3HnfWHn5p+9OL7ChWJDJyUlXrVazIy+8/p6Ke3dh9noiYiIRI1vCYVvN+yyp7N1fKETu7IWvrx5nEqhWvQDyzOSrh10UXVxa+EtC8EZE5C6bbDOZ3tsj+JAOj45FmiVvXqx+8uHExETBAOqiwsk0SZ1PUxU64No/sJ2rcw/UrK8uK9a8wfh4fDlJxIyPvxSr95PNxhoIZvuJHrxExCTNdVTDoYOlAxPMzHiTmMUDqvpElqUgIruHB4iID17B9PXFg08D1mVJo8BGoQPVHQi6/wjIXPaQtApAyWVpK75XpGEnM/fBWQPepzFQNN5nBXrQNPgIiJ0G70Blc1rtvgdVgwUip6qGPPy0B/jaHKoIYMwuZ8W/oQog7v6K3AsS3+Mw9Li5+8TvhSD8J8DeymH+l7hrEve8Bx8eiTV/7X6S6INisDfT+CHK4t4+6kR7qFdt9/8K4FStUcVqyJNklyFDXgeNwQKYJFtbEdFF61xPSGyMEVV8fb22CBhTX56/oz77ta/UryGEsLttfghRXERE5xZmr1wDIgPo6uLtL4p7BsWIbGppd3IJEHymA+VhSRq1qm+1lqOohInjOL56qXo2bTW+3Tv6uM3SJNuZmcfmgVyatvxAZcQ6a+euXf7+NM5FaVpvWu99kUIhWqvN/TK8/8mjcXFgpL62nCkhH2xt63QLDUG9T8NAZZ8dKA+t37x64f3a/PUZrG0RwooFHN7FaWM5XVm4eW507KlD/eWRR0MI4rNUQsiCatDuLlUNATFGCn0lGdr3mCmW+mdvzJz7YP6PS+edcyFk2R1gXYASsAcKw5AMAoPjzx57pb8yelwDBxXiriveHmCoBmPtrVa99sPvP3/zebO5OmetTb3388AisCpAxAbEADAEVPICXqmMHBwbKI/uDwTRjaesblU7jHE06itLS7eu/BlCqAGCtQ28XwSWgRrQlBzGAX1AP1B2zpWzLCsBNv+vZhvO7bYfJffaGhvT+hqwBtSBTDqOPJd7spiD7gFXco5YVV0HoHTpQAtexJNlLaCRA7XBmkAGBNnS2VigkHuzlF/jHL79kN81wBwiyYHaYEkbDtC/AajR9YtDc6x6AAAAAElFTkSuQmCC",
    "button_hover": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAEkElEQVR42tWYTWgdVRTH/+fcOzMvL+lL2ibFtIaa9NlqU7sQhCpKdqW4KEhNly78gPoF3bgpyGvEhSK4sai46EIXatqFiqhYtAQXrW0htAENGmmwmiZN8pr3Xt7HzNx7j4s3Ia/Rnfl4/V+GmYFh7m/Ouf9zuENYocHBYXXmzFG7dP9cbnhLsVjAaiuTaUexH4UzR+tz5XI5Hho6KQBJ43N0x7UIQCRHjp/q91XqGROFT0RxmAVk5bP/TwIhIrDW036q5RIcPv/s3RfOLYMOuZWAVIcgOXr8/SETmxOlUkEXF+YR1ipYE4lA+wHaMpuxeXMX/MAfnpubfOmHT96aRy7HSCCpIa3uyCunPrLOPX/9t2tSq1WsYsXEnMCvtggiTpx1jpWinbv2qta2tiuLpcKT350+MQc6ScCQo4GBnB4ZGTJPv/zeG0bk9fGxnyPF7LFSJFLPx1qKiCAiiMIwuu/+fX6mvf382atnDw4AGBkZsQSAnjr2Tj+pYPSP8Wtk4pBJqfp6XFcRrI3j3fse8Qjxi1988NqHewcHfQYgyks9WyoVdK1aFlJMIg6yzgMkEAHP3PxTmLxj2Ww2iEZHiQ8dejVwxgwU8rNgxbzecVv2jIAV82Ixj9jEe7qyj+6dmJiwPFWe3m6s7Q1rFRARwUl92W3AQSAyUSQiSLVu6nwQgNJhteiDZAXVRqo+f1ir+ADSOqqVA0i9fG80WmPNiKMwANCiTRz6S4Wz7twNxkyqh7PGAxCws1YLhNBkcs4qAB6LOEZTSggAaxEhSN3m0gQplmSpiYAAUJNGb1n6Tv80T5n5N2Cz1ZmVgM3EJ/+dYjRZirnJU8x3m0ma1CN3kYubK8XLDHdPJ2muXow7I0grfjc0g4ic1AGVYkCUSHMxEnsKAHR1IV8UIO/7QSYOK+CN2BI3GESxIkBsMX8zD4B5YXZyHtaMZTo6xVrrBLQhmzqAYJ1zLW0ZsKJbk2MXJgF4DECm/xr/duu2bmLFDUZZ54MBE0fS3bOLqoW5kTAsL3jpNDgI2oPL33983oSln3Y98LAKqxVDqI/1EhMjrJRtd0+fSqVSty6f+3RYa+3FFVNT1ucWn9mb+3vyWl//gQNtHVu75memjHMWRAwCrxEpJbs3K1EUuu6erOq+t6/8y8Wv35y6fnVCKRU6FxcVjNFW66CyMBvP3Bi/vHv/43u6tvfuMDamOKqSMZFzsgbDGRAztWY6qHfPft7StW167MJXb/8++uMVrVPOmGgeQJkApAG0+r7fGUVRBkDmscPHDnfe03fQObfTOQRr6Frn+d5U+fbMxQvfnP6yXJq/pVQQWxvOAsgDKBEAD0AAYBPgbQGkAzAMoGN770M9nTuy3c4aYtCqpdrBQWkfi/mZ29d/vXTDubgAgJRSVWttHsACgAKAGiXdRANIAWgD0K51S7sx1TQAlSwWXoO+Lcm7qR41uwiYYgK2CKACwFBDy9NJJFsS0FatdRrQgYjoBkBaBTAAcETWGmNCANUEaAmsBsAAcI2TcRIxP4lmOjkHCTwvffFqASYQUQK0BBYtwQGQfwAlQyjai9+5eQAAAABJRU5ErkJggg==",
    "button_pressed": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAE5ElEQVR42tWYXWwUVRTH/+feOzO7249tKa2pLSk1BQI1QYwN8CAfEdEYPxIT+qKpiWkUJT742pgsa0iMDwZN1AAJPJCYQHnRkAhKFKWiQDCVEpGSapoK/di22+6yH7PzcY8P3S0rfWRptyc5mZnkJvOb8z93zjmXcJ/t6WV5qpP8wnPk7MiKZDKJUlt1czPat4YTnTT3rkiERXQ/GERcvI6K75kZRMTdRy63ByuCXZnEzNN2KtHGYBD/b+0DGROYSMC0guOh2rorYD75RdeT5+ZAIyIajer7AJnAAIh477HL0XQi3nP7xjU1OjiA1PQkiKi04SNAa41gZRgNrWvRumkrwg2NvWNjN979uueN6WJImpO1V57q7NTdh/uOJGPj3RdPHObk1ISvTFMIpfLwJQRkgAjQvmbPzWnDtKjjlS7ZtH7j1WR8/IXenj1TtH8/IRrVYnskok51dvpvHf4lmpyc6D775QHHTicRqq5RhhUQQigSUpEQJXSpiIQkZZoiUFmthDLlha8+d4b/uPRUbX3jSaIdcvtPEJj7DtDrn37XLlj3/3D0E7JTSSGVScwai2cEIsDJpt1n3+4xqupWvHNs365DG/ZETAGAQ5WVb96+MaDuTk6wMixiLmi6WA4AAoAQf/V9z1rz3ra2Nsvpv0zi+fc+s3Lp9PbRWwNQpiUK+bHYDmYYVkBMjdxCJjm7rmVX14ahobO+SGdjj7rZdGs6PgmhFDEYS2LEEFKQk02zZ2cD4ZXN6wFIkY2NmQAxSv0recCctDMJE0BI2amEBTAtzImlAZvLRYJrZywAQeHaGRNlaL7rGAAs4XuuYmZaUPiW2LTvSwCGYu2LebhyULhQfFkTAHEveuVGCCYAJFDmVvaAakF0y0XhBYBlSriMJC5PhZdVBMszB8tzFxMAf5lIvLx2cXlpXARIVNRRL3XLNd8rMAOAkFIIDZbMfpnAMcAMUqYEADEbm0hKIeOBijBY6yXlY2YoM0BSKX/mzj9xAEJMDv85DeB6Q8ta9l1HkxCLPBPnnQQ8z9XhhiZYoVDs5sXTw4BhCAA8Ovj7mdUbO0gaFu4N7Yv8OxECnm3zui07KTUz8XMunZgNhUIQVjhsnT/64XnWTl/HS6/J9Oy0RwIgIRaFk4ggpERqZspv69gm65qaYxeOf9SrlDIyXtaWvhBBUwSN2N8DA48/8+qWmoam+juD1zzfdSGlAglBRISH4fnpjZ1MSq/ZvEO2b9ud7j9z/MBwf9+QlIGcdu0kAai1LKs2l8tV1a1au/rF9w9GsunMppu//YipkSE42bR+GKFkZjKsAIUbGrFm807UN7eMXz199OD1cyeuqEDA82x7HECSAIQAVJimudJxnGoA1c/t+/jl+sfadzvZbIuXy1kPQ2pmQCqpg1XVo+npsUvnDn3wzd3p8Zi0LNfP5SYBxAHcJQAGAAtAFQxjBZhr4HkCQE3rE9tWPbJmY6PWLt2b/kpUwpSJ2YmRmcFfv/1Xu24CAElpZX0/FwcwCyABwC6cNSgAAQCVAMIqWBX2spkQ4Mui84hS1+35Mz5phVzfd1LwvGQeLAUgA8ArPpxT+UgG86AVSqkQlLKYWRUBUgnAAECTT77n2TkA2TxQAcwG4AHQdF9nIwGY+WiG8lcrDy9K1E3MA+YhnDxQAcwpwAHg/wC/BQsmtKPDUAAAAABJRU5ErkJggg==",
    "button_disabled": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAADxElEQVR42u2YPW8cVRSGn3PvnZ3dtXftfIESsEIkSyE2EQ0FFMikSUFBl5YCpQB+Ag2yRMM/iPgHiSsqCiQQCgUikZAgSkCyCBAULDu7/ljbuzsz9xwKj8PGSpc1uyC/0kg7MyvNc8+55+sKB3XlimdpKe7fzs1dPr7F8NVswt2Zqc1/vvWxg0UDbPB/8pTfNvPqpflg/l2L8U0znS0fy/DwxABEZMW58L2ZXr9/56svy5cO0INQj+HOXby0aGofxViEPOuhsQCRgwt7VkAwwzlPSFJCkiJObvTzzocPf77VGoSUAbfqS69c+gzk6m6nZTEWUcQ5EYRDkhmGmSIi9clj3jl/u9fP315Z/vZRyaaOhYXA0lI8N//WIsjVzsZaZqo454OIuD3zHc4lIk6cCyLidzrtLMb8tWolXAc8LDhK38mLL78xH3z1h93ttpipO7A3/zWZaT7ZPJWYxg9+v3fzGnNzFQdY8Ol7MeYhxtxGBbcfIP3etiHufSDlbiZudnY2xWwhz3qAODMY1QXi8jxDTc+fPHNhDpajW+u4M2Z2LsYCERml9QARUzURqSbV+gXAOy2yypBzyFCkMasAdacxT0e8754eMBpToOZUY4UxlJkmQOowDTbUMjYsQPNA4gxzjKVMAOew8dt/A/2BhAHiMQlmfTJzM+Y6AvzfA4aB5rEs2KPOf0/G6pGLjwDHJkjGp5LYf9DFUk7649bOlIDmDPPj12yJB3BRiy2g7dx4eFtEBLNY9HfagHP57kaLGH8KSdVUVUfd5/tQwcRWN9t//QYkDrCd7voXlUpt5FOnmlq11pAi635DjBskCY40TVsP7n1d5L2bE40TXmNRjGbMjLFaa3hBVlsPf7kBISHPe54Ya1BJ+t31HxtTz78e0vqprL9bmO2dghzy6dbeeKSq1XrDp2l9Z2Pt/ie7W4+WwfdBt/xeso5pzPt5d6d9qzF9+ny11nzBzERjFDNVOxwhIuJDReqTx1wSkpX11V8/3Wz9eZsQFC1awI4AdWACOAk0geZzZy++U61PXzY4K5AeZlCIyMM863639sedz/O8t4r3OTGuAW2gI0DCHkQDOA5Mlwl8utY8MVOtTZ+GKOCG6GoFHEXWW+9srjxAdXNvivNdiG1gA9gEelLCBKAKTAJThDBFUdQBX45/7hDK4v5Rn5RW2wa2SrBtYBcoZKDkhdKStRJ0AqgTQopZGACUZwaLgEeJEqHoA90SaB+sBxSAhgGbF+WqFIhADvQoirSEd49XPIx2JT7+ZlYC7YNl+3CA/Q0oZ0yKZJ2xSQAAAABJRU5ErkJggg==",
    "button_focus": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAFG0lEQVR42u2YW2wUVRjH/985Zy67bbc3wEC4SyGCGBG8YGJK1JqKlwejBCNBJSSCL8YYHsTEZRMfeCNeEkUx8RYjJSH6IGI0IAEiIKRESyRYI7eWttvLXrq7M7Mz5/NhZ6EgT7qlS+KXnMxMMnPOb/7f+c73nUO4xp5hlruIgvLzq5xqyiCDGCpnGQAxzMByIL0qHCvOLBIAg4jHvkuX7xjEYBARr8+eWqRse62TTD/gDWfmgRlgpooREjGIoGojffa05mMU6J3bI/N/AIB4PC4SiYS+GrA8eAku4VxKbx480KWSh7qQ7xkEEYErqCARwIGG2RRD010tmLrybtTcOqUj+fPvL3/d9tRQnOMiQSVIKrm1Q+6iVfrF/s4PC2eH1ndu3sH588lA2oYQpqos3RhK7QesnaKWEYNuf/052dy68Hiu99LKjiWPDtKWLYREQovW/fvVLloVrEt2Jgpnh9YfXrvVK45kYU2uV6rGFqQkkTEOTQmStinMplolLEOe2LTd699zYlntzGk7acUK2QqIUGzQmvOHF8Ghzl82vEPeSFZIyyAO9NgZOn7GJQwSBC+TKy7/eJNhz6jf+On0ez9YGI+bAgCbtXXrkj91qfy5flZ2CFf+eLxbKQZKXmeIvz7/kTnAhnnt7ZZ39CiJ9j1vW8VUrjV5qAsyYgqtGRNhWjNkjS2GT3bD6U8tmPZ068LuvXsDkbuYmVZM5+bke5IgQxEz3xDh/iEka5AU5KVHOci6duOc2bcBkKpwvseke4hBodR8RfIbbuVxCXCGUyaAqHCGUhYzj89S8m+DBkBxNG8BiIjiaN5EFVrgugYASwWup0qZ5HrhNXESsu9LAIbiQIuy+3mi+fjKNGTNBEAIrmQRUNF4YQJA6mppq8fFZRNVqN1VT6qqBLzO2ApV4tjr6zdWwaqag1zlLuaqDpKbwsXXAaymIOGbbpn5P5P8BxOXd/qgCSukry2oQyQGACVJCGaWOgjKVcQEeZhBRNC6VHORaUoAEKkLFzPSEMP2pBjKkJiYbRNYaxhRm8g2gvTp7mEAQiSPnRoiid+aly3goOBqEhM0LYVA4Hg61jIdZmNk4PRnu8/CMAwBgHsOHvlu+hPLSUUsIAhK26obLKAQBD9b4Llr2ijf13fAHUqnog0NENaUKdaBl97Yr9k9eMebz8tc76BPBJCkG0QGCEMid2EgmL36Qdlw56yBg6/EO1REGfl02pGB1hEzEjEGjp/8deHG1ffF5s6c3LvvuB+4RZChQFIQE4GISkc5FWjl/piBoOCxO5zRc559WLZsfCx3cttHb537dl+3NG1XO06GADRa9Vajm3brmhfPn92+e0fc688t+fOT7zHUeQZealRX/hCJAGZSUZtiLdMxd00bGpfO6Tux9b1tp97/4piqtX1/1OkDkCEAUQA1Zq05yRv1YgBibV++++TkpYsfKY4UZvlZxyKiii89zAxhK21Nqe/N9fYe2ffCa99kz/cMyBqrGOTcJIBhAFkCYACwANTBMJrA3ADfFwAaZj3+0Ixb7l8yVbs+EVVu96c1oGwDqTPnRv746usL2immAZC0rELgusMAUgDSABwKs4kCYAOoBVCv6urq/Xw+iiCQ4SmsGIe0yGHfJKPRYuB5o/D9TAg2CiAPwKcxKU+FSkZC0BqlVBS2sphZjQGkCoABgKaAAt93XPgohEBlMAeAD0DTNXlZAjBDNaPh1QrhRfmPKwUYQnghUBnMK8MB4L8Bvrf1QLMnr9MAAAAASUVORK5CYII=",
    "primary": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAE/UlEQVR42s2YXYhUZRjH/8973nPOfOzM7OpqKju7uq1EeaNUmIFUULEEeellF2JgXwRdCjE74IXURRhEYkE3BilFCFFCkHlRqIlGYYauX6vrrqM77szOx5lz3vd9upgz67gqEc165oGHOcM5nPPj/3y8z/sSFthBZmsrkb7zf3ZJqVRGJ60MIJvJAkCp9a0csxgDmIi4/Vmav2ImBkBEvK8xtU4I9zVtgs3KqBE25u5n/7+xIAmLxLQl5QkGH3jd7v+xCZoTecqbuwCZmRDC7a1P5SGsncZxZDWoouF5ABE6bsyQto1kLIkYLCAIDt4sXHxz58DGmRyzyBPdUeUgs7UVMJ/WJve5iaXbJ2aucGC0JkCIhZp3yAgAA8xgQwwaWDZooVE9eWvi+is71264NTY2Rvl83ojckSNyK5H+pDyRdxNLt48Xxn1lNCwiSUSCm+/quIfvFQIkQWRdunHJ127sqcyK/gPPj41ZPwMCYezow4m/1qVW9J+eKhdJaSWIFiOm/66pNjoYfmTInpu8+sZ7A+v25nI5RwDgRDqxTdm29PwGg0DMjIfvBgDEjFdiuye5Y2R01P3y+HES7+zZ4zLRc+V6GQCEMQzD0TgAMTdXBmz52KYtLz4xfviwFtN+eZUhrKnX680ybiZvVE5+ELCViMX6h1c/DsCS5WuTDsDMANiYxWkp/6X7NNseardnHQAJWb096zIzMTMMmqUTNRwAqErNBRCXjWrNAQATJqtBtBbmIoJGwwbgSu37EqGCLfpIQ8wMBqCVsgDY0mgjWuSGGdQNCjadAAjZWofRRQq2zQck55MT3RXilsm7bnSRgvcBRPcAtnHMA5rQIy+SMOXuVdAYsOHmIBSlguZBIQaaEwWJaAEXLBWyvf8YZlDEeajNwiqWC6o4YsD7F4lp3jDMEN0AeG+I24bGiAFN2KiFeECj5q4IMeYHv+4ExIIcbAW2VcUcMWA4uDIASEs4goksYww47OSRj1tEkLZtAYAsXrlchlJFx3HStWo10qWOAVhCEHu+njp7vghAiMu/n5lRpcqfS/v6WJnmKZGJaFentDapVApU8wq/7D9w2bZtWwDgs0eO/rAymSZBBN3amzz8PTH8IODhgSzdPHvuaLVUmk309oIyy5cPlwoFZ/e53/bRcHbzr6dOqmQsLgHCwyoXQYSK5+m1g0PWoB0vfPDClh3T5y5MCq3LljAmLuJx+8qJU39sfHX0mf5sdtnkjSmljIFo7pFpMXNOac2e75uRwSFrTbqv+t37u3edPvT9uOU4jcDzygSgz81k+hqlUmr1k+tXv/vt/py1asWG89PXcKtYRCPwzeK0E0O2tCmTTmPtqkEk6/70N7ldH/308WcnYj09yqtUpgGUCUACQNLp6en3K5U0gPRbX32xZWTzppdN0h1i13YX6zQLnm+kMtcLZ/4+9vn2tw8Vxi8V3GQyaFSrNwEUAcwRABuACyBl2/YSZu5VSgkAvetHX8o++uzTK00Q0PzurxO9zjAc6eLGxQu3j3196GrgeSUAZLluXTcaRQCzAEoAPAoXPQkgBqAHQCaeSmXqtVoCWlthDopFOBXh1mGmm0gE2vcrSqlyCFYBUAOgWqq0IF0A8RA0KeMyIa2Yy8yyDZA6AAYARmutlVINKFUPgVpgHgAFwLR/TACwADihmonw1w3hRdsRbkcAQwg/BGqB+S04APwPB8UKi98akcgAAAAASUVORK5CYII=",
    "primary_hover": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAE7ElEQVR42s2YTWhcVRTHf+e+r5nJTCZpq7TG1FajVaugIH4XXEkVdNmFC4XiogruXAk2CRVxpbhR6UZREa2K1k9QREUQLUr9AquN0tS2JtGknelM8ua9d+9xMW/qtLa7xJkzXN4bGLi/+Z+Pe84VzrA9qt42Edv5/qXqqiPUGGT5rF6rc2F1lJugJvle46pmAlREtPu3cupNVRQQEd2r85uLlO5NybZkLhtTo6hTWS5AATV4GMxMaMJ9jvS1rVL5uAM6KeJOA1Rtby4i+r6tTSrmETEFv0GT2MYIwnKbogRewAADFDCoS/bMNg4/eF/1yvluSDnlVnDvuuO7S2b4/kOLRzRVawUxwgrQdXEqOEDWD4x61jW/mZ09eOf2ddf+PTExIZOTk86M66f+NhH7dvb3ZMkM3/9rYzpJ1WLE+CJiEJEVXEZEfES83xvTCaZ43Zo161+7bWLCAwwgAsirf05trqxdu//Y0gnJbGZEZCVVO6dZdelY+aJgfmH6gXtWb3xufM94aAAtrqput0R+nLYUQVSV3izMvK1poTKwY2xsLPr6i6/Fe+iDp6MNY1fvOkmyLk7idqYAvVgCkriESlAc8kPvnVfGn5kxOpVcoLBxMV0CRFTbkduTBZKkqfpesTCy6bIrAM+f/eNI2K404FTpSfCdkdagNI6fCIGSf3LheKSqorQ/vbYORdxoRkDRX2o2Q6WtXj8o6NoSkrRaARD5WSvx1emp2KMvXAw2yzwg8J2zBsDRPwoqgHMCGL/dBOQR2AcSthm00x+I303u6AMFz0hVv9v3/aCgO4OhS0Gw2j6hewvYeTOnA56Kwz6pg2dRUP8jb+9crGeLwbyj6Jcy06+AHSeabkCl3Xc71byH7WWZcWfP4u7GsdeFWrsk/G+S9BjwnEniaJ8k0A+A5zxJet/R5J316YAC2k8xmD8VwDfGGAXPqusbFytCGIYegP/X9NE6WbZQCMPBZnORHo3E5KMInjGiWWwPHfhlATDm4Hffzbdq9R/XlIc1c86h/2b0/7facKmzbrBSQZeW5j56cc+hIAgCA+j+jz/7cMQri/EE2x6g/+eVzyFpqpcOjcixnw583pyfP1EaGkKq559/cW1uLnzh8I+7g9GLt3x2cH9Wjgp+t+wrZvnNlIjQbMV20wXrvQ3qzT18y+07Dv/621Fjbd0zzhWLxWLwy75vf7jtrjtuXDsyet70wmyWWYcRYUXu3vJrNaeQWatxlrpNa0e9S8JK86VHdz325VvvTRXCsBXHcV2A4ahaHW7VapVLrr9mw+Nvvzkerhu59kD9GLO1BeIkdcsPJ6g6CQJfhssVLl99IaV6PPP85M6n9j757L5CuZzFjcYMUBegBAyE5fKapNEYBAZ3vv7y3Zu33Hq7VosXUYiilfKvxrELWu7Yke9/+uqJHQ/snfl5ai4aGEhbzeZfwAJwUoAAiIBKEASrVHUoyzIDDN2wdevoVTdfvy7VVDq3sMtT7ByhKXB06vfjn7zxxh9pHNcA8aJoybZaC8AJoAbEkvcNPlAAykC1WKlUk8XFkrXWy8PFsPzjSn6hhUSlUmqTpJFlWT0HawCLQCZdE4qfK1nMQQf8YrHke16kqn4XoCxHTQactdZmWdYiy5ZyoA5YDGSA697MAB4Q5mqW8meUw5vOP14uwBwiyYE6YEkHDtB/AEND91mgQYNlAAAAAElFTkSuQmCC",
    "primary_pressed": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAE+ElEQVR42tWYTWxUVRTH/+fe+96bmX7MtEDDNxjGasEokEbE+MEGEl2ws0tMDCZIYtyYkJiY6Rgw6IaQuDCwcGM0lIUhMYpRg4oaPkQQUiJaS21L6QczdKbz9d68e4+LvinT6nLaGc/LycxL5uX+7v/O/57zLmFB9DHLHiJduT/Jw+3ZkSzQitpFFmhdtxZRRDOVsRLMohdgIuLqn9LcN2ZiAETER+/2b3HC9r6C6z7rueU4WIOZqFZ8BGaSCkrJ8Ug4dMn4fOrN5Z1fA0AikRDJZNLMB6yCe3+iP+ka/Va66KnJqRQK+cK8edQGEDDMCIUctC+LYWV7DCFBfem/Rg8e3bE7lWAWSSIzB9jHfbKHesyRsesn/FBo/6+Xf+NCsaSFFEKQIIBR+yAwmI02Rkiix7c+JmOW/GXmzvCL72574V5vby8lk0kjEufOqR7q0UdGriT9UGj/+fOXPNcrw7ZtJaUUREREYhGSSJAQlqWUICkvX7rm3Su43S0dq0/t2rVLfgcIAEQAKHHzpy2qrfXq5Ru3yCu5QkpBzDVf2f+OYBwCoez75Z07t1tievq1ROfTH76USNgCADutTa+kiq7K5/IspSTDDAbAvAQJgJnBYBiwuP33KMO2D8TjcefqxYskXj9+3Clr/fzExBSEEIIfPLWECbBhKBIiNZVGGXjkiQP7Ng+cPavVkDe5Ouabh/IzeQgCsTGoVxCBPNczLGVoxaYNXQBuqtzoXTv4J8xOhlC/qFq84nTGBhBRhfsZB2xonuT1jGB8L19wAISVly/Y1YaqJx5Vje+7rgXAUb5XVsxM3GAKal9LAJYyWot58tWZrzI+MxMAocAVW/DcVV8BA5VmuUjNk7ZRlrgKQTUiX3UINHg05hIvBJwr2EHW2yT8v1ziRlIQzHPSiYUbZOOapNoojWaSB0ZpvH1QzS+CDVSMG72SiGpAArjRajGxYQBQQgjBRHL2XSQApDpvMwCEZUsAUOk7E1kyOu2EQ62FXGG2v+H6wSklCdrXEwODaQBC3LnWn+J88UbHyhWsfd8QaIlfOWeTAGhtTKwtCqX15IW+M0OwLEsA4D9++PnLtas6SEoJZvMvTy9FEhE81+X4o5soNTD0vZvKTEdiMQino8M5/cbb54pjY+e7n+mWuZm8P3eqtETKCSLMZHM63hWXLTCTnx16p0+FleVnMiVpGxMW4bA1fOXG9Sf37nlq2fo1K0Zuj/pGawgSICJaTMf6ZZ9LpZLp3Pyw7Ny4Jv/tex8c7v/imwFph9xyqZQlAG1O1GlzM27Lqq1dG1/95ETCRFu33fp9EFPjU/BKrpk9Y6qlcwhsDFm2RdH2GDq74ogpMf7V4WPHfjz58aVQc7NfyuXGAWQJQARAk93cvNzL5VoBtL780fG963d279FSbtBCOoumoO8bR4qx9J+DFz49eOhM6vbwpNPUVHbz+SkAaQAzBMAC4ABosSyrnZljvu8LALEtu59bt37H9lWm7BNzDQ9FDKBCNu4NDt2/evrzkXK5nAFA0nGK2nXTAKYBZACUKKgqCkAIQDOAaLilJVosFCLQWgZ+EYvQ3FZOIMmJRMra83K+72cDsByAAgCfqjprFSgZDkCblFIRFQo5zGVVBUg1AAOgjNZa+37JhY9iAFQBKwHwARha0P5LAHagZiT4dAJ4UZlxjdoVE0B4AVAFzKvAAeB/AN6rkWuE9o+eAAAAAElFTkSuQmCC",
    "primary_disabled": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAEEElEQVR42u2Y32scVRTHv+feOzOb3W52k2xirFopBIIp+CS0KpK3UBSKJcZHH9QH658gSIn44n8g/gXaPKggWJBSFhGCidRfCNp9qLWkaZpfu0n2x8w95/iws3Eb+7hpttovXGYG7sx85nvPOXPvJRzQ3NycXVhY4M71zFtzw7Uaeq7BQaBQQ3X/XRcvGszPKwDt7kf3OdcXZ2dPIcQbwvKSeJ5QKACi3uGpEhGMMavW2e9V5bPvPv38my5QOQi1D/f86+fnVfQ9771rNZvgxONQpIBxBmEmgzAKYYy5lKxX3126cmUDgAEg+2DpsMrp2Vc/Mc68vbW2ruw9E5Eh6qVz/2JUFREiokJpxDprlhs7zZd/vHx5PWUTmp6eduVy2Z957dwHZN3767fvxEQUHCbY/cTMcbE0HDprry7e3Z6ZBlAul5kA0HPnXzllXXCturFJwmIeNFxHIpKMPDYWcJJcWPriq4+npqZCA0AD697kxDuOEyWAoIojaqa+s6vGmncwgSiOYzITZ89GojrdqjcAIoMjFBGZuNmEqE5OFJ+dqlQqbOKVleMictJ7j6Ma2i5AEmYlokyYLz4DwDrfaoVoG3xvhTwidRi4zZV1Po4jdMfdkRO2GcT7CMCAYe9D9KGEJQAQGRVxgFK/AaqqBRAYVTXoSykBMA6autdPMdhGIQDkurOnn7K4oz4d3ocI0N079v1SB/UhdPBRkvy3YvBRmfk/1kFVhfZBDLY5/rEuPZD2m3NE7YpjtN1s/wGSBQATNxo1gm5a2x+MZAypKDdqtU0AxtS3tzfEyy+Z7IAKsxzhmhgqIkEYgqBrd278eQNAYABodXXt60wuS93L4gcVlPu/WCIws+aHCtTc3Stzi7eDbAATRVFUWfrhaqtR/3ZkfMwmSeL1wM2H2ToZ4eOE80NFS0RrleVrl5xzQVJPmpaZB8IwDHbWt34unXjyzEAuN1rf2fWqABk6uIfYewdFVJglP1y0ufyxvVu//v7h1spKxVrbEpGaBeCYOWrV68nW6trS+MkTk/mhoSdUlThJKI3Lnip9HoiIwkyGhsZGTZSJVm/+9NtHt69fX3bOifd+A8AeAcgCyCEMS4jjQQCDky+cPpcfLc0Q0dMgRO0N1h4HHgEqImTNSqu6u/jH4tKXzb29NWttwsx3AWwC2CEAAYAIQB7AMIBiWsCLxePjTxVKw4+zCBmYniEKBMY4NGq1rY2bt/4SkSoAgrUNMG8C2AZQBdCkFMYByAA4BqDgnCt477NoF/BOH3MICUwAKHVtF0AtBdsFUAfgqWvS4FInB1LQHJzLOiBSVdcFSD0Aa+9uEDG8bwFopEAdsCYAD0DowMzGAghTN7PpMUrhTeeLewWYQsQpUAcs7sAB0L8BHALhYt5lFtUAAAAASUVORK5CYII=",
    "danger": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAEO0lEQVR42u2YT2gcVRzHP7/33uwku2l2jU2xDbUI0WqLJ1PoRXJSakFv8eihFLS9efVSAl68ehIRL57anMSDgpUierBaaK2XVkJbkZY0aZLd/Nvdmffez0Nm6zZ6EN0kK/Q3PN7M8GA+8/39eX+ELTY1NWVnZmZC5/nd41Mj0KDXNkyVowdpvFl86xznzDTTCmj3OOm+180XevbY60ct+pbX8LKPYVwB1UfG/icTQQWwxsyl4n5UI+c/vPzF15ugmGmIWwE7vZ499tp0iPrehs9dI2vRDvmW/+gBIKAoibEMlQaoJgMkYi401lpnP7vxzWI3pHS5NZ6ZOPFxxJy+VV/QdvDBiBgjImyTqaJBY7Ri5FD1STto3ZWWXzn56bXvH8gmWzSTk5NuZmYmvP3SiemIOX1jcS7zMZIY64wYAyLb1UTEJMY6EbGzywvZWp5NpHbovICdZNJsRgPIqYlXjibqrt5qLIrXYAwiys6aAD5qfnhkNInRn/nk6sWPjhw5UjKAlnCn1n3mWiFTAYno7lwSzf3mmhqx74wznmZZJubE+HgaVScb7RZGxOy0cg/jEbAiZjVrETQePjRePjI7OxvMemYO+BieaYUc2caE+KcFyMegigxUbfkFwLqmz0pF1qOx5xXl32Q2AK2YlYCya/k8Lerz1iK+i86GPIQUGHR5CKXO6/7Bg6AhAVITNLrdd+xfLapaIDGqauhDK+Z+47RQr1OLdt/FHQYVQNwjzu+nICzM9Tkf/Rl/f6dgf2mo/x8XP06S3inYp4h9mcWP6+D2KKiKah/MxaqFjPYRBbWfVNOuzlhVg2K1v+AQIxbA1TO/guhSYuxwO/hdD0orRgQNyxtrS4AxCxv1xRDDL7V0UIPGKA/zeWeboESNsZKUEJi/8eC3O0BiAL27uvjl3sHKJnvX7mpH0LSzkxPyGPTAUFUa7Y1v2yHUy0mCSdM0vXjr+qVm3v7uudo+28xzz5/L7O1vgEFo+jyMVWo2NW7+0p3rFxwu2cjzlg0hDJYoJXOry9efHx07Xk0rowvNVR9VETHINm+ogkbNYohjQzU7Vhlev3Lv1/dv1+dnLbYdiSsWcI6Q1vNmfrcx/9OL+54+vL9SHfNEyYIXH0OMqPa6BVWMiAyVBuTZ2qgZSQfnLt+9+cG1+3euOOeij34RWBegDFRKsDeDYWD45PjEG0/tqb0alUMK6TZW5eiMubfSWv/hq9s/f77aWp+31uYhhAVgCVgVIGETYg8wAtSKAl57pjZ6cP+eJ/bHiPTyCBjAGEO9vbZ8c/He7zHGBiAW2wyEJaDO5sF4SwoYBwwAQ0DVOVf13peL+aYzxmxDTRZACtXWgJUCbA3YALx0LRpcoeRgAVpxUMa5VFVdF6D0aLKIEiR4fBtoFkAdsBbggShbVjYWKBVqlos+LeBN5497BVhAZAVQByzrwAH6B4gr1imR9zeNAAAAAElFTkSuQmCC",
    "danger_hover": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAE1klEQVR42tWYXWgcVRTH/+feOzOZTZpNYhLS2NpaI6UJaJUiKkgKRak+WKRNHxW0Dyq0KgiCD24XfBLEBxGKDz4oFNtF0Ac1okVq/azVgilCbcTW2nTzuckkuztf9x4fdjbZpH0zya5nucwuOzC/Oef8z73nEFbYyaEheTCX09Xfw89kOjzPQytWzzwAm1pb8YA3MEe5gxoAMpmMOJrNMgFcey/VfmcwCMS5/S8OOLbzZCkMHwp01MfMAIhWD5FZEEEJlW+xnbMMPrHvwze+rIJms1mzDJCTKwH80dDLWV9Hr06Viur6fAHzgQ9aTbbEDDNcy0Z3agNuTbfDVfbJsen884dPfTCdQUZkUYGkmrCaE/tfejcy5tC3Vy/xgu9rKYWQJFafbgmStTFGCUH3bdomO9zmc/mFwmNHht+bOgqiLGBEZnBQHczl9PEDL2RDYw59MToSBlGIJstSioSgSmzXZEki4SilBJH85vLFMD8/t6unJX1iN3ZLDA6Kal7R+08cGZBE589c+YP8OBKSBDHW1whAoHX08B39FmCee+rjd45l+odsAYBtKZ+eLC4oz/dZkiADrsMHAIy4OJVnKeSzfX19zk/heRKH9+51YhMPXvMKEIKE4YpqeB0XuCIaRUqMFz0Esd7+aFdf//DoqBY8VuwNYn27F5YhiIhhkvdZv1V9HhGTH4ds2DR1Nad3AJBqPCjb1eLIDDChfsZLVboY+DaAlJoPfYcB4uRPZtTVqs/3o8gB4KpyHNmL+Kgz3SIHEJnYAuCo2GjFzLSYtGgMD2pjJABLGZYCi6nK9QdckigBEIqZCSt0Vf8AA1ThIrXkWq6suod4eZ4JNLip2uRsJJHcCNgoIuHlFP+nEDeQSGp8p2rl3Uhl5iY52OiADRfiBhYJ38yDaKC9+IYQc6MVal4BSESMBvAf18iVqdJYKgEpGCxN4r56IhIAkwAokhIAxGTZ84gx41oONJt1bpeWt04GDEsKAkj/403OABDi0uy1aQ0z0tvaxpHWhgh164ojY8wtbgssQROnLo9ctgBLAOAL+Suf39nRTUoIGMOLfTHWqSdmBgiEIIr47p7NNFGaO10MgtmUlYJIO47z9s/DX5di/8yebf3SC8oxkuEJr0tgASEIs0FJ39WzSbY3uRPHzn11UilllaOSL4W2XdcW1sWp/G97tg3c392S7vpzejyOjIEgAq3F7C2RBDMQGc2lKDQ7e26T9/ZsLuZ+//71s2Ojo01SBr4xHgFod+C0Bwg2bG3r3vra4IGMMbjn1+t/45pXQDmODK1NQSZbKupMtWDnxi3oclP54yPfvfXp6C9nm5SK/TjOA/AIQApAs23bnWEYtgJofeXBfY9v7+x9JDJmS2zYoTWqeQSYlGWNjRcLP775w2efTBRnJxwpo0DrSQAzAOYJgAXAAbDBAjoYaIsre3Tbrt6+zTs6ezdqo2nFuPi/DS4BWFLh+kKhcPqvC1cjY+YAkJSyrLWeATALYA6AT8mBQQFoAtACIO0qNx3G5ZQGZAIm1uBgkTgR5Egn0jpYiCvz9TkACwBKAGKqOdWoxJNuAtqslEopwGFmVQNIq7KjAUYT6TiOAwDlBKgK5gOIASzLf4GKx+zEm6nk6iTwovrGqwWYQIQJUBUsrMIB4H8BrXqlqn+aNGoAAAAASUVORK5CYII=",
    "nav": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAECklEQVR42u2Y32scVRTHP+feOzvZzWbTpo3YlFKUQG3y4EsfKlXyVsQHQTDYJx+0D+qf4IsU+uJ/IP4FtnnRJwURERGrLSjW3wSsFtO4bTbJNtnNztx7jw87a5MogrBppuCBy8xl7sz9zPecOffcEXbZ/Py8XVhYCIP+zNmXJ2i3GbY1Gg2OjbfX7831hoELCuj2cfIP5/r4mXOzwdgXNfqnovfT/XtEhgWnqIoIInbZ2uRL1XDp28/e+XAbaNwN9Rfc7JlzF2IMr/s8c72tDsHn7JUZa6mkVdK0hrX2ct5rvvbj1Y9WAAPEe2Dz85aFhTjzxAtvA+fXWrc0+DyIiBER0T2AE0AVVY1RxEjj4EM2ccm1Xrf9zOLXH9wphkQzNzfnWFgIs6efvwCcv9P8LQshIMY6xBhFhD1oiggipj+P2NWVW1kv752qVMcuAZa5OTOIK3ns1HOz4pKv1laXRUMwyPDi7b9YjDE/NHk0gfzVH668+9bMzEzFAGrT5KXc91zwue4XXOF2s7mxruBegen0+ywTMz39dKoxzvW6mwjGsI8mIibPusQYT0xNT86wuBjM3WxpKoT4SPA5Igj7TBhjUERGRiqjJwHrvO9V+snxbzlyn6zPEEKvAtRc8FkKSKn4FGLMU6BqYvAVSmgaYwKkTjU6QMrlYFCNFkgMqmb3xZKYAMYoKpTSxyqAuB2RWaavZFBQlE+5nV33bxf3FdCWVcHdNWPZAd3O0NQSeFgfLAX/BxxaDFK2xfjBU7CkEppyFjIMKkAcikGxZdNPRCyAiVm3LULLGFsKRDFG0Bh6m+0WYEyns7aC+uvpSE01xrij8rrPTWOMSZKC0Gz9ceNGv6IGba8236/W6iJithfd992xMQatj02I7258EkJvLUlqmDRN06XFLz4OWffTg4enbPCZ3wl5P5oQfBbqYxPWWtNcWrx6GeeSPO9s2RBClUol6bbvfHNg8vjptFqf3Oq0varSV3RvN/OqUWP0sT5+yI6OjW/evvndxfbq74tY2yPGtgUcIaR5r5N3WstXJ448eqLWmDiqGiUGLzHGiPZ/lA2z9QUQqaRVGZ942IyMVJebv15/c+XWT9ecczF6vwJsClADRqFyGLIG0Dh+8slnR8YmzwLHUdK9S8UajbFLWXf9ys2fP38v39psWmvzEMJtoAXcFSABUmAMmAAOFAn8QOPQ1LFq/fARNMrQXW0M2dbm6mrzl5vEuN5/vu1CaAFrwDqwJQWMA0aAOjDunBv33teKncFgjNkDIQWQQrUNoF2AbQAdwMu2Jc8VSlYL0FFwNedIvarbBijD8LCFGIIE8D2gWwANwLYAD0TZtS5boFKoWSuOaQFvBm88pBCMBURWAA3AsgEcoH8CWiJUMuUba80AAAAASUVORK5CYII=",
    "nav_hover": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAEkElEQVR42u2Y34sVZRjHv8/zvjOz56z7S4+4arqom9IuZFBRIbFdhRgIEXrZhQil5D/gzXqgoogiuoqKLuoidC8iiDIqTLwpXbFfmuKaovljf5zjOeOeHzPzvu/Txc7Wae0mPLt7FvrCw8www8xnnuf7vu8zQ5ijXbuOqJGR3fav4+H3lyMMAXSieQrR2bkO4SDKI7tnnjU8PMz5/CEBSBqvpH/siwBE8tz+twbh+c8ncfSkSeJ+gQAi1DxAEiICa30raMucdE4Of/rOga8xQ8rI591cQAIEAMmzL72dT+L4YFgu6rA4gahemfMeTZIItB9gWfcK9OR6EbRljoS3b+z/9uPXCo2Q1FBWt3Pfm+8lJtl7+dxpqdeqVilmYpXCN1sEESfOOseKqW/zVtXR2T0a1aZ2HP3w1SnQIQLyjoeGhvXIyG6784U38saYvefPnIhNEsMPAs1KMxEREc9DEDEr9nxfMyt16eypuFScesTLrDgMekoNDX3HAIgA0DN7XhkkzzszdnaUTBwxKTXjx4UUEayJk81bt3kasu/zDw6+OzCwy2cAooO2PWGpqOvVaSFWJE4ggoUPBx7/43cBqxf7+/uDOD5DvH37gSCxyVC5MA5mZoEAixHioLTi6XIBiUm2dPc9MTA2Nmb5RuXWGmuSDVG9AmJe+NLOqbNJYnHOtWWX9zwAQHFUC32aMzm2gqJ61QeQ1XG9EgiEZn2w2JK04iaOAwAZbZLIbziN+Znz/hMiAMDZxAMQsLNWz89ScY+YzikAHos4RgtKIASAtaRNQEt5cGaHAFBLZq9R+u4Bsqjz4F0MSySD0oIeXFoZbBkP4q7nL50MtpIHZSll8P9Bcq+DpCU9CPm7tPyv2C0gopkun6EUC6BEWouRmBUAcK1UDJlQ9IMAIi5tXRfpyw4OSikCwZYL40UAzKXJKwUR+0tHT06sMa7RjwsZAGCtcZn2LmjmiWvnTl4B4DEAmbp24cvcqvuIlYY4WayawiRGVq/vp2pYOB5FlZKXzYKDoCs4/c0nx0xUObFp4GEV1WsGRCBaqM8UAjEjqlZs7/pNKpvNTPx07PARrbWXVE1dWcsZ32evdPPqz30Djz7e3rViZXH8unHOgIkxX6SUTh7OGkniuuvt61dr122snB/96uWbl38dU0pFziWhAoy2WgfV0mQydf3iqfsf3LYlt6ZvrTGG4qhGxiTOOSfNDHFOrLUgVtTe0UMbtzzEuZWrbl04+cXrl348Pqp1mzMmLgCoEIAsgHb4fg5x3Amg87Ede3b29G542lrX50SC+VosiOB8z7tRDae+P3X0o88qdwoTSgWJtdEkgCKAOwTAAxAA6AC85YB0A4YBdPduGFyXW71xtXOOmvsL2IG1j+nS5O2rv/1wzTlXBkBKqZq1tgigBKAMoE7paqIBtAFYBqBL60yXMbUsAJXaheehsZD03jSTNTsNmDAFmwZQBWCoYcnTaSYzKWg7tM5q6EBEdAMgNafAcETWGmMiALUUaBasDsAAcDSn9VIA/DSb2XQbpPA8+8bNAkwh4hRoFiyehQMgfwLbMC2QMSo2gwAAAABJRU5ErkJggg==",
    "nav_selected": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAEzUlEQVR42u2YXWwUVRTH/+feOzP7Advlo+Ubi1QJFERNFYkhRRPwI4IPpn000WgiJjxoYkxIzFLjg4kPJmoMURJf8IPyAAYjqFHTEA1gFBQjaostFmgpbNud/ZqPO3N82F36oW9u2SXhTG5mJrnJ+c3/3DPn3EuYZh3d3fJAZ2dw7f377rm4kAESqJ7ZQGLpMtgb7cwBKvlKpVKia/duBhFPnkpTnpkBIt720XutKqKe9PK5TbrgtDAYBKaqATIxiKAsc9hIzDpJzPsPPvHsVyiRCnR1hVMBGQSU4B7/ZE+XVyjsss8PKrt/EG7GnvoZVYNkqFgUs5csxpxVt8JqaOjO9fU///Wu19OTISUAdLR2y9/WruVt+955383YL5z77AtKn+0NvHweHAQIfX8Ghoafy3N28GKQPtvLkWRiXXz50geb2u8/9PfLrxQACPT0sGpPpdSBzk792L63X/WyuWfOfnzQk6ZhmPG4YmaAGTNlpCRJwxDMjHOHv/SaH9rclrxtxX5s3ry1HUAPSuuKtux9o1UJearv4Oeki44QUhLPINh/whJBu66/qmO7IWORHUeeenHPmlSHKQBwJB57OjswqJyxcSZ1/eFKaQCAIS7/dIYBeg4tLZZ34hSJh3futHTBaR/vPw+hlOCQwVyDEYYgQ4nsxSHoQnHVHY9sXNN3tC8Ql3h4sXa9FW4mC5KSUAP1roVZCNJFh0PfjyQbF6wGIIV72TYrCqN2bJjinwE3XzABxJSXzVuln/S0STWRcMK/dlwLQFTpomuWuEpXrWXksv/Q9w0Algp1oMBM19jqJMwcBBKAITgMBerQmEEAhGBmQn0SEgBSU6StoxBXTE1enPWTJPxvwHpVsC4T5IYCnFiD5aJdy1o8wTGh3c0QVy3EN7P4fydJnXUzN1iIpx031EmzwCUFhRTMLDnk2nfU5T6rtGdWEgBU8cqoTSRGjXg04eXykIpqx8gMYRpEQgT2haFRAEKM9w6kCeGZxPIlHHp+CFGb9pAAhL4OY43zIC1z5Pyx7wZgwBAAeOTX3iPzW28nYRjgkKcmzPUaQiBwPF50z3pyro71BJn8uBGLQVgNDdbpdz/4NvC8YysffUC641lNRCC6PkoSEYQUcMfsYEHbOhlrmj/y894Pu5VShl/UjgyEiJpCGOm+/l+at2y6L76wsTH9+zkdag0SEjRTpFRK1MD32c8Xw4Vt6+WSjXfn/zx09LWhH073SSnd0PdtAjAHljUHrjs72bysecOunanA8e66dOIU7MEh6KITztSeQ5omxZrmYdG96xFf3DT8x/7Db/515JuTKhLR2nGGAdgEIAYgDtOcD89LAEhseGnH9mTLiq3adW8JPd/CTIjIAEkRGrNil4qXrx7/8a29n+ZH0iPSsvzAda8AGAWQJQAGAAvAbBjGXDAnobUAkFzYdueyuatXLgp9TaKKR8AhAKUU7OErYxd6jg+Gvp8BQFLKYhAEowDGAWQAOFSuJgpABMAsAA0qGm3QxWKsfAJbmSOqryEIAEnL8oMgyEFruwyWA1AAoGlSyVNlJaNl0DiUiimlLGZWkwCpCmAAEFIQBFprF0CxDFQBcwBoACFNq8sSgFlWM1a+W2V4UfniagGWIbwyUAXMq8AB4H8A0Uv8ENm8IR8AAAAASUVORK5CYII=",
    "nav_focus": "iVBORw0KGgoAAAANSUhEUgAAACgAAAAoCAYAAACM/rhtAAAFGElEQVR42tWYf4hUVRTHv+fe+96bmf1tuwtrq7m5ZaZlK0YmyC4YEkJCWy1FECJCGUn4X0U0O2VCFElFFPmfIOkalRZpLGIphO4KamkttuW6uj9yd2fn98ybee+e/pg3uSsbBI2743kc5g3cmfd533POPfdewg3W1cWyo4Pcwvfd53leLIaiW2UjULUA0Q7KPysYZNHZCSYinjqOrt8yMQNExG8eji/z+3zPJWPhtan4ZDODAZ469n8agYkELF/ZaHl1fQ8z7X/lEaM7DxoUoVBITwdkJkYebuf38VA8Mv7a5b4eNdDXi1h4FEQEcBHlI4C1hr+iBvObluPuB9pQU9fYNXTxwosfb3toIhhkEQqR/gfQC6sOfTP2WWRieEv33nc4Mj7sKtMSUhkE5uLHmAjaddnJ2dowfdTa/pJctGTV6fGxqxs+3Nwy3tnZSaFQSItg8Jjq6CA3dGgsFJkY2fLFR9uz6UQUZZXzlGn5hRCKhDSK70KRYVgiUFatpDLl4T07shfPHV9VV79wP7W1yR8AkX8NgF7dN7gM5J45tPt1SicjQimTNOsiJt2/GwMgEIgImUwi1771XaOiunbrW+2Nnz4VDJoCAAcqyjcP9PWoyPgVVoZJml0APCtX/jk6n+KsxdnjXzK0fqG5+VHrzKlTJLZ98J1lp+Ktl3/rhTJ8gjXD+92sOmsNw/SLkT/PIxGbXLLiiSfv7T9yxBUDg/3z06l4U2xiBFIq4ptREP8x2EJIyqTinLWTvrr6pqUApEiMXjGJiJloLoSb0QFCOjlpAgioVCxsMXN+Kik45kpFoDClZdMJC4BfZNNJEyVoTtY2AFjCydkKYCo1QNd1JABDaa1FQVn2CrgEIgxmTQCEQv5mxlSdq2ourA8AkECJm5oGXkICQtwAWApsM6W/QklKyCUeYp5BwVIK8VSGW6mKebrP9Ux9yylYYouZWzEHS66VTAMkBuh6eLkE0Ly9hxJCCGYttevmzyTmUDsCoDWDmSFNQwKACI9cjkmpwoHKGmjtzCkds4bpC5BSpjt6qS8MQIih389OEOGXBc33c87OaJEfOetOTMjZtr6tYRH85RXXerv3DsAwDAGAL509cXjpg+vIsHxw2cVc7PBICNiZJLe0tlN8fOhHOzoRCQSqIayqeuvAe88f007uxLqnt8tY+C+HQCAxOzMQEUFKA5GJEXfF2o2yYeFd175+/+UupfyGk45mpCm0X/j9xtULvT+veWzL6tqGxXX95044TjYLKQ0IkvkDnKJfAmCGY9ucik/qltbH5er1zySP79+149eT3/ZLn2nnMpkYAaixrKoa245WNCy+b9Gmt78KJuPRltNHD2D4j/NIp2K6+PVAYNZk+AJU29CElW3tuP3OpaNH9+zc9dPBT3qUr9xxMolRADECEABQZprltdlsohJA5bNv7NvYeM/K9XYqcYedSVk342yQmaGU0hVVtcORscGTn+/cdDAyOnhNWmU5106OAQgDiBMAA4AFoMIwjHk55mo4jgBQvezhDQsWLl/ToHM5Yiri3llrKNOH8aH+ydPde6/oXC4KgKS00q5rhwFEAEQBZMjrxwqAD0A5gCq/v6IqnU0F4LrSmz/FTejb7P03WVYgZ7vZBBwn5oElAKQAODRl0aA8Jf0eaJlSKqCUz8oxqymAVIyOpgDtuq7rOI4NOGkPqACWAeAA0HTDykYCMD01A96n5cGLwhsXqeVqDyLrARXAsgU4APw34vg4IjI0LxIAAAAASUVORK5CYII=",
    "checkbox_off": "iVBORw0KGgoAAAANSUhEUgAAABYAAAAUCAYAAACJfM0wAAACQ0lEQVR42u2Vz2sTURDHv/M2yebHpmmhtFKleBFRREURj3usgggeXv8AD/Wgl960IutiPQT0oIYivXmRsvkXvBQPmlPVS0OptF6KB38kJeluNvveeEgjSRpj1R79wlzevPkwvJk3A3SKmWzbiWGfklIaUkqjn486qAQQA8DsYy+lt+tmBRUAwz0hrTMzCHkxf6PaTgjUiu0Bt6BXrzsTVtZy/XptSkWRpaGJmKg7FWYGICAiayj3RkfRw6WFuZLjOMJ1Xd0BdgRwn6/N3D0UM9JvN9ZWJzfXy9BagXqY3WKMjh/GyTMXolTSvPyycOeVlJ5RLE4rABC2AwEQm/Hcg4218uRKabkR7NQ4DHwO/J1fWiPw+WP5Q/iu9Drmh41n0vESnid/ZiyWXVdJp2D5O7Urm+urnExlEsIwiIQgMcCIBKWtocTnrU+6Vq0eH/K/niUiltIzAEAA4HhjJK51lGLW1KoF768tdu8xK2JW2U6XAIC4GTKINP5aBBKG2gPerQXhH8RaU3/wAes/+ODBWqu9xTODkEFgADz4G/c0WcfdPe1m23ZsMT+znUxbpdHxCQr8epOIsB9rBL6ysjnOZLJfdBi+B0DFYutbi7GxMQaIiXHvxOnz+sjRY4lmM9TNMNTN5iBr6GxuxLhoXzKSmbT74slsRUpPtEdv19icvjk/xRqPqt+/ndJKAb95lmxueMs0k/mlwu2nfcZmSx0OMTP3/JxSbEVRAMT6L5S4MFQioVcW3Fu1XQ4PXDV/2g3tadarH3lfMXVkCevhAAAAAElFTkSuQmCC",
    "checkbox_on": "iVBORw0KGgoAAAANSUhEUgAAABYAAAAUCAYAAACJfM0wAAADQklEQVR42pWVz29bRRDHv7O7fs/PsZ04Kk6dlhJoVaSqB+AA3Kh7qXrgGP6KHpDaqj20PCwnIARIhVZcEL0CPgISHECW6KEyhwJS2koFhFoJqiYhcWoT+/3YGQ6OHdt5TctIc9nZ+bzvzu7MA4ZMRMiv1w2e0OalpudrNZ0UM8NQIhIA8YcinkLTbTabmErKmppCsL4m5+ngxljuwGg44K/cnnUnspXIxieY4yzHTBChESiRgACtdOx43vWo1V709zzf8EVUhYgHin3fVwBkYflWSdLp6y0jB1bX1yDMANGupcgrfn06mzlZbf5x8iLR9zUR/QaRBQCFY8cUEQk7TrWTNgfu3rsbhN2uRFEkURgmexBI2O3K8spy+GCzZSzzZV+WnHmAh0tBVx4sTSyb1O/3u+1iGAQg2kWqCEAEk3YRd7qwIjxXLNGElVfPTx38qa9aAZCWm0sxxJPxeiZASWuICO7fWEIq422tKSKtc8NbFQCkhYVku/AAICw9dWNKddrBjU8/x7en3sKdb35AKuNBmMEQuwO8lUnbUIZJOyBjtj9ABOOl0bh0FTe//Bq52SKypSLY2j6IHgHehjq5LNZ++xOd1TUYz4WI9KAfXcXNL75CbnYGxxfPYv8rLyLuBiC1AzMK7il1sXrrDr57s4IfFy8jav8LN59D49JnPej+EsoLZ7DnyGF01jcSoSOd13v7BGst3HwO04fm8FfjF1x79xPkZmd6x9+3F+XqaTx15DCCjRaU0bDMjweDCBzFyO4t4vg751C/8D7uXWuASPWgC2dGoLvZjnOQUog2O3AyHsrV09j38gvIP11Cubo7lMfa1ABAICwCCHoO0gpxECCVyaC8cBYcRnByWYStdrJSESgZe26v1evmXOG5h442jfxknizbqK+cowhKKRgvnXj7zGw9zxME8eqmpV8hQv22VsWVFSEikTi+WNAuFwrTjmVmy8xWhGNrOY4iZggP1rfcdV09V3pGa6BSKTzbrAGqPz5Hxmbln9snlJf5ILL2KIweNMaj2jsF9TdF4XsXJg99PD42B1n9gO/7avLtUy/ZOM7G3W4y1Bgorezmuvm5MjPThghhbNDv+NXgf1pNJDHnP2070CA9lAZ4AAAAAElFTkSuQmCC",
    "track": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAKCAYAAAC0VX7mAAABBElEQVR42q3SIU6DYRCE4ZndH3SDAYFpwwUAVYHANUF/hAvgqzG0N6gBwwUIdRhqCCGIutaREEItDnzp7iBAoAj9w3uAJ9nMEqU4hsNobXeOzKtjSXuQKgDE7wnkguRDxuJiNh1dohQnALR2Oqfuqz1IyAwsk5kDJCLmvdlk1OfW7kGh+VXGIiEJpC8lSgGS5pUp49BS2ZWkWhgAkA59lcpuRbCtDNbCfqDKAMG24Z8zQWOaC1LUVqSguQSNzWgDkgTJWuj3KCRptIG/vT4/NjaacF/ZJ80kLXeiV0ZzRsx7L5Obc0cp/n57fddYbz7RbA3AJgD762ODuM/4OJlNR2coxT8Bkpp8TDB5lKwAAAAASUVORK5CYII=",
    "progress": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAKCAYAAAC0VX7mAAABEklEQVR42q3RQU7CUBSF4XPuewFeQ9yDhD0QSFxGjSQ4dM4OLDtg7lAGRvbAxETiHozugbS0BfqOEweOjDT+C/hycy5Tya3JZva5vekkyd2pqq8QowdA/J5gdvK97sthv39YXY6fUskRAGbvr/fdi36mGHEqK5yTDz3QDPUuz1bDyYK3H29ppx+eT2UZ1USBdGeJUkNn9CHYIS+vjdA8xqhWGACQTk1UjFGE5l7QuCkrtsJ+oE1ZQdDY8M8Zwa0LPUFqWitS40JPBLcmcGlmpDO2Qr+fYmYUuLTHwWhd7/LMh2A+CWfv6JPgfAhW7/LscTBaWyq51XCyqItiCnIDsyMA/eU2mB1BbuqimK6Gk0UquS+nYIPYb/KpVgAAAABJRU5ErkJggg==",
    "queue_progress": "iVBORw0KGgoAAAANSUhEUgAAABQAAAAKCAYAAAC0VX7mAAAA80lEQVR42q3RsU4CURCF4f/cxXsxPhGFjyGRkgR7EuhdeknoNaE1l3egseCJCLsLu8dGEysjG/968mUyo5xdjMdq11s/psjT+cK9OwaA+D0rcLkZ8FE3vC6mes/ZhQBe3vx8e0fpDpqGq4oRFOB0pFzOtNJ664fhkNzUdF2HJYprQJs2BBQToaoYB8Hcxn0wAImi67CNBfOBzaipUR/sJ9rUYDMK/HNB4hATtmn7IjZtTFjiEAwbCYWA+qDfT5GQYRMWU+1OR8qYCCldf8eUKGIinI6Ui6l2IWcXy5lWVcUE2CtwBvyX5b5m91XFZDnTKmcXn7nPb2kFTpOEAAAAAElFTkSuQmCC",
    "app_logo": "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"
}

class UiIcons:
    def __init__(self,root,base):
        self.root=root
        self.images={}
        self.sources={}
        self.colors=palette_colors(base)
        self.native_dark=base==DARK_PALETTE

    def _data(self,name):
        if self.native_dark or name=='app_logo':return UI_ASSETS[name]
        if name not in self.sources:self.sources[name]=decode_ui_png(UI_ASSETS[name])
        return render_ui_asset(name,self.sources[name],self.colors)

    def get(self,name):
        if name not in self.images:
            self.images[name]=tk.PhotoImage(master=self.root,data=self._data(name))
        return self.images[name]

    def icon(self,name,tone='light'):
        return self.get(f'icon_{name}_{tone}')

    def set_palette(self,base):
        self.colors=palette_colors(base)
        self.native_dark=base==DARK_PALETTE
        # Zachowaj obiekty PhotoImage: odświeżą się także ikony w otwartych oknach.
        for name,photo in self.images.items():photo.configure(data=self._data(name))


def shadow_panel(parent,width=500,inset=10):
    # Canvas pozostaje zwykłym widżetem Tk; bez zależności od Pillow lub Qt.
    canvas=themed(tk.Canvas(parent,width=width,height=100,background=BG,highlightthickness=0,borderwidth=0),background='BG')
    canvas.body=ttk.Frame(canvas,style='Panel.TFrame')
    window=canvas.create_window(inset,inset,anchor='nw',window=canvas.body)
    def rounded(x,y,x2,y2,r,**options):
        points=(x+r,y,x2-r,y,x2,y,x2,y+r,x2,y2-r,x2,y2,x2-r,y2,x+r,y2,x,y2,x,y2-r,x,y+r,x,y)
        return canvas.create_polygon(points,smooth=True,splinesteps=24,**options)
    def resize(event=None):
        w,h=(event.width,event.height) if event is not None else (canvas.winfo_width(),canvas.winfo_height())
        canvas.delete('surface')
        for offset,color in ((5,UI_COLORS['SHADOW_FAR']),(3,UI_COLORS['SHADOW_MID']),(1,UI_COLORS['SHADOW_NEAR'])):
            rounded(offset,offset+2,w-1,h-1,16,fill=color,outline='',tags='surface')
        rounded(0,0,w-6,h-8,14,fill=PANEL,outline=BORDER,width=1,tags='surface')
        canvas.tag_lower('surface')
        canvas.coords(window,inset,inset)
        canvas.itemconfigure(window,width=max(1,w-6-2*inset),height=max(1,h-8-2*inset))
    def measure(_):
        height=canvas.body.winfo_reqheight()+2*inset+8
        if canvas.winfo_reqheight()!=height:
            canvas.configure(height=height)
    canvas.bind('<Configure>',resize)
    canvas.body.bind('<Configure>',measure)
    canvas._theme_redraw=resize
    return canvas


class UiTooltip:
    def __init__(self,widget,text):
        self.widget,self.text=widget,text
        self.timer=None
        self.window=None
        widget.bind('<Enter>',self.schedule,add='+')
        for sequence in ('<Leave>','<ButtonPress>','<Destroy>'):
            widget.bind(sequence,self.hide,add='+')

    def schedule(self,_=None):
        self.hide()
        self.timer=self.widget.after(650,self.show)

    def show(self):
        self.timer=None
        if not self.widget.winfo_exists():return
        win=self.window=tk.Toplevel(self.widget)
        win.overrideredirect(True)
        themed(win,background='BORDER')
        win.geometry(f'+{self.widget.winfo_rootx()}+{self.widget.winfo_rooty()+self.widget.winfo_height()+7}')
        themed(ttk.Label(win,text=self.text,background=UI_COLORS['TOOLTIP'],foreground=FG,padding=(9,6)),background='TOOLTIP',foreground='FG').pack(padx=1,pady=1)

    def hide(self,_=None):
        if self.timer is not None:
            self.widget.after_cancel(self.timer);self.timer=None
        if self.window is not None:
            self.window.destroy();self.window=None


class ScrollPage:
    def __init__(self, notebook, title):
        self.frame = ttk.Frame(notebook, style='Panel.TFrame')
        notebook.add(self.frame, text=title)
        self.canvas = themed(tk.Canvas(self.frame, background=PANEL, highlightthickness=0, borderwidth=0),background='PANEL')
        bar = ttk.Scrollbar(self.frame, orient='vertical', command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=bar.set)
        bar.pack(side='right', fill='y')
        self.canvas.pack(side='left',fill='both',expand=True)
        self.body = ttk.Frame(self.canvas, padding=(16,14,16,18), style='Panel.TFrame')
        self.window = self.canvas.create_window((0,0),window=self.body,anchor='nw')
        self.body.columnconfigure(0,weight=1)
        self.body.bind('<Configure>',lambda e:self.canvas.configure(scrollregion=self.canvas.bbox('all')))
        self.canvas.bind('<Configure>',lambda e:self.canvas.itemconfigure(self.window,width=e.width))


def format_media_duration(value):
    try:
        duration=seconds(value)
        if not math.isfinite(duration) or duration<=0:
            return '—'
        total=int(duration+0.5)
        return f'{total//3600:02}:{total//60%60:02}:{total%60:02}'
    except (ValueError,TypeError,OverflowError):
        return '—'


def read_queue_duration(ffprobe,path,cancel):
    """Krótki odczyt metadanych w tle; nie dekoduje filmu ani nie zmienia pliku."""
    raw,_=preview_command([ffprobe,'-v','error','-select_streams','v:0',
                           '-show_entries','format=duration:stream=duration:stream_tags=DURATION',
                           '-of','json',str(path)],cancel,timeout=12)
    data=json.loads(raw)
    require(isinstance(data,dict),'Nieprawidłowe metadane czasu trwania.')
    values=[data.get('format',{}).get('duration')]
    for stream in data.get('streams',[]):
        values.extend([stream.get('duration'),stream.get('tags',{}).get('DURATION')])
    for value in values:
        result=format_media_duration(value)
        if result!='—':
            return result
    return '—'


class ConverterApp:
    def __init__(self, root):
        self.root = root
        root.title(f'Konwerter Wideo {APP_VERSION} • Windows / Linux')
        width=min(1460,max(900,root.winfo_screenwidth()-64))
        height=min(930,max(620,root.winfo_screenheight()-100))
        root.geometry(f'{width}x{height}')
        root.minsize(min(1020,width),min(700,height))
        self.entries = []
        self.queue_history = []
        self._checkbox_pressed = None
        self._queue_save_error_shown = False
        self.session_dir = Path(tempfile.mkdtemp(prefix='konwerter-sesja.'))
        self.session_log_path = self.session_dir/'sesja.log'
        self.session_log_path.touch()
        self.vars = {}
        self.job = None
        self.job_dir = None
        self.worker_thread = None
        self.events = queue.Queue()
        self._duration_cache = {}
        self._duration_pending = set()
        self._duration_entry_keys = {}
        self._duration_requests = queue.Queue()
        self._duration_cancel = threading.Event()
        self._duration_thread = None
        self._duration_probe = ''
        self._duration_tool_after = None
        self.running = False
        self.current_ids = []
        self.current_index = -1
        self.completed = 0
        self.started_at = 0
        self.last_event = None
        self.last_result = None
        self.closing = False
        self.destroyed = False
        self.settings_widgets = []
        self.pages = []
        self._theme_editor=None
        self.drop_available=False
        self._drop_hover=False
        self.drop_error=''
        self.progress_rows={}
        self._profiles_window=None
        self._track_selector=None
        self._ts_window=None
        self._load_initial()
        self.palette=self._appearance_palette()
        use_palette(self.palette)
        themed(root,background='BG')
        self.icons=UiIcons(root,self.palette)
        self.tooltips=[]
        root.iconphoto(True,self.icons.get('app_logo'))
        self._style()
        self._load_queue()
        self._layout()
        self._setup_file_drop()
        self.vars['FFPROBE_PATH'].trace_add('write',self._duration_tool_changed)
        self.vars['VIDEO_FILTER'].trace_add('write',self._refresh_video_filter_preview)
        self.vars['FORCE_DAR_16_9'].trace_add('write',self._refresh_video_filter_preview)
        self.vars['VIDEO_ENCODER'].trace_add('write',lambda *_:self._mode_changed())
        self._refresh_video_filter_preview()
        self._refresh_tree()
        if self.entries:
            self.detail_var.set(f'Odtworzono kolejkę: {len(self.entries)} plików.')
        root.protocol('WM_DELETE_WINDOW',self._close)
        root.bind('<Control-o>',lambda e:self.import_list())
        root.bind('<Control-s>',lambda e:self.export_list())
        root.bind('<Delete>',self._delete_key)
        root.bind('<Control-z>',self._undo_key)
        self._bind_settings_wheel()
        root.after(120,self._poll_events)
        root.after(350,self._auto_detect)

    def _style(self):
        s = ttk.Style()
        s.theme_use('clam')
        font = ('Segoe UI',10) if os.name == 'nt' else ('DejaVu Sans',10)
        from tkinter import font as tkfont
        for name in ('TkDefaultFont','TkTextFont','TkMenuFont','TkHeadingFont','TkCaptionFont'):
            tkfont.nametofont(name).configure(family=font[0],size=font[1])
        self.root.option_add('*TCombobox*Listbox.background',FIELD)
        self.root.option_add('*TCombobox*Listbox.foreground',FG)
        self.root.option_add('*TCombobox*Listbox.selectBackground',UI_COLORS['POPUP_SELECTED'])
        self.root.option_add('*TCombobox*Listbox.selectForeground',FG)
        s.configure('.',font=font,background=BG,foreground=FG,fieldbackground=FIELD,bordercolor=BORDER,
                    lightcolor=BORDER,darkcolor=BORDER,troughcolor=BG,focuscolor=BLUE)
        s.configure('TFrame',background=BG)
        s.configure('Panel.TFrame',background=PANEL)
        s.configure('TLabel',background=BG,foreground=FG)
        s.configure('Panel.TLabel',background=PANEL,foreground=FG)
        s.configure('Muted.TLabel',background=PANEL,foreground=MUTED,font=(font[0],9))
        s.configure('Title.TLabel',background=BG,foreground=FG,font=(font[0],23,'bold'))
        s.configure('Header.TLabel',background=BG,foreground=FG,font=(font[0],20,'bold'))
        s.configure('Subtitle.TLabel',background=BG,foreground=MUTED,font=(font[0],8))
        s.configure('Eyebrow.TLabel',background=PANEL,foreground=MUTED,font=(font[0],8,'bold'))
        s.configure('Field.TLabel',background=PANEL,foreground=UI_COLORS['FIELD_LABEL'],font=(font[0],9,'bold'))
        s.configure('Section.TLabel',background=PANEL,foreground=FG,font=(font[0],12,'bold'))
        s.configure('DropHint.TLabel',background=UI_COLORS['TREE_BG'],foreground=MUTED,
                    padding=(14,12),font=(font[0],10),borderwidth=0)
        s.configure('DropActive.TLabel',background=UI_COLORS['TREE_BG'],foreground=ACCENT,
                    padding=(14,12),font=(font[0],10),borderwidth=1,relief='solid')
        s.configure('Badge.TLabel',background=FIELD,foreground=ACCENT,padding=(10,5))
        s.configure('TButton',background=PANEL,foreground=FG,padding=(9,6),borderwidth=0,font=(font[0],9))
        s.map('TButton',background=[('active',UI_COLORS['HOVER']),('disabled',PANEL)],foreground=[('disabled',UI_COLORS['DISABLED_FG'])])
        s.configure('Compact.TButton',padding=(7,4))
        s.configure('Icon.TButton',padding=(5,4))
        s.configure('Accent.TButton',background=PANEL,foreground=UI_COLORS['PRIMARY_INK'],font=(font[0],10,'bold'),padding=(15,8))
        s.map('Accent.TButton',background=[('active',UI_COLORS['PRIMARY_HOVER']),('disabled',UI_COLORS['PRIMARY_DISABLED'])],foreground=[('disabled',UI_COLORS['PRIMARY_DISABLED_FG'])])
        s.configure('Danger.TButton',background=UI_COLORS['DANGER_BG'],foreground=UI_COLORS['DANGER_FG'])
        s.map('Danger.TButton',background=[('active',UI_COLORS['DANGER_HOVER']),('disabled',PANEL)])
        s.configure('TEntry',fieldbackground=FIELD,foreground=FG,insertcolor=FG,padding=7,borderwidth=1)
        s.map('TEntry',fieldbackground=[('disabled',UI_COLORS['DISABLED_BG'])],foreground=[('disabled',UI_COLORS['DISABLED_FG'])])
        s.configure('Compact.TEntry',padding=(5,3))
        s.configure('Error.TEntry',padding=(5,3),bordercolor=RED,lightcolor=RED,darkcolor=RED)
        s.map('Error.TEntry',bordercolor=[('focus',RED)],lightcolor=[('focus',RED)],darkcolor=[('focus',RED)])
        s.configure('TCombobox',fieldbackground=FIELD,foreground=FG,arrowcolor=MUTED,padding=6)
        s.map('TCombobox',fieldbackground=[('readonly',FIELD),('disabled',UI_COLORS['DISABLED_BG'])],
              foreground=[('readonly',FG),('disabled',UI_COLORS['DISABLED_FG'])],selectbackground=[('readonly',FIELD)],selectforeground=[('readonly',FG)])
        s.configure('TCheckbutton',background=PANEL,foreground=FG,padding=(0,4),indicatorbackground=FIELD,indicatorcolor=ACCENT)
        s.map('TCheckbutton',background=[('active',PANEL)],foreground=[('disabled',UI_COLORS['DISABLED_FG'])],
              indicatorbackground=[('disabled',FIELD),('selected',ACCENT),('!selected',FIELD)],
              indicatorforeground=[('disabled',MUTED),('selected',UI_COLORS['CHECK_INK']),('!selected',MUTED)])
        s.configure('TRadiobutton',background=PANEL,foreground=FG,indicatorbackground=FIELD,indicatorcolor=ACCENT)
        s.map('TRadiobutton',background=[('active',PANEL)])
        # Własne obrazy eliminują zależność widoczności kropki od motywu systemu.
        self.mode_images=getattr(self,'mode_images',{})
        for disabled in (False,True):
            for selected in (False,True):
                photo=self.mode_images.get((selected,disabled))
                if photo is None:photo=tk.PhotoImage(master=self.root,width=26,height=24)
                photo.blank()
                edge=(MUTED if selected else BORDER) if disabled else (ACCENT if selected else UI_COLORS['RADIO_EDGE'])
                dot=MUTED if disabled else ACCENT
                for y in range(23):
                    for x in range(23):
                        radius=((x-11)**2+(y-11)**2)**0.5
                        if radius<=10:
                            color=edge if radius>=8 else FIELD
                            if selected and radius<=5:
                                color=dot
                            photo.put(color,to=(x,y,x+1,y+1))
                self.mode_images[(selected,disabled)]=photo
        if not getattr(self,'_style_elements_ready',False):
            s.element_create('Mode.indicator','image',self.mode_images[(False,False)],
                             ('disabled','selected',self.mode_images[(True,True)]),
                             ('disabled',self.mode_images[(False,True)]),
                             ('selected',self.mode_images[(True,False)]))
        s.layout('Mode.TRadiobutton',[('Radiobutton.padding',{'sticky':'nswe','children':[
            ('Mode.indicator',{'side':'left','sticky':''}),
            ('Radiobutton.focus',{'side':'left','sticky':'nswe','children':[
                ('Radiobutton.label',{'sticky':'nswe'})]})]})])
        s.configure('Mode.TRadiobutton',background=FIELD,foreground=FG,padding=(10,9),
                    font=(font[0],10,'bold'))
        s.map('Mode.TRadiobutton',
              background=[('disabled','selected',UI_COLORS['MODE_DISABLED']),('disabled',PANEL),
                          ('selected','active',UI_COLORS['MODE_HOVER']),('selected',UI_COLORS['MODE_SELECTED']),('active',UI_COLORS['FIELD_HOVER'])],
              foreground=[('disabled',MUTED),('selected',ACCENT)])
        s.configure('TNotebook',background=PANEL,borderwidth=0,tabmargins=(7,7,7,0))
        s.configure('TNotebook.Tab',background=PANEL,foreground=MUTED,padding=(10,9),borderwidth=0)
        s.map('TNotebook.Tab',background=[('selected',FIELD),('active',UI_COLORS['TAB_HOVER'])],foreground=[('selected',ACCENT),('active',FG)])
        s.configure('Treeview',background=PANEL,fieldbackground=PANEL,foreground=FG,borderwidth=0,rowheight=35)
        s.configure('Treeview.Heading',background=FIELD,foreground=MUTED,padding=(5,8),borderwidth=0)
        s.configure('Queue.Treeview',rowheight=32)
        s.configure('Queue.Treeview.Heading',padding=(5,5))
        s.map('Treeview',background=[('selected',UI_COLORS['SELECT_BG'])],foreground=[('selected',FG)])
        s.map('Treeview.Heading',background=[('active',UI_COLORS['HOVER'])])
        s.layout('Queue.Treeview.Item', [('Treeitem.padding', {'sticky':'nswe','children':[
            ('Treeitem.image', {'side':'left','sticky':''})]})])
        self.checkbox_images={key:self.icons.get('checkbox_on' if key else 'checkbox_off') for key in (False,True)}
        s.configure('Horizontal.TProgressbar',background=ACCENT,troughcolor=FIELD,borderwidth=0,thickness=8)
        s.configure('Queue.Horizontal.TProgressbar',background=BLUE,troughcolor=FIELD,borderwidth=0,thickness=6)
        s.configure('TScrollbar',background=FIELD,troughcolor=PANEL,arrowcolor=MUTED,borderwidth=0)
        s.configure('TPanedwindow',background=BG)
        s.configure('TLabelframe',background=PANEL,bordercolor=BORDER)
        s.configure('TLabelframe.Label',background=PANEL,foreground=FG)
        self._polished_styles(s,font)
        self._style_elements_ready=True

    def _polished_styles(self,s,font):
        def surface(element,normal,states):
            if getattr(self,'_style_elements_ready',False):return
            specs=[(state,self.icons.get(asset)) for state,asset in states]
            s.element_create(element,'image',self.icons.get(normal),*specs,
                             border=(10,10,10,12),padding=(0,0,0,3),sticky='nswe')
        surface('Ui.Button.surface','button',[
            ('disabled','button_disabled'),('pressed','button_pressed'),('active','button_hover'),('focus','button_focus')])
        surface('Ui.Primary.surface','primary',[
            ('disabled','primary_disabled'),('pressed','primary_pressed'),('active','primary_hover'),('focus','primary_hover')])
        surface('Ui.Danger.surface','danger',[
            ('disabled','button_disabled'),('active','danger_hover')])
        surface('Ui.Nav.surface','nav',[
            ('selected','nav_selected'),('active','nav_hover'),('focus','nav_focus')])
        for style,element in [('TButton','Ui.Button.surface'),('Accent.TButton','Ui.Primary.surface'),('Danger.TButton','Ui.Danger.surface')]:
            s.layout(style,[(element,{'sticky':'nswe','children':[
                ('Button.padding',{'sticky':'nswe','children':[('Button.label',{'sticky':'nswe'})]})]})])
        s.layout('Nav.TRadiobutton',[('Ui.Nav.surface',{'sticky':'nswe','children':[
            ('Radiobutton.padding',{'sticky':'nswe','children':[('Radiobutton.label',{'sticky':'nswe'})]})]})])
        s.configure('Nav.TRadiobutton',background=PANEL,foreground=MUTED,padding=(10,8),
                    anchor='w',font=(font[0],9,'bold'))
        s.map('Nav.TRadiobutton',foreground=[('selected',ACCENT),('active',FG)])
        s.configure('Settings.TNotebook',background=PANEL,borderwidth=0,tabmargins=0)
        s.layout('Settings.TNotebook.Tab',[])
        s.configure('Treeview',background=UI_COLORS['TREE_BG'],fieldbackground=UI_COLORS['TREE_BG'],rowheight=34)
        s.configure('Treeview.Heading',background=UI_COLORS['HEADING_BG'],foreground=UI_COLORS['HEADING_FG'],font=(font[0],9,'bold'))
        s.configure('Queue.Treeview',rowheight=28)
        s.configure('Queue.Treeview.Heading',padding=(6,5))
        s.map('Treeview',background=[('selected',UI_COLORS['SELECT_BG'])],foreground=[('selected',UI_COLORS['SELECT_FG'])])
        s.configure('TEntry',bordercolor=UI_COLORS['ENTRY_BORDER'],lightcolor=UI_COLORS['ENTRY_BORDER'],darkcolor=UI_COLORS['ENTRY_BORDER'])
        s.map('TEntry',bordercolor=[('focus',UI_COLORS['FOCUS_BORDER'])],lightcolor=[('focus',UI_COLORS['FOCUS_BORDER'])],darkcolor=[('focus',UI_COLORS['FOCUS_BORDER'])])
        s.map('TScrollbar',background=[('disabled',UI_COLORS['SCROLL_DISABLED']),('pressed',UI_COLORS['SCROLL_PRESSED']),('active',UI_COLORS['SCROLL_HOVER'])],
              arrowcolor=[('disabled',UI_COLORS['SCROLL_ARROW_DISABLED'])])
        for key in (False,True):
            self.checkbox_images[key]=self.icons.get('checkbox_on' if key else 'checkbox_off')
        if not getattr(self,'_style_elements_ready',False):
            s.element_create('Ui.Check.indicator','image',self.checkbox_images[False],
                             ('selected',self.checkbox_images[True]))
        s.layout('TCheckbutton',[('Checkbutton.padding',{'sticky':'nswe','children':[
            ('Ui.Check.indicator',{'side':'left','sticky':''}),
            ('Checkbutton.focus',{'side':'left','sticky':'w','children':[
                ('Checkbutton.label',{'sticky':'nswe'})]})]})])
        # Nazwy elementów zachowują układ natywnego paska: jego wypełnienie
        # nadal jest obliczane przez Tk na podstawie rzeczywistego postępu.
        if not getattr(self,'_style_elements_ready',False):
            s.element_create('Horizontal.Progressbar.trough','image',self.icons.get('track'),
                             border=5,padding=0,sticky='nswe')
        if not getattr(self,'_style_elements_ready',False):
            s.element_create('Horizontal.Progressbar.pbar','image',self.icons.get('progress'),
                             border=5,padding=0,sticky='nswe')
        if not getattr(self,'_style_elements_ready',False):
            s.element_create('Queue.Horizontal.Progressbar.pbar','image',self.icons.get('queue_progress'),
                             border=5,padding=0,sticky='nswe')
        for style,bar in [('Horizontal.TProgressbar','Horizontal.Progressbar.pbar'),
                          ('Queue.Horizontal.TProgressbar','Queue.Horizontal.Progressbar.pbar')]:
            s.layout(style,[('Horizontal.Progressbar.trough',{'sticky':'nswe','children':[
                (bar,{'side':'left','sticky':'ns'})]})])

    def _appearance_palette(self):
        mode=self.appearance['mode']
        return dict(LIGHT_PALETTE if mode=='light' else self.appearance['colors'] if mode=='custom' else DARK_PALETTE)

    def set_appearance(self,mode,colors=None,persist=False):
        require(mode in THEME_NAMES,'Nieznany motyw interfejsu.')
        self.appearance={'mode':mode,'colors':normalize_palette(colors if colors is not None else self.appearance['colors'])}
        base=self._appearance_palette()
        if base!=self.palette:
            self.palette=base
            use_palette(base)
            self.icons.set_palette(base)
            self._style()
            self._refresh_appearance_widgets()
        if persist:self._save_preferences()

    def _refresh_appearance_widgets(self):
        def visit(widget):
            roles=getattr(widget,'_ui_colors',{})
            if roles:widget.configure(**{key:UI_COLORS[role] for key,role in roles.items()})
            for tag,options in getattr(widget,'_ui_tags',{}).items():
                widget.tag_configure(tag,**{key:UI_COLORS[role] for key,role in options.items()})
            if isinstance(widget,tk.Text):
                themed(widget,selectbackground='POPUP_SELECTED',selectforeground='SELECT_FG')
            if isinstance(widget,ttk.Combobox):
                popup=str(widget)+'.popdown.f.l'
                if int(self.root.tk.call('winfo','exists',popup)):
                    self.root.tk.call(popup,'configure','-background',FIELD,'-foreground',FG,
                                      '-selectbackground',UI_COLORS['POPUP_SELECTED'],'-selectforeground',UI_COLORS['SELECT_FG'])
            redraw=getattr(widget,'_theme_redraw',None)
            if redraw:redraw()
            # Tcl tworzy listy Combobox poza rejestrem obiektów Pythona.
            for child in tuple(widget.children.values()):visit(child)
        visit(self.root)

    def _save_preferences(self,settings=None):
        path=user_config_path()
        try:
            data=json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
        except (ValueError,OSError):data={}
        if not isinstance(data,dict):data={}
        if settings is not None:data['settings']=settings
        elif 'settings' not in data:data['settings']=copy.deepcopy(self.settings)
        data.update(version=APP_VERSION,appearance=copy.deepcopy(self.appearance))
        atomic_json(path,data)

    def show_appearance(self):
        if self._theme_editor is not None and self._theme_editor.window.winfo_exists():
            self._theme_editor.window.lift()
            self._theme_editor.window.focus_force()
            return self._theme_editor
        self._theme_editor=AppearanceEditor(self)
        return self._theme_editor

    def _load_initial(self):
        self.settings = copy.deepcopy(DEFAULTS)
        self.initial_warning = ''
        data={}
        path = user_config_path()
        if path.exists():
            try:
                data = json.loads(path.read_text(encoding='utf-8'))
                require(isinstance(data,dict),'Nieprawidłowy plik ustawień.')
                settings=data.get('settings',{})
                require(isinstance(settings,dict),'Nieprawidłowe ustawienia konwersji.')
                self.settings.update({k:v for k,v in settings.items() if k in DEFAULTS})
            except (ValueError,OSError) as exc:
                self.initial_warning = f'Nie wczytano poprzednich ustawień: {exc}'
                data={}
        if self.settings.get('VIDEO_ENCODER')=='Auto (Intel QSV / CPU)':self.settings['VIDEO_ENCODER']=ENCODER_AUTO
        self.appearance=appearance_data(data.get('appearance'))
        for key,value in self.settings.items():
            self.vars[key] = tk.BooleanVar(value=bool(value)) if isinstance(DEFAULTS[key],int) and key in (
                'OVERWRITE','TEST_MODE','NORMALIZE','SHOW_PROGRESS','NORMALIZE_TS_TIMESTAMPS',
                'GENERATE_MISSING_TS_PTS','REPAIR_INVALID_COLOR_TRC','FORCE_DAR_16_9') else tk.StringVar(value=str(value))
        self.mode = tk.StringVar(value='size' if float(self.settings['TARGET_SIZE_MB']) else 'crf')
        self.mode_status = tk.StringVar()
        self.encoder_status = tk.StringVar(value='Faktyczny enkoder zostanie sprawdzony przy rozpoczęciu konwersji.')
        self.video_filter_effective = tk.StringVar()
        self.file_filter_var = tk.StringVar()
        self.selected_path_var = tk.StringVar(value='Wybierz plik z kolejki, aby edytować jego filtr.')
        self.queue_count = tk.StringVar()
        self.all_enabled_var = tk.BooleanVar(value=False)
        self.tool_status = tk.StringVar(value='Wyszukiwanie FFmpeg i ffprobe…')
        self.stage_var = tk.StringVar(value='Gotowy do pracy')
        self.detail_var = tk.StringVar(value='Dodaj filmy lub wczytaj listę TXT.')
        self.pass_var = tk.StringVar(value='—')
        self.percent_var = tk.StringVar(value='0%')
        self.queue_progress_var = tk.StringVar(value='Kolejka: 0 / 0')
        self.speed_var = tk.StringVar(value='Tempo —  •  FPS —  •  Czas 00:00')
        self.summary_var = tk.StringVar(value='Ustawienia początkowe z Twojego skryptu • cel 200 MB • H.264')

    def _button(self,parent,text,command,style=None,lock=True,icon=None,**pack):
        names={'Instrukcja':'help','Zapisz profil':'save','Wczytaj profil':'upload',
               '+ Pliki':'file_plus','+ Folder':'folder','Wczytaj TXT':'upload','Zapisz TXT':'save',
               'Przywróć kopię':'restore','↑':'up','↓':'down','Włącz / wyłącz':'toggle','Usuń':'trash',
               'Cofnij':'undo','Wyczyść':'trash','Edytor filtrów':'filter','Klonuj filtry…':'clone',
               'Filtr ręczny ▸':'code','Informacje':'info','Zastosuj filtr':'check',
               '▶  Start kolejki':'play','Próbka':'sample','■  Zatrzymaj':'stop',
               'Dziennik / wyniki':'log','Otwórz folder wynikowy':'folder',
               'Sprawdź programy':'check','Wykryj automatycznie':'tools','Zapisz dziennik':'save',
               'Zapisz raport CSV':'download','Otwórz wynik':'play'}
        icon=icon or names.get(text)
        caption={'▶  Start kolejki':'Start kolejki','■  Zatrzymaj':'Zatrzymaj',
                 'Włącz / wyłącz':'Aktywne','Otwórz folder wynikowy':'Folder wynikowy',
                 '↑':'','↓':'','Przywróć kopię':'','Wyczyść':''}.get(text,text)
        style=style or ('Icon.TButton' if not caption else 'TButton')
        options={}
        if icon:
            tone='ink' if style=='Accent.TButton' else 'light'
            options.update(image=self.icons.icon(icon,tone),compound='left')
        b=ttk.Button(parent,text=caption,command=command,style=style,width=0,**options)
        self.tooltips.append(UiTooltip(b,text))
        if pack:
            b.pack(**pack)
        if lock:
            self.settings_widgets.append(b)
        return b

    def _layout(self):
        outer=ttk.Frame(self.root,padding=(16,7,16,10))
        self.drop_surface=outer
        outer.pack(fill='both',expand=True)
        outer.columnconfigure(0,weight=1)
        outer.rowconfigure(2,weight=1)
        header=ttk.Frame(outer)
        header.grid(row=0,column=0,sticky='ew',pady=(0,6))
        ttk.Label(header,image=self.icons.get('app_logo')).pack(side='left',padx=(0,10))
        brand=ttk.Frame(header)
        brand.pack(side='left',anchor='n')
        self.title_label=ttk.Label(brand,text='Konwerter Wideo',style='Header.TLabel')
        self.title_label.pack(anchor='w')
        ttk.Label(brand,text='autor: Dariusz Wiśniewski e-mail: dariusz.by@gmail.com',style='Subtitle.TLabel').pack(anchor='w',pady=(0,2))
        ttk.Label(header,text='H.264 / HEVC',style='Badge.TLabel').pack(side='left',padx=8)
        self._button(header,'Instrukcja',self.show_help,lock=False,side='right')
        self._button(header,'Zapisz profil',self.save_profile,side='right',padx=6)
        self._button(header,'Profile…',self.load_profile,icon='upload',side='right')
        self.appearance_button=self._button(header,'Wygląd',self.show_appearance,icon='palette',lock=False,side='right',padx=(0,6))
        self.main_pane=ttk.Panedwindow(outer,orient='horizontal')
        self.main_pane.grid(row=2,column=0,sticky='nsew')
        left=shadow_panel(self.main_pane,width=650,inset=10)
        right=shadow_panel(self.main_pane,width=540,inset=10)
        self.main_pane.add(left,weight=7)
        self.main_pane.add(right,weight=5)
        self._queue_layout(left.body)
        nav=ttk.Frame(right.body,style='Panel.TFrame')
        nav.pack(fill='x',pady=(0,8))
        self.nav_frame=nav
        self.nav_variable=tk.StringVar()
        self.nav_buttons=[]
        self.tabs=ttk.Notebook(right.body,style='Settings.TNotebook')
        self.tabs.pack(fill='both',expand=True)
        self._settings_layout()
        self._navigation_layout()
        self.tabs.enable_traversal()
        self._progress_layout(outer)
        self.status_label=themed(ttk.Label(outer,textvariable=self.tool_status,foreground=MUTED,font=('Segoe UI' if os.name=='nt' else 'DejaVu Sans',9)),foreground='MUTED')
        self.status_label.grid(row=4,column=0,sticky='w',pady=(6,0))
        if self.initial_warning:
            self._log(self.initial_warning,'warning')
        self.mode.trace_add('write',lambda *_:self._mode_changed())
        self._mode_changed()

    def _queue_layout(self,parent):
        parent.columnconfigure(0,weight=1)
        parent.rowconfigure(3,weight=1)
        top=ttk.Frame(parent,style='Panel.TFrame')
        top.grid(row=0,column=0,sticky='ew')
        ttk.Label(top,text='Kolejka plików',style='Section.TLabel',image=self.icons.icon('film','accent'),compound='left').pack(side='left')
        self.all_check=ttk.Checkbutton(top,text='Wszystkie',variable=self.all_enabled_var,command=self.set_all_enabled)
        self.all_check.pack(side='left',padx=(14,0))
        self.settings_widgets.append(self.all_check)
        ttk.Label(top,textvariable=self.queue_count,style='Muted.TLabel').pack(side='right')
        bar=ttk.Frame(parent,style='Panel.TFrame')
        bar.grid(row=1,column=0,sticky='ew',pady=(6,3))
        self._button(bar,'+ Pliki',self.add_files,style='Compact.TButton',side='left')
        self._button(bar,'+ Folder',self.add_folder,style='Compact.TButton',side='left',padx=5)
        self._button(bar,'Wczytaj TXT',self.import_list,style='Compact.TButton',side='left')
        self._button(bar,'Zapisz TXT',self.export_list,style='Compact.TButton',side='left',padx=5)
        self._button(bar,'Przywróć kopię',self.restore_queue_backup,side='left')
        tools=ttk.Frame(parent,style='Panel.TFrame')
        tools.grid(row=2,column=0,sticky='ew',pady=(0,4))
        self._button(tools,'↑',lambda:self.move_selected(-1),side='left')
        self._button(tools,'↓',lambda:self.move_selected(1),side='left',padx=4)
        self._button(tools,'Włącz / wyłącz',self.toggle_selected,style='Compact.TButton',side='left')
        self._button(tools,'Usuń',self.remove_selected,style='Compact.TButton',side='left',padx=4)
        self.undo_button=self._button(tools,'Cofnij',self.undo_queue,style='Compact.TButton',side='left')
        self._button(tools,'Wyczyść',self.clear_queue,side='right')
        area=ttk.Frame(parent,style='Panel.TFrame')
        area.grid(row=3,column=0,sticky='nsew')
        columns=('name','duration','status','speed','eta','filter','size')
        self.tree=ttk.Treeview(area,columns=columns,show='tree headings',selectmode='extended',height=9,style='Queue.Treeview')
        self.tree.column('#0',width=58,minwidth=50,stretch=False)
        self.tree.heading('#0',text='Włącz',command=self.toggle_all_enabled)
        for key,label,width,stretch in [('name','Plik źródłowy',180,True),
                                        ('duration','Czas',88,False),
                                        ('status','Status / przebieg',142,False),
                                        ('speed','Tempo',64,False),('eta','Pozostało ≈',90,False),
                                        ('filter','Profil / filtry',115,True),('size','MB',55,False)]:
            self.tree.heading(key,text=label)
            if key in ('name','duration','filter'):
                self.tree.heading(key,image=self.icons.icon({'name':'film','duration':'clock','filter':'filter'}[key],'muted'))
            self.tree.column(key,width=width,minwidth=100 if key=='duration' else 55,stretch=stretch,anchor='w' if key in ('name','filter') else 'center')
        scroll=ttk.Scrollbar(area,orient='vertical',command=self.tree.yview)
        hscroll=ttk.Scrollbar(area,orient='horizontal',command=self.tree.xview)
        self.tree.configure(yscrollcommand=scroll.set,xscrollcommand=hscroll.set)
        self.tree.grid(row=0,column=0,sticky='nsew')
        scroll.grid(row=0,column=1,sticky='ns')
        hscroll.grid(row=1,column=0,sticky='ew')
        self.drop_hint=ttk.Label(area,text='Przeciągnij filmy, foldery lub listy TXT\nMożesz dodać kilka pozycji naraz',
                                 style='DropHint.TLabel',justify='center',anchor='center')
        area.rowconfigure(0,weight=1)
        area.columnconfigure(0,weight=1)
        themed_tag(self.tree,'done',foreground='GREEN')
        themed_tag(self.tree,'error',foreground='RED')
        themed_tag(self.tree,'skipped',foreground='ORANGE')
        themed_tag(self.tree,'review',foreground='ORANGE')
        themed_tag(self.tree,'off',foreground='OFF_FG')
        themed_tag(self.tree,'active',foreground='ACCENT')
        themed_tag(self.tree,'stripe0',background='TREE_BG')
        themed_tag(self.tree,'stripe1',background='TREE_ALT')
        self.tree.bind('<<TreeviewSelect>>',self._selection_changed)
        self.tree.bind('<Button-1>',self._tree_click)
        self.tree.bind('<ButtonRelease-1>',self._tree_release)
        self.tree.bind('<Double-1>',self._tree_double_click)
        self.tree.bind('<space>',self._tree_space)
        inspect=ttk.Frame(parent,style='Panel.TFrame')
        inspect.grid(row=4,column=0,sticky='ew',pady=(6,0))
        path_row=ttk.Frame(inspect,style='Panel.TFrame')
        path_row.pack(fill='x')
        self.path_label=ttk.Entry(path_row,textvariable=self.selected_path_var,state='readonly',style='Compact.TEntry')
        self.path_label.pack(side='left',fill='x',expand=True)
        actions=ttk.Frame(inspect,style='Panel.TFrame')
        actions.pack(fill='x',pady=(5,0))
        self._button(actions,'Edytor filtrów',self.open_filter_editor,style='Compact.TButton',side='left')
        self.clone_filters_button=self._button(actions,'Klonuj filtry…',self.open_clone_filters,style='Compact.TButton',side='left',padx=5)
        self.manual_filter_button=self._button(actions,'Filtr ręczny ▸',self.toggle_manual_filter,style='Compact.TButton',lock=False,side='left')
        self._button(actions,'Dźwięk i napisy…',self.open_track_selector,icon='info',style='Compact.TButton',side='right')
        self.manual_filter_panel=ttk.Frame(parent,style='Panel.TFrame')
        self.manual_filter_panel.grid(row=5,column=0,sticky='ew',pady=(6,0))
        ttk.Label(self.manual_filter_panel,text='Filtr zaznaczonych plików  ·  przed filtrem wspólnym',style='Muted.TLabel').pack(anchor='w',pady=(0,3))
        manual_row=ttk.Frame(self.manual_filter_panel,style='Panel.TFrame')
        manual_row.pack(fill='x')
        self._button(manual_row,'Zastosuj filtr',self.apply_file_filter,style='Compact.TButton',side='right',padx=(5,0))
        self.file_filter_entry=ttk.Entry(manual_row,textvariable=self.file_filter_var)
        self.file_filter_entry.pack(side='left',fill='x',expand=True)
        self.settings_widgets.append(self.file_filter_entry)
        self.file_filter_entry.bind('<Return>',lambda e:self.apply_file_filter())
        self.manual_filter_panel.grid_remove()
        self.log_window=tk.Toplevel(self.root)
        self.log_window.withdraw()
        self.log_window.title('Dziennik i wyniki • Konwerter Wideo')
        self.log_window.geometry('940x500')
        self.log_window.minsize(620,300)
        themed(self.log_window,background='PANEL')
        self.log_window.protocol('WM_DELETE_WINDOW',self._hide_logs)
        self.log_tabs=ttk.Notebook(self.log_window)
        self.log_tabs.pack(fill='both',expand=True,padx=10,pady=10)
        self.logs_visible=False
        log_page=ttk.Frame(self.log_tabs,style='Panel.TFrame')
        result_page=ttk.Frame(self.log_tabs,style='Panel.TFrame',padding=8)
        self.log_tabs.add(log_page,text='Dziennik')
        self.log_tabs.add(result_page,text='Wyniki i błędy')
        self.log=themed(tk.Text(log_page,height=6,background=UI_COLORS['LOG_BG'],foreground=MUTED,
                         insertbackground=FG,relief='flat',wrap='word',state='disabled',
                         font=('Consolas' if os.name=='nt' else 'DejaVu Sans Mono',9),padx=9,pady=7),background='LOG_BG',foreground='MUTED',insertbackground='FG')
        logs=ttk.Scrollbar(log_page,command=self.log.yview)
        self.log.configure(yscrollcommand=logs.set)
        self.log.pack(side='left',fill='both',expand=True)
        logs.pack(side='right',fill='y')
        themed_tag(self.log,'error',foreground='RED')
        themed_tag(self.log,'warning',foreground='ORANGE')
        themed_tag(self.log,'success',foreground='GREEN')
        ttk.Label(result_page,textvariable=self.summary_var,style='Panel.TLabel',wraplength=570).pack(anchor='w')
        row=ttk.Frame(result_page,style='Panel.TFrame')
        row.pack(fill='x',pady=(10,0))
        self._button(row,'Zapisz dziennik',self.save_log,lock=False,side='left')
        self._button(row,'Zapisz raport CSV',self.save_report,lock=False,side='left',padx=5)
        self._button(row,'Otwórz wynik',self.open_result,lock=False,side='right')
    def toggle_manual_filter(self):
        if self.manual_filter_panel.winfo_manager():
            self.manual_filter_panel.grid_remove()
            self.manual_filter_button.configure(text='Filtr ręczny ▸')
        else:
            self.manual_filter_panel.grid()
            self.manual_filter_button.configure(text='Filtr ręczny ▾')
            if not self.running:
                self.file_filter_entry.focus_set()

    def _page(self,title):
        page=ScrollPage(self.tabs,title)
        self.pages.append(page)
        return page.body

    def _navigation_layout(self):
        icons=('convert','crop','volume','sample','settings','tools')
        for index,(page,icon) in enumerate(zip(self.pages,icons)):
            self.nav_frame.columnconfigure(index%3,weight=1,uniform='tabs')
            button=ttk.Radiobutton(self.nav_frame,text=self.tabs.tab(page.frame,'text'),
                                  variable=self.nav_variable,value=str(page.frame),compound='left',
                                  image=self.icons.icon(icon,'muted'),style='Nav.TRadiobutton',
                                  command=lambda frame=page.frame:self.tabs.select(frame))
            button.grid(row=index//3,column=index%3,sticky='ew',padx=(0 if index%3==0 else 4,0),pady=(0,4))
            self.nav_buttons.append((button,page,icon))
        self.tabs.bind('<<NotebookTabChanged>>',self._sync_navigation,add='+')
        self._sync_navigation()

    def _sync_navigation(self,_=None):
        selected=self.tabs.select()
        self.nav_variable.set(selected)
        for button,page,icon in self.nav_buttons:
            button.configure(image=self.icons.icon(icon,'accent' if str(page.frame)==selected else 'muted'))

    def _section(self,parent,title,description=''):
        icon='tools' if 'FFmpeg' in title else 'volume' if 'dźwię' in title.lower() or 'Ścieżka' in title else 'crop' if 'Proporcje' in title else 'filter' if 'filtr' in title.lower() else 'convert'
        ttk.Label(parent,text=title,style='Section.TLabel',image=self.icons.icon(icon,'accent'),compound='left').pack(anchor='w',pady=(7,8))
        if description:
            label=ttk.Label(parent,text=description,style='Muted.TLabel',wraplength=480)
            label.pack(fill='x',pady=(0,10))
            label.bind('<Configure>',lambda e,w=label:w.configure(wraplength=max(180,e.width-8)))

    def _field(self,parent,key,label,help_text='',choices=None,check=False,browse=None):
        row=ttk.Frame(parent,style='Panel.TFrame')
        row.pack(fill='x',pady=(0,11))
        if check:
            widget=ttk.Checkbutton(row,text=label,variable=self.vars[key])
            widget.pack(anchor='w')
        else:
            ttk.Label(row,text=label,style='Field.TLabel').pack(anchor='w',pady=(0,4))
            line=ttk.Frame(row,style='Panel.TFrame')
            line.pack(fill='x')
            widget=ttk.Combobox(line,textvariable=self.vars[key],values=choices,state='readonly') if choices else ttk.Entry(line,textvariable=self.vars[key])
            widget.pack(side='left',fill='x',expand=True)
            if browse:
                self._button(line,'…',lambda k=key,b=browse:self._browse_setting(k,b),side='right',padx=(5,0))
        self.settings_widgets.append(widget)
        setattr(self,'field_'+key,widget)
        if help_text:
            help_label=ttk.Label(row,text=help_text,style='Muted.TLabel',wraplength=480)
            help_label.pack(fill='x',pady=(4,0))
            help_label.bind('<Configure>',lambda e,w=help_label:w.configure(wraplength=max(180,e.width-8)))
        return widget

    def _settings_layout(self):
        p=self._page('Konwersja')
        self._section(p,'Jakość i rozmiar','Ustawienia panelu dotyczą filmów bez przypisanego profilu. Profile wybranych filmów mają pierwszeństwo; każdy film jest przetwarzany osobno.')
        self._field(p,'OUTPUT_DIR','Folder wynikowy',browse='directory')
        self._field(p,'VIDEO_CODEC','Kodek obrazu',choices=['libx264','libx265'],help_text='libx264 = H.264 / AVC. libx265 = H.265 / HEVC; zwykle wymaga więcej czasu.')
        self._field(p,'VIDEO_ENCODER','Enkoder CPU / GPU',choices=[mode for mode in ENCODERS2619 if os.name!='nt' or mode!=ENCODER_VAAPI],help_text='MX Linux: Auto sprawdza NVIDIA NVENC, VAAPI, QSV, następnie CPU. Windows preferuje QSV. Jawny wybór GPU zgłasza przyczynę niedostępności.')
        self._button(p,'Sprawdź karty i dostępne enkodery GPU',self.check_gpu,side='top',anchor='w',pady=(0,8))
        self._field(p,'VIDEO_HW_DECODE','Dekodowanie obrazu',choices=['Auto (GPU, gdy możliwe)','CPU'],help_text='Auto próbuje dekodowania i skalowania GPU na konkretnym filmie. Pozostałe filtry i montaż zachowują swoje działanie.')
        self._field(p,'GPU_MEMORY','Pamięć GPU',choices=['Oszczędny (2 GB)','Standardowy'],help_text='Oszczędny: mniejsze bufory NVENC, bez lookahead i klatek B. Zalecany dla GTX 1050 2 GB i 4K.')
        self._field(p,'VIDEO_DEPTH','Głębia koloru',choices=[DEPTH_SOURCE,'8-bit','10-bit (HEVC)'],help_text='H.265: 8 lub 10 bitów. H.264: 8 bitów. Opcja Jak źródło zachowuje do 10 bitów w HEVC.')
        ttk.Label(p,textvariable=self.encoder_status,style='Muted.TLabel',wraplength=460).pack(fill='x',pady=(0,10))
        row=ttk.Frame(p,style='Panel.TFrame')
        row.pack(fill='x',pady=(2,10))
        self.mode_buttons={}
        for text,value in [('Docelowy rozmiar (MB)','size'),('Stała jakość (CRF / CQ / ICQ)','crf')]:
            w=ttk.Radiobutton(row,text=text,variable=self.mode,value=value,style='Mode.TRadiobutton')
            w.pack(fill='x',pady=3)
            self.mode_buttons[value]=w
            self.settings_widgets.append(w)
        mode_label=ttk.Label(row,textvariable=self.mode_status,style='Muted.TLabel',wraplength=480)
        mode_label.pack(fill='x',pady=(6,0))
        mode_label.bind('<Configure>',lambda e:mode_label.configure(wraplength=max(180,e.width-8)))
        self._field(p,'TARGET_SIZE_MB','Docelowy rozmiar całego filmu [MB]',help_text='1 MB = 1 000 000 bajtów, z dźwiękiem. Cel jest przybliżony. W trybie CRF wartość nie jest używana.')
        self._field(p,'CRF','Jakość CRF [0–51]',help_text='Niższa liczba = wyższa jakość i większy plik. Używane tylko w trybie CRF; 26 pochodzi ze skryptu.')
        self._field(p,'FIRST_PASS_PRESET','Szybkość analizy (przebieg 1)',choices=PRESETS)
        self._field(p,'PRESET','Szybkość kodowania wyniku',choices=PRESETS,help_text='fast = szybko, medium = kompromis, slow = lepsza kompresja.')
        self._section(p,'Pliki wynikowe')
        self._field(p,'OUTPUT_SUFFIX','Dopisek do nazwy',help_text='Znacznik {codec} zmienia się na h264 lub hevc. Tryb, rozmiar / CRF i dane próbki zostaną dopisane automatycznie.')
        self._field(p,'OVERWRITE','Zastępuj istniejące pliki wynikowe',check=True,help_text='Domyślnie istniejące wyniki są pomijane. Pliki wejściowe są chronione przed nadpisaniem.')
        p=self._page('Obraz')
        self._section(p,'Montaż, analiza i naprawa','Zaznacz film: TS, MKV lub MP4. Edytuj klatki i zapisz wspólną listę cięć obrazu, audio i napisów.')
        self.ts_button=self._button(p,'Kontrola i naprawa TS…',self.open_ts_control,icon='tools',anchor='w',pady=(0,10))
        self._section(p,'Proporcje obrazu')
        self._button(p,'Wykryj czarne pasy…',self.open_auto_crop,icon='crop',anchor='w',pady=(0,10))
        self._field(p,'FORCE_DAR_16_9','Wymuś proporcje obrazu 16:9',check=True,
                    help_text='Ustawia DAR 16:9 na końcu filtrów przez setdar=16/9. Obraz o innych proporcjach może być rozciągnięty.')
        self._section(p,'Wspólny filtr obrazu','Kolejność: naprawa metadanych → filtry pliku → filtr wspólny → wymuszenie 16:9 (jeśli włączone).')
        self._field(p,'VIDEO_FILTER','Filtr wspólny FFmpeg',help_text='Domyślnie scale=960:-2:flags=lanczos. Puste pole wyłącza ręczny filtr; opcja 16:9 działa niezależnie.')
        ttk.Label(p,text='Filtr wspólny używany przy konwersji',style='Muted.TLabel').pack(anchor='w',pady=(0,4))
        ttk.Entry(p,textvariable=self.video_filter_effective,state='readonly').pack(fill='x',pady=(0,12))
        templates=ttk.Frame(p,style='Panel.TFrame')
        templates.pack(fill='x',pady=(0,12))
        self.scale_choice=tk.StringVar(value='960 × auto')
        comb=ttk.Combobox(templates,textvariable=self.scale_choice,values=['960 × auto','1280 × auto','1920 × auto','960 × 540, DAR 16:9','Bez skalowania'],state='readonly',width=23)
        comb.pack(side='left',fill='x',expand=True)
        self.settings_widgets.append(comb)
        self._button(templates,'Ustaw',self.set_scale,side='right',padx=(6,0))
        self._field(p,'VIDEO_FPS_MODE','Tryb znaczników czasu / klatek',choices=['cfr','vfr','passthrough'],help_text='CFR zachowuje stały FPS ustalony z wejścia; nie oznacza 26 FPS. Ten sam tryb działa w obu przebiegach.')
        self._field(p,'SOURCE_FPS','Wymuszony FPS dla TS (puste = auto)',help_text='Np. 25 lub 30000/1001. W plikach TS/MTS/M2TS koryguje FPS wyjścia CFR; nie zeruje czasu audio.')
        self._field(p,'VIDEO_STREAM','Wybrana ścieżka obrazu',help_text='Np. 0:v:0 = pierwsza ścieżka obrazu.')
        self._field(p,'VIDEO_TAG','Znacznik kodeka',help_text='auto = avc1 / hvc1 w MP4/MOV. Puste pole pozostawia wybór FFmpeg.')
        self._section(p,'Parametry kodeków')
        self._field(p,'X264_PARAMS','Dodatkowe parametry x264',help_text='Składnia FFmpeg, np. keyint=250. W trybie rozmiaru nie dodawaj crf, bitrate, pass ani stats.')
        self._field(p,'X265_PARAMS','Dodatkowe parametry x265')
        p=self._page('Dźwięk')
        self._section(p,'Audio i napisy','Zaznacz film i otwórz wybór ścieżek. Możesz zachować kilka języków, wybrać napisy lub zapisać je osobno jako SRT. Wybór filmu / profilu ma pierwszeństwo przed polem ścieżki audio poniżej.')
        self._button(p,'Wybierz dźwięk i napisy…',self.open_track_selector,icon='info',anchor='w',pady=(0,10))
        self.export_srt_only_button=self._button(p,'Eksportuj same napisy SRT na dysk…',self.export_only_subtitles,icon='save',anchor='w',pady=(0,10))
        self._button(p,'Napraw audio w gotowym MKV…',lambda:launch_finished_audio_repair(self),icon='save',anchor='w',pady=(0,10))
        self._section(p,'Kodowanie wybranego dźwięku','Parametry dotyczą każdej wybranej ścieżki audio. Gdy wybrano kopiowanie, kodek, miks i normalizacja nie są stosowane.')
        self._field(p,'AUDIO_STREAM','Wybrana ścieżka audio',help_text='0:a:0? = pierwsza ścieżka, opcjonalna. 0:a:1? = druga ścieżka.')
        self._field(p,'AUDIO_CODEC','Kodek audio',help_text='Domyślnie aac. Kodek musi być dostępny w FFmpeg i zgodny z kontenerem.')
        self._field(p,'AUDIO_BITRATE','Bitrate audio',help_text='Np. 96k, 128k lub 192k. Jest uwzględniany w obliczaniu rozmiaru całego filmu.')
        self._field(p,'AUDIO_CHANNELS','Liczba kanałów [1–64]',help_text='Domyślnie 2 (stereo). Dopasuj do filtra miksowania poniżej.')
        self._field(p,'AUDIO_MIX_FILTER','Filtr miksowania kanałów',help_text='Puste pole wyłącza miks. Nazwa opcji ochl / ocl jest dopasowywana do wersji FFmpeg.')
        self._field(p,'NORMALIZE','Wyrównuj głośność',check=True,help_text='Wyłączenie dotyczy tylko poniższego filtra normalizacji; miks pozostaje aktywny.')
        self._field(p,'AUDIO_NORMALIZE_FILTER','Filtr normalizacji i limitera',help_text='Domyślnie dynaudnorm + alimiter. Zgodność opcji latency jest sprawdzana automatycznie.')
        p=self._page('Próbka')
        self._section(p,'Szybka ocena ustawień','Przycisk „Próbka” na dole koduje jeden film: wskazany tutaj, zaznaczony w kolejce lub pierwszy aktywny. Wynik ma własną nazwę z _test_.')
        self._field(p,'TEST_MODE','Używaj trybu próbki także po naciśnięciu Start',check=True)
        self._field(p,'TEST_FILE','Plik próbki (puste = zaznaczony / pierwszy)',browse='video',help_text='Wskazany plik musi być aktywny w kolejce.')
        self._button(p,'Użyj zaznaczonego pliku',self.set_test_file,anchor='w',pady=(0,12))
        self._field(p,'TEST_START','Początek próbki',help_text='HH:MM:SS, np. 00:10:00, albo sekundy, np. 600.5.')
        self._field(p,'TEST_DURATION','Długość próbki',help_text='HH:MM:SS albo sekundy. Domyślnie 00:00:30.')
        self._section(p,'Jak liczony jest rozmiar próbki?','Cel w MB nadal dotyczy całego filmu. Próbka używa wyliczonego bitrate i ma proporcjonalnie mniejszy rozmiar. Początek za końcem filmu zostanie zgłoszony jako błąd.')
        p=self._page('Więcej')
        self._section(p,'Rozmiar i zasoby')
        self._field(p,'SIZE_RESERVE_PERCENT','Rezerwa na kontener [0–20%]')
        self._field(p,'SIZE_TOLERANCE_PERCENT','Tolerancja rozmiaru [%]',help_text='Przekroczenie wyświetla ostrzeżenie. Film nie jest ucinany do zadanego rozmiaru.')
        self._field(p,'THREADS','Limit wątków kodera [0–256]',help_text='0 = automatycznie; np. 4 = limit wątków kodera.')
        self._field(p,'FILTER_THREADS','Wątki filtrów [0–256]',help_text='2 = ustawienie sprawdzone z DeLogo; 0 = Auto FFmpeg. Niezależne od liczby wątków kodera.')
        self._field(p,'TEMP_DIR','Folder plików tymczasowych',browse='directory',help_text='Statystyki przebiegów są usuwane po zakończeniu. Folder musi mieć wolne miejsce.')
        self._section(p,'Ochrona synchronizacji TS')
        self._field(p,'AV_SYNC_TOLERANCE_SECONDS','Tolerancja zmiany przesunięcia A/V [s]',help_text='Powyżej 0, maksymalnie 5. Kontrola początku i końca z metadanych; nie jest to analiza ruchu ust.')
        self._field(p,'GENERATE_MISSING_TS_PTS','Generuj brakujące PTS dla TS',check=True,help_text='Uzupełnia brakujące znaczniki bez zastępowania poprawnych.')
        self._field(p,'REPAIR_INVALID_COLOR_TRC','Naprawiaj błędne metadane transferu kolorów',check=True,help_text='Zachowana warunkowa naprawa BT.709 ze skryptu; poprawne HDR nie jest modyfikowane.')
        self._field(p,'NORMALIZE_TS_TIMESTAMPS','Odbuduj PTS obrazu TS — tylko BEZ AUDIO',check=True,help_text='Opcja zaawansowana. Silnik odmówi wykonania jej dla filmu z dźwiękiem, aby chronić synchronizację.')
        self._section(p,'Kontener i dziennik')
        self._field(p,'OUTPUT_FORMAT','Format kontenera',help_text='Np. mp4, matroska, mov. Format i rozszerzenie muszą do siebie pasować.')
        self._field(p,'OUTPUT_EXTENSION','Rozszerzenie bez kropki',help_text='mp4 dla mp4; mkv dla matroska.')
        self._field(p,'MOVFLAGS','Opcje MOV / MP4',help_text='Domyślnie +faststart. Dla MKV lub innego kontenera wyczyść to pole.')
        self._field(p,'ERROR_LOG_NAME','Nazwa dziennika błędów',help_text='Plik w folderze wynikowym. Pełny dziennik sesji można zapisać z zakładki „Wyniki i błędy”.')
        self._field(p,'FFMPEG_LOGLEVEL','Szczegółowość komunikatów FFmpeg',choices=['quiet','panic','fatal','error','warning','info','verbose','debug','trace'])
        self._field(p,'SHOW_PROGRESS','Aktualizuj paski postępu',check=True,help_text='Postęp techniczny jest zbierany także do sprawdzenia liczby klatek obu przebiegów.')
        p=self._page('Programy')
        self.programs_tab=self.pages[-1].frame
        self._section(p,'FFmpeg i ffprobe','EXE / AppImage zawierają biblioteki. Sam plik .py potrzebuje Pythona z tkinter oraz tkinterdnd2==0.7.0 do przeciągania. Program korzysta z lokalnych plików FFmpeg i FFprobe.')
        self._field(p,'FFMPEG_PATH','Ścieżka do FFmpeg (puste = szukaj)',browse='program')
        self._field(p,'FFPROBE_PATH','Ścieżka do ffprobe (puste = szukaj)',browse='program')
        self._field(p,'FFMPEG_ENGINE','Silnik FFmpeg',choices=['Auto','FFmpeg 5','FFmpeg 8','Własne ścieżki'],help_text='Auto porównuje dostępne silniki na krótkiej próbce filmu. Oba etapy używają wybranego silnika. Własne ścieżki zachowują ręczny wybór programów.')
        row=ttk.Frame(p,style='Panel.TFrame')
        row.pack(fill='x',pady=(0,15))
        self._button(row,'Wykryj automatycznie',self._auto_detect,side='left')
        self._button(row,'Sprawdź programy',self.check_tools,side='left',padx=5)
        self._section(p,'Gdzie są szukane programy?','1. Poprawne ścieżki podane powyżej.\n2. Katalog aplikacji i podfolder bin.\n3. Katalog, z którego uruchomiono aplikację.\n4. Katalogi filmów i ręcznie wskazanych narzędzi (także bin).\n5. Systemowy PATH.\n\nPuste lub nieaktualne ścieżki są uzupełniane automatycznie. Start i Próbka wymagają obu sprawnych narzędzi.\nWindows: ffmpeg.exe i ffprobe.exe.\nLinux: pliki z prawem wykonywania.')
        ttk.Separator(p).pack(fill='x',pady=10)
        self._section(p,'Listy TXT','Wiersz: "ścieżka do filmu" -vf crop=1436:1080:242:0\nPuste wiersze i komentarze zaczynające się od # są pomijane. Odczyt: UTF-8 / UTF-8 BOM. Zapis: ścieżki bezwzględne, UTF-8 BOM.')
        self.list_base=tk.StringVar(value='Katalog listy TXT')
        row=ttk.Combobox(p,textvariable=self.list_base,values=['Katalog listy TXT','Bieżący katalog (jak w skrypcie)'],state='readonly')
        row.pack(fill='x',pady=(0,12))
        self.settings_widgets.append(row)
        self._button(p,'Przywróć ustawienia ze skryptu',self.reset_settings,anchor='w')

    def _progress_layout(self,parent):
        panel=shadow_panel(parent,width=900,inset=9)
        panel.grid(row=3,column=0,sticky='ew',pady=(5,0))
        card=panel.body
        card.columnconfigure(1,weight=1)
        controls=ttk.Frame(card,style='Panel.TFrame')
        controls.grid(row=0,column=0,sticky='nw',padx=(0,16),rowspan=5)
        buttons=ttk.Frame(controls,style='Panel.TFrame')
        buttons.pack(fill='x')
        self.start_button=self._button(buttons,'▶  Start kolejki',lambda:self.start_job(False),style='Accent.TButton',side='left')
        self.sample_button=self._button(buttons,'Próbka',lambda:self.start_job(True),side='left',padx=6)
        self.stop_button=self._button(buttons,'■  Zatrzymaj',self.stop_job,style='Danger.TButton',lock=False,side='left')
        self.stop_button.state(['disabled'])
        links=ttk.Frame(controls,style='Panel.TFrame')
        links.pack(fill='x',pady=(7,0))
        self._button(links,'Dziennik / wyniki',self.toggle_logs,style='Compact.TButton',lock=False,side='left')
        self._button(links,'Otwórz folder wynikowy',self.open_output,style='Compact.TButton',lock=False,side='right')
        info=ttk.Frame(card,style='Panel.TFrame')
        info.grid(row=0,column=1,sticky='ew')
        themed(ttk.Label(info,textvariable=self.percent_var,style='Panel.TLabel',foreground=ACCENT),foreground='ACCENT').pack(side='right')
        ttk.Label(info,textvariable=self.pass_var,style='Muted.TLabel').pack(side='right',padx=12)
        ttk.Label(info,textvariable=self.stage_var,style='Section.TLabel',width=1).pack(side='left',fill='x',expand=True)
        ttk.Label(card,textvariable=self.detail_var,style='Muted.TLabel',width=1).grid(row=1,column=1,sticky='ew',pady=(2,4))
        self.file_progress=ttk.Progressbar(card,maximum=100)
        self.file_progress.grid(row=2,column=1,sticky='ew')
        small=ttk.Frame(card,style='Panel.TFrame')
        small.grid(row=3,column=1,sticky='ew',pady=(3,2))
        ttk.Label(small,textvariable=self.speed_var,style='Muted.TLabel').pack(side='right')
        ttk.Label(small,textvariable=self.queue_progress_var,style='Muted.TLabel',width=1).pack(side='left',fill='x',expand=True)
        self.all_progress=ttk.Progressbar(card,maximum=100,style='Queue.Horizontal.TProgressbar')
        self.all_progress.grid(row=4,column=1,sticky='ew')

    def _mode_changed(self):
        mode=self.vars['VIDEO_ENCODER'].get()
        self.mode_status.set(('Docelowy rozmiar: 2 przebiegi — analiza całego filmu i kodowanie. GPU: podział bitrate między fragmenty.' if self.mode.get()=='size'
                             else 'Stała jakość: CPU — CRF; NVIDIA — CQ; VAAPI — CQP; QSV — ICQ/CQP. Skale nie są równoważne.')+' Faktyczny enkoder pojawi się po teście sprzętu.')
        if self.running:
            return
        self.field_TARGET_SIZE_MB.state(['!disabled'] if self.mode.get()=='size' else ['disabled'])
        self.field_CRF.state(['disabled'] if self.mode.get()=='size' else ['!disabled'])
        self.field_FIRST_PASS_PRESET.state(['!disabled','readonly'] if self.mode.get()=='size' else ['disabled'])

    def _bind_settings_wheel(self):
        # Obsłuż kółko przed klasą Combobox, która inaczej zmienia wybraną wartość.
        tag=f'SettingsWheel_{id(self)}'
        for sequence in ('<MouseWheel>','<Button-4>','<Button-5>'):
            self.root.bind_class(tag,sequence,self._wheel)
            self.root.bind_all(sequence,self._wheel,add='+')
        def attach(widget):
            if tag not in widget.bindtags():
                widget.bindtags((tag,)+widget.bindtags())
            for child in widget.winfo_children():
                attach(child)
        for page in self.pages:
            attach(page.frame)

    def _wheel(self,event):
        # Przewijaj tylko stronę ustawień, nad którą znajduje się wskaźnik.
        try:
            widget=self.root.winfo_containing(event.x_root,event.y_root)
            if widget is None or widget.winfo_toplevel()!=self.root:
                return
        except (tk.TclError,KeyError):
            # Wewnętrzna lista rozwiniętego Combobox ma własne przewijanie.
            return
        for page in self.pages:
            # !frame2 to inna zakładka niż !frame, a nie jej element potomny.
            inside=widget==page.frame or str(widget).startswith(str(page.frame)+'.')
            if inside and page.canvas.winfo_ismapped():
                number=getattr(event,'num',None)
                if number in (4,5):
                    step=-1 if number==4 else 1
                else:
                    delta=getattr(event,'delta',0)
                    if not delta:
                        return 'break'
                    step=(-1 if delta>0 else 1)*max(1,int(abs(delta)/120))
                page.canvas.yview_scroll(step*3,'units')
                return 'break'

    def _browse_setting(self,key,kind):
        if self.running:
            return
        value=self.vars[key].get()
        initial=str(Path(value).expanduser().parent) if value else str(APP_DIR)
        if kind=='directory':
            result=filedialog.askdirectory(title='Wybierz folder',initialdir=value if Path(value).is_dir() else str(APP_DIR))
        else:
            result=filedialog.askopenfilename(title='Wybierz plik',initialdir=initial)
        if result:
            self.vars[key].set(result)

    def collect_settings(self):
        settings={}
        for key,var in self.vars.items():
            default=DEFAULTS[key]
            try:
                if isinstance(var,tk.BooleanVar):
                    value=int(var.get())
                elif isinstance(default,float) or key in ('TARGET_SIZE_MB','SIZE_RESERVE_PERCENT','SIZE_TOLERANCE_PERCENT'):
                    value=float(var.get().strip().replace(',','.'))
                    if value.is_integer():
                        value=int(value)
                elif isinstance(default,int):
                    value=int(var.get().strip())
                else:
                    value=var.get().strip()
                settings[key]=value
            except (ValueError,tk.TclError):
                label={'TARGET_SIZE_MB':'Docelowy rozmiar','CRF':'CRF','THREADS':'Limit wątków',
                       'AUDIO_CHANNELS':'Liczba kanałów'}.get(key,key)
                raise ValueError(f'{label}: wpisz poprawną liczbę.')
        if self.mode.get()=='crf':
            settings['TARGET_SIZE_MB']=0
        else:
            require(settings['TARGET_SIZE_MB']>0,'Docelowy rozmiar musi być większy od 0 MB.')
        old={key:globals()[key] for key in SETTINGS_KEYS}
        try:
            globals().update({key:settings[key] for key in SETTINGS_KEYS})
            validate()
        finally:
            globals().update(old)
        pairs={'mp4':'mp4','matroska':'mkv','mov':'mov','webm':'webm','avi':'avi'}
        if settings['OUTPUT_FORMAT'] in pairs:
            require(settings['OUTPUT_EXTENSION']==pairs[settings['OUTPUT_FORMAT']],
                    f"Dla {settings['OUTPUT_FORMAT']} ustaw rozszerzenie {pairs[settings['OUTPUT_FORMAT']] }.")
        if settings['OUTPUT_FORMAT'] not in ('mp4','mov'):
            require(not settings['MOVFLAGS'],'Dla kontenera innego niż MP4/MOV wyczyść opcje MOVFLAGS w zakładce „Więcej”.')
        for key in ('OUTPUT_DIR','TEMP_DIR'):
            require(settings[key],f'Wybierz folder: {key}.')
            settings[key]=str(Path(settings[key]).expanduser().absolute())
        return settings

    def _settings_to_vars(self,settings):
        self.vars['FORCE_DAR_16_9'].set(settings.get('FORCE_DAR_16_9',0))
        for key in DEFAULTS:
            if key in settings:
                self.vars[key].set(settings[key])
        self.mode.set('size' if float(settings.get('TARGET_SIZE_MB',0)) else 'crf')
        if self.mode.get()=='crf':
            self.vars['TARGET_SIZE_MB'].set(DEFAULTS['TARGET_SIZE_MB'])
        self._mode_changed()

    def reset_settings(self):
        if self.running:
            return
        self._settings_to_vars(copy.deepcopy(DEFAULTS))
        self.tool_status.set('Przywrócono ustawienia początkowe.')

    def profiles_path(self):
        return user_config_path().with_name('profile.json')

    def save_profile(self):
        if not self.running:return ProfileManager(self,capture=True)

    def load_profile(self):
        if not self.running:return ProfileManager(self)

    def capture_profile(self,name,description='',include_filter=True):
        settings=self.collect_settings()
        chosen=self._selected_entries()
        if chosen:settings=entry_settings(settings,chosen[0])
        vf=chosen[0].get('filter','') if include_filter and chosen else None
        return normalise_profile({'name':name,'description':description,'settings':settings,'filter':vf})

    def apply_named_profile(self,profile,target_ids,include_filter=True):
        require(not self.running,'Zatrzymaj konwersję przed zmianą profilu.')
        profile=normalise_profile(profile)
        ids=set(target_ids)
        targets=[e for e in self.entries if e['id'] in ids]
        require(targets,'Zaznacz filmy w kolejce albo wybierz całą kolejkę.')
        changes=[]
        for entry in targets:
            updated=copy.deepcopy(entry)
            updated.update(settings=copy.deepcopy(profile['settings']),profile_name=profile['name'])
            if profile['settings'].get('TRACKS_JSON'):updated.pop('tracks',None)
            if include_filter and profile['filter'] is not None:updated['filter']=profile['filter']
            if updated!=entry:changes.append((entry,updated))
        if not changes:return 0
        self._checkpoint_queue()
        for entry,updated in changes:
            entry.update(updated,status='waiting',message='',output='')
            self.progress_rows.pop(entry['id'],None)
        self._queue_changed();self._selection_changed()
        self._log(f'Przypisano profil „{profile["name"]}” do {len(changes)} filmów. Zmianę można cofnąć.','success')
        self.detail_var.set(f'Profil: {profile["name"]} • {len(changes)} filmów. Cofnij przywraca poprzednie parametry i filtry.')
        return len(changes)

    def clear_entry_profiles(self,target_ids):
        require(not self.running,'Zatrzymaj konwersję przed zmianą profilu.')
        ids=set(target_ids)
        targets=[e for e in self.entries if e['id'] in ids and e.get('settings')]
        if not targets:return 0
        self._checkpoint_queue()
        for entry in targets:
            entry.pop('settings',None);entry.pop('profile_name',None)
            entry.update(status='waiting',message='',output='')
            self.progress_rows.pop(entry['id'],None)
        self._queue_changed();self._selection_changed()
        self.detail_var.set(f'{len(targets)} filmów korzysta teraz z parametrów panelu. Filtry filmów są zachowane.')
        return len(targets)

    def open_auto_crop(self):
        if self.running:return
        selected=self._selected_entries()
        if not selected:
            messagebox.showinfo('Wykrywanie pasów','Zaznacz film w kolejce.')
            return
        editor=FilterEditor(self,selected)
        crop=next((item for item in editor.items if parse_video_filter(item['raw'])['kind']=='crop'),None)
        if crop:editor._refresh(crop['id'])
        editor.start_auto_crop()

    def open_track_selector(self):
        if self.running:return
        if self._track_selector is not None and self._track_selector.window.winfo_exists():
            self._track_selector.window.lift();return self._track_selector
        chosen=self._selected_entries()
        if not chosen:
            messagebox.showinfo('Dźwięk i napisy','Zaznacz film w kolejce.');return
        try:
            self._configure_tools()
            return TrackSelector(self,chosen,executable('ffmpeg'),executable('ffprobe'))
        except (ValueError,OSError) as exc:messagebox.showerror('Dźwięk i napisy',str(exc))

    def export_only_subtitles(self):
        if self.running:return
        chosen=self._selected_entries()
        if not chosen:messagebox.showinfo('Eksport SRT','Zaznacz film w kolejce.');return
        if self._track_selector is not None:self._track_selector.close()
        try:
            self._configure_tools()
            return TrackSelector(self,chosen,executable('ffmpeg'),executable('ffprobe'),export_only=True)
        except (ValueError,OSError) as exc:messagebox.showerror('Eksport SRT',str(exc))

    def open_ts_control(self):
        if self.running:return
        if self._ts_window is not None:self._ts_window.window.lift();return self._ts_window
        chosen=self._selected_entries()
        if not chosen:messagebox.showinfo('Kontrola TS','Zaznacz jeden film TS w kolejce.');return
        try:
            require(Path(chosen[0]['path']).suffix.lower() in ('.ts','.mts','.m2ts'),'Wybierz plik TS, MTS lub M2TS.')
            self._configure_tools()
            return TsRepairWindow(self,chosen[0],executable('ffmpeg'),executable('ffprobe'))
        except (ValueError,OSError) as exc:messagebox.showerror('Kontrola TS',str(exc))

    def apply_track_selection(self,spec,target_ids,external_subtitles=None,external_entry_id=None):
        require(not self.running,'Zatrzymaj konwersję przed zmianą ścieżek.')
        spec=normalise_track_spec(spec);ids=set(target_ids)
        targets=[e for e in self.entries if e['id'] in ids]
        require(targets,'Nie wybrano filmów docelowych.')
        external=None if external_subtitles is None else normalise_external_subtitles(external_subtitles)
        require(external is None or any(e['id']==external_entry_id for e in targets),'Nie wybrano filmu dla zewnętrznych SRT.')
        targets=[e for e in targets if e.get('tracks')!=spec or
                 external is not None and e['id']==external_entry_id and e.get('external_subtitles',[])!=external]
        if not targets:return 0
        self._checkpoint_queue()
        for entry in targets:
            entry.update(tracks=copy.deepcopy(spec),status='waiting',message='',output='')
            if external is not None and entry['id']==external_entry_id:
                if external:entry['external_subtitles']=copy.deepcopy(external)
                else:entry.pop('external_subtitles',None)
            self.progress_rows.pop(entry['id'],None)
        self._queue_changed();self._selection_changed()
        self.detail_var.set(f'Zapisano wybór audio i napisów dla {len(targets)} filmów. Zmianę można cofnąć.')
        self._log(self.detail_var.get(),'success')
        return len(targets)


    def set_scale(self):
        value=self.scale_choice.get()
        if value=='Bez skalowania':
            vf=''
        elif value=='960 × 540, DAR 16:9':
            vf='scale=960:540:flags=lanczos'
            self.vars['FORCE_DAR_16_9'].set(True)
        else:
            vf='scale='+value.split(' ')[0]+':-2:flags=lanczos'
        self.vars['VIDEO_FILTER'].set(vf)

    def _refresh_video_filter_preview(self,*args):
        try:
            self.video_filter_effective.set(effective_video_filter({
                'VIDEO_FILTER':self.vars['VIDEO_FILTER'].get(),
                'FORCE_DAR_16_9':int(self.vars['FORCE_DAR_16_9'].get())}) or '(brak filtra wspólnego)')
        except (ValueError,tk.TclError):
            self.video_filter_effective.set('Sprawdź ustawienia filtra i proporcji.')

    def set_test_file(self):
        chosen=self._selected_entries()
        if chosen:
            self.vars['TEST_FILE'].set(chosen[0]['path'])
        else:
            messagebox.showinfo('Próbka','Zaznacz jeden film w kolejce.')
    def _queue_path(self,backup=False):
        return user_config_path().with_name('kolejka_kopia.json' if backup else 'kolejka.json')

    def _queue_payload(self):
        return {'app':'Konwerter Wideo','version':APP_VERSION,'entries':copy.deepcopy(self.entries)}

    def _read_queue(self,path):
        data=json.loads(Path(path).read_text(encoding='utf-8-sig'))
        raw=data.get('entries') if isinstance(data,dict) else None
        require(isinstance(raw,list),'Nieprawidłowa zapisana kolejka.')
        result=[]
        ids=set()
        for item in raw:
            require(isinstance(item,dict) and isinstance(item.get('path'),str) and item['path'].strip(),
                    'Nieprawidłowy plik w zapisanej kolejce.')
            require(isinstance(item.get('filter',''),str),'Nieprawidłowy filtr w zapisanej kolejce.')
            iid=str(item.get('id',''))
            if not iid or iid in ids:
                iid=uuid.uuid4().hex
            ids.add(iid)
            status=item.get('status','waiting')
            if status not in ('waiting','done','skipped','review','error','cancelled'):
                status='waiting'
            entry={'id':iid,'path':item['path'],'filter':item.get('filter',''),
                           'enabled':bool(item.get('enabled',True)),'status':status,
                           'output':str(item.get('output','')),'message':str(item.get('message',''))}
            if item.get('settings'):
                entry.update(settings=profile_settings(item['settings']),profile_name=str(item.get('profile_name','Własne parametry'))[:100])
            if 'tracks' in item:entry['tracks']=normalise_track_spec(item['tracks'])
            if 'external_subtitles' in item:entry['external_subtitles']=normalise_external_subtitles(item['external_subtitles'])
            if 'ts_repair' in item:entry['ts_repair']=normalise_ts_repair(item['ts_repair'])
            result.append(entry)
        return result

    def _load_queue(self):
        path=self._queue_path()
        if not path.exists():
            return
        try:
            self.entries=self._read_queue(path)
        except (ValueError,OSError,UnicodeError) as exc:
            self.initial_warning+='\nNie można odtworzyć kolejki: '+str(exc)
            backup=self._queue_path(True)
            if backup.exists():
                try:
                    self.entries=self._read_queue(backup)
                    self.initial_warning+='\nOdtworzono ostatnią kopię kolejki.'
                except (ValueError,OSError,UnicodeError):
                    pass

    def _save_queue(self,backup=False):
        try:
            atomic_json(self._queue_path(backup),self._queue_payload())
            return True
        except OSError as exc:
            if not self._queue_save_error_shown:
                self._queue_save_error_shown=True
                self._log('Nie zapisano kolejki: '+str(exc),'warning')
                self.tool_status.set('Nie można zapamiętać kolejki. Zapisz listę przyciskiem Zapisz TXT.')
            return False

    def _checkpoint_queue(self,backup=False):
        snapshot=copy.deepcopy(self.entries)
        if not self.queue_history or self.queue_history[-1]!=snapshot:
            self.queue_history.append(snapshot)
            self.queue_history=self.queue_history[-25:]
        if backup and self.entries:
            self._save_queue(backup=True)

    def _queue_changed(self,refresh=True):
        if refresh:
            self._refresh_tree()
        else:
            self._update_queue_controls()
        self._save_queue()

    def undo_queue(self):
        if self.running or not self.queue_history:
            return
        self.entries=self.queue_history.pop()
        self._queue_changed()
        self._selection_changed()
        self._log('Cofnięto ostatnią zmianę kolejki.','success')

    def _undo_key(self,event):
        if isinstance(self.root.focus_get(),(ttk.Entry,ttk.Combobox,tk.Entry,tk.Text)):
            return
        self.undo_queue()
        return 'break'

    def restore_queue_backup(self):
        if self.running:
            return
        try:
            backup=self._read_queue(self._queue_path(True))
            self._checkpoint_queue()
            self.entries=backup
            self._queue_changed()
            self._selection_changed()
            self._log('Przywrócono kopię listy plików.','success')
        except (ValueError,OSError,UnicodeError) as exc:
            messagebox.showinfo('Kopia kolejki','Brak poprawnej kopii kolejki.\n'+str(exc),parent=self.root)

    def _selected_entries(self):
        selected=set(self.tree.selection())
        return [entry for entry in self.entries if entry['id'] in selected]

    def _hide_logs(self):
        self.logs_visible=False
        self.log_window.withdraw()

    def _show_logs(self):
        self.logs_visible=True
        self.log_window.deiconify()
        self.log_window.lift()

    def toggle_logs(self):
        if self.logs_visible:
            self._hide_logs()
        else:
            self._show_logs()

    def _tree_values(self,entry):
        path=Path(entry['path'])
        try:
            info=path.stat()
            present=stat.S_ISREG(info.st_mode)
            size=f'{info.st_size/1_000_000:.1f}' if present else '—'
        except OSError:
            size='—'
            present=False
        duration=self._queue_duration(entry,info) if present else '—'
        if not present:
            self._duration_entry_keys.pop(entry['id'],None)
        state=entry.get('status','waiting')
        label=STATUS_LABELS.get(state,state)
        if not present:
            label='Brak pliku'
        runtime=self.progress_rows.get(entry['id'],{})
        if state=='encoding' and runtime:
            label=f"{runtime.get('fraction',0)*100:.0f}% · {runtime.get('number',1)}/{runtime.get('total',1)}"
        elif state=='done':label='Gotowe · 100%'
        elif state=='review':label='100% · Do sprawdzenia A/V'
        vf=entry.get('filter','')
        if entry.get('settings'):vf=f"[{entry.get('profile_name','Profil')}] "+vf
        repair=normalise_ts_repair(entry.get('ts_repair'))
        if repair['enabled']:
            cuts=ts_active_cuts(repair);repair_label='Montaż' if repair.get('kind')=='edit26' else 'TS';vf=('['+repair_label+' −'+f'{sum(b-a for a,b in cuts):.2f} s] ' if cuts else '[Naprawa] ')+vf
        speed=f"{runtime['speed']:.2f}×" if state=='encoding' and runtime.get('speed',0)>0 else '—'
        eta=format_remaining(runtime.get('remaining')) if state=='encoding' else '—'
        return (path.name,duration,label,speed,eta,vf or '—',size)

    def _queue_duration(self,entry,info):
        if not self._duration_probe or self.destroyed:
            self._duration_entry_keys.pop(entry['id'],None)
            return '—'
        key=(os.path.normcase(str(Path(entry['path']).absolute())),info.st_size,info.st_mtime_ns,self._duration_probe)
        self._duration_entry_keys[entry['id']]=key
        if key in self._duration_cache:
            return self._duration_cache[key]
        if key not in self._duration_pending:
            self._duration_pending.add(key)
            self._duration_requests.put((key,entry['path']))
            if self._duration_thread is None:
                self._duration_thread=threading.Thread(target=self._read_durations,daemon=True)
                self._duration_thread.start()
        return '…'

    def _read_durations(self):
        # Jeden czytnik dla całej kolejki. Wątek nie odwołuje się do widżetów Tk.
        while not self._duration_cancel.is_set():
            task=self._duration_requests.get()
            if task is None or self._duration_cancel.is_set():
                return
            key,path=task
            value='—'
            try:
                if key[3]==self._duration_probe:
                    value=read_queue_duration(key[3],path,self._duration_cancel)
            except (OSError,ValueError,TypeError,KeyError,OverflowError):
                pass
            if not self._duration_cancel.is_set():
                self.events.put({'type':'duration','key':key,'value':value})

    def _duration_tool_changed(self,*_):
        if self.destroyed:
            return
        if self._duration_tool_after is not None:
            self.root.after_cancel(self._duration_tool_after)
        self._duration_tool_after=self.root.after(350,self._refresh_duration_tools)

    def _refresh_duration_tools(self):
        if self._duration_tool_after is not None:
            self.root.after_cancel(self._duration_tool_after)
            self._duration_tool_after=None
        if self.destroyed:
            return
        self._configure_tools()
        try:
            program=executable('ffprobe')
        except (OSError,ValueError):
            program=''
        if program!=self._duration_probe:
            self._duration_probe=program
            self._refresh_tree()

    def _row_options(self,entry):
        state=entry.get('status','waiting')
        tag='off' if not entry.get('enabled',True) else 'active' if state in ('analysis','encoding','verify') else state
        stripe=getattr(self,'_queue_stripes',{}).get(entry['id'],0)
        return {'values':self._tree_values(entry),'tags':(tag,f'stripe{stripe}'),
                'image':self.checkbox_images[bool(entry.get('enabled',True))]}

    def _update_queue_controls(self):
        active=sum(bool(e.get('enabled',True)) for e in self.entries)
        self.queue_count.set(f'{len(self.entries)} plików  •  {active} aktywnych')
        self.all_enabled_var.set(bool(self.entries) and active==len(self.entries))
        self.all_check.state(['alternate'] if 0<active<len(self.entries) else ['!alternate'])
        self.undo_button.state(['!disabled'] if self.queue_history and not self.running else ['disabled'])

    def _refresh_tree(self):
        selected=self.tree.selection()
        focused=self.tree.focus()
        old=set(self.tree.get_children())
        desired={e['id'] for e in self.entries}
        self._queue_stripes={entry['id']:index%2 for index,entry in enumerate(self.entries)}
        for iid in old-desired:
            self.tree.delete(iid)
            self._duration_entry_keys.pop(iid,None)
        for n,entry in enumerate(self.entries):
            iid=entry['id']
            options=self._row_options(entry)
            if iid in old:
                self.tree.item(iid,**options)
                if self.tree.index(iid)!=n:
                    self.tree.move(iid,'',n)
            else:
                self.tree.insert('','end',iid=iid,**options)
        keep=tuple(iid for iid in selected if iid in desired)
        if self.tree.selection()!=keep:
            self.tree.selection_set(keep)
        if focused in desired and self.tree.focus()!=focused:
            self.tree.focus(focused)
        self._update_queue_controls()
        self._update_drop_hint()

    def _selection_changed(self,event=None):
        entries=self._selected_entries()
        if entries:
            self.selected_path_var.set(entries[0]['path']+(f"  • Profil: {entries[0].get('profile_name','Własny')}" if entries[0].get('settings') else '  • Ustawienia panelu')+(f'  (+{len(entries)-1} zaznaczonych)' if len(entries)>1 else ''))
            if any(item['enabled'] for item in normalise_external_subtitles(entries[0].get('external_subtitles',[]))):
                self.selected_path_var.set(self.selected_path_var.get()+'  • MKV + zewnętrzne SRT')
            filters={e.get('filter','') for e in entries}
            self.file_filter_var.set(next(iter(filters)) if len(filters)==1 else '')
        else:
            self.selected_path_var.set('Wybierz plik z kolejki, aby edytować jego filtr.')
            self.file_filter_var.set('')

    def _checkbox_at(self,event):
        if self.tree.identify_column(event.x)!='#0':
            return ''
        if self.tree.identify_region(event.x,event.y) not in ('tree','cell'):
            return ''
        return self.tree.identify_row(event.y)

    def _tree_click(self,event):
        self._checkbox_pressed=None
        iid=self._checkbox_at(event)
        if not iid:
            return
        if not self.running:
            self._checkbox_pressed=iid
            self.tree.focus_set()
            self.tree.focus(iid)
            if iid not in self.tree.selection():
                if event.state & 0x0004:
                    self.tree.selection_add(iid)
                else:
                    self.tree.selection_set(iid)
        return 'break'

    def _tree_release(self,event):
        iid=self._checkbox_pressed
        self._checkbox_pressed=None
        if not iid:
            return
        if not self.running and self._checkbox_at(event)==iid:
            entry=next((e for e in self.entries if e['id']==iid),None)
            if entry:
                self._checkpoint_queue()
                entry['enabled']=not entry.get('enabled',True)
                self.tree.item(iid,**self._row_options(entry))
                self._queue_changed(refresh=False)
        return 'break'

    def _tree_double_click(self,event):
        if self._checkbox_at(event):
            return self._tree_click(event)
        if self.tree.identify_region(event.x,event.y)=='cell':
            iid=self.tree.identify_row(event.y)
            if iid:
                self.tree.selection_set(iid)
                self.tree.focus(iid)
                if self.tree.column(self.tree.identify_column(event.x),'id')=='filter':
                    self.open_filter_editor()
                else:
                    self.show_file_info()
        return 'break'

    def _tree_space(self,event):
        if not self.tree.selection() and self.tree.focus():
            self.tree.selection_set(self.tree.focus())
        self.toggle_selected()
        return 'break'

    def set_all_enabled(self):
        if self.running or not self.entries:
            return
        self._checkpoint_queue()
        active=bool(self.all_enabled_var.get())
        for entry in self.entries:
            entry['enabled']=active
        self._queue_changed()

    def toggle_all_enabled(self):
        if self.running or not self.entries:
            return
        self.all_enabled_var.set(not all(e.get('enabled',True) for e in self.entries))
        self.set_all_enabled()

    def _delete_key(self,event):
        if self.root.focus_get()==self.tree:
            self.remove_selected()
            return 'break'

    def _add_entries(self,entries):
        existing={os.path.normcase(str(Path(e['path']).absolute())) for e in self.entries}
        if any(os.path.normcase(str(Path(e['path']).absolute())) not in existing for e in entries):
            self._checkpoint_queue()
        added=0
        duplicates=0
        for entry in entries:
            key=os.path.normcase(str(Path(entry['path']).absolute()))
            if key in existing:
                duplicates+=1
                continue
            existing.add(key)
            entry.setdefault('id',uuid.uuid4().hex)
            entry.setdefault('enabled',True)
            entry.setdefault('filter','')
            entry['status']='waiting'
            self.entries.append(entry)
            added+=1
        self._queue_changed()
        self._log(f'Dodano {added} plików.'+(f' Pominięto duplikaty: {duplicates}.' if duplicates else ''))
        self.detail_var.set(f'W kolejce: {len(self.entries)} plików. Ustaw parametry i naciśnij Start.')
        self._auto_detect()

    def _setup_file_drop(self):
        try:
            from tkinterdnd2 import DND_FILES
            self.drop_version=enable_file_drop(self.root)
            for widget in (self.drop_surface,self.tree,self.drop_hint):
                widget.drop_target_register(DND_FILES)
                # Przy najeżdżaniu nie żądamy %D (danych plików). Pełne
                # podstawienie DnDEvent uruchamiałoby w X11 przedwczesny
                # odczyt Selection, blokując przeciąganie między oknami.
                hover=widget.register(lambda:self._drop_enter(None))
                leave=widget.register(self._drop_leave)
                widget.tk.call('bind',str(widget),'<<DropEnter>>',hover)
                widget.tk.call('bind',str(widget),'<<DropPosition>>',hover)
                widget.tk.call('bind',str(widget),'<<DropLeave>>',leave)
                widget.dnd_bind('<<Drop>>',self._files_dropped)
            self.drop_available=True
        except (ImportError,RuntimeError,tk.TclError) as exc:
            self.drop_error=str(exc)
            self._log('Przeciąganie plików jest niedostępne: '+str(exc)+
                      '. Dla pliku .py zainstaluj: python -m pip install tkinterdnd2==0.7.0','warning')
        self._update_drop_hint()

    def _drop_allowed(self):
        return (self.drop_available and not self.running and not self.closing and not self.destroyed
                and self.root.grab_current() in (None,self.root))

    def _update_drop_hint(self):
        if not hasattr(self,'drop_hint'):
            return
        if self.drop_available and not self.running and (not self.entries or self._drop_hover):
            self.drop_hint.configure(style='DropActive.TLabel' if self._drop_hover else 'DropHint.TLabel',
                text='Upuść, aby dodać filmy do kolejki' if self._drop_hover else
                     'Przeciągnij filmy, foldery lub listy TXT\nMożesz dodać kilka pozycji naraz')
            self.drop_hint.place(relx=.5,rely=.56,anchor='center')
            self.drop_hint.lift()
        else:
            self.drop_hint.place_forget()

    def _drop_enter(self,event):
        if not self._drop_allowed():
            return 'refuse_drop'
        self._drop_hover=True
        self._update_drop_hint()
        return 'copy'

    def _drop_leave(self,event=None):
        self._drop_hover=False
        self._update_drop_hint()

    def _files_dropped(self,event):
        self._drop_leave()
        if not self._drop_allowed():
            return 'refuse_drop'
        try:
            entries,rejected=video_drop_entries(event.data,self.root.tk,containers=True)
        except (ValueError,OSError,tk.TclError) as exc:
            self._log('Nie można odczytać przeciągniętych plików: '+str(exc),'warning')
            return 'refuse_drop'
        if entries:
            if any(e.get('kind') for e in entries):
                ImportSourcesDialog(self,[e['path'] for e in entries],rejected)
                return 'copy'
            before=len(self.entries)
            self._add_entries(entries)
            added=len(self.entries)-before
            duplicates=len(entries)-added
            self.detail_var.set(f'Dodano przeciągnięciem: {added}. '+
                                (f'Duplikaty: {duplicates}. ' if duplicates else '')+
                                (f'Pominięto inne / niedostępne pliki: {len(rejected)}. ' if rejected else '')+
                                ('Zmianę można cofnąć.' if added else ''))
        if rejected:
            self._log(f'Pominięto {len(rejected)} przeciągniętych pozycji.','warning')
            for name,reason in rejected[:6]:
                self._log(name+': '+reason,'warning')
            if not entries:
                self.detail_var.set('Nie dodano filmów. Przeciągnij lokalne pliki wideo, np. MP4, MKV lub AVI.')
        return 'copy' if entries else 'refuse_drop'

    def add_files(self):
        if self.running:
            return
        names=filedialog.askopenfilenames(title='Dodaj filmy do kolejki',filetypes=[('Filmy','*.mp4 *.mkv *.avi *.mov *.ts *.mts *.m2ts *.wmv *.webm *.m4v *.mpg *.mpeg *.vob'),('Wszystkie pliki','*')])
        if names:
            self._add_entries([{'path':str(Path(name).absolute())} for name in names])

    def add_folder(self):
        if self.running:
            return
        folder=filedialog.askdirectory(title='Dodaj filmy z folderu')
        if folder:
            ImportSourcesDialog(self,[folder])

    def import_list(self):
        if self.running:
            return
        name=filedialog.askopenfilename(title='Wczytaj listę filmów TXT',filetypes=[('Lista TXT','*.txt'),('Wszystkie pliki','*')])
        if not name:
            return
        try:
            entries,errors=import_text_list(name,'list' if self.list_base.get()=='Katalog listy TXT' else 'cwd')
            self._add_entries(entries)
            self._log(f'Wczytana lista: {name}')
            if errors:
                for error in errors:
                    self._log(error,'error')
                messagebox.showwarning('Błędy na liście',f'Dodano poprawne wiersze. Błędne wiersze: {len(errors)}.\n\n'+'\n'.join(errors[:8]))
        except (ValueError,OSError,UnicodeError) as exc:
            messagebox.showerror('Nie wczytano listy',str(exc))

    def export_list(self):
        if self.running:
            return
        entries=[e for e in self.entries if e.get('enabled',True)]
        if not entries:
            messagebox.showinfo('Lista','Brak aktywnych plików do zapisania.')
            return
        name=filedialog.asksaveasfilename(title='Zapisz aktywne pliki jako listę TXT',defaultextension='.txt',filetypes=[('Lista TXT','*.txt')])
        if name:
            try:
                self._safe_export_path(name)
                Path(name).write_text('\n'.join(serialise_entry(e) for e in entries)+'\n',encoding='utf-8-sig')
                self._log(f'Zapisano listę: {name}','success')
            except (ValueError,OSError) as exc:
                messagebox.showerror('Nie zapisano listy',str(exc))

    def toggle_selected(self):
        if self.running:
            return
        chosen=self._selected_entries()
        if not chosen:
            return
        self._checkpoint_queue()
        target=not all(e.get('enabled',True) for e in chosen)
        for entry in chosen:
            entry['enabled']=target
        self._queue_changed()

    def move_selected(self,direction):
        if self.running:
            return
        chosen=set(self.tree.selection())
        checkpointed=False
        indexes=range(len(self.entries)) if direction<0 else range(len(self.entries)-1,-1,-1)
        for n in indexes:
            target=n+direction
            if self.entries[n]['id'] in chosen and 0<=target<len(self.entries) and self.entries[target]['id'] not in chosen:
                if not checkpointed:
                    self._checkpoint_queue()
                    checkpointed=True
                self.entries[n],self.entries[target]=self.entries[target],self.entries[n]
        self._queue_changed()
        if chosen:
            self.tree.see(next(iter(chosen)))

    def remove_selected(self):
        if self.running:
            return
        chosen=set(self.tree.selection())
        if not chosen:
            return
        self._checkpoint_queue(backup=True)
        self.entries=[e for e in self.entries if e['id'] not in chosen]
        self._queue_changed()
        self._selection_changed()

    def clear_queue(self):
        if self.running or not self.entries:
            return
        if not messagebox.askyesno('Wyczyścić kolejkę?',
                f'Usunąć z kolejki {len(self.entries)} plików?\n'
                'Pliki na dysku pozostaną. Listę możesz przywrócić przyciskiem Cofnij lub Przywróć kopię.',
                parent=self.root):
            return
        self._checkpoint_queue(backup=True)
        self.entries=[]
        self._queue_changed()
        self._selection_changed()

    def apply_file_filter(self):
        if self.running:
            return
        chosen=self._selected_entries()
        if not chosen:
            messagebox.showinfo('Filtr pliku','Zaznacz przynajmniej jeden film.')
            return
        value=self.file_filter_var.get().strip()
        if '\n' in value or '\r' in value:
            messagebox.showerror('Filtr','Wpisz filtr w jednym wierszu.')
            return
        if any(entry.get('filter','')!=value for entry in chosen):
            self._checkpoint_queue()
        for entry in chosen:
            entry['filter']=value
            entry['status']='waiting'
        self._queue_changed()
        self._log(f'Zmieniono filtr dla {len(chosen)} plików: {value or "bez filtra"}.')

    def open_filter_editor(self):
        if self.running:
            return
        chosen=self._selected_entries()
        if not chosen:
            messagebox.showinfo('Edytor filtrów','Zaznacz film w kolejce.',parent=self.root)
            return
        return FilterEditor(self,chosen)

    def open_clone_filters(self):
        if self.running:
            return
        if len(self.entries)<2:
            messagebox.showinfo('Klonowanie filtrów','Dodaj do kolejki co najmniej dwa filmy.',parent=self.root)
            return
        selected=self._selected_entries()
        focused=self.tree.focus()
        source=next((e for e in selected if e['id']==focused),None)
        source=source or (selected[0] if selected else next((e for e in self.entries if e.get('filter','').strip()),self.entries[0]))
        return FilterCloneDialog(self,source['id'],[e['id'] for e in selected if e['id']!=source['id']])

    def clone_file_filters(self,source_id,target_ids,mode='replace'):
        require(not self.running,'Zakończ bieżącą konwersję przed klonowaniem filtrów.')
        require(mode in ('replace','append'),'Wybierz sposób klonowania filtrów.')
        by_id={e['id']:e for e in self.entries}
        require(source_id in by_id,'Nie znaleziono filmu źródłowego w kolejce.')
        source=by_id[source_id]
        value=source.get('filter','')
        require(value.strip(),'Film źródłowy nie ma filtrów. Wybierz inny film lub najpierw zapisz jego filtry.')
        require('\n' not in value and '\r' not in value,'Filtry źródła muszą być zapisane w jednym wierszu.')
        targets=list(dict.fromkeys(iid for iid in target_ids if iid!=source_id))
        require(targets,'Zaznacz co najmniej jeden film docelowy.')
        require(all(iid in by_id for iid in targets),'Lista filmów zmieniła się. Otwórz ponownie klonowanie.')
        changes=[]
        for iid in targets:
            entry=by_id[iid]
            old=entry.get('filter','')
            result=','.join(filter(None,[old.strip(),value.strip()])) if mode=='append' else value
            require('\n' not in result and '\r' not in result,'Filtry filmu docelowego muszą być zapisane w jednym wierszu.')
            if result!=old:
                changes.append((entry,result))
        if not changes:
            self._log('Wybrane filmy mają już takie same filtry jak źródło.','success')
            self.detail_var.set('Wybrane filmy mają już takie same filtry.')
            return 0
        self._checkpoint_queue()
        for entry,result in changes:
            entry.update(filter=result,status='waiting',message='')
        self._queue_changed()
        self._selection_changed()
        action='Dopisano' if mode=='append' else 'Skopiowano'
        self._log(f'{action} filtry z „{Path(source["path"]).name}” do {len(changes)} filmów. Zmianę można cofnąć.','success')
        self.detail_var.set(f'{action} filtry. Liczba zmienionych filmów: {len(changes)}.')
        return len(changes)

    def _modal(self,title,geometry):
        win=tk.Toplevel(self.root)
        win.title(title)
        win.geometry(geometry)
        themed(win,background='PANEL')
        win.transient(self.root)
        return win

    def crop_dialog(self):
        if self.running:
            return
        chosen=self._selected_entries()
        if not chosen:
            messagebox.showinfo('Crop','Zaznacz film lub kilka filmów w kolejce.')
            return
        win=self._modal('Kalkulator crop — obcięcie krawędzi','540x580')
        body=ttk.Frame(win,style='Panel.TFrame',padding=20)
        body.pack(fill='both',expand=True)
        ttk.Label(body,text='Obetnij krawędzie',style='Section.TLabel').pack(anchor='w')
        ttk.Label(body,text='Wpisz rozdzielczość źródłową i liczbę pikseli\ndo usunięcia z każdej strony.',style='Muted.TLabel').pack(anchor='w',pady=(8,12))
        values={}
        grid=ttk.Frame(body,style='Panel.TFrame')
        grid.pack(fill='x')
        for i,(key,label,default) in enumerate([('w','Szerokość źródła',1920),('h','Wysokość źródła',1080),('left','Lewa',0),('right','Prawa',0),('top','Góra',0),('bottom','Dół',0)]):
            values[key]=tk.StringVar(value=str(default))
            ttk.Label(grid,text=label,style='Panel.TLabel').grid(row=i,column=0,sticky='w',pady=4)
            ttk.Entry(grid,textvariable=values[key],width=16).grid(row=i,column=1,sticky='ew',padx=(20,0),pady=4)
        grid.columnconfigure(1,weight=1)
        result=tk.StringVar()
        themed(ttk.Label(body,textvariable=result,style='Panel.TLabel',foreground=ACCENT,wraplength=460),foreground='ACCENT').pack(anchor='w',pady=12)
        def calculate(apply=False):
            try:
                v={key:int(var.get()) for key,var in values.items()}
                require(all(x>=0 for x in v.values()),'Wartości nie mogą być ujemne.')
                w,h=v['w']-v['left']-v['right'],v['h']-v['top']-v['bottom']
                require(w>0 and h>0,'Obcięcie usuwa cały obraz.')
                require(all(x%2==0 for x in (w,h,v['left'],v['top'])),'Dla typowego obrazu 4:2:0 użyj parzystych wymiarów i pozycji crop.')
                crop=f"crop={w}:{h}:{v['left']}:{v['top']}"
                result.set(f'{crop}\nWynik: {w} × {h}')
                if apply:
                    self._checkpoint_queue()
                    for entry in chosen:
                        old=entry.get('filter','')
                        entry['filter']=crop+(','+old if old else '')
                    self._queue_changed()
                    self._selection_changed()
                    win.destroy()
            except ValueError as exc:
                result.set(str(exc))
        row=ttk.Frame(body,style='Panel.TFrame')
        row.pack(fill='x',pady=6)
        ttk.Button(row,text='Przelicz',command=calculate).pack(side='left')
        ttk.Button(row,text='Dodaj przed filtrem pliku',command=lambda:calculate(True),style='Accent.TButton').pack(side='right')
        ttk.Label(body,text='Wartości początkowe 1920 × 1080 są przykładem.\nSprawdź rozdzielczość przez „Informacje”.',style='Muted.TLabel').pack(anchor='w',pady=10)
        calculate()
        win.grab_set()

    def _configure_tools(self):
        global _TOOL_PATHS,_TOOL_DIRS,FFMPEG_ENGINE
        FFMPEG_ENGINE=self.vars['FFMPEG_ENGINE'].get()
        _TOOL_PATHS={'ffmpeg':self.vars['FFMPEG_PATH'].get().strip(),'ffprobe':self.vars['FFPROBE_PATH'].get().strip()}
        _TOOL_DIRS=[str(Path(e['path']).parent) for e in self.entries]
        _TOOL_DIRS += [str(Path(p).parent) for p in _TOOL_PATHS.values() if p]

    def _resolve_tool_fields(self):
        self._configure_tools()
        messages = []
        paths={}
        missing=[]
        for program, key in (
            ('ffmpeg', 'FFMPEG_PATH'),
            ('ffprobe', 'FFPROBE_PATH'),
        ):
            try:
                path = executable(program)
                paths[program]=path
                self.vars[key].set(path)
                messages.append(f'{program}: {path}')
            except (ValueError, OSError) as exc:
                missing.append((key,str(exc)))
                messages.append(str(exc))

        self._configure_tools()
        self.tool_status.set('   •   '.join(messages))
        self._refresh_duration_tools()
        return paths,missing

    def _auto_detect(self):
        if not self.running:
            self._resolve_tool_fields()

    def check_tools(self):
        if self.running:
            return
        paths,missing=self._resolve_tool_fields()
        if missing:
            messagebox.showerror('Programy','\n\n'.join(message for _,message in missing),parent=self.root)
            return
        self.tool_status.set('Sprawdzanie FFmpeg i ffprobe…')
        def run():
            try:
                lines=validate_tool_programs(paths)
                self.events.put({'type':'tools_ok','text':'\n\n'.join(lines)})
            except (OSError,ValueError,subprocess.TimeoutExpired) as exc:
                self.events.put({'type':'tools_error','message':str(exc)})
        threading.Thread(target=run,daemon=True).start()

    def show_file_info(self):
        chosen=self._selected_entries()
        if not chosen:
            return
        self._configure_tools()
        try:
            program=executable('ffprobe')
        except ValueError as exc:
            messagebox.showerror('Informacje',str(exc))
            return
        path=chosen[0]['path']
        win=self._modal('Informacje o filmie','760x540')
        text=themed(tk.Text(win,background=BG,foreground=FG,relief='flat',wrap='word',padx=16,pady=16),background='BG',foreground='FG')
        text.pack(fill='both',expand=True)
        text.insert('end','Odczytywanie informacji…')
        text.configure(state='disabled')
        def run():
            try:
                proc=subprocess.run([program,'-v','error','-show_format','-show_streams','-of','json',path],capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=25,**process_options())
                require(proc.returncode==0,proc.stderr or 'Błąd ffprobe.')
                data=json.loads(proc.stdout)
                fmt=data.get('format',{})
                lines=[path,'',f"Kontener: {fmt.get('format_long_name','—')}",f"Czas: {fmt.get('duration','—')} s",f"Rozmiar: {int(fmt.get('size',0))/1_000_000:.2f} MB",'']
                for stream in data.get('streams',[]):
                    kind=stream.get('codec_type')
                    lines.append(f"Ścieżka #{stream.get('index')} • {kind} • {stream.get('codec_name','—')}")
                    if kind=='video':
                        lines.append(f"  {stream.get('width')} × {stream.get('height')} | FPS: {stream.get('avg_frame_rate')} | {stream.get('pix_fmt','—')}")
                    if kind=='audio':
                        lines.append(f"  {stream.get('channels','—')} kanałów | {stream.get('sample_rate','—')} Hz | {stream.get('channel_layout','—')}")
                    lines.append(f"  język: {stream.get('tags',{}).get('language','—')} | start: {stream.get('start_time','—')} s | długość: {stream.get('duration','—')} s")
                value='\n'.join(lines)
            except (ValueError,OSError,subprocess.TimeoutExpired) as exc:
                value=str(exc)
            self.events.put({'type':'info','widget':text,'text':value})
        threading.Thread(target=run,daemon=True).start()
    def _lock_controls(self,locked):
        for widget in self.settings_widgets:
            try:
                if locked:
                    widget.state(['disabled'])
                else:
                    widget.state(['!disabled'])
                    if isinstance(widget,ttk.Combobox):
                        widget.state(['readonly'])
            except tk.TclError:
                pass
        self.stop_button.state(['!disabled'] if locked else ['disabled'])
        if not locked:
            self._mode_changed()
            self._update_queue_controls()

    def start_job(self,force_sample=False):
        if self.running:
            return
        try:
            settings=self.collect_settings()
            entries=[copy.deepcopy(e) for e in self.entries if e.get('enabled',True)]
            require(entries,'Dodaj i włącz co najmniej jeden film w kolejce.')
            if force_sample or settings['TEST_MODE']:
                settings['TEST_MODE']=1
                wanted=settings['TEST_FILE']
                selected_ids={e['id'] for e in self._selected_entries()}
                if wanted:
                    matches=[e for e in entries if same_file(Path(e['path']),Path(wanted).expanduser())]
                    require(matches,'Plik próbki musi być aktywny w kolejce. Dodaj go albo wyczyść pole „Plik próbki”.')
                else:
                    matches=[e for e in entries if e['id'] in selected_ids] or entries
                entries=[matches[0]]
                settings['TEST_FILE']=''
            paths,missing=self._resolve_tool_fields()
            if missing:
                self.tabs.select(self.programs_tab)
                getattr(self,'field_'+missing[0][0]).focus_set()
                raise ValueError('Nie można rozpocząć konwersji. Wymagane są FFmpeg i FFprobe.\n\n'+
                                 '\n\n'.join(message for _,message in missing))
            for name,key in (('ffmpeg','FFMPEG_PATH'),('ffprobe','FFPROBE_PATH')):
                settings[key]=paths[name]
            original_settings=self.collect_settings()
            preflight(entries,settings)
            # Własny folder roboczy nie zależy od aktualnego katalogu systemu.
            self.job_dir=Path(tempfile.mkdtemp(prefix='konwerter-job.'))
            self.cancel_path=self.job_dir/'stop'
            config_path=self.job_dir/'zadanie.json'
            event_path=self.job_dir/'zdarzenia.jsonl'
            event_path.touch()
            atomic_json(config_path,{'settings':settings,'entries':entries,'cancel_path':str(self.cancel_path)})
            self._save_preferences(original_settings)
            command=worker_command(config_path)
            options=process_options()
            if os.name!='nt':
                options['start_new_session']=True
            diagnostic_path=self.job_dir/'start_procesu.log'
            with diagnostic_path.open('wb') as diagnostic:
                self.job=subprocess.Popen(command,stdin=subprocess.DEVNULL,stdout=diagnostic,
                                          stderr=subprocess.STDOUT,**options)
        except (ValueError,OSError) as exc:
            if self.job_dir:
                shutil.rmtree(self.job_dir,ignore_errors=True)
                self.job_dir=None
            messagebox.showerror('Nie rozpoczęto konwersji',str(exc))
            return
        self.running=True
        self._lock_controls(True)
        self.current_ids=[e['id'] for e in entries]
        self.current_index=-1
        self.current_settings=settings
        self.completed=0
        self.started_at=time.monotonic()
        self.last_result=None
        self.fatal_error=''
        self.was_cancelled=False
        for entry in self.entries:
            if entry['id'] in self.current_ids:
                entry.update(status='waiting',output='',message='')
                self.progress_rows.pop(entry['id'],None)
        self._refresh_tree()
        self._save_queue()
        self.stage_var.set('Przygotowanie konwersji')
        self.detail_var.set('Sprawdzanie kodeków, filtrów i źródeł…')
        self.file_progress['value']=self.all_progress['value']=0
        self.percent_var.set('0%')
        self.queue_progress_var.set(f'Kolejka: 0 / {len(entries)}')
        self.pass_var.set('Próbka' if settings['TEST_MODE'] else 'Cała kolejka')
        self._log('\n'+datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')+'  •  Początek sesji','success')
        self._log(f"Tryb: {'próbka' if settings['TEST_MODE'] else 'pełne filmy'} | {settings['VIDEO_CODEC']} | cel {settings['TARGET_SIZE_MB']} MB | CRF {settings['CRF']}")
        proc=self.job
        def reader():
            try:
                for line in read_worker_journal(event_path,proc):
                    try:
                        event=json.loads(line)
                        if not isinstance(event,dict) or 'type' not in event:
                            raise ValueError()
                    except ValueError:
                        event={'type':'log','text':line.rstrip(),'level':'error'}
                    self.events.put(event)
            except OSError as exc:
                self.events.put({'type':'fatal','message':f'Nie można odczytać postępu konwersji: {exc}'})
            finally:
                code=proc.wait()
                if code:
                    try:
                        details=diagnostic_path.read_text(encoding='utf-8',errors='replace').strip()
                        if details:self.events.put({'type':'log','text':details[-12000:],'level':'error'})
                    except OSError:pass
                self.events.put({'type':'process_exit','code':code,'pid':proc.pid})
        self.worker_thread=threading.Thread(target=reader,daemon=True)
        self.worker_thread.start()

    def stop_job(self):
        if not self.running or not self.job:
            return
        try:
            self.cancel_path.touch()
        except OSError as exc:
            self._log(f'Nie można zapisać sygnału zatrzymania: {exc}','error')
        self.was_cancelled=True
        self.stage_var.set('Zatrzymywanie i sprzątanie plików tymczasowych…')
        self.stop_button.state(['disabled'])
        self._log('Zlecono zatrzymanie bieżącego pliku i pozostałej kolejki.','warning')
        proc=self.job
        self.root.after(10000,lambda:self._force_stop(proc))

    def _force_stop(self,proc):
        if proc is not self.job or proc.poll() is not None:
            return
        self._log('Proces nie odpowiedział na zatrzymanie; kończę procesy FFmpeg.','warning')
        if os.name=='nt':
            subprocess.Popen(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**process_options())
        else:
            import signal
            try:
                os.killpg(proc.pid,signal.SIGKILL)
            except ProcessLookupError:
                pass

    def _entry_at(self,index):
        if 0<=index<len(self.current_ids):
            iid=self.current_ids[index]
            return next((e for e in self.entries if e['id']==iid),None)
        return None

    def _poll_events(self):
        try:
            # Limit utrzymuje responsywność także przy bardzo obszernym dzienniku TS.
            for _ in range(250):
                try:
                    event=self.events.get_nowait()
                except queue.Empty:
                    break
                self._handle_event(event)
        finally:
            if not self.destroyed:
                self.root.after(100,self._poll_events)

    def _update_queue_progress(self,current=None):
        by_id={e['id']:e for e in self.entries}
        pending=[]
        weights=[]
        for iid in self.current_ids:
            entry=by_id.get(iid)
            if not entry:continue
            runtime=self.progress_rows.get(iid,{})
            duration=runtime.get('duration',0)
            if not duration:
                value=self._duration_cache.get(self._duration_entry_keys.get(iid),'')
                try:duration=seconds(value)
                except (ValueError,TypeError):duration=0
            settings=entry_settings(self.current_settings,entry)
            if settings['TEST_MODE'] and duration and not runtime.get('duration'):
                duration=max(0,min(duration-seconds(settings['TEST_START']),seconds(settings['TEST_DURATION'])))
            passes=runtime.get('total',2 if settings['TARGET_SIZE_MB'] else 1)
            weight=duration*passes
            terminal=entry.get('status') in ('done','review','error','skipped','cancelled')
            fraction=1 if terminal else runtime.get('fraction',0)
            weights.append((weight,fraction))
            if not terminal and entry.get('status')=='waiting':pending.append(weight)
        if weights and all(w>0 for w,f in weights):
            overall=sum(w*f for w,f in weights)/sum(w for w,f in weights)
        else:
            overall=(self.completed+(current or {}).get('fraction',0))/max(1,len(self.current_ids))
        self.all_progress['value']=min(100,overall*100)
        speed=(current or {}).get('speed',0)
        eta=(current or {}).get('remaining')
        queue_eta=None
        if eta is not None and speed>0 and all(w>0 for w in pending):
            queue_eta=eta+sum(pending)/speed
        self.queue_progress_var.set(f'Kolejka: {self.completed} / {len(self.current_ids)} • pozostało ≈ {format_remaining(queue_eta)}')

    def _handle_event(self,event):
        kind=event.get('type')
        index=event.get('index',self.current_index)
        entry=self._entry_at(index)
        if kind=='subtitles_exported':
            result=event['result']
            text=f"Eksport SRT: zapisano {len(result['written'])} • pominięto {len(result['skipped'])} • błędy {len(result['errors'])}"+(' • przerwano' if result['cancelled'] else '')
            self._log(text,'warning' if result['errors'] or result['cancelled'] else 'success')
            for path in result['written']:self._log('SRT: '+path,'success')
            for message in result['errors']+result['skipped']:self._log(message,'warning')
            if not self.running:self.detail_var.set(text)
        elif kind=='duration':
            key=event['key']
            self._duration_pending.discard(key)
            self._duration_cache[key]=event['value']
            for iid,current in self._duration_entry_keys.items():
                if current==key and self.tree.exists(iid):
                    self.tree.set(iid,'duration',event['value'])
        elif kind=='log':
            line=event.get('text','')
            level=event.get('level','info')
            if re.search(r'ostrzeżenie|uwaga:|awaryjn',line,re.I):
                level='warning'
            self._log(line,level)
        elif kind=='command':
            self._log('Polecenie FFmpeg: '+subprocess.list2cmdline(event['argv']))
        elif kind=='item_start':
            self.current_index=index
            if entry:
                entry['status']='analysis'
                self.progress_rows[entry['id']]={}
                self.detail_var.set(Path(entry['path']).name)
                self.tree.see(entry['id'])
                self._refresh_tree()
            self.file_progress['value']=0
            self.percent_var.set('0%')
            self.pass_var.set('Analiza')
        elif kind=='encoder':
            self.encoder_status.set(event['label']+(' • '+event.get('pipeline','') if event.get('pipeline') else '')+(' • '+event['reason'].splitlines()[0][:220] if event.get('reason') else ''))
            if entry:self.progress_rows.setdefault(entry['id'],{}).update(total=event['passes'])
        elif kind=='source_info':
            if entry:
                self.progress_rows.setdefault(entry['id'],{}).update(duration=event['duration'],total=event['passes'])
        elif kind=='stage':
            self.stage_var.set(event['text'])
            if event.get('phase') in ('mux','verify'):
                self.pass_var.set('Finalizacja' if event['phase']=='mux' else 'Kontrola')
                self.speed_var.set('Tempo — • FPS — • oczekiwanie na postęp '+('zapisu' if event['phase']=='mux' else 'kontroli'))
            if entry:
                entry['status']=event['status']
                self._refresh_tree()
        elif kind=='pass':
            self.pass_var.set(f"Przebieg {event['number']} / {event['total']}"+(' • ABR awaryjny' if event.get('fallback') else ''))
            self.stage_var.set('Kodowanie próbki' if self.current_settings['TEST_MODE'] else 'Kodowanie filmu')
            if entry:
                entry['status']='encoding'
                self.progress_rows.setdefault(entry['id'],{}).update(number=event['number'],total=event['total'],
                        fraction=(event['number']-1)/event['total'],remaining=None,speed=0)
                self._refresh_tree()
        elif kind=='finalizing':
            quiet=event.get('quiet_seconds',0)
            self.speed_var.set(f"Zapis • {event.get('bytes',0)/1e6:.1f} MB • czas etapu {format_remaining(event['wall_seconds'])}"+
                (f" • bez nowego postępu {quiet:.0f} s" if quiet>=10 else ''))
        elif kind=='progress':
            if self.current_settings.get('SHOW_PROGRESS',1):
                runtime=estimate_progress(event)
                fraction=runtime['fraction']
                if entry:
                    self.progress_rows[entry['id']]=runtime
                    if self.tree.exists(entry['id']):self.tree.item(entry['id'],values=self._tree_values(entry))
                self.file_progress['value']=fraction*100
                self.percent_var.set(f'{fraction*100:.0f}%')
                self._update_queue_progress(runtime)
                elapsed=int(time.monotonic()-self.started_at)
                self.speed_var.set(f"Tempo {event['speed']} • FPS {event['fps']} • film ≈ {format_remaining(runtime['remaining'])} • czas {format_remaining(elapsed)}")
        elif kind=='item_end':
            self.completed+=1
            if entry:
                entry.update(status=event['status'],output=event.get('output',''),message=event.get('message',''))
                if event['status'] in ('done','review'):
                    self.progress_rows.setdefault(entry['id'],{}).update(fraction=1,remaining=0,speed=0)
                self._refresh_tree()
            self.file_progress['value']=100
            self.percent_var.set('100%')
            self.all_progress['value']=self.completed/max(1,len(self.current_ids))*100
            self.queue_progress_var.set(f'Kolejka: {self.completed} / {len(self.current_ids)}')
            if event['status']=='error':
                self._log(event.get('message','Błąd pliku.'),'error')
            elif event['status']=='review':
                self._log(event.get('message','Wynik wymaga sprawdzenia A/V.'),'warning')
        elif kind=='summary':
            self.last_result=event
        elif kind=='fatal':
            self.fatal_error=event['message']
            self._log(event['message'],'error')
            self._log(event.get('details',''),'error')
            if entry:
                entry.update(status='error',message=event['message'])
        elif kind=='cancelled':
            self.was_cancelled=True
        elif kind=='process_exit':
            if self.job and event.get('pid')==self.job.pid:
                self._finish_job(event['code'])
        elif kind=='tools_ok':
            self.tool_status.set('FFmpeg i ffprobe działają poprawnie.')
            messagebox.showinfo('Programy są gotowe',event['text'])
        elif kind=='tools_error':
            self.tool_status.set('Sprawdzanie programów nie powiodło się.')
            messagebox.showerror('Programy',event['message'])
        elif kind=='info':
            text=event['widget']
            if text.winfo_exists():
                text.configure(state='normal')
                text.delete('1.0','end')
                text.insert('end',event['text'])
                text.configure(state='disabled')

    def _finish_job(self,code):
        self.running=False
        for entry in self.entries:
            if entry['id'] in self.current_ids and entry.get('status') in ('waiting','analysis','encoding','verify'):
                entry['status']='cancelled' if self.was_cancelled else 'error'
                if not self.was_cancelled and not entry.get('message'):
                    entry['message']=self.fatal_error or f'Proces konwersji zakończył się przed ukończeniem pliku (kod {code}).'
        self._refresh_tree()
        current=[e for e in self.entries if e['id'] in self.current_ids]
        self._save_queue()
        done=sum(e.get('status')=='done' for e in current)
        skipped=sum(e.get('status')=='skipped' for e in current)
        failed=sum(e.get('status')=='error' for e in current)
        reviewed=sum(e.get('status')=='review' for e in current)
        if self.fatal_error and not failed:
            failed=1
        text=f'Gotowe: {done}  •  Do sprawdzenia A/V: {reviewed}  •  Pominięte: {skipped}  •  Błędy: {failed}'
        if self.was_cancelled:
            text+='  •  Kolejka zatrzymana'
            self.stage_var.set('Zatrzymano konwersję')
        elif self.fatal_error:
            self.stage_var.set('Nie można dokończyć zadania')
            text+='\n'+self.fatal_error
        elif code==3 and reviewed and not failed:
            self.stage_var.set('Kodowanie zakończone — wyniki wymagają sprawdzenia A/V')
        elif code:
            self.stage_var.set('Zakończono z błędami — sprawdź dziennik')
        else:
            self.stage_var.set('Konwersja zakończona')
        self.summary_var.set(text)
        self.detail_var.set(text.replace('\n',' • '))
        self._log(text,'warning' if self.was_cancelled or (code==3 and reviewed and not failed) else 'error' if code else 'success')
        if (code or reviewed) and not self.was_cancelled:
            self._show_logs()
            self.log_tabs.select(0)
        if not self.was_cancelled:
            self.all_progress['value']=100
        self._lock_controls(False)
        if self.job_dir:
            shutil.rmtree(self.job_dir,ignore_errors=True)
            self.job_dir=None
        self.job=None
        if self.closing:
            self._destroy()

    def _log(self,text,level='info'):
        if not text:
            return
        self.log.configure(state='normal')
        self.log.insert('end',text+'\n',level)
        count=int(self.log.index('end-1c').split('.')[0])
        if count>4000:
            self.log.delete('1.0',f'{count-3500}.0')
        self.log.see('end')
        self.log.configure(state='disabled')
        try:
            with self.session_log_path.open('a',encoding='utf-8') as stream:
                stream.write(text+'\n')
        except OSError:
            pass

    def save_log(self):
        name=filedialog.asksaveasfilename(title='Zapisz pełny dziennik sesji',defaultextension='.txt',initialfile='konwerter_dziennik.txt',filetypes=[('Dziennik TXT','*.txt')])
        if name:
            try:
                self._safe_export_path(name)
                shutil.copyfile(self.session_log_path,name)
            except (ValueError,OSError) as exc:
                messagebox.showerror('Dziennik',str(exc))

    def _safe_export_path(self,name):
        protected=[Path(e['path']) for e in self.entries]
        protected += [Path(e['output']) for e in self.entries if e.get('output')]
        protected += [Path(__file__).resolve()]
        require(not any(same_file(Path(name),p) for p in protected),'Wybierz inną nazwę: ten plik jest wejściem, wynikiem lub aplikacją.')

    def save_report(self):
        import csv
        name=filedialog.asksaveasfilename(title='Zapisz raport kolejki CSV',defaultextension='.csv',initialfile='konwerter_raport.csv',filetypes=[('Raport CSV','*.csv')])
        if name:
            try:
                self._safe_export_path(name)
                with open(name,'w',encoding='utf-8-sig',newline='') as stream:
                    writer=csv.writer(stream,delimiter=';')
                    writer.writerow(['Plik źródłowy','Aktywny','Filtr pliku','Status','Plik wynikowy','Błąd'])
                    for entry in self.entries:
                        writer.writerow([entry['path'],int(entry.get('enabled',True)),entry.get('filter',''),STATUS_LABELS.get(entry.get('status','waiting'),''),entry.get('output',''),entry.get('message','')])
            except (ValueError,OSError) as exc:
                messagebox.showerror('Raport',str(exc))

    def open_output(self):
        try:
            folder=Path(self.vars['OUTPUT_DIR'].get()).expanduser().absolute()
            folder.mkdir(parents=True,exist_ok=True)
            open_path(folder)
        except OSError as exc:
            messagebox.showerror('Folder wynikowy',str(exc))

    def open_result(self):
        chosen=self._selected_entries()
        output=chosen[0].get('output','') if chosen else ''
        if output and Path(output).is_file():
            try:
                open_path(output)
            except OSError as exc:
                messagebox.showerror('Wynik',str(exc))
        else:
            messagebox.showinfo('Wynik','Zaznacz plik z istniejącym wynikiem: Gotowe, Do sprawdzenia A/V lub Pominięty.')

    def show_help(self):
        try:
            path=help_document_path()
            if not open_html_help(path):
                messagebox.showinfo(
                    'Instrukcja HTML',
                    'Instrukcja jest gotowa, ale nie udało się automatycznie otworzyć przeglądarki.\n\n'
                    'Otwórz ten plik w przeglądarce:\n'+str(path),parent=self.root)
        except (OSError,ValueError,webbrowser.Error) as exc:
            messagebox.showerror('Instrukcja HTML',
                                 'Nie można otworzyć instrukcji:\n'+str(exc),parent=self.root)

    def _close(self):
        self.closing=True
        if self.running:
            self.stop_job()
        else:
            self._destroy()

    def _destroy(self):
        if self.destroyed:
            return
        if self._ts_window is not None:self._ts_window.close()
        if self._track_selector is not None:self._track_selector.close()
        self.destroyed=True
        if getattr(self,'_gpu_check_process',None) is not None:
            stop_process(self._gpu_check_process);self._gpu_check_process=None
        self._duration_cancel.set()
        self._duration_requests.put(None)
        if self._duration_thread is not None:
            self._duration_thread.join(timeout=0.4)
        self._save_queue()
        for callback in self.root.tk.call('after','info'):
            self.root.after_cancel(callback)
        if self.job_dir:
            shutil.rmtree(self.job_dir,ignore_errors=True)
        shutil.rmtree(self.session_dir,ignore_errors=True)
        self.root.destroy()


def natural_path_key(path):
    return tuple((0,int(p)) if p.isdigit() else (1,p.casefold()) for p in re.split(r'(\d+)',str(path)))


def collect_import_sources(paths,recursive=False,base_mode='list',cancel=None,notify=None):
    entries=[];errors=[];seen=set()
    def check():
        if cancel is not None and cancel.is_set():raise InterruptedError('Anulowano dodawanie.')
    def add(path,vf=''):
        check();path=Path(path).absolute()
        if path.suffix.lower() not in VIDEO_EXTENSIONS:return
        if not path.is_file():
            errors.append(f'Brak pliku filmu: {path}');return
        key=os.path.normcase(str(path))
        if key in seen:return
        seen.add(key);entries.append({'path':str(path),'filter':vf})
        if notify and len(entries)%100==0:notify(len(entries))
    for raw in paths:
        check();path=Path(raw).expanduser().absolute()
        try:
            if path.is_dir():
                if recursive:
                    for folder,dirs,files in os.walk(path,followlinks=False,onerror=lambda exc:errors.append(str(exc))):
                        check();dirs[:]=sorted((d for d in dirs if not (Path(folder)/d).is_symlink()),key=natural_path_key)
                        for name in sorted(files,key=natural_path_key):add(Path(folder)/name)
                else:
                    for item in sorted(path.iterdir(),key=natural_path_key):
                        if item.is_file():add(item)
            elif path.suffix.lower()=='.txt':
                imported,invalid=import_text_list(path,base_mode)
                errors.extend(f'{path.name}: {line}' for line in invalid)
                for entry in imported:add(entry['path'],entry.get('filter',''))
            elif path.is_file():add(path)
            else:errors.append(f'Brak pliku lub folderu: {path}')
        except InterruptedError:raise
        except (OSError,ValueError,UnicodeError) as exc:errors.append(f'{path}: {exc}')
    return entries,errors


class TsRepairWindow:
    def __init__(self,app,entry,ffmpeg,ffprobe):
        self.app=app;self.entry=entry;self.path=entry['path'];self.ffmpeg=ffmpeg;self.ffprobe=ffprobe
        self.settings=entry_settings(app.collect_settings(),entry);self.video_stream=self.settings['VIDEO_STREAM']
        self.current_signature=ts_signature(self.path);self.draft=normalise_ts_repair(entry.get('ts_repair'))
        changed=bool(self.draft.get('source') and self.draft['source']!=self.current_signature)
        if changed:
            self.draft['enabled']=False
            for cut in self.draft['cuts']:cut['enabled']=False
            self.draft.pop('scan',None)
        self.draft['source']=self.current_signature
        self.events=queue.Queue();self.cancel=threading.Event();self.preview_cancel=threading.Event()
        self.workers=[];self.closed=False;self.busy=False;self.loading=True;self.duration=0;self.preview_id=0;self.preview_image=None
        self.window=app._modal('Kontrola i naprawa TS • '+Path(self.path).name,'1180x800');app._ts_window=self
        height=min(800,self.window.winfo_screenheight()-85);width=min(1180,self.window.winfo_screenwidth()-60)
        self.window.geometry(f'{width}x{height}');self.window.minsize(min(960,width),min(730,height))
        self.status=tk.StringVar(value='Plik zmienił się: wyłączono dawne wycięcia. Sprawdź je lub wykonaj nowy skan.' if changed else 'Odczytuję informacje o TS…')
        self.summary=tk.StringVar();self.preview_status=tk.StringVar(value='Podgląd klatki oryginalnego filmu')
        self.mode=tk.StringVar(value=next(k for k,v in TS_MODES.items() if v==self.draft['mode']))
        self.enabled=tk.BooleanVar(value=self.draft['enabled'] if 'ts_repair' in entry else True)
        self.start=tk.StringVar(value='00:00:00.000');self.end=tk.StringVar(value='00:00:01.000');self.position=tk.StringVar(value='00:00:00.000')
        self._layout();self.refresh();self.window.protocol('WM_DELETE_WINDOW',self.close);self.window.grab_set()
        self.poll_after=self.window.after(80,self.poll)
        def probe():
            try:self.events.put(('probe',media_tracks(ffprobe,self.path,self.cancel)))
            except InterruptedError:pass
            except Exception as exc:self.events.put(('probe_error',str(exc)))
        self.start_worker(probe)

    def start_worker(self,target):
        self.workers=[t for t in self.workers if t.is_alive()]
        worker=threading.Thread(target=target,daemon=True);self.workers.append(worker);worker.start()

    def _layout(self):
        body=ttk.Frame(self.window,padding=16,style='Panel.TFrame');body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=1);body.rowconfigure(3,weight=1)
        ttk.Label(body,text=Path(self.path).name,style='Section.TLabel').grid(row=0,column=0,sticky='w')
        note=ttk.Label(body,text='Skan wskazuje podejrzane miejsca. Sprawdź je w podglądzie i zaznacz wycięcia. Ta sama lista skróci obraz, dźwięk i czasy napisów w obu przebiegach.',style='Muted.TLabel',wraplength=1120)
        note.grid(row=1,column=0,sticky='ew',pady=(6,9));note.bind('<Configure>',lambda e:note.configure(wraplength=max(200,e.width-5)))
        controls=ttk.Frame(body,style='Panel.TFrame');controls.grid(row=2,column=0,sticky='ew',pady=(0,10))
        self.scan_button=ttk.Button(controls,text='Skanuj cały TS',command=self.scan,style='Accent.TButton',width=0);self.scan_button.pack(side='left')
        self.stop_button=ttk.Button(controls,text='Przerwij skan',command=self.cancel.set,width=0);self.stop_button.pack(side='left',padx=7);self.stop_button.state(['disabled'])
        ttk.Button(controls,text='Szczegóły skanu…',command=self.show_report,width=0).pack(side='left')
        ttk.Button(controls,text='Zapisz raport…',command=self.save_report,width=0).pack(side='left',padx=6)
        ttk.Label(controls,textvariable=self.summary,style='Panel.TLabel').pack(side='right')
        panes=ttk.Panedwindow(body,orient='horizontal');panes.grid(row=3,column=0,sticky='nsew')
        left=ttk.Frame(panes,style='Panel.TFrame');left.columnconfigure(0,weight=1);left.rowconfigure(0,weight=1)
        panes.add(left,weight=3)
        area=ttk.Frame(left,style='Panel.TFrame');area.grid(row=0,column=0,sticky='nsew');area.columnconfigure(0,weight=1);area.rowconfigure(0,weight=1)
        self.table=ttk.Treeview(area,columns=('start','end','length','reason'),show='tree headings',selectmode='extended',height=9,style='Queue.Treeview')
        self.table.column('#0',width=48,minwidth=45,stretch=False);self.table.heading('#0',text='✓')
        for name,label,width,stretch in [('start','Od',118,False),('end','Do',118,False),('length','Sekundy',74,False),('reason','Powód / pewność',320,True)]:
            self.table.heading(name,text=label);self.table.column(name,width=width,minwidth=70,stretch=stretch)
        scroll=ttk.Scrollbar(area,command=self.table.yview);horizontal=ttk.Scrollbar(area,orient='horizontal',command=self.table.xview)
        self.table.configure(yscrollcommand=scroll.set,xscrollcommand=horizontal.set)
        self.table.grid(row=0,column=0,sticky='nsew');scroll.grid(row=0,column=1,sticky='ns');horizontal.grid(row=1,column=0,sticky='ew')
        self.table.bind('<Button-1>',self.click);self.table.bind('<space>',self.space);self.table.bind('<<TreeviewSelect>>',self.select)
        tools=ttk.Frame(left,style='Panel.TFrame');tools.grid(row=1,column=0,sticky='ew',pady=7)
        ttk.Button(tools,text='Zaznacz wszystkie',command=lambda:self.mark_all(True),width=0).pack(side='left')
        ttk.Button(tools,text='Odznacz',command=lambda:self.mark_all(False),width=0).pack(side='left',padx=6)
        ttk.Button(tools,text='Usuń z listy',command=self.delete,width=0).pack(side='left')
        edit=ttk.Frame(left,style='Panel.TFrame');edit.grid(row=2,column=0,sticky='ew',pady=(2,0));edit.columnconfigure(1,weight=1);edit.columnconfigure(3,weight=1)
        ttk.Label(edit,text='Od',style='Panel.TLabel').grid(row=0,column=0,padx=(0,5))
        self.start_entry=ttk.Entry(edit,textvariable=self.start,width=16);self.start_entry.grid(row=0,column=1,sticky='ew')
        ttk.Label(edit,text='Do',style='Panel.TLabel').grid(row=0,column=2,padx=6)
        self.end_entry=ttk.Entry(edit,textvariable=self.end,width=16);self.end_entry.grid(row=0,column=3,sticky='ew')
        row=ttk.Frame(left,style='Panel.TFrame');row.grid(row=3,column=0,sticky='ew',pady=7)
        ttk.Button(row,text='Dodaj przedział',command=lambda:self.edit(False),width=0).pack(side='left')
        ttk.Button(row,text='Zmień zaznaczony',command=lambda:self.edit(True),width=0).pack(side='left',padx=6)
        right=ttk.Frame(panes,padding=(14,0,0,0),style='Panel.TFrame');panes.add(right,weight=2)
        self.preview=ttk.Label(right,text='Wybierz czas i pobierz klatkę',anchor='center',style='Panel.TLabel');self.preview.pack(fill='both',expand=True)
        ttk.Label(right,textvariable=self.preview_status,style='Muted.TLabel',wraplength=380).pack(fill='x',pady=5)
        self.slider=ttk.Scale(right,from_=0,to=1,command=self.scrub);self.slider.pack(fill='x');self.slider.bind('<ButtonRelease-1>',lambda e:self.show_frame())
        time_row=ttk.Frame(right,style='Panel.TFrame');time_row.pack(fill='x',pady=6)
        time_row.columnconfigure(0,weight=1)
        ttk.Entry(time_row,textvariable=self.position,width=14).grid(row=0,column=0,sticky='ew')
        ttk.Button(time_row,text='Pobierz klatkę',command=self.show_frame,width=0).grid(row=0,column=1,padx=(6,0))
        row=ttk.Frame(right,style='Panel.TFrame');row.pack(fill='x')
        for label,which in [('Przed','before'),('Początek','start'),('Koniec','end'),('Po','after')]:
            ttk.Button(row,text=label,command=lambda w=which:self.jump(w),width=0).pack(side='left',padx=(0,5))
        row=ttk.Frame(right,style='Panel.TFrame');row.pack(fill='x',pady=7)
        ttk.Button(row,text='Od z podglądu',command=lambda:self.start.set(self.position.get()),width=0).pack(side='left')
        ttk.Button(row,text='Do z podglądu',command=lambda:self.end.set(self.position.get()),width=0).pack(side='left',padx=6)
        self.progress=ttk.Progressbar(body,maximum=100);self.progress.grid(row=4,column=0,sticky='ew',pady=(10,6))
        options=ttk.Frame(body,style='Panel.TFrame');options.grid(row=5,column=0,sticky='ew')
        ttk.Checkbutton(options,text='Stosuj naprawę do tego filmu',variable=self.enabled,command=self.refresh).pack(side='left')
        self.mode_combo=ttk.Combobox(options,textvariable=self.mode,values=list(TS_MODES),state='readonly',width=34);self.mode_combo.pack(side='right');self.mode_combo.bind('<<ComboboxSelected>>',lambda e:self.refresh())
        self.export_button=ttk.Button(body,text='Eksportuj same napisy SRT na dysk…',command=self.export_srt,width=0);self.export_button.grid(row=6,column=0,sticky='w',pady=(9,4))
        status=ttk.Label(body,textvariable=self.status,style='Muted.TLabel',wraplength=1120);status.grid(row=7,column=0,sticky='ew',pady=(5,10));status.bind('<Configure>',lambda e:status.configure(wraplength=max(200,e.width-5)))
        footer=ttk.Frame(body,style='Panel.TFrame');footer.grid(row=8,column=0,sticky='ew')
        ttk.Label(footer,text='Częściowo wycięte napisy wymagają sprawdzenia treści. Wycinanie ponownie koduje audio.',style='Muted.TLabel',wraplength=700).pack(side='left',fill='x',expand=True)
        self.save_button=ttk.Button(footer,text='Zapisz i zamknij',command=self.apply,style='Accent.TButton',width=0);self.save_button.pack(side='right')
        ttk.Button(footer,text='Anuluj',command=self.close,width=0).pack(side='right',padx=7)

    def value(self):
        return normalise_ts_repair(dict(self.draft,enabled=self.enabled.get(),mode=TS_MODES[self.mode.get()]))

    def refresh(self):
        selection=self.table.selection();self.table.delete(*self.table.get_children())
        for cut in sorted(self.draft['cuts'],key=lambda c:c['start']):
            self.table.insert('','end',iid=cut['id'],image=self.app.checkbox_images[cut['enabled']],values=(
                srt_timestamp(cut['start']).replace(',','.'),srt_timestamp(cut['end']).replace(',','.'),f"{cut['end']-cut['start']:.3f}",cut['reason']+' • '+cut['confidence']))
        keep=[v for v in selection if self.table.exists(v)]
        if keep:self.table.selection_set(keep)
        spans=ts_active_cuts(dict(self.value(),enabled=True,mode='cut'),self.duration or None)
        seconds_removed=sum(b-a for a,b in spans)
        active=self.enabled.get() and TS_MODES[self.mode.get()]=='cut'
        self.summary.set(f"Zaznaczono {len(spans)} • {seconds_removed:.3f} s"+(' do wycięcia' if active else ' (bez skracania)'))
        for button in (self.scan_button,self.save_button,self.export_button):button.state(['disabled'] if self.busy or self.loading else ['!disabled'])
        self.stop_button.state(['!disabled'] if self.busy else ['disabled'])
        self.mode_combo.configure(state='disabled' if self.busy else 'readonly')

    def click(self,event):
        if self.busy:return 'break'
        row=self.table.identify_row(event.y)
        if row and self.table.identify_column(event.x)=='#0':
            self.toggle({row});self.table.selection_set(row);return 'break'

    def space(self,event=None):self.toggle(set(self.table.selection()));return 'break'
    def toggle(self,ids):
        if self.busy:return
        for item in self.draft['cuts']:
            if item['id'] in ids:item['enabled']=not item['enabled']
        self.refresh()
    def mark_all(self,value):
        if self.busy:return
        for item in self.draft['cuts']:item['enabled']=value
        self.refresh()
    def delete(self):
        if self.busy:return
        ids=set(self.table.selection());self.draft['cuts']=[c for c in self.draft['cuts'] if c['id'] not in ids];self.refresh()
    def select(self,event=None):
        ids=self.table.selection();item=next((c for c in self.draft['cuts'] if ids and c['id']==ids[0]),None)
        if item:self.start.set(srt_timestamp(item['start']).replace(',','.'));self.end.set(srt_timestamp(item['end']).replace(',','.'))
    def edit(self,existing):
        if self.busy or self.loading:return
        try:
            a,b=seconds(self.start.get()),seconds(self.end.get());require(a<b<=self.duration+.001,'Przedział musi mieć koniec po początku i mieścić się w filmie.')
            ids=self.table.selection();item=next((c for c in self.draft['cuts'] if ids and c['id']==ids[0]),None)
            if existing:require(item is not None,'Zaznacz przedział do zmiany.')
            else:
                require(len(self.draft['cuts'])<200,'Maksymalnie 200 przedziałów. Usuń niepotrzebne propozycje.');item={'id':uuid.uuid4().hex};self.draft['cuts'].append(item)
            item.update(start=a,end=b,reason='Ręczny przedział',confidence='ręczny',enabled=True)
            self.refresh();self.table.selection_set(item['id']);self.table.see(item['id']);self.status.set('Zmieniono przedział. Zapisz ustawienia, aby użyć go przy konwersji.')
        except ValueError as exc:self.status.set(str(exc))
    def scrub(self,value):self.position.set(srt_timestamp(float(value)).replace(',','.'))
    def jump(self,which):
        try:
            a,b=seconds(self.start.get()),seconds(self.end.get());position={'before':max(0,a-.5),'start':a,'end':max(a,b-.04),'after':b+.5}[which]
            self.position.set(srt_timestamp(min(max(0,self.duration-.05),position)).replace(',','.'));self.show_frame()
        except ValueError as exc:self.preview_status.set(str(exc))
    def show_frame(self):
        if self.closed or self.loading:return
        try:position=seconds(self.position.get());require(position<self.duration,'Podgląd wypada poza końcem filmu.')
        except ValueError as exc:self.preview_status.set(str(exc));return
        self.preview_cancel.set();self.preview_cancel=threading.Event();cancel=self.preview_cancel;self.preview_id+=1;identity=self.preview_id
        self.preview_status.set('Pobieram klatkę…');self.slider.set(position)
        bounds=(max(64,min(420,self.preview.winfo_width()-10)),max(64,min(260,self.preview.winfo_height()-10)))
        def work():
            try:self.events.put(('preview',(identity,preview_frame(self.ffmpeg,self.path,self.video_stream,position,bounds=bounds,cancel=cancel))))
            except InterruptedError:pass
            except Exception as exc:self.events.put(('preview_error',(identity,str(exc))))
        self.start_worker(work)
    def scan(self):
        if self.busy or self.loading:return
        self.busy=True;self.cancel=threading.Event();self.progress['value']=0;self.refresh();self.status.set('Pełne dekodowanie obrazu i dźwięku; propozycje pozostaną odznaczone.')
        def work():
            try:self.events.put(('scan',scan_ts(self.ffprobe,self.path,self.video_stream,self.cancel,lambda p:self.events.put(('progress',p)))))
            except InterruptedError:self.events.put(('scan_error','Przerwano skan. Zachowano wcześniejsze ustawienia.'))
            except Exception as exc:self.events.put(('scan_error',str(exc)))
        self.start_worker(work)
    def poll(self):
        if self.closed:return
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='probe':
                    self.duration=float(data['format'].get('duration') or 0);require(self.duration>0,'Nie odczytano długości TS.')
                    self.slider.configure(to=max(.01,self.duration-.05));self.loading=False;self.refresh()
                    scan=self.draft.get('scan')
                    self.status.set(self.scan_summary(scan) if scan else 'Gotowe do skanowania. Możesz też dodać przedział ręcznie. Czasy dotyczą oryginału.')
                elif kind=='probe_error':self.status.set('Nie odczytano TS: '+data);self.loading=False;self.refresh()
                elif kind=='progress':
                    self.progress['value']=100*data['seconds']/data['duration'];self.status.set(f"Skan: {data['seconds']/data['duration']*100:.1f}% • {data['frames']} klatek • {data['errors']} sygnałów błędów")
                elif kind=='scan':
                    self.busy=False;kept=[c for c in self.draft['cuts'] if c['enabled'] or c['confidence']=='ręczny']
                    self.draft['cuts']=(kept+[c for c in data['cuts'] if not any(abs(c['start']-old['start'])<.15 and abs(c['end']-old['end'])<.15 for old in kept)])[:200]
                    self.draft['source']=data['source'];self.draft['scan']=data['scan'];self.progress['value']=100 if data['scan']['completed'] else self.progress['value']
                    self.refresh();self.status.set(self.scan_summary(data['scan']))
                elif kind=='scan_error':self.busy=False;self.refresh();self.status.set(data)
                elif kind=='preview' and data[0]==self.preview_id:
                    self.preview_image=tk.PhotoImage(master=self.window,data=data[1]['png']);self.preview.configure(image=self.preview_image,text='');self.preview_status.set('Klatka oryginału • '+self.position.get())
                elif kind=='preview_error' and data[0]==self.preview_id:self.preview_status.set('Nie pobrano klatki: '+data[1][-220:])
        except queue.Empty:pass
        except (ValueError,tk.TclError) as exc:self.status.set(str(exc))
        self.poll_after=self.window.after(80,self.poll)
    def scan_summary(self,scan):
        return f"{'Skan pełny' if scan.get('completed') else 'Skan niepełny'}: {scan.get('frames',0)} klatek obrazu, {scan.get('audio_frames',0)} audio, {scan.get('corrupt_packets',0)} uszkodzonych pakietów, {scan.get('decode_errors',0)} komunikatów. Propozycje sprawdź przed zaznaczeniem."
    def show_report(self):
        win=tk.Toplevel(self.window);win.title('Raport kontroli TS');win.geometry('850x600');win.transient(self.window);themed(win,background='PANEL')
        body=ttk.Frame(win,padding=14,style='Panel.TFrame');body.pack(fill='both',expand=True)
        text=themed(tk.Text(body,wrap='word',relief='flat',padx=10,pady=10),background='FIELD',foreground='FG')
        bar=ttk.Scrollbar(body,command=text.yview);bar.pack(side='right',fill='y');text.configure(yscrollcommand=bar.set);text.pack(fill='both',expand=True)
        scan=self.draft.get('scan',{});lines=[self.path,'',self.scan_summary(scan) if scan else 'Nie wykonano jeszcze skanu.','']
        lines+=scan.get('notes',[])+['','Komunikaty narzędzia (do 100):']+scan.get('messages',[])
        lines+=['','Zaznaczone wycięcia:']+[srt_timestamp(a)+' — '+srt_timestamp(b) for a,b in ts_active_cuts(self.value())]
        text.insert('end','\n'.join(lines));text.configure(state='disabled')
        def close():
            win.destroy()
            if not self.closed:self.window.grab_set()
        win.protocol('WM_DELETE_WINDOW',close);win.grab_set()

    def save_report(self):
        path=filedialog.asksaveasfilename(parent=self.window,title='Raport kontroli TS',defaultextension='.json',initialfile=Path(self.path).stem+'.kontrola_TS.json',filetypes=[('Raport JSON','*.json')])
        if not path:return
        try:
            require(not same_file(Path(path),Path(self.path)),'Raport nie może zastąpić źródłowego filmu.')
            atomic_json(path,{'app':'Konwerter Wideo','version':APP_VERSION,'ts_repair':self.value()});self.status.set('Zapisano raport: '+path)
        except (ValueError,OSError) as exc:self.status.set(str(exc))
    def export_srt(self):
        if self.busy or self.loading:return
        try:
            selector=TrackSelector(self.app,[self.entry],self.ffmpeg,self.ffprobe,export_only=True,repair_override=self.value())
            selector._export_parent=self.window;selector.window.transient(self.window)
        except (ValueError,OSError) as exc:self.status.set(str(exc))
    def apply(self):
        if self.busy or self.loading:return
        try:
            require(ts_signature(self.path)==self.current_signature,'Źródło zmieniło się podczas edycji. Otwórz kontrolę TS ponownie.')
            value=self.value()
            if value['enabled']:ts_timeline(self.path,value,self.duration)
            self.app._checkpoint_queue();self.entry.update(ts_repair=value,status='waiting',output='',message='')
            self.app._queue_changed();self.app._log('Zapisano kontrolę TS dla „'+Path(self.path).name+'”. Zmianę można cofnąć.');self.close()
        except (ValueError,OSError) as exc:self.status.set(str(exc))
    def close(self):
        if self.closed:return
        self.closed=True;self.cancel.set();self.preview_cancel.set();self.window.after_cancel(self.poll_after)
        selector=self.app._track_selector
        if selector is not None and getattr(selector,'_export_parent',None)==self.window:selector.close()
        deadline=time.monotonic()+5
        for worker in self.workers:worker.join(timeout=max(0,deadline-time.monotonic()))
        self.app._ts_window=None;self.window.destroy()


class TrackSelector:
    NO_SUB_DEFAULT='Bez domyślnych napisów'
    AUTO_AUDIO_DEFAULT='Automatycznie ze źródła'
    def __init__(self,app,targets,ffmpeg,ffprobe,export_only=False,repair_override=None):
        self.app,self.targets=app,list(targets);self.entry=targets[0];self.path=self.entry['path']
        require(Path(self.path).is_file(),'Brak filmu źródłowego.')
        signature=Path(self.path).stat();self.signature=(signature.st_size,signature.st_mtime_ns)
        self.ffmpeg,self.ffprobe=ffmpeg,ffprobe
        self.export_only=export_only;self.export_repair=normalise_ts_repair(repair_override if repair_override is not None else self.entry.get('ts_repair'))
        self.events=queue.Queue();self.cancel_event=threading.Event();self.export_cancel=threading.Event()
        self.workers=[];self.closed=False;self.loading=True;self.exporting=False;self.info=None
        self.chosen={'audio':set(),'subtitle':set()};self.default_maps={}
        self.external_subtitles=normalise_external_subtitles(self.entry.get('external_subtitles',[]))
        base=copy.deepcopy(DEFAULTS)
        for key in ('TRACKS_JSON','AUDIO_STREAM','OUTPUT_FORMAT','OUTPUT_EXTENSION','MOVFLAGS'):base[key]=app.vars[key].get()
        self.initial_settings=entry_settings(base,self.entry)
        self.spec=normalise_track_spec(self.initial_settings['TRACKS_JSON']);self.teletext_options=copy.deepcopy(self.spec['teletext'])
        self.window=app._modal('Dźwięk i napisy w pliku wynikowym','1080x720')
        width=min(1080,max(780,self.window.winfo_screenwidth()-80))
        height=min(720,max(560,self.window.winfo_screenheight()-100))
        self.window.geometry(f'{width}x{height}');self.window.minsize(min(800,width),min(560,height))
        app._track_selector=self
        self.status=tk.StringVar(value='Odczytuję ścieżki filmu…')
        self.scope=tk.StringVar(value='Ten film')
        self.summary=tk.StringVar(value='Odczytuję ścieżki…')
        self.copy_audio=tk.BooleanVar(value=self.spec['audio_copy'])
        self.by_language=tk.BooleanVar(value=not any(r['match']=='position' for key in ('audio','subtitles') for r in self.spec[key]))
        self.default_audio=tk.StringVar();self.default_sub=tk.StringVar(value=self.NO_SUB_DEFAULT)
        self.export_directory=tk.StringVar(value=str(Path(self.path).parent))
        self.overwrite=tk.BooleanVar(value=False)
        self.plain_srt=tk.BooleanVar(value=True);self.use_ts_cuts=tk.BooleanVar(value=bool(ts_active_cuts(self.export_repair) or (self.export_repair.get('enabled') and self.export_repair.get('range'))))
        self._layout();self.window.protocol('WM_DELETE_WINDOW',self.close);self.window.grab_set()
        if self.export_only:
            self.window.title('Eksport samych napisów SRT na dysk');self.toggle_export()
            for widget in (self.options_button,self.export_toggle):widget.pack_forget()
            self.apply_button.configure(text='Zamknij',command=self.close)
        self.poll_after=self.window.after(80,self.poll)
        def read():
            try:self.events.put(('probe',media_tracks(self.ffprobe,self.path,self.cancel_event)))
            except InterruptedError:pass
            except Exception as exc:self.events.put(('error',str(exc)))
        self.start_worker(read)

    def start_worker(self,target):
        self.workers=[t for t in self.workers if t.is_alive()]
        worker=threading.Thread(target=target,daemon=True);self.workers.append(worker);worker.start()

    def _layout(self):
        body=ttk.Frame(self.window,padding=16,style='Panel.TFrame');body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=1);body.rowconfigure(3,weight=1)
        ttk.Label(body,text=Path(self.path).name,style='Section.TLabel',wraplength=990).grid(row=0,column=0,sticky='w')
        note=ttk.Label(body,text=('Zaznacz napisy i zapisz SRT na lokalnym dysku. Eksport nie uruchamia konwersji filmu ani nie zmienia kolejki.' if self.export_only else 'Zaznaczone dźwięki i napisy znajdą się wewnątrz filmu wynikowego. Odznaczone zostaną pominięte.'),style='Muted.TLabel',wraplength=990)
        note.grid(row=1,column=0,sticky='ew',pady=(6,10));note.bind('<Configure>',lambda e:note.configure(wraplength=max(200,e.width-5)))
        tools=ttk.Frame(body,style='Panel.TFrame');tools.grid(row=2,column=0,sticky='ew',pady=(0,8))
        self.add_srt_button=ttk.Button(tools,text='Dodaj pliki SRT…',command=self.add_srt,width=0);self.add_srt_button.pack(side='left');self.add_srt_button.state(['disabled'])
        self.edit_srt_button=ttk.Button(tools,text='Edytuj SRT…',command=self.edit_srt,width=0);self.edit_srt_button.pack(side='left',padx=7);self.edit_srt_button.state(['disabled'])
        self.remove_srt_button=ttk.Button(tools,text='Usuń SRT z listy',command=self.remove_srt,width=0);self.remove_srt_button.pack(side='left');self.remove_srt_button.state(['disabled'])
        ttk.Label(tools,textvariable=self.summary,style='Panel.TLabel').pack(side='right')
        area=ttk.Frame(body,style='Panel.TFrame');area.grid(row=3,column=0,sticky='nsew');area.columnconfigure(0,weight=1);area.rowconfigure(0,weight=1)
        cols=('kind','language','codec','title','details','flags')
        self.table=ttk.Treeview(area,columns=cols,show='tree headings',selectmode='extended',height=14,style='Queue.Treeview')
        self.table.column('#0',width=42,minwidth=40,stretch=False);self.table.heading('#0',text='✓',command=self.toggle_all)
        for key,label,size,stretch in [('kind','Rodzaj',90,False),('language','Język',140,False),('codec','Format',85,False),
                ('title','Nazwa ścieżki',250,True),('details','Szczegóły',160,True),('flags','Oznaczenia',130,True)]:
            self.table.heading(key,text=label);self.table.column(key,width=size,minwidth=55,stretch=stretch,anchor='w')
        vertical=ttk.Scrollbar(area,command=self.table.yview);horizontal=ttk.Scrollbar(area,orient='horizontal',command=self.table.xview)
        self.table.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
        self.table.grid(row=0,column=0,sticky='nsew');vertical.grid(row=0,column=1,sticky='ns');horizontal.grid(row=1,column=0,sticky='ew')
        self.table.bind('<Button-1>',self.click);self.table.bind('<space>',self.space)
        self.table.bind('<<TreeviewSelect>>',self.update_srt_buttons)
        selection_tools=ttk.Frame(body,style='Panel.TFrame');selection_tools.grid(row=4,column=0,sticky='ew',pady=(6,8))
        ttk.Button(selection_tools,text='Zaznacz wszystko',command=lambda:self.choose_all(True),width=0).pack(side='left')
        ttk.Button(selection_tools,text='Odznacz wszystko',command=lambda:self.choose_all(False),width=0).pack(side='left',padx=7)
        ttk.Label(selection_tools,text=('Wybierz jedną lub kilka ścieżek napisów.' if self.export_only else 'SRT z pliku dotyczą tylko filmu z nagłówka.'),style='Muted.TLabel').pack(side='right')
        toggles=ttk.Frame(body,style='Panel.TFrame');toggles.grid(row=5,column=0,sticky='ew')
        self.options_button=ttk.Button(toggles,text='Opcje dodatkowe ▸',command=self.toggle_options,width=0);self.options_button.pack(side='left')
        self.export_toggle=ttk.Button(toggles,text='Osobne pliki SRT ▸',command=self.toggle_export,width=0);self.export_toggle.pack(side='left',padx=7)
        self.teletext_button=ttk.Button(toggles,text='Teletekst → SRT…',command=self.edit_teletext,width=0);self.teletext_button.pack(side='left');self.teletext_button.state(['disabled'])
        ttk.Button(toggles,text='Informacje o pliku',command=self.show_details,width=0).pack(side='right')
        self.options_panel=ttk.Frame(body,padding=(0,9,0,0),style='Panel.TFrame');self.options_panel.grid(row=6,column=0,sticky='ew')
        self.options_panel.columnconfigure(1,weight=1);self.options_panel.columnconfigure(3,weight=1)
        for column,kind,label,variable in [(0,'audio','Domyślny dźwięk',self.default_audio),(2,'subtitle','Domyślne napisy',self.default_sub)]:
            ttk.Label(self.options_panel,text=label,style='Panel.TLabel').grid(row=0,column=column,sticky='w',padx=(0,7))
            combo=ttk.Combobox(self.options_panel,textvariable=variable,state='readonly',width=26)
            combo.grid(row=0,column=column+1,sticky='ew',padx=(0,12 if column==0 else 0));setattr(self,'default_'+kind+'_combo',combo)
        ttk.Checkbutton(self.options_panel,text='Kopiuj zaznaczone audio bez zmian (bez miksowania i normalizacji)',variable=self.copy_audio).grid(row=1,column=0,columnspan=4,sticky='w',pady=(7,0))
        ttk.Checkbutton(self.options_panel,text='W innych filmach dopasuj język i kolejność ścieżek w danym języku',variable=self.by_language).grid(row=2,column=0,columnspan=4,sticky='w',pady=(5,0))
        ttk.Button(self.options_panel,text='Przywróć wybór z profilu / panelu',command=self.clear_override,width=0).grid(row=3,column=0,columnspan=4,sticky='w',pady=(7,0))
        self.options_panel.grid_remove()
        self.export_panel=ttk.Frame(body,padding=(0,9,0,0),style='Panel.TFrame');self.export_panel.grid(row=7,column=0,sticky='ew');self.export_panel.columnconfigure(0,weight=1)
        ttk.Label(self.export_panel,text='Zapisz zaznaczone napisy wbudowane i zewnętrzne SRT jako osobne pliki. Te same wycięcia i przeliczenie czasu dotyczą obu rodzajów napisów. Oryginały pozostają bez zmian.',style='Muted.TLabel',wraplength=980).grid(row=0,column=0,sticky='w',pady=(0,7))
        destination=ttk.Frame(self.export_panel,style='Panel.TFrame');destination.grid(row=1,column=0,sticky='ew');destination.columnconfigure(1,weight=1)
        ttk.Label(destination,text='Folder SRT',style='Panel.TLabel').grid(row=0,column=0,sticky='w',padx=(0,8))
        self.destination_entry=ttk.Entry(destination,textvariable=self.export_directory);self.destination_entry.grid(row=0,column=1,sticky='ew')
        ttk.Button(destination,text='Wybierz…',command=self.browse_folder,width=0).grid(row=0,column=2,padx=(7,0))
        ttk.Checkbutton(self.export_panel,text='Zastępuj istniejące pliki SRT',variable=self.overwrite).grid(row=2,column=0,sticky='w',pady=(5,4))
        ttk.Checkbutton(self.export_panel,text='Usuń formatowanie HTML / ASS (czcionki, kolory, kursywa); zapisz czysty tekst UTF-8',variable=self.plain_srt).grid(row=3,column=0,sticky='w',pady=3)
        self.ts_export_check=ttk.Checkbutton(self.export_panel,text='Przelicz SRT: zakres roboczy i zaznaczone wycięcia filmu',variable=self.use_ts_cuts)
        self.ts_export_check.grid(row=4,column=0,sticky='w',pady=3)
        if not ts_active_cuts(self.export_repair) and not (self.export_repair.get('enabled') and self.export_repair.get('range')):self.ts_export_check.state(['disabled'])
        exports=ttk.Frame(self.export_panel,style='Panel.TFrame');exports.grid(row=5,column=0,sticky='ew')
        self.export_button=ttk.Button(exports,text='Zapisz osobne pliki SRT',command=self.export,width=0);self.export_button.pack(side='left');self.export_button.state(['disabled'])
        self.cancel_button=ttk.Button(exports,text='Przerwij eksport',command=self.export_cancel.set,width=0);self.cancel_button.pack(side='left',padx=7);self.cancel_button.state(['disabled'])
        ttk.Button(exports,text='Otwórz folder',command=self.open_folder,width=0).pack(side='right')
        self.export_panel.grid_remove()
        status=ttk.Label(body,textvariable=self.status,style='Muted.TLabel',wraplength=1010);status.grid(row=8,column=0,sticky='ew',pady=(10,8));status.bind('<Configure>',lambda e:status.configure(wraplength=max(200,e.width-5)))
        bottom=ttk.Frame(body,style='Panel.TFrame');bottom.grid(row=9,column=0,sticky='ew')
        if not self.export_only:
            ttk.Label(bottom,text='Zastosuj do',style='Panel.TLabel').pack(side='left',padx=(0,8))
            ttk.Combobox(bottom,textvariable=self.scope,values=['Ten film','Zaznaczone filmy','Cała kolejka'],state='readonly',width=20).pack(side='left')
        self.apply_button=ttk.Button(bottom,text='Zapisz i zamknij',command=self.apply,style='Accent.TButton',width=0);self.apply_button.pack(side='right');self.apply_button.state(['disabled'])
        if not self.export_only:ttk.Button(bottom,text='Anuluj',command=self.close,width=0).pack(side='right',padx=8)

    def toggle_options(self):
        show=not bool(self.options_panel.winfo_manager())
        self.export_panel.grid_remove();self.export_toggle.configure(text='Osobne pliki SRT ▸')
        self.options_panel.grid() if show else self.options_panel.grid_remove()
        self.options_button.configure(text='Opcje dodatkowe '+('▾' if show else '▸'))

    def toggle_export(self):
        show=not bool(self.export_panel.winfo_manager())
        self.options_panel.grid_remove();self.options_button.configure(text='Opcje dodatkowe ▸')
        self.export_panel.grid() if show else self.export_panel.grid_remove()
        self.export_toggle.configure(text='Osobne pliki SRT '+('▾' if show else '▸'))


    def edit_teletext(self):
        win=tk.Toplevel(self.window);win.title('Teletekst → SRT');win.transient(self.window)
        themed(win,background='PANEL');win.geometry('690x450');win.minsize(620,420)
        body=ttk.Frame(win,padding=18,style='Panel.TFrame');body.pack(fill='both',expand=True);body.columnconfigure(1,weight=1)
        ttk.Label(body,text='Napisy z teletekstu',style='Section.TLabel').grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,8))
        note=ttk.Label(body,text='Zaznacz ścieżkę dvb_teletext na wspólnej liście. Program przygotuje z niej SRT przed konwersją filmu albo zapisze osobny plik SRT.',style='Muted.TLabel',wraplength=640)
        note.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(0,14));note.bind('<Configure>',lambda e:note.configure(wraplength=max(250,e.width-5)))
        page=tk.StringVar(value=self.teletext_options['page'])
        charset=tk.StringVar(value=next(label for label,value in TELETEXT_CHARSETS.items() if value==self.teletext_options['charset']))
        polish=tk.BooleanVar(value=self.teletext_options['polish_fix']);remove=tk.BooleanVar(value=self.teletext_options['remove_info'])
        status=tk.StringVar()
        ttk.Label(body,text='Strona teletekstu',style='Panel.TLabel').grid(row=2,column=0,sticky='w',padx=(0,12),pady=5)
        self.teletext_page_entry=ttk.Entry(body,textvariable=page);self.teletext_page_entry.grid(row=2,column=1,sticky='ew',pady=5)
        ttk.Label(body,text='TVP: 777. Możesz wpisać inny numer 100–899. „*” obejmuje całą Telegazetę.',style='Muted.TLabel',wraplength=640).grid(row=3,column=0,columnspan=2,sticky='w',pady=(0,10))
        ttk.Label(body,text='Tablica znaków',style='Panel.TLabel').grid(row=4,column=0,sticky='w',padx=(0,12),pady=5)
        ttk.Combobox(body,textvariable=charset,values=list(TELETEXT_CHARSETS),state='readonly').grid(row=4,column=1,sticky='ew',pady=5)
        ttk.Checkbutton(body,text='Naprawiaj błędnie odczytane polskie znaki (np. ¾ → ł, ¼ → ż)',variable=polish).grid(row=5,column=0,columnspan=2,sticky='w',pady=(12,5))
        ttk.Checkbutton(body,text='Pomijaj plansze informacyjne „STRONA 777” po programie',variable=remove).grid(row=6,column=0,columnspan=2,sticky='w',pady=5)
        ttk.Label(body,text='Wyjście: tekst UTF-8. Ustawienia są pamiętane z wyborem ścieżek filmu i w profilach. Napisy obrazkowe DVB pozostają osobnym typem i wymagają OCR, aby zapisać SRT.',style='Muted.TLabel',wraplength=640).grid(row=7,column=0,columnspan=2,sticky='ew',pady=(10,0))
        ttk.Label(body,textvariable=status,style='Muted.TLabel',wraplength=640).grid(row=8,column=0,columnspan=2,sticky='ew',pady=(8,0))
        def close():
            win.destroy()
            if not self.closed:self.window.grab_set()
        def save():
            try:
                self.teletext_options=normalise_teletext_options(dict(page=page.get(),charset=TELETEXT_CHARSETS[charset.get()],
                    polish_fix=polish.get(),remove_info=remove.get()))
                self.refresh();self.status.set('Ustawiono teletekst: strona '+self.teletext_options['page']+'. Zapisz wybór ścieżek, aby zachować ustawienia.');close()
            except (ValueError,KeyError) as exc:status.set(str(exc))
        buttons=ttk.Frame(body,style='Panel.TFrame');buttons.grid(row=9,column=0,columnspan=2,sticky='ew',pady=(12,0))
        ttk.Button(buttons,text='OK',command=save,style='Accent.TButton',width=0).pack(side='right')
        ttk.Button(buttons,text='Anuluj',command=close,width=0).pack(side='right',padx=8)
        win.protocol('WM_DELETE_WINDOW',close);win.grab_set()


    def external_tracks(self):
        start=len([t for t in self.info['tracks'] if t['kind']=='subtitle']) if self.info else 0
        return external_subtitle_tracks(self.external_subtitles,start)

    def all_tracks(self):
        if self.export_only:return ([t for t in self.info['tracks'] if t['kind']=='subtitle'] if self.info else [])+self.external_tracks()
        return (self.info['tracks'] if self.info else [])+self.external_tracks()

    def selected_external(self):
        rows=set(self.table.selection()) or ({self.table.focus()} if self.table.focus() else set())
        return [item for item in self.external_subtitles if 'external:'+item['id'] in rows]

    def update_srt_buttons(self,event=None):
        items=self.selected_external()
        self.edit_srt_button.state(['!disabled'] if len(items)==1 else ['disabled'])
        self.remove_srt_button.state(['!disabled'] if items else ['disabled'])

    def add_srt(self):
        if self.loading:return
        paths=filedialog.askopenfilenames(parent=self.window,title='Dodaj napisy SRT do tego filmu',
            initialdir=str(Path(self.path).parent),filetypes=[('Napisy SubRip','*.srt *.SRT')])
        if paths:self.add_srt_files(paths)

    def add_srt_files(self,paths):
        if self.loading:return
        added=[];errors=[];duplicates=0
        for path in paths:
            try:
                item=external_srt_item(path)
                if any(same_file(Path(item['path']),Path(old['path'])) for old in self.external_subtitles):duplicates+=1;continue
                require(len(self.external_subtitles)<128,'Można dodać najwyżej 128 plików SRT.')
                read_external_srt(item)
                self.external_subtitles.append(item);index='external:'+item['id'];added.append(index)
                self.chosen['subtitle'].add(index)
            except (ValueError,OSError) as exc:errors.append(str(exc))
        self.refresh()
        if added:self.table.selection_set(added);self.table.focus(added[-1]);self.table.see(added[-1]);self.update_srt_buttons()
        text=f'Dodano {len(added)} SRT. '+('Zaznacz pliki i naciśnij „Zapisz osobne pliki SRT”.' if self.export_only else 'Zaznaczone pliki zostaną dołączone jako ścieżki napisów do filmu wynikowego. Zapisz wybór.')
        if duplicates:text+=f' Pominięto duplikaty: {duplicates}.'
        if errors:text+=' '+errors[0]
        self.status.set(text)
        return added,errors

    def remove_srt(self):
        ids={item['id'] for item in self.selected_external()}
        if not ids:return
        self.external_subtitles=[item for item in self.external_subtitles if item['id'] not in ids]
        self.chosen['subtitle']-={'external:'+identity for identity in ids}
        self.refresh();self.status.set('Usunięto SRT z listy eksportu. Pliki na dysku pozostają bez zmian.' if self.export_only else 'Usunięto SRT z listy tego filmu. Pliki na dysku pozostają bez zmian. Zapisz wybór.')

    def edit_srt(self):
        items=self.selected_external()
        if len(items)!=1:return
        item=items[0];win=tk.Toplevel(self.window);win.title('Ustawienia zewnętrznego SRT');win.transient(self.window)
        themed(win,background='PANEL');win.geometry('650x360');win.minsize(560,340)
        body=ttk.Frame(win,padding=18,style='Panel.TFrame');body.pack(fill='both',expand=True);body.columnconfigure(1,weight=1)
        ttk.Label(body,text=Path(item['path']).name,style='Section.TLabel').grid(row=0,column=0,columnspan=2,sticky='w')
        ttk.Label(body,text=item['path'],style='Muted.TLabel',wraplength=600).grid(row=1,column=0,columnspan=2,sticky='ew',pady=(5,14))
        language=tk.StringVar(value=language_label(item['language']));title=tk.StringVar(value=item['title'])
        encoding=tk.StringVar(value=next(label for label,code in SRT_ENCODINGS.items() if code==item['encoding']))
        status=tk.StringVar()
        for row,label,var,values in [(2,'Język',language,[language_label(code) for code in LANGUAGE_NAMES]),
                (3,'Nazwa ścieżki',title,None),(4,'Kodowanie pliku',encoding,list(SRT_ENCODINGS))]:
            ttk.Label(body,text=label,style='Panel.TLabel').grid(row=row,column=0,sticky='w',padx=(0,12),pady=5)
            widget=ttk.Entry(body,textvariable=var) if values is None else ttk.Combobox(body,textvariable=var,values=values,state='readonly' if row==4 else 'normal')
            widget.grid(row=row,column=1,sticky='ew',pady=5)
        ttk.Label(body,text='Język możesz też podać kodem, np. pl, pol lub eng. Czasy są liczone od początku filmu.',style='Muted.TLabel',wraplength=600).grid(row=5,column=0,columnspan=2,sticky='ew',pady=(9,0))
        ttk.Label(body,textvariable=status,style='Muted.TLabel',wraplength=600).grid(row=6,column=0,columnspan=2,sticky='ew',pady=(8,0))
        def close():
            win.destroy()
            if not self.closed:self.window.grab_set()
        def save():
            try:
                raw=language.get().strip();match=re.search(r'\(([^()]+)\)$',raw)
                candidate=dict(item,language=match.group(1) if match else raw,title=title.get().strip(),encoding=SRT_ENCODINGS[encoding.get()])
                candidate=normalise_external_subtitles([candidate])[0];read_external_srt(candidate)
                old_label=next((self.track_label(t) for t in self.external_tracks() if t['external']['id']==item['id']),None)
                is_default=self.default_sub.get()==old_label
                item.update(candidate)
                if is_default:self.default_sub.set(next(self.track_label(t) for t in self.external_tracks() if t['external']['id']==item['id']))
                self.refresh();self.status.set('Zmieniono ustawienia SRT. Naciśnij „Zapisz i zamknij”, aby je zachować.');close()
            except (ValueError,OSError,KeyError) as exc:status.set(str(exc))
        bottom=ttk.Frame(body,style='Panel.TFrame');bottom.grid(row=7,column=0,columnspan=2,sticky='ew',pady=(12,0))
        ttk.Button(bottom,text='Zapisz ustawienia SRT',command=save,style='Accent.TButton',width=0).pack(side='right')
        ttk.Button(bottom,text='Anuluj',command=close,width=0).pack(side='right',padx=8)
        win.protocol('WM_DELETE_WINDOW',close);win.grab_set()

    def external_selection(self):
        selected_default=self.default_maps.get('subtitle',{}).get(self.default_sub.get())
        default_id=selected_default['external']['id'] if selected_default and 'external' in selected_default else None
        return normalise_external_subtitles([dict(item,enabled='external:'+item['id'] in self.chosen['subtitle'],
            default=item['id']==default_id) for item in self.external_subtitles])


    def pool(self,kind):
        return [t for t in self.all_tracks() if t['kind']==kind] if self.info else []

    def track_label(self,track):
        return f"{track['position']+1}. {language_label(track['language'])} • {track['title'] or track.get('codec_name','')}"

    def initial_choices(self):
        if self.export_only:
            self.chosen={'audio':set(),'subtitle':{t['index'] for t in self.pool('subtitle') if t.get('codec_name') in SRT_EXTRACT_CODECS and ('external' not in t or t['external']['enabled'])}}
            self.refresh();self.status.set('Zapisz zaznaczone napisy jako osobne SRT. Obraz i dźwięk nie są konwertowane.');return
        audio=self.pool('audio');subs=[t for t in self.pool('subtitle') if 'external' not in t];spec=self.spec
        try:
            chosen=(legacy_audio_tracks(self.initial_settings['AUDIO_STREAM'],self.info['tracks']) if spec['audio_mode']=='legacy'
                  else audio if spec['audio_mode']=='all' else [] if spec['audio_mode']=='none'
                  else resolve_track_rules(spec['audio'],self.info['tracks'],'audio'))
            self.chosen['audio']={t['index'] for t in chosen}
            selected=(subs if spec['subtitles_mode']=='all' else [t for t in subs if t.get('codec_name') in SRT_EXTRACT_CODECS]
                  if spec['subtitles_mode']=='all_text' else [] if spec['subtitles_mode']=='none'
                  else resolve_track_rules(spec['subtitles'],self.info['tracks'],'subtitle'))
            self.chosen['subtitle']={t['index'] for t in selected}
            self.status.set('Zaznacz pozycje, które mają być w filmie wynikowym, i naciśnij „Zapisz i zamknij”. W MP4, MOV i MKV napisy pozostaną wybieralnymi ścieżkami.')
        except ValueError as exc:self.status.set(str(exc)+' Zaznacz właściwe ścieżki i zapisz wybór.')
        for kind,key in [('audio','audio_default'),('subtitle','subtitle_default')]:
            if spec[key] is not None:
                try:
                    track=resolve_track_rules([spec[key]],self.info['tracks'],kind)[0]
                    (self.default_audio if kind=='audio' else self.default_sub).set(self.track_label(track))
                except ValueError:pass
        self.chosen['subtitle'].update(t['index'] for t in self.external_tracks() if t['external']['enabled'])
        default=next((t for t in self.external_tracks() if t['external']['enabled'] and t['external']['default']),None)
        if default:self.default_sub.set(self.track_label(default))
        self.refresh()

    def refresh(self):
        table=self.table;selection=table.selection();focus=table.focus();yview=table.yview()
        table.delete(*table.get_children())
        for kind in ('audio','subtitle'):
            for track in self.pool(kind):
                flags=track.get('disposition',{});labels=[]
                if flags.get('default'):labels.append('domyślna w źródle')
                if flags.get('forced'):labels.append('wymuszone')
                if flags.get('hearing_impaired'):labels.append('dla niesłyszących')
                detail=(str(track.get('channels','—'))+' kanałów • '+str(track.get('channel_layout','')) if kind=='audio'
                        else 'tekstowe' if track.get('codec_name') in SRT_EXTRACT_CODECS else 'obrazkowe')
                if track.get('codec_name')=='dvb_teletext':
                    detail='teletekst → SRT • '+self.teletext_options['page']
                    if len(track.get('languages',[]))>1:detail+=' • '+', '.join(track['languages'])
                if 'external' in track:detail='zewnętrzny plik SRT'
                codec=track.get('codec_name','—');codec='SRT' if codec in ('subrip','srt') else 'Teletekst' if codec=='dvb_teletext' else codec.upper()
                table.insert('','end',iid=str(track['index']),image=self.app.checkbox_images[track['index'] in self.chosen[kind]],
                    values=('Dźwięk' if kind=='audio' else 'Napisy',language_label(track['language']),codec,
                        track['title'] or f"Ścieżka {track['position']+1}",detail,', '.join(labels) or '—'))
            selected=[t for t in self.pool(kind) if t['index'] in self.chosen[kind]]
            mapping={self.track_label(t):t for t in selected};self.default_maps[kind]=mapping
            values=([self.NO_SUB_DEFAULT] if kind=='subtitle' else [self.AUTO_AUDIO_DEFAULT])+list(mapping)
            combo=getattr(self,'default_'+kind+'_combo');combo.configure(values=values)
            variable=self.default_audio if kind=='audio' else self.default_sub
            if variable.get() not in values:variable.set(values[0])
        remaining=[iid for iid in selection if table.exists(iid)]
        if remaining:table.selection_set(remaining)
        if focus and table.exists(focus):table.focus(focus)
        if yview:table.yview_moveto(yview[0])
        self.summary.set(f"Wybrano: napisy {len(self.chosen['subtitle'])}" if self.export_only else f"Wybrano: dźwięk {len(self.chosen['audio'])} • napisy {len(self.chosen['subtitle'])}")
        self.update_srt_buttons()
        if not self.export_only and any(t['index'] in self.chosen['subtitle'] for t in self.external_tracks()):
            fmt=self.initial_settings['OUTPUT_FORMAT'];label={'mp4':'MP4','mov':'MOV'}.get(fmt,'MKV')
            self.summary.set(self.summary.get()+' • wynik '+label)
        if not self.loading and self.info is not None:
            self.apply_button.state(['!disabled']);self.add_srt_button.state(['!disabled'])
            self.teletext_button.state(['!disabled'] if any(t.get('codec_name')=='dvb_teletext' for t in self.pool('subtitle')) else ['disabled'])
            if any(t['index'] in self.chosen['subtitle'] and t.get('codec_name') in SRT_EXTRACT_CODECS for t in self.pool('subtitle')) and not self.exporting:
                self.export_button.state(['!disabled'])
            else:self.export_button.state(['disabled'])

    def set_chosen(self,kind,chosen):
        if self.loading:return
        self.chosen[kind]=set(chosen)
        self.refresh();self.status.set('Wybór zmieniony. Naciśnij „Zapisz osobne pliki SRT”, aby wykonać eksport.' if self.export_only else 'Wybór zmieniony. Naciśnij „Zapisz i zamknij”, aby zastosować go podczas konwersji.')

    def choose_all(self,enabled):
        if self.loading:return
        for kind in ('audio','subtitle'):
            self.chosen[kind]={t['index'] for t in self.pool(kind)} if enabled else set()
        self.refresh();self.status.set('Wybór zmieniony. Naciśnij „Zapisz osobne pliki SRT”, aby wykonać eksport.' if self.export_only else 'Wybór zmieniony. Naciśnij „Zapisz i zamknij”, aby go zastosować.')

    def toggle_indexes(self,indexes):
        if self.loading or self.info is None:return
        for track in self.all_tracks():
            if str(track['index']) in {str(index) for index in indexes}:self.chosen[track['kind']]^={track['index']}
        self.refresh();self.status.set('Wybór zmieniony. Naciśnij „Zapisz osobne pliki SRT”, aby wykonać eksport.' if self.export_only else 'Wybór zmieniony. Naciśnij „Zapisz i zamknij”, aby go zastosować.')

    def click(self,event):
        table=self.table;row=table.identify_row(event.y)
        if table.identify_region(event.x,event.y)!='heading' and table.identify_column(event.x)=='#0' and row:
            table.focus_set();table.focus(row);self.toggle_indexes({row});return 'break'

    def space(self,event=None):
        rows=self.table.selection() or ((self.table.focus(),) if self.table.focus() else ())
        self.toggle_indexes(set(rows));return 'break'

    def toggle_all(self):
        ids={t['index'] for t in self.all_tracks()} if self.info else set()
        self.choose_all(not bool(ids and ids<=self.chosen['audio']|self.chosen['subtitle']))

    def selection_spec(self):
        by_language=self.by_language.get()
        spec={'audio_mode':'selected' if self.chosen['audio'] else 'none',
              'subtitles_mode':'selected' if any(t['index'] in self.chosen['subtitle'] and 'external' not in t for t in self.pool('subtitle')) else 'none',
              'audio_copy':self.copy_audio.get(),'audio':[],'subtitles':[],'audio_default':None,'subtitle_default':None,
              'teletext':copy.deepcopy(self.teletext_options)}
        for kind,key in [('audio','audio'),('subtitle','subtitles')]:
            spec[key]=[track_rule(t,by_language) for t in self.pool(kind) if t['index'] in self.chosen[kind] and 'external' not in t]
            default=(self.default_audio if kind=='audio' else self.default_sub).get()
            if default in self.default_maps[kind] and spec[key] and 'external' not in self.default_maps[kind][default]:
                spec['audio_default' if kind=='audio' else 'subtitle_default']=track_rule(self.default_maps[kind][default],by_language)
        return normalise_track_spec(spec)


    def target_ids(self):
        entries=self.app.entries if self.scope.get()=='Cała kolejka' else self.targets if self.scope.get()=='Zaznaczone filmy' else [self.entry]
        return [e['id'] for e in entries]

    def apply(self):
        if self.loading:return
        try:
            current=Path(self.path).stat();require((current.st_size,current.st_mtime_ns)==self.signature,'Plik filmu zmienił się. Otwórz okno ponownie.')
            external=self.external_selection()
            for item in external:
                if item['enabled']:read_external_srt(item)
            count=self.app.apply_track_selection(self.selection_spec(),self.target_ids(),external,self.entry['id'])
            self.close()
        except (ValueError,OSError) as exc:
            message='Nie zapisano wyboru ścieżek: '+str(exc)
            self.status.set(message);self.app._log(message,'error')

    def clear_override(self):
        if self.app.running:return
        self.external_subtitles=self.external_selection()
        ids=set(self.target_ids());entries=[e for e in self.app.entries if e['id'] in ids and 'tracks' in e]
        if entries:
            self.app._checkpoint_queue()
            for entry in entries:
                entry.pop('tracks',None);entry.update(status='waiting',output='',message='')
                self.app.progress_rows.pop(entry['id'],None)
            self.app._queue_changed();self.app._selection_changed()
        base=copy.deepcopy(DEFAULTS)
        for key in ('TRACKS_JSON','AUDIO_STREAM','OUTPUT_FORMAT','OUTPUT_EXTENSION','MOVFLAGS'):base[key]=self.app.vars[key].get()
        self.initial_settings=entry_settings(base,self.entry);self.spec=normalise_track_spec(self.initial_settings['TRACKS_JSON']);self.teletext_options=copy.deepcopy(self.spec['teletext'])
        self.chosen={'audio':set(),'subtitle':set()};self.copy_audio.set(self.spec['audio_copy'])
        self.default_audio.set('');self.default_sub.set(self.NO_SUB_DEFAULT)
        self.by_language.set(not any(r['match']=='position' for key in ('audio','subtitles') for r in self.spec[key]))
        if self.info:self.initial_choices()
        self.status.set('Usunięto indywidualny wybór ścieżek. Wczytano wybór z profilu filmu albo panelu.')

    def show_details(self):
        if not self.info:return
        win=tk.Toplevel(self.window);win.title('Informacje o filmie');win.geometry('760x540');win.transient(self.window);themed(win,background='PANEL')
        body=ttk.Frame(win,padding=12,style='Panel.TFrame');body.pack(fill='both',expand=True)
        text=themed(tk.Text(body,background=FIELD,foreground=FG,wrap='word',relief='flat',padx=10,pady=10),background='FIELD',foreground='FG')
        bar=ttk.Scrollbar(body,command=text.yview);text.configure(yscrollcommand=bar.set);bar.pack(side='right',fill='y');text.pack(fill='both',expand=True)
        fmt=self.info['format'];lines=[self.path,'',fmt.get('format_long_name',''),f"Czas: {fmt.get('duration','—')} s",'']
        for stream in self.info.get('streams',[]):
            kind=stream.get('codec_type','');line=f"#{stream.get('index','')} • {kind} • {stream.get('codec_name','—')}"
            if kind=='video':line+=f" • {stream.get('width')} × {stream.get('height')} • FPS {stream.get('avg_frame_rate','—')}"
            elif kind=='audio':line+=f" • {stream.get('channels','—')} kanałów • {stream.get('sample_rate','—')} Hz"
            lines.append(line);lines.append('  '+str(stream.get('tags',{})))
        text.insert('end','\n'.join(lines));text.configure(state='disabled')
        def close():
            win.destroy()
            if not self.closed:self.window.grab_set()
        win.protocol('WM_DELETE_WINDOW',close);win.grab_set()

    def browse_folder(self):
        name=filedialog.askdirectory(parent=self.window,title='Folder dla osobnych plików SRT',initialdir=self.export_directory.get())
        if name:self.export_directory.set(name)

    def open_folder(self):
        try:
            directory=Path(self.export_directory.get()).expanduser().absolute();require(directory.is_dir(),'Folder jeszcze nie istnieje. Wybierz folder lub zapisz napisy.')
            open_path(directory)
        except (ValueError,OSError) as exc:self.status.set(str(exc))

    def export(self):
        if self.loading or self.exporting:return
        try:
            indexes=sorted(t['index'] for t in self.pool('subtitle') if 'external' not in t and t['index'] in self.chosen['subtitle'])
            external=copy.deepcopy(self.external_selection())
            require(indexes or any(item['enabled'] for item in external),'Zaznacz napisy wbudowane lub zewnętrzne pliki SRT do eksportu.')
            require(any(item['enabled'] for item in external) or any(t['index'] in indexes and t.get('codec_name') in SRT_EXTRACT_CODECS for t in self.pool('subtitle')),
                    'SRT można zapisać z napisów tekstowych. PGS / VobSub wymagają OCR poza programem.')
            directory=self.export_directory.get().strip();require(directory,'Wybierz folder dla plików SRT.')
        except ValueError as exc:self.status.set(str(exc));return
        self.exporting=True;self.export_cancel=threading.Event();self.export_button.state(['disabled']);self.cancel_button.state(['!disabled'])
        repair=copy.deepcopy(self.export_repair) if self.use_ts_cuts.get() else None;plain=self.plain_srt.get()
        overwrite=self.overwrite.get();teletext=copy.deepcopy(self.teletext_options);self.status.set('Eksportuję napisy; oryginalny film i zewnętrzne SRT pozostają bez zmian…')
        def work():
            try:
                result=export_subtitles_srt(self.ffmpeg,self.ffprobe,self.path,indexes,directory,overwrite,self.export_cancel,
                    lambda n,total,path:self.events.put(('export_progress',(n,total,path))),self.signature,teletext,repair,plain,external_subtitles=external)
                self.app.events.put({'type':'subtitles_exported','result':result})
                self.events.put(('export_done',result))
            except InterruptedError:self.events.put(('export_error','Przerwano eksport SRT.'))
            except Exception as exc:self.events.put(('export_error',str(exc)))
        self.start_worker(work)

    def poll(self):
        if self.closed:return
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='probe':
                    self.info=data;self.loading=False;self.initial_choices()
                elif kind=='error':
                    self.loading=False;self.status.set('Nie odczytano ścieżek: '+data)
                elif kind=='export_progress':self.status.set(f'Eksport SRT: {data[0]} / {data[1]} • {Path(data[2]).name}')
                elif kind in ('export_done','export_error'):
                    self.exporting=False;self.cancel_button.state(['disabled']);self.refresh()
                    if kind=='export_error':self.status.set(data)
                    else:
                        text=f"SRT: zapisano {len(data['written'])}, pominięto {len(data['skipped'])}, błędy {len(data['errors'])}. "+('Przerwano. ' if data['cancelled'] else '')
                        if data['written']:text+='Folder: '+str(Path(data['written'][0]).parent)+'. '
                        if data.get('review'):
                            text+=f"Sprawdź treść {len(data['review'])} napisów przecinających wycięcia. "
                            for note in data['review'][:30]:self.app._log(note,'warning')
                        if data['errors']:text+=data['errors'][0][-450:]
                        elif data['skipped']:text+=data['skipped'][0][-300:]
                        self.status.set(text)
        except queue.Empty:pass
        self.poll_after=self.window.after(80,self.poll)

    def close(self):
        if self.closed:return
        self.closed=True;self.cancel_event.set();self.export_cancel.set()
        self.window.after_cancel(self.poll_after)
        deadline=time.monotonic()+5
        for worker in self.workers:worker.join(timeout=max(0,deadline-time.monotonic()))
        self.app._track_selector=None;self.window.destroy()
        parent=getattr(self,'_export_parent',None)
        if parent is not None and parent.winfo_exists():parent.grab_set()


class ProfileManager:
    def __init__(self,app,capture=False):
        if app._profiles_window is not None and app._profiles_window.winfo_exists():
            app._profiles_window.lift();return
        self.app=app;self.profiles=[];self.current=None
        self.window=app._modal('Profile ustawień • Konwerter Wideo','1020x720')
        app._profiles_window=self.window
        self.window.minsize(850,640)
        self.name=tk.StringVar();self.description=tk.StringVar();self.scope=tk.StringVar(value='Zaznaczone filmy')
        self.include=tk.BooleanVar(value=True)
        self.status=tk.StringVar(value='Profil obejmuje obraz, dźwięk, rozmiar i opcjonalnie filtry filmu. Ścieżki lokalne pozostają bez zmian.')
        self.load_error=False
        try:self.profiles=read_profiles(app.profiles_path())
        except (ValueError,OSError,TypeError) as exc:
            self.status.set('Nie można odczytać biblioteki profili: '+str(exc));self.load_error=True
        body=ttk.Frame(self.window,padding=18,style='Panel.TFrame');body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=3);body.columnconfigure(1,weight=5);body.rowconfigure(1,weight=1)
        ttk.Label(body,text='Twoje profile ustawień',style='Section.TLabel').grid(row=0,column=0,columnspan=2,sticky='w',pady=(0,12))
        left=ttk.Frame(body,style='Panel.TFrame');left.grid(row=1,column=0,sticky='nsew',padx=(0,15));left.rowconfigure(0,weight=1);left.columnconfigure(0,weight=1)
        self.list=ttk.Treeview(left,columns=('name',),show='headings',selectmode='browse')
        self.list.heading('name',text='Nazwa profilu');self.list.column('name',width=225,minwidth=160)
        self.list.grid(row=0,column=0,sticky='nsew');bar=ttk.Scrollbar(left,command=self.list.yview);bar.grid(row=0,column=1,sticky='ns');self.list.configure(yscrollcommand=bar.set)
        self.list.bind('<<TreeviewSelect>>',self.select)
        imports=ttk.Frame(left,style='Panel.TFrame');imports.grid(row=1,column=0,columnspan=2,sticky='ew',pady=(8,0))
        ttk.Button(imports,text='Import JSON',command=self.import_json,width=0).pack(side='left')
        ttk.Button(imports,text='Eksport JSON',command=self.export_json,width=0).pack(side='left',padx=5)
        ttk.Button(imports,text='Usuń',command=self.delete,width=0).pack(side='right')
        right=ttk.Frame(body,style='Panel.TFrame');right.grid(row=1,column=1,sticky='nsew');right.columnconfigure(0,weight=1);right.rowconfigure(5,weight=1)
        ttk.Label(right,text='Nazwa',style='Field.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Entry(right,textvariable=self.name).grid(row=1,column=0,sticky='ew',pady=(4,10))
        ttk.Label(right,text='Opis',style='Field.TLabel').grid(row=2,column=0,sticky='w')
        ttk.Entry(right,textvariable=self.description).grid(row=3,column=0,sticky='ew',pady=(4,10))
        ttk.Checkbutton(right,text='Zapisuj / stosuj również filtry wybranego filmu (crop, delogo…)',variable=self.include).grid(row=4,column=0,sticky='w',pady=(0,8))
        details_area=ttk.Frame(right,style='Panel.TFrame');details_area.grid(row=5,column=0,sticky='nsew')
        self.details=themed(tk.Text(details_area,background=FIELD,foreground=FG,wrap='word',height=8,relief='flat',padx=10,pady=10),background='FIELD',foreground='FG')
        detail_scroll=ttk.Scrollbar(details_area,command=self.details.yview);detail_scroll.pack(side='right',fill='y')
        self.details.configure(yscrollcommand=detail_scroll.set);self.details.pack(side='left',fill='both',expand=True)
        self.details.configure(state='disabled')
        edit=ttk.Frame(right,style='Panel.TFrame');edit.grid(row=6,column=0,sticky='ew',pady=(9,0))
        ttk.Button(edit,text='Nowy z bieżących ustawień',command=self.create,width=0).pack(side='left')
        ttk.Button(edit,text='Zmień nazwę / opis',command=self.rename,width=0).pack(side='right')
        ttk.Button(right,text='Zastąp parametry profilu bieżącymi ustawieniami…',command=self.update,width=0).grid(row=7,column=0,sticky='ew',pady=(8,0))
        note=ttk.Label(body,textvariable=self.status,style='Muted.TLabel',wraplength=950);note.grid(row=2,column=0,columnspan=2,sticky='ew',pady=(14,10));note.bind('<Configure>',lambda e:note.configure(wraplength=max(300,e.width-5)))
        actions=ttk.Frame(body,style='Panel.TFrame');actions.grid(row=3,column=0,columnspan=2,sticky='ew')
        ttk.Combobox(actions,textvariable=self.scope,values=['Zaznaczone filmy','Cała kolejka'],state='readonly',width=20).pack(side='left')
        ttk.Button(actions,text='Przypisz profil',command=self.apply,style='Accent.TButton',width=0).pack(side='left',padx=7)
        ttk.Button(actions,text='Użyj panelu',command=self.clear,width=0).pack(side='left')
        ttk.Button(actions,text='Ustaw w panelu',command=self.to_panel,width=0).pack(side='left',padx=7)
        ttk.Button(actions,text='Zamknij',command=self.close,width=0).pack(side='right')
        self.window.protocol('WM_DELETE_WINDOW',self.close);self.window.grab_set();self.refresh()
        if capture:
            if self.list.selection():self.list.selection_remove(*self.list.selection())
            self.current=None;self.name.set('');self.description.set('')
            self.show_details('Wpisz nazwę, np. „Serial 300 MB”.\n\n„Nowy z bieżących ustawień” zapisze parametry pierwszego zaznaczonego filmu albo panelu, jeżeli żaden film nie jest zaznaczony.\n\nZaznacz opcję filtrów, aby zapamiętać crop / delogo wybranego filmu.')
            self.status.set('Wpisz nazwę i naciśnij „Nowy z bieżących ustawień”.')

    def refresh(self,chosen=None):
        self.list.delete(*self.list.get_children())
        for p in sorted(self.profiles,key=lambda p:p['name'].casefold()):self.list.insert('','end',iid=p['id'],values=(p['name'],))
        if chosen and self.list.exists(chosen):self.list.selection_set(chosen);self.list.focus(chosen);self.select()
        elif self.profiles:self.list.selection_set(self.list.get_children()[0]);self.select()
        else:self.current=None;self.show_details('Brak profili. Ustaw parametry w głównym oknie, a następnie utwórz profil.\n\nZaznacz film, aby zapamiętać także jego filtry. Możesz też zaimportować wcześniejszy profil JSON.')

    def show_details(self,text):
        self.details.configure(state='normal');self.details.delete('1.0','end');self.details.insert('end',text);self.details.configure(state='disabled')

    def selected(self):
        chosen=self.list.selection()
        profile=next((p for p in self.profiles if chosen and p['id']==chosen[0]),None)
        require(profile is not None,'Wybierz profil z listy.')
        return profile

    def select(self,event=None):
        try:p=self.selected()
        except ValueError:return
        self.current=p['id'];self.name.set(p['name']);self.description.set(p['description'])
        s=p['settings'];mode=f"{s['TARGET_SIZE_MB']} MB / 2 przebiegi" if s['TARGET_SIZE_MB'] else f"CRF {s['CRF']}"
        text=f"{p['name']}\n\nObraz: {s['VIDEO_CODEC']} • {mode}\nAnaliza: {s['FIRST_PASS_PRESET']} • wynik: {s['PRESET']}\nDźwięk: {s['AUDIO_CODEC']} • {s['AUDIO_BITRATE']} • {s['AUDIO_CHANNELS']} kanały\nNormalizacja: {'tak' if s['NORMALIZE'] else 'nie'}\nKontener: {s['OUTPUT_FORMAT']}\nProporcje 16:9: {'tak' if s['FORCE_DAR_16_9'] else 'nie'}\n\nFiltr wspólny: {s['VIDEO_FILTER'] or 'brak'}\nFiltry filmu: {p['filter'] if p['filter'] is not None else '(profil ich nie zmienia)'}\n\nWszystkie parametry:\n"
        if s.get('TRACKS_JSON'):
            text=text.replace('Wszystkie parametry:\n',describe_track_spec(s['TRACKS_JSON'])+'\n\nWszystkie parametry:\n')
            if normalise_track_spec(s['TRACKS_JSON'])['audio_copy']:
                text=re.sub(r'Dźwięk:.*?\nNormalizacja:.*?\n','Dźwięk: oryginalne ścieżki, bez zmiany kodeka\nNormalizacja: pomijana przy kopiowaniu\n',text)
        text+='\n'.join(f'{k}: {v}' for k,v in s.items() if k!='TRACKS_JSON')
        self.show_details(text)

    def store(self,profiles,chosen):
        require(not self.load_error,'Biblioteka profili jest uszkodzona. Zachowaj plik profile.json i popraw go przed zapisem; dotychczasowy plik nie został nadpisany.')
        write_profiles(self.app.profiles_path(),profiles)
        self.profiles=profiles;self.refresh(chosen)

    def attempt(self,fn):
        try:fn()
        except (ValueError,OSError,TypeError,tk.TclError) as exc:self.status.set(str(exc))

    def create(self):
        def action():
            name=self.name.get().strip() or 'Nowy profil'
            profile=self.app.capture_profile(name,self.description.get(),self.include.get())
            self.store(self.profiles+[profile],profile['id'])
            self.status.set(f'Zapisano profil „{name}”. Będzie dostępny po ponownym uruchomieniu programu.')
        self.attempt(action)

    def rename(self):
        def action():
            old=self.selected();new=normalise_profile(dict(old,name=self.name.get(),description=self.description.get()))
            self.store([new if p['id']==old['id'] else p for p in self.profiles],new['id'])
            self.status.set('Zmieniono nazwę i opis. Filmy w kolejce zachowały wcześniej przypisane parametry.')
        self.attempt(action)

    def update(self):
        def action():
            old=self.selected()
            if not messagebox.askyesno('Aktualizacja profilu',f'Zastąpić parametry profilu „{old["name"]}” bieżącymi parametrami wybranego filmu / panelu?',parent=self.window):return
            new=self.app.capture_profile(self.name.get(),self.description.get(),self.include.get());new['id']=old['id']
            self.store([new if p['id']==old['id'] else p for p in self.profiles],new['id'])
            self.status.set('Zaktualizowano profil. Aby zmienić kolejkę, przypisz go ponownie.')
        self.attempt(action)

    def delete(self):
        def action():
            p=self.selected()
            if not messagebox.askyesno('Usuń profil',f'Usunąć „{p["name"]}” z biblioteki? Filmy zachowają przypisane ustawienia.',parent=self.window):return
            self.store([v for v in self.profiles if v['id']!=p['id']],None)
        self.attempt(action)

    def targets(self):
        return [e['id'] for e in (self.app.entries if self.scope.get()=='Cała kolejka' else self.app._selected_entries())]

    def apply(self):
        def action():
            count=self.app.apply_named_profile(self.selected(),self.targets(),self.include.get())
            self.status.set(f'Zmieniono {count} filmów. Możesz zamknąć okno i cofnąć zmianę przyciskiem „Cofnij”.')
        self.attempt(action)

    def clear(self):
        def action():
            ids=self.targets();require(ids,'Zaznacz filmy albo wybierz całą kolejkę.')
            count=self.app.clear_entry_profiles(ids);self.status.set(f'{count} filmów używa teraz parametrów panelu. Filtry pozostały zachowane.')
        self.attempt(action)

    def to_panel(self):
        def action():
            p=self.selected();full=self.app.collect_settings();full.update(p['settings'])
            self.app._settings_to_vars(full);self.app._save_preferences(self.app.collect_settings())
            self.status.set('Wczytano parametry do panelu. Filtry filmu stosuje przycisk „Przypisz profil”; filmy z własnym profilem zachowują swoje parametry.')
        self.attempt(action)

    def import_json(self):
        name=filedialog.askopenfilename(parent=self.window,title='Importuj profil JSON (również z wersji 1.x)',filetypes=[('Profil JSON','*.json')])
        if not name:return
        def action():
            data=json.loads(Path(name).read_text(encoding='utf-8-sig'))
            require(isinstance(data,dict),'Nieprawidłowy plik profilu.')
            incoming=data.get('profiles',[data]);require(isinstance(incoming,list) and incoming,'Brak profili w pliku.')
            profiles=copy.deepcopy(self.profiles);names={p['name'].casefold() for p in profiles}
            for raw in incoming:
                require(isinstance(raw,dict),'Nieprawidłowy profil w importowanym pliku.')
                p=normalise_profile(raw,name=raw.get('name',Path(name).stem));base=p['name'];index=2
                while p['name'].casefold() in names:p['name']=f'{base[:85]} ({index})';index+=1
                p['id']=uuid.uuid4().hex;names.add(p['name'].casefold());profiles.append(p)
            self.store(profiles,p['id']);self.status.set(f'Zaimportowano {len(incoming)} profili. Ścieżki lokalne nie zostały zmienione.')
        self.attempt(action)

    def export_json(self):
        def action():
            p=self.selected();name=filedialog.asksaveasfilename(parent=self.window,title='Eksportuj profil',defaultextension='.json',initialfile='profil.json',filetypes=[('Profil JSON','*.json')])
            if name:
                self.app._safe_export_path(name)
                atomic_json(name,{'app':'Konwerter Wideo','version':APP_VERSION,**p})
                self.status.set('Wyeksportowano profil wraz z parametrami i zapisanymi filtrami.')
        self.attempt(action)

    def close(self):
        self.app._profiles_window=None;self.window.destroy()


class ImportSourcesDialog:
    def __init__(self,app,paths,rejected=()):
        self.app,self.paths=app,list(paths)
        self.initial_errors=[f'{name}: {reason}' for name,reason in rejected]
        self.window=app._modal('Dodawanie folderów i list TXT','740x455')
        self.window.minsize(600,380)
        self.cancel_event=threading.Event();self.events=queue.Queue();self.busy=False;self.closed=False
        self.entries=[];self.errors=[]
        self.recursive=tk.BooleanVar(value=False)
        self.status=tk.StringVar(value='Sprawdź wybór folderów i list. Żaden plik źródłowy nie jest przenoszony.')
        body=ttk.Frame(self.window,padding=18,style='Panel.TFrame');body.pack(fill='both',expand=True)
        ttk.Label(body,text='Dodaj do kolejki',style='Section.TLabel').pack(anchor='w')
        self.text=themed(tk.Text(body,height=7,wrap='word',relief='flat',background=FIELD,foreground=FG,padx=9,pady=8),background='FIELD',foreground='FG')
        self.text.pack(fill='both',expand=True,pady=10)
        self.text.insert('end','\n'.join(map(str,paths)));self.text.configure(state='disabled')
        self.check=ttk.Checkbutton(body,text='Uwzględnij podfoldery (same filmy; bez otwierania list TXT znalezionych w folderach)',variable=self.recursive,command=self.invalidate)
        self.check.pack(anchor='w')
        if not any(Path(p).is_dir() for p in paths):self.check.state(['disabled'])
        label=ttk.Label(body,textvariable=self.status,style='Muted.TLabel',wraplength=680);label.pack(fill='x',pady=(10,6))
        label.bind('<Configure>',lambda e:label.configure(wraplength=max(200,e.width-5)))
        self.bar=ttk.Progressbar(body,mode='indeterminate');self.bar.pack(fill='x',pady=(0,10))
        row=ttk.Frame(body,style='Panel.TFrame');row.pack(fill='x')
        self.scan_button=ttk.Button(row,text='Sprawdź pliki',command=self.scan);self.scan_button.pack(side='left')
        self.add_button=ttk.Button(row,text='Dodaj do kolejki',command=self.apply,style='Accent.TButton');self.add_button.pack(side='right');self.add_button.state(['disabled'])
        ttk.Button(row,text='Anuluj',command=self.close).pack(side='right',padx=8)
        self.window.protocol('WM_DELETE_WINDOW',self.close);self.window.grab_set()
        self.poll_after=self.window.after(80,self.poll)
        self.scan()

    def invalidate(self):
        self.entries=[];self.add_button.state(['disabled']);self.status.set('Zmieniono zakres. Naciśnij „Sprawdź pliki”.')

    def scan(self):
        if self.busy:return
        self.busy=True;self.entries=[];self.add_button.state(['disabled']);self.scan_button.state(['disabled']);self.check.state(['disabled'])
        self.status.set('Odczytuję foldery i listy…');self.bar.start(12)
        recursive=self.recursive.get();base=self.app.list_base.get()
        def work():
            try:
                entries,errors=collect_import_sources(self.paths,recursive,base,self.cancel_event,
                    lambda n:self.events.put(('count',n)))
                self.events.put(('done',(entries,self.initial_errors+errors)))
            except InterruptedError:pass
            except Exception as exc:self.events.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        if self.closed:return
        try:
            while True:
                kind,value=self.events.get_nowait()
                if kind=='count':self.status.set(f'Znaleziono {value} filmów…')
                else:
                    self.busy=False;self.bar.stop();self.scan_button.state(['!disabled'])
                    if any(Path(p).is_dir() for p in self.paths):self.check.state(['!disabled'])
                    if kind=='error':self.status.set(value);continue
                    self.entries,self.errors=value
                    existing={os.path.normcase(str(Path(e['path']).absolute())) for e in self.app.entries}
                    duplicates=sum(os.path.normcase(e['path']) in existing for e in self.entries)
                    self.status.set(f'Znaleziono {len(self.entries)} filmów • już w kolejce: {duplicates} • uwagi: {len(self.errors)}. Dodanie całej grupy można cofnąć.')
                    if self.entries:self.add_button.state(['!disabled'])
                    if self.errors:
                        self.text.configure(state='normal');self.text.insert('end','\n\nUwagi:\n'+'\n'.join(self.errors[:20]));self.text.configure(state='disabled')
        except queue.Empty:pass
        self.poll_after=self.window.after(80,self.poll)

    def apply(self):
        if self.busy or not self.entries or self.app.running:return
        self.app._add_entries(self.entries)
        for error in self.errors[:10]:self.app._log(error,'warning')
        self.close()

    def close(self):
        self.closed=True;self.cancel_event.set();self.bar.stop()
        self.window.after_cancel(self.poll_after);self.window.destroy()


class AppearanceEditor:
    """Podgląd zmienia wyłącznie wygląd; Anuluj przywraca poprzedni motyw."""
    def __init__(self,app):
        self.app=app
        self.original=copy.deepcopy(app.appearance)
        self.mode=tk.StringVar(value=self.original['mode'])
        self.values={key:tk.StringVar(value=value) for key,value in self.original['colors'].items()}
        self.loading=True
        self.closed=False
        self.timer=None
        self.window=app._modal('Wygląd aplikacji • Konwerter Wideo','760x720')
        self.window.minsize(680,650)
        self.window.geometry(f'760x{min(720,max(650,self.window.winfo_screenheight()-100))}')
        self.window.protocol('WM_DELETE_WINDOW',self.cancel)
        self.window.bind('<Escape>',lambda _:self.cancel())
        self.window.bind('<Destroy>',self._destroyed,add='+')
        self.status=tk.StringVar()
        self.color_widgets={}
        self.mode_buttons={}
        self._layout()
        for value in self.values.values():value.trace_add('write',self._schedule)
        self.loading=False
        self._sync_controls()
        self.status.set('Zmiany widać od razu. „Zapisz motyw” zapamiętuje wybór; „Anuluj” cofa podgląd.')
        self.window.grab_set()

    def _layout(self):
        body=ttk.Frame(self.window,style='Panel.TFrame',padding=16)
        body.pack(fill='both',expand=True)
        footer=ttk.Frame(body,style='Panel.TFrame')
        footer.pack(fill='x',side='bottom',pady=(8,0))
        ttk.Button(footer,text='Anuluj',command=self.cancel,width=0).pack(side='left')
        self.save_button=ttk.Button(footer,text='Zapisz motyw',command=self.save,style='Accent.TButton',
                                    image=self.app.icons.icon('save','ink'),compound='left',width=0)
        self.save_button.pack(side='right')
        ttk.Label(body,text='Wygląd aplikacji',image=self.app.icons.icon('palette','accent'),
                  compound='left',style='Section.TLabel').pack(anchor='w')
        ttk.Label(body,text='Wybierz gotowy motyw lub stwórz własną paletę kolorów.',
                  style='Muted.TLabel').pack(anchor='w',pady=(4,10))
        modes=ttk.Frame(body,style='Panel.TFrame')
        modes.pack(fill='x')
        for col,(mode,icon) in enumerate((('dark','moon'),('light','sun'),('custom','palette'))):
            modes.columnconfigure(col,weight=1,uniform='appearance')
            button=ttk.Radiobutton(modes,text=THEME_NAMES[mode],variable=self.mode,value=mode,
                                   image=self.app.icons.icon(icon,'muted'),compound='left',
                                   style='Nav.TRadiobutton',command=self._preview)
            button.grid(row=0,column=col,sticky='ew',padx=(0 if col==0 else 6,0))
            self.mode_buttons[mode]=(button,icon)
        ttk.Separator(body).pack(fill='x',pady=12)
        ttk.Label(body,text='Paleta trybu własnego',style='Field.TLabel').pack(anchor='w')
        ttk.Label(body,text='Wybierz „Własny”, a następnie kliknij próbkę koloru lub wpisz kod #RRGGBB.',
                  style='Muted.TLabel',wraplength=640).pack(anchor='w',pady=(4,5))
        grid=ttk.Frame(body,style='Panel.TFrame')
        grid.pack(fill='both',expand=True)
        for col in (0,1):grid.columnconfigure(col,weight=1,uniform='colors')
        for index,(key,title) in enumerate(THEME_FIELDS):
            cell=ttk.Frame(grid,style='Panel.TFrame')
            cell.grid(row=index//2,column=index%2,sticky='ew',padx=(0 if index%2==0 else 22,0),pady=(3,3))
            ttk.Label(cell,text=title,style='Field.TLabel').pack(anchor='w',pady=(0,2))
            row=ttk.Frame(cell,style='Panel.TFrame')
            row.pack(fill='x')
            swatch=tk.Button(row,text='   ',width=3,relief='flat',borderwidth=0,
                             highlightthickness=1,command=lambda key=key:self.choose(key),cursor='hand2')
            swatch.pack(side='left',ipady=3,padx=(0,8))
            entry=ttk.Entry(row,textvariable=self.values[key],width=10,style='Compact.TEntry')
            entry.pack(side='left')
            self.color_widgets[key]=(entry,swatch)
        bases=ttk.Frame(body,style='Panel.TFrame')
        bases.pack(fill='x',pady=(8,6))
        ttk.Label(bases,text='Baza własnej palety:',style='Muted.TLabel').pack(side='left',padx=(0,9))
        ttk.Button(bases,text='Ciemna',style='Compact.TButton',command=lambda:self.load_base(DARK_PALETTE),
                   image=self.app.icons.icon('moon'),compound='left',width=0).pack(side='left')
        ttk.Button(bases,text='Jasna',style='Compact.TButton',command=lambda:self.load_base(LIGHT_PALETTE),
                   image=self.app.icons.icon('sun'),compound='left',width=0).pack(side='left',padx=5)
        ttk.Button(bases,text='Poprzednia',style='Compact.TButton',command=lambda:self.load_base(self.original['colors']),
                   image=self.app.icons.icon('restore'),compound='left',width=0).pack(side='left')
        ttk.Label(body,textvariable=self.status,style='Muted.TLabel',wraplength=640).pack(fill='x',pady=(2,2))

    def _schedule(self,*_):
        if self.loading or self.closed:return
        if self.timer is not None:self.window.after_cancel(self.timer)
        self.timer=self.window.after(180,self._preview)

    def _read_colors(self):
        colors={key:value.get().strip() for key,value in self.values.items()}
        for key,title in THEME_FIELDS:
            require(re.fullmatch(r'#[0-9a-fA-F]{6}',colors[key]) is not None,
                    f'Kolor „{title}” wymaga kodu #RRGGBB, np. #087f8c.')
        return normalize_palette(colors)

    def _sync_controls(self):
        custom=self.mode.get()=='custom'
        for key,(entry,swatch) in self.color_widgets.items():
            value=self.values[key].get().strip()
            valid=re.fullmatch(r'#[0-9a-fA-F]{6}',value) is not None
            entry.configure(style='Compact.TEntry' if valid else 'Error.TEntry')
            entry.state(['!disabled'] if custom else ['disabled'])
            if valid:
                swatch.configure(background=value,activebackground=value,
                                 foreground=ink_on(value),disabledforeground=ink_on(value))
            swatch.configure(state='normal' if custom else 'disabled',highlightbackground=BORDER)
        for mode,(button,icon) in self.mode_buttons.items():
            button.configure(image=self.app.icons.icon(icon,'accent' if self.mode.get()==mode else 'muted'))

    def _preview(self):
        if self.timer is not None:self.window.after_cancel(self.timer)
        self.timer=None
        if self.closed or self.loading:return
        try:
            try:colors=self._read_colors()
            except ValueError:
                if self.mode.get()=='custom':raise
                colors=self.app.appearance['colors']
            self.app.set_appearance(self.mode.get(),colors)
            self.status.set(f'Podgląd: {THEME_NAMES[self.mode.get()]}. Zapisz motyw, aby używać go po kolejnym uruchomieniu.')
        except ValueError as exc:self.status.set(str(exc))
        self._sync_controls()

    def choose(self,key):
        if self.mode.get()!='custom':return
        from tkinter import colorchooser
        initial=self.values[key].get().strip()
        if not re.fullmatch(r'#[0-9a-fA-F]{6}',initial):initial=self.app.appearance['colors'][key]
        _,selected=colorchooser.askcolor(color=initial,parent=self.window,
                                        title='Kolor: '+dict(THEME_FIELDS)[key])
        if selected:self.values[key].set(selected)

    def load_base(self,base):
        self.loading=True
        for key,value in normalize_palette(base).items():self.values[key].set(value)
        self.mode.set('custom')
        self.loading=False
        self._preview()

    def save(self):
        try:
            try:colors=self._read_colors()
            except ValueError:
                if self.mode.get()=='custom':raise
                colors=self.app.appearance['colors']
            self.app.set_appearance(self.mode.get(),colors,persist=True)
        except (ValueError,OSError) as exc:
            messagebox.showerror('Nie zapisano motywu',str(exc),parent=self.window)
            return
        self.app._log('Zapisano motyw interfejsu: '+THEME_NAMES[self.mode.get()]+'.','success')
        self._finish()

    def cancel(self):
        if self.closed:return
        self.app.set_appearance(self.original['mode'],self.original['colors'])
        self._finish()

    def _finish(self):
        if self.timer is not None:
            self.window.after_cancel(self.timer)
            self.timer=None
        self.closed=True
        self.app._theme_editor=None
        self.window.destroy()

    def _destroyed(self,event):
        if event.widget is self.window:
            self.closed=True
            if self.app._theme_editor is self:self.app._theme_editor=None


class FilterCloneDialog:
    """Kopiuje zapisany łańcuch filtrów; wybór w oknie nie zmienia kolejki."""
    def __init__(self,app,source_id,target_ids=()):
        self.app=app
        self.sources=[e['id'] for e in app.entries]
        self.chosen=set(target_ids)-{source_id}
        self.pressed=None
        self.window=app._modal('Klonowanie filtrów między filmami','1000x800')
        width=min(1000,self.window.winfo_screenwidth()-70)
        height=min(800,self.window.winfo_screenheight()-100)
        self.window.geometry(f'{width}x{height}')
        self.window.minsize(min(800,width),min(660,height))
        self.window.protocol('WM_DELETE_WINDOW',self.cancel)
        self.window.bind('<Escape>',lambda e:self.cancel())
        self.mode=tk.StringVar(value='replace')
        self.source_path=tk.StringVar()
        self.status=tk.StringVar()
        self._layout()
        self.source_combo.current(self.sources.index(source_id))
        self._source_changed()
        self.window.grab_set()

    def _label(self,parent,text,row,**kwargs):
        label=ttk.Label(parent,text=text,style='Muted.TLabel',wraplength=900)
        label.grid(row=row,column=0,sticky='ew',**kwargs)
        label.bind('<Configure>',lambda e:label.configure(wraplength=max(240,e.width-8)))
        return label

    def _layout(self):
        body=ttk.Frame(self.window,style='Panel.TFrame',padding=16)
        body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=1)
        body.rowconfigure(6,weight=1)
        ttk.Label(body,text='Skopiuj filtry na kolejne odcinki',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        self._label(body,'Kopiowana jest cała lista filtrów filmu, w tej samej kolejności. '
                    'Ustawienia w zakładkach są już wspólne dla kolejki.',1,pady=(5,10))
        source=ttk.Frame(body,style='Panel.TFrame')
        source.grid(row=2,column=0,sticky='ew')
        source.columnconfigure(0,weight=1)
        ttk.Label(source,text='Film źródłowy',style='Panel.TLabel').grid(row=0,column=0,sticky='w',pady=(0,4))
        self.source_combo=ttk.Combobox(source,state='readonly',values=[
            f'{n}. {Path(e["path"]).name}' for n,e in enumerate(self.app.entries,1)])
        self.source_combo.grid(row=1,column=0,sticky='ew')
        self.source_combo.bind('<<ComboboxSelected>>',self._source_changed)
        ttk.Entry(source,textvariable=self.source_path,state='readonly').grid(row=2,column=0,sticky='ew',pady=(5,8))
        ttk.Label(body,text='Filtry zapisane dla źródła',style='Panel.TLabel').grid(row=3,column=0,sticky='w',pady=(0,4))
        preview=ttk.Frame(body,style='Panel.TFrame')
        preview.grid(row=4,column=0,sticky='ew')
        preview.columnconfigure(0,weight=1)
        self.preview=themed(tk.Text(preview,height=3,background=FIELD,foreground=ACCENT,wrap='word',
                             relief='flat',padx=8,pady=7,state='disabled'),background='FIELD',foreground='ACCENT')
        preview_bar=ttk.Scrollbar(preview,orient='vertical',command=self.preview.yview)
        self.preview.configure(yscrollcommand=preview_bar.set)
        self.preview.grid(row=0,column=0,sticky='ew')
        preview_bar.grid(row=0,column=1,sticky='ns')
        tools=ttk.Frame(body,style='Panel.TFrame')
        tools.grid(row=5,column=0,sticky='ew',pady=(10,6))
        ttk.Label(tools,text='Filmy docelowe',style='Panel.TLabel').pack(side='left',padx=(0,14))
        ttk.Button(tools,text='Wszystkie pozostałe',width=0,command=self.select_all).pack(side='left')
        ttk.Button(tools,text='Odznacz',width=0,command=self.select_none).pack(side='left',padx=6)
        area=ttk.Frame(body,style='Panel.TFrame')
        area.grid(row=6,column=0,sticky='nsew')
        area.columnconfigure(0,weight=1)
        area.rowconfigure(0,weight=1)
        self.table=ttk.Treeview(area,columns=('name','filter','active','path'),show='tree headings',
                              selectmode='extended',height=5,style='Queue.Treeview')
        self.table.heading('#0',text='Wybór',command=self.toggle_all)
        self.table.column('#0',width=58,minwidth=50,stretch=False)
        for key,title,width,stretch in [('name','Film',240,True),('filter','Obecne filtry',290,True),
                                        ('active','Aktywny',75,False),('path','Ścieżka',350,True)]:
            self.table.heading(key,text=title)
            self.table.column(key,width=width,minwidth=60,stretch=stretch,anchor='w')
        vertical=ttk.Scrollbar(area,orient='vertical',command=self.table.yview)
        horizontal=ttk.Scrollbar(area,orient='horizontal',command=self.table.xview)
        self.table.configure(yscrollcommand=vertical.set,xscrollcommand=horizontal.set)
        self.table.grid(row=0,column=0,sticky='nsew')
        vertical.grid(row=0,column=1,sticky='ns')
        horizontal.grid(row=1,column=0,sticky='ew')
        self.table.bind('<ButtonPress-1>',self._press)
        self.table.bind('<ButtonRelease-1>',self._release)
        self.table.bind('<Double-1>',self._double_click)
        self.table.bind('<space>',self._space)
        modes=ttk.Frame(body,style='Panel.TFrame')
        modes.grid(row=7,column=0,sticky='ew',pady=(10,4))
        self.mode_buttons={}
        for label,value in [('Zastąp filtry wybranych filmów','replace'),
                            ('Dopisz skopiowane filtry na końcu','append')]:
            button=ttk.Radiobutton(modes,text=label,variable=self.mode,value=value,
                                   style='Mode.TRadiobutton',command=self._summary)
            button.pack(fill='x',pady=2)
            self.mode_buttons[value]=button
        self._label(body,'Crop i delogo zachowują współrzędne w pikselach. '
                    'Najpierw zapisz edycję filtrów odcinka źródłowego.',8,pady=(3,5))
        self.status_label=ttk.Label(body,textvariable=self.status,style='Muted.TLabel',wraplength=900)
        self.status_label.grid(row=9,column=0,sticky='ew',pady=(0,9))
        self.status_label.bind('<Configure>',lambda e:self.status_label.configure(wraplength=max(240,e.width-8)))
        footer=ttk.Frame(body,style='Panel.TFrame')
        footer.grid(row=10,column=0,sticky='ew')
        self.apply_button=ttk.Button(footer,text='Klonuj do wybranych',style='Accent.TButton',width=0,command=self.apply)
        self.apply_button.pack(side='right')
        ttk.Button(footer,text='Anuluj',width=0,command=self.cancel).pack(side='right',padx=8)

    def _source_id(self):
        index=self.source_combo.current()
        return self.sources[index] if 0<=index<len(self.sources) else None

    def _source_changed(self,event=None):
        source_id=self._source_id()
        source=next((e for e in self.app.entries if e['id']==source_id),None)
        self.chosen.discard(source_id)
        self.source_path.set(source['path'] if source else '')
        self.preview.configure(state='normal')
        self.preview.delete('1.0','end')
        self.preview.insert('end',source.get('filter','') or '(brak filtrów)' if source else '(brak źródła)')
        self.preview.configure(state='disabled')
        self.table.delete(*self.table.get_children())
        for entry in self.app.entries:
            if entry['id']!=source_id:
                self.table.insert('','end',iid=entry['id'],image=self.app.checkbox_images[entry['id'] in self.chosen],
                                  values=(Path(entry['path']).name,entry.get('filter','') or '—',
                                          'Tak' if entry.get('enabled',True) else 'Nie',entry['path']))
        self._summary()

    def _summary(self):
        source=next((e for e in self.app.entries if e['id']==self._source_id()),None)
        count=len(self.chosen)
        if not source or not source.get('filter','').strip():
            self.status.set('Źródło nie ma zapisanych filtrów. Wybierz inny film lub najpierw zapisz jego filtry.')
        else:
            occupied=sum(bool(e.get('filter','').strip()) for e in self.app.entries if e['id'] in self.chosen)
            suffix=(f' Istniejące filtry zostaną zastąpione w {occupied} filmach.'
                    if occupied and self.mode.get()=='replace' else ' Kolejność filtrów zostanie zachowana.')
            self.status.set(f'Wybrane filmy: {count}.'+suffix+' Zmianę można cofnąć.')
        self.apply_button.configure(text=f'Klonuj do wybranych ({count})',
                                    state='normal' if count and source and source.get('filter','').strip() else 'disabled')

    def _set_chosen(self,ids):
        self.chosen=set(ids)&set(self.table.get_children())
        for iid in self.table.get_children():
            self.table.item(iid,image=self.app.checkbox_images[iid in self.chosen])
        self._summary()

    def select_all(self):
        self._set_chosen(self.table.get_children())

    def select_none(self):
        self._set_chosen(())

    def toggle_all(self):
        self.select_none() if self.chosen==set(self.table.get_children()) else self.select_all()

    def _checkbox_at(self,event):
        if self.table.identify_column(event.x)=='#0' and self.table.identify_region(event.x,event.y) in ('tree','cell'):
            return self.table.identify_row(event.y)
        return ''

    def _press(self,event):
        self.pressed=self._checkbox_at(event) or None
        if self.pressed:
            self.table.focus_set()
            self.table.focus(self.pressed)
            self.table.selection_set(self.pressed)
            return 'break'

    def _release(self,event):
        iid=self.pressed
        self.pressed=None
        if iid:
            if self._checkbox_at(event)==iid:
                self._set_chosen(self.chosen^{iid})
            return 'break'

    def _double_click(self,event):
        return self._press(event) if self._checkbox_at(event) else 'break'

    def _space(self,event=None):
        selected=set(self.table.selection())
        if not selected and self.table.focus():
            selected={self.table.focus()}
        self._set_chosen(self.chosen^selected)
        return 'break'

    def apply(self):
        try:
            self.app.clone_file_filters(self._source_id(),[iid for iid in self.table.get_children() if iid in self.chosen],self.mode.get())
        except ValueError as exc:
            self.status.set(str(exc))
            return
        self.window.destroy()

    def cancel(self):
        self.window.destroy()


class FilterEditor:
    """Robocza lista filtrów jednego filmu; zapis jest atomową zmianą kolejki."""
    def __init__(self,app,targets):
        self.app=app
        self.targets=list(targets)
        self.items=[{'id':uuid.uuid4().hex,'raw':raw} for raw in split_filter_chain(targets[0].get('filter',''))]
        self.current=None
        self.spec=None
        self.dirty=False
        self.loading=False
        self.fields={}
        self.window=app._modal('Edytor filtrów • '+Path(targets[0]['path']).name,'1120x760')
        width=min(1120,max(860,self.window.winfo_screenwidth()-100))
        height=min(760,max(620,self.window.winfo_screenheight()-120))
        self.window.geometry(f'{width}x{height}')
        self.window.minsize(min(900,width),min(620,height))
        self.window.protocol('WM_DELETE_WINDOW',self.cancel)
        self.status=tk.StringVar(value='Filtry z listy TXT i pola -vf są wczytywane automatycznie.')
        self.raw_var=tk.StringVar()
        self.apply_all=tk.BooleanVar(value=False)
        self._layout()
        self._refresh(self.items[0]['id'] if self.items else None)
        self.window.grab_set()

    def _layout(self):
        outer=ttk.Frame(self.window,padding=16,style='Panel.TFrame')
        outer.pack(fill='both',expand=True)
        outer.columnconfigure(0,weight=1)
        outer.rowconfigure(1,weight=1)
        head=ttk.Frame(outer,style='Panel.TFrame')
        head.grid(row=0,column=0,sticky='ew',pady=(0,12))
        ttk.Label(head,text='Filtry filmu: '+Path(self.targets[0]['path']).name,style='Section.TLabel').pack(anchor='w')
        ttk.Label(head,text='Wykonanie od góry do dołu. Crop zmienia współrzędne dla kolejnych filtrów.\n'
                  'Wspólny filtr obrazu (np. scale) jest wykonywany po całej tej liście.',style='Muted.TLabel').pack(anchor='w',pady=(5,0))
        panes=ttk.Panedwindow(outer,orient='horizontal')
        panes.grid(row=1,column=0,sticky='nsew')
        left=ttk.Frame(panes,style='Panel.TFrame',padding=(0,0,10,0))
        right=ttk.Frame(panes,style='Panel.TFrame',padding=(10,0,0,0))
        panes.add(left,weight=5)
        panes.add(right,weight=5)
        left.columnconfigure(0,weight=1)
        left.rowconfigure(2,weight=1)
        add=ttk.Frame(left,style='Panel.TFrame')
        add.grid(row=0,column=0,sticky='ew',pady=(0,6))
        for text,command,icon in [('+ Crop',lambda:self.add_filter('crop'),'crop'),
                                  ('+ Delogo',lambda:self.add_filter('delogo'),'filter'),
                                  ('+ Inny / składnia',lambda:self.raw_dialog(add=True),'code')]:
            ttk.Button(add,text=text,command=command,width=0,image=self.app.icons.icon(icon),
                       compound='left',style='Compact.TButton').pack(side='left',padx=(0,5))
        actions=ttk.Frame(left,style='Panel.TFrame')
        actions.grid(row=1,column=0,sticky='ew',pady=(0,8))
        for text,command in [('↑',lambda:self.move_filter(-1)),('↓',lambda:self.move_filter(1)),
                             ('Powiel',self.duplicate_filter),('Usuń',self.remove_filter)]:
            ttk.Button(actions,text=text,command=command,width=0).pack(side='left',padx=(0,5))
        ttk.Button(actions,text='Wykryj pasy…',command=self.start_auto_crop,width=0).pack(side='left')
        area=ttk.Frame(left,style='Panel.TFrame')
        area.grid(row=2,column=0,sticky='nsew')
        area.columnconfigure(0,weight=1)
        area.rowconfigure(0,weight=1)
        self.table=ttk.Treeview(area,columns=('number','kind','raw'),show='headings',selectmode='browse')
        for key,title,width,stretch in [('number','Lp.',40,False),('kind','Filtr',85,False),('raw','Parametry / składnia',300,True)]:
            self.table.heading(key,text=title)
            self.table.column(key,width=width,minwidth=35,stretch=stretch,anchor='center' if key=='number' else 'w')
        bar=ttk.Scrollbar(area,orient='vertical',command=self.table.yview)
        horizontal=ttk.Scrollbar(area,orient='horizontal',command=self.table.xview)
        self.table.configure(yscrollcommand=bar.set,xscrollcommand=horizontal.set)
        self.table.grid(row=0,column=0,sticky='nsew')
        bar.grid(row=0,column=1,sticky='ns')
        horizontal.grid(row=1,column=0,sticky='ew')
        self.table.bind('<<TreeviewSelect>>',self._selection)
        self.table.bind('<Delete>',lambda e:self.remove_filter())
        self.form_canvas=themed(tk.Canvas(right,background=PANEL,highlightthickness=0,borderwidth=0),background='PANEL')
        form_bar=ttk.Scrollbar(right,orient='vertical',command=self.form_canvas.yview)
        self.form_canvas.configure(yscrollcommand=form_bar.set)
        form_bar.pack(side='right',fill='y')
        self.form_canvas.pack(side='left',fill='both',expand=True)
        self.form=ttk.Frame(self.form_canvas,style='Panel.TFrame')
        form_window=self.form_canvas.create_window((0,0),window=self.form,anchor='nw')
        self.form.bind('<Configure>',lambda e:self.form_canvas.configure(scrollregion=self.form_canvas.bbox('all')))
        self.form_canvas.bind('<Configure>',lambda e:self.form_canvas.itemconfigure(form_window,width=e.width))
        self.window.bind('<MouseWheel>',self._scroll_form)
        self.window.bind('<Button-4>',self._scroll_form)
        self.window.bind('<Button-5>',self._scroll_form)
        preview=ttk.Frame(outer,style='Panel.TFrame')
        preview.grid(row=2,column=0,sticky='ew',pady=(12,0))
        ttk.Label(preview,text='Wynikowy łańcuch -vf dla filmu',style='Panel.TLabel').pack(anchor='w',pady=(0,4))
        self.preview=themed(tk.Text(preview,height=3,background=FIELD,foreground=ACCENT,wrap='word',relief='flat',padx=8,pady=7),background='FIELD',foreground='ACCENT')
        self.preview.pack(fill='x')
        self.preview.configure(state='disabled')
        self.status_label=ttk.Label(outer,textvariable=self.status,style='Muted.TLabel',wraplength=1060)
        self.status_label.grid(row=3,column=0,sticky='ew',pady=(6,8))
        self.status_label.bind('<Configure>',lambda e:self.status_label.configure(wraplength=max(300,e.width-8)))
        bottom=ttk.Frame(outer,style='Panel.TFrame')
        bottom.grid(row=4,column=0,sticky='ew')
        if len(self.targets)>1:
            ttk.Checkbutton(bottom,text=f'Zastąp filtry także w pozostałych zaznaczonych filmach ({len(self.targets)-1})',
                            variable=self.apply_all,command=self._save_caption).pack(side='left')
        self.save_button=ttk.Button(bottom,text='Zapisz dla filmu',style='Accent.TButton',command=self.save,width=0)
        self.save_button.pack(side='right')
        ttk.Button(bottom,text='Anuluj',command=self.cancel,width=0).pack(side='right',padx=8)

    def _index(self,iid=None):
        iid=self.current if iid is None else iid
        return next((n for n,item in enumerate(self.items) if item['id']==iid),None)

    def _scroll_form(self,event):
        widget=self.window.winfo_containing(event.x_root,event.y_root)
        if widget is not None and (str(widget).startswith(str(self.form)) or widget is self.form_canvas):
            step=-1 if getattr(event,'num',None)==4 else 1 if getattr(event,'num',None)==5 else (-1 if event.delta>0 else 1)
            self.form_canvas.yview_scroll(step*3,'units')
            return 'break'

    def _save_caption(self):
        self.save_button.configure(text=f'Zapisz dla {len(self.targets)} filmów' if self.apply_all.get() else 'Zapisz dla filmu')

    def _selection(self,event=None):
        chosen=self.table.selection()
        iid=chosen[0] if chosen else None
        if iid==self.current:
            return
        if not self.commit_current():
            if self.current and self.table.exists(self.current):
                self.table.selection_set(self.current)
            return
        self._load(iid)

    def _refresh(self,selected=None):
        old=set(self.table.get_children())
        wanted={item['id'] for item in self.items}
        for iid in old-wanted:
            self.table.delete(iid)
        for number,item in enumerate(self.items,1):
            spec=parse_video_filter(item['raw'])
            values=(number,spec['name'],item['raw'])
            if item['id'] in old:
                self.table.item(item['id'],values=values)
                self.table.move(item['id'],'',number-1)
            else:
                self.table.insert('','end',iid=item['id'],values=values)
        if selected in wanted:
            if self.table.selection()!=(selected,):
                self.table.selection_set(selected)
            self.table.see(selected)
        else:
            selected=None
            self.table.selection_remove(self.table.selection())
        self._load(selected)

    def _load(self,iid):
        self.loading=True
        self.form_canvas.yview_moveto(0)
        self.current=iid
        self.dirty=False
        self.fields={}
        for child in self.form.winfo_children():
            child.destroy()
        index=self._index()
        if index is None:
            self.spec=None
            ttk.Label(self.form,text='Dodaj lub zaznacz filtr',style='Section.TLabel').pack(anchor='w',pady=10)
            ttk.Label(self.form,text='Możesz dodać wiele crop, wiele delogo\noraz inne filtry FFmpeg.',style='Muted.TLabel').pack(anchor='w')
            self.raw_var.set('')
            self.loading=False
            self._preview()
            return
        self.spec=parse_video_filter(self.items[index]['raw'])
        kind=self.spec['kind']
        title={'crop':'CROP • kadr obrazu','delogo':'DELOGO • usuwanie logo','other':'Pełna składnia filtra'}[kind]
        ttk.Label(self.form,text=title,style='Section.TLabel').pack(anchor='w',pady=(0,9))
        if kind in ('crop','delogo'):
            ttk.Button(self.form,text='Podgląd filmu — zaznacz obszar myszą…',
                       command=self.open_visual_editor,style='Accent.TButton',width=0).pack(fill='x',pady=(0,12))
            grid=ttk.Frame(self.form,style='Panel.TFrame')
            grid.pack(fill='x')
            grid.columnconfigure(0,weight=1)
            grid.columnconfigure(1,weight=1)
            for n,(key,label) in enumerate([('x','X — od lewej'),('y','Y — od góry'),('w','Szerokość'),('h','Wysokość')]):
                cell=ttk.Frame(grid,style='Panel.TFrame')
                cell.grid(row=n//2,column=n%2,sticky='ew',padx=(0,7),pady=(0,9))
                ttk.Label(cell,text=label,style='Panel.TLabel').pack(anchor='w',pady=(0,3))
                variable=tk.StringVar(value=self.spec['params'][key])
                self.fields[key]=variable
                ttk.Entry(cell,textvariable=variable,width=15).pack(fill='x')
                variable.trace_add('write',self._changed)
            for key,label in ([('keep_aspect','Zachowaj proporcje wyświetlania (keep_aspect)'),('exact','Dokładny crop także dla nieparzystych pozycji (exact)')]
                              if kind=='crop' else [('show','Pokaż obszar delogo (zielona ramka w wyniku)')]):
                variable=tk.BooleanVar(value=str(self.spec['params'].get(key,'0')).lower() in ('1','true','yes','on'))
                self.fields[key]=variable
                ttk.Checkbutton(self.form,text=label,variable=variable).pack(anchor='w',pady=(0,3))
                variable.trace_add('write',self._changed)
            self.extras_var=tk.StringVar(value=':'.join(self.spec['extras']))
            ttk.Label(self.form,text='Pozostałe opcje (np. enable)' if kind=='delogo' else 'Pozostałe opcje filtra',
                      style='Muted.TLabel').pack(anchor='w',pady=(8,3))
            ttk.Entry(self.form,textvariable=self.extras_var).pack(fill='x')
            self.extras_var.trace_add('write',self._changed)
            ttk.Label(self.form,text='Wartości w pikselach lub wyrażenia FFmpeg, np. iw-20.\n'
                      'Opcje z wczytanego pliku pozostają w łańcuchu.',style='Muted.TLabel').pack(anchor='w',pady=(6,8))
        else:
            ttk.Label(self.form,text='Ten zapis zostaje zachowany w całości.\n'
                      'Zmień go przyciskiem „Edytuj ręcznie”.',style='Muted.TLabel').pack(anchor='w',pady=(3,15))
        self.raw_var.set(self.items[index]['raw'])
        ttk.Label(self.form,text='Składnia tego filtra',style='Muted.TLabel').pack(anchor='w',pady=(5,3))
        ttk.Entry(self.form,textvariable=self.raw_var,state='readonly').pack(fill='x')
        actions=ttk.Frame(self.form,style='Panel.TFrame')
        actions.pack(fill='x',pady=(10,0))
        if kind in ('crop','delogo'):
            ttk.Button(actions,text='Zastosuj zmiany filtra',command=self.apply_changes,width=0).pack(side='left')
        ttk.Button(actions,text='Edytuj ręcznie',command=self.raw_dialog,width=0).pack(side='right')
        if kind=='crop':
            ttk.Button(self.form,text='Oblicz crop z obcięcia krawędzi…',command=self.crop_margins,width=0).pack(anchor='w',pady=(9,0))
        self.loading=False
        self._preview()

    def _candidate(self):
        if not self.spec or self.spec['kind']=='other':
            index=self._index()
            return self.items[index]['raw'] if index is not None else ''
        params={key:('1' if variable.get() else '0') if isinstance(variable,tk.BooleanVar) else variable.get()
                for key,variable in self.fields.items()}
        return build_video_filter(self.spec['kind'],params,self.extras_var.get(),self.spec['name'])

    def _changed(self,*args):
        if self.loading:
            return
        self.dirty=True
        try:
            candidate=self._candidate()
            self.raw_var.set(candidate)
            self._preview(candidate)
            self.status.set('Zmiany tego filtra zostaną uwzględnione przy wyborze innego filtra lub zapisie filmu.')
        except (ValueError,tk.TclError) as exc:
            self.status.set('Sprawdź wartości: '+str(exc))

    def _preview(self,candidate=None):
        rows=copy.deepcopy(self.items)
        index=self._index()
        if candidate is not None and index is not None:
            rows[index]['raw']=candidate
        self.preview.configure(state='normal')
        self.preview.delete('1.0','end')
        self.preview.insert('end',join_video_filters(rows) or '(brak filtrów filmu)')
        self.preview.configure(state='disabled')

    def commit_current(self):
        index=self._index()
        if index is None or not self.dirty:
            return True
        try:
            raw=self._candidate()
        except (ValueError,tk.TclError) as exc:
            self.status.set(str(exc))
            messagebox.showerror('Nieprawidłowy filtr',str(exc),parent=self.window)
            return False
        self.items[index]['raw']=raw
        self.table.item(self.current,values=(index+1,self.spec['name'],raw))
        self.dirty=False
        self._preview()
        return True

    def apply_changes(self):
        if self.commit_current():
            self._load(self.current)
            self.status.set('Zmieniono filtr w edytorze. Zapisz listę dla filmu, aby użyć jej przy konwersji.')

    def open_visual_editor(self):
        if not self.spec or self.spec['kind'] not in ('crop','delogo') or not self.commit_current():
            return
        self.app._configure_tools()
        try:
            ffmpeg,ffprobe=executable('ffmpeg'),executable('ffprobe')
            stream=entry_settings(self.app.collect_settings(),self.targets[0])['VIDEO_STREAM']
            require(re.fullmatch(r'0:(v:\d+|\d+)',stream),'Wybierz pojedynczą ścieżkę obrazu w zakładce Obraz.')
            index=self._index()
            return FrameSelector(self,ffmpeg,ffprobe,stream,join_video_filters(self.items[:index]))
        except (ValueError,OSError) as exc:
            messagebox.showerror('Podgląd filmu',str(exc),parent=self.window)

    def start_auto_crop(self):
        if not self.commit_current():return
        try:return AutoCropDialog(self)
        except (ValueError,OSError) as exc:messagebox.showerror('Wykrywanie pasów',str(exc),parent=self.window)

    def add_filter(self,kind):
        if not self.commit_current():
            return
        raw='crop=iw:ih:0:0' if kind=='crop' else 'delogo=x=10:y=10:w=100:h=50:show=0'
        self._insert_raw(raw)

    def _insert_raw(self,raw,replace=False):
        parts=split_filter_chain(raw)
        require(parts,'Wpisz filtr lub łańcuch filtrów.')
        require('\n' not in raw and '\r' not in raw,'Składnię wpisz w jednym wierszu.')
        index=self._index()
        at=len(self.items) if index is None else index if replace else index+1
        new=[{'id':uuid.uuid4().hex,'raw':part} for part in parts]
        if replace and index is not None:
            new[0]['id']=self.current
            self.items[index:index+1]=new
        else:
            self.items[at:at]=new
        self._refresh(new[0]['id'])

    def raw_dialog(self,add=False):
        if add and not self.commit_current():
            return
        if not add and self._index() is None:
            return
        initial=''
        if not add:
            try:
                initial=self._candidate()
            except ValueError:
                initial=self.items[self._index()]['raw']
        win=tk.Toplevel(self.window)
        win.title('Pełna składnia FFmpeg')
        win.geometry('780x280')
        win.minsize(620,260)
        themed(win,background='PANEL')
        win.transient(self.window)
        body=ttk.Frame(win,style='Panel.TFrame',padding=18)
        body.pack(fill='both',expand=True)
        ttk.Label(body,text='Filtr lub łańcuch filtrów FFmpeg',style='Section.TLabel').pack(anchor='w')
        ttk.Label(body,text='Przecinki oddzielają kolejne filtry; cytowane wyrażenia są zachowywane.',style='Muted.TLabel').pack(anchor='w',pady=(8,10))
        value=tk.StringVar(value=initial)
        entry=ttk.Entry(body,textvariable=value)
        entry.pack(fill='x')
        def close():
            win.destroy()
            if self.window.winfo_exists():
                self.window.grab_set()
        def save():
            try:
                self._insert_raw(value.get().strip(),replace=not add)
                close()
            except ValueError as exc:
                messagebox.showerror('Składnia filtra',str(exc),parent=win)
        buttons=ttk.Frame(body,style='Panel.TFrame')
        buttons.pack(fill='x',pady=16)
        ttk.Button(buttons,text='Zastosuj',command=save,style='Accent.TButton',width=0).pack(side='right')
        ttk.Button(buttons,text='Anuluj',command=close,width=0).pack(side='right',padx=8)
        win.protocol('WM_DELETE_WINDOW',close)
        win.grab_set()
        entry.focus_set()
        entry.bind('<Return>',lambda e:save())

    def duplicate_filter(self):
        if self._index() is None or not self.commit_current():
            return
        self._insert_raw(self.items[self._index()]['raw'])

    def remove_filter(self):
        index=self._index()
        if index is None:
            return
        self.items.pop(index)
        self.dirty=False
        self.current=None
        self._refresh(self.items[min(index,len(self.items)-1)]['id'] if self.items else None)

    def move_filter(self,direction):
        if not self.commit_current():
            return
        index=self._index()
        if index is None or not 0<=index+direction<len(self.items):
            return
        selected=self.current
        self.items[index],self.items[index+direction]=self.items[index+direction],self.items[index]
        self._refresh(selected)

    def crop_margins(self):
        if not self.commit_current() or not self.spec or self.spec['kind']!='crop':
            return
        win=tk.Toplevel(self.window)
        win.title('Crop z obcięcia krawędzi')
        win.geometry('510x500')
        themed(win,background='PANEL')
        win.transient(self.window)
        body=ttk.Frame(win,style='Panel.TFrame',padding=18)
        body.pack(fill='both',expand=True)
        ttk.Label(body,text='Wymiary obrazu na tym etapie filtrów',style='Section.TLabel').pack(anchor='w',pady=(0,12))
        grid=ttk.Frame(body,style='Panel.TFrame')
        grid.pack(fill='x')
        grid.columnconfigure(1,weight=1)
        values={}
        for n,(key,label,value) in enumerate([('width','Szerokość',1920),('height','Wysokość',1080),
                                            ('left','Obetnij z lewej',0),('right','Obetnij z prawej',0),
                                            ('top','Obetnij od góry',0),('bottom','Obetnij od dołu',0)]):
            values[key]=tk.StringVar(value=str(value))
            ttk.Label(grid,text=label,style='Panel.TLabel').grid(row=n,column=0,sticky='w',pady=5)
            ttk.Entry(grid,textvariable=values[key],width=16).grid(row=n,column=1,sticky='ew',padx=(15,0),pady=5)
        ttk.Label(body,text='1920 × 1080 to wartości przykładowe.\nUwzględnij wpływ wcześniejszych filtrów na wymiary.',style='Muted.TLabel').pack(anchor='w',pady=12)
        def close():
            win.destroy()
            self.window.grab_set()
        def use():
            try:
                v={key:int(variable.get()) for key,variable in values.items()}
                require(all(x>=0 for x in v.values()),'Wartości nie mogą być ujemne.')
                w=v['width']-v['left']-v['right']
                h=v['height']-v['top']-v['bottom']
                require(w>0 and h>0,'Obcięcie usuwa cały obraz.')
                for key,value in [('w',w),('h',h),('x',v['left']),('y',v['top'])]:
                    self.fields[key].set(str(value))
                close()
            except ValueError as exc:
                messagebox.showerror('Crop',str(exc),parent=win)
        ttk.Button(body,text='Ustaw w wybranym filtrze crop',command=use,style='Accent.TButton',width=0).pack(anchor='e')
        win.protocol('WM_DELETE_WINDOW',close)
        win.grab_set()

    def save(self):
        if not self.commit_current():
            return
        value=join_video_filters(self.items)
        targets=self.targets if self.apply_all.get() else self.targets[:1]
        current_ids={entry['id'] for entry in self.app.entries}
        targets=[entry for entry in targets if entry['id'] in current_ids]
        if not targets:
            messagebox.showerror('Filtry','Nie znaleziono filmu w kolejce.',parent=self.window)
            return
        if any(entry.get('filter','')!=value for entry in targets):
            self.app._checkpoint_queue()
            for entry in targets:
                entry['filter']=value
                entry['status']='waiting'
            self.app._queue_changed()
            self.app._selection_changed()
            self.app._log(f'Zapisano {len(self.items)} filtrów dla {len(targets)} filmów: {value or "brak filtrów"}.','success')
        self.window.destroy()

    def cancel(self):
        self.window.destroy()


def preview_command(command,cancel=None,timeout=25):
    """Proces podglądu pracuje poza Tk; anulowanie nie dotyka silnika konwersji."""
    proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**process_options())
    deadline=None if timeout is None else time.monotonic()+timeout
    try:
        while True:
            if cancel is not None and cancel.is_set():
                raise InterruptedError('Anulowano podgląd.')
            require(deadline is None or time.monotonic()<deadline,'Przekroczono czas odczytu multimediów. Spróbuj ponownie lub sprawdź plik.')
            try:
                out,err=proc.communicate(timeout=.15)
                break
            except subprocess.TimeoutExpired:
                continue
        require(proc.returncode==0,err.decode('utf-8',errors='replace')[-2200:].strip() or 'Nie udało się pobrać klatki.')
        return out,err.decode('utf-8',errors='replace')
    finally:
        stop_process(proc)
        proc.stdout.close()
        proc.stderr.close()


def preview_media_info(ffprobe,path,stream,cancel=None):
    data,_=preview_command([ffprobe,'-v','error','-select_streams',stream.removeprefix('0:'),
                            '-show_entries','format=duration:stream=duration,avg_frame_rate',
                            '-of','json',str(path)],cancel)
    info=json.loads(data)
    require(info.get('streams'),'Nie znaleziono wybranej ścieżki obrazu.')
    video=info['streams'][0]
    def number(value,default):
        try:
            value=float(Fraction(str(value)))
            return value if math.isfinite(value) and value>0 else default
        except (ValueError,ZeroDivisionError):
            return default
    return {'duration':number(video.get('duration'),number(info.get('format',{}).get('duration'),0)),
            'fps':number(video.get('avg_frame_rate'),25)}


def preview_frame(ffmpeg,path,stream,position,prefix='',bounds=(1000,600),cancel=None):
    """Geometria sprzed miniatury pozostaje w pikselach filtra, również po crop/obrocie."""
    width,height=[max(64,min(1600,int(v))) for v in bounds]
    scale=f"scale=w='max(1,trunc(min({width},{height}*dar)))':h='max(1,trunc(min({height},{width}/dar)))'"
    # TS nie musi mieć indeksu klatek kluczowych. Dekodujemy krótki zapas przed
    # żądanym miejscem, a trim wybiera klatkę; czas t dla enable jest zachowany.
    position=max(0,float(position))
    seek=max(0,position-10)
    filters=','.join(filter(None,[f'setpts=PTS+{seek:.6f}/TB',f'trim=start={position:.6f}',prefix,'showinfo@previewgeom',scale,'setsar=1']))
    command=[ffmpeg,'-hide_banner','-nostdin','-loglevel','info','-filter_threads','1',
             '-ss',f'{seek:.6f}','-threads','2','-i',str(path),'-map',stream,
             '-an','-sn','-frames:v','1','-vf',filters,'-f','image2pipe','-vcodec','png','-threads','1','pipe:1']
    png,log=preview_command(command,cancel)
    require(png.startswith(b'\x89PNG\r\n\x1a\n'),'Brak klatki w tym miejscu filmu. Wybierz wcześniejszy czas.')
    geometry=re.search(r'\[showinfo@previewgeom[^\n]*?sar:(\d+)/(\d+)\s+s:(\d+)x(\d+)',log)
    require(geometry,'Nie udało się ustalić rozmiaru obrazu po wcześniejszych filtrach.')
    return {'png':png,'width':int(geometry[3]),'height':int(geometry[4]),
            'sar':(int(geometry[1]),int(geometry[2]))}


def selection_rectangle(kind,start,end,size):
    """Normalizacja zaznaczenia w pikselach: parzysty crop i margines delogo."""
    width,height=size
    minimum=0 if kind=='crop' else 1
    maximum_x=width-minimum
    maximum_y=height-minimum
    require(maximum_x-minimum>=2 and maximum_y-minimum>=2,'Klatka jest zbyt mała do zaznaczenia obszaru.')
    x1,x2=sorted(max(minimum,min(maximum_x,int(round(v)))) for v in (start[0],end[0]))
    y1,y2=sorted(max(minimum,min(maximum_y,int(round(v)))) for v in (start[1],end[1]))
    if kind=='crop':
        maximum_x-=maximum_x%2
        maximum_y-=maximum_y%2
        x1=min(x1-x1%2,maximum_x-2)
        y1=min(y1-y1%2,maximum_y-2)
        x2=max(x1+2,min(maximum_x,x2-x2%2))
        y2=max(y1+2,min(maximum_y,y2-y2%2))
    else:
        x1=min(x1,maximum_x-2)
        y1=min(y1,maximum_y-2)
        x2=max(x1+2,x2)
        y2=max(y1+2,y2)
    return x1,y1,x2-x1,y2-y1


def conservative_crop(rectangles,width,height):
    valid=[(w,h,x,y) for w,h,x,y in rectangles if w>=16 and h>=16 and x>=0 and y>=0
           and x+w<=width and y+h<=height and w*h>=width*height*.20]
    require(valid,'Brak wiarygodnego obszaru obrazu. Spróbuj innego progu czerni albo zaznacz crop ręcznie.')
    # Suma obszarów z próbek: obraz widoczny w którejkolwiek próbce nie jest usuwany.
    left=min(r[2] for r in valid)//2*2;top=min(r[3] for r in valid)//2*2
    right=min(width,max(r[2]+r[0] for r in valid)+1)//2*2
    bottom=min(height,max(r[3]+r[1] for r in valid)+1)//2*2
    return (right-left,bottom-top,left,top)


def detect_black_bars(ffmpeg,ffprobe,path,stream,prefix='',threshold=.08,cancel=None,notify=None):
    require(isinstance(threshold,(int,float)) and .001<=threshold<=.3,'Próg czerni musi wynosić od 0,001 do 0,3.')
    info=preview_media_info(ffprobe,path,stream,cancel)
    duration=info['duration'];require(duration>.2,'Nie udało się odczytać czasu filmu do analizy.')
    positions=[min(max(0,duration-.15),duration*f) for f in (.12,.3,.5,.7,.88)]
    frame=preview_frame(ffmpeg,path,stream,positions[2],prefix,(720,380),cancel)
    width,height=frame['width'],frame['height']
    rectangles=[];warnings=[]
    for index,position in enumerate(positions):
        if cancel is not None and cancel.is_set():raise InterruptedError('Anulowano wykrywanie pasów.')
        if notify:notify(index+1,len(positions),position)
        length=min(2,max(.5,duration*.06),duration-position)
        chain=','.join(filter(None,[f'setpts=PTS+{position:.6f}/TB',prefix,'showinfo@autocropgeom',
              'fps=5',f'cropdetect=limit={threshold:.6f}:round=2:reset=0:skip=0']))
        command=[ffmpeg,'-hide_banner','-nostdin','-loglevel','info','-filter_threads','1',
                 '-ss',f'{position:.6f}','-threads','2','-i',str(path),'-map',stream,
                 '-t',f'{length:.6f}','-an','-sn','-vf',chain,'-f','null',os.devnull]
        try:
            _,log=preview_command(command,cancel,timeout=50)
            dimensions=re.findall(r'\[showinfo@autocropgeom[^\n]*?\bs:(\d+)x(\d+)',log)
            require(all((int(w),int(h))==(width,height) for w,h in dimensions),'Wcześniejsze filtry zmieniają rozmiar w czasie; ustaw crop ręcznie.')
            candidates=[tuple(map(int,m)) for m in re.findall(r'\bcrop=(-?\d+):(-?\d+):(-?\d+):(-?\d+)',log)]
            valid=[r for r in candidates if r[0]>=16 and r[1]>=16 and r[2]>=0 and r[3]>=0
                   and r[2]+r[0]<=width and r[3]+r[1]<=height and r[0]*r[1]>=width*height*.2]
            if valid:rectangles.append(conservative_crop(valid,width,height))
            else:warnings.append(f'Próbka {index+1}: brak wiarygodnego obszaru (np. czarna klatka).')
        except InterruptedError:raise
        except (ValueError,OSError) as exc:warnings.append(f'Próbka {index+1}: {str(exc)[-220:]}')
    require(len(rectangles)>=2,'Za mało poprawnych próbek do propozycji crop. '+(' '.join(warnings))[-550:])
    rect=conservative_crop(rectangles,width,height)
    if len(set(rectangles))>1:warnings.append('Obszar różnił się między próbkami. Propozycja zachowuje cały obraz wykryty we wszystkich poprawnych próbkach.')
    return {'frame':frame,'rect':rect,'samples':len(rectangles),'warnings':warnings}


class AutoCropDialog:
    def __init__(self,editor):
        self.editor=editor;self.app=editor.app;self.closed=False;self.busy=False;self.result=None;self.image=None
        self.events=queue.Queue();self.cancel_event=threading.Event()
        self.index=editor._index();self.item_id=editor.items[self.index]['id'] if self.index is not None else None
        self.replace=self.index is not None and parse_video_filter(editor.items[self.index]['raw'])['kind']=='crop'
        self.prefix=join_video_filters(editor.items[:self.index] if self.replace else editor.items)
        self.path=editor.targets[0]['path']
        settings=entry_settings(self.app.collect_settings(),editor.targets[0])
        self.stream=settings['VIDEO_STREAM'];require(re.fullmatch(r'0:(v:\d+|\d+)',self.stream),'Wybierz pojedynczą ścieżkę obrazu.')
        self.app._configure_tools();self.ffmpeg=executable('ffmpeg');self.ffprobe=executable('ffprobe')
        self.window=tk.Toplevel(editor.window);self.window.title('Wykrywanie czarnych pasów • '+Path(self.path).name)
        self.window.geometry('920x730');self.window.minsize(760,650);self.window.transient(editor.window);themed(self.window,background='PANEL')
        body=ttk.Frame(self.window,style='Panel.TFrame',padding=16);body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=1);body.rowconfigure(2,weight=1)
        ttk.Label(body,text='Automatyczna propozycja crop',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Label(body,text='Analiza pięciu fragmentów filmu. Zielona ramka pokazuje zachowany obraz.\nMożesz poprawić marginesy; zapis nastąpi najpierw w edytorze filtrów.',style='Muted.TLabel').grid(row=1,column=0,sticky='w',pady=(5,10))
        self.canvas=themed(tk.Canvas(body,background=BG,highlightthickness=0),background='BG');self.canvas.grid(row=2,column=0,sticky='nsew')
        self.canvas.bind('<Configure>',lambda e:self.draw())
        fields=ttk.Frame(body,style='Panel.TFrame');fields.grid(row=3,column=0,sticky='ew',pady=10)
        self.values={}
        for index,(key,title) in enumerate([('left','Lewa'),('right','Prawa'),('top','Góra'),('bottom','Dół')]):
            self.values[key]=tk.StringVar(value='0')
            ttk.Label(fields,text=title,style='Panel.TLabel').grid(row=0,column=index*2,sticky='w',padx=(0,5))
            ttk.Entry(fields,textvariable=self.values[key],width=8).grid(row=0,column=index*2+1,sticky='ew',padx=(0,14))
            fields.columnconfigure(index*2+1,weight=1);self.values[key].trace_add('write',lambda *a:self.draw())
        settings_row=ttk.Frame(body,style='Panel.TFrame');settings_row.grid(row=4,column=0,sticky='ew')
        self.threshold=tk.StringVar(value='0.08')
        ttk.Label(settings_row,text='Próg czerni [0,001–0,3]',style='Panel.TLabel').pack(side='left')
        self.threshold_entry=ttk.Entry(settings_row,textvariable=self.threshold,width=8);self.threshold_entry.pack(side='left',padx=8)
        self.scan_button=ttk.Button(settings_row,text='Analizuj ponownie',command=self.start);self.scan_button.pack(side='left')
        self.bar=ttk.Progressbar(body,maximum=5);self.bar.grid(row=5,column=0,sticky='ew',pady=(10,5))
        self.status=tk.StringVar(value='Przygotowanie analizy…')
        label=ttk.Label(body,textvariable=self.status,style='Muted.TLabel',wraplength=870);label.grid(row=6,column=0,sticky='ew',pady=(0,10));label.bind('<Configure>',lambda e:label.configure(wraplength=max(300,e.width-5)))
        buttons=ttk.Frame(body,style='Panel.TFrame');buttons.grid(row=7,column=0,sticky='ew')
        self.apply_button=ttk.Button(buttons,text='Wstaw do edytora filtrów',command=self.apply,style='Accent.TButton');self.apply_button.pack(side='right');self.apply_button.state(['disabled'])
        ttk.Button(buttons,text='Anuluj',command=self.close).pack(side='right',padx=8)
        self.window.protocol('WM_DELETE_WINDOW',self.close);self.window.grab_set();self.poll_after=self.window.after(80,self.poll);self.start()

    def start(self):
        if self.busy:return
        try:
            threshold=float(self.threshold.get().replace(',','.'))
            require(math.isfinite(threshold) and .001<=threshold<=.3,'Próg czerni: wpisz liczbę od 0,001 do 0,3.')
        except ValueError as exc:self.status.set(str(exc));return
        self.busy=True;self.result=None;self.bar['value']=0;self.apply_button.state(['disabled']);self.scan_button.state(['disabled']);self.threshold_entry.state(['disabled'])
        self.status.set('Pobieram podgląd i analizuję fragmenty…')
        def work():
            try:
                result=detect_black_bars(self.ffmpeg,self.ffprobe,self.path,self.stream,self.prefix,threshold,self.cancel_event,
                     lambda n,total,pos:self.events.put(('progress',(n,total,pos))))
                self.events.put(('done',result))
            except InterruptedError:pass
            except Exception as exc:self.events.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def poll(self):
        if self.closed:return
        try:
            while True:
                kind,data=self.events.get_nowait()
                if kind=='progress':
                    self.bar['value']=data[0]-1;self.status.set(f'Analizuję fragment {data[0]} / {data[1]} • {format_remaining(data[2])}')
                else:
                    self.busy=False;self.scan_button.state(['!disabled']);self.threshold_entry.state(['!disabled'])
                    if kind=='error':self.status.set(data);continue
                    self.result=data;self.image=tk.PhotoImage(master=self.window,data=data['frame']['png'])
                    w,h,x,y=data['rect'];frame=data['frame']
                    for key,value in [('left',x),('right',frame['width']-x-w),('top',y),('bottom',frame['height']-y-h)]:self.values[key].set(str(value))
                    self.bar['value']=5;self.apply_button.state(['!disabled'])
                    self.status.set(f"Analiza {data['samples']} fragmentów • crop={w}:{h}:{x}:{y}. "+(' '.join(data['warnings']) if data['warnings'] else 'Sprawdź ramkę i zatwierdź propozycję.'))
                    self.draw()
        except queue.Empty:pass
        self.poll_after=self.window.after(80,self.poll)

    def rectangle(self):
        require(self.result is not None,'Najpierw wykonaj analizę.')
        values={k:int(v.get()) for k,v in self.values.items()}
        require(all(v>=0 for v in values.values()),'Marginesy nie mogą być ujemne.')
        frame=self.result['frame'];x=values['left'];y=values['top'];w=frame['width']-x-values['right'];h=frame['height']-y-values['bottom']
        require(w>=2 and h>=2,'Marginesy usuwają cały obraz.')
        require(all(v%2==0 for v in (x,y,w,h)),'Dla crop wpisz parzyste współrzędne oraz parzyste szerokość i wysokość.')
        return w,h,x,y

    def draw(self):
        if self.closed:return
        self.canvas.delete('all')
        if not self.image:return
        # Podgląd ma maksymalnie 720×380 px; przy małym oknie mieści się bez obcinania.
        iw,ih=self.image.width(),self.image.height();cw,ch=self.canvas.winfo_width(),self.canvas.winfo_height()
        factor=max(1,math.ceil(max(iw/max(1,cw),ih/max(1,ch))))
        self.display_image=self.image.subsample(factor,factor) if factor>1 else self.image
        dw,dh=self.display_image.width(),self.display_image.height();ox=(cw-dw)/2;oy=(ch-dh)/2
        self.canvas.create_image(ox,oy,image=self.display_image,anchor='nw')
        try:w,h,x,y=self.rectangle()
        except ValueError:return
        frame=self.result['frame'];sx=dw/frame['width'];sy=dh/frame['height']
        self.canvas.create_rectangle(ox+x*sx,oy+y*sy,ox+(x+w)*sx,oy+(y+h)*sy,outline=ACCENT,width=3)

    def apply(self):
        if self.busy:return
        try:
            w,h,x,y=self.rectangle();raw=f'crop=w={w}:h={h}:x={x}:y={y}:keep_aspect=0:exact=0'
            editor=self.editor
            if self.replace:
                item=next((item for item in editor.items if item['id']==self.item_id),None)
                require(item is not None,'Lista filtrów zmieniła się. Otwórz analizę ponownie.');item['raw']=raw;iid=item['id']
            else:
                item={'id':uuid.uuid4().hex,'raw':raw};editor.items.append(item);iid=item['id']
            editor.dirty=False;editor._refresh(iid);editor.status.set('Wstawiono propozycję crop. Zapisz edytor filtrów, aby użyć jej przy konwersji.')
            self.close()
        except ValueError as exc:self.status.set(str(exc))

    def close(self):
        if self.closed:return
        self.closed=True;self.cancel_event.set();self.window.after_cancel(self.poll_after);self.window.destroy()
        if self.editor.window.winfo_exists():self.editor.window.grab_set()


class FrameSelector:
    """Zaznaczanie na klatce; dopiero Zastosuj przenosi wartości do edytora."""
    def __init__(self,editor,ffmpeg,ffprobe,stream,prefix):
        self.editor=editor
        self.spec=parse_video_filter(editor.items[editor._index()]['raw'])
        self.kind=self.spec['kind']
        self.path=editor.targets[0]['path']
        self.ffmpeg,self.ffprobe,self.stream,self.prefix=ffmpeg,ffprobe,stream,prefix
        self.closed=False
        self.jobs=queue.Queue()
        self.serial=0
        self.cancel_event=threading.Event()
        self.after_ids={}
        self.metadata=None
        self.source_size=None
        self.image=None
        self.display_image=None
        self.frame_ready=False
        self.frame_effect=False
        self.loading=False
        self.updating=False
        self.drag=None
        self.transform=None
        self.last_bounds=None
        self.value_traces={}
        self.window=tk.Toplevel(editor.window)
        self.window.title(('Crop — wybierz zachowany kadr' if self.kind=='crop' else 'Delogo — zaznacz logo')+' • '+Path(self.path).name)
        w=min(1180,self.window.winfo_screenwidth()-60)
        h=min(900,self.window.winfo_screenheight()-90)
        self.window.geometry(f'{w}x{h}')
        self.window.minsize(min(w,800),min(h,640))
        themed(self.window,background='PANEL')
        self.window.transient(editor.window)
        self.window.protocol('WM_DELETE_WINDOW',self.close)
        self.window.bind('<Escape>',lambda e:self.close())
        self.window.bind('<Destroy>',self._destroyed,add='+')
        self.effect=tk.BooleanVar(value=False)
        self.position=tk.DoubleVar(value=0)
        self.time_text=tk.StringVar(value='00:00:00.000')
        self.time_summary=tk.StringVar(value='Odczytywanie czasu filmu…')
        self.status=tk.StringVar(value='Pobieranie klatki…')
        self.values={k:tk.StringVar(value=self.spec['params'][k]) for k in ('x','y','w','h')}
        self._layout()
        self.window.grab_set()
        self._later('poll',60,self._poll)
        self._later('render',120,self.request_frame)

    def _layout(self):
        body=ttk.Frame(self.window,style='Panel.TFrame',padding=14)
        body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=1)
        body.rowconfigure(2,weight=1)
        ttk.Label(body,text='Zachowaj zaznaczony kadr' if self.kind=='crop' else 'Zaznacz obszar logo do usunięcia',
                  style='Section.TLabel').grid(row=0,column=0,sticky='w')
        hint='Przeciągnij myszą. Wnętrze prostokąta przesuwa obszar, narożniki zmieniają rozmiar.'
        ttk.Label(body,text=hint,style='Muted.TLabel',wraplength=1060).grid(row=1,column=0,sticky='w',pady=(5,10))
        self.canvas=themed(tk.Canvas(body,background=UI_COLORS['PREVIEW_BG'],highlightthickness=1,highlightbackground=BORDER,cursor='crosshair'),background='PREVIEW_BG',highlightbackground='BORDER')
        self.canvas.grid(row=2,column=0,sticky='nsew')
        self.canvas.bind('<Configure>',self._resize)
        self.canvas.bind('<ButtonPress-1>',self._press)
        self.canvas.bind('<B1-Motion>',self._motion)
        self.canvas.bind('<ButtonRelease-1>',self._release)
        timeline=ttk.Frame(body,style='Panel.TFrame')
        timeline.grid(row=3,column=0,sticky='ew',pady=(10,5))
        timeline.columnconfigure(0,weight=1)
        self.slider=ttk.Scale(timeline,from_=0,to=1,variable=self.position,command=self._seek)
        self.slider.grid(row=0,column=0,columnspan=7,sticky='ew',pady=(0,7))
        for n,(label,delta) in enumerate([('−1 s',-1),('−klatka',-1/25),('+klatka',1/25),('+1 s',1)],1):
            ttk.Button(timeline,text=label,width=0,command=lambda d=delta:self.step(d)).grid(row=1,column=n,padx=3)
        ttk.Label(timeline,textvariable=self.time_summary,style='Muted.TLabel').grid(row=1,column=0,sticky='w')
        entry=ttk.Entry(timeline,textvariable=self.time_text,width=15)
        entry.grid(row=1,column=5,padx=(8,4))
        entry.bind('<Return>',lambda e:self.go_time())
        ttk.Button(timeline,text='Pokaż czas',width=0,command=self.go_time).grid(row=1,column=6)
        fields=ttk.Frame(body,style='Panel.TFrame')
        fields.grid(row=4,column=0,sticky='ew',pady=(7,0))
        for key,label in [('x','X'),('y','Y'),('w','Szerokość'),('h','Wysokość')]:
            ttk.Label(fields,text=label,style='Panel.TLabel').pack(side='left',padx=(0,5))
            ttk.Entry(fields,textvariable=self.values[key],width=7).pack(side='left',padx=(0,12))
            self.value_traces[key]=self.values[key].trace_add('write',self._values_changed)
        controls=ttk.Frame(body,style='Panel.TFrame')
        controls.grid(row=5,column=0,sticky='ew',pady=(8,0))
        ttk.Button(controls,text='Nowy obszar',width=0,command=self.clear_rectangle).pack(side='left',padx=(0,14))
        self.effect_button=ttk.Checkbutton(controls,text='Pokaż efekt',variable=self.effect,command=self._effect_changed)
        self.effect_button.pack(side='left')
        note=('Crop rysowany myszą dopasowuje pozycję i wymiary do parzystych pikseli.' if self.kind=='crop'
              else 'Delogo zachowuje 1 piksel marginesu od krawędzi klatki.')
        note_label=ttk.Label(body,text=note+' Podgląd pokazuje ten etap listy, przed dalszymi filtrami i skalowaniem wspólnym.',
                             style='Muted.TLabel',wraplength=1060)
        note_label.grid(row=6,column=0,sticky='ew',pady=(7,0))
        note_label.bind('<Configure>',lambda e:note_label.configure(wraplength=max(300,e.width-5)))
        self.status_label=ttk.Label(body,textvariable=self.status,style='Muted.TLabel',wraplength=1060)
        self.status_label.grid(row=7,column=0,sticky='ew',pady=(8,8))
        self.status_label.bind('<Configure>',lambda e:self.status_label.configure(wraplength=max(300,e.width-5)))
        bottom=ttk.Frame(body,style='Panel.TFrame')
        bottom.grid(row=8,column=0,sticky='ew')
        ttk.Button(bottom,text='Anuluj',width=0,command=self.close).pack(side='right',padx=(8,0))
        self.apply_button=ttk.Button(bottom,text='Zastosuj obszar',width=0,style='Accent.TButton',command=self.accept,state='disabled')
        self.apply_button.pack(side='right')

    def _later(self,name,delay,callback):
        old=self.after_ids.pop(name,None)
        if old:
            self.window.after_cancel(old)
        def run():
            self.after_ids.pop(name,None)
            if not self.closed:
                callback()
        self.after_ids[name]=self.window.after(delay,run)

    @staticmethod
    def time_label(value):
        value=max(0,int(round(value*1000)))
        hours,value=divmod(value,3600000)
        minutes,value=divmod(value,60000)
        secs,millis=divmod(value,1000)
        return f'{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}'

    def _seek(self,value=None):
        self.time_text.set(self.time_label(self.position.get()))
        self._later('render',250,self.request_frame)

    def _set_time(self,value):
        limit=max(0,self.metadata['duration']-1/self.metadata['fps']) if self.metadata else max(0,value)
        self.position.set(max(0,min(limit,value)))
        self._seek()

    def step(self,delta):
        if abs(delta)<.1:
            delta=(1 if delta>0 else -1)/(self.metadata['fps'] if self.metadata else 25)
        self._set_time(self.position.get()+delta)

    def go_time(self):
        try:
            self._set_time(seconds(self.time_text.get().replace(',','.')))
        except ValueError as exc:
            self.status.set(str(exc))

    def _effect_changed(self):
        self.frame_ready=False
        self._later('render',1,self.request_frame)
        self._draw()

    def _resize(self,event=None):
        self._draw()
        bounds=self._bounds()
        if self.last_bounds and bounds!=self.last_bounds:
            self._later('render',400,self.request_frame)

    def _bounds(self):
        return max(64,self.canvas.winfo_width()-24),max(64,self.canvas.winfo_height()-24)

    def _rectangle(self):
        require(self.source_size,'Poczekaj na pobranie klatki.')
        values=[]
        for key in ('x','y','w','h'):
            raw=self.values[key].get().strip()
            require(re.fullmatch(r'\d+',raw), 'Zaznacz obszar myszą albo wpisz całkowite współrzędne w pikselach.')
            values.append(int(raw))
        x,y,w,h=values
        width,height=self.source_size
        margin=1 if self.kind=='delogo' else 0
        require(w>=2 and h>=2 and x>=margin and y>=margin and x+w<=width-margin and y+h<=height-margin,
                'Obszar wychodzi poza klatkę lub jest zbyt mały.'+(' Delogo wymaga 1 piksela marginesu.' if margin else ''))
        return tuple(values)

    def _filter(self):
        rect=self._rectangle()
        params=dict(self.spec['params'])
        params.update({key:str(value) for key,value in zip(('x','y','w','h'),rect)})
        return build_video_filter(self.kind,params,self.spec['extras'],self.spec['name'])

    def request_frame(self):
        if self.closed:
            return
        self.cancel_event.set()
        self.cancel_event=threading.Event()
        cancel=self.cancel_event
        self.serial+=1
        serial=self.serial
        effect=self.effect.get()
        chain=self.prefix
        try:
            if effect:
                chain=','.join(filter(None,[chain,self._filter()]))
        except ValueError as exc:
            self.loading=False
            self.frame_ready=False
            self.apply_button.configure(state='disabled')
            self.status.set(str(exc))
            return
        position=self.position.get()
        bounds=self._bounds()
        self.last_bounds=bounds
        self.loading=True
        self.frame_ready=False
        self.apply_button.configure(state='disabled')
        self.status.set('Pobieranie '+('efektu' if effect else 'klatki')+' • '+self.time_label(position)+'…')
        metadata=self.metadata
        ffmpeg,ffprobe,source,stream,jobs=self.ffmpeg,self.ffprobe,self.path,self.stream,self.jobs
        def work():
            try:
                info=metadata or preview_media_info(ffprobe,source,stream,cancel)
                frame=preview_frame(ffmpeg,source,stream,position,chain,bounds,cancel)
                jobs.put((serial,info,frame,effect,None))
            except Exception as exc:
                jobs.put((serial,None,None,effect,str(exc)))
        threading.Thread(target=work,daemon=True).start()

    def _poll(self):
        try:
            while True:
                serial,info,frame,effect,error=self.jobs.get_nowait()
                if serial!=self.serial:
                    continue
                self.loading=False
                if error:
                    self.frame_ready=False
                    self.apply_button.configure(state='disabled')
                    self.status.set('Nie udało się wyświetlić klatki: '+' '.join(error.split())[-420:])
                    self._draw()
                    continue
                self.metadata=info
                limit=max(0,info['duration']-1/info['fps'])
                self.slider.configure(to=limit or 1,state='normal' if limit else 'disabled')
                self.time_summary.set(self.time_label(self.position.get())+' / '+self.time_label(info['duration']))
                try:
                    self.image=tk.PhotoImage(master=self.window,data=frame['png'])
                except tk.TclError as exc:
                    self.status.set('Nie można otworzyć klatki PNG: '+str(exc))
                    continue
                if not effect:
                    self.source_size=(frame['width'],frame['height'])
                    self.updating=True
                    for key,alias,number in [('w','iw',frame['width']),('h','ih',frame['height'])]:
                        if self.values[key].get().strip()==alias:
                            self.values[key].set(str(number-number%2 if self.kind=='crop' else number))
                    self.updating=False
                self.frame_effect=effect
                self.frame_ready=True
                self.apply_button.configure(state='normal')
                self.status.set(('Efekt filtra — odznacz „Pokaż efekt”, aby zmienić obszar.' if effect else
                                 f'Klatka przed tym filtrem: {frame["width"]} × {frame["height"]} px. Zaznacz lub popraw prostokąt.'))
                self._draw()
        except queue.Empty:
            pass
        self._later('poll',60,self._poll)

    def _values_changed(self,*args):
        if self.updating:
            return
        self._draw()
        if self.effect.get():
            self._later('render',400,self.request_frame)

    def _set_rectangle(self,rect):
        self.updating=True
        for key,value in zip(('x','y','w','h'),rect):
            self.values[key].set(str(value))
        self.updating=False
        self._draw()

    def clear_rectangle(self):
        self._set_rectangle((0,0,0,0))
        if self.effect.get():
            self.effect.set(False)
            self._effect_changed()
        self.status.set('Przeciągnij myszą po obrazie, aby narysować nowy obszar.')

    def _draw(self):
        if self.closed:
            return
        self.canvas.delete('all')
        if self.image is None:
            self.canvas.create_text(self.canvas.winfo_width()/2,self.canvas.winfo_height()/2,
                                    text='Pobieranie klatki filmu…',fill=MUTED)
            return
        divisor=max(1,math.ceil(max(self.image.width()/max(1,self.canvas.winfo_width()-12),
                                    self.image.height()/max(1,self.canvas.winfo_height()-12))))
        self.display_image=self.image if divisor==1 else self.image.subsample(divisor)
        iw,ih=self.display_image.width(),self.display_image.height()
        ox,oy=(self.canvas.winfo_width()-iw)/2,(self.canvas.winfo_height()-ih)/2
        self.canvas.create_image(ox,oy,image=self.display_image,anchor='nw')
        if not self.source_size or self.frame_effect or not self.frame_ready:
            self.transform=None
            return
        sx,sy=iw/self.source_size[0],ih/self.source_size[1]
        self.transform=(ox,oy,sx,sy)
        try:
            x,y,w,h=self._rectangle()
        except ValueError:
            return
        x1,y1,x2,y2=ox+x*sx,oy+y*sy,ox+(x+w)*sx,oy+(y+h)*sy
        color=ACCENT if self.kind=='crop' else UI_COLORS['DELOGO_EDGE']
        if self.kind=='crop':
            for box in [(ox,oy,ox+iw,y1),(ox,y2,ox+iw,oy+ih),(ox,y1,x1,y2),(x2,y1,ox+iw,y2)]:
                self.canvas.create_rectangle(*box,fill='black',stipple='gray50',outline='')
        self.canvas.create_rectangle(x1,y1,x2,y2,outline=color,width=2)
        for cx,cy in [(x1,y1),(x2,y1),(x1,y2),(x2,y2)]:
            self.canvas.create_rectangle(cx-4,cy-4,cx+4,cy+4,fill=color,outline=UI_COLORS['PREVIEW_EDGE'])
        self.canvas.create_text(x1+5,max(oy+3,y1-19),anchor='nw',fill=color,
                                text=f'{self.kind.upper()} {w} × {h}  •  X {x}, Y {y}')

    def _point(self,event):
        ox,oy,sx,sy=self.transform
        return ((event.x-ox)/sx,(event.y-oy)/sy)

    def _press(self,event):
        if not self.transform or not self.frame_ready or self.loading or self.effect.get():
            return
        point=self._point(event)
        if not (0<=point[0]<=self.source_size[0] and 0<=point[1]<=self.source_size[1]):
            return
        try:
            rect=self._rectangle()
        except ValueError:
            rect=None
        self.drag={'mode':'new','start':point,'rect':rect}
        if rect:
            x,y,w,h=rect
            sx,sy=self.transform[2:]
            corners=[((x,y),(x+w,y+h)),((x+w,y),(x,y+h)),((x,y+h),(x+w,y)),((x+w,y+h),(x,y))]
            for corner,opposite in corners:
                if abs(point[0]-corner[0])*sx<=9 and abs(point[1]-corner[1])*sy<=9:
                    self.drag.update(mode='new',start=opposite)
                    return
            if x<=point[0]<=x+w and y<=point[1]<=y+h:
                self.drag['mode']='move'

    def _motion(self,event):
        if not self.drag or not self.transform:
            return
        point=self._point(event)
        start=self.drag['start']
        if self.drag['mode']=='move':
            x,y,w,h=self.drag['rect']
            margin=1 if self.kind=='delogo' else 0
            x=max(margin,min(self.source_size[0]-margin-w,x+round(point[0]-start[0])))
            y=max(margin,min(self.source_size[1]-margin-h,y+round(point[1]-start[1])))
            if self.kind=='crop':
                x-=x%2
                y-=y%2
            rect=(x,y,w,h)
        else:
            try:
                rect=selection_rectangle(self.kind,start,point,self.source_size)
            except ValueError as exc:
                self.status.set(str(exc))
                return
        self._set_rectangle(rect)

    def _release(self,event):
        if self.drag:
            self._motion(event)
            self.drag=None

    def accept(self):
        try:
            require(self.frame_ready and not self.loading,'Poczekaj na pobranie klatki.')
            self._filter()
            rect=self._rectangle()
        except ValueError as exc:
            self.status.set(str(exc))
            return
        for key,value in zip(('x','y','w','h'),rect):
            self.editor.fields[key].set(str(value))
        self.editor.apply_changes()
        self.editor.status.set('Przeniesiono zaznaczenie z podglądu. Zapisz listę filtrów dla filmu.')
        self.close()

    def _destroyed(self,event):
        if event.widget is self.window:
            self._cleanup()

    def _cleanup(self):
        if self.closed:
            return
        self.closed=True
        self.cancel_event.set()
        for after_id in self.after_ids.values():
            try:
                self.window.after_cancel(after_id)
            except tk.TclError:
                pass
        self.after_ids.clear()
        for key,trace_id in self.value_traces.items():
            try:
                self.values[key].trace_remove('write',trace_id)
            except tk.TclError:
                pass
        self.value_traces.clear()
        self.image=None
        self.display_image=None

    def close(self):
        self._cleanup()
        self.window.destroy()
        if self.editor.window.winfo_exists():
            self.editor.window.grab_set()


def packaged_tracks_test(paths,folder,report):
    folder=Path(folder)/'audio_napisy';folder.mkdir()
    pl=folder/'Polskie.srt';pl.write_text('1\n00:00:00,400 --> 00:00:01,600\nZażółć gęślą jaźń.\n',encoding='utf-8')
    en=folder/'English.ass';en.write_text('''[Script Info]
ScriptType: v4.00+
PlayResX: 320
PlayResY: 180
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Arial,22,&H00FFFFFF,&H000000FF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,1,0,2,10,10,10,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
Dialogue: 0,0:00:00.50,0:00:01.60,Default,,0,0,0,,English ASS subtitle.
''',encoding='utf-8')
    source=folder/'Film ą {test}.mkv'
    command=[paths['ffmpeg'],'-hide_banner','-loglevel','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=25',
        '-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-f','lavfi','-i','sine=frequency=880:sample_rate=48000',
        '-i',str(pl),'-i',str(en),'-t','2','-map','0:v','-map','1:a','-map','2:a','-map','3:s','-map','4:s',
        '-c:v','libx264','-threads','2','-preset','ultrafast','-c:a','aac','-b:a','64k','-c:s','copy',
        '-metadata:s:a:0','language=pol','-metadata:s:a:0','title=Polski lektor',
        '-metadata:s:a:1','language=eng','-metadata:s:a:1','title=English',
        '-metadata:s:s:0','language=pol','-metadata:s:s:1','language=eng',str(source)]
    generated=subprocess.run(command,capture_output=True,timeout=45,**process_options())
    require(generated.returncode==0,generated.stderr.decode('utf-8',errors='replace'))
    info=media_tracks(paths['ffprobe'],source)
    audio=[t for t in info['tracks'] if t['kind']=='audio'];subs=[t for t in info['tracks'] if t['kind']=='subtitle']
    require(len(audio)==2 and len(subs)==2,'Nie utworzono przykładowych ścieżek MKV.')
    spec={'audio_mode':'selected','audio':[track_rule(t) for t in audio],
          'subtitles_mode':'selected','subtitles':[track_rule(t) for t in subs],
          'audio_default':track_rule(audio[1]),'subtitle_default':track_rule(subs[0])}
    settings=copy.deepcopy(DEFAULTS)
    settings.update(OUTPUT_DIR=str(folder/'out'),TEMP_DIR=str(folder/'temp'),TARGET_SIZE_MB=.15,
        PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',THREADS=2,VIDEO_FILTER='scale=160:-2',
        AUDIO_MIX_FILTER='',AUDIO_NORMALIZE_FILTER='',NORMALIZE=0,AUDIO_BITRATE='64k',
        FFMPEG_PATH=paths['ffmpeg'],FFPROBE_PATH=paths['ffprobe'],TEST_MODE=0,TRACKS_JSON=encode_track_spec(spec))
    profile=normalise_profile({'name':'Dwa języki i napisy','settings':settings})
    require(profile['settings']['TRACKS_JSON']==settings['TRACKS_JSON'],'Profil nie zachował wyboru ścieżek.')
    config=folder/'zadanie.json'
    atomic_json(config,{'settings':settings,'entries':[{'path':str(source),'filter':''}],'cancel_path':str(folder/'stop')})
    result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=90,**process_options())
    events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
    failures=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
    require(result.returncode==0,'Test audio / napisów: '+('; '.join(failures) or str(result.returncode)))
    completed=next((e for e in events if e['type']=='item_end' and e['status']=='done'),None)
    require(completed,'Brak wyniku testu audio / napisów.')
    output=media_tracks(paths['ffprobe'],completed['output'])
    out_audio=[t for t in output['tracks'] if t['kind']=='audio'];out_subs=[t for t in output['tracks'] if t['kind']=='subtitle']
    require([t['language'] for t in out_audio]==['pol','eng'],'Nie zachowano obu języków audio.')
    require([t['codec_name'] for t in out_subs]==['mov_text','mov_text'],'Nie zachowano napisów w MP4.')
    require([t.get('disposition',{}).get('default',0) for t in out_audio]==[0,1],'Nie zachowano domyślnego języka audio.')
    report['checks'].append('Wiele ścieżek audio i napisów; języki, profil i ścieżka domyślna')
    # Wybrana jedna ścieżka audio i SRT mają być wewnątrz wynikowego MKV,
    # również w drugim przebiegu; pozostałe ścieżki muszą zostać pominięte.
    mkv_spec=dict(spec,audio=[track_rule(audio[1])],subtitles=[track_rule(subs[0])])
    mkv_settings=dict(settings,OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='',
                      OUTPUT_DIR=str(folder/'MKV'),TRACKS_JSON=encode_track_spec(mkv_spec))
    mkv_config=folder/'mkv_zadanie.json'
    atomic_json(mkv_config,{'settings':mkv_settings,'entries':[{'path':str(source),'filter':''}],
                           'cancel_path':str(folder/'mkv_stop')})
    result=subprocess.run(worker_command(mkv_config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,timeout=90,**process_options())
    mkv_events=[json.loads(line) for line in mkv_config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
    completed=next((e for e in mkv_events if e['type']=='item_end' and e.get('status')=='done'),None)
    require(result.returncode==0 and completed is not None,'Nie zapisano testowego MKV z wybranymi ścieżkami.')
    mkv_tracks=media_tracks(paths['ffprobe'],completed['output'])['tracks']
    require([(t['kind'],t['language']) for t in mkv_tracks]==[('audio','eng'),('subtitle','pol')],
            'MKV nie zawiera dokładnie wybranych ścieżek audio i napisów.')
    require(mkv_tracks[1]['codec_name']=='subrip','SRT nie zostały zachowane wewnątrz MKV.')
    report['checks'].append('MKV: tylko wybrane audio i SRT wewnątrz pliku, dwa przebiegi')
    before=source.read_bytes()
    exported=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[t['index'] for t in subs],folder/'SRT')
    require(len(exported['written'])==2 and not exported['errors'],'Nie zapisano obu plików SRT: '+str(exported['errors']))
    texts=[Path(p).read_text(encoding='utf-8-sig') for p in exported['written']]
    require('Zażółć gęślą jaźń.' in texts[0] and 'English ASS subtitle.' in texts[1],'Nieprawidłowa treść / kodowanie SRT.')
    require(source.read_bytes()==before,'Eksport zmienił źródłowy MKV.')
    repeated=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[subs[0]['index']],folder/'SRT')
    require(not repeated['written'] and len(repeated['skipped'])==1,'Eksport nadpisał istniejący SRT bez zgody.')
    report['checks'].append('Eksport SRT i ASS z MKV do osobnych SRT UTF-8, ochrona istniejących plików')
    external_path=folder/'Zewnętrzne polskie żółć.srt'
    external_text='1\n00:00:00,600 --> 00:00:01,400\nZewnętrzne SRT: Zażółć gęślą jaźń.\n'
    external_path.write_bytes(external_text.encode('cp1250'))
    original=external_path.read_bytes()
    external=dict(external_srt_item(external_path),language='pol',title='Polskie z pliku',default=True)
    external_spec=normalise_track_spec({'audio_mode':'selected','audio':[track_rule(audio[0])],
                                      'subtitles_mode':'none'})
    for name,sample in [('pelny',False),('probka',True)]:
        current=dict(settings,OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='',OUTPUT_DIR=str(folder/('SRT_'+name)),TARGET_SIZE_MB=0 if sample else .15,
                     TEST_MODE=int(sample),TEST_START='00:00:00.500',TEST_DURATION='00:00:01')
        entry={'path':str(source),'filter':'','tracks':external_spec,'external_subtitles':[external]}
        config=folder/('zewnetrzne_'+name+'.json')
        atomic_json(config,{'settings':current,'entries':[entry],'cancel_path':str(folder/'stop_srt')})
        result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,timeout=90,**process_options())
        events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
        completed=next((e for e in events if e['type']=='item_end' and e.get('status')=='done'),None)
        require(result.returncode==0 and completed is not None,'Nie utworzono MKV z zewnętrznym SRT: '+name)
        output=Path(completed['output']);require(output.suffix=='.mkv','Nie zachowano wybranego wyniku MKV dla zewnętrznego SRT.')
        captions=[t for t in media_tracks(paths['ffprobe'],output)['tracks'] if t['kind']=='subtitle']
        require(len(captions)==1 and captions[0]['language']=='pol' and captions[0]['codec_name']=='subrip',
                'Nieprawidłowa zewnętrzna ścieżka SRT wewnątrz MKV.')
        data,_=preview_command([paths['ffmpeg'],'-v','error','-i',str(output),'-map','0:s:0','-f','srt','-'],None)
        text=data.decode('utf-8');cues=parse_srt_cues(text)
        require('Zażółć gęślą jaźń.' in text,'Utracono polskie znaki z zewnętrznego SRT Windows-1250.')
        require(abs(cues[0][0]-(.1 if sample else .6))<.06,'Zewnętrzne SRT ma nieprawidłowy czas względem filmu.')
    require(external_path.read_bytes()==original,'Zmodyfikowano źródłowy plik SRT.')
    report['checks'].append('Zewnętrzne SRT Windows-1250 wewnątrz MKV: dwa przebiegi, CRF, próbka i czasy')


def make_teletext_test_fixture(ffmpeg,folder,extra_audio=False,teletext_languages=None):
    """Mała syntetyczna próbka DVB: dwie strony i jawne znaczniki czasu."""
    HAM=(0x15,0x02,0x49,0x5e,0x64,0x73,0x38,0x2f,0xd0,0xc7,0x8c,0x9b,0xa1,0xb6,0xfd,0xea)
    def rev(value):return int(f'{value:08b}'[::-1],2)
    def parity(value):return value|0x80 if bin(value).count('1')%2==0 else value
    def ham16(value):return bytes((HAM[value&15],HAM[(value>>4)&15]))
    def line(page,row,text='',subtitle=False):
        magazine=page//100;address=ham16(magazine|(row<<3))
        if row==0:
            number=(page//10%10)*16+page%10
            data=ham16(number)+bytes((HAM[0],HAM[8]))+ham16(0x80 if subtitle else 0)+ham16(1)+b' '*32
        else:data=bytes(parity(v) for v in text.encode('ascii').ljust(40,b' ')[:40])
        raw=address+data;assert len(raw)==42
        return bytes((0x02,0x2c,0x27,0xe4))+bytes(rev(v) for v in raw)
    def pts(value):
        return bytes((0x21|((value>>29)&14),(value>>22)&255,1|((value>>14)&254),(value>>7)&255,1|((value<<1)&254)))
    def caption_packet(page,text,stamp,counter):
        other=778 if page==777 else 777
        data=b'\x10'+line(page,0)+line(page,20,text)+line(other,0)
        pes=b'\x00\x00\x01\xbd'+(178).to_bytes(2,'big')+bytes((0x84,0x80,36))+pts(stamp)+b'\xff'*31+data
        assert len(pes)==184
        return bytes((0x47,0x41,0x55,0x10|counter%16))+pes
    def crc32mpeg(data):
        crc=0xffffffff
        for byte in data:
            crc^=byte<<24
            for _ in range(8):crc=((crc<<1)^0x04c11db7 if crc&0x80000000 else crc<<1)&0xffffffff
        return crc.to_bytes(4,'big')
    def add_teletext(base,target):
        data=Path(base).read_bytes();packets=[data[i:i+188] for i in range(0,len(data),188)]
        # FFmpeg's generated PMT PID is 0x1000, video PID 0x100.
        events=[(.5,777,'Test: $ @ [ \\ ] ^ _ ` { | } ~'),
                (1.4,778,'WIADOMOSCI I POGODA'),(1.5,777,'Drugi polski napis.'),
                (2.6,777,'Koniec napisow.'),(3.4,777,''),(3.7,778,'KONIEC TELETEKSTU')]
        # Keep rows inside the 40-character teletext limit.
        start=None
        for packet in packets:
            pid=((packet[1]&31)<<8)|packet[2]
            if pid==256 and packet[1]&64:
                pos=4+(1+packet[4] if packet[3]&0x20 else 0);p=packet[pos:]
                if p[:3]==b'\x00\x00\x01' and p[7]&128:
                    t=p[9:14];start=((t[0]>>1)&7)<<30|t[1]<<22|((t[2]>>1)&127)<<15|t[3]<<7|(t[4]>>1);break
        assert start is not None
        output=[];event=0;cc=0
        for packet in packets:
            pid=((packet[1]&31)<<8)|packet[2]
            if pid==4096 and packet[1]&64:
                pos=4+(1+packet[4] if packet[3]&0x20 else 0);offset=pos+1+packet[pos]
                length=3+((packet[offset+1]&15)<<8|packet[offset+2]);section=bytearray(packet[offset:offset+length-4])
                descriptor=b''.join(language.encode('ascii')+bytes(((2<<3)|(page//100%8),(page//10%10)*16+page%10))
                    for language,page in (teletext_languages or [('pol',777)]))
                section+=b'\x06\xe1\x55'+bytes((0xf0,len(descriptor)+2,0x56,len(descriptor)))+descriptor
                new_length=len(section)+4-3;section[1]=0xb0|(new_length>>8);section[2]=new_length&255
                section+=crc32mpeg(section);packet=packet[:offset]+section+b'\xff'*(188-offset-len(section))
            output.append(packet)
            if pid==256 and packet[3]&0x20 and packet[4]>=7 and packet[5]&0x10:
                t=packet[6:12];pcr=t[0]<<25|t[1]<<17|t[2]<<9|t[3]<<1|t[4]>>7
                while event<len(events) and pcr>=start+round((events[event][0]-.04)*90000):
                    time,page,text=events[event];output.append(caption_packet(page,text,start+round(time*90000),cc));event+=1;cc+=1
        while event<len(events):
            time,page,text=events[event];output.append(caption_packet(page,text,start+round(time*90000),cc));event+=1;cc+=1
        Path(target).write_bytes(b''.join(output))
    
    base=folder/'baza.ts';target=folder/'Teletekst ą {777}.ts'
    command=[ffmpeg,'-v','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=25',
        '-f','lavfi','-i','sine=frequency=440:sample_rate=48000','-t','4',
        '-c:v','libx264','-threads','2','-preset','ultrafast','-g','10','-c:a','mp2','-b:a','128k','-f','mpegts',str(base)]
    if extra_audio:
        command[-1:-1]=['-map','0:v:0','-map','1:a:0','-map','1:a:0','-metadata:s:a:0','language=pol','-metadata:s:a:1','language=eng']
    result=subprocess.run(command,capture_output=True,timeout=45,**process_options())
    require(result.returncode==0,result.stderr.decode('utf-8',errors='replace'))
    add_teletext(base,target)
    return target


def packaged_teletext_test(paths,folder,report):
    folder=Path(folder)/'teletekst';folder.mkdir()
    source=make_teletext_test_fixture(paths['ffmpeg'],folder);before=source.read_bytes()
    info=media_tracks(paths['ffprobe'],source)
    track=next(t for t in info['tracks'] if t['codec_name']=='dvb_teletext')
    check_teletext_decoder(paths['ffmpeg'])
    result=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[track['index']],folder/'SRT')
    require(len(result['written'])==1 and not result['errors'],'Eksport teletekstu: '+str(result['errors']))
    exported=Path(result['written'][0]);text=exported.read_text(encoding='utf-8');cues=parse_srt_cues(text)
    require('ń ą Ż Ś Ł ć ó ę ż ś ł ź' in text and 'POGODA' not in text,'Zły tekst polskiej strony 777.')
    require(len(cues)==3 and abs(cues[0][0]-.51)<.06,'Utracono czasy strony 777 względem filmu.')
    repeated=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[track['index']],folder/'SRT')
    require(len(repeated['skipped'])==1 and not repeated['written'],'Nadpisano istniejący SRT z teletekstu.')
    report['checks'].append('TS: libzvbi, strona 777, polskie znaki UTF-8 i czasy względem filmu')
    options=dict(TELETEXT_DEFAULTS,page='778')
    second=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[track['index']],folder/'Inna',teletext_options=options)
    require(len(second['written'])==1 and 'POGODA' in Path(second['written'][0]).read_text(encoding='utf-8'),
            'Nie działa wybór innej strony teletekstu.')
    empty=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[track['index']],folder/'Pusta',
                               teletext_options=dict(options,page='888'))
    require(empty['errors'] and not empty['written'] and not list((folder/'Pusta').glob('*.srt')),
            'Pusta strona teletekstu została opublikowana jako SRT.')
    report['checks'].append('TS: inne strony, pusta strona i ochrona istniejącego SRT')
    damaged='1\n00:00:00,510 --> 00:00:01,510\nMusisz bardziej uwa¼a↑. ¾adny. test@tvp.pl\n\n2\n00:00:03,000 --> 00:00:04,000\nSTRONA 777\nNAPISY DLA NIESŁYSZĄCYCH\nINFORMACJA O AUDYCJACH (N)\n'
    cleaned,stats=clean_teletext_srt(damaged)
    require('uważać' in cleaned and 'ładny' in cleaned and 'test@tvp.pl' in cleaned
            and stats['removed_info']==1 and parse_srt_cues(cleaned)[0][0]==.51,'Błąd korekty teletekstu.')
    unchanged,_=clean_teletext_srt(damaged,dict(TELETEXT_DEFAULTS,polish_fix=False,remove_info=False))
    require('¼' in unchanged and 'STRONA 777' in unchanged,'Nie można wyłączyć korekty teletekstu.')
    report['checks'].append('Teletekst: przełączniki korekty polskich znaków i plansz 777')
    spec=normalise_track_spec({'audio_mode':'all','subtitles_mode':'selected','subtitles':[track_rule(track)],
                              'teletext':dict(TELETEXT_DEFAULTS,charset='pol')})
    settings=dict(DEFAULTS,OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='',
        OUTPUT_DIR=str(folder/'out'),TEMP_DIR=str(folder/'temp'),TARGET_SIZE_MB=.25,
        VIDEO_FILTER='scale=160:-2',PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',THREADS=2,
        AUDIO_MIX_FILTER='',AUDIO_NORMALIZE_FILTER='',NORMALIZE=0,AUDIO_BITRATE='64k',
        FFMPEG_PATH=paths['ffmpeg'],FFPROBE_PATH=paths['ffprobe'],TEST_MODE=0,TRACKS_JSON=encode_track_spec(spec))
    profile=normalise_profile({'name':'Polski teletekst','settings':settings})
    require(normalise_track_spec(profile['settings']['TRACKS_JSON'])['teletext']==spec['teletext'],
            'Profil nie zachował ustawień teletekstu.')
    external_path=folder/'Dodatkowe.srt';external_path.write_text('1\n00:00:00,700 --> 00:00:01,200\nDodatkowe napisy.\n',encoding='utf-8')
    external=dict(external_srt_item(external_path),language='eng',title='Z pliku')
    for label,sample in [('pelny',False),('probka',True)]:
        current=dict(settings,OUTPUT_DIR=str(folder/label),TEST_MODE=int(sample),
                     TARGET_SIZE_MB=0 if sample else .25,TEST_START='00:00:00.250',TEST_DURATION='00:00:01')
        entry={'path':str(source),'filter':'','tracks':spec,'external_subtitles':[external]}
        config=folder/(label+'.json');atomic_json(config,{'settings':current,'entries':[entry],'cancel_path':str(folder/'stop')})
        result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,timeout=90,**process_options())
        events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
        done=next((e for e in events if e['type']=='item_end' and e.get('status')=='done'),None)
        errors=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
        require(result.returncode==0 and done,'Konwersja teletekstu '+label+': '+str(errors))
        tracks=[t for t in media_tracks(paths['ffprobe'],done['output'])['tracks'] if t['kind']=='subtitle']
        require([t['codec_name'] for t in tracks]==['subrip','subrip'] and [t['language'] for t in tracks]==['pol','eng'],
                'Pomylono teletekst i zewnętrzny SRT w MKV.')
        raw,_=preview_command([paths['ffmpeg'],'-v','error','-i',done['output'],'-map','0:s:0','-f','srt','-'])
        actual=raw.decode('utf-8');require('ń ą Ż Ś Ł ć ó ę ż ś ł ź' in actual,'Zgubiono polskie znaki w MKV.')
        require(abs(parse_srt_cues(actual)[0][0]-(.26 if sample else .51))<.06,'Zły czas teletekstu w MKV / próbce.')
    require(source.read_bytes()==before,'Zmodyfikowano źródłowy TS.')
    require(not list(folder.rglob('*.raw.srt')),'Pozostał roboczy plik teletekstu.')
    report['checks'].append('MKV: teletekst i zewnętrzny SRT razem, dwa przebiegi, CRF, próbka, profile')


def packaged_ts_repair_test(paths,folder,report):
    folder=Path(folder)/'kontrola_TS';folder.mkdir()
    source=make_teletext_test_fixture(paths['ffmpeg'],folder,extra_audio=True);before=source.read_bytes()
    scan=scan_ts(paths['ffprobe'],source)
    require(scan['scan']['completed'] and scan['scan']['frames']==100 and scan['scan']['audio_frames']>200,
            'Nie wykonano pełnego skanu obrazu i obu ścieżek audio TS.')
    require(not any(c['enabled'] for c in scan['cuts']),'Skan sam zaznaczył wycięcia.')
    report['checks'].append('Kontrola TS: pełne dekodowanie obrazu i wielu ścieżek audio, raport bez automatycznego wycinania')
    packets=[before[i:i+188] for i in range(0,len(before),188)];bad=folder/'Uszkodzony.ts'
    bad.write_bytes(b''.join(p for i,p in enumerate(packets) if not
        (len(packets)//3<i<len(packets)//3+80 and ((p[1]&31)<<8|p[2])==256 and not p[1]&64)))
    broken=scan_ts(paths['ffprobe'],bad)
    require(broken['cuts'] and (broken['scan']['decode_errors'] or broken['scan']['corrupt_packets']),
            'Skan nie wykrył celowo usuniętych pakietów TS.')
    cancel=threading.Event();cancel.set()
    try:scan_ts(paths['ffprobe'],source,cancel=cancel)
    except InterruptedError:pass
    else:raise ValueError('Kontrola TS nie reaguje na anulowanie.')
    report['checks'].append('Kontrola TS: wykrycie uszkodzonych pakietów, propozycje odznaczone i anulowanie')
    repair=normalise_ts_repair(dict(enabled=True,mode='cut',source=ts_signature(source),cuts=[
        dict(start=.8,end=1.2,enabled=True),dict(start=2.8,end=3.2,enabled=True)]))
    info=media_tracks(paths['ffprobe'],source);track=next(t for t in info['tracks'] if t['codec_name']=='dvb_teletext')
    exported=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[track['index']],folder/'SRT',repair=repair)
    require(len(exported['written'])==1 and exported['review'] and not exported['errors'],'Nie zapisano SRT po wycięciach bez konwersji filmu.')
    text=Path(exported['written'][0]).read_text(encoding='utf-8');cues=parse_srt_cues(text)
    require('ń ą Ż Ś Ł ć ó ę ż ś ł ź' in text and len(cues)>=3,'Utracono polskie napisy po wycięciach.')
    require(abs(cues[0][0]-.51)<.06 and abs(cues[0][1]-.8)<.06 and abs(cues[1][0]-.8)<.06,
            'Nieprawidłowe konkretne czasy SRT przecinającego wycięcie.')
    require(not list(folder.glob('*.mkv')) and not list(folder.glob('*.mp4')),'Eksport samych napisów uruchomił zapis filmu.')
    sample='1\n00:00:00,100 --> 00:00:00,200\n<font face="Arial" color="#ff0000"><i>Żółć</i></font><br>{\\an8}A &amp; B\n\n2\n00:00:00,850 --> 00:00:01,150\nUsuwany dialog\n\n3\n00:00:01,500 --> 00:00:01,700\nPóźniej\n'
    cleaned,stats=remap_srt(sample,[(.8,1.2)],plain=True)
    actual=parse_srt_cues(cleaned)
    require(len(actual)==2 and actual[0][2]=='Żółć\nA & B' and abs(actual[1][0]-1.1)<.00001 and stats['removed']==1,
            'Nie działa usuwanie HTML/ASS, całego wyciętego dialogu lub przesunięcie późniejszych napisów.')
    require(plain_subtitle_text('2 < 3 oraz {tekst}')=='2 < 3 oraz {tekst}','Czyszczenie usuwa zwykły tekst.')
    report['checks'].append('Samodzielny eksport SRT UTF-8: wycięcia, uwagi do tekstu, usunięte dialogi i czyszczenie HTML / ASS')
    external=folder/'Zewnętrzne.srt';external.write_text('1\n00:00:00,200 --> 00:00:00,600\nPrzed\n\n2\n00:00:00,850 --> 00:00:01,150\nUsuwany\n\n3\n00:00:03,300 --> 00:00:03,800\nPo\n',encoding='utf-8')
    item=dict(external_srt_item(external),language='eng')
    settings=dict(DEFAULTS,OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='',TEMP_DIR=str(folder/'tmp'),
        PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',THREADS=2,VIDEO_FILTER='scale=160:-2',
        AUDIO_MIX_FILTER='',AUDIO_NORMALIZE_FILTER='',NORMALIZE=0,AUDIO_BITRATE='64k',
        FFMPEG_PATH=paths['ffmpeg'],FFPROBE_PATH=paths['ffprobe'],TEST_MODE=0,
        TRACKS_JSON=encode_track_spec({'audio_mode':'all','subtitles_mode':'all_text'}))
    old=ts_signature(source);changed=dict(repair,source=dict(old,size=old['size']+1))
    try:validate_ts_source(source,changed)
    except ValueError:pass
    else:raise ValueError('Nie zablokowano wycięć po zmianie źródła.')
    profile=normalise_profile({'name':'Parametry','settings':dict(settings,TS_REPAIR_JSON=json.dumps(repair))})
    require('TS_REPAIR_JSON' not in profile['settings'],'Wycięcia filmu przedostały się do wspólnego profilu.')
    for label,sample_mode in [('pelny',False),('probka',True)]:
        current=dict(settings,OUTPUT_DIR=str(folder/label),TARGET_SIZE_MB=0 if sample_mode else .35,
                     TEST_MODE=int(sample_mode),TEST_START='00:00:00.500',TEST_DURATION='00:00:02')
        config=folder/(label+'.json');entry={'path':str(source),'filter':'','ts_repair':repair,'external_subtitles':[item]}
        atomic_json(config,{'settings':current,'entries':[entry],'cancel_path':str(folder/'stop')})
        result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,timeout=90,**process_options())
        events=[json.loads(l) for l in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
        errors=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
        done=next((e for e in events if e['type']=='item_end' and e.get('status')=='done'),None)
        require(result.returncode==0 and done,'Wycinanie TS '+label+': '+str(errors))
        output=done['output'];tracks=media_tracks(paths['ffprobe'],output)['tracks']
        require(len([t for t in tracks if t['kind']=='audio'])==2 and len([t for t in tracks if t['kind']=='subtitle'])==2,
                'Po wycięciach brakuje wybranych ścieżek MKV.')
        vd=probe_duration(paths['ffprobe'],output,'0:v:0','video')
        require(abs(vd-(1.6 if sample_mode else 3.2))<.1,'Nieprawidłowa długość filmu / próbki po wycięciach TS.')
        raw,_=preview_command([paths['ffmpeg'],'-v','error','-i',output,'-map','0:s:1','-f','srt','-'])
        final=parse_srt_cues(raw.decode('utf-8'))
        require('Usuwany' not in raw.decode('utf-8'),'Pozostał dialog z całkowicie wyciętego fragmentu.')
        require(abs(final[0][0]-(0 if sample_mode else .2))<.06,'Nieprawidłowy czas napisów po wycięciach / w próbce.')
        if not sample_mode:require(abs(final[-1][0]-2.5)<.06,'Późniejsze napisy nie zostały przesunięte o sumę wycięć.')
    repair_bad=normalise_ts_repair(dict(broken,enabled=True,mode='cut',cuts=[dict(c,enabled=True) for c in broken['cuts']]))
    config=folder/'uszkodzony_zadanie.json';current=dict(settings,OUTPUT_DIR=str(folder/'naprawiony'),TARGET_SIZE_MB=0)
    atomic_json(config,{'settings':current,'entries':[{'path':str(bad),'filter':'','ts_repair':repair_bad}],
                       'cancel_path':str(folder/'stop_bad')})
    result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                          stderr=subprocess.DEVNULL,timeout=90,**process_options())
    events=[json.loads(l) for l in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
    done=next((e for e in events if e['type']=='item_end' and e.get('status')=='done'),None)
    errors=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
    require(result.returncode==0 and done,'Nie wykonano naprawy celowo uszkodzonego TS: '+str(errors))
    decoded=subprocess.run([paths['ffmpeg'],'-v','error','-nostdin','-i',done['output'],'-map','0:v:0','-map','0:a?',
                            '-f','null','-'],capture_output=True,timeout=30,**process_options())
    require(decoded.returncode==0 and not decoded.stderr.strip(),'Naprawiony wynik nie przechodzi ponownego dekodowania.')
    report['checks'].append('Uszkodzony TS: konwersja zatwierdzonych wycięć i ponowne dekodowanie gotowego obrazu / audio bez błędów')
    require(source.read_bytes()==before,'Zmodyfikowano źródłowy TS.')
    report['checks'].append('Wycięcia TS: wspólna oś obrazu, dwóch audio i dwóch napisów; 2-pass, CRF, próbka i ochrona źródła')


def packaged_self_test(report_path):
    """Test gotowego EXE bez otwierania głównego okna i bez zmiany ustawień użytkownika."""
    report={'ok':False,'version':APP_VERSION,'frozen':bool(getattr(sys,'frozen',False)),'checks':[]}
    try:
        import tkinter as test_tk
        root=test_tk.Tk()
        root.withdraw()
        try:
            image=test_tk.PhotoImage(master=root,data=UI_ASSETS['app_logo'])
            require(image.width()==48,'Nieprawidłowa ikona programu.')
            report['checks'].append('Python, Tcl/Tk i osadzone ikony')
            from tkinterdnd2 import DND_FILES
            dnd_version=enable_file_drop(root)
            target=test_tk.Frame(root)
            target.drop_target_register(DND_FILES)
            report['checks'].append('Natywne przeciąganie plików — TkDnD '+dnd_version)
        finally:root.destroy()
        paths={name:executable(name) for name in ('ffmpeg','ffprobe')}
        validate_tool_programs(paths)
        if report['frozen']:
            for path in paths.values():
                require(BUNDLE_DIR.resolve() in Path(path).resolve().parents,
                        'Test przenośności wykrył narzędzie spoza EXE: '+path)
        report['checks'].append('FFmpeg i FFprobe wewnątrz pakietu' if report['frozen'] else 'FFmpeg i FFprobe')
        with tempfile.TemporaryDirectory(prefix='konwerter-test-exe.') as folder:
            folder=Path(folder)
            manual=help_document_path(folder/'pomoc')
            document=manual.read_text(encoding='utf-8')
            require('<!doctype html>' in document.lower() and '</html>' in document.lower()
                    and '<title>Instrukcja obsługi | Konwerter Wideo</title>' in document,
                    'Brak kompletnej wbudowanej instrukcji HTML.')
            report['checks'].append('Wbudowana instrukcja HTML offline')
            source=folder/'odcinek 01 ą & {test}.mp4'
            generated=subprocess.run([paths['ffmpeg'],'-v','error','-y','-f','lavfi','-i',
                'testsrc2=size=320x180:rate=25','-f','lavfi','-i','anullsrc=channel_layout=stereo:sample_rate=48000',
                '-t','1.6','-vf','pad=320:240:0:30:black','-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-c:a','aac',str(source)],
                capture_output=True,timeout=45,**process_options())
            require(generated.returncode==0,generated.stderr.decode('utf-8',errors='replace'))
            second=folder/'odcinek 02 ż.mp4'
            shutil.copyfile(source,second)
            parser=test_tk.Tcl()
            parser.call('set','drop_files',(str(source),str(second)))
            dropped,rejected=video_drop_entries(parser.eval('set drop_files'),parser)
            require(not rejected and [entry['path'] for entry in dropped]==[str(source),str(second)],
                    'Nieprawidłowy odczyt wielu przeciągniętych plików ze spacjami i znakami narodowymi.')
            report['checks'].append('Wiele plików: spacje, polskie litery i klamry')
            listing=folder/'lista.txt';listing.write_text('"'+second.name+'" -vf crop=320:180:0:30\n',encoding='utf-8')
            imported,issues=collect_import_sources([listing,source],recursive=False)
            require(not issues and len(imported)==2 and imported[0]['filter']=='crop=320:180:0:30','Nieprawidłowy odczyt listy TXT z filtrem.')
            report['checks'].append('Foldery i listy TXT z filtrami')
            crop=detect_black_bars(paths['ffmpeg'],paths['ffprobe'],str(source),'0:v:0')
            require(crop['rect']==(320,180,0,30),'Nieprawidłowa propozycja crop.')
            report['checks'].append('Wykrywanie czarnych pasów w pięciu fragmentach')
            settings=copy.deepcopy(DEFAULTS)
            settings.update(OUTPUT_DIR=str(folder/'out'),TEMP_DIR=str(folder/'temp'),TARGET_SIZE_MB=.1,
                PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',THREADS=2,VIDEO_FILTER='scale=256:-2:flags=lanczos',
                FFMPEG_PATH=paths['ffmpeg'],FFPROBE_PATH=paths['ffprobe'],TEST_MODE=0)
            entries=[{'id':str(i),'path':str(path),'filter':'delogo=x=10:y=10:w=20:h=20,crop=240:120:8:8','enabled':True}
                     for i,path in enumerate((source,second))]
            profiles=[normalise_profile({'name':'Dwa przebiegi','settings':settings}),
                      normalise_profile({'name':'CRF','settings':dict(settings,TARGET_SIZE_MB=0,CRF=26,VIDEO_FILTER='scale=128:-2')})]
            write_profiles(folder/'profile.json',profiles)
            profiles=read_profiles(folder/'profile.json')
            for entry,profile in zip(entries,profiles):entry.update(settings=profile['settings'],profile_name=profile['name'])
            report['checks'].append('Zapisane profile i różne parametry filmów w jednej kolejce')
            config=folder/'zadanie.json'
            atomic_json(config,{'settings':settings,'entries':entries,'cancel_path':str(folder/'stop')})
            result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL,timeout=120,**process_options())
            journal=config.with_name('zdarzenia.jsonl')
            events=[json.loads(line) for line in journal.read_text(encoding='utf-8').splitlines()] if journal.exists() else []
            failures=[e.get('message','') for e in events if e['type']=='fatal' or
                      (e['type']=='item_end' and e['status']=='error')]
            require(result.returncode==0,'Test procesu konwersji: '+('; '.join(failures) or f'kod {result.returncode}'))
            completed=[e for e in events if e['type']=='item_end' and e['status']=='done']
            require(len(completed)==2,'Test kolejki nie zakończył obu filmów.')
            require(len([e for e in events if e['type']=='pass'])==3,'Test nie wykonał dwóch przebiegów i niezależnego filmu CRF.')
            require(any(e['type']=='progress' and e.get('number')==2 and e.get('total')==2 and 'wall_seconds' in e for e in events),
                    'Brak szczegółowego postępu drugiego przebiegu.')
            for item in completed:
                output=Path(item['output'])
                require(output.is_file(),'Brak wyniku testowej konwersji.')
                probe=subprocess.run([paths['ffprobe'],'-v','error','-select_streams','v:0','-show_entries',
                    'stream=width,height','-of','json',str(output)],capture_output=True,text=True,timeout=15,**process_options())
                require(probe.returncode==0,'Nie można sprawdzić testowego filmu.')
                video=json.loads(probe.stdout)['streams'][0]
                expected=(256,128) if item['index']==0 else (128,64)
                require((video['width'],video['height'])==expected,'Nieprawidłowy wynik filtrów / profilu filmu.')
            report['checks']+=['Proces konwersji bez konsoli i postęp JSON','Kolejka dwóch filmów',
                               'Kodowanie dwuprzebiegowe i CRF','Szczegółowy postęp każdego filmu','Filtry delogo i crop','Weryfikacja gotowych plików']
            def run_check(function,*args):
                try:return function(*args)
                finally:
                    # Każdy test tworzy osobny interpreter Tk. Jego cykle
                    # sprzątamy w wątku GUI, zanim następny test uruchomi
                    # czytniki FFprobe, które mogłyby wyzwolić zbieranie GC.
                    import gc
                    gc.collect()
            run_check(packaged_tracks_test,paths,folder,report)
            run_check(packaged_external_conversion2610_test,paths,folder,report)
            run_check(packaged_empty_subtitles2611_test,paths,folder,report)
            run_check(packaged_external_export266_test,paths,folder,report)
            run_check(packaged_teletext_test,paths,folder,report)
            run_check(packaged_teletext_selection2615_test,paths,folder,report)
            run_check(packaged_ts_repair_test,paths,folder,report)
            run_check(packaged_edit26_test,paths,folder,report)
            run_check(packaged_audio_joins2617_test,paths,folder,report)
            run_check(packaged_gui26_test,paths,folder,report)
            run_check(packaged_scrub261_test,paths,folder,report)
            run_check(packaged_scrub_timebase261_test,paths,folder,report)
            run_check(packaged_precision262_test,paths,folder,report)
            run_check(packaged_preview_quality268_test,report)
            run_check(packaged_index_progress269_test,paths,folder,report)
            run_check(packaged_cut_rounding263_test,paths,folder,report)
            run_check(packaged_range2612_test,paths,folder,report)
            run_check(packaged_index_reuse2614_test,paths,folder,report)
        report['ok']=True
    except Exception as exc:
        report.update(error=str(exc),details=traceback.format_exc())
    atomic_json(report_path,report)
    return 0 if report['ok'] else 2


# ---------------------------------------------------------------------------
# 2.6: niedestrukcyjny montaż, indeks rzeczywistych klatek i wspólna oś czasu.
# Nigdy nie zapisujemy pośrednich przekodowanych fragmentów do montażu wyniku.
# ---------------------------------------------------------------------------
import bisect
import collections
import hashlib
import zlib

_normalise_ts25=normalise_ts_repair
_validate_ts25=validate_ts_source
_timeline_ts25=ts_timeline
_prepare_ts25=prepare_ts_plan
_graph_ts25=ts_filter_graph
_entry_settings25=entry_settings
_verify_ts25=verify_ts_result
_remap_srt25=remap_srt


def normalise_ts_repair(value=None):
    raw=json.loads(value) if isinstance(value,str) and value else (value or {})
    result=_normalise_ts25(raw)
    if raw.get('kind')=='edit26':
        result.update(kind='edit26',automatic=bool(raw.get('automatic',False)),
                      bad_frames=[],history=[],redo=[])
        for span in raw.get('bad_frames',[])[:10000]:
            if isinstance(span,(list,tuple)) and len(span)==2 and all(type(t) in (int,float) and math.isfinite(t) for t in span) and 0<=span[0]<span[1]:
                result['bad_frames'].append(list(span))
        for key in ('history','redo'):
            for snapshot in raw.get(key,[])[-30:]:
                if isinstance(snapshot,list):
                    result[key].append(_normalise_ts25({'cuts':snapshot})['cuts'])
        if isinstance(raw.get('analysis'),dict):result['analysis']=copy.deepcopy(raw['analysis'])
        if isinstance(raw.get('frame_digest'),str):result['frame_digest']=raw['frame_digest'][:128]
        if raw.get('range') is not None:
            span=raw['range']
            require(isinstance(span,(list,tuple)) and len(span)==2 and all(type(t) in (int,float) and math.isfinite(t) for t in span) and 0<=span[0]<span[1], 'Nieprawidłowy zakres roboczy filmu.')
            result['range']=[float(span[0]),float(span[1])]
    return result


def validate_ts_source(source,repair):
    repair=normalise_ts_repair(repair)
    if repair.get('kind')!='edit26':return _validate_ts25(source,repair)
    if repair['enabled']:
        require(repair.get('source')==ts_signature(source),'Źródło zmieniło się. Otwórz Montaż i ponownie sprawdź cięcia / analizę.')
        require(not repair.get('analysis',{}).get('backwards'),
                'Wykryto cofające się lub brakujące PTS. Automatyczna naprawa nie ma wiarygodnej osi czasu; sprawdź raport i materiał.')
    return repair


def entry_settings(base,entry):
    result=_entry_settings25(base,entry)
    repair=normalise_ts_repair(entry.get('ts_repair'))
    if repair['enabled'] and repair.get('kind')=='edit26':
        # CFR tworzyłby powtórzenia w miejscach utraconych klatek. Ta sama polityka
        # obowiązuje w analizie x264/x265 i podczas końcowego zapisu.
        result.update(VIDEO_FPS_MODE='vfr',NORMALIZE_TS_TIMESTAMPS=0)
    return result


def ts_timeline(source,repair,duration,start=0,limit=None):
    repair=validate_ts_source(source,repair)
    if repair.get('kind')!='edit26':return _timeline_ts25(source,repair,duration,start,limit)
    if not repair['enabled']:return None
    cuts=ts_active_cuts(repair,duration)
    low,high=repair.get('range',[0,duration]);high=min(high,duration)
    end=min(high,start+limit) if limit is not None else high
    start=max(low,start)
    kept=ts_keep_ranges(cuts,start,end);full=ts_keep_ranges(cuts,low,high)
    require(kept,'Zakres roboczy i cięcia usuwają cały film lub całą próbkę. Czas próbki odnosi się do oryginału.')
    result=dict(cuts=cuts,kept=kept,start=start,end=end,duration=sum(b-a for a,b in kept),
                full_duration=sum(b-a for a,b in full),source_duration=duration,kind='edit26',
                bad_frames=repair.get('bad_frames',[]) if repair.get('automatic') else [])
    if repair.get('range'):result['working_range']=[low,high]
    return result


def prepare_ts_plan(ffmpeg,source,plan,work,settings,source_duration):
    repair=validate_ts_source(source,settings.get('TS_REPAIR_JSON',''))
    if repair.get('kind')!='edit26':return _prepare_ts25(ffmpeg,source,plan,work,settings,source_duration)
    plan['ts_repair']=repair
    if not repair['enabled']:return
    index=FrameIndex26.load(executable('ffprobe'),source,settings['VIDEO_STREAM'],EngineSubtitleCancellation(),working_range=repair.get('range'))
    require(not index.data['analysis']['backwards'],'Źródło ma niewiarygodne PTS. Sprawdź analizę przed montażem.')
    if repair.get('range'):
        repair['range']=[index.times[0],index.duration];plan['ts_repair']=repair
    for a,b in ts_active_cuts(repair):
        if repair.get('range') and (b<=index.times[0] or a>=index.duration):continue
        require(all(abs(index.snap(t)-t)<.000002 for t in (a,b) if not repair.get('range') or index.times[0]<=t<=index.duration),'Granica cięcia nie wskazuje rzeczywistej klatki. Otwórz Montaż i zapisz poprawione granice.')
    timeline=ts_timeline(source,repair,index.duration,seconds(settings['TEST_START']) if settings['TEST_MODE'] else 0,
                         seconds(settings['TEST_DURATION']) if settings['TEST_MODE'] else None)
    if not timeline:return
    expected_index=FrameIndex26.load(executable('ffprobe'),source,settings['VIDEO_STREAM'],EngineSubtitleCancellation(),decode_repair=True,working_range=repair.get('range')) if repair.get('automatic') else index
    compile_frame_selection263(timeline,expected_index)
    timeline['analysis']=dict(index.data['analysis'],original_frames=len(index.times),decoded_frames=len(expected_index.times))
    check_ts_filters(ffmpeg,EngineSubtitleCancellation())
    plan['timeline']=timeline;plan['audio_copy']=False
    for track in plan['subtitles']:
        require('external' in track or track.get('codec_name') in SRT_EXTRACT_CODECS,
                'Dokładny montaż wymaga napisów tekstowych. Napisy obrazkowe wymagają OCR przed montażem; odznacz je w liście ścieżek.')
        if 'external' not in track and 'teletext_text' not in track:
            track['prepared_text']=read_track_srt(ffmpeg,source,track,Path(work)/f"montaz_{track['index']}.srt",EngineSubtitleCancellation())
            track['output_codec']='copy' if settings['OUTPUT_FORMAT']=='matroska' else subtitle_output_codec(dict(track,codec_name='subrip'),settings['OUTPUT_FORMAT'])
    print(f"Montaż 2.6: {len(timeline['cuts'])} wycięć, wynik {timeline['full_duration']:.6f} s. "
          'Oryginał → wspólny montaż obrazu/audio/napisów → jedno końcowe kodowanie; bez pośrednich fragmentów.')
    print(f"Plan klatek: {len(timeline['expected_pts'])} wybranych; ten sam wybór w analizie, kodowaniu i kontroli.")
    print('Utracone pojedyncze klatki nie skracają zegara audio ani poprawnych napisów. Bez filtra fps i bez powielania klatek.')


def ts_filter_graph(plan,video_filter,audio_filter,rate,video_stream):
    if plan['timeline'].get('kind')!='edit26':return _graph_ts25(plan,video_filter,audio_filter,rate,video_stream)
    # Sprawdzony tor dokładnego cięcia wszystkich ścieżek audio pozostaje wspólny.
    # Wideo zachowuje rzeczywiste odstępy VFR zamiast zaokrąglania do siatki CFR.
    timeline=plan['timeline'];shadow=copy.deepcopy(plan)
    if not shadow['timeline']['cuts']:shadow['timeline']['cuts']=[(0.,0.)]
    graph=_graph_ts25(shadow,video_filter,audio_filter,rate,video_stream)
    for original,modified in zip(plan['audio'],shadow['audio']):original['input_map']=modified['input_map']
    graph=graph.replace(f',fps=fps={rate}:start_time=0[tsvideo]','[tsvideo]')
    if timeline.get('source_time_ranges'):
        # Bounded seeks may start at different keyframes in ffprobe and ffmpeg.
        # Midpoints between actual PTS give identical frame membership without
        # assuming a global decoder ordinal after a seek.
        expression='+'.join(f'gte(t,{a:.9f})*lt(t,{b:.9f})' for a,b in timeline['source_time_ranges'])
        video,rest=graph.split('[tsvideo]',1);first=video.rfind("select='");last=video.find("',setpts=",first)
        require(first>=0 and last>first,'Nie udało się zapisać planu klatek zakresu.')
        graph=video[:first]+"select='"+expression+video[last:]+'[tsvideo]'+rest
    elif timeline.get('source_frame_ranges'):
        # N to liczba całkowita dekodowanej klatki. Nie porównujemy tu sekund
        # z zaokrąglonymi granicami (np. 1/30 s != 0.033333 s).
        expression='+'.join(f'between(n,{a},{b-1})' for a,b in timeline['source_frame_ranges'])
        video,rest=graph.split('[tsvideo]',1);first=video.rfind("select='");last=video.find("',setpts=",first)
        require(first>=0 and last>first,'Nie udało się zapisać wspólnego planu klatek montażu.')
        graph=video[:first]+"select='"+expression+video[last:]+'[tsvideo]'+rest
    else:
        # Krótki podgląd łączenia ma własny zakres, bez planu kodowania.
        bad=timeline.get('bad_frames',[])
        if bad:
            expr='+'.join(f'gte(t,{a:.7f})*lt(t,{b:.7f})' for a,b in bad)
            graph=graph.replace("select='",f"select='not({expr})*",1)
    return graph


def repair_srt_local(text,unsafe=(),limit=1.):
    """Lokalna korekta tylko rozpoznanych przedziałów uszkodzonego tekstu.
    Zwykłe utracone klatki nie są unsafe: pozostawiają wspólny zegar bez zmiany.
    Nie analizuje znaczenia wypowiedzi. Końce mogą przesunąć się max ±1 s.
    """
    cues=parse_srt_cues(text);out=[];stats=dict(retained=0,shifted=0,clipped=0,deleted=0,review=[])
    for i,(a,b,body) in enumerate(cues):
        prev=out[-1][1] if out else 0;following=cues[i+1][0] if i+1<len(cues) else float('inf')
        hit=[(x,y) for x,y in unsafe if x<b and y>a]
        if not hit:out.append((a,b,body));stats['retained']+=1;continue
        options=[]
        for x,y in hit:
            for delta in (x-b,y-a):
                if abs(delta)<=min(1.,limit) and a+delta>=prev and b+delta<=following:
                    if not any(u<b+delta and v>a+delta for u,v in unsafe):options.append(delta)
        if options:
            delta=min(options,key=abs);out.append((a+delta,b+delta,body));stats['shifted']+=1
            stats['review'].append(f'Napis {i+1}: przesunięcie {delta:+.3f} s; sprawdź treść i dialog.')
        else:stats['deleted']+=1;stats['review'].append(f'Napis {i+1}: brak bezpiecznej lokalnej korekty do 1000 ms; usunięto cały wpis.')
    return ''.join(f'{i}\n{srt_timestamp(a)} --> {srt_timestamp(b)}\n{body}\n\n' for i,(a,b,body) in enumerate(out,1)),stats


def remap_srt(text,cuts=None,start=0,duration=None,plain=False):
    out,stats=_remap_srt25(text,cuts,start,duration,plain)
    count=len(parse_srt_cues(text))
    stats.update(retained=max(0,count-stats['removed']-stats['changed']-stats['empty']),
                 shifted=sum(1 for a,b,t in parse_srt_cues(text) if ts_mapped_time(a,cuts or [])<a-.0001),
                 clipped=stats['changed'],deleted=stats['removed']+stats['empty'])
    return out,stats


class IndexProgress269:
    """Postęp według zegara filmu; ETA po rozgrzaniu, z wygładzeniem szybkości."""
    def __init__(self,duration=0,started=None):
        try:duration=float(duration)
        except (ValueError,TypeError):duration=0.
        self.duration=duration if math.isfinite(duration) and duration>0 else 0.
        self.started=time.monotonic() if started is None else float(started)
        self.last_sample=self.started;self.last_advance=self.started
        self.position=0.;self.sample_position=0.;self.rate=None;self.samples=0
    def update(self,position=0,frames=0,stage='scanning',now=None):
        now=time.monotonic() if now is None else float(now)
        now=max(self.last_sample,now);elapsed=max(0.,now-self.started)
        position=max(0.,float(position));position=position if math.isfinite(position) else self.position
        if position>self.position:self.position=position;self.last_advance=now
        dt=now-self.last_sample
        if dt>=.25:
            measured=max(0.,self.position-self.sample_position)/dt
            self.rate=measured if self.rate is None else .3*measured+.7*self.rate
            if measured>0:self.samples+=1
            self.last_sample=now;self.sample_position=self.position
        total=self.duration
        if total and self.position>total+max(1.,total*.02):total=0.
        fraction=min(.99,self.position/total) if total else None
        speed=(.7*(self.rate or 0)+.3*self.position/max(elapsed,.001)) if self.rate is not None else None
        stalled=now-self.last_advance>=5.;eta=None
        if total>self.position>0 and elapsed>=2 and self.samples>=2 and speed and speed>0 and not stalled:
            eta=(total-self.position)/speed
        if stage=='seeking':fraction=None;eta=None
        if stage in ('done','cached'):fraction=1.;eta=0.
        elif stage=='finalizing':fraction=.99 if total else None;eta=None
        return dict(stage=stage,frames=max(0,int(frames)),processed=self.position,duration=total,
                    fraction=fraction,elapsed=elapsed,speed=speed,eta=eta,stalled=stalled)


def index_progress_text269(state):
    stage=state['stage'];frames=f"{state['frames']:,}".replace(',',' ')
    elapsed=format_remaining(state['elapsed'])
    if stage=='seeking':return 'Wyszukuję wybrany zakres w pliku…\nTS może wymagać przeszukania pakietów. Pozostało: obliczam…'
    if stage=='starting':return 'Odczytuję informacje o filmie…\nPozostało: obliczam…'
    if stage=='cached':
        detail={'full':' • z pełnego indeksu filmu','subset':' • z większego zakresu'}.get(state.get('cache_source'),'')
        return f'Indeks gotowy z pamięci podręcznej{detail} • 100% • {frames} klatek'
    if stage=='done':return f'Indeks gotowy • 100% • {frames} klatek\nAnaliza trwała: {elapsed}'
    if stage=='finalizing':return f'Zapisuję indeks i wynik analizy • {frames} klatek\nPozostało: kończę zapis… • upłynęło: {elapsed}'
    processed=format_media_duration(state['processed']);total=state['duration'];fraction=state['fraction']
    if total and fraction is not None:
        first=f'Indeksowanie: {int(fraction*100)}% • {processed} / {format_media_duration(total)} • {frames} klatek'
    else:first=f'Indeksowanie: odczytano {processed} • {frames} klatek'
    if state['eta'] is not None:remaining='ok. '+format_remaining(state['eta'])
    elif not total or state['processed']>=total:remaining='brak wiarygodnej długości filmu'
    else:remaining='obliczam…'
    second=f'Pozostało: {remaining} • upłynęło: {elapsed}'
    if state['speed'] is not None and state['speed']>0:second+=' • szybkość: '+f"{state['speed']:.1f}".replace('.',',')+'×'
    return first+'\n'+second


def frame_index_key2614(signature,stream,decode_repair,span=None):
    # Zachowujemy klucze dotychczasowych pełnych i częściowych indeksów.
    identity=[signature,stream,'26.6-ordinals',decode_repair]
    if span is not None:identity+=['bounded2612-v1',[float(t) for t in span]]
    return hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()


def frame_index_effective2614(data):
    return [float(data['times'][0]),float(data['duration'])]


def save_frame_index2614(directory,data,decode_repair,cancel=None):
    directory.mkdir(parents=True,exist_ok=True)
    span=data.get('working_range')
    spans=[span]
    if span is not None:spans.append(frame_index_effective2614(data))
    keys={frame_index_key2614(data['signature'],data['stream'],decode_repair,s) for s in spans}
    data['decode_repair']=decode_repair
    payload=zlib.compress(json.dumps(data,separators=(',',':')).encode('utf-8'),6)
    for key in keys:
        if cancel is not None and cancel.is_set():raise InterruptedError('Anulowano indeksowanie.')
        fd,name=tempfile.mkstemp(dir=directory,prefix='.index-')
        try:
            with os.fdopen(fd,'wb') as file:file.write(payload)
            os.replace(name,directory/(key+'.zjson'))
        finally:Path(name).unlink(missing_ok=True)


def read_frame_index2614(cache,signature,stream,decode_repair,cancel=None):
    if cancel is not None and cancel.is_set():raise InterruptedError('Anulowano indeksowanie.')
    try:
        data=json.loads(zlib.decompress(cache.read_bytes()))
        if data.get('signature')!=signature or data.get('stream')!=stream:return None
        if 'decode_repair' in data and data['decode_repair'] is not decode_repair:return None
        if not isinstance(data.get('analysis'),dict):return None
        times=data['times'];ordinals=data['ordinals']
        if not all(type(n) is int and n>=0 for n in ordinals) or any(a>=b for a,b in zip(ordinals,ordinals[1:])):return None
        if not times or len(times)!=len(ordinals):return None
        if not all(type(t) in (int,float) and math.isfinite(t) for t in times):return None
        if any(a>=b for a,b in zip(times,times[1:])) or not math.isfinite(data['duration']) or data['duration']<=times[-1]:return None
        spans=[data.get('working_range')]
        if spans[0] is not None:spans.append(frame_index_effective2614(data))
        # Stare pliki nie miały pola polityki dekodowania. Weryfikujemy klucz
        # zapisany w nazwie, aby nie pomylić skanu zwykłego z naprawczym.
        allowed={frame_index_key2614(signature,stream,decode_repair,s)+'.zjson' for s in spans}
        if cache.name not in allowed:return None
        return data
    except (OSError,ValueError,TypeError,KeyError,zlib.error,OverflowError):return None


def slice_frame_index2614(data,span):
    """Wybiera istniejące PTS, bez dekodera i bez zgadywania klatek z FPS."""
    low,high=span;times=data['times'];bounded=data.get('working_range') is not None
    if bounded:
        covered_start=min(data['working_range'][0],times[0])
        covered_end=max(data['working_range'][1],data['duration'])
        if low<covered_start-.0000005 or high>covered_end+.0000005:return None
    if data['analysis'].get('backwards') or data['analysis'].get('missing_pts'):
        # Nie potrafimy przypisać dawnych błędów PTS do zakresu: potrzebny
        # jest ograniczony skan zamiast uznania niepewnych danych za poprawne.
        return None
    first=bisect.bisect_left(times,low-.0000005);last=bisect.bisect_left(times,high-.0000005)
    if first>=last:return None
    end=times[last] if last<len(times) else data['duration'];start=times[first]
    result=copy.deepcopy({k:v for k,v in data.items() if k not in ('times','ordinals')})
    result.update(times=times[first:last],ordinals=data['ordinals'][first:last],duration=end,
                  working_range=list(span),effective_range=[start,end],source_duration=data.get('source_duration',data['duration']),
                  decoded_window=data.get('decoded_window',[times[0],data['duration']]),
                  scanned_frames=data.get('scanned_frames',data.get('decoder_frames',len(times))))
    if len(result['times'])>2:result['step']=median(b-a for a,b in zip(result['times'],result['times'][1:]))
    def clipped(spans):return [[max(start,a),min(end,b)] for a,b in spans if a<end and b>start]
    result['keys']=[t for t in data.get('keys',[]) if start<=t<end]
    result['bad']=clipped(data.get('bad',[]))
    analysis=result['analysis'];analysis['gaps']=clipped(analysis.get('gaps',[]));analysis['bad_frames']=len(result['bad'])
    for key in ('corrupt_packets','dts_events','av_events'):
        analysis[key]=[event for event in analysis.get(key,[]) if start<=event.get('time',-1)<end]
    analysis['subtitle_damage']={sid:clipped(spans) for sid,spans in analysis.get('subtitle_damage',{}).items()}
    audio={}
    for sid,track in analysis.get('audio',{}).items():
        if track['start']<end and track['end']>start:
            audio[sid]=dict(track,start=max(start,track['start']),end=min(end,track['end']),gaps=clipped(track.get('gaps',[])))
    analysis['audio']=audio
    analysis.update(scope='wybrany zakres; dane z gotowego indeksu',working_range=[start,end],
                    cache_parent_range=data.get('effective_range',[times[0],data['duration']]),
                    diagnostics_scope='Komunikaty dekodera pochodzą z wcześniejszego skanu; nie wszystkie mają dokładny czas zdarzenia.')
    return result


class FrameIndex26:
    """Pełne PTS dekodowanych klatek, cache z podpisem pliku i wybraną ścieżką."""
    def __init__(self,data):
        self.data=data;self.times=data['times'];self.duration=data['duration'];self.step=data.get('step',.04)
    @classmethod
    def load(cls,ffprobe,path,stream='0:v:0',cancel=None,notify=None,force=False,decode_repair=False,progress=None,working_range=None):
        if cancel is not None and cancel.is_set():raise InterruptedError('Anulowano indeksowanie.')
        if working_range is not None:
            working_range=normalise_ts_repair(dict(kind='edit26',range=working_range))['range']
        started=time.monotonic()
        if progress:progress(IndexProgress269(started=started).update(stage='starting'))
        signature=ts_signature(path)
        directory=user_config_path().parent/'cache_2_6'
        key=frame_index_key2614(signature,stream,decode_repair,working_range)
        def cached_result(data,source):
            if cancel is not None and cancel.is_set():raise InterruptedError('Anulowano indeksowanie.')
            require(ts_signature(path)==signature,'Źródło zmieniło się podczas odczytu indeksu.')
            if progress:
                duration=data['duration']-data['times'][0] if data.get('working_range') else data['duration']
                state=IndexProgress269(duration,started).update(duration,len(data['times']),stage='cached')
                state['cache_source']=source;progress(state)
            return cls(data)
        if not force:
            direct=directory/(key+'.zjson')
            data=read_frame_index2614(direct,signature,stream,decode_repair,cancel)
            if data is not None:return cached_result(data,'range' if working_range is not None else 'full')
            if working_range is not None:
                full=directory/(frame_index_key2614(signature,stream,decode_repair)+'.zjson')
                data=read_frame_index2614(full,signature,stream,decode_repair,cancel)
                if data is not None:
                    selected=slice_frame_index2614(data,working_range)
                    if selected is not None:
                        save_frame_index2614(directory,selected,decode_repair,cancel)
                        return cached_result(selected,'full')
                # Migracja dawnych indeksów z granic wpisanych na granice
                # klatek oraz użycie większego już zindeksowanego fragmentu.
                for candidate in directory.glob('*.zjson'):
                    if candidate in (direct,full):continue
                    data=read_frame_index2614(candidate,signature,stream,decode_repair,cancel)
                    if data is None or data.get('working_range') is None:continue
                    selected=slice_frame_index2614(data,working_range)
                    if selected is not None:
                        save_frame_index2614(directory,selected,decode_repair,cancel)
                        return cached_result(selected,'subset')
        info=media_tracks(ffprobe,path,cancel);origin=max(0,float(info['format'].get('start_time') or 0))
        video=[s for s in info['streams'] if s.get('codec_type')=='video'];match=re.fullmatch(r'0:v:(\d+)',stream)
        selected=video[int(match[1])] if match and int(match[1])<len(video) else next((s for s in video if stream=='0:'+str(s['index'])),None)
        require(selected is not None,'Nie znaleziono wybranej ścieżki obrazu.')
        selected_id=int(selected['index']);duration=float(info['format'].get('duration') or 0)
        low,high=working_range or [0,duration]
        meter=IndexProgress269(high-low if working_range else selected.get('duration') or duration,started) if progress else None
        if progress:progress(meter.update())
        fps=parse_fps(selected.get('avg_frame_rate')) or parse_fps(selected.get('r_frame_rate')) or Fraction(25)
        step=1/float(fps);times=[];ordinals=[];decoder_frames=0;durations=[];keys=[];bad=[];messages=[];backwards=False;missing=0;audio={};gaps=[]
        packet_bad=[];dts_previous={};dts_events=[];av_events=[];subtitle_damage={}
        text_streams={str(v['index']) for v in info['streams'] if v.get('codec_type')=='subtitle' and v.get('codec_name') in SRT_EXTRACT_CODECS}
        command=[ffprobe,'-v','warning','-fflags','+genpts+discardcorrupt' if decode_repair else '+genpts',
                 '-err_detect','ignore_err' if decode_repair else 'crccheck','-show_frames','-show_packets','-show_entries',
                 'packet=stream_index,pts_time,dts_time,duration_time,flags:frame=media_type,stream_index,key_frame,best_effort_timestamp_time,pts_time,duration_time,pkt_duration_time,decode_error_flags',
                 '-of','compact=p=1:nk=0',str(path)]
        if working_range:
            command[-1:-1]=['-read_intervals',f'{max(0,low-3.)+origin:.7f}%{high+origin+2.:.7f}']
            if progress:progress(meter.update(stage='seeking'))
            if notify:notify('Wyszukuję zakres w pliku; TS może wymagać odczytu pakietów…')
        proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**process_options())
        events=queue.Queue(maxsize=256);stop=threading.Event()
        def read(pipe,kind):
            try:
                for line in iter(pipe.readline,b''):
                    while not stop.is_set():
                        try:events.put((kind,line.decode('utf-8',errors='replace')),timeout=.1);break
                        except queue.Full:pass
                    if stop.is_set():break
            finally:
                while not stop.is_set():
                    try:events.put((kind,None),timeout=.1);break
                    except queue.Full:pass
        workers=[threading.Thread(target=read,args=(proc.stdout,'frame'),daemon=True),threading.Thread(target=read,args=(proc.stderr,'err'),daemon=True)]
        for worker in workers:worker.start()
        done=0;notice=time.monotonic()
        progress_notice=time.monotonic();progress_frames=0
        def emit_progress():
            nonlocal progress_notice,progress_frames
            now=time.monotonic()
            if now-progress_notice>=.4 or (times and progress_frames==0):
                position=max(0,min(high,times[-1]+durations[-1])-low) if times and working_range else times[-1]+durations[-1] if times else 0
                progress(meter.update(position,len(times),stage='seeking' if working_range and not times else 'scanning',now=now))
                progress_notice=now;progress_frames=len(times)
        try:
            while done<2:
                if cancel is not None and cancel.is_set():raise InterruptedError('Anulowano indeksowanie.')
                try:kind,line=events.get(timeout=.1)
                except queue.Empty:
                    if progress:emit_progress()
                    continue
                if progress:emit_progress()
                if line is None:done+=1;continue
                if kind=='err':
                    if len(messages)<100:messages.append(line.strip())
                    continue
                fields=dict(p.split('=',1) for p in line.strip().split('|')[1:] if '=' in p)
                if line.startswith('packet|'):
                    sid=fields.get('stream_index','')
                    try:
                        pt=float(fields.get('pts_time','nan'))-origin;dt=float(fields.get('dts_time','nan'))-origin
                        if math.isfinite(dt):
                            if sid in dts_previous and dt<dts_previous[sid]-.000001 and len(dts_events)<200:dts_events.append(dict(stream=sid,time=max(0,pt) if math.isfinite(pt) else dt,previous=dts_previous[sid],dts=dt))
                            dts_previous[sid]=dt
                        if 'C' in fields.get('flags','') and math.isfinite(pt) and len(packet_bad)<200:
                            packet_bad.append(dict(stream=sid,time=max(0,pt)))
                            if sid in text_streams:
                                try:packet_duration=max(.001,float(fields.get('duration_time') or '.1'))
                                except ValueError:packet_duration=.1
                                subtitle_damage.setdefault(sid,[]).append([max(0,pt),max(0,pt)+packet_duration])
                    except ValueError:pass
                    continue
                if fields.get('media_type') not in ('video','audio'):continue
                try:t=float(fields.get('best_effort_timestamp_time',fields.get('pts_time','nan')))-origin
                except (ValueError,TypeError):t=float('nan')
                try:d=float(fields.get('duration_time',fields.get('pkt_duration_time',step)))
                except ValueError:d=step
                if fields.get('media_type')=='video' and int(fields.get('stream_index',-1))==selected_id:
                    ordinal=decoder_frames;decoder_frames+=1
                    if not math.isfinite(t):missing+=1;continue
                    if t<-.001:continue
                    t=max(0,t)
                    if times and t<=times[-1]+.0000001:backwards=True;continue
                    if times and t-times[-1]>max(.5,step*4):gaps.append([times[-1]+max(durations[-1],step),t])
                    times.append(t);ordinals.append(ordinal);durations.append(d if d>0 else step)
                    if fields.get('key_frame')=='1':keys.append(t)
                    if fields.get('decode_error_flags','0') not in ('0','N/A'):bad.append([t,t+max(step,d)])
                elif fields.get('media_type')=='audio' and math.isfinite(t):
                    sid=fields.get('stream_index');record=audio.setdefault(sid,dict(start=t,end=t+d,gaps=[]))
                    if t-record['end']>.1 and len(record['gaps'])<200:record['gaps'].append([record['end'],t])
                    record['end']=max(record['end'],t+d)
                    if times and abs(t-times[-1])>.75 and len(av_events)<100:
                        if not av_events or t-av_events[-1]['time']>2:av_events.append(dict(stream=sid,time=t,video_time=times[-1],difference=t-times[-1],uncertain=True))
                if notify and time.monotonic()-notice>.4:
                    notify(f'Indeks i analiza: {len(times):,} klatek • {format_media_duration(times[-1] if times else 0)}');notice=time.monotonic()
            code=proc.wait();require(times,'Nie zdekodowano żadnej klatki obrazu. '+ ' '.join(messages[-3:]))
            require(code==0,'Nie ukończono indeksowania materiału. '+ ' '.join(messages[-3:]))
        finally:
            stop.set()
            if proc.poll() is None:
                proc.terminate()
                try:proc.wait(timeout=2)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
            for pipe in (proc.stdout,proc.stderr):pipe.close()
            for worker in workers:worker.join(timeout=1)
        scanned_frames=len(times);scanned_span=[times[0],times[-1]+durations[-1]]
        source_duration=duration
        if working_range:
            first=bisect.bisect_left(times,low-.0000005);last=bisect.bisect_left(times,high-.0000005)
            require(first<last,'W wybranym zakresie nie znaleziono klatek. Poszerz zakres.')
            effective_end=times[last] if last<len(times) else times[-1]+durations[-1]
            times=times[first:last];ordinals=ordinals[first:last];durations=durations[first:last]
            low=times[0];high=effective_end;keys=[t for t in keys if low<=t<high]
        if progress:progress(meter.update(high-low if working_range else times[-1]+durations[-1],len(times),stage='finalizing'))
        # Koniec strumienia wideo wynika z ostatniej rzeczywistej klatki.
        duration=times[-1]+durations[-1]
        if len(times)>2:step=median(b-a for a,b in zip(times,times[1:]))
        data=dict(signature=signature,stream=stream,times=times,ordinals=ordinals,decoder_frames=decoder_frames,duration=duration,step=step,keys=keys,bad=bad,
                  analysis=dict(backwards=backwards or missing>0,missing_pts=missing,decode_errors=len(messages),
                                messages=messages,bad_frames=len(bad),gaps=gaps[:200],audio=audio,corrupt_packets=packet_bad,dts_events=dts_events,av_events=av_events,subtitle_damage=subtitle_damage,
                                note='Metadane nie potwierdzają zgodności mowy i napisów. Podejrzane miejsca wymagają odsłuchu.'))
        if working_range:
            data.update(working_range=working_range,effective_range=[low,high],source_duration=source_duration,
                        decoded_window=scanned_span,scanned_frames=scanned_frames)
            data['duration']=high
            data['analysis'].update(scope='wybrany zakres z zapasem dekodera',working_range=[low,high],decoded_window=scanned_span,scanned_frames=scanned_frames)
        require(ts_signature(path)==signature,'Źródło zmieniło się podczas indeksowania.')
        save_frame_index2614(directory,data,decode_repair,cancel)
        if progress:
            meter.duration=high-low if working_range else duration;progress(meter.update(meter.duration,len(times),stage='done'))
        return cls(data)
    def snap(self,t,delta=0):
        if t>=self.duration and delta>=0:return self.duration
        at=bisect.bisect_left(self.times,max(0,t))
        if delta:at=max(0,min(len(self.times)-1,at+delta))
        elif at and (at==len(self.times) or t-self.times[at-1]<self.times[at]-t):at-=1
        return self.times[min(at,len(self.times)-1)]
    def previous(self,t):return self.times[max(0,bisect.bisect_left(self.times,t-1e-7)-1)]
    def next(self,t):
        i=bisect.bisect_right(self.times,t+1e-7)
        return self.times[i] if i<len(self.times) else self.duration
    def proposals(self):
        proposals=[]
        for a,b in self.data['analysis']['gaps']:
            if b>a:proposals.append(dict(id=uuid.uuid4().hex,start=a,end=b,enabled=False,
                reason='Przerwa PTS; możliwy VFR lub utrata materiału. Wymaga obejrzenia i zgody.',confidence='niepewne'))
        for event in self.data['analysis'].get('corrupt_packets',[]):
            t=event['time'];a=self.snap(max(0,t-.2));b=next((v for v in self.data['keys'] if v>t+.000001),self.duration)
            if b>a:proposals.append(dict(id=uuid.uuid4().hex,start=a,end=b,enabled=False,reason='Uszkodzony pakiet ścieżki '+event['stream']+'; sprawdź podgląd / odsłuch.',confidence='do sprawdzenia'))
        for proposal in proposals:
            proposal['start']=self.snap(proposal['start']);proposal['end']=self.snap(proposal['end'])
        return [v for v in proposals if v['end']>v['start']][:200]


def read_exact26(pipe,length):
    result=bytearray()
    while len(result)<length:
        block=pipe.read(length-len(result))
        if not block:break
        result.extend(block)
    return bytes(result)


class PreviewPlayer26:
    """Zegar audio steruje obrazem; oba dekodery czytają ten sam oryginał/mapę.
    Jedynie podgląd ma rozmiar 640x360. Żaden jego obraz nie trafia do konwersji.
    """
    def __init__(self,ffmpeg,path,index,stream,kept,events,cancel,proxy=None,audio_index=None,null_audio=False):
        self.ffmpeg=ffmpeg;self.path=path;self.index=index;self.stream=stream;self.kept=kept
        self.events=events;self.cancel=cancel;self.proxy=proxy;self.audio_index=audio_index;self.null_audio=null_audio
        self.processes=[];self.device=None;self.played=0;self.failed=False
    def close(self):
        self.cancel.set()
        for proc in self.processes:
            if proc.poll() is None:proc.terminate()
        if self.device:
            try:self.device.close()
            except Exception:pass
        for proc in self.processes:
            try:proc.wait(timeout=2)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
            for pipe in (proc.stdout,proc.stderr):
                if pipe:
                    try:pipe.close()
                    except OSError:pass
    def run(self):
        try:self._run()
        except Exception as exc:
            if not self.cancel.is_set():self.events.put(('error','Odtwarzanie: '+str(exc)))
        finally:self.close();self.events.put(('play_end',self.cancel))
    def _run(self):
        import miniaudio
        width,height=640,360;start=self.kept[0][0];end=self.kept[-1][1]
        cuts=[]
        for a,b in zip(self.kept,self.kept[1:]):cuts.append((a[1],b[0]))
        selected=[(t,ts_mapped_time(t,cuts)-start) for t in self.index.times if any(a-1e-7<=t<b-1e-7 for a,b in self.kept)]
        if not selected:return
        origin=max(0,float(media_tracks(executable('ffprobe'),self.path,self.cancel)['format'].get('start_time') or 0))
        seek=max(0,start-2);source=self.path
        audio_common=[self.ffmpeg,'-v','error','-nostdin','-ss',f'{seek:.6f}','-copyts','-itsoffset',f'{-origin:.6f}','-i',str(self.path)]
        if self.proxy and not cuts:source=self.proxy;origin=0
        common=[self.ffmpeg,'-v','error','-nostdin','-ss',f'{seek:.6f}','-copyts','-itsoffset',f'{-origin:.6f}','-i',str(source)]
        expr='+'.join(f'gte(t,{a:.6f})*lt(t,{b:.6f})' for a,b in self.kept)
        video=common+['-map',self.stream if source==self.path else '0:v:0','-vf',
            f"select='{expr}',scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2",'-fps_mode','passthrough','-an','-sn','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
        vp=subprocess.Popen(video,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,**process_options());self.processes.append(vp)
        audio_proc=None;audio_done=threading.Event();pcm=queue.Queue(maxsize=100);leftover=bytearray()
        if self.audio_index is not None:
            # Тот же sample-accurate монтаж, без изменения частоты речи.
            plan=dict(timeline=dict(cuts=cuts,kept=self.kept,start=start,end=end,kind='edit26'),audio=[dict(index=self.audio_index)])
            graph=ts_filter_graph(plan,'','', '25',self.stream)
            graph=graph.replace('[tsvideo]','[tsvideo_unused]')+';[tsvideo_unused]nullsink'
            audio=audio_common+['-filter_complex',graph,'-map','[tsaudio0]','-vn','-sn','-ac','2','-ar','48000','-f','s16le','pipe:1']
            audio_proc=subprocess.Popen(audio,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,**process_options());self.processes.append(audio_proc)
            def fill():
                try:
                    while not self.cancel.is_set():
                        block=audio_proc.stdout.read(8192)
                        if not block:break
                        while not self.cancel.is_set():
                            try:pcm.put(block,timeout=.05);break
                            except queue.Full:pass
                finally:audio_done.set()
            threading.Thread(target=fill,daemon=True).start()
            first=pcm.get(timeout=15);leftover.extend(first)
            def audio_generator():
                requested=yield b''
                while not self.cancel.is_set():
                    size=requested*4
                    while len(leftover)<size and not (audio_done.is_set() and pcm.empty()):
                        try:leftover.extend(pcm.get(timeout=.05))
                        except queue.Empty:
                            if self.cancel.is_set():return
                    chunk=bytes(leftover[:size]);del leftover[:size]
                    if len(chunk)<size:chunk+=bytes(size-len(chunk))
                    self.played+=requested
                    requested=yield chunk
            gen=audio_generator();next(gen)
            options=dict(output_format=miniaudio.SampleFormat.SIGNED16,nchannels=2,sample_rate=48000,buffersize_msec=80)
            if self.null_audio:options['backends']=[miniaudio.Backend.NULL]
            self.device=miniaudio.PlaybackDevice(**options);self.device.start(gen)
        clock=time.monotonic();header=f'P6\n{width} {height}\n255\n'.encode()
        for stamp,relative in selected:
            if self.cancel.is_set():break
            frame=read_exact26(vp.stdout,width*height*3)
            if len(frame)!=width*height*3:break
            while not self.cancel.is_set():
                elapsed=max(0,self.played/48000-.08) if self.device else time.monotonic()-clock
                if relative<=elapsed+.012:break
                self.cancel.wait(min(.02,relative-elapsed))
            if self.cancel.is_set():break
            if self.events.qsize()<4:self.events.put(('play_frame',(self.cancel,stamp,header+frame)))


class EditWindow26:
    def __init__(self,app,entry,ffmpeg,ffprobe,tab=0,working_range=None):
        self.app=app;self.entry=entry;self.path=entry['path'];self.ffmpeg=ffmpeg;self.ffprobe=ffprobe
        self.settings=entry_settings(app.collect_settings(),entry);self.stream=self.settings['VIDEO_STREAM']
        self.signature=ts_signature(self.path);old=normalise_ts_repair(entry.get('ts_repair'))
        if old.get('source') and old['source']!=self.signature:old={}
        self.draft=normalise_ts_repair(dict(old,kind='edit26',source=self.signature,mode='cut',enabled=True))
        if working_range is False:self.draft.pop('range',None)
        elif working_range is not None:self.draft['range']=list(working_range)
        self.undo=self.draft.get('history',[]);self.redo=self.draft.get('redo',[])
        self.index=None;self.closed=False;self.cancel=threading.Event();self.frame_cancel=threading.Event();self.player_cancel=threading.Event()
        self.events=queue.Queue();self.threads=[];self.player=None;self.playing=False;self.proxy=None
        self.position=0.;self.a=0.;self.b=0.;self.zoom=60.;self.center=0.;self.photos=[];self.frame_cache=collections.OrderedDict();self.request_id=0;self.pending=None;self.frame_running=False;self.scrubber=None;self.dragging=False;self.shown_stamp=None
        self.window=app._modal('Montaż i analiza • '+Path(self.path).name,'1280x780');app._ts_window=self
        w=min(1280,self.window.winfo_screenwidth()-45);h=min(780,self.window.winfo_screenheight()-70)
        self.window.geometry(f'{w}x{h}');self.window.minsize(min(w,920),min(h,640))
        self.status=tk.StringVar(value='Indeksuję rzeczywiste klatki. Można anulować bez zmiany pliku.')
        self.index_progress_state=IndexProgress269().update(stage='starting');self.index_bar_mode=None
        self.clock=tk.StringVar(value='00:00:00.000');self.preview_time=tk.StringVar(value='Podgląd czasu odtwarzania');self.summary=tk.StringVar();self.marker=tk.StringVar()
        self.automatic=tk.BooleanVar(value=self.draft.get('automatic',False));self.enabled=tk.BooleanVar(value=self.draft.get('enabled',True))
        self.start_text=tk.StringVar(value='00:00:00.000');self.end_text=tk.StringVar(value='00:00:00.000');self.seek_text=tk.StringVar(value='00:00:00.000')
        self._layout(tab);self.window.protocol('WM_DELETE_WINDOW',self.close);self.window.bind('<KeyPress>',self.key)
        self.window.bind('<Control-z>',lambda e:self.history(False) if not self.typing(e) else None)
        self.window.bind('<Control-y>',lambda e:self.history(True) if not self.typing(e) else None)
        self.window.grab_set();self.window.after(40,self.poll);self.worker(self.load)
    def worker(self,fn):
        t=threading.Thread(target=fn,daemon=True);self.threads.append(t);t.start()
    def _layout(self,tab):
        body=ttk.Frame(self.window,padding=8,style='Panel.TFrame');body.pack(fill='both',expand=True)
        body.columnconfigure(0,weight=1);body.rowconfigure(1,weight=1)
        title=ttk.Label(body,text=Path(self.path).name,style='Section.TLabel',anchor='w')
        title.grid(row=0,column=0,sticky='ew',pady=(0,4))
        self.tabs=ttk.Notebook(body);self.tabs.grid(row=1,column=0,sticky='nsew')
        self.edit_page=ttk.Frame(self.tabs,padding=6,style='Panel.TFrame')
        self.tabs.add(self.edit_page,text='  Montaż i wycinanie  ')
        self.analysis_page=ScrollPage(self.tabs,'  Analiza i naprawa  ');analysis=self.analysis_page.body;self.tabs.select(tab)
        edit=self.edit_page;edit.columnconfigure(0,weight=3,minsize=470,uniform='editor');edit.columnconfigure(1,weight=2,minsize=370,uniform='editor');edit.rowconfigure(0,weight=1)
        left=ttk.Frame(edit);left.grid(row=0,column=0,sticky='nsew',padx=(0,10));left.columnconfigure(0,weight=1);left.rowconfigure(0,weight=1)
        right=ttk.Frame(edit);right.grid(row=0,column=1,sticky='nsew');right.columnconfigure(0,weight=1);right.rowconfigure(5,weight=1)
        self.window.bind('<MouseWheel>',self.scroll_page);self.window.bind('<Button-4>',lambda e:self.scroll_page(e,-1));self.window.bind('<Button-5>',lambda e:self.scroll_page(e,1))
        preview_area=ttk.Frame(left);preview_area.grid(row=0,column=0,sticky='nsew')
        make_precision_preview262(self,preview_area)
        transport=ttk.Frame(left);transport.grid(row=2,column=0,sticky='ew')
        for column in range(5):transport.columnconfigure(column,weight=1)
        self.home_button=ttk.Button(transport,text='Home |◀',command=lambda:self.jump_edge(False),width=0,style='Compact.TButton')
        self.home_button.grid(row=0,column=0,sticky='ew',padx=(0,3))
        ttk.Button(transport,text='◀ Klatka',command=lambda:self.step(-1),width=0,style='Compact.TButton').grid(row=0,column=1,sticky='ew',padx=3)
        self.play_button=ttk.Button(transport,text='▶ Odtwórz / pauza',command=self.play,width=0,style='Compact.TButton');self.play_button.grid(row=0,column=2,sticky='ew',padx=3)
        ttk.Button(transport,text='Klatka ▶',command=lambda:self.step(1),width=0,style='Compact.TButton').grid(row=0,column=3,sticky='ew',padx=3)
        self.end_button=ttk.Button(transport,text='End ▶|',command=lambda:self.jump_edge(True),width=0,style='Compact.TButton')
        self.end_button.grid(row=0,column=4,sticky='ew',padx=(3,0))
        seek=ttk.Frame(left);seek.grid(row=3,column=0,sticky='ew',pady=3);seek.columnconfigure(0,weight=1)
        ttk.Label(seek,textvariable=self.clock,style='Section.TLabel').grid(row=0,column=0,sticky='w')
        seek_field=ttk.Entry(seek,textvariable=self.seek_text,width=14);seek_field.grid(row=0,column=1,padx=4);seek_field.bind('<Return>',lambda e:self.seek_entry())
        ttk.Button(seek,text='Idź do',command=self.seek_entry,width=0,style='Compact.TButton').grid(row=0,column=2)
        precision=ttk.Frame(left);precision.grid(row=4,column=0,sticky='ew');precision_controls262(self,precision)
        self.slider=ttk.Scale(left,from_=0,to=1,command=self.scrub);self.slider.grid(row=5,column=0,sticky='ew')
        self.slider.bind('<ButtonPress-1>',lambda e:begin_scrub261(self,e));self.slider.bind('<ButtonRelease-1>',lambda e:finish_scrub261(self,e))
        self.timeline_thumbs=tk.BooleanVar(value=self.window.winfo_screenheight()>=850 and not self.draft.get('range'))
        self.timeline=themed(tk.Canvas(left,height=132 if self.timeline_thumbs.get() else 80,highlightthickness=0),background='FIELD');self.timeline.grid(row=6,column=0,sticky='ew',pady=3)
        self.timeline.bind('<Configure>',lambda e:self.draw());self.timeline.bind('<Button-1>',self.timeline_click);self.timeline.bind('<B1-Motion>',self.timeline_click);self.timeline.bind('<ButtonRelease-1>',lambda e:finish_scrub261(self,e))
        self.timeline.bind('<MouseWheel>',self.wheel);self.timeline.bind('<Button-4>',lambda e:self.zoom_by(.5));self.timeline.bind('<Button-5>',lambda e:self.zoom_by(2))
        markers=ttk.Frame(left);markers.grid(row=7,column=0,sticky='ew',pady=(1,4));markers.columnconfigure((0,1),weight=1,uniform='ab')
        self.mark_a_button=ttk.Button(markers,text='Zaznacz A',command=lambda:self.mark('a'),width=0,style='Accent.TButton')
        self.mark_a_button.grid(row=0,column=0,sticky='ew',padx=(0,3))
        self.mark_b_button=ttk.Button(markers,text='Zaznacz B',command=lambda:self.mark('b'),width=0,style='Accent.TButton')
        self.mark_b_button.grid(row=0,column=1,sticky='ew',padx=(3,0))
        tools=ttk.Frame(left);tools.grid(row=8,column=0,sticky='ew');tools.columnconfigure(2,weight=1)
        for column,(label,fn) in enumerate([('Zostaw od A',self.trim_start),('Zostaw do B',self.trim_end)]):
            ttk.Button(tools,text=label,command=fn,width=0,style='Compact.TButton').grid(row=0,column=column,padx=(0,4),sticky='w')
        ttk.Checkbutton(tools,text='Miniatury osi',variable=self.timeline_thumbs,command=self.toggle_timeline_thumbs).grid(row=0,column=2,sticky='w',padx=4)
        zoom=ttk.Frame(tools);zoom.grid(row=0,column=3,sticky='e')
        for label,fn in [('−',lambda:self.zoom_by(2)),('+',lambda:self.zoom_by(.5)),('Całość',self.zoom_full)]:
            ttk.Button(zoom,text=label,command=fn,width=0,style='Compact.TButton').pack(side='left',padx=(3,0))
        shortcuts=ttk.Label(left,text='←/→ klatki • Shift: 1 s • Ctrl: 5 s • I/O: A/B',style='Muted.TLabel')
        shortcuts.grid(row=9,column=0,sticky='ew',pady=(3,0));left.bind('<Configure>',lambda e:shortcuts.configure(wraplength=max(200,e.width-4)))
        ttk.Label(right,text='Wycięcia — od początku filmu',style='Section.TLabel').grid(row=0,column=0,sticky='ew',pady=(0,4))
        fields=ttk.Frame(right);fields.grid(row=1,column=0,sticky='ew');fields.columnconfigure(1,weight=1)
        for row,(label,variable,key) in enumerate([('Od (A)',self.start_text,'a'),('Do (B)',self.end_text,'b')]):
            ttk.Label(fields,text=label+':').grid(row=row,column=0,sticky='w',padx=(0,5))
            field=ttk.Entry(fields,textvariable=variable,width=14);field.grid(row=row,column=1,sticky='ew',pady=2);field.bind('<Return>',lambda e:self.add_time_range())
            ttk.Button(fields,text='Z podglądu ('+('I' if key=='a' else 'O')+')',command=lambda k=key:self.mark(k),width=0).grid(row=row,column=2,sticky='ew',padx=(5,0))
        add=ttk.Frame(right);add.grid(row=2,column=0,sticky='ew',pady=4);add.columnconfigure((0,1),weight=1)
        ttk.Button(add,text='✂ Dodaj A–B / Od–Do',command=self.add_time_range,style='Accent.TButton',width=0).grid(row=0,column=0,sticky='ew',padx=(0,4))
        ttk.Button(add,text='Zmień zaznaczone',command=self.change_time_range,width=0).grid(row=0,column=1,sticky='ew')
        hint=ttk.Label(right,text='Od: pierwsza usuwana klatka. Do: pierwsza zachowana po reklamie. Czas: GG:MM:SS.mmm.',style='Muted.TLabel')
        hint.grid(row=3,column=0,sticky='ew',pady=(0,4));right.bind('<Configure>',lambda e:hint.configure(wraplength=max(200,e.width-4)))
        ttk.Label(right,text='Zaznacz ✓, aby wyciąć blok.').grid(row=4,column=0,sticky='w')
        table_area=ttk.Frame(right);table_area.grid(row=5,column=0,sticky='nsew');table_area.columnconfigure(0,weight=1);table_area.rowconfigure(0,weight=1)
        ttk.Style(self.window).configure('EditCuts.Treeview',font=('Segoe UI' if os.name=='nt' else 'DejaVu Sans',9),rowheight=26)
        self.table=ttk.Treeview(table_area,columns=('a','b','len','reason'),show='tree headings',height=5,selectmode='extended',style='EditCuts.Treeview')
        self.table.heading('#0',text='✓');self.table.column('#0',width=28,stretch=False)
        for key,label,width in [('a','Od ↑',104),('b','Do',104),('len','Długość',104),('reason','Uwagi',130)]:
            self.table.heading(key,text=label);self.table.column(key,width=width,minwidth=width if key!='reason' else 70,stretch=key=='reason')
        self.table.grid(row=0,column=0,sticky='nsew');self.table.bind('<Button-1>',self.toggle);self.table.bind('<<TreeviewSelect>>',self.selected)
        table_bar=ttk.Scrollbar(table_area,orient='vertical',command=self.table.yview);table_bar.grid(row=0,column=1,sticky='ns');self.table.configure(yscrollcommand=table_bar.set)
        table_horizontal=ttk.Scrollbar(table_area,orient='horizontal',command=self.table.xview);table_horizontal.grid(row=1,column=0,sticky='ew');self.table.configure(xscrollcommand=table_horizontal.set)
        self.table_area=table_area
        for row,actions in [(6,[('Usuń blok',self.delete),('Cofnij',lambda:self.history(False)),('Ponów',lambda:self.history(True))]),(7,[('Odtwórz łączenie',self.join),('Klatki łączenia',self.join_stills),('Lekki podgląd',self.make_proxy)])]:
            buttons=ttk.Frame(right);buttons.grid(row=row,column=0,sticky='ew',pady=(4,0));buttons.columnconfigure((0,1,2),weight=1)
            for column,(label,fn) in enumerate(actions):ttk.Button(buttons,text=label,command=fn,width=0,style='Compact.TButton').grid(row=0,column=column,sticky='ew',padx=(0,4) if column<2 else 0)
        ttk.Label(analysis,text='Analiza wybranego zakresu' if self.draft.get('range') else 'Analiza całego nagrania',style='Section.TLabel').pack(anchor='w')
        ttk.Label(analysis,text='Zakres analizy jest podany w raporcie. TS, MKV i MP4. Odczyt rzeczywistych PTS oraz dekodowanie obrazu i audio. Przerwa może oznaczać także poprawny VFR; sprawdź podgląd przed usunięciem.',wraplength=1000).pack(anchor='w',pady=7)
        row=ttk.Frame(analysis);row.pack(fill='x')
        ttk.Button(row,text='Powtórz analizę tego zakresu',command=self.rescan).pack(side='left')
        ttk.Button(row,text='Dodaj propozycje cięć do listy',command=self.proposals).pack(side='left',padx=8)
        ttk.Button(row,text='Zapisz raport JSON',command=self.report).pack(side='left')
        ttk.Checkbutton(analysis,text='Naprawa automatyczna: pomijaj potwierdzone uszkodzone klatki; zachowaj wspólny zegar i dobre audio',variable=self.automatic).pack(anchor='w',pady=14)
        ttk.Label(analysis,text='Większe usunięcia wymagają zaznaczenia przedziału i zgody przy zapisie. Drobne utraty klatek nie przesuwają poprawnego SRT. Korekta czasów nie dowodzi zgodności treści z dialogiem.',wraplength=1000).pack(anchor='w',pady=4)
        self.report_text=tk.Text(analysis,height=16,wrap='word',bg='#131d2e',fg='#e7edf5',insertbackground='white',relief='flat',padx=12,pady=10)
        self.report_text.pack(fill='both',expand=True,pady=10);themed(self.report_text,background='FIELD',foreground='FG',insertbackground='FG')
        footer=ttk.Frame(body);footer.grid(row=2,column=0,sticky='ew',pady=(4,0));footer.columnconfigure(1,weight=1)
        ttk.Checkbutton(footer,text='Stosuj montaż i naprawę',variable=self.enabled,command=self.refresh).grid(row=0,column=0,sticky='w',padx=(0,12))
        ttk.Label(footer,textvariable=self.summary,style='Section.TLabel').grid(row=0,column=1,sticky='w')
        status_area=ttk.Frame(body,style='Panel.TFrame');status_area.grid(row=3,column=0,sticky='ew',pady=2);status_area.columnconfigure(0,weight=1)
        status=themed(tk.Label(status_area,textvariable=self.status,anchor='w',justify='left',height=2),background='PANEL',foreground='MUTED')
        status.grid(row=0,column=0,sticky='ew');body.bind('<Configure>',lambda e:status.configure(wraplength=max(300,e.width-20)))
        ttk.Style(self.window).configure('Index269.Horizontal.TProgressbar',thickness=6)
        self.index_bar=ttk.Progressbar(status_area,orient='horizontal',maximum=100,style='Index269.Horizontal.TProgressbar')
        self.index_bar.grid(row=1,column=0,sticky='ew',pady=(0,2))
        row=ttk.Frame(body);row.grid(row=4,column=0,sticky='ew')
        ttk.Button(row,text='Eksportuj tylko SRT…',command=self.export).pack(side='left')
        self.save_button=ttk.Button(row,text='Zapisz i zamknij',command=self.save,style='Accent.TButton');self.save_button.pack(side='right')
        ttk.Button(row,text='Anuluj',command=self.close).pack(side='right',padx=8)
        self.thumb_cache={};self.thumb_pending=False;self.thumb_generation=0;self.thumb_photos=[]
        install_precision_keys262(self)
        self.show_index_progress269(self.index_progress_state)
    def scroll_page(self,e,direction=None):
        if self.tabs.index('current')==0 or e.widget==self.timeline or self.typing(e):return
        self.analysis_page.canvas.yview_scroll(direction if direction is not None else (-1 if e.delta>0 else 1),'units');return 'break'
    def jump_edge(self,last=False):
        if self.index and self.index.times:
            self.seek(self.index.times[-1] if last else self.index.times[0])
            self.timeline.focus_set()
        else:self.status.set('Poczekaj na odczyt indeksu klatek filmu.')
    def toggle_timeline_thumbs(self):
        self.timeline.configure(height=132 if self.timeline_thumbs.get() else 80)
        self.draw()
    def load(self,force=False):
        try:
            index=FrameIndex26.load(self.ffprobe,self.path,self.stream,self.cancel,force=force,progress=lambda data:self.events.put(('index_progress',data)),working_range=self.draft.get('range'))
            self.events.put(('index',index))
        except InterruptedError:pass
        except Exception as exc:self.events.put(('error',str(exc)))
    def rescan(self):
        if not self.index:return
        self.pause();self.index=None;self.show_index_progress269(IndexProgress269().update(stage='starting'));self.worker(lambda:self.load(True))
    def show_index_progress269(self,data):
        self.index_progress_state=data;self.status.set(index_progress_text269(data));self.index_bar.grid()
        mode='indeterminate' if data['fraction'] is None else 'determinate'
        if mode!=self.index_bar_mode:
            self.index_bar.stop();self.index_bar.configure(mode=mode);self.index_bar_mode=mode
            if mode=='indeterminate':self.index_bar.start(45)
        if mode=='determinate':self.index_bar.configure(value=data['fraction']*100)
        if data['stage'] in ('done','cached'):self.index_bar.stop()
    def stop_index_progress269(self):
        self.index_bar.stop();self.index_bar.grid_remove()
    def refresh(self):
        # Przenosimy istniejące wiersze zamiast je odtwarzać: zaznaczenie,
        # fokus i tożsamość bloku pozostają poprawne po zmianie kolejności.
        ordered=sorted(self.draft['cuts'],key=lambda c:(c['start'],c['end']))
        present=set(self.table.get_children());wanted={c['id'] for c in ordered}
        removed=present-wanted
        if removed:self.table.delete(*removed)
        for position,c in enumerate(ordered):
            values=dict(text='☑' if c['enabled'] else '☐',values=(edit_time261(c['start']),edit_time261(c['end']),edit_time261(c['end']-c['start']),c['reason']))
            if c['id'] in present:self.table.item(c['id'],**values)
            else:self.table.insert('','end',iid=c['id'],**values)
            self.table.move(c['id'],'',position)
        # Zdarzenie wyboru po odświeżeniu nie powinno przewijać podglądu.
        self._cut_selection=tuple(self.table.selection())
        cuts=ts_active_cuts(self.value());duration=self.index.duration-(self.index.times[0] if self.index.data.get('working_range') else 0) if self.index else 0
        if self.index and self.index.data.get('working_range'):
            cuts=[(max(a,self.index.times[0]),min(b,self.index.duration)) for a,b in cuts if b>self.index.times[0] and a<self.index.duration]
        self.summary.set(f'{len(cuts)} cięć • usunięte '+edit_time261(sum(b-a for a,b in cuts))+' • wynik '+edit_time261(max(0,duration-sum(b-a for a,b in cuts))))
        self.marker.set('Od (A): '+edit_time261(self.a)+'   Do (B): '+edit_time261(self.b))
        self.draw()
    def value(self):
        value=normalise_ts_repair(dict(self.draft,enabled=self.enabled.get(),mode='cut',automatic=self.automatic.get(),history=self.undo[-30:],redo=self.redo[-30:]))
        value['cuts'].sort(key=lambda c:(c['start'],c['end']))
        return value
    def checkpoint(self):
        self.undo.append(copy.deepcopy(self.draft['cuts']));self.undo=self.undo[-30:];self.redo.clear()
    def history(self,redo=False):
        source,target=(self.redo,self.undo) if redo else (self.undo,self.redo)
        if source:
            selected=self.table.selection()
            before=next(((c['start'],c['end']) for c in self.draft['cuts'] if selected and c['id']==selected[0]),None)
            target.append(copy.deepcopy(self.draft['cuts']));self.draft['cuts']=source.pop()
            after=next(((c['start'],c['end']) for c in self.draft['cuts'] if selected and c['id']==selected[0]),None)
            if after is not None and before!=after:
                self.a,self.b=after
                self.start_text.set(edit_time261(self.a));self.end_text.set(edit_time261(self.b))
            self.refresh()
        return 'break'
    def typing(self,event):return event.widget.winfo_class() in ('Entry','TEntry','Text','Spinbox','TSpinbox','TCombobox')
    def key(self,e):
        if self.typing(e):return
        if e.keysym in ('Left','Right'):
            sign=1 if e.keysym=='Right' else -1
            if e.state&4:self.seek(self.position+5*sign)
            elif e.state&1:self.seek(self.position+sign)
            else:self.step(sign)
        elif e.keysym=='space':self.play()
        elif e.keysym.lower()=='i':self.mark('a')
        elif e.keysym.lower()=='o':self.mark('b')
        elif e.keysym=='Delete':self.delete()
        else:return
        return 'break'
    def set_ab(self):
        if not self.index:return
        try:
            self.a=self.index.snap(seconds(self.start_text.get()));self.b=self.index.snap(seconds(self.end_text.get()));self.refresh()
        except ValueError as exc:self.status.set(str(exc))
    def mark(self,key):
        setattr(self,key,self.position);self.start_text.set(edit_time261(self.a));self.end_text.set(edit_time261(self.b));self.refresh()
    def add_span(self,a,b,reason='Ręczny montaż'):
        if not self.index:return
        a=self.index.snap(a);b=self.index.snap(b)
        if b<=a:self.status.set('Koniec B musi być późniejszy od A.');return
        self.checkpoint();self.draft['cuts'].append(dict(id=uuid.uuid4().hex,start=a,end=b,enabled=True,reason=reason,confidence='ręczny'));self.refresh()
    def add(self):self.add_span(self.a,self.b)
    def trim_start(self):self.add_span(0,self.a,'Usuń początek')
    def trim_end(self):
        if self.index:self.add_span(self.b,self.index.duration,'Usuń koniec')
    def delete(self):
        ids=set(self.table.selection())
        if ids:self.checkpoint();self.draft['cuts']=[c for c in self.draft['cuts'] if c['id'] not in ids];self.refresh()
    def toggle(self,e):
        if self.table.identify_region(e.x,e.y)=='tree':
            iid=self.table.identify_row(e.y)
            if iid:
                self.checkpoint()
                for c in self.draft['cuts']:
                    if c['id']==iid:c['enabled']=not c['enabled']
                self.refresh();return 'break'
    def selected(self,e=None):
        ids=tuple(self.table.selection())
        if ids==getattr(self,'_cut_selection',None):return
        self._cut_selection=ids
        c=next((c for c in self.draft['cuts'] if ids and c['id']==ids[0]),None)
        if c:self.a=c['start'];self.b=c['end'];self.start_text.set(edit_time261(self.a));self.end_text.set(edit_time261(self.b));self.marker.set('Od (A): '+edit_time261(self.a)+'   Do (B): '+edit_time261(self.b));self.seek(self.a)
    def seek_entry(self):
        try:self.seek(parse_edit_time261(self.seek_text.get()))
        except ValueError as exc:self.status.set(str(exc))
    def scrub(self,value):
        if self.index and not getattr(self,'setting_slider',False):self.seek(float(value),dragging=self.dragging)
    def step(self,direction):
        if self.index:self.seek(self.index.previous(self.position) if direction<0 else self.index.next(self.position))
    def seek(self,t):
        if not self.index:return
        self.pause();self.position=self.index.snap(max(0,min(self.index.duration,t)));self.center=self.position
        self.clock.set(f'{self.position:.6f} s');self.seek_text.set(f'{self.position:.6f}');self.draw()
        self.setting_slider=True;self.slider.set(self.position);self.setting_slider=False
        self.request_id+=1;self.pending=(self.request_id,self.position)
        if not self.frame_running:self.request_frame()
    def request_frame(self):
        if self.pending is None or self.closed:return
        token,position=self.pending;self.pending=None;self.frame_running=True
        def read():
            try:
                if position in self.frame_cache:data=self.frame_cache[position]
                else:
                    # preview_frame używa wejściowego seek z zapasem, potem dokładnego trim.
                    frame_time=min(position,self.index.times[-1])
                    data=preview_frame(self.ffmpeg,self.path,self.stream,frame_time,bounds=(800,240),cancel=self.frame_cancel)['png']
                    self.frame_cache[position]=data
                    while len(self.frame_cache)>40:self.frame_cache.popitem(last=False)
                self.events.put(('frame',(token,data)))
            except Exception as exc:self.events.put(('frame_error',(token,str(exc))))
        self.worker(read)
    def draw(self):
        if not hasattr(self,'timeline') or not self.index:return
        c=self.timeline;c.delete('all');width=max(10,c.winfo_width());low=self.index.times[0] if self.index.data.get('working_range') else 0;lo=max(low,self.center-self.zoom/2);hi=min(self.index.duration,lo+self.zoom)
        lo=max(low,hi-self.zoom);self.view=(lo,hi);span=max(.000001,hi-lo)
        x=lambda t:(t-lo)/span*width
        c.create_rectangle(0,23,width,55,fill='#285c4b',outline='')
        for a,b in ts_active_cuts(self.value()):
            if a<hi and b>lo:c.create_rectangle(max(0,x(a)),23,min(width,x(b)),55,fill='#a64350',outline='')
        # Przybliżenie do pojedynczych klatek używa prawdziwych PTS, także VFR.
        if span/self.index.step<=220:
            first=bisect.bisect_left(self.index.times,lo)
            for stamp in self.index.times[first:first+225]:
                if stamp>hi:break
                c.create_line(x(stamp),23,x(stamp),55,fill='#9bc9b1')
        for t,label,color in [(self.a,'A','#6ee7b7'),(self.b,'B','#fbbf24'),(self.position,'','#e9f1ff')]:
            if lo<=t<=hi:c.create_line(x(t),18,x(t),60,fill=color,width=2);c.create_text(x(t),9,text=label,fill=color)
        divisions=max(1,min(5,width//130-1))
        for j in range(divisions+1):
            t=lo+span*j/divisions;anchor='w' if j==0 else 'e' if j==divisions else 'center'
            c.create_text(4 if j==0 else width-4 if j==divisions else x(t),71,text=edit_time261(t,span<30),anchor=anchor,fill=UI_COLORS['MUTED'])
        self.draw_thumbs(lo,hi,width);draw_edit_cursor261(self)
    def timeline_click(self,e):
        if self.index:
            lo,hi=self.view;self.seek(lo+e.x/max(1,self.timeline.winfo_width())*(hi-lo))
    def wheel(self,e):self.zoom_by(.5 if e.delta>0 else 2);return 'break'
    def zoom_by(self,factor):
        if self.index:self.zoom=max(self.index.step*5,min(self.index.duration,self.zoom*factor));self.draw()
    def zoom_full(self):
        if self.index:
            low=self.index.times[0] if self.index.data.get('working_range') else 0
            self.zoom=self.index.duration-low;self.center=(self.index.duration+low)/2;self.draw()
    def pause(self):
        self.player_cancel.set()
        if self.player:self.player.close();self.player=None
        self.playing=False;self.play_button.configure(text='▶ Odtwórz / pauza')
    def play(self,kept=None):
        if not self.index:return
        if self.playing:self.pause();return
        try:import miniaudio
        except ImportError:self.status.set('Odtwarzanie z audio wymaga: pip install miniaudio==1.71');return
        self.frame_cancel.set();self.frame_cancel=threading.Event();self.player_cancel=threading.Event();self.playing=True
        self.play_button.configure(text='❚❚ Pauza')
        spans=kept or ts_keep_ranges(ts_active_cuts(self.value()),self.position,self.index.duration)
        if not spans:self.pause();return
        playback_cancel=self.player_cancel
        def start():
            try:
                info=media_tracks(self.ffprobe,self.path,playback_cancel)
                if playback_cancel.is_set():return
                plan=resolve_media_plan(self.ffprobe,self.path,self.settings,probed=info)
                audio=plan['audio'][0]['index'] if plan['audio'] else None
                self.player=PreviewPlayer26(self.ffmpeg,self.path,self.index,self.stream,spans,self.events,playback_cancel,self.proxy,audio)
                self.player.run()
            except Exception as exc:self.events.put(('error',str(exc)));self.events.put(('play_end',playback_cancel))
        self.worker(start)
    def join(self):
        if not self.index:return
        self.pause();cuts=ts_active_cuts(self.value());cut=next(((a,b) for a,b in cuts if abs(a-self.a)<.001),None)
        if not cut:self.status.set('Wybierz aktywny blok z listy, aby obejrzeć łączenie.');return
        a,b=cut;kept=ts_keep_ranges(cuts,max(0,a-3),min(self.index.duration,b+3))
        kept=[(self.index.snap(x),self.index.snap(y)) for x,y in kept if y>x]
        if kept:self.play(kept)
    def join_stills(self):
        if not self.index:return
        before=self.index.previous(self.a);after=self.index.snap(self.b)
        win=tk.Toplevel(self.window);win.title('Ostatnia zachowana / pierwsza zachowana klatka');win.transient(self.window)
        labels=[]
        for title in ('Przed: '+edit_time261(before),'Po: '+edit_time261(after)):
            p=ttk.Frame(win,padding=8);p.pack(side='left');ttk.Label(p,text=title).pack();label=ttk.Label(p,text='Pobieram…');label.pack();labels.append(label)
        def load():
            try:
                data=[preview_frame(self.ffmpeg,self.path,self.stream,t,bounds=(480,280),cancel=self.cancel)['png'] for t in (before,after)]
                self.events.put(('join_stills',(win,labels,data)))
            except Exception as exc:self.events.put(('error',str(exc)))
        self.worker(load)
    def make_proxy(self):
        if not self.index:return
        self.status.set('Tworzę opcjonalny podgląd 720p. Końcowa konwersja zawsze użyje oryginału.')
        path=self.app.session_dir/(uuid.uuid4().hex+'.mkv')
        def make():
            try:
                preview_command([self.ffmpeg,'-v','error','-nostdin','-i',self.path,'-map',self.stream,'-map','0:a:0?',
                    '-vf',"scale='min(1280,iw)':-2",'-c:v','libx264','-preset','ultrafast','-crf','30','-fps_mode','vfr','-c:a','pcm_s16le',str(path)],self.cancel,timeout=None)
                self.events.put(('proxy',str(path)))
            except Exception as exc:self.events.put(('error',str(exc)))
        self.worker(make)
    def proposals(self):
        if not self.index:return
        self.checkpoint();existing={(c['start'],c['end']) for c in self.draft['cuts']}
        self.draft['cuts'].extend(c for c in self.index.proposals() if (c['start'],c['end']) not in existing)
        self.draft['cuts']=self.draft['cuts'][:200]
        self.refresh();self.status.set('Propozycje są odznaczone. Obejrzyj granice i zaznacz tylko potwierdzone usunięcia.')
    def report(self):
        if not self.index:return
        target=filedialog.asksaveasfilename(parent=self.window,defaultextension='.json',initialfile='Raport_montazu_2_6.json',filetypes=[('JSON','*.json')])
        if target:
            try:atomic_json(target,dict(version=APP_VERSION,source=self.signature,analysis=self.index.data['analysis'],edit=self.value()));self.status.set('Zapisano raport.')
            except OSError as exc:self.status.set(str(exc))
    def export(self):
        if self.index:
            try:
                selector=TrackSelector(self.app,[self.entry],self.ffmpeg,self.ffprobe,export_only=True,repair_override=self.value());selector._export_parent=self.window
            except Exception as exc:self.status.set(str(exc))
    def save(self):
        if not self.index:self.status.set('Poczekaj na indeks klatek.');return
        try:
            value=self.value();ts_timeline(self.path,value,self.index.duration)
            cuts=ts_active_cuts(value)
            if cuts:
                detail='\n'.join(edit_time261(a)+' → '+edit_time261(b)+'  (−'+edit_time261(b-a)+')' for a,b in cuts)
                if not messagebox.askyesno('Zatwierdź wycięcia',f'Wynik pominie te przedziały obrazu, audio i napisów:\n\n{detail}\n\nOryginał pozostaje bez zmian. Zastosować przy konwersji?',parent=self.window):return
            self.app._checkpoint_queue();self.entry.update(ts_repair=value,status='waiting',output='',message='');self.app._queue_changed()
            self.app._log('Zapisano montaż dla „'+Path(self.path).name+'”. Bez pośredniego przekodowywania fragmentów.');self.close()
        except (ValueError,OSError) as exc:self.status.set(str(exc))
    def poll(self):
        if self.closed:return
        for _ in range(40):
            try:kind,data=self.events.get_nowait()
            except queue.Empty:break
            if kind in ('error','status'):
                self.status.set(data)
                if kind=='error' and self.index is None:self.stop_index_progress269()
            elif kind=='index_progress':self.show_index_progress269(data)
            elif kind=='index':
                self.index=data;self.draft.update(analysis=data.data['analysis'],bad_frames=data.data['bad'])
                for cut in self.draft['cuts']:
                    if data.data.get('working_range') and (cut['start']<data.times[0] or cut['end']>data.duration):continue
                    cut['start']=data.snap(cut['start']);cut['end']=data.snap(cut['end'])
                self.draft['cuts']=[c for c in self.draft['cuts'] if c['end']>c['start']]
                if data.data.get('working_range'):self.draft['range']=[data.times[0],data.duration]
                self.a=data.times[0];self.slider.configure(from_=data.times[0] if data.data.get('working_range') else 0,to=data.duration);self.zoom_full();self.b=data.duration
                self.start_text.set(edit_time261(self.a));self.end_text.set(edit_time261(self.b))
                self.report_text.delete('1.0','end');self.report_text.insert('1.0',json.dumps(data.data['analysis'],ensure_ascii=False,indent=2))
                self.stop_index_progress269()
                cached=self.index_progress_state.get('stage')=='cached';frames=f'{len(data.times):,}'.replace(',',' ')
                ready='Indeks z pamięci podręcznej' if cached else 'Indeks gotowy'
                if cached:ready+={'full':' • pełny indeks filmu','subset':' • większy zakres'}.get(self.index_progress_state.get('cache_source'),'')
                elapsed=format_remaining(self.index_progress_state.get('elapsed',0))
                self.status.set(ready+' • 100% • '+frames+' klatek • czas: '+elapsed+'\n'+('Zakres: '+edit_time261(data.times[0])+' – ' if data.data.get('working_range') else 'Film: ')+edit_time261(data.duration)+'. Czasy Od i Do odnoszą się do oryginału.');self.refresh();self.seek(data.times[0])
            elif kind in ('frame','frame_error'):
                token,payload=data;self.frame_running=False
                if token==self.request_id and not self.playing:
                    if kind=='frame':
                        try:self.image=tk.PhotoImage(data=payload);self.preview.configure(image=self.image,text='')
                        except tk.TclError as exc:self.status.set(str(exc))
                    else:self.status.set(payload)
                if self.pending:self.request_frame()
            elif kind=='scrub_frame':
                generation,requested,stamp,ppm=data
                if generation==self.request_id and not self.playing:show_scrub261(self,stamp,ppm)
            elif kind=='neighbor_frames262':
                if not self.playing:neighbor_images262(self,*data)
            elif kind=='scrub_error':
                if not self.playing:self.preview_time.set('Podgląd: '+data)
            elif kind=='play_frame' and self.playing:
                token,self.position,ppm=data
                if token is not self.player_cancel:continue
                self.image=tk.PhotoImage(data=ppm,format='PPM').subsample(2,2);self.preview.configure(image=self.image,text='');self.shown_stamp=self.position
                update_edit_clock261(self)
                if not self.view[0]<=self.position<=self.view[1]:self.center=self.position;self.draw()
                else:draw_edit_cursor261(self)
                self.setting_slider=True;self.slider.set(self.position);self.setting_slider=False
            elif kind=='play_end' and data is self.player_cancel:self.player=None;self.playing=False;self.play_button.configure(text='▶ Odtwórz / pauza')
            elif kind=='thumbs':
                generation,items=data;self.thumb_pending=False
                for stamp,blob in items:self.thumb_cache[stamp]=blob
                self.draw()
            elif kind=='proxy':
                self.proxy=data
                if self.scrubber:self.scrubber.use_proxy(data)
                self.status.set('Podgląd 720p gotowy; montaż i wynik nadal korzystają z oryginału.')
            elif kind=='join_stills':
                win,labels,images=data
                if win.winfo_exists():
                    win.photos=[tk.PhotoImage(data=blob) for blob in images]
                    for label,photo in zip(labels,win.photos):label.configure(image=photo,text='')
        self.window.after(16,self.poll)
    def close(self):
        if self.closed:return
        self.stop_index_progress269()
        self.closed=True;self.cancel.set();self.frame_cancel.set();self.pause()
        if self.scrubber:self.scrubber.close()
        selector=self.app._track_selector
        if selector is not None and getattr(selector,'_export_parent',None)==self.window:selector.close()
        for worker in self.threads:worker.join(timeout=.2)
        self.app._ts_window=None;self.window.destroy()


def open_edit26(self,tab=0):
    if self.running:return
    if self._ts_window is not None:self._ts_window.window.lift();return self._ts_window
    entries=self._selected_entries()
    if not entries:messagebox.showinfo('Montaż','Zaznacz film w kolejce.');return
    try:
        self._configure_tools();return RangePicker2612(self,entries[0],executable('ffmpeg'),executable('ffprobe'),tab)
    except (ValueError,OSError) as exc:messagebox.showerror('Montaż',str(exc))

ConverterApp.open_ts_control=lambda self:open_edit26(self,1)

# Istniejący przycisk zachowuje położenie; obok pojawia się osobny Montaż.
_init_app25=ConverterApp.__init__
def init_app26(self,*args,**kwargs):
    _init_app25(self,*args,**kwargs)
    self.ts_button.configure(text='Analiza i naprawa…')
    self.edit26_button=ttk.Button(self.ts_button.master,text='✂  Montaż i wycinanie…',command=lambda:open_edit26(self,0))
    self.edit26_button.pack(anchor='w',before=self.ts_button,pady=(0,8));self.settings_widgets.append(self.edit26_button)
ConverterApp.__init__=init_app26




def draw_thumbs26(self,lo,hi,width):
    if not hasattr(self,'thumb_cache'):return
    if hasattr(self,'timeline_thumbs') and not self.timeline_thumbs.get():return
    stamps=[self.index.snap(lo+(hi-lo)*(i+.5)/6) for i in range(6)]
    self.thumb_photos=[];missing=[]
    for i,stamp in enumerate(stamps):
        if stamp in self.thumb_cache:
            if self.thumb_cache[stamp] is None:continue
            try:
                photo=tk.PhotoImage(data=self.thumb_cache[stamp]);self.thumb_photos.append(photo)
                self.timeline.create_image((i+.5)*width/6,107,image=photo)
            except tk.TclError:pass
        else:missing.append(stamp)
    if missing and not self.thumb_pending and not self.playing and not self.dragging:
        self.thumb_pending=True;self.thumb_generation+=1;generation=self.thumb_generation
        def fetch():
            items=[]
            for stamp in missing:
                if self.cancel.is_set():break
                try:items.append((stamp,preview_frame(self.ffmpeg,self.path,self.stream,min(stamp,self.index.times[-1]),bounds=(80,44),cancel=self.cancel)['png']))
                except Exception:items.append((stamp,None))
            self.events.put(('thumbs',(generation,items)))
        self.worker(fetch)
EditWindow26.draw_thumbs=draw_thumbs26


def verify_ts_result(ffprobe,path,timeline,audio_count):
    _verify_ts25(ffprobe,path,timeline,audio_count)
    if timeline.get('kind')!='edit26':return
    engine_event('stage',text='Pełna kontrola klatek, złączeń i wszystkich ścieżek audio',status='analysis')
    final=FrameIndex26.load(ffprobe,path,cancel=EngineSubtitleCancellation(),force=True)
    expected=timeline.get('expected_pts',[])
    require(len(expected)==len(final.times),f'Kontrola montażu: oczekiwano {len(expected)} klatek, otrzymano {len(final.times)}. Nie publikuję wyniku.')
    difference=max((abs(a-b) for a,b in zip(expected,final.times)),default=0)
    require(difference<=.003,f'Kontrola montażu: błąd PTS {difference:.6f} s, początek {final.times[:3]} / {expected[:3]}. Nie publikuję wyniku.')
    require(not final.data['analysis']['backwards'],'Kontrola montażu: niewiarygodne PTS wyniku.')
    require(not final.data['bad'] and not final.data['analysis']['messages'],'Kontrola montażu: błędy dekodowania wyniku. Nie publikuję wyniku.')
    joins=[]
    origin=ts_mapped_time(timeline['start'],timeline['cuts'])
    for a,b in timeline['cuts']:
        if not timeline['start']<a<timeline['end'] or b>=timeline['end']:continue
        stamp=ts_mapped_time(a,timeline['cuts'])-origin;pos=bisect.bisect_left(final.times,stamp-.002)
        joins.append(dict(time=stamp,previous=final.times[pos-1] if pos else None,
                          next=final.times[pos] if pos<len(final.times) else None,verified=True))
    audio=final.data['analysis']['audio']
    require(len(audio)>=audio_count,'Kontrola montażu: nie zdekodowano wszystkich wybranych ścieżek audio.')
    for sid,track in audio.items():
        if track['gaps']:
            a,b=track['gaps'][0]
            raise ValueError(f'Kontrola montażu: wykryto przerwę wewnątrz audio wyniku (strumień #{sid}, {edit_time261(a)}–{edit_time261(b)}, {(b-a)*1000:.0f} ms).')
    timeline['verification']=dict(frames=len(final.times),max_pts_error=difference,joins=joins,audio=audio,
        note='Pełne dekodowanie i kontrola czasu; zgodność mowy z treścią napisów wymaga oceny człowieka.')
    print(f'Kontrola montażu: {len(final.times)} klatek, {len(joins)} złączeń, {audio_count} ścieżek audio; brak dodatkowych / powielonych klatek.')



def packaged_edit26_test(paths,folder,report):
    ff,fp=paths['ffmpeg'],paths['ffprobe'];folder=Path(folder)/'montaz26';folder.mkdir()
    source=folder/'VFR_źródło.mkv';srt=folder/'zewnętrzne.srt'
    srt.write_text('1\n00:00:00,000 --> 00:00:00,080\nPoczątek\n\n2\n00:00:02,000 --> 00:00:02,600\nPrzez cięcie\n\n3\n00:00:04,000 --> 00:00:05,500\nPóźniejszy dialog\n',encoding='utf-8')
    preview_command([ff,'-v','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=25:duration=6',
        '-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=6','-f','lavfi','-i',
        'sine=frequency=880:sample_rate=48000:duration=6','-i',str(srt),'-map','0:v','-map','1:a','-map','2:a','-map','3:s',
        '-vf',"select='not(between(n,25,27))'",'-fps_mode','vfr','-c:v','libx264','-g','50','-c:a','pcm_s16le','-c:s','srt',str(source)],timeout=60)
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (source,srt)}
    index=FrameIndex26.load(fp,source,force=True)
    require(len(index.times)==147 and abs(index.snap(2.13)-2.12)<.000001,'Indeks VFR nie wskazuje rzeczywistych klatek.')
    require(index.previous(1.12)==.96 and index.next(.96)==1.12,'Nawigacja pomija rzeczywiste odstępy VFR.')
    report['checks'].append('Montaż: indeks rzeczywistych klatek VFR, dokładne granice, nawigacja i cache')
    repair=normalise_ts_repair(dict(kind='edit26',enabled=True,mode='cut',source=ts_signature(source),automatic=True,
        cuts=[dict(start=.12,end=.36,enabled=True),dict(start=2.12,end=2.48,enabled=True)],history=[[dict(start=0,end=.04,enabled=False)]]))
    require(normalise_ts_repair(json.dumps(repair))==repair,'Montaż utracił historię przy serializacji.')
    example=[(0,6),(730,760),(3000,3075),(5310,5700)]
    require(ts_mapped_time(5700,example)==5199,'Błędna długość przykładu 95 minut → 1:26:39.')
    clean,stats=remap_srt('1\n00:00:01,000 --> 00:00:03,000\nA\n\n2\n00:00:05,000 --> 00:00:08,000\nB\n\n3\n00:00:10,000 --> 00:00:13,000\nC\n',[(0,6)])
    cues=parse_srt_cues(clean);require([(a,b) for a,b,t in cues]==[(0,2),(4,7)],'Błąd wspólnej mapy SRT.')
    require(stats['deleted']==1 and stats['clipped']==1,'Brak pełnych statystyk SRT.')
    unchanged,local=repair_srt_local(clean,[]);require(parse_srt_cues(unchanged)==cues,'Utrata obrazu przesunęła dobre SRT.')
    shifted,local=repair_srt_local('1\n00:00:02,000 --> 00:00:03,000\nA\n',[(2.8,3.2)])
    require(local['shifted']==1 and abs(parse_srt_cues(shifted)[0][0]-2)<=1,'Brak lokalnej korekty ±1000 ms.')
    removed,local=repair_srt_local('1\n00:00:02,000 --> 00:00:03,000\nA\n',[(0,10)])
    require(not removed and local['deleted']==1,'Nieusuwalnego uszkodzonego wpisu nie odrzucono w całości.')
    report['checks'].append('Montaż: wspólna mapa czasu, wiele cięć, SRT, lokalna korekta ≤1000 ms i historia kolejki')
    settings=dict(DEFAULTS,OUTPUT_DIR=str(folder/'wyniki'),TEMP_DIR=str(folder),TARGET_SIZE_MB=1,
                  PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',VIDEO_FILTER='scale=320:-2',THREADS=2,
                  NORMALIZE=0,AUDIO_MIX_FILTER='',OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',MOVFLAGS='',
                  FFMPEG_PATH=ff,FFPROBE_PATH=fp,OVERWRITE=1)
    settings['TRACKS_JSON']=json.dumps(dict(audio_mode='all',subtitles_mode='all_text',audio_copy=False))
    entries=[dict(path=str(source),filter='',ts_repair=repair,external_subtitles=[external_srt_item(srt)])]
    for codec,goal in [('libx264',1),('libx265',0)]:
        current=dict(settings,VIDEO_CODEC=codec,TARGET_SIZE_MB=goal)
        config=folder/(codec+'.json');atomic_json(config,dict(settings=current,entries=entries,cancel_path=str(folder/'anuluj')))
        result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=120,**process_options())
        events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
        errors=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
        require(result.returncode==0,'Montaż '+codec+': '+'; '.join(errors))
        output=next(e['output'] for e in events if e['type']=='item_end' and e.get('status')=='done')
        verification=json.loads(Path(output+'.montaz.json').read_text(encoding='utf-8'))['verification']
        require(verification['frames']==132 and len(verification['joins'])==2,'Błędne klatki lub złączenia montażu.')
        tracks=media_tracks(fp,output)['tracks'];require(sum(t['kind']=='audio' for t in tracks)==2,'Utracono jedną ze ścieżek audio.')
        subs=[t for t in tracks if t['kind']=='subtitle'];require(len(subs)==2,'Utracono wewnętrzny lub zewnętrzny SRT.')
        for sub in subs:
            text=read_track_srt(ff,output,sub,folder/'odczyt.srt');cues=parse_srt_cues(text)
            require(any(abs(a-3.4)<.003 for a,b,t in cues),'Nie przesunięto późniejszych napisów o sumę cięć.')
        if goal:require(len([e for e in events if e['type']=='pass'])==2,'Montaż nie przeszedł obu przebiegów.')
    report['checks'].append('Montaż: finalny H.264 w dwóch przebiegach i H.265 CRF, bez pośrednich fragmentów')
    report['checks'].append('Montaż: dokładna liczba i PTS klatek na złączeniach, dwie ścieżki audio, wewnętrzny i zewnętrzny SRT')
    # Naprawa bez usuwania czasu i próbka mają ten sam zegar, także przy VFR.
    no_cuts=copy.deepcopy(repair);no_cuts['cuts']=[]
    current=dict(settings,TARGET_SIZE_MB=0,TEST_MODE=1,TEST_START='0.4',TEST_DURATION='1.6')
    config=folder/'probka.json';atomic_json(config,dict(settings=current,entries=[dict(path=str(source),filter='',ts_repair=no_cuts)],cancel_path=str(folder/'anuluj')))
    result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=120,**process_options())
    events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
    failures=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
    require(result.returncode==0,'Próbka VFR bez cięć: '+'; '.join(failures))
    output=next(e['output'] for e in events if e['type']=='item_end' and e.get('status')=='done')
    verify=json.loads(Path(output+'.montaz.json').read_text(encoding='utf-8'))['verification']
    require(verify['frames']==37,'Próbka VFR utworzyła brakujące klatki zamiast zachować zegar.')
    report['checks'].append('Naprawa bez skracania czasu: próbka VFR, bez powielania brakujących klatek')

    import miniaudio
    with miniaudio.PlaybackDevice(sample_rate=48000,nchannels=2,backends=[miniaudio.Backend.NULL]) as device:
        def silence():
            count=yield b''
            while True:count=yield bytes(count*4)
        gen=silence();next(gen);device.start(gen);time.sleep(.05);device.stop()
    cancel=threading.Event();events=queue.Queue();kept=[(1.8,2.12),(2.48,2.8)]
    player=PreviewPlayer26(ff,str(source),index,'0:v:0',kept,events,cancel,audio_index=1,null_audio=True)
    thread=threading.Thread(target=player.run);thread.start();thread.join(timeout=15)
    if thread.is_alive():player.close();thread.join(timeout=3)
    data=[]
    while not events.empty():data.append(events.get())
    require(not thread.is_alive() and any(k=='play_frame' for k,v in data) and not any(k in ('error','play_error') for k,v in data),'Nie działa podgląd złączenia z zegarem audio: '+repr(data[:2])[:600])
    report['checks'].append('Odtwarzacz: dekodowanie obrazu i audio oraz podgląd złączenia; urządzenie testowe NULL')
    changed=copy.deepcopy(repair);changed['source']['size']+=1
    try:validate_ts_source(source,changed)
    except ValueError:pass
    else:raise ValueError('Montaż zaakceptował inne źródło.')
    require(all(hashlib.sha256(p.read_bytes()).hexdigest()==digest for p,digest in before.items()),'Zmieniono oryginalny film lub SRT.')
    report['checks'].append('Montaż: ochrona filmu/SRT oraz odrzucanie nieaktualnych cięć')





# Każdy test używa osobnej konfiguracji, także cache klatek; nie dotyka kolejki
# ani ustawień osoby uruchamiającej gotowy AppImage / EXE.
_self_test26=packaged_self_test
def packaged_self_test(report_path):
    keys=('APPDATA','XDG_CONFIG_HOME');saved={k:os.environ.get(k) for k in keys}
    with tempfile.TemporaryDirectory(prefix='konwerter-konfiguracja-testowa.') as config:
        try:
            for key in keys:os.environ[key]=config
            return _self_test26(report_path)
        finally:
            for key,value in saved.items():
                if value is None:os.environ.pop(key,None)
                else:os.environ[key]=value


def packaged_gui26_test(paths,folder,report):
    global tk,ttk,filedialog,messagebox
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    root=tk.Tk();root.withdraw();app=None;editor=None
    try:
        app=ConverterApp(root)
        app.vars['FFMPEG_PATH'].set(paths['ffmpeg']);app.vars['FFPROBE_PATH'].set(paths['ffprobe'])
        entry=dict(id='montaz-gui',path=str(Path(folder)/'montaz26/VFR_źródło.mkv'),filter='',enabled=True,status='waiting',output='',message='')
        app.entries.append(entry)
        editor=EditWindow26(app,entry,paths['ffmpeg'],paths['ffprobe']);editor.window.withdraw()
        deadline=time.monotonic()+20
        while editor.index is None and time.monotonic()<deadline:root.update();time.sleep(.025)
        require(editor.index is not None,'Edytor nie odebrał indeksu rzeczywistych klatek.')
        editor.seek(.96);editor.step(1);require(abs(editor.position-1.12)<.000001,'Strzałka edytora użyła sztucznego FPS.')
        editor.a=2.12;editor.b=2.48;editor.add();editor.history();require(not editor.draft['cuts'],'Cofnij nie usunęło bloku.')
        editor.history(True);require(len(editor.draft['cuts'])==1,'Ponów nie przywróciło bloku.')
        # To samo zdarzenie w polu tekstowym ma zachować normalną obsługę Tk.
        field=ttk.Entry(editor.window);position=editor.position
        event=type('Key',(),dict(widget=field,keysym='Left',state=0))()
        require(editor.key(event) is None and editor.position==position,'Skrót edytora przejął pole tekstowe.')
        payload=editor.value();entry['ts_repair']=payload;app._save_queue()
        loaded=app._read_queue(app._queue_path())
        require(loaded[0]['ts_repair']==payload,'Kolejka utraciła montaż lub historię.')
        report['checks'].append('Interfejs montażu: indeks, nawigacja VFR, Cofnij/Ponów, pola tekstowe i trwałość kolejki')
    finally:
        if editor:editor.close()
        if app:app._destroy()
        else:root.destroy()


# 2.6.1: czasy odtwarzania i jeden buforowany dekoder podglądu.
def edit_time261(value, milliseconds=True):
    ms=max(0,round(float(value)*1000))
    result=f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}'
    return result+(f'.{ms%1000:03}' if milliseconds else '')


def parse_edit_time261(value):
    text=str(value).strip().replace(',','.')
    require(bool(text),'Wpisz czas, np. 00:12:30.500.')
    if ':' not in text:
        try:result=float(text)
        except ValueError:raise ValueError('Wpisz czas GG:MM:SS.mmm, np. 00:12:30.500.') from None
    else:
        parts=text.split(':')
        require(len(parts) in (2,3),'Wpisz czas GG:MM:SS.mmm, np. 00:12:30.500.')
        if len(parts)==2:parts.insert(0,'0')
        require(parts[0].isdigit() and parts[1].isdigit() and bool(re.fullmatch(r'\d+(?:\.\d+)?',parts[2])),
                'Czas musi mieć postać GG:MM:SS.mmm, np. 00:12:30.500.')
        h,m,s=int(parts[0]),int(parts[1]),float(parts[2])
        require(0<=m<60 and 0<=s<60,'Minuty i sekundy muszą być mniejsze od 60.')
        result=h*3600+m*60+s
    require(math.isfinite(result) and 0<=result<=3600000,'Wpisz poprawny, nieujemny czas odtwarzania.')
    return result


class ScrubPreview261:
    """Jeden dekoder z buforem rzeczywistych obrazów; żądania nigdy nie tworzą
    kolejki starych pozycji. Wszystkie operacje FFmpeg poza wątkiem okna.
    Bufor sąsiadujących obrazów umożliwia natychmiastowy ruch w obie strony.
    """
    WIDTH=480;HEIGHT=270;CACHE_FRAMES=192
    def __init__(self,ffmpeg,ffprobe,path,stream,index,events):
        self.ffmpeg=ffmpeg;self.ffprobe=ffprobe;self.path=str(path);self.stream=stream;self.index=index;self.events=events
        self.condition=threading.Condition();self.cancel=threading.Event();self.latest=None;self.completed=None
        self.cache=collections.OrderedDict();self.process=None;self.active_range=None;self.started=0.;self.proxy=None
        self.last_published=None;self.decode_jobs=0;self.decoded_frames=0
        self.thread=threading.Thread(target=self.run,daemon=True);self.thread.start()
    def nearest(self,position):
        # Wywołujący trzyma condition. Odczyt nie czeka na dekoder / proces.
        exact=self.cache.get(position)
        if exact is not None:return position,exact
        if not self.cache:return None
        stamp=min(self.cache,key=lambda t:abs(t-position))
        return (stamp,self.cache[stamp]) if abs(stamp-position)<=.75 else None
    def request(self,generation,position):
        with self.condition:
            self.latest=(generation,min(position,self.index.times[-1]));self.condition.notify()
            result=self.nearest(self.latest[1]);proc=self.process;bounds=self.active_range
            should_stop=proc is not None and bounds and not bounds[0]<=position<bounds[1] and time.monotonic()-self.started>.1
        # Sygnał zakończenia nie wykonuje wait ani odczytu na wątku Tk.
        if should_stop:
            try:proc.terminate()
            except OSError:pass
        return result
    def use_proxy(self,path):
        with self.condition:self.proxy=str(path)
    def publish(self):
        with self.condition:
            if self.latest is None:return
            generation,position=self.latest;found=self.nearest(position)
            if found is None:return
            stamp,ppm=found;distance=abs(stamp-position)
            if self.last_published and self.last_published[0]==generation and distance>=self.last_published[1]-.0000001:return
            self.last_published=(generation,distance)
        self.events.put(('scrub_frame',(generation,position,stamp,ppm)))
    def run(self):
        try:
            info=media_tracks(self.ffprobe,self.path,self.cancel);origin=float(info['format'].get('start_time') or 0)
            while not self.cancel.is_set():
                with self.condition:
                    self.condition.wait_for(lambda:self.cancel.is_set() or self.latest is not None and self.latest[0]!=self.completed)
                    if self.cancel.is_set():return
                    generation,position=self.latest
                    found=position in self.cache
                self.publish()
                if found:
                    with self.condition:self.completed=generation
                    self.prefetch_precision(generation,origin);continue
                self.decode_window(generation,position,origin)
                self.prefetch_precision(generation,origin)
        except InterruptedError:pass
        except Exception as exc:
            if not self.cancel.is_set():self.events.put(('scrub_error',str(exc)))
    def decode_window(self,generation,position,origin):
        times=self.index.times
        first=max(0,bisect.bisect_left(times,max(0,position-.18)))
        end=max(first+1,bisect.bisect_left(times,min(self.index.duration,position+1.25)))
        begin=times[first];stop_time=min(times[end] if end<len(times) else self.index.duration,position+1.25)
        with self.condition:proxy=self.proxy
        source=proxy or self.path;stream='0:v:0' if proxy else self.stream
        # Mały zapas usuwa błędy zaokrągleń seek MPEG-TS. Prawdziwe czasy
        # każdego obrazu odczytujemy z dekodera; nie zgadujemy z numeru obrazu.
        seek=max(0,begin-.1);clock_origin=max(0,origin) if not proxy else 0
        scale=f"scale=w='max(2,trunc(min({self.WIDTH},{self.HEIGHT}*dar)/2)*2)':h='max(2,trunc(min({self.HEIGHT},{self.WIDTH}/dar)/2)*2)',setsar=1,pad={self.WIDTH}:{self.HEIGHT}:(ow-iw)/2:(oh-ih)/2"
        filters=f"setpts=PTS-({clock_origin:.7f})/TB,select='gte(t,{begin-.00005:.7f})*lt(t,{stop_time-.00005:.7f})',showinfo@scrub261,"+scale
        command=[self.ffmpeg,'-v','info','-nostdin','-threads','2','-ss',f'{seek:.7f}',
            '-t',f'{stop_time-seek+.25:.7f}','-copyts','-i',source,'-map',stream,'-vf',filters,
            '-filter_threads','1','-fps_mode','passthrough','-an','-sn','-pix_fmt','rgb24','-f','rawvideo','pipe:1']
        proc=None;error=None;reader=None;reader_stop=threading.Event();stamps=queue.Queue(maxsize=256)
        try:
            proc=subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.PIPE,**process_options())
            def read_stamps():
                time_base=None
                for line in iter(proc.stderr.readline,b''):
                    if reader_stop.is_set():break
                    text=line.decode('utf-8',errors='replace')
                    if '[showinfo@scrub261' not in text:continue
                    base=re.search(r'config in time_base:\s*(\d+)/(\d+)',text)
                    if base and int(base[2]):time_base=Fraction(int(base[1]),int(base[2]))
                    match=re.search(r'\bn:\s*\d+.*?\bpts:\s*(-?\d+)',text) if time_base is not None else re.search(r'\bn:\s*\d+.*?\bpts_time:([0-9eE+.\-]+)',text)
                    if match:
                        try:stamp=float(int(match[1])*time_base) if time_base is not None else float(match[1])
                        except ValueError:continue
                        while not reader_stop.is_set():
                            try:stamps.put(stamp,timeout=.05);break
                            except queue.Full:pass
            reader=threading.Thread(target=read_stamps,daemon=True);reader.start()
            with self.condition:self.process=proc;self.active_range=(begin,stop_time);self.started=time.monotonic();self.decode_jobs+=1
            header=f'P6\n{self.WIDTH} {self.HEIGHT}\n255\n'.encode();length=self.WIDTH*self.HEIGHT*3
            while not self.cancel.is_set():
                frame=read_exact26(proc.stdout,length)
                if len(frame)!=length:break
                try:actual=stamps.get(timeout=1)
                except queue.Empty:raise ValueError('Nie odczytano czasu klatki podglądu.')
                stamp=self.index.snap(actual)
                if abs(stamp-actual)>.002:continue
                with self.condition:
                    self.cache[stamp]=header+frame;self.cache.move_to_end(stamp);self.decoded_frames+=1
                    while len(self.cache)>self.CACHE_FRAMES:self.cache.popitem(last=False)
                    newest=self.latest[1] if self.latest else position
                self.publish()
                if not begin<=newest<stop_time and time.monotonic()-self.started>.1:break
        except (OSError,ValueError) as exc:error=str(exc)
        finally:
            reader_stop.set()
            if proc:
                if proc.poll() is None:
                    try:proc.terminate()
                    except OSError:pass
                try:proc.wait(timeout=2)
                except subprocess.TimeoutExpired:proc.kill();proc.wait()
                if reader:reader.join(timeout=1)
                proc.stdout.close();proc.stderr.close()
            with self.condition:
                self.process=None;self.active_range=None
                current=self.latest
                if current and (current[1] in self.cache or current[0]==generation):
                    self.completed=current[0]
                    if current[0]==generation and current[1] not in self.cache and not self.cancel.is_set():error=error or 'Nie odczytano dokładnego obrazu w tym miejscu filmu. Wybierz sąsiedni czas lub lekki plik podglądu.'
                else:self.completed=generation
        if error and not self.cancel.is_set():self.events.put(('scrub_error',error))
    def close(self):
        self.cancel.set()
        with self.condition:proc=self.process;self.condition.notify_all()
        if proc:
            try:proc.terminate()
            except OSError:pass
        if threading.current_thread() is not self.thread:self.thread.join(timeout=3)


def update_edit_clock261(self):
    total=self.index.duration if self.index else 0
    self.clock.set(edit_time261(self.position)+' / '+edit_time261(total))
    if self.index and self.index.data.get('working_range'):
        low=self.index.times[0]
        self.clock.set('Oryginał: '+edit_time261(self.position)+'\nFragment: '+edit_time261(self.position-low)+' / '+edit_time261(total-low))
    self.seek_text.set(edit_time261(self.position))


def draw_edit_cursor261(self):
    if not self.index or not hasattr(self,'view'):return
    lo,hi=self.view;width=max(10,self.timeline.winfo_width());span=max(.000001,hi-lo)
    x=max(0,min(width,(self.position-lo)/span*width));c=self.timeline
    c.delete('playhead')
    c.create_polygon(x-6,1,x+6,1,x,12,fill=UI_COLORS['FG'],outline='',tags='playhead')
    c.create_line(x,12,x,58,fill=UI_COLORS['FG'],width=2,tags='playhead')


def show_scrub261(self,stamp,ppm):
    self.image=tk.PhotoImage(data=ppm,format='PPM');self.preview.configure(image=self.image,text='')
    self.shown_stamp=stamp
    self.preview_time.set('Podgląd: '+edit_time261(stamp))


def pause_edit261(self):
    self.player_cancel.set();player=self.player;self.player=None
    was_playing=self.playing;self.playing=False
    if was_playing:self.play_button.configure(text='▶ Odtwórz / pauza')
    if player:self.worker(player.close)


def seek_edit261(self,t,dragging=False):
    if not self.index:return
    if self.playing or self.player:self.pause()
    self.position=self.index.snap(max(0,min(self.index.duration,float(t))))
    update_edit_clock261(self)
    if not hasattr(self,'view') or not self.view[0]<=self.position<=self.view[1]:
        self.center=self.position;self.draw()
    else:draw_edit_cursor261(self)
    self.setting_slider=True;self.slider.set(self.position);self.setting_slider=False
    self.request_id+=1
    if self.scrubber is None:
        self.scrubber=ScrubPreview261(self.ffmpeg,self.ffprobe,self.path,self.stream,self.index,self.events)
    found=self.scrubber.request(self.request_id,self.position)
    if found:show_scrub261(self,*found)
    else:self.preview_time.set('Pobieram podgląd: '+edit_time261(self.position))


def begin_scrub261(self,event=None):
    if not self.index:return
    self.dragging=True
    if self.playing or self.player:self.pause()
    self.timeline.focus_set()
    self.drag_view=getattr(self,'view',(0,self.index.duration))


def finish_scrub261(self,event=None):
    if not self.index:return
    self.dragging=False
    # Ostatnie żądanie jest dokładną istniejącą klatką, również dla VFR.
    self.seek(self.position)


def timeline_drag261(self,event):
    if not self.index:return
    if not self.dragging:begin_scrub261(self,event)
    lo,hi=self.drag_view
    value=lo+max(0,min(1,event.x/max(1,self.timeline.winfo_width())))*(hi-lo)
    self.seek(value,dragging=True)
    return 'break'


def read_edit_range261(self):
    require(self.index is not None,'Poczekaj na odczyt czasu filmu.')
    a=parse_edit_time261(self.start_text.get());b=parse_edit_time261(self.end_text.get())
    require(not self.index.data.get('working_range') or a>=self.index.times[0]-.001,'Czas „Od” jest przed początkiem zakresu roboczego.')
    require(b>a,'Czas „Do” musi być późniejszy niż czas „Od”.')
    require(b<=self.index.duration+.001,'Czas „Do” przekracza długość filmu: '+edit_time261(self.index.duration))
    a=self.index.snap(a);b=self.index.snap(b)
    require(b>a,'Ten przedział jest krótszy od jednej istniejącej klatki. Wpisz późniejszy czas „Do”.')
    return a,b


def set_edit_range261(self):
    try:
        self.a,self.b=read_edit_range261(self)
        self.start_text.set(edit_time261(self.a));self.end_text.set(edit_time261(self.b));self.refresh()
    except ValueError as exc:self.status.set(str(exc))


def add_edit_range261(self):
    try:
        a,b=read_edit_range261(self);self.a,self.b=a,b
        self.start_text.set(edit_time261(a));self.end_text.set(edit_time261(b))
        self.add_span(a,b,'Ręczne wycięcie Od–Do')
        self.status.set('Dodano wycięcie: '+edit_time261(a)+' → '+edit_time261(b))
    except ValueError as exc:self.status.set(str(exc))


def change_edit_range261(self):
    try:
        selected=self.table.selection();require(len(selected)==1,'Wybierz jedno wycięcie z listy do zmiany.')
        a,b=read_edit_range261(self);self.checkpoint()
        for cut in self.draft['cuts']:
            if cut['id']==selected[0]:cut.update(start=a,end=b)
        self.a,self.b=a,b;self.refresh();self.start_text.set(edit_time261(a));self.end_text.set(edit_time261(b))
        self.status.set('Zmieniono wycięcie: '+edit_time261(a)+' → '+edit_time261(b))
    except ValueError as exc:self.status.set(str(exc))


EditWindow26.seek=seek_edit261
EditWindow26.pause=pause_edit261
EditWindow26.timeline_click=timeline_drag261
EditWindow26.set_ab=set_edit_range261
EditWindow26.add_time_range=add_edit_range261
EditWindow26.change_time_range=change_edit_range261



def packaged_scrub261_test(paths,folder,report):
    global tk,ttk,filedialog,messagebox
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    require(edit_time261(parse_edit_time261('01:12:34,567'))=='01:12:34.567','Nie działa zapis czasu GG:MM:SS.mmm.')
    require(parse_edit_time261('12:34.5')==754.5 and parse_edit_time261('6')==6,'Nie działają krótsze zapisy czasu.')
    for text in ('00:61:00','-1','00:00:60','nan',''):
        try:parse_edit_time261(text)
        except ValueError:pass
        else:raise ValueError('Zaakceptowano nieprawidłowy czas: '+text)
    root=tk.Tk();app=None;editor=None
    try:
        app=ConverterApp(root);root.deiconify()
        app.vars['FFMPEG_PATH'].set(paths['ffmpeg']);app.vars['FFPROBE_PATH'].set(paths['ffprobe'])
        entry=dict(id='scrub261',path=str(Path(folder)/'montaz26/VFR_źródło.mkv'),filter='',enabled=True,status='waiting',output='',message='')
        app.entries.append(entry);editor=EditWindow26(app,entry,paths['ffmpeg'],paths['ffprobe'])
        deadline=time.monotonic()+15
        while editor.index is None and time.monotonic()<deadline:root.update();time.sleep(.01)
        require(editor.index is not None,'Nie załadowano edytora podglądu.')
        editor.start_text.set('00:00:01.120');editor.end_text.set('00:00:02,480');editor.add_time_range()
        require(len(editor.draft['cuts'])==1 and editor.draft['cuts'][0]['start']==1.12 and editor.draft['cuts'][0]['end']==2.48,'Przycisk Od–Do nie użył wpisanych czasów.')
        values=editor.table.item(editor.table.get_children()[0],'values')
        require(values[0]=='00:00:01.120' and values[1]=='00:00:02.480','Lista wycięć nie pokazuje czasu odtwarzania.')
        editor.table.selection_set(editor.table.get_children()[0]);editor.start_text.set('00:00:01.160');editor.end_text.set('00:00:02.520');editor.change_time_range()
        require(editor.draft['cuts'][0]['start']==1.16 and len(editor.draft['cuts'])==1,'Zmiana wpisanego przedziału tworzy drugi blok.')
        editor.start_text.set('00:00:10.000');editor.end_text.set('00:00:11.000');editor.add_time_range()
        require(len(editor.draft['cuts'])==1,'Czas poza filmem utworzył wycięcie.')
        report['checks'].append('Czas Od–Do: wpis GG:MM:SS.mmm, przecinek, dodawanie i zmiana bloku oraz walidacja zakresu')
        # Zmiany obrazu mierzymy PODCZAS trzymania znacznika, przed puszczeniem.
        root.update();editor.zoom_full();root.update();begin_scrub261(editor)
        original_view=editor.view;updates=0;last=None;worst=0.;started=time.monotonic()
        for i in range(70):
            t=1.2+i*.025
            before=time.monotonic();editor.seek(t,dragging=True);root.update();worst=max(worst,time.monotonic()-before)
            if editor.shown_stamp is not None and editor.shown_stamp!=last:updates+=1;last=editor.shown_stamp
            time.sleep(.025)
        require(editor.dragging and updates>=4,f'Podgląd nie odświeża się online podczas przesuwania ({updates}). '+editor.preview_time.get())
        require(editor.view==original_view,'Oś przemieszcza się pod myszą w trakcie przeciągania.')
        final=editor.position;finish_scrub261(editor);deadline=time.monotonic()+5
        while editor.shown_stamp!=min(final,editor.index.times[-1]) and time.monotonic()<deadline:root.update();time.sleep(.01)
        require(editor.shown_stamp==min(final,editor.index.times[-1]),'Po puszczeniu suwaka nie wybrano dokładnej klatki docelowej.')
        cached_at=editor.shown_stamp;before=time.monotonic();editor.seek(cached_at);cached_latency=time.monotonic()-before
        require(cached_latency<.15,'Buforowany podgląd blokuje obsługę okna.')
        require(worst<.3,'Obsługa suwaka blokuje główny wątek okna.')
        require(' / ' in editor.clock.get() and editor.clock.get().startswith('00:'),'Zegar nie pokazuje czasu odtwarzania.')
        # Sprawdź również przesuwanie samego trójkąta na Canvas, nie tylko Scale.
        begin_scrub261(editor);width=max(1,editor.timeline.winfo_width());event=type('Motion',(),dict(x=width*.7))()
        timeline_drag261(editor,event)
        require(abs(editor.position-editor.index.snap(editor.view[0]+.7*(editor.view[1]-editor.view[0])))<.000001,'Trójkąt osi nie podąża za myszą.')
        finish_scrub261(editor)
        report['scrub_metrics']=dict(live_updates=updates,drag_seconds=round(time.monotonic()-started,3),
            worst_ui_update_ms=round(worst*1000,2),cached_seek_ms=round(cached_latency*1000,2),
            decoder_jobs=editor.scrubber.decode_jobs,decoded_frames=editor.scrubber.decoded_frames)
        report['checks'].append('Podgląd online: obrazy podczas przeciągania, ruch trójkąta, stała oś i dokładna klatka po puszczeniu')
        report['checks'].append('Płynność: nieblokujący wątek okna, jeden dekoder, bufor klatek i zastępowanie nieaktualnych żądań')
    finally:
        if editor:editor.close()
        if app:root.update_idletasks();app._destroy()
        else:root.destroy()




def packaged_scrub_timebase261_test(paths,folder,report):
    work=Path(folder)/'scrub_ts';work.mkdir()
    ts=make_teletext_test_fixture(paths['ffmpeg'],work)
    output=next((Path(folder)/'montaz26/wyniki').glob('*h264*2pass*.mkv'))
    late=work/'VFR_po_dwoch_godzinach.mkv'
    preview_command([paths['ffmpeg'],'-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=60:duration=0.05',
        '-vf',"setpts='if(eq(N,0),0,(7200+N/60)/TB)'",'-enc_time_base:v','1:1000000','-fps_mode','vfr','-c:v','libx264','-preset','ultrafast','-g','1',str(late)])
    results=[]
    for source in (Path(folder)/'montaz26/VFR_źródło.mkv',ts,output,late):
        index=FrameIndex26.load(paths['ffprobe'],source);events=queue.Queue()
        decoder=ScrubPreview261(paths['ffmpeg'],paths['ffprobe'],source,'0:v:0',index,events)
        target=index.times[1] if source==late else index.snap(1.36);started=time.monotonic()
        try:
            decoder.request(1,target);deadline=time.monotonic()+10;ppm=None
            while time.monotonic()<deadline:
                with decoder.condition:
                    ppm=decoder.cache.get(target)
                if ppm is not None:break
                time.sleep(.01)
            require(ppm is not None,'Dekoder podglądu nie odczytał klatki: '+source.name)
            elapsed=(time.monotonic()-started)*1000;number=index.times.index(target);w,h=decoder.WIDTH,decoder.HEIGHT
            scale=f"scale=w='max(2,trunc(min({w},{h}*dar)/2)*2)':h='max(2,trunc(min({h},{w}/dar)/2)*2)',setsar=1,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2"
            gold,_=preview_command([paths['ffmpeg'],'-v','error','-i',str(source),'-map','0:v:0','-vf',f"select='eq(n,{number})',"+scale,
                '-filter_threads','1','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','pipe:1'])
            require(ppm.split(b'\n',3)[3]==gold,'Podgląd pokazał obraz inny niż klatka wskazana czasem: '+source.name)
            results.append(dict(source=source.name,first_exact_preview_ms=round(elapsed,2),correct_pixels=True))
        finally:decoder.close()
    report['scrub_timebase']=results
    report['checks'].append('Dokładność podglądu: porównanie obrazu piksel po pikselu dla VFR, TS, MKV z pre-roll AAC i czasu po dwóch godzinach filmu')



# 2.6.2: precyzyjny wybór przejść i konfigurowane pomijanie klatek.
def parse_arrow_skip262(value):
    text=str(value).strip()
    require(bool(re.fullmatch(r'\d{1,4}',text)) and 0<=int(text)<=5000,
            'Pomijane klatki: wpisz liczbę od 0 do 5000. Zero oznacza sąsiednią klatkę.')
    return int(text)


def editor_preferences262():
    try:
        data=json.loads((user_config_path().parent/'edytor_montazu.json').read_text(encoding='utf-8'))
        if not isinstance(data,dict):return {}
        parse_arrow_skip262(data.get('arrow_skip_frames',0));return data
    except (OSError,ValueError,TypeError):return {}


def frame_context262(index,position):
    times=index.times;n=len(times)
    i=max(0,min(n-1,bisect.bisect_left(times,index.snap(min(position,times[-1]))-.0000005)))
    def at(j):return dict(number=j+1,time=times[j]) if 0<=j<n else None
    return dict(current=at(i),previous=at(i-1),next=at(i+1),before=i,after=n-i-1,total=n)


def precision_picture265(parent,text='—'):
    # Canvas ma stałe miejsce w układzie; rozmiar pobranej klatki nie wypycha
    # listy ani przycisków. Dopasowanie dotyczy wyłącznie obrazu podglądu.
    class Picture(tk.Canvas):
        def __init__(self):
            self.raw_image=None;self.scaled_image=None;self.pil_image=None;self.caption=text;self.render_method=''
            super().__init__(parent,width=80,height=140,highlightthickness=0,borderwidth=0)
            themed(self,background='FIELD');self.bind('<Configure>',lambda e:self.render())
        def configure(self,cnf=None,**kw):
            changed='image' in kw or 'text' in kw
            if 'image' in kw:
                self.raw_image=kw.pop('image') or None;self.pil_image=None
                if self.raw_image is not None:
                    try:
                        import io
                        from PIL import Image
                    except ImportError:pass
                    else:
                        data=self.tk.call(str(self.raw_image),'data','-format','ppm')
                        if isinstance(data,str):data=data.encode('latin1')
                        with Image.open(io.BytesIO(data)) as original:self.pil_image=original.convert('RGB')
            if 'text' in kw:self.caption=kw.pop('text')
            result=super().configure(cnf,**kw) if cnf is not None or kw else None
            if changed:self.render()
            return result
        config=configure
        def render(self):
            width=max(1,self.winfo_width());height=max(1,self.winfo_height())
            self.delete('picture');self.scaled_image=None
            if self.raw_image is not None:
                if width<9 or height<9:return
                image=self.raw_image;w=image.width();h=image.height()
                available=(width-8,height-8);ratio=min(1,available[0]/max(1,w),available[1]/max(1,h))
                if ratio<1:
                    if self.pil_image is not None:
                        from PIL import Image
                        size=(max(1,int(w*ratio)),max(1,int(h*ratio)))
                        resized=self.pil_image.resize(size,Image.Resampling.LANCZOS)
                        ppm=f'P6\n{size[0]} {size[1]}\n255\n'.encode()+resized.tobytes()
                        image=tk.PhotoImage(master=self,data=ppm,format='PPM');self.render_method='lanczos'
                    else:
                        # Wariant dla samego .py bez Pillow: najpierw powiększ,
                        # potem próbkowanie. Jednoczesne -zoom i -subsample w Tk
                        # odwracały tę kolejność i powiększały utracone piksele.
                        candidates=[(n,max(n,math.ceil(n/ratio))) for n in (1,2,3)]
                        numerator,denominator=max(candidates,key=lambda pair:(pair[0]/pair[1],-pair[0]))
                        expanded=image.zoom(numerator,numerator) if numerator>1 else image
                        image=expanded.subsample(denominator,denominator);self.render_method='tk'
                    self.scaled_image=image
                else:self.render_method='original'
                self.create_image(width/2,height/2,image=image,tags='picture')
            else:self.create_text(width/2,height/2,text=self.caption,fill=UI_COLORS['MUTED'],width=max(20,width-8),tags='picture')
    return Picture()


def make_precision_preview262(self,parent):
    self.arrow_skip=tk.StringVar(value=str(editor_preferences262().get('arrow_skip_frames',0)))
    self.arrow_hint=tk.StringVar();self.frame_count=tk.StringVar(value='Odczytuję klatki…')
    self.side_info={name:tk.StringVar(value='—') for name in ('previous','current','next')}
    self.side_titles={name:tk.StringVar(value=text) for name,text in (('previous','PRZED'),('current','AKTUALNA'),('next','PO'))}
    self.neighbor_photos={};self.neighbor_shown={};self.neighbor_labels={}
    parent.columnconfigure(0,weight=1);parent.rowconfigure(0,weight=1)
    area=ttk.Frame(parent);area.grid(row=0,column=0,sticky='nsew',pady=(0,2));area.rowconfigure(0,weight=1)
    area.columnconfigure(0,weight=1,uniform='preview');area.columnconfigure(1,weight=3,uniform='preview');area.columnconfigure(2,weight=1,uniform='preview')
    for column,name in enumerate(('previous','current','next')):
        card=ttk.Frame(area,padding=(2,0));card.grid(row=0,column=column,sticky='nsew');card.rowconfigure(1,weight=1);card.columnconfigure(0,weight=1)
        heading=ttk.Label(card,textvariable=self.side_titles[name],anchor='center',style='Muted.TLabel');heading.grid(row=0,column=0,sticky='ew',pady=2)
        picture=precision_picture265(card,'Pobieram…' if name=='current' else '—');picture.grid(row=1,column=0,sticky='nsew')
        info=ttk.Label(card,textvariable=self.side_info[name],anchor='center',style='Muted.TLabel');info.grid(row=2,column=0,sticky='ew',pady=2)
        card.bind('<Configure>',lambda e,h=heading,i=info:(h.configure(wraplength=max(60,e.width-4)),i.configure(wraplength=max(60,e.width-4))))
        if name=='current':self.preview=picture
        else:
            self.neighbor_labels[name]=picture
            picture.bind('<Button-1>',lambda e,n=name:choose_neighbor262(self,n))
        picture.bind('<Button-1>',lambda e:self.timeline.focus_set() if hasattr(self,'timeline') else self.window.focus_set(),add='+')
    count=ttk.Label(parent,textvariable=self.frame_count,style='Muted.TLabel');count.grid(row=1,column=0,sticky='ew',pady=(0,2))
    parent.bind('<Configure>',lambda e:count.configure(wraplength=max(200,e.width-4)))


def frame_labels262(self):
    if not self.index:return
    ctx=frame_context262(self.index,self.position)
    self.frame_count.set(('W obrębie fragmentu • ' if self.index.data.get('working_range') else '')+f"Przed: {ctx['before']} klatek   |   Pozycja: klatka {ctx['current']['number']} z {ctx['total']}   |   Po: {ctx['after']} klatek")
    for name,key in (('previous','previous'),('next','next')):
        item=ctx[key]
        if item:
            self.side_titles[name].set(('PRZED' if name=='previous' else 'PO')+f" • klatka {item['number']}")
            self.side_info[name].set(edit_time261(item['time']))
        else:
            self.side_titles[name].set(('POCZĄTEK ' if name=='previous' else 'KONIEC ')+('FRAGMENTU' if self.index.data.get('working_range') else 'FILMU'));self.side_info[name].set('—')
    if self.shown_stamp is not None:
        shown=frame_context262(self.index,self.shown_stamp)['current']
        self.side_titles['current'].set(f"AKTUALNA • klatka {shown['number']}");self.side_info['current'].set(edit_time261(shown['time']))
    else:self.side_titles['current'].set('AKTUALNA • pobieram');self.side_info['current'].set(edit_time261(self.position))


def neighbor_images262(self,generation=None,items=None):
    if not self.index or not hasattr(self,'neighbor_labels'):return
    if generation is not None and generation!=self.request_id:return
    ctx=frame_context262(self.index,self.position)
    if items is None:
        items={}
        if self.scrubber:
            with self.scrubber.condition:
                for name in ('previous','next'):
                    item=ctx[name]
                    if item and item['time'] in self.scrubber.cache:items[name]=(item['time'],self.scrubber.cache[item['time']])
    for name in ('previous','next'):
        item=ctx[name];found=items.get(name)
        if not item or not found or abs(found[0]-item['time'])>.0000005:
            self.neighbor_labels[name].configure(image='',text='—' if not item else 'Pobieram…')
            self.neighbor_photos.pop(name,None);self.neighbor_shown.pop(name,None);continue
        stamp,ppm=found
        if self.neighbor_shown.get(name)==stamp:continue
        photo=tk.PhotoImage(data=ppm,format='PPM')
        self.neighbor_photos[name]=photo;self.neighbor_shown[name]=stamp
        self.neighbor_labels[name].configure(image=photo,text='')


def choose_neighbor262(self,name):
    if self.index:
        item=frame_context262(self.index,self.position).get(name)
        if item:self.seek(item['time'])
    self.timeline.focus_set()
    return 'break'


def refresh_arrow_hint262(self,*_):
    try:
        count=parse_arrow_skip262(self.arrow_skip.get())+1
        self.arrow_hint.set(f'Skok: {count} kl. • 0 = sąsiednia klatka.')
    except ValueError:self.arrow_hint.set('Wpisz od 0 do 5000; 0 = ruch do sąsiedniej klatki.')


def precision_controls262(self,parent):
    row=ttk.Frame(parent);row.pack(fill='x',pady=(2,3));row.columnconfigure(2,weight=1)
    label=ttk.Label(row,text='Pomijane klatki:');label.grid(row=0,column=0,sticky='w')
    self.arrow_spin=ttk.Spinbox(row,from_=0,to=5000,increment=1,textvariable=self.arrow_skip,width=5)
    self.arrow_spin.grid(row=0,column=1,padx=6)
    hint=ttk.Label(row,textvariable=self.arrow_hint,style='Muted.TLabel');hint.grid(row=0,column=2,sticky='w')
    row.bind('<Configure>',lambda e:hint.configure(wraplength=max(130,e.width-label.winfo_reqwidth()-self.arrow_spin.winfo_reqwidth()-20)))
    self.arrow_skip.trace_add('write',lambda *_:refresh_arrow_hint262(self));refresh_arrow_hint262(self)


def step_frame262(self,direction,count=1):
    if not self.index:return
    times=self.index.times
    at=len(times) if self.position>=self.index.duration else frame_context262(self.index,self.position)['current']['number']-1
    target=max(0,min(len(times)-1,at+(1 if direction>0 else -1)*max(1,int(count))))
    self.seek(times[target])


def precision_key262(self,event):
    if self.typing(event):return
    if event.keysym in ('Home','End'):self.jump_edge(event.keysym=='End')
    elif event.keysym in ('Left','Right'):
        if not self.index:return 'break'
        sign=1 if event.keysym=='Right' else -1
        if event.state&4:self.seek(self.position+5*sign)
        elif event.state&1:self.seek(self.position+sign)
        else:
            try:count=parse_arrow_skip262(self.arrow_skip.get())+1
            except ValueError as exc:self.status.set(str(exc));return 'break'
            self.step(sign,count)
    elif event.keysym=='space':self.play()
    elif event.keysym.lower()=='i':self.mark('a')
    elif event.keysym.lower()=='o':self.mark('b')
    elif event.keysym=='Delete':self.delete()
    else:return
    return 'break'


def install_precision_keys262(self):
    # Pierwszy bindtag przejmuje strzałki przed klasą Scale / Treeview. Dzięki
    # temu systemowy krok suwaka nie wykonuje dodatkowego, dużego przesunięcia.
    tag='PrecisionNav262_'+self.window._w.replace('.','_');self.precision_bindtag=tag
    def install(widget):
        if widget.winfo_class() not in ('Entry','TEntry','Text','Spinbox','TSpinbox','TCombobox'):
            widget.bindtags((tag,)+tuple(t for t in widget.bindtags() if t!=tag))
        for child in widget.winfo_children():install(child)
    install(self.window)
    for key in ('Left','Right','Home','End'):self.window.bind_class(tag,'<KeyPress-'+key+'>',self.key)


_mark261=EditWindow26.mark
_close261=EditWindow26.close
_seek261=EditWindow26.seek
_show261=show_scrub261
_clock261=update_edit_clock261


def mark_precise262(self,key):
    if not self.index:return
    target=min(self.position,self.index.times[-1])
    if self.shown_stamp is None or abs(self.shown_stamp-target)>.0000005:
        self.status.set('Poczekaj na wyświetlenie wybranej klatki przed ustawieniem Od / Do.');return
    self.pause();_mark261(self,key)
    self.status.set(('Od: pierwsza usuwana klatka. ' if key=='a' else 'Do: pierwsza zachowana klatka po wycięciu. ')+edit_time261(self.position))


def precise_seek262(self,t,dragging=False):
    _seek261(self,t,dragging);frame_labels262(self);neighbor_images262(self)


def show_precision262(self,stamp,ppm):
    _show261(self,stamp,ppm);frame_labels262(self);neighbor_images262(self)


def precise_clock262(self):
    _clock261(self)
    if hasattr(self,'side_info'):
        frame_labels262(self)
        if self.playing:neighbor_images262(self)


def close_precision262(self):
    if self.closed:return
    try:
        value=parse_arrow_skip262(self.arrow_skip.get());preferences=editor_preferences262();preferences['arrow_skip_frames']=value
        atomic_json(user_config_path().parent/'edytor_montazu.json',preferences)
    except (ValueError,OSError):pass
    if hasattr(self,'precision_bindtag'):
        for key in ('Left','Right'):
            try:self.window.unbind_class(self.precision_bindtag,'<KeyPress-'+key+'>')
            except tk.TclError:pass
    _close261(self)


def publish_precision262(self):
    with self.condition:
        if self.latest is None:return
        generation,position=self.latest;found=self.nearest(position)
        if found is None:return
        stamp,ppm=found;distance=abs(stamp-position);ctx=frame_context262(self.index,position);neighbors={}
        for name in ('previous','next'):
            item=ctx[name]
            if item and item['time'] in self.cache:neighbors[name]=(item['time'],self.cache[item['time']])
        signature=tuple((name,item[0]) for name,item in sorted(neighbors.items()))
        if self.last_published and self.last_published[0]==generation and distance>=self.last_published[1]-.0000001 and self.last_published[2]==signature:return
        self.last_published=(generation,distance,signature)
    self.events.put(('scrub_frame',(generation,position,stamp,ppm)))
    self.events.put(('neighbor_frames262',(generation,neighbors)))


def prefetch_precision262(self,generation,origin):
    with self.condition:
        if not self.latest or self.latest[0]!=generation or self.latest[1] not in self.cache:return
        ctx=frame_context262(self.index,self.latest[1]);missing=[ctx[n]['time'] for n in ('previous','next') if ctx[n] and ctx[n]['time'] not in self.cache]
    for stamp in missing:
        with self.condition:
            if self.cancel.is_set() or not self.latest or self.latest[0]!=generation:return
        self.decode_window(generation,stamp,origin)


EditWindow26.step=step_frame262
EditWindow26.key=precision_key262
EditWindow26.seek=precise_seek262
EditWindow26.mark=mark_precise262
EditWindow26.close=close_precision262
show_scrub261=show_precision262
update_edit_clock261=precise_clock262
ScrubPreview261.publish=publish_precision262
ScrubPreview261.prefetch_precision=prefetch_precision262



def packaged_precision262_test(paths,folder,report):
    global tk,ttk,filedialog,messagebox
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    require(parse_arrow_skip262('0')==0 and parse_arrow_skip262('2')+1==3,'Niepoprawne znaczenie pomijania klatek.')
    for value in ('-1','1.5','5001','abc',''):
        try:parse_arrow_skip262(value)
        except ValueError:pass
        else:raise ValueError('Zaakceptowano błędny skok strzałek.')
    root=tk.Tk();app=None;editor=None
    try:
        app=ConverterApp(root);root.deiconify()
        app.vars['FFMPEG_PATH'].set(paths['ffmpeg']);app.vars['FFPROBE_PATH'].set(paths['ffprobe'])
        entry=dict(id='precision262',path=str(Path(folder)/'montaz26/VFR_źródło.mkv'),filter='',enabled=True,status='waiting',output='',message='')
        app.entries.append(entry);editor=EditWindow26(app,entry,paths['ffmpeg'],paths['ffprobe'])
        def pump_until(test,seconds=8):
            until=time.monotonic()+seconds
            while not test() and time.monotonic()<until:root.update();time.sleep(.01)
            root.update();return test()
        require(pump_until(lambda:editor.index is not None),'Nie odczytano indeksu edytora precyzyjnego.')
        require(editor.arrow_skip.get()=='0','Domyślne pomijanie klatek nie wynosi zero.')
        context=frame_context262(editor.index,1.12)
        require(context['previous']['time']==.96 and context['next']['time']==1.16 and context['before']+1+context['after']==context['total'],
                'Podgląd sąsiadów nie respektuje rzeczywistych obrazów VFR.')
        def press(widget,key,state=0):
            widget.focus_force();root.update();widget.event_generate('<KeyPress-'+key+'>',state=state);root.update()
        editor.seek(.96);press(editor.slider,'Right')
        require(editor.position==1.12,'Domyślna klasa suwaka dodała własny duży skok do strzałki.')
        press(editor.slider,'Left');require(editor.position==.96,'Strzałka w lewo nie wybiera poprzedniej rzeczywistej klatki.')
        editor.arrow_skip.set('2');expected=editor.index.times[editor.index.times.index(.96)+3]
        press(editor.slider,'Right');require(editor.position==expected,'Pomijanie dwóch klatek nie dało skoku o trzy klatki.')
        press(editor.slider,'Left');require(editor.position==.96,'Konfigurowany skok w lewo ma inne znaczenie niż w prawo.')
        editor.seek(1.2);press(editor.slider,'Right',1);require(abs(editor.position-2.2)<.000001,'Shift przestał przesuwać o sekundę.')
        press(editor.slider,'Left',4);require(editor.position==0,'Ctrl przestał przesuwać o pięć sekund.')
        before=editor.position;press(editor.arrow_spin,'Right');require(editor.position==before,'Strzałka w polu liczbowym przesunęła film zamiast kursora.')
        report['checks'].append('Strzałki: rzeczywiste klatki VFR, 0 bez pomijania, ustawiany skok, Shift/Ctrl i brak dodatkowego kroku Scale')
        editor.arrow_skip.set('0');editor.seek(1.12)
        require(pump_until(lambda:editor.shown_stamp==1.12 and editor.neighbor_shown.get('previous')==.96 and editor.neighbor_shown.get('next')==1.16),
            'Nie pokazano wszystkich trzech sąsiednich obrazów. '+str(editor.neighbor_shown))
        require(all(photo.width()==ScrubPreview261.WIDTH and photo.height()==ScrubPreview261.HEIGHT for photo in editor.neighbor_photos.values()),
                'Podgląd Przed / Po został zredukowany przed dopasowaniem do okna.')
        report['checks'].append('Podgląd Przed / Po: pełna rozdzielczość klatek VFR trafia do skalowania; zgodne czasy i numery sąsiadów')
        require('26' in editor.side_titles['current'].get() and '25' in editor.side_titles['previous'].get() and '27' in editor.side_titles['next'].get(),
                'Numery obrazów przed / aktualny / po nie zgadzają się z pozycją.')
        require('25' in editor.frame_count.get() and '121' in editor.frame_count.get(),'Błędny licznik liczby klatek przed / po.')
        choose_neighbor262(editor,'previous');require(editor.position==.96,'Kliknięcie sąsiedniej miniatury nie przesuwa o jedną klatkę.')
        editor.seek(1.12);require(pump_until(lambda:editor.shown_stamp==1.12),'Brak dokładnego obrazu dla znacznika Od.')
        editor.mark_a_button.invoke();require(editor.a==1.12 and editor.start_text.get()==edit_time261(1.12),'Przycisk Zaznacz A nie ustawia dokładnej wyświetlonej klatki.')
        editor.seek(2.48);require(pump_until(lambda:editor.shown_stamp==2.48),'Brak dokładnego obrazu dla znacznika Do.')
        editor.mark_b_button.invoke();require(editor.b==2.48 and editor.end_text.get()==edit_time261(2.48),'Przycisk Zaznacz B nie ustawia końca bloku.');editor.add();require(len(editor.draft['cuts'])==1 and editor.draft['cuts'][0]['start']==1.12 and editor.draft['cuts'][0]['end']==2.48,'Nie zapisano dokładnych granic reklamy.')
        old_a=editor.a;editor.shown_stamp=None;editor.mark_a_button.invoke();require(editor.a==old_a,'Znacznik zapisał się przed pobraniem właściwego obrazu.')
        geometry=editor.window.geometry();editor.window.geometry('920x640+0+0');root.update()
        for button in (editor.mark_a_button,editor.mark_b_button):
            require(button.winfo_ismapped() and button.winfo_rooty()>=editor.timeline.winfo_rooty()+editor.timeline.winfo_height(),
                    'Przyciski A/B nie są widoczne pod osią czasu.')
            require(button.winfo_rootx()>=editor.window.winfo_rootx() and button.winfo_rootx()+button.winfo_width()<=editor.window.winfo_rootx()+editor.window.winfo_width(),
                    'Przycisk A/B wychodzi poza szerokość okna.')
        require(editor.table.winfo_height()>=60 and editor.table.winfo_rooty()+editor.table.winfo_height()<=editor.edit_page.winfo_rooty()+editor.edit_page.winfo_height(),
                'Przyciski A/B wypchnęły listę bloków poza okno.')
        require(editor.save_button.winfo_rooty()+editor.save_button.winfo_height()<=editor.window.winfo_rooty()+editor.window.winfo_height(),
                'Przyciski A/B wypchnęły zapis poza okno.')
        editor.window.geometry(geometry);root.update()
        report['checks'].append('Montaż: przyciski Zaznacz A / Zaznacz B pod osią, dokładne klatki i pola Od/Do, dodanie bloku oraz widoczna lista i zapis w oknie 920×640')
        editor.seek(editor.index.times[-1]);root.update();require(frame_context262(editor.index,editor.position)['after']==0 and 'next' not in editor.neighbor_shown,'Na końcu pozostał stary obraz następnej klatki.')
        editor.seek(0);root.update();require(frame_context262(editor.index,editor.position)['before']==0 and 'previous' not in editor.neighbor_shown,'Na początku pozostał stary obraz poprzedniej klatki.')
        press(editor.slider,'Left');require(editor.position==0,'Strzałka wyszła poza początek filmu.')
        report['checks'].append('Precyzja reklam: poprzednia / bieżąca / następna klatka, liczniki, klik miniatury i dokładne znaczniki Od / Do')
        editor.arrow_skip.set('4');editor.close();editor=None
        require(editor_preferences262().get('arrow_skip_frames')==4,'Nie zapamiętano pomijania klatek.')
        editor=EditWindow26(app,entry,paths['ffmpeg'],paths['ffprobe'])
        require(editor.arrow_skip.get()=='4','Ponownie otwarty edytor nie odczytał skoku strzałek.')
        editor.arrow_skip.set('0')
        report['checks'].append('Ustawienie skoku: zapamiętanie przy zamykaniu i odtworzenie w kolejnym edytorze, poza parametrami kodowania')
    finally:
        if editor:editor.close()
        if app:root.update_idletasks();app._destroy()
        else:root.destroy()





def compile_frame_selection263(timeline,index):
    """Jeden wybór klatek dla obu przebiegów i walidacji. Czasy Od/Do nadal
    wyznaczają wspólną mapę audio/SRT; całkowite indeksy eliminują rozbieżne
    zaokrąglanie granic po stronie Python / FFmpeg.
    """
    ordinals=index.data.get('ordinals')
    require(isinstance(ordinals,list) and len(ordinals)==len(index.times),'Indeks klatek wymaga ponownego odczytu źródła.')
    cuts=timeline['cuts'];skip=cuts+timeline.get('bad_frames',[]);start=timeline['start'];end=timeline['end']
    selected=[(n,t) for n,t in zip(ordinals,index.times) if start-.0000005<=t<end-.0000005
              and not any(a-.0000005<=t<b-.0000005 for a,b in skip)]
    require(selected,'Po wycięciach nie pozostała żadna klatka obrazu.')
    ranges=[]
    for n,t in selected:
        if ranges and ranges[-1][1]==n:ranges[-1][1]=n+1
        else:ranges.append([n,n+1])
    timeline['source_frame_ranges']=ranges
    if timeline.get('working_range'):
        chosen={n for n,t in selected};runs=[]
        for i,(n,t) in enumerate(zip(ordinals,index.times)):
            if n not in chosen:continue
            lower=(index.times[i-1]+t)/2 if i else t-.000005
            upper=(t+index.times[i+1])/2 if i+1<len(index.times) else index.duration-.0000005
            if runs and i==runs[-1][2]+1:runs[-1][1]=upper;runs[-1][2]=i
            else:runs.append([lower,upper,i])
        timeline['source_time_ranges']=[row[:2] for row in runs]
    origin=ts_mapped_time(start,cuts)
    timeline['expected_pts']=[ts_mapped_time(t,cuts)-origin for n,t in selected]


def preserve_encoded_candidate263(temporary,source,strict=False):
    temporary=Path(temporary)
    if not temporary.is_file() or temporary.stat().st_size<=0:return None
    target=temporary.parent/('DO_SPRAWDZENIA_'+Path(source).stem[:50]+'_'+uuid.uuid4().hex[:8]+temporary.suffix)
    require(not same_file(source,target),'Plik do sprawdzenia koliduje ze źródłem.')
    try:
        publish_subtitle(temporary,target,False);temporary.unlink(missing_ok=True);return target
    except OSError:
        if strict:raise
        # Gdy system plików odmawia przeniesienia, zachowujemy dotychczasowy
        # plik tymczasowy i podajemy pełną ścieżkę zamiast usuwać efekt pracy.
        return temporary



def packaged_cut_rounding263_test(paths,folder,report):
    work=Path(folder)/'granice263';work.mkdir();ff,fp=paths['ffmpeg'],paths['ffprobe']
    srt=work/'dialog.srt';srt.write_text('1\n00:00:00,500 --> 00:00:01,500\nPrzejście przez granicę\n\n2\n00:00:09,100 --> 00:00:10,500\nDialog po wycięciach\n',encoding='utf-8')
    details=[];first=None
    def execute(label,settings,entry,success=True):
        config=work/(label+'.json');atomic_json(config,dict(settings=settings,entries=[entry],cancel_path=str(work/'anuluj')))
        result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=180,**process_options())
        events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
        ended=[e for e in events if e['type']=='item_end'];errors=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
        if success:require(result.returncode==0 and ended and ended[-1]['status']=='done',label+': '+'; '.join(errors))
        else:require(result.returncode!=0 and ended and ended[-1]['status']=='error',label+': odrzucony plik został oznaczony jako gotowy.')
        return ended[-1],events
    for label,rate in [('fps30','30'),('fps2997','30000/1001')]:
        source=work/(label+'.mp4')
        preview_command([ff,'-v','error','-f','lavfi','-i',f'testsrc2=size=320x180:rate={rate}:duration=12',
            '-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=12','-i',str(srt),'-map','0:v','-map','1:a','-map','2:s',
            '-c:v','libx264','-preset','fast','-g','90','-bf','3','-c:a','aac','-b:a','96k','-c:s','mov_text',str(source)])
        index=FrameIndex26.load(fp,source);require(len(index.times)==360,'Nieprawidłowa liczba klatek materiału regresyjnego.')
        before=hashlib.sha256(source.read_bytes()).hexdigest()
        repair=normalise_ts_repair(dict(enabled=True,kind='edit26',mode='cut',source=ts_signature(source),
            cuts=[dict(start=index.times[a],end=index.times[b],enabled=True) for a,b in [(1,10),(31,41),(140,151),(241,251)]]))
        settings=dict(DEFAULTS,TARGET_SIZE_MB=1,FIRST_PASS_PRESET='fast',PRESET='slow',VIDEO_FILTER='scale=320:-2',THREADS=2,
            NORMALIZE=0,AUDIO_MIX_FILTER='',OVERWRITE=1,OUTPUT_DIR=str(work/'wyniki'),TEMP_DIR=str(work),FFMPEG_PATH=ff,FFPROBE_PATH=fp)
        settings['TRACKS_JSON']=json.dumps(dict(audio_mode='all',subtitles_mode='all_text',audio_copy=False))
        entry=dict(path=str(source),filter='',ts_repair=repair)
        ended,events=execute(label,settings,entry);output=Path(ended['output']);result=json.loads(Path(str(output)+'.montaz.json').read_text(encoding='utf-8'))
        require(result['verification']['frames']==320 and result['frame_selection']['expected_frames']==320,'Utracono klatkę przy zaokrągleniu granicy '+rate)
        require(result['frame_selection']['source_ranges']==[[0,1],[10,31],[41,140],[151,241],[251,360]],'Wybrano inną stronę granicy cięcia.')
        passes=[e for e in events if e['type']=='pass'];require(len(passes)==2 and all(e.get('total')==2 and not e.get('fallback') for e in passes),'Test nie wykonał prawdziwych dwóch przebiegów.')
        tracks=media_tracks(fp,output)['tracks'];sub=next(t for t in tracks if t['kind']=='subtitle')
        text=read_track_srt(ff,output,sub,work/(label+'_odczyt.srt'))
        expected=ts_mapped_time(9.1,ts_active_cuts(repair))
        require(any(abs(a-expected)<.003 and 'Dialog' in body for a,b,body in parse_srt_cues(text)),'Napisy po ułamkowych cięciach utraciły wspólny czas.')
        require(hashlib.sha256(source.read_bytes()).hexdigest()==before,'Zmieniono źródłowy MP4.')
        details.append(dict(rate=rate,source_frames=360,expected_frames=320,output_frames=result['verification']['frames'],passes=2,verified=True))
        report['checks'].append('Regresja granic '+rate+' fps: cztery cięcia, B-frames, analiza fast / wynik slow, pełne dwa przebiegi i napisy MP4')
        if first is None:first=(source,index,repair,settings,entry,output,hashlib.sha256(output.read_bytes()).hexdigest())
    source,index,repair,settings,entry,good,good_hash=first
    sample=dict(settings,TEST_MODE=1,TEST_START=str(index.times[22]),TEST_DURATION='4')
    ended,events=execute('probka30',sample,entry)
    data=json.loads(Path(ended['output']+'.montaz.json').read_text(encoding='utf-8'))
    require(data['verification']['frames']==108 and len([e for e in events if e['type']=='pass'])==2,'Ułamkowa granica próbki zgubiła klatkę lub jeden z przebiegów.')
    report['checks'].append('Regresja próbki: granica 1/30 sekundy, wspólne cięcia i dokładnie 108 klatek w dwóch przebiegach')
    wrong=dict(settings,TARGET_SIZE_MB=0,VIDEO_FILTER="select='not(eq(n,300))',scale=320:-2")
    ended,events=execute('celowy_brak_klatki',wrong,entry,False)
    require('oczekiwano 320 klatek, otrzymano 319' in ended['message'],'Kontrola przestała wykrywać brak jednej klatki.')
    review=Path(ended.get('output',''));require(review.is_file() and review.name.startswith('DO_SPRAWDZENIA_'),'Usunięto ukończony plik po błędzie kontroli.')
    require(FrameIndex26.load(fp,review).times,'Zachowany plik nie zawiera odtwarzalnego obrazu.')
    require(hashlib.sha256(good.read_bytes()).hexdigest()==good_hash,'Błędny wynik zastąpił wcześniejszy poprawny film.')
    report['checks'].append('Ochrona wyniku: faktyczny brak jednej klatki nadal blokuje status Gotowe, a ukończony plik zostaje do sprawdzenia')
    report['cut_rounding_regression']=details




def packaged_external_export266_test(paths,folder,report):
    """Regresja: napisy lokalne i wbudowane muszą używać tego samego montażu."""
    global tk,ttk,filedialog,messagebox
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    work=Path(folder)/'eksport_srt266';work.mkdir()
    text=('1\n00:00:00,200 --> 00:00:00,800\n<b>Żółć przed</b>\n\n'
          '2\n00:00:01,100 --> 00:00:01,400\nDo usunięcia\n\n'
          '3\n00:00:00,900 --> 00:00:02,200\nGranica\n\n'
          '4\n00:00:04,500 --> 00:00:07,500\nPrzez reklamę\n\n'
          '5\n00:00:09,000 --> 00:00:10,000\nPo reklamach\n')
    originals=[]
    for subdir,encoding in [('windows','cp1250'),('utf8','utf-8')]:
        dest=work/subdir;dest.mkdir();path=dest/'napisy.pol.srt';path.write_bytes(text.encode(encoding));originals.append(path)
    items=normalise_external_subtitles([dict(external_srt_item(path),encoding='auto') for path in originals])
    absent=dict(external_srt_item(work/'nieistniejące.srt'),enabled=False)
    source=work/'film.mkv'
    preview_command([paths['ffmpeg'],'-v','error','-y','-f','lavfi','-i','testsrc2=size=160x90:rate=25:duration=12',
        '-i',str(originals[1]),'-map','0:v:0','-map','1:s:0','-c:v','libx264','-preset','ultrafast','-c:s','srt',str(source)])
    before={path:hashlib.sha256(path.read_bytes()).hexdigest() for path in [source]+originals}
    repair=normalise_ts_repair(dict(kind='edit26',source=ts_signature(source),enabled=True,mode='cut',
        cuts=[dict(id=str(i),start=a,end=b,enabled=True) for i,(a,b) in enumerate([(6,7),(1,2),(5,6.5)])]))
    track=next(t for t in media_tracks(paths['ffprobe'],source)['tracks'] if t['kind']=='subtitle')
    expected=[(.2,.8,'Żółć przed'),(.9,1.,'Granica'),(1.,1.2,'Granica'),(3.5,4.,'Przez reklamę'),(4.,4.5,'Przez reklamę'),(6.,7.,'Po reklamach')]
    def check(result,count):
        require(len(result['written'])==count and not result['errors'] and not result['cancelled'],'Nie wyeksportowano kompletu napisów: '+repr(result))
        for name in result['written']:
            cues=parse_srt_cues(Path(name).read_text(encoding='utf-8'))
            require(cues==expected,'Zewnętrzne / wbudowane SRT mają inne czasy lub treść po montażu: '+repr(cues))
    mixed=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[track['index']],work/'wspólne',repair=repair,external_subtitles=items+[absent])
    check(mixed,3);require(len(set(mixed['written']))==3,'Pliki SRT o takich samych nazwach zastąpiły się nawzajem.')
    report['checks'].append('Eksport SRT: wbudowane, UTF-8 i Windows-1250; wspólne cięcia, nakładanie, podział granic i polskie litery')
    repeated=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[track['index']],work/'wspólne',repair=repair,external_subtitles=items)
    require(not repeated['written'] and len(repeated['skipped'])==3,'Powtórny eksport nadpisał istniejące kopie bez zgody.')
    replaced=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[],work/'wspólne',overwrite=True,repair=repair,external_subtitles=items)
    check(replaced,2)
    uncut=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[],work/'bez_cięcia',plain_text=False,external_subtitles=items)
    require(len(uncut['written'])==2 and all(parse_srt_cues(Path(name).read_text(encoding='utf-8'))==parse_srt_cues(text) for name in uncut['written']),
            'Wyłączenie cięć / czyszczenia zmieniło zewnętrzne napisy.')
    report['checks'].append('Eksport samych zewnętrznych SRT: wybór wielu plików, opcjonalne cięcia / formatowanie, pomijanie i zastępowanie kopii')
    safety=work/'ochrona';safety.mkdir();collision=external_subtitle_export_path(source,items[0],safety);collision.write_text(text,encoding='utf-8')
    protected=external_srt_item(collision);protected['enabled']=False
    rejected=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[],safety,overwrite=True,external_subtitles=[items[0],protected])
    require(rejected['errors'] and not rejected['written'] and collision.read_text(encoding='utf-8')==text,'Eksport zastąpił oryginalny SRT dodany do listy.')
    empty=dict(repair,cuts=[dict(id='całość',start=0,end=12,enabled=True)])
    rejected=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[],work/'puste',repair=empty,external_subtitles=items[:1])
    require(not rejected['written'] and rejected['errors'] and not list((work/'puste').glob('*.srt')),'Zapisano pusty SRT po wycięciu wszystkich napisów.')
    cancel=threading.Event()
    stopped=export_subtitles_srt(paths['ffmpeg'],paths['ffprobe'],source,[],work/'przerwane',cancel=cancel,
        notify=lambda *_:cancel.set(),external_subtitles=items[:1])
    require(stopped['cancelled'] and not stopped['written'] and not list((work/'przerwane').glob('*.srt')),'Anulowany eksport pozostawił wynik.')
    require(all(hashlib.sha256(path.read_bytes()).hexdigest()==digest for path,digest in before.items()),'Eksport zmienił oryginalny film lub SRT.')
    report['checks'].append('Ochrona oryginałów SRT: kolizja także przy zastępowaniu, anulowanie, odznaczone pliki i brak pustych wyników')
    video_only=work/'film_bez_napisów.mkv'
    preview_command([paths['ffmpeg'],'-v','error','-y','-i',str(source),'-map','0:v:0','-c','copy',str(video_only)])
    video_hash=hashlib.sha256(video_only.read_bytes()).hexdigest()
    saved_environment={key:os.environ.get(key) for key in ('APPDATA','XDG_CONFIG_HOME')}
    gui_config=work/'konfiguracja_okna';gui_config.mkdir()
    for key in saved_environment:os.environ[key]=str(gui_config)
    root=tk.Tk();app=None;selector=None
    try:
        app=ConverterApp(root);app.vars['FFMPEG_PATH'].set(paths['ffmpeg']);app.vars['FFPROBE_PATH'].set(paths['ffprobe'])
        entry=dict(id='eksport266',path=str(video_only),filter='',enabled=True,status='waiting',output='',message='',external_subtitles=copy.deepcopy(items[:1]))
        app.entries.append(entry);queue_before=copy.deepcopy(app.entries)
        selector=TrackSelector(app,[entry],paths['ffmpeg'],paths['ffprobe'],export_only=True,repair_override=dict(repair,source=ts_signature(video_only)))
        selector.window.withdraw();deadline=time.monotonic()+15
        while selector.loading and time.monotonic()<deadline:root.update();time.sleep(.02)
        require(not selector.loading and selector.info is not None,'Okno eksportu nie wczytało napisów.')
        require(not any('external' not in track for track in selector.pool('subtitle')),'Test nie używa filmu bez wbudowanych napisów.')
        require(selector.add_srt_button.winfo_manager()=='pack' and selector.table.exists('external:'+items[0]['id']),
                'Brak zewnętrznego SRT lub przycisku dodawania w oknie eksportu.')
        selector.set_chosen('subtitle',{'external:'+items[0]['id']})
        require(not selector.export_button.instate(['disabled']) and selector.use_ts_cuts.get(),'Sam zewnętrzny SRT nie włącza eksportu z cięciami.')
        selector.export_directory.set(str(work/'okno'));selector.export_button.invoke();deadline=time.monotonic()+15
        while selector.exporting and time.monotonic()<deadline:root.update();time.sleep(.02)
        written=list((work/'okno').glob('*.srt'));require(len(written)==1 and parse_srt_cues(written[0].read_text(encoding='utf-8'))==expected,
                'Przycisk eksportu pominął zaznaczone zewnętrzne napisy lub wycięcia.')
        added,errors=selector.add_srt_files([str(originals[1])]);require(len(added)==1 and not errors and selector.table.exists(added[0]),'Nie można dodać SRT bezpośrednio do eksportu.')
        selector.set_chosen('subtitle',set(added));selector.use_ts_cuts.set(False);selector.export_directory.set(str(work/'okno_bez_cięcia'))
        selector.export_button.invoke();deadline=time.monotonic()+15
        while selector.exporting and time.monotonic()<deadline:root.update();time.sleep(.02)
        written=list((work/'okno_bez_cięcia').glob('*.srt'));require(len(written)==1 and len(parse_srt_cues(written[0].read_text(encoding='utf-8')))==5,'Odznaczenie cięć w oknie nadal przycinało SRT.')
        require(app.entries==queue_before,'Sam eksport / dodanie lokalnego SRT zmieniło zapisaną kolejkę.')
        require(hashlib.sha256(video_only.read_bytes()).hexdigest()==video_hash,'Eksport samych napisów zmienił film bez wbudowanych napisów.')
        report['checks'].append('Okno Eksportuj tylko SRT: wspólna lista, bezpośrednie dodawanie pliku, eksport zewnętrzny bez wbudowanych i przełącznik cięć')
    finally:
        if selector:selector.close()
        if app:app._destroy()
        else:root.destroy()
        for key,value in saved_environment.items():
            if value is None:os.environ.pop(key,None)
            else:os.environ[key]=value



def packaged_preview_quality268_test(report):
    global tk,ttk
    import tkinter as tk
    from tkinter import ttk
    import builtins
    root=tk.Tk();root.geometry('420x290+0+0')
    try:
        width,height=480,270
        pixels=bytes(channel for y in range(height) for x in range(width) for channel in (x%256,(x//256)*120+y%120,(13*x+7*y)%256))
        photo=tk.PhotoImage(master=root,data=f'P6\n{width} {height}\n255\n'.encode()+pixels,format='PPM')
        holder=ttk.Frame(root);holder.pack(fill='both',expand=True)
        picture=precision_picture265(holder);picture.pack(fill='both',expand=True);picture.configure(image=photo,text='')
        metrics=[]
        def inspect():
            image=picture.scaled_image or picture.raw_image
            row=[image.get(x,image.height()//2) for x in range(image.width())]
            distinct=len(set(row));longest=1;run=1
            for before,after in zip(row,row[1:]):
                run=run+1 if before==after else 1;longest=max(longest,run)
            require(distinct>=image.width()*.75 and longest<=2,
                f'Podgląd jest złożony z powiększonych bloków: {distinct} kolorów / {image.width()} pikseli, blok {longest} pikseli.')
            require(image.width()<=picture.winfo_width() and image.height()<=picture.winfo_height(),'Podgląd wychodzi poza przeznaczone pole.')
            require(picture.raw_image.width()==width and picture.raw_image.height()==height,'Zmiana okna uszkodziła klatkę źródłową.')
            return dict(box=[picture.winfo_width(),picture.winfo_height()],image=[image.width(),image.height()],distinct_colors=distinct,max_repeated_run=longest,method=getattr(picture,'render_method','stare'))
        for size in ('158x104','240x152','400x252'):
            root.geometry(size);root.update();root.update_idletasks();metrics.append(inspect())
        if getattr(sys,'frozen',False):require(picture.render_method=='lanczos','Pakiet nie zawiera wysokiej jakości skalowania Pillow.')
        importer=builtins.__import__
        def without_pillow(name,*args,**kwargs):
            if name=='PIL' or name.startswith('PIL.'):raise ImportError('Test wariantu bez Pillow')
            return importer(name,*args,**kwargs)
        try:
            builtins.__import__=without_pillow;picture.configure(image=photo);root.geometry('158x104');root.update();metrics.append(inspect())
            require(picture.render_method=='tk','Nie sprawdzono wariantu pliku .py bez Pillow.')
        finally:builtins.__import__=importer
        picture.configure(image='',text='—');root.update();require(picture.scaled_image is None and picture.raw_image is None,'Puste pole zachowało poprzedni obraz.')
        report['preview_quality']=metrics
        report['checks'].append('Jakość podglądu: drobne szczegóły bez bloków, Lanczos, zmiana rozmiaru okna i czytelny wariant .py bez Pillow')
    finally:root.destroy()



def packaged_index_progress269_test(paths,folder,report):
    global tk,ttk,filedialog,messagebox
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    meter=IndexProgress269(100,started=0)
    early=meter.update(10,250,now=1);steady=meter.update(20,500,now=2)
    require(early['eta'] is None and abs(steady['eta']-8)<.001 and steady['fraction']==.2,'ETA nie respektuje rozgrzania lub szybkości indeksowania.')
    stalled=meter.update(20,500,now=8);require(stalled['eta'] is None and stalled['fraction']==.2 and stalled['stalled'],'Zatrzymany odczyt nadal pokazuje pewny czas pozostały.')
    unknown=IndexProgress269(0,started=0).update(20,500,now=2)
    wrong=IndexProgress269(10,started=0).update(30,750,now=2)
    require(unknown['fraction'] is None and unknown['eta'] is None and wrong['fraction'] is None and wrong['eta'] is None,'Nieznana / błędna długość filmu daje pozorny procent lub ETA.')
    meter=IndexProgress269(100,started=0);meter.update(10,250,now=1);state=meter.update(20,500,now=2)
    require('00:00:08' in index_progress_text269(state) and '20%' in index_progress_text269(state),'Opis postępu nie pokazuje ETA i procentu.')
    end=meter.update(100,2500,stage='done',now=10);require(end['fraction']==1 and end['eta']==0,'Koniec indeksowania nie pokazuje 100%.')
    report['checks'].append('Indeksowanie: ETA po rozgrzaniu, wygładzanie szybkości, nieznana / błędna długość i brak fałszywego czasu przy zatrzymaniu danych')
    source=Path(folder)/'montaz26/VFR_źródło.mkv';before=hashlib.sha256(source.read_bytes()).hexdigest();events=[]
    index=FrameIndex26.load(paths['ffprobe'],source,force=True,progress=events.append)
    require(events[0]['stage']=='starting' and events[-1]['stage']=='done' and events[-1]['fraction']==1,'Brak rozpoczęcia / zakończenia realnego odczytu indeksu.')
    require(any(e['stage']=='scanning' and e['frames']>0 and e['processed']>0 for e in events),'Postęp nie pochodzi z faktycznie odczytanych klatek.')
    require(any(e['stage']=='finalizing' for e in events),'Nie pokazano etapu zapisu indeksu.')
    fractions=[e['fraction'] for e in events if e['fraction'] is not None];require(fractions==sorted(fractions),'Pasek postępu cofa się podczas skanu.')
    cached=[];again=FrameIndex26.load('nie_uruchamiaj_ffprobe_przy_cache',source,progress=cached.append)
    require(again.times==index.times and cached[-1]['stage']=='cached' and not any(e['stage']=='scanning' for e in cached),'Gotowy indeks wymaga ponownego pełnego skanu.')
    cancel=threading.Event();cancel_events=[]
    def cancel_at_frame(state):
        cancel_events.append(state)
        if state['stage']=='scanning' and state['frames']>0:cancel.set()
    try:FrameIndex26.load(paths['ffprobe'],source,force=True,cancel=cancel,progress=cancel_at_frame)
    except InterruptedError:pass
    else:raise ValueError('Nie przerwano indeksowania.')
    require(not any(e['stage']=='done' for e in cancel_events),'Przerwany skan został oznaczony jako gotowy.')
    require(FrameIndex26.load('nie_uruchamiaj_ffprobe_przy_cache',source).times==index.times,'Przerwany skan uszkodził wcześniejszy poprawny indeks.')
    require(hashlib.sha256(source.read_bytes()).hexdigest()==before,'Indeksowanie zmieniło plik źródłowy.')
    report['checks'].append('Indeksowanie rzeczywistego VFR: postęp, etap zapisu, odczyt cache bez FFprobe i anulowanie z zachowaniem poprawnego indeksu / oryginału')
    saved={key:os.environ.get(key) for key in ('APPDATA','XDG_CONFIG_HOME')};config=Path(folder)/'konfiguracja_postep269';config.mkdir()
    for key in saved:os.environ[key]=str(config)
    root=tk.Tk();app=None;editor=None
    try:
        app=ConverterApp(root);app.vars['FFMPEG_PATH'].set(paths['ffmpeg']);app.vars['FFPROBE_PATH'].set(paths['ffprobe'])
        entry=dict(id='postep269',path=str(source),filter='',enabled=True,status='waiting',output='',message='');app.entries.append(entry)
        editor=EditWindow26(app,entry,paths['ffmpeg'],paths['ffprobe']);editor.window.geometry('1220x698+0+0')
        require(str(editor.index_bar.cget('mode'))=='indeterminate','Brak animacji przed poznaniem długości filmu.')
        def pump_until(condition,seconds=15):
            deadline=time.monotonic()+seconds
            while not condition() and time.monotonic()<deadline:root.update();time.sleep(.01)
            root.update();return condition()
        require(pump_until(lambda:editor.index is not None),'Okno nie ukończyło odczytu indeksu.')
        require('100%' in editor.status.get() and not editor.index_bar.winfo_manager(),'Po zakończeniu pozostał aktywny pasek skanowania.')
        meter=IndexProgress269(100,started=0);meter.update(10,250,now=1);state=meter.update(20,500,now=2)
        editor.events.put(('index_progress',state));require(pump_until(lambda:editor.index_progress_state is state),'Nie przekazano postępu z kolejki wątku do okna.')
        require(str(editor.index_bar.cget('mode'))=='determinate' and abs(float(editor.index_bar.cget('value'))-20)<.001 and '00:00:08' in editor.status.get(),
                'Pasek i opis ETA nie odzwierciedlają danych skanu.')
        require(editor.save_button.winfo_rooty()+editor.save_button.winfo_height()<=editor.window.winfo_rooty()+editor.window.winfo_height(),'Pasek wypchnął zapis poza okno laptopa.')
        require(editor.table.winfo_rooty()+editor.table.winfo_height()<=editor.edit_page.winfo_rooty()+editor.edit_page.winfo_height(),'Pasek wypchnął listę wycięć poza zakładkę.')
        editor.events.put(('index_progress',unknown));require(pump_until(lambda:editor.index_progress_state is unknown),'Nie obsłużono nieznanej długości filmu.')
        require(str(editor.index_bar.cget('mode'))=='indeterminate' and 'brak wiarygodnej' in editor.status.get(),'Nieznana długość pokazuje pozorny postęp procentowy.')
        editor.index=None;editor.events.put(('error','Test błędu indeksowania'))
        require(pump_until(lambda:editor.status.get()=='Test błędu indeksowania'),'Nie pokazano błędu indeksowania.')
        require(not editor.index_bar.winfo_manager(),'Pasek animuje się po błędzie skanu.')
        report['checks'].append('Okno Montaż i analiza: animacja startu, procent i ETA z wątku, zatrzymanie po końcu / błędzie oraz widoczna lista i zapis na ekranie laptopa')
    finally:
        if editor:editor.close()
        if app:app._destroy()
        else:root.destroy()
        for key,value in saved.items():
            if value is None:os.environ.pop(key,None)
            else:os.environ[key]=value


def packaged_external_conversion2610_test(paths,folder,report):
    global tk,ttk,filedialog,messagebox
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    work=Path(folder)/'konwersja_srt2610';work.mkdir()
    source=Path(folder)/'audio_napisy/Film ą {test}.mkv'
    original_source=hashlib.sha256(source.read_bytes()).hexdigest()
    external=work/'Dodatkowe.pol.srt';second=work/'Additional.eng.srt'
    first_text='1\n00:00:00,250 --> 00:00:01,600\nZewnętrzny SRT: zażółć gęślą jaźń.\n'
    changed_text=first_text.replace('Zewnętrzny SRT:','Zmieniony zewnętrzny SRT:')
    external.write_bytes(first_text.encode('cp1250'))
    second.write_text('1\n00:00:00,300 --> 00:00:01,700\nSecond external subtitle.\n',encoding='utf-8')
    saved={key:os.environ.get(key) for key in ('APPDATA','XDG_CONFIG_HOME')}
    for key in saved:os.environ[key]=str(work/'config')
    root=tk.Tk();app=None;selector=None;events=[];errors=[]
    original_error=messagebox.showerror
    messagebox.showerror=lambda title,text,*args,**kwargs:errors.append(str(text))
    try:
        app=ConverterApp(root)
        settings=dict(OUTPUT_DIR=str(work/'wyniki'),TEMP_DIR=str(work/'temp'),OUTPUT_FORMAT='matroska',OUTPUT_EXTENSION='mkv',
            MOVFLAGS='',TARGET_SIZE_MB=.15,TEST_MODE=0,VIDEO_FILTER='scale=160:-2',PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',
            THREADS=2,FFMPEG_PATH=paths['ffmpeg'],FFPROBE_PATH=paths['ffprobe'],NORMALIZE=0,AUDIO_MIX_FILTER='',AUDIO_NORMALIZE_FILTER='')
        for key,value in settings.items():app.vars[key].set(value)
        app.mode.set('crf')
        entry=dict(id='zewnetrzne2610',path=str(source),filter='',enabled=True,status='waiting',output='',message='')
        app.entries.append(entry);app._queue_changed();app.tree.selection_set(entry['id'])
        handle=app._handle_event
        def record(event):events.append(copy.deepcopy(event));handle(event)
        app._handle_event=record
        def until(condition,timeout=40):
            deadline=time.monotonic()+timeout
            while not condition() and time.monotonic()<deadline:root.update();time.sleep(.01)
            root.update();require(condition(),'Upłynął czas oczekiwania na GUI / konwersję SRT.')
        def open_tracks():
            result=TrackSelector(app,[entry],paths['ffmpeg'],paths['ffprobe'])
            until(lambda:not result.loading)
            require(result.info is not None,'Nie odczytano ścieżek w oknie SRT.')
            return result
        def convert(status='done'):
            events.clear();errors.clear();app.start_job()
            require(app.running,'Nie rozpoczęto konwersji: '+'; '.join(errors))
            until(lambda:not app.running,90)
            require(entry['status']==status,'Konwersja z GUI: oczekiwano '+status+', otrzymano '+entry['status']+' '+entry.get('message','')+' '+app.fatal_error)
            return Path(entry['output'])
        def captions(output):
            result=[]
            for track in media_tracks(paths['ffprobe'],output)['tracks']:
                if track['kind']=='subtitle':
                    data,_=preview_command([paths['ffmpeg'],'-v','error','-i',str(output),'-map','0:'+str(track['index']),'-f','srt','-'],None)
                    result.append((track,data.decode('utf-8')))
            return result
        selector=open_tracks();internal=next(t for t in selector.pool('subtitle') if 'external' not in t)
        selector.set_chosen('subtitle',{internal['index']});selector.apply();selector=None
        previous=convert();previous_hash=hashlib.sha256(previous.read_bytes()).hexdigest()
        require(len(captions(previous))==1,'Wynik bazowy powinien mieć jedną ścieżkę wbudowaną.')
        selector=open_tracks();added,issues=selector.add_srt_files([str(external)])
        require(len(added)==1 and not issues,'Nie dodano SRT w oknie konwersji.')
        selector.apply();selector=None
        restored=app._read_queue(app._queue_path())[0]
        require(restored['external_subtitles'][0]['enabled'],'Zapis kolejki zgubił zaznaczenie zewnętrznego SRT.')
        selector=open_tracks()
        require('external:'+restored['external_subtitles'][0]['id'] in selector.chosen['subtitle'],'Ponowne otwarcie okna zgubiło zaznaczenie SRT.')
        selector.close();selector=None
        both=convert();out=captions(both)
        require(both!=previous and len(out)==2 and any('Zewnętrzny SRT: zażółć' in text for _,text in out),'Nie dołączono zewnętrznego SRT obok wbudowanych po wcześniejszej konwersji filmu.')
        require(hashlib.sha256(previous.read_bytes()).hexdigest()==previous_hash,'Nadpisano wcześniejszy wynik bez zgody.')
        report['checks'].append('Regresja SRT z GUI: dodanie, zapis i ponowne otwarcie wyboru; CRF zachowuje wewnętrzne i zewnętrzne napisy mimo istniejącego wcześniejszego MKV')
        unchanged_hash=hashlib.sha256(both.read_bytes()).hexdigest()
        repeated=convert('skipped');require(repeated==both,'Identyczne zadanie zmieniło nazwę wyniku.')
        external.write_bytes(changed_text.encode('cp1250'))
        changed=convert();out=captions(changed)
        require(changed!=both and any('Zmieniony zewnętrzny SRT:' in text for _,text in out),'Zmiana SRT pod tą samą ścieżką nie trafiła do nowego MKV.')
        require(hashlib.sha256(both.read_bytes()).hexdigest()==unchanged_hash,'Zmiana napisów nadpisała wcześniejszy wynik.')
        report['checks'].append('Regresja nazw wyników: identyczne zadanie jest pomijane, edycja treści SRT daje nowy MKV, poprzednie wyniki pozostają nienaruszone')
        selector=open_tracks();added,issues=selector.add_srt_files([str(second)])
        require(len(added)==1 and not issues,'Nie dodano drugiego SRT.')
        selector.set_chosen('subtitle',{t['index'] for t in selector.external_tracks()});selector.apply();selector=None
        app.mode.set('size');app.vars['TARGET_SIZE_MB'].set('.15')
        multiple=convert();out=captions(multiple)
        require(len(out)==2 and [t['language'] for t,_ in out]==['pol','eng'],'Dwa przebiegi nie zachowały wybranych języków zewnętrznych SRT.')
        require('Zmieniony zewnętrzny SRT:' in out[0][1] and 'Second external subtitle.' in out[1][1],'Nie zachowano treści obu plików SRT.')
        passes=[e for e in events if e['type']=='pass'];require(len(passes)==2 and all(e['total']==2 and not e.get('fallback') for e in passes),'Nie wykonano pełnego kodowania dwuprzebiegowego.')
        require(hashlib.sha256(source.read_bytes()).hexdigest()==original_source and external.read_bytes()==changed_text.encode('cp1250'),'Konwersja zmieniła źródło filmu lub SRT.')
        report['checks'].append('Dwa zewnętrzne SRT z GUI: Windows-1250 i UTF-8, wyłączenie napisów wbudowanych, języki i treść w pełnym kodowaniu dwuprzebiegowym')
        app.vars['OUTPUT_FORMAT'].set('mp4');app.vars['OUTPUT_EXTENSION'].set('mp4');app.vars['MOVFLAGS'].set('+faststart')
        app.mode.set('crf')
        selector=open_tracks()
        require(selector.initial_settings['OUTPUT_FORMAT']=='mp4','Okno ścieżek pomija wybrany format MP4.')
        external_id=next(t['index'] for t in selector.external_tracks() if t['external']['path']==str(external))
        selector.set_chosen('subtitle',{internal['index'],external_id});selector.apply();selector=None
        for size_mode in (False,True):
            app.mode.set('size' if size_mode else 'crf')
            output=convert();out=captions(output)
            require(output.suffix=='.mp4' and len(out)==2,'Dodanie zewnętrznego SRT zmieniło wybrany MP4 lub zgubiło ścieżkę.')
            require(all(track['codec_name']=='mov_text' for track,_ in out),'Napisy zewnętrzne nie są prawidłowymi ścieżkami tekstowymi MP4.')
            require(any('Zmieniony zewnętrzny SRT:' in text for _,text in out),'MP4 nie zawiera treści zewnętrznego pliku.')
            require(all(len(parse_srt_cues(text))>0 for _,text in out),'MP4 zawiera pustą ścieżkę zamiast wybranych napisów.')
            if size_mode:require(len([e for e in events if e['type']=='pass'])==2,'MP4 nie ukończył obu przebiegów.')
        report['checks'].append('MP4 z GUI: wbudowane i zewnętrzne SRT razem jako mov_text, polskie znaki, pełna treść w CRF i dwóch przebiegach, zachowanie wybranego kontenera')
        index=FrameIndex26.load(paths['ffprobe'],source)
        entry['ts_repair']=normalise_ts_repair(dict(enabled=True,kind='edit26',mode='cut',source=ts_signature(source),
            cuts=[dict(start=index.snap(.8),end=index.snap(1.),enabled=True)],analysis=index.data['analysis']))
        app._queue_changed();output=convert();out=captions(output)
        require(output.suffix=='.mp4' and len(out)==2,'Montaż MP4 zgubił wewnętrzne lub zewnętrzne napisy.')
        external_cues=next(parse_srt_cues(text) for _,text in out if 'Zmieniony zewnętrzny SRT:' in text)
        require(abs(external_cues[0][0]-.25)<.06 and abs(external_cues[-1][1]-1.4)<.06,'Zewnętrzny SRT w MP4 nie otrzymał wspólnych cięć i przeliczenia czasu.')
        require(len([e for e in events if e['type']=='pass'])==2,'Montaż MP4 z zewnętrznym SRT nie wykonał obu przebiegów.')
        report['checks'].append('MP4 z wycięciami i zewnętrznym SRT: dwa przebiegi, obie ścieżki napisów i sprawdzone czasy po wspólnym montażu')
    finally:
        messagebox.showerror=original_error
        if selector:selector.close()
        if app:
            if app.running:
                app.stop_job()
                deadline=time.monotonic()+5
                while app.running and time.monotonic()<deadline:root.update();time.sleep(.01)
            app._destroy()
        else:root.destroy()
        for key,value in saved.items():
            if value is None:os.environ.pop(key,None)
            else:os.environ[key]=value


def packaged_empty_subtitles2611_test(paths,folder,report):
    work=Path(folder)/'puste_sciezki2611';work.mkdir()
    source=Path(folder)/'audio_napisy/Film ą {test}.mkv'
    info=media_tracks(paths['ffprobe'],source);internal=next(t for t in info['tracks'] if t['kind']=='subtitle')
    empty=work/'Puste_w_probce.pol.srt';active=work/'Widoczne.eng.srt'
    empty.write_text('1\n00:00:00,050 --> 00:00:00,150\nPrzed próbką.\n\n2\n00:00:01,800 --> 00:00:01,950\nPo próbce.\n',encoding='utf-8')
    active.write_text('1\n00:00:00,600 --> 00:00:00,800\nVisible subtitle.\n',encoding='utf-8')
    items=[dict(external_srt_item(empty),default=True,title='Wybrana pusta ścieżka'),external_srt_item(active)]
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (source,empty,active)}
    settings=dict(DEFAULTS,OUTPUT_DIR=str(work/'wyniki'),TEMP_DIR=str(work/'temp'),TARGET_SIZE_MB=0,TEST_MODE=1,
        TEST_START='00:00:00.500',TEST_DURATION='00:00:01',PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',THREADS=2,
        VIDEO_FILTER='scale=160:-2',NORMALIZE=0,AUDIO_MIX_FILTER='',AUDIO_NORMALIZE_FILTER='',
        FFMPEG_PATH=paths['ffmpeg'],FFPROBE_PATH=paths['ffprobe'])
    spec=normalise_track_spec(dict(audio_mode='all',subtitles_mode='selected',subtitles=[track_rule(internal)]))
    entry=dict(path=str(source),filter='',tracks=spec,external_subtitles=items)
    def run(label,current,chosen):
        config=work/(label+'.json')
        current=dict(current,OUTPUT_DIR=str(work/label))
        atomic_json(config,dict(settings=current,entries=[chosen],cancel_path=str(work/'stop')))
        result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL,timeout=90,**process_options())
        events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
        done=next((e for e in events if e['type']=='item_end' and e.get('status')=='done'),None)
        errors=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
        require(result.returncode==0 and done,label+': '+'; '.join(errors))
        output=Path(done['output']);subs=[t for t in media_tracks(paths['ffprobe'],output)['tracks'] if t['kind']=='subtitle']
        texts=[]
        for track in subs:
            data,_=preview_command([paths['ffmpeg'],'-v','error','-i',str(output),'-map','0:'+str(track['index']),'-f','srt','-'],None)
            texts.append(data.decode('utf-8'))
        return subs,texts,events
    details=[]
    for fmt,extension in [('mp4','mp4'),('mov','mov'),('matroska','mkv')]:
        for two_pass in (False,True):
            current=dict(settings,OUTPUT_FORMAT=fmt,OUTPUT_EXTENSION=extension,MOVFLAGS='+faststart' if fmt in ('mp4','mov') else '',TARGET_SIZE_MB=.15 if two_pass else 0)
            subs,texts,events=run(fmt+('_dwa' if two_pass else '_crf'),current,entry)
            require(len(subs)==3 and [t['language'] for t in subs]==['pol','pol','eng'],fmt+': zgubiono wybraną pustą ścieżkę albo zmieniono kolejność / język.')
            require(not texts[1].strip() and 'Visible subtitle.' in texts[2] and texts[0].strip(),fmt+': dodano sztuczny tekst albo pomylono ścieżki.')
            require(subs[1].get('disposition',{}).get('default')==1,fmt+': utracono domyślny wybór pustej ścieżki.')
            require(subs[1]['title']==items[0]['title'],fmt+': zgubiono nazwę pustej ścieżki napisów.')
            require(all(t['codec_name']==('subrip' if fmt=='matroska' else 'mov_text') for t in subs),fmt+': błędny kodek napisów.')
            require(any(e['type']=='log' and 'Zachowuję wybraną ścieżkę napisów:' in e.get('text','') for e in events),'Brak informacji o zachowaniu pustej ścieżki.')
            passes=[e for e in events if e['type']=='pass'];require(len(passes)==(2 if two_pass else 1),'Nie wykonano żądanej liczby przebiegów.')
            details.append(dict(format=fmt,two_pass=two_pass,subtitle_tracks=len(subs),empty_track_preserved=True,no_synthetic_text=True))
    report['empty_subtitle_tracks']=details
    report['checks'].append('Pusta wybrana ścieżka zewnętrzna w MP4/MOV/MKV: CRF i dwa przebiegi, kolejność, język, nazwa i domyślność; brak sztucznego tekstu')
    only=dict(entry,tracks=normalise_track_spec(dict(audio_mode='all',subtitles_mode='none')),external_subtitles=items[:1])
    subs,texts,_=run('tylko_pusta',dict(settings,OUTPUT_FORMAT='mp4',OUTPUT_EXTENSION='mp4',MOVFLAGS='+faststart'),only)
    require(len(subs)==1 and subs[0]['language']=='pol' and not texts[0].strip(),'MP4 zgubił jedyną zaznaczoną ścieżkę, bo brak w niej dialogów w próbce.')
    report['checks'].append('MP4: jedyna zaznaczona ścieżka zewnętrznego SRT pozostaje dostępna również przy zerowej liczbie dialogów w próbce')
    cut_file=work/'Usuwane.pol.srt';cut_file.write_text('1\n00:00:00,100 --> 00:00:00,300\nUsuwany dialog.\n',encoding='utf-8')
    index=FrameIndex26.load(paths['ffprobe'],source)
    cut_entry=dict(entry,external_subtitles=[external_srt_item(cut_file)],ts_repair=normalise_ts_repair(dict(
        enabled=True,kind='edit26',mode='cut',source=ts_signature(source),cuts=[dict(start=0,end=index.snap(1.6),enabled=True)])))
    subs,texts,_=run('montaz',dict(settings,TEST_MODE=0,OUTPUT_FORMAT='mp4',OUTPUT_EXTENSION='mp4',MOVFLAGS='+faststart'),cut_entry)
    require(len(subs)==2 and all(not t.strip() for t in texts),'Montaż usunął całe ścieżki zamiast tylko dialogów w zaznaczonym przedziale.')
    report['checks'].append('MP4 po wycięciach: puste ścieżki wbudowane i zewnętrzne pozostają w kontenerze, usunięte dialogi nie są przywracane')
    disabled=dict(only,external_subtitles=[dict(items[0],enabled=False,default=False)])
    subs,texts,_=run('odznaczona',dict(settings,OUTPUT_FORMAT='mp4',OUTPUT_EXTENSION='mp4',MOVFLAGS='+faststart'),disabled)
    require(not subs,'Odznaczona ścieżka napisów została dodana do MP4.')
    require(all(hashlib.sha256(p.read_bytes()).hexdigest()==value for p,value in before.items()),'Konwersja zmieniła oryginał filmu lub SRT.')
    report['checks'].append('Zachowanie wyboru SRT: zaznaczone puste ścieżki są zachowane, odznaczone pomijane; oryginały filmu i napisów pozostają nienaruszone')


# 2.6.12 — zgrubny zakres przed jakimkolwiek dekodowaniem pełnego indeksu.
class RangePicker2612:
    def __init__(self,app,entry,ffmpeg,ffprobe,tab=0):
        self.app=app;self.entry=entry;self.ffmpeg=ffmpeg;self.ffprobe=ffprobe;self.tab=tab
        self.path=entry['path'];self.closed=False;self.cancel=threading.Event();self.preview_cancel=threading.Event()
        self.events=queue.Queue();self.threads=[];self.pending=None;self.generation=0;self.duration=0.;self.position=0.;self.loading=True
        self.stream=entry_settings(app.collect_settings(),entry)['VIDEO_STREAM']
        self.window=app._modal('Wybierz fragment przed indeksowaniem • '+Path(self.path).name,'950x700');app._ts_window=self
        self.window.minsize(650,540);self.window.protocol('WM_DELETE_WINDOW',self.close)
        body=ttk.Frame(self.window,padding=14,style='Panel.TFrame');body.pack(fill='both',expand=True);body.columnconfigure(0,weight=1);body.rowconfigure(2,weight=1)
        ttk.Label(body,text='Najpierw wybierz potrzebny fragment',style='Section.TLabel').grid(row=0,column=0,sticky='w')
        ttk.Label(body,text='Szybki podgląd bez pełnego indeksu. Czasy odnoszą się do oryginału. Dokładne cięcia ustawisz w następnym oknie.',wraplength=820,style='Muted.TLabel').grid(row=1,column=0,sticky='ew',pady=(5,10))
        self.picture=precision_picture265(body,text='Odczytuję informacje o filmie…');self.picture.grid(row=2,column=0,sticky='nsew')
        self.clock=tk.StringVar(value='—');ttk.Label(body,textvariable=self.clock,style='Section.TLabel').grid(row=3,column=0,sticky='w',pady=5)
        self.slider=ttk.Scale(body,from_=0,to=1,command=self.scrub);self.slider.grid(row=4,column=0,sticky='ew',pady=5)
        row=ttk.Frame(body);row.grid(row=5,column=0,sticky='ew');row.columnconfigure(1,weight=1)
        self.start_text=tk.StringVar(value='00:00:00.000');self.end_text=tk.StringVar(value='00:00:00.000')
        for n,(title,variable) in enumerate([('Początek zakresu',self.start_text),('Koniec zakresu',self.end_text)]):
            ttk.Label(row,text=title).grid(row=n,column=0,sticky='w',padx=(0,8),pady=3)
            field=ttk.Entry(row,textvariable=variable,width=18);field.grid(row=n,column=1,sticky='ew',pady=3)
            ttk.Button(row,text='Z podglądu',command=lambda v=variable:v.set(edit_time261(self.position))).grid(row=n,column=2,padx=8)
            ttk.Button(row,text='Pokaż',command=lambda v=variable:self.show_time(v)).grid(row=n,column=3)
        self.status=tk.StringVar(value='Odczyt metadanych — bez indeksowania klatek.')
        ttk.Label(body,textvariable=self.status,wraplength=820,style='Muted.TLabel').grid(row=6,column=0,sticky='ew',pady=10)
        actions=ttk.Frame(body);actions.grid(row=7,column=0,sticky='ew')
        self.index_button=ttk.Button(actions,text='Indeksuj wybrany fragment',command=self.accept,style='Accent.TButton',state='disabled');self.index_button.pack(side='right')
        ttk.Button(actions,text='Anuluj',command=self.close).pack(side='right',padx=8)
        self.full_button=ttk.Button(actions,text='Indeksuj cały film',command=lambda:self.accept(True),state='disabled');self.full_button.pack(side='left')
        self.window.grab_set();self.window.after(40,self.poll);self.worker(self.read_info)
    def worker(self,fn):
        thread=threading.Thread(target=fn,daemon=True);self.threads.append(thread);thread.start()
    def read_info(self):
        try:
            info=media_tracks(self.ffprobe,self.path,self.cancel)
            videos=[t for t in info['streams'] if t.get('codec_type')=='video'];match=re.fullmatch(r'0:v:(\d+)',self.stream)
            video=videos[int(match[1])] if match and int(match[1])<len(videos) else next((v for v in videos if self.stream=='0:'+str(v['index'])),{})
            duration=float(video.get('duration') or info['format'].get('duration') or 0)
            require(math.isfinite(duration) and duration>0,'Nie można odczytać długości filmu do wyboru zakresu.')
            self.events.put(('info',duration))
        except InterruptedError:pass
        except Exception as exc:self.events.put(('error',str(exc)))
    def show_time(self,variable):
        try:self.slider.set(max(0,min(self.duration,parse_edit_time261(variable.get()))))
        except (ValueError,TypeError) as exc:self.status.set(str(exc))
    def scrub(self,value):
        if self.loading or self.closed:return
        self.position=max(0,min(self.duration,float(value)));self.clock.set('Oryginał: '+edit_time261(self.position)+' / '+edit_time261(self.duration))
        self.generation+=1;self.preview_cancel.set()
        if self.pending:self.window.after_cancel(self.pending)
        self.pending=self.window.after(100,self.preview)
    def preview(self):
        self.pending=None;token=self.generation;cancel=threading.Event();self.preview_cancel=cancel
        stamp=min(max(0,self.duration-.05),self.position)
        def read():
            try:
                frame=preview_frame(self.ffmpeg,self.path,self.stream,stamp,bounds=(900,440),cancel=cancel)
                if not cancel.is_set():self.events.put(('preview',(token,frame['png'])))
            except InterruptedError:pass
            except Exception as exc:
                if not cancel.is_set():self.events.put(('preview_error',(token,str(exc))))
        self.worker(read)
    def accept(self,whole=False):
        if self.loading:return
        try:
            start,end=parse_edit_time261(self.start_text.get()),parse_edit_time261(self.end_text.get())
            if not whole:require(0<=start<end<=self.duration+.001,'Wpisz początek mniejszy od końca, wewnątrz długości filmu.')
            span=False if whole else [start,min(end,self.duration)]
            if not whole:
                saved=normalise_ts_repair(self.entry.get('ts_repair'))
                if saved.get('source')==ts_signature(self.path) and saved.get('range'):
                    for i,value in enumerate(saved['range']):
                        if span[i]==parse_edit_time261(edit_time261(value)):span[i]=value
            self.close();return EditWindow26(self.app,self.entry,self.ffmpeg,self.ffprobe,self.tab,working_range=span)
        except (ValueError,OSError) as exc:
            if not self.closed:self.status.set(str(exc))
            else:messagebox.showerror('Montaż',str(exc))
    def poll(self):
        if self.closed:return
        for _ in range(20):
            try:kind,data=self.events.get_nowait()
            except queue.Empty:break
            if kind=='info':
                self.duration=data;self.loading=False
                repair=normalise_ts_repair(self.entry.get('ts_repair'))
                span=repair.get('range') if repair.get('source')==ts_signature(self.path) else None
                start,end=span or [0,data];start=max(0,min(start,data));end=max(start,min(end,data))
                self.start_text.set(edit_time261(start));self.end_text.set(edit_time261(end))
                self.slider.configure(to=data);self.slider.set(start)
                self.index_button.state(['!disabled']);self.full_button.state(['!disabled'])
                self.status.set('Wybierz zakres na suwaku lub wpisz czasy. Indeks obejmie ten fragment z zapasem dekodera. W TS wyszukanie miejsca może wymagać odczytu pakietów.')
            elif kind=='error':self.status.set(data)
            elif kind=='preview':
                token,png=data
                if token==self.generation:self.image=tk.PhotoImage(data=png);self.picture.configure(image=self.image,text='')
            elif kind=='preview_error':
                token,reason=data
                if token==self.generation:self.status.set('Podgląd: '+reason)
        self.window.after(30,self.poll)
    def close(self):
        if self.closed:return
        self.closed=True;self.cancel.set();self.preview_cancel.set()
        if self.pending:self.window.after_cancel(self.pending)
        for thread in self.threads:
            if thread.is_alive():thread.join(timeout=.3)
        self.app._ts_window=None;self.window.destroy()


def _packaged_range2612_test(paths,folder,report):
    work=Path(folder)/'zakres2612';work.mkdir();ff,fp=paths['ffmpeg'],paths['ffprobe']
    long=work/'trzy_godziny.mp4'
    preview_command([ff,'-v','error','-f','lavfi','-i','color=c=navy:size=64x36:rate=2:duration=10800','-c:v','libx264','-preset','ultrafast','-g','20','-threads','2',str(long)],timeout=180)
    started=time.monotonic();progress=[]
    bounded=FrameIndex26.load(fp,long,working_range=[4200,6600],progress=progress.append)
    elapsed=time.monotonic()-started
    require(len(bounded.times)==4800 and bounded.times[0]==4200 and bounded.duration==6600,'Nieprawidłowy zakres 40 minut z nagrania 3h.')
    require(bounded.data['scanned_frames']<4850 and bounded.data['decoded_window'][0]>=4185 and bounded.data['decoded_window'][1]<6605,'Indeks zdekodował materiał poza niezbędnym zapasem.')
    require(progress[-1]['duration']==2400 and progress[-1]['fraction']==1,'Postęp / ETA używa długości całego filmu.')
    cached=FrameIndex26.load('nie_uruchamiaj_ffprobe',long,working_range=[4200,6600]);require(cached.times==bounded.times,'Cache zakresu nie jest używany.')
    other=FrameIndex26.load(fp,long,working_range=[6600,6603]);require(other.times[0]==6600 and len(other.times)==6,'Zmiana zakresu użyła starego indeksu.')
    cancel=threading.Event();cancel.set()
    try:FrameIndex26.load(fp,long,cancel=cancel,working_range=[4200,6600]);raise ValueError('Anulowanie indeksowania zostało zignorowane.')
    except InterruptedError:pass
    report['range_metrics']=dict(source_seconds=10800,selected_seconds=2400,indexed_frames=len(bounded.times),decoded_frames=bounded.data['scanned_frames'],decoded_window=bounded.data['decoded_window'],elapsed_seconds=round(elapsed,3),synthetic_fps=2)
    report['checks'].append('Zakres 01:10–01:50 z 3h: rzeczywiście ograniczony odczyt, PTS, postęp 40 minut, cache zależny od zakresu i anulowanie')
    text='1\n00:00:07,500 --> 00:00:08,500\nPrzez początek\n\n2\n00:00:09,500 --> 00:00:11,500\nPrzez wycięcie\n\n3\n00:00:14,000 --> 00:00:15,000\nPóźniejszy dialog\n\n4\n00:00:15,500 --> 00:00:16,500\nPrzez koniec\n\n5\n00:00:18,000 --> 00:00:19,000\nPoza zakresem\n'
    srt=work/'Polskie.srt';srt.write_text(text,encoding='utf-8');source=work/'vfr.mkv'
    preview_command([ff,'-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=30:duration=20',
        '-f','lavfi','-i','sine=frequency=440:sample_rate=48000:duration=20','-f','lavfi','-i','sine=frequency=880:sample_rate=48000:duration=20','-i',str(srt),
        '-map','0:v','-map','1:a','-map','2:a','-map','3:s','-vf',"select='not(eq(mod(n,5),4))'",'-fps_mode','vfr',
        '-c:v','libx264','-preset','fast','-g','90','-bf','3','-c:a','aac','-c:s','srt','-metadata:s:s:0','language=pol',str(source)])
    before={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (source,srt)}
    index=FrameIndex26.load(fp,source,working_range=[8,16]);low=index.times[0];high=index.duration
    cuts=[dict(start=index.snap(10),end=index.snap(11),enabled=True),dict(start=index.snap(13),end=index.snap(13.5),enabled=True)]
    repair=normalise_ts_repair(dict(enabled=True,kind='edit26',mode='cut',source=ts_signature(source),range=[low,high],cuts=cuts))
    expected,stats=remap_srt(text,ts_active_cuts(repair),low,high-low)
    external=external_srt_item(srt)
    internal=next(t for t in media_tracks(fp,source)['tracks'] if t['kind']=='subtitle')
    exported=export_subtitles_srt(ff,fp,source,[internal['index']],work/'eksport',repair=repair,external_subtitles=[external])
    require(len(exported['written'])==2 and not exported['errors'],'Eksport zakresu SRT: '+str(exported))
    wanted=parse_srt_cues(expected)
    for name in exported['written']:require(parse_srt_cues(Path(name).read_text(encoding='utf-8-sig'))==wanted,'Inna mapa eksportu SRT wewnętrznego i zewnętrznego.')
    report['checks'].append('SRT: wspólna mapa zakresu i dokładnych cięć, usunięcie wpisów poza zakresem, skrócenie granic, przesunięcie czasów i osobny eksport')
    base=dict(DEFAULTS,TEST_MODE=0,TARGET_SIZE_MB=0,CRF=28,PRESET='fast',FIRST_PASS_PRESET='fast',VIDEO_FILTER='scale=320:-2',THREADS=2,
        NORMALIZE=0,AUDIO_MIX_FILTER='',OVERWRITE=1,OUTPUT_DIR=str(work/'wyniki'),TEMP_DIR=str(work),FFMPEG_PATH=ff,FFPROBE_PATH=fp)
    base['TRACKS_JSON']=json.dumps(dict(audio_mode='all',subtitles_mode='all_text',audio_copy=False))
    entry=dict(path=str(source),filter='',ts_repair=repair,external_subtitles=[external])
    ts=work/'zegar.ts'
    preview_command([ff,'-v','error','-i',str(source),'-map','0:v','-map','0:a','-c','copy','-f','mpegts',str(ts)])
    scenarios=[('crf','mp4',1,entry),('dwa_przebiegi','matroska',2,entry),
               ('bez_ciec','mp4',1,dict(entry,ts_repair=dict(repair,cuts=[]))),('probka','mp4',1,entry),
               ('ts_zegar','mp4',2,dict(entry,path=str(ts),ts_repair=dict(repair,source=ts_signature(ts))))]
    for name,fmt,passes,current in scenarios:
        scoped=FrameIndex26.load(fp,current['path'],working_range=current['ts_repair']['range'])
        current=copy.deepcopy(current);current['ts_repair']['range']=[scoped.times[0],scoped.duration]
        for cut in current['ts_repair']['cuts']:
            cut['start']=scoped.snap(cut['start']);cut['end']=scoped.snap(cut['end'])
        start,end=(9,12) if name=='probka' else (scoped.times[0],scoped.duration)
        mapped,_=remap_srt(text,ts_active_cuts(current['ts_repair']),start,end-start);wanted=parse_srt_cues(mapped)
        config=work/(name+'.json');settings=dict(base,OUTPUT_FORMAT=fmt,OUTPUT_EXTENSION='mkv' if fmt=='matroska' else 'mp4',TARGET_SIZE_MB=1 if passes==2 else 0,MOVFLAGS='' if fmt=='matroska' else '+faststart')
        if name=='probka':settings.update(TEST_MODE=1,TEST_START='00:00:09',TEST_DURATION='00:00:03')
        atomic_json(config,dict(settings=settings,entries=[current],cancel_path=str(work/'anuluj')))
        result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180,**process_options())
        events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
        ended=[e for e in events if e['type']=='item_end'];errors=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
        require(result.returncode==0 and ended and ended[-1]['status']=='done',name+': '+'; '.join(errors)+' '+result.stdout.decode(errors='replace')[-1500:])
        output=Path(ended[-1]['output']);tracks=media_tracks(fp,output)['tracks'];subs=[t for t in tracks if t['kind']=='subtitle']
        require(len(subs)==(1 if name=='ts_zegar' else 2) and len([t for t in tracks if t['kind']=='audio'])==2,'Zakres zgubił wybraną ścieżkę audio lub SRT.')
        for n,track in enumerate(subs):
            actual=parse_srt_cues(read_track_srt(ff,output,track,work/(name+str(n)+'.srt')))
            require(len(actual)==len(wanted) and all(abs(a-x)<.003 and abs(b-y)<.003 and body==caption for (a,b,body),(x,y,caption) in zip(actual,wanted)),'Napisy w filmie różnią się od eksportu SRT.')
        pass_events=[e for e in events if e['type']=='pass'];require(len(pass_events)==passes and not any(e.get('fallback') for e in pass_events),'Nie wykonano żądanej liczby przebiegów.')
        montage=json.loads(Path(str(output)+'.montaz.json').read_text(encoding='utf-8'));require(montage['verification']['max_pts_error']<=.003,'Błąd PTS po cięciach zakresu.')
        report['checks'].append('Zakres / montaż: '+name+', B-frames, dwie ścieżki audio, '+('zewnętrzny SRT' if name=='ts_zegar' else 'SRT wewnętrzny i zewnętrzny')+', kontrola liczby klatek i PTS wyniku')
    require(all(hashlib.sha256(p.read_bytes()).hexdigest()==digest for p,digest in before.items()),'Zakres zmienił oryginał filmu lub SRT.')
    root=tk.Tk();app=None;picker=None;editor=None;keepers=[]
    try:
        app=ConverterApp(root);app.vars['FFMPEG_PATH'].set(ff);app.vars['FFPROBE_PATH'].set(fp)
        item=dict(id='zakres2612',enabled=True,status='waiting',output='',message='',**entry);app.entries.append(item)
        unchanged=copy.deepcopy(item);picker=RangePicker2612(app,item,ff,fp);keepers.append(picker);deadline=time.monotonic()+15
        while picker.loading and time.monotonic()<deadline:root.update();time.sleep(.01)
        require(not picker.loading and item==unchanged,'Wybór zgrubny zmienił kolejkę przed zapisem.')
        picker.start_text.set('00:00:08.000');picker.end_text.set('00:00:16.000');editor=picker.accept();keepers.append(editor);picker=None;deadline=time.monotonic()+20
        while editor.index is None and time.monotonic()<deadline:root.update();time.sleep(.01)
        require(editor.index and editor.index.data.get('working_range') and editor.slider.cget('from')>=8,'Edytor nie ograniczył indeksu / suwaka do zakresu.')
        require(editor.view[0]>=8 and 'Fragment:' in editor.clock.get(),'Brak lokalnego czasu lub widoczny materiał sprzed zakresu.')
        editor.jump_edge(False);require(editor.position==editor.index.times[0],'Home opuszcza zakres.')
        editor.jump_edge(True);require(editor.position==editor.index.times[-1],'End opuszcza zakres.')
        require(editor.value().get('range')==[low,high] and item==unchanged,'Zakres nie trafia do wartości edycji lub zmienia kolejkę przed zapisem.')
        item['ts_repair']=editor.value();app._save_queue();restored=app._read_queue(app._queue_path())
        require(any(e.get('ts_repair')==item['ts_repair'] for e in restored),'Kolejka utraciła zakres roboczy.')
        report['checks'].append('Okno zakresu bez pełnego indeksu; edytor ograniczony do fragmentu, czas oryginału i lokalny, Home/End, anulowanie bez zmiany kolejki')
    finally:
        if picker:picker.close()
        if editor:editor.close()
        if app:app._destroy()
        else:root.destroy()
        # Okna i ich zmienne Tcl zwalniamy w wątku głównym, po zakończeniu
        # anulowanych prac podglądu; test używa update(), nie mainloop().
        for owner in keepers:
            for worker in owner.threads:
                if worker.is_alive():worker.join(timeout=3)
        keepers.clear();__import__('gc').collect()


def packaged_range2612_test(paths,folder,report):
    # Odtwarzamy nie-UTF-8 domyślne kodowanie odczytu Path w Windows 3.13.
    # Tylko w teście; normalna praca aplikacji nie zmienia biblioteki pathlib.
    original=Path.read_text;implicit=[];explicit_srt=[]
    def windows_read(path,encoding=None,errors=None,**kwargs):
        if encoding is None:implicit.append(str(path))
        elif path.suffix.lower()=='.srt':explicit_srt.append((str(path),encoding))
        return original(path,encoding=encoding or 'cp1250',errors=errors,**kwargs)
    Path.read_text=windows_read
    try:_packaged_range2612_test(paths,folder,report)
    finally:Path.read_text=original
    require(len(explicit_srt)>=2 and not any(Path(p).suffix.lower()=='.srt' for p in implicit),
            'Test SRT wymaga jawnego kodowania UTF-8 także przy domyślnym CP1250.')
    report['windows_encoding_regression']=dict(simulated_default='cp1250',explicit_srt_reads=len(explicit_srt),implicit_srt_reads=0,
        note='Symulacja kodowania odczytu plików w teście; nie zastępuje uruchomienia EXE pod Windows.')
    report['checks'].append('Windows / CP1250: pełny test zakresu, eksportu SRT i konwersji odczytuje UTF-8 jawnie; polskie litery nie powodują fałszywego błędu')


def packaged_index_reuse2614_test(paths,folder,report):
    work=Path(folder)/'cache2614';work.mkdir();ff,fp=paths['ffmpeg'],paths['ffprobe']
    source=work/'PTS_2997.mp4';srt=work/'dialog.pol.srt'
    text='1\n00:00:01,000 --> 00:00:02,500\nZażółć gęślą jaźń\n\n2\n00:00:03,000 --> 00:00:04,000\nDialog przed cięciem\n\n3\n00:00:05,000 --> 00:00:06,500\nPrzejście\n\n4\n00:00:08,000 --> 00:00:10,000\nPo wycięciu\n'
    srt.write_text(text,encoding='utf-8')
    preview_command([ff,'-v','error','-f','lavfi','-i','testsrc2=size=192x108:rate=30000/1001:duration=12',
        '-f','lavfi','-i','sine=frequency=660:sample_rate=48000:duration=12','-i',str(srt),
        '-map','0:v','-map','0:v','-map','1:a','-map','2:s',
        '-filter:v:0',"select='not(eq(mod(n,7),6))'",'-filter:v:1',"select='not(eq(mod(n,5),4))'",'-fps_mode','vfr',
        '-c:v','libx264','-preset','fast','-g','60','-bf','3','-threads','2','-c:a','aac','-c:s','mov_text',str(source)])
    original_hash=hashlib.sha256(source.read_bytes()).hexdigest()
    full=FrameIndex26.load(fp,source);span=[1.05,9.15];states=[]
    cached=FrameIndex26.load('nie_uruchamiaj_ffprobe',source,working_range=span,progress=states.append)
    expected=[t for t in full.times if span[0]-.0000005<=t<span[1]-.0000005]
    require(cached.times==expected and states[-1]['stage']=='cached' and states[-1]['cache_source']=='full',
            'Fragment nie wykorzystał pełnego indeksu bez FFprobe.')
    require(not any(s['stage'] in ('scanning','seeking') for s in states),'Odczyt pełnego indeksu uruchomił skan.')
    exact=frame_index_effective2614(cached.data)
    require(any(abs(t-round(t,3))>.000001 for t in exact),'Materiał testowy nie ma granic pomiędzy milisekundami.')
    del cached
    again=FrameIndex26.load('nie_uruchamiaj_ffprobe',source,working_range=exact)
    require(again.times==expected,'Indeksu nie znaleziono pod dokładnymi granicami klatek.')
    report['checks'].append('Cache: pełny indeks → fragment i ponowny odczyt po dokładnych granicach klatek; FFprobe celowo niedostępny')
    directory=user_config_path().parent/'cache_2_6'
    def must_scan(path,**kwargs):
        try:FrameIndex26.load('nie_uruchamiaj_ffprobe',path,**kwargs)
        except (FileNotFoundError,OSError):return
        raise ValueError('Niezgodny indeks został użyty mimo zmiany źródła / ścieżki / polityki lub wymuszonego skanu.')
    before={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.glob('*.zjson')}
    must_scan(source,working_range=exact,force=True)
    must_scan(source,working_range=exact,decode_repair=True)
    must_scan(source,working_range=exact,stream='0:v:1')
    stat=source.stat()
    try:
        os.utime(source,ns=(stat.st_atime_ns,stat.st_mtime_ns+2_000_000_000));must_scan(source,working_range=exact)
    finally:os.utime(source,ns=(stat.st_atime_ns,stat.st_mtime_ns))
    stop=threading.Event();stop.set()
    try:FrameIndex26.load(fp,source,working_range=exact,cancel=stop);raise ValueError('Anulowanie nie zatrzymało odczytu cache.')
    except InterruptedError:pass
    require(before=={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in directory.glob('*.zjson')},'Nieudany / anulowany skan uszkodził wcześniejsze indeksy.')
    FrameIndex26.load(fp,source,stream='0:v:1')
    second=FrameIndex26.load('nie_uruchamiaj_ffprobe',source,stream='0:v:1',working_range=span)
    require(second.data['stream']=='0:v:1' and second.times!=expected,'Pomylono ścieżki obrazu podczas używania cache.')
    report['checks'].append('Cache: zmienione źródło, inna ścieżka, naprawa i wymuszony skan nie używają niezgodnych danych; anulowanie chroni wcześniejsze indeksy')
    # Emulujemy stary plik 2.6.12/13: jeden klucz wpisanych czasów,
    # bez aliasu rzeczywistych granic i bez pola polityki dekodowania.
    legacy=work/'dawny_fragment.mp4';shutil.copy2(source,legacy)
    old=FrameIndex26.load(fp,legacy,working_range=span);effective=frame_index_effective2614(old.data)
    old.data.pop('decode_repair',None)
    for p in directory.glob('*.zjson'):
        data=read_frame_index2614(p,ts_signature(legacy),'0:v:0',False)
        if data is not None:p.unlink()
    old_key=frame_index_key2614(ts_signature(legacy),'0:v:0',False,span)
    (directory/(old_key+'.zjson')).write_bytes(zlib.compress(json.dumps(old.data).encode('utf-8')))
    migrated=FrameIndex26.load('nie_uruchamiaj_ffprobe',legacy,working_range=effective)
    require(migrated.times==old.times,'Dawny indeks nie został odnaleziony po dopasowaniu granic do klatek.')
    smaller=[2.1,5.4];states=[]
    narrow=FrameIndex26.load('nie_uruchamiaj_ffprobe',legacy,working_range=smaller,progress=states.append)
    require(narrow.times==[t for t in old.times if smaller[0]-.0000005<=t<smaller[1]-.0000005]
            and states[-1]['cache_source']=='subset','Mniejszy fragment nie używa zapisanego większego zakresu.')
    must_scan(legacy,working_range=[.1,11.5])
    report['checks'].append('Cache dawnych wersji: migracja wpisanych granic na rzeczywiste klatki oraz mniejszy fragment z większego zakresu bez dekodowania')
    # Nieprawidłowy pojedynczy plik nie blokuje zdrowego pełnego indeksu.
    direct=directory/(frame_index_key2614(ts_signature(source),'0:v:0',False,exact)+'.zjson')
    direct.write_bytes(b'niekompletny zapis')
    recovered=FrameIndex26.load('nie_uruchamiaj_ffprobe',source,working_range=exact)
    require(recovered.times==expected,'Uszkodzony indeks fragmentu zablokował użycie poprawnego pełnego indeksu.')
    report['checks'].append('Cache: uszkodzony zapis fragmentu jest pomijany i odbudowywany z poprawnego pełnego indeksu')
    # Rzeczywiste kodowanie ze wspólną mapą PTS z indeksu pełnego filmu.
    cuts=[dict(start=again.snap(2.1),end=again.snap(2.9),enabled=True),dict(start=again.snap(5.4),end=again.snap(5.9),enabled=True)]
    repair=normalise_ts_repair(dict(enabled=True,kind='edit26',mode='cut',source=ts_signature(source),range=exact,cuts=cuts))
    entry=dict(path=str(source),filter='',ts_repair=repair,external_subtitles=[external_srt_item(srt)])
    settings=dict(DEFAULTS,TEST_MODE=0,TARGET_SIZE_MB=1,FIRST_PASS_PRESET='fast',PRESET='slow',VIDEO_FILTER='scale=192:-2',THREADS=2,
        NORMALIZE=0,AUDIO_MIX_FILTER='',OVERWRITE=1,OUTPUT_DIR=str(work/'wyniki'),TEMP_DIR=str(work),FFMPEG_PATH=ff,FFPROBE_PATH=fp,
        OUTPUT_FORMAT='mp4',OUTPUT_EXTENSION='mp4',MOVFLAGS='+faststart')
    settings['TRACKS_JSON']=json.dumps(dict(audio_mode='all',subtitles_mode='all_text',audio_copy=False))
    config=work/'konwersja.json';atomic_json(config,dict(settings=settings,entries=[entry],cancel_path=str(work/'anuluj')))
    result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180,**process_options())
    events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
    ended=[e for e in events if e['type']=='item_end'];errors=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
    require(result.returncode==0 and ended and ended[-1]['status']=='done','Konwersja z cache: '+'; '.join(errors))
    passes=[e for e in events if e['type']=='pass'];require(len(passes)==2 and not any(e.get('fallback') for e in passes),'Konwersja z cache nie wykonała dwóch przebiegów.')
    output=Path(ended[-1]['output']);montage=json.loads(Path(str(output)+'.montaz.json').read_text(encoding='utf-8'))
    timeline=ts_timeline(source,repair,full.duration);compile_frame_selection263(timeline,full)
    require(montage['verification']['frames']==len(timeline['expected_pts']) and montage['verification']['max_pts_error']<=.003,'Cache zmienił wybór klatek / PTS.')
    wanted=parse_srt_cues(remap_srt(text,ts_active_cuts(repair),exact[0],exact[1]-exact[0])[0])
    tracks=media_tracks(fp,output)['tracks'];subs=[t for t in tracks if t['kind']=='subtitle']
    require(len(subs)==2,'Konwersja z cache zgubiła wybrany wewnętrzny lub zewnętrzny SRT.')
    for i,track in enumerate(subs):
        actual=parse_srt_cues(read_track_srt(ff,output,track,work/f'wynik_{i}.srt'))
        require(len(actual)==len(wanted) and all(abs(a-x)<.003 and abs(b-y)<.003 and caption==body for (a,b,caption),(x,y,body) in zip(actual,wanted)),'Cache zmienił mapę SRT.')
    report['checks'].append('Pełny indeks → fragment z cięciami: prawdziwe dwa przebiegi, VFR 29,97, audio, wewnętrzny i zewnętrzny SRT; ścisła kontrola klatek i PTS')
    # Dwa rzeczywiste otwarcia okna z granicami, których nie da się
    # przedstawić dokładnie w polach GG:MM:SS.mmm.
    root=tk.Tk();app=None;picker=None;editor=None;original_load=FrameIndex26.__dict__['load'];requests=[];keepers=[]
    try:
        app=ConverterApp(root);app.vars['FFMPEG_PATH'].set(ff);app.vars['FFPROBE_PATH'].set(fp)
        item=dict(id='cache2614',enabled=True,status='waiting',output='',message='',**entry);app.entries.append(item)
        def cached_load(cls,probe,path,*args,**kwargs):
            if same_file(Path(path),source):probe='nie_uruchamiaj_ffprobe';requests.append(copy.deepcopy(kwargs.get('working_range')))
            return original_load.__func__(cls,probe,path,*args,**kwargs)
        FrameIndex26.load=classmethod(cached_load)
        for iteration in range(2):
            picker=RangePicker2612(app,item,ff,fp);keepers.append(picker);deadline=time.monotonic()+15
            while picker.loading and time.monotonic()<deadline:root.update();time.sleep(.01)
            require(not picker.loading,'Nie odczytano metadanych w oknie zakresu.')
            editor=picker.accept();keepers.append(editor);picker=None;deadline=time.monotonic()+15
            while editor.index is None and time.monotonic()<deadline:root.update();time.sleep(.01)
            require(editor.index is not None and editor.index_progress_state.get('stage')=='cached',
                    'Ponowne otwarcie edycji: '+editor.status.get()+'; zakres='+repr(requests[-1] if requests else None)+'; stan='+repr(editor.index_progress_state))
            require(requests[-1]==exact and editor.index.times==expected,'Pola czasu zaokrągliły rzeczywiste granice klatek.')
            if iteration==0:
                editor.a=editor.index.snap(3.7);editor.b=editor.index.snap(4.1);editor.add()
            item['ts_repair']=editor.value();app._save_queue();editor.close();editor=None;root.update()
        require(len(item['ts_repair']['cuts'])==len(cuts)+1,'Ponowne otwarcie zgubiło zmienioną listę cięć.')
        report['checks'].append('GUI: dwa otwarcia zapisanego montażu z ułamkowymi granicami, zachowanie dokładnych czasów i cięć; brak FFprobe podczas ładowania indeksu')
    finally:
        FrameIndex26.load=original_load
        if picker:picker.close()
        if editor:editor.close()
        if app:root.update_idletasks();app._destroy()
        else:root.destroy()
        for owner in keepers:
            for worker in owner.threads:
                if worker.is_alive():worker.join(timeout=3)
        keepers.clear();__import__('gc').collect()
    require(hashlib.sha256(source.read_bytes()).hexdigest()==original_hash,'Test cache zmienił źródłowy film.')
    report['index_reuse']=dict(full_to_range=True,legacy_ranges=True,range_subset=True,exact_frame_bounds=exact,
        gui_reopens=2,ffprobe_blocked_for_cache_checks=True,forced_scan_and_invalidation_verified=True)


def _packaged_teletext_selection2615_test(paths,folder,report):
    work=Path(folder)/'teletekst2615';work.mkdir();ff,fp=paths['ffmpeg'],paths['ffprobe']
    source=make_teletext_test_fixture(ff,work,teletext_languages=[('pol',777),('pol',778)])
    before=hashlib.sha256(source.read_bytes()).hexdigest();info=media_tracks(fp,source)
    raw=next(t for t in info['streams'] if t.get('codec_name')=='dvb_teletext')
    track=next(t for t in info['tracks'] if t.get('codec_name')=='dvb_teletext')
    require(raw.get('tags',{}).get('language')=='pol,pol' and track['language']=='pol','Próbka nie odtwarza powielonego języka teletekstu.')
    require(canonical_language('PL,pol')=='pol' and canonical_language('und,pol')=='pol'
            and canonical_language('eng,pol')=='mul' and canonical_language('und,und')=='und','Błąd normalizacji list języków.')
    image=dict(track,index=track['index']+1,codec_name='dvb_subtitle',language_number=1,position=1,legacy_language='pol',legacy_language_number=0)
    legacy_rule=dict(match='language',language='pol',number=0,position=1)
    require(resolve_track_rules([legacy_rule],[track,image],'subtitle')[0]['codec_name']=='dvb_subtitle'
            and resolve_track_rules([track_rule(track)],[track,image],'subtitle')[0]['codec_name']=='dvb_teletext',
            'Zmiana grup języków pomyliła dawny wybór napisów DVB z teletekstem.')
    report['checks'].append('Teletekst DVB: rzeczywisty deskryptor pol,pol; poprawny kod pol, deduplikacja i zachowanie odrębnych języków')
    root=tk.Tk();app=None;selector=None;errors=[];holders=[]
    previous=root.report_callback_exception;root.report_callback_exception=lambda *exc:errors.append(str(exc[1]))
    try:
        app=ConverterApp(root);app.vars['FFMPEG_PATH'].set(ff);app.vars['FFPROBE_PATH'].set(fp)
        entry=dict(id='teletext2615',path=str(source),filter='',enabled=True,status='waiting',output='',message='');app.entries.append(entry)
        selector=TrackSelector(app,[entry],ff,fp);holders.append(selector);deadline=time.monotonic()+15
        while selector.loading and time.monotonic()<deadline:root.update();time.sleep(.01)
        require(not selector.loading and selector.info is not None,'Nie odczytano ścieżek w oknie wyboru.')
        selector.set_chosen('subtitle',{track['index']});selector.teletext_options['page']='777';selector.apply_button.invoke();root.update()
        require(selector.closed and not errors,'Zapisz i zamknij nie zamknął okna z samym teletekstem: '+selector.status.get()+'; '+str(errors))
        require(entry['tracks']['subtitles_mode']=='selected' and entry['tracks']['subtitles'][0]['language']=='pol'
                and entry['tracks']['teletext']['page']=='777','Nie zapisano wyboru strony 777.')
        restored=app._read_queue(app._queue_path());require(any(e.get('tracks')==entry['tracks'] for e in restored),'Kolejka utraciła wybór teletekstu.')
        saved=copy.deepcopy(entry['tracks'])
        report['checks'].append('GUI: sam teletekst pol,pol, strona 777, przycisk Zapisz i zamknij, zapis i ponowny odczyt kolejki')
    finally:
        root.report_callback_exception=previous
        if selector and not selector.closed:selector.close()
        if app:root.update_idletasks();app._destroy()
        else:root.destroy()
        for holder in holders:
            for thread in holder.workers:
                if thread.is_alive():thread.join(timeout=3)
        holders.clear();__import__('gc').collect()
    external=work/'Dodatkowe.eng.srt';external.write_text('1\n00:00:00,700 --> 00:00:01,200\nExternal subtitle\n',encoding='utf-8')
    item=dict(external_srt_item(external),language='eng')
    settings=dict(DEFAULTS,FFMPEG_PATH=ff,FFPROBE_PATH=fp,OUTPUT_DIR=str(work/'wyniki'),TEMP_DIR=str(work/'tmp'),
        TEST_MODE=1,TEST_START='00:00:00.250',TEST_DURATION='00:00:01',TARGET_SIZE_MB=0,CRF=26,
        PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',THREADS=2,VIDEO_FILTER='scale=160:-2',NORMALIZE=0,
        AUDIO_MIX_FILTER='',AUDIO_NORMALIZE_FILTER='',AUDIO_BITRATE='64k',OVERWRITE=0,OUTPUT_FORMAT='mp4',OUTPUT_EXTENSION='mp4',MOVFLAGS='+faststart')
    def run(label,current,entry,status='done'):
        config=work/(label+'.json');atomic_json(config,dict(settings=current,entries=[entry],cancel_path=str(work/'anuluj')))
        result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=180,**process_options())
        events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
        ends=[e for e in events if e['type']=='item_end'];issues=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
        require(result.returncode==0 and ends and ends[-1]['status']==status,label+': '+str(issues))
        return ends[-1],events
    unselected,_=run('bez_napisow',settings,dict(path=str(source),filter=''))
    old_output=Path(unselected['output']);old_hash=hashlib.sha256(old_output.read_bytes()).hexdigest()
    outputs={}
    for name,fmt,with_external in [('sam_MP4','mp4',False),('sam_MKV','matroska',False),('oba_MP4','mp4',True),('oba_MKV','matroska',True),('pusty_MP4','mp4',False),('strona778','mp4',False)]:
        current=dict(settings,OUTPUT_FORMAT=fmt,OUTPUT_EXTENSION='mkv' if fmt=='matroska' else 'mp4',MOVFLAGS='' if fmt=='matroska' else '+faststart')
        spec=copy.deepcopy(saved)
        if name=='sam_MKV':current.update(TEST_MODE=0,TARGET_SIZE_MB=.15)
        if name=='pusty_MP4':current.update(TEST_START='00:00:03.500',TEST_DURATION='00:00:00.500')
        if name=='strona778':current.update(TEST_START='00:00:01.400',TEST_DURATION='00:00:00.500');spec['teletext']['page']='778'
        job=dict(path=str(source),filter='',tracks=spec,external_subtitles=[item] if with_external else [])
        ended,events=run(name,current,job);output=Path(ended['output']);tracks=[t for t in media_tracks(fp,output)['tracks'] if t['kind']=='subtitle']
        require(len(tracks)==(2 if with_external else 1),'Brak wybranego teletekstu / SRT w '+name)
        require(tracks[0]['language']=='pol' and tracks[0]['codec_name']==('subrip' if fmt=='matroska' else 'mov_text'),'Nieprawidłowe metadane przekonwertowanego teletekstu '+name)
        decoded=read_track_srt(ff,output,tracks[0],work/(name+'.srt')) if name!='pusty_MP4' else preview_command([ff,'-v','error','-i',str(output),'-map','0:s:0','-f','srt','-'])[0].decode('utf-8')
        if name=='pusty_MP4':require(not decoded.strip(),'Przywrócono dialogi spoza zakresu próbki.')
        elif name=='strona778':require('POGODA' in decoded,'Nie użyto wskazanej strony 778.')
        else:
            require('ń ą Ż Ś Ł ć ó ę ż ś ł ź' in decoded,'Utracono polskie litery strony 777: '+name)
            require(abs(parse_srt_cues(decoded)[0][0]-(.51 if name=='sam_MKV' else .26))<.06,'Nieprawidłowy czas teletekstu: '+name)
        if with_external:
            extra=read_track_srt(ff,output,tracks[1],work/(name+'_zew.srt'));require('External subtitle' in extra and tracks[1]['language']=='eng','Zgubiono zewnętrzny SRT.')
        if name=='sam_MKV':require(len([e for e in events if e['type']=='pass'])==2 and not any(e.get('fallback') for e in events),'Nie wykonano dwóch przebiegów.')
        outputs[name]=(output,current,job)
        report['checks'].append('Teletekst pol,pol automatycznie w wyniku: '+name+'; kontrola obecności ścieżki, języka i treści')
    require(outputs['sam_MP4'][0]!=old_output and old_hash==hashlib.sha256(old_output.read_bytes()).hexdigest(),'Nowy wybór teletekstu użył / zastąpił wcześniejszą próbkę bez napisów.')
    current=dict(settings,TRACKS_JSON=encode_track_spec(saved));changed=dict(saved,teletext=dict(saved['teletext'],page='778'))
    require(output_suffix(current)!=output_suffix(dict(current,TRACKS_JSON=encode_track_spec(changed))),'Zmiana strony nie zmienia nazwy wyniku.')
    repeat,events=run('powtorzenie',outputs['sam_MP4'][1],outputs['sam_MP4'][2],status='skipped')
    report['checks'].append('Wyniki: nowo zaznaczony teletekst / inna strona ma odrębną nazwę; wcześniejszy film chroniony, identyczne zadanie nadal pomijane')
    exported=export_subtitles_srt(ff,fp,source,[track['index']],work/'eksport')
    require(len(exported['written'])==1 and not exported['errors'] and 'ń ą Ż Ś Ł ć ó ę ż ś ł ź' in Path(exported['written'][0]).read_text(encoding='utf-8-sig'),'Nie działa samodzielny eksport wielostronicowego teletekstu.')
    require(hashlib.sha256(source.read_bytes()).hexdigest()==before,'Zmieniono oryginalny TS.')
    report['checks'].append('Teletekst pol,pol: samodzielny eksport strony 777 UTF-8 i ochrona oryginału TS')
    report['teletext_selection_regression']=dict(raw_language='pol,pol',saved_language='pol',window_closed=True,automatic_output_formats=['mp4','matroska'],page777=True,page778=True,external_srt_together=True,empty_sample_track_retained=True)


def packaged_teletext_selection2615_test(paths,folder,report):
    keys=('APPDATA','XDG_CONFIG_HOME');saved={key:os.environ.get(key) for key in keys}
    with tempfile.TemporaryDirectory(prefix='konwerter-teletekst-konfiguracja.') as config:
        try:
            for key in keys:os.environ[key]=config
            return _packaged_teletext_selection2615_test(paths,folder,report)
        finally:
            for key,value in saved.items():
                if value is None:os.environ.pop(key,None)
                else:os.environ[key]=value


def packaged_audio_joins2617_test(paths,folder,report):
    import array
    work=Path(folder)/'audio_zlaczenia2617';work.mkdir();ff,fp=paths['ffmpeg'],paths['ffprobe']
    source=work/'50fps_poczatek21ms.mkv';srt=work/'Polskie.srt'
    text='1\n00:00:00,400 --> 00:00:00,900\nPoczątek — żółć\n\n2\n00:00:03,000 --> 00:00:03,500\nUsuwany\n\n3\n00:00:06,000 --> 00:00:06,500\nPo pierwszym cięciu\n\n4\n00:00:15,000 --> 00:00:16,000\nPo drugim cięciu\n'
    text='0\n00:00:00,000 --> 00:00:00,050\nPoczątek osi\n\n'+text
    srt.write_text(text,encoding='utf-8')
    pulse='(between(t,0.5,0.6)+between(t,6,6.1)+between(t,15.5,15.6))'
    preview_command([ff,'-v','error','-f','lavfi','-i','testsrc2=size=160x90:rate=50:duration=30',
        '-f','lavfi','-i',f"aevalsrc='0.3*sin(2*PI*440*t)*{pulse}':s=48000:d=30",
        '-f','lavfi','-i',f"aevalsrc='0.3*sin(2*PI*880*t)*{pulse}':s=44100:d=30",'-i',str(srt),
        '-map','0:v','-map','1:a','-map','2:a','-map','3:s','-c:v','libx264','-preset','ultrafast','-g','100',
        '-c:a','aac','-ac','2','-c:s','srt','-metadata:s:s:0','language=pol','-vf','settb=AVTB,setpts=PTS+0.021/TB','-af','asetpts=PTS+0.023/TB','-fps_mode:v','passthrough','-enc_time_base:v','1:1000000','-avoid_negative_ts','disabled',str(source)],timeout=60)
    hashes={p:hashlib.sha256(p.read_bytes()).hexdigest() for p in (source,srt)}
    index=FrameIndex26.load(fp,source,force=True)
    require(len(index.times)==1500 and .015<index.times[0]<.035,'Próba audio nie ma przesuniętego początku obrazu.')
    cuts=[dict(start=index.times[a],end=index.times[b] if b<len(index.times) else index.duration,enabled=True) for a,b in [(85,226),(486,701),(864,1500)]]
    repair=normalise_ts_repair(dict(enabled=True,kind='edit26',mode='cut',source=ts_signature(source),range=[index.times[0],index.duration],cuts=cuts))
    cut_ranges=ts_active_cuts(repair)
    expected=ts_timeline(source,repair,index.duration);compile_frame_selection263(expected,index)
    require(len(expected['expected_pts'])==508 and abs(expected['duration']-10.16)<.00001,'Błędny wzorzec 508 klatek / 10,16 s.')
    internal=next(t for t in media_tracks(fp,source)['tracks'] if t['kind']=='subtitle')
    original_internal=read_track_srt(ff,source,internal,work/'wewnetrzny_wzorzec.srt')
    wanted=[parse_srt_cues(remap_srt(body,cut_ranges,index.times[0],index.duration-index.times[0])[0]) for body in (original_internal,text)]
    def pcm(path,track):
        raw,_=preview_command([ff,'-v','error','-i',str(path),'-map',f'0:a:{track}',
            '-af','aresample=8000:async=1:first_pts=0','-ac','1','-f','s16le','-'],timeout=30)
        values=array.array('h');values.frombytes(raw)
        if sys.byteorder!='little':values.byteswap()
        return values
    def center(values,near):
        low=max(0,int((near-.18)*8000));high=min(len(values),int((near+.18)*8000))
        energy=[float(v)*v for v in values[low:high]];total=sum(energy)
        require(total>10000,'Brak impulsu audio w spodziewanym miejscu.')
        return sum((low+i)*weight for i,weight in enumerate(energy))/total/8000
    reference=[]
    for n in range(2):
        values=pcm(source,n)
        reference.append([ts_mapped_time(center(values,t+.05),cut_ranges)-index.times[0] for t in (.5,6,15.5)])
    base=dict(DEFAULTS,TEST_MODE=0,TARGET_SIZE_MB=0,CRF=26,PRESET='ultrafast',FIRST_PASS_PRESET='ultrafast',VIDEO_FILTER='scale=160:-2',THREADS=2,
        NORMALIZE=1,AUDIO_MIX_FILTER=DEFAULTS['AUDIO_MIX_FILTER'],AUDIO_NORMALIZE_FILTER=DEFAULTS['AUDIO_NORMALIZE_FILTER'],
        OVERWRITE=1,TEMP_DIR=str(work),FFMPEG_PATH=ff,FFPROBE_PATH=fp)
    base['TRACKS_JSON']=json.dumps(dict(audio_mode='all',subtitles_mode='all_text',audio_copy=False))
    measurements=[];last_output=None
    for fmt,passes in [('matroska',1),('matroska',2),('mp4',1),('mp4',2)]:
        name=fmt+str(passes);job=work/name;job.mkdir()
        settings=dict(base,OUTPUT_DIR=str(job/'wyniki'),OUTPUT_FORMAT=fmt,OUTPUT_EXTENSION='mkv' if fmt=='matroska' else 'mp4',
            TARGET_SIZE_MB=1 if passes==2 else 0,MOVFLAGS='' if fmt=='matroska' else '+faststart')
        config=job/'config.json';atomic_json(config,dict(settings=settings,entries=[dict(path=str(source),filter='',ts_repair=repair,external_subtitles=[external_srt_item(srt)])],cancel_path=str(job/'stop')))
        result=subprocess.run(worker_command(config),stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=120,**process_options())
        events=[json.loads(line) for line in config.with_name('zdarzenia.jsonl').read_text(encoding='utf-8').splitlines()]
        done=[e for e in events if e['type']=='item_end' and e.get('status')=='done']
        errors=[e.get('message','') for e in events if e['type']=='fatal' or e['type']=='item_end' and e.get('status')=='error']
        require(result.returncode==0 and len(done)==1,'Audio po montażu '+name+': '+'; '.join(errors))
        output=Path(done[0]['output']);last_output=output
        check=json.loads(Path(str(output)+'.montaz.json').read_text(encoding='utf-8'))['verification']
        require(check['frames']==508 and check['max_pts_error']<=.003 and len(check['joins'])==2,'Zmieniono obraz / złączenia podczas naprawy audio.')
        tracks=media_tracks(fp,output)['tracks'];audio=[t for t in tracks if t['kind']=='audio'];subs=[t for t in tracks if t['kind']=='subtitle']
        require(len(audio)==2 and len(subs)==2,'Naprawa audio utraciła wybraną ścieżkę.')
        offsets=[]
        for n in range(2):
            values=pcm(output,n);offsets.extend(abs(center(values,t)-t) for t in reference[n])
        require(max(offsets)<.02,'Normalizacja lub montaż przesunęły impuls dźwięku o więcej niż 20 ms: '+repr(offsets))
        require(all(not track['gaps'] and track['start']<=.003 for track in check['audio'].values()),'Pozostały przerwy albo opóźniony początek audio.')
        for n,track in enumerate(subs):
            actual=parse_srt_cues(read_track_srt(ff,output,track,job/f'odczyt{n}.srt'))
            require(len(actual)==len(wanted[n]) and all(abs(a-x)<.003 and abs(b-y)<.003 and body==caption for (a,b,body),(x,y,caption) in zip(actual,wanted[n])),
                    'Naprawa audio zmieniła mapę napisów po cięciach.')
        require(len([e for e in events if e['type']=='pass'])==passes and not any(e.get('fallback') for e in events if e['type']=='pass'),'Nie wykonano żądanej liczby przebiegów.')
        measurements.append(dict(format=fmt,passes=passes,frames=508,audio_tracks=2,max_audio_pulse_error_ms=round(max(offsets)*1000,3),no_gaps=True))
        report['checks'].append(f'Audio po cięciach: {fmt}, {passes} przebieg(i), niezerowy początek obrazu, normalizacja, dwa audio 48/44,1 kHz, 508 klatek i impulsy bez przesunięć; SRT wewnętrzny i zewnętrzny')
    damaged=work/'celowa_przerwa.mkv'
    preview_command([ff,'-v','error','-i',str(last_output),'-map','0:v:0','-map','0:a:0','-c:v','copy',
        '-af',"aselect='not(between(t,2,2.3))'",'-c:a','aac','-avoid_negative_ts','disabled',str(damaged)],timeout=45)
    try:verify_ts_result(fp,damaged,expected,1)
    except ValueError as exc:require('przerwę wewnątrz audio' in str(exc) and 'ms' in str(exc),'Inny błąd niż oczekiwana kontrola rzeczywistej przerwy: '+str(exc))
    else:raise ValueError('Kontrola zaakceptowała rzeczywistą przerwę audio.')
    require(all(hashlib.sha256(p.read_bytes()).hexdigest()==digest for p,digest in hashes.items()),'Zmieniono oryginał filmu lub SRT w teście audio.')
    report['checks'].append('Kontrola audio nadal odrzuca celowo usunięte próbki i wskazuje położenie / długość przerwy; oryginały chronione')
    report['audio_join_regression']=measurements


# Intel Quick Sync integration, 2.6.18. Original CPU paths remain the reference.
ENCODER_AUTO = 'Auto (NVIDIA / Intel / CPU)'
ENCODER_QSV = 'Intel Quick Sync (GPU)'
ENCODER_CPU = 'CPU (x264/x265)'
DEPTH_SOURCE = 'Jak źródło (HEVC 8/10-bit)'
_VIDEO_BACKEND2618 = None
_QSV_PROBES2618 = {}


def qsv_preset2618(preset):
    return {'ultrafast':'veryfast','superfast':'veryfast','placebo':'veryslow'}.get(preset,preset)


def video_depth2618(settings,info):
    if settings['VIDEO_CODEC']=='libx264':return 8
    depth=settings.get('VIDEO_DEPTH',DEPTH_SOURCE)
    if depth=='10-bit (HEVC)':return 10
    if depth=='8-bit':return 8
    pixel=str(info.get('pix_fmt',''))
    bits=str(info.get('bits_per_raw_sample','0'))
    return 10 if re.search(r'(?:p0(?:10|12)|p(?:10|12|14|16)|(?:10|12|14|16)(?:le|be))',pixel) or (bits.isdigit() and int(bits)>8) else 8


def qsv_probe2618(ffmpeg,codec,depth,quality_mode=None):
    """An encoder name alone does not establish that the driver can open it."""
    stamp=Path(ffmpeg).stat()
    quality_mode=quality_mode or ('VBR' if TARGET_SIZE_MB else 'ICQ')
    key=(str(ffmpeg),stamp.st_size,stamp.st_mtime_ns,codec,depth,quality_mode,CRF if not TARGET_SIZE_MB else None)
    if key in _QSV_PROBES2618:return _QSV_PROBES2618[key]
    fmt='p010le' if depth==10 else 'nv12'
    command=[ffmpeg,'-hide_banner','-nostdin','-v','verbose','-f','lavfi','-i','testsrc2=size=320x192:rate=25',
             '-frames:v','3','-vf','format='+fmt,'-c:v',codec,'-preset','fast']
    if quality_mode=='VBR':command+=['-b:v','1000k','-maxrate','2000k','-bufsize','4000k']
    elif quality_mode=='CQP':command+=['-q:v',str(CRF)]
    else:command+=['-global_quality:v',str(CRF)]
    if codec=='hevc_qsv':command+=['-profile:v','main10' if depth==10 else 'main']
    command+=['-f','null','-']
    proc=None
    try:
        check_cancel()
        proc=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,**process_options())
        started=time.monotonic()
        while True:
            check_cancel()
            try:
                _,error=proc.communicate(timeout=.2)
                log_text=error.decode('utf-8',errors='replace').strip()
                if proc.returncode==0:
                    reason='\n'.join(line for line in log_text.splitlines() if
                        re.search(r'ratecontrol method|RateControlMethod:|ICQQuality|CQP.*by default|QPI:',line,re.I))
                else:reason=log_text[-1400:]
                result=(proc.returncode==0,reason or f'FFmpeg: kod {proc.returncode}')
                break
            except subprocess.TimeoutExpired:
                if time.monotonic()-started>25:
                    result=(False,'Przekroczono 25 s podczas sprawdzania Quick Sync.');break
    except OSError as exc:result=(False,str(exc))
    finally:
        if proc is not None:stop_process(proc)
    _QSV_PROBES2618[key]=result
    return result


def cpu_backend2618(depth,reason=''):
    return dict(codec=VIDEO_CODEC,gpu=False,depth=depth,preset=PRESET,
                label=f'CPU: {VIDEO_CODEC}, {depth}-bit',reason=reason)


def resolve_encoder2618(ffmpeg,info):
    settings={key:globals()[key] for key in SETTINGS_KEYS}
    depth=video_depth2618(settings,info)
    if VIDEO_ENCODER==ENCODER_CPU:return cpu_backend2618(depth)
    if not TARGET_SIZE_MB and CRF==0:
        require(VIDEO_ENCODER!=ENCODER_QSV,'Jakość 0 / tryb bezstratny wymaga enkodera CPU.')
        return cpu_backend2618(depth,'Jakość 0: zachowuję kodowanie CPU.')
    codec='hevc_qsv' if VIDEO_CODEC=='libx265' else 'h264_qsv'
    engine_event('stage',text='Sprawdzanie Intel Quick Sync',status='analysis')
    ok,reason=qsv_probe2618(ffmpeg,codec,depth)
    if not ok:
        require(VIDEO_ENCODER!=ENCODER_QSV,'Intel Quick Sync jest niedostępny: '+reason)
        return cpu_backend2618(depth,'Quick Sync niedostępny — Auto wybiera CPU. '+reason)
    quality_mode='VBR' if TARGET_SIZE_MB else ('ICQ' if re.search(r'\bICQ\b',reason) else 'unknown')
    explanation=''
    if not TARGET_SIZE_MB and re.search(r'\bCQP\b',reason):
        # Some development FFmpeg builds overwrite global_quality with zero.
        # q:v is explicitly propagated by that CLI and selects genuine CQP.
        ok,details=qsv_probe2618(ffmpeg,codec,depth,quality_mode='CQP')
        valid=ok and re.search(r'\bCQP\b',details) and 'by default' not in details
        if not valid:
            require(VIDEO_ENCODER!=ENCODER_QSV,'FFmpeg nie potwierdził żądanej jakości QSV. '+details)
            return cpu_backend2618(depth,'FFmpeg nie potwierdził jakości QSV — Auto wybiera CPU. '+details)
        quality_mode='CQP'
        explanation=f'Ten FFmpeg pomija ustawienie ICQ. Zastosowano jawne CQP {CRF}; GPU pozostaje aktywne. Dołączony aktualny FFmpeg umożliwia ICQ.'
    return dict(codec=codec,gpu=True,depth=depth,preset=qsv_preset2618(PRESET),quality_mode=quality_mode,
                label=f'GPU Intel Quick Sync: {codec}, {depth}-bit',reason=explanation)


def announce_encoder2618():
    backend=_VIDEO_BACKEND2618
    passes=1 if backend['gpu'] or not TARGET_SIZE_MB else 2
    print('Faktyczny enkoder: '+backend['label'])
    if backend['reason']:print('Uwaga: '+backend['reason'])
    if backend['gpu']:
        print('Kodowanie obrazu: GPU QSV; filtry, montaż i normalizacja audio: CPU.')
        quality=backend.get('quality_mode','unknown')
        print('Docelowy rozmiar: 1 przebieg VBR; wynik jest przybliżony.' if TARGET_SIZE_MB else
              (f'Jakość GPU: {quality} {CRF}; wartość ta nie jest równoważna CRF x264/x265.' if quality!='unknown' else
               f'Jakość GPU: żądane ICQ {CRF}; FFmpeg nie podał potwierdzenia trybu w dzienniku.'))
        if backend['preset']!=PRESET:print(f'Preset QSV: {PRESET} → {backend["preset"]}.')
    engine_event('encoder',label=backend['label'],gpu=backend['gpu'],codec=backend['codec'],
                 depth=backend['depth'],reason=backend['reason'],passes=passes)
    return passes


_cpu_video_options2618=video_options
def video_options(pass_number,bitrate,sync,two_pass=True):
    backend=_VIDEO_BACKEND2618
    if not backend or not backend['gpu']:
        result=_cpu_video_options2618(pass_number,bitrate,sync,two_pass=two_pass)
        if backend:
            result+=['-pix_fmt','yuv420p10le' if backend['depth']==10 else 'yuv420p']
            if VIDEO_CODEC=='libx265':result+=['-profile:v','main10' if backend['depth']==10 else 'main']
        return result
    result=['-c:v',backend['codec'],'-preset',backend['preset'],'-filter_threads',str(FILTER_THREADS),*sync,
            '-pix_fmt','p010le' if backend['depth']==10 else 'nv12']
    if backend['codec']=='hevc_qsv':result+=['-profile:v','main10' if backend['depth']==10 else 'main']
    if TARGET_SIZE_MB:
        result+=['-b:v',f'{bitrate}k','-maxrate',f'{bitrate*2}k','-bufsize',f'{bitrate*4}k']
    elif backend.get('quality_mode')=='CQP':result+=['-q:v',str(CRF)]
    else:result+=['-global_quality:v',str(CRF)]
    tag=VIDEO_TAG
    if tag=='auto':tag=('hvc1' if VIDEO_CODEC=='libx265' else 'avc1') if OUTPUT_FORMAT in ('mp4','mov') else ''
    if tag:result+=['-tag:v',tag]
    return result


_output_suffix2618=output_suffix
def output_suffix(settings):
    result=_output_suffix2618(settings)
    mode=settings.get('VIDEO_ENCODER',ENCODER_AUTO)
    if mode!=ENCODER_CPU:
        if settings['TARGET_SIZE_MB']:
            result=result.replace('_2pass_','_QSV_VBR_1pass_' if mode==ENCODER_QSV else '_Auto_GPU_CPU_')
        else:result=result.replace('_crf','_QSV_ICQ_' if mode==ENCODER_QSV else '_Auto_Q_')
    if mode==ENCODER_QSV and _VIDEO_BACKEND2618 and _VIDEO_BACKEND2618.get('quality_mode')=='CQP':
        result=result.replace('_QSV_ICQ_','_QSV_CQP_')
    depth=settings.get('VIDEO_DEPTH',DEPTH_SOURCE)
    if depth!=DEPTH_SOURCE:result+='_10bit' if depth=='10-bit (HEVC)' else '_8bit'
    return result


# The original regression suite deliberately exercises the CPU two-pass path.
# Hardware selection/fallback and QSV command tests are supplied separately.
_cpu_self_test2618=packaged_self_test
def packaged_self_test(report_path):
    old_default=DEFAULTS['VIDEO_ENCODER'];old_value=globals()['VIDEO_ENCODER']
    try:
        DEFAULTS['VIDEO_ENCODER']=ENCODER_CPU;globals()['VIDEO_ENCODER']=ENCODER_CPU
        return _cpu_self_test2618(report_path)
    finally:
        DEFAULTS['VIDEO_ENCODER']=old_default;globals()['VIDEO_ENCODER']=old_value


# MX Linux / Windows hardware acceleration, 2.6.19.
ENCODER_NVENC = 'NVIDIA NVENC (GPU)'
ENCODER_VAAPI = 'Intel / AMD VAAPI (GPU)'
ENCODERS2619 = (ENCODER_AUTO, ENCODER_NVENC, ENCODER_VAAPI, ENCODER_QSV, ENCODER_CPU)
_GPU_PROBES2619 = {}


def gpu_run_probe2619(command, timeout=15):
    """Cancel-aware real encode, not an encoder-list capability guess."""
    proc=None
    try:
        check_cancel()
        proc=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,**process_options())
        start=time.monotonic()
        while True:
            check_cancel()
            try:
                _,error=proc.communicate(timeout=.2)
                log=error.decode('utf-8',errors='replace')
                return proc.returncode==0, log[-2400:].strip()
            except subprocess.TimeoutExpired:
                if time.monotonic()-start>=timeout:return False,f'Test GPU przekroczył {timeout} s.'
    except OSError as exc:return False,str(exc)
    finally:
        if proc is not None:stop_process(proc)


def vaapi_devices2619():
    nodes=list(Path('/dev/dri').glob('renderD*')) if os.name!='nt' else []
    def vendor(node):
        try:return (Path('/sys/class/drm')/node.name/'device/vendor').read_text().strip()
        except OSError:return ''
    # Prefer Intel on mixed NVIDIA/Intel laptops; never pin a render-node number.
    return sorted(nodes,key=lambda p:(vendor(p)!='0x8086',vendor(p)=='0x10de',p.name))


def nvenc_preset2619(preset):
    return {'ultrafast':'p1','superfast':'p2','veryfast':'p3','faster':'p3',
            'fast':'p4','medium':'p4','slow':'p5','slower':'p6','veryslow':'p7','placebo':'p7'}[preset]


def hardware_options2619(backend,bitrate=1000,sync=()):
    kind=backend['kind'];depth=backend['depth'];fmt='p010le' if depth==10 else 'nv12'
    result=['-c:v',backend['codec'],'-filter_threads',str(FILTER_THREADS),*sync]
    if kind=='nvenc':
        result+=['-preset',backend['preset'],'-rc','vbr']
        if GPU_MEMORY=='Oszczędny (2 GB)':
            # Pascal HEVC has no B-frames. Lookahead and large surface pools consume VRAM.
            result+=['-rc-lookahead','0','-surfaces','8','-bf','0']
        if TARGET_SIZE_MB:result+=['-b:v',f'{bitrate}k','-maxrate',f'{bitrate*2}k','-bufsize',f'{bitrate*4}k']
        else:result+=['-cq',str(CRF),'-b:v','0']
    elif kind=='vaapi':
        if TARGET_SIZE_MB:result+=['-rc_mode','VBR','-b:v',f'{bitrate}k','-maxrate',f'{bitrate*2}k','-bufsize',f'{bitrate*4}k']
        else:result+=['-rc_mode','CQP','-qp',str(CRF)]
    if backend['codec'].startswith('hevc_'):result+=['-profile:v','main10' if depth==10 else 'main']
    if not backend.get('hardware_frames') and kind!='vaapi':result+=['-pix_fmt',fmt]
    tag=VIDEO_TAG
    if tag=='auto':tag=('hvc1' if VIDEO_CODEC=='libx265' else 'avc1') if OUTPUT_FORMAT in ('mp4','mov') else ''
    if tag:result+=['-tag:v',tag]
    return result


def gpu_probe2619(ffmpeg,kind,depth,device=''):
    stamp=Path(ffmpeg).stat()
    key=(str(ffmpeg),stamp.st_size,stamp.st_mtime_ns,kind,depth,VIDEO_CODEC,TARGET_SIZE_MB>0,CRF,PRESET,GPU_MEMORY,device)
    if key in _GPU_PROBES2619:
        ok,reason,backend=_GPU_PROBES2619[key]
        return ok,reason,copy.deepcopy(backend)
    codec=('hevc_' if VIDEO_CODEC=='libx265' else 'h264_')+kind
    backend=dict(codec=codec,kind=kind,gpu=True,depth=depth,device=device,
                 preset=nvenc_preset2619(PRESET) if kind=='nvenc' else PRESET,
                 quality_mode='VBR' if TARGET_SIZE_MB else ('CQ' if kind=='nvenc' else 'CQP'))
    fmt='p010le' if depth==10 else 'nv12'
    command=[ffmpeg,'-hide_banner','-nostdin','-v','error']
    if kind=='vaapi':command+=['-vaapi_device',device]
    command+=['-f','lavfi','-i','testsrc2=size=320x192:rate=25','-frames:v','3','-an',
              '-vf','format='+fmt+(',hwupload' if kind=='vaapi' else '')]
    command+=hardware_options2619(backend)+['-f','null','-']
    ok,reason=gpu_run_probe2619(command)
    result=(ok,reason,backend)
    _GPU_PROBES2619[key]=(ok,reason,copy.deepcopy(backend))
    return result


_resolve_qsv2618=resolve_encoder2618

def resolve_encoder2618(ffmpeg,info,excluded=()):
    depth=video_depth2618({k:globals()[k] for k in SETTINGS_KEYS},info)
    if VIDEO_ENCODER==ENCODER_CPU:return cpu_backend2618(depth)
    if not TARGET_SIZE_MB and CRF==0:
        require(VIDEO_ENCODER==ENCODER_AUTO,'Jakość 0 / tryb bezstratny wymaga enkodera CPU.')
        return cpu_backend2618(depth,'Jakość 0: zachowuję kodowanie bezstratne CPU.')
    order=['nvenc','vaapi','qsv'] if os.name!='nt' else ['qsv','nvenc']
    manual={ENCODER_NVENC:'nvenc',ENCODER_VAAPI:'vaapi',ENCODER_QSV:'qsv'}
    if VIDEO_ENCODER!=ENCODER_AUTO:order=[manual[VIDEO_ENCODER]]
    reasons=[]
    for kind in order:
        if kind in excluded:continue
        engine_event('stage',text='Sprawdzanie '+{'nvenc':'NVIDIA NVENC','vaapi':'VAAPI','qsv':'Intel Quick Sync'}[kind],status='analysis')
        if kind=='qsv':
            try:
                b=_resolve_qsv2618(ffmpeg,info)
                if b['gpu']:
                    b.update(kind='qsv');return b
                reasons.append(b['reason'])
            except ValueError as exc:
                if VIDEO_ENCODER!=ENCODER_AUTO:raise
                reasons.append(str(exc))
            continue
        devices=vaapi_devices2619() if kind=='vaapi' else ['']
        if not devices:reasons.append('VAAPI: brak urządzeń /dev/dri/renderD*.')
        for device in devices:
            ok,reason,b=gpu_probe2619(ffmpeg,kind,depth,str(device))
            if ok:
                name='NVIDIA NVENC' if kind=='nvenc' else 'VAAPI '+str(device)
                b.update(label=f'GPU {name}: {b["codec"]}, {depth}-bit',reason='')
                return b
            reasons.append(kind.upper()+(' '+str(device) if device else '')+': '+reason)
    reason='\n'.join(reasons) or 'Brak kolejnego działającego enkodera GPU.'
    require(VIDEO_ENCODER==ENCODER_AUTO,'Wybrany enkoder GPU jest niedostępny:\n'+reason)
    return cpu_backend2618(depth,'Auto wybiera CPU po testach GPU:\n'+reason)


def gpu_simple_filter2619(combined,kind,depth):
    """Only translate a known resize and SAR/DAR metadata; never drop a user filter."""
    fmt='p010le' if depth==10 else 'nv12'
    parts=[p.strip() for p in combined.split(',') if p.strip()]
    output=[];resize=False
    for part in parts:
        match=re.fullmatch(r'scale=(?:w=)?(-?\d+):(?:h=)?(-?\d+)(?::flags=(lanczos|bilinear|bicubic))?',part)
        if match and not resize:
            w,h,algo=match.groups();resize=True
            if kind=='nvenc':output.append(f'scale_cuda=w={w}:h={h}:interp_algo={algo or "bicubic"}:format={fmt}')
            elif kind=='vaapi':output.append(f'scale_vaapi=w={w}:h={h}:format={fmt}:mode=hq')
            else:output.append(f'scale_qsv=w={w}:h={h}:format={fmt}')
        elif re.fullmatch(r'(?:setdar|setsar)=[\d./:]+',part):output.append(part)
        else:return None
    if not resize:
        if kind=='nvenc':output.insert(0,'scale_cuda=format='+fmt)
        elif kind=='vaapi':output.insert(0,'scale_vaapi=format='+fmt)
        else:output.insert(0,'scale_qsv=format='+fmt)
    return ','.join(output)


def prepare_gpu_pipeline2619(ffmpeg,source,info,plan,combined):
    b=_VIDEO_BACKEND2618
    if not b or not b['gpu']:return
    b.update(input_options=[],hardware_frames=False,filter_override=None,hybrid_delogo=False,hybrid_crop=False)
    b.pop('probe_fps',None)
    kind=b.get('kind','qsv');fmt='p010le' if b['depth']==10 else 'nv12'
    b['pipeline']='Dekodowanie i filtry: CPU; kodowanie: '+kind.upper()+'.'
    if kind=='vaapi':b['input_options']=['-vaapi_device',b['device']]
    if kind=='nvenc' and not plan.get('timeline') and not b.get('force_cpu_decode'):
        if prepare_delogo_pipeline2624(ffmpeg,source,info,combined,b):return
    if VIDEO_HW_DECODE=='CPU' or b.get('force_cpu_decode'):return
    simple=None if plan.get('timeline') else gpu_simple_filter2619(combined,kind,b['depth'])
    candidates=[]
    if kind=='nvenc':
        hardware=['-hwaccel','cuda','-hwaccel_output_format','cuda','-extra_hw_frames','2']
        if simple is not None:candidates.append((hardware,simple,True,'NVDEC → CUDA (skalowanie / format) → NVENC; klatki pozostają w VRAM.'))
        # Default CUDA output downloads frames for arbitrary CPU filters and editing.
        candidates.append((['-hwaccel','cuda','-extra_hw_frames','2'],'format='+fmt,False,
                           'NVDEC → filtry CPU → NVENC; transfer do RAM wymagany przez filtry / montaż.'))
    elif simple is not None:
        if kind=='vaapi':
            hardware=['-vaapi_device',b['device'],'-hwaccel','vaapi','-hwaccel_device',b['device'],'-hwaccel_output_format','vaapi']
        else:
            hardware=['-hwaccel','qsv','-hwaccel_output_format','qsv']
            decoder={'h264':'h264_qsv','hevc':'hevc_qsv','vp9':'vp9_qsv','av1':'av1_qsv',
                     'mpeg2video':'mpeg2_qsv','mjpeg':'mjpeg_qsv','vc1':'vc1_qsv'}.get(info.get('codec_name'))
            if decoder:hardware+=['-c:'+VIDEO_STREAM.removeprefix('0:').rstrip('?'),decoder]
        candidates.append((hardware,simple,True,kind.upper()+' dekodowanie → skalowanie GPU → kodowanie; bez pobierania klatek do RAM.'))
    for input_options,filters,frames,label in candidates:
        check_cancel()
        test=dict(b,hardware_frames=frames)
        options=hardware_options2619(test) if kind!='qsv' else _qsv_video_options2619(2,1000,[],False)
        if kind=='qsv' and frames:
            if '-pix_fmt' in options:
                at=options.index('-pix_fmt');del options[at:at+2]
        # The real source exercises resolution, profile and driver, including Main10.
        command=[ffmpeg,'-hide_banner','-nostdin','-v','error',*input_options,'-i',str(source),
                 '-map',VIDEO_STREAM,'-frames:v','3','-an','-sn','-dn','-vf',filters,*options,'-f','null','-']
        ok,reason=gpu_run_probe2619(command)
        if ok:
            b.update(input_options=input_options,hardware_frames=frames,
                     filter_override=filters if frames else None,pipeline=label)
            if GPU_MEMORY=='Oszczędny (2 GB)' and kind=='nvenc':b['pipeline']+=' Bufory NVENC: 8; lookahead: 0; B-frames: 0.'
            return
        b['reason']+=('\n' if b['reason'] else '')+'Próba '+kind.upper()+' dekodowania / filtrów: '+reason[-650:]


def accelerated_base2619(base,backend,plan):
    if not backend or not backend['gpu']:return list(base)
    result=list(base)
    # Insert input-scoped acceleration before the primary video input.
    at=result.index('-i');result[at:at]=backend.get('input_options',[])
    override=backend.get('filter_override')
    if override is not None:
        if '-vf' in result:
            result[result.index('-vf')+1]=override
        else:result+=['-vf',override]
    if backend.get('kind')=='vaapi' and not backend.get('hardware_frames'):
        upload='format='+('p010le' if backend['depth']==10 else 'nv12')+',hwupload'
        if plan.get('timeline'):
            option=next(x for x in ('-filter_complex_script','-/filter_complex') if x in result)
            original=Path(result[result.index(option)+1])
            graph=original.with_name(original.stem+'_vaapi.txt')
            graph.write_text(original.read_text(encoding='utf-8')+';[tsvideo]'+upload+'[gpuvideo]',encoding='utf-8')
            result[result.index(option)+1]=str(graph)
            result[result.index('[tsvideo]')]='[gpuvideo]'
        elif '-vf' in result:
            at=result.index('-vf')+1;result[at]+=','+upload
        else:result+=['-vf',upload]
    return result


_qsv_video_options2619=video_options

def video_options(pass_number,bitrate,sync,two_pass=True):
    b=_VIDEO_BACKEND2618
    if b and b.get('kind') in ('nvenc','vaapi'):return hardware_options2619(b,bitrate,sync)
    result=_qsv_video_options2619(pass_number,bitrate,sync,two_pass)
    if b and b.get('hardware_frames') and '-pix_fmt' in result:
        at=result.index('-pix_fmt');del result[at:at+2]
    return result


def announce_encoder2618():
    b=_VIDEO_BACKEND2618
    passes=2 if TARGET_SIZE_MB else 1
    print('Faktyczny enkoder: '+b['label'])
    if b.get('reason'):print('Uwaga: '+b['reason'])
    if b['gpu']:
        print(b.get('pipeline','Kodowanie GPU; analiza, audio i pozostałe filtry zależą od wybranej ścieżki.'))
        print('Docelowy rozmiar: 2 przebiegi GPU — analiza całego filmu (CQP), następnie kodowanie oryginału z podziałem bitrate na fragmenty. Rozmiar jest przybliżony.' if TARGET_SIZE_MB else
              f'Jakość GPU: {b.get("quality_mode","ICQ")} {CRF}; skala nie jest równoważna CRF x264/x265.')
        if b.get('preset')!=PRESET:print(f'Preset GPU: {PRESET} → {b["preset"]}.')
    engine_event('encoder',label=b['label'],gpu=b['gpu'],codec=b['codec'],depth=b['depth'],
                 reason=b.get('reason',''),passes=passes,pipeline=b.get('pipeline','CPU'))
    return passes


_suffix_gpu2618=output_suffix

def output_suffix(settings):
    result=_suffix_gpu2618(settings)
    mode=settings.get('VIDEO_ENCODER',ENCODER_AUTO)
    for selected,name in ((ENCODER_NVENC,'NVENC'),(ENCODER_VAAPI,'VAAPI')):
        if mode==selected:result=result.replace('_Auto_GPU_CPU_',f'_{name}_VBR_1pass_').replace('_Auto_Q_',f'_{name}_Q_')
    if settings['TARGET_SIZE_MB']:
        for name in ('QSV','NVENC','VAAPI'):
            result=result.replace(f'_{name}_VBR_1pass_',f'_{name}_GPU_2pass_')
        result=result.replace('_Auto_GPU_CPU_','_Auto_2pass_')
    return result


def gpu_diagnostics2619(ffmpeg):
    """Read hardware identities and test both depths with the chosen rate control."""
    report=dict(version=APP_VERSION,platform=sys.platform,ffmpeg=str(ffmpeg),devices=[],tests=[])
    smi=shutil.which('nvidia-smi')
    if smi:
        try:
            p=subprocess.run([smi,'--query-gpu=name,driver_version,memory.total','--format=csv,noheader'],capture_output=True,text=True,timeout=5,**process_options())
            report['devices']+=['NVIDIA: '+line for line in p.stdout.splitlines()]
            if p.returncode:report['devices'].append('nvidia-smi: '+p.stderr[-500:])
        except (OSError,subprocess.TimeoutExpired) as exc:report['devices'].append('nvidia-smi: '+str(exc))
    for node in vaapi_devices2619():
        sysnode=Path('/sys/class/drm')/node.name/'device'
        try:
            vendor=(sysnode/'vendor').read_text().strip();driver=(sysnode/'driver').resolve().name
        except OSError:vendor=driver='nieznany'
        report['devices'].append(f'{node}: producent {vendor}, sterownik {driver}')
    if not report['devices']:report['devices'].append('Nie wykryto urządzeń NVIDIA ani /dev/dri. Próby enkoderów podają dokładną przyczynę.')
    for codec,depth in (('libx264',8),('libx265',8),('libx265',10)):
        for kind in (('qsv','nvenc') if os.name=='nt' else ('nvenc','vaapi','qsv')):
            settings=dict(DEFAULTS,VIDEO_CODEC=codec,VIDEO_DEPTH='10-bit (HEVC)' if depth==10 else '8-bit',TARGET_SIZE_MB=0,CRF=26)
            # A separate worker owns its globals; the GUI never mutates conversion settings.
            old={key:globals()[key] for key in SETTINGS_KEYS}
            try:
                globals().update({key:settings[key] for key in SETTINGS_KEYS})
                if kind=='qsv':
                    ok,detail=qsv_probe2618(ffmpeg,('hevc_' if codec=='libx265' else 'h264_')+'qsv',depth)
                    if ok and re.search(r'\bCQP\b',detail):
                        ok,detail=qsv_probe2618(ffmpeg,('hevc_' if codec=='libx265' else 'h264_')+'qsv',depth,'CQP')
                        ok=bool(ok and re.search(r'\bCQP\b',detail) and 'by default' not in detail)
                    report['tests'].append(dict(encoder=kind,codec=codec,depth=depth,ok=ok,detail=detail))
                else:
                    devices=vaapi_devices2619() if kind=='vaapi' else ['']
                    if not devices:report['tests'].append(dict(encoder=kind,codec=codec,depth=depth,ok=False,detail='Brak urządzeń /dev/dri/renderD*.'))
                    for device in devices:
                        ok,detail,_=gpu_probe2619(ffmpeg,kind,depth,str(device))
                        report['tests'].append(dict(encoder=kind,codec=codec,depth=depth,device=str(device),ok=ok,detail=detail))
            finally:globals().update(old)
    return report


def start_gpu_check2619(self):
    if self.running or getattr(self,'_gpu_check_process',None) is not None:return
    self._configure_tools()
    try:ffmpeg=executable('ffmpeg')
    except (OSError,ValueError) as exc:messagebox.showerror('GPU',str(exc),parent=self.root);return
    self.encoder_status.set('Sprawdzanie kart i rzeczywiste próby kodowania H.264 / HEVC 8/10-bit…')
    report=self.session_dir/'gpu.json'
    command=([sys.executable] if getattr(sys,'frozen',False) else [sys.executable,str(Path(__file__).resolve())])+['--gpu-diagnostics',ffmpeg,str(report)]
    try:self._gpu_check_process=subprocess.Popen(command,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,**process_options())
    except OSError as exc:self.encoder_status.set(str(exc));return
    def poll():
        proc=self._gpu_check_process
        if self.destroyed:
            stop_process(proc);return
        if proc.poll() is None:self.root.after(200,poll);return
        self._gpu_check_process=None
        try:
            require(proc.returncode==0,'Diagnostyka GPU nie zakończyła się poprawnie.')
            data=json.loads(report.read_text(encoding='utf-8'))
            window=tk.Toplevel(self.root);window.title('Karty graficzne i testy GPU');window.geometry('860x590')
            body=ttk.Frame(window,padding=14);body.pack(fill='both',expand=True)
            text=tk.Text(body,wrap='word',font=('Segoe UI' if os.name=='nt' else 'DejaVu Sans',10))
            text.pack(fill='both',expand=True)
            lines=data['devices']+['','Testy sprzętowego kodowania:']
            names={'nvenc':ENCODER_NVENC,'vaapi':ENCODER_VAAPI,'qsv':ENCODER_QSV}
            available={ENCODER_AUTO,ENCODER_CPU}
            for row in data['tests']:
                label=f'{names[row["encoder"]]} / {row["codec"]} / {row["depth"]}-bit'
                lines.append(('DZIAŁA: ' if row['ok'] else 'NIEDOSTĘPNE: ')+label)
                if row['ok']:available.add(names[row['encoder']])
                elif row.get('detail'):lines.append('  '+row['detail'].splitlines()[-1])
            lines+=['','Pełne szczegóły sterowników i prób zapiszesz przyciskiem „Zapisz raport”.',
                    'NVDEC / dekodowanie i skalowanie GPU są dodatkowo sprawdzane na konkretnym filmie.']
            text.insert('1.0','\n'.join(lines));text.configure(state='disabled')
            self.encoder_status.set('Działające enkodery: '+', '.join(names[k] for k in ('nvenc','vaapi','qsv') if names[k] in available) if len(available)>2 else 'Próby GPU nie powiodły się — szczegóły w raporcie.')
            def save():
                path=filedialog.asksaveasfilename(parent=window,initialfile='Diagnostyka_GPU_DW.json',defaultextension='.json',filetypes=[('Raport JSON','*.json')])
                if path:atomic_json(path,data)
            ttk.Button(body,text='Zapisz raport',command=save).pack(side='left',pady=(10,0))
            ttk.Button(body,text='Zamknij',command=window.destroy).pack(side='right',pady=(10,0))
        except (ValueError,OSError) as exc:self.encoder_status.set(str(exc))
    self.root.after(200,poll)


ConverterApp.check_gpu=start_gpu_check2619

def repair_finished_audio(ffmpeg,ffprobe,source,candidate,output,audio_index,audio_filter,
                          bitrate='96k',channels=2,cancel=None,notice=None):
    """Rebuild audio from the uncut source; copy all other candidate streams."""
    source,candidate,output=[Path(x).absolute() for x in (source,candidate,output)]
    require(source.is_file() and candidate.is_file(),'Nie znaleziono źródła lub gotowego filmu.')
    require(not same_file(source,candidate),'Źródło i gotowy wynik muszą być różnymi plikami.')
    require(not output.exists() and not output.is_symlink(),'Wynik już istnieje. Wybierz nową nazwę, aby zachować wcześniejsze pliki.')
    require(not same_file(source,output) and not same_file(candidate,output),'Wynik naprawy koliduje z wejściem.')
    require(output.suffix.lower()=='.mkv' and candidate.suffix.lower()=='.mkv','Naprawa gotowego filmu zapisuje osobny plik MKV.')
    original=media_tracks(ffprobe,source);encoded=media_tracks(ffprobe,candidate)
    tracks=[t for t in original['tracks'] if t['kind']=='audio' and t['index']==audio_index]
    require(len(tracks)==1,'Nie znaleziono wybranej ścieżki audio w źródle.')
    require(len([t for t in encoded['tracks'] if t['kind']=='audio'])==1,
            'Ta naprawa obsługuje gotowy MKV z jedną ścieżką audio; nie usuwa dodatkowych ścieżek.')
    duration=probe_duration(ffprobe,source,'0:v:0','video')
    result_duration=probe_duration(ffprobe,candidate,'0:v:0','video')
    require(abs(result_duration-duration)<=max(.5,min(2,duration*.002)),
            'Naprawa wymaga pełnego filmu bez wycięć; długości źródła i wyniku są różne.')
    for path in (source,candidate):
        video=stream_timing(ffprobe,path,'0:v:0')
        require(video and video['start'] is not None and abs(video['start'])<.05,
                'Naprawa wymaga pełnego filmu z początkiem obrazu przy 00:00; dla montażu wykonaj nową konwersję.')
    require(re.fullmatch(r'\d+(?:\.\d+)?[kKmM]?',str(bitrate)),'Nieprawidłowy bitrate audio.')
    require(isinstance(channels,int) and 1<=channels<=64,'Nieprawidłowa liczba kanałów audio.')
    audio_filter=compatible_limiter(ffmpeg,compatible_audio_filter(ffmpeg,audio_filter))
    output.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix='.naprawa_audio.',suffix='.mkv',dir=output.parent);os.close(fd);temp=Path(temp)
    try:
        command=[ffmpeg,'-hide_banner','-nostdin','-v','warning','-y','-i',str(candidate)]
        command+=stable_audio_input_options({'audio':tracks,'audio_copy':False},audio_filter)
        command+=['-i',str(source),'-map','0','-map','-0:a','-map',f'1:{audio_index}','-c','copy','-c:a','aac',
                  '-b:a',str(bitrate),'-ac',str(channels)]
        if audio_filter:command+=['-af',audio_filter]
        track=tracks[0]
        command+=['-metadata:s:a:0','language='+track['language'],'-metadata:s:a:0','title='+track['title'],
                  '-disposition:a:0','default','-map_metadata','0','-map_chapters','0','-avoid_negative_ts','disabled',
                  '-f','matroska',str(temp)]
        if notice:notice('Naprawiam dźwięk. Obraz i napisy są kopiowane bez ponownego kodowania.')
        preview_command(command,cancel,timeout=None)
        if cancel is not None and cancel.is_set():raise InterruptedError('Anulowano naprawę audio.')
        verify_av_sync(ffprobe,source,temp,f'0:{audio_index}')
        check=media_tracks(ffprobe,temp)
        for kind in ('video','subtitle','attachment'):
            expected=[t for t in encoded['tracks'] if t['kind']==kind]
            actual=[t for t in check['tracks'] if t['kind']==kind]
            require(len(actual)==len(expected),'Naprawa nie zachowała liczby ścieżek: '+kind)
        require(abs(probe_duration(ffprobe,temp,'0:v:0','video')-result_duration)<.05,'Naprawa zmieniła długość obrazu.')
        if cancel is not None and cancel.is_set():raise InterruptedError('Anulowano naprawę audio.')
        if os.name=='nt':os.rename(temp,output)
        else:os.link(temp,output);temp.unlink()
        return output
    finally:temp.unlink(missing_ok=True)


def launch_finished_audio_repair(app):
    if app.running:return
    try:
        app._configure_tools();ffmpeg,ffprobe=executable('ffmpeg'),executable('ffprobe')
        settings=app.collect_settings()
        source=filedialog.askopenfilename(parent=app.root,title='Pełny oryginalny film — źródło dźwięku')
        if not source:return
        candidate=filedialog.askopenfilename(parent=app.root,title='Gotowy MKV / DO_SPRAWDZENIA — zachowaj jego obraz',filetypes=[('Film MKV','*.mkv')])
        if not candidate:return
        tracks=[t for t in media_tracks(ffprobe,source)['tracks'] if t['kind']=='audio']
        require(tracks,'Źródło nie zawiera ścieżki audio.')
        default_name=re.sub(r'^DO_SPRAWDZENIA_','',Path(candidate).stem)+'_NAPRAWIONE_AUDIO.mkv'
        output=filedialog.asksaveasfilename(parent=app.root,title='Osobny wynik naprawy',initialdir=str(Path(candidate).parent),
            initialfile=default_name,defaultextension='.mkv',filetypes=[('Film MKV','*.mkv')])
        if not output:return
    except (ValueError,OSError) as exc:messagebox.showerror('Naprawa audio',str(exc),parent=app.root);return
    window=tk.Toplevel(app.root);window.title('Napraw audio w gotowym MKV');window.geometry('850x440');window.minsize(760,440);window.transient(app.root)
    body=ttk.Frame(window,padding=16);body.pack(fill='both',expand=True)
    ttk.Label(body,text='Naprawa dźwięku bez kodowania obrazu',font=('Segoe UI',13,'bold')).pack(anchor='w')
    ttk.Label(body,text='Dla pełnego filmu bez wycięć. Obraz i napisy gotowego MKV zostaną skopiowane.\nDźwięk zostanie ponownie pobrany z oryginału i przetworzony z bieżącymi ustawieniami audio.',wraplength=710).pack(anchor='w',pady=8)
    for label,path in [('Źródło',source),('Gotowy film',candidate),('Nowy wynik',output)]:
        ttk.Label(body,text=label+': '+path,wraplength=710).pack(anchor='w',pady=2)
    labels=[language_label(t['language'])+' — #'+str(t['index'])+' '+t['codec_name'] for t in tracks]
    choice=tk.StringVar(value=next((label for label,t in zip(labels,tracks) if t['language']=='pol'),labels[0]))
    picker=ttk.Combobox(body,textvariable=choice,values=labels,state='readonly');picker.pack(fill='x',pady=8)
    status=tk.StringVar(value='Wybrano AAC; bitrate i normalizacja zgodnie z zakładką Dźwięk.')
    ttk.Label(body,textvariable=status,wraplength=710).pack(anchor='w',pady=4)
    events=queue.Queue();cancel=threading.Event();busy=[False]
    window.bind('<Destroy>',lambda e:cancel.set() if e.widget==window else None)
    def start():
        busy[0]=True;button.configure(state='disabled');picker.configure(state='disabled')
        track=tracks[labels.index(choice.get())]
        audio_filter=','.join(filter(None,[settings['AUDIO_MIX_FILTER'],settings['AUDIO_NORMALIZE_FILTER'] if settings['NORMALIZE'] else '']))
        def work():
            try:
                target=repair_finished_audio(ffmpeg,ffprobe,source,candidate,output,track['index'],audio_filter,
                    settings['AUDIO_BITRATE'],settings['AUDIO_CHANNELS'],cancel,lambda text:events.put(('status',text)))
                events.put(('done',str(target)))
            except Exception as exc:events.put(('error',str(exc)))
        threading.Thread(target=work,daemon=True).start()
    button=ttk.Button(body,text='Napraw audio i zapisz nowy MKV',command=start);button.pack(side='left',pady=6)
    ttk.Button(body,text='Anuluj / zamknij',command=lambda:(cancel.set(),window.destroy())).pack(side='right',pady=6)
    def poll():
        try:
            while True:
                kind,text=events.get_nowait();status.set(text)
                if kind in ('done','error'):
                    busy[0]=False
                    if kind=='done':messagebox.showinfo('Gotowe','Zapisano naprawiony film:\n'+text,parent=window);window.destroy();return
                    button.configure(state='normal');picker.configure(state='readonly');messagebox.showerror('Naprawa audio',text,parent=window)
        except queue.Empty:pass
        if window.winfo_exists():window.after(100,poll)
    window.after(100,poll)


# Application-level whole-movie analysis for hardware encoders. Hardware frame
# multipass does not consume a whole-file stats log; never pass x264/x265 stats
# to NVENC/QSV/VAAPI. All final pictures are encoded from the original source.
_GPU_PROGRESS2620=None
GPU_PART_SECONDS2620=10.0
GPU_MUX_STALL_SECONDS2622=300


def remove_options2620(args,names):
    result=[];i=0
    while i<len(args):
        if args[i] in names:i+=2
        else:result.append(args[i]);i+=1
    return result


def gpu_analysis_options2620(bitrate,sync):
    b=_VIDEO_BACKEND2618
    result=remove_options2620(video_options(2,bitrate,sync,False),
        {'-b:v','-maxrate','-bufsize','-rc','-rc_mode','-cq','-qp','-q:v','-global_quality:v','-preset','-tag:v'})
    kind=b.get('kind','qsv')
    if kind=='nvenc':result+=['-preset',nvenc_preset2619(FIRST_PASS_PRESET),'-rc','constqp','-qp','24']
    elif kind=='vaapi':result+=['-rc_mode','CQP','-qp','24']
    else:result+=['-preset',qsv_preset2618(FIRST_PASS_PRESET),'-q:v','24']
    return result


def gpu_packet_stats2620(ffprobe,path):
    data=json.loads(capture([ffprobe,'-v','error','-select_streams','v:0','-show_packets',
        '-show_entries','packet=pts_time,duration_time,size','-of','json',str(path)]))
    packets=[]
    for p in data.get('packets',[]):
        try:pts=float(p['pts_time']);length=float(p.get('duration_time') or 0);size=int(p['size'])
        except (KeyError,ValueError,TypeError):raise ValueError('Analiza GPU: brak poprawnych czasów lub wielkości pakietów.')
        require(math.isfinite(pts) and math.isfinite(length) and length>=0 and size>0,'Nieprawidłowe statystyki analizy GPU.')
        packets.append(dict(pts=pts,duration=length,size=size))
    packets.sort(key=lambda p:p['pts'])
    require(packets,'Analiza GPU nie zwróciła żadnej klatki.')
    require(all(b['pts']>a['pts'] for a,b in zip(packets,packets[1:])),'Analiza GPU: niejednoznaczne czasy klatek.')
    return packets


def gpu_allocate2620(parts,bitrate):
    """Bounded complexity-weighted allocation; conserve the complete bit budget."""
    require(parts and bitrate>0,'Brak budżetu obrazu do drugiego przebiegu.')
    duration=sum(p['duration'] for p in parts)
    require(duration>0 and all(p['duration']>0 and p['bytes']>0 for p in parts),'Nieprawidłowe fragmenty analizy GPU.')
    weights=[(p['bytes']/p['duration'])**.7 for p in parts]
    low,high=0.,max(bitrate*3/w for w in weights)
    for _ in range(80):
        middle=(low+high)/2
        used=sum(min(bitrate*3,max(bitrate*.35,middle*w))*p['duration'] for w,p in zip(weights,parts))
        if used<bitrate*duration:low=middle
        else:high=middle
    return [dict(p,bitrate=max(1,int(min(bitrate*3,max(bitrate*.35,high*w))))) for p,w in zip(parts,weights)]


def gpu_parts2620(packets,bitrate,step=GPU_PART_SECONDS2620):
    require(step>0,'Długość fragmentu analizy musi być dodatnia.')
    first=packets[0]['pts'];last=packets[-1]
    delta=last['duration'] or (packets[-1]['pts']-packets[-2]['pts'] if len(packets)>1 else .04)
    end=last['pts']+delta
    parts=[];start=0
    for i in range(1,len(packets)+1):
        if i<len(packets) and packets[i]['pts']-packets[start]['pts']<step:continue
        finish=packets[i]['pts'] if i<len(packets) else end
        parts.append(dict(first_frame=start,end_frame=i,start=packets[start]['pts']-first,
                          duration=finish-packets[start]['pts'],bytes=sum(p['size'] for p in packets[start:i])))
        start=i
    return gpu_allocate2620(parts,bitrate)


def gpu_video_base2620(base,plan,work,name,extra='',backend=None):
    result=accelerated_base2619(base,_VIDEO_BACKEND2618 if backend is None else backend,plan)
    mapping=result[result.index('-map')+1]
    graph_option=next((x for x in ('-filter_complex_script','-/filter_complex') if x in result),None)
    if graph_option:
        index=result.index(graph_option)+1;original=Path(result[index]);text=original.read_text(encoding='utf-8')
        if extra:
            text+=';'+mapping+extra+'[gpupassvideo]'
            result[result.index('-map')+1]='[gpupassvideo]'
        # Audio graph outputs must be connected, even during video-only passes.
        for track in plan['audio']:
            label=track.get('input_map','')
            if label.startswith('['):text+=';'+label+'anullsink'
        graph=work/(name+'.filters.txt');graph.write_text(text,encoding='utf-8');result[index]=str(graph)
    elif extra:
        if '-vf' in result:result[result.index('-vf')+1]+=','+extra
        else:result+=['-vf',extra]
    return result


def gpu_mux_base2620(base,plan,work):
    result=list(base)
    mapping=result[result.index('-map')+1]
    result=remove_options2620(result,{'-map','-vf'})
    option=next((x for x in ('-filter_complex_script','-/filter_complex') if x in result),None)
    if option:
        at=result.index(option)+1;graph=work/'gpu-mux.filters.txt'
        graph.write_text(Path(result[at]).read_text(encoding='utf-8')+';'+mapping+'nullsink',encoding='utf-8')
        result[at]=str(graph)
    else:
        # Only selected audio/subtitles are needed from the original. Never
        # initialize its video decoder while copying the completed pictures.
        at=result.index('-i');result[at:at]=['-vn']
        if not plan['subtitles']:result[at:at]=['-sn']
    return result


class GPUFrameStream2621:
    """One continuous decode/filter job for all parts of the second pass.

    Pipes supply backpressure. Only a 1 MiB transfer buffer is kept in Python;
    cancelled or failed encoders also stop the decoder in the caller's finally.
    """
    def __init__(self,command,work,log,frame_bytes):
        self.frame_bytes=frame_bytes;self.bytes_read=0;self.errors=[];self.done=threading.Event()
        engine_event('command',argv=command,cwd=str(work),role='second_pass_decoder')
        self.proc=subprocess.Popen(command,cwd=work,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,**process_options())
        def errors():
            with open(log,'a',encoding='utf-8') as stream:
                for raw in self.proc.stderr:
                    line=raw.decode('utf-8',errors='replace');stream.write(line)
                    self.errors.append(line);self.errors[:]=self.errors[-30:]
        def cancel():
            while not self.done.wait(.15):
                if _CANCEL_PATH and Path(_CANCEL_PATH).exists():stop_process(self.proc);return
        self.reader=threading.Thread(target=errors,daemon=True);self.reader.start()
        self.watcher=threading.Thread(target=cancel,daemon=True);self.watcher.start()
    def feed(self,count,target):
        remaining=count*self.frame_bytes
        while remaining:
            check_cancel()
            data=self.proc.stdout.read(min(1024*1024,remaining))
            check_cancel()
            require(data,'Odczyt drugiego przebiegu zakończył się przed ostatnią klatką. '+''.join(self.errors[-5:]))
            target.write(data);remaining-=len(data);self.bytes_read+=len(data)
        target.flush()
    def finish(self,frames):
        check_cancel()
        require(not self.proc.stdout.read(1),'Odczyt drugiego przebiegu zawiera więcej klatek niż analiza.')
        check_cancel()
        require(self.proc.wait(timeout=30)==0,'Błąd ciągłego odczytu drugiego przebiegu. '+''.join(self.errors[-5:]))
        require(self.bytes_read==frames*self.frame_bytes,'Niepełna liczba bajtów klatek drugiego przebiegu.')
        engine_event('gpu_stream_decode_complete',frames=frames,bytes=self.bytes_read,source_reads=1)
    def close(self):
        self.done.set();stop_process(self.proc)
        self.watcher.join(timeout=4);self.reader.join(timeout=4)
        self.proc.stdout.close();self.proc.stderr.close()


def gpu_stream_info2621(ffprobe,path):
    data=json.loads(capture([ffprobe,'-v','error','-select_streams','v:0','-show_entries',
        'stream=width,height,sample_aspect_ratio,color_range,color_space,color_transfer,color_primaries',
        '-of','json',str(path)]))['streams']
    require(len(data)==1,'Brak parametrów obrazu analizy GPU.')
    info=data[0];w,h=info['width'],info['height']
    require(w>0 and h>0 and w%2==h%2==0,'GPU 2PASS wymaga parzystej szerokości i wysokości obrazu 4:2:0.')
    return info


def gpu_stream_command2621(ffmpeg,base,plan,work,common,fmt):
    b=_VIDEO_BACKEND2618
    # A VAAPI upload appended for encoding is unnecessary for a CPU raw stream.
    # In that case retain the original CPU filters; no user's filter is dropped.
    extra=('hwdownload,' if b.get('hardware_frames') else '')+'format='+fmt
    backend=dict(b,gpu=False) if b.get('kind')=='vaapi' and not b.get('hardware_frames') else b
    result=gpu_video_base2620(base,plan,work,'gpu-stream',','.join(filter(None,[common,extra])),backend=backend)
    return result+['-an','-sn','-dn','-filter_threads',str(FILTER_THREADS),'-c:v','rawvideo','-threads:v','1',
                   '-pix_fmt',fmt,'-fps_mode:v','passthrough','-f','rawvideo','pipe:1']


def gpu_stream_encoder2621(ffmpeg,info,fmt,fps,bitrate):
    global _VIDEO_BACKEND2618
    b=_VIDEO_BACKEND2618
    result=[ffmpeg,'-hide_banner','-nostdin','-v',FFMPEG_LOGLEVEL,'-y']
    if b.get('kind')=='vaapi':result+=['-vaapi_device',b['device']]
    result+=['-f','rawvideo','-pixel_format',fmt,'-video_size',f"{info['width']}x{info['height']}",
             '-framerate',str(fps),'-i','pipe:0','-map','0:v:0']
    filters=[];sar=info.get('sample_aspect_ratio','1:1')
    if re.fullmatch(r'[1-9]\d*:[1-9]\d*',sar):filters.append('setsar='+sar.replace(':','/'))
    colour=[]
    for key,name in (('color_space','colorspace'),('color_primaries','color_primaries'),
                     ('color_transfer','color_trc')):
        value=info.get(key)
        if value and value not in ('unknown','unspecified','reserved'):colour.append(name+'='+value)
    if info.get('color_range') in ('tv','pc'):
        colour.append('range='+('limited' if info['color_range']=='tv' else 'full'))
    # Rawvideo has no frame metadata. Restore it on the frames themselves;
    # output codec flags alone do not propagate every colour field in FFmpeg.
    if colour:filters.append('setparams='+':'.join(colour))
    if b.get('kind')=='vaapi':filters+=['format='+fmt,'hwupload']
    if filters:result+=['-vf',','.join(filters)]
    try:
        _VIDEO_BACKEND2618=dict(b,hardware_frames=False)
        result+=remove_options2620(video_options(2,bitrate,['-fps_mode:v','passthrough'],False),{'-tag:v'})
    finally:_VIDEO_BACKEND2618=b
    for key,option in (('color_space','-colorspace'),('color_primaries','-color_primaries'),
                       ('color_transfer','-color_trc'),('color_range','-color_range')):
        value=info.get(key)
        if value and value not in ('unknown','unspecified','reserved'):result+=[option,value]
    return result


def run_gpu_two_pass2620(ffmpeg,ffprobe,base,sync,plan,audio_filter,bitrate,output,work,log,info,rate=None):
    global _GPU_PROGRESS2620
    check_cancel()
    # Video-only passes and audio-only muxing otherwise choose different
    # effective input start times, losing the original A/V offset (notably TS).
    seek_barrier=any(x in base[:base.index('-i')] for x in ('-ss','-copyts','-itsoffset'))
    base=list(base)
    mux_origin=None
    video_window=''
    if '-copyts' not in base:
        origin=float(plan['format'].get('start_time') or 0)
        require(math.isfinite(origin),'Nieprawidłowy początek osi czasu źródła.')
        # FFmpeg 5 re-bases enabled TS streams independently when an input
        # offset/start_at_zero is used. Keep absolute PTS until the final mux,
        # then shift every output stream together in the muxer.
        mux_origin=origin+(seconds(TEST_START) if TEST_MODE else 0)
        at=base.index('-i');base[at:at]=['-copyts']
        if TEST_MODE:
            # With absolute PTS an output -t would cut at an absolute timestamp,
            # shortening e.g. a sample 3..14 s to 3..11 s. Bound the input.
            base=remove_options2620(base,{'-t'})
            input_limit=seconds(TEST_DURATION)
            if abs(origin)>.00001:
                # Input seeking in an unindexed TS can lose references or
                # produce a discontinuous clock. Decode the bounded prefix,
                # then select the same absolute range for video and audio.
                require(not plan['audio_copy'],'Próbka z niezerowym początkiem TS i kopiowaniem audio wymaga CPU 2PASS albo kodowania audio.')
                base=remove_options2620(base,{'-ss'})
                input_limit+=seconds(TEST_START)+2
                video_window=f'trim=start={mux_origin:.9f}:duration={seconds(TEST_DURATION):.9f}'
                audio_filter=','.join(filter(None,[f'atrim=start={mux_origin:.9f}:duration={seconds(TEST_DURATION):.9f}',audio_filter]))
            at=base.index('-i');base[at:at]=['-t',f'{input_limit:.9f}']
        # Prepared SRT inputs use the selected range's relative time. Put them
        # on the same absolute clock before the final common output shift.
        inputs=[i for i,x in enumerate(base) if x=='-i']
        for at in reversed(inputs[1:]):base[at:at]=['-itsoffset',f'{mux_origin:.9f}']
    require(VIDEO_FPS_MODE=='cfr','GPU 2PASS obsługuje CFR. Dokładne znaczniki VFR wymagają dwóch przebiegów CPU.')
    settings={k:globals()[k] for k in SETTINGS_KEYS}
    analysis=work/'gpu-analysis.mkv'
    # Explicit FPS filter before the frame-range trims makes CFR analysis and
    # encoding select the same pictures. VFR retains its original timestamps.
    fps=rate or next((x for x in (info.get('avg_frame_rate'),info.get('r_frame_rate')) if x and parse_fps(x)),None) or '25'
    if VIDEO_FPS_MODE=='cfr':
        try:require(Fraction(fps)>0,'Brak poprawnego FPS do analizy GPU.')
        except (ValueError,ZeroDivisionError):raise ValueError('Brak poprawnego FPS do analizy GPU.')
    common='fps='+str(fps) if VIDEO_FPS_MODE=='cfr' else ''
    common=','.join(filter(None,[video_window,common]))
    engine_event('pass',number=1,total=2,fallback=False)
    engine_event('stage',text='Przebieg 1/2: analiza całego filmu na GPU',status='analysis')
    print('Przebieg 1/2: analiza GPU CQP 24; wynik analizy nie będzie źródłem obrazu końcowego.')
    command=gpu_video_base2620(base,plan,work,'gpu-analysis',common)
    analysis_sync=['-fps_mode:v','passthrough'] if VIDEO_FPS_MODE=='cfr' else sync
    command+=gpu_analysis_options2620(bitrate,analysis_sync)+['-an','-sn','-dn','-avoid_negative_ts','disabled','-f','matroska',str(analysis)]
    _GPU_PROGRESS2620=dict(phase='analysis',start=0,length=_CURRENT_DURATION,duration=_CURRENT_DURATION,
        started=time.monotonic(),rate=float(Fraction(fps)))
    try:run_ffmpeg(command,log,work)
    finally:_GPU_PROGRESS2620=None
    packets=gpu_packet_stats2620(ffprobe,analysis)
    stream_info=gpu_stream_info2621(ffprobe,analysis)
    parts=gpu_parts2620(packets,bitrate)
    total=sum(p['duration'] for p in parts);offset=packets[0]['pts']
    require(abs(total-_CURRENT_DURATION)<=max(.5,_CURRENT_DURATION*.002),'Analiza GPU nie obejmuje pełnej długości filmu.')
    stats=dict(method='whole_movie_cqp_then_segment_vbr',version=APP_VERSION,analysis_qp=24,
               encoder=_VIDEO_BACKEND2618['codec'],frames=len(packets),duration=total,video_start=offset,parts=parts)
    atomic_json(work/'gpu-two-pass.json',stats)
    engine_event('gpu_analysis',**stats)
    print(f'Analiza zakończona: {len(packets)} klatek, {len(parts)} fragmentów; budżet obrazu {bitrate} kb/s.')
    analysis.unlink()  # No second-generation encoding; only its statistics survive.
    engine_event('pass',number=2,total=2,fallback=False)
    started=time.monotonic();files=[];decoder=None;finalizing=False
    fast_seek=(VIDEO_FPS_MODE=='cfr' and not TEST_MODE and not plan.get('timeline')
        and not plan.get('ts_repair',{}).get('enabled') and abs(offset)<.00001
        and str(info.get('start_time','')) in ('0','0.0','0.000000')
        and _VIDEO_BACKEND2618.get('filter_override') is not None
        and not _VIDEO_BACKEND2618.get('hybrid_delogo')
        and not _VIDEO_BACKEND2618.get('hybrid_crop')
        and not seek_barrier)
    try:
        if not fast_seek:
            fmt='p010le' if _VIDEO_BACKEND2618['depth']==10 else 'nv12'
            frame_bytes=stream_info['width']*stream_info['height']*(3 if fmt=='p010le' else 3/2)
            decoder=GPUFrameStream2621(gpu_stream_command2621(ffmpeg,base,plan,work,common,fmt),work,log,int(frame_bytes))
            engine_event('gpu_second_pass_io',mode='continuous',source_reads=1,buffer_bytes=1024*1024)
            print('Drugi przebieg: jeden ciągły odczyt i filtrowanie źródła; kodowanie fragmentów GPU przez ograniczony potok RAM.')
        else:engine_event('gpu_second_pass_io',mode='direct_seek',source_reads=len(parts),bounded_prefix_decode=True)
        for number,part in enumerate(parts):
            check_cancel()
            part_started=time.monotonic()
            engine_event('stage',text=f'Przebieg 2/2: kodowanie GPU, fragment {number+1}/{len(parts)}',status='encoding')
            _GPU_PROGRESS2620=dict(phase='encode',start=part['start'],length=part['duration'],duration=total,started=started,
                first_frame=part['first_frame'],frames=part['end_frame']-part['first_frame'],rate=float(Fraction(fps)))
            segment_base=list(base)
            first,last=part['first_frame'],part['end_frame']
            if fast_seek:
                # Only a tested, stateless hardware scale/format chain may seek
                # directly. Time-dependent filters/edit graphs keep full context.
                position=float(Fraction(first,1)/Fraction(fps))
                at=segment_base.index('-i');segment_base[at:at]=['-ss',f'{position:.9f}']
                first,last=0,last-first
            trim=f'trim=start_frame={first}:end_frame={last},setpts=PTS-STARTPTS'
            extra=','.join(filter(None,[common,trim]))
            segment=work/f'gpu-part-{number:06d}.mkv'
            if decoder:command=gpu_stream_encoder2621(ffmpeg,stream_info,fmt,fps,part['bitrate'])
            else:
                command=gpu_video_base2620(segment_base,plan,work,f'gpu-part-{number:06d}',extra)
                command+=remove_options2620(video_options(2,part['bitrate'],['-fps_mode:v','passthrough'],False),{'-tag:v'})
            command+=['-an','-sn','-dn','-avoid_negative_ts','disabled','-f','matroska',str(segment)]
            if decoder:
                count=part['end_frame']-part['first_frame']
                run_ffmpeg(command,log,work,frame_input=lambda target:decoder.feed(count,target))
            else:run_ffmpeg(command,log,work)
            actual=gpu_packet_stats2620(ffprobe,segment)
            require(len(actual)==part['end_frame']-part['first_frame'],
                    'Drugi przebieg GPU ma inną liczbę klatek niż analiza. Nie zapisuję niekompletnego filmu.')
            part['encoded_bytes']=sum(p['size'] for p in actual)
            part['wall_seconds']=time.monotonic()-part_started
            print(f"GPU 2PASS fragment {number+1}/{len(parts)}: {part['end_frame']-part['first_frame']} klatek, "
                  f"materiał={part['duration']:.3f}s, praca={part['wall_seconds']:.3f}s, "
                  f"szybkość={part['duration']/max(.001,part['wall_seconds']):.3f}x; "
                  f"odczyt={'ciągły' if decoder else 'bezpośredni seek'}")
            files.append(segment)
        if decoder:
            decoder.finish(len(packets));decoder.close();decoder=None
        finalizing=True
        # Concat paths are generated ASCII basenames in our private work dir.
        concat=work/'gpu-parts.ffconcat'
        concat.write_text('ffconcat version 1.0\n'+''.join(
            f"file {p.name}\nduration {part['duration']:.9f}\n" for p,part in zip(files,parts)),encoding='utf-8')
        tracks=f"; dźwięk: {len(plan['audio'])}" if plan['audio'] else ''
        if plan['subtitles']:tracks+=f"; napisy: {len(plan['subtitles'])}"
        engine_event('stage',text='Łączenie obrazu bez rekompresji'+tracks,status='encoding',phase='mux')
        print(f"GPU 2PASS finalization start: audio={len(plan['audio'])}, subtitles={len(plan['subtitles'])}; video=copy",flush=True)
        command=gpu_mux_base2620(base,plan,work)
        input_count=command.count('-i')
        # Insert a new INPUT before output-scoped maps/filters/time limits.
        last_input=max((i+2 for i,x in enumerate(command) if x=='-i'),default=len(command))
        command[last_input:last_input]=['-itsoffset',f'{offset:.9f}','-f','concat','-safe','1','-i',str(concat)]
        command+=['-map',f'{input_count}:v:0','-c:v','copy']
        tag=VIDEO_TAG
        if tag=='auto':tag=('hvc1' if VIDEO_CODEC=='libx265' else 'avc1') if OUTPUT_FORMAT in ('mp4','mov') else ''
        if tag:command+=['-tag:v',tag]
        command+=media_output_options(plan,audio_filter,settings)
        if MOVFLAGS:command+=['-movflags',MOVFLAGS]
        if mux_origin is not None:command+=['-output_ts_offset',f'{-mux_origin:.9f}']
        command+=['-avoid_negative_ts','disabled','-f',OUTPUT_FORMAT,str(output)]
        # Information messages identify MP4's final moov relocation. It can
        # continue after the last packet without producing more frame progress.
        command=remove_options2620(command,{'-v','-loglevel'})
        command[1:1]=['-loglevel','info']
        mux_duration=total
        if not TEST_MODE:
            for track in plan['audio']+plan['subtitles']:
                mux_duration=max(mux_duration,stream_seconds(track,plan['format']) or 0)
        mux_started=time.monotonic()
        _GPU_PROGRESS2620=dict(phase='mux',start=0,length=mux_duration,duration=mux_duration,started=mux_started,output=str(output))
        run_ffmpeg(command,log,work)
        print(f'GPU 2PASS finalization done: wall={time.monotonic()-mux_started:.3f}s, bytes={output.stat().st_size}',flush=True)
        _GPU_PROGRESS2620=None
        engine_event('stage',text='Kontrola połączenia: liczba klatek i długość obrazu',status='verify',phase='verify')
        final=gpu_packet_stats2620(ffprobe,output)
        require(len(final)==len(packets),'Po połączeniu fragmentów zmieniła się liczba klatek. Nie zapisuję wyniku.')
        actual_duration=final[-1]['pts']+(final[-1]['duration'] or packets[-1]['duration'])-final[0]['pts']
        require(abs(actual_duration-total)<=max(.05,total*.0001),'Po połączeniu powstała przerwa w obrazie. Nie zapisuję wyniku.')
        atomic_json(work/'gpu-two-pass.json',stats)
        engine_event('gpu_two_pass_complete',frames=len(final),parts=len(parts),duration=actual_duration,
                     video_bytes=sum(p['size'] for p in final),analysis_used=True,original_source=True)
    except (ValueError,OSError) as exc:
        if finalizing:raise GPUFinalizationError2622('Finalizacja GPU 2PASS: '+str(exc)) from exc
        raise
    finally:
        if decoder:decoder.close()
        _GPU_PROGRESS2620=None


_ENGINE_PAIRS2624={}
_DELOGO_PIPELINES2624={}


def bundled_path2624(path):
    candidate=Path(path).absolute()
    return any(candidate.is_relative_to(root.absolute()) for root in (BUNDLE_DIR,APP_DIR))


def engine_pair2624(major,required=True):
    """Use a complete, verified local pair; never download at runtime."""
    import hashlib
    key=(str(BUNDLE_DIR),str(major))
    if key in _ENGINE_PAIRS2624:return dict(_ENGINE_PAIRS2624[key])
    manifest=BUNDLE_DIR/'engines'/'manifest.json'
    if not manifest.is_file():
        require(not required,'Pakiet nie zawiera FFmpeg '+str(major)+'.')
        return None
    data=json.loads(manifest.read_text(encoding='utf-8')).get(str(major))
    if not data:
        require(not required,'Pakiet nie zawiera FFmpeg '+str(major)+'.')
        return None
    for relative,digest in data['sha256'].items():
        check_cancel()
        path=(BUNDLE_DIR/relative).resolve()
        require(path.is_relative_to(BUNDLE_DIR.resolve()),'Nieprawidłowa ścieżka silnika FFmpeg.')
        require(path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest()==digest,
                'Niezgodna suma pliku silnika: '+relative+'. Uruchom ponownie oryginalny pakiet.')
    pair={name:str(BUNDLE_DIR/data[name]) for name in ('ffmpeg','ffprobe')}
    for name,path in pair.items():
        require(tool_file_available(Path(path)),'Brak programu silnika: '+path)
        version=capture([path,'-version']).splitlines()[0]
        require(re.search(r'\bversion\s+n?'+re.escape(str(major))+r'\.',version),
                'Pakiet zawiera inną wersję silnika: '+version)
    _ENGINE_PAIRS2624[key]=pair
    return dict(pair)


def delogo_cuda_filter2624(combined,depth):
    """Translate only the resize AFTER CPU DeLogo, preserving every prefix."""
    if depth!=8:return None  # FFmpeg DeLogo supports 8-bit planar formats.
    parts=split_filter_chain(combined);prefix=[];suffix=[];scale=None;seen_logo=False
    for part in parts:
        match=re.fullmatch(r'scale=(?:w=)?(-?\d+):(?:h=)?(-?\d+)(?::flags=(lanczos|bilinear|bicubic))?',part)
        if match and scale is None:
            if not seen_logo:return None
            w,h,algo=match.groups()
            scale=f'scale_cuda=w={w}:h={h}:interp_algo={algo or "bicubic"}:format=nv12'
        elif scale is None:
            spec=parse_video_filter(part)
            if spec['kind'] in ('crop','delogo'):
                prefix.append(part);seen_logo|=spec['kind']=='delogo'
            elif re.fullmatch(r'(?:setparams|setsar|setdar)=[^;\[\]]+',part):prefix.append(part)
            else:return None
        elif re.fullmatch(r'(?:setdar|setsar)=[\d./:]+',part):suffix.append(part)
        else:return None
    if scale is None:return None
    return ','.join([*prefix,'format=nv12','hwupload_cuda',scale,*suffix])


def crop_cuda_filter2625(combined,depth):
    """Keep Crop on CPU and resize on CUDA, without moving either filter."""
    if depth not in (8,10):return None
    fmt='p010le' if depth==10 else 'nv12'
    before=[];after=[];scale=None;seen_crop=False
    for part in split_filter_chain(combined):
        match=re.fullmatch(r'scale=(?:w=)?(-?\d+):(?:h=)?(-?\d+)(?::flags=(lanczos|bilinear|bicubic))?',part)
        if match:
            if scale is not None:return None
            w,h,algo=match.groups()
            scale=f'scale_cuda=w={w}:h={h}:interp_algo={algo or "bicubic"}:format={fmt}'
            continue
        kind=parse_video_filter(part)['kind']
        if kind in ('crop','delogo'):
            if kind=='delogo' and depth!=8:return None
            seen_crop|=kind=='crop'
        elif not re.fullmatch(r'(?:setparams|setsar|setdar)=[^;\[\]]+',part):return None
        (before if scale is None else after).append(part)
    if not seen_crop or scale is None:return None
    result=[*before,'format='+fmt,'hwupload_cuda',scale]
    if any(parse_video_filter(p)['kind'] in ('crop','delogo') or p.startswith('setparams=') for p in after):
        # A crop after resize uses coordinates of the resized picture. Never
        # move it before resize or silently change its dimensions/expressions.
        result+=['hwdownload','format='+fmt,*after,'format='+fmt,'hwupload_cuda']
    else:result+=after
    return ','.join(result)


def benchmark_filter2624(ffmpeg,source,filters,backend,input_options):
    # Full size, real source and identical QP/preset for all compared routes.
    # A finite frame count is for this probe only, never for the real export.
    opts=hardware_options2619(dict(backend,hardware_frames=True),1000)
    opts=remove_options2620(opts,{'-b:v','-maxrate','-bufsize','-rc','-cq','-qp','-tag:v','-preset'})
    command=[ffmpeg,'-hide_banner','-nostdin','-v','error','-filter_threads',str(FILTER_THREADS),
             *input_options,'-i',str(source),'-map',VIDEO_STREAM,'-frames:v','75','-vf',filters,
             *opts,'-preset',nvenc_preset2619(FIRST_PASS_PRESET),'-rc','constqp','-qp','24',
             '-an','-sn','-dn','-progress','pipe:2','-f','null','-']
    started=time.monotonic();ok,log=gpu_run_probe2619(command,timeout=20)
    elapsed=time.monotonic()-started
    counts=re.findall(r'^frame=(\d+)\s*$',log,re.M)
    frames=int(counts[-1]) if counts else 0
    return (frames/max(.001,elapsed) if ok and frames>=3 else 0),log


def prepare_delogo_pipeline2624(ffmpeg,source,info,combined,backend):
    filters=delogo_cuda_filter2624(combined,backend['depth']) or crop_cuda_filter2625(combined,backend['depth'])
    if filters is None:return False
    kinds={parse_video_filter(p)['kind'] for p in split_filter_chain(combined)}
    title='Crop + DeLogo' if {'crop','delogo'}<=kinds else 'Crop' if 'crop' in kinds else 'DeLogo'
    signature=Path(source).stat()
    key=(ffmpeg,str(source),signature.st_size,signature.st_mtime_ns,combined,backend['codec'],
         VIDEO_HW_DECODE,FILTER_THREADS,FIRST_PASS_PRESET,GPU_MEMORY,backend['depth'])
    if key not in _DELOGO_PIPELINES2624:
        candidates=[(['-hwaccel','none'],'CPU')]
        if VIDEO_HW_DECODE!='CPU':candidates.append((['-hwaccel','cuda','-extra_hw_frames','2'],'NVDEC'))
        results=[]
        for options,name in candidates:
            score,reason=benchmark_filter2624(ffmpeg,source,filters,backend,options)
            print(f'Próba {title}: dekoder={name}, skalowanie CUDA, FFmpeg={ffmpeg}, wątki filtrów={FILTER_THREADS}, FPS próbki={score:.1f}.')
            if score:results.append((score,options,name))
            else:print(f'Uwaga: hybryda {title} niedostępna: '+reason[-650:])
        _DELOGO_PIPELINES2624[key]=max(results,key=lambda r:r[0]) if results else None
    chosen=_DELOGO_PIPELINES2624[key]
    if chosen is None:
        backend['reason']+=f' Hybryda {title} nie przeszła próby. Zachowuję filtry CPU i ich parametry.'
        return False
    score,options,name=chosen
    stages=[]
    for part in split_filter_chain(combined):
        kind=parse_video_filter(part)['kind']
        if kind in ('crop','delogo'):stages.append(('Crop' if kind=='crop' else 'DeLogo')+' CPU')
        elif part.startswith('scale='):stages.append('Skalowanie CUDA')
    backend.update(input_options=options,hardware_frames=True,filter_override=filters,
        hybrid_delogo='delogo' in kinds,hybrid_crop='crop' in kinds,probe_fps=score,
        pipeline=' → '.join([name,*stages,'NVENC'])+f'; wątki filtrów: {FILTER_THREADS}.')
    return True


def select_engine2624(source,combined,session_tools):
    global _VIDEO_BACKEND2618
    choice=FFMPEG_ENGINE
    if choice=='Własne ścieżki':return session_tools['ffmpeg'],session_tools['ffprobe']
    if choice in ('FFmpeg 5','FFmpeg 8'):
        pair=engine_pair2624(choice[-1]);print('Silnik: '+choice+' | '+pair['ffmpeg'])
        return pair['ffmpeg'],pair['ffprobe']
    # Respect existing hand-selected system tools, including /usr/bin/ffmpeg.
    if any(globals().get(k) and tool_file_available(Path(globals()[k])) and not bundled_path2624(globals()[k]) for k in ('FFMPEG_PATH','FFPROBE_PATH')):
        print('Auto: zachowuję ręczne ścieżki FFmpeg/ffprobe. Wybierz FFmpeg 5 lub 8, aby użyć wersji dołączonej.')
        return session_tools['ffmpeg'],session_tools['ffprobe']
    pairs=[]
    for major in ('8','5'):
        pair=engine_pair2624(major,required=False)
        if pair:pairs.append((major,pair))
    if not pairs:return session_tools['ffmpeg'],session_tools['ffprobe']
    results=[];old=_VIDEO_BACKEND2618
    try:
        for major,pair in pairs:
            try:
                info=video_metadata(pair['ffprobe'],source)
                b=resolve_encoder2618(pair['ffmpeg'],info);_VIDEO_BACKEND2618=b
                # Only compare the optimized NVIDIA routes. Other encoders keep
                # their existing capability-tested selection, with no speed claim.
                if b.get('kind')!='nvenc':continue
                if normalise_ts_repair(TS_REPAIR_JSON)['enabled']:continue
                plan={'audio':[],'timeline':None}
                prepare_gpu_pipeline2619(pair['ffmpeg'],source,info,plan,combined)
                filters=b.get('filter_override')
                if filters is None:continue
                score=b.get('probe_fps') or benchmark_filter2624(pair['ffmpeg'],source,filters,b,b.get('input_options',[]))[0]
                if score:results.append((score,major,pair))
                print(f'Auto FFmpeg {major}: próba {score:.1f} FPS | {b.get("pipeline","")}')
            except (OSError,ValueError) as exc:print('Uwaga: próba silnika '+major+': '+str(exc))
    finally:_VIDEO_BACKEND2618=old
    if results:
        score,major,pair=max(results,key=lambda r:r[0])
        print(f'Auto wybrało FFmpeg {major} na podstawie prób ({score:.1f} FPS próbki).')
    else:
        major,pair=pairs[0]
        print('Auto: brak porównywalnych prób NVIDIA; używam sprawnego FFmpeg '+major+'.')
    print('Silnik obu etapów: '+pair['ffmpeg']+' | kontrola: '+pair['ffprobe'])
    return pair['ffmpeg'],pair['ffprobe']


def main():
    if len(sys.argv)==4 and sys.argv[1]=='--gpu-diagnostics':
        atomic_json(sys.argv[3],gpu_diagnostics2619(sys.argv[2]));return 0
    if len(sys.argv) in (3,4) and sys.argv[1]=='--worker':
        if len(sys.argv)==4 and sys.argv[3]!='--events':return 2
        return worker_main(sys.argv[2],event_file=len(sys.argv)==4)
    if len(sys.argv)==3 and sys.argv[1]=='--self-test':
        return packaged_self_test(sys.argv[2])
    if len(sys.argv)>1 and sys.argv[1] in ('--worker','--self-test'):
        return 2
    if len(sys.argv)>1 and sys.argv[1] in ('-h','--help'):
        print(__doc__)
        return 0
    return launch_gui()


if __name__=='__main__':
    for stream in (sys.stdout,sys.stderr):
        if hasattr(stream,'reconfigure'):
            stream.reconfigure(errors='replace')
    sys.exit(main())
