"""
picoCTF 2023 — MSB (Forensics, Medium)

The image "passes LSB statistical analysis", so the payload is not in the least
significant bit. Extract bit 7 (the MSB) of every RGB channel, pack the bits
into bytes, and read the flag out of the resulting stream.

Usage:
    python solve.py [image.png]
"""
import re
import sys
from pathlib import Path

import numpy as np
from PIL import Image

DEFAULT_IMAGE = "Ninja-and-Prince-Genji-Ukiyoe-Utagawa-Kunisada.flag.png"
# picoCTF ships picoCTF{...}; the Cylab Academy mirror uses academy{...}.
FLAG_RE = re.compile(rb"(?:picoCTF|academy)\{[^}]+\}")


def extract_msb(path: Path) -> bytes:
    """Return the MSB of every RGB channel, packed 8 bits per byte."""
    with Image.open(path) as img:
        pixels = np.array(img.convert("RGB"))
    bits = ((pixels >> 7) & 1).flatten()
    return np.packbits(bits).tobytes()


def main() -> int:
    path = Path(sys.argv[1] if len(sys.argv) > 1 else DEFAULT_IMAGE)
    if not path.is_file():
        print(f"[-] File not found: {path}", file=sys.stderr)
        return 1

    data = extract_msb(path)
    print(f"[*] Extracted {len(data):,} bytes from the MSB plane of {path.name}")

    matches = FLAG_RE.findall(data)
    if not matches:
        print("[-] No flag. Try one channel at a time, or render the MSB plane as an image.")
        return 1

    for m in matches:
        print("[+] Flag:", m.decode())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
