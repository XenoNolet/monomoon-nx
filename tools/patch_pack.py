#!/usr/bin/env python3
"""Patch a Godot 4.5+ (PCK format v3) pack for the MONOMOON Switch port.

The pack's ~300 MB data blob is copied verbatim.  The three Steam/GUIDE
scripts that cannot run on Switch are appended after it, and the directory
is rewritten so those entries point at the new payloads.  No game content is
read, decoded, or redistributed by this script; the payloads are the compiled
scripts shipped in ``assets/patch``.

Usage:
    python tools/patch_pack.py MONOMOON.pck MONOMOON.pck
    python tools/patch_pack.py --check MONOMOON.pck

The output must not be the input file: writing in place would truncate the
source while it is still being copied.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

PACK_MAGIC = 0x43504447  # "GDPC"
PACK_FORMAT_V3 = 3
HEADER_SIZE = 112
CHUNK = 1 << 20

# Stored path -> file under assets/patch/.
PATCHES = {
    "gg/scripts/game/steamworks.gdc": "steamworks.gdc",
    "gg/scripts/game/achievements/steam_achievements_controller.gdc":
        "steam_achievements_controller.gdc",
    "addons/guide/guide_input_tracker.gdc": "guide_input_tracker.gdc",
}


class PckError(Exception):
    pass


@dataclass
class Entry:
    raw_path: bytes
    offset: int
    size: int
    md5: bytes
    flags: int

    @property
    def path(self) -> str:
        return self.raw_path.rstrip(b"\0").decode("utf-8", "replace")


@dataclass
class Pack:
    header: bytes
    file_base: int
    dir_offset: int
    entries: list[Entry]


def _u32(data: bytes, off: int) -> int:
    return struct.unpack_from("<I", data, off)[0]


def _u64(data: bytes, off: int) -> int:
    return struct.unpack_from("<Q", data, off)[0]


def read_pack(path: Path) -> Pack:
    size = path.stat().st_size
    with path.open("rb") as f:
        header = f.read(HEADER_SIZE)
        if len(header) != HEADER_SIZE:
            raise PckError("file is shorter than a PCK header")
        if _u32(header, 0) != PACK_MAGIC:
            raise PckError("not a Godot GDPC pack")
        fmt = _u32(header, 4)
        if fmt != PACK_FORMAT_V3:
            raise PckError(f"pack format is {fmt}, need {PACK_FORMAT_V3}")
        pack_flags = _u32(header, 20)
        if pack_flags & 1:  # PACK_DIR_ENCRYPTED
            raise PckError("pack directory is encrypted; this patcher cannot read it")
        if pack_flags & 4:  # PACK_SPARSE_BUNDLE
            raise PckError("sparse bundle packs are not supported")
        file_base, dir_offset = struct.unpack_from("<QQ", header, 24)
        if file_base < HEADER_SIZE or file_base > dir_offset or dir_offset >= size:
            raise PckError(
                f"bogus pack offsets: file_base={file_base} "
                f"dir_offset={dir_offset} size={size}"
            )

        f.seek(dir_offset)
        count = _read_u32(f)
        entries: list[Entry] = []
        for _ in range(count):
            plen = _read_u32(f)
            if plen == 0 or plen > 4096:
                raise PckError(f"bad path length {plen} in directory")
            raw_path = _read_exact(f, plen)
            offset = _read_u64(f)
            entry_size = _read_u64(f)
            md5 = _read_exact(f, 16)
            flags = _read_u32(f)
            entries.append(Entry(raw_path, offset, entry_size, md5, flags))

    return Pack(header, file_base, dir_offset, entries)


def _read_exact(f, n: int) -> bytes:
    data = f.read(n)
    if len(data) != n:
        raise PckError("truncated pack")
    return data


def _read_u32(f) -> int:
    return struct.unpack("<I", _read_exact(f, 4))[0]


def _read_u64(f) -> int:
    return struct.unpack("<Q", _read_exact(f, 8))[0]


def load_payloads(payload_dir: Path) -> dict[str, bytes]:
    payloads: dict[str, bytes] = {}
    for target, name in PATCHES.items():
        src = payload_dir / name
        try:
            data = src.read_bytes()
        except OSError as exc:
            raise PckError(f"cannot read patch payload {src}: {exc}") from exc
        if len(data) < 8 or data[:4] != b"GDSC":
            raise PckError(f"{src} is not a compiled GDScript (.gdc) file")
        payloads[target] = data
    return payloads


def _write_u32(f, value: int) -> None:
    f.write(struct.pack("<I", value))


def _write_u64(f, value: int) -> None:
    f.write(struct.pack("<Q", value))


def _write_entry(f, raw_path: bytes, offset: int, size: int, md5: bytes,
                 flags: int) -> None:
    _write_u32(f, len(raw_path))
    f.write(raw_path)
    _write_u64(f, offset)
    _write_u64(f, size)
    f.write(md5)
    _write_u32(f, flags)


def patch(in_path: Path, out_path: Path, payload_dir: Path) -> int:
    if in_path.resolve() == out_path.resolve():
        raise PckError("input and output must be different files")

    pack = read_pack(in_path)
    payloads = load_payloads(payload_dir)

    found: dict[str, Entry] = {}
    for entry in pack.entries:
        if entry.path in payloads:
            if entry.path in found:
                raise PckError(f"pack has duplicate entry: {entry.path}")
            found[entry.path] = entry

    missing = sorted(set(payloads) - set(found))
    if missing:
        raise PckError(
            "pack is missing the expected script(s): " + ", ".join(missing)
        )

    # Slots are assigned in directory order.  That is also the order the
    # payloads are appended in, so a replaced entry keeps its place and the
    # rest of the directory is untouched.
    slots: dict[str, int] = {}
    appended = 0
    for entry in pack.entries:
        if entry.path in payloads:
            slots[entry.path] = (pack.dir_offset - pack.file_base) + appended
            appended += len(payloads[entry.path])

    out_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = out_path.with_name(out_path.name + ".tmp")
    try:
        with in_path.open("rb") as src, tmp_path.open("wb") as dst:
            header = bytearray(pack.header)
            struct.pack_into("<Q", header, 32, pack.dir_offset + appended)
            dst.write(header)

            # file_base is 112 for a standalone 4.6 pack (104-byte header,
            # padded to 16).  Keep the same layout even if a future exporter
            # rounds it out further.
            dst.write(b"\0" * (pack.file_base - HEADER_SIZE))

            # Everything between file_base and the old directory is the data
            # blob (plus its padding).  Copy it byte-for-byte.
            to_copy = pack.dir_offset - pack.file_base
            src.seek(pack.file_base)
            while to_copy:
                chunk = src.read(min(CHUNK, to_copy))
                if not chunk:
                    raise PckError("input ended while copying the data blob")
                dst.write(chunk)
                to_copy -= len(chunk)

            for entry in pack.entries:
                if entry.path in payloads:
                    dst.write(payloads[entry.path])

            _write_u32(dst, len(pack.entries))
            for entry in pack.entries:
                if entry.path in payloads:
                    data = payloads[entry.path]
                    _write_entry(dst, entry.raw_path, slots[entry.path],
                                 len(data), hashlib.md5(data).digest(), 0)
                else:
                    _write_entry(dst, entry.raw_path, entry.offset,
                                 entry.size, entry.md5, entry.flags)

        os.replace(tmp_path, out_path)
    except BaseException:
        try:
            tmp_path.unlink()
        except OSError:
            pass
        raise

    return len(payloads)


def check(pack_path: Path, payload_dir: Path) -> bool:
    pack = read_pack(pack_path)
    payloads = load_payloads(payload_dir)
    by_path = {entry.path: entry for entry in pack.entries}

    ok = True
    with pack_path.open("rb") as f:
        for target, payload in payloads.items():
            entry = by_path.get(target)
            if entry is None:
                print(f"MISSING  {target}")
                ok = False
                continue
            f.seek(pack.file_base + entry.offset)
            actual = _read_exact(f, entry.size)
            actual_md5 = hashlib.md5(actual).digest()
            expected_md5 = hashlib.md5(payload).digest()
            if actual_md5 == expected_md5 and entry.md5 == expected_md5:
                print(f"OK       {target} ({entry.size} bytes)")
            elif actual_md5 == expected_md5:
                print(f"STALE    {target} (data matches, stored md5 does not)")
                ok = False
            else:
                print(f"STALE    {target}")
                ok = False
    return ok


def default_payload_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "assets" / "patch"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Patch a Godot PCK v3 for the MONOMOON Switch port."
    )
    parser.add_argument("input", type=Path, help="original MONOMOON.pck")
    parser.add_argument("output", nargs="?", type=Path,
                        help="patched output pack")
    parser.add_argument("--check", action="store_true",
                        help="verify an already patched pack and exit")
    parser.add_argument("--payload-dir", type=Path, default=default_payload_dir(),
                        help="directory containing the .gdc payloads "
                             "(default: assets/patch)")
    args = parser.parse_args(argv)

    if args.check:
        if args.output is not None:
            parser.error("--check takes only the pack path")
        try:
            return 0 if check(args.input, args.payload_dir) else 1
        except (OSError, PckError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2

    if args.output is None:
        parser.error("an output pack is required unless --check is used")

    try:
        replaced = patch(args.input, args.output, args.payload_dir)
    except (OSError, PckError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    print(f"patched {replaced} script(s)")
    print(f"wrote {args.output} ({args.output.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
