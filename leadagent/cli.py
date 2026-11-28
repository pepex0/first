"""CLI: python -m leadagent <befehl>."""

from __future__ import annotations

import asyncio
import logging
from typing import Optional

import typer

from leadagent.config import AppConfig, Settings, setup_logging
from leadagent.db import DB, now_iso, search_filter

app = typer.Typer(add_completion=False, no_args_is_help=True,
                  help="Lead-Agent 'Webs Mejorables' – spanische KMU mit Budget, aber schwacher Website.")
log = logging.getLogger("leadagent")


def _fail(msg: str) -> None:
    typer.secho(f"Fehler: {msg}", fg=typer.colors.RED, err=True)
    raise typer.Exit(1)


def _ctx() -> tuple[Settings, AppConfig, DB]:
    settings = Settings()
    setup_logging(settings)
    return settings, AppConfig(settings.config_dir, settings.profile), DB(settings.db_path)


def _psi_backend(settings: Settings):
    import shutil

    from leadagent.audit.pagespeed import LighthouseLocal, PageSpeedClient

    if not settings.psi_enabled:
        return None
    mode = settings.psi_backend.lower()
    if mode == "api" or (mode == "auto" and settings.pagespeed_api_key):
        return PageSpeedClient(settings.pagespeed_api_key, settings.psi_concurrency)
    if mode in ("lighthouse", "auto") and shutil.which(settings.lighthouse_cmd.split()[0]):
        log.info("Performance-Messung mit lokalem Lighthouse (%s).", settings.lighthouse_cmd)
        return LighthouseLocal(settings.lighthouse_cmd, settings.chromium_executable_path,
                               strategies=tuple(s.strip() for s in settings.lighthouse_strategies.split(",")))
    log.warning("Weder PAGESPEED_API_KEY noch lokales Lighthouse – Performance-Checks entfallen.")
    return None


def do_discover(settings, cfg, db, branche, stadt, limit, backend=None, source="google",
                radius_km=None, only_with_website=False) -> dict:
    from leadagent.discovery.places import PlacesClient, PlacesError, discover

    if source == "osm":
        from leadagent.discovery.osm import OSMClient, OSMError, discover_osm
        try:
            return discover_osm(db, cfg, OSMClient(settings.user_agent), branche, stadt, limit,
                                radius_km, only_with_website)
        except OSMError as e:
            _fail(str(e))
    try:
        backend = backend or PlacesClient(settings.google_places_api_key, settings.request_timeout_seconds)
        return discover(db, cfg, backend, branche, stadt, limit)
    except PlacesError as e:
        _fail(str(e))


def do_audit(settings, cfg, db, branche=None, stadt=None, force=False, limit=None, psi=None, use_psi=True,
             segments=None) -> dict:
    from leadagent.audit.runner import AuditRunner

    if psi is None and use_psi:
        psi = _psi_backend(settings)
    runner = AuditRunner(db, cfg, settings, psi)

    async def go():
        try:
            return await runner.run(branche, stadt, force, limit, segments)
        finally:
            if psi is not None and hasattr(psi, "aclose"):
                await psi.aclose()

    return asyncio.run(go())


@app.command()
def discover(
    branche: str = typer.Option(..., "--branche", help='z. B. "clínica dental"'),
    stadt: str = typer.Option(..., "--stadt", help='z. B. "Valencia"'),
    limit: int = typer.Option(50, "--limit", min=1, max=500),
    source: str = typer.Option("google", "--source", help="google (Places API) | osm (OpenStreetMap, ohne Key)"),
    radius_km: Optional[float] = typer.Option(None, "--radius-km", help="nur osm: Umkreis statt Stadtgrenze"),
    only_with_website: bool = typer.Option(False, "--only-with-website", help="nur osm: nur Einträge mit Website"),
):
    """Firmen finden: Google Places API oder OpenStreetMap (resume-fähig, mit Dedupe)."""
    settings, cfg, db = _ctx()
    stats = do_discover(settings, cfg, db, branche, stadt, limit, source=source, radius_km=radius_km,
                        only_with_website=only_with_website)
    typer.echo(f"Discovery: {stats}")


