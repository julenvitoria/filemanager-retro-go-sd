#!/usr/bin/env python3
"""
sd_onecmd on the REAL console: tools/test/gwemu_sd_onecmd.py's jobs over the
ST-Link, once per build given (an FM_SELFTEST build with SD_ONECMD=1, one
with 0), timed by the console's own clock (fm_test_ms, HAL_GetTick).

  1 copy /data/fmt_big.bin -> /data/fmtest/copy.bin (op_copy)
  2 CRC32 of the copy, compared with the PC's
  3 unzip /data/fmt_t.zip -> /data/fmtest/unz, read back and compared
  4 delete /data/fmtest (the File Manager's own op_delete)

The inputs go in /data because the probe cannot make a folder; the File
Manager makes /data/fmtest itself. The card's /homebrews/FileManager.bin and
/CONFIG are copied to build/console-backup/ (kept, timestamped) BEFORE
anything is written and put back at the end, whatever happened; the inputs
are removed. The console restarts after every card access (gnwmanager runs on
it) and at the end.

Uses DosAT's console tools (scripts/console_play.py, scripts/common/panel.py,
retrogo_config.py): --dosat names that checkout. One probe user at a time:
nothing else may hold the ST-Link (pgrep openocd must be empty).

    python3 tools/test/console_sd_onecmd.py --builds build/st1 build/st0
"""
import argparse
import datetime
import os
import random
import sys
import time
import zipfile
import zlib
import io


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[1])
    ap.add_argument("--dosat", default=os.path.expanduser("~/DosAT-retro-go-sd"))
    ap.add_argument("--builds", nargs="+", default=["build/st1", "build/st0"])
    ap.add_argument("--size", type=int, default=8 * 1048576 + 777)
    ap.add_argument("--boot", type=float, default=20.0,
                    help="seconds from the restart to the File Manager's main loop")
    args = ap.parse_args()
    # gnwmanager's open() kills EVERY openocd: another session's included.
    # 2026-12-18 this script cut a TIC-80 test that way. Refuse instead.
    import subprocess
    busy = subprocess.run(["pgrep", "-a", "openocd"], capture_output=True, text=True).stdout
    if busy.strip():
        sys.exit(f"the probe is in use, not starting:\n{busy}")
    here = os.getcwd()
    sys.path.insert(0, os.path.join(args.dosat, "scripts"))
    sys.path.insert(0, args.dosat)
    import console_play as cp                                   # noqa: E402
    from scripts.common.elf import get_symbols                  # noqa: E402
    from scripts.common.retrogo_config import patch, rom_path   # noqa: E402
    from gnwmanager.ocdbackend.openocd_backend import OpenOCDBackend  # noqa: E402

    builds = []
    for bd in args.builds:
        hb = os.path.join(here, bd, "FileManager.bin")
        elf = os.path.join(here, bd, "filemanager_core.elf")
        syms = get_symbols(elf)
        if "fm_test_req" not in syms:
            sys.exit(f"{elf} has no fm_test_req: build it with FM_DEFS=-DFM_SELFTEST")
        builds.append((bd, open(hb, "rb").read(), syms))

    rnd = random.Random(7)
    big = rnd.randbytes(args.size)
    text = b"".join(rnd.choice([b"retro ", b"go ", b"game ", b"watch\n", b"zelda "])
                    for _ in range(40000))
    entries = {"stored.bin": (rnd.randbytes(70001), zipfile.ZIP_STORED),
               "deflated.txt": (text, zipfile.ZIP_DEFLATED),
               "sub/small.txt": (b"small\n" * 50, zipfile.ZIP_DEFLATED),
               "sub/rand.bin": (rnd.randbytes(100003), zipfile.ZIP_DEFLATED)}
    zb = io.BytesIO()
    with zipfile.ZipFile(zb, "w") as z:
        for name, (data, how) in entries.items():
            z.writestr(name, data, compress_type=how)
    want_crc = zlib.crc32(big) & 0xFFFFFFFF

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    keep = os.path.join(here, "build", "console-backup")
    os.makedirs(keep, exist_ok=True)

    # Back up, then the inputs.
    b, g = cp.sd()
    try:
        orig_fm = g.sd_read_file("/homebrews/FileManager.bin")
        orig_cfg = g.sd_read_file("/CONFIG")
        open(os.path.join(keep, f"FileManager.bin.{stamp}"), "xb").write(orig_fm)
        open(os.path.join(keep, f"CONFIG.{stamp}"), "xb").write(orig_cfg)
        print(f"backed up FileManager.bin ({len(orig_fm)} B) and /CONFIG to {keep}")
        t = time.time()
        g.sd_write_file("/data/fmt_big.bin", big)
        g.sd_write_file("/data/fmt_t.zip", zb.getvalue())
        print(f"inputs on the card ({len(big)} B + {len(zb.getvalue())} B, {time.time() - t:.0f} s)")
    finally:
        cp.release(b, None)

    results = []
    try:
        for bd, hb, syms in builds:
            b, g = cp.sd()
            try:
                g.sd_write_file("/homebrews/FileManager.bin", hb)
                cfg = patch(orig_cfg, startup_file=rom_path("homebrew", "FileManager.bin"),
                            volume=0, backlight=0)
                g.sd_write_file("/CONFIG", cfg)
            finally:
                cp.release(b)                                   # restart: the FM boots
            time.sleep(args.boot)
            b = OpenOCDBackend()
            b.open()
            res = {"build": bd}
            try:
                def run(req):
                    d0 = b.read_uint32(syms["fm_test_done"])
                    b.write_uint32(syms["fm_test_req"], req)
                    t = time.time()
                    while time.time() - t < 600:
                        time.sleep(0.5)
                        if b.read_uint32(syms["fm_test_done"]) != d0:
                            return (b.read_uint32(syms["fm_test_rc"]),
                                    b.read_uint32(syms["fm_test_ms"]))
                    return None
                for req, name in ((1, "copy"), (2, "hash"), (3, "unzip")):
                    r = run(req)
                    if r is None:
                        print(f"{bd}: {name} never finished")
                        res[name] = None
                        break
                    res[name] = r
                res["crc"] = b.read_uint32(syms["fm_test_crc"])
                res["bytes"] = b.read_uint32(syms["fm_test_bytes"])
                res["onoff"] = b.read_uint32(syms["sd_onecmd"]) & 0xFF
                res["mount"] = b.read_uint32(syms["sd_onecmd_mount"]) & 0xFF
                for st in ("sd_rd_stats", "sd_wr_stats"):
                    a = syms[st]
                    res[st] = [b.read_uint32(a + 4 * i) for i in range(11)]
            finally:
                cp.release(b, None)
            # The unzip's files, read back.
            b, g = cp.sd()
            try:
                bad = []
                for name, (data, _) in entries.items():
                    try:
                        got = g.sd_read_file("/data/fmtest/unz/" + name)
                    except Exception as e:
                        got = None
                    if got != data:
                        bad.append(name)
                res["unz_bad"] = bad
            finally:
                cp.release(b)                                   # restart: FM again
            time.sleep(args.boot)
            b = OpenOCDBackend()
            b.open()
            try:
                d0 = b.read_uint32(syms["fm_test_done"])
                b.write_uint32(syms["fm_test_req"], 4)
                t = time.time()
                while time.time() - t < 120 and b.read_uint32(syms["fm_test_done"]) == d0:
                    time.sleep(0.5)
                res["cleanup_rc"] = b.read_uint32(syms["fm_test_rc"])
            finally:
                cp.release(b, None)
            results.append(res)
            report(res, len(big), want_crc)
    finally:
        b, g = cp.sd()
        try:
            g.sd_write_file("/homebrews/FileManager.bin", orig_fm)
            g.sd_write_file("/CONFIG", orig_cfg)
            for p in ("/data/fmt_big.bin", "/data/fmt_t.zip"):
                try:
                    g.sd_unlink(p)
                except Exception as e:
                    print(f"could not remove {p}: {e}")
            ok = g.sd_read_file("/homebrews/FileManager.bin") == orig_fm and \
                g.sd_read_file("/CONFIG") == orig_cfg
            print("FileManager.bin and /CONFIG put back" + ("" if ok else
                  " -- READ BACK DIFFERS: copies in build/console-backup"))
        finally:
            cp.release(b)
    fails = [r for r in results if not r.get("ok")]
    print("PASS" if results and not fails else "FAIL")
    return 0 if results and not fails else 1


