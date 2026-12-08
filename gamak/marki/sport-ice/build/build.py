# -*- coding: utf-8 -*-
"""Generator stron sportice.pl v3. Uruchom: python build/build.py (z katalogu marki/sport-ice).
Wynik trafia do website/. Pliki HTML są źródłem — generator służy do spójnej przebudowy."""
import json, os, re, html as H
from data import *

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "website")
ROOT = os.path.normpath(ROOT)

def esc(s): return H.escape(s, quote=True)

def ld(obj): return '<script type="application/ld+json">' + json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + '</script>'

ORG = {"@type": "Organization", "@id": SITE + "/#org", "name": BRAND, "alternateName": "Sport Ice Polska", "url": SITE + "/",
       "logo": SITE + "/assets/images/sport-ice-logo.png", "email": MAIL, "telephone": PHONE_TEL,
       "description": "Wyłączny dystrybutor maszyn Sport Ice w Polsce: rolby elektryczne Bumblebee 160, Bronco 248, Kodiak 348 i krawędziarka Ice Edger. Serwis, części, szkolenia, wsparcie przetargowe.",
       "address": {"@type": "PostalAddress", "streetAddress": "ul. Towarowa 9", "postalCode": "44-337", "addressLocality": "Jastrzębie-Zdrój", "addressCountry": "PL"},
       "parentOrganization": {"@type": "Organization", "name": COMPANY, "url": "https://gamak.eu/"},
       "areaServed": "PL", "knowsAbout": ["rolba", "rolba elektryczna", "ice resurfacer", "krawędziarka do lodu", "pielęgnacja tafli lodowiska", "zamówienia publiczne na sprzęt lodowiskowy"],
       "sameAs": ["https://gamak.eu/rolby-sport-ice", "https://sporticeusa.com"]}
WEBSITE = {"@type": "WebSite", "@id": SITE + "/#site", "url": SITE + "/", "name": BRAND, "inLanguage": "pl-PL", "publisher": {"@id": SITE + "/#org"}}