@app.command()
def audit(
    branche: Optional[str] = typer.Option(None, "--branche"),
    stadt: Optional[str] = typer.Option(None, "--stadt"),
    force: bool = typer.Option(False, "--force", help="Auch bereits auditierte Websites neu prüfen"),
    limit: Optional[int] = typer.Option(None, "--limit"),
    no_psi: bool = typer.Option(False, "--no-psi", help="PageSpeed Insights überspringen"),
    segment: Optional[str] = typer.Option(None, "--segment", help="nur Leads dieser Segmente (z. B. A,B) – mit --force zum Nachprüfen"),
):
    """Websites auditieren: Playwright (Screenshots, DOM, Cookies), Unterseiten, PageSpeed."""
    settings, cfg, db = _ctx()
    segs = [s.strip().upper() for s in segment.split(",")] if segment else None
    stats = do_audit(settings, cfg, db, branche, stadt, force, limit, use_psi=not no_psi, segments=segs)
    typer.echo(f"Audit: {stats}")


@app.command()
def score(
    branche: Optional[str] = typer.Option(None, "--branche"),
    stadt: Optional[str] = typer.Option(None, "--stadt"),
):
    """Can Pay, Weakness, Opportunity, Segment, Upsell-Tags und Gesprächsaufhänger berechnen."""
    from leadagent.scoring.pipeline import run_scoring

    settings, cfg, db = _ctx()
    typer.echo(f"Scoring: {run_scoring(db, cfg, settings, branche, stadt)}")


@app.command()
def report(
    segment: Optional[str] = typer.Option(None, "--segment", help="z. B. A oder A,B oder SIN_WEB"),
    branche: Optional[str] = typer.Option(None, "--branche"),
    stadt: Optional[str] = typer.Option(None, "--stadt"),
    no_pdf: bool = typer.Option(False, "--no-pdf", help="Nur HTML-Mini-Audits, kein PDF"),
):
    """leads.csv, dashboard.html und Mini-Audits (HTML/PDF) für A/B-Leads erzeugen."""
    from leadagent.report.build import run_report

    settings, cfg, db = _ctx()
    segs = [s.strip() for s in segment.split(",")] if segment else None
    res = run_report(db, cfg, settings, segs, branche, stadt, pdf=not no_pdf)
    typer.echo(f"CSV:       {res['csv']}\nDashboard: {res['dashboard']}\nMini-Audits: {res['audits']} (PDF: {res['pdfs']})")


@app.command("run-all")
def run_all(
    branche: str = typer.Option(..., "--branche"),
    stadt: str = typer.Option(..., "--stadt"),
    limit: int = typer.Option(50, "--limit", min=1, max=500),
    no_psi: bool = typer.Option(False, "--no-psi"),
    no_pdf: bool = typer.Option(False, "--no-pdf"),
    source: str = typer.Option("google", "--source", help="google (Places API) | osm (OpenStreetMap, ohne Key)"),
    radius_km: Optional[float] = typer.Option(None, "--radius-km", help="nur osm: Umkreis statt Stadtgrenze"),
    only_with_website: bool = typer.Option(False, "--only-with-website", help="nur osm: nur Einträge mit Website"),
):
    """discover -> audit -> score -> report für eine Branche + Stadt."""
    from leadagent.report.build import run_report
    from leadagent.scoring.pipeline import run_scoring

    settings, cfg, db = _ctx()
    typer.echo(f"1/4 Discovery: {do_discover(settings, cfg, db, branche, stadt, limit, source=source, radius_km=radius_km, only_with_website=only_with_website)}")
    typer.echo(f"2/4 Audit:     {do_audit(settings, cfg, db, branche, stadt, use_psi=not no_psi)}")
    typer.echo(f"3/4 Scoring:   {run_scoring(db, cfg, settings, branche, stadt)}")
    res = run_report(db, cfg, settings, None, branche, stadt, pdf=not no_pdf)
    typer.echo(f"4/4 Report:    {res['dashboard']} · {res['csv']} · {res['audits']} Mini-Audits")


