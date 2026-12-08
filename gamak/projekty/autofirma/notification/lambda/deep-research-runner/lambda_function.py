import hashlib
import json
import os
import re
import urllib.error
import urllib.request
from datetime import datetime, timezone

import boto3


SECRET_ID = os.environ["GEMINI_SECRET_ID"]
EVENT_BUS_NAME = os.environ["EVENT_BUS_NAME"]
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_URL = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
VALID_CATEGORIES = {"URGENT", "ACTION", "INFO", "NOISE"}

secrets = boto3.client("secretsmanager")
events = boto3.client("events")


def _now_iso():
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _today():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _safe_text(value, max_len):
    if value is None:
        return ""
    return str(value).strip()[:max_len]


def _priority(value):
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return 50
    return max(0, min(parsed, 100))


def _dedup_key(signal):
    base = "|".join(
        [
            "DEEP_RESEARCH",
            _safe_text(signal.get("source_type"), 120),
            _safe_text(signal.get("title"), 180),
            _today(),
        ]
    )
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:20]


def _load_api_key():
    response = secrets.get_secret_value(SecretId=SECRET_ID)
    value = response.get("SecretString", "")
    if not value:
        raise RuntimeError("Gemini secret has no SecretString")
    return value.strip()


def _build_prompt(topic):
    return f"""
Jestes asystentem Deep Research dla firmy GAMAK.

Kontekst firmy:
- GAMAK buduje fundamenty sprzedazy infrastruktury sportowej.
- Priorytety: Padel Raze, korty padel dla JST i klubow, nawierzchnie sportowe, lodowiska, rolby, content SEO/LinkedIn.
- Notification Hub przyjmuje tylko krotkie sygnaly decyzyjne. Nie zapisuj danych prywatnych ani pelnych payloadow.

Temat researchu:
{topic}

Uzyj aktualnych informacji z wyszukiwarki Google, jesli sa potrzebne. Zwroc tylko JSON array, bez markdown.
Wygeneruj od 1 do 4 sygnalow, ktore moga wplynac na sprzedaz, produkt, koszty, ryzyka, content albo decyzje wlascicielskie.

Kazdy obiekt ma pola:
- source_type: krotki snake_case
- title: po polsku, maksymalnie 140 znakow
- summary: po polsku, 1-2 zdania, bez danych prywatnych
- category: URGENT, ACTION, INFO albo NOISE
- priority: liczba 0-100
- suggested_action: konkretne nastepne dzialanie
- owner: jedna z rol: CTO, CEO, CSO, CMO, PM, Daniel

Nie wymyslaj konkretnych klientow ani leadow. Jezeli informacja jest ogolna, oznacz ja jako INFO albo ACTION, nie jako realny lead.
""".strip()


def _call_gemini(api_key, prompt, use_search=True):
    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ],
        "generationConfig": {
            "temperature": 0.2,
            "maxOutputTokens": 2048,
        },
    }
    if use_search:
        payload["tools"] = [{"google_search": {}}]
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(
        GEMINI_URL,
        data=data,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:500]
        raise RuntimeError(f"Gemini HTTP {exc.code}: {body}") from exc


def _extract_text(response):
    candidates = response.get("candidates") or []
    if not candidates:
        return ""
    parts = (((candidates[0] or {}).get("content") or {}).get("parts") or [])
    chunks = []
    for part in parts:
        text = part.get("text")
        if text:
            chunks.append(text)
    return "\n".join(chunks).strip()


def _parse_json_array(text):
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?", "", cleaned, flags=re.IGNORECASE).strip()
        cleaned = re.sub(r"```$", "", cleaned).strip()
    try:
        parsed = json.loads(cleaned, strict=False)
    except json.JSONDecodeError:
        match = re.search(r"\[[\s\S]*\]", cleaned)
        if not match:
            raise
        parsed = json.loads(match.group(0), strict=False)
    if not isinstance(parsed, list):
        raise ValueError("Gemini response is not a JSON array")
    return parsed[:4]


def _repair_prompt(text):
    return f"""
Przepisz ponizsza odpowiedz do poprawnego JSON array, bez markdown.
Nie dodawaj nowych faktow. Zrob 1-4 obiekty sygnalow.

Wymagane pola kazdego obiektu:
source_type, title, summary, category, priority, suggested_action, owner.

Dozwolone category: URGENT, ACTION, INFO, NOISE.
Dozwoleni owner: CTO, CEO, CSO, CMO, PM, Daniel.

Odpowiedz do przepisania:
{text[:3000]}
""".strip()


