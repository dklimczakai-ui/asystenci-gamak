// Padel Raze — formularz wyceny. Wysyłka przez /kontakt-send.php; gdy serwer nie odpowie, otwieramy program pocztowy.
(function () {
  var form = document.getElementById('contactForm');
  if (!form) return;
  var en = document.documentElement.lang === 'en';
  var T = en ? {
    sending: 'Sending…', sent: 'Thank you! Your enquiry has been sent. We will reply within 48 hours.',
    fallback: 'Automatic sending failed — your email app will open with the message ready to send.',
    consent: 'Please tick the consent box so that we can reply to you.', none: 'not provided', subject: 'Enquiry from padelraze.com'
  } : {
    sending: 'Wysyłanie…', sent: 'Dziękujemy! Zapytanie zostało wysłane. Odpowiemy w ciągu 48 godzin.',
    fallback: 'Nie udało się wysłać automatycznie — otworzy się Twój program pocztowy z gotową wiadomością.',
    consent: 'Zaznacz zgodę, abyśmy mogli odpowiedzieć na zapytanie.', none: 'nie podano', subject: 'Zapytanie ze strony padelraze.com'
  };
  var loadedAt = Date.now();
  var msg = form.querySelector('.form-msg');
  function show(text, cls) { msg.textContent = text; msg.className = 'form-msg ' + cls; }
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    if (!form.reportValidity()) return;
    var fd = new FormData(form), d = {};
    fd.forEach(function (v, k) { d[k] = typeof v === 'string' ? v.trim() : v; });
    if (!d.rodo) { show(T.consent, 'err'); return; }
    var btn = form.querySelector('button[type="submit"]'), label = btn.innerHTML;
    function mailApp() {
      var body = [d.name, d.company || T.none, d.email, d.phone || T.none, d.org || T.none, (en ? 'Courts: ' : 'Korty: ') + (d.courts || T.none), '', d.message].join('\n');
      window.location.href = 'mailto:biuro@gamak.eu?subject=' + encodeURIComponent(T.subject) + '&body=' + encodeURIComponent(body);
      show(T.fallback, 'ok');
    }
    if (!window.fetch) { mailApp(); return; }
    fd.append('lang', en ? 'en' : 'pl');
    fd.append('elapsed', String(Date.now() - loadedAt));
    fd.append('page', window.location.href);
    btn.disabled = true; btn.textContent = T.sending;
    fetch(form.getAttribute('data-endpoint'), { method: 'POST', body: fd })
      .then(function (r) { return r.json().then(function (j) { return r.ok && j && j.ok; }); })
      .then(function (ok) { if (ok) { form.reset(); show(T.sent, 'ok'); } else { mailApp(); } })
      .catch(mailApp)
      .then(function () { btn.disabled = false; btn.innerHTML = label; });
  });
})();
