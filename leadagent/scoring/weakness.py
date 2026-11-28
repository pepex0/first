"""Weakness Score: Summe der Mängel-Gewichte (gekappt) + Finding-Objekte mit spanischen Texten."""

from __future__ import annotations

import math

from leadagent.util import clamp


def build_findings(hits: list[tuple[str, str]], catalog: dict) -> list[dict]:
    out = []
    for fid, evidence in hits:
        meta = catalog[fid]
        fmt = lambda s: (s or "").replace("{evidence}", evidence or "").replace(" ()", "")
        out.append({
            "id": fid,
            "weight": float(meta["weight"]),
            "category": meta["category"],
            "sales_value": int(meta.get("sales_value", 1)),
            "screenshot": meta.get("screenshot", "desktop"),
            "upsell": meta.get("upsell"),
            "evidence": evidence,
            "title_es": fmt(meta["title_es"]),
            "explain_es": fmt(meta["explain_es"]),
            "cost_es": fmt(meta["cost_es"]),
            "hook_es": fmt(meta.get("hook_es", "")),
            "fix_es": fmt(meta.get("fix_es", "")),
        })
    out.sort(key=lambda f: (-f["weight"] * f["sales_value"], f["id"]))
    return out


def weakness_score(findings: list[dict], cap: float = 100, saturation: float = 0) -> float:
    raw = sum(f["weight"] for f in findings)
    if saturation and saturation > 0:
        return round(cap * (1 - math.exp(-raw / saturation)), 1)
    return round(clamp(raw, 0, cap), 1)


def top_findings(findings: list[dict], n: int = 3) -> list[dict]:
    """Die n verkaufsstärksten Mängel, möglichst aus unterschiedlichen Kategorien."""
    ranked = sorted(findings, key=lambda f: (-f["weight"] * f["sales_value"], f["id"]))
    picked, cats = [], set()
    for f in ranked:
        if f["category"] not in cats:
            picked.append(f)
            cats.add(f["category"])
        if len(picked) == n:
            return picked
    for f in ranked:
        if f not in picked:
            picked.append(f)
        if len(picked) == n:
            break
    return picked
