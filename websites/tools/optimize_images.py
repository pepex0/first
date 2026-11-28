"""Bilder für eine Website optimieren: WebP in zwei Breiten (…-sm = 480 px, normal = max. 1200 px).

    python websites/tools/optimize_images.py QUELLORDNER ZIELORDNER [name=quelle ...]

Ohne Zuordnungen werden alle Bilder des Quellordners unter ihrem Dateinamen (ohne Endung) übernommen.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PIL import Image

MAX_W, SM_W, Q = 1200, 480, 76


def save(im: Image.Image, dest: Path, width: int) -> None:
    im = im.copy()
    if im.width > width:
        im.thumbnail((width, width * 4), Image.LANCZOS)
    im.save(dest, "WEBP", quality=Q, method=6)


def convert(src: Path, out_dir: Path, name: str) -> None:
    im = Image.open(src)
    im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
    save(im, out_dir / f"{name}.webp", MAX_W)
    if im.width > SM_W * 1.3:
        save(im, out_dir / f"{name}-sm.webp", SM_W)


def main() -> None:
    src_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    pairs = [a.split("=", 1) for a in sys.argv[3:]]
    if not pairs:
        pairs = [[p.stem, p.name] for p in sorted(src_dir.iterdir()) if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".webp")]
    for name, file in pairs:
        convert(src_dir / file, out_dir, name)
        print("ok", name)


if __name__ == "__main__":
    main()
