# CINEMATIC SCROLL PLAN — storyboard + tech stack

> **Cel:** Strona ma "ciągnąć" w dół — każdy scroll daje "wow", scroll triggers, parallax, depth, smooth easing. Jak jeden continuous scene.

---

## STACK (wybrany)

### Core (REQUIRED)
- **GSAP 3.12+** (gsap.min.js z CDN cdnjs) — animation library #1 na świecie
- **ScrollTrigger** (plugin GSAP) — triggery scroll-based
- **CSS custom properties** + transforms hardware-accelerated

### Opcjonalnie
- **Three.js** (r160+) — dla 3D particles tła hero (jeśli chcemy push dalej)
- **Lenis** — smooth scrolling library (sprawia że scroll buttery)

### Decyzja: GSAP + ScrollTrigger + Lenis (smooth scroll). Three.js — TYLKO jeśli zostanie czas.

**Powody:**
- GSAP + ScrollTrigger = standard branżowy (Apple, Stripe, Linear, Vercel używają tej kombinacji)
- Lenis = +20% UX (smooth momentum scroll)
- Three.js = overkill na MVP (dodaje 600KB JS, plus dodatkowa rama)
- CSS aurora już daje 80% efektu Three.js za 0% kosztu

### Performance budget
- Total JS przyrost: <60 KB (GSAP+ScrollTrigger+Lenis gzipped)
- FPS target: 60 desktop, 50+ mobile
- LCP impact: <100ms

---

## STORYBOARD SCROLL (12 momentów)

### 🎬 MOMENT 1 — Initial load (scroll 0%, hero pełen)
**Co dzieje się automatycznie (bez scrolla):**
- Aurora blobs floating (CSS animation, już mamy)
- Scroll-line indicator pulsuje
- Badge dot pulsuje
- Marquee scrolls

**GSAP timeline on DOMContentLoaded:**
```
1. Hero badge: fade-in + slide-down (.6s)
2. Hero title: split chars → fade-in + slide-up + blur 8px→0 (1.2s, stagger 0.02s/char)
3. Hero sub: fade-in + slide-up (.8s, delay .8s)
4. Hero CTA buttons: scale 0.95→1 + fade-in (.6s, stagger .15s, delay 1.2s)
5. Hero stats: numbers count-up from 0 (1.2s, delay 1.5s) — synchronous
6. Scroll hint: fade-in (.4s, delay 2s)
```

### 🎬 MOMENT 2 — Mouse parallax (no scroll, just cursor)
**Mouse move w hero → subtle tilt aurora blobs:**
- Aurora-1 follows cursor x*0.02, y*0.02
- Aurora-2 follows cursor x*-0.015, y*0.015 (opposite)
- Aurora-3 follows cursor x*0.01, y*-0.01
- Hero title: tilt 3D z mouseMove (rotateX/Y max 4deg)

→ Daje "depth" — czujesz że hero ma głębię

### 🎬 MOMENT 3 — Scroll start (5-15%)
**Hero pulluje się out:**
- Hero opacity 1 → 0.5 (fade)
- Hero title scale 1 → 0.92
- Hero title translateY 0 → -60px
- Aurora blobs scale 1 → 1.3 (zoom out efekt)
- Grid overlay opacity 1 → 0

### 🎬 MOMENT 4 — Marquee section (15-25%)
**Marquee enters z zoom:**
- Marquee opacity 0 → 1
- Marquee scale 0.95 → 1 (smooth)
- Już animowany continuous marquee

### 🎬 MOMENT 5 — Obiekty bento (25-40%)
**Section title:**
- Eyebrow: fade-in + slide-left from -20px
- H2: split words → stagger fade-in + slide-up (0.6s, stagger 0.08s/word)
- Italic em "Jeden klimat Beskidów" → final reveal z extra glow

**Bento cards (po section title):**
- bento-main (Rajcza): slide-in z left + scale 0.95→1 + opacity 0→1
- bento-side 1 (Soblówka): slide-in z right + delay 0.15s
- bento-side 2 (Rycerka): slide-in z right + delay 0.3s
- Each card 3D tilt on hover (translateZ + rotateX/Y)

### 🎬 MOMENT 6 — Czemu My (40-50%)
**Reason cards reveal:**
- Cards alternate slide direction (1: from-left, 2: from-right, 3: from-left, 4: from-right)
- Stagger 0.15s
- Reason-num (01-04): scale 0.5→1 z bounce easing (back.out)
- Reason-fact ("615 zł"): numbers count-up animation

