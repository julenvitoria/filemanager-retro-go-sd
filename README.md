# File Manager — file explorer for Game & Watch (Retro-Go SD)

**English** | [Español](README.es.md)

GWHB homebrew for the Retro-Go SD 2.x firmware (`external_cores` branch) to manage the SD card
from the console itself: copy, move, rename, delete, view and edit files.

## Features

- **Browse** the whole SD card, folders first, in alphabetical order, with sizes.
- **Copy, cut (move) and paste** files and **whole folders**, with everything inside.
- **Rename**, **delete** (with confirmation), **create folders** and **create text files**.
- **Multi-select**: actions apply to everything selected.
- **View** text files, hex dumps and **images**: JPEG, PNG, GIF (animated too) and BMP (also the
  firmware's screenshots).
- **Play videos**: AVI with Motion-JPEG video and PCM or MP3 sound (convert yours with one ffmpeg command).
- **Play music**: MP3 (also MP2), FLAC, OGG Vorbis, WAV and AIFF, going on with the next file of the folder.
- **Edit text** (`.txt`, `.cfg`, `.ini`…) with an on-screen keyboard.
- **Hex-edit** any file, with a hex keypad.
- **Information** about files and folders, and about the **SD card** (capacity, used, free).
- **Extract** `.zip` archives, here or into a folder of their own.
- **Check** a file: its CRC32, MD5 and SHA-1 (to compare with No-Intro or a release's table).
- **Clean Mac files**: the `._` files, `.DS_Store`, `__MACOSX` folders and the trash that macOS and
  iPhone/iPad leave on the card, in a folder, in its subfolders or on the whole card.
- **What takes most space**: the card's biggest folders, biggest first.

The interface is in Spanish or English depending on the firmware's language (any other language
uses English).

## Installation

Copy `FileManager.bin` to `/homebrews/` on the SD card. It shows up in the **Homebrew** tab as
"File Manager".

## Firmware

Works with any Retro-Go SD 2.x firmware (ABI v2, 908 bytes). The official firmware includes two
extra functions for it since commit
[d2b3868](https://github.com/sylverb/game-and-watch-retro-go-sd/commit/d2b3868c9c7980a0d48c28465234f12902528fdd)
("firmware ABI: expose rg_storage_rename and rg_storage_free_space", `external_cores` branch).
With a firmware from that commit on there are a few improvements:

| | Older firmware | Firmware with d2b3868 or later |
|---|---|---|
| Rename / move | Copy and delete (slow with big files) | Instant |
| Saving in the text editor | Directly over the file | Temporary copy + replace |
| SD card (capacity / free) | Not available | Yes |

The program detects the firmware by itself. It reads those two functions past the 908 bytes of
the ABI, only if the firmware's `size` field includes them (`src/fsops.c`).

## Manual

The [manual](docs/manual.md) explains every screen and button:

- [1. The file list](docs/manual.md#1-the-file-list)
- [2. The actions menu (GAME)](docs/manual.md#2-the-actions-menu-game)
- [3. Copy, move and paste](docs/manual.md#3-copy-move-and-paste)
- [4. The name keyboard (rename, new folder, new file)](docs/manual.md#4-the-name-keyboard-rename-new-folder-new-file)
- [5. The text editor](docs/manual.md#5-the-text-editor)
- [6. The hex viewer and editor](docs/manual.md#6-the-hex-viewer-and-editor)
- [7. The image viewer](docs/manual.md#7-the-image-viewer)
- [8. The video player](docs/manual.md#8-the-video-player): which videos it plays, and the ffmpeg command to convert yours
- [9. The audio player](docs/manual.md#9-the-audio-player): the formats, and how to convert the rest
- [10. Tips](docs/manual.md#10-tips)
- [11. Extracting archives](docs/manual.md#11-extracting-archives)
- [12. Cleaning Mac files](docs/manual.md#12-cleaning-mac-files)

## More

- [Development](docs/development.md): building it, how the code is organised, and what has been tested.

## License

MIT (see `LICENSE`). The headers in `sdk/include/` keep their original licenses; picojpeg is
public domain, miniz is MIT, minimp3 is CC0 and stb_vorbis is public domain (`src/third_party/`).
