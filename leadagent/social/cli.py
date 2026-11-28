"""Befehle von Agent 3: python -m leadagent social <befehl>."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import typer

from leadagent.config import AppConfig, Settings, setup_logging
from leadagent.db import now_iso

social_app = typer.Typer(no_args_is_help=True, help="Agent 3 'Buscadores': Leute auf Reddit, X und Instagram, "
                                                     "die öffentlich nach unseren Leistungen fragen.")
ALL_SOURCES = "reddit,x,instagram,bluesky"


def _ctx():
    from leadagent.social.pipeline import social_db

    settings = Settings()
    setup_logging(settings)
    cfg = AppConfig(settings.config_dir, settings.profile)
    if not cfg.social:
        raise typer.BadParameter("config/social.yaml fehlt")
    return settings, cfg, social_db(settings)


def _sources(value: str) -> list[str]:
    return [s.strip().lower() for s in value.split(",") if s.strip()]


@social_app.command()
def scan(
    source: str = typer.Option(ALL_SOURCES, "--source", help="reddit,x,instagram,bluesky (Komma-getrennt)"),
    days: int = typer.Option(7, "--days", min=1, max=30, help="nur Posts der letzten N Tage"),
    hours: Optional[float] = typer.Option(None, "--hours", help="statt --days: nur Posts der letzten N Stunden"),
):
    """Neue Posts über die offiziellen APIs holen (bekannte und gesperrte werden übersprungen)."""
    from leadagent.social.pipeline import scan as do_scan

    settings, cfg, db = _ctx()
    for name, res in do_scan(db, cfg, settings, _sources(source), hours / 24 if hours else days).items():
        typer.echo(f"{name:10} {res}")


@social_app.command("import")
def import_posts(path: Path = typer.Argument(..., exists=True, help="CSV oder JSON mit url;text[;platform;author;…]")):
    """Von Hand gefundene Posts (Facebook-Gruppen, Foren, LinkedIn …) übernehmen."""
    from leadagent.social.pipeline import store_posts
    from leadagent.social.sources import load_import

    _, _, db = _ctx()
    typer.echo(f"Import: {store_posts(db, load_import(path))}")


@social_app.command()
def score(
    rescore: bool = typer.Option(False, "--rescore", help="Auch schon eingestufte Posts neu bewerten"),
    llm: Optional[bool] = typer.Option(None, "--llm/--no-llm", help="Claude-Prüfung an/aus (Standard: SOCIAL_LLM)"),
):
    """Posts einstufen: Leistung, Kaufabsicht, Spanien, Budget -> Score, Segment, Upsell-Pfad, Antwortentwurf."""
    from leadagent.social.pipeline import run_scoring

    settings, cfg, db = _ctx()
    typer.echo(f"Scoring: {run_scoring(db, cfg, settings, rescore, llm)}")


@social_app.command()
def report(
    all_posts: bool = typer.Option(False, "--all", help="CSV auch mit aussortierten Posts"),
    hours: Optional[float] = typer.Option(None, "--hours", help="nur Posts der letzten N Stunden (z. B. 72)"),
):
    """social_leads.csv und social_dashboard.html erzeugen."""
    from leadagent.social.pipeline import run_report

    settings, cfg, db = _ctx()
    res = run_report(db, cfg, settings, all_posts, hours)
    typer.echo(f"Leads: {res['leads']}\nCSV:       {res['csv']}\nDashboard: {res['dashboard']}")


@social_app.command()
def run(
    source: str = typer.Option(ALL_SOURCES, "--source"),
    days: int = typer.Option(7, "--days", min=1, max=30),
    hours: Optional[float] = typer.Option(None, "--hours", help="statt --days: nur die letzten N Stunden (z. B. 72)"),
    llm: Optional[bool] = typer.Option(None, "--llm/--no-llm"),
):
    """scan -> score -> report. Ideal täglich (Instagram liefert nur die letzten 24 h)."""
    from leadagent.social.pipeline import run_report, run_scoring
    from leadagent.social.pipeline import scan as do_scan

    settings, cfg, db = _ctx()
    purged = db.purge(int(cfg.social.get("retention_days", 30)))
    span = hours / 24 if hours else days
    typer.echo(f"1/3 Scan:    {do_scan(db, cfg, settings, _sources(source), span)}" + (f" (gelöscht: {purged} alte Posts)" if purged else ""))
    typer.echo(f"2/3 Scoring: {run_scoring(db, cfg, settings, False, llm)}")
    res = run_report(db, cfg, settings, hours=hours or days * 24)
    typer.echo(f"3/3 Report:  {res['leads']} Leads · {res['dashboard']} · {res['csv']}")


@social_app.command()
def top(
    n: int = typer.Option(10, "--n", min=1, max=100),
    hours: Optional[float] = typer.Option(None, "--hours", help="nur Posts der letzten N Stunden"),
):
    """Die besten offenen Leads mit Antwortentwurf in der Konsole."""
    from leadagent.social.pipeline import since_clause

    _, _, db = _ctx()
    age, params = since_clause(hours)
    rows = db.query("segment IN ('CALIENTE','TIBIO') AND contact_status='new'" + age, params,
                    order="CASE segment WHEN 'CALIENTE' THEN 0 ELSE 1 END, score DESC")[:n]
    for p in rows:
        path = " → ".join(s["name"] for s in p.get("upsell_path") or [])
        typer.echo(f"#{p['id']} [{p['segment']} {p['score']:.0f}] {p['platform']} {p.get('community') or ''} {p['url']}")
        typer.echo(f"   {(p.get('title') or p.get('text') or '')[:140]}")
        typer.echo(f"   Pfad: {path}  ({p.get('value_min') or 0:.0f}–{p.get('value_max') or 0:.0f} €/Monat)")
        typer.echo(f"   Antwort: {(p.get('reply_es') or '').replace(chr(10), ' ')[:220]}\n")
    typer.echo(f"{len(rows)} offene Leads.")


@social_app.command()
def mark(
    post_id: int = typer.Argument(..., help="ID aus Dashboard/CSV"),
    status: Optional[str] = typer.Option(None, "--status", help="replied | dm | talking | won | lost | ignored"),
    note: Optional[str] = typer.Option(None, "--note"),
    opt_out: bool = typer.Option(False, "--opt-out", help="Person will keinen Kontakt: sperren und Posts löschen"),
):
    """Kontaktstatus setzen oder Opt-out (Autor:in wird gesperrt, ihre Posts gelöscht)."""
    from leadagent.social.store import CONTACT_STATUSES

    _, _, db = _ctx()
    post = db.get(post_id)
    if not post:
        raise typer.BadParameter(f"Post #{post_id} nicht gefunden")
    if opt_out:
        db.opt_out(post_id)
        typer.echo(f"#{post_id}: gesperrt, alle Posts dieser Person gelöscht.")
        return
    fields: dict = {}
    if status:
        if status not in CONTACT_STATUSES:
            raise typer.BadParameter("Erlaubt: " + ", ".join(CONTACT_STATUSES))
        if status == "dm" and not (post.get("signals") or {}).get("dm_invite"):
            typer.secho("Hinweis: Die Person hat nicht ausdrücklich um eine Nachricht gebeten. Werbliche DMs ohne "
                        "Einwilligung verstoßen gegen LSSI Art. 21 und die Plattformregeln – siehe COMPLIANCE.md.",
                        fg=typer.colors.YELLOW)
        fields.update(contact_status=status, contacted_at=now_iso())
    if note:
        fields["notes"] = note
    db.update_post(post_id, fields)
    typer.echo(f"#{post_id}: {fields}")


@social_app.command()
def purge(older_than_days: Optional[int] = typer.Option(None, "--older-than-days")):
    """Posts ohne laufenden Kontakt löschen (Standard: retention_days aus social.yaml)."""
    _, cfg, db = _ctx()
    days = older_than_days or int(cfg.social.get("retention_days", 30))
    typer.echo(f"{db.purge(days)} Posts gelöscht (älter als {days} Tage, ohne laufenden Kontakt).")


@social_app.command()
def status():
    """Überblick: Posts pro Plattform, Segment und Kontaktstatus."""
    _, _, db = _ctx()
    rows = db.query()

    def count(key):
        out: dict = {}
        for r in rows:
            out[r.get(key) or "-"] = out.get(r.get(key) or "-", 0) + 1
        return out
    typer.echo(f"Posts gesamt: {len(rows)}")
    typer.echo(f"Plattform: {count('platform')}")
    typer.echo(f"Segment:   {count('segment')}")
    typer.echo(f"Kontakt:   {count('contact_status')}")


@social_app.command("x-links")
def x_links(hours: float = typer.Option(72, "--hours", help="Zeitraum der Suche in Stunden")):
    """Kostenlos für X: Seite mit fertigen Suchlinks (Spanisch, neueste zuerst) + Import-Vorlage."""
    from leadagent.social.xlinks import write_links_page

    settings, cfg, _ = _ctx()
    queries = cfg.social.get("sources", {}).get("x", {}).get("manual_queries") or []
    page, template = write_links_page(queries, hours, settings.social_dir / "reports")
    typer.echo(f"Suchlinks:      {page}\nImport-Vorlage: {template}\n"
               f"Danach: python -m leadagent social import {template}")


@social_app.command()
def demo():
    """Probelauf ohne API-Keys mit Beispiel-Posts (Daten in data/demo/social/)."""
    from leadagent.social.demo import run_demo

    res = run_demo()
    typer.echo(f"Demo: {res['stats']}\nDashboard: {res['dashboard']}\nCSV:       {res['csv']}")
