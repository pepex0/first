/* Shared UI builders for the reels */
(function () {
  const { $, clamp, easeOut, lerp } = RV;

  // page skeleton: call before building scenes
  function skeleton() {
    document.body.innerHTML = `<div id="frame"><div class="grid-bg" id="gridbg"></div>
      <div id="shake"><div id="stage"></div></div><div id="fx"></div><div id="captions"></div>
      <div id="brand">${RV.LOGO(58)}<div class="logo-word">Resev.it</div></div>
      <div id="end"></div><div id="vignette"></div><div id="grain"></div></div>`;
    return $('#stage');
  }

  function el(html, parent) {
    const d = document.createElement('div');
    d.innerHTML = html.trim();
    const n = d.firstElementChild;
    (parent || $('#stage')).appendChild(n);
    return n;
  }

  // ring progress (svg). returns element; animate with ringAnim
  function ring(size, stroke, color, track = 'rgba(255,255,255,.08)') {
    const r = (size - stroke) / 2, c = 2 * Math.PI * r;
    return `<svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}" style="transform:rotate(-90deg);overflow:visible">
      <circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${track}" stroke-width="${stroke}"/>
      <circle class="arc" cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${color}" stroke-width="${stroke}"
        stroke-linecap="round" stroke-dasharray="${c}" stroke-dashoffset="${c}" style="filter:drop-shadow(0 0 10px ${color})"/></svg>`;
  }
  function ringAnim(R, svgHost, from, to, start, dur) {
    const arc = svgHost.querySelector('.arc');
    const c = +arc.getAttribute('stroke-dasharray');
    R.at((t) => { const p = lerp(from, to, easeOut((t - start) / dur)); arc.setAttribute('stroke-dashoffset', c * (1 - p / 100)); });
  }

  // gentle constant camera drift so the frame never stands still
  function drift(R, amp = 1) {
    R.at((t) => {
      const s = 1 + 0.018 * amp * Math.sin(t * 0.55);
      const ry = 1.2 * amp * Math.sin(t * 0.4), rx = 0.8 * amp * Math.cos(t * 0.33);
      $('#stage').style.transform = `scale(${s}) rotateX(${rx}deg) rotateY(${ry}deg)`;
      $('#gridbg').style.transform = `translate(${Math.sin(t * .3) * 30}px, ${-t * 18 % 72}px)`;
    });
  }

  window.UI = { skeleton, el, ring, ringAnim, drift };
})();
(function () {
  const P = {
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
    euro: '<path d="M4 10h12"/><path d="M4 14h9"/><path d="M19 6a7.7 7.7 0 0 0-5.2-2A7.9 7.9 0 0 0 6 12c0 4.4 3.5 8 7.8 8 2 0 3.8-.8 5.2-2"/>',
    percent: '<line x1="19" y1="5" x2="5" y2="19"/><circle cx="6.5" cy="6.5" r="2.5"/><circle cx="17.5" cy="17.5" r="2.5"/>',
    briefcase: '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 21V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v16"/>',
    calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
    phone: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/>',
    message: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    check: '<polyline points="20 6 9 17 4 12"/>',
    clock: '<circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/>',
    file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/>',
    trend: '<polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/>',
    coins: '<circle cx="8" cy="8" r="6"/><path d="M18.09 10.37A6 6 0 1 1 10.34 18"/><path d="M7 6h1v4"/>',
    cash: '<rect x="2" y="6" width="20" height="12" rx="2"/><circle cx="12" cy="12" r="2"/><path d="M6 12h.01M18 12h.01"/>',
    card: '<rect x="1" y="4" width="22" height="16" rx="2"/><line x1="1" y1="10" x2="23" y2="10"/>',
    scan: '<path d="M3 7V5a2 2 0 0 1 2-2h2"/><path d="M17 3h2a2 2 0 0 1 2 2v2"/><path d="M21 17v2a2 2 0 0 1-2 2h-2"/><path d="M7 21H5a2 2 0 0 1-2-2v-2"/><line x1="7" y1="12" x2="17" y2="12"/>',
    thermo: '<path d="M14 14.76V3.5a2.5 2.5 0 0 0-5 0v11.26a4.5 4.5 0 1 0 5 0z"/>',
    mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><polyline points="22 6 12 13 2 6"/>',
    chart: '<line x1="18" y1="20" x2="18" y2="10"/><line x1="12" y1="20" x2="12" y2="4"/><line x1="6" y1="20" x2="6" y2="14"/>',
    folder: '<path d="M22 19a2 2 0 0 1-2 2H4a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5l2 3h9a2 2 0 0 1 2 2z"/>',
    layout: '<rect x="3" y="3" width="18" height="18" rx="2"/><line x1="3" y1="9" x2="21" y2="9"/><line x1="9" y1="21" x2="9" y2="9"/>',
    bot: '<rect x="3" y="11" width="18" height="10" rx="2"/><circle cx="12" cy="5" r="2"/><path d="M12 7v4"/><line x1="8" y1="16" x2="8" y2="16"/><line x1="16" y1="16" x2="16" y2="16"/>',
    lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
    thumb: '<path d="M14 9V5a3 3 0 0 0-3-3l-4 9v11h11.28a2 2 0 0 0 2-1.7l1.38-9a2 2 0 0 0-2-2.3zM7 22H4a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2h3"/>',
    alert: '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
    send: '<line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/>',
  };
  UI.icon = (name, size = 32, color = 'currentColor', sw = 2) =>
    `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="${sw}" stroke-linecap="round" stroke-linejoin="round">${P[name] || ''}</svg>`;
  UI.iconBox = (name, color = 'var(--orange)', size = 64) =>
    `<div style="width:${size}px;height:${size}px;border-radius:${size * .3}px;display:grid;place-items:center;background:color-mix(in srgb, ${color} 16%, transparent);border:1.5px solid color-mix(in srgb, ${color} 35%, transparent)">${UI.icon(name, size * .5, color)}</div>`;
})();
(function () {
  // stylised channel tiles (generic glyphs in each channel's colour, no official logos)
  const G = {
    call: { bg: '#22C55E', g: '<path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72c.13.96.36 1.9.7 2.81a2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45c.91.34 1.85.57 2.81.7A2 2 0 0 1 22 16.92z"/>' },
    whatsapp: { bg: '#25D366', g: '<path d="M3 21l1.65-4.5A8.5 8.5 0 1 1 8 20.1L3 21z"/><path d="M9 9.5c.5 2 2.5 4 4.5 4.5l1-1.2 1.8.8c-.3 1-1 1.6-2 1.6-3 0-6-3-6-6 0-1 .6-1.7 1.6-2l.8 1.8L9 9.5z" fill="#fff" stroke="none"/>' },
    instagram: { bg: 'linear-gradient(45deg,#F58529,#DD2A7B 45%,#8134AF 75%,#515BD4)', g: '<rect x="3" y="3" width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="#fff"/>' },
    messenger: { bg: 'linear-gradient(135deg,#00B2FF,#A033FF)', g: '<path d="M12 2.5C6.5 2.5 2.5 6.5 2.5 11.5c0 2.8 1.3 5.2 3.4 6.8V22l3.3-1.8c.9.3 1.8.4 2.8.4 5.5 0 9.5-4 9.5-9.1S17.5 2.5 12 2.5z"/><path d="M6.5 14l3.5-3.7 2.5 2 4.5-3.5-3.5 3.7-2.5-2z" fill="#fff"/>' },
    email: { bg: '#4F8BFF', g: '<rect x="2" y="4" width="20" height="16" rx="2"/><polyline points="22 6 12 13 2 6"/>' },
  };
  UI.channel = (name, size = 140, badge = '') =>
    `<div class="chan" style="position:absolute;width:${size}px;height:${size}px;border-radius:${size * .28}px;background:${G[name].bg};display:grid;place-items:center;box-shadow:0 18px 40px rgba(0,0,0,.5), inset 0 2px 0 rgba(255,255,255,.25)">
      <svg width="${size * .55}" height="${size * .55}" viewBox="0 0 24 24" fill="none" stroke="#fff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${G[name].g}</svg>
      ${badge !== '' ? `<div class="badge" style="position:absolute;right:${-size * .12}px;top:${-size * .12}px;min-width:${size * .36}px;height:${size * .36}px;padding:0 ${size * .08}px;border-radius:999px;background:#FF3B30;color:#fff;font-weight:800;font-size:${size * .2}px;display:grid;place-items:center;border:4px solid #0F0F11">${badge}</div>` : ''}</div>`;
  UI.chanMini = (name, size = 44) => UI.channel(name, size).replace('position:absolute;', 'position:relative;flex:none;');

  // phone mockup (generic, no brand)
  UI.phone = (inner = '', w = 470, h = 940) => `<div class="phone" style="position:absolute;width:${w}px;height:${h}px;border-radius:78px;background:linear-gradient(160deg,#3a3a40,#16161a);padding:14px;box-shadow:0 60px 140px rgba(0,0,0,.7), inset 0 0 0 2px rgba(255,255,255,.08)">
    <div class="screen" style="position:relative;width:100%;height:100%;border-radius:66px;overflow:hidden;background:radial-gradient(120% 80% at 50% 0%,#2a1a12,#0d0d10 60%)">
      <div style="position:absolute;left:50%;top:22px;width:150px;height:42px;margin-left:-75px;border-radius:30px;background:#000;z-index:5"></div>${inner}</div></div>`;
})();
