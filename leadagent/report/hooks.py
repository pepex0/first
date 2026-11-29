"""Gesprächsaufhänger: 2–3 Sätze auf Spanisch, persönlich, mit konkretem Mangel, nicht aggressiv."""

from __future__ import annotations

from leadagent.discovery.dedupe import normalize_domain


def _rating_es(r: float) -> str:
    return f"{r:.1f}".replace(".", ",")


def _social_network(url: str | None) -> str:
    d = normalize_domain(url) or ""
    for key, label in (("facebook", "Facebook"), ("instagram", "Instagram"), ("linkedin", "LinkedIn"),
                       ("tiktok", "TikTok"), ("doctoralia", "Doctoralia"), ("linktr", "Linktree")):
        if key in d:
            return label
    return "un directorio"


def conversation_hook(biz: dict, findings: list[dict], industry: dict, website_kind: str,
                      audited: bool = True, offer_es: str = "") -> str:
    name = biz.get("name") or "su negocio"
    noun = industry.get("client_noun", "clientes")
    rating, reviews = biz.get("rating"), biz.get("review_count") or 0

    if rating and rating >= 4.5 and reviews >= 50:
        first = f"He visto que {name} tiene {_rating_es(rating)} estrellas en Google con {reviews} opiniones: se nota que sus {noun} están contentos."
    elif rating and rating >= 4.0 and reviews >= 15:
        first = f"He visto las buenas opiniones que tiene {name} en Google."
    else:
        label = industry.get("label", "negocios").split("/")[0].strip().lower()
        first = f"Me he fijado en {name} al buscar {label} en {biz.get('stadt') or biz.get('city') or 'la zona'}."

    if website_kind == "none":
        second = f"Sin embargo, no he encontrado una web propia, y hoy muchos {noun} comparan en Google antes de llamar."
    elif website_kind in ("social", "directory"):
        second = (f"Sin embargo, como web solo aparece su perfil en {_social_network(biz.get('website'))}, "
                  f"y muchos {noun} buscan una web propia antes de decidirse.")
    elif website_kind == "broken":
        second = "Al intentar entrar en su web vi que no carga, así que quien les busca en Google se queda sin información."
    elif findings:
        second = f"Al revisar su web vi que {findings[0]['hook_es']}."
    elif not audited:
        second = "Trabajamos con negocios como el suyo para que les lleguen más consultas desde Google y el móvil."
    else:
        second = "He revisado su web y tengo un par de ideas sencillas para que les lleguen más consultas."

    if website_kind == "own" and findings:
        third = ("Le he preparado un pequeño informe de una página con tres mejoras concretas, sin compromiso; "
                 "si le parece, se lo llevo y se lo explico en cinco minutos.")
    elif website_kind == "own":
        third = "Si le parece, le cuento en cinco minutos lo que haríamos, sin ningún compromiso."
    else:
        third = ("Si le parece, me paso cinco minutos y le enseño cómo podría ser su web, "
                 "sin ningún compromiso.")
    return " ".join(x for x in [first, second, offer_es, third] if x)
