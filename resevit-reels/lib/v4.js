// Shared helpers for the v4 reels (2-5): scenes, kinetic words, icons, hand, wipes, voice-over cues, shared end card.
(function () {
  const { $, $$ } = RV;
  window.V4 = function (R) {
    const tl = R.tl, stage = $('#stage');
    const sc = (cls, html = '') => { const d = document.createElement('div'); d.className = 'sc ' + cls; d.innerHTML = html; stage.appendChild(d); return d; };
    const show = (el, t0, t1) => { tl.set(el, { visibility: 'visible' }, t0); if (t1 != null) tl.set(el, { visibility: 'hidden' }, t1); };
    const drift = (el, t0, t1, s0 = 1, s1 = 1.05) => tl.fromTo(el, { scale: s0 }, { scale: s1, duration: t1 - t0, ease: 'none' }, t0);
    // kinetic word: slams in with motion blur
    const slam = (el, t, from = 'up', d = .22) => {
      const y = from === 'up' ? 140 : from === 'down' ? -140 : 0, x = from === 'left' ? 260 : from === 'right' ? -260 : 0;
      tl.fromTo(el, { y, x, scale: 1.18, filter: 'blur(18px)', opacity: 0 }, { y: 0, x: 0, scale: 1, filter: 'blur(0px)', opacity: 1, duration: d, ease: 'power3.out' }, t);
    };
    const out = (el, t, to = 'up') => tl.to(el, { y: to === 'up' ? -120 : 120, opacity: 0, filter: 'blur(14px)', duration: .18, ease: 'power2.in' }, t);
    // soft spring pop (for boxes/cards)
    const pop = (el, t, o = {}) => tl.fromTo(el, { scale: o.s0 ?? .5, opacity: 0, y: o.y ?? 40, z: o.z0 ?? -200, rotationX: o.rx ?? 0, rotationY: o.ry ?? 0, rotationZ: o.rz ?? 0 },
      { scale: 1, opacity: 1, y: 0, z: o.z ?? 0, rotationX: 0, rotationY: 0, rotationZ: 0, duration: o.d ?? .6, ease: o.ease ?? 'back.out(1.5)' }, t);
    const ICON = { phone: '#22C55E', wa: '#25D366', ig: 'linear-gradient(45deg,#F58529,#DD2A7B 45%,#8134AF 75%,#515BD4)', ms: 'linear-gradient(135deg,#00B2FF,#A033FF)', mail: '#4F8BFF', xl: '#1D9A5B', note: '#F5C451' };
    const IP = {
      phone: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/>',
      wa: '<path d="M3 21l1.65-4.5A8.5 8.5 0 1 1 8 20.1L3 21z"/>',
      ig: '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/>',
      ms: '<path d="M12 2.5C6.5 2.5 2.5 6.5 2.5 11.5c0 2.8 1.3 5.2 3.4 6.8V22l3.3-1.8c.9.3 1.8.4 2.8.4 5.5 0 9.5-4 9.5-9.1S17.5 2.5 12 2.5z"/>',
      mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><polyline points="22 6 12 13 2 6"/>',
      check: '<polyline points="20 6 9 17 4 12"/>', arrow: '<line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/>',
      up: '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
      users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
      user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
      cal: '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
      clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
      euro: '<path d="M18 7c-1.3-1.8-3.3-3-5.6-3C8.4 4 5 7.6 5 12s3.4 8 7.4 8c2.3 0 4.3-1.2 5.6-3"/><line x1="3" y1="10" x2="13" y2="10"/><line x1="3" y1="14" x2="13" y2="14"/>',
      file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
      folder: '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
      thermo: '<path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/>',
      party: '<path d="M5.8 11.3 2 22l10.7-3.8"/><path d="M4 3h.01M22 8h.01M15 2h.01M22 20h.01"/><path d="m22 2-2.24.75a2.9 2.9 0 0 0-1.96 3.12v0c.1.86-.57 1.63-1.45 1.63h-.38c-.86 0-1.6.6-1.76 1.44L14 10"/><path d="M11 13.5 8.5 11 5.8 11.3"/><path d="m8.5 11 4 4"/>',
      thumb: '<path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/>',
      scan: '<path d="M3 7V5a2 2 0 0 1 2-2h2M17 3h2a2 2 0 0 1 2 2v2M21 17v2a2 2 0 0 1-2 2h-2M7 21H5a2 2 0 0 1-2-2v-2"/><line x1="7" y1="12" x2="17" y2="12"/>',
      warn: '<path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
      grid: '<rect x="3" y="3" width="18" height="18" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="3" y1="15" x2="21" y2="15"/><line x1="9" y1="3" x2="9" y2="21"/><line x1="15" y1="3" x2="15" y2="21"/>',
      sticky: '<path d="M15.5 3H5a2 2 0 0 0-2 2v14c0 1.1.9 2 2 2h14a2 2 0 0 0 2-2V8.5L15.5 3z"/><path d="M15 3v6h6"/>',
    };
    const svg = (n, s, c = '#fff', w = 2.2) => `<svg width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="${c}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round">${IP[n]}</svg>`;
    const tileI = (n, s, bg) => `<span style="width:${s}px;height:${s}px;border-radius:${s * .27}px;background:${bg || ICON[n] || '#2A2A30'};display:inline-grid;place-items:center;flex:none">${svg(n, s * .56)}</span>`;
    const HAND = `<svg viewBox="0 0 64 64" width="120" height="120"><path d="M26 6c3 0 5 2 5 5v17l2-1c2-1 5 0 6 2l1 1 2-1c2-1 5 0 6 2l1 1 2-1c3-1 6 1 6 4v12c0 9-7 17-16 17h-4c-6 0-10-3-13-8L12 41c-2-3 0-6 3-7 2-1 4 0 6 2l1 2V11c0-3 2-5 4-5z" fill="#fff" stroke="#141416" stroke-width="3" stroke-linejoin="round"/></svg>`;
    const hand = (host) => UI.el(`<div class="hand">${HAND}</div>`, host);
    const tap = (h, t) => tl.to(h, { scale: .85, duration: .08, yoyo: true, repeat: 1 }, t);
    const fmt = (v, d = 0, loc = 'en-US') => v.toLocaleString(loc, { minimumFractionDigits: d, maximumFractionDigits: d });
    // number counter: el text from a to b between t and t+d (ease out), with prefix/suffix
    const count = (el, t, d, a, b, o = {}) => R.at((tt) => { const k = RV.easeOut((tt - t) / d); const v = a + (b - a) * (tt < t ? 0 : k); el.textContent = (o.pre || '') + fmt(v, o.dec || 0, o.loc) + (o.suf || ''); });
    // iris: circle grows from (x,y) to fill the frame
    const iris = (t, x, y, color, d = .5) => {
      const c = UI.el(`<div style="position:absolute;left:0;top:0;width:200px;height:200px;margin:-100px 0 0 -100px;border-radius:50%;background:${color};visibility:hidden"></div>`, $('#fx'));
      tl.set(c, { visibility: 'visible', x, y, scale: 0 }, t); tl.to(c, { scale: 24, duration: d, ease: 'power3.in' }, t); tl.set(c, { visibility: 'hidden' }, t + d + .06);
      R.sfx(t, 'whoosh', .9);
    };
    // voice-over cue: line i of the shared batch, spoken at t (speech onset)
    window.__vo = window.__vo || [];
    const vo = (t, i, tempo = 1.05, src = 'vo/b2') => window.__vo.push({ i, t: +t.toFixed(3), tempo, src });
    // shared end card, timed to "Resev.it. / Your restaurant. / One app." (line 32 of the batch)
    const endcard = (t0) => {
      const e = sc('bg-d', `<div class="glow" style="top:48%;opacity:.7"></div>
        <div class="arc" style="left:-520px;top:1300px;width:1100px;height:1100px;border-width:70px;opacity:.12"></div>
        <div class="arc" style="right:-600px;top:-500px;width:1200px;height:1200px;border-width:70px;opacity:.12"></div>
        <div class="col" style="position:absolute;left:0;right:0;top:640px;display:flex;flex-direction:column;align-items:center;gap:40px">
          <div class="lgw" style="display:flex;align-items:center;gap:34px">${RV.LOGO(200)}<span style="font-size:150px;font-weight:900;letter-spacing:-6px;color:#fff">Resev.it</span></div>
          <div class="t1" style="margin-top:40px;font-size:110px;font-weight:900;letter-spacing:-4px;color:#fff;line-height:1">Your restaurant.</div>
          <div class="t2" style="font-size:110px;font-weight:900;letter-spacing:-4px;color:#F07A3F;line-height:1">One app.</div>
          <div class="p" style="margin-top:30px;padding:28px 70px;border-radius:999px;background:#fff;color:#141416;font-size:54px;font-weight:800">resev.it</div></div>`);
      show(e, t0, 999);
      tl.fromTo($('.lgw', e), { scale: .5, opacity: 0, z: 0 }, { scale: 1, opacity: 1, duration: .55, ease: 'back.out(1.8)' }, t0);
      tl.fromTo($('.glow', e), { scale: .3, opacity: 0 }, { scale: 1, opacity: 1, duration: .9 }, t0);
      tl.fromTo($('.t1', e), { y: 70, opacity: 0, filter: 'blur(10px)' }, { y: 0, opacity: 1, filter: 'blur(0px)', duration: .35 }, t0 + 1.5);
      tl.fromTo($('.t2', e), { y: 70, opacity: 0, filter: 'blur(10px)' }, { y: 0, opacity: 1, filter: 'blur(0px)', duration: .35 }, t0 + 2.62);
      tl.fromTo($('.p', e), { y: 120, opacity: 0 }, { y: 0, opacity: 1, duration: .45, ease: 'back.out(2)' }, t0 + 3.0);
      tl.fromTo($$('.arc', e), { rotation: 0 }, { rotation: 25, duration: 4.5, ease: 'none' }, t0);
      drift($('.col', e), t0, t0 + 4.2, 1, 1.04);
      vo(t0 + .05, 32);
      R.sfx(t0, 'whoosh', .7); R.sfx(t0 + .05, 'logo', 1); R.sfx(t0 + 1.5, 'pop', .6); R.sfx(t0 + 2.62, 'pop', .6); R.sfx(t0 + 3.0, 'pop', .8);
      return e;
    };
    return { tl, stage, sc, show, drift, slam, out, pop, ICON, svg, tileI, HAND, hand, tap, fmt, count, iris, vo, endcard };
  };
})();
