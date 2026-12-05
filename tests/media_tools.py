import os,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
FF=Path(os.environ.get('FFMPEG') or shutil.which('ffmpeg') or 'ffmpeg')
FP=Path(os.environ.get('FFPROBE') or shutil.which('ffprobe') or 'ffprobe')
WORK=ROOT/'tests/work'
