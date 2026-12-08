/* ═══════════════════════════════════════════════
   CINEMATIC SCROLL — Dom w Beskidach
   Stack: GSAP + ScrollTrigger + Lenis (smooth scroll)
   ═══════════════════════════════════════════════ */

(function() {
  'use strict';

  // ─── PREFERS REDUCED MOTION GUARD ───
  const prefersReducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (prefersReducedMotion) {
    console.log('[cinematic] reduced motion active — skipping animations');
    return;
  }

  // ─── WAIT FOR DEPS ───
  function whenReady(callback) {
    if (document.readyState === 'loading') {
      document.addEventListener('DOMContentLoaded', callback);
    } else {
      callback();
    }
  }

  whenReady(function() {
    // Safety: check deps loaded
    if (typeof gsap === 'undefined' || typeof ScrollTrigger === 'undefined') {
      console.warn('[cinematic] GSAP or ScrollTrigger not loaded');
      return;
    }

    gsap.registerPlugin(ScrollTrigger);

    // ═══════════════════════════════════════════════
    // 1. SMOOTH SCROLL (Lenis)
    // ═══════════════════════════════════════════════
    let lenis = null;
    if (typeof Lenis !== 'undefined') {
      lenis = new Lenis({
        duration: 1.2,
        easing: function(t) { return Math.min(1, 1.001 - Math.pow(2, -10 * t)); },
        smoothWheel: true,
        wheelMultiplier: 1,
        touchMultiplier: 1.5,
      });

      lenis.on('scroll', ScrollTrigger.update);

      function raf(time) {
        lenis.raf(time);
        requestAnimationFrame(raf);
      }
      requestAnimationFrame(raf);
    }

    // ═══════════════════════════════════════════════
    // 2. HERO INTRO TIMELINE
    // ═══════════════════════════════════════════════
    const heroTL = gsap.timeline({ delay: 0.1 });

    heroTL
      .from('.hero-badge', { y: -20, opacity: 0, duration: 0.6, ease: 'power3.out' })
      .from('.hero-title', {
        y: 40, opacity: 0, filter: 'blur(8px)',
        duration: 1.2, ease: 'power3.out'
      }, '-=0.3')
      .from('.hero-lede', { y: 20, opacity: 0, duration: 0.8, ease: 'power2.out' }, '-=0.7')
      .from('.hero-actions > *', {
        y: 15, opacity: 0, scale: 0.95,
        duration: 0.6, stagger: 0.12, ease: 'power2.out'
      }, '-=0.5')
      .from('.hero-stats', { y: 30, opacity: 0, duration: 0.8, ease: 'power2.out' }, '-=0.3')
      .from('.scroll-hint', { opacity: 0, duration: 0.4 }, '-=0.2');

    // ═══════════════════════════════════════════════
    // 3. NUMERIC COUNTERS (stats + calculator)
    // ═══════════════════════════════════════════════
    document.querySelectorAll('[data-count]').forEach(function(el) {
      const target = parseFloat(el.dataset.count);
      const decimals = parseInt(el.dataset.decimals || '0', 10);
      const suffix = el.dataset.suffix || '';
      const prefix = el.dataset.prefix || '';
      const obj = { n: 0 };

      ScrollTrigger.create({
        trigger: el,
        start: 'top 90%',
        once: true,
        onEnter: function() {
          gsap.to(obj, {
            n: target,
            duration: 1.6,
            ease: 'power2.out',
            onUpdate: function() {
              const val = decimals > 0
                ? obj.n.toFixed(decimals)
                : Math.round(obj.n).toLocaleString('pl-PL');
              el.textContent = prefix + val + suffix;
            }
          });
        }
      });
    });

    // ═══════════════════════════════════════════════
    // 4. MOUSE PARALLAX W HERO
    // ═══════════════════════════════════════════════
    const hero = document.querySelector('.hero');
    if (hero && window.matchMedia('(hover: hover)').matches) {
      let parallaxFrame = null;
      hero.addEventListener('mousemove', function(e) {
        if (parallaxFrame) return;
        parallaxFrame = requestAnimationFrame(function() {
          const rect = hero.getBoundingClientRect();
          const x = ((e.clientX - rect.left) / rect.width - 0.5) * 2;
          const y = ((e.clientY - rect.top) / rect.height - 0.5) * 2;

          gsap.to('.aurora-1', { x: x * 35, y: y * 35, duration: 1.2, ease: 'power2.out' });
          gsap.to('.aurora-2', { x: x * -25, y: y * -20, duration: 1.4, ease: 'power2.out' });
          gsap.to('.aurora-3', { x: x * 18, y: y * -28, duration: 1.6, ease: 'power2.out' });
          gsap.to('.hero-title', {
            rotationY: x * 2.5, rotationX: y * -2,
            duration: 0.8, ease: 'power2.out',
            transformPerspective: 1000
          });
          gsap.to('.mountain-back', { x: x * 10, duration: 1, ease: 'power2.out' });
          gsap.to('.mountain-mid', { x: x * 20, duration: 1, ease: 'power2.out' });
          gsap.to('.mountain-front', { x: x * 35, duration: 1, ease: 'power2.out' });

          parallaxFrame = null;
        });
      });
    }

    // ═══════════════════════════════════════════════
    // 5. AURORA + MOUNTAIN PARALLAX ON SCROLL
    // ═══════════════════════════════════════════════
    gsap.to('.aurora-1', {
      y: 150, scale: 1.3, opacity: 0.3,
      scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: 1 }
    });
    gsap.to('.aurora-2', {
      y: 120, scale: 1.2,
      scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: 1 }
    });
    gsap.to('.aurora-3', {
      y: -80, scale: 1.4, opacity: 0.2,
      scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: 1 }
    });

    // Mountain layers — depth parallax
    gsap.to('.mountain-back', {
      yPercent: 30,
      scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: 1 }
    });
    gsap.to('.mountain-mid', {
      yPercent: 50,
      scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: 1 }
    });
    gsap.to('.mountain-front', {
      yPercent: 80,
      scrollTrigger: { trigger: '.hero', start: 'top top', end: 'bottom top', scrub: 1 }
    });

    // Hero text fade out on scroll
    gsap.to('.hero-inner', {
      opacity: 0.4, y: -40,
      scrollTrigger: { trigger: '.hero', start: 'top top', end: '60% top', scrub: 1 }
    });

    // ═══════════════════════════════════════════════
    // 6. SECTION REVEAL — universal eyebrow + h2
    // ═══════════════════════════════════════════════
    gsap.utils.toArray('.section-head').forEach(function(head) {
      gsap.from(head.querySelectorAll('.eyebrow'), {
        scrollTrigger: { trigger: head, start: 'top 80%' },
        x: -20, opacity: 0, duration: 0.6, ease: 'power3.out'
      });
      gsap.from(head.querySelectorAll('.section-h'), {
        scrollTrigger: { trigger: head, start: 'top 80%' },
        y: 30, opacity: 0, duration: 1, delay: 0.15, ease: 'power3.out'
      });
      gsap.from(head.querySelectorAll('.section-sub'), {
        scrollTrigger: { trigger: head, start: 'top 80%' },
        y: 20, opacity: 0, duration: 0.8, delay: 0.4, ease: 'power2.out'
      });
    });

    // ═══════════════════════════════════════════════
    // 7. BENTO CARDS REVEAL
    // ═══════════════════════════════════════════════
    gsap.from('.bento-main', {
      scrollTrigger: { trigger: '.bento', start: 'top 70%' },
      x: -60, opacity: 0, scale: 0.95,
      duration: 1, ease: 'power3.out'
    });
    gsap.from('.bento-side', {
      scrollTrigger: { trigger: '.bento', start: 'top 70%' },
      x: 60, opacity: 0,
      duration: 0.9, stagger: 0.15, delay: 0.2, ease: 'power3.out'
    });

    // ═══════════════════════════════════════════════
    // 8. REASON CARDS (alternate slide)
    // ═══════════════════════════════════════════════
    gsap.utils.toArray('.reason-card').forEach(function(card, i) {
      gsap.from(card, {
        scrollTrigger: { trigger: card, start: 'top 85%' },
        x: i % 2 === 0 ? -40 : 40,
        opacity: 0,
        duration: 0.8,
        ease: 'power3.out'
      });
    });

    // ═══════════════════════════════════════════════
    // 9. SCROLL CARDS PROGRAM (sequential reveal)
    // ═══════════════════════════════════════════════
    gsap.from('.scroll-card', {
      scrollTrigger: { trigger: '.scroll-cards', start: 'top 80%' },
      y: 40, opacity: 0, scale: 0.95,
      duration: 0.8, stagger: 0.12, ease: 'power3.out'
    });

    // ═══════════════════════════════════════════════
    // 10. AUDIENCE CARDS (slide-up)
    // ═══════════════════════════════════════════════
    gsap.from('.aud-card', {
      scrollTrigger: { trigger: '.audience-grid', start: 'top 80%' },
      y: 40, opacity: 0,
      duration: 0.8, stagger: 0.15, ease: 'power3.out'
    });

    // ═══════════════════════════════════════════════
    // 11. PRICING CARDS (pop-in)
    // ═══════════════════════════════════════════════
    gsap.from('.price-card', {
      scrollTrigger: { trigger: '.price-grid', start: 'top 80%' },
      y: 30, opacity: 0, scale: 0.96,
      duration: 0.7, stagger: 0.12, ease: 'back.out(1.4)'
    });

    // Calculator special reveal
    gsap.from('.calc-left', {
      scrollTrigger: { trigger: '.calculator', start: 'top 75%' },
      x: -40, opacity: 0, duration: 0.9, ease: 'power3.out'
    });
    gsap.from('.calc-right', {
      scrollTrigger: { trigger: '.calculator', start: 'top 75%' },
      x: 40, opacity: 0, duration: 0.9, delay: 0.2, ease: 'power3.out'
    });
    gsap.from('.calc-line', {
      scrollTrigger: { trigger: '.calc-right', start: 'top 80%' },
      y: 10, opacity: 0, duration: 0.4, stagger: 0.08, delay: 0.4, ease: 'power2.out'
    });

    // ═══════════════════════════════════════════════
    // 12. CASE CARDS (grid pop)
    // ═══════════════════════════════════════════════
    gsap.from('.case-card', {
      scrollTrigger: { trigger: '.cases', start: 'top 80%' },
      y: 30, opacity: 0, scale: 0.96,
      duration: 0.7, stagger: 0.1, ease: 'power3.out'
    });

    // ═══════════════════════════════════════════════
    // 13. FAQ ITEMS (sequential)
    // ═══════════════════════════════════════════════
    gsap.from('.faq-item', {
      scrollTrigger: { trigger: '.faq', start: 'top 80%' },
      y: 15, opacity: 0,
      duration: 0.5, stagger: 0.06, ease: 'power2.out'
    });

    // ═══════════════════════════════════════════════
    // 14. CTA — channels + form + trust
    // ═══════════════════════════════════════════════
    gsap.from('.cta-info > *', {
      scrollTrigger: { trigger: '.cta-info', start: 'top 75%' },
      y: 20, opacity: 0,
      duration: 0.7, stagger: 0.1, ease: 'power3.out'
    });
    gsap.from('.cta-form > *', {
      scrollTrigger: { trigger: '.cta-form', start: 'top 80%' },
      y: 15, opacity: 0,
      duration: 0.5, stagger: 0.08, ease: 'power2.out'
    });
    gsap.from('.channel', {
      scrollTrigger: { trigger: '.cta-channels', start: 'top 85%' },
      x: -20, opacity: 0,
      duration: 0.6, stagger: 0.1, ease: 'power3.out'
    });
    gsap.from('.trust-tag', {
      scrollTrigger: { trigger: '.trust-list', start: 'top 90%' },
      scale: 0.8, opacity: 0,
      duration: 0.4, stagger: 0.05, ease: 'back.out(1.5)'
    });

    // CTA aurora intensify
    gsap.to('.aurora-cta-1', {
      scale: 1.5, opacity: 0.6,
      scrollTrigger: { trigger: '.section-cta', start: 'top bottom', end: 'top top', scrub: 1 }
    });

    // ═══════════════════════════════════════════════
    // 15. FOOTER GRADIENT LINE
    // ═══════════════════════════════════════════════
    gsap.from('.footer::before', {
      scrollTrigger: { trigger: '.footer', start: 'top 90%' },
      scaleX: 0,
      duration: 1.2, ease: 'power3.out'
    });

    // ═══════════════════════════════════════════════
    // 16. 3D TILT NA HOVER (cards)
    // ═══════════════════════════════════════════════
    if (window.matchMedia('(hover: hover)').matches) {
      document.querySelectorAll('.bento-card, .case-card, .reason-card').forEach(function(card) {
        card.addEventListener('mousemove', function(e) {
          const rect = card.getBoundingClientRect();
          const x = (e.clientX - rect.left) / rect.width - 0.5;
          const y = (e.clientY - rect.top) / rect.height - 0.5;

          gsap.to(card, {
            rotationY: x * 4,
            rotationX: y * -4,
            transformPerspective: 1200,
            duration: 0.5,
            ease: 'power2.out'
          });
        });
        card.addEventListener('mouseleave', function() {
          gsap.to(card, {
            rotationY: 0,
            rotationX: 0,
            duration: 0.6,
            ease: 'power3.out'
          });
        });
      });
    }

    console.log('[cinematic] all systems go');
  });
})();
