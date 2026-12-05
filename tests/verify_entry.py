#!/usr/bin/env python3
"""Mirror of the house gate for this bounty, run on the entry's own output.

The competition publishes no local scorer -- the server grades every entry --
so the only thing an entrant can verify before submitting is the gate the rules
state: /output/entry.png is a whole PNG or JPEG, at most 1 MiB, at most
1024x1024 pixels, and two runs write byte-identical files (the program is
deterministic, no clock and no randomness).

Run: python3 tests/verify_entry.py
"""

import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_BYTES = 1_048_576
MAX_SIDE = 1024

fails = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (("  " + detail) if detail else ""))
    if not ok:
        fails.append(name)


def run_once(workdir):
    proc = subprocess.run([sys.executable, os.path.join(ROOT, "main.py")],
                          cwd=workdir, capture_output=True, text=True, timeout=120)
    out = os.path.join(workdir, "output", "entry.png")
    return proc, out


def png_shape(data):
    """(width, height, colour type, bit depth) if the bytes are one whole PNG."""
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    i = 8
    first = last = None
    shape = None
    idat = b""
    while i < len(data):
        if i + 8 > len(data):
            return None
        length = struct.unpack(">I", data[i:i + 4])[0]
        tag = data[i + 4:i + 8]
        body = data[i + 8:i + 8 + length]
        crc = data[i + 8 + length:i + 12 + length]
        if len(body) != length or len(crc) != 4:
            return None
        if struct.unpack(">I", crc)[0] != zlib.crc32(tag + body) & 0xFFFFFFFF:
            return None
        if first is None:
            first = tag
        last = tag
        if tag == b"IHDR":
            w, h, depth, colour = struct.unpack(">IIBB", body[:10])
            shape = (w, h, colour, depth)
        if tag == b"IDAT":
            idat += body
        i += 12 + length
    if first != b"IHDR" or last != b"IEND" or i != len(data) or shape is None:
        return None
    try:
        raw = zlib.decompress(idat)
    except zlib.error:
        return None
    w, h, colour, depth = shape
    if depth != 8 or colour not in (0, 2, 4, 6):
        return None
    channels = {0: 1, 2: 3, 4: 2, 6: 4}[colour]
    if len(raw) != h * (1 + w * channels):
        return None
    return shape


def main():
    work = tempfile.mkdtemp(prefix="gate-")
    try:
        p1, out1 = run_once(work)
        check("run 1 exits 0", p1.returncode == 0, p1.stderr.strip()[:200])
        if not os.path.exists(out1):
            check("run 1 wrote output/entry.png", False)
            return
        data = open(out1, "rb").read()
        shape = png_shape(data)
        check("whole PNG (chunks, CRCs, IHDR..IEND, deflate length)", shape is not None)
        if shape:
            w, h = shape[0], shape[1]
            check("at most 1024x1024", w <= MAX_SIDE and h <= MAX_SIDE, "%dx%d" % (w, h))
        check("at most 1 MiB", len(data) <= MAX_BYTES, "%d bytes" % len(data))

        p2, out2 = run_once(work)
        data2 = open(out2, "rb").read() if os.path.exists(out2) else b""
        check("run 2 exits 0", p2.returncode == 0)
        check("two runs are byte-identical",
              hashlib.sha256(data).hexdigest() == hashlib.sha256(data2).hexdigest(),
              hashlib.sha256(data).hexdigest()[:16])
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print()
    if fails:
        print("not ready: %s" % ", ".join(fails))
        sys.exit(1)
    print("gate: all checks passed")


if __name__ == "__main__":
    main()
