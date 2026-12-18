/*
 * sd_onecmd -- one card command per large read or write. See sd_onecmd.h.
 *
 * Ported from DosAT's sd_fread/sd_fwrite (src/main.c, "ONE CARD COMMAND PER
 * TRANSFER"), where a 4 KB page write went from 11.3 ms to 3.5 ms on the
 * console (2026-12-18). The delicate parts, all from there:
 *
 *  - READ: what the FILE already holds (f->_r bytes at f->_p) is copied out
 *    first; then the FILE's buffer is pointed at the rest of the caller's
 *    memory, fread() refills it with ONE f_read of that size, and the original
 *    buffer (_bf._base, _p, _bf._size) goes back with _r = 0. fclose() frees
 *    _bf._base, so the original pointer must ALWAYS be restored.
 *  - WRITE: the caller's block is handed over as a FULL buffer and fflush()
 *    writes it: nothing is copied and nothing is stored through `buf`. Only
 *    on the SPI1 mount: on the other one (Yota9's, the card on the external
 *    flash's pins) the firmware writes sector by sector whatever it is given,
 *    so stdio stays. And never from external flash (0x90000000 up): while the
 *    card is written on that mount the flash is off the bus.
 *  - Not for less than the FILE's buffer (a run of small sequential reads is
 *    what that buffer is good at), nor an unbuffered stream, nor a stream in
 *    the other direction (a read on a stream with writes pending, a write on
 *    one that is reading): stdio keeps those.
 */
#if defined(__arm__)
#include <string.h>
#include "sd_onecmd.h"
#include "retro-go/gw_firmware_abi.h"

/* fflush() is not one of the SDK's bridged libc calls: through the ABI. */
#define SD_WR_PIECE 4096u
#define sd_fflush(f) (gw_firmware_abi()->fflush(f))

volatile uint8_t sd_onecmd = SD_ONECMD;
volatile uint8_t sd_onecmd_mount;
volatile sd_onecmd_stats_t sd_rd_stats, sd_wr_stats;

#define DEMCR       (*(volatile uint32_t *)0xE000EDFCu)
#define DWT_CTRL    (*(volatile uint32_t *)0xE0001000u)
#define DWT_CYCCNT  (*(volatile uint32_t *)0xE0001004u)
/* RCC APB2ENR, SPI1EN: the card is on SPI1 (the usual mount) when it is set.
   The same test DosAT makes before a whole write. */
#define RCC_APB2ENR (*(volatile uint32_t *)0x58024550u)
#define RCC_SPI1EN  (1u << 12)

static uint32_t cyc_now(void)
{
    if (!(DWT_CTRL & 1u)) {
        DEMCR |= 1u << 24;                      /* TRCENA */
        DWT_CTRL |= 1u;                         /* CYCCNTENA */
    }
    return DWT_CYCCNT;
}

static void account(volatile sd_onecmd_stats_t *s, size_t n, int whole, uint32_t t0)
{
    unsigned b = n < 1024u ? 0 : n < 4096u ? 1 : n < 16384u ? 2 :
                 n < 65536u ? 3 : n < 262144u ? 4 : 5;
    uint32_t lo = s->bytes_lo + (uint32_t)n;
    if (lo < s->bytes_lo)
        s->bytes_hi++;
    s->bytes_lo = lo;
    s->calls++;
    s->whole += (uint32_t)whole;
    s->hist[b]++;
    s->cyc256 += (cyc_now() - t0) >> 8;
}

void sd_onecmd_stats_reset(void)
{
    memset((void *)&sd_rd_stats, 0, sizeof sd_rd_stats);
    memset((void *)&sd_wr_stats, 0, sizeof sd_wr_stats);
}

/*
 * A FILE has no buffer until its first read or write (newlib makes it then;
 * fseek() makes it too), so the first large transfer on a stream just opened
 * would go 1 KB at a time -- and a file opened and read in one go would never
 * be read whole. So one byte goes through stdio first: that makes the buffer
 * (one 1 KB card command on a read, none on a write, where it waits in the
 * buffer and goes out ahead of the block) and the rest goes whole.
 */
