/* Resev.it reels: deterministic timeline engine.
   Every frame is a pure function of t: window.__seek(t) sets the whole page state.
   GSAP drives transforms; updaters drive counters, typing, particles, shake. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const easeOut = (x) => 1 - Math.pow(1 - clamp(x), 3);
  const easeInOut = (x) => { x = clamp(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2; };
  const lerp = (a, b, x) => a + (b - a) * x;
  // seeded random so every render is identical
  function rng(seed) { let s = seed >>> 0; return () => { s = (s * 1664525 + 1013904223) >>> 0; return s / 4294967296; }; }
  const eur = (v, d = 0) => '€' + v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const num = (v, d = 0) => v.toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });

  // Resev.it mark: white stylised R on a dark rounded tile (recreated from the app screenshots)
  const LOGO = (size) => `<div class="logo-mark" style="width:${size}px;height:${size}px;border-radius:${size*.28}px">
    <svg width="${size*.66}" height="${size*.66}" viewBox="0 0 100 100" fill="none" stroke="#fff" stroke-width="14" stroke-linecap="round" stroke-linejoin="round">
    <path d="M14 22 H58 a18 18 0 0 1 0 36 H36"/><path d="M30 22 V84"/><path d="M52 58 L74 84"/></svg></div>`;

  function Reel(opts) {
    const R = {
      duration: opts.duration, fps: 30,
      tl: gsap.timeline({ paused: true, defaults: { ease: 'power3.out', duration: 0.35 } }),
      updaters: [], sfxCues: [], captions: [],
    };
    const POP = 'back.out(1.7)';
    R.POP = POP;

    R.at = (fn) => { R.updaters.push(fn); };
    R.sfx = (t, name, gain = 1) => { R.sfxCues.push({ t: +t.toFixed(3), name, gain }); };

    // count a number from -> to between start and start+dur, ease-out; ticks every ~step seconds
    R.count = (el, o) => {
      const { from = 0, to, start, dur = 1.2, fmt = (v) => num(Math.round(v)), ticks = 10, tickGain = .5 } = o;
      el.textContent = fmt(from);
      R.at((t) => { if (t < start) { el.textContent = fmt(from); return; } el.textContent = fmt(lerp(from, to, easeOut((t - start) / dur))); });
      for (let i = 0; i < ticks; i++) { const x = i / ticks; const tt = start + dur * (1 - Math.cbrt(1 - x * .92)); R.sfx(tt, 'tick', tickGain); }
    };

    // type text letter by letter
    R.type = (el, text, start, cps = 22, sound = true) => {
      const caret = '<span class="caret" style="display:inline-block;width:4px;height:.9em;background:currentColor;vertical-align:-.1em;margin-left:4px"></span>';
      R.at((t) => {
        const n = clamp(Math.floor((t - start) * cps), 0, text.length);
        const showCaret = t >= start && (n < text.length || Math.floor(t * 2.4) % 2 === 0) && t < start + text.length / cps + 1.2;
        el.innerHTML = text.slice(0, n).replace(/ /g, '&nbsp;') + (showCaret ? caret : '');
      });
      if (sound) for (let i = 0; i < text.length; i += 2) if (text[i] !== ' ') R.sfx(start + i / cps, 'type', .35);
    };

    // caption: pops in at start, slides out at end. Supports *highlight* markup.
    R.caption = (text, start, end, big = false) => {
      const el = document.createElement('div');
      el.className = 'cap' + (big ? ' hook' : '');
      el.innerHTML = text.replace(/\*(.+?)\*/g, '<em>$1</em>');
      $('#captions').appendChild(el);
      R.tl.set(el, { autoAlpha: 0 }, 0);
      R.tl.fromTo(el, { autoAlpha: 0, y: 40, scale: .9 }, { autoAlpha: 1, y: 0, scale: 1, duration: .35, ease: POP }, start);
      if (end != null) R.tl.to(el, { autoAlpha: 0, y: -30, duration: .22, ease: 'power2.in' }, end - .22);
      return el;
    };

    // small brand mark for the first seconds
    R.brand = (start = 0.1, end = 2.0) => {
      const b = $('#brand');
      R.tl.fromTo(b, { autoAlpha: 0, x: -30 }, { autoAlpha: 1, x: 0, duration: .4 }, start);
      R.tl.to(b, { autoAlpha: 0, x: -20, duration: .25, ease: 'power2.in' }, end - .25);
    };

    // camera shake on #stage between t0 and t1
    const shakes = [];
    R.shake = (t0, t1, amp = 10) => shakes.push({ t0, t1, amp });
    R.at((t) => {
      let x = 0, y = 0, r = 0;
      for (const s of shakes) if (t >= s.t0 && t <= s.t1) {
        const k = s.amp * (1 - (t - s.t0) / (s.t1 - s.t0) * .5);
        x += Math.sin(t * 71) * k; y += Math.cos(t * 53) * k * .8; r += Math.sin(t * 37) * k * .04;
      }
      $('#shake').style.transform = `translate(${x}px,${y}px) rotate(${r}deg)`;
    });

    // confetti burst at (cx, cy) at time t
    R.confetti = (t0, cx, cy, n = 40, seed = 1, spread = 1) => {
      const host = $('#fx');
      const r = rng(seed);
      const cols = ['#F07A3F', '#3DD68C', '#F5C451', '#9B7BFF', '#FFFFFF', '#FF9A5C'];
      const parts = [];
      for (let i = 0; i < n; i++) {
        const d = document.createElement('div'); d.className = 'confetti';
        d.style.background = cols[i % cols.length]; host.appendChild(d);
        const a = -Math.PI / 2 + (r() - .5) * 2.4 * spread, v = 700 + r() * 900;
        parts.push({ d, vx: Math.cos(a) * v, vy: Math.sin(a) * v, rot: r() * 720 - 360, life: 1.1 + r() * .6 });
      }
      R.at((t) => {
        const dt = t - t0;
        for (const p of parts) {
          if (dt < 0 || dt > p.life) { p.d.style.opacity = 0; continue; }
          const x = cx + p.vx * dt, y = cy + p.vy * dt + 1500 * dt * dt;
          p.d.style.opacity = 1 - Math.pow(dt / p.life, 3);
          p.d.style.transform = `translate(${x}px,${y}px) rotate(${p.rot * dt}deg)`;
        }
      });
      R.sfx(t0, 'confetti', .6);
    };

    // shared end card (3 s)
    R.endcard = (start) => {
      const e = $('#end');
      e.innerHTML = `<div class="glow"></div><div class="wrap">
        <div class="logo">${LOGO(150)}<div class="logo-word">Resev.it</div></div>
        <div class="tag"><span>Your</span><span>restaurant.</span><span>One</span><span>app.</span></div>
        <div class="pill">resev.it</div></div>`;
      R.tl.set(e, { display: 'none' }, 0);
      R.tl.set(e, { display: 'block' }, start);
      R.tl.fromTo($('.logo', e), { scale: .4, autoAlpha: 0 }, { scale: 1, autoAlpha: 1, duration: .6, ease: 'back.out(2.2)' }, start);
      R.tl.fromTo($('.glow', e), { scale: .3, autoAlpha: 0 }, { scale: 1, autoAlpha: 1, duration: .8 }, start);
      R.tl.to($('.glow', e), { scale: 1.12, duration: 2.2, ease: 'sine.inOut' }, start + .8);
      R.tl.to($('.logo', e), { scale: 1.04, duration: 2.2, ease: 'sine.inOut' }, start + .8);
      $$('.tag span', e).forEach((s, i) => {
        R.tl.fromTo(s, { autoAlpha: 0, y: 30 }, { autoAlpha: 1, y: 0, duration: .3, ease: POP }, start + .8 + i * .28);
        R.sfx(start + .8 + i * .28, 'type', .5);
      });
      R.tl.fromTo($('.pill', e), { y: 260, autoAlpha: 0 }, { y: 0, autoAlpha: 1, duration: .5, ease: POP }, start + 2.0);
      R.sfx(start, 'whoosh', .8); R.sfx(start + .1, 'logo', 1); R.sfx(start + 2.0, 'pop', .8);
    };

    R.finish = () => {
      R.tl.set({}, {}, R.duration);
      window.__duration = R.duration;
      window.__sfx = R.sfxCues.sort((a, b) => a.t - b.t);
      window.__seek = (t) => { R.tl.seek(t, true); for (const u of R.updaters) u(t); };
      window.__seek(0);
      window.__ready = true;
    };
    return R;
  }

  window.RV = { LOGO, Reel, $, $$, clamp, lerp, easeOut, easeInOut, rng, eur, num };
})();
