"""End-to-end: Demo-Lauf mit lokalen Websites und echtem Headless-Chromium."""

import pytest

from leadagent.db import DB


def _chromium_ok() -> bool:
    import os
    from playwright.sync_api import sync_playwright
    try:
        with sync_playwright() as p:
            p.chromium.launch(executable_path=os.environ.get("CHROMIUM_EXECUTABLE_PATH") or None).close()
        return True
    except Exception:
        return False


@pytest.mark.browser
@pytest.mark.skipif(not _chromium_ok(), reason="Kein Chromium verfügbar (playwright install chromium)")
def test_demo_end_to_end(tmp_path):
    from leadagent.demo.run import run_demo

    res = run_demo(pdf=True, data_dir=tmp_path)
    db = DB(tmp_path / "leads.db")
    seg = {b["name"]: b["segment"] for b in db.query()}
    assert seg["Clínica Dental Sonrisa Turia"] == "A"
    assert seg["Clínicas Dentales Mar Azul Benimaclet"] == "A"
    assert seg["Dental Plus Valencia"] == "DESCARTADO"
    assert seg["Centro Odontológico Patraix"] == "SIN_WEB"
    assert seg["Clínica Dental Benimaclet Sonríe"] == "SIN_WEB"
    assert len(seg) == 8  # Dublette + Filiale zusammengeführt, geschlossene übersprungen
    robots = next(b for b in db.query() if b["name"] == "Clínica Privada Campanar")
    assert robots["audit_status"] == "skipped_robots"
    assert res["audits"] >= 2 and res["pdfs"] == res["audits"]
    sonrisa = next(b for b in db.query() if b["name"] == "Clínica Dental Sonrisa Turia")
    assert {"cookies_before_consent", "broken_links", "no_click_to_call"} <= {f["id"] for f in sonrisa["findings"]}
    assert sonrisa["contact_emails"] == ["info@sonrisaturia.example"]  # persönliche DPO-Adresse verworfen
    assert "+34963123456" in sonrisa["contact_phones"]
