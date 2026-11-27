"""Platzhalter: Umsatzdaten über eInforma/Axesor (kostenpflichtig, standardmäßig AUS).

Aktivierung: EINFORMA_ENABLED=true + EINFORMA_API_KEY in .env und in scoring.yaml
can_pay.weights.revenue > 0 setzen. Die eigentliche API-Anbindung ist bewusst nicht
implementiert (Vertrag/Endpunkte je Anbieter unterschiedlich).
"""

from __future__ import annotations


class RevenueProvider:
    def __init__(self, enabled: bool = False, api_key: str = ""):
        self.enabled = enabled and bool(api_key)
        self.api_key = api_key

    def revenue_signal(self, business: dict) -> float | None:
        """0..1 (z. B. Umsatzklasse) oder None, wenn nicht verfügbar."""
        if not self.enabled:
            return None
        raise NotImplementedError(
            "eInforma/Axesor-Anbindung ist ein Platzhalter. Hier den Abruf nach CIF/Name einbauen "
            "und die Umsatzklasse auf 0..1 abbilden (z. B. <300k=0.2, 300k-1M=0.5, 1-5M=0.8, >5M=1.0)."
        )
