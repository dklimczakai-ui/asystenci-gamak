/**
 * GAMAK.eu - Main JavaScript (v2, 10.2026)
 * Navigation, Cookie Banner, Reveal Animations (bez zewnętrznych bibliotek),
 * Liczniki, Mobilny pasek kontaktu, Form Handling
 */

document.addEventListener('DOMContentLoaded', function () {

    var root = document.documentElement;
    var isEnglish = (root.lang || '').toLowerCase().indexOf('en') === 0;
    var isFinnish = (root.lang || '').toLowerCase().indexOf('fi') === 0;
    var reduceMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    // ============================================
    // NAVBAR - scroll effect
    // ============================================
    var navbar = document.querySelector('.navbar');
    if (navbar) {
        var onScroll = function () {
            navbar.classList.toggle('scrolled', window.scrollY > 40);
        };
        window.addEventListener('scroll', onScroll, { passive: true });
        onScroll();
    }

    // Dropdown "Oferta" — link "#" nie przewija strony, działa też z klawiatury
    document.querySelectorAll('.navbar-dropdown-toggle').forEach(function (toggle) {
        toggle.setAttribute('aria-haspopup', 'true');
        toggle.addEventListener('click', function (e) {
            e.preventDefault();
        });
    });

    // ============================================
    // MOBILE MENU
    // ============================================
    var mobileToggle = document.getElementById('mobileToggle');
    var mobileMenu = document.getElementById('mobileMenu');
    var mobileCloseBtn = document.getElementById('mobileClose');

    if (mobileToggle && mobileMenu) {
        var setMenu = function (open) {
            mobileMenu.classList.toggle('open', open);
            mobileToggle.setAttribute('aria-expanded', open ? 'true' : 'false');
            document.body.style.overflow = open ? 'hidden' : '';
        };
        mobileToggle.setAttribute('aria-expanded', 'false');
        mobileToggle.setAttribute('aria-controls', 'mobileMenu');

        mobileToggle.addEventListener('click', function () {
            setMenu(!mobileMenu.classList.contains('open'));
        });

        if (mobileCloseBtn) {
            mobileCloseBtn.addEventListener('click', function () {
                setMenu(false);
            });
        }

        // Close mobile menu on link click (poza rozwijaniem "Oferta")
        mobileMenu.querySelectorAll('a').forEach(function (link) {
            if (link.classList.contains('mobile-dropdown-toggle')) return;
            link.addEventListener('click', function () {
                setMenu(false);
            });
        });

        document.addEventListener('keydown', function (e) {
            if (e.key === 'Escape' && mobileMenu.classList.contains('open')) setMenu(false);
        });
    }

    // ============================================
    // MOBILE DROPDOWN TOGGLES
    // ============================================
    document.querySelectorAll('.mobile-dropdown-toggle').forEach(function (toggle) {
        toggle.addEventListener('click', function (e) {
            e.preventDefault();
            var items = this.nextElementSibling;
            if (items) {
                items.style.display = items.style.display === 'block' ? 'none' : 'block';
                this.classList.toggle('open');
            }
        });
    });

    // ============================================
    // COOKIE BANNER
    // ============================================
    var cookieBanner = document.getElementById('cookieBanner');
    var cookieAccept = document.getElementById('cookieAccept');
    var cookieSettings = document.getElementById('cookieSettings');
    var storageGet = function (key) {
        try { return localStorage.getItem(key); } catch (err) { return null; }
    };
    var storageSet = function (key, value) {
        try { localStorage.setItem(key, value); } catch (err) { /* tryb prywatny */ }
    };

    if (cookieBanner) {
        // Check if cookies already accepted
        if (!storageGet('gamak_cookies_accepted')) {
            setTimeout(function () {
                cookieBanner.classList.add('visible');
            }, 1500);
        }

        if (cookieAccept) {
            cookieAccept.addEventListener('click', function () {
                storageSet('gamak_cookies_accepted', 'true');
                storageSet('gamak_cookies_date', new Date().toISOString());
                cookieBanner.classList.remove('visible');
            });
        }

        if (cookieSettings) {
            cookieSettings.addEventListener('click', function () {
                // Redirect to privacy policy (ścieżka bezwzględna — działa też z /blog/ i /en/)
                window.location.href = isFinnish ? '/fi/privacy-policy#cookies' : (isEnglish ? '/en/privacy-policy#cookies' : '/polityka-prywatnosci#cookies');
            });
        }
    }

    // ============================================
    // ANIMACJE WEJŚCIA — obsługa atrybutów data-aos bez biblioteki AOS
    // ============================================
    var revealEls = Array.prototype.slice.call(document.querySelectorAll('[data-aos]'));
    if (revealEls.length) {
        if (reduceMotion || !('IntersectionObserver' in window)) {
            revealEls.forEach(function (el) { el.classList.add('aos-animate'); });
        } else {
            var viewportH = window.innerHeight || root.clientHeight;
            // Elementy widoczne od razu pokazujemy bez ukrywania (brak mignięcia treści)
            revealEls.forEach(function (el) {
                if (el.getBoundingClientRect().top < viewportH * 0.92) {
                    el.classList.add('aos-animate');
                }
            });
            root.classList.add('js-reveal');

            var revealObserver = new IntersectionObserver(function (entries) {
                entries.forEach(function (entry) {
                    if (!entry.isIntersecting) return;
                    var el = entry.target;
                    var delay = parseInt(el.getAttribute('data-aos-delay') || '0', 10);
                    if (delay) el.style.transitionDelay = delay + 'ms';
                    el.classList.add('aos-animate');
                    revealObserver.unobserve(el);
                });
            }, { rootMargin: '0px 0px -8% 0px', threshold: 0.05 });

            revealEls.forEach(function (el) {
                if (!el.classList.contains('aos-animate')) revealObserver.observe(el);
            });
        }
    }

    // ============================================
    // LICZNIKI (data-count="100") i sekcje z klasą .in-view
    // ============================================
    var countEls = Array.prototype.slice.call(document.querySelectorAll('[data-count]'));
    var viewEls = Array.prototype.slice.call(document.querySelectorAll('[data-inview]'));

    var runCount = function (el) {
        var target = parseInt(el.getAttribute('data-count'), 10);
        if (isNaN(target)) return;
        var start = null;
        var duration = 1400;
        var step = function (ts) {
            if (start === null) start = ts;
            var p = Math.min((ts - start) / duration, 1);
            var eased = 1 - Math.pow(1 - p, 3);
            el.textContent = Math.round(target * eased);
            if (p < 1) requestAnimationFrame(step);
        };
        requestAnimationFrame(step);
    };

    if ('IntersectionObserver' in window && !reduceMotion) {
        var viewObserver = new IntersectionObserver(function (entries) {
            entries.forEach(function (entry) {
                if (!entry.isIntersecting) return;
                var el = entry.target;
                if (el.hasAttribute('data-count')) runCount(el);
                if (el.hasAttribute('data-inview')) el.classList.add('in-view');
                viewObserver.unobserve(el);
            });
        }, { threshold: 0.25 });
        countEls.concat(viewEls).forEach(function (el) { viewObserver.observe(el); });
    } else {
        viewEls.forEach(function (el) { el.classList.add('in-view'); });
    }

    // ============================================
    // MOBILNY PASEK KONTAKTU (telefon + wycena)
    // ============================================
    var path = window.location.pathname;
    var onContactPage = /\/(kontakt|contact)(\.html)?\/?$/.test(path);
    if (!onContactPage && !document.querySelector('.mobile-cta')) {
        var bar = document.createElement('div');
        bar.className = 'mobile-cta';
        bar.innerHTML =
            '<a class="mobile-cta-call" href="tel:' + (isFinnish ? '+358443718171' : '+48534550590') + '">' +
            '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8.1 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/></svg>' +
            (isFinnish ? 'Soita' : (isEnglish ? 'Call us' : 'Zadzwoń')) + '</a>' +
            '<a class="mobile-cta-quote" href="' + (isFinnish ? '/fi/contact' : (isEnglish ? '/en/contact' : '/kontakt')) + '">' +
            (isFinnish ? 'Pyydä tarjous' : (isEnglish ? 'Request a quote' : 'Zapytaj o wycenę')) + '</a>';
        document.body.appendChild(bar);

        var toggleBar = function () {
            var cookieOpen = cookieBanner && cookieBanner.classList.contains('visible');
            var nearBottom = window.innerHeight + window.scrollY > document.body.scrollHeight - 320;
            bar.classList.toggle('visible', window.scrollY > 520 && !cookieOpen && !nearBottom);
        };
        window.addEventListener('scroll', toggleBar, { passive: true });
        if (cookieAccept) cookieAccept.addEventListener('click', function () { setTimeout(toggleBar, 50); });
    }

    // ============================================
    // CONTACT FORM HANDLING
    // Wysyłka przez kontakt-send.php (atrybut data-endpoint). Gdy serwer nie odpowie
    // poprawnie — awaryjnie otwieramy program pocztowy z gotową treścią (stary sposób).
    // ============================================
    var contactForm = document.getElementById('contactForm');
    var formLoadedAt = Date.now();
    var T = isFinnish ? {
        required: 'Täytä pakolliset kentät.',
        email: 'Anna kelvollinen sähköpostiosoite.',
        consent: 'Merkitse suostumus, jotta voimme vastata kyselyysi.',
        sending: 'Lähetetään…',
        sent: 'Kiitos! Kyselysi on lähetetty. Vastaamme 24 tunnin kuluessa.',
        fallback: 'Automaattinen lähetys epäonnistui — sähköpostiohjelmasi avautuu valmiin viestin kanssa.',
        none: 'ei annettu',
        subject: 'Kysely sivustolta gamak.eu'
    } : isEnglish ? {
        required: 'Please fill in the required fields.',
        email: 'Please enter a valid email address.',
        consent: 'Please tick the consent box so that we can reply to you.',
        sending: 'Sending…',
        sent: 'Thank you! Your enquiry has been sent. We will reply within 24 hours.',
        fallback: 'Automatic sending failed — your email app will open with the message ready to send.',
        none: 'not provided',
        subject: 'Enquiry from gamak.eu'
    } : {
        required: 'Proszę wypełnić wymagane pola.',
        email: 'Proszę podać poprawny adres email.',
        consent: 'Zaznacz zgodę, abyśmy mogli odpowiedzieć na zapytanie.',
        sending: 'Wysyłanie…',
        sent: 'Dziękujemy! Zapytanie zostało wysłane. Odpowiemy w ciągu 24 godzin.',
        fallback: 'Nie udało się wysłać automatycznie — otworzy się Twój program pocztowy z gotową wiadomością.',
        none: 'nie podano',
        subject: 'Zapytanie ze strony gamak.eu'
    };

    if (contactForm) {
        contactForm.addEventListener('submit', function (e) {
            e.preventDefault();

            var formData = new FormData(contactForm);
            var data = {};
            formData.forEach(function (value, key) {
                data[key] = typeof value === 'string' ? value.trim() : value;
            });

            // Basic validation
            if (!data.name || !data.email || !data.message) {
                showFormMessage(T.required, 'error');
                return;
            }

            if (!isValidEmail(data.email)) {
                showFormMessage(T.email, 'error');
                return;
            }

            var consentBox = contactForm.querySelector('input[type="checkbox"][required]');
            if (consentBox && !consentBox.checked) {
                showFormMessage(T.consent, 'error');
                return;
            }

            var endpoint = contactForm.getAttribute('data-endpoint');
            var button = contactForm.querySelector('button[type="submit"]');
            var buttonText = button ? button.textContent : '';

            var openMailApp = function () {
                var subject = encodeURIComponent(data.subject || T.subject);
                var body = encodeURIComponent(
                    'Imię i nazwisko: ' + data.name + '\n' +
                    'Email: ' + data.email + '\n' +
                    'Telefon: ' + (data.phone || T.none) + '\n' +
                    'Temat: ' + (data.subject || T.none) + '\n' +
                    'Kogo reprezentuję: ' + (data.org || T.none) + '\n' +
                    'Miejscowość: ' + (data.city || T.none) + '\n' +
                    'Planowany termin: ' + (data.timeline || T.none) + '\n' +
                    'Dofinansowanie: ' + (data.funding || T.none) + '\n\n' +
                    'Wiadomość:\n' + data.message
                );
                window.location.href = 'mailto:' + (isFinnish ? 'ksi.arena@gmail.com' : 'biuro@gamak.eu') + '?subject=' + subject + '&body=' + body;
            };

            if (!endpoint || !window.fetch) {
                openMailApp();
                showFormMessage(T.fallback, 'success');
                return;
            }

            formData.append('lang', contactForm.getAttribute('data-lang') || (isFinnish ? 'fi' : (isEnglish ? 'en' : 'pl')));
            formData.append('elapsed', String(Date.now() - formLoadedAt));
            formData.append('page', window.location.href);

            if (button) {
                button.disabled = true;
                button.textContent = T.sending;
            }

            fetch(endpoint, { method: 'POST', body: formData, headers: { 'Accept': 'application/json' } })
                .then(function (res) {
                    return res.json().then(function (json) {
                        return { status: res.status, json: json };
                    });
                })
                .then(function (result) {
                    if (result.status === 200 && result.json && result.json.ok === true) {
                        contactForm.reset();
                        showFormMessage(T.sent, 'success', 12000);
                    } else if (result.status === 422) {
                        showFormMessage(T.required, 'error');
                    } else {
                        throw new Error('send failed');
                    }
                })
                .catch(function () {
                    openMailApp();
                    showFormMessage(T.fallback, 'success', 12000);
                })
                .then(function () {
                    if (button) {
                        button.disabled = false;
                        button.textContent = buttonText;
                    }
                });
        });
    }

    function isValidEmail(email) {
        return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
    }

    function showFormMessage(msg, type, duration) {
        var existing = document.querySelector('.form-message');
        if (existing) existing.remove();

        var msgEl = document.createElement('div');
        msgEl.className = 'form-message';
        msgEl.setAttribute('role', 'status');
        msgEl.style.cssText = 'padding:1rem;margin-top:1rem;font-size:0.9rem;font-weight:600;' +
            (type === 'error'
                ? 'background:rgba(255,50,50,0.1);border:1px solid rgba(255,50,50,0.3);color:#ff5050;'
                : 'background:rgba(8,172,242,0.1);border:1px solid rgba(8,172,242,0.3);color:#08ACF2;');
        msgEl.textContent = msg;
        contactForm.appendChild(msgEl);

        setTimeout(function () {
            if (msgEl.parentNode) msgEl.remove();
        }, duration || 6000);
    }

    // ============================================
    // SMOOTH SCROLL for anchor links
    // ============================================
    document.querySelectorAll('a[href^="#"]').forEach(function (anchor) {
        anchor.addEventListener('click', function (e) {
            var targetId = this.getAttribute('href');
            if (targetId === '#') return;
            var target = document.querySelector(targetId);
            if (target) {
                e.preventDefault();
                target.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
            }
        });
    });

    // ============================================
    // ACTIVE NAV LINK HIGHLIGHT (czyste adresy: /lodowiska, /blog/, /en/...)
    // ============================================
    var normalize = function (p) {
        return (p || '/').replace(/\.html$/, '').replace(/\/index$/, '/').replace(/(.)\/$/, '$1');
    };
    var current = normalize(path);
    document.querySelectorAll('.navbar-menu a, .navbar-mobile a').forEach(function (link) {
        var href = link.getAttribute('href');
        if (!href || href.charAt(0) !== '/' || link.classList.contains('navbar-cta') || link.classList.contains('navbar-lang')) return;
        if (normalize(href) === current && current !== '/') {
            link.classList.add('active');
            link.setAttribute('aria-current', 'page');
        }
    });

});
