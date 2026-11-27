"""Öffnungszeiten (Places regularOpeningHours) -> Wochenstunden."""

from __future__ import annotations


def weekly_hours(opening_hours: dict | None) -> tuple[float | None, bool]:
    """Rückgabe: (Stunden pro Woche, samstags geöffnet). None, wenn unbekannt."""
    if not opening_hours or not opening_hours.get("periods"):
        return None, False
    total = 0.0
    saturday = False
    for p in opening_hours["periods"]:
        o = p.get("open") or {}
        c = p.get("close")
        if o.get("day") == 6:
            saturday = True
        if c is None:  # rund um die Uhr geöffnet
            return 168.0, True
        start = o.get("day", 0) * 24 * 60 + o.get("hour", 0) * 60 + o.get("minute", 0)
        end = c.get("day", 0) * 24 * 60 + c.get("hour", 0) * 60 + c.get("minute", 0)
        if end <= start:
            end += 7 * 24 * 60
        total += (end - start) / 60
    return round(min(total, 168.0), 1), saturday
