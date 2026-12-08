"""Regression checks on synthetic notices and isolated SQLite databases."""
import io
import json
import sqlite3
import subprocess
import sys
from datetime import date
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlparse

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT.parents[2] / "crm"))
import bzp_radar as radar
import pfu_probe as pfu
import radar2_store as store
import local_server as server

TODAY = date(2026, 9, 6)


def notice(title, **fields):
    return {
        "objectId": "mock-notice-1", "tenderId": "ocds-mock-1",
        "orderObject": title, "organizationName": "Gmina Testowa",
        "publicationDate": "2026-09-06T08:00:00Z",
        "submittingOffersDate": "2026-09-20T10:00:00Z",
        "htmlBody": "", "cpvCode": "", **fields,
    }


def scored(title, **fields):
    item = notice(title, **fields)
    config = radar.load_config(radar.DEFAULT_CONFIG)
    return radar.safe_notice(item, radar.score_notice(item, config, TODAY))


@pytest.mark.parametrize("title", [
    "Budowa kortu do padla - sztuczna trawa",
    "Budowa kortu padel", "Dostawa rolby", "Dostawa maszyny do pielęgnacji lodu",
    "Budowa lodowiska i boiska - nawierzchnia poliuretanowa",
])
def test_strategic_products_survive_default_threshold(title):
    item = scored(title)
    assert item["score"] >= 55
    assert item["decision"]["status"] == "CHECK"


def test_mixed_materials_require_scope_review():
    item = scored("Modernizacja Orlika: nawierzchnia polipropylenowa i sztuczna trawa")
    assert item["surface_status"] == "caution"
    assert item["decision"]["status"] == "CHECK"
    assert item["pfuReview"]["status"] == "needed"


def test_pure_unsuitable_surface_is_still_rejected():
    assert scored("Modernizacja Orlika - sztuczna trawa")["decision"]["status"] == "NO-GO"


def test_expired_unsuitable_tender_is_archived():
    item = scored("Modernizacja Orlika - sztuczna trawa", submittingOffersDate="2026-09-01T08:00:00Z")
    assert item["decision"]["status"] == "ARCHIVE"


def test_road_context_does_not_get_strategic_floor():
    assert scored("Budowa drogi obok lodowiska")["score"] < 55


def test_rental_and_service_procurements_are_in_source_scope():
    config = radar.load_config(radar.DEFAULT_CONFIG)
    assert set(config["source"]["order_types"]) == {"Works", "Delivery", "Services"}


def test_matching_deduplicates_accents_and_nested_phrases():
    assert len(radar.matching_terms("nawierzchnia modułowa", ["nawierzchnia modułowa", "nawierzchnia modulowa"])) == 1
    assert len(radar.matching_terms("korty padel", ["padel", "korty padel", "kort padel"])) == 1
    assert radar.matching_terms("drogi", ["dróg"]) == []


def test_score_provenance_survives_import_normalization():
    item = scored("Budowa kortu padel")
    stored = store.normalize_notice(item)
    assert stored["source_profile_version"] == "2026-09-06"
    assert stored["scored_at"] == item["scored_at"]
    assert stored["scored_at"] != item["publicationDate"]


def test_pagination_keeps_every_page(monkeypatch):
    config = {"source": {"base_url": "https://example.com", "page_size": 2}}
    calls = []
    def fetch(url, params, timeout):
        calls.append(params.copy())
        if "SearchAfter" not in params:
            return [{"objectId": "a"}, {"objectId": "b"}]
        return [{"objectId": "c"}]
    monkeypatch.setattr(radar, "request_json", fetch)
    assert len(radar.fetch_notices(config, TODAY, TODAY, 1)) == 3
    assert calls[1]["SearchAfter"] == "b"


def test_stalled_pagination_fails_instead_of_silent_truncation(monkeypatch):
    config = {"source": {"base_url": "https://example.com", "page_size": 2}}
    monkeypatch.setattr(radar, "request_json", lambda *args: [{"objectId": "a"}, {"objectId": "b"}])
    with pytest.raises(RuntimeError, match="Niekompletne"):
        radar.fetch_notices(config, TODAY, TODAY, 1)


def test_streaming_cli_deduplicates_across_pages(monkeypatch, capsys):
    item = notice("Budowa kortu padel")
    monkeypatch.setattr(radar, "iter_notice_pages", lambda *args: iter([[item], [item, notice("Dostawa rolby", objectId="mock-2")]]))
    assert radar.main(["--from", "2026-09-06", "--to", "2026-09-06", "--dry-run"]) == 0
    assert "Pobrano ogloszen: 2" in capsys.readouterr().out


def test_streaming_failure_never_publishes_partial_report(monkeypatch):
    def pages(*args):
        yield [notice("Budowa kortu padel")]
        raise RuntimeError("Niekompletne pobieranie")
    monkeypatch.setattr(radar, "iter_notice_pages", pages)
    monkeypatch.setattr(radar, "write_reports", lambda *args, **kwargs: pytest.fail("partial report must not be saved"))
    with pytest.raises(RuntimeError, match="Niekompletne"):
        radar.main(["--from", "2026-09-06", "--to", "2026-09-06"])


