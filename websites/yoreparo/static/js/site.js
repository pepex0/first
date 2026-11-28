/* YoReparo! – kleine Interaktionen ohne Framework */
(() => {
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const store = {
    get: k => { try { return localStorage.getItem(k); } catch { return null; } },
    set: (k, v) => { try { localStorage.setItem(k, v); } catch { /* privat */ } },
  };
  document.documentElement.classList.remove('no-js');

  /* Header + mobile Leiste */
  const header = $('.header'), mbar = $('.mbar');
  const onScroll = () => {
    const y = scrollY;
    header?.classList.toggle('is-scrolled', y > 10);
    mbar?.classList.toggle('is-visible', y > 320);
  };
  addEventListener('scroll', onScroll, { passive: true }); onScroll();

  /* Mobiles Menü */
  const mnav = $('#mnav');
  const toggleNav = open => {
    mnav.classList.toggle('is-open', open);
    document.body.style.overflow = open ? 'hidden' : '';
    $$('[aria-controls="mnav"]').forEach(b => b.setAttribute('aria-expanded', open));
    $$('.mnav__link', mnav).forEach((a, i) => a.style.transitionDelay = open ? `${120 + i * 50}ms` : '0ms');
    if (open) $('.mnav__close', mnav)?.focus();
  };
  $$('[aria-controls="mnav"]').forEach(b => b.addEventListener('click', () => toggleNav(!mnav.classList.contains('is-open'))));
  addEventListener('keydown', e => { if (e.key === 'Escape' && mnav?.classList.contains('is-open')) toggleNav(false); });

  /* Einblenden beim Scrollen */
  const io = new IntersectionObserver(entries => entries.forEach(e => {
    if (e.isIntersecting) { e.target.classList.add('is-in'); io.unobserve(e.target); }
  }), { rootMargin: '0px 0px -8% 0px', threshold: .12 });
  $$('[data-reveal]').forEach(el => io.observe(el));

  /* Zähler */
  const fmt = n => String(n).replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  const cio = new IntersectionObserver(entries => entries.forEach(e => {
    if (!e.isIntersecting) return;
    cio.unobserve(e.target);
    const el = e.target, to = +el.dataset.count, pre = el.dataset.prefix || '';
    if (reduce) { el.textContent = pre + fmt(to); return; }
    const t0 = performance.now(), dur = 1600;
    const tick = t => {
      const p = Math.min(1, (t - t0) / dur), v = Math.round(to * (1 - Math.pow(1 - p, 4)));
      el.textContent = pre + fmt(v);
      if (p < 1) requestAnimationFrame(tick);
    };
    requestAnimationFrame(tick);
  }), { threshold: .6 });
  $$('[data-count]').forEach(el => cio.observe(el));

  /* Vorher/Nachher-Regler */
  $$('.ba').forEach(ba => {
    const input = $('input', ba);
    const set = v => ba.style.setProperty('--pos', v + '%');
    input.addEventListener('input', () => set(input.value));
    if (ba.hasAttribute('data-intro') && !reduce) {   // einmal hin- und herwischen als Hinweis
      const run = () => {
        const t0 = performance.now(), dur = 2200;
        const frame = t => {
          const p = Math.min(1, (t - t0) / dur);
          const v = 50 + Math.sin(p * Math.PI * 2) * 32 * (1 - p);
          set(v); input.value = v;
          if (p < 1) requestAnimationFrame(frame);
        };
        requestAnimationFrame(frame);
      };
      const bio = new IntersectionObserver(es => { if (es[0].isIntersecting) { bio.disconnect(); setTimeout(run, 700); } }, { threshold: .5 });
      bio.observe(ba);
    }
  });

  /* Bewertungen: Pfeile */
  $$('[data-carousel]').forEach(wrap => {
    const track = $('.reviews', wrap);
    $$('[data-dir]', wrap).forEach(b => b.addEventListener('click', () => {
      const card = $('.review', track);
      track.scrollBy({ left: (card.offsetWidth + 18) * +b.dataset.dir, behavior: reduce ? 'auto' : 'smooth' });
    }));
  });

  /* Lightbox für Projektfotos */
  const lb = $('#lightbox');
  if (lb) {
    $$('[data-zoom]').forEach(f => {
      const open = () => {
        const img = $('img', f);
        $('img', lb).src = img.currentSrc.replace('-sm.webp', '.webp');
        $('img', lb).alt = img.alt;
        lb.showModal();
      };
      f.addEventListener('click', open);
    });
    lb.addEventListener('click', e => { if (e.target === lb || e.target.closest('button')) lb.close(); });
  }

  /* Unternavigation (Servicios) hervorheben */
  const sub = $$('.subnav a');
  if (sub.length) {
    const sio = new IntersectionObserver(es => es.forEach(e => {
      if (e.isIntersecting) sub.forEach(a => a.classList.toggle('is-active', a.hash === '#' + e.target.id));
    }), { rootMargin: '-40% 0px -55% 0px' });
    sub.forEach(a => { const t = $(a.hash); t && sio.observe(t); });
  }

  /* Formular: Prüfen, Fotos anzeigen, per WhatsApp oder E-Mail senden */
  $$('form[data-quote]').forEach(form => {
    const drop = $('.drop', form), files = $('input[type=file]', form), thumbs = $('.thumbs', form);
    if (files) {
      const show = () => {
        thumbs.innerHTML = '';
        [...files.files].slice(0, 8).forEach(f => {
          if (!f.type.startsWith('image/')) return;
          const im = new Image(); im.alt = f.name; im.src = URL.createObjectURL(f); thumbs.append(im);
        });
        $('.drop__count', form).textContent = files.files.length ? `${files.files.length} foto(s) seleccionada(s)` : '';
      };
      files.addEventListener('change', show);
      ['dragenter', 'dragover'].forEach(ev => drop.addEventListener(ev, () => drop.classList.add('is-over')));
      ['dragleave', 'drop'].forEach(ev => drop.addEventListener(ev, () => drop.classList.remove('is-over')));
    }
    const validate = () => {
      let ok = true;
      $$('[required]', form).forEach(el => {
        const f = el.closest('.field, .check');
        const valid = el.type === 'checkbox' ? el.checked : el.checkValidity() && el.value.trim() !== '';
        f?.classList.toggle('is-invalid', !valid);
        if (!valid && ok) { el.focus(); ok = false; }
      });
      return ok;
    };
    form.addEventListener('submit', e => {
      e.preventDefault();
      if (!validate()) return;
      const d = new FormData(form);
      const kind = d.getAll('tipo').join(', ');
      const lines = [
        'Hola YoReparo!, quiero pedir un presupuesto.',
        kind && `Tipo de trabajo: ${kind}`,
        `Nombre: ${d.get('nombre')}`,
        `Teléfono: ${d.get('telefono')}`,
        d.get('email') && `Email: ${d.get('email')}`,
        d.get('zona') && `Zona / dirección: ${d.get('zona')}`,
        `Qué necesito: ${d.get('mensaje')}`,
        files?.files.length ? `(Tengo ${files.files.length} foto(s), os las envío ahora por aquí)` : '',
      ].filter(Boolean).join('\n');
      const via = e.submitter?.value || 'whatsapp';
      const url = via === 'email'
        ? `mailto:${form.dataset.email}?subject=${encodeURIComponent('Solicitud de presupuesto')}&body=${encodeURIComponent(lines)}`
        : `https://wa.me/${form.dataset.wa}?text=${encodeURIComponent(lines)}`;
      window.open(url, via === 'email' ? '_self' : '_blank', 'noopener');
      form.classList.add('is-sent');
      form.nextElementSibling?.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'center' });
    });
    $$('input, textarea', form).forEach(el => el.addEventListener('input', () => el.closest('.field, .check')?.classList.remove('is-invalid')));
  });

  /* Cookies (RGPD) + Karte erst nach Zustimmung */
  const banner = $('#cookies');
  const loadMaps = () => $$('[data-map]').forEach(m => {
    if ($('iframe', m)) return;
    const f = document.createElement('iframe');
    f.src = m.dataset.map; f.title = 'Mapa de ubicación'; f.loading = 'lazy'; f.referrerPolicy = 'no-referrer-when-downgrade';
    m.append(f); $('.map__facade', m)?.remove();
  });
  const consent = () => { try { return JSON.parse(store.get('yr-consent')); } catch { return null; } };
  const save = c => { store.set('yr-consent', JSON.stringify(c)); banner.classList.remove('is-visible'); if (c.ext) loadMaps(); };
  if (banner) {
    const c = consent();
    if (!c) setTimeout(() => banner.classList.add('is-visible'), 900); else if (c.ext) loadMaps();
    $('[data-c="all"]', banner).addEventListener('click', () => save({ ext: true }));
    $('[data-c="none"]', banner).addEventListener('click', () => save({ ext: false }));
    $('[data-c="prefs"]', banner).addEventListener('click', e => {
      if (banner.classList.contains('show-prefs')) save({ ext: $('#c-ext', banner).checked });
      else { banner.classList.add('show-prefs'); e.currentTarget.textContent = 'Guardar selección'; }
    });
    $$('[data-cookie-settings]').forEach(b => b.addEventListener('click', () => {
      $('#c-ext', banner).checked = !!consent()?.ext;
      banner.classList.add('is-visible', 'show-prefs');
      $('[data-c="prefs"]', banner).textContent = 'Guardar selección';
    }));
  }
  $$('[data-load-map]').forEach(b => b.addEventListener('click', () => { loadMaps(); }));
})();

/* ?servicio=… aus Leistungs-Karten in das Formular übernehmen */
(() => {
  const s = new URLSearchParams(location.search).get('servicio');
  const ta = document.querySelector('form[data-quote] textarea');
  if (s && ta && !ta.value) ta.value = `Me interesa: ${s}. `;
})();
