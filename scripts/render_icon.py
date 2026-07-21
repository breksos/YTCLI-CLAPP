"""Generate assets/icon.png — a volt play-triangle on the Clatch dark ground.

Pure stdlib (zlib + struct), no Pillow. Rerun after a rename: uv run python scripts/render_icon.py
"""

import struct
import sys
import zlib
from pathlib import Path

W = H = 512
BG = (10, 11, 16)        # the Clatch "space" ground
VOLT = (225, 255, 0)     # the volt accent (#e1ff00)

# Play triangle: apex right, roughly centered with optical correction.
X0, X1 = 178, 396
HALF = 124
CX_SHIFT = 0


def inside(x: int, y: int) -> bool:
    if x < X0 or x > X1:
        return False
    t = (x - X0) / (X1 - X0)
    return abs(y - H / 2 - CX_SHIFT) <= HALF * (1 - t)


def chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data))


def main() -> None:
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        for x in range(W):
            raw.extend(VOLT if inside(x, y) else BG)
    png = (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
        + chunk(b"IEND", b"")
    )
    out = Path(__file__).resolve().parent.parent / "assets" / "icon.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(png)
    print(f"wrote {out} ({len(png)} bytes)")


if __name__ == "__main__":
    sys.exit(main())