@app.command()
def status(
    branche: Optional[str] = typer.Option(None, "--branche"),
    stadt: Optional[str] = typer.Option(None, "--stadt"),
):
    """Überblick: Stand der Pipeline und Segmente."""
    _, _, db = _ctx()
    where, params = search_filter(branche, stadt, include_opt_out=True)
    rows = db.query(where, params)
    def count(key):
        out: dict = {}
        for r in rows:
            out[r.get(key) or "-"] = out.get(r.get(key) or "-", 0) + 1
        return out
    typer.echo(f"Firmen gesamt: {len(rows)}  (Opt-out: {sum(1 for r in rows if r['opt_out'])})")
    typer.echo(f"Website:  {count('website_kind')}")
    typer.echo(f"Audit:    {count('audit_status')}")
    typer.echo(f"Score:    {count('score_status')}")
    typer.echo(f"Segmente: {count('segment')}")


@app.command()
def mark(
    lead_id: int = typer.Argument(..., help="Lead-ID (siehe Dashboard/CSV)"),
    channel: Optional[str] = typer.Option(None, "--channel", help="phone | visit | post | linkedin | email*"),
    email_consent: bool = typer.Option(False, "--email-consent",
                                       help="Firma hat E-Mail-Kontakt ausdrücklich erlaubt (z. B. am Telefon)"),
    opt_out: bool = typer.Option(False, "--opt-out", help="Firma will keinen Kontakt – dauerhaft ausschließen"),
    note: Optional[str] = typer.Option(None, "--note"),
):
    """Kontaktkanal, Notiz oder Opt-out für einen Lead setzen."""
    _, _, db = _ctx()
    biz = db.get(lead_id)
    if not biz:
        raise typer.BadParameter(f"Lead #{lead_id} nicht gefunden")
    fields: dict = {}
    if email_consent:
        fields.update(email_consent=1, email_consent_at=now_iso())
    if channel:
        allowed = ("phone", "visit", "post", "linkedin")
        if channel == "email" and not (email_consent or biz.get("email_consent")):
            raise typer.BadParameter("E-Mail nur mit Einwilligung (LSSI Art. 21): erst --email-consent setzen, "
                                     "z. B. nachdem die Firma am Telefon zugestimmt hat.")
        if channel not in allowed + ("email",):
            raise typer.BadParameter("Erlaubt: phone, visit, post, linkedin, email (nur mit Einwilligung)")
        fields["contact_channel"] = channel
    if opt_out:
        fields.update(opt_out=1, opt_out_at=now_iso())
    if note:
        fields["notes"] = note
    db.update_business(lead_id, fields)
    typer.echo(f"#{lead_id} {biz['name']}: {fields}")


@app.command()
def refresh(older_than_days: int = typer.Option(30, "--older-than-days")):
    """Places-Daten aktualisieren, die älter als N Tage sind (Google-Caching-Regeln)."""
    from leadagent.discovery.places import PlacesClient, PlacesError, refresh_places

    settings, cfg, db = _ctx()
    try:
        n = refresh_places(db, PlacesClient(settings.google_places_api_key), older_than_days)
    except PlacesError as e:
        _fail(str(e))
    typer.echo(f"{n} Leads aktualisiert.")


@app.command()
def demo(no_pdf: bool = typer.Option(False, "--no-pdf")):
    """Probelauf ohne API-Keys: Fixture-Firmen + lokale Beispiel-Websites (Daten in data/demo/)."""
    from leadagent.demo.run import run_demo

    res = run_demo(pdf=not no_pdf)
    typer.echo(f"Demo fertig. Dashboard: {res['dashboard']}")


@app.command()
def top(
    n: int = typer.Option(10, "--n", min=1, max=200),
    branche: Optional[str] = typer.Option(None, "--branche"),
    stadt: Optional[str] = typer.Option(None, "--stadt"),
):
    """Die besten N Leads (erst A, dann B, nach Opportunity) als Anrufliste: data/top<N>.csv."""
    from leadagent.report.build import write_csv
    from leadagent.scoring.weakness import top_findings

    settings, _, db = _ctx()
    where, params = search_filter(branche, stadt)
    settings_, cfg_ = settings, AppConfig(settings.config_dir, settings.profile)
    segs = cfg_.scoring.get("lead_segments", ["A", "B"])
    order = "CASE segment " + " ".join(f"WHEN '{s}' THEN {i}" for i, s in enumerate(segs)) + " ELSE 9 END, opportunity DESC"
    rows = db.query(where + f" AND segment IN ({','.join('?' * len(segs))}) AND score_status='done'",
                    list(params) + segs, order=order)[:n]
    path = settings.data_dir / f"top{n}.csv"
    write_csv(rows, path)
    for i, b in enumerate(rows, 1):
        fs = " | ".join(f["title_es"] for f in top_findings(b.get("findings") or [], 3))
        typer.echo(f"{i:2}. [{b['segment']}] {b['name']} – {b.get('domain')} – {', '.join(b.get('contact_phones') or [])}\n    {fs}")
    typer.echo(f"\n{len(rows)} Leads -> {path}")


