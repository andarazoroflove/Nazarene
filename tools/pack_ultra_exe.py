#!/usr/bin/env python3
"""
Builds the dedicated `ultra/` folder for Nazarene: Way of the Cross ULTRA and
appends the self-contained NUPK asset archive directly onto `ultra/NazareneUltra.exe`
(so even if NazareneUltra.exe is copied alone or launched straight inside a .zip,
100% of CPS-2 sprites, panoramas, HD tiles, portraits, maps, and voices load!).
"""
import os
import shutil
import struct

ROOT = r"c:\Users\adam\code\Nazarene"
ASSETS_DIR = os.path.join(ROOT, "assets")
ULTRA_OUT_DIR = os.path.join(ROOT, "ultra")


def build_nupk_blob():
    files = []
    for dirpath, _, filenames in os.walk(ASSETS_DIR):
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT).replace("\\", "/")
            with open(full, "rb") as f:
                data = f.read()
            files.append((rel, data))

    chunks = []
    for rel, data in files:
        rb = rel.encode("utf-8")
        chunks.append(struct.pack("<I", len(rb)))
        chunks.append(rb)
        chunks.append(struct.pack("<I", len(data)))
        chunks.append(data)

    body = b"".join(chunks)
    return body, len(files)


def package_ultra_folder(src_exe_path):
    os.makedirs(ULTRA_OUT_DIR, exist_ok=True)

    # 1. Read clean compiled exe (strip existing NUPK trailer if present)
    with open(src_exe_path, "rb") as f:
        exe_bytes = f.read()
    if len(exe_bytes) >= 16 and exe_bytes[-4:] == b"NUPK":
        pak_start, _ = struct.unpack("<QI", exe_bytes[-16:-4])
        if pak_start < len(exe_bytes):
            exe_bytes = exe_bytes[:pak_start]

    # 2. Build NUPK payload and append to ultra/NazareneUltra.exe
    pak_body, count = build_nupk_blob()
    pak_start = len(exe_bytes)
    footer = struct.pack("<QI4s", pak_start, count, b"NUPK")
    bundled_exe = exe_bytes + pak_body + footer

    dst_exe = os.path.join(ULTRA_OUT_DIR, "NazareneUltra.exe")
    with open(dst_exe, "wb") as f:
        f.write(bundled_exe)

    # 3. Also sync ultra/assets/ & README so ultra/ is a complete standalone game directory
    dst_assets = os.path.join(ULTRA_OUT_DIR, "assets")
    if os.path.exists(dst_assets):
        shutil.rmtree(dst_assets)
    shutil.copytree(ASSETS_DIR, dst_assets)

    for extra in ("title.jpg", "README.md"):
        src_extra = os.path.join(ROOT, extra)
        if os.path.exists(src_extra):
            shutil.copy2(src_extra, os.path.join(ULTRA_OUT_DIR, extra))

    # Remove confusing loose NazareneUltra.exe in parent root so Adam always sees ultra/NazareneUltra.exe
    loose_ultra = os.path.join(ROOT, "NazareneUltra.exe")
    if os.path.exists(loose_ultra):
        try:
            os.remove(loose_ultra)
        except OSError:
            pass

    print(f"Packaged self-contained {dst_exe} ({len(bundled_exe)/(1024*1024):.1f} MB, {count} embedded ULTRA assets) + ultra/assets/")


if __name__ == "__main__":
    build_exe = os.path.join(ROOT, "build", "Nazarene.exe")
    if not os.path.exists(build_exe):
        raise SystemExit(f"Missing compiled binary: {build_exe}")
    package_ultra_folder(build_exe)
