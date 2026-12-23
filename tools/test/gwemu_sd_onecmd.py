#!/usr/bin/env python3
"""
gwemu (tier 2) check of src/sd_onecmd.c: copy, hash and unzip through it.

Needs a build with the self-test hook (main.c fm_test_req, tools.c
tool_selftest), which the release build does not have:

    make BUILD_DIR=build/st1 FM_DEFS="-DFM_SELFTEST -DSD_ONECMD=1"
    make BUILD_DIR=build/st0 FM_DEFS="-DFM_SELFTEST -DSD_ONECMD=0"   # stdio, to compare

The card: the firmware's sd_content, /homebrews/FileManager.bin preselected in
/CONFIG, and /data/ with fmt_big.bin (random, an odd size) and fmt_t.zip (stored and
deflated entries, odd sizes, one over 32 KB of output). The probe asks for:
1 copy big.bin -> copy.bin (op_copy), 2 CRC32 of copy.bin (as the hash tool
reads), 3 unzip t.zip -> unz/. Then gwemu stops, the card comes back and the
results are compared on the PC, byte for byte, plus sd_rd_stats/sd_wr_stats.

gwemu does NOT model timing: no speed is measured here, only correctness.

The gwemu side comes from a DosAT checkout (julenvitoria/dosat-retro-go-sd,
scripts/common): --dosat. Scratch goes to build/gwemu-test/ and is deleted at
the end (--keep keeps it).

    python3 tools/test/gwemu_sd_onecmd.py --fw <firmware build> --build build/st1
"""
import argparse
import atexit
import os
import random
import shutil
import subprocess
import sys
import time
import zipfile
import zlib

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
HIST = ("<1K", "<4K", "<16K", "<64K", "<256K", ">=256K")


def nm(elf):
    out = subprocess.run(["arm-none-eabi-nm", elf], capture_output=True, text=True).stdout
    syms = {}
    for line in out.splitlines():
        p = line.split()
        if len(p) == 3:
            try:
                syms[p[2]] = int(p[0], 16)
            except ValueError:
                pass
    return syms


def stats(b, syms, name):
    a = syms[name]
    w = [b.read_uint32(a + 4 * i) for i in range(11)]
    hist = ", ".join(f"{h} {n}" for h, n in zip(HIST, w[5:]) if n)
    return f"{name}: {w[0]} calls, {w[1]} whole, {(w[3] << 32 | w[2]) / 1048576:.2f} MB [{hist}]"