def _fallback_signal(text):
    compact = re.sub(r"\s+", " ", text).strip()
    return {
        "source_type": "research_summary_fallback",
        "title": "Deep Research: wynik Gemini wymaga ręcznego review",
        "summary": compact[:900] if compact else "Gemini zwrócił odpowiedź bez możliwego do zapisania JSON.",
        "category": "ACTION",
        "priority": 70,
        "suggested_action": "Przejrzyj wynik researchu i doprecyzuj prompt albo parser sygnałów.",
        "owner": "CTO/CMO",
    }


def _normalize(signal, topic, is_test):
    category = _safe_text(signal.get("category"), 20).upper()
    if category not in VALID_CATEGORIES:
        category = "INFO"
    source_type = _safe_text(signal.get("source_type"), 120) or "research_signal"
    created_at = _now_iso()
    normalized = {
        "source_system": "DEEP_RESEARCH",
        "source_type": source_type,
        "title": _safe_text(signal.get("title"), 180) or "Deep Research: sygnal z Gemini",
        "summary": _safe_text(signal.get("summary"), 1000),
        "raw_payload_ref": f"gemini://{MODEL}/{_today()}/{hashlib.sha256(topic.encode('utf-8')).hexdigest()[:16]}",
        "priority": _priority(signal.get("priority")),
        "category": category,
        "suggested_action": _safe_text(signal.get("suggested_action"), 600),
        "owner": _safe_text(signal.get("owner"), 80) or "Daniel",
        "status": "NEW",
        "created_at": created_at,
        "dedup_key": _dedup_key(signal),
        "test": bool(is_test),
    }
    if not normalized["summary"]:
        normalized["summary"] = "Gemini zwrocil sygnal bez opisu. Wymaga recznego review."
    if not normalized["suggested_action"]:
        normalized["suggested_action"] = "Przejrzyj sygnal i zdecyduj, czy wymaga dalszego researchu."
    return normalized


def _put_signals(signals):
    entries = [
        {
            "EventBusName": EVENT_BUS_NAME,
            "Source": "autofirma.deep_research",
            "DetailType": "notification.signal.received",
            "Detail": json.dumps(signal, ensure_ascii=False),
        }
        for signal in signals
    ]
    if not entries:
        return {"FailedEntryCount": 0, "Entries": []}
    return events.put_events(Entries=entries)


def handler(event, context):
    topic = _safe_text(
        event.get("topic"),
        800,
    ) or "Nowe szanse sprzedazowe i tematy decyzyjne dla GAMAK, Padel Raze i JST w Polsce."
    is_test = bool(event.get("test", False))

    api_key = _load_api_key()
    response = _call_gemini(api_key, _build_prompt(topic), use_search=True)
    text = _extract_text(response)
    if not text:
        response = _call_gemini(api_key, _build_prompt(topic), use_search=False)
        text = _extract_text(response)
    try:
        parsed = _parse_json_array(text)
        fallback_used = False
    except (json.JSONDecodeError, ValueError):
        repaired = _extract_text(_call_gemini(api_key, _repair_prompt(text), use_search=False))
        try:
            parsed = _parse_json_array(repaired)
            fallback_used = False
        except (json.JSONDecodeError, ValueError):
            parsed = [_fallback_signal(text)]
            fallback_used = True
    signals = [_normalize(item, topic, is_test) for item in parsed if isinstance(item, dict)]
    put_result = _put_signals(signals)
    failed = int(put_result.get("FailedEntryCount", 0))

    print(
        json.dumps(
            {
                "level": "INFO",
                "result": "deep_research_done",
                "model": MODEL,
                "signals": len(signals),
                "failed_put_events": failed,
                "test": is_test,
                "fallback_used": fallback_used,
            }
        )
    )
    if failed:
        raise RuntimeError(f"EventBridge failed entries: {failed}")
    return {
        "ok": True,
        "model": MODEL,
        "signals": len(signals),
        "titles": [signal["title"] for signal in signals],
        "test": is_test,
        "fallback_used": fallback_used,
    }
