#!/usr/bin/env python3
"""Lokalny radar przetargow GAMAK z publicznego API e-Zamowienia BZP.

Zasady v0.1:
- brak sekretow, brak logowania pelnego htmlBody,
- brak deployu, schedulera i automatycznych akcji,
- wynik to lokalny raport JSON/MD w reports/,
- filtr biznesowy oparty o profil CEO/CSO/Wiesiek zapisany w config/radar_profile.json.
"""

from __future__ import annotations

import argparse
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CONFIG = ROOT / "config" / "radar_profile.json"
REPORTS_DIR = ROOT / "reports"
GAMAK_LOGO_URL = "https://gamak.eu/wp-content/uploads/2023/01/g.png"
GAMAK_HERO_URL = "https://gamak.eu/wp-content/uploads/2023/02/tlo-lodowisko.png"
NORMALIZE_TABLE = str.maketrans("ąćęłńóśźż", "acelnoszz")


def parse_date(value: str) -> date:
    return datetime.strptime(value, "%Y-%m-%d").date()


def load_config(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def strip_html(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"<br\s*/?>", "\n", value, flags=re.IGNORECASE)
    value = re.sub(r"<[^>]+>", " ", value)
    value = html.unescape(value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def normalize(value: str | None) -> str:
    text = (value or "").lower()
    return text.translate(NORMALIZE_TABLE)


def request_json(url: str, params: dict[str, str | int], timeout: int) -> list[dict[str, Any]]:
    query = urllib.parse.urlencode(params)
    req = urllib.request.Request(
        f"{url}?{query}",
        headers={
            "Accept": "application/json",
            "User-Agent": "GAMAK-przetargi-radar/0.1",
        },
    )
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read().decode("utf-8")
            break
        except urllib.error.HTTPError as exc:
            if exc.code not in {429, 500, 502, 503, 504} or attempt == 2:
                raise
            retry_after = exc.headers.get("Retry-After", "") if exc.headers else ""
            delay = min(30, int(retry_after)) if retry_after.isdigit() else 2 ** attempt
            time.sleep(delay)
        except (urllib.error.URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    payload = json.loads(data)
    if not isinstance(payload, list):
        raise RuntimeError(f"Nieoczekiwana odpowiedz API: {type(payload).__name__}")
    return payload


def date_param(day: date, end: bool = False) -> str:
    suffix = "T23:59:59Z" if end else "T00:00:00Z"
    return f"{day.isoformat()}{suffix}"


def iter_notice_pages(config: dict[str, Any], start: date, end: date, timeout: int) -> Iterator[list[dict[str, Any]]]:
    source = config["source"]
    page_size = int(source.get("page_size", 100))
    order_types = source.get("order_types")
    if not order_types:
        order_types = [source.get("order_type")] if source.get("order_type") else [None]

    for order_type in order_types:
        search_after = ""
        seen_cursors: set[str] = set()
        for _ in range(100):
            params: dict[str, str | int] = {
                "NoticeType": source.get("notice_type", "ContractNotice"),
                "PublicationDateFrom": date_param(start),
                "PublicationDateTo": date_param(end, end=True),
                "PageSize": page_size,
            }
            if order_type:
                params["OrderType"] = str(order_type)
            if search_after:
                params["SearchAfter"] = search_after

            page = request_json(source["base_url"], params, timeout)
            yield page
            if len(page) < page_size:
                break

            next_search_after = str(page[-1].get("objectId") or "")
            if not next_search_after or next_search_after in seen_cursors:
                raise RuntimeError(
                    "Niekompletne pobieranie BZP: brak postępu paginacji. Spróbuj krótszego zakresu dat."
                )
            seen_cursors.add(next_search_after)
            search_after = next_search_after
        else:
            raise RuntimeError(
                "Niekompletne pobieranie BZP: przekroczono limit stron. Podziel zakres dat."
            )


def fetch_notices(config: dict[str, Any], start: date, end: date, timeout: int) -> list[dict[str, Any]]:
    rows_by_key: dict[str, dict[str, Any]] = {}
    for page in iter_notice_pages(config, start, end, timeout):
        for item in page:
            key = str(item.get("objectId") or item.get("noticeNumber") or item.get("bzpNumber") or item.get("tenderId"))
            rows_by_key[key] = item
    return list(rows_by_key.values())


def fetch_notices_day_by_day(config: dict[str, Any], start: date, end: date, timeout: int) -> list[dict[str, Any]]:
    rows: dict[str, dict[str, Any]] = {}
    for notice in fetch_notices(config, start, end, timeout):
        key = str(notice.get("objectId") or notice.get("noticeNumber") or notice.get("bzpNumber") or notice.get("tenderId"))
        rows[key] = notice
    return list(rows.values())


def matching_terms(full_text: str, terms: list[str], *, is_normalized: bool = False) -> list[str]:
    """One signal per phrase, regardless of accents or nested synonyms."""
    if not is_normalized:
        full_text = normalize(full_text)
    candidates: dict[str, str] = {}
    for term in terms:
        normalized = normalize(term)
        if normalized and normalized in full_text and re.search(r"(?<!\w)" + re.escape(normalized) + r"(?!\w)", full_text):
            candidates.setdefault(normalized, term)
    selected: list[str] = []
    for term in sorted(candidates, key=len, reverse=True):
        if not any(re.search(r"(?<!\w)" + re.escape(term) + r"(?!\w)", other) for other in selected):
            selected.append(term)
    return sorted(candidates[term] for term in selected)


def scope_surface(surface: dict[str, Any], segment_ids: set[str]) -> dict[str, Any]:
    """A material signal cannot reject an entire mixed or strategic contract."""
    flags = surface["flags"]
    excluded = any(flag["status"] == "excluded" for flag in flags)
    mixed = excluded and any(flag["status"] == "preferred" for flag in flags)
    if excluded and (mixed or segment_ids.intersection({"padel", "lodowiska"})):
        for flag in flags:
            if flag["status"] == "excluded":
                flag.update(status="caution", score=0, label="Sprawdź materiał w odpowiedniej części zamówienia")
        surface["requires_scope_review"] = True
        surface["score_delta"] = sum(flag["score"] for flag in flags)
        surface["summary"] = (
            "SPRAWDZIĆ ZAKRES: sygnał innej nawierzchni nie odrzuca całego zamówienia. "
            "Oceń osobno padel/lodowisko i poszczególne części robót."
        )
    return surface


def evaluate_surface_rules(full_text: str, config: dict[str, Any], *, is_normalized: bool = False) -> dict[str, Any]:
    rules = config.get("surface_rules", {})
    flags = []
    score_delta = 0.0
    for status in ["preferred", "excluded", "caution"]:
        rule = rules.get(status)
        if not rule:
            continue
        hits = matching_terms(full_text, rule.get("keywords", []), is_normalized=is_normalized)
        if not hits:
            continue
        score_delta += float(rule.get("score", 0))
        flags.append(
            {
                "status": status,
                "label": rule.get("label", status),
                "keywords": hits,
                "score": float(rule.get("score", 0)),
            }
        )
    if any(flag["status"] == "excluded" for flag in flags):
        summary = "ODRZUCIĆ: w ogłoszeniu wskazano sztuczną trawę/poliuretan/EPDM/tartan."
    elif any(flag["status"] == "preferred" for flag in flags):
        summary = "PASUJE: w ogłoszeniu wskazano polipropylen albo nawierzchnię modułową."
    elif any(flag["status"] == "caution" for flag in flags):
        summary = "SPRAWDZIĆ: technologia nawierzchni jest niejednoznaczna."
    else:
        summary = "Brak informacji o technologii nawierzchni w ogłoszeniu."
    return {"flags": flags, "score_delta": score_delta, "summary": summary}


def score_notice(notice: dict[str, Any], config: dict[str, Any], today: date) -> dict[str, Any]:
    body_text = strip_html(notice.get("htmlBody"))
    context_fields = [
        notice.get("orderObject"),
        notice.get("organizationName"),
        notice.get("organizationCity"),
        body_text,
    ]
    text_fields = [
        notice.get("orderObject"),
        notice.get("cpvCode"),
        notice.get("organizationName"),
        notice.get("organizationCity"),
        body_text,
    ]
    negative_fields = [
        notice.get("orderObject"),
        notice.get("organizationName"),
        notice.get("organizationCity"),
    ]
    context_text = normalize(" ".join(x for x in context_fields if x))
    full_text = normalize(" ".join(x for x in text_fields if x))
    negative_text = normalize(" ".join(x for x in negative_fields if x))
    cpv_text = notice.get("cpvCode") or ""
    scoring = config["scoring"]

    matched_segments: list[dict[str, Any]] = []
    score = 0.0
    reasons: list[str] = []
    surface = evaluate_surface_rules(full_text, config, is_normalized=True)

    for segment in config["segments"]:
        keyword_hits = matching_terms(full_text, segment.get("keywords", []), is_normalized=True)
        cpv_hits = []
        for cpv in segment.get("cpv_codes", []):
            if cpv in cpv_text:
                cpv_hits.append(cpv)
        required_context = segment.get("required_context", [])
        if required_context and not any(normalize(ctx) in context_text for ctx in required_context):
            continue
        if not keyword_hits and cpv_hits and not segment.get("allow_cpv_only", False):
            continue
        if not keyword_hits and not cpv_hits:
            continue
        if segment.get("assistive_only"):
            segment_score = (
                len(keyword_hits) * float(scoring.get("assistive_keyword_match", scoring["keyword_match"]))
                + len(cpv_hits) * float(scoring.get("assistive_cpv_match", scoring["cpv_match"]))
                + float(segment["priority"]) * float(scoring.get("assistive_segment_priority_factor", scoring["segment_priority_factor"]))
            )
            score_cap = scoring.get("assistive_segment_score_cap")
            if score_cap is not None:
                segment_score = min(segment_score, float(score_cap))
        else:
            segment_score = (
                len(keyword_hits) * scoring["keyword_match"]
                + len(cpv_hits) * scoring["cpv_match"]
                + float(segment["priority"]) * float(scoring["segment_priority_factor"])
            )
        matched_segments.append(
            {
                "id": segment["id"],
                "label": segment["label"],
                "keywords": sorted(set(keyword_hits)),
                "cpv": sorted(set(cpv_hits)),
                "score": round(segment_score, 1),
            }
        )
        score += segment_score
        if keyword_hits:
            reasons.append(f"{segment['label']}: slowa {', '.join(sorted(set(keyword_hits))[:5])}")
        if cpv_hits:
            reasons.append(f"{segment['label']}: CPV {', '.join(sorted(set(cpv_hits))[:5])}")

    positive_hits = matching_terms(full_text, config.get("positive_context", []), is_normalized=True)
    negative_hits = matching_terms(negative_text, config.get("negative_context", []), is_normalized=True)
    segment_ids = {segment["id"] for segment in matched_segments}
    surface = scope_surface(surface, segment_ids)
    assistive_only = bool(segment_ids) and all(
        next((seg for seg in config["segments"] if seg.get("id") == segment_id), {}).get("assistive_only")
        for segment_id in segment_ids
    )
    if not assistive_only:
        score += len(positive_hits) * scoring["positive_context"]
    score += len(negative_hits) * scoring["negative_context"]
    if positive_hits and not assistive_only:
        reasons.append(f"kontekst plus: {', '.join(sorted(set(positive_hits))[:5])}")
    elif positive_hits and assistive_only:
        reasons.append("kontekst JST zapisany, ale bez podbijania score dla samego PFU")
    if negative_hits:
        reasons.append(f"kontekst minus: {', '.join(sorted(set(negative_hits))[:5])}")

    if segment_ids and segment_ids <= {"pfu_i_projektuj_wybuduj"} and negative_hits:
        score -= 35
        reasons.append("PFU bez produktu GAMAK + czerwony kontekst: obniżono priorytet")

    if surface["flags"]:
        score += surface["score_delta"]
        for flag in surface["flags"]:
            reasons.append(f"{flag['label']}: {', '.join(flag['keywords'][:5])}")

    org_name = normalize(notice.get("organizationName"))
    if not assistive_only and any(token in org_name for token in ["gmina", "miasto", "powiat", "osir", "mosir"]):
        score += scoring["jst_bonus"]
        reasons.append("zamawiajacy JST/OSiR")

    deadline_text = notice.get("submittingOffersDate")
    days_left = None
    if deadline_text:
        try:
            deadline = datetime.fromisoformat(deadline_text.replace("Z", "+00:00")).date()
            days_left = (deadline - today).days
            if assistive_only:
                reasons.append(f"termin ofert za {days_left} dni, bez bonusu dla samego PFU")
            elif 0 <= days_left <= 7:
                score += scoring["deadline_soon_7_days"]
                reasons.append(f"termin ofert za {days_left} dni")
            elif 0 <= days_left <= 14:
                score += scoring["deadline_soon_14_days"]
                reasons.append(f"termin ofert za {days_left} dni")
        except ValueError:
            pass

    max_score = int(scoring["max_score"])
    title = normalize(notice.get("orderObject"))
    core_title = re.search(r"\b(?:padel\w*|padla|rolb\w*|lodowisk\w*)\b", title)
    if core_title and segment_ids.intersection({"padel", "lodowiska"}) and not negative_hits:
        floor = float(scoring.get("strategic_title_min_score", 55))
        if score < floor:
            score = floor
            reasons.append("Produkt strategiczny w tytule: zachowano do weryfikacji nawet bez szczegółowych CPV.")
    if assistive_only:
        score = min(score, float(scoring.get("assistive_only_max_score", max_score)))
    score = max(0, min(max_score, round(score, 1)))
    has_excluded_surface = any(flag["status"] == "excluded" for flag in surface["flags"])
    if has_excluded_surface:
        action = "ODRZUCIĆ albo sprawdzić tylko, czy zakres obejmuje coś poza nawierzchnią."
    elif score >= 80:
        action = "PILNE: sprawdz SWZ i zdecyduj GO/NO-GO."
    elif score >= 55:
        action = "Sprawdz szczegoly i warunki udzialu."
    elif score >= 30:
        action = "Obserwuj lub odloz do przegladu tygodniowego."
    else:
        action = "Raczej szum."

    return {
        "score": score,
        "profile_version": config.get("profile_version", "legacy"),
        "scored_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "matched_segments": matched_segments,
        "positive_hits": sorted(set(positive_hits)),
        "negative_hits": sorted(set(negative_hits)),
        "surface": surface,
        "days_left": days_left,
        "reasons": reasons[:10],
        "suggested_action": action,
    }


def first_match(text: str, pattern: str) -> str | None:
    match = re.search(pattern, text, flags=re.IGNORECASE | re.DOTALL)
    if not match:
        return None
    value = re.sub(r"\s+", " ", match.group(1)).strip(" .:-")
    return value or None


def extract_notice_summary(notice: dict[str, Any]) -> dict[str, str]:
    body = strip_html(notice.get("htmlBody"))
    description = first_match(body, r"4\.2\.2\.\)\s*Kr[oó]tki opis przedmiotu zam[oó]wienia\s*(.*?)(?:4\.2\.6\.\)|4\.2\.7\.\)|4\.3\.\))")
    implementation = first_match(body, r"4\.2\.10\.\)\s*Okres realizacji zam[oó]wienia albo umowy ramowej:\s*(.*?)(?:4\.2\.11\.\)|4\.2\.13\.\)|4\.3\.\))")
    bid_bond = first_match(body, r"6\.4\.\)\s*Zamawiaj[aą]cy wymaga wadium:\s*(.*?)(?:6\.5\.\)|6\.6\.\)|SEKCJA VII)")

    if description and len(description) > 320:
        description = description[:317].rstrip() + "..."

    return {
        "description": description or "",
        "implementationTerm": implementation or "",
        "bidBond": bid_bond or "",
    }


def safe_notice(notice: dict[str, Any], match: dict[str, Any]) -> dict[str, Any]:
    tender_id = notice.get("tenderId")
    object_id = notice.get("objectId")
    item = {
        "score": match["score"],
        "profile_version": match.get("profile_version", "legacy"),
        "scored_at": match.get("scored_at"),
        "noticeNumber": notice.get("noticeNumber"),
        "bzpNumber": notice.get("bzpNumber"),
        "noticeType": notice.get("noticeType"),
        "orderType": notice.get("orderType"),
        "publicationDate": notice.get("publicationDate"),
        "submittingOffersDate": notice.get("submittingOffersDate"),
        "days_left": match["days_left"],
        "orderObject": notice.get("orderObject"),
        "cpvCode": notice.get("cpvCode"),
        "organizationName": notice.get("organizationName"),
        "organizationCity": notice.get("organizationCity"),
        "organizationProvince": notice.get("organizationProvince"),
        "tenderId": tender_id,
        "objectId": object_id,
        "matched_segments": match["matched_segments"],
        "surface": match["surface"],
        "reasons": match["reasons"],
        "suggested_action": match["suggested_action"],
        "pdfUrl": (
            "https://ezamowienia.gov.pl/mo-board/api/v1/Board/GetNoticePdfById"
            f"?noticeId={object_id}"
            if object_id
            else None
        ),
        "procedureUrl": (
            f"https://ezamowienia.gov.pl/mp-client/search/list/{tender_id}"
            if tender_id
            else None
        ),
        "noticeDetailsUrl": (
            f"https://ezamowienia.gov.pl/mo-client-board/bzp/notice-details/id/{object_id}"
            if object_id
            else None
        ),
    }
    item["summary"] = extract_notice_summary(notice)
    item["surface_status"] = surface_status(item)
    item["pfuReview"] = pfu_review_status(item)
    item["decision"] = decision_status(item)
    item["urgency"] = urgency_status(item)
    return item


def first_segment_labels(item: dict[str, Any]) -> str:
    labels = [seg["label"] for seg in item.get("matched_segments", [])]
    return ", ".join(labels) if labels else "brak"


def fmt_dt(value: str | None) -> str:
    if not value:
        return "brak"
    return value.replace("T", " ").replace("Z", "")[:16]


def sortable_ts(value: str | None, fallback: int) -> int:
    if not value:
        return fallback
    text = value.replace("Z", "+00:00")
    if "." in text:
        prefix, rest = text.split(".", 1)
        frac = rest
        suffix = ""
        if "+" in rest:
            frac, suffix = rest.split("+", 1)
            suffix = "+" + suffix
        elif "-" in rest:
            frac, suffix = rest.split("-", 1)
            suffix = "-" + suffix
        text = f"{prefix}.{frac[:6]}{suffix}"
    try:
        return int(datetime.fromisoformat(text).timestamp())
    except ValueError:
        return fallback


def priority_class(score: int | float) -> str:
    if score >= 80:
        return "hot"
    if score >= 55:
        return "warm"
    if score >= 30:
        return "watch"
    return "noise"


def surface_status(item: dict[str, Any]) -> str:
    if (item.get("surface") or {}).get("requires_scope_review"):
        return "caution"
    flags = (item.get("surface") or {}).get("flags") or []
    if any(flag.get("status") == "excluded" for flag in flags):
        return "excluded"
    if any(flag.get("status") == "preferred" for flag in flags):
        return "preferred"
    if any(flag.get("status") == "caution" for flag in flags):
        return "caution"
    return "unknown"


def pfu_review_status(item: dict[str, Any]) -> dict[str, str]:
    surface = surface_status(item)
    segments = {seg.get("id") for seg in item.get("matched_segments", [])}
    score = float(item.get("score") or 0)
    if surface in {"preferred", "excluded"}:
        return {
            "status": "resolved",
            "label": "Nawierzchnia określona",
            "reason": "Ogłoszenie zawiera sygnał materiałowy, więc PFU/SWZ nie jest potrzebne tylko do wstępnej klasyfikacji nawierzchni.",
        }
    if surface == "caution":
        return {
            "status": "needed",
            "label": "Sprawdź PFU/SWZ",
            "reason": "Ogłoszenie wskazuje nawierzchnię syntetyczną albo niejednoznaczną technologię. Trzeba potwierdzić materiał w PFU/SWZ.",
        }
    if score >= 55 or segments.intersection({"pfu_i_projektuj_wybuduj", "nawierzchnie_sportowe", "orlik_i_boisko", "padel"}):
        return {
            "status": "needed",
            "label": "PFU/SWZ do sprawdzenia",
            "reason": "Brak jasnej technologii nawierzchni w ogłoszeniu. Trzeba wejść w dokumenty postępowania.",
        }
    return {
        "status": "not_needed",
        "label": "Brak potrzeby PFU",
        "reason": "Niski priorytet albo brak segmentu nawierzchniowego.",
    }


def decision_status(item: dict[str, Any]) -> dict[str, str]:
    score = float(item.get("score") or 0)
    surface = surface_status(item)
    days_left = item.get("days_left")
    segments = {seg.get("id") for seg in item.get("matched_segments", [])}

    if days_left is not None and days_left < 0:
        return {
            "status": "ARCHIVE", "label": "Po terminie", "severity": "muted",
            "reason": "Termin składania ofert już minął. Zostaje jako wiedza historyczna.",
        }
    if surface == "excluded":
        return {
            "status": "NO-GO",
            "label": "NO-GO materiałowe",
            "severity": "danger",
            "reason": "W ogłoszeniu wskazano sztuczną trawę, poliuretan, EPDM, tartan albo inną technologię poza polipropylenem.",
        }
    if (item.get("surface") or {}).get("requires_scope_review"):
        return {
            "status": "CHECK", "label": "CHECK: sprawdź części zamówienia", "severity": "hot",
            "reason": "Materiały dotyczą różnych zastosowań. Potwierdź zakres i warunki w SWZ/PFU.",
        }
    if score >= 80 and surface == "preferred":
        return {
            "status": "GO",
            "label": "GO: sprawdzić natychmiast",
            "severity": "success",
            "reason": "Wysoki score i pasująca nawierzchnia polipropylenowa/modułowa.",
        }
    if score >= 80:
        return {
            "status": "CHECK",
            "label": "CHECK: wysoki priorytet",
            "severity": "hot",
            "reason": "Wysoki score. Trzeba sprawdzić SWZ, zakres i warunki udziału.",
        }
    if surface == "preferred" and score >= 55:
        return {
            "status": "CHECK",
            "label": "CHECK: dobry sygnał",
            "severity": "success",
            "reason": "Pasująca nawierzchnia, ale wymaga sprawdzenia zakresu i warunków.",
        }
    if "lodowiska" in segments or "padel" in segments:
        return {
            "status": "CHECK",
            "label": "CHECK: strategiczne",
            "severity": "hot",
            "reason": "Segment strategiczny dla GAMAK, nawet jeśli część danych wymaga weryfikacji.",
        }
    if score >= 55:
        return {
            "status": "WATCH",
            "label": "WATCH: do przeglądu",
            "severity": "warm",
            "reason": "Trafienie powyżej progu, ale bez jednoznacznego sygnału GO.",
        }
    return {
        "status": "LOW",
        "label": "Niski priorytet",
        "severity": "muted",
        "reason": "Słaby sygnał biznesowy albo zbyt dużo szumu.",
    }


def urgency_status(item: dict[str, Any]) -> dict[str, str]:
    days_left = item.get("days_left")
    if days_left is None:
        return {"level": "unknown", "label": "Brak terminu"}
    if days_left < 0:
        return {"level": "archive", "label": "Po terminie"}
    if days_left <= 3:
        return {"level": "critical", "label": f"{days_left} dni"}
    if days_left <= 7:
        return {"level": "soon", "label": f"{days_left} dni"}
    if days_left <= 14:
        return {"level": "normal", "label": f"{days_left} dni"}
    return {"level": "later", "label": f"{days_left} dni"}


def surface_badges(item: dict[str, Any]) -> str:
    surface = item.get("surface") or {}
    flags = surface.get("flags") or []
    if not flags:
        return f"<span class=\"badge neutral\">{html.escape(surface.get('summary') or 'Brak danych')}</span>"
    badges = []
    for flag in flags:
        status = flag.get("status", "neutral")
        keywords = ", ".join(flag.get("keywords", [])[:3])
        label = flag.get("label", status)
        badges.append(
            f"<span class=\"badge {html.escape(status)}\">{html.escape(label)}"
            f"<small>{html.escape(keywords)}</small></span>"
        )
    return "".join(badges)


def write_html_dashboard(results: list[dict[str, Any]], start: date, end: date, min_score: int, base: str) -> dict[str, Path]:
    html_path = REPORTS_DIR / f"{base}.html"
    latest_path = REPORTS_DIR / "radar_przetargow.html"
    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M")
    urgent = len([item for item in results if item["score"] >= 80])
    near_deadline = len([item for item in results if item.get("days_left") is not None and 0 <= item["days_left"] <= 7])
    segment_counts = summary_by_segment(results)
    decision_counts: dict[str, int] = defaultdict(int)
    surface_counts: dict[str, int] = defaultdict(int)
    for item in results:
        decision_counts[(item.get("decision") or {}).get("status", "UNKNOWN")] += 1
        surface_counts[item.get("surface_status") or surface_status(item)] += 1
    results_json = json.dumps(results, ensure_ascii=False).replace("</", "<\\/")

    segment_cards = "\n".join(
        f"<div class=\"metric\"><b>{html.escape(label)}</b><span>{count}</span></div>"
        for label, count in segment_counts.items()
    )
    rows = []
    for item in results:
        score = item["score"]
        cls = priority_class(score)
        decision = item.get("decision") or decision_status(item)
        urgency = item.get("urgency") or urgency_status(item)
        search_text = " ".join(
            [
                str(item.get("orderObject") or ""),
                str(item.get("organizationName") or ""),
                str(item.get("organizationCity") or ""),
                first_segment_labels(item),
                " ".join(item.get("positive_hits") or []),
                " ".join(item.get("negative_hits") or []),
            ]
        ).lower()
        pdf = item.get("pdfUrl")
        procedure = item.get("procedureUrl")
        notice_details = item.get("noticeDetailsUrl")
        pfu = item.get("pfuReview") or pfu_review_status(item)
        link = (
            f"<a class=\"btn\" href=\"{html.escape(pdf)}\" target=\"_blank\" rel=\"noopener\">PDF og&#322;oszenia</a>"
            if pdf
            else "<span class=\"muted\">Brak PDF</span>"
        )
        if procedure:
            link += f"<a class=\"btn\" href=\"{html.escape(procedure)}\" target=\"_blank\" rel=\"noopener\">Post&#281;powanie</a>"
        elif notice_details:
            link += f"<a class=\"btn\" href=\"{html.escape(notice_details)}\" target=\"_blank\" rel=\"noopener\">Og&#322;oszenie</a>"
        if item.get("tenderId"):
            link += (
                f"<button class=\"btn pfu-probe-btn\" type=\"button\" "
                f"data-tender-id=\"{html.escape(item.get('tenderId') or '')}\">Sprawd&#378; PFU</button>"
            )
        pfu_badge = (
            f"<span class=\"badge caution\">{html.escape(pfu.get('label', 'PFU/SWZ'))}"
            f"<small>{html.escape(pfu.get('reason', ''))}</small></span>"
            if pfu.get("status") == "needed"
            else f"<span class=\"badge neutral\">{html.escape(pfu.get('label', 'PFU/SWZ'))}</span>"
        )
        reasons = "".join(f"<li>{html.escape(reason)}</li>" for reason in item.get("reasons", [])[:5])
        publication_ts = sortable_ts(item.get("publicationDate"), 0)
        raw_days_left = item.get("days_left")
        deadline_sort = raw_days_left if raw_days_left is not None and raw_days_left >= 0 else 99998 if raw_days_left is not None else 99999
        rows.append(
            f"""
            <tr class="{cls}" data-decision="{html.escape(decision.get("status", ""))}" data-surface="{html.escape(item.get("surface_status") or surface_status(item))}" data-search="{html.escape(search_text)}" data-score="{score}" data-publication="{publication_ts}" data-deadline="{deadline_sort}" data-title="{html.escape(str(item.get("orderObject") or "").lower())}">
              <td><span class="score">{score}</span></td>
              <td>
                <strong>{html.escape(item.get("orderObject") or "Bez nazwy")}</strong>
                <div class="decision {html.escape(decision.get("severity", "muted"))}">{html.escape(decision.get("label", "brak"))}</div>
                <div class="muted">{html.escape(decision.get("reason", ""))}</div>
                <ul>{reasons}</ul>
              </td>
              <td>{html.escape(item.get("organizationName") or "brak")}<br><span class="muted">{html.escape(item.get("organizationCity") or "brak miasta")}</span></td>
              <td>{html.escape(first_segment_labels(item))}</td>
              <td>{surface_badges(item)}</td>
              <td>{pfu_badge}</td>
              <td>{html.escape(fmt_dt(item.get("publicationDate")))}</td>
              <td>{html.escape(fmt_dt(item.get("submittingOffersDate")))}<br><span class="urgency {html.escape(urgency.get("level", "unknown"))}">{html.escape(urgency.get("label", "Brak terminu"))}</span></td>
              <td>{html.escape(item.get("suggested_action") or "brak")}</td>
              <td>{link}</td>
            </tr>
            """
        )

    body_rows = "\n".join(rows) if rows else """
      <tr>
        <td colspan="10" class="empty">Brak trafien powyzej progu.</td>
      </tr>
    """
    doc = f"""<!doctype html>
<html lang="pl">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Radar przetarg&#243;w GAMAK</title>
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@400;500;600;700;800;900&display=swap" rel="stylesheet">
  <style>
    :root {{
      --bg: #05070a;
      --panel: rgba(20, 20, 20, 0.84);
      --text: #f7fbff;
      --muted: #8f9baa;
      --line: rgba(255, 255, 255, 0.09);
      --primary: #08ACF2;
      --hot: #ff4d4d;
      --warm: #f5b84b;
      --watch: #58a6ff;
      --ok: #35d07f;
    }}
    * {{ box-sizing: border-box; }}
    body {{
      margin: 0;
      font-family: Montserrat, Arial, sans-serif;
      background:
        linear-gradient(180deg, rgba(5, 7, 10, 0.82), #05070a 370px),
        url("{GAMAK_HERO_URL}") center top / cover no-repeat fixed,
        var(--bg);
      color: var(--text);
      line-height: 1.35;
      min-height: 100vh;
    }}
    header {{
      padding: 22px 32px 18px;
      background: rgba(10, 10, 10, 0.78);
      border-bottom: 1px solid var(--line);
      backdrop-filter: blur(22px);
      position: sticky;
      top: 0;
      z-index: 10;
    }}
    .topbar {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 18px;
      max-width: 1680px;
      margin: 0 auto;
    }}
    .brand {{
      display: flex;
      align-items: center;
      gap: 16px;
      min-width: 0;
    }}
    .brand img {{
      width: 118px;
      height: auto;
      filter: drop-shadow(0 12px 28px rgba(8, 172, 242, 0.24));
    }}
    .eyebrow {{
      margin: 0 0 5px;
      color: var(--primary);
      font-size: 11px;
      font-weight: 800;
      letter-spacing: 0.16em;
      text-transform: uppercase;
    }}
    h1 {{
      margin: 0;
      font-size: clamp(24px, 3vw, 42px);
      line-height: 1;
      letter-spacing: 0;
      font-weight: 900;
    }}
    .sub {{
      color: var(--muted);
      font-size: 13px;
      font-weight: 600;
      text-align: right;
    }}
    .pulse {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      margin-bottom: 8px;
      padding: 8px 12px;
      border: 1px solid rgba(8, 172, 242, 0.32);
      border-radius: 999px;
      background: rgba(8, 172, 242, 0.08);
      color: #dff7ff;
      white-space: nowrap;
    }}
    .pulse::before {{
      content: "";
      width: 8px;
      height: 8px;
      border-radius: 999px;
      background: var(--ok);
      box-shadow: 0 0 18px var(--ok);
    }}
    main {{ max-width: 1680px; margin: 0 auto; padding: 26px 32px 44px; }}
    .metrics {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
      gap: 14px;
      margin-bottom: 18px;
    }}
    .metric {{
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 16px;
      min-height: 94px;
      box-shadow: 0 20px 60px rgba(0, 0, 0, 0.28);
      backdrop-filter: blur(18px);
    }}
    .metric b {{ display: block; font-size: 11px; color: var(--muted); margin-bottom: 10px; text-transform: uppercase; letter-spacing: 0.12em; }}
    .metric span {{ display: block; font-size: 30px; font-weight: 900; color: #fff; }}
    .toolbar {{
      display: grid;
      grid-template-columns: minmax(240px, 1fr) repeat(2, minmax(160px, 220px));
      gap: 12px;
      margin: 0 0 18px;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 14px;
      box-shadow: 0 20px 60px rgba(0, 0, 0, 0.22);
      backdrop-filter: blur(18px);
    }}
    input, select {{
      width: 100%;
      min-height: 42px;
      border: 1px solid var(--line);
      border-radius: 12px;
      background: rgba(255, 255, 255, 0.07);
      color: var(--text);
      padding: 0 12px;
      font: inherit;
      font-size: 13px;
      outline: none;
    }}
    .radar-actions {{
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin: 0 0 18px;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 16px;
      padding: 14px;
      box-shadow: 0 20px 60px rgba(0, 0, 0, 0.22);
      backdrop-filter: blur(18px);
    }}
    .refresh-btn {{
      border: 0;
      border-radius: 12px;
      min-height: 42px;
      padding: 0 16px;
      background: linear-gradient(135deg, var(--primary), #56d7ff);
      color: #041018;
      font: inherit;
      font-size: 13px;
      font-weight: 900;
      cursor: pointer;
      box-shadow: 0 0 24px rgba(8, 172, 242, 0.24);
      white-space: nowrap;
    }}
    .refresh-btn:disabled {{ cursor: wait; opacity: .62; }}
    .refresh-status {{ color: var(--muted); font-size: 12px; font-weight: 700; }}
    .server-warning {{
      display: none;
      margin: 0 0 18px;
      padding: 14px;
      border: 1px solid rgba(245, 184, 75, .36);
      border-radius: 16px;
      background: rgba(245, 184, 75, .12);
      color: #ffe3a3;
      font-size: 13px;
      font-weight: 700;
    }}
    option {{ color: #101828; }}
    .table-wrap {{
      overflow-x: auto;
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 18px;
      box-shadow: 0 24px 80px rgba(0, 0, 0, 0.42);
      backdrop-filter: blur(18px);
    }}
    table {{
      width: 100%;
      border-collapse: collapse;
      min-width: 1320px;
    }}
    th, td {{
      padding: 14px;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
      text-align: left;
      font-size: 12px;
    }}
    th {{
      background: rgba(255, 255, 255, 0.045);
      color: #c6d0dc;
      position: sticky;
      top: 0;
      z-index: 1;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      font-size: 10px;
    }}
    th.sortable {{ cursor: pointer; user-select: none; }}
    th.sortable::after {{ content: " ↕"; color: var(--muted); font-weight: 900; }}
    th.sortable.active::after {{ content: " " attr(data-sort-mark); color: var(--primary); }}
    tr.hot td:first-child {{ border-left: 6px solid var(--hot); }}
    tr.warm td:first-child {{ border-left: 6px solid var(--warm); }}
    tr.watch td:first-child {{ border-left: 6px solid var(--watch); }}
    tr.noise td:first-child {{ border-left: 6px solid var(--muted); }}
    .score {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 48px;
      height: 36px;
      border-radius: 10px;
      background: linear-gradient(135deg, var(--primary), #56d7ff);
      color: #041018;
      font-weight: 900;
      box-shadow: 0 0 26px rgba(8, 172, 242, 0.28);
    }}
    .decision {{
      width: fit-content;
      max-width: 100%;
      margin: 8px 0 6px;
      padding: 7px 9px;
      border-radius: 10px;
      border: 1px solid var(--line);
      font-size: 11px;
      font-weight: 900;
      text-transform: uppercase;
      letter-spacing: 0.05em;
    }}
    .decision.success {{ color: var(--ok); background: rgba(53, 208, 127, .12); border-color: rgba(53, 208, 127, .34); }}
    .decision.hot {{ color: var(--hot); background: rgba(255, 77, 77, .12); border-color: rgba(255, 77, 77, .38); }}
    .decision.warm {{ color: var(--warm); background: rgba(245, 184, 75, .13); border-color: rgba(245, 184, 75, .36); }}
    .decision.danger {{ color: var(--hot); background: rgba(255, 77, 77, .16); border-color: rgba(255, 77, 77, .44); }}
    .decision.muted {{ color: var(--muted); background: rgba(255,255,255,.045); }}
    .urgency {{
      display: inline-flex;
      margin-top: 5px;
      padding: 5px 8px;
      border-radius: 999px;
      border: 1px solid var(--line);
      font-size: 11px;
      font-weight: 900;
    }}
    .urgency.critical {{ color: var(--hot); border-color: rgba(255,77,77,.4); background: rgba(255,77,77,.12); }}
    .urgency.soon {{ color: var(--warm); border-color: rgba(245,184,75,.36); background: rgba(245,184,75,.13); }}
    .urgency.normal, .urgency.later {{ color: #dff7ff; border-color: rgba(8,172,242,.28); background: rgba(8,172,242,.08); }}
    .urgency.archive, .urgency.unknown {{ color: var(--muted); background: rgba(255,255,255,.04); }}
    strong {{ color: #ffffff; font-weight: 800; }}
    ul {{ margin: 8px 0 0; padding-left: 18px; color: #aeb8c5; }}
    .muted {{ color: var(--muted); font-size: 12px; }}
    .btn {{
      display: inline-block;
      padding: 9px 12px;
      border: 0;
      border-radius: 10px;
      background: var(--primary);
      color: #041018;
      text-decoration: none;
      white-space: nowrap;
      font-weight: 900;
      box-shadow: 0 0 24px rgba(8, 172, 242, 0.24);
      cursor: pointer;
      font: inherit;
      font-size: 12px;
      margin: 0 4px 4px 0;
    }}
    .pfu-probe-result {{ display: block; margin-top: 8px; color: var(--muted); font-size: 12px; font-weight: 700; }}
    .badge {{
      display: block;
      width: fit-content;
      max-width: 260px;
      margin-bottom: 6px;
      padding: 7px 9px;
      border-radius: 10px;
      font-weight: 800;
      font-size: 12px;
      border: 1px solid var(--line);
      background: rgba(255, 255, 255, 0.055);
      color: #dbe7f2;
    }}
    .badge small {{
      display: block;
      margin-top: 3px;
      font-weight: 400;
      color: #aeb8c5;
    }}
    .badge.excluded {{
      background: rgba(255, 77, 77, 0.12);
      color: var(--hot);
      border-color: rgba(255, 77, 77, 0.38);
    }}
    .badge.preferred {{
      background: rgba(53, 208, 127, 0.12);
      color: var(--ok);
      border-color: rgba(53, 208, 127, 0.34);
    }}
    .badge.caution {{
      background: rgba(245, 184, 75, 0.13);
      color: var(--warm);
      border-color: rgba(245, 184, 75, 0.36);
    }}
    .badge.neutral {{
      background: rgba(255, 255, 255, 0.045);
      color: var(--muted);
    }}
    .empty {{ text-align: center; padding: 36px; color: var(--muted); }}
    footer {{ margin-top: 14px; color: var(--muted); font-size: 12px; }}
    @media (max-width: 760px) {{
      header, main {{ padding-left: 16px; padding-right: 16px; }}
      .topbar {{ align-items: flex-start; flex-direction: column; }}
      .sub {{ text-align: left; }}
      h1 {{ font-size: 22px; }}
    }}
  </style>
</head>
<body>
  <header>
    <div class="topbar">
      <div class="brand">
        <img src="{GAMAK_LOGO_URL}" alt="GAMAK">
        <div>
          <p class="eyebrow">public procurement intelligence</p>
          <h1>Radar przetarg&#243;w</h1>
        </div>
      </div>
      <div class="sub">
        <div class="pulse">System aktywny</div><br>
        Zakres: {start.isoformat()} - {end.isoformat()} | pr&#243;g: {min_score}/100 | {generated_at}
      </div>
    </div>
  </header>
  <main>
    <section class="metrics">
      <div class="metric"><b>Trafienia</b><span>{len(results)}</span></div>
      <div class="metric"><b>GO</b><span>{decision_counts.get("GO", 0)}</span></div>
      <div class="metric"><b>CHECK</b><span>{decision_counts.get("CHECK", 0)}</span></div>
      <div class="metric"><b>NO-GO</b><span>{decision_counts.get("NO-GO", 0)}</span></div>
      <div class="metric"><b>Pilne 80+</b><span>{urgent}</span></div>
      <div class="metric"><b>Termin do 7 dni</b><span>{near_deadline}</span></div>
      <div class="metric"><b>Polipropylen/moduł</b><span>{surface_counts.get("preferred", 0)}</span></div>
      {segment_cards}
    </section>
    <section id="serverWarning" class="server-warning">
      Ten plik jest otwarty bez lokalnego serwera. Przycisk pobierania zadziała po wejściu przez:
      <strong id="serverUrl">http://localhost:8010/projekty/autofirma/przetargi/reports/radar_przetargow.html</strong>
    </section>
    <section class="radar-actions" aria-label="Odświeżanie radaru">
      <div>
        <strong>Pobierz najnowsze interesujące przetargi</strong><br>
        <span class="muted">Uruchamia lokalnie radar BZP, generuje nowy raport i przeładowuje ten widok.</span>
      </div>
      <button id="refreshRadarBtn" class="refresh-btn" type="button">Pobierz najnowsze</button>
      <button id="syncCrmBtn" class="refresh-btn" type="button">Synchronizuj z CRM</button>
      <button id="mailReportNewBtn" class="refresh-btn" type="button">Raport nowe</button>
      <button id="mailReportVisibleBtn" class="refresh-btn" type="button">Raport widoczne</button>
      <span id="refreshRadarStatus" class="refresh-status"></span>
    </section>
    <section class="toolbar" aria-label="Filtry radaru">
      <input id="q" type="search" placeholder="Szukaj: gmina, lodowisko, Orlik, padel, miasto...">
      <select id="decisionFilter">
        <option value="">Wszystkie decyzje</option>
        <option value="GO">GO</option>
        <option value="CHECK">CHECK</option>
        <option value="WATCH">WATCH</option>
        <option value="NO-GO">NO-GO</option>
        <option value="ARCHIVE">Po terminie</option>
      </select>
      <select id="surfaceFilter">
        <option value="">Każda nawierzchnia</option>
        <option value="preferred">Polipropylen/modułowa</option>
        <option value="excluded">Odrzucona materiałowo</option>
        <option value="caution">Do sprawdzenia</option>
        <option value="unknown">Brak danych</option>
      </select>
    </section>
    <section class="table-wrap">
      <table>
        <thead>
          <tr>
            <th class="sortable" data-sort="score" data-default-dir="desc" data-sort-mark="↓">Score</th>
            <th>Przetarg</th>
            <th>Zamawiaj&#261;cy</th>
            <th>Segment</th>
            <th>Nawierzchnia</th>
            <th>PFU/SWZ</th>
            <th class="sortable" data-sort="publication" data-default-dir="desc" data-sort-mark="↓">Publikacja</th>
            <th class="sortable" data-sort="deadline" data-default-dir="asc" data-sort-mark="↑">Termin ofert</th>
            <th>Akcja</th>
            <th>Link</th>
          </tr>
        </thead>
        <tbody>
          {body_rows}
        </tbody>
      </table>
    </section>
    <footer>
      Lokalny widok roboczy. &#377;r&#243;d&#322;o: publiczne API BZP/e-Zam&#243;wienia. Zapis do CRM dzia&#322;a tylko lokalnie przez IndexedDB, bez wysy&#322;ki i bez sekret&#243;w.
    </footer>
  </main>
  <script>
    const RADAR_RESULTS = {results_json};
    const q = document.getElementById('q');
    const decisionFilter = document.getElementById('decisionFilter');
    const surfaceFilter = document.getElementById('surfaceFilter');
    const refreshBtn = document.getElementById('refreshRadarBtn');
    const syncCrmBtn = document.getElementById('syncCrmBtn');
    const mailReportNewBtn = document.getElementById('mailReportNewBtn');
    const mailReportVisibleBtn = document.getElementById('mailReportVisibleBtn');
    const refreshStatus = document.getElementById('refreshRadarStatus');
    const serverWarning = document.getElementById('serverWarning');
    const serverUrl = document.getElementById('serverUrl');
    const tbody = document.querySelector('tbody');
    const sortableHeaders = Array.from(document.querySelectorAll('th.sortable'));
    const rows = Array.from(document.querySelectorAll('tbody tr[data-search]'));
    let currentSort = {{ key: 'publication', dir: 'desc' }};
    const radarPath = '/projekty/autofirma/przetargi/reports/radar_przetargow.html';
    if (window.location.protocol !== 'file:') {{
      serverUrl.textContent = window.location.origin + radarPath;
    }}
    if (window.location.protocol === 'file:') {{
      serverWarning.style.display = 'block';
      refreshStatus.textContent = 'Otwórz radar przez localhost, nie jako plik z dysku.';
    }}
    function applyFilters() {{
      const text = (q.value || '').trim().toLowerCase();
      const decision = decisionFilter.value;
      const surface = surfaceFilter.value;
      rows.forEach(row => {{
        const okText = !text || row.dataset.search.includes(text);
        const okDecision = !decision || row.dataset.decision === decision;
        const okSurface = !surface || row.dataset.surface === surface;
        row.style.display = okText && okDecision && okSurface ? '' : 'none';
      }});
    }}
    function sortRows(key, dir) {{
      currentSort = {{ key, dir }};
      sortableHeaders.forEach(th => {{
        const active = th.dataset.sort === key;
        th.classList.toggle('active', active);
        th.dataset.sortMark = active ? (dir === 'asc' ? '↑' : '↓') : '↕';
      }});
      const multiplier = dir === 'asc' ? 1 : -1;
      const sorted = [...rows].sort((a, b) => {{
        let av;
        let bv;
        if (key === 'title') {{
          av = a.dataset.title || '';
          bv = b.dataset.title || '';
          return av.localeCompare(bv, 'pl') * multiplier;
        }}
        av = Number(a.dataset[key] || 0);
        bv = Number(b.dataset[key] || 0);
        if (av === bv) {{
          const ap = Number(a.dataset.publication || 0);
          const bp = Number(b.dataset.publication || 0);
          return (bp - ap);
        }}
        return (av - bv) * multiplier;
      }});
      sorted.forEach(row => tbody.appendChild(row));
      applyFilters();
    }}
    function systemType(title, segment, surface, pfu) {{
      const text = `${{title}} ${{segment}} ${{surface}} ${{pfu}}`.toLowerCase();
      if (text.includes('lodowisk')) {{
        if (text.includes('mobiln') || text.includes('moduł') || text.includes('modul')) return 'lodowisko mobilne/modułowe';
        if (text.includes('zadaszon')) return 'zadaszone lodowisko';
        if (text.includes('kryt')) return 'kryte lodowisko';
        if (text.includes('modernizacja')) return 'modernizacja lodowiska';
        return 'lodowisko';
      }}
      if (text.includes('padel') || text.includes('padl')) return 'kort do padla';
      if (text.includes('orlik')) return 'Orlik / kompleks boisk';
      if (text.includes('boisk')) return 'boisko / nawierzchnia sportowa';
      if (text.includes('nawierzch')) return 'nawierzchnia sportowa';
      if (text.includes('rentale') || text.includes('wyposaż') || text.includes('wyposaz') || text.includes('łyż') || text.includes('lyz')) return 'wyposażenie / rentale sportowe';
      return 'do weryfikacji';
    }}
    function rowText(row, index) {{
      const cells = Array.from(row.querySelectorAll('td')).map(td => td.innerText.replace(/\\s+\\n/g, '\\n').trim());
      const title = (cells[1] || '').split('\\n')[0] || 'Bez nazwy';
      const orderer = (cells[2] || '').replace(/\\n/g, ', ');
      const segment = cells[3] || 'brak';
      const surface = cells[4] || 'Brak danych';
      const pfu = cells[5] || 'PFU/SWZ: brak danych';
      const publication = cells[6] || 'brak';
      const deadline = cells[7] || 'brak';
      const action = cells[8] || 'brak';
      const link = row.querySelector('a[href]')?.href || 'brak linku';
      return [
        `${{index}}. ${{title}}`,
        `   Zamawiający: ${{orderer || 'brak'}}`,
        `   Typ/system: ${{systemType(title, segment, surface, pfu)}}`,
        `   Segment: ${{segment}}`,
        `   Nawierzchnia/technologia: ${{surface}}; PFU/SWZ: ${{pfu}}`,
        `   Publikacja: ${{publication}}; termin ofert: ${{deadline}}`,
        `   Akcja: ${{action}}`,
        `   Link: ${{link}}`,
      ].join('\\n');
    }}
    function rowTextV2(row, index) {{
      const cells = Array.from(row.children).map(td => td.innerText.trim().replace(/\\s+/g, ' '));
      const title = row.children[1]?.querySelector('strong')?.innerText?.trim() || cells[1] || 'Bez nazwy';
      const orderer = cells[2] || 'brak';
      const segment = cells[3] || 'brak';
      const surface = cells[4] || 'Brak danych';
      const pfu = cells[5] || 'PFU/SWZ: brak danych';
      const deadline = cells[7] || 'brak';
      const action = cells[8] || 'brak';
      const link = row.querySelector('a[href]')?.href || 'brak linku';
      const score = row.dataset.score || 'brak';
      const scoreLabel = Number(score) >= 80 ? `${{score}}/100 - wysoki priorytet` : Number(score) >= 55 ? `${{score}}/100 - interesujace, do sprawdzenia` : `${{score}}/100 - obserwowac`;
      return [
        `${{index}}. ${{title}}`,
        '',
        `Zamawiajacy: ${{orderer || 'brak'}}`,
        '',
        `Dotyczy: ${{systemType(title, segment, surface, pfu)}} - ${{title}}`,
        '',
        'Wadium: Brak danych w widoku radaru - sprawdz SWZ/PDF',
        '',
        'Termin realizacji: Brak danych w widoku radaru - sprawdz SWZ/PDF',
        '',
        `Termin skladania ofert: ${{deadline}}`,
        '',
        `Link: ${{link}}`,
        '',
        `Ocena radaru: ${{scoreLabel}}`,
        `Status roboczy: ${{action}}; PFU/SWZ: ${{pfu}}`,
      ].join('\\n');
    }}
    function nowISO() {{
      return new Date().toISOString();
    }}
    function tenderId(item) {{
      return item.objectId || item.noticeNumber || item.bzpNumber || item.id || item.tenderId || `${{item.orderObject || 'przetarg'}}-${{item.publicationDate || ''}}`;
    }}
    function openCrmDb() {{
      return new Promise((resolve, reject) => {{
        if (!window.indexedDB) {{
          reject(new Error('Przegladarka nie udostepnia IndexedDB.'));
          return;
        }}
        const request = indexedDB.open('gamak-crm', 4);
        const timeoutId = setTimeout(() => reject(new Error('IndexedDB jest zablokowany przez inna karte CRM. Zamknij stare karty CRM i sprobuj ponownie.')), 10000);
        request.onerror = () => {{
          clearTimeout(timeoutId);
          reject(request.error || new Error('Nie udalo sie otworzyc bazy CRM.'));
        }};
        request.onblocked = () => {{
          clearTimeout(timeoutId);
          reject(new Error('IndexedDB jest zablokowany przez inna karte CRM.'));
        }};
        request.onupgradeneeded = event => {{
          const db = event.target.result;
          if (!db.objectStoreNames.contains('contacts')) {{
            const store = db.createObjectStore('contacts', {{ keyPath: 'id' }});
            store.createIndex('email', 'email', {{ unique: false }});
            store.createIndex('category', 'category', {{ unique: false }});
            store.createIndex('company', 'company', {{ unique: false }});
            store.createIndex('lastSeen', 'lastSeen', {{ unique: false }});
          }}
          if (!db.objectStoreNames.contains('companies')) {{
            const store = db.createObjectStore('companies', {{ keyPath: 'id' }});
            store.createIndex('name', 'name', {{ unique: false }});
            store.createIndex('type', 'type', {{ unique: false }});
          }}
          if (!db.objectStoreNames.contains('deals')) {{
            const store = db.createObjectStore('deals', {{ keyPath: 'id' }});
            store.createIndex('stage', 'stage', {{ unique: false }});
            store.createIndex('status', 'status', {{ unique: false }});
            store.createIndex('dueDate', 'dueDate', {{ unique: false }});
            store.createIndex('pipelineId', 'pipelineId', {{ unique: false }});
          }}
          if (!db.objectStoreNames.contains('tasks')) {{
            const store = db.createObjectStore('tasks', {{ keyPath: 'id' }});
            store.createIndex('status', 'status', {{ unique: false }});
            store.createIndex('dueDate', 'dueDate', {{ unique: false }});
          }}
          if (!db.objectStoreNames.contains('activities')) {{
            const store = db.createObjectStore('activities', {{ keyPath: 'id' }});
            store.createIndex('contactId', 'contactId', {{ unique: false }});
            store.createIndex('dealId', 'dealId', {{ unique: false }});
            store.createIndex('date', 'date', {{ unique: false }});
          }}
          if (!db.objectStoreNames.contains('settings')) {{
            db.createObjectStore('settings', {{ keyPath: 'key' }});
          }}
          if (!db.objectStoreNames.contains('pipelines')) {{
            db.createObjectStore('pipelines', {{ keyPath: 'id' }});
          }}
          if (!db.objectStoreNames.contains('savedViews')) {{
            db.createObjectStore('savedViews', {{ keyPath: 'id' }});
          }}
          if (!db.objectStoreNames.contains('customFields')) {{
            const store = db.createObjectStore('customFields', {{ keyPath: 'id' }});
            store.createIndex('entity', 'entity', {{ unique: false }});
          }}
          if (!db.objectStoreNames.contains('signals')) {{
            const store = db.createObjectStore('signals', {{ keyPath: 'id' }});
            store.createIndex('status', 'status', {{ unique: false }});
            store.createIndex('priority', 'priority', {{ unique: false }});
            store.createIndex('createdAt', 'createdAt', {{ unique: false }});
          }}
          if (!db.objectStoreNames.contains('tenders')) {{
            const store = db.createObjectStore('tenders', {{ keyPath: 'id' }});
            store.createIndex('objectId', 'objectId', {{ unique: false }});
            store.createIndex('score', 'score', {{ unique: false }});
            store.createIndex('publicationDate', 'publicationDate', {{ unique: false }});
            store.createIndex('submittingOffersDate', 'submittingOffersDate', {{ unique: false }});
            store.createIndex('crmStatus', 'crmStatus', {{ unique: false }});
          }}
        }};
        request.onsuccess = () => {{
          clearTimeout(timeoutId);
          resolve(request.result);
        }};
      }});
    }}
    function dbGet(db, id) {{
      return new Promise((resolve, reject) => {{
        const request = db.transaction('tenders', 'readonly').objectStore('tenders').get(id);
        request.onsuccess = () => resolve(request.result || null);
        request.onerror = () => reject(request.error);
      }});
    }}
    function dbPut(db, item) {{
      return new Promise((resolve, reject) => {{
        const tx = db.transaction('tenders', 'readwrite');
        const request = tx.objectStore('tenders').put(JSON.parse(JSON.stringify(item)));
        request.onsuccess = () => resolve(item);
        request.onerror = () => reject(request.error);
      }});
    }}
    function normalizeTenderForCrm(raw, old = null) {{
      const id = tenderId(raw);
      const procedureUrl = raw.procedureUrl || (raw.tenderId ? `https://ezamowienia.gov.pl/mp-client/search/list/${{raw.tenderId}}` : '');
      const noticeDetailsUrl = raw.noticeDetailsUrl || (raw.objectId ? `https://ezamowienia.gov.pl/mo-client-board/bzp/notice-details/id/${{raw.objectId}}` : '');
      const item = {{
        ...raw,
        id,
        procedureUrl,
        noticeDetailsUrl,
        crmStatus: raw.crmStatus || 'new',
        importedAt: raw.importedAt || nowISO(),
        updatedAt: nowISO(),
      }};
      if (old) {{
        [
          'crmStatus',
          'reviewedAt',
          'dealId',
          'pfuScan',
          'reportedAt',
          'lastReportedAt',
          'reportBatchId',
          'reportHistory',
          'notes',
          'crmNotes',
          'createdAt',
          'importedAt',
        ].forEach(key => {{
          if (old[key] !== undefined && old[key] !== null && old[key] !== '') item[key] = old[key];
        }});
      }}
      return item;
    }}
    async function syncItemsToCrm(items, options = {{}}) {{
      if (window.location.protocol === 'file:') {{
        throw new Error('Otworz radar przez localhost, nie jako plik z dysku.');
      }}
      const db = await openCrmDb();
      let count = 0;
      try {{
        for (const raw of items || []) {{
          const id = tenderId(raw);
          const old = await dbGet(db, id);
          await dbPut(db, normalizeTenderForCrm(raw, old));
          count += 1;
        }}
      }} finally {{
        db.close();
      }}
      if (!options.silent) {{
        refreshStatus.textContent = `Zsynchronizowano z CRM: ${{count}} pozycji. Otworz zakladke Przetargi w CRM albo odswiez ja, jesli byla juz otwarta.`;
      }}
      return count;
    }}
    async function copyText(text) {{
      if (navigator.clipboard && window.isSecureContext) {{
        await navigator.clipboard.writeText(text);
        return;
      }}
      const textarea = document.createElement('textarea');
      textarea.value = text;
      textarea.setAttribute('readonly', '');
      textarea.style.position = 'fixed';
      textarea.style.left = '-9999px';
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      textarea.remove();
    }}
    function downloadText(filename, text) {{
      const blob = new Blob([text], {{ type: 'text/plain' }});
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename;
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    }}
    function reportStore() {{
      try {{
        return JSON.parse(localStorage.getItem('gamakTenderReportedKeys') || '[]');
      }} catch (err) {{
        return [];
      }}
    }}
    function setReportStore(keys) {{
      localStorage.setItem('gamakTenderReportedKeys', JSON.stringify([...new Set(keys)]));
    }}
    function reportKey(row) {{
      return `${{row.dataset.title || ''}}|${{row.children[2]?.innerText || ''}}|${{row.children[6]?.innerText || ''}}`;
    }}
    async function generateMailReport(mode = 'new') {{
      applyFilters();
      const reported = reportStore();
      const allVisibleRows = rows.filter(row => row.style.display !== 'none');
      const visibleRows = (mode === 'visible'
        ? allVisibleRows
        : allVisibleRows.filter(row => !reported.includes(reportKey(row)))
      ).slice(0, 40);
      const today = new Date().toISOString().split('T')[0];
      const urgent = visibleRows.filter(row => Number(row.dataset.score || 0) >= 80).length;
      const pfuNeeded = visibleRows.filter(row => (row.children[5]?.innerText || '').toLowerCase().includes('sprawd')).length;
      const subject = mode === 'visible'
        ? `Przetargi GAMAK - raport ${{today}}`
        : `Przetargi GAMAK - nowe tematy ${{today}}`;
      const lines = [
        `Temat: ${{subject}}`,
        '',
        'Cześć,',
        '',
        mode === 'visible'
          ? `Poniżej krótki raport z radaru przetargów GAMAK na ${{today}}.`
          : `Poniżej nowe przetargi z radaru GAMAK, których nie było jeszcze w poprzednich raportach z tego widoku.`,
        `Widoczne po aktualnych filtrach: ${{visibleRows.length}}. Pilne 80+: ${{urgent}}. Do sprawdzenia PFU/SWZ: ${{pfuNeeded}}.`,
        '',
      ];
      if (!visibleRows.length) {{
        lines.push(mode === 'visible'
          ? 'Na ten moment radar nie pokazuje pasujących przetargów po aktualnych filtrach.'
          : 'Na ten moment nie ma nowych, niezaraportowanych przetargów po aktualnych filtrach.');
      }} else {{
        lines.push('Najważniejsze postępowania:');
        lines.push('');
        lines.push('🔔 Interesujące Przetargi');
        lines.push('');
        visibleRows.forEach((row, index) => lines.push(rowTextV2(row, index + 1), ''));
      }}
      lines.push('Proponowany następny krok: sprawdzić pozycje oznaczone jako CHECK/PFU i zdecydować GO / NO-GO.');
      lines.push('');
      lines.push('Raport wygenerowany lokalnie z radaru przetargów GAMAK. Bez automatycznej wysyłki.');
      lines.push('');
      lines.push('Jak czytac ocene radaru: score 80-100 = wysoki priorytet, 55-79 = interesujace do sprawdzenia, ponizej 55 zwykle odpada. Score powstaje z tytulu, CPV, zamawiajacego, terminu ofert, technologii nawierzchni i slow wykluczajacych.');
      const report = lines.join('\\n');
      try {{
        await copyText(report);
        refreshStatus.textContent = 'Raport mailowy skopiowany do schowka i zapisany jako TXT.';
      }} catch (err) {{
        refreshStatus.textContent = 'Nie udało się skopiować raportu, zapisuję plik TXT.';
      }}
      downloadText(`gamak-raport-przetargi-mail-${{mode}}-${{today}}.txt`, report);
      if (mode !== 'visible' && visibleRows.length) {{
        setReportStore([...reported, ...visibleRows.map(reportKey)]);
        refreshStatus.textContent += ` Oznaczono jako ujęte w raporcie: ${{visibleRows.length}}.`;
      }}
    }}
    [q, decisionFilter, surfaceFilter].forEach(el => el.addEventListener('input', applyFilters));
    [decisionFilter, surfaceFilter].forEach(el => el.addEventListener('change', applyFilters));
    sortableHeaders.forEach(th => th.addEventListener('click', () => {{
      const key = th.dataset.sort;
      const defaultDir = th.dataset.defaultDir || 'desc';
      const dir = currentSort.key === key && currentSort.dir === defaultDir
        ? (defaultDir === 'asc' ? 'desc' : 'asc')
        : defaultDir;
      sortRows(key, dir);
    }}));
    sortRows('publication', 'desc');
    syncCrmBtn.addEventListener('click', async () => {{
      syncCrmBtn.disabled = true;
      refreshStatus.textContent = 'Synchronizuje aktualny raport z CRM...';
      try {{
        await syncItemsToCrm(RADAR_RESULTS);
      }} catch (err) {{
        refreshStatus.textContent = `Nie udalo sie zsynchronizowac z CRM: ${{err.message || err}}`;
      }} finally {{
        syncCrmBtn.disabled = false;
      }}
    }});
    mailReportNewBtn.addEventListener('click', () => generateMailReport('new'));
    mailReportVisibleBtn.addEventListener('click', () => generateMailReport('visible'));
    document.querySelectorAll('.pfu-probe-btn').forEach(btn => btn.addEventListener('click', async () => {{
      if (window.location.protocol === 'file:') {{
        alert('Otwórz radar przez localhost, wtedy sprawdzanie PFU zadziała.');
        return;
      }}
      const tenderId = btn.dataset.tenderId;
      let result = btn.parentElement.querySelector('.pfu-probe-result');
      if (!result) {{
        result = document.createElement('span');
        result.className = 'pfu-probe-result';
        btn.parentElement.appendChild(result);
      }}
      btn.disabled = true;
      result.textContent = 'Sprawdzam dokumenty PFU/SWZ...';
      try {{
        const response = await fetch('/api/tenders/pfu-probe?tender_id=' + encodeURIComponent(tenderId) + '&max_docs=8', {{ method: 'POST' }});
        const payload = await response.json();
        if (!response.ok || !payload.ok) throw new Error(payload.error || payload.stderr || 'Błąd sprawdzania PFU.');
        result.textContent = `${{payload.scan?.label || 'PFU sprawdzone'}}: ${{payload.scan?.reason || ''}} Dokumenty: ${{payload.documents_checked}}/${{payload.documents_total}}`;
      }} catch (err) {{
        result.textContent = 'Nie udało się sprawdzić PFU. Sprawdź, czy działa lokalny serwer CRM.';
      }} finally {{
        btn.disabled = false;
      }}
    }}));
    refreshBtn.addEventListener('click', async () => {{
      refreshBtn.disabled = true;
      if (window.location.protocol === 'file:') {{
        refreshStatus.textContent = 'Ten widok jest otwarty jako plik. Uruchom: python .\\\\crm\\\\local_server.py 8010';
        refreshBtn.disabled = false;
        return;
      }}
      refreshStatus.textContent = 'Pobieram z BZP...';
      try {{
        const response = await fetch('/api/radar/refresh?days=7&min_score={min_score}&limit=50', {{ method: 'POST' }});
        const payload = await response.json();
        if (!response.ok || !payload.ok) {{
          throw new Error(payload.error || payload.stderr || 'Nie udało się odświeżyć radaru.');
        }}
        refreshStatus.textContent = 'Gotowe. Odświeżam widok...';
        if (payload.radar_json_url) {{
          refreshStatus.textContent = 'Radar pobrany. Synchronizuje z CRM...';
          try {{
            const jsonResponse = await fetch(`${{payload.radar_json_url}}?t=${{Date.now()}}`);
            if (!jsonResponse.ok) throw new Error(`HTTP ${{jsonResponse.status}}`);
            const imported = await syncItemsToCrm(await jsonResponse.json(), {{ silent: true }});
            refreshStatus.textContent = `Gotowe. Zapisano w CRM: ${{imported}} pozycji. Odswiezam widok...`;
          }} catch (syncErr) {{
            refreshStatus.textContent = `Radar pobrany, ale synchronizacja z CRM nie wyszla: ${{syncErr.message || syncErr}}. Odswiezam radar...`;
          }}
        }}
        window.location.href = window.location.pathname + '?t=' + Date.now();
      }} catch (err) {{
        refreshStatus.textContent = 'Ten adres nie obsługuje endpointu radaru. Zamknij stary serwer albo uruchom: python .\\\\crm\\\\local_server.py 8011';
        refreshBtn.disabled = false;
      }}
    }});
  </script>
</body>
</html>
"""
    html_path.write_text(doc, encoding="utf-8")
    latest_path.write_text(doc, encoding="utf-8")
    return {"html": html_path, "latest_html": latest_path}


def write_reports(results: list[dict[str, Any]], start: date, end: date, min_score: int, dry_run: bool, display_limit: int | None = None) -> dict[str, Path | None]:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"bzp_radar_{start.isoformat()}_{end.isoformat()}_{stamp}"
    json_path = REPORTS_DIR / f"{base}.json"
    md_path = REPORTS_DIR / f"{base}.md"

    if dry_run:
        return {"json": None, "md": None, "html": None, "latest_html": None}

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    json_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    total = len(results)
    results = results[:display_limit] if display_limit else results
    lines = [
        f"# Radar przetargow BZP: {start.isoformat()} - {end.isoformat()}",
        "",
        f"Minimalny score: {min_score}",
        f"Liczba trafien: {total}; w podglądzie: {len(results)}. JSON zawiera komplet trafień.",
        "",
    ]
    if not results:
        lines.append("Brak trafien powyzej progu.")
    for item in results:
        lines.extend(
            [
                f"## {item['score']}/100 - {item.get('orderObject') or 'Bez nazwy'}",
                "",
                f"- Zamawiajacy: {item.get('organizationName') or 'brak'} ({item.get('organizationCity') or 'brak miasta'})",
                f"- Numer: {item.get('noticeNumber') or item.get('bzpNumber') or 'brak'}",
                f"- Publikacja: {item.get('publicationDate') or 'brak'}",
                f"- Termin ofert: {item.get('submittingOffersDate') or 'brak'}",
                f"- Segmenty: {', '.join(seg['label'] for seg in item['matched_segments']) or 'brak'}",
                f"- Nawierzchnia: {(item.get('surface') or {}).get('summary') or 'brak'}",
                f"- Akcja: {item['suggested_action']}",
                f"- PDF: {item.get('pdfUrl') or 'brak'}",
                "- Powody:",
            ]
        )
        lines.extend(f"  - {reason}" for reason in item["reasons"])
        lines.append("")
    md_path.write_text("\n".join(lines), encoding="utf-8")
    html_paths = write_html_dashboard(results, start, end, min_score, base)
    return {"json": json_path, "md": md_path, **html_paths}


def summary_by_segment(results: list[dict[str, Any]]) -> dict[str, int]:
    counter: dict[str, int] = defaultdict(int)
    for item in results:
        for segment in item["matched_segments"]:
            counter[segment["label"]] += 1
    return dict(sorted(counter.items(), key=lambda x: (-x[1], x[0])))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lokalny radar przetargow GAMAK z BZP")
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--from", dest="date_from", help="Data od YYYY-MM-DD")
    parser.add_argument("--to", dest="date_to", help="Data do YYYY-MM-DD")
    parser.add_argument("--days", type=int, default=2, help="Ile ostatnich dni pobrac, jesli brak --from/--to")
    parser.add_argument("--min-score", type=int, default=55)
    parser.add_argument("--limit", type=int, default=30, help="Limit podglądu HTML/MD; JSON zachowuje wszystkie trafienia")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--dry-run", action="store_true", help="Nie zapisuj raportow")
    args = parser.parse_args(argv)

    today = datetime.now(timezone.utc).date()
    end = parse_date(args.date_to) if args.date_to else today
    start = parse_date(args.date_from) if args.date_from else end - timedelta(days=max(0, args.days - 1))

    config = load_config(args.config)
    seen: set[str] = set()
    results: list[dict[str, Any]] = []
    for page in iter_notice_pages(config, start, end, args.timeout):
        for notice in page:
            key = str(notice.get("objectId") or notice.get("noticeNumber") or notice.get("bzpNumber") or notice.get("tenderId"))
            if key in seen:
                continue
            seen.add(key)
            match = score_notice(notice, config, today)
            if match["score"] >= args.min_score:
                results.append(safe_notice(notice, match))
    results.sort(key=lambda x: (x.get("publicationDate") or ""), reverse=True)
    paths = write_reports(results, start, end, args.min_score, args.dry_run, display_limit=max(1, args.limit))
    print(f"Pobrano ogloszen: {len(seen)}")
    print(f"Trafienia >= {args.min_score}: {len(results)}")
    print("Segmenty:", json.dumps(summary_by_segment(results), ensure_ascii=False))
    for item in results[:10]:
        print(f"- {item['score']}/100 | {item.get('orderObject')} | {item.get('organizationName')} | {item.get('submittingOffersDate')}")
    if paths["md"]:
        print(f"Raport MD: {paths['md']}")
    if paths["json"]:
        print(f"Raport JSON: {paths['json']}")
    if paths["html"]:
        print(f"Raport HTML: {paths['html']}")
    if paths["latest_html"]:
        print(f"Dashboard HTML: {paths['latest_html']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
