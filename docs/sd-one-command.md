# One card command per transfer

[Español](sd-one-command.es.md)

## What and why

The firmware's stdio (newlib-nano) gives each `FILE` a 1 KB buffer, and a large
`fread()`/`fwrite()` goes through it in 1 KB pieces: one card command per KB.
Copying, hashing and extracting move 16-32 KB at a time, so they paid for 16-32
commands where one is enough. In DosAT the same fix took a 4 KB write from
11.3 ms to 3.5 ms (console, 2026-12-18).

`src/sd_onecmd.c` is that fix, taken from DosAT's `sd_fread`/`sd_fwrite`
(`src/main.c`, "ONE CARD COMMAND PER TRANSFER"; `docs/12_memory_tiers.md` §9g):

- **Read:** when the transfer is at least as large as the `FILE`'s buffer,
  whatever the `FILE` already read is copied first; then its buffer becomes the
  destination memory and `fread()` fills it with ONE `f_read` of that size. The
  original buffer always comes back (`fclose()` frees it), with `_r = 0`.
- **Write:** the block is handed to the `FILE` as a full buffer, in 4 KB pieces,
  and `fflush()` writes each piece in one command (below: why 4 KB and not the
  whole block). Only on the SPI1 mount (RCC APB2ENR bit 12, the same check
  DosAT makes): on the other mount the firmware writes sector by sector anyway.
  Never from the external flash (0x90000000 and up), which that mount takes
  off the bus while the card is written.
- A `FILE` just opened has no buffer yet: one byte goes through stdio first so
  it gets one, and the rest goes whole.
- Small transfers, unbuffered streams and streams going the other way stay on
  stdio. On the PC (tools/test) `sd_fread`/`sd_fwrite` are plain stdio.
- The card's SPI driver copies every block through its own DMA buffer
  (`user_diskio_spi.c`), so the destination memory can be anywhere.

## What changes

| File | Change |
|---|---|
| `src/sd_onecmd.c`, `.h` | the module; `sd_onecmd` (run-time switch, default `SD_ONECMD`=1), `sd_onecmd_mount`, `sd_rd_stats`/`sd_wr_stats` (calls, whole, bytes, cycles/256, sizes) |
| `src/fsops.c` | `copy_file()`: `sd_fread`/`sd_fwrite` (32 KB); the progress bar's title shows MB/s (`op_header()`) |
| `src/tools.c` | hashing reads with `sd_fread` (32 KB) |
| `src/unzip.c` | stored and deflated data: `sd_fread` (16 KB) to read, `sd_fwrite` to write; headers stay on stdio |
| `src/video.c` | MJPEG frames: `sd_fread` |
| `Makefile` | `src/sd_onecmd.c`; `FM_DEFS` for extra definitions |
| `src/main.c`, `src/tools.c` | only with `FM_SELFTEST` (not in the normal build): the hook the tests use |
| `tools/test/gwemu_sd_onecmd.py` | the gwemu test |
| `tools/test/console_sd_onecmd.py` | the test on the console, over the ST-Link probe |

`SD_ONECMD`: 0 = stdio as before, 1 = normal, 2 = whole writes on any mount (for
gwemu, which never sets SPI1EN; not for the console's other mount).

## Tested in gwemu (no timing)

`tools/test/gwemu_sd_onecmd.py`, with an `FM_SELFTEST` build, with and without
the change: a random 2,097,929 B file and a zip of 4 entries (one stored of
70,001 B, deflated ones of 208,008, 300 and 100,003 B). The three checks pass in
all three modes: the copy is identical byte for byte, its CRC32 matches the PC's
(7ab2a321) and the 4 entries come out identical.

| Mode (`SD_ONECMD`) | reads (whole / total) | writes (whole / total) | result |
|---|---|---|---|
| 0, stdio | 0 / 147 | 0 / 89 | PASS |
| 1, normal | 146 / 147 | 0 / 89 (*) | PASS |
| 2, whole writes on any mount | 146 / 147 | 83 / 89 | PASS |

(*) gwemu does not set RCC's SPI1EN bit, so there mode 1 treats the card as the
other mount and writes through stdio. On the console, on the SPI1 mount, mode 1
writes whole.

`tools/test/run.sh` (the PC tests of hashing and zip) still passes.

## Writes go in 4 KB pieces

A large read is still ONE command. A large write goes in 4 KB pieces
(`SD_WR_PIECE`), one command each: in DosAT, a savestate written in 32 KB
pieces broke Doom when it was loaded on the console (2026-12-18), and the same
file written in 4 KB pieces did not. 4 KB is the size proven on the console
(5,600 writes read back, all intact). gwemu cannot show this: in the normal
mode it never takes the whole-write path.

## Measured on the console (2026-12-18)

`tools/test/console_sd_onecmd.py`: the same three jobs on a 8,389,385 B file
and the same zip, the same console (SPI1 mount), one build with the change and
one without. Times from the console's own clock (`HAL_GetTick`), not the PC's.

| Job | stdio (1 KB) | one command | |
|---|---|---|---|
| copy 8 MB (read + write) | 33.1 s (0.24 MB/s) | 11.1 s (0.72 MB/s) | x3.0 |
| CRC32 of the copy (read) | 4.7 s (1.70 MB/s) | 2.7 s (2.98 MB/s) | x1.8 |
| extract the zip (4 files, 378 KB) | 2.2 s | 1.3 s | x1.7 |

All three jobs come out right both ways: the copy's CRC32 matches the PC's and
the 4 extracted files, read back over the probe, are identical. Calls: 530 of
531 reads and 275 of 281 writes whole, nearly all of 16-64 KB.

Not measured: MJPEG video (its reads go through the same `sd_fread`).

## Risk

The change relies on the internal fields of newlib-nano's `FILE`; if the
firmware changes its C library, run `tools/test/console_sd_onecmd.py` again
(or build with `SD_ONECMD=0`). The clean way would be a firmware call that
reads or writes a whole block.