def wait_for(cond, seconds, step=1.0):
    t0 = time.time()
    while time.time() - t0 < seconds:
        if cond():
            return True
        time.sleep(step)
    return cond()


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dosat", default=os.path.expanduser("~/DosAT-retro-go-sd"))
    ap.add_argument("--fw", required=True, help="firmware build dir (qemu_bank1.bin, "
                    "qemu_bank2.bin, extflash.bin); sd_content is beside it")
    ap.add_argument("--build", default="build/st1", help="BUILD_DIR of a FM_SELFTEST build")
    ap.add_argument("--shots", action="store_true",
                    help="screenshots during the copy (its progress bar and MB/s) "
                         "into build/gwemu-shots/")
    ap.add_argument("--size", type=int, default=2 * 1048576 + 777, help="big.bin's size")
    ap.add_argument("--keep", action="store_true")
    args = ap.parse_args()

    sys.path.insert(0, os.path.abspath(args.dosat))
    from scripts.common.sdcard import QemuSDCardManager, create_image, push_tree
    from scripts.common.retrogo_config import build as build_config, rom_path
    from scripts.common.target import GwemuTarget, Image

    fw = os.path.abspath(args.fw)
    bdir = os.path.join(REPO, args.build)
    hb, elf = os.path.join(bdir, "FileManager.bin"), os.path.join(bdir, "filemanager_core.elf")
    syms = nm(elf)
    if "fm_test_req" not in syms:
        sys.exit(f"{elf} has no fm_test_req: build it with FM_DEFS=-DFM_SELFTEST")
    work = os.path.join(REPO, "build", "gwemu-test")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(work)
    if not args.keep:
        atexit.register(shutil.rmtree, work, True)

    # The test files.
    rnd = random.Random(7)
    big = rnd.randbytes(args.size)
    text = b"".join(rnd.choice([b"retro ", b"go ", b"game ", b"watch\n", b"zelda "])
                    for _ in range(40000))
    entries = {"stored.bin": (rnd.randbytes(70001), zipfile.ZIP_STORED),
               "deflated.txt": (text, zipfile.ZIP_DEFLATED),
               "sub/small.txt": (b"small\n" * 50, zipfile.ZIP_DEFLATED),
               "sub/rand.bin": (rnd.randbytes(100003), zipfile.ZIP_DEFLATED)}
    with open(os.path.join(work, "big.bin"), "wb") as fh:
        fh.write(big)
    with zipfile.ZipFile(os.path.join(work, "t.zip"), "w") as z:
        for name, (data, how) in entries.items():
            z.writestr(name, data, compress_type=how)

    sd = os.path.join(work, "sd.img")
    create_image(sd, size_mb=128)
    m = QemuSDCardManager(sd)
    push_tree(m, os.path.join(os.path.dirname(fw), "sd_content"))
    for d in ("homebrews", "data"):
        m.mkdir(d)
    m.push_file(hb, "homebrews/FileManager.bin")
    m.push_file(os.path.join(work, "big.bin"), "data/fmt_big.bin")
    m.push_file(os.path.join(work, "t.zip"), "data/fmt_t.zip")
    cfg = os.path.join(work, "CONFIG")
    with open(cfg, "wb") as fh:
        fh.write(build_config(startup_file=rom_path("homebrew", "FileManager.bin")))
    m.push_file(cfg, "CONFIG")

    tl = os.path.join(work, "boot.tl")
    with open(tl, "w") as fh:
        fh.write("4.0  press a\n5.0  press a\n")
        if args.shots:              # (the copy runs from ~12 s; 60 s cap)
            for k, at in enumerate((20, 30, 40, 50, 58)):
                fh.write(f"{at}.0 screenshot copy{k}.png\n")
    out = os.path.join(work, "out.img")
    t = GwemuTarget(Image(bank1=os.path.join(fw, "qemu_bank1.bin"),
                          bank2=os.path.join(fw, "qemu_bank2.bin"),
                          extflash=os.path.join(fw, "extflash.bin"),
                          sdcard=sd, elf=elf, intflash_bank=1),
                    timeline=tl, keep_temp=args.keep)
    t.card_out = out
    res = {}
    try:
        t.start()
        b = t.backend
        time.sleep(12)                                  # boot, launch, first list
        for req, name in ((1, "copy"), (2, "hash"), (3, "unzip")):
            d0 = b.read_uint32(syms["fm_test_done"])
            b.write_uint32(syms["fm_test_req"], req)
            t0 = time.time()
            if not wait_for(lambda: b.read_uint32(syms["fm_test_done"]) > d0, 600, 2.0):
                print(f"FAIL: {name} never finished (fm_test_req "
                      f"{b.read_uint32(syms['fm_test_req'])})")
                return 1
            res[name] = (b.read_uint32(syms["fm_test_rc"]), time.time() - t0)
        crc, nbytes = b.read_uint32(syms["fm_test_crc"]), b.read_uint32(syms["fm_test_bytes"])
        onoff = b.read_uint32(syms["sd_onecmd"]) & 0xFF
        mount = b.read_uint32(syms["sd_onecmd_mount"]) & 0xFF
        rd, wr = stats(b, syms, "sd_rd_stats"), stats(b, syms, "sd_wr_stats")
    finally:
        if args.shots:
            t.collect_artifacts(os.path.join(os.getcwd(), "build", "gwemu-shots"))
        t.stop()

    if not os.path.exists(out):
        # An older GwemuTarget ignores card_out: every file would then read as
        # missing and look like a File Manager fault (2026-12-23).
        sys.exit(f"no card came back from gwemu: {args.dosat} is too old "
                 "(its GwemuTarget has no card_out)")

    print(f"sd_onecmd = {onoff}, mount {mount} (1 SPI1, 2 other, 0 no whole write tried)")
    print(rd)
    print(wr)
    ok = True

    def get(remote):
        local = os.path.join(work, "got_" + remote.replace("/", "_"))
        r = subprocess.run(["mcopy", "-i", out + "@@1M", "-o", f"::{remote}", local],
                           capture_output=True)
        return open(local, "rb").read() if r.returncode == 0 else None

    rc, secs = res["copy"]
    copy = get("data/fmtest/copy.bin")
    good = rc == 0 and copy == big
    print(f"{'ok  ' if good else 'FAIL'} copy: rc {rc}, {len(copy) if copy else 'no'} bytes"
          f" of {len(big)} ({secs:.0f} s in gwemu)")
    ok &= good
    rc, secs = res["hash"]
    good = rc == 0 and crc == zlib.crc32(big) and nbytes == len(big)
    print(f"{'ok  ' if good else 'FAIL'} hash: CRC32 {crc:08x} (PC {zlib.crc32(big):08x}),"
          f" {nbytes} bytes ({secs:.0f} s)")
    ok &= good
    rc, secs = res["unzip"]
    status, bad, files = rc & 0xFF, (rc >> 8) & 0xFF, rc >> 16
    good = status == 0 and bad == 0 and files == len(entries)
    for name, (data, _) in entries.items():
        got = get("data/fmtest/unz/" + name)
        same = got == data
        good &= same
        print(f"     unz/{name}: {'same' if same else 'DIFFERENT'} ({len(data)} B)")
    print(f"{'ok  ' if good else 'FAIL'} unzip: status {status}, bad {bad}, files {files} ({secs:.0f} s)")
    ok &= good
    print("PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
