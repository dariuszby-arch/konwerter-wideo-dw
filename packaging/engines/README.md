# Local FFmpeg pairs, 2.6.24

Runtime never downloads files. Each platform's bundle has `engines/manifest.json`, keyed by `5` and `8`, with `ffmpeg`, `ffprobe`, and `sha256` mapping bundle-relative files to their digests. Both programs must report the selected major version. Dependencies and wrapper scripts are included in each pair's integrity set. Validate the manifest only against a trusted build input; this manifest detects changed cache bytes and is not an independent publisher signature.

MX uses 5.1.9 and its existing private `usr/teletext/lib` dependencies from the 2.6.23 AppImage. The two scripts under `engines/5/` set a process-local LD_LIBRARY_PATH and execute the original ELF files. Never apply the teletext timestamp adapter to ordinary FF5 video commands. For FF8 only legacy teletext extraction is routed to the existing `ffmpeg_teletext.py`; ordinary video and audio use `engines/8/ffmpeg-real`. The application also routes teletext operations explicitly to the verified FF5 pair on both platforms, placing the common timestamp offset in the output muxer. This preserves existing libzvbi behavior. Keep the two original files under `bin` as compatibility wrappers for old saved paths.

Windows uses static native binaries, not the Linux wrappers. Payload contains `engines/5/{ffmpeg,ffprobe}.exe` and `engines/8/{ffmpeg,ffprobe}.exe`. Remove obsolete root `bin` copies to avoid carrying an unrelated third engine. The SetupAPI one-file launcher embeds the complete CAB, which includes engine manifests and licenses.

FF8 archives (GPL builds):

- Linux: `https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/latest/ffmpeg-n8.1-latest-linux64-gpl-8.1.tar.xz`, archive SHA256 `99edbf600575cec11e0615eb1de511add7fca63514722024d178d68ab910a091`.
- Windows: `https://github.com/FFmpeg-Builds/FFmpeg-Builds/releases/download/latest/ffmpeg-n8.1-latest-win64-gpl-8.1.zip`, archive SHA256 `06c056727ccdc772ddd0f788f013a6917ade5eedf14d7d3eaa6c7b5b3f129089`.

The `latest` assets are mutable: retrieve the exact archived bytes with these hashes; stop rather than substituting later content. Both were matched to the upstream API asset digest in this build. Linux reports `n8.1.4-18-g22b33bc196-20261211`.

Windows FF5 archive: `https://github.com/GyanD/codexffmpeg/releases/download/5.1.2/ffmpeg-5.1.2-full_build.zip`. It is 5.1.2, not Debian 5.1.9. Binary hashes are in the released manifest. Preserve its GPL license and README as well as FFmpeg-Builds licenses. Upstream sources/build recipes: `https://github.com/FFmpeg/FFmpeg`, `https://github.com/FFmpeg-Builds/FFmpeg-Builds`, `https://github.com/GyanD/codexffmpeg`; Debian FFmpeg source package: `https://sources.debian.org/src/ffmpeg/`.

Repackage with `packaging/mx/build_appimage.py` and `packaging/windows/build_windows.py` after copying the current main Python source into each stage. The Linux Tk/Xft and font files remain from the working 2.6.23 AppDir. The paired build must pass source equality, engine manifest hashes, real worker encoding for both Linux engine majors, Main10/hvc1/SRT checks, and PE/CAB integrity checks. Native Windows and physical GPU behavior require separate testing.
