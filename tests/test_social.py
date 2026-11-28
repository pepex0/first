"""Agent 3 "Buscadores": Einstufung, Upsell-Pfad, Antwortentwürfe, Speicher, Quellen (gemockt), Claude (gemockt)."""

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import httpx
import pytest

from leadagent.config import Settings
from leadagent.social import sources as src
from leadagent.social.classify import amounts_eur, classify
from leadagent.social.offer import drafts, price_range, upsell_path
from leadagent.social.pipeline import has_website, score_post, store_posts
from leadagent.social.store import SocialDB

NOW = datetime(2026, 11, 28, 12, 0, tzinfo=timezone.utc)


def post(text, title=None, hours=2, platform="reddit", **kw):
    return {"platform": platform, "post_id": kw.pop("post_id", "p1"), "title": title, "text": text,
            "created_at": (NOW - timedelta(hours=hours)).isoformat(), "allow_offers": 1, **kw}


# --- Einstufung -----------------------------------------------------------------------------
def test_explicit_request_in_spain_is_hot(cfg):
    r = classify(post("Tengo una clínica dental en Valencia y busco diseñador web, presupuesto 2.000 €. "
                      "Que los pacientes puedan pedir cita online."), cfg, NOW)
    assert r["segment"] == "CALIENTE"
    assert r["intent"] == "request"
    assert r["services"][:2] == ["web_nueva", "booking"]
    assert r["industry"] == "clinica_dental"
    assert r["budget"] == "ok"


@pytest.mark.parametrize("text,reason", [
    ("Soy diseñador web, mi portfolio en la bio. Hago páginas web en Madrid.", "bietet selbst an"),
    ("Busco trabajo de desarrollador web en Sevilla, os dejo mi CV", "sucht Arbeit"),
    ("Busco diseñador web para mi negocio en Bogotá, presupuesto en pesos", "anderer Markt"),
    ("Busco alguien que me haga una página web gratis para mi negocio en Valencia", "will es gratis"),
    ("¿Cómo hago una web yo mismo? Vivo en Valencia", "keine Anfrage"),
    ("Busco fontanero urgente en Valencia", "keine unserer Leistungen"),
    ("Looking for a web designer for my company in Ohio", "nicht Spanisch"),
])
def test_rejections(cfg, text, reason):
    r = classify(post(text), cfg, NOW)
    assert r["segment"] == "DESCARTADO"
    assert reason in r["reason"]


def test_request_with_ofrezco_is_not_advertising(cfg):
    r = classify(post("Busco desarrollador web para una tienda online en Málaga, ofrezco 1.200 €"), cfg, NOW)
    assert r["segment"] != "DESCARTADO"
    assert r["services"] == ["ecommerce"]                       # Shop schlägt "irgendeine Web"


def test_old_posts_decay_and_drop(cfg):
    text = "Busco diseñador web para mi tienda en Madrid, presupuesto 2.000 €"
    fresh, week, old = (classify(post(text, hours=h), cfg, NOW) for h in (3, 168, 800))
    assert fresh["score"] > week["score"] > old["score"] == 0
    assert "zu alt" in old["reason"]


def test_english_post_with_spain_location(cfg):
    r = classify(post("Looking for a web designer in Alicante for my small business, any recommendations?",
                      community="goingtospain"), cfg, NOW)
    assert r["segment"] != "DESCARTADO" and r["services"][0] == "web_nueva"


def test_amounts():
    assert amounts_eur("presupuesto de 1.500 €") == [(1500.0, False)]
    assert amounts_eur("unos 600 € al mes") == [(600.0, True)]
    assert amounts_eur("hasta 2k€") == [(2000.0, False)]
    assert amounts_eur("€ 300") == [(300.0, False)]
    assert amounts_eur("tengo 3 locales") == []


def test_monthly_small_budget_is_ok_but_one_off_tiny_is_low(cfg):
    assert classify(post("Busco diseñador web en Valencia, 80 € al mes"), cfg, NOW)["budget"] == "ok"
    assert classify(post("Busco diseñador web en Valencia, 100 €"), cfg, NOW)["budget"] == "low"


# --- Upsell-Pfad & Antworten --------------------------------------------------------------------
def test_price_range():
    assert price_range("80–300 €/Monat") == (80, 300)
    assert price_range("100–250 €/Monat + Werbebudget") == (100, 250)
    assert price_range(None) == (0, 0)


def test_path_upsells_core_for_seo_request(cfg):
    path = upsell_path(cfg, ["seo"], "restaurante", has_website=True)
    assert [s["key"] for s in path][:2] == ["seo", "rediseno"]
    assert path[0]["why_de"].startswith("angefragt")
    assert len(path) == 4 and [s["step"] for s in path] == [1, 2, 3, 4]


