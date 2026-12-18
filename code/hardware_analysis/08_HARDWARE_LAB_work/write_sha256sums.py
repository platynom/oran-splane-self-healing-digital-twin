#!/usr/bin/env python3
"""
write_sha256sums.py - Compute SHA-256 of every file under OUT and write OUT/SHA256SUMS.txt.
"""
import hashlib
import os

OUT = r"C:\Users\Admin\Documents\AI-Native Self-Healing O-RAN Network using a Digital Twin\08_HARDWARE_LAB_2026-11-16"
SUMS_PATH = os.path.join(OUT, "SHA256SUMS.txt")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    entries = []
    for dirpath, _, filenames in os.walk(OUT):
        for fn in sorted(filenames):
            full = os.path.join(dirpath, fn)
            if os.path.abspath(full) == os.path.abspath(SUMS_PATH):
                continue
            rel = os.path.relpath(full, OUT).replace("\\", "/")
            entries.append((sha256_file(full), rel))
    entries.sort(key=lambda x: x[1])
    with open(SUMS_PATH, "w", encoding="utf-8") as f:
        for h, rel in entries:
            f.write(f"{h}  {rel}\n")
    print(f"Wrote {len(entries)} entries to {SUMS_PATH}")


if __name__ == "__main__":
    main()
