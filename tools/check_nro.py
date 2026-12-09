#!/usr/bin/env python3
"""Structural check for dist/MONOMOON.nro.

Verifies the NRO header, the ASET assets (JPEG icon, control.nacp), and the
RomFS payloads (args.txt and the applet splash).  This is not a substitute for
running on hardware; it is the cheapest way to catch a broken rebuild.

    python tools/check_nro.py [dist/MONOMOON.nro]
"""

from __future__ import annotations

import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_NRO = ROOT / "dist" / "MONOMOON.nro"
SPLASH_W, SPLASH_H = 1280, 720


def u32(d: bytes, off: int) -> int:
    return struct.unpack_from("<I", d, off)[0]


def u64(d: bytes, off: int) -> int:
    return struct.unpack_from("<Q", d, off)[0]


def fail(message: str) -> None:
    print(f"FAIL: {message}")
    raise SystemExit(1)


def romfs_files(romfs: bytes) -> dict[str, bytes]:
    if len(romfs) < 0x50:
        fail("RomFS is shorter than its header")
    file_table_ofs = u64(romfs, 0x38)
    file_table_size = u64(romfs, 0x40)
    partition_ofs = u64(romfs, 0x48)
    if partition_ofs != 0x200:
        fail(f"unexpected RomFS file partition offset {partition_ofs:#x}")

    files: dict[str, bytes] = {}
    at = file_table_ofs
    end = file_table_ofs + file_table_size
    while at < end:
        if at + 0x20 > len(romfs):
            fail("RomFS file table runs past the image")
        offset = u64(romfs, at + 8)
        size = u64(romfs, at + 16)
        name_size = u32(romfs, at + 28)
        name = romfs[at + 32:at + 32 + name_size].decode("utf-8", "replace")
        data_at = partition_ofs + offset
        files[name] = romfs[data_at:data_at + size]
        if len(files[name]) != size:
            fail(f"RomFS file {name!r} is truncated")
        at += 0x20 + ((name_size + 3) & ~3)
    return files


def main() -> int:
    nro_path = Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_NRO
    d = nro_path.read_bytes()

    if len(d) < 0x80:
        fail("NRO is too short")
    if d[0x10:0x14] != b"NRO0":
        fail("NRO0 magic is not at offset 0x10")
    nro_size = u32(d, 0x18)
    if nro_size >= len(d):
        fail("NRO size points past the file")

    aset = nro_size
    if d[aset:aset + 4] != b"ASET":
        fail(f"no ASET at NRO size ({aset:#x})")
    icon_ofs, icon_size, nacp_ofs, nacp_size, romfs_ofs, romfs_size = (
        u64(d, aset + 8 + 8 * i) for i in range(6)
    )
    icon = d[aset + icon_ofs:aset + icon_ofs + icon_size]
    nacp = d[aset + nacp_ofs:aset + nacp_ofs + nacp_size]
    romfs = d[aset + romfs_ofs:aset + romfs_ofs + romfs_size]
    if aset + romfs_ofs + romfs_size != len(d):
        fail("ASET/RomFS sizes do not reach the end of the NRO")

    if not icon.startswith(b"\xff\xd8"):
        fail("icon is not a JPEG")
    if len(icon) < 1000:
        fail("icon is suspiciously small")
    try:
        from PIL import Image
        import io
        img = Image.open(io.BytesIO(icon))
        if img.size != (256, 256):
            fail(f"icon is {img.size[0]}x{img.size[1]}, expected 256x256")
    except ImportError:
        pass

    if len(nacp) != 0x4000:
        fail(f"control.nacp is {len(nacp)} bytes, expected 0x4000")
    name = nacp[:0x200].split(b"\0")[0].decode("utf-8", "replace")
    version = nacp[0x3060:0x3070].split(b"\0")[0].decode("ascii", "replace")
    if not name:
        fail("control.nacp has no name")

    files = romfs_files(romfs)
    if "args.txt" not in files:
        fail("RomFS has no args.txt")
    args = files["args.txt"].decode("utf-8", "replace").split()
    # The port ships Godot's Mobile renderer on Vulkan (Mesa NVK): this is the
    # configuration measured at a solid 60 FPS on hardware.  GL Compatibility
    # remains a fallback only, selected by an external args.txt beside the NRO.
    if "--rendering-method" not in args or "mobile" not in args:
        fail(f"args.txt does not select the Mobile renderer: {args}")
    if "--rendering-driver" not in args or "vulkan" not in args:
        fail(f"args.txt does not select Vulkan: {args}")
    if "applet_splash.rgba.z" not in files:
        fail("RomFS has no applet_splash.rgba.z")
    raw = zlib.decompress(files["applet_splash.rgba.z"])
    if len(raw) != SPLASH_W * SPLASH_H * 4:
        fail(f"splash decompresses to {len(raw)} bytes, expected "
             f"{SPLASH_W * SPLASH_H * 4}")

    print(f"OK {nro_path}")
    print(f"   NRO   {len(d):,} bytes, segments end at {nro_size:#x}")
    print(f"   icon  {len(icon):,} bytes, JPEG 256x256")
    print(f"   NACP  {name!r} version {version!r}, {len(nacp):,} bytes")
    print(f"   RomFS {len(romfs):,} bytes: {', '.join(sorted(files))}")
    print(f"   splash {len(raw):,} RGBA bytes ({SPLASH_W}x{SPLASH_H})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