def test_path_core_then_relevant_upsells(cfg):
    path = upsell_path(cfg, ["web_nueva"], "gestoria", has_website=False)
    keys = [s["key"] for s in path]
    assert keys[0] == "web_nueva" and "booking" not in keys   # Gestoría: Buchung nicht relevant


def test_has_website():
    assert has_website({"text": "la web de mi taller va lenta"}, [])
    assert has_website({"text": "x", "website": "https://a.es"}, [])
    assert not has_website({"text": "no tengo web, busco una"}, ["web_nueva"])


def test_drafts_respect_platform_rules(cfg):
    p = post("Necesito una tienda online para mi marca en Sevilla, mandadme un privado", platform="x")
    r = classify(p, cfg, NOW)
    reply, dm = drafts(p, r, cfg)
    assert len(reply) <= 280 and "Transparencia" in reply
    assert dm and "no vuelvo a escribirte" in dm
    p2 = post("Busco diseñador web para mi negocio en Valencia", allow_offers=0)
    reply2, dm2 = drafts(p2, classify(p2, cfg, NOW), cfg)
    assert "propuesta" not in reply2 and dm2 is None


# --- Speicher ------------------------------------------------------------------------------------
def test_store_dedupe_opt_out_and_purge():
    db = SocialDB(":memory:")
    a = post("uno", post_id="a", author="Lola")
    b = post("dos", post_id="b", author="lola")
    assert store_posts(db, [a, a, b]) == {"new": 2, "known": 1, "blocked": 0}
    first = db.query()[0]
    db.opt_out(first["id"])
    assert db.query() == []                                    # alle Posts der Person gelöscht
    assert db.upsert_post(post("tres", post_id="c", author="@LOLA")) == "blocked"
    db.upsert_post(post("vier", post_id="d", author="otro", fetched_at="2020-01-01T00:00:00+00:00"))
    db.upsert_post(post("fünf", post_id="e", author="otro2", fetched_at="2020-01-01T00:00:00+00:00",
                        contact_status="talking"))
    assert db.purge(30) == 1 and [p["post_id"] for p in db.query()] == ["e"]


# --- Quellen (gemockte APIs) -----------------------------------------------------------------------
def test_reddit_client_auth_search_and_parse(cfg):
    calls = []

    def handler(req: httpx.Request):
        calls.append(req.url)
        if req.url.path == "/api/v1/access_token":
            return httpx.Response(200, json={"access_token": "tok"})
        assert req.headers["authorization"] == "bearer tok"
        child = {"kind": "t3", "data": {"name": "t3_abc", "id": "abc", "title": "Busco diseñador web",
                 "selftext": "Mi web: www.mitienda-ejemplo.es", "author": "lola", "subreddit": "valencia",
                 "permalink": "/r/valencia/comments/abc/x/", "created_utc": datetime.now(timezone.utc).timestamp(),
                 "link_flair_text": "Pregunta"}}
        deleted = {"kind": "t3", "data": {**child["data"], "name": "t3_del", "author": "[deleted]"}}
        return httpx.Response(200, json={"data": {"children": [child, deleted]}})

    client = src.RedditClient("id", "secret", "ua", interval=0, transport=httpx.MockTransport(handler))
    client.interval = 0
    social = {"sources": {"reddit": {"queries": ["busco diseñador web"], "global_search": False,
                                     "subreddits": {"valencia": {"allow_offers": False}}}}}
    posts = list(src.scan_reddit(client, social, days=7))
    assert len(posts) == 1
    p = posts[0]
    assert p["post_id"] == "t3_abc" and p["title"] == "[Pregunta] Busco diseñador web"
    assert p["website"] == "https://www.mitienda-ejemplo.es" and p["allow_offers"] == 0
    assert any("/r/valencia/search" in str(u) for u in calls)


def test_x_parse_and_scan():
    def handler(req):
        assert req.headers["authorization"] == "Bearer tok"
        return httpx.Response(200, json={
            "data": [{"id": "1", "text": "Busco diseñador web https://t.co/x", "author_id": "9", "lang": "es",
                      "created_at": "2026-11-28T10:00:00.000Z",
                      "entities": {"urls": [{"expanded_url": "https://mibar-ejemplo.es"}]}}],
            "includes": {"users": [{"id": "9", "username": "bar_pepe", "location": "Valencia"}]},
            "meta": {}})

    client = src.XClient("tok", transport=httpx.MockTransport(handler))
    posts = list(src.scan_x(client, {"sources": {"x": {"queries": ["q"]}}}, days=7))
    assert posts[0]["url"] == "https://x.com/bar_pepe/status/1"
    assert posts[0]["website"] == "https://mibar-ejemplo.es" and posts[0]["author_location"] == "Valencia"


