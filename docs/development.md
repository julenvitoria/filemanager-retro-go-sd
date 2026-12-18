# Development

*[Leer en español](development.es.md) · [Back to the README](../README.md)*

## Building

With the Arm GNU Toolchain 15.2.rel1 (the same one retro-go-sd uses):

    make GCC_PATH=/path/to/arm-gnu-toolchain-15.2.rel1-x86_64-arm-none-eabi/bin

Or with Docker: `make docker`. The result is `build/FileManager.bin`.

To try the Spanish interface in the emulator without changing the firmware's language:
`make CORE_C_DEFS="-DPROJECT_KIND_HOMEBREW=1 -DFM_TEST_ES"`.

`sdk/` is the Retro-Go SD cores/homebrews SDK (ABI v2, 908 bytes, on purpose: so the program also
starts on firmware without the new functions).

## Code

The viewers and players are **overlays**: they are not kept in RAM all the time. Each group (text
and hex viewers/editors; image viewer; video and audio players) is linked to the same RAM window
and stored after the program in `FileManager.bin`; the one a file needs is read into the window
when it is opened. It is still a single file to install, and it leaves ~75 KiB of RAM free for
new features (the window is 74 KiB, the size of the largest overlay, video + audio with OGG). See `ld/filemanager.ld`, `src/ovl.c` and `tools/append_overlays.py`.

- `src/main.c`: list, menus, clipboard, actions, input.
- `src/ovl.c`: loads the overlays; `src/filetypes.c`: which viewer opens each file.
- `src/fsops.c`: paths and recursive operations (copy, move, delete, count) with progress.
- `src/sd_onecmd.c`: a block read or written in one card command instead of one per KB
  (copy x3, hashing x1.8 on the console); see [sd-one-command.md](sd-one-command.md).
- `src/osk.c`: name keyboard (full screen).
- `src/kbd.c`: keyboard docked at the bottom (text, hex, and the hex editor's text column).
- `src/editor.c`: text editor.
- `src/viewer.c`: text and hex viewers (with the hex editor).
- `src/image.c`: image viewer (JPEG, PNG, GIF, BMP) with a streaming scaler.
- `src/video.c`: AVI/MJPEG video player.
- `src/audio.c`: MP3/FLAC/OGG/WAV audio player; `src/flac.c`: a small FLAC decoder of its own;
  `src/ogg.c`: OGG Vorbis with stb_vorbis, its memory in the shared scratch buffer.
- Tools overlay: `src/tools.c` (the console's side: dialogs, results), `src/hash.c` (CRC32, MD5,
  SHA-1), `src/extract.c` + `src/unzip.c` (zip). These build on a PC too: `tools/test/run.sh`
  checks them against Python's `zipfile` and `hashlib`.
- `src/third_party/`: [picojpeg](https://github.com/richgel999/picojpeg) (public domain) and the
  inflate part of [miniz](https://github.com/richgel999/miniz) (MIT), for JPEG and PNG;
  [minimp3](https://github.com/lieff/minimp3) (CC0) for MP3;
  [stb_vorbis](https://github.com/nothings/stb) (public domain, the copy in sylverb's
  [pce-go-retro-go-sd](https://github.com/sylverb/pce-go-retro-go-sd)) for OGG.

## Status

Tested in the gwemu emulator, with the `external_cores` firmware with and without the change:

- browsing;
- text and hex viewers;
- image viewer: big (1/8) and normal JPEG, grayscale JPEG, progressive JPEG message, PNG
  (small enlarged, RGBA, palette, 16-bit, interlaced), animated GIF, BMP, browsing with
  left/right;
- video player: playback with sound, pause, seeking both ways, end of file, a video without
  sound, stereo 24 kHz sound (resampled), and the messages for MPEG-4, too-big and MP4 files;
- audio player: MP3 CBR/VBR/mono/22-48 kHz, MP2, WAV 8/16/24-bit, float, A-law, µ-law, FLAC
  16/24-bit, mono, every stereo mode and 8192-sample blocks (all checked sample by sample
  against ffmpeg), ID3v1/v2 titles, seeking, pause, next/previous and
  end of file, the Retro-Go menu and the volume indicator; OGG Vorbis 11-48 kHz, mono and
  stereo, quality 0 to 10 (checked against ffmpeg), its tags, a cover picture in the tags, a cut
  file, and the Opus and 6-channel messages; IMA/MS ADPCM WAV
  and AIFF/AIFC (also checked against ffmpeg); AVI video with MP3 sound;
- copying folders with subfolders: byte-identical result;
- moving (instant, and by copy + delete);
- renaming with the keyboard;
- creating and deleting folders;
- multi-select;
- pasting into the same folder;
- information, SD card and the PAUSE menu;
- hex editor: typing digits with the keypad, typing text in the text column, saving and
  discarding;
- text editor: typing, deleting, moving, Shift, saving (CRLF and UTF-8 intact), exiting without
  saving and creating a new file.

Everything has also been tested on the console: the file features (browsing, copying and
overwriting, moving, renaming, deleting…), the text and hex editors with their keyboards, the
image viewer, the video player (PCM and MP3 sound) and the audio player.
