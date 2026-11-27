"""Kleine, reine Hilfsfunktionen."""

from __future__ import annotations

import re
import unicodedata
from typing import Sequence


def interp(points: Sequence[Sequence[float]], x: float | None) -> float:
    """Stückweise lineare Interpolation über sortierte Stützpunkte [[x, y], ...].

    Außerhalb des Bereichs wird der Randwert gehalten. ``None`` -> 0.0.
    """
    if x is None:
        return 0.0
    pts = sorted((float(a), float(b)) for a, b in points)
    if x <= pts[0][0]:
        return pts[0][1]
    if x >= pts[-1][0]:
        return pts[-1][1]
    for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
        if x0 <= x <= x1:
            if x1 == x0:
                return y1
            return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
    return pts[-1][1]  # pragma: no cover


def strip_accents(text: str) -> str:
    return "".join(
        c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)
    )


def norm(text: str | None) -> str:
    """Kleinbuchstaben, ohne Akzente, Whitespace zusammengefasst."""
    if not text:
        return ""
    return re.sub(r"\s+", " ", strip_accents(text).lower()).strip()


def slugify(text: str, max_len: int = 60) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", norm(text)).strip("-")
    return s[:max_len].strip("-") or "lead"


def clamp(x: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, x))
