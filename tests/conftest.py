from pathlib import Path

import pytest

from leadagent.config import PROJECT_ROOT, AppConfig

DEMO_SITES = PROJECT_ROOT / "leadagent" / "demo" / "sites"


@pytest.fixture(scope="session")
def cfg() -> AppConfig:
    return AppConfig(PROJECT_ROOT / "config")


@pytest.fixture
def site_html():
    def load(site: str, page: str = "index.html") -> str:
        return (DEMO_SITES / site / page).read_text(encoding="utf-8")
    return load


def make_finding(fid: str, weight: float, category: str = "tech", sales_value: int = 1, upsell=None) -> dict:
    return {"id": fid, "weight": weight, "category": category, "sales_value": sales_value,
            "upsell": upsell, "screenshot": "desktop", "evidence": "", "title_es": fid,
            "explain_es": "", "cost_es": "", "hook_es": f"hook {fid}"}
