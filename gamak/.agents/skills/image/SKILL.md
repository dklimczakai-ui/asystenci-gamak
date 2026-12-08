---
name: image
description: Generate one PNG graphic through the OpenAI Images API for GAMAK projects. Use when the user writes $image or asks for a social-media, marketing, or illustrative graphic saved locally under materialy/grafiki/. Do not use for vector logos, HTML/SVG diagrams, or batches without separately approving cost.
---

# Generowanie obrazow

Generuj obraz przez lokalny skrypt projektu, aby wynik trafil do `materialy/grafiki/` i aby klucz API pozostal poza repozytorium.

## Uruchomienie

Z katalogu projektu uruchom:

```powershell
python narzedzia/image-gen/generate.py --prompt "TRESC_PROMPTU" --name "krotka-nazwa" --size 1024x1024 --quality medium
```

Skrypt zapisuje plik jako `materialy/grafiki/RRRR-MM-DD_krotka-nazwa.png`.

## Przebieg pracy

1. Dla materialu GAMAK najpierw przeczytaj `dane/profil.md` i `dane/persona.md`.
2. Ustal format, odbiorce, cel, jeden glowny przekaz i ograniczenia tekstu.
3. Przy grafice z tekstem wpisz w promptcie jego dokladne brzmienie i popros o czytelna typografie bez dodatkowego tekstu.
4. Przed pierwszym platnym wywolaniem podaj liczbe obrazow, jakosc, przyblizony koszt z aktualnej oficjalnej dokumentacji OpenAI i uzyskaj zgode, jezeli uzytkownik jej jeszcze nie dal.
5. Uruchom jedno wywolanie przez skrypt, a potem wizualnie sprawdz zapisany plik.
6. Nie regeneruj obrazu ani nie tworz serii bez wyraznej zgody, bo kazde wywolanie jest platne.

## Bezpieczenstwo

- Nie czytaj, nie wyswietlaj i nie zapisuj klucza z `~/.openai/key` ani zmiennej `OPENAI_API_KEY`.
- Nie dodawaj klucza do promptu, kodu, skilla, logow ani repozytorium.
- Przy bledzie uwierzytelnienia przekaz tylko bezpieczny komunikat bledu; nie wypisuj danych odpowiedzi zawierajacych sekret.
- Nie zmieniaj modelu ani tabeli cen na podstawie pamieci. Przy aktualizacji sprawdz oficjalna dokumentacje OpenAI.

## Parametry i koszt

Skrypt korzysta z `gpt-image-2`. Obslugiwane rozmiary: `1024x1024`, `1536x1024`, `1024x1536`; jakosc: `low`, `medium`, `high`.

Wedlug aktualnej dokumentacji, orientacyjny koszt jednego obrazu to:

- kwadrat: low $0.006, medium $0.053, high $0.211;
- poziom lub pion: low $0.005, medium $0.041, high $0.165;
- plus niewielki koszt tokenow promptu.

Zawsze pokaz wynikowa sciezke pliku i rzeczywisty szacowany koszt wywolania.