### 🎬 MOMENT 7 — Program scroll cards (50-60%)
**Section transition do dark:**
- Background color smooth transition (od jasnego do dark)
- Section title parallax (translateY na scroll przeciwnym)

**Scroll cards (horizontal):**
- Pin section dla momentu — sticky scroll
- Vertical scroll → horizontal translate cards
- Każda karta enter z scale 0.9→1
- Card-num "DZIEŃ X" fade-in stagger
- card-glow follow cursor on hover

### 🎬 MOMENT 8 — Dla kogo audience (60-65%)
**3 cards reveal:**
- All 3 slide-up z bottom + stagger 0.15s
- aud-card-accent (Harcerstwo) ma extra glow pulse 2x

### 🎬 MOMENT 9 — Cennik (65-75%)
**Pricing cards:**
- Section title fade-up
- 3 price cards stagger reveal (slide-up + scale)
- Featured card: extra pulse + featured badge bounce
- Calculator section:
  - calc-left content slide-in from left
  - calc-right table slide-in from right
  - calc-line each row stagger reveal (0.1s stagger)
  - calc-total: extra emphasis
  - 615 zł per-child: count-up + glow pulse

### 🎬 MOMENT 10 — Cases (75-85%)
**Realizacje Daniela:**
- 6 case cards reveal — grid pop-in stagger
- Each card hover: lift + arrow translate
- case-card-cta (last) ma kontynuujące glow

### 🎬 MOMENT 11 — FAQ (85-90%)
**Soft enter:**
- Section title fade-up
- FAQ items reveal one-by-one (0.05s stagger)
- Plus icons gentle pulse na initial reveal

### 🎬 MOMENT 12 — CTA dark + footer (90-100%)
**Dark closure:**
- Section dark background transition
- Aurora blobs intensify (scale + opacity boost)
- CTA title split chars reveal
- Form fields reveal sequence (input by input, 0.08s stagger)
- Trust tags pop-in (scale 0.8→1, stagger)
- Channel cards slide-in z left

**Footer:**
- Gradient line animate (width 0 → 50%)

---

## CODE ARCHITECTURE

### Plik 1: `cinematic.js` (głowny script)
```javascript
// Wait for everything
window.addEventListener('DOMContentLoaded', initCinematic);

function initCinematic(){
  // 1. Lenis smooth scroll setup
  initSmoothScroll();

  // 2. GSAP register plugin
  gsap.registerPlugin(ScrollTrigger);

  // 3. Initial hero animations (no scroll required)
  initHeroIntro();

  // 4. Mouse parallax in hero
  initMouseParallax();

  // 5. ScrollTrigger sequences
  initScrollAnimations();

  // 6. Numeric counters
  initCounters();

  // 7. Cleanup on prefers-reduced-motion
  respectMotionPreferences();
}
```

### Lenis setup
```javascript
const lenis = new Lenis({
  duration: 1.2,
  easing: t => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
  smoothWheel: true,
});
function raf(time){
  lenis.raf(time);
  requestAnimationFrame(raf);
}
requestAnimationFrame(raf);
```

### Hero intro
```javascript
const tl = gsap.timeline();
tl.from('.hero-badge', {y:-20, opacity:0, duration:0.6, ease:'power3.out'})
  .from('.hero-title', {y:30, opacity:0, filter:'blur(8px)', duration:1.2, ease:'power3.out'}, '-=0.3')
  .from('.hero-lede', {y:20, opacity:0, duration:0.8, ease:'power2.out'}, '-=0.6')
  .from('.hero-actions > *', {y:15, opacity:0, scale:0.95, duration:0.6, stagger:0.15, ease:'power2.out'}, '-=0.4')
  .from('.stat', {y:20, opacity:0, duration:0.6, stagger:0.1, ease:'power2.out'}, '-=0.3')
  .from('.scroll-hint', {opacity:0, duration:0.4}, '-=0.2');
```

### Counters
```javascript
function initCounters(){
  document.querySelectorAll('[data-count]').forEach(el => {
    const target = parseFloat(el.dataset.count);
    const obj = {n: 0};
    ScrollTrigger.create({
      trigger: el,
      start: 'top 85%',
      once: true,
      onEnter: () => {
        gsap.to(obj, {
          n: target, duration: 1.5, ease: 'power2.out',
          onUpdate: () => { el.textContent = Math.round(obj.n).toLocaleString('pl-PL'); }
        });
      }
    });
  });
}
```