@app.command()
def dossier(
    n: int = typer.Option(10, "--n", min=1, max=50),
    no_visit: bool = typer.Option(False, "--no-visit", help="Altes Design nicht neu auslesen"),
):
    """Lead-Dossier der Top N: hat/fehlt, altes vs. neues Design-System, Argumente, Gerüst, Upsell M2–3."""
    import asyncio as _asyncio

    from leadagent.report.dossier import build_dossier_entry, collect_old_designs, render_dossier, write_dossier_json

    settings, cfg, db = _ctx()
    segs = cfg.scoring.get("lead_segments", ["A", "B"])
    order = "CASE segment " + " ".join(f"WHEN '{s}' THEN {i}" for i, s in enumerate(segs)) + " ELSE 9 END, opportunity DESC"
    rows = db.query(f"opt_out=0 AND segment IN ({','.join('?' * len(segs))}) AND score_status='done'", segs,
                    order=order)[:n]
    import json as _json

    cache_path = settings.reports_dir / "design_cache.json"
    try:
        cache = {int(k): v for k, v in _json.loads(cache_path.read_text(encoding="utf-8")).items()}
    except (OSError, ValueError):
        cache = {}
    todo = [b for b in rows if b["id"] not in cache]
    if todo and not no_visit:
        cache.update(_asyncio.run(collect_old_designs(todo, settings)))
        cache_path.write_text(_json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    olds = cache
    entries = [build_dossier_entry(b, cfg, olds.get(b["id"])) for b in rows]
    write_dossier_json(entries, settings.reports_dir / "dossier.json")
    path = render_dossier(entries, cfg, settings.reports_dir / "dossier.html")
    typer.echo(f"Dossier: {path} ({len(entries)} Leads)")


@app.command("verify-web")
def verify_web():
    """Firmen "ohne Website": naheliegende Domains prüfen, ob es doch eine Website gibt."""
    import asyncio as _asyncio

    from leadagent.discovery.verify import verify_no_website

    settings, _, db = _ctx()
    stats = _asyncio.run(verify_no_website(db, settings.user_agent, settings.request_interval_seconds))
    typer.echo(f"Geprüft: {stats['checked']}, doch mit Website: {stats['found']}")


@app.command("import-from")
def import_from(
    source_db: str = typer.Argument(..., help="Pfad zur anderen leads.db (z. B. data/agent2/leads.db)"),
    only_own_website: bool = typer.Option(True, "--only-own-website/--all"),
):
    """Firmen aus der Datenbank eines anderen Agenten übernehmen (eine Firmensuche für beide Agenten)."""
    from leadagent.discovery.places import upsert_with_dedupe

    settings, cfg, db = _ctx()
    src = DB(source_db)
    where = "opt_out=0" + (" AND website_kind='own'" if only_own_website else "")
    keep = {"place_id", "place_ids", "name", "address", "city", "postal_code", "phone", "phone_e164", "website",
            "domain", "website_kind", "rating", "review_count", "primary_type", "types", "opening_hours",
            "business_status", "maps_url", "likely_sole_trader", "places_fetched_at", "source", "source_email"}
    legal_note = " ".join(str(cfg.agency.get("legal_basis_note", "")).split())
    stats: dict = {}
    for b in src.query(where):
        rec = {k: v for k, v in b.items() if k in keep}
        _, status = upsert_with_dedupe(db, rec, b.get("branche"), b.get("stadt"), legal_note)
        stats[status] = stats.get(status, 0) + 1
    typer.echo(f"Import: {stats}")
