#!/usr/bin/env python3
"""Lokalne sprawdzanie dokumentow PFU/SWZ z e-Zamowien.

Bez logowania i bez sekretow. Skrypt uzywa publicznych endpointow e-Zamowien,
pobiera tylko dokumenty opublikowane publicznie i zwraca krotki wynik JSON.
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path
from typing import Any

from bzp_radar import matching_terms


API = "https://ezamowienia.gov.pl"
DOCS_URL = API + "/mp-readmodels/api/Search/GetTenderDocuments"
DOWNLOAD_URL = API + "/mp-readmodels/api/Tender/DownloadDocument/{tender_id}/{document_id}"

PREFERRED = [
    "polipropylen",
    "polipropylenowa",
    "polipropylenowe",
    "nawierzchnia modulowa",
    "nawierzchnia modułowa",
    "plyty modulowe",
    "płyty modułowe",
    "moduly polipropylenowe",
    "moduły polipropylenowe",
]
EXCLUDED = [
    "sztuczna trawa",
    "trawa syntetyczna",
    "nawierzchnia z trawy syntetycznej",
    "poliuretan",
    "poliuretanowa",
    "poliuretanowe",
    "nawierzchnia poliuretanowa",
    "epdm",
    "tartan",
    "mączka ceglana",
    "maczka ceglana",
]
CAUTION = [
    "nawierzchnia syntetyczna",
    "nawierzchnia bezpieczna",
    "nawierzchnia sportowa",
    "pfu",
    "program funkcjonalno-użytkowy",
    "program funkcjonalno uzytkowy",
    "swz",
]


def normalize(text: str) -> str:
    text = text.lower()
    table = str.maketrans("ąćęłńóśźż", "acelnoszz")
    return text.translate(table)


def request_json(url: str, params: dict[str, str], timeout: int) -> Any:
    req = urllib.request.Request(
        f"{url}?{urllib.parse.urlencode(params)}",
        headers={"Accept": "application/json", "User-Agent": "GAMAK-pfu-probe/0.1"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download(url: str, path: Path, timeout: int, max_bytes: int) -> int:
    req = urllib.request.Request(url, headers={"User-Agent": "GAMAK-pfu-probe/0.1"})
    with urllib.request.urlopen(req, timeout=timeout) as resp, path.open("wb") as out:
        total = 0
        while True:
            chunk = resp.read(1024 * 128)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise RuntimeError("Plik przekracza limit rozmiaru skanowania.")
            out.write(chunk)
    return total


def text_from_docx(path: Path) -> str:
    try:
        with zipfile.ZipFile(path) as zf:
            parts = []
            for name in zf.namelist():
                if name.startswith("word/") and name.endswith(".xml"):
                    raw = zf.read(name).decode("utf-8", errors="ignore")
                    parts.append(re.sub(r"<[^>]+>", " ", raw))
            return " ".join(parts)
    except zipfile.BadZipFile:
        return ""


def text_from_pdf(path: Path) -> str:
    exe = shutil.which("pdftotext")
    if not exe:
        return ""
    txt = path.with_suffix(path.suffix + ".txt")
    proc = subprocess.run([exe, "-enc", "UTF-8", str(path), str(txt)], text=True, capture_output=True, check=False)
    if proc.returncode != 0 or not txt.exists():
        return ""
    return txt.read_text(encoding="utf-8", errors="ignore")


def extract_text(path: Path, depth: int = 0) -> tuple[str, list[str]]:
    suffix = path.suffix.lower()
    checked = [path.name]
    if suffix == ".pdf":
        return text_from_pdf(path), checked
    if suffix == ".docx":
        return text_from_docx(path), checked
    if suffix in {".txt", ".csv", ".xml"}:
        return path.read_text(encoding="utf-8", errors="ignore"), checked
    if suffix == ".zip" and depth < 2:
        texts = []
        try:
            with zipfile.ZipFile(path) as zf:
                with tempfile.TemporaryDirectory(prefix="gamak_pfu_zip_") as td:
                    base = Path(td)
                    for info in zf.infolist()[:80]:
                        if info.is_dir() or info.file_size > 25 * 1024 * 1024:
                            continue
                        target = base / Path(info.filename).name
                        if target.suffix.lower() not in {".pdf", ".docx", ".txt", ".xml", ".zip"}:
                            continue
                        target.write_bytes(zf.read(info))
                        text, nested = extract_text(target, depth + 1)
                        checked.extend(nested)
                        texts.append(text)
        except zipfile.BadZipFile:
            pass
        return " ".join(texts), checked
    return "", checked


def hits(text: str, terms: list[str]) -> list[str]:
    return matching_terms(text, terms)


def classify(text: str, docs: list[dict[str, Any]], checked_files: list[str]) -> dict[str, Any]:
    file_text = " ".join([d.get("name") or "" for d in docs] + [d.get("fileName") or "" for d in docs] + checked_files)
    preferred = hits(text, PREFERRED)
    excluded = hits(text, EXCLUDED)
    caution = hits(text, CAUTION)
    filename_hints = hits(file_text, PREFERRED + EXCLUDED + CAUTION)
    if not text.strip():
        status = "caution" if docs else "unknown"
        label = "Brak odczytanej treści dokumentów"
        reason = "Nazwy załączników są tylko wskazówką. Pobierz i przeczytaj SWZ/PFU; skan PDF może wymagać OCR."
    elif preferred and excluded:
        status = "caution"
        label = "Różne materiały — sprawdź części zamówienia"
        reason = "Tekst zawiera zarówno polipropylen/moduły, jak i inne nawierzchnie. Nie rozstrzygaj całego przetargu jedną regułą."
    elif excluded:
        status = "excluded"
        label = "Sygnał innej nawierzchni — oceń zakres"
        reason = "W odczytanym tekście wykryto: " + ", ".join(excluded[:8]) + ". Potwierdź zastosowanie, część i aktualność zapisu w dokumencie."
    elif preferred:
        status = "preferred"
        label = "Sygnał polipropylenu/modułów — potwierdź wymaganie"
        reason = "W odczytanym tekście wykryto: " + ", ".join(preferred[:8]) + ". Samo słowo nie potwierdza aktualnego wymagania."
    elif caution:
        status = "caution"
        label = "Sprawdź ręcznie PFU/SWZ"
        reason = "Są dokumenty/specyfikacje, ale nie ma jednoznacznej technologii nawierzchni."
    else:
        status = "unknown"
        label = "Brak rozstrzygnięcia"
        reason = "Nie znaleziono jednoznacznych słów o nawierzchni w pobranych dokumentach."
    return {
        "status": status,
        "label": label,
        "reason": reason,
        "keywords": {"preferred": preferred, "excluded": excluded, "caution": caution},
        "filename_hints": filename_hints,
        "evidence_kind": "extracted_text" if text.strip() else "no_text",
    }


def probe(tender_id: str, timeout: int, max_docs: int, max_mb: int) -> dict[str, Any]:
    docs = request_json(DOCS_URL, {"tenderId": tender_id}, timeout)
    if not isinstance(docs, list):
        raise RuntimeError("Nieoczekiwana odpowiedz endpointu dokumentow.")

    priority = []
    rest = []
    for doc in docs:
        name = normalize(f"{doc.get('name') or ''} {doc.get('fileName') or ''}")
        if any(token in name for token in ["swz", "pfu", "program funkcjonalno", "dokumentacja", "techniczna", "opis"]):
            priority.append(doc)
        else:
            rest.append(doc)
    def doc_rank(doc: dict[str, Any]) -> int:
        name = normalize(f"{doc.get('name') or ''} {doc.get('fileName') or ''}")
        file_name = normalize(str(doc.get("fileName") or ""))
        title = normalize(str(doc.get("name") or ""))
        if title.strip() == "swz" or re.search(r"(^|[_\\s-])swz([_\\s.-]|$)", file_name):
            return 0
        if "pfu" in name or "program funkcjonalno" in name:
            return 1
        if "dokumentacja" in name or "techniczna" in name or "opis" in name:
            return 2
        if " do swz" in name:
            return 6
        if Path(doc.get("fileName") or "").suffix.lower() in {".pdf", ".docx", ".zip"}:
            return 3
        return 9
    priority.sort(key=doc_rank)
    selected = (priority + rest)[:max_docs]

    checked_files: list[str] = []
    text_parts: list[str] = []
    errors: list[str] = []
    document_results: list[dict[str, Any]] = []
    evidence: list[dict[str, str]] = []
    max_bytes = max_mb * 1024 * 1024
    with tempfile.TemporaryDirectory(prefix="gamak_pfu_probe_") as td:
        base = Path(td)
        for doc in selected:
            doc_id = doc.get("objectId")
            file_name = doc.get("fileName") or doc.get("name") or str(doc_id)
            if not doc_id:
                document_results.append({"fileName": file_name, "status": "missing_id", "text_chars": 0})
                continue
            path = base / re.sub(r'[<>:"/\\|?*]+', "_", file_name)
            url = DOWNLOAD_URL.format(tender_id=urllib.parse.quote(tender_id), document_id=urllib.parse.quote(str(doc_id)))
            try:
                download(url, path, timeout, max_bytes)
                text, checked = extract_text(path)
                checked_files.extend(checked)
                text_parts.append(text)
                document_results.append({
                    "objectId": doc_id, "fileName": file_name,
                    "status": "read" if text.strip() else "no_text", "text_chars": len(text.strip()),
                })
                compact = re.sub(r"\s+", " ", text).strip()
                for term in hits(compact, PREFERRED + EXCLUDED)[:4]:
                    pos = normalize(compact).find(normalize(term))
                    evidence.append({"document": file_name, "document_id": str(doc_id), "term": term,
                                     "excerpt": compact[max(0, pos - 100):pos + len(term) + 160]})
            except (urllib.error.URLError, TimeoutError, RuntimeError, OSError) as exc:
                errors.append(f"{file_name}: {exc}")
                document_results.append({"objectId": doc_id, "fileName": file_name, "status": "error", "text_chars": 0})

    scan = classify("\n".join(text_parts), docs, checked_files)
    readable = sum(result["status"] == "read" for result in document_results)
    coverage = "complete" if readable and readable == len(docs) else "partial" if readable else "unreadable"
    if coverage != "complete" and scan["status"] in {"preferred", "excluded"}:
        scan.update(status="caution", label="Niepełny odczyt — sprawdź dokumenty",
                    reason=scan["reason"] + " Część dokumentów nie została odczytana.")
    scan["evidence"] = evidence[:16]
    return {
        "ok": True,
        "tenderId": tender_id,
        "documents_total": len(docs),
        "documents_checked": readable,
        "documents_attempted": len(selected),
        "coverage": coverage,
        "document_results": document_results,
        "checked_files": checked_files[:80],
        "documents": [
            {
                "objectId": d.get("objectId"),
                "name": d.get("name"),
                "fileName": d.get("fileName"),
                "url": d.get("url"),
                "publishedDate": d.get("publishedDate"),
            }
            for d in docs
        ],
        "scan": scan,
        "errors": errors[:20],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("tender_id")
    parser.add_argument("--timeout", type=int, default=30)
    parser.add_argument("--max-docs", type=int, default=8)
    parser.add_argument("--max-mb", type=int, default=25)
    args = parser.parse_args()
    try:
        result = probe(args.tender_id, args.timeout, args.max_docs, args.max_mb)
    except Exception as exc:
        result = {"ok": False, "tenderId": args.tender_id, "error": str(exc)}
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