def report(r, size, want_crc):
    def mbs(ms, n):
        return f"{n / 1048576 / (ms / 1000):5.2f} MB/s" if ms else "  -  "
    print(f"== {r['build']}: sd_onecmd {r.get('onoff')}, mount {r.get('mount')}")
    for k in ("sd_rd_stats", "sd_wr_stats"):
        w = r.get(k)
        if w:
            print(f"   {k}: {w[0]} calls, {w[1]} whole, "
                  f"{(w[2] | w[3] << 32) / 1048576:.2f} MB, hist {w[5:]}")
    ok = True
    c, h, u = r.get("copy"), r.get("hash"), r.get("unzip")
    if c:
        print(f"   copy  rc {c[0]}  {c[1]:6d} ms  {mbs(c[1], size)} (read + write)")
        ok &= c[0] == 0
    if h:
        good = r["crc"] == want_crc and r["bytes"] == size
        print(f"   hash  rc {h[0]}  {h[1]:6d} ms  {mbs(h[1], size)} (read)  CRC "
              f"{r['crc']:08x} vs PC {want_crc:08x}: {'same' if good else 'DIFFERENT'}")
        ok &= good and h[0] == 0
    if u:
        st, bad, files = u[0] & 0xFF, (u[0] >> 8) & 0xFF, u[0] >> 16
        print(f"   unzip status {st} bad {bad} files {files}  {u[1]:6d} ms  "
              f"read back: {'all same' if not r['unz_bad'] else 'DIFFERENT ' + str(r['unz_bad'])}")
        ok &= st == 0 and bad == 0 and files == 4 and not r["unz_bad"]
    print(f"   cleanup rc {r.get('cleanup_rc')}")
    r["ok"] = bool(ok and c and h and u)


if __name__ == "__main__":
    sys.exit(main())
