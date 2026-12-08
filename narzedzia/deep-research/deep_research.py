#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Deep Research przez Gemini API (grounding: Google Search).

Uzycie:
    python deep_research.py "temat researchu" [-o folder] [-c plik_kontekstu ...]

Wynik: plik markdown z data w nazwie, w folderze docelowym
(domyslnie: materialy/research/ wzgledem biezacego katalogu).
Raport zawiera sekcje "Zrodla" zbudowana z groundingMetadata Gemini.

KLUCZ API (R1 - nigdy w plikach projektu, nigdy w logach):
    1. zmienna srodowiskowa GEMINI_API_KEY
    2. plik ~/.gemini-keys/api-key (poza repo)
    3. AWS Secrets Manager: autofirma-deep-research-gemini-api-key (eu-central-1)

Zero zaleznosci poza stdlib (AWS przez subprocess aws CLI).
"""

import argparse
import json
import os
import re
import subprocess
import sys
import unicodedata
import urllib.error
import urllib.request
from datetime import date
from pathlib import Path

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
GEMINI_URL = (
    "https://generativelanguage.googleapis.com/v1beta/models/"
    f"{MODEL}:generateContent"
)
SECRET_ID = "autofirma-deep-research-gemini-api-key"
AWS_REGION = "eu-central-1"
KEY_FILE = Path.home() / ".gemini-keys" / "api-key"


def load_api_key():
    """Klucz z sejfu. Nigdy nie printowac wartosci."""
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if key:
        return key, "env GEMINI_API_KEY"
    if KEY_FILE.is_file():
        key = KEY_FILE.read_text(encoding="utf-8").strip()
        if key:
            return key, str(KEY_FILE)
    try:
        result = subprocess.run(
            [
                "aws", "secretsmanager", "get-secret-value",
                "--secret-id", SECRET_ID,
                "--region", AWS_REGION,
                "--query", "SecretString",
                "--output", "text",
            ],
            capture_output=True, text=True, timeout=30, check=True,
        )
        key = result.stdout.strip()
        if key:
            return key, f"AWS Secrets Manager ({SECRET_ID})"
    except (subprocess.SubprocessError, FileNotFoundError):
        pass
    sys.exit(
        "BLAD: brak klucza Gemini. Ustaw GEMINI_API_KEY, "
        f"zapisz klucz w {KEY_FILE} albo skonfiguruj AWS CLI "
        f"z dostepem do sekretu {SECRET_ID}."
    )


def build_prompt(topic, context_text):
    context_block = ""
    if context_text:
        context_block = (
            "\n\nKONTEKST BIZNESOWY (uwzglednij perspektywe z tych plikow):\n"
            f"{context_text[:12000]}\n"
        )
    return f"""Jestes analitykiem Deep Research. Przygotuj rzetelny raport z researchu internetu.

TEMAT:
{topic}
{context_block}
WYMAGANIA RAPORTU:
- Jezyk: polski, poprawne polskie znaki.
- Format: markdown. Struktura: krotkie streszczenie (3-5 zdan), potem sekcje tematyczne z naglowkami ##, na koncu sekcja "## Wnioski i rekomendacje".
- Kazda WAZNA informacje (liczba, data, zmiana przepisow, trend) przypisz do zrodla w tekscie w formie [nazwa zrodla].
- Uzywaj aktualnych informacji z wyszukiwarki Google. Nie wymyslaj danych - jesli czegos nie znalazles, napisz to wprost.
- Odroznij fakty od interpretacji. Interpretacje oznaczaj jako "Ocena:".
- Dlugosc: konkretnie, bez lania wody."""


def call_gemini(api_key, prompt):
    payload = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "tools": [{"google_search": {}}],
        "generationConfig": {"temperature": 0.3, "maxOutputTokens": 8192},
    }
    request = urllib.request.Request(
        GEMINI_URL,
        data=json.dumps(payload).encode("utf-8"),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "x-goog-api-key": api_key,
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")[:600]
        sys.exit(f"BLAD Gemini HTTP {exc.code}: {body}")


def extract_text(response):
    candidates = response.get("candidates") or []
    if not candidates:
        return ""
    parts = (((candidates[0] or {}).get("content") or {}).get("parts") or [])
    chunks = [p["text"] for p in parts if p.get("text") and not p.get("thought")]
    return "\n".join(chunks).strip()


def extract_sources(response):
    """Zrodla z groundingMetadata: lista (tytul, url) + zapytania wyszukiwarki."""
    candidates = response.get("candidates") or []
    meta = (candidates[0] or {}).get("groundingMetadata") or {} if candidates else {}
    sources, seen = [], set()
    for chunk in meta.get("groundingChunks") or []:
        web = chunk.get("web") or {}
        uri, title = web.get("uri", ""), web.get("title", "")
        if uri and uri not in seen:
            seen.add(uri)
            sources.append((title or uri, uri))
    queries = meta.get("webSearchQueries") or []
    return sources, queries


def slugify(topic, max_len=60):
    text = unicodedata.normalize("NFKD", topic)
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text[:max_len].rstrip("-") or "research"


def main():
    parser = argparse.ArgumentParser(description="Deep research przez Gemini + Google Search")
    parser.add_argument("topic", help="temat researchu")
    parser.add_argument("-o", "--out", default="materialy/research",
                        help="folder docelowy (domyslnie: materialy/research)")
    parser.add_argument("-c", "--context", nargs="*", default=[],
                        help="pliki kontekstu (np. dane/profil.md dane/persona.md)")
    args = parser.parse_args()

    context_text = ""
    for path in args.context:
        p = Path(path)
        if p.is_file():
            context_text += f"\n--- {p.name} ---\n" + p.read_text(encoding="utf-8", errors="replace")
        else:
            print(f"UWAGA: pominieto brakujacy plik kontekstu: {path}")

    api_key, key_source = load_api_key()
    print(f"Klucz: OK (zrodlo: {key_source})")
    print(f"Model: {MODEL} + google_search | temat: {args.topic[:120]}")

    response = call_gemini(api_key, build_prompt(args.topic, context_text))
    text = extract_text(response)
    if not text:
        sys.exit("BLAD: Gemini zwrocil pusta odpowiedz. Sprobuj ponownie lub zmien temat.")
    sources, queries = extract_sources(response)

    today = date.today().isoformat()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{today}_{slugify(args.topic)}.md"
    counter = 2
    while out_path.exists():
        out_path = out_dir / f"{today}_{slugify(args.topic)}_{counter}.md"
        counter += 1

    lines = [
        f"# Deep Research: {args.topic}",
        "",
        f"- **Data:** {today}",
        f"- **Model:** {MODEL} (grounding: Google Search)",
        f"- **Zapytania wyszukiwarki:** {', '.join(queries) if queries else 'brak danych'}",
        "",
        "---",
        "",
        text,
        "",
        "---",
        "",
        "## Zrodla (grounding Gemini)",
        "",
    ]
    if sources:
        lines += [f"{i}. [{title}]({uri})" for i, (title, uri) in enumerate(sources, 1)]
    else:
        lines.append("_Brak metadanych groundingu - odpowiedz mogla powstac bez wyszukiwarki. Traktuj ostroznie._")
    lines.append("")

    out_path.write_text("\n".join(lines), encoding="utf-8")
    print(f"ZAPISANO: {out_path}")
    print(f"Zrodla: {len(sources)} | Zapytania: {len(queries)}")


if __name__ == "__main__":
    main()
