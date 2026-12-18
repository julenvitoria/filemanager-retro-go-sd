/*
 * sd_onecmd -- one card command per large read or write.
 *
 * Ported from DosAT (julenvitoria/dosat-retro-go-sd, src/main.c: sd_fread and
 * sd_fwrite; docs/12_memory_tiers.md §9g). The firmware's stdio (newlib-nano)
 * gives every FILE a 1 KB buffer, and a large fread()/fwrite() goes through it
 * in 1 KB pieces: one card command per KB. For a transfer at least that large
 * the FILE's buffer becomes the caller's memory for the length of the call, so
 * newlib hands FatFs the whole transfer as ONE f_read/f_write, and FatFs one
 * multi-block command (CMD18 / CMD25).
 *
 * Use sd_fread()/sd_fwrite() where fread()/fwrite() move large blocks; small
 * reads and writes (headers, text) stay as they are, and these functions pass
 * them to stdio anyway.
 *
 * A/B in ONE build: `sd_onecmd` (default SD_ONECMD, 1) set to 0 at run time --
 * with the probe, or from a menu -- puts every call back on stdio. The
 * counters say how many calls, of what sizes, and how long they took.
 */
#ifndef SD_ONECMD_H
#define SD_ONECMD_H

#include <stdio.h>
#include <stdint.h>
#include <stddef.h>

#ifndef SD_ONECMD
#define SD_ONECMD 1             /* 0: built in, but off until set at run time */
#endif

/* 1 = one command per transfer, 0 = stdio. 2 = also whole WRITES off the SPI1
   mount: for gwemu, which does not set RCC's SPI1EN bit, so its writes would
   otherwise never take the whole path. Not for the console's other mount. */
extern volatile uint8_t sd_onecmd;
extern volatile uint8_t sd_onecmd_mount;  /* 0 not known yet, 1 SPI1 (whole writes), 2 other (stdio writes) */

/* Size buckets for the histograms: <1 KB, <4 KB, <16 KB, <64 KB, <256 KB, more. */
#define SD_HIST 6
typedef struct {
    uint32_t calls, whole;      /* calls; how many went as one command */
    uint32_t bytes_lo, bytes_hi;/* bytes moved (64-bit, as two words for the probe) */
    uint32_t cyc256;            /* time inside, CPU cycles / 256 */
    uint32_t hist[SD_HIST];
} sd_onecmd_stats_t;
extern volatile sd_onecmd_stats_t sd_rd_stats, sd_wr_stats;

#if defined(__arm__)
size_t sd_fread(void *buf, size_t n, FILE *f);
size_t sd_fwrite(const void *buf, size_t n, FILE *f);
void   sd_onecmd_stats_reset(void);
#else
/* PC builds (tools/test, the host build): another C library, plain stdio. */
static inline size_t sd_fread(void *buf, size_t n, FILE *f) { return fread(buf, 1, n, f); }
static inline size_t sd_fwrite(const void *buf, size_t n, FILE *f) { return fwrite(buf, 1, n, f); }
static inline void sd_onecmd_stats_reset(void) {}
#endif

#endif