def test_rate_limit_retries_then_succeeds(monkeypatch):
    calls = []
    waits = []
    def open_url(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1:
            raise HTTPError("https://example.com", 429, "limited", {"Retry-After": "1"}, None)
        return io.BytesIO(b'[{"objectId":"a"}]')
    monkeypatch.setattr(radar.urllib.request, "urlopen", open_url)
    monkeypatch.setattr(radar.time, "sleep", waits.append)
    assert radar.request_json("https://example.com", {}, 1) == [{"objectId": "a"}]
    assert waits == [1]


def test_report_limit_never_truncates_import_data(tmp_path, monkeypatch):
    monkeypatch.setattr(radar, "REPORTS_DIR", tmp_path)
    displayed = []
    def dashboard(items, *args):
        displayed.extend(items)
        return {"html": None, "latest_html": None}
    monkeypatch.setattr(radar, "write_html_dashboard", dashboard)
    items = [scored("Budowa kortu padel", objectId=f"mock-{i}") for i in range(60)]
    paths = radar.write_reports(items, TODAY, TODAY, 55, False, display_limit=5)
    assert len(json.loads(paths["json"].read_text(encoding="utf-8"))) == 60
    assert len(displayed) == 5


def test_dry_run_does_not_create_report_directory(tmp_path, monkeypatch):
    target = tmp_path / "not-created"
    monkeypatch.setattr(radar, "REPORTS_DIR", target)
    radar.write_reports([], TODAY, TODAY, 55, True)
    assert not target.exists()


def test_import_preserves_owner_decision_and_updates_machine_score(tmp_path):
    path = tmp_path / "notices.json"
    item = scored("Budowa kortu padel")
    path.write_text(json.dumps([item]), encoding="utf-8")
    with store.connect(tmp_path / "test.sqlite") as conn:
        store.import_notices(conn, path)
        decision = {"status": "NO-GO", "updated_by": "local_user", "reason": "Brak zasobów"}
        conn.execute("UPDATE tenders SET decision='NO-GO',decision_json=?,notes='Notatka testowa'", (json.dumps(decision),))
        conn.commit()
        item["score"] = 99
        path.write_text(json.dumps([item]), encoding="utf-8")
        store.import_notices(conn, path)
        row = conn.execute("SELECT * FROM tenders").fetchone()
        assert row["decision"] == "NO-GO"
        assert json.loads(row["decision_json"])["reason"] == "Brak zasobów"
        assert row["score"] == 99
        assert row["notes"] == "Notatka testowa"


def test_stats_are_read_only_and_expose_stale_data(tmp_path):
    db = tmp_path / "test.sqlite"
    with store.connect(db) as conn:
        store.init_db(conn)
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as conn:
        conn.row_factory = sqlite3.Row
        result = store.stats(conn)
        assert result["freshness"]["stale"] is True


def test_pfu_filename_cannot_confirm_material():
    result = pfu.classify("", [{"fileName": "polipropylenowa.pdf"}], [])
    assert result["status"] == "caution"
    assert result["evidence_kind"] == "no_text"
    assert result["keywords"]["preferred"] == []


def test_pfu_mixed_materials_do_not_reject_whole_tender():
    result = pfu.classify("Część 1: nawierzchnia polipropylenowa. Część 2: sztuczna trawa.", [], [])
    assert result["status"] == "caution"


def test_pfu_counts_readable_documents_and_marks_partial_scan(monkeypatch):
    monkeypatch.setattr(pfu, "request_json", lambda *args: [
        {"objectId": "a", "fileName": "PFU.pdf"}, {"objectId": "b", "fileName": "SWZ.pdf"}])
    monkeypatch.setattr(pfu, "download", lambda *args: 100)
    monkeypatch.setattr(pfu, "extract_text", lambda path: (
        "Nawierzchnia polipropylenowa" if path.name == "PFU.pdf" else "", [path.name]))
    result = pfu.probe("ocds-mock", 1, 8, 1)
    assert result["documents_checked"] == 1
    assert result["documents_attempted"] == 2
    assert result["coverage"] == "partial"
    assert result["scan"]["status"] == "caution"
    assert result["scan"]["evidence"][0]["document"] == "PFU.pdf"


def test_refresh_reports_database_import_failure(monkeypatch, tmp_path):
    handler = server.Handler.__new__(server.Handler)
    calls = iter([{"ok": True}, {"ok": False}])
    handler.run_command = lambda *args, **kwargs: next(calls)
    responses = []
    handler.json_response = lambda status, body: responses.append((status, body))
    monkeypatch.setattr(server, "latest_report_json", lambda: tmp_path / "report.json")
    handler.refresh_radar(urlparse("/api/radar/refresh?days=7"))
    assert responses[0][0] == 500
    assert responses[0][1]["ok"] is False


def test_failed_refresh_does_not_return_old_report(monkeypatch):
    handler = server.Handler.__new__(server.Handler)
    handler.run_command = lambda *args, **kwargs: {"ok": False}
    responses = []
    handler.json_response = lambda status, body: responses.append((status, body))
    monkeypatch.setattr(server, "latest_report_json", lambda: pytest.fail("must not select an old report"))
    handler.refresh_radar(urlparse("/api/radar/refresh?days=7"))
    assert responses[0][1]["radar_json"] is None


def test_subprocess_keeps_complete_unicode_json():
    handler = server.Handler.__new__(server.Handler)
    code = "import json; print(json.dumps({'text': '\\u0141\\u00f3d\\u017a ' * 1800}, ensure_ascii=False))"
    result = handler.run_command([sys.executable, "-c", code], timeout=10)
    assert result["ok"]
    assert len(result["stdout"]) > 6000
    assert json.loads(result["stdout"])["text"] == "Łódź " * 1800


def test_timeout_output_can_be_serialized_as_json(monkeypatch):
    handler = server.Handler.__new__(server.Handler)
    def timed_out(*args, **kwargs):
        raise subprocess.TimeoutExpired("mock", 1, output=b"partial", stderr=b"timeout")
    monkeypatch.setattr(server.subprocess, "run", timed_out)
    result = handler.run_command(["mock"], timeout=1)
    assert result["timeout"]
    assert result["stdout"] == "partial"
    json.dumps(result)