### Scroll triggers per section
```javascript
// Bento obiekty
gsap.from('.bento-main', {
  scrollTrigger: {trigger: '.bento', start: 'top 70%'},
  x: -50, opacity: 0, duration: 1, ease: 'power3.out'
});
gsap.from('.bento-side', {
  scrollTrigger: {trigger: '.bento', start: 'top 70%'},
  x: 50, opacity: 0, duration: 1, stagger: 0.15, delay: 0.2, ease: 'power3.out'
});

// Reasons
gsap.from('.reason-card', {
  scrollTrigger: {trigger: '.reasons', start: 'top 75%'},
  y: 40, opacity: 0, duration: 0.8, stagger: 0.15, ease: 'power3.out'
});

// Cases
gsap.from('.case-card', {
  scrollTrigger: {trigger: '.cases', start: 'top 75%'},
  y: 30, opacity: 0, scale: 0.95, duration: 0.7, stagger: 0.1, ease: 'power2.out'
});

// Aurora drift on scroll (parallax)
gsap.to('.aurora-1', {
  scrollTrigger: {trigger: '.hero', start: 'top top', end: 'bottom top', scrub: true},
  y: 100, scale: 1.3
});
```

### Mouse parallax
```javascript
const hero = document.querySelector('.hero');
hero.addEventListener('mousemove', e => {
  const x = (e.clientX / window.innerWidth - 0.5) * 2;
  const y = (e.clientY / window.innerHeight - 0.5) * 2;

  gsap.to('.aurora-1', {x: x*30, y: y*30, duration: 1, ease: 'power2.out'});
  gsap.to('.aurora-2', {x: x*-20, y: y*-20, duration: 1.2, ease: 'power2.out'});
  gsap.to('.aurora-3', {x: x*15, y: y*-25, duration: 1.4, ease: 'power2.out'});
  gsap.to('.hero-title', {rotationY: x*2, rotationX: y*-2, duration: 0.8, ease: 'power2.out'});
});
```

### Layered mountain SVG (depth)
```html
<div class="mountain-layers">
  <svg class="mountain mountain-back" viewBox="0 0 1920 400">...</svg>
  <svg class="mountain mountain-mid" viewBox="0 0 1920 350">...</svg>
  <svg class="mountain mountain-front" viewBox="0 0 1920 300">...</svg>
</div>
```

```css
.mountain-layers{position:absolute;bottom:0;left:0;right:0;height:60vh;pointer-events:none;z-index:1}
.mountain{position:absolute;bottom:0;left:0;width:100%}
.mountain-back{opacity:.25;bottom:20%}
.mountain-mid{opacity:.5;bottom:8%}
.mountain-front{opacity:.85;bottom:0}
```

Parallax on scroll:
```javascript
gsap.to('.mountain-back', {y: 50, scrollTrigger: {trigger:'.hero',scrub:1}});
gsap.to('.mountain-mid', {y: 100, scrollTrigger: {trigger:'.hero',scrub:1}});
gsap.to('.mountain-front', {y: 150, scrollTrigger: {trigger:'.hero',scrub:1}});
```

---

## ACCESSIBILITY

### prefers-reduced-motion
```javascript
if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
  // Kill all GSAP timelines + ScrollTriggers
  gsap.set('*', {clearProps: 'all'});
  ScrollTrigger.getAll().forEach(st => st.kill());
  // Disable Lenis
  lenis.destroy();
  return;
}
```

### Keyboard nav
- ScrollTrigger nie blokuje keyboard scroll
- Skip to content link
- Focus visible nadal działa

---

## TESTING CHECKLIST

- [ ] Hero intro grupie animation completes <2.5s
- [ ] Scroll smooth na desktop Chrome (60 FPS)
- [ ] Scroll smooth na mobile Safari (50+ FPS)
- [ ] Mouse parallax nie blokuje text selection
- [ ] Counters animują się prawidłowo (target liczby)
- [ ] prefers-reduced-motion = wszystko statyczne
- [ ] LCP <2.5s mimo dodatkowych libs
- [ ] No console errors
- [ ] No layout shift (CLS = 0)

---

*Cinematic plan v1.0 — 11.05.2026*
