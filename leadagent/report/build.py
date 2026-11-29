"""Report-Stufe: leads.csv, dashboard.html und Mini-Audits (HTML + PDF) für A/B-Leads."""

from __future__ import annotations

import asyncio
import base64
import csv
import json
import logging
import os
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from leadagent.config import AppConfig, Settings
from leadagent.db import DB, search_filter
from leadagent.scoring.weakness import top_findings
from leadagent.util import slugify

log = logging.getLogger(__name__)

TEMPLATES = Path(__file__).parent / "templates"
CATEGORY_ES = {"conversion": "Captación de clientes", "seo": "Google / SEO", "legal": "Legal (LSSI/RGPD)",
               "tech": "Técnico", "trust": "Confianza", "mobile": "Móvil"}
CSV_COLUMNS = [
    "id", "segment", "opportunity", "can_pay", "weakness", "name", "branche", "stadt", "address", "phone",
    "website", "website_kind", "rating", "review_count", "locations_count",
    "all_phones", "whatsapp", "email_solo_con_consentimiento", "email_consent", "contact_page_url", "booking_url",
    "facebook", "instagram", "linkedin", "maps_url",
    "top_findings", "upsell_tags",
    "hook_es", "contact_channel", "opt_out", "likely_sole_trader", "legal_basis_note", "audit_html", "audit_pdf",
    "segment_reason", "place_id",
]


def _env() -> Environment:
    return Environment(loader=FileSystemLoader(TEMPLATES), autoescape=select_autoescape(["html", "j2"]))


def _data_uri(path: str | None) -> str | None:
    if not path or not Path(path).exists():
        return None
    mime = "image/jpeg" if path.lower().endswith((".jpg", ".jpeg")) else "image/png"
    return f"data:{mime};base64,{base64.b64encode(Path(path).read_bytes()).decode()}"


def _rel(target: str | Path | None, start: Path) -> str | None:
    if not target:
        return None
    return Path(os.path.relpath(Path(target).resolve(), start.resolve())).as_posix()


def _strengths(biz: dict) -> str:
    r, n = biz.get("rating"), biz.get("review_count") or 0
    if r and r >= 4.3 and n >= 30:
        return f"sus {str(round(r, 1)).replace('.', ',')} estrellas con {n} opiniones en Google hablan muy bien de su trabajo"
    return ""


def render_mini_audit(biz: dict, cfg: AppConfig, out_dir: Path) -> Path:
    findings = biz.get("findings") or []
    industry = cfg.industry(biz.get("branche"), biz.get("primary_type"), biz.get("types"))
    snap_psi = ((biz.get("_snapshot") or {}).get("psi") or {}).get("mobile") or {}
    agency = cfg.agency
    html = _env().get_template("mini_audit.html.j2").render(
        biz=biz,
        domain=biz.get("domain") or biz.get("website") or "",
        date=date.today().strftime("%d/%m/%Y"),
        top=top_findings(findings, 3),
        n_findings=len(findings),
        n_legal=sum(1 for f in findings if f["category"] == "legal"),
        psi_mobile=snap_psi.get("performance"),
        strengths=_strengths(biz),
        client_noun=industry.get("client_noun", "clientes"),
        categories=CATEGORY_ES,
        shot_desktop=_data_uri(biz.get("screenshot_desktop")),
        shot_mobile=_data_uri(biz.get("screenshot_mobile")),
        proposal=" ".join(str(agency.get("proposal_es", "")).split()),
        agency=agency,
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{biz['id']}-{slugify(biz.get('name') or 'lead', 50)}.html"
    path.write_text(html, encoding="utf-8")
    return path


async def html_to_pdf(html_paths: list[Path], executable_path: str = "") -> list[Path]:
    """Druckt die Mini-Audits mit Chromium als A4-PDF."""
    from playwright.async_api import async_playwright

    out = []
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=executable_path or None)
        page = await browser.new_page()
        for p in html_paths:
            await page.goto(p.resolve().as_uri())
            pdf = p.with_suffix(".pdf")
            await page.pdf(path=str(pdf), format="A4", print_background=True,
                           margin={"top": "0", "bottom": "0", "left": "0", "right": "0"})
            out.append(pdf)
        await browser.close()
    return out


async def dossier_pdf(html_path: Path, executable_path: str = "") -> Path:
    """Dossier als A4-PDF (helles Druck-Layout, jeder Lead auf neuer Seite)."""
    from playwright.async_api import async_playwright

    pdf = html_path.with_suffix(".pdf")
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(executable_path=executable_path or None)
        page = await browser.new_page()
        await page.emulate_media(media="print", color_scheme="light")
        await page.goto(html_path.resolve().as_uri(), wait_until="load", timeout=60000)
        await page.pdf(path=str(pdf), format="A4", print_background=True, prefer_css_page_size=True)
        await browser.close()
    return pdf