size_t sd_fread(void *buf, size_t n, FILE *f)
{
    uint32_t t0 = cyc_now();
    unsigned char *q = (unsigned char *)buf;
    size_t had = 0, m = n, done;
    int whole = 0;

    if (sd_onecmd && !f->_bf._base && n > 1024u && !(f->_flags & (__SNBF | __SWR))) {
        if (fread(q, 1, 1, f) != 1) {           /* EOF or an error */
            account(&sd_rd_stats, n, 0, t0);
            return 0;
        }
        had = 1;
        q++;
        m--;
    }
    unsigned char *base = f->_bf._base;
    int size = f->_bf._size;
    if (!sd_onecmd || m < (size_t)size || !base || (f->_flags & (__SNBF | __SWR))
            || f->_r < 0 || (size_t)f->_r >= m) {
        done = fread(q, 1, m, f);
    } else {
        done = 0;
        if (f->_r) {                            /* what the FILE already holds */
            done = (size_t)f->_r;
            memcpy(q, f->_p, done);
            f->_r = 0;
        }
        f->_bf._base = f->_p = q + done;
        f->_bf._size = (int)(m - done);
        done += fread(q + done, 1, m - done, f);
        f->_bf._base = f->_p = base;            /* always: fclose() frees it */
        f->_bf._size = size;
        f->_r = 0;
        whole = 1;
    }
    account(&sd_rd_stats, n, whole, t0);
    return had + done;
}

size_t sd_fwrite(const void *buf, size_t n, FILE *f)
{
    uint32_t t0 = cyc_now();
    const unsigned char *q = (const unsigned char *)buf;
    size_t had = 0, m = n, done;
    int whole = 0, rc;

    if (!sd_onecmd || n <= 1024u || (uintptr_t)buf >= 0x90000000u
            || (f->_flags & (__SNBF | __SLBF | __SRD)) || !(f->_flags & __SWR)) {
        done = fwrite(buf, 1, n, f);
        account(&sd_wr_stats, n, 0, t0);
        return done;
    }
    if (sd_onecmd != 2 && !(RCC_APB2ENR & RCC_SPI1EN)) {   /* (2: tests, see .h) */
        sd_onecmd_mount = 2;
        done = fwrite(buf, 1, n, f);
        account(&sd_wr_stats, n, 0, t0);
        return done;
    }
    sd_onecmd_mount = 1;
    if (!f->_bf._base) {
        if (fwrite(q, 1, 1, f) != 1) {
            account(&sd_wr_stats, n, 0, t0);
            return 0;
        }
        had = 1;
        q++;
        m--;
    }
    unsigned char *base = f->_bf._base;
    int size = f->_bf._size;
    if (!base || m <= (size_t)size) {
        done = fwrite(q, 1, m, f);
    } else if (f->_p != base && sd_fflush(f) != 0) {
        done = 0;                               /* what it held did not go out */
    } else {
        /* In pages of SD_WR_PIECE, not the whole block: 4 KB writes are the
           size proven on the console (DosAT, 5,600 read back intact); DosAT's
           savestate written in 32 KB writes broke the game after loading it
           there (2026-12-18), the same file in 4 KB writes did not. */
        f->_flags &= ~__SEOF;
        done = 0;
        rc = 0;
        while (rc == 0 && m - done >= (size_t)size + 1) {
            size_t k = m - done > SD_WR_PIECE ? SD_WR_PIECE : m - done;
            f->_bf._base = (unsigned char *)(uintptr_t)(q + done);
            f->_bf._size = (int)k;
            f->_p = f->_bf._base + k;
            f->_r = f->_w = 0;
            rc = sd_fflush(f);
            f->_bf._base = f->_p = base;        /* always: fclose() frees it */
            f->_bf._size = f->_w = size;
            if (rc == 0)
                done += k;
        }
        if (rc == 0 && done < m)                /* a tail of one buffer or less */
            done += fwrite(q + done, 1, m - done, f);
        whole = 1;
    }
    account(&sd_wr_stats, n, whole, t0);
    return had + done;
}
#endif /* __arm__ */