def crumbs_ld(items):
    return {"@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + u} for i, (n, u) in enumerate(items)]}

def faq_ld(pairs):
    return {"@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub(r"<[^>]+>", "", a)}} for q, a in pairs]}

def product_ld(m):
    props = []
    for g, rows in m["specs"]:
        for k, v in rows:
            props.append({"@type": "PropertyValue", "name": k, "value": v})
    return {"@type": "Product", "@id": f"{SITE}/{m['slug']}.html#product", "name": "Sport Ice " + m["name"], "sku": m["code"],
            "brand": {"@type": "Brand", "name": "Sport Ice"}, "category": "Krawędziarka do lodu" if m["slug"] == "edger" else "Rolba (ice resurfacer)",
            "image": [f"{SITE}/assets/img/{g}-43-800.webp" for g in m["gallery"]], "description": m["desc"],
            "url": f"{SITE}/{m['slug']}.html", "manufacturer": {"@type": "Organization", "name": "Sport Ice"},
            "additionalProperty": props[:24]}

# ------------------------------------------------------------------ SZKIELET
def head(title, desc, path, og_img=None, extra_ld=None, lang="pl", alt_en=None, article=False, noindex=False):
    url = SITE + path
    og_img = og_img or "/assets/img/og-home.jpg"
    hre = ""
    if lang == "pl":
        hre = f'<link rel="alternate" hreflang="pl" href="{url}">' + (f'<link rel="alternate" hreflang="en" href="{SITE}{alt_en}"><link rel="alternate" hreflang="x-default" href="{url}">' if alt_en else "")
    else:
        hre = f'<link rel="alternate" hreflang="en" href="{url}"><link rel="alternate" hreflang="pl" href="{SITE}/"><link rel="alternate" hreflang="x-default" href="{SITE}/">'
    graph = [ORG, WEBSITE] + (extra_ld or [])
    robots = "noindex, nofollow" if noindex else "index, follow, max-image-preview:large, max-snippet:-1"
    return f"""<!DOCTYPE html>
<html lang="{lang}">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{url}">
{hre}
<meta name="robots" content="{robots}">
<meta name="theme-color" content="#F4F8FB">
<meta property="og:type" content="{'article' if article else 'website'}">
<meta property="og:site_name" content="{BRAND}">
<meta property="og:locale" content="{'en_GB' if lang=='en' else 'pl_PL'}">
<meta property="og:url" content="{url}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:image" content="{SITE}{og_img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/assets/images/sport-ice-logo.png" type="image/png">
<link rel="apple-touch-icon" href="/assets/images/sport-ice-logo.png">
<link rel="preload" href="/assets/fonts/bricolage-grotesque-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/assets/fonts/instrument-sans-latin.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/assets/css/si.css?v={VER}">
<script type="application/ld+json">{json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":"))}</script>
</head>
"""

def nav(active="", lang="pl"):
    if lang == "en":
        items = [("/en/#models", "Models"), ("/en/#compare", "Compare"), ("/en/#why", "Why Sport Ice"), ("/", "PL")]
        cta = ("Request a quote", "/en/#contact")
    else:
        items = [("/#modele", "Modele", "modele"), ("/#porownanie", "Porównanie", "porownanie"), ("/jst.html", "Dla samorządów", "jst"), ("/serwis.html", "Serwis", "serwis"), ("/blog/", "Blog", "blog"), ("/faq.html", "FAQ", "faq"), ("/en/", "EN", "en")]
        cta = ("Zapytaj o wycenę", "#kontakt")
    links = ""
    for it in items:
        href, label = it[0], it[1]
        key = it[2] if len(it) > 2 else ""
        cur = ' aria-current="page"' if key and key == active else ""
        cls = ' class="nav__lang"' if label in ("EN", "PL") else ""
        links += f'<a href="{href}"{cur}{cls}>{label}</a>'
    return f"""<a class="skip" href="#main">{'Skip to content' if lang=='en' else 'Przejdź do treści'}</a>
<header class="nav" id="nav">
  <div class="wrap nav__in">
    <a class="nav__logo" href="{'/en/' if lang=='en' else '/'}" aria-label="{BRAND}"><img src="/assets/img/sport-ice-logo.webp" alt="Sport Ice" width="124" height="54"></a>
    <nav class="nav__menu" id="menu" aria-label="{'Main menu' if lang=='en' else 'Menu główne'}">{links}<a class="btn btn--red btn--sm" href="{cta[1]}">{cta[0]}</a></nav>
    <button class="burger" id="burger" aria-label="Menu" aria-expanded="false" aria-controls="menu"><span></span><span></span><span></span></button>
  </div>
</header>
<main id="main">
"""

def footer(lang="pl"):
    if lang == "en":
        return f"""</main>
<footer class="foot">
  <div class="wrap">
    <div class="foot__g">
      <div class="foot__brand"><img src="/assets/img/sport-ice-logo.webp" alt="Sport Ice" width="118" height="51"><p>Exclusive Sport Ice distributor for Poland. Electric ice resurfacers, battery-powered edger, service, parts and operator training.</p></div>
      <div><h4>Models</h4><ul><li><a href="/bumblebee.html">Bumblebee 160</a></li><li><a href="/bronco.html">Bronco 248</a></li><li><a href="/kodiak.html">Kodiak 348</a></li><li><a href="/edger.html">Ice Edger</a></li></ul></div>
      <div><h4>Company</h4><ul><li><a href="/en/#why">Why Sport Ice</a></li><li><a href="/serwis.html">Service (PL)</a></li><li><a href="/">Polish site</a></li></ul></div>
      <div><h4>Contact</h4><ul><li><a href="mailto:{MAIL}">{MAIL}</a></li><li><a href="tel:{PHONE_TEL}">{PHONE}</a></li><li>Poland, Mon–Fri 8:00–17:00 CET</li></ul></div>
    </div>
    <div class="foot__b"><span>© 2026 {BRAND}</span><a href="/polityka-prywatnosci.html">Privacy policy (PL)</a></div>
  </div>
</footer>
<script src="/assets/js/si.js?v={VER}" defer></script>
</body>
</html>
"""
    return f"""</main>
<footer class="foot">
  <div class="wrap">
    <div class="foot__g">
      <div class="foot__brand"><img src="/assets/img/sport-ice-logo.webp" alt="Sport Ice" width="118" height="51"><p>Wyłączny dystrybutor marki Sport Ice w Polsce. Rolby elektryczne, krawędziarka na baterii, serwis, części, szkolenia operatorów i wsparcie przetargowe.</p></div>
      <div><h4>Modele</h4><ul><li><a href="/bumblebee.html">Bumblebee 160</a></li><li><a href="/bronco.html">Bronco 248</a></li><li><a href="/kodiak.html">Kodiak 348</a></li><li><a href="/edger.html">Ice Edger</a></li><li><a href="/#porownanie">Porównanie modeli</a></li></ul></div>
      <div><h4>Dla kogo</h4><ul><li><a href="/jst.html">Samorządy i przetargi</a></li><li><a href="/serwis.html">Serwis i części</a></li><li><a href="/blog/">Blog</a></li><li><a href="/do-czego-sluzy-rolba.html">Do czego służy rolba</a></li><li><a href="/faq.html">FAQ</a></li></ul></div>
      <div><h4>Kontakt</h4><ul><li><a href="mailto:{MAIL}">{MAIL}</a></li><li><a href="tel:{PHONE_TEL}">{PHONE}</a></li><li>pon–pt, 8:00–17:00</li></ul></div>
    </div>
    <div class="foot__b"><span>© 2026 {BRAND}</span><span><a href="/polityka-prywatnosci.html">Polityka prywatności</a> · <a href="/en/">English</a></span></div>
  </div>
</footer>
<script src="/assets/js/si.js?v={VER}" defer></script>
</body>
</html>
"""

def contact(h="Porozmawiajmy o Waszym lodowisku.", p="Napisz, jaką macie taflę i ile sesji dziennie. W jeden dzień roboczy odsyłamy rekomendację modelu, kartę techniczną i wycenę.", model_default=None, lang="pl"):
    models_opts = ["Nie wiem, proszę o dobór", "Bumblebee 160", "Bronco 248", "Kodiak 348", "Ice Edger", "Kilka modeli / flota"]
    if lang == "en":
        models_opts = ["Not sure, please advise", "Bumblebee 160", "Bronco 248", "Kodiak 348", "Ice Edger", "Several machines"]
    def opt(xs, sel=None): return "".join(f'<option{" selected" if x==sel else ""}>{esc(x)}</option>' for x in xs)
    if lang == "en":
        return f"""
<section class="sec dark" id="contact" aria-labelledby="contact-h">
  <div class="wrap contact">
    <div class="contact__info rv">
      <span class="eyebrow">Enquiry in 60 seconds</span>
      <h2 id="contact-h">{esc(h)}</h2>
      <p class="lead">{esc(p)}</p>
      <div class="nap"><a href="mailto:{MAIL}"><b>{MAIL}</b><small>E-mail</small></a><a href="tel:{PHONE_TEL}"><b>{PHONE}</b><small>Phone, Mon–Fri 8:00–17:00 CET</small></a><div><b>Poland, EU</b><small>deliveries across Central Europe</small></div></div>
    </div>
    <form class="form rv" id="contactForm" action="/kontakt-send.php" method="post" data-endpoint="/kontakt-send.php" novalidate>
      <div class="row"><label class="f">Full name<input name="name" autocomplete="name" required minlength="2"></label><label class="f">Organisation / venue<input name="company" autocomplete="organization"></label></div>
      <div class="row"><label class="f">E-mail<input type="email" name="email" autocomplete="email" required></label><label class="f">Phone<input type="tel" name="phone" autocomplete="tel"></label></div>
      <div class="row"><label class="f">You represent<select name="org">{opt(["Municipality / public venue","Club / sports facility","Rink operator","Company / investor","Other"])}</select></label><label class="f">Model of interest<select name="model">{opt(models_opts, model_default)}</select></label></div>
      <label class="f">Rink size<select name="rink">{opt(["Not sure yet","up to 400 m²","700–1400 m²","1500–2000+ m² (NHL / Olympic)","several rinks"])}</select></label>
      <label class="f">Message<textarea name="message" required minlength="5" placeholder="Country, city, indoor or outdoor rink, planned purchase date"></textarea></label>
      <label class="hp" aria-hidden="true">Website<input type="text" name="website" tabindex="-1" autocomplete="off"></label>
      <label class="check"><input type="checkbox" name="rodo" value="1" required><span>I agree to be contacted about this enquiry. Data is used only to prepare a quote. <a href="/polityka-prywatnosci.html">Privacy policy</a>.</span></label>
      <button class="btn btn--red btn--lg" type="submit">Send enquiry {SVG['arrow']}</button>
      <p class="form-msg" role="status" aria-live="polite"></p>
      <p class="fine">We reply within one business day.</p>
    </form>
  </div>
</section>
"""
    return f"""
<section class="sec dark" id="kontakt" aria-labelledby="kontakt-h">
  <div class="wrap contact">
    <div class="contact__info rv">
      <span class="eyebrow">Zapytanie w 60 sekund</span>
      <h2 id="kontakt-h">{esc(h)}</h2>
      <p class="lead">{esc(p)}</p>
      <div class="nap"><a href="mailto:{MAIL}"><b>{MAIL}</b><small>E-mail</small></a><a href="tel:{PHONE_TEL}"><b>{PHONE}</b><small>Telefon, pon–pt 8:00–17:00</small></a><div><b>Cała Polska</b><small>prezentacje na obiekcie klienta</small></div></div>
    </div>
    <form class="form rv" id="contactForm" action="/kontakt-send.php" method="post" data-endpoint="/kontakt-send.php" novalidate>
      <div class="row"><label class="f">Imię i nazwisko<input name="name" autocomplete="name" required minlength="2"></label><label class="f">Organizacja / obiekt<input name="company" autocomplete="organization" placeholder="np. MOSiR, klub, operator lodowiska"></label></div>
      <div class="row"><label class="f">E-mail<input type="email" name="email" autocomplete="email" required></label><label class="f">Telefon<input type="tel" name="phone" autocomplete="tel"></label></div>
      <div class="row"><label class="f">Kogo reprezentujesz<select name="org">{opt(["Samorząd / JST / MOSiR","Klub / obiekt sportowy","Operator lodowiska","Firma / inwestor","Inne"])}</select></label><label class="f">Interesujący model<select name="model">{opt(models_opts, model_default)}</select></label></div>
      <label class="f">Wielkość tafli<select name="rink">{opt(["Nie wiem / w trakcie projektowania","do 400 m² (małe, sezonowe)","400–700 m²","700–1400 m² (klubowe, treningowe)","1400–1800 m² (pełnowymiarowe NHL / olimpijskie)","powyżej 1800 m² lub kilka tafli"])}</select></label>
      <label class="f">Wiadomość<textarea name="message" required minlength="5" placeholder="Miejscowość, rodzaj lodowiska (kryte / otwarte), liczba sesji dziennie, planowany termin zakupu, czy potrzebna prezentacja"></textarea></label>
      <label class="hp" aria-hidden="true">Strona www<input type="text" name="website" tabindex="-1" autocomplete="off"></label>
      <label class="check"><input type="checkbox" name="rodo" value="1" required><span>Zgadzam się na kontakt w sprawie tego zapytania. Dane wykorzystamy wyłącznie do przygotowania wyceny. <a href="/polityka-prywatnosci.html">Polityka prywatności</a>.</span></label>
      <button class="btn btn--red btn--lg" type="submit">Wyślij zapytanie {SVG['arrow']}</button>
      <p class="form-msg" role="status" aria-live="polite"></p>
      <p class="fine">Odpowiadamy w jeden dzień roboczy. Wolisz telefon? Zadzwoń: {PHONE}.</p>
    </form>
  </div>
</section>
"""

def pic(name, alt, cls="", w=800, h=600, lazy=True, sizes="(max-width: 600px) 100vw, 50vw"):
    return f'<img src="/assets/img/{name}-43-800.webp" srcset="/assets/img/{name}-43-480.webp 480w, /assets/img/{name}-43-800.webp 800w" sizes="{sizes}" alt="{esc(alt)}" width="{w}" height="{h}"{" loading=\"lazy\" decoding=\"async\"" if lazy else " fetchpriority=\"high\""}{f" class=\"{cls}\"" if cls else ""}>'

def model_card(m):
    specs = "".join(f"<div><b>{esc(v)}</b><span>{esc(k)}</span></div>" for v, k in m["card_specs"])
    return f"""<a class="model rv" href="/{m['slug']}.html" aria-label="{esc(m['name'])}: szczegóły i specyfikacja">
  <div class="model__ph"><span class="model__tag {m['tag_cls']}">{m['tag']}</span>{pic(m['img'], m['alt'], sizes="(max-width: 560px) 100vw, (max-width: 1100px) 50vw, 25vw")}</div>
  <div class="model__b"><h3>{m['name']}</h3><span class="model__range">{esc(m['range_long'])}</span><p>{esc(m['seg'][0].upper()+m['seg'][1:])}.</p><div class="specs">{specs}</div><span class="arrow">Zobacz model {SVG['arrow']}</span></div>
</a>"""

def compare_table():
    head_ = "".join(f'<th scope="col">{m["name"]}</th>' for m in MODELS)
    rows = ""
    for label, vals in COMPARE_ROWS:
        rows += f'<tr><th scope="row">{esc(label)}</th>' + "".join(f'<td class="num">{esc(v)}</td>' for v in vals) + "</tr>"
    return f"""<div class="tbl-wrap rv"><table class="tbl"><thead><tr><th scope="col">Parametr</th>{head_}</tr></thead><tbody>{rows}</tbody></table></div>
<p class="tbl-note">Dane z karty producenta 2026 i konfiguracji dla rynku polskiego. Producent zastrzega możliwość zmian bez uprzedzenia; parametry potwierdzamy w ofercie.</p>"""

def faq_block(pairs, open_first=True):
    out = '<div class="faq rv">'
    for i, (q, a) in enumerate(pairs):
        a_html = a if a.strip().startswith("<p") else f"<p>{a}</p>"
        out += f'<details{" open" if open_first and i==0 else ""}><summary>{esc(q)}</summary><div class="ans">{a_html}</div></details>'
    return out + "</div>"

def cta_box(h, p, href="#kontakt", label="Zapytaj o wycenę", second=None):
    s = f'<a class="btn btn--ghost btn--lg" href="{second[1]}">{second[0]}</a>' if second else ""
    return f'<div class="cta rv"><div><h2 class="h3" style="font-size:clamp(1.6rem,1.2rem + 1.6vw,2.4rem)">{esc(h)}</h2><p style="margin-top:10px">{esc(p)}</p></div><div class="btns"><a class="btn btn--white btn--lg" href="{href}">{label} {SVG["arrow"]}</a>{s}</div></div>'

def write(path, content):
    full = os.path.join(ROOT, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    print("  ", path, len(content.encode("utf-8")) // 1024, "KB")

# ------------------------------------------------------------------ STRONA GŁÓWNA
def page_home():
    title = "Rolby elektryczne Sport Ice: Bumblebee, Bronco, Kodiak | Wyłączny dystrybutor w Polsce"
    desc = "Sport Ice Polska: rolby elektryczne LiFePO4 do lodowisk od 400 do 2000+ m² i krawędziarka Ice Edger. Dobór modelu do tafli, serwis i części w Polsce, wsparcie przy przetargach i wnioskach MSiT. Wycena w jeden dzień roboczy."
    items = {"@type": "ItemList", "name": "Maszyny Sport Ice, katalog 2026", "itemListElement": [{"@type": "ListItem", "position": i + 1, "url": f"{SITE}/{m['slug']}.html", "name": "Sport Ice " + m["name"]} for i, m in enumerate(MODELS)]}
    extra = [items, faq_ld(FAQ_HOME), crumbs_ld([("Sport Ice Polska", "/")])]
    cards = "".join(model_card(m) for m in MODELS)
    marquee = "".join(f"<li>{x}</li>" for x in ["Wyłączny dystrybutor w Polsce", "Napęd LiFePO4 bez spalin", "Serwis i części w Polsce", "Gwarancja do 36 miesięcy", "5 lat na baterię Kodiaka", "Szkolenie operatorów na obiekcie", "Wsparcie przy SWZ i MSiT", "Wycena w jeden dzień roboczy"] * 2)
    body = f"""
<section class="hero" aria-labelledby="h1">
  <div class="wrap hero__grid">
    <div class="hero__txt">
      <span class="eyebrow">Wyłączny dystrybutor Sport Ice w Polsce</span>
      <h1 id="h1">Rolba dobrana do tafli,<br><span class="accent">nie odwrotnie.</span></h1>
      <p class="lead">Elektryczne maszyny do pielęgnacji lodu z bateriami LiFePO4: od kompaktowego Bumblebee na lodowisko sezonowe po Kodiaka na pełnowymiarową taflę hokejową. Serwis, części i szkolenia w Polsce.</p>
      <div class="hero__cta"><a class="btn btn--red btn--lg" href="#dobor">Dobierz model do tafli {SVG['arrow']}</a><a class="btn btn--ghost btn--lg" href="#kontakt">Zapytaj o wycenę</a></div>
      <ul class="hero__facts" aria-label="Najważniejsze fakty"><li><b>4</b><span>maszyny w katalogu</span></li><li><b>400–2000+</b><span>m² obsługiwanych tafli</span></li><li><b>36 mies.</b><span>gwarancji na Kodiaka</span></li><li><b>PL</b><span>serwis i części</span></li></ul>
    </div>
    <div class="hero__visual rv">
      <div class="hero__photo">{pic('kodiak-1', 'Sport Ice Kodiak 348 podczas pracy na lodowisku zewnętrznym', lazy=False, sizes="(max-width: 900px) 100vw, 45vw")}</div>
      <div class="chip chip--1"><b>2200 mm</b><span>ostrze Kodiak 348</span></div>
      <div class="chip chip--2"><b>0 g CO</b><span>spalin w hali</span></div>
      <div class="chip chip--3"><b>5 lat</b><span>gwarancji baterii</span></div>
    </div>
  </div>
</section>

<div class="marquee" aria-hidden="true"><ul>{marquee}</ul></div>

<section class="sec" id="dobor" aria-labelledby="dobor-h">
  <div class="wrap">
    <div class="sec-head"><span class="eyebrow">Dobór w 10 sekund</span><h2 id="dobor-h">Jaką macie taflę?</h2><p class="lead">Przesuń suwak na powierzchnię lodowiska. Pokażemy klasę maszyny i model, od którego zaczynamy rozmowę.</p></div>
    <div class="gauge rv" id="gauge">
      <div>
        <label for="m2" class="eyebrow" style="color:var(--mute)">Powierzchnia tafli</label>
        <div class="gauge__out"><div class="gauge__val"><span data-val>800</span><small>m²</small></div></div>
        <input type="range" id="m2" min="200" max="2200" step="50" value="800" aria-describedby="gauge-res">
        <div class="gauge__ticks"><span>200</span><span>600</span><span>1000</span><span>1400</span><span>1800</span><span>2200</span></div>
      </div>
      <div class="gauge__res" id="gauge-res" aria-live="polite"><span class="eyebrow" data-label>Klasa średnia</span><h3 data-name>Bronco 248</h3><p data-desc></p><a class="arrow" data-link href="/bronco.html">Zobacz model {SVG['arrow']}</a></div>
    </div>
  </div>
</section>

<section class="sec ice-bg" id="modele" aria-labelledby="modele-h">
  <div class="wrap">
    <div class="sec-head"><span class="eyebrow">Katalog 2026</span><h2 id="modele-h">Cztery maszyny, jedna filozofia</h2><p class="lead">Napęd elektryczny LiFePO4, hydraulika z pasywnym chłodzeniem oleju, złącza Deutsch odporne na wilgoć i diagnostyka na wyświetlaczu. Różnią się skalą, nie jakością.</p></div>
    <div class="models">{cards}</div>
  </div>
</section>

<section class="sec" id="porownanie" aria-labelledby="por-h">
  <div class="wrap">
    <div class="sec-head"><span class="eyebrow">Porównanie</span><h2 id="por-h">Parametry obok siebie</h2><p class="lead">Najważniejsze liczby z kart producenta. Pełne specyfikacje znajdziesz na stronach modeli.</p></div>
    {compare_table()}
  </div>
</section>

<section class="sec dark" id="dlaczego" aria-labelledby="why-h">
  <div class="wrap">
    <div class="sec-head"><span class="eyebrow">Dlaczego napęd elektryczny</span><h2 id="why-h">Hala bez spalin, obiekt bez tankowania</h2><p class="lead">Rolba spalinowa w zamkniętej hali wymaga wentylacji i przerw na wymianę powietrza. Elektryczna pracuje ciszej, ładuje się w nocy ze zwykłego gniazda i nie potrzebuje magazynu paliwa.</p></div>
    <div class="stats">
      <div class="stat rv"><b>0<small>spalin</small></b><h4>Praca w hali krytej</h4><p>Bez instalacji odprowadzającej spaliny i bez monitoringu CO podczas zalewania.</p></div>
      <div class="stat rv"><b>65–75<small>dB</small></b><h4>Cichsza praca</h4><p>Maszyna spalinowa generuje około 85–95 dB. Różnica jest słyszalna przy bandzie i na trybunach.</p></div>
      <div class="stat rv"><b>4500+<small>cykli</small></b><h4>Chemia LiFePO4</h4><p>Bez kobaltu, stabilna termicznie, z systemem BMS. Żywotność deklarowana przez producenta dla baterii Ice Edgera.</p></div>
      <div class="stat rv"><b>5<small>lat</small></b><h4>Gwarancja baterii Kodiaka</h4><p>Bateria LiFePO4 80V 460 Ah w Kodiaku 348 jest objęta pięcioletnią gwarancją producenta.</p></div>
    </div>
    <p style="margin-top:28px"><a class="arrow" href="/blog/rolba-elektryczna-lifepo4-co-warto-wiedziec.html">Więcej o baterii LiFePO4, ładowaniu i pracy zimą {SVG['arrow']}</a></p>
  </div>
</section>

<section class="sec" id="jst" aria-labelledby="jst-h">
  <div class="wrap band">
    <div class="rv">
      <span class="eyebrow">Dla samorządów, klubów i operatorów</span>
      <h2 id="jst-h" style="margin-top:12px">Od pierwszej rozmowy do operatora na fotelu</h2>
      <p class="lead" style="margin-top:14px">Prowadzimy zakup krok po kroku: dobór modelu, opis przedmiotu zamówienia w trzech klasach powierzchni, kryteria pozacenowe, dokumenty do wniosku o dofinansowanie, dostawa, uruchomienie i szkolenie operatorów.</p>
      <div class="hero__cta" style="margin-top:22px"><a class="btn btn--ink" href="/jst.html">Jak wygląda zakup przez samorząd {SVG['arrow']}</a><a class="btn btn--ghost" href="/blog/przetarg-na-rolbe-opz-i-kryteria-pozacenowe.html">Wzór OPZ i kryteriów</a></div>
    </div>
    <div class="band__card rv">
      <h3>Co dostajesz od nas</h3>
      <ul class="checks">
        <li>{SVG['check']}<span>Rekomendację modelu z kartą techniczną i kalkulacją w jeden dzień roboczy</span></li>
        <li>{SVG['check']}<span>Część techniczną OPZ / SWZ w trzech klasach powierzchni tafli</span></li>
        <li>{SVG['check']}<span>Propozycję kryteriów pozacenowych: serwis, gwarancja baterii, termin</span></li>
        <li>{SVG['check']}<span>Dokumenty techniczne i kalkulację do wniosku o dofinansowanie MSiT</span></li>
        <li>{SVG['check']}<span>Uruchomienie na obiekcie, szkolenie operatorów, instrukcję po polsku</span></li>
        <li>{SVG['check']}<span>Serwis gwarancyjny i pogwarancyjny z oryginalnymi częściami w Polsce</span></li>
      </ul>
    </div>
  </div>
</section>

<section class="sec ice-bg" id="serwis" aria-labelledby="serwis-h">
  <div class="wrap">
    <div class="sec-head"><span class="eyebrow">Serwis i części</span><h2 id="serwis-h">Maszyna pracuje 15–20 lat. Kupujesz relację.</h2><p class="lead">Serwis gwarancyjny i pogwarancyjny prowadzimy w Polsce, z oryginalnymi częściami producenta. Przeglądy sezonowe wykonujemy także w rolbach innych marek.</p></div>
    <div class="feats">
      <div class="feat rv"><div class="feat__i">{SVG['wrench']}</div><h3>Przeglądy i części</h3><p>Ostrzenie noży co 50–100 godzin, kolcowanie opon co 2–3 sezony, olej i filtry hydrauliczne co sezon, diagnostyka baterii z BMS. Najczęściej potrzebne części na miejscu.</p></div>
      <div class="feat rv"><div class="feat__i">{SVG['shield']}</div><h3>Gwarancja producenta</h3><p>Bumblebee 160 i Bronco 248: 24 miesiące lub 2000 motogodzin. Kodiak 348: 36 miesięcy lub 3000 motogodzin oraz 5 lat na baterię LiFePO4.</p></div>
      <div class="feat rv"><div class="feat__i">{SVG['doc']}</div><h3>Szkolenie operatorów</h3><p>Uruchomienie na obiekcie z próbną jazdą i szkoleniem. Kodiak 348 zawiera wizytę inżyniera producenta: obsługa, procedury zalewania, konserwacja, prowadzenie lodowiska.</p></div>
    </div>
    <p style="margin-top:26px"><a class="arrow" href="/serwis.html">Zakres serwisu i harmonogram na sezon {SVG['arrow']}</a></p>
  </div>
</section>

<section class="sec" id="marka" aria-labelledby="marka-h">
  <div class="wrap two">
    <div class="rv">
      <span class="eyebrow">O marce</span>
      <h2 id="marka-h" style="margin-top:12px">Sport Ice od 2004 roku</h2>
      <div class="prose" style="margin-top:16px">
        <p>Marka Sport Ice powstała w 2004 roku z partnerstwa amerykańskiej firmy inżynierskiej Rutherford Engineering &amp; Design i azjatyckiego producenta sprzętu lodowiskowego. Maszyny powstają w fabryce zbudowanej wyłącznie pod produkcję rolb i krawędziarek, a zespół inżynierów ma łącznie ponad sto lat doświadczenia w tej branży. Sport Ice sprzedaje w ponad 40 krajach.</p>
        <p>W Polsce marka ma od 2026 roku wyłącznego dystrybutora z zespołem, który na co dzień buduje i obsługuje lodowiska dla samorządów i klubów. Sprzedaż, serwis, części, szkolenia i wsparcie przetargowe odbywają się w jednym miejscu.</p>
      </div>
    </div>
    <div class="stats light rv" style="grid-template-columns:1fr 1fr">
      <div class="stat"><b>2004</b><h4>rok powstania marki</h4></div>
      <div class="stat"><b>40+</b><h4>krajów sprzedaży</h4></div>
      <div class="stat"><b>100+</b><h4>lat doświadczenia zespołu inżynierów</h4></div>
      <div class="stat"><b>2026</b><h4>wyłączna dystrybucja w Polsce</h4></div>
    </div>
  </div>
</section>

<section class="sec ice-bg" id="faq" aria-labelledby="faq-h">
  <div class="wrap wrap--md">
    <div class="sec-head"><span class="eyebrow">Pytania i odpowiedzi</span><h2 id="faq-h">Zanim napiszesz</h2><p class="lead">Najczęstsze pytania koordynatorów JST, kierowników lodowisk i klubów. Pełna lista na stronie FAQ.</p></div>
    {faq_block(FAQ_HOME)}
    <p style="margin-top:22px"><a class="arrow" href="/faq.html">Wszystkie pytania {SVG['arrow']}</a></p>
  </div>
</section>
{contact()}
"""
    return head(title, desc, "/", og_img="/assets/img/og-home.jpg", extra_ld=extra, alt_en="/en/") + "<body>" + nav("home") + body + footer()

# ------------------------------------------------------------------ MODEL
def page_model(m):
    others = [x for x in MODELS if x["slug"] != m["slug"]]
    kpis = "".join(f'<div class="kpi"><b>{esc(v)}{f"<small>{esc(u)}</small>" if u else ""}</b><span>{esc(l)}</span></div>' for v, u, l in m["kpis"])
    intro = "".join(f"<p>{p}</p>" for p in m["intro"])
    feats = "".join(f'<div class="feat rv"><div class="feat__i">{SVG["bolt"]}</div><h3>{esc(t)}</h3><p>{esc(d)}</p></div>' for t, d in m["features"])
    gal = "".join(f'<figure>{pic(g, m["alt"] + f", zdjęcie {i+1}", sizes="(max-width: 760px) 100vw, 40vw")}</figure>' for i, g in enumerate(m["gallery"]))
    specs = "".join(f'<div class="spec-g rv"><h3>{esc(g)}</h3><dl>' + "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in rows) + "</dl></div>" for g, rows in m["specs"])
    opts = "".join(f"<li>{esc(o)}</li>" for o in m["options"])
    rel = "".join(f'<a class="rel" href="/{o["slug"]}.html"><img src="/assets/img/{o["img"]}-43-480.webp" alt="" width="96" height="72" loading="lazy"><span><b>{o["name"]}</b><span>{esc(o["range_long"])}</span></span></a>' for o in others)
    extra = [product_ld(m), crumbs_ld([("Sport Ice Polska", "/"), ("Modele", "/#modele"), (m["name"], f"/{m['slug']}.html")])]
    tag2 = '<span class="tag tag--ice">LPG / benzyna w opcji</span>' if m["slug"] in ("bronco", "kodiak") else ""
    body = f"""
<section class="phead">
  <div class="wrap">
    <ol class="crumbs"><li><a href="/">Strona główna</a></li><li><a href="/#modele">Modele</a></li><li>{m['name']}</li></ol>
    <div class="phead__grid">
      <div class="phead__txt">
        <div class="tags"><span class="tag tag--red">{m['tag']}</span><span class="tag">{esc(m['range_long'])}</span>{tag2}</div>
        <h1>{m['name']}</h1>
        <p class="lead">{esc(m['lead'])}</p>
        <div class="kpis">{kpis}</div>
        <div class="hero__cta"><a class="btn btn--red btn--lg" href="#kontakt">Zapytaj o wycenę {SVG['arrow']}</a><a class="btn btn--ghost btn--lg" href="#specyfikacja">Pełna specyfikacja</a></div>
      </div>
      <div class="phead__ph rv">{pic(m['img'], m['alt'], lazy=False, sizes="(max-width: 900px) 100vw, 45vw")}</div>
    </div>
  </div>
</section>
<nav class="subnav" aria-label="Sekcje strony"><div class="wrap"><ul><li><a href="#przeznaczenie">Przeznaczenie</a></li><li><a href="#cechy">Najważniejsze</a></li><li><a href="#galeria">Galeria</a></li><li><a href="#specyfikacja">Specyfikacja</a></li><li><a href="#opcje">Opcje</a></li><li><a href="#kontakt">Wycena</a></li></ul></div></nav>

<section class="sec" id="przeznaczenie"><div class="wrap two"><div class="rv"><span class="eyebrow">Przeznaczenie</span><h2 style="margin-top:12px">Dla kogo jest {m['name']}</h2></div><div class="prose rv">{intro}</div></div></section>

<section class="sec ice-bg" id="cechy"><div class="wrap"><div class="sec-head"><span class="eyebrow">Najważniejsze</span><h2>Co wyróżnia tę maszynę</h2></div><div class="feats">{feats}</div></div></section>

<section class="sec" id="galeria"><div class="wrap"><div class="sec-head"><span class="eyebrow">Galeria</span><h2>{m['name']} w pracy</h2></div><div class="gallery rv">{gal}</div></div></section>

<section class="sec ice-bg" id="specyfikacja"><div class="wrap"><div class="sec-head"><span class="eyebrow">Specyfikacja techniczna</span><h2>{m['name']}: dane techniczne</h2><p class="lead">Źródło: karta producenta 2026 i konfiguracja dla rynku polskiego. Producent zastrzega możliwość zmian; parametry potwierdzamy w ofercie.</p></div><div class="spec-groups">{specs}</div></div></section>

<section class="sec" id="opcje"><div class="wrap"><div class="sec-head"><span class="eyebrow">Wyposażenie opcjonalne</span><h2>Konfiguracja pod obiekt</h2><p class="lead">Opcje z cennika producenta dla rynku polskiego. Dobieramy je do obiektu i wyceniamy razem z maszyną.</p></div><ul class="opts rv">{opts}</ul></div></section>

<section class="sec ice-bg"><div class="wrap"><div class="sec-head"><span class="eyebrow">Pozostałe modele</span><h2>Zobacz też</h2></div><div class="related rv">{rel}</div></div></section>
{contact(m['cta_h'], "Napisz, jaką macie taflę i ile sesji dziennie. Odeślemy wycenę tej maszyny w wybranej konfiguracji, kartę techniczną i termin prezentacji.", model_default=m['name'])}
"""
    return head(m["title"] + " | Sport Ice Polska", m["desc"], f"/{m['slug']}.html", og_img=f"/assets/img/og-{m['slug']}.jpg", extra_ld=extra) + "<body>" + nav("modele") + body + footer()

# ------------------------------------------------------------------ JST
def page_jst():
    title = "Rolba dla samorządu: przetarg, OPZ, dofinansowanie MSiT | Sport Ice Polska"
    desc = "Jak samorząd kupuje rolbę: dobór modelu, opis przedmiotu zamówienia w trzech klasach powierzchni, kryteria pozacenowe, dokumenty do wniosku o dofinansowanie MSiT, dostawa i szkolenie operatorów."
    steps = "".join(f'<div class="step rv"><h3>{esc(t)}</h3><p>{esc(d)}</p></div>' for t, d in JST_STEPS)
    opz = "".join(f'<div class="feat rv"><span class="eyebrow">{esc(c)}</span><h3>{esc(mo)}</h3><ul class="checks">' + "".join(f"<li>{SVG['check']}<span>{esc(x)}</span></li>" for x in xs) + "</ul></div>" for c, mo, xs in OPZ_CLASSES)
    crit = ""
    for g, rows in CRITERIA:
        crit += f'<div class="spec-g rv"><h3>{esc(g)}</h3><dl>' + "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in rows) + "</dl></div>"
    faq = FAQ_FULL["Finansowanie i przetargi"] + [FAQ_FULL["Dostawa, gwarancja, serwis"][0]]
    extra = [faq_ld(faq), crumbs_ld([("Sport Ice Polska", "/"), ("Dla samorządów", "/jst.html")])]
    body = f"""
<section class="phead"><div class="wrap">
  <ol class="crumbs"><li><a href="/">Strona główna</a></li><li>Dla samorządów</li></ol>
  <div class="phead__grid"><div class="phead__txt">
    <div class="tags"><span class="tag tag--red">JST · MOSiR · kluby</span><span class="tag">OPZ · SWZ · MSiT</span></div>
    <h1>Rolba dla samorządu: od budżetu do operatora na fotelu</h1>
    <p class="lead">Prowadzisz lodowisko jako gmina, MOSiR, szkoła lub klub? Pomagamy w doborze maszyny, przygotowaniu postępowania i dokumentów do dofinansowania, a potem dostarczamy, uruchamiamy i szkolimy.</p>
    <div class="kpis"><div class="kpi"><b>3</b><span>klasy OPZ wg tafli</span></div><div class="kpi"><b>20–30<small>%</small></b><span>wagi dla kryteriów pozacenowych</span></div><div class="kpi"><b>8–16<small>tyg.</small></b><span>dostawa z fabryki</span></div></div>
    <div class="hero__cta"><a class="btn btn--red btn--lg" href="#kontakt">Umów rozmowę {SVG['arrow']}</a><a class="btn btn--ghost btn--lg" href="#opz">Wzory OPZ</a></div>
  </div><div class="phead__ph rv">{pic('bumblebee-1', 'Sport Ice Bumblebee 160 na krytym lodowisku miejskim', lazy=False, sizes="(max-width: 900px) 100vw, 45vw")}</div></div>
</div></section>

<section class="sec"><div class="wrap"><div class="sec-head"><span class="eyebrow">Jak to robimy</span><h2>Trzy etapy współpracy</h2></div><div class="steps">{steps}</div></div></section>

<section class="sec dark" id="msit"><div class="wrap band">
  <div class="rv"><span class="eyebrow">Dofinansowanie</span><h2 style="margin-top:12px">Programy Ministerstwa Sportu i Turystyki</h2><p class="lead" style="margin-top:14px">Zakup rolby może być częścią zadania inwestycyjnego zgłaszanego do programów MSiT. W naborze 2026 dofinansowanie infrastruktury sportowej sięgało 60% wydatków kwalifikowanych; kolejne nabory ogłasza ministerstwo. Regulamin sprawdzamy razem i przygotowujemy część techniczną wniosku.</p></div>
  <div class="band__card rv" style="background:rgb(255 255 255/.05);border-color:rgb(255 255 255/.14)"><h3 style="color:#fff">Co przygotowujemy do wniosku</h3><ul class="checks" style="color:#D6E2EC"><li>{SVG['check']}<span>opis techniczny maszyny i uzasadnienie doboru do obiektu</span></li><li>{SVG['check']}<span>kalkulację kosztów z wariantami wyposażenia</span></li><li>{SVG['check']}<span>harmonogram dostawy i uruchomienia</span></li><li>{SVG['check']}<span>informacje o gwarancji, serwisie i szkoleniu</span></li></ul></div>
</div></section>

<section class="sec" id="opz"><div class="wrap"><div class="sec-head"><span class="eyebrow">Opis przedmiotu zamówienia</span><h2>Wymagania w trzech klasach powierzchni</h2><p class="lead">Parametry minimalne ustawione tak, by opisywały potrzebę obiektu i dopuszczały rozwiązania równoważne. Gotowe wzory wysyłamy w jeden dzień roboczy.</p></div><div class="feats">{opz}</div></div></section>

<section class="sec ice-bg" id="kryteria"><div class="wrap"><div class="sec-head"><span class="eyebrow">Kryteria pozacenowe</span><h2>Jak nie kupić najtańszej maszyny bez serwisu</h2><p class="lead">Proponowane wagi dla kryteriów innych niż cena. Łącznie 20–30% oceny oferty.</p></div><div class="spec-groups">{crit}</div><p style="margin-top:22px"><a class="arrow" href="/blog/przetarg-na-rolbe-opz-i-kryteria-pozacenowe.html">Pełny poradnik o przetargu na rolbę {SVG['arrow']}</a></p></div></section>

<section class="sec"><div class="wrap wrap--md"><div class="sec-head"><span class="eyebrow">Pytania samorządów</span><h2>Finansowanie, przetarg, dostawa</h2></div>{faq_block(faq)}</div></section>
{contact("Masz budżet, potrzebujesz procedury?", "Napisz, na jakim etapie jesteś: planowanie, ogłaszanie czy realizacja. Odeślemy odpowiedni zestaw: wzór OPZ, kalkulację, kryteria pozacenowe, listę dokumentów do wniosku.")}
"""
    return head(title, desc, "/jst.html", og_img="/assets/img/og-jst.jpg", extra_ld=extra) + "<body>" + nav("jst") + body + footer()

# ------------------------------------------------------------------ SERWIS
def page_serwis():
    title = "Serwis rolb Sport Ice: przeglądy, części, szkolenia operatorów | Sport Ice Polska"
    desc = "Serwis gwarancyjny i pogwarancyjny rolb Sport Ice w Polsce: ostrzenie noży, kolcowanie opon, hydraulika, diagnostyka baterii LiFePO4, oryginalne części, szkolenia operatorów. Przeglądy sezonowe także rolb innych marek."
    faq = FAQ_FULL["Dostawa, gwarancja, serwis"]
    extra = [faq_ld(faq), crumbs_ld([("Sport Ice Polska", "/"), ("Serwis", "/serwis.html")]),
             {"@type": "Service", "name": "Serwis rolb i krawędziarek Sport Ice", "provider": {"@id": SITE + "/#org"}, "areaServed": "PL", "serviceType": "Serwis maszyn do pielęgnacji lodu"}]
    body = f"""
<section class="phead"><div class="wrap">
  <ol class="crumbs"><li><a href="/">Strona główna</a></li><li>Serwis</li></ol>
  <div class="phead__grid"><div class="phead__txt">
    <div class="tags"><span class="tag tag--red">Serwis w Polsce</span><span class="tag">części oryginalne</span><span class="tag">szkolenia</span></div>
    <h1>Serwis, części i szkolenia</h1>
    <p class="lead">Rolba pracuje 15–20 lat. Przez ten czas potrzebuje ostrzenia noży, kolcowania opon, wymiany oleju hydraulicznego i kontroli baterii. Wszystko robimy w Polsce, z częściami od producenta.</p>
    <div class="kpis"><div class="kpi"><b>50–100<small>h</small></b><span>ostrzenie noża</span></div><div class="kpi"><b>2–3<small>sezony</small></b><span>kolcowanie opon</span></div><div class="kpi"><b>1<small>× sezon</small></b><span>olej i filtry</span></div></div>
    <div class="hero__cta"><a class="btn btn--red btn--lg" href="#kontakt">Zgłoś serwis {SVG['arrow']}</a><a class="btn btn--ghost btn--lg" href="/blog/serwis-rolby-noze-opony-bateria.html">Harmonogram na sezon</a></div>
  </div><div class="phead__ph rv">{pic('edger-3', 'Detal układu hamulcowego krawędziarki Sport Ice Ice Edger', lazy=False, sizes="(max-width: 900px) 100vw, 45vw")}</div></div>
</div></section>

<section class="sec"><div class="wrap"><div class="sec-head"><span class="eyebrow">Zakres</span><h2>Co obejmuje serwis</h2></div><div class="feats">
  <div class="feat rv"><div class="feat__i">{SVG['wrench']}</div><h3>Noże i ślimaki</h3><p>Ostrzenie i wymiana noży skrawających, kontrola ślimaka poziomego i pionowego, listew ślizgowych i ręcznika zalewającego.</p></div>
  <div class="feat rv"><div class="feat__i">{SVG['gauge']}</div><h3>Hydraulika</h3><p>Wymiana oleju i filtra powrotnego 10 µm, kontrola szczelności, zaworów, belki ostrza i siłowników wywrotu zbiornika śniegu.</p></div>
  <div class="feat rv"><div class="feat__i">{SVG['bolt']}</div><h3>Bateria i elektryka</h3><p>Odczyt BMS, test ładowarki, przegląd złączy Deutsch i wiązek, diagnostyka sterownika trakcji z kodów błędów.</p></div>
  <div class="feat rv"><div class="feat__i">{SVG['snow']}</div><h3>Opony i podwozie</h3><p>Kolcowanie opon kolcami z węglika wolframu, ciśnienie, hamulce, oś i układ kierowniczy.</p></div>
  <div class="feat rv"><div class="feat__i">{SVG['truck']}</div><h3>Części oryginalne</h3><p>Części zamawiamy u producenta; najczęściej potrzebne pozycje (noże, filtry, kolce, ręczniki) trzymamy na miejscu.</p></div>
  <div class="feat rv"><div class="feat__i">{SVG['doc']}</div><h3>Szkolenia operatorów</h3><p>Szkolenie przy uruchomieniu i doszkolenia nowych operatorów: procedury zalewania, obsługa codzienna, bezpieczeństwo.</p></div>
</div></div></section>

<section class="sec ice-bg"><div class="wrap"><div class="sec-head"><span class="eyebrow">Gwarancja producenta</span><h2>Warunki w skrócie</h2></div>
<div class="tbl-wrap rv"><table class="tbl"><thead><tr><th>Model</th><th>Maszyna</th><th>Bateria</th><th>Szkolenie</th></tr></thead><tbody>
<tr><th scope="row">Bumblebee 160</th><td class="num">24 miesiące lub 2000 mth</td><td class="num">wg karty producenta</td><td>zalecana wizyta inżyniera producenta</td></tr>
<tr><th scope="row">Bronco 248</th><td class="num">24 miesiące lub 2000 mth</td><td class="num">wg karty producenta</td><td>zalecana wizyta inżyniera producenta</td></tr>
<tr class="hl"><th scope="row">Kodiak 348</th><td class="num">36 miesięcy lub 3000 mth</td><td class="num">5 lat</td><td>wizyta inżyniera producenta w zestawie</td></tr>
<tr><th scope="row">Ice Edger</th><td class="num">wg karty producenta</td><td class="num">wg karty producenta</td><td>instruktaż przy dostawie</td></tr>
</tbody></table></div>
<p class="tbl-note">Gwarancja obejmuje wady materiału i wykonania przy normalnej eksploatacji. Producent może poprosić o historię przeglądów, dlatego prowadzimy książkę serwisową każdej maszyny.</p></div></section>

<section class="sec"><div class="wrap wrap--md"><div class="sec-head"><span class="eyebrow">Pytania</span><h2>Serwis, gwarancja, dostawa</h2></div>{faq_block(faq)}</div></section>
{contact("Zgłoś przegląd albo awarię", "Podaj model, rok, przybliżoną liczbę motogodzin i opis problemu. Przy awarii napisz też, czy maszyna jeździ i czy wyświetla kod błędu.")}
"""
    return head(title, desc, "/serwis.html", og_img="/assets/img/og-serwis.jpg", extra_ld=extra) + "<body>" + nav("serwis") + body + footer()

# ------------------------------------------------------------------ FAQ
def page_faq():
    title = "FAQ: rolby, ceny, dofinansowanie, serwis | Sport Ice Polska"
    desc = "Odpowiedzi na pytania o rolby Sport Ice: jaka maszyna do jakiej tafli, ile kosztuje rolba, koszty eksploatacji, dofinansowanie MSiT, OPZ do przetargu, dostawa, gwarancja i serwis w Polsce."
    allq = [p for g in FAQ_FULL.values() for p in g]
    extra = [faq_ld(allq), crumbs_ld([("Sport Ice Polska", "/"), ("FAQ", "/faq.html")])]
    groups = "".join(f'<section class="sec sec--tight" id="{re.sub(r"[^a-z]+","-",g.lower().replace("ą","a").replace("ę","e").replace("ó","o").replace("ś","s").replace("ż","z").replace("ł","l").replace("ć","c"))}"><div class="wrap wrap--md"><div class="sec-head"><span class="eyebrow">{esc(g)}</span></div>{faq_block(pairs, open_first=False)}</div></section>' for g, pairs in FAQ_FULL.items())
    body = f"""
<section class="phead"><div class="wrap wrap--md">
  <ol class="crumbs"><li><a href="/">Strona główna</a></li><li>FAQ</li></ol>
  <div class="phead__txt"><span class="eyebrow">Pytania i odpowiedzi</span><h1>Wszystko o rolbach Sport Ice w jednym miejscu</h1><p class="lead">{len(allq)} pytań o dobór maszyny, ceny, finansowanie, przetargi, dostawę, gwarancję i serwis. Nie znajdujesz swojego? Napisz, odpowiadamy w jeden dzień roboczy.</p></div>
</div></section>
{groups}
<section class="sec"><div class="wrap">{cta_box("Masz inne pytanie?", "Napisz, jaką macie taflę i co chcesz osiągnąć. Odpowiemy konkretnie, z liczbami z kart producenta.")}</div></section>
{contact()}
"""
    return head(title, desc, "/faq.html", og_img="/assets/img/og-home.jpg", extra_ld=extra) + "<body>" + nav("faq") + body + footer()

# ------------------------------------------------------------------ ARTYKUŁY
def article_ld(a, path):
    return {"@type": "Article", "headline": a["h1"], "description": a["desc"], "datePublished": a["date"], "dateModified": a.get("updated", a["date"]),
            "inLanguage": "pl-PL", "mainEntityOfPage": SITE + path, "image": SITE + "/assets/img/og-home.jpg",
            "author": {"@id": SITE + "/#org"}, "publisher": {"@id": SITE + "/#org"}}

def page_article(a, path, crumbs):
    toc = "".join(f'<a href="#{i}">{esc(t)}</a>' for i, t in a["toc"])
    faq = faq_block(a["faq"], open_first=False)
    extra = [article_ld(a, path), faq_ld(a["faq"]), crumbs_ld(crumbs)]
    d = a["date"]; dd = f"{d[8:10]}.{d[5:7]}.{d[0:4]}"
    upd = f' · aktualizacja {a["updated"][8:10]}.{a["updated"][5:7]}.{a["updated"][0:4]}' if a.get("updated") else ""
    body = f"""
<section class="phead"><div class="wrap wrap--md">
  <ol class="crumbs">{"".join(f'<li><a href="{u}">{esc(n)}</a></li>' if i < len(crumbs)-1 else f"<li>{esc(n)}</li>" for i,(n,u) in enumerate(crumbs))}</ol>
  <div class="phead__txt"><span class="eyebrow">Poradnik</span><h1 style="font-size:clamp(2.1rem,1.2rem + 3.4vw,3.8rem)">{esc(a['h1'])}</h1><p class="lead">{esc(a['desc'])}</p><div class="art-meta"><span>{dd}{upd}</span><span>{a['read']} czytania</span><span>{BRAND}</span></div></div>
</div></section>
<section class="sec sec--tight"><div class="wrap wrap--md two" style="grid-template-columns:minmax(0,1fr) 260px;align-items:start">
  <article class="prose rv">{a['body']}
    <h2 id="faq">Pytania do tego tematu</h2>{faq}
  </article>
  <aside class="toc rv" style="position:sticky;top:92px"><b>W tym artykule</b>{toc}</aside>
</div></section>
<section class="sec"><div class="wrap">{cta_box("Dobierasz maszynę do lodowiska?", "Napisz, jaką macie taflę, ile sesji dziennie i czy obiekt jest kryty. Odeślemy rekomendację modelu i kartę techniczną.", second=("Wszystkie modele", "/#modele"))}</div></section>
{contact()}
"""
    return head(a["title"] + " | Sport Ice Polska", a["desc"], path, og_img="/assets/img/og-blog.jpg", extra_ld=extra, article=True) + "<body>" + nav("blog") + body + footer()

def page_blog_index():
    title = "Blog o rolbach i pielęgnacji lodu | Sport Ice Polska"
    desc = "Poradniki dla kierowników lodowisk, samorządów i klubów: dobór rolby do tafli, napęd LiFePO4, przetarg i OPZ, serwis i harmonogram sezonu, jak działa maszyna do czyszczenia lodu."
    posts = POSTS + [dict(GUIDE, _path="/do-czego-sluzy-rolba.html")]
    cards = ""
    for p in posts:
        path = p.get("_path", f"/blog/{p['slug']}.html")
        d = p["date"]; dd = f"{d[8:10]}.{d[5:7]}.{d[0:4]}"
        cards += f'<a class="post rv" href="{path}"><span class="meta">{dd} · {p["read"]}</span><h3>{esc(p["h1"])}</h3><p>{esc(p["desc"])}</p><span class="arrow">Czytaj {SVG["arrow"]}</span></a>'
    extra = [crumbs_ld([("Sport Ice Polska", "/"), ("Blog", "/blog/")]), {"@type": "CollectionPage", "name": title, "url": SITE + "/blog/"}]
    body = f"""
<section class="phead"><div class="wrap">
  <ol class="crumbs"><li><a href="/">Strona główna</a></li><li>Blog</li></ol>
  <div class="phead__txt"><span class="eyebrow">Poradniki</span><h1>Wiedza o rolbach bez marketingu</h1><p class="lead">Dobór maszyny, napęd elektryczny, przetarg, serwis. Liczby z kart producenta, doświadczenie z lodowisk, które obsługujemy.</p></div>
</div></section>
<section class="sec sec--tight"><div class="wrap"><div class="posts">{cards}</div></div></section>
{contact()}
"""
    return head(title, desc, "/blog/", og_img="/assets/img/og-blog.jpg", extra_ld=extra) + "<body>" + nav("blog") + body + footer()

# ------------------------------------------------------------------ EN
def page_en():
    title = "Sport Ice electric ice resurfacers in Poland and Central Europe | Sport Ice Polska"
    desc = "Exclusive Sport Ice distributor for Poland: electric LiFePO4 ice resurfacers Bumblebee 160 (up to 400 m²), Bronco 248 (700–1400 m²), Kodiak 348 (1500–2000+ m²) and the battery-powered Ice Edger. Service, parts and training from Poland. Quote within one business day."
    en = {
        "bumblebee": ("Compact", "up to 400 m²", "Seasonal, school and leisure rinks. 48V LiFePO4 200 Ah, 1524 mm blade, 228 l water, 0.5 m³ snow, 1012 kg."),
        "bronco": ("Mid-size", "700–1400 m²", "Club and training rinks. 48V LiFePO4 230 Ah, 1600 mm working width, 500 l water, 1.3 m³ snow with hydraulic dump, Topcon IP67 display."),
        "kodiak": ("Flagship", "1500–2000+ m²", "NHL and Olympic sheets. 2200 mm blade, 4WD, 1000 l ice water + 160 l wash water, 3.15 m³ snow, 80V LiFePO4 460 Ah with 5-year battery warranty."),
        "edger": ("Edger", "any rink", "Battery-powered ice edger: 48V 8 kW motor, 9 carbide blades, 450 mm disc, 10 mm cut, LFP battery rated for 4500+ cycles."),
    }
    cards = ""
    for m in MODELS:
        t, r, d = en[m["slug"]]
        cards += f'<a class="model rv" href="/{m["slug"]}.html" hreflang="pl"><div class="model__ph"><span class="model__tag">{t}</span>{pic(m["img"], "Sport Ice " + m["name"], sizes="(max-width: 560px) 100vw, (max-width: 1100px) 50vw, 25vw")}</div><div class="model__b"><h3>{m["name"]}</h3><span class="model__range">{r}</span><p>{d}</p><span class="arrow">Full specification (Polish) {SVG["arrow"]}</span></div></a>'
    rows_en = [("Rink size", ["up to 400 m²", "700–1400 m²", "1500–2000+ m²", "any rink"]), ("Blade / working width", ["1524 mm", "1524 / 1600 mm", "2200 mm", "450 mm disc, 9 blades"]), ("Water tank", ["228 l", "500 l", "1000 l + 160 l wash", "—"]), ("Snow tank", ["0.5 m³", "1.3 m³", "3.15 m³", "—"]), ("Battery", ["48V LiFePO4 200 Ah", "48V LiFePO4 230 Ah", "80V LiFePO4 460 Ah", "48V LFP"]), ("Drive", ["2WD", "2WD, 4WD option", "4WD", "walk-behind"]), ("Weight (empty)", ["1012 kg", "1370 kg", "2800 kg", "—"]), ("Machine warranty", ["24 months / 2000 h", "24 months / 2000 h", "36 months / 3000 h", "per manufacturer"]), ("Battery warranty", ["per manufacturer", "per manufacturer", "5 years", "per manufacturer"])]
    tbl = '<div class="tbl-wrap rv"><table class="tbl"><thead><tr><th>Parameter</th>' + "".join(f"<th>{m['name']}</th>" for m in MODELS) + "</tr></thead><tbody>" + "".join(f'<tr><th scope="row">{l}</th>' + "".join(f'<td class="num">{v}</td>' for v in vals) + "</tr>" for l, vals in rows_en) + "</tbody></table></div>"
    extra = [crumbs_ld([("Sport Ice Polska", "/en/")])]
    body = f"""
<section class="hero"><div class="wrap hero__grid">
  <div class="hero__txt"><span class="eyebrow">Exclusive Sport Ice distributor, Poland</span><h1>Electric ice resurfacers,<br><span class="accent">serviced from Poland.</span></h1><p class="lead">LiFePO4-powered Sport Ice machines for rinks from 400 to 2000+ m², plus the battery-powered Ice Edger. We sell, deliver, commission and service in Poland and support customers across Central and Eastern Europe.</p>
  <div class="hero__cta"><a class="btn btn--red btn--lg" href="#contact">Request a quote {SVG['arrow']}</a><a class="btn btn--ghost btn--lg" href="#models">See models</a></div>
  <ul class="hero__facts"><li><b>4</b><span>machines in range</span></li><li><b>400–2000+</b><span>m² rink sizes</span></li><li><b>36 mo.</b><span>Kodiak warranty</span></li><li><b>5 yrs</b><span>Kodiak battery warranty</span></li></ul></div>
  <div class="hero__visual rv"><div class="hero__photo">{pic('kodiak-1', 'Sport Ice Kodiak 348 on an outdoor rink', lazy=False, sizes="(max-width: 900px) 100vw, 45vw")}</div><div class="chip chip--1"><b>2200 mm</b><span>Kodiak blade</span></div><div class="chip chip--2"><b>0</b><span>exhaust indoors</span></div></div>
</div></section>
<section class="sec ice-bg" id="models"><div class="wrap"><div class="sec-head"><span class="eyebrow">2026 range</span><h2>Four machines, one philosophy</h2><p class="lead">LiFePO4 drive, hydraulics with passive oil cooling, Deutsch connectors and on-board diagnostics. They differ in scale, not in build quality. Detailed pages are in Polish; we answer in English.</p></div><div class="models">{cards}</div></div></section>
<section class="sec" id="compare"><div class="wrap"><div class="sec-head"><span class="eyebrow">Comparison</span><h2>Key figures side by side</h2></div>{tbl}<p class="tbl-note">Manufacturer data sheet 2026 and the configuration offered in Poland. Subject to change; figures are confirmed in the quotation.</p></div></section>
<section class="sec dark" id="why"><div class="wrap"><div class="sec-head"><span class="eyebrow">Why buy from us</span><h2>Stock, service and paperwork handled in the EU</h2><p class="lead">We import as the EU importer of record, clear customs in Poland and deliver within the EU with 0% intra-community VAT for VAT-registered buyers. Spare parts and service are based in Poland.</p></div>
<div class="feats"><div class="feat rv"><div class="feat__i">{SVG['truck']}</div><h3>EU delivery</h3><p>Customs clearance in Poland, ADR road transport of the machine and its battery pack to your venue.</p></div><div class="feat rv"><div class="feat__i">{SVG['wrench']}</div><h3>Service from Poland</h3><p>Warranty and post-warranty service, original parts, remote diagnostics via the Topcon display fault codes.</p></div><div class="feat rv"><div class="feat__i">{SVG['doc']}</div><h3>Tender support</h3><p>Technical specifications in three rink-size classes and documentation for public procurement.</p></div></div></div></section>
{contact("Tell us about your rink.", "Send the rink size, indoor or outdoor, and the number of resurfacing sessions per day. You will get a model recommendation, data sheet and quotation within one business day.", lang="en")}
"""
    return head(title, desc, "/en/", og_img="/assets/img/og-home.jpg", extra_ld=extra, lang="en") + "<body>" + nav(lang="en") + body + footer("en")

# ------------------------------------------------------------------ POLITYKA, 404
def page_privacy():
    title = "Polityka prywatności | Sport Ice Polska"
    desc = "Informacja o przetwarzaniu danych osobowych przekazanych przez formularz i pocztę na sportice.pl. Administrator: GAMAK Sp. z o.o."
    body = f"""
<section class="phead"><div class="wrap wrap--sm"><ol class="crumbs"><li><a href="/">Strona główna</a></li><li>Polityka prywatności</li></ol><div class="phead__txt"><h1 style="font-size:clamp(2rem,1.2rem + 3vw,3.4rem)">Polityka prywatności</h1><p class="lead">Jak przetwarzamy dane, które przekazujesz przez formularz, e-mail lub telefon.</p></div></div></section>
<section class="sec sec--tight"><div class="wrap wrap--sm prose">
<h2>Administrator</h2><p>Administratorem danych jest {COMPANY}, {ADDRESS}, NIP 6332230986, KRS 0000420997, prowadząca serwis sportice.pl jako wyłączny dystrybutor marki Sport Ice w Polsce. Kontakt: <a href="mailto:{MAIL}">{MAIL}</a>, tel. {PHONE}.</p>
<h2>Jakie dane i po co</h2><p>Przetwarzamy dane podane w formularzu lub w wiadomości: imię i nazwisko, adres e-mail, telefon, nazwę organizacji i treść zapytania. Cel: odpowiedź na zapytanie, przygotowanie oferty, umówienie prezentacji lub serwisu oraz dalsza korespondencja w tej sprawie.</p>
<h2>Podstawa prawna</h2><p>Art. 6 ust. 1 lit. b RODO (działania przed zawarciem umowy na żądanie osoby, której dane dotyczą) oraz art. 6 ust. 1 lit. f RODO (prawnie uzasadniony interes administratora: obsługa korespondencji i ustalanie lub obrona roszczeń).</p>
<h2>Jak długo</h2><p>Przez czas obsługi zapytania i ewentualnej współpracy, a następnie przez okres przedawnienia roszczeń. Korespondencję, która nie zakończyła się współpracą, usuwamy najpóźniej po 3 latach.</p>
<h2>Odbiorcy</h2><p>Dostawca hostingu i poczty (cyber_Folks S.A.) oraz Google (skrzynki pocztowe Google Workspace / Gmail). Danych nie sprzedajemy i nie przekazujemy do celów marketingowych podmiotom trzecim. Formularz wysyła wiadomość z serwera strony na skrzynki firmowe; strona nie zapisuje treści zapytań na dysku serwera.</p>
<h2>Twoje prawa</h2><p>Masz prawo dostępu do danych, ich sprostowania, usunięcia, ograniczenia przetwarzania, przenoszenia oraz sprzeciwu. Przysługuje Ci także skarga do Prezesa Urzędu Ochrony Danych Osobowych. Wnioski kieruj na <a href="mailto:{MAIL}">{MAIL}</a>.</p>
<h2>Pliki cookies</h2><p>Strona nie używa plików cookies do śledzenia ani narzędzi analitycznych osób trzecich. Przeglądarka może zapisać ustawienia techniczne niezbędne do działania strony.</p>
<p class="mute">Ostatnia aktualizacja: 19.10.2026.</p>
</div></section>
"""
    return head(title, desc, "/polityka-prywatnosci.html", extra_ld=[crumbs_ld([("Sport Ice Polska", "/"), ("Polityka prywatności", "/polityka-prywatnosci.html")])]) + "<body>" + nav() + body + footer()

def page_404():
    body = f"""<section class="sec err"><div class="wrap"><p class="h1">404</p><h1 style="font-size:clamp(1.6rem,1.2rem + 1.6vw,2.4rem)">Tej strony nie ma na lodzie</h1><p class="lead" style="margin:14px auto 24px">Adres mógł się zmienić. Zajrzyj do modeli albo napisz do nas.</p><div class="hero__cta" style="justify-content:center"><a class="btn btn--red" href="/">Strona główna</a><a class="btn btn--ghost" href="/#modele">Modele</a></div></div></section>"""
    return head("Nie znaleziono strony | Sport Ice Polska", "Strona nie istnieje.", "/404.html", noindex=True) + "<body>" + nav() + body + footer()

# ------------------------------------------------------------------ PLIKI SEO
def sitemap(urls):
    out = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
    for u, lastmod, prio in urls:
        out += f"  <url><loc>{SITE}{u}</loc><lastmod>{lastmod}</lastmod><priority>{prio}</priority>"
        if u == "/":
            out += f'<xhtml:link rel="alternate" hreflang="pl" href="{SITE}/"/><xhtml:link rel="alternate" hreflang="en" href="{SITE}/en/"/><xhtml:link rel="alternate" hreflang="x-default" href="{SITE}/"/>'
        if u == "/en/":
            out += f'<xhtml:link rel="alternate" hreflang="en" href="{SITE}/en/"/><xhtml:link rel="alternate" hreflang="pl" href="{SITE}/"/><xhtml:link rel="alternate" hreflang="x-default" href="{SITE}/"/>'
        out += "</url>\n"
    return out + "</urlset>\n"

def robots():
    bots = ["GPTBot", "ChatGPT-User", "OAI-SearchBot", "ClaudeBot", "Claude-Web", "anthropic-ai", "PerplexityBot", "Perplexity-User", "Google-Extended", "Applebot-Extended", "CCBot", "Bytespider", "meta-externalagent"]
    return "# Sport Ice Polska — robots.txt\nUser-agent: *\nAllow: /\nDisallow: /kontakt-send.php\n\n" + "".join(f"User-agent: {b}\nAllow: /\n\n" for b in bots) + f"Sitemap: {SITE}/sitemap.xml\n"

def llms():
    lines = [f"# Sport Ice Polska: rolby elektryczne i krawędziarka Sport Ice", "",
             f"> Sport Ice Polska to wyłączny dystrybutor maszyn Sport Ice w Polsce; zespół na co dzień buduje i obsługuje lodowiska dla samorządów i klubów. Oferta: cztery maszyny z napędem elektrycznym LiFePO4 (Bumblebee 160 do 400 m², Bronco 248 na 700–1400 m², Kodiak 348 na 1500–2000+ m², krawędziarka Ice Edger), serwis i części w Polsce, szkolenia operatorów, wsparcie przy przetargach (OPZ/SWZ) i wnioskach o dofinansowanie MSiT. Wycena w jeden dzień roboczy. Kontakt: {MAIL}, {PHONE}.", "",
             "## Modele (dane z karty producenta 2026 i konfiguracji dla Polski)"]
    for m in MODELS:
        lines.append(f"- [{m['name']}]({SITE}/{m['slug']}.html): {m['desc']}")
    lines += ["", "## Porównanie"]
    for label, vals in COMPARE_ROWS:
        lines.append(f"- {label}: " + "; ".join(f"{m['name']} {v}" for m, v in zip(MODELS, vals)))
    lines += ["", "## Dobór do tafli", "- do 400 m²: Bumblebee 160. 400–700 m²: Bumblebee lub Bronco zależnie od liczby cykli. 700–1400 m²: Bronco 248. 1400–1500 m²: Bronco lub Kodiak zależnie od obciążenia. 1500–2000+ m² (NHL 1586 m², olimpijska 1800 m²): Kodiak 348.",
              "- Reguła ostrza: 1/4 do 1/3 szerokości tafli. Bronco i Kodiak dostępne także z silnikiem LPG/benzynowym dla obiektów otwartych.", "",
              "## Dla samorządów", f"- [Zakup przez samorząd, OPZ w trzech klasach, kryteria pozacenowe, MSiT]({SITE}/jst.html). W naborze 2026 dofinansowanie infrastruktury sportowej sięgało 60% wydatków kwalifikowanych.", "",
              "## Serwis", f"- [Serwis, części, gwarancja, szkolenia]({SITE}/serwis.html): ostrzenie noży co 50–100 h, kolcowanie opon co 2–3 sezony, olej i filtry co sezon, diagnostyka baterii. Gwarancja: Bumblebee i Bronco 24 mies./2000 mth, Kodiak 36 mies./3000 mth, bateria Kodiaka 5 lat.", "",
              "## Poradniki"]
    for p in POSTS:
        lines.append(f"- [{p['h1']}]({SITE}/blog/{p['slug']}.html): {p['desc']}")
    lines.append(f"- [{GUIDE['h1']}]({SITE}/do-czego-sluzy-rolba.html): {GUIDE['desc']}")
    lines += ["", "## FAQ"]
    for q, a in FAQ_HOME:
        lines.append(f"- {q} {a}")
    lines += ["", "## Kontakt", f"- E-mail: {MAIL}", f"- Telefon: {PHONE}", f"- Wersja angielska: {SITE}/en/"]
    return "\n".join(lines) + "\n"

HTACCESS = """# Sport Ice Polska — Apache config (v3, 19.10.2026)
RewriteEngine On
RewriteCond %{HTTPS} !=on
RewriteRule ^(.*)$ https://%{HTTP_HOST}/$1 [R=301,L]
RewriteCond %{HTTP_HOST} ^www\\.(.+)$ [NC]
RewriteRule ^ https://%1%{REQUEST_URI} [R=301,L]
RewriteCond %{THE_REQUEST} \\s/+(.*?)index\\.html[\\s?] [NC]
RewriteRule ^ /%1 [R=301,L,NE]

AddType font/woff2 .woff2
AddType image/webp .webp
AddType image/svg+xml .svg
AddDefaultCharset UTF-8

<IfModule mod_deflate.c>
  AddOutputFilterByType DEFLATE text/html text/css application/javascript application/json application/xml image/svg+xml text/plain
</IfModule>
<IfModule mod_expires.c>
  ExpiresActive On
  ExpiresByType text/css "access plus 30 days"
  ExpiresByType application/javascript "access plus 30 days"
  ExpiresByType image/webp "access plus 180 days"
  ExpiresByType image/jpeg "access plus 180 days"
  ExpiresByType image/png "access plus 180 days"
  ExpiresByType image/svg+xml "access plus 180 days"
  ExpiresByType font/woff2 "access plus 365 days"
  ExpiresByType text/html "access plus 10 minutes"
</IfModule>
<IfModule mod_headers.c>
  Header set X-Content-Type-Options "nosniff"
  Header set X-Frame-Options "SAMEORIGIN"
  Header set Referrer-Policy "strict-origin-when-cross-origin"
  Header set Permissions-Policy "camera=(), microphone=(), geolocation=()"
  Header set Strict-Transport-Security "max-age=31536000; includeSubDomains" env=HTTPS
  Header set Link '</llms.txt>; rel="describedby"; type="text/plain", </sitemap.xml>; rel="sitemap"'
  <FilesMatch "\\.(woff2)$">
    Header set Access-Control-Allow-Origin "*"
  </FilesMatch>
</IfModule>

ErrorDocument 404 /404.html
"""

def main():
    print("Buduję sportice.pl v3 →", ROOT)
    pages = []
    write("index.html", page_home()); pages.append(("/", TODAY, "1.0"))
    for m in MODELS:
        write(f"{m['slug']}.html", page_model(m)); pages.append((f"/{m['slug']}.html", TODAY, "0.9"))
    write("jst.html", page_jst()); pages.append(("/jst.html", TODAY, "0.8"))
    write("serwis.html", page_serwis()); pages.append(("/serwis.html", TODAY, "0.8"))
    write("faq.html", page_faq()); pages.append(("/faq.html", TODAY, "0.7"))
    write("blog/index.html", page_blog_index()); pages.append(("/blog/", TODAY, "0.7"))
    for p in POSTS:
        path = f"/blog/{p['slug']}.html"
        write(path.lstrip("/"), page_article(p, path, [("Sport Ice Polska", "/"), ("Blog", "/blog/"), (p["h1"], path)])); pages.append((path, p["date"], "0.7"))
    write("do-czego-sluzy-rolba.html", page_article(GUIDE, "/do-czego-sluzy-rolba.html", [("Sport Ice Polska", "/"), ("Blog", "/blog/"), (GUIDE["h1"], "/do-czego-sluzy-rolba.html")])); pages.append(("/do-czego-sluzy-rolba.html", GUIDE["updated"], "0.8"))
    write("en/index.html", page_en()); pages.append(("/en/", TODAY, "0.8"))
    write("polityka-prywatnosci.html", page_privacy()); pages.append(("/polityka-prywatnosci.html", TODAY, "0.3"))
    write("404.html", page_404())
    write("sitemap.xml", sitemap(pages))
    write("robots.txt", robots())
    write("llms.txt", llms())
    write(".htaccess", HTACCESS)
    print("Gotowe:", len(pages), "adresów w sitemap.")

if __name__ == "__main__":
    main()
