"""Blokada przegladarki dla sesji trading.

- discord.com      -> tylko odczyt (podglad, przewijanie)
- tradingview.com  -> pelna obsluga (klikanie, pisanie, klawisze), decyzja Daniela 05.12.2026
- inne adresy      -> zakaz

Hook pamieta, na jaki adres przeszla dana karta (karty.json obok tego pliku).
Karta nieznana albo blad = tylko odczyt / odmowa (bezpiecznik).
"""
import json
import os
import sys
from urllib.parse import urlparse

AKCJE_ODCZYTU = {"screenshot", "scroll", "scroll_to", "wait", "zoom"}
DISCORD = {"discord.com", "www.discord.com"}
TV = {"tradingview.com", "www.tradingview.com", "pl.tradingview.com"}
STAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "karty.json")


def odmowa(powod):
    print(json.dumps({
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": powod,
        }
    }))
    sys.exit(0)


def wczytaj_stan():
    try:
        with open(STAN, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def zapisz_stan(stan):
    try:
        with open(STAN, "w", encoding="utf-8") as f:
            json.dump(stan, f)
    except Exception:
        pass


def main():
    try:
        dane = json.load(sys.stdin)
        narzedzie = dane["tool_name"]
        wejscie = dane["tool_input"]
        karta = str(wejscie.get("tabId", ""))
        stan = wczytaj_stan()

        if narzedzie.endswith("__navigate"):
            url = urlparse(str(wejscie.get("url", "")))
            host = (url.hostname or "").lower()
            if url.scheme != "https" or host not in DISCORD | TV:
                odmowa("Sesja trading moze otwierac tylko https://discord.com i https://www.tradingview.com")
            if karta:
                stan[karta] = "tv" if host in TV else "discord"
                zapisz_stan(stan)
            return

        if narzedzie.endswith("__computer") or narzedzie.endswith("__form_input"):
            akcja = wejscie.get("action")
            if narzedzie.endswith("__computer") and akcja in AKCJE_ODCZYTU:
                return
            if karta and stan.get(karta) == "tv":
                return
            odmowa("Klikanie i pisanie tylko na karcie otwartej na tradingview.com; Discord = tylko podglad")

        odmowa("Nieznane narzedzie przegladarki")
    except SystemExit:
        raise
    except Exception:
        odmowa("Blokada nie mogla sprawdzic tej akcji")


main()