def test_instagram_hashtag_budget():
    searched = []

    def handler(req):
        if req.url.path.endswith("/ig_hashtag_search"):
            searched.append(req.url.params["q"])
            return httpx.Response(200, json={"data": [{"id": "h_" + req.url.params["q"]}]})
        return httpx.Response(200, json={"data": [{"id": "m1", "caption": "Próxima apertura en Valencia",
                                                   "permalink": "https://www.instagram.com/p/m1/",
                                                   "timestamp": datetime.now(timezone.utc).isoformat()}]})

    db = SocialDB(":memory:")
    client = src.InstagramClient("tok", "17841", transport=httpx.MockTransport(handler))
    social = {"sources": {"instagram": {"hashtags": ["#uno", "dos", "tres"], "weekly_hashtag_budget": 2}}}
    posts = list(src.scan_instagram(client, social, db))
    assert searched == ["uno", "dos"] and len(posts) == 2      # dritter Hashtag über Budget
    assert posts[0]["community"] == "#uno" and posts[0]["author"] is None
    searched.clear()
    list(src.scan_instagram(client, social, db))
    assert searched == []                                       # IDs aus dem Cache, Budget unverändert


def test_missing_keys_raise_source_error():
    with pytest.raises(src.SourceError):
        src.XClient("")
    with pytest.raises(src.SourceError):
        src.RedditClient("", "", "ua")


def test_import_csv(tmp_path):
    f = tmp_path / "posts.csv"
    f.write_text("url;text;platform;author\nhttps://fb.com/groups/1/posts/2;Busco web para mi bar en Cádiz;facebook;@pepe\n"
                 ";sin url;;\n", encoding="utf-8")
    rows = src.load_import(f)
    assert len(rows) == 1 and rows[0]["platform"] == "facebook" and rows[0]["author"] == "pepe"


# --- Claude (gemockt) -------------------------------------------------------------------------------
class FakeClaude:
    def __init__(self, payload=None, stop_reason="end_turn"):
        self.payload, self.stop_reason, self.calls = payload, stop_reason, []
        self.beta = SimpleNamespace(messages=SimpleNamespace(create=self.create))

    def create(self, **kw):
        self.calls.append(kw)
        content = [] if self.stop_reason == "refusal" else [SimpleNamespace(type="text", text=json.dumps(self.payload))]
        return SimpleNamespace(stop_reason=self.stop_reason, content=content)


def _llm(cfg, fake):
    from leadagent.social.llm import ClaudeClassifier
    return ClaudeClassifier(cfg, client=fake)


def test_llm_confirms_and_writes_reply(cfg):
    fake = FakeClaude({"is_lead": True, "lead_score": 90, "intent": "request", "services": ["seo", "inventado"],
                       "in_spain": "yes", "business_type": "restaurante", "reason_de": "Klarer Bedarf",
                       "reply_es": "¡Hola! Te ayudo con el SEO."})
    p = post("¿Me recomendáis agencia SEO? Tengo un restaurante en Málaga", hours=1)
    f = score_post(p, cfg, _llm(cfg, fake), now=NOW)
    assert f["llm_used"] == 1 and f["services"] == ["seo"] and f["reply_es"] == "¡Hola! Te ayudo con el SEO."
    req = fake.calls[0]
    assert req["model"] == "claude-opus-5-5" and req["fallbacks"] == "default"
    assert req["output_config"]["format"]["type"] == "json_schema"
    assert "<post>" in req["messages"][0]["content"]


def test_llm_rejects_and_refusal_falls_back_to_rules(cfg):
    p = post("Busco diseñador web para mi negocio en Valencia", hours=1)
    no = FakeClaude({"is_lead": False, "lead_score": 5, "intent": "none", "services": [], "in_spain": "yes",
                     "business_type": "", "reason_de": "Ironie", "reply_es": ""})
    assert score_post(p, cfg, _llm(cfg, no), now=NOW)["segment"] == "DESCARTADO"
    refused = score_post(p, cfg, _llm(cfg, FakeClaude(stop_reason="refusal")), now=NOW)
    assert refused["llm_used"] == 0 and refused["segment"] != "DESCARTADO"


def test_llm_skipped_for_hard_rejects(cfg):
    fake = FakeClaude({})
    score_post(post("Soy diseñador web, mi portfolio aquí. Valencia"), cfg, _llm(cfg, fake), now=NOW)
    assert fake.calls == []


# --- Demo Ende-zu-Ende ---------------------------------------------------------------------------------
def test_demo_end_to_end(tmp_path):
    from leadagent.social.demo import run_demo

    res = run_demo(tmp_path)
    assert res["stats"]["scored"] == 13 and res["stats"]["CALIENTE"] >= 5
    html = (tmp_path / "social" / "reports" / "social_dashboard.html").read_text(encoding="utf-8")
    assert "Verkaufspfad" in html and "<\\/" not in html.split("<script id=\"data\"")[0]
    csv_text = (tmp_path / "social" / "social_leads.csv").read_text(encoding="utf-8-sig")
    assert "fisio_vlc" in csv_text and "dev_for_hire" not in csv_text