def write_csv(rows: list[dict], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # Semikolon + BOM: öffnet sich in spanischem/deutschem Excel direkt korrekt.
    with path.open("w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=CSV_COLUMNS, delimiter=";", extrasaction="ignore")
        w.writeheader()
        for b in rows:
            w.writerow({
                **b,
                "top_findings": " | ".join(f["title_es"] for f in top_findings(b.get("findings") or [], 3)),
                "upsell_tags": ", ".join(b.get("upsell_tags") or []),
                "all_phones": ", ".join(b.get("contact_phones") or []),
                "whatsapp": b.get("contact_whatsapp") or "",
                "email_solo_con_consentimiento": ", ".join(b.get("contact_emails") or []),
                "facebook": (b.get("social_links") or {}).get("facebook", ""),
                "instagram": (b.get("social_links") or {}).get("instagram", ""),
                "linkedin": (b.get("social_links") or {}).get("linkedin", ""),
                "audit_html": b.get("report_path") or "",
                "audit_pdf": (str(Path(b["report_path"]).with_suffix(".pdf"))
                              if b.get("report_path") and Path(b["report_path"]).with_suffix(".pdf").exists() else ""),
            })


def write_dashboard(rows: list[dict], path: Path) -> None:
    base = path.parent
    leads = []
    for b in rows:
        shot = b.get("screenshot_desktop")
        report = b.get("report_path")
        pdf = Path(report).with_suffix(".pdf") if report else None
        leads.append({
            "id": b["id"], "name": b.get("name"), "segment": b.get("segment"), "segment_reason": b.get("segment_reason"),
            "opportunity": b.get("opportunity"), "can_pay": b.get("can_pay"), "weakness": b.get("weakness"),
            "branche": b.get("branche"), "stadt": b.get("stadt"), "address": b.get("address"),
            "phone": b.get("phone"), "website": b.get("website"), "domain": b.get("domain"),
            "website_kind": b.get("website_kind"), "rating": b.get("rating"), "review_count": b.get("review_count"),
            "likely_sole_trader": b.get("likely_sole_trader"),
            "upsell_tags": b.get("upsell_tags") or [], "hook_es": b.get("hook_es"),
            "phones": b.get("contact_phones") or [], "whatsapp": b.get("contact_whatsapp"),
            "emails": b.get("contact_emails") or [], "email_consent": b.get("email_consent"),
            "contact_page": b.get("contact_page_url"), "booking_url": b.get("booking_url"),
            "social": b.get("social_links") or {}, "maps_url": b.get("maps_url"),
            "findings": [{"title_es": f["title_es"], "id": f["id"]} for f in (b.get("findings") or [])],
            "thumb": _rel(shot, base), "screenshot_full": _rel(shot, base),
            "report_html": _rel(report, base), "report_pdf": _rel(pdf, base) if pdf and pdf.exists() else None,
        })
    from datetime import datetime

    html = _env().get_template("dashboard.html.j2").render(
        generated=datetime.now().strftime("%d.%m.%Y %H:%M"), total=len(leads),
        # "</" escapen, damit Firmennamen das <script>-Tag nicht beenden können
        leads_json=json.dumps(leads, ensure_ascii=False).replace("</", "<\\/"),
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def run_report(db: DB, cfg: AppConfig, settings: Settings, segments: list[str] | None = None,
               branche: str | None = None, stadt: str | None = None, pdf: bool = True) -> dict:
    from leadagent.scoring.pipeline import load_snapshot

    where, params = search_filter(branche, stadt)
    scored = db.query(where + " AND score_status='done'", params, order="opportunity DESC")
    segments = [s.upper() for s in (segments or [])]
    lead_segs = cfg.scoring.get("lead_segments", ["A", "B"])
    audit_segments = [s for s in (segments or lead_segs) if s in lead_segs]

    html_paths = []
    audits_dir = settings.reports_dir / "audits"
    for b in scored:
        if b["segment"] in audit_segments and b.get("findings"):
            b["_snapshot"] = load_snapshot(b.get("snapshot_path"))
            path = render_mini_audit(b, cfg, audits_dir)
            db.update_business(b["id"], {"report_path": str(path)})
            b["report_path"] = str(path)
            html_paths.append(path)

    pdf_count = 0
    if pdf and html_paths:
        try:
            pdf_count = len(asyncio.run(html_to_pdf(html_paths, settings.chromium_executable_path)))
        except Exception as e:  # PDF ist nice-to-have; HTML reicht zum Ausdrucken
            log.warning("PDF-Erzeugung fehlgeschlagen (%s). HTML-Audits sind vorhanden.", e)

    csv_rows = [b for b in scored if not segments or b["segment"] in segments]
    csv_path = settings.data_dir / "leads.csv"
    write_csv(csv_rows, csv_path)
    dash_path = settings.reports_dir / "dashboard.html"
    write_dashboard(scored, dash_path)
    log.info("Report: %s Leads in CSV, %s Mini-Audits (%s PDF), Dashboard: %s",
             len(csv_rows), len(html_paths), pdf_count, dash_path)
    return {"csv": str(csv_path), "dashboard": str(dash_path), "audits": len(html_paths), "pdfs": pdf_count}
