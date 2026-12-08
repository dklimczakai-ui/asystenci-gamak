/* Sport Ice Polska — skrypt strony v3 (19.10.2026). Bez zależności. */
(function () {
  'use strict';
  var d = document;

  // Pasek nawigacji: cień po przewinięciu
  var nav = d.getElementById('nav');
  if (nav) {
    var onScroll = function () { nav.classList.toggle('is-scrolled', window.scrollY > 12); };
    onScroll(); window.addEventListener('scroll', onScroll, { passive: true });
  }

  // Menu mobilne
  var burger = d.getElementById('burger'), menu = d.getElementById('menu');
  if (burger && menu) {
    var setMenu = function (open) {
      menu.classList.toggle('is-open', open);
      burger.setAttribute('aria-expanded', String(open));
      d.body.style.overflow = open ? 'hidden' : '';
    };
    burger.addEventListener('click', function () { setMenu(!menu.classList.contains('is-open')); });
    menu.addEventListener('click', function (e) { if (e.target.tagName === 'A') setMenu(false); });
    d.addEventListener('keydown', function (e) { if (e.key === 'Escape') setMenu(false); });
  }

  // Odsłanianie sekcji przy przewijaniu
  var rv = d.querySelectorAll('.rv');
  if ('IntersectionObserver' in window && rv.length) {
    var io = new IntersectionObserver(function (es) {
      es.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
    }, { threshold: 0.1, rootMargin: '0px 0px -40px 0px' });
    rv.forEach(function (el) { io.observe(el); });
  } else { rv.forEach(function (el) { el.classList.add('in'); }); }

  // Podświetlenie aktywnej sekcji w podmenu strony
  var sub = d.querySelector('.subnav');
  if (sub && 'IntersectionObserver' in window) {
    var links = sub.querySelectorAll('a[href^="#"]');
    var map = {};
    links.forEach(function (a) { var s = d.querySelector(a.getAttribute('href')); if (s) map[s.id] = a; });
    var io2 = new IntersectionObserver(function (es) {
      es.forEach(function (en) {
        if (en.isIntersecting) { links.forEach(function (a) { a.classList.remove('is-active'); }); if (map[en.target.id]) map[en.target.id].classList.add('is-active'); }
      });
    }, { rootMargin: '-40% 0px -55% 0px' });
    Object.keys(map).forEach(function (id) { io2.observe(d.getElementById(id)); });
  }

  // Taflomierz: dobór modelu do powierzchni tafli
  var g = d.getElementById('gauge');
  if (g) {
    var inp = g.querySelector('input[type=range]'), val = g.querySelector('[data-val]'),
        name = g.querySelector('[data-name]'), desc = g.querySelector('[data-desc]'),
        link = g.querySelector('[data-link]'), lbl = g.querySelector('[data-label]');
    var pick = function (m2) {
      if (m2 <= 400) return { n: 'Bumblebee 160', l: 'Kompakt do 400 m²', t: 'Zwrotna rolba do małych i sezonowych lodowisk. Promień skrętu 2,44 m, 48V LiFePO4 200 Ah, ostrze 1524 mm.', h: '/bumblebee.html' };
      if (m2 < 700) return { n: 'Bumblebee 160 lub Bronco 248', l: 'Strefa pośrednia 400–700 m²', t: 'Decyduje liczba cykli dziennie i miejsce na zawracanie. Przy intensywnej pracy wybierz Bronco, przy sezonowej rekreacji wystarczy Bumblebee. Doradzimy po rozmowie.', h: '/#kontakt' };
      if (m2 <= 1400) return { n: 'Bronco 248', l: 'Klasa średnia 700–1400 m²', t: 'Lodowiska klubowe i treningowe. Szerokość robocza 1600 mm, 500 l wody, 1,3 m³ śniegu, hydrauliczny zrzut.', h: '/bronco.html' };
      if (m2 < 1500) return { n: 'Bronco 248 lub Kodiak 348', l: 'Strefa pośrednia 1400–1500 m²', t: 'Bronco wystarczy przy umiarkowanej liczbie cykli. Dla pełnowymiarowej tafli hokejowej i hali z wieloma sesjami dziennie wybierz Kodiaka.', h: '/#kontakt' };
      return { n: 'Kodiak 348', l: 'Flagowiec 1500–2000+ m²', t: 'Pełnowymiarowe tafle NHL i olimpijskie. Ostrze 2200 mm, 4WD, 1000 l wody na lód, bateria LiFePO4 z 5-letnią gwarancją.', h: '/kodiak.html' };
    };
    var upd = function () {
      var m2 = parseInt(inp.value, 10), r = pick(m2);
      val.textContent = m2.toLocaleString('pl-PL');
      lbl.textContent = r.l; name.textContent = r.n; desc.textContent = r.t; link.setAttribute('href', r.h);
    };
    inp.addEventListener('input', upd); upd();
  }

  // Formularz: wysyłka przez PHP, awaryjnie program pocztowy
  var form = d.getElementById('contactForm');
  if (form) {
    var en = d.documentElement.lang === 'en';
    var T = en ? {
      sending: 'Sending…', sent: 'Thank you! Your enquiry has been sent. We reply within one business day.',
      fallback: 'Automatic sending failed — your e-mail app will open with the message ready to send.',
      consent: 'Please tick the consent box so that we can reply.', invalid: 'Please fill in your name, a valid e-mail and the message.', none: 'not provided', subject: 'Enquiry from sportice.pl'
    } : {
      sending: 'Wysyłanie…', sent: 'Dziękujemy! Zapytanie zostało wysłane. Odpowiadamy w ciągu jednego dnia roboczego.',
      fallback: 'Nie udało się wysłać automatycznie — otworzy się Twój program pocztowy z gotową wiadomością.',
      consent: 'Zaznacz zgodę, abyśmy mogli odpowiedzieć na zapytanie.', invalid: 'Uzupełnij imię, poprawny e-mail i treść wiadomości.', none: 'nie podano', subject: 'Zapytanie ze strony sportice.pl'
    };
    var loadedAt = Date.now(), msg = form.querySelector('.form-msg');
    var show = function (t, c) { msg.textContent = t; msg.className = 'form-msg ' + c; };
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!form.checkValidity()) { show(T.invalid, 'err'); form.reportValidity(); return; }
      var fd = new FormData(form), v = {};
      fd.forEach(function (x, k) { v[k] = typeof x === 'string' ? x.trim() : x; });
      if (!v.rodo) { show(T.consent, 'err'); return; }
      var btn = form.querySelector('button[type=submit]'), label = btn.innerHTML;
      var mailApp = function () {
        var body = [v.name, v.company || T.none, v.email, v.phone || T.none, v.org || T.none, 'Model: ' + (v.model || T.none), (en ? 'Rink: ' : 'Tafla: ') + (v.rink || T.none), '', v.message].join('\n');
        window.location.href = 'mailto:biuro@sportice.pl?subject=' + encodeURIComponent(T.subject) + '&body=' + encodeURIComponent(body);
        show(T.fallback, 'ok');
      };
      if (!window.fetch) { mailApp(); return; }
      fd.append('lang', en ? 'en' : 'pl'); fd.append('elapsed', String(Date.now() - loadedAt)); fd.append('page', window.location.href);
      btn.disabled = true; btn.textContent = T.sending;
      fetch(form.getAttribute('data-endpoint'), { method: 'POST', body: fd })
        .then(function (r) { return r.json().then(function (j) { return r.ok && j && j.ok; }); })
        .then(function (ok) { if (ok) { form.reset(); show(T.sent, 'ok'); } else { mailApp(); } })
        .catch(mailApp)
        .then(function () { btn.disabled = false; btn.innerHTML = label; });
    });
  }
})();
