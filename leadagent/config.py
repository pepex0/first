"""Einstellungen (.env) und fachliche Konfiguration (YAML)."""

from __future__ import annotations

import logging
from functools import cached_property
from pathlib import Path
from typing import Any

import yaml
from pydantic_settings import BaseSettings, SettingsConfigDict

from leadagent.util import norm

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Technische Einstellungen; werden aus Umgebung bzw. ``.env`` gelesen."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    google_places_api_key: str = ""
    pagespeed_api_key: str = ""
    user_agent: str = "WebsMejorablesBot/0.1 (+https://example.com/bot; auditoria de webs publicas)"
    request_interval_seconds: float = 1.0
    request_timeout_seconds: float = 20.0
    audit_concurrency: int = 3
    psi_concurrency: int = 4
    psi_enabled: bool = True
    # api = PageSpeed Insights API, lighthouse = lokales Lighthouse (npm i -g lighthouse),
    # auto = API wenn Key vorhanden, sonst lokales Lighthouse falls installiert
    psi_backend: str = "auto"
    lighthouse_cmd: str = "lighthouse"
    lighthouse_strategies: str = "mobile,desktop"   # "mobile" halbiert die Laufzeit
    chromium_executable_path: str = ""
    data_dir: Path = Path("data")
    config_dir: Path = PROJECT_ROOT / "config"
    log_level: str = "INFO"
    profile: str = ""                      # z. B. sin_web_obsoletas (config/profiles/<name>.yaml)
    cache_dir: Path = Path("data/cache")   # von allen Agenten geteilter Snapshot-Cache
    snapshot_cache_days: int = 30
    einforma_enabled: bool = False
    einforma_api_key: str = ""
    # --- Agent 3: Social Listening ---
    reddit_client_id: str = ""
    reddit_client_secret: str = ""
    reddit_user_agent: str = "script:webs-mejorables-buscadores:0.1 (by /u/CHANGE_ME)"
    x_bearer_token: str = ""
    instagram_access_token: str = ""
    instagram_user_id: str = ""
    instagram_graph_version: str = "v23.0"
    social_llm: str = "off"                       # off | claude (ANTHROPIC_API_KEY oder `ant auth login`)
    social_llm_model: str = "claude-opus-5-5"
    social_llm_effort: str = "low"                # low | medium | high
    social_llm_min_score: float = 30.0            # nur Posts ab diesem Regel-Score an Claude geben

    @property
    def social_dir(self) -> Path:
        return self.data_dir / "social"

    def model_post_init(self, __context: Any) -> None:
        # Compliance: niemals schneller als 1 Request/Sekunde pro Domain.
        if self.request_interval_seconds < 1.0:
            self.request_interval_seconds = 1.0

    @property
    def db_path(self) -> Path:
        return self.data_dir / "leads.db"

    @property
    def snapshots_dir(self) -> Path:
        return self.data_dir / "snapshots"

    @property
    def screenshots_dir(self) -> Path:
        return self.data_dir / "screenshots"

    @property
    def reports_dir(self) -> Path:
        return self.data_dir / "reports"

    @property
    def logs_dir(self) -> Path:
        return self.data_dir / "logs"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.snapshots_dir, self.screenshots_dir, self.reports_dir, self.logs_dir,
                  self.cache_dir / "snapshots"):
            d.mkdir(parents=True, exist_ok=True)


def _load_yaml(path: Path) -> dict:
    with path.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


class AppConfig:
    """Fachliche Konfiguration: Scoring, Branchen, Städte, Mängel-Katalog, Agentur."""

    def __init__(self, config_dir: Path, profile: str = ""):
        self.config_dir = Path(config_dir)
        self.profile = profile
        self.scoring: dict = _load_yaml(self.config_dir / "scoring.yaml")
        if profile:
            self.scoring = deep_merge(self.scoring, _load_yaml(self.config_dir / "profiles" / f"{profile}.yaml"))
        self.industries: dict = _load_yaml(self.config_dir / "industries.yaml")
        self.findings: dict = _load_yaml(self.config_dir / "findings_es.yaml")
        self.cities: dict = _load_yaml(self.config_dir / "cities.yaml")
        self.agency: dict = _load_yaml(self.config_dir / "agency.yaml")
        self.design_systems: dict = _load_yaml(self.config_dir / "design_systems.yaml")
        self.upsells: dict = _load_yaml(self.config_dir / "upsells.yaml")
        social = self.config_dir / "social.yaml"            # Agent 3 (Social Listening)
        self.social: dict = _load_yaml(social) if social.exists() else {}

    # --- Branchen ---------------------------------------------------------
    def industry_key(self, branche: str | None, primary_type: str | None = None,
                     types: list[str] | None = None) -> str:
        b = norm(branche)
        if b:
            for key, ind in self.industries.items():
                if key == "default":
                    continue
                for alias in ind.get("aliases", []):
                    if norm(alias) in b or (len(b) >= 4 and b in norm(alias)):
                        return key
        candidates = [primary_type] + list(types or [])
        for t in candidates:
            if not t:
                continue
            for key, ind in self.industries.items():
                if t in ind.get("places_types", []):
                    return key
        return "default"

    def industry(self, branche: str | None, primary_type: str | None = None,
                 types: list[str] | None = None) -> dict:
        key = self.industry_key(branche, primary_type, types)
        return {"key": key, **self.industries[key]}

    # --- Städte -----------------------------------------------------------
    @cached_property
    def _cities_norm(self) -> dict[str, dict]:
        return {norm(k): v for k, v in self.cities.items()}

    def city(self, name: str | None) -> dict | None:
        return self._cities_norm.get(norm(name)) if name else None

    def districts(self, name: str) -> list[str]:
        c = self.city(name)
        return list(c.get("districts", [])) if c else []

    # --- Mängel -----------------------------------------------------------
    def finding(self, finding_id: str) -> dict:
        if finding_id not in self.findings:
            raise KeyError(f"Mangel '{finding_id}' fehlt in findings_es.yaml")
        return self.findings[finding_id]


def setup_logging(settings: Settings) -> None:
    settings.ensure_dirs()
    level = getattr(logging, settings.log_level.upper(), logging.INFO)
    fmt = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
    root = logging.getLogger()
    root.setLevel(level)
    for h in list(root.handlers):
        root.removeHandler(h)
    console = logging.StreamHandler()
    console.setFormatter(logging.Formatter(fmt, "%H:%M:%S"))
    root.addHandler(console)
    fileh = logging.FileHandler(settings.logs_dir / "leadagent.log", encoding="utf-8")
    fileh.setFormatter(logging.Formatter(fmt))
    root.addHandler(fileh)
    for noisy in ("httpx", "httpcore", "asyncio"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
