# Decision Learning Loop: CLOUDCSO

Status: v0 lokalne, bez automatyzacji.
Data: 2026-05-11

## Cel

Cloud CSO ma uczyć się z decyzji właściciela, ale nie może samodzielnie zmieniać promptów, plików ani konfiguracji.

Na start działa tylko lokalny raport:

```text
scripts/learning_report.py
```

## Komenda

Raport z ostatnich 7 dni:

```powershell
python projekty\autofirma\cloudcso\scripts\learning_report.py --days 7
```

Raport ze wszystkich rekordów:

```powershell
python projekty\autofirma\cloudcso\scripts\learning_report.py --days 0
```

## Co raport pokazuje

- statusy decyzji,
- klasy intencji,
- rekomendowane akcje,
- tematy,
- metaprompt dla `@cto`.

## Czego raport nie robi

- nie wysyła maila tygodniowego,
- nie zmienia DynamoDB,
- nie zmienia `oferta.md`, `persona.md`, `ghost.md` ani `cso.md`,
- nie zmienia Agent Harness Quality Gate,
- nie zmienia MAILE ani CRM,
- nie pokazuje sekretów ani pełnych danych klientów.

## Następny etap

Docelowy tygodniowy raport może później iść przez istniejący kanał mailowy albo `@mail`, ale dopiero po osobnym OK i review COSTSEC.
