#!/usr/bin/env python3
"""Build romfs/applet_splash.rgba.z from assets/splash.png.

The Switch platform overlay reads ``romfs:/applet_splash.rgba.z`` while the
NRO is running as an applet (Album), then waits for a button and exits.  The
engine only runs in title mode, so this image is just a "launch me from
hbmenu" card.

The file is 1280x720 RGBA8, raw, zlib-compressed at level 9.
"""

from __future__ import annotations

import sys
import zlib
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    raise SystemExit("Pillow is required: python -m pip install Pillow")

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "splash.png"
DST = ROOT / "romfs" / "applet_splash.rgba.z"
WIDTH, HEIGHT = 1280, 720


def main() -> int:
    if not SRC.exists():
        raise SystemExit(f"missing {SRC}")
    img = Image.open(SRC).convert("RGBA")
    if img.size != (WIDTH, HEIGHT):
        img = img.resize((WIDTH, HEIGHT), Image.LANCZOS)
    DST.parent.mkdir(parents=True, exist_ok=True)
    DST.write_bytes(zlib.compress(img.tobytes(), 9))
    print(f"wrote {DST} ({DST.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