def test_settings_defaults():
    s = Settings(_env_file=None)
    assert s.social_llm == "off" and s.social_llm_model == "claude-opus-5-5"


# --- Bluesky, Stellenanzeigen, Privatpersonen, "busco" als Verb ------------------------------------------
def test_busco_as_plain_verb_is_no_request(cfg):
    r = classify(post("Llego a casa y las busco en la página web: el precio era otro"), cfg, NOW)
    assert r["intent"] == "none" and r["segment"] == "DESCARTADO"


def test_job_posting_rejected(cfg):
    r = classify(post("🚀 New Remote Job Alert! Position: Performance Marketing. Skills: Google Ads. Location: Spain"),
                 cfg, NOW)
    assert "Stellenanzeige" in r["reason"]


def test_private_person_is_a_lead_and_labelled(cfg):
    r = classify(post("Necesito una página web para mi boda en Sevilla, ¿me recomendáis a alguien?"), cfg, NOW)
    assert r["segment"] != "DESCARTADO" and "Privatperson" in r["reason"]


def test_spanish_handle_counts_as_spain(cfg):
    r = classify(post("Necesito una página web para mi negocio", platform="bluesky", author="panaderia.es"), cfg, NOW)
    assert any("Handle" in h for h in r["signals"]["spain"])


def test_bluesky_scan_parses_and_skips_replies():
    now = datetime.now(timezone.utc).isoformat()

    def handler(req):
        assert req.url.params["sort"] == "latest" and "since" in req.url.params
        base = {"author": {"handle": "lola.bsky.social"}, "record": {"text": "Necesito una web", "createdAt": now,
                "langs": ["es"], "facets": [{"features": [{"$type": "app.bsky.richtext.facet#link",
                                                           "uri": "https://mitienda-ejemplo.es"}]}]}}
        reply = {"uri": "at://did:plc:x/app.bsky.feed.post/2", "author": {"handle": "b"},
                 "record": {"text": "re", "createdAt": now, "reply": {"parent": {}}}}
        return httpx.Response(200, json={"posts": [{"uri": "at://did:plc:x/app.bsky.feed.post/abc", **base}, reply]})

    client = src.BlueskyClient("ua", interval=0, transport=httpx.MockTransport(handler))
    posts = list(src.scan_bluesky(client, {"sources": {"bluesky": {"queries": ["web", "otra"]}}}, days=3))
    assert len(posts) == 1                                           # Antwort übersprungen, Duplikat entfernt
    p = posts[0]
    assert p["url"] == "https://bsky.app/profile/lola.bsky.social/post/abc"
    assert p["website"] == "https://mitienda-ejemplo.es" and p["lang"] == "es"


def test_report_hours_filter(tmp_path, cfg):
    from leadagent.social.pipeline import run_report, run_scoring

    settings = Settings(_env_file=None, data_dir=tmp_path)
    db = SocialDB(tmp_path / "social" / "social.db")
    text = "Busco diseñador web para mi clínica en Valencia, presupuesto 1.500 €"
    store_posts(db, [{**post(text, post_id="new"), "created_at": datetime.now(timezone.utc).isoformat()},
                     {**post(text, post_id="old"),
                      "created_at": (datetime.now(timezone.utc) - timedelta(hours=100)).isoformat()}])
    run_scoring(db, cfg, settings, use_llm=False)
    assert run_report(db, cfg, settings)["leads"] == 2
    assert run_report(db, cfg, settings, hours=72)["leads"] == 1


def test_x_links_page_and_import_roundtrip(tmp_path, cfg):
    from urllib.parse import parse_qs, urlparse

    from leadagent.social.xlinks import search_url, write_links_page

    url = search_url('(busco OR necesito) "página web"', datetime(2026, 11, 25, tzinfo=timezone.utc))
    q = parse_qs(urlparse(url).query)
    assert q["f"] == ["live"] and q["q"][0].endswith("lang:es -filter:retweets since:2026-11-25")
    queries = cfg.social["sources"]["x"]["manual_queries"]
    page, template = write_links_page(queries, 72, tmp_path)
    assert page.read_text(encoding="utf-8").count("x.com/search") == len(queries)
    with template.open("a", encoding="utf-8") as fh:
        fh.write("https://x.com/pepe/status/1;Busco diseñador web para mi bar en Cádiz, ¿me recomendáis a alguien?;x;pepe;\n")
    rows = src.load_import(template)
    assert rows[0]["platform"] == "x" and rows[0]["created_at"] is None
    assert classify(rows[0], cfg, NOW)["segment"] != "DESCARTADO"
