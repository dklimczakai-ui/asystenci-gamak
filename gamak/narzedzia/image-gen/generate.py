#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Generator obrazow przez OpenAI API (gpt-image-2).

Uzycie:
    python generate.py --prompt "opis obrazu" --name "krotka-nazwa" [--size 1024x1024] [--quality medium]

Klucz API czytany z (w tej kolejnosci):
    1. ~/.openai/key  (plik z samym kluczem)
    2. zmienna srodowiskowa OPENAI_API_KEY

Zapis: gamak/materialy/grafiki/RRRR-MM-DD_nazwa.png
Klucz NIGDY nie jest wypisywany ani logowany (regula R1).
"""

import argparse
import base64
import json
import os
import re
import sys
import urllib.request
import urllib.error
from datetime import date
from pathlib import Path

API_URL = "https://api.openai.com/v1/images/generations"
MODEL = "gpt-image-2"
# Folder docelowy wzgledem lokalizacji skryptu: gamak/narzedzia/image-gen/ -> gamak/materialy/grafiki/
DEFAULT_OUTDIR = Path(__file__).resolve().parent.parent.parent / "materialy" / "grafiki"

# Orientacyjne ceny za 1 obraz wg oficjalnego cennika OpenAI (07.2026)
PRICES = {
    ("low", "1024x1024"): 0.006,
    ("low", "1536x1024"): 0.005,
    ("low", "1024x1536"): 0.005,
    ("medium", "1024x1024"): 0.053,
    ("medium", "1536x1024"): 0.041,
    ("medium", "1024x1536"): 0.041,
    ("high", "1024x1024"): 0.211,
    ("high", "1536x1024"): 0.165,
    ("high", "1024x1536"): 0.165,
}


def read_api_key() -> str:
    key_file = Path.home() / ".openai" / "key"
    if key_file.exists():
        key = key_file.read_text(encoding="utf-8").strip()
        if key:
            return key
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    if key:
        return key
    sys.exit(
        "BLAD: brak klucza API. Zapisz klucz do ~/.openai/key "
        "albo ustaw zmienna OPENAI_API_KEY."
    )


def slugify(name: str) -> str:
    name = name.lower().strip()
    trans = str.maketrans("ąćęłńóśźż ", "acelnoszz-")
    name = name.translate(trans)
    name = re.sub(r"[^a-z0-9-]+", "-", name).strip("-")
    return name[:60] or "obraz"


def main() -> None:
    ap = argparse.ArgumentParser(description="Generowanie obrazow przez OpenAI gpt-image-2")
    ap.add_argument("--prompt", required=True, help="Opis obrazu (prompt)")
    ap.add_argument("--name", required=True, help="Krotka nazwa pliku (bez daty i rozszerzenia)")
    ap.add_argument("--size", default="1024x1024", choices=["1024x1024", "1536x1024", "1024x1536"])
    ap.add_argument("--quality", default="medium", choices=["low", "medium", "high"])
    ap.add_argument("--outdir", default=str(DEFAULT_OUTDIR), help="Folder zapisu")
    args = ap.parse_args()

    api_key = read_api_key()

    payload = json.dumps({
        "model": MODEL,
        "prompt": args.prompt,
        "size": args.size,
        "quality": args.quality,
        "n": 1,
    }).encode("utf-8")

    req = urllib.request.Request(
        API_URL,
        data=payload,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )

    print(f"Generuje: model={MODEL}, size={args.size}, quality={args.quality} ...")
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="replace")
        # Nie logujemy naglowkow zadania (zawieraja klucz) - tylko odpowiedz serwera
        try:
            msg = json.loads(body).get("error", {}).get("message", body)
        except Exception:
            msg = body
        sys.exit(f"BLAD API (HTTP {e.code}): {msg}")
    except urllib.error.URLError as e:
        sys.exit(f"BLAD polaczenia: {e.reason}")

    b64 = data["data"][0]["b64_json"]
    img = base64.b64decode(b64)

    outdir = Path(args.outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    fname = f"{date.today().isoformat()}_{slugify(args.name)}.png"
    outpath = outdir / fname
    # Nie nadpisuj istniejacego pliku - dodaj licznik
    counter = 2
    while outpath.exists():
        outpath = outdir / f"{date.today().isoformat()}_{slugify(args.name)}-{counter}.png"
        counter += 1
    outpath.write_bytes(img)

    cost = PRICES.get((args.quality, args.size))
    cost_txt = f"~${cost:.3f}" if cost else "sprawdz cennik"
    print(f"OK: {outpath}")
    print(f"Rozmiar pliku: {len(img) / 1024:.0f} KB | Szacunkowy koszt: {cost_txt}")


if __name__ == "__main__":
    main()
